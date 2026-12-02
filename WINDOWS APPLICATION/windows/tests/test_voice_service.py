"""Voice adapter TTS fallback tests."""

from __future__ import annotations

import wave
from pathlib import Path

from app.services import voice_service
from app.services.voice_service import VoiceAdapter


def _write_wav(path: Path) -> None:
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        wf.writeframes(b"\x00\x00" * 160)


def test_kuyil_failure_falls_back_to_piper(monkeypatch) -> None:
    """A broken optional Kuyil install must not mute Maya completely."""
    adapter = VoiceAdapter()
    kuyil = voice_service.voice_tools.tts_kuyil
    piper = voice_service.voice_tools.tts_english

    monkeypatch.setattr(kuyil, "is_available", lambda: True)
    monkeypatch.setattr(
        kuyil,
        "synthesize_wav",
        lambda text, target: "Kuyil load failed: broken scipy",
    )
    monkeypatch.setattr(piper, "is_available", lambda: True)

    def fake_piper(text: str, target: str | Path) -> str:
        _write_wav(Path(target))
        return ""

    monkeypatch.setattr(piper, "synthesize_wav", fake_piper)

    out = adapter.synthesize_wav("hello da", engine="kuyil", lang="en")

    assert out.is_file()
    assert out.stat().st_size > 44
    out.unlink(missing_ok=True)
