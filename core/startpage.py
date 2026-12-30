"""Start page generation and navigation URL parsing for arkBrowse."""

from __future__ import annotations

import base64
import html as html_lib
from urllib.parse import quote_plus
from PyQt6.QtCore import QUrl, QUrlQuery

from .config import (
    INCOGNITO_ACCENT,
    SEARCH_ENGINES,
    resource_path,
)
from .urltools import classify_omnibox_text, looks_like_url_text, validate_stored_url

def looks_like_url(text: str, *, from_search_bridge: bool = False) -> bool:
    """Check if omnibox text looks like a URL or domain rather than a search."""
    return looks_like_url_text(text, from_search_bridge=from_search_bridge)


def build_navigation_url(
    text: str, search_engine: str, *, from_search_bridge: bool = False
) -> QUrl:
    """Turn omnibox text into a QUrl (address or search query).

    Bare local/LAN addresses default to http://, public addresses to
    https://, invalid ports and dangerous schemes become a search.
    """
    text = text.strip()
    classified = classify_omnibox_text(text, from_search_bridge=from_search_bridge)
    if classified is not None:
        return QUrl(classified)
    base_url = SEARCH_ENGINES.get(search_engine, SEARCH_ENGINES["Google"])
    return QUrl(base_url + quote_plus(text))


def parse_search_pseudo_url(url: QUrl, search_engine: str) -> QUrl | None:
    """Parse arkbrowse://search?q=... pseudo-URL into a target navigation URL.

    The query is classified with the restricted bridge scheme allowlist,
    so file:/javascript:/data: typed into the start-page search box can
    only ever become a web search, never a local/dangerous navigation.
    Callers must additionally verify the requesting page is the start
    page (origin check in ArkWebEnginePage.acceptNavigationRequest).
    """
    if url.scheme() == "arkbrowse" and url.host() == "search":
        query_text = QUrlQuery(url).queryItemValue(
            "q", QUrl.ComponentFormattingOption.FullyDecoded
        )
        return build_navigation_url(query_text, search_engine, from_search_bridge=True)
    return None


_LOGO_BASE64_CACHE: str | None = None
_BRAND_ICON_CACHE: str | None = None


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


def _brand_icon_base64() -> str:
    """Red shield logo for the start page. Uses the pre-sized
    icon_256.png asset (no runtime image resizing on first tab)."""
    global _BRAND_ICON_CACHE
    if _BRAND_ICON_CACHE is None:
        _BRAND_ICON_CACHE = ""
        for name in ("icon_256.png", "icon_512.png", "logo.png"):
            try:
                with open(resource_path(name), "rb") as f:
                    _BRAND_ICON_CACHE = base64.b64encode(f.read()).decode("ascii")
                break
            except OSError:
                continue
    return _BRAND_ICON_CACHE



def build_start_page_html(
    palette: dict,
    search_engine: str,
    incognito: bool = False,
    bookmarks: list[dict] | None = None,
    blocked_count: int = 0,
    https_count: int = 0,
) -> str:
    """Apple-like start page: centred red shield, quiet typography,
    soft search pill and live privacy pills."""
    accent = INCOGNITO_ACCENT if incognito else palette["accent"]
    icon_b64 = _brand_icon_base64()
    icon_html = (
        f'<img class="brand-icon" src="data:image/png;base64,{icon_b64}" alt="arkBrowse">'
        if icon_b64 else ""
    )
    incognito_note = (
        '<div class="incognito-note">Private window &mdash; history, cookies '
        "and site data are kept in memory only</div>"
        if incognito else ""
    )
    safe_engine = html_lib.escape(search_engine)
    engine_origin = ""
    engine_url = SEARCH_ENGINES.get(search_engine, "")
    parsed = QUrl(engine_url)
    if parsed.scheme() in ("http", "https") and parsed.host():
        engine_origin = f"{parsed.scheme()}://{parsed.host()}"
    # Owner direction 2026-12-30: no favourite-site blocks on the
    # start page (not professional). Bookmarks live in the sidebar
    # and omnibox suggestions; the parameter stays for API compat.
    _ = bookmarks

    return f"""<!DOCTYPE html>
<html lang="en" dir="ltr">
<head>
<meta charset="utf-8">
<title>New Tab</title>
<style>
  * {{ box-sizing: border-box; }}
  html, body {{
    margin: 0; height: 100%;
    background: {palette['bg']};
    color: {palette['text']};
    font-family: "Segoe UI", "Inter", "Helvetica Neue", Arial, sans-serif;
    overflow: hidden;
    -webkit-font-smoothing: antialiased;
  }}
  body::before {{
    content: ""; position: fixed; inset: 0;
    background: radial-gradient(560px 380px at 50% 30%, {accent}14 0%, transparent 70%);
    pointer-events: none;
  }}
  .wrap {{
    position: relative; display: flex; flex-direction: column;
    align-items: center; justify-content: center; height: 100%;
    padding: 32px 24px 56px;
    animation: fadeUp 0.45s cubic-bezier(0.16, 1, 0.3, 1) forwards;
  }}
  @keyframes fadeUp {{
    from {{ opacity: 0; transform: translateY(8px); }}
    to {{ opacity: 1; transform: translateY(0); }}
  }}
  .brand {{ text-align: center; user-select: none; margin-bottom: 30px; }}
  .brand-icon {{
    width: 92px; height: 92px; border-radius: 24px;
    box-shadow: 0 18px 44px rgba(0,0,0,0.42), 0 0 0 1px {palette['border']};
  }}
  .brand-wordmark {{
    margin-top: 18px; font-size: 40px; font-weight: 700;
    letter-spacing: -1px; line-height: 1.05;
  }}
  .wm-browse {{ color: {accent}; }}
  .tagline {{
    color: {palette['text_dim']}; margin-top: 9px;
    font-size: 14px; font-weight: 400; letter-spacing: 0.1px;
  }}
  form {{ width: 620px; max-width: 92vw; }}
  .search-box {{ position: relative; display: flex; align-items: center; }}
  input[type="text"] {{
    width: 100%; padding: 16px 52px 16px 24px; font-size: 16px;
    border-radius: 999px; border: 1px solid {palette['border']};
    outline: none; background: {palette['panel']}; color: {palette['text']};
    box-shadow: 0 10px 34px rgba(0,0,0,0.24);
    transition: border-color 0.2s ease, box-shadow 0.2s ease;
  }}
  input[type="text"]::placeholder {{ color: {palette['text_dim']}; }}
  input[type="text"]:hover {{ border-color: {palette['text_dim']}; }}
  input[type="text"]:focus {{
    border-color: {accent};
    box-shadow: 0 0 0 4px {accent}26, 0 14px 38px rgba(0,0,0,0.30);
  }}
  .search-btn {{
    position: absolute; right: 10px; width: 38px; height: 38px;
    background: {accent}; border: none; color: #fff; cursor: pointer;
    border-radius: 50%; display: flex; align-items: center; justify-content: center;
    transition: transform 0.15s ease, opacity 0.15s ease;
  }}
  .search-btn:hover {{ opacity: 0.9; }}
  .search-btn:active {{ transform: scale(0.94); }}
  .status-pills {{
    display: flex; gap: 8px; margin-top: 22px;
    flex-wrap: wrap; justify-content: center;
  }}
  .pill {{
    font-size: 12px; font-weight: 500; color: {palette['text_dim']};
    background: {palette['panel']}; border: 1px solid {palette['border']};
    border-radius: 999px; padding: 6px 14px;
    display: inline-flex; align-items: center; gap: 7px;
  }}
  .dot {{ width: 6px; height: 6px; border-radius: 50%; background: {accent}; }}
  .incognito-note {{
    color: {accent}; margin-top: 16px; font-size: 12.5px; font-weight: 600;
  }}
  .shortcuts-hint {{
    margin-top: 34px; font-size: 11.5px; color: {palette['text_dim']};
  }}
  kbd {{
    background: {palette['panel']}; border: 1px solid {palette['border']};
    border-radius: 5px; padding: 2px 6px;
    font-family: Consolas, monospace; font-size: 10.5px;
  }}
  .footer {{
    position: absolute; bottom: 18px; color: {palette['text_dim']};
    font-size: 11.5px; letter-spacing: 0.3px; user-select: none;
  }}
</style>
</head>
<body>
  <div class="wrap">
    <div class="brand">
      {icon_html}
      <div class="brand-wordmark"><span>ark</span><span class="wm-browse">Browse</span></div>
      <div class="tagline">A modern gateway to a safer web</div>
    </div>
    <form id="ark-search-form">
      <div class="search-box">
        <input type="text" id="ark-search-input" autofocus
               placeholder="Search {safe_engine} or enter a website address">
        <button type="submit" class="search-btn" title="Search" aria-label="Search">
          <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round">
            <circle cx="11" cy="11" r="7"></circle>
            <line x1="21" y1="21" x2="16.65" y2="16.65"></line>
          </svg>
        </button>
      </div>
    </form>
    <div class="status-pills">
      <span class="pill"><span class="dot"></span>Memory-only privacy</span>
      <span class="pill"><span class="dot"></span><span id="ark-pill-blocked">{blocked_count} blocked requests</span></span>
      <span class="pill"><span class="dot"></span><span id="ark-pill-https">{https_count} HTTPS upgrades</span></span>
    </div>
    {incognito_note}
    <div class="shortcuts-hint">
      <kbd>Ctrl+K</kbd> Commands &nbsp;&middot;&nbsp;
      <kbd>Ctrl+B</kbd> Sidebar &nbsp;&middot;&nbsp;
      <kbd>Alt+S</kbd> Split view &nbsp;&middot;&nbsp;
      <kbd>F12</kbd> DevTools
    </div>
    <div class="footer">ARK Ecosystem</div>
  </div>
  <script>
    var input = document.getElementById('ark-search-input');
    // Warm the search connection only after the user shows intent
    // (focus/typing), never on page load: faster search, no silent
    // pre-connect to a third party from an idle new-tab page.
    var warmed = false;
    function warmSearch() {{
      if (warmed || !'{engine_origin}') return;
      warmed = true;
      var link = document.createElement('link');
      link.rel = 'preconnect';
      link.href = '{engine_origin}';
      document.head.appendChild(link);
    }}
    input.addEventListener('focus', warmSearch);
    input.addEventListener('input', warmSearch);
    document.getElementById('ark-search-form').addEventListener('submit', function (e) {{
      e.preventDefault();
      var q = input.value.trim();
      if (!q) return;
      window.location.href = 'arkbrowse://search?q=' + encodeURIComponent(q);
    }});
  </script>
</body>
</html>"""
