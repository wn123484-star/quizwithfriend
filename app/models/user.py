from datetime import date, datetime, timezone
import bcrypt
from app.extensions import BigIntPK, db


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(BigIntPK, primary_key=True, autoincrement=True)
    username = db.Column(db.String(40), unique=True, nullable=False, index=True)
    email = db.Column(db.String(160), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=True)
    display_name = db.Column(db.String(64), nullable=False)
    avatar_seed = db.Column(db.String(32), nullable=False, default="fox")
    role = db.Column(db.String(16), nullable=False, default="user", index=True)
    theme_id = db.Column(db.String(24), nullable=False, default="sage")
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    last_login_at = db.Column(db.DateTime, nullable=True)

    oauth_accounts = db.relationship("OAuthAccount", backref="user", lazy="dynamic", cascade="all, delete-orphan")

    def set_password(self, raw_password):
        hashed = bcrypt.hashpw(str(raw_password).encode("utf-8"), bcrypt.gensalt())
        self.password_hash = hashed.decode("utf-8")

    def check_password(self, raw_password):
        if not self.password_hash:
            return False
        try:
            return bcrypt.checkpw(str(raw_password).encode("utf-8"), self.password_hash.encode("utf-8"))
        except ValueError:
            return False

    def is_admin(self):
        return self.role == "admin"

    def is_staff(self):
        return self.role in ("admin", "mod")


class OAuthAccount(db.Model):
    __tablename__ = "oauth_accounts"

    id = db.Column(BigIntPK, primary_key=True, autoincrement=True)
    user_id = db.Column(BigIntPK, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    provider = db.Column(db.String(32), nullable=False, default="google")
    provider_user_id = db.Column(db.String(128), nullable=False)
    email = db.Column(db.String(160), nullable=True)
    linked_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    __table_args__ = (
        db.UniqueConstraint("provider", "provider_user_id", name="uq_oauth_provider_uid"),
    )


class GuestSession(db.Model):
    __tablename__ = "guest_sessions"

    id = db.Column(BigIntPK, primary_key=True, autoincrement=True)
    guest_token = db.Column(db.String(64), unique=True, nullable=False, index=True)
    display_name = db.Column(db.String(64), nullable=False, default="Khách")
    theme_id = db.Column(db.String(24), nullable=False, default="sage")
    claimed_by_user_id = db.Column(BigIntPK, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    ip_hash = db.Column(db.String(64), nullable=True)
    user_agent = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    last_seen_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)


class SiteVisitor(db.Model):
    __tablename__ = "site_visitors"

    id = db.Column(BigIntPK, primary_key=True, autoincrement=True)
    visit_date = db.Column(db.Date, nullable=False, default=date.today, index=True)
    visitor_hash = db.Column(db.String(64), nullable=False, index=True)
    user_agent = db.Column(db.String(255), nullable=True)
    last_path = db.Column(db.String(160), nullable=True)
    page_views = db.Column(db.Integer, nullable=False, default=1)
    first_seen_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    last_seen_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    __table_args__ = (
        db.UniqueConstraint("visit_date", "visitor_hash", name="uq_site_visitor_day_hash"),
    )
