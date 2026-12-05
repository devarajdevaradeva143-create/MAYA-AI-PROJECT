"""Focus sessions (pomodoro-style timer) - offline only.

A session is a timestamp record, so ``status`` works across restarts: it
recomputes remaining time from the clock instead of relying on a running
process. Storage: ``MAYA AI/memory/offline/focus.json``
(override with ``MAYA_FOCUS_STORE``).
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Dict, List

from .local_store import load_json, resolve_store, save_json

ENV_FOCUS_STORE = "MAYA_FOCUS_STORE"
STORE_FILENAME = "focus.json"
DEFAULT_MINUTES = 25


def store_path() -> Path:
    """Active focus file (env override wins)."""
    return resolve_store(ENV_FOCUS_STORE, STORE_FILENAME)


def _load_state() -> Dict[str, Any]:
    data = load_json(store_path(), {})
    if not isinstance(data, dict):
        return {"active": None, "history": []}
    active = data.get("active")
    history = data.get("history")
    return {
        "active": active if isinstance(active, dict) else None,
        "history": history if isinstance(history, list) else [],
    }


def _save_state(state: Dict[str, Any]) -> bool:
    return save_json(store_path(), state)


def start_focus(minutes: int = DEFAULT_MINUTES, label: str = "") -> Dict[str, Any]:
    """Start a session; refuses when one is already running."""
    state = _load_state()
    if state["active"]:
        return {"error": "Focus already running", "active": state["active"]}
    try:
        planned = max(1, min(240, int(minutes)))
    except (TypeError, ValueError):
        planned = DEFAULT_MINUTES
    now = time.time()
    session = {
        "id": f"foc_{int(now * 1000)}",
        "started_at": now,
        "started": time.strftime("%Y-%m-%d %H:%M:%S"),
        "minutes": planned,
        "label": (label or "").strip()[:60],
    }
    state["active"] = session
    _save_state(state)
    return session


def stop_focus() -> Dict[str, Any]:
    """Stop the running session and archive it with elapsed minutes."""
    state = _load_state()
    active = state["active"]
    if not active:
        return {"error": "No focus session running"}
    ended = time.time()
    started = float(active.get("started_at", ended))
    record = {
        **active,
        "ended_at": ended,
        "ended": time.strftime("%Y-%m-%d %H:%M:%S"),
        "elapsed_minutes": round((ended - started) / 60, 1),
    }
    history: List[Dict[str, Any]] = state["history"]
    history.append(record)
    state["active"] = None
    _save_state(state)
    return record


def focus_status() -> Dict[str, Any]:
    """Remaining/elapsed minutes for the running session, if any."""
    active = _load_state()["active"]
    if not active:
        return {"running": False}
    started = float(active.get("started_at", time.time()))
    planned = float(active.get("minutes", DEFAULT_MINUTES))
    elapsed = (time.time() - started) / 60
    return {
        "running": True,
        "label": active.get("label", ""),
        "minutes": planned,
        "elapsed_minutes": round(elapsed, 1),
        "remaining_minutes": round(max(0.0, planned - elapsed), 1),
        "expired": elapsed >= planned,
        "started": active.get("started", ""),
    }


def focus_stats() -> Dict[str, Any]:
    """Session count and minutes (all time / today)."""
    history = [
        item for item in _load_state()["history"] if isinstance(item, dict)
    ]
    total = round(sum(float(item.get("elapsed_minutes", 0)) for item in history), 1)
    today = time.strftime("%Y-%m-%d")
    today_total = round(
        sum(
            float(item.get("elapsed_minutes", 0))
            for item in history
            if str(item.get("started", "")).startswith(today)
        ),
        1,
    )
    return {
        "sessions": len(history),
        "total_minutes": total,
        "today_minutes": today_total,
    }


__all__ = [
    "ENV_FOCUS_STORE",
    "store_path",
    "start_focus",
    "stop_focus",
    "focus_status",
    "focus_stats",
]
