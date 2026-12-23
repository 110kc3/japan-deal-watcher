# Decision model

How the pipeline turns an observed listing into one of four verdicts. The code lives
in `watcher/decision.py`, `watcher/valuation.py`, `watcher/product_matcher.py` and
`watcher/recommendation_model.py`. The browser repeats the money arithmetic in
`docs/logic.js`. `tests/test_browser_parity.py` checks that both give the same amounts.

## Verdicts

| Verdict | Label in the app | Meaning |
|---|---|---|
| buy | Sprawdź i kup do limitu | Every gate passed. Open the listing, re-check it, bid no more than the limit. |
| verify | Do sprawdzenia | Profitable on the numbers, but something is unconfirmed. |
| watch | Obserwuj | The right product, but the price is above the limit. |
| reject | Odrzucone | Not offered to you. The reasons are listed. |

Each gate can only make the verdict weaker. The final verdict is the weakest outcome
that any gate allows, and every reason is shown with the listing.

The **Okazje** view shows at most five listings with the verdict buy or verify. They
are ordered by verdict, then by the downside contribution, then by the base
contribution. The watch listings are behind a separate button. The **Odrzucone** tab
lists available Mercari listings that were rejected, with their reasons.

## Gates

1. **Availability.**
   - Only `available` listings can pass.
   - These are rejected: sold, in trading, removed, a fetch error, a search target
     (not a listing), an ended auction, or an auction with no known end time.
   - An observation older than 180 minutes, or with no observation time, is capped at
     verify. In the browser, a stale buy shows as verify, and the details give the age.
   - Scans are usually 7 to 8 hours apart, so listings are stale for most of the day.
     The limit stays at 180 minutes, because Mercari listings can sell within hours.
   - A network failure is a fetch error, never "sold". Only HTTP status 404 or an empty
     API answer means removed; an unrecognised page is a fetch error. The price is never copied from
     the watchlist target.
2. **Identity.**
   - The matcher reads only the seller's own title. It checks for:
     - accessory-only listings;
     - the product kind;
     - the platform;
     - console revisions (Switch, Lite, OLED and Switch 2; New 3DS; LL/XL; DS Lite and
       DSi; GBA SP and Micro);
     - model codes, also when the title writes a space, no separator, or a colour
       suffix (`PSP 3000`, `PSP3000`, `PSP-3000PB`, `PS Vita 2000`);
     - lot quantities;
     - a model's identifying words;
     - the edition, when the target names one (English and Japanese names are in
       `watcher/edition_matcher.py`).
   - A mismatch is rejected.
   - ライト joined to a colour word (ライトグレー) is a light colour. Directly after the
     console name it can also mean a Lite model, so the match is uncertain.
   - An uncertain match, such as a missing title, an unstated lot quantity, or a PSP,
     PS Vita or GBA SP title without the model code of the target, is capped at verify.
   - A console or controller target that names an edition is uncertain when:
     - the title does not name that edition;
     - the title mentions an included game (ソフト, 同梱);
     - a console title gives only the name of the game, without a word such as 限定 or
       エディション;
     - the edition has no known names in the matcher yet.
3. **Condition.**
   - Rejected: broken listings, listings for parts, and box-only listings.
   - A console that does not power on or start is broken.
   - Capped at verify: anything not described as working (or, for a lens, clean).
     "Powers on" (起動確認) and "factory reset" (初期化済) alone do not confirm that
     it works. A sale as junk (ジャンク) is never confirmed, even with a test claim.
   - A denied defect, such as 故障ではありません or カビが見られません, is not a defect.
   - A reversed claim, such as 動作品ではありません, does not confirm anything.
4. **Price.**
   - Cameras and lenses above the owner's cap (100 PLN, converted to JPY at the
     current rate) are rejected. The price itself is never changed.
   - If no bid is profitable, the listing is rejected.
   - If the price is above the computed limit, it is watch.
5. **Evidence and profile.**
   - No valuation means reject.
   - A valuation without at least 5 confirmed Polish sales in 90 days is capped at
     verify.
   - An unconfirmed selling profile is also capped at verify.

## Valuation

`data/comparables.json` holds Polish price evidence. Each entry:

```json
{
  "category_id": "psp_handheld",
  "model": "PSP-3000 (Piano Black)",
  "kind": "sold_confirmed",
  "price_pln": 340,
  "date": "2026-12-01",
  "source": "https://allegro.pl/...",
  "excluded": false
}
```

- The `kind` field takes one of three values:
  - `sold_confirmed`: a completed sale you saw;
  - `owner_settlement`: your own sale, after fees;
  - `asking`: a listed price. It is shown for context and never counted as a sale.
- `category_id` and `model` must match the watchlist target exactly (case is ignored).
- The base value depends on the evidence:
  - with at least 5 sold entries in 90 days: the median of those sales;
  - otherwise: the watchlist estimate `est_pl_value`, labelled as an estimate.
- The low value is:
  - with sold evidence: the median of the lower half of the sales;
  - for an estimate: 85% of the estimate.

## Economics

Landed cost (`watcher/costs.py`) is the sum of:

- the price;
- ZenMarket's 800 JPY domestic shipping and 2 EUR fee;
- the category's share of international shipping;
- a 3.5% top-up fee;
- 23% import VAT.

Per scenario, the contribution is:

> sale after the channel's haggling discount − landed cost − channel commission and
> fixed fee − packing and delivery − return allowance

The **decision contribution** also subtracts the owner's time (hours × hourly rate).

| Scenario | Sale | Cost |
|---|---|---|
| Base | 100% | 100% |
| Downside | 85% | 110% |
| Upside | 110% | 100% |

The **limit** is the highest bid at which all three of these hold:

- the base decision contribution is at least `min_contribution_pln`;
- the cash ROI is at least `min_cash_roi_pct`;
- the downside decision contribution is at least 0.

If the best bid is 0 JPY, the listing is rejected.

## Selling profile

The profile is in `data/watchlist.json` → `settings.selling_profile`:

| Field | Default | Meaning |
|---|---|---|
| `channel` | `allegro_lokalnie` | `allegro_standard`, `allegro_lokalnie`, `olx_cash` or `olx_delivery` |
| `confirmed` | `false` | Set to `true` once these numbers match how you actually sell |
| `owner_hourly_rate_pln` | 60 | Value of your time |
| `handling_hours` | 0.5 | Listing, packing and messages per item |
| `delivery_packing_pln` | 15 | Packaging and delivery you pay |
| `return_allowance_rate` | 0.05 | Share of the sale reserved for returns |
| `min_contribution_pln` | 75 | Smallest acceptable base decision contribution |
| `min_cash_roi_pct` | 25 | Smallest acceptable cash ROI |

**A buy verdict needs both a confirmed profile and sold comparables.** Until then, the
best possible verdict is verify.

## What is not claimed

- There is no realized profit. It will exist only once real settlements are
  recorded.
- The finished-auction archive stores the last observed bid, marked
  `ended_unconfirmed`, and never a profit.
- Search streams publish search links only; their ranges are not price evidence.

`check_deals.py --strict` (`watcher/feed_audit.py`) fails the build if the exported feed
breaks any of these rules.
