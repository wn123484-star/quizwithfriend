from app.extensions import db, socketio
from app.models.system import Notification


def serialize_notification(notif):
    return {
        "id": notif.id,
        "type": notif.notif_type,
        "title": notif.title,
        "body": notif.body,
        "target_url": notif.target_url or "",
        "is_read": bool(notif.is_read),
        "created_at": notif.created_at.strftime("%H:%M · %d/%m/%Y") if notif.created_at else "",
    }


def create_notification(title, body, notif_type="info", target_url=None, user_id=None, guest_session_id=None):
    if not user_id and not guest_session_id:
        return None
    notif = Notification(
        user_id=user_id,
        guest_session_id=guest_session_id,
        notif_type=notif_type,
        title=str(title)[:140],
        body=str(body)[:320],
        target_url=target_url,
        is_read=False,
    )
    db.session.add(notif)
    db.session.commit()
    payload = serialize_notification(notif)
    if user_id:
        socketio.emit("new_notification", payload, to=f"user_{user_id}")
    elif guest_session_id:
        socketio.emit("new_notification", payload, to=f"guest_{guest_session_id}")
    return notif


def get_unread_count(user=None, guest=None):
    if user:
        return Notification.query.filter_by(user_id=user.id, is_read=False).count()
    if guest:
        return Notification.query.filter_by(guest_session_id=guest.id, is_read=False).count()
    return 0


def list_recent_notifications(user=None, guest=None, limit=20):
    if user:
        rows = (
            Notification.query.filter_by(user_id=user.id)
            .order_by(Notification.created_at.desc())
            .limit(limit)
            .all()
        )
    elif guest:
        rows = (
            Notification.query.filter_by(guest_session_id=guest.id)
            .order_by(Notification.created_at.desc())
            .limit(limit)
            .all()
        )
    else:
        rows = []
    return [serialize_notification(n) for n in rows]
