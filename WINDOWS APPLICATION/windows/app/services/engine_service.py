"""Engine adapter: existing EngineBridge, but contract-shaped.

`custom.engine.bridge.EngineBridge` never raises; it returns an
`[engine error] ...` string. The phone API must answer with error codes
3001/3002 instead, so this adapter converts those strings to exceptions.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

ENGINE_ERROR_PREFIX = "[engine error]"

TIMEOUT_MARKERS = (
    "timeout",
    "timed out",
    "read timeout",
    "connect timeout",
)

MODEL_MISSING_MARKERS = (
    "model_load_error",
    "failed to load model",
    "no model loaded",
    "model not found",
)


class EngineUnavailableError(RuntimeError):
    """Engine unreachable or returned no content."""


class EngineTimeoutError(TimeoutError):
    """Engine did not answer within the configured timeout."""


class EngineModelMissingError(EngineUnavailableError):
    """Engine is up but the configured model is not installed."""


def _raise_for_error(text: str) -> None:
    message = text[len(ENGINE_ERROR_PREFIX) :].strip()
    lowered = message.lower()
    if any(marker in lowered for marker in MODEL_MISSING_MARKERS):
        raise EngineModelMissingError(
            f"Model '{message}' is not downloaded. Open Settings -> AI Engine -> Download."
        )
    if any(marker in lowered for marker in TIMEOUT_MARKERS):
        raise EngineTimeoutError(message or "Engine timeout")
    raise EngineUnavailableError(message or "Engine unavailable")


class EngineAdapter:
    """Thin wrapper around the shared EngineBridge/singleton."""

    def __init__(self, bridge: Any | None = None) -> None:
        if bridge is None:
            from custom.engine.bridge import bridge as engine_bridge

            bridge = engine_bridge
        self._bridge = bridge

    @property
    def model(self) -> str:
        return str(getattr(self._bridge, "model", "qwen3-3b"))

    @property
    def engine_name(self) -> str:
        return str(getattr(self._bridge, "engine_type", "lemonade"))

    def health(self) -> dict[str, Any]:
        return self._bridge.health()

    def has_model(self) -> bool:
        """True when the configured model appears in /v1/models as downloaded."""
        try:
            health = self._bridge.health()
            models = health.get("models", [])
            return self.model in models
        except Exception:  # noqa: BLE001
            return False

    @staticmethod
    def _manager() -> Any:
        try:
            from custom.engine.backend_manager import get_manager

            manager = get_manager()
        except Exception as exc:  # noqa: BLE001
            raise EngineUnavailableError(f"Engine package unavailable: {exc}") from exc
        if manager is None:
            raise EngineUnavailableError("Engine package not found")
        return manager

    @staticmethod
    def _sync_bridge_choice(bridge: Any, hardware: str, model: str, status: Any) -> None:
        """Keep the long-lived bridge attributes in step with the switched model."""
        requested = str(getattr(status, "requested", hardware) or hardware).lower()
        if hasattr(bridge, "hardware"):
            bridge.hardware = requested
        lowered = str(model or "").strip().lower()
        if lowered.endswith(("-flm", ".flm")) and hasattr(bridge, "npu_model"):
            bridge.npu_model = str(model).strip()
        elif lowered.endswith(("-gguf", ".gguf")) and hasattr(bridge, "model"):
            bridge.model = str(model).strip()
        active = getattr(status, "model", None)
        if active and hasattr(bridge, "_active_model"):
            bridge._active_model = str(active)

    def switch_backend(self, hardware: str) -> dict[str, Any]:
        """Switch the local backend (auto/cpu/gpu/npu) through the Engine package.

        Returns the engine status dict. Raises ``EngineUnavailableError`` when the
        Engine package is missing or the switch fails.
        """
        manager = self._manager()
        status = manager.switch(hardware)
        if not status.ready:
            raise EngineUnavailableError(
                status.error_message or status.error_code or "backend switch failed"
            )
        self._sync_bridge_choice(self._bridge, hardware, "", status)
        return status.as_dict()

    def switch_model(self, hardware: str, model: str) -> dict[str, Any]:
        """Switch hardware and exact model id (FLM on NPU, GGUF on GPU/CPU)."""
        manager = self._manager()
        status = manager.switch(hardware, model)
        if not status.ready:
            raise EngineUnavailableError(
                status.error_message or status.error_code or "model switch failed"
            )
        self._sync_bridge_choice(self._bridge, hardware, model, status)
        return status.as_dict()

    def chat(self, messages: list[dict[str, str]]) -> str:
        reply = self._bridge.chat(messages)
        if isinstance(reply, str) and reply.startswith(ENGINE_ERROR_PREFIX):
            _raise_for_error(reply)
        return reply

    def chat_stream(self, messages: list[dict[str, str]]) -> Iterator[str]:
        for chunk in self._bridge.chat_stream(messages):
            if isinstance(chunk, str) and chunk.startswith(ENGINE_ERROR_PREFIX):
                _raise_for_error(chunk)
            yield chunk
