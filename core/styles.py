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

# Phase 3.2 realistic icons: rich FILLED glyphs (Fluent/SF-like),
# drawn as original vector paths in code. {c}=base, {l}=light,
# {d}=dark shades derived from the requested colour, so every icon
# carries a subtle vertical gradient + top highlight for depth at
# small sizes. A soft offset shadow is added by make_svg_icon.
def _g(fill="url(#g)"):
    return f'fill="{fill}"'

_ICON_PATHS: dict[str, str] = {
    "back": '<path d="M15.8 4.2a1.6 1.6 0 0 1 0 2.3L9.4 12l6.4 5.5a1.6 1.6 0 1 1-2.1 2.4L6 13.5a2 2 0 0 1 0-3l7.7-6.4a1.6 1.6 0 0 1 2.1.1z" fill="url(#g)"/>',
    "forward": '<path d="M8.2 4.2a1.6 1.6 0 0 0 0 2.3L14.6 12l-6.4 5.5a1.6 1.6 0 1 0 2.1 2.4l7.7-6.4a2 2 0 0 0 0-3L10.3 4.1a1.6 1.6 0 0 0-2.1.1z" fill="url(#g)"/>',
    "reload": '<path d="M20.5 12a8.5 8.5 0 1 1-2.5-6" fill="none" stroke="url(#g)" stroke-width="3" stroke-linecap="round"/><path d="M21.5 2.8v5.4a1 1 0 0 1-1 1h-5.4a1 1 0 0 1-.7-1.7l2.4-2.4-1.6-1.6a1 1 0 0 1 1.4-1.4l3.2 3.2a1 1 0 0 1 1.7-.5z" fill="url(#g)"/>',
    "stop": '<path d="M7 4.8 12 9.8l5-5a1.8 1.8 0 1 1 2.5 2.5l-5 5 5 5A1.8 1.8 0 1 1 17 19.8l-5-5-5 5A1.8 1.8 0 1 1 4.5 17.3l5-5-5-5A1.8 1.8 0 1 1 7 4.8z" fill="url(#g)"/>',
    "home": '<path fill-rule="evenodd" d="M12 2.8 21.5 11a1.5 1.5 0 0 1-1 2.6H19V20a1.6 1.6 0 0 1-1.6 1.6h-3.2v-5.4a2.2 2.2 0 0 0-4.4 0v5.4H6.6A1.6 1.6 0 0 1 5 20v-6.4H3.5a1.5 1.5 0 0 1-1-2.6L12 2.8z" fill="url(#g)"/><ellipse cx="12" cy="8" rx="5" ry="2.2" fill="#fff" opacity="0.18"/>',
    "lock_closed": '<path d="M12 2.5a5 5 0 0 1 5 5V10h.6A2.4 2.4 0 0 1 20 12.4v7.2A2.4 2.4 0 0 1 17.6 22H6.4A2.4 2.4 0 0 1 4 19.6v-7.2A2.4 2.4 0 0 1 6.4 10H7V7.5a5 5 0 0 1 5-5zm0 3a2 2 0 0 0-2 2V10h4V7.5a2 2 0 0 0-2-2z" fill="url(#g)"/><circle cx="12" cy="15" r="1.9" fill="#101114" opacity="0.55"/><rect x="11.2" y="15.8" width="1.6" height="3" rx="0.8" fill="#101114" opacity="0.55"/>',
    "lock_open": '<path d="M12 2.5a5 5 0 0 1 4.9 5.7l-2.9.6A2 2 0 0 0 10 7.5V10h7.6A2.4 2.4 0 0 1 20 12.4v7.2A2.4 2.4 0 0 1 17.6 22H6.4A2.4 2.4 0 0 1 4 19.6v-7.2A2.4 2.4 0 0 1 6.4 10H7V7.5a5 5 0 0 1 5-5z" fill="url(#g)"/><circle cx="12" cy="15" r="1.9" fill="#101114" opacity="0.55"/><rect x="11.2" y="15.8" width="1.6" height="3" rx="0.8" fill="#101114" opacity="0.55"/>',
    "settings": '<g fill="url(#g)">' + ''.join(f'<rect x="10.6" y="2.6" width="2.8" height="3.8" rx="1.2" transform="rotate({a} 12 12)"/>' for a in range(0,360,45)) + '<circle cx="12" cy="12" r="6.4"/></g><circle cx="12" cy="12" r="3" fill="#101114" opacity="0.5"/><circle cx="12" cy="12" r="3" fill="none" stroke="#fff" stroke-opacity="0.25"/>',
    "incognito": '<path d="M2.5 7.2A1.7 1.7 0 0 1 4.2 5.5h2.1a2 2 0 0 1 1.4.6l1.7 1.7h5.2l1.7-1.7a2 2 0 0 1 1.4-.6h2.1a1.7 1.7 0 0 1 1.2 2.9l-1.3 1.3c.2.5.3 1.1.3 1.7 0 3.3-2.7 6-6 6-2.2 0-4.1-1.2-5.1-3h-1.8c-1 1.8-2.9 3-5.1 3-3.3 0-6-2.7-6-6 0-.6.1-1.2.3-1.7L2.5 7.2z" fill="url(#g)"/><circle cx="8" cy="11.4" r="2.6" fill="#101114" opacity="0.45"/><circle cx="16" cy="11.4" r="2.6" fill="#101114" opacity="0.45"/><ellipse cx="7" cy="10.2" rx="1.1" ry="0.6" fill="#fff" opacity="0.5"/><ellipse cx="15" cy="10.2" rx="1.1" ry="0.6" fill="#fff" opacity="0.5"/>',
    "window": '<rect x="2.5" y="3.5" width="19" height="17" rx="3" fill="url(#g)"/><rect x="2.5" y="3.5" width="19" height="5.2" rx="3" fill="#fff" opacity="0.22"/><circle cx="6" cy="6.1" r="1.1" fill="#101114" opacity="0.5"/><circle cx="9.4" cy="6.1" r="1.1" fill="#101114" opacity="0.35"/><rect x="5.2" y="11.4" width="13.6" height="6.6" rx="1.6" fill="#101114" opacity="0.62"/>',
    "save": '<path d="M5 2.5h9.6L20 7.9V19a2.5 2.5 0 0 1-2.5 2.5h-12A2.5 2.5 0 0 1 3 19V5A2.5 2.5 0 0 1 5.5 2.5H5z" fill="url(#g)"/><rect x="7" y="3.8" width="7" height="5.4" rx="1" fill="#101114" opacity="0.4"/><rect x="6.6" y="13" width="10.8" height="7.4" rx="1.2" fill="#fff" opacity="0.85"/>',
    "print": '<rect x="6.5" y="2.5" width="11" height="6" rx="1.2" fill="url(#g)"/><path d="M5 8h14a3 3 0 0 1 3 3v5a2 2 0 0 1-2 2h-1.5v2.2A1.8 1.8 0 0 1 16.7 22H7.3a1.8 1.8 0 0 1-1.8-1.8V18H4a2 2 0 0 1-2-2v-5a3 3 0 0 1 3-3z" fill="url(#g)"/><rect x="7.2" y="14.6" width="9.6" height="5.8" rx="1" fill="#fff" opacity="0.9"/><rect x="8.6" y="16.2" width="6.8" height="1.1" rx="0.55" fill="#101114" opacity="0.45"/><rect x="8.6" y="18.2" width="4.6" height="1.1" rx="0.55" fill="#101114" opacity="0.35"/>',
    "image": '<rect x="2.5" y="2.5" width="19" height="19" rx="3.4" fill="url(#g)"/><circle cx="8.4" cy="8.2" r="2" fill="#fff" opacity="0.9"/><path d="M4 19.5 9.6 12l3.6 4.2 2.8-3.2 4 4.6a2 2 0 0 1-1.5 3.2H5.5A2 2 0 0 1 4 19.5z" fill="#101114" opacity="0.38"/>',
    "copy": '<rect x="8.5" y="8.5" width="12.5" height="13" rx="2.6" fill="url(#g)"/><path d="M15.5 8.5v-3A3 3 0 0 0 12.5 2.5h-7A3 3 0 0 0 2.5 5.5v10a3 3 0 0 0 3 3h3v-10z" fill="{d}"/>',
    "link": '<path d="M10.6 13.4a4.6 4.6 0 0 0 6.5 0l3-3a4.6 4.6 0 1 0-6.5-6.5l-1.7 1.7a1.7 1.7 0 1 0 2.4 2.4l1.7-1.7a1.2 1.2 0 0 1 1.7 1.7l-3 3a1.2 1.2 0 0 1-1.7 0 1.7 1.7 0 1 0-2.4 2.4zM13.4 10.6a4.6 4.6 0 0 0-6.5 0l-3 3a4.6 4.6 0 1 0 6.5 6.5l1.7-1.7a1.7 1.7 0 1 0-2.4-2.4l-1.7 1.7a1.2 1.2 0 0 1-1.7-1.7l3-3a1.2 1.2 0 0 1 1.7 0 1.7 1.7 0 1 0 2.4-2.4z" fill="url(#g)"/>',
    "star": '<path d="M12 2.6l2.9 5.9 6.5.9-4.7 4.6 1.1 6.4a1 1 0 0 1-1.5 1L12 18.4l-5.3 3a1 1 0 0 1-1.5-1l1.1-6.4L1.6 9.4l6.5-.9L11 2.6a1.1 1.1 0 0 1 1 0z" fill="none" stroke="url(#g)" stroke-width="2.2" stroke-linejoin="round"/>',
    "star_filled": '<path d="M12 2.4l3 6.1 6.7 1-4.9 4.7 1.2 6.7a1 1 0 0 1-1.5 1L12 19l-5.5 2.9a1 1 0 0 1-1.5-1l1.2-6.7-4.9-4.7 6.7-1 3-6.1a1.1 1.1 0 0 1 1 0z" fill="url(#g)"/><ellipse cx="10" cy="8" rx="3" ry="1.6" fill="#fff" opacity="0.28"/>',
    "sidebar": '<rect x="2.5" y="2.5" width="19" height="19" rx="3.4" fill="url(#g)"/><rect x="15.2" y="2.5" width="6.3" height="19" rx="3.4" fill="#101114" opacity="0.62"/><rect x="5.4" y="6" width="6.8" height="1.7" rx="0.85" fill="#fff" opacity="0.75"/><rect x="5.4" y="10" width="6.8" height="1.7" rx="0.85" fill="#fff" opacity="0.5"/><rect x="5.4" y="14" width="4.8" height="1.7" rx="0.85" fill="#fff" opacity="0.35"/>',
    "devtools": '<path d="M8.7 5.2a1.7 1.7 0 0 1 0 2.4L4.4 12l4.3 4.4a1.7 1.7 0 1 1-2.4 2.4L.9 13.2a1.7 1.7 0 0 1 0-2.4l5.4-5.6a1.7 1.7 0 0 1 2.4 0zM15.3 5.2a1.7 1.7 0 0 1 2.4 0l5.4 5.6a1.7 1.7 0 0 1 0 2.4l-5.4 5.6a1.7 1.7 0 1 1-2.4-2.4l4.3-4.4-4.3-4.4a1.7 1.7 0 0 1 0-2.4z" fill="url(#g)"/>',
    "search": '<circle cx="10.8" cy="10.8" r="6.6" fill="none" stroke="url(#g)" stroke-width="3.2"/><path d="M15.8 15.8 20.6 20.6a1.9 1.9 0 1 0 2.7-2.7l-4.8-4.8a1.9 1.9 0 1 0-2.7 2.7z" fill="url(#g)"/><ellipse cx="8.4" cy="7.8" rx="2.2" ry="1.2" fill="#fff" opacity="0.35"/>',
    "command": '<path d="M18 3a3 3 0 0 0-3 3v12a3 3 0 0 0 6 0 3 3 0 0 0-3-3H6a3 3 0 0 0 0 6 3 3 0 0 0 3-3V6a3 3 0 0 0-6 0 3 3 0 0 0 3 3h12a3 3 0 0 0 0-6z" fill="none" stroke="url(#g)" stroke-width="2.7"/>',
    "shield": '<path d="M12 1.8 20.5 5v6.2c0 5.4-3.6 9.3-8.5 11-4.9-1.7-8.5-5.6-8.5-11V5L12 1.8z" fill="url(#g)"/><path d="M12 4 18 6.3v4.9c0 4-2.6 7-6 8.4-3.4-1.4-6-4.4-6-8.4V6.3L12 4z" fill="#fff" opacity="0.16"/><path d="m8.6 11.8 2.3 2.3 4.5-4.8a1.5 1.5 0 1 1 2.2 2L12 16.9a1.5 1.5 0 0 1-2.1 0l-3.4-3.4a1.5 1.5 0 1 1 2.1-1.7z" fill="#fff"/>',
    "download": '<path d="M12 2.5a1.8 1.8 0 0 1 1.8 1.8v8l2.6-2.6a1.8 1.8 0 1 1 2.5 2.5l-5.6 5.6a1.8 1.8 0 0 1-2.6 0l-5.6-5.6a1.8 1.8 0 1 1 2.5-2.5l2.6 2.6v-8A1.8 1.8 0 0 1 12 2.5z" fill="url(#g)"/><path d="M3.5 16.5a1.8 1.8 0 0 1 1.8 1.8v.9h13.4v-.9a1.8 1.8 0 1 1 3.6 0V20a2.3 2.3 0 0 1-2.3 2.3H4A2.3 2.3 0 0 1 1.7 20v-1.7a1.8 1.8 0 0 1 1.8-1.8z" fill="url(#g)"/>',
    "close": '<path d="M7 4.8 12 9.8l5-5a1.8 1.8 0 1 1 2.5 2.5l-5 5 5 5A1.8 1.8 0 1 1 17 19.8l-5-5-5 5A1.8 1.8 0 1 1 4.5 17.3l5-5-5-5A1.8 1.8 0 1 1 7 4.8z" fill="url(#g)"/>',
    "up": '<path d="M12 5.2 20 13a1.7 1.7 0 1 1-2.4 2.4L12 10l-5.6 5.4A1.7 1.7 0 1 1 4 13l8-7.8z" fill="url(#g)"/>',
    "down": '<path d="M12 18.8 4 11a1.7 1.7 0 1 1 2.4-2.4L12 14l5.6-5.4A1.7 1.7 0 1 1 20 11l-8 7.8z" fill="url(#g)"/>',
    "inspect": '<rect x="2.5" y="2.5" width="19" height="19" rx="3.4" fill="url(#g)"/><path d="M10 6.5 17.5 14l-3.8.4 1.8 3.9a1.4 1.4 0 0 1-2.5 1.2l-1.8-3.9-2.9 2.6a1.4 1.4 0 0 1-2.3-1.2L10 6.5z" fill="#fff"/>',
    "code": '<path d="M6 2.5h7.6L20 8.9V19a2.5 2.5 0 0 1-2.5 2.5h-12A2.5 2.5 0 0 1 3 19V5A2.5 2.5 0 0 1 5.5 2.5H6z" fill="url(#g)"/><path d="M13.5 2.5v5a1.5 1.5 0 0 0 1.5 1.5h5" fill="#fff" opacity="0.35"/><path d="m9.7 12.3-2.2 2.2 2.2 2.2a1.5 1.5 0 1 1-2.1 2.1l-3.3-3.3a1.5 1.5 0 0 1 0-2.1l3.3-3.3a1.5 1.5 0 1 1 2.1 2.1zM14.3 12.3a1.5 1.5 0 1 1 2.1-2.1l3.3 3.3a1.5 1.5 0 0 1 0 2.1l-3.3 3.3a1.5 1.5 0 1 1-2.1-2.1l2.2-2.2-2.2-2.2z" fill="#fff"/>',
    "cut": '<path d="M20.6 3.4a1.6 1.6 0 0 1-.5 2.2L9.4 12.8a4.5 4.5 0 1 1-2-1.9l11-7.5a1.6 1.6 0 0 1 2.2 0zM9.4 11.2l10.7 7.2a1.6 1.6 0 1 1-1.7 2.7l-11-7.5a4.5 4.5 0 1 1 2-2.4z" fill="url(#g)"/><circle cx="6" cy="6" r="1.5" fill="#101114" opacity="0.45"/><circle cx="6" cy="18" r="1.5" fill="#101114" opacity="0.45"/>',
    "paste": '<path d="M16.5 4.5h2A3 3 0 0 1 21.5 7.5v11a3 3 0 0 1-3 3h-13a3 3 0 0 1-3-3v-11a3 3 0 0 1 3-3h2" fill="url(#g)"/><rect x="7.5" y="2" width="9" height="5" rx="2" fill="url(#g)"/><rect x="6.4" y="10" width="11.2" height="1.8" rx="0.9" fill="#fff" opacity="0.7"/><rect x="6.4" y="13.6" width="8.4" height="1.8" rx="0.9" fill="#fff" opacity="0.5"/>',
    "plus": '<path d="M12 3a1.9 1.9 0 0 1 1.9 1.9v5.2h5.2A1.9 1.9 0 1 1 19.1 14h-5.2v5.1A1.9 1.9 0 1 1 10.1 19.1V14H4.9A1.9 1.9 0 1 1 4.9 10.1h5.2V4.9A1.9 1.9 0 0 1 12 3z" fill="url(#g)"/>',
    "reader": '<path d="M11 5.2C9.8 3.8 7.8 3 5.4 3H3.2A1.2 1.2 0 0 0 2 4.2v15a1.2 1.2 0 0 0 1.4 1.2c2.4-.5 5-.5 7.6.7V5.2zM13 5.2v15.9c2.6-1.2 5.2-1.2 7.6-.7A1.2 1.2 0 0 0 22 19.2v-15A1.2 1.2 0 0 0 20.8 3h-2.2c-2.4 0-4.4.8-5.6 2.2z" fill="url(#g)"/><path d="M5 7h4M5 10.5h4M15 7h4M15 10.5h4" stroke="#fff" stroke-opacity="0.55" stroke-width="1.5" stroke-linecap="round"/>',
    "split": '<rect x="2.5" y="2.5" width="19" height="19" rx="3.4" fill="url(#g)"/><rect x="12.8" y="2.5" width="8.7" height="19" rx="3.4" fill="#101114" opacity="0.62"/><rect x="5.2" y="6" width="5" height="1.7" rx="0.85" fill="#fff" opacity="0.75"/><rect x="5.2" y="10" width="5" height="1.7" rx="0.85" fill="#fff" opacity="0.5"/>',
    "camera": '<path d="M8.2 4.5 9.7 2.8A2 2 0 0 1 11.2 2h1.6a2 2 0 0 1 1.5.8l1.5 1.7h3.4A3.3 3.3 0 0 1 22.5 7.8v10.4a3.3 3.3 0 0 1-3.3 3.3H4.8a3.3 3.3 0 0 1-3.3-3.3V7.8a3.3 3.3 0 0 1 3.3-3.3h3.4z" fill="url(#g)"/><circle cx="12" cy="13" r="4.6" fill="#101114" opacity="0.5"/><circle cx="12" cy="13" r="3.2" fill="#fff" opacity="0.28"/><circle cx="10.7" cy="11.7" r="1.1" fill="#fff" opacity="0.85"/><circle cx="19" cy="7.6" r="1" fill="#fff" opacity="0.8"/>',
    "volume_on": '<path d="M11.5 3.6a1.6 1.6 0 0 1 2.5 1.3v14.2a1.6 1.6 0 0 1-2.5 1.3L6.8 16H3.6A1.6 1.6 0 0 1 2 14.4V9.6A1.6 1.6 0 0 1 3.6 8h3.2l4.7-4.4z" fill="url(#g)"/><path d="M16.8 8.6a4.8 4.8 0 0 1 0 6.8M19.4 6a8.4 8.4 0 0 1 0 12" fill="none" stroke="url(#g)" stroke-width="2.6" stroke-linecap="round"/>',
    "volume_off": '<path d="M11.5 3.6a1.6 1.6 0 0 1 2.5 1.3v14.2a1.6 1.6 0 0 1-2.5 1.3L6.8 16H3.6A1.6 1.6 0 0 1 2 14.4V9.6A1.6 1.6 0 0 1 3.6 8h3.2l4.7-4.4z" fill="url(#g)"/><path d="m21.5 9.5-5 5m0-5 5 5" stroke="url(#g)" stroke-width="2.8" stroke-linecap="round"/>',
}


def _shade(hex_colour: str, factor: float) -> str:
    """Lighten (factor>1) or darken a #RRGGBB colour."""
    value = (hex_colour or "#F5F5F7").lstrip("#")
    if len(value) != 6:
        return hex_colour
    try:
        r, g, b = (int(value[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return hex_colour
    def channel(v: int) -> int:
        if factor >= 1:
            return min(255, int(v + (255 - v) * min(1.0, factor - 1)))
        return max(0, int(v * factor))
    return "#{:02X}{:02X}{:02X}".format(channel(r), channel(g), channel(b))


def _render_icon_pixmap(inner: str, colour: str, size: int, opacity: float = 1.0) -> QPixmap:
    light = _shade(colour, 1.35)
    dark = _shade(colour, 0.72)
    body = inner.format(c=colour, l=light, d=dark)
    shadow = inner.format(c="#000000", l="#000000", d="#000000").replace(
        "url(#g)", "#000000"
    )
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
        '<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0" stop-color="{light}"/>'
        f'<stop offset="0.55" stop-color="{colour}"/>'
        f'<stop offset="1" stop-color="{dark}"/>'
        '</linearGradient></defs>'
        f'<g transform="translate(0 0.8)" opacity="0.30">{shadow}</g>'
        f'<g opacity="{opacity}">{body}</g>'
        '</svg>'
    )
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    px_size = size * 3  # 3x for crisp HiDPI + downscale smoothness
    pixmap = QPixmap(px_size, px_size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    renderer.render(painter)
    painter.end()
    pixmap.setDevicePixelRatio(3.0)
    return pixmap


def make_svg_icon(icon_name: str, color: str, size: int = 20) -> QIcon:
    """Rich filled icon with gradient, depth shadow and states.

    Normal = requested colour, Active/Selected = lifted shade,
    Disabled = faded grey. All states pre-rendered so hover/press
    never re-renders SVG on the UI thread."""
    if icon_name not in _ICON_PATHS:
        return QIcon()
    inner = _ICON_PATHS[icon_name]
    icon = QIcon()
    icon.addPixmap(_render_icon_pixmap(inner, color, size),
                   QIcon.Mode.Normal, QIcon.State.Off)
    icon.addPixmap(_render_icon_pixmap(inner, _shade(color, 1.22), size),
                   QIcon.Mode.Active, QIcon.State.Off)
    icon.addPixmap(_render_icon_pixmap(inner, _shade(color, 1.12), size),
                   QIcon.Mode.Selected, QIcon.State.On)
    icon.addPixmap(_render_icon_pixmap(inner, "#8E8E93", size, opacity=0.45),
                   QIcon.Mode.Disabled, QIcon.State.Off)
    return icon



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

    def _rgba(hex_color: str, alpha: float) -> str:
        h = hex_color.lstrip("#")
        r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
        return f"rgba({r}, {g}, {b}, {alpha})"

    close_hover_bg = _rgba(accent, 0.16)
    close_pressed_bg = _rgba(accent, 0.30)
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

    QAbstractItemView#OmniboxPopup {{
        background-color: {palette['panel']};
        color: {palette['text']};
        border: 1px solid {palette['border']};
        border-radius: 12px;
        padding: 6px;
        outline: none;
    }}
    QAbstractItemView#OmniboxPopup::item {{
        border-radius: 8px;
        padding: 8px 11px;
    }}
    QAbstractItemView#OmniboxPopup::item:selected {{
        background-color: {hover_bg};
        color: {palette['text']};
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
        padding: 7px 8px 7px 12px;
        margin: 5px 2px;
        /* Tabs cap at a comfortable reading width and shrink gracefully
           to favicon + short title + close X when many are open. */
        min-width: 64px;
        max-width: 216px;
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
    QPushButton#TabAudioBtn {{
        background-color: transparent;
        border: none;
        border-radius: 9px;
        padding: 2px;
        margin: 0px;
    }}
    QPushButton#TabAudioBtn:hover {{ background-color: {hover_bg}; }}
    /* Tab close: generous circular hit target, soft red hover disc,
       deeper press state, visible keyboard focus ring. */
    QPushButton#TabCloseBtn {{
        background-color: transparent;
        border: 1px solid transparent;
        border-radius: 11px;
        padding: 0px;
        margin: 0px;
    }}
    QPushButton#TabCloseBtn:hover {{
        background-color: {close_hover_bg};
        border-color: {close_hover_bg};
    }}
    QPushButton#TabCloseBtn:pressed {{
        background-color: {close_pressed_bg};
        border-color: {close_pressed_bg};
    }}
    QPushButton#TabCloseBtn:focus {{
        border-color: {accent};
        background-color: {close_hover_bg};
    }}

    /* DevTools header: our own close X (the frontend X is dead in
       QtWebEngine — owner report 2026-12-30). */
    QWidget#DevToolsPanel {{
        background-color: {palette['panel']};
        border-top: 1px solid {palette['border']};
    }}
    QLabel#DevToolsTitle {{ font-weight: 700; font-size: 9.5pt; }}
    QPushButton#DevToolsCloseBtn {{
        background-color: transparent;
        border: 1px solid transparent;
        border-radius: 8px;
        color: {palette['text']};
        font-size: 11pt;
        padding: 0px;
    }}
    QPushButton#DevToolsCloseBtn:hover {{
        background-color: {close_hover_bg};
        color: {accent};
    }}
    QPushButton#DevToolsCloseBtn:pressed {{
        background-color: {close_pressed_bg};
    }}
    QPushButton#DevToolsCloseBtn:focus {{ border-color: {accent}; }}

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
