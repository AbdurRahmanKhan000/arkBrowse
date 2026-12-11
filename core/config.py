"""Configuration constants and path resolution for arkBrowse."""

from __future__ import annotations

import os
import sys

APP_NAME = "arkBrowse"
APP_VERSION = "2.0.0"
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
    "force_https_enabled": True,
    "javascript_enabled": True,
    "autoplay_requires_user_gesture": True,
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

THEME_PALETTES = {
    "Obsidian Dark": {
        "bg": "#0B0C10",
        "panel": "#13151B",
        "elevated": "#1C1F28",
        "hover": "#252936",
        "border": "#2A2E3B",
        "text": "#EDF0F7",
        "text_dim": "#8E96A8",
        "accent": "#00E5FF",
        "accent_hover": "#38ECFF",
        "accent_text": "#0B0C10",
        "danger": "#FF5C5C",
        "success": "#22C55E",
    },
    "Dark Slate": {
        "bg": "#0F141B",
        "panel": "#171E28",
        "elevated": "#212A38",
        "hover": "#2B3648",
        "border": "#303C4E",
        "text": "#E6ECF4",
        "text_dim": "#8FA1B8",
        "accent": "#3B82F6",
        "accent_hover": "#60A5FA",
        "accent_text": "#0B0F14",
        "danger": "#F87171",
        "success": "#34D399",
    },
    "Cyberpunk Neon": {
        "bg": "#08060D",
        "panel": "#130B1F",
        "elevated": "#1E1230",
        "hover": "#2B1A44",
        "border": "#3D2259",
        "text": "#F5EDFF",
        "text_dim": "#B291E3",
        "accent": "#FF2E9F",
        "accent_hover": "#FF5EB6",
        "accent_text": "#08060D",
        "danger": "#FF4D4D",
        "success": "#00F5D4",
    },
    "Classic Light": {
        "bg": "#F4F6F9",
        "panel": "#FFFFFF",
        "elevated": "#EAECEF",
        "hover": "#DFE3E8",
        "border": "#D1D6DE",
        "text": "#16191D",
        "text_dim": "#5A6270",
        "accent": "#2563EB",
        "accent_hover": "#3B76F0",
        "accent_text": "#FFFFFF",
        "danger": "#DC2626",
        "success": "#16A34A",
    },
}

INCOGNITO_ACCENT = "#8B5CF6"


def resource_path(relative_path: str) -> str:
    """Resolve a bundled resource whether running from source or PyInstaller bundle."""
    root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    direct = os.path.join(root_dir, relative_path)
    if os.path.exists(direct):
        return direct
    base_path = getattr(sys, "_MEIPASS", root_dir)
    return os.path.join(base_path, relative_path)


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
