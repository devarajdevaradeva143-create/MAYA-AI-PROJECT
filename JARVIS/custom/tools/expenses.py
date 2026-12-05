"""Local expense tracker — offline JSON, no bank connection, no cloud.

Storage: ``MAYA AI/memory/offline/expenses.json`` (override with
``MAYA_EXPENSE_STORE``). Amounts are kept as floats rounded to 2 decimals; a
month key is ``YYYY-MM``.

Usage::

    add_expense(120.5, "food", "lunch")
    list_expenses(month="2026-12")
    summary(month="2026-12")
"""

from __future__ import annotations

import json
import os
import tempfile
from datetime import date
from pathlib import Path
from typing import Any
from uuid import uuid4

from ..config import PROJECT_ROOT, load_settings

ENV_EXPENSE_STORE = "MAYA_EXPENSE_STORE"
STORE_FILENAME = "expenses.json"
DEFAULT_OFFLINE_MEMORY = "memory/offline"
DEFAULT_CATEGORY = "misc"


def _offline_memory_setting() -> str:
    try:
        settings = load_settings()
    except Exception:  # pragma: no cover - config must never crash the store
        settings = {}
    memory = settings.get("memory") if isinstance(settings, dict) else None
    if isinstance(memory, dict) and memory.get("offline"):
        return str(memory["offline"])
    return str(settings.get("memory_offline") or DEFAULT_OFFLINE_MEMORY)


def store_path() -> Path:
    """Active expense file (env override wins)."""
    override = os.environ.get(ENV_EXPENSE_STORE, "").strip()
    if override:
        return Path(override).expanduser()
    memory_dir = Path(_offline_memory_setting())
    if not memory_dir.is_absolute():
        memory_dir = PROJECT_ROOT / "MAYA AI" / memory_dir
    return memory_dir / STORE_FILENAME


def _load() -> list[dict]:
    path = store_path()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    items = data.get("expenses") if isinstance(data, dict) else None
    if not isinstance(items, list):
        return []
    return [item for item in items if isinstance(item, dict)]


def _save(items: list[dict]) -> bool:
    """Atomic write; returns False instead of raising."""
    path = store_path()
    tmp_name = ""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(prefix=".expenses-", suffix=".tmp", dir=str(path.parent))
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump({"expenses": items}, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, path)
        return True
    except (OSError, ValueError, TypeError):
        if tmp_name:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
        return False


def _parse_amount(amount: Any) -> float:
    try:
        value = float(str(amount).replace(",", "").strip())
    except (TypeError, ValueError) as exc:
        raise ValueError(f"not a number: {amount!r}") from exc
    if value <= 0:
        raise ValueError("amount must be greater than zero")
    if value > 1_000_000:
        raise ValueError("amount looks too large")
    return round(value, 2)


def _parse_day(day: str | None) -> str:
    if not day:
        return date.today().isoformat()
    try:
        return date.fromisoformat(str(day)).isoformat()
    except ValueError as exc:
        raise ValueError(f"date must be YYYY-MM-DD, got {day!r}") from exc


def add_expense(amount: Any, category: str = DEFAULT_CATEGORY, note: str = "", day: str | None = None) -> dict:
    """Add one expense and return it. Raises ``ValueError`` on bad input."""
    value = _parse_amount(amount)
    when = _parse_day(day)
    entry = {
        "id": uuid4().hex,
        "amount": value,
        "category": (str(category or DEFAULT_CATEGORY).strip().lower() or DEFAULT_CATEGORY)[:30],
        "note": str(note or "").strip()[:120],
        "date": when,
    }
    items = _load()
    items.append(entry)
    if not _save(items):
        raise OSError("could not write the expense store")
    return entry


def list_expenses(month: str | None = None) -> list[dict]:
    """Expenses, optionally filtered to ``YYYY-MM``, oldest first."""
    items = sorted(_load(), key=lambda item: (item.get("date", ""), item.get("id", "")))
    if month:
        items = [item for item in items if str(item.get("date", "")).startswith(month)]
    return items


def summary(month: str | None = None) -> dict:
    """Totals for a month (or everything)."""
    items = list_expenses(month)
    by_category: dict[str, float] = {}
    for item in items:
        category = str(item.get("category", DEFAULT_CATEGORY))
        by_category[category] = round(
            by_category.get(category, 0.0) + float(item.get("amount", 0)), 2
        )
    total = round(sum(float(item.get("amount", 0)) for item in items), 2)
    return {
        "month": month,
        "count": len(items),
        "total": total,
        "by_category": dict(sorted(by_category.items(), key=lambda pair: pair[1], reverse=True)),
    }
