"""Voice page — immersive neon home: orb, waveform, controls, setup drawer.

Layout follows the 58075.png mockup: full-bleed background inside a glowing
neon frame, top header bar (Maya logo + brand + subtitle + online/date/settings
pill), centred hero (waveform + floating mic orb + status pill), the
"Try Saying" card on the right, a bottom control bar (Voice / Language /
Volume / Mode), the "Just Speak..." tagline, and a hidden "Voice setup" drawer
that keeps the secondary controls (TTS engine, TTS test, wake status,
transcript log) reachable without cluttering the hero.

Control honesty:
- Voice  → gates push-to-talk STT (session state; Off = the orb will not
           record and says so in the transcript).
- Mode   → real `wake.enabled` setting: Natural starts the wake adapter's
           name-wake loop, Manual stops it (persisted for next launch).
- Volume → real `voice.tts.volume` setting (settings repository), shown live.
- Language / TTS engine → existing STT language + TTS engine handlers.
- Security → when a SecurityService is wired in, an app PIN (or an enrolled
  voiceprint without a PIN) gates the orb, listening and wake start; the footer
  chip/buttons show the lock state and unlock through PIN, Windows Hello or a
  voiceprint challenge.
"""

from __future__ import annotations

import threading
from collections import deque
from typing import Any

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from app.services.chat_service import ChatService
from app.services.security_service import SecurityService
from app.services.voice_service import VoiceAdapter, VoiceError
from app.services.wake_service import WakeAdapter
from app.settings_repository import SettingsRepository
from app.ui.theme import NEON_CYAN, neon_rgba
from app.ui.widgets.glass import (
    BackgroundWidget,
    ClockLabel,
    GlassPanel,
    MayaAvatar,
    MicOrbWidget,
    TrySayingCard,
    WaveformWidget,
    WaveGlyph,
    mic_icon,
    speaker_icon,
    wave_icon,
)
from app.ui.widgets.glyphs import glyph_icon
from app.ui.workers import VoiceChallengeWorker

_ENGINE_LABELS = (
    ("Auto (best)", "auto"),
    ("Kuyil — fast, Tanglish OK", "kuyil"),
    ("Piper — natural, Tamil only", "piper"),
    ("Windows SAPI", "sapi"),
)

_CIRCLE_SIZE = QSize(56, 56)


class _CircleIconButton(QPushButton):
    """56x56 circle icon button (Voice / Language / Volume / Mode).

    Qt 6.8's first layout pass sizes a widget from its ``sizeHint``, which
    for a glyph-only button is ~44x26 — that shrinks the fixed 44x44 box
    and defeats the QSS ``border-radius`` (square icons in the control
    bar).  Reporting the fixed size from ``sizeHint`` keeps the button a
    perfect circle through show, resize and shrink.
    """

    def __init__(self, text: str, parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self.setFixedSize(_CIRCLE_SIZE)

    def sizeHint(self) -> QSize:  # noqa: N802 - Qt signature
        return _CIRCLE_SIZE

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - Qt signature
        return _CIRCLE_SIZE


class VoicePage(QWidget):
    """Maya voice UI: immersive orb home, controls, wake status and transcript."""

    transcript_added = Signal(str, str)  # role, text
    suggested_prompt = Signal(str)  # a "Try Saying" chip was picked (plain text)
    settings_requested = Signal()  # header gear clicked (wired to Settings page)
    _listen_finished = Signal()  # emitted when a PTT listen cycle ends

    def __init__(self, voice: VoiceAdapter | None = None, wake: WakeAdapter | None = None,
                 chat: ChatService | None = None, parent: QWidget | None = None,
                 repository: SettingsRepository | None = None,
                 security: SecurityService | None = None) -> None:
        super().__init__(parent)
        self._voice = voice or VoiceAdapter()
        self._wake = wake or WakeAdapter()
        self._chat = chat
        self._repository = repository
        self._security = security
        self._voice_verified = False
        self._verifying_voice = False
        self._verify_listen_after = False
        self._voice_worker: VoiceChallengeWorker | None = None
        self._engine = self._read_engine()
        self._listen_cancelled = False
        self._listening = False
        self._stopping = False
        self._voice_enabled = True
        self._chat_active = False
        # Mode reflects the persisted `wake.enabled` setting; the wake
        # listener itself only starts/stops on an explicit Mode change.
        self._mode = "natural" if self._read_flag("wake.enabled", True) else "manual"
        self._initial_volume = max(0, min(100, self._read_int("voice.tts.volume", 100)))
        self._last_volume = self._initial_volume or 100
        self._listen_finished.connect(self._on_listen_finished)

        # Transcript log (last 10 entries, local only)
        self._transcripts: deque[tuple[str, str]] = deque(maxlen=10)

        # Debounced write for the volume slider (drag → one settings write).
        self._volume_timer = QTimer(self)
        self._volume_timer.setSingleShot(True)
        self._volume_timer.setInterval(400)
        self._volume_timer.timeout.connect(self._commit_volume)

        # Wake-status polling timer
        self._wake_timer = QTimer(self)
        self._wake_timer.timeout.connect(self._poll_wake)
        self._wake_timer.start(1500)  # poll every 1.5 s

        # Connect wake events to transcript
        self._wake_events: list[dict[str, Any]] = []
        self._wake.listen(seconds=0)  # just to init

        self._build_ui()
        self._update_ui()

    # -- ui -----------------------------------------------------------

    def _build_ui(self) -> None:
        self.setObjectName("pageImmersive")
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(0)

        # Full-bleed background behind the floating content.
        self._bg = BackgroundWidget(self)
        grid.addWidget(self._bg, 0, 0)

        content = QWidget()
        content.setObjectName("pageImmersive")
        grid.addWidget(content, 0, 0)  # same cell → stacked on top

        # Glowing neon frame around the whole page (mockup 58075.png).
        outer = QVBoxLayout(content)
        outer.setContentsMargins(16, 14, 16, 14)
        outer.setSpacing(0)
        self._frame = QFrame()
        self._frame.setObjectName("neonFrame")
        outer.addWidget(self._frame)

        layout = QVBoxLayout(self._frame)
        layout.setContentsMargins(18, 14, 18, 12)
        layout.setSpacing(10)

        # --- top header: logo + brand + online/clock/settings pill ---
        layout.addWidget(self._build_header())

        # --- middle: centred hero + right "Try Saying" card ---
        mid = QHBoxLayout()
        mid.setSpacing(16)
        mid.addStretch(1)
        mid.addLayout(self._build_hero())
        mid.addStretch(1)
        mid.addLayout(self._build_suggestions())
        layout.addLayout(mid, 1)

        # --- bottom row: control bar (left) + "Just Speak..." tagline (right) ---
        bottom = QHBoxLayout()
        bottom.setSpacing(16)
        self._control_bar = self._build_control_bar()
        bottom.addWidget(self._control_bar, 1)
        tag_widget = QWidget()
        tag_widget.setLayout(self._build_tagline())
        bottom.addWidget(tag_widget, 0, Qt.AlignmentFlag.AlignBottom)
        layout.addLayout(bottom)

        # --- footer: drawer toggle + security controls ---
        layout.addLayout(self._build_footer())

        # --- hidden "Voice setup" drawer (floats above the bar when open) ---
        self._drawer = GlassPanel(self)
        self._build_drawer()
        self._drawer.hide()

        # Wire up transcript signals
        self.transcript_added.connect(self._append_transcript_local)

    def _build_header(self) -> QFrame:
        """Top bar (mockup 58075.png): logo + brand + online/date/gear pill."""
        bar = QFrame()
        bar.setObjectName("pageHeaderBar")
        row = QHBoxLayout(bar)
        row.setContentsMargins(14, 10, 14, 10)
        row.setSpacing(12)

        logo = MayaAvatar(bar, 48)
        names = QVBoxLayout()
        names.setContentsMargins(0, 0, 0, 0)
        names.setSpacing(0)
        self._header_brand = QLabel(
            f'<span style="color:#FFFFFF">MAYA</span> '
            f'<span style="color:{NEON_CYAN}">AI</span>'
        )
        self._header_brand.setObjectName("headerBrand")
        self._header_brand.setAccessibleName("MAYA AI")
        self._header_subtitle = QLabel("Your Intelligent Assistant")
        self._header_subtitle.setObjectName("headerSubtitle")
        names.addWidget(self._header_brand)
        names.addWidget(self._header_subtitle)
        row.addWidget(logo)
        row.addLayout(names)
        row.addStretch(1)

        pill = QFrame()
        pill.setObjectName("statusPill")
        pill_row = QHBoxLayout(pill)
        pill_row.setContentsMargins(14, 6, 8, 6)
        pill_row.setSpacing(10)

        dot = QLabel("●")
        dot.setObjectName("onlineDot")
        self._header_online = QLabel("Online")
        self._header_online.setObjectName("headerOnline")
        sep = QFrame()
        sep.setObjectName("headerSeparator")
        sep.setFixedSize(1, 18)
        self._page_clock = ClockLabel(pill)
        self._page_clock.setObjectName("pageClock")
        self._page_clock.setFixedWidth(215)
        self._page_clock.setToolTip("Current date and time")
        self._settings_button = QPushButton()
        self._settings_button.setIcon(glyph_icon("gear", "#FFFFFF", 18))
        self._settings_button.setIconSize(QSize(18, 18))
        self._settings_button.setObjectName("gearButton")
        self._settings_button.setFixedSize(32, 32)
        self._settings_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._settings_button.setAccessibleName("Open settings")
        self._settings_button.setToolTip("Open Settings")
        self._settings_button.clicked.connect(
            lambda _checked=False: self.settings_requested.emit()
        )

        pill_row.addWidget(dot)
        pill_row.addWidget(self._header_online)
        pill_row.addWidget(sep)
        pill_row.addWidget(self._page_clock)
        pill_row.addWidget(self._settings_button)
        row.addWidget(pill)
        return bar

    def _build_hero(self) -> QVBoxLayout:
        """Brand line, tagline, waveform+orb hero, mic pill and hint."""
        hero = QVBoxLayout()
        hero.setSpacing(6)
        hero.addStretch(1)

        brand_row = QWidget()
        brand_row.setObjectName("brandRow")
        brand_lay = QHBoxLayout(brand_row)
        brand_lay.setContentsMargins(0, 0, 0, 0)
        brand_lay.setSpacing(10)
        brand_lay.addStretch(1)
        brand_lay.addWidget(WaveGlyph(brand_row, 46, 34))
        self._brand = QLabel(f'MAYA <span style="color:{NEON_CYAN}">AI</span>')
        self._brand.setObjectName("neonBrand")
        self._brand.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._brand.setAccessibleName("MAYA AI")
        brand_lay.addWidget(self._brand)
        brand_lay.addStretch(1)
        hero.addWidget(brand_row)

        self._tagline = QLabel("Speak naturally · Get instant answers")
        self._tagline.setObjectName("neonTagline")
        self._tagline.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hero.addWidget(self._tagline)

        # Waveform with the mic orb floating centred on top of it.
        hero_box = QWidget()
        hero_grid = QGridLayout(hero_box)
        hero_grid.setContentsMargins(0, 0, 0, 0)
        hero_grid.setSpacing(0)
        self._waveform = WaveformWidget()
        self._waveform.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        self._orb = MicOrbWidget(size=200)
        self._orb.clicked.connect(self._on_orb_clicked)
        hero_grid.addWidget(self._waveform, 0, 0)
        hero_grid.addWidget(self._orb, 0, 0, Qt.AlignmentFlag.AlignCenter)
        hero_box.setMinimumHeight(220)
        hero.addWidget(hero_box)

        # Mic pill: glyph + live status ("Tap to speak" / "Listening…").
        self._mic_pill = QFrame()
        self._mic_pill.setObjectName("micPill")
        self._mic_pill.setFixedHeight(52)
        self._mic_pill.setFixedWidth(320)
        pill_row = QHBoxLayout(self._mic_pill)
        pill_row.setContentsMargins(24, 0, 24, 0)
        pill_row.setSpacing(10)
        pill_row.addStretch(1)
        self._pill_icon = WaveGlyph(self._mic_pill, 22, 16)
        pill_row.addWidget(self._pill_icon)
        self._mic_text = QLabel("Tap to speak")
        self._mic_text.setObjectName("micPillText")
        pill_row.addWidget(self._mic_text)
        pill_row.addStretch(1)
        hero.addWidget(self._mic_pill, 0, Qt.AlignmentFlag.AlignCenter)

        self._mic_hint = QLabel("Tap to stop")
        self._mic_hint.setObjectName("micHint")
        self._mic_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._mic_hint.hide()
        hero.addWidget(self._mic_hint, 0, Qt.AlignmentFlag.AlignCenter)

        hero.addStretch(1)
        return hero

    def _build_suggestions(self) -> QVBoxLayout:
        """Right-hand column: the fixed 320px 'Try Saying' card.

        Wrapped in a frameless scroll area so the column can shrink on
        short windows instead of pushing the footer off the page; with
        room to spare it shows at its natural height (no scrollbar).
        """
        column = QVBoxLayout()
        column.addStretch(1)
        self._try_card = TrySayingCard()
        self._try_card.suggestion_chosen.connect(self.suggested_prompt.emit)
        card_scroll = QScrollArea()
        card_scroll.setWidgetResizable(True)
        card_scroll.setFixedWidth(TrySayingCard.CARD_WIDTH)
        card_scroll.setFrameShape(QFrame.Shape.NoFrame)
        card_scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        card_scroll.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        card_scroll.setWidget(self._try_card)
        column.addWidget(card_scroll, 0, Qt.AlignmentFlag.AlignRight)
        column.addStretch(1)
        return column

    def _build_control_bar(self) -> QFrame:
        """Bottom bar: Voice / Language / Volume / Mode with separators."""
        bar = QFrame()
        bar.setObjectName("controlBar")
        bar.setMaximumWidth(880)
        row = QHBoxLayout(bar)
        row.setContentsMargins(18, 12, 18, 12)
        row.setSpacing(10)

        # 1. Voice — checkable toggle for push-to-talk (STT).
        voice_group, voice_lay = self._control_group()
        self._voice_button = self._circle_button(
            "", "Turn the microphone (push-to-talk) on or off", "Voice"
        )
        self._voice_button.setCheckable(True)
        self._voice_button.setChecked(True)
        self._voice_button.setIconSize(QSize(30, 30))
        self._set_voice_button_icon(True)
        self._voice_button.toggled.connect(self._set_voice_button_icon)
        self._voice_button.clicked.connect(self._on_voice_toggled)
        voice_lay.addWidget(self._voice_button, 0, Qt.AlignmentFlag.AlignHCenter)
        voice_lay.addWidget(self._control_label("Voice"), 0, Qt.AlignmentFlag.AlignHCenter)
        self._voice_value = self._control_value("On")
        voice_lay.addWidget(self._voice_value, 0, Qt.AlignmentFlag.AlignHCenter)
        row.addWidget(voice_group, 1)
        row.addWidget(self._control_separator())

        # 2. Language — the existing STT language combo (adapter wiring kept).
        lang_group, lang_lay = self._control_group()
        lang_icon = self._circle_button(
            "文A", "Choose the language Maya listens in", "Speech language"
        )
        lang_icon.setStyleSheet("padding: 0px; font-size: 17px; font-weight: 700;")
        lang_icon.clicked.connect(self._show_language_menu)
        lang_lay.addWidget(lang_icon, 0, Qt.AlignmentFlag.AlignHCenter)
        lang_lay.addWidget(self._control_label("Language"), 0, Qt.AlignmentFlag.AlignHCenter)
        self._lang_combo = QComboBox()
        self._lang_combo.setObjectName("neoCombo")
        self._lang_combo.addItem("English", "en")
        self._lang_combo.addItem("Tamil", "ta")
        self._lang_combo.setFixedWidth(140)
        self._lang_combo.setFixedHeight(28)
        self._lang_combo.setAccessibleName("Speech language")
        self._lang_combo.setToolTip("Language Maya listens in (offline STT)")
        self._selected_lang = str(self._lang_combo.currentData() or "en")
        self._lang_combo.currentIndexChanged.connect(self._on_lang_change)
        lang_lay.addWidget(self._lang_combo, 0, Qt.AlignmentFlag.AlignHCenter)
        row.addWidget(lang_group, 1)
        row.addWidget(self._control_separator())

        # 3. Volume — speaker icon (mute), live % and the TTS volume slider.
        volume_group, volume_lay = self._control_group()
        self._volume_button = self._circle_button(
            "", "Mute or unmute Maya's voice", "Mute voice output"
        )
        self._volume_button.setIcon(speaker_icon(NEON_CYAN, 30))
        self._volume_button.setIconSize(QSize(28, 28))
        self._volume_button.clicked.connect(self._on_volume_icon)
        volume_lay.addWidget(self._volume_button, 0, Qt.AlignmentFlag.AlignHCenter)
        volume_lay.addWidget(self._control_label("Volume"), 0, Qt.AlignmentFlag.AlignHCenter)
        self._volume_value = self._control_value(f"{self._initial_volume}%")
        volume_lay.addWidget(self._volume_value, 0, Qt.AlignmentFlag.AlignHCenter)
        self._volume_slider = QSlider(Qt.Orientation.Horizontal)
        self._volume_slider.setObjectName("neoSlider")
        self._volume_slider.setRange(0, 100)
        self._volume_slider.setValue(self._initial_volume)
        self._volume_slider.setFixedWidth(120)
        self._volume_slider.setFixedHeight(16)
        self._volume_slider.setAccessibleName("Text-to-speech volume")
        self._volume_slider.setToolTip("Maya's speaking volume (saved as voice.tts.volume)")
        self._volume_slider.valueChanged.connect(self._on_volume_changed)
        self._volume_slider.sliderReleased.connect(self._commit_volume)
        volume_lay.addWidget(self._volume_slider, 0, Qt.AlignmentFlag.AlignHCenter)
        row.addWidget(volume_group, 1)
        row.addWidget(self._control_separator())

        # 4. Mode — Natural (wake active) vs Manual (tap-the-orb only).
        mode_group, mode_lay = self._control_group()
        self._mode_button = self._circle_button(
            "", "Toggle Natural / Manual listening", "Listening mode"
        )
        self._mode_button.setProperty("role", "mode")
        self._mode_button.setCheckable(True)
        self._mode_button.setChecked(self._mode == "natural")
        self._mode_button.setIconSize(QSize(28, 28))
        self._set_mode_button_icon(self._mode == "natural")
        self._mode_button.toggled.connect(self._set_mode_button_icon)
        self._mode_button.clicked.connect(self._on_mode_button_clicked)
        mode_lay.addWidget(self._mode_button, 0, Qt.AlignmentFlag.AlignHCenter)
        mode_lay.addWidget(self._control_label("Mode"), 0, Qt.AlignmentFlag.AlignHCenter)
        self._mode_combo = QComboBox()
        self._mode_combo.setObjectName("neoCombo")
        self._mode_combo.addItem("Natural", "natural")
        self._mode_combo.addItem("Manual", "manual")
        self._mode_combo.setFixedWidth(140)
        self._mode_combo.setFixedHeight(28)
        self._mode_combo.setCurrentIndex(0 if self._mode == "natural" else 1)
        self._mode_combo.setAccessibleName("Listening mode")
        self._mode_combo.setToolTip(
            "Natural: wake word active. Manual: tap the orb only"
        )
        self._mode_combo.currentIndexChanged.connect(self._on_mode_change)
        mode_lay.addWidget(self._mode_combo, 0, Qt.AlignmentFlag.AlignHCenter)
        row.addWidget(mode_group, 1)

        return bar

    def _build_tagline(self) -> QHBoxLayout:
        """Bottom-right 'Just Speak... I'm Here for You ♥' block (mockup)."""
        tag_row = QHBoxLayout()
        tag_row.setSpacing(10)
        tag_row.addWidget(WaveGlyph(self, 30, 24), 0, Qt.AlignmentFlag.AlignVCenter)
        self._voice_tagline = QLabel(
            "Just Speak...<br>"
            f"I'm Here for You <span style=\"color:{NEON_CYAN}\">♥</span>"
        )
        self._voice_tagline.setObjectName("voiceTagline")
        self._voice_tagline.setAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )
        tag_row.addWidget(self._voice_tagline, 0, Qt.AlignmentFlag.AlignVCenter)
        return tag_row

    def _build_footer(self) -> QHBoxLayout:
        """Drawer toggle + security controls (bottom left)."""
        foot = QHBoxLayout()
        foot.setContentsMargins(0, 2, 0, 0)
        foot.setSpacing(8)

        self._setup_button = QPushButton("Voice setup")
        self._setup_button.setObjectName("ghostNeo")
        self._setup_button.setCheckable(True)
        self._setup_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._setup_button.setAccessibleName("Voice setup")
        self._setup_button.setToolTip(
            "Show or hide the TTS engine, wake status and transcript log"
        )
        self._setup_button.clicked.connect(self._toggle_drawer)
        foot.addWidget(self._setup_button)

        # Security controls (hidden unless a SecurityService is wired in).
        self._security_chip = QLabel("Unprotected")
        self._security_chip.setObjectName("neoChip")
        self._security_chip.setProperty("state", "warn")
        self._security_chip.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._security_chip.setFixedHeight(26)
        foot.addSpacing(4)
        foot.addWidget(self._security_chip)

        self._security_button = QPushButton("Unlock")
        self._security_button.setObjectName("ghostNeo")
        self._security_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._security_button.setAccessibleName("Voice security lock or unlock")
        self._security_button.clicked.connect(self._on_security_button_clicked)
        foot.addWidget(self._security_button)

        self._voice_verify_button = QPushButton("Verify voice")
        self._voice_verify_button.setObjectName("ghostNeo")
        self._voice_verify_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._voice_verify_button.setAccessibleName("Verify voiceprint")
        self._voice_verify_button.setToolTip("Say your enrolled phrase to unlock voice")
        self._voice_verify_button.clicked.connect(self._on_voice_verify_clicked)
        foot.addWidget(self._voice_verify_button)

        foot.addStretch(1)
        return foot

    def _build_drawer(self) -> None:
        """Secondary controls: TTS engine + test, wake status, transcripts."""
        panel = QVBoxLayout(self._drawer)
        panel.setContentsMargins(16, 14, 16, 14)
        panel.setSpacing(10)

        top = QHBoxLayout()
        top.setSpacing(10)
        engine_caption = QLabel("TTS engine:")
        engine_caption.setObjectName("glassCardHint")
        top.addWidget(engine_caption)

        # TTS engine selector (Kuyil / Piper / SAPI)
        self._engine_combo = QComboBox()
        self._engine_combo.setObjectName("neoCombo")
        for label, value in _ENGINE_LABELS:
            self._engine_combo.addItem(label, value)
        index = self._engine_combo.findData(self._engine)
        self._engine_combo.setCurrentIndex(index if index >= 0 else 0)
        self._engine_combo.setFixedWidth(210)
        self._engine_combo.setAccessibleName("Text-to-speech engine")
        self._engine_combo.setToolTip("Voice Maya speaks with")
        self._engine_combo.currentIndexChanged.connect(self._on_engine_change)
        top.addWidget(self._engine_combo)

        # TTS test button
        self._tts_button = QPushButton("TTS Test")
        self._tts_button.setObjectName("ghostNeo")
        self._tts_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._tts_button.setFixedSize(96, 32)
        self._tts_button.setToolTip("Speak a test sentence in the selected language")
        self._tts_button.setAccessibleName("Test text-to-speech")
        self._tts_button.clicked.connect(self._on_tts_test)
        top.addWidget(self._tts_button)

        top.addStretch(1)

        # Wake status chip (polled from the wake adapter).
        self._wake_label = QLabel("Wake: clap enabled, name pending")
        self._wake_label.setObjectName("statusChip")
        self._wake_label.setFixedHeight(24)
        top.addWidget(self._wake_label)
        panel.addLayout(top)

        bottom = QHBoxLayout()
        bottom.setSpacing(10)
        self._transcript_label = QLabel("Last 10 transcripts")
        self._transcript_label.setObjectName("glassCardHint")
        self._transcript_label.setAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop
        )
        bottom.addWidget(self._transcript_label)

        self._transcript_view = QPlainTextEdit()
        self._transcript_view.setObjectName("voiceTranscript")
        self._transcript_view.setReadOnly(True)
        self._transcript_view.setMaximumHeight(96)
        self._transcript_view.setPlainText("")
        self._transcript_view.setAccessibleName("Last 10 transcripts")
        bottom.addWidget(self._transcript_view, 1)
        panel.addLayout(bottom)

    # -- widget helpers ------------------------------------------------

    @staticmethod
    def _control_group() -> tuple[QWidget, QVBoxLayout]:
        group = QWidget()
        lay = QVBoxLayout(group)
        lay.setContentsMargins(6, 2, 6, 2)
        lay.setSpacing(2)
        return group, lay

    @staticmethod
    def _control_label(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("controlLabel")
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        return label

    @staticmethod
    def _control_value(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("controlValue")
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        return label

    def _set_voice_button_icon(self, checked: bool) -> None:
        color = "#FFFFFF" if checked else "#A3A3A3"
        self._voice_button.setIcon(wave_icon(color, 30))

    def _set_mode_button_icon(self, checked: bool) -> None:
        del checked
        self._mode_button.setIcon(mic_icon("#EDEDED", 28))

    @staticmethod
    def _circle_button(text: str, tooltip: str, accessible: str) -> QPushButton:
        button = _CircleIconButton(text)
        button.setObjectName("circleIcon")
        button.setStyleSheet("padding: 0px;")
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setToolTip(tooltip)
        button.setAccessibleName(accessible)
        return button

    @staticmethod
    def _control_separator() -> QWidget:
        separator = QWidget()
        separator.setFixedWidth(1)
        separator.setFixedHeight(92)
        separator.setStyleSheet(f"background: {neon_rgba(NEON_CYAN, 0.25)};")
        return separator

    # -- drawer -------------------------------------------------------

    def _toggle_drawer(self, checked: bool) -> None:
        if checked:
            self._setup_button.setText("Hide setup")
            self._drawer.show()
            self._drawer.raise_()
            self._position_drawer()
        else:
            self._setup_button.setText("Voice setup")
            self._drawer.hide()

    def _position_drawer(self) -> None:
        """Float the drawer just above the footer row (it is layout-free)."""
        drawer = getattr(self, "_drawer", None)
        if drawer is None or not drawer.isVisible():
            return
        if self._setup_button.width() == 0:  # layout not run yet
            QTimer.singleShot(0, self._position_drawer)
            return
        margin = 34
        gap = 10
        width = self.width() - 2 * margin
        if width <= 0:
            return
        height = drawer.sizeHint().height()
        anchor = self._setup_button.mapTo(self, self._setup_button.rect().topLeft())
        top = anchor.y() - gap - height
        drawer.setGeometry(margin, max(0, top), width, height)

    def resizeEvent(self, event: Any) -> None:  # noqa: N802 - Qt signature
        super().resizeEvent(event)
        self._position_drawer()

    def showEvent(self, event: Any) -> None:  # noqa: N802 - Qt signature
        self._refresh_security_ui()
        super().showEvent(event)

    def closeEvent(self, event: Any) -> None:  # noqa: N802 - Qt signature
        self.shutdown()
        super().closeEvent(event)

    def shutdown(self) -> None:
        """Wait for a pending voiceprint challenge before the page is destroyed."""
        worker = self._voice_worker
        if worker is not None and worker.isRunning():
            worker.wait(5000)
        self._voice_worker = None

    # -- security -----------------------------------------------------

    def _voiceprint_enrolled(self) -> bool:
        if self._security is None:
            return False
        try:
            vs = self._security.voice_status()
        except Exception:  # noqa: BLE001 - status must never crash the page
            return False
        return bool(vs.get("enrolled")) if isinstance(vs, dict) else False

    def _pin_is_set(self) -> bool:
        if self._security is None:
            return False
        try:
            return bool(self._security.pin_is_set())
        except Exception:  # noqa: BLE001 - fail closed only when known
            return False

    def _security_locked(self) -> bool:
        """True while the Voice page must stay gated behind a security factor."""
        if self._security is None:
            return False
        try:
            if self._security.session_locked():
                return True
        except Exception:  # noqa: BLE001 - a broken store must not crash voice
            return False
        # Voiceprint-only protection (no PIN): gate until verified in this session.
        if not self._pin_is_set() and self._voiceprint_enrolled():
            return not self._voice_verified
        return False

    def _refresh_security_ui(self) -> None:
        """Sync the footer security chip/buttons and the mic pill lock state."""
        if self._security is None:
            self._security_chip.hide()
            self._security_button.hide()
            self._voice_verify_button.hide()
            self._refresh_mic_ui()
            return
        try:
            reload_fn = getattr(self._security, "reload", None)
            if callable(reload_fn):
                reload_fn()
        except Exception:  # noqa: BLE001 - never block the page
            pass
        pin_set = self._pin_is_set()
        enrolled = self._voiceprint_enrolled()
        locked = self._security_locked()
        protected = pin_set or enrolled

        if locked:
            state, chip_text = "error", "Locked"
        elif protected:
            state, chip_text = "ok", "Protected"
        else:
            state, chip_text = "warn", "Unprotected"
        if protected and not locked:
            chip_text += " · voiceprint" if enrolled else " · PIN"
        self._security_chip.setText(chip_text)
        if self._security_chip.property("state") != state:
            self._security_chip.setProperty("state", state)
            self._security_chip.style().unpolish(self._security_chip)
            self._security_chip.style().polish(self._security_chip)
        self._security_chip.setVisible(True)

        if locked:
            self._security_button.setVisible(True)
            if pin_set:
                self._security_button.setText("Unlock")
                self._security_button.setToolTip(
                    "Unlock Maya with your PIN or Windows Hello"
                )
            else:
                self._security_button.setText("Verify voice")
                self._security_button.setToolTip(
                    "Say your enrolled phrase to unlock voice"
                )
            self._security_button.setEnabled(not self._verifying_voice)
            self._voice_verify_button.setVisible(pin_set and enrolled)
            self._voice_verify_button.setEnabled(not self._verifying_voice)
        elif protected:
            self._security_button.setVisible(True)
            self._security_button.setText("Lock")
            self._security_button.setToolTip("Lock Maya's voice controls")
            self._security_button.setEnabled(True)
            self._voice_verify_button.hide()
        else:
            self._security_button.hide()
            self._voice_verify_button.hide()
        self._refresh_mic_ui()

    def _on_security_button_clicked(self) -> None:
        if self._security is None or self._verifying_voice:
            return
        if self._security_locked():
            if self._pin_is_set():
                self._prompt_unlock()
            else:
                self._start_voice_challenge(listen_after=False)
            return
        if self._pin_is_set():
            try:
                msg = str(self._security.lock())
            except Exception as exc:  # noqa: BLE001 - show, never crash the page
                msg = str(exc)
            self.transcript_added.emit("system", msg)
        else:
            self._voice_verified = False
            self.transcript_added.emit(
                "system", "Voice locked — verify your voice to talk."
            )
        self._refresh_security_ui()

    def _on_voice_verify_clicked(self) -> None:
        if self._security is None or self._verifying_voice:
            return
        self._start_voice_challenge(listen_after=False)

    def _prompt_unlock(self) -> None:
        from PySide6.QtWidgets import QDialog

        from app.ui.lock_screen import LockScreen

        dialog = LockScreen(self._security, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.transcript_added.emit("system", "Unlocked. Maya is ready.")
        self._refresh_security_ui()
        if not self._security_locked() and self._mode == "natural":
            self._start_wake()

    def _start_voice_challenge(self, *, listen_after: bool) -> None:
        if self._security is None or self._verifying_voice:
            return
        self._verifying_voice = True
        self._verify_listen_after = bool(listen_after)
        worker = VoiceChallengeWorker(self._security, 5, self)
        worker.result.connect(self._on_voice_challenge_done)
        worker.finished.connect(lambda w=worker: self._release_voice_worker(w))
        self._voice_worker = worker
        self.transcript_added.emit(
            "system", "Voice check — say your enrolled phrase…"
        )
        self._refresh_security_ui()
        try:
            worker.start()
        except Exception as exc:  # noqa: BLE001 - thread pool refusal is rare
            self._voice_worker = None
            self._verifying_voice = False
            self._verify_listen_after = False
            self.transcript_added.emit("system", f"Voice check error: {exc}")
            self._refresh_security_ui()
            worker.deleteLater()

    def _on_voice_challenge_done(self, result: Any) -> None:
        self._verifying_voice = False
        listen_after = self._verify_listen_after
        self._verify_listen_after = False
        ok = isinstance(result, dict) and bool(result.get("ok"))
        if ok:
            if self._pin_is_set():
                try:
                    self._security.unlock("voice")
                except Exception:  # noqa: BLE001 - verification still succeeded
                    pass
            self._voice_verified = True
            self.transcript_added.emit("system", "Voiceprint verified.")
            self._refresh_security_ui()
            if not self._security_locked() and self._mode == "natural":
                self._start_wake()
            if listen_after and self._voice_enabled and not self._security_locked():
                if not self._listening:
                    self._start_listening()
        else:
            err = result.get("error") if isinstance(result, dict) else result
            self.transcript_added.emit(
                "system", f"Voiceprint not verified: {err or 'try again.'}"
            )
            self._refresh_security_ui()

    def _release_voice_worker(self, worker: Any = None) -> None:
        if worker is None or self._voice_worker is worker:
            worker = self._voice_worker
            self._voice_worker = None
        if worker is not None and worker.isRunning() is False:
            worker.deleteLater()

    # -- behaviour ----------------------------------------------------

    def _on_orb_clicked(self) -> None:
        if self._verifying_voice:
            return
        if self._security_locked():
            if self._voiceprint_enrolled():
                self._start_voice_challenge(listen_after=True)
            else:
                self.transcript_added.emit(
                    "system",
                    "Maya is locked — unlock with your PIN or Windows Hello to use voice.",
                )
            return
        if not self._voice_enabled:
            self.transcript_added.emit(
                "system", "Voice is off — turn Voice on in the control bar."
            )
            return
        if self._listening:
            if not self._stopping:
                self._cancel_listening()
            # Still winding down: ignore the extra click (as before).
            return
        self._start_listening()

    def _start_listening(self) -> None:
        """Push-to-talk: record from the mic and transcribe (offline STT)."""
        if self._verifying_voice or self._security_locked():
            self._refresh_mic_ui()
            return
        self._listening = True
        self._stopping = False
        self._listen_cancelled = False
        self._refresh_mic_ui()
        threading.Thread(target=self._listen_worker, daemon=True, name="maya-ptt").start()

    def _cancel_listening(self) -> None:
        """Stop the current recording or cancel an active chat stream."""
        self._listen_cancelled = True
        self._stopping = True
        if self._chat_active and self._chat is not None:
            self._chat.cancel()
        self._refresh_mic_ui()

    def _on_voice_toggled(self, checked: bool) -> None:
        """Voice On/Off gates the push-to-talk microphone (STT)."""
        self._voice_enabled = bool(checked)
        if not self._voice_enabled and self._listening:
            self._cancel_listening()
        self._refresh_mic_ui()

    def _refresh_mic_ui(self) -> None:
        """Sync pill text, hint, orb glow and waveform with the live state."""
        locked = self._security_locked()
        verifying = self._verifying_voice
        listening = (
            self._voice_enabled and self._listening and not self._stopping and not locked
        )
        self._voice_value.setText("On" if self._voice_enabled else "Off")
        if verifying:
            text = "Checking voice…"
        elif locked:
            text = "Locked"
        elif not self._voice_enabled:
            text = "Voice off"
        elif listening:
            text = "Listening…"
        else:
            text = "Tap to speak"
        self._mic_text.setText(text)
        self._mic_hint.setVisible(listening)
        self._orb.set_listening(listening)
        self._waveform.set_active(listening)
        pill_state = "locked" if locked else ("listening" if listening else "")
        if self._mic_pill.property("state") != pill_state:
            self._mic_pill.setProperty("state", pill_state)
            self._mic_pill.style().unpolish(self._mic_pill)
            self._mic_pill.style().polish(self._mic_pill)
        if verifying:
            self._orb.setToolTip("Checking your voiceprint…")
        elif locked:
            self._orb.setToolTip("Maya is locked — unlock to use voice")
        elif not self._voice_enabled:
            self._orb.setToolTip("Voice is off — turn Voice on in the control bar")
        elif listening:
            self._orb.setToolTip("Tap to stop listening")
        else:
            self._orb.setToolTip("Tap to start or stop listening")

    def _listen_worker(self) -> None:
        lang = getattr(self, "_selected_lang", "en") or "en"
        try:
            seconds = int(getattr(self._voice, "listen_seconds", 6))
        except (TypeError, ValueError):
            seconds = 6
        try:
            text = self._voice.listen_once(seconds=seconds, lang=lang)
        except Exception as exc:  # VoiceError or anything else - show, never crash
            if not self._listen_cancelled:
                self.transcript_added.emit("system", f"STT error: {exc}")
            self._listening = False
            self._listen_finished.emit()
            return
        if self._listen_cancelled:
            self._listening = False
            self._listen_finished.emit()
            return
        # Show what was heard.
        self.transcript_added.emit("user", text)
        reply = text
        if self._chat is not None:
            try:
                self._chat_active = True
                if self._chat.engine_enabled:
                    chunks = self._chat.stream(text)
                elif self._chat.cloud_available:
                    chunks = self._chat.stream_cloud(text)
                else:
                    raise RuntimeError(
                        "Lemonade is off and Gemini is unavailable. Check Settings → AI Engine."
                    )
                reply = "".join(chunks).strip()
                if self._listen_cancelled:
                    self._listening = False
                    self._listen_finished.emit()
                    return
                if not reply:
                    raise RuntimeError("Maya returned an empty reply.")
            except Exception as exc:  # noqa: BLE001 - show chat failures in the transcript
                if not self._listen_cancelled:
                    self.transcript_added.emit("system", f"Chat error: {exc}")
                self._listening = False
                self._listen_finished.emit()
                return
            finally:
                self._chat_active = False

        # Speak Maya's reply (or the transcript when no chat service is wired).
        if not getattr(self._voice, "is_speaking", False):
            try:
                tts_lang = "tamil" if str(lang).lower().startswith("ta") else "english"
                self._voice.speak(reply, lang=tts_lang, engine="auto")
                self.transcript_added.emit("assistant", reply)
            except Exception as exc:  # noqa: BLE001 - TTS failure is non-fatal
                self.transcript_added.emit("system", f"TTS error: {exc}")
        else:
            self.transcript_added.emit("system", "Maya is still speaking - skipped speak-back.")
        self._listening = False
        self._listen_finished.emit()

    def _on_listen_finished(self) -> None:
        self._listening = False
        self._stopping = False
        self._refresh_mic_ui()

    def _on_lang_change(self, index: int) -> None:
        lang = str(self._lang_combo.currentData())
        self._selected_lang = lang
        try:
            st = self._voice.status()
            if lang == "ta":
                available = bool(st.get("stt", {}).get("tamil_stt_available")) or st.get("tts", {}).get("tamil_available")
                note = "Tamil ready" if available else "Tamil needs models"
            else:
                note = "English"
        except Exception:
            note = "English" if lang != "ta" else "Tamil"
        self._wake_label.setText(f"Wake: clap enabled, STT {note}")

    def _show_language_menu(self) -> None:
        self._lang_combo.showPopup()

    # -- control bar: volume -------------------------------------------

    def _on_volume_changed(self, value: int) -> None:
        self._volume_value.setText(f"{int(value)}%")
        self._volume_timer.start()

    def _commit_volume(self) -> None:
        """Persist `voice.tts.volume` (debounced; also on slider release)."""
        self._volume_timer.stop()
        self._write_setting("voice.tts.volume", int(self._volume_slider.value()), "volume")

    def _on_volume_icon(self) -> None:
        current = int(self._volume_slider.value())
        if current > 0:
            self._last_volume = current
            self._volume_slider.setValue(0)
        else:
            self._volume_slider.setValue(self._last_volume or 100)

    # -- control bar: mode ---------------------------------------------

    def _on_mode_change(self, index: int) -> None:
        mode = str(self._mode_combo.currentData() or "natural")
        self._mode = mode
        natural = mode == "natural"
        self._mode_button.setChecked(natural)
        self._write_setting("wake.enabled", natural, "listening mode")
        if natural:
            self._start_wake()
        else:
            self._stop_wake()

    def _on_mode_button_clicked(self, checked: bool) -> None:
        desired = "natural" if checked else "manual"
        index = self._mode_combo.findData(desired)
        if index >= 0 and index != self._mode_combo.currentIndex():
            self._mode_combo.setCurrentIndex(index)  # runs `_on_mode_change`

    def _start_wake(self) -> None:
        if self._security_locked():
            self.transcript_added.emit(
                "system", "Wake listening is paused while Maya is locked."
            )
            return
        start = getattr(self._wake, "start_name_wake", None)
        if not callable(start):
            return  # adapter has no live wake control; the setting still persists
        try:
            start()
        except Exception as exc:  # noqa: BLE001 - show, never crash the page
            self.transcript_added.emit("system", f"Wake listener error: {exc}")

    def _stop_wake(self) -> None:
        for name in ("stop_name_wake", "stop"):
            stop = getattr(self._wake, name, None)
            if not callable(stop):
                continue
            try:
                stop()
            except Exception:  # noqa: BLE001 - best effort, status chip shows truth
                pass

    # -- settings ------------------------------------------------------

    def _read_engine(self) -> str:
        if self._repository is None:
            return "auto"
        try:
            value = str(self._repository.get("voice.tts.engine", "auto") or "auto")
        except Exception:
            return "auto"
        return value if value in {"auto", "kuyil", "piper", "sapi"} else "auto"

    def _read_flag(self, key: str, default: bool) -> bool:
        if self._repository is None:
            return default
        try:
            return bool(self._repository.get(key, default))
        except Exception:
            return default

    def _read_int(self, key: str, default: int) -> int:
        if self._repository is None:
            return default
        try:
            return int(self._repository.get(key, default))
        except Exception:
            return default

    def _write_setting(self, key: str, value: Any, label: str) -> None:
        if self._repository is None:
            return
        try:
            self._repository.update({key: value})
        except Exception as exc:  # noqa: BLE001 - show, never crash the page
            self.transcript_added.emit("system", f"Could not save {label}: {exc}")

    def _on_engine_change(self, index: int) -> None:
        value = str(self._engine_combo.currentData() or "auto")
        self._engine = value
        if self._repository is None:
            return
        try:
            self._repository.update({"voice.tts.engine": value})
        except Exception as exc:  # noqa: BLE001 - show, never crash the page
            self.transcript_added.emit("system", f"Could not save voice engine: {exc}")

    def _on_tts_test(self) -> None:
        try:
            if getattr(self, "_selected_lang", "en") == "ta":
                text = "வணக்கம், நான் மாயா. இன்னைக்கு என்ன help வேணும்?"
                self._voice.speak(text, lang="tamil", engine=self._engine)
            else:
                text = "Vanakkam da! Enna aachu? Konjam rest eduthukko."
                self._voice.speak(text, lang="english", engine=self._engine)
            self.transcript_added.emit("assistant", text)
        except VoiceError as e:
            self.transcript_added.emit("system", f"TTS error: {e}")

    # -- wake polling -------------------------------------------------

    def _poll_wake(self) -> None:
        """Update wake status chip from the adapter's status()."""
        try:
            st = self._wake.status()
        except Exception:
            return
        clap_on = bool(st.get("clap"))
        name_on = bool(st.get("name"))
        clap = "clap " + ("on" if clap_on else "off")
        name = "name " + ("on" if name_on else "off")
        self._set_wake_label(
            f"Wake: {clap}, {name}",
            "ok" if (clap_on and name_on) else ("warn" if (clap_on or name_on) else "neutral"),
        )

    def _set_wake_label(self, text: str, state: str) -> None:
        self._wake_label.setText(text)
        if self._wake_label.property("state") != state:
            self._wake_label.setProperty("state", state)
            self._wake_label.style().unpolish(self._wake_label)
            self._wake_label.style().polish(self._wake_label)

    # -- transcript log -----------------------------------------------

    def _append_transcript_local(self, role: str, text: str) -> None:
        """Add a line to the last-10 transcript view.

        Qt delivers `transcript_added` on the UI thread even when it is
        emitted from the wake worker thread, so no extra guard is needed.
        """
        self._transcripts.append((role, text))
        lines = [f"{r}: {t}" for r, t in self._transcripts]
        self._transcript_view.setPlainText("\n".join(lines[-10:]))

    # -- public API ---------------------------------------------------

    def update_from_signals(self) -> None:
        """Called from outside (e.g., wake-service event → voice reply)."""
        pass

    def _update_ui(self) -> None:
        """Refresh the wake label and mic state from the current status."""
        try:
            st = self._wake.status()
            clap_on = bool(st.get("clap"))
            name_on = bool(st.get("name"))
            clap = "clap on" if clap_on else "clap off"
            name = "name on" if name_on else "name off"
            self._set_wake_label(
                f"Wake: {clap}, {name}",
                "ok" if (clap_on and name_on) else ("warn" if (clap_on or name_on) else "neutral"),
            )
        except Exception:
            pass
        self._refresh_security_ui()
