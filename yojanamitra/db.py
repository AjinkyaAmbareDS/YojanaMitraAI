"""Database layer for YojanaMitra AI.

Primary backend: Hosted MySQL 8.0 via PyMySQL (utf8mb4) with TLS/SSL support.
All credentials are read strictly from environment variables (no localhost defaults).
Opt-in SQLite3 backend is available ONLY for local offline dev/tests and is
explicitly blocked on Vercel so the app never writes to local files in production.
"""
import json
import os
import sqlite3
import ssl
from pathlib import Path
from contextlib import contextmanager
from werkzeug.security import generate_password_hash

from config import Config

try:
    import pymysql
    import pymysql.cursors
    HAS_PYMYSQL = True
except ImportError:
    pymysql = None
    HAS_PYMYSQL = False

try:
    import certifi
    HAS_CERTIFI = True
except ImportError:
    certifi = None
    HAS_CERTIFI = False


class DatabaseConfigError(RuntimeError):
    """Raised when required database configuration is missing or invalid."""

    def __init__(self, message: str, error_code: str = "db_config_error"):
        super().__init__(message)
        self.error_code = error_code


class DatabaseUnavailableError(RuntimeError):
    """Raised when the database cannot be reached or rejects a query."""

    def __init__(self, message: str, error_code: str = "db_unavailable"):
        super().__init__(message)
        self.error_code = error_code


def get_backend() -> str:
    return (os.getenv("DB_BACKEND") or Config.DB_BACKEND or "mysql").strip().lower()


def _missing_mysql_vars() -> list[str]:
    required = {
        "MYSQL_HOST": Config.MYSQL_HOST,
        "MYSQL_USER": Config.MYSQL_USER,
        "MYSQL_PASSWORD": Config.MYSQL_PASSWORD,
        "MYSQL_DATABASE": Config.MYSQL_DATABASE,
    }
    return [name for name, val in required.items() if not val]


def _build_ssl_context():
    """Build an SSL context in memory (works for file path or PEM text env var)."""
    ca = Config.MYSQL_SSL_CA
    if ca:
        ca_stripped = ca.strip()
        # Allow pasting PEM certificate contents directly into a Vercel env var (no file write!)
        if "BEGIN CERTIFICATE" in ca_stripped:
            pem = ca_stripped.replace("\\n", "\n")
            return ssl.create_default_context(cadata=pem)
        ca_path = Path(ca_stripped)
        if ca_path.is_file():
            return ssl.create_default_context(cafile=str(ca_path))
        raise DatabaseConfigError(
            "MYSQL_SSL_CA is set, but is neither a valid file path nor a PEM certificate.",
            error_code="invalid_ssl_ca",
        )
    if Config.MYSQL_SSL:
        if HAS_CERTIFI:
            return ssl.create_default_context(cafile=certifi.where())
        return ssl.create_default_context()
    return None


def _classify_mysql_error(exc: Exception) -> tuple[str, str]:
    """Map PyMySQL exceptions to safe, secret-free diagnostic codes and messages."""
    if isinstance(exc, DatabaseConfigError):
        return exc.error_code, str(exc)

    code = exc.args[0] if getattr(exc, "args", None) else None
    msg_lower = str(exc).lower()

    if code == 1045 or "access denied" in msg_lower:
        return "auth_failed", "Database authentication failed. Verify MYSQL_USER and MYSQL_PASSWORD."
    if code == 1049 or "unknown database" in msg_lower:
        return "database_not_found", "Configured MySQL database was not found. Check MYSQL_DATABASE."
    if code == 1146 or "doesn't exist" in msg_lower:
        return "schema_missing", "Required database tables are missing. Import database/schema.sql and database/seed.sql."
    if code in (2003, 2005, 2006, 2013) or "can't connect" in msg_lower or "timed out" in msg_lower:
        return "connection_failed", "Could not connect to the hosted MySQL server. Check MYSQL_HOST, MYSQL_PORT, firewall, and SSL settings."
    if "ssl" in msg_lower or "certificate" in msg_lower or "tls" in msg_lower:
        return "ssl_error", "TLS/SSL handshake with MySQL failed. Check MYSQL_SSL and MYSQL_SSL_CA."
    return "db_error", "A database error occurred while processing the request."


def _adapt_sql(sql: str, backend: str) -> str:
    """Convert MySQL %s placeholders to SQLite ? placeholders when in sqlite mode."""
    if backend == "sqlite":
        return sql.replace("%s", "?")
    return sql


def _init_sqlite_if_needed():
    if Config.IS_VERCEL:
        raise DatabaseConfigError(
            "SQLite local file storage is disabled on Vercel. Configure a hosted MySQL database via environment variables.",
            error_code="sqlite_disabled_on_vercel",
        )
    db_path = Path(Config.SQLITE_PATH)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    need_seed = not db_path.exists()

    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")

    if need_seed:
        _bootstrap_sqlite_schema_and_seed(conn)
    conn.close()


def _bootstrap_sqlite_schema_and_seed(conn: sqlite3.Connection):
    """Create SQLite schema mirroring database/schema.sql and seed canonical data."""
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS schemes (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          slug TEXT NOT NULL UNIQUE,
          level TEXT NOT NULL,
          state_scope TEXT NOT NULL DEFAULT 'All India',
          category_tag TEXT NOT NULL,
          ministry_en TEXT NOT NULL,
          ministry_hi TEXT NOT NULL,
          ministry_mr TEXT NOT NULL,
          title_en TEXT NOT NULL,
          title_hi TEXT NOT NULL,
          title_mr TEXT NOT NULL,
          summary_en TEXT NOT NULL,
          summary_hi TEXT NOT NULL,
          summary_mr TEXT NOT NULL,
          benefit_en TEXT NOT NULL,
          benefit_hi TEXT NOT NULL,
          benefit_mr TEXT NOT NULL,
          apply_mode TEXT NOT NULL DEFAULT 'Online Portal / CSC',
          apply_url TEXT NOT NULL,
          source_url TEXT NOT NULL,
          last_checked_date TEXT NOT NULL,
          verification_status TEXT NOT NULL DEFAULT 'verified',
          verification_note_en TEXT,
          verification_note_hi TEXT,
          verification_note_mr TEXT,
          is_active INTEGER NOT NULL DEFAULT 1,
          created_at TEXT DEFAULT CURRENT_TIMESTAMP,
          updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS eligibility_rules (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          scheme_id INTEGER NOT NULL,
          rule_code TEXT NOT NULL,
          field_name TEXT NOT NULL,
          operator TEXT NOT NULL,
          rule_value_json TEXT NOT NULL,
          is_mandatory INTEGER NOT NULL DEFAULT 1,
          weight INTEGER NOT NULL DEFAULT 10,
          display_order INTEGER NOT NULL DEFAULT 1,
          explanation_en TEXT NOT NULL,
          explanation_hi TEXT NOT NULL,
          explanation_mr TEXT NOT NULL,
          missing_hint_en TEXT NOT NULL,
          missing_hint_hi TEXT NOT NULL,
          missing_hint_mr TEXT NOT NULL,
          created_at TEXT DEFAULT CURRENT_TIMESTAMP,
          FOREIGN KEY (scheme_id) REFERENCES schemes(id) ON DELETE CASCADE,
          UNIQUE (scheme_id, rule_code)
        );

        CREATE TABLE IF NOT EXISTS documents (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          doc_code TEXT NOT NULL UNIQUE,
          name_en TEXT NOT NULL,
          name_hi TEXT NOT NULL,
          name_mr TEXT NOT NULL,
          description_en TEXT NOT NULL,
          description_hi TEXT NOT NULL,
          description_mr TEXT NOT NULL,
          issuing_authority_en TEXT NOT NULL,
          issuing_authority_hi TEXT NOT NULL,
          issuing_authority_mr TEXT NOT NULL,
          estimated_days INTEGER NOT NULL DEFAULT 7,
          prep_tier INTEGER NOT NULL DEFAULT 1,
          depends_on_doc_id INTEGER,
          portal_url TEXT,
          is_sensitive_id_note TEXT,
          created_at TEXT DEFAULT CURRENT_TIMESTAMP,
          FOREIGN KEY (depends_on_doc_id) REFERENCES documents(id) ON DELETE SET NULL
        );

        CREATE TABLE IF NOT EXISTS scheme_documents (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          scheme_id INTEGER NOT NULL,
          document_id INTEGER NOT NULL,
          is_required INTEGER NOT NULL DEFAULT 1,
          sort_order INTEGER NOT NULL DEFAULT 1,
          note_en TEXT,
          note_hi TEXT,
          note_mr TEXT,
          FOREIGN KEY (scheme_id) REFERENCES schemes(id) ON DELETE CASCADE,
          FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE,
          UNIQUE (scheme_id, document_id)
        );

        CREATE TABLE IF NOT EXISTS citizen_profiles (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          profile_token TEXT NOT NULL UNIQUE,
          display_name TEXT NOT NULL DEFAULT 'Citizen Profile',
          age INTEGER,
          gender TEXT,
          state TEXT,
          category TEXT,
          annual_income INTEGER,
          occupation TEXT,
          education TEXT,
          disability_status TEXT,
          owns_cultivable_land TEXT,
          has_pucca_house TEXT,
          is_income_tax_payer TEXT,
          is_govt_employee TEXT,
          is_artisan_trade TEXT,
          cap_admission TEXT,
          class12_above_80_pct TEXT,
          preferred_lang TEXT NOT NULL DEFAULT 'en',
          created_at TEXT DEFAULT CURRENT_TIMESTAMP,
          updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS profile_document_status (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          profile_id INTEGER NOT NULL,
          document_id INTEGER NOT NULL,
          status TEXT NOT NULL DEFAULT 'not_started',
          updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
          FOREIGN KEY (profile_id) REFERENCES citizen_profiles(id) ON DELETE CASCADE,
          FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE,
          UNIQUE (profile_id, document_id)
        );

        CREATE TABLE IF NOT EXISTS applications (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          profile_id INTEGER NOT NULL,
          scheme_id INTEGER NOT NULL,
          status TEXT NOT NULL DEFAULT 'Preparing',
          reference_note TEXT,
          submission_date TEXT,
          updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
          created_at TEXT DEFAULT CURRENT_TIMESTAMP,
          FOREIGN KEY (profile_id) REFERENCES citizen_profiles(id) ON DELETE CASCADE,
          FOREIGN KEY (scheme_id) REFERENCES schemes(id) ON DELETE CASCADE,
          UNIQUE (profile_id, scheme_id)
        );

        CREATE TABLE IF NOT EXISTS application_history (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          application_id INTEGER NOT NULL,
          old_status TEXT,
          new_status TEXT NOT NULL,
          note TEXT,
          changed_at TEXT DEFAULT CURRENT_TIMESTAMP,
          FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS admin_users (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          username TEXT NOT NULL UNIQUE,
          password_hash TEXT NOT NULL,
          role TEXT NOT NULL DEFAULT 'admin',
          created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        """
    )

    from database.seed_data import DOCUMENTS, SCHEMES

    doc_map = {}
    for doc in DOCUMENTS:
        dep_id = doc_map[doc["depends_on"]] if doc["depends_on"] else None
        cur = conn.execute(
            """
            INSERT INTO documents (
              doc_code, name_en, name_hi, name_mr, description_en, description_hi, description_mr,
              issuing_authority_en, issuing_authority_hi, issuing_authority_mr,
              estimated_days, prep_tier, depends_on_doc_id, portal_url, is_sensitive_id_note
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                doc["doc_code"], doc["name_en"], doc["name_hi"], doc["name_mr"],
                doc["description_en"], doc["description_hi"], doc["description_mr"],
                doc["issuing_authority_en"], doc["issuing_authority_hi"], doc["issuing_authority_mr"],
                doc["estimated_days"], doc["prep_tier"], dep_id,
                doc["portal_url"], doc["is_sensitive_id_note"],
            ),
        )
        doc_map[doc["doc_code"]] = cur.lastrowid

    for s in SCHEMES:
        cur = conn.execute(
            """
            INSERT INTO schemes (
              slug, level, state_scope, category_tag,
              ministry_en, ministry_hi, ministry_mr,
              title_en, title_hi, title_mr,
              summary_en, summary_hi, summary_mr,
              benefit_en, benefit_hi, benefit_mr,
              apply_mode, apply_url, source_url, last_checked_date,
              verification_status, verification_note_en, verification_note_hi, verification_note_mr, is_active
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
            """,
            (
                s["slug"], s["level"], s["state_scope"], s["category_tag"],
                s["ministry_en"], s["ministry_hi"], s["ministry_mr"],
                s["title_en"], s["title_hi"], s["title_mr"],
                s["summary_en"], s["summary_hi"], s["summary_mr"],
                s["benefit_en"], s["benefit_hi"], s["benefit_mr"],
                s["apply_mode"], s["apply_url"], s["source_url"], s["last_checked_date"],
                s["verification_status"], s["verification_note_en"],
                s["verification_note_hi"], s["verification_note_mr"],
            ),
        )
        scheme_id = cur.lastrowid
        for r_order, r in enumerate(s["rules"], start=1):
            conn.execute(
                """
                INSERT INTO eligibility_rules (
                  scheme_id, rule_code, field_name, operator, rule_value_json,
                  is_mandatory, weight, display_order,
                  explanation_en, explanation_hi, explanation_mr,
                  missing_hint_en, missing_hint_hi, missing_hint_mr
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    scheme_id, r["rule_code"], r["field_name"], r["operator"],
                    json.dumps(r["value"], ensure_ascii=False),
                    r["is_mandatory"], r["weight"], r_order,
                    r["explanation_en"], r["explanation_hi"], r["explanation_mr"],
                    r["missing_hint_en"], r["missing_hint_hi"], r["missing_hint_mr"],
                ),
            )
        for d_order, (doc_code, is_req, note_en) in enumerate(s["documents"], start=1):
            conn.execute(
                """
                INSERT INTO scheme_documents (scheme_id, document_id, is_required, sort_order, note_en, note_hi, note_mr)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (scheme_id, doc_map[doc_code], is_req, d_order, note_en, note_en, note_en),
            )

    if Config.ADMIN_USERNAME and Config.ADMIN_PASSWORD:
        admin_hash = generate_password_hash(Config.ADMIN_PASSWORD)
        conn.execute(
            "INSERT OR IGNORE INTO admin_users (username, password_hash, role) VALUES (?, ?, 'admin')",
            (Config.ADMIN_USERNAME, admin_hash),
        )
    conn.commit()


def reset_sqlite_db():
    """Rebuild SQLite database cleanly from seed_data.py (for local tests only)."""
    if Config.IS_VERCEL:
        raise DatabaseConfigError(
            "reset_sqlite_db is disabled on Vercel.",
            error_code="sqlite_disabled_on_vercel",
        )
    db_path = Path(Config.SQLITE_PATH)
    if db_path.exists():
        db_path.unlink()
    _init_sqlite_if_needed()


@contextmanager
def get_conn():
    backend = get_backend()
    if backend == "sqlite":
        if Config.IS_VERCEL:
            raise DatabaseConfigError(
                "SQLite local file storage is disabled on Vercel. Set DB_BACKEND=mysql and configure hosted MySQL env vars.",
                error_code="sqlite_disabled_on_vercel",
            )
        _init_sqlite_if_needed()
        conn = sqlite3.connect(str(Config.SQLITE_PATH))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn, "sqlite"
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
    elif backend == "mysql":
        missing = _missing_mysql_vars()
        if missing:
            raise DatabaseConfigError(
                f"Database environment variable(s) missing: {', '.join(missing)}.",
                error_code="missing_env",
            )
        if not HAS_PYMYSQL:
            raise DatabaseConfigError(
                "PyMySQL driver is not installed. Ensure requirements.txt is installed.",
                error_code="driver_missing",
            )
        ssl_ctx = _build_ssl_context()
        connect_kwargs = {
            "host": Config.MYSQL_HOST,
            "port": Config.MYSQL_PORT,
            "user": Config.MYSQL_USER,
            "password": Config.MYSQL_PASSWORD,
            "database": Config.MYSQL_DATABASE,
            "charset": "utf8mb4",
            "cursorclass": pymysql.cursors.DictCursor,
            "autocommit": False,
            "connect_timeout": 8,
            "read_timeout": 10,
            "write_timeout": 10,
        }
        if ssl_ctx is not None:
            connect_kwargs["ssl"] = ssl_ctx

        try:
            conn = pymysql.connect(**connect_kwargs)
        except Exception as exc:
            err_code, err_msg = _classify_mysql_error(exc)
            raise DatabaseUnavailableError(err_msg, error_code=err_code) from exc

        try:
            yield conn, "mysql"
            conn.commit()
        except (DatabaseConfigError, DatabaseUnavailableError):
            conn.rollback()
            raise
        except Exception as exc:
            conn.rollback()
            err_code, err_msg = _classify_mysql_error(exc)
            raise DatabaseUnavailableError(err_msg, error_code=err_code) from exc
        finally:
            conn.close()
    else:
        raise DatabaseConfigError(
            "Unsupported DB_BACKEND value. Use 'mysql' (production) or 'sqlite' (local dev only).",
            error_code="invalid_backend",
        )


def fetch_all(sql: str, params=()):
    with get_conn() as (conn, backend):
        q = _adapt_sql(sql, backend)
        cur = conn.cursor()
        cur.execute(q, params)
        rows = cur.fetchall()
        return [dict(r) for r in rows]


def fetch_one(sql: str, params=()):
    with get_conn() as (conn, backend):
        q = _adapt_sql(sql, backend)
        cur = conn.cursor()
        cur.execute(q, params)
        row = cur.fetchone()
        return dict(row) if row else None


def execute(sql: str, params=()):
    with get_conn() as (conn, backend):
        q = _adapt_sql(sql, backend)
        cur = conn.cursor()
        cur.execute(q, params)
        return cur.lastrowid


def check_health():
    """Return secret-free database and configuration health status."""
    backend = get_backend()
    base = {
        "backend": backend,
        "secret_key_configured": bool(Config.SECRET_KEY),
        "ssl_enabled": bool(Config.MYSQL_SSL or Config.MYSQL_SSL_CA) if backend == "mysql" else False,
    }
    try:
        row = fetch_one("SELECT COUNT(*) AS cnt FROM schemes WHERE is_active = 1")
        return {
            **base,
            "ok": bool(Config.SECRET_KEY),
            "db_connected": True,
            "active_schemes": int(row["cnt"]) if row else 0,
            **({} if Config.SECRET_KEY else {
                "error_code": "missing_secret_key",
                "error": "SECRET_KEY environment variable is not configured.",
            }),
        }
    except (DatabaseConfigError, DatabaseUnavailableError) as exc:
        return {
            **base,
            "ok": False,
            "db_connected": False,
            "error_code": exc.error_code,
            "error": str(exc),
        }
    except Exception:
        return {
            **base,
            "ok": False,
            "db_connected": False,
            "error_code": "health_check_failed",
            "error": "Database connectivity check failed.",
        }
