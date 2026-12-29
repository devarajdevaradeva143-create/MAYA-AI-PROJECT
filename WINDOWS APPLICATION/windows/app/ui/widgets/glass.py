"""Neon glass widgets for the Maya Voice + Chat screens (mockup design).

Shared building blocks: glowing glass panels, the animated waveform, the
microphone orb, the mini crystal orb badge, the live clock, the "Try Saying"
suggestion card and the immersive page background. Colours come from the
`app.ui.theme` neon tokens only — never raw hex values in pages.
"""

from __future__ import annotations

import math
import random
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
    QRadialGradient,
)
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from app.ui.theme import NEON_BLUE, NEON_CYAN

_ASSETS_DIR = Path(__file__).resolve().parents[1] / "assets"


def asset_path(name: str) -> Path:
    """Resolve a bundled asset in dev and frozen (PyInstaller) builds."""
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
        candidate = base / "app" / "ui" / "assets" / name
        if candidate.exists():
            return candidate
    return _ASSETS_DIR / name


def apply_glow(
    widget: QWidget,
    color: str = NEON_CYAN,
    radius: float = 48.0,
    opacity: float = 0.55,
) -> QGraphicsDropShadowEffect:
    """Soft neon halo behind `widget` (hero elements only: one render pass)."""
    effect = QGraphicsDropShadowEffect(widget)
    effect.setBlurRadius(radius)
    effect.setColor(QColor(color))
    effect.setOffset(0, 0)
    effect.setOpacity(opacity)
    widget.setGraphicsEffect(effect)
    return effect


class ClockLabel(QLabel):
    """Live `Wed, 11 Dec 2026  ·  10:24 PM` label (updates every second)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("clockLabel")
        self.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._refresh)
        self._timer.start()
        self._refresh()

    def _refresh(self) -> None:
        now = datetime.now()
        hour = now.strftime("%I").lstrip("0") or "12"
        self.setText(
            f"{now.strftime('%a, %d %b %Y')}  ·  {hour}{now.strftime(':%M %p')}"
        )


class WaveGlyph(QWidget):
    """Small vertical-bar waveform glyph (brand line, mic pill, footer)."""

    def __init__(
        self,
        parent: QWidget | None = None,
        width: int = 28,
        height: int = 20,
    ) -> None:
        super().__init__(parent)
        self.setFixedSize(width, height)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def paintEvent(self, event: Any) -> None:  # noqa: N802 - Qt signature
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        heights = (0.42, 0.78, 1.0, 0.62, 0.36)
        count = len(heights)
        gap = self.width() * 0.09
        bar_w = (self.width() - gap * (count - 1)) / count
        mid = self.height() / 2.0
        painter.setPen(Qt.PenStyle.NoPen)
        for i, frac in enumerate(heights):
            bar_h = max(bar_w, self.height() * frac)
            rect = QRectF(i * (bar_w + gap), mid - bar_h / 2.0, bar_w, bar_h)
            gradient = QLinearGradient(rect.topLeft(), rect.bottomLeft())
            gradient.setColorAt(0.0, QColor(NEON_CYAN))
            gradient.setColorAt(1.0, QColor(NEON_BLUE))
            painter.setBrush(gradient)
            painter.drawRoundedRect(rect, bar_w / 2.0, bar_w / 2.0)
        painter.end()


class WaveformWidget(QWidget):
    """Symmetric animated waveform bars: gentle hum idle, lively while listening."""

    BAR_COUNT = 44
    BAR_WIDTH = 5
    BAR_GAP = 6

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._active = False
        self._level = 1.0
        self._phase = 0.0
        self._heights = [0.10] * self.BAR_COUNT
        # Deterministic per-bar energy so the pattern never flickers randomly.
        self._seed = [
            0.55 + 0.45 * math.sin(i * 1.7) ** 2 for i in range(self.BAR_COUNT)
        ]
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setMinimumHeight(90)
        self._timer = QTimer(self)
        self._timer.setInterval(33)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    # -- api ----------------------------------------------------------

    def set_active(self, active: bool) -> None:
        """Listening state: taller, faster bars."""
        self._active = active

    def set_level(self, level: float) -> None:
        """Amplitude scale 0..1 (voice level when the service exposes it)."""
        self._level = max(0.2, min(1.0, level))

    def sizeHint(self) -> QSize:  # noqa: N802 - Qt signature
        return QSize(460, 130)

    # -- animation ----------------------------------------------------

    def showEvent(self, event: Any) -> None:  # noqa: N802 - Qt signature
        super().showEvent(event)
        self._timer.start()

    def hideEvent(self, event: Any) -> None:  # noqa: N802 - Qt signature
        super().hideEvent(event)
        self._timer.stop()

    def _tick(self) -> None:
        self._phase += 0.22 if self._active else 0.06
        n = self.BAR_COUNT
        for i in range(n):
            wave = 0.5 + 0.5 * math.sin(self._phase * 2.0 + i * 0.55)
            wave2 = 0.5 + 0.5 * math.sin(self._phase * 0.9 - i * 0.31)
            if self._active:
                amp = (0.35 + 0.65 * wave * wave2) * self._seed[i] * self._level
            else:
                amp = 0.26 + 0.16 * wave
            target = min(1.0, amp)
            self._heights[i] += (target - self._heights[i]) * 0.28
        self.update()

    def paintEvent(self, event: Any) -> None:  # noqa: N802 - Qt signature
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        n = self.BAR_COUNT
        total_w = n * self.BAR_WIDTH + (n - 1) * self.BAR_GAP
        x0 = (self.width() - total_w) / 2.0
        mid = self.height() / 2.0
        max_half = max(6.0, mid - 6.0)
        painter.setPen(Qt.PenStyle.NoPen)
        for i, height in enumerate(self._heights):
            env = math.sin(math.pi * (i + 0.5) / n) ** 0.8
            half = max(3.0, height * env * max_half)
            x = x0 + i * (self.BAR_WIDTH + self.BAR_GAP)
            rect = QRectF(x, mid - half, self.BAR_WIDTH, half * 2.0)
            gradient = QLinearGradient(rect.topLeft(), rect.bottomLeft())
            alpha = int(70 + 170 * env)
            top = QColor(NEON_CYAN)
            top.setAlpha(alpha)
            bottom = QColor(NEON_BLUE)
            bottom.setAlpha(alpha)
            gradient.setColorAt(0.0, top)
            gradient.setColorAt(1.0, bottom)
            painter.setBrush(gradient)
            painter.drawRoundedRect(rect, 2.5, 2.5)
        painter.end()


def _draw_mic_glyph(painter: QPainter, center: QPointF, scale: float) -> None:
    """White microphone glyph (capsule + stand arc + stem + base), centered."""
    painter.save()
    painter.translate(center)
    painter.scale(scale, scale)

    white = QColor("#FFFFFF")
    stroke = QPen(white, 5.0)
    stroke.setCapStyle(Qt.PenCapStyle.RoundCap)
    stroke.setJoinStyle(Qt.PenJoinStyle.RoundJoin)

    # Mic body (capsule).
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(white)
    painter.drawRoundedRect(QRectF(-11, -32, 22, 36), 11, 11)

    # Stand arc: bottom semicircle under the body (left -> bottom -> right).
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(stroke)
    arc = QPainterPath()
    arc.moveTo(-16, 4)
    arc.arcTo(QRectF(-16, -12, 32, 32), 180, 0)
    painter.drawPath(arc)

    # Stem + base.
    painter.drawLine(QPointF(0, 20), QPointF(0, 28))
    painter.drawLine(QPointF(-12, 28), QPointF(12, 28))
    painter.restore()


class MicOrbWidget(QWidget):
    """Glowing microphone orb; click/tap/space toggles listening (emits `clicked`)."""

    clicked = Signal()

    def __init__(self, parent: QWidget | None = None, size: int = 176) -> None:
        super().__init__(parent)
        self.setFixedSize(size, size)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName("Microphone")
        self.setToolTip("Tap to start or stop listening")
        self._listening = False
        self._phase = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(33)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    # -- api ----------------------------------------------------------

    def set_listening(self, listening: bool) -> None:
        self._listening = listening
        self.update()

    def is_listening(self) -> bool:
        return self._listening

    # -- input --------------------------------------------------------

    def mousePressEvent(self, event: Any) -> None:  # noqa: N802 - Qt signature
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
            event.accept()
            return
        super().mousePressEvent(event)

    def keyPressEvent(self, event: Any) -> None:  # noqa: N802 - Qt signature
        if event.key() in (
            Qt.Key.Key_Space,
            Qt.Key.Key_Return,
            Qt.Key.Key_Enter,
        ):
            self.clicked.emit()
            event.accept()
            return
        super().keyPressEvent(event)

    # -- animation ----------------------------------------------------

    def showEvent(self, event: Any) -> None:  # noqa: N802 - Qt signature
        super().showEvent(event)
        self._timer.start()

    def hideEvent(self, event: Any) -> None:  # noqa: N802 - Qt signature
        super().hideEvent(event)
        self._timer.stop()

    def _tick(self) -> None:
        self._phase += 0.18
        self.update()

    def paintEvent(self, event: Any) -> None:  # noqa: N802 - Qt signature
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        center = QPointF(self.width() / 2.0, self.height() / 2.0)
        base_r = self.width() / 2.0 - 8.0
        pulse = (math.sin(self._phase) * 0.5 + 0.5) if self._listening else 0.5

        # Soft outer halo (breathes while listening).
        halo_r = base_r * 1.18
        halo = QRadialGradient(center, halo_r)
        halo_a = int(50 + 60 * pulse) if self._listening else 46
        halo_mid = QColor(NEON_CYAN)
        halo_mid.setAlpha(halo_a)
        halo_edge = QColor(NEON_CYAN)
        halo_edge.setAlpha(0)
        halo.setColorAt(0.0, halo_mid)
        halo.setColorAt(0.62, halo_mid)
        halo.setColorAt(1.0, halo_edge)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(halo)
        painter.drawEllipse(center, halo_r, halo_r)

        # Outer glow ring.
        ring_r = base_r * (0.88 + 0.035 * pulse) if self._listening else base_r * 0.88
        ring = QPen(QColor(NEON_CYAN), 3.5)
        ring.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(ring)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(center, ring_r, ring_r)

        # Inner disc.
        disc = QRadialGradient(QPointF(center.x(), center.y() - ring_r * 0.18), ring_r)
        disc.setColorAt(0.0, QColor("#0E3358"))
        disc.setColorAt(1.0, QColor("#071A33"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(disc)
        painter.drawEllipse(center, ring_r - 5.0, ring_r - 5.0)

        # Microphone glyph.
        _draw_mic_glyph(painter, center, ring_r / 48.0)
        painter.end()


class MayaAvatar(QWidget):
    """Circular neon Maya avatar (page headers + assistant chat bubbles).

    Painted (no bundled photo needed): glowing cyan ring, deep-blue glass
    disc and a white "M" monogram, matching the mockup avatar badges.
    """

    def __init__(self, parent: QWidget | None = None, size: int = 44) -> None:
        super().__init__(parent)
        self.setObjectName("mayaAvatar")
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def paintEvent(self, event: Any) -> None:  # noqa: N802 - Qt signature
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        center = QPointF(self.width() / 2.0, self.height() / 2.0)
        r = min(self.width(), self.height()) / 2.0 - 2.0

        # Soft cyan halo behind the badge.
        halo = QRadialGradient(center, r)
        halo_mid = QColor(NEON_CYAN)
        halo_mid.setAlpha(70)
        halo_edge = QColor(NEON_CYAN)
        halo_edge.setAlpha(0)
        halo.setColorAt(0.0, halo_mid)
        halo.setColorAt(0.68, halo_mid)
        halo.setColorAt(1.0, halo_edge)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(halo)
        painter.drawEllipse(center, r, r)

        # Glass disc + neon ring.
        ring_r = r * 0.86
        disc = QRadialGradient(
            QPointF(center.x() - ring_r * 0.25, center.y() - ring_r * 0.30),
            ring_r * 1.4,
        )
        disc.setColorAt(0.0, QColor("#2B6FB8"))
        disc.setColorAt(0.55, QColor("#0E3358"))
        disc.setColorAt(1.0, QColor("#061A33"))
        painter.setBrush(disc)
        painter.setPen(QPen(QColor(NEON_CYAN), max(1.6, ring_r * 0.09)))
        painter.drawEllipse(center, ring_r, ring_r)

        # Stylised "M" monogram.
        path = QPainterPath()
        path.moveTo(center.x() - ring_r * 0.42, center.y() + ring_r * 0.34)
        path.lineTo(center.x() - ring_r * 0.42, center.y() - ring_r * 0.30)
        path.lineTo(center.x(), center.y() + ring_r * 0.10)
        path.lineTo(center.x() + ring_r * 0.42, center.y() - ring_r * 0.30)
        path.lineTo(center.x() + ring_r * 0.42, center.y() + ring_r * 0.34)
        pen = QPen(QColor("#EAF8FF"), max(2.0, ring_r * 0.15))
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)

        # Sparkle accent (top-right of the monogram).
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(NEON_CYAN))
        painter.drawEllipse(
            QPointF(center.x() + ring_r * 0.30, center.y() - ring_r * 0.46),
            max(1.4, ring_r * 0.07),
            max(1.4, ring_r * 0.07),
        )
        painter.end()


class WifiBadge(QWidget):
    """Small neon Wi-Fi glyph used in the Chat header (mockup)."""

    def __init__(self, parent: QWidget | None = None, size: int = 22) -> None:
        super().__init__(parent)
        self.setObjectName("wifiBadge")
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAccessibleName("Connected")

    def paintEvent(self, event: Any) -> None:  # noqa: N802 - Qt signature
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w = float(self.width())
        h = float(self.height())
        origin = QPointF(w / 2.0, h * 0.78)
        pen = QPen(QColor(NEON_CYAN), max(1.4, w * 0.075))
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for factor in (0.78, 0.54, 0.30):
            radius = w * 0.42 * factor
            rect = QRectF(
                origin.x() - radius,
                origin.y() - radius,
                radius * 2.0,
                radius * 2.0,
            )
            painter.drawArc(rect, 45 * 16, 90 * 16)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(NEON_CYAN))
        dot = max(1.3, w * 0.075)
        painter.drawEllipse(origin, dot, dot)
        painter.end()


class OrbBadge(QWidget):
    """Mini crystal orb (assistant chat avatar) with a soft cyan glow."""

    def __init__(self, parent: QWidget | None = None, size: int = 34) -> None:
        super().__init__(parent)
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def paintEvent(self, event: Any) -> None:  # noqa: N802 - Qt signature
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        center = QPointF(self.width() / 2.0, self.height() / 2.0)
        r = min(self.width(), self.height()) / 2.0 - 2.0

        glow = QRadialGradient(center, r)
        glow_top = QColor(NEON_CYAN)
        glow_top.setAlpha(70)
        glow_edge = QColor(NEON_CYAN)
        glow_edge.setAlpha(0)
        glow.setColorAt(0.0, glow_top)
        glow.setColorAt(0.55, glow_top)
        glow.setColorAt(1.0, glow_edge)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(glow)
        painter.drawEllipse(center, r, r)

        painter.setPen(QPen(QColor(NEON_CYAN), 1.6))
        painter.setBrush(QColor("#071A33"))
        painter.drawEllipse(center, r * 0.78, r * 0.78)

        # Inner diamond ("crystal" facet).
        diamond = QPolygonF(
            [
                QPointF(center.x(), center.y() - r * 0.42),
                QPointF(center.x() + r * 0.42, center.y()),
                QPointF(center.x(), center.y() + r * 0.42),
                QPointF(center.x() - r * 0.42, center.y()),
            ]
        )
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(NEON_CYAN), 1.4))
        painter.drawPolygon(diamond)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#FFFFFF"))
        painter.drawEllipse(center, r * 0.12, r * 0.12)
        painter.end()


class GlassPanel(QFrame):
    """Translucent neon panel; `glow` adds a drop-shadow halo (hero elements)."""

    def __init__(self, parent: QWidget | None = None, glow: float | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("glassPanel")
        if glow:
            apply_glow(self, radius=glow)


class TrySayingCard(QFrame):
    """Right-hand 'Try Saying' card; emits `suggestion_chosen(text)`."""

    suggestion_chosen = Signal(str)
    CARD_WIDTH = 320

    DEFAULT_ITEMS: tuple[str, ...] = (
        "What is the weather today?",
        "Open YouTube",
        "Explain graph theory",
        "Set a reminder for 5 PM",
        "Open Google",
        "Make a note",
        "What can you do?",
    )

    def __init__(
        self,
        items: tuple[str, ...] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("glassPanel")
        # Max, not fixed: inside the scroll area the card shrinks to the
        # viewport width when a vertical scrollbar appears instead of
        # clipping its right edge.
        self.setMaximumWidth(self.CARD_WIDTH)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 16)
        layout.setSpacing(8)

        header = QLabel("💡  Try Saying")
        header.setObjectName("glassCardTitle")
        arrow = QLabel("›")
        arrow.setObjectName("glassCardHint")
        arrow.setStyleSheet("font-size: 20px;")
        top = QHBoxLayout()
        top.addWidget(header)
        top.addStretch(1)
        top.addWidget(arrow)
        layout.addLayout(top)

        for text in items or self.DEFAULT_ITEMS:
            button = QPushButton(f"“{text}”")
            button.setObjectName("tryChip")
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setAccessibleName(f"Try saying: {text}")
            button.clicked.connect(
                lambda _checked=False, t=text: self.suggestion_chosen.emit(t)
            )
            layout.addWidget(button)

        layout.addStretch(1)


class BackgroundWidget(QWidget):
    """Full-bleed page background: bundled photo, else a painted navy fallback.

    Drop a photo at `app/ui/assets/bg_maya.png` and it is picked up on the
    next launch; until then (or if the file is missing) a dark-blue gradient
    with soft bokeh and a vignette is painted instead — never a blank page.
    """

    FALLBACK_TOP = "#061426"
    FALLBACK_MID = "#0A2038"
    FALLBACK_BOTTOM = "#030A14"
    OVERLAY_ALPHA = 150

    def __init__(
        self,
        parent: QWidget | None = None,
        image_name: str = "bg_maya.png",
    ) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self._image_name = image_name
        self._pixmap = QPixmap()
        self._fallback_cache: QPixmap | None = None
        self._fallback_size: tuple[int, int] = (0, 0)
        path = asset_path(image_name)
        if path.exists():
            self._pixmap = QPixmap(str(path))

    # -- api ----------------------------------------------------------

    def has_photo(self) -> bool:
        return not self._pixmap.isNull()

    def set_image(self, path: str | Path) -> bool:
        """Load a background photo at runtime; returns True on success."""
        pixmap = QPixmap(str(path))
        if pixmap.isNull():
            return False
        self._pixmap = pixmap
        self._fallback_cache = None
        self.update()
        return True

    # -- painting -----------------------------------------------------

    def resizeEvent(self, event: Any) -> None:  # noqa: N802 - Qt signature
        super().resizeEvent(event)
        if self._fallback_size != (self.width(), self.height()):
            self._fallback_cache = None

    def paintEvent(self, event: Any) -> None:  # noqa: N802 - Qt signature
        del event
        painter = QPainter(self)
        if not self._pixmap.isNull():
            self._paint_photo(painter)
        else:
            self._paint_fallback(painter)
        painter.end()

    def _paint_photo(self, painter: QPainter) -> None:
        scaled = self._pixmap.scaled(
            self.size(),
            Qt.AspectRatioMode.KeepAspectRatioByExpanding,
            Qt.TransformationMode.SmoothTransformation,
        )
        x = (scaled.width() - self.width()) // 2
        y = (scaled.height() - self.height()) // 2
        painter.drawPixmap(-x, -y, scaled)
        overlay = QColor(3, 10, 24, self.OVERLAY_ALPHA)
        painter.fillRect(self.rect(), overlay)

    def _paint_fallback(self, painter: QPainter) -> None:
        cache = self._fallback_cache
        if cache is None or self._fallback_size != (self.width(), self.height()):
            cache = self._render_fallback()
            self._fallback_cache = cache
            self._fallback_size = (self.width(), self.height())
        painter.drawPixmap(0, 0, cache)

    def _render_fallback(self) -> QPixmap:
        size = self.size().expandedTo(QSize(1, 1))
        pixmap = QPixmap(size)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        gradient = QLinearGradient(0, 0, 0, pixmap.height())
        gradient.setColorAt(0.0, QColor(self.FALLBACK_TOP))
        gradient.setColorAt(0.5, QColor(self.FALLBACK_MID))
        gradient.setColorAt(1.0, QColor(self.FALLBACK_BOTTOM))
        painter.fillRect(pixmap.rect(), gradient)

        # Soft city-light bokeh (deterministic, like the mockup photo).
        rng = random.Random(42)
        palette = (QColor(NEON_CYAN), QColor(NEON_BLUE), QColor("#BFE3FF"))
        for _ in range(24):
            cx = rng.uniform(0, pixmap.width())
            cy = rng.uniform(0, pixmap.height())
            radius = rng.uniform(10.0, 52.0)
            color = QColor(rng.choice(palette))
            color.setAlpha(rng.randint(8, 26))
            glow = QRadialGradient(QPointF(cx, cy), radius)
            glow.setColorAt(0.0, color)
            glow_edge = QColor(color)
            glow_edge.setAlpha(0)
            glow.setColorAt(1.0, glow_edge)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(glow)
            painter.drawEllipse(QPointF(cx, cy), radius, radius)

        # Vignette so text stays readable in the middle.
        vignette = QRadialGradient(
            QPointF(pixmap.width() / 2.0, pixmap.height() / 2.0),
            min(pixmap.width(), pixmap.height()) * 0.75,
        )
        vignette.setColorAt(0.5, QColor(0, 0, 0, 0))
        vignette.setColorAt(1.0, QColor(0, 0, 0, 110))
        painter.fillRect(pixmap.rect(), vignette)
        painter.end()
        return pixmap
