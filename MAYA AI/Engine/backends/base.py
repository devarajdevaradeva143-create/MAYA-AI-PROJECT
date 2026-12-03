"""Shared backend definition."""

from __future__ import annotations

from dataclasses import dataclass

from ..models import BackendProfile


@dataclass(frozen=True)
class Backend:
    """A Lemonade backend recipe + the model it should load."""

    profile: BackendProfile
    install_spec: str
    pull_model: str | None = None

    @property
    def install_command(self) -> str:
        return f"lemonade backends install {self.install_spec}"

    @property
    def pull_command(self) -> str | None:
        if not self.pull_model:
            return None
        return f"lemonade pull {self.pull_model}"
