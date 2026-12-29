"""Hybrid native core: Rust sidecar + C++ audio DLL, fallbacks and settings UI."""

from __future__ import annotations

import array
import hashlib
import hmac
import json
import math
from pathlib import Path

import pytest
from custom.tools import native_bridge, security, voice_stt
from PySide6.QtWidgets import QApplication

from app.settings_repository import SettingsRepository
from app.ui.pages.settings_page import SettingsPage
from app.ui.theme import DARK, LIGHT, build_qss


def _rust_built() -> bool:
    return not native_bridge.is_disabled() and native_bridge.find_binary(
        native_bridge.RUST_BINARY_NAME
    ) is not None


def _cpp_built() -> bool:
    return not native_bridge.is_disabled() and native_bridge.find_binary(
        native_bridge.CPP_DLL_NAME
    ) is not None


needs_rust = pytest.mark.skipif(not _rust_built(), reason="maya_core.exe not built")
needs_cpp = pytest.mark.skipif(not _cpp_built(), reason="maya_native.dll not built")


def _tone(rate: int, hz: float, seconds: float, amp: int = 12000) -> bytes:
    count = int(rate * seconds)
    samples = array.array(
        "h",
        (int(amp * math.sin(2.0 * math.pi * hz * i / rate)) for i in range(count)),
    )
    return samples.tobytes()


SAMPLE = """ui:
  theme: dark
  close_to_tray: true
  minimize_to_tray: true
  start_minimized: false
engine:
  enabled: true
  model: test-model
p2p:
  enabled: false
"""


def _page(qtbot, tmp_path: Path) -> tuple[SettingsPage, SettingsRepository]:
    path = tmp_path / "settings.yaml"
    path.write_text(SAMPLE, encoding="utf-8")
    repo = SettingsRepository(path, tmp_path / "backups")
    page = SettingsPage(repo, probe_engine=False)
    qtbot.addWidget(page)
    page.resize(1120, 780)
    page.show()
    QApplication.processEvents()
    return page, repo


# ── Rust sidecar ───────────────────────────────────────────────────────────


@needs_rust
def test_rust_pbkdf2_sha256_matches_hashlib() -> None:
    for password, salt, iterations, dklen in (
        ("1234", "ab12cd34", 200_000, 32),
        ("pässwörd-தமிழ்-🔐", "café-salt", 1500, 32),
        ("password", "salt", 4096, 40),
    ):
        expected = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt.encode("utf-8"), iterations, dklen
        ).hex()
        assert (
            native_bridge.rust_pbkdf2_sha256(password, salt, iterations, dklen) == expected
        )
        assert native_bridge.pbkdf2_sha256(password, salt, iterations, dklen) == expected


@needs_rust
def test_rust_sha256_hmac_random_and_info() -> None:
    assert native_bridge.rust_sha256_hex("Maya AI") == hashlib.sha256(b"Maya AI").hexdigest()
    assert native_bridge.rust_sha256_hex(b"\x00\xff") == hashlib.sha256(b"\x00\xff").hexdigest()
    key, data = "maya-key", "தமிழ் data"
    assert native_bridge.rust_hmac_sha256_hex(key, data) == hmac.new(
        key.encode("utf-8"), data.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    first = native_bridge.rust_random_hex(16)
    second = native_bridge.rust_random_hex(16)
    assert len(first) == 32 and len(second) == 32 and first != second
    with pytest.raises(ValueError):
        native_bridge.rust_random_hex(0)
    info = native_bridge.rust_info()
    assert info.get("name") == "maya_core"
    assert info.get("version") == native_bridge.RUST_VERSION
    assert "pbkdf2_sha256" in str(info.get("features", ""))


@needs_rust
def test_rust_worker_is_persistent() -> None:
    native_bridge.rust_info()
    worker = native_bridge._RUST
    assert worker._proc is not None
    pid = worker._proc.pid
    assert native_bridge.rust_sha256_hex("keep-alive") == hashlib.sha256(
        b"keep-alive"
    ).hexdigest()
    assert worker._proc is not None and worker._proc.pid == pid


@needs_rust
def test_security_salted_hash_uses_rust_and_matches_hashlib(monkeypatch) -> None:
    calls: list[tuple[str, str, int, int]] = []
    original = native_bridge.rust_pbkdf2_sha256

    def spy(password, salt, iterations=native_bridge.DEFAULT_PBKDF2_ITERATIONS, dklen=32):
        calls.append((password, salt, iterations, dklen))
        return original(password, salt, iterations, dklen)

    monkeypatch.setattr(native_bridge, "rust_pbkdf2_sha256", spy)
    digest = security._salted_hash("1234", "feedface")
    expected = hashlib.pbkdf2_hmac("sha256", b"1234", b"feedface", 200_000).hex()
    assert digest == expected
    assert calls == [("1234", "feedface", 200_000, 32)]


def test_legacy_hashlib_pin_store_verifies(tmp_path: Path) -> None:
    from custom.tools.security import SecurityManager

    salt = "0123456789abcdef0123456789abcdef"
    pin_hash = hashlib.pbkdf2_hmac("sha256", b"2468", salt.encode("utf-8"), 200_000).hex()
    store = tmp_path / "security.json"
    store.write_text(
        json.dumps({"pin_hash": pin_hash, "salt": salt, "session_locked": True}),
        encoding="utf-8",
    )
    manager = SecurityManager(path=store)
    assert manager.is_locked() is True
    assert manager.verify_pin("2468").lower().startswith("unlocked")


# ── C++ audio DLL ──────────────────────────────────────────────────────────


@needs_cpp
def test_cpp_audio_pipeline_matches_python_reference() -> None:
    for rate in (48_000, 16_000, 44_100):
        cases = (
            _tone(rate, 440.0, 0.2),
            _tone(rate, 900.0, 0.12, amp=29_000),
            b"\x00" * (rate // 25),
            b"\x01\x7f" * 137,
            b"\x00\x80" * 100,
        )
        for raw in cases:
            native_out, native_peak = native_bridge.cpp_audio_pipeline(raw, rate)
            py_out, py_peak = voice_stt._prepare_for_vosk_python(raw, rate)
            assert len(native_out) == len(py_out)
            assert native_peak == py_peak
            diff = max(
                (abs(int(a) - int(b)) for a, b in zip(native_out, py_out, strict=True)),
                default=0,
            )
            assert diff <= 2, f"rate={rate} diff={diff}"


@needs_cpp
def test_cpp_audio_analysis_functions() -> None:
    samples = array.array("h", [-32768, 100, -500, 32767])
    assert native_bridge.cpp_audio_peak(samples) == 32768
    expected_rms = math.sqrt(sum(s * s for s in samples) / len(samples))
    assert native_bridge.cpp_audio_rms(samples) == pytest.approx(expected_rms)
    assert native_bridge.cpp_audio_peak([]) == 0
    assert native_bridge.cpp_audio_rms([]) == 0.0

    rate = 48_000
    frame = rate // 50  # 20 ms = 960 samples
    tone_frame = array.array(
        "h",
        (int(9000.0 * math.sin(2.0 * math.pi * 440.0 * i / rate)) for i in range(frame)),
    )
    raw = array.array("h", [0] * (frame * 5))
    for _ in range(5):
        raw.extend(tone_frame)
    assert native_bridge.cpp_audio_voiced_frames(raw, rate, 250.0) == 5
    assert native_bridge.cpp_audio_voiced_frames(raw[: frame * 3], rate, 250.0) == 0

    trailing = array.array("h", raw)
    trailing.extend(tone_frame[: frame // 2])
    assert native_bridge.cpp_audio_voiced_frames(trailing, rate, 250.0) == 5


@needs_cpp
def test_voice_pipeline_prefers_cpp_when_available(monkeypatch) -> None:
    calls: list[int] = []
    original = native_bridge.cpp_audio_pipeline

    def spy(pcm, rate=48_000):
        calls.append(rate)
        return original(pcm, rate)

    monkeypatch.setattr(native_bridge, "cpp_audio_pipeline", spy)
    raw = _tone(48_000, 440.0, 0.1)
    out, peak = voice_stt._prepare_for_vosk(raw, 48_000)
    py_out, py_peak = voice_stt._prepare_for_vosk_python(raw, 48_000)
    assert calls == [48_000]
    assert peak == py_peak
    assert len(out) == len(py_out)


def test_voice_prepare_empty_and_invalid_pcm() -> None:
    out, peak = voice_stt._prepare_for_vosk(b"", 48_000)
    assert len(out) == 0 and peak == 0
    assert native_bridge.cpp_audio_pipeline(b"", 48_000) == (array.array("h"), 0)
    with pytest.raises(ValueError):
        native_bridge.cpp_audio_pipeline(b"\x01", 48_000)


# ── Python fallback ────────────────────────────────────────────────────────


def test_fallbacks_when_native_disabled(monkeypatch) -> None:
    monkeypatch.setenv("MAYA_DISABLE_NATIVE", "1")
    status = native_bridge.native_status()
    assert status["disabled"] is True
    assert status["python"]["active"] is True
    assert status["rust"]["active"] is False
    assert status["cpp"]["active"] is False

    expected = hashlib.pbkdf2_hmac("sha256", b"1234", b"salt", 2000).hex()
    assert native_bridge.pbkdf2_sha256("1234", "salt", 2000) == expected
    assert security._salted_hash("1234", "salt") == hashlib.pbkdf2_hmac(
        "sha256", b"1234", b"salt", 200_000
    ).hex()
    assert native_bridge.sha256_hex("abc") == hashlib.sha256(b"abc").hexdigest()
    assert native_bridge.hmac_sha256_hex("k", "d") == hmac.new(
        b"k", b"d", hashlib.sha256
    ).hexdigest()
    assert len(native_bridge.random_hex(8)) == 16

    sample = _tone(48_000, 440.0, 0.1)
    got, got_peak = voice_stt._prepare_for_vosk(sample, 48_000)
    want, want_peak = voice_stt._prepare_for_vosk_python(sample, 48_000)
    assert got == want and got_peak == want_peak

    with pytest.raises(native_bridge.NativeUnavailable):
        native_bridge.rust_pbkdf2_sha256("1234", "salt", 100, 32)
    with pytest.raises(native_bridge.NativeUnavailable):
        native_bridge.cpp_audio_pipeline(sample, 48_000)


def test_security_falls_back_when_native_raises(monkeypatch) -> None:
    def boom(*args, **kwargs):
        raise RuntimeError("native exploded")

    monkeypatch.setattr(native_bridge, "rust_pbkdf2_sha256", boom)
    expected = hashlib.pbkdf2_hmac("sha256", b"4321", b"salt", 200_000).hex()
    assert native_bridge.pbkdf2_sha256("4321", "salt") == expected
    assert security._salted_hash("4321", "salt") == expected

    monkeypatch.setattr(native_bridge, "pbkdf2_sha256", boom)
    assert security._salted_hash("4321", "salt") == expected


def test_native_status_reports_backends() -> None:
    status = native_bridge.native_status()
    assert set(status) >= {"disabled", "dir", "python", "rust", "cpp"}
    assert status["python"]["active"] is True
    assert status["python"]["version"]
    assert isinstance(status["dir"], str)
    if not native_bridge.is_disabled():
        if _rust_built():
            assert status["rust"]["active"] is True
            assert status["rust"]["version"] == native_bridge.RUST_VERSION
        if _cpp_built():
            assert status["cpp"]["active"] is True
            assert status["cpp"]["version"] == native_bridge.CPP_VERSION


def test_run_self_test_reports_native_results() -> None:
    result = native_bridge.run_self_test()
    assert isinstance(result["summary"], str) and result["summary"]
    assert result["ok"] is True
    if not native_bridge.is_disabled():
        if _rust_built():
            assert result["rust"]["available"] is True
            assert result["rust"]["passed"] is True
            assert result["rust"]["ms"] is not None
        if _cpp_built():
            assert result["cpp"]["available"] is True
            assert result["cpp"]["passed"] is True
            assert result["cpp"]["max_diff"] is not None
            assert result["cpp"]["max_diff"] <= 2
            assert result["cpp"]["speedup"] is not None
            assert result["cpp"]["speedup"] > 0
    if _rust_built() and _cpp_built():
        assert "All native cores passed" in result["summary"]


@pytest.mark.skipif(_rust_built() or _cpp_built(), reason="native modules are built")
def test_run_self_test_fallback_summary() -> None:
    result = native_bridge.run_self_test()
    assert result["ok"] is True
    assert "fallback" in result["summary"].lower()


# ── Settings card, CLI and QSS ─────────────────────────────────────────────


def test_settings_native_core_card_and_self_test(qtbot, tmp_path: Path) -> None:
    page, _repo = _page(qtbot, tmp_path)
    assert set(page._native_badges) == {"python", "rust", "cpp"}
    assert page._native_badges["python"].text() == "Active"
    assert page._native_badges["python"].property("state") == "ok"
    if not native_bridge.is_disabled():
        if _rust_built():
            assert page._native_badges["rust"].text() == "Active"
        if _cpp_built():
            assert page._native_badges["cpp"].text() == "Active"
    assert len(page._section_cards["general"]) >= 3

    page._search_input.setText("native core")
    assert "general" in page._visible_sections()
    assert "engine" not in page._visible_sections()
    page._search_input.clear()

    page._native_test_btn.click()
    qtbot.waitUntil(lambda: page._native_test_btn.isEnabled(), timeout=10_000)
    text = page._native_msg.text().lower()
    assert text
    assert page._native_msg.property("state") in {"ok", "warn", "error"}
    if _rust_built() and _cpp_built():
        assert "passed" in text
        assert page._native_msg.property("state") == "ok"
    elif not _rust_built() and not _cpp_built():
        assert "fallback" in text

    page._native_refresh_btn.click()
    assert set(page._native_badges) == {"python", "rust", "cpp"}


def test_cli_native_status_flag(capsys) -> None:
    from app import main as app_main

    args = app_main.parse_args(["--native-status"])
    assert args.native_status is True
    rc = app_main._print_native_status()
    out = capsys.readouterr().out
    assert rc == 0
    assert "Python:" in out
    assert "Rust core:" in out
    assert "C++ audio core:" in out


def test_native_core_theme_qss() -> None:
    for palette in (DARK, LIGHT):
        qss = build_qss(palette)
        assert "QFrame#settingsNativeRow" in qss
        assert 'QLabel#settingsNativeBadge[state="ok"]' in qss
        assert 'QLabel#settingsNativeBadge[state="warn"]' in qss
        assert 'QLabel#settingsNativeBadge[state="error"]' in qss
