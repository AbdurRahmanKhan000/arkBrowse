"""Start page generation and navigation URL parsing for arkBrowse."""

from __future__ import annotations

import base64
import html as html_lib
import ipaddress
import re
from urllib.parse import quote_plus
from PyQt6.QtCore import QUrl, QUrlQuery

from .config import (
    INCOGNITO_ACCENT,
    SEARCH_ENGINES,
    resource_path,
)

_HOSTNAME_RE = re.compile(
    r"^(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+"
    r"(?:[a-zA-Z]{2,63}|local)(?::[0-9]{1,5})?(?:[/?#].*)?$",
    re.IGNORECASE,
)
_LOCALHOST_RE = re.compile(
    r"^localhost(?::[0-9]{1,5})?(?:[/?#].*)?$", re.IGNORECASE
)
_BRACKETED_IPV6_RE = re.compile(
    r"^\[[0-9a-fA-F:.%]+\](?::[0-9]{1,5})?(?:[/?#].*)?$"
)


def looks_like_url(text: str) -> bool:
    """Check if omnibox text looks like a URL or domain rather than a search."""
    text = text.strip()
    if not text or " " in text:
        return False
    if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", text):
        return True
    try:
        ipaddress.ip_address(text)
        return True
    except ValueError:
        pass
    if _LOCALHOST_RE.match(text):
        return True
    if text.lower().startswith("www."):
        return True
    host_part = re.split(r"[/?#]", text, maxsplit=1)[0]
    host_without_port = host_part.rsplit(":", 1)[0] if ":" in host_part else host_part
    try:
        ipaddress.ip_address(host_without_port.strip("[]"))
        return True
    except ValueError:
        pass
    if _BRACKETED_IPV6_RE.match(text):
        return True
    if _HOSTNAME_RE.match(text):
        return True
    return False


def build_navigation_url(text: str, search_engine: str) -> QUrl:
    """Turn omnibox text into a QUrl (upgraded address or search query)."""
    text = text.strip()
    if looks_like_url(text):
        if not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", text):
            host_part = re.split(r"[/?#]", text, maxsplit=1)[0]
            try:
                address = ipaddress.ip_address(host_part)
                if address.version == 6:
                    text = f"[{host_part}]" + text[len(host_part):]
            except ValueError:
                pass
            text = "https://" + text
        return QUrl(text)

    base_url = SEARCH_ENGINES.get(search_engine, SEARCH_ENGINES["Google"])
    return QUrl(base_url + quote_plus(text))


def parse_search_pseudo_url(url: QUrl, search_engine: str) -> QUrl | None:
    """Parse arkbrowse://search?q=... pseudo-URL into a target navigation URL."""
    if url.scheme() == "arkbrowse" and url.host() == "search":
        query_text = QUrlQuery(url).queryItemValue(
            "q", QUrl.ComponentFormattingOption.FullyDecoded
        )
        return build_navigation_url(query_text, search_engine)
    return None


_LOGO_BASE64_CACHE: str | None = None


def _logo_base64() -> str:
    """Encode logo.png as base64 (kept for backwards compatibility)."""
    global _LOGO_BASE64_CACHE
    if _LOGO_BASE64_CACHE is None:
        logo_path = resource_path("logo.png")
        try:
            with open(logo_path, "rb") as f:
                _LOGO_BASE64_CACHE = base64.b64encode(f.read()).decode("ascii")
        except OSError:
            _LOGO_BASE64_CACHE = ""
    return _LOGO_BASE64_CACHE


def build_start_page_html(
    palette: dict,
    search_engine: str,
    incognito: bool = False,
    bookmarks: list[dict] | None = None,
    blocked_count: int = 0,
    https_count: int = 0,
) -> str:
    """Build the clean, developer-first HTML5/CSS3/JS New Tab start page."""
    accent = INCOGNITO_ACCENT if incognito else palette["accent"]
    accent_hover = accent if incognito else palette["accent_hover"]

    # Crisp, theme-adaptive geometric SVG brand mark (shield + code chevrons)
    brand_html = f"""
    <div class="brand">
      <svg class="brand-icon" viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
        <defs>
          <linearGradient id="arkGrad" x1="8" y1="6" x2="56" y2="58" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stop-color="{accent}"/>
            <stop offset="100%" stop-color="{accent_hover}"/>
          </linearGradient>
        </defs>
        <path d="M32 5L54 13.5V30.5C54 44.5 44.5 54.5 32 59C19.5 54.5 10 44.5 10 30.5V13.5L32 5Z"
              fill="{palette['panel']}" stroke="url(#arkGrad)" stroke-width="2.6" stroke-linejoin="round"/>
        <path d="M24 26L18 32L24 38" stroke="url(#arkGrad)" stroke-width="2.6"
              stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M40 26L46 32L40 38" stroke="url(#arkGrad)" stroke-width="2.6"
              stroke-linecap="round" stroke-linejoin="round"/>
        <circle cx="32" cy="30" r="3.4" fill="url(#arkGrad)"/>
        <path d="M32 33.4V39" stroke="url(#arkGrad)" stroke-width="2.6" stroke-linecap="round"/>
      </svg>
      <div class="brand-wordmark">
        <span class="wm-ark">ark</span><span class="wm-browse">Browse</span>
      </div>
    </div>
    """

    incognito_note = ""
    if incognito:
        incognito_note = (
            '<div class="incognito-note">'
            "Incognito Mode \u2014 Ephemeral session with isolated memory"
            "</div>"
        )

    safe_engine = html_lib.escape(search_engine)

    return f"""<!DOCTYPE html>
<html lang="en" dir="ltr">
<head>
<meta charset="utf-8">
<title>New Tab</title>
<style>
  * {{ box-sizing: border-box; }}
  html, body {{
    margin: 0;
    height: 100%;
    background: {palette['bg']};
    color: {palette['text']};
    font-family: "Segoe UI", "Inter", "Helvetica Neue", Arial, sans-serif;
    overflow: hidden;
  }}
  body::before {{
    content: "";
    position: fixed;
    inset: -30%;
    background: radial-gradient(circle at 50% 38%, {accent}16 0%, transparent 50%);
    pointer-events: none;
    z-index: 0;
  }}
  .wrap {{
    position: relative;
    z-index: 1;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    height: 100%;
    padding: 24px;
    animation: fadeUp 0.34s cubic-bezier(0.16, 1, 0.3, 1) forwards;
  }}
  @keyframes fadeUp {{
    from {{ opacity: 0; transform: translateY(10px); }}
    to {{ opacity: 1; transform: translateY(0); }}
  }}
  .brand {{
    display: flex;
    align-items: center;
    gap: 16px;
    margin-bottom: 28px;
    user-select: none;
  }}
  .brand-icon {{
    width: 60px;
    height: 60px;
    filter: drop-shadow(0 6px 20px {accent}33);
    transition: transform 0.25s cubic-bezier(0.16, 1, 0.3, 1);
  }}
  .brand:hover .brand-icon {{
    transform: scale(1.06);
  }}
  .brand-wordmark {{
    font-size: 36px;
    font-weight: 700;
    letter-spacing: -0.6px;
  }}
  .wm-ark {{
    color: {palette['text']};
  }}
  .wm-browse {{
    color: {accent};
  }}
  form {{
    width: 600px;
    max-width: 92vw;
    position: relative;
  }}
  .search-box {{
    position: relative;
    display: flex;
    align-items: center;
  }}
  input[type="text"] {{
    width: 100%;
    padding: 15px 48px 15px 22px;
    font-size: 15.5px;
    border-radius: 28px;
    border: 1.5px solid {palette['border']};
    outline: none;
    background: {palette['panel']};
    color: {palette['text']};
    box-shadow: 0 8px 28px rgba(0, 0, 0, 0.22);
    transition: border-color 0.2s ease, box-shadow 0.2s ease, background 0.2s ease;
  }}
  input[type="text"]:hover {{
    border-color: {palette['text_dim']};
  }}
  input[type="text"]:focus {{
    border-color: {accent};
    background: {palette['elevated']};
    box-shadow: 0 0 0 3px {accent}28, 0 12px 32px rgba(0, 0, 0, 0.32);
  }}
  .search-btn {{
    position: absolute;
    right: 12px;
    background: transparent;
    border: none;
    color: {palette['text_dim']};
    cursor: pointer;
    padding: 7px;
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    transition: color 0.18s ease, background 0.18s ease;
  }}
  .search-btn:hover {{
    color: {accent};
    background: {palette['elevated']};
  }}
  .tagline {{
    color: {palette['text_dim']};
    margin-top: 16px;
    font-size: 13px;
    letter-spacing: 0.35px;
  }}
  .status-pills {{
    display: flex;
    gap: 10px;
    margin-top: 16px;
    flex-wrap: wrap;
    justify-content: center;
  }}
  .pill {{
    font-size: 11.5px;
    font-weight: 600;
    color: {palette['text_dim']};
    background: {palette['panel']};
    border: 1px solid {palette['border']};
    border-radius: 999px;
    padding: 5px 13px;
    display: inline-flex;
    align-items: center;
    gap: 7px;
  }}
  .dot {{
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: {accent};
  }}
  .incognito-note {{
    color: {accent};
    margin-top: 14px;
    font-size: 12px;
    font-weight: 600;
  }}
  .shortcuts-hint {{
    margin-top: 22px;
    font-size: 11.5px;
    color: {palette['text_dim']};
    opacity: 0.8;
  }}
  kbd {{
    background: {palette['panel']};
    border: 1px solid {palette['border']};
    border-radius: 4px;
    padding: 2px 6px;
    font-family: Consolas, monospace;
    font-size: 10.5px;
  }}
  .footer {{
    position: absolute;
    bottom: 16px;
    color: {palette['text_dim']};
    font-size: 11px;
    letter-spacing: 0.5px;
    opacity: 0.7;
    user-select: none;
  }}
</style>
</head>
<body>
  <div class="wrap">
    {brand_html}
    <form id="ark-search-form">
      <div class="search-box">
        <input type="text" id="ark-search-input" autofocus
               placeholder="Search {safe_engine} or type a web address">
        <button type="submit" class="search-btn" title="Search">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round">
            <circle cx="11" cy="11" r="7"></circle>
            <line x1="21" y1="21" x2="16.65" y2="16.65"></line>
          </svg>
        </button>
      </div>
    </form>
    <div class="tagline">A Modern Gateway to a Safer Web</div>
    <div class="status-pills">
      <span class="pill"><span class="dot"></span>Memory-Only Privacy</span>
      <span class="pill"><span class="dot"></span>{blocked_count} Trackers Blocked</span>
      <span class="pill"><span class="dot"></span>{https_count} HTTPS Upgrades</span>
    </div>
    {incognito_note}
    <div class="shortcuts-hint">
      <kbd>Ctrl+K</kbd> Command Palette &nbsp;&bull;&nbsp;
      <kbd>Ctrl+B</kbd> Sidebar &nbsp;&bull;&nbsp;
      <kbd>Ctrl+F</kbd> Find &nbsp;&bull;&nbsp;
      <kbd>F12</kbd> DevTools
    </div>
    <div class="footer">Developed by ARK Ecosystem</div>
  </div>
  <script>
    document.getElementById('ark-search-form').addEventListener('submit', function (e) {{
      e.preventDefault();
      var q = document.getElementById('ark-search-input').value.trim();
      if (!q) return;
      window.location.href = 'arkbrowse://search?q=' + encodeURIComponent(q);
    }});
  </script>
</body>
</html>"""
