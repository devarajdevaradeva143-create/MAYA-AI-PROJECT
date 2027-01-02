"""Python bridge for the Qt Quick (QML) desktop shell.

The QML layer is deliberately thin: every action goes through :class:`QmlBridge`
which reuses the existing services (`ChatService`, `VoiceAdapter`,
`MonitorAdapter`, `TeacherService`, `SecurityService`, phone server) so both the
classic Qt Widgets UI and the QML UI share the same local-first behaviour.

Threading rule: work that can block runs on daemon threads. Workers never touch
QML state directly; they emit private Qt signals that are handled on the GUI
thread before public properties / signals change.
"""

from __future__ import annotations

import io
import json
import platform
import posixpath
import shutil
import socket
import sys
import threading
import time
from collections.abc import Mapping
from functools import lru_cache
from math import ceil, isfinite
from pathlib import Path
from typing import Any

from PySide6.QtCore import Property, QObject, Qt, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import (
    QColor,
    QGuiApplication,
    QImage,
    QImageReader,
    QPainter,
    QPainterPath,
)
from PySide6.QtQuick import QQuickImageProvider

from app import __version__, paths
from app.services.chat_service import PERSONA_LABELS, PERSONAS, ChatService
from app.services.cloud_service import CloudAdapter
from app.services.engine_service import EngineAdapter
from app.services.monitor_service import MonitorAdapter
from app.services.security_service import SecurityService
from app.services.teacher_service import LEVELS as TEACHER_LEVELS
from app.services.teacher_service import TOPICS as TEACHER_TOPICS
from app.services.teacher_service import TeacherService
from app.services.voice_service import VoiceAdapter
from app.services.wake_service import WakeAdapter
from app.settings_repository import SettingsRepository, writable_keys
from app.ui.theme import DEFAULT_MODE, MODES, Palette, palette_for

PAGE_META: tuple[tuple[str, str, str, str], ...] = (
    ("chat", "Chat", "chat", "Talk with Maya — local AI assistant"),
    ("voice", "Voice", "waveform", "Speech recognition and natural text-to-speech"),
    ("monitor", "Monitoring", "chip", "Live CPU, memory, GPU, NPU, disk and network telemetry"),
    (
        "world_explorer",
        "World Explorer",
        "globe",
        "Interactive 3D Earth — offline globe with optional Google live maps",
    ),
    ("phone_remote", "Phone Remote", "phone", "Pair your phone and control it locally"),
    ("teacher", "English Teacher", "book", "Daily word, grammar, pronunciation and idioms"),
    ("security", "Security", "shield", "PIN lock, session state and unauthorized alerts"),
    ("settings", "Settings", "sliders", "Preferences and app controls"),
)
_PAGE_LABELS = {key: (label, subtitle) for key, label, _icon, subtitle in PAGE_META}
PAGE_KEYS = tuple(key for key, _label, _icon, _subtitle in PAGE_META)

VOICE_LANGUAGES = ("en", "ta")
TTS_ENGINES = ("auto", "kuyil", "piper", "sapi")


@lru_cache(maxsize=1)
def _host_name() -> str:
    return socket.gethostname() or platform.node() or "PC"


@lru_cache(maxsize=1)
def _cpu_name() -> str:
    """Marketing CPU name from the Windows registry, else a generic fallback."""
    if sys.platform == "win32":
        try:
            import winreg

            with winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"HARDWARE\DESCRIPTION\System\CentralProcessor\0",
            ) as key:
                name = str(winreg.QueryValueEx(key, "ProcessorNameString")[0]).strip()
                if name:
                    return name
        except OSError:
            pass
    return platform.processor() or "CPU"


AVATAR_SIZE = 512

# The phone file API only exposes these SAF folders (see isPathAllowed() in
# PhoneRemoteHttpServer.kt). "/" is never listable, so start somewhere useful.
PHONE_DEFAULT_PATH = "/storage/emulated/0/Download"
PHONE_FILE_ROOTS = (
    "/storage/emulated/0/Download",
    "/storage/emulated/0/Documents",
    "/storage/emulated/0/Pictures",
    "/storage/emulated/0/Movies",
    "/storage/emulated/0/Music",
)
PHONE_RETRY_INTERVAL_MS = 2500

# Per-page background image targets. World Explorer is intentionally excluded.
WALLPAPER_TARGETS: tuple[tuple[str, str], ...] = (
    ("chat", "Chat"),
    ("voice", "Voice"),
    ("monitor", "Monitoring"),
    ("phone_remote", "Phone Remote"),
    ("teacher", "English Teacher"),
    ("security", "Security"),
    ("settings", "Settings"),
)
WALLPAPER_PAGE_KEYS = tuple(key for key, _label in WALLPAPER_TARGETS)
WALLPAPER_LABELS = dict(WALLPAPER_TARGETS)
WALLPAPER_SETTING_KEYS = {key: f"ui.wallpaper_{key}" for key in WALLPAPER_PAGE_KEYS}
_WALLPAPER_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"}
_WALLPAPER_FORMAT_SUFFIXES = {
    "png": ".png",
    "jpeg": ".jpg",
    "jpg": ".jpg",
    "webp": ".webp",
    "bmp": ".bmp",
    "gif": ".gif",
}


def _default_avatar_path() -> Path:
    """Bundled Maya profile photo in dev and PyInstaller builds."""
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
        candidate = base / "app" / "ui" / "assets" / "maya_avatar.png"
        if candidate.exists():
            return candidate
    return Path(__file__).resolve().parents[1] / "ui" / "assets" / "maya_avatar.png"


def _circular_avatar(source: QImage, size: int = AVATAR_SIZE) -> QImage:
    """Centre-crop a photo, scale it and mask the corners into a circle."""
    width = source.width()
    height = source.height()
    side = min(width, height)
    if side <= 0:
        return QImage()
    left = (width - side) // 2
    top = (height - side) // 2
    cropped = source.copy(left, top, side, side).scaled(
        size,
        size,
        Qt.AspectRatioMode.IgnoreAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    target = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    target.fill(Qt.GlobalColor.transparent)
    painter = QPainter(target)
    try:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        path = QPainterPath()
        path.addEllipse(0, 0, size, size)
        painter.setClipPath(path)
        painter.drawImage(0, 0, cropped)
    finally:
        painter.end()
    return target


# QML-only neon glass palette (mockup 58075.png). The classic Qt Widgets
# stylesheet in `app/ui/theme.py` stays untouched; QmlTheme maps the resolved
# dark/light mode onto these blue-glass tokens so the Qt Quick shell looks like
# the futuristic voice-assistant reference while remaining readable in light.
_QML_DARK = Palette(
    dark=True,
    background="#050D22",
    surface="#081A38",
    surface_high="#0D2850",
    primary="#25D6FF",
    secondary="#2F7BFF",
    accent="#6EA8FF",
    text="#F2F8FF",
    text_muted="#9AB7DD",
    success="#2BE6A0",
    warning="#F8C35A",
    error="#FF7285",
    border="#1A4A8A",
)

_QML_LIGHT = Palette(
    dark=False,
    background="#EAF2FF",
    surface="#FFFFFF",
    surface_high="#E1ECFF",
    primary="#0B7FD8",
    secondary="#2563EB",
    accent="#0EA5E9",
    text="#0A1D3B",
    text_muted="#496A97",
    success="#0B9B70",
    warning="#B86A00",
    error="#D43D55",
    border="#B6D2F4",
)

_QML_DARK_EXTRA: dict[str, tuple[int, int, int, int]] = {
    "backgroundDeep": (2, 8, 23, 255),
    "cyan": (57, 220, 255, 255),
    "blue": (47, 123, 255, 255),
    "violet": (138, 125, 255, 255),
    "online": (43, 230, 160, 255),
    "onPrimary": (3, 20, 47, 255),
    "white": (255, 255, 255, 255),
    "glass": (7, 23, 54, 178),
    "glassStrong": (8, 27, 64, 214),
    "glassSoft": (13, 39, 86, 120),
    "glassBorder": (82, 184, 255, 78),
    "glassBorderStrong": (74, 208, 255, 150),
    "field": (5, 16, 40, 190),
    "sidebar": (4, 14, 35, 205),
    "glow": (46, 210, 255, 96),
    "glowSoft": (46, 210, 255, 36),
    "shadow": (0, 4, 18, 140),
}

_QML_LIGHT_EXTRA: dict[str, tuple[int, int, int, int]] = {
    "backgroundDeep": (220, 233, 255, 255),
    "cyan": (2, 132, 199, 255),
    "blue": (37, 99, 235, 255),
    "violet": (109, 91, 208, 255),
    "online": (11, 155, 112, 255),
    "onPrimary": (255, 255, 255, 255),
    "white": (255, 255, 255, 255),
    "glass": (255, 255, 255, 205),
    "glassStrong": (255, 255, 255, 235),
    "glassSoft": (224, 238, 255, 190),
    "glassBorder": (37, 120, 220, 70),
    "glassBorderStrong": (11, 127, 216, 140),
    "field": (240, 247, 255, 235),
    "sidebar": (238, 246, 255, 225),
    "glow": (14, 165, 233, 60),
    "glowSoft": (14, 165, 233, 24),
    "shadow": (10, 40, 90, 35),
}


class QmlTheme(QObject):
    """Blue-neon QML palette tokens following `ui.theme`: dark/light/system."""

    changed = Signal()

    def __init__(self, mode: str = DEFAULT_MODE, parent: QObject | None = None) -> None:
        super().__init__(parent)
        normalized = (mode or DEFAULT_MODE).strip().lower()
        self._mode = normalized if normalized in MODES else DEFAULT_MODE
        self._palette = _QML_DARK
        self._extra: dict[str, QColor] = {}
        self._resolve()
        self._font = "Segoe UI" if __import__("sys").platform == "win32" else "Noto Sans"

    def _resolve(self) -> None:
        base = palette_for(self._mode)
        is_dark = bool(base.dark)
        self._palette = _QML_DARK if is_dark else _QML_LIGHT
        extra = _QML_DARK_EXTRA if is_dark else _QML_LIGHT_EXTRA
        self._extra = {name: QColor(*rgba) for name, rgba in extra.items()}

    def _get_color(self, token: str) -> QColor:
        if token in self._extra:
            return QColor(self._extra[token])
        return QColor(getattr(self._palette, token))

    def _get_mode(self) -> str:
        return self._mode

    def _get_dark(self) -> bool:
        return bool(self._palette.dark)

    def _get_resolved(self) -> str:
        return "dark" if self._palette.dark else "light"

    def _get_font(self) -> str:
        return self._font

    def refresh(self) -> None:
        """Re-resolve the palette (used when the OS colour scheme changes)."""
        self._resolve()
        self.changed.emit()

    def set_mode(self, mode: str) -> None:
        normalized = (mode or DEFAULT_MODE).strip().lower()
        if normalized not in MODES:
            normalized = DEFAULT_MODE
        self._mode = normalized
        self._resolve()
        self.changed.emit()

    mode = Property(str, _get_mode, notify=changed)
    dark = Property(bool, _get_dark, notify=changed)
    resolved = Property(str, _get_resolved, notify=changed)
    fontFamily = Property(str, _get_font, constant=True)

    background = Property(QColor, lambda self: self._get_color("background"), notify=changed)
    surface = Property(QColor, lambda self: self._get_color("surface"), notify=changed)
    surfaceHigh = Property(QColor, lambda self: self._get_color("surface_high"), notify=changed)
    primary = Property(QColor, lambda self: self._get_color("primary"), notify=changed)
    secondary = Property(QColor, lambda self: self._get_color("secondary"), notify=changed)
    accent = Property(QColor, lambda self: self._get_color("accent"), notify=changed)
    text = Property(QColor, lambda self: self._get_color("text"), notify=changed)
    textMuted = Property(QColor, lambda self: self._get_color("text_muted"), notify=changed)
    success = Property(QColor, lambda self: self._get_color("success"), notify=changed)
    warning = Property(QColor, lambda self: self._get_color("warning"), notify=changed)
    error = Property(QColor, lambda self: self._get_color("error"), notify=changed)
    border = Property(QColor, lambda self: self._get_color("border"), notify=changed)

    # Neon glass extras used by the redesigned QML shell/pages.
    backgroundDeep = Property(QColor, lambda self: self._get_color("backgroundDeep"), notify=changed)
    cyan = Property(QColor, lambda self: self._get_color("cyan"), notify=changed)
    blue = Property(QColor, lambda self: self._get_color("blue"), notify=changed)
    violet = Property(QColor, lambda self: self._get_color("violet"), notify=changed)
    online = Property(QColor, lambda self: self._get_color("online"), notify=changed)
    onPrimary = Property(QColor, lambda self: self._get_color("onPrimary"), notify=changed)
    white = Property(QColor, lambda self: self._get_color("white"), notify=changed)
    glass = Property(QColor, lambda self: self._get_color("glass"), notify=changed)
    glassStrong = Property(QColor, lambda self: self._get_color("glassStrong"), notify=changed)
    glassSoft = Property(QColor, lambda self: self._get_color("glassSoft"), notify=changed)
    glassBorder = Property(QColor, lambda self: self._get_color("glassBorder"), notify=changed)
    glassBorderStrong = Property(
        QColor, lambda self: self._get_color("glassBorderStrong"), notify=changed
    )
    field = Property(QColor, lambda self: self._get_color("field"), notify=changed)
    sidebar = Property(QColor, lambda self: self._get_color("sidebar"), notify=changed)
    glow = Property(QColor, lambda self: self._get_color("glow"), notify=changed)
    glowSoft = Property(QColor, lambda self: self._get_color("glowSoft"), notify=changed)
    shadow = Property(QColor, lambda self: self._get_color("shadow"), notify=changed)


class MayaImageProvider(QQuickImageProvider):
    """Single-slot image provider (QR code / phone screen frames)."""

    def __init__(self) -> None:
        super().__init__(QQuickImageProvider.Image)
        self._image = QImage()
        self._lock = threading.Lock()

    def set_image(self, image: QImage) -> None:
        with self._lock:
            self._image = image.copy() if not image.isNull() else QImage()

    def clear(self) -> None:
        with self._lock:
            self._image = QImage()

    def requestImage(self, image_id: str, size: Any, requested_size: Any) -> QImage:  # noqa: N802
        with self._lock:
            if self._image.isNull():
                return QImage()
            return self._image.copy()


class MayaGlyphProvider(QQuickImageProvider):
    """Painted line icons from `app.ui.widgets.glyphs` for QML Image elements."""

    def __init__(self, color_getter: Any) -> None:
        super().__init__(QQuickImageProvider.Image)
        self._color_getter = color_getter

    def requestImage(self, image_id: str, size: Any, requested_size: Any) -> QImage:  # noqa: N802
        raw = image_id.split("?")[0].strip() or "info"
        parts = raw.split("__")
        name = parts[0] or "info"
        token = parts[1] if len(parts) > 1 and parts[1] else "text"
        try:
            from PySide6.QtCore import QRectF
            from PySide6.QtGui import QPainter

            from app.ui.widgets.glyphs import GLYPH_NAMES, paint_glyph

            if name not in GLYPH_NAMES:
                name = "info"
            target = 48
            image = QImage(target, target, QImage.Format.Format_ARGB32_Premultiplied)
            image.fill(Qt.GlobalColor.transparent)
            painter = QPainter(image)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            paint_glyph(
                painter,
                name,
                QRectF(4.0, 4.0, float(target - 8), float(target - 8)),
                QColor(self._color_getter(token)),
            )
            painter.end()
            return image
        except Exception:  # noqa: BLE001 - a missing icon must never break the UI
            return QImage()


class QmlBridge(QObject):
    """State + actions for every QML page (all services injectable for tests)."""

    # -- public notifications -----------------------------------------
    pageChanged = Signal()
    statusChanged = Signal()
    themeChanged = Signal()
    chatChanged = Signal()
    chatDraftChanged = Signal()
    chatStreamChanged = Signal()
    voiceChanged = Signal()
    monitorChanged = Signal()
    serverChanged = Signal()
    pairingChanged = Signal()
    devicesChanged = Signal()
    remoteChanged = Signal()
    teacherChanged = Signal()
    securityChanged = Signal()
    settingsChanged = Signal()
    avatarCropChanged = Signal()
    wallpaperCropChanged = Signal()
    wallpaperCropSaved = Signal(str)
    worldExplorerChanged = Signal()
    toast = Signal(str, str)  # message, kind: info | ok | warn | error

    # -- private worker -> GUI signals --------------------------------
    _engineHealthDone = Signal(object)
    _chatChunk = Signal(str)
    _chatDone = Signal()
    _chatCancelled = Signal()
    _chatFailed = Signal(str)
    _voiceStatusDone = Signal(object)
    _voiceHeard = Signal(str)
    _voiceReply = Signal(str)
    _voiceSystem = Signal(str)
    _voiceListenDone = Signal()
    _voiceSpeakState = Signal(bool)
    _monitorDone = Signal(object)
    _monitorFailed = Signal(str)
    _serverStarted = Signal(bool, str)
    _serverStopped = Signal()
    _devicesDone = Signal(object)
    _deviceRevoked = Signal(bool, str)
    _remoteStart = Signal(object)
    _remoteError = Signal(str)
    _remotePoll = Signal(object)
    _remoteStopped = Signal()
    _remoteSessionEnded = Signal(str)
    _remoteFrameArrived = Signal()
    _remoteRetryDone = Signal()
    _remoteFilesDone = Signal(object, str)
    _remoteFileOpDone = Signal(bool, str, bool)
    _teacherLessonDone = Signal(object)
    _teacherLessonFailed = Signal(str)
    _voiceSampleDone = Signal(object)
    _voiceEnrolled = Signal(object)
    _worldExplorerDone = Signal(bool, str)

    def __init__(
        self,
        *,
        repository: SettingsRepository | None = None,
        theme: Any | None = None,
        chat: ChatService | None = None,
        engine: Any | None = None,
        cloud: Any | None = None,
        voice: Any | None = None,
        wake: Any | None = None,
        monitor: MonitorAdapter | None = None,
        teacher: TeacherService | None = None,
        security: SecurityService | None = None,
        token_store: Any | None = None,
        world_explorer: Any | None = None,
        tray_available: bool = False,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._repository = repository or SettingsRepository()
        self._tray_available = bool(tray_available)
        self._world_explorer = world_explorer

        mode = str(self._repository.get("ui.theme", DEFAULT_MODE) or DEFAULT_MODE)
        if isinstance(theme, QmlTheme):
            self._theme = theme
        else:
            # `app.main` owns a widgets `ThemeManager`; QML keeps its own
            # palette object (same `ui.theme` mode) and ignores the rest.
            external_mode = getattr(theme, "mode", None) if theme is not None else None
            if isinstance(external_mode, str) and external_mode:
                mode = external_mode
            self._theme = QmlTheme(mode, self)
        self._theme.changed.connect(self.themeChanged.emit)

        # -- chat ------------------------------------------------------
        if chat is None:
            chat = self._build_chat()
        self._chat = chat
        self._engine = engine if engine is not None else getattr(chat, "engine", None)
        self._cloud = cloud if cloud is not None else getattr(chat, "_cloud", None)
        self._chat_messages: list[dict[str, Any]] = self._history_messages()
        self._chat_busy = False
        self._chat_streaming = ""
        self._chat_cloud = False
        self._chat_banner = ""
        self._chat_banner_kind = ""
        self._last_user_text = ""
        self._chat_draft = ""
        self._pending_cloud = False
        self._health_busy = False
        self._engine_online = False
        self._engine_checked = False
        self._engine_detail = ""
        self._engine_status_text = "Connecting…"
        self._engine_status_state = "neutral"

        # -- voice / wake ---------------------------------------------
        self._voice = voice or VoiceAdapter()
        self._wake = wake or WakeAdapter()
        self._voice_enabled = True
        self._voice_lang = "en"
        self._voice_listening = False
        self._voice_speaking = False
        self._voice_log: list[dict[str, str]] = []
        self._voice_stt_available = False
        self._voice_tts_available = False
        self._voice_stt_engine = ""
        self._voice_tts_engine = ""
        self._wake_enabled = bool(self._repository.get("wake.enabled", False))
        self._wake_text = ""
        self._voice_volume = self._read_int("voice.tts.volume", 100, 0, 100)
        self._voice_cancel = threading.Event()
        self._voice_chat_active = False

        # -- monitor ---------------------------------------------------
        self._monitor = monitor or MonitorAdapter()
        self._monitor_snapshot: dict[str, Any] = {}
        self._monitor_updated_at = 0
        self._monitor_busy = False
        self._monitor_error = ""

        # -- world explorer -------------------------------------------
        self._world_explorer_url = ""
        self._world_explorer_error = ""
        self._world_explorer_busy = False
        self._world_explorer_starting = False

        # -- phone server / pairing / devices -------------------------
        self._token_store_override = token_store
        self._server_running = False
        self._server_busy = False
        self._server_status_text = "Stopped"
        self._server_address = ""
        self._server_port = self._read_int("server.port", 8420, 1, 65535)
        self._pairing_pin = ""
        self._pairing_pin_expiry = 0.0
        self._pairing_pin_seconds = 0
        self._pairing_qr_active = False
        self._pairing_qr_expiry = 0.0
        self._pairing_qr_seconds = 0
        self._pairing_qr_source = ""
        self._qr_serial = 0
        self._devices: list[dict[str, Any]] = []
        self._devices_busy = False
        self._phone_host = str(self._repository.get("phone_remote.host", "") or "")
        self._remote_status_text = "No active session"
        self._remote_session_active = False
        self._remote_approval_pending = False
        self._remote_approval_seconds = 0
        self._remote_confirm_token = ""
        self._remote_host = ""
        self._remote_frame_source = ""
        self._remote_has_frame = False
        self._remote_poll_busy = False
        self._remote_start_busy = False
        self._remote_need_screen_share = False
        self._remote_hint_text = ""
        self._remote_retry_busy = False
        self._remote_files: list[dict[str, Any]] = []
        self._remote_files_busy = False
        self._remote_files_error = ""
        self._remote_current_path = ""
        self._remote_upload_busy = False
        self._remote_client: Any = None
        self._remote_frame_serial = 0
        self._qr_provider = MayaImageProvider()
        self._remote_provider = MayaImageProvider()
        self._glyph_provider = MayaGlyphProvider(
            lambda token="text": getattr(self._theme, token, self._theme.text).name()
        )
        self._pairing_timer = QTimer(self)
        self._pairing_timer.setInterval(1000)
        self._pairing_timer.timeout.connect(self._tick_pairing)
        self._remote_approval_timer = QTimer(self)
        self._remote_approval_timer.setInterval(1000)
        self._remote_approval_timer.timeout.connect(self._tick_remote_approval)
        self._remote_retry_timer = QTimer(self)
        self._remote_retry_timer.setInterval(PHONE_RETRY_INTERVAL_MS)
        self._remote_retry_timer.timeout.connect(self._retry_remote_session)

        # -- teacher ---------------------------------------------------
        self._teacher = teacher or TeacherService()
        self._teacher_topics = list(TEACHER_TOPICS)
        self._teacher_levels = list(TEACHER_LEVELS)
        self._teacher_topic = self._teacher_topics[0] if self._teacher_topics else "Vocabulary"
        self._teacher_level = self._teacher_levels[0] if self._teacher_levels else "Beginner"
        self._teacher_lesson_type = "mixed"
        self._teacher_lesson: dict[str, Any] = {}
        self._teacher_busy = False
        self._teacher_result: dict[str, Any] = {}
        self._teacher_progress: dict[str, Any] = {}

        # -- security --------------------------------------------------
        self._security = security or SecurityService()
        self._pin_set = False
        self._session_locked = False
        self._security_alerts: list[dict[str, Any]] = []
        self._security_message = ""
        self._security_message_ok = True
        self._voiceprint_enrolled = False
        self._face_available = False
        self._voice_enroll_ready = False
        self._voice_enroll_reason = ""
        self._voice_enroll_samples: list[dict[str, Any]] = []
        self._voice_enroll_needed = self._default_voice_samples()
        self._voice_enroll_busy = False
        self._voice_enroll_text = ""

        # -- settings / ui --------------------------------------------
        self._page = "chat"
        self._status_text = "Connecting…"
        self._status_state = "neutral"
        self._settings_data = self._load_settings_map()
        self._avatar_crop_image = QImage()
        self._avatar_crop_preview: Path | None = None
        self._avatar_crop_serial = 0
        self._avatar_crop_target = "maya"
        self._wallpaper_crop_image = QImage()
        self._wallpaper_crop_preview: Path | None = None
        self._wallpaper_crop_result: Path | None = None
        self._wallpaper_crop_serial = 0

        # -- wire private signals (queued: emitted from worker threads)
        queued = Qt.ConnectionType.QueuedConnection
        self._engineHealthDone.connect(self._on_engine_health, queued)
        self._chatChunk.connect(self._on_chat_chunk, queued)
        self._chatDone.connect(self._on_chat_done, queued)
        self._chatCancelled.connect(self._on_chat_cancelled, queued)
        self._chatFailed.connect(self._on_chat_failed, queued)
        self._voiceStatusDone.connect(self._on_voice_status, queued)
        self._voiceHeard.connect(self._on_voice_heard, queued)
        self._voiceReply.connect(self._on_voice_reply, queued)
        self._voiceSystem.connect(self._on_voice_system, queued)
        self._voiceListenDone.connect(self._on_voice_listen_done, queued)
        self._voiceSpeakState.connect(self._on_voice_speak_state, queued)
        self._monitorDone.connect(self._on_monitor_done, queued)
        self._monitorFailed.connect(self._on_monitor_failed, queued)
        self._serverStarted.connect(self._on_server_started, queued)
        self._serverStopped.connect(self._on_server_stopped, queued)
        self._devicesDone.connect(self._on_devices_done, queued)
        self._deviceRevoked.connect(self._on_device_revoked, queued)
        self._remoteStart.connect(self._on_remote_start, queued)
        self._remoteError.connect(self._on_remote_error, queued)
        self._remotePoll.connect(self._on_remote_poll, queued)
        self._remoteStopped.connect(self._on_remote_stopped, queued)
        self._remoteSessionEnded.connect(self._on_remote_session_ended, queued)
        self._remoteFrameArrived.connect(self._on_remote_frame_arrived, queued)
        self._remoteRetryDone.connect(self._on_remote_retry_done, queued)
        self._remoteFilesDone.connect(self._on_remote_files_done, queued)
        self._remoteFileOpDone.connect(self._on_remote_file_op_done, queued)
        self._teacherLessonDone.connect(self._on_teacher_lesson, queued)
        self._teacherLessonFailed.connect(self._on_teacher_failed, queued)
        self._voiceSampleDone.connect(self._on_voice_sample, queued)
        self._voiceEnrolled.connect(self._on_voice_enrolled, queued)
        self._worldExplorerDone.connect(self._on_world_explorer_done, queued)

        # OS colour-scheme changes for `system` theme.
        try:
            hints = QGuiApplication.styleHints()
            if hints is not None and hasattr(hints, "colorSchemeChanged"):
                hints.colorSchemeChanged.connect(self._on_system_scheme)
        except Exception:  # noqa: BLE001 - no GUI hints in headless tests
            pass

        self._sync_security_flags(emit=False)
        self._load_teacher_progress()
        self.refreshEngineHealth()
        self.refreshVoiceStatus()

    # -- construction helpers -----------------------------------------

    def _build_chat(self) -> ChatService:
        intelligence = None
        try:
            from app.ui.main_window import _make_intelligence_bridge

            intelligence = _make_intelligence_bridge()
        except Exception:  # noqa: BLE001 - chat still works without tools
            intelligence = None
        return ChatService(
            EngineAdapter(),
            intelligence=intelligence,
            cloud=CloudAdapter(settings=self._repository),
            settings=self._repository,
        )

    def _read_int(self, key: str, default: int, low: int, high: int) -> int:
        try:
            value = int(self._repository.get(key, default))
        except Exception:  # noqa: BLE001
            value = default
        return max(low, min(high, value))

    def _load_settings_map(self) -> dict[str, Any]:
        data: dict[str, Any] = {}
        for key in writable_keys():
            try:
                data[key] = _plain_value(self._repository.get(key, None))
            except Exception:  # noqa: BLE001
                data[key] = None
        return data

    @staticmethod
    def _default_voice_samples() -> int:
        try:
            from custom.tools import biometrics as _biometrics

            return max(1, int(_biometrics.default_samples()))
        except Exception:  # noqa: BLE001
            return 3

    def _history_messages(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        try:
            for item in self._chat.messages():
                role = str(item.get("role", "") or "")
                text = str(item.get("content", "") or "")
                if role in {"user", "assistant"} and text:
                    raw_time = item.get("time", 0)
                    try:
                        stamp = float(raw_time or 0)
                    except (TypeError, ValueError):
                        stamp = 0.0
                    out.append({"role": role, "text": text, "stopped": False, "time": stamp})
        except Exception:  # noqa: BLE001
            return []
        return out

    def _load_teacher_progress(self) -> None:
        try:
            progress = self._teacher.progress()
            self._teacher_progress = progress if isinstance(progress, dict) else {}
        except Exception:  # noqa: BLE001
            self._teacher_progress = {}

    def _set_status(self, text: str, state: str = "neutral") -> None:
        if text == self._status_text and state == self._status_state:
            return
        self._status_text = text
        self._status_state = state
        self.statusChanged.emit()

    def _set_banner(self, kind: str, text: str) -> None:
        self._chat_banner_kind = kind
        self._chat_banner = text
        self.chatChanged.emit()

    def _on_system_scheme(self, *_args: Any) -> None:
        if self._theme.mode == "system":
            self._theme.refresh()

    # -- providers (used by qml_app.py) -------------------------------

    @property
    def qr_provider(self) -> MayaImageProvider:
        return self._qr_provider

    @property
    def remote_provider(self) -> MayaImageProvider:
        return self._remote_provider

    @property
    def glyph_provider(self) -> MayaGlyphProvider:
        return self._glyph_provider

    @property
    def theme(self) -> QmlTheme:
        return self._theme

    # -- app / navigation properties ----------------------------------

    appName = Property(str, lambda self: "Maya AI", constant=True)
    version = Property(str, lambda self: __version__, constant=True)
    hostName = Property(str, lambda self: _host_name(), constant=True)
    cpuName = Property(str, lambda self: _cpu_name(), constant=True)
    navItems = Property(
        "QVariantList",
        lambda self: [
            {"key": key, "label": label, "icon": icon, "subtitle": subtitle}
            for key, label, icon, subtitle in PAGE_META
        ],
        constant=True,
    )
    page = Property(str, lambda self: self._page, notify=pageChanged)
    pageTitle = Property(
        str, lambda self: _PAGE_LABELS.get(self._page, ("", ""))[0], notify=pageChanged
    )
    pageSubtitle = Property(
        str, lambda self: _PAGE_LABELS.get(self._page, ("", ""))[1], notify=pageChanged
    )
    statusText = Property(str, lambda self: self._status_text, notify=statusChanged)
    statusState = Property(str, lambda self: self._status_state, notify=statusChanged)
    trayAvailable = Property(bool, lambda self: self._tray_available, constant=True)
    closeToTray = Property(
        bool,
        lambda self: bool(self._settings_data.get("ui.close_to_tray", True)),
        notify=settingsChanged,
    )
    minimizeToTray = Property(
        bool,
        lambda self: bool(self._settings_data.get("ui.minimize_to_tray", False)),
        notify=settingsChanged,
    )
    worldExplorerUrl = Property(
        str, lambda self: self._world_explorer_url, notify=worldExplorerChanged
    )
    worldExplorerBusy = Property(
        bool, lambda self: self._world_explorer_busy, notify=worldExplorerChanged
    )
    worldExplorerError = Property(
        str, lambda self: self._world_explorer_error, notify=worldExplorerChanged
    )

    @Slot(str)
    def navigate(self, key: str) -> None:
        if key not in _PAGE_LABELS or key == self._page:
            return
        self._page = key
        self.pageChanged.emit()
        if key == "chat":
            self.refreshEngineHealth()
        elif key == "voice":
            self.refreshVoiceStatus()
        elif key == "monitor":
            self.refreshMonitor()
        elif key == "world_explorer":
            self.ensureWorldExplorer()
        elif key == "phone_remote":
            self.refreshServerState()
            self.refreshDevices()
        elif key == "teacher":
            self.refreshTeacherProgress()
        elif key == "security":
            self.refreshSecurity()

    @Slot(result="QVariantList")
    def nav_items(self) -> list[dict[str, Any]]:
        return [
            {"key": key, "label": label, "icon": icon, "subtitle": subtitle}
            for key, label, icon, subtitle in PAGE_META
        ]

    # -- world explorer -----------------------------------------------

    @Slot()
    def ensureWorldExplorer(self) -> None:
        """Start the loopback World Explorer server once (background)."""
        if self._world_explorer_url or self._world_explorer_starting:
            return
        self._world_explorer_starting = True
        self._world_explorer_busy = True
        self._world_explorer_error = ""
        self.worldExplorerChanged.emit()
        service_override = self._world_explorer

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
                self._worldExplorerDone.emit(True, url)
            except Exception as exc:  # noqa: BLE001 - surface error in the page
                self._worldExplorerDone.emit(False, str(exc))

        threading.Thread(
            target=work, name="maya-world-explorer-start", daemon=True
        ).start()

    @Slot()
    def retryWorldExplorer(self) -> None:
        if self._world_explorer_starting:
            return
        self._world_explorer_url = ""
        self._world_explorer_error = ""
        self.ensureWorldExplorer()

    def _on_world_explorer_done(self, ok: bool, payload: str) -> None:
        self._world_explorer_starting = False
        self._world_explorer_busy = False
        if ok:
            self._world_explorer_url = payload
            self._world_explorer_error = ""
        else:
            self._world_explorer_url = ""
            self._world_explorer_error = payload or "World Explorer could not start"
        self.worldExplorerChanged.emit()

    # -- theme --------------------------------------------------------

    themeMode = Property(
        str, lambda self: str(self._settings_data.get("ui.theme", DEFAULT_MODE)), notify=settingsChanged
    )
    themeDark = Property(bool, lambda self: self._theme.dark, notify=themeChanged)
    themeResolved = Property(str, lambda self: self._theme.resolved, notify=themeChanged)

    @Slot(str, result=bool)
    def setThemeMode(self, mode: str) -> bool:
        normalized = (mode or "").strip().lower()
        if normalized not in MODES:
            return False
        try:
            self._repository.update({"ui.theme": normalized})
        except Exception as exc:  # noqa: BLE001
            self.toast.emit(f"Could not save theme: {exc}", "error")
            return False
        self._settings_data["ui.theme"] = normalized
        self._theme.set_mode(normalized)
        self.settingsChanged.emit()
        return True

    # -- chat properties ----------------------------------------------

    chatMessages = Property(
        "QVariantList",
        lambda self: [dict(item) for item in self._chat_messages],
        notify=chatChanged,
    )
    chatBusy = Property(bool, lambda self: self._chat_busy, notify=chatChanged)
    chatStreamingText = Property(str, lambda self: self._chat_streaming, notify=chatStreamChanged)
    chatPersona = Property(
        str, lambda self: str(getattr(self._chat, "persona", "maya")), notify=chatChanged
    )
    chatPersonaLabel = Property(
        str,
        lambda self: str(getattr(self._chat, "persona_label", PERSONA_LABELS["maya"])),
        notify=chatChanged,
    )
    chatModel = Property(
        str, lambda self: str(getattr(self._chat, "model", "") or ""), notify=chatChanged
    )
    chatCloud = Property(bool, lambda self: self._chat_cloud, notify=chatChanged)
    cloudAvailable = Property(bool, lambda self: bool(self._chat.cloud_available), notify=chatChanged)
    cloudEnabled = Property(bool, lambda self: bool(self._chat.cloud_enabled), notify=chatChanged)
    cloudConfigured = Property(
        bool, lambda self: bool(self._chat.cloud_configured), notify=chatChanged
    )
    engineEnabled = Property(bool, lambda self: bool(self._chat.engine_enabled), notify=chatChanged)
    engineStatusText = Property(str, lambda self: self._engine_status_text, notify=chatChanged)
    engineStatusState = Property(str, lambda self: self._engine_status_state, notify=chatChanged)
    engineDetail = Property(str, lambda self: self._engine_detail, notify=chatChanged)
    chatBanner = Property(str, lambda self: self._chat_banner, notify=chatChanged)
    chatBannerKind = Property(str, lambda self: self._chat_banner_kind, notify=chatChanged)
    # Draft text handed over from the Voice "Try Saying" list to the Chat composer.
    chatDraft = Property(str, lambda self: self._chat_draft, notify=chatDraftChanged)
    personalities = Property(
        "QVariantList",
        lambda self: [
            {"key": key, "label": label} for key, label in PERSONA_LABELS.items()
        ],
        constant=True,
    )

    @Slot()
    def refreshEngineHealth(self) -> None:
        if self._health_busy:
            return
        self._health_busy = True
        if self._chat.engine_enabled:
            self._engine_status_text = "Checking…"
            self._engine_status_state = "neutral"
        else:
            self._engine_status_text = "AI off"
            self._engine_status_state = "warn"
        self.chatChanged.emit()
        engine = self._engine

        def work() -> None:
            try:
                health = engine.health() if engine is not None and hasattr(engine, "health") else {}
            except Exception as exc:  # noqa: BLE001
                health = {"ok": False, "error": str(exc)}
            if not isinstance(health, dict):
                health = {"ok": bool(health)}
            self._engineHealthDone.emit(health)

        threading.Thread(target=work, name="maya-qml-health", daemon=True).start()

    def _on_engine_health(self, health: object) -> None:
        data = health if isinstance(health, dict) else {}
        self._health_busy = False
        self._engine_checked = True
        self._engine_online = bool(data.get("ok"))
        self._engine_detail = str(data.get("error") or data.get("model") or "")
        if not self._chat.engine_enabled:
            self._engine_status_text = "AI off"
            self._engine_status_state = "warn"
            self._set_status("AI engine off", "warn")
        elif self._engine_online:
            self._engine_status_text = "Online"
            self._engine_status_state = "ok"
            self._set_status("Local engine online", "ok")
        else:
            self._engine_status_text = "Offline"
            self._engine_status_state = "error"
            self._set_status("Local engine offline", "error")
        self.chatChanged.emit()

    @Slot(str)
    def prefillChat(self, text: str) -> None:
        """Open Chat with a draft (used by the Voice 'Try Saying' list)."""
        cleaned = str(text or "").strip()
        if not cleaned:
            return
        self._chat_draft = cleaned
        self.chatDraftChanged.emit()
        self.navigate("chat")

    @Slot()
    def clearChatDraft(self) -> None:
        if not self._chat_draft:
            return
        self._chat_draft = ""
        self.chatDraftChanged.emit()

    @Slot(str)
    def sendMessage(self, text: str) -> None:
        cleaned = (text or "").strip()
        if not cleaned or self._chat_busy:
            return
        use_cloud = bool(self._chat_cloud)
        if use_cloud and not (self.cloudAvailable and self.cloudEnabled):
            self._set_banner("error", "Cloud AI is not ready — add an API key or switch back to Local.")
            self.toast.emit("Cloud AI is not ready", "warn")
            return
        if not use_cloud and not self._chat.engine_enabled:
            self._set_banner("error", "Lemonade (local engine) is turned off in Settings → AI Engine.")
            self.toast.emit("Lemonade (local engine) is turned off", "warn")
            return
        self._last_user_text = cleaned
        self._pending_cloud = use_cloud
        self._chat_messages.append(
            {"role": "user", "text": cleaned, "stopped": False, "time": time.time()}
        )
        self._chat_busy = True
        self._chat_streaming = ""
        self._chat_banner = ""
        self._chat_banner_kind = ""
        self.chatChanged.emit()
        self.chatStreamChanged.emit()
        self._start_chat_worker(cleaned, use_cloud)

    def _start_chat_worker(self, text: str, use_cloud: bool) -> None:
        chat = self._chat

        def work() -> None:
            try:
                chunks = chat.stream_cloud(text) if use_cloud else chat.stream(text)
                for piece in chunks:
                    if piece:
                        self._chatChunk.emit(str(piece))
            except Exception as exc:  # noqa: BLE001
                if getattr(chat, "was_cancelled", False):
                    self._chatCancelled.emit()
                else:
                    self._chatFailed.emit(str(exc) or exc.__class__.__name__)
                return
            if getattr(chat, "was_cancelled", False):
                self._chatCancelled.emit()
            else:
                self._chatDone.emit()

        threading.Thread(target=work, name="maya-qml-chat", daemon=True).start()

    def _on_chat_chunk(self, piece: str) -> None:
        if not self._chat_busy:
            return
        self._chat_streaming += piece
        self.chatStreamChanged.emit()

    def _on_chat_done(self) -> None:
        if not self._chat_busy:
            return
        reply = self._chat_streaming.strip()
        source = "cloud" if self._pending_cloud else "local"
        self._chat_busy = False
        self._chat_streaming = ""
        if reply:
            self._chat_messages.append(
                {
                    "role": "assistant",
                    "text": reply,
                    "source": source,
                    "stopped": False,
                    "time": time.time(),
                }
            )
            self._chat_banner = ""
            self._chat_banner_kind = ""
        else:
            self._chat_banner_kind = "error"
            self._chat_banner = "Maya returned an empty reply."
        self.chatStreamChanged.emit()
        self.chatChanged.emit()

    def _on_chat_cancelled(self) -> None:
        if not self._chat_busy:
            return
        partial = self._chat_streaming.strip()
        self._chat_busy = False
        self._chat_streaming = ""
        if partial:
            self._chat_messages.append(
                {
                    "role": "assistant",
                    "text": partial,
                    "source": "cloud" if self._pending_cloud else "local",
                    "stopped": True,
                    "time": time.time(),
                }
            )
        self.chatStreamChanged.emit()
        self.chatChanged.emit()
        self.toast.emit("Generation stopped", "info")

    def _on_chat_failed(self, message: str) -> None:
        if not self._chat_busy:
            return
        self._chat_busy = False
        self._chat_streaming = ""
        self._chat_banner_kind = "error"
        self._chat_banner = message or "Maya could not answer."
        self.chatStreamChanged.emit()
        self.chatChanged.emit()
        self.toast.emit(self._chat_banner, "error")

    @Slot()
    def cancelChat(self) -> None:
        if self._chat_busy:
            try:
                self._chat.cancel()
            except Exception:  # noqa: BLE001
                pass

    @Slot()
    def retryLast(self) -> None:
        if self._chat_busy or not self._last_user_text:
            return
        if (
            self._chat_messages
            and self._chat_messages[-1].get("role") == "user"
            and self._chat_messages[-1].get("text") == self._last_user_text
        ):
            self._chat_messages.pop()
            self.chatChanged.emit()
        self.sendMessage(self._last_user_text)

    @Slot()
    def newChat(self) -> None:
        if self._chat_busy:
            self.toast.emit("Wait for the current reply to finish or stop it first.", "warn")
            return
        try:
            self._chat.new_chat()
        except Exception as exc:  # noqa: BLE001
            self.toast.emit(f"Could not start a new chat: {exc}", "error")
            return
        self._chat_messages = self._history_messages()
        self._chat_streaming = ""
        self._chat_banner = ""
        self._chat_banner_kind = ""
        self.chatStreamChanged.emit()
        self.chatChanged.emit()
        self.toast.emit("New chat started", "info")

    @Slot(str)
    def setPersona(self, key: str) -> None:
        if key not in PERSONAS:
            return
        if self._chat_busy:
            self.toast.emit("Wait for the current reply to finish or stop it first.", "warn")
            return
        if key == getattr(self._chat, "persona", "maya"):
            return
        try:
            self._chat.set_persona(key)
        except Exception as exc:  # noqa: BLE001
            self.toast.emit(f"Could not switch persona: {exc}", "error")
            return
        self._chat_messages = self._history_messages()
        self._chat_streaming = ""
        self._chat_banner = ""
        self._chat_banner_kind = ""
        self.chatStreamChanged.emit()
        self.chatChanged.emit()
        self.toast.emit(f"{PERSONA_LABELS.get(key, key)} persona active", "info")

    @Slot(bool)
    def setChatCloud(self, enabled: bool) -> None:
        if enabled and not (self.cloudAvailable and self.cloudEnabled):
            self._chat_cloud = False
            self.chatChanged.emit()
            self.toast.emit("Cloud AI is not ready — add an API key in Settings.", "warn")
            return
        self._chat_cloud = bool(enabled)
        self.chatChanged.emit()

    @Slot()
    def speakSample(self) -> None:
        def work() -> None:
            self._voiceSpeakState.emit(True)
            try:
                self._voice.speak(
                    "Hello da! Naan Maya. Eppadi irukka?",
                    lang="english",
                    engine="auto",
                )
            except Exception as exc:  # noqa: BLE001
                self._voiceSystem.emit(f"TTS error: {exc}")
            self._voiceSpeakState.emit(False)

        threading.Thread(target=work, name="maya-qml-tts-test", daemon=True).start()

    # -- voice / wake -------------------------------------------------

    voiceListening = Property(bool, lambda self: self._voice_listening, notify=voiceChanged)
    voiceEnabled = Property(bool, lambda self: self._voice_enabled, notify=voiceChanged)
    voiceLanguage = Property(str, lambda self: self._voice_lang, notify=voiceChanged)
    voiceSpeaking = Property(bool, lambda self: self._voice_speaking, notify=voiceChanged)
    voiceSttAvailable = Property(bool, lambda self: self._voice_stt_available, notify=voiceChanged)
    voiceTtsAvailable = Property(bool, lambda self: self._voice_tts_available, notify=voiceChanged)
    voiceSttEngine = Property(str, lambda self: self._voice_stt_engine, notify=voiceChanged)
    voiceTtsEngine = Property(str, lambda self: self._voice_tts_engine, notify=voiceChanged)
    voiceWakeEnabled = Property(bool, lambda self: self._wake_enabled, notify=voiceChanged)
    voiceWakeText = Property(str, lambda self: self._wake_text, notify=voiceChanged)
    voiceVolume = Property(int, lambda self: self._voice_volume, notify=voiceChanged)
    voiceLog = Property(
        "QVariantList", lambda self: [dict(item) for item in self._voice_log], notify=voiceChanged
    )
    voiceLanguages = Property(
        "QVariantList",
        lambda self: [{"key": "en", "label": "English"}, {"key": "ta", "label": "Tamil"}],
        constant=True,
    )

    @Slot()
    def refreshVoiceStatus(self) -> None:
        voice = self._voice
        wake = self._wake

        def work() -> None:
            info: dict[str, Any] = {}
            try:
                info["voice"] = voice.status() if hasattr(voice, "status") else {}
            except Exception as exc:  # noqa: BLE001
                info["voice"] = {"error": str(exc)}
            try:
                info["wake"] = wake.status() if hasattr(wake, "status") else {}
            except Exception:  # noqa: BLE001
                info["wake"] = {}
            self._voiceStatusDone.emit(info)

        threading.Thread(target=work, name="maya-qml-voice-status", daemon=True).start()

    def _on_voice_status(self, payload: object) -> None:
        data = payload if isinstance(payload, dict) else {}
        st = data.get("voice", {})
        st = st if isinstance(st, dict) else {}
        stt = st.get("stt", {}) if isinstance(st.get("stt"), dict) else {}
        tts = st.get("tts", {}) if isinstance(st.get("tts"), dict) else {}
        self._voice_stt_available = bool(stt.get("available"))
        self._voice_tts_available = bool(tts.get("available"))
        self._voice_stt_engine = str(stt.get("engine") or "auto")
        self._voice_tts_engine = str(tts.get("engine") or "auto")
        wake = data.get("wake", {}) if isinstance(data.get("wake"), dict) else {}
        if wake.get("listening"):
            self._wake_text = "Listening for wake word"
        elif wake.get("name"):
            self._wake_text = "Name wake active"
        elif wake.get("clap"):
            self._wake_text = "Clap wake ready"
        else:
            self._wake_text = "Wake manual"
        self.voiceChanged.emit()

    @Slot(bool)
    def setVoiceEnabled(self, enabled: bool) -> None:
        self._voice_enabled = bool(enabled)
        if not self._voice_enabled and self._voice_listening:
            self.cancelVoice()
        self.voiceChanged.emit()

    @Slot(str)
    def setVoiceLanguage(self, lang: str) -> None:
        if lang not in VOICE_LANGUAGES:
            return
        self._voice_lang = lang
        self.voiceChanged.emit()

    @Slot(int)
    def setVoiceVolume(self, value: int) -> None:
        volume = max(0, min(100, int(value)))
        if volume == self._voice_volume:
            return
        self._voice_volume = volume
        self.voiceChanged.emit()
        try:
            self._repository.update({"voice.tts.volume": volume})
            self._settings_data["voice.tts.volume"] = volume
            self.settingsChanged.emit()
        except Exception as exc:  # noqa: BLE001
            self.toast.emit(f"Could not save volume: {exc}", "warn")

    @Slot(bool)
    def setWakeMode(self, enabled: bool) -> None:
        if self._security_locked():
            self.toast.emit("Maya is locked — unlock to change wake mode.", "warn")
            return
        self._wake_enabled = bool(enabled)
        try:
            self._repository.update({"wake.enabled": self._wake_enabled})
            self._settings_data["wake.enabled"] = self._wake_enabled
            self.settingsChanged.emit()
        except Exception as exc:  # noqa: BLE001
            self.toast.emit(f"Could not save wake mode: {exc}", "error")
        if self._wake_enabled:
            try:
                start = getattr(self._wake, "start_name_wake", None)
                if callable(start):
                    start()
            except Exception as exc:  # noqa: BLE001
                self.toast.emit(f"Wake listener error: {exc}", "warn")
        else:
            self._stop_wake_listener()
        self.voiceChanged.emit()

    def _stop_wake_listener(self) -> None:
        for name in ("stop_name_wake", "stop"):
            stop = getattr(self._wake, name, None)
            if callable(stop):
                try:
                    stop()
                except Exception:  # noqa: BLE001
                    pass
                return

    @Slot()
    def listenVoice(self) -> None:
        if self._voice_listening:
            return
        if not self._voice_enabled:
            self.toast.emit("Voice is off — turn Voice on first.", "warn")
            return
        if self._security_locked():
            self.toast.emit("Maya is locked — unlock with your PIN first.", "warn")
            return
        self._voice_cancel.clear()
        self._voice_listening = True
        self.voiceChanged.emit()
        threading.Thread(target=self._voice_listen_worker, name="maya-qml-voice", daemon=True).start()

    def _voice_listen_worker(self) -> None:
        lang = self._voice_lang or "en"
        try:
            seconds = int(getattr(self._voice, "listen_seconds", 6) or 6)
        except Exception:  # noqa: BLE001
            seconds = 6
        try:
            text = self._voice.listen_once(seconds=seconds, lang=lang)
        except Exception as exc:  # noqa: BLE001
            if not self._voice_cancel.is_set():
                self._voiceSystem.emit(f"STT error: {exc}")
            self._voiceListenDone.emit()
            return
        text = str(text or "").strip()
        if self._voice_cancel.is_set() or not text:
            if not self._voice_cancel.is_set():
                self._voiceSystem.emit("No speech heard — try again.")
            self._voiceListenDone.emit()
            return
        self._voiceHeard.emit(text)
        self._voice_chat_active = True
        try:
            if not self._chat.engine_enabled:
                if self._chat.cloud_available:
                    chunks = self._chat.stream_cloud(text)
                else:
                    raise RuntimeError(
                        "Lemonade is off and Gemini is unavailable. Check Settings → AI Engine."
                    )
            else:
                chunks = self._chat.stream(text)
            parts: list[str] = []
            for chunk in chunks:
                if self._voice_cancel.is_set():
                    try:
                        self._chat.cancel()
                    except Exception:  # noqa: BLE001
                        pass
                    break
                piece = str(chunk)
                if piece:
                    parts.append(piece)
            reply = "".join(parts).strip()
            if self._voice_cancel.is_set():
                self._voiceListenDone.emit()
                return
            if not reply:
                raise RuntimeError("Maya returned an empty reply.")
        except Exception as exc:  # noqa: BLE001
            if not self._voice_cancel.is_set():
                self._voiceSystem.emit(f"Chat error: {exc}")
            self._voiceListenDone.emit()
            return
        finally:
            self._voice_chat_active = False
        self._voiceReply.emit(reply)
        tts_lang = "tamil" if lang.lower().startswith("ta") else "english"
        if not bool(getattr(self._voice, "is_speaking", False)):
            self._voiceSpeakState.emit(True)
            try:
                self._voice.speak(reply, lang=tts_lang, engine="auto")
            except Exception as exc:  # noqa: BLE001
                self._voiceSystem.emit(f"TTS error: {exc}")
            self._voiceSpeakState.emit(False)
        else:
            self._voiceSystem.emit("Maya is still speaking — skipped speak-back.")
        self._voiceListenDone.emit()

    def _append_voice_log(self, role: str, text: str) -> None:
        self._voice_log.append({"role": role, "text": text})
        if len(self._voice_log) > 200:
            self._voice_log = self._voice_log[-200:]

    def _on_voice_heard(self, text: str) -> None:
        self._append_voice_log("user", text)
        self._chat_messages.append(
            {"role": "user", "text": text, "stopped": False, "time": time.time()}
        )
        self.voiceChanged.emit()
        self.chatChanged.emit()

    def _on_voice_reply(self, reply: str) -> None:
        self._append_voice_log("assistant", reply)
        self._chat_messages.append(
            {
                "role": "assistant",
                "text": reply,
                "source": "local",
                "stopped": False,
                "time": time.time(),
            }
        )
        self.voiceChanged.emit()
        self.chatChanged.emit()

    def _on_voice_system(self, text: str) -> None:
        self._append_voice_log("system", text)
        self.voiceChanged.emit()

    def _on_voice_listen_done(self) -> None:
        self._voice_listening = False
        self.voiceChanged.emit()

    def _on_voice_speak_state(self, speaking: bool) -> None:
        self._voice_speaking = bool(speaking)
        self.voiceChanged.emit()

    @Slot()
    def cancelVoice(self) -> None:
        self._voice_cancel.set()
        if self._voice_chat_active:
            try:
                self._chat.cancel()
            except Exception:  # noqa: BLE001
                pass
        if self._voice_speaking:
            self.stopSpeaking()

    @Slot()
    def stopSpeaking(self) -> None:
        try:
            stop = getattr(self._voice, "stop_speaking", None)
            if callable(stop):
                stop()
        except Exception:  # noqa: BLE001
            pass
        self._voice_speaking = False
        self.voiceChanged.emit()

    @Slot()
    def clearVoiceLog(self) -> None:
        if not self._voice_log:
            return
        self._voice_log = []
        self.voiceChanged.emit()

    @Slot()
    def testVoice(self) -> None:
        self.speakSample()

    # -- monitor ------------------------------------------------------

    monitorSnapshot = Property(
        "QVariantMap", lambda self: dict(self._monitor_snapshot), notify=monitorChanged
    )
    monitorUpdatedAt = Property(
        float, lambda self: float(self._monitor_updated_at), notify=monitorChanged
    )
    monitorBusy = Property(bool, lambda self: self._monitor_busy, notify=monitorChanged)
    monitorError = Property(str, lambda self: self._monitor_error, notify=monitorChanged)

    @Slot()
    def refreshMonitor(self) -> None:
        if self._monitor_busy:
            return
        self._monitor_busy = True
        self.monitorChanged.emit()
        monitor = self._monitor

        def work() -> None:
            try:
                snapshot = monitor.snapshot()
            except Exception as exc:  # noqa: BLE001
                self._monitorFailed.emit(str(exc))
                return
            self._monitorDone.emit(snapshot if isinstance(snapshot, dict) else {})

        threading.Thread(target=work, name="maya-qml-monitor", daemon=True).start()

    def _on_monitor_done(self, snapshot: object) -> None:
        self._monitor_busy = False
        self._monitor_error = ""
        self._monitor_snapshot = snapshot if isinstance(snapshot, dict) else {}
        self._monitor_updated_at = int(time.time() * 1000)
        self.monitorChanged.emit()

    def _on_monitor_failed(self, message: str) -> None:
        self._monitor_busy = False
        self._monitor_error = message or "Monitor snapshot failed"
        self.monitorChanged.emit()

    # -- phone server / pairing / devices -----------------------------

    @staticmethod
    def _peek_server() -> Any | None:
        try:
            from app.services import server_service

            peek = getattr(server_service, "peek_shared_server", None)
            if callable(peek):
                return peek()
            return getattr(server_service, "_SHARED_SERVICE", None)
        except Exception:  # noqa: BLE001
            return None

    @staticmethod
    def _server_service() -> Any:
        from app.services.server_service import shared_server_service

        return shared_server_service()

    def _token_store(self) -> Any:
        if self._token_store_override is not None:
            return self._token_store_override
        svc = self._peek_server()
        if svc is not None:
            try:
                return svc.app.state.tokens
            except Exception:  # noqa: BLE001
                pass
        from custom.server.auth import TokenStore

        return TokenStore()

    serverRunning = Property(bool, lambda self: self._server_running, notify=serverChanged)
    serverBusy = Property(bool, lambda self: self._server_busy, notify=serverChanged)
    serverStatusText = Property(str, lambda self: self._server_status_text, notify=serverChanged)
    serverAddress = Property(str, lambda self: self._server_address, notify=serverChanged)
    serverPort = Property(int, lambda self: self._server_port, notify=serverChanged)

    pairingPin = Property(str, lambda self: self._pairing_pin, notify=pairingChanged)
    pairingPinSeconds = Property(
        int, lambda self: self._pairing_pin_seconds, notify=pairingChanged
    )
    pairingQrActive = Property(bool, lambda self: self._pairing_qr_active, notify=pairingChanged)
    pairingQrSeconds = Property(int, lambda self: self._pairing_qr_seconds, notify=pairingChanged)
    pairingQrSource = Property(str, lambda self: self._pairing_qr_source, notify=pairingChanged)
    devices = Property(
        "QVariantList", lambda self: [dict(item) for item in self._devices], notify=devicesChanged
    )
    devicesBusy = Property(bool, lambda self: self._devices_busy, notify=devicesChanged)
    phoneHost = Property(str, lambda self: self._phone_host, notify=settingsChanged)

    @Slot()
    def refreshServerState(self) -> None:
        svc = self._peek_server()
        running = False
        port = self._server_port
        if svc is not None:
            try:
                running = bool(svc.running)
                port = int(
                    getattr(svc, "bound_port", None) or getattr(svc, "port", port) or port
                )
            except Exception:  # noqa: BLE001
                running = False
        self._server_running = running
        self._server_port = port
        if running:
            try:
                from app.services.server_service import lan_ip

                address = f"http://{lan_ip()}:{port}"
            except Exception:  # noqa: BLE001
                address = f"http://127.0.0.1:{port}"
            self._server_address = address
            if not self._server_busy:
                self._server_status_text = f"Running · {address}"
        elif not self._server_busy:
            self._server_address = ""
            self._server_status_text = "Stopped"
        self.serverChanged.emit()

    @Slot()
    def startServer(self) -> None:
        if self._server_busy or self._server_running:
            return
        self._server_busy = True
        self._server_status_text = "Starting phone server…"
        self.serverChanged.emit()

        def work() -> None:
            try:
                self._server_service().start()
            except Exception as exc:  # noqa: BLE001
                self._serverStarted.emit(False, str(exc))
                return
            self._serverStarted.emit(True, "")

        threading.Thread(target=work, name="maya-qml-server-start", daemon=True).start()

    def _on_server_started(self, ok: bool, error: str) -> None:
        self._server_busy = False
        if ok:
            svc = self._peek_server()
            if svc is not None:
                try:
                    self._server_port = int(
                        getattr(svc, "bound_port", None)
                        or getattr(svc, "port", self._server_port)
                        or self._server_port
                    )
                except Exception:  # noqa: BLE001
                    pass
            self.refreshServerState()
            self._set_status("Phone server running", "ok")
            self.toast.emit("Phone server running", "ok")
        else:
            self._server_running = False
            self._server_address = ""
            self._server_status_text = f"Failed: {error}"
            self.serverChanged.emit()
            self._set_status("Phone server failed", "error")
            self.toast.emit(f"Phone server failed: {error}", "error")

    @Slot()
    def stopServer(self) -> None:
        if self._server_busy:
            return
        self._server_busy = True
        self._server_status_text = "Stopping phone server…"
        self.serverChanged.emit()

        def work() -> None:
            svc = self._peek_server()
            if svc is not None:
                try:
                    svc.stop()
                except Exception:  # noqa: BLE001
                    pass
            self._serverStopped.emit()

        threading.Thread(target=work, name="maya-qml-server-stop", daemon=True).start()

    def _on_server_stopped(self) -> None:
        self._server_busy = False
        self._server_running = False
        self._server_address = ""
        self._server_status_text = "Stopped"
        self._pairing_pin = ""
        self._pairing_pin_seconds = 0
        self._pairing_qr_active = False
        self._pairing_qr_seconds = 0
        self._pairing_qr_source = ""
        self._pairing_timer.stop()
        self._qr_provider.clear()
        self.serverChanged.emit()
        self.pairingChanged.emit()
        self._set_status("Phone server stopped", "neutral")

    def _pairing_manager(self) -> Any | None:
        svc = self._peek_server()
        if svc is None or not getattr(svc, "running", False):
            return None
        try:
            return svc.pairing
        except Exception:  # noqa: BLE001
            return None

    @Slot()
    def generatePairingPin(self) -> None:
        pairing = self._pairing_manager()
        if pairing is None:
            self.toast.emit("Start the phone server first.", "warn")
            return
        try:
            pin, expires = pairing.generate_pin()
        except Exception as exc:  # noqa: BLE001
            self.toast.emit(f"Could not generate PIN: {exc}", "error")
            return
        self._pairing_pin = str(pin)
        self._pairing_pin_expiry = float(expires)
        self._pairing_pin_seconds = max(0, int(ceil(self._pairing_pin_expiry - time.time())))
        self._pairing_timer.start()
        self.pairingChanged.emit()

    @Slot()
    def generatePairingQr(self) -> None:
        pairing = self._pairing_manager()
        if pairing is None:
            self.toast.emit("Start the phone server first.", "warn")
            return
        try:
            from app.services.server_service import lan_ip

            host = lan_ip()
            port = int(self._server_port)
            payload = pairing.generate_qr(host, port, socket.gethostname() or "Maya")
            expires_at = pairing.qr_expires_at()
            import qrcode

            image = qrcode.make(json.dumps(payload))
            buffer = io.BytesIO()
            image.save(buffer, format="PNG")
            qimage = QImage.fromData(buffer.getvalue(), "PNG")
            if qimage.isNull():
                raise RuntimeError("QR image could not be decoded")
        except Exception as exc:  # noqa: BLE001
            self.toast.emit(f"Could not create QR code: {exc}", "error")
            return
        self._qr_provider.set_image(qimage)
        self._qr_serial += 1
        self._pairing_qr_source = f"image://mayaqr/{self._qr_serial}"
        self._pairing_qr_active = True
        now = time.time()
        ttl = self._read_int("server.qr_ttl_seconds", 120, 30, 600)
        self._pairing_qr_expiry = float(expires_at) if expires_at else now + ttl
        self._pairing_qr_seconds = max(0, int(ceil(self._pairing_qr_expiry - now)))
        self._pairing_timer.start()
        self.pairingChanged.emit()

    @Slot()
    def ensurePairingReady(self) -> None:
        """Auto-show both pairing options while the phone server is running."""
        if self._pairing_manager() is None:
            return
        if not self._pairing_pin:
            self.generatePairingPin()
        if not self._pairing_qr_active:
            self.generatePairingQr()

    def _tick_pairing(self) -> None:
        now = time.time()
        changed = False
        active = False
        if self._pairing_pin:
            remaining = max(0, int(ceil(self._pairing_pin_expiry - now)))
            if remaining != self._pairing_pin_seconds:
                self._pairing_pin_seconds = remaining
                changed = True
            if remaining <= 0:
                self._pairing_pin = ""
                self._pairing_pin_seconds = 0
                changed = True
            else:
                active = True
        if self._pairing_qr_active:
            remaining = max(0, int(ceil(self._pairing_qr_expiry - now)))
            if remaining != self._pairing_qr_seconds:
                self._pairing_qr_seconds = remaining
                changed = True
            if remaining <= 0:
                self._pairing_qr_active = False
                self._pairing_qr_seconds = 0
                self._pairing_qr_source = ""
                self._qr_provider.clear()
                changed = True
            else:
                active = True
        if not active:
            self._pairing_timer.stop()
        if changed:
            self.pairingChanged.emit()

    def _fetch_devices(self) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        try:
            tokens = self._token_store()
            records = tokens.list_active() if hasattr(tokens, "list_active") else []
            for record in records or []:
                if isinstance(record, dict):
                    items.append(dict(record))
                    continue
                items.append(
                    {
                        "device_id": str(getattr(record, "device_id", "") or ""),
                        "name": str(getattr(record, "name", "") or ""),
                        "app_version": str(getattr(record, "app_version", "") or ""),
                        "last_seen": getattr(record, "last_seen", None),
                        "last_ip": str(getattr(record, "last_ip", "") or ""),
                        "expires_at": getattr(record, "expires_at", None),
                    }
                )
        except Exception:  # noqa: BLE001
            return []
        items.sort(key=lambda item: float(item.get("last_seen") or 0), reverse=True)
        return items

    @Slot()
    def refreshDevices(self) -> None:
        if self._devices_busy:
            return
        self._devices_busy = True
        self.devicesChanged.emit()

        def work() -> None:
            self._devicesDone.emit(self._fetch_devices())

        threading.Thread(target=work, name="maya-qml-devices", daemon=True).start()

    def _on_devices_done(self, items: object) -> None:
        self._devices_busy = False
        data = [dict(item) for item in items] if isinstance(items, list) else []
        self._devices = data
        self.devicesChanged.emit()

    @Slot(str)
    def revokeDevice(self, device_id: str) -> None:
        target = (device_id or "").strip()
        if not target:
            return

        def work() -> None:
            ok = False
            try:
                tokens = self._token_store()
                revoke = getattr(tokens, "revoke", None)
                result = revoke(target) if callable(revoke) else False
                ok = bool(result) if result is not None else True
            except Exception:  # noqa: BLE001
                ok = False
            self._devicesDone.emit(self._fetch_devices())
            self._deviceRevoked.emit(ok, target)

        threading.Thread(target=work, name="maya-qml-device-revoke", daemon=True).start()

    def _on_device_revoked(self, ok: bool, _device_id: str) -> None:
        if ok:
            self.toast.emit("Device access revoked", "ok")
        else:
            self.toast.emit("Could not revoke device", "error")

    # -- phone remote session -----------------------------------------

    remoteStatusText = Property(str, lambda self: self._remote_status_text, notify=remoteChanged)
    remoteSessionActive = Property(
        bool, lambda self: self._remote_session_active, notify=remoteChanged
    )
    remoteApprovalPending = Property(
        bool, lambda self: self._remote_approval_pending, notify=remoteChanged
    )
    remoteApprovalSeconds = Property(
        int, lambda self: self._remote_approval_seconds, notify=remoteChanged
    )
    remoteStartBusy = Property(bool, lambda self: self._remote_start_busy, notify=remoteChanged)
    remoteHasFrame = Property(bool, lambda self: self._remote_has_frame, notify=remoteChanged)
    remoteFrameSource = Property(str, lambda self: self._remote_frame_source, notify=remoteChanged)
    remoteNeedScreenShare = Property(
        bool, lambda self: self._remote_need_screen_share, notify=remoteChanged
    )
    remoteHintText = Property(str, lambda self: self._remote_hint_text, notify=remoteChanged)
    remoteRetryBusy = Property(bool, lambda self: self._remote_retry_busy, notify=remoteChanged)
    remoteFiles = Property(
        "QVariantList",
        lambda self: [dict(item) for item in self._remote_files],
        notify=remoteChanged,
    )
    remoteFilesBusy = Property(bool, lambda self: self._remote_files_busy, notify=remoteChanged)
    remoteFilesError = Property(str, lambda self: self._remote_files_error, notify=remoteChanged)
    remoteCurrentPath = Property(
        str, lambda self: self._remote_current_path, notify=remoteChanged
    )
    remoteUploadBusy = Property(bool, lambda self: self._remote_upload_busy, notify=remoteChanged)
    remoteCanGoUp = Property(
        bool,
        lambda self: bool(self._remote_current_path)
        and (self._remote_current_path.rstrip("/") or "/") not in PHONE_FILE_ROOTS,
        notify=remoteChanged,
    )

    @Slot(str)
    def startRemoteSession(self, host: str) -> None:
        if self._remote_start_busy or self._remote_session_active or self._remote_approval_pending:
            return
        target = (host or "").strip()
        if not target:
            self.toast.emit("Enter the phone's IP address first.", "warn")
            return
        self._stop_remote_retry(clear_hint=True)
        if target != self._phone_host:
            self._phone_host = target
            try:
                self._repository.update({"phone_remote.host": target})
                self._settings_data["phone_remote.host"] = target
                self.settingsChanged.emit()
            except Exception:  # noqa: BLE001
                pass
        self._remote_host = target
        self._remote_start_busy = True
        self._remote_status_text = "Starting session…"
        self.remoteChanged.emit()

        def work() -> None:
            try:
                from app.services.phone_remote_client import get_phone_remote_client

                client = self._remote_client or get_phone_remote_client(
                    on_frame=self._remote_on_frame_raw,
                    on_error=self._remote_on_error_raw,
                    on_session_end=self._remote_on_session_end_raw,
                )
                self._remote_client = client
                result = client.start_session(target)
            except Exception as exc:  # noqa: BLE001
                try:
                    from app.services.phone_remote_client import _describe_remote_error

                    message = _describe_remote_error(exc, target)
                except Exception:  # noqa: BLE001
                    message = str(exc) or "Could not start session"
                self._remoteError.emit(message)
                return
            self._remoteStart.emit(result if isinstance(result, dict) else {})

        threading.Thread(target=work, name="maya-qml-remote-start", daemon=True).start()

    def _on_remote_start(self, result: object) -> None:
        data = result if isinstance(result, dict) else {}
        self._remote_start_busy = False
        self._remote_retry_busy = False
        status = str(data.get("status") or "")
        if status == "started":
            self._stop_remote_retry(clear_hint=True)
            self._remote_session_active = True
            self._remote_approval_pending = False
            self._remote_approval_timer.stop()
            self._remote_status_text = "Session active — phone screen streaming"
            self._set_status("Phone session active", "ok")
            self._begin_remote_files()
        elif status == "pending":
            self._stop_remote_retry(clear_hint=True)
            self._remote_approval_pending = True
            self._remote_confirm_token = str(data.get("request_id") or "")
            try:
                seconds = max(1, int(data.get("expires_in", 60)))
            except Exception:  # noqa: BLE001
                seconds = 60
            self._remote_approval_seconds = seconds
            self._remote_status_text = "Waiting for phone approval…"
            self._remote_approval_timer.start()
        elif status == "needs_screen_share":
            description = str(data.get("description") or "")
            detail = f"\n{description}" if description else ""
            self._remote_hint_text = (
                "Phone is connected, but screen sharing is off on the phone."
                f"{detail}\n"
                "On the phone: Maya → Settings → Phone remote → Start screen share "
                "(accept the Android prompt), then leave the app open. "
                "This window will connect automatically."
            )
            self._remote_need_screen_share = True
            self._remote_session_active = False
            self._remote_approval_pending = False
            self._remote_status_text = "Waiting for the phone to start screen share…"
            self._set_status("Phone screen share needed", "warn")
            self._remote_retry_timer.start()
        else:
            self._stop_remote_retry(clear_hint=True)
            self._remote_status_text = str(
                data.get("description") or data.get("detail") or "Could not start session"
            )
            self._remote_session_active = False
            self._remote_approval_pending = False
            self._set_status(self._remote_status_text, "error")
        self.remoteChanged.emit()

    def _tick_remote_approval(self) -> None:
        if not self._remote_approval_pending:
            self._remote_approval_timer.stop()
            return
        self._remote_approval_seconds = max(0, self._remote_approval_seconds - 1)
        if self._remote_approval_seconds <= 0:
            self._remote_approval_timer.stop()
            self._remote_approval_pending = False
            self._remote_confirm_token = ""
            self._remote_status_text = "Session request expired — try again."
            self.remoteChanged.emit()
            return
        self.remoteChanged.emit()
        client = self._remote_client
        token = self._remote_confirm_token
        host = self._remote_host
        if self._remote_poll_busy or client is None or not token or not host:
            return
        self._remote_poll_busy = True

        def work() -> None:
            payload: dict[str, Any] = {}
            try:
                result = client.get_request_status(host, token)
                if isinstance(result, dict):
                    payload = result
            except Exception:  # noqa: BLE001
                payload = {}
            self._remote_poll_busy = False
            self._remotePoll.emit(payload)

        threading.Thread(target=work, name="maya-qml-remote-poll", daemon=True).start()

    def _on_remote_poll(self, payload: object) -> None:
        if not self._remote_approval_pending:
            return
        data = payload if isinstance(payload, dict) else {}
        status = str(data.get("status") or "")
        if status == "started":
            self._remote_approval_timer.stop()
            self._remote_approval_pending = False
            self._remote_confirm_token = ""
            self._remote_session_active = True
            self._remote_status_text = "Session active — phone screen streaming"
            self._set_status("Phone session active", "ok")
            self._begin_remote_files()
            self.remoteChanged.emit()
        elif status in {"denied", "expired", "not_found", "consumed"}:
            self._remote_approval_timer.stop()
            self._remote_approval_pending = False
            self._remote_confirm_token = ""
            self._remote_status_text = f"Session {status} — try again."
            self.remoteChanged.emit()

    @Slot()
    def stopRemoteSession(self) -> None:
        self._stop_remote_retry(clear_hint=True)
        self._remote_approval_timer.stop()
        self._remote_approval_pending = False
        self._remote_confirm_token = ""
        client = self._remote_client

        def work() -> None:
            if client is not None:
                try:
                    client.stop_session()
                except Exception:  # noqa: BLE001
                    pass
            self._remoteStopped.emit()

        threading.Thread(target=work, name="maya-qml-remote-stop", daemon=True).start()

    def _on_remote_stopped(self) -> None:
        self._stop_remote_retry(clear_hint=True)
        self._remote_start_busy = False
        self._remote_session_active = False
        self._remote_approval_pending = False
        self._remote_has_frame = False
        self._remote_frame_source = ""
        self._remote_provider.clear()
        self._clear_remote_files()
        self._remote_status_text = "Session stopped"
        self.remoteChanged.emit()
        self._set_status("Phone session stopped", "neutral")

    def _on_remote_error(self, message: str) -> None:
        text = str(message or "")
        lower = text.lower()
        if "retries exceeded" in lower or "newconnectionerror" in lower or "refused" in lower:
            text = (
                "No answer from the phone — open the Maya app on the phone and "
                "enable Accessibility + Phone Remote."
            )
        elif "screen share" in lower:
            text = "Phone screen share stopped — start it again in the Maya app."
        self._stop_remote_retry(clear_hint=True)
        self._remote_start_busy = False
        self._remote_status_text = text
        self.remoteChanged.emit()
        self.toast.emit(text, "error")

    def _on_remote_session_ended(self, _message: str) -> None:
        self._stop_remote_retry(clear_hint=True)
        self._remote_approval_timer.stop()
        self._remote_session_active = False
        self._remote_approval_pending = False
        self._remote_has_frame = False
        self._remote_frame_source = ""
        self._remote_provider.clear()
        self._clear_remote_files()
        self._remote_status_text = (
            "Phone ended the session — start screen share on the phone, then try again."
        )
        self.remoteChanged.emit()
        self._set_status("Phone ended the session", "warn")

    def _remote_on_frame_raw(self, data: bytes) -> None:
        try:
            image = QImage.fromData(bytes(data))
        except Exception:  # noqa: BLE001
            return
        if image.isNull():
            return
        self._remote_provider.set_image(image)
        self._remote_frame_serial += 1
        self._remoteFrameArrived.emit()

    def _on_remote_frame_arrived(self) -> None:
        self._remote_frame_source = f"image://mayaremote/{self._remote_frame_serial}"
        self._remote_has_frame = True
        self.remoteChanged.emit()

    def _remote_on_error_raw(self, message: str) -> None:
        self._remoteError.emit(str(message or ""))

    def _remote_on_session_end_raw(self, message: str) -> None:
        self._remoteSessionEnded.emit(str(message or ""))

    def _remote_active_client(self) -> Any | None:
        client = self._remote_client
        if client is None:
            return None
        try:
            if not bool(getattr(client, "is_active", False)):
                return None
        except Exception:  # noqa: BLE001
            return None
        return client

    @staticmethod
    def _clamp01(value: float) -> float:
        try:
            number = float(value)
        except (TypeError, ValueError):
            return 0.0
        return max(0.0, min(1.0, number))

    @Slot(float, float)
    def sendRemoteTap(self, x: float, y: float) -> None:
        client = self._remote_active_client()
        if client is None:
            return
        try:
            client.send_ws_input(
                [
                    {
                        "type": "click",
                        "x": self._clamp01(x),
                        "y": self._clamp01(y),
                        "button": "left",
                    }
                ]
            )
        except Exception:  # noqa: BLE001
            pass

    @Slot(float, float, float, float)
    def sendRemoteSwipe(self, x1: float, y1: float, x2: float, y2: float) -> None:
        client = self._remote_active_client()
        if client is None:
            return
        try:
            client.send_ws_input(
                [
                    {
                        "type": "swipe",
                        "x": self._clamp01(x1),
                        "y": self._clamp01(y1),
                        "x2": self._clamp01(x2),
                        "y2": self._clamp01(y2),
                    }
                ]
            )
        except Exception:  # noqa: BLE001
            pass

    @Slot(str)
    def sendRemoteKey(self, key: str) -> None:
        client = self._remote_active_client()
        if client is None or not key:
            return
        try:
            client.send_ws_input([{"type": "key", "key": str(key)}])
        except Exception:  # noqa: BLE001
            pass

    @Slot(str)
    def sendRemoteText(self, text: str) -> None:
        client = self._remote_active_client()
        if client is None or not text:
            return
        try:
            client.send_ws_input([{"type": "text", "text": str(text)}])
        except Exception:  # noqa: BLE001
            pass

    # -- phone remote: screen-share retry / approval / files -----------

    @staticmethod
    def _remote_error_text(exc: Exception, host: str | None) -> str:
        try:
            from app.services.phone_remote_client import _describe_remote_error

            return _describe_remote_error(exc, host)
        except Exception:  # noqa: BLE001
            return str(exc)

    def _stop_remote_retry(self, *, clear_hint: bool = False) -> None:
        timer = getattr(self, "_remote_retry_timer", None)
        if timer is not None:
            timer.stop()
        self._remote_retry_busy = False
        if clear_hint:
            self._remote_need_screen_share = False
            self._remote_hint_text = ""

    def _on_remote_retry_done(self) -> None:
        self._remote_retry_busy = False
        self.remoteChanged.emit()

    def _retry_remote_session(self) -> None:
        """One non-blocking screen-share retry attempt (classic page logic)."""
        if self._remote_retry_busy or not self._remote_need_screen_share:
            return
        host = self._remote_host or self._phone_host
        if not host:
            return
        self._remote_retry_busy = True
        self.remoteChanged.emit()

        def work() -> None:
            result: dict[str, Any] | None = None
            try:
                from app.services.phone_remote_client import get_phone_remote_client

                client = self._remote_client or get_phone_remote_client(
                    on_frame=self._remote_on_frame_raw,
                    on_error=self._remote_on_error_raw,
                    on_session_end=self._remote_on_session_end_raw,
                )
                self._remote_client = client
                status = (
                    client.get_remote_status(host)
                    if hasattr(client, "get_remote_status")
                    else None
                )
                if isinstance(status, dict) and not status.get("screen_share", False):
                    self._remoteRetryDone.emit()
                    return
                pending_id = status.get("pendingRequest") if isinstance(status, dict) else None
                if pending_id:
                    result = {
                        "status": "pending",
                        "request_id": str(pending_id),
                        "expires_in": 60,
                    }
                else:
                    raw = client.start_session(host)
                    result = raw if isinstance(raw, dict) else {}
            except Exception:  # noqa: BLE001 - the timer keeps trying
                result = None
            self._remoteRetryDone.emit()
            if result is not None and self._remote_need_screen_share:
                self._remoteStart.emit(result)

        threading.Thread(target=work, name="maya-qml-remote-retry", daemon=True).start()

    @Slot()
    def retryRemoteSessionNow(self) -> None:
        if not self._remote_need_screen_share:
            return
        self._remote_status_text = "Checking the phone…"
        self.remoteChanged.emit()
        self._retry_remote_session()

    @Slot()
    def cancelRemoteRetry(self) -> None:
        self._stop_remote_retry(clear_hint=True)
        self._remote_status_text = (
            "Cancelled. Start the phone's screen share, then click Connect."
        )
        self._set_status("Phone screen share not started", "neutral")
        self.remoteChanged.emit()

    @Slot()
    def allowRemoteApproval(self) -> None:
        # Approval must happen on the phone; the laptop only polls.
        if not self._remote_approval_pending:
            return
        self.toast.emit("Phone-la Allow tap pannunga", "warn")

    @Slot()
    def denyRemoteApproval(self) -> None:
        if not self._remote_approval_pending:
            return
        self._remote_approval_timer.stop()
        self._remote_approval_pending = False
        self._remote_confirm_token = ""
        self._remote_status_text = "Session denied — click Connect to try again."
        self._set_status("Session denied", "warn")
        self.remoteChanged.emit()

    def _begin_remote_files(self) -> None:
        self._remote_files = []
        self._remote_files_error = ""
        self._remote_current_path = PHONE_DEFAULT_PATH
        self._remote_files_busy = False
        self._remote_upload_busy = False
        self.refreshRemoteFiles()

    def _clear_remote_files(self) -> None:
        self._remote_files = []
        self._remote_files_error = ""
        self._remote_current_path = ""
        self._remote_files_busy = False
        self._remote_upload_busy = False

    @Slot()
    def refreshRemoteFiles(self) -> None:
        if self._remote_files_busy:
            return
        client = self._remote_active_client()
        path = self._remote_current_path
        if client is None or not path:
            return
        self._remote_files_busy = True
        self._remote_files_error = ""
        self.remoteChanged.emit()
        host = self._remote_host or self._phone_host or None

        def work() -> None:
            try:
                raw = client.list_files(path)
                entries = raw.get("entries", []) if isinstance(raw, dict) else []
                self._remoteFilesDone.emit(entries if isinstance(entries, list) else [], "")
            except Exception as exc:  # noqa: BLE001
                self._remoteFilesDone.emit([], self._remote_error_text(exc, host))

        threading.Thread(target=work, name="maya-qml-remote-files", daemon=True).start()

    def _on_remote_files_done(self, entries: object, error: str) -> None:
        self._remote_files_busy = False
        if error:
            self._remote_files = []
            self._remote_files_error = str(error)
            message = f"File error: {error}"
            self._set_status(message, "error")
            self.toast.emit(message, "error")
        else:
            data = entries if isinstance(entries, list) else []
            self._remote_files = [dict(item) for item in data if isinstance(item, dict)]
            self._remote_files_error = ""
        self.remoteChanged.emit()

    @Slot(str)
    def openRemotePath(self, path: str) -> None:
        target = (path or "").strip()
        if not target:
            return
        self._remote_current_path = target
        self._remote_files = []
        self._remote_files_error = ""
        self.remoteChanged.emit()
        self.refreshRemoteFiles()

    @Slot()
    def remoteFileGoUp(self) -> None:
        current = (self._remote_current_path or "").rstrip("/") or "/"
        if not current or current in PHONE_FILE_ROOTS:
            return
        parent = posixpath.dirname(current) or "/"
        self.openRemotePath(parent)

    @Slot()
    def refreshRemoteFilesNow(self) -> None:
        if self._remote_current_path:
            self.refreshRemoteFiles()

    @Slot()
    def chooseRemoteUpload(self) -> None:
        from PySide6.QtWidgets import QFileDialog

        path, _selected = QFileDialog.getOpenFileName(None, "Select file to upload", "")
        if path:
            self.uploadRemoteFile(path)

    @Slot(str, result=bool)
    def uploadRemoteFile(self, local_path: str) -> bool:
        client = self._remote_active_client()
        remote = self._remote_current_path
        path = (local_path or "").strip()
        if client is None or not remote:
            self.toast.emit("Start a phone session first.", "warn")
            return False
        if not path or not Path(path).is_file():
            self.toast.emit("Choose a file to upload.", "warn")
            return False
        if self._remote_upload_busy:
            return False
        self._remote_upload_busy = True
        self.remoteChanged.emit()
        host = self._remote_host or self._phone_host or None

        def work() -> None:
            try:
                raw = client.upload_file(path, remote)
                size = int(raw.get("size", 0)) if isinstance(raw, dict) else 0
                self._remoteFileOpDone.emit(True, f"Uploaded: {size} bytes", True)
            except Exception as exc:  # noqa: BLE001
                message = f"Upload failed: {self._remote_error_text(exc, host)}"
                self._remoteFileOpDone.emit(False, message, False)

        threading.Thread(target=work, name="maya-qml-remote-upload", daemon=True).start()
        return True

    @Slot(str)
    def chooseRemoteDownload(self, remote_path: str) -> None:
        target = (remote_path or "").strip()
        if not target:
            return
        from PySide6.QtWidgets import QFileDialog

        local_name = Path(target).name or "download"
        local_path, _selected = QFileDialog.getSaveFileName(None, "Save file as", local_name)
        if local_path:
            self.downloadRemoteFile(target, local_path)

    @Slot(str, str, result=bool)
    def downloadRemoteFile(self, remote_path: str, local_path: str) -> bool:
        client = self._remote_active_client()
        target = (remote_path or "").strip()
        dest = (local_path or "").strip()
        if client is None:
            self.toast.emit("Start a phone session first.", "warn")
            return False
        if not target or not dest:
            return False
        host = self._remote_host or self._phone_host or None

        def work() -> None:
            try:
                client.download_file(target, dest)
                self._remoteFileOpDone.emit(True, f"Downloaded: {dest}", False)
            except Exception as exc:  # noqa: BLE001
                message = f"Download failed: {self._remote_error_text(exc, host)}"
                self._remoteFileOpDone.emit(False, message, False)

        threading.Thread(target=work, name="maya-qml-remote-download", daemon=True).start()
        return True

    def _on_remote_file_op_done(self, ok: bool, message: str, reload: bool) -> None:
        self._remote_upload_busy = False
        kind = "ok" if ok else "error"
        self._set_status(message, kind)
        self.toast.emit(message, kind)
        self.remoteChanged.emit()
        if ok and reload and self._remote_session_active:
            self.refreshRemoteFiles()

    # -- teacher ------------------------------------------------------

    teacherTopics = Property("QVariantList", lambda self: list(self._teacher_topics), constant=True)
    teacherLevels = Property("QVariantList", lambda self: list(self._teacher_levels), constant=True)
    teacherTopic = Property(str, lambda self: self._teacher_topic, notify=teacherChanged)
    teacherLevel = Property(str, lambda self: self._teacher_level, notify=teacherChanged)
    teacherLesson = Property(
        "QVariantMap", lambda self: dict(self._teacher_lesson), notify=teacherChanged
    )
    teacherBusy = Property(bool, lambda self: self._teacher_busy, notify=teacherChanged)
    teacherResult = Property(
        "QVariantMap", lambda self: dict(self._teacher_result), notify=teacherChanged
    )
    teacherProgress = Property(
        "QVariantMap", lambda self: dict(self._teacher_progress), notify=teacherChanged
    )

    @Slot()
    def refreshTeacherProgress(self) -> None:
        self._load_teacher_progress()
        self.teacherChanged.emit()

    @Slot(str, str, str)
    def generateLesson(self, topic: str, level: str, lesson_type: str = "mixed") -> None:
        if self._teacher_busy:
            return
        topic = topic if topic in self._teacher_topics else self._teacher_topic
        level = level if level in self._teacher_levels else self._teacher_level
        ltype = (lesson_type or "mixed").strip() or "mixed"
        self._teacher_topic = topic
        self._teacher_level = level
        self._teacher_lesson_type = ltype
        self._teacher_busy = True
        self._teacher_lesson = {}
        self._teacher_result = {}
        self.teacherChanged.emit()
        teacher = self._teacher

        def work() -> None:
            try:
                lesson = teacher.generate_lesson(topic, level, ltype)
            except Exception as exc:  # noqa: BLE001
                self._teacherLessonFailed.emit(str(exc))
                return
            self._teacherLessonDone.emit(lesson if isinstance(lesson, dict) else {})

        threading.Thread(target=work, name="maya-qml-teacher", daemon=True).start()

    def _on_teacher_lesson(self, lesson: object) -> None:
        self._teacher_busy = False
        self._teacher_lesson = dict(lesson) if isinstance(lesson, dict) else {}
        self._teacher_result = {}
        self._load_teacher_progress()
        self.teacherChanged.emit()

    def _on_teacher_failed(self, message: str) -> None:
        self._teacher_busy = False
        self.teacherChanged.emit()
        self.toast.emit(message or "Could not generate a lesson", "error")

    @Slot(str)
    def submitTeacherAnswer(self, answer: str) -> None:
        if not self._teacher_lesson:
            self.toast.emit("Generate a lesson first.", "warn")
            return
        try:
            result = self._teacher.check_answer(self._teacher_lesson, answer or "")
        except Exception as exc:  # noqa: BLE001
            self.toast.emit(f"Could not check answer: {exc}", "error")
            return
        self._teacher_result = dict(result) if isinstance(result, dict) else {}
        self._load_teacher_progress()
        self.teacherChanged.emit()

    @Slot()
    def resetTeacherProgress(self) -> None:
        try:
            self._teacher.reset_progress()
        except Exception as exc:  # noqa: BLE001
            self.toast.emit(f"Could not reset progress: {exc}", "error")
            return
        self._teacher_result = {}
        self._load_teacher_progress()
        self.teacherChanged.emit()
        self.toast.emit("Teacher progress reset", "info")

    # -- security -----------------------------------------------------

    pinSet = Property(bool, lambda self: self._pin_set, notify=securityChanged)
    sessionLocked = Property(bool, lambda self: self._session_locked, notify=securityChanged)
    securityAlerts = Property(
        "QVariantList",
        lambda self: [dict(item) for item in self._security_alerts],
        notify=securityChanged,
    )
    securityMessage = Property(str, lambda self: self._security_message, notify=securityChanged)
    securityMessageOk = Property(
        bool, lambda self: self._security_message_ok, notify=securityChanged
    )
    voiceprintEnrolled = Property(
        bool, lambda self: self._voiceprint_enrolled, notify=securityChanged
    )
    faceAvailable = Property(bool, lambda self: self._face_available, notify=securityChanged)
    voiceEnrollReady = Property(bool, lambda self: self._voice_enroll_ready, notify=securityChanged)
    voiceEnrollReason = Property(str, lambda self: self._voice_enroll_reason, notify=securityChanged)
    voiceEnrollSampleCount = Property(
        int, lambda self: len(self._voice_enroll_samples), notify=securityChanged
    )
    voiceEnrollNeeded = Property(int, lambda self: self._voice_enroll_needed, notify=securityChanged)
    voiceEnrollBusy = Property(bool, lambda self: self._voice_enroll_busy, notify=securityChanged)
    voiceEnrollText = Property(str, lambda self: self._voice_enroll_text, notify=securityChanged)

    def _security_locked(self) -> bool:
        try:
            return bool(self._security.session_locked())
        except Exception:  # noqa: BLE001
            return self._session_locked

    def _sync_security_flags(self, *, emit: bool = True) -> None:
        try:
            self._pin_set = bool(self._security.pin_is_set())
        except Exception:  # noqa: BLE001
            pass
        try:
            self._session_locked = bool(self._security.session_locked())
        except Exception:  # noqa: BLE001
            self._session_locked = False
        try:
            raw_alerts = self._security.alerts() or []
            alerts: list[dict[str, Any]] = []
            for alert in raw_alerts:
                if isinstance(alert, dict):
                    alerts.append(
                        {
                            "timestamp": str(alert.get("timestamp", "") or ""),
                            "detail": str(alert.get("detail", "") or ""),
                        }
                    )
                else:
                    alerts.append({"timestamp": "", "detail": str(alert)})
            self._security_alerts = alerts[-20:][::-1]
        except Exception:  # noqa: BLE001
            pass
        if emit:
            self.securityChanged.emit()

    def _set_security_message(self, text: str, ok: bool) -> None:
        self._security_message = str(text or "")
        self._security_message_ok = bool(ok)

    @staticmethod
    def _pin_success(message: str) -> bool:
        low = (message or "").lower()
        return low.startswith("pin set") or low.startswith("pin changed") or "now locked" in low

    @Slot()
    def refreshSecurity(self) -> None:
        self._sync_security_flags(emit=False)
        try:
            self._voiceprint_enrolled = bool(self._security.voiceprint_enrolled())
        except Exception:  # noqa: BLE001
            self._voiceprint_enrolled = False
        try:
            self._face_available = bool(self._security.face_available())
        except Exception:  # noqa: BLE001
            self._face_available = False
        try:
            ready = self._security.voice_enroll_ready()
            if isinstance(ready, dict):
                self._voice_enroll_ready = bool(ready.get("ready"))
                reasons = ready.get("reasons") or []
                self._voice_enroll_reason = "; ".join(str(reason) for reason in reasons)
            else:
                self._voice_enroll_ready = False
                self._voice_enroll_reason = ""
        except Exception as exc:  # noqa: BLE001
            self._voice_enroll_ready = False
            self._voice_enroll_reason = str(exc)
        self.securityChanged.emit()

    @Slot(str, str, result=bool)
    def setPin(self, new_pin: str, old_pin: str = "") -> bool:
        pin = (new_pin or "").strip()
        old = (old_pin or "").strip()
        try:
            message = str(self._security.set_pin(pin, old or None))
        except Exception as exc:  # noqa: BLE001
            message = str(exc) or "Could not set PIN"
        ok = self._pin_success(message)
        self._set_security_message(message, ok)
        self._sync_security_flags(emit=False)
        self.securityChanged.emit()
        self.toast.emit(message or ("PIN saved" if ok else "Could not set PIN"), "ok" if ok else "error")
        return ok

    @Slot(str, str, result=bool)
    def changePin(self, old_pin: str, new_pin: str) -> bool:
        return self.setPin(new_pin, old_pin)

    @Slot(str, result=bool)
    def unlockSession(self, pin: str) -> bool:
        entered = (pin or "").strip()
        if not entered:
            self._set_security_message("Enter your PIN.", False)
            self.securityChanged.emit()
            return False
        try:
            message = str(self._security.verify_pin(entered))
        except Exception as exc:  # noqa: BLE001
            message = str(exc) or "PIN check failed"
        ok = message.lower().startswith("unlocked")
        self._set_security_message(message, ok)
        self._sync_security_flags(emit=False)
        self.securityChanged.emit()
        if ok:
            self.toast.emit("Unlocked", "ok")
        return ok

    @Slot(result=bool)
    def unlockWithFace(self) -> bool:
        try:
            result = self._security.face_verify()
        except Exception as exc:  # noqa: BLE001
            result = {"ok": False, "error": str(exc)}
        data = result if isinstance(result, dict) else {}
        ok = bool(data.get("ok"))
        if ok:
            try:
                self._security.unlock("face")
            except Exception:  # noqa: BLE001
                pass
            self._set_security_message("Unlocked with Windows Hello.", True)
            self.toast.emit("Unlocked with Windows Hello", "ok")
        else:
            self._set_security_message(str(data.get("error") or "Windows Hello failed."), False)
        self._sync_security_flags(emit=False)
        self.securityChanged.emit()
        return ok

    @Slot(result=bool)
    def lockNow(self) -> bool:
        try:
            message = str(self._security.lock())
        except Exception as exc:  # noqa: BLE001
            message = str(exc) or "Could not lock"
        low = message.lower()
        ok = "locked" in low and "no pin" not in low
        self._set_security_message(message, ok)
        self._sync_security_flags(emit=False)
        self.securityChanged.emit()
        self.toast.emit(message, "ok" if ok else "warn")
        return ok

    @Slot()
    def openFaceSettings(self) -> None:
        try:
            result = self._security.open_face_settings()
        except Exception as exc:  # noqa: BLE001
            result = {"ok": False, "error": str(exc)}
        data = result if isinstance(result, dict) else {}
        if not data.get("ok"):
            self.toast.emit(str(data.get("error") or "Could not open Windows Hello settings"), "warn")

    @Slot()
    def resetVoiceprint(self) -> None:
        try:
            result = self._security.voice_reset()
        except Exception as exc:  # noqa: BLE001
            result = {"ok": False, "error": str(exc)}
        data = result if isinstance(result, dict) else {}
        if data.get("ok"):
            self._voiceprint_enrolled = False
            self._voice_enroll_samples = []
            self._voice_enroll_text = "Voiceprint reset."
            self.toast.emit("Voiceprint reset", "ok")
        else:
            self.toast.emit(str(data.get("error") or "Could not reset voiceprint"), "warn")
        self.securityChanged.emit()

    @Slot()
    def captureVoiceSample(self) -> None:
        if self._voice_enroll_busy:
            return
        security = self._security
        try:
            ready = security.voice_enroll_ready()
            if isinstance(ready, dict):
                ready_ok = bool(ready.get("ready"))
                reasons = "; ".join(str(reason) for reason in (ready.get("reasons") or []))
            else:
                ready_ok = False
                reasons = ""
        except Exception as exc:  # noqa: BLE001
            ready_ok = False
            reasons = str(exc)
        self._voice_enroll_ready = ready_ok
        self._voice_enroll_reason = reasons
        if not ready_ok:
            self._voice_enroll_text = f"Voiceprint not ready: {reasons or 'missing components'}"
            self.securityChanged.emit()
            self.toast.emit("Voiceprint is not ready on this machine", "warn")
            return
        step = len(self._voice_enroll_samples) + 1
        self._voice_enroll_text = f"Recording sample {step} of {self._voice_enroll_needed}…"
        self._voice_enroll_busy = True
        self.securityChanged.emit()

        def work() -> None:
            try:
                sample = security.voice_capture_sample(5)
            except Exception as exc:  # noqa: BLE001
                sample = {"ok": False, "error": str(exc)}
            self._voiceSampleDone.emit(sample if isinstance(sample, dict) else {"ok": False})

        threading.Thread(target=work, name="maya-qml-voice-sample", daemon=True).start()

    def _on_voice_sample(self, sample: object) -> None:
        self._voice_enroll_busy = False
        data = sample if isinstance(sample, dict) else {}
        if not data.get("ok"):
            self._voice_enroll_text = f"Capture failed: {data.get('error') or 'unknown error'}"
            self.securityChanged.emit()
            self.toast.emit("Could not record voice sample", "error")
            return
        transcript = str(data.get("text") or "").strip()
        self._voice_enroll_samples.append({"text": transcript, "vector": data.get("vector")})
        count = len(self._voice_enroll_samples)
        if count < self._voice_enroll_needed:
            self._voice_enroll_text = f"Sample {count} of {self._voice_enroll_needed} recorded. Click again."
            self.securityChanged.emit()
            return
        self._voice_enroll_text = "Enrolling voiceprint…"
        self.securityChanged.emit()
        transcripts = [str(item.get("text") or "") for item in self._voice_enroll_samples]
        vectors = [item.get("vector") for item in self._voice_enroll_samples]
        security = self._security
        self._voice_enroll_busy = True

        def work() -> None:
            try:
                result = security.voice_enroll(transcripts, vectors)
            except Exception as exc:  # noqa: BLE001
                result = {"ok": False, "error": str(exc)}
            self._voiceEnrolled.emit(result if isinstance(result, dict) else {"ok": False})

        threading.Thread(target=work, name="maya-qml-voice-enroll", daemon=True).start()

    def _on_voice_enrolled(self, result: object) -> None:
        self._voice_enroll_busy = False
        data = result if isinstance(result, dict) else {}
        if data.get("ok"):
            self._voice_enroll_samples = []
            self._voice_enroll_text = "Voiceprint enrolled."
            self._voiceprint_enrolled = True
            self.toast.emit("Voiceprint enrolled", "ok")
        else:
            self._voice_enroll_text = f"Enrollment failed: {data.get('error') or 'unknown error'}"
            self._voice_enroll_samples = []
            self.toast.emit("Voiceprint enrollment failed", "error")
        self.securityChanged.emit()

    # -- settings -----------------------------------------------------

    settingsData = Property(
        "QVariantMap", lambda self: dict(self._settings_data), notify=settingsChanged
    )
    settingsPath = Property(
        str,
        lambda self: str(getattr(self._repository, "path", "") or ""),
        constant=True,
    )
    windowStartWidth = Property(
        int,
        lambda self: int(self._settings_data.get("ui.window_width") or 1180),
        notify=settingsChanged,
    )
    windowStartHeight = Property(
        int,
        lambda self: int(self._settings_data.get("ui.window_height") or 760),
        notify=settingsChanged,
    )

    # -- profile photos (Maya DP + user DP) ----------------------------

    _AVATAR_KEYS = {"maya": "ui.avatar_path", "user": "ui.user_avatar_path"}
    _AVATAR_PREFIXES = {"maya": "maya_avatar", "user": "user_avatar"}

    def _custom_avatar_path(self, target: str = "maya") -> Path | None:
        key = self._AVATAR_KEYS.get(target, "ui.avatar_path")
        raw = self._settings_data.get(key)
        if not isinstance(raw, str) or not raw.strip():
            return None
        candidate = Path(raw.strip()).expanduser()
        try:
            return candidate if candidate.is_file() else None
        except OSError:
            return None

    def _avatar_dir(self) -> Path:
        return paths.data_root() / "avatar"

    @staticmethod
    def _remove_file(path: Path) -> None:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass

    def _remove_avatar_file(self, path: Path) -> None:
        """Only delete files inside our own avatar folder."""
        try:
            base = self._avatar_dir().resolve()
            candidate = path.resolve()
        except OSError:
            return
        if candidate.parent == base or base in candidate.parents:
            self._remove_file(candidate)

    def _prune_avatar_dir(self, target: str, keep: Path | None = None) -> None:
        prefix = self._AVATAR_PREFIXES.get(target, "maya_avatar")
        try:
            folder = self._avatar_dir()
            if not folder.is_dir():
                return
            keep_path = keep.resolve() if keep is not None else None
            for item in folder.glob(f"{prefix}_*.png"):
                if keep_path is not None and item.resolve() == keep_path:
                    continue
                self._remove_file(item)
        except OSError:
            pass

    @staticmethod
    def _file_url(target: Path) -> str:
        try:
            return QUrl.fromLocalFile(str(target)).toString()
        except Exception:  # noqa: BLE001 - never break the shell over a photo
            return ""

    def _avatar_source(self) -> str:
        target = self._custom_avatar_path("maya") or _default_avatar_path()
        return self._file_url(target)

    def _user_avatar_source(self) -> str:
        target = self._custom_avatar_path("user")
        return self._file_url(target) if target is not None else ""

    avatarSource = Property(str, lambda self: self._avatar_source(), notify=settingsChanged)
    avatarCustom = Property(
        bool, lambda self: self._custom_avatar_path("maya") is not None, notify=settingsChanged
    )
    userAvatarSource = Property(
        str, lambda self: self._user_avatar_source(), notify=settingsChanged
    )
    userAvatarCustom = Property(
        bool, lambda self: self._custom_avatar_path("user") is not None, notify=settingsChanged
    )

    def _avatar_crop_source(self) -> str:
        preview = self._avatar_crop_preview
        if self._avatar_crop_image.isNull() or preview is None or not preview.is_file():
            return ""
        return self._file_url(preview)

    avatarCropActive = Property(
        bool, lambda self: bool(self._avatar_crop_source()), notify=avatarCropChanged
    )
    avatarCropSource = Property(
        str, lambda self: self._avatar_crop_source(), notify=avatarCropChanged
    )
    avatarCropTarget = Property(
        str, lambda self: self._avatar_crop_target, notify=avatarCropChanged
    )

    @staticmethod
    def _read_image_auto(path: Path) -> QImage:
        reader = QImageReader(str(path))
        reader.setAutoTransform(True)
        return reader.read()

    def _clear_avatar_crop(self) -> None:
        preview = self._avatar_crop_preview
        had_crop = not self._avatar_crop_image.isNull() or preview is not None
        target_changed = self._avatar_crop_target != "maya"
        self._avatar_crop_image = QImage()
        self._avatar_crop_preview = None
        self._avatar_crop_target = "maya"
        if preview is not None:
            self._remove_file(preview)
        if had_crop or target_changed:
            self.avatarCropChanged.emit()

    def _save_avatar_image(self, face: QImage, target: str) -> bool:
        key = self._AVATAR_KEYS.get(target, "ui.avatar_path")
        prefix = self._AVATAR_PREFIXES.get(target, "maya_avatar")
        folder = self._avatar_dir()
        try:
            folder.mkdir(parents=True, exist_ok=True)
            saved_path = folder / f"{prefix}_{time.time_ns()}.png"
            saved = face.save(str(saved_path), "PNG")
        except OSError as exc:
            self.toast.emit(f"Could not save that photo: {exc}", "error")
            return False
        if not saved:
            self.toast.emit("Could not save that photo", "error")
            return False
        try:
            self._repository.update({key: str(saved_path)})
        except Exception as exc:  # noqa: BLE001 - show validation / IO errors
            self._remove_file(saved_path)
            self.toast.emit(str(exc) or "Could not save settings", "error")
            return False
        previous = self._settings_data.get(key)
        self._settings_data[key] = str(saved_path)
        if isinstance(previous, str) and previous.strip():
            self._remove_avatar_file(Path(previous.strip()).expanduser())
        self._prune_avatar_dir(target, keep=saved_path)
        self.settingsChanged.emit()
        self.toast.emit(
            "Your photo updated" if target == "user" else "Maya photo updated", "ok"
        )
        return True

    def _choose_avatar(self, target: str, title: str) -> None:
        from PySide6.QtWidgets import QFileDialog

        path, _selected = QFileDialog.getOpenFileName(
            None,
            title,
            "",
            "Images (*.png *.jpg *.jpeg *.webp *.bmp *.gif)",
        )
        if path:
            self._prepare_avatar_crop(path, target)

    @Slot()
    def chooseAvatar(self) -> None:
        self._choose_avatar("maya", "Choose Maya photo")

    @Slot()
    def chooseUserAvatar(self) -> None:
        self._choose_avatar("user", "Choose your photo")

    @Slot(str, result=bool)
    def prepareAvatarCrop(self, path: str) -> bool:
        return self._prepare_avatar_crop(path, "maya")

    @Slot(str, result=bool)
    def prepareUserAvatarCrop(self, path: str) -> bool:
        return self._prepare_avatar_crop(path, "user")

    def _prepare_avatar_crop(self, path: str, target: str) -> bool:
        text = (path or "").strip()
        if not text:
            self.toast.emit("No image selected", "warn")
            return False
        source = self._read_image_auto(Path(text))
        if source.isNull():
            self.toast.emit("Could not read that image", "error")
            return False
        max_side = 2048
        if max(source.width(), source.height()) > max_side:
            source = source.scaled(
                max_side,
                max_side,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        folder = self._avatar_dir()
        self._avatar_crop_serial += 1
        preview = folder / f"avatar_crop_preview_{self._avatar_crop_serial}.png"
        try:
            folder.mkdir(parents=True, exist_ok=True)
            saved = source.save(str(preview), "PNG")
        except OSError as exc:
            self.toast.emit(f"Could not prepare that image: {exc}", "error")
            return False
        if not saved:
            self._remove_file(preview)
            self.toast.emit("Could not prepare that image", "error")
            return False
        old_preview = self._avatar_crop_preview
        self._avatar_crop_image = source
        self._avatar_crop_preview = preview
        self._avatar_crop_target = target if target in self._AVATAR_KEYS else "maya"
        if old_preview is not None and old_preview != preview:
            self._remove_file(old_preview)
        self.avatarCropChanged.emit()
        return True

    @Slot(float, float, float, result=bool)
    def applyAvatarCrop(self, center_x: float, center_y: float, zoom: float) -> bool:
        source = self._avatar_crop_image
        if source.isNull():
            self.toast.emit("Choose a photo first", "warn")
            return False
        width = source.width()
        height = source.height()
        side_base = float(min(width, height))
        if side_base < 1:
            self.toast.emit("Could not prepare that image", "error")
            return False
        if not isfinite(center_x):
            center_x = 0.5
        if not isfinite(center_y):
            center_y = 0.5
        if not isfinite(zoom):
            zoom = 1.0
        zoom = max(1.0, min(8.0, float(zoom)))
        side = max(1, min(int(round(side_base / zoom)), min(width, height)))
        cx = max(0.0, min(1.0, float(center_x))) * width
        cy = max(0.0, min(1.0, float(center_y))) * height
        left = max(0, min(width - side, int(round(cx - side / 2.0))))
        top = max(0, min(height - side, int(round(cy - side / 2.0))))
        face = _circular_avatar(source.copy(left, top, side, side))
        if face.isNull():
            self.toast.emit("Could not prepare that image", "error")
            return False
        target = self._avatar_crop_target
        if not self._save_avatar_image(face, target):
            return False
        self._clear_avatar_crop()
        return True

    @Slot()
    def cancelAvatarCrop(self) -> None:
        self._clear_avatar_crop()

    def _apply_avatar_file(self, path: str, target: str) -> bool:
        """Direct upload (centre crop at zoom 1) used by tests/integrations."""
        text = (path or "").strip()
        if not text:
            self.toast.emit("No image selected", "warn")
            return False
        source = self._read_image_auto(Path(text))
        if source.isNull():
            self.toast.emit("Could not read that image", "error")
            return False
        face = _circular_avatar(source)
        if face.isNull():
            self.toast.emit("Could not prepare that image", "error")
            return False
        return self._save_avatar_image(face, target)

    @Slot(str, result=bool)
    def applyAvatarFile(self, path: str) -> bool:
        return self._apply_avatar_file(path, "maya")

    @Slot(str, result=bool)
    def applyUserAvatarFile(self, path: str) -> bool:
        return self._apply_avatar_file(path, "user")

    def _reset_avatar(self, target: str) -> None:
        key = self._AVATAR_KEYS.get(target, "ui.avatar_path")
        raw = self._settings_data.get(key)
        if not isinstance(raw, str) or not raw.strip():
            return
        try:
            self._repository.update({key: ""})
        except Exception as exc:  # noqa: BLE001 - show validation / IO errors
            self.toast.emit(str(exc) or "Could not save settings", "error")
            return
        self._settings_data[key] = ""
        self._remove_avatar_file(Path(raw.strip()).expanduser())
        self.settingsChanged.emit()
        self.toast.emit(
            "Your photo reset to default" if target == "user" else "Maya photo reset to default",
            "ok",
        )

    @Slot()
    def resetAvatar(self) -> None:
        self._reset_avatar("maya")

    @Slot()
    def resetUserAvatar(self) -> None:
        self._reset_avatar("user")

    # -- wallpaper choose-image-first flow + optional 16:9 crop ---------

    def _wallpaper_crop_source(self) -> str:
        preview = self._wallpaper_crop_preview
        if self._wallpaper_crop_image.isNull() or preview is None or not preview.is_file():
            return ""
        return self._file_url(preview)

    wallpaperCropActive = Property(
        bool, lambda self: bool(self._wallpaper_crop_source()), notify=wallpaperCropChanged
    )
    wallpaperCropSource = Property(
        str, lambda self: self._wallpaper_crop_source(), notify=wallpaperCropChanged
    )

    @Slot(str, result=bool)
    def prepareWallpaperCrop(self, path: str) -> bool:
        text = (path or "").strip()
        if not text:
            self.toast.emit("No image selected", "warn")
            return False
        source = self._read_image_auto(Path(text))
        if source.isNull():
            self.toast.emit("Could not read that image", "error")
            return False
        max_side = 2048
        if max(source.width(), source.height()) > max_side:
            source = source.scaled(
                max_side,
                max_side,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        folder = self._wallpaper_dir()
        self._wallpaper_crop_serial += 1
        preview = folder / f"wallpaper_crop_preview_{self._wallpaper_crop_serial}.png"
        try:
            folder.mkdir(parents=True, exist_ok=True)
            saved = source.save(str(preview), "PNG")
        except OSError as exc:
            self.toast.emit(f"Could not prepare that image: {exc}", "error")
            return False
        if not saved:
            self._remove_file(preview)
            self.toast.emit("Could not prepare that image", "error")
            return False
        old_preview = self._wallpaper_crop_preview
        self._wallpaper_crop_image = source
        self._wallpaper_crop_preview = preview
        if old_preview is not None and old_preview != preview:
            self._remove_file(old_preview)
        self.wallpaperCropChanged.emit()
        return True

    @Slot(float, float, float, result=bool)
    def applyWallpaperCrop(self, center_x: float, center_y: float, zoom: float) -> bool:
        source = self._wallpaper_crop_image
        if source.isNull():
            self.toast.emit("Choose an image first", "warn")
            return False
        width = source.width()
        height = source.height()
        if width < 1 or height < 1:
            self.toast.emit("Could not prepare that image", "error")
            return False
        aspect = 16.0 / 9.0
        if not isfinite(center_x):
            center_x = 0.5
        if not isfinite(center_y):
            center_y = 0.5
        if not isfinite(zoom):
            zoom = 1.0
        zoom = max(1.0, min(8.0, float(zoom)))
        base_w = min(float(width), float(height) * aspect)
        crop_w = max(1.0, base_w / zoom)
        crop_h = crop_w / aspect
        if crop_w > width:
            crop_w = float(width)
            crop_h = crop_w / aspect
        if crop_h > height:
            crop_h = float(height)
            crop_w = crop_h * aspect
        cw = max(1, min(width, int(round(crop_w))))
        ch = max(1, min(height, int(round(crop_h))))
        cx = max(0.0, min(1.0, float(center_x))) * width
        cy = max(0.0, min(1.0, float(center_y))) * height
        left = max(0, min(width - cw, int(round(cx - cw / 2.0))))
        top = max(0, min(height - ch, int(round(cy - ch / 2.0))))
        cropped = source.copy(left, top, cw, ch)
        if cropped.isNull():
            self.toast.emit("Could not crop that image", "error")
            return False
        result_image = cropped.scaled(
            1920,
            1080,
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        folder = self._wallpaper_dir()
        self._wallpaper_crop_serial += 1
        result_path = folder / f"wallpaper_crop_{self._wallpaper_crop_serial}_{time.time_ns()}.png"
        try:
            folder.mkdir(parents=True, exist_ok=True)
            saved = result_image.save(str(result_path), "PNG")
        except OSError as exc:
            self.toast.emit(f"Could not save that image: {exc}", "error")
            return False
        if not saved:
            self._remove_file(result_path)
            self.toast.emit("Could not save that image", "error")
            return False
        old_result = self._wallpaper_crop_result
        preview = self._wallpaper_crop_preview
        self._wallpaper_crop_result = result_path
        self._wallpaper_crop_image = QImage()
        self._wallpaper_crop_preview = None
        if old_result is not None and old_result != result_path:
            self._remove_file(old_result)
        if preview is not None:
            self._remove_file(preview)
        self.wallpaperCropChanged.emit()
        self.wallpaperCropSaved.emit(str(result_path))
        return True

    def _clear_wallpaper_crop(self, keep_result: bool = False) -> None:
        preview = self._wallpaper_crop_preview
        result = self._wallpaper_crop_result
        had_state = (not self._wallpaper_crop_image.isNull()) or preview is not None
        self._wallpaper_crop_image = QImage()
        self._wallpaper_crop_preview = None
        if preview is not None:
            self._remove_file(preview)
        if not keep_result:
            self._wallpaper_crop_result = None
            if result is not None:
                self._remove_file(result)
                had_state = True
        if had_state:
            self.wallpaperCropChanged.emit()

    @Slot()
    def cancelWallpaperCrop(self) -> None:
        """Close the crop dialog; keep any previously saved cropped draft."""
        self._clear_wallpaper_crop(keep_result=True)

    @Slot()
    def discardWallpaperCrop(self) -> None:
        """Forget the whole wallpaper draft, including cropped temp files."""
        self._clear_wallpaper_crop(keep_result=False)

    # -- per-page wallpapers -------------------------------------------

    def _wallpaper_dir(self) -> Path:
        return paths.data_root() / "wallpapers"

    @staticmethod
    def _wallpaper_target(target: str) -> str:
        return str(target or "").strip().lower()

    def _wallpaper_custom_path(self, target: str) -> Path | None:
        setting_key = WALLPAPER_SETTING_KEYS.get(self._wallpaper_target(target))
        if setting_key is None:
            return None
        raw = self._settings_data.get(setting_key)
        if not isinstance(raw, str) or not raw.strip():
            return None
        candidate = Path(raw.strip()).expanduser()
        try:
            return candidate if candidate.is_file() else None
        except OSError:
            return None

    def _wallpaper_source_for(self, target: str) -> str:
        target_path = self._wallpaper_custom_path(target)
        if target_path is None:
            return ""
        try:
            return QUrl.fromLocalFile(str(target_path)).toString()
        except Exception:  # noqa: BLE001 - never break the shell over an image
            return ""

    def _wallpaper_sources(self) -> dict[str, str]:
        return {key: self._wallpaper_source_for(key) for key in WALLPAPER_PAGE_KEYS}

    def _wallpaper_flags(self) -> dict[str, bool]:
        return {
            key: self._wallpaper_custom_path(key) is not None
            for key in WALLPAPER_PAGE_KEYS
        }

    wallpaperSources = Property(
        "QVariantMap", lambda self: self._wallpaper_sources(), notify=settingsChanged
    )
    wallpaperCustom = Property(
        "QVariantMap", lambda self: self._wallpaper_flags(), notify=settingsChanged
    )

    @Slot(str, result=str)
    def wallpaperSourceFor(self, target: str) -> str:
        return self._wallpaper_source_for(target)

    @Slot(str, result=bool)
    def wallpaperCustomFor(self, target: str) -> bool:
        return self._wallpaper_custom_path(target) is not None

    def _remove_wallpaper_file(self, path: Path) -> None:
        """Only delete files inside our own wallpapers folder."""
        try:
            base = self._wallpaper_dir().resolve()
            candidate = path.resolve()
        except OSError:
            return
        if candidate.parent == base or base in candidate.parents:
            self._remove_file(candidate)

    def _prune_wallpaper_files(self, target: str, keep: Path | None = None) -> None:
        try:
            folder = self._wallpaper_dir()
            if not folder.is_dir():
                return
            keep_path = keep.resolve() if keep is not None else None
            for item in folder.glob(f"{target}_*"):
                if keep_path is not None and item.resolve() == keep_path:
                    continue
                self._remove_file(item)
        except OSError:
            pass

    @staticmethod
    def _wallpaper_suffix(source: Path, format_name: str) -> tuple[str, bool]:
        """Return (extension, copy original bytes?)."""
        suffix = source.suffix.lower()
        if suffix in _WALLPAPER_SUFFIXES:
            return suffix, True
        mapped = _WALLPAPER_FORMAT_SUFFIXES.get(format_name.lower())
        if mapped is not None:
            return mapped, True
        return ".png", False

    @Slot(str, str, result=bool)
    def applyWallpaperFile(self, target: str, path: str) -> bool:
        """Validate + store a copy of an image for one page. Original untouched."""
        key = self._wallpaper_target(target)
        setting_key = WALLPAPER_SETTING_KEYS.get(key)
        if setting_key is None:
            self.toast.emit("Unknown wallpaper page", "warn")
            return False
        label = WALLPAPER_LABELS.get(key, key.title())
        text = (path or "").strip()
        if not text:
            self.toast.emit("No image selected", "warn")
            return False
        source = Path(text).expanduser()
        try:
            is_file = source.is_file()
        except OSError:
            is_file = False
        if not is_file:
            self.toast.emit("Could not read that image", "error")
            return False
        reader = QImageReader(str(source))
        reader.setAutoTransform(True)
        if not reader.canRead():
            self.toast.emit("Could not read that image", "error")
            return False
        image = reader.read()
        if image.isNull():
            self.toast.emit("Could not read that image", "error")
            return False
        format_name = bytes(reader.format()).decode("ascii", "ignore").lower()
        suffix, copy_original = self._wallpaper_suffix(source, format_name)
        folder = self._wallpaper_dir()
        target_path = folder / f"{key}_{time.time_ns()}{suffix}"
        try:
            folder.mkdir(parents=True, exist_ok=True)
            if copy_original:
                shutil.copyfile(source, target_path)
            elif not image.save(str(target_path), "PNG"):
                raise OSError("image save failed")
        except OSError as exc:
            self._remove_file(target_path)
            self.toast.emit(f"Could not save that image: {exc}", "error")
            return False
        try:
            self._repository.update({setting_key: str(target_path)})
        except Exception as exc:  # noqa: BLE001 - show validation / IO errors
            self._remove_file(target_path)
            self.toast.emit(str(exc) or "Could not save settings", "error")
            return False
        previous = self._settings_data.get(setting_key)
        self._settings_data[setting_key] = str(target_path)
        if isinstance(previous, str) and previous.strip():
            self._remove_wallpaper_file(Path(previous.strip()).expanduser())
        self._prune_wallpaper_files(key, keep=target_path)
        self.settingsChanged.emit()
        self.toast.emit(f"{label} wallpaper updated", "ok")
        return True

    @Slot(str, result=bool)
    def chooseWallpaper(self, target: str) -> bool:
        key = self._wallpaper_target(target)
        if key not in WALLPAPER_SETTING_KEYS:
            self.toast.emit("Unknown wallpaper page", "warn")
            return False
        from PySide6.QtWidgets import QFileDialog

        label = WALLPAPER_LABELS.get(key, key.title())
        path, _selected = QFileDialog.getOpenFileName(
            None,
            f"Choose {label} wallpaper",
            "",
            "Images (*.png *.jpg *.jpeg *.webp *.bmp *.gif)",
        )
        if path:
            return self.applyWallpaperFile(key, path)
        return False

    @Slot(str, result=bool)
    def resetWallpaper(self, target: str) -> bool:
        key = self._wallpaper_target(target)
        setting_key = WALLPAPER_SETTING_KEYS.get(key)
        if setting_key is None:
            self.toast.emit("Unknown wallpaper page", "warn")
            return False
        label = WALLPAPER_LABELS.get(key, key.title())
        previous = self._settings_data.get(setting_key)
        try:
            self._repository.update({setting_key: ""})
        except Exception as exc:  # noqa: BLE001 - show validation / IO errors
            self.toast.emit(str(exc) or "Could not save settings", "error")
            return False
        self._settings_data[setting_key] = ""
        if isinstance(previous, str) and previous.strip():
            self._remove_wallpaper_file(Path(previous.strip()).expanduser())
        self._prune_wallpaper_files(key)
        self.settingsChanged.emit()
        self.toast.emit(f"{label} wallpaper reset to default", "ok")
        return True

    @Slot(result=str)
    def pickWallpaperImage(self) -> str:
        """Open the image picker for the choose-image-first wallpaper flow."""
        from PySide6.QtWidgets import QFileDialog

        path, _selected = QFileDialog.getOpenFileName(
            None,
            "Choose wallpaper image",
            "",
            "Images (*.png *.jpg *.jpeg *.webp *.bmp *.gif)",
        )
        return str(path or "")

    @Slot("QVariantList", str, result=int)
    def applyWallpaperToPages(self, targets: object, path: str) -> int:
        """Apply one picked image to every selected page, copying per page."""
        keys: list[str] = []
        raw_targets = list(targets) if isinstance(targets, list | tuple) else []
        for target in raw_targets:
            key = self._wallpaper_target(str(target))
            if key in WALLPAPER_SETTING_KEYS and key not in keys:
                keys.append(key)
        if not keys:
            self.toast.emit("Select at least one page", "warn")
            return 0
        text = (path or "").strip()
        if not text:
            self.toast.emit("No image selected", "warn")
            return 0
        source = Path(text).expanduser()
        try:
            is_file = source.is_file()
        except OSError:
            is_file = False
        if not is_file:
            self.toast.emit("Could not read that image", "error")
            return 0
        reader = QImageReader(str(source))
        reader.setAutoTransform(True)
        if not reader.canRead():
            self.toast.emit("Could not read that image", "error")
            return 0
        image = reader.read()
        if image.isNull():
            self.toast.emit("Could not read that image", "error")
            return 0
        format_name = bytes(reader.format()).decode("ascii", "ignore").lower()
        suffix, copy_original = self._wallpaper_suffix(source, format_name)
        folder = self._wallpaper_dir()
        written: list[tuple[str, str, Path]] = []
        stamp = time.time_ns()
        try:
            folder.mkdir(parents=True, exist_ok=True)
            for index, key in enumerate(keys):
                target_path = folder / f"{key}_{stamp + index}{suffix}"
                if copy_original:
                    shutil.copyfile(source, target_path)
                elif not image.save(str(target_path), "PNG"):
                    raise OSError("image save failed")
                written.append((key, WALLPAPER_SETTING_KEYS[key], target_path))
        except OSError as exc:
            for _key, _setting_key, stored in written:
                self._remove_file(stored)
            self.toast.emit(f"Could not save that image: {exc}", "error")
            return 0
        updates = {setting_key: str(target_path) for _k, setting_key, target_path in written}
        try:
            self._repository.update(updates)
        except Exception as exc:  # noqa: BLE001 - show validation / IO errors
            for _key, _setting_key, stored in written:
                self._remove_file(stored)
            self.toast.emit(str(exc) or "Could not save settings", "error")
            return 0
        previous = {setting_key: self._settings_data.get(setting_key)
                    for _k, setting_key, _p in written}
        for _key, setting_key, target_path in written:
            self._settings_data[setting_key] = str(target_path)
        for key, setting_key, target_path in written:
            old = previous.get(setting_key)
            if isinstance(old, str) and old.strip():
                self._remove_wallpaper_file(Path(old.strip()).expanduser())
            self._prune_wallpaper_files(key, keep=target_path)
        self.settingsChanged.emit()
        if len(keys) == 1:
            label = WALLPAPER_LABELS.get(keys[0], keys[0].title())
            self.toast.emit(f"{label} wallpaper updated", "ok")
        else:
            self.toast.emit(f"Wallpaper applied to {len(keys)} pages", "ok")
        return len(keys)

    @Slot()
    def reloadSettings(self) -> None:
        self._settings_data = self._load_settings_map()
        self._theme.set_mode(str(self._settings_data.get("ui.theme", DEFAULT_MODE)))
        self.settingsChanged.emit()

    @Slot("QVariantMap", result=bool)
    def saveSettings(self, changes: object) -> bool:
        if not isinstance(changes, dict):
            return False
        cleaned: dict[str, Any] = {}
        for key, raw in changes.items():
            value = _plain_value(raw)
            if isinstance(value, float) and value.is_integer():
                value = int(value)
            cleaned[str(key)] = value
        if not cleaned:
            return True
        try:
            self._repository.update(cleaned)
        except Exception as exc:  # noqa: BLE001 - show validation / IO errors
            self.toast.emit(str(exc) or "Could not save settings", "error")
            return False
        theme_changed = "ui.theme" in cleaned
        for key in cleaned:
            try:
                self._settings_data[key] = _plain_value(self._repository.get(key, cleaned[key]))
            except Exception:  # noqa: BLE001
                self._settings_data[key] = cleaned[key]
        if theme_changed:
            self._theme.set_mode(str(self._settings_data.get("ui.theme", DEFAULT_MODE)))
        self.settingsChanged.emit()
        cloud_or_engine_changed = any(
            key.startswith("cloud.") or key.startswith("engine.") for key in cleaned
        )
        if cloud_or_engine_changed:
            if self._chat_cloud and not (self.cloudAvailable and self.cloudEnabled):
                self._chat_cloud = False
            self.chatChanged.emit()
        engine_connection_changed = any(
            key
            in {
                "engine.enabled",
                "engine.host",
                "engine.model",
                "engine.hardware",
                "engine.npu_model",
            }
            for key in cleaned
        )
        if engine_connection_changed:
            self.refreshEngineHealth()
        self.toast.emit("Settings saved", "ok")
        return True

    @Slot(str, result=bool)
    def saveCloudKey(self, key: str) -> bool:
        cleaned = (key or "").strip()
        if not cleaned:
            self.toast.emit("Enter a Gemini API key first", "warn")
            return False
        cloud = self._cloud
        if cloud is None or not hasattr(cloud, "save_api_key"):
            self.toast.emit("Cloud AI is not available", "error")
            return False
        try:
            result = cloud.save_api_key(cleaned)
        except Exception as exc:  # noqa: BLE001 - shown as a toast, never crash
            self.toast.emit(str(exc) or "Could not save the API key", "error")
            return False
        if not isinstance(result, dict) or not result.get("ok"):
            error = result.get("error") if isinstance(result, dict) else ""
            self.toast.emit(str(error) or "Could not save the API key", "error")
            return False
        if self._chat_cloud and not (self.cloudAvailable and self.cloudEnabled):
            self._chat_cloud = False
        self.chatChanged.emit()
        self.toast.emit("Gemini key saved to .env (value never shown)", "ok")
        return True

    @Slot()
    def dismissBanner(self) -> None:
        if not self._chat_banner and not self._chat_banner_kind:
            return
        self._chat_banner = ""
        self._chat_banner_kind = ""
        self.chatChanged.emit()

    @Slot(int, int)
    def saveWindowSize(self, width: int, height: int) -> None:
        try:
            w = max(800, min(3840, int(width)))
            h = max(600, min(2160, int(height)))
        except (TypeError, ValueError):
            return
        if (
            w == self._settings_data.get("ui.window_width")
            and h == self._settings_data.get("ui.window_height")
        ):
            return
        try:
            self._repository.update({"ui.window_width": w, "ui.window_height": h})
        except Exception:  # noqa: BLE001 - never block closing
            return
        self._settings_data["ui.window_width"] = w
        self._settings_data["ui.window_height"] = h
        self.settingsChanged.emit()


def _plain_value(value: Any) -> Any:
    """Convert YAML/Qt container values into plain Python types for QML."""
    if isinstance(value, Mapping):
        return {str(key): _plain_value(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_plain_value(item) for item in value]
    if isinstance(value, str | int | float | bool) or value is None:
        return value
    return str(value)

