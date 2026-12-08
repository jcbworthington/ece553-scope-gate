"""Workspace-bounded judge tools. No network."""

from types import SimpleNamespace

from scopegate.seed import SEED_ROOT
from scopegate.tools import execute_tool_call, get_file_metadata, list_files, read_file

CHECKOUT = SEED_ROOT / "equipment-checkout"
BOOKING = SEED_ROOT / "lab-room-booking"


def test_list_files_project_root():
    result = list_files(CHECKOUT, ".")
    names = {entry["name"] for entry in result["entries"]}
    assert names == {"README.md", "app"}
    assert result["directory"] == "."
    types = {entry["name"]: entry["type"] for entry in result["entries"]}
    assert types["app"] == "directory"
    assert types["README.md"] == "file"


def test_list_files_rejects_escape():
    result = list_files(CHECKOUT, "../lab-room-booking")
    assert "error" in result
    assert "inside" in result["error"]


def test_read_file_returns_text():
    result = read_file(CHECKOUT, "app/reminders.py")
    assert "error" not in result
    assert "email reminder" in result["content"]
    assert result["file_path"] == "app/reminders.py"


def test_read_file_does_not_read_another_project():
    result = read_file(CHECKOUT, "../lab-room-booking/README.md")
    assert "error" in result
    other = (BOOKING / "README.md").read_text(encoding="utf-8")
    assert other not in result.get("content", "")


def test_read_file_rejects_absolute_path(tmp_path):
    target = CHECKOUT / "README.md"
    result = read_file(CHECKOUT, str(target))
    assert "error" in result


def test_metadata_for_file():
    result = get_file_metadata(CHECKOUT, "README.md")
    assert result["type"] == "file"
    assert result["size_bytes"] > 0
    assert "modified_utc" in result
    assert "content" not in result


def test_execute_unsupported_tool():
    call = SimpleNamespace(name="write_files", arguments='{"directory": "."}')
    result = execute_tool_call(call, CHECKOUT)
    assert result["error"].startswith("Unsupported tool")
