"""Prompt parsing, quote checks, and date-rule wiring. No network."""

import json
from types import SimpleNamespace

import pytest

from scopegate.model import Complexity, Outcome
from scopegate.prompt import (
    API_KEY_ENV,
    DEPLOYMENT,
    MAX_TOOL_ROUNDS,
    PromptError,
    SYSTEM_INSTRUCTIONS,
    build_user_message,
    judge_request,
    parse_reply,
)
from scopegate.tools import JUDGE_TOOLS
from scopegate.seed import SEED_ROOT, load_project


@pytest.fixture
def checkout():
    return load_project(SEED_ROOT / "equipment-checkout")


@pytest.fixture
def booking():
    return load_project(SEED_ROOT / "lab-room-booking")


def reply(**overrides) -> str:
    data = {
        "outcome": "same_need",
        "complexity": "low",
        "quotes": [
            "The system sends one email reminder before the reservation, and the reminder includes the reservation time."
        ],
        "reason": "Naming the item is a detail of the reminder that is already required.",
    }
    data.update(overrides)
    return json.dumps(data)


def test_message_names_the_folder_and_does_not_paste_files(checkout, booking):
    message = build_user_message(checkout, "Put the item name in the reminder email.")
    assert "equipment-checkout" in message
    assert "Put the item name in the reminder email." in message
    assert "list_files" in message
    assert checkout.prompt_text() not in message
    assert booking.prompt_text() not in message
    assert "A wish list" not in message
    assert "app/availability.py" not in message
    assert "same_need" in SYSTEM_INSTRUCTIONS
    assert "not_clear" in SYSTEM_INSTRUCTIONS
    assert "make it good" in SYSTEM_INSTRUCTIONS


def test_parse_applies_the_date_rule(checkout, booking):
    held = parse_reply(reply(complexity="medium"), checkout)
    assert held.outcome is Outcome.SAME_NEED
    assert held.complexity is Complexity.MEDIUM
    assert held.date_moved is False
    assert held.message == "We can do this in the current project."

    moved = parse_reply(
        reply(
            complexity="medium",
            quotes=[
                "An instructor can see which lab rooms are free during a chosen week."
            ],
        ),
        booking,
    )
    assert moved.date_moved is True
    assert moved.message == (
        "This still matches what you asked for, and it would move the completion date."
    )

    high = parse_reply(reply(complexity="high"), checkout)
    assert high.date_moved is True

    feature = parse_reply(
        reply(
            outcome="new_feature",
            complexity="high",
            quotes=["A wish list"],
            reason="A wish list is listed as out of scope.",
        ),
        checkout,
    )
    assert feature.outcome is Outcome.NEW_FEATURE
    assert feature.date_moved is False
    assert feature.message == (
        "We can schedule this after the current project is finished."
    )

    refused = parse_reply(
        reply(
            outcome="rejected",
            complexity="high",
            quotes=["Students reserve equipment, staff check it out, and the system sends a reminder."],
            reason="Playing a game is unrelated to equipment checkout.",
        ),
        checkout,
    )
    assert refused.outcome is Outcome.REJECTED
    assert refused.date_moved is False
    assert refused.message == "This is not something we can do in this project."

    unclear = parse_reply(
        reply(
            outcome="not_clear",
            complexity="low",
            quotes=[],
            reason="The request does not say what to change.",
        ),
        checkout,
    )
    assert unclear.outcome is Outcome.NOT_CLEAR
    assert unclear.quotes == ()
    assert unclear.date_moved is False
    assert unclear.message == "The request is not clear enough to decide."

    guessed = parse_reply(
        reply(
            outcome="not_clear",
            complexity="low",
            quotes=["This sentence is not in the folder."],
            reason="The request does not say what to change.",
        ),
        checkout,
    )
    assert guessed.outcome is Outcome.NOT_CLEAR
    assert guessed.quotes == ()


def test_quote_outside_the_folder_is_invalid(checkout):
    with pytest.raises(PromptError, match="quote"):
        parse_reply(reply(quotes=["This sentence is not in the folder."]), checkout)


def test_invented_due_date_is_invalid(checkout):
    with pytest.raises(PromptError, match="date"):
        parse_reply(
            reply(reason="Move the completion date to 2027-01-15."),
            checkout,
        )


def test_extra_due_date_key_is_invalid(checkout):
    payload = json.loads(reply())
    payload["due_date"] = "2026-12-20"
    with pytest.raises(PromptError, match="due date"):
        parse_reply(json.dumps(payload), checkout)


def test_fenced_json_is_accepted(checkout):
    draft = parse_reply("```json\n" + reply() + "\n```", checkout)
    assert draft.project_id == "equipment-checkout"
    assert draft.quotes


class StopIfCalled:
    def __init__(self):
        self.calls = 0

    def create(self, **kwargs):
        self.calls += 1
        raise AssertionError("network client was called")


def test_missing_key_fails_before_any_call(monkeypatch):
    monkeypatch.delenv(API_KEY_ENV, raising=False)
    client = SimpleNamespace(responses=StopIfCalled())
    with pytest.raises(PromptError, match=API_KEY_ENV):
        judge_request(
            "equipment-checkout",
            "Put the item name in the reminder email.",
            client=client,
        )
    assert client.responses.calls == 0


def test_unknown_folder_is_not_created(monkeypatch):
    monkeypatch.delenv(API_KEY_ENV, raising=False)
    with pytest.raises(PromptError, match="hand-placed"):
        judge_request("brand-new-project", "Add a button.")


def test_judge_sends_instructions_and_tools_and_hides_the_key(monkeypatch, checkout):
    secret = "unit-test-key-not-for-azure"
    monkeypatch.setenv(API_KEY_ENV, secret)
    captured = {}

    class Responses:
        def create(self, **kwargs):
            captured.update(kwargs)
            return SimpleNamespace(id="resp_direct", output=[], output_text=reply(complexity="low"))

    draft = judge_request(
        "equipment-checkout",
        "Put the item name in the reminder email.",
        client=SimpleNamespace(responses=Responses()),
    )
    assert captured["model"] == DEPLOYMENT
    assert captured["instructions"] == SYSTEM_INSTRUCTIONS
    assert captured["tools"] == JUDGE_TOOLS
    assert captured["tool_choice"] == "auto"
    assert "previous_response_id" not in captured
    assert captured["input"][0]["role"] == "user"
    body = captured["input"][0]["content"][0]["text"]
    assert checkout.prompt_text() not in body
    assert secret not in body
    assert secret not in captured["instructions"]
    assert secret not in draft.reason
    assert draft.date_moved is False


def test_judge_runs_local_tools_then_parses_json(monkeypatch, checkout):
    secret = "unit-test-key-not-for-azure"
    monkeypatch.setenv(API_KEY_ENV, secret)
    calls = []

    class Responses:
        def create(self, **kwargs):
            calls.append(kwargs)
            if "previous_response_id" not in kwargs:
                return SimpleNamespace(
                    id="resp_tools",
                    output_text="",
                    output=[
                        SimpleNamespace(
                            type="function_call",
                            name="list_files",
                            arguments='{"directory": "."}',
                            call_id="call_list",
                        )
                    ],
                )
            outputs = kwargs["input"]
            assert outputs[0]["type"] == "function_call_output"
            assert outputs[0]["call_id"] == "call_list"
            listed = json.loads(outputs[0]["output"])
            names = {entry["name"] for entry in listed["entries"]}
            assert names == {"README.md", "app"}
            assert kwargs["previous_response_id"] == "resp_tools"
            assert kwargs["tools"] == JUDGE_TOOLS
            return SimpleNamespace(
                id="resp_final",
                output=[],
                output_text=reply(complexity="low"),
            )

    draft = judge_request(
        "equipment-checkout",
        "Put the item name in the reminder email.",
        client=SimpleNamespace(responses=Responses()),
    )
    assert len(calls) == 2
    assert draft.outcome is Outcome.SAME_NEED
    assert draft.quotes


def test_judge_stops_when_tool_rounds_exceed_the_cap(monkeypatch):
    monkeypatch.setenv(API_KEY_ENV, "unit-test-key-not-for-azure")

    class Responses:
        def create(self, **kwargs):
            return SimpleNamespace(
                id="resp_again",
                output_text="",
                output=[
                    SimpleNamespace(
                        type="function_call",
                        name="list_files",
                        arguments='{"directory": "."}',
                        call_id="call_list",
                    )
                ],
            )

    with pytest.raises(PromptError, match="tool rounds"):
        judge_request(
            "equipment-checkout",
            "Put the item name in the reminder email.",
            client=SimpleNamespace(responses=Responses()),
        )
    assert MAX_TOOL_ROUNDS == 4
