"""Tests for the optional lipi-lid offline language-detection assist."""

from __future__ import annotations

import pytest

from custom.tools import lipi_detect
from custom.tools.language import detect_language


def test_lipi_detect_classify_tanglish() -> None:
    pytest.importorskip("lipi")

    result = lipi_detect.classify("Kadai la palam vaanganum")

    assert result is not None
    assert result["language"] == "ta"
    assert result["writing_style"] == "romanized"
    assert result["confidence"] >= 0.6
    assert result["is_uncertain"] is False


def test_lipi_detect_classify_handles_empty_and_non_text() -> None:
    assert lipi_detect.classify("") is None
    assert lipi_detect.classify("   ") is None
    assert lipi_detect.classify(None) is None  # type: ignore[arg-type]


def test_detect_language_tanglish_via_lipi() -> None:
    pytest.importorskip("lipi")

    # No words from the keyword hint list — lipi carries these.
    assert detect_language("Kadai la palam vaanganum")["primary"] == "tanglish"
    assert detect_language("Puthu phone vaangalaam")["primary"] == "tanglish"
    long_mixed = (
        "I went to office today and it was a very long meeting with my "
        "manager, romba tired ah irukku"
    )
    assert detect_language(long_mixed)["primary"] == "tanglish"


def test_detect_language_english_via_lipi() -> None:
    pytest.importorskip("lipi")

    result = detect_language("Can you please help me with this task?")
    assert result["primary"] == "english"
    assert result["name"] == "english"


def test_detect_language_short_tanglish_not_misread_as_hinglish() -> None:
    """Short Tamil words hinted in the word list stay Tanglish."""
    assert detect_language("Saptiya?")["primary"] == "tanglish"
    assert (
        detect_language("En peru Deva. Naan Python learn panren.")["primary"]
        == "tanglish"
    )


def test_detect_language_hinglish_high_confidence() -> None:
    pytest.importorskip("lipi")

    assert detect_language("Mujhe chai chahiye")["primary"] == "hinglish"


def test_detect_language_still_works_without_lipi(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(lipi_detect, "classify", lambda text: None)

    assert detect_language("Vanakkam da, epdi irukku?")["primary"] == "tanglish"
    assert detect_language("Hello, how are you today?")["primary"] == "english"
    assert detect_language("காலை வணக்கம்")["primary"] == "tamil"


def test_detect_language_survives_classifier_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def boom(text: str):
        raise RuntimeError("model corrupted")

    monkeypatch.setattr(lipi_detect, "classify", boom)

    assert detect_language("Vanakkam da, epdi irukku?")["primary"] == "tanglish"
    assert detect_language("Hello, how are you today?")["primary"] == "english"
