from datetime import datetime, timezone

NOW = datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc)
RATES = {"jpy": 0.0256, "eur": 4.46}


def mercari_observation(**overrides):
    observation = {
        "id": "m1000000001",
        "source": "mercari",
        "category_id": "ps_retro_limited_controllers",
        "category_name": "Kontrolery PS1–PS4",
        "model": "PS1 DualShock Island Blue Boxed (SCPH-1200)",
        "color": "",
        "target_note": "",
        "est_pl_value": 349.0,
        "search_query_jp": "DUALSHOCK アイランドブルー",
        "seller_title": "SONY PS1 純正 DUALSHOCK SCPH-1200 アイランドブルー 動作確認済み",
        "description_snippet": "",
        "price_jpy": 1500,
        "image_url": None,
        "availability": "available",
        "status": "Dostępne",
        "observed_at": "2026-12-15T11:30:00Z",
        "checked_at": "2026-12-15T11:30:00Z",
        "condition_type": "confirmed_working",
        "condition_badge": "✅",
        "condition_evidence": "動作確認済み",
        "is_broken": False,
        "is_untested": False,
        "is_working": True,
        "battery_type": "none",
    }
    observation.update(overrides)
    return observation


def sold_comparables(model, category_id, prices, day="2026-12-01"):
    return [
        {"category_id": category_id, "model": model, "kind": "sold_confirmed", "price_pln": price, "date": day}
        for price in prices
    ]


CONFIRMED_PROFILE = {"selling_profile": {"confirmed": True, "channel": "allegro_lokalnie"}}
