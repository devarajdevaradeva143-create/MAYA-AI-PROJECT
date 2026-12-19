"""Daily briefing tests (no engine, no network)."""

from __future__ import annotations

import json

import pytest
from click.testing import CliRunner

from custom import cli
from custom.tools import briefing, monitor


class _Alert:
    metric = "cpu"
    value = 97
    threshold = 90
    message = "CPU 97% >= 90%"


@pytest.fixture(autouse=True)
def _fake_sources(monkeypatch):
    monkeypatch.setattr(
        briefing.assistant,
        "list_todos",
        lambda: [
            {"task": "finish report", "done": False},
            {"task": "old task", "done": True},
        ],
    )
    monkeypatch.setattr(
        briefing.assistant,
        "list_reminders",
        lambda: [{"text": "call amma", "time": "19:30"}],
    )
    monkeypatch.setattr(
        briefing.assistant, "get_daily_schedule", lambda: "09:00 - standup"
    )
    monkeypatch.setattr(monitor, "get_cpu_usage", lambda: {"usage_percent": 12.0})
    monkeypatch.setattr(
        monitor, "get_ram_usage", lambda: {"percent": 40.0, "free_gb": 8.0}
    )
    monkeypatch.setattr(monitor, "get_battery", lambda: {"percentage": 80, "charging": True})
    monkeypatch.setattr(monitor, "check_thresholds", lambda: [_Alert()])
    monkeypatch.setattr(briefing.birthdays, "upcoming_birthdays", lambda days, today: [])


def test_build_briefing_shape() -> None:
    data = briefing.build_briefing(today="2026-12-04")
    assert data["date"] == "2026-12-04"
    assert [item["task"] for item in data["todos"]] == ["finish report"]
    assert data["reminders"][0]["text"] == "call amma"
    assert data["system"]["cpu_percent"] == 12.0
    assert data["alerts"][0]["metric"] == "cpu"


def test_render_text_contains_sections() -> None:
    text = "\n".join(briefing.render_text(briefing.build_briefing(today="2026-12-04")))
    assert "Daily briefing - 2026-12-04" in text
    assert "finish report" in text
    assert "call amma" in text
    assert "standup" in text
    assert "CPU 12.0%" in text
    assert "CPU 97% >= 90%" in text
    assert "old task" not in text


def test_briefing_includes_upcoming_birthdays(monkeypatch) -> None:
    captured = {}

    def fake_upcoming(days, today):
        captured["days"] = days
        captured["today"] = today
        return [
            {
                "name": "Amma",
                "date": "1970-05-10",
                "note": "call",
                "next_date": "2026-05-10",
                "days_until": 0,
                "age": 56,
                "today": True,
            }
        ]

    monkeypatch.setattr(briefing.birthdays, "upcoming_birthdays", fake_upcoming)
    data = briefing.build_briefing(today="2026-05-10")
    assert captured == {"days": 30, "today": "2026-05-10"}
    assert data["birthdays"][0]["name"] == "Amma"
    text = "\n".join(briefing.render_text(data))
    assert "Birthdays (1 upcoming):" in text
    assert "Amma: today (2026-05-10, turns 56) - call" in text


def test_briefing_without_birthdays_hides_section() -> None:
    text = "\n".join(briefing.render_text(briefing.build_briefing(today="2026-12-04")))
    assert "Birthdays" not in text


def test_missing_sources_do_not_crash(monkeypatch) -> None:
    def boom():
        raise RuntimeError("store broken")

    monkeypatch.setattr(briefing.assistant, "list_todos", boom)
    monkeypatch.setattr(briefing.assistant, "list_reminders", boom)
    monkeypatch.setattr(monitor, "check_thresholds", boom)
    monkeypatch.setattr(briefing.birthdays, "upcoming_birthdays", lambda *a, **k: boom())

    data = briefing.build_briefing()
    assert data["todos"] == []
    assert data["reminders"] == []
    assert data["alerts"] == []
    assert data["birthdays"] == []


def test_cli_briefing_json() -> None:
    result = CliRunner().invoke(cli.main, ["briefing", "--json"])
    assert result.exit_code == 0, result.output
    data = json.loads(result.output)
    assert data["todos"][0]["task"] == "finish report"


def test_cli_briefing_text() -> None:
    result = CliRunner().invoke(cli.main, ["briefing"])
    assert result.exit_code == 0, result.output
    assert "Daily briefing" in result.output
    assert "finish report" in result.output
