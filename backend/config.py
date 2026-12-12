import os
import ssl
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
INSTANCE_PATH = ROOT / "backend" / "instance"


def _environment_value(name):
    value = os.environ.get(name, "")
    return value.strip() if value else ""


def _database_uri():
    if _environment_value("VERCEL"):
        return None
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
    PUBLIC_MENU_URL = _public_menu_url()
    RESTAURANT_NAME = _environment_value("RESTAURANT_NAME") or "DC Foods"
