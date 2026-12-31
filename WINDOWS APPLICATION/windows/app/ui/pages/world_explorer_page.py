"""World Explorer page — embedded 3D Earth (Cesium) hosted locally.

The page starts the loopback World Explorer server on demand and shows the
built React/Cesium frontend in a ``QWebEngineView``. Without Google API keys
the bundled Natural Earth globe still works offline.
"""

from __future__ import annotations

import logging
import threading
from typing import Any

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

logger = logging.getLogger("maya.ui.world_explorer")


class WorldExplorerPage(QWidget):
    """Embedded World Explorer web view with a small loading/error panel."""

    _ready = Signal(str)
    _failed = Signal(str)

    def __init__(
        self,
        service: Any | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("worldExplorerPage")
        self._service = service
        self._url = ""
        self._loading = False
        self._view: Any = None

        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(24, 16, 24, 16)
        self._layout.setSpacing(10)

        self._status = QWidget(self)
        status_layout = QVBoxLayout(self._status)
        status_layout.setContentsMargins(0, 0, 0, 0)
        status_layout.setSpacing(10)
        status_layout.addStretch(1)

        self._status_title = QLabel("World Explorer")
        self._status_title.setObjectName("emptyTitle")
        self._status_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        status_layout.addWidget(self._status_title)

        self._status_label = QLabel("Starting World Explorer…")
        self._status_label.setObjectName("emptyHint")
        self._status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._status_label.setWordWrap(True)
        status_layout.addWidget(self._status_label)

        self._retry_button = QPushButton("Retry")
        self._retry_button.setFixedHeight(32)
        self._retry_button.setVisible(False)
        self._retry_button.clicked.connect(self._retry)
        status_layout.addWidget(self._retry_button, 0, Qt.AlignmentFlag.AlignCenter)
        status_layout.addStretch(2)

        self._layout.addWidget(self._status, 1)

        self._ready.connect(self._on_ready)
        self._failed.connect(self._on_failed)
        self._start()

    @property
    def url(self) -> str:
        return self._url

    def _start(self) -> None:
        if self._loading or self._url:
            return
        self._loading = True
        self._show_status("Starting World Explorer…", retry=False)
        service_override = self._service

        def work() -> None:
            try:
                service = service_override
                if service is None:
                    from app.services.world_explorer_service import (
                        shared_world_explorer,
                    )

                    service = shared_world_explorer()
                if not getattr(service, "running", False):
                    service.start()
                url = str(getattr(service, "url", "") or "")
                if not url:
                    error = str(getattr(service, "last_error", "") or "")
                    raise RuntimeError(
                        error or "World Explorer server did not report a URL"
                    )
                self._ready.emit(url)
            except Exception as exc:  # noqa: BLE001 - show error in the page
                self._failed.emit(str(exc))

        threading.Thread(
            target=work, name="maya-world-explorer-page", daemon=True
        ).start()

    def _retry(self) -> None:
        if self._loading:
            return
        self._url = ""
        self._start()

    def _show_status(self, text: str, *, retry: bool) -> None:
        self._status_label.setText(text)
        self._retry_button.setVisible(retry)
        if self._view is not None:
            self._view.hide()
        self._status.show()

    def _on_ready(self, url: str) -> None:
        self._loading = False
        self._url = url
        try:
            from PySide6.QtWebEngineWidgets import QWebEngineView
        except Exception as exc:  # noqa: BLE001 - bundled runtime may lack it
            logger.warning("Qt WebEngine unavailable: %s", exc)
            self._url = ""
            self._show_status(
                "The embedded browser (Qt WebEngine) is not available in this build.",
                retry=False,
            )
            return

        if self._view is None:
            view = QWebEngineView(self)
            view.setObjectName("worldExplorerView")
            view.setMinimumHeight(360)
            self._view = view
            self._layout.addWidget(view, 1)
        self._status.hide()
        self._view.show()
        self._view.setUrl(QUrl(url))

    def _on_failed(self, message: str) -> None:
        self._loading = False
        detail = message.strip() or "Unknown error"
        self._show_status(
            f"World Explorer could not start.\n{detail}",
            retry=True,
        )
