"""Builds docs/data/deals.json, the feed read by the web app and the Markdown report."""

import urllib.parse
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from .config import (
    APP_VERSION,
    AVIA_MAX_WEIGHT_G,
    CATEGORY_ESTIMATED_WEIGHTS_G,
    CATEGORY_SHIPPING_SHARES,
    DEFAULT_EUR_PLN_RATE,
    DEFAULT_ITEM_WEIGHT_G,
    DEFAULT_JPY_PLN_RATE,
    DEFAULT_SHIPPING_SHARE_PLN,
    DOCS_DATA_FILE,
    FEED_SCHEMA_VERSION,
    OUTER_BOX_BUFFER_WEIGHT_G,
    SHIPPING_METHODS,
    VAT_RATE,
    ZENMARKET_DEPOSIT_FEE_RATE,
    ZENMARKET_FEE_EUR,
    ZENMARKET_FEE_JPY,
)
from .consolidation import resolve_item_weight
from .decision import (
    REJECT,
    STALE_AFTER_MINUTES,
    decide,
    iso_utc,
    observation_from_yahoo,
    selling_profile,
    shortlist_sort_key,
)
from .finished_auctions_tracker import FinishedAuctionsTracker
from .market_queries import clean_polish_market_queries
from .recommendation_model import ChannelFeeProfile, SellingChannel
from .search_streams import generate_search_streams
from .storage import atomic_write_json
from .valuation import MIN_SOLD_SAMPLE, WINDOW_DAYS

SHORTLIST_SIZE = 5
LOW_WATCHLIST_SHARE = 0.25

CATEGORIES = [
    {"id": "nintendo_switch_lite", "name": "Nintendo Switch Lite", "icon": "🎮", "battery": True},
    {"id": "nintendo_switch", "name": "Nintendo Switch", "icon": "🎮", "battery": True},
    {"id": "nintendo_3ds_handhelds", "name": "Nintendo 3DS & New 3DS", "icon": "🕹️", "battery": True},
    {"id": "nintendo_ds_handhelds", "name": "Nintendo DSi LL & DS Lite", "icon": "🎮", "battery": True},
    {"id": "gameboy_advance_retro", "name": "Game Boy Advance & Retro", "icon": "👾", "battery": True},
    {"id": "ps_vita", "name": "PlayStation Vita", "icon": "✨", "battery": True},
    {"id": "psp_handheld", "name": "Sony PSP", "icon": "⚡", "battery": True},
    {"id": "retro_games_mix", "name": "Pakiety gier retro", "icon": "📦", "battery": False},
    {"id": "danshari_mystery_lots", "name": "Pakiety mieszane (danshari)", "icon": "🎁", "battery": False},
    {"id": "high_margin_curated_consoles", "name": "Konsole stacjonarne", "icon": "💎", "battery": False},
    {"id": "ps5_limited_controllers", "name": "Kontrolery PS5", "icon": "🎮", "battery": True},
    {"id": "ps_retro_limited_controllers", "name": "Kontrolery PS1–PS4", "icon": "🎯", "battery": False},
    {"id": "film_cameras_point_shoot", "name": "Aparaty kompaktowe 35mm (≤ 100 zł)", "icon": "📷", "battery": False},
    {"id": "analog_lenses", "name": "Obiektywy manualne (≤ 100 zł)", "icon": "🔍", "battery": False},
]

PLACEHOLDER_IMAGE = "./assets/images/placeholder.svg"
YAHOO_IMAGE_HOST = "https://auc-pctr.c.yimg.jp"


def resolve_image_url(image_url: Optional[str]) -> str:
    if not image_url or not isinstance(image_url, str) or not image_url.strip():
        return PLACEHOLDER_IMAGE
    clean = image_url.strip()
    if clean.startswith(YAHOO_IMAGE_HOST):
        return f"https://www.jauce.com/read_yafile/{clean}"
    return clean


def polish_market_links(observation: Dict[str, Any]) -> Dict[str, str]:
    query, slug = clean_polish_market_queries(observation)
    return {
        "allegro_search": f"https://allegro.pl/listing?string={urllib.parse.quote(query)}",
        "olx_search": f"https://www.olx.pl/oferty/q-{slug}/",
    }


def mercari_links(observation: Dict[str, Any]) -> Dict[str, str]:
    item_id = str(observation.get("id", ""))
    query = urllib.parse.quote(observation.get("search_query_jp") or observation.get("model", ""))
    return {
        "primary_url": f"https://zenmarket.jp/pl/mercariproduct.aspx?itemCode={item_id}",
        "source_url": f"https://jp.mercari.com/item/{item_id}",
        "buyee_url": f"https://buyee.jp/mercari/item/{item_id}",
        "search_url": f"https://zenmarket.jp/pl/mercari.aspx?q={query}",
        **polish_market_links(observation),
    }


def yahoo_links(observation: Dict[str, Any]) -> Dict[str, str]:
    auction_id = str(observation.get("auction_id", ""))
    query = urllib.parse.quote(observation.get("search_query_jp") or observation.get("model", ""))
    return {
        "primary_url": f"https://zenmarket.jp/pl/auction.aspx?itemCode={auction_id}",
        "source_url": f"https://page.auctions.yahoo.co.jp/jp/auction/{auction_id}",
        "buyee_url": f"https://buyee.jp/item/yahoo/auction/{auction_id}",
        "search_url": f"https://zenmarket.jp/pl/yahoo.aspx?q={query}&sort=end&order=asc",
        "closed_search_url": f"https://auctions.yahoo.co.jp/closedsearch/closedsearch?p={query}",
        **polish_market_links(observation),
    }


def contribution(decision: Dict[str, Any], scenario: str) -> Optional[float]:
    scenarios = decision.get("scenarios") or {}
    return scenarios.get(scenario, {}).get("decision_contribution_pln")


def build_record(observation: Dict[str, Any], decision: Dict[str, Any], rate_jpy: float) -> Dict[str, Any]:
    price_jpy = observation.get("price_jpy")
    is_yahoo = observation.get("source") == "yahoo"
    weight_g = resolve_item_weight(observation)
    costs = decision.get("costs") or {}
    return {
        "id": str(observation.get("id")),
        "source": observation.get("source"),
        "platform": "Yahoo! Auctions" if is_yahoo else "Mercari",
        "category_id": observation.get("category_id", ""),
        "category_name": observation.get("category_name", ""),
        "model": observation.get("model", ""),
        "color": observation.get("color", ""),
        "seller_title": observation.get("seller_title"),
        "description_snippet": observation.get("description_snippet", ""),
        "target_note": observation.get("target_note", ""),
        "image_url": resolve_image_url(observation.get("image_url")),
        "battery_type": observation.get("battery_type", "none"),
        "has_battery": observation.get("battery_type") == "li-ion",
        "est_weight_g": weight_g,
        "condition_type": observation.get("condition_type"),
        "condition_badge": observation.get("condition_badge"),
        "price_jpy": price_jpy,
        "price_pln_raw": round(price_jpy * rate_jpy, 2) if price_jpy is not None else None,
        "buy_now_price_jpy": observation.get("buy_now_price_jpy"),
        "ends_at": observation.get("ends_at"),
        "observed_at": observation.get("observed_at"),
        "landed_cost_pln": costs.get("landed_cost_pln"),
        "est_pl_value": decision["valuation"]["base_pln"],
        "est_margin_pln": contribution(decision, "base"),
        "downside_margin_pln": contribution(decision, "downside"),
        "decision": decision,
        "links": yahoo_links(observation) if is_yahoo else mercari_links(observation),
    }


def rejected_summary(record: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": record["id"],
        "source": record["source"],
        "model": record["model"],
        "seller_title": record["seller_title"],
        "price_jpy": record["price_jpy"],
        "reasons": record["decision"]["reasons"],
        "links": {"primary_url": record["links"]["primary_url"]},
    }


def channel_fee_table() -> Dict[str, Dict[str, float]]:
    table = {}
    for channel in SellingChannel:
        profile = ChannelFeeProfile.get_profile(channel)
        table[channel.value] = {
            "name": profile.name,
            "commission_rate": profile.commission_rate,
            "fixed_fee_pln": profile.fixed_fee_pln,
            "haggling_discount_rate": profile.haggling_discount_rate,
        }
    return table


def is_running_low(checked: int, available: int) -> bool:
    return checked > 0 and available < checked * LOW_WATCHLIST_SHARE


def source_health(observations: List[Dict[str, Any]], source: str) -> Dict[str, Any]:
    rows = [o for o in observations if o.get("source") == source]
    observed = [o["observed_at"] for o in rows if o.get("observed_at")]
    fetch_errors = sum(1 for o in rows if o.get("availability") == "fetch_error")
    available = sum(1 for o in rows if o.get("availability") == "available")
    return {
        "records": len(rows),
        "observed": len(observed),
        "fetch_errors": fetch_errors,
        "available": available,
        "running_low": is_running_low(len(rows) - fetch_errors, available),
        "last_observed_at": max(observed) if observed else None,
    }


class WebappExporter:
    def __init__(
        self,
        rate_jpy: float = DEFAULT_JPY_PLN_RATE,
        rate_eur: float = DEFAULT_EUR_PLN_RATE,
        is_live_rate: bool = False,
        timeline_status: Optional[Dict[str, Any]] = None,
        mercari_observations: Optional[List[Dict[str, Any]]] = None,
        yahoo_records: Optional[List[Dict[str, Any]]] = None,
        finished_tracker: Optional[FinishedAuctionsTracker] = None,
        settings: Optional[Dict[str, Any]] = None,
        comparables: Optional[List[Dict[str, Any]]] = None,
        now: Optional[datetime] = None,
    ):
        self.rates = {"jpy": float(rate_jpy), "eur": float(rate_eur)}
        self.is_live_rate = is_live_rate
        self.timeline = timeline_status or {}
        self.mercari_observations = mercari_observations or []
        self.yahoo_records = yahoo_records or []
        self.finished_tracker = finished_tracker
        self.profile = selling_profile(settings)
        self.comparables = comparables or []
        self.now = now or datetime.now(timezone.utc)

    def observations(self) -> List[Dict[str, Any]]:
        yahoo = [observation_from_yahoo(record, self.now) for record in self.yahoo_records]
        return list(self.mercari_observations) + yahoo

    def meta(self, records, observations, shortlist_ids) -> Dict[str, Any]:
        visible = [r for r in records if r["decision"]["verdict"] != REJECT]
        return {
            "schema_version": FEED_SCHEMA_VERSION,
            "app_version": APP_VERSION,
            "generated_at": iso_utc(self.now),
            "exchange_rates": {
                "rate_jpy": self.rates["jpy"],
                "rate_eur": self.rates["eur"],
                "is_live": self.is_live_rate,
            },
            "cost_model": {
                "zenmarket_fee_jpy": ZENMARKET_FEE_JPY,
                "zenmarket_fee_eur": ZENMARKET_FEE_EUR,
                "deposit_rate": ZENMARKET_DEPOSIT_FEE_RATE,
                "vat_rate": VAT_RATE,
                "category_shipping_shares": CATEGORY_SHIPPING_SHARES,
                "default_shipping_share_pln": DEFAULT_SHIPPING_SHARE_PLN,
            },
            "weight_config": {
                "outer_box_buffer_g": OUTER_BOX_BUFFER_WEIGHT_G,
                "avia_max_weight_g": AVIA_MAX_WEIGHT_G,
                "default_item_weight_g": DEFAULT_ITEM_WEIGHT_G,
                "category_weights": CATEGORY_ESTIMATED_WEIGHTS_G,
            },
            "shipping_methods": SHIPPING_METHODS,
            "selling_profile": self.profile,
            "channel_fees": channel_fee_table(),
            "decision_rules": {
                "stale_after_minutes": STALE_AFTER_MINUTES,
                "min_sold_sample": MIN_SOLD_SAMPLE,
                "sold_window_days": WINDOW_DAYS,
                "shortlist_size": SHORTLIST_SIZE,
            },
            "storage_window": self.timeline,
            "source_health": {
                "mercari": source_health(observations, "mercari"),
                "yahoo": source_health(observations, "yahoo"),
            },
            "shortlist_ids": shortlist_ids,
            "counts": {
                "observed": len(records),
                "visible": len(visible),
                "rejected": len(records) - len(visible),
                "shortlist": len(shortlist_ids),
                "auctions": sum(1 for r in visible if r["source"] == "yahoo"),
                "mercari_deals": sum(1 for r in visible if r["source"] == "mercari"),
            },
        }

    def build_feed(self) -> Dict[str, Any]:
        observations = self.observations()
        records = []
        for observation in observations:
            decision = decide(observation, self.rates, self.profile, self.comparables, self.now)
            records.append(build_record(observation, decision, self.rates["jpy"]))
        visible = sorted((r for r in records if r["decision"]["verdict"] != REJECT), key=shortlist_sort_key)
        rejected = [rejected_summary(r) for r in records if r["decision"]["verdict"] == REJECT and r["source"] == "mercari"
                    and r["decision"]["availability"] == "available"]
        shortlist_ids = [r["id"] for r in visible if r["decision"]["verdict"] in {"buy", "verify"}][:SHORTLIST_SIZE]
        finished = self.finished_tracker.get_all() if self.finished_tracker else []
        return {
            "meta": self.meta(records, observations, shortlist_ids),
            "categories": CATEGORIES,
            "auctions": [r for r in visible if r["source"] == "yahoo"],
            "mercari_deals": [r for r in visible if r["source"] == "mercari"],
            "rejected": rejected,
            "finished_auctions": finished,
            "search_streams": generate_search_streams(),
        }

    def export(self, output_file: Optional[Path] = None) -> Dict[str, Any]:
        target_path = Path(output_file or DOCS_DATA_FILE)
        feed = self.build_feed()
        atomic_write_json(target_path, feed)
        if self.finished_tracker:
            self.finished_tracker.sync_to(target_path.parent / "finished_auctions.json")
        return {"target_path": str(target_path), "feed": feed, **feed["meta"]["counts"]}

