import hashlib
from datetime import date
from flask import Blueprint, g, render_template, request
from sqlalchemy import desc
from app.extensions import db
from app.models.bank import Category, Question
from app.models.quiz import QuizAttempt, QuizRoom, ShareGroup
from app.models.schedule import RetakeSchedule
from app.utils.themes import THEMES

main_bp = Blueprint("main", __name__)


def _pick_daily_question():
    active_ids = [r[0] for r in Question.query.with_entities(Question.id).filter_by(is_active=True).order_by(Question.id).all()]
    if not active_ids:
        return None
    day_key = date.today().isoformat()
    digest = int(hashlib.sha256(day_key.encode("utf-8")).hexdigest(), 16)
    chosen_id = active_ids[digest % len(active_ids)]
    return db.session.get(Question, chosen_id)


@main_bp.route("/")
def home():
    total_questions = Question.query.filter_by(is_active=True).count()
    total_categories = Category.query.count()
    daily_question = _pick_daily_question()

    ongoing_attempt = None
    if g.current_user:
        ongoing_attempt = (
            QuizAttempt.query.filter_by(user_id=g.current_user.id, status="in_progress")
            .order_by(desc(QuizAttempt.last_activity_at))
            .first()
        )
    elif g.current_guest:
        ongoing_attempt = (
            QuizAttempt.query.filter_by(guest_session_id=g.current_guest.id, status="in_progress")
            .order_by(desc(QuizAttempt.last_activity_at))
            .first()
        )

    upcoming_schedules = []
    if g.current_user:
        upcoming_schedules = (
            RetakeSchedule.query.filter(
                (RetakeSchedule.user_a_id == g.current_user.id) | (RetakeSchedule.user_b_id == g.current_user.id),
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
            QuizAttempt.query.filter_by(user_id=g.current_user.id)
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
                (RetakeSchedule.user_a_id == g.current_user.id) | (RetakeSchedule.user_b_id == g.current_user.id)
            )
            .order_by(desc(RetakeSchedule.scheduled_for))
            .limit(20)
            .all()
        )
    elif g.current_guest:
        query = (
            QuizAttempt.query.filter_by(guest_session_id=g.current_guest.id)
            .outerjoin(ShareGroup, QuizAttempt.share_group_id == ShareGroup.id)
            .join(QuizRoom, QuizAttempt.room_id == QuizRoom.id)
        )
        if tab == "quick":
            query = query.filter((ShareGroup.group_type == "quick_share") | (QuizAttempt.share_group_id.is_(None)))
        elif tab == "live":
            query = query.filter(ShareGroup.group_type == "live_room")
        attempts = query.order_by(desc(QuizAttempt.last_activity_at)).limit(30).all()

    return render_template(
        "history.html",
        active_tab=tab,
        attempts=attempts,
        schedules=schedules,
    )


@main_bp.route("/admin")
def admin_placeholder():
    return render_template(
        "coming_soon.html",
        feature_title="Trung tâm Quản trị & Cấu hình Groq AI",
        feature_desc="Bảng chỉ số phân tích toàn hệ thống, quản lý ngân hàng 2.000 câu và kho xoay vòng nhiều Groq API Key sẽ được kích hoạt ở gói cập nhật Patch 5.",
        patch_name="patch5.txt",
    )
