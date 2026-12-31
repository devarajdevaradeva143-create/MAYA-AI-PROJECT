"""Tests for chat-tuned language detection and response directives."""

import pytest


@pytest.mark.parametrize(
    "text,expected",
    [
        ("Hi Maya, how are you?", "english"),
        ("Explain in one line why the sky is blue.", "english"),
        ("I feel tired today.", "english"),
        ("En peru Deva. Naan Python learn panren.", "tanglish"),
        ("Ippo time enna?", "tanglish"),
        ("Notepad open pannu.", "tanglish"),
        ("hi da", "tanglish"),
        ("summa tha iruka,maya", "tanglish"),
        ("enaku bore adikuthu, enna panalaam", "tanglish"),
        ("thanks machan", "tanglish"),
        ("Semma scene", "tanglish"),
        ("Saptiya?", "tanglish"),
        ("how are you", "english"),
        ("நான் நலமாக இருக்கிறேன்", "tamil"),
        ("நீ யார்?", "tamil"),
        # Tanglish missed by the keyword list — caught by the offline
        # lipi-lid classifier when it is installed.
        ("Kadai la palam vaanganum", "tanglish"),
        ("Puthu phone vaangalaam", "tanglish"),
        (
            (
                "I went to office today and it was a very long meeting with my "
                "manager, romba tired ah irukku"
            ),
            "tanglish",
        ),
    ],
)
def test_detect_language(text, expected):
    from maya_intelligence.language import detect_language

    assert detect_language(text) == expected


def test_detect_language_without_lipi_still_uses_heuristics(monkeypatch):
    """When lipi-lid is missing or disabled the word-list path still works."""
    from maya_intelligence import language

    monkeypatch.setattr(language, "_lipi_detect", None)
    assert language.detect_language("En peru Deva. Naan Python learn panren.") == "tanglish"
    assert language.detect_language("Hi Maya, how are you?") == "english"


def test_detect_language_ignores_low_confidence_lipi(monkeypatch):
    """Uncertain/weak classifier results never force a Tanglish reply."""
    from maya_intelligence import language

    class WeakDetector:
        @staticmethod
        def classify(text):
            return {
                "language": "ta",
                "writing_style": "romanized",
                "confidence": 0.20,
                "is_uncertain": True,
                "code_mixed": False,
                "languages_detected": ["ta"],
            }

    monkeypatch.setattr(language, "_lipi_detect", WeakDetector)
    assert language.detect_language("Hello there, how are you?") == "english"


def test_english_directive_forbids_tamil():
    from maya_intelligence.language import language_directive

    directive = language_directive("english")
    assert "ONLY in English" in directive
    assert "Tamil script" in directive


def test_tanglish_directive_keeps_technical_words():
    from maya_intelligence.language import language_directive

    directive = language_directive("tanglish")
    assert "Tanglish" in directive
    assert "Tamil script" in directive
    assert "Roman-script" in directive
    assert "Tamil words in Tamil script" not in directive
    assert "emoji" in directive.lower()


def test_tamil_directive_requires_tamil_script():
    from maya_intelligence.language import language_directive

    directive = language_directive("tamil")
    assert "Tamil script" in directive


def test_default_persona_pins_roman_tanglish():
    from maya_intelligence.config import load_persona
    from maya_intelligence.language import infer_reply_language

    persona = load_persona()
    assert "Roman-script Tanglish" in persona
    assert "Tamil words in Tamil script" not in persona
    assert "No emoji" in persona
    assert infer_reply_language(persona) == "tanglish"
    assert infer_reply_language("You are a helpful assistant.") is None


def test_language_adapter_normalises_jarvis_dict():
    """The JARVIS tool returns a dict-like object; the adapter must return str."""
    from maya_intelligence.adapters.language import LanguageAdapter

    adapter = LanguageAdapter()
    assert adapter.detect("Hi Maya, how are you?") == "english"
    assert adapter.get_response_language("Ippo time enna?") == "tanglish"
