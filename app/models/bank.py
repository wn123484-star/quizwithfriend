from datetime import datetime, timezone
from app.extensions import BigIntPK, db


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


question_tags = db.Table(
    "question_tags",
    db.Column("question_id", BigIntPK, db.ForeignKey("questions.id", ondelete="CASCADE"), primary_key=True),
    db.Column("tag_id", db.Integer, db.ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True),
)


class ImportBatch(db.Model):
    __tablename__ = "import_batches"

    id = db.Column(BigIntPK, primary_key=True, autoincrement=True)
    pack_code = db.Column(db.String(64), nullable=False, index=True)
    filename = db.Column(db.String(255), nullable=False)
    file_sha256 = db.Column(db.String(64), nullable=False, index=True)
    total_rows = db.Column(db.Integer, nullable=False, default=0)
    inserted_count = db.Column(db.Integer, nullable=False, default=0)
    updated_count = db.Column(db.Integer, nullable=False, default=0)
    deactivated_count = db.Column(db.Integer, nullable=False, default=0)
    duplicate_text_warnings = db.Column(db.Integer, nullable=False, default=0)
    warning_notes_json = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(24), nullable=False, default="success")
    error_message = db.Column(db.Text, nullable=True)
    imported_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class Category(db.Model):
    __tablename__ = "categories"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(120), unique=True, nullable=False, index=True)
    slug = db.Column(db.String(140), unique=True, nullable=False)
    weight = db.Column(db.Float, nullable=False, default=1.0)
    display_order = db.Column(db.Integer, nullable=False, default=0)


class Tag(db.Model):
    __tablename__ = "tags"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(80), unique=True, nullable=False, index=True)
    slug = db.Column(db.String(100), unique=True, nullable=False)
    weight = db.Column(db.Float, nullable=False, default=1.0)


class Question(db.Model):
    __tablename__ = "questions"

    id = db.Column(BigIntPK, primary_key=True, autoincrement=True)
    pack_code = db.Column(db.String(64), nullable=False, index=True)
    source_id = db.Column(db.String(64), nullable=False)
    external_uid = db.Column(db.String(128), unique=True, nullable=False, index=True)
    category_id = db.Column(db.Integer, db.ForeignKey("categories.id", ondelete="RESTRICT"), nullable=False, index=True)
    question_text = db.Column(db.Text, nullable=False)
    question_hash = db.Column(db.String(64), nullable=False, index=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    category = db.relationship("Category", backref=db.backref("questions", lazy="dynamic"))
    options = db.relationship(
        "QuestionOption",
        backref="question",
        order_by="QuestionOption.option_index",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    tags = db.relationship("Tag", secondary=question_tags, lazy="selectin")


class QuestionOption(db.Model):
    __tablename__ = "question_options"

    id = db.Column(BigIntPK, primary_key=True, autoincrement=True)
    question_id = db.Column(BigIntPK, db.ForeignKey("questions.id", ondelete="CASCADE"), nullable=False, index=True)
    option_index = db.Column(db.SmallInteger, nullable=False)
    option_text = db.Column(db.Text, nullable=False)

    __table_args__ = (
        db.UniqueConstraint("question_id", "option_index", name="uq_question_option_idx"),
    )
