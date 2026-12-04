"""Azure Linux host: cwd, seed folders, gunicorn factory, PORT. No cloud calls."""

from pathlib import Path

from scopegate.seed import SEED_ROOT
from scopegate.web import create_app

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_pages_load_when_cwd_is_not_the_repo(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("AZURE_STORAGE_CONNECTION_STRING", raising=False)
    monkeypatch.delenv("WEBSITE_INSTANCE_ID", raising=False)
    monkeypatch.chdir(tmp_path)
    app = create_app(seed_root=SEED_ROOT, working_root=tmp_path / "working")
    home = app.test_client().get("/")
    developer = app.test_client().get("/developer")
    assert home.status_code == 200
    assert developer.status_code == 200
    body = home.get_data(as_text=True)
    assert 'value="equipment-checkout"' in body
    assert 'value="lab-room-booking"' in body


def test_azure_instance_writes_working_copy_under_home(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("AZURE_STORAGE_CONNECTION_STRING", raising=False)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.setenv("WEBSITE_INSTANCE_ID", "azure-test-instance")
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.chdir(elsewhere)
    app = create_app()
    page = app.test_client().get("/")
    assert page.status_code == 200
    assert 'value="equipment-checkout"' in page.get_data(as_text=True)
    working = tmp_path / "home" / "data" / "working" / "equipment-checkout" / "README.md"
    assert working.is_file()


def test_bad_storage_connection_falls_back_to_seed_folders(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("AZURE_STORAGE_CONNECTION_STRING", "not-a-real-connection-string")
    app = create_app(seed_root=SEED_ROOT, working_root=tmp_path / "working")
    page = app.test_client().get("/")
    assert page.status_code == 200
    assert 'value="equipment-checkout"' in page.get_data(as_text=True)


def test_startup_script_uses_factory_chdir_and_port():
    text = (REPO_ROOT / "startup.sh").read_text(encoding="utf-8")
    assert "scopegate.web:create_app()" in text
    assert "--chdir" in text
    assert "PORT" in text
    assert "WEBSITES_PORT" in text
    assert "python -m gunicorn" in text
    assert "0.0.0.0" in text
