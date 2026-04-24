import os
import secrets
from datetime import timedelta

from dotenv import load_dotenv


load_dotenv()


def _env_bool(key, default=False):
    raw = os.getenv(key)
    if raw is None:
        return default
    return str(raw).strip().lower() in {"1", "true", "yes", "on"}


def _secret_key():
    secret_key = os.getenv("SECRET_KEY", "").strip()
    if not secret_key or secret_key == "replace-with-a-strong-secret":
        return secrets.token_hex(24)
    return secret_key

class Config:
    SECRET_KEY = _secret_key()
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL", "sqlite:///attendance.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    MAIL_SENDER = os.getenv("MAIL_SENDER", os.getenv("MAIL_DEFAULT_SENDER", "admin@school.local"))
    SMTP_HOST = os.getenv("SMTP_HOST", os.getenv("MAIL_SERVER", ""))
    SMTP_PORT = int(os.getenv("SMTP_PORT", os.getenv("MAIL_PORT", "587")))
    SMTP_USERNAME = os.getenv("SMTP_USERNAME", os.getenv("MAIL_USERNAME", ""))
    SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", os.getenv("MAIL_PASSWORD", ""))
    SMTP_USE_TLS = _env_bool("SMTP_USE_TLS", _env_bool("MAIL_USE_TLS", True))
    SMTP_USE_SSL = _env_bool("SMTP_USE_SSL", _env_bool("MAIL_USE_SSL", False))
    SMTP_TIMEOUT = int(os.getenv("SMTP_TIMEOUT", "15"))
    SMTP_FROM = os.getenv("SMTP_FROM", os.getenv("MAIL_DEFAULT_SENDER", ""))
    PERMANENT_SESSION_LIFETIME = timedelta(minutes=5)
    SESSION_REFRESH_EACH_REQUEST = True
