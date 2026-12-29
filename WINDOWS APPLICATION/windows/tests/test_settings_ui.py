"""Settings page UX contract: grouped category boxes, focused drill-in, search, dirty chip and theme QSS."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QLabel,
    QPushButton,
    QScrollArea,
    QWidget,
)

from app.settings_repository import SettingsRepository
from app.ui.pages.settings_page import (
    NAV_SECTIONS,
    SETTINGS_HOME_GROUPS,
    GlyphTile,
    SettingsPage,
)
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


def test_settings_builds_boxed_category_list_with_clickable_rows(
    qtbot, tmp_path: Path
) -> None:
    page, _repo = _page(qtbot, tmp_path)
    row_count = sum(len(group[5]) for group in SETTINGS_HOME_GROUPS)

    assert page.objectName() == "settingsPage"
    assert isinstance(page, QWidget)
    groups = page.findChildren(QFrame, "settingsNavGroup")
    assert len(groups) == len(SETTINGS_HOME_GROUPS) == 8
    assert all(group.isVisible() for group in groups)
    assert row_count > len(SETTINGS_HOME_GROUPS) > 6
    assert len(page._nav_buttons) == row_count == 22
    assert page.findChild(QFrame, "settingsActionBar") is not None
    assert page.findChild(QScrollArea, "settingsScroll") is not None
    assert page.findChild(QWidget, "settingsIndexView").isVisible()
    assert not page.findChild(QWidget, "settingsDetailView").isVisible()
    assert page.findChild(QPushButton, "settingsBackButton") is not None
    assert page._search_input.objectName() == "settingsSearch"
    assert page._search_input.accessibleName() == "Search settings"
    assert [key for key, _label, _description in NAV_SECTIONS] == list(page._sections)
    assert len(page._card_keys) == sum(
        len(cards) for cards in page._section_cards.values()
    )
    assert all(
        (section, card_key) in page._card_keys
        for section, card_key, _group in page._row_targets.values()
    )
    assert all(button.isEnabled() for button in page._nav_buttons.values())
    assert not any(button.isChecked() for button in page._nav_buttons.values())
    assert all(button.height() >= 52 for button in page._nav_buttons.values())
    assert page._column.width() == page.width() - 48, "settings column fills full width"
    assert page._nav_scroll.verticalScrollBar().maximum() > 0
    assert len(page.findChildren(QLabel, "settingsNavGroupTitle")) == 8
    assert len(page.findChildren(QLabel, "settingsNavSubtitle")) == row_count
    assert len(page.findChildren(QLabel, "settingsNavChevron")) == row_count
    assert len(page.findChildren(QLabel, "settingsNavValue")) >= 16
    assert len(page.findChildren(GlyphTile)) >= len(SETTINGS_HOME_GROUPS) + row_count
    assert page._discard_button.isEnabled() is False
    assert page._save_button.isEnabled() is False


def test_home_rows_show_live_value_chips_and_tile_icons(qtbot, tmp_path: Path) -> None:
    page, _repo = _page(qtbot, tmp_path)

    assert page._nav_values["theme"].text() == "Dark"
    assert page._nav_values["close_to_tray"].text() == "On"
    assert page._nav_values["start_minimized"].text() == "Off"
    assert page._nav_values["security_pin"].text() == "Off"
    assert page._nav_values["engine_local"].text() == "On"
    assert page._nav_values["engine_cloud"].text() == "On"
    assert page._nav_values["connection_phone"].text() == "Off"
    assert page._nav_values["server_power"].text() == "Stopped"
    assert page._nav_values["p2p_direct"].text() == "Off"

    page.set_theme_choice("light")
    assert page._nav_values["theme"].text() == "Light"
    assert page._save_button.isEnabled() is True
    page._start_minimized.setChecked(True)
    assert page._nav_values["start_minimized"].text() == "On"
    assert page._nav_values["start_minimized"].property("state") == "on"

    page._discard_button.click()
    QApplication.processEvents()
    assert page._nav_values["theme"].text() == "Dark"
    assert page._nav_values["start_minimized"].text() == "Off"
    assert page._save_button.isEnabled() is False

    page._open_setting("engine_cloud")
    page._back_button.click()
    QApplication.processEvents()
    assert page._nav_values["theme"].text() == "Dark"


def test_category_rows_open_one_focused_card_at_a_time_and_back_returns_to_list(
    qtbot, tmp_path: Path
) -> None:
    page, _repo = _page(qtbot, tmp_path)
    assert page._index_view.isVisible()
    assert [key for key in page._sections if page._sections[key].isVisible()] == []
    group_titles = {group[0]: group[1] for group in SETTINGS_HOME_GROUPS}

    cases = (
        ("theme", "general", "appearance"),
        ("start_with_windows", "general", "startup"),
        ("native_self_test", "general", "native_core"),
        ("security_pin", "security", "pin"),
        ("security_hello", "security", "hello"),
        ("engine_cloud", "engine", "engine_cloud"),
        ("connection_wan", "connections", "wan_remote"),
        ("server_pairing", "server", "phone_server"),
        ("p2p_tunnel", "p2p", "p2p_tunnel"),
    )
    for row_id, section_key, card_key in cases:
        page._nav_buttons[row_id].click()
        QApplication.processEvents()

        assert page.current_row == row_id
        assert page.current_section == section_key
        assert page._nav_buttons[row_id].isChecked()
        assert page._detail_view.isVisible()
        assert not page._index_view.isVisible()
        visible = [k for k, section in page._sections.items() if section.isVisible()]
        assert visible == [section_key], "only the opened section stays on screen"
        visible_cards = [
            card for card in page._section_cards[section_key] if card.isVisible()
        ]
        assert visible_cards == [page._card_keys[(section_key, card_key)]]
        assert page._scroll.verticalScrollBar().value() == 0
        heading_text = page._section_headers[section_key][1].text()
        assert heading_text == group_titles[page._row_targets[row_id][2]]

        page._back_button.click()
        QApplication.processEvents()
        assert page.current_row is None
        assert page._index_view.isVisible()
        assert not page._detail_view.isVisible()
        assert all(section.isHidden() for section in page._sections.values())
        assert not any(button.isChecked() for button in page._nav_buttons.values())
        assert all(not card.isHidden() for card in page._card_keys.values())
        assert all(box.isVisible() for box in page._nav_groups.values())
        assert all(button.isVisible() for button in page._nav_buttons.values())

    page._select_section("engine", scroll=False)
    assert page.current_section == "engine"
    assert page.current_row is None
    assert page._section_headers["engine"][1].text() == "AI Engine"
    assert [k for k, section in page._sections.items() if section.isVisible()] == [
        "engine"
    ]
    assert all(card.isVisible() for card in page._section_cards["engine"])


def test_search_filters_category_boxes_and_rows_without_leaving_home(
    qtbot, tmp_path: Path
) -> None:
    page, _repo = _page(qtbot, tmp_path)

    page._search_input.setText("API key")
    assert page._index_view.isVisible()
    assert not page._detail_view.isVisible()
    assert page._visible_sections() == ["engine"]
    assert [gid for gid, box in page._nav_groups.items() if box.isVisible()] == [
        "engine"
    ]
    assert page._nav_buttons["engine_cloud"].isVisible()
    assert page._nav_buttons["engine_cloud"].isEnabled()
    assert not page._nav_buttons["engine_local"].isVisible()
    assert not page._nav_buttons["engine_local"].isEnabled()
    assert not page._nav_buttons["security_pin"].isEnabled()

    # Matches a single row inside a multi-row category.
    page._search_input.setText("Windows Hello")
    assert page._visible_sections() == ["security"]
    assert page._nav_buttons["security_hello"].isVisible()
    assert not page._nav_buttons["security_pin"].isVisible()
    assert not page._nav_buttons["security_voiceprint"].isVisible()

    # Matches the category title: every row in that category stays visible.
    page._search_input.setText("AI Engine")
    assert page._visible_sections() == ["engine"]
    assert page._nav_buttons["engine_local"].isVisible()
    assert page._nav_buttons["engine_cloud"].isVisible()

    page._search_input.setText("not-a-real-setting")
    assert page._visible_sections() == []
    assert page._no_results.isVisible()
    assert "not-a-real-setting" in page._no_results.text()
    assert not page._nav_scroll.isVisible()
    assert not any(box.isVisible() for box in page._nav_groups.values())
    assert page._index_view.isVisible()
    assert not page._detail_view.isVisible()

    page._search_input.clear()
    assert len(page._visible_sections()) == len(NAV_SECTIONS)
    assert not page._no_results.isVisible()
    assert page._nav_scroll.isVisible()
    assert all(box.isVisible() for box in page._nav_groups.values())
    assert all(button.isVisible() for button in page._nav_buttons.values())
    assert all(button.isEnabled() for button in page._nav_buttons.values())
    assert page._index_view.isVisible()
    assert not page._detail_view.isVisible()


def test_showing_settings_again_returns_to_the_list(qtbot, tmp_path: Path) -> None:
    page, _repo = _page(qtbot, tmp_path)

    page._open_setting("engine_cloud")
    assert page._detail_view.isVisible()
    page.hide()
    page.show()
    QApplication.processEvents()

    assert page._index_view.isVisible()
    assert not page._detail_view.isVisible()


def test_opening_search_result_clears_search_and_back_shows_full_list(
    qtbot, tmp_path: Path
) -> None:
    page, _repo = _page(qtbot, tmp_path)

    page._search_input.setText("API key")
    page._nav_buttons["engine_cloud"].click()
    QApplication.processEvents()

    assert page._detail_view.isVisible()
    assert page._search_input.text() == ""
    assert [card.isVisible() for card in page._section_cards["engine"]] == [False, True]

    page._back_button.click()
    QApplication.processEvents()
    assert page._index_view.isVisible()
    assert page._search_input.text() == ""
    assert len(page._visible_sections()) == len(NAV_SECTIONS)
    assert all(not card.isHidden() for card in page._section_cards["engine"])
    assert all(box.isVisible() for box in page._nav_groups.values())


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
    assert page._discard_button.isEnabled() is True

    assert page.save() is True
    assert repo.get("ui.start_minimized") is True
    assert not page._dirty_chip.isVisible()
    assert page._discard_button.isEnabled() is False


def test_discard_reloads_saved_values(qtbot, tmp_path: Path) -> None:
    page, repo = _page(qtbot, tmp_path)

    page.set_theme_choice("light")
    page._start_minimized.setChecked(True)
    assert page._dirty_chip.isVisible()
    assert page._discard_button.isEnabled()

    page._discard_button.click()
    QApplication.processEvents()

    assert not page._dirty_chip.isVisible()
    assert page._start_minimized.isChecked() is False
    assert page._theme_combo.currentData() == "dark"
    assert repo.get("ui.theme") == "dark"
    assert "discarded" in page.status_text.lower()


def test_sync_theme_mirrors_header_toggle_without_dirtying(qtbot, tmp_path: Path) -> None:
    page, _repo = _page(qtbot, tmp_path)

    page.sync_theme("light")

    assert page._theme_combo.currentData() == "light"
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


def test_sync_engine_choice_updates_settings_from_chat_selector(
    qtbot, tmp_path: Path
) -> None:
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
        "QFrame#settingsNavGroup",
        "QLabel#settingsNavGroupTitle",
        "QPushButton#settingsNavButton:checked",
        "QScrollArea#settingsScroll",
        "QScrollArea#settingsNavScroll",
        "QFrame#settingsCard",
        "QLabel#settingsNavSubtitle",
        "QLabel#settingsNavChevron",
        "QLabel#settingsNavValue",
        'QLabel#settingsNavValue[state="on"]',
        'QLabel#settingsNavValue[state="off"]',
        "QFrame#settingsNavDivider",
        "QPushButton#settingsBackButton",
        "QPushButton#settingsPrimaryButton:disabled",
        'QLabel#settingsStatusLine[state="ok"]',
        'QLabel#settingsStatusLine[state="warn"]',
        'QLabel#settingsStatusLine[state="error"]',
        "QFrame#settingsActionBar",
        "QLabel#settingsDirtyChip",
        "QLabel#settingsQrCode",
        "QPushButton#settingsPrimaryButton",
        "QLabel#pageSubtitle",
        "QPushButton#headerCommandButton",
        "QPushButton#headerThemeButton",
        "QFrame#overlayCard",
        "QLineEdit#paletteSearch",
        "QPushButton#quickAskChip",
        "QPushButton#quickAskSendButton",
    )
    for palette in (DARK, LIGHT):
        qss = build_qss(palette)
        for selector in required_selectors:
            assert selector in qss
        assert "settings_page_bg" not in qss
        assert "settingsNavPanel" not in qss
    assert build_qss(DARK) != build_qss(LIGHT)
