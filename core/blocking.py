"""Phase 2 blocking engine for arkBrowse (pure Python, no Qt).

Decisions made here, in order:
1. Blocking off, main-frame navigation, or an allow-listed site -> allow.
2. First-party requests (same registrable domain as the page) -> allow.
3. Third-party requests matching a rule whose category is active in the
   current mode -> block, reporting the category for honest labelling.

Modes: "standard" blocks ads + trackers. "strict" additionally blocks
social widgets and the "strict" category (chat widgets, consent
managers, marketing-automation and functional CDNs that can break sites,
which is exactly why they are not in Standard).

The filter list is bundled (filters.txt) and parsed offline. arkBrowse
never downloads filter lists at runtime: independent and predictable.

Registrable-domain check: a small built-in multi-part suffix list covers
common cases (co.uk, com.pk, github.io, ...). It is not the full Public
Suffix List; exotic suffixes fall back to last-two-labels, which can
only make two unrelated sites look first-party in rare cases, never the
reverse. That trade-off keeps the app dependency-free and lightweight.
"""

from __future__ import annotations

import ipaddress
import re
from collections import Counter, defaultdict
from functools import lru_cache

CATEGORIES = ("ads", "trackers", "social", "strict")
MODES = ("standard", "strict")
MODE_CATEGORIES = {
    "standard": frozenset({"ads", "trackers"}),
    "strict": frozenset({"ads", "trackers", "social", "strict"}),
}
# Phase 3 never-block list: video playback and human-verification
# infrastructure must never be blocked, even if a future filter rule
# matches a parent domain. Blocking googlevideo/ytimg breaks YouTube
# playback; blocking recaptcha/gstatic breaks the captcha itself and
# makes sites challenge more. Suffix match (host == entry or ends
# with "." + entry).
NEVER_BLOCK_SUFFIXES = frozenset({
    # YouTube / video delivery
    "youtube.com", "youtube-nocookie.com", "youtu.be",
    "googlevideo.com", "ytimg.com", "youtubei.googleapis.com",
    # reCAPTCHA / Google verification infrastructure
    "recaptcha.net", "gstatic.com", "www.google.com",
    "accounts.google.com", "apis.google.com",
})


# Video-site compatibility (owner evidence 2026-12-30): on YouTube in
# Strict mode the shield blocked googleads.g.doubleclick.net x2 and
# tpc.googlesyndication.com x2 and the player stopped with
# "Something went wrong. Refresh or try again later." YouTube's player
# expects its ad/measurement endpoints to answer; blocking them can
# break playback after the first segment. On video sites only, these
# ad endpoints are allowed (honestly noted in the shield panel);
# everywhere else they remain blocked in Standard and Strict.
VIDEO_SITE_SUFFIXES = frozenset({
    "youtube.com", "youtube-nocookie.com", "youtu.be",
    "vimeo.com", "dailymotion.com", "twitch.tv",
    "netflix.com", "primevideo.com", "hotstar.com", "hulu.com",
    "facebook.com", "instagram.com", "tiktok.com",
    "bbc.co.uk", "cnn.com", "geo.tv", "hum.tv", "arydigital.tv",
})
VIDEO_COMPAT_AD_SUFFIXES = frozenset({
    "doubleclick.net", "googlesyndication.com", "googleadservices.com",
})


def _suffix_match(host: str, suffixes) -> bool:
    host = normalise_host(host)
    return any(host == s or host.endswith("." + s) for s in suffixes)


def is_video_site(host: str) -> bool:
    return _suffix_match(host, VIDEO_SITE_SUFFIXES)


def is_video_compat_allowed(request_host: str, page_host: str) -> bool:
    return is_video_site(page_host) and _suffix_match(
        request_host, VIDEO_COMPAT_AD_SUFFIXES
    )


# Sites whose video is predominantly H.264/AAC. Qt's prebuilt
# WebEngine (PyPI wheel) ships without proprietary codecs, so
# canPlayType H.264/AAC is empty on the owner's Windows diagnostics
# (2026-12-30) and reels there can start then stop. No in-code fix
# adds a decoder; the shield must say so honestly and offer the
# default-browser handoff instead of claiming playback is fixed.
H264_HEAVY_SUFFIXES = frozenset({
    "facebook.com", "instagram.com", "tiktok.com",
    "netflix.com", "primevideo.com", "hotstar.com",
})


def is_h264_heavy_site(host: str) -> bool:
    return _suffix_match(host, H264_HEAVY_SUFFIXES)


def video_compat_paused(page_host: str, enabled: bool, forced_sites=()) -> bool:
    """Phase 3.2 automatic compatibility pause.

    Owner evidence: Phase 2 Standard + blocking paused on
    youtube.com played to 27:58; Phase 3/3.1 Strict + resumed
    blocking (ad-endpoint exception only) still stopped after some
    time on YouTube and other sites. The only state proven to play
    is blocking paused on the video site, so recognised video sites
    auto-pause blocking when this is enabled, unless the user
    forced blocking for that site this session. The shield panel
    states this honestly; nothing is silently allow-listed."""
    if not enabled or not is_video_site(page_host):
        return False
    return site_key(page_host) not in set(forced_sites or ())


def is_never_blocked(host: str) -> bool:
    host = normalise_host(host)
    return any(
        host == suffix or host.endswith("." + suffix)
        for suffix in NEVER_BLOCK_SUFFIXES
    )


CATEGORY_LABELS = {
    "ads": "Ads",
    "trackers": "Trackers",
    "social": "Social widgets",
    "strict": "Strict-only (chat/consent/marketing)",
}

# Common multi-part public suffixes (curated subset, see module docstring).
_MULTI_PART_SUFFIXES = frozenset({
    "co.uk", "org.uk", "me.uk", "ac.uk", "gov.uk", "net.uk",
    "com.pk", "org.pk", "net.pk", "edu.pk", "gov.pk", "gob.pk",
    "com.au", "net.au", "org.au", "edu.au", "gov.au",
    "co.in", "com.in", "net.in", "org.in", "ac.in", "gov.in",
    "com.br", "com.cn", "com.tw", "com.hk", "com.sg", "com.my",
    "co.jp", "co.kr", "co.nz", "co.za", "co.id", "co.th",
    "com.mx", "com.ar", "com.co", "com.pe", "com.ve", "com.eg",
    "com.ng", "com.bd", "com.np", "com.lk", "com.kh", "com.vn",
    "github.io", "gitlab.io", "appspot.com", "herokuapp.com",
    "netlify.app", "vercel.app", "pages.dev", "workers.dev",
    "blogspot.com", "wordpress.com", "tumblr.com", "firebaseapp.com",
    "web.app", "azurewebsites.net", "cloudfront.net", "s3.amazonaws.com",
})

_HOST_RE = re.compile(
    r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}"
)


def normalise_host(host: str) -> str:
    return (host or "").strip().lower().rstrip(".")


@lru_cache(maxsize=8192)
def registrable_domain(host: str) -> str:
    """eTLD+1 approximation: example.co.uk, sub.example.com -> example.com."""
    host = normalise_host(host)
    if not host:
        return ""
    try:
        ipaddress.ip_address(host)
        return host  # IPs are their own site
    except ValueError:
        pass
    labels = host.split(".")
    if len(labels) <= 2:
        return host
    last_two = ".".join(labels[-2:])
    if last_two in _MULTI_PART_SUFFIXES:
        return ".".join(labels[-3:])
    return last_two


def is_first_party(request_host: str, page_host: str) -> bool:
    """True when request and page share a registrable domain.

    No page host (direct navigation, browser-internal) counts as
    first-party so we never block what the user asked for directly.
    """
    if not page_host:
        return True
    return registrable_domain(request_host) == registrable_domain(page_host)


def site_key(host: str) -> str:
    """Allow-list / stats key for a site: its registrable domain."""
    return registrable_domain(host)


def parse_filter_text(text: str) -> dict[str, str]:
    """Parse categorised host rules -> {domain: category}.

    Format: ``! category: ads`` section headers, then ``||domain^``
    (or hosts-style / bare) lines. Rules before any header default to
    "trackers" (honest generic). ``@@`` exceptions and path/wildcard
    rules are ignored, as before. First category wins for duplicates.
    """
    rules: dict[str, str] = {}
    category = "trackers"
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith(("!", "#")):
            match = re.match(r"[!#]\s*category:\s*([a-z]+)", line, re.IGNORECASE)
            if match and match.group(1).lower() in CATEGORIES:
                category = match.group(1).lower()
            continue
        if line.startswith("@@"):
            continue
        if line.startswith("||"):
            line = line[2:].split("^", 1)[0].split("$", 1)[0]
        elif line.startswith(("0.0.0.0 ", "127.0.0.1 ")):
            line = line.split(None, 1)[1].split("#", 1)[0].strip()
        if "/" in line or "*" in line or ":" in line:
            continue
        line = normalise_host(line)
        if _HOST_RE.fullmatch(line) and line not in rules:
            rules[line] = category
    return rules


def parse_filter_list(path: str) -> dict[str, str]:
    try:
        with open(path, "r", encoding="utf-8") as f:
            return parse_filter_text(f.read())
    except (OSError, UnicodeDecodeError):
        return {}


# Small categorised fallback if filters.txt is missing/corrupt, so
# protection never silently drops to zero.
FALLBACK_RULES: dict[str, str] = {
    "doubleclick.net": "ads",
    "googlesyndication.com": "ads",
    "googleadservices.com": "ads",
    "adnxs.com": "ads",
    "amazon-adsystem.com": "ads",
    "outbrain.com": "ads",
    "taboola.com": "ads",
    "criteo.com": "ads",
    "pubmatic.com": "ads",
    "rubiconproject.com": "ads",
    "openx.net": "ads",
    "google-analytics.com": "trackers",
    "googletagmanager.com": "trackers",
    "scorecardresearch.com": "trackers",
    "hotjar.com": "trackers",
    "mixpanel.com": "trackers",
    "segment.io": "trackers",
    "clarity.ms": "trackers",
    "facebook.net": "social",
    "connect.facebook.net": "social",
}


class BlockingEngine:
    """Suffix-matching rule lookup. O(labels) set/dict lookups per request."""

    def __init__(self, rules: dict[str, str] | None = None):
        self.rules: dict[str, str] = dict(rules or {})

    def category_counts(self) -> dict[str, int]:
        counts = Counter(self.rules.values())
        return {cat: counts.get(cat, 0) for cat in CATEGORIES}

    def match_category(self, host: str) -> str | None:
        """Category of the rule matching host or a parent domain, else None."""
        host = normalise_host(host)
        while host:
            category = self.rules.get(host)
            if category is not None:
                return category
            if "." not in host:
                return None
            host = host.split(".", 1)[1]
        return None

    def decide(
        self,
        request_host: str,
        page_host: str = "",
        *,
        is_main_frame: bool = False,
        enabled: bool = True,
        mode: str = "standard",
        allowlisted_sites: frozenset[str] | set[str] = frozenset(),
    ) -> str | None:
        """Return the blocked category, or None to allow the request."""
        if not enabled or is_main_frame or not request_host:
            return None
        if is_never_blocked(request_host):
            return None
        if is_video_compat_allowed(request_host, page_host):
            return None
        if page_host and site_key(page_host) in allowlisted_sites:
            return None
        if is_first_party(request_host, page_host):
            return None
        category = self.match_category(request_host)
        if category is None:
            return None
        if category not in MODE_CATEGORIES.get(mode, MODE_CATEGORIES["standard"]):
            return None
        return category


class PageBlockStats:
    """Blocked-request evidence for one page/site in this session."""

    def __init__(self):
        self.total = 0
        self.by_category: Counter = Counter()
        # domain -> [count, category]
        self.domains: dict[str, list] = {}

    def record(self, host: str, category: str) -> None:
        host = normalise_host(host)
        self.total += 1
        self.by_category[category] += 1
        entry = self.domains.get(host)
        if entry is None:
            self.domains[host] = [1, category]
        else:
            entry[0] += 1

    def sorted_domains(self) -> list[tuple[str, int, str]]:
        return sorted(
            ((host, count, cat) for host, (count, cat) in self.domains.items()),
            key=lambda item: (-item[1], item[0]),
        )


class BlockStatsStore:
    """Per-page stats + session totals. Memory only, never persisted."""

    def __init__(self):
        self.session_total = 0
        self.session_by_category: Counter = Counter()
        self._pages: dict[str, PageBlockStats] = defaultdict(PageBlockStats)

    @staticmethod
    def page_key(page_url: str, page_host: str) -> str:
        """Key stats by page (scheme+host+path, no query/fragment).

        Falls back to the site key when no usable page URL exists, so
        counts still land somewhere honest instead of vanishing.
        """
        if page_url:
            base = page_url.split("#", 1)[0].split("?", 1)[0]
            if "://" in base:
                # Scheme+host are case-insensitive; the path is not
                # (/Foo and /foo are different pages).
                scheme, _, rest = base.partition("://")
                host, slash, path = rest.partition("/")
                return f"{scheme.lower()}://{host.lower()}{slash}{path}"
        return f"site:{site_key(page_host)}" if page_host else "site:unknown"

    MAX_PAGES = 200

    def record(self, page_key: str, host: str, category: str) -> None:
        self.session_total += 1
        self.session_by_category[category] += 1
        if page_key not in self._pages and len(self._pages) >= self.MAX_PAGES:
            self._pages.pop(next(iter(self._pages)))  # oldest first
        self._pages[page_key].record(host, category)

    def for_page(self, page_key: str) -> PageBlockStats:
        return self._pages.get(page_key) or PageBlockStats()

    def clear(self) -> None:
        self.session_total = 0
        self.session_by_category.clear()
        self._pages.clear()
