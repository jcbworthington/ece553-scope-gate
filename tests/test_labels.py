"""Labeled requests and the offline scorer. No model call."""

import json

import pytest

from scopegate.model import Complexity, Outcome
from scopegate.prompt import Draft, parse_reply
from scopegate.score import load_labels, quotes_in_folder, score_row, summarize
from scopegate.seed import SEED_ROOT, load_project


@pytest.fixture
def labels():
    return load_labels()


@pytest.fixture
def by_id(labels):
    return {item.id: item for item in labels}


def test_labels_were_written_before_any_scored_run(labels):
    assert len(labels) >= 10
    projects = {item.project_id for item in labels}
    assert projects == {"equipment-checkout", "lab-room-booking", "staff-directory"}
    raw = json.loads((SEED_ROOT.parent.parent / "data" / "labels.json").read_text(encoding="utf-8"))
    assert raw["written_before_model_call"] is True
    for row in raw["labels"]:
        assert "quotes" not in row
        assert "reason" not in row
        assert "date_moved" not in row


def test_required_cases_and_the_sentence_that_differs(by_id):
    reminder = by_id["checkout-reminder-item-name"]
    assert reminder.request == "Put the item name in the reminder email."
    assert reminder.outcome is Outcome.SAME_NEED
    assert reminder.complexity is Complexity.LOW

    wish = by_id["checkout-wish-list"]
    assert wish.request == "Add a wish list."
    assert wish.outcome is Outcome.NEW_FEATURE

    sale = by_id["checkout-sell-equipment"]
    assert sale.request == "Sell the equipment instead of lending it."
    assert sale.outcome is Outcome.NEED_CHANGED
    assert sale.complexity is Complexity.HIGH

    refused = by_id["checkout-play-minecraft"]
    assert refused.request == "I want the checkout machine to play minecraft"
    assert refused.outcome is Outcome.REJECTED
    assert refused.complexity is Complexity.HIGH

    vague = by_id["checkout-make-it-good"]
    assert vague.request == "make it good"
    assert vague.outcome is Outcome.NOT_CLEAR
    assert vague.complexity is Complexity.LOW

    same_sentence = [
        item
        for item in by_id.values()
        if item.request == "Put the item name in the reminder email."
    ]
    assert {item.project_id for item in same_sentence} == {
        "equipment-checkout",
        "lab-room-booking",
        "staff-directory",
    }
    assert len({item.outcome for item in same_sentence}) == 2


def test_score_accepts_a_matching_quote_from_that_folder():
    project = load_project(SEED_ROOT / "equipment-checkout")
    label = next(item for item in load_labels() if item.id == "checkout-reminder-item-name")
    quote = (
        "The system sends one email reminder before the reservation, "
        "and the reminder includes the reservation time."
    )
    draft = parse_reply(
        json.dumps(
            {
                "outcome": "same_need",
                "complexity": "low",
                "quotes": [quote],
                "reason": "The reminder is already required.",
            }
        ),
        project,
    )
    row = score_row(label, draft, project.prompt_text())
    assert row.outcome_agrees is True
    assert row.complexity_agrees is True
    assert row.quotes_in_folder is True


def test_score_rejects_a_quote_that_is_not_in_the_folder():
    project = load_project(SEED_ROOT / "equipment-checkout")
    pasted = project.prompt_text()
    assert quotes_in_folder(("This sentence is not in the folder.",), pasted) is False
    assert quotes_in_folder((), pasted) is False


def test_score_counts_an_outcome_miss_and_can_summarize():
    project = load_project(SEED_ROOT / "equipment-checkout")
    label = next(item for item in load_labels() if item.id == "checkout-sell-equipment")
    quote = "Selling equipment"
    draft = parse_reply(
        json.dumps(
            {
                "outcome": "new_feature",
                "complexity": "high",
                "quotes": [quote],
                "reason": "Selling was listed out of scope, but the label expects a changed need.",
            }
        ),
        project,
    )
    miss = score_row(label, draft, project.prompt_text())
    assert miss.outcome_agrees is False
    assert miss.complexity_agrees is True
    assert miss.quotes_in_folder is True

    hit = score_row(
        label,
        Draft(
            project_id=label.project_id,
            outcome=Outcome.NEED_CHANGED,
            complexity=Complexity.HIGH,
            quotes=(quote,),
            reason="The need itself changed.",
            date_moved=False,
            message="This changes what the project is for. We should agree on the new need first.",
        ),
        project.prompt_text(),
    )
    summary = summarize([miss, hit])
    assert summary.count == 2
    assert summary.outcome_agreement == 1
    assert summary.quotes_in_folder == 2
