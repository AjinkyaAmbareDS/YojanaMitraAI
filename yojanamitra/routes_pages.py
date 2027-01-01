"""Page routes Blueprint for YojanaMitra AI."""
from flask import Blueprint, render_template, session, request
from yojanamitra.i18n import normalize_lang

pages_bp = Blueprint("pages", __name__)


def _lang():
    q = request.args.get("lang")
    if q:
        session["lang"] = normalize_lang(q)
    return normalize_lang(session.get("lang") or "en")


@pages_bp.context_processor
def inject_globals():
    return {
        "current_lang": _lang(),
        "has_profile": bool(session.get("profile_token")),
    }


@pages_bp.get("/")
def landing():
    return render_template("index.html", active_page="home")


@pages_bp.get("/profile")
def profile_wizard():
    return render_template("profile.html", active_page="profile")


@pages_bp.get("/schemes")
def schemes_discovery():
    return render_template("schemes.html", active_page="schemes")


@pages_bp.get("/schemes/<int:scheme_id>")
def scheme_detail(scheme_id: int):
    return render_template("scheme_detail.html", active_page="schemes", scheme_id=scheme_id)


@pages_bp.get("/documents")
def documents_planner():
    return render_template("documents.html", active_page="documents")


@pages_bp.get("/readiness")
def readiness_page():
    return render_template("readiness.html", active_page="readiness")


@pages_bp.get("/tracker")
def tracker_page():
    return render_template("tracker.html", active_page="tracker")


@pages_bp.get("/admin")
def admin_page():
    return render_template("admin.html", active_page="admin")
