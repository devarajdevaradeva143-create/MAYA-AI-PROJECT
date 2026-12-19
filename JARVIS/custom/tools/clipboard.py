"""Maya AI clipboard tools (Windows). LOCAL only.

Reading and writing the real clipboard asks permission first and never
prints clipboard contents in the permission prompt. Explicit snapshots can
be kept in a small local history file
(``MAYA AI/memory/offline/clipboard_history.json``, override with
``MAYA_CLIPBOARD_STORE``). No background polling happens, so secrets are
not silently recorded.
"""

from __future__ import annotations

import base64
import subprocess
import threading
from datetime import datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from .local_store import load_json, resolve_store, save_json

ENV_CLIPBOARD_STORE = "MAYA_CLIPBOARD_STORE"
STORE_FILENAME = "clipboard_history.json"
MAX_ITEMS = 50
MAX_BYTES = 64 * 1024
PREVIEW_CHARS = 80

_GATE = None
_GATE_LOCK = threading.RLock()


def set_permission_gate(fn):
    global _GATE
    with _GATE_LOCK:
        _GATE = fn


def _ask_permission(action: str, item: str) -> bool:
    if _GATE is not None:
        try:
            return bool(_GATE(action, item))
        except Exception:
            return False
    try:
        return input(f"[permission] {action} '{item}'? [y/N]: ").strip().lower() in (
            "y",
            "yes",
            "true",
            "1",
        )
    except Exception:
        return False


# ── real clipboard (Windows PowerShell) ──────────────────────────────────

def _read_clipboard_raw() -> str:
    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", "Get-Clipboard"],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except Exception as exc:
        raise RuntimeError(f"could not read clipboard: {exc}") from exc
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip()
        raise RuntimeError(detail or "could not read clipboard")
    return (result.stdout or "").rstrip("\r\n")


def _write_clipboard_raw(text: str) -> None:
    encoded = base64.b64encode(str(text).encode("utf-8")).decode("ascii")
    script = (
        "$b=[Convert]::FromBase64String('" + encoded + "'); "
        "Set-Clipboard -Value ([Text.Encoding]::UTF8.GetString($b))"
    )
    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", script],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except Exception as exc:
        raise RuntimeError(f"could not write clipboard: {exc}") from exc
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip()
        raise RuntimeError(detail or "could not write clipboard")


def _clear_clipboard_raw() -> None:
    """Clear the real clipboard (used by the vault auto-clear helper)."""
    try:
        result = subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                "Add-Type -AssemblyName System.Windows.Forms; "
                "[System.Windows.Forms.Clipboard]::Clear()",
            ],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except Exception as exc:
        raise RuntimeError(f"could not clear clipboard: {exc}") from exc
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip()
        raise RuntimeError(detail or "could not clear clipboard")


def capture_clipboard(ask_permission: bool = True) -> str | None:
    """Read the real clipboard; ``None`` when permission is denied."""
    if ask_permission and not _ask_permission("Read clipboard", "current clipboard"):
        return None
    return _read_clipboard_raw()


def read_clipboard() -> str:
    """Backward-compatible read: text, ``""`` on cancel, or an error string."""
    try:
        return capture_clipboard() or ""
    except RuntimeError as exc:
        return str(exc)


def write_clipboard(text: str) -> str:
    """Write text to the real clipboard after permission (no value in prompt)."""
    size = len(str(text).encode("utf-8"))
    if not _ask_permission("Write clipboard", f"{size} bytes"):
        return "Cancelled"
    try:
        _write_clipboard_raw(text)
    except RuntimeError as exc:
        return str(exc)
    return "Clipboard updated"


# ── local history store ──────────────────────────────────────────────────

def store_path() -> Path:
    """Active clipboard history file (env override wins)."""
    return resolve_store(ENV_CLIPBOARD_STORE, STORE_FILENAME)


def _load_items() -> list[dict[str, Any]]:
    data = load_json(store_path(), {})
    raw = data.get("items") if isinstance(data, dict) else None
    if not isinstance(raw, list):
        return []
    items: list[dict[str, Any]] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        text = item.get("text")
        if not isinstance(text, str) or not text.strip():
            continue
        items.append(
            {
                "id": str(item.get("id") or uuid4().hex[:10]),
                "text": text,
                "saved_at": str(item.get("saved_at") or ""),
            }
        )
    return items


def _save_items(items: list[dict[str, Any]]) -> None:
    if not save_json(store_path(), {"items": items}):
        raise OSError("could not write clipboard history")


def preview_text(text: str, limit: int = PREVIEW_CHARS) -> str:
    """Single-line preview capped at ``limit`` characters."""
    collapsed = " ".join(str(text).split())
    if len(collapsed) <= limit:
        return collapsed
    return collapsed[: max(0, limit - 3)].rstrip() + "..."


def save_clipboard_item(
    text: str | None = None, ask_permission: bool = True
) -> dict[str, Any] | None:
    """Save an explicit snapshot (or the current clipboard) to history.

    Returns the saved item with a ``duplicate`` flag, ``None`` for empty
    text, and raises ``PermissionError`` when clipboard access is denied.
    """
    if text is None:
        captured = capture_clipboard(ask_permission=ask_permission)
        if captured is None:
            raise PermissionError("Cancelled")
        text = captured
    if not isinstance(text, str):
        text = str(text)
    if not text.strip():
        return None
    if len(text.encode("utf-8")) > MAX_BYTES:
        raise ValueError("clipboard text too large (max 64 KB)")
    items = _load_items()
    if items and items[0].get("text") == text:
        return {**items[0], "duplicate": True}
    item = {
        "id": uuid4().hex[:10],
        "text": text,
        "saved_at": datetime.now().isoformat(timespec="seconds"),
    }
    items.insert(0, item)
    del items[MAX_ITEMS:]
    _save_items(items)
    return {**item, "duplicate": False}


def list_clipboard_history(limit: int = 20) -> list[dict[str, Any]]:
    """Newest-first saved clipboard items (at most ``limit``)."""
    try:
        count = int(limit)
    except (TypeError, ValueError):
        count = 20
    if count <= 0:
        return []
    return _load_items()[:count]


def _resolve_item(
    items: list[dict[str, Any]], index_or_id: str
) -> tuple[int, dict[str, Any]]:
    key = str(index_or_id).strip()
    if key.isdigit():
        index = int(key)
        if 1 <= index <= len(items):
            return index - 1, items[index - 1]
        raise ValueError(f"no saved clipboard item at index {index}")
    for index, item in enumerate(items):
        if item.get("id") == key:
            return index, item
    raise ValueError(f"no saved clipboard item matches {index_or_id!r}")


def get_clipboard_item(index_or_id: str) -> dict[str, Any]:
    """Fetch one saved item by 1-based index (newest first) or id."""
    _, item = _resolve_item(_load_items(), index_or_id)
    return item


def copy_clipboard_item(index_or_id: str, ask_permission: bool = True) -> bool:
    """Copy a saved item back to the real clipboard; ``False`` if cancelled."""
    items = _load_items()
    index, item = _resolve_item(items, index_or_id)
    size = len(item["text"].encode("utf-8"))
    if ask_permission and not _ask_permission(
        "Copy saved clipboard item", f"item #{index + 1} ({size} bytes)"
    ):
        return False
    _write_clipboard_raw(item["text"])
    return True


def delete_clipboard_item(index_or_id: str) -> dict[str, Any]:
    """Delete one saved item and return it."""
    items = _load_items()
    index, item = _resolve_item(items, index_or_id)
    del items[index]
    _save_items(items)
    return item


def clear_clipboard_history() -> int:
    """Remove all saved items; returns how many were removed."""
    items = _load_items()
    if not items:
        return 0
    _save_items([])
    return len(items)


__all__ = [
    "ENV_CLIPBOARD_STORE",
    "MAX_ITEMS",
    "MAX_BYTES",
    "store_path",
    "set_permission_gate",
    "capture_clipboard",
    "read_clipboard",
    "write_clipboard",
    "preview_text",
    "save_clipboard_item",
    "list_clipboard_history",
    "get_clipboard_item",
    "copy_clipboard_item",
    "delete_clipboard_item",
    "clear_clipboard_history",
]
