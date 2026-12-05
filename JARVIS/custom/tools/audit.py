"""Append-only audit trail for important Maya actions.

Every entry is one JSON line in ``MAYA AI/memory/offline/audit.log`` (override
with ``MAYA_AUDIT_LOG``). The log is local only — it is never uploaded and it
never stores secrets: PINs, pairing codes, API keys and tokens are redacted
before writing.

What gets recorded: device export/import, PIN changes, session lock/unlock,
knowledge re-index and any other action a reviewer would want to trace. Normal
chat and to-dos are deliberately **not** recorded.
"""

from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..config import PROJECT_ROOT, load_settings

ENV_AUDIT_LOG = "MAYA_AUDIT_LOG"
AUDIT_FILENAME = "audit.log"
DEFAULT_OFFLINE_MEMORY = "memory/offline"
MAX_DETAIL = 240
MAX_EXTRA_VALUE = 120

#: `pin=1234`, `code: abcd`, `api_key = ...` → `<redacted>`
_SECRET_RE = re.compile(
    r"(?i)\b(pin|password|passcode|code|token|api[_ -]?key|secret)\b"
    r"\s*[:=]\s*\S+"
)
_CONTROL_RE = re.compile(r"[\x00-\x1f\x7f]")


def _offline_memory_setting() -> str:
    try:
        settings = load_settings()
    except Exception:  # pragma: no cover - config must never crash audit
        settings = {}
    memory = settings.get("memory") if isinstance(settings, dict) else None
    if isinstance(memory, dict) and memory.get("offline"):
        return str(memory["offline"])
    return str(settings.get("memory_offline") or DEFAULT_OFFLINE_MEMORY)


def audit_path() -> Path:
    """Active audit file (env override wins)."""
    override = os.environ.get(ENV_AUDIT_LOG, "").strip()
    if override:
        return Path(override).expanduser()
    memory_dir = Path(_offline_memory_setting())
    if not memory_dir.is_absolute():
        memory_dir = PROJECT_ROOT / "MAYA AI" / memory_dir
    return memory_dir / AUDIT_FILENAME


def redact(text: str) -> str:
    """Remove secret-looking ``key=value`` pairs and control characters."""
    cleaned = _CONTROL_RE.sub(" ", str(text or ""))
    return _SECRET_RE.sub(r"\1=<redacted>", cleaned).strip()


def _short(value: Any) -> str:
    if not isinstance(value, str):
        try:
            value = json.dumps(value, ensure_ascii=False)
        except (TypeError, ValueError):
            value = str(value)
    return redact(value)[:MAX_EXTRA_VALUE]


def record(action: str, status: str = "ok", detail: str = "", **extra: Any) -> dict:
    """Append one event and return it. Never raises to the caller's flow.

    ``action`` is a dotted name (``devices.export``); ``status`` is one of
    ``ok`` / ``denied`` / ``error``. Returns the written event, or ``{}`` when
    the file could not be written.
    """
    event: dict[str, Any] = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "action": redact(action)[:80],
        "status": redact(status)[:20] or "ok",
    }
    detail_text = redact(detail)[:MAX_DETAIL]
    if detail_text:
        event["detail"] = detail_text
    if extra:
        event["extra"] = {str(key)[:40]: _short(value) for key, value in extra.items()}

    path = audit_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(event, ensure_ascii=False) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        try:  # best effort on Windows; enforced on POSIX
            os.chmod(path, 0o600)
        except OSError:
            pass
    except OSError:
        return {}
    return event


def tail(limit: int = 20) -> list[dict]:
    """Return the most recent events (oldest first). Corrupt lines are skipped."""
    path = audit_path()
    if not path.is_file():
        return []
    limit = max(1, min(int(limit or 20), 500))
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []

    events: list[dict] = []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            data = json.loads(line)
        except ValueError:
            continue
        if isinstance(data, dict):
            events.append(data)
    return events[-limit:]


def status() -> dict:
    """Small status block for the CLI (no secrets)."""
    path = audit_path()
    events = tail(500)
    return {
        "path": str(path),
        "exists": path.is_file(),
        "events": len(events),
        "path_override": bool(os.environ.get(ENV_AUDIT_LOG, "").strip()),
    }
