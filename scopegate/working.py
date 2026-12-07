"""Working copy of the hand-placed project folders.

The seed folders stay as they were placed. Decisions are appended only to the
README in the working copy. Reset deletes that copy and recopies the seeds.
This module does not create new projects.
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
from pathlib import Path

from scopegate.model import Outcome, RecordError, client_message
from scopegate.seed import load_project, locate_seed_root

WORKING_ROOT = Path(__file__).resolve().parent.parent / "data" / "working"
REQUESTS_NAME = "requests.json"


def default_working_root() -> Path:
    """Repo data/working locally. On Azure App Service, wwwroot is often read-only."""
    if os.environ.get("WEBSITE_INSTANCE_ID"):
        return Path(os.environ.get("HOME", "/home")) / "data" / "working"
    return WORKING_ROOT


def ensure_working(seed: Path | None = None, dest: Path | None = None) -> Path:
    """Copy the hand-placed folders once. Later calls leave decisions in place."""
    source = seed or locate_seed_root()
    requested = dest is not None
    folder = dest or default_working_root()
    if not source.is_dir():
        raise RecordError(f"Hand-placed project folders were not found: {source}")
    try:
        return _copy_seed(source, folder)
    except OSError:
        if requested:
            raise
        home = Path(os.environ.get("HOME") or tempfile.gettempdir())
        fallback = home / "data" / "working"
        return _copy_seed(source, fallback)


def _copy_seed(source: Path, folder: Path) -> Path:
    """Copy any packaged project folder that is not already in the working copy."""
    folder.parent.mkdir(parents=True, exist_ok=True)
    folder.mkdir(parents=True, exist_ok=True)
    for child in sorted(source.iterdir()):
        if not child.is_dir() or child.name.startswith("."):
            continue
        dest = folder / child.name
        if dest.exists():
            continue
        shutil.copytree(child, dest)
    return folder


def reset_working(seed: Path | None = None, dest: Path | None = None) -> Path:
    """Delete the working copy and recopy the hand-placed folders."""
    source = seed or locate_seed_root()
    folder = dest or default_working_root()
    if folder.exists():
        shutil.rmtree(folder)
    return ensure_working(source, folder)


def project_ids(dest: Path) -> list[str]:
    if not dest.is_dir():
        return []
    return sorted(path.name for path in dest.iterdir() if path.is_dir())


def safe_project_id(project_id: str) -> str:
    name = project_id.strip()
    if not name or name in {".", ".."} or name != Path(name).name:
        raise RecordError("Choose a project folder.")
    return name


def _clean_log_field(value: str) -> str:
    collapsed = " ".join(value.split())
    cleaned = collapsed.replace("|", "/")
    if not cleaned:
        raise RecordError("The decision note is empty.")
    return cleaned


def append_decision(
    readme: str,
    summary: str,
    outcome: Outcome,
    date_moved: bool,
    note: str,
) -> str:
    """Add one decision-log line. The date flag is the one already decided."""
    line = (
        f"- {_clean_log_field(summary)} | {outcome.value} | "
        f"date_moved: {str(date_moved).lower()} | {_clean_log_field(note)}"
    )
    marker = "## Decision log"
    if marker not in readme:
        raise RecordError("README has no decision log.")
    head, _, tail = readme.partition(marker)
    if "\n## " in tail:
        body, sep, rest = tail.partition("\n## ")
        following = sep + rest
    else:
        body, following = tail, ""
    if body.strip() == "No decisions yet.":
        new_body = f"\n\n{line}\n"
    else:
        new_body = body.rstrip() + f"\n{line}\n"
    return head + marker + new_body + following


def record_decision(
    working: Path,
    project_id: str,
    summary: str,
    outcome: Outcome,
    date_moved: bool,
    note: str,
) -> str:
    """Append the decision to the working README and return the client sentence."""
    name = safe_project_id(project_id)
    folder = working / name
    readme_path = folder / "README.md"
    if not readme_path.is_file():
        raise RecordError(f"No hand-placed project folder named {name}.")
    updated = append_decision(
        readme_path.read_text(encoding="utf-8"),
        summary,
        outcome,
        date_moved,
        note,
    )
    readme_path.write_text(updated, encoding="utf-8")
    load_project(folder)
    return client_message(outcome, date_moved)


def load_requests(working: Path) -> list[dict]:
    path = working / REQUESTS_NAME
    if not path.is_file():
        return []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise RecordError("The request list is not valid JSON.") from exc
    if not isinstance(raw, dict) or not isinstance(raw.get("requests"), list):
        raise RecordError("The request list is not valid JSON.")
    return raw["requests"]


def save_requests(working: Path, rows: list[dict]) -> None:
    path = working / REQUESTS_NAME
    path.write_text(
        json.dumps({"requests": rows}, indent=2) + "\n",
        encoding="utf-8",
    )
