"""Workspace-bounded read tools for the homework Responses API loop.

The model may request these functions. Python runs them against the selected
project folder only. They do not write files, and they do not leave that folder.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

MAX_LISTED_ENTRIES = 100
MAX_BYTES_PER_FILE = 12_000


def function_tool(name: str, description: str, properties: dict, required: list) -> dict:
    return {
        "type": "function",
        "name": name,
        "description": description,
        "strict": True,
        "parameters": {
            "type": "object",
            "properties": properties,
            "required": required,
            "additionalProperties": False,
        },
    }


JUDGE_TOOLS = [
    function_tool(
        "list_files",
        "List immediate files and subdirectories in a directory inside the selected project folder. Use '.' for the project root.",
        {
            "directory": {
                "type": "string",
                "description": "A relative directory inside the project folder, for example '.' or 'app'.",
            }
        },
        ["directory"],
    ),
    function_tool(
        "read_file",
        "Read bounded UTF-8 text from one file inside the selected project folder.",
        {
            "file_path": {
                "type": "string",
                "description": "A project-relative file path, for example 'README.md' or 'app/reminders.py'.",
            }
        },
        ["file_path"],
    ),
    function_tool(
        "get_file_metadata",
        "Get size and modification time for one file or directory inside the selected project folder. Does not return file contents.",
        {
            "path": {
                "type": "string",
                "description": "A project-relative path, for example 'README.md' or 'app'.",
            }
        },
        ["path"],
    ),
]


def _resolve_inside(workspace: Path, requested: str, *, must_exist: bool = True) -> tuple[Path, str]:
    if not isinstance(requested, str) or not requested.strip():
        raise ValueError("A nonempty path is required.")
    if "\x00" in requested:
        raise ValueError("Path must not contain a NUL byte.")

    root = workspace.resolve()
    candidate = Path(requested)
    if candidate.is_absolute():
        raise ValueError("Path must be relative to the selected project folder.")

    target = (root / candidate).resolve()
    try:
        relative = target.relative_to(root)
    except ValueError as exc:
        raise ValueError("The requested path must stay inside the selected project folder.") from exc

    if must_exist and not target.exists():
        raise ValueError("Path does not exist.")
    return target, "." if str(relative) == "." else relative.as_posix()


def list_files(workspace: Path, directory: str) -> dict:
    """List immediate entries in a project directory."""
    try:
        target, relative = _resolve_inside(workspace, directory)
        if not target.is_dir():
            raise ValueError("The requested path is not a directory.")
        entries = sorted(target.iterdir(), key=lambda entry: entry.name.lower())
    except (OSError, ValueError) as error:
        return {"error": str(error), "directory": directory}

    visible = [
        {"name": entry.name, "type": "directory" if entry.is_dir() else "file"}
        for entry in entries[:MAX_LISTED_ENTRIES]
    ]
    return {
        "directory": relative,
        "entries": visible,
        "entry_count": len(entries),
        "truncated": len(entries) > MAX_LISTED_ENTRIES,
    }


def read_file(workspace: Path, file_path: str) -> dict:
    """Read bounded UTF-8 text from one project file."""
    try:
        target, relative = _resolve_inside(workspace, file_path)
        if not target.is_file():
            raise ValueError("The requested path is not a regular file.")
        with target.open("rb") as handle:
            raw = handle.read(MAX_BYTES_PER_FILE)
        size = target.stat().st_size
    except (OSError, ValueError) as error:
        return {"error": str(error), "file_path": file_path}

    if b"\x00" in raw:
        return {"error": "binary content was not read", "file_path": relative}

    return {
        "file_path": relative,
        "content": raw.decode("utf-8", errors="replace"),
        "truncated": size > len(raw),
        "bytes_read": len(raw),
    }


def get_file_metadata(workspace: Path, path: str) -> dict:
    """Return size and UTC mtime without file contents."""
    try:
        target, relative = _resolve_inside(workspace, path)
        stat = target.stat()
    except (OSError, ValueError) as error:
        return {"error": str(error), "path": path}

    kind = "directory" if target.is_dir() else "file" if target.is_file() else "other"
    payload = {
        "path": relative,
        "type": kind,
        "size_bytes": stat.st_size,
        "modified_utc": datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat(),
    }
    if target.is_dir():
        try:
            payload["entry_count"] = sum(1 for _ in target.iterdir())
        except OSError as error:
            return {"error": str(error), "path": path}
    return payload


def execute_tool_call(function_call, workspace: Path) -> dict:
    """Dispatch one model function_call against the selected project folder."""
    try:
        arguments = function_call.arguments
        if isinstance(arguments, str):
            arguments = json.loads(arguments)
        if not isinstance(arguments, dict):
            raise ValueError("Tool arguments must be a JSON object.")
    except (TypeError, ValueError, json.JSONDecodeError) as error:
        return {"error": f"Invalid tool arguments: {error}"}

    name = getattr(function_call, "name", "")
    try:
        if name == "list_files":
            return list_files(workspace, arguments["directory"])
        if name == "read_file":
            return read_file(workspace, arguments["file_path"])
        if name == "get_file_metadata":
            return get_file_metadata(workspace, arguments["path"])
    except KeyError as error:
        return {"error": f"Missing tool argument: {error}"}
    return {"error": f"Unsupported tool: {name}"}
