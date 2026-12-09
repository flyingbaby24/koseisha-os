"""Shared paths and helpers for the Knowledge Archive tools (standard library only)."""
from __future__ import annotations

import hashlib
import contextlib
import json
import os
import pathlib

REPO = pathlib.Path(__file__).resolve().parents[2]
ARCHIVE = REPO / "archive"
CONTENT = ARCHIVE / "content"
ARTICLES = CONTENT / "articles"
META = ARCHIVE / "meta"
OUT = REPO / "docs" / "archive"
MEDIA = OUT / "media"


def config() -> dict:
    return json.loads((ARCHIVE / "config.json").read_text(encoding="utf-8"))


def read_json(path: pathlib.Path, default=None):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: pathlib.Path, data, compact: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if compact:
        text = json.dumps(data, ensure_ascii=False, separators=(",", ":"), sort_keys=False)
    else:
        text = json.dumps(data, ensure_ascii=False, indent=1, sort_keys=False)
    write_text(path, text + "\n")


def write_text(path: pathlib.Path, text: str) -> None:
    """Write UTF-8 with LF newlines; skip the write when nothing changed."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data = text.encode("utf-8")
    if path.exists() and path.read_bytes() == data:
        return
    path.write_bytes(data)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: pathlib.Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def imports_dir(cli_value: str | None = None) -> pathlib.Path:
    """Where export ZIPs are dropped. Never inside the published tree."""
    if cli_value:
        return pathlib.Path(cli_value)
    env = os.environ.get("JINN_IMPORTS_DIR")
    if env:
        return pathlib.Path(env)
    windows_default = pathlib.Path(config()["imports_dir_default_windows"])
    if os.name == "nt" and windows_default.exists():
        return windows_default
    return REPO / "imports"


def private_dir(imports: pathlib.Path) -> pathlib.Path:
    """Raw XML, drafts, quarantine, snapshots and logs. Must stay out of Git and out of docs/."""
    path = imports / config()["private_dir_name"]
    resolved = path.resolve()
    if OUT.resolve() in resolved.parents or resolved == OUT.resolve() or (REPO / "docs").resolve() in resolved.parents:
        raise SystemExit("The private directory must not live inside docs/.")
    return path


@contextlib.contextmanager
def import_lock(lock_path=None):
    """The OS releases this lock even when an importer is interrupted."""
    path = lock_path or REPO / ".archive-import.lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as lock:
        try:
            if os.name == "nt":
                import msvcrt
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            raise SystemExit("Another Knowledge Archive import is in progress.") from error
        yield
