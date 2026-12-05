"""Maya AI system monitoring tools.

Reports CPU/GPU/NPU usage, RAM, temperature, battery, and SSD health.
All data is read locally — nothing leaves the laptop.

Per AGENTS.md: biometrics local only, personal details safe.
"""

import json
import os
import platform
import shutil
import subprocess
import sys
import threading
import time
from typing import Dict, Any, Optional, Callable, List

try:
    import psutil
    HAS_PSUTIL = True
except ImportError:
    HAS_PSUTIL = False


# ── CPU ────────────────────────────────────────────────────────────────────

def get_cpu_usage() -> Dict[str, Any]:
    """Return CPU usage percentage."""
    if not HAS_PSUTIL:
        return {"error": "psutil not available"}
    try:
        percent = psutil.cpu_percent(interval=1)
        return {"usage_percent": percent, "count": psutil.cpu_count() or 1}
    except Exception:
        return {"error": "could not read CPU"}


# ── RAM ────────────────────────────────────────────────────────────────────

def get_ram_usage() -> Dict[str, Any]:
    """Return RAM usage: total, used, free, percent."""
    if not HAS_PSUTIL:
        return {"error": "psutil not available"}
    try:
        mem = psutil.virtual_memory()
        return {
            "total_gb": round(mem.total / (1024 ** 3), 1),
            "used_gb": round(mem.used / (1024 ** 3), 1),
            "free_gb": round(mem.available / (1024 ** 3), 1),
            "percent": mem.percent,
        }
    except Exception:
        return {"error": "could not read RAM"}


# ── GPU (AMD) ─────────────────────────────────────────────────────────────

_VIDEO_NAME_CACHE: Optional[tuple[float, str]] = None
_VIDEO_NAME_TTL_S = 60.0


def _powershell(script: str, timeout: float = 6.0) -> str:
    """Run a PowerShell snippet and return stdout (empty string on failure).

    ``CREATE_NO_WINDOW`` keeps the console clean when Maya runs from the
    tray or a GUI process.
    """
    if sys.platform != "win32" or not shutil.which("powershell"):
        return ""
    try:
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        result = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True,
            text=True,
            timeout=timeout,
            creationflags=flags,
        )
        return result.stdout.strip() if result.returncode == 0 else ""
    except Exception:
        return ""


def _windows_video_controller_names() -> str:
    """Return video controller names, cached: WMI queries are expensive.

    Windows 11 removed ``wmic``; use the PowerShell CIM cmdlet when absent.
    """
    global _VIDEO_NAME_CACHE

    now = time.time()
    if _VIDEO_NAME_CACHE is not None and now - _VIDEO_NAME_CACHE[0] < _VIDEO_NAME_TTL_S:
        return _VIDEO_NAME_CACHE[1]

    text = ""
    try:
        if shutil.which("wmic"):
            text = os.popen("wmic path win32_VideoController get name,driver_version").read()
        else:
            text = os.popen(
                'powershell -NoProfile -Command "'
                "Get-CimInstance Win32_VideoController | "
                "ForEach-Object { $_.Name }"
                '"'
            ).read()
    except Exception:
        text = ""

    _VIDEO_NAME_CACHE = (now, text)
    return text


_GPU_USAGE_CACHE: Optional[tuple[float, Optional[float]]] = None
_GPU_USAGE_TTL_S = 5.0


def _windows_gpu_usage() -> Optional[float]:
    """Return summed 3D GPU engine utilisation on Windows, or None.

    Windows exposes per-engine counters, so the same GPU appears several
    times (one row per process/engine). Summing the 3D rows gives the
    overall 3D load Maya cares about. Cached because each read spawns
    PowerShell.
    """
    global _GPU_USAGE_CACHE

    now = time.time()
    if _GPU_USAGE_CACHE is not None and now - _GPU_USAGE_CACHE[0] < _GPU_USAGE_TTL_S:
        return _GPU_USAGE_CACHE[1]

    raw = _powershell(
        "(Get-Counter '\\GPU Engine(*engtype_3D)\\Utilization Percentage' "
        "-ErrorAction SilentlyContinue | "
        "Select-Object -ExpandProperty CounterSamples | "
        "Measure-Object -Property CookedValue -Sum).Sum"
    )
    usage: Optional[float] = None
    try:
        usage = round(float(raw), 1) if raw else None
    except ValueError:
        usage = None

    _GPU_USAGE_CACHE = (now, usage)
    return usage


def get_gpu_info(include_usage: bool = True) -> Dict[str, Any]:
    """Return AMD GPU info (Radeon 840M etc.). Try amdsmi first, then psutil."""
    if not HAS_PSUTIL:
        return {"error": "psutil not available"}

    # Try amdsmi first (AMD GPU metrics)
    try:
        import amdsmi

        gpu_count = amdsmi.get_gpu_count()
        if gpu_count > 0:
            for i in range(gpu_count):
                try:
                    gpu = amdsmi.gpu_handle_to_device_handle(i)
                    info = amdsmi.get_gpu_info(gpu)
                    return {
                        "vendor": "amd",
                        "name": info.get("gpu_name", "AMD GPU"),
                        "vram_gb": round(info.get("vram", 0) / (1024 ** 3), 1)
                        if info.get("vram")
                        else 0.0,
                        "driver": info.get("gpu_drive_version", "unknown"),
                    }
                except Exception:
                    continue
    except ImportError:
        pass

    # Fallback: try psutil (may not have GPU info)
    try:
        # psutil doesn't directly give GPU, but we can check
        if sys.platform == "win32":
            # On Windows, check if Radeon software is present
            result = _windows_video_controller_names()
            if "Radeon" in result or "AMD" in result:
                name = next(
                    (line.strip() for line in result.splitlines() if line.strip()),
                    "AMD Radeon GPU",
                )
                info: Dict[str, Any] = {
                    "vendor": "amd",
                    "name": name[:80],
                    "note": "Radeon GPU detected via WMI",
                    "detail": result.strip()[:200],
                }
                if include_usage:
                    usage = _windows_gpu_usage()
                    if usage is not None:
                        info["usage_percent"] = usage
                return info
    except Exception:
        pass

    # Final fallback for your laptop's Radeon 840M
    info = {
        "vendor": "amd",
        "name": "Radeon 840M (integrated)",
        "vram_gb": 0.0,
        "note": "VRAM shared with system RAM; full info via amdsmi or AMD Adrenalin",
    }
    if include_usage:
        usage = _windows_gpu_usage()
        if usage is not None:
            info["usage_percent"] = usage
    return info


# ── NPU (Ryzen AI) ───────────────────────────────────────────────────────

_NPU_USAGE_CACHE: Optional[tuple[float, Optional[float]]] = None
_NPU_USAGE_TTL_S = 5.0


def _windows_npu_usage() -> Optional[float]:
    """Return NPU utilisation on Windows if the driver exposes it, else None.

    Cached like the GPU counter because each read spawns PowerShell.
    """
    global _NPU_USAGE_CACHE

    now = time.time()
    if _NPU_USAGE_CACHE is not None and now - _NPU_USAGE_CACHE[0] < _NPU_USAGE_TTL_S:
        return _NPU_USAGE_CACHE[1]

    raw = _powershell(
        "(Get-Counter '\\NPU Engine(*)\\Utilization Percentage' "
        "-ErrorAction SilentlyContinue | "
        "Select-Object -ExpandProperty CounterSamples | "
        "Measure-Object -Property CookedValue -Sum).Sum"
    )
    usage: Optional[float] = None
    try:
        usage = round(float(raw), 1) if raw else None
    except ValueError:
        usage = None

    _NPU_USAGE_CACHE = (now, usage)
    return usage


def get_npu_info() -> Dict[str, Any]:
    """Return NPU info for Ryzen AI hardware.

    Your laptop: Ryzen AI 5 340 → 50 TOPS.
    """
    # Check for Ryzen AI / NPU via cpupower or sysfs or just report known specs
    npu_details = {
        "vendor": "amd",
        "model": "Ryzen AI 5 340",
        "tops": 50,
        "mode": "NPU acceleration available",
    }

    # Try to detect if NPU is accessible
    if HAS_PSUTIL:
        try:
            # Check for amdsmi NPU support
            import amdsmi
            gpu_count = amdsmi.get_gpu_count()
            npu_details["accessible"] = gpu_count > 0
        except Exception:
            npu_details["accessible"] = False
    else:
        npu_details["accessible"] = False

    # Also check environment variable or common paths
    npu_paths = [
        "/sys/bus/i2c/devices",
        "/sys/class/asic",
    ]
    for p in npu_paths:
        if os.path.exists(p):
            npu_details["sysfs_exists"] = True
            break

    if sys.platform == "win32":
        usage = _windows_npu_usage()
        if usage is not None:
            npu_details["usage_percent"] = usage
        else:
            npu_details["note"] = "usage counter not exposed by the driver"

    return npu_details


# ── Temperature ────────────────────────────────────────────────────────────

_TEMP_CACHE: Optional[tuple[float, Dict[str, Any]]] = None
_TEMP_TTL_S = 10.0


def _windows_temperature() -> Optional[Dict[str, Any]]:
    """Read Windows thermal zones (Kelvin) through the perf counter class.

    ``MSAcpi_ThermalZoneTemperature`` is absent on many laptops, but
    ``Win32_PerfFormattedData_Counters_ThermalZoneInformation`` is present
    on Windows 10/11. Multiple zones exist (CPU, battery, ambient), so the
    hottest valid zone is reported as the system temperature.
    """
    raw = _powershell(
        "Get-CimInstance -ClassName "
        "Win32_PerfFormattedData_Counters_ThermalZoneInformation "
        "-ErrorAction SilentlyContinue | "
        "Select-Object Name,Temperature | ConvertTo-Json -Compress"
    )
    if not raw:
        return None

    try:
        rows = json.loads(raw)
    except (ValueError, TypeError):
        return None
    if isinstance(rows, dict):
        rows = [rows]
    if not isinstance(rows, list):
        return None

    best: Optional[tuple[float, str]] = None
    for row in rows:
        if not isinstance(row, dict):
            continue
        kelvin = row.get("Temperature")
        try:
            kelvin_f = float(kelvin)
        except (TypeError, ValueError):
            continue
        # Sanity range: 250K (-23C) .. 400K (127C)
        if not 250 < kelvin_f < 400:
            continue
        celsius = kelvin_f - 273.15
        if best is None or celsius > best[0]:
            best = (celsius, str(row.get("Name") or "thermal zone"))

    if best is None:
        return None
    return {
        "sensor": "thermal_zone",
        "label": best[1],
        "current": round(best[0], 1),
        "high": None,
        "critical": None,
    }


def get_temperature() -> Dict[str, Any]:
    """Return CPU/GPU temperature if available."""
    global _TEMP_CACHE

    # Linux/psutil path first (cheap).
    if HAS_PSUTIL and hasattr(psutil, "sensors_temperatures"):
        try:
            temps = psutil.sensors_temperatures()
            if temps:
                for name, entries in temps.items():
                    if entries:
                        entry = entries[0]
                        return {
                            "sensor": name,
                            "label": entry.label or name,
                            "current": entry.current,
                            "high": entry.high,
                            "critical": entry.critical,
                        }
        except Exception:
            pass

    if sys.platform == "win32":
        now = time.time()
        if _TEMP_CACHE is not None and now - _TEMP_CACHE[0] < _TEMP_TTL_S:
            return dict(_TEMP_CACHE[1])
        result = _windows_temperature()
        if result is not None:
            _TEMP_CACHE = (now, result)
            return dict(result)

    return {"note": "no temperature sensors found", "value": "N/A", "platform": sys.platform}


# ── Battery ────────────────────────────────────────────────────────────────

def get_battery() -> Dict[str, Any]:
    """Return battery percentage and charging status."""
    if not HAS_PSUTIL:
        return {"note": "install psutil", "percentage": "N/A", "charging": "N/A"}

    try:
        battery = psutil.sensors_battery()
        if battery:
            return {
                "percentage": battery.percent,
                "charging": battery.power_plugged,
                "secs_left": battery.secsleft if battery.secsleft != -1 else None,
            }
        return {"percentage": "N/A (desktop)", "charging": "N/A", "note": "no battery found"}
    except Exception as e:
        return {"note": f"could not read battery: {e}", "percentage": "N/A", "charging": "N/A"}


# ── SSD Health ─────────────────────────────────────────────────────────────

def _windows_disks() -> List[Dict[str, Any]]:
    """Read physical disk health through the Storage cmdlets (no admin)."""
    raw = _powershell(
        "Get-PhysicalDisk -ErrorAction SilentlyContinue | "
        "Select-Object FriendlyName,MediaType,HealthStatus,OperationalStatus,Size | "
        "ConvertTo-Json -Compress"
    )
    if not raw:
        return []
    try:
        rows = json.loads(raw)
    except (ValueError, TypeError):
        return []
    if isinstance(rows, dict):
        rows = [rows]
    if not isinstance(rows, list):
        return []

    disks: List[Dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        try:
            size_gb = round(float(row.get("Size") or 0) / (1024 ** 3), 1)
        except (TypeError, ValueError):
            size_gb = 0.0
        disks.append(
            {
                "name": str(row.get("FriendlyName") or "disk"),
                "type": str(row.get("MediaType") or "unknown"),
                "health": str(row.get("HealthStatus") or "unknown"),
                "status": str(row.get("OperationalStatus") or "unknown"),
                "size_gb": size_gb,
            }
        )
    return disks


_SSD_CACHE: Optional[tuple[float, Dict[str, Any]]] = None
_SSD_TTL_S = 600.0


def get_ssd_health() -> Dict[str, Any]:
    """Return SSD health status (cached for 10 min; WMI-backed)."""
    global _SSD_CACHE

    now = time.time()
    if _SSD_CACHE is not None and now - _SSD_CACHE[0] < _SSD_TTL_S:
        return dict(_SSD_CACHE[1])
    result = _read_ssd_health()
    _SSD_CACHE = (now, result)
    return dict(result)


def _read_ssd_health() -> Dict[str, Any]:
    """Return SSD health status.

    Windows uses the ``Get-PhysicalDisk`` cmdlets, which expose SMART-backed
    health without admin rights. Linux falls back to ``smartctl``.
    """
    if sys.platform == "win32":
        disks = _windows_disks()
        if disks:
            unhealthy = [
                d for d in disks if d["health"].lower() not in {"healthy", "ok"}
            ]
            return {
                "health": "warning" if unhealthy else "good",
                "tool": "Get-PhysicalDisk",
                "disks": disks,
                "note": "; ".join(
                    f"{d['name']} ({d['type']}) {d['health']}" for d in disks
                ),
            }

    if not HAS_PSUTIL:
        return {
            "note": "install psutil: uv pip install psutil",
            "health": "unknown",
            "detail": "Use OS disk management tools for full SSD health",
        }

    try:
        # SMART via smartctl (Linux).
        result = subprocess.run(
            ["smartctl", "-H", "/dev/sda"], capture_output=True, text=True, timeout=5
        )
        if result.returncode == 0:
            lines = [
                entry
                for entry in result.stdout.splitlines()
                if "SMART" in entry.upper()
            ]
            if lines and "PASSED" in lines[0].upper():
                return {
                    "health": "good",
                    "tool": "smartctl",
                    "detail": result.stdout[:200],
                }

        return {
            "health": "check",
            "note": "Run 'smartctl -a /dev/sda' or check Windows Disk Management",
            "detail": "SMART data not auto-available",
        }
    except Exception as e:
        return {"note": f"could not check SSD: {e}", "health": "unknown"}


# ── Network ────────────────────────────────────────────────────────────────

_NET_CACHE: Optional[tuple[float, int, int]] = None


def get_network_info() -> Dict[str, Any]:
    """Return network traffic totals, rates and active interface names.

    Rates are computed from the previous call; the first call reports ``None``
    rather than a meaningless burst.
    """
    global _NET_CACHE

    if not HAS_PSUTIL:
        return {"error": "psutil not available"}

    try:
        now = time.time()
        counters = psutil.net_io_counters()
        sent, recv = int(counters.bytes_sent), int(counters.bytes_recv)

        rates: Dict[str, Optional[float]] = {"up_kbps": None, "down_kbps": None}
        if _NET_CACHE is not None:
            prev_time, prev_sent, prev_recv = _NET_CACHE
            elapsed = now - prev_time
            if elapsed > 0:
                rates["up_kbps"] = round((sent - prev_sent) / 1024 / elapsed, 1)
                rates["down_kbps"] = round((recv - prev_recv) / 1024 / elapsed, 1)
        _NET_CACHE = (now, sent, recv)

        active: List[str] = []
        try:
            for name, stats in psutil.net_if_stats().items():
                if stats.isup and "loopback" not in name.lower():
                    active.append(name)
        except Exception:
            pass

        return {
            "sent_mb": round(sent / (1024 ** 2), 1),
            "received_mb": round(recv / (1024 ** 2), 1),
            **rates,
            "active_interfaces": active,
        }
    except Exception as e:
        return {"error": f"could not read network: {e}"}


# ── Disk space ────────────────────────────────────────────────────────────

def get_disk_usage() -> List[Dict[str, Any]]:
    """Return space usage for every mounted disk (all drives on Windows)."""
    if not HAS_PSUTIL:
        return []

    entries: List[Dict[str, Any]] = []
    seen = set()
    try:
        partitions = psutil.disk_partitions(all=False)
    except Exception:
        partitions = []

    for part in partitions:
        mount = getattr(part, "mountpoint", "") or ""
        if not mount or mount in seen:
            continue
        seen.add(mount)
        try:
            usage = psutil.disk_usage(mount)
        except Exception:
            continue  # empty CD-ROM drive / disconnected network drive
        entries.append(
            {
                "mount": mount,
                "percent": usage.percent,
                "used_gb": round(usage.used / (1024 ** 3), 1),
                "free_gb": round(usage.free / (1024 ** 3), 1),
                "total_gb": round(usage.total / (1024 ** 3), 1),
            }
        )

    if not entries:  # unusual: no partitions reported
        try:
            usage = psutil.disk_usage("/")
            entries.append(
                {
                    "mount": "/",
                    "percent": usage.percent,
                    "used_gb": round(usage.used / (1024 ** 3), 1),
                    "free_gb": round(usage.free / (1024 ** 3), 1),
                    "total_gb": round(usage.total / (1024 ** 3), 1),
                }
            )
        except Exception:
            pass
    return entries


# ── Hardware / storage details ─────────────────────────────────────────────

def get_hardware_details() -> Dict[str, Any]:
    """Return laptop hardware details (OS, CPU, RAM, GPU, NPU, disks)."""
    details: Dict[str, Any] = {"os": f"{sys.platform} {platform.release()}"}

    if HAS_PSUTIL:
        details["cpu_cores_logical"] = psutil.cpu_count() or 1
        details["cpu_cores_physical"] = psutil.cpu_count(logical=False) or 1
        details["ram_total_gb"] = round(
            psutil.virtual_memory().total / (1024 ** 3), 1
        )

    if sys.platform == "win32":
        cpu_name = _powershell(
            "(Get-CimInstance Win32_Processor | Select-Object -First 1).Name"
        )
        if cpu_name:
            details["cpu"] = cpu_name.strip()
        system = _powershell(
            "Get-CimInstance Win32_ComputerSystem | "
            "Select-Object Manufacturer,Model | ConvertTo-Json -Compress"
        )
        try:
            row = json.loads(system) if system else {}
            maker = str(row.get("Manufacturer") or "").strip()
            model = str(row.get("Model") or "").strip()
            if maker or model:
                details["laptop"] = " ".join(part for part in (maker, model) if part)
        except (ValueError, TypeError):
            pass

    gpu = get_gpu_info(include_usage=False)
    if "error" not in gpu:
        details["gpu"] = gpu.get("name", "unknown")
    details["npu"] = get_npu_info().get("model", "unknown")

    disks = get_ssd_health().get("disks", [])
    details["disks"] = [
        f"{disk['name']} ({disk['type']}, {disk['size_gb']} GB)"
        for disk in disks
    ] or ["unknown"]

    return details


def get_storage_details() -> Dict[str, Any]:
    """Return drive space plus physical disk health."""
    ssd = get_ssd_health()
    return {
        "drives": get_disk_usage(),
        "physical_disks": ssd.get("disks", []),
        "health": ssd.get("health", "unknown"),
    }


# ── Full report ────────────────────────────────────────────────────────────

def get_full_report() -> str:
    """Return a formatted full system report string."""
    lines = []
    lines.append("=" * 50)
    lines.append("MAYA AI — System Monitor Report")
    lines.append("=" * 50)
    lines.append("")

    # CPU
    cpu = get_cpu_usage()
    lines.append("CPU:")
    if "error" in cpu:
        lines.append(f"  {cpu['error']}")
    else:
        lines.append(f"  Usage: {cpu['usage_percent']}%")
        lines.append(f"  Cores: {cpu['count']}")
    lines.append("")

    # RAM
    ram = get_ram_usage()
    lines.append("RAM:")
    if "error" in ram:
        lines.append(f"  {ram['error']}")
    else:
        lines.append(f"  Used: {ram['used_gb']} GB / {ram['total_gb']} GB")
        lines.append(f"  Free: {ram['free_gb']} GB")
        lines.append(f"  Percent: {ram['percent']}%")
    lines.append("")

    # GPU
    lines.append("GPU:")
    gpu = get_gpu_info()
    if "error" in gpu:
        lines.append(f"  {gpu['error']}")
    else:
        lines.append(f"  Vendor: {gpu.get('vendor', 'unknown')}")
        lines.append(f"  Name: {gpu.get('name', 'unknown')}")
        lines.append(f"  VRAM: {gpu.get('vram_gb', 0)} GB")
        if gpu.get("usage_percent") is not None:
            lines.append(f"  Usage: {gpu['usage_percent']}%")
        if "note" in gpu:
            lines.append(f"  Note: {gpu['note']}")
    lines.append("")

    # NPU
    lines.append("NPU:")
    npu = get_npu_info()
    lines.append(f"  Model: {npu.get('model', 'unknown')}")
    lines.append(f"  TOPS: {npu.get('tops', 'unknown')}")
    lines.append(f"  Vendor: {npu.get('vendor', 'unknown')}")
    lines.append(f"  Accessible: {npu.get('accessible', 'unknown')}")
    if npu.get("usage_percent") is not None:
        lines.append(f"  Usage: {npu['usage_percent']}%")
    if "note" in npu:
        lines.append(f"  Note: {npu['note']}")
    lines.append("")

    # Temperature
    lines.append("Temperature:")
    temp = get_temperature()
    if "current" in temp:
        lines.append(f"  Current: {temp['current']}°C")
        if temp.get("label"):
            lines.append(f"  Sensor: {temp['label']}")
    else:
        lines.append(f"  {temp.get('note', 'N/A')}")
    lines.append("")

    # Battery
    lines.append("Battery:")
    batt = get_battery()
    if "note" in batt:
        lines.append(f"  {batt['note']}")
    else:
        lines.append(f"  Percentage: {batt['percentage']}%")
        lines.append(f"  Charging: {batt['charging']}")
    lines.append("")

    # Network
    lines.append("Network:")
    net = get_network_info()
    if "error" in net:
        lines.append(f"  {net['error']}")
    else:
        lines.append(f"  Sent: {net.get('sent_mb', 0)} MB")
        lines.append(f"  Received: {net.get('received_mb', 0)} MB")
        if net.get("up_kbps") is not None:
            lines.append(
                f"  Rate: up {net['up_kbps']} KB/s / down {net['down_kbps']} KB/s"
            )
        if net.get("active_interfaces"):
            lines.append(f"  Active: {', '.join(net['active_interfaces'][:4])}")
    lines.append("")

    # Disk space
    lines.append("Disk Space:")
    disks = get_disk_usage()
    if not disks:
        lines.append("  no disk info")
    for disk in disks:
        lines.append(
            f"  {disk['mount']}: {disk['used_gb']} GB / {disk['total_gb']} GB "
            f"({disk['percent']}%, {disk['free_gb']} GB free)"
        )
    lines.append("")

    # SSD
    lines.append("SSD Health:")
    ssd = get_ssd_health()
    for disk in ssd.get("disks", []):
        lines.append(
            f"  {disk['name']} ({disk['type']}, {disk['size_gb']} GB): "
            f"{disk['health']} / {disk['status']}"
        )
    if not ssd.get("disks"):
        lines.append(f"  {ssd.get('note', ssd.get('health', 'unknown'))}")
    lines.append("")

    lines.append("=" * 50)
    lines.append("End of report")
    lines.append("=" * 50)

    return "\n".join(lines)


# ── Threshold alerts ─────────────────────────────────────────────────────────

class MonitorAlert:
    """A single threshold alert raised by the monitor loop."""

    def __init__(
        self,
        metric: str,
        value: Any,
        threshold: Any,
        message: str,
    ) -> None:
        self.metric = metric
        self.value = value
        self.threshold = threshold
        self.message = message
        self.timestamp = time.strftime("%Y-%m-%d %H:%M:%S")

    def __str__(self) -> str:
        return (
            f"[ALERT] {self.timestamp} — {self.metric}: {self.value} "
            f"(threshold: {self.threshold}) — {self.message}"
        )


# Default thresholds (overridden by settings.yaml ``monitor`` section).
DEFAULT_THRESHOLDS = {
    "cpu_percent": 80,
    "ram_percent": 85,
    "temp_celsius": 85,
    "battery_low_percent": 20,
    "disk_percent": 90,
}

# Non-threshold monitor settings.
DEFAULT_MONITOR_CONFIG = {
    "interval_seconds": 30,
    "alert_cooldown_seconds": 300,
}


def load_monitor_config() -> Dict[str, Any]:
    """Read the ``monitor`` section from settings.yaml (merged with defaults)."""
    from ..config import load_settings

    settings = load_settings()
    monitor_cfg = settings.get("monitor", {}) if isinstance(settings, dict) else {}
    config = dict(DEFAULT_MONITOR_CONFIG)
    if isinstance(monitor_cfg, dict):
        config.update(monitor_cfg)
    return config


def load_thresholds() -> Dict[str, Any]:
    """Read monitor thresholds from settings.yaml ``monitor`` section."""
    monitor_cfg = load_monitor_config()
    return {
        key: monitor_cfg.get(key, default)
        for key, default in DEFAULT_THRESHOLDS.items()
    }


def check_thresholds(thresholds: Dict[str, Any] | None = None) -> List[MonitorAlert]:
    """Check current system values against thresholds and return alerts.

    Args:
        thresholds: Dict of metric -> threshold value. If None, loads from
            settings.yaml.

    Returns:
        List of MonitorAlert objects for any threshold breaches.
    """
    if thresholds is None:
        thresholds = load_thresholds()

    alerts: List[MonitorAlert] = []

    # CPU
    cpu = get_cpu_usage()
    if "error" not in cpu:
        cpu_pct = cpu.get("usage_percent", 0)
        if cpu_pct >= thresholds.get("cpu_percent", 80):
            alerts.append(
                MonitorAlert(
                    "CPU",
                    f"{cpu_pct}%",
                    f">= {thresholds['cpu_percent']}%",
                    "CPU usage is high — close unused apps or processes",
                )
            )

    # RAM
    ram = get_ram_usage()
    if "error" not in ram:
        ram_pct = ram.get("percent", 0)
        if ram_pct >= thresholds.get("ram_percent", 85):
            alerts.append(
                MonitorAlert(
                    "RAM",
                    f"{ram_pct}%",
                    f">= {thresholds['ram_percent']}%",
                    "RAM usage is high — close unused apps",
                )
            )

    # Temperature
    temp = get_temperature()
    if "current" in temp:
        temp_val = temp.get("current")
        if temp_val is not None and temp_val >= thresholds.get("temp_celsius", 85):
            alerts.append(
                MonitorAlert(
                    "Temperature",
                    f"{temp_val}°C",
                    f">= {thresholds['temp_celsius']}°C",
                    "System is running hot — give it a rest",
                )
            )

    # Battery
    batt = get_battery()
    if batt.get("percentage") not in (None, "N/A") and "note" not in batt:
        batt_pct = batt.get("percentage", 100)
        charging = batt.get("charging", False)
        if (
            not charging
            and batt_pct <= thresholds.get("battery_low_percent", 20)
        ):
            alerts.append(
                MonitorAlert(
                    "Battery",
                    f"{batt_pct}%",
                    f"<= {thresholds['battery_low_percent']}%",
                    "Battery is low — plug in charger",
                )
            )

    # Disk space (every drive).
    disk_limit = thresholds.get("disk_percent", 90)
    for disk in get_disk_usage():
        if disk["percent"] >= disk_limit:
            alerts.append(
                MonitorAlert(
                    "Disk",
                    f"{disk['mount']} {disk['percent']}%",
                    f">= {disk_limit}%",
                    "Disk space is low — free up some space",
                )
            )

    # SSD health (only real problems; unknown/unsupported stays quiet).
    ssd = get_ssd_health()
    ssd_health = str(ssd.get("health", "")).lower()
    if ssd_health in {"warning", "bad", "unhealthy", "failed"}:
        alerts.append(
            MonitorAlert(
                "SSD",
                ssd_health,
                "health != good",
                "Disk health problem — backup important files",
            )
        )

    # Network (no non-loopback interface up).
    net = get_network_info()
    if "error" not in net and not net.get("active_interfaces"):
        alerts.append(
            MonitorAlert(
                "Network",
                "down",
                "no active interface",
                "No network connection — check Wi-Fi or cable",
            )
        )

    return alerts


# ── Background monitor loop ─────────────────────────────────────────────────

class MonitorLoop:
    """Background monitor loop that checks thresholds on an interval.

    Runs in a daemon thread. Calls ``on_alert`` whenever a threshold is breached.
    Use ``start()`` / ``stop()`` to control it. Silent by design — the CLI
    layer is responsible for printing.
    """

    def __init__(
        self,
        interval: Optional[float] = None,
        on_alert: Optional[Callable[[MonitorAlert], None]] = None,
        thresholds: Optional[Dict[str, Any]] = None,
        cooldown: Optional[float] = None,
    ) -> None:
        config = load_monitor_config()
        self.interval = float(
            interval if interval is not None else config.get("interval_seconds", 30)
        )
        self.cooldown = float(
            cooldown if cooldown is not None else config.get("alert_cooldown_seconds", 300)
        )
        self.on_alert = on_alert
        self.thresholds = thresholds or load_thresholds()
        self._thread: Optional[threading.Thread] = None
        self._stop = threading.Event()
        self._running = False
        self._last_alert: Dict[str, float] = {}

    @property
    def running(self) -> bool:
        """Return True if the loop is currently running."""
        return self._running

    def start(self) -> None:
        """Start the background monitoring loop (daemon thread)."""
        if self._running:
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        self._running = True

    def stop(self) -> None:
        """Stop the background monitoring loop."""
        self._stop.set()
        self._running = False
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2)

    def _run(self) -> None:
        """Internal loop: check thresholds every ``interval`` seconds.

        Repeats are suppressed per metric for ``cooldown`` seconds so a
        constant problem doesn't print the same alert every cycle.
        """
        while not self._stop.is_set():
            try:
                alerts = check_thresholds(self.thresholds)
                now = time.time()
                for alert in alerts:
                    last = self._last_alert.get(alert.metric, 0.0)
                    if now - last < self.cooldown:
                        continue
                    self._last_alert[alert.metric] = now
                    if self.on_alert:
                        self.on_alert(alert)
            except Exception:
                # Never crash the monitor loop — log internally only.
                pass
            self._stop.wait(self.interval)


# Module-level default monitor loop (can be imported and started by the CLI).
monitor_loop = MonitorLoop()
