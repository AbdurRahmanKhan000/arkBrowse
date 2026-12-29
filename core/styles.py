"""Styling, QSS stylesheet building, and crisp vector SVG icons for arkBrowse."""

from __future__ import annotations

import sys
from PyQt6.QtCore import QByteArray, Qt
from PyQt6.QtGui import QIcon, QPainter, QPixmap
from PyQt6.QtSvg import QSvgRenderer

from .config import INCOGNITO_ACCENT

_ICON_PATHS: dict[str, str] = {
    "back": (
        '<path d="M15 6l-6 6 6 6" stroke="{c}" stroke-width="2" fill="none" '
        'stroke-linecap="round" stroke-linejoin="round"/>'
    ),
    "forward": (
        '<path d="M9 6l6 6-6 6" stroke="{c}" stroke-width="2" fill="none" '
        'stroke-linecap="round" stroke-linejoin="round"/>'
    ),
    "reload": (
        '<path d="M21 12a9 9 0 1 1-3-6.7" stroke="{c}" stroke-width="2" fill="none" '
        'stroke-linecap="round"/>'
        '<path d="M21 3v6h-6" stroke="{c}" stroke-width="2" fill="none" '
        'stroke-linecap="round" stroke-linejoin="round"/>'
    ),
    "stop": (
        '<path d="M6 6l12 12M18 6l-12 12" stroke="{c}" stroke-width="2" fill="none" '
        'stroke-linecap="round"/>'
    ),
    "home": (
        '<path d="M4 11l8-7 8 7" stroke="{c}" stroke-width="2" fill="none" '
        'stroke-linecap="round" stroke-linejoin="round"/>'
        '<path d="M6 10v9h12v-9" stroke="{c}" stroke-width="2" fill="none" '
        'stroke-linecap="round" stroke-linejoin="round"/>'
        '<path d="M10 19v-5h4v5" stroke="{c}" stroke-width="2" fill="none" '
        'stroke-linecap="round" stroke-linejoin="round"/>'
    ),
    "lock_closed": (
        '<rect x="5" y="11" width="14" height="9" rx="2" stroke="{c}" stroke-width="2" fill="none"/>'
        '<path d="M8 11V7a4 4 0 0 1 8 0v4" stroke="{c}" stroke-width="2" fill="none" '
        'stroke-linecap="round"/>'
    ),
    "lock_open": (
        '<rect x="5" y="11" width="14" height="9" rx="2" stroke="{c}" stroke-width="2" fill="none"/>'
        '<path d="M8 11V7a4 4 0 0 1 7.5-2" stroke="{c}" stroke-width="2" fill="none" '
        'stroke-linecap="round"/>'
    ),
    "settings": (
        '<circle cx="12" cy="12" r="3" stroke="{c}" stroke-width="2" fill="none"/>'
        '<path d="M12 2v3M12 19v3M4.2 4.2l2.1 2.1M17.7 17.7l2.1 2.1'
        'M2 12h3M19 12h3M4.2 19.8l2.1-2.1M17.7 6.3l2.1-2.1" '
        'stroke="{c}" stroke-width="2" fill="none" stroke-linecap="round"/>'
    ),
    "incognito": (
        '<path d="M2 8h4l2 2h8l2-2h4" stroke="{c}" stroke-width="2" fill="none" '
        'stroke-linecap="round" stroke-linejoin="round"/>'
        '<circle cx="7" cy="13" r="3" stroke="{c}" stroke-width="2" fill="none"/>'
        '<circle cx="17" cy="13" r="3" stroke="{c}" stroke-width="2" fill="none"/>'
        '<path d="M10 13h4" stroke="{c}" stroke-width="2" fill="none"/>'
    ),
    "window": (
        '<rect x="3" y="4" width="18" height="16" rx="2" stroke="{c}" '
        'stroke-width="2" fill="none"/>'
        '<path d="M3 9h18M8 4v5M16 4v5" stroke="{c}" stroke-width="2" '
        'fill="none" stroke-linecap="round"/>'
    ),
    "save": (
        '<path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z" '
        'stroke="{c}" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round"/>'
        '<polyline points="17 21 17 13 7 13 7 21" stroke="{c}" stroke-width="2" fill="none"/>'
        '<polyline points="7 3 7 8 15 8" stroke="{c}" stroke-width="2" fill="none"/>'
    ),
    "print": (
        '<polyline points="6 9 6 2 18 2 18 9" stroke="{c}" stroke-width="2" fill="none"/>'
        '<path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2" '
        'stroke="{c}" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round"/>'
        '<rect x="6" y="14" width="12" height="8" stroke="{c}" stroke-width="2" fill="none"/>'
    ),
    "image": (
        '<rect x="3" y="3" width="18" height="18" rx="2" stroke="{c}" stroke-width="2" fill="none"/>'
        '<circle cx="8.5" cy="8.5" r="1.5" fill="{c}"/>'
        '<polyline points="21 15 16 10 5 21" stroke="{c}" stroke-width="2" fill="none"/>'
    ),
    "copy": (
        '<rect x="9" y="9" width="13" height="13" rx="2" stroke="{c}" stroke-width="2" fill="none"/>'
        '<path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" stroke="{c}" stroke-width="2" fill="none"/>'
    ),
    "link": (
        '<path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71" '
        'stroke="{c}" stroke-width="2" fill="none" stroke-linecap="round"/>'
        '<path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71" '
        'stroke="{c}" stroke-width="2" fill="none" stroke-linecap="round"/>'
    ),
    "star": (
        '<polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 '
        '5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2" stroke="{c}" stroke-width="2" '
        'fill="none" stroke-linecap="round" stroke-linejoin="round"/>'
    ),
    "star_filled": (
        '<polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 '
        '5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2" stroke="{c}" stroke-width="2" '
        'fill="{c}" stroke-linecap="round" stroke-linejoin="round"/>'
    ),
    "sidebar": (
        '<rect x="3" y="3" width="18" height="18" rx="2" stroke="{c}" stroke-width="2" fill="none"/>'
        '<line x1="15" y1="3" x2="15" y2="21" stroke="{c}" stroke-width="2"/>'
    ),
    "devtools": (
        '<polyline points="16 18 22 12 16 6" stroke="{c}" stroke-width="2" fill="none" '
        'stroke-linecap="round" stroke-linejoin="round"/>'
        '<polyline points="8 6 2 12 8 18" stroke="{c}" stroke-width="2" fill="none" '
        'stroke-linecap="round" stroke-linejoin="round"/>'
    ),
    "search": (
        '<circle cx="11" cy="11" r="7" stroke="{c}" stroke-width="2" fill="none"/>'
        '<line x1="21" y1="21" x2="16.65" y2="16.65" stroke="{c}" stroke-width="2" stroke-linecap="round"/>'
    ),
    "command": (
        '<path d="M18 3a3 3 0 0 0-3 3v12a3 3 0 0 0 3 3 3 3 0 0 0 3-3 3 3 0 0 0-3-3H6'
        'a3 3 0 0 0-3 3 3 3 0 0 0 3 3 3 3 0 0 0 3-3V6a3 3 0 0 0-3-3 3 3 0 0 0-3 3 '
        '3 3 0 0 0 3 3h12a3 3 0 0 0 3-3 3 3 0 0 0-3-3z" stroke="{c}" stroke-width="1.8" fill="none"/>'
    ),
    "shield": (
        '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" stroke="{c}" '
        'stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round"/>'
    ),
    "download": (
        '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" stroke="{c}" '
        'stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round"/>'
        '<polyline points="7 10 12 15 17 10" stroke="{c}" stroke-width="2" fill="none" '
        'stroke-linecap="round" stroke-linejoin="round"/>'
        '<line x1="12" y1="15" x2="12" y2="3" stroke="{c}" stroke-width="2" stroke-linecap="round"/>'
    ),
    "close": (
        '<line x1="18" y1="6" x2="6" y2="18" stroke="{c}" stroke-width="2" stroke-linecap="round"/>'
        '<line x1="6" y1="6" x2="18" y2="18" stroke="{c}" stroke-width="2" stroke-linecap="round"/>'
    ),
    "up": (
        '<polyline points="18 15 12 9 6 15" stroke="{c}" stroke-width="2" fill="none" '
        'stroke-linecap="round" stroke-linejoin="round"/>'
    ),
    "down": (
        '<polyline points="6 9 12 15 18 9" stroke="{c}" stroke-width="2" fill="none" '
        'stroke-linecap="round" stroke-linejoin="round"/>'
    ),
    "inspect": (
        '<rect x="3" y="3" width="18" height="18" rx="2" stroke="{c}" stroke-width="2" fill="none"/>'
        '<path d="M12 12l7 7M12 12l2.5 7 1.8-2.7L19 14.5 12 12z" stroke="{c}" stroke-width="1.6" fill="{c}"/>'
    ),
    "code": (
        '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" stroke="{c}" stroke-width="2" fill="none"/>'
        '<polyline points="14 2 14 8 20 8" stroke="{c}" stroke-width="2" fill="none"/>'
        '<polyline points="10 13 8 15 10 17" stroke="{c}" stroke-width="2" fill="none" stroke-linecap="round"/>'
        '<polyline points="14 13 16 15 14 17" stroke="{c}" stroke-width="2" fill="none" stroke-linecap="round"/>'
    ),
    "cut": (
        '<circle cx="6" cy="6" r="3" stroke="{c}" stroke-width="2" fill="none"/>'
        '<circle cx="6" cy="18" r="3" stroke="{c}" stroke-width="2" fill="none"/>'
        '<line x1="20" y1="4" x2="8.12" y2="15.88" stroke="{c}" stroke-width="2" stroke-linecap="round"/>'
        '<line x1="14.47" y1="14.48" x2="20" y2="20" stroke="{c}" stroke-width="2" stroke-linecap="round"/>'
        '<line x1="8.12" y1="8.12" x2="12" y2="12" stroke="{c}" stroke-width="2" stroke-linecap="round"/>'
    ),
    "paste": (
        '<path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2" '
        'stroke="{c}" stroke-width="2" fill="none"/>'
        '<rect x="8" y="2" width="8" height="4" rx="1" stroke="{c}" stroke-width="2" fill="none"/>'
    ),
    "plus": (
        '<line x1="12" y1="5" x2="12" y2="19" stroke="{c}" stroke-width="2.2" stroke-linecap="round"/>'
        '<line x1="5" y1="12" x2="19" y2="12" stroke="{c}" stroke-width="2.2" stroke-linecap="round"/>'
    ),
    "reader": (
        '<path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z" stroke="{c}" stroke-width="2" fill="none" stroke-linejoin="round"/>'
        '<path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z" stroke="{c}" stroke-width="2" fill="none" stroke-linejoin="round"/>'
    ),
    "split": (
        '<rect x="3" y="3" width="18" height="18" rx="2" stroke="{c}" stroke-width="2" fill="none"/>'
        '<line x1="12" y1="3" x2="12" y2="21" stroke="{c}" stroke-width="2"/>'
    ),
    "camera": (
        '<path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z" '
        'stroke="{c}" stroke-width="2" fill="none" stroke-linejoin="round"/>'
        '<circle cx="12" cy="13" r="4" stroke="{c}" stroke-width="2" fill="none"/>'
    ),
    "volume_on": (
        '<polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5" stroke="{c}" stroke-width="2" fill="none" stroke-linejoin="round"/>'
        '<path d="M15.54 8.46a5 5 0 0 1 0 7.07" stroke="{c}" stroke-width="2" fill="none" stroke-linecap="round"/>'
    ),
    "volume_off": (
        '<polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5" stroke="{c}" stroke-width="2" fill="none" stroke-linejoin="round"/>'
        '<line x1="23" y1="9" x2="17" y2="15" stroke="{c}" stroke-width="2" stroke-linecap="round"/>'
        '<line x1="17" y1="9" x2="23" y2="15" stroke="{c}" stroke-width="2" stroke-linecap="round"/>'
    ),
}


def make_svg_icon(icon_name: str, color: str, size: int = 20) -> QIcon:
    """Render an SVG icon with the given color at high-DPI quality."""
    if icon_name not in _ICON_PATHS:
        return QIcon()
    inner = _ICON_PATHS[icon_name].format(c=color)
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">{inner}</svg>'
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    # Render at 2x for crisp HiDPI scaling
    px_size = size * 2
    pixmap = QPixmap(px_size, px_size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()
    pixmap.setDevicePixelRatio(2.0)
    return QIcon(pixmap)


def apply_windows_titlebar_theme(window, dark: bool) -> None:
    """Apply native dark/light theme to Windows title bar using DWM."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        hwnd = int(window.winId())
        DWMWA_USE_IMMERSIVE_DARK_MODE = 20
        value = ctypes.c_int(1 if dark else 0)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            hwnd, DWMWA_USE_IMMERSIVE_DARK_MODE, ctypes.byref(value), ctypes.sizeof(value)
        )
    except Exception as exc:
        print(f"[arkBrowse] Could not set native title bar theme ({exc}); continuing with the default title bar.")


def build_stylesheet(palette: dict, incognito: bool = False) -> str:
    """Turn a flat color palette into a full modern QSS stylesheet string."""
    accent = INCOGNITO_ACCENT if incognito else palette["accent"]
    accent_hover = accent if incognito else palette["accent_hover"]
    hover_bg = palette.get("hover", palette["elevated"])

    return f"""
    QMainWindow, QDialog {{
        background-color: {palette['bg']};
        color: {palette['text']};
    }}

    QWidget {{
        color: {palette['text']};
        font-family: "Segoe UI", "Inter", "Helvetica Neue", Arial, sans-serif;
        font-size: 10pt;
    }}

    /* ---- Toolbar / navigation header ---- */
    QToolBar {{
        background-color: {palette['panel']};
        border: none;
        border-bottom: 1px solid {palette['border']};
        padding: 5px 8px;
        spacing: 4px;
    }}
    QToolBar QToolButton {{
        background-color: transparent;
        border: none;
        border-radius: 8px;
        padding: 6px;
        color: {palette['text']};
    }}
    QToolBar QToolButton:hover {{
        background-color: {hover_bg};
    }}
    QToolBar QToolButton:pressed {{
        background-color: {accent};
        color: {palette['accent_text']};
    }}
    QToolBar QToolButton:checked {{
        background-color: {palette['elevated']};
        border: 1px solid {accent};
    }}

    QLabel#SecurityIcon {{
        padding: 0 6px 0 8px;
    }}
    QLabel#IncognitoBadge {{
        background-color: {palette['elevated']};
        color: {accent};
        border: 1px solid {accent};
        border-radius: 6px;
        font-weight: 700;
        font-size: 9pt;
        padding: 3px 9px;
        margin-right: 4px;
    }}
    QLabel#ZoomBadge {{
        background-color: {palette['elevated']};
        color: {accent};
        border: 1px solid {palette['border']};
        border-radius: 6px;
        font-size: 8.5pt;
        font-weight: 600;
        padding: 2px 7px;
    }}
    QPushButton#ShieldButton {{
        background-color: {palette['elevated']};
        border: 1px solid {palette['border']};
        border-radius: 8px;
        padding: 4px 9px;
        font-size: 9pt;
        font-weight: 600;
        color: {palette['text']};
    }}
    QPushButton#ShieldButton:hover {{
        border-color: {accent};
        background-color: {hover_bg};
    }}

    /* ---- Omnibox ---- */
    QLineEdit#Omnibox {{
        background-color: {palette['elevated']};
        border: 1px solid {palette['border']};
        border-radius: 10px;
        padding: 7px 14px;
        color: {palette['text']};
        font-size: 10.5pt;
        selection-background-color: {accent};
        selection-color: {palette['accent_text']};
    }}
    QLineEdit#Omnibox:hover {{
        border-color: {palette['text_dim']};
    }}
    QLineEdit#Omnibox:focus {{
        border: 1.5px solid {accent};
        background-color: {palette['bg']};
    }}

    /* ---- Progress bar ---- */
    QProgressBar#LoadProgress {{
        background-color: {palette['panel']};
        border: none;
        max-height: 2px;
        min-height: 2px;
    }}
    QProgressBar#LoadProgress::chunk {{
        background-color: {accent};
    }}

    /* ---- Context Menu ---- */
    QMenu {{
        background-color: {palette['panel']};
        color: {palette['text']};
        border: 1px solid {palette['border']};
        border-radius: 10px;
        padding: 6px 5px;
    }}
    QMenu::item {{
        background-color: transparent;
        padding: 7px 26px 7px 12px;
        border-radius: 6px;
        margin: 1px 3px;
        font-size: 9.8pt;
    }}
    QMenu::item:selected {{
        background-color: {hover_bg};
        color: {palette['text']};
    }}
    QMenu::item:disabled {{
        color: {palette['text_dim']};
    }}
    QMenu::separator {{
        height: 1px;
        background-color: {palette['border']};
        margin: 5px 8px;
    }}

    /* ---- Find Bar ---- */
    QFrame#FindBar {{
        background-color: {palette['panel']};
        border-bottom: 1px solid {palette['border']};
    }}
    QLineEdit#FindInput {{
        background-color: {palette['elevated']};
        border: 1px solid {palette['border']};
        border-radius: 7px;
        padding: 4px 10px;
        min-width: 220px;
    }}
    QLineEdit#FindInput:focus {{
        border-color: {accent};
    }}

    /* ---- Technical & Productivity Sidebar ---- */
    QFrame#SidePanel {{
        background-color: {palette['panel']};
        border-left: 1px solid {palette['border']};
    }}
    QListWidget#SideList {{
        background-color: transparent;
        border: none;
        outline: none;
    }}
    QListWidget#SideList::item {{
        background-color: {palette['elevated']};
        border: 1px solid transparent;
        border-radius: 8px;
        padding: 8px 10px;
        margin: 3px 6px;
    }}
    QListWidget#SideList::item:hover {{
        background-color: {hover_bg};
        border-color: {palette['border']};
    }}
    QListWidget#SideList::item:selected {{
        border-color: {accent};
        background-color: {hover_bg};
    }}

    /* ---- Command Palette ---- */
    QDialog#CommandPalette {{
        background-color: {palette['panel']};
        border: 1.5px solid {accent};
        border-radius: 12px;
    }}
    QLineEdit#CommandInput {{
        background-color: {palette['elevated']};
        border: 1px solid {palette['border']};
        border-radius: 8px;
        padding: 10px 14px;
        font-size: 11pt;
    }}
    QLineEdit#CommandInput:focus {{
        border-color: {accent};
    }}

    /* ---- Generic buttons ---- */
    QPushButton {{
        background-color: {palette['elevated']};
        border: 1px solid {palette['border']};
        border-radius: 8px;
        padding: 6px 12px;
        color: {palette['text']};
    }}
    QPushButton:hover {{
        border: 1px solid {accent};
        background-color: {hover_bg};
    }}
    QPushButton:pressed {{
        background-color: {accent};
        color: {palette['accent_text']};
    }}
    QPushButton#IconFlatBtn {{
        background-color: transparent;
        border: none;
        border-radius: 6px;
        padding: 4px 6px;
    }}
    QPushButton#IconFlatBtn:hover {{
        background-color: {hover_bg};
    }}
    QPushButton#PrimaryButton {{
        background-color: {accent};
        color: {palette['accent_text']};
        border: none;
        font-weight: 600;
    }}
    QPushButton#PrimaryButton:hover {{
        background-color: {accent_hover};
    }}

    /* ---- Tabs (modern rounded pill/browser tabs) ---- */
    QTabWidget::pane {{
        border: none;
        background-color: {palette['bg']};
    }}
    QTabBar {{
        background-color: {palette['panel']};
        qproperty-drawBase: 0;
    }}
    QTabBar::tab {{
        background-color: {palette['panel']};
        color: {palette['text_dim']};
        border: 1px solid transparent;
        border-bottom: none;
        border-top-left-radius: 10px;
        border-top-right-radius: 10px;
        padding: 7px 14px;
        margin: 4px 2px 0px 2px;
        min-width: 130px;
        max-width: 230px;
    }}
    QTabBar::tab:selected {{
        background-color: {palette['bg']};
        color: {palette['text']};
        border-color: {palette['border']};
        border-top: 2px solid {accent};
        font-weight: 600;
    }}
    QTabBar::tab:hover:!selected {{
        background-color: {hover_bg};
        color: {palette['text']};
    }}
    QTabBar::close-button {{
        subcontrol-position: right;
        border-radius: 4px;
        padding: 2px;
        margin-left: 4px;
    }}
    QTabBar::close-button:hover {{
        background-color: {hover_bg};
    }}
    QPushButton#NewTabButton {{
        background-color: transparent;
        border: 1px solid transparent;
        border-radius: 8px;
        padding: 0px;
        margin: 3px 6px 3px 2px;
    }}
    QPushButton#NewTabButton:hover {{
        background-color: {hover_bg};
        border-color: {palette['border']};
    }}
    QPushButton#TabCloseBtn, QPushButton#TabAudioBtn {{
        background-color: transparent;
        border: none;
        border-radius: 5px;
        padding: 2px;
        margin: 0px;
    }}
    QPushButton#TabCloseBtn:hover {{
        background-color: {palette['danger']};
    }}
    QPushButton#TabAudioBtn:hover {{
        background-color: {hover_bg};
    }}

    /* ---- Active pane indication (main tab vs split) ---- */
    QWidget#SplitPanel[activePane="true"] {{
        border-left: 2px solid {accent};
    }}
    QTabWidget[activePane="false"]::pane {{
        border-top: 1px solid {palette['border']};
    }}

    /* ---- Split View Secondary Header ---- */
    QFrame#SplitHeader {{
        background-color: {palette['panel']};
        border-bottom: 1px solid {palette['border']};
        border-left: 1px solid {palette['border']};
    }}
    QLineEdit#SplitOmnibox {{
        background-color: {palette['elevated']};
        border: 1px solid {palette['border']};
        border-radius: 7px;
        padding: 4px 10px;
        font-size: 9.5pt;
    }}
    QLineEdit#SplitOmnibox:focus {{
        border-color: {accent};
    }}

    /* ---- Toast Notification ---- */
    QLabel#ToastLabel {{
        background-color: {palette['elevated']};
        color: {palette['text']};
        border: 1px solid {accent};
        border-radius: 10px;
        padding: 8px 16px;
        font-size: 9.5pt;
        font-weight: 600;
    }}

    /* ---- Forms (settings dialog) ---- */
    QComboBox, QLineEdit {{
        background-color: {palette['elevated']};
        border: 1px solid {palette['border']};
        border-radius: 6px;
        padding: 5px 8px;
        color: {palette['text']};
    }}
    QComboBox QAbstractItemView {{
        background-color: {palette['elevated']};
        color: {palette['text']};
        selection-background-color: {accent};
        selection-color: {palette['accent_text']};
        outline: none;
    }}
    QCheckBox {{
        spacing: 8px;
        padding: 4px 0;
    }}
    QCheckBox::indicator {{
        width: 16px;
        height: 16px;
        border-radius: 4px;
        border: 1px solid {palette['border']};
        background-color: {palette['elevated']};
    }}
    QCheckBox::indicator:checked {{
        background-color: {accent};
        border: 1px solid {accent};
    }}
    QLabel#SectionTitle {{
        font-weight: 600;
        font-size: 11pt;
        padding-top: 6px;
    }}
    QLabel#HintLabel {{
        color: {palette['text_dim']};
        font-size: 9pt;
        padding: 4px 0;
    }}

    QSplitter::handle {{
        background-color: {palette['border']};
        height: 3px;
        width: 3px;
    }}
    QSplitter::handle:hover {{
        background-color: {accent};
    }}

    QScrollBar:vertical {{
        background: {palette['panel']};
        width: 8px;
        margin: 0;
    }}
    QScrollBar::handle:vertical {{
        background: {palette['elevated']};
        border-radius: 4px;
        min-height: 24px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: {accent};
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0;
    }}
    """
