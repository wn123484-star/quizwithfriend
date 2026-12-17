from flask import Blueprint, flash, g, jsonify, redirect, render_template, request, url_for
from flask_socketio import join_room
from sqlalchemy import desc
from app.models.bank import Question
from app.models.live import LiveRoom, LiveRoomMember
from app.services.auth_service import get_active_theme_id, get_or_create_guest_session
from app.services.live_room_service import (
    add_deck_to_room,
    build_live_room_state,
    create_live_room,
    enter_active_round_attempt,
    host_finish_session,
    host_force_intermission,
    join_live_room,
    kick_member_from_room,
    ping_member_presence,
    remove_deck_from_room,
    toggle_member_ready,
)
from app.extensions import socketio

live_bp = Blueprint("live", __name__)


def _ensure_identity(raw_name):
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


@live_bp.route("/live")
def live_hub():
    total_questions = Question.query.filter_by(is_active=True).count()
    recent_rooms = []
    if g.current_user:
        recent_rooms = (
            LiveRoom.query.join(LiveRoomMember, LiveRoomMember.live_room_id == LiveRoom.id)
            .filter(LiveRoomMember.user_id == g.current_user.id)
            .order_by(desc(LiveRoom.updated_at))
            .limit(8)
            .all()
        )
    elif g.current_guest:
        recent_rooms = (
            LiveRoom.query.join(LiveRoomMember, LiveRoomMember.live_room_id == LiveRoom.id)
            .filter(LiveRoomMember.guest_session_id == g.current_guest.id)
            .order_by(desc(LiveRoom.updated_at))
            .limit(8)
            .all()
        )
    return render_template("live/hub.html", total_questions=total_questions, recent_rooms=recent_rooms)


@live_bp.route("/live/<room_code>")
def live_room_view(room_code):
    clean_code = str(room_code or "").strip().upper()
    live_room = LiveRoom.query.filter_by(room_code=clean_code).first()
    if not live_room:
        flash("Mã phòng không tồn tại hoặc đã đóng.", "warning")
        return redirect(url_for("live.live_hub"))

    if g.current_user or g.current_guest:
        name = g.current_user.display_name if g.current_user else g.current_guest.display_name
        join_live_room(live_room, display_name=name, user=g.current_user, guest=g.current_guest)

    room_state = build_live_room_state(live_room, viewer_user=g.current_user, viewer_guest=g.current_guest)
    room_url = url_for("live.live_room_view", room_code=live_room.room_code, _external=True)
    return render_template("live/room.html", live_room=live_room, room_state=room_state, room_url=room_url)


@live_bp.route("/api/live/create", methods=["POST"])
def api_live_create():
    data = request.get_json(silent=True) or {}
    user, guest, resolved_name = _ensure_identity(data.get("display_name"))
    if not user and not guest:
        return jsonify({"ok": False, "error": "Hãy nhập tên hiển thị trước khi tạo phòng."}), 400

    title = str(data.get("title") or "").strip()[:120] or f"Phòng của {resolved_name}"
    live_room = create_live_room(title=title, display_name=resolved_name, user=user, guest=guest)
    return jsonify(
        {
            "ok": True,
            "room_code": live_room.room_code,
            "room_url": url_for("live.live_room_view", room_code=live_room.room_code),
        }
    )


@live_bp.route("/api/live/join", methods=["POST"])
def api_live_join():
    data = request.get_json(silent=True) or {}
    clean_code = str(data.get("room_code") or "").strip().upper()
    live_room = LiveRoom.query.filter_by(room_code=clean_code).first()
    if not live_room:
        return jsonify({"ok": False, "error": "Không tìm thấy phòng với mã này."}), 404

    user, guest, resolved_name = _ensure_identity(data.get("display_name"))
    if not user and not guest:
        return jsonify({"ok": False, "error": "Hãy nhập tên hiển thị để vào phòng."}), 400

    join_live_room(live_room, display_name=resolved_name, user=user, guest=guest)
    return jsonify(
        {
            "ok": True,
            "room_code": live_room.room_code,
            "room_url": url_for("live.live_room_view", room_code=live_room.room_code),
            "state": build_live_room_state(live_room, viewer_user=user, viewer_guest=guest),
        }
    )


@live_bp.route("/api/live/<room_code>/state", methods=["GET"])
def api_live_state(room_code):
    live_room = LiveRoom.query.filter_by(room_code=str(room_code or "").strip().upper()).first()
    if not live_room:
        return jsonify({"ok": False, "error": "Phòng không tồn tại."}), 404
    if g.current_user or g.current_guest:
        ping_member_presence(live_room, user=g.current_user, guest=g.current_guest, is_online=True)
    return jsonify({"ok": True, "state": build_live_room_state(live_room, viewer_user=g.current_user, viewer_guest=g.current_guest)})


@live_bp.route("/api/live/<room_code>/decks", methods=["POST"])
def api_live_add_deck(room_code):
    live_room = LiveRoom.query.filter_by(room_code=str(room_code or "").strip().upper()).first()
    if not live_room:
        return jsonify({"ok": False, "error": "Phòng không tồn tại."}), 404
    if not g.current_user and not g.current_guest:
        return jsonify({"ok": False, "error": "Hãy nhập tên hiển thị để tham gia phòng."}), 401

    data = request.get_json(silent=True) or {}
    seed_code = str(data.get("seed_code") or "").strip().upper() or None
    q_count = int(data.get("question_count") or 20)
    display_name = g.current_user.display_name if g.current_user else g.current_guest.display_name

    deck, err = add_deck_to_room(
        live_room=live_room,
        seed_code=seed_code,
        question_count=q_count,
        user=g.current_user,
        guest=g.current_guest,
        display_name=display_name,
    )
    if err:
        return jsonify({"ok": False, "error": err}), 400
    return jsonify({"ok": True, "deck_id": deck.id, "state": build_live_room_state(live_room, viewer_user=g.current_user, viewer_guest=g.current_guest)})


@live_bp.route("/api/live/<room_code>/decks/<int:deck_id>", methods=["DELETE"])
def api_live_remove_deck(room_code, deck_id):
    live_room = LiveRoom.query.filter_by(room_code=str(room_code or "").strip().upper()).first()
    if not live_room:
        return jsonify({"ok": False, "error": "Phòng không tồn tại."}), 404
    ok, err = remove_deck_from_room(live_room, deck_id, user=g.current_user, guest=g.current_guest)
    if not ok:
        return jsonify({"ok": False, "error": err}), 400
    return jsonify({"ok": True, "state": build_live_room_state(live_room, viewer_user=g.current_user, viewer_guest=g.current_guest)})


@live_bp.route("/api/live/<room_code>/ready", methods=["POST"])
def api_live_ready(room_code):
    live_room = LiveRoom.query.filter_by(room_code=str(room_code or "").strip().upper()).first()
    if not live_room:
        return jsonify({"ok": False, "error": "Phòng không tồn tại."}), 404
    data = request.get_json(silent=True) or {}
    is_ready = bool(data.get("is_ready", True))
    ok, err = toggle_member_ready(live_room, is_ready=is_ready, user=g.current_user, guest=g.current_guest)
    if not ok:
        return jsonify({"ok": False, "error": err}), 400
    return jsonify({"ok": True, "state": build_live_room_state(live_room, viewer_user=g.current_user, viewer_guest=g.current_guest)})


@live_bp.route("/api/live/<room_code>/enter-round", methods=["POST"])
def api_live_enter_round(room_code):
    live_room = LiveRoom.query.filter_by(room_code=str(room_code or "").strip().upper()).first()
    if not live_room:
        return jsonify({"ok": False, "error": "Phòng không tồn tại."}), 404
    attempt, err = enter_active_round_attempt(
        live_room,
        user=g.current_user,
        guest=g.current_guest,
        theme_id=get_active_theme_id(),
    )
    if err:
        return jsonify({"ok": False, "error": err}), 400
    target_url = (
        url_for("quiz.result_view", attempt_uid=attempt.attempt_uid)
        if attempt.status == "completed"
        else url_for("quiz.play_quiz", attempt_uid=attempt.attempt_uid)
    )
    return jsonify({"ok": True, "attempt_uid": attempt.attempt_uid, "target_url": target_url})


@live_bp.route("/api/live/<room_code>/force-intermission", methods=["POST"])
def api_live_force_intermission(room_code):
    live_room = LiveRoom.query.filter_by(room_code=str(room_code or "").strip().upper()).first()
    if not live_room:
        return jsonify({"ok": False, "error": "Phòng không tồn tại."}), 404
    ok, err = host_force_intermission(live_room, user=g.current_user, guest=g.current_guest)
    if not ok:
        return jsonify({"ok": False, "error": err}), 400
    return jsonify({"ok": True, "state": build_live_room_state(live_room, viewer_user=g.current_user, viewer_guest=g.current_guest)})


@live_bp.route("/api/live/<room_code>/finish", methods=["POST"])
def api_live_finish(room_code):
    live_room = LiveRoom.query.filter_by(room_code=str(room_code or "").strip().upper()).first()
    if not live_room:
        return jsonify({"ok": False, "error": "Phòng không tồn tại."}), 404
    ok, err = host_finish_session(live_room, user=g.current_user, guest=g.current_guest)
    if not ok:
        return jsonify({"ok": False, "error": err}), 400
    return jsonify({"ok": True, "state": build_live_room_state(live_room, viewer_user=g.current_user, viewer_guest=g.current_guest)})


@live_bp.route("/api/live/<room_code>/kick/<int:member_id>", methods=["POST"])
def api_live_kick(room_code, member_id):
    live_room = LiveRoom.query.filter_by(room_code=str(room_code or "").strip().upper()).first()
    if not live_room:
        return jsonify({"ok": False, "error": "Phòng không tồn tại."}), 404
    ok, err = kick_member_from_room(live_room, member_id, user=g.current_user, guest=g.current_guest)
    if not ok:
        return jsonify({"ok": False, "error": err}), 400
    return jsonify({"ok": True, "state": build_live_room_state(live_room, viewer_user=g.current_user, viewer_guest=g.current_guest)})


@socketio.on("live_join")
def handle_live_join(data):
    from app.services.auth_service import load_current_identity
    load_current_identity()
    code = str((data or {}).get("room_code") or "").strip().upper()
    if not code:
        return
    join_room(f"live_room_{code}")
    live_room = LiveRoom.query.filter_by(room_code=code).first()
    if live_room and (g.current_user or g.current_guest):
        ping_member_presence(live_room, user=g.current_user, guest=g.current_guest, is_online=True)


@socketio.on("live_ping")
def handle_live_ping(data):
    from app.services.auth_service import load_current_identity
    load_current_identity()
    code = str((data or {}).get("room_code") or "").strip().upper()
    if not code:
        return
    live_room = LiveRoom.query.filter_by(room_code=code).first()
    if live_room and (g.current_user or g.current_guest):
        ping_member_presence(live_room, user=g.current_user, guest=g.current_guest, is_online=True)
