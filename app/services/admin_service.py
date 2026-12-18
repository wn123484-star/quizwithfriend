from datetime import date, timedelta
from sqlalchemy import desc, func
from app.extensions import db
from app.models.bank import Category, ImportBatch, Question, QuestionOption
from app.models.live import LiveRoom
from app.models.quiz import ComparisonConsent, QuizAttempt, QuizRoom
from app.models.schedule import RetakeSchedule
from app.models.system import AIApiKey, AIEvaluation, AuditLog
from app.models.user import GuestSession, SiteVisitor, User
from app.services.groq_service import get_ai_config, utcnow
from app.utils.crypto import encrypt_secret, mask_api_key, sha256_text
from app.utils.themes import format_vn_time, to_vn_time


def _summarize_user_agent(ua_str):
    s = str(ua_str or "")
    low = s.lower()
    device = "Di động" if any(k in low for k in ("mobile", "android", "iphone", "ipad")) else "Máy tính"
    if "edg/" in low:
        browser = "Edge"
    elif "chrome/" in low and "safari/" in low:
        browser = "Chrome"
    elif "firefox/" in low:
        browser = "Firefox"
    elif "safari/" in low:
        browser = "Safari"
    else:
        browser = "Khác"
    return f"{device} · {browser}"


def build_admin_analytics():
    now = utcnow()
    seven_days_ago = now - timedelta(days=6)

    total_users = User.query.count()
    active_users = User.query.filter_by(is_active=True).count()
    total_guests = GuestSession.query.count()
    converted_guests = GuestSession.query.filter(GuestSession.claimed_by_user_id.isnot(None)).count()
    guest_conversion_rate = round((converted_guests / total_guests) * 100, 1) if total_guests else 0.0

    today_visitors = SiteVisitor.query.filter_by(visit_date=date.today()).count()
    total_visitors = SiteVisitor.query.count()

    total_rooms = QuizRoom.query.count()
    total_attempts = QuizAttempt.query.count()
    completed_attempts = QuizAttempt.query.filter_by(status="completed").count()
    completion_rate = round((completed_attempts / total_attempts) * 100, 1) if total_attempts else 0.0
    active_questions = Question.query.filter_by(is_active=True).count()
    total_questions = Question.query.count()
    total_categories = Category.query.count()

    vn_today = to_vn_time(now).date()
    day_keys = [(vn_today - timedelta(days=i)) for i in range(6, -1, -1)]
    day_map = {d.isoformat(): {"label": d.strftime("%d/%m"), "started": 0, "completed": 0} for d in day_keys}

    recent_atts = QuizAttempt.query.filter(QuizAttempt.started_at >= seven_days_ago - timedelta(days=1)).all()
    for att in recent_atts:
        if att.started_at:
            d_key = to_vn_time(att.started_at).date().isoformat()
            if d_key in day_map:
                day_map[d_key]["started"] += 1
        if att.completed_at:
            c_key = to_vn_time(att.completed_at).date().isoformat()
            if c_key in day_map:
                day_map[c_key]["completed"] += 1

    daily_activity = [day_map[d.isoformat()] for d in day_keys]

    cat_rows = (
        db.session.query(Category.name, func.count(Question.id))
        .outerjoin(Question, (Question.category_id == Category.id) & (Question.is_active.is_(True)))
        .group_by(Category.id, Category.name)
        .order_by(desc(func.count(Question.id)), Category.name.asc())
        .all()
    )
    category_distribution = [{"name": name, "count": int(cnt)} for name, cnt in cat_rows]

    total_consents = ComparisonConsent.query.count()
    mutual_unlocked = ComparisonConsent.query.filter_by(a_consent=True, b_consent=True).count()
    mutual_reveal_rate = round((mutual_unlocked / total_consents) * 100, 1) if total_consents else 0.0
    avg_match = db.session.query(func.avg(ComparisonConsent.match_percent)).scalar()
    avg_match_percent = round(float(avg_match), 1) if avg_match is not None else 0.0
    tts_attempts = QuizAttempt.query.filter_by(used_tts=True).count()
    auto_adv_attempts = QuizAttempt.query.filter_by(used_auto_advance=True).count()

    live_total = LiveRoom.query.count()
    live_active = LiveRoom.query.filter(LiveRoom.status.in_(["LOBBY", "IN_ROUND", "INTERMISSION"])).count()
    live_finished = LiveRoom.query.filter_by(status="FINISHED").count()
    sched_total = RetakeSchedule.query.count()
    sched_completed = RetakeSchedule.query.filter_by(status="completed").count()
    sched_pending = RetakeSchedule.query.filter(
        RetakeSchedule.status.in_(["pending_accept", "scheduled", "open", "waiting_partner"])
    ).count()

    cfg = get_ai_config()
    all_keys = AIApiKey.query.filter_by(provider="groq").all()
    keys_active = sum(1 for k in all_keys if k.is_active)
    keys_cooldown = sum(1 for k in all_keys if k.is_active and k.cooldown_until and k.cooldown_until > now)
    eval_total = AIEvaluation.query.filter_by(status="success").count()
    avg_latency = db.session.query(func.avg(AIEvaluation.latency_ms)).filter_by(status="success").scalar()
    total_prompt_tokens = db.session.query(func.sum(AIEvaluation.prompt_tokens)).scalar() or 0
    total_comp_tokens = db.session.query(func.sum(AIEvaluation.completion_tokens)).scalar() or 0

    recent_batches = ImportBatch.query.order_by(desc(ImportBatch.imported_at)).limit(6).all()
    batches_payload = [
        {
            "id": b.id,
            "pack_code": b.pack_code,
            "filename": b.filename,
            "total_rows": b.total_rows,
            "inserted_count": b.inserted_count,
            "updated_count": b.updated_count,
            "status": b.status,
            "imported_at": format_vn_time(b.imported_at, "%H:%M %d/%m/%Y"),
        }
        for b in recent_batches
    ]

    return {
        "growth": {
            "total_users": total_users,
            "active_users": active_users,
            "total_guests": total_guests,
            "converted_guests": converted_guests,
            "guest_conversion_rate": guest_conversion_rate,
            "today_visitors": today_visitors,
            "total_visitors": total_visitors,
            "total_rooms": total_rooms,
            "total_attempts": total_attempts,
            "completed_attempts": completed_attempts,
            "completion_rate": completion_rate,
            "active_questions": active_questions,
            "total_questions": total_questions,
            "total_categories": total_categories,
        },
        "daily_activity": daily_activity,
        "category_distribution": category_distribution,
        "engagement": {
            "total_consents": total_consents,
            "mutual_unlocked": mutual_unlocked,
            "mutual_reveal_rate": mutual_reveal_rate,
            "avg_match_percent": avg_match_percent,
            "tts_attempts": tts_attempts,
            "auto_adv_attempts": auto_adv_attempts,
        },
        "modes": {
            "live_total": live_total,
            "live_active": live_active,
            "live_finished": live_finished,
            "sched_total": sched_total,
            "sched_completed": sched_completed,
            "sched_pending": sched_pending,
        },
        "ai_engine": {
            "is_enabled": bool(cfg.is_enabled),
            "primary_model": cfg.primary_model,
            "fallback_model": cfg.fallback_model,
            "keys_total": len(all_keys),
            "keys_active": keys_active,
            "keys_cooldown": keys_cooldown,
            "eval_total": eval_total,
            "avg_latency_ms": int(round(float(avg_latency))) if avg_latency else 0,
            "total_tokens": int(total_prompt_tokens) + int(total_comp_tokens),
        },
        "recent_batches": batches_payload,
    }


def list_questions_paginated(page=1, per_page=20, search="", category_id=None, status_filter="all"):
    safe_page = max(1, int(page or 1))
    safe_per = max(5, min(int(per_page or 20), 100))

    query = Question.query.join(Category, Question.category_id == Category.id)
    q_str = str(search or "").strip()
    if q_str:
        like_pat = f"%{q_str}%"
        query = query.filter(
            (Question.question_text.ilike(like_pat))
            | (Question.external_uid.ilike(like_pat))
            | (Category.name.ilike(like_pat))
        )
    if category_id:
        query = query.filter(Question.category_id == int(category_id))
    if status_filter == "active":
        query = query.filter(Question.is_active.is_(True))
    elif status_filter == "inactive":
        query = query.filter(Question.is_active.is_(False))

    total = query.count()
    items = (
        query.order_by(Question.id.desc())
        .offset((safe_page - 1) * safe_per)
        .limit(safe_per)
        .all()
    )

    return {
        "page": safe_page,
        "per_page": safe_per,
        "total": total,
        "pages": max(1, (total + safe_per - 1) // safe_per),
        "items": [
            {
                "id": q.id,
                "external_uid": q.external_uid,
                "pack_code": q.pack_code,
                "category_id": q.category_id,
                "category_name": q.category.name if q.category else "",
                "question_text": q.question_text,
                "is_active": bool(q.is_active),
                "options": [o.option_text for o in q.options],
                "updated_at": format_vn_time(q.updated_at, "%H:%M %d/%m/%Y"),
            }
            for q in items
        ],
    }


def update_question_admin(question_id, data):
    q = db.session.get(Question, int(question_id))
    if not q:
        return None, "Không tìm thấy câu hỏi."

    new_text = str(data.get("question_text") or "").strip()
    if len(new_text) < 5:
        return None, "Nội dung câu hỏi quá ngắn."

    cat_id = data.get("category_id")
    if cat_id is not None:
        cat = db.session.get(Category, int(cat_id))
        if not cat:
            return None, "Chủ đề không tồn tại."
        q.category_id = cat.id

    q.question_text = new_text
    q.question_hash = sha256_text(new_text.lower())
    if "is_active" in data:
        q.is_active = bool(data["is_active"])

    raw_opts = data.get("options")
    if isinstance(raw_opts, list):
        clean_opts = [str(o or "").strip() for o in raw_opts if str(o or "").strip()]
        if len(clean_opts) < 2:
            return None, "Câu hỏi cần ít nhất 2 phương án trả lời."
        for old_opt in list(q.options):
            db.session.delete(old_opt)
        db.session.flush()
        for idx, opt_text in enumerate(clean_opts[:6]):
            q.options.append(QuestionOption(option_index=idx, option_text=opt_text))

    q.updated_at = utcnow()
    db.session.commit()
    return q, None


def list_users_paginated(page=1, per_page=20, search="", role_filter="all"):
    safe_page = max(1, int(page or 1))
    safe_per = max(5, min(int(per_page or 20), 100))

    query = User.query
    q_str = str(search or "").strip()
    if q_str:
        like_pat = f"%{q_str}%"
        query = query.filter(
            (User.username.ilike(like_pat))
            | (User.display_name.ilike(like_pat))
            | (User.email.ilike(like_pat))
        )
    if role_filter in ("admin", "mod", "user"):
        query = query.filter(User.role == role_filter)

    total = query.count()
    users = (
        query.order_by(User.id.desc())
        .offset((safe_page - 1) * safe_per)
        .limit(safe_per)
        .all()
    )

    return {
        "page": safe_page,
        "per_page": safe_per,
        "total": total,
        "pages": max(1, (total + safe_per - 1) // safe_per),
        "items": [
            {
                "id": u.id,
                "username": u.username,
                "email": u.email,
                "display_name": u.display_name,
                "role": u.role,
                "is_active": bool(u.is_active),
                "created_at": format_vn_time(u.created_at, "%d/%m/%Y"),
                "last_login_at": format_vn_time(u.last_login_at, "%H:%M %d/%m/%Y") if u.last_login_at else "Chưa có",
            }
            for u in users
        ],
    }


def list_guests_paginated(page=1, per_page=20, search="", status_filter="all"):
    safe_page = max(1, int(page or 1))
    safe_per = max(5, min(int(per_page or 20), 100))

    query = GuestSession.query
    q_str = str(search or "").strip()
    if q_str:
        like_pat = f"%{q_str}%"
        query = query.filter(GuestSession.display_name.ilike(like_pat))
    if status_filter == "active":
        query = query.filter(GuestSession.claimed_by_user_id.is_(None))
    elif status_filter == "converted":
        query = query.filter(GuestSession.claimed_by_user_id.isnot(None))

    total = query.count()
    guests = (
        query.order_by(desc(GuestSession.last_seen_at), desc(GuestSession.id))
        .offset((safe_page - 1) * safe_per)
        .limit(safe_per)
        .all()
    )

    guest_ids = [g_obj.id for g_obj in guests]
    att_counts = {}
    if guest_ids:
        rows = (
            db.session.query(QuizAttempt.guest_session_id, func.count(QuizAttempt.id))
            .filter(QuizAttempt.guest_session_id.in_(guest_ids))
            .group_by(QuizAttempt.guest_session_id)
            .all()
        )
        att_counts = {gid: int(cnt) for gid, cnt in rows}

    claimed_uids = {g_obj.claimed_by_user_id for g_obj in guests if g_obj.claimed_by_user_id}
    u_map = {u.id: u.username for u in User.query.filter(User.id.in_(claimed_uids)).all()} if claimed_uids else {}

    return {
        "page": safe_page,
        "per_page": safe_per,
        "total": total,
        "pages": max(1, (total + safe_per - 1) // safe_per),
        "today_visitors": SiteVisitor.query.filter_by(visit_date=date.today()).count(),
        "total_visitors": SiteVisitor.query.count(),
        "items": [
            {
                "id": g_obj.id,
                "display_name": g_obj.display_name,
                "device_summary": _summarize_user_agent(g_obj.user_agent),
                "attempts_count": att_counts.get(g_obj.id, 0),
                "is_converted": g_obj.claimed_by_user_id is not None,
                "claimed_username": u_map.get(g_obj.claimed_by_user_id, ""),
                "created_at": format_vn_time(g_obj.created_at, "%H:%M %d/%m/%Y"),
                "last_seen_at": format_vn_time(g_obj.last_seen_at, "%H:%M %d/%m/%Y"),
            }
            for g_obj in guests
        ],
    }


def cleanup_stale_guests(days=30):
    cutoff = utcnow() - timedelta(days=max(1, int(days or 30)))
    candidates = GuestSession.query.filter(
        GuestSession.claimed_by_user_id.is_(None),
        GuestSession.last_seen_at < cutoff,
    ).all()
    deleted = 0
    for g_obj in candidates:
        has_attempts = QuizAttempt.query.filter_by(guest_session_id=g_obj.id).first() is not None
        if not has_attempts:
            db.session.delete(g_obj)
            deleted += 1
    db.session.commit()
    return deleted


def serialize_groq_key(k):
    now = utcnow()
    in_cooldown = bool(k.cooldown_until and k.cooldown_until > now)
    return {
        "id": k.id,
        "label": k.label,
        "masked_key": k.masked_key,
        "is_active": bool(k.is_active),
        "priority": k.priority,
        "usage_today": k.usage_today,
        "usage_total": k.usage_total,
        "in_cooldown": in_cooldown,
        "cooldown_until": format_vn_time(k.cooldown_until, "%H:%M %d/%m") if in_cooldown else "",
        "last_test_status": k.last_test_status,
        "last_test_message": k.last_test_message or "",
        "last_latency_ms": k.last_latency_ms,
        "last_tested_at": format_vn_time(k.last_tested_at, "%H:%M %d/%m") if k.last_tested_at else "",
        "last_used_at": format_vn_time(k.last_used_at, "%H:%M %d/%m") if k.last_used_at else "",
    }


def add_groq_keys_bulk(raw_keys_text, label_prefix, priority, secret_key):
    lines = [
        part.strip()
        for line in str(raw_keys_text or "").replace(";", "\n").replace(",", "\n").splitlines()
        for part in [line.strip()]
        if part.strip()
    ]
    if not lines:
        return [], "Vui lòng nhập ít nhất một Groq API Key."

    base_label = str(label_prefix or "Groq Key").strip()[:60] or "Groq Key"
    base_prio = int(priority or 10)
    created = []
    for idx, raw_k in enumerate(lines, start=1):
        lbl = f"{base_label} #{idx}" if len(lines) > 1 else base_label
        obj = AIApiKey(
            label=lbl,
            encrypted_key=encrypt_secret(raw_k, secret_key),
            masked_key=mask_api_key(raw_k),
            provider="groq",
            is_active=True,
            priority=base_prio + (idx - 1) * 5,
        )
        db.session.add(obj)
        db.session.flush()
        created.append(obj)
    db.session.commit()
    return created, None


def list_audit_logs(limit=40):
    rows = AuditLog.query.order_by(desc(AuditLog.created_at)).limit(int(limit or 40)).all()
    user_ids = {r.actor_user_id for r in rows if r.actor_user_id}
    u_map = {u.id: u.username for u in User.query.filter(User.id.in_(user_ids)).all()} if user_ids else {}
    return [
        {
            "id": r.id,
            "actor": u_map.get(r.actor_user_id, "Hệ thống"),
            "action": r.action,
            "target_type": r.target_type or "",
            "target_id": r.target_id or "",
            "detail": r.detail_json or "",
            "ip_address": r.ip_address or "",
            "created_at": format_vn_time(r.created_at, "%H:%M:%S %d/%m/%Y"),
        }
        for r in rows
    ]
