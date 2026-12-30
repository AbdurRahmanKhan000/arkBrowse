"""Opt-in local diagnostic log for arkBrowse.

Off by default. When the owner enables it in Settings, arkBrowse
appends small, sanitised events (load result, console errors,
renderer termination, blocked/allowed counters) to
``diagnostics.log`` beside settings.json so a video/captcha failure
produces evidence instead of guesswork.

Privacy rules: URLs are reduced to scheme + host + path (no query,
fragment, userinfo), long token-like strings and e-mail addresses are
redacted, messages are truncated, and the file is rotated at ~1 MB.
Nothing is uploaded anywhere.
"""

from __future__ import annotations

import os
import re
import threading
from datetime import datetime, timezone
from urllib.parse import urlsplit

MAX_LOG_BYTES = 1_000_000
_URL_RE = re.compile(r"https?://[^\s\"'<>]+", re.IGNORECASE)
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_TOKEN_RE = re.compile(r"\b[A-Za-z0-9_\-]{32,}\b")


def sanitise_url(url: str) -> str:
    """scheme://host/path only — never query/fragment/userinfo."""
    try:
        parts = urlsplit(str(url or ""))
    except ValueError:
        return ""
    if not parts.scheme:
        return ""
    host = parts.hostname or ""
    path = (parts.path or "")[:120]
    if host:
        return f"{parts.scheme}://{host}{path}"
    return f"{parts.scheme}:{path}"[:160]


def sanitise_text(text: str, limit: int = 500) -> str:
    value = str(text or "")
    value = _URL_RE.sub(lambda m: sanitise_url(m.group(0)), value)
    value = _EMAIL_RE.sub("<email>", value)
    value = _TOKEN_RE.sub("<token>", value)
    value = " ".join(value.split())
    return value[:limit]


class DiagnosticLogger:
    """Thread-safe append-only log, gated by the owner's setting."""

    def __init__(self, settings_manager):
        self.settings_manager = settings_manager
        self._lock = threading.Lock()

    @property
    def path(self) -> str:
        settings_path = getattr(self.settings_manager, "path", "") or ""
        directory = os.path.dirname(os.path.abspath(settings_path)) if settings_path else "."
        return os.path.join(directory, "diagnostics.log")

    @property
    def enabled(self) -> bool:
        try:
            return bool(self.settings_manager.get("diagnostic_logging_enabled"))
        except Exception:
            return False

    def log(self, event: str, **fields) -> bool:
        if not self.enabled:
            return False
        parts = [sanitise_text(event, 80)]
        for key, value in fields.items():
            if value is None:
                continue
            if key in ("url", "source", "page"):
                value = sanitise_url(str(value))
            else:
                value = sanitise_text(str(value), 300)
            parts.append(f"{key}={value}")
        line = (
            datetime.now(timezone.utc).isoformat(timespec="seconds")
            + " "
            + " ".join(parts)
            + "\n"
        )
        try:
            with self._lock:
                os.makedirs(os.path.dirname(self.path), exist_ok=True)
                if os.path.exists(self.path) and os.path.getsize(self.path) > MAX_LOG_BYTES:
                    os.replace(self.path, self.path + ".1")
                with open(self.path, "a", encoding="utf-8") as handle:
                    handle.write(line)
            return True
        except OSError:
            return False

    def tail(self, max_lines: int = 80) -> str:
        try:
            with open(self.path, "r", encoding="utf-8", errors="replace") as handle:
                lines = handle.readlines()
            return "".join(lines[-max_lines:]).strip()
        except OSError:
            return ""
