"""Archive of Yahoo auctions that were observed live and later ended.

Only auctions with a real observation (``observed_at``) and a source end time are archived. The
stored price is the last bid that was observed, not a confirmed final price, and no profit is
attached: profit exists only for the owner's settled sales in the resale ledger.
"""

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from .config import FINISHED_AUCTIONS_FILE
from .storage import atomic_write_json, read_json_safe

def is_archivable(record: Dict[str, Any], now: datetime) -> bool:
    ended_at = record.get("ends_at")
    if not record.get("observed_at") or not ended_at:
        return False
    try:
        end = datetime.fromisoformat(str(ended_at).replace("Z", "+00:00"))
    except ValueError:
        return False
    return end <= now


def archive_entry(record: Dict[str, Any]) -> Dict[str, Any]:
    auction_id = str(record.get("auction_id") or record.get("id"))
    return {
        "id": auction_id,
        "auction_id": auction_id,
        "category_id": record.get("category_id", ""),
        "category_name": record.get("category_name", ""),
        "model": record.get("model", ""),
        "seller_title": record.get("seller_title"),
        "battery_type": record.get("battery_type", "none"),
        "last_observed_price_jpy": record.get("price_jpy"),
        "observed_at": record.get("observed_at"),
        "ended_at": record.get("ends_at"),
        "outcome": "ended_unconfirmed",
        "links": {
            "primary_url": f"https://zenmarket.jp/pl/auction.aspx?itemCode={auction_id}",
            "closed_search_url": (record.get("links") or {}).get("closed_search_url"),
        },
    }


def is_current_schema(entry: Any) -> bool:
    return isinstance(entry, dict) and entry.get("outcome") == "ended_unconfirmed" and bool(entry.get("observed_at"))


class FinishedAuctionsTracker:
    def __init__(self, filepath: Optional[Union[Path, str]] = None):
        self.filepath = Path(filepath or FINISHED_AUCTIONS_FILE)
        raw = read_json_safe(self.filepath, default=list)
        self._data: List[Dict[str, Any]] = [e for e in raw if is_current_schema(e)] if isinstance(raw, list) else []

    def save(self) -> None:
        atomic_write_json(self.filepath, self._data)

    def sync_to(self, target_filepath: Union[Path, str]) -> Path:
        target = Path(target_filepath)
        if target.resolve() != self.filepath.resolve():
            atomic_write_json(target, self.get_all())
        return target

    def harvest(self, records: List[Dict[str, Any]], now: Optional[datetime] = None) -> List[Dict[str, Any]]:
        moment = now or datetime.now(timezone.utc)
        known = {entry["id"] for entry in self._data}
        added = []
        for record in records:
            if not is_archivable(record, moment):
                continue
            entry = archive_entry(record)
            if entry["id"] in known:
                continue
            self._data.append(entry)
            known.add(entry["id"])
            added.append(entry)
        self.save()
        return added

    def get_all(self, limit: Optional[int] = None) -> List[Dict[str, Any]]:
        ordered = sorted(self._data, key=lambda entry: str(entry.get("ended_at", "")), reverse=True)
        return ordered[:limit] if limit else ordered

    def get_stats(self) -> Dict[str, Any]:
        return {"total_finished": len(self._data)}
