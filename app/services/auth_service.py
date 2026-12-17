import re
import secrets
from datetime import datetime, timezone
from flask import g, request, session
from app.extensions import db
from app.models.live import LiveRoom, LiveRoomDeck, LiveRoomMember
from app.models.quiz import QuizAttempt, QuizRoom, ShareGroup
from app.models.system import AuditLog, Notification
from app.models.user import GuestSession, User
from app.utils.crypto import sha256_text, slugify_vi
from app.utils.themes import THEME_MAP

GUEST_COOKIE_NAME = "dd_guest_token"
GUEST_COOKIE_MAX_AGE = 60 * 60 * 24 * 30
USERNAME_RE = re.compile(r"^[a-z0-9_]{3,30}$")


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def load_current_identity():
    g.current_user = None
    g.current_guest = None
    g.pending_guest_cookie = None

    user_id = session.get("user_id")
    if user_id:
        user = db.session.get(User, user_id)
        if user and user.is_active:
            g.current_user = user
        else:
            session.pop("user_id", None)

    guest_token = request.cookies.get(GUEST_COOKIE_NAME, "").strip()
    if guest_token:
        guest = GuestSession.query.filter_by(guest_token=guest_token).first()
        if guest and guest.claimed_by_user_id is None:
            g.current_guest = guest


def get_or_create_guest_session(display_name, theme_id=None):
    clean_name = str(display_name or "").strip()[:64] or "Bạn mới"
    safe_theme = theme_id if theme_id in THEME_MAP else "sage"
    guest = getattr(g, "current_guest", None)
    if guest is None:
        token = secrets.token_urlsafe(32)[:48]
        ip_raw = request.headers.get("X-Forwarded-For", request.remote_addr or "")
        guest = GuestSession(
            guest_token=token,
            display_name=clean_name,
            theme_id=safe_theme,
            ip_hash=sha256_text(ip_raw)[:32] if ip_raw else None,
            user_agent=str(request.user_agent.string or "")[:250],
        )
        db.session.add(guest)
        db.session.commit()
        g.current_guest = guest
        g.pending_guest_cookie = token
    else:
        changed = False
        if clean_name and guest.display_name != clean_name:
            guest.display_name = clean_name
            changed = True
        if theme_id and theme_id in THEME_MAP and guest.theme_id != theme_id:
            guest.theme_id = theme_id
            changed = True
        if changed:
            db.session.commit()
    return guest


def attach_guest_cookie_if_needed(response):
    token = getattr(g, "pending_guest_cookie", None)
    if token:
        response.set_cookie(
            GUEST_COOKIE_NAME,
            token,
            max_age=GUEST_COOKIE_MAX_AGE,
            httponly=True,
            samesite="Lax",
        )
    return response


def claim_guest_data_for_user(user):
    guest_token = request.cookies.get(GUEST_COOKIE_NAME, "").strip()
    if not guest_token:
        return 0
    guest = GuestSession.query.filter_by(guest_token=guest_token).first()
    if not guest or guest.claimed_by_user_id is not None:
        return 0

    merged_attempts = QuizAttempt.query.filter_by(guest_session_id=guest.id, user_id=None).update(
        {"user_id": user.id}, synchronize_session=False
    )
    QuizRoom.query.filter_by(creator_guest_id=guest.id, creator_user_id=None).update(
        {"creator_user_id": user.id}, synchronize_session=False
    )
    ShareGroup.query.filter_by(creator_guest_id=guest.id, creator_user_id=None).update(
        {"creator_user_id": user.id}, synchronize_session=False
    )
    LiveRoom.query.filter_by(host_guest_id=guest.id, host_user_id=None).update(
        {"host_user_id": user.id}, synchronize_session=False
    )
    LiveRoomMember.query.filter_by(guest_session_id=guest.id, user_id=None).update(
        {"user_id": user.id}, synchronize_session=False
    )
    LiveRoomDeck.query.filter_by(proposed_by_guest_id=guest.id, proposed_by_user_id=None).update(
        {"proposed_by_user_id": user.id}, synchronize_session=False
    )
    Notification.query.filter_by(guest_session_id=guest.id, user_id=None).update(
        {"user_id": user.id}, synchronize_session=False
    )

    guest.claimed_by_user_id = user.id
    db.session.commit()
    g.current_guest = None
    return merged_attempts


def login_user_session(user, remember=True):
    session.clear()
    session["user_id"] = user.id
    session.permanent = bool(remember)
    user.last_login_at = utcnow()
    db.session.commit()
    g.current_user = user
    merged = claim_guest_data_for_user(user)
    return merged


def logout_user_session():
    session.pop("user_id", None)
    g.current_user = None


def generate_unique_username(seed_text):
    base = slugify_vi(seed_text).replace("-", "_")
    base = re.sub(r"[^a-z0-9_]", "", base)[:22]
    if len(base) < 3:
        base = "ban_moi"
    candidate = base
    suffix = 1
    while User.query.filter_by(username=candidate).first() is not None:
        suffix += 1
        candidate = f"{base[:24]}_{suffix}"
    return candidate


def validate_username(username):
    clean = str(username or "").strip().lower()
    if not USERNAME_RE.match(clean):
        return None, "Tên đăng nhập chỉ gồm chữ thường không dấu, số hoặc dấu gạch dưới (3–30 ký tự)."
    return clean, None


def get_active_theme_id():
    if g.current_user and g.current_user.theme_id in THEME_MAP:
        return g.current_user.theme_id
    if g.current_guest and g.current_guest.theme_id in THEME_MAP:
        return g.current_guest.theme_id
    cookie_theme = request.cookies.get("dd_theme", "").strip()
    if cookie_theme in THEME_MAP:
        return cookie_theme
    return "sage"


def log_audit(action, target_type=None, target_id=None, detail_json=None, actor_user_id=None):
    uid = actor_user_id
    if uid is None and getattr(g, "current_user", None):
        uid = g.current_user.id
    ip_addr = request.headers.get("X-Forwarded-For", request.remote_addr or "")[:60]
    entry = AuditLog(
        actor_user_id=uid,
        action=action,
        target_type=target_type,
        target_id=str(target_id) if target_id is not None else None,
        detail_json=detail_json,
        ip_address=ip_addr,
    )
    db.session.add(entry)
    db.session.commit()
