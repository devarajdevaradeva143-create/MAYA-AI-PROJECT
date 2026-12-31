"""Shell polish: header controls, theme toggle, command palette and Quick Ask."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QLabel

from app.services.chat_service import ChatService
from app.settings_repository import SettingsRepository
from app.ui.main_window import MayaMainWindow
from app.ui.theme import ThemeManager
from tests.fakes import FakeEngine

SAMPLE = """ui:
  theme: dark
  window_width: 1180
  window_height: 760
  close_to_tray: true
  minimize_to_tray: true
  start_minimized: false
engine:
  enabled: true
  model: test-model
cloud:
  enabled: false
"""


def _window(
    qtbot, tmp_path: Path, *, engine_enabled: bool = True
) -> tuple[MayaMainWindow, SettingsRepository, ThemeManager]:
    path = tmp_path / "settings.yaml"
    text = SAMPLE.replace("enabled: true", "enabled: false", 1) if not engine_enabled else SAMPLE
    path.write_text(text, encoding="utf-8")
    repo = SettingsRepository(path, tmp_path / "backups")
    chat = ChatService(FakeEngine(), tmp_path / "chat_history.json", settings=repo)
    theme = ThemeManager(QApplication.instance(), "dark")
    win = MayaMainWindow(repository=repo, theme=theme, chat=chat)
    qtbot.addWidget(win)
    win.show()
    QApplication.processEvents()
    return win, repo, theme


def test_header_has_subtitle_commands_and_theme_toggle(qtbot, tmp_path: Path) -> None:
    win, _repo, _theme = _window(qtbot, tmp_path)

    subtitle = win.findChild(QLabel, "pageSubtitle")
    assert subtitle is not None
    assert "Talk with Maya" in subtitle.text()
    assert win._commands_button.text().startswith("Commands")
    assert win._commands_button.toolTip().startswith("Open command palette")
    assert win._theme_button.accessibleName() == "Toggle theme"
    assert win._commands_button.isVisible()
    assert win._theme_button.isVisible()


def test_header_theme_toggle_switches_persists_and_syncs_settings(
    qtbot, tmp_path: Path
) -> None:
    win, repo, theme = _window(qtbot, tmp_path)
    settings = win.page("settings")
    assert settings is not None

    win._theme_button.click()
    QApplication.processEvents()

    assert theme.mode == "light"
    assert repo.get("ui.theme") == "light"
    assert not win._theme_button.icon().isNull()
    assert "dark" in win._theme_button.toolTip().lower()
    assert settings._theme_combo.currentData() == "light"
    assert not settings._dirty_chip.isVisible()

    win._theme_button.click()
    QApplication.processEvents()

    assert theme.mode == "dark"
    assert repo.get("ui.theme") == "dark"
    assert settings._theme_combo.currentData() == "dark"
    assert not settings._dirty_chip.isVisible()


def test_command_palette_lists_actions_filters_and_runs(
    qtbot, tmp_path: Path
) -> None:
    win, _repo, _theme = _window(qtbot, tmp_path)

    palette = win.open_palette()
    qtbot.addWidget(palette)
    assert palette.isVisible()
    ids = {action.id for action in palette.actions}
    assert {
        "nav-chat",
        "nav-settings",
        "new-chat",
        "quick-ask",
        "toggle-theme",
        "lock",
        "native-selftest",
        "phone-server",
        "copy-diagnostics",
    } <= ids

    palette.query_input.setText("voice")
    assert [action.id for action in palette.filtered] == ["nav-voice"]

    palette.run_current()
    QApplication.processEvents()

    assert win.current_page == "voice"
    assert not palette.isVisible()

    palette = win.open_palette()
    palette.query_input.setText("definitely-not-a-command")
    assert palette.filtered == []
    assert palette.empty_label.isVisible()
    palette.reject()


def test_command_palette_actions_toggle_theme_and_copy_diagnostics(
    qtbot, tmp_path: Path
) -> None:
    win, repo, theme = _window(qtbot, tmp_path)

    palette = win.open_palette()
    qtbot.addWidget(palette)
    palette.query_input.setText("switch to light")
    assert [action.id for action in palette.filtered] == ["toggle-theme"]
    palette.run_current()
    QApplication.processEvents()
    assert theme.mode == "light"
    assert repo.get("ui.theme") == "light"

    palette = win.open_palette()
    palette.query_input.setText("copy diagnostics")
    assert [action.id for action in palette.filtered] == ["copy-diagnostics"]
    palette.run_current()
    QApplication.processEvents()

    text = QApplication.clipboard().text()
    assert "Maya AI" in text
    assert "Theme:" in text
    assert "Page:" in text


def test_global_shortcuts_open_palette_and_quick_ask(qtbot, tmp_path: Path) -> None:
    win, _repo, _theme = _window(qtbot, tmp_path)

    win._palette_shortcut.activated.emit()
    QApplication.processEvents()
    assert win.command_palette is not None
    assert win.command_palette.isVisible()
    win.command_palette.reject()

    win._quick_ask_shortcut.activated.emit()
    QApplication.processEvents()
    assert win.quick_ask_dialog is not None
    assert win.quick_ask_dialog.isVisible()
    assert len(win.quick_ask_dialog._suggestion_buttons) == 4
    win.quick_ask_dialog.reject()


def test_quick_ask_streams_reply_and_opens_full_chat(qtbot, tmp_path: Path) -> None:
    win, _repo, _theme = _window(qtbot, tmp_path)

    dialog = win.open_quick_ask()
    qtbot.addWidget(dialog)
    assert dialog.isVisible()
    assert len(dialog._suggestion_buttons) == 4
    first = dialog._suggestion_buttons[0].text()
    assert first == "Summarise my PC status"

    dialog._suggestion_buttons[0].click()
    qtbot.waitUntil(lambda: not dialog.busy, timeout=5000)

    assert dialog.user_texts() == [first]
    assert dialog.assistant_texts() == ["Vanakkam"]
    assert not dialog._suggestions.isVisible()

    dialog.open_chat_button.click()
    QApplication.processEvents()

    assert win.current_page == "chat"
    assert not dialog.isVisible()


def test_quick_ask_reports_missing_engine_when_cloud_is_off(
    qtbot, tmp_path: Path
) -> None:
    win, _repo, _theme = _window(qtbot, tmp_path, engine_enabled=False)

    dialog = win.open_quick_ask()
    qtbot.addWidget(dialog)
    dialog.send("Hello?")

    assert dialog._user_labels
    assert dialog._error.isVisible()
    assert "Lemonade is off" in dialog._error.text()
    assert not dialog.busy


def test_quick_ask_enter_sends_and_escape_closes(qtbot, tmp_path: Path) -> None:
    win, _repo, _theme = _window(qtbot, tmp_path)

    dialog = win.open_quick_ask()
    qtbot.addWidget(dialog)
    dialog.input.setPlainText("Explain recursion")
    qtbot.keyClick(dialog.input, Qt.Key.Key_Return)
    qtbot.waitUntil(lambda: not dialog.busy, timeout=5000)
    assert dialog.user_texts() == ["Explain recursion"]

    qtbot.keyClick(dialog, Qt.Key.Key_Escape)
    QApplication.processEvents()
    assert not dialog.isVisible()
