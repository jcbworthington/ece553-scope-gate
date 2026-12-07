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
    assert 'value="staff-directory"' in body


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


def test_startup_script_activates_antenv_and_serves_app_app():
    text = (REPO_ROOT / "startup.sh").read_text(encoding="utf-8")
    assert "app:app" in text
    assert "scopegate.web:create_app()" not in text
    assert "/antenv/bin/activate" in text
    assert "${HOME}/antenv/bin/activate" in text
    assert "--chdir" in text
    assert "PORT" in text
    assert "WEBSITES_PORT" in text
    assert "gunicorn" in text
    assert "0.0.0.0" in text
    assert "--timeout 600" in text


def test_app_py_serves_app_app_not_the_factory():
    source = (REPO_ROOT / "app.py").read_text(encoding="utf-8")
    assert "scopegate.web:create_app()" not in source
    assert '"app:app"' in source or "'app:app'" in source


def test_gunicorn_is_in_requirements():
    text = (REPO_ROOT / "requirements.txt").read_text(encoding="utf-8")
    assert "gunicorn" in text


def test_packaged_seeds_are_in_the_repo():
    assert (SEED_ROOT / "equipment-checkout" / "README.md").is_file()
    assert (SEED_ROOT / "lab-room-booking" / "README.md").is_file()
    assert (SEED_ROOT / "staff-directory" / "README.md").is_file()


def test_empty_existing_working_dir_is_seeded(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("AZURE_STORAGE_CONNECTION_STRING", raising=False)
    monkeypatch.delenv("WEBSITE_INSTANCE_ID", raising=False)
    working = tmp_path / "working"
    working.mkdir()
    app = create_app(seed_root=SEED_ROOT, working_root=working)
    page = app.test_client().get("/")
    body = page.get_data(as_text=True)
    assert page.status_code == 200
    assert 'value="equipment-checkout"' in body
    assert 'value="lab-room-booking"' in body
    assert 'value="staff-directory"' in body
    assert (working / "equipment-checkout" / "README.md").is_file()
    assert (working / "lab-room-booking" / "README.md").is_file()
    assert (working / "staff-directory" / "README.md").is_file()


def test_local_reset_restores_both_seed_folders(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("AZURE_STORAGE_CONNECTION_STRING", raising=False)
    working = tmp_path / "working"
    app = create_app(seed_root=SEED_ROOT, working_root=working)
    client = app.test_client()
    assert client.get("/").status_code == 200
    (working / "lab-room-booking").rename(tmp_path / "removed-lab")
    restored = client.get("/").get_data(as_text=True)
    assert 'value="lab-room-booking"' in restored
    reset = client.post("/reset")
    assert reset.status_code == 302
    body = client.get("/").get_data(as_text=True)
    assert 'value="equipment-checkout"' in body
    assert 'value="lab-room-booking"' in body
    assert 'value="staff-directory"' in body


def test_health_does_not_load_working_copies(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("AZURE_STORAGE_CONNECTION_STRING", raising=False)
    monkeypatch.delenv("WEBSITE_INSTANCE_ID", raising=False)
    working = tmp_path / "working"
    app = create_app(seed_root=SEED_ROOT, working_root=working)
    client = app.test_client()
    page = client.get("/health")
    assert page.status_code == 200
    assert page.get_json() == {"ok": True}
    assert not working.exists()
    home = client.get("/")
    assert home.status_code == 200
    assert working.exists()


def test_importing_app_module_does_not_create_working_copy(monkeypatch):
    monkeypatch.delenv("AZURE_STORAGE_CONNECTION_STRING", raising=False)
    monkeypatch.delenv("WEBSITE_INSTANCE_ID", raising=False)
    monkeypatch.chdir(REPO_ROOT)
    import importlib
    import sys

    sys.modules.pop("app", None)
    module = importlib.import_module("app")
    assert callable(module.app)
    source = (REPO_ROOT / "app.py").read_text(encoding="utf-8")
    assert "\napp = create_app()" not in source
    assert "app = _LazyApp()" in source


def test_workflow_does_not_set_startup_command():
    text = (REPO_ROOT / ".github/workflows/main_scope-gate-jw.yml").read_text(encoding="utf-8")
    assert "startup-command" not in text
    assert "chmod +x startup.sh" in text
    assert "data/projects/equipment-checkout/README.md" in text
    assert "data/projects/staff-directory/README.md" in text
    assert "data/projects/**" in text


def test_health_survives_workspace_and_azure_sdk_failure(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("AZURE_STORAGE_CONNECTION_STRING", raising=False)
    monkeypatch.delenv("APP_DEBUG", raising=False)

    def boom(*args, **kwargs):
        raise ImportError("No module named 'azure.storage.blob'")

    monkeypatch.setattr("scopegate.blobs.workspace_from_env", boom)
    app = create_app(seed_root=SEED_ROOT, working_root=tmp_path / "working")
    client = app.test_client()
    page = client.get("/health")
    assert page.status_code == 200
    assert page.get_json() == {"ok": True}
    home = client.get("/")
    assert home.status_code == 200
    assert "could not be loaded" in home.get_data(as_text=True)


def test_app_debug_returns_exception_text(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("APP_DEBUG", "1")
    monkeypatch.setenv("AZURE_STORAGE_CONNECTION_STRING", "AccountKey=unit-test-secret")
    app = create_app(seed_root=SEED_ROOT, working_root=tmp_path / "working")

    @app.route("/boom", methods=["GET"])
    def boom():
        raise RuntimeError("unit-test-boom AccountKey=unit-test-secret")

    page = app.test_client().get("/boom")
    body = page.get_data(as_text=True)
    assert page.status_code == 500
    assert "RuntimeError" in body
    assert "unit-test-boom" in body
    assert "AccountKey=unit-test-secret" not in body
    assert "[AZURE_STORAGE_CONNECTION_STRING]" in body


def test_app_debug_off_hides_exception_text(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("APP_DEBUG", raising=False)
    app = create_app(seed_root=SEED_ROOT, working_root=tmp_path / "working")

    @app.route("/boom", methods=["GET"])
    def boom():
        raise RuntimeError("unit-test-boom")

    page = app.test_client().get("/boom")
    body = page.get_data(as_text=True)
    assert page.status_code == 500
    assert "unit-test-boom" not in body
    assert "Internal Server Error" in body
