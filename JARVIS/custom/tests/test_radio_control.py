"""Tests for Maya AI radio control tools."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from custom.tools import radio_control


def test_radio_status_keys(monkeypatch):
    """Status bundles every radio plus the admin flag."""
    monkeypatch.setattr(radio_control, "wifi_status", lambda: {"connected": False})
    monkeypatch.setattr(radio_control, "bluetooth_status", lambda: {"enabled": False})
    monkeypatch.setattr(radio_control, "airplane_mode", lambda: False)
    monkeypatch.setattr(radio_control, "location_status", lambda: "Deny")
    monkeypatch.setattr(radio_control, "is_admin", lambda: False)

    status = radio_control.radio_status()
    assert set(status) == {"wifi", "bluetooth", "airplane_mode", "location", "admin"}


def test_location_switch_writes_allow(monkeypatch):
    """Location is a per-user registry value (no admin needed)."""
    calls = []
    monkeypatch.setattr(radio_control, "_ask_permission", lambda action, item: True)
    monkeypatch.setattr(radio_control, "_reg_write", lambda *args: calls.append(args) or "")
    monkeypatch.setattr(radio_control, "location_status", lambda: "Allow")

    assert radio_control.set_location(True) == "Location: Allow"
    assert calls[0][:3] == ("HKCU", radio_control.LOCATION_KEY, "Value")
    assert calls[0][3] == "Allow"


def test_switch_cancelled_without_permission(monkeypatch):
    """No permission means no change, for every switch."""
    monkeypatch.setattr(radio_control, "_ask_permission", lambda action, item: False)
    assert radio_control.set_wifi(False) == "Cancelled"
    assert radio_control.set_bluetooth(False) == "Cancelled"
    assert radio_control.set_airplane(True) == "Cancelled"
    assert radio_control.set_location(True) == "Cancelled"


def test_wifi_reports_admin_required(monkeypatch):
    """Windows elevation errors are reported honestly, not as success."""
    monkeypatch.setattr(radio_control, "_ask_permission", lambda action, item: True)
    monkeypatch.setattr(radio_control, "_wifi_interface_name", lambda: "Wi-Fi")
    monkeypatch.setattr(
        radio_control, "_run", lambda cmd, timeout=20.0: "Access is denied."
    )

    assert "Admin rights required" in radio_control.set_wifi(False)


def test_airplane_mode_reads_registry(monkeypatch):
    """Airplane mode is derived from SystemRadioState."""
    monkeypatch.setattr(radio_control, "_reg_read", lambda hive, key, name: "1")
    assert radio_control.airplane_mode() is True
    monkeypatch.setattr(radio_control, "_reg_read", lambda hive, key, name: "0")
    assert radio_control.airplane_mode() is False
