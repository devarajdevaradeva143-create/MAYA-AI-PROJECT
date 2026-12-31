"""QApplication bootstrap for the Maya AI desktop app.

PySide6 is imported lazily inside :func:`run_gui` so headless server mode can
run on a machine without Qt (and `custom.server` never sees a Qt import).
"""

from __future__ import annotations

import argparse
import os
import sys
import threading
from collections.abc import Sequence

from app import __version__, paths
from app.logging_setup import install_excepthook, setup_logging

# Resolve `MAYA AI\` once, from the exe location when packaged, and publish it
# as MAYA_AI_HOME so `JARVIS\custom` (config, memory, voice) uses the same
# folder instead of its own __file__-based guess.
paths.export_maya_ai_home()

APP_TITLE = "Maya AI"
DEFAULT_WIDTH = 1180
DEFAULT_HEIGHT = 760

# Try to import pystray for tray functionality; fall back gracefully if not available.
try:
    import pystray
    from PIL import Image, ImageDraw
    HAS_PYSTRAY = True
except ImportError:
    HAS_PYSTRAY = False


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="maya", description="Maya AI desktop app")
    parser.add_argument(
        "--headless",
        action="store_true",
        help="run only the phone server (no window)",
    )
    parser.add_argument(
        "--tray",
        action="store_true",
        help="start minimized to the system tray (shows window on demand)",
    )
    parser.add_argument(
        "--tray-only",
        action="store_true",
        help="start only the system tray icon (no main window, for autostart)",
    )
    parser.add_argument(
        "--native-status",
        action="store_true",
        help="print the hybrid native core status (Rust/C++) and exit",
    )
    parser.add_argument(
        "--classic-ui",
        action="store_true",
        help="use the classic Qt Widgets interface instead of the QML interface",
    )
    parser.add_argument("--version", action="version", version=f"Maya AI {__version__}")
    return parser.parse_args(argv)


def _setting_enabled(value: object) -> bool:
    if isinstance(value, str):
        return value.strip().lower() not in {"false", "no", "off", "0"}
    return bool(value)


def _print_native_status() -> int:
    """Print Python / Rust / C++ backend status for `--native-status`."""
    try:
        from custom.tools import native_bridge

        status = native_bridge.native_status()
    except Exception as exc:  # noqa: BLE001 - CLI must report, not crash
        print(f"Native status unavailable: {exc}")
        return 1
    print(f"Native directory: {status.get('dir') or '(not found)'}")
    for key, label in (("python", "Python"), ("rust", "Rust core"), ("cpp", "C++ audio core")):
        info = status.get(key) or {}
        if key == "python" or info.get("active"):
            state = "active"
        elif status.get("disabled"):
            state = "disabled"
        else:
            state = "fallback"
        version = str(info.get("version") or "-")
        detail = str(info.get("detail") or "")
        tail = f" - {detail}" if detail else ""
        print(f"{label}: {state}, version {version}{tail}")
    return 0


def _log_native_status(logger) -> None:
    """Log a one-line hybrid native summary at startup (never blocks)."""
    try:
        from custom.tools import native_bridge

        status = native_bridge.native_status()
    except Exception as exc:  # noqa: BLE001 - never block startup
        logger.warning("Native core status check failed: %s", exc)
        return
    bits = [f"Python {status.get('python', {}).get('version') or ''}".strip()]
    for key, label in (("rust", "Rust"), ("cpp", "C++")):
        info = status.get(key) or {}
        if info.get("active"):
            version = str(info.get("version") or "")
            bits.append(f"{label} {version}".strip())
        elif status.get("disabled"):
            bits.append(f"{label} disabled")
        else:
            bits.append(f"{label} fallback")
    logger.info("Hybrid native core: %s", ", ".join(bits))


def create_main_window():
    """Real shell (sidebar + pages). Phase 1 replaces the Phase 0 blank window."""
    from app.settings_repository import SettingsRepository
    from app.ui.main_window import MayaMainWindow

    repository = SettingsRepository()
    return MayaMainWindow(repository=repository)


def _make_tray_icon(icon_name: str = "Maya") -> pystray.Icon:
    """Create a tray icon with the given name.

    If pystray / PIL are not available, returns a no-op icon object.
    """
    if not HAS_PYSTRAY:
        # Return a simple object with minimal needed methods so the
        # caller can check `is_active` and not crash.
        class _NoopIcon:
            def run(self):  # type: ignore[override]
                pass
            def stop(self):  # type: ignore[override]
                pass
            def run_detached(self):  # type: ignore[override]
                pass
            @property
            def menu(self):  # type: ignore[override]
                return None
            @menu.setter
            def menu(self, value):  # type: ignore[override]
                pass
            @property
            def double_click_callback(self):  # type: ignore[override]
                return None
            @double_click_callback.setter
            def double_click_callback(self, value):  # type: ignore[override]
                pass
        return _NoopIcon()

    # Build a minimal in-memory icon (256x256, white on transparent).
    img = Image.new("RGB", (256, 256), (30, 30, 30))
    draw = ImageDraw.Draw(img)
    draw.text((128 - 40, 128 - 8), icon_name, fill=(255, 255, 255))
    return pystray.Icon(icon_name, img, title="Maya AI")


def run_gui(
    argv: Sequence[str] | None = None,
    start_hidden: bool = False,
    tray_only: bool = False,
    classic_ui: bool = False,
) -> int:
    """Start the Qt app. Returns the process exit code.

    Args:
        argv: Command-line arguments.
        start_hidden: Start with main window hidden (minimized to tray).
        tray_only: Start only the system tray icon, no main window at all (for autostart).
        classic_ui: Use the classic Qt Widgets shell instead of the QML shell.
    """
    logger = setup_logging()
    install_excepthook(logger)
    logger.info("Starting Maya AI desktop %s", __version__)
    _log_native_status(logger)

    from PySide6.QtCore import QCoreApplication, QObject, Qt, Signal
    from PySide6.QtWidgets import QApplication

    from app.settings_repository import SettingsRepository
    from app.single_instance import SingleInstance
    from app.ui.main_window import MayaMainWindow
    from app.ui.theme import ThemeManager

    use_classic = (
        classic_ui or os.environ.get("MAYA_UI", "").strip().lower() == "classic"
    )
    if QApplication.instance() is None:
        try:
            QCoreApplication.setAttribute(
                Qt.ApplicationAttribute.AA_ShareOpenGLContexts, True
            )
        except Exception:  # noqa: BLE001 - required only for embedded WebEngine
            pass
        if not use_classic and not tray_only:
            try:
                from PySide6.QtWebEngineQuick import QtWebEngineQuick

                QtWebEngineQuick.initialize()
            except Exception as exc:  # noqa: BLE001 - page shows a clear fallback
                logger.warning("Qt WebEngine Quick unavailable: %s", exc)

    app = QApplication.instance() or QApplication(list(argv) if argv else sys.argv)
    app.setApplicationName(APP_TITLE)
    app.setApplicationDisplayName(APP_TITLE)
    app.setOrganizationName("MayaAI")
    # The lock dialog is the only window while the PIN is checked. With the Qt
    # default, closing it triggers "last window closed" and quits the app before
    # the main window appears. Tray/close handling decides when Maya exits.
    app.setQuitOnLastWindowClosed(False)

    instance = SingleInstance()
    if not instance.try_acquire():
        logger.info("Another Maya window is already running; showing it")
        return 0

    repository = SettingsRepository()
    mode = str(repository.get("ui.theme", "system"))
    theme = ThemeManager(app, mode)

    global _main_window

    from PySide6.QtWidgets import QDialog

    from app.services.security_service import SecurityService
    from app.ui.lock_screen import LockScreen

    security = SecurityService()
    if security.pin_is_set():
        lock = LockScreen(security)
        if lock.exec() != QDialog.DialogCode.Accepted:
            return 0

    # Ensure local engine is running (non-blocking, background thread)
    def _ensure_local_engine() -> None:
        try:
            from app.services.engine_bootstrap import ensure_engine

            if not _setting_enabled(repository.get("engine.enabled", True)):
                logger.info("Local engine is disabled; skipping startup")
                return
            host = str(repository.get("engine.host", "http://localhost:13305"))
            if ensure_engine(host):
                logger.info("Local engine is running")
            else:
                logger.warning("Local engine could not be started")
        except Exception as exc:  # noqa: BLE001 - never block startup
            logger.error("Engine bootstrap failed: %s", exc)

    threading.Thread(target=_ensure_local_engine, name="maya-engine-bootstrap", daemon=True).start()

    # In tray-only mode, don't create the main window at all. QML is the
    # default shell; `--classic-ui` / `MAYA_UI=classic` or a QML load failure
    # falls back to the classic Qt Widgets window.
    qml_controller = None
    _main_window = None
    if not tray_only:
        if not use_classic:
            try:
                from app.ui.qml_app import create_qml_app

                qml_controller = create_qml_app(
                    repository=repository,
                    theme=theme,
                    tray_available=HAS_PYSTRAY,
                    start_hidden=start_hidden,
                )
                _main_window = qml_controller.window()
                logger.info("QML desktop shell loaded")
            except Exception as exc:  # noqa: BLE001 - always keep a working UI
                logger.warning("QML UI unavailable (%s); using classic UI", exc)
                qml_controller = None
                _main_window = None
        if _main_window is None:
            _main_window = MayaMainWindow(
                repository=repository, theme=theme, security=security,
                tray_available=HAS_PYSTRAY,
            )

    # --- Tray setup ---
    tray_icon = _make_tray_icon("Maya AI")

    def _show_window() -> None:
        if qml_controller is not None:
            qml_controller.show()
            return
        window = _main_window
        if window is None:
            return
        window.showNormal()
        window.raise_()
        window.activateWindow()

    # pystray runs its callbacks on a worker thread. Route the window/quit
    # requests onto the GUI thread (a queued Qt signal) before touching Qt
    # windows or the event loop.
    class _TrayRequests(QObject):
        showWindow = Signal()
        quitApp = Signal()

    tray_requests = _TrayRequests()

    def _quit_from_tray() -> None:
        instance.close()
        app.quit()

    tray_requests.showWindow.connect(_show_window, Qt.ConnectionType.QueuedConnection)
    tray_requests.quitApp.connect(_quit_from_tray, Qt.ConnectionType.QueuedConnection)

    def _on_tray_double_click(icon: pystray.Icon, item: pystray.MenuItem) -> None:
        tray_requests.showWindow.emit()

    def _on_tray_quit(icon: pystray.Icon, item: pystray.MenuItem) -> None:
        try:
            icon.stop()
        finally:
            tray_requests.quitApp.emit()

    tray_icon.menu = pystray.Menu(
        pystray.MenuItem("Open", _on_tray_double_click),
        pystray.MenuItem("Quit", _on_tray_quit),
    )
    tray_icon.double_click_callback = _on_tray_double_click
    tray_icon.run_detached()  # run in background; does not block

    instance.activated.connect(tray_requests.showWindow.emit)

    if not start_hidden and not tray_only:
        if qml_controller is not None:
            qml_controller.show()
        elif _main_window is not None:
            _main_window.show()

    # Optional phone-server auto-start (Settings -> "Start phone server with Maya").
    # Runs in a worker so uvicorn boot never freezes the window.
    def _start_phone_server() -> None:
        try:
            from app.services.server_service import shared_server_service

            service = shared_server_service()
            service.start()
            logger.info(
                "Phone server auto-started on %s:%s",
                service.host,
                service.bound_port or service.port,
            )
        except Exception as exc:  # noqa: BLE001 - never block the UI
            logger.error("Phone server auto-start failed: %s", exc)

    # Monitor page still shows paired-phone stats when the phone server runs
    # elsewhere (e.g. `--headless`), so register the token-store provider now.
    from app.services.server_service import register_token_store_phone_stats

    register_token_store_phone_stats()

    if bool(repository.get("server.auto_start", False)) and bool(
        repository.get("server.enabled", True)
    ):
        threading.Thread(
            target=_start_phone_server, name="maya-server-autostart", daemon=True
        ).start()

    try:
        return app.exec()
    finally:
        instance.close()
        if qml_controller is not None:
            try:
                qml_controller.shutdown()
            except Exception:  # noqa: BLE001 - never block shutdown
                pass
        from app.services.server_service import stop_shared_server

        stop_shared_server()
        try:
            from app.services.world_explorer_service import (
                stop_shared_world_explorer,
            )

            stop_shared_world_explorer()
        except Exception:  # noqa: BLE001 - never block shutdown
            logger.debug("World Explorer shutdown failed", exc_info=True)


def run_headless() -> int:
    """Start only the phone server. Filled in by Phase 9."""
    logger = setup_logging()
    install_excepthook(logger)
    logger.info("Starting Maya AI headless server %s", __version__)
    _log_native_status(logger)

    try:
        from app.services.server_service import run_headless_server
    except ImportError:
        logger.error("Headless server is not available yet (Phase 9).")
        return 1

    return run_headless_server()


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    if args.native_status:
        return _print_native_status()
    if args.headless:
        return run_headless()
    if args.tray_only:
        return run_gui(start_hidden=True, tray_only=True)
    if args.tray:
        return run_gui(start_hidden=True, classic_ui=args.classic_ui)

    # Honor the "start minimized" setting when the tray is available.
    try:
        from app.settings_repository import SettingsRepository
        _repo = SettingsRepository()
        start_minimized = bool(_repo.get("ui.start_minimized", False)) and HAS_PYSTRAY
    except Exception:  # noqa: BLE001 - never block startup
        start_minimized = False
    return run_gui(start_hidden=start_minimized, classic_ui=args.classic_ui)


_main_window = None

if __name__ == "__main__":
    try:
        _exit_code = main()
    except SystemExit:
        raise
    except BaseException:  # noqa: BLE001 - packaged exe must show what broke
        try:
            import traceback

            traceback.print_exc()
        except Exception:  # noqa: BLE001 - no console in windowed builds
            pass
        _exit_code = 1
    raise SystemExit(_exit_code)