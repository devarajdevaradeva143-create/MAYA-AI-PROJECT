"""Built-in Windows OCR tool + ``maya ocr`` CLI tests."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys

import pytest
from click.testing import CliRunner

from custom import cli
from custom.tools import ocr


def _payload(**overrides: object) -> dict:
    base = {
        "ok": True,
        "engine": "windows-ocr",
        "error_code": "",
        "error": "",
        "language": "en-GB",
        "languages": ["en-GB", "en-US"],
        "lines": ["MAYA OCR TEST 12345", "Hello from Windows OCR"],
        "text": "MAYA OCR TEST 12345\nHello from Windows OCR",
    }
    base.update(overrides)
    return base


def test_ocr_image_normalizes_payload(tmp_path, monkeypatch) -> None:
    image = tmp_path / "sample.png"
    image.write_bytes(b"placeholder")
    calls = {}

    def fake_run(image_path, language, list_languages, timeout):
        calls.update(
            image_path=image_path,
            language=language,
            list_languages=list_languages,
            timeout=timeout,
        )
        return _payload()

    monkeypatch.setattr(ocr, "_run_script", fake_run)

    result = ocr.ocr_image(str(image), language="en-US", timeout=12.0)

    assert result == {
        "engine": "windows-ocr",
        "language": "en-GB",
        "languages": ["en-GB", "en-US"],
        "lines": ["MAYA OCR TEST 12345", "Hello from Windows OCR"],
        "text": "MAYA OCR TEST 12345\nHello from Windows OCR",
    }
    assert calls["image_path"] == str(image)
    assert calls["language"] == "en-US"
    assert calls["list_languages"] is False
    assert calls["timeout"] == 12.0


def test_ocr_language_missing_lists_available(monkeypatch) -> None:
    monkeypatch.setattr(
        ocr,
        "_run_script",
        lambda *args, **kwargs: _payload(
            ok=False,
            error_code="language_missing",
            error="OCR language 'ta-IN' is not installed.",
            language="",
            lines=[],
            text="",
        ),
    )
    with pytest.raises(ocr.OcrError) as excinfo:
        ocr.ocr_image("sample.png", language="ta-IN")
    message = str(excinfo.value)
    assert "ta-IN" in message
    assert "en-GB, en-US" in message


def test_ocr_language_missing_with_no_languages(monkeypatch) -> None:
    monkeypatch.setattr(
        ocr,
        "_run_script",
        lambda *args, **kwargs: _payload(
            ok=False,
            error_code="language_missing",
            error="OCR language 'ta-IN' is not installed.",
            languages=[],
            language="",
            lines=[],
            text="",
        ),
    )
    with pytest.raises(ocr.OcrError, match="none"):
        ocr.ocr_image("sample.png", language="ta-IN")


def test_ocr_unavailable_adds_language_pack_hint(monkeypatch) -> None:
    monkeypatch.setattr(
        ocr,
        "_run_script",
        lambda *args, **kwargs: _payload(
            ok=False,
            error_code="ocr_unavailable",
            error="Windows OCR engine is unavailable.",
            language="",
            lines=[],
            text="",
        ),
    )
    with pytest.raises(ocr.OcrError, match="language pack"):
        ocr.ocr_image("sample.png")


def test_ocr_decode_failure_message(monkeypatch) -> None:
    monkeypatch.setattr(
        ocr,
        "_run_script",
        lambda *args, **kwargs: _payload(
            ok=False,
            error_code="decode_failed",
            error="unsupported image",
            language="",
            lines=[],
            text="",
        ),
    )
    with pytest.raises(ocr.OcrError, match="Could not read image: unsupported image"):
        ocr.ocr_image("sample.png")


def test_ocr_missing_image_file_raises(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(ocr, "_is_windows", lambda: True)
    with pytest.raises(ocr.OcrError, match="Image not found"):
        ocr.ocr_image(str(tmp_path / "missing.png"))


def test_ocr_non_windows_raises(monkeypatch) -> None:
    monkeypatch.setattr(ocr, "_is_windows", lambda: False)
    with pytest.raises(ocr.OcrError, match="only available on Windows"):
        ocr.available_languages()


def test_available_languages_returns_list(monkeypatch) -> None:
    calls = {}

    def fake_run(image_path, language, list_languages, timeout):
        calls["list_languages"] = list_languages
        assert image_path is None
        assert language is None
        return _payload()

    monkeypatch.setattr(ocr, "_run_script", fake_run)
    assert ocr.available_languages() == ["en-GB", "en-US"]
    assert calls["list_languages"] is True


def test_cli_ocr_languages(monkeypatch) -> None:
    monkeypatch.setattr(ocr, "available_languages", lambda: ["en-GB", "en-US"])
    result = CliRunner().invoke(cli.main, ["ocr", "languages"])
    assert result.exit_code == 0, result.output
    assert "en-GB, en-US" in result.output


def test_cli_ocr_languages_empty(monkeypatch) -> None:
    monkeypatch.setattr(ocr, "available_languages", lambda: [])
    result = CliRunner().invoke(cli.main, ["ocr", "languages"])
    assert result.exit_code == 0, result.output
    assert "No Windows OCR languages installed." in result.output


def test_cli_ocr_languages_error(monkeypatch) -> None:
    def fail():
        raise ocr.OcrError("Windows OCR is only available on Windows.")

    monkeypatch.setattr(ocr, "available_languages", fail)
    result = CliRunner().invoke(cli.main, ["ocr", "languages"])
    assert result.exit_code != 0
    assert "only available on Windows" in result.output


def test_cli_ocr_read_text(tmp_path, monkeypatch) -> None:
    image = tmp_path / "sample.png"
    image.write_bytes(b"placeholder")
    captured = {}

    def fake_ocr(image_path, language=None, timeout=ocr.DEFAULT_TIMEOUT):
        captured["language"] = language
        return {
            "engine": "windows-ocr",
            "language": "en-GB",
            "languages": ["en-GB", "en-US"],
            "lines": ["Line one", "Line two"],
            "text": "Line one\nLine two",
        }

    monkeypatch.setattr(ocr, "ocr_image", fake_ocr)
    result = CliRunner().invoke(cli.main, ["ocr", "read", str(image), "--lang", "en-GB"])
    assert result.exit_code == 0, result.output
    assert "Line one" in result.output
    assert "Line two" in result.output
    assert captured["language"] == "en-GB"


def test_cli_ocr_read_json(tmp_path, monkeypatch) -> None:
    image = tmp_path / "sample.png"
    image.write_bytes(b"placeholder")
    payload = {
        "engine": "windows-ocr",
        "language": "en-GB",
        "languages": ["en-GB", "en-US"],
        "lines": ["Hello M\u0101y\u0101"],
        "text": "Hello M\u0101y\u0101",
    }
    monkeypatch.setattr(ocr, "ocr_image", lambda *args, **kwargs: payload)
    result = CliRunner().invoke(cli.main, ["ocr", "read", str(image), "--json"])
    assert result.exit_code == 0, result.output
    assert json.loads(result.output) == payload


def test_cli_ocr_read_empty_text(tmp_path, monkeypatch) -> None:
    image = tmp_path / "sample.png"
    image.write_bytes(b"placeholder")
    monkeypatch.setattr(
        ocr,
        "ocr_image",
        lambda *args, **kwargs: {
            "engine": "windows-ocr",
            "language": "en-GB",
            "languages": ["en-GB"],
            "lines": [],
            "text": "",
        },
    )
    result = CliRunner().invoke(cli.main, ["ocr", "read", str(image)])
    assert result.exit_code == 0, result.output
    assert "(no text found)" in result.output


def test_cli_ocr_read_error(tmp_path, monkeypatch) -> None:
    image = tmp_path / "sample.png"
    image.write_bytes(b"placeholder")

    def fail(*args, **kwargs):
        raise ocr.OcrError("OCR language 'ta-IN' is not installed.")

    monkeypatch.setattr(ocr, "ocr_image", fail)
    result = CliRunner().invoke(cli.main, ["ocr", "read", str(image), "--lang", "ta-IN"])
    assert result.exit_code != 0
    assert "not installed" in result.output


@pytest.mark.skipif(sys.platform != "win32", reason="Windows OCR is Windows-only")
def test_real_windows_ocr_reads_rendered_text(tmp_path) -> None:
    if not (shutil.which("powershell.exe") or shutil.which("powershell")):
        pytest.skip("Windows PowerShell not found")
    image = tmp_path / "ocr_sample.png"
    script = (
        "Add-Type -AssemblyName System.Drawing; "
        "$bmp = New-Object System.Drawing.Bitmap(900, 240); "
        "$g = [System.Drawing.Graphics]::FromImage($bmp); "
        "$g.Clear([System.Drawing.Color]::White); "
        "$font = New-Object System.Drawing.Font('Segoe UI', 40); "
        "$g.DrawString('MAYA OCR TEST 12345', $font, "
        "[System.Drawing.Brushes]::Black, 20, 60); "
        "$bmp.Save($env:MAYA_OCR_TEST_IMAGE, "
        "[System.Drawing.Imaging.ImageFormat]::Png); "
        "$g.Dispose(); $bmp.Dispose()"
    )
    env = {**os.environ, "MAYA_OCR_TEST_IMAGE": str(image)}
    render = subprocess.run(
        ["powershell.exe", "-NoProfile", "-Command", script],
        capture_output=True,
        text=True,
        timeout=30,
        env=env,
    )
    if render.returncode != 0 or not image.is_file():
        pytest.skip(f"could not render test image: {render.stderr}")

    try:
        result = ocr.ocr_image(str(image))
    except ocr.OcrError as exc:
        pytest.skip(f"Windows OCR not available: {exc}")

    assert "MAYA" in result["text"].upper()
    assert "12345" in result["text"].upper()
    assert result["engine"] == "windows-ocr"
    assert result["language"]
