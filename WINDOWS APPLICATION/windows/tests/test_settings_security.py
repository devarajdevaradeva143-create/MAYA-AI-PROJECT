"""Settings → Security section: PIN, Windows Hello, voiceprint, watchdog, audit."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QApplication, QDialog, QMessageBox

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

SAMPLE_WITH_WATCHDOG = """ui:
  theme: dark
security:
  watchdog:
    idle_lock_minutes: 15
    max_session_minutes: 480
    voice_check_minutes: 30
"""


class FakeSecurity:
    """In-memory stand-in for SecurityService."""

    def __init__(
        self,
        *,
        pin_set: bool = False,
        locked: bool = False,
        enrolled: bool = False,
        variants: int = 0,
        alerts: list[dict] | None = None,
        face_status: dict | None = None,
        face_verify: dict | None = None,
    ) -> None:
        self.pin: str | None = "1234" if pin_set else None
        self.locked = bool(locked)
        self.enrolled = bool(enrolled)
        self.variants = variants
        self.alerts_list = list(alerts or [])
        self._face_status = dict(face_status or {"available": False})
        self._face_verify = dict(face_verify or {"ok": False})
        self.reload_calls = 0
        self.unlocked_with: list[str] = []
        self.open_settings_calls = 0
        self.voice_reset_calls = 0

    def reload(self) -> None:
        self.reload_calls += 1

    def pin_is_set(self) -> bool:
        return self.pin is not None

    def session_locked(self) -> bool:
        return self.locked

    def set_pin(self, pin: str, old_pin: str | None = None) -> str:
        if len(pin) < 4 or not pin.isdigit():
            return "PIN must be at least 4 digits."
        if self.pin is not None:
            if old_pin != self.pin:
                self.alerts_list.append(
                    {"timestamp": "2026-01-01 10:00:00", "detail": "Wrong PIN while changing PIN"}
                )
                return "Current PIN is wrong."
        self.pin = pin
        self.locked = True
        return "PIN set. Maya is now locked — you'll need it to start."

    def lock(self) -> str:
        if self.pin is None:
            return "No PIN set. Use 'maya security set-pin <pin>' first."
        self.locked = True
        return "Maya is locked."

    def unlock(self, method: str = "pin") -> str:
        self.locked = False
        self.unlocked_with.append(method)
        return f"Unlocked via {method}. Maya is ready."

    def alerts(self) -> list[dict]:
        return list(self.alerts_list)

    def voice_status(self) -> dict:
        return {"enrolled": self.enrolled, "variants": self.variants}

    def voice_reset(self) -> dict:
        self.voice_reset_calls += 1
        self.enrolled = False
        return {"ok": True}

    def face_status(self) -> dict:
        return dict(self._face_status)

    def face_verify(self) -> dict:
        return dict(self._face_verify)

    def open_face_settings(self) -> dict:
        self.open_settings_calls += 1
        return {"ok": True}


def _page(
    qtbot,
    tmp_path: Path,
    security: FakeSecurity | None = None,
    *,
    sample: str = SAMPLE,
) -> tuple[SettingsPage, SettingsRepository, FakeSecurity]:
    path = tmp_path / "settings.yaml"
    path.write_text(sample, encoding="utf-8")
    repo = SettingsRepository(path, tmp_path / "backups")
    sec = security or FakeSecurity()
    page = SettingsPage(repo, security=sec, probe_engine=False)
    qtbot.addWidget(page)
    page.resize(1120, 780)
    page.show()
    QApplication.processEvents()
    return page, repo, sec


def test_security_section_exists_and_starts_unprotected(qtbot, tmp_path: Path) -> None:
    page, _repo, _sec = _page(qtbot, tmp_path)

    keys = [key for key, _label, _desc in NAV_SECTIONS]
    assert "security" in keys
    assert keys == list(page._sections)
    assert page._nav_buttons["security_pin"].isEnabled()
    assert all(page._nav_buttons[row_id].isEnabled() for row_id in page._nav_group_rows["security"])
    assert len(page._section_cards["security"]) >= 5

    assert page._pin_status.text().startswith("Status: Off")
    assert page._pin_status.property("state") == "warn"
    assert page._security_pin_btn.text() == "Set PIN"
    assert not page._security_lock_btn.isEnabled()
    assert page._security_old_pin_row.isHidden()
    assert page._voiceprint_status.text() == "Status: Not enrolled"
    assert not page._voiceprint_reset_btn.isEnabled()
    assert page._security_audit_view.toPlainText() == "No security alerts recorded."
    assert page._security_audit_view.isReadOnly()


def test_security_section_is_searchable(qtbot, tmp_path: Path) -> None:
    page, _repo, _sec = _page(qtbot, tmp_path)

    page._search_input.setText("voiceprint")
    visible = page._visible_sections()
    assert "security" in visible
    assert "engine" not in visible
    page._search_input.clear()


def test_set_and_change_pin_validates_confirmation_and_current_pin(
    qtbot, tmp_path: Path
) -> None:
    page, _repo, sec = _page(qtbot, tmp_path)

    page._security_pin_input.setText("1234")
    page._security_pin_confirm.setText("9999")
    page._security_pin_btn.click()
    assert sec.pin is None
    assert "match" in page._security_pin_msg.text().lower()
    assert page._security_pin_msg.property("state") == "error"

    page._security_pin_input.setText("12")
    page._security_pin_confirm.setText("12")
    page._security_pin_btn.click()
    assert sec.pin is None
    assert "4" in page._security_pin_msg.text()

    page._security_pin_input.setText("1234")
    page._security_pin_confirm.setText("1234")
    page._security_pin_btn.click()
    assert sec.pin == "1234"
    assert page._security_pin_msg.property("state") == "ok"
    assert "PIN lock on" in page._pin_status.text()
    assert "locked" in page._pin_status.text()
    assert page._pin_status.property("state") == "ok"
    assert page._security_pin_btn.text() == "Change PIN"
    assert page._security_lock_btn.isEnabled()
    assert not page._security_old_pin_row.isHidden()
    assert page._security_pin_input.text() == ""
    assert page._security_pin_confirm.text() == ""

    # Unlocking externally shows as unlocked on the next refresh.
    sec.locked = False
    page._refresh_security_state()
    assert "unlocked" in page._pin_status.text()

    # Changing requires the current PIN and refreshes the audit card on failure.
    page._security_pin_input.setText("5678")
    page._security_pin_confirm.setText("5678")
    page._security_pin_btn.click()
    assert sec.pin == "1234"
    assert "current pin" in page._security_pin_msg.text().lower()
    assert "Wrong PIN" not in page._security_audit_view.toPlainText()

    page._security_old_pin_input.setText("0000")
    page._security_pin_btn.click()
    assert sec.pin == "1234"
    assert "wrong" in page._security_pin_msg.text().lower()
    assert page._security_pin_msg.property("state") == "error"
    assert "Wrong PIN" in page._security_audit_view.toPlainText()

    sec.locked = False
    page._security_old_pin_input.setText("1234")
    page._security_pin_btn.click()
    assert sec.pin == "5678"
    assert page._security_pin_msg.property("state") == "ok"
    assert page._security_old_pin_input.text() == ""


def test_lock_now_locks_and_show_event_refreshes_state(qtbot, tmp_path: Path) -> None:
    sec = FakeSecurity(pin_set=True, locked=False)
    page, _repo, _sec = _page(qtbot, tmp_path, sec)
    assert "unlocked" in page._pin_status.text()
    assert page._security_lock_btn.isEnabled()

    page._security_lock_btn.click()
    assert sec.locked is True
    assert "locked" in page._pin_status.text()
    assert page._security_pin_msg.property("state") == "ok"

    # An external unlock (e.g. another window) is picked up when the page shows.
    sec.locked = False
    page.hide()
    page.show()
    QApplication.processEvents()
    assert "unlocked" in page._pin_status.text()


def test_windows_hello_check_verify_and_settings(qtbot, tmp_path: Path) -> None:
    sec = FakeSecurity(
        pin_set=True,
        locked=True,
        face_status={"available": True, "error": None},
        face_verify={"ok": True},
    )
    page, _repo, _sec = _page(qtbot, tmp_path, sec)

    page._hello_check_btn.click()
    qtbot.waitUntil(
        lambda: "Available" in page._hello_status.text() and page._hello_check_btn.isEnabled(),
        timeout=3000,
    )
    assert page._hello_status.property("state") == "ok"
    assert page._hello_msg.property("state") == "ok"

    page._hello_verify_btn.click()
    assert sec.unlocked_with == ["face"]
    assert sec.locked is False
    assert "unlocked" in page._pin_status.text()
    assert page._hello_msg.property("state") == "ok"
    assert "Windows Hello" in page._hello_msg.text()

    page._hello_settings_btn.click()
    assert sec.open_settings_calls == 1
    assert "sign-in settings" in page._hello_msg.text().lower()

    # Unavailable hardware is reported honestly (warn tone, never an error crash).
    sec._face_status = {"available": False, "error": "Windows Hello face is not set up."}
    page._hello_check_btn.click()
    qtbot.waitUntil(
        lambda: "Not available" in page._hello_status.text()
        and page._hello_check_btn.isEnabled(),
        timeout=3000,
    )
    assert page._hello_status.property("state") == "warn"
    assert "not set up" in page._hello_msg.text()


def test_voiceprint_enroll_reset_and_status(qtbot, tmp_path: Path, monkeypatch) -> None:
    sec = FakeSecurity(enrolled=True, variants=3)
    page, _repo, _sec = _page(qtbot, tmp_path, sec)
    assert "Enrolled" in page._voiceprint_status.text()
    assert "3 phrase variant" in page._voiceprint_status.text()
    assert page._voiceprint_status.property("state") == "ok"
    assert page._voiceprint_reset_btn.isEnabled()

    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    page._voiceprint_reset_btn.click()
    assert sec.voice_reset_calls == 1
    assert page._voiceprint_status.text() == "Status: Not enrolled"
    assert page._voiceprint_msg.property("state") == "ok"
    assert not page._voiceprint_reset_btn.isEnabled()

    class _FakeWizard:
        class DialogCode:
            Accepted = int(QDialog.DialogCode.Accepted)

        def __init__(self, security, parent=None) -> None:
            self.security = security

        def exec(self) -> int:
            self.security.enrolled = True
            self.security.variants = 2
            return self.DialogCode.Accepted

    monkeypatch.setattr("app.ui.voiceprint_wizard.VoiceprintWizard", _FakeWizard)
    page._voiceprint_enroll_btn.click()
    assert sec.enrolled is True
    assert "Enrolled" in page._voiceprint_status.text()
    assert page._voiceprint_msg.text() == "Voiceprint enrolled."
    assert page._voiceprint_reset_btn.isEnabled()


def test_watchdog_minutes_load_save_and_dirty_chip(qtbot, tmp_path: Path) -> None:
    page, repo, _sec = _page(qtbot, tmp_path, sample=SAMPLE_WITH_WATCHDOG)
    assert page._watchdog_idle.value() == 15
    assert page._watchdog_session.value() == 480
    assert page._watchdog_voice.value() == 30
    assert page._watchdog_idle.suffix() == " min"
    assert page._watchdog_idle.specialValueText() == "Off"
    assert not page._dirty_chip.isVisible()

    page._watchdog_idle.setValue(20)
    page._watchdog_voice.setValue(0)
    assert page._dirty_chip.isVisible()

    assert page.save() is True
    assert repo.get("security.watchdog.idle_lock_minutes") == 20
    assert repo.get("security.watchdog.max_session_minutes") == 480
    assert repo.get("security.watchdog.voice_check_minutes") == 0
    assert not page._dirty_chip.isVisible()


def test_watchdog_defaults_are_not_written_when_untouched(qtbot, tmp_path: Path) -> None:
    page, repo, _sec = _page(qtbot, tmp_path)
    assert page._watchdog_idle.value() == 0
    assert page._watchdog_session.value() == 0
    assert page._watchdog_voice.value() == 0
    assert not any(key.startswith("security.watchdog") for key in page._changes())

    assert page.save() is True
    assert page.status_text == "No changes to save."
    assert "security" not in repo.plain()

    page._watchdog_session.setValue(120)
    assert page._dirty_chip.isVisible()
    assert page.save() is True
    assert repo.get("security.watchdog.max_session_minutes") == 120
    assert "security" in repo.plain()


def test_security_theme_qss_covers_new_widgets() -> None:
    required = (
        "QWidget#settingsPage QSpinBox",
        "QPushButton#settingsDangerButton",
        "QPushButton#ghostNeo:checked",
        "QFrame#micPill[state=\"locked\"]",
        "QPlainTextEdit#voiceTranscript",
    )
    for palette in (DARK, LIGHT):
        qss = build_qss(palette)
        for selector in required:
            assert selector in qss
