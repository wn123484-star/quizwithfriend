from datetime import datetime, timezone
from app.extensions import BigIntPK, db


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class QuizRoom(db.Model):
    __tablename__ = "quiz_rooms"

    id = db.Column(BigIntPK, primary_key=True, autoincrement=True)
    seed_code = db.Column(db.String(24), unique=True, nullable=False, index=True)
    title = db.Column(db.String(160), nullable=True)
    creator_user_id = db.Column(BigIntPK, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    creator_guest_id = db.Column(BigIntPK, db.ForeignKey("guest_sessions.id", ondelete="SET NULL"), nullable=True)
    question_count = db.Column(db.Integer, nullable=False, default=20)
    question_ids_json = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class ShareGroup(db.Model):
    __tablename__ = "share_groups"

    id = db.Column(BigIntPK, primary_key=True, autoincrement=True)
    group_code = db.Column(db.String(24), unique=True, nullable=False, index=True)
    room_id = db.Column(BigIntPK, db.ForeignKey("quiz_rooms.id", ondelete="CASCADE"), nullable=False, index=True)
    group_type = db.Column(db.String(24), nullable=False, default="quick_share", index=True)
    live_room_id = db.Column(BigIntPK, nullable=True, index=True)
    retake_schedule_id = db.Column(BigIntPK, nullable=True, index=True)
    creator_user_id = db.Column(BigIntPK, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    creator_guest_id = db.Column(BigIntPK, db.ForeignKey("guest_sessions.id", ondelete="SET NULL"), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    room = db.relationship("QuizRoom", backref=db.backref("share_groups", lazy="dynamic", cascade="all, delete-orphan"))


class QuizAttempt(db.Model):
    __tablename__ = "quiz_attempts"

    id = db.Column(BigIntPK, primary_key=True, autoincrement=True)
    attempt_uid = db.Column(db.String(36), unique=True, nullable=False, index=True)
    room_id = db.Column(BigIntPK, db.ForeignKey("quiz_rooms.id", ondelete="CASCADE"), nullable=False, index=True)
    share_group_id = db.Column(BigIntPK, db.ForeignKey("share_groups.id", ondelete="SET NULL"), nullable=True, index=True)
    schedule_id = db.Column(BigIntPK, nullable=True, index=True)
    user_id = db.Column(BigIntPK, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    guest_session_id = db.Column(BigIntPK, db.ForeignKey("guest_sessions.id", ondelete="SET NULL"), nullable=True, index=True)
    player_name_snapshot = db.Column(db.String(64), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="in_progress", index=True)
    current_index = db.Column(db.Integer, nullable=False, default=0)
    default_reveal_public = db.Column(db.Boolean, nullable=False, default=False)
    used_tts = db.Column(db.Boolean, nullable=False, default=False)
    used_auto_advance = db.Column(db.Boolean, nullable=False, default=False)
    theme_used = db.Column(db.String(24), nullable=False, default="sage")
    hidden_by_owner = db.Column(db.Boolean, nullable=False, default=False, index=True)
    started_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    completed_at = db.Column(db.DateTime, nullable=True, index=True)
    last_activity_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)
    duration_sec = db.Column(db.Integer, nullable=True)

    room = db.relationship("QuizRoom", backref=db.backref("attempts", lazy="dynamic", cascade="all, delete-orphan"))
    share_group = db.relationship("ShareGroup", backref=db.backref("attempts", lazy="dynamic"))
    answers = db.relationship("AttemptAnswer", backref="attempt", cascade="all, delete-orphan", lazy="selectin")


class AttemptAnswer(db.Model):
    __tablename__ = "attempt_answers"

    id = db.Column(BigIntPK, primary_key=True, autoincrement=True)
    attempt_id = db.Column(BigIntPK, db.ForeignKey("quiz_attempts.id", ondelete="CASCADE"), nullable=False, index=True)
    question_id = db.Column(BigIntPK, db.ForeignKey("questions.id", ondelete="CASCADE"), nullable=False, index=True)
    option_index = db.Column(db.SmallInteger, nullable=False)
    answered_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    __table_args__ = (
        db.UniqueConstraint("attempt_id", "question_id", name="uq_attempt_question"),
    )


class ComparisonConsent(db.Model):
    __tablename__ = "comparison_consents"

    id = db.Column(BigIntPK, primary_key=True, autoincrement=True)
    room_id = db.Column(BigIntPK, db.ForeignKey("quiz_rooms.id", ondelete="CASCADE"), nullable=False, index=True)
    share_group_id = db.Column(BigIntPK, db.ForeignKey("share_groups.id", ondelete="SET NULL"), nullable=True, index=True)
    attempt_a_id = db.Column(BigIntPK, db.ForeignKey("quiz_attempts.id", ondelete="CASCADE"), nullable=False, index=True)
    attempt_b_id = db.Column(BigIntPK, db.ForeignKey("quiz_attempts.id", ondelete="CASCADE"), nullable=False, index=True)
    a_consent = db.Column(db.Boolean, nullable=False, default=False)
    b_consent = db.Column(db.Boolean, nullable=False, default=False)
    match_percent = db.Column(db.Float, nullable=True)
    weighted_percent = db.Column(db.Float, nullable=True)
    overlap_count = db.Column(db.Integer, nullable=False, default=0)
    match_count = db.Column(db.Integer, nullable=False, default=0)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    __table_args__ = (
        db.UniqueConstraint("attempt_a_id", "attempt_b_id", name="uq_comparison_pair"),
    )

    @property
    def is_mutual_unlocked(self):
        return bool(self.a_consent and self.b_consent)
