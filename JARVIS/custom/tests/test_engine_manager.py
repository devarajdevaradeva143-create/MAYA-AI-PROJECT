"""EngineManager.switch tests: FLM/3.0.0/3.1.0 profiles + rollback."""

from __future__ import annotations

import sys

from custom.config import PROJECT_ROOT

_ENGINE_PARENT = str(PROJECT_ROOT / "MAYA AI")
if _ENGINE_PARENT not in sys.path:
    sys.path.insert(0, _ENGINE_PARENT)

from Engine.manager import EngineManager  # noqa: E402
from Engine.models import ERR_MODEL_MISSING  # noqa: E402


class FakeLemonade:
    """Minimal LemonadeClient stand-in: memory-backed model loading."""

    available = True

    def __init__(self) -> None:
        self.loaded: dict | None = None
        self.loads: list[tuple[str, str]] = []
        self.unloads = 0
        self.probed: list[str] = []
        self.downloaded = {
            "maya-4b-FLM",
            "maya-4b-GGUF",
            "maya-4b-v3-GGUF",
            "Qwen3.5-2B-GGUF",
        }

    def health(self) -> dict:
        return {"all_models_loaded": [dict(self.loaded)] if self.loaded else []}

    def backends(self) -> dict:
        return {
            ("llamacpp", "vulkan"): {"status": "installed", "message": "version b12973"},
            ("flm", "npu"): {"status": "installed", "message": "version 1.0.7"},
            ("llamacpp", "cpu"): {"status": "installed", "message": "version b12973"},
        }

    def downloaded_models(self) -> set[str]:
        return set(self.downloaded)

    def busy(self) -> bool:
        return False

    def unload(self, model: str | None = None) -> str:
        self.unloads += 1
        self.loaded = None
        return ""

    def load(self, profile, timeout: float = 300.0) -> str:
        if profile.model not in self.downloaded:
            raise RuntimeError(f"model missing: {profile.model}")
        self.loads.append((profile.device, profile.model))
        self.loaded = {
            "model_name": profile.model,
            "device": profile.device,
            "recipe": profile.recipe,
            "backend_health": "ready",
            "is_busy": False,
        }
        return "ok"

    def wait_ready(self, profile, timeout: float = 240.0) -> dict:
        if self.loaded and self.loaded["model_name"] == profile.model:
            return dict(self.loaded)
        raise RuntimeError("not ready")

    def probe_chat(self, model: str, timeout: float = 180.0) -> str:
        self.probed.append(model)
        return "OK"


def _manager() -> tuple[EngineManager, FakeLemonade]:
    client = FakeLemonade()
    settings = {
        "engine": {
            "host": "http://localhost:13305",
            "hardware": "gpu",
            "model": "maya-4b-GGUF",
            "npu_model": "maya-4b-FLM",
            "backend_control": True,
            "ctx_size": 8192,
        }
    }
    return EngineManager(settings, client=client), client


def test_switch_310_loads_v3_gguf_on_gpu() -> None:
    manager, client = _manager()

    status = manager.switch("gpu", "maya-4b-v3-GGUF")

    assert status.ready
    assert status.model == "maya-4b-v3-GGUF"
    assert status.device == "gpu"
    assert client.loads == [("gpu", "maya-4b-v3-GGUF")]
    assert manager.model == "maya-4b-v3-GGUF"
    assert manager.profiles["gpu"].model == "maya-4b-v3-GGUF"
    assert manager.profiles["npu"].model == "maya-4b-FLM"
    # Status afterwards reports the new selection, not the old config.
    fresh = manager.status(use_cache=False)
    assert fresh.ready
    assert fresh.model == "maya-4b-v3-GGUF"


def test_switch_flm_keeps_gguf_choice_and_uses_npu_profile() -> None:
    manager, client = _manager()
    manager.switch("gpu", "maya-4b-v3-GGUF")

    status = manager.switch("npu", "maya-4b-FLM")

    assert status.ready
    assert status.model == "maya-4b-FLM"
    assert status.device == "npu"
    assert status.recipe == "flm"
    assert client.loads[-1] == ("npu", "maya-4b-FLM")
    assert manager.model == "maya-4b-v3-GGUF"
    assert manager.npu_model == "maya-4b-FLM"
    assert manager.profiles["gpu"].model == "maya-4b-v3-GGUF"

    back = manager.switch("gpu", "maya-4b-GGUF")
    assert back.ready
    assert back.model == "maya-4b-GGUF"
    assert client.loads[-1] == ("gpu", "maya-4b-GGUF")


def test_switch_with_missing_model_fails_and_rolls_back_config() -> None:
    manager, client = _manager()
    manager.switch("gpu", "maya-4b-v3-GGUF")
    client.downloaded.discard("maya-4b-GGUF")

    status = manager.switch("gpu", "maya-4b-GGUF")

    assert not status.ready
    assert status.error_code == ERR_MODEL_MISSING
    assert manager.requested == "gpu"
    assert manager.model == "maya-4b-v3-GGUF"
    assert manager.profiles["gpu"].model == "maya-4b-v3-GGUF"
    fresh = manager.status(use_cache=False)
    assert fresh.model == "maya-4b-v3-GGUF"


def test_switch_rejects_unknown_model_family() -> None:
    manager, client = _manager()

    status = manager.switch("gpu", "some-random-model")

    assert not status.ready
    assert status.error_code == ERR_MODEL_MISSING
    assert client.loads == []
    assert manager.model == "maya-4b-GGUF"
