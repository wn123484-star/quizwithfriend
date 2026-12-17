from datetime import datetime, timezone
from app.extensions import BigIntPK, db


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class LiveRoom(db.Model):
    __tablename__ = "live_rooms"

    id = db.Column(BigIntPK, primary_key=True, autoincrement=True)
    room_code = db.Column(db.String(12), unique=True, nullable=False, index=True)
    title = db.Column(db.String(120), nullable=False, default="Phòng cùng làm")
    host_user_id = db.Column(BigIntPK, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    host_guest_id = db.Column(BigIntPK, db.ForeignKey("guest_sessions.id", ondelete="SET NULL"), nullable=True)
    status = db.Column(db.String(24), nullable=False, default="LOBBY", index=True)
    current_deck_order = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    members = db.relationship("LiveRoomMember", backref="live_room", cascade="all, delete-orphan", lazy="selectin")
    decks = db.relationship(
        "LiveRoomDeck",
        backref="live_room",
        order_by="LiveRoomDeck.deck_order",
        cascade="all, delete-orphan",
        lazy="selectin",
    )


class LiveRoomMember(db.Model):
    __tablename__ = "live_room_members"

    id = db.Column(BigIntPK, primary_key=True, autoincrement=True)
    live_room_id = db.Column(BigIntPK, db.ForeignKey("live_rooms.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = db.Column(BigIntPK, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    guest_session_id = db.Column(BigIntPK, db.ForeignKey("guest_sessions.id", ondelete="SET NULL"), nullable=True, index=True)
    display_name = db.Column(db.String(64), nullable=False)
    is_online = db.Column(db.Boolean, nullable=False, default=True)
    is_ready = db.Column(db.Boolean, nullable=False, default=False)
    joined_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    last_ping_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)


class LiveRoomDeck(db.Model):
    __tablename__ = "live_room_decks"

    id = db.Column(BigIntPK, primary_key=True, autoincrement=True)
    live_room_id = db.Column(BigIntPK, db.ForeignKey("live_rooms.id", ondelete="CASCADE"), nullable=False, index=True)
    deck_order = db.Column(db.Integer, nullable=False, default=1)
    room_id = db.Column(BigIntPK, db.ForeignKey("quiz_rooms.id", ondelete="CASCADE"), nullable=False, index=True)
    share_group_id = db.Column(BigIntPK, db.ForeignKey("share_groups.id", ondelete="SET NULL"), nullable=True)
    proposed_by_user_id = db.Column(BigIntPK, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    proposed_by_guest_id = db.Column(BigIntPK, db.ForeignKey("guest_sessions.id", ondelete="SET NULL"), nullable=True)
    proposed_by_name = db.Column(db.String(64), nullable=False)
    status = db.Column(db.String(24), nullable=False, default="QUEUED", index=True)
    started_at = db.Column(db.DateTime, nullable=True)
    completed_at = db.Column(db.DateTime, nullable=True)

    quiz_room = db.relationship("QuizRoom")
    share_group = db.relationship("ShareGroup")
