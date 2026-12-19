"""Shortcut helper tests (offline static catalog)."""

from __future__ import annotations

import pytest
from click.testing import CliRunner

from custom import cli
from custom.tools import shortcuts


def test_catalog_is_valid_and_categories_non_empty() -> None:
    ids = [item["id"] for item in shortcuts.CATALOG]
    assert len(ids) == len(set(ids))
    for item in shortcuts.CATALOG:
        assert item["category"] in shortcuts.CATEGORY_DISPLAY
        assert item["keys"].strip() and item["description"].strip()
    categories = shortcuts.list_categories()
    assert [item["id"] for item in categories] == list(shortcuts.CATEGORY_DISPLAY)
    assert all(item["count"] > 0 for item in categories)
    assert sum(item["count"] for item in categories) == len(shortcuts.CATALOG)


def test_list_shortcuts_category_filter_and_aliases() -> None:
    all_items = shortcuts.list_shortcuts()
    assert len(all_items) == len(shortcuts.CATALOG)
    explorer = shortcuts.list_shortcuts("File Explorer")
    assert explorer and all(item["category"] == "file-explorer" for item in explorer)
    assert shortcuts.list_shortcuts("windows") == shortcuts.list_shortcuts("general")
    screens = shortcuts.list_shortcuts("screenshots")
    assert any(item["id"] == "screenshot-snip" for item in screens)


def test_unknown_category_rejected() -> None:
    with pytest.raises(ValueError, match="unknown category"):
        shortcuts.list_shortcuts("cooking")


def test_search_case_insensitive_and_multi_token() -> None:
    results = shortcuts.search_shortcuts("UNDO")
    assert any(item["id"] == "text-undo" for item in results)
    tabs = shortcuts.search_shortcuts("ctrl shift t")
    assert {"browser-reopen-tab", "terminal-new-tab"} <= {item["id"] for item in tabs}
    assert all(
        "ctrl" in item["keys"].lower() and "shift" in item["keys"].lower()
        for item in tabs
    )
    assert shortcuts.search_shortcuts("zzzz-no-match") == []
    assert len(shortcuts.search_shortcuts("")) == len(shortcuts.CATALOG)


def test_get_shortcut_by_id() -> None:
    item = shortcuts.get_shortcut("BROWSER-NEW-TAB")
    assert item is not None and item["keys"] == "Ctrl + T"
    assert shortcuts.get_shortcut("missing") is None


def test_cli_list_category_and_categories() -> None:
    runner = CliRunner()
    result = runner.invoke(cli.main, ["shortcuts", "list", "--category", "browser"])
    assert result.exit_code == 0, result.output
    assert "Ctrl + T" in result.output and "Open a new tab" in result.output
    assert "File Explorer" not in result.output

    result = runner.invoke(cli.main, ["shortcuts", "categories"])
    assert result.exit_code == 0, result.output
    for name in shortcuts.CATEGORY_DISPLAY.values():
        assert name in result.output


def test_cli_search_and_no_results() -> None:
    runner = CliRunner()
    result = runner.invoke(cli.main, ["shortcuts", "search", "screenshot"])
    assert result.exit_code == 0, result.output
    assert "Win + Shift + S" in result.output

    result = runner.invoke(cli.main, ["shortcuts", "search", "zzzznope"])
    assert result.exit_code == 0, result.output
    assert "No shortcuts found" in result.output


def test_cli_show_and_errors() -> None:
    runner = CliRunner()
    result = runner.invoke(cli.main, ["shortcuts", "show", "win-lock"])
    assert result.exit_code == 0, result.output
    assert "Win + L" in result.output
    assert "Lock the PC" in result.output
    assert "General / Windows" in result.output

    result = runner.invoke(cli.main, ["shortcuts", "show", "nope"])
    assert result.exit_code != 0 and "shortcut not found" in result.output

    result = runner.invoke(cli.main, ["shortcuts", "list", "--category", "cooking"])
    assert result.exit_code != 0 and "unknown category" in result.output
