"""NPU backend (Ryzen AI via FastFlowLM)."""

from __future__ import annotations

from ...models import DEFAULT_CTX_SIZE, DEFAULT_NPU_MODEL, BackendProfile
from ..base import Backend

BACKEND = Backend(
    profile=BackendProfile(
        name="npu",
        recipe="flm",
        device="npu",
        model=DEFAULT_NPU_MODEL,
        description="Ryzen AI NPU via FastFlowLM - low power, slower cold start",
        ctx_size=DEFAULT_CTX_SIZE,
    ),
    install_spec="flm:npu",
    pull_model=DEFAULT_NPU_MODEL,
)
