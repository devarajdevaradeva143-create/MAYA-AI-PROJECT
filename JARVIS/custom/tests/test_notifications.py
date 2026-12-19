"""Notification summary tests (mocked listener payload, no real notifications)."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from click.testing import CliRunner

from custom import cli
from custom.tools import notifications


def _payload(items=None, ok=True, access="Allowed", error=""):
    return {"ok": ok, "access": access, "error": error, "items": items or []}


def test_parse_payload_handles_valid_single_and_invalid() -> None:
    raw = json.dumps(
        {
            "ok": True,
            "access": "Allowed",
            "error": "",
            "items": [{"app": "Mail", "title": "Hi", "body": "Body", "time": "2026-12-19T10:00:00+00:00"}],
        }
    )
    parsed = notifications._parse_payload(raw)
    assert parsed["ok"] is True and parsed["access"] == "Allowed"
    assert parsed["items"][0]["title"] == "Hi"

    single = notifications._parse_payload(
        json.dumps({"ok": True, "access": "Allowed", "items": {"app": "Chat", "title": "Yo"}})
    )
    assert single["items"] == [
        {"app": "Chat", "title": "Yo", "body": "", "time": ""}
    ]
    assert notifications._parse_payload("") ["ok"] is False
    assert notifications._parse_payload("not json")["ok"] is False
    assert notifications._parse_payload("[]")["ok"] is False
    assert notifications._parse_payload("\ufeff" + raw)["ok"] is True


def test_parse_payload_skips_bad_items_and_caps_fields() -> None:
    raw = json.dumps(
        {
            "ok": True,
            "access": "Allowed",
            "items": [
                "bad",
                {"app": "", "title": "x" * 500, "body": "y" * 900, "time": 123},
            ],
        }
    )
    parsed = notifications._parse_payload(raw)
    item = parsed["items"][0]
    assert item["app"] == "Unknown app"
    assert len(item["title"]) == 300 and len(item["body"]) == 500
    assert item["time"] == "123"


def test_status_never_requests_access(monkeypatch) -> None:
    calls = []

    def fake_run(request_access=True, timeout=notifications.DEFAULT_TIMEOUT):
        calls.append(request_access)
        return _payload([], ok=False, access="Denied", error="Windows notification access is denied.")

    monkeypatch.setattr(notifications, "_run_listener", fake_run)
    status = notifications.notification_status()
    assert calls == [False]
    assert status["ok"] is False and status["supported"] is True
    assert status["access"] == "Denied"
    assert any("Privacy & security" in step for step in status["settings_steps"])

    monkeypatch.setattr(
        notifications,
        "_run_listener",
        lambda request_access=True, timeout=0: _payload([], ok=False, access="Unavailable", error="no winrt"),
    )
    assert notifications.notification_status()["supported"] is False


def test_summary_groups_by_app_newest_first_and_limit(monkeypatch) -> None:
    items = [
        {"app": "Chat", "title": "Old chat", "body": "old", "time": "2026-12-19T08:00:00+00:00"},
        {"app": "Mail", "title": "Invoice", "body": "due", "time": "2026-12-19T10:00:00+00:00"},
        {"app": "Chat", "title": "New chat", "body": "new", "time": "2026-12-19T11:00:00+00:00"},
    ]
    monkeypatch.setattr(
        notifications,
        "_run_listener",
        lambda request_access=True, timeout=0: _payload(items),
    )
    result = notifications.summary()
    assert result["ok"] is True
    assert result["total"] == 3 and result["shown"] == 3
    assert result["group_count"] == 2
    assert [group["app"] for group in result["groups"]] == ["Chat", "Mail"]
    chat = result["groups"][0]
    assert chat["count"] == 2
    assert chat["latest_title"] == "New chat"
    assert chat["latest_body"] == "new"
    assert chat["latest_time"] == "2026-12-19T11:00:00+00:00"
    assert chat["titles"] == ["New chat", "Old chat"]

    limited = notifications.summary(limit=2)
    assert limited["total"] == 3 and limited["shown"] == 2
    assert [group["app"] for group in limited["groups"]] == ["Chat", "Mail"]
    assert limited["groups"][0]["count"] == 1
    assert limited["groups"][0]["latest_title"] == "New chat"

    only_chat = notifications.summary(limit=3)
    monkeypatch.setattr(
        notifications,
        "_run_listener",
        lambda request_access=True, timeout=0: _payload(items[:1]),
    )
    assert only_chat["groups"][1]["count"] == 1


def test_summary_requests_access_and_returns_guidance_when_denied(monkeypatch) -> None:
    calls = []

    def fake_run(request_access=True, timeout=notifications.DEFAULT_TIMEOUT):
        calls.append(request_access)
        return _payload([], ok=False, access="Denied", error="Windows notification access is denied.")

    monkeypatch.setattr(notifications, "_run_listener", fake_run)
    result = notifications.summary()
    assert calls == [True]
    assert result["ok"] is False
    assert result["groups"] == [] and result["total"] == 0
    assert "denied" in result["error"]
    assert result["settings_steps"] == notifications.SETTINGS_STEPS

    monkeypatch.setattr(
        notifications,
        "_run_listener",
        lambda request_access=True, timeout=0: _payload([], ok=False, access="Unspecified", error=""),
    )
    fallback = notifications.summary(limit=5)
    assert fallback["ok"] is False
    assert "unavailable" in fallback["error"].lower()


def test_summary_empty_success_and_validation(monkeypatch) -> None:
    monkeypatch.setattr(
        notifications,
        "_run_listener",
        lambda request_access=True, timeout=0: _payload([]),
    )
    result = notifications.summary()
    assert result["ok"] is True and result["groups"] == [] and result["total"] == 0
    with pytest.raises(ValueError, match="whole number"):
        notifications.summary("many")
    with pytest.raises(ValueError, match="at least 1"):
        notifications.summary(0)


def test_run_listener_non_windows_and_missing_powershell(monkeypatch) -> None:
    monkeypatch.setattr(notifications.os, "name", "posix")
    assert "Windows" in notifications._run_listener()["error"]

    monkeypatch.setattr(notifications.os, "name", "nt")

    def missing(args, **kwargs):
        raise FileNotFoundError("powershell")

    monkeypatch.setattr(notifications.subprocess, "run", missing)
    result = notifications._run_listener()
    assert result["ok"] is False and "powershell" in result["error"].lower()


def test_run_listener_handles_timeout_and_invalid_output(monkeypatch) -> None:
    def timeout(args, **kwargs):
        raise notifications.subprocess.TimeoutExpired(args, 1)

    monkeypatch.setattr(notifications.subprocess, "run", timeout)
    assert "timed out" in notifications._run_listener()["error"]

    def empty(args, **kwargs):
        return SimpleNamespace(returncode=0, stdout="", stderr="boom")

    monkeypatch.setattr(notifications.subprocess, "run", empty)
    result = notifications._run_listener()
    assert result["ok"] is False and "boom" in result["error"]


def test_cli_status_and_summary(monkeypatch) -> None:
    monkeypatch.setattr(
        cli.notifications_tool,
        "notification_status",
        lambda: {
            "ok": True,
            "access": "Allowed",
            "supported": True,
            "error": "",
            "items": [],
            "settings_steps": [],
        },
    )
    runner = CliRunner()
    result = runner.invoke(cli.main, ["notifications", "status"])
    assert result.exit_code == 0, result.output
    assert "Notification access: Allowed" in result.output

    result = runner.invoke(cli.main, ["notifications", "status", "--json"])
    assert result.exit_code == 0 and json.loads(result.output)["access"] == "Allowed"

    monkeypatch.setattr(
        cli.notifications_tool,
        "summary",
        lambda limit=20: {
            "ok": True,
            "access": "Allowed",
            "error": "",
            "groups": [
                {
                    "app": "Chat",
                    "count": 2,
                    "latest_title": "New chat",
                    "latest_body": "See you soon",
                    "latest_time": "2026-12-19T11:00:00+00:00",
                    "titles": ["New chat", "Old chat"],
                }
            ],
            "items": [],
            "total": 2,
            "shown": 2,
            "group_count": 1,
            "settings_steps": [],
        },
    )
    result = runner.invoke(cli.main, ["notifications", "summary", "--limit", "5"])
    assert result.exit_code == 0, result.output
    assert "Recent notifications (2 read, 1 app(s)):" in result.output
    assert "Chat (2)" in result.output
    assert "New chat" in result.output
    assert "See you soon" in result.output

    result = runner.invoke(cli.main, ["notifications", "summary", "--json"])
    assert result.exit_code == 0 and json.loads(result.output)["group_count"] == 1


def test_cli_status_denied_summary_empty_and_denied(monkeypatch) -> None:
    denied = {
        "ok": False,
        "access": "Denied",
        "supported": True,
        "error": "Windows notification access is denied.",
        "settings_steps": notifications.SETTINGS_STEPS,
        "items": [],
        "groups": [],
        "total": 0,
        "shown": 0,
        "group_count": 0,
    }
    monkeypatch.setattr(cli.notifications_tool, "notification_status", lambda: denied)
    monkeypatch.setattr(cli.notifications_tool, "summary", lambda limit=20: denied)
    runner = CliRunner()

    result = runner.invoke(cli.main, ["notifications", "status"])
    assert result.exit_code == 0, result.output
    assert "Notification access: Denied" in result.output
    assert "Privacy & security" in result.output

    result = runner.invoke(cli.main, ["notifications", "summary"])
    assert result.exit_code == 0, result.output
    assert "Could not read notifications" in result.output
    assert "Privacy & security" in result.output

    empty = {
        "ok": True,
        "access": "Allowed",
        "error": "",
        "groups": [],
        "items": [],
        "total": 0,
        "shown": 0,
        "group_count": 0,
        "settings_steps": [],
    }
    monkeypatch.setattr(cli.notifications_tool, "summary", lambda limit=20: empty)
    result = runner.invoke(cli.main, ["notifications", "summary"])
    assert result.exit_code == 0 and "No recent notifications." in result.output
