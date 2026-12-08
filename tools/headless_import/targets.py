"""Target Collection resolution (sandbox & Desktop Profiles), locks, and WAL-safe copies."""

from __future__ import annotations

import builtins
import fcntl
import hashlib
import io
import json
import os
import pickle
import plistlib
import re
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any, Iterator

from packaging.version import Version


PINNED_ANKI_VERSION = "26.9.4"
SUPPORTED_SCHEMA_VERSION = 18


def prerequisites(anki_app: Path) -> dict[str, str]:
    """Inspect Anki Desktop & Python package versions before backend access."""
    info_path = anki_app / "Contents" / "Info.plist"
    if not info_path.is_file():
        raise ValueError(f"Anki Desktop version cannot be inspected: {info_path}")
    with info_path.open("rb") as handle:
        desktop_version = plistlib.load(handle)["CFBundleShortVersionString"]
    try:
        package_version = version("anki")
    except PackageNotFoundError as exc:
        raise ValueError("Install this tool's requirements in its .venv first.") from exc
    if Version(desktop_version) != Version(package_version):
        raise ValueError(
            f"Anki version mismatch: Desktop {desktop_version}, package {package_version}. "
            "Prepare a matching package in this tool's .venv before backend access."
        )
    if Version(package_version) != Version(PINNED_ANKI_VERSION):
        raise ValueError(
            f"Unsupported Anki package version {package_version}; expected {PINNED_ANKI_VERSION}"
        )
    return {"desktop_version": desktop_version, "package_version": package_version}


def require_desktop_closed() -> None:
    """Fail-closed check ensuring Anki Desktop is not running."""
    running = subprocess.run(
        ["pgrep", "-ifl", r"/[Aa]nki\.app/Contents/|anki-launcher|python.*-m aqt"],
        capture_output=True,
        text=True,
        check=False,
    )
    if running.returncode != 1:
        raise ValueError("Quit Anki Desktop completely before headless Collection operations")


def default_anki_base() -> Path:
    """Return the platform's default Anki2 data directory."""
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "Anki2"
    if sys.platform == "win32":
        appdata = os.environ.get("APPDATA")
        if not appdata:
            raise ValueError("APPDATA is not set; supply --anki-base explicitly")
        return Path(appdata) / "Anki2"
    xdg = os.environ.get("XDG_DATA_HOME")
    return (Path(xdg) if xdg else Path.home() / ".local" / "share") / "Anki2"


class _IgnoredPickleObject:
    """No-op placeholder for non-builtin classes inside Anki's _global prefs blob."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        pass

    def __setstate__(self, state: Any) -> None:
        pass


class _SafePrefsUnpickler(pickle.Unpickler):
    """Restricted unpickler that never executes arbitrary globals from prefs21.db."""

    _SAFE_BUILTINS = {
        "dict",
        "list",
        "tuple",
        "set",
        "frozenset",
        "str",
        "bytes",
        "bytearray",
        "int",
        "float",
        "bool",
        "complex",
    }

    def find_class(self, module: str, name: str) -> Any:
        if module == "builtins" and name in self._SAFE_BUILTINS:
            return getattr(builtins, name)
        return _IgnoredPickleObject


def _safe_unpickle_global(blob: bytes) -> dict[str, Any]:
    try:
        data = _SafePrefsUnpickler(io.BytesIO(blob)).load()
    except Exception as exc:
        raise ValueError(f"Could not read Anki global preferences from prefs21.db: {exc}") from exc
    if not isinstance(data, dict):
        return {}
    return data


def _read_prefs21(base_dir: Path) -> tuple[list[str], str | None]:
    prefs_path = base_dir / "prefs21.db"
    if not prefs_path.is_file() or prefs_path.is_symlink():
        raise ValueError(f"Anki profile registry not found: {prefs_path}")
    conn = sqlite3.connect(prefs_path.as_uri() + "?mode=ro", uri=True, timeout=0)
    try:
        rows = conn.execute("SELECT name, data FROM profiles ORDER BY name").fetchall()
    except sqlite3.Error as exc:
        raise ValueError(f"Could not read Anki profile registry {prefs_path}: {exc}") from exc
    finally:
        conn.close()

    profile_names: list[str] = []
    last_loaded: str | None = None
    for name, blob in rows:
        if name == "_global":
            if isinstance(blob, (bytes, bytearray)):
                meta = _safe_unpickle_global(bytes(blob))
                candidate = meta.get("last_loaded_profile_name")
                if isinstance(candidate, str) and candidate:
                    last_loaded = candidate
        elif isinstance(name, str) and name:
            profile_names.append(name)
    return profile_names, last_loaded


def resolve_profile_target(base_dir: Path, profile_name: str | None) -> dict[str, Any]:
    """Resolve an explicit --profile or Anki Desktop's auto-opened default Profile."""
    resolved_base = base_dir.resolve()
    if not resolved_base.is_dir():
        raise ValueError(f"Anki base directory does not exist: {base_dir}")

    registered, last_loaded = _read_prefs21(resolved_base)

    if profile_name is not None:
        if not profile_name or Path(profile_name).name != profile_name or profile_name in (".", "..", "_global"):
            raise ValueError(f"Invalid Anki Desktop Profile name: {profile_name!r}")
        if profile_name not in registered:
            available = ", ".join(registered) if registered else "(none)"
            raise ValueError(
                f"Unknown Anki Desktop Profile {profile_name!r}. Registered Profiles: {available}"
            )
        chosen = profile_name
        auto_selected = False
    else:
        if last_loaded and last_loaded in registered:
            chosen = last_loaded
        elif len(registered) == 1:
            chosen = registered[0]
        elif not registered:
            raise ValueError(f"No Anki Desktop Profiles found in {resolved_base}")
        else:
            raise ValueError(
                "Cannot determine a single auto-opened Anki Desktop Profile "
                f"(multiple Profiles present: {', '.join(registered)}). "
                "Specify --profile <NAME> or --sandbox <NAME>."
            )
        auto_selected = True

    profile_dir = resolved_base / chosen
    if profile_dir.is_symlink() or not profile_dir.is_dir() or profile_dir.resolve().parent != resolved_base:
        raise ValueError(f"Profile directory is missing or unsafe: {profile_dir}")
    collection = profile_dir / "collection.anki2"
    if not collection.is_file() or collection.is_symlink():
        raise ValueError(f"Profile Collection file is missing: {collection}")

    return {
        "kind": "profile",
        "name": chosen,
        "auto_selected": auto_selected,
        "collection": collection.resolve(),
        "manifest": None,
        "manifest_bytes": b"",
    }


def resolve_sandbox_target(local_root: Path, sandbox_name: str, versions: dict[str, str]) -> dict[str, Any]:
    """Validate and resolve a tool-created sandbox Collection."""
    if not re.fullmatch(r"sandbox-[a-zA-Z0-9_-]+", sandbox_name):
        raise ValueError("Select a sandbox-* name, not a Collection path")
    root = local_root.resolve()
    sandbox = root / sandbox_name
    if sandbox.is_symlink() or sandbox.resolve().parent != root:
        raise ValueError("Sandbox must be a real direct child of this tool's .local folder")
    collection = sandbox / "collection.anki2"
    manifest_path = sandbox / "manifest.json"
    if not collection.is_file() or collection.is_symlink() or not manifest_path.is_file() or manifest_path.is_symlink():
        raise ValueError("Expected an existing tool-created sandbox Collection")
    manifest_bytes = manifest_path.read_bytes()
    manifest = json.loads(manifest_bytes.decode("utf-8"))
    if Path(manifest["collection"]).resolve() != collection.resolve() or "baseline" not in manifest:
        raise ValueError("Sandbox manifest does not identify this Collection")
    if (
        Version(manifest["package_version"]) != Version(versions["package_version"])
        or Version(manifest["desktop_version"]) != Version(versions["desktop_version"])
    ):
        raise ValueError("Sandbox manifest version mismatch")
    return {
        "kind": "sandbox",
        "name": sandbox_name,
        "auto_selected": False,
        "collection": collection.resolve(),
        "manifest": manifest,
        "manifest_bytes": manifest_bytes,
    }


def _lock_path_for(collection: Path) -> Path:
    digest = hashlib.sha256(str(collection.resolve()).encode("utf-8")).hexdigest()[:24]
    return Path(tempfile.gettempdir()) / f"anki-headless-import-{digest}.lock"


@contextmanager
def collection_access(
    *,
    local_root: Path,
    anki_app: Path,
    sandbox_name: str | None = None,
    profile_name: str | None = None,
    anki_base: Path | None = None,
) -> Iterator[tuple[dict[str, Any], dict[str, str]]]:
    """Validate prerequisites, target Collection, Desktop-closed state, and exclusive updater lock."""
    if sandbox_name and profile_name:
        raise ValueError("Specify either --sandbox or --profile, not both")

    versions = prerequisites(anki_app)
    if sandbox_name is not None:
        target = resolve_sandbox_target(local_root, sandbox_name, versions)
    else:
        base = anki_base if anki_base is not None else default_anki_base()
        target = resolve_profile_target(base, profile_name)

    require_desktop_closed()
    lock_file = _lock_path_for(target["collection"])
    with lock_file.open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError("Another headless import operation is already running for this Collection") from exc
        yield target, versions


def copy_database(source_path: Path, destination_path: Path) -> None:
    """Create a WAL-consistent disposable SQLite copy without forcing a source checkpoint."""
    def progress(status: int, _remaining: int, _total: int) -> None:
        if status in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
            raise ValueError("Collection is locked; operation stopped")

    source = sqlite3.connect(source_path.as_uri() + "?mode=ro", uri=True, timeout=0)
    try:
        destination = sqlite3.connect(destination_path)
        try:
            source.backup(destination, progress=progress)
        finally:
            destination.close()
    finally:
        source.close()


def database_state(path: Path) -> str:
    """Hash a single read-only transaction (including committed WAL) and verify schema version 18."""
    db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=0)
    try:
        db.create_collation("unicase", lambda a, b: (a > b) - (a < b))
        db.execute("begin")
        row = db.execute("select ver from col").fetchone()
        if row != (SUPPORTED_SCHEMA_VERSION,):
            raise ValueError(
                f"Unsupported Collection schema version {row[0] if row else None}; "
                f"expected {SUPPORTED_SCHEMA_VERSION} (migrations are excluded)"
            )
        digest = hashlib.sha256()
        for statement in db.iterdump():
            digest.update(statement.encode("utf-8"))
            digest.update(b"\n")
        return digest.hexdigest()
    finally:
        db.close()


def native_database_state(col: Any) -> str:
    """Hash complete database evidence while Anki holds the native Collection lock."""
    schema = col.db.all("select type, name, tbl_name, sql from sqlite_master order by type, name")
    evidence: list[Any] = [schema]
    for kind, name, _table, _sql in schema:
        if kind == "table":
            quoted = '"' + name.replace('"', '""') + '"'
            evidence.append([name, sorted(col.db.all(f"select * from {quoted}"), key=repr)])
    return hashlib.sha256(
        json.dumps(evidence, default=lambda value: value.hex(), ensure_ascii=False).encode("utf-8")
    ).hexdigest()


def validate_media(collection: Path, media_names: set[str]) -> tuple[Path, str]:
    """Verify every referenced media file exists in collection.media and return a content digest."""
    media_dir = collection.parent / "collection.media"
    if media_dir.is_symlink():
        raise ValueError("Target collection.media directory must not be a symlink")
    digest = hashlib.sha256()
    for name in sorted(media_names):
        media = media_dir / name
        if Path(name).name != name or media.is_symlink() or not media.is_file():
            raise ValueError(f"Missing or unsupported target media reference: {name}")
        digest.update(name.encode("utf-8"))
        digest.update(hashlib.sha256(media.read_bytes()).digest())
    return media_dir, digest.hexdigest()


def create_sandbox(local_root: Path, anki_app: Path) -> dict[str, Any]:
    """Create a fresh synthetic tool-managed sandbox Collection."""
    versions = prerequisites(anki_app)
    from anki.collection import Collection

    local_root.mkdir(parents=True, exist_ok=True)
    sandbox = Path(tempfile.mkdtemp(prefix="sandbox-", dir=local_root))
    collection_path = sandbox / "collection.anki2"
    col = Collection(str(collection_path))
    try:
        source = col.decks.add_normal_deck_with_name("Preview Sandbox::Source")
        target = col.decks.add_normal_deck_with_name("Preview Sandbox::Target")
        model = col.models.new("Headless_Preview_Fixture")
        for field_name in ("CustomID", "Text", "Extra"):
            col.models.add_field(model, col.models.new_field(field_name))
        primary = col.models.new_template("Primary")
        primary["qfmt"] = "{{Text}}"
        primary["afmt"] = "{{FrontSide}}<hr>{{Extra}}"
        col.models.add_template(model, primary)
        conditional = col.models.new_template("Conditional")
        conditional["qfmt"] = "{{#Extra}}{{Extra}}{{/Extra}}"
        conditional["afmt"] = "{{Text}}"
        col.models.add_template(model, conditional)
        created = col.models.add_dict(model)
        model = col.models.get(created.id)
        if model is None:
            raise ValueError("Created synthetic Note Type could not be retrieved.")

        managed = col.new_note(model)
        managed["CustomID"] = "001_0001"
        managed["Text"] = "Existing <b>synthetic</b> content"
        managed.tags = ["personal", "old_tag"]
        col.add_note(managed, source.id)
        card = col.get_card(col.card_ids_of_note(managed.id)[0])
        card.start_timer()
        col.sched.answerCard(card, 3)

        unrelated = col.new_note(model)
        unrelated["CustomID"] = "unmanaged_0001"
        unrelated["Text"] = "Unrelated synthetic Note: preserve me"
        col.add_note(unrelated, target.id)
        baseline = {
            "note_id": managed.id,
            "guid": managed.guid,
            "card_ids": list(col.card_ids_of_note(managed.id)),
            "tags": sorted(col.get_note(managed.id).tags),
            "review_history_rows": col.db.all("select * from revlog order by id"),
            "unrelated_note_id": unrelated.id,
        }
        report = {
            **versions,
            "sandbox": sandbox.name,
            "collection": str(collection_path),
            "media_directory": col.media.dir(),
            "note_type": model["name"],
            "ordinary_fields": [field["name"] for field in model["flds"]],
            "deck_candidates": [
                {"name": col.decks.get(source.id)["name"], "id": source.id},
                {"name": col.decks.get(target.id)["name"], "id": target.id},
            ],
            "baseline": baseline,
            "desktop_profile_registered": False,
        }
    finally:
        col.close()

    col = Collection(str(collection_path))
    try:
        note = col.get_note(baseline["note_id"])
        if (
            note.guid != baseline["guid"]
            or list(col.card_ids_of_note(note.id)) != baseline["card_ids"]
            or sorted(note.tags) != baseline["tags"]
            or col.db.all("select * from revlog order by id") != baseline["review_history_rows"]
        ):
            raise ValueError("Synthetic baseline did not persist after reopening.")
    finally:
        col.close()
    report["persistence_verified"] = True
    (sandbox / "manifest.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return report
