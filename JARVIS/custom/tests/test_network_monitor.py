"""Network monitor tests (mocked psutil/time/httpx, no real network)."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from click.testing import CliRunner

from custom import cli
from custom.tools import network_monitor


def _install_fake_psutil(monkeypatch, counters, stats=None):
    calls = {"n": 0}

    def net_io_counters():
        value = counters[min(calls["n"], len(counters) - 1)]
        calls["n"] += 1
        return value

    fake_psutil = SimpleNamespace(
        net_io_counters=net_io_counters,
        net_if_stats=lambda: stats or {},
    )
    monkeypatch.setattr(network_monitor, "psutil", fake_psutil)
    return calls


def test_network_report_rates_totals_and_interfaces(monkeypatch) -> None:
    _install_fake_psutil(
        monkeypatch,
        [
            SimpleNamespace(bytes_sent=1024 * 1024, bytes_recv=2 * 1024 * 1024),
            SimpleNamespace(bytes_sent=1024 * 1024 + 2048, bytes_recv=2 * 1024 * 1024 + 4096),
        ],
        stats={
            "Wi-Fi": SimpleNamespace(isup=True, speed=866),
            "Loopback Pseudo-Interface 1": SimpleNamespace(isup=True, speed=1000),
            "Ethernet": SimpleNamespace(isup=False, speed=1000),
            "Bluetooth Network Connection": SimpleNamespace(isup=True, speed=3),
        },
    )
    sleeps = []
    monkeypatch.setattr(network_monitor.time, "sleep", lambda seconds: sleeps.append(seconds))
    ticks = iter([100.0, 102.0])
    monkeypatch.setattr(network_monitor.time, "monotonic", lambda: next(ticks))

    report = network_monitor.network_report(sample_seconds=2)
    assert sleeps == [2.0]
    assert report["totals_label"] == "since boot"
    assert report["up_kbps"] == 1.0
    assert report["down_kbps"] == 2.0
    assert report["sample_seconds"] == 2.0
    assert report["bytes_sent"] == 1024 * 1024 + 2048
    assert report["bytes_recv"] == 2 * 1024 * 1024 + 4096
    assert [item["name"] for item in report["interfaces"]] == [
        "Bluetooth Network Connection",
        "Wi-Fi",
    ]


def test_network_report_zero_sample_no_sleep(monkeypatch) -> None:
    _install_fake_psutil(
        monkeypatch,
        [SimpleNamespace(bytes_sent=100, bytes_recv=200)] * 2,
    )
    sleeps = []
    monkeypatch.setattr(network_monitor.time, "sleep", lambda seconds: sleeps.append(seconds))
    monkeypatch.setattr(network_monitor.time, "monotonic", lambda: 50.0)
    report = network_monitor.network_report(0)
    assert sleeps == []
    assert report["interfaces"] == []


def test_network_report_errors(monkeypatch) -> None:
    monkeypatch.setattr(network_monitor, "psutil", None)
    assert "psutil" in network_monitor.network_report()["error"]

    _install_fake_psutil(monkeypatch, [SimpleNamespace(bytes_sent=0, bytes_recv=0)])
    with pytest.raises(ValueError, match="sample"):
        network_monitor.network_report(-1)
    with pytest.raises(ValueError):
        network_monitor.network_report("soon")

    class Broken:
        @staticmethod
        def net_io_counters():
            raise RuntimeError("no counters")

    monkeypatch.setattr(network_monitor, "psutil", Broken)
    assert "could not read" in network_monitor.network_report()["error"]


def test_speed_test_mocked_download_and_permission(monkeypatch) -> None:
    monkeypatch.setattr(network_monitor, "_ask_permission", lambda action, item: True)
    fetched = {}

    def fake_fetch(url, timeout):
        fetched["url"] = url
        fetched["timeout"] = timeout
        return b"x" * network_monitor.SPEEDTEST_BYTES

    monkeypatch.setattr(network_monitor, "_fetch_speedtest_bytes", fake_fetch)
    ticks = iter([10.0, 12.0])
    monkeypatch.setattr(network_monitor.time, "perf_counter", lambda: next(ticks))
    result = network_monitor.speed_test()
    assert result["ok"] is True
    assert result["mbps"] == 20.0
    assert result["megabytes"] == 5.0
    assert result["seconds"] == 2.0
    assert fetched["url"] == network_monitor.SPEEDTEST_URL

    monkeypatch.setattr(network_monitor, "_ask_permission", lambda action, item: False)
    cancelled = network_monitor.speed_test()
    assert cancelled["ok"] is False and cancelled["cancelled"] is True


def test_speed_test_failure_is_honest(monkeypatch) -> None:
    monkeypatch.setattr(network_monitor, "_ask_permission", lambda action, item: True)

    def offline(url, timeout):
        raise RuntimeError("network unreachable")

    monkeypatch.setattr(network_monitor, "_fetch_speedtest_bytes", offline)
    result = network_monitor.speed_test(timeout=3)
    assert result["ok"] is False
    assert "network unreachable" in result["error"]

    monkeypatch.setattr(network_monitor, "httpx", None)
    assert "httpx" in network_monitor.speed_test(timeout=3)["error"]


def test_fetch_speedtest_bytes_uses_httpx(monkeypatch) -> None:
    seen = {}

    class FakeResponse:
        content = b"abcd"

        def raise_for_status(self):
            seen["raised"] = True

    def fake_get(url, **kwargs):
        seen["url"] = url
        seen["kwargs"] = kwargs
        return FakeResponse()

    monkeypatch.setattr(
        network_monitor, "httpx", SimpleNamespace(get=fake_get)
    )
    data = network_monitor._fetch_speedtest_bytes("https://example.test/speed", 4.0)
    assert data == b"abcd"
    assert seen["raised"] is True
    assert seen["url"] == "https://example.test/speed"
    assert seen["kwargs"]["timeout"] == 4.0


def test_cli_network_text_json_and_speedtest(monkeypatch) -> None:
    fake_report = {
        "totals_label": "since boot",
        "sent": "1.0 MB",
        "received": "2.0 MB",
        "total": "3.0 MB",
        "down_kbps": 12.5,
        "up_kbps": 3.5,
        "interfaces": [{"name": "Wi-Fi", "speed_mbps": 866}],
    }
    monkeypatch.setattr(
        cli.network_monitor_tool, "network_report", lambda sample: fake_report
    )
    monkeypatch.setattr(
        cli.network_monitor_tool,
        "speed_test",
        lambda: {"ok": True, "mbps": 42.5, "megabytes": 5.0, "seconds": 0.94},
    )
    runner = CliRunner()
    result = runner.invoke(cli.main, ["monitor", "network", "--sample", "0"])
    assert result.exit_code == 0, result.output
    assert "Download now: 12.5 KB/s" in result.output
    assert "Since boot: sent 1.0 MB, received 2.0 MB" in result.output
    assert "Wi-Fi (866 Mbps)" in result.output

    result = runner.invoke(
        cli.main, ["monitor", "network", "--sample", "0", "--speedtest"]
    )
    assert result.exit_code == 0, result.output
    assert "Speed test: 42.5 Mbps download (5.0 MB in 0.94 s)" in result.output

    result = runner.invoke(cli.main, ["monitor", "network", "--sample", "0", "--json"])
    assert result.exit_code == 0, result.output
    assert json.loads(result.output)["down_kbps"] == 12.5


def test_cli_network_errors_and_cancel(monkeypatch) -> None:
    monkeypatch.setattr(
        cli.network_monitor_tool, "network_report", lambda sample: {"error": "psutil missing"}
    )
    monkeypatch.setattr(
        cli.network_monitor_tool,
        "speed_test",
        lambda: {"ok": False, "cancelled": True, "error": "Cancelled"},
    )
    result = CliRunner().invoke(
        cli.main, ["monitor", "network", "--sample", "0", "--speedtest"]
    )
    assert result.exit_code == 0, result.output
    assert "Network monitor error: psutil missing" in result.output
    assert "Speed test: Cancelled." in result.output
