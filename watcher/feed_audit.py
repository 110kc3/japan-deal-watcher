"""Contract checks for the published feed; check_deals.py runs them after every scan."""

import json
import re
from typing import Any, Dict, List
from urllib.parse import urlparse

from .config import FEED_SCHEMA_VERSION
from .decision import BUY, REJECT, VERIFY
from .product_matcher import MATCH, MISMATCH
from .valuation import EVIDENCE_SOLD
from .webapp_exporter import SHORTLIST_SIZE

ALLOWED_LINK_HOSTS = (
    "zenmarket.jp", "mercari.com", "yahoo.co.jp", "allegro.pl", "olx.pl", "buyee.jp", "jauce.com", "mercdn.net",
)
FORBIDDEN_WORDING = re.compile(
    r"gwarant|guarantee|pewny zysk|sure_arbitrage|ai vision|realized_margin|zrealizowany arbitraż|bez ryzyka",
    re.IGNORECASE,
)

SELLER_TEXT_FIELDS = {"seller_title", "description_snippet"}


def without_seller_text(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: without_seller_text(item) for key, item in value.items() if key not in SELLER_TEXT_FIELDS}
    if isinstance(value, list):
        return [without_seller_text(item) for item in value]
    return value


def link_problems(record_id: str, links: Dict[str, Any]) -> List[str]:
    problems = []
    for name, url in (links or {}).items():
        if url is None:
            continue
        parsed = urlparse(str(url))
        host = parsed.hostname or ""
        if parsed.scheme != "https" or not any(host == h or host.endswith("." + h) for h in ALLOWED_LINK_HOSTS):
            problems.append(f"{record_id}: link '{name}' is not an allowed https marketplace URL ({url})")
    return problems


def buy_verdict_problems(record: Dict[str, Any]) -> List[str]:
    decision = record["decision"]
    problems = []
    if decision["identity"]["status"] != MATCH:
        problems.append("identity not matched")
    if decision["valuation"]["evidence"] != EVIDENCE_SOLD:
        problems.append("no sold evidence")
    if not decision.get("profile_confirmed"):
        problems.append("selling profile not confirmed")
    if decision.get("max_bid_jpy") is None or record["price_jpy"] > decision["max_bid_jpy"]:
        problems.append("price above limit")
    return [f"{record['id']}: buy verdict with {p}" for p in problems]


def visible_record_problems(record: Dict[str, Any]) -> List[str]:
    decision = record["decision"]
    record_id = record["id"]
    problems = []
    if decision["verdict"] == REJECT:
        problems.append(f"{record_id}: rejected record is published as visible")
    if decision["availability"] != "available":
        problems.append(f"{record_id}: visible record is not available ({decision['availability']})")
    if decision["identity"]["status"] == MISMATCH:
        problems.append(f"{record_id}: visible record is a product mismatch")
    if not isinstance(record.get("price_jpy"), int):
        problems.append(f"{record_id}: visible record has no observed integer price")
    cap = decision.get("owner_cap_jpy")
    if cap is not None and isinstance(record.get("price_jpy"), int) and record["price_jpy"] > cap:
        problems.append(f"{record_id}: price above the owner's 100 zł cap is visible")
    if decision["verdict"] == BUY:
        problems.extend(buy_verdict_problems(record))
    problems.extend(link_problems(record_id, record.get("links")))
    return problems


def audit_feed(feed: Dict[str, Any]) -> List[str]:
    problems = []
    meta = feed.get("meta", {})
    if meta.get("schema_version") != FEED_SCHEMA_VERSION:
        problems.append(f"schema_version {meta.get('schema_version')} != {FEED_SCHEMA_VERSION}")
    visible = feed.get("auctions", []) + feed.get("mercari_deals", [])
    for record in visible:
        problems.extend(visible_record_problems(record))
    by_id = {r["id"]: r for r in visible}
    shortlist = meta.get("shortlist_ids", [])
    if len(shortlist) > SHORTLIST_SIZE:
        problems.append(f"shortlist has {len(shortlist)} entries (max {SHORTLIST_SIZE})")
    for record_id in shortlist:
        record = by_id.get(record_id)
        if record is None or record["decision"]["verdict"] not in {BUY, VERIFY}:
            problems.append(f"shortlist entry {record_id} is not a visible buy/verify record")
    for entry in feed.get("finished_auctions", []):
        if not entry.get("observed_at") or entry.get("outcome") != "ended_unconfirmed":
            problems.append(f"finished auction {entry.get('id')} lacks a real observation")
    forbidden = FORBIDDEN_WORDING.search(json.dumps(without_seller_text(feed), ensure_ascii=False))
    if forbidden:
        problems.append(f"feed contains forbidden wording: {forbidden.group(0)}")
    return problems
