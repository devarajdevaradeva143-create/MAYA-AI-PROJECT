"""Tests for Maya AI media control tools."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from custom.tools import media_control


def test_unknown_action_is_reported():
    """Unknown actions fail with a clear message instead of pressing a key."""
    assert "Unknown media action" in media_control.send_media_key("explode")
    assert "Unknown media action" in media_control.send_media_key("")


def test_media_key_is_sent(monkeypatch):
    """A known action maps to its virtual-key code exactly once."""
    sent = []
    monkeypatch.setattr(media_control, "_send_vk", sent.append)

    assert media_control.send_media_key("next") == "Media key sent: next"
    assert sent == [0xB0]


def test_all_actions_map_to_keys(monkeypatch):
    """Every documented action is accepted."""
    sent = []
    monkeypatch.setattr(media_control, "_send_vk", sent.append)

    for action in (
        "play",
        "pause",
        "next",
        "prev",
        "stop",
        "mute",
        "volume_up",
        "volume_down",
    ):
        assert media_control.send_media_key(action).startswith("Media key sent")
    assert len(sent) == 8


def test_arrow_keys(monkeypatch):
    """Seek arrows map to the right virtual keys."""
    sent = []
    monkeypatch.setattr(media_control, "_send_vk", sent.append)

    assert media_control.send_arrow_key("right", 3) == "Sent right x3"
    assert sent == [0x27, 0x27, 0x27]
    assert "Unknown direction" in media_control.send_arrow_key("up")
