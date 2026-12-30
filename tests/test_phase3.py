"""Phase 3: video/captcha consistency, remember-me, diagnostics."""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from core.blocking import BlockingEngine, is_never_blocked
from core.config import build_user_agent, profile_storage_path
from core.diagnostics import (
    build_diagnostics_html,
    collect_diagnostics,
    diagnostics_report_text,
)
from core.settings import SettingsManager


class UserAgentTests(unittest.TestCase):
    def test_ua_aligned_to_engine_major_and_os(self):
        ua = build_user_agent("140.0.7339.225", platform="win32")
        self.assertIn("Chrome/140.0.0.0", ua)
        self.assertIn("Windows NT 10.0", ua)
        ua141 = build_user_agent("141.0.1.2", platform="win32")
        self.assertIn("Chrome/141.0.0.0", ua141)
        self.assertIn("Linux x86_64", build_user_agent("140.0", platform="linux"))
        self.assertNotIn("QtWebEngine", ua)


class NeverBlockTests(unittest.TestCase):
    def setUp(self):
        # Even hostile rules matching parents must not block these.
        self.engine = BlockingEngine({
            "google.com": "ads", "youtube.com": "ads",
            "gstatic.com": "trackers", "doubleclick.net": "ads",
            "googlesyndication.com": "ads",
        })

    def test_video_and_captcha_hosts_never_blocked(self):
        for host in (
            "www.youtube.com", "i.ytimg.com",
            "rr1---sn.googlevideo.com", "www.recaptcha.net",
            "www.gstatic.com", "www.google.com",
            "accounts.google.com",
        ):
            self.assertTrue(is_never_blocked(host), host)
            self.assertIsNone(
                self.engine.decide(host, "example.com"), host
            )

    def test_youtube_ad_endpoints_allowed_only_on_video_sites(self):
        # Owner evidence: Strict on YouTube blocked these and the
        # player errored. Allowed on YouTube, blocked elsewhere,
        # in both modes.
        for mode in ("standard", "strict"):
            for host in ("googleads.g.doubleclick.net",
                         "tpc.googlesyndication.com"):
                self.assertIsNone(self.engine.decide(
                    host, "www.youtube.com", mode=mode), (host, mode))
                self.assertEqual(self.engine.decide(
                    host, "news.example.com", mode=mode), "ads")

    def test_normal_ads_still_blocked(self):
        self.assertEqual(
            self.engine.decide("ads.doubleclick.net", "example.com"), "ads"
        )


class SettingsTests(unittest.TestCase):
    def test_defaults_privacy_safe(self):
        with tempfile.TemporaryDirectory() as d:
            sm = SettingsManager(path=os.path.join(d, "s.json"))
            self.assertFalse(sm.get("remember_me_enabled"))
            self.assertFalse(sm.get("hardware_video_acceleration"))
            self.assertTrue(sm.set("remember_me_enabled", True))
            self.assertFalse(sm.set("remember_me_enabled", "yes"))

    def test_profile_path_beside_settings(self):
        self.assertTrue(profile_storage_path().endswith("profile"))


class DiagnosticsTests(unittest.TestCase):
    def test_report_has_no_personal_data(self):
        with tempfile.TemporaryDirectory() as d:
            sm = SettingsManager(path=os.path.join(d, "s.json"))
            info = collect_diagnostics(sm)
            text = diagnostics_report_text(info)
            self.assertIn("chromium", info)
            self.assertIn("memory-only", text)
            for forbidden in ("http://", "https://", os.path.expanduser("~")):
                self.assertNotIn(forbidden, text)
            page = build_diagnostics_html(info, {})
            for marker in ("canPlayType", "widevine", "Copy report",
                           "arkBrowse Diagnostics"):
                self.assertIn(marker.lower(), page.lower())


if __name__ == "__main__":
    unittest.main()
