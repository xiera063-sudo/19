from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def normalize_database_url(raw_url: str) -> str:
    """Normalize Neon/Heroku postgres URLs for SQLAlchemy 2.x + psycopg v3."""
    url = raw_url.strip()
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


def _is_production() -> bool:
    return bool(
        os.environ.get("VERCEL") == "1"
        or os.environ.get("FLASK_ENV", "").lower() == "production"
        or os.environ.get("APP_ENV", "").lower() == "production"
    )


def _str_to_bool(value: str | None, default: bool) -> bool:
    if value is None or value == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


class Config:
    IS_PRODUCTION = _is_production()
    SECRET_KEY = os.environ.get("SECRET_KEY", "")

    if not SECRET_KEY:
        if IS_PRODUCTION:
            raise RuntimeError(
                "Missing SECRET_KEY environment variable in production."
            )
        SECRET_KEY = "dev-local-secret-change-in-production"

    _raw_db_url = os.environ.get("DATABASE_URL", "").strip()
    if _raw_db_url:
        SQLALCHEMY_DATABASE_URI = normalize_database_url(_raw_db_url)
    else:
        if IS_PRODUCTION:
            raise RuntimeError(
                "Missing DATABASE_URL environment variable in production. "
                "Local SQLite cannot persist data on Vercel Serverless."
            )
        instance_dir = BASE_DIR / "instance"
        instance_dir.mkdir(parents=True, exist_ok=True)
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{instance_dir / 'clearhome.db'}"

    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = (
        {"pool_pre_ping": True}
        if SQLALCHEMY_DATABASE_URI.startswith("sqlite")
        else {
            "pool_pre_ping": True,
            "pool_recycle": 300,
            "pool_size": 3,
            "max_overflow": 2,
        }
    )

    # Admin auth (env-only, never committed to Git)
    ADMIN_PASSWORD_HASH = os.environ.get("ADMIN_PASSWORD_HASH", "").strip()
    ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "").strip()

    # Security cookies
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _str_to_bool(
        os.environ.get("SESSION_COOKIE_SECURE"), default=IS_PRODUCTION
    )
    WTF_CSRF_TIME_LIMIT = 3600

    # Brand metadata
    BRAND_NAME = os.environ.get("BRAND_NAME", "晴朗家事 ClearHome")
    BRAND_PHONE = os.environ.get("BRAND_PHONE", "02-2700-8899")
    BRAND_LINE_ID = os.environ.get("BRAND_LINE_ID", "@clearhome-tw")
    BRAND_EMAIL = os.environ.get("BRAND_EMAIL", "service@clearhome.example")
    BRAND_HOURS = "週一至週日 08:30 – 20:00"

    # Notification placeholders
    EMAIL_PROVIDER = os.environ.get("EMAIL_PROVIDER", "noop").strip().lower()
    RESEND_API_KEY = os.environ.get("RESEND_API_KEY", "").strip()
    NOTIFY_EMAIL_TO = os.environ.get("NOTIFY_EMAIL_TO", "").strip()
    NOTIFY_EMAIL_FROM = os.environ.get("NOTIFY_EMAIL_FROM", "").strip()
    LINE_CHANNEL_ACCESS_TOKEN = os.environ.get("LINE_CHANNEL_ACCESS_TOKEN", "").strip()
    LINE_ADMIN_USER_ID = os.environ.get("LINE_ADMIN_USER_ID", "").strip()


class TestConfig(Config):
    TESTING = True
    IS_PRODUCTION = False
    SECRET_KEY = "test-secret-key-for-pytest"
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}
    WTF_CSRF_ENABLED = False
    SESSION_COOKIE_SECURE = False
    ADMIN_PASSWORD = "test-admin-password"
    ADMIN_PASSWORD_HASH = ""
