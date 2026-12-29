"""Voice page: transcript log, PTT wiring and the neon control bar."""

from __future__ import annotations

import threading

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QLabel, QPushButton

from app.ui.pages.voice_page import VoicePage
from app.ui.widgets.glass import BackgroundWidget


class FakeVoice:
    listen_seconds = 1
    is_speaking = False

    def __init__(self, transcript: str = "hello Maya") -> None:
        self.transcript = transcript
        self.spoken: list[str] = []

    def listen_once(self, seconds: int, lang: str) -> str:
        return self.transcript

    def speak(self, text: str, **_kwargs) -> None:
        self.spoken.append(text)


class BlockingVoice(FakeVoice):
    """Blocks in `listen_once` until the test releases the worker."""

    def __init__(self, transcript: str = "hello Maya") -> None:
        super().__init__(transcript)
        self.release = threading.Event()

    def listen_once(self, seconds: int, lang: str) -> str:
        assert self.release.wait(timeout=5)
        return self.transcript


class FakeWake:
    def __init__(self) -> None:
        self.name_wake_started = False
        self.name_wake_stopped = False
        self.stopped = False

    def listen(self, seconds: int) -> None:
        pass

    def status(self) -> dict[str, bool]:
        return {"clap": True, "name": True}

    def start_name_wake(self) -> None:
        self.name_wake_started = True

    def stop_name_wake(self) -> None:
        self.name_wake_stopped = True

    def stop(self) -> None:
        self.stopped = True


class FakeRepository:
    def __init__(self, data: dict | None = None) -> None:
        self.data = dict(data or {})
        self.writes: list[dict] = []

    def get(self, key: str, default=None):
        return self.data.get(key, default)

    def update(self, changes: dict):
        self.writes.append(dict(changes))
        self.data.update(changes)
        return None


class FakeChat:
    def __init__(self, *, engine_enabled: bool = True, cloud_available: bool = False) -> None:
        self.engine_enabled = engine_enabled
        self.cloud_available = cloud_available
        self.local_messages: list[str] = []
        self.cloud_messages: list[str] = []

    def stream(self, text: str):
        self.local_messages.append(text)
        yield "Hello from local Maya"

    def stream_cloud(self, text: str):
        self.cloud_messages.append(text)
        yield "Hello from cloud Maya"

    def cancel(self) -> None:
        pass


@pytest.fixture
def page(qtbot):
    p = VoicePage()
    qtbot.addWidget(p)
    return p


def test_transcript_appends_via_signal(page: VoicePage) -> None:
    # emitted the same way the wake worker does it; must not raise
    page.transcript_added.emit("user", "hello maya")
    assert "user: hello maya" in page._transcript_view.toPlainText()


def test_transcript_keeps_last_ten(page: VoicePage) -> None:
    for i in range(14):
        page._append_transcript_local("user", f"line {i}")
    text = page._transcript_view.toPlainText()
    assert "line 13" in text
    assert "line 3" not in text
    assert len(page._transcripts) == 10
    assert page._transcripts[0] == ("user", "line 4")


def test_push_to_talk_sends_transcript_to_local_chat(qtbot) -> None:
    voice = FakeVoice()
    chat = FakeChat()
    page = VoicePage(voice=voice, wake=FakeWake(), chat=chat)
    qtbot.addWidget(page)

    page._listen_worker()

    assert chat.local_messages == ["hello Maya"]
    assert chat.cloud_messages == []
    assert voice.spoken == ["Hello from local Maya"]
    assert page._transcripts[-1] == ("assistant", "Hello from local Maya")


def test_push_to_talk_uses_cloud_when_local_engine_is_off(qtbot) -> None:
    voice = FakeVoice()
    chat = FakeChat(engine_enabled=False, cloud_available=True)
    page = VoicePage(voice=voice, wake=FakeWake(), chat=chat)
    qtbot.addWidget(page)

    page._listen_worker()

    assert chat.local_messages == []
    assert chat.cloud_messages == ["hello Maya"]
    assert voice.spoken == ["Hello from cloud Maya"]
    assert page._transcripts[-1] == ("assistant", "Hello from cloud Maya")


def test_background_widget_paints_fallback_when_asset_missing(qtbot) -> None:
    # No bg_maya.png bundled → BackgroundWidget still constructs and paints
    # its navy-gradient fallback without raising.
    voice = VoicePage(voice=FakeVoice(), wake=FakeWake())
    qtbot.addWidget(voice)
    voice.resize(900, 640)

    assert isinstance(voice._bg, BackgroundWidget)
    snapshot = voice.grab()
    # Painted at least the requested size (test fonts can raise minimums).
    assert not snapshot.isNull(), (
        f"size={voice.size()} min={voice.minimumSize()} "
        f"hint={voice.minimumSizeHint()} grabbed={snapshot.size()}"
    )
    assert snapshot.width() >= 900, (
        f"size={voice.size()} min={voice.minimumSize()} "
        f"hint={voice.minimumSizeHint()} grabbed={snapshot.size()}"
    )


def test_orb_click_starts_then_stops_listening(qtbot) -> None:
    voice = BlockingVoice()
    page = VoicePage(voice=voice, wake=FakeWake())
    qtbot.addWidget(page)
    page.show()

    # First click (through the orb widget's own mouse handling) → listening.
    qtbot.mouseClick(page._orb, Qt.MouseButton.LeftButton)
    assert page._listening is True
    assert page._mic_text.text() == "Listening…"
    assert not page._mic_hint.isHidden()
    assert page._orb.is_listening() is True

    # Second click → stop request; the worker is released and winds down.
    qtbot.mouseClick(page._orb, Qt.MouseButton.LeftButton)
    assert page._listen_cancelled is True
    assert page._mic_text.text() == "Tap to speak"
    assert page._mic_hint.isHidden()
    voice.release.set()
    qtbot.waitUntil(lambda: page._listening is False, timeout=3000)
    assert page._orb.is_listening() is False


def test_voice_off_blocks_the_orb(qtbot) -> None:
    page = VoicePage(voice=FakeVoice(), wake=FakeWake())
    qtbot.addWidget(page)

    page._voice_button.click()  # toggle Voice off
    assert page._voice_enabled is False
    assert page._voice_value.text() == "Off"
    assert page._mic_text.text() == "Voice off"

    page._on_orb_clicked()
    assert page._listening is False
    assert page._transcripts[-1] == (
        "system",
        "Voice is off — turn Voice on in the control bar.",
    )

    page._voice_button.click()  # back on
    assert page._voice_enabled is True
    assert page._voice_value.text() == "On"
    assert page._mic_text.text() == "Tap to speak"


def test_try_saying_card_stays_inside_the_page(qtbot) -> None:
    from PySide6.QtCore import QPoint

    from app.ui.widgets.glass import TrySayingCard

    page = VoicePage(voice=FakeVoice(), wake=FakeWake())
    qtbot.addWidget(page)
    page.resize(1316, 850)
    page.show()
    qtbot.wait(20)

    scroll = page._try_card.parentWidget().parentWidget()
    assert scroll.width() == TrySayingCard.CARD_WIDTH
    right_edge = scroll.mapTo(page, QPoint(scroll.width(), 0)).x()
    assert right_edge <= page.width()
    assert page._try_card.width() <= TrySayingCard.CARD_WIDTH


def test_try_saying_chip_emits_suggested_prompt(qtbot) -> None:
    page = VoicePage(voice=FakeVoice(), wake=FakeWake())
    qtbot.addWidget(page)
    emitted: list[str] = []
    page.suggested_prompt.connect(emitted.append)

    chips = page._try_card.findChildren(QPushButton)
    assert len(chips) == len(page._try_card.DEFAULT_ITEMS)
    chips[0].click()

    # Plain text, no quotes — what main_window will feed into the chat.
    assert emitted == ["What is the weather today?"]


def test_volume_slider_round_trips_the_setting(qtbot) -> None:
    repo = FakeRepository({"voice.tts.volume": 42})
    page = VoicePage(voice=FakeVoice(), wake=FakeWake(), repository=repo)
    qtbot.addWidget(page)

    # Initial value read from the repository.
    assert page._volume_slider.value() == 42
    assert page._volume_value.text() == "42%"

    # Dragging updates the % live…
    page._volume_slider.setValue(70)
    assert page._volume_value.text() == "70%"

    # …and releasing the slider persists `voice.tts.volume`.
    page._volume_slider.sliderReleased.emit()
    assert repo.data["voice.tts.volume"] == 70
    assert repo.writes[-1] == {"voice.tts.volume": 70}


def test_mode_combo_writes_wake_enabled_and_drives_the_adapter(qtbot) -> None:
    repo = FakeRepository({"wake.enabled": True})
    wake = FakeWake()
    page = VoicePage(voice=FakeVoice(), wake=wake, repository=repo)
    qtbot.addWidget(page)

    assert page._mode_combo.currentData() == "natural"
    assert page._mode_button.isChecked() is True

    # Manual → wake.enabled persisted as False, listener stopped.
    page._mode_combo.setCurrentIndex(1)
    assert page._mode_combo.currentData() == "manual"
    assert repo.data["wake.enabled"] is False
    assert wake.name_wake_stopped is True
    assert wake.stopped is True
    assert page._mode_button.isChecked() is False

    # Natural → wake.enabled persisted as True, listener started.
    page._mode_combo.setCurrentIndex(0)
    assert repo.data["wake.enabled"] is True
    assert wake.name_wake_started is True
    assert page._mode_button.isChecked() is True


def test_voice_header_has_brand_clock_and_settings_gear(qtbot) -> None:
    page = VoicePage(voice=FakeVoice(), wake=FakeWake())
    qtbot.addWidget(page)
    page.show()

    assert page.findChild(QFrame, "neonFrame") is not None
    assert page.findChild(QFrame, "pageHeaderBar") is not None
    brand = page.findChild(QLabel, "headerBrand")
    assert brand is not None and "MAYA" in brand.text() and "AI" in brand.text()
    subtitle = page.findChild(QLabel, "headerSubtitle")
    assert subtitle is not None and subtitle.text() == "Your Intelligent Assistant"
    assert page._header_online.text() == "Online"
    assert page._page_clock.objectName() == "pageClock"
    assert page._page_clock.text() != ""

    requested: list[bool] = []
    page.settings_requested.connect(lambda: requested.append(True))
    page._settings_button.click()
    assert requested == [True]


def test_voice_setup_drawer_toggles_and_keeps_secondary_controls(qtbot) -> None:
    page = VoicePage(voice=FakeVoice(), wake=FakeWake())
    qtbot.addWidget(page)

    assert page._drawer.isHidden()

    page._setup_button.click()
    assert not page._drawer.isHidden()
    # Secondary controls survived the redesign.
    assert page._engine_combo.count() == 4
    assert page._tts_button is not None
    assert page._wake_label is not None
    assert page._transcript_view.isReadOnly()

    page._setup_button.click()
    assert page._drawer.isHidden()
