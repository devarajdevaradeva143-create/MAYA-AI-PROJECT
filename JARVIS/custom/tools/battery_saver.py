"""Battery saver mode - local battery status, tips and Windows power plan.

Read-only status/tips need no permission. Switching the Windows power plan
uses ``powercfg`` and always asks permission first; system settings are
never changed silently.
"""

from __future__ import annotations

import os
import re
import subprocess
import threading
from typing import Any

from . import monitor

_GATE = None
_GATE_LOCK = threading.RLock()

_SAVER_KEY = "saver"
_BALANCED_KEY = "balanced"
_PERFORMANCE_KEY = "performance"

POWER_SCHEMES: dict[str, dict[str, str]] = {
    _SAVER_KEY: {
        "guid": "a1841308-3541-4fab-bc81-f71556f20b4a",
        "name": "Power saver",
    },
    _BALANCED_KEY: {
        "guid": "381b4222-f694-41f0-9685-ff5bb260df2e",
        "name": "Balanced",
    },
    _PERFORMANCE_KEY: {
        "guid": "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c",
        "name": "High performance",
    },
}

_CHOICE_MAP = {
    "on": _SAVER_KEY,
    "saver": _SAVER_KEY,
    "saving": _SAVER_KEY,
    "off": _BALANCED_KEY,
    "balanced": _BALANCED_KEY,
    "performance": _PERFORMANCE_KEY,
    "high": _PERFORMANCE_KEY,
}

_GUID_RE = re.compile(
    r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
)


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


def _is_windows() -> bool:
    return os.name == "nt"


def _numeric_percent(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if 0 <= number <= 100:
        return round(number, 1)
    return None


def _format_time_left(seconds: Any) -> str | None:
    if not isinstance(seconds, (int, float)) or seconds <= 0:
        return None
    minutes = int(seconds // 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours}h {minutes}m" if hours else f"{minutes}m"


def _get_active_power_scheme() -> dict[str, str] | None:
    """Read the active Windows power plan, or ``None`` when unavailable."""
    if not _is_windows():
        return None
    try:
        result = subprocess.run(
            ["powercfg", "/getactivescheme"],
            capture_output=True,
            text=True,
            timeout=5,
        )
    except Exception:
        return None
    if result.returncode != 0:
        return None
    text = (result.stdout or "").strip()
    match = _GUID_RE.search(text)
    if not match:
        return None
    guid = match.group(0).lower()
    name_match = re.search(r"\(([^)]+)\)", text[match.end():]) or re.search(
        r"\(([^)]+)\)", text
    )
    name = name_match.group(1).strip() if name_match else ""
    if not name:
        for scheme in POWER_SCHEMES.values():
            if scheme["guid"] == guid:
                name = scheme["name"]
                break
    return {"guid": guid, "name": name or "Unknown"}


def battery_report() -> dict[str, Any]:
    """Battery percentage, charging state, time left and active power plan."""
    raw = monitor.get_battery()
    if not isinstance(raw, dict):
        raw = {}
    numeric = _numeric_percent(raw.get("percentage"))
    charging = raw.get("charging")
    charging_flag = charging if isinstance(charging, bool) else None
    secs = raw.get("secs_left")
    if not isinstance(secs, (int, float)) or secs <= 0:
        secs = None
    return {
        "percentage": numeric,
        "percentage_text": f"{numeric:g}%" if numeric is not None else str(raw.get("percentage", "N/A")),
        "charging": charging_flag,
        "secs_left": secs,
        "time_left": _format_time_left(secs),
        "power_scheme": _get_active_power_scheme(),
        "note": str(raw.get("note") or ""),
    }


def battery_tips(report: dict[str, Any] | None = None) -> list[str]:
    """Practical saver tips based on charge level and charging state."""
    if report is None:
        report = battery_report()
    pct = report.get("percentage")
    charging = report.get("charging")
    if pct is None:
        return [
            "Battery percentage is unavailable on this device.",
            "Lower screen brightness and close unused apps to save power.",
            "Run 'maya battery saver on' to switch to the Windows Power saver plan.",
        ]
    level = f"{pct:g}%"
    if pct <= 20:
        if charging is True:
            tips = [f"Battery is very low ({level}) but charging - keep it plugged in until at least 50%."]
        elif charging is False:
            tips = [f"Battery is critically low ({level}) - plug in the charger now."]
        else:
            tips = [f"Battery is very low ({level}) - plug in the charger if possible."]
        tips.extend(
            [
                "Turn on Battery saver (maya battery saver on) or lower screen brightness.",
                "Close games, video calls and other heavy apps until it charges.",
            ]
        )
        return tips
    if pct <= 50:
        if charging is True:
            tips = [f"Battery is at {level} and charging - a good time for heavy tasks."]
        elif charging is False:
            tips = [f"Battery is at {level} - enable Battery saver if you need to stretch it."]
        else:
            tips = [f"Battery is at {level} - enable Battery saver if you need to stretch it."]
        tips.extend(
            [
                "Lower screen brightness and turn off unused Wi-Fi or Bluetooth.",
                "Pause large downloads and updates while on battery.",
            ]
        )
        return tips
    tips = [
        f"Battery is at {level} and charging."
        if charging is True
        else f"Battery is at {level} - plenty for now."
    ]
    tips.append("Keep Windows Battery saver set to turn on automatically at 20%.")
    if charging is True and pct >= 95:
        tips.append(
            "The battery is nearly full - unplugging when convenient helps long-term battery health."
        )
    else:
        tips.append(
            "Avoid keeping the laptop plugged in at 100% for long periods when convenient."
        )
    tips.append("Lower screen brightness and close unused apps to save power.")
    return tips


def set_power_scheme(choice: str, ask_permission: bool = True) -> dict[str, Any]:
    """Switch the Windows power plan via ``powercfg`` after permission."""
    key = _CHOICE_MAP.get(str(choice or "").strip().lower())
    if not key:
        raise ValueError("choice must be 'on' or 'off'")
    scheme = POWER_SCHEMES[key]
    if ask_permission and not _ask_permission(
        "Change Windows power plan", f"{scheme['name']} ({scheme['guid']})"
    ):
        return {"ok": False, "cancelled": True, "message": "Cancelled"}
    if not _is_windows():
        return {
            "ok": False,
            "error": "powercfg is only available on Windows",
            "scheme": scheme["name"],
        }
    try:
        result = subprocess.run(
            ["powercfg", "/setactive", scheme["guid"]],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except FileNotFoundError:
        return {
            "ok": False,
            "error": "powercfg was not found on this system",
            "scheme": scheme["name"],
        }
    except Exception as exc:
        return {
            "ok": False,
            "error": f"could not run powercfg: {exc}",
            "scheme": scheme["name"],
        }
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip()
        return {
            "ok": False,
            "error": detail or f"powercfg failed with exit code {result.returncode}",
            "scheme": scheme["name"],
        }
    return {
        "ok": True,
        "scheme": scheme["name"],
        "guid": scheme["guid"],
        "message": f"Power plan set to {scheme['name']}.",
    }


__all__ = [
    "POWER_SCHEMES",
    "set_permission_gate",
    "battery_report",
    "battery_tips",
    "set_power_scheme",
]
