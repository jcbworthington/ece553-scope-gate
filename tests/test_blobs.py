"""Blob working copy with a fake container. Azure is not called."""

from io import BytesIO
from pathlib import Path

import pytest

from scopegate.blobs import CONNECTION_ENV, MemoryBlobs
from scopegate.model import Complexity, Outcome
from scopegate.prompt import Draft
from scopegate.seed import SEED_ROOT
from scopegate.web import create_app


def seed_blobs(*project_ids: str) -> MemoryBlobs:
    blobs: dict[str, bytes] = {}
    for project_id in project_ids:
        root = SEED_ROOT / project_id
        for path in root.rglob("*"):
            if not path.is_file():
                continue
            relative = path.relative_to(root).as_posix()
            blobs[f"{project_id}/{relative}"] = path.read_bytes()
    return MemoryBlobs(blobs)


@pytest.fixture
def blobs():
    return seed_blobs("equipment-checkout", "lab-room-booking")


@pytest.fixture
def app(tmp_path: Path, blobs: MemoryBlobs):
    return create_app(
        seed_root=SEED_ROOT,
        working_root=tmp_path / "local-working",
        connection_string="fake-connection-not-used",
        blob_client=blobs,
        cache_root=tmp_path / "cache",
    )


@pytest.fixture
def client(app):
    return app.test_client()


def test_unset_connection_string_keeps_the_local_working_copy(tmp_path: Path, monkeypatch):
    monkeypatch.delenv(CONNECTION_ENV, raising=False)
    called = {"list": 0}

    class Boom:
        def list_names(self):
            called["list"] += 1
            raise AssertionError("blob client was used")

    local = tmp_path / "working"
    app = create_app(
        seed_root=SEED_ROOT,
        working_root=local,
        connection_string="",
        blob_client=Boom(),
    )
    page = app.test_client().get("/")
    body = page.get_data(as_text=True)
    assert 'value="equipment-checkout"' in body
    assert 'value="lab-room-booking"' in body
    assert 'value="staff-directory"' in body
    assert (local / "equipment-checkout" / "README.md").is_file()
    assert called["list"] == 0
    assert "fake-connection" not in body


def test_dropdown_reads_hand_placed_blobs_and_judge_sees_one_folder(client, blobs, monkeypatch):
    seen = {}

    def fake(project_id, request_text, *, root=None, client=None):
        seen["project_id"] = project_id
        seen["root"] = root
        seen["request_text"] = request_text
        return Draft(
            project_id=project_id,
            outcome=Outcome.SAME_NEED,
            complexity=Complexity.LOW,
            quotes=("the reminder includes the reservation time",),
            reason="The reminder is already required.",
            date_moved=False,
            message="We can do this in the current project.",
        )

    monkeypatch.setattr("scopegate.web.judge_request", fake)
    page = client.get("/")
    assert 'value="equipment-checkout"' in page.get_data(as_text=True)
    assert 'value="staff-directory"' in page.get_data(as_text=True)
    assert "fake-connection-not-used" not in page.get_data(as_text=True)
    blobs.downloads = []
    posted = client.post(
        "/requests",
        data={
            "project_id": "equipment-checkout",
            "request": "Put the item name in the reminder email.",
            "attachment": (BytesIO(b"camera"), "note.txt"),
        },
        content_type="multipart/form-data",
    )
    assert posted.status_code == 302
    assert seen["project_id"] == "equipment-checkout"
    assert (seen["root"] / "equipment-checkout" / "README.md").is_file()
    assert not (seen["root"] / "lab-room-booking").exists()
    assert seen["request_text"]
    assert all(name.startswith("equipment-checkout/") for name in blobs.downloads)
    assert any(name.startswith("uploads/") and name.endswith("/note.txt") for name in blobs.blobs)


def test_decision_updates_only_that_readme_blob_and_reset_restores_the_seed(client, blobs, monkeypatch):
    seed_readme = (SEED_ROOT / "equipment-checkout" / "README.md").read_bytes()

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
    page = client.get("/developer").get_data(as_text=True)
    request_id = page.split('name="request_id" value="', 1)[1].split('"', 1)[0]
    client.post(
        "/decisions",
        data={"request_id": request_id, "action": "accept", "note": "After delivery."},
    )
    updated = blobs.blobs["equipment-checkout/README.md"]
    assert b"After delivery." in updated
    assert updated != seed_readme
    assert (SEED_ROOT / "equipment-checkout" / "README.md").read_bytes() == seed_readme
    assert "requests.json" in blobs.blobs

    client.post("/reset")
    assert blobs.blobs["equipment-checkout/README.md"] == seed_readme
    assert "requests.json" not in blobs.blobs
    assert not any(name.startswith("uploads/") for name in blobs.blobs)
    assert "lab-room-booking/README.md" in blobs.blobs
    assert "staff-directory/README.md" in blobs.blobs


def test_missing_packaged_seed_is_uploaded_without_clobbering(tmp_path: Path):
    blobs = seed_blobs("equipment-checkout", "lab-room-booking")
    original = blobs.blobs["equipment-checkout/README.md"]
    app = create_app(
        seed_root=SEED_ROOT,
        working_root=tmp_path / "local",
        connection_string="fake-connection-not-used",
        blob_client=blobs,
        cache_root=tmp_path / "cache",
    )
    body = app.test_client().get("/").get_data(as_text=True)
    assert 'value="staff-directory"' in body
    assert "staff-directory/README.md" in blobs.blobs
    assert blobs.blobs["equipment-checkout/README.md"] == original


def test_reset_copies_packaged_seeds_into_the_blob_store(monkeypatch, tmp_path: Path):
    blobs = seed_blobs("equipment-checkout")
    blobs.upload("uploads/old/note.txt", b"hello")
    app = create_app(
        seed_root=SEED_ROOT,
        working_root=tmp_path / "local",
        connection_string="fake-connection-not-used",
        blob_client=blobs,
        cache_root=tmp_path / "cache",
    )

    def fake(*args, **kwargs):
        raise AssertionError("reset does not judge a request")

    monkeypatch.setattr("scopegate.web.judge_request", fake)
    reset = app.test_client().post("/reset")
    assert reset.status_code == 302
    names = set(blobs.list_names())
    assert "equipment-checkout/README.md" in names
    assert "lab-room-booking/README.md" in names
    assert "staff-directory/README.md" in names
    assert not any(name.startswith("uploads/") for name in names)
    home = app.test_client().get("/")
    body = home.get_data(as_text=True)
    assert 'value="equipment-checkout"' in body
    assert 'value="lab-room-booking"' in body
    assert 'value="staff-directory"' in body


def test_empty_blob_store_is_seeded_on_first_list(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("APP_DEBUG", raising=False)
    blobs = MemoryBlobs()
    app = create_app(
        seed_root=SEED_ROOT,
        working_root=tmp_path / "local",
        connection_string="fake-connection-not-used",
        blob_client=blobs,
        cache_root=tmp_path / "cache",
    )
    page = app.test_client().get("/")
    body = page.get_data(as_text=True)
    assert page.status_code == 200
    assert 'value="equipment-checkout"' in body
    assert 'value="lab-room-booking"' in body
    assert 'value="staff-directory"' in body
    assert "equipment-checkout/README.md" in blobs.blobs
    assert "lab-room-booking/README.md" in blobs.blobs
    assert "staff-directory/README.md" in blobs.blobs
