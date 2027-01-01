"""YojanaMitra AI — Flask Application Factory."""
from flask import Flask
from config import Config
from app.routes_api import api_bp
from app.routes_pages import pages_bp


def create_app():
    app = Flask(
        __name__,
        template_folder="../templates",
        static_folder="../static",
    )
    app.config.from_object(Config)
    app.register_blueprint(api_bp)
    app.register_blueprint(pages_bp)
    return app
