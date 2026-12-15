# Japan Deal Watcher

Finds retro consoles, handhelds, controllers, cameras and lenses on Mercari Japan and
Yahoo! Auctions (bought through ZenMarket) that may be worth reselling in Poland. It
uses fixed rules only, with no AI or paid APIs.

- **App:** <https://110kc3.github.io/japan-deal-watcher/>. Public, read-only and
  served by GitHub Pages. Anyone with the link can see the feed, so do not put private
  purchase or customer data in `data/` or `docs/`.
- **Short list:** [reports/latest.md](reports/latest.md), regenerated every hour.
- **Project state and review:** [REVIEW.md](REVIEW.md).

## What it does

Every hour, GitHub Actions:

1. Re-checks each Mercari listing in `data/watchlist.json`. It records the seller's
   title, the observed price, the availability (available, sold, in trading, removed
   or fetch error) and the time of observation.
2. Checks that the listing is the product the watchlist targets. The seller's title
   is compared with the target's model, revision, platform and lot size.
3. Values the target in Poland. Confirmed sales in `data/comparables.json` are used
   when there are enough. Otherwise the watchlist estimate is used and labelled as an
   estimate.
4. Calculates the full cost and the contribution in a base and a downside scenario,
   and the highest bid that still meets the thresholds.
5. Gives each listing a verdict: buy, verify, watch or reject. It publishes
   `docs/data/deals.json` and `reports/latest.md`. The deploy fails if
   `check_deals.py --strict` finds a rule violated.

The full rules are in [guide/decision-model.md](guide/decision-model.md). How to act on
a listing is in [guide/buying-procedure.md](guide/buying-procedure.md).

## Current limits

- **No buy verdicts yet.** A buy needs at least 5 confirmed Polish sales in 90 days
  for the model in `data/comparables.json` (currently empty). It also needs
  `settings.selling_profile.confirmed: true` in `data/watchlist.json`. Until then, the
  best verdict is "Do sprawdzenia" (verify).
- **Yahoo is not observed automatically.** `data/yahoo_deals.json` holds old,
  hand-entered records without real end times. All of them are shown as ended, so the
  Aukcje tab is empty. Use the Wyszukiwania tab to search Yahoo.
- **New listings are not discovered.** Only listing IDs already in the watchlist are
  re-checked.
- **Some numbers are planning estimates:** shipping shares, weights and the
  watchlist's Polish values.

## Setup

Python 3.11 and Node 22 (Node is needed only for the browser-logic tests).

```bash
python3.11 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## Commands

```bash
.venv/bin/python -m unittest discover -s tests -q
node --test tests/js/logic.test.js
.venv/bin/python main.py
.venv/bin/python check_deals.py --strict
.venv/bin/python scripts/scan_switch_offers.py
```

- The first two run the Python and browser-logic tests. The tests never write to
  `data/`, `docs/` or `reports/`.
- `main.py` runs a scan and rewrites the feed and report.
- `check_deals.py --strict` audits the exported feed.
- `scan_switch_offers.py` runs the separate Switch research scan
  ([reports/switch-offers.md](reports/switch-offers.md)).

To preview the app locally, run `python3 -m http.server -d docs` and open the printed
address.

## Owner inputs

| File | What to maintain |
|---|---|
| `data/watchlist.json` | Targets, listing IDs, Polish estimates and `settings.selling_profile` |
| `data/comparables.json` | Polish sold prices and your own settlements (format in the decision model) |
| `data/yahoo_deals.json` | Yahoo records, only with real current prices and end times |

## Layout

| Path | Contents |
|---|---|
| `watcher/` | Fetcher, matcher, valuation, decision gates, exporter, feed audit, report |
| `docs/` | The PWA (`index.html`, `app.js`, `logic.js`, `style.css`, `sw.js`) and its data |
| `tests/` | Python tests; `tests/js/` holds the Node tests for the browser logic |
| `guide/` | Decision model and buying procedure |
| `review/` | The November 2026 review and its evidence |
| `archive/2026-11/` | Superseded generated reports, kept as history |

## CI

- `.github/workflows/tests.yml` runs on pull requests and on pushes to other branches.
  It runs the Python tests and the Node tests, audits the committed feed, and fails if
  the tests changed any tracked file.
- `.github/workflows/update-deals.yml` runs every hour, on manual dispatch and on
  relevant pushes to `main`. It runs the same tests, scans and audits. It commits only
  the scan output (`data/current_deals.json`, `data/price_history.json`,
  `data/finished_auctions.json`, `reports/latest.md`, `docs/`) and deploys Pages. A
  rebase conflict fails the run; nothing is overwritten.
