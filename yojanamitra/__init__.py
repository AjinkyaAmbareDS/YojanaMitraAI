"""YojanaMitra AI — Flask Application Factory."""
import logging
from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException

from config import Config
from yojanamitra.db import DatabaseConfigError, DatabaseUnavailableError
from yojanamitra.routes_api import api_bp
from yojanamitra.routes_pages import pages_bp

logger = logging.getLogger(__name__)


def _is_api_request() -> bool:
    return request.path.startswith("/api/")


def create_app():
    # Static assets live in ../public and are mounted at root ("") so local URLs
    # (/css/style.css, /js/app.js, /i18n/en.json) match Vercel's public/ CDN paths.
    app = Flask(
        __name__,
        template_folder="../templates",
        static_folder="../public",
        static_url_path="",
    )
    app.config.from_object(Config)
    app.register_blueprint(api_bp)
    app.register_blueprint(pages_bp)

    @app.before_request
    def _ensure_secret_key_for_api():
        # Allow /api/health and static/page routes to respond even if SECRET_KEY isn't set yet
        if request.path.startswith("/api/") and request.path != "/api/health":
            if not app.config.get("SECRET_KEY"):
                return jsonify({
                    "ok": False,
                    "error_code": "missing_secret_key",
                    "error": "Server configuration error: SECRET_KEY environment variable is not set.",
                }), 500

    @app.errorhandler(DatabaseConfigError)
    def handle_db_config_error(exc):
        logger.error("Database config error [%s]: %s", exc.error_code, exc)
        if _is_api_request():
            return jsonify({
                "ok": False,
                "error_code": exc.error_code,
                "error": str(exc),
            }), 503
        return f"Service configuration error ({exc.error_code}). Check /api/health.", 503

    @app.errorhandler(DatabaseUnavailableError)
    def handle_db_unavailable_error(exc):
        logger.error("Database unavailable [%s]: %s", exc.error_code, exc)
        if _is_api_request():
            return jsonify({
                "ok": False,
                "error_code": exc.error_code,
                "error": str(exc),
            }), 503
        return f"Database unavailable ({exc.error_code}). Check /api/health.", 503

    @app.errorhandler(HTTPException)
    def handle_http_exception(exc):
        if _is_api_request():
            return jsonify({
                "ok": False,
                "error_code": f"http_{exc.code}",
                "error": exc.description or exc.name,
            }), exc.code
        return exc

    @app.errorhandler(Exception)
    def handle_unexpected_exception(exc):
        logger.exception("Unhandled exception on %s", request.path)
        if _is_api_request():
            return jsonify({
                "ok": False,
                "error_code": "internal_error",
                "error": "An unexpected server error occurred. Please check /api/health and server logs.",
            }), 500
        return "Internal server error. Please check /api/health.", 500

    return app

