"""Settings page UX contract: two-pane shell, search, dirty chip and theme QSS."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QApplication, QFrame, QScrollArea, QWidget

from app.settings_repository import SettingsRepository
from app.ui.pages.settings_page import NAV_SECTIONS, SettingsPage
from app.ui.theme import DARK, LIGHT, build_qss

SAMPLE = """ui:
  theme: dark
  close_to_tray: true
  minimize_to_tray: true
  start_minimized: false
engine:
  enabled: true
  model: test-model
p2p:
  enabled: false
"""


def _page(qtbot, tmp_path: Path) -> tuple[SettingsPage, SettingsRepository]:
    path = tmp_path / "settings.yaml"
    path.write_text(SAMPLE, encoding="utf-8")
    repo = SettingsRepository(path, tmp_path / "backups")
    page = SettingsPage(repo, probe_engine=False)
    qtbot.addWidget(page)
    page.resize(1120, 780)
    page.show()
    QApplication.processEvents()
    return page, repo


def test_settings_builds_two_pane_shell_with_all_sections(qtbot, tmp_path: Path) -> None:
    page, _repo = _page(qtbot, tmp_path)

    assert page.objectName() == "settingsPage"
    assert isinstance(page, QWidget)
    assert page.findChild(QFrame, "settingsNavPanel") is not None
    assert page.findChild(QFrame, "settingsActionBar") is not None
    assert page.findChild(QScrollArea, "settingsScroll") is not None
    assert page._search_input.objectName() == "settingsSearch"
    assert page._search_input.accessibleName() == "Search settings"
    assert [key for key, _label, _description in NAV_SECTIONS] == list(page._sections)
    assert all(button.isEnabled() for button in page._nav_buttons.values())
    assert page._nav_buttons["general"].isChecked()


def test_nav_buttons_jump_to_sections_and_track_selection(qtbot, tmp_path: Path) -> None:
    page, _repo = _page(qtbot, tmp_path)
    bar = page._scroll.verticalScrollBar()
    assert bar.maximum() > 0, "all sections should live in one scroll workspace"

    positions: dict[str, int] = {}
    for key in ("general", "engine", "connections", "server", "p2p"):
        page._nav_buttons[key].click()
        QApplication.processEvents()

        assert page.current_section == key
        assert page._nav_buttons[key].isChecked()
        expected = max(0, min(page._sections[key].y() - 6, bar.maximum()))
        assert bar.value() == expected
        positions[key] = bar.value()

    assert positions["general"] < positions["engine"] < positions["p2p"]

    page._select_section("engine", scroll=False)
    assert page.current_section == "engine"
    assert page._nav_buttons["engine"].isChecked()


def test_search_filters_sections_and_cards(qtbot, tmp_path: Path) -> None:
    page, _repo = _page(qtbot, tmp_path)

    # Matches inside one card only: only that card stays visible.
    page._search_input.setText("API key")
    assert page._visible_sections() == ["engine"]
    assert [card.isVisible() for card in page._section_cards["engine"]] == [False, True]
    assert not page._nav_buttons["general"].isEnabled()
    assert page._nav_buttons["engine"].isEnabled()

    # Matches a section heading: every card in that section stays visible.
    page._search_input.setText("AI Engine")
    assert page._visible_sections() == ["engine"]
    assert all(card.isVisible() for card in page._section_cards["engine"])

    page._search_input.setText("not-a-real-setting")
    assert page._visible_sections() == []
    assert page._no_results.isVisible()
    assert "not-a-real-setting" in page._no_results.text()
    assert page._nav_empty.isVisible()
    assert all(not button.isEnabled() for button in page._nav_buttons.values())

    page._search_input.clear()
    assert len(page._visible_sections()) == len(NAV_SECTIONS)
    assert not page._no_results.isVisible()
    assert not page._nav_empty.isVisible()
    assert all(button.isEnabled() for button in page._nav_buttons.values())


def test_unsaved_changes_chip_tracks_staged_settings_and_clears_on_save(
    qtbot, tmp_path: Path
) -> None:
    page, repo = _page(qtbot, tmp_path)
    assert not page._dirty_chip.isVisible()

    page.set_theme_choice("light")
    assert page._dirty_chip.isVisible()
    page.set_theme_choice("dark")
    assert not page._dirty_chip.isVisible(), "reverting a change clears the chip"

    page._start_minimized.setChecked(True)
    assert page._dirty_chip.isVisible()
    assert page._dirty_chip.text() == "Unsaved changes"

    assert page.save() is True
    assert repo.get("ui.start_minimized") is True
    assert not page._dirty_chip.isVisible()


def test_status_lines_carry_semantic_tones(qtbot, tmp_path: Path) -> None:
    page, _repo = _page(qtbot, tmp_path)

    assert page._engine_status.text().startswith("Status: On")
    assert page._engine_status.property("state") == "ok"

    page._on_server_started("127.0.0.1:8421")
    assert page._server_status.property("state") == "ok"

    page._on_server_start_failed("port 8420 already in use")
    assert page._server_status.text().startswith("Status: Error")
    assert page._server_status.property("state") == "error"

    page._server_status.setText("Status: Starting...")
    assert page._server_status.property("state") == "warn"


def test_sync_engine_choice_updates_settings_from_chat_selector(qtbot, tmp_path: Path) -> None:
    page, repo = _page(qtbot, tmp_path)
    assert page._hardware_select.currentText() == "Auto"

    repo.update(
        {
            "engine.hardware": "npu",
            "engine.model": "maya-4b-GGUF",
            "engine.npu_model": "maya-4b-FLM",
        }
    )
    page.sync_engine_choice()
    assert page._hardware_select.currentText() == "NPU"
    assert page._model_name_label.text() == "Model: maya-4b-FLM"

    repo.update({"engine.hardware": "gpu", "engine.model": "maya-4b-v3-GGUF"})
    page.sync_engine_choice()
    assert page._hardware_select.currentText() == "GPU"
    assert page._model_name_label.text() == "Model: maya-4b-v3-GGUF"


def test_settings_theme_qss_covers_new_shell_in_dark_and_light() -> None:
    required_selectors = (
        "QWidget#settingsPage",
        "QFrame#settingsNavPanel",
        "QPushButton#settingsNavButton:checked",
        "QScrollArea#settingsScroll",
        "QFrame#settingsCard",
        'QLabel#settingsStatusLine[state="ok"]',
        'QLabel#settingsStatusLine[state="warn"]',
        'QLabel#settingsStatusLine[state="error"]',
        "QFrame#settingsActionBar",
        "QLabel#settingsDirtyChip",
        "QLabel#settingsQrCode",
        "QPushButton#settingsPrimaryButton",
    )
    for palette in (DARK, LIGHT):
        qss = build_qss(palette)
        for selector in required_selectors:
            assert selector in qss
        assert "settings_page_bg" not in qss
    assert build_qss(DARK) != build_qss(LIGHT)
