"""Chat page — neon glass streaming chat (mockup rebuild).

Immersive look: full-bleed background, glass toolbar (orb + brand + honest
status chip), gradient/glass bubbles with avatars and timestamps, and a pill
composer. All behaviour (streaming, stop/retry, personas, history, health,
cloud consent) is unchanged from the previous build.
"""

from __future__ import annotations

import getpass
from typing import Any

from PySide6.QtCore import QEvent, Qt, QTimer, Signal
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from app.services.chat_service import MAX_INPUT_CHARS, PERSONA_LABELS, ChatService
from app.ui.theme import (
    DARK,
    NEON_CYAN,
    NEON_PANEL_BG,
    NEON_PANEL_BORDER,
    NEON_TEXT_DIM,
    NEON_TEXT_SOFT,
    neon_rgba,
)
from app.ui.widgets.glass import BackgroundWidget, OrbBadge
from app.ui.widgets.message_bubble import MessageBubble
from app.ui.workers import ChatStreamWorker, HealthWorker

# Suggestion chips on the empty state (prefill the composer, never auto-send).
SUGGESTIONS: tuple[str, ...] = (
    "What can you do?",
    "Explain something simply",
    "Help me write a message",
)

AVATAR_SIZE = 32
ORB_SIZE = 34


class ChatPage(QWidget):
    """Maya chat with streaming, stop, retry and persona switching."""

    engine_status = Signal(str, str)  # text, state (ok/warn/error)
    reply_finished = Signal(str)
    generation_changed = Signal(bool)

    def __init__(self, chat: ChatService, engine: Any, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._chat = chat
        self._engine = engine
        self._worker: ChatStreamWorker | None = None
        self._health_worker: HealthWorker | None = None
        self._reply_bubble: MessageBubble | None = None
        self._last_text = ""
        self._cloud_stream = False
        self._cloud_reason = ""
        self._rows: list[QWidget] = []
        self._loading_combo = False
        self._banner_kind = ""
        self._user_initial = _user_initial()

        self._build_ui()
        self._load_combo()
        self._load_history()
        self._update_empty_state()
        QTimer.singleShot(0, self.refresh_health)

    # -- ui -----------------------------------------------------------

    def _build_ui(self) -> None:
        self.setObjectName("pageImmersive")

        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(0)
        self._bg = BackgroundWidget(self)  # behind…
        grid.addWidget(self._bg, 0, 0)

        content = QWidget(self)  # …and the transparent content on top
        content.setObjectName("pageImmersive")
        grid.addWidget(content, 0, 0)

        layout = QVBoxLayout(content)
        layout.setContentsMargins(24, 20, 24, 18)
        layout.setSpacing(14)

        layout.addWidget(self._build_toolbar())

        # banner (engine / cloud consent notices — logic unchanged)
        self._banner = QFrame()
        self._banner.setObjectName("banner")
        self._banner.setProperty("state", "error")
        banner_layout = QHBoxLayout(self._banner)
        banner_layout.setContentsMargins(16, 10, 12, 10)
        self._banner_label = QLabel("")
        self._banner_label.setObjectName("bannerText")
        self._banner_label.setWordWrap(True)
        self._banner_retry = QPushButton("Retry")
        self._banner_retry.setObjectName("iconButton")
        self._banner_retry.setCursor(Qt.CursorShape.PointingHandCursor)
        self._banner_retry.clicked.connect(self.retry)

        banner_layout.addWidget(self._banner_label, 1)
        banner_layout.addWidget(self._banner_retry)
        self._style_banner()

        banner_holder = QVBoxLayout()
        banner_holder.setContentsMargins(0, 0, 0, 0)
        banner_holder.addWidget(self._banner)
        layout.addLayout(banner_holder)
        self._banner.hide()

        layout.addWidget(self._build_transcript())
        layout.addWidget(self._build_composer())

    def _build_toolbar(self) -> QFrame:
        """Glass strip: orb + brand + honest status chip … persona/model/new chat."""
        toolbar = QFrame()
        toolbar.setObjectName("chatToolbar")
        bar = QHBoxLayout(toolbar)
        bar.setContentsMargins(16, 12, 16, 12)
        bar.setSpacing(12)

        orb = OrbBadge(toolbar, ORB_SIZE)

        brand = QLabel(toolbar)
        brand.setObjectName("chatBrand")
        brand.setText(f'MAYA <span style="color: {NEON_CYAN};">AI</span>')

        self._neo_chip = QLabel("…", toolbar)
        self._neo_chip.setObjectName("neoChip")
        self._neo_chip.setToolTip("Checking the engine…")

        self._persona_combo = QComboBox(toolbar)
        self._persona_combo.setObjectName("pillCombo")
        self._persona_combo.setFixedWidth(190)
        self._persona_combo.currentIndexChanged.connect(self._on_persona_index)

        self._model_label = QLabel("", toolbar)
        self._model_label.setObjectName("glassCardHint")

        self._new_chat_button = QPushButton("New chat", toolbar)
        self._new_chat_button.setObjectName("ghostNeo")
        self._new_chat_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._new_chat_button.clicked.connect(lambda: self.new_chat())

        bar.addWidget(orb)
        bar.addWidget(brand)
        bar.addWidget(self._neo_chip)
        bar.addStretch(1)
        bar.addWidget(self._persona_combo)
        bar.addWidget(self._model_label)
        bar.addWidget(self._new_chat_button)
        return toolbar

    def _build_transcript(self) -> QScrollArea:
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setObjectName("chatScroll")
        container = QWidget()
        container.setObjectName("pageImmersive")  # transparent: the bg shows through
        self._messages_layout = QVBoxLayout(container)
        self._messages_layout.setContentsMargins(4, 6, 4, 6)
        self._messages_layout.setSpacing(12)
        self._empty_state = self._build_empty_state()
        self._messages_layout.addWidget(self._empty_state)
        self._messages_layout.addStretch(1)
        self._scroll.setWidget(container)
        return self._scroll

    def _build_empty_state(self) -> QWidget:
        """Greeting + keyboard hint + suggestion chips (shown with no messages)."""
        box = QWidget()
        box.setObjectName("emptyNeo")
        vbox = QVBoxLayout(box)
        vbox.setContentsMargins(0, 48, 0, 0)
        vbox.setSpacing(10)
        vbox.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        title = QLabel("Hi, I'm Maya")
        # Explicit neon colours: the global empty* rules use palette colours
        # that are unreadable on the dark immersive page in light theme.
        title.setStyleSheet(
            f"font-size: 20px; font-weight: 700; color: {NEON_TEXT_SOFT}; background: transparent;"
        )
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        vbox.addWidget(title)

        tagline = QLabel("Your offline AI — I answer from this laptop when Lemonade is on")
        tagline.setObjectName("neonTagline")
        tagline.setStyleSheet("background: transparent;")
        tagline.setAlignment(Qt.AlignmentFlag.AlignCenter)
        vbox.addWidget(tagline)

        hint = QLabel("Enter to send · Shift+Enter for a new line · Esc stops a reply")
        hint.setObjectName("glassCardHint")
        hint.setStyleSheet("background: transparent;")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        vbox.addWidget(hint)

        chips = QHBoxLayout()
        chips.setSpacing(10)
        chips.setAlignment(Qt.AlignmentFlag.AlignCenter)
        for text in SUGGESTIONS:
            chip = QPushButton(f"\u201c{text}\u201d")
            chip.setObjectName("tryChip")
            chip.setCursor(Qt.CursorShape.PointingHandCursor)
            chip.setAccessibleName(f"Try saying: {text}")
            chip.clicked.connect(lambda _checked=False, t=text: self.prefill(t))
            chips.addWidget(chip)
        vbox.addLayout(chips)

        vbox.addStretch(1)
        return box

    def _build_composer(self) -> QFrame:
        """Glass pill: mic · input · image · circular send/stop."""
        bar = QFrame()
        bar.setObjectName("composerBar")
        # Preferred would split the page with the transcript; cap it at its
        # size hint so the scroll area keeps all the leftover height.
        bar.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        row = QHBoxLayout(bar)
        row.setContentsMargins(14, 10, 14, 10)
        row.setSpacing(10)

        self._mic_button = QPushButton("🎤")
        self._mic_button.setObjectName("composerIcon")
        self._mic_button.setFixedSize(36, 36)
        self._mic_button.setEnabled(False)
        self._mic_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._mic_button.setAccessibleName("Voice input")
        # Honest: the chat page has no STT input of its own — never a placeholder.
        self._mic_button.setToolTip("Voice input is off — turn it on in the Voice page")

        self._input = QPlainTextEdit()
        self._input.setObjectName("composerInput")
        self._input.setPlaceholderText("Type a message…")
        self._input.setFixedHeight(72)
        self._input.setAccessibleName("Message")
        self._input.installEventFilter(self)

        self._image_button = QPushButton("🖼")
        self._image_button.setObjectName("composerIcon")
        self._image_button.setFixedSize(36, 36)
        self._image_button.setEnabled(False)
        self._image_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._image_button.setAccessibleName("Attach image")
        self._image_button.setToolTip("Local model reads text only")

        self._send_button = QPushButton("✈")
        self._send_button.setObjectName("sendButton")
        self._send_button.setFixedSize(44, 44)
        self._send_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._send_button.setAccessibleName("Send")
        self._send_button.setToolTip("Send (Enter)")
        self._send_button.clicked.connect(self.send)

        row.addWidget(self._mic_button)
        row.addWidget(self._input, 1)
        row.addWidget(self._image_button)
        row.addWidget(self._send_button)
        return bar

    def _style_banner(self) -> None:
        """Neon banner colours: the palette rules are unreadable on the
        always-dark immersive page when the app theme resolves to light."""
        self._banner.setStyleSheet(
            f"QFrame#banner {{ background: {neon_rgba(DARK.error, 0.12)};"
            f" border: 1px solid {neon_rgba(DARK.error, 0.45)}; border-radius: 12px; }}"
            f'QFrame#banner[state="info"] {{ background: {NEON_PANEL_BG};'
            f" border: 1px solid {NEON_PANEL_BORDER}; border-radius: 12px; }}"
            f"QLabel#bannerText {{ color: {DARK.error}; }}"
            f'QFrame#banner[state="info"] QLabel#bannerText {{ color: {NEON_TEXT_DIM}; }}'
        )

    # -- badge / health ----------------------------------------------

    def _set_chip(self, ok: bool, detail: str) -> None:
        """Honest online/offline chip driven by the same health logic."""
        self._neo_chip.setText("Online" if ok else "Offline")
        state = "ok" if ok else "error"
        if self._neo_chip.property("state") != state:
            self._neo_chip.setProperty("state", state)
            self._neo_chip.style().unpolish(self._neo_chip)
            self._neo_chip.style().polish(self._neo_chip)
        self._neo_chip.setToolTip(detail)

    def refresh_health(self) -> None:
        if not self._chat.engine_enabled:
            if self._banner_kind == "engine":
                self._hide_banner()
            if self._chat.cloud_available:
                model = self._chat.cloud_model
                label = f"Gemini · cloud{f' ({model})' if model else ''}"
                self._model_label.setText(label)
                self._set_chip(True, f"Gemini cloud — {label}")
                self.engine_status.emit("Gemini cloud", "ok")
            else:
                self._model_label.setText("Lemonade off")
                self._set_chip(False, "Lemonade is off and Gemini is not ready")
                self.engine_status.emit("Lemonade off", "warn")
            return
        if self._health_worker is not None and self._health_worker.isRunning():
            return
        worker = HealthWorker(self._engine, self)
        worker.result.connect(self._on_health)
        worker.finished.connect(worker.deleteLater)
        worker.finished.connect(self._clear_health_worker)
        self._health_worker = worker
        worker.start()

    def _clear_health_worker(self) -> None:
        self._health_worker = None

    def _on_health(self, ok: bool, detail: str, model: str) -> None:
        if not self._chat.engine_enabled:
            # The switch changed while this probe was running: ignore it.
            self.refresh_health()
            return
        if ok:
            if self._banner_kind in {"", "engine"}:
                self._hide_banner()
            label = model or self._chat.model or "Lemonade"
            self._model_label.setText(label)
            self._set_chip(True, label)
            self.engine_status.emit("Engine ready", "ok")
        else:
            # Distinguish model-not-downloaded from other engine errors
            if isinstance(detail, str) and "not downloaded" in detail.lower():
                self._show_banner(
                    "Local model not installed — open Settings → AI Engine to download it.",
                    retry=False,
                    kind="engine",
                )
            else:
                self._show_banner(f"Engine offline — {detail}", retry=False, kind="engine")
            self._set_chip(False, detail)
            self.engine_status.emit("Engine offline", "error")

    def showEvent(self, event: Any) -> None:  # noqa: N802 - Qt signature
        super().showEvent(event)
        if self._worker is None:
            # Settings may have switched engines while this page was hidden.
            self.refresh_health()

    def shutdown(self) -> None:
        """Stop workers before the window disappears (prevents QThread crashes)."""
        if self._worker is not None:
            self._worker.stop()
            self._worker.wait(3000)
            self._worker = None
        if self._health_worker is not None:
            self._health_worker.wait(3000)
            self._health_worker = None

    def closeEvent(self, event: Any) -> None:  # noqa: N802 - Qt signature
        self.shutdown()
        super().closeEvent(event)

    # -- transcript ---------------------------------------------------

    def _append_bubble(self, role: str, text: str = "", source: str = "") -> MessageBubble:
        bubble = MessageBubble(role, text, source=source)
        row = QWidget()
        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(0, 0, 0, 0)
        row_layout.setSpacing(10)
        if role == "user":
            row_layout.addStretch(1)
            row_layout.addWidget(bubble)
            avatar = QLabel(self._user_initial)
            avatar.setObjectName("avatarNeo")
            avatar.setFixedSize(AVATAR_SIZE, AVATAR_SIZE)
            avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
            avatar.setAccessibleName("You")
            row_layout.addWidget(avatar)
        else:
            orb = OrbBadge(row, ORB_SIZE)
            row_layout.addWidget(orb)
            row_layout.addWidget(bubble)
            row_layout.addStretch(1)
        self._messages_layout.insertWidget(self._messages_layout.count() - 1, row)
        self._rows.append(row)
        self._update_empty_state()
        if self._should_scroll():
            self._scroll_to_bottom()
        return bubble

    def _update_empty_state(self) -> None:
        self._empty_state.setVisible(not self._rows)

    def _clear_transcript(self) -> None:
        for row in self._rows:
            row.setParent(None)
            row.deleteLater()
        self._rows.clear()
        self._reply_bubble = None
        self._update_empty_state()

    def _load_history(self) -> None:
        for item in self._chat.messages():
            role = str(item.get("role", ""))
            if role in {"user", "assistant"}:
                self._append_bubble(role, str(item.get("content", "")))
        self._scroll_to_bottom()

    def _should_scroll(self) -> bool:
        bar = self._scroll.verticalScrollBar()
        return bar.value() >= bar.maximum() - 48

    def _scroll_to_bottom(self) -> None:
        QTimer.singleShot(0, self._do_scroll)

    def _do_scroll(self) -> None:
        bar = self._scroll.verticalScrollBar()
        bar.setValue(bar.maximum())

    # -- persona ------------------------------------------------------

    def _load_combo(self) -> None:
        self._loading_combo = True
        self._persona_combo.clear()
        for key, label in PERSONA_LABELS.items():
            self._persona_combo.addItem(label, key)
        index = self._persona_combo.findData(self._chat.persona)
        self._persona_combo.setCurrentIndex(max(0, index))
        self._loading_combo = False

    def _on_persona_index(self, _index: int) -> None:
        if self._loading_combo:
            return
        key = str(self._persona_combo.currentData())
        if key != self._chat.persona:
            self.switch_persona(key, ask=True)

    def switch_persona(self, key: str, ask: bool = True) -> bool:
        if key == self._chat.persona:
            return True
        if ask and self._chat.messages():
            answer = QMessageBox.question(
                self,
                "Start a new chat?",
                "Switching persona starts a new chat. Continue?",
            )
            if answer != QMessageBox.StandardButton.Yes:
                self._load_combo()
                return False
        self._chat.set_persona(key)
        self._clear_transcript()
        self._load_combo()
        self._hide_banner()
        return True

    def new_chat(self, ask: bool = True) -> bool:
        if self._worker is not None:
            return False
        if ask and self._chat.messages():
            answer = QMessageBox.question(
                self,
                "New chat?",
                "Clear this conversation and start fresh?",
            )
            if answer != QMessageBox.StandardButton.Yes:
                return False
        self._chat.new_chat()
        self._clear_transcript()
        self._hide_banner()
        self._last_text = ""
        return True

    # -- generation ---------------------------------------------------

    def send(self) -> None:
        if self._worker is not None:
            self.stop()
            return
        text = self._input.toPlainText().strip()
        if not text:
            return
        if len(text) > MAX_INPUT_CHARS:
            self._show_banner(f"Message is longer than {MAX_INPUT_CHARS} characters", retry=False)
            return
        self._input.clear()
        self._append_bubble("user", text)
        if not self._chat.engine_enabled:
            # Lemonade is switched off: Gemini answers directly, no per-message ask.
            if self._chat.cloud_available:
                self._cloud_reason = "Lemonade is off"
                self._start_stream(text, cloud=True)
            else:
                self._last_text = text
                self._show_banner(
                    f"Lemonade is off and {self._cloud_blocked_hint()}. "
                    "Turn one on in Settings → AI Engine.",
                    retry=False,
                )
            return
        self._start_stream(text)

    def _cloud_blocked_hint(self) -> str:
        """Say why Gemini cannot answer: no key or switched off."""
        if not self._chat.cloud_enabled:
            return "Gemini is switched off too"
        if not self._chat.cloud_configured:
            return "Gemini has no API key"
        return "Gemini is not ready"

    def _start_stream(self, text: str, cloud: bool = False) -> None:
        self._last_text = text
        self._cloud_stream = cloud
        if not cloud:
            self._cloud_reason = ""
        self._hide_banner()
        self._show_active_engine(cloud)
        bubble = self._append_bubble("assistant", "", source=self._engine_label(cloud))
        bubble.set_placeholder("Thinking…")
        self._reply_bubble = bubble
        self._scroll_to_bottom()
        self._set_generating(True)

        worker = ChatStreamWorker(self._chat, text, self, cloud=cloud)
        worker.chunk.connect(self._on_chunk)
        worker.completed.connect(self._on_completed)
        worker.cancelled.connect(self._on_cancelled)
        worker.failed.connect(self._on_failed)
        worker.finished.connect(worker.deleteLater)
        self._worker = worker
        worker.start()

    @staticmethod
    def _engine_label(cloud: bool) -> str:
        return "Gemini (cloud)" if cloud else "Lemonade (local)"

    def _show_active_engine(self, cloud: bool) -> None:
        """Keep the header honest about who is generating right now."""
        if cloud:
            model = self._chat.cloud_model
            self._model_label.setText(f"Gemini · cloud{f' ({model})' if model else ''}")
            return
        self._model_label.setText(self._chat.model or "Lemonade · local")

    def _on_chunk(self, piece: str) -> None:
        if self._reply_bubble is not None:
            self._reply_bubble.append(piece)
        if self._should_scroll():
            self._scroll_to_bottom()

    def _on_completed(self, text: str) -> None:
        if self._reply_bubble is not None and not self._reply_bubble.text().strip() and text:
            self._reply_bubble.set_text(text)
        if not text.strip():
            # An empty stream must not leave "Thinking…" on screen forever.
            self._discard_reply()
            self._show_banner(
                "Maya returned an empty reply. Try again.",
                state="info",
                retry=False,
                kind="info",
            )
            self._finish_generation()
            self.reply_finished.emit(text)
            return
        if self._cloud_stream:
            model = self._chat.cloud_model
            self._model_label.setText(f"Gemini · cloud{f' ({model})' if model else ''}")
            prefix = f"{self._cloud_reason}, so Gemini answered. " if self._cloud_reason else ""
            self._show_banner(
                f"{prefix}Cloud reply from Google Gemini. Only your message was sent.",
                state="info",
                retry=False,
                kind="info",
            )
        self._finish_generation()
        self.reply_finished.emit(text)

    def _on_cancelled(self) -> None:
        self._drop_empty_reply()
        self._show_banner(
            "Stopped. The partial reply was not saved.",
            state="info",
            retry=False,
            kind="info",
        )
        self._finish_generation()

    def _on_failed(self, error_type: str, message: str) -> None:
        if not self._cloud_stream and self._chat.cloud_available and self._last_text:
            # Local engine failed: Gemini answers straight away, no extra click.
            # Drop the half-streamed local text so there is one clear answer.
            self._discard_reply()
            self._finish_generation()
            self._cloud_reason = "Lemonade failed"
            self._start_stream(self._last_text, cloud=True)
            return
        self._drop_empty_reply()
        self._show_banner(_friendly_error(error_type, message), retry=True, kind="chat")
        self._finish_generation()

    def _finish_generation(self) -> None:
        self._worker = None
        self._reply_bubble = None
        self._cloud_stream = False
        self._cloud_reason = ""
        self._set_generating(False)

    def _discard_reply(self) -> None:
        """Remove the reply bubble (empty or half-streamed) from the transcript."""
        if self._reply_bubble is not None and self._rows:
            row = self._rows.pop()
            row.setParent(None)
            row.deleteLater()
            self._update_empty_state()
        self._reply_bubble = None

    def _drop_empty_reply(self) -> None:
        bubble = self._reply_bubble
        if bubble is not None and not bubble.text().strip():
            self._discard_reply()
            return
        self._reply_bubble = None

    def stop(self) -> None:
        if self._worker is not None:
            self._worker.stop()

    def retry(self) -> None:
        if self._worker is not None or not self._last_text:
            return
        self._start_stream(self._last_text, cloud=not self._chat.engine_enabled)

    def _set_generating(self, generating: bool) -> None:
        # Circular send button morphs into a red stop square while streaming.
        self._send_button.setText("■" if generating else "✈")
        state = "stop" if generating else ""
        if self._send_button.property("state") != state:
            self._send_button.setProperty("state", state)
            self._send_button.style().unpolish(self._send_button)
            self._send_button.style().polish(self._send_button)
        self._send_button.setAccessibleName("Stop reply" if generating else "Send")
        self._input.setEnabled(not generating)
        self._persona_combo.setEnabled(not generating)
        self._new_chat_button.setEnabled(not generating)
        self.generation_changed.emit(generating)

    # -- banner -------------------------------------------------------

    def _show_banner(
        self,
        text: str,
        state: str = "error",
        retry: bool = False,
        kind: str = "chat",
    ) -> None:
        self._banner_label.setText(text)
        self._banner_kind = kind
        self._banner.setProperty("state", state)
        self._banner.style().unpolish(self._banner)
        self._banner.style().polish(self._banner)
        self._banner_retry.setVisible(retry)
        self._banner.show()

    def _hide_banner(self) -> None:
        self._banner_kind = ""
        self._banner.hide()

    # -- input --------------------------------------------------------

    def eventFilter(self, obj: Any, event: QEvent) -> bool:
        if obj is self._input and event.type() == QEvent.Type.KeyPress:
            key_event = event
            if key_event.key() in {Qt.Key.Key_Return, Qt.Key.Key_Enter} and not (
                key_event.modifiers() & Qt.KeyboardModifier.ShiftModifier
            ):
                self.send()
                return True
            if key_event.key() == Qt.Key.Key_Escape and self.is_generating:
                self.stop()
                return True
        return super().eventFilter(obj, event)

    def prefill(self, text: str) -> None:
        """Put `text` into the composer (no send) — voice chips route here."""
        self._input.setPlainText(text)
        self._input.setFocus()
        cursor = self._input.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        self._input.setTextCursor(cursor)

    # -- test seams ---------------------------------------------------

    @property
    def is_generating(self) -> bool:
        return self._worker is not None

    @property
    def composer(self) -> QPlainTextEdit:
        return self._input

    @property
    def send_button(self) -> QPushButton:
        return self._send_button

    @property
    def persona_combo(self) -> QComboBox:
        return self._persona_combo

    @property
    def banner_text(self) -> str:
        return self._banner_label.text() if self._banner.isVisible() else ""

    @property
    def chat(self) -> ChatService:
        return self._chat

    def bubbles(self) -> list[tuple[str, str]]:
        found: list[tuple[str, str]] = []
        for row in self._rows:
            bubble = row.findChild(MessageBubble)
            if bubble is not None:
                found.append((bubble.role, bubble.text()))
        return found


def _user_initial() -> str:
    """First letter of the Windows username ("U" when unavailable)."""
    try:
        name = getpass.getuser().strip()
    except Exception:  # never let identity lookup break the UI
        name = ""
    return (name[:1] or "U").upper()


def _friendly_error(error_type: str, message: str) -> str:
    lowered = message.lower()
    if "cloud" in error_type.lower():
        return f"Cloud reply failed: {message or error_type}"
    if "turned off" in lowered:
        return message
    if "timeout" in error_type.lower() or "timed out" in lowered:
        return "Maya did not answer in time. Is Lemonade still running?"
    if "unavailable" in error_type.lower() or "connect" in lowered:
        return "Maya could not reach the engine. Start Lemonade and retry."
    return f"Chat failed: {message or error_type}"
