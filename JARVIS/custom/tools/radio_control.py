"""Maya AI radio control: Wi-Fi, Bluetooth, airplane mode, location (Windows).

Reads are best-effort and safe. Writes go through the permission gate and
report honestly when Windows requires administrator rights instead of
pretending success.
"""

from __future__ import annotations

import ctypes
import subprocess
import sys
import threading
from typing import Any, Dict

_GATE = None
_GATE_LOCK = threading.RLock()

AIRPLANE_KEY = r"SYSTEM\CurrentControlSet\Control\RadioManagement\SystemRadioState"
LOCATION_KEY = (
    r"Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager"
    r"\ConsentStore\location"
)


def set_permission_gate(fn) -> None:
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
        answer = input(f"[permission] {action} '{item}'? [y/N]: ")
        return answer.strip().lower() in ("y", "yes", "true", "1")
    except Exception:
        return False


def _run(cmd: list, timeout: float = 20.0) -> str:
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return (result.stdout or "").strip() or (result.stderr or "").strip()
    except Exception as exc:  # noqa: BLE001 - report, never crash
        return str(exc)


def _ps(script: str, timeout: float = 20.0) -> str:
    return _run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
        timeout,
    )


def is_admin() -> bool:
    """True when the current process can change machine-wide settings."""
    if sys.platform != "win32":
        return False
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def _reg_read(hive: str, key: str, name: str) -> str:
    out = _run(["reg", "query", f"{hive}\\{key}", "/v", name])
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 3 and parts[0].lower() == name.lower():
            return parts[-1]
    return ""


def _reg_write(
    hive: str, key: str, name: str, value: str, value_type: str = "REG_DWORD"
) -> str:
    return _run(
        ["reg", "add", f"{hive}\\{key}", "/v", name, "/t", value_type, "/d", value, "/f"]
    )


def _access_denied(text: str) -> bool:
    lower = text.lower()
    return "access is denied" in lower or "requires elevation" in lower


# ── status ────────────────────────────────────────────────────────────────

def _wifi_interface_name() -> str:
    if sys.platform != "win32":
        return ""
    # `netsh wlan show interfaces` names the active wireless interface.
    for line in _run(["netsh", "wlan", "show", "interfaces"]).splitlines():
        line = line.strip()
        if line.lower().startswith("name") and ":" in line:
            name = line.split(":", 1)[1].strip()
            if name:
                return name
    out = _ps(
        "Get-NetAdapter -Physical -ErrorAction SilentlyContinue | "
        "Where-Object { $_.InterfaceDescription -match 'Wi-Fi|Wireless' } | "
        "Select-Object -First 1 -ExpandProperty Name"
    )
    return out.splitlines()[0].strip() if out else ""


def wifi_status() -> Dict[str, Any]:
    """Return Wi-Fi adapter state, SSID and link state."""
    info: Dict[str, Any] = {
        "adapter": "",
        "adapter_state": "unknown",
        "ssid": "",
        "connected": False,
    }
    if sys.platform != "win32":
        return info

    name = _wifi_interface_name()
    info["adapter"] = name
    if name:
        for line in _run(["netsh", "interface", "show", "interface"]).splitlines():
            if name.lower() not in line.lower():
                continue
            parts = line.split()
            if len(parts) >= 2 and parts[0].lower() in ("enabled", "disabled"):
                info["adapter_state"] = f"{parts[0]}/{parts[1]}"
            elif parts:
                info["adapter_state"] = parts[0]
            break

    for line in _run(["netsh", "wlan", "show", "interfaces"]).splitlines():
        line = line.strip()
        lower = line.lower()
        if lower.startswith("ssid") and "bssid" not in lower and ":" in line:
            info["ssid"] = line.split(":", 1)[1].strip()
        elif lower.startswith("state") and ":" in line:
            info["connected"] = "connected" in lower
    return info


def bluetooth_status() -> Dict[str, Any]:
    """Return whether a Bluetooth adapter is enabled."""
    info: Dict[str, Any] = {"adapter": "", "enabled": False}
    if sys.platform != "win32":
        return info
    out = _ps(
        "Get-PnpDevice -Class Bluetooth -Status OK -ErrorAction SilentlyContinue | "
        "Select-Object -First 1 -ExpandProperty FriendlyName"
    )
    if out:
        info["adapter"] = out.splitlines()[0].strip()
        info["enabled"] = True
    return info


def airplane_mode() -> bool:
    """True when Windows airplane mode is on."""
    if sys.platform != "win32":
        return False
    return _reg_read("HKLM", AIRPLANE_KEY, "SystemRadioState") == "1"


def location_status() -> str:
    """Return the per-user location consent value (Allow / Deny / unknown)."""
    if sys.platform != "win32":
        return "unknown"
    return _reg_read("HKCU", LOCATION_KEY, "Value") or "unknown"


def radio_status() -> Dict[str, Any]:
    """One dict with every radio state."""
    return {
        "wifi": wifi_status(),
        "bluetooth": bluetooth_status(),
        "airplane_mode": airplane_mode(),
        "location": location_status(),
        "admin": is_admin(),
    }


# ── switches (permission gated) ───────────────────────────────────────────

def set_wifi(enabled: bool) -> str:
    """Enable/disable the Wi-Fi adapter (needs admin on Windows)."""
    action = "Turn Wi-Fi " + ("on" if enabled else "off")
    if not _ask_permission(action, "network adapter"):
        return "Cancelled"
    if sys.platform != "win32":
        return "Wi-Fi toggle is only implemented on Windows"

    name = _wifi_interface_name()
    if not name:
        return "Wi-Fi adapter not found"
    admin = "enable" if enabled else "disable"
    out = _run(["netsh", "interface", "set", "interface", f"name={name}", f"admin={admin}"])
    if _access_denied(out):
        return "Admin rights required - run Maya as administrator"
    if out:
        return f"Wi-Fi {admin} failed: {out[:200]}"
    state = wifi_status()
    return (
        f"Wi-Fi {admin}d ({name}) - adapter {state['adapter_state']}, "
        f"connected: {state['connected']}"
    )


def set_bluetooth(enabled: bool) -> str:
    """Enable/disable the Bluetooth adapter (needs admin on Windows)."""
    action = "Turn Bluetooth " + ("on" if enabled else "off")
    if not _ask_permission(action, "bluetooth adapter"):
        return "Cancelled"
    if sys.platform != "win32":
        return "Bluetooth toggle is only implemented on Windows"

    if enabled:
        cmdlet = "Enable-PnpDevice"
        status = "Error"
    else:
        cmdlet = "Disable-PnpDevice"
        status = "OK"
    out = _ps(
        f"Get-PnpDevice -Class Bluetooth -Status {status} -ErrorAction SilentlyContinue | "
        f"{cmdlet} -Confirm:$false"
    )
    if _access_denied(out):
        return "Admin rights required - run Maya as administrator"
    if out and "error" in out.lower():
        return f"Bluetooth change failed: {out[:200]}"
    state = bluetooth_status()
    return f"Bluetooth adapter enabled: {state['enabled']}"


def set_airplane(enabled: bool) -> str:
    """Turn airplane mode on/off (needs admin on Windows)."""
    action = "Turn airplane mode " + ("on" if enabled else "off")
    if not _ask_permission(action, "all radios"):
        return "Cancelled"
    if sys.platform != "win32":
        return "Airplane mode is only implemented on Windows"

    out = _reg_write("HKLM", AIRPLANE_KEY, "SystemRadioState", "1" if enabled else "0")
    if _access_denied(out):
        return "Admin rights required - run Maya as administrator"
    return f"Airplane mode: {'on' if airplane_mode() else 'off'}"


def set_location(enabled: bool) -> str:
    """Allow/deny location for the current user (no admin needed)."""
    action = "Turn location " + ("on" if enabled else "off")
    if not _ask_permission(action, "location access"):
        return "Cancelled"
    if sys.platform != "win32":
        return "Location toggle is only implemented on Windows"

    _reg_write(
        "HKCU",
        LOCATION_KEY,
        "Value",
        "Allow" if enabled else "Deny",
        "REG_SZ",
    )
    return f"Location: {location_status()}"


__all__ = [
    "radio_status",
    "wifi_status",
    "bluetooth_status",
    "airplane_mode",
    "location_status",
    "set_wifi",
    "set_bluetooth",
    "set_airplane",
    "set_location",
    "set_permission_gate",
    "is_admin",
]
