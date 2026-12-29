"""Voice page security: PIN / Windows Hello lock and voiceprint gate."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog

from app.ui.pages.voice_page import VoicePage
from tests.test_voice_page import BlockingVoice, FakeVoice, FakeWake


class FakeSecurity:
    """In-memory stand-in for SecurityService on the Voice page."""

    def __init__(
        self,
        *,
        pin_set: bool = False,
        locked: bool = False,
        enrolled: bool = False,
        challenge: dict | None = None,
    ) -> None:
        self.pin = "1234" if pin_set else None
        self.locked = bool(locked)
        self.enrolled = bool(enrolled)
        self.challenge = dict(challenge or {"ok": True})
        self.challenge_calls = 0
        self.unlock_calls: list[str] = []
        self.lock_calls = 0
        self.reload_calls = 0

    def reload(self) -> None:
        self.reload_calls += 1

    def pin_is_set(self) -> bool:
        return self.pin is not None

    def session_locked(self) -> bool:
        return self.locked

    def voice_status(self) -> dict:
        return {"enrolled": self.enrolled, "variants": 2 if self.enrolled else 0}

    def voice_challenge(self, seconds: int = 5) -> dict:
        self.challenge_calls += 1
        return dict(self.challenge)

    def lock(self) -> str:
        self.lock_calls += 1
        self.locked = True
        return "Maya is locked."

    def unlock(self, method: str = "pin") -> str:
        self.unlock_calls.append(method)
        self.locked = False
        return f"Unlocked via {method}. Maya is ready."


def test_security_controls_are_hidden_without_a_service(qtbot) -> None:
    page = VoicePage(voice=FakeVoice(), wake=FakeWake())
    qtbot.addWidget(page)
    page.show()

    assert page._security_chip.isHidden()
    assert page._security_button.isHidden()
    assert page._voice_verify_button.isHidden()
    assert page._mic_text.text() == "Tap to speak"
    assert page._wake_label.property("state") == "ok"


def test_pin_locked_page_blocks_orb_and_unlock_restores_voice(
    qtbot, monkeypatch
) -> None:
    security = FakeSecurity(pin_set=True, locked=True)
    voice = BlockingVoice()
    page = VoicePage(voice=voice, wake=FakeWake(), security=security)
    qtbot.addWidget(page)
    page.show()

    assert page._security_chip.text() == "🔒 Locked"
    assert page._security_chip.property("state") == "error"
    assert page._security_button.text() == "🔓 Unlock"
    assert page._mic_text.text() == "Locked"
    assert page._mic_pill.property("state") == "locked"
    assert page._voice_verify_button.isHidden()

    qtbot.mouseClick(page._orb, Qt.MouseButton.LeftButton)
    assert page._listening is False
    assert "locked" in page._transcripts[-1][1].lower()

    class _FakeLockDialog:
        def __init__(self, sec, parent=None) -> None:
            self.sec = sec

        def exec(self) -> int:
            self.sec.unlock("pin")
            return int(QDialog.DialogCode.Accepted)

    monkeypatch.setattr("app.ui.lock_screen.LockScreen", _FakeLockDialog)
    page._security_button.click()
    assert security.locked is False
    assert security.unlock_calls == ["pin"]
    assert page._security_chip.text() == "🔒 Protected · PIN"
    assert page._security_chip.property("state") == "ok"
    assert page._security_button.text() == "🔒 Lock"
    assert page._mic_text.text() == "Tap to speak"

    qtbot.mouseClick(page._orb, Qt.MouseButton.LeftButton)
    assert page._listening is True
    voice.release.set()
    qtbot.waitUntil(lambda: page._listening is False, timeout=3000)
    assert page._transcripts[-1] == ("assistant", "hello Maya")


def test_lock_button_locks_and_voiceprint_button_unlocks(qtbot) -> None:
    security = FakeSecurity(pin_set=True, locked=False, enrolled=True)
    page = VoicePage(voice=FakeVoice(), wake=FakeWake(), security=security)
    qtbot.addWidget(page)
    page.show()

    assert page._security_chip.text() == "🔒 Protected · voiceprint"
    assert page._voice_verify_button.isHidden()

    page._security_button.click()
    assert security.lock_calls == 1
    assert page._security_chip.text() == "🔒 Locked"
    assert page._security_button.text() == "🔓 Unlock"
    assert page._voice_verify_button.isVisible()

    page._voice_verify_button.click()
    qtbot.waitUntil(
        lambda: security.challenge_calls == 1
        and "voice" in security.unlock_calls
        and not page._verifying_voice,
        timeout=3000,
    )
    assert security.locked is False
    assert page._security_chip.property("state") == "ok"
    assert page._mic_text.text() == "Tap to speak"
    assert page._voice_verify_button.isHidden()


def test_voiceprint_only_gates_until_verified_then_remembers(qtbot) -> None:
    security = FakeSecurity(pin_set=False, locked=False, enrolled=True)
    voice = BlockingVoice()
    page = VoicePage(voice=voice, wake=FakeWake(), security=security)
    qtbot.addWidget(page)
    page.show()

    assert page._security_locked() is True
    assert page._security_chip.text() == "🔒 Locked"
    assert page._security_button.text() == "🎙 Verify voice"
    assert page._mic_text.text() == "Locked"

    page._on_orb_clicked()
    assert page._verifying_voice is True
    assert page._mic_text.text() == "Checking voice…"
    qtbot.waitUntil(
        lambda: security.challenge_calls == 1
        and page._voice_verified
        and page._listening,
        timeout=3000,
    )
    assert page._security_chip.text() == "🔒 Protected · voiceprint"
    assert page._security_chip.property("state") == "ok"
    assert security.unlock_calls == []  # no PIN: voiceprint is verified locally
    voice.release.set()
    qtbot.waitUntil(lambda: page._listening is False, timeout=3000)

    # While verified, the next click starts listening without another challenge.
    voice.release.clear()
    page._on_orb_clicked()
    assert page._listening is True
    assert security.challenge_calls == 1
    voice.release.set()
    qtbot.waitUntil(lambda: page._listening is False, timeout=3000)

    # Manual lock re-arms the local voiceprint gate.
    page._security_button.click()
    assert security.lock_calls == 0
    assert page._security_locked() is True
    assert page._security_chip.text() == "🔒 Locked"
    assert page._security_chip.property("state") == "error"
    assert page._security_button.text() == "🎙 Verify voice"
    assert page._mic_text.text() == "Locked"


def test_voiceprint_challenge_failure_keeps_page_locked(qtbot) -> None:
    security = FakeSecurity(
        pin_set=False,
        locked=False,
        enrolled=True,
        challenge={"ok": False, "error": "Voice check failed. 4 attempt(s) left."},
    )
    page = VoicePage(voice=FakeVoice(), wake=FakeWake(), security=security)
    qtbot.addWidget(page)
    page.show()

    page._on_orb_clicked()
    qtbot.waitUntil(
        lambda: security.challenge_calls == 1 and not page._verifying_voice,
        timeout=3000,
    )
    assert page._security_locked() is True
    assert page._listening is False
    assert page._security_chip.text() == "🔒 Locked"
    assert page._security_chip.property("state") == "error"
    assert page._mic_text.text() == "Locked"
    assert "not verified" in page._transcripts[-1][1].lower()
    assert "4 attempt" in page._transcripts[-1][1]


def test_locked_page_blocks_start_listening_and_wake_start(qtbot, monkeypatch) -> None:
    security = FakeSecurity(pin_set=True, locked=True)
    wake = FakeWake()
    voice = BlockingVoice()
    page = VoicePage(voice=voice, wake=wake, security=security)
    qtbot.addWidget(page)
    page.show()

    page._start_listening()
    assert page._listening is False

    page._on_mode_change(page._mode_combo.findData("natural"))
    assert wake.name_wake_started is False
    assert "paused" in page._transcripts[-1][1].lower()

    class _FakeLockDialog:
        def __init__(self, sec, parent=None) -> None:
            self.sec = sec

        def exec(self) -> int:
            self.sec.unlock("pin")
            return int(QDialog.DialogCode.Accepted)

    monkeypatch.setattr("app.ui.lock_screen.LockScreen", _FakeLockDialog)
    page._security_button.click()
    assert security.locked is False
    # Natural mode resumes wake listening once the page is unlocked.
    assert wake.name_wake_started is True


def test_unprotected_service_shows_warning_chip(qtbot) -> None:
    security = FakeSecurity()
    page = VoicePage(voice=FakeVoice(), wake=FakeWake(), security=security)
    qtbot.addWidget(page)
    page.show()

    assert page._security_chip.text() == "🔓 Unprotected"
    assert page._security_chip.property("state") == "warn"
    assert page._security_button.isHidden()
    assert page._voice_verify_button.isHidden()
    assert page._security_locked() is False
    page._on_orb_clicked()
    qtbot.waitUntil(
        lambda: not page._listening
        and any(role == "assistant" for role, _text in page._transcripts),
        timeout=3000,
    )
    assert ("user", "hello Maya") in page._transcripts
    assert all("locked" not in text.lower() for _role, text in page._transcripts)
