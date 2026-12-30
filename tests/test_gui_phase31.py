"""Phase 3.1 GUI: diagnostics crash regression, settings clipping."""

import os
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--no-sandbox --disable-gpu")

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication, QScrollArea

from core.dialogs import SettingsDialog
from core.settings import SettingsManager
from core.window import BrowserWindow

APP = QApplication.instance() or QApplication(["arkbrowse-test-phase31"])
APP.arkbrowse_windows = getattr(APP, "arkbrowse_windows", [])


def pump(seconds=1.2):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        APP.processEvents()
        time.sleep(0.02)


class DiagnosticsCrashRegressionTests(unittest.TestCase):
    def test_settings_diagnostics_button_click_window_survives(self):
        """Owner crash 2026-12-30: clicking Open diagnostics exited
        the app. Click the real button inside the modal Settings
        dialog; the window must survive and diagnostics must render."""
        with tempfile.TemporaryDirectory() as d:
            sm = SettingsManager(path=os.path.join(d, "s.json"))
            sm.set("remember_me_enabled", True)
            win = BrowserWindow(sm)
            APP.arkbrowse_windows.append(win)
            win.show()
            pump(0.4)
            before = win.tabs.count()

            def click_diagnostics():
                for widget in APP.topLevelWidgets():
                    if isinstance(widget, SettingsDialog) and widget.isVisible():
                        widget.diagnostics_btn.click()
                        return
                raise AssertionError("Settings dialog not found")

            QTimer.singleShot(300, click_diagnostics)
            win._open_settings()  # modal exec; click fires inside it
            pump(1.5)
            self.assertTrue(win.isVisible())
            self.assertEqual(win.tabs.count(), before + 1)
            self.assertEqual(win.current_view().url().toString(),
                             "arkbrowse://diagnostics")
            # Page actually rendered (title from the diagnostics HTML).
            self.assertIn("Diagnostics", win.current_view().title())
            win.close()
            pump(0.2)

    def test_typed_diagnostics_and_palette_path_survive(self):
        with tempfile.TemporaryDirectory() as d:
            sm = SettingsManager(path=os.path.join(d, "s.json"))
            win = BrowserWindow(sm)
            APP.arkbrowse_windows.append(win)
            win.show()
            pump(0.3)
            win.open_diagnostics()
            pump(1.0)
            self.assertTrue(win.isVisible())
            self.assertEqual(win.current_view().url().toString(),
                             "arkbrowse://diagnostics")
            win.close()
            pump(0.2)


class ProfileModeSwitchTests(unittest.TestCase):
    def test_remember_toggle_on_live_profile_waits_for_restart(self):
        """Switching storage mode on an in-use profile segfaulted in
        the combined suite (and is the Windows diagnostics-exit
        suspect): applied mode must stay until restart."""
        from PyQt6.QtWebEngineCore import QWebEngineProfile
        from core.views import apply_profile_settings

        with tempfile.TemporaryDirectory() as d:
            sm = SettingsManager(path=os.path.join(d, "s.json"))
            profile = QWebEngineProfile(APP)
            apply_profile_settings(profile, sm)
            self.assertEqual(
                profile.httpCacheType(),
                QWebEngineProfile.HttpCacheType.MemoryHttpCache,
            )
            sm.set("remember_me_enabled", True)
            apply_profile_settings(profile, sm)  # must not switch/crash
            self.assertEqual(
                profile.httpCacheType(),
                QWebEngineProfile.HttpCacheType.MemoryHttpCache,
            )
            self.assertFalse(profile._ark_applied_remember)


class SettingsClippingTests(unittest.TestCase):
    def test_labels_short_hints_wrap_no_horizontal_scroll(self):
        with tempfile.TemporaryDirectory() as d:
            sm = SettingsManager(path=os.path.join(d, "s.json"))
            dlg = SettingsDialog(sm, on_apply=lambda: None)
            try:
                self.assertEqual(dlg.remember_check.text(), "Remember me")
                self.assertEqual(
                    dlg.hardware_video_check.text(),
                    "Hardware video acceleration",
                )
                self.assertIsNotNone(dlg.diagnostic_logging_check)
                self.assertFalse(dlg.diagnostic_logging_check.isChecked())
                scrolls = dlg.findChildren(QScrollArea)
                self.assertTrue(scrolls)
                from PyQt6.QtCore import Qt
                self.assertEqual(
                    scrolls[0].horizontalScrollBarPolicy(),
                    Qt.ScrollBarPolicy.ScrollBarAlwaysOff,
                )
                self.assertGreaterEqual(dlg.minimumWidth(), 560)
                self.assertIn("match this running session",
                              dlg.restart_status_label.text())
            finally:
                dlg.close()


if __name__ == "__main__":
    unittest.main()
