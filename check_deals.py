#!/usr/bin/env python3
"""Audits the published feed against the decision contract; --strict exits 1 on any problem."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from watcher.checks import check_currency_health
from watcher.config import DOCS_DATA_FILE
from watcher.feed_audit import audit_feed
from watcher.storage import read_json_safe


def main():
    parser = argparse.ArgumentParser(description="Audit docs/data/deals.json")
    parser.add_argument("--strict", action="store_true", help="exit with code 1 if any check fails")
    parser.add_argument("--feed", type=Path, default=DOCS_DATA_FILE)
    args = parser.parse_args()

    feed = read_json_safe(args.feed, default=None, quarantine_corrupt=False)
    if not isinstance(feed, dict):
        print(f"FAIL: feed missing or not valid JSON: {args.feed}")
        sys.exit(1)

    problems = audit_feed(feed)
    rates = feed["meta"]["exchange_rates"]
    rates_ok, rates_message = check_currency_health(rates["rate_jpy"], rates["rate_eur"])
    if not rates_ok:
        problems.append(rates_message)

    counts = feed["meta"]["counts"]
    print(f"Feed {args.feed}: {counts['visible']} visible, {counts['rejected']} rejected, {counts['shortlist']} shortlisted")
    for problem in problems:
        print(f"FAIL: {problem}")
    if not problems:
        print("PASS: feed satisfies the decision contract")
    if problems and args.strict:
        sys.exit(1)


if __name__ == "__main__":
    main()
