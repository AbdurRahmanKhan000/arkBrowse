"""Phase 3.1: video evidence, diagnostics safety, logging privacy."""

import os
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from core.blocking import BlockingEngine
from core.config import THEME_PALETTES
from core.diagnostic_log import DiagnosticLogger, sanitise_text, sanitise_url
from core.diagnostics import build_diagnostics_html, collect_diagnostics
from core.settings import SettingsManager
from core.startpage import build_start_page_html


class LoggingPrivacyTests(unittest.TestCase):
    def test_sanitise_url_strips_query_fragment_userinfo(self):
        self.assertEqual(
            sanitise_url("https://user:pass@www.youtube.com/watch?v=SECRET&t=9#x"),
            "https://www.youtube.com/watch",
        )

    def test_sanitise_text_redacts_email_and_tokens(self):
        out = sanitise_text(
            "mail me at a@example.com token abcdefghijklmnopqrstuvwxyz0123456789 "
            "see https://example.com/p?q=secret"
        )
        self.assertNotIn("a@example.com", out)
        self.assertNotIn("abcdefghijklmnopqrstuvwxyz0123456789", out)
        self.assertNotIn("q=secret", out)

    def test_logger_off_by_default_and_opt_in_writes_sanitised(self):
        with tempfile.TemporaryDirectory() as d:
            sm = SettingsManager(path=os.path.join(d, "s.json"))
            logger = DiagnosticLogger(sm)
            self.assertFalse(logger.enabled)
            self.assertFalse(logger.log("load_finished", url="https://x.test/?q=1"))
            self.assertFalse(os.path.exists(logger.path))
            self.assertTrue(sm.set("diagnostic_logging_enabled", True))
            self.assertTrue(logger.log(
                "load_finished", ok=False,
                url="https://www.youtube.com/watch?v=SECRET",
            ))
            text = pathlib.Path(logger.path).read_text(encoding="utf-8")
            self.assertIn("https://www.youtube.com/watch", text)
            self.assertNotIn("SECRET", text)


class DiagnosticsSafetyTests(unittest.TestCase):
    def test_widevine_not_probed_automatically(self):
        with tempfile.TemporaryDirectory() as d:
            sm = SettingsManager(path=os.path.join(d, "s.json"))
            html = build_diagnostics_html(collect_diagnostics(sm), {})
            self.assertIn("Check Widevine (EME)", html)
            self.assertIn("not checked (button below)", html)
            # The EME call exists only inside the button handler.
            self.assertIn("function checkEme()", html)
            self.assertLess(html.index("function checkEme()"),
                            html.index("requestMediaKeySystemAccess"))

    def test_diagnostics_extra_counters_and_no_personal_data(self):
        with tempfile.TemporaryDirectory() as d:
            sm = SettingsManager(path=os.path.join(d, "s.json"))
            info = collect_diagnostics(sm, extra={"allowed_media_requests": 12})
            self.assertEqual(info["allowed_media_requests"], "12")
            self.assertFalse(sm.get("diagnostic_logging_enabled"))


class StartPageTests(unittest.TestCase):
    def test_no_favourite_blocks(self):
        html = build_start_page_html(
            THEME_PALETTES["Obsidian Dark"], "Google",
            bookmarks=[{"title": "GitHub", "url": "https://github.com"}],
            blocked_count=3, https_count=1,
        )
        self.assertNotIn("Favourites", html)
        self.assertNotIn("github.com", html)
        self.assertIn("ark-pill-blocked", html)
        self.assertIn("data:image/png;base64", html)


class VideoBlockingTests(unittest.TestCase):
    def test_video_compat_and_never_block_still_hold(self):
        engine = BlockingEngine({
            "doubleclick.net": "ads",
            "googlevideo.com": "ads",
            "example-tracker.test": "trackers",
        })
        # Player-critical ad endpoint allowed only on video sites.
        self.assertIsNone(engine.decide(
            "googleads.g.doubleclick.net", "www.youtube.com", mode="strict"))
        self.assertEqual(engine.decide(
            "googleads.g.doubleclick.net", "news.example.com", mode="strict"), "ads")
        # Media delivery never blocked even by a hostile rule.
        self.assertIsNone(engine.decide(
            "rr1.googlevideo.com", "www.youtube.com", mode="strict"))
        self.assertEqual(engine.decide(
            "example-tracker.test", "www.youtube.com", mode="strict"), "trackers")


if __name__ == "__main__":
    unittest.main()
