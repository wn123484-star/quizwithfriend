import json
from pathlib import Path
import pymysql
from sqlalchemy import inspect, text
from app.extensions import db
from app.models.system import AIApiKey, AIConfig, SystemSetting
from app.models.user import User
from app.services.bank_importer import sync_question_banks_dir
from app.utils.crypto import encrypt_secret, mask_api_key


def ensure_mysql_database_exists(app):
    uri = app.config.get("SQLALCHEMY_DATABASE_URI", "")
    if not uri.startswith("mysql"):
        return
    host = app.config.get("MYSQL_HOST", "127.0.0.1")
    port = int(app.config.get("MYSQL_PORT", 3306))
    user = app.config.get("MYSQL_USER", "root")
    password = app.config.get("MYSQL_PASSWORD", "")
    database = app.config.get("MYSQL_DATABASE", "dongdieu_quiz")
    safe_db_name = "".join(ch for ch in database if ch.isalnum() or ch == "_")
    conn = pymysql.connect(
        host=host,
        port=port,
        user=user,
        password=password,
        charset="utf8mb4",
        autocommit=True,
        connect_timeout=3,
    )
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                f"CREATE DATABASE IF NOT EXISTS `{safe_db_name}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
    finally:
        conn.close()


def ensure_schema_columns():
    inspector = inspect(db.engine)
    migrations = [
        ("quiz_attempts", "hidden_by_owner", "BOOLEAN NOT NULL DEFAULT 0"),
        ("retake_schedules", "hidden_by_a", "BOOLEAN NOT NULL DEFAULT 0"),
        ("retake_schedules", "hidden_by_b", "BOOLEAN NOT NULL DEFAULT 0"),
    ]
    for table_name, col_name, col_def in migrations:
        if not inspector.has_table(table_name):
            continue
        existing = {c["name"] for c in inspector.get_columns(table_name)}
        if col_name not in existing:
            try:
                db.session.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_def}"))
                db.session.commit()
            except Exception:
                db.session.rollback()


def seed_default_admin(app):
    existing_admin = User.query.filter_by(role="admin").first()
    if existing_admin:
        return existing_admin
    username = app.config.get("ADMIN_USERNAME", "admin")
    email = app.config.get("ADMIN_EMAIL", "admin@dongdieu.local")
    password = app.config.get("ADMIN_PASSWORD", "Admin@123456")
    display_name = app.config.get("ADMIN_DISPLAY_NAME", "Quản Trị Viên")
    admin = User(
        username=username,
        email=email,
        display_name=display_name,
        avatar_seed="fox",
        role="admin",
        theme_id="sage",
        is_active=True,
    )
    admin.set_password(password)
    db.session.add(admin)
    db.session.commit()
    return admin


def seed_ai_config_and_keys(app):
    cfg = AIConfig.query.first()
    if cfg is None:
        default_models = [
            "llama-3.3-70b-versatile",
            "llama-3.1-8b-instant",
        ]
        cfg = AIConfig(
            is_enabled=True,
            require_mutual_reveal=True,
            allow_guests=False,
            primary_model=app.config.get("GROQ_DEFAULT_MODEL", "llama-3.3-70b-versatile"),
            fallback_model=app.config.get("GROQ_FALLBACK_MODEL", "llama-3.1-8b-instant"),
            available_models_json=json.dumps(default_models, ensure_ascii=False),
            tone_preset="warm_youth",
            daily_limit_per_user=5,
            rotation_strategy="round_robin",
        )
        db.session.add(cfg)
        db.session.commit()

    raw_keys = app.config.get("GROQ_API_KEYS", "")
    if raw_keys and AIApiKey.query.count() == 0:
        secret_key = app.config["SECRET_KEY"]
        parts = [k.strip() for k in raw_keys.replace(";", ",").split(",") if k.strip()]
        for idx, raw_k in enumerate(parts, start=1):
            db.session.add(
                AIApiKey(
                    label=f"Groq Key #{idx} (.env)",
                    encrypted_key=encrypt_secret(raw_k, secret_key),
                    masked_key=mask_api_key(raw_k),
                    provider="groq",
                    is_active=True,
                    priority=idx * 10,
                )
            )
        db.session.commit()


def seed_system_settings():
    defaults = {
        "community_min_sample_size": "5",
        "site_title": "Tần Số",
        "site_subtitle": "Chạm chung góc nhìn",
        "maintenance_mode": "false",
    }
    changed = False
    for key, val in defaults.items():
        if SystemSetting.query.filter_by(setting_key=key).first() is None:
            db.session.add(SystemSetting(setting_key=key, setting_value=val))
            changed = True
    if changed:
        db.session.commit()


def bootstrap_all(app, force_sync_banks=False):
    ensure_mysql_database_exists(app)
    with app.app_context():
        db.create_all()
        ensure_schema_columns()
        seed_default_admin(app)
        seed_ai_config_and_keys(app)
        seed_system_settings()
        banks_dir = Path(app.root_path).parent / app.config.get("QUESTION_BANKS_DIR", "data/question_banks")
        sync_results = sync_question_banks_dir(banks_dir, force=force_sync_banks)
        return sync_results
