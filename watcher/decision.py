"""Turns one marketplace observation into a buying decision with its reasons.

Every exported offer passes through ``decide``. The verdict is the weakest outcome allowed by the
gates: identity, availability, freshness, condition, owner price caps, Polish resale evidence,
selling profile and the maximum bid solved by the recommendation model.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from .config import (
    CATEGORY_SHIPPING_SHARES,
    DEFAULT_SHIPPING_SHARE_PLN,
    MAX_CAMERA_PRICE_PLN,
    MAX_LENS_PRICE_PLN,
)
from .costs import calculate_landed_cost
from .product_matcher import MATCH, MISMATCH, UNCERTAIN, ProductMatcher
from .recommendation_model import RecommendationModel, SellingChannel
from .valuation import EVIDENCE_NONE, EVIDENCE_SOLD, value_target

BUY = "buy"
VERIFY = "verify"
WATCH = "watch"
REJECT = "reject"

VERDICT_LABELS = {
    BUY: "Sprawdź i kup do limitu",
    VERIFY: "Do sprawdzenia",
    WATCH: "Obserwuj",
    REJECT: "Odrzucone",
}
VERDICT_RANK = {BUY: 0, VERIFY: 1, WATCH: 2, REJECT: 3}

STALE_AFTER_MINUTES = 180
CAMERA_CATEGORIES = {"film_cameras_point_shoot"}
LENS_CATEGORIES = {"analog_lenses"}

DEFAULT_SELLING_PROFILE = {
    "channel": "allegro_lokalnie",
    "confirmed": False,
    "owner_hourly_rate_pln": 60.0,
    "handling_hours": 0.5,
    "delivery_packing_pln": 15.0,
    "return_allowance_rate": 0.05,
    "min_contribution_pln": 75.0,
    "min_cash_roi_pct": 25.0,
}


def selling_profile(settings: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    profile = dict(DEFAULT_SELLING_PROFILE)
    profile.update((settings or {}).get("selling_profile") or {})
    return profile


def parse_utc(value: Any) -> Optional[datetime]:
    if not value or not isinstance(value, str):
        return None
    text = value.strip().replace(" UTC", "").replace("Z", "")
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(text, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


def iso_utc(moment: Optional[datetime]) -> Optional[str]:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ") if moment else None


def observation_from_yahoo(record: Dict[str, Any], now: datetime) -> Dict[str, Any]:
    ends_at = parse_utc(record.get("ends_at_iso")) or parse_utc(record.get("ends_at"))
    if ends_at is None:
        availability = "unknown"
    elif ends_at <= now:
        availability = "ended"
    else:
        availability = "available"
    observed_price = record.get("current_price_jpy")
    auction_id = str(record.get("auction_id") or record.get("id") or "")
    return {
        "id": record.get("id") or auction_id,
        "auction_id": auction_id,
        "source": "yahoo",
        "category_id": record.get("category_id", ""),
        "category_name": record.get("category_name", ""),
        "model": record.get("model", ""),
        "color": record.get("color", ""),
        "target_note": record.get("custom_note", ""),
        "est_pl_value": record.get("est_pl_value"),
        "search_query_jp": record.get("search_query_jp", ""),
        "seller_title": record.get("seller_title"),
        "price_jpy": int(observed_price) if isinstance(observed_price, (int, float)) and observed_price > 0 else None,
        "buy_now_price_jpy": record.get("buy_now_price_jpy"),
        "image_url": record.get("image_url"),
        "availability": availability,
        "ends_at": iso_utc(ends_at),
        "observed_at": record.get("observed_at"),
        "checked_at": record.get("observed_at"),
        "battery_type": record.get("battery_type", "none"),
        "condition_type": "unknown",
        "condition_badge": "❓ Stan nieznany (brak opisu sprzedawcy)",
        "condition_evidence": None,
        "is_broken": False,
        "is_untested": True,
        "is_working": None,
    }


def owner_cap_jpy(category_id: str, rate_jpy: float) -> Optional[int]:
    cap_pln = None
    if category_id in CAMERA_CATEGORIES:
        cap_pln = MAX_CAMERA_PRICE_PLN
    elif category_id in LENS_CATEGORIES:
        cap_pln = MAX_LENS_PRICE_PLN
    if cap_pln is None or rate_jpy <= 0:
        return None
    return int(cap_pln / rate_jpy // 100 * 100)


def age_in_minutes(observed_at: Optional[str], now: datetime) -> Optional[int]:
    moment = parse_utc(observed_at)
    if moment is None:
        return None
    return max(0, int((now - moment).total_seconds() // 60))


def selling_channel(profile: Dict[str, Any]) -> SellingChannel:
    try:
        return SellingChannel(profile.get("channel"))
    except ValueError:
        return SellingChannel.ALLEGRO_LOKALNIE


def scenario_assumptions(profile: Dict[str, Any]) -> Dict[str, float]:
    return {
        "owner_hourly_rate": float(profile["owner_hourly_rate_pln"]),
        "handling_hours": float(profile["handling_hours"]),
        "delivery_packing_pln": float(profile["delivery_packing_pln"]),
        "return_allowance_rate": float(profile["return_allowance_rate"]),
    }


def economics_at_price(price_jpy, valuation, category_id, rates, profile):
    if price_jpy is None or valuation["base_pln"] is None:
        return None, None
    costs = calculate_landed_cost(price_jpy, category_id, rates["jpy"], rates["eur"])
    scenarios = RecommendationModel.calculate_deal_scenarios(
        sale_price_pln=valuation["base_pln"],
        landed_cost_pln=costs["landed_cost_pln"],
        channel=selling_channel(profile),
        assumptions=scenario_assumptions(profile),
    )
    return costs, {name: result.to_dict() for name, result in scenarios.items()}


def solve_limit(valuation, category_id, rates, profile, cap_jpy):
    if valuation["base_pln"] is None:
        return {"is_feasible": False, "max_bid_jpy": 0, "reason": "Brak wyceny – nie da się wyznaczyć limitu"}
    assumptions = scenario_assumptions(profile)
    result = RecommendationModel.solve_max_bid(
        est_sale_pln=valuation["base_pln"],
        rate_jpy=rates["jpy"],
        rate_eur=rates["eur"],
        category_id=category_id,
        shipping_share_pln=CATEGORY_SHIPPING_SHARES.get(category_id, DEFAULT_SHIPPING_SHARE_PLN),
        channel=selling_channel(profile),
        min_contribution_pln=float(profile["min_contribution_pln"]),
        min_roi_pct=float(profile["min_cash_roi_pct"]),
        owner_hourly_rate=assumptions["owner_hourly_rate"],
        handling_hours=assumptions["handling_hours"],
        delivery_packing_pln=assumptions["delivery_packing_pln"],
        return_allowance_rate=assumptions["return_allowance_rate"],
        max_bid_cap_jpy=cap_jpy,
    )
    return {"is_feasible": result["is_feasible"], "max_bid_jpy": result["max_bid_jpy"], "reason": result.get("reason")}


class Gate:
    def __init__(self):
        self.verdict = BUY
        self.reasons: List[str] = []

    def limit(self, verdict: str, reason: str) -> None:
        self.reasons.append(reason)
        if VERDICT_RANK[verdict] > VERDICT_RANK[self.verdict]:
            self.verdict = verdict


def availability_gate(gate: Gate, observation: Dict[str, Any], age: Optional[int]) -> None:
    availability = observation.get("availability")
    if availability == "available":
        if age is None:
            gate.limit(VERIFY, "Nieznany czas obserwacji – sprawdź ofertę przed zakupem")
        elif age > STALE_AFTER_MINUTES:
            gate.limit(VERIFY, f"Dane sprzed {age // 60} h – sprawdź, czy oferta jest aktualna")
        return
    labels = {
        "ended": "Aukcja zakończona",
        "sold": "Sprzedane",
        "trading": "W trakcie transakcji",
        "removed": "Oferta usunięta",
        "fetch_error": "Nie udało się sprawdzić oferty",
        "search_target": "To cel wyszukiwania, nie konkretna oferta",
        "unknown": "Nieznany status lub czas zakończenia",
    }
    gate.limit(REJECT, labels.get(availability, "Oferta niedostępna"))


def identity_gate(gate: Gate, identity) -> None:
    if identity.status == MISMATCH:
        gate.limit(REJECT, f"Inny produkt: {identity.reason}")
    elif identity.status == UNCERTAIN:
        gate.limit(VERIFY, f"Tożsamość niepotwierdzona: {identity.reason}")


def condition_gate(gate: Gate, observation: Dict[str, Any]) -> None:
    if observation.get("is_broken"):
        gate.limit(REJECT, f"Uszkodzone lub pułapka oferty ({observation.get('condition_evidence') or 'opis'})")
    elif observation.get("condition_type") not in {"confirmed_working", "lens_clean"}:
        gate.limit(VERIFY, "Działanie niepotwierdzone przez sprzedawcę")


def price_gate(gate: Gate, price_jpy: Optional[int], cap_jpy: Optional[int], limit: Dict[str, Any]) -> None:
    if price_jpy is None:
        gate.limit(REJECT, "Brak zaobserwowanej ceny")
        return
    if cap_jpy is not None and price_jpy > cap_jpy:
        gate.limit(REJECT, f"Cena ponad Twój limit 100 zł ({price_jpy:,} > {cap_jpy:,} JPY)")
        return
    if not limit["is_feasible"]:
        gate.limit(REJECT, limit.get("reason") or "Brak opłacalnego limitu zakupu")
    elif price_jpy > limit["max_bid_jpy"]:
        gate.limit(WATCH, f"Cena {price_jpy:,} JPY powyżej limitu {limit['max_bid_jpy']:,} JPY")


def evidence_gate(gate: Gate, valuation: Dict[str, Any], profile: Dict[str, Any]) -> None:
    if valuation["evidence"] == EVIDENCE_NONE:
        gate.limit(REJECT, "Brak wyceny w Polsce")
    elif valuation["evidence"] != EVIDENCE_SOLD:
        gate.limit(VERIFY, "Wycena to szacunek – brak 5 potwierdzonych sprzedaży w PL z 90 dni")
    if not profile.get("confirmed"):
        gate.limit(VERIFY, "Profil sprzedaży niepotwierdzony – koszty sprzedaży są założeniem")


def risk_notes(observation: Dict[str, Any]) -> List[str]:
    notes = []
    if observation.get("battery_type") == "li-ion":
        notes.append("Bateria Li-Ion – sprawdź zasady wysyłki")
    if observation.get("is_untested"):
        notes.append("Niesprawdzone działanie – możliwa naprawa lub zwrot")
    return notes


def decide(
    observation: Dict[str, Any],
    rates: Dict[str, float],
    profile: Dict[str, Any],
    comparables: List[Dict[str, Any]],
    now: datetime,
) -> Dict[str, Any]:
    category_id = observation.get("category_id", "")
    target = {"model": observation.get("model", ""), "category_id": category_id}
    identity = ProductMatcher.verify_deal(target, observation)
    valuation = value_target(category_id, target["model"], observation.get("est_pl_value"), comparables, now.date())
    cap_jpy = owner_cap_jpy(category_id, rates["jpy"])
    limit = solve_limit(valuation, category_id, rates, profile, cap_jpy)
    price_jpy = observation.get("price_jpy")
    costs, scenarios = economics_at_price(price_jpy, valuation, category_id, rates, profile)
    age = age_in_minutes(observation.get("observed_at"), now)

    gate = Gate()
    availability_gate(gate, observation, age)
    identity_gate(gate, identity)
    condition_gate(gate, observation)
    price_gate(gate, price_jpy, cap_jpy, limit)
    evidence_gate(gate, valuation, profile)

    return {
        "verdict": gate.verdict,
        "verdict_label": VERDICT_LABELS[gate.verdict],
        "reasons": gate.reasons,
        "risks": risk_notes(observation),
        "identity": identity.to_dict(),
        "availability": observation.get("availability"),
        "observed_at": observation.get("observed_at"),
        "age_minutes_at_export": age,
        "valuation": valuation,
        "costs": costs,
        "scenarios": scenarios,
        "max_bid_jpy": limit["max_bid_jpy"] if limit["is_feasible"] else None,
        "owner_cap_jpy": cap_jpy,
        "profile_confirmed": bool(profile.get("confirmed")),
    }


def shortlist_sort_key(record: Dict[str, Any]):
    decision = record["decision"]
    downside = (decision.get("scenarios") or {}).get("downside", {}).get("decision_contribution_pln", float("-inf"))
    base = (decision.get("scenarios") or {}).get("base", {}).get("decision_contribution_pln", float("-inf"))
    return (VERDICT_RANK[decision["verdict"]], -downside, -base)
