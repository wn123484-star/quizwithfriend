import json
import secrets
import uuid
from datetime import datetime
from sqlalchemy import desc
from app.extensions import db
from app.models.bank import Question
from app.models.quiz import QuizAttempt, QuizRoom, ShareGroup
from app.models.schedule import RetakeSchedule
from app.models.user import User
from app.services.notification_service import create_notification
from app.services.quiz_engine import (
    ALLOWED_COUNTS,
    create_share_group,
    format_structured_seed,
    get_or_create_comparison_record,
    select_questions_by_seed,
    start_or_resume_attempt,
    utcnow,
)
from app.utils.themes import format_vn_time


def _generate_fresh_room_for_pair(user_a, user_b, question_count=20):
    safe_count = int(question_count) if int(question_count or 20) in ALLOWED_COUNTS else 20
    active_questions = Question.query.filter_by(is_active=True).order_by(Question.id.asc()).all()
    if not active_questions:
        return None

    played_ids = set()
    recent_attempts = (
        QuizAttempt.query.filter(QuizAttempt.user_id.in_([user_a.id, user_b.id]))
        .order_by(desc(QuizAttempt.started_at))
        .limit(40)
        .all()
    )
    for att in recent_attempts:
        if att.room and att.room.question_ids_json:
            try:
                played_ids.update(int(x) for x in json.loads(att.room.question_ids_json))
            except Exception:
                continue

    unseen = [q for q in active_questions if q.id not in played_ids]
    pool = unseen if len(unseen) >= safe_count else active_questions

    existing_seeds = {r[0] for r in db.session.query(QuizRoom.seed_code).all()}
    seed_code = None
    for _ in range(30):
        cand = format_structured_seed(secrets.randbelow(32), secrets.randbelow(1024))
        if cand not in existing_seeds:
            seed_code = cand
            break
    seed_code = seed_code or f"DD-{secrets.token_hex(2).upper()}"

    picked = select_questions_by_seed(pool, safe_count, seed_code)
    room = QuizRoom(
        seed_code=seed_code,
        creator_user_id=user_a.id,
        question_count=len(picked),
        question_ids_json=json.dumps([q.id for q in picked]),
    )
    db.session.add(room)
    db.session.commit()
    return room


def sync_schedule_status(schedule):
    now = utcnow()
    if schedule.status == "scheduled" and schedule.scheduled_for and now >= schedule.scheduled_for:
        schedule.status = "open"
        schedule.updated_at = now
        db.session.commit()
        user_a = db.session.get(User, schedule.user_a_id)
        user_b = db.session.get(User, schedule.user_b_id)
        for u, partner in ((user_a, user_b), (user_b, user_a)):
            if u:
                p_name = partner.display_name if partner else "bạn bè"
                create_notification(
                    title=f"Đến ngày mở lịch hẹn cùng {p_name}",
                    body=f"Lịch hẹn lần {schedule.round_number} đã sẵn sàng. Vào làm bài ngay để xem nhịp chuyển biến góc nhìn.",
                    notif_type="schedule_open",
                    target_url=f"/schedules/{schedule.schedule_uid}",
                    user_id=u.id,
                )
    return schedule


def find_recent_partners_for_user(user_id, limit=12):
    my_groups = [
        r[0]
        for r in db.session.query(QuizAttempt.share_group_id)
        .filter(QuizAttempt.user_id == user_id, QuizAttempt.share_group_id.isnot(None))
        .distinct()
        .all()
    ]
    partner_ids = []
    seen = {user_id}
    if my_groups:
        rows = (
            db.session.query(QuizAttempt.user_id)
            .filter(
                QuizAttempt.share_group_id.in_(my_groups),
                QuizAttempt.user_id.isnot(None),
                QuizAttempt.user_id != user_id,
            )
            .order_by(desc(QuizAttempt.last_activity_at))
            .limit(40)
            .all()
        )
        for (uid,) in rows:
            if uid not in seen:
                seen.add(uid)
                partner_ids.append(uid)
                if len(partner_ids) >= limit:
                    break

    if not partner_ids:
        return []
    users = User.query.filter(User.id.in_(partner_ids), User.is_active.is_(True)).all()
    u_map = {u.id: u for u in users}
    return [u_map[uid] for uid in partner_ids if uid in u_map]


def create_retake_schedule(
    creator_user,
    partner_identifier,
    retake_mode="same_deck",
    scheduled_for=None,
    origin_seed_code=None,
    parent_attempt_a_uid=None,
    parent_attempt_b_uid=None,
    question_count=20,
    note="",
    open_window_days=7,
):
    clean_mode = "new_deck" if str(retake_mode or "").strip() == "new_deck" else "same_deck"
    ident = str(partner_identifier or "").strip().lower().lstrip("@")
    partner = None
    if ident.isdigit():
        partner = db.session.get(User, int(ident))
    if partner is None and ident:
        partner = User.query.filter((User.username == ident) | (User.email == ident)).first()

    if not partner or not partner.is_active:
        return None, "Không tìm thấy tài khoản bạn bè này. Cả hai cần có tài khoản cá nhân để đặt lịch hẹn."
    if partner.id == creator_user.id:
        return None, "Không thể tự đặt lịch hẹn với chính mình."

    parent_a = QuizAttempt.query.filter_by(attempt_uid=parent_attempt_a_uid).first() if parent_attempt_a_uid else None
    parent_b = QuizAttempt.query.filter_by(attempt_uid=parent_attempt_b_uid).first() if parent_attempt_b_uid else None

    origin_room = None
    if parent_a and parent_a.room:
        origin_room = parent_a.room
    elif origin_seed_code:
        origin_room = QuizRoom.query.filter_by(seed_code=str(origin_seed_code).strip().upper()).first()

    if origin_room is None:
        shared_a = (
            QuizAttempt.query.filter_by(user_id=creator_user.id, status="completed")
            .order_by(desc(QuizAttempt.completed_at))
            .all()
        )
        for att_a in shared_a:
            att_b = (
                QuizAttempt.query.filter_by(room_id=att_a.room_id, user_id=partner.id, status="completed")
                .order_by(desc(QuizAttempt.completed_at))
                .first()
            )
            if att_b:
                origin_room = att_a.room
                parent_a = parent_a or att_a
                parent_b = parent_b or att_b
                break
    else:
        if parent_a is None:
            parent_a = (
                QuizAttempt.query.filter_by(room_id=origin_room.id, user_id=creator_user.id, status="completed")
                .order_by(desc(QuizAttempt.completed_at))
                .first()
            )
        if parent_b is None:
            parent_b = (
                QuizAttempt.query.filter_by(room_id=origin_room.id, user_id=partner.id, status="completed")
                .order_by(desc(QuizAttempt.completed_at))
                .first()
            )

    had_existing_origin = origin_room is not None

    if origin_room is None:
        if clean_mode == "same_deck":
            return None, "Hai bạn chưa có bộ câu hỏi chung trước đó để làm lại mã cũ. Hãy chọn chế độ Rủ làm mã đề mới."
        origin_room = _generate_fresh_room_for_pair(creator_user, partner, question_count=question_count)
        if not origin_room:
            return None, "Ngân hàng câu hỏi hiện đang trống."

    if clean_mode == "new_deck":
        if had_existing_origin:
            target_room = _generate_fresh_room_for_pair(creator_user, partner, question_count=question_count)
        else:
            target_room = origin_room
        if not target_room:
            return None, "Không thể tạo bộ câu hỏi mới lúc này."
    else:
        target_room = origin_room

    prev_count = RetakeSchedule.query.filter(
        (
            (RetakeSchedule.user_a_id == creator_user.id) & (RetakeSchedule.user_b_id == partner.id)
        )
        | (
            (RetakeSchedule.user_a_id == partner.id) & (RetakeSchedule.user_b_id == creator_user.id)
        )
    ).count()
    round_number = prev_count + (2 if (parent_a and parent_b) else 1)

    target_dt = scheduled_for if isinstance(scheduled_for, datetime) else utcnow()

    schedule = RetakeSchedule(
        schedule_uid=str(uuid.uuid4()),
        retake_mode=clean_mode,
        origin_room_id=origin_room.id,
        target_room_id=target_room.id,
        parent_attempt_a_id=parent_a.id if parent_a else None,
        parent_attempt_b_id=parent_b.id if parent_b else None,
        user_a_id=creator_user.id,
        user_b_id=partner.id,
        scheduled_for=target_dt,
        open_window_days=max(1, min(int(open_window_days or 7), 30)),
        note=str(note or "").strip()[:280] or None,
        status="pending_accept",
        round_number=round_number,
    )
    db.session.add(schedule)
    db.session.commit()

    mode_text = "làm lại mã bộ câu hỏi cũ" if clean_mode == "same_deck" else "cùng làm mã bộ câu hỏi mới"
    create_notification(
        title=f"{creator_user.display_name} gửi lời hẹn tương lai",
        body=f"Hẹn ngày {format_vn_time(target_dt, '%d/%m/%Y')} để {mode_text}. Bấm để xem và xác nhận.",
        notif_type="schedule_invite",
        target_url=f"/schedules/{schedule.schedule_uid}",
        user_id=partner.id,
    )
    return schedule, None


def respond_to_schedule(schedule, actor_user, decision):
    if actor_user.id not in (schedule.user_a_id, schedule.user_b_id):
        return False, "Bạn không nằm trong lịch hẹn này."

    if decision == "accept":
        if actor_user.id != schedule.user_b_id:
            return False, "Chỉ người được mời mới xác nhận lịch hẹn."
        if schedule.status != "pending_accept":
            return False, "Lịch hẹn này không còn ở trạng thái chờ xác nhận."
        now = utcnow()
        schedule.status = "open" if now >= schedule.scheduled_for else "scheduled"
        schedule.updated_at = now
        db.session.commit()
        create_notification(
            title=f"{actor_user.display_name} đã chấp nhận lịch hẹn",
            body=f"Lịch hẹn lần {schedule.round_number} vào ngày {format_vn_time(schedule.scheduled_for, '%d/%m/%Y')} đã được chốt.",
            notif_type="schedule_accepted",
            target_url=f"/schedules/{schedule.schedule_uid}",
            user_id=schedule.user_a_id,
        )
        return True, None

    if decision == "decline":
        if actor_user.id != schedule.user_b_id:
            return False, "Chỉ người được mời mới có thể từ chối."
        if schedule.status != "pending_accept":
            return False, "Không thể từ chối lịch hẹn đã kích hoạt."
        schedule.status = "declined"
        schedule.updated_at = utcnow()
        db.session.commit()
        create_notification(
            title=f"{actor_user.display_name} chưa thể tham gia lịch hẹn",
            body="Bạn có thể chọn một mốc ngày khác phù hợp hơn.",
            notif_type="schedule_declined",
            target_url=f"/schedules/{schedule.schedule_uid}",
            user_id=schedule.user_a_id,
        )
        return True, None

    if decision == "cancel":
        if schedule.status in ("completed", "cancelled", "declined"):
            return False, "Lịch hẹn này đã kết thúc."
        schedule.status = "cancelled"
        schedule.updated_at = utcnow()
        db.session.commit()
        other_id = schedule.user_b_id if actor_user.id == schedule.user_a_id else schedule.user_a_id
        create_notification(
            title=f"{actor_user.display_name} đã hủy lịch hẹn",
            body=f"Lịch hẹn ngày {format_vn_time(schedule.scheduled_for, '%d/%m/%Y')} đã được đóng lại.",
            notif_type="schedule_cancelled",
            target_url="/schedules",
            user_id=other_id,
        )
        return True, None

    return False, "Thao tác không hợp lệ."


def enter_schedule_attempt(schedule, user, theme_id="sage"):
    if user.id not in (schedule.user_a_id, schedule.user_b_id):
        return None, "Bạn không có quyền tham gia lịch hẹn này."
    sync_schedule_status(schedule)
    if schedule.status not in ("open", "waiting_partner"):
        if schedule.status == "pending_accept":
            return None, "Lịch hẹn đang chờ người được mời xác nhận."
        if schedule.status == "scheduled":
            return None, f"Chưa đến ngày mở lịch hẹn ({format_vn_time(schedule.scheduled_for, '%d/%m/%Y')})."
        return None, "Lịch hẹn này đã kết thúc."

    existing_done = QuizAttempt.query.filter_by(schedule_id=schedule.id, user_id=user.id, status="completed").first()
    if existing_done:
        return existing_done, None

    target_room = db.session.get(QuizRoom, schedule.target_room_id or schedule.origin_room_id)
    if not target_room:
        return None, "Không tìm thấy bộ câu hỏi của lịch hẹn."

    share_group = ShareGroup.query.filter_by(retake_schedule_id=schedule.id).first()
    if not share_group:
        share_group = create_share_group(
            target_room,
            group_type="retake_schedule",
            user=user,
            retake_schedule_id=schedule.id,
        )

    attempt = start_or_resume_attempt(
        room=target_room,
        share_group=share_group,
        player_name=user.display_name,
        user=user,
        guest=None,
        theme_id=theme_id,
        schedule_id=schedule.id,
    )
    return attempt, None


def on_schedule_attempt_completed(attempt):
    if not attempt.schedule_id:
        return
    schedule = db.session.get(RetakeSchedule, attempt.schedule_id)
    if not schedule:
        return

    att_a = QuizAttempt.query.filter_by(schedule_id=schedule.id, user_id=schedule.user_a_id, status="completed").first()
    att_b = QuizAttempt.query.filter_by(schedule_id=schedule.id, user_id=schedule.user_b_id, status="completed").first()

    if att_a and att_b:
        schedule.status = "completed"
        schedule.updated_at = utcnow()
        db.session.commit()
        get_or_create_comparison_record(att_a, att_b)
        for uid in (schedule.user_a_id, schedule.user_b_id):
            create_notification(
                title=f"Hoàn tất lịch hẹn lần {schedule.round_number}",
                body="Cả hai đã hoàn thành bộ câu hỏi. Mở xem báo cáo Nhịp chuyển biến ngay.",
                notif_type="schedule_completed",
                target_url=f"/schedules/{schedule.schedule_uid}",
                user_id=uid,
            )
    else:
        schedule.status = "waiting_partner"
        schedule.updated_at = utcnow()
        db.session.commit()
        other_id = schedule.user_b_id if attempt.user_id == schedule.user_a_id else schedule.user_a_id
        create_notification(
            title=f"{attempt.player_name_snapshot} đã hoàn tất lịch hẹn",
            body="Đang chờ bạn hoàn thành lượt của mình để mở báo cáo Nhịp chuyển biến.",
            notif_type="schedule_waiting",
            target_url=f"/schedules/{schedule.schedule_uid}",
            user_id=other_id,
        )


def serialize_schedule_card(schedule, viewer_user):
    sync_schedule_status(schedule)
    user_a = db.session.get(User, schedule.user_a_id)
    user_b = db.session.get(User, schedule.user_b_id)
    partner = user_b if viewer_user.id == schedule.user_a_id else user_a
    origin_room = db.session.get(QuizRoom, schedule.origin_room_id)
    target_room = db.session.get(QuizRoom, schedule.target_room_id or schedule.origin_room_id)

    my_att = QuizAttempt.query.filter_by(schedule_id=schedule.id, user_id=viewer_user.id).order_by(desc(QuizAttempt.last_activity_at)).first()
    partner_att = QuizAttempt.query.filter_by(schedule_id=schedule.id, user_id=partner.id).order_by(desc(QuizAttempt.last_activity_at)).first() if partner else None

    now = utcnow()
    delta_sec = int((schedule.scheduled_for - now).total_seconds()) if schedule.scheduled_for else 0
    days_left = max(0, delta_sec // 86400)
    hours_left = max(0, (delta_sec % 86400) // 3600)

    return {
        "schedule_uid": schedule.schedule_uid,
        "retake_mode": schedule.retake_mode,
        "retake_mode_label": "Làm lại mã cũ" if schedule.retake_mode == "same_deck" else "Rủ làm mã mới",
        "status": schedule.status,
        "round_number": schedule.round_number,
        "scheduled_for_display": format_vn_time(schedule.scheduled_for, "%d/%m/%Y · %H:%M"),
        "scheduled_date": format_vn_time(schedule.scheduled_for, "%d/%m/%Y"),
        "days_left": days_left,
        "hours_left": hours_left,
        "note": schedule.note or "",
        "is_creator": viewer_user.id == schedule.user_a_id,
        "can_accept": viewer_user.id == schedule.user_b_id and schedule.status == "pending_accept",
        "partner_name": partner.display_name if partner else "Bạn bè",
        "partner_username": partner.username if partner else "",
        "origin_seed": origin_room.seed_code if origin_room else "",
        "target_seed": target_room.seed_code if target_room else "",
        "question_count": target_room.question_count if target_room else 0,
        "my_done": bool(my_att and my_att.status == "completed"),
        "partner_done": bool(partner_att and partner_att.status == "completed"),
        "my_attempt_uid": my_att.attempt_uid if my_att else "",
    }
