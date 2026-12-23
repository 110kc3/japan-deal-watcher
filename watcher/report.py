"""Writes reports/latest.md: the shortlist and pipeline health from the exported feed."""

from typing import Any, Dict, List

SCAN_FREQUENCY_NOTE = (
    "Skan zaplanowano co godzinę, ale GitHub zwykle uruchamia go co 7–8 h, a czasem dopiero po ponad dobie."
)
APP_URL = "https://110kc3.github.io/japan-deal-watcher/"


def sanitize_md(text: Any) -> str:
    return str(text or "").replace("|", "/").replace("\n", " ").replace("<", "‹").replace(">", "›").strip()


def money(value: Any) -> str:
    return f"{value:+.0f} zł" if isinstance(value, (int, float)) else "—"


def shortlist_rows(feed: Dict[str, Any]) -> List[str]:
    by_id = {r["id"]: r for r in feed["auctions"] + feed["mercari_deals"]}
    rows = []
    for record_id in feed["meta"]["shortlist_ids"]:
        record = by_id[record_id]
        decision = record["decision"]
        title = sanitize_md(record.get("seller_title") or record["model"])
        limit = decision.get("max_bid_jpy")
        reasons = "; ".join(sanitize_md(r) for r in decision["reasons"][:2]) or "—"
        rows.append(
            f"| {sanitize_md(decision['verdict_label'])} | {title}<br><small>cel: {sanitize_md(record['model'])}</small> "
            f"| {record['price_jpy']:,} JPY | {money(record.get('landed_cost_pln')).lstrip('+')} "
            f"| {money(record.get('est_margin_pln'))} / {money(record.get('downside_margin_pln'))} "
            f"| {f'{limit:,} JPY' if limit else '—'} | {reasons} | [Oferta]({record['links']['primary_url']}) |"
        )
    return rows


def low_watchlist_lines(mercari: Dict[str, Any]) -> List[str]:
    if not mercari.get("running_low"):
        return []
    return [
        f"- **Lista obserwowanych się kończy:** dostępnych jest {mercari['available']} z {mercari['records']} ofert Mercari. "
        "Skaner nie szuka nowych ofert – trzeba je dodać ręcznie."
    ]


def health_lines(feed: Dict[str, Any]) -> List[str]:
    meta = feed["meta"]
    counts = meta["counts"]
    mercari = meta["source_health"]["mercari"]
    yahoo = meta["source_health"]["yahoo"]
    profile = "potwierdzony" if meta["selling_profile"].get("confirmed") else "niepotwierdzony (założenia domyślne)"
    return [
        f"- {SCAN_FREQUENCY_NOTE} Przed zakupem sprawdź ofertę ponownie.",
        *low_watchlist_lines(mercari),
        f"- Sprawdzone oferty: {counts['observed']} · widoczne: {counts['visible']} · odrzucone: {counts['rejected']}",
        f"- Mercari: {mercari['observed']} z {mercari['records']} sprawdzonych, {mercari['available']} dostępnych, "
        f"{mercari['fetch_errors']} błędów; ostatnia obserwacja {mercari['last_observed_at'] or 'brak'}",
        f"- Yahoo: {yahoo['records']} rekordów, {yahoo['available']} trwających, ostatnia obserwacja {yahoo['last_observed_at'] or 'brak'}",
        f"- Profil sprzedaży: {profile}",
        f"- Odrzucone dostępne oferty Mercari (inny produkt, cena ponad limit, uszkodzenia): {len(feed['rejected'])}",
    ]


def render_latest_report(feed: Dict[str, Any]) -> str:
    meta = feed["meta"]
    rates = meta["exchange_rates"]
    lines = [
        "# Japan Deal Watcher – aktualne okazje",
        "",
        f"Wygenerowano {meta['generated_at']} · 100 JPY ≈ {rates['rate_jpy'] * 100:.2f} zł "
        f"({'kurs NBP' if rates['is_live'] else 'kurs zapasowy'}) · [aplikacja]({APP_URL}) · [model decyzji](../guide/decision-model.md)",
        "",
        "## Do sprawdzenia lub zakupu (maks. 5)",
        "",
    ]
    rows = shortlist_rows(feed)
    if rows:
        lines += [
            "| Werdykt | Oferta | Cena | Koszt w PL | Wkład bazowy / pesymistyczny | Limit | Powody | Link |",
            "|---|---|---:|---:|---:|---:|---|---|",
            *rows,
        ]
    else:
        lines.append("Brak ofert, które przechodzą bramki tożsamości, dostępności i ceny. To normalny wynik, gdy nic się nie kwalifikuje.")
    lines += ["", "Wkład = zysk po kosztach sprzedaży, zwrotach i wycenie Twojego czasu. Bez potwierdzonych sprzedaży w PL żadna oferta nie dostaje werdyktu zakupu.", "", "## Stan danych", "", *health_lines(feed), ""]
    return "\n".join(lines)
