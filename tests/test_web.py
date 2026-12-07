"""Local pages. The model is not called."""

from io import BytesIO
from pathlib import Path

import pytest

from scopegate.model import Complexity, Outcome
from scopegate.prompt import API_KEY_ENV, Draft, PromptError
from scopegate.seed import SEED_ROOT, load_project
from scopegate.web import create_app
from scopegate.working import append_decision


@pytest.fixture(autouse=True)
def local_storage(monkeypatch):
    monkeypatch.delenv("AZURE_STORAGE_CONNECTION_STRING", raising=False)


@pytest.fixture
def working(tmp_path: Path) -> Path:
    return tmp_path / "working"


@pytest.fixture
def app(working: Path):
    return create_app(seed_root=SEED_ROOT, working_root=working)


@pytest.fixture
def client(app):
    return app.test_client()


def test_dropdown_lists_only_hand_placed_folders(client):
    page = client.get("/")
    assert page.status_code == 200
    body = page.get_data(as_text=True)
    assert 'value="equipment-checkout"' in body
    assert 'value="lab-room-booking"' in body
    assert 'value="staff-directory"' in body
    assert "Create project" not in body
    assert "<textarea" in body
    assert 'type="file"' in body
    assert 'data-project="equipment-checkout"' in body
    assert "Students reserve equipment" in body
    assert "Instructors book a lab room" in body
    assert "Staff look up a colleague" in body
    assert "2026-12-11" in body
    assert "2026-12-04" in body
    assert "2026-12-18" in body
    assert "A student can reserve an available item" in body
    assert "No decisions yet." in body
    assert "Checkout for" not in body
    assert "NotImplementedError" not in body
    assert 'rel="icon"' in body
    icon = client.get("/favicon.ico")
    assert icon.status_code == 200
    assert b"#0c2340" in icon.get_data()
    developer = client.get("/developer").get_data(as_text=True)
    assert 'rel="icon"' in developer


def test_missing_key_shows_the_error_and_no_decision(client, monkeypatch):
    monkeypatch.delenv(API_KEY_ENV, raising=False)
    page = client.post(
        "/requests",
        data={
            "project_id": "equipment-checkout",
            "request": "Put the item name in the reminder email.",
        },
    )
    body = page.get_data(as_text=True)
    assert API_KEY_ENV in body
    assert "Received" in body
    assert "Decided" not in body
    assert "We can do this in the current project." not in body
    assert "Quotes" not in body


def test_submit_reads_only_the_selected_folder_and_hides_the_draft(client, working, monkeypatch):
    seen = {}

    def fake(project_id, request_text, *, root=None, client=None):
        seen["project_id"] = project_id
        seen["request_text"] = request_text
        seen["root"] = root
        return Draft(
            project_id=project_id,
            outcome=Outcome.SAME_NEED,
            complexity=Complexity.LOW,
            quotes=("UNIQUE_QUOTE_TOKEN",),
            reason="The reminder is already required.",
            date_moved=False,
            message="We can do this in the current project.",
        )

    monkeypatch.setattr("scopegate.web.judge_request", fake)
    uploaded = client.post(
        "/requests",
        data={
            "project_id": "equipment-checkout",
            "request": "Put the item name in the reminder email.",
            "attachment": (BytesIO(b"Please mention the camera."), "note.txt"),
        },
        content_type="multipart/form-data",
    )
    assert uploaded.status_code == 302
    assert seen["project_id"] == "equipment-checkout"
    assert seen["root"] == working
    assert "Please mention the camera." in seen["request_text"]
    assert "lab-room-booking" not in seen["request_text"]

    client_page = client.get("/").get_data(as_text=True)
    assert "In review" in client_page
    assert "UNIQUE_QUOTE_TOKEN" not in client_page
    assert "We can do this in the current project." not in client_page

    developer = client.get("/developer").get_data(as_text=True)
    assert "UNIQUE_QUOTE_TOKEN" in developer
    assert "Complexity" in developer
    assert "Completion date holds" in developer
    assert "low" in developer


def test_accept_writes_the_working_readme_only(client, working, monkeypatch):
    seed_before = (SEED_ROOT / "equipment-checkout" / "README.md").read_text(encoding="utf-8")

    def fake(project_id, request_text, *, root=None, client=None):
        return Draft(
            project_id=project_id,
            outcome=Outcome.SAME_NEED,
            complexity=Complexity.LOW,
            quotes=("UNIQUE_QUOTE_TOKEN",),
            reason="The reminder is already required.",
            date_moved=False,
            message="We can do this in the current project.",
        )

    monkeypatch.setattr("scopegate.web.judge_request", fake)
    client.post(
        "/requests",
        data={"project_id": "equipment-checkout", "request": "Put the item name in the reminder email."},
    )
    developer = client.get("/developer").get_data(as_text=True)
    request_id = developer.split('name="request_id" value="', 1)[1].split('"', 1)[0]
    recorded = client.post(
        "/decisions",
        data={"request_id": request_id, "action": "accept", "note": "Ship the name in the reminder."},
    )
    assert recorded.status_code == 302

    client_page = client.get("/").get_data(as_text=True)
    assert "Decided" in client_page
    assert "We can do this in the current project." in client_page
    assert "Ship the name in the reminder." in client_page
    assert "Put the item name in the reminder email." in client_page
    assert "Date holds" in client_page
    assert "Same need" in client_page
    assert "UNIQUE_QUOTE_TOKEN" not in client_page
    assert "No drafts waiting." in client.get("/developer").get_data(as_text=True)

    working_readme = (working / "equipment-checkout" / "README.md").read_text(encoding="utf-8")
    assert "Ship the name in the reminder." in working_readme
    assert "date_moved: false" in working_readme
    project = load_project(working / "equipment-checkout")
    assert project.decision_log[-1].note == "Ship the name in the reminder."
    assert (SEED_ROOT / "equipment-checkout" / "README.md").read_text(encoding="utf-8") == seed_before


def test_override_uses_the_developers_outcome(client, working, monkeypatch):
    def fake(project_id, request_text, *, root=None, client=None):
        return Draft(
            project_id=project_id,
            outcome=Outcome.SAME_NEED,
            complexity=Complexity.LOW,
            quotes=("Students reserve equipment",),
            reason="It still sounds like checkout.",
            date_moved=False,
            message="We can do this in the current project.",
        )

    monkeypatch.setattr("scopegate.web.judge_request", fake)
    client.post(
        "/requests",
        data={"project_id": "equipment-checkout", "request": "Sell the equipment instead of lending it."},
    )
    developer = client.get("/developer").get_data(as_text=True)
    request_id = developer.split('name="request_id" value="', 1)[1].split('"', 1)[0]
    client.post(
        "/decisions",
        data={
            "request_id": request_id,
            "action": "override",
            "outcome": "need_changed",
            "note": "This changes what the project is for.",
        },
    )
    page = client.get("/").get_data(as_text=True)
    assert "We should agree on the new need first." in page
    assert "We can do this in the current project." not in page
    saved = load_project(working / "equipment-checkout")
    assert saved.decision_log[-1].outcome is Outcome.NEED_CHANGED
    assert saved.decision_log[-1].date_moved is False


def test_accept_rejected_draft_tells_the_client(client, working, monkeypatch):
    def fake(project_id, request_text, *, root=None, client=None):
        return Draft(
            project_id=project_id,
            outcome=Outcome.REJECTED,
            complexity=Complexity.HIGH,
            quotes=("Students reserve equipment",),
            reason="Playing a game is unrelated to equipment checkout.",
            date_moved=False,
            message="This is not something we can do in this project.",
        )

    monkeypatch.setattr("scopegate.web.judge_request", fake)
    client.post(
        "/requests",
        data={
            "project_id": "equipment-checkout",
            "request": "I want the checkout machine to play minecraft",
        },
    )
    developer = client.get("/developer").get_data(as_text=True)
    assert "rejected" in developer
    assert "Rejected" in developer
    request_id = developer.split('name="request_id" value="', 1)[1].split('"', 1)[0]
    client.post(
        "/decisions",
        data={"request_id": request_id, "action": "accept", "note": "Not this product."},
    )
    page = client.get("/").get_data(as_text=True)
    assert "This is not something we can do in this project." in page
    assert "Not this product." in page
    saved = load_project(working / "equipment-checkout")
    assert saved.decision_log[-1].outcome is Outcome.REJECTED
    assert saved.decision_log[-1].date_moved is False


def test_accept_not_clear_draft_tells_the_client(client, working, monkeypatch):
    def fake(project_id, request_text, *, root=None, client=None):
        return Draft(
            project_id=project_id,
            outcome=Outcome.NOT_CLEAR,
            complexity=Complexity.LOW,
            quotes=(),
            reason="The request does not say what to change.",
            date_moved=False,
            message="The request is not clear enough to decide.",
        )

    monkeypatch.setattr("scopegate.web.judge_request", fake)
    client.post(
        "/requests",
        data={"project_id": "equipment-checkout", "request": "make it good"},
    )
    developer = client.get("/developer").get_data(as_text=True)
    assert "not_clear" in developer
    assert "Not clear" in developer
    request_id = developer.split('name="request_id" value="', 1)[1].split('"', 1)[0]
    client.post(
        "/decisions",
        data={"request_id": request_id, "action": "accept", "note": "Ask what good means."},
    )
    page = client.get("/").get_data(as_text=True)
    assert "The request is not clear enough to decide." in page
    saved = load_project(working / "equipment-checkout")
    assert saved.decision_log[-1].outcome is Outcome.NOT_CLEAR
    assert saved.decision_log[-1].date_moved is False


def test_missing_draft_stays_on_the_developer_page(client):
    missing = client.post(
        "/decisions",
        data={"request_id": "does-not-exist", "action": "accept"},
    )
    assert missing.status_code == 400
    body = missing.get_data(as_text=True)
    assert "no longer waiting" in body
    assert "Review a request" in body


def test_get_decisions_returns_to_the_developer_page(client):
    page = client.get("/decisions")
    assert page.status_code == 302
    assert page.headers["Location"].endswith("/developer")


def test_reset_restores_the_hand_placed_folders(client, working, monkeypatch):
    seed_text = (SEED_ROOT / "equipment-checkout" / "README.md").read_text(encoding="utf-8")

    def fake(project_id, request_text, *, root=None, client=None):
        return Draft(
            project_id=project_id,
            outcome=Outcome.NEW_FEATURE,
            complexity=Complexity.MEDIUM,
            quotes=("A wish list",),
            reason="A wish list is out of scope.",
            date_moved=False,
            message="We can schedule this after the current project is finished.",
        )

    monkeypatch.setattr("scopegate.web.judge_request", fake)
    client.post("/requests", data={"project_id": "equipment-checkout", "request": "Add a wish list."})
    developer = client.get("/developer").get_data(as_text=True)
    request_id = developer.split('name="request_id" value="', 1)[1].split('"', 1)[0]
    client.post(
        "/decisions",
        data={"request_id": request_id, "action": "accept", "note": "After delivery."},
    )
    reset = client.post("/reset")
    assert reset.status_code == 302
    assert (working / "equipment-checkout" / "README.md").read_text(encoding="utf-8") == seed_text
    assert "No requests yet." in client.get("/").get_data(as_text=True)
    assert not (working / "requests.json").exists()


def test_pdf_is_rejected_without_a_decision(client, monkeypatch):
    def fake(*args, **kwargs):
        raise AssertionError("judge_request should not be called")

    monkeypatch.setattr("scopegate.web.judge_request", fake)
    page = client.post(
        "/requests",
        data={
            "project_id": "equipment-checkout",
            "request": "See the attached spec.",
            "attachment": (BytesIO(b"%PDF-1.4 fake"), "spec.pdf"),
        },
        content_type="multipart/form-data",
    )
    body = page.get_data(as_text=True)
    assert page.status_code == 400
    assert "plain-text" in body
    assert "Decided" not in body


def test_decision_log_round_trip(tmp_path: Path):
    original = (SEED_ROOT / "equipment-checkout" / "README.md").read_text(encoding="utf-8")
    once = append_decision(
        original,
        "Put the item name in the reminder email.",
        Outcome.SAME_NEED,
        False,
        "Ship the name in the reminder.",
    )
    twice = append_decision(once, "Add a wish list.", Outcome.NEW_FEATURE, False, "After delivery.")
    folder = tmp_path / "equipment-checkout"
    folder.mkdir()
    for path in (SEED_ROOT / "equipment-checkout").rglob("*"):
        if path.is_file() and path.name != "README.md":
            target = folder / path.relative_to(SEED_ROOT / "equipment-checkout")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    (folder / "README.md").write_text(twice, encoding="utf-8")
    project = load_project(folder)
    assert [item.note for item in project.decision_log] == [
        "Ship the name in the reminder.",
        "After delivery.",
    ]
    assert project.decision_log[0].outcome is Outcome.SAME_NEED
    assert project.decision_log[1].outcome is Outcome.NEW_FEATURE
