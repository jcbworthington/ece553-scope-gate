"""Project record and the rule that decides whether a request moves the date.

A later prompt pastes every file in the project folder. It does not paste a
separate description object. This module does not call a model. The date rule
uses the buffer parsed from that project's README.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import Enum
from typing import Any


class RequirementStatus(str, Enum):
    NOT_STARTED = "not_started"
    IN_PROGRESS = "in_progress"
    DONE = "done"


class Outcome(str, Enum):
    SAME_NEED = "same_need"
    NEW_FEATURE = "new_feature"
    NEED_CHANGED = "need_changed"
    REJECTED = "rejected"
    NOT_CLEAR = "not_clear"


class Complexity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


CLIENT_MESSAGE = {
    (Outcome.SAME_NEED, False): "We can do this in the current project.",
    (Outcome.SAME_NEED, True): (
        "This still matches what you asked for, and it would move the completion date."
    ),
    (Outcome.NEW_FEATURE, False): (
        "We can schedule this after the current project is finished."
    ),
    (Outcome.NEED_CHANGED, False): (
        "This changes what the project is for. We should agree on the new need first."
    ),
    (Outcome.REJECTED, False): "This is not something we can do in this project.",
    (Outcome.NOT_CLEAR, False): "The request is not clear enough to decide.",
}


class RecordError(ValueError):
    """The project record is missing a field or breaks a rule."""


def _mapping(value: Any, label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise RecordError(f"{label} must be an object.")
    return value


def _require_keys(data: dict[str, Any], required: set[str], label: str) -> None:
    missing = required - data.keys()
    extra = data.keys() - required
    if missing or extra:
        raise RecordError(
            f"{label} keys must be {sorted(required)}, "
            f"missing {sorted(missing)}, extra {sorted(extra)}."
        )


def _text(data: dict[str, Any], key: str, label: str) -> str:
    value = data[key]
    if not isinstance(value, str) or not value.strip():
        raise RecordError(f"{label} {key} must be a non-empty string.")
    return value.strip()


def _enum(kind: type[Enum], value: Any, label: str) -> Enum:
    try:
        return kind(value)
    except ValueError as exc:
        allowed = ", ".join(item.value for item in kind)
        raise RecordError(f"{label} must be one of: {allowed}.") from exc


@dataclass
class Requirement:
    id: str
    statement: str
    status: RequirementStatus

    def to_dict(self) -> dict[str, str]:
        return {
            "id": self.id,
            "statement": self.statement,
            "status": self.status.value,
        }

    @classmethod
    def from_dict(cls, data: Any) -> Requirement:
        raw = _mapping(data, "requirement")
        _require_keys(raw, {"id", "statement", "status"}, "requirement")
        return cls(
            id=_text(raw, "id", "requirement"),
            statement=_text(raw, "statement", "requirement"),
            status=_enum(RequirementStatus, raw["status"], "requirement status"),
        )


@dataclass
class Decision:
    request_summary: str
    outcome: Outcome
    date_moved: bool
    note: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "request_summary": self.request_summary,
            "outcome": self.outcome.value,
            "date_moved": self.date_moved,
            "note": self.note,
        }

    @classmethod
    def from_dict(cls, data: Any) -> Decision:
        raw = _mapping(data, "decision")
        _require_keys(
            raw,
            {"request_summary", "outcome", "date_moved", "note"},
            "decision",
        )
        outcome = _enum(Outcome, raw["outcome"], "decision outcome")
        date_moved = raw["date_moved"]
        if not isinstance(date_moved, bool):
            raise RecordError("decision date_moved must be true or false.")
        if outcome is not Outcome.SAME_NEED and date_moved:
            raise RecordError(
                "Only a same-need decision can move the current completion date."
            )
        return cls(
            request_summary=_text(raw, "request_summary", "decision"),
            outcome=outcome,
            date_moved=date_moved,
            note=_text(raw, "note", "decision"),
        )


@dataclass(frozen=True)
class ProjectFile:
    """One file from the project folder, path relative to that folder."""

    relative_path: str
    text: str


@dataclass
class Project:
    id: str
    name: str
    original_need: str
    requirements: list[Requirement]
    out_of_scope: list[str]
    due_date: date
    buffer_days: int
    small_buffer_days: int
    decision_log: list[Decision]
    files: list[ProjectFile]

    def prompt_text(self) -> str:
        """Paste the whole folder for a later prompt.

        README comes first. Every other file follows in path order. Each block
        starts with the path inside the project folder, then the file text.
        """
        blocks: list[str] = []
        for item in self.files:
            body = item.text if item.text.endswith("\n") else f"{item.text}\n"
            blocks.append(f"----- {item.relative_path} -----\n{body}")
        return "\n".join(blocks)


def completion_date_moves(project: Project, complexity: Complexity) -> bool:
    """Whether work of this complexity, taken into the current project, moves the due date.

    High always moves it. Medium moves it when buffer_days is below
    project.small_buffer_days. Low leaves the date where it is.
    """
    if not isinstance(complexity, Complexity):
        raise RecordError("complexity must be low, medium, or high.")
    if complexity is Complexity.HIGH:
        return True
    if complexity is Complexity.MEDIUM:
        return project.buffer_days < project.small_buffer_days
    return False


def affects_current_date(
    project: Project, outcome: Outcome, complexity: Complexity
) -> bool:
    """The current due date moves only for the same need, and only when the band says so.

    A new feature waits until after delivery. A changed need stops work until
    the agreement is rewritten. A rejection is not taken. An unclear request
    waits for a clearer one. None of those slide the date already set.
    """
    if not isinstance(outcome, Outcome):
        raise RecordError(
            "outcome must be same_need, new_feature, need_changed, rejected, or not_clear."
        )
    if outcome is not Outcome.SAME_NEED:
        return False
    return completion_date_moves(project, complexity)


def client_message(outcome: Outcome, date_moved: bool) -> str:
    """Plain sentence the client sees after a person records the decision."""
    if not isinstance(outcome, Outcome) or not isinstance(date_moved, bool):
        raise RecordError("client_message needs an outcome and true or false.")
    try:
        return CLIENT_MESSAGE[(outcome, date_moved)]
    except KeyError as exc:
        raise RecordError(
            "Only a same-need decision can move the current completion date."
        ) from exc
