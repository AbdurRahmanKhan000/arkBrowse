"""Phase 1 foundation tests for arkBrowse.

Pure-logic tests (urltools, settings, filter parsing) run anywhere.
Qt-dependent tests are skipped when PyQt6 is unavailable; run with:
    python -m unittest discover -s tests -v
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from core.settings import SettingsManager
from core.urltools import (
    classify_omnibox_text,
    is_local_or_lan_host,
    origin_key,
    validate_stored_url,
)

try:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtCore import QUrl
    from PyQt6.QtWebEngineWidgets import QWebEngineView  # noqa: F401  (before QApplication)
    from PyQt6.QtWidgets import QApplication

    _app = QApplication.instance() or QApplication(['arkbrowse-test'])
    HAS_QT = True
except Exception:  # pragma: no cover - environment dependent
    HAS_QT = False


class UrlClassificationTests(unittest.TestCase):
    def test_public_addresses_default_https(self):
        self.assertEqual(classify_omnibox_text("google.com"), "https://google.com")
        self.assertEqual(classify_omnibox_text("www.example.com"), "https://www.example.com")
        self.assertEqual(classify_omnibox_text("8.8.8.8"), "https://8.8.8.8")
        self.assertEqual(
            classify_omnibox_text("sub.example.co.uk/path?q=1"),
            "https://sub.example.co.uk/path?q=1",
        )
        self.assertEqual(classify_omnibox_text("example.com."), "https://example.com.")

    def test_local_and_lan_default_http(self):
        for text, expected in [
            ("localhost:8000", "http://localhost:8000"),
            ("localhost", "http://localhost"),
            ("192.168.1.1", "http://192.168.1.1"),
            ("192.168.1.1:8080/admin", "http://192.168.1.1:8080/admin"),
            ("10.0.0.5:3000", "http://10.0.0.5:3000"),
            ("172.16.0.9", "http://172.16.0.9"),
            ("printer.local", "http://printer.local"),
            ("PRINTER.LOCAL", "http://PRINTER.LOCAL"),
            ("intranet:8080", "http://intranet:8080"),
            ("intranet/wiki", "http://intranet/wiki"),
            ("[::1]:8080", "http://[::1]:8080"),
            ("127.0.0.1:5000", "http://127.0.0.1:5000"),
        ]:
            self.assertEqual(classify_omnibox_text(text), expected, text)

    def test_searches_stay_searches(self):
        for text in ["best pizza near me", "google", "what is https", "", "www."]:
            self.assertIsNone(classify_omnibox_text(text), text)

    def test_invalid_ports_are_searches(self):
        for text in ["example.com:99999", "example.com:0", "example.com:abc",
                     "https://example.com:99999/", "localhost:70000"]:
            self.assertIsNone(classify_omnibox_text(text), text)

    def test_dangerous_schemes_never_navigate(self):
        for text in ["javascript:alert(1)", "data:text/html,hi", "blob:https://x/1",
                     "about:config", "view-source:file:///etc/passwd"]:
            self.assertIsNone(classify_omnibox_text(text), text)

    def test_search_bridge_allowlist(self):
        # Typed file/ftp/view-source may navigate; via the start-page
        # search bridge they must become searches (None here).
        self.assertIsNotNone(classify_omnibox_text("file:///C:/x.html"))
        self.assertIsNone(classify_omnibox_text("file:///C:/x.html", from_search_bridge=True))
        self.assertIsNone(classify_omnibox_text("ftp://ftp.example.com/f", from_search_bridge=True))
        self.assertIsNone(
            classify_omnibox_text("view-source:http://example.com", from_search_bridge=True)
        )
        self.assertEqual(
            classify_omnibox_text("localhost:8000", from_search_bridge=True),
            "http://localhost:8000",
        )

    def test_bare_ipv6_and_idn(self):
        self.assertEqual(classify_omnibox_text("2001:db8::1"), "https://[2001:db8::1]")
        self.assertIsNone(classify_omnibox_text("[:::]:80"))
        self.assertEqual(classify_omnibox_text("münchen.de"), "https://münchen.de")

    def test_credentials_rejected(self):
        self.assertIsNone(classify_omnibox_text("user:pass@example.com"))

    def test_local_host_detection(self):
        for host in ["localhost", "x.localhost", "printer.local", "192.168.0.1",
                     "10.1.2.3", "::1", "fe80::1", "nas"]:
            self.assertTrue(is_local_or_lan_host(host), host)
        for host in ["example.com", "8.8.8.8", "2001:db8::1"]:
            self.assertFalse(is_local_or_lan_host(host), host)

    def test_origin_key(self):
        self.assertEqual(origin_key("https://Example.com:443/a"), "https://example.com")
        self.assertEqual(origin_key("http://example.com:8080/a"), "http://example.com:8080")
        self.assertEqual(origin_key("not a url"), "")


class StoredUrlValidationTests(unittest.TestCase):
    def test_valid(self):
        self.assertTrue(validate_stored_url("https://example.com"))
        self.assertTrue(validate_stored_url("http://localhost:8000"))
        self.assertTrue(validate_stored_url("arkbrowse://newtab", allow_new_tab=True))

    def test_invalid(self):
        for url in ["javascript:alert(1)", "file:///etc/passwd", "data:text/html,x",
                    "https://user:pass@example.com", "https://example.com:99999",
                    "arkbrowse://newtab", "", "example.com"]:
            self.assertFalse(validate_stored_url(url), url)


class SettingsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "settings.json")

    def tearDown(self):
        self.tmp.cleanup()

    def test_fresh_defaults_obsidian_dark(self):
        sm = SettingsManager(path=self.path)
        self.assertEqual(sm.get("theme_name"), "Obsidian Dark")
        self.assertEqual(sm.get("homepage_url"), "arkbrowse://newtab")

    def test_no_repo_settings_migration(self):
        # Even if a settings.json sits beside the app, a fresh per-user
        # file must not inherit it. SettingsManager only reads its path.
        sm = SettingsManager(path=self.path)
        self.assertEqual(sm.get("theme_name"), "Obsidian Dark")

    def test_dangerous_homepage_rejected(self):
        sm = SettingsManager(path=self.path)
        self.assertFalse(sm.set("homepage_url", "javascript:alert(1)"))
        self.assertEqual(sm.get("homepage_url"), "arkbrowse://newtab")
        self.assertTrue(sm.set("homepage_url", "http://localhost:8000"))

    def test_bookmark_validation(self):
        sm = SettingsManager(path=self.path)
        self.assertFalse(sm.toggle_bookmark("x", "file:///etc/passwd"))
        self.assertTrue(sm.toggle_bookmark("Example", "https://example.com"))
        self.assertTrue(sm.is_bookmarked("https://example.com"))
        self.assertFalse(sm.toggle_bookmark("Example", "https://example.com"))

    def test_corrupt_settings_fall_back(self):
        with open(self.path, "w") as f:
            f.write("{not json")
        sm = SettingsManager(path=self.path)
        self.assertEqual(sm.get("theme_name"), "Obsidian Dark")
        self.assertIsNotNone(sm.last_error)

    def test_save_failure_surfaces(self):
        sm = SettingsManager(path=self.path)
        # Point the path at a directory: replace() must fail and surface.
        sm.path = self.tmp.name
        self.assertFalse(sm.save())
        self.assertIsNotNone(sm.last_error)

    def test_round_trip(self):
        sm = SettingsManager(path=self.path)
        sm.set("theme_name", "Cyberpunk Neon")
        self.assertTrue(sm.save())
        with open(self.path) as f:
            data = json.load(f)
        self.assertEqual(data["theme_name"], "Cyberpunk Neon")
        sm2 = SettingsManager(path=self.path)
        self.assertEqual(sm2.get("theme_name"), "Cyberpunk Neon")


@unittest.skipUnless(HAS_QT, "PyQt6 not available")
class QtLogicTests(unittest.TestCase):
    def test_navigation_url(self):
        from core.startpage import build_navigation_url, parse_search_pseudo_url

        self.assertEqual(build_navigation_url("localhost:8000", "Google").toString(),
                         "http://localhost:8000")
        self.assertEqual(build_navigation_url("example.com:99999", "Google").scheme(), "https")
        self.assertIn("google.com/search", build_navigation_url("example.com:99999", "Google").toString())
        bridge = parse_search_pseudo_url(QUrl("arkbrowse://search?q=file:///etc/passwd"), "Google")
        self.assertNotEqual(bridge.scheme(), "file")
        self.assertIn("google.com/search", bridge.toString())

    def test_filter_parsing_unchanged(self):
        from core.network import load_blocked_domains, parse_filter_list

        domains = load_blocked_domains()
        self.assertGreater(len(domains), 100)
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
            f.write("||ads.example.com^\n0.0.0.0 tracker.example.net\n# comment\n@@||allowed.example.com^\n")
            path = f.name
        parsed = parse_filter_list(path)
        self.assertIn("ads.example.com", parsed)
        self.assertIn("tracker.example.net", parsed)
        self.assertNotIn("allowed.example.com", parsed)

    def test_interceptor_upgrade_rules(self):
        from PyQt6.QtWebEngineCore import QWebEngineUrlRequestInfo

        from core.network import AdBlockInterceptor, BrowserSessionPolicy

        class FakeInfo:
            def __init__(self, url, method=b"GET", main=True):
                self._url, self._method, self._main = url, method, main
                self.redirected_to = None
                self.blocked = False

            def requestUrl(self):
                return self._url

            def resourceType(self):
                return (QWebEngineUrlRequestInfo.ResourceType.ResourceTypeMainFrame
                        if self._main else
                        QWebEngineUrlRequestInfo.ResourceType.ResourceTypeImage)

            def requestMethod(self):
                return self._method

            def redirect(self, url):
                self.redirected_to = url

            def block(self, blocked):
                self.blocked = blocked

        with tempfile.TemporaryDirectory() as d:
            sm = SettingsManager(path=os.path.join(d, "s.json"))
            policy = BrowserSessionPolicy()
            interceptor = AdBlockInterceptor(sm, policy)

            get_req = FakeInfo(QUrl("http://example.org/page"))
            interceptor.interceptRequest(get_req)
            self.assertEqual(get_req.redirected_to.scheme(), "https")

            post_req = FakeInfo(QUrl("http://example.org/submit"), method=b"POST")
            interceptor.interceptRequest(post_req)
            self.assertIsNone(post_req.redirected_to, "POST must not be auto-upgraded")

            port_req = FakeInfo(QUrl("http://example.org:8080/page"))
            interceptor.interceptRequest(port_req)
            self.assertIsNone(port_req.redirected_to, "custom port must not be upgraded")

            lan_req = FakeInfo(QUrl("http://192.168.1.1/admin"))
            interceptor.interceptRequest(lan_req)
            self.assertIsNone(lan_req.redirected_to)

            sub_req = FakeInfo(QUrl("http://example.org/img.png"), main=False)
            interceptor.interceptRequest(sub_req)
            self.assertIsNone(sub_req.redirected_to)

    def test_permission_policy_isolation(self):
        from core.network import BrowserSessionPolicy

        normal, incognito = BrowserSessionPolicy(), BrowserSessionPolicy()
        normal.remember_permission(QUrl("https://example.com"), "Geolocation", True)
        self.assertTrue(normal.permission_decision(QUrl("https://example.com/x"), "Geolocation"))
        self.assertIsNone(incognito.permission_decision(QUrl("https://example.com"), "Geolocation"))

    def test_download_lists_separated(self):
        from core.views import downloads_list

        normal, incognito = downloads_list(False), downloads_list(True)
        self.assertIsNot(normal, incognito)
        normal.append({"filename": "probe-normal"})
        try:
            self.assertNotIn({"filename": "probe-normal"}, incognito)
        finally:
            normal.remove({"filename": "probe-normal"})


if __name__ == "__main__":
    unittest.main()
