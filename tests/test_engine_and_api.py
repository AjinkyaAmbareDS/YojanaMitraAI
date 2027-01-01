"""Phase 2 Verification Suite: Eligibility Engine, Readiness, Privacy Guard & APIs.

Tests 6 realistic Indian citizen profiles end-to-end against deterministic DB rules.
Run: python tests/test_engine_and_api.py
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

os.environ["DB_BACKEND"] = "sqlite"
os.environ["SQLITE_PATH"] = str(ROOT / "data" / "test_yojanamitra.db")
os.environ.setdefault("SECRET_KEY", "test-only-ephemeral-secret-key")
os.environ.setdefault("ADMIN_USERNAME", "admin")
os.environ.setdefault("ADMIN_PASSWORD", "test-only-admin-pass")

from yojanamitra.db import reset_sqlite_db
from app import app as flask_app

SAMPLE_PROFILES = [
    {
        "label": "1. Maharashtra Woman Homemaker (32, ₹1.8L, non-taxpayer)",
        "data": {
            "display_name": "Sunita Patil",
            "age": 32,
            "gender": "Female",
            "state": "Maharashtra",
            "category": "OBC",
            "annual_income": 180000,
            "occupation": "Homemaker",
            "education": "Class 10",
            "disability_status": "No",
            "is_income_tax_payer": "No",
            "is_govt_employee": "No",
            "has_pucca_house": "No",
            "owns_cultivable_land": "No",
            "is_artisan_trade": "No",
        },
        "must_be_eligible": ["mh-ladki-bahin", "mh-mjpjay", "pmay-urban-2", "ayushman-bharat-pmjay"],
        "must_not_be_eligible": ["pm-kisan", "mh-post-matric-sc", "mh-ebc-shahu-maharaj"],
    },
    {
        "label": "2. Maharashtra SC Engineering Student (20, ₹1.9L, >80% 12th)",
        "data": {
            "display_name": "Rohan Kamble",
            "age": 20,
            "gender": "Male",
            "state": "Maharashtra",
            "category": "SC",
            "annual_income": 190000,
            "occupation": "Student",
            "education": "Undergraduate",
            "disability_status": "No",
            "class12_above_80_pct": "Yes",
            "cap_admission": "Yes",
            "is_income_tax_payer": "No",
            "is_govt_employee": "No",
            "has_pucca_house": "Yes",
            "owns_cultivable_land": "No",
            "is_artisan_trade": "No",
        },
        "must_be_eligible": ["mh-post-matric-sc", "pm-usp-csss", "mh-mjpjay"],
        "must_not_be_eligible": ["mh-ladki-bahin", "mh-ebc-shahu-maharaj", "pmay-urban-2"],
    },
    {
        "label": "3. Maharashtra Open/General B.Tech Student (19, ₹5.2L, CAP)",
        "data": {
            "display_name": "Aarav Joshi",
            "age": 19,
            "gender": "Male",
            "state": "Maharashtra",
            "category": "General",
            "annual_income": 520000,
            "occupation": "Student",
            "education": "Undergraduate",
            "disability_status": "No",
            "class12_above_80_pct": "Yes",
            "cap_admission": "Yes",
            "is_income_tax_payer": "No",
            "is_govt_employee": "No",
            "has_pucca_house": "No",
            "owns_cultivable_land": "No",
            "is_artisan_trade": "No",
        },
        "must_be_eligible": ["mh-ebc-shahu-maharaj", "pmay-urban-2", "mh-mjpjay"],
        "must_not_be_eligible": ["pm-usp-csss", "mh-post-matric-sc", "mh-ladki-bahin"],
    },
    {
        "label": "4. Maharashtra Small Landholding Farmer (46, ₹1.4L)",
        "data": {
            "display_name": "Vilas Deshmukh",
            "age": 46,
            "gender": "Male",
            "state": "Maharashtra",
            "category": "General",
            "annual_income": 140000,
            "occupation": "Farmer",
            "education": "Class 10",
            "disability_status": "No",
            "owns_cultivable_land": "Yes",
            "is_income_tax_payer": "No",
            "is_govt_employee": "No",
            "has_pucca_house": "Yes",
            "is_artisan_trade": "No",
        },
        "must_be_eligible": ["pm-kisan", "mh-mjpjay", "ayushman-bharat-pmjay"],
        "must_not_be_eligible": ["mh-ladki-bahin", "pm-vishwakarma"],
    },
    {
        "label": "5. Senior Citizen (72, Karnataka, ₹12L — Universal 70+ PM-JAY!)",
        "data": {
            "display_name": "Lakshmi Rao",
            "age": 72,
            "gender": "Female",
            "state": "Karnataka",
            "category": "General",
            "annual_income": 1200000,
            "occupation": "Retired / Senior",
            "education": "Postgraduate",
            "disability_status": "No",
            "is_income_tax_payer": "Yes",
            "is_govt_employee": "No",
            "has_pucca_house": "Yes",
            "owns_cultivable_land": "No",
            "is_artisan_trade": "No",
        },
        "must_be_eligible": ["ayushman-bharat-pmjay"],
        "must_not_be_eligible": ["mh-mjpjay", "mh-ladki-bahin", "pmay-urban-2", "mh-sanjay-gandhi-niradhar"],
    },
    {
        "label": "6. Person with Disability (38, MH, ₹42,000 — PwD ₹50k slab!)",
        "data": {
            "display_name": "Prakash Jadhav",
            "age": 38,
            "gender": "Male",
            "state": "Maharashtra",
            "category": "SC",
            "annual_income": 42000,
            "occupation": "Artisan / Craftsperson",
            "education": "Class 10",
            "disability_status": "Yes",
            "is_artisan_trade": "Yes",
            "is_income_tax_payer": "No",
            "is_govt_employee": "No",
            "has_pucca_house": "No",
            "owns_cultivable_land": "No",
        },
        "must_be_eligible": ["mh-sanjay-gandhi-niradhar", "pm-vishwakarma", "mh-mjpjay", "pmay-urban-2"],
        "must_not_be_eligible": ["mh-ladki-bahin", "pm-kisan"],
    },
]


def run_tests():
    reset_sqlite_db()
    app = flask_app
    app.config["TESTING"] = True

    # 1. Health check
    with app.test_client() as c:
        r = c.get("/api/health")
        assert r.status_code == 200 and r.get_json()["active_schemes"] == 10

    # 2. Privacy guardrail checks (Aadhaar & bank account numbers MUST be rejected)
    with app.test_client() as c:
        r1 = c.post("/api/profile", json={"age": 25, "aadhaar_number": "123456789012"})
        assert r1.status_code == 400 and "Privacy" in r1.get_json()["error"], r1.get_json()
        r2 = c.post("/api/profile", json={"age": 25, "bank_account_number": "9988776655"})
        assert r2.status_code == 400 and "Privacy" in r2.get_json()["error"], r2.get_json()
        r3 = c.post("/api/profile", json={"display_name": "Test 1234 5678 9012"})
        assert r3.status_code == 400, r3.get_json()
    print("[PASS] Privacy guardrails rejected Aadhaar, bank account, and 12-digit patterns.")

    # 3. Test all 6 sample citizen profiles
    for prof in SAMPLE_PROFILES:
        with app.test_client() as c:
            res = c.post("/api/profile", json=prof["data"])
            assert res.status_code == 200, res.get_json()
            disc = c.get("/api/schemes?lang=en").get_json()
            by_slug = {s["slug"]: s["overall_status"] for s in disc["schemes"]}

            for slug in prof["must_be_eligible"]:
                assert by_slug[slug] == "eligible", f"{prof['label']}: expected {slug}=eligible, got {by_slug[slug]}"
            for slug in prof["must_not_be_eligible"]:
                assert by_slug[slug] == "not_eligible", f"{prof['label']}: expected {slug}=not_eligible, got {by_slug[slug]}"

            # Check Hindi & Marathi responses return translated titles
            mr_disc = c.get("/api/schemes?lang=mr").get_json()
            assert any(ord(ch) >= 0x0900 for ch in mr_disc["schemes"][0]["title"])

            elig_list = [k for k, v in by_slug.items() if v == "eligible"]
            print(f"[PASS] {prof['label']} -> {len(elig_list)} eligible: {', '.join(elig_list)}")

    # 4. Partial profile -> 'potentially_eligible' with missing fields
    with app.test_client() as c:
        c.post("/api/profile", json={"state": "Maharashtra", "gender": "Female"})
        disc = c.get("/api/schemes").get_json()
        ladki = next(s for s in disc["schemes"] if s["slug"] == "mh-ladki-bahin")
        assert ladki["overall_status"] == "potentially_eligible", ladki
        assert "age" in ladki["missing_fields"] and "annual_income" in ladki["missing_fields"]
        print(f"[PASS] Partial profile correctly flagged missing fields: {ladki['missing_fields']}")

    # 5. Document dependency planner + Readiness score boost + Tracker history
    with app.test_client() as c:
        c.post("/api/profile", json=SAMPLE_PROFILES[0]["data"])
        schemes = c.get("/api/schemes").get_json()["schemes"]
        ladki = next(s for s in schemes if s["slug"] == "mh-ladki-bahin")
        detail_before = c.get(f"/api/schemes/{ladki['scheme_id']}").get_json()
        score_before = detail_before["readiness"]["readiness_score"]

        nodes = detail_before["documents"]["nodes"]
        # Ensure Birth/Ration prerequisite comes before Income/Self-Declaration
        codes = [n["doc_code"] for n in nodes]
        if "ration_card" in codes and "income_certificate" in codes:
            assert codes.index("ration_card") < codes.index("income_certificate"), codes

        # Mark first 2 docs ready
        for n in nodes[:2]:
            st = c.post("/api/documents/status", json={"document_id": n["id"], "status": "ready"})
            assert st.status_code == 200
        detail_after = c.get(f"/api/schemes/{ladki['scheme_id']}").get_json()
        score_after = detail_after["readiness"]["readiness_score"]
        assert score_after > score_before, f"{score_after} should beat {score_before}"
        print(f"[PASS] Dependency order valid & readiness boosted: {score_before}% -> {score_after}%")

        # Application tracker lifecycle
        assert c.post("/api/applications", json={"scheme_id": ladki["scheme_id"], "status": "Preparing", "reference_note": "Docs started"}).status_code == 200
        assert c.post("/api/applications", json={"scheme_id": ladki["scheme_id"], "status": "Submitted", "reference_note": "Submitted via portal"}).status_code == 200
        apps = c.get("/api/applications").get_json()["applications"]
        assert len(apps) == 1 and apps[0]["status"] == "Submitted" and len(apps[0]["history"]) == 2
        print("[PASS] Manual Application Tracker status transitions & audit history verified.")

    # 6. Admin auth & CRUD
    with app.test_client() as c:
        assert c.get("/api/admin/catalog").status_code == 401
        bad = c.post("/api/admin/login", json={"username": "admin", "password": "wrong"})
        assert bad.status_code == 401
        ok = c.post("/api/admin/login", json={"username": os.environ["ADMIN_USERNAME"], "password": os.environ["ADMIN_PASSWORD"]})
        assert ok.status_code == 200
        cat = c.get("/api/admin/catalog").get_json()
        assert len(cat["schemes"]) == 10
        rule_res = c.post("/api/admin/rules", json={
            "scheme_id": 1, "rule_code": "test_temp_rule", "field_name": "age",
            "operator": "lte", "value": 99, "explanation_en": "Test rule"
        })
        assert rule_res.status_code == 201
        rid = rule_res.get_json()["rule_id"]
        assert c.delete(f"/api/admin/rules/{rid}").status_code == 200
        print("[PASS] Admin auth protection & rule CRUD verified.")

    print("\nALL PHASE 2 TESTS PASSED!")


if __name__ == "__main__":
    run_tests()
