"""Quick personal check-ins (mood, energy, note) - offline only.

Storage: ``MAYA AI/memory/offline/checkins.json``
(override with ``MAYA_CHECKIN_STORE``). Nothing leaves the laptop.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Dict, List

from .local_store import load_json, resolve_store, save_json

ENV_CHECKIN_STORE = "MAYA_CHECKIN_STORE"
STORE_FILENAME = "checkins.json"


def store_path() -> Path:
    """Active check-in file (env override wins)."""
    return resolve_store(ENV_CHECKIN_STORE, STORE_FILENAME)


def _load() -> List[Dict[str, Any]]:
    data = load_json(store_path(), {"checkins": []})
    items = data.get("checkins") if isinstance(data, dict) else None
    if not isinstance(items, list):
        return []
    return [item for item in items if isinstance(item, dict)]


def _save(items: List[Dict[str, Any]]) -> bool:
    return save_json(store_path(), {"checkins": items})


def add_checkin(mood: str, energy: int, note: str = "") -> Dict[str, Any]:
    """Record one check-in and return it."""
    try:
        energy_value = max(1, min(5, int(energy)))
    except (TypeError, ValueError):
        energy_value = 3
    entry: Dict[str, Any] = {
        "id": f"chk_{int(time.time() * 1000)}",
        "time": time.strftime("%Y-%m-%d %H:%M:%S"),
        "mood": (mood or "ok").strip()[:40],
        "energy": energy_value,
        "note": (note or "").strip()[:500],
    }
    items = _load()
    items.append(entry)
    _save(items)
    return entry


def list_checkins(limit: int = 10) -> List[Dict[str, Any]]:
    """Most recent check-ins (oldest first inside the window)."""
    return _load()[-max(1, int(limit)):]


def checkin_summary() -> Dict[str, Any]:
    """Counts by mood, average energy and the latest entry."""
    items = _load()
    moods: Dict[str, int] = {}
    energies: List[int] = []
    for item in items:
        mood = str(item.get("mood", "ok"))
        moods[mood] = moods.get(mood, 0) + 1
        try:
            energies.append(int(item.get("energy", 3)))
        except (TypeError, ValueError):
            continue
    return {
        "count": len(items),
        "moods": moods,
        "avg_energy": round(sum(energies) / len(energies), 2) if energies else 0.0,
        "last": items[-1] if items else None,
    }


__all__ = [
    "ENV_CHECKIN_STORE",
    "store_path",
    "add_checkin",
    "list_checkins",
    "checkin_summary",
]
