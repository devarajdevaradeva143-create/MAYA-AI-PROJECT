"""Qt Quick (QML) desktop shell bootstrap.

The QML layer is created here and kept small: `QQmlApplicationEngine` loads
`app/qml/main.qml`, while :class:`QmlBridge` exposes the existing Python
services as properties/slots. If this module cannot be imported or the QML
fails to load, `app.main.run_gui` falls back to the classic Qt Widgets shell.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from PySide6.QtCore import QUrl
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickWindow
from PySide6.QtQuickControls2 import QQuickStyle

from app import paths
from app.ui.qml_bridge import QmlBridge, QmlTheme

QML_DIR_ENV = "MAYA_QML_DIR"
_STYLE_CONFIGURED = False


def qml_dir() -> Path:
    """Folder that contains `main.qml` (dev tree or frozen bundle)."""
    candidates: list[Path] = []
    override = os.environ.get(QML_DIR_ENV, "").strip()
    if override:
        candidates.append(Path(override).expanduser())
    candidates.append(Path(__file__).resolve().parents[1] / "qml")
    candidates.append(paths.APP_ROOT / "app" / "qml")
    for candidate in candidates:
        if (candidate / "main.qml").is_file():
            return candidate
    return candidates[-1]


class QmlAppController:
    """Small wrapper around the QML engine + root window used by `main.py`."""

    def __init__(
        self,
        engine: QQmlApplicationEngine,
        bridge: QmlBridge,
        source: Path,
    ) -> None:
        self._engine = engine
        self._bridge = bridge
        self._source = source
        self._window: QQuickWindow | None = None

    @property
    def engine(self) -> QQmlApplicationEngine:
        return self._engine

    @property
    def bridge(self) -> QmlBridge:
        return self._bridge

    @property
    def source(self) -> Path:
        return self._source

    def window(self) -> QQuickWindow | None:
        if self._window is not None:
            return self._window
        for root in self._engine.rootObjects():
            if isinstance(root, QQuickWindow):
                self._window = root
                return root
        return None

    def show(self) -> None:
        """Show, restore, raise and focus the main window."""
        window = self.window()
        if window is None:
            return
        window.showNormal()
        window.raise_()
        request_activate = getattr(window, "requestActivate", None)
        if callable(request_activate):
            request_activate()

    def hide(self) -> None:
        window = self.window()
        if window is not None:
            window.hide()

    def shutdown(self) -> None:
        """Stop timers and detach the bridge before the process exits."""
        window = self.window()
        if window is not None:
            try:
                self._bridge.saveWindowSize(int(window.width()), int(window.height()))
            except Exception:  # noqa: BLE001 - never block shutdown
                pass
        bridge = self._bridge
        for name in ("_pairing_timer", "_remote_approval_timer"):
            timer = getattr(bridge, name, None)
            if timer is not None:
                try:
                    timer.stop()
                except Exception:  # noqa: BLE001
                    pass
        try:
            context = self._engine.rootContext()
            context.setContextProperty("bridge", None)
            context.setContextProperty("Theme", None)
        except Exception:  # noqa: BLE001
            pass
        self._window = None


def _format_qml_warnings(engine: QQmlApplicationEngine) -> str:
    try:
        warnings = engine.warnings() or []
    except Exception:  # noqa: BLE001 - diagnostics must never hide the fallback
        return ""
    parts: list[str] = []
    for warning in warnings:
        try:
            text = warning.toString()
        except Exception:  # noqa: BLE001
            text = str(warning)
        text = text.strip()
        if text:
            parts.append(text)
    return "; ".join(parts)


def _find_window_root(engine: QQmlApplicationEngine) -> QQuickWindow | None:
    for root in engine.rootObjects():
        if isinstance(root, QQuickWindow):
            return root
    return None


def create_qml_app(
    *,
    repository: Any | None = None,
    theme: QmlTheme | None = None,
    bridge: QmlBridge | None = None,
    tray_available: bool = False,
    start_hidden: bool = False,
    qml_path: Path | str | None = None,
    engine: QQmlApplicationEngine | None = None,
) -> QmlAppController:
    """Create the QML engine, register the bridge and load `main.qml`.

    Raises on any load failure so the caller can fall back to the widgets UI.
    """
    source = Path(qml_path) if qml_path is not None else qml_dir() / "main.qml"
    if not source.is_file():
        raise FileNotFoundError(f"QML UI not found: {source}")

    global _STYLE_CONFIGURED
    if not _STYLE_CONFIGURED:
        try:
            QQuickStyle.setStyle("Basic")
        except Exception:  # noqa: BLE001 - style selection is best effort
            pass
        _STYLE_CONFIGURED = True

    active_bridge = bridge or QmlBridge(
        repository=repository,
        theme=theme,
        tray_available=tray_available,
    )
    qml_engine = engine or QQmlApplicationEngine()
    context = qml_engine.rootContext()
    context.setContextProperty("bridge", active_bridge)
    context.setContextProperty("Theme", active_bridge.theme)

    qml_engine.addImageProvider("mayaqr", active_bridge.qr_provider)
    qml_engine.addImageProvider("mayaremote", active_bridge.remote_provider)
    qml_engine.addImageProvider("mayaglyph", active_bridge.glyph_provider)

    qml_engine.load(QUrl.fromLocalFile(str(source.resolve())))
    if not qml_engine.rootObjects():
        details = _format_qml_warnings(qml_engine)
        suffix = f" ({details})" if details else ""
        raise RuntimeError(f"QML UI failed to load: {source}{suffix}")

    controller = QmlAppController(qml_engine, active_bridge, source.resolve())
    if controller.window() is None:
        raise RuntimeError(f"QML UI has no window root: {source}")
    if start_hidden:
        controller.hide()
    return controller
