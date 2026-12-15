#!/usr/bin/env python3
"""Runs one scan: observe tracked listings, decide, and publish the feed and report."""

import os
import sys
from datetime import datetime, timezone
from pathlib import Path

_REPO_DIR = Path(__file__).resolve().parent
_VENV_DIR = _REPO_DIR / ".venv"
_VENV_PYTHON = _VENV_DIR / "bin" / "python"
if _VENV_PYTHON.exists() and Path(sys.prefix).resolve() != _VENV_DIR.resolve():
    os.execv(str(_VENV_PYTHON), [str(_VENV_PYTHON)] + sys.argv)

from watcher.config import (
    COMPARABLES_FILE,
    CURRENT_DEALS_FILE,
    DOCS_DATA_FILE,
    LATEST_REPORT_FILE,
    WATCHLIST_FILE,
    YAHOO_DEALS_FILE,
)
from watcher.consolidation import ConsolidationTracker
from watcher.currency import get_live_rates
from watcher.decision import observation_from_yahoo
from watcher.fetcher import DealFetcher
from watcher.finished_auctions_tracker import FinishedAuctionsTracker
from watcher.history_tracker import HistoryTracker
from watcher.report import render_latest_report
from watcher.resale_ledger import ResaleLedger
from watcher.storage import atomic_write_json, atomic_write_text, read_json_safe
from watcher.webapp_exporter import WebappExporter


def load_rates(settings):
    rate_jpy, rate_eur, is_live_jpy, is_live_eur = get_live_rates()
    if not is_live_jpy:
        rate_jpy = settings.get("currency_rate_jpy_pln", 0.024832)
    if not is_live_eur:
        rate_eur = settings.get("currency_rate_eur_pln", 4.35)
    return rate_jpy, rate_eur, is_live_jpy and is_live_eur


def storage_timeline(settings):
    tracker = ConsolidationTracker(
        start_date=settings.get("consolidation_start_date", "2026-11-07"),
        storage_limit_days=settings.get("free_storage_days", 60),
    )
    status = tracker.get_timeline_status()
    return {key: status[key] for key in ("days_remaining", "deadline", "start_date")}


def main():
    watchlist = read_json_safe(WATCHLIST_FILE, default=None, quarantine_corrupt=False)
    if not isinstance(watchlist, dict):
        print(f"Error: watchlist missing or invalid at {WATCHLIST_FILE}")
        sys.exit(1)
    settings = watchlist.get("settings", {})
    now = datetime.now(timezone.utc)

    rate_jpy, rate_eur, is_live = load_rates(settings)
    print(f"Exchange rates: 100 JPY = {rate_jpy * 100:.2f} PLN, 1 EUR = {rate_eur:.4f} PLN ({'live' if is_live else 'fallback'})")

    mercari_observations = DealFetcher().scan_watchlist(watchlist)
    atomic_write_json(CURRENT_DEALS_FILE, mercari_observations)

    yahoo_records = read_json_safe(YAHOO_DEALS_FILE, default=list)
    comparables = read_json_safe(COMPARABLES_FILE, default=list)

    HistoryTracker().record_scan(mercari_observations, rate_jpy=rate_jpy, rate_eur=rate_eur)

    finished = FinishedAuctionsTracker()
    finished.harvest([observation_from_yahoo(record, now) for record in yahoo_records], now)

    result = WebappExporter(
        rate_jpy=rate_jpy,
        rate_eur=rate_eur,
        is_live_rate=is_live,
        timeline_status=storage_timeline(settings),
        mercari_observations=mercari_observations,
        yahoo_records=yahoo_records,
        finished_tracker=finished,
        settings=settings,
        comparables=comparables,
        now=now,
    ).export(DOCS_DATA_FILE)
    atomic_write_text(LATEST_REPORT_FILE, render_latest_report(result["feed"]))

    print(
        f"Feed: {result['observed']} observed, {result['visible']} visible, "
        f"{result['rejected']} rejected, {result['shortlist']} on the shortlist"
    )

    ledger = ResaleLedger().get_metrics()
    if ledger["total_items"] > 0:
        print(f"Resale ledger: {ledger['total_items']} items, capital at risk {ledger['capital_at_risk_pln']:.2f} PLN")


if __name__ == "__main__":
    main()
