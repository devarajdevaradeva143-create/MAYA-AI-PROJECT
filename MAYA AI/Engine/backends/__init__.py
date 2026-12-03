"""Backend registry."""

from __future__ import annotations

from .base import Backend
from .cpu.backend import BACKEND as CPU_BACKEND
from .gpu.backend import BACKEND as GPU_BACKEND
from .npu.backend import BACKEND as NPU_BACKEND

#: Auto order is GPU -> NPU -> CPU (matches models.BACKEND_ORDER).
BACKENDS: tuple[Backend, ...] = (GPU_BACKEND, NPU_BACKEND, CPU_BACKEND)

__all__ = ["BACKENDS", "CPU_BACKEND", "GPU_BACKEND", "NPU_BACKEND", "Backend"]
