"""Pure-Python URL classification and validation for arkBrowse.

This module deliberately has no Qt dependency so the security-sensitive
URL rules (scheme allowlist, local/LAN detection, port validation) can be
unit-tested without a GUI stack, and shared by the omnibox, the start-page
search bridge, settings validation, and the network interceptor.
"""

from __future__ import annotations

import ipaddress
import re
from urllib.parse import urlsplit

# Schemes a user may navigate to by typing in the omnibox.
TYPED_SCHEMES = {"http", "https", "ftp", "file"}
# Schemes the start-page search bridge may produce. A web page must never
# be able to turn the bridge into a file:/javascript:/data: navigation.
BRIDGE_SCHEMES = {"http", "https"}
# Schemes allowed for stored URLs (homepage, bookmarks).
STORED_SCHEMES = {"http", "https"}

_SCHEME_RE = re.compile(r"^([a-zA-Z][a-zA-Z0-9+.-]*):(.*)$", re.DOTALL)
_LABEL_RE = re.compile(r"^[^\W_](?:[^\W_-]*[^\W_])?$", re.UNICODE)


def split_scheme(text: str) -> tuple[str, str] | None:
    """Return (scheme, rest) if text starts with a scheme, else None.

    A bare ``host:port`` is not a scheme: ``localhost:8000`` and
    ``example.com:8080`` must not be read as scheme ``localhost``.
    """
    match = _SCHEME_RE.match(text.strip())
    if not match:
        return None
    scheme, rest = match.group(1).lower(), match.group(2)
    if rest.startswith("//"):
        return scheme, rest
    # scheme:path forms we recognise explicitly.
    if scheme in {"view-source", "javascript", "data", "blob", "about", "file", "arkbrowse"}:
        return scheme, rest
    # host:port (digits after the colon) is not a scheme.
    if re.match(r"^\d+(?:[/?#]|$)", rest):
        return None
    # A single label followed by ':' and a path is ambiguous; only treat
    # known schemes as schemes (handled above).
    return None


def _parse_host_port(host_part: str) -> tuple[str, int | None] | None:
    """Parse ``host``, ``host:port``, ``[ipv6]`` or ``[ipv6]:port``.

    Returns (host, port-or-None), or None if the port is present but
    invalid (non-numeric, 0, or > 65535).
    """
    host_part = host_part.strip()
    if not host_part:
        return None
    if host_part.startswith("["):
        end = host_part.find("]")
        if end == -1:
            return None
        host = host_part[1:end]
        rest = host_part[end + 1 :]
        if rest == "":
            return host, None
        if not rest.startswith(":"):
            return None
        port_text = rest[1:]
    elif host_part.count(":") == 1:
        host, port_text = host_part.rsplit(":", 1)
        if port_text == "":
            return None
    elif ":" in host_part:
        # Bare IPv6 without brackets: whole thing is the host, no port.
        return host_part, None
    else:
        return host_part, None
    if not port_text.isdigit():
        return None
    port = int(port_text)
    if not 1 <= port <= 65535:
        return None
    return host, port


def _is_ip(host: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    candidate = host.split("%", 1)[0]  # strip IPv6 zone id
    try:
        return ipaddress.ip_address(candidate)
    except ValueError:
        return None


def is_local_or_lan_host(host: str) -> bool:
    """True for loopback, private/LAN, link-local, .local and intranet hosts.

    These default to plain HTTP (dev servers, router pages, printers) and
    are exempt from HTTPS upgrading/warnings.
    """
    if not host:
        return False
    host = host.strip().lower().rstrip(".")
    if host == "localhost" or host.endswith(".localhost"):
        return True
    if host.endswith(".local"):
        return True
    address = _is_ip(host)
    if address is not None:
        if address.is_loopback or address.is_link_local or address.is_unspecified:
            return True
        # RFC1918 private IPv4 and unique-local IPv6 (fc00::/7) only;
        # ipaddress.is_private also covers documentation/reserved ranges,
        # which must not be treated as LAN.
        private_nets = (
            ipaddress.ip_network("10.0.0.0/8"),
            ipaddress.ip_network("172.16.0.0/12"),
            ipaddress.ip_network("192.168.0.0/16"),
            ipaddress.ip_network("100.64.0.0/10"),
            ipaddress.ip_network("fc00::/7"),
        )
        return any(address in net for net in private_nets if address.version == net.version)
    # Single-label intranet host name, e.g. "printer" or "nas-box".
    if "." not in host and _LABEL_RE.match(host):
        return True
    return False


def _valid_hostname(host: str) -> bool:
    host = host.rstrip(".")
    if not host or len(host) > 253:
        return False
    if _is_ip(host) is not None:
        return True
    labels = host.split(".")
    if len(labels) < 2:
        return False
    for label in labels:
        if not 1 <= len(label) <= 63 or not _LABEL_RE.match(label):
            return False
    tld = labels[-1]
    # TLD: letters (incl. IDN) or punycode; "local" allowed for mDNS.
    return bool(re.fullmatch(r"(?:[^\W\d_]{2,63}|xn--[a-z0-9-]{2,59}|local)", tld, re.UNICODE | re.IGNORECASE))


def classify_omnibox_text(text: str, *, from_search_bridge: bool = False) -> str | None:
    """Classify omnibox text.

    Returns a normalised URL string if the text is a navigable address,
    or None if it should be treated as a search query.
    """
    text = text.strip()
    if not text or any(ch.isspace() for ch in text):
        return None

    scheme_info = split_scheme(text)
    if scheme_info is not None:
        scheme, rest = scheme_info
        allowed = BRIDGE_SCHEMES if from_search_bridge else TYPED_SCHEMES
        if scheme == "view-source" and not from_search_bridge:
            inner = rest.strip()
            inner_info = split_scheme(inner)
            if inner_info and inner_info[0] in {"http", "https"}:
                return "view-source:" + inner
            return None
        if scheme not in allowed:
            return None
        if scheme == "file":
            return text
        # http/https/ftp need a real host and a valid port.
        try:
            parts = urlsplit(text)
            host = parts.hostname or ""
            _ = parts.port  # raises ValueError on invalid port
        except ValueError:
            return None
        if not host:
            return None
        if _is_ip(host) is None and not _valid_hostname(host) and not is_local_or_lan_host(host):
            return None
        return text

    # Bare address: host[:port][/path][?query][#fragment]
    host_part = re.split(r"[/?#]", text, maxsplit=1)[0]
    # Reject userinfo in bare addresses (credentials belong nowhere here).
    if "@" in host_part:
        return None
    parsed = _parse_host_port(host_part)
    if parsed is None:
        return None
    host, port = parsed
    suffix = text[len(host_part) :]

    address = _is_ip(host)
    if address is not None:
        scheme = "http" if is_local_or_lan_host(host) else "https"
        host_text = f"[{host}]" if address.version == 6 else host
        port_text = f":{port}" if port is not None else ""
        return f"{scheme}://{host_text}{port_text}{suffix}"

    if host.lower().startswith("www."):
        if not _valid_hostname(host):
            return None
        scheme = "http" if is_local_or_lan_host(host) else "https"
        port_text = f":{port}" if port is not None else ""
        return f"{scheme}://{host}{port_text}{suffix}"

    if _valid_hostname(host):
        scheme = "http" if is_local_or_lan_host(host) else "https"
        port_text = f":{port}" if port is not None else ""
        return f"{scheme}://{host}{port_text}{suffix}"

    # Bare "localhost" is always an address. Other single-label intranet
    # hosts only count when a port or path makes the intent clear; a
    # bare word stays a search query.
    if host.lower() == "localhost" or (
        "." not in host and _LABEL_RE.match(host) and (port is not None or suffix)
    ):
        port_text = f":{port}" if port is not None else ""
        return f"http://{host}{port_text}{suffix}"

    return None


def looks_like_url_text(text: str, *, from_search_bridge: bool = False) -> bool:
    return classify_omnibox_text(text, from_search_bridge=from_search_bridge) is not None


def validate_stored_url(url: str, *, allow_new_tab: bool = False) -> bool:
    """Validate a homepage/bookmark URL before it is persisted.

    Only http/https with a real host, a valid port, and no embedded
    credentials are stored. ``arkbrowse://newtab`` is allowed for the
    homepage only.
    """
    if not isinstance(url, str) or not url or len(url) > 4096:
        return False
    if allow_new_tab and url in ("arkbrowse://newtab", "arkbrowse:newtab"):
        return True
    try:
        parts = urlsplit(url.strip())
        host = parts.hostname or ""
        if parts.port == 0:
            return False
    except ValueError:
        return False
    if parts.scheme.lower() not in STORED_SCHEMES:
        return False
    if parts.username or parts.password:
        return False
    if not host:
        return False
    return _is_ip(host) is not None or _valid_hostname(host) or is_local_or_lan_host(host)


def origin_key(url: str) -> str:
    """scheme://host:port origin string for permission decisions."""
    try:
        parts = urlsplit(url)
        host = (parts.hostname or "").lower()
        port = parts.port
    except ValueError:
        return ""
    if not parts.scheme or not host:
        return ""
    default = {"http": 80, "https": 443}.get(parts.scheme.lower())
    display_host = f"[{host}]" if ":" in host else host
    if port is None or port == default:
        return f"{parts.scheme.lower()}://{display_host}"
    return f"{parts.scheme.lower()}://{display_host}:{port}"
