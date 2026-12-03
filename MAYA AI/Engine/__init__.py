"""Maya AI local engine package.

Public API::

    from Engine import EngineManager, detect_hardware

The package is located by ``JARVIS/custom/engine/backend_manager.py`` so the
``MAYA AI`` folder (which contains a space) is never imported as a normal
package path.
"""

from __future__ import annotations

from .hardware import detect_hardware
from .lemonade import LemonadeClient, LemonadeError, find_lemonade
from .manager import EngineManager
from .models import (
    BACKEND_ORDER,
    BackendAvailability,
    BackendProfile,
    EngineStatus,
    HardwareInfo,
)

__all__ = [
    "BACKEND_ORDER",
    "BackendAvailability",
    "BackendProfile",
    "EngineManager",
    "EngineStatus",
    "HardwareInfo",
    "LemonadeClient",
    "LemonadeError",
    "detect_hardware",
    "find_lemonade",
]
