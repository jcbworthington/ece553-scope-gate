"""Local client and developer pages.

The dropdown value is the only project folder passed to judge_request.
A missing API key surfaces as PromptError and does not become a decision.

Heavy Azure/OpenAI imports stay inside request handlers so /health can load
even when those packages or seed folders fail.
"""

from __future__ import annotations

import os
import traceback
import uuid
from pathlib import Path

from flask import Flask, jsonify, redirect, render_template, request, send_from_directory, url_for
from werkzeug.exceptions import HTTPException

from scopegate.model import Outcome, RecordError, affects_current_date
from scopegate.prompt import PromptError, judge_request

DEBUG_ENV = "APP_DEBUG"
SECRET_ENVS = ("AZURE_STORAGE_CONNECTION_STRING", "API_KEY_MF_AZURE_OPENAI")
MAX_UPLOAD_BYTES = 100_000
STATUS_LABELS = {
    "received": "Received",
    "in_review": "In review",
    "decided": "Decided",
}
REQUIREMENT_STATUS_LABELS = {
    "not_started": "Not started",
    "in_progress": "In progress",
    "done": "Done",
}
OUTCOME_LABELS = {
    "same_need": "Same need",
    "new_feature": "New feature",
    "need_changed": "Need changed",
    "rejected": "Rejected",
    "not_clear": "Not clear",
}


def _debug_enabled() -> bool:
    return os.environ.get(DEBUG_ENV, "").strip().lower() in {"1", "true", "yes", "on"}


def _redact(text: str) -> str:
    redacted = text
    for key in SECRET_ENVS:
        value = os.environ.get(key, "")
        if value:
            redacted = redacted.replace(value, f"[{key}]")
    return redacted


def _debug_body(exc: BaseException) -> str:
    return _redact("".join(traceback.format_exception(exc)))


def create_app(
    seed_root: Path | None = None,
    working_root: Path | None = None,
    *,
    connection_string: str | None = None,
    blob_client=None,
    cache_root: Path | None = None,
) -> Flask:
    package = Path(__file__).resolve().parent
    app = Flask(
        __name__,
        template_folder=str(package / "templates"),
        static_folder=str(package / "static"),
    )
    app.config["PROPAGATE_EXCEPTIONS"] = False
    if connection_string is None:
        connection_string = os.environ.get("AZURE_STORAGE_CONNECTION_STRING", "")
    app.config["WORKSPACE"] = None
    app.config["WS_SEED"] = seed_root
    app.config["WS_WORKING"] = working_root
    app.config["WS_CONNECTION"] = connection_string
    app.config["WS_BLOB_CLIENT"] = blob_client
    app.config["WS_CACHE"] = cache_root
    app.config["BOOT_ERROR"] = None

    @app.route("/health", methods=["GET"])
    def health():
        payload = {"ok": True}
        if _debug_enabled() and app.config.get("BOOT_ERROR"):
            payload["boot_error"] = app.config["BOOT_ERROR"]
        try:
            return jsonify(payload)
        except Exception:
            return ('{"ok":true}', 200, {"Content-Type": "application/json"})

    @app.route("/favicon.ico")
    def favicon():
        return send_from_directory(
            app.static_folder, "favicon.svg", mimetype="image/svg+xml"
        )

    @app.errorhandler(Exception)
    def unhandled(exc):
        if isinstance(exc, HTTPException):
            return exc
        if _debug_enabled():
            return app.response_class(_debug_body(exc), status=500, mimetype="text/plain")
        return app.response_class("Internal Server Error", status=500, mimetype="text/plain")

    def workspace():
        store = app.config["WORKSPACE"]
        if store is not None:
            return store
        from scopegate.blobs import workspace_from_env
        from scopegate.seed import locate_seed_root
        from scopegate.working import default_working_root

        store = workspace_from_env(
            app.config["WS_SEED"] or locate_seed_root(),
            app.config["WS_WORKING"] or default_working_root(),
            connection_string=app.config["WS_CONNECTION"],
            blob_client=app.config["WS_BLOB_CLIENT"],
            cache=app.config["WS_CACHE"],
        )
        app.config["WORKSPACE"] = store
        return store

    def projects():
        return workspace().projects()

    @app.route("/", methods=["GET"])
    def client_page():
        try:
            listed = [_project_card(item) for item in projects()]
            rows = _client_rows(workspace().requests())
            error = None
        except (RecordError, OSError) as exc:
            listed, rows, error = [], [], str(exc)
        except Exception:
            listed, rows, error = [], [], "The project folders could not be loaded."
        return render_template(
            "client.html",
            projects=listed,
            requests=rows,
            form_error=error,
        )

    @app.route("/requests", methods=["POST"])
    def submit_request():
        from scopegate.working import safe_project_id

        store = workspace()
        try:
            project_id = safe_project_id(request.form.get("project_id", ""))
        except RecordError as exc:
            return _client_error(str(exc), 400)
        if project_id not in store.project_ids():
            return _client_error(
                f"No hand-placed project folder named {project_id}. The app does not create projects.",
                400,
            )
        try:
            body, attachment_name, attachment_bytes = _request_body(request)
        except RecordError as exc:
            return _client_error(str(exc), 400)

        row = {
            "id": uuid.uuid4().hex[:12],
            "project_id": project_id,
            "text": body,
            "attachment_name": attachment_name,
            "status": "received",
            "error": None,
            "draft": None,
            "decision": None,
        }
        if attachment_bytes is not None and attachment_name is not None:
            store.save_upload(row["id"], attachment_name, attachment_bytes)
        try:
            draft = judge_request(project_id, body, root=store.judge_root(project_id))
        except PromptError as exc:
            row["error"] = str(exc)
            _store(store, row)
            return _client_error(str(exc), 200)
        row["status"] = "in_review"
        row["draft"] = _draft_dict(draft)
        _store(store, row)
        return redirect(url_for("client_page"))

    @app.route("/developer", methods=["GET"])
    def developer_page():
        try:
            reviews = [
                row
                for row in workspace().requests()
                if row.get("status") == "in_review" and row.get("draft")
            ]
            error = None
        except (RecordError, OSError) as exc:
            reviews, error = [], str(exc)
        except Exception:
            reviews, error = [], "The project folders could not be loaded."
        return render_template(
            "developer.html",
            reviews=list(reversed(reviews)),
            form_error=error,
        )

    @app.route("/decisions", methods=["GET", "POST"])
    def record():
        if request.method == "GET":
            return redirect(url_for("developer_page"))
        store = workspace()
        request_id = request.form.get("request_id", "").strip()
        action = request.form.get("action", "")
        if action not in {"accept", "override"}:
            return _developer_error("Accept the draft or choose an override.")
        note = request.form.get("note", "").strip() or "Recorded by the developer."
        rows = store.requests()
        row = next((item for item in rows if item.get("id") == request_id), None)
        if row is None or row.get("status") != "in_review" or not row.get("draft"):
            return _developer_error(
                "That draft is no longer waiting. It may already have been recorded, "
                "or the demo was reset."
            )
        draft = row["draft"]
        try:
            outcome = Outcome(draft["outcome"] if action == "accept" else request.form.get("outcome", ""))
        except ValueError:
            return _developer_error(
                "Choose same need, a new feature, a changed need, a rejection, or not clear."
            )
        project = store.project_for_rule(row["project_id"])
        if action == "accept":
            date_moved = bool(draft["date_moved"])
        else:
            date_moved = affects_current_date(project, outcome, _complexity(draft["complexity"]))
        try:
            message = store.record(
                row["project_id"],
                row["text"],
                outcome,
                date_moved,
                note,
            )
        except RecordError as exc:
            return _developer_error(str(exc))
        row["status"] = "decided"
        row["decision"] = {
            "outcome": outcome.value,
            "date_moved": date_moved,
            "note": note,
            "message": message,
        }
        store.save_requests(rows)
        return redirect(url_for("developer_page"))

    @app.route("/reset", methods=["POST"])
    def reset():
        workspace().reset()
        return redirect(url_for("developer_page"))

    def _client_error(message: str, status: int):
        return (
            render_template(
                "client.html",
                projects=[_project_card(item) for item in projects()],
                requests=_client_rows(workspace().requests()),
                form_error=message,
            ),
            status,
        )

    def _developer_error(message: str):
        reviews = [
            row
            for row in workspace().requests()
            if row.get("status") == "in_review" and row.get("draft")
        ]
        return (
            render_template(
                "developer.html",
                reviews=list(reversed(reviews)),
                form_error=message,
            ),
            400,
        )

    return app


def _complexity(value: str):
    from scopegate.model import Complexity

    return Complexity(value)


def _draft_dict(draft) -> dict:
    return {
        "outcome": draft.outcome.value,
        "complexity": draft.complexity.value,
        "quotes": list(draft.quotes),
        "reason": draft.reason,
        "date_moved": draft.date_moved,
        "message": draft.message,
    }


def _project_card(project) -> dict:
    """README fields the client can see. Source files stay off the page."""
    return {
        "id": project.id,
        "name": project.name,
        "original_need": project.original_need,
        "due_date": project.due_date.isoformat(),
        "requirements": [
            {
                "id": item.id,
                "statement": item.statement,
                "status": item.status.value,
                "status_label": REQUIREMENT_STATUS_LABELS[item.status.value],
            }
            for item in project.requirements
        ],
        "out_of_scope": list(project.out_of_scope),
        "decisions": [
            {
                "summary": item.request_summary,
                "outcome": item.outcome.value,
                "outcome_label": OUTCOME_LABELS[item.outcome.value],
                "date_moved": item.date_moved,
                "note": item.note,
            }
            for item in project.decision_log
        ],
    }


def _client_rows(rows: list[dict]) -> list[dict]:
    visible = []
    for row in reversed(rows):
        decision = row.get("decision") or {}
        visible.append(
            {
                "text": row.get("text", ""),
                "status": STATUS_LABELS.get(row.get("status", ""), row.get("status", "")),
                "error": row.get("error"),
                "message": decision.get("message"),
                "note": decision.get("note"),
            }
        )
    return visible


def _store(store, row: dict) -> None:
    rows = store.requests()
    rows.append(row)
    store.save_requests(rows)


def _request_body(incoming) -> tuple[str, str | None, bytes | None]:
    typed = (incoming.form.get("request") or "").strip()
    upload = incoming.files.get("attachment")
    attachment_name = None
    attachment_text = None
    attachment_bytes = None
    if upload is not None and upload.filename:
        attachment_name = Path(upload.filename).name
        if attachment_name.lower().endswith(".pdf"):
            raise RecordError("Attach a plain-text file. PDF files are not accepted.")
        raw = upload.read(MAX_UPLOAD_BYTES + 1)
        if len(raw) > MAX_UPLOAD_BYTES:
            raise RecordError("The attached file is too large.")
        if raw.startswith(b"%PDF"):
            raise RecordError("Attach a plain-text file. PDF files are not accepted.")
        attachment_bytes = raw
        try:
            attachment_text = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise RecordError("Attach a plain-text file.") from exc
        if not attachment_text.strip():
            raise RecordError("The attached file is empty.")
    parts = []
    if typed:
        parts.append("What the client wrote:\n" + typed)
    if attachment_text is not None:
        parts.append(f"Attached file ({attachment_name}):\n{attachment_text.strip()}")
    if not parts:
        raise RecordError("Write a request, attach a plain-text file, or both.")
    return "\n\n".join(parts), attachment_name, attachment_bytes
