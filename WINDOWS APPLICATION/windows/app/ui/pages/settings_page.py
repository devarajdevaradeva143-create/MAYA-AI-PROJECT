"""Settings page — mobile-style settings flow.

Every save goes through `SettingsRepository`: validate, timestamped backup,
ruamel round-trip write. The page never edits YAML itself.

The landing screen groups settings into rounded category boxes; each box only
holds rows from that category (title, subtitle, chevron). Tapping a row drills
into that setting's focused card with a Back button. Engine and connection
switches persist immediately; appearance and startup values are staged in the
sticky action bar until **Save changes** is pressed (or dropped with
**Discard**).
"""

from __future__ import annotations

import io
import json
import logging
import math
import socket
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import (
    QColor,
    QDesktopServices,
    QIcon,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
)
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from app.services import autostart_service
from app.services.bluetooth_remote_client import reset_bluetooth_client
from app.services.cloud_service import CloudAdapter
from app.services.engine_service import EngineAdapter
from app.services.p2p_service import get_p2p_service
from app.services.phone_remote_client import reset_phone_remote_client
from app.services.security_service import SecurityService
from app.services.server_service import lan_ip, shared_server_service
from app.services.wan_remote_client import reset_wan_client
from app.settings_repository import SettingsError, SettingsRepository
from app.ui.theme import MODES, SETTINGS_TILE_COLORS, ThemeManager
from app.ui.workers import HelloCheckWorker, ServerStartWorker

logger = logging.getLogger("maya.ui.settings")

# Pairing QR codes are single-use and expire server-side after 2 minutes.
# The UI hides them at the same point and never keeps an expired QR on screen.
QR_VISIBLE_SECONDS = 120
# Compact QR presentation: just the code inside a small fixed square.
QR_BOX_SIZE = 150
QR_IMAGE_SIZE = 132
QR_TOOLTIP = "Scan with the Maya phone app (Pairing → Scan QR). Valid ~2 min, single use."

# Settings landing list: (key, label, description shown as the row subtitle).
NAV_SECTIONS: tuple[tuple[str, str, str], ...] = (
    ("general", "General", "Appearance, startup and tray behaviour"),
    ("security", "Security", "PIN lock, Windows Hello, voiceprint and auto-lock"),
    ("engine", "AI Engine", "Lemonade local engine and Gemini cloud"),
    ("connections", "Connections", "Phone Remote, Bluetooth and Internet/WAN"),
    ("server", "Phone Server", "LAN pairing server, PIN and QR code"),
    ("p2p", "Internet P2P", "Direct remote link, tunnel and helper relay"),
)

# Per-section icon tile (glyph name, tile accent token).
_SECTION_STYLE: dict[str, tuple[str, str]] = {
    "general": ("sliders", "primary"),
    "security": ("shield", "success"),
    "engine": ("chip", "tertiary"),
    "connections": ("link", "secondary"),
    "server": ("server", "warning"),
    "p2p": ("globe", "primary"),
}

# Home page category boxes. Each box holds only rows from the same category.
# Row tuple: (row_id, label, description, section_key, card_key).
HomeRow = tuple[str, str, str, str, str]
# Group tuple: (group_id, title, hint, glyph, accent, rows).
HomeGroup = tuple[str, str, str, str, str, tuple[HomeRow, ...]]
SETTINGS_HOME_GROUPS: tuple[HomeGroup, ...] = (
    (
        "appearance",
        "Appearance",
        "Theme for the app",
        "palette",
        "primary",
        (
            (
                "theme",
                "Theme",
                "Dark, light or follow Windows",
                "general",
                "appearance",
            ),
        ),
    ),
    (
        "startup",
        "Startup & tray",
        "Tray, startup and Windows sign-in behaviour",
        "power",
        "primary",
        (
            (
                "close_to_tray",
                "Close to tray",
                "Keep Maya running in the notification area",
                "general",
                "startup",
            ),
            (
                "minimize_to_tray",
                "Minimize to tray",
                "Hide Maya from the taskbar when minimized",
                "general",
                "startup",
            ),
            (
                "start_minimized",
                "Start minimized",
                "Open Maya in the notification area at launch",
                "general",
                "startup",
            ),
            (
                "start_with_windows",
                "Start with Windows",
                "Launch Maya automatically when you sign in",
                "general",
                "startup",
            ),
        ),
    ),
    (
        "native_core",
        "Native core",
        "Python, Rust and C++ module health",
        "chip",
        "secondary",
        (
            (
                "native_status",
                "Native status",
                "Python, Rust and C++ modules at a glance",
                "general",
                "native_core",
            ),
            (
                "native_self_test",
                "Run self-test",
                "Check native modules and fallback health",
                "general",
                "native_core",
            ),
        ),
    ),
    (
        "security",
        "Security",
        "PIN lock, Windows Hello, voiceprint and auto-lock — all local.",
        "shield",
        "success",
        (
            (
                "security_pin",
                "App PIN lock",
                "Set, change or lock with a PIN",
                "security",
                "pin",
            ),
            (
                "security_hello",
                "Windows Hello",
                "Face or fingerprint verification",
                "security",
                "hello",
            ),
            (
                "security_voiceprint",
                "Voiceprint",
                "Enroll your spoken phrase locally",
                "security",
                "voiceprint",
            ),
            (
                "security_autolock",
                "Auto-lock",
                "Idle, session and voice re-check timers",
                "security",
                "autolock",
            ),
            (
                "security_activity",
                "Recent activity",
                "Local PIN attempts and security alerts",
                "security",
                "security_activity",
            ),
        ),
    ),
    (
        "engine",
        "AI Engine",
        "Choose Lemonade on this laptop or Gemini in the cloud.",
        "bolt",
        "tertiary",
        (
            (
                "engine_local",
                "Local engine — Lemonade",
                "On-device model, hardware and health",
                "engine",
                "engine_local",
            ),
            (
                "engine_cloud",
                "Cloud engine — Gemini",
                "API key and Gemini prompt",
                "engine",
                "engine_cloud",
            ),
        ),
    ),
    (
        "connections",
        "Connections",
        "Phone Remote, Bluetooth and Internet/WAN controls.",
        "link",
        "secondary",
        (
            (
                "connection_phone",
                "Phone Remote",
                "View and control a paired phone over LAN",
                "connections",
                "phone_remote",
            ),
            (
                "connection_bluetooth",
                "Bluetooth Remote",
                "Control the phone over Bluetooth",
                "connections",
                "bluetooth_remote",
            ),
            (
                "connection_wan",
                "Internet / WAN Remote",
                "Self-hosted relay URL and certificates",
                "connections",
                "wan_remote",
            ),
        ),
    ),
    (
        "server",
        "Phone Server",
        "LAN-only pairing server for the Maya phone app.",
        "server",
        "warning",
        (
            (
                "server_power",
                "Server start / stop",
                "Run the LAN phone server on port 8420",
                "server",
                "phone_server",
            ),
            (
                "server_pairing",
                "Pairing PIN & QR",
                "Pair the Maya phone app in seconds",
                "server",
                "phone_server",
            ),
            (
                "server_autostart",
                "Auto-start",
                "Launch the phone server whenever Maya starts",
                "server",
                "phone_server",
            ),
        ),
    ),
    (
        "p2p",
        "Internet P2P",
        "Direct WebRTC, loopback tunnel and helper relay.",
        "globe",
        "primary",
        (
            (
                "p2p_direct",
                "Direct connection",
                "WebRTC offer QR, answer and approvals",
                "p2p",
                "p2p_direct",
            ),
            (
                "p2p_tunnel",
                "Loopback tunnel & helper relay",
                "Local API tunnel and self-hosted helper",
                "p2p",
                "p2p_tunnel",
            ),
        ),
    ),
)
_HOME_GROUPS_BY_ID: dict[str, HomeGroup] = {
    group[0]: group for group in SETTINGS_HOME_GROUPS
}

# Small line icon shown on each home row (leading tinted tile).
_ROW_GLYPHS: dict[str, str] = {
    "theme": "palette",
    "close_to_tray": "power",
    "minimize_to_tray": "window",
    "start_minimized": "moon",
    "start_with_windows": "power",
    "native_status": "chip",
    "native_self_test": "bolt",
    "security_pin": "lock",
    "security_hello": "face",
    "security_voiceprint": "waveform",
    "security_autolock": "timer",
    "security_activity": "history",
    "engine_local": "chip",
    "engine_cloud": "cloud",
    "connection_phone": "phone",
    "connection_bluetooth": "bluetooth",
    "connection_wan": "globe",
    "server_power": "power",
    "server_pairing": "key",
    "server_autostart": "auto",
    "p2p_direct": "link",
    "p2p_tunnel": "tunnel",
}


def _contrast_on(hex_color: str) -> QColor:
    """Dark ink on bright tiles, white ink on deep tiles."""
    color = QColor(hex_color)
    luminance = 0.299 * color.red() + 0.587 * color.green() + 0.114 * color.blue()
    return QColor("#061426") if luminance > 165 else QColor("#FFFFFF")


def _glyph_icon(glyph: str, color: str, size: int = 18) -> QIcon:
    """Crisp painted line icon for QLineEdit actions (drop-down, search)."""
    scale = 2
    pixmap = QPixmap(size * scale, size * scale)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    _paint_glyph(
        painter,
        glyph,
        QRectF(0.0, 0.0, float(size * scale), float(size * scale)),
        QColor(color),
    )
    painter.end()
    pixmap.setDevicePixelRatio(float(scale))
    return QIcon(pixmap)


def _qr_pixmap_from_png(png_bytes: bytes) -> QPixmap:
    """Decode a PNG QR and scale it to the compact fixed QR box."""
    image = QImage()
    image.loadFromData(png_bytes, "PNG")
    return QPixmap.fromImage(image).scaled(
        QR_IMAGE_SIZE,
        QR_IMAGE_SIZE,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )


def _paint_glyph(painter: QPainter, glyph: str, rect: QRectF, color: QColor) -> None:
    """Draw a minimal line icon inside `rect` (normalised to a 24-unit box)."""
    painter.save()
    scale = min(rect.width(), rect.height()) / 24.0
    painter.translate(rect.center().x() - 12.0 * scale, rect.center().y() - 12.0 * scale)
    painter.scale(scale, scale)
    pen = QPen(color, 1.9)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)

    if glyph == "sliders":
        for y, knob_x in ((6.5, 9.0), (12.0, 15.0), (17.5, 7.0)):
            painter.drawLine(QPointF(3.5, y), QPointF(20.5, y))
            painter.setBrush(color)
            painter.drawEllipse(QPointF(knob_x, y), 2.2, 2.2)
            painter.setBrush(Qt.BrushStyle.NoBrush)
    elif glyph == "shield":
        path = QPainterPath()
        path.moveTo(12.0, 3.2)
        path.lineTo(19.5, 6.0)
        path.lineTo(19.5, 12.2)
        path.cubicTo(19.5, 16.8, 16.3, 19.8, 12.0, 21.2)
        path.cubicTo(7.7, 19.8, 4.5, 16.8, 4.5, 12.2)
        path.lineTo(4.5, 6.0)
        path.closeSubpath()
        painter.drawPath(path)
        painter.drawLine(QPointF(8.6, 12.2), QPointF(11.0, 14.7))
        painter.drawLine(QPointF(11.0, 14.7), QPointF(15.6, 9.6))
    elif glyph == "chip":
        painter.drawRoundedRect(QRectF(6.5, 6.5, 11.0, 11.0), 2.2, 2.2)
        painter.drawRoundedRect(QRectF(10.0, 10.0, 4.0, 4.0), 1.0, 1.0)
        for x in (9.5, 12.0, 14.5):
            painter.drawLine(QPointF(x, 3.5), QPointF(x, 6.5))
            painter.drawLine(QPointF(x, 17.5), QPointF(x, 20.5))
        for y in (9.5, 12.0, 14.5):
            painter.drawLine(QPointF(3.5, y), QPointF(6.5, y))
            painter.drawLine(QPointF(17.5, y), QPointF(20.5, y))
    elif glyph == "link":
        painter.drawRoundedRect(QRectF(3.5, 8.5, 9.0, 7.0), 3.5, 3.5)
        painter.drawRoundedRect(QRectF(11.5, 8.5, 9.0, 7.0), 3.5, 3.5)
        painter.drawLine(QPointF(9.0, 12.0), QPointF(15.0, 12.0))
    elif glyph == "server":
        painter.drawRoundedRect(QRectF(4.0, 4.5, 16.0, 6.2), 2.0, 2.0)
        painter.drawRoundedRect(QRectF(4.0, 13.3, 16.0, 6.2), 2.0, 2.0)
        painter.setBrush(color)
        painter.drawEllipse(QPointF(7.5, 7.6), 1.1, 1.1)
        painter.drawEllipse(QPointF(7.5, 16.4), 1.1, 1.1)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawLine(QPointF(11.0, 7.6), QPointF(17.0, 7.6))
        painter.drawLine(QPointF(11.0, 16.4), QPointF(17.0, 16.4))
    elif glyph == "globe":
        painter.drawEllipse(QPointF(12.0, 12.0), 8.5, 8.5)
        painter.drawLine(QPointF(3.5, 12.0), QPointF(20.5, 12.0))
        painter.drawEllipse(QPointF(12.0, 12.0), 3.8, 8.5)
    elif glyph == "palette":
        painter.drawEllipse(QRectF(3.2, 4.2, 17.6, 15.6))
        painter.setBrush(color)
        for x, y in ((8.2, 8.8), (12.0, 7.4), (15.4, 9.2), (7.0, 12.6)):
            painter.drawEllipse(QPointF(x, y), 1.15, 1.15)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QPointF(16.2, 15.0), 1.7, 1.7)
    elif glyph == "lock":
        painter.drawRoundedRect(QRectF(5.5, 10.5, 13.0, 9.5), 2.2, 2.2)
        shackle = QPainterPath()
        shackle.moveTo(8.5, 10.5)
        shackle.lineTo(8.5, 8.0)
        shackle.cubicTo(8.5, 4.0, 15.5, 4.0, 15.5, 8.0)
        shackle.lineTo(15.5, 10.5)
        painter.drawPath(shackle)
        painter.drawLine(QPointF(12.0, 14.2), QPointF(12.0, 16.6))
    elif glyph == "face":
        painter.drawRoundedRect(QRectF(4.0, 4.0, 16.0, 16.0), 5.0, 5.0)
        painter.setBrush(color)
        painter.drawEllipse(QPointF(9.2, 10.2), 1.1, 1.1)
        painter.drawEllipse(QPointF(14.8, 10.2), 1.1, 1.1)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        smile = QPainterPath()
        smile.moveTo(8.6, 14.4)
        smile.quadTo(12.0, 17.4, 15.4, 14.4)
        painter.drawPath(smile)
    elif glyph == "waveform":
        for x, top, bottom in (
            (5.5, 9.5, 14.5),
            (8.6, 6.5, 17.5),
            (11.7, 4.2, 19.8),
            (14.8, 7.5, 16.5),
            (17.9, 10.0, 14.0),
        ):
            painter.drawLine(QPointF(x, top), QPointF(x, bottom))
    elif glyph in {"timer", "history"}:
        painter.drawEllipse(QPointF(12.0, 12.6), 8.0, 8.0)
        painter.drawLine(QPointF(12.0, 8.2), QPointF(12.0, 12.6))
        painter.drawLine(QPointF(12.0, 12.6), QPointF(15.2, 14.4))
        painter.drawLine(QPointF(9.5, 3.2), QPointF(14.5, 3.2))
        painter.drawLine(QPointF(12.0, 3.2), QPointF(12.0, 4.6))
    elif glyph == "cloud":
        path = QPainterPath()
        path.moveTo(7.2, 18.0)
        path.cubicTo(3.6, 18.0, 2.8, 13.2, 6.4, 12.4)
        path.cubicTo(6.6, 8.2, 11.8, 6.6, 14.0, 9.8)
        path.cubicTo(17.8, 8.6, 21.0, 11.4, 19.4, 15.0)
        path.cubicTo(18.6, 17.2, 16.6, 18.0, 14.4, 18.0)
        path.closeSubpath()
        painter.drawPath(path)
    elif glyph == "phone":
        painter.drawRoundedRect(QRectF(7.0, 3.5, 10.0, 17.0), 2.4, 2.4)
        painter.drawLine(QPointF(10.5, 17.6), QPointF(13.5, 17.6))
    elif glyph == "bluetooth":
        painter.drawLine(QPointF(12.0, 3.2), QPointF(12.0, 20.8))
        painter.drawLine(QPointF(12.0, 3.2), QPointF(17.0, 7.6))
        painter.drawLine(QPointF(17.0, 7.6), QPointF(7.5, 15.6))
        painter.drawLine(QPointF(12.0, 20.8), QPointF(17.0, 16.4))
        painter.drawLine(QPointF(17.0, 16.4), QPointF(7.5, 8.4))
    elif glyph == "tunnel":
        painter.drawEllipse(QPointF(12.0, 12.0), 8.0, 8.0)
        painter.drawEllipse(QPointF(12.0, 12.0), 4.2, 4.2)
        painter.drawLine(QPointF(12.0, 12.0), QPointF(19.2, 4.8))
    elif glyph == "power":
        painter.drawArc(QRectF(4.2, 5.2, 15.6, 15.6), 55 * 16, 250 * 16)
        painter.drawLine(QPointF(12.0, 3.6), QPointF(12.0, 11.0))
    elif glyph == "auto":
        painter.drawEllipse(QPointF(12.0, 12.0), 8.0, 8.0)
        half = QPainterPath()
        half.moveTo(12.0, 4.0)
        half.arcTo(QRectF(4.0, 4.0, 16.0, 16.0), 90, -180)
        half.closeSubpath()
        painter.setBrush(color)
        painter.drawPath(half)
        painter.setBrush(Qt.BrushStyle.NoBrush)
    elif glyph == "sun":
        painter.drawEllipse(QPointF(12.0, 12.0), 4.2, 4.2)
        for angle in range(0, 360, 45):
            rad = math.radians(angle)
            painter.drawLine(
                QPointF(12.0 + 7.2 * math.cos(rad), 12.0 + 7.2 * math.sin(rad)),
                QPointF(12.0 + 9.8 * math.cos(rad), 12.0 + 9.8 * math.sin(rad)),
            )
    elif glyph == "moon":
        path = QPainterPath()
        path.moveTo(15.8, 4.0)
        path.cubicTo(10.0, 5.2, 6.2, 10.6, 8.2, 15.6)
        path.cubicTo(9.8, 19.4, 14.8, 20.6, 18.6, 18.2)
        path.cubicTo(14.0, 18.0, 11.0, 13.2, 12.6, 8.8)
        path.cubicTo(13.2, 6.8, 14.4, 5.0, 15.8, 4.0)
        path.closeSubpath()
        painter.drawPath(path)
    elif glyph == "search":
        painter.drawEllipse(QPointF(10.6, 10.6), 6.0, 6.0)
        painter.drawLine(QPointF(15.2, 15.2), QPointF(20.2, 20.2))
    elif glyph == "window":
        painter.drawRoundedRect(QRectF(3.6, 4.8, 16.8, 14.4), 2.6, 2.6)
        painter.drawLine(QPointF(3.8, 9.2), QPointF(20.2, 9.2))
        painter.setBrush(color)
        painter.drawEllipse(QPointF(6.8, 7.0), 0.85, 0.85)
        painter.setBrush(Qt.BrushStyle.NoBrush)
    elif glyph == "info":
        painter.drawEllipse(QPointF(12.0, 12.0), 8.2, 8.2)
        painter.setBrush(color)
        painter.drawEllipse(QPointF(12.0, 8.2), 1.1, 1.1)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawLine(QPointF(12.0, 11.2), QPointF(12.0, 16.2))
    elif glyph == "key":
        painter.drawEllipse(QPointF(8.2, 12.0), 3.6, 3.6)
        painter.drawLine(QPointF(11.8, 12.0), QPointF(20.0, 12.0))
        painter.drawLine(QPointF(17.0, 12.0), QPointF(17.0, 14.8))
        painter.drawLine(QPointF(19.6, 12.0), QPointF(19.6, 14.2))
    elif glyph == "bolt":
        polygon = QPolygonF(
            [
                QPointF(13.2, 3.2),
                QPointF(6.4, 13.0),
                QPointF(11.2, 13.0),
                QPointF(10.2, 20.8),
                QPointF(17.6, 10.6),
                QPointF(12.8, 10.6),
            ]
        )
        painter.drawPolygon(polygon)
    else:
        painter.drawEllipse(QPointF(12.0, 12.0), 7.5, 7.5)
        painter.setBrush(color)
        painter.drawEllipse(QPointF(12.0, 12.0), 2.0, 2.0)
    painter.restore()


class GlyphTile(QWidget):
    """Mobile-style rounded accent tile with a painted line icon."""

    def __init__(
        self,
        glyph: str,
        accent: str,
        size: int = 40,
        parent: QWidget | None = None,
        *,
        soft: bool = False,
    ) -> None:
        super().__init__(parent)
        self._glyph = glyph
        self._accent = accent
        self._soft = soft
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def set_glyph(self, glyph: str, accent: str | None = None) -> None:
        """Swap the painted icon (used when a section header reflects a category)."""
        self._glyph = glyph
        if accent is not None:
            self._accent = accent
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt signature
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(1.0, 1.0, self.width() - 2.0, self.height() - 2.0)
        radius = self.width() * 0.30
        if self._soft:
            fill = QColor(self._accent)
            fill.setAlpha(38)
            edge = QColor(self._accent)
            edge.setAlpha(92)
            painter.setPen(QPen(edge, 1.1))
            painter.setBrush(fill)
            painter.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), radius, radius)
            glyph_color = QColor(self._accent)
            inset = self.width() * 0.25
        else:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(self._accent))
            painter.drawRoundedRect(rect, radius, radius)
            highlight = QLinearGradient(rect.topLeft(), rect.bottomRight())
            highlight.setColorAt(0.0, QColor(255, 255, 255, 46))
            highlight.setColorAt(1.0, QColor(255, 255, 255, 0))
            painter.setBrush(highlight)
            painter.drawRoundedRect(rect, radius, radius)
            glyph_color = _contrast_on(self._accent)
            inset = self.width() * 0.24
        _paint_glyph(
            painter,
            self._glyph,
            rect.adjusted(inset, inset, -inset, -inset),
            glyph_color,
        )
        painter.end()


class RadioDot(QWidget):
    """Animated-style radio indicator for mobile choice rows."""

    def __init__(self, accent: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._accent = accent
        self._checked = False
        self.setFixedSize(22, 22)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def set_checked(self, checked: bool) -> None:
        checked = bool(checked)
        if checked != self._checked:
            self._checked = checked
            self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt signature
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        accent = QColor(self._accent)
        ring = accent if self._checked else QColor(140, 160, 185, 140)
        painter.setPen(QPen(ring, 2.0 if self._checked else 1.4))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QRectF(2.0, 2.0, 18.0, 18.0))
        if self._checked:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(accent)
            painter.drawEllipse(QRectF(6.5, 6.5, 9.0, 9.0))
        painter.end()


class _LayoutButton(QPushButton):
    """QPushButton whose size follows an embedded row layout, not its text."""

    def sizeHint(self) -> QSize:  # noqa: N802 - Qt signature
        hint = super().sizeHint()
        layout = self.layout()
        if layout is None:
            return hint
        row = layout.sizeHint()
        return QSize(max(hint.width(), row.width()), max(hint.height(), row.height()))

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - Qt signature
        layout = self.layout()
        if layout is None:
            return super().minimumSizeHint()
        return layout.minimumSize()


class _ChoiceRow(_LayoutButton):
    """Illustrated single-choice card (mobile OptionPicker row)."""

    def __init__(
        self,
        value: str,
        title: str,
        description: str,
        glyph: str,
        accent: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.value = value
        self.setObjectName("settingsChoiceRow")
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName(title)
        self.setMinimumHeight(64)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(12)
        layout.addWidget(GlyphTile(glyph, accent, 38))

        text_layout = QVBoxLayout()
        text_layout.setSpacing(2)
        label = QLabel(title)
        label.setObjectName("settingsChoiceTitle")
        hint = QLabel(description)
        hint.setObjectName("settingsChoiceHint")
        hint.setWordWrap(True)
        for widget in (label, hint):
            widget.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        text_layout.addWidget(label)
        text_layout.addWidget(hint)
        layout.addLayout(text_layout, 1)

        self._dot = RadioDot(accent)
        layout.addWidget(self._dot, 0, Qt.AlignmentFlag.AlignVCenter)
        self.toggled.connect(self._dot.set_checked)

    def set_checked_silent(self, checked: bool) -> None:
        self.blockSignals(True)
        self.setChecked(bool(checked))
        self.blockSignals(False)
        self._dot.set_checked(bool(checked))


def _flag(value: Any, default: bool = True) -> bool:
    """Read a boolean setting, even when the YAML holds a quoted string."""
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return bool(value)
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"true", "yes", "on", "1"}:
            return True
        if lowered in {"false", "no", "off", "0"}:
            return False
    return default


def _infer_status_state(text: str) -> str:
    """Pick a status tone from a status line without changing its wording."""
    lowered = text.lower()
    if any(token in lowered for token in ("error", "offline", "failed")):
        return "error"
    if any(
        token in lowered
        for token in (
            "status: off",
            "not downloaded",
            "not saved",
            "no api key",
            "starting",
            "stopping",
            "switching",
            "waiting",
            "disabled",
            "enter a key",
        )
    ):
        return "warn"
    if lowered.startswith(("status: ready", "status: on", "status: running", "status: enabled")):
        return "ok"
    if any(
        token in lowered
        for token in (
            "saved",
            "connected",
            "offer ready",
            "listening",
            "approved",
            "denied",
            "status: ok",
        )
    ):
        return "ok"
    return "neutral"


class _StatusLabel(QLabel):
    """A status line whose colour follows the `state` QSS property.

    `setText` keeps its ordinary QLabel behaviour and infers a tone from the
    words; `set_status` is available when an explicit tone is clearer.
    """

    def __init__(self, text: str = "", state: str = "neutral", parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self._state = ""
        self.setObjectName("settingsStatusLine")
        self.setWordWrap(True)
        self._apply_state(state if text == "" else _infer_status_state(text))

    def _apply_state(self, state: str) -> None:
        if state == self._state:
            return
        self._state = state
        self.setProperty("state", state)
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

    def set_status(self, text: str, state: str = "neutral") -> None:
        QLabel.setText(self, text)
        self._apply_state(state)

    def setText(self, text: str) -> None:  # noqa: N802 - Qt signature
        QLabel.setText(self, text)
        self._apply_state(_infer_status_state(text))


def _card(
    title: str,
    hint: str = "",
    *,
    glyph: str = "",
    accent: str = "primary",
) -> tuple[QFrame, QVBoxLayout]:
    frame = QFrame()
    frame.setObjectName("settingsCard")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(18, 14, 18, 16)
    layout.setSpacing(11)

    header = QHBoxLayout()
    header.setSpacing(12)
    if glyph:
        header.addWidget(
            GlyphTile(glyph, SETTINGS_TILE_COLORS.get(accent, accent), 38),
            0,
            Qt.AlignmentFlag.AlignTop,
        )
    text_layout = QVBoxLayout()
    text_layout.setSpacing(2)
    heading = QLabel(title)
    heading.setObjectName("settingsCardTitle")
    text_layout.addWidget(heading)
    if hint:
        note = QLabel(hint)
        note.setObjectName("settingsCardHint")
        note.setWordWrap(True)
        text_layout.addWidget(note)
    header.addLayout(text_layout, 1)
    layout.addLayout(header)
    layout.addWidget(_divider())
    return frame, layout


def _divider() -> QFrame:
    line = QFrame()
    line.setObjectName("settingsDivider")
    line.setFrameShape(QFrame.Shape.NoFrame)
    line.setFixedHeight(1)
    return line


def _nav_divider(left: int = 14, right: int = 14) -> QWidget:
    """Inset hairline between two rows of a category box."""
    host = QWidget()
    host.setFixedHeight(1)
    host.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
    row = QHBoxLayout(host)
    row.setContentsMargins(left, 0, right, 0)
    row.setSpacing(0)
    line = QFrame()
    line.setObjectName("settingsNavDivider")
    line.setFrameShape(QFrame.Shape.NoFrame)
    line.setFixedHeight(1)
    row.addWidget(line)
    return host


def _card_search_text(card: QFrame) -> str:
    """All human-readable text inside a settings card, for settings search."""
    parts: list[str] = []
    for label in card.findChildren(QLabel):
        parts.append(label.text())
    for button in card.findChildren(QPushButton):
        if button.objectName() in {"switchOn", "switchOff"}:
            continue
        parts.append(button.text())
    for line in card.findChildren(QLineEdit):
        parts.append(line.placeholderText())
    for edit in card.findChildren(QPlainTextEdit):
        parts.append(edit.placeholderText())
    for combo in card.findChildren(QComboBox):
        parts.append(combo.currentText())
    return " ".join(parts).lower()


class SettingsPage(QWidget):
    """Mobile-style settings flow; emits `theme_changed` after a successful save."""

    theme_changed = Signal(str)
    settings_saved = Signal(dict)

    # Engine probes run off the UI thread and report back through these.
    _engine_health = Signal(bool, str, str, str)  # ok, model, error, device
    _engine_fix_done = Signal(bool)  # engine started?
    _engine_switch_done = Signal(bool, str)  # ok, message
    _p2p_helper_done = Signal(bool, str)  # ok, message
    _native_test_done = Signal(dict)  # native self-test result

    def __init__(
        self,
        repository: SettingsRepository,
        theme: ThemeManager | None = None,
        *,
        server_factory: Callable[[], Any] | None = None,
        cloud: Any | None = None,
        engine: Any | None = None,
        security: SecurityService | None = None,
        probe_engine: bool = True,
    ) -> None:
        super().__init__()
        self._repository = repository
        self._theme = theme
        self._cloud = cloud or CloudAdapter()
        self._server_factory = server_factory or shared_server_service
        self._engine = engine
        self._security = security or SecurityService()
        self._probe_engine = probe_engine
        self._engine_health_running = False
        self._server_start_worker: ServerStartWorker | None = None
        self._hello_worker: HelloCheckWorker | None = None
        self._loading = True
        self._saved_changes: dict[str, Any] = {}
        self._sections: dict[str, QWidget] = {}
        self._section_layouts: dict[str, QVBoxLayout] = {}
        self._section_meta: dict[str, tuple[str, str]] = {}
        self._section_cards: dict[str, list[QFrame]] = {}
        self._section_headers: dict[str, tuple[GlyphTile, QLabel, QLabel]] = {}
        self._card_keys: dict[tuple[str, str], QFrame] = {}
        self._nav_buttons: dict[str, _LayoutButton] = {}
        self._nav_groups: dict[str, QFrame] = {}
        self._nav_group_rows: dict[str, list[str]] = {}
        self._nav_row_dividers: dict[str, QWidget] = {}
        self._nav_row_group: dict[str, str] = {}
        self._nav_values: dict[str, QLabel] = {}
        self._row_targets: dict[str, tuple[str, str, str]] = {}
        self._row_text: dict[str, str] = {}
        self._theme_choice_rows: dict[str, _ChoiceRow] = {}
        self._current_section = "general"
        self._current_row: str | None = None
        self._current_card_key: str | None = None
        self._search_active = False
        self._native_test_running = False
        self._native_rows: dict[str, dict[str, QWidget]] = {}
        self._native_badges: dict[str, _StatusLabel] = {}
        self._native_versions: dict[str, QLabel] = {}

        self._server_qr_timer = QTimer(self)
        self._server_qr_timer.setSingleShot(True)
        self._server_qr_timer.timeout.connect(self._expire_server_qr)
        self._p2p_qr_timer = QTimer(self)
        self._p2p_qr_timer.setSingleShot(True)
        self._p2p_qr_timer.timeout.connect(self._expire_p2p_qr)
        self._engine_health.connect(self._apply_engine_health)
        self._engine_fix_done.connect(self._apply_engine_fix_done)
        self._engine_switch_done.connect(self._apply_engine_switch_done)
        self._p2p_helper_done.connect(self._on_p2p_helper_done)
        self._native_test_done.connect(self._apply_native_test)

        self.setObjectName("settingsPage")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 16, 24, 18)
        root.setSpacing(0)

        # Single column that fills the available page width.
        self._column = QWidget()
        self._column.setObjectName("settingsColumn")
        self._column.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred
        )
        column_layout = QVBoxLayout(self._column)
        column_layout.setContentsMargins(0, 0, 0, 0)
        column_layout.setSpacing(14)
        self._index_view = self._build_index_view()
        self._detail_view = self._build_detail_view()
        column_layout.addWidget(self._index_view, 1)
        column_layout.addWidget(self._detail_view, 1)
        column_layout.addWidget(self._build_footer())
        root.addWidget(self._column, 1)

        # Build order is the on-screen section order in the scroll area.
        self._build_appearance()
        self._build_startup()
        self._build_native_core()
        self._build_security()
        self._build_engines()
        self._build_phone_remote()
        self._build_bluetooth_remote()
        self._build_wan_remote()
        self._build_server()
        self._build_p2p()
        self._scroll_layout.addStretch(1)
        self._load()
        self._refresh_security_state()
        self._apply_search("")

    # -- layout scaffolding -------------------------------------------

    @property
    def current_section(self) -> str:
        return self._current_section

    @property
    def current_row(self) -> str | None:
        return self._current_row

    def _make_nav_row(
        self,
        row_id: str,
        label: str,
        description: str,
        section_key: str,
        card_key: str,
        group_id: str,
    ) -> _LayoutButton:
        """One clickable row inside a category box."""
        button = _LayoutButton()
        button.setObjectName("settingsNavButton")
        button.setCheckable(True)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setToolTip(description)
        button.setAccessibleName(label)
        button.setFixedHeight(64)
        button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        row = QHBoxLayout(button)
        row.setContentsMargins(10, 6, 10, 6)
        row.setSpacing(12)

        accent_token = _HOME_GROUPS_BY_ID[group_id][4]
        tile_color = SETTINGS_TILE_COLORS.get(accent_token, accent_token)
        row.addWidget(
            GlyphTile(_ROW_GLYPHS.get(row_id, "sliders"), tile_color, 34, soft=True),
            0,
            Qt.AlignmentFlag.AlignVCenter,
        )

        text_layout = QVBoxLayout()
        text_layout.setContentsMargins(0, 0, 0, 0)
        text_layout.setSpacing(2)
        title = QLabel(label)
        title.setObjectName("settingsNavTitle")
        subtitle = QLabel(description)
        subtitle.setObjectName("settingsNavSubtitle")
        for widget in (title, subtitle):
            widget.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        text_layout.addWidget(title)
        text_layout.addWidget(subtitle)
        row.addLayout(text_layout, 1)

        value = QLabel("")
        value.setObjectName("settingsNavValue")
        value.setAlignment(Qt.AlignmentFlag.AlignCenter)
        value.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        value.hide()
        self._nav_values[row_id] = value
        row.addWidget(value, 0, Qt.AlignmentFlag.AlignVCenter)

        chevron = QLabel("›")
        chevron.setObjectName("settingsNavChevron")
        chevron.setAlignment(Qt.AlignmentFlag.AlignCenter)
        chevron.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        row.addWidget(chevron, 0, Qt.AlignmentFlag.AlignVCenter)

        self._row_targets[row_id] = (section_key, card_key, group_id)
        self._nav_row_group[row_id] = group_id
        group_title = _HOME_GROUPS_BY_ID[group_id][1]
        self._row_text[row_id] = f"{group_title} {label} {description}".lower()
        button.clicked.connect(
            lambda _checked=False, target=row_id: self._open_setting(target)
        )
        return button

    def _build_index_view(self) -> QWidget:
        """Settings home: search plus one rounded box per category."""
        view = QWidget()
        view.setObjectName("settingsIndexView")
        layout = QVBoxLayout(view)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        self._search_input = QLineEdit()
        self._search_input.setObjectName("settingsSearch")
        self._search_input.setPlaceholderText("Search settings…")
        self._search_input.setClearButtonEnabled(True)
        self._search_input.setAccessibleName("Search settings")
        search_icon = _glyph_icon("search", "#8296B2", 18)
        self._search_input.addAction(
            search_icon, QLineEdit.ActionPosition.LeadingPosition
        )
        self._search_input.setFixedHeight(46)
        self._search_input.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
        )
        self._search_input.textChanged.connect(self._apply_search)
        layout.addWidget(self._search_input)

        nav_list = QWidget()
        nav_list.setObjectName("settingsNavList")
        list_layout = QVBoxLayout(nav_list)
        list_layout.setContentsMargins(0, 0, 8, 10)
        list_layout.setSpacing(14)

        for group_id, title, _hint, glyph, accent, rows in SETTINGS_HOME_GROUPS:
            box = QFrame()
            box.setObjectName("settingsNavGroup")
            box.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            box_layout = QVBoxLayout(box)
            box_layout.setContentsMargins(8, 8, 8, 8)
            box_layout.setSpacing(0)

            header = QHBoxLayout()
            header.setContentsMargins(8, 2, 8, 6)
            header.setSpacing(10)
            header.addWidget(
                GlyphTile(glyph, SETTINGS_TILE_COLORS.get(accent, accent), 30),
                0,
                Qt.AlignmentFlag.AlignVCenter,
            )
            heading = QLabel(title)
            heading.setObjectName("settingsNavGroupTitle")
            header.addWidget(heading, 1)
            box_layout.addLayout(header)
            box_layout.addWidget(_nav_divider(10, 10))

            self._nav_group_rows[group_id] = []
            for position, (row_id, label, description, section_key, card_key) in enumerate(rows):
                if position > 0:
                    divider = _nav_divider(12, 12)
                    box_layout.addWidget(divider)
                    self._nav_row_dividers[row_id] = divider
                button = self._make_nav_row(
                    row_id, label, description, section_key, card_key, group_id
                )
                box_layout.addWidget(button)
                self._nav_buttons[row_id] = button
                self._nav_group_rows[group_id].append(row_id)
            self._nav_groups[group_id] = box
            list_layout.addWidget(box)
        list_layout.addStretch(1)

        # Long lists scroll on short windows instead of squeezing boxes.
        self._nav_scroll = QScrollArea()
        self._nav_scroll.setObjectName("settingsNavScroll")
        self._nav_scroll.setWidgetResizable(True)
        self._nav_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._nav_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._nav_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self._nav_scroll.setWidget(nav_list)
        layout.addWidget(self._nav_scroll, 1)

        self._no_results = QLabel("No settings match your search.")
        self._no_results.setObjectName("settingsNavEmpty")
        self._no_results.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._no_results.setWordWrap(True)
        self._no_results.hide()
        layout.addWidget(self._no_results)
        return view

    def _build_detail_view(self) -> QWidget:
        """One setting section at a time, with a mobile-style Back button."""
        view = QWidget()
        view.setObjectName("settingsDetailView")
        layout = QVBoxLayout(view)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(10)
        self._back_button = QPushButton("‹  Settings")
        self._back_button.setObjectName("settingsBackButton")
        self._back_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._back_button.setAccessibleName("Back to Settings")
        self._back_button.setToolTip("Back to settings list")
        self._back_button.clicked.connect(lambda _checked=False: self._go_back())
        top.addWidget(self._back_button)
        top.addStretch(1)
        layout.addLayout(top)

        self._scroll = QScrollArea()
        self._scroll.setObjectName("settingsScroll")
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

        content = QWidget()
        content.setObjectName("settingsSectionPage")
        self._scroll_layout = QVBoxLayout(content)
        self._scroll_layout.setContentsMargins(0, 0, 10, 4)
        self._scroll_layout.setSpacing(20)
        self._layout = self._scroll_layout  # kept for older page helpers

        self._scroll.setWidget(content)
        layout.addWidget(self._scroll, 1)
        view.hide()
        return view

    def _build_footer(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("settingsActionBar")
        row = QHBoxLayout(bar)
        row.setContentsMargins(14, 10, 14, 10)
        row.setSpacing(10)

        self._status = QLabel("")
        self._status.setObjectName("formStatus")
        self._status.setWordWrap(True)

        self._dirty_chip = QLabel("Unsaved changes")
        self._dirty_chip.setObjectName("settingsDirtyChip")
        self._dirty_chip.hide()

        self._backups_button = self._make_button("Open backups folder")
        self._backups_button.clicked.connect(self._open_backups)
        self._discard_button = self._make_button("Discard")
        self._discard_button.setToolTip("Discard staged changes")
        self._discard_button.setEnabled(False)
        self._discard_button.clicked.connect(self.discard_changes)
        self._save_button = self._make_button("Save changes", primary=True)
        self._save_button.clicked.connect(self.save)

        row.addWidget(self._status, 1)
        row.addWidget(self._dirty_chip, 0, Qt.AlignmentFlag.AlignVCenter)
        row.addWidget(self._backups_button)
        row.addWidget(self._discard_button)
        row.addWidget(self._save_button)
        return bar

    def _section_layout(self, key: str, title: str, hint: str) -> QVBoxLayout:
        existing = self._section_layouts.get(key)
        if existing is not None:
            return existing
        section = QWidget()
        section.setObjectName("settingsSectionPage")
        layout = QVBoxLayout(section)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        glyph, accent = _SECTION_STYLE.get(key, ("sliders", "primary"))
        header = QHBoxLayout()
        header.setSpacing(12)
        tile = GlyphTile(glyph, SETTINGS_TILE_COLORS.get(accent, accent), 44)
        header.addWidget(tile, 0, Qt.AlignmentFlag.AlignTop)
        text_layout = QVBoxLayout()
        text_layout.setSpacing(2)
        heading = QLabel(title)
        heading.setObjectName("settingsSectionTitle")
        note = QLabel(hint)
        note.setObjectName("settingsSectionHint")
        note.setWordWrap(True)
        text_layout.addWidget(heading)
        text_layout.addWidget(note)
        header.addLayout(text_layout, 1)
        layout.addLayout(header)

        self._scroll_layout.addWidget(section)
        self._sections[key] = section
        self._section_layouts[key] = layout
        self._section_meta[key] = (title, hint)
        self._section_cards[key] = []
        self._section_headers[key] = (tile, heading, note)
        return layout

    def _add_card(
        self, section_key: str, card: QFrame, *, key: str | None = None
    ) -> None:
        layout = self._section_layouts.get(section_key)
        if layout is not None:
            layout.addWidget(card)
        self._section_cards.setdefault(section_key, []).append(card)
        if key:
            self._card_keys[(section_key, key)] = card

    @staticmethod
    def _make_button(
        text: str, *, primary: bool = False, danger: bool = False
    ) -> QPushButton:
        button = QPushButton(text)
        if danger:
            name = "settingsDangerButton"
        elif primary:
            name = "settingsPrimaryButton"
        else:
            name = "settingsButton"
        button.setObjectName(name)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        return button

    def _toggle_row(
        self, title: str, hint: str, checked: bool
    ) -> tuple[QWidget, QPushButton]:
        row = QWidget()
        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(0, 2, 0, 2)
        row_layout.setSpacing(14)

        text_layout = QVBoxLayout()
        text_layout.setSpacing(2)
        title_label = QLabel(title)
        title_label.setObjectName("settingsRowTitle")
        title_label.setWordWrap(True)
        text_layout.addWidget(title_label)
        if hint:
            hint_label = QLabel(hint)
            hint_label.setObjectName("settingsRowHint")
            hint_label.setWordWrap(True)
            text_layout.addWidget(hint_label)
        row_layout.addLayout(text_layout, 1)

        switch = self._make_switch(checked)
        switch.setAccessibleName(title)
        row_layout.addWidget(switch, 0, Qt.AlignmentFlag.AlignVCenter)
        return row, switch

    def _add_toggle_row(
        self, layout: QVBoxLayout, title: str, hint: str, checked: bool
    ) -> QPushButton:
        row, switch = self._toggle_row(title, hint, checked)
        layout.addWidget(row)
        return switch

    def _field_label(self, text: str, width: int = 132) -> QLabel:
        label = QLabel(text)
        label.setObjectName("settingsRowTitle")
        label.setMinimumWidth(width)
        return label

    def _reset_search_visibility(self) -> None:
        """Restore every category box, row and detail card."""
        for box in self._nav_groups.values():
            box.setVisible(True)
        for row_ids in self._nav_group_rows.values():
            for row_id in row_ids:
                button = self._nav_buttons.get(row_id)
                if button is not None:
                    button.setEnabled(True)
                    button.setVisible(True)
                divider = self._nav_row_dividers.get(row_id)
                if divider is not None:
                    divider.setVisible(True)
        for cards in self._section_cards.values():
            for card in cards:
                card.setVisible(True)
        self._nav_scroll.setVisible(True)
        self._no_results.hide()

    def _clear_search(self) -> None:
        if self._search_input.text():
            self._search_input.blockSignals(True)
            self._search_input.clear()
            self._search_input.blockSignals(False)
        self._search_active = False
        self._reset_search_visibility()

    def _set_section_header(self, key: str, group_id: str | None = None) -> None:
        """Point the detail header at the opened category or full section."""
        header = self._section_headers.get(key)
        if header is None:
            return
        tile, heading, note = header
        if group_id is not None and group_id in _HOME_GROUPS_BY_ID:
            _gid, title, hint, glyph, accent, _rows = _HOME_GROUPS_BY_ID[group_id]
        else:
            title, hint = self._section_meta.get(key, ("", ""))
            glyph, accent = _SECTION_STYLE.get(key, ("sliders", "primary"))
        heading.setText(title)
        note.setText(hint)
        tile.set_glyph(glyph, SETTINGS_TILE_COLORS.get(accent, accent))

    def _show_index(self) -> None:
        """Back to the mobile-style settings list."""
        for button in self._nav_buttons.values():
            button.blockSignals(True)
            button.setChecked(False)
            button.blockSignals(False)
        for section in self._sections.values():
            section.hide()
        self._detail_view.hide()
        self._index_view.show()
        self._scroll.verticalScrollBar().setValue(0)
        self._current_row = None
        self._current_card_key = None
        self._refresh_row_values()

    def _go_back(self) -> None:
        self._clear_search()
        self._show_index()

    def _select_section(self, key: str, *, scroll: bool = True) -> None:
        """Open a whole section (all its cards); kept for direct deep links."""
        if key not in self._sections:
            return
        self._clear_search()
        self._current_section = key
        self._current_row = None
        self._current_card_key = None
        for button in self._nav_buttons.values():
            button.blockSignals(True)
            button.setChecked(False)
            button.blockSignals(False)
        self._show_section(key)
        if scroll:
            self._scroll_to_section(key)

    def _open_setting(self, row_id: str) -> None:
        """Open the detail page for one row inside a category box."""
        target = self._row_targets.get(row_id)
        if target is None:
            return
        section_key, card_key, group_id = target
        if section_key not in self._sections:
            return
        self._clear_search()
        self._current_section = section_key
        self._current_row = row_id
        self._current_card_key = card_key
        for button_id, button in self._nav_buttons.items():
            button.blockSignals(True)
            button.setChecked(button_id == row_id)
            button.blockSignals(False)
        self._show_section(section_key, card_key=card_key, group_id=group_id)
        self._scroll_to_section(section_key)

    def _show_section(
        self, key: str, *, card_key: str | None = None, group_id: str | None = None
    ) -> None:
        """One section (or one focused card) in the detail view."""
        target = self._card_keys.get((key, card_key)) if card_key else None
        show_all = card_key is None or target is None
        self._set_section_header(key, group_id)
        for section_key, section in self._sections.items():
            section.setVisible(section_key == key)
        for card in self._section_cards.get(key, []):
            card.setVisible(show_all or card is target)
        self._index_view.hide()
        self._detail_view.show()

    def _scroll_to_section(self, key: str) -> None:
        if key not in self._sections:
            return
        self._scroll.verticalScrollBar().setValue(0)

    def _visible_sections(self) -> list[str]:
        """Sections represented by the currently visible home rows."""
        visible_sections = {
            self._row_targets[row_id][0]
            for row_id, button in self._nav_buttons.items()
            if not button.isHidden() and button.isEnabled()
        }
        return [key for key in self._sections if key in visible_sections]

    def _apply_search(self, text: str = "") -> None:
        query = " ".join(str(text).lower().split())
        if not query:
            self._search_active = False
            self._reset_search_visibility()
            return

        if self._detail_view.isVisible():
            self._show_index()
        self._search_active = True
        card_texts = {
            key: _card_search_text(card) for key, card in self._card_keys.items()
        }
        any_visible = False
        for group_id, box in self._nav_groups.items():
            visible_in_group = 0
            for row_id in self._nav_group_rows.get(group_id, []):
                section_key, card_key, _gid = self._row_targets[row_id]
                haystack = (
                    f"{self._row_text.get(row_id, '')} "
                    f"{card_texts.get((section_key, card_key), '')}"
                )
                match = query in " ".join(haystack.split())
                button = self._nav_buttons[row_id]
                button.setVisible(match)
                button.setEnabled(match)
                divider = self._nav_row_dividers.get(row_id)
                if divider is not None:
                    divider.setVisible(match and visible_in_group > 0)
                if match:
                    visible_in_group += 1
            box.setVisible(visible_in_group > 0)
            any_visible = any_visible or visible_in_group > 0

        self._nav_scroll.setVisible(any_visible)
        self._no_results.setVisible(not any_visible)
        if any_visible:
            self._nav_scroll.verticalScrollBar().setValue(0)
        else:
            self._no_results.setText(
                f'No settings match "{str(text).strip()}". Try a different keyword.'
            )

    def _row_value_specs(self) -> dict[str, tuple[str, str]]:
        """Current value shown at the right of each home row: (text, tone)."""
        specs: dict[str, tuple[str, str]] = {}

        def on_off(checked: bool) -> tuple[str, str]:
            return ("On", "on") if checked else ("Off", "off")

        theme_combo = getattr(self, "_theme_combo", None)
        if theme_combo is not None:
            specs["theme"] = (theme_combo.currentText(), "neutral")

        for row_id, attr in (
            ("close_to_tray", "_close_to_tray"),
            ("minimize_to_tray", "_minimize_to_tray"),
            ("start_minimized", "_start_minimized"),
            ("start_with_windows", "_autostart"),
            ("engine_local", "_engine_enable"),
            ("engine_cloud", "_cloud_enable"),
            ("connection_phone", "_phone_remote_enable"),
            ("connection_bluetooth", "_bluetooth_remote_enable"),
            ("connection_wan", "_wan_remote_enable"),
            ("server_autostart", "_server_auto"),
            ("p2p_direct", "_p2p_enable"),
        ):
            widget = getattr(self, attr, None)
            if widget is not None:
                specs[row_id] = on_off(bool(widget.isChecked()))

        watchdog = [
            widget
            for widget in (
                getattr(self, "_watchdog_idle", None),
                getattr(self, "_watchdog_session", None),
                getattr(self, "_watchdog_voice", None),
            )
            if widget is not None
        ]
        if watchdog:
            specs["security_autolock"] = (
                ("On", "on") if any(w.value() > 0 for w in watchdog) else ("Off", "off")
            )

        security = getattr(self, "_security", None)
        if security is not None:
            try:
                pin_set = bool(security.pin_is_set())
            except Exception:  # noqa: BLE001 - status chip must never block home
                pin_set = False
            specs["security_pin"] = on_off(pin_set)
            try:
                voice = security.voice_status()
                enrolled = (
                    bool(voice.get("enrolled")) if isinstance(voice, dict) else False
                )
                specs["security_voiceprint"] = (
                    ("Enrolled", "on") if enrolled else ("Not set", "off")
                )
            except Exception:  # noqa: BLE001 - optional biometrics status
                pass

        server_status = getattr(self, "_server_status", None)
        if server_status is not None:
            server_text = server_status.text().lower()
            if "running" in server_text:
                specs["server_power"] = ("Running", "on")
            elif "starting" in server_text:
                specs["server_power"] = ("Starting", "neutral")
            elif "stopping" in server_text:
                specs["server_power"] = ("Stopping", "neutral")
            else:
                specs["server_power"] = ("Stopped", "off")

        p2p_status = getattr(self, "_p2p_status", None)
        if p2p_status is not None:
            listening = "tunnel 127.0.0.1" in p2p_status.text().lower()
            specs["p2p_tunnel"] = ("Listening", "on") if listening else ("Off", "off")
        return specs

    def _refresh_row_values(self) -> None:
        """Keep the home-row chips (On/Off, theme name…) in sync."""
        if not self._nav_values:
            return
        specs = self._row_value_specs()
        for row_id, label in self._nav_values.items():
            text, tone = specs.get(row_id, ("", "neutral"))
            label.setText(text)
            if label.property("state") != tone:
                label.setProperty("state", tone)
                label.style().unpolish(label)
                label.style().polish(label)
            label.setVisible(bool(text))

    def _update_dirty_state(self) -> None:
        if self._loading:
            return
        dirty = self._changes() != self._saved_changes
        self._dirty_chip.setVisible(dirty)
        self._discard_button.setEnabled(dirty)
        save_button = getattr(self, "_save_button", None)
        if save_button is not None:
            save_button.setEnabled(dirty)
        self._refresh_row_values()

    # -- sections -----------------------------------------------------

    def _build_appearance(self) -> None:
        self._section_layout(
            "general",
            "General",
            "Theme, startup and tray behaviour.",
        )
        card, layout = _card(
            "Appearance",
            "Pick a theme or follow Windows. Theme applies after you save.",
            glyph="palette",
            accent="primary",
        )

        self._theme_combo = QComboBox(self)
        self._theme_combo.setMinimumWidth(220)
        for label, mode in (("Dark", "dark"), ("Light", "light"), ("System", "system")):
            self._theme_combo.addItem(label, mode)
        self._theme_combo.currentIndexChanged.connect(self._update_dirty_state)
        self._theme_combo.currentIndexChanged.connect(self._sync_theme_choices)
        self._theme_combo.hide()

        choices = QWidget()
        choices_layout = QVBoxLayout(choices)
        choices_layout.setContentsMargins(0, 0, 0, 0)
        choices_layout.setSpacing(8)
        accent = SETTINGS_TILE_COLORS["primary"]
        for mode, label, description, glyph in (
            ("system", "System", "Follow Windows' light or dark setting", "auto"),
            ("light", "Light", "Bright surfaces with dark text", "sun"),
            ("dark", "Dark", "Dim surfaces, easy on the eyes at night", "moon"),
        ):
            choice = _ChoiceRow(mode, label, description, glyph, accent)
            choice.clicked.connect(
                lambda _checked=False, value=mode: self.set_theme_choice(value)
            )
            self._theme_choice_rows[mode] = choice
            choices_layout.addWidget(choice)
        layout.addWidget(choices)
        layout.addWidget(self._theme_combo)

        self._add_card("general", card, key="appearance")

    def _sync_theme_choices(self, *_args: Any) -> None:
        mode = str(self._theme_combo.currentData() or "system")
        for key, row in self._theme_choice_rows.items():
            row.set_checked_silent(key == mode)

    def _build_startup(self) -> None:
        card, layout = _card(
            "Startup & background",
            "Saved with Save changes. The Windows startup entry applies immediately.",
            glyph="power",
            accent="primary",
        )

        self._close_to_tray = self._add_toggle_row(
            layout,
            "Close to tray",
            "Closing the window keeps Maya running in the notification area.",
            False,
        )
        self._minimize_to_tray = self._add_toggle_row(
            layout,
            "Minimize to tray",
            "Minimizing hides Maya from the taskbar instead of collapsing it there.",
            False,
        )
        self._start_minimized = self._add_toggle_row(
            layout,
            "Start minimized",
            "Open Maya in the notification area when the app launches.",
            False,
        )
        self._autostart = self._add_toggle_row(
            layout,
            "Start with Windows",
            "Launch Maya automatically when you sign in.",
            autostart_service.is_autostart_enabled(),
        )
        for switch in (
            self._close_to_tray,
            self._minimize_to_tray,
            self._start_minimized,
        ):
            switch.toggled.connect(self._update_dirty_state)
        self._autostart.toggled.connect(self._on_autostart_toggled)

        self._add_card("general", card, key="startup")

    def _on_autostart_toggled(self, checked: bool) -> None:
        ok = autostart_service.enable_autostart() if checked else autostart_service.disable_autostart()
        actual = autostart_service.is_autostart_enabled()
        self._autostart.blockSignals(True)
        self._autostart.setChecked(actual)
        self._autostart.blockSignals(False)
        self._paint_switch(self._autostart, actual)
        if not ok:
            self._autostart.setToolTip("Could not update the Windows startup entry.")
        self._refresh_row_values()

    # -- hybrid native core ------------------------------------------
    def _build_native_core(self) -> None:
        card, layout = _card(
            "Hybrid native core",
            "Python runs the interface and services. Rust secures local PIN "
            "hashing and C++ speeds up microphone audio. If a module is missing, "
            "Python takes over automatically.",
            glyph="chip",
            accent="secondary",
        )

        rows = QWidget()
        rows_layout = QVBoxLayout(rows)
        rows_layout.setContentsMargins(0, 0, 0, 0)
        rows_layout.setSpacing(8)
        specs = (
            (
                "python",
                "Python",
                "Interface, AI orchestration and phone server",
                "auto",
                "primary",
            ),
            (
                "rust",
                "Rust core",
                "Persistent sidecar for PBKDF2-SHA256 PIN hashing and hash helpers",
                "shield",
                "success",
            ),
            (
                "cpp",
                "C++ audio core",
                "Native microphone DSP: anti-alias filter, resample, high-pass, normalise",
                "waveform",
                "warning",
            ),
        )
        for key, title, hint, glyph, accent in specs:
            row = QFrame()
            row.setObjectName("settingsNativeRow")
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(12, 10, 12, 10)
            row_layout.setSpacing(12)
            row_layout.addWidget(
                GlyphTile(glyph, SETTINGS_TILE_COLORS.get(accent, accent), 38),
                0,
                Qt.AlignmentFlag.AlignVCenter,
            )

            text_layout = QVBoxLayout()
            text_layout.setSpacing(2)
            title_label = QLabel(title)
            title_label.setObjectName("settingsRowTitle")
            hint_label = QLabel(hint)
            hint_label.setObjectName("settingsRowHint")
            hint_label.setWordWrap(True)
            text_layout.addWidget(title_label)
            text_layout.addWidget(hint_label)
            row_layout.addLayout(text_layout, 1)

            status_layout = QVBoxLayout()
            status_layout.setSpacing(3)
            badge = _StatusLabel("Checking…")
            badge.setObjectName("settingsNativeBadge")
            badge.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            version = QLabel("")
            version.setObjectName("settingsRowHint")
            version.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            status_layout.addWidget(badge)
            status_layout.addWidget(version)
            row_layout.addLayout(status_layout)

            rows_layout.addWidget(row)
            self._native_rows[key] = {
                "row": row,
                "title": title_label,
                "hint": hint_label,
            }
            self._native_badges[key] = badge
            self._native_versions[key] = version
        layout.addWidget(rows)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        self._native_test_btn = self._make_button("Run self-test", primary=True)
        self._native_test_btn.clicked.connect(self._on_native_self_test)
        actions.addWidget(self._native_test_btn)
        self._native_refresh_btn = self._make_button("Refresh")
        self._native_refresh_btn.setToolTip("Reload the native modules and refresh status")
        self._native_refresh_btn.clicked.connect(self._on_native_refresh)
        actions.addWidget(self._native_refresh_btn)
        actions.addStretch(1)
        layout.addLayout(actions)

        self._native_msg = _StatusLabel("")
        layout.addWidget(self._native_msg)
        self._add_card("general", card, key="native_core")
        self._refresh_native_status()

    def _refresh_native_status(self) -> None:
        try:
            from custom.tools import native_bridge

            status = native_bridge.native_status()
        except Exception as exc:  # noqa: BLE001 - the card must never crash settings
            for key, badge in self._native_badges.items():
                badge.set_status("Unavailable", "warn")
                self._native_versions[key].setText("")
            self._native_msg.set_status(f"Native status unavailable: {exc}", "warn")
            return

        disabled = bool(status.get("disabled"))
        for key in ("python", "rust", "cpp"):
            info = status.get(key) or {}
            badge = self._native_badges[key]
            version_label = self._native_versions[key]
            active = bool(info.get("available")) and bool(info.get("active"))
            version = str(info.get("version") or "")
            detail = str(info.get("detail") or "")
            badge.setToolTip(detail)
            if key == "python":
                badge.set_status("Active", "ok")
                version_label.setText(version or "built-in")
            elif active:
                badge.set_status("Active", "ok")
                version_label.setText(f"v{version}" if version else "loaded")
            elif disabled:
                badge.set_status("Disabled", "warn")
                version_label.setText("disabled")
            else:
                badge.set_status("Python fallback", "warn")
                lowered = detail.lower()
                if "not built" in lowered or "not found" in lowered:
                    version_label.setText("not built")
                elif version:
                    version_label.setText(f"v{version} (error)")
                else:
                    version_label.setText("fallback")
            if info.get("path"):
                version_label.setToolTip(str(info.get("path")))

        rust_active = bool((status.get("rust") or {}).get("active"))
        cpp_active = bool((status.get("cpp") or {}).get("active"))
        active_count = int(rust_active) + int(cpp_active)
        if disabled:
            self._native_msg.set_status(
                "Native modules are disabled — Python fallback is active.", "warn"
            )
        elif active_count == 2:
            self._native_msg.set_status(
                "All native modules loaded — hybrid mode is active.", "ok"
            )
        elif active_count == 1:
            missing = "C++ audio core" if rust_active else "Rust core"
            self._native_msg.set_status(
                f"Partial hybrid mode — {missing} is using the Python fallback.", "warn"
            )
        else:
            self._native_msg.set_status(
                "Native modules are not built — Python fallback is active.", "warn"
            )

    def _on_native_refresh(self) -> None:
        try:
            from custom.tools import native_bridge

            native_bridge.reset_native()
        except Exception as exc:  # noqa: BLE001 - status card must not crash
            logger.debug("Native reset failed: %s", exc)
        self._refresh_native_status()

    def _on_native_self_test(self) -> None:
        if self._native_test_running:
            return
        self._native_test_running = True
        self._native_test_btn.setEnabled(False)
        self._native_msg.set_status("Running native self-test…", "neutral")

        def work() -> None:
            try:
                from custom.tools import native_bridge

                result = native_bridge.run_self_test()
            except Exception as exc:  # noqa: BLE001 - surfaced in the card
                result = {
                    "ok": False,
                    "summary": f"Native self-test could not run: {exc}",
                }
            self._native_test_done.emit(result)

        threading.Thread(target=work, name="maya-native-selftest", daemon=True).start()

    def _apply_native_test(self, result: dict[str, Any]) -> None:
        self._native_test_running = False
        self._native_test_btn.setEnabled(True)
        self._refresh_native_status()
        summary = str(result.get("summary") or "")
        ok = bool(result.get("ok"))
        rust = result.get("rust") or {}
        cpp = result.get("cpp") or {}
        all_passed = bool(rust.get("passed")) and bool(cpp.get("passed"))
        if not ok:
            state = "error"
        elif all_passed:
            state = "ok"
        else:
            state = "warn"
        if not summary:
            summary = "Native self-test passed." if ok else "Native self-test failed."
        self._native_msg.set_status(summary, state)

    # -- security -----------------------------------------------------
    def _build_security(self) -> None:
        self._section_layout(
            "security",
            "Security",
            "PIN lock, Windows Hello, voiceprint and auto-lock — all local.",
        )

        # -- App PIN lock ------------------------------------------------
        pin_card, pin_layout = _card(
            "App PIN lock",
            "The PIN is stored only as a salted PBKDF2 hash in the local security "
            "store — never in settings.yaml and never in the cloud.",
            glyph="lock",
            accent="success",
        )
        self._pin_status = _StatusLabel("Status: —")
        pin_layout.addWidget(self._pin_status)

        pin_row = QHBoxLayout()
        pin_row.setSpacing(8)
        pin_row.addWidget(self._field_label("New PIN", 90))
        self._security_pin_input = QLineEdit()
        self._security_pin_input.setEchoMode(QLineEdit.EchoMode.Password)
        self._security_pin_input.setMaxLength(12)
        self._security_pin_input.setPlaceholderText("4+ digits")
        self._security_pin_input.setAccessibleName("New app PIN")
        self._security_pin_input.returnPressed.connect(self._on_security_pin_save)
        pin_row.addWidget(self._security_pin_input, 1)
        pin_row.addWidget(self._field_label("Confirm", 80))
        self._security_pin_confirm = QLineEdit()
        self._security_pin_confirm.setEchoMode(QLineEdit.EchoMode.Password)
        self._security_pin_confirm.setMaxLength(12)
        self._security_pin_confirm.setPlaceholderText("Repeat new PIN")
        self._security_pin_confirm.setAccessibleName("Confirm new app PIN")
        self._security_pin_confirm.returnPressed.connect(self._on_security_pin_save)
        pin_row.addWidget(self._security_pin_confirm, 1)
        pin_layout.addLayout(pin_row)

        self._security_old_pin_row = QWidget()
        old_pin_layout = QHBoxLayout(self._security_old_pin_row)
        old_pin_layout.setContentsMargins(0, 0, 0, 0)
        old_pin_layout.setSpacing(8)
        old_pin_layout.addWidget(self._field_label("Current PIN", 90))
        self._security_old_pin_input = QLineEdit()
        self._security_old_pin_input.setEchoMode(QLineEdit.EchoMode.Password)
        self._security_old_pin_input.setMaxLength(12)
        self._security_old_pin_input.setPlaceholderText("Required to change the PIN")
        self._security_old_pin_input.setAccessibleName("Current app PIN")
        self._security_old_pin_input.returnPressed.connect(self._on_security_pin_save)
        old_pin_layout.addWidget(self._security_old_pin_input, 1)
        old_pin_layout.addWidget(self._field_label("", 80))
        pin_layout.addWidget(self._security_old_pin_row)

        pin_actions = QHBoxLayout()
        pin_actions.setSpacing(8)
        self._security_pin_btn = self._make_button("Set PIN", primary=True)
        self._security_pin_btn.clicked.connect(self._on_security_pin_save)
        pin_actions.addWidget(self._security_pin_btn)
        self._security_lock_btn = self._make_button("Lock now")
        self._security_lock_btn.setToolTip("Lock Maya now; unlock from the Voice page or next launch")
        self._security_lock_btn.clicked.connect(self._on_security_lock_now)
        pin_actions.addWidget(self._security_lock_btn)
        pin_actions.addStretch(1)
        pin_layout.addLayout(pin_actions)

        self._security_pin_msg = _StatusLabel("")
        pin_layout.addWidget(self._security_pin_msg)
        self._add_card("security", pin_card, key="pin")

        # -- Windows Hello -----------------------------------------------
        hello_card, hello_layout = _card(
            "Windows Hello",
            "Verify it's you through Windows Hello (face or fingerprint). Set it up "
            "in Windows Settings first.",
            glyph="face",
            accent="success",
        )
        self._hello_status = _StatusLabel("Status: Not checked")
        hello_layout.addWidget(self._hello_status)

        hello_row = QHBoxLayout()
        hello_row.setSpacing(8)
        self._hello_check_btn = self._make_button("Check availability")
        self._hello_check_btn.clicked.connect(self._on_hello_check)
        hello_row.addWidget(self._hello_check_btn)
        self._hello_verify_btn = self._make_button("Verify now")
        self._hello_verify_btn.setToolTip("Ask Windows Hello to verify you and unlock Maya")
        self._hello_verify_btn.clicked.connect(self._on_hello_verify)
        hello_row.addWidget(self._hello_verify_btn)
        self._hello_settings_btn = self._make_button("Open sign-in settings")
        self._hello_settings_btn.clicked.connect(self._on_hello_settings)
        hello_row.addWidget(self._hello_settings_btn)
        hello_row.addStretch(1)
        hello_layout.addLayout(hello_row)

        self._hello_msg = _StatusLabel("")
        hello_layout.addWidget(self._hello_msg)
        self._add_card("security", hello_card, key="hello")

        # -- Voiceprint ---------------------------------------------------
        voice_card, voice_layout = _card(
            "Voiceprint",
            "Enroll your spoken phrase so Maya can recognize your voice locally. "
            "Audio is discarded; only salted hashes and the speaker vector are kept.",
            glyph="waveform",
            accent="success",
        )
        self._voiceprint_status = _StatusLabel("Status: —")
        voice_layout.addWidget(self._voiceprint_status)

        voice_row = QHBoxLayout()
        voice_row.setSpacing(8)
        self._voiceprint_enroll_btn = self._make_button("Enroll voiceprint", primary=True)
        self._voiceprint_enroll_btn.clicked.connect(self._on_voiceprint_enroll)
        voice_row.addWidget(self._voiceprint_enroll_btn)
        self._voiceprint_reset_btn = self._make_button("Reset voiceprint", danger=True)
        self._voiceprint_reset_btn.clicked.connect(self._on_voiceprint_reset)
        voice_row.addWidget(self._voiceprint_reset_btn)
        voice_row.addStretch(1)
        voice_layout.addLayout(voice_row)

        self._voiceprint_msg = _StatusLabel("")
        voice_layout.addWidget(self._voiceprint_msg)
        self._add_card("security", voice_card, key="voiceprint")

        # -- Auto-lock (watchdog) -----------------------------------------
        lock_card, lock_layout = _card(
            "Auto-lock (watchdog)",
            "Thresholds used by the Maya security watchdog. Use 0 to turn a check "
            "off. Saved with Save changes.",
            glyph="timer",
            accent="success",
        )
        self._watchdog_idle = self._add_minutes_row(
            lock_layout,
            "Lock after idle",
            "Minutes without keyboard or mouse input before Maya locks.",
            240,
        )
        self._watchdog_session = self._add_minutes_row(
            lock_layout,
            "Maximum session",
            "Force a lock after this many minutes since the last unlock.",
            1440,
        )
        self._watchdog_voice = self._add_minutes_row(
            lock_layout,
            "Voice re-check",
            "Ask for the enrolled spoken phrase every N minutes when voiceprint is on.",
            240,
        )
        self._add_card("security", lock_card, key="autolock")

        # -- Recent activity ----------------------------------------------
        audit_card, audit_layout = _card(
            "Recent security activity",
            "Wrong PIN attempts and other alerts recorded locally on this laptop.",
            glyph="history",
            accent="success",
        )
        self._security_audit_view = QPlainTextEdit()
        self._security_audit_view.setObjectName("settingsCode")
        self._security_audit_view.setReadOnly(True)
        self._security_audit_view.setMaximumHeight(96)
        self._security_audit_view.setPlainText("No security alerts recorded.")
        audit_layout.addWidget(self._security_audit_view)
        self._add_card("security", audit_card, key="security_activity")

    def _add_minutes_row(
        self, layout: QVBoxLayout, title: str, hint: str, maximum: int
    ) -> QSpinBox:
        row = QWidget()
        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(0, 2, 0, 2)
        row_layout.setSpacing(14)

        text_layout = QVBoxLayout()
        text_layout.setSpacing(2)
        title_label = QLabel(title)
        title_label.setObjectName("settingsRowTitle")
        title_label.setWordWrap(True)
        text_layout.addWidget(title_label)
        hint_label = QLabel(hint)
        hint_label.setObjectName("settingsRowHint")
        hint_label.setWordWrap(True)
        text_layout.addWidget(hint_label)
        row_layout.addLayout(text_layout, 1)

        spin = QSpinBox()
        spin.setRange(0, maximum)
        spin.setSingleStep(5)
        spin.setSuffix(" min")
        spin.setSpecialValueText("Off")
        spin.setFixedWidth(110)
        spin.setAccessibleName(title)
        spin.valueChanged.connect(self._update_dirty_state)
        row_layout.addWidget(spin, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(row)
        return spin

    def _refresh_security_state(self) -> None:
        """Sync the security cards with the real PIN, Hello, voiceprint and alerts."""
        try:
            self._security.reload()
        except Exception:  # noqa: BLE001 - a missing store must not block Settings
            pass
        try:
            pin_set = bool(self._security.pin_is_set())
            locked = bool(self._security.session_locked())
        except Exception:  # noqa: BLE001 - fail soft
            pin_set, locked = False, False
        if pin_set:
            state_text = "locked" if locked else "unlocked"
            self._pin_status.set_status(f"Status: PIN lock on — {state_text}", "ok")
            self._security_pin_btn.setText("Change PIN")
            self._security_old_pin_row.setVisible(True)
            self._security_lock_btn.setEnabled(True)
        else:
            self._pin_status.set_status("Status: Off — no app PIN set", "warn")
            self._security_pin_btn.setText("Set PIN")
            self._security_old_pin_row.setVisible(False)
            self._security_lock_btn.setEnabled(False)

        try:
            vs = self._security.voice_status()
        except Exception as exc:  # noqa: BLE001 - shown in the card
            vs = {"error": str(exc)}
        enrolled = bool(vs.get("enrolled")) if isinstance(vs, dict) else False
        error = vs.get("error") if isinstance(vs, dict) else None
        if enrolled:
            variants = int(vs.get("variants", 0) or 0)
            self._voiceprint_status.set_status(
                f"Status: Enrolled — {variants} phrase variant(s) stored locally", "ok"
            )
            self._voiceprint_reset_btn.setEnabled(True)
        elif error:
            self._voiceprint_status.set_status(f"Status: Unavailable — {error}", "error")
            self._voiceprint_reset_btn.setEnabled(False)
        else:
            self._voiceprint_status.set_status("Status: Not enrolled", "neutral")
            self._voiceprint_reset_btn.setEnabled(False)

        try:
            alerts = list(self._security.alerts() or [])
        except Exception:  # noqa: BLE001 - audit card is informational only
            alerts = []
        lines = [
            f"{item.get('timestamp', '')} — {item.get('detail', '')}"
            for item in alerts[-20:]
            if isinstance(item, dict)
        ]
        self._security_audit_view.setPlainText(
            "\n".join(lines) if lines else "No security alerts recorded."
        )
        self._refresh_row_values()

    def _on_security_pin_save(self) -> None:
        pin = self._security_pin_input.text().strip()
        if len(pin) < 4 or len(pin) > 12 or not pin.isdigit():
            self._security_pin_msg.set_status(
                "PIN must be 4–12 digits.", "error"
            )
            return
        if self._security_pin_confirm.text().strip() != pin:
            self._security_pin_msg.set_status("PINs do not match.", "error")
            return
        try:
            if self._security.pin_is_set():
                old_pin = self._security_old_pin_input.text().strip()
                if not old_pin:
                    self._security_pin_msg.set_status(
                        "Enter your current PIN to change it.", "error"
                    )
                    return
                msg = str(self._security.set_pin(pin, old_pin))
            else:
                msg = str(self._security.set_pin(pin))
        except Exception as exc:  # noqa: BLE001 - fail soft
            msg = str(exc)
        if msg.lower().startswith("pin set"):
            self._security_pin_msg.set_status(msg, "ok")
            self._security_pin_input.clear()
            self._security_pin_confirm.clear()
            self._security_old_pin_input.clear()
        else:
            self._security_pin_msg.set_status(msg, "error")
        self._refresh_security_state()

    def _on_security_lock_now(self) -> None:
        try:
            msg = str(self._security.lock())
        except Exception as exc:  # noqa: BLE001 - fail soft
            msg = str(exc)
        locked = "locked" in msg.lower() and "no pin" not in msg.lower()
        self._security_pin_msg.set_status(msg, "ok" if locked else "warn")
        self._refresh_security_state()

    def _on_hello_check(self) -> None:
        worker = self._hello_worker
        if worker is not None and worker.isRunning():
            return
        self._hello_check_btn.setEnabled(False)
        self._hello_status.set_status("Status: Checking…", "neutral")
        worker = HelloCheckWorker(self._security, self)
        worker.result.connect(self._on_hello_result)
        worker.finished.connect(self._release_hello_worker)
        self._hello_worker = worker
        try:
            worker.start()
        except Exception as exc:  # noqa: BLE001 - thread pool refusal is rare
            self._hello_worker = None
            self._hello_check_btn.setEnabled(True)
            self._hello_status.set_status(f"Status: Error — {exc}", "error")
            worker.deleteLater()

    def _on_hello_result(self, available: bool, error: object) -> None:
        if available:
            self._hello_status.set_status("Status: Available — ready to verify", "ok")
            self._hello_msg.set_status(str(error or "Windows Hello is available."), "ok")
        else:
            self._hello_status.set_status("Status: Not available", "warn")
            self._hello_msg.set_status(
                str(error or "Windows Hello is not set up on this PC."), "warn"
            )

    def _release_hello_worker(self) -> None:
        worker = self._hello_worker
        self._hello_worker = None
        self._hello_check_btn.setEnabled(True)
        if worker is not None:
            worker.deleteLater()

    def _on_hello_verify(self) -> None:
        try:
            res = self._security.face_verify()
        except Exception as exc:  # noqa: BLE001 - shown in the card
            res = {"ok": False, "error": str(exc)}
        ok = bool(res.get("ok")) if isinstance(res, dict) else False
        if ok:
            try:
                if self._security.pin_is_set():
                    self._security.unlock("face")
            except Exception:  # noqa: BLE001 - verification still succeeded
                pass
            self._hello_status.set_status("Status: Available — verified", "ok")
            self._hello_msg.set_status(
                "Verified — Maya is unlocked via Windows Hello.", "ok"
            )
        else:
            err = res.get("error") if isinstance(res, dict) else res
            self._hello_msg.set_status(str(err or "Verification failed."), "error")
        self._refresh_security_state()

    def _on_hello_settings(self) -> None:
        try:
            res = self._security.open_face_settings()
        except Exception as exc:  # noqa: BLE001 - shown in the card
            res = {"ok": False, "error": str(exc)}
        if isinstance(res, dict) and res.get("ok"):
            self._hello_msg.set_status("Opened Windows sign-in settings.", "ok")
        else:
            err = res.get("error") if isinstance(res, dict) else res
            self._hello_msg.set_status(
                str(err or "Could not open Windows sign-in settings."), "error"
            )

    def _on_voiceprint_enroll(self) -> None:
        from app.ui.voiceprint_wizard import VoiceprintWizard

        wizard = VoiceprintWizard(self._security, self)
        if wizard.exec() == VoiceprintWizard.DialogCode.Accepted:
            self._voiceprint_msg.set_status("Voiceprint enrolled.", "ok")
        else:
            self._voiceprint_msg.set_status("Enrollment cancelled.", "neutral")
        self._refresh_security_state()

    def _on_voiceprint_reset(self) -> None:
        answer = QMessageBox.question(
            self,
            "Reset Voiceprint",
            "Reset the enrolled voiceprint? Maya will stop recognizing your voice "
            "until you enroll again.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            res = self._security.voice_reset()
        except Exception as exc:  # noqa: BLE001 - shown in the card
            res = {"ok": False, "error": str(exc)}
        if isinstance(res, dict) and res.get("ok"):
            self._voiceprint_msg.set_status("Voiceprint reset.", "ok")
        else:
            err = res.get("error") if isinstance(res, dict) else res
            self._voiceprint_msg.set_status(str(err or "Reset failed."), "error")
        self._refresh_security_state()

    # -- AI engine (local + cloud) -------------------------------------
    @staticmethod
    def _make_switch(checked: bool) -> QPushButton:
        """A small On/Off push button used by every boolean setting."""
        button = QPushButton()
        button.setCheckable(True)
        button.setChecked(checked)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setFixedSize(76, 32)
        SettingsPage._paint_switch(button, checked)
        button.toggled.connect(
            lambda state, target=button: SettingsPage._paint_switch(target, state)
        )
        return button

    @staticmethod
    def _paint_switch(button: QPushButton, checked: bool) -> None:
        button.setText("On" if checked else "Off")
        button.setObjectName("switchOn" if checked else "switchOff")
        button.setToolTip("On — click to switch off" if checked else "Off — click to switch on")
        button.style().unpolish(button)
        button.style().polish(button)

    def _build_engines(self) -> None:
        self._section_layout(
            "engine",
            "AI Engine",
            "Choose Lemonade on this laptop or Gemini in the cloud. Switches apply immediately.",
        )

        # -- Local engine -------------------------------------------------
        local_card, local_layout = _card(
            "Local engine — Lemonade",
            "Runs on this laptop. If it is off or unavailable, Gemini answers "
            "instead whenever cloud is enabled.",
            glyph="chip",
            accent="tertiary",
        )

        local_header = QWidget()
        local_header_row = QHBoxLayout(local_header)
        local_header_row.setContentsMargins(0, 2, 0, 2)
        local_header_row.setSpacing(14)
        local_text = QVBoxLayout()
        local_text.setSpacing(3)
        local_label = QLabel("Lemonade (local engine)")
        local_label.setObjectName("settingsRowTitle")
        local_label.setWordWrap(True)
        self._engine_status = _StatusLabel("Status: —")
        local_text.addWidget(local_label)
        local_text.addWidget(self._engine_status)
        local_header_row.addLayout(local_text, 1)
        self._engine_enable = self._make_switch(
            _flag(self._repository.get("engine.enabled", True))
        )
        self._engine_enable.setAccessibleName("Lemonade local engine")
        self._engine_enable.toggled.connect(self._on_engine_toggled)
        local_header_row.addWidget(
            self._engine_enable, 0, Qt.AlignmentFlag.AlignVCenter
        )
        local_layout.addWidget(local_header)
        local_layout.addWidget(_divider())

        details_row = QHBoxLayout()
        details_row.setSpacing(8)
        self._model_name_label = QLabel("Model: —")
        self._model_name_label.setObjectName("settingsMetaChip")
        self._model_name_label.setWordWrap(True)
        self._backend_label = QLabel("Backend: -")
        self._backend_label.setObjectName("settingsMetaChip")
        self._backend_label.setWordWrap(True)
        details_row.addWidget(self._model_name_label)
        details_row.addWidget(self._backend_label)
        details_row.addStretch(1)
        local_layout.addLayout(details_row)

        hardware_row = QHBoxLayout()
        hardware_row.setSpacing(12)
        hardware_label = self._field_label("Hardware", 150)
        self._hardware_select = QComboBox()
        self._hardware_select.addItems(["Auto", "CPU", "GPU", "NPU"])
        current_hw = str(
            self._repository.get("engine.hardware", "auto") or "auto"
        ).lower()
        self._hardware_select.setCurrentIndex(
            {"auto": 0, "cpu": 1, "gpu": 2, "npu": 3}.get(current_hw, 0)
        )
        self._hardware_select.setMinimumWidth(160)
        self._hardware_select.currentIndexChanged.connect(self._on_hardware_changed)
        hardware_row.addWidget(hardware_label)
        hardware_row.addWidget(self._hardware_select, 0)
        hardware_row.addStretch(1)
        local_layout.addLayout(hardware_row)
        hardware_hint = QLabel(
            "Auto lets Lemonade choose the best available backend for this PC."
        )
        hardware_hint.setObjectName("settingsRowHint")
        hardware_hint.setWordWrap(True)
        local_layout.addWidget(hardware_hint)

        action_row = QHBoxLayout()
        action_row.setSpacing(8)
        self._engine_fix_btn = self._make_button("Fix")
        self._engine_fix_btn.clicked.connect(self._on_engine_fix)
        self._engine_fix_btn.setVisible(False)
        action_row.addWidget(self._engine_fix_btn)
        action_row.addStretch(1)
        local_layout.addLayout(action_row)
        self._add_card("engine", local_card, key="engine_local")

        # -- Cloud engine -------------------------------------------------
        cloud_card, cloud_layout = _card(
            "Cloud engine — Gemini",
            "Google's cloud model. Your API key is stored locally in .env and "
            "is never shown again.",
            glyph="cloud",
            accent="primary",
        )

        cloud_header = QWidget()
        cloud_header_row = QHBoxLayout(cloud_header)
        cloud_header_row.setContentsMargins(0, 2, 0, 2)
        cloud_header_row.setSpacing(14)
        cloud_text = QVBoxLayout()
        cloud_text.setSpacing(3)
        cloud_label = QLabel("Gemini (cloud AI)")
        cloud_label.setObjectName("settingsRowTitle")
        cloud_label.setWordWrap(True)
        self._cloud_status = _StatusLabel("Status: —")
        cloud_text.addWidget(cloud_label)
        cloud_text.addWidget(self._cloud_status)
        cloud_header_row.addLayout(cloud_text, 1)
        self._cloud_enable = self._make_switch(
            _flag(self._repository.get("cloud.enabled", True))
        )
        self._cloud_enable.setAccessibleName("Gemini cloud engine")
        self._cloud_enable.toggled.connect(self._on_cloud_toggled)
        cloud_header_row.addWidget(
            self._cloud_enable, 0, Qt.AlignmentFlag.AlignVCenter
        )
        cloud_layout.addWidget(cloud_header)
        cloud_layout.addWidget(_divider())

        key_row = QHBoxLayout()
        key_row.setSpacing(8)
        key_label = self._field_label("API key", 110)
        self._cloud_key_input = QLineEdit()
        self._cloud_key_input.setEchoMode(QLineEdit.EchoMode.Password)
        self._cloud_key_input.setPlaceholderText("Paste a Gemini API key (AIza…)")
        self._cloud_key_button = self._make_button("Save key")
        self._cloud_key_button.clicked.connect(self._on_cloud_key_save)
        key_row.addWidget(key_label)
        key_row.addWidget(self._cloud_key_input, 1)
        key_row.addWidget(self._cloud_key_button)
        cloud_layout.addLayout(key_row)

        prompt_label = QLabel("Gemini prompt")
        prompt_label.setObjectName("settingsRowTitle")
        cloud_layout.addWidget(prompt_label)
        prompt_row = QHBoxLayout()
        prompt_row.setSpacing(8)
        self._cloud_prompt_input = QPlainTextEdit()
        self._cloud_prompt_input.setPlaceholderText(
            "Instruction sent with every Gemini request (empty = Gemini's default)."
        )
        self._cloud_prompt_input.setFixedHeight(76)
        self._cloud_prompt_save = self._make_button("Save prompt")
        self._cloud_prompt_save.clicked.connect(self._on_cloud_prompt_save)
        prompt_row.addWidget(self._cloud_prompt_input, 1)
        prompt_row.addWidget(self._cloud_prompt_save)
        cloud_layout.addLayout(prompt_row)

        hint = QLabel(
            'Need a key? <a href="https://aistudio.google.com/app/apikey">'
            "Open Google AI Studio</a>"
        )
        hint.setOpenExternalLinks(True)
        hint.setObjectName("settingsLink")
        cloud_layout.addWidget(hint)
        self._add_card("engine", cloud_card, key="engine_cloud")

    def _on_engine_toggled(self, checked: bool) -> None:
        try:
            self._repository.update({"engine.enabled": bool(checked)})
        except SettingsError as exc:
            self._revert_switch(self._engine_enable, not checked)
            self._engine_status.setText(f"Status: Error — {exc}")
            return
        self._paint_switch(self._engine_enable, checked)
        self._refresh_engine_state()
        self._sync_switch_hint()
        self.settings_saved.emit({"engine.enabled": bool(checked)})

    def _on_hardware_changed(self, index: int) -> None:
        """Save the hardware choice and switch the backend off the UI thread."""
        hardware = {0: "auto", 1: "cpu", 2: "gpu", 3: "npu"}.get(index, "auto")
        try:
            self._repository.update({"engine.hardware": hardware})
        except SettingsError as exc:
            self._engine_status.setText(f"Status: Error — {exc}")
            return

        if not _flag(self._repository.get("engine.enabled", True)):
            return

        engine = self._engine if self._engine is not None else EngineAdapter()
        self._engine_status.setText(f"Status: Switching to {hardware.upper()}…")
        self._hardware_select.setEnabled(False)

        def worker() -> None:
            try:
                status = engine.switch_backend(hardware)
                ready = bool(status.get("ready"))
                selected = str(status.get("selected") or hardware).upper()
                device = str(status.get("device") or "")
                if ready:
                    message = f"Ready · {selected}{f' ({device})' if device else ''}"
                else:
                    message = str(status.get("error_message") or "switch failed")
                self._engine_switch_done.emit(ready, message)
            except Exception as exc:  # noqa: BLE001 - shown in the status label
                self._engine_switch_done.emit(False, str(exc))

        threading.Thread(target=worker, name="maya-engine-switch", daemon=True).start()
        self.settings_saved.emit({"engine.hardware": hardware})

    def _apply_engine_switch_done(self, ok: bool, message: str) -> None:
        """Render the hardware switch result (UI thread)."""
        self._hardware_select.setEnabled(True)
        prefix = "Ready" if ok else "Error"
        self._engine_status.setText(f"Status: {prefix} · {message}")
        if ok:
            self._refresh_engine_state()

    @staticmethod
    def _revert_switch(button: QPushButton, checked: bool) -> None:
        """Put the switch back when the setting could not be written."""
        button.blockSignals(True)
        button.setChecked(checked)
        button.blockSignals(False)
        SettingsPage._paint_switch(button, checked)

    def sync_engine_choice(self) -> None:
        """Re-read engine hardware/model after the chat selector changed them."""
        current_hw = str(self._repository.get("engine.hardware", "auto") or "auto").lower()
        index = {"auto": 0, "cpu": 1, "gpu": 2, "npu": 3}.get(current_hw, 0)
        self._hardware_select.blockSignals(True)
        self._hardware_select.setCurrentIndex(index)
        self._hardware_select.blockSignals(False)
        self._refresh_engine_state()

    def _refresh_engine_state(self) -> None:
        enabled = _flag(self._repository.get("engine.enabled", True))
        self._engine_enable.blockSignals(True)
        self._engine_enable.setChecked(enabled)
        self._engine_enable.blockSignals(False)
        self._paint_switch(self._engine_enable, enabled)

        hardware = str(self._repository.get("engine.hardware", "auto") or "auto").lower()
        if hardware == "npu":
            model = str(
                self._repository.get("engine.npu_model", "maya-4b-FLM") or "maya-4b-FLM"
            )
        else:
            model = str(self._repository.get("engine.model", "") or "")
        self._model_name_label.setText(f"Model: {model}" if model else "Model: —")

        if not enabled:
            self._engine_fix_btn.setVisible(False)
            self._backend_label.setText("Backend: —")
            if self._cloud_off():
                self._engine_status.setText(
                    "Status: Off — Gemini is off too, so chat cannot answer. Turn one on."
                )
            else:
                self._engine_status.setText("Status: Off — chat answers with Gemini (cloud).")
            return

        host = str(self._repository.get("engine.host", "") or "localhost")
        detail = f" · {model}" if model else ""
        self._engine_status.setText(f"Status: On · {host}{detail}")

        # Check engine health and model availability in background.
        # Tests disable this: a daemon thread must never emit into a torn-down Qt widget.
        if self._probe_engine:
            self._check_engine_health(model)

    def _check_engine_health(self, model: str) -> None:
        """Probe the engine off the UI thread; the result arrives as a signal."""
        if self._engine_health_running:
            return
        self._engine_health_running = True
        engine = self._engine if self._engine is not None else EngineAdapter()

        def worker() -> None:
            try:
                health = engine.health()
                ok = bool(
                    health.get("ok", health.get("status") in {"ok", "healthy", "ready"})
                )
                models = [str(m) for m in (health.get("models") or [])]
                missing = "not downloaded" if ok and model and model not in models else ""
                device = str(health.get("device") or "")
                self._engine_health.emit(ok, model, missing, device)
            except Exception as exc:  # noqa: BLE001 - shown in the status label
                self._engine_health.emit(False, model, str(exc), "")

        threading.Thread(target=worker, name="maya-engine-health", daemon=True).start()

    def _apply_engine_health(self, ok: bool, model: str, error: str, device: str = "") -> None:
        """Render the health probe result (UI thread)."""
        self._engine_health_running = False
        if not _flag(self._repository.get("engine.enabled", True)):
            return

        if not ok:
            self._engine_status.setText("Status: Engine offline")
            self._engine_fix_btn.setVisible(True)
            self._backend_label.setText("Backend: Unknown")
            return

        if device == "npu" or "FLM" in model.upper():
            backend = "FLM (NPU)"
        elif device == "cpu":
            backend = "llama.cpp (CPU)"
        else:
            backend = "llama.cpp (GPU)"
        self._backend_label.setText(f"Backend: {backend}")

        if error:
            self._engine_status.setText(
                "Status: Model not downloaded — install it in Lemonade"
            )
            self._engine_fix_btn.setVisible(False)
            return

        host = str(self._repository.get("engine.host", "") or "localhost")
        self._engine_status.setText(f"Status: Ready · {host}")
        self._engine_fix_btn.setVisible(False)

    def _on_engine_fix(self) -> None:
        """Start the local engine in the background."""
        self._engine_fix_btn.setEnabled(False)
        self._engine_fix_btn.setText("Fixing...")
        self._engine_status.setText("Status: Starting engine...")

        def worker() -> None:
            try:
                host = str(self._repository.get("engine.host", "http://localhost:13305"))
                from app.services.engine_bootstrap import ensure_engine

                self._engine_fix_done.emit(ensure_engine(host))
            except Exception:  # noqa: BLE001 - reported as a failed start
                self._engine_fix_done.emit(False)

        threading.Thread(target=worker, name="maya-engine-fix", daemon=True).start()

    def _apply_engine_fix_done(self, ok: bool) -> None:
        """Render the engine-start result (UI thread)."""
        self._engine_fix_btn.setEnabled(True)
        self._engine_fix_btn.setText("Fix")
        if ok:
            self._refresh_engine_state()
        else:
            self._engine_status.setText("Status: Engine start failed")

    def _on_cloud_toggled(self, checked: bool) -> None:
        try:
            self._repository.update({"cloud.enabled": bool(checked)})
        except SettingsError as exc:
            self._revert_switch(self._cloud_enable, not checked)
            self._cloud_status.setText(f"Status: Error — {exc}")
            return
        self._paint_switch(self._cloud_enable, checked)
        self._refresh_cloud_state()
        self._sync_switch_hint()
        self.settings_saved.emit({"cloud.enabled": bool(checked)})

    def _sync_switch_hint(self) -> None:
        """Point at the abandoned engine when both switches are off."""
        if not self._cloud_off():
            return
        self._refresh_engine_state()

    def _on_cloud_key_save(self) -> None:
        key = self._cloud_key_input.text().strip()
        if not key:
            self._cloud_status.setText("Status: Enter a key first.")
            return
        result = self._cloud.save_api_key(key)
        if not result.get("ok"):
            self._cloud_status.setText(f"Status: Error — {result.get('error') or 'key not saved'}")
            return
        self._cloud_key_input.clear()
        self._refresh_cloud_state()
        self._cloud_status.setText("Status: Key saved to .env (value never shown).")

    def _on_cloud_prompt_save(self) -> None:
        prompt = self._cloud_prompt_input.toPlainText().strip()
        try:
            self._repository.update({"cloud.system_prompt": prompt})
        except SettingsError as exc:
            self._cloud_status.setText(f"Status: Error — {exc}")
            return
        self._refresh_cloud_state()
        self._cloud_status.setText(
            "Status: Prompt saved." if prompt else "Status: Prompt cleared — Gemini's default is used."
        )
        self.settings_saved.emit({"cloud.system_prompt": prompt})

    def _cloud_off(self) -> bool:
        try:
            return not _flag(self._repository.get("cloud.enabled", True))
        except Exception:  # noqa: BLE001 - a broken config must not block the page
            return False

    def _refresh_cloud_state(self) -> None:
        status = self._cloud.status()
        # The page owns the switch; the adapter only reports key/model state.
        enabled = _flag(self._repository.get("cloud.enabled", True))
        self._cloud_enable.blockSignals(True)
        self._cloud_enable.setChecked(enabled)
        self._cloud_enable.blockSignals(False)
        self._paint_switch(self._cloud_enable, enabled)
        if not enabled:
            self._cloud_status.setText("Status: Disabled — Gemini will not answer.")
            return
        if not status.get("configured"):
            self._cloud_status.setText("Status: No API key saved — paste one above.")
            return
        preview = status.get("key_preview") or ""
        model = status.get("model") or ""
        self._cloud_status.setText(
            f"Status: Ready · key {preview or 'saved'} · model {model}"
        )

    # -- phone server -------------------------------------------------
    def _build_server(self) -> None:
        self._section_layout(
            "server",
            "Phone Server",
            "LAN-only pairing server for the Maya phone app.",
        )
        card, layout = _card(
            "Phone server",
            "LAN-only FastAPI server on port 8420 for the Maya phone app. "
            "Start it here or run `maya --headless`.",
            glyph="server",
            accent="warning",
        )

        self._server = None  # resolved from the app-wide shared instance
        self._server_status = _StatusLabel("Status: Stopped")
        layout.addWidget(self._server_status)

        row = QHBoxLayout()
        row.setSpacing(8)
        self._server_start_btn = self._make_button("Start server")
        self._server_start_btn.clicked.connect(self._on_server_start)
        row.addWidget(self._server_start_btn)

        self._server_stop_btn = self._make_button("Stop server")
        self._server_stop_btn.setEnabled(False)
        self._server_stop_btn.clicked.connect(self._on_server_stop)
        row.addWidget(self._server_stop_btn)
        row.addStretch(1)
        layout.addLayout(row)

        pairing_row = QHBoxLayout()
        pairing_row.setSpacing(8)
        self._server_pin_btn = self._make_button("New pairing PIN")
        self._server_pin_btn.setEnabled(False)
        self._server_pin_btn.clicked.connect(self._on_server_pin)
        pairing_row.addWidget(self._server_pin_btn)

        self._server_qr_btn = self._make_button("Show QR code")
        self._server_qr_btn.setEnabled(False)
        self._server_qr_btn.clicked.connect(self._on_server_qr)
        pairing_row.addWidget(self._server_qr_btn)
        pairing_row.addStretch(1)
        layout.addLayout(pairing_row)

        layout.addWidget(_divider())
        pairing_title = QLabel("Pairing")
        pairing_title.setObjectName("settingsRowTitle")
        layout.addWidget(pairing_title)

        self._server_pin_label = QLabel("Pairing PIN: —")
        self._server_pin_label.setObjectName("settingsPinValue")
        self._server_pin_label.setWordWrap(True)
        layout.addWidget(self._server_pin_label)

        self._server_qr_label = QLabel()
        self._server_qr_label.setObjectName("settingsQrCode")
        self._server_qr_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._server_qr_label.setFixedSize(QR_BOX_SIZE, QR_BOX_SIZE)
        self._server_qr_label.setToolTip(QR_TOOLTIP)
        self._server_qr_label.hide()
        layout.addWidget(
            self._server_qr_label, 0, Qt.AlignmentFlag.AlignHCenter
        )

        self._server_qr_status = QLabel("")
        self._server_qr_status.setObjectName("settingsCardHint")
        self._server_qr_status.setWordWrap(True)
        self._server_qr_status.hide()
        layout.addWidget(self._server_qr_status)

        layout.addWidget(_divider())
        row, self._server_auto = self._toggle_row(
            "Start phone server with Maya",
            "Launch the phone server automatically whenever Maya starts.",
            bool(self._repository.get("server.auto_start", False)),
        )
        self._server_auto.toggled.connect(self._on_server_auto_toggled)
        layout.addWidget(row)

        self._add_card("server", card, key="phone_server")

    # -- phone remote -------------------------------------------------
    def _build_phone_remote(self) -> None:
        self._section_layout(
            "connections",
            "Connections",
            "Phone Remote, Bluetooth and WAN controls. Switches apply immediately.",
        )
        card, layout = _card(
            "Phone Remote",
            "View and control a paired phone from this laptop over your local "
            "network (screen view, input, files).",
            glyph="phone",
            accent="secondary",
        )

        row, self._phone_remote_enable = self._toggle_row(
            "Allow laptop to control paired phone",
            "Turn on 'Allow laptop control' in the Maya phone app first, then "
            "open the Phone Remote tab.",
            bool(self._repository.get("phone_remote.enabled", False)),
        )
        self._phone_remote_enable.toggled.connect(self._on_phone_remote_toggled)
        layout.addWidget(row)

        self._phone_remote_status = _StatusLabel("Status: Disabled")
        layout.addWidget(self._phone_remote_status)

        self._add_card("connections", card, key="phone_remote")

    def _on_phone_remote_toggled(self, checked: bool) -> None:
        """Update setting and reset client."""
        try:
            self._repository.update({"phone_remote.enabled": bool(checked)})
        except SettingsError as exc:
            self._revert_switch(self._phone_remote_enable, not checked)
            self._phone_remote_status.set_status(f"Status: Error — {exc}", "error")
            return
        reset_phone_remote_client()
        self._refresh_phone_remote_state()

    def _refresh_phone_remote_state(self) -> None:
        enabled = bool(self._repository.get("phone_remote.enabled", False))
        self._phone_remote_enable.setChecked(enabled)
        if enabled:
            self._phone_remote_status.set_status(
                "Status: Enabled — pair phone and open Phone Remote tab", "ok"
            )
        else:
            self._phone_remote_status.set_status("Status: Disabled", "neutral")

    # -- bluetooth remote ---------------------------------------------
    def _build_bluetooth_remote(self) -> None:
        card, layout = _card(
            "Bluetooth Remote",
            "Control the phone over Bluetooth when Wi-Fi is not available. "
            "Requires Bluetooth tethering and the PAN profile on the phone.",
            glyph="bluetooth",
            accent="secondary",
        )

        row, self._bluetooth_remote_enable = self._toggle_row(
            "Enable Bluetooth remote control",
            "Pair the phone and turn on Bluetooth tethering (PAN).",
            bool(self._repository.get("bluetooth_remote.enabled", False)),
        )
        self._bluetooth_remote_enable.toggled.connect(self._on_bluetooth_remote_toggled)
        layout.addWidget(row)

        self._bluetooth_remote_status = _StatusLabel("Status: Disabled")
        layout.addWidget(self._bluetooth_remote_status)

        self._add_card("connections", card, key="bluetooth_remote")

    def _on_bluetooth_remote_toggled(self, checked: bool) -> None:
        """Update setting and reset client."""
        try:
            self._repository.update({"bluetooth_remote.enabled": bool(checked)})
        except SettingsError as exc:
            self._revert_switch(self._bluetooth_remote_enable, not checked)
            self._bluetooth_remote_status.set_status(f"Status: Error — {exc}", "error")
            return
        reset_bluetooth_client()
        self._refresh_bluetooth_remote_state()

    def _refresh_bluetooth_remote_state(self) -> None:
        enabled = bool(self._repository.get("bluetooth_remote.enabled", False))
        self._bluetooth_remote_enable.setChecked(enabled)
        if enabled:
            self._bluetooth_remote_status.set_status(
                "Status: Enabled — pair phone via Bluetooth, enable PAN tethering",
                "ok",
            )
        else:
            self._bluetooth_remote_status.set_status("Status: Disabled", "neutral")

    # -- wan remote ---------------------------------------------------
    def _build_wan_remote(self) -> None:
        card, layout = _card(
            "Internet / WAN Remote",
            "Reach the phone through a self-hosted relay server. Requires TLS "
            "certificates and a relay deployment.",
            glyph="globe",
            accent="secondary",
        )

        row, self._wan_remote_enable = self._toggle_row(
            "Enable Internet/WAN remote control",
            "Uses the relay URL and certificate paths below.",
            bool(self._repository.get("server.wan.enabled", False)),
        )
        layout.addWidget(row)
        layout.addWidget(_divider())

        relay_row = QHBoxLayout()
        relay_row.setSpacing(8)
        relay_label = self._field_label("Relay URL", 110)
        self._wan_relay_url = QComboBox()
        self._wan_relay_url.setEditable(True)
        self._wan_relay_url.addItems(
            ["wss://relay.example.com:443", "wss://your-relay:8443"]
        )
        current_url = str(self._repository.get("server.wan.relay_url", ""))
        if current_url:
            self._wan_relay_url.setCurrentText(current_url)
        relay_row.addWidget(relay_label)
        relay_row.addWidget(self._wan_relay_url, 1)
        layout.addLayout(relay_row)

        cert_row = QHBoxLayout()
        cert_row.setSpacing(8)
        cert_label = self._field_label("Cert path", 110)
        self._wan_cert_path = QComboBox()
        self._wan_cert_path.setEditable(True)
        self._wan_cert_path.addItems(["MAYA AI/security/certs/wan_cert.pem"])
        current_cert = str(self._repository.get("server.wan.cert_path", ""))
        if current_cert:
            self._wan_cert_path.setCurrentText(current_cert)
        cert_row.addWidget(cert_label)
        cert_row.addWidget(self._wan_cert_path, 1)
        layout.addLayout(cert_row)

        key_row = QHBoxLayout()
        key_row.setSpacing(8)
        key_label = self._field_label("Key path", 110)
        self._wan_key_path = QComboBox()
        self._wan_key_path.setEditable(True)
        self._wan_key_path.addItems(["MAYA AI/security/certs/wan_key.pem"])
        current_key = str(self._repository.get("server.wan.key_path", ""))
        if current_key:
            self._wan_key_path.setCurrentText(current_key)
        key_row.addWidget(key_label)
        key_row.addWidget(self._wan_key_path, 1)
        layout.addLayout(key_row)

        self._wan_remote_status = _StatusLabel("Status: Disabled")
        layout.addWidget(self._wan_remote_status)
        self._wan_remote_enable.toggled.connect(self._on_wan_remote_toggled)

        self._add_card("connections", card, key="wan_remote")

    def _on_wan_remote_toggled(self, checked: bool) -> None:
        """Update setting and reset client."""
        try:
            self._repository.update({
                "server.wan.enabled": bool(checked),
                "server.wan.relay_url": self._wan_relay_url.currentText(),
                "server.wan.cert_path": self._wan_cert_path.currentText(),
                "server.wan.key_path": self._wan_key_path.currentText(),
            })
        except SettingsError as exc:
            self._revert_switch(self._wan_remote_enable, not checked)
            self._wan_remote_status.set_status(f"Status: Error — {exc}", "error")
            return
        reset_wan_client()
        self._refresh_wan_remote_state()

    def _refresh_wan_remote_state(self) -> None:
        enabled = bool(self._repository.get("server.wan.enabled", False))
        self._wan_remote_enable.setChecked(enabled)
        if enabled:
            self._wan_remote_status.set_status(
                "Status: Enabled — configure relay URL + certs, then connect",
                "ok",
            )
        else:
            self._wan_remote_status.set_status("Status: Disabled", "neutral")

    # -- internet p2p -------------------------------------------------
    def _build_p2p(self) -> None:
        self._section_layout(
            "p2p",
            "Internet P2P",
            "Direct WebRTC — manual QR/code only, no cloud data server.",
        )
        card, layout = _card(
            "Direct connection",
            "Create an offer QR on this laptop and scan it with the phone, or "
            "paste the phone's answer. Offers expire after 2 minutes.",
            glyph="link",
            accent="tertiary",
        )

        row, self._p2p_enable = self._toggle_row(
            "Enable Internet P2P",
            "Allow direct peer-to-peer pairing with the Maya phone app.",
            bool(self._repository.get("p2p.enabled", False)),
        )
        self._p2p_enable.toggled.connect(self._on_p2p_toggled)
        layout.addWidget(row)
        layout.addWidget(_divider())

        action_row = QHBoxLayout()
        action_row.setSpacing(8)
        self._p2p_offer_btn = self._make_button("Create offer QR")
        self._p2p_offer_btn.clicked.connect(self._on_p2p_offer)
        self._p2p_answer_btn = self._make_button("Paste answer")
        self._p2p_answer_btn.clicked.connect(self._on_p2p_answer)
        self._p2p_close_btn = self._make_button("Disconnect")
        self._p2p_close_btn.clicked.connect(self._on_p2p_close)
        action_row.addWidget(self._p2p_offer_btn)
        action_row.addWidget(self._p2p_answer_btn)
        action_row.addWidget(self._p2p_close_btn)
        action_row.addStretch(1)
        layout.addLayout(action_row)

        control_row = QHBoxLayout()
        control_row.setSpacing(8)
        self._p2p_pending_label = QLabel("Pending controls: 0")
        self._p2p_pending_label.setObjectName("settingsMetaChip")
        self._p2p_approve_btn = self._make_button("Approve input")
        self._p2p_approve_btn.clicked.connect(self._on_p2p_approve)
        self._p2p_deny_btn = self._make_button("Deny input")
        self._p2p_deny_btn.clicked.connect(self._on_p2p_deny)
        control_row.addWidget(self._p2p_pending_label)
        control_row.addWidget(self._p2p_approve_btn)
        control_row.addWidget(self._p2p_deny_btn)
        control_row.addStretch(1)
        layout.addLayout(control_row)

        self._p2p_status = _StatusLabel("Status: Disabled")
        layout.addWidget(self._p2p_status)

        self._p2p_sas = QLabel("SAS: —")
        self._p2p_sas.setObjectName("settingsMetaChip")
        self._p2p_sas.setWordWrap(True)
        layout.addWidget(self._p2p_sas, 0, Qt.AlignmentFlag.AlignLeft)

        self._p2p_qr_label = QLabel()
        self._p2p_qr_label.setObjectName("settingsQrCode")
        self._p2p_qr_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._p2p_qr_label.setFixedSize(QR_BOX_SIZE, QR_BOX_SIZE)
        self._p2p_qr_label.setToolTip(QR_TOOLTIP)
        self._p2p_qr_label.hide()
        layout.addWidget(
            self._p2p_qr_label, 0, Qt.AlignmentFlag.AlignHCenter
        )

        # Kept for state cleanup/tests, but never shown: QR-only compact view.
        self._p2p_text = QPlainTextEdit()
        self._p2p_text.setObjectName("settingsCode")
        self._p2p_text.setReadOnly(True)
        self._p2p_text.setMaximumHeight(64)
        self._p2p_text.hide()
        self._add_card("p2p", card, key="p2p_direct")

        tunnel_card, tunnel_layout = _card(
            "Loopback tunnel & helper relay",
            "Open 127.0.0.1:18421 to reach the paired phone's local API, or use a "
            "self-hosted helper when direct WebRTC is blocked.",
            glyph="tunnel",
            accent="tertiary",
        )

        tunnel_row = QHBoxLayout()
        tunnel_row.setSpacing(8)
        self._p2p_tunnel_start_btn = self._make_button("Start loopback tunnel")
        self._p2p_tunnel_start_btn.setToolTip(
            "Listen on 127.0.0.1:18421 and forward to the phone's local API only."
        )
        self._p2p_tunnel_start_btn.clicked.connect(self._on_p2p_tunnel_start)
        self._p2p_tunnel_stop_btn = self._make_button("Stop tunnel")
        self._p2p_tunnel_stop_btn.clicked.connect(self._on_p2p_tunnel_stop)
        tunnel_row.addWidget(self._p2p_tunnel_start_btn)
        tunnel_row.addWidget(self._p2p_tunnel_stop_btn)
        tunnel_row.addStretch(1)
        tunnel_layout.addLayout(tunnel_row)
        tunnel_layout.addWidget(_divider())

        helper_row = QHBoxLayout()
        helper_row.setSpacing(8)
        self._p2p_helper_url = QLineEdit()
        self._p2p_helper_url.setPlaceholderText("Helper relay URL (wss://…)")
        self._p2p_helper_url.setAccessibleName("Helper relay URL")
        self._p2p_helper_room = QLineEdit()
        self._p2p_helper_room.setPlaceholderText("Room id (shared out of band)")
        self._p2p_helper_room.setAccessibleName("Helper room id")
        helper_row.addWidget(self._p2p_helper_url, 2)
        helper_row.addWidget(self._p2p_helper_room, 2)
        self._p2p_helper_new_btn = self._make_button("New room")
        self._p2p_helper_new_btn.clicked.connect(self._on_p2p_helper_new_room)
        helper_row.addWidget(self._p2p_helper_new_btn)
        tunnel_layout.addLayout(helper_row)

        helper_action_row = QHBoxLayout()
        helper_action_row.setSpacing(8)
        self._p2p_helper_offer_btn = self._make_button("Offer via helper")
        self._p2p_helper_offer_btn.clicked.connect(self._on_p2p_helper_offer)
        self._p2p_helper_answer_btn = self._make_button("Answer via helper")
        self._p2p_helper_answer_btn.clicked.connect(self._on_p2p_helper_answer)
        helper_action_row.addWidget(self._p2p_helper_offer_btn)
        helper_action_row.addWidget(self._p2p_helper_answer_btn)
        helper_action_row.addStretch(1)
        tunnel_layout.addLayout(helper_action_row)
        self._p2p_helper_done.connect(self._on_p2p_helper_done)

        self._add_card("p2p", tunnel_card, key="p2p_tunnel")
        self._refresh_p2p_state()

    def _on_p2p_toggled(self, checked: bool) -> None:
        try:
            self._repository.update({"p2p.enabled": bool(checked)})
        except SettingsError as exc:
            self._revert_switch(self._p2p_enable, not checked)
            self._p2p_status.setText(f"Status: Error — {exc}")
            return
        if not checked:
            get_p2p_service().close()
            self._p2p_qr_timer.stop()
            self._p2p_qr_label.hide()
            self._p2p_qr_label.clear()
            self._p2p_text.hide()
            self._p2p_text.clear()
        self._refresh_p2p_state()

    def _refresh_p2p_state(self) -> None:
        enabled = bool(self._repository.get("p2p.enabled", False))
        status = get_p2p_service().status()
        mode = "relay" if status.get("relay") else "direct"
        state = str(status.get("state", "new"))
        pending = int(status.get("pending_controls", 0) or 0)
        tunnel = dict(status.get("tunnel") or {})
        listening = bool(tunnel.get("listening"))
        self._p2p_enable.setChecked(enabled)
        self._p2p_pending_label.setText(f"Pending controls: {pending}")
        sas = str(status.get("sas", "") or "")
        fingerprint = str(status.get("peer_fingerprint", "") or "")
        if sas:
            suffix = f" · peer {fingerprint[:12]}…" if fingerprint else ""
            self._p2p_sas.setText(f"SAS: {sas}{suffix} — compare with the phone")
        else:
            self._p2p_sas.setText("SAS: —")
        self._p2p_approve_btn.setEnabled(pending > 0)
        self._p2p_deny_btn.setEnabled(pending > 0)
        self._p2p_tunnel_start_btn.setEnabled(enabled and not listening)
        self._p2p_tunnel_stop_btn.setEnabled(listening)
        self._p2p_helper_offer_btn.setEnabled(enabled)
        self._p2p_helper_answer_btn.setEnabled(enabled)
        self._p2p_helper_new_btn.setEnabled(True)
        if not enabled:
            self._p2p_status.setText("Status: Disabled")
        elif listening:
            self._p2p_status.setText(
                f"Status: {state} ({mode}) — tunnel 127.0.0.1:{tunnel.get('port', 0)} "
                f"→ {tunnel.get('target', '')} ({tunnel.get('streams', 0)} streams)"
            )
        else:
            self._p2p_status.setText(f"Status: {state} ({mode}) — device {status.get('device_id', '')}")

    def _on_p2p_offer(self) -> None:
        self._p2p_qr_timer.stop()
        result = get_p2p_service().create_offer()
        if not result.get("ok"):
            self._p2p_status.setText(f"Status: {result.get('error', result.get('code'))}")
            return
        payload = str(result.get("payload", ""))
        try:
            import qrcode

            image = qrcode.make(payload)
            buf = io.BytesIO()
            image.save(buf, format="PNG")
            self._p2p_qr_label.setPixmap(_qr_pixmap_from_png(buf.getvalue()))
            self._p2p_qr_label.show()
        except Exception as exc:  # noqa: BLE001 - QR is display-only
            self._p2p_qr_timer.stop()
            self._p2p_qr_label.hide()
            self._p2p_qr_label.clear()
            self._p2p_text.clear()
            self._p2p_text.hide()
            self._p2p_status.setText(f"Status: QR error — {exc}")
            return
        self._p2p_text.clear()
        self._p2p_text.hide()
        self._p2p_status.setText("Status: offer ready — scan the QR with phone")
        self._p2p_qr_timer.start(QR_VISIBLE_SECONDS * 1000)

    def _on_p2p_answer(self) -> None:
        text, ok = QInputDialog.getMultiLineText(self, "Maya P2P", "Paste the answer from phone:")
        if not ok or not text.strip():
            return
        result = get_p2p_service().accept_answer(text.strip())
        if result.get("ok"):
            self._p2p_status.setText("Status: connected")
        else:
            self._p2p_status.setText(f"Status: {result.get('error', result.get('code'))}")
        self._refresh_p2p_state()

    def _on_p2p_helper_new_room(self) -> None:
        from custom.tools.p2p_helper import random_room

        self._p2p_helper_room.setText(random_room())

    def _helper_inputs(self) -> tuple[str, str] | None:
        url = self._p2p_helper_url.text().strip()
        room = self._p2p_helper_room.text().strip()
        if not url or len(room) < 8:
            self._p2p_status.setText("Status: enter a helper URL and a room id (8+ chars)")
            return None
        return url, room

    def _run_p2p_helper(self, mode: str, url: str, room: str) -> None:
        self._p2p_helper_offer_btn.setEnabled(False)
        self._p2p_helper_answer_btn.setEnabled(False)
        self._p2p_status.setText(
            f"Status: helper {mode} — waiting for the phone (up to 120 s)…"
        )

        def work() -> None:
            service = get_p2p_service()
            if mode == "offer":
                result = service.helper_create_offer(url, room, timeout=120.0)
                message = (
                    "helper connected"
                    if result.get("ok")
                    else str(result.get("error") or result.get("code"))
                )
            else:
                result = service.helper_accept_offer(url, room, timeout=120.0)
                message = (
                    "helper answered"
                    if result.get("ok")
                    else str(result.get("error") or result.get("code"))
                )
            self._p2p_helper_done.emit(bool(result.get("ok")), message)

        threading.Thread(target=work, name="maya-p2p-helper", daemon=True).start()

    def _on_p2p_helper_offer(self) -> None:
        inputs = self._helper_inputs()
        if inputs is not None:
            self._run_p2p_helper("offer", inputs[0], inputs[1])

    def _on_p2p_helper_answer(self) -> None:
        inputs = self._helper_inputs()
        if inputs is not None:
            self._run_p2p_helper("answer", inputs[0], inputs[1])

    def _on_p2p_helper_done(self, ok: bool, message: str) -> None:
        self._p2p_helper_offer_btn.setEnabled(True)
        self._p2p_helper_answer_btn.setEnabled(True)
        self._refresh_p2p_state()
        self._p2p_status.setText(f"Status: {'OK' if ok else 'Error'} — {message}")

    def _on_p2p_approve(self) -> None:
        pending = get_p2p_service().pending_controls()
        if not pending:
            self._refresh_p2p_state()
            return
        detail = pending[0].get("details", {})
        preview = json.dumps(detail, ensure_ascii=False)[:400]
        answer = QMessageBox.question(
            self,
            "Maya P2P",
            f"Allow this remote input?\n\n{preview}",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        allowed = answer == QMessageBox.StandardButton.Yes
        result = get_p2p_service().approve_next_control(
            confirm=lambda _action, _details: allowed
        )
        if result.get("ok"):
            self._p2p_status.setText("Status: remote input approved")
        else:
            self._p2p_status.setText(f"Status: {result.get('error', result.get('code'))}")
        self._refresh_p2p_state()

    def _on_p2p_deny(self) -> None:
        result = get_p2p_service().deny_next_control()
        if result.get("ok"):
            self._p2p_status.setText("Status: remote input denied")
        else:
            self._p2p_status.setText(f"Status: {result.get('error', result.get('code'))}")
        self._refresh_p2p_state()

    def _on_p2p_tunnel_start(self) -> None:
        answer = QMessageBox.question(
            self,
            "Maya P2P",
            "Open 127.0.0.1:18421 and forward it to the paired phone's local API?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        allowed = answer == QMessageBox.StandardButton.Yes
        result = get_p2p_service().start_tunnel(
            "phone", confirm=lambda _action, _details: allowed
        )
        if result.get("ok"):
            self._p2p_status.setText(
                f"Status: tunnel listening on 127.0.0.1:{result.get('port', 0)}"
            )
        else:
            self._p2p_status.setText(f"Status: {result.get('error', result.get('code'))}")
        self._refresh_p2p_state()

    def _on_p2p_tunnel_stop(self) -> None:
        get_p2p_service().stop_tunnel()
        self._refresh_p2p_state()

    def _on_p2p_close(self) -> None:
        get_p2p_service().close()
        self._p2p_qr_timer.stop()
        self._p2p_qr_label.hide()
        self._p2p_qr_label.clear()
        self._p2p_text.hide()
        self._p2p_text.clear()
        self._refresh_p2p_state()

    def _expire_server_qr(self) -> None:
        """Hide an expired pairing QR. Expiry is silent by design."""
        self._server_qr_timer.stop()
        self._server_qr_label.hide()
        self._server_qr_label.clear()
        self._server_qr_status.setText("")
        self._server_qr_status.hide()

    def _expire_p2p_qr(self) -> None:
        """Hide an expired P2P offer QR."""
        self._p2p_qr_timer.stop()
        self._p2p_qr_label.hide()
        self._p2p_qr_label.clear()
        self._p2p_text.hide()
        self._p2p_text.clear()
        self._refresh_p2p_state()

    # -- phone server -------------------------------------------------

    def showEvent(self, event) -> None:  # noqa: N802 - Qt signature
        self._refresh_engine_state()
        self._refresh_cloud_state()
        self._refresh_security_state()
        self._refresh_server_state()
        self._refresh_p2p_state()
        super().showEvent(event)
        # Clicking Settings in the sidebar always lands on the settings list.
        if hasattr(self, "_index_view") and not self._index_view.isVisible():
            self._go_back()
        self._refresh_row_values()

    def shutdown(self) -> None:
        """Wait for a pending start before the page is destroyed (QThread safety)."""
        self._server_qr_timer.stop()
        self._p2p_qr_timer.stop()
        worker = self._server_start_worker
        if worker is not None and worker.isRunning():
            worker.wait(5000)
        self._server_start_worker = None
        hello = self._hello_worker
        if hello is not None and hello.isRunning():
            hello.wait(5000)
        self._hello_worker = None

    def closeEvent(self, event) -> None:  # noqa: N802 - Qt signature
        self.shutdown()
        super().closeEvent(event)

    def _refresh_server_state(self) -> None:
        """Match the card to the real server state (e.g. auto-started)."""
        if self._is_server_starting():
            return  # a worker owns the labels until it reports back
        try:
            svc = self._server_instance()
            running = bool(getattr(svc, "running", False))
        except Exception:  # noqa: BLE001 - never block the page
            running = False
            svc = None
        if running and svc is not None:
            current_ip = lan_ip() or svc.host
            self._server_status.setText(
                f"Status: Running on {current_ip}:{svc.bound_port or svc.port}"
            )
            self._server_start_btn.setEnabled(False)
            self._server_stop_btn.setEnabled(True)
            self._server_pin_btn.setEnabled(True)
            self._server_qr_btn.setEnabled(True)
        else:
            self._server_status.setText("Status: Stopped")
            self._server_start_btn.setEnabled(True)
            self._server_stop_btn.setEnabled(False)
            self._server_pin_btn.setEnabled(False)
            self._server_qr_btn.setEnabled(False)
            self._server_qr_timer.stop()
            self._server_qr_label.hide()
            self._server_qr_label.clear()
            self._server_qr_status.setText("")
            self._server_qr_status.hide()

    def _on_server_auto_toggled(self, checked: bool) -> None:
        """Persist the checkbox immediately (no Start click required)."""
        try:
            self._repository.update({"server.auto_start": bool(checked)})
        except SettingsError as exc:
            self._revert_switch(self._server_auto, not checked)
            self._server_status.setText(f"Status: Error — {exc}")

    def _is_server_starting(self) -> bool:
        worker = self._server_start_worker
        return worker is not None and worker.isRunning()

    def _server_instance(self):
        """The app-wide server instance (shared with auto-start)."""
        if self._server is None:
            self._server = self._server_factory()
        return self._server

    def _on_server_start(self) -> None:
        """Queue the server boot on a worker thread and return immediately."""
        if self._is_server_starting():
            return

        try:
            svc = self._server_instance()
        except Exception as exc:  # noqa: BLE001 - report, never crash
            self._server_status.setText(f"Status: Error — {exc}")
            self._server_start_btn.setEnabled(True)
            return

        self._server_status.setText("Status: Starting...")
        self._server_start_btn.setEnabled(False)
        self._server_stop_btn.setEnabled(False)
        self._server_pin_btn.setEnabled(False)
        self._server_qr_btn.setEnabled(False)

        worker = ServerStartWorker(svc, self)
        worker.finished_ok.connect(self._on_server_started)
        worker.failed.connect(self._on_server_start_failed)
        worker.finished.connect(self._release_server_start_worker)
        self._server_start_worker = worker
        try:
            worker.start()
        except Exception as exc:  # noqa: BLE001 - thread pool refusal is rare
            self._server_start_worker = None
            self._server_status.setText(f"Status: Error — {exc}")
            self._server_start_btn.setEnabled(True)
            worker.deleteLater()

    def _on_server_started(self, address: str) -> None:
        """Worker reported success (UI thread): show the real address."""
        self._server_status.setText(f"Status: Running on {address or 'this laptop'}")
        self._server_start_btn.setEnabled(False)
        self._server_stop_btn.setEnabled(True)
        self._server_pin_btn.setEnabled(True)
        self._server_qr_btn.setEnabled(True)
        # persist auto_start (the checkbox is the user's intent, not the server)
        try:
            self._repository.update({"server.auto_start": self._server_auto.isChecked()})
        except SettingsError as exc:
            logger.warning("Could not persist server.auto_start: %s", exc)

    def _on_server_start_failed(self, message: str) -> None:
        """Worker reported an error (UI thread): show it and allow a retry."""
        self._server_status.setText(f"Status: Error — {message}")
        self._server_start_btn.setEnabled(True)
        self._server_stop_btn.setEnabled(False)
        self._server_pin_btn.setEnabled(False)
        self._server_qr_btn.setEnabled(False)

    def _release_server_start_worker(self) -> None:
        """QThread finished (UI thread): drop the reference and free the thread."""
        worker = self._server_start_worker
        self._server_start_worker = None
        if worker is not None:
            worker.deleteLater()

    def _on_server_stop(self) -> None:
        if self._is_server_starting():
            return  # let the pending start report back first
        svc = self._server
        self._server_start_btn.setEnabled(False)
        self._server_stop_btn.setEnabled(False)
        self._server_pin_btn.setEnabled(False)
        self._server_qr_btn.setEnabled(False)
        self._server_status.setText("Status: Stopping...")
        if svc is not None:
            try:
                svc.stop()
            except Exception:  # noqa: BLE001 - stop must never crash the page
                pass
        self._server = None
        self._server_status.setText("Status: Stopped")
        self._server_pin_label.setText("Pairing PIN: —")
        self._server_qr_timer.stop()
        self._server_qr_label.hide()
        self._server_qr_label.clear()
        self._server_qr_status.setText("")
        self._server_qr_status.hide()
        self._server_start_btn.setEnabled(True)

    def _on_server_pin(self) -> None:
        svc = self._server
        if svc is None or not svc.running:
            self._server_pin_label.setText("Pairing PIN: start server first")
            return
        try:
            pin, expires_at = svc.pairing.generate_pin()
            import time
            minutes = max(1, int((expires_at - time.time()) / 60))
            self._server_pin_label.setText(f"Pairing PIN: {pin}  (valid ~{minutes} min)")
        except Exception as exc:  # noqa: BLE001
            self._server_pin_label.setText(f"Pairing PIN: error — {exc}")

    def _on_server_qr(self) -> None:
        self._server_qr_timer.stop()
        svc = self._server
        if svc is None or not svc.running:
            self._server_qr_status.setText("Start the phone server first.")
            self._server_qr_status.show()
            self._server_qr_label.hide()
            return
        try:
            host = lan_ip() or (svc.host or "")
            port = int(svc.bound_port or svc.port)
            laptop_name = socket.gethostname() or "Maya-Laptop"
            payload = svc.pairing.generate_qr(host, port, laptop_name)
            import qrcode
            img = qrcode.make(json.dumps(payload, separators=(",", ":")))
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            self._server_qr_label.setPixmap(_qr_pixmap_from_png(buf.getvalue()))
            self._server_qr_label.show()
            self._server_qr_status.setText("")
            self._server_qr_status.hide()
            expires_at = svc.pairing.qr_expires_at()
            ttl = (
                QR_VISIBLE_SECONDS
                if expires_at is None
                else max(0.0, float(expires_at) - time.time())
            )
            self._server_qr_timer.start(max(1, int(ttl * 1000)))
        except Exception as exc:  # noqa: BLE001
            self._server_qr_timer.stop()
            self._server_qr_label.hide()
            self._server_qr_status.setText(f"QR error — {exc}")
            self._server_qr_status.show()

    # -- data ---------------------------------------------------------

    def _load(self) -> None:
        self._loading = True
        try:
            current = str(self._repository.get("ui.theme", "system")).lower()
            index = self._theme_combo.findData(current if current in MODES else "system")
            self._theme_combo.setCurrentIndex(max(0, index))
            self._sync_theme_choices()

            self._close_to_tray.setChecked(
                bool(self._repository.get("ui.close_to_tray", True))
            )
            self._minimize_to_tray.setChecked(
                bool(self._repository.get("ui.minimize_to_tray", True))
            )
            self._start_minimized.setChecked(
                bool(self._repository.get("ui.start_minimized", False))
            )
            self._refresh_engine_state()
            self._refresh_cloud_state()
            stored_prompt = str(self._repository.get("cloud.system_prompt", "") or "")
            if self._cloud_prompt_input.toPlainText().strip() != stored_prompt.strip():
                self._cloud_prompt_input.setPlainText(stored_prompt)
            self._refresh_phone_remote_state()
            self._refresh_bluetooth_remote_state()
            self._refresh_wan_remote_state()
            self._watchdog_idle.setValue(
                int(self._repository.get("security.watchdog.idle_lock_minutes", 0) or 0)
            )
            self._watchdog_session.setValue(
                int(self._repository.get("security.watchdog.max_session_minutes", 0) or 0)
            )
            self._watchdog_voice.setValue(
                int(self._repository.get("security.watchdog.voice_check_minutes", 0) or 0)
            )
        finally:
            self._loading = False
        self._saved_changes = self._changes()
        self._dirty_chip.hide()
        self._discard_button.setEnabled(False)
        self._save_button.setEnabled(False)
        self._refresh_row_values()

    def _changes(self) -> dict[str, Any]:
        changes: dict[str, Any] = {
            "ui.theme": str(self._theme_combo.currentData()),
            "ui.close_to_tray": self._close_to_tray.isChecked(),
            "ui.minimize_to_tray": self._minimize_to_tray.isChecked(),
            "ui.start_minimized": self._start_minimized.isChecked(),
        }
        # Only stage watchdog keys that already exist or were changed from 0,
        # so an untouched file never gets rewritten with defaults.
        for key, spin in (
            ("security.watchdog.idle_lock_minutes", self._watchdog_idle),
            ("security.watchdog.max_session_minutes", self._watchdog_session),
            ("security.watchdog.voice_check_minutes", self._watchdog_voice),
        ):
            value = int(spin.value())
            if value != 0 or self._repository.get(key, None) is not None:
                changes[key] = value
        return changes

    # -- actions ------------------------------------------------------

    def save(self) -> bool:
        changes = self._changes()
        try:
            backup = self._repository.update(changes)
        except SettingsError as exc:
            self._set_status(str(exc), "error")
            return False

        if backup is None:
            self._set_status("No changes to save.", "neutral")
        else:
            self._set_status(f"Saved. Backup: {backup.name}", "ok")
            self.settings_saved.emit(changes)
            self._load()

        self.theme_changed.emit(changes["ui.theme"])
        return True

    def discard_changes(self) -> None:
        """Reload the saved YAML values and drop any staged edits."""
        self._load()
        self._set_status("Changes discarded.", "neutral")

    def sync_theme(self, mode: str) -> None:
        """Mirror a theme picked from the header toggle without dirtying settings."""
        if mode not in MODES:
            return
        index = self._theme_combo.findData(mode)
        if index < 0:
            return
        self._loading = True
        try:
            self._theme_combo.setCurrentIndex(index)
            self._sync_theme_choices()
        finally:
            self._loading = False
        self._saved_changes["ui.theme"] = mode
        self._update_dirty_state()

    def _open_backups(self) -> None:
        folder = self._repository.backup_dir
        Path(folder).mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    def _set_status(self, text: str, state: str) -> None:
        self._status.setText(text)
        self._status.setProperty("state", state)
        self._status.style().unpolish(self._status)
        self._status.style().polish(self._status)

    # -- test seams ---------------------------------------------------

    def set_theme_choice(self, mode: str) -> None:
        index = self._theme_combo.findData(mode)
        if index >= 0:
            self._theme_combo.setCurrentIndex(index)
        self._sync_theme_choices()

    def set_startup_choices(
        self,
        *,
        close_to_tray: bool,
        minimize_to_tray: bool,
        start_minimized: bool,
    ) -> None:
        self._close_to_tray.setChecked(close_to_tray)
        self._minimize_to_tray.setChecked(minimize_to_tray)
        self._start_minimized.setChecked(start_minimized)

    @property
    def status_text(self) -> str:
        return self._status.text()
