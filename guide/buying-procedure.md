# Buying procedure

A short checklist for acting on a listing from the app. It replaces the archived
`AUCTION_SNIPING_GUIDE.md`.

## Before you bid or buy

1. **Open the original listing,** not just the ZenMarket page. Confirm it is still
   available and that the price is still the one shown in the app.
2. **Read the seller's title and description yourself.** Check the exact model,
   revision, colour, region and lot contents. These Japanese terms need a closer look:
   - ジャンク: junk, sold as-is;
   - 動作未確認: not tested;
   - 箱のみ: box only;
   - 部品取り: for parts.
3. **Check the photos** for missing parts, screen damage, battery swelling and lens
   haze or fungus.
4. **Confirm the seller's domestic shipping cost** (送料). If it is not included, it
   is added to your cost.
5. **Recalculate** with the app's calculator at the current price. Use your own
   expected Polish sale price, and check a few sold listings on Allegro or OLX.
6. **Respect the limit.** The limit already includes the downside scenario. Do not
   raise it during an auction.

## Yahoo! Auctions

- Auctions with automatic extension (自動延長) extend by a few minutes whenever
  someone bids near the end, so the final price forms late.
- Enter your limit as a single proxy or last-minute bid in ZenMarket. You pay one
  increment above the next-highest bid, up to your limit.
- A low current price days before the end says little about the final price.
- Watch for sellers with very few ratings and for sudden bid jumps from new accounts.

## Mercari

- A fixed price can be bought immediately. Listings often sell within hours, so
  verify and buy quickly or let it go.
- Items marked 売り切れ (sold out) or 取引中 (in trading) are no longer available.

## Shipping and batteries

- Lithium-ion batteries are restricted on air shipments. Before you combine items,
  check ZenMarket's current rules and the carrier's limits for the method you choose.
- The parcel planner in the app estimates weight and shipping from configured price
  lists. Treat it as a plan and confirm the real quote in ZenMarket.
- Free storage time at ZenMarket is limited. Plan when to consolidate before you buy
  more.

## After buying

Record the actual price, fees, shipping, VAT and, later, the sale price and selling
fees. Settled sales can be added to `data/comparables.json` as `owner_settlement`.
They become the evidence that allows future buy verdicts (see
[decision-model.md](decision-model.md)).
