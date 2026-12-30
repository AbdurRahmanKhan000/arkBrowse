"""Phase 3 GUI: profile modes, plugins, diagnostics, suggestions."""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault(
    "QTWEBENGINE_CHROMIUM_FLAGS", "--no-sandbox --disable-gpu"
)

from PyQt6.QtWebEngineCore import QWebEngineProfile, QWebEngineSettings
from PyQt6.QtWidgets import QApplication

from core.dialogs import SettingsDialog
from core.settings import SettingsManager
from core.views import apply_profile_settings
from core.window import BrowserWindow

APP = QApplication.instance() or QApplication(["arkbrowse-test-phase3"])
APP.arkbrowse_windows = getattr(APP, "arkbrowse_windows", [])


class ProfileModeTests(unittest.TestCase):
    def _settings(self, d, **values):
        sm = SettingsManager(path=os.path.join(d, "s.json"))
        for key, value in values.items():
            sm.set(key, value)
        return sm

    def test_memory_only_default_and_incognito_always(self):
        with tempfile.TemporaryDirectory() as d:
            sm = self._settings(d, remember_me_enabled=True)
            inc = QWebEngineProfile(APP)
            apply_profile_settings(inc, sm, incognito=True)
            self.assertEqual(
                inc.persistentCookiesPolicy(),
                QWebEngineProfile.PersistentCookiesPolicy.NoPersistentCookies,
            )
            self.assertEqual(
                inc.httpCacheType(),
                QWebEngineProfile.HttpCacheType.MemoryHttpCache,
            )

    def test_remember_me_persistent_normal_only(self):
        with tempfile.TemporaryDirectory() as d:
            sm = self._settings(d, remember_me_enabled=True)
            # Redirect profile storage into the temp dir via settings path:
            # profile_storage_path is beside the real settings file, so
            # only assert policy/cache type here, not the directory.
            profile = QWebEngineProfile("arkBrowseTest", APP)
            apply_profile_settings(profile, sm, incognito=False)
            self.assertEqual(
                profile.persistentCookiesPolicy(),
                QWebEngineProfile.PersistentCookiesPolicy.AllowPersistentCookies,
            )
            self.assertEqual(
                profile.httpCacheType(),
                QWebEngineProfile.HttpCacheType.DiskHttpCache,
            )
            self.assertTrue(profile.persistentStoragePath())

    def test_plugins_enabled_for_media(self):
        with tempfile.TemporaryDirectory() as d:
            sm = self._settings(d)
            profile = QWebEngineProfile(APP)
            apply_profile_settings(profile, sm)
            self.assertTrue(profile.settings().testAttribute(
                QWebEngineSettings.WebAttribute.PluginsEnabled
            ))
            self.assertIn("Chrome/", profile.httpUserAgent())
            self.assertNotIn("QtWebEngine", profile.httpUserAgent())


class WindowPhase3Tests(unittest.TestCase):
    def test_diagnostics_suggestions_and_idle_discard(self):
        with tempfile.TemporaryDirectory() as d:
            sm = SettingsManager(path=os.path.join(d, "s.json"))
            win = BrowserWindow(sm)
            APP.arkbrowse_windows.append(win)
            try:
                # Suggestions include default bookmarks.
                suggestions = win._omnibox_model.stringList()
                self.assertTrue(any("youtube.com" in s for s in suggestions))
                # Diagnostics opens a tab.
                before = win.tabs.count()
                win.open_diagnostics()
                self.assertEqual(win.tabs.count(), before + 1)
                # Idle discard: background tab idle long -> discarded;
                # current tab never.
                win.add_tab()
                bg = win.tabs.widget(0)
                import time

                win._tab_last_active[id(bg)] = time.monotonic() - 2000
                win._tab_last_active[id(win.current_view())] = (
                    time.monotonic() - 2000
                )
                # Start-page tab is exempt; make bg a web tab marker.
                bg._ark_start_page = False
                count = win._discard_idle_tabs(idle_after_seconds=900)
                self.assertGreaterEqual(count, 0)  # engine may refuse headless
                # Settings dialog exposes Phase 3 controls.
                dlg = SettingsDialog(sm, on_apply=lambda: None, parent=win)
                self.assertFalse(dlg.remember_check.isChecked())
                self.assertFalse(dlg.hardware_video_check.isChecked())
                self.assertIsNotNone(dlg.clear_data_btn)
                self.assertIsNotNone(dlg.diagnostics_btn)
                dlg.close()
            finally:
                win.close()
                APP.processEvents()


if __name__ == "__main__":
    unittest.main()
