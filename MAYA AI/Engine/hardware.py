"""Read-only CPU / GPU / NPU detection for the Maya AI engine.

Detection never changes the machine. It is cached for a minute because the
Windows CIM queries cost a few hundred milliseconds and the Settings page may
poll status while it is open.
"""

from __future__ import annotations

import ctypes
import json
import os
import platform
import shutil
import subprocess
import time
from typing import Any

from .models import HardwareInfo

_CACHE: tuple[float, HardwareInfo] | None = None
_CACHE_TTL = 60.0

_PS_SCRIPT = r"""
$ErrorActionPreference = 'SilentlyContinue'
$cpu = Get-CimInstance Win32_Processor | Select-Object -First 1 Name,NumberOfCores,NumberOfLogicalProcessors
$gpus = @(Get-CimInstance Win32_VideoController | Select-Object -ExpandProperty Name)
$npu = Get-CimInstance Win32_PnPEntity | Where-Object { $_.Name -match '\bNPU\b|Neural Processing|Ryzen AI' } | Select-Object -First 1 -ExpandProperty Name
$mem = (Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory
[pscustomobject]@{ cpu = $cpu; gpus = $gpus; npu = $npu; memory = $mem } | ConvertTo-Json -Depth 4 -Compress
"""


def _run_powershell(script: str, timeout: float = 10.0) -> str | None:
    if not shutil.which("powershell") and not shutil.which("pwsh"):
        return None
    exe = shutil.which("powershell") or shutil.which("pwsh") or "powershell"
    try:
        result = subprocess.run(
            [exe, "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True,
            check=False,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except Exception:
        return None
    if result.returncode != 0:
        return None
    return result.stdout.strip() or None


def _memory_gb() -> float | None:
    try:
        import psutil  # type: ignore

        return round(psutil.virtual_memory().total / (1024**3), 1)
    except Exception:  # noqa: BLE001, S110 - psutil is optional, fall back to ctypes
        pass
    if os.name != "nt":
        return None

    class _MemoryStatusEx(ctypes.Structure):
        _fields_ = [
            ("dwLength", ctypes.c_ulong),
            ("dwMemoryLoad", ctypes.c_ulong),
            ("ullTotalPhys", ctypes.c_ulonglong),
            ("ullAvailPhys", ctypes.c_ulonglong),
            ("ullTotalPageFile", ctypes.c_ulonglong),
            ("ullAvailPageFile", ctypes.c_ulonglong),
            ("ullTotalVirtual", ctypes.c_ulonglong),
            ("ullAvailVirtual", ctypes.c_ulonglong),
            ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
        ]

    try:
        status = _MemoryStatusEx()
        status.dwLength = ctypes.sizeof(_MemoryStatusEx)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return round(status.ullTotalPhys / (1024**3), 1)
    except Exception:  # noqa: BLE001, S110 - best-effort memory probe
        pass
    return None


def _as_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value] if value.strip() else []
    if isinstance(value, list):
        return [str(item) for item in value if str(item).strip()]
    return [str(value)]


def _fallback() -> HardwareInfo:
    cpu_name = platform.processor() or platform.machine() or "CPU"
    threads = os.cpu_count() or 1
    return HardwareInfo(
        cpu_name=cpu_name,
        cpu_cores=threads,
        cpu_threads=threads,
        memory_gb=_memory_gb(),
        gpu_name=None,
        gpu_present=False,
        npu_name=None,
        npu_present=False,
        platform=f"{platform.system()} {platform.release()}".strip(),
    )


def _detect() -> HardwareInfo:
    raw = _run_powershell(_PS_SCRIPT)
    if not raw:
        return _fallback()
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return _fallback()
    if not isinstance(data, dict):
        return _fallback()

    cpu = data.get("cpu") if isinstance(data.get("cpu"), dict) else {}
    cpu_name = str(cpu.get("Name") or platform.processor() or "CPU").strip()
    try:
        cores = int(cpu.get("NumberOfCores") or 0)
    except (TypeError, ValueError):
        cores = 0
    try:
        threads = int(cpu.get("NumberOfLogicalProcessors") or 0)
    except (TypeError, ValueError):
        threads = 0
    if cores <= 0:
        cores = os.cpu_count() or 1
    if threads <= 0:
        threads = os.cpu_count() or cores

    gpus = _as_list(data.get("gpus"))
    gpu_name = next(
        (g for g in gpus if any(k in g.lower() for k in ("radeon", "nvidia", "intel", "arc"))),
        gpus[0] if gpus else None,
    )

    npu_name = str(data.get("npu") or "").strip() or None
    # Some Windows builds expose the NPU only as "Ryzen AI" inside the CPU /
    # GPU name; keep the flag conservative but useful.
    npu_present = bool(npu_name) or any("ryzen ai" in g.lower() for g in gpus)

    try:
        memory_gb = round(float(data.get("memory") or 0) / (1024**3), 1) or None
    except (TypeError, ValueError):
        memory_gb = _memory_gb()

    return HardwareInfo(
        cpu_name=cpu_name,
        cpu_cores=cores,
        cpu_threads=threads,
        memory_gb=memory_gb,
        gpu_name=gpu_name,
        gpu_present=bool(gpu_name),
        npu_name=npu_name,
        npu_present=npu_present,
        platform=f"{platform.system()} {platform.release()}".strip(),
    )


def detect_hardware(force: bool = False) -> HardwareInfo:
    """Return the cached hardware snapshot (refreshed at most once a minute)."""
    global _CACHE
    now = time.time()
    if not force and _CACHE is not None and now - _CACHE[0] < _CACHE_TTL:
        return _CACHE[1]
    info = _detect()
    _CACHE = (now, info)
    return info


def clear_hardware_cache() -> None:
    """Testing helper."""
    global _CACHE
    _CACHE = None
