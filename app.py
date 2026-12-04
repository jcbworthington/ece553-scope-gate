"""WSGI callable for Azure App Service default Flask detection (app:app)."""

from scopegate.web import create_app

app = create_app()
