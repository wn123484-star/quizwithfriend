import hashlib
from datetime import date
from flask import Blueprint, g, jsonify, render_template, request
from sqlalchemy import desc
from app.extensions import db
from app.models.bank import Category, Question
from app.models.quiz import AttemptAnswer, ComparisonConsent, QuizAttempt, QuizRoom, ShareGroup
from app.models.schedule import RetakeSchedule
from app.services.quiz_engine import is_attempt_owner
from app.utils.themes import THEMES

main_bp = Blueprint("main", __name__)

EXCLUDED_DAILY_KEYWORDS = ("tình yêu", "crush", "hẹn hò", "người yêu", "tình cảm")


def _pick_daily_question():
    rows = (
        db.session.query(Question.id, Category.name)
        .join(Category, Question.category_id == Category.id)
        .filter(Question.is_active.is_(True))
        .order_by(Question.id.asc())
        .all()
    )
    if not rows:
        return None

    casual_ids = [
        qid
        for qid, cat_name in rows
        if not any(kw in str(cat_name or "").lower() for kw in EXCLUDED_DAILY_KEYWORDS)
    ]
    pool_ids = casual_ids if casual_ids else [qid for qid, _ in rows]

    day_key = date.today().isoformat()
    digest = int(hashlib.sha256(day_key.encode("utf-8")).hexdigest(), 16)
    chosen_id = pool_ids[digest % len(pool_ids)]
    return db.session.get(Question, chosen_id)


@main_bp.route("/")
def home():
    total_questions = Question.query.filter_by(is_active=True).count()
    total_categories = Category.query.count()
    daily_question = _pick_daily_question()

    ongoing_attempt = None
    if g.current_user:
        ongoing_attempt = (
            QuizAttempt.query.filter_by(user_id=g.current_user.id, status="in_progress", hidden_by_owner=False)
            .order_by(desc(QuizAttempt.last_activity_at))
            .first()
        )
    elif g.current_guest:
        ongoing_attempt = (
            QuizAttempt.query.filter_by(guest_session_id=g.current_guest.id, status="in_progress", hidden_by_owner=False)
            .order_by(desc(QuizAttempt.last_activity_at))
            .first()
        )

    upcoming_schedules = []
    if g.current_user:
        upcoming_schedules = (
            RetakeSchedule.query.filter(
                (
                    (RetakeSchedule.user_a_id == g.current_user.id) & (RetakeSchedule.hidden_by_a.is_(False))
                )
                | (
                    (RetakeSchedule.user_b_id == g.current_user.id) & (RetakeSchedule.hidden_by_b.is_(False))
                ),
                RetakeSchedule.status.in_(["pending_accept", "scheduled", "open", "waiting_partner"]),
            )
            .order_by(RetakeSchedule.scheduled_for.asc())
            .limit(3)
            .all()
        )

    return render_template(
        "home.html",
        total_questions=total_questions,
        total_categories=total_categories,
        daily_question=daily_question,
        ongoing_attempt=ongoing_attempt,
        upcoming_schedules=upcoming_schedules,
        themes=THEMES,
    )


@main_bp.route("/history")
def history():
    tab = request.args.get("tab", "all").strip()
    attempts = []
    schedules = []

    if g.current_user:
        query = (
            QuizAttempt.query.filter_by(user_id=g.current_user.id, hidden_by_owner=False)
            .outerjoin(ShareGroup, QuizAttempt.share_group_id == ShareGroup.id)
            .join(QuizRoom, QuizAttempt.room_id == QuizRoom.id)
        )
        if tab == "quick":
            query = query.filter((ShareGroup.group_type == "quick_share") | (QuizAttempt.share_group_id.is_(None)))
        elif tab == "live":
            query = query.filter(ShareGroup.group_type == "live_room")
        elif tab == "schedule":
            query = query.filter(QuizAttempt.schedule_id.isnot(None))
        attempts = query.order_by(desc(QuizAttempt.last_activity_at)).limit(50).all()

        schedules = (
            RetakeSchedule.query.filter(
                (
                    (RetakeSchedule.user_a_id == g.current_user.id) & (RetakeSchedule.hidden_by_a.is_(False))
                )
                | (
                    (RetakeSchedule.user_b_id == g.current_user.id) & (RetakeSchedule.hidden_by_b.is_(False))
                )
            )
            .order_by(desc(RetakeSchedule.scheduled_for))
            .limit(20)
            .all()
        )
    elif g.current_guest:
        query = (
            QuizAttempt.query.filter_by(guest_session_id=g.current_guest.id, hidden_by_owner=False)
            .outerjoin(ShareGroup, QuizAttempt.share_group_id == ShareGroup.id)
            .join(QuizRoom, QuizAttempt.room_id == QuizRoom.id)
        )
        if tab == "quick":
            query = query.filter((ShareGroup.group_type == "quick_share") | (QuizAttempt.share_group_id.is_(None)))
        elif tab == "live":
            query = query.filter(ShareGroup.group_type == "live_room")
        attempts = query.order_by(desc(QuizAttempt.last_activity_at)).limit(30).all()

    in_progress_count = sum(1 for a in attempts if a.status == "in_progress")

    return render_template(
        "history.html",
        active_tab=tab,
        attempts=attempts,
        schedules=schedules,
        in_progress_count=in_progress_count,
    )


@main_bp.route("/api/history/attempts/<attempt_uid>", methods=["DELETE"])
def api_delete_history_attempt(attempt_uid):
    att = QuizAttempt.query.filter_by(attempt_uid=attempt_uid).first()
    if not att:
        return jsonify({"ok": False, "error": "Không tìm thấy lượt làm bài."}), 404
    if not is_attempt_owner(att, user=g.current_user, guest=g.current_guest):
        return jsonify({"ok": False, "error": "Bạn không có quyền xóa lượt làm bài của người khác."}), 403

    has_peers = False
    if att.share_group_id:
        peer_cnt = (
            QuizAttempt.query.filter(
                QuizAttempt.share_group_id == att.share_group_id,
                QuizAttempt.id != att.id,
            ).count()
        )
        has_peers = peer_cnt > 0

    is_linked = bool(att.schedule_id) or (att.share_group and att.share_group.group_type == "live_room")

    if att.status == "in_progress" or (not has_peers and not is_linked):
        ComparisonConsent.query.filter(
            (ComparisonConsent.attempt_a_id == att.id) | (ComparisonConsent.attempt_b_id == att.id)
        ).delete(synchronize_session=False)
        AttemptAnswer.query.filter_by(attempt_id=att.id).delete(synchronize_session=False)
        db.session.delete(att)
        db.session.commit()
        return jsonify({"ok": True, "mode": "hard_deleted"})

    att.hidden_by_owner = True
    att.default_reveal_public = False
    consents_a = ComparisonConsent.query.filter_by(attempt_a_id=att.id).all()
    for c in consents_a:
        c.a_consent = False
    consents_b = ComparisonConsent.query.filter_by(attempt_b_id=att.id).all()
    for c in consents_b:
        c.b_consent = False
    db.session.commit()
    return jsonify({"ok": True, "mode": "hidden_and_revoked"})


@main_bp.route("/api/history/clear-in-progress", methods=["POST"])
def api_clear_in_progress():
    if g.current_user:
        rows = QuizAttempt.query.filter_by(user_id=g.current_user.id, status="in_progress").all()
    elif g.current_guest:
        rows = QuizAttempt.query.filter_by(guest_session_id=g.current_guest.id, status="in_progress").all()
    else:
        return jsonify({"ok": False, "error": "Chưa xác định phiên làm việc."}), 401

    count = 0
    for att in rows:
        AttemptAnswer.query.filter_by(attempt_id=att.id).delete(synchronize_session=False)
        db.session.delete(att)
        count += 1
    db.session.commit()
    return jsonify({"ok": True, "deleted_count": count})


@main_bp.route("/api/history/schedules/<schedule_uid>", methods=["DELETE"])
def api_delete_history_schedule(schedule_uid):
    if not g.current_user:
        return jsonify({"ok": False, "error": "Bạn cần đăng nhập."}), 401
    sc = RetakeSchedule.query.filter_by(schedule_uid=schedule_uid).first()
    if not sc:
        return jsonify({"ok": False, "error": "Không tìm thấy lịch hẹn."}), 404
    if g.current_user.id not in (sc.user_a_id, sc.user_b_id):
        return jsonify({"ok": False, "error": "Bạn không có quyền gỡ lịch hẹn này."}), 403
    if sc.status in ("pending_accept", "scheduled", "open", "waiting_partner"):
        return jsonify({"ok": False, "error": "Lịch hẹn đang hoạt động. Hãy mở lịch hẹn và bấm Hủy trước khi gỡ khỏi lịch sử."}), 400

    if g.current_user.id == sc.user_a_id:
        sc.hidden_by_a = True
    else:
        sc.hidden_by_b = True
    db.session.commit()
    return jsonify({"ok": True})
