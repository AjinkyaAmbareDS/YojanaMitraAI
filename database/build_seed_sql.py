"""Generate pure MySQL 8.0 database/seed.sql from database/seed_data.py.

Run: python database/build_seed_sql.py
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from werkzeug.security import generate_password_hash
from database.seed_data import DOCUMENTS, SCHEMES


def sql_str(val):
    if val is None:
        return "NULL"
    s = str(val).replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n")
    return f"'{s}'"


def main():
    lines = [
        "-- =============================================================================",
        "-- YojanaMitra AI — MySQL 8.0 Seed Data (auto-generated from seed_data.py)",
        "-- 10 Real Central & Maharashtra Schemes | Official Sources | Checked 2027-01-01",
        "-- =============================================================================",
        "",
        "USE yojanamitra_db;",
        "SET NAMES utf8mb4;",
        "SET FOREIGN_KEY_CHECKS = 0;",
        "TRUNCATE TABLE application_history;",
        "TRUNCATE TABLE applications;",
        "TRUNCATE TABLE profile_document_status;",
        "TRUNCATE TABLE scheme_documents;",
        "TRUNCATE TABLE eligibility_rules;",
        "TRUNCATE TABLE documents;",
        "TRUNCATE TABLE schemes;",
        "TRUNCATE TABLE admin_users;",
        "SET FOREIGN_KEY_CHECKS = 1;",
        "",
        "-- 1. Master Documents (metadata only — NO Aadhaar/Bank numbers)",
    ]

    doc_code_to_id = {}
    for idx, doc in enumerate(DOCUMENTS, start=1):
        doc_code_to_id[doc["doc_code"]] = idx
        dep_id = doc_code_to_id[doc["depends_on"]] if doc["depends_on"] else "NULL"
        lines.append(
            "INSERT INTO documents "
            "(id, doc_code, name_en, name_hi, name_mr, description_en, description_hi, description_mr, "
            "issuing_authority_en, issuing_authority_hi, issuing_authority_mr, estimated_days, prep_tier, "
            "depends_on_doc_id, portal_url, is_sensitive_id_note) VALUES ("
            f"{idx}, {sql_str(doc['doc_code'])}, {sql_str(doc['name_en'])}, {sql_str(doc['name_hi'])}, {sql_str(doc['name_mr'])}, "
            f"{sql_str(doc['description_en'])}, {sql_str(doc['description_hi'])}, {sql_str(doc['description_mr'])}, "
            f"{sql_str(doc['issuing_authority_en'])}, {sql_str(doc['issuing_authority_hi'])}, {sql_str(doc['issuing_authority_mr'])}, "
            f"{doc['estimated_days']}, {doc['prep_tier']}, {dep_id}, {sql_str(doc['portal_url'])}, {sql_str(doc['is_sensitive_id_note'])});"
        )

    lines.append("")
    lines.append("-- 2. Schemes (5 Central + 5 Maharashtra)")
    rule_lines = ["", "-- 3. Deterministic Eligibility Rules"]
    sd_lines = ["", "-- 4. Scheme <-> Document Mappings"]

    for s_idx, s in enumerate(SCHEMES, start=1):
        lines.append(
            "INSERT INTO schemes "
            "(id, slug, level, state_scope, category_tag, ministry_en, ministry_hi, ministry_mr, "
            "title_en, title_hi, title_mr, summary_en, summary_hi, summary_mr, "
            "benefit_en, benefit_hi, benefit_mr, apply_mode, apply_url, source_url, "
            "last_checked_date, verification_status, verification_note_en, verification_note_hi, verification_note_mr, is_active) "
            f"VALUES ({s_idx}, {sql_str(s['slug'])}, {sql_str(s['level'])}, {sql_str(s['state_scope'])}, "
            f"{sql_str(s['category_tag'])}, {sql_str(s['ministry_en'])}, {sql_str(s['ministry_hi'])}, {sql_str(s['ministry_mr'])}, "
            f"{sql_str(s['title_en'])}, {sql_str(s['title_hi'])}, {sql_str(s['title_mr'])}, "
            f"{sql_str(s['summary_en'])}, {sql_str(s['summary_hi'])}, {sql_str(s['summary_mr'])}, "
            f"{sql_str(s['benefit_en'])}, {sql_str(s['benefit_hi'])}, {sql_str(s['benefit_mr'])}, "
            f"{sql_str(s['apply_mode'])}, {sql_str(s['apply_url'])}, {sql_str(s['source_url'])}, "
            f"{sql_str(s['last_checked_date'])}, {sql_str(s['verification_status'])}, "
            f"{sql_str(s['verification_note_en'])}, {sql_str(s['verification_note_hi'])}, {sql_str(s['verification_note_mr'])}, 1);"
        )

        for r_order, r in enumerate(s["rules"], start=1):
            rj = json.dumps(r["value"], ensure_ascii=False)
            rule_lines.append(
                "INSERT INTO eligibility_rules "
                "(scheme_id, rule_code, field_name, operator, rule_value_json, is_mandatory, weight, display_order, "
                "explanation_en, explanation_hi, explanation_mr, missing_hint_en, missing_hint_hi, missing_hint_mr) "
                f"VALUES ({s_idx}, {sql_str(r['rule_code'])}, {sql_str(r['field_name'])}, {sql_str(r['operator'])}, "
                f"{sql_str(rj)}, {r['is_mandatory']}, {r['weight']}, {r_order}, "
                f"{sql_str(r['explanation_en'])}, {sql_str(r['explanation_hi'])}, {sql_str(r['explanation_mr'])}, "
                f"{sql_str(r['missing_hint_en'])}, {sql_str(r['missing_hint_hi'])}, {sql_str(r['missing_hint_mr'])});"
            )

        for d_order, (doc_code, is_req, note_en) in enumerate(s["documents"], start=1):
            doc_id = doc_code_to_id[doc_code]
            sd_lines.append(
                "INSERT INTO scheme_documents (scheme_id, document_id, is_required, sort_order, note_en, note_hi, note_mr) "
                f"VALUES ({s_idx}, {doc_id}, {is_req}, {d_order}, {sql_str(note_en)}, {sql_str(note_en)}, {sql_str(note_en)});"
            )

    lines.extend(rule_lines)
    lines.extend(sd_lines)

    admin_user = os.getenv("ADMIN_USERNAME", "admin")
    admin_pass = os.getenv("ADMIN_PASSWORD")
    if admin_pass:
        admin_hash = generate_password_hash(admin_pass)
        lines.extend([
            "",
            "-- 5. Initial Admin User (generated from ADMIN_USERNAME / ADMIN_PASSWORD env vars)",
            f"INSERT INTO admin_users (username, password_hash, role) VALUES ({sql_str(admin_user)}, {sql_str(admin_hash)}, 'admin');",
            "",
        ])
    else:
        lines.extend([
            "",
            "-- 5. Admin User: set ADMIN_USERNAME & ADMIN_PASSWORD env vars and re-run build_seed_sql.py",
            "-- to generate an INSERT statement with a salted password hash.",
            "",
        ])

    out_path = ROOT / "database" / "seed.sql"
    out_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"Generated {out_path} ({len(SCHEMES)} schemes, {len(DOCUMENTS)} docs).")


if __name__ == "__main__":
    main()
