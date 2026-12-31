"""Optional offline language detection backed by ``lipi-lid``.

``lipi-lid`` is a small (~9.5 MB), MIT-licensed, NumPy-only classifier for 22
Indian languages + English, including romanised code-mixed text (Tanglish,
Hinglish, ...). It runs fully offline on CPU — no API keys, no network.

Maya treats it as an optional enhancement: when the package is missing or
fails to load, :func:`classify` returns ``None`` and callers keep using their
built-in keyword heuristics. Nothing is ever sent off the machine.
"""

from __future__ import annotations

import threading
from typing import Any

_LOCK = threading.Lock()
_DETECTOR: Any = None
_LOAD_TRIED = False


def _get_detector() -> Any:
    """Load the bundled ``lipi-lid`` model once (thread-safe, lazy)."""
    global _DETECTOR, _LOAD_TRIED
    if _LOAD_TRIED:
        return _DETECTOR
    with _LOCK:
        if _LOAD_TRIED:
            return _DETECTOR
        try:
            from lipi import Lipi  # type: ignore[import-not-found]

            _DETECTOR = Lipi.load()
        except Exception:
            _DETECTOR = None
        _LOAD_TRIED = True
    return _DETECTOR


def reset_detector() -> None:
    """Forget the cached detector (used by tests to exercise fallbacks)."""
    global _DETECTOR, _LOAD_TRIED
    with _LOCK:
        _DETECTOR = None
        _LOAD_TRIED = False


def is_available() -> bool:
    """True when the optional offline ``lipi-lid`` model is usable."""
    return _get_detector() is not None


def classify(text: str) -> dict[str, Any] | None:
    """Classify ``text`` offline; return ``None`` when lipi is unavailable.

    Returned keys: ``language`` (ISO 639-1), ``language_name``,
    ``writing_style`` (``english`` | ``romanized`` | ``native`` | ``unknown``),
    ``confidence`` (0.0-1.0), ``script``, ``code_mixed``, ``is_uncertain`` and
    ``languages_detected``.
    """
    if not isinstance(text, str) or not text.strip():
        return None
    detector = _get_detector()
    if detector is None:
        return None
    try:
        result = detector.detect_detailed(text)
    except Exception:
        return None
    return {
        "language": str(getattr(result, "language", "") or "").lower(),
        "language_name": str(getattr(result, "language_name", "") or ""),
        "writing_style": str(getattr(result, "writing_style", "") or "").lower(),
        "confidence": float(getattr(result, "confidence", 0.0) or 0.0),
        "script": str(getattr(result, "script", "") or ""),
        "code_mixed": bool(getattr(result, "code_mixed", False)),
        "is_uncertain": bool(getattr(result, "is_uncertain", False)),
        "languages_detected": list(getattr(result, "languages_detected", []) or []),
    }
