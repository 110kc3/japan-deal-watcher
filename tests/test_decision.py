import unittest

from tests.fixtures import CONFIRMED_PROFILE, NOW, RATES, mercari_observation, sold_comparables
from watcher.decision import BUY, REJECT, VERIFY, WATCH, decide, observation_from_yahoo, selling_profile

MODEL = "PS1 DualShock Island Blue Boxed (SCPH-1200)"
CATEGORY = "ps_retro_limited_controllers"
EVIDENCE = sold_comparables(MODEL, CATEGORY, [330, 340, 349, 355, 360])


def run(observation, settings=None, comparables=None):
    return decide(observation, RATES, selling_profile(settings), comparables or [], NOW)


class VerdictTests(unittest.TestCase):
    def test_buy_needs_every_gate(self):
        decision = run(mercari_observation(), CONFIRMED_PROFILE, EVIDENCE)
        self.assertEqual(decision["verdict"], BUY, decision["reasons"])
        self.assertLessEqual(1500, decision["max_bid_jpy"])

    def test_estimate_without_sold_evidence_is_at_most_verify(self):
        decision = run(mercari_observation(), CONFIRMED_PROFILE)
        self.assertEqual(decision["verdict"], VERIFY)
        self.assertTrue(any("szacunek" in reason for reason in decision["reasons"]))

    def test_unconfirmed_profile_is_at_most_verify(self):
        decision = run(mercari_observation(), None, EVIDENCE)
        self.assertEqual(decision["verdict"], VERIFY)

    def test_mismatch_is_rejected(self):
        decision = run(mercari_observation(seller_title="PS1 コントローラー 外箱のみ"), CONFIRMED_PROFILE, EVIDENCE)
        self.assertEqual(decision["verdict"], REJECT)

    def test_unknown_condition_is_at_most_verify(self):
        decision = run(mercari_observation(condition_type="unknown", is_untested=True), CONFIRMED_PROFILE, EVIDENCE)
        self.assertEqual(decision["verdict"], VERIFY)

    def test_broken_item_is_rejected(self):
        decision = run(mercari_observation(is_broken=True, condition_type="broken"), CONFIRMED_PROFILE, EVIDENCE)
        self.assertEqual(decision["verdict"], REJECT)

    def test_price_above_limit_is_watch(self):
        decision = run(mercari_observation(price_jpy=9000), CONFIRMED_PROFILE, EVIDENCE)
        self.assertEqual(decision["verdict"], WATCH)

    def test_stale_observation_is_at_most_verify(self):
        decision = run(mercari_observation(observed_at="2026-12-15T06:00:00Z"), CONFIRMED_PROFILE, EVIDENCE)
        self.assertEqual(decision["verdict"], VERIFY)

    def test_sold_listing_is_rejected(self):
        decision = run(mercari_observation(availability="sold"), CONFIRMED_PROFILE, EVIDENCE)
        self.assertEqual(decision["verdict"], REJECT)

    def test_missing_price_is_rejected_not_filled_in(self):
        decision = run(mercari_observation(price_jpy=None), CONFIRMED_PROFILE, EVIDENCE)
        self.assertEqual(decision["verdict"], REJECT)
        self.assertIsNone(decision["costs"])

    def test_owner_camera_cap_rejects_without_editing_price(self):
        observation = mercari_observation(
            category_id="film_cameras_point_shoot",
            model="Konica Big Mini NEO-R",
            seller_title="Konica BIG mini NEO-R 動作確認済み",
            price_jpy=6000,
            est_pl_value=600.0,
        )
        decision = run(observation, CONFIRMED_PROFILE)
        self.assertEqual(decision["verdict"], REJECT)
        self.assertEqual(observation["price_jpy"], 6000)
        self.assertLessEqual(decision["max_bid_jpy"] or 0, decision["owner_cap_jpy"])

    def test_selling_costs_reduce_contribution_below_gross_margin(self):
        decision = run(mercari_observation(), CONFIRMED_PROFILE, EVIDENCE)
        gross = decision["valuation"]["base_pln"] - decision["costs"]["landed_cost_pln"]
        self.assertLess(decision["scenarios"]["base"]["decision_contribution_pln"], gross)
        self.assertLess(decision["scenarios"]["downside"]["decision_contribution_pln"],
                        decision["scenarios"]["base"]["decision_contribution_pln"])

    def test_no_feasible_limit_is_rejected(self):
        decision = run(mercari_observation(est_pl_value=60.0), CONFIRMED_PROFILE)
        self.assertEqual(decision["verdict"], REJECT)
        self.assertIsNone(decision["max_bid_jpy"])


class YahooObservationTests(unittest.TestCase):
    def test_past_end_time_is_ended_and_not_extended(self):
        observation = observation_from_yahoo({"id": "x1", "auction_id": "x1", "ends_at": "2026-12-14 10:00 UTC", "time_remaining_minutes": 600}, NOW)
        self.assertEqual(observation["availability"], "ended")

    def test_missing_end_time_is_unknown(self):
        observation = observation_from_yahoo({"id": "x1", "auction_id": "x1", "status": "Aktywna Aukcja", "time_remaining_minutes": 120}, NOW)
        self.assertEqual(observation["availability"], "unknown")
        self.assertIsNone(observation["ends_at"])

    def test_target_price_is_not_used_as_observed_price(self):
        observation = observation_from_yahoo({"id": "x1", "auction_id": "x1", "price_jpy": 3800, "ends_at": "2026-12-16 10:00 UTC"}, NOW)
        self.assertIsNone(observation["price_jpy"])

    def test_yahoo_record_without_seller_title_cannot_be_bought(self):
        record = {"id": "x1", "auction_id": "x1", "model": MODEL, "category_id": CATEGORY, "current_price_jpy": 1500,
                  "est_pl_value": 349.0, "ends_at": "2026-12-16 10:00 UTC", "observed_at": "2026-12-15T11:50:00Z"}
        decision = run(observation_from_yahoo(record, NOW), CONFIRMED_PROFILE, EVIDENCE)
        self.assertNotEqual(decision["verdict"], BUY)


if __name__ == "__main__":
    unittest.main()
