import random
from flask import Blueprint, flash, g, jsonify, redirect, render_template, request, url_for
from flask_socketio import join_room
from sqlalchemy import desc
from app.extensions import db, socketio
from app.models.bank import Category, Question
from app.models.live import LiveRoom
from app.models.quiz import QuizAttempt, QuizRoom, ShareGroup
from app.models.schedule import RetakeSchedule
from app.services.auth_service import get_active_theme_id, get_or_create_guest_session
from app.services.quiz_engine import (
    ALLOWED_COUNTS,
    LETTERS,
    build_pair_comparison_payload,
    complete_attempt,
    create_share_group,
    generate_low_overlap_seed,
    get_or_create_quiz_room,
    get_room_questions,
    is_attempt_owner,
    normalize_seed_code,
    save_attempt_answer,
    set_attempt_reveal_all,
    start_or_resume_attempt,
    toggle_pair_consent,
)
from app.services.stats_service import build_community_stats, build_share_group_stats
from app.utils.themes import format_vn_time

quiz_bp = Blueprint("quiz", __name__)


def _ensure_identity_from_name(raw_name):
    if g.current_user:
        return g.current_user, None, g.current_user.display_name
    clean_name = str(raw_name or "").strip()[:64]
    if g.current_guest:
        if clean_name and clean_name != g.current_guest.display_name:
            get_or_create_guest_session(clean_name)
        return None, g.current_guest, g.current_guest.display_name
    if clean_name:
        guest = get_or_create_guest_session(clean_name, theme_id=get_active_theme_id())
        return None, guest, guest.display_name
    return None, None, ""


def _resolve_live_room_for_attempt(attempt):
    if attempt.share_group and attempt.share_group.group_type == "live_room" and attempt.share_group.live_room_id:
        return db.session.get(LiveRoom, attempt.share_group.live_room_id)
    return None


def _resolve_schedule_for_attempt(attempt):
    if attempt.schedule_id:
        return db.session.get(RetakeSchedule, attempt.schedule_id)
    return None


@quiz_bp.route("/quick")
def quick_setup():
    total_questions = Question.query.filter_by(is_active=True).count()
    total_categories = Category.query.count()
    default_seed = generate_low_overlap_seed(count=20, user=g.current_user, guest=g.current_guest)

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

    return render_template(
        "quiz/setup.html",
        total_questions=total_questions,
        total_categories=total_categories,
        default_seed=default_seed,
        ongoing_attempt=ongoing_attempt,
    )


@quiz_bp.route("/g/<group_code>")
def group_invite(group_code):
    clean_code = str(group_code or "").strip().upper()
    share_group = ShareGroup.query.filter_by(group_code=clean_code).first()
    if not share_group:
        flash("Liên kết lời mời không tồn tại hoặc đã hết hiệu lực.", "warning")
        return redirect(url_for("quiz.quick_setup"))

    room = share_group.room
    existing_completed = None
    existing_in_progress = None
    if g.current_user:
        existing_in_progress = QuizAttempt.query.filter_by(
            share_group_id=share_group.id, user_id=g.current_user.id, status="in_progress"
        ).first()
        existing_completed = QuizAttempt.query.filter_by(
            share_group_id=share_group.id, user_id=g.current_user.id, status="completed"
        ).order_by(desc(QuizAttempt.completed_at)).first()
    elif g.current_guest:
        existing_in_progress = QuizAttempt.query.filter_by(
            share_group_id=share_group.id, guest_session_id=g.current_guest.id, status="in_progress"
        ).first()
        existing_completed = QuizAttempt.query.filter_by(
            share_group_id=share_group.id, guest_session_id=g.current_guest.id, status="completed"
        ).order_by(desc(QuizAttempt.completed_at)).first()

    if existing_in_progress:
        return redirect(url_for("quiz.play_quiz", attempt_uid=existing_in_progress.attempt_uid))

    completed_count = QuizAttempt.query.filter_by(share_group_id=share_group.id, status="completed").count()
    return render_template(
        "quiz/invite.html",
        share_group=share_group,
        room=room,
        completed_count=completed_count,
        existing_completed=existing_completed,
    )


@quiz_bp.route("/r/<seed_code>")
def seed_invite(seed_code):
    clean_seed = normalize_seed_code(seed_code)
    room = QuizRoom.query.filter_by(seed_code=clean_seed).first()
    if not room:
        room = get_or_create_quiz_room(seed_code=clean_seed, question_count=20, user=g.current_user, guest=g.current_guest)
    if not room:
        flash("Ngân hàng câu hỏi hiện đang trống.", "warning")
        return redirect(url_for("main.home"))
    group = ShareGroup.query.filter_by(room_id=room.id, group_type="quick_share").order_by(ShareGroup.id.asc()).first()
    if not group:
        group = create_share_group(room, group_type="quick_share", user=g.current_user, guest=g.current_guest)
    return redirect(url_for("quiz.group_invite", group_code=group.group_code))


@quiz_bp.route("/api/quick/seed", methods=["POST"])
def api_generate_seed():
    data = request.get_json(silent=True) or {}
    count = int(data.get("question_count") or 20)
    if count not in ALLOWED_COUNTS:
        count = 20
    seed = generate_low_overlap_seed(count=count, user=g.current_user, guest=g.current_guest)
    return jsonify({"ok": True, "seed_code": seed})


@quiz_bp.route("/api/quick/start", methods=["POST"])
def api_quick_start():
    data = request.get_json(silent=True) or {}
    player_name = str(data.get("player_name") or "").strip()
    user, guest, resolved_name = _ensure_identity_from_name(player_name)
    if not user and not guest:
        return jsonify({"ok": False, "error": "Vui lòng nhập tên hiển thị của bạn trước khi bắt đầu."}), 400

    group_code = str(data.get("group_code") or "").strip().upper()
    seed_code = normalize_seed_code(data.get("seed_code") or "")
    question_count = int(data.get("question_count") or 20)
    auto_advance = bool(data.get("auto_advance", False))

    share_group = None
    room = None
    if group_code:
        share_group = ShareGroup.query.filter_by(group_code=group_code).first()
        if not share_group:
            return jsonify({"ok": False, "error": "Mã nhóm chia sẻ không tồn tại."}), 404
        room = share_group.room
    else:
        room = get_or_create_quiz_room(
            seed_code=seed_code or None,
            question_count=question_count,
            user=user,
            guest=guest,
        )
        if not room:
            return jsonify({"ok": False, "error": "Ngân hàng câu hỏi hiện đang trống."}), 400
        share_group = create_share_group(room, group_type="quick_share", user=user, guest=guest)

    attempt = start_or_resume_attempt(
        room=room,
        share_group=share_group,
        player_name=resolved_name,
        user=user,
        guest=guest,
        theme_id=get_active_theme_id(),
        auto_advance=auto_advance,
    )

    return jsonify(
        {
            "ok": True,
            "attempt_uid": attempt.attempt_uid,
            "seed_code": room.seed_code,
            "group_code": share_group.group_code,
            "play_url": url_for("quiz.play_quiz", attempt_uid=attempt.attempt_uid),
            "invite_url": url_for("quiz.group_invite", group_code=share_group.group_code, _external=True),
        }
    )


@quiz_bp.route("/quiz/<attempt_uid>")
def play_quiz(attempt_uid):
    attempt = QuizAttempt.query.filter_by(attempt_uid=attempt_uid).first_or_404()
    if not is_attempt_owner(attempt, user=g.current_user, guest=g.current_guest):
        flash("Bạn không có quyền mở phiên làm bài của người khác.", "warning")
        return redirect(url_for("main.home"))

    live_room = _resolve_live_room_for_attempt(attempt)
    schedule = _resolve_schedule_for_attempt(attempt)

    if attempt.status == "completed":
        if schedule:
            return redirect(url_for("schedules.schedule_detail", schedule_uid=schedule.schedule_uid))
        if live_room:
            return redirect(url_for("live.live_room_view", room_code=live_room.room_code))
        return redirect(url_for("quiz.result_view", attempt_uid=attempt.attempt_uid))

    room_questions = get_room_questions(attempt.room)
    if schedule and schedule.retake_mode == "same_deck":
        rng = random.Random(f"schedule::{attempt.attempt_uid}")
        room_questions = list(room_questions)
        rng.shuffle(room_questions)

    ans_map = {a.question_id: a.option_index for a in attempt.answers}

    questions_payload = []
    for q in room_questions:
        questions_payload.append(
            {
                "id": q.id,
                "question": q.question_text,
                "options": [o.option_text for o in q.options],
            }
        )

    answers_list = [ans_map.get(q.id, None) for q in room_questions]
    invite_url = (
        url_for("schedules.schedule_detail", schedule_uid=schedule.schedule_uid, _external=True)
        if schedule
        else (
            url_for("live.live_room_view", room_code=live_room.room_code, _external=True)
            if live_room
            else (
                url_for("quiz.group_invite", group_code=attempt.share_group.group_code, _external=True)
                if attempt.share_group
                else url_for("quiz.seed_invite", seed_code=attempt.room.seed_code, _external=True)
            )
        )
    )

    quiz_boot = {
        "attempt_uid": attempt.attempt_uid,
        "seed_code": attempt.room.seed_code,
        "group_code": attempt.share_group.group_code if attempt.share_group else "",
        "live_room_code": live_room.room_code if live_room else "",
        "schedule_uid": schedule.schedule_uid if schedule else "",
        "invite_url": invite_url,
        "player_name": attempt.player_name_snapshot,
        "current_index": attempt.current_index or 0,
        "auto_advance": bool(attempt.used_auto_advance),
        "questions": questions_payload,
        "answers": answers_list,
    }
    return render_template("quiz/play.html", attempt=attempt, live_room=live_room, schedule=schedule, quiz_boot=quiz_boot)


@quiz_bp.route("/api/attempts/<attempt_uid>/answer", methods=["POST"])
def api_save_answer(attempt_uid):
    attempt = QuizAttempt.query.filter_by(attempt_uid=attempt_uid).first()
    if not attempt:
        return jsonify({"ok": False, "error": "Không tìm thấy lượt trả lời."}), 404
    if not is_attempt_owner(attempt, user=g.current_user, guest=g.current_guest):
        return jsonify({"ok": False, "error": "Không có quyền cập nhật lượt trả lời này."}), 403
    if attempt.status == "completed":
        return jsonify({"ok": False, "error": "Lượt trả lời này đã hoàn tất."}), 400

    data = request.get_json(silent=True) or {}
    ok, err = save_attempt_answer(
        attempt=attempt,
        question_id=data.get("question_id"),
        option_index=data.get("option_index"),
        current_index=data.get("current_index"),
        used_tts=data.get("used_tts"),
        used_auto_advance=data.get("used_auto_advance"),
    )
    if not ok:
        return jsonify({"ok": False, "error": err}), 400
    return jsonify({"ok": True, "answered_count": len(attempt.answers)})


@quiz_bp.route("/api/attempts/<attempt_uid>/reset", methods=["POST"])
def api_reset_attempt(attempt_uid):
    attempt = QuizAttempt.query.filter_by(attempt_uid=attempt_uid).first()
    if not attempt:
        return jsonify({"ok": False, "error": "Không tìm thấy lượt trả lời."}), 404
    if not is_attempt_owner(attempt, user=g.current_user, guest=g.current_guest):
        return jsonify({"ok": False, "error": "Không có quyền thao tác."}), 403
    if attempt.status == "completed":
        return jsonify({"ok": False, "error": "Lượt này đã hoàn tất, không thể xóa câu trả lời."}), 400

    for ans in list(attempt.answers):
        db.session.delete(ans)
    attempt.current_index = 0
    db.session.commit()
    return jsonify({"ok": True})


@quiz_bp.route("/api/attempts/<attempt_uid>/complete", methods=["POST"])
def api_complete_attempt(attempt_uid):
    attempt = QuizAttempt.query.filter_by(attempt_uid=attempt_uid).first()
    if not attempt:
        return jsonify({"ok": False, "error": "Không tìm thấy lượt trả lời."}), 404
    if not is_attempt_owner(attempt, user=g.current_user, guest=g.current_guest):
        return jsonify({"ok": False, "error": "Không có quyền hoàn tất lượt này."}), 403

    live_room = _resolve_live_room_for_attempt(attempt)
    schedule = _resolve_schedule_for_attempt(attempt)

    def _dest_url():
        if schedule:
            return url_for("schedules.schedule_detail", schedule_uid=schedule.schedule_uid)
        if live_room:
            return url_for("live.live_room_view", room_code=live_room.room_code)
        return url_for("quiz.result_view", attempt_uid=attempt.attempt_uid)

    if attempt.status == "completed":
        return jsonify({"ok": True, "result_url": _dest_url()})

    ok, err, missing_idx = complete_attempt(attempt)
    if not ok:
        return jsonify({"ok": False, "error": err, "missing_index": missing_idx}), 400

    return jsonify({"ok": True, "result_url": _dest_url()})


@quiz_bp.route("/result/<attempt_uid>")
def result_view(attempt_uid):
    attempt = QuizAttempt.query.filter_by(attempt_uid=attempt_uid).first_or_404()
    if not is_attempt_owner(attempt, user=g.current_user, guest=g.current_guest):
        flash("Bạn cần hoàn tất mã bộ câu hỏi này trước khi xem kết quả đối chiếu.", "info")
        if attempt.share_group:
            return redirect(url_for("quiz.group_invite", group_code=attempt.share_group.group_code))
        return redirect(url_for("quiz.seed_invite", seed_code=attempt.room.seed_code))

    if attempt.status != "completed":
        return redirect(url_for("quiz.play_quiz", attempt_uid=attempt.attempt_uid))

    room = attempt.room
    share_group = attempt.share_group
    live_room = _resolve_live_room_for_attempt(attempt)
    room_questions = get_room_questions(room)
    my_map = {a.question_id: a.option_index for a in attempt.answers}

    my_answers_detail = []
    for idx, q in enumerate(room_questions):
        opts = [o.option_text for o in q.options]
        choice = my_map.get(q.id)
        my_answers_detail.append(
            {
                "index": idx + 1,
                "question_id": q.id,
                "category": q.category.name if q.category else "Tổng hợp",
                "question_text": q.question_text,
                "my_choice": choice,
                "my_letter": LETTERS[choice] if choice is not None and choice < len(LETTERS) else "",
                "my_text": opts[choice] if choice is not None and choice < len(opts) else "",
            }
        )

    peers = []
    if share_group:
        peers = (
            QuizAttempt.query.filter(
                QuizAttempt.share_group_id == share_group.id,
                QuizAttempt.status == "completed",
                QuizAttempt.id != attempt.id,
            )
            .order_by(desc(QuizAttempt.completed_at))
            .all()
        )

    requested_partner_uid = request.args.get("partner", "").strip()
    active_partner = None
    if requested_partner_uid:
        active_partner = next((p for p in peers if p.attempt_uid == requested_partner_uid), None)
    if active_partner is None and peers:
        active_partner = peers[0]

    comparison = build_pair_comparison_payload(attempt, active_partner) if active_partner else None
    group_stats = build_share_group_stats(share_group, viewer_attempt=attempt) if share_group else None
    community_stats = build_community_stats(room, my_attempt=attempt)

    invite_url = (
        url_for("live.live_room_view", room_code=live_room.room_code, _external=True)
        if live_room
        else (
            url_for("quiz.group_invite", group_code=share_group.group_code, _external=True)
            if share_group
            else url_for("quiz.seed_invite", seed_code=room.seed_code, _external=True)
        )
    )

    schedule_link = url_for("schedules.schedules_hub", seed=room.seed_code)
    if active_partner and active_partner.user_id:
        schedule_link = url_for(
            "schedules.schedules_hub",
            partner=active_partner.user_id,
            seed=room.seed_code,
            att_a=attempt.attempt_uid,
            att_b=active_partner.attempt_uid,
        )

    result_boot = {
        "attempt_uid": attempt.attempt_uid,
        "player_name": attempt.player_name_snapshot,
        "seed_code": room.seed_code,
        "group_code": share_group.group_code if share_group else "",
        "live_room_code": live_room.room_code if live_room else "",
        "live_room_url": url_for("live.live_room_view", room_code=live_room.room_code) if live_room else "",
        "invite_url": invite_url,
        "completed_at": format_vn_time(attempt.completed_at, "%H:%M · %d/%m/%Y"),
        "default_reveal_public": bool(attempt.default_reveal_public),
        "my_answers": my_answers_detail,
        "active_partner_uid": active_partner.attempt_uid if active_partner else "",
        "comparison": comparison,
        "group_stats": group_stats,
        "community_stats": community_stats,
    }
    return render_template(
        "quiz/result.html",
        attempt=attempt,
        room=room,
        share_group=share_group,
        live_room=live_room,
        schedule_link=schedule_link,
        result_boot=result_boot,
    )


@quiz_bp.route("/api/attempts/<attempt_uid>/compare/<partner_uid>", methods=["GET"])
def api_get_comparison(attempt_uid, partner_uid):
    my_att = QuizAttempt.query.filter_by(attempt_uid=attempt_uid).first()
    partner_att = QuizAttempt.query.filter_by(attempt_uid=partner_uid).first()
    if not my_att or not partner_att:
        return jsonify({"ok": False, "error": "Không tìm thấy lượt đối chiếu."}), 404
    if not is_attempt_owner(my_att, user=g.current_user, guest=g.current_guest):
        return jsonify({"ok": False, "error": "Không có quyền truy cập."}), 403
    if my_att.status != "completed" or partner_att.status != "completed":
        return jsonify({"ok": False, "error": "Cả hai cần hoàn tất bộ câu hỏi để đối chiếu."}), 400
    if my_att.room_id != partner_att.room_id:
        return jsonify({"ok": False, "error": "Hai lượt không cùng mã bộ câu hỏi."}), 400

    payload = build_pair_comparison_payload(my_att, partner_att)
    return jsonify({"ok": True, "comparison": payload})


@quiz_bp.route("/api/attempts/<attempt_uid>/consent/<partner_uid>", methods=["POST"])
def api_toggle_consent(attempt_uid, partner_uid):
    my_att = QuizAttempt.query.filter_by(attempt_uid=attempt_uid).first()
    partner_att = QuizAttempt.query.filter_by(attempt_uid=partner_uid).first()
    if not my_att or not partner_att:
        return jsonify({"ok": False, "error": "Không tìm thấy cặp đối chiếu."}), 404
    if not is_attempt_owner(my_att, user=g.current_user, guest=g.current_guest):
        return jsonify({"ok": False, "error": "Không có quyền thay đổi công tắc này."}), 403
    if my_att.status != "completed" or partner_att.status != "completed":
        return jsonify({"ok": False, "error": "Cả hai cần hoàn tất bài trước khi mở khóa chi tiết."}), 400

    data = request.get_json(silent=True) or {}
    allow_detail = bool(data.get("allow_detail", False))
    payload = toggle_pair_consent(my_att, partner_att, allow_detail)
    return jsonify({"ok": True, "comparison": payload})


@quiz_bp.route("/api/attempts/<attempt_uid>/reveal-all", methods=["POST"])
def api_toggle_reveal_all(attempt_uid):
    my_att = QuizAttempt.query.filter_by(attempt_uid=attempt_uid).first()
    if not my_att:
        return jsonify({"ok": False, "error": "Không tìm thấy lượt làm bài."}), 404
    if not is_attempt_owner(my_att, user=g.current_user, guest=g.current_guest):
        return jsonify({"ok": False, "error": "Không có quyền thao tác."}), 403

    data = request.get_json(silent=True) or {}
    reveal_all = bool(data.get("reveal_all", False))
    updated_peers = set_attempt_reveal_all(my_att, reveal_all)
    return jsonify({"ok": True, "default_reveal_public": reveal_all, "updated_peers": updated_peers})


@quiz_bp.route("/api/groups/<group_code>/stats", methods=["GET"])
def api_group_and_community_stats(group_code):
    share_group = ShareGroup.query.filter_by(group_code=str(group_code or "").strip().upper()).first()
    if not share_group:
        return jsonify({"ok": False, "error": "Không tìm thấy nhóm chia sẻ."}), 404

    viewer_uid = request.args.get("attempt_uid", "").strip()
    viewer_att = QuizAttempt.query.filter_by(attempt_uid=viewer_uid).first() if viewer_uid else None
    if viewer_att and not is_attempt_owner(viewer_att, user=g.current_user, guest=g.current_guest):
        viewer_att = None

    group_stats = build_share_group_stats(share_group, viewer_attempt=viewer_att)
    community_stats = build_community_stats(share_group.room, my_attempt=viewer_att)
    return jsonify({"ok": True, "group_stats": group_stats, "community_stats": community_stats})


@socketio.on("join_attempt_room")
def handle_join_attempt_room(data):
    attempt_uid = str((data or {}).get("attempt_uid") or "").strip()
    group_code = str((data or {}).get("group_code") or "").strip().upper()
    if attempt_uid:
        join_room(f"attempt_{attempt_uid}")
    if group_code:
        join_room(f"share_group_{group_code}")
