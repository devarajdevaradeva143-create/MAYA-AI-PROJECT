"""Detached clipboard auto-clear helper for vault passwords.

``vault get`` copies a password to the clipboard, then spawns this module as a
detached child process. Only the delay is passed on the command line; the
copied secret travels through the child's stdin pipe (base64) so it never
appears in process arguments, logs or output.

The child waits, reads the clipboard, and clears it only when the clipboard
still contains the copied secret. A newer clipboard value is never deleted.
"""

from __future__ import annotations

import base64
import binascii
import hmac
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

DEFAULT_CLEAR_SECONDS = 30
MIN_CLEAR_SECONDS = 1
MAX_CLEAR_SECONDS = 3600


def _spawn(secret: str, seconds: int) -> None:
    root = Path(__file__).resolve().parents[2]
    args = [sys.executable, "-m", "custom.tools.clipboard_autoclear", str(seconds)]
    kwargs: dict[str, Any] = {
        "cwd": str(root),
        "stdin": subprocess.PIPE,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
        "close_fds": True,
    }
    if os.name == "nt":
        kwargs["creationflags"] = int(
            getattr(subprocess, "DETACHED_PROCESS", 0)
        ) | int(getattr(subprocess, "CREATE_NO_WINDOW", 0))
    process = subprocess.Popen(args, **kwargs)
    if process.stdin is None:
        raise OSError("auto-clear child stdin is unavailable")
    payload = base64.b64encode(secret.encode("utf-8")) + b"\n"
    try:
        process.stdin.write(payload)
        process.stdin.flush()
    finally:
        process.stdin.close()


def schedule_clear(secret: str, seconds: int = DEFAULT_CLEAR_SECONDS) -> bool:
    """Spawn a detached auto-clear process; ``False`` when it cannot run."""
    if not isinstance(secret, str) or not secret:
        return False
    try:
        delay = int(seconds)
    except (TypeError, ValueError):
        return False
    if delay < MIN_CLEAR_SECONDS:
        return False
    delay = min(delay, MAX_CLEAR_SECONDS)
    try:
        _spawn(secret, delay)
    except (OSError, ValueError):
        return False
    return True


def clear_if_matches(secret: str) -> bool:
    """Clear the clipboard only when it still contains ``secret``."""
    if not isinstance(secret, str) or not secret:
        return False
    from . import clipboard

    try:
        current = clipboard._read_clipboard_raw()
    except Exception:
        return False
    if not hmac.compare_digest(str(current), secret):
        return False
    try:
        clipboard._clear_clipboard_raw()
    except Exception:
        return False
    return True


def main(argv: list[str] | None = None, stream: Any = None) -> int:
    """Child entry point: ``python -m ... <seconds>`` with base64 secret on stdin."""
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 1:
        return 2
    try:
        seconds = int(args[0])
    except (TypeError, ValueError):
        return 2
    if not MIN_CLEAR_SECONDS <= seconds <= MAX_CLEAR_SECONDS:
        return 2
    try:
        payload = (stream if stream is not None else sys.stdin).read()
        if isinstance(payload, bytes):
            payload = payload.decode("ascii")
        secret = base64.b64decode(str(payload).strip(), validate=True).decode("utf-8")
    except (binascii.Error, UnicodeError, ValueError):
        return 2
    if not secret:
        return 2
    time.sleep(seconds)
    return 0 if clear_if_matches(secret) else 1


if __name__ == "__main__":
    raise SystemExit(main())
