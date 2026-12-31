"""Main window: sidebar + header + stacked pages (plan section 11.1)."""

from __future__ import annotations

import logging
import threading
from typing import Any

from PySide6.QtCore import QEvent, QMetaObject, QObject, QSize, Qt, Signal, Slot
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.main import APP_TITLE, DEFAULT_HEIGHT, DEFAULT_WIDTH
from app.services.chat_service import ChatService
from app.services.cloud_service import CloudAdapter
from app.services.engine_service import EngineAdapter
from app.services.security_service import SecurityService
from app.services.voice_service import VoiceAdapter
from app.services.wake_service import WakeAdapter
from app.settings_repository import SettingsError, SettingsRepository
from app.ui.pages.chat_page import ChatPage
from app.ui.pages.monitor_page import MonitorPage
from app.ui.pages.phone_remote_page import PhoneRemotePage
from app.ui.pages.security_page import SecurityPage
from app.ui.pages.settings_page import SettingsPage
from app.ui.pages.teacher_page import TeacherPage
from app.ui.pages.voice_page import VoicePage
from app.ui.pages.world_explorer_page import WorldExplorerPage
from app.ui.sidebar import NAV_ITEMS, Sidebar
from app.ui.theme import DEFAULT_MODE, HEADER_HEIGHT, ThemeManager
from app.ui.widgets.command_palette import CommandPalette, PaletteAction
from app.ui.widgets.empty_state import PlaceholderPage
from app.ui.widgets.glass import ClockLabel
from app.ui.widgets.glyphs import glyph_icon
from app.ui.widgets.quick_ask import QuickAskDialog

logger = logging.getLogger("maya.ui.main_window")

MIN_WIDTH = 980
MIN_HEIGHT = 640

NAV_SUBTITLES: dict[str, str] = {
    "chat": "Talk with Maya — local AI assistant",
    "voice": "Speech recognition and natural text-to-speech",
    "monitor": "Live CPU, memory, GPU, disk and network telemetry",
    "world_explorer": "Interactive 3D Earth — offline globe with optional Google live maps",
    "phone_remote": "Pair your phone over the local network",
    "teacher": "Daily word, grammar, pronunciation and idioms",
    "security": "PIN lock, session state and unauthorized alerts",
    "settings": "Preferences and app controls",
}

PAGE_HINTS: dict[str, tuple[str, str]] = {
    "chat": ("•", "Streaming chat with Maya and the English Teacher arrives in Phase 3."),
    "voice": ("•", "Push-to-talk, TTS and wake words arrive in Phase 4."),
    "monitor": ("•", "CPU / RAM / GPU / battery cards arrive in Phase 6."),
    "world_explorer": ("•", "Interactive 3D Earth with an offline Cesium globe."),
    "phone_remote": ("•", "Control paired phone: screen view, input, files arrive in Phase 12."),
    "teacher": ("•", "Grammar, vocabulary and pronunciation coaching arrive in Phase 7."),
    "security": ("•", "PIN lock, Windows Hello and the watchdog arrive in Phase 8."),
}


class _GuiConfirmBridge(QObject):
    """Thread-safe confirmation for intelligence actions in the GUI.

    The intelligence layer runs in a worker thread (chat stream) and asks for
    permission before destructive actions. Qt widgets must be touched on the
    main thread, so the request is marshalled with a queued invocation and the
    worker blocks on an event until the dialog closes.
    """

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._pending: dict[str, Any] | None = None
        self._message: str = ""

    @Slot()
    def _show_dialog(self) -> None:  # runs on the main (GUI) thread
        from PySide6.QtWidgets import QMessageBox

        pending = self._pending
        if pending is None:
            return
        box = QMessageBox()
        box.setWindowTitle("Maya AI")
        box.setText(self._message)
        box.setInformativeText("Maya wants to run this action. Allow it?")
        box.setStandardButtons(
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        box.setDefaultButton(QMessageBox.StandardButton.No)
        pending["result"] = box.exec() == QMessageBox.StandardButton.Yes
        pending["event"].set()

    def ask(self, message: str) -> bool:
        # Called from a worker thread; never touch widgets here.
        if threading.current_thread() is threading.main_thread():
            from PySide6.QtWidgets import QMessageBox

            box = QMessageBox()
            box.setWindowTitle("Maya AI")
            box.setText(message)
            box.setStandardButtons(
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            box.setDefaultButton(QMessageBox.StandardButton.No)
            return box.exec() == QMessageBox.StandardButton.Yes

        pending: dict[str, Any] = {"result": False, "event": threading.Event()}
        self._pending = pending
        self._message = message
        QMetaObject.invokeMethod(self, "_show_dialog", Qt.ConnectionType.QueuedConnection)
        pending["event"].wait()
        self._pending = None
        return bool(pending["result"])


def _make_intelligence_bridge():
    """Best-effort: load the MAYA INTELLIGENCE bridge; None on failure."""
    try:
        from custom.intelligence_bridge import IntelligenceBridge

        bridge_obj = _GuiConfirmBridge()
        bridge = IntelligenceBridge(confirm_fn=bridge_obj.ask)
        return bridge if bridge.available else None
    except Exception:
        return None


class MayaMainWindow(QMainWindow):
    """Eight-section shell; pages replace their placeholders phase by phase."""

    page_changed = Signal(str)

    def __init__(
        self,
        repository: SettingsRepository | None = None,
        theme: ThemeManager | None = None,
        chat: ChatService | None = None,
        security: SecurityService | None = None,
        tray_available: bool = False,
        world_explorer: Any | None = None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._repository = repository or SettingsRepository()
        self._world_explorer = world_explorer
        self._chat = chat or ChatService(
            EngineAdapter(),
            intelligence=_make_intelligence_bridge(),
            cloud=CloudAdapter(settings=self._repository),
            settings=self._repository,
        )
        self._voice_adapter = VoiceAdapter()
        self._wake_adapter = WakeAdapter()
        self._security = security or SecurityService()
        self._tray_available = bool(tray_available)
        app = QApplication.instance()
        if theme is None:
            mode = str(self._repository.get("ui.theme", DEFAULT_MODE))
            theme = ThemeManager(app, mode) if app is not None else None
        self._theme = theme

        self.setWindowTitle(APP_TITLE)
        width = int(self._repository.get("ui.window_width", DEFAULT_WIDTH))
        height = int(self._repository.get("ui.window_height", DEFAULT_HEIGHT))
        self.resize(width, height)
        self.setMinimumSize(MIN_WIDTH, MIN_HEIGHT)

        central = QWidget()
        central.setObjectName("central")
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.sidebar = Sidebar()

        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(0)
        self._header = self._build_header()

        self.stack = QStackedWidget()
        self.stack.setObjectName("pages")

        right.addWidget(self._header)
        right.addWidget(self.stack, 1)

        root.addWidget(self.sidebar)
        root.addLayout(right, 1)
        self.setCentralWidget(central)

        self._pages: dict[str, int] = {}
        self._titles = {key: label for key, _icon, label in NAV_ITEMS}
        self._palette: CommandPalette | None = None
        self._quick_ask: QuickAskDialog | None = None
        self.set_status("Connecting…", "neutral")

        self.sidebar.navigate.connect(self.navigate)
        self._build_shortcuts()
        if self._theme is not None:
            self._theme.changed.connect(self._update_theme_button)
        self._update_theme_button()
        self._subtitle_label.setVisible(self.width() >= 1080)
        self.navigate("chat")

    # -- pages --------------------------------------------------------

    def _build_header(self) -> QFrame:
        header = QFrame()
        header.setObjectName("header")
        header.setFixedHeight(HEADER_HEIGHT)

        layout = QHBoxLayout(header)
        layout.setContentsMargins(22, 8, 18, 8)
        layout.setSpacing(8)

        titles = QVBoxLayout()
        titles.setSpacing(0)
        self._title_label = QLabel("Chat")
        self._title_label.setObjectName("pageTitle")
        self._subtitle_label = QLabel(NAV_SUBTITLES.get("chat", ""))
        self._subtitle_label.setObjectName("pageSubtitle")
        titles.addWidget(self._title_label)
        titles.addWidget(self._subtitle_label)

        self._status_label = QLabel("Starting…")
        self._status_label.setObjectName("statusChip")
        self._status_label.setProperty("state", "neutral")
        self._status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._status_label.setFixedHeight(28)

        # Live clock sits left of the status chip (header stays 64px tall).
        self._clock_label = ClockLabel()
        self._clock_label.setFixedWidth(216)
        self._clock_label.setMaximumHeight(30)

        self._commands_button = QPushButton("Commands")
        self._commands_button.setObjectName("headerCommandButton")
        self._commands_button.setToolTip("Open command palette (Ctrl+K)")
        self._commands_button.setAccessibleName("Open command palette")
        self._commands_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._commands_button.setFixedHeight(32)
        self._commands_button.clicked.connect(self.open_palette)

        self._theme_button = QPushButton()
        self._theme_button.setObjectName("headerThemeButton")
        self._theme_button.setAccessibleName("Toggle theme")
        self._theme_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._theme_button.setIconSize(QSize(18, 18))
        self._theme_button.setFixedSize(34, 34)
        self._theme_button.clicked.connect(self._toggle_theme)

        self._gear_button = QPushButton()
        self._gear_button.setObjectName("iconButton")
        self._gear_button.setToolTip("Settings")
        self._gear_button.setAccessibleName("Open settings")
        self._gear_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._gear_button.setIconSize(QSize(18, 18))
        self._gear_button.setFixedSize(34, 34)
        self._gear_button.clicked.connect(lambda: self.navigate("settings"))

        layout.addLayout(titles)
        layout.addStretch(1)
        layout.addWidget(self._clock_label)
        layout.addWidget(self._status_label)
        layout.addWidget(self._commands_button)
        layout.addWidget(self._theme_button)
        layout.addWidget(self._gear_button)
        return header

    # -- shortcuts + overlays ----------------------------------------

    def _build_shortcuts(self) -> None:
        self._palette_shortcut = QShortcut(QKeySequence("Ctrl+K"), self)
        self._palette_shortcut.setContext(Qt.ShortcutContext.WindowShortcut)
        self._palette_shortcut.activated.connect(self.open_palette)
        self._quick_ask_shortcut = QShortcut(QKeySequence("Ctrl+Shift+Space"), self)
        self._quick_ask_shortcut.setContext(Qt.ShortcutContext.WindowShortcut)
        self._quick_ask_shortcut.activated.connect(self.open_quick_ask)

    def open_palette(self, *_args: Any) -> CommandPalette:
        if self._palette is None:
            self._palette = CommandPalette(self)
        self._palette.set_actions(self._palette_actions())
        self._palette.present()
        return self._palette

    def open_quick_ask(self, *_args: Any) -> QuickAskDialog:
        if self._quick_ask is None:
            self._quick_ask = QuickAskDialog(self._chat, self)
            self._quick_ask.open_chat.connect(self._open_chat_from_quick_ask)
        self._quick_ask.present()
        return self._quick_ask

    @property
    def command_palette(self) -> CommandPalette | None:
        return self._palette

    @property
    def quick_ask_dialog(self) -> QuickAskDialog | None:
        return self._quick_ask

    def _palette_actions(self) -> list[PaletteAction]:
        actions: list[PaletteAction] = []
        for key, icon, label in NAV_ITEMS:
            actions.append(
                PaletteAction(
                    id=f"nav-{key}",
                    label=f"Go to {label}",
                    hint="Page",
                    keywords=f"{label} {NAV_SUBTITLES.get(key, '')}",
                    icon=icon,
                    run=lambda target=key: self.navigate(target),
                )
            )
        resolved = self._theme.resolved if self._theme is not None else "dark"
        target_theme = "light" if resolved == "dark" else "dark"
        actions.extend(
            [
                PaletteAction(
                    id="new-chat",
                    label="New chat",
                    hint="Chat",
                    keywords="clear conversation fresh",
                    icon="chat",
                    run=self._palette_new_chat,
                ),
                PaletteAction(
                    id="quick-ask",
                    label="Open Quick Ask",
                    hint="Ctrl+Shift+Space",
                    keywords="overlay popup ask question",
                    icon="bolt",
                    run=self.open_quick_ask,
                ),
                PaletteAction(
                    id="toggle-theme",
                    label=f"Switch to {target_theme} theme",
                    hint="Appearance",
                    keywords="theme dark light appearance",
                    icon="sun" if resolved == "dark" else "moon",
                    run=self._toggle_theme,
                ),
                PaletteAction(
                    id="lock",
                    label="Lock Maya now",
                    hint="Security",
                    keywords="security pin lock",
                    icon="lock",
                    run=self._palette_lock_now,
                ),
                PaletteAction(
                    id="native-selftest",
                    label="Run native core self-test",
                    hint="General",
                    keywords="rust cpp hybrid diagnostics test",
                    icon="chip",
                    run=self._palette_self_test,
                ),
                PaletteAction(
                    id="phone-server",
                    label="Start or stop the phone server",
                    hint="Phone Server",
                    keywords="phone server lan pair qr start stop",
                    icon="phone",
                    run=self._palette_phone_server,
                ),
                PaletteAction(
                    id="copy-diagnostics",
                    label="Copy diagnostics",
                    hint="Clipboard",
                    keywords="copy diagnostics debug version status clipboard",
                    icon="file",
                    run=self._palette_copy_diagnostics,
                ),
            ]
        )
        return actions

    def _palette_new_chat(self) -> None:
        self.navigate("chat")
        index = self._pages.get("chat")
        if index is None:
            return
        page = self.stack.widget(index)
        new_chat = getattr(page, "new_chat", None)
        if callable(new_chat):
            new_chat(ask=False)

    def _palette_lock_now(self) -> None:
        try:
            message = str(self._security.lock())
        except Exception as exc:  # noqa: BLE001 - surface the reason in the chip
            message = str(exc)
        locked = "locked" in message.lower() and "no pin" not in message.lower()
        self.set_status(message or "Maya locked", "ok" if locked else "warn")
        self.navigate("security")
        index = self._pages.get("security")
        if index is not None:
            page = self.stack.widget(index)
            refresh = getattr(page, "_refresh", None)
            if callable(refresh):
                refresh()

    def _palette_self_test(self) -> None:
        self.navigate("settings")
        index = self._pages.get("settings")
        if index is None:
            return
        page = self.stack.widget(index)
        select = getattr(page, "_select_section", None)
        if callable(select):
            select("general")
        run = getattr(page, "_on_native_self_test", None)
        if callable(run):
            run()

    def _palette_phone_server(self) -> None:
        self.navigate("settings")
        index = self._pages.get("settings")
        if index is None:
            return
        page = self.stack.widget(index)
        select = getattr(page, "_select_section", None)
        if callable(select):
            select("server")
        stop_btn = getattr(page, "_server_stop_btn", None)
        start_btn = getattr(page, "_server_start_btn", None)
        if stop_btn is not None and stop_btn.isEnabled():
            stop_btn.click()
        elif start_btn is not None and start_btn.isEnabled():
            start_btn.click()

    def _palette_copy_diagnostics(self) -> None:
        from app import __version__

        resolved = self._theme.resolved if self._theme is not None else "dark"
        mode = self._theme.mode if self._theme is not None else DEFAULT_MODE
        lines = [
            f"Maya AI {__version__}",
            f"Theme: {mode} (resolved {resolved})",
            f"Page: {self.current_page or 'unknown'}",
            f"Status: {self.status_text}",
        ]
        clipboard = QApplication.clipboard()
        if clipboard is not None:
            clipboard.setText("\n".join(lines))
            self.set_status("Diagnostics copied", "ok")

    def _open_chat_from_quick_ask(self) -> None:
        self.navigate("chat")
        index = self._pages.get("chat")
        if index is None:
            return
        page = self.stack.widget(index)
        composer = getattr(page, "composer", None)
        if composer is not None and hasattr(composer, "setFocus"):
            composer.setFocus()

    def _update_theme_button(self, *_args: Any) -> None:
        if not hasattr(self, "_theme_button"):
            return
        resolved = self._theme.resolved if self._theme is not None else "dark"
        ink = "#FFFFFF" if resolved == "dark" else "#000000"
        if resolved == "dark":
            self._theme_button.setIcon(glyph_icon("sun", ink, 18))
            self._theme_button.setToolTip("Switch to light theme")
        else:
            self._theme_button.setIcon(glyph_icon("moon", ink, 18))
            self._theme_button.setToolTip("Switch to dark theme")
        gear = getattr(self, "_gear_button", None)
        if gear is not None:
            gear.setIcon(glyph_icon("gear", ink, 18))

    def _toggle_theme(self, *_args: Any) -> str:
        resolved = self._theme.resolved if self._theme is not None else "dark"
        mode = "light" if resolved == "dark" else "dark"
        try:
            self._repository.update({"ui.theme": mode})
        except SettingsError as exc:
            logger.warning("Could not persist theme: %s", exc)
        if self._theme is not None:
            self._theme.apply(mode)
        self._update_theme_button()
        index = self._pages.get("settings")
        if index is not None:
            page = self.stack.widget(index)
            sync = getattr(page, "sync_theme", None)
            if callable(sync):
                sync(mode)
        return mode

    def _create_page(self, key: str) -> QWidget:
        """Build (and wire) one page on demand so startup stays fast."""
        icon = ""
        label = ""
        for k, ic, lab in NAV_ITEMS:
            if k == key:
                icon, label = ic, lab
                break

        if key == "chat":
            page = ChatPage(self._chat, self._chat.engine, repository=self._repository)
            page.engine_status.connect(self.set_status)
            page.model_changed.connect(self._on_chat_model_changed)
        elif key == "settings":
            page = SettingsPage(
                self._repository, theme=self._theme, security=self._security
            )
            page.theme_changed.connect(self._on_theme_changed)
            page.settings_saved.connect(self._on_settings_saved)
        elif key == "voice":
            page = VoicePage(
                voice=self._voice_adapter,
                wake=self._wake_adapter,
                chat=self._chat,
                repository=self._repository,
                security=self._security,
            )
            page.suggested_prompt.connect(self._on_suggested_prompt)
            page.settings_requested.connect(lambda: self.navigate("settings"))
        elif key == "monitor":
            page = MonitorPage()
        elif key == "world_explorer":
            page = WorldExplorerPage(service=self._world_explorer)
        elif key == "phone_remote":
            page = PhoneRemotePage(repository=self._repository)
            page.status_changed.connect(self.set_status)
        elif key == "teacher":
            page = TeacherPage(voice=self._voice_adapter)
        elif key == "security":
            page = SecurityPage(security=self._security)
        else:
            hint = PAGE_HINTS.get(key, ("", ""))[1]
            page = PlaceholderPage(icon, label, hint)
        return page

    def _ensure_page(self, key: str) -> int | None:
        if key not in self._pages:
            page = self._create_page(key)
            self._pages[key] = self.stack.addWidget(page)
        return self._pages.get(key)

    # -- tray behaviour ------------------------------------------------
    def closeEvent(self, event) -> None:  # noqa: N802 - Qt signature
        if self._tray_available and bool(self._repository.get("ui.close_to_tray", True)):
            event.ignore()
            self.hide()
            return
        event.accept()
        # Quit is explicit now that quitOnLastWindowClosed is off (the lock
        # dialog must not terminate the process before the main window exists).
        app = QApplication.instance()
        if app is not None:
            app.quit()

    def changeEvent(self, event) -> None:  # noqa: N802 - Qt signature
        if (
            event.type() == QEvent.Type.WindowStateChange
            and self.isMinimized()
            and self._tray_available
            and bool(self._repository.get("ui.minimize_to_tray", False))
        ):
            event.ignore()
            self.hide()
            return
        super().changeEvent(event)

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt signature
        super().resizeEvent(event)
        if hasattr(self, "_subtitle_label"):
            # Keep the title readable at the 980px minimum width.
            self._subtitle_label.setVisible(self.width() >= 1080)

    def navigate(self, key: str) -> None:
        index = self._ensure_page(key)
        if index is None:
            return
        self.stack.setCurrentIndex(index)
        self.sidebar.button(key).setChecked(True)
        self._title_label.setText(self._titles.get(key, ""))
        self._subtitle_label.setText(NAV_SUBTITLES.get(key, ""))
        self.page_changed.emit(key)

    def _on_suggested_prompt(self, text: str) -> None:
        """Voice 'Try Saying' chip → open Chat with the text ready to send."""
        if not text:
            return
        self.navigate("chat")
        chat = self.page("chat")
        prefill = getattr(chat, "prefill", None)
        if callable(prefill):
            prefill(text)

    def page(self, key: str) -> QWidget | None:
        """Widget registered for a nav key (tests / controller wiring)."""
        index = self._ensure_page(key)
        return self.stack.widget(index) if index is not None else None

    # -- status -------------------------------------------------------

    def set_status(self, text: str, state: str = "neutral") -> None:
        """state: neutral | ok | warn | error (styled by the theme)."""
        self._status_label.setText(text)
        self._status_label.setProperty("state", state)
        self._status_label.style().unpolish(self._status_label)
        self._status_label.style().polish(self._status_label)

    @property
    def current_page(self) -> str:
        for key, index in self._pages.items():
            if index == self.stack.currentIndex():
                return key
        return ""

    @property
    def page_title(self) -> str:
        return self._title_label.text()

    @property
    def status_text(self) -> str:
        return self._status_label.text()

    @property
    def status_state(self) -> str:
        return str(self._status_label.property("state"))

    @property
    def theme(self) -> ThemeManager | None:
        return self._theme

    def _on_theme_changed(self, mode: str) -> None:
        if self._theme is not None:
            self._theme.apply(mode)
        self._update_theme_button()
        index = self._pages.get("settings")
        if index is not None:
            page = self.stack.widget(index)
            sync = getattr(page, "sync_theme", None)
            if callable(sync):
                sync(mode)

    def _on_settings_saved(self, changes: dict) -> None:
        """A switch changed: make the open chat page re-read engine state."""
        if not any(key.startswith(("engine.", "cloud.")) for key in changes):
            return
        index = self._pages.get("chat")
        if index is None:
            return
        chat = self.stack.widget(index)
        refresh = getattr(chat, "refresh_health", None)
        if callable(refresh):
            refresh()

    def _on_chat_model_changed(self, changes: dict) -> None:
        """Chat selector saved a model choice: keep Settings hardware in sync."""
        if not any(
            key in changes for key in ("engine.hardware", "engine.model", "engine.npu_model")
        ):
            return
        index = self._pages.get("settings")
        if index is None:
            return
        settings_page = self.stack.widget(index)
        sync = getattr(settings_page, "sync_engine_choice", None)
        if callable(sync):
            sync()
