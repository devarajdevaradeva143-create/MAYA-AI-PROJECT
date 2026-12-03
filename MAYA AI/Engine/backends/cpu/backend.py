"""CPU fallback backend (llama.cpp CPU)."""

from __future__ import annotations

from ...models import DEFAULT_CTX_SIZE, DEFAULT_GGUF_MODEL, BackendProfile
from ..base import Backend

BACKEND = Backend(
    profile=BackendProfile(
        name="cpu",
        recipe="llamacpp",
        device="cpu",
        model=DEFAULT_GGUF_MODEL,
        description="llama.cpp CPU fallback - slowest, always available",
        llama_backend="cpu",
        ctx_size=DEFAULT_CTX_SIZE,
    ),
    install_spec="llamacpp:cpu",
    pull_model=DEFAULT_GGUF_MODEL,
)
