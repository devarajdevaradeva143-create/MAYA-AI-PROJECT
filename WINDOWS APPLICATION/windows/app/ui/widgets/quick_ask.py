"""Quick Ask overlay: ask Maya from anywhere with the same conversation memory."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app.services.chat_service import ChatService
from app.ui.pages.chat_page import _friendly_error
from app.ui.widgets.overlay import OverlayDialog
from app.ui.workers import ChatStreamWorker

SUGGESTIONS: tuple[str, ...] = (
    "Summarise my PC status",
    "Correct my English: I am having 2 years experience",
    "Explain recursion like I am five",
    "Give me a 3-line plan for today",
)


class QuickAskInput(QPlainTextEdit):
    """Text box where Enter submits and Shift+Enter inserts a newline."""

    submitted = Signal()

    def keyPressEvent(self, event) -> None:  # noqa: N802 - Qt signature
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and not (
            event.modifiers() & Qt.KeyboardModifier.ShiftModifier
        ):
            self.submitted.emit()
            event.accept()
            return
        super().keyPressEvent(event)


class QuickAskDialog(OverlayDialog):
    """Compact floating chat with streaming replies and shared chat history."""

    open_chat = Signal()

    def __init__(self, chat: ChatService, parent: QWidget | None = None) -> None:
        super().__init__(
            parent,
            card_width=660,
            align_top=True,
            top_ratio=0.12,
            object_name="quickAskDialog",
        )
        self.setWindowTitle("Quick Ask Maya")
        self._chat = chat
        self._worker: ChatStreamWorker | None = None
        self._cloud_stream = False
        self._last_text = ""
        self._stream_label: QLabel | None = None
        self._stream_started = False
        self._busy = False
        self._user_labels: list[QLabel] = []
        self._assistant_labels: list[QLabel] = []

        layout = QVBoxLayout(self.card)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # -- header -----------------------------------------------------
        header = QFrame()
        header.setObjectName("quickAskHeader")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(16, 10, 12, 10)
        header_layout.setSpacing(10)

        orb = QLabel("✦")
        orb.setObjectName("orbBadge")
        orb.setFixedSize(32, 32)
        orb.setAlignment(Qt.AlignmentFlag.AlignCenter)

        titles = QVBoxLayout()
        titles.setSpacing(0)
        title = QLabel("Quick Ask Maya")
        title.setObjectName("quickAskTitle")
        subtitle = QLabel("Same conversation memory as Chat · Esc to close")
        subtitle.setObjectName("quickAskSubtitle")
        titles.addWidget(title)
        titles.addWidget(subtitle)

        close_button = QPushButton("✕")
        close_button.setObjectName("iconButton")
        close_button.setFixedSize(32, 32)
        close_button.setCursor(Qt.CursorShape.PointingHandCursor)
        close_button.setToolTip("Close quick ask (Esc)")
        close_button.setAccessibleName("Close quick ask")
        close_button.clicked.connect(self.reject)

        header_layout.addWidget(orb)
        header_layout.addLayout(titles, 1)
        header_layout.addWidget(close_button)

        # -- scroll body ------------------------------------------------
        self.scroll = QScrollArea()
        self.scroll.setObjectName("quickAskScroll")
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setMinimumHeight(210)
        self.scroll.setMaximumHeight(320)

        body = QWidget()
        body.setObjectName("quickAskBody")
        self._messages_layout = QVBoxLayout(body)
        self._messages_layout.setContentsMargins(16, 12, 16, 12)
        self._messages_layout.setSpacing(8)

        self._suggestions = QWidget()
        suggestions_layout = QVBoxLayout(self._suggestions)
        suggestions_layout.setContentsMargins(0, 0, 0, 0)
        suggestions_layout.setSpacing(7)
        try_label = QLabel("Try one of these:")
        try_label.setObjectName("quickAskHint")
        suggestions_layout.addWidget(try_label)

        chips = QVBoxLayout()
        chips.setContentsMargins(0, 0, 0, 0)
        chips.setSpacing(6)
        self._suggestion_buttons: list[QPushButton] = []
        for suggestion in SUGGESTIONS:
            chip = QPushButton(suggestion)
            chip.setObjectName("quickAskChip")
            chip.setCursor(Qt.CursorShape.PointingHandCursor)
            chip.clicked.connect(
                lambda _checked=False, text=suggestion: self.send(text)
            )
            chips.addWidget(chip)
            self._suggestion_buttons.append(chip)
        suggestions_layout.addLayout(chips)
        self._messages_layout.addWidget(self._suggestions)

        self._bubbles = QWidget()
        self._bubbles_layout = QVBoxLayout(self._bubbles)
        self._bubbles_layout.setContentsMargins(0, 0, 0, 0)
        self._bubbles_layout.setSpacing(8)
        self._messages_layout.addWidget(self._bubbles)

        self._error = QLabel("")
        self._error.setObjectName("quickAskError")
        self._error.setWordWrap(True)
        self._error.hide()
        self._messages_layout.addWidget(self._error)
        self._messages_layout.addStretch(1)

        self.scroll.setWidget(body)

        # -- composer ---------------------------------------------------
        footer = QFrame()
        footer.setObjectName("quickAskFooter")
        footer_layout = QVBoxLayout(footer)
        footer_layout.setContentsMargins(12, 10, 12, 10)
        footer_layout.setSpacing(8)

        input_row = QHBoxLayout()
        input_row.setSpacing(8)
        self.input = QuickAskInput()
        self.input.setObjectName("quickAskInput")
        self.input.setPlaceholderText("Ask anything…")
        self.input.setAccessibleName("Quick ask message")
        self.input.setFixedHeight(46)
        self.input.submitted.connect(self.send)
        self.send_button = QPushButton("↑")
        self.send_button.setObjectName("quickAskSendButton")
        self.send_button.setFixedSize(40, 40)
        self.send_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.send_button.setAccessibleName("Send quick question")
        self.send_button.setToolTip("Send (Enter)")
        self.send_button.clicked.connect(self._on_send_clicked)
        input_row.addWidget(self.input, 1)
        input_row.addWidget(self.send_button, 0, Qt.AlignmentFlag.AlignBottom)

        footer_row = QHBoxLayout()
        footer_row.setSpacing(8)
        self.hint_label = QLabel("Enter to send · Shift+Enter for a new line")
        self.hint_label.setObjectName("quickAskHint")
        self.open_chat_button = QPushButton("Open full chat →")
        self.open_chat_button.setObjectName("linkButton")
        self.open_chat_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.open_chat_button.clicked.connect(self._open_chat)
        footer_row.addWidget(self.hint_label, 1)
        footer_row.addWidget(self.open_chat_button)

        footer_layout.addLayout(input_row)
        footer_layout.addLayout(footer_row)

        layout.addWidget(header)
        layout.addWidget(self.scroll, 1)
        layout.addWidget(footer)

    # -- public API ---------------------------------------------------

    @property
    def busy(self) -> bool:
        return self._busy

    @property
    def messages(self) -> list[QLabel]:
        return list(self._user_labels) + list(self._assistant_labels)

    def user_texts(self) -> list[str]:
        return [label.text() for label in self._user_labels]

    def assistant_texts(self) -> list[str]:
        return [label.text() for label in self._assistant_labels]

    def present(self) -> None:
        super().present()
        QTimer.singleShot(0, self.input.setFocus)

    def send(self, text: str | None = None) -> None:
        if self._worker is not None:
            return
        raw = self.input.toPlainText() if text is None else str(text)
        cleaned = raw.strip()
        if not cleaned:
            return
        if text is None:
            self.input.clear()
        self._hide_error()
        self._suggestions.hide()
        self._append_message("user", cleaned)
        self._last_text = cleaned

        if not self._chat.engine_enabled:
            if self._chat.cloud_available:
                self._start_stream(cleaned, cloud=True)
            else:
                self._append_error(
                    "Lemonade is off and Gemini is not available. "
                    "Turn one on in Settings → AI Engine."
                )
            return
        self._start_stream(cleaned)

    def stop(self) -> None:
        worker = self._worker
        if worker is not None:
            worker.stop()

    # -- streaming ----------------------------------------------------

    def _start_stream(self, text: str, *, cloud: bool = False) -> None:
        self._cloud_stream = cloud
        self._stream_label = self._append_message("assistant", "Thinking…")
        self._stream_started = False
        self._set_busy(True)

        worker = ChatStreamWorker(self._chat, text, self, cloud=cloud)
        worker.chunk.connect(self._on_chunk)
        worker.completed.connect(self._on_completed)
        worker.cancelled.connect(self._on_cancelled)
        worker.failed.connect(self._on_failed)
        worker.finished.connect(worker.deleteLater)
        self._worker = worker
        worker.start()

    def _on_send_clicked(self) -> None:
        if self._worker is not None:
            self.stop()
        else:
            self.send()

    def _on_chunk(self, piece: str) -> None:
        label = self._stream_label
        if label is None:
            return
        if not self._stream_started:
            self._stream_started = True
            label.setText(piece)
        else:
            label.setText(label.text() + piece)
        self._scroll_to_bottom()

    def _on_completed(self, text: str) -> None:
        label = self._stream_label
        if label is not None:
            if not self._stream_started and text:
                label.setText(text)
            elif not label.text().strip() or label.text() == "Thinking…":
                self._discard_stream_label()
                self._append_error("Maya returned an empty reply. Try again.")
        self._finish_generation()

    def _on_cancelled(self) -> None:
        label = self._stream_label
        if label is not None and not self._stream_started:
            self._discard_stream_label()
        self._finish_generation()

    def _on_failed(self, error_type: str, message: str) -> None:
        if not self._cloud_stream and self._chat.cloud_available and self._last_text:
            self._discard_stream_label()
            self._finish_generation()
            self._start_stream(self._last_text, cloud=True)
            return
        self._discard_stream_label()
        self._append_error(_friendly_error(error_type, message))
        self._finish_generation()

    def _finish_generation(self) -> None:
        self._worker = None
        self._stream_label = None
        self._stream_started = False
        self._cloud_stream = False
        self._set_busy(False)

    # -- widgets ------------------------------------------------------

    def _append_message(self, role: str, text: str) -> QLabel:
        label = QLabel(text)
        label.setTextFormat(Qt.TextFormat.PlainText)
        label.setWordWrap(True)
        label.setMaximumWidth(520 if role == "user" else 560)
        label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        label.setObjectName("quickAskUser" if role == "user" else "quickAskAssistant")
        if role == "user":
            label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            self._user_labels.append(label)
            self._bubbles_layout.addWidget(label, 0, Qt.AlignmentFlag.AlignRight)
        else:
            self._assistant_labels.append(label)
            self._bubbles_layout.addWidget(label, 0, Qt.AlignmentFlag.AlignLeft)
        self._scroll_to_bottom()
        return label

    def _discard_stream_label(self) -> None:
        label = self._stream_label
        if label is not None:
            if label in self._assistant_labels:
                self._assistant_labels.remove(label)
            label.setParent(None)
            label.deleteLater()
        self._stream_label = None
        self._stream_started = False

    def _append_error(self, message: str) -> None:
        self._error.setText(message)
        self._error.show()
        self._scroll_to_bottom()

    def _hide_error(self) -> None:
        self._error.clear()
        self._error.hide()

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.send_button.setText("■" if busy else "↑")
        self.send_button.setAccessibleName("Stop quick ask" if busy else "Send quick question")
        self.send_button.setToolTip("Stop generating" if busy else "Send (Enter)")
        state = "stop" if busy else ""
        if self.send_button.property("state") != state:
            self.send_button.setProperty("state", state)
            self.send_button.style().unpolish(self.send_button)
            self.send_button.style().polish(self.send_button)
        self.hint_label.setText(
            "Maya is thinking…" if busy else "Enter to send · Shift+Enter for a new line"
        )

    def _scroll_to_bottom(self) -> None:
        def _scroll() -> None:
            bar = self.scroll.verticalScrollBar()
            bar.setValue(bar.maximum())

        QTimer.singleShot(0, _scroll)

    def _open_chat(self) -> None:
        self.accept()
        self.open_chat.emit()

    # -- lifecycle ----------------------------------------------------

    def done(self, result: int) -> None:  # noqa: N802 - Qt signature
        self._stop_worker()
        super().done(result)

    def _stop_worker(self) -> None:
        worker = self._worker
        if worker is None:
            return
        worker.stop()
        worker.wait(2000)
        self._worker = None
        self._stream_label = None
        self._stream_started = False
        self._cloud_stream = False
        self._set_busy(False)
