"""Phase 3.2 GUI: shield video note, smooth progress, settings."""

import os
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault(
    "QTWEBENGINE_CHROMIUM_FLAGS", "--no-sandbox --disable-gpu"
)

from PyQt6.QtCore import QUrl
from PyQt6.QtWidgets import QApplication

from core.dialogs import SettingsDialog
from core.settings import SettingsManager
from core.window import BrowserWindow

APP = QApplication.instance() or QApplication(["arkbrowse-test-phase32"])
APP.arkbrowse_windows = getattr(APP, "arkbrowse_windows", [])


def pump(seconds=0.6):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        APP.processEvents()
        time.sleep(0.02)


class Phase32GuiTests(unittest.TestCase):
    def _window(self, d):
        sm = SettingsManager(path=os.path.join(d, "s.json"))
        win = BrowserWindow(sm)
        APP.arkbrowse_windows.append(win)
        win.show()
        pump(0.4)
        return sm, win

    def test_shield_video_auto_pause_note_and_override_button(self):
        with tempfile.TemporaryDirectory() as d:
            _sm, win = self._window(d)
            view = win.current_view()
            view.setUrl(QUrl("https://www.youtube.com/watch?v=test"))
            pump(0.3)
            win._sidebar_open = True
            win._sidebar_tab = "privacy"
            win._populate_sidebar()
            texts = [win.side_list.item(i).text()
                     for i in range(win.side_list.count())]
            self.assertTrue(any("Video compatibility ON" in t for t in texts),
                            texts)
            self.assertIn("Block trackers on youtube.com anyway",
                          win.side_footer_btn.text())
            # One-tap override forces blocking for this session.
            win._on_side_footer_action()
            self.assertIn("youtube.com",
                          win.session_policy.video_force_blocking_sites)
            win.close()
            pump(0.2)

    def test_smooth_progress_never_exceeds_reported(self):
        with tempfile.TemporaryDirectory() as d:
            _sm, win = self._window(d)
            view = win.current_view()
            win._on_load_started(view)
            win._on_load_progress(view, 40)
            for _ in range(30):
                win._tick_progress()
                self.assertLessEqual(win.load_progress.value(), 40)
            self.assertEqual(win.load_progress.value(), 40)
            win._on_load_progress(view, 100)
            for _ in range(60):
                win._tick_progress()
            self.assertEqual(win.load_progress.value(), 100)
            win.close()
            pump(0.2)

    def test_preconnect_debounced(self):
        with tempfile.TemporaryDirectory() as d:
            _sm, win = self._window(d)
            win._on_omnibox_text_changed("youtube.com")
            # Not warmed instantly on the keystroke; timer pending.
            self.assertTrue(win._preconnect_timer.isActive())
            self.assertNotIn("www.youtube.com", win._preconnected_hosts)
            win._do_preconnect()
            self.assertTrue(win._preconnected_hosts)
            win.close()
            pump(0.2)

    def test_settings_video_compat_and_strict_warning(self):
        with tempfile.TemporaryDirectory() as d:
            sm = SettingsManager(path=os.path.join(d, "s.json"))
            dialog = SettingsDialog(sm, on_apply=lambda: None)
            self.assertTrue(dialog.video_compat_check.isChecked())
            self.assertTrue(dialog.strict_warning_label.isHidden())
            dialog.blocking_mode_combo.setCurrentIndex(1)
            pump(0.1)
            self.assertFalse(dialog.strict_warning_label.isHidden())
            dialog.video_compat_check.setChecked(False)
            dialog._save()
            self.assertFalse(sm.get("video_compatibility_enabled"))
            self.assertEqual(sm.get("blocking_mode"), "strict")
            dialog.close()


if __name__ == "__main__":
    unittest.main()
