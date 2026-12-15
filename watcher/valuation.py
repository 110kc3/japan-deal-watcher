"""Polish resale value for a search target, with the strength of the evidence behind it."""

from datetime import date, datetime
from statistics import median
from typing import Any, Dict, List, Optional

SOLD_KINDS = {"sold_confirmed", "owner_settlement"}
ASKING_KIND = "asking"
WINDOW_DAYS = 90
MIN_SOLD_SAMPLE = 5
ESTIMATE_DOWNSIDE_FACTOR = 0.85

EVIDENCE_SOLD = "sold"
EVIDENCE_SPARSE_SOLD = "sparse_sold"
EVIDENCE_ESTIMATE = "estimate"
EVIDENCE_NONE = "none"

EVIDENCE_LABELS = {
    EVIDENCE_SOLD: "Potwierdzone sprzedaże w PL",
    EVIDENCE_SPARSE_SOLD: "Za mało potwierdzonych sprzedaży",
    EVIDENCE_ESTIMATE: "Szacunek z listy obserwowanych (bez dowodu sprzedaży)",
    EVIDENCE_NONE: "Brak wyceny",
}


def comparable_key(category_id: str, model: str) -> str:
    return f"{(category_id or '').strip().lower()}|{(model or '').strip().lower()}"


def parse_day(value: Any) -> Optional[date]:
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).date()
    except ValueError:
        return None


def relevant_sold_comparables(comparables: List[Dict[str, Any]], key: str, today: date) -> List[float]:
    prices = []
    for comparable in comparables:
        if comparable.get("excluded") or comparable.get("kind") not in SOLD_KINDS:
            continue
        if comparable_key(comparable.get("category_id"), comparable.get("model")) != key:
            continue
        sold_on = parse_day(comparable.get("date"))
        if sold_on is None or (today - sold_on).days > WINDOW_DAYS or sold_on > today:
            continue
        price = comparable.get("price_pln")
        if isinstance(price, (int, float)) and price > 0:
            prices.append(float(price))
    return sorted(prices)


def lower_half_median(prices: List[float]) -> float:
    lower = prices[: max(1, len(prices) // 2)]
    return median(lower)


def value_target(
    category_id: str,
    model: str,
    owner_estimate_pln: Optional[float],
    comparables: List[Dict[str, Any]],
    today: date,
) -> Dict[str, Any]:
    key = comparable_key(category_id, model)
    sold_prices = relevant_sold_comparables(comparables, key, today)
    asking_count = sum(
        1 for c in comparables
        if c.get("kind") == ASKING_KIND and comparable_key(c.get("category_id"), c.get("model")) == key
    )

    if len(sold_prices) >= MIN_SOLD_SAMPLE:
        evidence = EVIDENCE_SOLD
        base = median(sold_prices)
        low = lower_half_median(sold_prices)
    elif sold_prices:
        evidence = EVIDENCE_SPARSE_SOLD
        base = median(sold_prices)
        low = min(sold_prices)
    elif owner_estimate_pln and owner_estimate_pln > 0:
        evidence = EVIDENCE_ESTIMATE
        base = float(owner_estimate_pln)
        low = base * ESTIMATE_DOWNSIDE_FACTOR
    else:
        return {
            "evidence": EVIDENCE_NONE,
            "evidence_label": EVIDENCE_LABELS[EVIDENCE_NONE],
            "base_pln": None,
            "low_pln": None,
            "sold_sample_size": 0,
            "asking_sample_size": asking_count,
            "window_days": WINDOW_DAYS,
        }

    return {
        "evidence": evidence,
        "evidence_label": EVIDENCE_LABELS[evidence],
        "base_pln": round(base, 2),
        "low_pln": round(low, 2),
        "sold_sample_size": len(sold_prices),
        "asking_sample_size": asking_count,
        "window_days": WINDOW_DAYS,
    }
