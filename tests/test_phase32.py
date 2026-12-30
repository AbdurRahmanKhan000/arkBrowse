"""Phase 3.2: realistic icons, video auto-pause, landing polish."""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from core.blocking import is_video_site, video_compat_paused
from core.config import APP_VERSION, DEFAULT_SETTINGS
from core.settings import SettingsManager


class VideoCompatPauseTests(unittest.TestCase):
    def test_auto_pause_on_video_sites_only(self):
        self.assertTrue(video_compat_paused("www.youtube.com", True))
        self.assertTrue(video_compat_paused("www.geo.tv", True))
        self.assertFalse(video_compat_paused("example.com", True))
        self.assertFalse(video_compat_paused("www.youtube.com", False))

    def test_user_force_blocking_overrides_auto_pause(self):
        self.assertFalse(
            video_compat_paused("www.youtube.com", True, {"youtube.com"})
        )
        self.assertTrue(
            video_compat_paused("www.youtube.com", True, {"vimeo.com"})
        )

    def test_expanded_video_sites(self):
        for host in ("netflix.com", "www.tiktok.com", "www.bbc.co.uk",
                     "hum.tv", "arydigital.tv"):
            self.assertTrue(is_video_site(host), host)
        self.assertFalse(is_video_site("github.com"))

    def test_setting_default_on_and_validated(self):
        self.assertTrue(DEFAULT_SETTINGS["video_compatibility_enabled"])
        self.assertEqual(APP_VERSION, "2.2.1")
        with tempfile.TemporaryDirectory() as d:
            sm = SettingsManager(path=os.path.join(d, "s.json"))
            self.assertTrue(sm.get("video_compatibility_enabled"))
            self.assertTrue(sm.set("video_compatibility_enabled", False))
            self.assertFalse(sm.set("video_compatibility_enabled", "yes"))


class IconTests(unittest.TestCase):
    def test_filled_gradient_icons_with_states(self):
        from PyQt6.QtGui import QIcon
        from PyQt6.QtWidgets import QApplication
        from core.styles import _ICON_PATHS, _shade, make_svg_icon

        app = QApplication.instance() or QApplication(["arkbrowse-icons"])
        self.assertIsNotNone(app)
        # Rich filled glyphs, not thin outlines: gradient fill used.
        for name in ("back", "home", "settings", "shield", "camera",
                     "incognito", "sidebar", "reader"):
            self.assertIn("url(#g)", _ICON_PATHS[name], name)
        icon = make_svg_icon("shield", "#FF3B30", 20)
        self.assertFalse(icon.isNull())
        for mode in (QIcon.Mode.Normal, QIcon.Mode.Active,
                     QIcon.Mode.Disabled):
            pix = icon.pixmap(20, 20, mode)
            self.assertFalse(pix.isNull(), mode)
            # Non-transparent pixels exist (glyph actually drawn).
            image = pix.toImage()
            opaque = sum(
                1 for x in range(image.width()) for y in range(image.height())
                if image.pixelColor(x, y).alpha() > 40
            )
            self.assertGreater(opaque, 40, mode)
        self.assertNotEqual(_shade("#FF3B30", 1.35), "#FF3B30")
        self.assertNotEqual(_shade("#FF3B30", 0.72), "#FF3B30")
        self.assertTrue(make_svg_icon("nope", "#FFFFFF").isNull())


if __name__ == "__main__":
    unittest.main()
