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
    QIcon,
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


def wave_icon(color: str = NEON_CYAN, size: int = 28) -> QIcon:
    """Painted waveform-bars icon (voice circle, try chips)."""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(color))
    heights = (0.36, 0.68, 1.0, 0.58, 0.30)
    bar_w = size * 0.11
    gap = (size * 0.86 - len(heights) * bar_w) / (len(heights) - 1)
    left = size * 0.07
    for i, frac in enumerate(heights):
        bar_h = max(bar_w, size * 0.86 * frac)
        painter.drawRoundedRect(
            QRectF(left + i * (bar_w + gap), (size - bar_h) / 2.0, bar_w, bar_h),
            bar_w / 2.0,
            bar_w / 2.0,
        )
    painter.end()
    return QIcon(pixmap)


def mic_icon(color: str = NEON_CYAN, size: int = 28) -> QIcon:
    """Painted microphone icon (Mode circle button)."""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    scale = size / 44.0
    painter.translate(size / 2.0, size / 2.0)
    painter.scale(scale, scale)
    tint = QColor(color)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(tint)
    painter.drawRoundedRect(QRectF(-7.5, -20.0, 15.0, 24.0), 7.5, 7.5)
    pen = QPen(tint, 3.4)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    arc = QPainterPath()
    arc.moveTo(-12.0, 1.0)
    arc.arcTo(QRectF(-12.0, -9.0, 24.0, 24.0), 180, 0)
    painter.drawPath(arc)
    painter.drawLine(QPointF(0.0, 16.0), QPointF(0.0, 22.0))
    painter.drawLine(QPointF(-8.0, 22.0), QPointF(8.0, 22.0))
    painter.end()
    return QIcon(pixmap)


def speaker_icon(color: str = NEON_CYAN, size: int = 28) -> QIcon:
    """Painted speaker + sound-wave icon (Volume circle button)."""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    scale = size / 56.0
    painter.translate(size / 2.0, size / 2.0)
    painter.scale(scale, scale)
    tint = QColor(color)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(tint)
    body = QPolygonF(
        [
            QPointF(-18.0, -6.0),
            QPointF(-10.0, -6.0),
            QPointF(-1.0, -14.0),
            QPointF(-1.0, 14.0),
            QPointF(-10.0, 6.0),
            QPointF(-18.0, 6.0),
        ]
    )
    painter.drawPolygon(body)
    pen = QPen(tint, 3.0)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    for radius in (9.0, 15.0):
        painter.drawArc(
            QRectF(-2.0 - radius, -radius, radius * 2.0, radius * 2.0),
            -45 * 16,
            90 * 16,
        )
    painter.end()
    return QIcon(pixmap)


class BulbGlyph(QWidget):
    """Painted cyan light-bulb outline for the 'Try Saying' card header."""

    def __init__(self, parent: QWidget | None = None, size: int = 22) -> None:
        super().__init__(parent)
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def paintEvent(self, event: Any) -> None:  # noqa: N802 - Qt signature
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        scale = min(self.width(), self.height()) / 24.0
        painter.translate(self.width() / 2.0, self.height() / 2.0)
        painter.scale(scale, scale)
        pen = QPen(QColor(NEON_CYAN), 2.0)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        # Bulb glass.
        painter.drawEllipse(QPointF(0.0, -4.0), 7.0, 7.5)
        # Neck + base.
        painter.drawLine(QPointF(-3.2, 3.6), QPointF(-2.4, 7.2))
        painter.drawLine(QPointF(3.2, 3.6), QPointF(2.4, 7.2))
        painter.drawLine(QPointF(-2.6, 9.4), QPointF(2.6, 9.4))
        # Rays.
        for angle in (-150, -90, -30):
            rad = math.radians(angle)
            start = QPointF(math.cos(rad) * 9.4, -4.0 + math.sin(rad) * 9.4)
            end = QPointF(math.cos(rad) * 11.6, -4.0 + math.sin(rad) * 11.6)
            painter.drawLine(start, end)
        painter.end()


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
    """Symmetric glowing equalizer bars around the orb (mockup 58075.png).

    Two tall lobes flank the orb and taper into tiny dots toward the edges;
    idle keeps a lively hum and listening pushes the amplitude to full scale.
    """

    BAR_COUNT = 50
    BAR_WIDTH = 5.0
    BAR_GAP = 6.5

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._active = False
        self._level = 1.0
        self._phase = 0.0
        self._heights = [0.45] * self.BAR_COUNT
        # Deterministic per-bar energy so the pattern never flickers randomly.
        self._seed = [
            0.50 + 0.50 * abs(math.sin(i * 0.83 + 0.4)) for i in range(self.BAR_COUNT)
        ]
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setMinimumHeight(140)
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
        return QSize(580, 160)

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
                amp = (0.40 + 0.60 * wave * wave2) * self._seed[i] * self._level
            else:
                amp = 0.30 + 0.55 * wave * self._seed[i]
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
        max_half = max(8.0, mid - 8.0)
        painter.setPen(Qt.PenStyle.NoPen)
        for i, height in enumerate(self._heights):
            t = (i + 0.5) / n
            # Two lobes flank the orb, dipping at centre and fading at edges.
            env = (
                math.sin(math.pi * t) ** 0.55
                * (0.28 + 0.72 * math.sin(2.0 * math.pi * t) ** 2)
            )
            half = max(2.4, height * env * max_half)
            x = x0 + i * (self.BAR_WIDTH + self.BAR_GAP)
            alpha = int(90 + 165 * min(1.0, env * 1.6))
            # Soft neon glow behind each bar.
            glow_color = QColor(NEON_CYAN)
            glow_color.setAlpha(int(alpha * 0.30))
            painter.setBrush(glow_color)
            painter.drawRoundedRect(
                QRectF(x - 2.5, mid - half - 2.5, self.BAR_WIDTH + 5.0, half * 2.0 + 5.0),
                5.0,
                5.0,
            )
            rect = QRectF(x, mid - half, self.BAR_WIDTH, half * 2.0)
            gradient = QLinearGradient(rect.topLeft(), rect.bottomLeft())
            top = QColor("#9CEBFF")
            top.setAlpha(alpha)
            middle = QColor(NEON_CYAN)
            middle.setAlpha(alpha)
            bottom = QColor(NEON_BLUE)
            bottom.setAlpha(alpha)
            gradient.setColorAt(0.0, top)
            gradient.setColorAt(0.5, middle)
            gradient.setColorAt(1.0, bottom)
            painter.setBrush(gradient)
            painter.drawRoundedRect(rect, self.BAR_WIDTH / 2.0, self.BAR_WIDTH / 2.0)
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
    arc.arcTo(QRectF(-16, -12, 32, 32), 180, 180)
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
        base_r = self.width() / 2.0 - 6.0
        pulse = (math.sin(self._phase) * 0.5 + 0.5) if self._listening else 0.5

        # Soft outer halo (breathes while listening).
        halo_r = base_r
        halo = QRadialGradient(center, halo_r)
        halo_a = int(70 + 70 * pulse) if self._listening else 62
        halo_mid = QColor(NEON_CYAN)
        halo_mid.setAlpha(halo_a)
        halo_edge = QColor(NEON_CYAN)
        halo_edge.setAlpha(0)
        halo.setColorAt(0.0, halo_mid)
        halo.setColorAt(0.58, halo_mid)
        halo.setColorAt(1.0, halo_edge)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(halo)
        painter.drawEllipse(center, halo_r, halo_r)

        # Dotted orbit ring around the sphere (mockup detail).
        orbit_r = base_r * 0.94
        painter.setPen(Qt.PenStyle.NoPen)
        orbit = QColor(NEON_CYAN)
        orbit.setAlpha(150 if self._listening else 110)
        painter.setBrush(orbit)
        for i in range(36):
            angle = (i / 36.0) * math.tau
            dot_r = 1.9 if i % 3 else 2.6
            painter.drawEllipse(
                QPointF(
                    center.x() + math.cos(angle) * orbit_r,
                    center.y() + math.sin(angle) * orbit_r,
                ),
                dot_r,
                dot_r,
            )

        ring_r = base_r * (0.80 + 0.025 * pulse) if self._listening else base_r * 0.80

        # Expanding pulse rings while listening.
        if self._listening:
            for k in range(2):
                frac = (self._phase * 0.35 + k * 0.5) % 1.0
                pr = ring_r * (1.02 + 0.22 * frac)
                ring_pen = QPen(QColor(NEON_CYAN), 2.0)
                pulse_color = ring_pen.color()
                pulse_color.setAlpha(int(120 * (1.0 - frac)))
                ring_pen.setColor(pulse_color)
                painter.setPen(ring_pen)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawEllipse(center, pr, pr)

        # Outer rim ring.
        rim_pen = QPen(QColor(NEON_CYAN), 2.6)
        painter.setPen(rim_pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(center, ring_r + 1.0, ring_r + 1.0)

        # Glossy blue glass sphere (bright top-left highlight → deep navy edge).
        sphere = QRadialGradient(
            QPointF(center.x() - ring_r * 0.30, center.y() - ring_r * 0.36),
            ring_r * 1.55,
        )
        sphere.setColorAt(0.0, QColor("#E8FAFF"))
        sphere.setColorAt(0.16, QColor("#7FDBFF"))
        sphere.setColorAt(0.40, QColor("#2E9BFF"))
        sphere.setColorAt(0.70, QColor("#0F4FC4"))
        sphere.setColorAt(1.0, QColor("#071E63"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(sphere)
        painter.drawEllipse(center, ring_r, ring_r)

        # Inner cyan rim light (bottom-right crescent).
        inner_pen = QPen(QColor(NEON_CYAN), 2.4)
        painter.setPen(inner_pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(center, ring_r * 0.86, ring_r * 0.86)

        # Specular gloss highlight.
        gloss = QColor("#FFFFFF")
        gloss.setAlpha(70)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(gloss)
        painter.drawEllipse(
            QPointF(center.x() - ring_r * 0.30, center.y() - ring_r * 0.46),
            ring_r * 0.30,
            ring_r * 0.17,
        )

        # Microphone glyph.
        _draw_mic_glyph(painter, center, ring_r / 44.0)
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

        top = QHBoxLayout()
        top.setSpacing(8)
        top.addWidget(BulbGlyph(self, 22))
        header = QLabel("Try Saying")
        header.setObjectName("glassCardTitle")
        arrow = QLabel("›")
        arrow.setObjectName("tryArrow")
        arrow.setStyleSheet(f"color: {NEON_CYAN}; font-size: 26px; font-weight: 700;")
        top.addWidget(header)
        top.addStretch(1)
        top.addWidget(arrow)
        layout.addLayout(top)

        for text in items or self.DEFAULT_ITEMS:
            button = QPushButton(f"“{text}”")
            button.setObjectName("tryChip")
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setIcon(wave_icon(NEON_CYAN, 20))
            button.setIconSize(QSize(18, 18))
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

    FALLBACK_TOP = "#0B3F86"
    FALLBACK_MID = "#072B5E"
    FALLBACK_BOTTOM = "#03102A"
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
        w, h = float(size.width()), float(size.height())
        pixmap = QPixmap(size)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rng = random.Random(42)

        # Vivid blue night gradient (mockup 58075.png city bokeh).
        gradient = QLinearGradient(0, 0, 0, h)
        gradient.setColorAt(0.0, QColor(self.FALLBACK_TOP))
        gradient.setColorAt(0.48, QColor(self.FALLBACK_MID))
        gradient.setColorAt(1.0, QColor(self.FALLBACK_BOTTOM))
        painter.fillRect(pixmap.rect(), gradient)

        # Out-of-focus vertical building silhouettes.
        painter.setPen(Qt.PenStyle.NoPen)
        for _ in range(16):
            bw = rng.uniform(w * 0.03, w * 0.09)
            bx = rng.uniform(0, w - bw)
            shade = QColor(2, 10, 28)
            shade.setAlpha(rng.randint(18, 46))
            painter.setBrush(shade)
            painter.drawRoundedRect(QRectF(bx, -20, bw, h + 40), 14, 14)

        # Large soft light washes.
        washes = (
            (0.10, 0.18, 0.30, "#38BDF8", 62),
            (0.88, 0.22, 0.34, "#2563EB", 70),
            (0.50, 0.05, 0.40, "#60A5FA", 42),
            (0.20, 0.82, 0.36, "#1D4ED8", 60),
            (0.80, 0.78, 0.38, "#38BDF8", 52),
            (0.50, 0.95, 0.46, "#1E40AF", 55),
        )
        for fx, fy, fr, color_hex, alpha in washes:
            radius = min(w, h) * fr
            color = QColor(color_hex)
            color.setAlpha(alpha)
            edge = QColor(color)
            edge.setAlpha(0)
            glow = QRadialGradient(QPointF(w * fx, h * fy), radius)
            glow.setColorAt(0.0, color)
            glow.setColorAt(0.55, color)
            glow.setColorAt(1.0, edge)
            painter.setBrush(glow)
            painter.drawEllipse(QPointF(w * fx, h * fy), radius, radius)

        # City-light bokeh: cool cyan/blue/white discs + a few warm street lights.
        cool = (QColor("#38BDF8"), QColor("#2563EB"), QColor("#DBEAFE"), QColor(NEON_CYAN))
        for _ in range(54):
            cx = rng.uniform(0, w)
            cy = rng.uniform(0, h)
            radius = rng.uniform(h * 0.012, h * 0.085)
            color = QColor(rng.choice(cool))
            color.setAlpha(rng.randint(22, 78))
            glow = QRadialGradient(QPointF(cx, cy), radius)
            glow.setColorAt(0.0, color)
            glow.setColorAt(0.62, color)
            edge = QColor(color)
            edge.setAlpha(0)
            glow.setColorAt(1.0, edge)
            painter.setBrush(glow)
            painter.drawEllipse(QPointF(cx, cy), radius, radius)
            if radius > h * 0.04:
                core = QColor(color)
                core.setAlpha(min(130, color.alpha() + 45))
                painter.setBrush(core)
                painter.drawEllipse(QPointF(cx, cy), radius * 0.28, radius * 0.28)

        warm = QColor("#FBBF24")
        for _ in range(8):
            cx = rng.uniform(0, w * 0.35)
            cy = rng.uniform(h * 0.15, h * 0.9)
            radius = rng.uniform(h * 0.010, h * 0.030)
            color = QColor(warm)
            color.setAlpha(rng.randint(60, 130))
            glow = QRadialGradient(QPointF(cx, cy), radius)
            glow.setColorAt(0.0, color)
            edge = QColor(color)
            edge.setAlpha(0)
            glow.setColorAt(1.0, edge)
            painter.setBrush(glow)
            painter.drawEllipse(QPointF(cx, cy), radius, radius)

        # Bottom reflection band (city lights on glass/water).
        band = QLinearGradient(0, h * 0.80, 0, h)
        band.setColorAt(0.0, QColor(56, 189, 248, 0))
        band.setColorAt(0.45, QColor(56, 189, 248, 34))
        band.setColorAt(1.0, QColor(2, 10, 28, 120))
        painter.fillRect(QRectF(0, h * 0.80, w, h * 0.20), band)

        # Vignette + slight darkening so foreground text stays readable.
        vignette = QRadialGradient(QPointF(w / 2.0, h / 2.0), max(w, h) * 0.72)
        vignette.setColorAt(0.45, QColor(2, 8, 22, 0))
        vignette.setColorAt(1.0, QColor(2, 8, 22, 130))
        painter.fillRect(pixmap.rect(), vignette)
        painter.fillRect(pixmap.rect(), QColor(3, 10, 24, 42))
        painter.end()
        return pixmap
