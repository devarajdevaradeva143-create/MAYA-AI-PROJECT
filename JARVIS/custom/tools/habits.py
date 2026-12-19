"""Habit tracker - offline JSON, local only.

Storage: ``MAYA AI/memory/offline/habits.json`` (override with
``MAYA_HABITS_STORE``). Each habit keeps a list of ``YYYY-MM-DD`` done days.
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

from .local_store import load_json, resolve_store, save_json

ENV_HABITS_STORE = "MAYA_HABITS_STORE"
STORE_FILENAME = "habits.json"


def store_path() -> Path:
    """Active habit store file (env override wins)."""
    return resolve_store(ENV_HABITS_STORE, STORE_FILENAME)


def _coerce_day(day: Any | None) -> date:
    if day is None:
        return date.today()
    if isinstance(day, date):
        return day
    try:
        return date.fromisoformat(str(day))
    except ValueError as exc:
        raise ValueError(f"date must be YYYY-MM-DD, got {day!r}") from exc


def _load() -> list[dict[str, Any]]:
    data = load_json(store_path(), {})
    raw = data.get("habits") if isinstance(data, dict) else None
    if not isinstance(raw, list):
        return []
    habits: list[dict[str, Any]] = []
    for item in raw:
        if not isinstance(item, dict) or not str(item.get("name", "")).strip():
            continue
        done = item.get("done")
        habits.append(
            {
                "id": str(item.get("id") or uuid4().hex),
                "name": str(item["name"]),
                "created": str(item.get("created") or ""),
                "done": [str(d) for d in done if isinstance(d, str)]
                if isinstance(done, list)
                else [],
            }
        )
    return habits


def _save(habits: list[dict[str, Any]]) -> None:
    if not save_json(store_path(), {"habits": habits}):
        raise OSError("could not write the habit store")


def _find(habits: list[dict[str, Any]], name_or_id: str) -> dict[str, Any]:
    key = str(name_or_id or "").strip()
    if not key:
        raise ValueError("habit name is required")
    for habit in habits:
        if habit["id"] == key:
            return habit
    for habit in habits:
        if habit["name"].lower() == key.lower():
            return habit
    raise ValueError(f"habit not found: {name_or_id}")


def _valid_days(done: list[str]) -> list[date]:
    days: set[date] = set()
    for value in done:
        try:
            days.add(date.fromisoformat(value))
        except ValueError:
            continue
    return sorted(days)


def _streaks(done: list[str], today: date) -> tuple[int, int]:
    days = _valid_days(done)
    if not days:
        return 0, 0
    day_set = set(days)
    yesterday = today - timedelta(days=1)
    if today in day_set:
        cursor: date | None = today
    elif yesterday in day_set:
        cursor = yesterday
    else:
        cursor = None
    current = 0
    while cursor is not None and cursor in day_set:
        current += 1
        cursor -= timedelta(days=1)

    best = 0
    run = 0
    previous: date | None = None
    for day in days:
        run = run + 1 if previous and (day - previous).days == 1 else 1
        best = max(best, run)
        previous = day
    return current, best


def _view(habit: dict[str, Any], today: date) -> dict[str, Any]:
    stamp = today.isoformat()
    done_set = {day.isoformat() for day in _valid_days(habit["done"])}
    current, best = _streaks(habit["done"], today)
    week_dates = [today - timedelta(days=offset) for offset in range(6, -1, -1)]
    week = [{"date": d.isoformat(), "done": d.isoformat() in done_set} for d in week_dates]
    return {
        "id": habit["id"],
        "name": habit["name"],
        "created": habit["created"],
        "done_today": stamp in done_set,
        "done_count": len(done_set),
        "streak": current,
        "best_streak": best,
        "last_7_days": week,
        "last_7_days_done": sum(1 for item in week if item["done"]),
    }


def add_habit(name: str) -> dict[str, Any]:
    """Create a habit; names are unique case-insensitively."""
    clean = str(name or "").strip()[:60]
    if not clean:
        raise ValueError("habit name is required")
    habits = _load()
    if any(item["name"].lower() == clean.lower() for item in habits):
        raise ValueError(f"habit already exists: {clean}")
    entry = {
        "id": uuid4().hex,
        "name": clean,
        "created": date.today().isoformat(),
        "done": [],
    }
    habits.append(entry)
    _save(habits)
    return entry


def get_habit(name_or_id: str, today: str | None = None) -> dict[str, Any]:
    """One habit with current streak and 7-day view."""
    day = _coerce_day(today)
    return _view(_find(_load(), name_or_id), day)


def list_habits(today: str | None = None) -> list[dict[str, Any]]:
    """All habits with streak info, sorted by name."""
    day = _coerce_day(today)
    habits = sorted(_load(), key=lambda item: item["name"].lower())
    return [_view(habit, day) for habit in habits]


def mark_done(name_or_id: str, day: str | None = None) -> dict[str, Any]:
    """Mark a habit done for a date (idempotent)."""
    when = _coerce_day(day)
    stamp = when.isoformat()
    habits = _load()
    habit = _find(habits, name_or_id)
    added = stamp not in habit["done"]
    if added:
        habit["done"] = sorted({*habit["done"], stamp})
        _save(habits)
    result = _view(habit, when)
    result["added"] = added
    result["date"] = stamp
    return result


def undo_done(name_or_id: str, day: str | None = None) -> dict[str, Any]:
    """Remove a done mark for a date (no error when it was not marked)."""
    when = _coerce_day(day)
    stamp = when.isoformat()
    habits = _load()
    habit = _find(habits, name_or_id)
    removed = stamp in habit["done"]
    if removed:
        habit["done"] = [item for item in habit["done"] if item != stamp]
        _save(habits)
    result = _view(habit, when)
    result["removed"] = removed
    result["date"] = stamp
    return result


def remove_habit(name_or_id: str) -> dict[str, Any]:
    """Delete a habit and its history."""
    habits = _load()
    habit = _find(habits, name_or_id)
    _save([item for item in habits if item["id"] != habit["id"]])
    return {"id": habit["id"], "name": habit["name"]}


def habit_stats(name_or_id: str | None = None, today: str | None = None) -> dict[str, Any]:
    """Stats for one habit, or an aggregate with a 7-day breakdown."""
    day = _coerce_day(today)
    habits = _load()
    if name_or_id:
        view = _view(_find(habits, name_or_id), day)
        view["date"] = day.isoformat()
        return view
    views = [
        _view(habit, day)
        for habit in sorted(habits, key=lambda item: item["name"].lower())
    ]
    total = len(views)
    done_today = sum(1 for view in views if view["done_today"])
    week = []
    for offset in range(6, -1, -1):
        current = day - timedelta(days=offset)
        stamp = current.isoformat()
        done = sum(
            1
            for view in views
            if any(row["date"] == stamp and row["done"] for row in view["last_7_days"])
        )
        week.append(
            {
                "date": stamp,
                "done": done,
                "total": total,
                "percent": round(done / total * 100, 1) if total else 0.0,
            }
        )
    checks = sum(view["last_7_days_done"] for view in views)
    return {
        "date": day.isoformat(),
        "habits": total,
        "done_today": done_today,
        "today_percent": round(done_today / total * 100, 1) if total else 0.0,
        "week": week,
        "last_7_days_done": checks,
        "last_7_days_percent": round(checks / (total * 7) * 100, 1) if total else 0.0,
        "best_streak": max((view["best_streak"] for view in views), default=0),
        "by_habit": views,
    }


__all__ = [
    "ENV_HABITS_STORE",
    "store_path",
    "add_habit",
    "get_habit",
    "list_habits",
    "mark_done",
    "undo_done",
    "remove_habit",
    "habit_stats",
]
