"""Local network monitor plus an optional permission-gated speed test.

Current rates and totals come from psutil on this machine ("since boot").
Nothing leaves the computer unless the user explicitly runs the speed test
and grants permission; the speed test downloads a ~5 MB file from
Cloudflare's public speed endpoint.
"""

from __future__ import annotations

import threading
import time
from typing import Any

try:
    import httpx
except ImportError:  # pragma: no cover - dependency is in the venv
    httpx = None

try:
    import psutil
except ImportError:  # pragma: no cover - dependency is in the venv
    psutil = None

from .cleanup import format_size

SPEEDTEST_URL = "https://speed.cloudflare.com/__down?bytes=5000000"
SPEEDTEST_BYTES = 5_000_000

_GATE = None
_GATE_LOCK = threading.RLock()


def set_permission_gate(fn):
    global _GATE
    with _GATE_LOCK:
        _GATE = fn


def _ask_permission(action: str, item: str) -> bool:
    if _GATE is not None:
        try:
            return bool(_GATE(action, item))
        except Exception:
            return False
    try:
        return input(f"[permission] {action} '{item}'? [y/N]: ").strip().lower() in (
            "y",
            "yes",
            "true",
            "1",
        )
    except Exception:
        return False


def network_report(sample_seconds: float = 2.0) -> dict[str, Any]:
    """Sample current upload/download rates and cumulative totals (local)."""
    if psutil is None:
        return {"error": "psutil not available"}
    try:
        sample = float(sample_seconds)
    except (TypeError, ValueError) as exc:
        raise ValueError("sample must be a number") from exc
    if sample < 0:
        raise ValueError("sample must be 0 or more")
    sample = min(sample, 30.0)
    try:
        start = time.monotonic()
        first = psutil.net_io_counters()
        if sample > 0:
            time.sleep(sample)
        second = psutil.net_io_counters()
        elapsed = max(time.monotonic() - start, 0.001)
        sent1, recv1 = max(0, int(first.bytes_sent)), max(0, int(first.bytes_recv))
        sent2, recv2 = max(0, int(second.bytes_sent)), max(0, int(second.bytes_recv))
    except Exception:
        return {"error": "could not read network counters"}

    sent_delta = max(0, sent2 - sent1)
    recv_delta = max(0, recv2 - recv1)
    up_kbps = round(sent_delta / 1024 / elapsed, 1)
    down_kbps = round(recv_delta / 1024 / elapsed, 1)

    interfaces: list[dict[str, Any]] = []
    try:
        stats = psutil.net_if_stats()
        for name, info in stats.items():
            if not getattr(info, "isup", False):
                continue
            if "loopback" in str(name).lower():
                continue
            interfaces.append(
                {
                    "name": str(name),
                    "speed_mbps": int(getattr(info, "speed", 0) or 0),
                }
            )
    except Exception:
        interfaces = []
    interfaces.sort(key=lambda item: item["name"].lower())

    return {
        "totals_label": "since boot",
        "bytes_sent": sent2,
        "bytes_recv": recv2,
        "total_bytes": sent2 + recv2,
        "sent": format_size(sent2),
        "received": format_size(recv2),
        "total": format_size(sent2 + recv2),
        "sample_seconds": round(elapsed, 2),
        "up_kbps": up_kbps,
        "down_kbps": down_kbps,
        "interfaces": interfaces,
    }


def _fetch_speedtest_bytes(url: str, timeout: float) -> bytes:
    response = httpx.get(url, timeout=timeout, follow_redirects=True)
    response.raise_for_status()
    return response.content


def speed_test(ask_permission: bool = True, timeout: float = 10.0) -> dict[str, Any]:
    """Download a ~5 MB test file and report approximate download speed."""
    if ask_permission and not _ask_permission(
        "Run internet speed test",
        "downloads about 5 MB from speed.cloudflare.com",
    ):
        return {"ok": False, "cancelled": True, "error": "Cancelled"}
    if httpx is None:
        return {"ok": False, "error": "httpx is not installed"}
    try:
        started = time.perf_counter()
        data = _fetch_speedtest_bytes(SPEEDTEST_URL, timeout)
        elapsed = max(time.perf_counter() - started, 0.001)
    except Exception as exc:
        return {"ok": False, "error": f"speed test failed: {exc}"}
    received = len(data)
    mbps = round((received * 8) / 1_000_000 / elapsed, 2)
    return {
        "ok": True,
        "url": SPEEDTEST_URL,
        "bytes": received,
        "megabytes": round(received / 1_000_000, 2),
        "seconds": round(elapsed, 2),
        "mbps": mbps,
    }


__all__ = [
    "SPEEDTEST_URL",
    "SPEEDTEST_BYTES",
    "set_permission_gate",
    "network_report",
    "speed_test",
]
