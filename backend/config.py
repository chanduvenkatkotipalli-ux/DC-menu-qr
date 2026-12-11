import os
import secrets
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
INSTANCE_PATH = ROOT / "backend" / "instance"
DEFAULT_UPLOAD_FOLDER = INSTANCE_PATH / "uploads"


class Config:
    IS_VERCEL = bool(os.environ.get("VERCEL"))
    SERVERLESS_ROOT = Path("/tmp") if IS_VERCEL else INSTANCE_PATH
    SERVERLESS_DATABASE = SERVERLESS_ROOT / "dcfoods.sqlite3"
    SERVERLESS_UPLOAD_FOLDER = SERVERLESS_ROOT / "uploads"
    SECRET_KEY = os.environ.get("SECRET_KEY") or (
        secrets.token_hex(32) if IS_VERCEL else None
    )
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL") or (
        f"sqlite:///{(SERVERLESS_DATABASE if IS_VERCEL else INSTANCE_PATH / 'dcfoods.sqlite3').as_posix()}"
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
    SESSION_COOKIE_SECURE = os.environ.get("COOKIE_SECURE", "false").lower() == "true"
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SECURE = SESSION_COOKIE_SECURE
    PUBLIC_MENU_URL = os.environ.get("PUBLIC_MENU_URL", "").strip()
    RESTAURANT_NAME = os.environ.get("RESTAURANT_NAME", "DC Foods")
