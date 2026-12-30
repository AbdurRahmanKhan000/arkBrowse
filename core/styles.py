"""Styling, QSS stylesheet building, and crisp vector SVG icons for arkBrowse."""

from __future__ import annotations

import base64
import os
import sys
import tempfile
from PyQt6.QtCore import QByteArray, Qt
from PyQt6.QtGui import QIcon, QPainter, QPixmap
from PyQt6.QtSvg import QSvgRenderer

from .config import INCOGNITO_ACCENT, resource_path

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
        if not hwnd:
            return
        dwm = ctypes.windll.dwmapi
        # Immersive dark mode: 20 on current Windows, 19 on older
        # Windows 10 builds. Try both.
        value = ctypes.c_int(1 if dark else 0)
        for attr in (20, 19):
            dwm.DwmSetWindowAttribute(
                hwnd, attr, ctypes.byref(value), ctypes.sizeof(value)
            )
        # Windows 11 caption/text colours (COLORREF 0x00BBGGRR):
        # charcoal caption matching Obsidian Dark, near-white text.
        caption = ctypes.c_uint(0x00141110 if dark else 0x00F7F5F5)
        text_colour = ctypes.c_uint(0x00F7F5F5 if dark else 0x001F1D1D)
        dwm.DwmSetWindowAttribute(
            hwnd, 35, ctypes.byref(caption), ctypes.sizeof(caption)
        )
        dwm.DwmSetWindowAttribute(
            hwnd, 36, ctypes.byref(text_colour), ctypes.sizeof(text_colour)
        )
    except Exception as exc:
        print(f"[arkBrowse] Could not set native title bar theme ({exc}); continuing with the default title bar.")


# White checkbox tick (36x36 PNG). The packaged app ships it as
# assets/check-white.png; the bytes are also embedded here so a source
# checkout renders ticks even before assets are generated/copied.
_CHECK_PNG_BASE64 = (
    "iVBORw0KGgoAAAANSUhEUgAAACQAAAAkCAYAAADhAJiYAAAAsklEQVR4nO2UQQ7AIAgEl6b//7I9tQcDZlHEpGFuTao7AgoURVGcRTLDWmvtCxZRs68TMtr3S4qQFa6xXcgjAyS2rOfIDFnVsWSAjULeVr1sERrJjKoDbBBakQGAm92c2WwEu96sEPuQMf94DhPWsggZwClkhc7eKA1TyDqZp5Uzc0ct0EJFRKJlaCFLKloGcMwQG7L6PLiGejWMwX3tR1IRwmHvUFT1poT68IxWFkXxWx7i71QunXRfewAAAABJRU5ErkJggg=="
)


def _check_image_path() -> str:
    path = resource_path("assets/check-white.png")
    if not os.path.exists(path):
        path = os.path.join(tempfile.gettempdir(), "arkbrowse-check-white.png")
        if not os.path.exists(path):
            try:
                with open(path, "wb") as f:
                    f.write(base64.b64decode(_CHECK_PNG_BASE64))
            except OSError:
                pass
    return path.replace(chr(92), "/")


def build_stylesheet(palette: dict, incognito: bool = False) -> str:
    """Apple-like design system: calm charcoal, hairlines, soft radii,
    generous spacing, red used sparingly as the single brand accent.
    Incognito keeps a purple accent so the mode is unmistakable; the
    red shield logo itself never changes colour."""
    accent = INCOGNITO_ACCENT if incognito else palette["accent"]
    accent_hover = accent if incognito else palette["accent_hover"]
    hover_bg = palette.get("hover", palette["elevated"])
    check = _check_image_path()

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
    QToolTip {{
        background-color: {palette['elevated']};
        color: {palette['text']};
        border: 1px solid {palette['border']};
        border-radius: 8px;
        padding: 5px 9px;
        font-size: 9pt;
    }}

    /* ---- Toolbar: quiet, hairline-separated ---- */
    QToolBar {{
        background-color: {palette['panel']};
        border: none;
        border-bottom: 1px solid {palette['border']};
        padding: 7px 10px;
        spacing: 3px;
    }}
    QToolBar QToolButton {{
        background-color: transparent;
        border: none;
        border-radius: 9px;
        padding: 6px;
        color: {palette['text']};
    }}
    QToolBar QToolButton:hover {{ background-color: {hover_bg}; }}
    QToolBar QToolButton:pressed {{
        background-color: {palette['elevated']};
        color: {accent};
    }}
    QToolBar QToolButton:checked {{
        background-color: {palette['elevated']};
        color: {accent};
    }}
    QToolBar QToolButton:disabled {{ color: {palette['text_dim']}; }}

    QLabel#SecurityIcon {{ padding: 0 2px 0 10px; }}
    QLabel#IncognitoBadge {{
        background-color: {palette['elevated']};
        color: {accent};
        border: 1px solid {palette['border']};
        border-radius: 999px;
        font-weight: 600;
        font-size: 8.5pt;
        padding: 3px 11px;
        margin-right: 6px;
    }}
    QLabel#ZoomBadge {{
        background-color: {palette['elevated']};
        color: {palette['text_dim']};
        border: 1px solid {palette['border']};
        border-radius: 999px;
        font-size: 8.5pt;
        font-weight: 600;
        padding: 2px 8px;
    }}
    QToolButton#ShieldButton {{
        background-color: {palette['elevated']};
        border: 1px solid {palette['border']};
        border-radius: 14px;
        padding: 4px 11px;
        font-size: 9pt;
        font-weight: 600;
        color: {palette['text']};
    }}
    QToolButton#ShieldButton:hover {{
        border-color: {accent};
        background-color: {hover_bg};
    }}
    QToolButton#ShieldButton:pressed {{ background-color: {hover_bg}; }}

    /* ---- Omnibox: soft pill, red focus ring ---- */
    QLineEdit#Omnibox {{
        background-color: {palette['elevated']};
        border: 1px solid transparent;
        border-radius: 18px;
        padding: 8px 16px;
        color: {palette['text']};
        font-size: 10.5pt;
        selection-background-color: {accent};
        selection-color: #FFFFFF;
    }}
    QLineEdit#Omnibox:hover {{ border-color: {palette['border']}; }}
    QLineEdit#Omnibox:focus {{
        border: 1.5px solid {accent};
        background-color: {palette['bg']};
    }}

    QProgressBar#LoadProgress {{
        background-color: {palette['panel']};
        border: none;
        max-height: 2px;
        min-height: 2px;
    }}
    QProgressBar#LoadProgress::chunk {{ background-color: {accent}; }}

    /* ---- Menus ---- */
    QMenu {{
        background-color: {palette['panel']};
        color: {palette['text']};
        border: 1px solid {palette['border']};
        border-radius: 12px;
        padding: 6px;
    }}
    QMenu::item {{
        background-color: transparent;
        padding: 7px 28px 7px 12px;
        border-radius: 7px;
        margin: 1px 2px;
        font-size: 9.8pt;
    }}
    QMenu::item:selected {{ background-color: {hover_bg}; }}
    QMenu::item:disabled {{ color: {palette['text_dim']}; }}
    QMenu::separator {{
        height: 1px;
        background-color: {palette['border']};
        margin: 5px 10px;
    }}

    /* ---- Find bar ---- */
    QFrame#FindBar {{
        background-color: {palette['panel']};
        border-bottom: 1px solid {palette['border']};
    }}
    QLineEdit#FindInput {{
        background-color: {palette['elevated']};
        border: 1px solid transparent;
        border-radius: 9px;
        padding: 5px 11px;
        min-width: 230px;
    }}
    QLineEdit#FindInput:focus {{ border-color: {accent}; }}

    /* ---- Sidebar: frosted-feeling panel, segmented control ---- */
    QFrame#SidePanel {{
        background-color: {palette['panel']};
        border-left: 1px solid {palette['border']};
    }}
    QLabel#SideTitle {{
        font-size: 13pt;
        font-weight: 700;
        padding: 2px 2px 0 2px;
    }}
    QPushButton#SegmentButton {{
        background-color: {palette['elevated']};
        border: 1px solid transparent;
        border-radius: 9px;
        padding: 6px 10px;
        font-size: 9pt;
        font-weight: 600;
        color: {palette['text_dim']};
    }}
    QPushButton#SegmentButton:hover {{ color: {palette['text']}; }}
    QPushButton#SegmentButton:checked {{
        background-color: {hover_bg};
        border-color: {palette['border']};
        color: {palette['text']};
    }}
    QListWidget#SideList, QListWidget#CommandList {{
        background-color: transparent;
        border: none;
        outline: none;
    }}
    QListWidget#SideList::item, QListWidget#CommandList::item {{
        background-color: {palette['elevated']};
        border: 1px solid transparent;
        border-radius: 11px;
        padding: 9px 12px;
        margin: 3px 2px;
    }}
    QListWidget#SideList::item:hover, QListWidget#CommandList::item:hover {{
        background-color: {hover_bg};
    }}
    QListWidget#SideList::item:selected, QListWidget#CommandList::item:selected {{
        border-color: {accent};
        background-color: {hover_bg};
        color: {palette['text']};
    }}

    /* ---- Command palette: floating sheet ---- */
    QDialog#CommandPalette {{
        background-color: {palette['panel']};
        border: 1px solid {palette['border']};
        border-radius: 16px;
    }}
    QLineEdit#CommandInput {{
        background-color: {palette['elevated']};
        border: 1px solid transparent;
        border-radius: 11px;
        padding: 11px 15px;
        font-size: 11pt;
    }}
    QLineEdit#CommandInput:focus {{ border-color: {accent}; }}

    /* ---- Buttons ---- */
    QPushButton {{
        background-color: {palette['elevated']};
        border: 1px solid {palette['border']};
        border-radius: 10px;
        padding: 7px 14px;
        color: {palette['text']};
        font-weight: 500;
    }}
    QPushButton:hover {{ background-color: {hover_bg}; }}
    QPushButton:pressed {{ background-color: {palette['border']}; }}
    QPushButton:focus {{ border-color: {accent}; }}
    QPushButton#IconFlatBtn {{
        background-color: transparent;
        border: none;
        border-radius: 8px;
        padding: 5px 7px;
    }}
    QPushButton#IconFlatBtn:hover {{ background-color: {hover_bg}; }}
    QPushButton#PrimaryButton {{
        background-color: {accent};
        color: #FFFFFF;
        border: none;
        border-radius: 10px;
        padding: 8px 18px;
        font-weight: 600;
    }}
    QPushButton#PrimaryButton:hover {{ background-color: {accent_hover}; }}
    QPushButton#PrimaryButton:pressed {{ background-color: {accent}; }}

    /* ---- Tabs: floating pills, active tab lifted ---- */
    QTabWidget::pane {{ border: none; background-color: {palette['bg']}; }}
    QTabBar {{ background-color: {palette['panel']}; qproperty-drawBase: 0; }}
    QTabBar::tab {{
        background-color: transparent;
        color: {palette['text_dim']};
        border: 1px solid transparent;
        border-radius: 10px;
        padding: 7px 14px;
        margin: 5px 2px;
        min-width: 132px;
        max-width: 232px;
        font-size: 9.8pt;
    }}
    QTabBar::tab:selected {{
        background-color: {palette['elevated']};
        color: {palette['text']};
        border-color: {palette['border']};
        font-weight: 600;
    }}
    QTabBar::tab:hover:!selected {{
        background-color: {hover_bg};
        color: {palette['text']};
    }}
    QTabBar::close-button {{
        subcontrol-position: right;
        border-radius: 5px;
        padding: 2px;
        margin-left: 4px;
    }}
    QTabBar::close-button:hover {{ background-color: {hover_bg}; }}
    QPushButton#NewTabButton {{
        background-color: transparent;
        border: 1px solid transparent;
        border-radius: 9px;
        padding: 0px;
        margin: 5px 8px 5px 2px;
    }}
    QPushButton#NewTabButton:hover {{
        background-color: {hover_bg};
        border-color: {palette['border']};
    }}
    QPushButton#TabCloseBtn, QPushButton#TabAudioBtn {{
        background-color: transparent;
        border: none;
        border-radius: 6px;
        padding: 2px;
        margin: 0px;
    }}
    QPushButton#TabCloseBtn:hover {{ background-color: {hover_bg}; }}
    QPushButton#TabAudioBtn:hover {{ background-color: {hover_bg}; }}

    QWidget#SplitPanel[activePane="true"] {{
        border-left: 2px solid {accent};
    }}
    QFrame#SplitHeader {{
        background-color: {palette['panel']};
        border-bottom: 1px solid {palette['border']};
        border-left: 1px solid {palette['border']};
    }}
    QLineEdit#SplitOmnibox {{
        background-color: {palette['elevated']};
        border: 1px solid transparent;
        border-radius: 14px;
        padding: 5px 13px;
        font-size: 9.5pt;
    }}
    QLineEdit#SplitOmnibox:focus {{ border-color: {accent}; }}

    /* ---- Toast: quiet floating pill ---- */
    QLabel#ToastLabel {{
        background-color: {palette['elevated']};
        color: {palette['text']};
        border: 1px solid {palette['border']};
        border-radius: 999px;
        padding: 9px 18px;
        font-size: 9.5pt;
        font-weight: 600;
    }}

    /* ---- Settings: grouped cards like macOS Settings ---- */
    QFrame#SettingsCard {{
        background-color: {palette['panel']};
        border: 1px solid {palette['border']};
        border-radius: 14px;
    }}
    QLabel#SettingsTitle {{ font-size: 15pt; font-weight: 700; }}
    QLabel#SettingsSubtitle {{
        color: {palette['text_dim']};
        font-size: 9.5pt;
    }}
    QLabel#SectionTitle {{
        font-weight: 700;
        font-size: 10pt;
        color: {palette['text_dim']};
        padding-top: 4px;
    }}
    QLabel#HintLabel {{
        color: {palette['text_dim']};
        font-size: 9pt;
        padding: 4px 0;
    }}
    QScrollArea#SettingsScroll {{ border: none; background: transparent; }}
    QScrollArea#SettingsScroll > QWidget > QWidget {{ background: transparent; }}

    QComboBox, QLineEdit {{
        background-color: {palette['elevated']};
        border: 1px solid transparent;
        border-radius: 9px;
        padding: 6px 10px;
        color: {palette['text']};
    }}
    QComboBox:hover, QLineEdit:hover {{ border-color: {palette['border']}; }}
    QComboBox:focus, QLineEdit:focus {{ border-color: {accent}; }}
    QComboBox QAbstractItemView {{
        background-color: {palette['panel']};
        color: {palette['text']};
        border: 1px solid {palette['border']};
        border-radius: 10px;
        selection-background-color: {hover_bg};
        selection-color: {palette['text']};
        outline: none;
        padding: 4px;
    }}
    QCheckBox {{ spacing: 9px; padding: 5px 0; }}
    QCheckBox::indicator {{
        width: 18px;
        height: 18px;
        border-radius: 6px;
        border: 1.5px solid {palette['border']};
        background-color: {palette['elevated']};
    }}
    QCheckBox::indicator:hover {{ border-color: {palette['text_dim']}; }}
    QCheckBox::indicator:checked {{
        background-color: {accent};
        border: 1.5px solid {accent};
        image: url("{check}");
    }}
    QListWidget#AllowlistWidget {{
        background-color: {palette['elevated']};
        border: 1px solid {palette['border']};
        border-radius: 11px;
        padding: 4px;
        outline: none;
    }}
    QListWidget#AllowlistWidget::item {{
        border-radius: 7px;
        padding: 6px 9px;
    }}
    QListWidget#AllowlistWidget::item:selected {{
        background-color: {hover_bg};
        color: {palette['text']};
    }}

    QSplitter::handle {{ background-color: {palette['border']}; height: 2px; width: 2px; }}
    QSplitter::handle:hover {{ background-color: {accent}; }}
    QScrollBar:vertical {{ background: transparent; width: 9px; margin: 2px; }}
    QScrollBar::handle:vertical {{
        background: {palette['hover']};
        border-radius: 4px;
        min-height: 28px;
    }}
    QScrollBar::handle:vertical:hover {{ background: {palette['text_dim']}; }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
    QScrollBar:horizontal {{ background: transparent; height: 9px; margin: 2px; }}
    QScrollBar::handle:horizontal {{
        background: {palette['hover']};
        border-radius: 4px;
        min-width: 28px;
    }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}
    """
