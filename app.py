"""Vercel & WSGI entry point for YojanaMitra AI.

Exposes the Flask application instance named `app` at module level.
"""
from yojanamitra import create_app

app = create_app()
