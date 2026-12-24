r"""Maya persona loader.

Loads persona .md files from MAYA AI\persona\ as system prompts for Maya.
All Maya code lives in custom\ (OpenJarvis is read-only).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from ..config import PROJECT_ROOT

# custom/persona/loader.py -> MAYA AI PROJECT\MAYA AI\persona\
# matches AGENTS.md rule: config/persona from ..\..\..\MAYA AI\
#
# Packaged (PyInstaller) builds keep this module inside the bundle, so the
# `__file__` anchor lands under dist\mayaai\_internal instead of the project
# tree. `custom.config.PROJECT_ROOT` already resolves via MAYA_AI_HOME or the
# exe location, so check that first and keep the bundled persona folder as a
# fallback for machines without the project tree.
_LEGACY_PERSONA_DIR = Path(__file__).resolve().parents[3] / "MAYA AI" / "persona"

# Mapping of persona name -> filename
PERSONA_FILES = {
    "girlfriend": "girlfriend.md",
    "english_teacher": "english-teacher.md",
}


def _candidate_persona_dirs() -> list[Path]:
    r"""Every plausible `MAYA AI\persona` folder, most specific first."""
    candidates: list[Path] = []

    def add(path: Path | str | None) -> None:
        if not path:
            return
        resolved = Path(path).expanduser()
        if resolved not in candidates:
            candidates.append(resolved)

    home = os.environ.get("MAYA_AI_HOME", "").strip()
    if home:
        add(Path(home) / "persona")
    add(PROJECT_ROOT / "MAYA AI" / "persona")
    add(_LEGACY_PERSONA_DIR)
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        add(Path(meipass) / "MAYA AI" / "persona")
    executable = getattr(sys, "executable", "") or ""
    if executable:
        exe_dir = Path(executable).resolve().parent
        add(exe_dir / "MAYA AI" / "persona")
        add(exe_dir / "_internal" / "MAYA AI" / "persona")
    return candidates


def _resolve_persona_dir() -> Path:
    candidates = _candidate_persona_dirs()
    for folder in candidates:
        if (folder / PERSONA_FILES["girlfriend"]).is_file():
            return folder
    return candidates[0]


PERSONA_DIR = _resolve_persona_dir()


def list_personas() -> list[str]:
    """Return list of available persona names."""
    return list(PERSONA_FILES.keys())


def _find_persona_file(name: str) -> Path | None:
    filename = PERSONA_FILES.get(name)
    if filename is None:
        return None
    for folder in _candidate_persona_dirs():
        candidate = folder / filename
        if candidate.is_file():
            return candidate
    return None


def load_persona(name: str) -> str:
    """Load a persona .md file and return its full content as a string.

    Args:
        name: Persona name ("girlfriend" or "english_teacher").

    Returns:
        Full file content as string (system prompt for Maya),
        or empty string if the persona/file is not found.
    """
    filename = PERSONA_FILES.get(name)
    if filename is None:
        print(f"[persona] Warning: unknown persona '{name}'")
        return ""

    persona_path = _find_persona_file(name)
    if persona_path is None:
        print(
            f"[persona] Warning: persona file not found: "
            f"{PERSONA_DIR / filename}"
        )
        return ""

    try:
        return persona_path.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"[persona] Warning: failed to read '{persona_path}': {exc}")
        return ""
