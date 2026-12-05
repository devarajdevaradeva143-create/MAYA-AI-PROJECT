"""Tests for Maya AI system monitor tools."""

import sys
import os
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from custom.tools import monitor
from custom.tools.monitor import (
    get_full_report,
    get_cpu_usage,
    get_ram_usage,
    get_gpu_info,
    get_npu_info,
    get_temperature,
    get_battery,
    get_ssd_health,
    get_network_info,
)


def _healthy_readers(monkeypatch):
    """Replace every hardware reader with a safe fake value."""
    monkeypatch.setattr(monitor, "get_cpu_usage", lambda: {"usage_percent": 5.0, "count": 8})
    monkeypatch.setattr(monitor, "get_ram_usage", lambda: {"percent": 20.0, "free_gb": 10.0})
    monkeypatch.setattr(monitor, "get_temperature", lambda: {"note": "n/a"})
    monkeypatch.setattr(monitor, "get_battery", lambda: {"percentage": 80, "charging": True})
    monkeypatch.setattr(monitor, "get_disk_usage", lambda: [])
    monkeypatch.setattr(monitor, "get_ssd_health", lambda: {"health": "good"})
    monkeypatch.setattr(monitor, "get_network_info", lambda: {"active_interfaces": ["Wi-Fi"]})


def test_get_full_report():
    """Full report should be a non-empty string."""
    report = get_full_report()
    assert isinstance(report, str), f"Expected string, got {type(report)}"
    assert len(report) > 0, "Expected non-empty report"


def test_get_cpu_usage():
    """CPU usage should return a dict."""
    cpu = get_cpu_usage()
    assert isinstance(cpu, dict), f"Expected dict, got {type(cpu)}"


def test_get_ram_usage():
    """RAM usage should return a dict."""
    ram = get_ram_usage()
    assert isinstance(ram, dict), f"Expected dict, got {type(ram)}"


def test_get_gpu_info():
    """GPU info should return a dict."""
    gpu = get_gpu_info()
    assert isinstance(gpu, dict), f"Expected dict, got {type(gpu)}"


def test_get_npu_info():
    """NPU info should return a dict."""
    npu = get_npu_info()
    assert isinstance(npu, dict), f"Expected dict, got {type(npu)}"


def test_get_temperature():
    """Temperature should return a dict."""
    temp = get_temperature()
    assert isinstance(temp, dict), f"Expected dict, got {type(temp)}"


def test_get_battery():
    """Battery should return a dict."""
    batt = get_battery()
    assert isinstance(batt, dict), f"Expected dict, got {type(batt)}"


def test_get_ssd_health():
    """SSD health should return a dict."""
    ssd = get_ssd_health()
    assert isinstance(ssd, dict), f"Expected dict, got {type(ssd)}"


def test_get_network_info():
    """Network info should expose traffic totals and interface names."""
    net = get_network_info()
    assert isinstance(net, dict)
    assert "error" not in net, net.get("error")
    assert net["sent_mb"] >= 0
    assert net["received_mb"] >= 0
    assert isinstance(net["active_interfaces"], list)
    # Second call computes a rate from the first sample.
    net2 = get_network_info()
    assert net2["up_kbps"] is not None
    assert net2["down_kbps"] is not None


def test_report_includes_new_sections():
    """Full report should carry GPU usage, network and SSD lines."""
    report = get_full_report()
    assert "Network:" in report
    assert "SSD Health:" in report
    assert "Disk Space:" in report


def test_get_hardware_details():
    """Hardware details should be a dict with an OS entry."""
    details = monitor.get_hardware_details()
    assert isinstance(details, dict)
    assert "os" in details
    assert isinstance(details["disks"], list)


def test_get_storage_details():
    """Storage details should expose drives and disk health."""
    storage = monitor.get_storage_details()
    assert isinstance(storage, dict)
    assert isinstance(storage["drives"], list)
    assert isinstance(storage["physical_disks"], list)
    assert "health" in storage


def test_check_thresholds_quiet_when_healthy(monkeypatch):
    """No alerts when every metric is under its threshold."""
    _healthy_readers(monkeypatch)
    assert monitor.check_thresholds({}) == []


def test_check_thresholds_flags_high_cpu(monkeypatch):
    """CPU above the threshold raises exactly one CPU alert."""
    _healthy_readers(monkeypatch)
    monkeypatch.setattr(monitor, "get_cpu_usage", lambda: {"usage_percent": 99.0, "count": 8})
    alerts = monitor.check_thresholds({"cpu_percent": 80})
    assert [a.metric for a in alerts] == ["CPU"]


def test_check_thresholds_flags_full_disk(monkeypatch):
    """A nearly full drive raises a Disk alert with the mount name."""
    _healthy_readers(monkeypatch)
    monkeypatch.setattr(
        monitor,
        "get_disk_usage",
        lambda: [{"mount": "C:\\", "percent": 95.0, "free_gb": 1.0, "total_gb": 100.0, "used_gb": 99.0}],
    )
    alerts = monitor.check_thresholds({"disk_percent": 90})
    assert any(a.metric == "Disk" and "C:\\" in str(a.value) for a in alerts)


def test_check_thresholds_flags_ssd_warning(monkeypatch):
    """Unhealthy SSD raises an SSD alert."""
    _healthy_readers(monkeypatch)
    monkeypatch.setattr(monitor, "get_ssd_health", lambda: {"health": "warning"})
    alerts = monitor.check_thresholds({})
    assert [a.metric for a in alerts] == ["SSD"]


def test_check_thresholds_flags_network_down(monkeypatch):
    """No active interface raises a Network alert."""
    _healthy_readers(monkeypatch)
    monkeypatch.setattr(monitor, "get_network_info", lambda: {"active_interfaces": []})
    alerts = monitor.check_thresholds({})
    assert [a.metric for a in alerts] == ["Network"]


def test_monitor_loop_cooldown(monkeypatch):
    """A constantly firing alert is delivered once per cooldown window."""
    fired = []
    monkeypatch.setattr(
        monitor,
        "check_thresholds",
        lambda thresholds: [monitor.MonitorAlert("CPU", "99%", "80%", "high")],
    )
    loop = monitor.MonitorLoop(
        interval=0.01,
        on_alert=fired.append,
        thresholds={"cpu_percent": 80},
        cooldown=60,
    )
    loop.start()
    time.sleep(0.1)
    loop.stop()
    assert len(fired) == 1


if __name__ == "__main__":
    test_get_full_report()
    print("✓ test_get_full_report passed")
    test_get_cpu_usage()
    print("✓ test_get_cpu_usage passed")
    test_get_ram_usage()
    print("✓ test_get_ram_usage passed")
    test_get_gpu_info()
    print("✓ test_get_gpu_info passed")
    test_get_npu_info()
    print("✓ test_get_npu_info passed")
    test_get_temperature()
    print("✓ test_get_temperature passed")
    test_get_battery()
    print("✓ test_get_battery passed")
    test_get_ssd_health()
    print("✓ test_get_ssd_health passed")
    test_get_network_info()
    print("✓ test_get_network_info passed")
    test_report_includes_new_sections()
    print("✓ test_report_includes_new_sections passed")
    print("\nAll monitor tests passed!")