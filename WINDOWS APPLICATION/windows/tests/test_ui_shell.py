"""Phase 1/2 UI tests: shell navigation, theme + settings save, single instance."""

from __future__ import annotations

import uuid
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QFrame, QLabel

from app import __version__
from app.services.chat_service import ChatService
from app.settings_repository import SettingsError, SettingsRepository
from app.single_instance import SingleInstance
from app.ui.main_window import MayaMainWindow
from app.ui.pages.settings_page import SettingsPage
from app.ui.sidebar import NAV_ITEMS
from app.ui.theme import DARK, LIGHT, ThemeManager
from tests.fakes import FakeEngine


class _FakeWorldExplorer:
    running = False
    url = ""
    last_error = "test offline"

    def start(self) -> None:
        raise RuntimeError(self.last_error)


SAMPLE = """# test settings (keep me)
mode: offline

ui:
  theme: system      # keep this comment
  window_width: 1180
  window_height: 760
  minimize_to_tray: true
  close_to_tray: true
  start_minimized: false
"""


@pytest.fixture
def repo(tmp_path: Path) -> SettingsRepository:
    path = tmp_path / "settings.yaml"
    path.write_text(SAMPLE, encoding="utf-8")
    return SettingsRepository(path, tmp_path / "backups")


@pytest.fixture
def window(qtbot, repo: SettingsRepository, tmp_path: Path) -> MayaMainWindow:
    chat = ChatService(FakeEngine(), tmp_path / "chat_history.json", settings=repo)
    theme = ThemeManager(QApplication.instance(), "dark")
    win = MayaMainWindow(
        repository=repo,
        theme=theme,
        chat=chat,
        world_explorer=_FakeWorldExplorer(),
    )
    qtbot.addWidget(win)
    win.show()
    return win


def test_sidebar_has_all_eight_sections(window: MayaMainWindow) -> None:
    keys = tuple(key for key, _icon, _label in NAV_ITEMS)

    assert window.sidebar.keys() == keys
    assert len(keys) == 8
    assert "world_explorer" in keys


def test_navigation_switches_every_page(window: MayaMainWindow) -> None:
    for key, _icon, label in NAV_ITEMS:
        window.navigate(key)

        assert window.current_page == key
        assert window.sidebar.button(key).isChecked()
        assert window.page_title == label


def test_sidebar_click_navigates(qtbot, window: MayaMainWindow) -> None:
    qtbot.mouseClick(window.sidebar.button("monitor"), Qt.MouseButton.LeftButton)

    assert window.current_page == "monitor"


def test_voice_suggestion_opens_chat_prefilled(window: MayaMainWindow) -> None:
    """A 'Try Saying' chip on Voice opens Chat with the text ready to send."""
    voice = window.page("voice")
    assert voice is not None

    voice.suggested_prompt.emit("Open YouTube")

    assert window.current_page == "chat"
    chat = window.page("chat")
    assert chat is not None
    assert chat.composer.toPlainText() == "Open YouTube"


def test_voice_header_gear_opens_settings(window: MayaMainWindow) -> None:
    window.navigate("voice")
    voice = window.page("voice")
    assert voice is not None

    voice._settings_button.click()

    assert window.current_page == "settings"


def test_empty_voice_suggestion_does_not_navigate(window: MayaMainWindow) -> None:
    voice = window.page("voice")
    window.navigate("monitor")
    assert voice is not None

    voice.suggested_prompt.emit("")

    assert window.current_page == "monitor"


def test_status_chip_states(window: MayaMainWindow) -> None:
    window.set_status("Engine offline", "error")

    assert window.status_text == "Engine offline"
    assert window.status_state == "error"


def test_sidebar_branding_copy(window: MayaMainWindow) -> None:
    logo = window.sidebar.findChild(QLabel, "logo")
    assert logo is not None
    # Two-tone rich-text wordmark: white "MAYA" + cyan "AI".
    assert logo.textFormat() == Qt.TextFormat.RichText
    assert "#FFFFFF" in logo.text()
    assert "MAYA" in logo.text()
    assert "AI" in logo.text()

    hints = window.sidebar.findChildren(QLabel, "logoHint")
    assert [label.text() for label in hints] == [
        "Your Intelligent Assistant",
        f"v{__version__}",
    ]
    assert "LAN only" not in hints[1].text()


def test_header_shows_clock_before_status_chip(window: MayaMainWindow) -> None:
    header = window.findChild(QFrame, "header")
    clock = window.findChild(QLabel, "clockLabel")
    status = window.findChild(QLabel, "statusChip")
    assert header is not None and clock is not None and status is not None

    # Header stays 64px; the clock sits left of the status chip, no overflow.
    assert header.height() == 64
    assert clock.x() < status.x()
    assert clock.width() <= 300
    assert clock.height() <= 64
    assert clock.x() + clock.width() <= header.width()


def test_theme_switches_live(qtbot) -> None:
    app = QApplication.instance()
    theme = ThemeManager(app, "dark")

    assert theme.apply("dark") == "dark"
    assert DARK.background.lower() in app.styleSheet().lower()

    assert theme.apply("light") == "light"
    assert LIGHT.background.lower() in app.styleSheet().lower()
    assert theme.mode == "light"

    # Invalid names fall back to system, never crash.
    assert theme.apply("purple") in {"dark", "light"}


def test_window_uses_saved_size(qtbot, tmp_path: Path) -> None:
    path = tmp_path / "settings.yaml"
    path.write_text("ui:\n  window_width: 1280\n  window_height: 700\n", encoding="utf-8")
    repo = SettingsRepository(path, tmp_path / "backups")
    chat = ChatService(FakeEngine(), tmp_path / "chat_history.json")

    win = MayaMainWindow(repository=repo, chat=chat)
    qtbot.addWidget(win)

    assert win.width() >= 1280
    assert win.height() >= 700


def test_engine_switch_refreshes_open_chat_page(
    qtbot, window: MayaMainWindow, repo: SettingsRepository
) -> None:
    window.navigate("chat")
    settings = window.page("settings")

    qtbot.mouseClick(settings._engine_enable, Qt.MouseButton.LeftButton)

    assert repo.get("engine.enabled") is False
    assert window.status_text == "Lemonade off"
    assert settings._engine_status.text().startswith("Status: Off")


def test_settings_save_writes_yaml_and_backup(qtbot, window: MayaMainWindow, repo: SettingsRepository) -> None:
    window.navigate("settings")
    page = window.page("settings")
    assert isinstance(page, SettingsPage)

    page.set_theme_choice("light")
    page.set_startup_choices(close_to_tray=False, minimize_to_tray=True, start_minimized=True)

    assert page.save() is True

    assert repo.get("ui.theme") == "light"
    assert repo.get("ui.close_to_tray") is False
    assert repo.get("ui.start_minimized") is True
    assert repo.backups(), "a timestamped backup must exist"
    assert "# keep this comment" in repo.path.read_text(encoding="utf-8")
    assert "Saved" in page.status_text


def test_settings_save_reports_validation_error(qtbot, window: MayaMainWindow, repo: SettingsRepository, monkeypatch) -> None:
    window.navigate("settings")
    page = window.page("settings")
    assert isinstance(page, SettingsPage)

    def _boom(_changes):
        raise SettingsError("ui.theme: must be one of: dark, light, system")

    monkeypatch.setattr(repo, "update", _boom)

    assert page.save() is False
    assert "ui.theme" in page.status_text


def test_settings_no_changes_message(qtbot, window: MayaMainWindow) -> None:
    window.navigate("settings")
    page = window.page("settings")
    assert isinstance(page, SettingsPage)

    assert page.save() is True
    assert page.status_text == "No changes to save."


def test_single_instance_second_launch_activates_first(qtbot) -> None:
    key = f"maya-test-{uuid.uuid4().hex}"
    first = SingleInstance(key)
    second = SingleInstance(key)
    assert first.try_acquire() is True

    try:
        with qtbot.waitSignal(first.activated, timeout=3000):
            assert second.try_acquire() is False
    finally:
        second.close()
        first.close()
