"""Working files in Azure Blob Storage, or on disk when no connection string is set.

Project folders are placed in the container by hand. One blob per file, using
the same relative paths as the seed folders. This module does not create a
project that is not already there, and it does not log the connection string.
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from scopegate.model import Outcome, RecordError
from scopegate.seed import (
    iter_seed_files,
    load_project,
    load_projects,
    locate_seed_root,
    packaged_project_ids,
)
from scopegate.working import (
    default_working_root,
    ensure_working,
    load_requests,
    project_ids,
    record_decision,
    reset_working,
    save_requests,
)

CONNECTION_ENV = "AZURE_STORAGE_CONNECTION_STRING"
CONTAINER_ENV = "AZURE_STORAGE_CONTAINER"
DEFAULT_CONTAINER = "scope-projects"
REQUESTS_BLOB = "requests.json"
UPLOAD_PREFIX = "uploads/"


class LocalWorkspace:
    """The working copy under data/working. Used when the connection string is unset."""

    def __init__(self, seed: Path, dest: Path):
        self.seed = seed
        self.dest = dest

    def prepare(self) -> Path:
        try:
            self.dest = ensure_working(self.seed, self.dest)
            return self.dest
        except OSError:
            fallback = Path(tempfile.gettempdir()) / "scopegate-working"
            self.dest = ensure_working(self.seed, fallback)
            return self.dest

    def project_ids(self) -> list[str]:
        return project_ids(self.prepare())

    def projects(self):
        folder = self.prepare()
        return [project for project in load_projects(folder) if project.id in project_ids(folder)]

    def judge_root(self, project_id: str) -> Path:
        root = self.prepare()
        if project_id not in project_ids(root):
            raise RecordError(
                f"No hand-placed project folder named {project_id}. "
                "The app does not create projects."
            )
        return root

    def requests(self) -> list[dict]:
        return load_requests(self.prepare())

    def save_requests(self, rows: list[dict]) -> None:
        save_requests(self.prepare(), rows)

    def project_for_rule(self, project_id: str):
        return load_project(self.prepare() / project_id)

    def record(self, project_id: str, summary: str, outcome: Outcome, date_moved: bool, note: str) -> str:
        return record_decision(self.prepare(), project_id, summary, outcome, date_moved, note)

    def save_upload(self, request_id: str, name: str, data: bytes) -> None:
        return None

    def reset(self) -> None:
        try:
            self.dest = reset_working(self.seed, self.dest)
        except OSError:
            home = Path(os.environ.get("HOME") or tempfile.gettempdir())
            self.dest = reset_working(self.seed, home / "data" / "working")


class BlobWorkspace:
    """Blobs named like equipment-checkout/README.md. Uploads live under uploads/."""

    def __init__(self, client, seed: Path, cache: Path | None = None):
        self.client = client
        self.seed = seed
        self.cache = cache or Path(tempfile.mkdtemp(prefix="scopegate-blobs-"))

    def _listed_project_ids(self) -> list[str]:
        try:
            names = self.client.list_names()
        except Exception as exc:
            raise RecordError("Could not list project folders in Azure Blob Storage.") from exc
        found = []
        for name in names:
            if name.startswith(UPLOAD_PREFIX) or not name.endswith("/README.md"):
                continue
            project_id = name[: -len("/README.md")]
            if project_id and "/" not in project_id and project_id not in {".", ".."}:
                found.append(project_id)
        return sorted(set(found))

    def _copy_packaged_seeds(self) -> None:
        for project_id in packaged_project_ids(self.seed):
            for name, data in iter_seed_files(self.seed, project_id):
                self.client.upload(name, data)

    def ensure_seeded(self) -> None:
        """Upload packaged seeds that are missing. Leave existing project blobs alone."""
        try:
            existing = set(self._listed_project_ids())
        except RecordError:
            existing = set()
        for project_id in packaged_project_ids(self.seed):
            if project_id in existing:
                continue
            for name, data in iter_seed_files(self.seed, project_id):
                self.client.upload(name, data)

    def project_ids(self) -> list[str]:
        self.ensure_seeded()
        return self._listed_project_ids()

    def projects(self):
        choices = []
        for project_id in self.project_ids():
            parent = self._materialize(project_id)
            choices.append(load_project(parent / project_id))
        return choices

    def judge_root(self, project_id: str) -> Path:
        if project_id not in self.project_ids():
            raise RecordError(
                f"No hand-placed project folder named {project_id}. "
                "The app does not create projects."
            )
        return self._materialize(project_id)

    def requests(self) -> list[dict]:
        try:
            names = set(self.client.list_names())
        except Exception as exc:
            raise RecordError("Could not list project folders in Azure Blob Storage.") from exc
        if REQUESTS_BLOB not in names:
            return []
        try:
            raw = json.loads(self.client.download(REQUESTS_BLOB).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise RecordError("The request list is not valid JSON.") from exc
        if not isinstance(raw, dict) or not isinstance(raw.get("requests"), list):
            raise RecordError("The request list is not valid JSON.")
        return raw["requests"]

    def save_requests(self, rows: list[dict]) -> None:
        payload = json.dumps({"requests": rows}, indent=2) + "\n"
        self.client.upload(REQUESTS_BLOB, payload.encode("utf-8"))

    def project_for_rule(self, project_id: str):
        return load_project(self.judge_root(project_id) / project_id)

    def record(self, project_id: str, summary: str, outcome: Outcome, date_moved: bool, note: str) -> str:
        parent = self.judge_root(project_id)
        message = record_decision(parent, project_id, summary, outcome, date_moved, note)
        readme = parent / project_id / "README.md"
        self.client.upload(f"{project_id}/README.md", readme.read_bytes())
        return message

    def save_upload(self, request_id: str, name: str, data: bytes) -> None:
        safe = Path(name).name
        if not safe or safe in {".", ".."} or safe != name:
            raise RecordError("The attached file name is not valid.")
        self.client.upload(f"{UPLOAD_PREFIX}{request_id}/{safe}", data)

    def reset(self) -> None:
        """Copy packaged seeds into the live container and drop uploads/requests."""
        self._copy_packaged_seeds()
        try:
            names = list(self.client.list_names())
        except Exception as exc:
            raise RecordError("Could not list project folders in Azure Blob Storage.") from exc
        for name in names:
            if name.startswith(UPLOAD_PREFIX) or name == REQUESTS_BLOB:
                self.client.delete(name)

    def _materialize(self, project_id: str) -> Path:
        parent = self.cache / project_id
        if parent.exists():
            import shutil

            shutil.rmtree(parent)
        folder = parent / project_id
        prefix = f"{project_id}/"
        found = False
        for name in self.client.list_names():
            if not name.startswith(prefix) or name.endswith("/"):
                continue
            found = True
            target = folder / name[len(prefix) :]
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(self.client.download(name))
        if not found or not (folder / "README.md").is_file():
            raise RecordError(
                f"No hand-placed project folder named {project_id}. "
                "The app does not create projects."
            )
        return parent


class MemoryBlobs:
    """In-memory stand-in for a container. Tests use this instead of Azure."""

    def __init__(self, blobs: dict[str, bytes] | None = None):
        self.blobs = dict(blobs or {})
        self.downloads: list[str] = []

    def list_names(self) -> list[str]:
        return sorted(self.blobs)

    def download(self, name: str) -> bytes:
        self.downloads.append(name)
        try:
            return self.blobs[name]
        except KeyError as exc:
            raise RecordError(f"Blob not found: {name}") from exc

    def upload(self, name: str, data: bytes) -> None:
        self.blobs[name] = data

    def delete(self, name: str) -> None:
        self.blobs.pop(name, None)


def azure_container(connection: str, container: str):
    """Build a container client. The connection string is not included in errors."""
    try:
        from azure.storage.blob import BlobServiceClient
    except ImportError as exc:
        raise RecordError(
            "Install azure-storage-blob before using AZURE_STORAGE_CONNECTION_STRING."
        ) from exc
    service = BlobServiceClient.from_connection_string(connection)
    container_client = service.get_container_client(container)
    try:
        container_client.create_container()
    except Exception:
        pass

    class _Container:
        def list_names(self) -> list[str]:
            return [blob.name for blob in container_client.list_blobs()]

        def download(self, name: str) -> bytes:
            return container_client.download_blob(name).readall()

        def upload(self, name: str, data: bytes) -> None:
            container_client.upload_blob(name, data, overwrite=True)

        def delete(self, name: str) -> None:
            container_client.delete_blob(name)

    return _Container()


def workspace_from_env(
    seed: Path | None = None,
    dest: Path | None = None,
    *,
    connection_string: str | None = None,
    blob_client=None,
    cache: Path | None = None,
):
    """Local data/working when the connection string is empty. Otherwise blobs."""
    seed = seed or locate_seed_root()
    dest = dest or default_working_root()
    if connection_string is None:
        connection_string = os.environ.get(CONNECTION_ENV, "")
    if not connection_string.strip():
        return LocalWorkspace(seed, dest)
    if blob_client is not None:
        return BlobWorkspace(blob_client, seed, cache)
    try:
        container = os.environ.get(CONTAINER_ENV, DEFAULT_CONTAINER).strip() or DEFAULT_CONTAINER
        client = azure_container(connection_string.strip(), container)
        return BlobWorkspace(client, seed, cache)
    except Exception:
        # Invalid connection string or missing SDK: serve local seeds. Do not probe blobs here.
        return LocalWorkspace(seed, dest)
