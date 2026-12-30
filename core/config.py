"""Configuration constants and path resolution for arkBrowse."""

from __future__ import annotations

import os
import sys

APP_NAME = "arkBrowse"
APP_VERSION = "2.2.0"
ORG_NAME = "arkBrowse"
SETTINGS_VERSION = 3

NEW_TAB_URL = "arkbrowse://newtab"

# Explicit LTR English Accept-Language and clean Chromium User-Agent so sites
# like YouTube, LinkedIn, and Facebook render in standard Left-to-Right layout
# instead of falling back to regional RTL or legacy views.
DEFAULT_ACCEPT_LANGUAGE = "en-US,en;q=0.9"
DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/140.0.0.0 Safari/537.36"
)


def build_user_agent(chromium_version: str = "", platform: str | None = None) -> str:
    """Chrome-style UA aligned to the real QtWebEngine Chromium major.

    Phase 3: a UA claiming a different Chrome major (or a different OS)
    than the engine underneath is an inconsistency sites such as
    reCAPTCHA/YouTube can see. QtWebEngine 6.11 ships Chromium
    140.0.7339.225, so Chrome/140 was already aligned on Windows; this
    builder keeps it aligned across engine updates and platforms.
    Reduced-UA form (Chrome/140.0.0.0) matches modern Chrome.
    """
    major = "140"
    if chromium_version:
        head = str(chromium_version).split(".", 1)[0].strip()
        if head.isdigit():
            major = head
    plat = platform if platform is not None else sys.platform
    if plat.startswith("win"):
        os_part = "Windows NT 10.0; Win64; x64"
    elif plat == "darwin":
        os_part = "Macintosh; Intel Mac OS X 10_15_7"
    else:
        os_part = "X11; Linux x86_64"
    return (
        f"Mozilla/5.0 ({os_part}) AppleWebKit/537.36 "
        f"(KHTML, like Gecko) Chrome/{major}.0.0.0 Safari/537.36"
    )

DEFAULT_BOOKMARKS = [
    {"title": "GitHub", "url": "https://github.com"},
    {"title": "Stack Overflow", "url": "https://stackoverflow.com"},
    {"title": "MDN Web Docs", "url": "https://developer.mozilla.org"},
    {"title": "YouTube", "url": "https://www.youtube.com"},
    {"title": "LinkedIn", "url": "https://www.linkedin.com"},
]

DEFAULT_SETTINGS = {
    "theme_name": "Obsidian Dark",
    "homepage_url": NEW_TAB_URL,
    "default_search_engine": "Google",
    "adblock_enabled": True,
    # Phase 2: "standard" (ads+trackers) or "strict" (+social/strict).
    "blocking_mode": "standard",
    # Sites (registrable domains) where the user paused blocking.
    # Normal windows only; incognito pauses are session-only.
    "blocking_allowlist": [],
    "force_https_enabled": True,
    "javascript_enabled": True,
    "autoplay_requires_user_gesture": True,
    # Phase 3: opt-in persistent cookies/cache (normal windows only).
    # Default OFF keeps the memory-only privacy promise; incognito is
    # always memory-only regardless of this setting.
    "remember_me_enabled": False,
    # Phase 3: accelerated video decode was forced on in the UI round
    # and video stops were then reported on Windows. Safe default OFF
    # (software decode); user can enable and restart to compare.
    "hardware_video_acceleration": False,
    # Phase 3.2: recognised video sites auto-pause blocking (owner
    # proved paused blocking plays; resumed Strict/Standard stops).
    # Honest shield note + one-tap override; off = always block.
    "video_compatibility_enabled": True,
    # Opt-in local diagnostic log (off by default; sanitised events
    # beside settings.json, never uploaded).
    "diagnostic_logging_enabled": False,
    "accept_language": DEFAULT_ACCEPT_LANGUAGE,
    "bookmarks": list(DEFAULT_BOOKMARKS),
}

SEARCH_ENGINES = {
    "Google": "https://www.google.com/search?q=",
    "DuckDuckGo": "https://duckduckgo.com/?q=",
    "Bing": "https://www.bing.com/search?q=",
    "Startpage": "https://www.startpage.com/sp/search?query=",
    "Brave Search": "https://search.brave.com/search?q=",
    "arkEngine": "http://127.0.0.1:8000/search?q=",
}

# Brand: the red shield in icon_512.png / icon.ico is the actual logo.
# Sampled logo reds run #A00010-#D01010; the UI accent lifts that red
# for contrast on charcoal (Apple system-red family), used sparingly
# as the single brand colour.
BRAND_RED = "#FF3B30"
BRAND_RED_HOVER = "#FF453A"
BRAND_RED_DEEP = "#C00010"

THEME_PALETTES = {
    # Default: refined charcoal (not harsh black/blue), red accent.
    "Obsidian Dark": {
        "bg": "#101114",
        "panel": "#17181D",
        "elevated": "#22232A",
        "hover": "#2B2C34",
        "border": "#30313A",
        "text": "#F5F5F7",
        "text_dim": "#A1A1A6",
        "accent": BRAND_RED,
        "accent_hover": BRAND_RED_HOVER,
        "accent_text": "#FFFFFF",
        "danger": "#FF6961",
        "success": "#30D158",
    },
    "Dark Slate": {
        "bg": "#14171C",
        "panel": "#1B1F26",
        "elevated": "#262B34",
        "hover": "#303743",
        "border": "#363E4B",
        "text": "#F2F4F8",
        "text_dim": "#9AA6B5",
        "accent": BRAND_RED,
        "accent_hover": BRAND_RED_HOVER,
        "accent_text": "#FFFFFF",
        "danger": "#FF6961",
        "success": "#30D158",
    },
    "Cyberpunk Neon": {
        "bg": "#0D0A12",
        "panel": "#171021",
        "elevated": "#231735",
        "hover": "#2E1F45",
        "border": "#3E2A5C",
        "text": "#F7F2FF",
        "text_dim": "#B9A3D9",
        "accent": "#FF375F",
        "accent_hover": "#FF5C7E",
        "accent_text": "#FFFFFF",
        "danger": "#FF6961",
        "success": "#64D2FF",
    },
    # Apple-like light: #F5F5F7 canvas, white cards, deep red accent.
    "Classic Light": {
        "bg": "#F5F5F7",
        "panel": "#FFFFFF",
        "elevated": "#ECECF0",
        "hover": "#E2E2E8",
        "border": "#D8D8DE",
        "text": "#1D1D1F",
        "text_dim": "#6E6E73",
        "accent": "#D70015",
        "accent_hover": "#E3001B",
        "accent_text": "#FFFFFF",
        "danger": "#D70015",
        "success": "#248A3D",
    },
}

INCOGNITO_ACCENT = "#8B5CF6"


def resource_path(relative_path: str) -> str:
    """Resolve a bundled resource in source, portable, or frozen layouts.

    Portable package layout: arkBrowse.exe at the root, app code under
    ``app/`` (so this file is app/core/config.py and the app root is its
    parent's parent), resources beside the app code. Settings never live
    here; they go to the per-user path from settings_file_path().
    """
    root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    exe_dir = os.path.dirname(os.path.abspath(sys.executable)) if sys.executable else root_dir
    candidates = [
        os.environ.get("ARKBROWSE_HOME", ""),
        root_dir,
        os.path.join(exe_dir, "app"),
        exe_dir,
        getattr(sys, "_MEIPASS", ""),
    ]
    for base in candidates:
        if base:
            candidate = os.path.join(base, relative_path)
            if os.path.exists(candidate):
                return candidate
    return os.path.join(root_dir, relative_path)


def settings_file_path() -> str:
    """Return a per-user preferences path."""
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or os.environ.get("LOCALAPPDATA")
        if not base:
            base = os.path.join(os.path.expanduser("~"), "AppData", "Roaming")
    elif sys.platform == "darwin":
        base = os.path.join(
            os.path.expanduser("~"), "Library", "Application Support"
        )
    else:
        base = os.environ.get(
            "XDG_CONFIG_HOME", os.path.join(os.path.expanduser("~"), ".config")
        )
    return os.path.join(base, APP_NAME, "settings.json")


def profile_storage_path() -> str:
    """Persistent profile dir for opt-in Remember-me mode.

    Beside settings.json (%APPDATA%\\arkBrowse\\profile on Windows).
    Only used when remember_me_enabled is on in a normal window;
    incognito never touches it.
    """
    return os.path.join(os.path.dirname(settings_file_path()), "profile")
