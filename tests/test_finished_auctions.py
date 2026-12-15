import json
import tempfile
import unittest
from pathlib import Path

from tests.fixtures import NOW
from watcher.finished_auctions_tracker import FinishedAuctionsTracker

OBSERVED_ENDED = {"id": "x100", "auction_id": "x100", "model": "PSP-2000", "price_jpy": 4200,
                  "observed_at": "2026-12-14T09:00:00Z", "ends_at": "2026-12-14T10:00:00Z"}


class FinishedAuctionsTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name) / "finished.json"

    def tearDown(self):
        self.directory.cleanup()

    def test_new_archive_starts_empty_without_seed_records(self):
        self.assertEqual(FinishedAuctionsTracker(filepath=self.path).get_all(), [])

    def test_only_observed_and_ended_auctions_are_archived(self):
        tracker = FinishedAuctionsTracker(filepath=self.path)
        unobserved = dict(OBSERVED_ENDED, id="x101", auction_id="x101", observed_at=None)
        running = dict(OBSERVED_ENDED, id="x102", auction_id="x102", ends_at="2026-12-16T10:00:00Z")
        tracker.harvest([OBSERVED_ENDED, unobserved, running], NOW)
        self.assertEqual([entry["id"] for entry in tracker.get_all()], ["x100"])

    def test_entry_keeps_source_end_time_and_has_no_profit(self):
        tracker = FinishedAuctionsTracker(filepath=self.path)
        tracker.harvest([OBSERVED_ENDED], NOW)
        tracker.harvest([OBSERVED_ENDED], NOW)
        entries = tracker.get_all()
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["ended_at"], "2026-12-14T10:00:00Z")
        self.assertEqual(entries[0]["last_observed_price_jpy"], 4200)
        self.assertFalse(any("margin" in key or "profit" in key or "arbitrage" in key for key in entries[0]))

    def test_legacy_records_without_observation_are_dropped(self):
        self.path.write_text(json.dumps([{"id": "j1", "final_price_jpy": 1000, "potential_arbitrage_pln": 300}]), encoding="utf-8")
        self.assertEqual(FinishedAuctionsTracker(filepath=self.path).get_all(), [])

    def test_corrupt_archive_is_quarantined_not_replaced_with_seeds(self):
        self.path.write_text("{broken", encoding="utf-8")
        tracker = FinishedAuctionsTracker(filepath=self.path)
        self.assertEqual(tracker.get_all(), [])
        self.assertTrue(any(p.name.startswith("finished.json.corrupt") for p in Path(self.directory.name).iterdir()))


if __name__ == "__main__":
    unittest.main()
