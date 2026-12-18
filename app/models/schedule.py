from datetime import datetime, timezone
from app.extensions import BigIntPK, db


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class RetakeSchedule(db.Model):
    __tablename__ = "retake_schedules"

    id = db.Column(BigIntPK, primary_key=True, autoincrement=True)
    schedule_uid = db.Column(db.String(36), unique=True, nullable=False, index=True)
    retake_mode = db.Column(db.String(20), nullable=False, default="same_deck")
    origin_room_id = db.Column(BigIntPK, db.ForeignKey("quiz_rooms.id", ondelete="CASCADE"), nullable=False, index=True)
    target_room_id = db.Column(BigIntPK, db.ForeignKey("quiz_rooms.id", ondelete="SET NULL"), nullable=True, index=True)
    parent_attempt_a_id = db.Column(BigIntPK, db.ForeignKey("quiz_attempts.id", ondelete="SET NULL"), nullable=True)
    parent_attempt_b_id = db.Column(BigIntPK, db.ForeignKey("quiz_attempts.id", ondelete="SET NULL"), nullable=True)
    user_a_id = db.Column(BigIntPK, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    user_b_id = db.Column(BigIntPK, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    scheduled_for = db.Column(db.DateTime, nullable=False, index=True)
    open_window_days = db.Column(db.Integer, nullable=False, default=7)
    note = db.Column(db.String(280), nullable=True)
    status = db.Column(db.String(24), nullable=False, default="pending_accept", index=True)
    round_number = db.Column(db.Integer, nullable=False, default=2)
    hidden_by_a = db.Column(db.Boolean, nullable=False, default=False)
    hidden_by_b = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)
