"""Phase 3.3 GUI: DevTools close X, Settings wheel scroll."""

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

from PyQt6.QtCore import QPoint, QPointF, Qt
from PyQt6.QtGui import QWheelEvent
from PyQt6.QtWidgets import QApplication, QScrollArea

from core.dialogs import SettingsDialog
from core.settings import SettingsManager
from core.window import BrowserWindow

APP = QApplication.instance() or QApplication(["arkbrowse-test-phase33"])
APP.arkbrowse_windows = getattr(APP, "arkbrowse_windows", [])


def pump(seconds=0.4):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        APP.processEvents()
        time.sleep(0.02)


def wheel(widget, delta_y=-240):
    pos = QPointF(widget.rect().center())
    event = QWheelEvent(
        pos, QPointF(widget.mapToGlobal(pos.toPoint())),
        QPoint(0, 0), QPoint(0, delta_y),
        Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.NoScrollPhase, False,
    )
    APP.sendEvent(widget, event)
    pump(0.1)


class Phase33GuiTests(unittest.TestCase):
    def _window(self, d):
        sm = SettingsManager(path=os.path.join(d, "s.json"))
        win = BrowserWindow(sm)
        APP.arkbrowse_windows.append(win)
        win.show()
        pump()
        return sm, win

    def test_devtools_header_close_x_closes_panel(self):
        with tempfile.TemporaryDirectory() as d:
            _sm, win = self._window(d)
            win.open_devtools()
            pump()
            self.assertIsNotNone(win._devtools_panel)
            self.assertTrue(win._devtools_panel.isVisible())
            self.assertTrue(win.devtools_action.isChecked())
            # The actual click the owner makes.
            win.devtools_close_btn.click()
            pump()
            self.assertFalse(win._devtools_panel.isVisible())
            self.assertFalse(win.devtools_action.isChecked())
            self.assertIsNone(win._devtools_target)
            # F12 toggle reopens and closes again.
            win.toggle_devtools()
            pump()
            self.assertTrue(win._devtools_panel.isVisible())
            win.toggle_devtools()
            pump()
            self.assertFalse(win._devtools_panel.isVisible())
            win.close()

    def test_settings_wheel_over_combo_scrolls_not_changes(self):
        with tempfile.TemporaryDirectory() as d:
            sm = SettingsManager(path=os.path.join(d, "s.json"))
            dlg = SettingsDialog(sm, on_apply=lambda: None)
            dlg.show()
            pump()
            scroll = dlg.findChild(QScrollArea)
            self.assertIsNotNone(scroll)
            bar = scroll.verticalScrollBar()
            self.assertGreater(bar.maximum(), 0)
            for combo in (dlg.theme_combo, dlg.search_combo,
                          dlg.blocking_mode_combo):
                before_text = combo.currentText()
                bar.setValue(0)
                wheel(combo)
                self.assertEqual(combo.currentText(), before_text,
                                 "wheel must not change combo value")
                self.assertGreater(bar.value(), 0,
                                   "wheel over combo must scroll page")
            # Allowlist must not trap the wheel either. Real wheel
            # events land on the list's viewport child.
            bar.setValue(0)
            wheel(dlg.allowlist_widget.viewport())
            self.assertGreater(bar.value(), 0)
            # Keyboard still changes a focused combo.
            dlg.theme_combo.setFocus()
            before = dlg.theme_combo.currentIndex()
            from PyQt6.QtGui import QKeyEvent
            from PyQt6.QtCore import QEvent
            APP.sendEvent(dlg.theme_combo, QKeyEvent(
                QEvent.Type.KeyPress, Qt.Key.Key_Down,
                Qt.KeyboardModifier.NoModifier))
            pump(0.1)
            self.assertNotEqual(dlg.theme_combo.currentIndex(), before)
            dlg.close()

    def test_settings_theme_combo_has_no_classic_light(self):
        with tempfile.TemporaryDirectory() as d:
            sm = SettingsManager(path=os.path.join(d, "s.json"))
            dlg = SettingsDialog(sm, on_apply=lambda: None)
            items = [dlg.theme_combo.itemText(i)
                     for i in range(dlg.theme_combo.count())]
            self.assertNotIn("Classic Light", items)
            self.assertIn("Obsidian Dark", items)
            dlg.close()


if __name__ == "__main__":
    unittest.main()
