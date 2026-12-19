"""Daily briefing — one read-only summary of Maya's local state.

Offline only: open to-dos, upcoming reminders, today's schedule, a light
system snapshot and current threshold alerts. No network, no model call, so
``maya briefing`` always answers instantly even when the engine is down.

Nothing here changes state; it only reads the stores Maya already owns.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from . import assistant, birthdays, monitor


def _safe(call, default):
    try:
        return call()
    except Exception as exc:  # noqa: BLE001 - briefing must never crash
        return default if default is not None else {"error": str(exc)}


def _alert_dict(alert: Any) -> dict:
    return {
        "metric": str(getattr(alert, "metric", "?")),
        "value": str(getattr(alert, "value", "?")),
        "threshold": str(getattr(alert, "threshold", "?")),
        "message": str(getattr(alert, "message", alert)),
    }


def build_briefing(today: str | None = None) -> dict:
    """Collect the briefing as plain data (safe to render or serialise)."""
    todos = _safe(assistant.list_todos, [])
    reminders = _safe(assistant.list_reminders, [])
    schedule = _safe(assistant.get_daily_schedule, "")
    cpu = _safe(monitor.get_cpu_usage, {})
    ram = _safe(monitor.get_ram_usage, {})
    battery = _safe(monitor.get_battery, {})
    alerts = _safe(monitor.check_thresholds, [])
    day = today or date.today().isoformat()
    upcoming = _safe(lambda: birthdays.upcoming_birthdays(30, today=day), [])

    open_todos = [
        item
        for item in (todos if isinstance(todos, list) else [])
        if isinstance(item, dict) and not item.get("done")
    ]
    pending_reminders = [
        item
        for item in (reminders if isinstance(reminders, list) else [])
        if isinstance(item, dict)
    ]

    return {
        "date": day,
        "todos": open_todos,
        "reminders": pending_reminders,
        "birthdays": upcoming if isinstance(upcoming, list) else [],
        "schedule": str(schedule or ""),
        "system": {
            "cpu_percent": (cpu or {}).get("usage_percent"),
            "ram_percent": (ram or {}).get("percent"),
            "ram_free_gb": (ram or {}).get("free_gb"),
            "battery_percent": (battery or {}).get("percentage"),
            "battery_charging": (battery or {}).get("charging"),
        },
        "alerts": [
            _alert_dict(alert) for alert in (alerts if isinstance(alerts, list) else [])
        ],
        "generated_at": datetime.now().isoformat(timespec="seconds"),
    }


def render_text(briefing: dict) -> list[str]:
    """Human-readable lines for the CLI."""
    lines = [f"Daily briefing - {briefing['date']}", ""]
    todos = briefing["todos"]
    lines.append(f"To-do ({len(todos)} open):")
    if todos:
        for index, item in enumerate(todos, start=1):
            lines.append(f"  {index}. {item.get('task', '?')}")
    else:
        lines.append("  (nothing open)")

    reminders = briefing["reminders"]
    lines.append("")
    lines.append(f"Reminders ({len(reminders)}):")
    if reminders:
        for item in reminders[:5]:
            lines.append(f"  {item.get('time', '?')} - {item.get('text', '?')}")
        if len(reminders) > 5:
            lines.append(f"  ... {len(reminders) - 5} more")
    else:
        lines.append("  (none)")

    upcoming_birthdays = briefing.get("birthdays") or []
    if upcoming_birthdays:
        lines.append("")
        lines.append(f"Birthdays ({len(upcoming_birthdays)} upcoming):")
        for item in upcoming_birthdays[:5]:
            when = (
                "today"
                if item.get("days_until") == 0
                else f"in {item.get('days_until', '?')} day(s)"
            )
            age = item.get("age")
            age_text = f", turns {age}" if age is not None else ""
            note = f" - {item['note']}" if item.get("note") else ""
            lines.append(
                f"  {item.get('name', '?')}: {when} "
                f"({item.get('next_date', '?')}{age_text}){note}"
            )
        if len(upcoming_birthdays) > 5:
            lines.append(f"  ... {len(upcoming_birthdays) - 5} more")

    schedule = (briefing.get("schedule") or "").strip()
    if schedule and schedule.lower() not in {"no schedule", "no items", ""}:
        lines.append("")
        lines.append("Schedule:")
        lines.extend(f"  {row}" for row in schedule.splitlines()[:8])

    system = briefing["system"]
    lines.append("")
    lines.append(
        "System: "
        f"CPU {system.get('cpu_percent', 'n/a')}% "
        f"RAM {system.get('ram_percent', 'n/a')}% "
        f"(free {system.get('ram_free_gb', 'n/a')} GB) "
        f"battery {system.get('battery_percent', 'n/a')}"
    )

    alerts = briefing["alerts"]
    if alerts:
        lines.append("")
        lines.append(f"Alerts ({len(alerts)}):")
        lines.extend(f"  - {alert['message']}" for alert in alerts[:5])
    return lines
