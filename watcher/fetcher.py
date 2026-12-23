"""Fetcher module to verify Mercari Japan listings and calculate landed costs."""

import urllib.error
import urllib.parse
import urllib.request
import re
import json
import logging
from datetime import datetime, timezone

from .config import USER_AGENT, REQUEST_TIMEOUT
from .checks import (
    DEFECT_KEYWORDS,
    DENIED_DEFECT,
    UNTESTED_KEYWORDS,
    CLEAN_OPTICS_KEYWORDS,
    CONFIRMED_WORKING_KEYWORDS,
    POWER_ON_ONLY_KEYWORDS,
    POWER_FAILURE,
    UNFINISHED_CHECK,
    JUNK_SALE,
    find_affirmed_keyword,
    TRAP_KEYWORDS,
    is_camera_item
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)

try:
    import asyncio
    from mercapi import Mercapi
    _HAS_MERCAPI = True
except ImportError:
    _HAS_MERCAPI = False

def classify_condition(text, item_condition="", custom_note=""):
    """
    Analyzes item description, title, Mercari condition grade, and custom note:
    - 'broken': explicit defects (broken disk drive, cracked LCD, won't turn on, for parts only).
    - 'untested_opportunity': untested/not checked/no charger (high gain potential!).
    - 'confirmed_working': verified operational.
    - 'lens_clean': clean retro optics.
    """
    t = text or ""
    n = custom_note or ""
    c = item_condition or ""
    combined = (t + " " + n + " " + c).lower()

    cleaned = combined
    cleaned = cleaned.replace("ご購入後の故障", "")
    cleaned = cleaned.replace("購入後の故障", "")
    cleaned = cleaned.replace("早期の故障", "")
    cleaned = cleaned.replace("故障の可能性", "未確認")
    cleaned = cleaned.replace("故障している可能性", "未確認")

    cleaned = cleaned.replace("カビなし", "カビ無し")
    cleaned = cleaned.replace("クモリなし", "クモリ無し")
    cleaned = cleaned.replace("傷なし", "傷無し")
    cleaned = cleaned.replace("電池液漏れ無", "液漏れなし")
    cleaned = cleaned.replace("液漏れ無", "液漏れなし")
    cleaned = cleaned.replace("異常無", "異常なし")

    cleaned = DENIED_DEFECT.sub(" ", cleaned)

    for trap in TRAP_KEYWORDS:
        if trap in cleaned:
            return {
                "is_broken": True,
                "is_untested": False,
                "is_working": False,
                "condition_type": "broken",
                "condition_badge": "❌ Pułapka Oferty (Tylko Pudełko)",
                "matched_flag": trap
            }

    pc35_check = re.sub(r'bez\s+[^.\n]*?pc35af[- ]?m?', '', cleaned, flags=re.IGNORECASE)
    if any(unwanted in pc35_check for unwanted in ["pc35af-m", "pc35afm", "pc35af m"]):
        return {
            "is_broken": True,
            "is_untested": False,
            "is_working": False,
            "condition_type": "broken",
            "condition_badge": "❌ Wykluczone: Model PC35AF-M (wymagany manualny PC35AF)",
            "matched_flag": "pc35af-m"
        }

    is_explicit_untested = any(w in cleaned for w in [
        "動作未確認", "未確認", "充電器がない為動作未確認", "手元に電源コードやケーブル類がないため", "コードがないため", "確認していません"
    ])

    broken_keywords = sorted(list(DEFECT_KEYWORDS), key=len, reverse=True)
    if not is_explicit_untested:
        broken_keywords.append("部品取り")

    negations = ["なし", "ありません", "ないです", "確認済み", "無", "無し", "見られません", "ございません"]
    for kw in broken_keywords:
        if kw in cleaned:
            is_negated = any(kw + neg in cleaned or kw + "は" + neg in cleaned for neg in negations)
            if not is_negated:
                return {
                    "is_broken": True,
                    "is_untested": False,
                    "is_working": False,
                    "condition_type": "broken",
                    "condition_badge": "❌ Uszkodzony (Wykluczone)",
                    "matched_flag": kw
                }

    power_failure = POWER_FAILURE.search(cleaned)
    if power_failure:
        return {
            "is_broken": True,
            "is_untested": False,
            "is_working": False,
            "condition_type": "broken",
            "condition_badge": "❌ Uszkodzony (Wykluczone)",
            "matched_flag": power_failure.group(0)
        }

    unfinished_check = UNFINISHED_CHECK.search(cleaned)
    untested_flag = next(
        (kw for kw in sorted(UNTESTED_KEYWORDS, key=len, reverse=True) if kw in cleaned),
        unfinished_check.group(0) if unfinished_check else None,
    )
    if untested_flag:
        return {
            "is_broken": False,
            "is_untested": True,
            "is_working": False,
            "condition_type": "untested_opportunity",
            "condition_badge": "Działanie niesprawdzone przez sprzedawcę",
            "matched_flag": untested_flag
        }

    if JUNK_SALE.search(cleaned):
        return {
            "is_broken": False,
            "is_untested": True,
            "is_working": None,
            "condition_type": "unknown",
            "condition_badge": "⚠️ Sprzedawany jako ジャンク (bez gwarancji działania)",
            "matched_flag": "ジャンク"
        }

    for kw in CLEAN_OPTICS_KEYWORDS:
        if kw in combined:
            return {
                "is_broken": False,
                "is_untested": False,
                "is_working": True,
                "condition_type": "lens_clean",
                "condition_badge": "💎 Czysta Optyka",
                "matched_flag": kw
            }

    working_flag = find_affirmed_keyword(combined, CONFIRMED_WORKING_KEYWORDS)
    if working_flag:
        return {
            "is_broken": False,
            "is_untested": False,
            "is_working": True,
            "condition_type": "confirmed_working",
            "condition_badge": "✅ Sprawny (Potwierdzone)",
            "matched_flag": working_flag
        }

    power_on_flag = find_affirmed_keyword(cleaned, POWER_ON_ONLY_KEYWORDS)
    if power_on_flag:
        return {
            "is_broken": False,
            "is_untested": True,
            "is_working": None,
            "condition_type": "untested_opportunity",
            "condition_badge": "Potwierdzone tylko uruchomienie lub reset",
            "matched_flag": power_on_flag
        }

    if not (t.strip() or c.strip()):
        return {
            "is_broken": False,
            "is_untested": True,
            "is_working": None,
            "condition_type": "unknown",
            "condition_badge": "❓ Stan Nieznany (Brak Opisu)",
            "matched_flag": None
        }

    if any(kw in cleaned for kw in ["目立った傷や汚れなし", "未使用に近い", "新品、未使用", "やや傷や汚れあり"]):
        return {
            "is_broken": False,
            "is_untested": True,
            "is_working": None,
            "condition_type": "cosmetic_only",
            "condition_badge": "⚠️ Tylko Stan Wizualny (Brak Testu)",
            "matched_flag": "cosmetic_only"
        }

    return {
        "is_broken": False,
        "is_untested": True,
        "is_working": None,
        "condition_type": "unknown",
        "condition_badge": "❓ Stan Nieznany",
        "matched_flag": None
    }

AVAILABLE = "available"
SOLD = "sold"
TRADING = "trading"
REMOVED = "removed"
FETCH_ERROR = "fetch_error"
SEARCH_TARGET = "search_target"
UNKNOWN_STATUS = "unknown"

STATUS_LABELS = {
    AVAILABLE: "Dostępne",
    SOLD: "Zakończone / Sprzedane",
    TRADING: "W trakcie transakcji",
    REMOVED: "Zakończone / 404",
    FETCH_ERROR: "Błąd sprawdzenia",
    SEARCH_TARGET: "Cel wyszukiwania (brak oferty)",
    UNKNOWN_STATUS: "Status nieznany",
}

MERCARI_ID = re.compile(r"^m\d+$")


def utc_now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def is_not_found_error(error):
    status_code = getattr(getattr(error, "response", None), "status_code", None)
    return status_code == 404 or type(error).__name__ in {"NotFound", "ItemNotFound"}


def mercapi_availability(raw_status):
    status = str(raw_status).lower()
    if "on_sale" in status:
        return AVAILABLE
    if "trading" in status:
        return TRADING
    if "sold" in status:
        return SOLD
    return UNKNOWN_STATUS


class DealFetcher:
    def __init__(self, enable_mercapi=True, **_unused_rates):
        self.headers = {"User-Agent": USER_AGENT}
        self.enable_mercapi = enable_mercapi and _HAS_MERCAPI
        self.mercapi_client = Mercapi() if self.enable_mercapi else None
        self._loop = None

    def _get_loop(self):
        if self._loop is None or self._loop.is_closed():
            self._loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self._loop)
        return self._loop

    def observe_with_mercapi(self, item_id):
        try:
            item_data = self._get_loop().run_until_complete(self.mercapi_client.item(item_id))
        except Exception as error:
            if is_not_found_error(error):
                return {"availability": REMOVED}
            logging.info(f"Mercapi check for {item_id} failed ({type(error).__name__}); falling back to HTTP.")
            return None
        if item_data is None:
            return {"availability": REMOVED}
        return {
            "availability": mercapi_availability(item_data.status),
            "seller_title": item_data.name or None,
            "price_jpy": int(item_data.price) if item_data.price else None,
            "image_url": item_data.thumbnails[0] if item_data.thumbnails else None,
            "description": item_data.description or "",
            "item_condition": item_data.item_condition.name if item_data.item_condition and item_data.item_condition.name else "",
        }

    def observe_with_http(self, item_id):
        request = urllib.request.Request(f"https://jp.mercari.com/item/{item_id}", headers=self.headers)
        last_error = None
        for _attempt in range(2):
            try:
                with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
                    html = response.read().decode("utf-8")
                return parse_mercari_html(html)
            except urllib.error.HTTPError as error:
                if error.code == 404:
                    return {"availability": REMOVED}
                last_error = f"HTTP {error.code}"
            except Exception as error:
                last_error = type(error).__name__
        logging.warning(f"Could not observe {item_id}: {last_error}")
        return {"availability": FETCH_ERROR, "error": last_error}

    def fetch_item_info(self, item_id, target=None, category_id=None):
        target = target or {}
        checked_at = utc_now_iso()
        if not MERCARI_ID.match(str(item_id)):
            observation = {"availability": SEARCH_TARGET}
        else:
            observation = None
            if self.enable_mercapi and self.mercapi_client:
                observation = self.observe_with_mercapi(item_id)
            if observation is None:
                observation = self.observe_with_http(item_id)
        return build_observation(item_id, target, category_id, observation, checked_at)

    def scan_watchlist(self, watchlist_data):
        results = []
        for category in watchlist_data.get("categories", []):
            category_id = category.get("id")
            for item in category.get("tracked_items", []):
                item_id = item.get("id")
                logging.info(f"Scanning [{category.get('name')}] Item {item_id}...")
                observation = self.fetch_item_info(item_id, item, category_id=category_id)
                observation["category_name"] = category.get("name")
                observation["battery_type"] = item.get("battery_type", category.get("battery_type", "none"))
                results.append(observation)
        return results


def parse_mercari_html(html):
    price_match = re.search(r'product:price:amount"\s*content="(\d+)"', html)
    if not price_match:
        return {"availability": FETCH_ERROR, "error": "unrecognised page"}
    title_match = re.search(r"<title>(.*?)</title>", html)
    title = title_match.group(1).split(" - ")[0].strip() if title_match else ""
    image_match = re.search(r'<meta property=["\']og:image["\'] content=["\']([^"\']+)["\']', html)
    description_match = re.search(r'<meta property=["\']og:description["\'] content=["\']([^"\']+)["\']', html)
    is_sold = bool(
        re.search(r"<meta[^>]*robots[^>]*noindex", html, re.IGNORECASE)
        or "売り切れました" in html
        or "item-status:sold-out" in html
        or "item:status:sold-out" in html
    )
    return {
        "availability": SOLD if is_sold else AVAILABLE,
        "seller_title": title if title and title != "メルカリ" else None,
        "price_jpy": int(price_match.group(1)),
        "image_url": image_match.group(1) if image_match else None,
        "description": description_match.group(1) if description_match else "",
        "item_condition": "",
    }


def build_observation(item_id, target, category_id, observation, checked_at):
    availability = observation.get("availability", UNKNOWN_STATUS)
    was_observed = availability in {AVAILABLE, SOLD, TRADING, REMOVED}
    seller_title = observation.get("seller_title")
    description = observation.get("description", "")
    condition = classify_condition(
        f"{description} {seller_title or ''}",
        item_condition=observation.get("item_condition", ""),
    ) if seller_title or description else classify_condition("")
    return {
        "id": item_id,
        "source": "mercari",
        "category_id": category_id,
        "model": target.get("model", ""),
        "color": target.get("color", ""),
        "target_note": target.get("note", ""),
        "est_pl_value": target.get("est_pl_value"),
        "search_query_jp": target.get("search_query_jp", ""),
        "seller_title": seller_title,
        "description_snippet": description[:240].replace("\n", " ").strip(),
        "price_jpy": observation.get("price_jpy"),
        "image_url": observation.get("image_url"),
        "availability": availability,
        "status": STATUS_LABELS.get(availability, STATUS_LABELS[UNKNOWN_STATUS]),
        "fetch_error": observation.get("error"),
        "checked_at": checked_at,
        "observed_at": checked_at if was_observed else None,
        "condition_type": condition["condition_type"],
        "condition_badge": condition["condition_badge"],
        "condition_evidence": condition["matched_flag"],
        "is_broken": condition["is_broken"],
        "is_untested": condition["is_untested"],
        "is_working": condition["is_working"],
    }
