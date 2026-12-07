"""The loader reads every file. Need and progress come from that folder's README."""

from pathlib import Path

import pytest

from scopegate.model import RecordError, RequirementStatus
from scopegate.seed import load_project, load_seed


MINIMAL_README = """\
# Sample desk

## Original need

Students reserve a desk for one afternoon.

## Due date

2026-12-01

## Buffer

- buffer_days: 6
- small_buffer_days: 5

## Progress

- R1 | in_progress | A student can reserve one desk for a single afternoon.

## Out of scope

- Overnight storage

## Decision log

No decisions yet.
"""


def write_project(root: Path, files: dict[str, str]) -> Path:
    folder = root / "sample-desk"
    for relative, text in files.items():
        path = folder / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return folder


def test_seed_folders_load_every_file_and_keep_projects_separate():
    loaded = {project.id: project for project in load_seed()}
    checkout = loaded["equipment-checkout"]
    booking = loaded["lab-room-booking"]
    directory = loaded["staff-directory"]

    checkout_paths = [item.relative_path for item in checkout.files]
    booking_paths = [item.relative_path for item in booking.files]
    assert checkout_paths[0] == "README.md"
    assert booking_paths[0] == "README.md"
    assert checkout_paths[1:] == sorted(checkout_paths[1:])
    assert "app/reminders.py" in checkout_paths
    assert "app/reservations.py" in checkout_paths
    assert "app/checkout.py" in checkout_paths
    assert "app/reminders.py" not in booking_paths
    assert "app/availability.py" in booking_paths
    assert "app/search.py" in [item.relative_path for item in directory.files]
    assert len(checkout.files) >= 3
    assert len(booking.files) >= 3
    assert len(directory.files) >= 3

    for project in (checkout, booking):
        pasted = project.prompt_text()
        for item in project.files:
            assert f"----- {item.relative_path} -----" in pasted
            assert item.text.strip() in pasted
        assert pasted.index("----- README.md -----") < pasted.index("----- app/")


def test_need_and_progress_come_from_the_project_readme(tmp_path: Path):
    folder = write_project(
        tmp_path,
        {
            "README.md": MINIMAL_README,
            "app/desk.py": (
                "ORIGINAL NEED: Sell the desks.\n"
                "R1 is done and includes overnight storage.\n"
            ),
        },
    )
    project = load_project(folder)

    assert project.original_need == "Students reserve a desk for one afternoon."
    assert project.requirements[0].id == "R1"
    assert project.requirements[0].status is RequirementStatus.IN_PROGRESS
    assert "Sell the desks" not in project.original_need
    assert project.out_of_scope == ["Overnight storage"]
    pasted = project.prompt_text()
    assert "Sell the desks." in pasted
    assert "Students reserve a desk for one afternoon." in pasted


def test_seed_progress_matches_each_readme():
    loaded = {project.id: project for project in load_seed()}
    checkout = loaded["equipment-checkout"]
    by_id = {item.id: item for item in checkout.requirements}
    assert by_id["R1"].status is RequirementStatus.IN_PROGRESS
    assert by_id["R2"].status is RequirementStatus.NOT_STARTED
    assert "reminder includes the reservation time" in by_id["R3"].statement

    booking = loaded["lab-room-booking"]
    booking_status = {item.id: item.status for item in booking.requirements}
    assert booking_status["R3"] is RequirementStatus.NOT_STARTED
    directory = loaded["staff-directory"]
    assert all(item.status is RequirementStatus.NOT_STARTED for item in directory.requirements)
    readme = next(item.text for item in booking.files if item.relative_path == "README.md")
    assert booking.original_need in readme
    assert "buffer_days: 4" in readme


def test_loader_rejects_a_duplicate_requirement_id(tmp_path: Path):
    readme = MINIMAL_README.replace(
        "- R1 | in_progress | A student can reserve one desk for a single afternoon.\n",
        "- R1 | in_progress | A student can reserve one desk for a single afternoon.\n"
        "- R1 | not_started | A student can reserve one desk for a single afternoon.\n",
    )
    folder = write_project(tmp_path, {"README.md": readme, "app/desk.py": "desk = True\n"})
    with pytest.raises(RecordError, match="unique"):
        load_project(folder)


def test_loader_rejects_a_bad_status(tmp_path: Path):
    readme = MINIMAL_README.replace("in_progress", "finished")
    folder = write_project(tmp_path, {"README.md": readme, "app/desk.py": "desk = True\n"})
    with pytest.raises(RecordError, match="status"):
        load_project(folder)


def test_loader_rejects_a_folder_with_only_a_readme(tmp_path: Path):
    folder = write_project(tmp_path, {"README.md": MINIMAL_README})
    with pytest.raises(RecordError, match="project files"):
        load_project(folder)
