"""Database layer for YojanaMitra AI.

Primary backend: MySQL 8.0 via PyMySQL (utf8mb4).
Opt-in dev/test backend: SQLite3 (when DB_BACKEND=sqlite) seeded from the exact
same canonical seed_data.py so automated tests work even without a MySQL server.
"""
import json
import sqlite3
from pathlib import Path
from contextlib import contextmanager
from werkzeug.security import generate_password_hash

from config import Config

try:
    import pymysql
    import pymysql.cursors
    HAS_PYMYSQL = True
except ImportError:
    HAS_PYMYSQL = False


def get_backend() -> str:
    return Config.DB_BACKEND


def _adapt_sql(sql: str, backend: str) -> str:
    """Convert MySQL %s placeholders to SQLite ? placeholders when in sqlite mode."""
    if backend == "sqlite":
        return sql.replace("%s", "?")
    return sql


def _init_sqlite_if_needed():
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

    admin_hash = generate_password_hash(Config.ADMIN_PASSWORD)
    conn.execute(
        "INSERT OR IGNORE INTO admin_users (username, password_hash, role) VALUES (?, ?, 'admin')",
        (Config.ADMIN_USERNAME, admin_hash),
    )
    conn.commit()


def reset_sqlite_db():
    """Rebuild SQLite database cleanly from seed_data.py (for tests)."""
    db_path = Path(Config.SQLITE_PATH)
    if db_path.exists():
        db_path.unlink()
    _init_sqlite_if_needed()


@contextmanager
def get_conn():
    backend = get_backend()
    if backend == "sqlite":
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
    else:
        if not HAS_PYMYSQL:
            raise RuntimeError(
                "PyMySQL is not installed. Run `pip install -r requirements.txt` "
                "or set DB_BACKEND=sqlite in .env for offline local testing."
            )
        conn = pymysql.connect(
            host=Config.MYSQL_HOST,
            port=Config.MYSQL_PORT,
            user=Config.MYSQL_USER,
            password=Config.MYSQL_PASSWORD,
            database=Config.MYSQL_DATABASE,
            charset="utf8mb4",
            cursorclass=pymysql.cursors.DictCursor,
            autocommit=False,
        )
        try:
            yield conn, "mysql"
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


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
    try:
        row = fetch_one("SELECT COUNT(*) AS cnt FROM schemes WHERE is_active = 1")
        return {"ok": True, "backend": get_backend(), "active_schemes": row["cnt"]}
    except Exception as exc:
        return {"ok": False, "backend": get_backend(), "error": str(exc)}
