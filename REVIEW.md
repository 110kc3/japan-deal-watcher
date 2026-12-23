# Project review — start here

> **Status, 2026-12-15:** choices **1–4 are implemented** (see "Choices 1–4" below).
> Choices 5–9 remain suggestions. The findings below describe the code as it was
> before that work and are kept as history.

Reviewed **2026-11-11**, against `bbc7a51`. Goal: buy worthwhile deals in Japan for resale in Poland.

> **Verification, 2026-11-13:** the later "fix F01-F16" commit did not fix what the published feed shows — 1 finding fixed, 10 partial, 5 not fixed. See [the verification report](review/verification-2026-11-13.md).

**The biggest problem is incorrect product matching.** The feed values PS4 games as a limited console, a Mju Zoom as a Mju-II prime, a silicone cover as a DS, and children's shoes as a PSP. Those recommendations are unreliable.

Clutter: eight reports contain about **47,600 words**; the first mobile card has **208 words and eight actions**. Target: five concise, qualified opportunities with details on demand.

## Recommended choices

**Suggestions, not accepted tasks.** Stable numbers for choices such as `do 1,3`:

1. **Reliable listings:** exact product matching, observed prices, genuine expiry.
2. **Honest profit:** Polish sale evidence, full costs, downside and maximum bid.
3. **Less clutter:** five opportunities, expandable details, short permanent README.
4. **Reliable pipeline:** safe rendering, consistent archives, meaningful tests.
5. **Selective alerts:** new listings and price drops that meet buying criteria.
6. **Resale ledger:** purchases, actual costs, refunds, inventory and realized profit.
7. **Parcel-aware buying:** marginal freight, batteries, budget and deadlines.
8. **Lot assessment:** confirmed contents, unsold stock and handling time.
9. **Local comparison:** check whether buying in Poland beats importing.

Suggested order: **1 + 4 → 2 + 3 → 5 + 6**. Consider 7–9 after the first verified resale cycle.

## Read only what you need

| Document | Purpose |
|---|---|
| [Findings](review/findings.md) | What is wrong, examples, affected code and severity |
| [Recommendation model](review/recommendation-model.md) | Poland economics, evidence rules, buying gates and a validation experiment |
| [Product and roadmap](review/product-and-roadmap.md) | UX, cleanup, effort, dependencies and acceptance for choices 1–9 |
| [Evidence and verification](review/evidence.md) | Reproduction commands, browser observations, current official sources and limits |

## Current work state

### Scan paused — 2026-12-23

The owner paused the scan, because the watchlist has few live offers and the app does not
find new ones. See [How often it scans](README.md#how-often-it-scans). The last scheduled
run before the pause (51390097783) failed only because two scans saved at the same time.

### Validation findings 1 to 3 — 2026-12-23

- **1, fixed: editions.** A target that names an edition no longer matches an ordinary
  console or controller. The three reproduced cases (DS Lite Crystal, PS4 Pro Rathalos,
  PS4 Metal Gear Solid V) are now uncertain, so their verdict is at most verify. Rules:
  [decision model](guide/decision-model.md).
- **2, fixed in documents and app text: scan frequency.** The scan is scheduled every
  hour, but really runs about every 7 to 8 hours. The 180-minute stale rule did not
  change. An open page now also updates the age of each listing.
- **3, open owner decision: the watchlist is running out.** 17 of 99 Mercari listings are
  still available. The app and the report now show this. The owner must choose:
  1. select choice 5 (discovery of new listings) and supply sold prices for
     `data/comparables.json`; or
  2. add new listing IDs to `data/watchlist.json` by hand; or
  3. pause the scan.
- **Not covered:** a target that names only a colour, such as "Spice Orange", can still
  match another colour.

### Bug repair b3 to b6 — 2026-12-23

- **b3, light colours:** ライト joined to a colour word (ライトグレー) is a colour, not a
  Lite model. Directly after the console name it stays unclear, so the match is uncertain.
  Edition targets still need the edition name in the title.
- **b4, denied defects:** "no defect" written with が, も or では, or as カビありません, no
  longer makes a listing broken. A different defect in the same text still does.
- **b5, feed audit:** the forbidden-wording check skips the seller's title and
  description. It still checks all text that this project writes.
- **b6, removed listings:** only HTTP status 404 or an empty API answer means removed.
  An unrecognised page, such as a challenge page, is a fetch error.
- **Effect on the committed data:** none of the 99 stored Mercari listings changed.

### Bug repair b1 and b2 — 2026-12-23

- **Condition:** "powers on", "factory reset", junk sales, power failures and reversed
  claims no longer count as confirmed working.
- **Model code:** another PSP, PS Vita or GBA SP model is rejected however the title
  writes the code. A title without the code is uncertain.
- **Effect on the committed data:** no listing in the published feed changed. In
  `data/current_deals.json`, two false "confirmed working" labels were removed and one
  GBA SP listing became uncertain. Three other listings changed only their condition
  label. This check used the stored 240-character descriptions; the hourly scan reads
  the full text.

### Choices 1–4 — 2026-12-15

Owner selected `1-4`. Implemented:

1. **Reliable listings.**
   - Three-state matcher (match / uncertain / mismatch) that reads only the seller's
     title. All 8 known mismatches are rejected, with regression tests.
   - Observed prices only; the target price is never used as a fallback.
   - Availability states: sold, trading, removed, fetch error and search target. A
     network error is never "sold".
   - Ended auctions, and auctions with no end time, stay out of the feed.
   - The owner cap rejects listings and never edits prices.
   - The ID-refresh harvester and calibration scripts that produced the bad records
     were deleted.
2. **Evidence-backed profit.**
   - Valuation from `data/comparables.json`: at least 5 confirmed sales in 90 days.
     Otherwise the value is labelled an estimate.
   - Selling profile in the watchlist settings.
   - Base and downside contribution after selling fees, returns and owner time.
   - Limit solver; a zero limit is rejected.
   - Verdict gates. No buy without sold evidence and a confirmed profile.
   - The finished archive keeps only the last observed bid, marked
     `ended_unconfirmed`, with no profit fields.
   - Browser amounts match Python (`tests/test_browser_parity.py`).
3. **Less clutter.**
   - The app was rebuilt for the v3 feed (`docs/`): at most 5 opportunities, one
     primary action, details on demand, a hide control, and rejected listings in their
     own tab.
   - At 390×844 the collapsed card is 219 px, with no horizontal overflow.
   - Details use real buttons with `aria-expanded`; dialogs restore focus.
   - README is 105 lines and the generated `reports/latest.md` 20 lines.
   - Old generated reports moved to `archive/2026-11/`.
   - New guides: [decision model](guide/decision-model.md) and
     [buying procedure](guide/buying-procedure.md).
4. **Reliable pipeline.**
   - The DOM is built with `textContent` (no HTML from data). Links are limited to
     https on allowlisted hosts; this blocks `//host` and `/\host`.
   - CSP meta tag; service worker 3.0.0 with a bounded cache.
   - Atomic writes; a corrupt archive is quarantined, not seeded.
   - The scan stages its complete output set.
   - Tests are hermetic (verified by checksums and by a `git diff` step in CI).
   - Pinned requirements.
   - Separate `tests.yml` workflow; the scan job needs it. The `-X ours --autostash`
     rebase was removed.
   - `check_deals.py --strict` now audits the exported feed.

Local verification:

- 144 Python tests, including the Node parity test, and 4 Node tests.
- Strict audit.
- A live scan: 172 records, 8 visible, 2 on the shortlist (both verify).
- Chromium at 390×844 and 1280×900: no console errors, no overflow, keyboard path
  checked.

Owner inputs needed before any buy verdict:

- a confirmed `settings.selling_profile` in `data/watchlist.json`;
- sold comparables in `data/comparables.json`.

Known gaps:

- Yahoo is not observed automatically; all records are hand-made and shown as ended.
- No discovery of new listing IDs. That is part of choice 5.


### Switch offer research — 2026-11-11

Owner requested more Switch/Switch Lite offers now and one further scan at 08:00.
The bounded research scanner reads Yahoo search results and rechecks up to 24
Mercari item details per category, excluding Mercari auctions from fixed-price
results. It records actual prices, timestamps, source links, declared defects and
unknown/partial tests. Yahoo full descriptions could not be accessed, so those
records remain explicitly search-result candidates, with no invented closing time.
Results live in [the research report](reports/switch-offers.md) and its JSON sibling;
they are separate from the dashboard's verified listing inputs and resale model.

The requested one-off repeat is scheduled on the existing host for **2026-11-12
08:00 Europe/London (09:00 Europe/Warsaw)**, using user timer
`japan-switch-scan-20261112.timer`. It runs `scan_switch_offers.py --publish`,
which uses an isolated clone and commits/pushes only the two research files.
The timer is persistent across restarts; execution still depends on host/network
availability. Output goes to the same report, not a chat notification.

Previous category commit `e947f64`: [Actions passed](https://github.com/110kc3/japan-deal-watcher/actions/runs/43114057879), checked once this session.
Local verification: **166 tests**, strict audit, and an isolated local-Git publisher
check passed (only research files pushed; staged edits preserved). The enabled
persistent timer was checked for the exact next execution time. New delivery:
[Actions verification pending](https://github.com/110kc3/japan-deal-watcher/actions?query=branch%3Amain);
research/script-only changes do not match this workflow's push paths. The only
remaining accepted action after this delivery is the scheduled morning scan.

### Switch categories — 2026-11-11

Owner-selected scope: separate **Nintendo Switch Lite** and **Nintendo Switch**
categories in **Aukcje** and **Kup teraz**. Implemented filters, source-specific
search links, watchlist/catalogue registration, and calculator planning estimates.
No verified Switch listings were present, so these categories have empty tracked
lists and link to searches; no synthetic offers or resale prices were added.

Local verification: **162 tests**, strict audit, JavaScript syntax checks, and
Chromium at **390×844 / 1440×1000** passed. Browser checks covered the current empty
categories and temporary exported fixtures: separate filters in both tabs, correct
Yahoo/Mercari search queries, battery filtering and Python/browser calculator parity.
The existing staged scan data/report changes remain outside this scoped commit.

Delivery on `main`; [Actions verification pending after push](https://github.com/110kc3/japan-deal-watcher/actions?query=branch%3Amain).
Do not wait for CI; check the delivered commit once next session. No further
implementation task is selected by this addition.

### Earlier review snapshot

Review and proposals complete. **No implementation selected; no profitable resale verified.**

**104 tests and strict audit pass**, but miss the major defects. Browser flows, documentation links and diff checked; limitations are in the evidence record.

Delivery on `main`; [remote verification pending](https://github.com/110kc3/japan-deal-watcher/actions?query=branch%3Amain). Markdown-only changes do not trigger this workflow. Check once next session. Review files survive subsequent scans.
