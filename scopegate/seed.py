"""Load each seed project as a folder of files.

The running app must not write these folders. A later reset copies them over
the working copy. Tools may list and read files in that folder. Quote checks
still use Project.prompt_text so a quote must appear in the on-disk files.
"""

from __future__ import annotations

import os
from pathlib import Path

from scopegate.model import Project, ProjectFile, RecordError
from scopegate.readme import fields_from_readme as readme_fields

SEED_ROOT = Path(__file__).resolve().parent.parent / "data" / "projects"


def locate_seed_root() -> Path:
    """Find data/projects even when Azure's cwd is not the repo root."""
    candidates = [
        SEED_ROOT,
        Path.cwd() / "data" / "projects",
        Path(os.environ.get("HOME", "/")) / "site" / "wwwroot" / "data" / "projects",
        Path("/home/web_sierra/wwwroot/data/projects"),
    ]
    for path in candidates:
        try:
            if path.is_dir() and any(child.is_dir() for child in path.iterdir()):
                return path
        except OSError:
            continue
    return SEED_ROOT


def packaged_project_ids(root: Path | None = None) -> list[str]:
    folder = root or locate_seed_root()
    if not folder.is_dir():
        return []
    return sorted(
        path.name
        for path in folder.iterdir()
        if path.is_dir() and not path.name.startswith(".")
    )


def iter_seed_files(root: Path, project_id: str):
    source = root / project_id
    if not source.is_dir():
        return
    for path in source.rglob("*"):
        if not path.is_file():
            continue
        relative = path.relative_to(source)
        if any(part.startswith(".") or part == "__pycache__" for part in relative.parts):
            continue
        yield f"{project_id}/{relative.as_posix()}", path.read_bytes()


def _read_folder(folder: Path) -> list[ProjectFile]:
    if not folder.is_dir():
        raise RecordError(f"Project folder not found: {folder}")
    found: list[tuple[str, str]] = []
    for path in folder.rglob("*"):
        if not path.is_file():
            continue
        relative = path.relative_to(folder)
        if any(part.startswith(".") or part == "__pycache__" for part in relative.parts):
            continue
        rel = relative.as_posix()
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError as exc:
            raise RecordError(f"{rel} is not UTF-8 text.") from exc
        found.append((rel, text))
    readmes = [item for item in found if item[0] == "README.md"]
    if len(readmes) != 1:
        raise RecordError(f"{folder} must contain one README.md.")
    others = sorted((item for item in found if item[0] != "README.md"), key=lambda item: item[0])
    if not others:
        raise RecordError(f"{folder} must contain the project files as well as README.md.")
    ordered = readmes + others
    return [ProjectFile(relative_path=rel, text=text) for rel, text in ordered]


def load_project(folder: Path) -> Project:
    """Read every file in one project folder. Need and progress come from its README."""
    if not folder.name.strip():
        raise RecordError("project id must not be empty.")
    files = _read_folder(folder)
    readme = next(item for item in files if item.relative_path == "README.md")
    fields = readme_fields(readme.text)
    return Project(
        id=folder.name,
        name=fields.name,
        original_need=fields.original_need,
        requirements=fields.requirements,
        out_of_scope=fields.out_of_scope,
        due_date=fields.due_date,
        buffer_days=fields.buffer_days,
        small_buffer_days=fields.small_buffer_days,
        decision_log=fields.decision_log,
        files=files,
    )


def load_projects(root: Path) -> list[Project]:
    if not root.is_dir():
        raise RecordError(f"Project root not found: {root}")
    folders = sorted(path for path in root.iterdir() if path.is_dir())
    if not folders:
        raise RecordError(f"No project folders in {root}.")
    projects = [load_project(folder) for folder in folders]
    ids = [project.id for project in projects]
    if len(ids) != len(set(ids)):
        raise RecordError("project ids must be unique.")
    return projects


def load_seed(root: Path | None = None) -> list[Project]:
    return load_projects(root or SEED_ROOT)
