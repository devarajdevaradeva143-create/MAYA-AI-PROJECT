"""Maya AI media control tools (Windows). LOCAL only.

Sends the standard media keys so any player works (YouTube in a browser,
Spotify, VLC, ...) without app-specific APIs. Volume/mute reuse the
system-control helpers and their permission gate.
"""

from __future__ import annotations

import ctypes
import sys
import time

from .system_control import get_volume, mute_toggle, set_volume

# Virtual-key codes for the Windows media keys.
_MEDIA_KEYS = {
    "play_pause": 0xB3,
    "play": 0xB3,
    "pause": 0xB3,
    "next": 0xB0,
    "prev": 0xB1,
    "previous": 0xB1,
    "stop": 0xB2,
    "mute": 0xAD,
    "volume_up": 0xAF,
    "volume_down": 0xAE,
}

_KEYEVENTF_KEYUP = 0x0002

#: Arrow virtual-key codes (YouTube seeks 5 s per press).
_ARROW_KEYS = {"left": 0x25, "right": 0x27}


def _send_vk(code: int) -> None:
    """Press and release one virtual key (separate for easy test faking)."""
    user32 = ctypes.windll.user32
    user32.keybd_event(code, 0, 0, 0)
    user32.keybd_event(code, 0, _KEYEVENTF_KEYUP, 0)


def send_arrow_key(direction: str, times: int = 1) -> str:
    """Press Left/Right arrow keys (YouTube player seeks ±5 s per press)."""
    direction = (direction or "").strip().lower()
    code = _ARROW_KEYS.get(direction)
    if code is None:
        return f"Unknown direction: {direction or '(empty)'}"
    if sys.platform != "win32":
        return "Keys are only implemented on Windows"
    count = max(1, int(times))
    try:
        for _ in range(count):
            _send_vk(code)
            time.sleep(0.05)
    except Exception as exc:  # noqa: BLE001 - report, never crash the assistant
        return f"Could not send key: {exc}"
    return f"Sent {direction} x{count}"


def send_media_key(action: str) -> str:
    """Press a media key: play/pause/next/prev/stop/mute/volume_up/volume_down."""
    action = (action or "").strip().lower()
    if action not in _MEDIA_KEYS:
        return f"Unknown media action: {action or '(empty)'}"
    if sys.platform != "win32":
        return "Media keys are only implemented on Windows"
    try:
        _send_vk(_MEDIA_KEYS[action])
    except Exception as exc:  # noqa: BLE001 - report, never crash the assistant
        return f"Could not send media key: {exc}"
    return f"Media key sent: {action}"


__all__ = [
    "send_media_key",
    "send_arrow_key",
    "get_volume",
    "set_volume",
    "mute_toggle",
]
