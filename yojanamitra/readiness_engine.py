"""Document dependency planner (DAG topological ordering) and Application Readiness engine."""
from collections import defaultdict, deque
from yojanamitra.i18n import normalize_lang, pick_localized

FIELD_LABELS = {
    "age": {"en": "Age", "hi": "आयु", "mr": "वय"},
    "gender": {"en": "Gender", "hi": "लिंग", "mr": "लिंग"},
    "state": {"en": "State / Domicile", "hi": "राज्य / निवास", "mr": "राज्य / अधिवास"},
    "category": {"en": "Social Category", "hi": "सामाजिक श्रेणी", "mr": "सामाजिक प्रवर्ग"},
    "annual_income": {"en": "Annual Family Income", "hi": "वार्षिक पारिवारिक आय", "mr": "वार्षिक कौटुंबिक उत्पन्न"},
    "occupation": {"en": "Occupation", "hi": "व्यवसाय", "mr": "व्यवसाय"},
    "education": {"en": "Education Level", "hi": "शिक्षा स्तर", "mr": "शैक्षणिक पातळी"},
    "disability_status": {"en": "Disability Status", "hi": "दिव्यांगता स्थिति", "mr": "दिव्यांगत्व स्थिती"},
    "owns_cultivable_land": {"en": "Cultivable Land Ownership", "hi": "कृषि भूमि स्वामित्व", "mr": "शेती जमीन मालकी"},
    "has_pucca_house": {"en": "Pucca House Ownership", "hi": "पक्का मकान स्वामित्व", "mr": "पक्के घर मालकी"},
    "is_income_tax_payer": {"en": "Family Income Tax Status", "hi": "आयकर भुगतान स्थिति", "mr": "आयकर स्थिती"},
    "is_govt_employee": {"en": "Govt Employee Status", "hi": "सरकारी कर्मचारी स्थिति", "mr": "शासकीय कर्मचारी स्थिती"},
    "is_artisan_trade": {"en": "Traditional Artisan Trade", "hi": "पारंपरिक कारीगर व्यवसाय", "mr": "पारंपरिक कारागीर व्यवसाय"},
    "cap_admission": {"en": "CAP Round Admission", "hi": "CAP राउंड प्रवेश", "mr": "CAP फेरी प्रवेश"},
    "class12_above_80_pct": {"en": "Class 12 Above 80th Percentile", "hi": "12वीं में 80वें पर्सेंटाइल से ऊपर", "mr": "१२ वीमध्ये ८० पर्सेंटाईलपेक्षा जास्त"},
}


def field_label(field_name: str, lang: str = "en") -> str:
    code = normalize_lang(lang)
    entry = FIELD_LABELS.get(field_name)
    return entry.get(code, entry["en"]) if entry else field_name.replace("_", " ").title()


def build_dependency_plan(docs: list[dict], doc_status_map: dict[int, str], lang: str = "en") -> dict:
    """Sort documents topologically so foundation prerequisites always appear first."""
    lang = normalize_lang(lang)
    by_id = {d["id"]: d for d in docs}
    children = defaultdict(list)
    indegree = {d["id"]: 0 for d in docs}

    for d in docs:
        dep_id = d.get("depends_on_doc_id")
        if dep_id and dep_id in by_id:
            children[dep_id].append(d["id"])
            indegree[d["id"]] += 1

    # Kahn's topological sort prioritizing prep_tier then estimated_days desc
    queue = deque(
        sorted(
            [did for did, deg in indegree.items() if deg == 0],
            key=lambda x: (by_id[x].get("prep_tier", 1), -by_id[x].get("estimated_days", 0)),
        )
    )
    ordered_ids = []
    depth_map = {}

    while queue:
        curr = queue.popleft()
        ordered_ids.append(curr)
        dep_id = by_id[curr].get("depends_on_doc_id")
        depth_map[curr] = (depth_map[dep_id] + 1) if (dep_id and dep_id in depth_map) else 0
        for nxt in sorted(children[curr], key=lambda x: (by_id[x].get("prep_tier", 1), x)):
            indegree[nxt] -= 1
            if indegree[nxt] == 0:
                queue.append(nxt)

    # Append any stragglers defensively
    for d in docs:
        if d["id"] not in ordered_ids:
            ordered_ids.append(d["id"])
            depth_map[d["id"]] = max(0, d.get("prep_tier", 1) - 1)

    nodes = []
    edges = []
    for step_idx, did in enumerate(ordered_ids, start=1):
        d = by_id[did]
        dep_id = d.get("depends_on_doc_id")
        parent_in_scope = dep_id in by_id if dep_id else False
        status = doc_status_map.get(did, "not_started")
        parent_ready = (doc_status_map.get(dep_id, "not_started") == "ready") if parent_in_scope else True

        nodes.append({
            "id": did,
            "doc_code": d["doc_code"],
            "step_order": step_idx,
            "name": pick_localized(d, "name", lang),
            "description": pick_localized(d, "description", lang),
            "issuing_authority": pick_localized(d, "issuing_authority", lang),
            "estimated_days": int(d.get("estimated_days", 5)),
            "prep_tier": int(d.get("prep_tier", 1)),
            "depth": depth_map.get(did, 0),
            "depends_on_doc_id": dep_id if parent_in_scope else None,
            "depends_on_name": pick_localized(by_id[dep_id], "name", lang) if parent_in_scope else None,
            "is_required": bool(d.get("is_required", 1)),
            "scheme_note": pick_localized(d, "note", lang) if d.get("note_en") else None,
            "portal_url": d.get("portal_url"),
            "is_sensitive_id_note": d.get("is_sensitive_id_note"),
            "status": status,
            "blocked_by_prereq": parent_in_scope and not parent_ready and status != "ready",
        })
        if parent_in_scope:
            edges.append({"from": dep_id, "to": did})

    total_est_days = sum(n["estimated_days"] for n in nodes if n["status"] != "ready")
    ready_count = sum(1 for n in nodes if n["status"] == "ready")

    return {
        "nodes": nodes,
        "edges": edges,
        "total_docs": len(nodes),
        "ready_count": ready_count,
        "remaining_estimated_days": total_est_days,
    }


def compute_readiness(eval_result: dict, dep_plan: dict, lang: str = "en") -> dict:
    """Compute transparent 0–100% Application Readiness score, issues, and next steps."""
    lang = normalize_lang(lang)
    rule_match_pct = eval_result["match_pct"]

    req_docs = [n for n in dep_plan["nodes"] if n["is_required"]]
    if req_docs:
        doc_points = 0.0
        for d in req_docs:
            if d["status"] == "ready":
                doc_points += 1.0
            elif d["status"] == "in_progress":
                doc_points += 0.45
        doc_score = (doc_points / len(req_docs)) * 100
    else:
        doc_score = 100.0

    # Weighted readiness: 55% eligibility rule completeness + 45% required docs readiness
    if eval_result["overall_status"] == "not_eligible":
        readiness_score = min(40, round(0.45 * rule_match_pct + 0.55 * doc_score * 0.4))
    else:
        readiness_score = round(0.55 * rule_match_pct + 0.45 * doc_score)

    missing_info = [
        {"field": f, "label": field_label(f, lang)}
        for f in eval_result.get("missing_fields", [])
    ]
    incomplete_docs = [
        {
            "id": n["id"],
            "name": n["name"],
            "status": n["status"],
            "is_required": n["is_required"],
            "estimated_days": n["estimated_days"],
            "blocked_by": n["depends_on_name"] if n["blocked_by_prereq"] else None,
        }
        for n in dep_plan["nodes"]
        if n["status"] != "ready"
    ]

    issues = []
    if eval_result["overall_status"] == "not_eligible":
        failed = [r["explanation"] for r in eval_result["rules"] if r["status"] == "not_met"]
        for msg in failed:
            issues.append({"severity": "high", "message": msg})
    if eval_result.get("verification_status") in ("partial", "unverified"):
        issues.append({
            "severity": "medium",
            "message": eval_result.get("verification_note") or "Some rules require final verification on the official portal.",
        })
    blocked_docs = [n for n in dep_plan["nodes"] if n["blocked_by_prereq"]]
    if blocked_docs:
        first = blocked_docs[0]
        issues.append({
            "severity": "medium",
            "message": f"'{first['name']}' depends on '{first['depends_on_name']}' — prepare the prerequisite first.",
        })

    # Prioritized next steps
    next_steps = []
    if missing_info:
        next_steps.append({
            "step": len(next_steps) + 1,
            "action": f"Complete missing profile details: {', '.join(m['label'] for m in missing_info)}.",
            "link": "/profile",
        })
    startable_docs = [n for n in dep_plan["nodes"] if n["status"] != "ready" and not n["blocked_by_prereq"]]
    for d in startable_docs[:3]:
        next_steps.append({
            "step": len(next_steps) + 1,
            "action": f"Prepare '{d['name']}' from {d['issuing_authority']} (~{d['estimated_days']} days).",
            "link": f"/documents?scheme_id={eval_result['scheme_id']}",
        })
    if eval_result["overall_status"] == "eligible" and not any(d["is_required"] and d["status"] != "ready" for d in dep_plan["nodes"]):
        next_steps.append({
            "step": len(next_steps) + 1,
            "action": f"All rules & required docs look ready! Apply on the official portal ({eval_result['apply_url']}) and update your tracker.",
            "link": eval_result["apply_url"],
            "external": True,
        })
    if not next_steps:
        next_steps.append({
            "step": 1,
            "action": "Review the official scheme guidelines and check other matched schemes in Discovery.",
            "link": "/schemes",
        })

    return {
        "scheme_id": eval_result["scheme_id"],
        "scheme_title": eval_result["title"],
        "level": eval_result["level"],
        "category_tag": eval_result["category_tag"],
        "overall_status": eval_result["overall_status"],
        "readiness_score": readiness_score,
        "rule_match_pct": rule_match_pct,
        "doc_readiness_pct": round(doc_score),
        "missing_info": missing_info,
        "incomplete_docs": incomplete_docs,
        "potential_issues": issues,
        "next_steps": next_steps,
        "source_url": eval_result["source_url"],
        "last_checked_date": eval_result["last_checked_date"],
        "verification_status": eval_result["verification_status"],
    }
