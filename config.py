"""Configuration loader for YojanaMitra AI.

All secrets and database credentials are read exclusively from environment
variables (loaded from a local .env file in development; never committed to git).
Never writes to local files on Vercel.
"""
import os
from pathlib import Path
from urllib.parse import urlparse, parse_qs, unquote
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
_ENV_FILE = BASE_DIR / ".env"
if _ENV_FILE.exists():
    load_dotenv(_ENV_FILE)

IS_VERCEL = bool(os.getenv("VERCEL"))
IS_PROD = os.getenv("FLASK_ENV", "").strip().lower() == "production" or IS_VERCEL


def _parse_mysql_url():
    """Support optional MYSQL_URL / DATABASE_URL connection strings from cloud hosts."""
    raw = os.getenv("MYSQL_URL") or os.getenv("DATABASE_URL") or ""
    raw = raw.strip()
    if not raw or not raw.startswith(("mysql://", "mysql+pymysql://")):
        return {}
    parsed = urlparse(raw)
    qs = parse_qs(parsed.query)
    ssl_flag = any(
        k.lower() in ("ssl", "ssl-mode", "sslmode")
        and any(v.lower() in ("1", "true", "yes", "required", "verify_ca", "verify_identity") for v in vals)
        for k, vals in qs.items()
    )
    return {
        "host": parsed.hostname,
        "port": parsed.port,
        "user": unquote(parsed.username) if parsed.username else None,
        "password": unquote(parsed.password) if parsed.password else None,
        "database": parsed.path.lstrip("/") if parsed.path else None,
        "ssl": ssl_flag,
    }


_URL_CFG = _parse_mysql_url()


def _parse_port(val: str | None) -> int:
    try:
        return int(val) if val else 3306
    except (TypeError, ValueError):
        return 3306


class Config:
    # Read strictly from environment — never hardcode a secret key.
    # Checked lazily by request handlers / /api/health so Vercel doesn't emit
    # an opaque plain-text import crash if an env var isn't configured yet.
    SECRET_KEY = os.getenv("SECRET_KEY") or None
    SECRET_KEY_CONFIGURED = bool(SECRET_KEY)

    IS_VERCEL = IS_VERCEL
    IS_PROD = IS_PROD
    DEBUG = (not IS_PROD) and (os.getenv("FLASK_DEBUG", "0") == "1")

    # Secure cookies automatically in production / Vercel HTTPS environments
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = IS_PROD

    # Primary DB is MySQL 8.0 (zero localhost defaults).
    # Opt-in sqlite is strictly for local offline development/testing (blocked on Vercel).
    DB_BACKEND = os.getenv("DB_BACKEND", "mysql").strip().lower()

    MYSQL_HOST = os.getenv("MYSQL_HOST") or _URL_CFG.get("host") or None
    MYSQL_PORT = _parse_port(os.getenv("MYSQL_PORT") or (str(_URL_CFG["port"]) if _URL_CFG.get("port") else None))
    MYSQL_USER = os.getenv("MYSQL_USER") or _URL_CFG.get("user") or None
    MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD") or _URL_CFG.get("password") or None
    MYSQL_DATABASE = os.getenv("MYSQL_DATABASE") or _URL_CFG.get("database") or None

    MYSQL_SSL = (
        os.getenv("MYSQL_SSL", "").strip().lower() in ("1", "true", "yes", "required")
        or bool(_URL_CFG.get("ssl"))
    )
    # Accepts either a filesystem path to a CA file OR raw PEM certificate text (no temp files needed!)
    MYSQL_SSL_CA = os.getenv("MYSQL_SSL_CA") or None

    # Local SQLite path (ONLY used when DB_BACKEND=sqlite AND not running on Vercel)
    SQLITE_PATH = os.getenv("SQLITE_PATH") or str(BASE_DIR / "data" / "yojanamitra_dev.db")

    ADMIN_USERNAME = os.getenv("ADMIN_USERNAME") or None
    ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD") or None

    SUPPORTED_LANGUAGES = ("en", "hi", "mr")
    DEFAULT_LANGUAGE = "en"

    # Strict privacy guard: fields explicitly forbidden across all endpoints
    FORBIDDEN_SENSITIVE_KEYS = frozenset({
        "aadhaar",
        "aadhar",
        "aadhaar_number",
        "aadhar_number",
        "aadhaar_no",
        "aadhar_no",
        "uid",
        "uid_number",
        "bank_account",
        "bank_account_number",
        "account_number",
        "account_no",
        "acct_no",
        "ifsc",
        "ifsc_code",
        "pan",
        "pan_number",
        "upi_pin",
        "cvv",
        "card_number",
    })
