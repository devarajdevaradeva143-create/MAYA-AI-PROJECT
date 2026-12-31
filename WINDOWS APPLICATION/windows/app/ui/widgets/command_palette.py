"""Command palette (Ctrl+K): searchable actions over the main window."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from PySide6.QtCore import QEvent, QSize, Qt, QTimer
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.ui.widgets.glyphs import GLYPH_NAMES, glyph_icon
from app.ui.widgets.overlay import OverlayDialog


@dataclass(slots=True)
class PaletteAction:
    """One runnable command shown in the palette."""

    id: str
    label: str
    run: Callable[[], Any]
    hint: str = ""
    keywords: str = ""
    icon: str = "•"


class CommandPalette(OverlayDialog):
    """Searchable list of app actions; arrow keys move, Enter runs, Esc closes."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(
            parent,
            card_width=620,
            align_top=True,
            top_ratio=0.12,
            object_name="commandPalette",
        )
        self.setWindowTitle("Command palette")
        self._actions: list[PaletteAction] = []
        self._filtered: list[PaletteAction] = []

        layout = QVBoxLayout(self.card)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        search_row = QFrame()
        search_row.setObjectName("paletteSearchRow")
        search_layout = QHBoxLayout(search_row)
        search_layout.setContentsMargins(16, 10, 14, 10)
        search_layout.setSpacing(10)

        self._search_icon = QLabel()
        self._search_icon.setPixmap(glyph_icon("search", "#8C8C8C", 18).pixmap(18, 18))
        self._search_icon.setFixedSize(18, 18)
        self._search_icon.setObjectName("paletteSearchIcon")
        self.query_input = QLineEdit()
        self.query_input.setObjectName("paletteSearch")
        self.query_input.setPlaceholderText("Type a command or page name…")
        self.query_input.setAccessibleName("Search commands")
        self.query_input.setClearButtonEnabled(False)
        self.query_input.textChanged.connect(self._apply_filter)
        self.query_input.installEventFilter(self)

        kbd = QLabel("esc")
        kbd.setObjectName("kbdLabel")
        kbd.setAlignment(Qt.AlignmentFlag.AlignCenter)

        search_layout.addWidget(self._search_icon)
        search_layout.addWidget(self.query_input, 1)
        search_layout.addWidget(kbd)

        section = QLabel("Commands")
        section.setObjectName("paletteSectionLabel")
        section.setContentsMargins(16, 10, 16, 2)

        self.list = QListWidget()
        self.list.setObjectName("paletteList")
        self.list.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.list.setSelectionMode(QListWidget.SelectionMode.SingleSelection)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.setMaximumHeight(360)
        self.list.setMinimumHeight(300)
        self.list.itemClicked.connect(self._on_item_clicked)

        self.empty_label = QLabel("No commands match.")
        self.empty_label.setObjectName("paletteEmpty")
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_label.hide()

        footer = QFrame()
        footer.setObjectName("paletteFooter")
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(16, 8, 16, 8)
        footer_layout.setSpacing(8)
        hints = QLabel("↑ ↓  navigate     ↵  run")
        hints.setObjectName("paletteFooterLabel")
        brand = QLabel("Maya command palette")
        brand.setObjectName("paletteFooterLabel")
        footer_layout.addWidget(hints)
        footer_layout.addStretch(1)
        footer_layout.addWidget(brand)

        layout.addWidget(search_row)
        layout.addWidget(section)
        layout.addWidget(self.list)
        layout.addWidget(self.empty_label)
        layout.addWidget(footer)

    # -- data ---------------------------------------------------------

    def set_actions(self, actions: list[PaletteAction]) -> None:
        self._actions = list(actions)
        self._apply_filter(self.query_input.text())

    @property
    def actions(self) -> list[PaletteAction]:
        return list(self._actions)

    @property
    def filtered(self) -> list[PaletteAction]:
        return list(self._filtered)

    def _apply_filter(self, text: str = "") -> None:
        term = " ".join(str(text).lower().split())
        if not term:
            self._filtered = list(self._actions)
        else:
            self._filtered = [
                action
                for action in self._actions
                if term in f"{action.label} {action.keywords} {action.hint}".lower()
            ]
        self._rebuild_list(term)

    def _rebuild_list(self, term: str) -> None:
        self.list.clear()
        for action in self._filtered:
            item = QListWidgetItem()
            item.setSizeHint(QSize(0, 44))
            item.setData(Qt.ItemDataRole.UserRole, action.id)
            item.setToolTip(action.label)
            self.list.addItem(item)
            self.list.setItemWidget(item, self._make_row(action))
        has_rows = bool(self._filtered)
        self.list.setVisible(has_rows)
        self.empty_label.setVisible(not has_rows)
        if not has_rows:
            self.empty_label.setText(f'No commands match "{term}".')
        else:
            self.list.setCurrentRow(0)

    @staticmethod
    def _make_row(action: PaletteAction) -> QWidget:
        row = QWidget()
        row.setObjectName("paletteRow")
        row.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        layout = QHBoxLayout(row)
        layout.setContentsMargins(10, 6, 10, 6)
        layout.setSpacing(10)

        if action.icon in GLYPH_NAMES:
            icon = QLabel()
            icon.setPixmap(glyph_icon(action.icon, "#8C8C8C", 18).pixmap(18, 18))
        else:
            icon = QLabel(action.icon or "•")
        icon.setObjectName("paletteRowIcon")
        icon.setFixedSize(24, 24)
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)

        label = QLabel(action.label)
        label.setObjectName("paletteRowLabel")

        hint = QLabel(action.hint)
        hint.setObjectName("paletteRowHint")

        layout.addWidget(icon)
        layout.addWidget(label, 1)
        layout.addWidget(hint)
        return row

    # -- interaction --------------------------------------------------

    def _on_item_clicked(self, item: QListWidgetItem) -> None:
        row = self.list.row(item)
        if row >= 0:
            self._run_index(row)

    def _move_selection(self, delta: int) -> None:
        count = self.list.count()
        if count <= 0:
            return
        current = self.list.currentRow()
        if current < 0:
            current = 0 if delta > 0 else count - 1
        else:
            current = (current + delta) % count
        self.list.setCurrentRow(current)

    def run_current(self) -> None:
        self._run_index(self.list.currentRow())

    def _run_index(self, row: int) -> None:
        if not (0 <= row < len(self._filtered)):
            return
        action = self._filtered[row]
        self.accept()
        action.run()

    def eventFilter(self, watched, event) -> bool:  # noqa: N802 - Qt signature
        if watched is self.query_input and event.type() == QEvent.Type.KeyPress:
            key = event.key()
            if key == Qt.Key.Key_Down:
                self._move_selection(1)
                return True
            if key == Qt.Key.Key_Up:
                self._move_selection(-1)
                return True
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                self.run_current()
                return True
            if key == Qt.Key.Key_Escape:
                self.reject()
                return True
        return super().eventFilter(watched, event)

    # -- lifecycle ----------------------------------------------------

    def present(self) -> None:
        self.query_input.clear()
        self._apply_filter("")
        super().present()
        QTimer.singleShot(0, self.query_input.setFocus)
