"""UI redesign tests: red brand, start page, settings, perf caches."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--no-sandbox")

try:
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QApplication, QScrollArea
    from PyQt6.QtWebEngineWidgets import QWebEngineView  # noqa: F401

    QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)

    _app = QApplication.instance() or QApplication(["arkbrowse-test-ui"])
    _app.arkbrowse_windows = getattr(_app, "arkbrowse_windows", [])
    HAS_QT = True
except Exception:  # pragma: no cover
    HAS_QT = False


@unittest.skipUnless(HAS_QT, "PyQt6 unavailable")
class BrandTests(unittest.TestCase):
    def test_no_blue_or_cyan_brand_accent(self):
        from core.config import BRAND_RED, THEME_PALETTES

        for name, palette in THEME_PALETTES.items():
            accent = palette["accent"].lower()
            self.assertNotIn(accent, ("#00e5ff", "#3b82f6", "#2563eb"), name)
            # Every theme's accent is in the red family (R dominant).
            r, g, b = (int(accent[i:i + 2], 16) for i in (1, 3, 5))
            self.assertGreater(r, g + 40, name)
            self.assertGreater(r, b + 20, name)
        self.assertEqual(THEME_PALETTES["Obsidian Dark"]["accent"], BRAND_RED)
        self.assertEqual(THEME_PALETTES["Obsidian Dark"]["bg"], "#101114")

    def test_stylesheet_checkbox_tick_and_red_focus(self):
        from core.config import THEME_PALETTES
        from core.styles import build_stylesheet

        qss = build_stylesheet(THEME_PALETTES["Obsidian Dark"])
        self.assertIn("QCheckBox::indicator:checked", qss)
        self.assertIn("check-white.png", qss)
        self.assertIn("#FF3B30", qss)
        self.assertNotIn("#00E5FF", qss)


@unittest.skipUnless(HAS_QT, "PyQt6 unavailable")
class StartPageTests(unittest.TestCase):
    def test_red_logo_no_favourites_and_live_pills(self):
        from core.config import THEME_PALETTES
        from core.startpage import build_start_page_html

        html = build_start_page_html(
            THEME_PALETTES["Obsidian Dark"], "Google",
            bookmarks=[{"title": "GitHub", "url": "https://github.com"},
                       {"title": "<b>x</b>", "url": "https://example.com"}],
            blocked_count=7, https_count=2,
        )
        self.assertIn("data:image/png;base64", html)  # real red shield
        # Owner direction 2026-12-30: no favourite-site blocks.
        self.assertNotIn("Favourites", html)
        self.assertNotIn("https://github.com", html)
        self.assertIn('id="ark-pill-blocked"', html)
        self.assertIn("7 blocked requests", html)
        self.assertIn('id="ark-pill-https"', html)
        self.assertNotIn("#00E5FF", html)

    def test_incognito_hides_bookmarks(self):
        from core.config import THEME_PALETTES
        from core.startpage import build_start_page_html

        html = build_start_page_html(
            THEME_PALETTES["Obsidian Dark"], "Google", incognito=True,
            bookmarks=[{"title": "SecretSite", "url": "https://example.com"}],
        )
        self.assertNotIn("SecretSite", html)
        self.assertIn("Private window", html)


@unittest.skipUnless(HAS_QT, "PyQt6 unavailable")
class SettingsDialogUiTests(unittest.TestCase):
    def test_header_about_and_scroll(self):
        from core.dialogs import SettingsDialog
        from core.settings import SettingsManager

        with tempfile.TemporaryDirectory() as d:
            sm = SettingsManager(path=os.path.join(d, "s.json"))
            dlg = SettingsDialog(sm, on_apply=lambda: None)
            self.assertFalse(dlg.windowIcon().isNull())
            self.assertTrue(dlg.findChildren(QScrollArea))
            labels = [w.text() for w in dlg.findChildren(type(dlg.theme_combo).__mro__[1])] if False else []
            from PyQt6.QtWidgets import QLabel

            texts = " ".join(w.text() for w in dlg.findChildren(QLabel))
            self.assertIn("ARK Ecosystem", texts)
            self.assertIn("arkBrowse Settings", texts)


@unittest.skipUnless(HAS_QT, "PyQt6 unavailable")
class PerfCacheTests(unittest.TestCase):
    def test_settings_revision_and_interceptor_snapshot(self):
        from core.network import AdBlockInterceptor, BrowserSessionPolicy
        from core.settings import SettingsManager

        with tempfile.TemporaryDirectory() as d:
            sm = SettingsManager(path=os.path.join(d, "s.json"))
            rev = sm.revision
            sm.set("blocking_mode", "strict")
            self.assertGreater(sm.revision, rev)
            interceptor = AdBlockInterceptor(sm, BrowserSessionPolicy())
            snap1 = interceptor._settings_snapshot()
            snap2 = interceptor._settings_snapshot()
            self.assertIs(snap1, snap2)  # cached, no per-request rebuild
            self.assertEqual(snap1[1], "strict")
            sm.set("blocking_mode", "standard")
            self.assertEqual(interceptor._settings_snapshot()[1], "standard")

    def test_profile_memory_cache_and_bfcache(self):
        from PyQt6.QtWebEngineCore import (
            QWebEngineProfile,
            QWebEngineSettings,
        )

        from core.settings import SettingsManager
        from core.views import apply_profile_settings

        with tempfile.TemporaryDirectory() as d:
            sm = SettingsManager(path=os.path.join(d, "s.json"))
            profile = QWebEngineProfile()
            apply_profile_settings(profile, sm)
            self.assertEqual(
                profile.httpCacheType(),
                QWebEngineProfile.HttpCacheType.MemoryHttpCache,
            )
            self.assertGreaterEqual(profile.httpCacheMaximumSize(), 128 * 1024 * 1024)
            attrs = QWebEngineSettings.WebAttribute
            self.assertFalse(profile.settings().testAttribute(attrs.DnsPrefetchEnabled))


if __name__ == "__main__":
    unittest.main()
