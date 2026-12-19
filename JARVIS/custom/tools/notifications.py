"""Windows notification summary via WinRT ``UserNotificationListener``.

Read-only and local-only: notifications are read from Windows on the current
machine, summarized in memory, and never persisted or sent anywhere. Access
comes from the Windows notification-listener permission; if it is denied or
unsupported we report an honest error with the Settings steps instead of
working around the OS.

Nothing is requested until a notifications command runs. The helper runs a
temporary PowerShell script (same approach as ``ocr.py``) and deletes it after
the call.
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Any

DEFAULT_LIMIT = 20
DEFAULT_TIMEOUT = 20.0
PREVIEW_CHARS = 120

SETTINGS_STEPS = [
    "Open Windows Settings > Privacy & security > Notifications.",
    "Turn on notification access for this app (allow apps to access notifications).",
    "Re-run: maya notifications summary",
]

_PS_SCRIPT = r"""param(
    [string]$OutputPath = "",
    [switch]$NoRequest
)

$ErrorActionPreference = 'Stop'

$result = @{
    ok = $false
    access = 'Unavailable'
    error = ''
    items = @()
}

function Save-Result {
    $json = $result | ConvertTo-Json -Depth 6 -Compress
    $utf8 = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllText($OutputPath, $json, $utf8)
}

function Get-ErrorText($err) {
    $e = $err.Exception
    while (($e -is [System.Management.Automation.MethodInvocationException] -or
            $e -is [System.AggregateException]) -and $e.InnerException -ne $null) {
        $e = $e.InnerException
    }
    return $e.Message
}

try {
    Add-Type -AssemblyName System.Runtime.WindowsRuntime
    $null = [Windows.UI.Notifications.Management.UserNotificationListener, Windows.UI.Notifications.Management, ContentType=WindowsRuntime]
    $null = [Windows.UI.Notifications.Management.UserNotificationListenerAccessStatus, Windows.UI.Notifications.Management, ContentType=WindowsRuntime]
    $null = [Windows.UI.Notifications.NotificationKinds, Windows.UI.Notifications, ContentType=WindowsRuntime]
    $null = [Windows.UI.Notifications.UserNotification, Windows.UI.Notifications, ContentType=WindowsRuntime]

    $asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
        $_.Name -eq 'AsTask' -and
        $_.GetParameters().Count -eq 1 -and
        $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
    })[0]

    function Await($WinRtTask, $ResultType) {
        $asTask = $asTaskGeneric.MakeGenericMethod($ResultType)
        $netTask = $asTask.Invoke($null, @($WinRtTask))
        $netTask.Wait(-1) | Out-Null
        return $netTask.Result
    }

    $listener = [Windows.UI.Notifications.Management.UserNotificationListener]::Current
    if ($null -eq $listener) {
        $result.access = 'Unavailable'
        $result.error = 'Windows notification listener is not available on this system.'
        Save-Result
        return
    }

    $status = [string]$listener.GetAccessStatus()
    if ($status -eq 'Unspecified' -and -not $NoRequest) {
        $status = [string](Await ($listener.RequestAccessAsync()) ([Windows.UI.Notifications.Management.UserNotificationListenerAccessStatus]))
    }
    $result.access = $status

    if ($status -ne 'Allowed') {
        if ($status -eq 'Denied') {
            $result.error = 'Windows notification access is denied for this app.'
        } elseif ($status -eq 'Unspecified') {
            $result.error = 'Windows notification access has not been granted yet.'
        } else {
            $result.error = "Windows notification access is unavailable ($status)."
        }
        Save-Result
        return
    }

    $notifs = Await ($listener.GetNotificationsAsync([Windows.UI.Notifications.NotificationKinds]::Toast)) ([System.Collections.Generic.IReadOnlyList[Windows.UI.Notifications.UserNotification]])
    $items = New-Object System.Collections.ArrayList

    foreach ($n in $notifs) {
        $app = ''
        try {
            $app = [string]$n.AppInfo.DisplayInfo.DisplayName
        } catch {}
        if ([string]::IsNullOrWhiteSpace($app)) {
            try { $app = [string]$n.AppInfo.AppUserModelId } catch {}
        }
        if ([string]::IsNullOrWhiteSpace($app)) { $app = 'Unknown app' }

        $title = ''
        $body = ''
        try {
            $binding = $null
            try { $binding = $n.Notification.Visual.GetBinding('ToastGeneric') } catch {}
            if ($null -eq $binding) {
                try {
                    foreach ($b in $n.Notification.Visual.Bindings) {
                        if ($null -ne $b) { $binding = $b; break }
                    }
                } catch {}
            }
            if ($null -ne $binding) {
                $texts = @($binding.GetTextElements() | ForEach-Object { [string]$_.Text })
                if ($texts.Count -gt 0) { $title = [string]$texts[0] }
                if ($texts.Count -gt 1) { $body = [string]$texts[1] }
            }
        } catch {}

        $when = ''
        try { $when = $n.CreationTime.ToString('o') } catch {}

        $null = $items.Add(@{
            app = $app
            title = $title
            body = $body
            time = $when
        })
    }

    $result.items = @($items)
    $result.ok = $true
    Save-Result
} catch {
    $result.error = Get-ErrorText $_
    Save-Result
}
"""


def preview_text(text: str, limit: int = PREVIEW_CHARS) -> str:
    """Single-line preview capped at ``limit`` characters."""
    collapsed = " ".join(str(text).split())
    if len(collapsed) <= limit:
        return collapsed
    return collapsed[: max(0, limit - 3)].rstrip() + "..."


def _empty_result(error: str, access: str = "Unavailable") -> dict[str, Any]:
    return {"ok": False, "access": access, "error": error, "items": []}


def _parse_payload(raw: str) -> dict[str, Any]:
    """Parse the PowerShell JSON payload defensively."""
    text = (raw or "").lstrip("\ufeff").strip()
    if not text:
        return _empty_result("notification listener returned no output")
    try:
        data = json.loads(text)
    except (TypeError, ValueError):
        return _empty_result("notification listener returned invalid data")
    if not isinstance(data, dict):
        return _empty_result("notification listener returned invalid data")
    items = data.get("items")
    if isinstance(items, dict):
        items = [items]
    if not isinstance(items, list):
        items = []
    clean_items: list[dict[str, str]] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        clean_items.append(
            {
                "app": str(item.get("app") or "Unknown app")[:120],
                "title": str(item.get("title") or "")[:300],
                "body": str(item.get("body") or "")[:500],
                "time": str(item.get("time") or ""),
            }
        )
    return {
        "ok": bool(data.get("ok")),
        "access": str(data.get("access") or "Unavailable"),
        "error": str(data.get("error") or ""),
        "items": clean_items,
    }


def _run_listener(
    request_access: bool = True, timeout: float = DEFAULT_TIMEOUT
) -> dict[str, Any]:
    """Run the temporary PowerShell listener script and return its payload."""
    if os.name != "nt":
        return _empty_result("Windows notifications are only available on Windows")
    try:
        with tempfile.TemporaryDirectory(prefix="maya_notifications_") as tmp:
            tmp_dir = Path(tmp)
            script_path = tmp_dir / "notifications.ps1"
            output_path = tmp_dir / "result.json"
            script_path.write_text(_PS_SCRIPT, encoding="utf-8")
            args = [
                "powershell",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(script_path),
                "-OutputPath",
                str(output_path),
            ]
            if not request_access:
                args.append("-NoRequest")
            try:
                completed = subprocess.run(
                    args,
                    capture_output=True,
                    text=True,
                    timeout=timeout,
                )
            except subprocess.TimeoutExpired:
                return _empty_result("notification listener timed out")
            except FileNotFoundError:
                return _empty_result("powershell was not found on this system")
            except OSError as exc:
                return _empty_result(f"could not run notification listener: {exc}")
            if not output_path.is_file():
                detail = (completed.stderr or completed.stdout or "").strip()
                return _empty_result(
                    detail[:300] or "notification listener did not return a result"
                )
            return _parse_payload(output_path.read_text(encoding="utf-8"))
    except OSError as exc:
        return _empty_result(f"notification listener failed: {exc}")


def _with_guidance(payload: dict[str, Any]) -> dict[str, Any]:
    ok = bool(payload.get("ok"))
    access = str(payload.get("access") or "Unavailable")
    error = str(payload.get("error") or "")
    if not ok and not error:
        error = "Windows notifications are unavailable."
    result: dict[str, Any] = {
        "ok": ok,
        "access": access,
        "error": error,
        "items": payload.get("items") or [],
        "settings_steps": [] if ok else list(SETTINGS_STEPS),
    }
    return result


def notification_status() -> dict[str, Any]:
    """Current Windows notification-listener access (never requests access)."""
    payload = _run_listener(request_access=False)
    result = _with_guidance(payload)
    result["supported"] = result["access"] != "Unavailable"
    return result


def summary(limit: int = DEFAULT_LIMIT) -> dict[str, Any]:
    """Group recent Windows toast notifications by app (local only).

    Requests Windows notification access if it is still unspecified. Returns
    ``ok=False`` plus Settings steps when access is denied or unsupported.
    """
    try:
        count = int(limit)
    except (TypeError, ValueError) as exc:
        raise ValueError("limit must be a whole number") from exc
    if count < 1:
        raise ValueError("limit must be at least 1")
    payload = _run_listener(request_access=True)
    wrapped = _with_guidance(payload)
    if not wrapped["ok"]:
        return {
            "ok": False,
            "access": wrapped["access"],
            "error": wrapped["error"],
            "settings_steps": wrapped["settings_steps"],
            "groups": [],
            "items": [],
            "total": 0,
            "shown": 0,
            "group_count": 0,
        }

    items = list(wrapped["items"])
    items.sort(key=lambda item: item.get("time") or "", reverse=True)
    selected = items[:count]
    groups: dict[str, dict[str, Any]] = {}
    for item in selected:
        app = item.get("app") or "Unknown app"
        group = groups.get(app)
        if group is None:
            groups[app] = {
                "app": app,
                "count": 1,
                "latest_title": item.get("title") or "",
                "latest_body": item.get("body") or "",
                "latest_time": item.get("time") or "",
                "titles": [item.get("title") or ""],
            }
        else:
            group["count"] += 1
            if item.get("title"):
                group["titles"].append(item["title"])
    return {
        "ok": True,
        "access": wrapped["access"],
        "error": "",
        "settings_steps": [],
        "groups": list(groups.values()),
        "items": selected,
        "total": len(items),
        "shown": len(selected),
        "group_count": len(groups),
    }


__all__ = [
    "DEFAULT_LIMIT",
    "PREVIEW_CHARS",
    "SETTINGS_STEPS",
    "preview_text",
    "notification_status",
    "summary",
]
