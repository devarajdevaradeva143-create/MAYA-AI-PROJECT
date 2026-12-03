"""Thin, dependency-free client for the local Lemonade server.

Lemonade exposes a CLI (for backend install / model load) and an
OpenAI-compatible HTTP API (for chat / health). This module wraps both and
turns text tables into small dictionaries. It never hardcodes a project path.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from .models import (
    DEFAULT_HOST,
    ERR_ENGINE_UNAVAILABLE,
    ERR_LOAD_FAILED,
    ERR_SERVER_DOWN,
    ERR_VERIFY_FAILED,
    BackendProfile,
)


class LemonadeError(RuntimeError):
    """A Lemonade CLI / HTTP failure with a stable code."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


_BACKEND_ROW = re.compile(
    r"^(?P<recipe>[A-Za-z0-9_.-]+)\s+"
    r"(?P<backend>[A-Za-z0-9_.-]+)\s+"
    r"(?P<tier>\S+)\s+"
    r"(?P<format>\S+)\s+"
    r"(?P<status>\S+)\s+"
    r"(?P<rest>.*)$"
)

_CONT_ROW = re.compile(
    r"^\s+(?P<backend>[A-Za-z0-9_.-]+)\s+"
    r"(?P<tier>\S+)\s+"
    r"(?P<format>\S+)\s+"
    r"(?P<status>\S+)\s+"
    r"(?P<rest>.*)$"
)

_MODEL_ROW = re.compile(
    r"^\s*(?P<name>.+?)\s+(?P<downloaded>Yes|No)\s+"
    r"(?P<size>[0-9.]+)\s+(?P<details>\S+)\s*$"
)


def _clean(value: str | None) -> str:
    return (value or "").strip()


def parse_backends(text: str) -> dict[tuple[str, str], dict[str, str]]:
    """Parse ``lemonade backends --all`` into ``{(recipe, backend): row}``.

    Lemonade prints the recipe once and then indents the remaining backends
    (``llamacpp`` -> ``cpu``, ``vulkan``, ...). Continuation rows inherit the
    last recipe.
    """
    rows: dict[tuple[str, str], dict[str, str]] = {}
    current_recipe = ""
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("-"):
            continue
        if line.startswith("Recipe"):
            continue
        if line[0].isspace():
            if not current_recipe:
                continue
            match = _CONT_ROW.match(line)
            recipe = current_recipe
        else:
            match = _BACKEND_ROW.match(line)
            if not match:
                continue
            recipe = match.group("recipe").strip().lower()
            if recipe in ("recipe", "backend"):
                continue
            current_recipe = recipe
        if not match:
            continue
        backend = match.group("backend").strip().lower()
        rest = match.group("rest").strip()
        # The last column is the action; the message is everything before it.
        action = ""
        if "lemonade " in rest:
            action = rest[rest.index("lemonade ") :].strip()
            message = rest[: rest.index("lemonade ")].strip()
        else:
            message = rest
        rows[(recipe, backend)] = {
            "recipe": recipe,
            "backend": backend,
            "tier": match.group("tier"),
            "format": match.group("format"),
            "status": match.group("status").lower(),
            "message": message,
            "action": action,
        }
    return rows


def _version_from_message(message: str) -> str:
    """Extract ``v1.0.7`` / ``b11393`` from the message column."""
    for token in message.split():
        if len(token) > 1 and token[0] in ("v", "b") and any(ch.isdigit() for ch in token):
            return token
    return ""


def parse_downloaded_models(text: str) -> set[str]:
    """Parse ``lemonade list --downloaded`` into a set of model names."""
    models: set[str] = set()
    for line in text.splitlines():
        match = _MODEL_ROW.match(line)
        if match and match.group("downloaded").lower() == "yes":
            models.add(match.group("name").strip())
    return models


def find_lemonade() -> Path | None:
    """Locate the Lemonade CLI without assuming the project location."""
    env = os.environ.get("LEMONADE_BIN", "").strip()
    candidates: list[Path | None] = []
    if env:
        candidates.append(Path(env).expanduser())
    which = shutil.which("lemonade")
    if which:
        candidates.append(Path(which))
    local_appdata = os.environ.get("LOCALAPPDATA", "")
    if local_appdata:
        candidates.append(Path(local_appdata) / "lemonade_server" / "bin" / "lemonade.exe")
    candidates.extend(
        [
            Path.home() / ".cache" / "lemonade" / "bin" / "lemonade.exe",
            Path.home() / ".local" / "bin" / "lemonade",
            Path("C:/Program Files/Lemonade Server/lemonade.exe"),
        ]
    )
    for candidate in candidates:
        if candidate and candidate.is_file():
            return candidate
    return None


class LemonadeClient:
    """CLI + HTTP client for one Lemonade server."""

    def __init__(
        self,
        host: str = DEFAULT_HOST,
        *,
        binary: Path | None = None,
        cli_timeout: float = 60.0,
        http_timeout: float = 10.0,
    ) -> None:
        self.host = host.rstrip("/")
        self.binary = binary if binary is not None else find_lemonade()
        self.cli_timeout = cli_timeout
        self.http_timeout = http_timeout

    # ── Low level ──────────────────────────────────────────────────
    @property
    def available(self) -> bool:
        return self.binary is not None and Path(self.binary).is_file()

    def _require_binary(self) -> Path:
        if not self.available:
            raise LemonadeError(
                ERR_ENGINE_UNAVAILABLE,
                "Lemonade CLI not found. Install Lemonade Server or set LEMONADE_BIN.",
            )
        assert self.binary is not None
        return Path(self.binary)

    def _run(self, args: list[str], timeout: float | None = None) -> str:
        binary = self._require_binary()
        try:
            result = subprocess.run(
                [str(binary), *args],
                capture_output=True,
                check=False,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout or self.cli_timeout,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except FileNotFoundError as exc:
            raise LemonadeError(ERR_ENGINE_UNAVAILABLE, f"Lemonade CLI not found: {exc}") from exc
        except subprocess.TimeoutExpired as exc:
            raise LemonadeError(ERR_LOAD_FAILED, f"lemonade {' '.join(args)} timed out") from exc
        if result.returncode != 0:
            detail = (result.stderr or result.stdout or "").strip()
            raise LemonadeError(
                ERR_LOAD_FAILED,
                f"lemonade {' '.join(args)} failed ({result.returncode}): {detail}",
            )
        return result.stdout

    def _request(
        self,
        method: str,
        path: str,
        *,
        payload: dict[str, Any] | None = None,
        timeout: float | None = None,
    ) -> dict[str, Any]:
        url = f"{self.host}{path}"
        data = None
        headers = {"Accept": "application/json"}
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=timeout or self.http_timeout) as response:
                body = response.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            raise LemonadeError(
                ERR_SERVER_DOWN,
                f"Lemonade HTTP {exc.code} on {path}: {body[:300]}",
            ) from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise LemonadeError(
                ERR_SERVER_DOWN,
                f"Lemonade server is not reachable at {self.host}: {exc}",
            ) from exc
        try:
            parsed = json.loads(body)
        except json.JSONDecodeError as exc:
            raise LemonadeError(ERR_SERVER_DOWN, f"Invalid JSON from Lemonade: {body[:200]}") from exc
        if not isinstance(parsed, dict):
            raise LemonadeError(ERR_SERVER_DOWN, "Unexpected JSON from Lemonade")
        return parsed

    # ── Health / discovery ─────────────────────────────────────────
    def health(self) -> dict[str, Any]:
        return self._request("GET", "/api/v1/health", timeout=self.http_timeout)

    def server_up(self) -> bool:
        try:
            self.health()
            return True
        except LemonadeError:
            return False

    def version(self) -> str:
        try:
            return self._run(["--version"], timeout=15).strip()
        except LemonadeError:
            return ""

    def backends(self) -> dict[tuple[str, str], dict[str, str]]:
        return parse_backends(self._run(["backends", "--all"], timeout=30))

    def downloaded_models(self) -> set[str]:
        return parse_downloaded_models(self._run(["list", "--downloaded"], timeout=30))

    def loaded_models(self) -> list[dict[str, Any]]:
        health = self.health()
        loaded = health.get("all_models_loaded", [])
        if isinstance(loaded, list):
            return [m for m in loaded if isinstance(m, dict)]
        return []

    def busy(self) -> bool:
        for model in self.loaded_models():
            if model.get("is_busy") or model.get("is_streaming"):
                return True
        return False

    # ── Load / unload ──────────────────────────────────────────────
    def load(self, profile: BackendProfile, timeout: float = 300.0) -> str:
        return self._run(profile.load_args(), timeout=timeout)

    def unload(self, model: str | None = None, timeout: float = 60.0) -> str:
        args = ["unload"]
        if model:
            args.append(model)
        try:
            return self._run(args, timeout=timeout)
        except LemonadeError:
            # "nothing loaded" is not a failure for our switch flow.
            return ""

    def wait_ready(self, profile: BackendProfile, timeout: float = 240.0) -> dict[str, Any]:
        """Poll health until ``profile`` is loaded, ready, and not busy."""
        deadline = time.monotonic() + timeout
        last_error = ""
        while time.monotonic() < deadline:
            try:
                for model in self.loaded_models():
                    if _matches(profile, model):
                        return model
            except LemonadeError as exc:
                last_error = exc.message
            time.sleep(2.0)
        detail = f" Last error: {last_error}" if last_error else ""
        raise LemonadeError(
            ERR_VERIFY_FAILED,
            f"Model {profile.model} did not become ready on {profile.device}.{detail}",
        )

    def probe_chat(self, model: str, timeout: float = 180.0) -> str:
        """Send a tiny chat request to prove generation works."""
        payload: dict[str, Any] = {
            "model": model,
            "messages": [{"role": "user", "content": "Reply with OK."}],
            "max_tokens": 8,
            "temperature": 0,
            "stream": False,
            "reasoning_effort": "none",
        }
        try:
            data = self._request("POST", "/v1/chat/completions", payload=payload, timeout=timeout)
        except LemonadeError:
            # Older Lemonade builds reject reasoning_effort; retry without it.
            payload.pop("reasoning_effort", None)
            data = self._request("POST", "/v1/chat/completions", payload=payload, timeout=timeout)
        choices = data.get("choices")
        if not isinstance(choices, list) or not choices:
            raise LemonadeError(ERR_VERIFY_FAILED, "Probe chat returned no choices")
        return str(choices[0].get("message", {}).get("content", "") or "")

    # ── Helpers ────────────────────────────────────────────────────
    def install_command(self, spec: str) -> str:
        return f"lemonade backends install {spec}"

    def pull_command(self, model: str) -> str:
        return f"lemonade pull {model}"


def _matches(profile: BackendProfile, loaded: dict[str, Any]) -> bool:
    """True when a health entry is the requested profile and is ready."""
    name = _clean(str(loaded.get("model_name") or loaded.get("model") or "")).lower()
    if name != profile.model.lower():
        return False
    device = _clean(str(loaded.get("device") or "")).lower()
    expected = profile.device.lower()
    if expected == "gpu":
        if device not in ("gpu", "vulkan", "rocm"):
            return False
    elif device != expected:
        return False
    recipe = _clean(str(loaded.get("recipe") or "")).lower()
    if recipe and recipe != profile.recipe.lower():
        return False
    health = _clean(str(loaded.get("backend_health") or "")).lower()
    if health and health not in ("ready", "ok"):
        return False
    if loaded.get("is_busy") or loaded.get("is_streaming"):
        return False
    return True


def missing_backend_message(profile: BackendProfile) -> str:
    return (
        f"Backend {profile.name} ({profile.recipe}) is not installed. "
        f"Run: lemonade backends install {profile.recipe}:{profile.device if profile.name != 'gpu' else 'vulkan'}"
    )


def missing_model_message(profile: BackendProfile) -> str:
    return f"Model {profile.model} is not downloaded. Run: lemonade pull {profile.model}"


__all__ = [
    "LemonadeClient",
    "LemonadeError",
    "find_lemonade",
    "missing_backend_message",
    "missing_model_message",
    "parse_backends",
    "parse_downloaded_models",
]
