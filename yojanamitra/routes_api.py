"""REST API Blueprint for YojanaMitra AI."""
import json
import secrets
from functools import wraps
from datetime import date
from flask import Blueprint, jsonify, request, session
from werkzeug.security import check_password_hash

from yojanamitra.db import (
    fetch_all, fetch_one, execute, check_health,
    DatabaseConfigError, DatabaseUnavailableError,
)
from yojanamitra.eligibility_engine import evaluate_scheme
from yojanamitra.readiness_engine import build_dependency_plan, compute_readiness
from yojanamitra.validators import (
    sanitize_profile_payload,
    check_no_sensitive_data,
    ALLOWED_APP_STATUSES,
    INDIAN_STATES,
    OCCUPATIONS,
    EDUCATION_LEVELS,
)
from yojanamitra.i18n import normalize_lang

api_bp = Blueprint("api", __name__, url_prefix="/api")

DISCLAIMER = {
    "en": "Disclaimer: YojanaMitra AI provides plain-language guidance based on official scheme guidelines. Final eligibility and approval are decided solely by the concerned government department.",
    "hi": "अस्वीकरण: YojanaMitra AI आधिकारिक दिशानिर्देशों के आधार पर सरल जानकारी देता है। अंतिम पात्रता और स्वीकृति का निर्णय केवल संबंधित सरकारी विभाग द्वारा किया जाता है।",
    "mr": "अस्वीकरण: YojanaMitra AI अधिकृत मार्गदर्शक तत्त्वांवरून सोपी माहिती देते. अंतिम पात्रता व मंजुरीचा निर्णय केवळ संबंधित शासकीय विभागामार्फत घेतला जातो.",
}


def _current_lang() -> str:
    return normalize_lang(request.args.get("lang") or session.get("lang") or "en")


def _get_active_profile():
    token = request.args.get("profile_token") or request.headers.get("X-Profile-Token") or session.get("profile_token")
    if not token:
        return None
    return fetch_one("SELECT * FROM citizen_profiles WHERE profile_token = %s", (token,))


def _get_doc_status_map(profile_id: int | None) -> dict[int, str]:
    if not profile_id:
        return {}
    rows = fetch_all(
        "SELECT document_id, status FROM profile_document_status WHERE profile_id = %s",
        (profile_id,),
    )
    return {r["document_id"]: r["status"] for r in rows}


def _get_scheme_docs(scheme_id: int) -> list[dict]:
    return fetch_all(
        """
        SELECT d.*, sd.is_required, sd.sort_order, sd.note_en, sd.note_hi, sd.note_mr
        FROM scheme_documents sd
        JOIN documents d ON d.id = sd.document_id
        WHERE sd.scheme_id = %s
        ORDER BY sd.sort_order ASC, d.prep_tier ASC, d.id ASC
        """,
        (scheme_id,),
    )


def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("admin_user_id"):
            return jsonify({"ok": False, "error": "Admin authentication required."}), 401
        return fn(*args, **kwargs)
    return wrapper


# ---------- Health & Meta ----------

@api_bp.get("/health")
def health():
    status = check_health()
    return jsonify(status), (200 if status["ok"] else 503)


@api_bp.get("/meta")
def meta():
    lang = _current_lang()
    cats = []
    db_connected = True
    warning = None
    try:
        cats = [r["category_tag"] for r in fetch_all("SELECT DISTINCT category_tag FROM schemes WHERE is_active = 1 ORDER BY category_tag")]
    except (DatabaseConfigError, DatabaseUnavailableError) as exc:
        db_connected = False
        warning = str(exc)
    return jsonify({
        "ok": True,
        "db_connected": db_connected,
        "warning": warning,
        "lang": lang,
        "disclaimer": DISCLAIMER[lang],
        "states": INDIAN_STATES,
        "occupations": OCCUPATIONS,
        "education_levels": EDUCATION_LEVELS,
        "categories": cats,
        "app_statuses": list(ALLOWED_APP_STATUSES),
    })


@api_bp.post("/lang")
def set_lang():
    data = request.get_json(silent=True) or {}
    lang = normalize_lang(data.get("lang"))
    session["lang"] = lang
    profile = _get_active_profile()
    if profile:
        execute("UPDATE citizen_profiles SET preferred_lang = %s WHERE id = %s", (lang, profile["id"]))
    return jsonify({"ok": True, "lang": lang})


# ---------- Citizen Profile ----------

@api_bp.get("/profile")
def get_profile():
    profile = _get_active_profile()
    return jsonify({"ok": True, "profile": profile})


def _safe_int(val):
    try:
        return int(val)
    except (TypeError, ValueError):
        return None


@api_bp.post("/profile")
def save_profile():
    payload = request.get_json(silent=True) or {}
    cleaned, err = sanitize_profile_payload(payload)
    if err:
        return jsonify({"ok": False, "error": err}), 400

    existing = _get_active_profile()
    if existing:
        execute(
            """
            UPDATE citizen_profiles SET
              display_name = %s, age = %s, gender = %s, state = %s, category = %s,
              annual_income = %s, occupation = %s, education = %s, disability_status = %s,
              owns_cultivable_land = %s, has_pucca_house = %s, is_income_tax_payer = %s,
              is_govt_employee = %s, is_artisan_trade = %s, cap_admission = %s,
              class12_above_80_pct = %s, preferred_lang = %s
            WHERE id = %s
            """,
            (
                cleaned["display_name"], cleaned["age"], cleaned["gender"], cleaned["state"],
                cleaned["category"], cleaned["annual_income"], cleaned["occupation"], cleaned["education"],
                cleaned["disability_status"], cleaned["owns_cultivable_land"], cleaned["has_pucca_house"],
                cleaned["is_income_tax_payer"], cleaned["is_govt_employee"], cleaned["is_artisan_trade"],
                cleaned["cap_admission"], cleaned["class12_above_80_pct"], cleaned["preferred_lang"],
                existing["id"],
            ),
        )
        profile = fetch_one("SELECT * FROM citizen_profiles WHERE id = %s", (existing["id"],))
    else:
        token = secrets.token_hex(16)
        new_id = execute(
            """
            INSERT INTO citizen_profiles (
              profile_token, display_name, age, gender, state, category,
              annual_income, occupation, education, disability_status,
              owns_cultivable_land, has_pucca_house, is_income_tax_payer,
              is_govt_employee, is_artisan_trade, cap_admission,
              class12_above_80_pct, preferred_lang
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                token, cleaned["display_name"], cleaned["age"], cleaned["gender"], cleaned["state"],
                cleaned["category"], cleaned["annual_income"], cleaned["occupation"], cleaned["education"],
                cleaned["disability_status"], cleaned["owns_cultivable_land"], cleaned["has_pucca_house"],
                cleaned["is_income_tax_payer"], cleaned["is_govt_employee"], cleaned["is_artisan_trade"],
                cleaned["cap_admission"], cleaned["class12_above_80_pct"], cleaned["preferred_lang"],
            ),
        )
        session["profile_token"] = token
        profile = fetch_one("SELECT * FROM citizen_profiles WHERE id = %s", (new_id,))

    session["lang"] = cleaned["preferred_lang"]
    return jsonify({"ok": True, "profile": profile, "profile_token": profile["profile_token"]})


@api_bp.delete("/profile")
def reset_profile():
    session.pop("profile_token", None)
    return jsonify({"ok": True})


# ---------- Scheme Discovery & Explainable Eligibility ----------

@api_bp.get("/schemes")
def list_schemes():
    lang = _current_lang()
    profile = _get_active_profile()

    q = (request.args.get("q") or "").strip().lower()
    level = (request.args.get("level") or "").strip().lower()
    category = (request.args.get("category") or "").strip()
    eligibility_filter = (request.args.get("eligibility") or "").strip().lower()
    include_inactive = request.args.get("include_inactive") == "1" and bool(session.get("admin_user_id"))

    if include_inactive:
        schemes = fetch_all("SELECT * FROM schemes ORDER BY id ASC")
    else:
        schemes = fetch_all("SELECT * FROM schemes WHERE is_active = 1 ORDER BY id ASC")

    all_rules = fetch_all("SELECT * FROM eligibility_rules ORDER BY scheme_id, display_order, id")
    rules_by_scheme = {}
    for r in all_rules:
        rules_by_scheme.setdefault(r["scheme_id"], []).append(r)

    results = []
    for s in schemes:
        ev = evaluate_scheme(s, rules_by_scheme.get(s["id"], []), profile, lang)
        ev["is_active"] = bool(s["is_active"])
        if level in ("central", "state") and ev["level"] != level:
            continue
        if category and ev["category_tag"].lower() != category.lower():
            continue
        if eligibility_filter in ("eligible", "potentially_eligible", "not_eligible") and ev["overall_status"] != eligibility_filter:
            continue
        if q:
            hay = f"{s['title_en']} {s['title_hi']} {s['title_mr']} {s['summary_en']} {s['category_tag']} {s['ministry_en']}".lower()
            if q not in hay:
                continue
        results.append(ev)

    results.sort(key=lambda x: (x["sort_rank"], -x["match_pct"], x["scheme_id"]))
    summary = {
        "total": len(results),
        "eligible": sum(1 for r in results if r["overall_status"] == "eligible"),
        "potentially_eligible": sum(1 for r in results if r["overall_status"] == "potentially_eligible"),
        "not_eligible": sum(1 for r in results if r["overall_status"] == "not_eligible"),
    }
    return jsonify({
        "ok": True,
        "lang": lang,
        "has_profile": profile is not None,
        "summary": summary,
        "disclaimer": DISCLAIMER[lang],
        "schemes": results,
    })


@api_bp.get("/schemes/<int:scheme_id>")
def get_scheme_detail(scheme_id: int):
    lang = _current_lang()
    profile = _get_active_profile()
    scheme = fetch_one("SELECT * FROM schemes WHERE id = %s", (scheme_id,))
    if not scheme:
        return jsonify({"ok": False, "error": "Scheme not found."}), 404

    rules = fetch_all(
        "SELECT * FROM eligibility_rules WHERE scheme_id = %s ORDER BY display_order ASC, id ASC",
        (scheme_id,),
    )
    ev = evaluate_scheme(scheme, rules, profile, lang)
    docs = _get_scheme_docs(scheme_id)
    doc_map = _get_doc_status_map(profile["id"] if profile else None)
    dep_plan = build_dependency_plan(docs, doc_map, lang)
    readiness = compute_readiness(ev, dep_plan, lang)

    app_row = None
    if profile:
        app_row = fetch_one(
            "SELECT * FROM applications WHERE profile_id = %s AND scheme_id = %s",
            (profile["id"], scheme_id),
        )

    return jsonify({
        "ok": True,
        "lang": lang,
        "has_profile": profile is not None,
        "disclaimer": DISCLAIMER[lang],
        "scheme": ev,
        "documents": dep_plan,
        "readiness": readiness,
        "application": app_row,
    })


# ---------- Document Planner ----------

@api_bp.get("/documents/plan")
def document_plan():
    lang = _current_lang()
    profile = _get_active_profile()
    scheme_id = request.args.get("scheme_id", type=int)
    doc_map = _get_doc_status_map(profile["id"] if profile else None)

    schemes = fetch_all("SELECT id, title_en, title_hi, title_mr, level, category_tag FROM schemes WHERE is_active = 1 ORDER BY id")
    if scheme_id:
        docs = _get_scheme_docs(scheme_id)
        plan = build_dependency_plan(docs, doc_map, lang)
        selected = next((s for s in schemes if s["id"] == scheme_id), None)
    else:
        docs = fetch_all("SELECT *, 1 AS is_required FROM documents ORDER BY prep_tier ASC, id ASC")
        plan = build_dependency_plan(docs, doc_map, lang)
        selected = None

    return jsonify({
        "ok": True,
        "lang": lang,
        "has_profile": profile is not None,
        "selected_scheme": selected,
        "schemes": schemes,
        "plan": plan,
    })


@api_bp.post("/documents/status")
def update_document_status():
    payload = request.get_json(silent=True) or {}
    privacy_err = check_no_sensitive_data(payload)
    if privacy_err:
        return jsonify({"ok": False, "error": privacy_err}), 400

    profile = _get_active_profile()
    if not profile:
        return jsonify({"ok": False, "error": "Please save your profile first before tracking documents."}), 400

    doc_id = _safe_int(payload.get("document_id"))
    if doc_id is None:
        return jsonify({"ok": False, "error": "A valid document_id is required."}), 400
    status = payload.get("status")
    if status not in ("not_started", "in_progress", "ready"):
        return jsonify({"ok": False, "error": "Invalid document status."}), 400

    doc = fetch_one("SELECT id FROM documents WHERE id = %s", (doc_id,))
    if not doc:
        return jsonify({"ok": False, "error": "Document not found."}), 404

    existing = fetch_one(
        "SELECT id FROM profile_document_status WHERE profile_id = %s AND document_id = %s",
        (profile["id"], doc_id),
    )
    if existing:
        execute(
            "UPDATE profile_document_status SET status = %s WHERE id = %s",
            (status, existing["id"]),
        )
    else:
        execute(
            "INSERT INTO profile_document_status (profile_id, document_id, status) VALUES (%s, %s, %s)",
            (profile["id"], doc_id, status),
        )
    return jsonify({"ok": True, "document_id": doc_id, "status": status})


# ---------- Application Readiness ----------

@api_bp.get("/readiness")
def readiness_overview():
    lang = _current_lang()
    profile = _get_active_profile()
    doc_map = _get_doc_status_map(profile["id"] if profile else None)

    schemes = fetch_all("SELECT * FROM schemes WHERE is_active = 1 ORDER BY id ASC")
    all_rules = fetch_all("SELECT * FROM eligibility_rules ORDER BY scheme_id, display_order, id")
    rules_by_scheme = {}
    for r in all_rules:
        rules_by_scheme.setdefault(r["scheme_id"], []).append(r)

    reports = []
    for s in schemes:
        ev = evaluate_scheme(s, rules_by_scheme.get(s["id"], []), profile, lang)
        docs = _get_scheme_docs(s["id"])
        dep = build_dependency_plan(docs, doc_map, lang)
        rep = compute_readiness(ev, dep, lang)
        reports.append(rep)

    reports.sort(key=lambda r: (0 if r["overall_status"] == "eligible" else (1 if r["overall_status"] == "potentially_eligible" else 2), -r["readiness_score"]))

    top_pool = [r for r in reports if r["overall_status"] in ("eligible", "potentially_eligible")]
    avg_score = round(sum(r["readiness_score"] for r in top_pool) / len(top_pool)) if top_pool else 0

    return jsonify({
        "ok": True,
        "lang": lang,
        "has_profile": profile is not None,
        "overall_readiness_score": avg_score,
        "disclaimer": DISCLAIMER[lang],
        "reports": reports,
    })


# ---------- Manual Application Tracker ----------

@api_bp.get("/applications")
def list_applications():
    lang = _current_lang()
    profile = _get_active_profile()
    if not profile:
        return jsonify({"ok": True, "has_profile": False, "applications": []})

    rows = fetch_all(
        """
        SELECT a.*, s.title_en, s.title_hi, s.title_mr, s.level, s.category_tag,
               s.apply_url, s.source_url, s.last_checked_date
        FROM applications a
        JOIN schemes s ON s.id = a.scheme_id
        WHERE a.profile_id = %s
        ORDER BY a.updated_at DESC, a.id DESC
        """,
        (profile["id"],),
    )
    for r in rows:
        hist = fetch_all(
            "SELECT old_status, new_status, note, changed_at FROM application_history WHERE application_id = %s ORDER BY id DESC",
            (r["id"],),
        )
        r["history"] = hist
    return jsonify({"ok": True, "has_profile": True, "applications": rows, "lang": lang})


@api_bp.post("/applications")
def upsert_application():
    payload = request.get_json(silent=True) or {}
    privacy_err = check_no_sensitive_data(payload)
    if privacy_err:
        return jsonify({"ok": False, "error": privacy_err}), 400

    profile = _get_active_profile()
    if not profile:
        return jsonify({"ok": False, "error": "Please save your profile first to track applications."}), 400

    scheme_id = _safe_int(payload.get("scheme_id"))
    if scheme_id is None:
        return jsonify({"ok": False, "error": "A valid scheme_id is required."}), 400
    new_status = payload.get("status", "Preparing")
    note = str(payload.get("reference_note") or "").strip()[:255]

    if new_status not in ALLOWED_APP_STATUSES:
        return jsonify({"ok": False, "error": f"Status must be one of {ALLOWED_APP_STATUSES}."}), 400

    scheme = fetch_one("SELECT id FROM schemes WHERE id = %s", (scheme_id,))
    if not scheme:
        return jsonify({"ok": False, "error": "Scheme not found."}), 404

    existing = fetch_one(
        "SELECT * FROM applications WHERE profile_id = %s AND scheme_id = %s",
        (profile["id"], scheme_id),
    )
    sub_date = date.today().isoformat() if new_status == "Submitted" else None

    if existing:
        old_status = existing["status"]
        execute(
            """
            UPDATE applications
            SET status = %s, reference_note = %s,
                submission_date = COALESCE(%s, submission_date)
            WHERE id = %s
            """,
            (new_status, note, sub_date, existing["id"]),
        )
        app_id = existing["id"]
    else:
        old_status = None
        app_id = execute(
            """
            INSERT INTO applications (profile_id, scheme_id, status, reference_note, submission_date)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (profile["id"], scheme_id, new_status, note, sub_date),
        )

    execute(
        "INSERT INTO application_history (application_id, old_status, new_status, note) VALUES (%s, %s, %s, %s)",
        (app_id, old_status, new_status, note or f"Status set to {new_status}"),
    )
    updated = fetch_one("SELECT * FROM applications WHERE id = %s", (app_id,))
    return jsonify({"ok": True, "application": updated})


@api_bp.delete("/applications/<int:app_id>")
def delete_application(app_id: int):
    profile = _get_active_profile()
    if not profile:
        return jsonify({"ok": False, "error": "No active profile."}), 400
    execute("DELETE FROM applications WHERE id = %s AND profile_id = %s", (app_id, profile["id"]))
    return jsonify({"ok": True})


# ---------- Admin Authentication & CRUD ----------

@api_bp.get("/admin/me")
def admin_me():
    return jsonify({
        "ok": True,
        "authenticated": bool(session.get("admin_user_id")),
        "username": session.get("admin_username"),
    })


@api_bp.post("/admin/login")
def admin_login():
    data = request.get_json(silent=True) or {}
    username = str(data.get("username") or "").strip()
    password = str(data.get("password") or "")
    user = fetch_one("SELECT * FROM admin_users WHERE username = %s", (username,))
    if not user or not check_password_hash(user["password_hash"], password):
        return jsonify({"ok": False, "error": "Invalid username or password."}), 401
    session["admin_user_id"] = user["id"]
    session["admin_username"] = user["username"]
    return jsonify({"ok": True, "username": user["username"]})


@api_bp.post("/admin/logout")
def admin_logout():
    session.pop("admin_user_id", None)
    session.pop("admin_username", None)
    return jsonify({"ok": True})


@api_bp.get("/admin/catalog")
@admin_required
def admin_catalog():
    schemes = fetch_all("SELECT * FROM schemes ORDER BY id ASC")
    rules = fetch_all("SELECT * FROM eligibility_rules ORDER BY scheme_id, display_order, id")
    docs = fetch_all("SELECT * FROM documents ORDER BY prep_tier, id")
    links = fetch_all("SELECT * FROM scheme_documents ORDER BY scheme_id, sort_order")
    return jsonify({
        "ok": True,
        "schemes": schemes,
        "rules": rules,
        "documents": docs,
        "scheme_documents": links,
    })


@api_bp.post("/admin/schemes")
@admin_required
def admin_create_scheme():
    d = request.get_json(silent=True) or {}
    required = ["slug", "level", "category_tag", "title_en", "summary_en", "benefit_en", "source_url"]
    for f in required:
        if not str(d.get(f) or "").strip():
            return jsonify({"ok": False, "error": f"Field '{f}' is required."}), 400
    last_checked = d.get("last_checked_date") or date.today().isoformat()
    sid = execute(
        """
        INSERT INTO schemes (
          slug, level, state_scope, category_tag,
          ministry_en, ministry_hi, ministry_mr,
          title_en, title_hi, title_mr,
          summary_en, summary_hi, summary_mr,
          benefit_en, benefit_hi, benefit_mr,
          apply_mode, apply_url, source_url, last_checked_date,
          verification_status, verification_note_en, verification_note_hi, verification_note_mr, is_active
        ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """,
        (
            d["slug"].strip(), d["level"], d.get("state_scope") or ("All India" if d["level"] == "central" else "Maharashtra"),
            d["category_tag"].strip(),
            d.get("ministry_en") or "Concerned Department", d.get("ministry_hi") or d.get("ministry_en") or "संबंधित विभाग",
            d.get("ministry_mr") or d.get("ministry_en") or "संबंधित विभाग",
            d["title_en"].strip(), d.get("title_hi") or d["title_en"].strip(), d.get("title_mr") or d["title_en"].strip(),
            d["summary_en"].strip(), d.get("summary_hi") or d["summary_en"].strip(), d.get("summary_mr") or d["summary_en"].strip(),
            d["benefit_en"].strip(), d.get("benefit_hi") or d["benefit_en"].strip(), d.get("benefit_mr") or d["benefit_en"].strip(),
            d.get("apply_mode") or "Online Portal / CSC",
            d.get("apply_url") or d["source_url"].strip(),
            d["source_url"].strip(),
            last_checked,
            d.get("verification_status") or "unverified",
            d.get("verification_note_en") or "",
            d.get("verification_note_hi") or "",
            d.get("verification_note_mr") or "",
            1 if d.get("is_active", True) else 0,
        ),
    )
    return jsonify({"ok": True, "scheme_id": sid}), 201


@api_bp.put("/admin/schemes/<int:scheme_id>")
@admin_required
def admin_update_scheme(scheme_id: int):
    d = request.get_json(silent=True) or {}
    existing = fetch_one("SELECT * FROM schemes WHERE id = %s", (scheme_id,))
    if not existing:
        return jsonify({"ok": False, "error": "Scheme not found."}), 404
    execute(
        """
        UPDATE schemes SET
          title_en = %s, title_hi = %s, title_mr = %s,
          summary_en = %s, benefit_en = %s,
          level = %s, state_scope = %s, category_tag = %s,
          source_url = %s, apply_url = %s, last_checked_date = %s,
          verification_status = %s, verification_note_en = %s, is_active = %s
        WHERE id = %s
        """,
        (
            d.get("title_en", existing["title_en"]),
            d.get("title_hi", existing["title_hi"]),
            d.get("title_mr", existing["title_mr"]),
            d.get("summary_en", existing["summary_en"]),
            d.get("benefit_en", existing["benefit_en"]),
            d.get("level", existing["level"]),
            d.get("state_scope", existing["state_scope"]),
            d.get("category_tag", existing["category_tag"]),
            d.get("source_url", existing["source_url"]),
            d.get("apply_url", existing["apply_url"]),
            d.get("last_checked_date", existing["last_checked_date"]),
            d.get("verification_status", existing["verification_status"]),
            d.get("verification_note_en", existing["verification_note_en"]),
            1 if d.get("is_active", existing["is_active"]) else 0,
            scheme_id,
        ),
    )
    return jsonify({"ok": True, "scheme_id": scheme_id})


@api_bp.post("/admin/rules")
@admin_required
def admin_create_rule():
    d = request.get_json(silent=True) or {}
    scheme_id = d.get("scheme_id")
    if not scheme_id or not d.get("field_name") or not d.get("operator") or not d.get("rule_code"):
        return jsonify({"ok": False, "error": "scheme_id, rule_code, field_name, and operator are required."}), 400
    val_json = d.get("rule_value_json")
    if not isinstance(val_json, str):
        val_json = json.dumps(val_json if val_json is not None else d.get("value"), ensure_ascii=False)
    rid = execute(
        """
        INSERT INTO eligibility_rules (
          scheme_id, rule_code, field_name, operator, rule_value_json,
          is_mandatory, weight, display_order,
          explanation_en, explanation_hi, explanation_mr,
          missing_hint_en, missing_hint_hi, missing_hint_mr
        ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """,
        (
            scheme_id, d["rule_code"].strip(), d["field_name"].strip(), d["operator"].strip(),
            val_json, 1 if d.get("is_mandatory", True) else 0,
            int(d.get("weight", 15)), int(d.get("display_order", 1)),
            d.get("explanation_en") or "", d.get("explanation_hi") or d.get("explanation_en") or "",
            d.get("explanation_mr") or d.get("explanation_en") or "",
            d.get("missing_hint_en") or "Update your profile to check this rule.",
            d.get("missing_hint_hi") or "इस नियम की जांच के लिए प्रोफ़ाइल अपडेट करें।",
            d.get("missing_hint_mr") or "हा नियम तपासण्यासाठी प्रोफाइल अद्ययावत करा.",
        ),
    )
    return jsonify({"ok": True, "rule_id": rid}), 201


@api_bp.delete("/admin/rules/<int:rule_id>")
@admin_required
def admin_delete_rule(rule_id: int):
    execute("DELETE FROM eligibility_rules WHERE id = %s", (rule_id,))
    return jsonify({"ok": True})


@api_bp.post("/admin/documents")
@admin_required
def admin_create_document():
    d = request.get_json(silent=True) or {}
    if not d.get("doc_code") or not d.get("name_en"):
        return jsonify({"ok": False, "error": "doc_code and name_en are required."}), 400
    doc_id = execute(
        """
        INSERT INTO documents (
          doc_code, name_en, name_hi, name_mr,
          description_en, description_hi, description_mr,
          issuing_authority_en, issuing_authority_hi, issuing_authority_mr,
          estimated_days, prep_tier, depends_on_doc_id, portal_url
        ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """,
        (
            d["doc_code"].strip(), d["name_en"].strip(),
            d.get("name_hi") or d["name_en"].strip(),
            d.get("name_mr") or d["name_en"].strip(),
            d.get("description_en") or "",
            d.get("description_hi") or d.get("description_en") or "",
            d.get("description_mr") or d.get("description_en") or "",
            d.get("issuing_authority_en") or "Competent Authority",
            d.get("issuing_authority_hi") or "सक्षम प्राधिकारी",
            d.get("issuing_authority_mr") or "सक्षम प्राधिकारी",
            int(d.get("estimated_days", 7)),
            int(d.get("prep_tier", 1)),
            d.get("depends_on_doc_id") or None,
            d.get("portal_url") or None,
        ),
    )
    if d.get("attach_scheme_id"):
        execute(
            "INSERT INTO scheme_documents (scheme_id, document_id, is_required, sort_order) VALUES (%s, %s, %s, %s)",
            (int(d["attach_scheme_id"]), doc_id, 1 if d.get("is_required", True) else 0, 99),
        )
    return jsonify({"ok": True, "document_id": doc_id}), 201


@api_bp.post("/admin/scheme-documents")
@admin_required
def admin_link_doc():
    d = request.get_json(silent=True) or {}
    scheme_id = d.get("scheme_id")
    document_id = d.get("document_id")
    if not scheme_id or not document_id:
        return jsonify({"ok": False, "error": "scheme_id and document_id are required."}), 400
    existing = fetch_one(
        "SELECT id FROM scheme_documents WHERE scheme_id = %s AND document_id = %s",
        (scheme_id, document_id),
    )
    if not existing:
        execute(
            "INSERT INTO scheme_documents (scheme_id, document_id, is_required, sort_order, note_en) VALUES (%s, %s, %s, %s, %s)",
            (scheme_id, document_id, 1 if d.get("is_required", True) else 0, int(d.get("sort_order", 10)), d.get("note_en") or ""),
        )
    return jsonify({"ok": True})
