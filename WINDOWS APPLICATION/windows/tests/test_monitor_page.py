"""Monitor page (System Monitor dashboard): cards, chart history, timer."""

from __future__ import annotations

import time

import pytest

from app.ui.pages.monitor_page import MonitorPage, _system_status


class _FakeAdapter:
    def snapshot(self):
        return {
            "cpu": {"percent": 42.0, "cores": 8, "freq_mhz": 3000},
            "ram": {"total_gb": 16.0, "used_gb": 8.0, "percent": 50.0},
            "gpu": {"name": "Test GPU", "percent": 7.0},
            "npu": {"name": "Test NPU", "tops": 10.0, "percent": None},
            "battery": {"percent": 80.0, "plugged": True, "seconds_left": 3600},
            "temps": {"cpu_c": 55.0},
            "disks": [{"mount": "C:", "used_gb": 100.0, "total_gb": 500.0, "percent": 20.0}],
            "uptime_s": 1234,
            "network": {
                "adapter": "Wi-Fi",
                "down_mbps": 1.5,
                "up_mbps": 0.5,
                "link_mbps": 100.0,
            },
        }


@pytest.fixture
def page(qtbot, monkeypatch):
    monkeypatch.setattr("app.ui.pages.monitor_page.MonitorAdapter", _FakeAdapter)
    p = MonitorPage()
    qtbot.addWidget(p)
    p.resize(1280, 800)
    p.show()
    return p


def test_cards_populated(page: MonitorPage) -> None:
    cpu = page._cards["CPU"]
    assert cpu._value.text() == "42.0%"
    assert "8 cores" in cpu._detail.full_text()
    assert "3.0 GHz" in cpu._detail.full_text()
    assert "55°C" in cpu._detail.full_text()

    ram = page._cards["RAM"]
    assert ram._value.text() == "50.0%"
    assert "8.0 / 16.0 GB" in ram._detail.full_text()

    storage = page._cards["STORAGE"]
    assert storage._value.text() == "20.0%"
    assert "C:" in storage._title.full_text()
    assert "100.0 / 500.0 GB" in storage._detail.full_text()

    gpu = page._cards["GPU"]
    assert gpu._value.text() == "7.0%"
    assert "Test GPU" in gpu._title.full_text()

    npu = page._cards["NPU"]
    assert npu._value.text() == "—"
    assert "Test NPU" in npu._title.full_text()
    assert "10 TOPS" in npu._detail.full_text()
    assert "usage N/A" in npu._detail.full_text()

    network = page._cards["NETWORK"]
    assert network._value.text() == "2.0 Mbps"
    assert "Wi-Fi" in network._title.full_text()
    assert "↓ 1.5" in network._detail.full_text()
    assert "↑ 0.5" in network._detail.full_text()


def test_band_and_footer_come_from_snapshot(page: MonitorPage) -> None:
    band = page._band_label.full_text()
    assert "16.0 GB RAM" in band
    assert "Test NPU" in band
    assert "10 TOPS" in band

    footer = page._footer_label.full_text()
    assert "System Status: Stable" in footer
    assert "Battery (80%) / AC Connected" in footer
    assert "Uptime: 00h 20m 34s" in footer
    assert "Poll Rate: 2.0s" in footer


def test_chart_history_and_legends(page: MonitorPage) -> None:
    page.refresh()

    assert page._chart.series_values("CPU") == [42.0, 42.0]
    assert list(page._history["CPU"]) == [42.0, 42.0]
    assert page._chart.series_values("GPU") == [7.0, 7.0]
    assert page._chart.series_values("NPU") == []
    assert page._chart.series_values("STORAGE") == [20.0, 20.0]
    # NET is plotted as % of the 100 Mbps adapter link: 2.0 Mbps -> 2.0%.
    assert page._chart.series_values("NET") == [pytest.approx(2.0), pytest.approx(2.0)]
    assert "CPU:" in page._chart.legend_text("CPU")
    assert "RAM:" in page._chart.legend_text("RAM")
    assert "SSD:" in page._chart.legend_text("STORAGE")
    assert "GPU:" in page._chart.legend_text("GPU")
    assert "NPU: Test NPU" in page._chart.legend_text("NPU")
    assert "Wi-Fi" in page._chart.legend_text("NET")


def test_npu_card_and_chart_use_real_percent_when_available(page: MonitorPage) -> None:
    snap = _FakeAdapter().snapshot()
    snap["npu"] = {"name": "Test NPU", "tops": 10.0, "percent": 12.5}
    page._apply_snapshot(snap)

    npu = page._cards["NPU"]
    assert npu._value.text() == "12.5%"
    assert "10 TOPS" in npu._detail.full_text()
    assert "usage N/A" not in npu._detail.full_text()
    assert page._chart.series_values("NPU") == [pytest.approx(12.5)]
    assert page._chart.legend_text("NPU") == "NPU: Test NPU (12.5%)"


def test_network_without_rate_shows_em_dash(page: MonitorPage) -> None:
    snap = _FakeAdapter().snapshot()
    snap.pop("network")
    page._apply_snapshot(snap)

    assert page._cards["NETWORK"]._value.text() == "—"
    assert page._chart.series_values("NET")[-1] == pytest.approx(2.0)


def test_chart_paints_offscreen(page: MonitorPage) -> None:
    page.refresh()
    pixmap = page._chart.grab()
    assert not pixmap.isNull()
    assert pixmap.width() > 0


def test_phone_panel_appears_only_with_devices(page: MonitorPage) -> None:
    assert page._phone_panel.isHidden()

    snap = _FakeAdapter().snapshot()
    snap["phone_devices"] = [
        {
            "device_id": "d1",
            "name": "Test Phone",
            "battery_percent": 55,
            "storage_used_percent": 40,
            "ram_used_percent": 30,
            "cpu_percent": 37,
            "uptime_hours": 2,
            "updated": int(time.time()),
        }
    ]
    page._apply_snapshot(snap)
    assert not page._phone_panel.isHidden()
    cards = page._phone_cards["d1"]["cards"]
    assert cards["CPU"]._value.text() == "37%"

    snap.pop("phone_devices")
    page._apply_snapshot(snap)
    assert page._phone_panel.isHidden()


def test_phone_graph_plots_history_and_legends(page: MonitorPage) -> None:
    snap = _FakeAdapter().snapshot()
    snap["phone_devices"] = [
        {
            "device_id": "d1",
            "name": "Test Phone",
            "battery_percent": 55,
            "storage_used_percent": 40,
            "ram_used_percent": 30,
            "cpu_percent": 37,
            "uptime_hours": 2,
            "updated": int(time.time()),
            "history": [
                {
                    "battery_percent": 50,
                    "storage_used_percent": 40,
                    "ram_used_percent": 25,
                    "cpu_percent": 30,
                },
                {
                    "battery_percent": 55,
                    "storage_used_percent": 40,
                    "ram_used_percent": 30,
                    "cpu_percent": 37,
                },
            ],
        }
    ]
    page._apply_snapshot(snap)

    chart = page._phone_cards["d1"]["chart"]
    assert chart.series_values("BATTERY") == [50.0, 55.0]
    assert chart.series_values("CPU") == [30.0, 37.0]
    assert chart.series_values("RAM") == [25.0, 30.0]
    assert chart.series_values("STORAGE") == [40.0, 40.0]
    assert chart.legend_text("BATTERY") == "Battery: 55%"
    assert chart.legend_text("CPU") == "CPU: 37%"
    assert chart.legend_text("RAM") == "RAM: 30%"
    assert chart.legend_text("STORAGE") == "Storage: 40%"
    assert chart.placeholder_text() == "Waiting for phone telemetry…"
    assert not chart.grab().isNull()


def test_phone_graph_replaces_history_without_duplicates(page: MonitorPage) -> None:
    device = {
        "device_id": "d1",
        "name": "Test Phone",
        "battery_percent": 70,
        "storage_used_percent": 20,
        "ram_used_percent": 61,
        "cpu_percent": 33,
        "uptime_hours": 26,
        "updated": int(time.time()),
        "history": [
            {
                "battery_percent": 70,
                "storage_used_percent": 20,
                "ram_used_percent": 61,
                "cpu_percent": 33,
            },
        ],
    }
    snap = _FakeAdapter().snapshot()
    snap["phone_devices"] = [device]
    page._apply_snapshot(snap)
    page._apply_snapshot(snap)

    chart = page._phone_cards["d1"]["chart"]
    assert chart.series_values("BATTERY") == [70.0]
    assert chart.series_values("RAM") == [61.0]
    assert chart.series_values("STORAGE") == [20.0]
    assert chart.series_values("CPU") == [33.0]

    # Stale/no history: graph empties, but the last known card values stay.
    stale = dict(device, history=[])
    snap["phone_devices"] = [stale]
    page._apply_snapshot(snap)
    assert chart.series_values("BATTERY") == []
    assert chart.series_values("RAM") == []
    assert chart.series_values("STORAGE") == []
    assert chart.series_values("CPU") == []
    assert page._phone_cards["d1"]["cards"]["Battery"]._value.text() == "70%"
    assert page._phone_cards["d1"]["cards"]["RAM"]._value.text() == "61%"
    assert page._phone_cards["d1"]["cards"]["CPU"]._value.text() == "33%"
    assert not chart.grab().isNull()


def test_phone_chart_uses_a_tall_panel(page: MonitorPage) -> None:
    snap = _FakeAdapter().snapshot()
    snap["phone_devices"] = [
        {
            "device_id": "d1",
            "name": "Test Phone",
            "battery_percent": 55,
            "storage_used_percent": 40,
            "ram_used_percent": 30,
            "uptime_hours": 2,
            "updated": int(time.time()),
            "history": [
                {"battery_percent": 50, "storage_used_percent": 40, "ram_used_percent": 25},
                {"battery_percent": 55, "storage_used_percent": 40, "ram_used_percent": 30},
            ],
        }
    ]
    page._apply_snapshot(snap)
    chart = page._phone_cards["d1"]["chart"]
    assert chart.minimumHeight() >= 220
    assert chart.height() >= 220


def test_phone_history_extraction_ignores_bad_samples() -> None:
    from app.ui.pages.monitor_page import _history_values

    values = _history_values(
        [
            {"battery_percent": 70},
            {"battery_percent": None},
            {"battery_percent": True},
            {"battery_percent": "bad"},
            {"battery_percent": 69.5},
            "not-a-dict",
        ],
        "battery_percent",
    )
    assert values == [70.0, 69.5]
    assert _history_values(None, "battery_percent") == []
    assert _history_values([], "battery_percent") == []


def test_system_status_thresholds() -> None:
    assert _system_status(10, 20, 50) == "Stable"
    assert _system_status(10, 20, 90) == "Hot"
    assert _system_status(95, 20, 50) == "High load"
    assert _system_status(10, 95, 50) == "High memory"


def test_short_names_for_cards_and_legend() -> None:
    from app.ui.pages.monitor_page import _short_cpu_name, _short_gpu_name

    assert _short_cpu_name("AMD Ryzen AI 5 340 w/ Radeon 840M") == "Ryzen AI 5 340"
    assert _short_gpu_name("AMD Radeon(TM) 840M Graphics") == "AMD Radeon 840M"


def test_timer_stops_on_hide(page: MonitorPage) -> None:
    assert page._timer.isActive()
    page.hide()
    assert not page._timer.isActive()


def test_timer_starts_on_show(page: MonitorPage) -> None:
    page.hide()
    assert not page._timer.isActive()
    page.show()
    assert page._timer.isActive()


def test_adapter_reports_gpu_usage_and_network_rate(monkeypatch) -> None:
    """MonitorAdapter: real GPU % is passed through and network is diffed."""
    import time as real_time
    from types import SimpleNamespace

    from app.services import monitor_service as ms

    class _Counter:
        def __init__(self, recv: int, sent: int) -> None:
            self.bytes_recv = recv
            self.bytes_sent = sent

    class _Stat:
        def __init__(self, isup: bool = True, speed: int = 100) -> None:
            self.isup = isup
            self.speed = speed

    readings = iter(
        [
            {"Wi-Fi": _Counter(0, 0), "Loopback Pseudo-Interface 1": _Counter(0, 0)},
            {
                "Wi-Fi": _Counter(1_000_000, 250_000),
                "Loopback Pseudo-Interface 1": _Counter(5, 5),
            },
        ]
    )
    ticks = iter([100.0, 102.0])
    monkeypatch.setattr(
        ms,
        "time",
        SimpleNamespace(time=real_time.time, monotonic=lambda: next(ticks)),
    )
    monkeypatch.setattr(ms.psutil, "net_io_counters", lambda pernic=True: next(readings))
    monkeypatch.setattr(
        ms.psutil,
        "net_if_stats",
        lambda: {
            "Wi-Fi": _Stat(True, 100),
            "Loopback Pseudo-Interface 1": _Stat(True, 1073),
        },
    )
    monkeypatch.setattr(ms.psutil, "cpu_count", lambda: 8)
    monkeypatch.setattr(ms.psutil, "cpu_freq", lambda: SimpleNamespace(current=2000.0))
    monkeypatch.setattr(ms.psutil, "disk_partitions", lambda all=False: [])
    monkeypatch.setattr(ms.psutil, "boot_time", lambda: real_time.time() - 500)
    monkeypatch.setattr(
        ms.monitor, "get_cpu_usage", lambda: {"usage_percent": 12.0, "count": 8}
    )
    monkeypatch.setattr(
        ms.monitor,
        "get_ram_usage",
        lambda: {"total_gb": 16.0, "used_gb": 8.0, "percent": 50.0},
    )
    monkeypatch.setattr(
        ms.monitor,
        "get_gpu_info",
        lambda: {"name": "AMD Radeon 840M", "usage_percent": 33.3},
    )
    monkeypatch.setattr(
        ms.monitor,
        "get_npu_info",
        lambda: {"model": "Ryzen AI 5 340", "tops": 50},
    )
    monkeypatch.setattr(
        ms.monitor, "get_battery", lambda: {"percentage": 80, "charging": True}
    )
    monkeypatch.setattr(ms.monitor, "get_temperature", lambda: {"current": None})
    monkeypatch.setattr(ms, "_windows_cpu_temp", lambda: None)
    monkeypatch.setattr(ms, "get_phone_stats", lambda: [])

    adapter = ms.MonitorAdapter()
    first = adapter.snapshot()
    assert first["gpu"]["percent"] == 33.3
    assert first["npu"]["percent"] is None
    assert first["network"]["down_mbps"] is None
    assert first["network"]["adapter"] == "Wi-Fi"
    assert first["network"]["link_mbps"] == 100

    second = adapter.snapshot()
    network = second["network"]
    assert network["adapter"] == "Wi-Fi"
    assert network["down_mbps"] == 4.0
    assert network["up_mbps"] == 1.0
    assert network["link_mbps"] == 100
