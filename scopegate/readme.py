"""Read the project description and progress from a project README.

The model does not receive this as a separate description object. The loader
keeps these fields for the date rule, and a later prompt pastes the whole
folder.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

from scopegate.model import Decision, Outcome, RecordError, Requirement, RequirementStatus

_REQUIRED_SECTIONS = (
    "original need",
    "due date",
    "buffer",
    "progress",
    "out of scope",
    "decision log",
)
_PROGRESS_LINE = re.compile(r"^- ([^|]+?) \| ([^|]+?) \| (.+)$")
_DECISION_LINE = re.compile(
    r"^- (.+?) \| ([^|]+?) \| date_moved: (true|false) \| (.+)$"
)
_BUFFER_LINE = re.compile(r"^- (buffer_days|small_buffer_days): (\d+)$")


def _sections(text: str) -> tuple[str, dict[str, str]]:
    lines = text.splitlines()
    if not lines or not lines[0].startswith("# "):
        raise RecordError("README must start with a level-1 heading, the project name.")
    name = lines[0][2:].strip()
    if not name:
        raise RecordError("README project name must not be empty.")

    sections: dict[str, list[str]] = {}
    current: str | None = None
    for line in lines[1:]:
        if line.startswith("# "):
            raise RecordError("README has a second level-1 heading.")
        if line.startswith("## "):
            current = line[3:].strip().lower()
            if current in sections:
                raise RecordError(f"README repeats the {current} section.")
            sections[current] = []
            continue
        if current is None:
            if line.strip():
                raise RecordError("README has text before the first section.")
            continue
        sections[current].append(line)

    found = set(sections)
    required = set(_REQUIRED_SECTIONS)
    if found != required:
        raise RecordError(
            "README sections must be "
            f"{list(_REQUIRED_SECTIONS)}, "
            f"missing {sorted(required - found)}, extra {sorted(found - required)}."
        )
    return name, {title: "\n".join(body).strip() for title, body in sections.items()}


def _bullets(body: str, label: str) -> list[str]:
    if not body:
        raise RecordError(f"README {label} section must not be empty.")
    items: list[str] = []
    for line in body.splitlines():
        if not line.strip():
            continue
        if not line.startswith("- "):
            raise RecordError(f"README {label} entries must be bullet lines.")
        item = line[2:].strip()
        if not item:
            raise RecordError(f"README {label} has an empty bullet.")
        items.append(item)
    if not items:
        raise RecordError(f"README {label} section must not be empty.")
    return items


def _progress(body: str) -> list[Requirement]:
    requirements: list[Requirement] = []
    for line in _bullets(body, "progress"):
        match = _PROGRESS_LINE.fullmatch(f"- {line}")
        if match is None:
            raise RecordError(
                "README progress lines must look like '- R1 | in_progress | what it requires.'"
            )
        requirement_id, status, statement = match.groups()
        try:
            requirement_status = RequirementStatus(status.strip())
        except ValueError as exc:
            allowed = ", ".join(item.value for item in RequirementStatus)
            raise RecordError(f"requirement status must be one of: {allowed}.") from exc
        requirements.append(
            Requirement(
                id=requirement_id.strip(),
                statement=statement.strip(),
                status=requirement_status,
            )
        )
    ids = [item.id for item in requirements]
    if len(ids) != len(set(ids)):
        raise RecordError("requirement ids must be unique on a project.")
    return requirements


def _buffer(body: str) -> tuple[int, int]:
    values: dict[str, int] = {}
    for line in _bullets(body, "buffer"):
        match = _BUFFER_LINE.fullmatch(f"- {line}")
        if match is None:
            raise RecordError(
                "README buffer lines must look like '- buffer_days: 10'."
            )
        name, days = match.groups()
        if name in values:
            raise RecordError(f"README repeats {name}.")
        values[name] = int(days)
    if set(values) != {"buffer_days", "small_buffer_days"}:
        raise RecordError("README buffer must set buffer_days and small_buffer_days.")
    return values["buffer_days"], values["small_buffer_days"]


def _decisions(body: str) -> list[Decision]:
    if body == "No decisions yet.":
        return []
    decisions: list[Decision] = []
    for line in _bullets(body, "decision log"):
        match = _DECISION_LINE.fullmatch(f"- {line}")
        if match is None:
            raise RecordError(
                "README decision lines must look like "
                "'- summary | same_need | date_moved: false | note.'"
            )
        summary, outcome, moved, note = match.groups()
        try:
            parsed_outcome = Outcome(outcome.strip())
        except ValueError as exc:
            allowed = ", ".join(item.value for item in Outcome)
            raise RecordError(f"decision outcome must be one of: {allowed}.") from exc
        date_moved = moved == "true"
        if parsed_outcome is not Outcome.SAME_NEED and date_moved:
            raise RecordError(
                "Only a same-need decision can move the current completion date."
            )
        decisions.append(
            Decision(
                request_summary=summary.strip(),
                outcome=parsed_outcome,
                date_moved=date_moved,
                note=note.strip(),
            )
        )
    return decisions


def _due_date(body: str) -> date:
    if "\n" in body or not body:
        raise RecordError("README due date must be one YYYY-MM-DD line.")
    try:
        return date.fromisoformat(body)
    except ValueError as exc:
        raise RecordError("README due date must be YYYY-MM-DD.") from exc


@dataclass
class ReadmeRecord:
    """Fields parsed from README.md. The file text itself stays with the other files."""

    name: str
    original_need: str
    requirements: list[Requirement]
    out_of_scope: list[str]
    due_date: date
    buffer_days: int
    small_buffer_days: int
    decision_log: list[Decision]


def fields_from_readme(text: str) -> ReadmeRecord:
    """Structured fields the date rule uses. The source text stays in the README file."""
    name, sections = _sections(text)
    need = sections["original need"]
    if not need or "\n\n" in need:
        raise RecordError("README original need must be one paragraph.")
    buffer_days, small_buffer_days = _buffer(sections["buffer"])
    return ReadmeRecord(
        name=name,
        original_need=need,
        requirements=_progress(sections["progress"]),
        out_of_scope=_bullets(sections["out of scope"], "out of scope"),
        due_date=_due_date(sections["due date"]),
        buffer_days=buffer_days,
        small_buffer_days=small_buffer_days,
        decision_log=_decisions(sections["decision log"]),
    )
