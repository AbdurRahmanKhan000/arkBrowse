"""Phase 3.3: Classic Light removal + migration (non-GUI)."""

import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from core.config import THEME_PALETTES
from core.settings import SettingsManager


class ClassicLightRemovalTests(unittest.TestCase):
    def test_classic_light_not_offered(self):
        self.assertNotIn("Classic Light", THEME_PALETTES)
        self.assertIn("Obsidian Dark", THEME_PALETTES)

    def test_saved_classic_light_migrates_to_obsidian_dark(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "settings.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"theme_name": "Classic Light"}, f)
            sm = SettingsManager(path=path)
            self.assertEqual(sm.get("theme_name"), "Obsidian Dark")

    def test_cannot_set_classic_light(self):
        with tempfile.TemporaryDirectory() as d:
            sm = SettingsManager(path=os.path.join(d, "s.json"))
            self.assertFalse(sm.set("theme_name", "Classic Light"))
            self.assertEqual(sm.get("theme_name"), "Obsidian Dark")

    def test_other_themes_still_valid(self):
        with tempfile.TemporaryDirectory() as d:
            sm = SettingsManager(path=os.path.join(d, "s.json"))
            for name in THEME_PALETTES:
                self.assertTrue(sm.set("theme_name", name), name)
                self.assertEqual(sm.get("theme_name"), name)


if __name__ == "__main__":
    unittest.main()


class RefactorFaultTests(unittest.TestCase):
    def test_pause_blocking_localhost_actually_pauses(self):
        with tempfile.TemporaryDirectory() as d:
            sm = SettingsManager(path=os.path.join(d, "s.json"))
            self.assertTrue(sm.set_blocking_paused("localhost", True))
            self.assertTrue(sm.is_blocking_paused("localhost"))

    def test_settings_get_returns_copy_not_live_reference(self):
        with tempfile.TemporaryDirectory() as d:
            sm = SettingsManager(path=os.path.join(d, "s.json"))
            rev = sm.revision
            sm.get("blocking_allowlist").append("evil.example.com")
            self.assertEqual(sm.get("blocking_allowlist"), [])
            self.assertEqual(sm.revision, rev)

    def test_snapshot_restore_rolls_back(self):
        with tempfile.TemporaryDirectory() as d:
            sm = SettingsManager(path=os.path.join(d, "s.json"))
            snap = sm.snapshot()
            sm.set("adblock_enabled", False)
            sm.restore(snap)
            self.assertTrue(sm.get("adblock_enabled"))

    def test_port_zero_and_ipv6_origin(self):
        from core.urltools import origin_key, validate_stored_url
        self.assertFalse(validate_stored_url("http://example.com:0/"))
        self.assertEqual(origin_key("https://[::1]:8443/x"), "https://[::1]:8443")

    def test_block_stats_case_sensitive_path_and_cap(self):
        from core.blocking import BlockStatsStore
        self.assertNotEqual(
            BlockStatsStore.page_key("https://Example.com/Foo", "example.com"),
            BlockStatsStore.page_key("https://example.com/foo", "example.com"),
        )
        store = BlockStatsStore()
        for i in range(BlockStatsStore.MAX_PAGES + 50):
            store.record(f"https://example.com/{i}", "ads.example.com", "ads")
        self.assertLessEqual(len(store._pages), BlockStatsStore.MAX_PAGES)
