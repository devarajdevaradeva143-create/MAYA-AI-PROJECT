"""Data models for the Maya AI local engine.

The engine package is deliberately dependency-free: it only uses the Python
standard library so it can be imported from the CLI, the Qt app, tests, and a
PyInstaller bundle without pulling in extra packages.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

#: Preferred order for ``hardware: auto``.
BACKEND_ORDER = ("gpu", "npu", "cpu")

#: Stable error codes shared with the CLI / UI / server health endpoint.
ERR_ENGINE_UNAVAILABLE = "engine_unavailable"
ERR_SERVER_DOWN = "server_down"
ERR_BACKEND_MISSING = "backend_missing"
ERR_MODEL_MISSING = "model_missing"
ERR_BUSY = "engine_busy"
ERR_LOAD_FAILED = "load_failed"
ERR_VERIFY_FAILED = "verify_failed"
ERR_UNSUPPORTED = "unsupported_hardware"
ERR_UNKNOWN_BACKEND = "unknown_backend"

DEFAULT_HOST = "http://localhost:13305"
DEFAULT_GGUF_MODEL = "Qwen3.5-2B-GGUF"
DEFAULT_NPU_MODEL = "qwen3.5-2b-FLM"
DEFAULT_CTX_SIZE = 4096


@dataclass(frozen=True)
class BackendProfile:
    """How one local backend is loaded through Lemonade."""

    name: str
    recipe: str
    device: str
    model: str
    description: str
    llama_backend: str | None = None
    ctx_size: int = DEFAULT_CTX_SIZE

    def load_args(self) -> list[str]:
        """Return the ``lemonade load`` arguments for this profile."""
        args = ["load", self.model, "--ctx-size", str(self.ctx_size)]
        if self.recipe == "llamacpp" and self.llama_backend:
            args.extend(["--llamacpp", self.llama_backend])
        return args


@dataclass
class HardwareInfo:
    """Read-only snapshot of the machine's accelerators."""

    cpu_name: str
    cpu_cores: int
    cpu_threads: int
    memory_gb: float | None
    gpu_name: str | None
    gpu_present: bool
    npu_name: str | None
    npu_present: bool
    platform: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "cpu_name": self.cpu_name,
            "cpu_cores": self.cpu_cores,
            "cpu_threads": self.cpu_threads,
            "memory_gb": self.memory_gb,
            "gpu_name": self.gpu_name,
            "gpu_present": self.gpu_present,
            "npu_name": self.npu_name,
            "npu_present": self.npu_present,
            "platform": self.platform,
        }


@dataclass
class BackendAvailability:
    """Lemonade's install state for one backend row."""

    name: str
    installed: bool
    status: str
    version: str = ""
    message: str = ""
    install_command: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "installed": self.installed,
            "status": self.status,
            "version": self.version,
            "message": self.message,
            "install_command": self.install_command,
        }


@dataclass
class EngineStatus:
    """Resolved engine state for the CLI, UI, and health endpoint."""

    requested: str = "auto"
    selected: str | None = None
    device: str | None = None
    recipe: str | None = None
    model: str | None = None
    ready: bool = False
    server_up: bool = False
    backend_installed: bool = False
    model_present: bool = False
    fallback_from: str | None = None
    error_code: str | None = None
    error_message: str | None = None
    hardware: HardwareInfo | None = None
    backends: list[BackendAvailability] = field(default_factory=list)
    loaded: dict[str, Any] | None = None
    backend_control: bool = True

    @property
    def ok(self) -> bool:
        return bool(self.ready)

    def as_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "requested": self.requested,
            "selected": self.selected,
            "backend": self.selected,
            "device": self.device,
            "recipe": self.recipe,
            "model": self.model,
            "ready": self.ready,
            "server_up": self.server_up,
            "backend_installed": self.backend_installed,
            "model_present": self.model_present,
            "fallback_from": self.fallback_from,
            "error_code": self.error_code,
            "error_message": self.error_message,
            "hardware": self.hardware.as_dict() if self.hardware else None,
            "backends": [b.as_dict() for b in self.backends],
            "loaded": self.loaded,
            "backend_control": self.backend_control,
        }
