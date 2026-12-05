"""Tiny atomic JSON store helper for Maya's offline memory files.

Shared by small feature stores (check-ins, focus sessions). Path rules match
``store.py``: the folder comes from ``settings.yaml`` (``memory.offline``) and
tests can override the file with an environment variable.
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from ..config import PROJECT_ROOT, load_settings

DEFAULT_OFFLINE_MEMORY = "memory/offline"


def offline_memory_dir() -> Path:
    """Resolve ``memory.offline`` from settings (falls back to the default)."""
    try:
        settings = load_settings()
    except Exception:  # pragma: no cover - config must never crash a store
        settings = {}
    memory = settings.get("memory") if isinstance(settings, dict) else None
    if isinstance(memory, dict) and memory.get("offline"):
        value = str(memory["offline"])
    elif isinstance(settings, dict):
        value = str(settings.get("memory_offline") or DEFAULT_OFFLINE_MEMORY)
    else:
        value = DEFAULT_OFFLINE_MEMORY
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = PROJECT_ROOT / "MAYA AI" / path
    return path


def resolve_store(env_var: str, filename: str) -> Path:
    """Active store file: environment override wins, else offline memory."""
    override = os.environ.get(env_var, "").strip()
    if override:
        return Path(override).expanduser()
    return offline_memory_dir() / filename


def load_json(path: Path, default: Any) -> Any:
    """Read JSON, returning ``default`` for a missing or corrupt file."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def save_json(path: Path, data: Any) -> bool:
    """Atomic write; returns False instead of raising."""
    tmp_name = ""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(
            prefix=".maya-", suffix=".tmp", dir=str(path.parent)
        )
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, path)
        return True
    except (OSError, ValueError, TypeError):
        try:
            if tmp_name and os.path.exists(tmp_name):
                os.unlink(tmp_name)
        except OSError:
            pass
        return False


__all__ = ["offline_memory_dir", "resolve_store", "load_json", "save_json"]
