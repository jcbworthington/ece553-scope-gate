"""Score a draft against a label. This module does not call the model.

Labels are the expected outcome and complexity, written before any scored run.
A later run can pass those drafts here. Outcome agreement compares the label
to the draft. Quotes count only when every quote appears in that project's
pasted files.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from scopegate.model import Complexity, Outcome, RecordError
from scopegate.prompt import Draft

LABELS_PATH = Path(__file__).resolve().parent.parent / "data" / "labels.json"
_LABEL_KEYS = {"id", "project_id", "request", "outcome", "complexity"}


@dataclass(frozen=True)
class Label:
    id: str
    project_id: str
    request: str
    outcome: Outcome
    complexity: Complexity


@dataclass(frozen=True)
class RowScore:
    label_id: str
    outcome_agrees: bool
    complexity_agrees: bool
    quotes_in_folder: bool


@dataclass(frozen=True)
class ScoreSummary:
    count: int
    outcome_agreement: int
    complexity_agreement: int
    quotes_in_folder: int


def _text(value: object, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise RecordError(f"{label} must be a non-empty string.")
    return value.strip()


def label_from_dict(data: object) -> Label:
    if not isinstance(data, dict):
        raise RecordError("A label must be an object.")
    if set(data) != _LABEL_KEYS:
        raise RecordError(
            "A label has id, project_id, request, outcome, and complexity. "
            "It is written before the model is called."
        )
    try:
        outcome = Outcome(data["outcome"])
    except ValueError as exc:
        raise RecordError(
            "label outcome must be same_need, new_feature, need_changed, rejected, or not_clear."
        ) from exc
    try:
        complexity = Complexity(data["complexity"])
    except ValueError as exc:
        raise RecordError("label complexity must be low, medium, or high.") from exc
    return Label(
        id=_text(data["id"], "label id"),
        project_id=_text(data["project_id"], "label project_id"),
        request=_text(data["request"], "label request"),
        outcome=outcome,
        complexity=complexity,
    )


def load_labels(path: Path | None = None) -> list[Label]:
    source = path or LABELS_PATH
    try:
        raw = json.loads(source.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise RecordError(f"Label file not found: {source}") from exc
    except json.JSONDecodeError as exc:
        raise RecordError(f"Label file is not valid JSON: {source}") from exc
    if not isinstance(raw, dict) or set(raw) != {"written_before_model_call", "labels"}:
        raise RecordError("Label file must contain written_before_model_call and labels.")
    if raw["written_before_model_call"] is not True:
        raise RecordError("Labels must be marked written before the model is called.")
    rows = raw["labels"]
    if not isinstance(rows, list) or not rows:
        raise RecordError("labels must be a non-empty list.")
    labels = [label_from_dict(item) for item in rows]
    ids = [item.id for item in labels]
    if len(ids) != len(set(ids)):
        raise RecordError("label ids must be unique.")
    return labels


def quotes_in_folder(quotes: tuple[str, ...] | list[str], pasted: str) -> bool:
    """True only when every quote is a non-empty excerpt of the pasted folder."""
    if not quotes:
        return False
    return all(isinstance(quote, str) and quote.strip() and quote in pasted for quote in quotes)


def score_row(label: Label, draft: Draft, pasted: str) -> RowScore:
    """Compare one draft with the label for that request. Does not call the model."""
    same_folder = draft.project_id == label.project_id
    return RowScore(
        label_id=label.id,
        outcome_agrees=same_folder and draft.outcome == label.outcome,
        complexity_agrees=same_folder and draft.complexity == label.complexity,
        quotes_in_folder=quotes_in_folder(draft.quotes, pasted),
    )


def summarize(rows: list[RowScore]) -> ScoreSummary:
    if not rows:
        raise RecordError("There are no rows to score.")
    return ScoreSummary(
        count=len(rows),
        outcome_agreement=sum(row.outcome_agrees for row in rows),
        complexity_agreement=sum(row.complexity_agrees for row in rows),
        quotes_in_folder=sum(row.quotes_in_folder for row in rows),
    )
