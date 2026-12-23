"""CPU / GPU / NPU backend selection for the Maya AI engine.

The manager is the only place that unloads and loads models. It resolves the
requested hardware against Lemonade's installed backends and downloaded models,
verifies the loaded model, and performs at most one local fallback step. It
never downloads or installs anything automatically.
"""

from __future__ import annotations

import logging
import threading
import time
from dataclasses import replace
from typing import Any

from .backends import BACKENDS, Backend
from .hardware import detect_hardware
from .lemonade import (
    LemonadeClient,
    LemonadeError,
    _matches,
    _version_from_message,
    missing_backend_message,
    missing_model_message,
)
from .models import (
    BACKEND_ORDER,
    DEFAULT_CTX_SIZE,
    DEFAULT_GGUF_MODEL,
    DEFAULT_HOST,
    DEFAULT_NPU_MODEL,
    ERR_BACKEND_MISSING,
    ERR_BUSY,
    ERR_ENGINE_UNAVAILABLE,
    ERR_LOAD_FAILED,
    ERR_MODEL_MISSING,
    ERR_SERVER_DOWN,
    ERR_UNKNOWN_BACKEND,
    BackendAvailability,
    BackendProfile,
    EngineStatus,
)

logger = logging.getLogger("maya.engine")


class EngineManager:
    """Resolve, load, verify, and report the local inference backend."""

    def __init__(
        self,
        settings: dict[str, Any] | None = None,
        *,
        client: LemonadeClient | None = None,
    ) -> None:
        if settings is None:
            try:
                from custom.config import load_settings

                settings = load_settings()
            except Exception:  # pragma: no cover - config is optional for tests
                settings = {}
        self.settings: dict[str, Any] = settings if isinstance(settings, dict) else {}
        engine_cfg = self.settings.get("engine", {})
        if not isinstance(engine_cfg, dict):
            engine_cfg = {}

        self.host = str(engine_cfg.get("host", DEFAULT_HOST) or DEFAULT_HOST).rstrip("/")
        self.requested = str(
            engine_cfg.get("hardware", self.settings.get("hardware", "auto")) or "auto"
        ).strip().lower()
        self.backend_control = bool(engine_cfg.get("backend_control", True))
        self.ctx_size = int(engine_cfg.get("ctx_size", DEFAULT_CTX_SIZE) or DEFAULT_CTX_SIZE)
        self.model = str(engine_cfg.get("model", DEFAULT_GGUF_MODEL) or DEFAULT_GGUF_MODEL).strip()
        self.npu_model = str(
            engine_cfg.get("npu_model", DEFAULT_NPU_MODEL) or DEFAULT_NPU_MODEL
        ).strip()
        self.load_timeout = float(engine_cfg.get("load_timeout", 300))
        self.verify_timeout = float(engine_cfg.get("verify_timeout", 240))
        self.cache_ttl = float(engine_cfg.get("health_cache_seconds", 30))

        self.client = client or LemonadeClient(host=self.host)
        self._lock = threading.RLock()
        self._cache: tuple[float, EngineStatus] | None = None
        self._status_cache: tuple[float, str, EngineStatus] | None = None
        self._last_status: EngineStatus | None = None
        self._backends = self._build_backends()

    # ── Configuration ──────────────────────────────────────────────
    def _build_backends(self) -> dict[str, Backend]:
        gguf_model = self.model
        if not gguf_model.lower().endswith(("-gguf", ".gguf")):
            gguf_model = DEFAULT_GGUF_MODEL
        npu_model = self.model if self.model.lower().endswith("-flm") else self.npu_model

        result: dict[str, Backend] = {}
        for backend in BACKENDS:
            profile = backend.profile
            if profile.name == "npu":
                profile = replace(profile, model=npu_model, ctx_size=self.ctx_size)
            else:
                profile = replace(profile, model=gguf_model, ctx_size=self.ctx_size)
            result[profile.name] = replace(backend, profile=profile)
        return result

    @property
    def profiles(self) -> dict[str, BackendProfile]:
        return {name: backend.profile for name, backend in self._backends.items()}

    def refresh(self) -> None:
        self._cache = None
        self._status_cache = None
        self._last_status = None

    # ── Public API ─────────────────────────────────────────────────
    def status(self, requested: str | None = None, *, use_cache: bool = True) -> EngineStatus:
        """Read-only status; never loads or unloads a model."""
        req = self._normalise_requested(requested)
        if use_cache and self._status_cache is not None:
            cached_at, cached_req, cached = self._status_cache
            if cached_req == req and time.monotonic() - cached_at < 10.0:
                return cached
        status = self._status_uncached(req)
        self._status_cache = (time.monotonic(), req, status)
        self._last_status = status
        return status

    def _status_uncached(self, req: str) -> EngineStatus:
        hardware = detect_hardware()
        status = EngineStatus(
            requested=req,
            hardware=hardware,
            backend_control=self.backend_control,
        )
        self._last_status = status

        if not self.client.available:
            status.error_code = ERR_ENGINE_UNAVAILABLE
            status.error_message = (
                "Lemonade CLI not found. Install Lemonade Server or set LEMONADE_BIN."
            )
            return status

        try:
            health = self.client.health()
        except LemonadeError as exc:
            status.error_code = ERR_SERVER_DOWN
            status.error_message = exc.message
            return status

        status.server_up = True
        availability = self._availability()
        status.backends = list(availability.values())
        models = self._models()

        backend = self._select(req, availability, models, status)
        if backend is None:
            return status

        profile = backend.profile
        status.selected = profile.name
        status.device = profile.device
        status.recipe = profile.recipe
        status.model = profile.model
        status.backend_installed = availability[profile.name].installed
        status.model_present = self._model_present(profile, models)

        loaded = self._find_loaded(health, profile)
        status.loaded = loaded
        status.ready = loaded is not None
        return status

    def ensure_ready(self, force: bool = False) -> EngineStatus:
        """Make the selected backend ready, switching models if necessary.

        The call is serialised by a lock and cached for ``cache_ttl`` seconds.
        It never downloads or installs; missing pieces are returned as a
        ``model_missing`` / ``backend_missing`` status with the exact command.
        """
        if not self.backend_control:
            return self.status()

        with self._lock:
            now = time.monotonic()
            if not force and self._cache is not None:
                cached_at, cached = self._cache
                if now - cached_at < self.cache_ttl and cached.ready:
                    return cached

            status = self.status(use_cache=False)
            self._last_status = status
            if not status.server_up:
                return status
            if status.ready and not force:
                self._cache = (time.monotonic(), status)
                return status
            if status.error_code:
                return status
            if not status.selected:
                status.error_code = ERR_UNKNOWN_BACKEND
                status.error_message = "No backend could be resolved."
                return status

            backend = self._backends[status.selected]

            try:
                if self.client.busy():
                    status.error_code = ERR_BUSY
                    status.error_message = (
                        "The engine is busy streaming a reply. Try again after it finishes."
                    )
                    return status
            except LemonadeError as exc:
                status.error_code = exc.code
                status.error_message = exc.message
                return status

            try:
                self.client.unload()
                self.client.load(backend.profile, timeout=self.load_timeout)
                loaded = self.client.wait_ready(backend.profile, timeout=self.verify_timeout)
                self.client.probe_chat(backend.profile.model)
            except LemonadeError as exc:
                return self._fallback(status, backend, exc)

            status.ready = True
            status.loaded = loaded
            status.error_code = None
            status.error_message = None
            self._cache = (time.monotonic(), status)
            logger.info("engine ready: %s (%s)", status.model, status.device)
            return status

    def switch(self, backend_name: str, model: str | None = None) -> EngineStatus:
        """Force a switch to ``auto`` / ``cpu`` / ``gpu`` / ``npu``.

        When *model* is given, the matching profile is rebuilt for it first:
        ``-FLM`` ids target the NPU (FastFlowLM) profile, GGUF ids target the
        llama.cpp GPU/CPU profiles.
        """
        name = self._normalise_requested(backend_name)
        if name != "auto" and name not in self._backends:
            status = self.status()
            status.error_code = ERR_UNKNOWN_BACKEND
            status.error_message = f"Unknown backend {backend_name!r}; use auto, cpu, gpu, or npu."
            return status
        chosen = str(model or "").strip()
        previous = (
            self.model,
            self.npu_model,
            self.requested,
            self._backends,
        )
        if chosen:
            lowered = chosen.lower()
            if lowered.endswith(("-flm", ".flm")):
                self.npu_model = chosen
                if name == "auto":
                    name = "npu"
            elif lowered.endswith(("-gguf", ".gguf")):
                self.model = chosen
                if name == "auto" and "gpu" in self._backends:
                    name = "gpu"
            else:
                status = self.status()
                status.error_code = ERR_MODEL_MISSING
                status.error_message = (
                    f"Unsupported model {chosen!r}; expected a -GGUF or -FLM model id."
                )
                return status
            self._backends = self._build_backends()
        self.requested = name
        self.refresh()
        status = self.ensure_ready(force=True)
        if not status.ready:
            # Keep the manager aligned with settings.yaml when the switch failed.
            self.model, self.npu_model, self.requested, self._backends = previous
            self.refresh()
        return status

    # ── Resolution ─────────────────────────────────────────────────
    def _normalise_requested(self, requested: str | None) -> str:
        value = str(requested or self.requested or "auto").strip().lower()
        if value not in ("auto", *self._backends.keys()):
            return "auto"
        return value

    def _availability(self) -> dict[str, BackendAvailability]:
        try:
            rows = self.client.backends()
        except LemonadeError:
            rows = {}

        result: dict[str, BackendAvailability] = {}
        for name, backend in self._backends.items():
            profile = backend.profile
            key = (profile.recipe, "vulkan" if profile.name == "gpu" else profile.device)
            row = rows.get(key) or rows.get((profile.recipe, profile.device)) or {}
            installed = str(row.get("status", "")).lower() == "installed"
            message = str(row.get("message", ""))
            result[name] = BackendAvailability(
                name=name,
                installed=installed,
                status=str(row.get("status", "unknown")),
                version=_version_from_message(message) if installed else "",
                message=message,
                install_command=backend.install_command,
            )
        return result

    def _models(self) -> set[str]:
        try:
            return self.client.downloaded_models()
        except LemonadeError:
            return set()

    @staticmethod
    def _model_present(profile: BackendProfile, models: set[str]) -> bool:
        wanted = profile.model.lower()
        return any(name.lower() == wanted for name in models)

    def _select(
        self,
        requested: str,
        availability: dict[str, BackendAvailability],
        models: set[str],
        status: EngineStatus,
    ) -> Backend | None:
        if requested != "auto":
            backend = self._backends.get(requested)
            if backend is None:
                status.error_code = ERR_UNKNOWN_BACKEND
                status.error_message = f"Unknown backend {requested!r}."
                return None
            return self._validate_candidate(backend, availability, models, status)

        for name in BACKEND_ORDER:
            backend = self._backends.get(name)
            if backend is None:
                continue
            if not availability[name].installed:
                continue
            if not self._model_present(backend.profile, models):
                continue
            return backend

        # Nothing is fully ready: report the most useful missing piece.
        for name in BACKEND_ORDER:
            backend = self._backends.get(name)
            if backend is None:
                continue
            if availability[name].installed:
                status.selected = backend.profile.name
                status.device = backend.profile.device
                status.recipe = backend.profile.recipe
                status.model = backend.profile.model
                status.backend_installed = True
                status.model_present = False
                status.error_code = ERR_MODEL_MISSING
                status.error_message = missing_model_message(backend.profile)
                return None

        status.error_code = ERR_BACKEND_MISSING
        status.error_message = (
            "No local backend is installed. Run: lemonade backends install llamacpp:vulkan"
        )
        return None

    def _validate_candidate(
        self,
        backend: Backend,
        availability: dict[str, BackendAvailability],
        models: set[str],
        status: EngineStatus,
    ) -> Backend | None:
        profile = backend.profile
        status.selected = profile.name
        status.device = profile.device
        status.recipe = profile.recipe
        status.model = profile.model
        status.backend_installed = availability[profile.name].installed
        status.model_present = self._model_present(profile, models)

        if not status.backend_installed:
            status.error_code = ERR_BACKEND_MISSING
            status.error_message = missing_backend_message(profile)
            return None
        if not status.model_present:
            status.error_code = ERR_MODEL_MISSING
            status.error_message = missing_model_message(profile)
            return None
        return backend

    @staticmethod
    def _find_loaded(health: dict[str, Any], profile: BackendProfile) -> dict[str, Any] | None:
        loaded = health.get("all_models_loaded", [])
        if not isinstance(loaded, list):
            return None
        for model in loaded:
            if isinstance(model, dict) and _matches(profile, model):
                return model
        return None

    # ── Fallback ───────────────────────────────────────────────────
    def _fallback(
        self,
        status: EngineStatus,
        failed: Backend,
        error: LemonadeError,
    ) -> EngineStatus:
        failed_name = failed.profile.name
        logger.warning("engine %s failed: %s", failed_name, error.message)
        models = self._models()
        availability = {item.name: item for item in status.backends}

        for name in BACKEND_ORDER:
            if name == failed_name:
                continue
            backend = self._backends.get(name)
            if backend is None or not availability.get(name, BackendAvailability(name, False, "unknown")).installed:
                continue
            if not self._model_present(backend.profile, models):
                continue
            try:
                if self.client.busy():
                    continue
                self.client.unload()
                self.client.load(backend.profile, timeout=self.load_timeout)
                loaded = self.client.wait_ready(backend.profile, timeout=self.verify_timeout)
                self.client.probe_chat(backend.profile.model)
            except LemonadeError as exc:
                logger.warning("engine fallback %s failed: %s", name, exc.message)
                continue

            status.selected = name
            status.device = backend.profile.device
            status.recipe = backend.profile.recipe
            status.model = backend.profile.model
            status.backend_installed = True
            status.model_present = True
            status.ready = True
            status.loaded = loaded
            status.fallback_from = failed_name
            status.error_code = None
            status.error_message = None
            self._cache = (time.monotonic(), status)
            logger.info("engine fallback ready: %s (%s)", status.model, status.device)
            return status

        status.ready = False
        status.error_code = ERR_LOAD_FAILED
        status.error_message = (
            f"Backend {failed_name} failed: {error.message}. No fallback backend succeeded."
        )
        return status
