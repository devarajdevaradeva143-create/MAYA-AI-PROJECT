"""Windows OCR: read text from local image files using built-in Windows OCR.

Uses the ``Windows.Media.Ocr`` WinRT API through Windows PowerShell, so no
extra Python packages or third-party OCR engines are needed. Everything runs
locally; images are never sent to a cloud service.

The available recognition languages are whatever OCR language packs are
installed in Windows (for example ``en-US`` / ``en-GB``, plus ``ta-IN`` when
the Tamil OCR language feature is installed). Call
:func:`available_languages` or use ``maya ocr languages`` to see them.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ENGINE_NAME = "windows-ocr"
DEFAULT_TIMEOUT = 90.0

_PS_SCRIPT = r"""param(
    [string]$ImagePath = "",
    [string]$Language = "",
    [string]$OutputPath = "",
    [switch]$ListLanguages
)

$ErrorActionPreference = 'Stop'

$result = @{
    ok = $false
    engine = 'windows-ocr'
    error_code = ''
    error = ''
    language = ''
    languages = @()
    lines = @()
    text = ''
}

function Save-OcrResult {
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
    Add-Type -AssemblyName System.Drawing

    $null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType=WindowsRuntime]
    $null = [Windows.Media.Ocr.OcrResult, Windows.Foundation, ContentType=WindowsRuntime]
    $null = [Windows.Globalization.Language, Windows.Foundation, ContentType=WindowsRuntime]
    $null = [Windows.Storage.StorageFile, Windows.Storage, ContentType=WindowsRuntime]
    $null = [Windows.Storage.Streams.IRandomAccessStream, Windows.Storage.Streams, ContentType=WindowsRuntime]
    $null = [Windows.Storage.FileAccessMode, Windows.Storage, ContentType=WindowsRuntime]
    $null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics.Imaging, ContentType=WindowsRuntime]
    $null = [Windows.Graphics.Imaging.SoftwareBitmap, Windows.Graphics.Imaging, ContentType=WindowsRuntime]

    $langs = @()
    foreach ($l in [Windows.Media.Ocr.OcrEngine]::AvailableRecognizerLanguages) {
        $langs += [string]$l.LanguageTag
    }
    $result.languages = $langs

    if ($ListLanguages) {
        $result.ok = $true
        Save-OcrResult
        return
    }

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

    $engine = $null
    if ($Language -ne "") {
        $langObj = New-Object Windows.Globalization.Language -ArgumentList $Language
        $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($langObj)
        if ($null -eq $engine) {
            $result.error_code = 'language_missing'
            $result.error = "OCR language '$Language' is not installed."
            Save-OcrResult
            return
        }
    } else {
        $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
        if ($null -eq $engine -and $langs.Count -gt 0) {
            $langObj = New-Object Windows.Globalization.Language -ArgumentList $langs[0]
            $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($langObj)
        }
        if ($null -eq $engine) {
            $result.error_code = 'ocr_unavailable'
            $result.error = 'Windows OCR engine is unavailable.'
            Save-OcrResult
            return
        }
    }
    $result.language = [string]$engine.RecognizerLanguage.LanguageTag

    $sourcePath = $ImagePath
    $tempPath = ""
    $img = $null
    try {
        $img = [System.Drawing.Image]::FromFile($ImagePath)
        $maxDim = 2600
        if ($img.Width -gt $maxDim -or $img.Height -gt $maxDim) {
            $scale = [Math]::Min($maxDim / [double]$img.Width, $maxDim / [double]$img.Height)
            $newW = [Math]::Max(1, [int][Math]::Floor($img.Width * $scale))
            $newH = [Math]::Max(1, [int][Math]::Floor($img.Height * $scale))
            $tempPath = Join-Path ([System.IO.Path]::GetTempPath()) ("maya_ocr_" + [Guid]::NewGuid().ToString("N") + ".png")
            $bmp = New-Object System.Drawing.Bitmap($newW, $newH)
            $g = [System.Drawing.Graphics]::FromImage($bmp)
            try {
                $g.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
                $g.DrawImage($img, 0, 0, $newW, $newH)
                $bmp.Save($tempPath, [System.Drawing.Imaging.ImageFormat]::Png)
            } finally {
                $g.Dispose()
                $bmp.Dispose()
            }
            $sourcePath = $tempPath
        }
    } catch {
        $sourcePath = $ImagePath
    } finally {
        if ($null -ne $img) { $img.Dispose() }
    }

    try {
        try {
            $file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($sourcePath)) ([Windows.Storage.StorageFile])
            $stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
        } catch {
            $result.error_code = 'decode_failed'
            $result.error = Get-ErrorText $_
            Save-OcrResult
            return
        }
        try {
            try {
                $decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
                $bitmap = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
            } catch {
                $result.error_code = 'decode_failed'
                $result.error = Get-ErrorText $_
                Save-OcrResult
                return
            }
            try {
                $ocr = Await ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
                $lines = @()
                foreach ($line in $ocr.Lines) {
                    $lines += [string]$line.Text
                }
                $result.lines = $lines
                $result.text = ($lines -join "`n")
                $result.ok = $true
            } finally {
                if ($null -ne $bitmap) { $bitmap.Dispose() }
            }
        } finally {
            if ($null -ne $stream) { $stream.Dispose() }
        }
    } finally {
        if ($tempPath -ne "" -and (Test-Path -LiteralPath $tempPath)) {
            Remove-Item -LiteralPath $tempPath -Force -ErrorAction SilentlyContinue
        }
    }
} catch {
    if (-not $result.error_code) {
        $result.error_code = 'ocr_failed'
    }
    if (-not $result.error) {
        $result.error = Get-ErrorText $_
    }
}

Save-OcrResult
"""


class OcrError(RuntimeError):
    """Raised when OCR cannot run, the language is missing, or reading fails."""


def _is_windows() -> bool:
    return sys.platform == "win32"


def _powershell() -> str:
    return (
        shutil.which("powershell.exe")
        or shutil.which("powershell")
        or os.path.join(
            os.environ.get("SystemRoot", r"C:\Windows"),
            "System32",
            "WindowsPowerShell",
            "v1.0",
            "powershell.exe",
        )
    )


def _error_message(payload: dict) -> str:
    code = str(payload.get("error_code") or "")
    message = str(payload.get("error") or "Windows OCR failed.").strip()
    languages = [str(item) for item in payload.get("languages") or []]
    if code == "language_missing":
        available = ", ".join(languages) if languages else "none"
        return f"{message} Available OCR languages: {available}."
    if code == "ocr_unavailable":
        return (
            f"{message} Install a Windows OCR language pack "
            "(Settings > Time & language > Language & region)."
        )
    if code == "decode_failed":
        return f"Could not read image: {message}"
    return message


def _run_script(
    image_path: str | None,
    language: str | None,
    list_languages: bool,
    timeout: float,
) -> dict:
    if not _is_windows():
        raise OcrError("Windows OCR is only available on Windows.")
    if timeout <= 0:
        raise OcrError("timeout must be greater than zero.")

    image = None
    if not list_languages:
        if not image_path:
            raise OcrError("An image path is required.")
        image = Path(image_path).expanduser()
        try:
            image = image.resolve()
        except OSError:
            pass
        if not image.is_file():
            raise OcrError(f"Image not found: {image_path}")

    with tempfile.TemporaryDirectory(prefix="maya_ocr_") as tmp:
        script_path = Path(tmp) / "ocr.ps1"
        output_path = Path(tmp) / "result.json"
        script_path.write_text(_PS_SCRIPT, encoding="utf-8")

        args = [
            _powershell(),
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(script_path),
            "-OutputPath",
            str(output_path),
        ]
        if list_languages:
            args.append("-ListLanguages")
        else:
            args.extend(["-ImagePath", str(image)])
            if language:
                args.extend(["-Language", language])

        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            completed = subprocess.run(
                args,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                creationflags=creationflags,
            )
        except subprocess.TimeoutExpired as exc:
            raise OcrError(f"Windows OCR timed out after {timeout:.0f}s.") from exc
        except OSError as exc:
            raise OcrError(f"Could not start Windows PowerShell: {exc}") from exc

        if not output_path.is_file():
            detail = (completed.stderr or completed.stdout or "").strip()
            if len(detail) > 300:
                detail = detail[:300] + "..."
            suffix = f": {detail}" if detail else ""
            raise OcrError(
                f"Windows OCR returned no result (exit {completed.returncode}){suffix}"
            )

        try:
            payload = json.loads(output_path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as exc:
            raise OcrError("Windows OCR returned an unreadable result.") from exc

    if not isinstance(payload, dict):
        raise OcrError("Windows OCR returned an unexpected result.")
    return payload


def _normalize_result(payload: dict) -> dict:
    if not payload.get("ok"):
        raise OcrError(_error_message(payload))
    lines = [str(line) for line in payload.get("lines") or []]
    languages = [str(item) for item in payload.get("languages") or []]
    return {
        "engine": str(payload.get("engine") or ENGINE_NAME),
        "language": str(payload.get("language") or ""),
        "languages": languages,
        "lines": lines,
        "text": str(payload.get("text") or "\n".join(lines)),
    }


def available_languages(timeout: float = 30.0) -> list[str]:
    """Return the OCR language tags installed in Windows (e.g. ``en-US``)."""
    payload = _run_script(None, None, True, timeout)
    return _normalize_result(payload)["languages"]


def ocr_image(
    image_path: str,
    language: str | None = None,
    timeout: float = DEFAULT_TIMEOUT,
) -> dict:
    """Extract text from an image file with built-in Windows OCR.

    Returns ``{"engine", "language", "languages", "lines", "text"}``.
    ``language`` is an optional BCP-47 tag such as ``en-US``; by default
    Windows picks from the user profile languages (falling back to the first
    installed OCR language).
    """
    payload = _run_script(str(image_path), language, False, timeout)
    return _normalize_result(payload)


__all__ = [
    "DEFAULT_TIMEOUT",
    "ENGINE_NAME",
    "OcrError",
    "available_languages",
    "ocr_image",
]
