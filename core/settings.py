"""Settings management for arkBrowse."""

from __future__ import annotations

import copy
import json
import os
import tempfile

from .config import (
    DEFAULT_SETTINGS,
    SETTINGS_VERSION,
    SEARCH_ENGINES,
    THEME_PALETTES,
    settings_file_path,
)
from .blocking import MODES, normalise_host, site_key
from .urltools import validate_stored_url


class SettingsManager:
    """Loads/saves user preferences and bookmarks atomically to settings.json."""

    def __init__(self, path: str | None = None):
        self._explicit_path = path is not None
        self.path = path or settings_file_path()
        self.data: dict = copy.deepcopy(DEFAULT_SETTINGS)
        self.last_error: str | None = None
        # Bumped on every change so hot paths (request interceptor)
        # can cache a settings snapshot instead of re-reading per request.
        self.revision = 0
        self.load()

    def load(self) -> None:
        # Only the per-user settings file is read. A settings.json beside
        # the app/repo is never migrated: a fresh install must start from
        # the coded defaults (Obsidian Dark), not the developer's settings.
        source_path = self.path
        if not os.path.exists(source_path):
            return
        try:
            with open(source_path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict):
                for key, default_value in DEFAULT_SETTINGS.items():
                    value = loaded.get(key, copy.deepcopy(default_value))
                    if self._valid_value(key, value):
                        self.data[key] = value
        except (json.JSONDecodeError, OSError, UnicodeDecodeError) as exc:
            self.last_error = f"Settings could not be read ({exc}); using defaults."
            self.data = copy.deepcopy(DEFAULT_SETTINGS)

    def save(self) -> bool:
        """Persist settings atomically. Returns True on success."""
        try:
            directory = os.path.dirname(os.path.abspath(self.path))
            os.makedirs(directory, exist_ok=True)
            fd, temporary_path = tempfile.mkstemp(
                prefix=".arkbrowse-settings-", suffix=".tmp", dir=directory
            )
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    json.dump(
                        {"settings_version": SETTINGS_VERSION, **self.data},
                        f,
                        indent=2,
                    )
                    f.write("\n")
                    f.flush()
                    os.fsync(f.fileno())
                if os.name != "nt":
                    os.chmod(temporary_path, 0o600)
                os.replace(temporary_path, self.path)
            finally:
                if os.path.exists(temporary_path):
                    os.unlink(temporary_path)
            self.last_error = None
            return True
        except OSError as exc:
            self.last_error = f"Settings could not be saved: {exc}"
            return False

    def get(self, key: str):
        val = self.data.get(key)
        if val is None:
            return copy.deepcopy(DEFAULT_SETTINGS.get(key))
        # Deepcopy containers: returning live references let callers
        # mutate settings past validation and the revision bump the
        # interceptor cache relies on (Phase 3.3 audit).
        return copy.deepcopy(val) if isinstance(val, (list, dict)) else val

    def snapshot(self) -> dict:
        return copy.deepcopy(self.data)

    def restore(self, snapshot: dict) -> None:
        self.data = copy.deepcopy(snapshot)
        self.revision += 1

    def set(self, key: str, value) -> bool:
        if key in DEFAULT_SETTINGS and self._valid_value(key, value):
            if self.data.get(key) != value:
                self.data[key] = copy.deepcopy(value)
                self.revision += 1
            return True
        return False

    def get_bookmarks(self) -> list[dict]:
        bms = self.get("bookmarks")
        return list(bms) if isinstance(bms, list) else []

    def is_bookmarked(self, url: str) -> bool:
        norm = url.rstrip("/")
        return any(b.get("url", "").rstrip("/") == norm for b in self.get_bookmarks())

    def toggle_bookmark(self, title: str, url: str) -> bool:
        """Add or remove a bookmark. Returns True if bookmarked after toggle."""
        if not validate_stored_url(url):
            return False
        norm = url.rstrip("/")
        bms = self.get_bookmarks()
        filtered = [b for b in bms if b.get("url", "").rstrip("/") != norm]
        if len(filtered) < len(bms):
            self.set("bookmarks", filtered)
            self.save()
            return False
        bms.append({"title": (title or url)[:80], "url": url})
        self.set("bookmarks", bms)
        self.save()
        return True

    # -- Phase 2 blocking allow-list (normal windows; persisted) ----------
    def blocking_allowlist(self) -> list[str]:
        value = self.get("blocking_allowlist")
        return list(value) if isinstance(value, list) else []

    def is_blocking_paused(self, host: str) -> bool:
        return site_key(host) in self.blocking_allowlist()

    def set_blocking_paused(self, host: str, paused: bool) -> bool:
        """Pause/resume blocking for a site. Returns True if saved."""
        key = site_key(host)
        if not key:
            return False
        sites = self.blocking_allowlist()
        if paused and key not in sites:
            sites.append(key)
        elif not paused and key in sites:
            sites.remove(key)
        else:
            return True
        if not self.set("blocking_allowlist", sorted(set(sites))):
            self.last_error = f"Could not pause blocking for {key}."
            return False
        if not self.save():
            return False
        return True

    def remove_bookmark(self, url: str) -> bool:
        norm = url.rstrip("/")
        bms = [b for b in self.get_bookmarks() if b.get("url", "").rstrip("/") != norm]
        self.set("bookmarks", bms)
        return self.save()

    @staticmethod
    def _valid_value(key: str, value) -> bool:
        if key in {
            "adblock_enabled",
            "force_https_enabled",
            "javascript_enabled",
            "autoplay_requires_user_gesture",
            "remember_me_enabled",
            "hardware_video_acceleration",
            "diagnostic_logging_enabled",
            "video_compatibility_enabled",
        }:
            return isinstance(value, bool)
        if key == "blocking_mode":
            return isinstance(value, str) and value in MODES
        if key == "blocking_allowlist":
            return (
                isinstance(value, list)
                and len(value) <= 500
                and len(set(value)) == len(value)
                and all(
                    isinstance(item, str)
                    and item
                    and item == normalise_host(item)
                    and item == site_key(item)
                    and (
                        # hostname labels, or an IP literal
                        all(
                            label and all(c.isalnum() or c == "-" for c in label)
                            for label in item.split(".")
                        )
                        or all(c in "0123456789abcdef:" for c in item)
                    )
                    for item in value
                )
            )
        if key == "theme_name":
            return isinstance(value, str) and value in THEME_PALETTES
        if key == "default_search_engine":
            return isinstance(value, str) and value in SEARCH_ENGINES
        if key == "homepage_url":
            return isinstance(value, str) and validate_stored_url(value, allow_new_tab=True)
        if key == "accept_language":
            return (
                isinstance(value, str)
                and len(value) <= 128
                and all(ch.isalnum() or ch in "-,.;= " for ch in value)
            )
        if key == "bookmarks":
            return isinstance(value, list) and all(
                isinstance(item, dict)
                and isinstance(item.get("title"), str)
                and len(item.get("title", "")) <= 200
                and validate_stored_url(item.get("url", ""))
                for item in value
            )
        return True
