"""The date rule and the seed projects. No model call."""

from dataclasses import replace
from datetime import date

import pytest

from scopegate.model import (
    Complexity,
    Decision,
    Outcome,
    RecordError,
    Requirement,
    RequirementStatus,
    affects_current_date,
    client_message,
    completion_date_moves,
)
from scopegate.seed import load_seed


@pytest.fixture
def projects():
    loaded = load_seed()
    return {project.id: project for project in loaded}


def test_seed_projects_have_buffers_and_dates(projects):
    checkout = projects["equipment-checkout"]
    booking = projects["lab-room-booking"]
    directory = projects["staff-directory"]

    assert checkout.buffer_days == 10
    assert checkout.small_buffer_days == 5
    assert booking.buffer_days == 4
    assert booking.small_buffer_days == 5
    assert directory.buffer_days == 8
    assert directory.small_buffer_days == 5
    assert checkout.decision_log == []
    assert booking.decision_log == []
    assert directory.decision_log == []
    assert "reminder" in checkout.original_need
    assert "wish list" in " ".join(checkout.out_of_scope).lower()
    assert "lab room" in booking.original_need.lower()
    assert "colleague" in directory.original_need
    assert checkout.due_date == date(2026, 12, 11)
    assert booking.due_date == date(2026, 12, 4)
    assert directory.due_date == date(2026, 12, 18)
    assert {item.status for item in directory.requirements} == {RequirementStatus.NOT_STARTED}


def test_medium_depends_on_the_buffer(projects):
    checkout = projects["equipment-checkout"]
    booking = projects["lab-room-booking"]

    assert completion_date_moves(checkout, Complexity.MEDIUM) is False
    assert completion_date_moves(booking, Complexity.MEDIUM) is True


def test_high_moves_the_date_and_low_does_not(projects):
    checkout = projects["equipment-checkout"]
    empty = replace(checkout, buffer_days=0)

    assert completion_date_moves(checkout, Complexity.HIGH) is True
    assert completion_date_moves(empty, Complexity.HIGH) is True
    assert completion_date_moves(checkout, Complexity.LOW) is False
    assert completion_date_moves(empty, Complexity.LOW) is False


def test_medium_boundary_is_strictly_below(projects):
    checkout = projects["equipment-checkout"]
    at_threshold = replace(checkout, buffer_days=checkout.small_buffer_days)
    just_under = replace(checkout, buffer_days=checkout.small_buffer_days - 1)

    assert completion_date_moves(at_threshold, Complexity.MEDIUM) is False
    assert completion_date_moves(just_under, Complexity.MEDIUM) is True


def test_only_the_same_need_can_move_the_current_date(projects):
    checkout = projects["equipment-checkout"]

    assert affects_current_date(checkout, Outcome.SAME_NEED, Complexity.HIGH) is True
    assert affects_current_date(checkout, Outcome.SAME_NEED, Complexity.LOW) is False
    assert affects_current_date(checkout, Outcome.NEW_FEATURE, Complexity.HIGH) is False
    assert affects_current_date(checkout, Outcome.NEED_CHANGED, Complexity.HIGH) is False
    assert affects_current_date(checkout, Outcome.REJECTED, Complexity.HIGH) is False
    assert affects_current_date(checkout, Outcome.NOT_CLEAR, Complexity.HIGH) is False


def test_client_messages_match_the_four_outcomes():
    assert client_message(Outcome.SAME_NEED, False) == (
        "We can do this in the current project."
    )
    assert client_message(Outcome.SAME_NEED, True) == (
        "This still matches what you asked for, and it would move the completion date."
    )
    assert client_message(Outcome.NEW_FEATURE, False) == (
        "We can schedule this after the current project is finished."
    )
    assert client_message(Outcome.NEED_CHANGED, False) == (
        "This changes what the project is for. We should agree on the new need first."
    )
    assert client_message(Outcome.REJECTED, False) == (
        "This is not something we can do in this project."
    )
    assert client_message(Outcome.NOT_CLEAR, False) == (
        "The request is not clear enough to decide."
    )
    with pytest.raises(RecordError):
        client_message(Outcome.NEW_FEATURE, True)
    with pytest.raises(RecordError):
        client_message(Outcome.REJECTED, True)
    with pytest.raises(RecordError):
        client_message(Outcome.NOT_CLEAR, True)


def test_loading_the_seed_twice_is_the_same_record():
    assert load_seed() == load_seed()


def test_decision_log_rejects_a_moved_date_for_a_new_feature():
    with pytest.raises(RecordError):
        Decision.from_dict(
            {
                "request_summary": "Add a wish list.",
                "outcome": "new_feature",
                "date_moved": True,
                "note": "Do it after delivery.",
            }
        )


def test_same_need_decision_can_record_that_the_date_moved():
    decision = Decision.from_dict(
        {
            "request_summary": "Send the reminder three different ways.",
            "outcome": "same_need",
            "date_moved": True,
            "note": "The buffer cannot absorb a high-complexity change.",
        }
    )
    assert decision.outcome is Outcome.SAME_NEED
    assert decision.date_moved is True


def test_requirement_status_values_used_by_the_seed(projects):
    checkout = projects["equipment-checkout"]
    by_id = {item.id: item for item in checkout.requirements}
    assert by_id["R1"].status is RequirementStatus.IN_PROGRESS
    assert by_id["R2"].status is RequirementStatus.NOT_STARTED
    assert isinstance(by_id["R3"], Requirement)
