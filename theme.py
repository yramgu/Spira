"""
# Name:        theme
# Purpose:     application look & feel (palette, stylesheet, icons, layout skin)
#
#
# Author:      Yannish RAMGULAM
#
# Created:     22/11/2026
# Copyright:   (c) Yannish Ramgulam 2024
# Licence:     <your licence>

All colours live in PALETTES (one per theme); set_theme() copies the chosen one into the
module constants (ACCENT, SURFACE…) and the stylesheet is built from them, so changing
ACCENT re-colours the whole application. Pick the theme before any window is built:
it applies at start-up ("theme" in config.json: system, light or dark).

Widgets are styled through dynamic properties rather than inline stylesheets:
    role    = "muted" | "fieldLabel" | "cardTitle" | "appTitle" | "eyebrow" | "title" | "chip" | "accentHint"
    variant = "primary" | "danger"        (QPushButton)
    locked  = True                        (read-only field computed by the app)
    editing = True                        (photo / map card while editing)
    mode    = "view" | "edit"             (description badge)
    status  = "ok" | "edit"               (status bar dot)
After changing one of these at runtime call repolish(widget).
"""

#!usr/bin/env python

import sys
from types import SimpleNamespace

from PyQt5.QtCore import Qt, QByteArray, QEvent, QLoggingCategory, QObject, QRectF
from PyQt5.QtGui import QColor, QFont, QIcon, QPainter, QPalette, QPixmap
from PyQt5.QtSvg import QSvgRenderer
from PyQt5.QtWidgets import (
    QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
    QPushButton, QSizePolicy, QVBoxLayout, QWidget
)
from pyqtgraph import PlotWidget

from i18n import tr

#--------------------------------------------------------------------------------------------
#                                   Colours
#--------------------------------------------------------------------------------------------

# every colour of the interface, per theme; set_theme() copies one palette into the
# module constants below (ACCENT, SURFACE…), which the stylesheets are built from
PALETTES = {
    "light": {
        "ACCENT":          "#B54708",     # amber
        "ACCENT_HOVER":    "#93370D",     # also the "strong accent" text colour on ACCENT_TINT
        "ACCENT_PRESSED":  "#7A2E0E",
        "ACCENT_TINT":     "#F8EDE6",     # 10% accent over white
        "ACCENT_DISABLED": "#E8C7B3",

        "GROUND":          "#F3F5F4",     # window background
        "SURFACE":         "#FFFFFF",     # cards (also the text colour on ACCENT)
        "SURFACE_ALT":     "#F7F9F8",     # table header, hover
        "FIELD_READONLY":  "#F3F5F4",
        "BORDER":          "#E2E8E6",
        "BORDER_SOFT":     "#EEF2F1",
        "BORDER_STRONG":   "#C9D3D1",
        "BORDER_HOVER":    "#AEBBB8",
        "INK":             "#12201F",
        "INK_SOFT":        "#3D4C4A",
        "MUTED":           "#5B6B69",
        "DISABLED_TEXT":   "#9AA8A5",

        "DANGER":          "#B42318",
        "DANGER_BORDER":   "#F1C4BE",
        "DANGER_TINT":     "#FEF3F2",

        "BADGE_EDIT_FG":   "#93370D",
        "BADGE_EDIT_BG":   "#FEF0C7",
        "STATUS_OK":       "#12B76A",
        "STATUS_EDIT":     "#DC6803",

        "PHOTO_BG":        "#0B1414",     # behind the shell photo
        "MAP_OCEAN":       "#D6EAF5",
        "MAP_LAND":        "#E9E4D6",     # warm sand
        "MAP_BORDER":      "#FFFFFF",     # country borders
        "MAP_LABEL":       "#55635F",     # continent names (5.0:1 on land)
        "MAP_OCEAN_LABEL": "#3F6C88",     # ocean names, italic (4.7:1 on ocean)
    },
    "dark": {
        "ACCENT":          "#F38744",     # lighter amber: 6.5:1 on SURFACE, and SURFACE on it
        "ACCENT_HOVER":    "#F9A66C",     # "strong accent" is lighter on a dark background
        "ACCENT_PRESSED":  "#FCC29A",
        "ACCENT_TINT":     "#3A2618",
        "ACCENT_DISABLED": "#6E4A33",

        "GROUND":          "#0F1615",
        "SURFACE":         "#18211F",
        "SURFACE_ALT":     "#1F2A28",
        "FIELD_READONLY":  "#111918",
        "BORDER":          "#2C3836",
        "BORDER_SOFT":     "#232E2C",
        "BORDER_STRONG":   "#3D4B49",
        "BORDER_HOVER":    "#5A6B68",
        "INK":             "#E6EDEB",
        "INK_SOFT":        "#C3CECB",
        "MUTED":           "#93A3A0",
        "DISABLED_TEXT":   "#5E6E6B",

        "DANGER":          "#F97066",
        "DANGER_BORDER":   "#7A2E2A",
        "DANGER_TINT":     "#3A1D1B",

        "BADGE_EDIT_FG":   "#FEC84B",
        "BADGE_EDIT_BG":   "#4A3410",
        "STATUS_OK":       "#32D583",
        "STATUS_EDIT":     "#FDB022",

        "PHOTO_BG":        "#070D0D",
        "MAP_OCEAN":       "#14283A",
        "MAP_LAND":        "#2F2D27",
        "MAP_BORDER":      "#4A463D",
        "MAP_LABEL":       "#A9B4AF",
        "MAP_OCEAN_LABEL": "#7FA9C6",
    },
}
THEMES = ("system", "light", "dark")     # choices of Paramètres > Thème ("theme" in config.json)
DEFAULT_THEME = "system"

# printed sheets and catalogues are always on white paper, whatever the screen theme
PAPER = SimpleNamespace(**PALETTES["light"])

_current = "light"
globals().update(PALETTES["light"])      # light until set_theme() is called

FONT_FAMILY     = "Segoe UI"
FONT_SIZE       = 10.5   # 14 px, as in the mockup
CHECK_NAME_HEIGHT = 22     # "Vérifier le nom" button on the Espèce label line

#--------------------------------------------------------------------------------------------
#                                   Icons (stroke SVG, recoloured at runtime)
#--------------------------------------------------------------------------------------------

_SVG = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round">{body}</svg>'

ICONS = {
    "shell":    '<path d="M12 21c-4.4 0-8-3.6-8-8 0-3.3 2.7-6 6-6 2.5 0 4.5 2 4.5 4.5 0 1.9-1.6 3.5-3.5 3.5-1.4 0-2.5-1.1-2.5-2.5"/><path d="M12 21c4.4 0 8-3.6 8-8 0-5-4-9-9-9"/>',
    "search":   '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
    "plus":     '<path d="M12 5v14"/><path d="M5 12h14"/>',
    "edit":     '<path d="M4 20h4L19 9l-4-4L4 16v4Z"/>',
    "trash":    '<path d="M4 7h16"/><path d="M10 11v6"/><path d="M14 11v6"/><path d="M6 7l1 13h10l1-13"/><path d="M9 7V4h6v3"/>',
    "download": '<path d="M12 3v12"/><path d="m7 10 5 5 5-5"/><path d="M5 21h14"/>',
    "upload":   '<path d="M12 16V4"/><path d="m7 9 5-5 5 5"/><path d="M5 20h14"/>',
    "check":    '<path d="m5 12 5 5 9-10"/>',
    "close":    '<path d="M6 6l12 12"/><path d="M18 6 6 18"/>',
    "prev":     '<path d="m15 5-7 7 7 7"/>',
    "next":     '<path d="m9 5 7 7-7 7"/>',
    "print":    '<path d="M7 9V3h10v6"/><rect x="3" y="9" width="18" height="8" rx="2"/><path d="M7 14h10v7H7z"/>',
    "undo":     '<path d="M9 14 4 9l5-5"/><path d="M4 9h10a6 6 0 0 1 0 12h-3"/>',
    "chart":    '<path d="M4 20h16"/><path d="M7 16V10"/><path d="M12 16V5"/><path d="M17 16v-4"/>',
    "table":    '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 10h18"/><path d="M9 10v10"/>',
    "restore":  '<path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5"/><path d="M12 7v5l3 2"/>',
    "folder":   '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z"/>',
    "book":     '<path d="M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2Z"/><path d="M4 19V5"/><path d="M8 7h7"/>',
    "filter":   '<path d="M4 5h16l-6 8v5l-4 2v-7Z"/>',
    "zone":     '<path d="M4 8V4h4"/><path d="M16 4h4v4"/><path d="M20 16v4h-4"/><path d="M8 20H4v-4"/><path d="M11 4h2"/><path d="M11 20h2"/><path d="M4 11v2"/><path d="M20 11v2"/>',
    "verify":   '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/><path d="m8 11 2 2 4-4"/>',
    "help":     '<circle cx="12" cy="12" r="9"/><path d="M9.5 9.5a2.5 2.5 0 0 1 4.8 1c0 1.7-2.3 2.2-2.3 3.5"/><path d="M12 17.2v.3"/>',
    "theme":    '<circle cx="12" cy="12" r="9"/><path d="M12 3a9 9 0 0 0 0 18Z" fill="{color}"/>',
    "language": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18"/><path d="M12 3c2.5 2.5 3.8 5.5 3.8 9s-1.3 6.5-3.8 9c-2.5-2.5-3.8-5.5-3.8-9S9.5 5.5 12 3Z"/>',
    "currency": '<ellipse cx="12" cy="6" rx="7" ry="3"/><path d="M5 6v6c0 1.7 3.1 3 7 3s7-1.3 7-3V6"/><path d="M5 12v6c0 1.7 3.1 3 7 3s7-1.3 7-3v-6"/>',
}


def svg_pixmap(name, color, size=16, width=2.0):
    """
    Render one of ICONS at the given colour and size (HiDPI aware)
    """
    svg = _SVG.format(color=color, width=width, body=ICONS[name].replace("{color}", color)).encode("utf-8")
    renderer = QSvgRenderer(QByteArray(svg))
    ratio = 2.0
    pixmap = QPixmap(int(size * ratio), int(size * ratio))
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    renderer.render(painter, QRectF(0, 0, size * ratio, size * ratio))
    painter.end()
    pixmap.setDevicePixelRatio(ratio)
    return pixmap


def svg_icon(name, color, size=16, width=2.0):
    """
    QIcon version of svg_pixmap (with a dimmed disabled state)
    """
    icon = QIcon(svg_pixmap(name, color, size, width))
    icon.addPixmap(svg_pixmap(name, DISABLED_TEXT, size, width), QIcon.Disabled)
    return icon


def repolish(widget):
    """
    Re-apply the stylesheet after a dynamic property changed
    """
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)
    widget.update()


def track_empty(widget):
    """
    Keep the "empty" property of a QLineEdit / QTextEdit up to date, for the stylesheet:
    the example shown in an empty field (its placeholder) is written in italic
    """
    def update():
        empty = not (widget.toPlainText() if hasattr(widget, "toPlainText") else widget.text())
        if widget.property("empty") != empty:
            widget.setProperty("empty", empty)
            repolish(widget)
    widget.textChanged.connect(update)
    update()

#--------------------------------------------------------------------------------------------
#                                   Theme choice
#--------------------------------------------------------------------------------------------

def system_prefers_dark():
    """
    True when the operating system is set to dark mode for applications
    (Windows: Settings > Personalisation > Colours > "Choose your app mode")
    """
    if sys.platform == "win32":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
                return winreg.QueryValueEx(key, "AppsUseLightTheme")[0] == 0
        except OSError:
            return False
    # elsewhere: the platform palette, as long as ours has not replaced it yet
    from PyQt5.QtWidgets import QApplication
    app = QApplication.instance()
    if app is None or hasattr(app, "_title_bar_filter"):
        return False
    return app.palette().color(QPalette.Window).lightness() < 128


def resolve_theme(name):
    """
    "system", "light" or "dark" (anything else counts as system) -> "light" or "dark"
    """
    if name in PALETTES:
        return name
    return "dark" if system_prefers_dark() else "light"


def set_theme(name):
    """
    Use a theme for the colour constants of this module. Call it before any window or
    dialog is built (they read the constants when they are created).
    """
    global _current
    _current = resolve_theme(name)
    globals().update(PALETTES[_current])
    return _current


def current_theme():
    """
    "light" or "dark": the theme in use
    """
    return _current


def is_dark():
    return _current == "dark"

#--------------------------------------------------------------------------------------------
#                                   Stylesheet
#--------------------------------------------------------------------------------------------

def stylesheet():
    """
    Application stylesheet, in the colours of the current theme
    """
    return f"""
QWidget {{
    color: {INK};
    font-family: "{FONT_FAMILY}";
    font-size: {FONT_SIZE}pt;
}}
QMainWindow, QWidget#centralwidget {{ background: {GROUND}; }}
QToolTip {{ background: {INK}; color: {SURFACE}; border: none; padding: 6px 8px; border-radius: 6px; }}

/* ---------- header ---------- */
QWidget#appHeader {{ background: {SURFACE}; border-bottom: 1px solid {BORDER}; }}
QLabel#appLogo {{ background: {ACCENT}; border-radius: 10px; }}
QMenuBar {{ background: transparent; border: none; }}
QMenuBar::item {{ padding: 6px 10px; border-radius: 6px; color: {INK_SOFT}; background: transparent; }}
QMenuBar::item:selected, QMenuBar::item:pressed {{ background: {GROUND}; color: {INK}; }}
QMenu {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 8px; padding: 4px; }}
QMenu::item {{ padding: 7px 18px; border-radius: 6px; }}
QMenu::item:selected {{ background: {ACCENT_TINT}; color: {ACCENT}; }}

/* ---------- cards ---------- */
QGroupBox#groupBox, QGroupBox#groupBox_2, QFrame#frame, QFrame#frame_2 {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 14px;
    margin-top: 0px;
}}
QFrame#frame[editing="true"], QFrame#frame_2[editing="true"] {{ border: 2px dashed {ACCENT}; }}
QFrame#separator {{ background: {BORDER_SOFT}; border: none; max-height: 1px; min-height: 1px; }}

/* ---------- labels ---------- */
QLabel {{ background: transparent; }}
QLabel[role="muted"] {{ color: {MUTED}; }}
QLabel[role="strong"] {{ font-weight: 600; }}
QLabel[role="appTitle"] {{ font-size: 13pt; font-weight: 700; }}
QLabel[role="cardTitle"] {{ font-size: 12pt; font-weight: 600; }}
QLabel[role="fieldLabel"] {{ color: {MUTED}; font-size: 9pt; }}
QLabel[role="eyebrow"] {{ color: {ACCENT}; font-size: 9pt; font-weight: 600; }}
QLabel[role="title"] {{ font-size: 21pt; font-weight: 600; font-style: italic; }}
QLabel[role="titleLong"] {{ font-size: 15pt; font-weight: 600; font-style: italic; }}
QLabel[role="titleEmpty"] {{ font-size: 21pt; font-weight: 600; color: {DISABLED_TEXT}; }}
QLabel[role="accentHint"] {{ color: {ACCENT}; font-size: 9pt; font-weight: 600; }}
QLabel[role="chip"] {{
    color: {ACCENT}; background: {ACCENT_TINT};
    border-radius: 10px; padding: 2px 10px; font-size: 9pt; font-weight: 600;
}}
QLabel#badge {{ border-radius: 11px; padding: 3px 12px; font-size: 9pt; font-weight: 600; }}
QLabel#badge[mode="view"] {{ color: {INK_SOFT}; background: {BORDER_SOFT}; }}
QLabel#badge[mode="edit"] {{ color: {BADGE_EDIT_FG}; background: {BADGE_EDIT_BG}; }}

/* ---------- inputs ---------- */
QLineEdit, QTextEdit {{
    background: {SURFACE};
    border: 1px solid {BORDER_STRONG};
    border-radius: 8px;
    padding: 7px 10px;
    selection-background-color: {ACCENT};
    selection-color: {SURFACE};
}}
QLineEdit {{ min-height: 22px; }}
QLineEdit:hover, QTextEdit:hover {{ border-color: {BORDER_HOVER}; }}
QLineEdit:focus, QTextEdit:focus {{ border: 1px solid {ACCENT}; }}
QLineEdit[readOnly="true"], QTextEdit[readOnly="true"] {{
    background: {FIELD_READONLY};
    border: 1px solid transparent;
}}
QLineEdit[locked="true"] {{ border: 1px dashed {BORDER_STRONG}; color: {MUTED}; }}
QLineEdit[empty="true"], QTextEdit[empty="true"] {{ font-style: italic; }}

/* ---------- buttons ---------- */
QPushButton {{
    background: {SURFACE};
    border: 1px solid {BORDER_STRONG};
    border-radius: 8px;
    padding: 0px 14px;
    min-height: 40px;
}}
QPushButton:hover {{ background: {SURFACE_ALT}; border-color: {BORDER_HOVER}; }}
QPushButton:pressed {{ background: {BORDER_SOFT}; }}
QPushButton:disabled {{ color: {DISABLED_TEXT}; background: {SURFACE_ALT}; border-color: {BORDER}; }}
QPushButton[variant="primary"] {{ background: {ACCENT}; border-color: {ACCENT}; color: {SURFACE}; font-weight: 600; }}
QPushButton[variant="primary"]:hover {{ background: {ACCENT_HOVER}; border-color: {ACCENT_HOVER}; }}
QPushButton[variant="primary"]:pressed {{ background: {ACCENT_PRESSED}; border-color: {ACCENT_PRESSED}; }}
QPushButton[variant="primary"]:disabled {{ background: {ACCENT_DISABLED}; border-color: {ACCENT_DISABLED}; color: {SURFACE}; }}
QPushButton[variant="danger"] {{ color: {DANGER}; border-color: {DANGER_BORDER}; }}
QPushButton[variant="danger"]:hover {{ background: {DANGER_TINT}; border-color: {DANGER}; }}
QPushButton[variant="danger"]:disabled {{ color: {DISABLED_TEXT}; background: {SURFACE_ALT}; border-color: {BORDER}; }}
QPushButton#btn_new_entry, QPushButton#btn_editer, QPushButton#btn_delete_entry {{ padding: 0px 6px; }}
QLabel#photoEmpty {{ color: #9FB0AD; font-size: 11pt; }}

/* ---------- drop-down lists ---------- */
QComboBox {{
    background: {SURFACE}; border: 1px solid {BORDER_STRONG}; border-radius: 8px;
    padding: 7px 10px; min-height: 22px;
}}
QComboBox:hover {{ border-color: {BORDER_HOVER}; }}
QComboBox:focus {{ border-color: {ACCENT}; }}
QComboBox::drop-down {{ border: none; width: 26px; }}
QComboBox QAbstractItemView {{
    background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 8px; padding: 4px;
    selection-background-color: {ACCENT_TINT}; selection-color: {ACCENT}; outline: 0;
}}

/* ---------- advanced search banner (collection card) ---------- */
QFrame#searchBanner {{ background: {ACCENT_TINT}; border-radius: 8px; }}
QLabel#searchBannerText {{ color: {ACCENT_HOVER}; font-size: 9pt; }}
QPushButton#btn_clear_search {{ min-height: 26px; padding: 0px 10px; border-radius: 6px; font-size: 9pt;
                                color: {ACCENT_HOVER}; border-color: {ACCENT}; background: {SURFACE}; }}
QPushButton#btn_undo {{ min-height: 24px; padding: 0px 10px; border-radius: 6px; color: {ACCENT};
                        border-color: {ACCENT}; background: {ACCENT_TINT}; font-weight: 600; font-size: 9pt; }}
QPushButton#btn_undo:hover {{ background: {SURFACE}; }}
QPushButton#btn_check_name {{ min-height: {CHECK_NAME_HEIGHT}px; max-height: {CHECK_NAME_HEIGHT}px; padding: 0px 8px;
                               border-radius: 6px; font-size: 8.5pt; color: {ACCENT_HOVER}; border-color: {ACCENT}; }}
QPushButton#btn_check_name:hover {{ background: {ACCENT_TINT}; }}
QPushButton#btn_check_name:disabled {{ color: {MUTED}; border-color: {BORDER}; background: {SURFACE_ALT}; }}
QPushButton#btn_map_zone, QPushButton#btn_photo2 {{ min-height: 26px; padding: 0px 10px; border-radius: 6px; font-size: 9pt; }}
QPushButton#btn_map_zone:checked {{ color: {ACCENT_HOVER}; border-color: {ACCENT}; background: {ACCENT_TINT}; font-weight: 600; }}

/* ---------- table ---------- */
QTableWidget {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 10px;
    gridline-color: transparent;
    outline: 0;
    selection-background-color: {ACCENT_TINT};
    selection-color: {ACCENT};
}}
QTableWidget::item {{ padding: 0px 10px; border-bottom: 1px solid {BORDER_SOFT}; }}
QTableWidget::item:hover {{ background: {SURFACE_ALT}; }}
QTableWidget::item:selected {{ background: {ACCENT_TINT}; color: {ACCENT}; }}
QHeaderView {{ background: transparent; }}
QHeaderView::section {{
    background: {SURFACE_ALT};
    color: {MUTED};
    border: none;
    border-bottom: 1px solid {BORDER};
    padding: 8px 10px;
    font-size: 8pt;
    font-weight: 600;
}}
QHeaderView::section:first {{ border-top-left-radius: 10px; }}
QHeaderView::section:last {{ border-top-right-radius: 10px; }}

/* ---------- scrollbars ---------- */
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {BORDER_STRONG}; border-radius: 3px; min-height: 30px; }}
QScrollBar::handle:horizontal {{ background: {BORDER_STRONG}; border-radius: 3px; min-width: 30px; }}
QScrollBar::handle:hover {{ background: {BORDER_HOVER}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0px; height: 0px; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}

/* ---------- status bar ---------- */
QStatusBar {{ background: {SURFACE}; border-top: 1px solid {BORDER}; }}
QStatusBar::item {{ border: none; }}
QStatusBar QLabel {{ color: {MUTED}; font-size: 9pt; }}
QLabel#statusDot {{ border-radius: 4px; min-width: 8px; max-width: 8px; min-height: 8px; max-height: 8px; }}
QLabel#statusDot[status="ok"] {{ background: {STATUS_OK}; }}
QLabel#statusDot[status="edit"] {{ background: {STATUS_EDIT}; }}

/* ---------- dialogs ---------- */
QMessageBox {{ background: {SURFACE}; }}
QMessageBox QPushButton {{ min-width: 84px; }}
"""


def apply_app_theme(app):
    """
    Application-wide style: Fusion + palette (for native dialogs) + stylesheet
    """
    # some photos carry a damaged colour profile: Qt ignores it and shows the photo normally,
    # but prints "qt.gui.icc: fromIccProfile: failed minimal tag size sanity" - not useful
    QLoggingCategory.setFilterRules("qt.gui.icc=false")
    app.setStyle("Fusion")
    font = QFont(FONT_FAMILY)
    font.setPointSizeF(FONT_SIZE)
    app.setFont(font)
    palette = QPalette()
    palette.setColor(QPalette.Window, QColor(GROUND))
    palette.setColor(QPalette.WindowText, QColor(INK))
    palette.setColor(QPalette.Base, QColor(SURFACE))
    palette.setColor(QPalette.AlternateBase, QColor(SURFACE_ALT))
    palette.setColor(QPalette.Text, QColor(INK))
    palette.setColor(QPalette.Button, QColor(SURFACE))
    palette.setColor(QPalette.ButtonText, QColor(INK))
    palette.setColor(QPalette.Highlight, QColor(ACCENT))
    palette.setColor(QPalette.HighlightedText, QColor(SURFACE))
    palette.setColor(QPalette.ToolTipBase, QColor(INK))
    palette.setColor(QPalette.ToolTipText, QColor(SURFACE))
    palette.setColor(QPalette.PlaceholderText, QColor(DISABLED_TEXT))
    palette.setColor(QPalette.Link, QColor(ACCENT))
    palette.setColor(QPalette.Light, QColor(SURFACE_ALT))
    palette.setColor(QPalette.Midlight, QColor(BORDER_SOFT))
    palette.setColor(QPalette.Mid, QColor(BORDER_STRONG))
    palette.setColor(QPalette.Dark, QColor(BORDER_STRONG))
    palette.setColor(QPalette.Shadow, QColor(GROUND))
    palette.setColor(QPalette.Disabled, QPalette.Text, QColor(DISABLED_TEXT))
    palette.setColor(QPalette.Disabled, QPalette.WindowText, QColor(DISABLED_TEXT))
    palette.setColor(QPalette.Disabled, QPalette.ButtonText, QColor(DISABLED_TEXT))
    app.setPalette(palette)
    app.setStyleSheet(stylesheet())
    # Windows draws the title bars: dark ones in the dark theme
    if sys.platform == "win32" and not hasattr(app, "_title_bar_filter"):
        app._title_bar_filter = _TitleBarFilter(app)
        app.installEventFilter(app._title_bar_filter)


class _TitleBarFilter(QObject):
    """
    Gives every window (main window, dialogs, message boxes) a title bar matching the theme
    """
    def eventFilter(self, obj, event):
        if event.type() == QEvent.Show and isinstance(obj, QWidget) and obj.isWindow():
            _set_dark_title_bar(obj, is_dark())
        return False


def _set_dark_title_bar(window, dark):
    """
    Windows 10 (20H1+) and 11: dark or light title bar for one window; ignored elsewhere
    """
    try:
        import ctypes
        value = ctypes.c_int(1 if dark else 0)
        hwnd = int(window.winId())
        for attribute in (20, 19):      # DWMWA_USE_IMMERSIVE_DARK_MODE (19 before Windows 10 20H1)
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attribute, ctypes.byref(value),
                                                          ctypes.sizeof(value)) == 0:
                break
    except (AttributeError, OSError, ValueError):
        pass

#--------------------------------------------------------------------------------------------
#                                   Layout skin
#--------------------------------------------------------------------------------------------

QWIDGETSIZE_MAX = 16777215


def _label(text="", role=None, name=None):
    label = QLabel(text)
    if role:
        label.setProperty("role", role)
    if name:
        label.setObjectName(name)
    return label


def _set_role(widget, role):
    widget.setProperty("role", role)
    return widget


def _replace_layout(widget, new_layout):
    """
    Swap the layout of a widget created by Qt Designer. Child widgets are kept
    (they belong to the widget, not to the layout).
    """
    old = widget.layout()
    if old is not None:
        QWidget().setLayout(old)    # throw-away parent deletes the old layout
    widget.setLayout(new_layout)


def _unlimit(widget):
    widget.setMaximumSize(QWIDGETSIZE_MAX, QWIDGETSIZE_MAX)


def _field(label, field):
    box = QVBoxLayout()
    box.setSpacing(6)
    box.setContentsMargins(0, 0, 0, 0)
    box.addWidget(_set_role(label, "fieldLabel"))
    box.addWidget(field)
    return box


def _button(button, text, icon=None, variant=None):
    button.setText(text)
    _unlimit(button)
    button.setMinimumSize(0, 40)
    button.setLayoutDirection(Qt.LeftToRight)
    button.setCursor(Qt.PointingHandCursor)
    if variant:
        button.setProperty("variant", variant)
    if icon:
        color = SURFACE if variant == "primary" else (DANGER if variant == "danger" else INK)
        button.setIcon(svg_icon(icon, color))
    return button


def apply_window_skin(w):
    """
    Re-arrange the Designer widgets of the main window into the modern layout.
    Creates on `w`: header widgets, lbl_eyebrow, lbl_title, lbl_variant_hint, badge,
    lbl_footer_hint, btn_cancel_edit, lbl_photo_hint, lbl_map_hint, status_dot, status_text.
    """
    #
    # header: logo, title, menu, stats, backup (replaces the "Database Info" box)
    #
    header = QWidget()
    header.setObjectName("appHeader")
    header.setAttribute(Qt.WA_StyledBackground, True)
    hbox = QHBoxLayout(header)
    hbox.setContentsMargins(24, 10, 24, 10)
    hbox.setSpacing(10)

    logo = QLabel()
    logo.setObjectName("appLogo")
    logo.setFixedSize(36, 36)
    logo.setAlignment(Qt.AlignCenter)
    logo.setPixmap(svg_pixmap("shell", SURFACE, 20, 1.8))
    hbox.addWidget(logo)
    hbox.addWidget(_label("Spira", "appTitle"))
    hbox.addWidget(_label(f"v{w.VERSION_MAJOR}.{w.VERSION_MINOR}", "muted"))
    hbox.addSpacing(8)

    # move the menu bar into the header (detach it from QMainWindow first so it is not deleted)
    w.layout().setMenuBar(None)
    w.menuFile.setTitle(tr("Fichier"))
    w.menuAbout.setTitle(tr("À propos"))
    w.actionBackup_Database.setText(tr("Sauvegarder la base…"))
    w.actionAbout.setText(tr("À propos de Spira"))
    hbox.addWidget(w.menubar)
    hbox.addStretch(1)

    for widget in (w.lbl_num_entries, w.lbl_version, w.lbl_maj):
        _set_role(widget, "strong")

    def figure(*widgets):
        # one header figure (value + caption); hidden by Window.fit_header when there is no room
        group = QWidget()
        group.setMinimumWidth(1)        # never holds the window wider: it is hidden instead
        box = QHBoxLayout(group)
        box.setContentsMargins(0, 0, 14, 0)
        box.setSpacing(10)
        for widget in widgets:
            box.addWidget(widget)
        hbox.addWidget(group)
        return group
    w.header_entries = figure(w.lbl_num_entries, _label(tr("entrées"), "muted"))
    w.header_version = figure(_label(tr("Base v"), "muted"), w.lbl_version)
    w.header_update = figure(_label(tr("Mise à jour"), "muted"), w.lbl_maj)
    w.btn_backup = _button(QPushButton(), tr("Sauvegarder la base"), "download")
    w.btn_backup.setObjectName("btn_backup")
    hbox.addWidget(w.btn_backup)
    w.btn_help = _button(QPushButton(), tr("Aide"), "help", "primary")
    w.btn_help.setObjectName("btn_help")
    w.btn_help.setToolTip(tr("Ouvrir le manuel d'utilisation (touche F1)"))
    hbox.addWidget(w.btn_help)
    w.setMenuWidget(header)
    w.app_header = header

    w.gridLayout.removeWidget(w.groupBox_3)
    w.groupBox_3.hide()

    #
    # main grid: collection | description | photo + map
    #
    grid = w.gridLayout
    grid.setContentsMargins(24, 20, 24, 20)
    grid.setHorizontalSpacing(20)
    grid.setVerticalSpacing(20)
    grid.removeWidget(w.groupBox)
    grid.addWidget(w.groupBox, 0, 0, 3, 1)
    grid.setColumnStretch(0, 0)
    grid.setColumnStretch(1, 1)
    grid.setColumnStretch(2, 1)
    grid.setRowStretch(0, 3)
    grid.setRowStretch(1, 0)
    grid.setRowStretch(2, 2)

    #
    # collection card
    #
    w.groupBox.setTitle("")
    w.groupBox.setMinimumWidth(420)
    w.groupBox.setMaximumWidth(420)
    left = QVBoxLayout()
    left.setContentsMargins(20, 20, 20, 20)
    left.setSpacing(12)
    top = QHBoxLayout()
    top.addWidget(_label(tr("Collection"), "cardTitle"))
    top.addStretch(1)
    _set_role(w.lbl_search_results, "chip")
    top.addWidget(w.lbl_search_results)
    left.addLayout(top)
    w.label_15.hide()

    # field labels of the Designer file, in the interface language
    for label, text in ((w.label, "Famille"), (w.label_2, "Espèce"), (w.label_3, "Famille"), (w.label_4, "Espèce"),
                        (w.label_5, "Variante"), (w.label_6, "Auteur"), (w.label_7, "Localité"),
                        (w.label_16, "Stockage"), (w.label_8, "Taille"), (w.label_9, "Valeur estimée"),
                        (w.label_10, "Prix acheté"), (w.label_11, "Commentaire")):
        label.setText(tr(text))

    for label, edit, placeholder in ((w.label, w.search_famille, "Rechercher une famille…"),
                                     (w.label_2, w.search_espece, "Rechercher une espèce…")):
        _unlimit(edit)
        edit.setMinimumHeight(0)
        edit.setPlaceholderText(tr(placeholder))
        edit.setClearButtonEnabled(True)
        edit.addAction(svg_icon("search", MUTED), QLineEdit.LeadingPosition)
        left.addLayout(_field(label, edit))

    # shown while an advanced search filters the list, so it is never forgotten
    w.search_banner = QFrame()
    w.search_banner.setObjectName("searchBanner")
    banner = QHBoxLayout(w.search_banner)
    banner.setContentsMargins(10, 6, 6, 6)
    banner.setSpacing(8)
    banner_icon = QLabel()
    banner_icon.setPixmap(svg_pixmap("filter", ACCENT_HOVER, 14))
    banner.addWidget(banner_icon, 0, Qt.AlignTop)
    w.search_banner_text = _label("", name="searchBannerText")
    w.search_banner_text.setWordWrap(True)
    banner.addWidget(w.search_banner_text, 1)
    w.btn_clear_search = QPushButton(tr("Effacer"))
    w.btn_clear_search.setObjectName("btn_clear_search")
    w.btn_clear_search.setCursor(Qt.PointingHandCursor)
    banner.addWidget(w.btn_clear_search, 0, Qt.AlignVCenter)
    w.search_banner.hide()
    left.addWidget(w.search_banner)

    table = w.table
    _unlimit(table)
    table.setMinimumSize(0, 220)
    table.setShowGrid(False)
    table.setWordWrap(False)
    table.verticalHeader().setVisible(False)
    table.verticalHeader().setDefaultSectionSize(44)
    table.horizontalHeader().setHighlightSections(False)
    table.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
    table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
    table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
    table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Fixed)
    table.horizontalHeader().resizeSection(2, 64)
    for col, text in enumerate(("FAMILLE", "ESPÈCE", "VAR.")):
        table.horizontalHeaderItem(col).setText(tr(text))
    left.addWidget(table, 1)

    buttons = QGridLayout()
    buttons.setHorizontalSpacing(8)
    buttons.addWidget(_button(w.btn_new_entry, tr("Nouvelle"), "plus", "primary"), 0, 0)
    buttons.addWidget(_button(w.btn_editer, tr("Modifier"), "edit"), 0, 1)
    buttons.addWidget(_button(w.btn_delete_entry, tr("Supprimer"), "trash", "danger"), 0, 2)
    left.addLayout(buttons)
    _replace_layout(w.groupBox, left)

    #
    # description card
    #
    w.groupBox_2.setTitle("")
    w.groupBox_2.setMinimumWidth(460)
    w.groupBox_2.setMaximumWidth(640)
    desc = QVBoxLayout()
    desc.setContentsMargins(24, 22, 24, 20)
    desc.setSpacing(18)

    head = QHBoxLayout()
    names = QVBoxLayout()
    names.setSpacing(2)
    w.lbl_eyebrow = _label("", "eyebrow")
    eyebrow_font = w.lbl_eyebrow.font()
    eyebrow_font.setLetterSpacing(QFont.AbsoluteSpacing, 1.2)
    w.lbl_eyebrow.setFont(eyebrow_font)
    names.addWidget(w.lbl_eyebrow)
    title_row = QHBoxLayout()
    title_row.setSpacing(10)
    w.lbl_title = _label("", "title")
    # one line only: a wrapped title squeezed the fields below (long names are shrunk/elided instead)
    w.lbl_title.setMinimumWidth(1)      # natural width, but allowed to shrink (text is elided to fit)
    w.lbl_variant_hint = _label("", "muted")
    title_row.addWidget(w.lbl_title)
    title_row.addWidget(w.lbl_variant_hint, 0, Qt.AlignBottom)
    title_row.addStretch(1)
    names.addLayout(title_row)
    head.addLayout(names, 1)
    w.badge = _label(tr("Lecture"), name="badge")
    w.badge.setProperty("mode", "view")
    head.addWidget(w.badge, 0, Qt.AlignTop)
    desc.addLayout(head)

    fields = QGridLayout()
    fields.setHorizontalSpacing(16)
    fields.setVerticalSpacing(14)
    for widget in (w.desc_famille, w.desc_espece, w.desc_variante, w.desc_auteur, w.desc_stockage,
                   w.desc_taille, w.desc_est_price, w.desc_real_price):
        _unlimit(widget)
        widget.setMinimumSize(0, 0)
    for widget in (w.desc_localite, w.desc_comment):
        _unlimit(widget)
    w.desc_localite.setFixedHeight(84)
    w.desc_comment.setMinimumHeight(84)     # grows to fill the card's spare height (row stretch below)
    w.desc_variante.setProperty("locked", True)
    w.desc_variante.setToolTip(tr("Numéro de variante calculé automatiquement"))
    # "Vérifier le nom" (WoRMS) on the Espèce label line, shown while editing; both label
    # lines of that row keep the button height so the fields never move
    w.btn_check_name = QPushButton(tr("Vérifier le nom"))
    w.btn_check_name.setObjectName("btn_check_name")
    w.btn_check_name.setIcon(svg_icon("verify", ACCENT_HOVER, 13))
    w.btn_check_name.setCursor(Qt.PointingHandCursor)
    w.btn_check_name.setToolTip(tr("Comparer la famille, l'espèce et l'auteur avec WoRMS,\n"
                                   "le registre mondial des espèces marines (connexion internet nécessaire)"))
    for label in (w.label_3, w.label_4):
        label.setMinimumHeight(CHECK_NAME_HEIGHT + 2)       # + the button border
    espece_label = QHBoxLayout()
    espece_label.setContentsMargins(0, 0, 0, 0)
    espece_label.addWidget(_set_role(w.label_4, "fieldLabel"))
    espece_label.addStretch(1)
    espece_label.addWidget(w.btn_check_name)
    espece_cell = QVBoxLayout()
    espece_cell.setSpacing(6)
    espece_cell.addLayout(espece_label)
    espece_cell.addWidget(w.desc_espece)
    fields.addLayout(_field(w.label_3,  w.desc_famille),    0, 0)
    fields.addLayout(espece_cell,                           0, 1)
    fields.addLayout(_field(w.label_5,  w.desc_variante),   1, 0)
    fields.addLayout(_field(w.label_6,  w.desc_auteur),     1, 1)
    fields.addLayout(_field(w.label_7,  w.desc_localite),   2, 0, 1, 2)
    fields.addLayout(_field(w.label_11, w.desc_comment),    3, 0, 1, 2)
    fields.addLayout(_field(w.label_16, w.desc_stockage),   4, 0)
    fields.addLayout(_field(w.label_8,  w.desc_taille),     4, 1)
    fields.addLayout(_field(w.label_9,  w.desc_est_price),  5, 0)
    fields.addLayout(_field(w.label_10, w.desc_real_price), 5, 1)
    fields.setRowStretch(3, 1)              # the Commentaire row takes the spare height
    desc.addLayout(fields, 1)

    separator = QFrame()
    separator.setObjectName("separator")
    desc.addWidget(separator)
    footer = QHBoxLayout()
    footer.setSpacing(8)
    w.lbl_footer_hint = _label("", "muted")
    w.lbl_footer_hint.setWordWrap(True)
    footer.addWidget(w.lbl_footer_hint, 1)
    w.btn_print = _button(QPushButton(), tr("Imprimer"), "print")
    w.btn_print.setObjectName("btn_print")
    w.btn_print.setToolTip(tr("Imprimer la fiche de ce coquillage (ou l'enregistrer en PDF)"))
    footer.addWidget(w.btn_print)
    w.btn_cancel_edit = _button(QPushButton(), tr("Annuler"))
    w.btn_cancel_edit.setObjectName("btn_cancel_edit")
    footer.addWidget(w.btn_cancel_edit)
    footer.addWidget(_button(w.btn_save, tr("Enregistrer"), "check", "primary"))
    desc.addLayout(footer)
    _replace_layout(w.groupBox_2, desc)

    #
    # photo and map cards
    #
    for frame, plot, title, hint_name in ((w.frame, w.plt_image, "Photo", "lbl_photo_hint"),
                                          (w.frame_2, w.plt_map, "Localisation", "lbl_map_hint")):
        frame.setFrameShape(QFrame.NoFrame)
        _unlimit(frame)
        box = QVBoxLayout()
        box.setContentsMargins(16, 14, 16, 16)
        box.setSpacing(10)
        row = QHBoxLayout()
        row.addWidget(_label(tr(title), "cardTitle"))
        row.addStretch(1)
        hint = _label("", "accentHint" if hint_name == "lbl_photo_hint" else "muted")
        setattr(w, hint_name, hint)
        row.addWidget(hint)
        if frame is w.frame_2:
            w.btn_map_zone = QPushButton(tr("Zone"))
            w.btn_map_zone.setObjectName("btn_map_zone")
            w.btn_map_zone.setIcon(svg_icon("zone", INK, 14))
            w.btn_map_zone.setCheckable(True)
            w.btn_map_zone.setCursor(Qt.PointingHandCursor)
            w.btn_map_zone.setToolTip(tr("Tracer un rectangle sur la carte pour afficher\n"
                                         "les coquillages trouvés dans cette zone"))
            row.addSpacing(6)
            row.addWidget(w.btn_map_zone)
        else:
            # adds / removes the second photo while editing (keeps its room when hidden,
            # so the header does not change height)
            w.btn_photo2 = QPushButton(tr("2e photo"))
            w.btn_photo2.setObjectName("btn_photo2")
            w.btn_photo2.setCursor(Qt.PointingHandCursor)
            policy = w.btn_photo2.sizePolicy()
            policy.setRetainSizeWhenHidden(True)
            w.btn_photo2.setSizePolicy(policy)
            row.addSpacing(6)
            row.addWidget(w.btn_photo2)
        box.addLayout(row)
        plot.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        stack = QGridLayout()     # plot + centred placeholder text on top of it
        stack.setContentsMargins(0, 0, 0, 0)
        plots = QHBoxLayout()     # photo card: second photo beside the first (split view)
        plots.setContentsMargins(0, 0, 0, 0)
        plots.setSpacing(8)
        plots.addWidget(plot, 1)
        stack.addLayout(plots, 0, 0)
        box.addLayout(stack, 1)
        _replace_layout(frame, box)
        if frame is w.frame:
            w.lbl_photo_empty = _label("", name="photoEmpty")
            w.lbl_photo_empty.setAlignment(Qt.AlignCenter)
            w.lbl_photo_empty.setAttribute(Qt.WA_TransparentForMouseEvents)   # clicks reach the plot
            stack.addWidget(w.lbl_photo_empty, 0, 0)
            # second photo, beside the first one (split view); hidden while there is none
            w.plt_image2 = PlotWidget(frame)
            w.plt_image2.setObjectName("plt_image2")
            w.plt_image2.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
            w.plt_image2.setCursor(Qt.PointingHandCursor)
            w.plt_image2.hide()                 # hidden: takes no room, the first photo gets it all
            plots.addWidget(w.plt_image2, 1)
    w.lbl_photo_hint.setText(tr("Cliquez pour remplacer"))
    w.plt_map.setToolTip(tr("Glissez pour zoomer · double-cliquez pour revoir toute la carte"))
    w.plt_image.setCursor(Qt.PointingHandCursor)

    #
    # status bar
    #
    w.status_dot = QLabel()
    w.status_dot.setObjectName("statusDot")
    w.status_dot.setProperty("status", "ok")
    w.status_text = QLabel("")
    w.statusbar.setContentsMargins(16, 0, 16, 0)
    w.statusbar.setSizeGripEnabled(False)
    w.statusbar.addWidget(w.status_dot)
    w.statusbar.addWidget(w.status_text, 1)
    w.btn_undo = QPushButton(tr("Annuler la suppression"))
    w.btn_undo.setObjectName("btn_undo")
    w.btn_undo.setIcon(svg_icon("undo", ACCENT, 14))
    w.btn_undo.setCursor(Qt.PointingHandCursor)
    w.btn_undo.hide()
    w.statusbar.addPermanentWidget(w.btn_undo)
