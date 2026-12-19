"""Keyboard shortcut reference - offline static catalog, no state."""

from __future__ import annotations

from typing import Any

CATEGORY_DISPLAY: dict[str, str] = {
    "general": "General / Windows",
    "file-explorer": "File Explorer",
    "browser": "Browser",
    "terminal": "Terminal",
    "text-editing": "Text Editing",
    "screenshots": "Screenshots",
}

_CATEGORY_ALIASES: dict[str, str] = {
    "windows": "general",
    "general-windows": "general",
    "explorer": "file-explorer",
    "files": "file-explorer",
    "text": "text-editing",
    "screens": "screenshots",
    "screenshot": "screenshots",
}


def _s(sid: str, category: str, keys: str, description: str) -> dict[str, str]:
    return {
        "id": sid,
        "category": category,
        "keys": keys,
        "description": description,
    }


CATALOG: list[dict[str, str]] = [
    # General / Windows
    _s("win-start", "general", "Win", "Open the Start menu"),
    _s("win-search", "general", "Win + S", "Open Windows Search"),
    _s("win-settings", "general", "Win + I", "Open Settings"),
    _s("win-lock", "general", "Win + L", "Lock the PC"),
    _s("win-desktop", "general", "Win + D", "Show or hide the desktop"),
    _s("win-task-view", "general", "Win + Tab", "Open Task View"),
    _s("win-run", "general", "Win + R", "Open the Run dialog"),
    _s("win-quick-settings", "general", "Win + A", "Open Quick Settings (Wi-Fi, volume, battery)"),
    _s("win-notifications", "general", "Win + N", "Open Notification Center"),
    _s("win-emoji", "general", "Win + .", "Open the emoji and symbols picker"),
    _s("alt-tab", "general", "Alt + Tab", "Switch between open apps"),
    _s("alt-f4", "general", "Alt + F4", "Close the active app"),
    _s("win-snap-left-right", "general", "Win + Left / Right", "Snap the active window left or right"),
    _s("win-move-monitor", "general", "Win + Shift + Left / Right", "Move the active window to another monitor"),
    _s("copy", "general", "Ctrl + C", "Copy the selected item"),
    _s("cut", "general", "Ctrl + X", "Cut the selected item"),
    _s("paste", "general", "Ctrl + V", "Paste the copied item"),
    # File Explorer
    _s("explorer-open", "file-explorer", "Win + E", "Open File Explorer"),
    _s("explorer-address", "file-explorer", "Ctrl + L", "Focus the address bar"),
    _s("explorer-search", "file-explorer", "Ctrl + F", "Search the current folder"),
    _s("explorer-new-folder", "file-explorer", "Ctrl + Shift + N", "Create a new folder"),
    _s("explorer-rename", "file-explorer", "F2", "Rename the selected item"),
    _s("explorer-delete", "file-explorer", "Delete", "Move the selected item to the Recycle Bin"),
    _s("explorer-permanent-delete", "file-explorer", "Shift + Delete", "Permanently delete the selected item"),
    _s("explorer-properties", "file-explorer", "Alt + Enter", "Open Properties for the selected item"),
    _s("explorer-back", "file-explorer", "Alt + Left", "Go back to the previous folder"),
    _s("explorer-up", "file-explorer", "Alt + Up", "Go up one folder"),
    _s("explorer-refresh", "file-explorer", "F5", "Refresh the folder view"),
    _s("explorer-select-all", "file-explorer", "Ctrl + A", "Select all items"),
    _s("explorer-new-window", "file-explorer", "Ctrl + N", "Open a new File Explorer window"),
    # Browser (Edge / Chrome)
    _s("browser-new-tab", "browser", "Ctrl + T", "Open a new tab"),
    _s("browser-close-tab", "browser", "Ctrl + W", "Close the current tab"),
    _s("browser-reopen-tab", "browser", "Ctrl + Shift + T", "Reopen the last closed tab"),
    _s("browser-new-window", "browser", "Ctrl + N", "Open a new window"),
    _s("browser-incognito", "browser", "Ctrl + Shift + N", "Open a new InPrivate / Incognito window"),
    _s("browser-address", "browser", "Ctrl + L or Alt + D", "Focus the address bar"),
    _s("browser-find", "browser", "Ctrl + F", "Find text on the page"),
    _s("browser-bookmark", "browser", "Ctrl + D", "Bookmark the current page"),
    _s("browser-history", "browser", "Ctrl + H", "Open browsing history"),
    _s("browser-downloads", "browser", "Ctrl + J", "Open downloads"),
    _s("browser-zoom-in", "browser", "Ctrl + +", "Zoom in"),
    _s("browser-zoom-out", "browser", "Ctrl + -", "Zoom out"),
    _s("browser-zoom-reset", "browser", "Ctrl + 0", "Reset zoom to 100%"),
    _s("browser-hard-refresh", "browser", "Ctrl + Shift + R", "Reload the page ignoring cache"),
    _s("browser-next-tab", "browser", "Ctrl + Tab", "Go to the next tab"),
    _s("browser-prev-tab", "browser", "Ctrl + Shift + Tab", "Go to the previous tab"),
    # Terminal / Windows Terminal
    _s("terminal-open", "terminal", "Win + X, then I", "Open Windows Terminal from the Win+X menu"),
    _s("terminal-copy", "terminal", "Ctrl + Shift + C", "Copy selected terminal text"),
    _s("terminal-paste", "terminal", "Ctrl + Shift + V", "Paste text into the terminal"),
    _s("terminal-new-tab", "terminal", "Ctrl + Shift + T", "Open a new terminal tab"),
    _s("terminal-close-tab", "terminal", "Ctrl + Shift + W", "Close the current terminal tab"),
    _s("terminal-clear", "terminal", "Ctrl + L", "Clear the terminal screen"),
    _s("terminal-cancel", "terminal", "Ctrl + C", "Cancel the running command"),
    _s("terminal-complete", "terminal", "Tab", "Complete a command or path"),
    _s("terminal-history-prev", "terminal", "Up Arrow", "Show the previous command"),
    _s("terminal-history-next", "terminal", "Down Arrow", "Show the next command"),
    _s("terminal-split", "terminal", "Alt + Shift + D", "Split the terminal pane"),
    _s("terminal-search", "terminal", "Ctrl + Shift + F", "Search terminal output"),
    # Text editing
    _s("text-undo", "text-editing", "Ctrl + Z", "Undo the last action"),
    _s("text-redo", "text-editing", "Ctrl + Y", "Redo the last undone action"),
    _s("text-select-all", "text-editing", "Ctrl + A", "Select all text"),
    _s("text-select-word", "text-editing", "Ctrl + Shift + Left / Right", "Select one word at a time"),
    _s("text-delete-word", "text-editing", "Ctrl + Backspace", "Delete the previous word"),
    _s("text-delete-word-forward", "text-editing", "Ctrl + Delete", "Delete the next word"),
    _s("text-save", "text-editing", "Ctrl + S", "Save the current file"),
    _s("text-find", "text-editing", "Ctrl + F", "Find text"),
    _s("text-replace", "text-editing", "Ctrl + H", "Find and replace"),
    _s("text-goto-line", "text-editing", "Ctrl + G", "Go to a line number"),
    # Screenshots
    _s("screenshot-snip", "screenshots", "Win + Shift + S", "Capture a region of the screen"),
    _s("screenshot-full", "screenshots", "Win + PrtScn", "Save a full-screen screenshot to Pictures\\Screenshots"),
    _s("screenshot-window-copy", "screenshots", "Alt + PrtScn", "Copy the active window image to the clipboard"),
    _s("screenshot-window-save", "screenshots", "Win + Alt + PrtScn", "Save a screenshot of the active window (Game Bar)"),
    _s("screenshot-record", "screenshots", "Win + Alt + R", "Start or stop recording with Game Bar"),
    _s("screenshot-prtscn", "screenshots", "PrtScn", "Open screen snipping (Windows 11 default)"),
]


def _normalize_category(category: str) -> str:
    key = "-".join(str(category or "").strip().lower().replace("_", "-").split())
    if key == "general-windows":
        return "general"
    if key in CATEGORY_DISPLAY:
        return key
    if key in _CATEGORY_ALIASES:
        return _CATEGORY_ALIASES[key]
    choices = ", ".join(CATEGORY_DISPLAY)
    raise ValueError(f"unknown category: {category} (choose from: {choices})")


def list_categories() -> list[dict[str, Any]]:
    """Categories in catalog order with shortcut counts."""
    counts: dict[str, int] = {key: 0 for key in CATEGORY_DISPLAY}
    for item in CATALOG:
        counts[item["category"]] = counts.get(item["category"], 0) + 1
    return [
        {"id": key, "name": name, "count": counts.get(key, 0)}
        for key, name in CATEGORY_DISPLAY.items()
    ]


def list_shortcuts(category: str | None = None) -> list[dict[str, str]]:
    """Return catalog entries, optionally filtered to one category."""
    if not category:
        return list(CATALOG)
    wanted = _normalize_category(category)
    return [item for item in CATALOG if item["category"] == wanted]


def search_shortcuts(query: str) -> list[dict[str, str]]:
    """Case-insensitive token search over keys, description and category."""
    tokens = [token for token in str(query or "").lower().split() if token]
    if not tokens:
        return list(CATALOG)
    matches = []
    for item in CATALOG:
        haystack = " ".join(
            (
                item["keys"],
                item["description"],
                item["category"],
                CATEGORY_DISPLAY.get(item["category"], ""),
            )
        ).lower()
        if all(token in haystack for token in tokens):
            matches.append(item)
    return matches


def get_shortcut(shortcut_id: str) -> dict[str, str] | None:
    """Lookup by id (case-insensitive)."""
    key = str(shortcut_id or "").strip().lower()
    for item in CATALOG:
        if item["id"] == key:
            return item
    return None


__all__ = [
    "CATEGORY_DISPLAY",
    "CATALOG",
    "list_categories",
    "list_shortcuts",
    "search_shortcuts",
    "get_shortcut",
]
