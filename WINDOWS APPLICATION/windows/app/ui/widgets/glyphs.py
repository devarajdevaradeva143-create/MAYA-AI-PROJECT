"""Painted monochrome line icons shared by the black & white UI."""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QIcon,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
)

GLYPH_NAMES: frozenset[str] = frozenset(
    {
        "sliders",
        "shield",
        "chip",
        "link",
        "server",
        "globe",
        "palette",
        "lock",
        "face",
        "waveform",
        "timer",
        "history",
        "cloud",
        "phone",
        "bluetooth",
        "tunnel",
        "power",
        "auto",
        "sun",
        "moon",
        "search",
        "window",
        "info",
        "key",
        "bolt",
        "chat",
        "book",
        "image",
        "folder",
        "file",
        "mic",
        "mic-fill",
        "gear",
        "send",
        "stop",
        "bulb",
        "volume",
        "translate",
        "chevron",
        "arrow-left",
        "wifi",
    }
)


def paint_glyph(painter: QPainter, glyph: str, rect: QRectF, color: QColor) -> None:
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
    elif glyph == "chat":
        painter.drawRoundedRect(QRectF(3.8, 4.6, 16.4, 12.2), 4.0, 4.0)
        bubble = QPainterPath()
        bubble.moveTo(8.2, 16.8)
        bubble.lineTo(6.4, 20.2)
        bubble.lineTo(11.8, 16.8)
        painter.drawPath(bubble)
        painter.setBrush(color)
        for x in (8.4, 12.0, 15.6):
            painter.drawEllipse(QPointF(x, 10.7), 0.95, 0.95)
        painter.setBrush(Qt.BrushStyle.NoBrush)
    elif glyph == "book":
        path = QPainterPath()
        path.moveTo(12.0, 6.2)
        path.cubicTo(9.8, 4.6, 6.6, 4.4, 4.2, 5.4)
        path.lineTo(4.2, 17.8)
        path.cubicTo(6.6, 16.8, 9.8, 17.0, 12.0, 18.6)
        path.cubicTo(14.2, 17.0, 17.4, 16.8, 19.8, 17.8)
        path.lineTo(19.8, 5.4)
        path.cubicTo(17.4, 4.4, 14.2, 4.6, 12.0, 6.2)
        path.closeSubpath()
        painter.drawPath(path)
        painter.drawLine(QPointF(12.0, 6.2), QPointF(12.0, 18.6))
    elif glyph == "image":
        painter.drawRoundedRect(QRectF(3.8, 5.2, 16.4, 13.6), 2.4, 2.4)
        painter.drawEllipse(QPointF(8.6, 9.6), 1.5, 1.5)
        painter.drawLine(QPointF(5.0, 16.4), QPointF(10.2, 11.8))
        painter.drawLine(QPointF(10.2, 11.8), QPointF(13.4, 14.8))
        painter.drawLine(QPointF(13.4, 14.8), QPointF(16.0, 12.4))
        painter.drawLine(QPointF(16.0, 12.4), QPointF(19.4, 15.4))
    elif glyph == "folder":
        path = QPainterPath()
        path.moveTo(3.6, 7.0)
        path.cubicTo(3.6, 5.8, 4.6, 5.0, 5.8, 5.0)
        path.lineTo(9.6, 5.0)
        path.lineTo(11.6, 7.4)
        path.lineTo(18.2, 7.4)
        path.cubicTo(19.4, 7.4, 20.4, 8.4, 20.4, 9.6)
        path.lineTo(20.4, 17.4)
        path.cubicTo(20.4, 18.6, 19.4, 19.6, 18.2, 19.6)
        path.lineTo(5.8, 19.6)
        path.cubicTo(4.6, 19.6, 3.6, 18.6, 3.6, 17.4)
        path.closeSubpath()
        painter.drawPath(path)
    elif glyph == "file":
        path = QPainterPath()
        path.moveTo(6.0, 3.8)
        path.lineTo(13.6, 3.8)
        path.lineTo(18.4, 8.6)
        path.lineTo(18.4, 20.2)
        path.lineTo(6.0, 20.2)
        path.closeSubpath()
        painter.drawPath(path)
        painter.drawLine(QPointF(13.6, 3.8), QPointF(13.6, 8.6))
        painter.drawLine(QPointF(13.6, 8.6), QPointF(18.4, 8.6))
    elif glyph == "mic":
        painter.drawRoundedRect(QRectF(9.0, 3.8, 6.0, 10.6), 3.0, 3.0)
        arc = QPainterPath()
        arc.moveTo(6.4, 11.6)
        arc.cubicTo(6.4, 15.4, 8.8, 17.2, 12.0, 17.2)
        arc.cubicTo(15.2, 17.2, 17.6, 15.4, 17.6, 11.6)
        painter.drawPath(arc)
        painter.drawLine(QPointF(12.0, 17.2), QPointF(12.0, 20.4))
        painter.drawLine(QPointF(8.8, 20.4), QPointF(15.2, 20.4))
    elif glyph == "mic-fill":
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        painter.drawRoundedRect(QRectF(8.7, 3.2, 6.6, 11.2), 3.3, 3.3)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        stroke = QPen(color, 2.1)
        stroke.setCapStyle(Qt.PenCapStyle.RoundCap)
        stroke.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(stroke)
        arc = QPainterPath()
        arc.moveTo(5.9, 11.0)
        arc.cubicTo(5.9, 15.6, 8.6, 17.9, 12.0, 17.9)
        arc.cubicTo(15.4, 17.9, 18.1, 15.6, 18.1, 11.0)
        painter.drawPath(arc)
        painter.drawLine(QPointF(12.0, 17.9), QPointF(12.0, 21.0))
        painter.drawLine(QPointF(8.8, 21.0), QPointF(15.2, 21.0))
    elif glyph == "send":
        painter.drawLine(QPointF(12.0, 19.8), QPointF(12.0, 4.6))
        painter.drawLine(QPointF(5.8, 10.8), QPointF(12.0, 4.6))
        painter.drawLine(QPointF(18.2, 10.8), QPointF(12.0, 4.6))
    elif glyph == "stop":
        painter.setBrush(color)
        painter.drawRoundedRect(QRectF(7.0, 7.0, 10.0, 10.0), 1.6, 1.6)
        painter.setBrush(Qt.BrushStyle.NoBrush)
    elif glyph == "bulb":
        path = QPainterPath()
        path.moveTo(8.2, 14.8)
        path.cubicTo(8.2, 13.2, 6.4, 12.2, 6.4, 9.6)
        path.cubicTo(6.4, 6.4, 8.9, 4.0, 12.0, 4.0)
        path.cubicTo(15.1, 4.0, 17.6, 6.4, 17.6, 9.6)
        path.cubicTo(17.6, 12.2, 15.8, 13.2, 15.8, 14.8)
        path.closeSubpath()
        painter.drawPath(path)
        painter.drawLine(QPointF(9.4, 17.7), QPointF(14.6, 17.7))
        painter.drawLine(QPointF(10.4, 20.5), QPointF(13.6, 20.5))
        painter.drawLine(QPointF(10.2, 11.0), QPointF(11.5, 12.5))
        painter.drawLine(QPointF(11.5, 12.5), QPointF(13.8, 10.4))
    elif glyph == "volume":
        path = QPainterPath()
        path.moveTo(4.0, 9.3)
        path.lineTo(7.4, 9.3)
        path.lineTo(11.6, 5.4)
        path.lineTo(11.6, 18.6)
        path.lineTo(7.4, 14.7)
        path.lineTo(4.0, 14.7)
        path.closeSubpath()
        painter.drawPath(path)
        painter.drawArc(QRectF(11.4, 8.0, 4.2, 8.0), -55 * 16, 110 * 16)
        painter.drawArc(QRectF(10.8, 5.2, 8.0, 13.6), -52 * 16, 104 * 16)
    elif glyph == "translate":
        painter.drawLine(QPointF(4.0, 18.8), QPointF(8.9, 5.8))
        painter.drawLine(QPointF(8.9, 5.8), QPointF(13.8, 18.8))
        painter.drawLine(QPointF(6.1, 14.4), QPointF(11.7, 14.4))
        painter.drawLine(QPointF(14.4, 20.2), QPointF(17.4, 12.2))
        painter.drawLine(QPointF(17.4, 12.2), QPointF(20.4, 20.2))
        painter.drawLine(QPointF(15.4, 17.4), QPointF(19.4, 17.4))
    elif glyph == "chevron":
        painter.drawLine(QPointF(9.2, 5.4), QPointF(15.8, 12.0))
        painter.drawLine(QPointF(15.8, 12.0), QPointF(9.2, 18.6))
    elif glyph == "arrow-left":
        painter.drawLine(QPointF(19.2, 12.0), QPointF(5.2, 12.0))
        painter.drawLine(QPointF(11.2, 5.8), QPointF(4.9, 12.0))
        painter.drawLine(QPointF(11.2, 18.2), QPointF(4.9, 12.0))
    elif glyph == "wifi":
        cx, cy = 12.0, 18.4
        for radius in (4.2, 7.4, 10.6):
            painter.drawArc(
                QRectF(cx - radius, cy - radius, radius * 2.0, radius * 2.0),
                45 * 16,
                90 * 16,
            )
        painter.setBrush(color)
        painter.drawEllipse(QPointF(cx, cy), 1.35, 1.35)
        painter.setBrush(Qt.BrushStyle.NoBrush)
    elif glyph == "gear":
        painter.drawEllipse(QPointF(12.0, 12.0), 5.4, 5.4)
        painter.drawEllipse(QPointF(12.0, 12.0), 1.9, 1.9)
        for angle in range(0, 360, 45):
            rad = math.radians(angle)
            painter.drawLine(
                QPointF(12.0 + 6.0 * math.cos(rad), 12.0 + 6.0 * math.sin(rad)),
                QPointF(12.0 + 8.8 * math.cos(rad), 12.0 + 8.8 * math.sin(rad)),
            )
    else:
        painter.drawEllipse(QPointF(12.0, 12.0), 7.5, 7.5)
        painter.setBrush(color)
        painter.drawEllipse(QPointF(12.0, 12.0), 2.0, 2.0)
    painter.restore()


def glyph_icon(glyph: str, color: str, size: int = 18) -> QIcon:
    """Crisp painted line icon for buttons and QLineEdit actions."""
    scale = 2
    pixmap = QPixmap(size * scale, size * scale)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    paint_glyph(
        painter,
        glyph,
        QRectF(0.0, 0.0, float(size * scale), float(size * scale)),
        QColor(color),
    )
    painter.end()
    pixmap.setDevicePixelRatio(float(scale))
    return QIcon(pixmap)
