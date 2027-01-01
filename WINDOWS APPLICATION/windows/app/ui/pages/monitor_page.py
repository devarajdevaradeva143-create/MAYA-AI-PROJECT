"""Monitoring page — 'System Monitor' neon dashboard (mockup redesign).

Rebuilt from the System Monitor v2.5 screenshot in the app's neon-glass
family: full-bleed BackgroundWidget, header strip with the host name,
hardware summary band, six live stat cards (CPU / RAM / Storage / GPU / NPU /
Network), a unified real-time 60-second chart with inline series labels and
a status footer (system state, power, uptime, poll rate). A "Paired Phones"
panel only appears when phone stats exist.

Everything is real telemetry from MonitorAdapter — missing readings show an
em dash, never an invented number.

Polling stays asynchronous: the 2 s timer only schedules a snapshot on
`MonitorSnapshotWorker`; snapshots are applied on the UI thread, so ticking
never freezes the window.
"""

from __future__ import annotations

import logging
import os
import platform
import re
import socket
import time
from collections import deque
from functools import lru_cache
from typing import Any

from PySide6.QtCore import QPointF, QRectF, Qt, QThreadPool, QTimer
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
)
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from app.services.monitor_service import MonitorAdapter
from app.ui.theme import (
    MONITOR_CPU,
    MONITOR_GPU,
    MONITOR_NET,
    MONITOR_RAM,
    MONITOR_STORAGE,
    NEON_CYAN,
    NEON_TEXT_SOFT,
)
from app.ui.widgets.glass import BackgroundWidget
from app.ui.workers import MonitorSnapshotWorker

logger = logging.getLogger("maya.ui.monitor")


# -- small helpers ----------------------------------------------------------


def _pretty_name(name: Any) -> str:
    """'INFINIX Infinix X6857B' -> 'Infinix X6857B' (same brand listed twice)."""
    text = str(name or "").strip()
    parts = text.split()
    if len(parts) >= 2 and parts[0].casefold() == parts[1].casefold():
        return " ".join(parts[1:])
    return text or "Phone"


def _updated_text(updated: Any) -> str:
    """Human age for the phone stats; stale data must not look live."""
    if not isinstance(updated, int | float) or isinstance(updated, bool) or updated <= 0:
        return "No stats yet"
    age = max(0, int(time.time() - updated))
    if age < 60:
        return "Updated just now"
    if age < 3600:
        return f"Updated {age // 60} min ago"
    if age < 86400:
        return f"Updated {age // 3600} h ago"
    return f"Updated {age // 86400} d ago"


def _history_values(history: Any, field: str) -> list[float]:
    """Extract one numeric series from a phone `history` snapshot."""
    if not isinstance(history, list):
        return []
    values: list[float] = []
    for sample in history:
        if not isinstance(sample, dict):
            continue
        raw = sample.get(field)
        if raw is None or isinstance(raw, bool):
            continue
        try:
            values.append(float(raw))
        except (TypeError, ValueError):
            continue
    return values


@lru_cache(maxsize=1)
def _hostname() -> str:
    return socket.gethostname() or platform.node() or "PC"


@lru_cache(maxsize=1)
def _cpu_name() -> str:
    """Marketing CPU name (Windows registry), else a generic fallback."""
    if os.name == "nt":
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


def _short_gpu_name(name: str) -> str:
    """'AMD Radeon(TM) 840M Graphics' -> 'AMD Radeon 840M'."""
    text = re.sub(r"\((?:TM|R)\)", "", str(name or ""), flags=re.IGNORECASE)
    text = re.sub(r"\bGraphics\b", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s+", " ", text).strip()
    return text or "GPU"


def _short_cpu_name(name: str) -> str:
    """'AMD Ryzen AI 5 340 w/ Radeon 840M' -> 'Ryzen AI 5 340' (mockup style)."""
    text = re.sub(r"\s+w/\s+.*$", "", str(name or ""), flags=re.IGNORECASE)
    text = re.sub(r"^\s*AMD\s+", "", text, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", text).strip() or "CPU"


def _fmt_uptime(seconds: Any) -> str:
    try:
        total = max(0, int(seconds))
    except (TypeError, ValueError):
        return "—"
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    return f"{hours:02d}h {minutes:02d}m {secs:02d}s"


def _fmt_percent(value: Any) -> str:
    if value is None or isinstance(value, bool):
        return "—"
    try:
        return f"{float(value):.1f}%"
    except (TypeError, ValueError):
        return "—"


def _system_status(
    cpu_pct: Any, ram_pct: Any, temp_c: Any
) -> str:
    """Honest one-word health derived from real thresholds."""
    try:
        if temp_c is not None and float(temp_c) >= 85.0:
            return "Hot"
    except (TypeError, ValueError):
        pass
    try:
        if cpu_pct is not None and float(cpu_pct) >= 90.0:
            return "High load"
    except (TypeError, ValueError):
        pass
    try:
        if ram_pct is not None and float(ram_pct) >= 92.0:
            return "High memory"
    except (TypeError, ValueError):
        pass
    return "Stable"


# -- widgets ---------------------------------------------------------------


class ElidedLabel(QLabel):
    """QLabel that right-elides long text and keeps the full text as tooltip."""

    def __init__(self, text: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._full = text
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self._apply()

    def full_text(self) -> str:
        return self._full

    def setText(self, text: str) -> None:  # noqa: N802 - Qt signature
        self._full = text
        self._apply()

    def _apply(self) -> None:
        metrics = self.fontMetrics()
        width = max(0, self.width())
        if width <= 0:
            super().setText(self._full)
        else:
            super().setText(
                metrics.elidedText(self._full, Qt.TextElideMode.ElideRight, width)
            )
        self.setToolTip(self._full)

    def resizeEvent(self, event: Any) -> None:  # noqa: N802 - Qt signature
        super().resizeEvent(event)
        self._apply()

    def showEvent(self, event: Any) -> None:  # noqa: N802 - Qt signature
        super().showEvent(event)
        self._apply()


class StatCard(QFrame):
    """A stat card: accent dot + uppercase label, big coloured value, detail."""

    def __init__(
        self,
        title: str,
        accent: str = "cpu",
        parent: QWidget | None = None,
        *,
        compact: bool = False,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("monitorCard")
        self.setProperty("accent", accent)
        if compact:
            self.setProperty("compact", True)
        self.setMinimumHeight(64 if compact else 104)

        layout = QVBoxLayout(self)
        if compact:
            layout.setContentsMargins(14, 8, 14, 8)
            layout.setSpacing(1)
        else:
            layout.setContentsMargins(14, 12, 14, 12)
            layout.setSpacing(3)

        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(6)
        self._dot = QLabel("●")
        self._dot.setObjectName("monitorCardDot")
        self._dot.setProperty("accent", accent)
        self._title = ElidedLabel(title)
        self._title.setObjectName("monitorCardTitle")
        top.addWidget(self._dot)
        top.addWidget(self._title, 1)
        layout.addLayout(top)

        self._value = QLabel("—")
        self._value.setObjectName("monitorCardValue")
        self._value.setProperty("accent", accent)
        if compact:
            self._value.setProperty("compact", True)
        layout.addWidget(self._value)

        self._detail = ElidedLabel("—")
        self._detail.setObjectName("monitorCardDetail")
        layout.addWidget(self._detail)
        if compact:
            self._detail.hide()
        layout.addStretch(1)

    # -- api ----------------------------------------------------------

    def set_title(self, text: str) -> None:
        self._title.setText(text)

    def set_value(self, text: str) -> None:
        self._value.setText(text)

    def set_detail(self, text: str) -> None:
        self._detail.setText(text)


class UnifiedChartWidget(QWidget):
    """Multi-series live chart: last 60 seconds, 0-100% scale, inline labels.

    Each series is `(key, color, label)`; the page appends samples with
    `add_sample()` and refreshes the right-hand legend text with `set_legend()`.
    The window is 60 s at one sample every 2 s (30 samples).
    """

    MAX_SAMPLES = 30
    WINDOW_SECONDS = 60
    Y_TICKS = tuple(range(0, 101, 10))
    X_TICKS = (
        (60, "60s ago"),
        (50, "50s"),
        (40, "40s"),
        (30, "30s"),
        (20, "20s"),
        (10, "10s"),
        (0, "Now (live)"),
    )
    MARGIN_LEFT = 46.0
    MARGIN_RIGHT = 220.0
    MARGIN_TOP = 12.0
    MARGIN_BOTTOM = 28.0

    def __init__(
        self,
        series: tuple[tuple[str, str, str], ...] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setMinimumHeight(220)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._placeholder = ""
        self._series: dict[str, dict[str, Any]] = {}
        for key, color, label in series or ():
            self._series[key] = {
                "color": QColor(color),
                "label": label,
                "legend": label,
                "values": deque(maxlen=self.MAX_SAMPLES),
            }

    # -- api ----------------------------------------------------------

    def add_sample(self, key: str, value: float) -> None:
        entry = self._series.get(key)
        if entry is None:
            return
        try:
            clamped = max(0.0, min(100.0, float(value)))
        except (TypeError, ValueError):
            return
        entry["values"].append(clamped)
        self.update()

    def set_history(self, key: str, values: list[float]) -> None:
        """Replace one series with a fresh snapshot (phone graph refresh)."""
        entry = self._series.get(key)
        if entry is None:
            return
        entry["values"].clear()
        for value in values:
            if value is None or isinstance(value, bool):
                continue
            try:
                clamped = max(0.0, min(100.0, float(value)))
            except (TypeError, ValueError):
                continue
            entry["values"].append(clamped)
        self.update()

    def set_placeholder(self, text: str) -> None:
        """Centered message shown while no series has samples yet."""
        self._placeholder = str(text)
        self.update()

    def placeholder_text(self) -> str:
        return self._placeholder

    def set_legend(self, key: str, text: str) -> None:
        entry = self._series.get(key)
        if entry is None:
            return
        entry["legend"] = text
        self.update()

    def series_values(self, key: str) -> list[float]:
        entry = self._series.get(key)
        return list(entry["values"]) if entry else []

    def legend_text(self, key: str) -> str:
        entry = self._series.get(key)
        return str(entry["legend"]) if entry else ""

    def series_count(self, key: str) -> int:
        entry = self._series.get(key)
        return len(entry["values"]) if entry else 0

    # -- painting -----------------------------------------------------

    def paintEvent(self, event: Any) -> None:  # noqa: N802 - Qt signature
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        width = float(self.width())
        height = float(self.height())
        plot_left = self.MARGIN_LEFT
        plot_right = max(plot_left + 20.0, width - self.MARGIN_RIGHT)
        plot_top = self.MARGIN_TOP
        plot_bottom = max(plot_top + 20.0, height - self.MARGIN_BOTTOM)
        plot_w = plot_right - plot_left
        plot_h = plot_bottom - plot_top

        small_font = QFont("Segoe UI", 8)
        painter.setFont(small_font)
        metrics = QFontMetrics(small_font)
        axis_text = QColor(150, 150, 150)

        # Horizontal grid + Y labels (0% .. 100%).
        grid_pen = QPen(QColor(255, 255, 255, 20), 1.0)
        for tick in self.Y_TICKS:
            y = plot_bottom - (tick / 100.0) * plot_h
            painter.setPen(grid_pen)
            painter.drawLine(QPointF(plot_left, y), QPointF(plot_right, y))
            painter.setPen(axis_text)
            painter.drawText(
                QRectF(0.0, y - 8.0, plot_left - 8.0, 16.0),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                f"{tick}%",
            )

        # Vertical grid + X labels (60s ago .. Now (live)).
        vgrid_pen = QPen(QColor(255, 255, 255, 12), 1.0)
        for seconds, label in self.X_TICKS:
            x = plot_right - (seconds / float(self.WINDOW_SECONDS)) * plot_w
            painter.setPen(vgrid_pen)
            painter.drawLine(QPointF(x, plot_top), QPointF(x, plot_bottom))
            painter.setPen(axis_text)
            if seconds == self.WINDOW_SECONDS:
                painter.drawText(
                    QRectF(x, plot_bottom + 6.0, 100.0, 16.0),
                    Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                    label,
                )
            elif seconds == 0:
                painter.drawText(
                    QRectF(x - 100.0, plot_bottom + 6.0, 100.0, 16.0),
                    Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                    label,
                )
            else:
                painter.drawText(
                    QRectF(x - 24.0, plot_bottom + 6.0, 48.0, 16.0),
                    Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter,
                    label,
                )

        # Diamond marker on the right edge ("Now", live).
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(NEON_CYAN))
        painter.drawPolygon(
            QPolygonF(
                [
                    QPointF(plot_right, plot_bottom - 4.0),
                    QPointF(plot_right + 4.0, plot_bottom),
                    QPointF(plot_right, plot_bottom + 4.0),
                    QPointF(plot_right - 4.0, plot_bottom),
                ]
            )
        )

        # Build the points of every series.
        step_s = self.WINDOW_SECONDS / max(1, self.MAX_SAMPLES - 1)
        rendered: list[tuple[str, QPointF, list[QPointF], dict[str, Any]]] = []
        for key, entry in self._series.items():
            values = list(entry["values"])
            if not values:
                continue
            n = len(values)
            points: list[QPointF] = []
            for index, value in enumerate(values):
                age_s = (n - 1 - index) * step_s
                x = plot_right - (age_s / float(self.WINDOW_SECONDS)) * plot_w
                y = plot_bottom - (value / 100.0) * plot_h
                points.append(QPointF(x, y))
            rendered.append((key, points[-1], points, entry))

        # Empty-state message while no series has any samples yet.
        if not rendered and self._placeholder:
            painter.setPen(axis_text)
            painter.drawText(
                QRectF(plot_left, plot_top, plot_w, plot_h),
                Qt.AlignmentFlag.AlignCenter,
                self._placeholder,
            )

        # Filled areas first (subtle gradient), then crisp lines on top.
        for _key, _last, points, entry in rendered:
            if len(points) < 2:
                continue
            fill = QPainterPath()
            fill.moveTo(points[0].x(), plot_bottom)
            for point in points:
                fill.lineTo(point)
            fill.lineTo(points[-1].x(), plot_bottom)
            fill.closeSubpath()
            gradient = QLinearGradient(0.0, plot_top, 0.0, plot_bottom)
            top_color = QColor(entry["color"])
            top_color.setAlpha(46)
            bottom_color = QColor(entry["color"])
            bottom_color.setAlpha(0)
            gradient.setColorAt(0.0, top_color)
            gradient.setColorAt(1.0, bottom_color)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(gradient)
            painter.drawPath(fill)

        for _key, _last, points, entry in rendered:
            color = entry["color"]
            if len(points) == 1:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(color)
                painter.drawEllipse(points[0], 3.0, 3.0)
                continue
            line_pen = QPen(color, 2.0)
            line_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            line_pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            painter.setPen(line_pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPolyline(QPolygonF(points))

        # Inline legend chips in the right gutter, aligned with each line end.
        self._paint_legend(painter, metrics, rendered, plot_right, plot_top, plot_bottom, width)
        painter.end()

    def _paint_legend(
        self,
        painter: QPainter,
        metrics: QFontMetrics,
        rendered: list[tuple[str, QPointF, list[QPointF], dict[str, Any]]],
        plot_right: float,
        plot_top: float,
        plot_bottom: float,
        width: float,
    ) -> None:
        gap = 24.0
        top_limit = plot_top + 16.0
        bottom_limit = plot_bottom - 14.0

        if rendered:
            placed: list[list[Any]] = []
            for _key, last, _points, entry in sorted(rendered, key=lambda item: item[1].y()):
                target_y = min(max(last.y(), top_limit), bottom_limit)
                if placed and target_y < placed[-1][0] + gap:
                    target_y = placed[-1][0] + gap
                placed.append([target_y, entry])

            # Pull overflowing stacks back up so chips stay inside the plot band.
            placed[-1][0] = min(placed[-1][0], bottom_limit)
            for index in range(len(placed) - 2, -1, -1):
                placed[index][0] = min(placed[index][0], placed[index + 1][0] - gap)
            shift = top_limit - placed[0][0]
            if shift > 0:
                for item in placed:
                    item[0] += shift
        else:
            # No samples yet: keep the live legend visible in the gutter
            # (phone stats can be known before the 60 s history fills).
            entries = list(self._series.values())
            if not entries:
                return
            empty_gap = 26.0
            total = (len(entries) - 1) * empty_gap
            mid = (plot_top + plot_bottom) / 2.0
            start = min(
                max(mid - total / 2.0, top_limit),
                max(top_limit, bottom_limit - total),
            )
            placed = [
                [start + index * empty_gap, entry]
                for index, entry in enumerate(entries)
            ]

        chip_x = plot_right + 12.0
        avail = max(48.0, width - chip_x - 10.0)
        for chip_y, entry in placed:
            color: QColor = entry["color"]
            text = metrics.elidedText(
                str(entry["legend"]),
                Qt.TextElideMode.ElideRight,
                max(10, int(avail - 24.0)),
            )
            text_w = metrics.horizontalAdvance(text)
            rect = QRectF(chip_x, chip_y - 10.0, min(avail, text_w + 24.0), 20.0)

            border = QColor(color)
            border.setAlpha(110)
            painter.setPen(QPen(border, 1.0))
            painter.setBrush(QColor(16, 16, 16, 205))
            painter.drawRoundedRect(rect, 9.0, 9.0)

            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(color)
            painter.drawEllipse(QPointF(rect.left() + 8.5, chip_y), 3.2, 3.2)

            painter.setPen(QColor(NEON_TEXT_SOFT))
            painter.drawText(
                QRectF(rect.left() + 16.0, rect.top(), rect.width() - 18.0, rect.height()),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                text,
            )


# -- page ------------------------------------------------------------------


class MonitorPage(QWidget):
    """Maya Monitoring page: live system dashboard cards + unified 60 s chart.

    The 2 s timer runs on the UI thread but only *schedules* a snapshot; the
    WMI/psutil work happens in `MonitorSnapshotWorker`, so ticking never
    freezes the window. Snapshots are always applied on the UI thread.
    """

    POLL_MS = 2000

    CARD_DEFS: tuple[tuple[str, str, str], ...] = (
        ("CPU", "cpu", "CPU"),
        ("RAM", "ram", "RAM"),
        ("STORAGE", "storage", "STORAGE"),
        ("GPU", "gpu", "GPU"),
        ("NPU", "gpu", "NPU"),
        ("NETWORK", "net", "NETWORK"),
    )

    CHART_SERIES: tuple[tuple[str, str, str], ...] = (
        ("GPU", MONITOR_GPU, "GPU"),
        ("NPU", NEON_TEXT_SOFT, "NPU"),
        ("RAM", MONITOR_RAM, "RAM"),
        ("STORAGE", MONITOR_STORAGE, "SSD"),
        ("CPU", MONITOR_CPU, "CPU"),
        ("NET", MONITOR_NET, "NET"),
    )

    # Per-phone history graph inside the PAIRED PHONES panel (0-100% scale).
    PHONE_CHART_SERIES: tuple[tuple[str, str, str], ...] = (
        ("BATTERY", MONITOR_CPU, "Battery"),
        ("CPU", MONITOR_NET, "CPU"),
        ("RAM", MONITOR_RAM, "RAM"),
        ("STORAGE", MONITOR_STORAGE, "Storage"),
    )
    PHONE_CHART_HEIGHT = 230
    MAIN_CHART_MIN_HEIGHT = 180

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        monitor: MonitorAdapter | None = None,
    ) -> None:
        super().__init__(parent)
        self._monitor = monitor if monitor is not None else MonitorAdapter()
        self._snapshot_busy = False
        self._snapshot_worker: MonitorSnapshotWorker | None = None

        # History mirrors the chart (last 60 s at one sample per 2 s poll).
        self._history: dict[str, deque[float]] = {
            "CPU": deque(maxlen=UnifiedChartWidget.MAX_SAMPLES),
            "RAM": deque(maxlen=UnifiedChartWidget.MAX_SAMPLES),
            "STORAGE": deque(maxlen=UnifiedChartWidget.MAX_SAMPLES),
            "GPU": deque(maxlen=UnifiedChartWidget.MAX_SAMPLES),
            "NPU": deque(maxlen=UnifiedChartWidget.MAX_SAMPLES),
            "NET": deque(maxlen=UnifiedChartWidget.MAX_SAMPLES),
        }
        self._phone_cards: dict[str, dict[str, Any]] = {}
        self._timer = QTimer(self)
        self._timer.setInterval(self.POLL_MS)
        self._timer.timeout.connect(self._on_tick)
        # timer started in showEvent; stopped in hideEvent (no polling when hidden)

        self._build_ui()

    # -- ui -----------------------------------------------------------

    def _build_ui(self) -> None:
        self.setObjectName("pageImmersive")
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(0)

        # Full-bleed background behind the floating dashboard panels.
        self._bg = BackgroundWidget(self)
        grid.addWidget(self._bg, 0, 0)

        # Transparent scrollable content: small windows scroll instead of
        # clipping the footer when the phone panel is visible.
        self._scroll = QScrollArea()
        self._scroll.setObjectName("monitorScroll")
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        grid.addWidget(self._scroll, 0, 0)

        content = QWidget()
        content.setObjectName("pageImmersive")
        self._scroll.setWidget(content)

        layout = QVBoxLayout(content)
        layout.setContentsMargins(24, 12, 24, 10)
        layout.setSpacing(8)

        # --- header strip: title + hostname ---
        header = QHBoxLayout()
        header.setContentsMargins(2, 0, 2, 0)
        header.setSpacing(10)
        title = QLabel("SYSTEM MONITOR")
        title.setObjectName("monitorTitle")
        host_label = QLabel(f"// {_hostname()}")
        host_label.setObjectName("monitorHost")
        header.addWidget(title)
        header.addWidget(host_label)
        header.addStretch(1)
        layout.addLayout(header)

        # --- hardware summary band ---
        band = QFrame()
        band.setObjectName("monitorBand")
        band.setFixedHeight(34)
        band_layout = QHBoxLayout(band)
        band_layout.setContentsMargins(14, 0, 14, 0)
        self._band_label = ElidedLabel(f"{_hostname()}  •  {_cpu_name()}")
        self._band_label.setObjectName("monitorBandText")
        band_layout.addWidget(self._band_label)
        layout.addWidget(band)

        # --- five stat cards ---
        cards_row = QHBoxLayout()
        cards_row.setContentsMargins(0, 0, 0, 0)
        cards_row.setSpacing(12)
        self._cards: dict[str, StatCard] = {}
        for key, accent, label in self.CARD_DEFS:
            card = StatCard(label, accent)
            cards_row.addWidget(card, 1)
            self._cards[key] = card
        layout.addLayout(cards_row)

        # --- unified real-time chart panel ---
        chart_panel = QFrame()
        chart_panel.setObjectName("monitorChartPanel")
        chart_layout = QVBoxLayout(chart_panel)
        chart_layout.setContentsMargins(18, 12, 14, 8)
        chart_layout.setSpacing(4)
        chart_title = QLabel("UNIFIED REAL-TIME SYSTEM PERFORMANCE (LAST 60 SECONDS)")
        chart_title.setObjectName("monitorChartTitle")
        chart_layout.addWidget(chart_title)
        self._chart = UnifiedChartWidget(series=self.CHART_SERIES)
        self._chart.setMinimumHeight(self.MAIN_CHART_MIN_HEIGHT)
        self._chart.setToolTip(
            "Network is plotted as a share of the adapter link speed; "
            "the label shows real Mbps."
        )
        chart_layout.addWidget(self._chart, 1)
        layout.addWidget(chart_panel, 1)

        # --- paired phones panel (hidden until phone stats arrive) ---
        self._phone_panel = QFrame()
        self._phone_panel.setObjectName("monitorChartPanel")
        phone_layout = QVBoxLayout(self._phone_panel)
        phone_layout.setContentsMargins(16, 8, 16, 10)
        phone_layout.setSpacing(6)
        self._phone_label = QLabel("PAIRED PHONES")
        self._phone_label.setObjectName("monitorChartTitle")
        phone_layout.addWidget(self._phone_label)
        self._phone_cards_layout = QGridLayout()
        self._phone_cards_layout.setContentsMargins(0, 0, 0, 0)
        self._phone_cards_layout.setSpacing(10)
        phone_layout.addLayout(self._phone_cards_layout)
        self._phone_panel.setVisible(False)
        layout.addWidget(self._phone_panel)

        # --- status footer ---
        footer = QFrame()
        footer.setObjectName("monitorFooter")
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(14, 7, 14, 7)
        self._footer_label = ElidedLabel("System Status: —")
        self._footer_label.setObjectName("monitorFooterText")
        footer_layout.addWidget(self._footer_label)
        layout.addWidget(footer)

        # First paint happens synchronously (existing behaviour/tests).
        self._update_cards_from_snapshot()

    # -- lifecycle ----------------------------------------------------
    def showEvent(self, event: Any) -> None:  # noqa: N802 - Qt signature
        if not self._timer.isActive():
            self._timer.start()
        super().showEvent(event)

    def hideEvent(self, event: Any) -> None:  # noqa: N802 - Qt signature
        self._timer.stop()
        super().hideEvent(event)

    # -- refresh ------------------------------------------------------

    def refresh(self) -> None:
        """Synchronous first/forced refresh (tests and existing callers).

        Blocks briefly while the snapshot is taken; periodic updates go
        through `_request_snapshot` instead.
        """
        self._refresh()

    def _refresh(self) -> None:
        """Take one snapshot on the calling thread and render it."""
        try:
            snapshot = self._monitor.snapshot()
        except Exception as exc:  # noqa: BLE001 - keep the last good values
            logger.debug("Monitor snapshot failed: %s", exc)
            return

        if not isinstance(snapshot, dict):
            logger.debug("Monitor returned an unexpected snapshot")
            return
        self._apply_snapshot(snapshot)

    # -- snapshot rendering -------------------------------------------

    @staticmethod
    def _primary_disk(disks: list[Any]) -> dict[str, Any] | None:
        """The system-drive disk if present, else the largest disk."""
        candidates = [d for d in disks if isinstance(d, dict)]
        if not candidates:
            return None
        system_drive = os.environ.get("SystemDrive", "C:").casefold()
        for disk in candidates:
            if str(disk.get("mount") or "").casefold().startswith(system_drive):
                return disk
        return max(candidates, key=lambda d: float(d.get("total_gb") or 0.0))

    def _record(self, key: str, value: Any) -> None:
        """Append one chart sample when the reading exists."""
        if value is None or isinstance(value, bool):
            return
        try:
            number = max(0.0, min(100.0, float(value)))
        except (TypeError, ValueError):
            return
        self._history[key].append(number)
        self._chart.add_sample(key, number)

    def _apply_snapshot(self, snap: dict[str, Any]) -> None:
        """Render a snapshot dict (UI thread only)."""
        cpu = snap.get("cpu") or {}
        ram = snap.get("ram") or {}
        gpu = snap.get("gpu") or {}
        npu = snap.get("npu") or {}
        battery = snap.get("battery") or {}
        temps = snap.get("temps") or {}
        network = snap.get("network") or {}
        disks = snap.get("disks") or []

        # --- CPU ---
        cpu_pct = cpu.get("percent")
        temp_c = temps.get("cpu_c")
        cpu_str = _fmt_percent(cpu_pct)
        cpu_short = _short_cpu_name(_cpu_name())
        self._cards["CPU"].set_title(f"CPU — {cpu_short}")
        self._cards["CPU"].set_value(cpu_str)
        cpu_details: list[str] = []
        cores = cpu.get("cores")
        freq_mhz = cpu.get("freq_mhz")
        if cores:
            cpu_details.append(f"{cores} cores")
        if freq_mhz:
            try:
                cpu_details.append(f"{float(freq_mhz) / 1000.0:.1f} GHz")
            except (TypeError, ValueError):
                pass
        if temp_c is not None:
            try:
                cpu_details.append(f"{float(temp_c):.0f}°C")
            except (TypeError, ValueError):
                pass
        self._cards["CPU"].set_detail(" · ".join(cpu_details) or "—")
        self._chart.set_legend("CPU", f"CPU: {cpu_short} ({cpu_str})")
        self._record("CPU", cpu_pct)

        # --- RAM ---
        ram_pct = ram.get("percent")
        ram_total = ram.get("total_gb")
        ram_used = ram.get("used_gb")
        ram_str = _fmt_percent(ram_pct)
        if ram_total is not None:
            try:
                self._cards["RAM"].set_title(f"RAM — {float(ram_total):.1f} GB")
            except (TypeError, ValueError):
                self._cards["RAM"].set_title("RAM")
        else:
            self._cards["RAM"].set_title("RAM")
        self._cards["RAM"].set_value(ram_str)
        if ram_used is not None and ram_total is not None:
            try:
                detail = f"{float(ram_used):.1f} / {float(ram_total):.1f} GB used"
                legend = (
                    f"RAM: {float(ram_used):.1f} GB / {float(ram_total):.0f} GB ({ram_str})"
                )
            except (TypeError, ValueError):
                detail = "—"
                legend = f"RAM: {ram_str}"
        else:
            detail = "—"
            legend = f"RAM: {ram_str}"
        self._cards["RAM"].set_detail(detail)
        self._chart.set_legend("RAM", legend)
        self._record("RAM", ram_pct)

        # --- STORAGE (primary disk) ---
        disk = self._primary_disk(disks)
        if disk is not None:
            mount = str(disk.get("mount") or "?")
            total_gb = disk.get("total_gb")
            used_gb = disk.get("used_gb")
            disk_pct = disk.get("percent")
            storage_str = _fmt_percent(disk_pct)
            title = f"STORAGE — {mount}"
            if total_gb is not None:
                try:
                    title = f"STORAGE — {mount} {float(total_gb):.1f} GB"
                except (TypeError, ValueError):
                    pass
            self._cards["STORAGE"].set_title(title)
            self._cards["STORAGE"].set_value(storage_str)
            if used_gb is not None and total_gb is not None:
                try:
                    self._cards["STORAGE"].set_detail(
                        f"{float(used_gb):.1f} / {float(total_gb):.1f} GB used"
                    )
                except (TypeError, ValueError):
                    self._cards["STORAGE"].set_detail(mount)
            else:
                self._cards["STORAGE"].set_detail(mount)
            self._chart.set_legend("STORAGE", f"SSD: {mount} ({storage_str})")
            self._record("STORAGE", disk_pct)
        else:
            self._cards["STORAGE"].set_title("STORAGE")
            self._cards["STORAGE"].set_value("—")
            self._cards["STORAGE"].set_detail("No disk info")
            self._chart.set_legend("STORAGE", "SSD: —")

        # --- GPU ---
        gpu_name = str(gpu.get("name") or "Unknown GPU")
        gpu_short = _short_gpu_name(gpu_name)
        gpu_pct = gpu.get("percent")
        gpu_str = _fmt_percent(gpu_pct)
        self._cards["GPU"].set_title(f"GPU - {gpu_short}")
        self._cards["GPU"].set_value(gpu_str)
        self._cards["GPU"].set_detail("-")
        self._chart.set_legend("GPU", f"GPU: {gpu_short} ({gpu_str})")
        self._record("GPU", gpu_pct)

        # --- NPU ---
        npu_name = str(npu.get("name") or "Unknown NPU").strip() or "Unknown NPU"
        npu_pct = npu.get("percent")
        npu_str = _fmt_percent(npu_pct)
        npu_tops = npu.get("tops")
        if npu_name == "Unknown NPU":
            self._cards["NPU"].set_title("NPU")
            self._cards["NPU"].set_detail("No NPU detected")
        else:
            self._cards["NPU"].set_title(f"NPU - {npu_name}")
            npu_details: list[str] = []
            if npu_tops is not None:
                try:
                    npu_details.append(f"{float(npu_tops):.0f} TOPS")
                except (TypeError, ValueError):
                    pass
            if npu_pct is None:
                npu_details.append("usage N/A")
            self._cards["NPU"].set_detail(" · ".join(npu_details) or "-")
        self._cards["NPU"].set_value(npu_str)
        self._chart.set_legend("NPU", f"NPU: {npu_name} ({npu_str})")
        self._record("NPU", npu_pct)

        # --- NETWORK ---
        down = network.get("down_mbps")
        up = network.get("up_mbps")
        adapter = network.get("adapter")
        link_mbps = network.get("link_mbps")
        self._cards["NETWORK"].set_title(
            f"NETWORK — {adapter}" if adapter else "NETWORK"
        )
        if down is not None and up is not None:
            try:
                total_mbps = float(down) + float(up)
                self._cards["NETWORK"].set_value(f"{total_mbps:.1f} Mbps")
                detail_parts = [f"↓ {float(down):.1f}", f"↑ {float(up):.1f} Mbps"]
                if adapter:
                    detail_parts.append(str(adapter))
                self._cards["NETWORK"].set_detail(" · ".join(detail_parts))
                self._chart.set_legend(
                    "NET",
                    f"NET: {adapter or 'Net'} @ {total_mbps:.1f} Mbps",
                )
                if link_mbps:
                    try:
                        util = total_mbps / float(link_mbps) * 100.0
                        self._record("NET", util)
                    except (TypeError, ValueError, ZeroDivisionError):
                        pass
            except (TypeError, ValueError):
                self._cards["NETWORK"].set_value("—")
                self._cards["NETWORK"].set_detail(str(adapter or "—"))
        else:
            # First snapshot: no previous counters to diff against yet.
            self._cards["NETWORK"].set_value("—")
            self._cards["NETWORK"].set_detail(str(adapter or "Measuring…"))
            self._chart.set_legend(
                "NET", f"NET: {adapter} @ measuring…" if adapter else "NET: —"
            )

        # --- hardware summary band ---
        band_parts = [_hostname(), _cpu_name()]
        if ram_total is not None:
            try:
                band_parts.append(f"{float(ram_total):.1f} GB RAM")
            except (TypeError, ValueError):
                pass
        band_parts.append(_short_gpu_name(gpu_name))
        npu_name = str(npu.get("name") or "").strip()
        npu_tops = npu.get("tops")
        if npu_name and npu_name != "Unknown NPU":
            npu_part = f"{npu_name} NPU"
            if npu_tops:
                try:
                    npu_part += f" ({float(npu_tops):.0f} TOPS)"
                except (TypeError, ValueError):
                    pass
            band_parts.append(npu_part)
        self._band_label.setText("  •  ".join(band_parts))

        # --- footer: health, power, uptime, poll rate ---
        status = _system_status(cpu_pct, ram_pct, temp_c)
        bat_pct = battery.get("percent")
        plugged = battery.get("plugged")
        power = "—"
        if bat_pct is not None:
            try:
                battery_text = f"Battery ({float(bat_pct):.0f}%)"
            except (TypeError, ValueError):
                battery_text = "Battery"
            if plugged is True:
                power = f"{battery_text} / AC Connected"
            elif plugged is False:
                power = f"{battery_text} / On Battery"
            else:
                power = battery_text
        elif plugged is True:
            power = "AC Connected"
        elif plugged is False:
            power = "On Battery"
        uptime = _fmt_uptime(snap.get("uptime_s"))
        poll_rate = f"{self._timer.interval() / 1000.0:.1f}s"
        self._footer_label.setText(
            f"System Status: {status}  •  {_hostname()}  •  Power: {power}"
            f"  •  Uptime: {uptime}  •  Poll Rate: {poll_rate}"
        )

        # --- paired phones ---
        phone_devices = snap.get("phone_devices") or []
        self._update_phone_cards(phone_devices)

    def _update_phone_cards(self, phone_devices: list[dict]) -> None:
        """Update or create cards + 60 s history graph for paired phones."""
        has_phones = len(phone_devices) > 0
        self._phone_panel.setVisible(has_phones)

        existing_devices = set(self._phone_cards.keys())
        current_devices = set()

        phone_accents = {
            "CPU": "net",
            "Battery": "cpu",
            "Storage": "storage",
            "RAM": "ram",
            "Uptime": "gpu",
        }

        for i, device in enumerate(phone_devices):
            if not isinstance(device, dict):
                continue
            device_id = device.get("device_id", f"unknown_{i}")
            current_devices.add(device_id)

            name = _pretty_name(device.get("name", "Phone"))
            battery = device.get("battery_percent")
            storage = device.get("storage_used_percent")
            ram = device.get("ram_used_percent")
            cpu = device.get("cpu_percent")
            uptime_hours = device.get("uptime_hours")
            updated = device.get("updated") or device.get("last_seen")
            history = device.get("history")
            battery_text = f"{battery}%" if battery is not None else "—"
            storage_text = f"{storage}%" if storage is not None else "—"
            ram_text = f"{ram}%" if ram is not None else "—"
            cpu_text = f"{cpu}%" if cpu is not None else "—"
            uptime_text = f"{uptime_hours}h" if uptime_hours is not None else "—"

            if device_id not in self._phone_cards:
                device_widget = QWidget()
                device_layout = QVBoxLayout(device_widget)
                device_layout.setContentsMargins(0, 0, 0, 0)
                device_layout.setSpacing(4)

                header_row = QHBoxLayout()
                header_row.setContentsMargins(0, 0, 0, 0)
                header_row.setSpacing(8)
                name_label = QLabel(name)
                name_label.setObjectName("monitorCardTitle")
                updated_label = QLabel(_updated_text(updated))
                updated_label.setObjectName("monitorCardDetail")
                header_row.addWidget(name_label)
                header_row.addWidget(updated_label)
                header_row.addStretch(1)
                device_layout.addLayout(header_row)

                stats_row = QHBoxLayout()
                stats_row.setContentsMargins(0, 0, 0, 0)
                stats_row.setSpacing(8)

                device_cards: dict[str, StatCard] = {}
                for title in ("CPU", "Battery", "Storage", "RAM", "Uptime"):
                    card = StatCard(
                        title, phone_accents.get(title, "cpu"), compact=True
                    )
                    stats_row.addWidget(card, 1)
                    device_cards[title] = card

                device_layout.addLayout(stats_row)

                phone_chart = UnifiedChartWidget(series=self.PHONE_CHART_SERIES)
                phone_chart.setMinimumHeight(self.PHONE_CHART_HEIGHT)
                phone_chart.setSizePolicy(
                    QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
                )
                phone_chart.set_placeholder("Waiting for phone telemetry…")
                phone_chart.setToolTip(
                    "Paired phone history: last 60 seconds (battery, CPU, RAM, storage)."
                )
                device_layout.addWidget(phone_chart)

                self._phone_cards_layout.addWidget(device_widget, i, 0)
                self._phone_cards[device_id] = {
                    "widget": device_widget,
                    "cards": device_cards,
                    "chart": phone_chart,
                    "name_label": name_label,
                    "updated_label": updated_label,
                }

            device_info = self._phone_cards[device_id]
            device_info["name_label"].setText(name)
            device_info["updated_label"].setText(_updated_text(updated))

            cards = device_info["cards"]
            cards["CPU"].set_value(cpu_text)
            cards["Battery"].set_value(battery_text)
            cards["Storage"].set_value(storage_text)
            cards["RAM"].set_value(ram_text)
            cards["Uptime"].set_value(uptime_text)

            chart = device_info["chart"]
            chart.set_history("BATTERY", _history_values(history, "battery_percent"))
            chart.set_history("CPU", _history_values(history, "cpu_percent"))
            chart.set_history("RAM", _history_values(history, "ram_used_percent"))
            chart.set_history("STORAGE", _history_values(history, "storage_used_percent"))
            chart.set_legend("BATTERY", f"Battery: {battery_text}")
            chart.set_legend("CPU", f"CPU: {cpu_text}")
            chart.set_legend("RAM", f"RAM: {ram_text}")
            chart.set_legend("STORAGE", f"Storage: {storage_text}")

        # Remove cards for devices no longer present
        for device_id in existing_devices - current_devices:
            device_info = self._phone_cards.pop(device_id)
            widget = device_info["widget"]
            self._phone_cards_layout.removeWidget(widget)
            widget.deleteLater()

    # -- async snapshot path ------------------------------------------

    def _on_tick(self) -> None:
        """Timer tick (UI thread): ask for a snapshot without blocking."""
        self._request_snapshot()

    def _request_snapshot(self) -> bool:
        """Queue one snapshot on the thread pool; False when one is running."""
        if self._snapshot_busy:
            return False

        self._snapshot_busy = True
        worker = MonitorSnapshotWorker(self._monitor)
        worker.signals.result.connect(self._on_snapshot)
        worker.signals.failed.connect(self._on_snapshot_failed)
        try:
            QThreadPool.globalInstance().start(worker)
        except Exception as exc:  # noqa: BLE001 - a busy pool must not freeze the UI
            self._snapshot_busy = False
            logger.debug("Could not queue monitor snapshot: %s", exc)
            return False

        self._snapshot_worker = worker
        return True

    def _on_snapshot(self, snapshot: object) -> None:
        """A worker finished (UI thread): render the snapshot, keep the old on error."""
        self._snapshot_busy = False
        self._snapshot_worker = None
        if not isinstance(snapshot, dict):
            return
        try:
            self._apply_snapshot(snapshot)
        except Exception:  # noqa: BLE001 - a bad snapshot must not crash the page
            logger.warning("Could not render monitor snapshot", exc_info=True)

    def _on_snapshot_failed(self, message: str) -> None:
        """A worker failed (UI thread): previous values stay on screen."""
        self._snapshot_busy = False
        self._snapshot_worker = None
        logger.debug("Monitor snapshot failed: %s", message)

    def _update_cards_from_snapshot(self) -> None:
        """Initial populating from a first snapshot."""
        try:
            self.refresh()
        except Exception:
            pass
