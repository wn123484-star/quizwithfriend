import json
import time
from datetime import date, datetime, timedelta, timezone
import requests
from flask import current_app
from app.extensions import db
from app.models.system import AIApiKey, AIConfig, AIEvaluation
from app.utils.crypto import decrypt_secret

GROQ_BASE_URL = "https://api.groq.com/openai/v1"


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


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


def test_groq_api_key(key_obj):
    raw_key = _decrypt_key(key_obj)
    if not raw_key:
        key_obj.last_test_status = "error"
        key_obj.last_test_message = "Không giải mã được khóa API."
        key_obj.last_tested_at = utcnow()
        db.session.commit()
        return False, key_obj.last_test_message, [], 0

    t0 = time.perf_counter()
    try:
        resp = requests.get(
            f"{GROQ_BASE_URL}/models",
            headers={"Authorization": f"Bearer {raw_key}"},
            timeout=10,
        )
        latency_ms = int((time.perf_counter() - t0) * 1000)
        if resp.status_code == 200:
            data = resp.json() or {}
            models = sorted(
                {
                    str(m.get("id")).strip()
                    for m in (data.get("data") or [])
                    if m.get("id") and "whisper" not in str(m.get("id")).lower()
                }
            )
            key_obj.last_test_status = "ok"
            key_obj.last_test_message = f"Kết nối thành công ({len(models)} mô hình khả dụng)."
            key_obj.last_latency_ms = latency_ms
            key_obj.last_tested_at = utcnow()
            key_obj.cooldown_until = None
            db.session.commit()
            return True, key_obj.last_test_message, models, latency_ms

        err_msg = f"HTTP {resp.status_code}: {resp.text[:160]}"
        key_obj.last_test_status = "error"
        key_obj.last_test_message = err_msg
        key_obj.last_latency_ms = latency_ms
        key_obj.last_tested_at = utcnow()
        db.session.commit()
        return False, err_msg, [], latency_ms
    except Exception as exc:
        latency_ms = int((time.perf_counter() - t0) * 1000)
        key_obj.last_test_status = "error"
        key_obj.last_test_message = str(exc)[:240]
        key_obj.last_latency_ms = latency_ms
        key_obj.last_tested_at = utcnow()
        db.session.commit()
        return False, key_obj.last_test_message, [], latency_ms


def fetch_and_save_groq_models():
    cfg = get_ai_config()
    keys = list_ready_groq_keys(cfg)
    if not keys:
        keys = AIApiKey.query.filter_by(provider="groq", is_active=True).all()
    if not keys:
        return False, [], "Chưa có Groq API Key nào đang hoạt động."

    for key_obj in keys:
        ok, msg, models, _ = test_groq_api_key(key_obj)
        if ok and models:
            cfg.available_models_json = json.dumps(models, ensure_ascii=False)
            cfg.updated_at = utcnow()
            db.session.commit()
            return True, models, None
    return False, [], "Không thể tải danh sách mô hình từ các key hiện có."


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
                        "temperature": 0.55,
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
