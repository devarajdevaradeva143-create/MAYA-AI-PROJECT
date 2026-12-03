"""Locate and load the ``MAYA AI/Engine`` package.

``MAYA AI`` contains a space, so it is not a normal importable package path.
This follows the same pattern as ``custom/intelligence_bridge.py``: find the
folder, add its parent to ``sys.path``, then import ``Engine`` lazily. If the
package is missing (stripped install / old frozen build), callers fall back to
the classic direct-HTTP engine behaviour.
"""

from __future__ import annotations

import importlib
import logging
import os
import sys
import threading
from pathlib import Path
from typing import Any

from ..config import PROJECT_ROOT

logger = logging.getLogger("maya.engine")

_LOCK = threading.RLock()
_MANAGER: Any | None = None
_ENGINE_ROOT: Path | None = None


def _candidate_roots() -> list[Path]:
    roots: list[Path] = []
    env = os.environ.get("MAYA_ENGINE_ROOT", "").strip()
    if env:
        roots.append(Path(env).expanduser())
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        roots.append(Path(meipass) / "MAYA AI")
        roots.append(Path(meipass))
    roots.append(PROJECT_ROOT / "MAYA AI")
    roots.append(PROJECT_ROOT)
    try:
        roots.append(Path(__file__).resolve().parents[3] / "MAYA AI")
    except IndexError:
        pass
    return roots


def _find_engine_root() -> Path | None:
    for root in _candidate_roots():
        if (root / "Engine" / "manager.py").is_file():
            return root
        if (root / "manager.py").is_file() and (root / "backends").is_dir():
            return root.parent
    return None


def engine_root() -> Path | None:
    global _ENGINE_ROOT
    if _ENGINE_ROOT is None or not _ENGINE_ROOT.is_dir():
        _ENGINE_ROOT = _find_engine_root()
    return _ENGINE_ROOT


def available() -> bool:
    return engine_root() is not None


def get_manager(settings: dict[str, Any] | None = None, *, force: bool = False) -> Any | None:
    """Return a cached ``EngineManager`` or ``None`` when the package is absent."""
    global _MANAGER
    with _LOCK:
        if _MANAGER is not None and not force:
            return _MANAGER
        root = engine_root()
        if root is None:
            logger.debug("Engine package not found")
            return None
        root_str = str(root)
        if root_str not in sys.path:
            sys.path.insert(0, root_str)
        try:
            module = importlib.import_module("Engine.manager")
            _MANAGER = module.EngineManager(settings)
        except Exception as exc:  # pragma: no cover - defensive
            logger.warning("Could not load Engine package: %s", exc)
            return None
        return _MANAGER


def reset() -> None:
    """Testing helper: forget the cached manager and root."""
    global _MANAGER, _ENGINE_ROOT
    with _LOCK:
        _MANAGER = None
        _ENGINE_ROOT = None


__all__ = ["available", "engine_root", "get_manager", "reset"]
