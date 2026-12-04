"""WSGI entry for Azure leftovers (`python app.py` or `gunicorn app:app`).

Do not call create_app() at import. Oryx/App Service often runs `python app.py`,
which used to construct the Flask app and exit, so nginx returned 502.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


class _LazyApp:
    def __init__(self):
        self._app = None

    def _load(self):
        if self._app is None:
            from scopegate.web import create_app

            self._app = create_app()
        return self._app

    def __call__(self, environ, start_response):
        return self._load()(environ, start_response)


app = _LazyApp()


if __name__ == "__main__":
    os.chdir(ROOT)
    existing = os.environ.get("PYTHONPATH", "")
    os.environ["PYTHONPATH"] = str(ROOT) if not existing else f"{ROOT}:{existing}"
    port = os.environ.get("PORT") or os.environ.get("WEBSITES_PORT") or "8000"
    os.execv(
        sys.executable,
        [
            sys.executable,
            "-m",
            "gunicorn",
            "--chdir",
            str(ROOT),
            "--bind",
            f"0.0.0.0:{port}",
            "--timeout",
            "600",
            "scopegate.web:create_app()",
        ],
    )
