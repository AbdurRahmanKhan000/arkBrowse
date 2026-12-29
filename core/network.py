"""Ad-blocking, HTTPS enforcement, and session policy for arkBrowse."""

from __future__ import annotations

import re
from collections import deque
from PyQt6.QtCore import QUrl
from PyQt6.QtWebEngineCore import (
    QWebEngineUrlRequestInfo,
    QWebEngineUrlRequestInterceptor,
)

from .config import resource_path
from .settings import SettingsManager
from .urltools import is_local_or_lan_host, origin_key

FALLBACK_BLOCKED_DOMAINS = [
    "doubleclick.net",
    "googlesyndication.com",
    "googleadservices.com",
    "google-analytics.com",
    "googletagmanager.com",
    "googletagservices.com",
    "adservice.google.com",
    "adnxs.com",
    "adsystem.com",
    "amazon-adsystem.com",
    "connect.facebook.net",
    "facebook.net",
    "scorecardresearch.com",
    "quantserve.com",
    "outbrain.com",
    "taboola.com",
    "criteo.com",
    "criteo.net",
    "moatads.com",
    "adform.net",
    "pubmatic.com",
    "rubiconproject.com",
    "openx.net",
    "casalemedia.com",
    "yieldmo.com",
    "media.net",
    "advertising.com",
    "adroll.com",
    "bluekai.com",
    "mathtag.com",
    "serving-sys.com",
    "2mdn.net",
    "adsafeprotected.com",
    "hotjar.com",
    "mixpanel.com",
    "segment.io",
]


def parse_filter_list(path: str) -> set[str]:
    """Read host rules from an Adblock/hosts-style filter file."""
    domains: set[str] = set()
    try:
        with open(path, "r", encoding="utf-8") as f:
            for raw_line in f:
                line = raw_line.strip()
                if not line or line.startswith(("#", "!")) or line.startswith("@@"):
                    continue
                if line.startswith("||"):
                    line = line[2:].split("^", 1)[0].split("$", 1)[0]
                elif line.startswith(("0.0.0.0 ", "127.0.0.1 ")):
                    line = line.split(None, 1)[1].split("#", 1)[0].strip()
                if "/" in line or "*" in line or ":" in line:
                    continue
                line = line.rstrip(".").lower()
                if re.fullmatch(
                    r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}",
                    line,
                ):
                    domains.add(line)
    except (OSError, UnicodeDecodeError):
        return set()
    return domains


_FILTER_DOMAINS_CACHE: set[str] | None = None


def load_blocked_domains() -> set[str]:
    global _FILTER_DOMAINS_CACHE
    if _FILTER_DOMAINS_CACHE is None:
        loaded = parse_filter_list(resource_path("filters.txt"))
        _FILTER_DOMAINS_CACHE = loaded or set(FALLBACK_BLOCKED_DOMAINS)
    return _FILTER_DOMAINS_CACHE


class BrowserSessionPolicy:
    """In-memory privacy policy shared by normal windows in one app session."""

    def __init__(self):
        self.http_exceptions: set[str] = set()
        self.blocked_count: int = 0
        self.https_upgraded_count: int = 0
        self.recent_blocked: deque[str] = deque(maxlen=40)
        # (origin, feature-name) -> granted; memory only, never persisted.
        # Normal windows share one policy; each incognito window gets its
        # own, so incognito permission decisions never leak either way.
        self.permission_decisions: dict[tuple[str, str], bool] = {}
        self.last_interceptor_error: str | None = None

    def permission_decision(self, url: QUrl, feature_name: str) -> bool | None:
        return self.permission_decisions.get((origin_key(url.toString()), feature_name))

    def remember_permission(self, url: QUrl, feature_name: str, granted: bool) -> None:
        key = origin_key(url.toString())
        if key:
            self.permission_decisions[(key, feature_name)] = granted

    @staticmethod
    def _key(url: QUrl) -> str:
        host = url.host().lower().rstrip(".")
        port = url.port()
        return f"{host}:{port}" if port != -1 else host

    def allows_http(self, url: QUrl) -> bool:
        return self._key(url) in self.http_exceptions

    def allow_http(self, url: QUrl) -> None:
        self.http_exceptions.add(self._key(url))

    def record_blocked(self, host: str) -> None:
        self.blocked_count += 1
        if host:
            self.recent_blocked.appendleft(host)

    def record_https_upgrade(self) -> None:
        self.https_upgraded_count += 1


class AdBlockInterceptor(QWebEngineUrlRequestInterceptor):
    """Blocks requests to known ad/tracker domains and upgrades http:// to https://."""

    def __init__(
        self,
        settings_manager: SettingsManager,
        session_policy: BrowserSessionPolicy | None = None,
        parent=None,
    ):
        super().__init__(parent)
        self.settings_manager = settings_manager
        self.session_policy = session_policy or BrowserSessionPolicy()
        self._blocked_set = load_blocked_domains()

    def _is_blocked_host(self, host: str) -> bool:
        host = host.lower().rstrip(".")
        while host:
            if host in self._blocked_set:
                return True
            if "." not in host:
                break
            host = host.split(".", 1)[1]
        return False

    @staticmethod
    def _is_local_host(host: str) -> bool:
        return is_local_or_lan_host(host)

    @staticmethod
    def _is_main_frame(info) -> bool:
        return (
            info.resourceType()
            == QWebEngineUrlRequestInfo.ResourceType.ResourceTypeMainFrame
        )

    @staticmethod
    def _request_method(info) -> str:
        try:
            return bytes(info.requestMethod()).decode("ascii", "replace").upper()
        except Exception:
            return ""

    def interceptRequest(self, info) -> None:  # noqa: N802
        try:
            url = info.requestUrl()
            host = url.host()

            if self.settings_manager.get("adblock_enabled") and host and self._is_blocked_host(host):
                self.session_policy.record_blocked(host)
                info.block(True)
                return

            # HTTPS upgrade: main-frame GET only. Redirecting a POST would
            # silently drop its body, and upgrading a custom port
            # (http://host:8080 -> https://host:8080) usually breaks the
            # service, so both are left to the navigation warning flow.
            if (
                self.settings_manager.get("force_https_enabled")
                and url.scheme() == "http"
                and host
                and not self._is_local_host(host)
                and url.port() in (-1, 80)
                and self._is_main_frame(info)
                and self._request_method(info) in ("", "GET")
                and not self.session_policy.allows_http(url)
            ):
                self.session_policy.record_https_upgrade()
                upgraded = QUrl(url)
                upgraded.setScheme("https")
                if upgraded.port() == 80:
                    upgraded.setPort(-1)
                info.redirect(upgraded)
        except Exception as exc:  # never crash the request path
            self.session_policy.last_interceptor_error = str(exc)
