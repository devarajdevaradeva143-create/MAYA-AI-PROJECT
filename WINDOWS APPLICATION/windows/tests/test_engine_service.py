"""Unit tests for EngineAdapter.switch_model (bridge sync + error mapping)."""

from __future__ import annotations

import pytest

from app.services.engine_service import EngineAdapter, EngineUnavailableError


class FakeBridge:
    model = "maya-4b-GGUF"
    npu_model = "maya-4b-FLM"
    hardware = "gpu"
    _active_model = None


class FakeStatus:
    def __init__(
        self,
        *,
        ready: bool = True,
        requested: str = "gpu",
        model: str = "maya-4b-v3-GGUF",
        device: str = "gpu",
        error_message: str = "",
    ) -> None:
        self.ready = ready
        self.requested = requested
        self.model = model
        self.device = device
        self.error_message = error_message

    def as_dict(self) -> dict:
        return {
            "ready": self.ready,
            "requested": self.requested,
            "model": self.model,
            "device": self.device,
            "error_message": self.error_message or None,
        }


class FakeManager:
    def __init__(self, status: FakeStatus) -> None:
        self.status = status
        self.calls: list[tuple[str, str | None]] = []

    def switch(self, hardware: str, model: str | None = None) -> FakeStatus:
        self.calls.append((hardware, model))
        return self.status


def _adapter(monkeypatch, manager: FakeManager) -> tuple[EngineAdapter, FakeBridge]:
    bridge = FakeBridge()
    monkeypatch.setattr(
        EngineAdapter, "_manager", staticmethod(lambda: manager)
    )
    return EngineAdapter(bridge), bridge


def test_switch_model_updates_bridge_to_gguf_choice(monkeypatch) -> None:
    manager = FakeManager(FakeStatus(requested="gpu", model="maya-4b-v3-GGUF"))
    adapter, bridge = _adapter(monkeypatch, manager)

    result = adapter.switch_model("gpu", "maya-4b-v3-GGUF")

    assert manager.calls == [("gpu", "maya-4b-v3-GGUF")]
    assert result["ready"] is True
    assert bridge.model == "maya-4b-v3-GGUF"
    assert bridge.hardware == "gpu"
    assert bridge._active_model == "maya-4b-v3-GGUF"


def test_switch_model_updates_bridge_to_flm_choice(monkeypatch) -> None:
    manager = FakeManager(FakeStatus(requested="npu", model="maya-4b-FLM", device="npu"))
    adapter, bridge = _adapter(monkeypatch, manager)

    result = adapter.switch_model("npu", "maya-4b-FLM")

    assert manager.calls == [("npu", "maya-4b-FLM")]
    assert result["device"] == "npu"
    assert bridge.hardware == "npu"
    assert bridge.npu_model == "maya-4b-FLM"
    assert bridge.model == "maya-4b-GGUF"  # the GPU choice is preserved
    assert bridge._active_model == "maya-4b-FLM"


def test_switch_model_raises_and_leaves_bridge_untouched_when_not_ready(monkeypatch) -> None:
    status = FakeStatus(ready=False, error_message="Model missing", model="maya-4b-v3-GGUF")
    manager = FakeManager(status)
    adapter, bridge = _adapter(monkeypatch, manager)

    with pytest.raises(EngineUnavailableError, match="Model missing"):
        adapter.switch_model("gpu", "maya-4b-v3-GGUF")

    assert bridge.model == "maya-4b-GGUF"
    assert bridge.hardware == "gpu"
    assert bridge._active_model is None


def test_switch_backend_updates_hardware_and_failure_raises(monkeypatch) -> None:
    manager = FakeManager(FakeStatus(requested="npu", model="maya-4b-FLM", device="npu"))
    adapter, bridge = _adapter(monkeypatch, manager)

    adapter.switch_backend("npu")

    assert manager.calls == [("npu", None)]
    assert bridge.hardware == "npu"
    assert bridge._active_model == "maya-4b-FLM"

    manager.status = FakeStatus(ready=False, error_message="switch failed")
    with pytest.raises(EngineUnavailableError, match="switch failed"):
        adapter.switch_backend("gpu")
