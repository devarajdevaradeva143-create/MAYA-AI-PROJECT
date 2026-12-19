"""Emergency mode: local contacts and a permission-gated local alert.

Everything here is local-only. No SMS, calls or online requests are made;
real SMS/calls stay blocked until a phone connection method is chosen (see
``docs/PENDING.md``). Contacts live in
``MAYA AI/memory/offline/emergency_contacts.json`` (override with
``MAYA_EMERGENCY_STORE``). The alert can show an emergency card, play a
short alarm sound (``winsound``) and show a Windows toast - each optional,
all behind explicit permission.
"""

from __future__ import annotations

import base64
import os
import subprocess
import threading
from datetime import datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from .local_store import load_json, resolve_store, save_json

ENV_EMERGENCY_STORE = "MAYA_EMERGENCY_STORE"
STORE_FILENAME = "emergency_contacts.json"
MESSAGE_MAX = 500
SOUND_BEEPS = ((880, 250), (1175, 250), (880, 350))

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


def store_path() -> Path:
    """Active emergency contacts file (env override wins)."""
    return resolve_store(ENV_EMERGENCY_STORE, STORE_FILENAME)


def _load_contacts() -> list[dict[str, str]]:
    data = load_json(store_path(), {})
    raw = data.get("contacts") if isinstance(data, dict) else None
    if not isinstance(raw, list):
        return []
    contacts: list[dict[str, str]] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip()
        phone = str(item.get("phone") or "").strip()
        if not name or not phone:
            continue
        contacts.append(
            {
                "id": str(item.get("id") or uuid4().hex[:10]),
                "name": name,
                "phone": phone,
                "note": str(item.get("note") or "").strip(),
            }
        )
    return contacts


def _save_contacts(contacts: list[dict[str, str]]) -> None:
    if not save_json(store_path(), {"contacts": contacts}):
        raise OSError("could not write emergency contacts")


def _clean_field(value: Any, label: str, limit: int, required: bool = True) -> str:
    text = " ".join(str(value or "").split())
    if required and not text:
        raise ValueError(f"{label} is required")
    if len(text) > limit:
        raise ValueError(f"{label} is too long (max {limit} characters)")
    return text


def add_contact(name: str, phone: str, note: str = "") -> dict[str, str]:
    """Add an emergency contact (names are unique, case-insensitive)."""
    clean_name = _clean_field(name, "name", 80)
    clean_phone = _clean_field(phone, "phone", 40)
    clean_note = _clean_field(note, "note", 200, required=False)
    digits = sum(character.isdigit() for character in clean_phone)
    if digits < 3:
        raise ValueError("phone must contain at least 3 digits")
    allowed = set("0123456789+-() .")
    if any(character not in allowed for character in clean_phone):
        raise ValueError("phone may only contain digits, spaces, +, -, ( and )")
    contacts = _load_contacts()
    lowered = clean_name.casefold()
    if any(item["name"].casefold() == lowered for item in contacts):
        raise ValueError(f"contact already exists: {clean_name}")
    contact = {
        "id": uuid4().hex[:10],
        "name": clean_name,
        "phone": clean_phone,
        "note": clean_note,
    }
    contacts.append(contact)
    _save_contacts(contacts)
    return dict(contact)


def list_contacts() -> list[dict[str, str]]:
    """All saved emergency contacts, sorted by name."""
    return sorted(_load_contacts(), key=lambda item: item["name"].casefold())


def remove_contact(name_or_id: str) -> dict[str, str]:
    """Remove one contact by name (case-insensitive) or id."""
    key = str(name_or_id or "").strip()
    if not key:
        raise ValueError("contact name is required")
    contacts = _load_contacts()
    for index, item in enumerate(contacts):
        if item["id"] == key or item["name"].casefold() == key.casefold():
            removed = contacts.pop(index)
            _save_contacts(contacts)
            return removed
    raise ValueError(f"contact not found: {name_or_id}")


def build_emergency_card(message: str = "") -> dict[str, Any]:
    """Build the emergency card content (contacts + message + timestamp)."""
    text = str(message or "").strip()[:MESSAGE_MAX]
    if not text:
        text = "Emergency alert from Maya AI."
    timestamp = datetime.now().astimezone().isoformat(timespec="seconds")
    contacts = [
        {"name": item["name"], "phone": item["phone"], "note": item["note"]}
        for item in list_contacts()
    ]
    card: dict[str, Any] = {
        "title": "EMERGENCY",
        "timestamp": timestamp,
        "message": text,
        "contacts": contacts,
    }
    card["text"] = render_emergency_card(card)
    return card


def render_emergency_card(card: dict[str, Any]) -> str:
    """Render a card dict as plain text for CLI output."""
    lines = [
        "=== EMERGENCY ALERT ===",
        f"Time: {card.get('timestamp', '')}",
        f"Message: {card.get('message', '')}",
        "Emergency contacts:",
    ]
    contacts = card.get("contacts") or []
    if not contacts:
        lines.append("  (no emergency contacts saved)")
    for contact in contacts:
        line = f"  - {contact.get('name', '')}: {contact.get('phone', '')}"
        if contact.get("note"):
            line += f"  ({contact['note']})"
        lines.append(line)
    lines.append("No SMS or calls were sent automatically.")
    return "\n".join(lines)


def _play_alert_sound() -> dict[str, Any]:
    """Play a short alarm beep sequence with ``winsound`` (Windows only)."""
    if os.name != "nt":
        return {"ok": False, "error": "alarm sound is only available on Windows"}
    try:
        import winsound
    except ImportError:
        return {"ok": False, "error": "winsound is not available"}
    try:
        for frequency, duration in SOUND_BEEPS:
            winsound.Beep(frequency, duration)
        return {"ok": True, "error": ""}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def _show_windows_toast(title: str, message: str) -> dict[str, Any]:
    """Show a local Windows toast via WinRT (best effort, no network)."""
    if os.name != "nt":
        return {"ok": False, "error": "Windows toast is only available on Windows"}
    title_b64 = base64.b64encode(str(title).encode("utf-8")).decode("ascii")
    message_b64 = base64.b64encode(str(message).encode("utf-8")).decode("ascii")
    script = (
        "$ErrorActionPreference='Stop'; "
        "try { "
        "Add-Type -AssemblyName System.Runtime.WindowsRuntime; "
        "$null=[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType=WindowsRuntime]; "
        "$null=[Windows.UI.Notifications.ToastNotification, Windows.UI.Notifications, ContentType=WindowsRuntime]; "
        "$null=[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom, ContentType=WindowsRuntime]; "
        f"$t=[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('{title_b64}')); "
        f"$m=[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('{message_b64}')); "
        "$et=[System.Security.SecurityElement]::Escape($t); "
        "$em=[System.Security.SecurityElement]::Escape($m); "
        "$xml=New-Object Windows.Data.Xml.Dom.XmlDocument; "
        "$xml.LoadXml(\"<toast><visual><binding template='ToastGeneric'><text>$et</text><text>$em</text></binding></visual></toast>\"); "
        "$toast=New-Object Windows.UI.Notifications.ToastNotification $xml; "
        "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('Maya AI').Show($toast); "
        "} catch { [Console]::Error.WriteLine($_.Exception.Message); exit 1 }"
    )
    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", script],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip()
        return {"ok": False, "error": detail or "Windows toast failed"}
    return {"ok": True, "error": ""}


def trigger_alert(
    message: str = "",
    sound: bool = True,
    notify: bool = True,
    ask_permission: bool = True,
) -> dict[str, Any]:
    """Show the emergency card, optionally with sound and a Windows toast.

    Asks permission once before doing anything. Never sends SMS/calls.
    """
    parts = ["show emergency card"]
    if sound:
        parts.append("play short alarm sound")
    if notify:
        parts.append("show Windows notification")
    item = ", ".join(parts) + " (no SMS/calls)"
    if ask_permission and not _ask_permission("Trigger emergency alert", item):
        return {"ok": False, "cancelled": True, "error": "Cancelled"}

    card = build_emergency_card(message)
    sound_result: dict[str, Any] | None = None
    notify_result: dict[str, Any] | None = None
    if sound:
        try:
            sound_result = _play_alert_sound()
        except Exception as exc:
            sound_result = {"ok": False, "error": str(exc)}
    if notify:
        try:
            summary = f"{card['title']}: {card['message']}"
            notify_result = _show_windows_toast("Maya AI Emergency", summary[:240])
        except Exception as exc:
            notify_result = {"ok": False, "error": str(exc)}
    return {
        "ok": True,
        "cancelled": False,
        "error": "",
        "card": card,
        "card_text": card["text"],
        "sound": sound_result,
        "notify": notify_result,
    }


__all__ = [
    "ENV_EMERGENCY_STORE",
    "MESSAGE_MAX",
    "SOUND_BEEPS",
    "store_path",
    "set_permission_gate",
    "add_contact",
    "list_contacts",
    "remove_contact",
    "build_emergency_card",
    "render_emergency_card",
    "trigger_alert",
]
