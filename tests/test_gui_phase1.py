"""Headless GUI component tests for arkBrowse Phase 1.

Run with QT_QPA_PLATFORM=offscreen. Skipped when PyQt6 is unavailable.
These construct real BrowserWindow/BrowserView objects; they do not load
real websites.
"""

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
    from PyQt6.QtWebEngineCore import QWebEnginePage
    from PyQt6.QtWebEngineWidgets import QWebEngineView  # noqa: F401
    from PyQt6.QtWidgets import QApplication

    _app = QApplication.instance() or QApplication(['arkbrowse-test'])
    _app.arkbrowse_windows = getattr(_app, "arkbrowse_windows", [])
    HAS_QT = True
except Exception:  # pragma: no cover
    HAS_QT = False


@unittest.skipUnless(HAS_QT, "PyQt6 not available")
class GuiPhase1Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from core.settings import SettingsManager
        from core.window import BrowserWindow

        cls.tmp = tempfile.TemporaryDirectory()
        cls.sm = SettingsManager(path=os.path.join(cls.tmp.name, "settings.json"))
        cls.win = BrowserWindow(cls.sm, incognito=False)
        _app.arkbrowse_windows.append(cls.win)
        cls.win.show()
        _app.processEvents()

    @classmethod
    def tearDownClass(cls):
        cls.win.close()
        _app.processEvents()
        cls.tmp.cleanup()

    def test_window_constructs_with_start_page(self):
        self.win._show_start_page(self.win.current_view())
        self.assertGreaterEqual(self.win.tabs.count(), 1)
        # setHtml pages report an empty url(); the start-page flag is the
        # reliable marker (and what the search-bridge origin check uses).
        self.assertTrue(self.win.current_view()._ark_start_page)

    def test_split_active_pane_and_ctrl_w(self):
        win = self.win
        win.toggle_split_view(force=True)
        _app.processEvents()
        self.assertEqual(win._active_pane, "split")
        self.assertIs(win.active_view(), win.split_view)
        tabs_before = win.tabs.count()
        win._close_active()  # Ctrl+W with split focused
        _app.processEvents()
        self.assertTrue(win.split_panel.isHidden())
        self.assertEqual(win.tabs.count(), tabs_before, "Ctrl+W closed a tab instead of split")
        self.assertEqual(win._active_pane, "main")

    def test_incognito_isolation(self):
        from core.window import BrowserWindow

        inc = BrowserWindow(self.sm, incognito=True)
        _app.arkbrowse_windows.append(inc)
        inc.show()
        _app.processEvents()
        try:
            self.assertIsNot(inc.profile, self.win.profile)
            self.assertIsNot(inc.session_policy, self.win.session_policy)
            # Bookmarks must not persist from incognito.
            before = len(self.sm.get_bookmarks())
            # Incognito check runs before any URL handling, so no real
            # navigation is needed to prove bookmarks cannot persist.
            inc._toggle_current_bookmark()
            self.assertEqual(len(self.sm.get_bookmarks()), before)
            # Normal window opened from incognito gets the normal profile.
            inc._open_new_window()
            _app.processEvents()
            normal = _app.arkbrowse_windows[-1]
            try:
                self.assertFalse(normal.incognito)
                self.assertIs(normal.profile, self.win.profile)
                self.assertIs(normal.session_policy, self.win.session_policy)
            finally:
                normal.close()
                _app.processEvents()
        finally:
            inc.close()
            _app.processEvents()

    def test_navigation_gating(self):
        page = self.win.current_view().page()
        typed = QWebEnginePage.NavigationType.NavigationTypeTyped
        clicked = QWebEnginePage.NavigationType.NavigationTypeLinkClicked
        # Dangerous schemes never navigate top-level.
        self.assertFalse(page.acceptNavigationRequest(QUrl("javascript:alert(1)"), clicked, True))
        self.assertFalse(page.acceptNavigationRequest(QUrl("data:text/html,hi"), clicked, True))
        self.assertFalse(page.acceptNavigationRequest(QUrl("file:///etc/passwd"), clicked, True))
        self.assertTrue(page.acceptNavigationRequest(QUrl("file:///tmp/x.html"), typed, True))
        self.assertFalse(
            page.acceptNavigationRequest(QUrl("view-source:file:///etc/passwd"), clicked, True)
        )
        self.assertTrue(page.acceptNavigationRequest(QUrl("https://example.com/"), clicked, True))
        # Search bridge honoured only from the start page.
        self.win._show_start_page(self.win.current_view())
        self.assertTrue(self.win.current_view()._ark_start_page)
        self.assertFalse(
            page.acceptNavigationRequest(QUrl("arkbrowse://search?q=example.com"), typed, True)
        )

    def test_permission_default_deny_and_memory(self):
        import core.views as views

        granted_calls = []

        class FakeBox:
            class Icon:
                Question = 1

            class ButtonRole:
                AcceptRole = 1
                RejectRole = 2

            def __init__(self, parent=None):
                self._buttons = []

            def setIcon(self, *_a):
                pass

            def setWindowTitle(self, *_a):
                pass

            def setText(self, *_a):
                pass

            def setInformativeText(self, *_a):
                pass

            def addButton(self, label, role):
                btn = object()
                self._buttons.append((label, btn))
                return btn

            def setDefaultButton(self, *_a):
                pass

            def exec(self):
                return 0

            def clickedButton(self):
                # Simulate user pressing Block (second button).
                return self._buttons[1][1]

        original = views.QMessageBox
        views.QMessageBox = FakeBox
        try:
            page = self.win.current_view().page()
            origin = QUrl("https://permission-test.example")
            page._on_feature_permission(
                origin, QWebEnginePage.Feature.Geolocation
            )
            decision = self.win.session_policy.permission_decision(origin, "Geolocation")
            self.assertFalse(decision, "default prompt choice must deny")
            granted_calls.append(decision)
        finally:
            views.QMessageBox = original

    def test_settings_dialog_mnemonic(self):
        from core.dialogs import SettingsDialog

        dlg = SettingsDialog(self.sm, on_apply=lambda: None, parent=self.win)
        self.assertEqual(dlg.adblock_check.text(), "Block ads && known trackers")
        dlg.close()

    def test_themes_and_styles(self):
        from core.config import THEME_PALETTES
        from core.styles import build_stylesheet

        for palette in THEME_PALETTES.values():
            for incognito in (False, True):
                qss = build_stylesheet(palette, incognito=incognito)
                self.assertIn("SplitPanel", qss)


if __name__ == "__main__":
    unittest.main()
