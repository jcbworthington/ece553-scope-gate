"""WSGI entry for Azure leftovers (`python app.py` or `gunicorn app:app`).

Do not call create_app() at import. If create_app still fails, serve /health
so nginx is not left without a WSGI app.
"""

from __future__ import annotations

import os
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def _health_stub(exc: BaseException):
    from flask import Flask, jsonify
    from werkzeug.exceptions import HTTPException

    stub = Flask("scopegate-health")
    stub.config["PROPAGATE_EXCEPTIONS"] = False
    message = "".join(traceback.format_exception(exc))

    @stub.route("/health", methods=["GET"])
    def health():
        payload = {"ok": True}
        if os.environ.get("APP_DEBUG", "").strip().lower() in {"1", "true", "yes", "on"}:
            payload["boot_error"] = message
        try:
            return jsonify(payload)
        except Exception:
            return ('{"ok":true}', 200, {"Content-Type": "application/json"})

    @stub.errorhandler(Exception)
    def unhandled(error):
        if isinstance(error, HTTPException):
            return error
        if os.environ.get("APP_DEBUG", "").strip().lower() in {"1", "true", "yes", "on"}:
            return stub.response_class(message, status=500, mimetype="text/plain")
        return stub.response_class("Internal Server Error", status=500, mimetype="text/plain")

    return stub


class _LazyApp:
    def __init__(self):
        self._app = None

    def _load(self):
        if self._app is None:
            try:
                from scopegate.web import create_app

                self._app = create_app()
            except Exception as exc:
                self._app = _health_stub(exc)
        return self._app

    def __call__(self, environ, start_response):
        return self._load()(environ, start_response)


app = _LazyApp()


def _gunicorn_bin() -> str:
    home = Path(os.environ.get("HOME", "/home"))
    for path in (
        Path("/antenv/bin/gunicorn"),
        home / "antenv/bin/gunicorn",
        ROOT / "antenv/bin/gunicorn",
        Path("/home/web_sierra/antenv/bin/gunicorn"),
        Path("/home/web_sierra/wwwroot/antenv/bin/gunicorn"),
    ):
        if path.is_file() and os.access(path, os.X_OK):
            return str(path)
    import shutil

    found = shutil.which("gunicorn")
    if found:
        return found
    raise FileNotFoundError("gunicorn not found after looking in antenv")


if __name__ == "__main__":
    os.chdir(ROOT)
    existing = os.environ.get("PYTHONPATH", "")
    os.environ["PYTHONPATH"] = str(ROOT) if not existing else f"{ROOT}:{existing}"
    port = os.environ.get("PORT") or os.environ.get("WEBSITES_PORT") or "8000"
    gunicorn = _gunicorn_bin()
    os.execv(
        gunicorn,
        [
            gunicorn,
            "--chdir",
            str(ROOT),
            "--bind",
            f"0.0.0.0:{port}",
            "--timeout",
            "600",
            "--access-logfile",
            "-",
            "--error-logfile",
            "-",
            "--capture-output",
            "app:app",
        ],
    )
