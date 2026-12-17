import os
import socket
from pathlib import Path
from urllib.parse import quote_plus
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


def is_tcp_port_open(host, port, timeout=1.5):
    try:
        with socket.create_connection((str(host), int(port)), timeout=timeout):
            return True
    except OSError:
        return False


def build_mysql_uri():
    explicit_uri = os.getenv("SQLALCHEMY_DATABASE_URI", "").strip()
    if explicit_uri:
        return explicit_uri
    host = os.getenv("MYSQL_HOST", "127.0.0.1").strip()
    port = os.getenv("MYSQL_PORT", "3306").strip()
    user = quote_plus(os.getenv("MYSQL_USER", "root").strip())
    password = quote_plus(os.getenv("MYSQL_PASSWORD", ""))
    database = os.getenv("MYSQL_DATABASE", "dongdieu_quiz").strip()
    return f"mysql+pymysql://{user}:{password}@{host}:{port}/{database}?charset=utf8mb4"


def build_sqlite_uri():
    rel_path = os.getenv("SQLITE_DB_PATH", "instance/dongdieu_dev.sqlite3").strip()
    db_path = Path(rel_path)
    if not db_path.is_absolute():
        db_path = PROJECT_ROOT / db_path
    db_path.parent.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{db_path.as_posix()}"


def resolve_database_config():
    flask_env = os.getenv("FLASK_ENV", "development").strip().lower()
    db_engine = os.getenv("DB_ENGINE", "auto").strip().lower()
    allow_fallback = os.getenv("ALLOW_SQLITE_FALLBACK", "true").strip().lower() in ("1", "true", "yes", "on")
    if flask_env == "production" and db_engine != "sqlite":
        allow_fallback = False

    explicit_uri = os.getenv("SQLALCHEMY_DATABASE_URI", "").strip()
    mysql_host = os.getenv("MYSQL_HOST", "127.0.0.1").strip()
    mysql_port = int(os.getenv("MYSQL_PORT", "3306"))

    if db_engine == "sqlite":
        return build_sqlite_uri(), "sqlite", {"pool_pre_ping": True}, "Cau hinh DB_ENGINE=sqlite"

    if explicit_uri.startswith("sqlite"):
        return explicit_uri, "sqlite", {"pool_pre_ping": True}, "Dung SQLite tu SQLALCHEMY_DATABASE_URI"

    mysql_reachable = is_tcp_port_open(mysql_host, mysql_port, timeout=1.5)
    if mysql_reachable or not allow_fallback:
        engine_opts = {
            "pool_pre_ping": True,
            "pool_recycle": 1800,
            "pool_size": 10,
            "max_overflow": 20,
            "connect_args": {"connect_timeout": 3},
        }
        note = f"MySQL tai {mysql_host}:{mysql_port}"
        return build_mysql_uri(), "mysql", engine_opts, note

    sqlite_uri = build_sqlite_uri()
    note = f"Khong thay MySQL tai {mysql_host}:{mysql_port}, tu dong chuyen sang SQLite phat trien"
    return sqlite_uri, "sqlite", {"pool_pre_ping": True}, note


def build_config_dict():
    load_dotenv(PROJECT_ROOT / ".env", override=True)
    db_uri, db_backend, engine_opts, db_note = resolve_database_config()
    return {
        "SECRET_KEY": os.getenv("SECRET_KEY", "dongdieu-dev-secret-key-change-me"),
        "SQLALCHEMY_DATABASE_URI": db_uri,
        "SQLALCHEMY_TRACK_MODIFICATIONS": False,
        "SQLALCHEMY_ENGINE_OPTIONS": engine_opts,
        "DB_BACKEND": db_backend,
        "DB_STATUS_NOTE": db_note,
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
        "SESSION_COOKIE_SECURE": os.getenv("FLASK_ENV", "development") == "production",
        "PERMANENT_SESSION_LIFETIME": 60 * 60 * 24 * 30,
        "MYSQL_HOST": os.getenv("MYSQL_HOST", "127.0.0.1").strip(),
        "MYSQL_PORT": int(os.getenv("MYSQL_PORT", "3306")),
        "MYSQL_USER": os.getenv("MYSQL_USER", "root").strip(),
        "MYSQL_PASSWORD": os.getenv("MYSQL_PASSWORD", ""),
        "MYSQL_DATABASE": os.getenv("MYSQL_DATABASE", "dongdieu_quiz").strip(),
        "AUTO_SYNC_BANKS": os.getenv("AUTO_SYNC_BANKS", "true").strip().lower() in ("1", "true", "yes", "on"),
        "QUESTION_BANKS_DIR": os.getenv("QUESTION_BANKS_DIR", "data/question_banks").strip(),
        "GOOGLE_CLIENT_ID": os.getenv("GOOGLE_CLIENT_ID", "").strip(),
        "GOOGLE_CLIENT_SECRET": os.getenv("GOOGLE_CLIENT_SECRET", "").strip(),
        "GOOGLE_REDIRECT_URI": os.getenv("GOOGLE_REDIRECT_URI", "").strip(),
        "GROQ_API_KEYS": os.getenv("GROQ_API_KEYS", "").strip(),
        "GROQ_DEFAULT_MODEL": os.getenv("GROQ_DEFAULT_MODEL", "llama-3.3-70b-versatile").strip(),
        "GROQ_FALLBACK_MODEL": os.getenv("GROQ_FALLBACK_MODEL", "llama-3.1-8b-instant").strip(),
        "GROQ_TIMEOUT_SECONDS": int(os.getenv("GROQ_TIMEOUT_SECONDS", "25")),
        "ADMIN_USERNAME": os.getenv("ADMIN_USERNAME", "admin").strip(),
        "ADMIN_EMAIL": os.getenv("ADMIN_EMAIL", "admin@dongdieu.local").strip(),
        "ADMIN_PASSWORD": os.getenv("ADMIN_PASSWORD", "Admin@123456"),
        "ADMIN_DISPLAY_NAME": os.getenv("ADMIN_DISPLAY_NAME", "Quản Trị Viên").strip(),
    }


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dongdieu-dev-secret-key-change-me")
    SQLALCHEMY_DATABASE_URI = build_mysql_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
