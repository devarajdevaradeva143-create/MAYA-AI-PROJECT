"""Battery saver tests (mocked psutil/powercfg, no system changes)."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from click.testing import CliRunner

from custom import cli
from custom.tools import battery_saver


@pytest.fixture()
def fake_battery(monkeypatch):
    state = {
        "info": {"percentage": 76, "charging": True, "secs_left": 3660},
        "scheme": {"guid": "381b4222-f694-41f0-9685-ff5bb260df2e", "name": "Balanced"},
    }
    monkeypatch.setattr(
        battery_saver.monitor, "get_battery", lambda: state["info"]
    )
    monkeypatch.setattr(
        battery_saver, "_get_active_power_scheme", lambda: state["scheme"]
    )
    return state


def test_battery_report_wraps_monitor(fake_battery) -> None:
    report = battery_saver.battery_report()
    assert report["percentage"] == 76.0
    assert report["percentage_text"] == "76%"
    assert report["charging"] is True
    assert report["time_left"] == "1h 1m"
    assert report["power_scheme"]["name"] == "Balanced"


def test_battery_report_handles_unknown_values(fake_battery) -> None:
    fake_battery["info"] = {"percentage": "N/A (desktop)", "charging": "N/A", "note": "no battery"}
    report = battery_saver.battery_report()
    assert report["percentage"] is None
    assert report["percentage_text"] == "N/A (desktop)"
    assert report["charging"] is None
    assert report["time_left"] is None
    assert report["note"] == "no battery"


def test_active_power_scheme_parsing(monkeypatch) -> None:
    monkeypatch.setattr(battery_saver, "_is_windows", lambda: True)

    def fake_run(args, **kwargs):
        assert args == ["powercfg", "/getactivescheme"]
        return SimpleNamespace(
            returncode=0,
            stdout="Power Scheme GUID: a1841308-3541-4fab-bc81-f71556f20b4a  (Power saver)\n",
            stderr="",
        )

    monkeypatch.setattr(battery_saver.subprocess, "run", fake_run)
    scheme = battery_saver._get_active_power_scheme()
    assert scheme == {
        "guid": "a1841308-3541-4fab-bc81-f71556f20b4a",
        "name": "Power saver",
    }


def test_active_power_scheme_failures(monkeypatch) -> None:
    monkeypatch.setattr(battery_saver, "_is_windows", lambda: False)
    assert battery_saver._get_active_power_scheme() is None

    monkeypatch.setattr(battery_saver, "_is_windows", lambda: True)

    def fail(args, **kwargs):
        raise FileNotFoundError("powercfg")

    monkeypatch.setattr(battery_saver.subprocess, "run", fail)
    assert battery_saver._get_active_power_scheme() is None

    def bad(args, **kwargs):
        return SimpleNamespace(returncode=1, stdout="", stderr="denied")

    monkeypatch.setattr(battery_saver.subprocess, "run", bad)
    assert battery_saver._get_active_power_scheme() is None


def test_tips_low_moderate_high_and_unknown() -> None:
    low = battery_saver.battery_tips({"percentage": 15.0, "charging": False})
    assert "critically low" in low[0] and any("Battery saver" in tip for tip in low)
    low_charging = battery_saver.battery_tips({"percentage": 15.0, "charging": True})
    assert "charging" in low_charging[0]

    moderate = battery_saver.battery_tips({"percentage": 40.0, "charging": False})
    assert "Battery saver" in moderate[0] and "Wi-Fi" in moderate[1]

    high = battery_saver.battery_tips({"percentage": 80.0, "charging": False})
    assert "plenty for now" in high[0]
    assert not any("nearly full" in tip for tip in high)

    full = battery_saver.battery_tips({"percentage": 100.0, "charging": True})
    assert "nearly full" in full[-2]

    unknown = battery_saver.battery_tips({"percentage": None, "charging": None})
    assert "unavailable" in unknown[0]


def test_set_power_scheme_permission_denied(monkeypatch) -> None:
    monkeypatch.setattr(battery_saver, "_is_windows", lambda: True)
    monkeypatch.setattr(battery_saver, "_ask_permission", lambda action, item: False)
    called = []
    monkeypatch.setattr(
        battery_saver.subprocess, "run", lambda *a, **k: called.append(a)
    )
    result = battery_saver.set_power_scheme("on")
    assert result["ok"] is False and result["cancelled"] is True
    assert called == []


def test_set_power_scheme_success_and_failures(monkeypatch) -> None:
    monkeypatch.setattr(battery_saver, "_is_windows", lambda: True)
    calls = []

    def ok_run(args, **kwargs):
        calls.append(args)
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(battery_saver.subprocess, "run", ok_run)
    result = battery_saver.set_power_scheme("on", ask_permission=False)
    assert result["ok"] is True and result["scheme"] == "Power saver"
    assert calls[-1] == [
        "powercfg",
        "/setactive",
        battery_saver.POWER_SCHEMES["saver"]["guid"],
    ]

    result = battery_saver.set_power_scheme("off", ask_permission=False)
    assert result["ok"] is True and result["scheme"] == "Balanced"

    monkeypatch.setattr(
        battery_saver.subprocess,
        "run",
        lambda args, **kwargs: SimpleNamespace(returncode=1, stdout="", stderr="requires elevation"),
    )
    failed = battery_saver.set_power_scheme("on", ask_permission=False)
    assert failed["ok"] is False and "requires elevation" in failed["error"]

    def missing(args, **kwargs):
        raise FileNotFoundError("powercfg")

    monkeypatch.setattr(battery_saver.subprocess, "run", missing)
    assert "not found" in battery_saver.set_power_scheme("on", ask_permission=False)["error"]

    monkeypatch.setattr(battery_saver, "_is_windows", lambda: False)
    assert "only available on Windows" in battery_saver.set_power_scheme(
        "on", ask_permission=False
    )["error"]

    with pytest.raises(ValueError):
        battery_saver.set_power_scheme("turbo")


def test_cli_status_tips_and_json(fake_battery) -> None:
    runner = CliRunner()
    result = runner.invoke(cli.main, ["battery", "status"])
    assert result.exit_code == 0, result.output
    assert "Battery: 76% (charging)" in result.output
    assert "Time left: 1h 1m" in result.output
    assert "Power plan: Balanced" in result.output

    result = runner.invoke(cli.main, ["battery", "status", "--json"])
    assert result.exit_code == 0, result.output
    assert json.loads(result.output)["percentage"] == 76.0

    result = runner.invoke(cli.main, ["battery", "tips"])
    assert result.exit_code == 0, result.output
    assert "Battery tips:" in result.output and "Battery saver" in result.output


def test_cli_saver_confirmation_and_result(fake_battery, monkeypatch) -> None:
    calls = []

    def fake_set(choice, ask_permission=True):
        calls.append((choice, ask_permission))
        return {"ok": True, "message": "Power plan set to Power saver."}

    monkeypatch.setattr(cli.battery_saver_tool, "set_power_scheme", fake_set)
    runner = CliRunner()

    result = runner.invoke(cli.main, ["battery", "saver", "on"], input="n\n")
    assert result.exit_code == 0 and "Cancelled" in result.output and calls == []

    result = runner.invoke(cli.main, ["battery", "saver", "on"], input="y\n")
    assert result.exit_code == 0, result.output
    assert "Power plan set to Power saver." in result.output
    assert calls == [("on", False)]

    result = runner.invoke(cli.main, ["battery", "saver", "off", "--yes"])
    assert result.exit_code == 0 and calls[-1] == ("off", False)

    monkeypatch.setattr(
        cli.battery_saver_tool,
        "set_power_scheme",
        lambda choice, ask_permission=True: {"ok": False, "error": "admin required"},
    )
    result = runner.invoke(cli.main, ["battery", "saver", "on", "--yes"])
    assert result.exit_code != 0 and "admin required" in result.output
