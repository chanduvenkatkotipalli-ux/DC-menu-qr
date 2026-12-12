import os
import secrets
import ssl
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
INSTANCE_PATH = ROOT / "backend" / "instance"
DEFAULT_UPLOAD_FOLDER = INSTANCE_PATH / "uploads"


def _environment_value(name):
    value = os.environ.get(name, "")
    return value.strip() if value else ""


def _database_uri():
    database_url = _environment_value("DATABASE_URL")
    if not database_url:
        return None
    if database_url.startswith("postgres://"):
        database_url = "postgresql://" + database_url[len("postgres://"):]
    if database_url.startswith("postgresql://"):
        driver = _environment_value("POSTGRES_DRIVER")
        driver_suffix = "pg8000" if driver.lower() == "pg8000" else "psycopg"
        database_url = f"postgresql+{driver_suffix}://" + database_url[len("postgresql://"):]
    return database_url


def _public_menu_url():
    configured_url = _environment_value("PUBLIC_MENU_URL")
    if configured_url:
        return configured_url
    vercel_url = _environment_value("VERCEL_URL")
    if vercel_url:
        return f"https://{vercel_url}"
    return ""


def _postgres_ssl_context():
    context = ssl.create_default_context()
    if (
        not os.environ.get("VERCEL")
        and _environment_value("POSTGRES_SSL_VERIFY").lower() == "false"
    ):
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
    return context


class Config:
    IS_VERCEL = bool(os.environ.get("VERCEL"))
    SERVERLESS_ROOT = Path("/tmp") if IS_VERCEL else INSTANCE_PATH
    SERVERLESS_DATABASE = SERVERLESS_ROOT / "dcfoods.sqlite3"
    SERVERLESS_UPLOAD_FOLDER = SERVERLESS_ROOT / "uploads"
    SECRET_KEY = os.environ.get("SECRET_KEY") or (
        secrets.token_hex(32) if IS_VERCEL else None
    )
    DATABASE_URL = _database_uri()
    SQLALCHEMY_DATABASE_URI = DATABASE_URL or (
        f"sqlite:///{(SERVERLESS_DATABASE if IS_VERCEL else INSTANCE_PATH / 'dcfoods.sqlite3').as_posix()}"
    )
    SQLALCHEMY_ENGINE_OPTIONS = (
        {
            "pool_pre_ping": True,
            "pool_recycle": 300,
            "connect_args": {"ssl_context": _postgres_ssl_context()},
        }
        if SQLALCHEMY_DATABASE_URI.startswith("postgresql+pg8000")
        else (
            {"pool_pre_ping": True, "pool_recycle": 300}
            if SQLALCHEMY_DATABASE_URI.startswith(("postgresql", "mysql"))
            else {}
        )
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    INSTANCE_PATH = str(SERVERLESS_ROOT if IS_VERCEL else INSTANCE_PATH)
    UPLOAD_FOLDER = os.environ.get("UPLOAD_FOLDER") or str(
        SERVERLESS_UPLOAD_FOLDER if IS_VERCEL else DEFAULT_UPLOAD_FOLDER
    )
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024
    WTF_CSRF_TIME_LIMIT = 3600
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = (
        IS_VERCEL
        if not _environment_value("COOKIE_SECURE")
        else _environment_value("COOKIE_SECURE").lower() == "true"
    )
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SECURE = SESSION_COOKIE_SECURE
    PUBLIC_MENU_URL = _public_menu_url()
    RESTAURANT_NAME = _environment_value("RESTAURANT_NAME") or "DC Foods"
