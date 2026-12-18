import re
import secrets
from datetime import date, datetime, timedelta, timezone
from flask import g, request, session
from app.extensions import db
from app.models.live import LiveRoom, LiveRoomDeck, LiveRoomMember
from app.models.quiz import QuizAttempt, QuizRoom, ShareGroup
from app.models.system import AuditLog, Notification
from app.models.user import GuestSession, SiteVisitor, User
from app.utils.crypto import sha256_text
from app.utils.themes import THEME_MAP

GUEST_COOKIE_NAME = "dd_guest_token"
GUEST_COOKIE_MAX_AGE = 60 * 60 * 24 * 30
USERNAME_RE = re.compile(r"^[a-z0-9_]{3,30}$")


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def get_client_ip():
    forwarded = request.headers.get("X-Forwarded-For", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.remote_addr or ""


def record_site_visitor():
    if request.method != "GET":
        return
    path = request.path or "/"
    if path.startswith(("/static/", "/api/", "/admin/api/", "/socket.io/", "/favicon.ico")):
        return
    try:
        ip = get_client_ip()
        ua = (request.headers.get("User-Agent") or "")[:255]
        today = date.today()
        v_hash = sha256_text(f"{today.isoformat()}|{ip}|{ua}")
        rec = SiteVisitor.query.filter_by(visit_date=today, visitor_hash=v_hash).first()
        now = utcnow()
        if rec is None:
            rec = SiteVisitor(
                visit_date=today,
                visitor_hash=v_hash,
                user_agent=ua,
                last_path=path[:160],
                page_views=1,
                first_seen_at=now,
                last_seen_at=now,
            )
            db.session.add(rec)
        else:
            rec.page_views = int(rec.page_views or 0) + 1
            rec.last_path = path[:160]
            rec.last_seen_at = now
        db.session.commit()
    except Exception:
        db.session.rollback()


def load_current_identity():
    g.current_user = None
    g.current_guest = None
    g.new_guest_token = None

    user_id = session.get("user_id")
    if user_id:
        user = db.session.get(User, int(user_id))
        if user and user.is_active:
            g.current_user = user
            return
        session.pop("user_id", None)

    guest_token = request.cookies.get(GUEST_COOKIE_NAME) or session.get("guest_token")
    if guest_token:
        guest = GuestSession.query.filter_by(guest_token=guest_token).first()
        if guest and not guest.claimed_by_user_id:
            now = utcnow()
            if not guest.last_seen_at or (now - guest.last_seen_at) > timedelta(minutes=5):
                try:
                    guest.last_seen_at = now
                    db.session.commit()
                except Exception:
                    db.session.rollback()
            g.current_guest = guest


def get_or_create_guest_session(display_name=None, theme_id=None):
    clean_name = (display_name or "").strip()[:64] or "Khách"
    clean_theme = theme_id if theme_id in THEME_MAP else None

    if g.current_guest:
        changed = False
        if display_name and g.current_guest.display_name != clean_name:
            g.current_guest.display_name = clean_name
            changed = True
        if clean_theme and g.current_guest.theme_id != clean_theme:
            g.current_guest.theme_id = clean_theme
            changed = True
        g.current_guest.last_seen_at = utcnow()
        if changed:
            db.session.commit()
        else:
            db.session.commit()
        return g.current_guest

    token = secrets.token_urlsafe(32)[:64]
    ip = get_client_ip()
    ua = (request.headers.get("User-Agent") or "")[:255]
    guest = GuestSession(
        guest_token=token,
        display_name=clean_name,
        theme_id=clean_theme or session.get("theme_id") or "sage",
        ip_hash=sha256_text(ip) if ip else None,
        user_agent=ua,
    )
    db.session.add(guest)
    db.session.commit()
    g.current_guest = guest
    g.new_guest_token = token
    session["guest_token"] = token
    return guest


def attach_guest_cookie_if_needed(response):
    token = getattr(g, "new_guest_token", None)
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
    guest_token = request.cookies.get(GUEST_COOKIE_NAME) or session.get("guest_token")
    if not guest_token:
        return 0
    guest = GuestSession.query.filter_by(guest_token=guest_token).first()
    if not guest or guest.claimed_by_user_id:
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
    guest_members = LiveRoomMember.query.filter_by(guest_session_id=guest.id, user_id=None).all()
    for gm in guest_members:
        dup = LiveRoomMember.query.filter_by(live_room_id=gm.live_room_id, user_id=user.id).first()
        if dup:
            db.session.delete(gm)
        else:
            gm.user_id = user.id
    LiveRoomDeck.query.filter_by(proposed_by_guest_id=guest.id, proposed_by_user_id=None).update(
        {"proposed_by_user_id": user.id}, synchronize_session=False
    )
    Notification.query.filter_by(guest_session_id=guest.id, user_id=None).update(
        {"user_id": user.id}, synchronize_session=False
    )

    guest.claimed_by_user_id = user.id
    guest.last_seen_at = utcnow()
    db.session.commit()
    session.pop("guest_token", None)
    return int(merged_attempts or 0)


def login_user_session(user, remember=True):
    merged = claim_guest_data_for_user(user)
    session.permanent = bool(remember)
    session["user_id"] = int(user.id)
    session["theme_id"] = user.theme_id or "sage"
    user.last_login_at = utcnow()
    db.session.commit()
    g.current_user = user
    g.current_guest = None
    return merged


def logout_user_session():
    session.pop("user_id", None)
    g.current_user = None


def get_active_theme_id():
    if g.current_user and g.current_user.theme_id in THEME_MAP:
        return g.current_user.theme_id
    if g.current_guest and g.current_guest.theme_id in THEME_MAP:
        return g.current_guest.theme_id
    sess_theme = session.get("theme_id")
    if sess_theme in THEME_MAP:
        return sess_theme
    return "sage"


def validate_username(raw_username):
    clean = (raw_username or "").strip().lower()
    if not USERNAME_RE.match(clean):
        return None, "Tên định danh chỉ gồm chữ thường không dấu, số, dấu gạch dưới (3–30 ký tự)."
    return clean, None


def generate_unique_username(seed_text):
    base = re.sub(r"[^a-z0-9_]", "", (seed_text or "user").lower())[:20] or "user"
    if len(base) < 3:
        base = f"{base}_user"
    candidate = base
    suffix = 1
    while User.query.filter_by(username=candidate).first() is not None:
        candidate = f"{base[:24]}_{suffix}"
        suffix += 1
    return candidate


def log_audit(action, target_type=None, target_id=None, detail_json=None, actor_user_id=None):
    actor_id = actor_user_id if actor_user_id is not None else (g.current_user.id if g.current_user else None)
    db.session.add(
        AuditLog(
            actor_user_id=actor_id,
            action=action,
            target_type=target_type,
            target_id=str(target_id) if target_id is not None else None,
            detail_json=detail_json,
            ip_address=get_client_ip()[:64],
        )
    )
    db.session.commit()
