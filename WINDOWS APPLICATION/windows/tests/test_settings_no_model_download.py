"""Settings must not offer model downloads; models are installed outside the app."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QPushButton

from app.settings_repository import SettingsRepository
from app.ui.pages.settings_page import SettingsPage


def _make_page(qtbot, tmp_path: Path) -> SettingsPage:
    path = tmp_path / "settings.yaml"
    path.write_text(
        "engine:\n  enabled: true\n  model: test-model\n", encoding="utf-8"
    )
    repo = SettingsRepository(path, tmp_path / "backups")
    page = SettingsPage(repo, probe_engine=False)
    qtbot.addWidget(page)
    return page


def test_settings_has_no_model_download_controls(qtbot, tmp_path: Path) -> None:
    page = _make_page(qtbot, tmp_path)

    assert not hasattr(page, "_model_manager")
    assert not hasattr(page, "_engine_download_btn")
    button_texts = [button.text().strip().lower() for button in page.findChildren(QPushButton)]
    assert not any("download" in text for text in button_texts)


def test_missing_model_shows_a_hint_without_a_download_button(
    qtbot, tmp_path: Path
) -> None:
    page = _make_page(qtbot, tmp_path)

    page._apply_engine_health(True, "test-model", "not downloaded", "")

    assert "Model not downloaded" in page._engine_status.text()
    assert "Lemonade" in page._engine_status.text()
