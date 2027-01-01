"""Configuration loader for YojanaMitra AI."""
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "yojanamitra-hackathon-dev-secret-change-in-prod")
    DEBUG = os.getenv("FLASK_DEBUG", "1") == "1"

    # Primary DB is MySQL 8.0; opt-in sqlite is available for offline tests/demos.
    DB_BACKEND = os.getenv("DB_BACKEND", "mysql").strip().lower()

    MYSQL_HOST = os.getenv("MYSQL_HOST", "127.0.0.1")
    MYSQL_PORT = int(os.getenv("MYSQL_PORT", "3306"))
    MYSQL_USER = os.getenv("MYSQL_USER", "root")
    MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "")
    MYSQL_DATABASE = os.getenv("MYSQL_DATABASE", "yojanamitra_db")

    SQLITE_PATH = os.getenv(
        "SQLITE_PATH", str(BASE_DIR / "data" / "yojanamitra_dev.db")
    )

    ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
    ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "YojanaAdmin@2027")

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
