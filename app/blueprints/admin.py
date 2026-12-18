import json
from functools import wraps
from pathlib import Path
from flask import Blueprint, current_app, flash, g, jsonify, redirect, render_template, request, url_for
from app.extensions import db
from app.models.bank import Category, Question
from app.models.system import AIApiKey
from app.models.user import User
from app.services.admin_service import (
    add_groq_keys_bulk,
    build_admin_analytics,
    cleanup_stale_guests,
    list_audit_logs,
    list_guests_paginated,
    list_questions_paginated,
    list_users_paginated,
    serialize_groq_key,
    update_question_admin,
)
from app.services.auth_service import log_audit
from app.services.bank_importer import sync_question_banks_dir
from app.services.evaluation_service import EVALUATION_CRITERIA
from app.services.groq_service import (
    clear_evaluation_cache,
    fetch_and_save_groq_models,
    get_ai_config,
    run_admin_test_prompt,
    test_groq_api_key,
    utcnow,
)

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def staff_required(view_func):
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if not g.current_user or not g.current_user.is_staff():
            if request.path.startswith("/admin/api/"):
                return jsonify({"ok": False, "error": "Bạn không có quyền truy cập khu vực quản trị."}), 403
            flash("Bạn cần tài khoản Quản trị viên hoặc Điều phối để truy cập trang này.", "warning")
            return redirect(url_for("main.home"))
        return view_func(*args, **kwargs)
    return wrapped


def admin_only(view_func):
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if not g.current_user or not g.current_user.is_admin():
            return jsonify({"ok": False, "error": "Thao tác này chỉ dành cho Quản trị viên cao nhất."}), 403
        return view_func(*args, **kwargs)
    return wrapped


@admin_bp.route("")
@admin_bp.route("/")
@staff_required
def dashboard():
    categories = Category.query.order_by(Category.display_order.asc(), Category.name.asc()).all()
    return render_template("admin/dashboard.html", categories=categories)


@admin_bp.route("/api/analytics", methods=["GET"])
@staff_required
def api_analytics():
    return jsonify({"ok": True, "analytics": build_admin_analytics()})


@admin_bp.route("/api/questions", methods=["GET"])
@staff_required
def api_list_questions():
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 20, type=int)
    search = request.args.get("search", "").strip()
    category_id = request.args.get("category_id", type=int)
    status_filter = request.args.get("status", "all").strip()
    data = list_questions_paginated(page=page, per_page=per_page, search=search, category_id=category_id, status_filter=status_filter)
    return jsonify({"ok": True, **data})


@admin_bp.route("/api/questions/<int:qid>/toggle", methods=["POST"])
@staff_required
def api_toggle_question(qid):
    q = db.session.get(Question, qid)
    if not q:
        return jsonify({"ok": False, "error": "Không tìm thấy câu hỏi."}), 404
    q.is_active = not bool(q.is_active)
    q.updated_at = utcnow()
    db.session.commit()
    log_audit("admin_toggle_question", "question", q.id, json.dumps({"is_active": q.is_active}))
    return jsonify({"ok": True, "id": q.id, "is_active": q.is_active})


@admin_bp.route("/api/questions/<int:qid>", methods=["PUT", "POST"])
@staff_required
def api_update_question(qid):
    data = request.get_json(silent=True) or {}
    q, err = update_question_admin(qid, data)
    if err:
        return jsonify({"ok": False, "error": err}), 400
    log_audit("admin_update_question", "question", q.id)
    return jsonify({"ok": True, "id": q.id})


@admin_bp.route("/api/banks/sync", methods=["POST"])
@staff_required
def api_sync_banks():
    data = request.get_json(silent=True) or {}
    force = bool(data.get("force", True))
    banks_dir = Path(current_app.root_path).parent / current_app.config.get("QUESTION_BANKS_DIR", "data/question_banks")
    results = sync_question_banks_dir(banks_dir, force=force)
    log_audit("admin_sync_banks", "bank", "all", json.dumps({"force": force, "count": len(results)}))
    return jsonify({"ok": True, "results": results})


@admin_bp.route("/api/users", methods=["GET"])
@staff_required
def api_list_users():
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 20, type=int)
    search = request.args.get("search", "").strip()
    role_filter = request.args.get("role", "all").strip()
    data = list_users_paginated(page=page, per_page=per_page, search=search, role_filter=role_filter)
    return jsonify({"ok": True, **data})


@admin_bp.route("/api/guests", methods=["GET"])
@staff_required
def api_list_guests():
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 20, type=int)
    search = request.args.get("search", "").strip()
    status_filter = request.args.get("status", "all").strip()
    data = list_guests_paginated(page=page, per_page=per_page, search=search, status_filter=status_filter)
    return jsonify({"ok": True, **data})


@admin_bp.route("/api/guests/cleanup", methods=["POST"])
@admin_only
def api_cleanup_guests():
    data = request.get_json(silent=True) or {}
    days = int(data.get("days") or 30)
    deleted = cleanup_stale_guests(days=days)
    log_audit("admin_cleanup_guests", "guest_session", "stale", json.dumps({"days": days, "deleted": deleted}))
    return jsonify({"ok": True, "deleted": deleted})


@admin_bp.route("/api/users/<int:uid>/update", methods=["POST"])
@admin_only
def api_update_user(uid):
    target = db.session.get(User, uid)
    if not target:
        return jsonify({"ok": False, "error": "Không tìm thấy người dùng."}), 404
    if target.id == g.current_user.id:
        return jsonify({"ok": False, "error": "Không thể tự thay đổi quyền hoặc khóa chính mình."}), 400

    data = request.get_json(silent=True) or {}
    new_role = data.get("role", target.role)
    new_active = bool(data["is_active"]) if "is_active" in data else bool(target.is_active)

    if target.role == "admin" and (new_role != "admin" or not new_active):
        other_admins = User.query.filter(User.role == "admin", User.is_active.is_(True), User.id != target.id).count()
        if other_admins == 0:
            return jsonify({"ok": False, "error": "Không thể hạ quyền hoặc khóa Quản trị viên duy nhất cuối cùng."}), 400

    if new_role in ("user", "mod", "admin"):
        target.role = new_role
    target.is_active = new_active
    db.session.commit()
    log_audit("admin_update_user", "user", target.id, json.dumps({"role": target.role, "is_active": target.is_active}))
    return jsonify({"ok": True, "id": target.id, "role": target.role, "is_active": target.is_active})


@admin_bp.route("/api/ai/config", methods=["GET"])
@admin_only
def api_get_ai_config():
    cfg = get_ai_config()
    try:
        models = json.loads(cfg.available_models_json or "[]")
    except Exception:
        models = []
    keys = AIApiKey.query.filter_by(provider="groq").order_by(AIApiKey.priority.asc(), AIApiKey.id.asc()).all()
    return jsonify(
        {
            "ok": True,
            "config": {
                "is_enabled": bool(cfg.is_enabled),
                "require_mutual_reveal": bool(cfg.require_mutual_reveal),
                "allow_guests": bool(cfg.allow_guests),
                "primary_model": cfg.primary_model,
                "fallback_model": cfg.fallback_model,
                "available_models": models,
                "tone_preset": cfg.tone_preset,
                "daily_limit_per_user": cfg.daily_limit_per_user,
                "rotation_strategy": cfg.rotation_strategy,
            },
            "keys": [serialize_groq_key(k) for k in keys],
            "criteria": EVALUATION_CRITERIA,
        }
    )


@admin_bp.route("/api/ai/config", methods=["POST"])
@admin_only
def api_save_ai_config():
    cfg = get_ai_config()
    data = request.get_json(silent=True) or {}
    if "is_enabled" in data:
        cfg.is_enabled = bool(data["is_enabled"])
    if "require_mutual_reveal" in data:
        cfg.require_mutual_reveal = bool(data["require_mutual_reveal"])
    if "allow_guests" in data:
        cfg.allow_guests = bool(data["allow_guests"])
    if data.get("primary_model"):
        cfg.primary_model = str(data["primary_model"]).strip()[:100]
    if data.get("fallback_model"):
        cfg.fallback_model = str(data["fallback_model"]).strip()[:100]
    if data.get("tone_preset"):
        cfg.tone_preset = str(data["tone_preset"]).strip()[:32]
    if "daily_limit_per_user" in data:
        cfg.daily_limit_per_user = max(1, min(int(data["daily_limit_per_user"] or 5), 100))
    if data.get("rotation_strategy") in ("round_robin", "priority"):
        cfg.rotation_strategy = data["rotation_strategy"]
    cfg.updated_at = utcnow()
    db.session.commit()
    log_audit("admin_update_ai_config", "ai_config", cfg.id, json.dumps({"primary": cfg.primary_model, "enabled": cfg.is_enabled}))
    return jsonify({"ok": True})


@admin_bp.route("/api/ai/cache/clear", methods=["POST"])
@admin_only
def api_clear_ai_cache():
    cleared = clear_evaluation_cache()
    log_audit("admin_clear_ai_cache", "ai_evaluation", "all", json.dumps({"cleared": cleared}))
    return jsonify({"ok": True, "cleared": cleared})


@admin_bp.route("/api/ai/keys", methods=["POST"])
@admin_only
def api_add_ai_keys():
    data = request.get_json(silent=True) or {}
    created, err = add_groq_keys_bulk(
        raw_keys_text=data.get("raw_keys", ""),
        label_prefix=data.get("label", "Groq Key"),
        priority=data.get("priority", 10),
        secret_key=current_app.config["SECRET_KEY"],
    )
    if err:
        return jsonify({"ok": False, "error": err}), 400
    log_audit("admin_add_groq_keys", "ai_api_key", ",".join(str(k.id) for k in created))
    return jsonify({"ok": True, "added_count": len(created), "keys": [serialize_groq_key(k) for k in created]})


@admin_bp.route("/api/ai/keys/<int:kid>/test", methods=["POST"])
@admin_only
def api_test_ai_key(kid):
    key_obj = db.session.get(AIApiKey, kid)
    if not key_obj:
        return jsonify({"ok": False, "error": "Không tìm thấy API Key."}), 404
    res = test_groq_api_key(key_obj, run_chat_test=True)
    return jsonify(
        {
            "ok": res["ok"],
            "message": res["message"],
            "models": res["models"],
            "models_count": len(res["models"]),
            "latency_ms": res["latency_ms"],
            "tested_model": res["tested_model"],
            "sample_output": res["sample_output"],
            "total_tokens": res["total_tokens"],
            "key": serialize_groq_key(key_obj),
        }
    )


@admin_bp.route("/api/ai/test-prompt", methods=["POST"])
@admin_only
def api_test_ai_prompt():
    data = request.get_json(silent=True) or {}
    res = run_admin_test_prompt(
        model_name=data.get("model"),
        prompt_text=data.get("prompt"),
    )
    status = 200 if res.get("ok") else 400
    return jsonify(res), status


@admin_bp.route("/api/ai/keys/<int:kid>/toggle", methods=["POST"])
@admin_only
def api_toggle_ai_key(kid):
    key_obj = db.session.get(AIApiKey, kid)
    if not key_obj:
        return jsonify({"ok": False, "error": "Không tìm thấy API Key."}), 404
    key_obj.is_active = not bool(key_obj.is_active)
    if key_obj.is_active:
        key_obj.cooldown_until = None
    db.session.commit()
    log_audit("admin_toggle_groq_key", "ai_api_key", key_obj.id, json.dumps({"is_active": key_obj.is_active}))
    return jsonify({"ok": True, "key": serialize_groq_key(key_obj)})


@admin_bp.route("/api/ai/keys/<int:kid>", methods=["DELETE"])
@admin_only
def api_delete_ai_key(kid):
    key_obj = db.session.get(AIApiKey, kid)
    if not key_obj:
        return jsonify({"ok": False, "error": "Không tìm thấy API Key."}), 404
    db.session.delete(key_obj)
    db.session.commit()
    log_audit("admin_delete_groq_key", "ai_api_key", kid)
    return jsonify({"ok": True})


@admin_bp.route("/api/ai/models/fetch", methods=["POST"])
@admin_only
def api_fetch_ai_models():
    ok, models, err = fetch_and_save_groq_models()
    if not ok:
        return jsonify({"ok": False, "error": err}), 400
    log_audit("admin_fetch_groq_models", "ai_config", "1", json.dumps({"models_count": len(models)}))
    return jsonify({"ok": True, "models": models})


@admin_bp.route("/api/audit-logs", methods=["GET"])
@staff_required
def api_audit_logs():
    limit = request.args.get("limit", 40, type=int)
    return jsonify({"ok": True, "logs": list_audit_logs(limit=limit)})
