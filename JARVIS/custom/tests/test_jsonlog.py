"""Structured JSONL log tests."""

from __future__ import annotations

import json

import pytest
from click.testing import CliRunner

from custom import cli
from custom.tools import jsonlog


@pytest.fixture()
def log_file(tmp_path, monkeypatch):
    path = tmp_path / "logs" / "maya.jsonl"
    monkeypatch.setenv(jsonlog.ENV_LOG_FILE, str(path))
    return path


def test_event_appends_json_line(log_file) -> None:
    record = jsonlog.event("doctor.run", failed=0, warnings=2)
    assert record["event"] == "doctor.run"
    assert record["level"] == "info"
    assert record["failed"] == 0

    lines = log_file.read_text(encoding="utf-8").splitlines()
    assert json.loads(lines[0])["warnings"] == 2


def test_level_defaults_and_custom(log_file) -> None:
    jsonlog.event("engine.error", level="error", code="server_down")
    event = jsonlog.tail(1)[0]
    assert event["level"] == "error"
    assert event["code"] == "server_down"


def test_long_values_are_truncated(log_file) -> None:
    jsonlog.event("x", text="y" * 1000)
    assert len(jsonlog.tail(1)[0]["text"]) == jsonlog.MAX_FIELD


def test_tail_limit_and_corrupt_lines(log_file) -> None:
    jsonlog.event("a")
    jsonlog.event("b")
    with open(log_file, "a", encoding="utf-8") as handle:
        handle.write("garbage\n")
    jsonlog.event("c")

    events = jsonlog.tail(2)
    assert [event["event"] for event in events] == ["b", "c"]


def test_tail_without_file(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv(jsonlog.ENV_LOG_FILE, str(tmp_path / "missing.jsonl"))
    assert jsonlog.tail(5) == []


def test_cli_logs_tail_and_path(log_file) -> None:
    jsonlog.event("cli.command", command="doctor")
    runner = CliRunner()

    result = runner.invoke(cli.main, ["logs", "tail"])
    assert result.exit_code == 0
    assert "cli.command" in result.output

    result = runner.invoke(cli.main, ["logs", "tail", "--json"])
    assert result.exit_code == 0
    assert json.loads(result.output.strip().splitlines()[0])["event"] == "cli.command"

    result = runner.invoke(cli.main, ["logs", "path"])
    assert result.exit_code == 0
    assert str(log_file) in result.output
