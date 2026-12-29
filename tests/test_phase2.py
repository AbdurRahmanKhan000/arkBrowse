"""Phase 2 blocking tests: engine, categories, allow-list, counters."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from core.blocking import (  # noqa: E402
    BlockStatsStore,
    BlockingEngine,
    is_first_party,
    parse_filter_text,
    registrable_domain,
)
from core.settings import SettingsManager  # noqa: E402


class RegistrableDomainTests(unittest.TestCase):
    def test_common_cases(self):
        self.assertEqual(registrable_domain("www.example.com"), "example.com")
        self.assertEqual(registrable_domain("a.b.example.co.uk"), "example.co.uk")
        self.assertEqual(registrable_domain("portal.uetpeshawar.edu.pk"), "uetpeshawar.edu.pk")
        self.assertEqual(registrable_domain("user.github.io"), "user.github.io")
        self.assertEqual(registrable_domain("192.168.1.1"), "192.168.1.1")
        self.assertEqual(registrable_domain("EXAMPLE.com."), "example.com")

    def test_first_party(self):
        self.assertTrue(is_first_party("cdn.example.com", "www.example.com"))
        self.assertTrue(is_first_party("example.co.uk", "shop.example.co.uk"))
        self.assertFalse(is_first_party("tracker.net", "example.com"))
        self.assertFalse(is_first_party("other.github.io", "user.github.io"))
        self.assertTrue(is_first_party("anything.net", ""))  # direct nav


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.engine = BlockingEngine({
            "doubleclick.net": "ads",
            "google-analytics.com": "trackers",
            "facebook.net": "social",
            "intercom.io": "strict",
        })

    def test_third_party_ads_trackers_blocked_standard(self):
        self.assertEqual(
            self.engine.decide("ads.doubleclick.net", "news.example.com"), "ads")
        self.assertEqual(
            self.engine.decide("www.google-analytics.com", "example.com"), "trackers")

    def test_social_and_strict_only_in_strict_mode(self):
        self.assertIsNone(self.engine.decide("connect.facebook.net", "example.com"))
        self.assertIsNone(self.engine.decide("widget.intercom.io", "example.com"))
        self.assertEqual(
            self.engine.decide("connect.facebook.net", "example.com", mode="strict"),
            "social")
        self.assertEqual(
            self.engine.decide("widget.intercom.io", "example.com", mode="strict"),
            "strict")

    def test_main_frame_and_first_party_never_blocked(self):
        self.assertIsNone(self.engine.decide(
            "doubleclick.net", "doubleclick.net", is_main_frame=True))
        self.assertIsNone(self.engine.decide(
            "doubleclick.net", "", is_main_frame=True))
        # A site's own subdomain matching a rule is first-party.
        engine = BlockingEngine({"example.com": "ads"})
        self.assertIsNone(engine.decide("cdn.example.com", "www.example.com"))

    def test_allowlist_and_disabled(self):
        self.assertIsNone(self.engine.decide(
            "doubleclick.net", "www.example.com",
            allowlisted_sites=frozenset({"example.com"})))
        self.assertIsNone(self.engine.decide(
            "doubleclick.net", "example.com", enabled=False))

    def test_no_false_positive_suffix(self):
        self.assertIsNone(self.engine.decide("notdoubleclick.net", "example.com"))
        self.assertIsNone(self.engine.decide("doubleclick.net.evil.com", "example.com"))


class FilterParsingTests(unittest.TestCase):
    def test_categories_and_dedup(self):
        rules = parse_filter_text(
            "! category: ads\n||doubleclick.net^\n||doubleclick.net^\n"
            "! category: social\n||facebook.net^\n@@||allowed.example.com^\n"
            "||example.com/ads^\n0.0.0.0 tracker.example.net\n")
        self.assertEqual(rules["doubleclick.net"], "ads")
        self.assertEqual(rules["facebook.net"], "social")
        self.assertEqual(rules["tracker.example.net"], "social")
        self.assertNotIn("allowed.example.com", rules)
        self.assertNotIn("example.com", rules)

    def test_bundled_list_categories_and_removed_broad_domains(self):
        path = os.path.join(os.path.dirname(__file__), "..", "filters.txt")
        with open(path, encoding="utf-8") as f:
            rules = parse_filter_text(f.read())
        engine = BlockingEngine(rules)
        counts = engine.category_counts()
        self.assertGreater(counts["ads"], 50)
        self.assertGreater(counts["trackers"], 30)
        self.assertGreater(counts["social"], 5)
        self.assertGreater(counts["strict"], 10)
        for broad in ("snapchat.com", "adobe.io", "oraclecloud.com", "unity3d.com"):
            self.assertNotIn(broad, rules)


class AllowlistSettingsTests(unittest.TestCase):
    def test_pause_persists_and_validates(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "s.json")
            sm = SettingsManager(path=path)
            self.assertTrue(sm.set_blocking_paused("www.Example.com", True))
            self.assertTrue(sm.is_blocking_paused("shop.example.com"))
            sm2 = SettingsManager(path=path)
            self.assertEqual(sm2.blocking_allowlist(), ["example.com"])
            self.assertTrue(sm2.set_blocking_paused("example.com", False))
            self.assertEqual(SettingsManager(path=path).blocking_allowlist(), [])
            self.assertFalse(sm.set("blocking_mode", "everything"))
            self.assertTrue(sm.set("blocking_mode", "strict"))
            self.assertFalse(sm.set("blocking_allowlist", ["not a domain"]))
            self.assertFalse(sm.set("blocking_allowlist", ["sub.example.com"]))


class StatsTests(unittest.TestCase):
    def test_per_page_and_session_counters(self):
        store = BlockStatsStore()
        key = BlockStatsStore.page_key("https://example.com/a?x=1#y", "example.com")
        store.record(key, "ads.doubleclick.net", "ads")
        store.record(key, "ads.doubleclick.net", "ads")
        store.record(key, "www.google-analytics.com", "trackers")
        page = store.for_page(key)
        self.assertEqual(page.total, 3)
        self.assertEqual(page.by_category["ads"], 2)
        self.assertEqual(page.sorted_domains()[0],
                         ("ads.doubleclick.net", 2, "ads"))
        self.assertEqual(store.session_total, 3)
        self.assertEqual(store.for_page("https://other.example/").total, 0)


if __name__ == "__main__":
    unittest.main()
