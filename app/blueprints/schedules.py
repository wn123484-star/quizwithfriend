from datetime import datetime, timedelta

from flask import Blueprint, flash, g, jsonify, redirect, render_template, request, url_for

from sqlalchemy import desc

from app.models.quiz import QuizAttempt, QuizRoom

from app.models.schedule import RetakeSchedule

from app.services.auth_service import get_active_theme_id

from app.services.drift_engine import compute_schedule_drift_report

from app.services.quiz_engine import utcnow

from app.services.schedule_service import (

    create_retake_schedule,

    enter_schedule_attempt,

    find_recent_partners_for_user,

    respond_to_schedule,

    serialize_schedule_card,

    sync_schedule_status,

)

from app.utils.decorators import login_required



schedules_bp = Blueprint("schedules", __name__)





def _parse_scheduled_datetime(preset, custom_date_str):

    now = utcnow()

    p = str(preset or "").strip().lower()

    if p == "now":

        return now

    if p == "7d":

        return now + timedelta(days=7)

    if p == "1m":

        return now + timedelta(days=30)

    if p == "3m":

        return now + timedelta(days=90)

    if p == "6m":

        return now + timedelta(days=180)

    if p == "1y":

        return now + timedelta(days=365)

    if custom_date_str:

        for fmt in ("%Y-%m-%dT%H:%M", "%Y-%m-%d"):

            try:

                vn_dt = datetime.strptime(custom_date_str.strip(), fmt)

                return vn_dt - timedelta(hours=7)

            except ValueError:

                continue

    return now + timedelta(days=30)





@schedules_bp.route("/schedules")

@login_required

def schedules_hub():

    user = g.current_user

    rows = (

        RetakeSchedule.query.filter(

            (RetakeSchedule.user_a_id == user.id) | (RetakeSchedule.user_b_id == user.id)

        )

        .order_by(desc(RetakeSchedule.updated_at))

        .limit(40)

        .all()

    )



    pending_list = []

    active_list = []

    completed_list = []

    for sc in rows:

        card = serialize_schedule_card(sc, user)

        if card["status"] == "pending_accept":

            pending_list.append(card)

        elif card["status"] in ("scheduled", "open", "waiting_partner"):

            active_list.append(card)

        elif card["status"] == "completed":

            completed_list.append(card)



    recent_partners = find_recent_partners_for_user(user.id)

    my_rooms = (

        QuizRoom.query.join(QuizAttempt, QuizAttempt.room_id == QuizRoom.id)

        .filter(QuizAttempt.user_id == user.id, QuizAttempt.status == "completed")

        .order_by(desc(QuizAttempt.completed_at))

        .limit(20)

        .all()

    )

    unique_rooms = []

    seen_r = set()

    for r in my_rooms:

        if r.id not in seen_r:

            seen_r.add(r.id)

            unique_rooms.append(r)



    prefill_partner = request.args.get("partner", "").strip()

    prefill_seed = request.args.get("seed", "").strip().upper()

    prefill_att_a = request.args.get("att_a", "").strip()

    prefill_att_b = request.args.get("att_b", "").strip()



    return render_template(

        "schedules/index.html",

        pending_list=pending_list,

        active_list=active_list,

        completed_list=completed_list,

        recent_partners=recent_partners,

        my_rooms=unique_rooms,

        prefill_partner=prefill_partner,

        prefill_seed=prefill_seed,

        prefill_att_a=prefill_att_a,

        prefill_att_b=prefill_att_b,

    )





@schedules_bp.route("/schedules/<schedule_uid>")

@login_required

def schedule_detail(schedule_uid):

    user = g.current_user

    schedule = RetakeSchedule.query.filter_by(schedule_uid=schedule_uid).first_or_404()

    if user.id not in (schedule.user_a_id, schedule.user_b_id):

        flash("Bạn không có quyền truy cập lịch hẹn này.", "warning")

        return redirect(url_for("schedules.schedules_hub"))



    card = serialize_schedule_card(schedule, user)

    drift_report = compute_schedule_drift_report(schedule, user) if schedule.status == "completed" else None

    return render_template(

        "schedules/detail.html",

        schedule=schedule,

        card=card,

        drift_report=drift_report,

    )





@schedules_bp.route("/api/schedules/create", methods=["POST"])

@login_required

def api_create_schedule():

    data = request.get_json(silent=True) or {}

    scheduled_dt = _parse_scheduled_datetime(data.get("preset"), data.get("custom_date"))

    schedule, err = create_retake_schedule(

        creator_user=g.current_user,

        partner_identifier=data.get("partner_identifier"),

        retake_mode=data.get("retake_mode", "same_deck"),

        scheduled_for=scheduled_dt,

        origin_seed_code=data.get("origin_seed_code"),

        parent_attempt_a_uid=data.get("parent_attempt_a_uid"),

        parent_attempt_b_uid=data.get("parent_attempt_b_uid"),

        question_count=int(data.get("question_count") or 20),

        note=data.get("note", ""),

        open_window_days=int(data.get("open_window_days") or 7),

    )

    if err:

        return jsonify({"ok": False, "error": err}), 400

    return jsonify(

        {

            "ok": True,

            "schedule_uid": schedule.schedule_uid,

            "detail_url": url_for("schedules.schedule_detail", schedule_uid=schedule.schedule_uid),

            "card": serialize_schedule_card(schedule, g.current_user),

        }

    )





@schedules_bp.route("/api/schedules/<schedule_uid>/respond", methods=["POST"])

@login_required

def api_respond_schedule(schedule_uid):

    schedule = RetakeSchedule.query.filter_by(schedule_uid=schedule_uid).first()

    if not schedule:

        return jsonify({"ok": False, "error": "Không tìm thấy lịch hẹn."}), 404

    data = request.get_json(silent=True) or {}

    decision = str(data.get("decision") or "").strip().lower()

    ok, err = respond_to_schedule(schedule, g.current_user, decision)

    if not ok:

        return jsonify({"ok": False, "error": err}), 400

    return jsonify({"ok": True, "card": serialize_schedule_card(schedule, g.current_user)})





@schedules_bp.route("/api/schedules/<schedule_uid>/enter", methods=["POST"])

@login_required

def api_enter_schedule(schedule_uid):

    schedule = RetakeSchedule.query.filter_by(schedule_uid=schedule_uid).first()

    if not schedule:

        return jsonify({"ok": False, "error": "Không tìm thấy lịch hẹn."}), 404

    attempt, err = enter_schedule_attempt(schedule, g.current_user, theme_id=get_active_theme_id())

    if err:

        return jsonify({"ok": False, "error": err}), 400

    target_url = (

        url_for("schedules.schedule_detail", schedule_uid=schedule.schedule_uid)

        if attempt.status == "completed"

        else url_for("quiz.play_quiz", attempt_uid=attempt.attempt_uid)

    )

    return jsonify({"ok": True, "attempt_uid": attempt.attempt_uid, "target_url": target_url})





@schedules_bp.route("/api/schedules/<schedule_uid>/drift", methods=["GET"])

@login_required

def api_schedule_drift(schedule_uid):

    schedule = RetakeSchedule.query.filter_by(schedule_uid=schedule_uid).first()

    if not schedule:

        return jsonify({"ok": False, "error": "Không tìm thấy lịch hẹn."}), 404

    if g.current_user.id not in (schedule.user_a_id, schedule.user_b_id):

        return jsonify({"ok": False, "error": "Không có quyền xem lịch hẹn này."}), 403

    sync_schedule_status(schedule)

    card = serialize_schedule_card(schedule, g.current_user)

    drift_report = compute_schedule_drift_report(schedule, g.current_user) if schedule.status == "completed" else None

    return jsonify({"ok": True, "card": card, "drift": drift_report})
