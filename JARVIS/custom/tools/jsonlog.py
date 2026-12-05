"""Structured (JSON-lines) application log.

One JSON object per line in ``MAYA AI/memory/offline/logs/maya.jsonl`` (override
with ``MAYA_LOG_FILE``). This is the machine-readable companion to the human
``audit.log``: audit records *what happened to the user's data*, this records
*what the app did* (doctor runs, CLI commands, engine errors).

Logging never crashes the caller: a write failure returns ``None``.

Usage::

    from custom.tools import jsonlog
    jsonlog.event("doctor.run", failed=0, warnings=2)
    jsonlog.event("engine.error", level="error", code="server_down")
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..config import PROJECT_ROOT, load_settings

ENV_LOG_FILE = "MAYA_LOG_FILE"
DEFAULT_OFFLINE_MEMORY = "memory/offline"
LOG_FILENAME = Path("logs") / "maya.jsonl"
MAX_FIELD = 300


def _offline_memory_setting() -> str:
    try:
        settings = load_settings()
    except Exception:  # pragma: no cover - config must never crash logging
        settings = {}
    memory = settings.get("memory") if isinstance(settings, dict) else None
    if isinstance(memory, dict) and memory.get("offline"):
        return str(memory["offline"])
    return str(settings.get("memory_offline") or DEFAULT_OFFLINE_MEMORY)


def log_path() -> Path:
    """Active JSONL log path (env override wins)."""
    override = os.environ.get(ENV_LOG_FILE, "").strip()
    if override:
        return Path(override).expanduser()
    memory_dir = Path(_offline_memory_setting())
    if not memory_dir.is_absolute():
        memory_dir = PROJECT_ROOT / "MAYA AI" / memory_dir
    return memory_dir / LOG_FILENAME


def _value(value: Any) -> Any:
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value[:MAX_FIELD] if isinstance(value, str) else value
    return str(value)[:MAX_FIELD]


def event(name: str, level: str = "info", **fields: Any) -> dict | None:
    """Append one structured event. Returns it, or ``None`` on write failure."""
    record = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
        "level": _value(level),
        "event": _value(name),
    }
    for key, value in fields.items():
        record[str(key)[:40]] = _value(value)

    path = log_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
    except OSError:
        return None
    return record


def tail(limit: int = 50) -> list[dict]:
    """Most recent events, oldest first. Corrupt lines are skipped."""
    path = log_path()
    if not path.is_file():
        return []
    limit = max(1, min(int(limit or 50), 1000))
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    out: list[dict] = []
    for line in lines:
        try:
            data = json.loads(line)
        except ValueError:
            continue
        if isinstance(data, dict):
            out.append(data)
    return out[-limit:]
