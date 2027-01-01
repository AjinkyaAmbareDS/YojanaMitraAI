"""Input validation and strict privacy guardrails for YojanaMitra AI."""
import re
from config import Config

ALLOWED_GENDERS = {"Male", "Female", "Other"}
ALLOWED_CATEGORIES = {"General", "OBC", "SC", "ST", "VJNT", "SBC", "SEBC", "EWS"}
ALLOWED_YES_NO = {"Yes", "No"}
ALLOWED_APP_STATUSES = ("Preparing", "Submitted", "Under Review", "Approved", "Rejected")

INDIAN_STATES = [
    "Maharashtra", "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar",
    "Chhattisgarh", "Goa", "Gujarat", "Haryana", "Himachal Pradesh",
    "Jharkhand", "Karnataka", "Kerala", "Madhya Pradesh", "Manipur",
    "Meghalaya", "Mizoram", "Nagaland", "Odisha", "Punjab",
    "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana", "Tripura",
    "Uttar Pradesh", "Uttarakhand", "West Bengal",
    "Delhi (NCT)", "Jammu & Kashmir", "Ladakh", "Chandigarh", "Puducherry",
]

OCCUPATIONS = [
    "Student", "Farmer", "Homemaker", "Artisan / Craftsperson",
    "Salaried (Private)", "Salaried (Govt)", "Self-Employed / Business",
    "Daily Wage Worker", "Unemployed", "Retired / Senior",
]

EDUCATION_LEVELS = [
    "Below Class 10", "Class 10", "Class 11-12", "ITI / Diploma",
    "Undergraduate", "Postgraduate", "No Formal Schooling",
]

# Detect accidental 12-digit Aadhaar-like numbers or 11+ char IFSC-like strings in free text
_AADHAAR_PATTERN = re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b")
_IFSC_PATTERN = re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b", re.IGNORECASE)


def check_no_sensitive_data(payload: dict):
    """Reject payloads containing Aadhaar, bank account, IFSC, or PAN keys/patterns."""
    if not isinstance(payload, dict):
        return None
    for key, val in payload.items():
        norm_key = str(key).strip().lower().replace("-", "_").replace(" ", "_")
        if norm_key in Config.FORBIDDEN_SENSITIVE_KEYS or (
            "aadhaar" in norm_key or "aadhar" in norm_key or "bank_acc" in norm_key
            or "account_num" in norm_key or "ifsc" in norm_key
        ):
            return (
                "Privacy protection: YojanaMitra AI never accepts or stores "
                "Aadhaar numbers, bank account numbers, IFSC codes, or PAN numbers."
            )
        if isinstance(val, str) and key in {"display_name", "reference_note", "note"}:
            if _AADHAAR_PATTERN.search(val):
                return (
                    "Privacy protection: It looks like a 12-digit ID/Aadhaar-like number was entered. "
                    "Please remove it before saving."
                )
            if _IFSC_PATTERN.search(val):
                return (
                    "Privacy protection: It looks like a bank IFSC code was entered. "
                    "Please remove it before saving."
                )
    return None


def _clean_yes_no(val):
    if val in (None, ""):
        return None
    s = str(val).strip().lower()
    if s in {"yes", "true", "1", "y"}:
        return "Yes"
    if s in {"no", "false", "0", "n"}:
        return "No"
    return None


def sanitize_profile_payload(payload: dict):
    """Validate and normalize a citizen profile payload. Returns (data, error)."""
    privacy_err = check_no_sensitive_data(payload)
    if privacy_err:
        return None, privacy_err

    cleaned = {}
    name = str(payload.get("display_name") or "Citizen Profile").strip()[:120]
    cleaned["display_name"] = name or "Citizen Profile"

    # Age
    age = payload.get("age")
    if age not in (None, ""):
        try:
            age_int = int(age)
        except (TypeError, ValueError):
            return None, "Age must be a valid whole number."
        if age_int < 0 or age_int > 120:
            return None, "Age must be between 0 and 120."
        cleaned["age"] = age_int
    else:
        cleaned["age"] = None

    # Annual income
    inc = payload.get("annual_income")
    if inc not in (None, ""):
        try:
            inc_int = int(float(str(inc).replace(",", "").strip()))
        except (TypeError, ValueError):
            return None, "Annual income must be a valid amount in INR."
        if inc_int < 0 or inc_int > 100_000_000:
            return None, "Annual income must be a realistic non-negative amount."
        cleaned["annual_income"] = inc_int
    else:
        cleaned["annual_income"] = None

    gender = payload.get("gender")
    cleaned["gender"] = gender if gender in ALLOWED_GENDERS else None

    state = str(payload.get("state") or "").strip()[:80]
    cleaned["state"] = state or None

    cat = payload.get("category")
    cleaned["category"] = cat if cat in ALLOWED_CATEGORIES else None

    occ = str(payload.get("occupation") or "").strip()[:80]
    cleaned["occupation"] = occ or None

    edu = str(payload.get("education") or "").strip()[:80]
    cleaned["education"] = edu or None

    for yn_field in (
        "disability_status",
        "owns_cultivable_land",
        "has_pucca_house",
        "is_income_tax_payer",
        "is_govt_employee",
        "is_artisan_trade",
        "cap_admission",
        "class12_above_80_pct",
    ):
        cleaned[yn_field] = _clean_yes_no(payload.get(yn_field))

    lang = str(payload.get("preferred_lang") or "en").strip().lower()
    cleaned["preferred_lang"] = lang if lang in Config.SUPPORTED_LANGUAGES else "en"

    return cleaned, None
