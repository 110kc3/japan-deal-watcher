import json
import tempfile
import unittest
from pathlib import Path

from tests.fixtures import NOW, mercari_observation
from watcher.feed_audit import audit_feed
from watcher.finished_auctions_tracker import FinishedAuctionsTracker
from watcher.report import render_latest_report
from watcher.webapp_exporter import SHORTLIST_SIZE, WebappExporter

MISMATCHED_COVER = mercari_observation(
    id="m63811160268",
    category_id="nintendo_ds_handhelds",
    model="Nintendo DS Lite Pokémon Dialga & Palkia Edition",
    seller_title="Nintendo DS Liteシリコンカバー ディアルガ　パルキア",
    est_pl_value=650.0,
    price_jpy=3800,
    battery_type="li-ion",
)


def exporter(observations, yahoo=None, tracker=None):
    return WebappExporter(
        rate_jpy=0.0256,
        rate_eur=4.46,
        mercari_observations=observations,
        yahoo_records=yahoo or [],
        finished_tracker=tracker,
        now=NOW,
    )


class FeedTests(unittest.TestCase):
    def test_mismatched_listing_is_not_published_as_an_offer(self):
        feed = exporter([mercari_observation(), MISMATCHED_COVER]).build_feed()
        visible_ids = [r["id"] for r in feed["mercari_deals"]]
        self.assertNotIn("m63811160268", visible_ids)
        self.assertIn("m63811160268", [r["id"] for r in feed["rejected"]])
        self.assertEqual(feed["meta"]["shortlist_ids"], ["m1000000001"])

    def test_seller_title_and_observation_time_are_published(self):
        record = exporter([mercari_observation()]).build_feed()["mercari_deals"][0]
        self.assertTrue(record["seller_title"].startswith("SONY PS1"))
        self.assertEqual(record["observed_at"], "2026-12-15T11:30:00Z")
        self.assertIn(record["decision"]["verdict"], {"buy", "verify"})

    def test_shortlist_is_capped(self):
        observations = [mercari_observation(id=f"m10000000{i:02d}") for i in range(SHORTLIST_SIZE + 3)]
        feed = exporter(observations).build_feed()
        self.assertEqual(len(feed["meta"]["shortlist_ids"]), SHORTLIST_SIZE)

    def test_ended_yahoo_auction_is_not_visible(self):
        yahoo = [{"id": "x1", "auction_id": "x1", "model": "PSP-2000", "category_id": "psp_handheld",
                  "current_price_jpy": 3000, "est_pl_value": 400, "ends_at": "2026-12-14 10:00 UTC"}]
        feed = exporter([], yahoo).build_feed()
        self.assertEqual(feed["auctions"], [])

    def test_feed_passes_audit_and_has_no_guarantee_wording(self):
        feed = exporter([mercari_observation(), MISMATCHED_COVER]).build_feed()
        self.assertEqual(audit_feed(feed), [])

    def test_export_writes_feed_and_finished_archive_inside_target_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "deals.json"
            tracker = FinishedAuctionsTracker(filepath=Path(directory) / "archive.json")
            exporter([mercari_observation()], tracker=tracker).export(target)
            written = json.loads(target.read_text(encoding="utf-8"))
            self.assertEqual(written["meta"]["schema_version"], 3)
            self.assertTrue((Path(directory) / "finished_auctions.json").exists())

    def test_report_lists_shortlist_and_health(self):
        report = render_latest_report(exporter([mercari_observation(), MISMATCHED_COVER]).build_feed())
        self.assertIn("SONY PS1", report)
        self.assertNotIn("シリコンカバー", report)
        self.assertIn("Stan danych", report)
        self.assertLess(len(report.splitlines()), 100)


class LowWatchlistTests(unittest.TestCase):
    def feed_with(self, **counts):
        observations = [
            mercari_observation(id=f"m{status}{i}", availability=status)
            for status, count in counts.items() for i in range(count)
        ]
        return exporter(observations).build_feed()

    def test_a_watchlist_with_few_available_listings_is_reported(self):
        feed = self.feed_with(available=1, sold=5)
        self.assertTrue(feed["meta"]["source_health"]["mercari"]["running_low"])
        self.assertIn("dostępnych jest 1 z 6 ofert Mercari", render_latest_report(feed))

    def test_a_healthy_watchlist_has_no_warning(self):
        feed = self.feed_with(available=2, sold=5)
        self.assertFalse(feed["meta"]["source_health"]["mercari"]["running_low"])
        self.assertNotIn("Lista obserwowanych się kończy", render_latest_report(feed))

    def test_a_network_failure_is_not_a_low_watchlist(self):
        self.assertFalse(self.feed_with(fetch_error=6)["meta"]["source_health"]["mercari"]["running_low"])
        self.assertFalse(self.feed_with(available=1, fetch_error=6)["meta"]["source_health"]["mercari"]["running_low"])

    def test_report_says_that_scanning_is_paused(self):
        self.assertIn("Skanowanie jest wstrzymane", render_latest_report(self.feed_with(available=1)))


class FeedAuditTests(unittest.TestCase):
    def test_audit_flags_visible_mismatch_and_forbidden_wording(self):
        feed = exporter([mercari_observation()]).build_feed()
        feed["mercari_deals"][0]["decision"]["identity"]["status"] = "mismatch"
        feed["mercari_deals"][0]["target_note"] = "Gwarantowany zysk"
        problems = audit_feed(feed)
        self.assertTrue(any("mismatch" in p for p in problems))
        self.assertTrue(any("forbidden wording" in p for p in problems))

    def test_seller_wording_does_not_stop_the_feed(self):
        feed = exporter([mercari_observation()]).build_feed()
        feed["mercari_deals"][0]["seller_title"] += " GUARANTEED"
        feed["mercari_deals"][0]["description_snippet"] = "100% guarantee"
        self.assertEqual(audit_feed(feed), [])

    def test_audit_flags_buy_without_evidence(self):
        feed = exporter([mercari_observation()]).build_feed()
        feed["mercari_deals"][0]["decision"]["verdict"] = "buy"
        self.assertTrue(any("no sold evidence" in p for p in audit_feed(feed)))

    def test_audit_flags_unsafe_links(self):
        feed = exporter([mercari_observation()]).build_feed()
        feed["mercari_deals"][0]["links"]["primary_url"] = "javascript:alert(1)"
        self.assertTrue(any("allowed https" in p for p in audit_feed(feed)))


if __name__ == "__main__":
    unittest.main()
