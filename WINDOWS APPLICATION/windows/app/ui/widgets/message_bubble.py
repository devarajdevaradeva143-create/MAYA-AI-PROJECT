"""Chat message bubble — neon glass look (mockup design).

Assistant bubbles are glass with a cyan border, a source meta line and a
creation timestamp; user bubbles carry the blue gradient and white text.
"""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from app.ui.theme import NEON_TEXT_SOFT

BUBBLE_MAX_WIDTH = 620


def _creation_time() -> str:
    """`h:mm AM/PM` stamp for the moment the bubble was created."""
    now = datetime.now()
    hour = now.strftime("%I").lstrip("0") or "12"
    return f"{hour}:{now.strftime('%M')} {now.strftime('%p')}"


class MessageBubble(QFrame):
    """Rounded bubble; `append` is used while the reply streams in."""

    def __init__(
        self,
        role: str,
        text: str = "",
        parent: QWidget | None = None,
        source: str = "",
    ) -> None:
        super().__init__(parent)
        self.role = role
        self._source = source
        self.setObjectName("bubbleUserNeo" if role == "user" else "bubbleAssistantNeo")
        self.setMaximumWidth(BUBBLE_MAX_WIDTH)

        self._text = text
        self._label = QLabel(text)
        self._label.setWordWrap(True)
        self._label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self._label.setMaximumWidth(BUBBLE_MAX_WIDTH - 32)
        # Explicit neon colours: the page palette is unreadable on the glass.
        if role == "user":
            # White on the blue gradient (same white the neon QSS uses).
            self._label.setStyleSheet("color: #FFFFFF;")
        else:
            self._label.setStyleSheet(f"color: {NEON_TEXT_SOFT};")

        self._meta = QLabel(source)
        self._meta.setObjectName("glassCardHint")
        self._meta.setVisible(bool(source))

        self._time = QLabel(_creation_time())
        self._time.setObjectName("bubbleTime")
        self._time.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        # Sent/delivered double check on user bubbles (mockup).
        self._check = QLabel("✓✓")
        self._check.setObjectName("bubbleCheck")
        self._check.setVisible(role == "user")

        bottom = QHBoxLayout()
        bottom.setContentsMargins(0, 0, 0, 0)
        bottom.setSpacing(4)
        bottom.addStretch(1)
        bottom.addWidget(self._time)
        bottom.addWidget(self._check)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 8)
        layout.setSpacing(4)
        layout.addWidget(self._meta)
        layout.addWidget(self._label)
        layout.addLayout(bottom)

        self._sync_wrap_width()

    def _sync_wrap_width(self) -> None:
        """Long text wraps at a comfortable width; short text hugs.

        Qt gives a word-wrapped QLabel a narrow preferred width, which would
        turn bubbles into tall thin columns — floor it from the raw text.
        """
        ideal = self._label.fontMetrics().horizontalAdvance(self._label.text())
        self._label.setMinimumWidth(min(ideal + 12, BUBBLE_MAX_WIDTH - 60))

    @property
    def source(self) -> str:
        """Who produced this reply ("Lemonade", "Gemini"), empty when unknown."""
        return self._source

    @property
    def time(self) -> str:
        """`h:mm AM/PM` stamp set when the bubble was created."""
        return self._time.text()

    def set_placeholder(self, text: str) -> None:
        """Show a hint until the first chunk arrives (never stored as text)."""
        if not self._text:
            self._label.setText(text)
            self._sync_wrap_width()

    def append(self, chunk: str) -> None:
        self._text += chunk
        self._label.setText(self._text)
        self._sync_wrap_width()

    def set_text(self, text: str) -> None:
        self._text = text
        self._label.setText(text)
        self._sync_wrap_width()

    def text(self) -> str:
        return self._text
