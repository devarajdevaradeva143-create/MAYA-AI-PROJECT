"""Chat page — neon glass streaming chat (mockup 58031.png rebuild).

Immersive look: full-bleed background inside a glowing neon frame, glass
header (Maya avatar + brand + honest status chip + Wi-Fi + live clock) with a
compact controls row (persona/model/New chat), gradient/glass bubbles with
avatars, timestamps and sent checks, and a pill composer. All behaviour
(streaming, stop/retry, personas, history, health, cloud consent) is
unchanged from the previous build.
"""

from __future__ import annotations

import getpass
import threading
from typing import Any

from PySide6.QtCore import QEvent, QSize, Qt, QTimer, Signal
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
from app.ui.widgets.glass import BackgroundWidget, ClockLabel, MayaAvatar, WifiBadge
from app.ui.widgets.glyphs import glyph_icon
from app.ui.widgets.message_bubble import MessageBubble
from app.ui.workers import ChatStreamWorker, HealthWorker

# Suggestion chips on the empty state (prefill the composer, never auto-send).
SUGGESTIONS: tuple[str, ...] = (
    "What can you do?",
    "Explain something simply",
    "Help me write a message",
)

AVATAR_SIZE = 34
HEADER_AVATAR_SIZE = 48

# Chat model selector: key, menu label, backend hardware, Lemonade model id.
MODEL_CHOICES: tuple[tuple[str, str, str, str], ...] = (
    ("flm", "FLM (NPU)", "npu", "maya-4b-FLM"),
    ("3.0.0", "MAYA 3.0.0", "gpu", "maya-4b-GGUF"),
    ("3.1.0", "MAYA 3.1.0", "gpu", "maya-4b-v3-GGUF"),
)
MODEL_TOOLTIPS: dict[str, str] = {
    "flm": "maya-4b-FLM · FastFlowLM on the NPU — first load takes ~35s",
    "3.0.0": "maya-4b-GGUF · MAYA 3.0.0 on the GPU (llama.cpp Vulkan)",
    "3.1.0": "maya-4b-v3-GGUF · MAYA 3.1.0 on the GPU (llama.cpp Vulkan)",
}


def _model_choice(key: str) -> tuple[str, str, str] | None:
    """Return (label, hardware, model) for a selector key."""
    for choice_key, label, hardware, model in MODEL_CHOICES:
        if choice_key == key:
            return label, hardware, model
    return None


def _model_choice_key(model: str) -> str | None:
    """Map a Lemonade model id back to a selector key (None if unrelated)."""
    lowered = (model or "").strip().lower()
    if not lowered:
        return None
    if lowered.endswith("-flm"):
        return "flm"
    if lowered.startswith("maya-4b-v3"):
        return "3.1.0"
    if lowered == "maya-4b-gguf":
        return "3.0.0"
    return None


class ChatPage(QWidget):
    """Maya chat with streaming, stop, retry and persona switching."""

    engine_status = Signal(str, str)  # text, state (ok/warn/error)
    reply_finished = Signal(str)
    generation_changed = Signal(bool)
    model_changed = Signal(dict)
    _model_switch_done = Signal(bool, str, str)  # ok, detail, key

    def __init__(
        self,
        chat: ChatService,
        engine: Any,
        parent: QWidget | None = None,
        *,
        repository: Any | None = None,
    ) -> None:
        super().__init__(parent)
        self._chat = chat
        self._engine = engine
        self._repository = repository
        self._worker: ChatStreamWorker | None = None
        self._health_worker: HealthWorker | None = None
        self._reply_bubble: MessageBubble | None = None
        self._last_text = ""
        self._cloud_stream = False
        self._cloud_reason = ""
        self._rows: list[QWidget] = []
        self._loading_combo = False
        self._loading_model_combo = False
        self._model_switching = ""
        self._model_pending: tuple[str, dict[str, Any]] | None = None
        self._previous_model_label = ""
        self._active_model_key = ""
        self._health_epoch = 0
        self._refresh_health_pending = False
        self._banner_kind = ""
        self._user_initial = _user_initial()

        self._model_switch_done.connect(self._on_model_switch_done)
        self._build_ui()
        self._load_model_combo()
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

        # Glowing neon frame around the whole page (mockup 58031.png).
        outer = QVBoxLayout(content)
        outer.setContentsMargins(16, 14, 16, 14)
        outer.setSpacing(0)
        self._frame = QFrame()
        self._frame.setObjectName("neonFrame")
        outer.addWidget(self._frame)

        layout = QVBoxLayout(self._frame)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(12)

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
        """Glass strip: avatar + brand + honest status + clock … chat controls."""
        toolbar = QFrame()
        toolbar.setObjectName("chatToolbar")
        outer = QVBoxLayout(toolbar)
        outer.setContentsMargins(16, 10, 16, 10)
        outer.setSpacing(8)

        # Top row (mockup): circular Maya avatar, brand, Online chip, Wi-Fi, clock.
        top = QHBoxLayout()
        top.setSpacing(12)
        avatar = MayaAvatar(toolbar, HEADER_AVATAR_SIZE)

        brand = QLabel(toolbar)
        brand.setObjectName("chatBrand")
        brand.setText(f'MAYA <span style="color: {NEON_CYAN};">AI</span>')

        self._neo_chip = QLabel("…", toolbar)
        self._neo_chip.setObjectName("neoChip")
        self._neo_chip.setToolTip("Checking the engine…")

        self._wifi_badge = WifiBadge(toolbar)

        self._page_clock = ClockLabel(toolbar)
        self._page_clock.setObjectName("pageClock")
        self._page_clock.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        self._page_clock.setToolTip("Current date and time")

        top.addWidget(avatar)
        top.addWidget(brand)
        top.addWidget(self._neo_chip)
        top.addStretch(1)
        top.addWidget(self._wifi_badge)
        top.addWidget(self._page_clock)
        outer.addLayout(top)

        # Controls row: persona, model, active model hint, New chat.
        bar = QHBoxLayout()
        bar.setSpacing(10)
        self._persona_combo = QComboBox(toolbar)
        self._persona_combo.setObjectName("pillCombo")
        self._persona_combo.setFixedWidth(170)
        self._persona_combo.currentIndexChanged.connect(self._on_persona_index)

        self._model_combo = QComboBox(toolbar)
        self._model_combo.setObjectName("pillCombo")
        self._model_combo.setFixedWidth(150)
        self._model_combo.setAccessibleName("Chat model")
        self._model_combo.setToolTip(
            "Pick who answers: FLM runs on the NPU, MAYA 3.0.0 / 3.1.0 run on the GPU"
        )
        self._model_combo.currentIndexChanged.connect(self._on_model_index)

        self._model_label = QLabel("", toolbar)
        self._model_label.setObjectName("glassCardHint")
        self._model_label.setMaximumWidth(160)

        self._new_chat_button = QPushButton("New chat", toolbar)
        self._new_chat_button.setObjectName("ghostNeo")
        self._new_chat_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._new_chat_button.clicked.connect(lambda: self.new_chat())

        bar.addWidget(self._persona_combo)
        bar.addWidget(self._model_combo)
        bar.addWidget(self._model_label)
        bar.addStretch(1)
        bar.addWidget(self._new_chat_button)
        outer.addLayout(bar)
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
        """Glass pill: mic · input · image · circular send/stop (mockup)."""
        bar = QFrame()
        bar.setObjectName("composerBar")
        # Preferred would split the page with the transcript; cap it at its
        # size hint so the scroll area keeps all the leftover height.
        bar.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        row = QHBoxLayout(bar)
        row.setContentsMargins(14, 10, 14, 10)
        row.setSpacing(10)

        self._mic_button = QPushButton()
        self._mic_button.setIcon(glyph_icon("mic", "#FFFFFF", 22))
        self._mic_button.setIconSize(QSize(22, 22))
        self._mic_button.setObjectName("composerMic")
        self._mic_button.setFixedSize(46, 46)
        self._mic_button.setEnabled(False)
        self._mic_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._mic_button.setAccessibleName("Voice input")
        # Honest: the chat page has no STT input of its own — never a placeholder.
        self._mic_button.setToolTip("Voice input is off — turn it on in the Voice page")

        self._input = QPlainTextEdit()
        self._input.setObjectName("composerInput")
        self._input.setPlaceholderText("Type your message…")
        self._input.setFixedHeight(66)
        self._input.setAccessibleName("Message")
        self._input.installEventFilter(self)

        self._image_button = QPushButton()
        self._image_button.setIcon(glyph_icon("image", "#FFFFFF", 20))
        self._image_button.setIconSize(QSize(20, 20))
        self._image_button.setObjectName("composerIcon")
        self._image_button.setFixedSize(38, 38)
        self._image_button.setEnabled(False)
        self._image_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._image_button.setAccessibleName("Attach image")
        self._image_button.setToolTip("Local model reads text only")

        self._send_button = QPushButton()
        self._send_button.setIcon(glyph_icon("send", "#FFFFFF", 20))
        self._send_button.setIconSize(QSize(20, 20))
        self._send_button.setObjectName("sendButton")
        self._send_button.setFixedSize(46, 46)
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
        epoch = self._health_epoch
        worker.result.connect(
            lambda ok, detail, model, e=epoch: self._on_health(ok, detail, model, e)
        )
        worker.finished.connect(worker.deleteLater)
        worker.finished.connect(self._clear_health_worker)
        self._health_worker = worker
        worker.start()

    def _clear_health_worker(self) -> None:
        self._health_worker = None
        if self._refresh_health_pending:
            self._refresh_health_pending = False
            QTimer.singleShot(0, self.refresh_health)

    def _refresh_health_after_switch(self) -> None:
        if self._health_worker is not None and self._health_worker.isRunning():
            self._refresh_health_pending = True
            return
        self.refresh_health()

    def _on_health(self, ok: bool, detail: str, model: str, epoch: int | None = None) -> None:
        if epoch is not None and epoch != self._health_epoch:
            # Result of a probe started before a model switch: ignore it.
            return
        if not self._chat.engine_enabled:
            # The switch changed while this probe was running: ignore it.
            self.refresh_health()
            return
        if self._model_switching:
            # A model switch is in flight; its completion triggers a fresh probe.
            return
        if ok:
            if self._banner_kind in {"", "engine"}:
                self._hide_banner()
            label = model or self._chat.model or "Lemonade"
            self._model_label.setText(label)
            self._set_chip(True, label)
            self.engine_status.emit("Engine ready", "ok")
            if not self._model_switching:
                mapped = _model_choice_key(label)
                if mapped is not None and mapped != self._active_model_key:
                    self._active_model_key = mapped
                    self._select_model_combo(mapped)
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
            avatar = MayaAvatar(row, AVATAR_SIZE)
            row_layout.addWidget(avatar)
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

    # -- model selector ----------------------------------------------

    def _load_model_combo(self) -> None:
        self._loading_model_combo = True
        self._model_combo.clear()
        for key, label, _hardware, _model in MODEL_CHOICES:
            self._model_combo.addItem(label, key)
            self._model_combo.setItemData(
                self._model_combo.count() - 1,
                MODEL_TOOLTIPS.get(key, label),
                Qt.ItemDataRole.ToolTipRole,
            )
        key = self._preferred_model_key()
        index = self._model_combo.findData(key)
        self._model_combo.setCurrentIndex(max(0, index))
        self._active_model_key = str(self._model_combo.currentData() or "")
        self._loading_model_combo = False

    def _preferred_model_key(self) -> str:
        hardware = ""
        model = ""
        if self._repository is not None:
            try:
                hardware = str(
                    self._repository.get("engine.hardware", "") or ""
                ).strip().lower()
                model = str(self._repository.get("engine.model", "") or "").strip()
            except Exception:  # noqa: BLE001 - a broken config must not block chat
                hardware, model = "", ""
        if not hardware and not model:
            hardware = str(getattr(self._engine, "hardware", "") or "").strip().lower()
            model = str(getattr(self._engine, "model", "") or "").strip()
        if hardware == "npu":
            return "flm"
        mapped = _model_choice_key(model)
        return mapped or "3.0.0"

    def _select_model_combo(self, key: str) -> None:
        index = self._model_combo.findData(key)
        if index < 0:
            return
        self._loading_model_combo = True
        self._model_combo.setCurrentIndex(index)
        self._loading_model_combo = False

    def _on_model_index(self, _index: int) -> None:
        if self._loading_model_combo:
            return
        key = str(self._model_combo.currentData() or "")
        if not key or key == self._active_model_key:
            return
        if self._model_switching or self.is_generating:
            self._select_model_combo(self._active_model_key)
            return
        self._apply_model_choice(key)

    def _persist_model_choice(self, changes: dict[str, Any]) -> bool:
        if not changes:
            return True
        if self._repository is not None:
            try:
                self._repository.update(changes)
            except Exception as exc:  # noqa: BLE001 - shown in the banner
                self._show_banner(
                    f"Could not save model choice: {exc}", retry=False, kind="engine"
                )
                return False
        self.model_changed.emit(dict(changes))
        return True

    def _apply_model_choice(self, key: str) -> None:
        choice = _model_choice(key)
        if choice is None:
            return
        label, hardware, model = choice
        changes: dict[str, Any] = {"engine.hardware": hardware}
        if key == "flm":
            changes["engine.npu_model"] = model
        else:
            changes["engine.model"] = model
        changes = {k: v for k, v in changes.items() if v}

        if not self._chat.engine_enabled:
            if not self._persist_model_choice(changes):
                self._select_model_combo(self._active_model_key)
                return
            self._active_model_key = key
            self._select_model_combo(key)
            self._show_banner(
                f"{label} saved. Lemonade is off in Settings → AI Engine.",
                state="info",
                retry=False,
                kind="info",
            )
            return

        switcher = getattr(self._engine, "switch_model", None)
        if not callable(switcher):
            if not self._persist_model_choice(changes):
                self._select_model_combo(self._active_model_key)
                return
            self._active_model_key = key
            self._select_model_combo(key)
            return

        self._model_pending = (key, changes)
        self._model_switching = key
        self._health_epoch += 1  # ignore any probe started before the switch
        self._previous_model_label = self._model_label.text()
        self._model_combo.setEnabled(False)
        self._model_label.setText(f"Loading {label}…")
        self._show_banner(
            f"Loading {label} ({model})… first load can take up to ~35s on NPU.",
            state="info",
            retry=False,
            kind="engine",
        )
        self.engine_status.emit(f"Loading {label}…", "warn")

        def worker() -> None:
            try:
                status = switcher(hardware, model)
                if not isinstance(status, dict):
                    status = {}
                ready = bool(status.get("ready", True))
                actual = str(status.get("model") or model)
                device = str(status.get("device") or "")
                if ready:
                    detail = f"{actual} · {device.upper()}" if device else actual
                    self._model_switch_done.emit(True, detail, key)
                else:
                    message = str(
                        status.get("error_message")
                        or status.get("error_code")
                        or "switch failed"
                    )
                    self._model_switch_done.emit(False, message, key)
            except Exception as exc:  # noqa: BLE001 - shown in the banner
                self._model_switch_done.emit(False, str(exc), key)

        threading.Thread(target=worker, name="maya-model-switch", daemon=True).start()

    def _on_model_switch_done(self, ok: bool, detail: str, key: str) -> None:
        pending = self._model_pending
        self._model_pending = None
        self._model_switching = ""
        self._model_combo.setEnabled(self._worker is None)
        choice = _model_choice(key)
        label = choice[0] if choice else key
        if ok:
            pending_key = pending[0] if pending else key
            changes = pending[1] if pending else {}
            if not self._persist_model_choice(changes):
                self._select_model_combo(self._active_model_key)
                self._model_label.setText(self._previous_model_label)
                self.refresh_health()
                return
            self._active_model_key = pending_key
            self._select_model_combo(pending_key)
            self._model_label.setText(detail)
            if self._banner_kind == "engine":
                self._hide_banner()
            self.engine_status.emit("Engine ready", "ok")
            self._refresh_health_after_switch()
            return
        self._select_model_combo(self._active_model_key)
        self._model_label.setText(self._previous_model_label)
        self._show_banner(
            f"Could not load {label}: {detail}", retry=False, kind="model"
        )
        self.engine_status.emit("Model switch failed", "error")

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
        # Circular send button morphs into a stop square while streaming.
        self._send_button.setIcon(glyph_icon("stop" if generating else "send", "#FFFFFF", 20))
        state = "stop" if generating else ""
        if self._send_button.property("state") != state:
            self._send_button.setProperty("state", state)
            self._send_button.style().unpolish(self._send_button)
            self._send_button.style().polish(self._send_button)
        self._send_button.setAccessibleName("Stop reply" if generating else "Send")
        self._input.setEnabled(not generating)
        self._persona_combo.setEnabled(not generating)
        self._model_combo.setEnabled(not generating and not self._model_switching)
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
    def model_combo(self) -> QComboBox:
        return self._model_combo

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
