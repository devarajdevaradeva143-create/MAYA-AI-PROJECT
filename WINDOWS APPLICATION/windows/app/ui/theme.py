"""Maya desktop design tokens + QSS generator (plan section 10).

One palette per theme; `theme: system` follows the OS colour scheme and
switches live. Widgets never hardcode colours: they get their look from the
application stylesheet built here.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QColor, QGuiApplication

MODES = ("dark", "light", "system")
DEFAULT_MODE = "system"
SIDEBAR_WIDTH = 220
HEADER_HEIGHT = 64
CARD_RADIUS = 18
BUTTON_HEIGHT = 40


@dataclass(frozen=True, slots=True)
class Palette:
    dark: bool
    background: str
    surface: str
    surface_high: str
    primary: str
    secondary: str
    accent: str
    text: str
    text_muted: str
    success: str
    warning: str
    error: str
    border: str

    def rgba(self, token: str, alpha: float) -> str:
        """`rgba(r, g, b, a)` for translucent chips and highlights."""
        color = QColor(getattr(self, token))
        return f"rgba({color.red()}, {color.green()}, {color.blue()}, {alpha:.2f})"


DARK = Palette(
    dark=True,
    background="#000000",
    surface="#111111",
    surface_high="#1F1F1F",
    primary="#FFFFFF",
    secondary="#D4D4D4",
    accent="#FFFFFF",
    text="#FFFFFF",
    text_muted="#A3A3A3",
    success="#FFFFFF",
    warning="#C8C8C8",
    error="#E0E0E0",
    border="#2E2E2E",
)

LIGHT = Palette(
    dark=False,
    background="#FFFFFF",
    surface="#FFFFFF",
    surface_high="#EFEFEF",
    primary="#000000",
    secondary="#262626",
    accent="#000000",
    text="#000000",
    text_muted="#595959",
    success="#1A1A1A",
    warning="#404040",
    error="#000000",
    border="#D9D9D9",
)


# ---------------------------------------------------------------------------
# Neon glass tokens — Voice + Chat screens and the blue-glass shell
# (mockup design). Only these areas use them; the palettes above stay
# untouched for the other pages. Widgets must reference these constants,
# never raw hex values.
# ---------------------------------------------------------------------------

NEON_CYAN = "#FFFFFF"
NEON_BLUE = "#BDBDBD"
NEON_BLUE_DEEP = "#3D3D3D"
NEON_USER_GRADIENT = (
    "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #4A4A4A, stop:1 #262626)"
)
NEON_SIDEBAR_GRADIENT = (
    "qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #161616, stop:1 #050505)"
)
NEON_TEXT_SOFT = "#E6E6E6"
NEON_TEXT_DIM = "#A6A6A6"
NEON_PANEL_BG = "rgba(255, 255, 255, 0.06)"
NEON_PANEL_BORDER = "rgba(255, 255, 255, 0.24)"

# System Monitor dashboard — monochrome shades per metric.
MONITOR_CPU = "#FFFFFF"
MONITOR_RAM = "#CFCFCF"
MONITOR_STORAGE = "#B3B3B3"
MONITOR_GPU = "#E0E0E0"
MONITOR_NET = "#C4C4C4"
MONITOR_CARD_BG = "rgba(18, 18, 18, 0.82)"
MONITOR_CARD_BORDER = "rgba(255, 255, 255, 0.14)"

# Settings — mobile-style action-row icon tiles (black & white grayscale).
SETTINGS_TILE_COLORS: dict[str, str] = {
    "primary": "#D9D9D9",
    "secondary": "#8C8C8C",
    "tertiary": "#BDBDBD",
    "success": "#A6A6A6",
    "warning": "#E0E0E0",
    "danger": "#737373",
}

_HEX_COLOR_RE = re.compile(r"#([0-9A-Fa-f]{6})\b")
_RGB_COLOR_RE = re.compile(
    r"\b(rgba?)\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*(,\s*[0-9.]+\s*)?\)"
)


def _gray_value(r: int, g: int, b: int) -> int:
    return round(0.2126 * r + 0.7152 * g + 0.0722 * b)


def _monochrome_css(qss: str) -> str:
    """Force every colour in the stylesheet into pure grayscale."""

    def _hex(match: re.Match[str]) -> str:
        value = int(match.group(1), 16)
        gray = _gray_value((value >> 16) & 0xFF, (value >> 8) & 0xFF, value & 0xFF)
        return f"#{gray:02X}{gray:02X}{gray:02X}"

    def _rgb(match: re.Match[str]) -> str:
        name = match.group(1)
        gray = _gray_value(int(match.group(2)), int(match.group(3)), int(match.group(4)))
        alpha = match.group(5) or ""
        return f"{name}({gray}, {gray}, {gray}{alpha})"

    qss = _HEX_COLOR_RE.sub(_hex, qss)
    return _RGB_COLOR_RE.sub(_rgb, qss)


def neon_rgba(hex_color: str, alpha: float) -> str:
    """`rgba(r, g, b, a)` from a hex color, for translucent neon chips."""
    color = QColor(hex_color)
    return f"rgba({color.red()}, {color.green()}, {color.blue()}, {alpha:.2f})"


def system_is_dark() -> bool:
    """Follow the OS colour scheme; default dark when unavailable."""
    hints = QGuiApplication.styleHints()
    if hints is None:
        return True
    try:
        return hints.colorScheme() == Qt.ColorScheme.Dark
    except (AttributeError, TypeError):
        return True


def palette_for(mode: str) -> Palette:
    normalized = (mode or DEFAULT_MODE).strip().lower()
    if normalized == "light":
        return LIGHT
    if normalized == "dark":
        return DARK
    return DARK if system_is_dark() else LIGHT


def build_qss(palette: Palette, base_font_size: int = 14) -> str:
    """Full application stylesheet for one palette."""
    p = palette
    accent = NEON_CYAN if p.dark else p.primary
    settings_heading = "#FFFFFF" if p.dark else p.text
    settings_page_bg = (
        "qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #061426, "
        "stop:0.55 #0A2038, stop:1 #030A14)"
        if p.dark
        else "qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #F4F6FB, stop:1 #ECEFF7)"
    )
    settings_panel_bg = (
        "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 rgba(11, 34, 64, 0.90), "
        "stop:1 rgba(5, 17, 36, 0.80))"
        if p.dark
        else "qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #FFFFFF, stop:1 #FCFDFF)"
    )
    settings_panel_border = "rgba(0, 229, 255, 0.22)" if p.dark else p.border
    settings_card_bg = (
        "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 rgba(11, 32, 61, 0.76), "
        "stop:1 rgba(6, 19, 41, 0.66))"
        if p.dark
        else "#FFFFFF"
    )
    settings_card_border = "rgba(0, 229, 255, 0.16)" if p.dark else p.border
    settings_input_bg = "rgba(6, 20, 40, 0.78)" if p.dark else "#FFFFFF"
    settings_input_border = "rgba(120, 200, 255, 0.28)" if p.dark else p.border
    settings_chip_bg = "rgba(0, 229, 255, 0.08)" if p.dark else p.surface_high
    settings_chip_border = "rgba(0, 229, 255, 0.20)" if p.dark else p.border
    settings_text_dim = NEON_TEXT_DIM if p.dark else p.text_muted
    settings_nav_hover = "rgba(0, 229, 255, 0.08)" if p.dark else p.rgba("primary", 0.08)
    settings_nav_checked_bg = "rgba(0, 229, 255, 0.14)" if p.dark else p.rgba("primary", 0.10)
    settings_nav_checked_border = "rgba(0, 229, 255, 0.55)" if p.dark else p.rgba("primary", 0.35)
    settings_button_bg = "rgba(15, 38, 68, 0.86)" if p.dark else p.surface
    settings_button_hover = "rgba(0, 229, 255, 0.14)" if p.dark else p.rgba("primary", 0.08)
    settings_button_border = "rgba(120, 200, 255, 0.26)" if p.dark else p.border
    settings_button_text = "#E8F2FF" if p.dark else p.text
    settings_primary_bg = (
        "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #FFFFFF, stop:1 #D6D6D6)"
        if p.dark
        else p.primary
    )
    settings_primary_hover = (
        "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #FFFFFF, stop:1 #BFBFBF)"
        if p.dark
        else p.secondary
    )
    settings_primary_text = "#000000" if p.dark else "#FFFFFF"
    settings_choice_bg = "rgba(15, 38, 68, 0.55)" if p.dark else p.surface_high
    settings_choice_checked_bg = (
        "rgba(0, 229, 255, 0.14)" if p.dark else p.rgba("primary", 0.10)
    )
    # Header (light theme uses solid surface instead of the blue glass bar).
    header_bg = "rgba(6, 18, 36, 0.92)" if p.dark else p.surface
    header_border = neon_rgba(NEON_CYAN, 0.25) if p.dark else p.border
    header_text = "#FFFFFF" if p.dark else p.text
    header_dim = NEON_TEXT_DIM if p.dark else p.text_muted
    header_control_bg = "rgba(7, 22, 44, 0.55)" if p.dark else p.surface_high
    header_control_border = (
        "rgba(0, 229, 255, 0.28)" if p.dark else p.border
    )
    header_control_hover = (
        "rgba(0, 229, 255, 0.16)" if p.dark else p.rgba("primary", 0.12)
    )
    # Command palette + Quick Ask overlays.
    overlay_bg = "#0B1C34" if p.dark else p.surface
    overlay_border = "rgba(0, 229, 255, 0.30)" if p.dark else p.border
    overlay_divider = "rgba(0, 229, 255, 0.14)" if p.dark else p.border
    overlay_text = "#FFFFFF" if p.dark else p.text
    overlay_dim = NEON_TEXT_DIM if p.dark else p.text_muted
    overlay_hover = "rgba(0, 229, 255, 0.10)" if p.dark else p.rgba("primary", 0.08)
    overlay_row_bg = "rgba(0, 229, 255, 0.08)" if p.dark else p.surface_high
    overlay_bubble_user = (
        "rgba(0, 229, 255, 0.12)" if p.dark else p.rgba("primary", 0.09)
    )
    overlay_bubble_border = (
        "rgba(0, 229, 255, 0.26)" if p.dark else p.rgba("primary", 0.22)
    )
    overlay_bubble_assistant = "rgba(8, 24, 48, 0.72)" if p.dark else p.surface_high
    return _monochrome_css(f"""
    QWidget {{
        font-family: "Segoe UI", "Noto Sans", sans-serif;
        font-size: {base_font_size}px;
        color: {p.text};
    }}
    QMainWindow, QWidget#central, QStackedWidget#pages, QWidget#pageBody {{
        background-color: {p.background};
    }}
    QFrame#sidebar {{
        background-color: {NEON_SIDEBAR_GRADIENT};
        border-right: 1px solid {neon_rgba(NEON_CYAN, 0.18)};
    }}
    QLabel#logo {{
        color: {NEON_CYAN};
        font-size: 21px;
        font-weight: 700;
        letter-spacing: 1px;
    }}
    QLabel#logoHint {{
        color: {neon_rgba(NEON_TEXT_DIM, 0.75)};
        font-size: 11px;
    }}
    QPushButton#navButton {{
        background-color: transparent;
        border: none;
        border-radius: 10px;
        padding: 10px 14px;
        text-align: left;
        color: {NEON_TEXT_DIM};
        font-size: {base_font_size}px;
    }}
    QPushButton#navButton:hover {{
        background-color: {neon_rgba(NEON_CYAN, 0.10)};
        color: #FFFFFF;
    }}
    QPushButton#navButton:checked {{
        background-color: {neon_rgba(NEON_CYAN, 0.14)};
        color: {NEON_CYAN};
        font-weight: 600;
        border-left: 3px solid {NEON_CYAN};
        padding-left: 17px;
    }}
    QFrame#header {{
        background-color: {header_bg};
        border-bottom: 1px solid {header_border};
    }}
    QLabel#pageTitle {{
        font-size: 20px;
        font-weight: 600;
        color: {header_text};
    }}
    QLabel#pageSubtitle {{
        font-size: 11px;
        color: {header_dim};
    }}
    QPushButton#headerCommandButton {{
        background-color: {header_control_bg};
        border: 1px solid {header_control_border};
        border-radius: 10px;
        padding: 0px 12px;
        min-height: 0px;
        color: {header_text};
        font-size: 12px;
        font-weight: 600;
    }}
    QPushButton#headerCommandButton:hover {{
        background-color: {header_control_hover};
        border-color: {accent};
        color: {header_text};
    }}
    QPushButton#headerThemeButton {{
        background-color: {header_control_bg};
        border: 1px solid {header_control_border};
        border-radius: 10px;
        padding: 0px;
        min-height: 0px;
        color: {header_text};
        font-size: 15px;
    }}
    QPushButton#headerThemeButton:hover {{
        background-color: {header_control_hover};
        border-color: {accent};
    }}
    QLabel#statusChip {{
        border-radius: 10px;
        padding: 4px 12px;
        font-size: 12px;
        font-weight: 600;
        background-color: {p.surface_high};
        color: {p.text_muted};
    }}
    QLabel#statusChip[state="ok"] {{
        background-color: {p.rgba("success", 0.15)};
        color: {p.success};
    }}
    QLabel#statusChip[state="warn"] {{
        background-color: {p.rgba("warning", 0.15)};
        color: {p.warning};
    }}
    QLabel#statusChip[state="error"] {{
        background-color: {p.rgba("error", 0.15)};
        color: {p.error};
    }}
    QPushButton#iconButton {{
        background-color: {p.surface_high};
        border: none;
        border-radius: 10px;
        padding: 8px 12px;
        color: {p.text};
    }}
    QPushButton#iconButton:hover {{
        background-color: {p.rgba("primary", 0.18)};
        color: {p.primary};
    }}
    QLabel#emptyIcon {{
        font-size: 44px;
    }}
    QLabel#emptyTitle {{
        font-size: 18px;
        font-weight: 600;
        color: {p.text};
    }}
    QLabel#emptyHint {{
        color: {p.text_muted};
    }}
    QLabel#cardLabel {{
        color: {p.text_muted};
        font-size: 12px;
        text-transform: uppercase;
    }}
    QLabel#cardValue {{
        font-size: 24px;
        font-weight: 600;
    }}
    QFrame#card {{
        background-color: {p.surface};
        border: 1px solid {p.border};
        border-radius: {CARD_RADIUS}px;
    }}
    QLabel#sectionTitle {{
        font-size: 15px;
        font-weight: 600;
        color: {p.text};
    }}
    QScrollArea {{
        background: transparent;
        border: none;
    }}
    QScrollBar:vertical {{
        background: transparent;
        width: 10px;
        margin: 2px;
    }}
    QScrollBar::handle:vertical {{
        background: {p.surface_high};
        border-radius: 4px;
        min-height: 32px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: {p.primary};
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0;
    }}
    QSplitter::handle {{
        background: transparent;
    }}
    QSplitter::handle:hover {{
        background: {p.surface_high};
    }}
    QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QSpinBox, QDoubleSpinBox {{
        background-color: {p.surface};
        border: 1px solid {p.border};
        border-radius: 10px;
        padding: 8px 10px;
        selection-background-color: {p.primary};
        selection-color: {p.background};
    }}
    QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus,
    QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {{
        border-color: {p.primary};
    }}
    QComboBox::drop-down {{
        border: none;
        width: 26px;
    }}
    QComboBox QAbstractItemView {{
        background-color: {p.surface};
        color: {p.text};
        border: 1px solid {p.border};
        selection-background-color: {p.surface_high};
        selection-color: {p.text};
        outline: none;
    }}
    QCheckBox {{
        spacing: 10px;
        color: {p.text};
    }}
    QCheckBox::indicator {{
        width: 18px;
        height: 18px;
        border-radius: 5px;
        border: 1px solid {p.border};
        background-color: {p.surface};
    }}
    QCheckBox::indicator:hover {{
        border-color: {p.primary};
    }}
    QCheckBox::indicator:checked {{
        background-color: {p.primary};
        border-color: {p.primary};
    }}
    QLabel#formStatus {{
        color: {p.text_muted};
        font-size: 12px;
    }}
    QLabel#formStatus[state="ok"] {{
        color: {p.success};
    }}
    QLabel#formStatus[state="error"] {{
        color: {p.error};
    }}
    QFrame#bubbleUser {{
        background-color: {p.rgba("primary", 0.18)};
        border-radius: 14px;
    }}
    QFrame#bubbleAssistant {{
        background-color: {p.surface};
        border: 1px solid {p.border};
        border-radius: 14px;
    }}
    QFrame#banner {{
        background-color: {p.rgba("error", 0.12)};
        border: 1px solid {p.rgba("error", 0.40)};
        border-radius: 12px;
    }}
    QFrame#banner[state="info"] {{
        background-color: {p.surface_high};
        border: 1px solid {p.border};
    }}
    QLabel#bannerText {{
        color: {p.error};
    }}
    QFrame#banner[state="info"] QLabel#bannerText {{
        color: {p.text_muted};
    }}
    QPushButton {{
        background-color: {p.surface_high};
        border: none;
        border-radius: 10px;
        padding: 8px 16px;
        min-height: {BUTTON_HEIGHT - 16}px;
        color: {p.text};
    }}
    QPushButton:hover {{
        background-color: {p.rgba("primary", 0.18)};
    }}
    QPushButton:disabled {{
        color: {p.text_muted};
        background-color: {p.surface_high};
    }}
    QPushButton#primaryButton {{
        background-color: {p.primary};
        color: {p.background};
        font-weight: 600;
    }}
    QPushButton#primaryButton:hover {{
        background-color: {p.secondary};
    }}
    QPushButton#switchOn {{
        background-color: {p.success};
        border: none;
        border-radius: 16px;
        color: {p.background};
        font-weight: 700;
    }}
    QPushButton#switchOn:hover {{
        background-color: {p.rgba("success", 0.85)};
    }}
    QPushButton#switchOff {{
        background-color: {p.surface_high};
        border: 1px solid {p.border};
        border-radius: 16px;
        color: {p.text_muted};
        font-weight: 600;
    }}
    QPushButton#switchOff:hover {{
        border: 1px solid {p.primary};
        color: {p.primary};
    }}
    QLabel#bubbleMeta {{
        color: {p.text_muted};
        font-size: 11px;
        font-weight: 600;
    }}
    /* ------------------------------------------------------------
       Neon glass — Voice + Chat screens (mockup design)
       ------------------------------------------------------------ */
    QWidget#pageImmersive {{
        background: transparent;
    }}
    QLabel#clockLabel {{
        color: {header_text if p.dark else p.text_muted};
        font-size: 12px;
        font-weight: 600;
        background: transparent;
    }}
    QFrame#neonFrame {{
        background-color: {neon_rgba("#04152E", 0.40)};
        border: 2px solid {neon_rgba(NEON_CYAN, 0.72)};
        border-radius: 26px;
    }}
    QFrame#pageHeaderBar {{
        background-color: {NEON_PANEL_BG};
        border: 1px solid {NEON_PANEL_BORDER};
        border-radius: 18px;
    }}
    QLabel#headerBrand {{
        font-size: 22px;
        font-weight: 700;
        color: #FFFFFF;
    }}
    QLabel#headerSubtitle {{
        font-size: 12px;
        color: {NEON_TEXT_DIM};
    }}
    QFrame#statusPill {{
        background-color: {neon_rgba("#071A33", 0.72)};
        border: 1px solid {neon_rgba(NEON_CYAN, 0.28)};
        border-radius: 18px;
    }}
    QLabel#onlineDot {{
        color: #4ADE80;
        font-size: 14px;
        background: transparent;
    }}
    QLabel#headerOnline {{
        color: #4ADE80;
        font-size: 13px;
        font-weight: 600;
        background: transparent;
    }}
    QFrame#headerSeparator {{
        background-color: {neon_rgba(NEON_CYAN, 0.35)};
        border: none;
    }}
    QLabel#pageClock {{
        color: {NEON_TEXT_SOFT};
        font-size: 12px;
        font-weight: 600;
        background: transparent;
    }}
    QPushButton#gearButton {{
        background-color: transparent;
        border: 1px solid {neon_rgba(NEON_CYAN, 0.30)};
        border-radius: 16px;
        color: {NEON_TEXT_SOFT};
        font-size: 15px;
        padding: 0px;
        min-height: 0px;
    }}
    QPushButton#gearButton:hover {{
        background-color: {neon_rgba(NEON_CYAN, 0.18)};
        border-color: {NEON_CYAN};
        color: #FFFFFF;
    }}
    QLabel#neonBrand {{
        font-size: 46px;
        font-weight: 700;
        color: #FFFFFF;
    }}
    QLabel#neonTagline {{
        font-size: 16px;
        color: {NEON_TEXT_SOFT};
    }}
    QFrame#glassPanel {{
        background-color: {neon_rgba("#071B36", 0.66)};
        border: 1px solid {neon_rgba(NEON_CYAN, 0.42)};
        border-radius: 20px;
    }}
    QLabel#glassCardTitle {{
        font-size: 18px;
        font-weight: 700;
        color: #FFFFFF;
    }}
    QLabel#glassCardHint {{
        font-size: 12px;
        color: {NEON_TEXT_DIM};
    }}
    QPushButton#tryChip {{
        background-color: {neon_rgba("#0B2A52", 0.72)};
        border: 1px solid {neon_rgba(NEON_CYAN, 0.34)};
        border-radius: 14px;
        padding: 9px 14px;
        text-align: left;
        color: #E4F2FF;
        font-size: 13px;
        font-weight: 500;
    }}
    QPushButton#tryChip:hover {{
        background-color: {neon_rgba(NEON_CYAN, 0.14)};
        border: 1px solid {neon_rgba(NEON_CYAN, 0.75)};
        color: #FFFFFF;
    }}
    QFrame#micPill {{
        background-color: {neon_rgba("#0B2E5E", 0.72)};
        border: 2px solid {NEON_CYAN};
        border-radius: 26px;
    }}
    QFrame#micPill[state="listening"] {{
        border: 1px solid {NEON_CYAN};
        background-color: {neon_rgba("#0E2F55", 0.78)};
    }}
    QFrame#micPill[state="locked"] {{
        border: 1px solid {neon_rgba("#F87171", 0.70)};
        background-color: {neon_rgba("#3A1520", 0.68)};
    }}
    QLabel#micPillText {{
        font-size: 17px;
        font-weight: 700;
        color: #FFFFFF;
    }}
    QLabel#micHint {{
        font-size: 13px;
        color: {NEON_TEXT_DIM};
    }}
    QFrame#controlBar {{
        background-color: {neon_rgba("#081D3C", 0.68)};
        border: 1px solid {neon_rgba(NEON_CYAN, 0.42)};
        border-radius: 22px;
    }}
    QLabel#controlLabel {{
        font-size: 14px;
        color: #D6E9FF;
    }}
    QLabel#controlValue {{
        font-size: 14px;
        font-weight: 700;
        color: {NEON_CYAN};
    }}
    QPushButton#circleIcon {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
            stop:0 {neon_rgba("#2F8FFF", 0.72)},
            stop:0.55 {neon_rgba("#1254B8", 0.78)},
            stop:1 {neon_rgba("#0A2C68", 0.85)});
        border: 1px solid {neon_rgba(NEON_CYAN, 0.72)};
        border-radius: 28px;
        color: {NEON_CYAN};
        font-size: 20px;
    }}
    QPushButton#circleIcon:hover {{
        border: 1px solid {NEON_CYAN};
        background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
            stop:0 {neon_rgba("#4AA8FF", 0.85)},
            stop:1 {neon_rgba("#0E3D8C", 0.90)});
    }}
    QPushButton#circleIcon:checked {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
            stop:0 #8FEAFF,
            stop:0.35 #38B6FF,
            stop:0.72 #1E7BFF,
            stop:1 #0E4FC0);
        border: 2px solid #BFF4FF;
        color: #FFFFFF;
        font-weight: 700;
    }}
    QPushButton#circleIcon[role="mode"]:checked {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
            stop:0 {neon_rgba("#2F8FFF", 0.72)},
            stop:0.55 {neon_rgba("#1254B8", 0.78)},
            stop:1 {neon_rgba("#0A2C68", 0.85)});
        border: 1px solid {neon_rgba(NEON_CYAN, 0.72)};
        color: {NEON_CYAN};
    }}
    QComboBox#neoCombo {{
        background: transparent;
        border: none;
        padding: 0 4px;
        color: {NEON_CYAN};
        font-size: 13px;
        font-weight: 600;
    }}
    QComboBox#neoCombo::drop-down {{
        border: none;
        width: 20px;
    }}
    QComboBox#neoCombo QAbstractItemView {{
        background-color: #071A33;
        color: {NEON_TEXT_SOFT};
        border: 1px solid {neon_rgba(NEON_CYAN, 0.35)};
        selection-background-color: {neon_rgba(NEON_CYAN, 0.20)};
        selection-color: #FFFFFF;
        outline: none;
    }}
    QSlider#neoSlider::groove:horizontal {{
        height: 6px;
        background: {neon_rgba(NEON_CYAN, 0.25)};
        border-radius: 3px;
    }}
    QSlider#neoSlider::sub-page:horizontal {{
        background: {NEON_CYAN};
        border-radius: 3px;
    }}
    QSlider#neoSlider::handle:horizontal {{
        width: 14px;
        height: 14px;
        margin: -4px 0;
        background: #FFFFFF;
        border: 2px solid {NEON_CYAN};
        border-radius: 7px;
    }}
    QLabel#voiceTagline {{
        font-size: 17px;
        font-weight: 700;
        color: #FFFFFF;
    }}
    QFrame#chatToolbar {{
        background-color: {NEON_PANEL_BG};
        border: 1px solid {NEON_PANEL_BORDER};
        border-radius: 16px;
    }}
    QLabel#chatBrand {{
        font-size: 22px;
        font-weight: 700;
        color: #FFFFFF;
    }}
    QLabel#neoChip {{
        background-color: {neon_rgba("#FFFFFF", 0.08)};
        border: 1px solid {NEON_PANEL_BORDER};
        border-radius: 11px;
        padding: 4px 10px;
        font-size: 12px;
        font-weight: 600;
        color: {NEON_TEXT_SOFT};
    }}
    QLabel#neoChip[state="ok"] {{
        background-color: {neon_rgba("#4ADE80", 0.16)};
        border: 1px solid {neon_rgba("#4ADE80", 0.45)};
        color: #4ADE80;
    }}
    QLabel#neoChip[state="warn"] {{
        background-color: {neon_rgba("#FBBF24", 0.16)};
        border: 1px solid {neon_rgba("#FBBF24", 0.45)};
        color: #FBBF24;
    }}
    QLabel#neoChip[state="error"] {{
        background-color: {neon_rgba("#F87171", 0.16)};
        border: 1px solid {neon_rgba("#F87171", 0.45)};
        color: #F87171;
    }}
    QFrame#bubbleUserNeo {{
        background-color: {NEON_USER_GRADIENT};
        border: none;
        border-radius: 16px;
    }}
    QFrame#bubbleAssistantNeo {{
        background-color: {neon_rgba("#071830", 0.62)};
        border: 1px solid {neon_rgba(NEON_CYAN, 0.35)};
        border-radius: 16px;
    }}
    QLabel#bubbleTime {{
        font-size: 10px;
        font-weight: 600;
        color: {neon_rgba("#D2E8FF", 0.70)};
    }}
    QLabel#avatarNeo {{
        background-color: {NEON_USER_GRADIENT};
        border: 1px solid {neon_rgba(NEON_CYAN, 0.55)};
        border-radius: 17px;
        color: #FFFFFF;
        font-size: 13px;
        font-weight: 700;
    }}
    QLabel#bubbleCheck {{
        font-size: 10px;
        font-weight: 600;
        color: #8FD8FF;
    }}
    QFrame#composerBar {{
        background-color: {neon_rgba("#07162C", 0.62)};
        border: 1px solid {neon_rgba(NEON_CYAN, 0.35)};
        border-radius: 24px;
    }}
    QPlainTextEdit#composerInput {{
        background-color: {neon_rgba("#061428", 0.55)};
        border: 1px solid {neon_rgba(NEON_CYAN, 0.22)};
        border-radius: 18px;
        padding: 8px 14px;
        color: #EAF6FF;
    }}
    QPlainTextEdit#composerInput:focus {{
        border: 1px solid {neon_rgba(NEON_CYAN, 0.55)};
    }}
    QPushButton#composerMic {{
        background-color: {neon_rgba(NEON_BLUE, 0.65)};
        border: 1px solid {neon_rgba(NEON_CYAN, 0.70)};
        border-radius: 23px;
        color: #FFFFFF;
        font-size: 18px;
        padding: 0px;
        min-height: 0px;
    }}
    QPushButton#composerMic:hover {{
        background-color: {NEON_BLUE};
    }}
    QPushButton#composerMic:disabled {{
        background-color: {neon_rgba(NEON_BLUE, 0.35)};
        border: 1px solid {neon_rgba(NEON_CYAN, 0.35)};
        color: {neon_rgba("#FFFFFF", 0.65)};
    }}
    QPushButton#composerIcon {{
        background-color: {neon_rgba(NEON_CYAN, 0.10)};
        border: 1px solid {neon_rgba(NEON_CYAN, 0.35)};
        border-radius: 19px;
        color: #BFE3FF;
        font-size: 16px;
        padding: 4px;
        min-height: 0px;
    }}
    QPushButton#composerIcon:hover {{
        background-color: {neon_rgba(NEON_CYAN, 0.16)};
        color: #FFFFFF;
    }}
    QPushButton#composerIcon:disabled {{
        color: {neon_rgba("#BFE3FF", 0.35)};
        border: 1px solid {neon_rgba(NEON_CYAN, 0.15)};
        background: transparent;
    }}
    QPushButton#sendButton {{
        background-color: {NEON_USER_GRADIENT};
        border: none;
        border-radius: 23px;
        color: #FFFFFF;
        font-size: 18px;
        font-weight: 700;
        padding: 0px;
        min-height: 0px;
    }}
    QPushButton#sendButton:hover {{
        background-color: {NEON_BLUE};
    }}
    QPushButton#sendButton[state="stop"] {{
        background-color: {neon_rgba("#E53935", 0.92)};
    }}
    QPushButton#sendButton:disabled {{
        background-color: {neon_rgba(NEON_BLUE, 0.35)};
        color: {neon_rgba("#FFFFFF", 0.50)};
    }}
    QComboBox#pillCombo {{
        background-color: {NEON_PANEL_BG};
        border: 1px solid {NEON_PANEL_BORDER};
        border-radius: 14px;
        padding: 6px 12px;
        color: {NEON_TEXT_SOFT};
        font-size: 13px;
    }}
    QComboBox#pillCombo:hover {{
        border: 1px solid {neon_rgba(NEON_CYAN, 0.65)};
    }}
    QComboBox#pillCombo::drop-down {{
        border: none;
        width: 22px;
    }}
    QComboBox#pillCombo QAbstractItemView {{
        background-color: #071A33;
        color: {NEON_TEXT_SOFT};
        border: 1px solid {neon_rgba(NEON_CYAN, 0.35)};
        selection-background-color: {neon_rgba(NEON_CYAN, 0.20)};
        selection-color: #FFFFFF;
        outline: none;
    }}
    QPushButton#ghostNeo {{
        background: transparent;
        border: 1px solid {neon_rgba(NEON_CYAN, 0.35)};
        border-radius: 12px;
        color: #BFE3FF;
        padding: 7px 14px;
        font-size: 13px;
    }}
    QPushButton#ghostNeo:hover {{
        background-color: {neon_rgba(NEON_CYAN, 0.14)};
        color: #FFFFFF;
    }}
    QPushButton#ghostNeo:checked {{
        background-color: {neon_rgba(NEON_CYAN, 0.20)};
        border: 1px solid {NEON_CYAN};
        color: #FFFFFF;
        font-weight: 600;
    }}
    QPushButton#ghostNeo:disabled {{
        background: transparent;
        border: 1px solid {neon_rgba(NEON_CYAN, 0.18)};
        color: {neon_rgba("#BFE3FF", 0.40)};
    }}
    QPlainTextEdit#voiceTranscript {{
        font-family: "Cascadia Mono", "Consolas", monospace;
        font-size: 11px;
    }}
    /* ------------------------------------------------------------
       System Monitor dashboard (Monitoring page, mockup design)
       ------------------------------------------------------------ */
    QLabel#monitorTitle {{
        font-size: 20px;
        font-weight: 700;
        letter-spacing: 1.5px;
        color: #FFFFFF;
    }}
    QLabel#monitorHost {{
        font-size: 13px;
        font-weight: 600;
        color: {NEON_TEXT_DIM};
    }}
    QFrame#monitorBand {{
        background-color: {neon_rgba("#0E1A30", 0.78)};
        border: 1px solid {MONITOR_CARD_BORDER};
        border-radius: 12px;
    }}
    QLabel#monitorBandText {{
        font-size: 12px;
        font-weight: 600;
        color: {NEON_TEXT_SOFT};
    }}
    QFrame#monitorCard {{
        background-color: {MONITOR_CARD_BG};
        border: 1px solid {MONITOR_CARD_BORDER};
        border-radius: 16px;
    }}
    QFrame#monitorCard[accent="cpu"] {{
        border: 1px solid {neon_rgba(MONITOR_CPU, 0.32)};
    }}
    QFrame#monitorCard[accent="ram"] {{
        border: 1px solid {neon_rgba(MONITOR_RAM, 0.32)};
    }}
    QFrame#monitorCard[accent="storage"] {{
        border: 1px solid {neon_rgba(MONITOR_STORAGE, 0.32)};
    }}
    QFrame#monitorCard[accent="gpu"] {{
        border: 1px solid {neon_rgba(MONITOR_GPU, 0.34)};
    }}
    QFrame#monitorCard[accent="net"] {{
        border: 1px solid {neon_rgba(MONITOR_NET, 0.32)};
    }}
    QLabel#monitorCardDot {{
        font-size: 13px;
        color: {NEON_TEXT_DIM};
    }}
    QLabel#monitorCardDot[accent="cpu"] {{
        color: {MONITOR_CPU};
    }}
    QLabel#monitorCardDot[accent="ram"] {{
        color: {MONITOR_RAM};
    }}
    QLabel#monitorCardDot[accent="storage"] {{
        color: {MONITOR_STORAGE};
    }}
    QLabel#monitorCardDot[accent="gpu"] {{
        color: {MONITOR_GPU};
    }}
    QLabel#monitorCardDot[accent="net"] {{
        color: {MONITOR_NET};
    }}
    QLabel#monitorCardTitle {{
        font-size: 10px;
        font-weight: 600;
        color: {NEON_TEXT_SOFT};
    }}
    QLabel#monitorCardValue {{
        font-size: 26px;
        font-weight: 700;
        color: #FFFFFF;
    }}
    QLabel#monitorCardValue[accent="cpu"] {{
        color: {MONITOR_CPU};
    }}
    QLabel#monitorCardValue[accent="ram"] {{
        color: {MONITOR_RAM};
    }}
    QLabel#monitorCardValue[accent="storage"] {{
        color: {MONITOR_STORAGE};
    }}
    QLabel#monitorCardValue[accent="gpu"] {{
        color: {MONITOR_GPU};
    }}
    QLabel#monitorCardValue[accent="net"] {{
        color: {MONITOR_NET};
    }}
    QLabel#monitorCardDetail {{
        font-size: 11px;
        color: {NEON_TEXT_DIM};
    }}
    QFrame#monitorChartPanel {{
        background-color: {MONITOR_CARD_BG};
        border: 1px solid {MONITOR_CARD_BORDER};
        border-radius: 16px;
    }}
    QLabel#monitorChartTitle {{
        font-size: 12px;
        font-weight: 700;
        letter-spacing: 1px;
        color: #E8F1FF;
    }}
    QFrame#monitorFooter {{
        background-color: {neon_rgba("#0A1426", 0.78)};
        border: 1px solid {MONITOR_CARD_BORDER};
        border-radius: 12px;
    }}
    QLabel#monitorFooterText {{
        font-size: 11px;
        font-weight: 600;
        color: {NEON_TEXT_DIM};
    }}
    QScrollArea#monitorScroll,
    QScrollArea#monitorScroll > QWidget > QWidget {{
        background: transparent;
        border: none;
    }}
    QScrollArea#monitorScroll QScrollBar:vertical {{
        background: transparent;
        width: 8px;
        margin: 2px;
    }}
    QScrollArea#monitorScroll QScrollBar::handle:vertical {{
        background: {neon_rgba(NEON_CYAN, 0.35)};
        border-radius: 4px;
        min-height: 32px;
    }}
    QScrollArea#monitorScroll QScrollBar::handle:vertical:hover {{
        background: {neon_rgba(NEON_CYAN, 0.65)};
    }}
    QLabel#monitorCardValue[compact="true"] {{
        font-size: 20px;
    }}
    /* ------------------------------------------------------------
       Settings — grouped category boxes + focused detail pages
       ------------------------------------------------------------ */
    QWidget#settingsPage {{
        background: {settings_page_bg};
    }}
    QWidget#settingsColumn,
    QWidget#settingsIndexView,
    QWidget#settingsDetailView,
    QWidget#settingsNavList {{
        background: transparent;
    }}
    QFrame#settingsNavGroup {{
        background-color: {settings_panel_bg};
        border: 1px solid {settings_panel_border};
        border-radius: 18px;
    }}
    QLabel#settingsNavGroupTitle {{
        background: transparent;
        font-size: 15px;
        font-weight: 700;
        color: {settings_heading};
    }}
    QWidget#settingsPage QLineEdit#settingsSearch {{
        background-color: {settings_input_bg};
        border: 1px solid {settings_input_border};
        border-radius: 21px;
        padding: 9px 14px;
        color: {p.text};
        font-size: 15px;
    }}
    QWidget#settingsPage QLineEdit#settingsSearch:focus {{
        border-color: {accent};
    }}
    QPushButton#settingsNavButton {{
        background-color: transparent;
        border: 1px solid transparent;
        border-radius: 12px;
        padding: 0px;
        min-height: 60px;
        max-height: 64px;
        text-align: left;
    }}
    QPushButton#settingsNavButton:hover {{
        background-color: {settings_nav_hover};
        border: 1px solid {settings_card_border};
    }}
    QPushButton#settingsNavButton:pressed {{
        background-color: {settings_nav_checked_bg};
    }}
    QPushButton#settingsNavButton:checked {{
        background-color: {settings_nav_checked_bg};
        border: 1px solid {settings_nav_checked_border};
    }}
    QPushButton#settingsNavButton:focus {{
        border: 1px solid {accent};
    }}
    QPushButton#settingsNavButton:disabled {{
        background-color: transparent;
        border: 1px solid transparent;
    }}
    QLabel#settingsNavTitle {{
        background: transparent;
        font-size: 16px;
        font-weight: 600;
        color: {settings_heading};
    }}
    QPushButton#settingsNavButton:disabled QLabel#settingsNavTitle {{
        color: {settings_text_dim};
    }}
    QLabel#settingsNavSubtitle {{
        background: transparent;
        font-size: 13px;
        color: {settings_text_dim};
    }}
    QLabel#settingsNavChevron {{
        background: transparent;
        font-size: 24px;
        font-weight: 400;
        color: {settings_text_dim};
    }}
    QLabel#settingsNavValue {{
        background-color: {settings_chip_bg};
        border: 1px solid {settings_chip_border};
        border-radius: 9px;
        padding: 3px 9px;
        color: {settings_heading};
        font-size: 13px;
        font-weight: 600;
    }}
    QLabel#settingsNavValue[state="on"] {{
        background-color: {p.rgba("success", 0.12)};
        border-color: {p.rgba("success", 0.40)};
        color: {p.success};
    }}
    QLabel#settingsNavValue[state="off"] {{
        background-color: transparent;
        border-color: {settings_card_border};
        color: {settings_text_dim};
    }}
    QFrame#settingsNavDivider {{
        background-color: {settings_card_border};
        border: none;
        max-height: 1px;
        min-height: 1px;
    }}
    QPushButton#settingsBackButton {{
        background-color: {settings_button_bg};
        border: 1px solid {settings_button_border};
        border-radius: 16px;
        padding: 6px 14px;
        min-height: 22px;
        color: {settings_heading};
        font-size: 14px;
        font-weight: 600;
        text-align: left;
    }}
    QPushButton#settingsBackButton:hover {{
        background-color: {settings_button_hover};
        border-color: {accent};
    }}
    QPushButton#settingsBackButton:focus {{
        border-color: {accent};
    }}
    QLabel#settingsNavEmpty {{
        color: {settings_text_dim};
        font-size: 15px;
        padding: 32px 12px;
    }}
    QScrollArea#settingsScroll,
    QScrollArea#settingsNavScroll {{
        background: transparent;
        border: none;
    }}
    QScrollArea#settingsScroll > QWidget > QWidget,
    QScrollArea#settingsNavScroll > QWidget > QWidget,
    QWidget#settingsSectionPage {{
        background: transparent;
    }}
    QScrollArea#settingsScroll QScrollBar:vertical,
    QScrollArea#settingsNavScroll QScrollBar:vertical {{
        background: transparent;
        width: 8px;
        margin: 2px;
    }}
    QScrollArea#settingsScroll QScrollBar::handle:vertical,
    QScrollArea#settingsNavScroll QScrollBar::handle:vertical {{
        background: {p.rgba("primary", 0.35) if not p.dark else "rgba(0, 229, 255, 0.35)"};
        border-radius: 4px;
        min-height: 32px;
    }}
    QScrollArea#settingsScroll QScrollBar::handle:vertical:hover,
    QScrollArea#settingsNavScroll QScrollBar::handle:vertical:hover {{
        background: {accent};
    }}
    QLabel#settingsSectionTitle {{
        font-size: 22px;
        font-weight: 700;
        color: {settings_heading};
    }}
    QLabel#settingsSectionHint {{
        font-size: 14px;
        color: {settings_text_dim};
    }}
    QFrame#settingsCard {{
        background-color: {settings_card_bg};
        border: 1px solid {settings_card_border};
        border-radius: 16px;
    }}
    QLabel#settingsCardTitle {{
        font-size: 17px;
        font-weight: 600;
        color: {settings_heading};
    }}
    QLabel#settingsCardHint {{
        font-size: 14px;
        color: {settings_text_dim};
    }}
    QLabel#settingsRowTitle {{
        font-size: 15px;
        font-weight: 600;
        color: {settings_heading};
    }}
    QLabel#settingsRowHint {{
        font-size: 13px;
        color: {settings_text_dim};
    }}
    QPushButton#settingsChoiceRow {{
        background-color: {settings_choice_bg};
        border: 1px solid {settings_card_border};
        border-radius: 18px;
        padding: 0px;
        text-align: left;
    }}
    QPushButton#settingsChoiceRow:hover {{
        background-color: {settings_nav_hover};
        border-color: {settings_input_border};
    }}
    QPushButton#settingsChoiceRow:checked {{
        background-color: {settings_choice_checked_bg};
        border: 1px solid {settings_nav_checked_border};
    }}
    QLabel#settingsChoiceTitle {{
        background: transparent;
        font-size: 16px;
        font-weight: 600;
        color: {settings_heading};
    }}
    QLabel#settingsChoiceHint {{
        background: transparent;
        font-size: 13px;
        color: {settings_text_dim};
    }}
    QFrame#settingsNativeRow {{
        background-color: {settings_choice_bg};
        border: 1px solid {settings_card_border};
        border-radius: 18px;
    }}
    QLabel#settingsNativeBadge {{
        font-size: 13px;
        font-weight: 700;
        color: {settings_text_dim};
    }}
    QLabel#settingsNativeBadge[state="ok"] {{
        color: {p.success};
    }}
    QLabel#settingsNativeBadge[state="warn"] {{
        color: {p.warning};
    }}
    QLabel#settingsNativeBadge[state="error"] {{
        color: {p.error};
    }}
    QFrame#settingsDivider {{
        background-color: {settings_card_border};
        border: none;
        max-height: 1px;
        min-height: 1px;
    }}
    QLabel#settingsStatusLine {{
        font-size: 14px;
        font-weight: 600;
        color: {settings_text_dim};
    }}
    QLabel#settingsStatusLine[state="ok"] {{
        color: {p.success};
    }}
    QLabel#settingsStatusLine[state="warn"] {{
        color: {p.warning};
    }}
    QLabel#settingsStatusLine[state="error"] {{
        color: {p.error};
    }}
    QLabel#settingsMetaChip {{
        background-color: {settings_chip_bg};
        border: 1px solid {settings_chip_border};
        border-radius: 9px;
        padding: 4px 10px;
        color: {p.text};
        font-size: 13px;
        font-weight: 500;
    }}
    QLabel#settingsPinValue {{
        background-color: {settings_chip_bg};
        border: 1px solid {settings_chip_border};
        border-radius: 10px;
        padding: 10px 12px;
        color: {settings_heading};
        font-family: "Cascadia Mono", "Consolas", monospace;
        font-size: 15px;
        font-weight: 600;
    }}
    QLabel#settingsQrCode {{
        background-color: #FFFFFF;
        border: none;
        border-radius: 0px;
        padding: 0px;
    }}
    QLabel#settingsLink {{
        color: {accent};
        font-size: 14px;
    }}
    QWidget#settingsPage QPushButton#settingsButton {{
        background-color: {settings_button_bg};
        border: 1px solid {settings_button_border};
        border-radius: 10px;
        padding: 7px 14px;
        min-height: 22px;
        color: {settings_button_text};
        font-size: 14px;
        font-weight: 600;
    }}
    QWidget#settingsPage QPushButton#settingsButton:hover {{
        background-color: {settings_button_hover};
        border-color: {accent};
        color: {settings_heading};
    }}
    QWidget#settingsPage QPushButton#settingsButton:pressed {{
        background-color: {settings_nav_checked_bg};
    }}
    QWidget#settingsPage QPushButton#settingsButton:disabled {{
        background-color: {settings_button_bg};
        border-color: {settings_card_border};
        color: {settings_text_dim};
    }}
    QWidget#settingsPage QPushButton#settingsPrimaryButton {{
        background-color: {settings_primary_bg};
        border: 1px solid transparent;
        border-radius: 10px;
        padding: 8px 18px;
        min-height: 22px;
        color: {settings_primary_text};
        font-size: 14px;
        font-weight: 700;
    }}
    QWidget#settingsPage QPushButton#settingsPrimaryButton:hover {{
        background-color: {settings_primary_hover};
        color: {settings_primary_text};
    }}
    QWidget#settingsPage QPushButton#settingsPrimaryButton:pressed {{
        background-color: {accent};
    }}
    QWidget#settingsPage QPushButton#settingsPrimaryButton:disabled {{
        background-color: {settings_button_bg};
        border: 1px solid {settings_card_border};
        color: {settings_text_dim};
    }}
    QWidget#settingsPage QPushButton#settingsDangerButton {{
        background-color: {p.rgba("error", 0.10)};
        border: 1px solid {p.rgba("error", 0.35)};
        border-radius: 10px;
        padding: 7px 14px;
        min-height: 22px;
        color: {p.error};
        font-size: 14px;
        font-weight: 600;
    }}
    QWidget#settingsPage QPushButton#settingsDangerButton:hover {{
        background-color: {p.rgba("error", 0.18)};
        border-color: {p.error};
        color: {p.error};
    }}
    QWidget#settingsPage QPushButton#settingsDangerButton:disabled {{
        background-color: {settings_button_bg};
        border-color: {settings_card_border};
        color: {settings_text_dim};
    }}
    QWidget#settingsPage QPushButton#settingsButton:focus,
    QWidget#settingsPage QPushButton#settingsPrimaryButton:focus,
    QWidget#settingsPage QPushButton#settingsDangerButton:focus {{
        border-color: {accent};
    }}
    QWidget#settingsPage QLineEdit,
    QWidget#settingsPage QPlainTextEdit,
    QWidget#settingsPage QComboBox,
    QWidget#settingsPage QSpinBox {{
        background-color: {settings_input_bg};
        border: 1px solid {settings_input_border};
        border-radius: 10px;
        padding: 8px 10px;
        color: {p.text};
    }}
    QWidget#settingsPage QLineEdit:focus,
    QWidget#settingsPage QPlainTextEdit:focus,
    QWidget#settingsPage QComboBox:focus,
    QWidget#settingsPage QSpinBox:focus {{
        border-color: {accent};
    }}
    QWidget#settingsPage QComboBox QAbstractItemView {{
        background-color: {p.surface};
        color: {p.text};
        border: 1px solid {settings_input_border};
        selection-background-color: {p.rgba("primary", 0.22)};
        selection-color: {p.text};
        outline: none;
    }}
    QPlainTextEdit#settingsCode {{
        font-family: "Cascadia Mono", "Consolas", monospace;
        font-size: 13px;
    }}
    QFrame#settingsActionBar {{
        background-color: {settings_panel_bg};
        border: 1px solid {settings_panel_border};
        border-radius: 16px;
    }}
    QLabel#settingsDirtyChip {{
        background-color: {p.rgba("warning", 0.14)};
        border: 1px solid {p.rgba("warning", 0.40)};
        border-radius: 9px;
        padding: 4px 10px;
        color: {p.warning};
        font-size: 13px;
        font-weight: 600;
    }}
    /* ------------------------------------------------------------
       Command palette + Quick Ask overlays
       ------------------------------------------------------------ */
    QDialog#commandPalette, QDialog#quickAskDialog {{
        background: transparent;
    }}
    QFrame#overlayCard {{
        background-color: {overlay_bg};
        border: 1px solid {overlay_border};
        border-radius: 18px;
    }}
    QFrame#paletteSearchRow {{
        background: transparent;
        border-bottom: 1px solid {overlay_divider};
    }}
    QLabel#paletteSearchIcon {{
        color: {overlay_dim};
        font-size: 14px;
        background: transparent;
    }}
    QLineEdit#paletteSearch,
    QLineEdit#paletteSearch:focus {{
        background: transparent;
        border: none;
        padding: 6px 4px;
        color: {overlay_text};
        font-size: 15px;
    }}
    QLabel#kbdLabel {{
        background-color: {overlay_row_bg};
        border: 1px solid {overlay_divider};
        border-radius: 6px;
        padding: 2px 7px;
        color: {overlay_dim};
        font-size: 10px;
        font-weight: 600;
    }}
    QLabel#paletteSectionLabel {{
        color: {overlay_dim};
        font-size: 10px;
        font-weight: 700;
        letter-spacing: 1px;
        background: transparent;
    }}
    QListWidget#paletteList {{
        background: transparent;
        border: none;
        outline: none;
        padding: 4px 6px;
    }}
    QListWidget#paletteList::item {{
        border-radius: 10px;
        padding: 0px;
        margin: 2px 4px;
    }}
    QListWidget#paletteList::item:hover {{
        background-color: {overlay_hover};
    }}
    QListWidget#paletteList::item:selected {{
        background-color: {overlay_row_bg};
        border: 1px solid {overlay_bubble_border};
    }}
    QWidget#paletteRow {{
        background: transparent;
    }}
    QLabel#paletteRowIcon {{
        color: {accent};
        font-size: 13px;
        background: transparent;
    }}
    QLabel#paletteRowLabel {{
        color: {overlay_text};
        font-size: 13px;
        font-weight: 600;
        background: transparent;
    }}
    QLabel#paletteRowHint {{
        color: {overlay_dim};
        font-size: 11px;
        background: transparent;
    }}
    QLabel#paletteEmpty {{
        color: {overlay_dim};
        font-size: 12px;
        padding: 22px 12px;
        background: transparent;
    }}
    QFrame#paletteFooter {{
        background: transparent;
        border-top: 1px solid {overlay_divider};
    }}
    QLabel#paletteFooterLabel {{
        color: {overlay_dim};
        font-size: 10px;
        background: transparent;
    }}
    QFrame#quickAskHeader {{
        background: transparent;
        border-bottom: 1px solid {overlay_divider};
    }}
    QLabel#orbBadge {{
        background-color: {settings_primary_bg};
        border-radius: 16px;
        color: {settings_primary_text};
        font-size: 15px;
        font-weight: 700;
    }}
    QLabel#quickAskTitle {{
        color: {overlay_text};
        font-size: 15px;
        font-weight: 700;
        background: transparent;
    }}
    QLabel#quickAskSubtitle {{
        color: {overlay_dim};
        font-size: 11px;
        background: transparent;
    }}
    QScrollArea#quickAskScroll,
    QScrollArea#quickAskScroll > QWidget > QWidget,
    QWidget#quickAskBody {{
        background: transparent;
        border: none;
    }}
    QLabel#quickAskHint {{
        color: {overlay_dim};
        font-size: 11px;
        background: transparent;
    }}
    QPushButton#quickAskChip {{
        background-color: {overlay_row_bg};
        border: 1px solid {overlay_divider};
        border-radius: 10px;
        padding: 8px 10px;
        min-height: 0px;
        color: {overlay_text};
        font-size: 12px;
        text-align: left;
    }}
    QPushButton#quickAskChip:hover {{
        border-color: {accent};
        background-color: {overlay_hover};
    }}
    QLabel#quickAskUser {{
        background-color: {overlay_bubble_user};
        border: 1px solid {overlay_bubble_border};
        border-radius: 12px;
        padding: 8px 12px;
        color: {overlay_text};
        font-size: 13px;
    }}
    QLabel#quickAskAssistant {{
        background-color: {overlay_bubble_assistant};
        border: 1px solid {overlay_divider};
        border-radius: 12px;
        padding: 8px 12px;
        color: {overlay_text};
        font-size: 13px;
    }}
    QLabel#quickAskError {{
        background-color: {p.rgba("error", 0.12)};
        border: 1px solid {p.rgba("error", 0.35)};
        border-radius: 8px;
        padding: 6px 10px;
        color: {p.error};
        font-size: 12px;
    }}
    QFrame#quickAskFooter {{
        background: transparent;
        border-top: 1px solid {overlay_divider};
    }}
    QPlainTextEdit#quickAskInput {{
        background-color: {settings_input_bg};
        border: 1px solid {settings_input_border};
        border-radius: 12px;
        padding: 10px 12px;
        color: {p.text};
        font-size: 13px;
    }}
    QPlainTextEdit#quickAskInput:focus {{
        border-color: {accent};
    }}
    QPushButton#quickAskSendButton {{
        background-color: {settings_primary_bg};
        border: none;
        border-radius: 12px;
        padding: 0px;
        min-height: 0px;
        color: {settings_primary_text};
        font-size: 16px;
        font-weight: 700;
    }}
    QPushButton#quickAskSendButton:hover {{
        background-color: {settings_primary_hover};
    }}
    QPushButton#quickAskSendButton[state="stop"] {{
        background-color: {p.error};
        color: #FFFFFF;
    }}
    QPushButton#linkButton {{
        background: transparent;
        border: none;
        padding: 4px 6px;
        min-height: 0px;
        color: {accent};
        font-size: 12px;
        font-weight: 600;
    }}
    QPushButton#linkButton:hover {{
        background: transparent;
        color: {settings_heading};
    }}
    QToolTip {{
        background-color: {p.surface_high};
        color: {p.text};
        border: 1px solid {p.border};
        padding: 6px;
    }}
    """)


class ThemeManager(QObject):
    """Applies the palette to QApplication and follows the OS in `system` mode."""

    changed = Signal(str)  # resolved palette name: "dark" | "light"

    def __init__(self, app: Any, mode: str = DEFAULT_MODE) -> None:
        super().__init__(app)
        self._app = app
        self._mode = DEFAULT_MODE
        self._system_connected = False
        self.apply(mode)

    @property
    def mode(self) -> str:
        return self._mode

    @property
    def resolved(self) -> str:
        return "dark" if palette_for(self._mode).dark else "light"

    def apply(self, mode: str) -> str:
        """Switch theme (dark/light/system); returns the resolved name."""
        normalized = (mode or DEFAULT_MODE).strip().lower()
        if normalized not in MODES:
            normalized = DEFAULT_MODE
        self._mode = normalized

        self._connect_system(normalized == "system")
        palette = palette_for(normalized)
        self._app.setStyleSheet(build_qss(palette))
        resolved = "dark" if palette.dark else "light"
        self.changed.emit(resolved)
        return resolved

    def _connect_system(self, enabled: bool) -> None:
        hints = QGuiApplication.styleHints()
        if hints is None:
            return
        if enabled and not self._system_connected:
            hints.colorSchemeChanged.connect(self._on_system_scheme)
            self._system_connected = True
        elif not enabled and self._system_connected:
            try:
                hints.colorSchemeChanged.disconnect(self._on_system_scheme)
            except (RuntimeError, TypeError):
                pass
            self._system_connected = False

    def _on_system_scheme(self, *_: Any) -> None:
        if self._mode == "system":
            self.apply("system")
