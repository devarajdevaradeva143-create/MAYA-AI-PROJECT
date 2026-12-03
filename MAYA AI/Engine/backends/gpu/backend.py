"""GPU backend (llama.cpp Vulkan on the Radeon 840M)."""

from __future__ import annotations

from ...models import DEFAULT_CTX_SIZE, DEFAULT_GGUF_MODEL, BackendProfile
from ..base import Backend

BACKEND = Backend(
    profile=BackendProfile(
        name="gpu",
        recipe="llamacpp",
        device="gpu",
        model=DEFAULT_GGUF_MODEL,
        description="llama.cpp Vulkan on the Radeon GPU - verified fast path",
        llama_backend="vulkan",
        ctx_size=DEFAULT_CTX_SIZE,
    ),
    install_spec="llamacpp:vulkan",
    pull_model=DEFAULT_GGUF_MODEL,
)
