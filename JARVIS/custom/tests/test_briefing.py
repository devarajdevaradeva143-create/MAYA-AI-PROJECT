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
    monkeypatch.setattr(
        monitor, "get_battery", lambda: {"percentage": 80, "charging": True}
    )
    monkeypatch.setattr(monitor, "check_thresholds", lambda: [_Alert()])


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


def test_missing_sources_do_not_crash(monkeypatch) -> None:
    def boom():
        raise RuntimeError("store broken")

    monkeypatch.setattr(briefing.assistant, "list_todos", boom)
    monkeypatch.setattr(briefing.assistant, "list_reminders", boom)
    monkeypatch.setattr(monitor, "check_thresholds", boom)

    data = briefing.build_briefing()
    assert data["todos"] == []
    assert data["reminders"] == []
    assert data["alerts"] == []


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
