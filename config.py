import os
from dotenv import load_dotenv
from datetime import timedelta

load_dotenv()

basedir = os.path.abspath(os.path.dirname(__file__))
_database_url = os.environ.get("DATABASE_URL") or f"sqlite:///{os.path.join(basedir, 'instance', 'revived.db')}"
_render_public_url = (os.environ.get("RENDER_EXTERNAL_URL") or "").rstrip("/")
if _database_url.startswith("postgres://"):
    _database_url = _database_url.replace("postgres://", "postgresql://", 1)

# When this database is shared with other projects (e.g. Render's free tier
# only provides one free Postgres instance per account), set DB_SCHEMA to
# keep this app's tables in their own namespace instead of colliding with
# generically-named tables (users, leads, messages, etc.) from other apps
# in the same database.
DB_SCHEMA = (os.environ.get("DB_SCHEMA") or "").strip()
_engine_options = {"pool_pre_ping": True}
if DB_SCHEMA and _database_url.startswith("postgresql"):
    _engine_options["connect_args"] = {"options": f"-csearch_path={DB_SCHEMA}"}


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-change-me")
    SQLALCHEMY_DATABASE_URI = _database_url
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = _engine_options

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("FLASK_ENV") == "production"
    PERMANENT_SESSION_LIFETIME = timedelta(minutes=15)
    SESSION_REFRESH_EACH_REQUEST = True

    # Public chatbot pages are designed to be embedded in WordPress.
    # The safe, deployment-friendly default allows HTTPS parent pages while
    # the admin area remains protected with frame-ancestors 'none'.
    # To restrict embedding to one website, set CHAT_FRAME_ANCESTORS to:
    # 'self' https://example.com https://www.example.com
    CHAT_FRAME_ANCESTORS = os.environ.get(
        "CHAT_FRAME_ANCESTORS", "'self' https:"
    ).strip()
    FORCE_HTTPS = os.environ.get("FORCE_HTTPS", "0") == "1"

    UPLOAD_FOLDER = os.environ.get("UPLOAD_FOLDER") or os.path.join(basedir, "instance", "uploads")
    MAX_CONTENT_LENGTH = int(os.environ.get("MAX_CONTENT_LENGTH", 15 * 1024 * 1024))
    ALLOWED_EXTENSIONS = {
        "pdf", "jpg", "jpeg", "png", "webp", "doc", "docx", "xls", "xlsx", "txt"
    }
    MAX_FILES_PER_SUBMISSION = 5
    MAX_FILE_SIZE = int(os.environ.get("MAX_UPLOAD_SIZE", 10 * 1024 * 1024))

    RATELIMIT_STORAGE_URI = os.environ.get("RATELIMIT_STORAGE_URI", "memory://")
    RATELIMIT_DEFAULT = "200 per hour"

    BRAND = {
        "background": "#111111",
        "accent": "#C7A96B",
        "text": "#FFFFFF",
        "light_bg": "#F7F5F0",
        "muted_text": "#667085",
        "border": "#D8D2C7",
        "success": "#24705A",
        "error": "#B42318",
    }

    BUSINESS_NAME = "Revived Windows and Doors LLC"
    BUSINESS_PHONE = os.environ.get("BUSINESS_PHONE", "(943) 678-1657")
    BUSINESS_EMAIL = os.environ.get("BUSINESS_EMAIL", "revivedwd@gmail.com")
    BUSINESS_LOCATION = os.environ.get("BUSINESS_LOCATION", "Adairsville, Georgia")
    BUSINESS_HOURS = "Monday to Saturday, 7:00 AM to 5:30 PM Eastern Time"

    OWNER_EMAIL = os.environ.get("OWNER_EMAIL", BUSINESS_EMAIL)
    MAIL_SERVER = os.environ.get("MAIL_SERVER", "")
    MAIL_PORT = int(os.environ.get("MAIL_PORT", 587))
    MAIL_USE_TLS = os.environ.get("MAIL_USE_TLS", "1") == "1"
    MAIL_USE_SSL = os.environ.get("MAIL_USE_SSL", "0") == "1"
    MAIL_TIMEOUT_SECONDS = int(os.environ.get("MAIL_TIMEOUT_SECONDS", 20))
    MAIL_USERNAME = os.environ.get("MAIL_USERNAME", "")
    MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD", "")
    MAIL_DEFAULT_SENDER = os.environ.get("MAIL_DEFAULT_SENDER", MAIL_USERNAME or BUSINESS_EMAIL)
    PUBLIC_BASE_URL = (
        (os.environ.get("PUBLIC_BASE_URL") or "").rstrip("/")
        or _render_public_url
        or "http://127.0.0.1:5000"
    )

    DUPLICATE_LOOKBACK_DAYS = int(os.environ.get("DUPLICATE_LOOKBACK_DAYS", 30))

    CONTACT_OTP_TTL_SECONDS = int(os.environ.get("CONTACT_OTP_TTL_SECONDS", 600))
    CONTACT_OTP_MAX_ATTEMPTS = int(os.environ.get("CONTACT_OTP_MAX_ATTEMPTS", 5))
    SHOW_DEV_OTP = os.environ.get("SHOW_DEV_OTP", "0") == "1"
    SMS_WEBHOOK_URL = os.environ.get("SMS_WEBHOOK_URL", "")
    SMS_WEBHOOK_TOKEN = os.environ.get("SMS_WEBHOOK_TOKEN", "")

    REMOTE_ZIP_VALIDATION = os.environ.get("REMOTE_ZIP_VALIDATION", "0") == "1"
    ZIP_VALIDATION_TIMEOUT = float(os.environ.get("ZIP_VALIDATION_TIMEOUT", 4.0))

    CLAMSCAN_PATH = os.environ.get("CLAMSCAN_PATH", "")
    CLAMSCAN_TIMEOUT_SECONDS = int(os.environ.get("CLAMSCAN_TIMEOUT_SECONDS", 45))


class DevelopmentConfig(Config):
    DEBUG = True
    SESSION_COOKIE_SECURE = False
    # Local VS Code/Live Server pages may use any origin while developing.
    # ProductionConfig still requires an explicit approved-domain list.
    CHAT_FRAME_ANCESTORS = "*"


class ProductionConfig(Config):
    DEBUG = False
    SESSION_COOKIE_SECURE = True
    SHOW_DEV_OTP = False
    FORCE_HTTPS = True


def validate_runtime_config(app):
    """Fail fast when production would start with unsafe configuration."""
    if not app.config.get("DEBUG"):
        secret = app.config.get("SECRET_KEY") or ""
        if secret == "dev-secret-change-me" or len(secret) < 32:
            raise RuntimeError("Production SECRET_KEY must be a random value of at least 32 characters.")
        ancestors = str(app.config.get("CHAT_FRAME_ANCESTORS") or "")
        if "*" in ancestors:
            raise RuntimeError("CHAT_FRAME_ANCESTORS must list approved Revived domains and cannot contain '*'.")
        if app.config.get("SHOW_DEV_OTP"):
            raise RuntimeError("SHOW_DEV_OTP cannot be enabled in production.")


config_by_name = {"development": DevelopmentConfig, "production": ProductionConfig}
