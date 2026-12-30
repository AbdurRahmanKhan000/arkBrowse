"""Ad-blocking, HTTPS enforcement, and session policy for arkBrowse."""

from __future__ import annotations

from collections import deque
from PyQt6.QtCore import QUrl
from PyQt6.QtWebEngineCore import (
    QWebEngineUrlRequestInfo,
    QWebEngineUrlRequestInterceptor,
)

from .blocking import (
    FALLBACK_RULES,
    BlockStatsStore,
    BlockingEngine,
    is_never_blocked,
    is_video_compat_allowed,
    is_video_site,
    site_key,
    video_compat_paused,
)
from .blocking import parse_filter_list as _parse_categorised_filter_list
from .config import resource_path
from .settings import SettingsManager
from .urltools import is_local_or_lan_host, origin_key

_ENGINE_CACHE: BlockingEngine | None = None


def load_blocking_engine() -> BlockingEngine:
    """Bundled categorised rules, parsed once. Never fetched at runtime."""
    global _ENGINE_CACHE
    if _ENGINE_CACHE is None:
        rules = _parse_categorised_filter_list(resource_path("filters.txt"))
        _ENGINE_CACHE = BlockingEngine(rules or dict(FALLBACK_RULES))
    return _ENGINE_CACHE


def load_blocked_domains() -> set[str]:
    """Backwards-compatible domain set (all categories)."""
    return set(load_blocking_engine().rules)


def parse_filter_list(path: str) -> set[str]:
    """Backwards-compatible: domains only, categories discarded."""
    return set(_parse_categorised_filter_list(path))


class BrowserSessionPolicy:
    """In-memory privacy policy shared by normal windows in one app session."""

    def __init__(self):
        self.http_exceptions: set[str] = set()
        self.https_upgraded_count: int = 0
        self.recent_blocked: deque[str] = deque(maxlen=40)
        # Phase 2: per-page blocked evidence + session totals (memory only).
        self.block_stats = BlockStatsStore()
        # Incognito per-site pauses live here: session-only, never saved.
        self.session_blocking_allowlist: set[str] = set()
        # (origin, feature-name) -> granted; memory only, never persisted.
        # Normal windows share one policy; each incognito window gets its
        # own, so incognito permission decisions never leak either way.
        self.permission_decisions: dict[tuple[str, str], bool] = {}
        self.last_interceptor_error: str | None = None
        # Evidence counters for diagnostics (memory only).
        self.allowed_media_count = 0
        self.allowed_service_worker_count = 0
        self.allowed_never_block_count = 0
        self.allowed_video_compat_count = 0
        self.allowed_video_pause_count = 0
        # Sites where user forced blocking despite video compat.
        self.video_force_blocking_sites: set[str] = set()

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

    @property
    def blocked_count(self) -> int:
        """Session total blocked requests (all categories)."""
        return self.block_stats.session_total

    def record_blocked(
        self, host: str, category: str = "trackers", page_key: str = "site:unknown"
    ) -> None:
        self.block_stats.record(page_key, host, category)
        if host:
            self.recent_blocked.appendleft(host)

    def set_session_blocking_paused(self, host: str, paused: bool) -> None:
        key = site_key(host)
        if not key:
            return
        if paused:
            self.session_blocking_allowlist.add(key)
        else:
            self.session_blocking_allowlist.discard(key)

    def is_session_blocking_paused(self, host: str) -> bool:
        return site_key(host) in self.session_blocking_allowlist

    def record_https_upgrade(self) -> None:
        self.https_upgraded_count += 1


class AdBlockInterceptor(QWebEngineUrlRequestInterceptor):
    """Phase 2 blocking + HTTPS upgrade.

    Blocking: third-party only, categorised, mode-aware, per-site
    pausable. Main-frame navigation and first-party resources are
    never blocked. Incognito interceptors consult only the session
    allow-list; the persisted allow-list is never read or written
    from incognito.
    """

    def __init__(
        self,
        settings_manager: SettingsManager,
        session_policy: BrowserSessionPolicy | None = None,
        parent=None,
        incognito: bool = False,
        engine: BlockingEngine | None = None,
    ):
        super().__init__(parent)
        self.settings_manager = settings_manager
        self.session_policy = session_policy or BrowserSessionPolicy()
        self.incognito = incognito
        self.engine = engine or load_blocking_engine()
        self._blocked_set = set(self.engine.rules)
        self._snapshot_key = None
        self._snapshot = (True, "standard", frozenset(), True, True, frozenset())

    def _settings_snapshot(self):
        """(enabled, mode, allowlisted, force_https), cached by settings
        revision + incognito session allow-list. The interceptor runs
        for every subresource; it must not copy lists per request."""
        key = (
            getattr(self.settings_manager, "revision", 0),
            len(self.session_policy.session_blocking_allowlist),
            hash(frozenset(self.session_policy.session_blocking_allowlist)),
            hash(frozenset(self.session_policy.video_force_blocking_sites)),
        )
        if key != self._snapshot_key:
            self._snapshot_key = key
            self._snapshot = (
                bool(self.settings_manager.get("adblock_enabled")),
                self.settings_manager.get("blocking_mode") or "standard",
                self._allowlisted_sites(),
                bool(self.settings_manager.get("force_https_enabled")),
                bool(self.settings_manager.get("video_compatibility_enabled")),
                frozenset(self.session_policy.video_force_blocking_sites),
            )
        return self._snapshot

    def _is_blocked_host(self, host: str) -> bool:
        return self.engine.match_category(host) is not None

    def _allowlisted_sites(self) -> frozenset[str]:
        if self.incognito:
            return frozenset(self.session_policy.session_blocking_allowlist)
        return frozenset(self.settings_manager.blocking_allowlist())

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

            if host and url.scheme() in ("http", "https", "ws", "wss"):
                first_party = QUrl()
                try:
                    first_party = info.firstPartyUrl()
                except Exception:
                    first_party = QUrl()
                page_host = first_party.host() if first_party.isValid() else ""
                enabled, mode, allowlisted, _force, video_compat, video_forced = self._settings_snapshot()
                # Media elements and service workers are playback/
                # site machinery, never ad requests: blocking a media
                # range request or a service-worker script can stop a
                # video mid-stream. Allow and count for diagnostics.
                resource_type = info.resourceType()
                if resource_type == QWebEngineUrlRequestInfo.ResourceType.ResourceTypeMedia:
                    self.session_policy.allowed_media_count += 1
                    return
                if resource_type == QWebEngineUrlRequestInfo.ResourceType.ResourceTypeServiceWorker:
                    self.session_policy.allowed_service_worker_count += 1
                    return
                if is_never_blocked(host):
                    self.session_policy.allowed_never_block_count += 1
                elif is_video_compat_allowed(host, page_host):
                    self.session_policy.allowed_video_compat_count += 1
                category = self.engine.decide(
                    host,
                    page_host,
                    is_main_frame=self._is_main_frame(info),
                    enabled=enabled,
                    mode=mode,
                    allowlisted_sites=allowlisted,
                )
                if category is not None and video_compat_paused(
                    page_host, video_compat, video_forced
                ):
                    # Proven-playing state: blocking paused on video
                    # site. Count what would have blocked, honestly.
                    self.session_policy.allowed_video_pause_count += 1
                    category = None
                if category is not None:
                    page_key = BlockStatsStore.page_key(
                        first_party.toString() if first_party.isValid() else "",
                        page_host,
                    )
                    self.session_policy.record_blocked(host, category, page_key)
                    info.block(True)
                    return

            # HTTPS upgrade: main-frame GET only. Redirecting a POST would
            # silently drop its body, and upgrading a custom port
            # (http://host:8080 -> https://host:8080) usually breaks the
            # service, so both are left to the navigation warning flow.
            if (
                self._settings_snapshot()[3]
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
