"""Clipboard manager tests (isolated store, mocked PowerShell)."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from click.testing import CliRunner

from custom import cli
from custom.tools import clipboard


@pytest.fixture(autouse=True)
def store(tmp_path, monkeypatch):
    path = tmp_path / "clipboard_history.json"
    monkeypatch.setenv(clipboard.ENV_CLIPBOARD_STORE, str(path))
    return path


@pytest.fixture()
def fake_clipboard(monkeypatch):
    """Fake Windows clipboard; records permission prompts and writes."""
    state = {"text": "", "prompts": [], "allowed": True}

    def allow(action, item):
        state["prompts"].append((action, item))
        return state["allowed"]

    def fake_read():
        return state["text"]

    def fake_write(text):
        state["text"] = text

    monkeypatch.setattr(clipboard, "_ask_permission", allow)
    monkeypatch.setattr(clipboard, "_read_clipboard_raw", fake_read)
    monkeypatch.setattr(clipboard, "_write_clipboard_raw", fake_write)
    return state


def test_raw_commands_handle_success_and_failure(monkeypatch) -> None:
    calls = []

    def fake_run(args, **kwargs):
        calls.append(args)
        if args[-1] == "Get-Clipboard":
            if "returncode" in fake_run.fail:
                return SimpleNamespace(returncode=1, stdout="", stderr="nope")
            return SimpleNamespace(returncode=0, stdout="hello\r\n", stderr="")
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    fake_run.fail = set()
    monkeypatch.setattr(clipboard.subprocess, "run", fake_run)
    assert clipboard._read_clipboard_raw() == "hello"
    clipboard._write_clipboard_raw("secret text")
    assert calls and calls[-1][0] == "powershell"

    fake_run.fail.add("returncode")
    with pytest.raises(RuntimeError):
        clipboard._read_clipboard_raw()


def test_permission_prompts_never_include_secret(fake_clipboard) -> None:
    result = clipboard.write_clipboard("my-secret-value")
    assert result == "Clipboard updated"
    action, item = fake_clipboard["prompts"][-1]
    assert action == "Write clipboard"
    assert "my-secret-value" not in item and "15 bytes" in item
    assert fake_clipboard["text"] == "my-secret-value"

    assert clipboard.capture_clipboard() == "my-secret-value"
    assert "my-secret-value" not in fake_clipboard["prompts"][-1][1]
    assert clipboard.read_clipboard() == "my-secret-value"


def test_permission_denied_read_and_write(fake_clipboard) -> None:
    fake_clipboard["allowed"] = False
    assert clipboard.capture_clipboard() is None
    assert clipboard.read_clipboard() == ""
    assert clipboard.write_clipboard("hello") == "Cancelled"
    assert fake_clipboard["text"] == ""


def test_save_snapshot_and_consecutive_duplicate(fake_clipboard) -> None:
    fake_clipboard["text"] = "first value"
    saved = clipboard.save_clipboard_item()
    assert saved["text"] == "first value" and saved["duplicate"] is False

    again = clipboard.save_clipboard_item()
    assert again["duplicate"] is True
    assert len(clipboard.list_clipboard_history()) == 1

    clipboard.save_clipboard_item("second")
    clipboard.save_clipboard_item("first value")
    items = clipboard.list_clipboard_history()
    assert [item["text"] for item in items] == ["first value", "second", "first value"]


def test_save_direct_text_skips_empty_and_rejects_large(fake_clipboard) -> None:
    assert clipboard.save_clipboard_item("   \n") is None
    assert clipboard.list_clipboard_history() == []
    with pytest.raises(ValueError, match="too large"):
        clipboard.save_clipboard_item("x" * (clipboard.MAX_BYTES + 1))
    assert clipboard.list_clipboard_history() == []


def test_save_cancel_raises_permission_error(fake_clipboard) -> None:
    fake_clipboard["allowed"] = False
    with pytest.raises(PermissionError):
        clipboard.save_clipboard_item()


def test_history_capped_at_max_items(fake_clipboard, monkeypatch) -> None:
    monkeypatch.setattr(clipboard, "MAX_ITEMS", 3)
    for index in range(5):
        clipboard.save_clipboard_item(f"item-{index}")
    items = clipboard.list_clipboard_history(10)
    assert [item["text"] for item in items] == ["item-4", "item-3", "item-2"]


def test_get_copy_delete_clear_by_index_and_id(fake_clipboard) -> None:
    first = clipboard.save_clipboard_item("alpha")
    second = clipboard.save_clipboard_item("beta")

    assert clipboard.get_clipboard_item("1")["text"] == "beta"
    assert clipboard.get_clipboard_item("2")["text"] == "alpha"
    assert clipboard.get_clipboard_item(second["id"])["text"] == "beta"

    fake_clipboard["allowed"] = False
    assert clipboard.copy_clipboard_item("2") is False
    fake_clipboard["allowed"] = True
    assert clipboard.copy_clipboard_item("2") is True
    assert fake_clipboard["text"] == "alpha"
    assert "alpha" not in fake_clipboard["prompts"][-1][1]

    removed = clipboard.delete_clipboard_item(first["id"])
    assert removed["text"] == "alpha"
    assert [item["text"] for item in clipboard.list_clipboard_history()] == ["beta"]
    assert clipboard.clear_clipboard_history() == 1
    assert clipboard.clear_clipboard_history() == 0
    assert clipboard.list_clipboard_history() == []


def test_get_missing_item_errors(fake_clipboard) -> None:
    with pytest.raises(ValueError, match="index"):
        clipboard.get_clipboard_item("3")
    with pytest.raises(ValueError, match="matches"):
        clipboard.get_clipboard_item("nope")
    assert clipboard.list_clipboard_history(0) == []


def test_preview_text_collapses_and_truncates() -> None:
    assert clipboard.preview_text("one\n two\tthree") == "one two three"
    preview = clipboard.preview_text("word " * 50, limit=20)
    assert len(preview) <= 20 and preview.endswith("...")


def test_corrupt_store_reads_empty(fake_clipboard) -> None:
    clipboard.store_path().write_text("not json", encoding="utf-8")
    assert clipboard.list_clipboard_history() == []


def test_cli_save_list_show_copy_delete_clear(fake_clipboard) -> None:
    fake_clipboard["text"] = "hello from tests"
    runner = CliRunner()

    result = runner.invoke(cli.main, ["clipboard", "save"])
    assert result.exit_code == 0, result.output
    assert "Saved clipboard item" in result.output

    result = runner.invoke(cli.main, ["clipboard", "list"])
    assert result.exit_code == 0, result.output
    assert "[1]" in result.output and "hello from tests" in result.output

    result = runner.invoke(cli.main, ["clipboard", "show", "1"])
    assert result.exit_code == 0, result.output
    assert "hello from tests" in result.output

    fake_clipboard["text"] = ""
    result = runner.invoke(cli.main, ["clipboard", "copy", "1"])
    assert result.exit_code == 0, result.output
    assert "Copied saved clipboard item" in result.output
    assert fake_clipboard["text"] == "hello from tests"

    result = runner.invoke(cli.main, ["clipboard", "delete", "1"], input="n\n")
    assert result.exit_code == 0 and "Cancelled" in result.output

    result = runner.invoke(cli.main, ["clipboard", "delete", "1", "--yes"])
    assert result.exit_code == 0, result.output
    assert "Deleted saved clipboard item #1" in result.output

    clipboard.save_clipboard_item("another")
    result = runner.invoke(cli.main, ["clipboard", "clear", "--yes"])
    assert result.exit_code == 0, result.output
    assert "Cleared 1 saved clipboard item(s)" in result.output
    assert clipboard.list_clipboard_history() == []


def test_cli_read_save_and_cancel(fake_clipboard) -> None:
    fake_clipboard["text"] = "read me\nline two"
    runner = CliRunner()
    result = runner.invoke(cli.main, ["clipboard", "read", "--save"])
    assert result.exit_code == 0, result.output
    assert "read me" in result.output
    assert "Saved to clipboard history" in result.output
    assert len(clipboard.list_clipboard_history()) == 1

    fake_clipboard["text"] = "   "
    result = runner.invoke(cli.main, ["clipboard", "read"])
    assert result.exit_code == 0 and "Clipboard is empty." in result.output
    result = runner.invoke(cli.main, ["clipboard", "save"])
    assert result.exit_code == 0 and "Nothing saved" in result.output

    fake_clipboard["allowed"] = False
    result = runner.invoke(cli.main, ["clipboard", "read"])
    assert result.exit_code == 0 and "Cancelled" in result.output
    result = runner.invoke(cli.main, ["clipboard", "save"])
    assert result.exit_code == 0 and "Cancelled" in result.output


def test_cli_errors(fake_clipboard) -> None:
    runner = CliRunner()
    result = runner.invoke(cli.main, ["clipboard", "list"])
    assert result.exit_code == 0 and "Clipboard history is empty." in result.output
    result = runner.invoke(cli.main, ["clipboard", "show", "9"])
    assert result.exit_code != 0 and "index 9" in result.output
    result = runner.invoke(cli.main, ["clipboard", "clear", "--yes"])
    assert result.exit_code == 0 and "Clipboard history is empty." in result.output
