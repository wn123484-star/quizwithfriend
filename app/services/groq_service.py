import json
import time
from datetime import date, datetime, timedelta, timezone
import requests
from flask import current_app
from app.extensions import db
from app.models.system import AIApiKey, AIConfig, AIEvaluation
from app.utils.crypto import decrypt_secret

GROQ_BASE_URL = "https://api.groq.com/openai/v1"
NON_CHAT_MODEL_KEYWORDS = ("whisper", "tts", "guard", "orpheus", "safeguard", "distil-whisper")


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _is_chat_model_id(model_id):
    low = str(model_id or "").strip().lower()
    if not low:
        return False
    return not any(kw in low for kw in NON_CHAT_MODEL_KEYWORDS)


def get_ai_config():
    cfg = AIConfig.query.first()
    if cfg is None:
        cfg = AIConfig(
            is_enabled=True,
            require_mutual_reveal=True,
            allow_guests=False,
            primary_model=current_app.config.get("GROQ_DEFAULT_MODEL", "llama-3.3-70b-versatile"),
            fallback_model=current_app.config.get("GROQ_FALLBACK_MODEL", "llama-3.1-8b-instant"),
            available_models_json=json.dumps(["llama-3.3-70b-versatile", "llama-3.1-8b-instant"]),
            tone_preset="warm_youth",
            daily_limit_per_user=5,
            rotation_strategy="round_robin",
        )
        db.session.add(cfg)
        db.session.commit()
    return cfg


def _reset_daily_usage_if_needed(key_obj):
    today = date.today()
    if key_obj.usage_date != today:
        key_obj.usage_date = today
        key_obj.usage_today = 0


def list_ready_groq_keys(cfg, exclude_ids=None):
    now = utcnow()
    excluded = set(exclude_ids or [])
    keys = (
        AIApiKey.query.filter_by(provider="groq", is_active=True)
        .order_by(AIApiKey.priority.asc(), AIApiKey.id.asc())
        .all()
    )
    ready = []
    for k in keys:
        if k.id in excluded:
            continue
        if k.cooldown_until and k.cooldown_until > now:
            continue
        _reset_daily_usage_if_needed(k)
        ready.append(k)

    if not ready:
        return []

    if cfg.rotation_strategy == "round_robin" and cfg.last_rotated_key_id:
        ids = [k.id for k in ready]
        if cfg.last_rotated_key_id in ids:
            idx = ids.index(cfg.last_rotated_key_id)
            ready = ready[idx + 1 :] + ready[: idx + 1]
    return ready


def _decrypt_key(key_obj):
    secret = current_app.config.get("SECRET_KEY", "")
    return decrypt_secret(key_obj.encrypted_key, secret)


def _run_chat_probe(raw_key, model_name, prompt_text=None):
    prompt = str(prompt_text or "").strip() or (
        "Hãy viết 1 câu nhận xét ngắn gọn, ấm áp bằng tiếng Việt cho hai người bạn có cùng gu ẩm thực và giải trí."
    )
    t0 = time.perf_counter()
    resp = requests.post(
        f"{GROQ_BASE_URL}/chat/completions",
        headers={
            "Authorization": f"Bearer {raw_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": model_name,
            "temperature": 0.45,
            "max_tokens": 220,
            "messages": [
                {
                    "role": "system",
                    "content": "Bạn là biên tập viên tiếng Việt ngắn gọn, tự nhiên. Không nhắc đến AI hay Groq, không lặp số phần trăm.",
                },
                {"role": "user", "content": prompt},
            ],
        },
        timeout=18,
    )
    latency_ms = int((time.perf_counter() - t0) * 1000)
    if resp.status_code != 200:
        return False, "", latency_ms, 0, f"HTTP {resp.status_code}: {resp.text[:180]}"

    body = resp.json() or {}
    content = str((((body.get("choices") or [{}])[0]).get("message") or {}).get("content") or "").strip()
    usage = body.get("usage") or {}
    total_tokens = int(usage.get("total_tokens") or 0)
    return True, content, latency_ms, total_tokens, ""


def test_groq_api_key(key_obj, run_chat_test=True):
    raw_key = _decrypt_key(key_obj)
    if not raw_key:
        key_obj.last_test_status = "error"
        key_obj.last_test_message = "Không giải mã được khóa API."
        key_obj.last_tested_at = utcnow()
        db.session.commit()
        return {
            "ok": False,
            "message": key_obj.last_test_message,
            "models": [],
            "latency_ms": 0,
            "tested_model": "",
            "sample_output": "",
            "total_tokens": 0,
        }

    t0 = time.perf_counter()
    try:
        resp = requests.get(
            f"{GROQ_BASE_URL}/models",
            headers={"Authorization": f"Bearer {raw_key}"},
            timeout=12,
        )
        list_latency = int((time.perf_counter() - t0) * 1000)
        if resp.status_code != 200:
            err_msg = f"HTTP {resp.status_code}: {resp.text[:160]}"
            key_obj.last_test_status = "error"
            key_obj.last_test_message = err_msg
            key_obj.last_latency_ms = list_latency
            key_obj.last_tested_at = utcnow()
            db.session.commit()
            return {
                "ok": False,
                "message": err_msg,
                "models": [],
                "latency_ms": list_latency,
                "tested_model": "",
                "sample_output": "",
                "total_tokens": 0,
            }

        data = resp.json() or {}
        models = sorted(
            {
                str(m.get("id")).strip()
                for m in (data.get("data") or [])
                if _is_chat_model_id(m.get("id"))
            }
        )

        cfg = get_ai_config()
        if models:
            cfg.available_models_json = json.dumps(models, ensure_ascii=False)
            if cfg.primary_model not in models:
                cfg.primary_model = models[0]
            if cfg.fallback_model not in models:
                cfg.fallback_model = models[1] if len(models) > 1 else models[0]
            cfg.updated_at = utcnow()

        tested_model = cfg.primary_model if cfg.primary_model in models else (models[0] if models else cfg.primary_model)
        sample_output = ""
        total_tokens = 0
        final_latency = list_latency

        if run_chat_test and tested_model:
            chat_ok, output_text, chat_latency, tokens, chat_err = _run_chat_probe(raw_key, tested_model)
            final_latency = chat_latency
            total_tokens = tokens
            if not chat_ok:
                key_obj.last_test_status = "error"
                key_obj.last_test_message = f"Lấy được {len(models)} mô hình nhưng gọi thử {tested_model} lỗi: {chat_err}"
                key_obj.last_latency_ms = final_latency
                key_obj.last_tested_at = utcnow()
                db.session.commit()
                return {
                    "ok": False,
                    "message": key_obj.last_test_message,
                    "models": models,
                    "latency_ms": final_latency,
                    "tested_model": tested_model,
                    "sample_output": "",
                    "total_tokens": 0,
                }
            sample_output = output_text

        key_obj.last_test_status = "ok"
        key_obj.last_test_message = f"OK · {len(models)} mô hình chat khả dụng · Đã gọi thử {tested_model}."
        key_obj.last_latency_ms = final_latency
        key_obj.last_tested_at = utcnow()
        key_obj.cooldown_until = None
        db.session.commit()
        return {
            "ok": True,
            "message": key_obj.last_test_message,
            "models": models,
            "latency_ms": final_latency,
            "tested_model": tested_model,
            "sample_output": sample_output,
            "total_tokens": total_tokens,
        }
    except Exception as exc:
        latency_ms = int((time.perf_counter() - t0) * 1000)
        key_obj.last_test_status = "error"
        key_obj.last_test_message = str(exc)[:240]
        key_obj.last_latency_ms = latency_ms
        key_obj.last_tested_at = utcnow()
        db.session.commit()
        return {
            "ok": False,
            "message": key_obj.last_test_message,
            "models": [],
            "latency_ms": latency_ms,
            "tested_model": "",
            "sample_output": "",
            "total_tokens": 0,
        }


def run_admin_test_prompt(model_name=None, prompt_text=None):
    cfg = get_ai_config()
    target_model = str(model_name or cfg.primary_model or "").strip()
    if not target_model:
        return {"ok": False, "error": "Chưa chọn mô hình để chạy thử."}

    keys = list_ready_groq_keys(cfg)
    if not keys:
        keys = AIApiKey.query.filter_by(provider="groq", is_active=True).all()
    if not keys:
        return {"ok": False, "error": "Chưa có Groq API Key nào đang bật."}

    last_err = "Không thể kết nối Groq."
    for key_obj in keys:
        raw_key = _decrypt_key(key_obj)
        if not raw_key:
            continue
        try:
            ok, output_text, latency_ms, total_tokens, err = _run_chat_probe(raw_key, target_model, prompt_text=prompt_text)
            if ok:
                _reset_daily_usage_if_needed(key_obj)
                key_obj.usage_today += 1
                key_obj.usage_total += 1
                key_obj.last_used_at = utcnow()
                key_obj.last_latency_ms = latency_ms
                key_obj.last_test_status = "ok"
                db.session.commit()
                return {
                    "ok": True,
                    "model": target_model,
                    "key_label": key_obj.label,
                    "latency_ms": latency_ms,
                    "total_tokens": total_tokens,
                    "output": output_text,
                }
            last_err = err
        except Exception as exc:
            last_err = str(exc)[:200]
    return {"ok": False, "error": last_err}


def fetch_and_save_groq_models():
    cfg = get_ai_config()
    keys = list_ready_groq_keys(cfg)
    if not keys:
        keys = AIApiKey.query.filter_by(provider="groq", is_active=True).all()
    if not keys:
        return False, [], "Chưa có Groq API Key nào đang hoạt động."

    for key_obj in keys:
        res = test_groq_api_key(key_obj, run_chat_test=False)
        if res["ok"] and res["models"]:
            return True, res["models"], None
    return False, [], "Không thể tải danh sách mô hình từ các key hiện có."


def clear_evaluation_cache():
    count = AIEvaluation.query.delete()
    db.session.commit()
    return int(count or 0)


def get_cached_evaluation(ref_key):
    rec = AIEvaluation.query.filter_by(ref_key=ref_key, status="success").first()
    if not rec or not rec.result_json:
        return None
    try:
        return json.loads(rec.result_json)
    except Exception:
        return None


def _extract_json_object(raw_text):
    text = str(raw_text or "").strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if len(lines) >= 3:
            text = "\n".join(lines[1:-1]).strip()
    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end > start:
        return json.loads(text[start : end + 1])
    return json.loads(text)


def call_groq_json(system_prompt, user_prompt, eval_type, ref_key, consent_level="summary", force_refresh=False):
    if not force_refresh:
        cached = get_cached_evaluation(ref_key)
        if cached:
            return cached

    cfg = get_ai_config()
    if not cfg.is_enabled:
        return None

    ready_keys = list_ready_groq_keys(cfg)
    if not ready_keys:
        return None

    timeout_sec = int(current_app.config.get("GROQ_TIMEOUT_SECONDS", 25))
    models_to_try = [cfg.primary_model]
    if cfg.fallback_model and cfg.fallback_model != cfg.primary_model:
        models_to_try.append(cfg.fallback_model)

    for key_obj in ready_keys:
        raw_key = _decrypt_key(key_obj)
        if not raw_key:
            continue

        for model_name in models_to_try:
            t0 = time.perf_counter()
            try:
                resp = requests.post(
                    f"{GROQ_BASE_URL}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {raw_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": model_name,
                        "temperature": 0.45,
                        "response_format": {"type": "json_object"},
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                    },
                    timeout=timeout_sec,
                )
                latency_ms = int((time.perf_counter() - t0) * 1000)

                if resp.status_code == 429:
                    key_obj.cooldown_until = utcnow() + timedelta(minutes=5)
                    key_obj.last_test_status = "cooldown"
                    key_obj.last_test_message = "Tạm nghỉ 5 phút do chạm giới hạn tần suất (429)."
                    db.session.commit()
                    break

                if resp.status_code in (401, 403):
                    key_obj.last_test_status = "error"
                    key_obj.last_test_message = f"Khóa không hợp lệ (HTTP {resp.status_code})."
                    key_obj.cooldown_until = utcnow() + timedelta(minutes=30)
                    db.session.commit()
                    break

                if resp.status_code != 200:
                    continue

                body = resp.json() or {}
                content = (((body.get("choices") or [{}])[0]).get("message") or {}).get("content") or ""
                parsed = _extract_json_object(content)
                usage = body.get("usage") or {}

                _reset_daily_usage_if_needed(key_obj)
                key_obj.usage_today += 1
                key_obj.usage_total += 1
                key_obj.last_used_at = utcnow()
                key_obj.last_latency_ms = latency_ms
                key_obj.last_test_status = "ok"
                cfg.last_rotated_key_id = key_obj.id

                existing = AIEvaluation.query.filter_by(ref_key=ref_key).first()
                if existing is None:
                    existing = AIEvaluation(
                        eval_type=eval_type,
                        ref_key=ref_key,
                        provider="groq",
                        model_name=model_name,
                        api_key_id=key_obj.id,
                        consent_level=consent_level,
                        prompt_tokens=int(usage.get("prompt_tokens") or 0),
                        completion_tokens=int(usage.get("completion_tokens") or 0),
                        latency_ms=latency_ms,
                        result_json=json.dumps(parsed, ensure_ascii=False),
                        status="success",
                        error_message=None,
                    )
                    db.session.add(existing)
                else:
                    existing.model_name = model_name
                    existing.api_key_id = key_obj.id
                    existing.consent_level = consent_level
                    existing.prompt_tokens = int(usage.get("prompt_tokens") or 0)
                    existing.completion_tokens = int(usage.get("completion_tokens") or 0)
                    existing.latency_ms = latency_ms
                    existing.result_json = json.dumps(parsed, ensure_ascii=False)
                    existing.status = "success"
                    existing.error_message = None
                    existing.created_at = utcnow()

                db.session.commit()
                return parsed
            except Exception:
                continue

    return None
