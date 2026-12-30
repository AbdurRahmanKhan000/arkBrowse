"""Tab close X: hit target, hover, single X, close/reopen behaviour."""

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

from PyQt6.QtCore import QEvent, QPointF, Qt, QUrl
from PyQt6.QtGui import QMouseEvent
from PyQt6.QtWidgets import QApplication

from core.config import THEME_PALETTES
from core.settings import SettingsManager
from core.styles import build_stylesheet
from core.window import BrowserWindow

APP = QApplication.instance() or QApplication(["arkbrowse-test-tabclose"])
APP.arkbrowse_windows = getattr(APP, "arkbrowse_windows", [])


def pump(seconds=0.4):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        APP.processEvents()
        time.sleep(0.02)


class TabCloseTests(unittest.TestCase):
    def _window(self, d):
        sm = SettingsManager(path=os.path.join(d, "s.json"))
        win = BrowserWindow(sm)
        APP.arkbrowse_windows.append(win)
        win.show()
        pump(0.4)
        return win

    def test_close_button_affordance(self):
        with tempfile.TemporaryDirectory() as d:
            win = self._window(d)
            self.assertFalse(win.tabs.tabsClosable())
            btn = win.current_view()._tab_close_btn
            self.assertEqual((btn.width(), btn.height()), (22, 22))
            self.assertEqual(btn.cursor().shape(),
                             Qt.CursorShape.PointingHandCursor)
            self.assertIn("Ctrl+W", btn.toolTip())
            self.assertIn("Ctrl+Shift+T", btn.toolTip())
            css = build_stylesheet(THEME_PALETTES["Obsidian Dark"])
            self.assertIn("QPushButton#TabCloseBtn:hover", css)
            self.assertIn("border-radius: 11px", css)
            win.close()
            pump(0.2)

    def test_hover_turns_x_red_and_back(self):
        with tempfile.TemporaryDirectory() as d:
            win = self._window(d)
            btn = win.current_view()._tab_close_btn
            before = btn.icon().cacheKey()
            win.eventFilter(btn, QEvent(QEvent.Type.Enter))
            hover = btn.icon().cacheKey()
            self.assertNotEqual(before, hover)
            win.eventFilter(btn, QEvent(QEvent.Type.Leave))
            self.assertNotEqual(hover, btn.icon().cacheKey())
            win.close()
            pump(0.2)

    def test_click_closes_correct_tab_and_reopen_restores(self):
        with tempfile.TemporaryDirectory() as d:
            win = self._window(d)
            win.add_tab(url=QUrl("https://example.com/"), focus=True)
            win.add_tab(url=QUrl("https://example.org/"), focus=True)
            pump(0.3)
            self.assertEqual(win.tabs.count(), 3)
            middle = win.tabs.widget(1)
            middle._tab_close_btn.click()
            pump(0.2)
            self.assertEqual(win.tabs.count(), 2)
            self.assertIn("example.com", win._closed_tabs[-1])
            win._reopen_closed_tab()
            pump(0.2)
            self.assertEqual(win.tabs.count(), 3)
            win.close()
            pump(0.2)

    def test_tabs_equal_width_and_shrink_evenly(self):
        with tempfile.TemporaryDirectory() as d:
            win = self._window(d)
            win.resize(1280, 800)
            for _ in range(11):
                win.add_tab(focus=False)
            pump(0.3)
            bar = win.tabs.tabBar()
            widths = [bar.tabRect(i).width() for i in range(12)]
            self.assertEqual(len(set(widths)), 1, widths)
            self.assertGreaterEqual(widths[0], 72)
            self.assertLessEqual(widths[0], 216)
            win.close()
            pump(0.2)

    def test_middle_click_closes_tab(self):
        with tempfile.TemporaryDirectory() as d:
            win = self._window(d)
            win.add_tab(focus=True)
            pump(0.2)
            bar = win.tabs.tabBar()
            rect = bar.tabRect(0)
            event = QMouseEvent(
                QEvent.Type.MouseButtonRelease,
                QPointF(rect.center()),
                Qt.MouseButton.MiddleButton,
                Qt.MouseButton.MiddleButton,
                Qt.KeyboardModifier.NoModifier,
            )
            before = win.tabs.count()
            win.eventFilter(bar, event)
            pump(0.2)
            self.assertEqual(win.tabs.count(), before - 1)
            win.close()
            pump(0.2)


if __name__ == "__main__":
    unittest.main()
