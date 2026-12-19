"""Clipboard auto-clear helper tests (no real clipboard or child processes)."""

from __future__ import annotations

import base64
import io
import os
import subprocess

import pytest

from custom.tools import clipboard, clipboard_autoclear

SECRET = "s3cret-value-123"


class _FakeStdin:
    def __init__(self) -> None:
        self.data = b""
        self.closed = False

    def write(self, data: bytes) -> int:
        self.data += data
        return len(data)

    def flush(self) -> None:
        return None

    def close(self) -> None:
        self.closed = True


def test_schedule_spawns_detached_child_without_secret_in_args(monkeypatch) -> None:
    calls = []

    class FakePopen:
        def __init__(self, args, **kwargs):
            self.args = list(args)
            self.kwargs = kwargs
            self.stdin = _FakeStdin()
            calls.append(self)

    monkeypatch.setattr(clipboard_autoclear.subprocess, "Popen", FakePopen)
    assert clipboard_autoclear.schedule_clear(SECRET, 30) is True
    assert len(calls) == 1
    process = calls[0]
    assert process.args == [
        clipboard_autoclear.sys.executable,
        "-m",
        "custom.tools.clipboard_autoclear",
        "30",
    ]
    assert SECRET not in " ".join(process.args)
    assert base64.b64decode(process.stdin.data.strip()).decode("utf-8") == SECRET
    assert process.stdin.closed is True
    assert process.kwargs["cwd"]
    assert process.kwargs["stdin"] is subprocess.PIPE
    assert process.kwargs["stdout"] is subprocess.DEVNULL
    assert process.kwargs["stderr"] is subprocess.DEVNULL
    if os.name == "nt":
        assert process.kwargs["creationflags"] & subprocess.DETACHED_PROCESS


@pytest.mark.parametrize("seconds", [0, -5, "nope", None])
def test_schedule_rejects_invalid_seconds(monkeypatch, seconds) -> None:
    monkeypatch.setattr(
        clipboard_autoclear, "_spawn", lambda *args: pytest.fail("spawned")
    )
    assert clipboard_autoclear.schedule_clear(SECRET, seconds) is False


def test_schedule_rejects_empty_secret(monkeypatch) -> None:
    monkeypatch.setattr(
        clipboard_autoclear, "_spawn", lambda *args: pytest.fail("spawned")
    )
    assert clipboard_autoclear.schedule_clear("", 30) is False


def test_schedule_clamps_large_delay(monkeypatch) -> None:
    calls = []
    monkeypatch.setattr(
        clipboard_autoclear,
        "_spawn",
        lambda secret, seconds: calls.append((secret, seconds)),
    )
    assert clipboard_autoclear.schedule_clear(SECRET, 999_999) is True
    assert calls == [(SECRET, clipboard_autoclear.MAX_CLEAR_SECONDS)]


def test_schedule_returns_false_when_spawn_fails(monkeypatch) -> None:
    def boom(*args, **kwargs):
        raise OSError("blocked")

    monkeypatch.setattr(clipboard_autoclear.subprocess, "Popen", boom)
    assert clipboard_autoclear.schedule_clear(SECRET, 30) is False


def test_clear_if_matches_only_clears_matching_text(monkeypatch) -> None:
    state = {"text": SECRET, "cleared": 0}

    monkeypatch.setattr(clipboard, "_read_clipboard_raw", lambda: state["text"])

    def clear() -> None:
        state["cleared"] += 1
        state["text"] = ""

    monkeypatch.setattr(clipboard, "_clear_clipboard_raw", clear)
    assert clipboard_autoclear.clear_if_matches(SECRET) is True
    assert state["cleared"] == 1

    state["text"] = "newer clipboard text"
    assert clipboard_autoclear.clear_if_matches(SECRET) is False
    assert state["cleared"] == 1


def test_clear_if_matches_read_error_is_safe(monkeypatch) -> None:
    def boom() -> str:
        raise RuntimeError("clipboard locked")

    monkeypatch.setattr(clipboard, "_read_clipboard_raw", boom)
    assert clipboard_autoclear.clear_if_matches(SECRET) is False


def test_clear_if_matches_clear_error_is_safe(monkeypatch) -> None:
    monkeypatch.setattr(clipboard, "_read_clipboard_raw", lambda: SECRET)

    def boom() -> None:
        raise RuntimeError("clipboard locked")

    monkeypatch.setattr(clipboard, "_clear_clipboard_raw", boom)
    assert clipboard_autoclear.clear_if_matches(SECRET) is False


def test_clear_if_matches_rejects_empty_secret(monkeypatch) -> None:
    reads = []
    monkeypatch.setattr(
        clipboard, "_read_clipboard_raw", lambda: reads.append(True) or ""
    )
    assert clipboard_autoclear.clear_if_matches("") is False
    assert reads == []


def _payload(secret: str) -> str:
    return base64.b64encode(secret.encode("utf-8")).decode("ascii")


def test_main_clears_after_sleep_and_returns_zero(monkeypatch) -> None:
    slept = []
    monkeypatch.setattr(
        clipboard_autoclear.time, "sleep", lambda seconds: slept.append(seconds)
    )
    monkeypatch.setattr(
        clipboard_autoclear, "clear_if_matches", lambda secret: secret == SECRET
    )
    assert clipboard_autoclear.main(["5"], stream=io.StringIO(_payload(SECRET))) == 0
    assert slept == [5]


def test_main_returns_one_when_clipboard_was_not_cleared(monkeypatch) -> None:
    monkeypatch.setattr(clipboard_autoclear.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(clipboard_autoclear, "clear_if_matches", lambda secret: False)
    assert clipboard_autoclear.main(["5"], stream=io.StringIO(_payload(SECRET))) == 1


def test_main_accepts_binary_stream(monkeypatch) -> None:
    monkeypatch.setattr(clipboard_autoclear.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(clipboard_autoclear, "clear_if_matches", lambda secret: True)
    stream = io.BytesIO(_payload(SECRET).encode("ascii"))
    assert clipboard_autoclear.main(["1"], stream=stream) == 0


@pytest.mark.parametrize(
    ("argv", "payload"),
    [
        ([], ""),
        (["5", "6"], ""),
        (["nope"], ""),
        (["0"], ""),
        ([str(clipboard_autoclear.MAX_CLEAR_SECONDS + 1)], ""),
        (["5"], "not base64"),
        (["5"], _payload("")),
    ],
)
def test_main_rejects_invalid_input(argv, payload) -> None:
    assert clipboard_autoclear.main(argv, stream=io.StringIO(payload)) == 2
