"""Modal overlay shell shared by the command palette and Quick Ask.

The overlay covers the main window client area with a translucent backdrop
and centres a single glass card, mirroring the desktop UI design.
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QPoint, QRect, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QDialog, QFrame, QVBoxLayout, QWidget


class OverlayDialog(QDialog):
    """Frameless modal dialog sized to its parent window with a dim backdrop."""

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        card_width: int = 640,
        align_top: bool = False,
        top_ratio: float = 0.0,
        object_name: str = "overlayDialog",
    ) -> None:
        super().__init__(parent)
        self.setObjectName(object_name)
        self.setWindowFlags(
            Qt.WindowType.Dialog
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.NoDropShadowWindowHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setModal(True)
        self._card_width = card_width
        self._align_top = align_top
        self._top_ratio = top_ratio
        self._window: QWidget | None = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(24, 24, 24, 24)
        outer.setSpacing(0)
        self._outer = outer

        self.card = QFrame(self)
        self.card.setObjectName("overlayCard")
        self.card.setFixedWidth(card_width)
        outer.addWidget(
            self.card,
            0,
            Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
        )
        if align_top:
            outer.addStretch(1)

    # -- geometry -----------------------------------------------------

    def _track_parent(self) -> None:
        parent = self.parentWidget()
        window = parent.window() if parent is not None else None
        if window is self._window:
            return
        if self._window is not None:
            try:
                self._window.removeEventFilter(self)
            except RuntimeError:
                pass
        self._window = window
        if window is not None:
            window.installEventFilter(self)

    def _sync_geometry(self) -> None:
        window = self._window
        if window is None:
            return
        size = window.size()
        if size.width() < 100 or size.height() < 100:
            self.resize(900, 640)
            return
        top_left = window.mapToGlobal(QPoint(0, 0))
        self.setGeometry(QRect(top_left, size))
        self.card.setFixedWidth(max(320, min(self._card_width, size.width() - 48)))
        top = 24
        if self._align_top and self._top_ratio > 0:
            top = max(24, int(size.height() * self._top_ratio))
        self._outer.setContentsMargins(24, top, 24, 24)

    def eventFilter(self, watched, event) -> bool:  # noqa: N802 - Qt signature
        if watched is self._window and event.type() in (
            QEvent.Type.Resize,
            QEvent.Type.Move,
        ):
            if self.isVisible():
                self._sync_geometry()
        return super().eventFilter(watched, event)

    def present(self) -> None:
        """Show the overlay over the parent window and take keyboard focus."""
        self._track_parent()
        self._sync_geometry()
        self.show()
        self.raise_()
        self.activateWindow()

    # -- painting / input --------------------------------------------

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt signature
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(2, 8, 20, 150))
        painter.end()

    def mousePressEvent(self, event) -> None:  # noqa: N802 - Qt signature
        if not self.card.geometry().contains(event.position().toPoint()):
            self.reject()
            return
        super().mousePressEvent(event)

    def keyPressEvent(self, event) -> None:  # noqa: N802 - Qt signature
        if event.key() == Qt.Key.Key_Escape:
            self.reject()
            return
        super().keyPressEvent(event)
