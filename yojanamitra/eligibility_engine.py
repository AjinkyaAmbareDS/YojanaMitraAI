"""Deterministic Rule-Based Eligibility Engine for YojanaMitra AI.

IMPORTANT: Eligibility is ALWAYS evaluated mathematically from rules stored in the
database. AI never guesses or overrides eligibility decisions. Final eligibility
is always decided by the concerned government department.
"""
import json
from yojanamitra.i18n import normalize_lang, pick_localized


def _is_missing(val) -> bool:
    return val is None or (isinstance(val, str) and val.strip() == "")


def _to_bool(val):
    if isinstance(val, bool):
        return val
    if isinstance(val, str):
        s = val.strip().lower()
        if s in {"yes", "true", "1"}:
            return True
        if s in {"no", "false", "0"}:
            return False
    if isinstance(val, (int, float)):
        return bool(val)
    return None


def _compare_scalar(actual, operator: str, expected) -> str:
    if _is_missing(actual):
        return "missing"

    if operator == "eq":
        return "met" if str(actual).strip().lower() == str(expected).strip().lower() else "not_met"

    if operator == "neq":
        return "met" if str(actual).strip().lower() != str(expected).strip().lower() else "not_met"

    if operator == "in":
        items = [str(x).strip().lower() for x in (expected if isinstance(expected, list) else [expected])]
        return "met" if str(actual).strip().lower() in items else "not_met"

    if operator == "not_in":
        items = [str(x).strip().lower() for x in (expected if isinstance(expected, list) else [expected])]
        return "met" if str(actual).strip().lower() not in items else "not_met"

    if operator == "lte":
        try:
            return "met" if float(actual) <= float(expected) else "not_met"
        except (TypeError, ValueError):
            return "missing"

    if operator == "gte":
        try:
            return "met" if float(actual) >= float(expected) else "not_met"
        except (TypeError, ValueError):
            return "missing"

    if operator == "between":
        try:
            lo, hi = float(expected[0]), float(expected[1])
            return "met" if lo <= float(actual) <= hi else "not_met"
        except (TypeError, ValueError, IndexError):
            return "missing"

    if operator == "is_true":
        b = _to_bool(actual)
        if b is None:
            return "missing"
        return "met" if b is True else "not_met"

    if operator == "is_false":
        b = _to_bool(actual)
        if b is None:
            return "missing"
        return "met" if b is False else "not_met"

    return "missing"


def evaluate_rule(rule: dict, profile: dict, lang: str = "en") -> dict:
    """Evaluate a single DB rule against a citizen profile."""
    lang = normalize_lang(lang)
    field_name = rule["field_name"]
    operator = rule["operator"]
    raw_val = rule["rule_value_json"]
    try:
        expected = json.loads(raw_val) if isinstance(raw_val, str) else raw_val
    except json.JSONDecodeError:
        expected = raw_val

    actual = profile.get(field_name) if profile else None
    detail_note = None
    missing_fields = []

    if operator == "conditional_lte":
        # Example: Sanjay Gandhi Niradhar — ₹50,000 cap if disability_status == 'Yes', else ₹21,000
        cond_field = expected.get("condition_field")
        cond_value = expected.get("condition_value")
        cond_actual = profile.get(cond_field) if profile else None

        if _is_missing(actual):
            status = "missing"
            missing_fields.append(field_name)
        elif _is_missing(cond_actual):
            status = "missing"
            missing_fields.append(cond_field)
        else:
            is_cond_true = str(cond_actual).strip().lower() == str(cond_value).strip().lower()
            cap = float(expected["when_true_lte"] if is_cond_true else expected["when_false_lte"])
            status = "met" if float(actual) <= cap else "not_met"
            detail_note = f"Applied cap: ₹{int(cap):,}/year ({'PwD slab' if is_cond_true else 'General slab'})"

    elif operator == "any_of_bypass":
        # Example: PM-JAY — age >= 70 bypasses income check universally
        b_field = expected.get("bypass_field")
        b_op = expected.get("bypass_operator", "gte")
        b_val = expected.get("bypass_value")
        b_actual = profile.get(b_field) if profile else None
        bypass_res = _compare_scalar(b_actual, b_op, b_val)

        if bypass_res == "met":
            status = "met"
            detail_note = "Universal 70+ senior citizen cover applies (no income limit)."
        else:
            fb_op = expected.get("fallback_operator", "lte")
            fb_val = expected.get("fallback_value")
            fb_res = _compare_scalar(actual, fb_op, fb_val)
            if bypass_res == "missing" and fb_res != "met":
                status = "missing"
                missing_fields.extend([f for f in (b_field, field_name) if _is_missing(profile.get(f) if profile else None)])
            elif fb_res == "missing":
                status = "missing"
                missing_fields.append(field_name)
            else:
                status = fb_res
                detail_note = f"Under 70 screening threshold: ₹{int(float(fb_val)):,}/year (verify SECC status on portal)."
    else:
        status = _compare_scalar(actual, operator, expected)
        if status == "missing":
            missing_fields.append(field_name)

    explanation = pick_localized(rule, "explanation", lang)
    if status == "missing":
        missing_hint = pick_localized(rule, "missing_hint", lang)
    else:
        missing_hint = ""

    return {
        "rule_id": rule["id"],
        "rule_code": rule["rule_code"],
        "field_name": field_name,
        "operator": operator,
        "is_mandatory": bool(rule["is_mandatory"]),
        "weight": int(rule.get("weight", 10)),
        "status": status,  # 'met' | 'not_met' | 'missing'
        "actual_value": actual,
        "explanation": explanation,
        "missing_hint": missing_hint,
        "missing_fields": list(dict.fromkeys(missing_fields)),
        "detail_note": detail_note,
    }


def evaluate_scheme(scheme: dict, rules: list[dict], profile: dict | None, lang: str = "en") -> dict:
    """Evaluate all rules of a scheme deterministically and return explainable output."""
    lang = normalize_lang(lang)
    profile = profile or {}
    sorted_rules = sorted(rules, key=lambda r: (r.get("display_order", 1), r.get("id", 0)))
    rule_results = [evaluate_rule(r, profile, lang) for r in sorted_rules]

    met_count = sum(1 for r in rule_results if r["status"] == "met")
    not_met_count = sum(1 for r in rule_results if r["status"] == "not_met")
    missing_count = sum(1 for r in rule_results if r["status"] == "missing")
    total_rules = len(rule_results)

    mandatory_not_met = any(r["is_mandatory"] and r["status"] == "not_met" for r in rule_results)
    mandatory_missing = any(r["is_mandatory"] and r["status"] == "missing" for r in rule_results)

    total_weight = sum(r["weight"] for r in rule_results) or 1
    met_weight = sum(r["weight"] for r in rule_results if r["status"] == "met")
    match_pct = round((met_weight / total_weight) * 100)

    if total_rules == 0:
        overall_status = "potentially_eligible"
    elif mandatory_not_met:
        overall_status = "not_eligible"
    elif mandatory_missing:
        overall_status = "potentially_eligible"
    else:
        overall_status = "eligible"

    missing_fields = []
    for r in rule_results:
        for f in r["missing_fields"]:
            if f not in missing_fields:
                missing_fields.append(f)

    # Sort priority rank for Discovery view
    rank_map = {"eligible": 0, "potentially_eligible": 1, "not_eligible": 2}

    return {
        "scheme_id": scheme["id"],
        "slug": scheme["slug"],
        "level": scheme["level"],
        "state_scope": scheme["state_scope"],
        "category_tag": scheme["category_tag"],
        "title": pick_localized(scheme, "title", lang),
        "title_en": scheme["title_en"],
        "ministry": pick_localized(scheme, "ministry", lang),
        "summary": pick_localized(scheme, "summary", lang),
        "benefit": pick_localized(scheme, "benefit", lang),
        "apply_mode": scheme["apply_mode"],
        "apply_url": scheme["apply_url"],
        "source_url": scheme["source_url"],
        "last_checked_date": str(scheme["last_checked_date"]),
        "verification_status": scheme["verification_status"],
        "verification_note": pick_localized(scheme, "verification_note", lang),
        "overall_status": overall_status,
        "sort_rank": rank_map[overall_status],
        "match_pct": match_pct,
        "counts": {
            "total": total_rules,
            "met": met_count,
            "not_met": not_met_count,
            "missing": missing_count,
        },
        "missing_fields": missing_fields,
        "rules": rule_results,
    }
