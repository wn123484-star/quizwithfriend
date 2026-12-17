from datetime import datetime, date, timezone
from app.extensions import BigIntPK, db


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Notification(db.Model):
    __tablename__ = "notifications"

    id = db.Column(BigIntPK, primary_key=True, autoincrement=True)
    user_id = db.Column(BigIntPK, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    guest_session_id = db.Column(BigIntPK, db.ForeignKey("guest_sessions.id", ondelete="CASCADE"), nullable=True, index=True)
    notif_type = db.Column(db.String(32), nullable=False, default="info", index=True)
    title = db.Column(db.String(140), nullable=False)
    body = db.Column(db.String(320), nullable=False)
    target_url = db.Column(db.String(255), nullable=True)
    is_read = db.Column(db.Boolean, nullable=False, default=False, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)


class AIApiKey(db.Model):
    __tablename__ = "ai_api_keys"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    label = db.Column(db.String(80), nullable=False, default="Groq Key")
    encrypted_key = db.Column(db.Text, nullable=False)
    masked_key = db.Column(db.String(40), nullable=False)
    provider = db.Column(db.String(24), nullable=False, default="groq")
    is_active = db.Column(db.Boolean, nullable=False, default=True, index=True)
    priority = db.Column(db.Integer, nullable=False, default=10)
    usage_today = db.Column(db.Integer, nullable=False, default=0)
    usage_total = db.Column(db.Integer, nullable=False, default=0)
    usage_date = db.Column(db.Date, nullable=False, default=date.today)
    cooldown_until = db.Column(db.DateTime, nullable=True, index=True)
    last_test_status = db.Column(db.String(24), nullable=False, default="untested")
    last_test_message = db.Column(db.String(255), nullable=True)
    last_latency_ms = db.Column(db.Integer, nullable=True)
    last_tested_at = db.Column(db.DateTime, nullable=True)
    last_used_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class AIConfig(db.Model):
    __tablename__ = "ai_config"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    is_enabled = db.Column(db.Boolean, nullable=False, default=True)
    require_mutual_reveal = db.Column(db.Boolean, nullable=False, default=True)
    allow_guests = db.Column(db.Boolean, nullable=False, default=False)
    primary_model = db.Column(db.String(100), nullable=False, default="llama-3.3-70b-versatile")
    fallback_model = db.Column(db.String(100), nullable=False, default="llama-3.1-8b-instant")
    available_models_json = db.Column(db.Text, nullable=True)
    tone_preset = db.Column(db.String(32), nullable=False, default="warm_youth")
    daily_limit_per_user = db.Column(db.Integer, nullable=False, default=5)
    rotation_strategy = db.Column(db.String(24), nullable=False, default="round_robin")
    last_rotated_key_id = db.Column(db.Integer, nullable=True)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)


class AIEvaluation(db.Model):
    __tablename__ = "ai_evaluations"

    id = db.Column(BigIntPK, primary_key=True, autoincrement=True)
    eval_type = db.Column(db.String(32), nullable=False, index=True)
    ref_key = db.Column(db.String(128), unique=True, nullable=False, index=True)
    provider = db.Column(db.String(24), nullable=False, default="groq")
    model_name = db.Column(db.String(100), nullable=False)
    api_key_id = db.Column(db.Integer, db.ForeignKey("ai_api_keys.id", ondelete="SET NULL"), nullable=True)
    consent_level = db.Column(db.String(20), nullable=False, default="detailed")
    prompt_tokens = db.Column(db.Integer, nullable=False, default=0)
    completion_tokens = db.Column(db.Integer, nullable=False, default=0)
    latency_ms = db.Column(db.Integer, nullable=False, default=0)
    result_json = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="success")
    error_message = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)


class SystemSetting(db.Model):
    __tablename__ = "system_settings"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    setting_key = db.Column(db.String(80), unique=True, nullable=False, index=True)
    setting_value = db.Column(db.Text, nullable=True)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)


class AuditLog(db.Model):
    __tablename__ = "audit_logs"

    id = db.Column(BigIntPK, primary_key=True, autoincrement=True)
    actor_user_id = db.Column(BigIntPK, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    action = db.Column(db.String(64), nullable=False, index=True)
    target_type = db.Column(db.String(40), nullable=True)
    target_id = db.Column(db.String(64), nullable=True)
    detail_json = db.Column(db.Text, nullable=True)
    ip_address = db.Column(db.String(64), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)
