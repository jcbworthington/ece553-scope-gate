"""Scope gate: the project record and the date rule."""

from scopegate.model import (
    CLIENT_MESSAGE,
    Complexity,
    Decision,
    Outcome,
    Project,
    ProjectFile,
    RecordError,
    Requirement,
    RequirementStatus,
    affects_current_date,
    client_message,
    completion_date_moves,
)
from scopegate.seed import SEED_ROOT, load_project, load_seed

__all__ = [
    "CLIENT_MESSAGE",
    "Complexity",
    "Decision",
    "Outcome",
    "Project",
    "ProjectFile",
    "RecordError",
    "Requirement",
    "RequirementStatus",
    "Draft",
    "SEED_ROOT",
    "affects_current_date",
    "client_message",
    "completion_date_moves",
    "judge_request",
    "load_project",
    "load_seed",
]


def __getattr__(name: str):
    if name in {"Draft", "judge_request"}:
        from scopegate.prompt import Draft, judge_request

        return {"Draft": Draft, "judge_request": judge_request}[name]
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
