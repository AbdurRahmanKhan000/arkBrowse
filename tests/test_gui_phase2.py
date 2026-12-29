"""Headless GUI tests for Phase 2 blocking. QT_QPA_PLATFORM=offscreen."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--no-sandbox")

try:
    from PyQt6.QtCore import QUrl
    from PyQt6.QtWebEngineCore import QWebEngineUrlRequestInfo
    from PyQt6.QtWidgets import QApplication

    _app = QApplication.instance() or QApplication(["arkbrowse-test2"])
    _app.arkbrowse_windows = getattr(_app, "arkbrowse_windows", [])
    HAS_QT = True
except Exception:  # pragma: no cover
    HAS_QT = False


class FakeInfo:
    def __init__(self, url, first_party="", main=False, method=b"GET"):
        self._url, self._first, self._main, self._method = url, first_party, main, method
        self.blocked = False
        self.redirected_to = None

    def requestUrl(self):
        return self._url

    def firstPartyUrl(self):
        return QUrl(self._first)

    def resourceType(self):
        return (QWebEngineUrlRequestInfo.ResourceType.ResourceTypeMainFrame
                if self._main else
                QWebEngineUrlRequestInfo.ResourceType.ResourceTypeScript)

    def requestMethod(self):
        return self._method

    def block(self, blocked):
        self.blocked = blocked

    def redirect(self, url):
        self.redirected_to = url


@unittest.skipUnless(HAS_QT, "PyQt6 unavailable")
class InterceptorPhase2Tests(unittest.TestCase):
    def setUp(self):
        from core.network import AdBlockInterceptor, BrowserSessionPolicy
        from core.settings import SettingsManager

        self._tmp = tempfile.TemporaryDirectory()
        self.sm = SettingsManager(path=os.path.join(self._tmp.name, "s.json"))
        self.policy = BrowserSessionPolicy()
        self.interceptor = AdBlockInterceptor(self.sm, self.policy)

    def tearDown(self):
        self._tmp.cleanup()

    def test_third_party_blocked_main_and_first_party_allowed(self):
        req = FakeInfo(QUrl("https://ads.doubleclick.net/x.js"),
                       "https://news.example.com/article")
        self.interceptor.interceptRequest(req)
        self.assertTrue(req.blocked)
        self.assertEqual(self.policy.blocked_count, 1)
        stats = self.policy.block_stats.for_page("https://news.example.com/article")
        self.assertEqual(stats.by_category["ads"], 1)

        main = FakeInfo(QUrl("https://doubleclick.net/"),
                        "https://doubleclick.net/", main=True)
        self.interceptor.interceptRequest(main)
        self.assertFalse(main.blocked)

        first = FakeInfo(QUrl("https://cdn.example.com/app.js"),
                         "https://www.example.com/")
        self.interceptor.interceptRequest(first)
        self.assertFalse(first.blocked)

    def test_paused_site_and_strict_mode(self):
        self.sm.set_blocking_paused("example.com", True)
        req = FakeInfo(QUrl("https://ads.doubleclick.net/x.js"),
                       "https://www.example.com/")
        self.interceptor.interceptRequest(req)
        self.assertFalse(req.blocked)

        social = FakeInfo(QUrl("https://connect.facebook.net/sdk.js"),
                          "https://other.example.org/")
        self.interceptor.interceptRequest(social)
        self.assertFalse(social.blocked, "social allowed in Standard")
        self.sm.set("blocking_mode", "strict")
        social2 = FakeInfo(QUrl("https://connect.facebook.net/sdk.js"),
                           "https://other.example.org/")
        self.interceptor.interceptRequest(social2)
        self.assertTrue(social2.blocked, "social blocked in Strict")

    def test_incognito_pause_session_only(self):
        from core.network import AdBlockInterceptor, BrowserSessionPolicy

        inc_policy = BrowserSessionPolicy()
        inc = AdBlockInterceptor(self.sm, inc_policy, incognito=True)
        # Persisted pause must NOT apply inside incognito.
        self.sm.set_blocking_paused("example.com", True)
        req = FakeInfo(QUrl("https://ads.doubleclick.net/x.js"),
                       "https://www.example.com/")
        inc.interceptRequest(req)
        self.assertTrue(req.blocked)
        # Session pause applies, and writes nothing to settings.
        inc_policy.set_session_blocking_paused("example.com", True)
        req2 = FakeInfo(QUrl("https://ads.doubleclick.net/x.js"),
                        "https://www.example.com/")
        inc.interceptRequest(req2)
        self.assertFalse(req2.blocked)
        self.assertEqual(self.sm.blocking_allowlist(), ["example.com"])


@unittest.skipUnless(HAS_QT, "PyQt6 unavailable")
class DialogPhase2Tests(unittest.TestCase):
    def test_settings_dialog_mode_and_allowlist(self):
        from core.dialogs import SettingsDialog
        from core.settings import SettingsManager

        with tempfile.TemporaryDirectory() as d:
            sm = SettingsManager(path=os.path.join(d, "s.json"))
            sm.set_blocking_paused("example.com", True)
            dlg = SettingsDialog(sm, on_apply=lambda: None)
            self.assertEqual(dlg.allowlist_widget.count(), 1)
            dlg.blocking_mode_combo.setCurrentIndex(1)
            dlg.allowlist_widget.setCurrentRow(0)
            dlg._remove_allowlisted_site()
            dlg._save()
            self.assertEqual(sm.get("blocking_mode"), "strict")
            self.assertEqual(sm.blocking_allowlist(), [])


if __name__ == "__main__":
    unittest.main()
