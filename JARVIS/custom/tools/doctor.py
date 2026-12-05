"""``maya doctor`` — one-shot health check for a Maya install.

Every check is read-only. Nothing is downloaded, installed or started.
Statuses:

* ``ok``   — usable
* ``warn`` — optional piece missing or a degraded fallback is active
* ``fail`` — a required piece is missing; the CLI exits non-zero

The engine probe is a short HTTP call to Lemonade (2 s). Pass
``health={...}`` to skip the network call (tests, offline debugging).
"""

from __future__ import annotations

import importlib.util
import shutil
import sys
from pathlib import Path

from ..config import MAYA_AI_CONFIG, PROJECT_ROOT, load_settings
from . import audit, jsonlog

MIN_FREE_GB = 2.0
_REQUIRED_MODULES = ("click", "yaml", "httpx", "psutil")
_OPTIONAL_MODULES = (
    ("vosk", "English STT"),
    ("piper", "Piper TTS"),
    ("faster_whisper", "Tamil STT"),
    ("aiortc", "P2P WebRTC"),
    ("model2vec", "semantic RAG"),
)


def _add(checks: list[dict], name: str, status: str, detail: str) -> None:
    checks.append({"name": name, "status": status, "detail": detail})


def _module_available(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


def _http_health(timeout: float = 2.0) -> dict | None:
    """Fetch Lemonade health; ``None`` when unreachable."""
    try:
        import httpx

        response = httpx.get("http://localhost:13305/api/v1/health", timeout=timeout)
        if response.status_code >= 400:
            return None
        data = response.json()
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def _dir_status(path: Path, required: bool) -> str:
    if path.is_dir():
        return "ok"
    return "fail" if required else "warn"


def run_checks(health: dict | None = None, check_network: bool = True) -> list[dict]:
    """Run every check and return ``[{name, status, detail}, ...]``."""
    checks: list[dict] = []

    # 1. config
    if MAYA_AI_CONFIG.is_file():
        try:
            settings = load_settings()
            ok = isinstance(settings, dict) and bool(settings)
            _add(checks, "config", "ok" if ok else "warn",
                 f"{MAYA_AI_CONFIG} ({len(settings or {})} keys)")
        except Exception as exc:  # pragma: no cover - defensive
            _add(checks, "config", "fail", f"cannot parse settings: {exc}")
            settings = {}
    else:
        _add(checks, "config", "fail", f"missing {MAYA_AI_CONFIG}")
        settings = {}

    # 2. project folders
    for label, relative, required in (
        ("memory (offline)", "MAYA AI/memory/offline", True),
        ("voice models", "MAYA AI/voice", False),
        ("model cache", "MAYA AI/Model", False),
    ):
        path = PROJECT_ROOT / relative
        _add(checks, label, _dir_status(path, required), str(path))

    # 3. required Python packages
    missing = [name for name in _REQUIRED_MODULES if not _module_available(name)]
    _add(
        checks,
        "python packages",
        "ok" if not missing else "fail",
        f"Python {sys.version.split()[0]}" + (f"; missing: {', '.join(missing)}" if missing else ""),
    )

    # 4. optional voice/P2P extras
    absent = [f"{name} ({label})" for name, label in _OPTIONAL_MODULES if not _module_available(name)]
    _add(
        checks,
        "optional extras",
        "ok" if not absent else "warn",
        "all installed" if not absent else "missing: " + ", ".join(absent),
    )

    # 5. engine (Lemonade)
    if check_network and health is None:
        health = _http_health()
    if health is None:
        _add(checks, "engine", "warn", "Lemonade not reachable on localhost:13305")
    else:
        loaded = health.get("all_models_loaded") or []
        first = loaded[0] if loaded else {}
        model = first.get("model_name") or health.get("model") or "?"
        device = first.get("device") or health.get("device") or "?"
        ready = str(health.get("status", "")).lower() == "ok"
        _add(
            checks,
            "engine",
            "ok" if ready else "warn",
            f"status={health.get('status')} model={model} device={device}",
        )

    # 6. voice assets
    tamil = PROJECT_ROOT / "MAYA AI" / "voice" / "tamil"
    english = PROJECT_ROOT / "MAYA AI" / "voice" / "english"
    has_tamil = any(tamil.glob("*.onnx")) if tamil.is_dir() else False
    has_english = any(english.glob("*.onnx")) if english.is_dir() else False
    _add(
        checks,
        "TTS voices",
        "ok" if (has_tamil and has_english) else "warn",
        f"tamil={'yes' if has_tamil else 'no'} english={'yes' if has_english else 'no'}",
    )

    whisper_root = PROJECT_ROOT / "MAYA AI" / "Model" / "whisper"
    whisper_ok = whisper_root.is_dir() and any(whisper_root.rglob("model.bin"))
    vosk_root = PROJECT_ROOT / "MAYA AI" / "Model" / "models"
    vosk_ok = (vosk_root / "vosk-en").is_dir()
    _add(
        checks,
        "STT models",
        "ok" if (whisper_ok and vosk_ok) else "warn",
        f"whisper={'yes' if whisper_ok else 'no'} vosk-en={'yes' if vosk_ok else 'no'}",
    )

    # 7. security
    try:
        from .security import security as security_manager

        st = security_manager.status()
        _add(
            checks,
            "security",
            "ok",
            f"pin={'set' if st['pin_set'] else 'not set'}"
            f" session_locked={st['session_locked']}"
            f" alerts={st['unauthorized_alerts']}",
        )
    except Exception as exc:  # pragma: no cover - defensive
        _add(checks, "security", "warn", f"could not read status: {exc}")

    # 8. logs
    audit_parent = audit.audit_path().parent
    log_parent = jsonlog.log_path().parent
    audit_ok = audit_parent.is_dir() or audit_parent.parent.is_dir()
    log_ok = log_parent.is_dir() or log_parent.parent.is_dir()
    _add(checks, "audit log", "ok" if audit_ok else "warn", str(audit.audit_path()))
    _add(checks, "structured log", "ok" if log_ok else "warn", str(jsonlog.log_path()))

    # 9. disk
    try:
        free_gb = shutil.disk_usage(str(PROJECT_ROOT)).free / (1024 ** 3)
        _add(
            checks,
            "disk space",
            "ok" if free_gb >= MIN_FREE_GB else "warn",
            f"{free_gb:.1f} GB free",
        )
    except OSError as exc:  # pragma: no cover - defensive
        _add(checks, "disk space", "warn", f"unknown ({exc})")

    return checks


def summary(checks: list[dict]) -> dict[str, int]:
    counts = {"ok": 0, "warn": 0, "fail": 0}
    for check in checks:
        counts[check["status"]] = counts.get(check["status"], 0) + 1
    return counts
