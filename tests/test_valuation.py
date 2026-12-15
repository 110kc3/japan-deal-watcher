import unittest
from datetime import date

from tests.fixtures import sold_comparables
from watcher.valuation import EVIDENCE_ESTIMATE, EVIDENCE_NONE, EVIDENCE_SOLD, EVIDENCE_SPARSE_SOLD, value_target

TODAY = date(2026, 12, 15)


class ValuationTests(unittest.TestCase):
    def test_five_recent_sales_give_sold_evidence_with_median(self):
        comparables = sold_comparables("X", "cat", [100, 200, 300, 400, 500])
        result = value_target("cat", "X", 999, comparables, TODAY)
        self.assertEqual(result["evidence"], EVIDENCE_SOLD)
        self.assertEqual(result["base_pln"], 300)
        self.assertLess(result["low_pln"], result["base_pln"])

    def test_old_sales_and_asking_prices_do_not_count(self):
        comparables = sold_comparables("X", "cat", [100, 200, 300, 400, 500], day="2026-06-01")
        comparables.append({"category_id": "cat", "model": "X", "kind": "asking", "price_pln": 900, "date": "2026-12-10"})
        result = value_target("cat", "X", 250, comparables, TODAY)
        self.assertEqual(result["evidence"], EVIDENCE_ESTIMATE)
        self.assertEqual(result["asking_sample_size"], 1)

    def test_fewer_than_five_sales_are_sparse(self):
        result = value_target("cat", "X", 250, sold_comparables("X", "cat", [300, 320]), TODAY)
        self.assertEqual(result["evidence"], EVIDENCE_SPARSE_SOLD)

    def test_no_estimate_and_no_sales_is_none(self):
        self.assertEqual(value_target("cat", "X", None, [], TODAY)["evidence"], EVIDENCE_NONE)

    def test_excluded_comparables_are_ignored(self):
        comparables = sold_comparables("X", "cat", [100, 200, 300, 400, 500])
        comparables[0]["excluded"] = True
        self.assertEqual(value_target("cat", "X", 250, comparables, TODAY)["evidence"], EVIDENCE_SPARSE_SOLD)


if __name__ == "__main__":
    unittest.main()
