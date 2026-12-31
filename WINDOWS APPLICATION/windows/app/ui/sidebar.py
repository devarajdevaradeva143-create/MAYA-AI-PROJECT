"""Left navigation sidebar (logo, 8 sections, version footer)."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
)

from app import __version__
from app.ui.theme import NEON_CYAN, NEON_TEXT_SOFT, SIDEBAR_WIDTH
from app.ui.widgets.glyphs import glyph_icon

NAV_ITEMS: tuple[tuple[str, str, str], ...] = (
    ("chat", "chat", "Chat"),
    ("voice", "waveform", "Voice"),
    ("monitor", "chip", "Monitoring"),
    ("world_explorer", "globe", "World Explorer"),
    ("phone_remote", "phone", "Phone Remote"),
    ("teacher", "book", "English Teacher"),
    ("security", "shield", "Security"),
    ("settings", "sliders", "Settings"),
)


class Sidebar(QFrame):
    """Vertical nav; emits `navigate(key)` and keeps one item checked."""

    navigate = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("sidebar")
        self.setFixedWidth(SIDEBAR_WIDTH)

        self._buttons: dict[str, QPushButton] = {}
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 20, 14, 16)
        layout.setSpacing(4)

        # Two-tone wordmark: "MAYA" white + "AI" neon cyan (inline spans beat
        # the QLabel#logo QSS colour, verified by offscreen snapshot).
        logo = QLabel()
        logo.setObjectName("logo")
        logo.setTextFormat(Qt.TextFormat.RichText)
        logo.setText(
            f'<span style="color:#FFFFFF">MAYA</span>'
            f'<span style="color:{NEON_CYAN}"> AI</span>'
        )
        hint = QLabel("Your Intelligent Assistant")
        hint.setObjectName("logoHint")
        layout.addWidget(logo)
        layout.addWidget(hint)
        layout.addSpacing(18)

        for key, icon, label in NAV_ITEMS:
            button = QPushButton(label)
            button.setIcon(glyph_icon(icon, NEON_TEXT_SOFT, 18))
            button.setIconSize(QSize(18, 18))
            button.setObjectName("navButton")
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            button.clicked.connect(lambda _checked=False, k=key: self.navigate.emit(k))
            self._group.addButton(button)
            self._buttons[key] = button
            layout.addWidget(button)

        layout.addStretch(1)

        footer = QLabel(f"v{__version__}")
        footer.setObjectName("logoHint")
        footer.setAlignment(Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(footer)

    # -- api ----------------------------------------------------------

    def set_active(self, key: str) -> None:
        button = self._buttons.get(key)
        if button is None:
            return
        button.setChecked(True)
        self.navigate.emit(key)

    def button(self, key: str) -> QPushButton:
        return self._buttons[key]

    def keys(self) -> tuple[str, ...]:
        return tuple(self._buttons)
