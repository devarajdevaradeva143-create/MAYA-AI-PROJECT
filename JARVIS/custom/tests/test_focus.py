"""Tests for Maya AI focus sessions."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from custom.tools import focus


def _use_tmp_store(tmp_path, monkeypatch):
    monkeypatch.setenv(focus.ENV_FOCUS_STORE, str(tmp_path / "focus.json"))


def test_start_status_stop(tmp_path, monkeypatch):
    """A session can be started, inspected and stopped."""
    _use_tmp_store(tmp_path, monkeypatch)
    session = focus.start_focus(25, "study")
    assert session["minutes"] == 25

    status = focus.focus_status()
    assert status["running"] is True
    assert status["label"] == "study"
    assert status["remaining_minutes"] <= 25

    record = focus.stop_focus()
    assert record["elapsed_minutes"] >= 0
    assert focus.focus_status() == {"running": False}


def test_double_start_refused(tmp_path, monkeypatch):
    """Only one session runs at a time."""
    _use_tmp_store(tmp_path, monkeypatch)
    focus.start_focus(10)
    assert "error" in focus.start_focus(10)


def test_stop_without_session(tmp_path, monkeypatch):
    """Stopping nothing reports an error instead of crashing."""
    _use_tmp_store(tmp_path, monkeypatch)
    assert "error" in focus.stop_focus()


def test_minutes_clamped(tmp_path, monkeypatch):
    """Minutes stay in 1..240."""
    _use_tmp_store(tmp_path, monkeypatch)
    assert focus.start_focus(999)["minutes"] == 240
    focus.stop_focus()
    assert focus.start_focus(0)["minutes"] == 1


def test_stats(tmp_path, monkeypatch):
    """Finished sessions are counted in the stats."""
    _use_tmp_store(tmp_path, monkeypatch)
    focus.start_focus(25)
    focus.stop_focus()

    stats = focus.focus_stats()
    assert stats["sessions"] == 1
    assert stats["today_minutes"] >= 0
    assert stats["total_minutes"] >= 0
