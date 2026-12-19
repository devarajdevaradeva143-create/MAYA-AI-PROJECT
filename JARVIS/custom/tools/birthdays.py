"""Birthday reminders - offline JSON, local only.

Storage: ``MAYA AI/memory/offline/birthdays.json`` (override with
``MAYA_BIRTHDAYS_STORE``). Dates are ``YYYY-MM-DD`` (year known, age shown)
or ``MM-DD`` (year unknown).
"""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path
from typing import Any
from uuid import uuid4

from .local_store import load_json, resolve_store, save_json

ENV_BIRTHDAYS_STORE = "MAYA_BIRTHDAYS_STORE"
STORE_FILENAME = "birthdays.json"
DEFAULT_UPCOMING_DAYS = 30

_FULL_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_SHORT_RE = re.compile(r"^(\d{1,2})-(\d{1,2})$")


def store_path() -> Path:
    """Active birthday store file (env override wins)."""
    return resolve_store(ENV_BIRTHDAYS_STORE, STORE_FILENAME)


def normalize_date(value: str) -> str:
    """Validate and normalize ``YYYY-MM-DD`` or ``MM-DD``; raise ValueError."""
    text = str(value or "").strip()
    if _FULL_RE.match(text):
        try:
            parsed = date.fromisoformat(text)
        except ValueError as exc:
            raise ValueError(f"invalid birthday date: {value!r}") from exc
        return parsed.isoformat()
    short = _SHORT_RE.match(text)
    if short:
        month, day = int(short.group(1)), int(short.group(2))
        try:
            date(2000, month, day)  # leap year so 02-29 is valid
        except ValueError as exc:
            raise ValueError(f"invalid birthday date: {value!r}") from exc
        return f"{month:02d}-{day:02d}"
    raise ValueError(
        f"date must be YYYY-MM-DD or MM-DD, got {value!r}"
    )


def _coerce_day(day: Any | None) -> date:
    if day is None:
        return date.today()
    if isinstance(day, date):
        return day
    try:
        return date.fromisoformat(str(day))
    except ValueError as exc:
        raise ValueError(f"date must be YYYY-MM-DD, got {day!r}") from exc


def _split_date(stored: str) -> tuple[int, int, int | None]:
    parts = stored.split("-")
    if len(parts) == 3:
        return int(parts[1]), int(parts[2]), int(parts[0])
    return int(parts[0]), int(parts[1]), None


def _load() -> list[dict[str, Any]]:
    data = load_json(store_path(), {})
    raw = data.get("birthdays") if isinstance(data, dict) else None
    if not isinstance(raw, list):
        return []
    entries: list[dict[str, Any]] = []
    for item in raw:
        if not isinstance(item, dict) or not str(item.get("name", "")).strip():
            continue
        try:
            when = normalize_date(str(item.get("date", "")))
        except ValueError:
            continue
        entries.append(
            {
                "id": str(item.get("id") or uuid4().hex),
                "name": str(item["name"]),
                "date": when,
                "note": str(item.get("note") or "")[:200],
            }
        )
    return entries


def _save(entries: list[dict[str, Any]]) -> None:
    if not save_json(store_path(), {"birthdays": entries}):
        raise OSError("could not write the birthday store")


def _make_date(year: int, month: int, day: int) -> date:
    try:
        return date(year, month, day)
    except ValueError:
        if month == 2 and day == 29:
            return date(year, 2, 28)
        raise


def _next_occurrence(month: int, day: int, today: date) -> date:
    current = _make_date(today.year, month, day)
    if current >= today:
        return current
    return _make_date(today.year + 1, month, day)


def add_birthday(name: str, date_value: str, note: str = "") -> dict[str, Any]:
    """Add a birthday; same name is allowed only with a different date."""
    clean = str(name or "").strip()[:60]
    if not clean:
        raise ValueError("name is required")
    when = normalize_date(date_value)
    if len(when) == 10 and date.fromisoformat(when) > date.today():
        raise ValueError("birth date cannot be in the future")
    entries = _load()
    for item in entries:
        if item["name"].lower() == clean.lower() and item["date"] == when:
            raise ValueError(f"birthday already exists: {clean} ({when})")
    entry = {
        "id": uuid4().hex,
        "name": clean,
        "date": when,
        "note": str(note or "").strip()[:200],
    }
    entries.append(entry)
    _save(entries)
    return entry


def list_birthdays() -> list[dict[str, Any]]:
    """Saved birthdays sorted by month-day then name."""
    entries = _load()
    entries.sort(key=lambda item: (*_split_date(item["date"])[:2], item["name"].lower()))
    return entries


def find_birthday(name_or_id: str) -> dict[str, Any]:
    """Find a birthday by id or case-insensitive name."""
    key = str(name_or_id or "").strip()
    if not key:
        raise ValueError("name is required")
    entries = _load()
    for item in entries:
        if item["id"] == key:
            return item
    matches = [item for item in entries if item["name"].lower() == key.lower()]
    if not matches:
        raise ValueError(f"birthday not found: {name_or_id}")
    if len(matches) > 1:
        raise ValueError(
            f"multiple birthdays named {key}; pass the id instead: "
            + ", ".join(f"{item['id']} ({item['date']})" for item in matches)
        )
    return matches[0]


def upcoming_birthdays(
    days: int = DEFAULT_UPCOMING_DAYS, today: Any | None = None
) -> list[dict[str, Any]]:
    """Birthdays from today through ``days`` ahead, soonest first."""
    try:
        span = int(days)
    except (TypeError, ValueError) as exc:
        raise ValueError("days must be a whole number") from exc
    if span < 0:
        raise ValueError("days must be 0 or more")
    base = _coerce_day(today)
    result: list[dict[str, Any]] = []
    for entry in _load():
        month, day, birth_year = _split_date(entry["date"])
        try:
            nxt = _next_occurrence(month, day, base)
        except ValueError:
            continue
        until = (nxt - base).days
        if until > span:
            continue
        age = (nxt.year - birth_year) if birth_year is not None else None
        result.append(
            {
                **entry,
                "next_date": nxt.isoformat(),
                "days_until": until,
                "age": age,
                "today": until == 0,
            }
        )
    result.sort(
        key=lambda item: (item["days_until"], item["name"].lower(), item["id"])
    )
    return result


def remove_birthday(name_or_id: str) -> dict[str, Any]:
    """Delete a birthday by id or unique name."""
    target = find_birthday(name_or_id)
    entries = _load()
    _save([item for item in entries if item["id"] != target["id"]])
    return target


__all__ = [
    "ENV_BIRTHDAYS_STORE",
    "DEFAULT_UPCOMING_DAYS",
    "store_path",
    "normalize_date",
    "add_birthday",
    "list_birthdays",
    "find_birthday",
    "upcoming_birthdays",
    "remove_birthday",
]
