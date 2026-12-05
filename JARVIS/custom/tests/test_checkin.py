"""Tests for Maya AI check-in tools."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from custom.tools import checkin


def _use_tmp_store(tmp_path, monkeypatch):
    monkeypatch.setenv(checkin.ENV_CHECKIN_STORE, str(tmp_path / "checkins.json"))


def test_add_and_list(tmp_path, monkeypatch):
    """A saved check-in comes back with all fields."""
    _use_tmp_store(tmp_path, monkeypatch)
    entry = checkin.add_checkin("tired", 2, "long day")
    assert entry["mood"] == "tired"
    assert entry["energy"] == 2

    items = checkin.list_checkins()
    assert len(items) == 1
    assert items[0]["note"] == "long day"


def test_energy_is_clamped(tmp_path, monkeypatch):
    """Energy stays in 1..5 and bad input falls back to 3."""
    _use_tmp_store(tmp_path, monkeypatch)
    assert checkin.add_checkin("ok", 9)["energy"] == 5
    assert checkin.add_checkin("ok", 0)["energy"] == 1
    assert checkin.add_checkin("ok", "bad")["energy"] == 3


def test_summary(tmp_path, monkeypatch):
    """Summary counts moods, averages energy and keeps the last entry."""
    _use_tmp_store(tmp_path, monkeypatch)
    checkin.add_checkin("happy", 4)
    checkin.add_checkin("happy", 5)
    checkin.add_checkin("tired", 2)

    summary = checkin.checkin_summary()
    assert summary["count"] == 3
    assert summary["moods"] == {"happy": 2, "tired": 1}
    assert summary["avg_energy"] == 3.67
    assert summary["last"]["mood"] == "tired"


def test_corrupt_store_reads_empty(tmp_path, monkeypatch):
    """A corrupt file never crashes; it reads as empty."""
    path = tmp_path / "checkins.json"
    path.write_text("{not json", encoding="utf-8")
    monkeypatch.setenv(checkin.ENV_CHECKIN_STORE, str(path))
    assert checkin.list_checkins() == []
