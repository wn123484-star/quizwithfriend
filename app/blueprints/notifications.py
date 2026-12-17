from flask import Blueprint, g, jsonify, make_response, request
from flask_socketio import join_room
from app.extensions import db, socketio
from app.models.system import Notification
from app.services.notification_service import get_unread_count, list_recent_notifications
from app.utils.themes import THEME_MAP

notif_bp = Blueprint("notif", __name__)


@notif_bp.route("/api/notifications", methods=["GET"])
def api_list_notifications():
    items = list_recent_notifications(user=g.current_user, guest=g.current_guest, limit=25)
    unread = get_unread_count(user=g.current_user, guest=g.current_guest)
    return jsonify({"ok": True, "unread_count": unread, "items": items})


@notif_bp.route("/api/notifications/<int:notif_id>/read", methods=["POST"])
def api_mark_read(notif_id):
    notif = db.session.get(Notification, notif_id)
    if not notif:
        return jsonify({"ok": False, "error": "Không tìm thấy thông báo."}), 404
    allowed = False
    if g.current_user and notif.user_id == g.current_user.id:
        allowed = True
    elif g.current_guest and notif.guest_session_id == g.current_guest.id:
        allowed = True
    if not allowed:
        return jsonify({"ok": False, "error": "Không có quyền cập nhật thông báo này."}), 403
    notif.is_read = True
    db.session.commit()
    unread = get_unread_count(user=g.current_user, guest=g.current_guest)
    return jsonify({"ok": True, "unread_count": unread})


@notif_bp.route("/api/notifications/read-all", methods=["POST"])
def api_mark_all_read():
    if g.current_user:
        Notification.query.filter_by(user_id=g.current_user.id, is_read=False).update({"is_read": True})
        db.session.commit()
    elif g.current_guest:
        Notification.query.filter_by(guest_session_id=g.current_guest.id, is_read=False).update({"is_read": True})
        db.session.commit()
    return jsonify({"ok": True, "unread_count": 0})


@notif_bp.route("/api/preferences/theme", methods=["POST"])
def api_update_theme():
    data = request.get_json(silent=True) or {}
    theme_id = str(data.get("theme_id") or "").strip()
    if theme_id not in THEME_MAP:
        return jsonify({"ok": False, "error": "Phong cách giao diện không hợp lệ."}), 400
    if g.current_user:
        g.current_user.theme_id = theme_id
        db.session.commit()
    elif g.current_guest:
        g.current_guest.theme_id = theme_id
        db.session.commit()
    resp = make_response(jsonify({"ok": True, "theme": THEME_MAP[theme_id]}))
    resp.set_cookie("dd_theme", theme_id, max_age=60 * 60 * 24 * 365, samesite="Lax")
    return resp


@socketio.on("connect")
def handle_socket_connect():
    from app.services.auth_service import load_current_identity
    load_current_identity()
    if g.current_user:
        join_room(f"user_{g.current_user.id}")
    elif g.current_guest:
        join_room(f"guest_{g.current_guest.id}")
