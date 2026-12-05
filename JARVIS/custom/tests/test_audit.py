"""Tests for the local append-only audit log."""

from __future__ import annotations

import json

import pytest
from click.testing import CliRunner

from custom import cli
from custom.tools import audit


@pytest.fixture()
def audit_file(tmp_path, monkeypatch):
    path = tmp_path / "audit.log"
    monkeypatch.setenv(audit.ENV_AUDIT_LOG, str(path))
    return path


def test_record_appends_json_line(audit_file) -> None:
    event = audit.record("devices.export", detail="device=phone files=3")
    assert event["action"] == "devices.export"
    assert event["status"] == "ok"
    assert event["ts"].endswith("+00:00")

    lines = audit_file.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    assert json.loads(lines[0])["detail"] == "device=phone files=3"


def test_secrets_are_redacted(audit_file) -> None:
    audit.record(
        "security.pin_changed",
        detail="pin=1234 code: abcd1234 api_key = sk-secret token=abc",
    )
    raw = audit_file.read_text(encoding="utf-8")
    for secret in ("1234", "abcd1234", "sk-secret", "token=abc"):
        assert secret not in raw
    assert "<redacted>" in raw


def test_control_characters_are_stripped(audit_file) -> None:
    audit.record("x", detail="line1\x00line2\nline3")
    event = audit.tail(1)[0]
    assert "\x00" not in event["detail"]
    assert "\n" not in event["detail"]


def test_tail_returns_oldest_first_and_honours_limit(audit_file) -> None:
    for index in range(5):
        audit.record(f"step.{index}")
    events = audit.tail(3)
    assert [event["action"] for event in events] == ["step.2", "step.3", "step.4"]


def test_tail_skips_corrupt_lines(audit_file) -> None:
    audit.record("good.1")
    audit_file.write_text(
        audit_file.read_text(encoding="utf-8") + "not json\n" + '{"action": "good.2"}\n',
        encoding="utf-8",
    )
    events = audit.tail(10)
    assert [event["action"] for event in events] == ["good.1", "good.2"]


def test_tail_without_file_is_empty(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv(audit.ENV_AUDIT_LOG, str(tmp_path / "missing.log"))
    assert audit.tail(5) == []


def test_status_reports_counts(audit_file) -> None:
    audit.record("a")
    audit.record("b")
    st = audit.status()
    assert st["exists"] is True
    assert st["events"] == 2
    assert st["path_override"] is True


def test_extra_values_are_serialised_and_shortened(audit_file) -> None:
    audit.record("x", big="y" * 500, number=7)
    extra = audit.tail(1)[0]["extra"]
    assert len(extra["big"]) == audit.MAX_EXTRA_VALUE
    assert extra["number"] == "7"


def test_cli_audit_tail_and_status(audit_file) -> None:
    audit.record("devices.import", detail="files=2")
    runner = CliRunner()

    result = runner.invoke(cli.main, ["audit", "tail"])
    assert result.exit_code == 0
    assert "devices.import" in result.output

    result = runner.invoke(cli.main, ["audit", "status"])
    assert result.exit_code == 0
    assert "events: 1" in result.output
