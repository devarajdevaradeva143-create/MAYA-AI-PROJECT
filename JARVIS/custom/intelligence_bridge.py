"""Bridge the laptop CLI to the MAYA INTELLIGENCE orchestrator.

The intelligence package may be missing in a stripped install, so everything
here is lazy and defensive: :attr:`IntelligenceBridge.available` is ``False``
when the package cannot load, and the CLI keeps working with the classic
engine chat.

Nothing in ``custom/`` imports this module at startup — only the ``chat`` and
``ask`` commands do, so command startup stays fast.
"""

from __future__ import annotations

import sys
import os
from pathlib import Path
from typing import Any, Callable

from .config import PROJECT_ROOT

#: Candidate locations for the MAYA INTELLIGENCE package.
def _candidate_intel_roots() -> list[Path]:
    candidates: list[Path] = []
    # Frozen (PyInstaller): bundled under _MEIPASS
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.append(Path(meipass) / "MAYA INTELLIGENCE")
    # Dev / project root
    candidates.append(PROJECT_ROOT / "MAYA INTELLIGENCE")
    # Next to the executable / app root
    try:
        exe_dir = Path(sys.executable).resolve().parent
        candidates.append(exe_dir / "MAYA INTELLIGENCE")
    except Exception:
        pass
    # Environment override
    env = os.environ.get("MAYA_INTEL_ROOT", "").strip()
    if env:
        candidates.append(Path(env).expanduser())
    # Deduplicate
    seen: set[str] = set()
    unique: list[Path] = []
    for c in candidates:
        key = str(c)
        if key not in seen:
            seen.add(key)
            unique.append(c)
    return unique


def _find_intel_root() -> Path:
    for c in _candidate_intel_roots():
        if (c / "maya_intelligence" / "orchestrator.py").is_file():
            return c
    # Fall back to first candidate
    return _candidate_intel_roots()[0]


_INTEL_ROOT = _find_intel_root()

#: Appended to laptop personas (girlfriend / english_teacher) so the smart
#: layer's accuracy and language rules still apply.
OPERATING_RULES = """## Operating Rules (strict)
1. You are Maya (assistant). The user is Deva — never address the user as Maya.
2. Follow the persona's language rules. Maya chat is Roman-script Tanglish only
   (Tamil words in Latin letters, English/technical words in English), even when
   the user types English ("hii", "thanks", "how are you"). Never use Tamil
   script or Unicode for Tanglish. Do not reply in pure English.
3. Answer first, explain after. Keep simple answers to 1-4 sentences.
4. Be accurate. Never guess a calculation, date, or fact. If unsure, say so.
5. Plain text only: no LaTeX, no $...$ math, no markdown tables unless asked.
6. Never invent memories. Only use facts given in the context.
7. Never claim an action succeeded unless the tool result confirms it.
8. Do not repeat the user's question back to them.
9. Do not pad answers with filler or repeated offers of help.
10. No emoji, smileys, or emoticons."""


def _inferred_reply_language(prompt: str) -> str | None:
    """Tanglish-only personas (Maya's girlfriend prompt) pin the reply language."""
    lowered = (prompt or "").lower()
    if (
        "tanglish only" in lowered
        or "tanglish-la mattum" in lowered
        or "roman-script tanglish" in lowered
    ):
        return "tanglish"
    return None


def _ask_confirmation(message: str) -> bool:
    """Ask the user before important actions; default to No on any error."""
    try:
        import click

        return bool(click.confirm(message, default=False))
    except Exception:
        return False


class IntelligenceBridge:
    """Thin wrapper around :class:`maya_intelligence.orchestrator.Orchestrator`."""

    def __init__(self, confirm_fn: Callable[[str], bool] | None = None):
        self._confirm_fn = confirm_fn or _ask_confirmation
        self._orchestrator: Any | None = None
        self._persona_prompt: str = ""
        self._persona_language: str | None = None
        self._init_error: str = ""

    # ── Lifecycle ────────────────────────────────────────────────────
    def _ensure(self):
        """Create the orchestrator on first use."""
        if self._orchestrator is not None:
            return self._orchestrator
        if self._init_error:
            raise RuntimeError(self._init_error)

        try:
            if str(_INTEL_ROOT) not in sys.path:
                sys.path.insert(0, str(_INTEL_ROOT))

            from maya_intelligence.orchestrator import Orchestrator

            persona = None
            if self._persona_prompt:
                persona = f"{self._persona_prompt}\n\n{OPERATING_RULES}"
            self._orchestrator = Orchestrator(
                confirm_fn=self._confirm_fn,
                persona=persona,
                reply_language=self._persona_language,
            )
            return self._orchestrator
        except Exception as exc:  # pragma: no cover - depends on install
            self._init_error = f"{type(exc).__name__}: {exc}"
            raise

    @property
    def available(self) -> bool:
        """True when the intelligence layer can be loaded."""
        try:
            self._ensure()
            return True
        except Exception:
            return False

    @property
    def init_error(self) -> str:
        """Human-readable load error (empty when everything is fine)."""
        return self._init_error

    def close(self) -> None:
        """Release the engine connection and memory store."""
        if self._orchestrator is not None:
            try:
                self._orchestrator.close()
            except Exception:
                pass
            self._orchestrator = None

    # ── Chat ─────────────────────────────────────────────────────────
    def chat(self, text: str) -> str:
        """Send one message and return Maya's reply."""
        if not text or not text.strip():
            return ""
        try:
            orchestrator = self._ensure()
            return orchestrator.process(text).response
        except Exception as exc:
            return f"[engine error] Maya intelligence unavailable: {exc}"

    def clear(self) -> None:
        """Clear conversation history (persistent memory is kept)."""
        if self._orchestrator is not None:
            self._orchestrator.clear_history()

    def set_persona(self, prompt: str | None, language: str | None = None) -> None:
        """Set the laptop persona prompt (girlfriend / english_teacher).

        ``language`` pins the reply language (``"tanglish"`` for Maya); when it
        is omitted the persona prompt decides (girlfriend -> Tanglish).
        """
        prompt = (prompt or "").strip()
        if not prompt:
            return
        self._persona_prompt = prompt
        self._persona_language = language or _inferred_reply_language(prompt)
        if self._orchestrator is not None:
            self._orchestrator.set_persona(f"{prompt}\n\n{OPERATING_RULES}")
            self._orchestrator.set_reply_language(self._persona_language)

    def memory_stats(self) -> dict[str, Any]:
        """Return memory statistics for ``/memory`` style commands."""
        if self._orchestrator is None:
            return {}
        try:
            return self._orchestrator.get_memory_stats()
        except Exception:
            return {}


class IntelligentEngineAdapter:
    """EnginePort-shaped wrapper around an IntelligenceBridge.

    Lets the phone server (and any other EnginePort consumer) use the smart
    layer without changing its call sites: ``chat(messages)`` pulls the last
    user message, runs it through the bridge, and returns the reply.
    """

    def __init__(self, bridge: "IntelligenceBridge", fallback_engine: Any = None):
        self._bridge = bridge
        self._fallback = fallback_engine

    @property
    def model(self) -> str:
        if self._fallback is not None:
            return str(getattr(self._fallback, "model", "qwen3-5-2b-FLM"))
        return "maya-intelligence"

    @property
    def engine_name(self) -> str:
        return "maya-intelligence"

    def health(self) -> dict[str, Any]:
        if self._fallback is not None:
            try:
                return self._fallback.health()
            except Exception:
                pass
        return {"ok": self._bridge.available}

    def chat(self, messages: list[dict[str, str]]) -> str:
        text = ""
        persona_prompt = ""
        for message in messages or []:
            if message.get("role") == "system":
                persona_prompt = str(message.get("content", ""))
        for message in reversed(messages or []):
            if message.get("role") == "user":
                text = str(message.get("content", ""))
                break
        if not text.strip():
            return ""
        if persona_prompt.strip():
            try:
                self._bridge.set_persona(persona_prompt)
            except Exception:
                pass
        try:
            return self._bridge.chat(text)
        except Exception:
            if self._fallback is not None:
                return self._fallback.chat(messages)
            raise

    def chat_stream(self, messages: list[dict[str, str]]):
        reply = self.chat(messages)
        if reply:
            yield reply
