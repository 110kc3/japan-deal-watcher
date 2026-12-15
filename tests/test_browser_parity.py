import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.fixtures import CONFIRMED_PROFILE, RATES
from watcher.decision import economics_at_price, selling_profile
from watcher.webapp_exporter import WebappExporter

ROOT = Path(__file__).resolve().parent.parent
NODE_TEST = ROOT / "tests" / "js" / "logic.test.js"

CASES = [
    ("cheap handheld", 3000, "psp_handheld", 350.0),
    ("unknown category", 12345, "not_a_category", 900.0),
    ("lens", 3800, "analog_lenses", 260.0),
    ("loss", 20000, "nintendo_switch", 300.0),
    ("free item", 0, "retro_games_mix", 120.0),
]


def build_meta(profile):
    exporter = WebappExporter(
        rate_jpy=RATES["jpy"],
        rate_eur=RATES["eur"],
        is_live_rate=False,
        mercari_observations=[],
        yahoo_records=[],
        settings={"selling_profile": profile},
        comparables=[],
    )
    return exporter.build_feed()["meta"]


def build_cases(profile):
    cases = []
    for label, price_jpy, category_id, sale_pln in CASES:
        valuation = {"base_pln": sale_pln}
        costs, scenarios = economics_at_price(price_jpy, valuation, category_id, RATES, profile)
        cases.append({
            "label": label,
            "price_jpy": price_jpy,
            "category_id": category_id,
            "sale_pln": sale_pln,
            "costs": costs,
            "scenarios": scenarios,
        })
    return cases


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class TestBrowserParity(unittest.TestCase):
    def run_node(self, profile):
        meta = build_meta(profile)
        with tempfile.TemporaryDirectory() as directory:
            cases_path = Path(directory) / "cases.json"
            cases_path.write_text(json.dumps({"meta": meta, "cases": build_cases(selling_profile({"selling_profile": profile}))}))
            env = dict(os.environ, PARITY_CASES=str(cases_path))
            result = subprocess.run(["node", "--test", str(NODE_TEST)], cwd=ROOT, env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_default_profile(self):
        self.run_node({})

    def test_olx_cash_profile(self):
        self.run_node({**CONFIRMED_PROFILE["selling_profile"], "channel": "olx_cash", "owner_hourly_rate_pln": 40.0, "return_allowance_rate": 0.1})


if __name__ == "__main__":
    unittest.main()
