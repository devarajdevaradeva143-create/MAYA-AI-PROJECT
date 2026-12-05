"""Tests for Maya AI memory management tools."""

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from custom.tools import memory_tools
from custom.tools.chat_history import ChatHistory


def _seed(tmp_path, monkeypatch, messages):
    path = tmp_path / "chat_history.json"
    monkeypatch.setenv("MAYA_CHAT_HISTORY", str(path))
    history = ChatHistory()
    history.messages = messages
    history.save()
    return path


def test_list_and_show(tmp_path, monkeypatch):
    """Indexes are stable and unknown indexes return None."""
    _seed(
        tmp_path,
        monkeypatch,
        [
            {"role": "system", "content": "Nee Maya."},
            {"role": "user", "content": "Enna pannra?"},
            {"role": "assistant", "content": "Padikkiren da."},
        ],
    )
    items = memory_tools.list_memory()
    assert [item["index"] for item in items] == [0, 1, 2]
    assert memory_tools.get_memory(2)["content"] == "Padikkiren da."
    assert memory_tools.get_memory(99) is None


def test_edit_and_delete(tmp_path, monkeypatch):
    """Entries can be edited and deleted by index."""
    _seed(
        tmp_path,
        monkeypatch,
        [
            {"role": "user", "content": "old"},
            {"role": "assistant", "content": "reply"},
        ],
    )
    assert memory_tools.edit_memory(0, "new")
    assert memory_tools.get_memory(0)["content"] == "new"
    assert memory_tools.delete_memory(1)
    assert len(ChatHistory().get_messages()) == 1
    assert memory_tools.delete_memory(5) is False


def test_forget_keeps_system(tmp_path, monkeypatch):
    """'Forget that' removes matches but keeps the persona system message."""
    _seed(
        tmp_path,
        monkeypatch,
        [
            {"role": "system", "content": "Nee Maya, my secret rule"},
            {"role": "user", "content": "my birthday is June 5"},
            {"role": "assistant", "content": "happy birthday!"},
        ],
    )
    assert memory_tools.forget("birthday") == 2
    remaining = ChatHistory().get_messages()
    assert remaining[0]["role"] == "system"
    assert len(remaining) == 1


def test_clear_keeps_persona(tmp_path, monkeypatch):
    """Clearing removes chat messages but keeps the system prompt."""
    _seed(
        tmp_path,
        monkeypatch,
        [
            {"role": "system", "content": "persona"},
            {"role": "user", "content": "a"},
            {"role": "assistant", "content": "b"},
        ],
    )
    assert memory_tools.clear_memory() == 2
    assert [m["role"] for m in ChatHistory().get_messages()] == ["system"]


def test_export_import_roundtrip(tmp_path, monkeypatch):
    """Exports are encrypted and import back intact."""
    _seed(
        tmp_path,
        monkeypatch,
        [
            {"role": "system", "content": "persona"},
            {"role": "user", "content": "secret chat"},
        ],
    )
    out = tmp_path / "export.json"
    result = memory_tools.export_memory(str(out), "test-pass")
    assert result["messages"] == 2

    raw = out.read_text(encoding="utf-8")
    assert "secret chat" not in raw  # ciphertext only
    assert json.loads(raw)["format"] == memory_tools.EXPORT_FORMAT

    memory_tools.clear_memory()
    imported = memory_tools.import_memory(str(out), "test-pass", replace=True)
    assert imported["messages"] == 2
    assert ChatHistory().get_messages()[1]["content"] == "secret chat"


def test_import_wrong_password_fails(tmp_path, monkeypatch):
    """A wrong password raises instead of writing garbage."""
    _seed(tmp_path, monkeypatch, [{"role": "user", "content": "x"}])
    out = tmp_path / "export.json"
    memory_tools.export_memory(str(out), "right")
    try:
        memory_tools.import_memory(str(out), "wrong")
    except Exception:
        return
    raise AssertionError("wrong password should fail")
