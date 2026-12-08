#!/usr/bin/env python3
"""Scan today's chart XLSX in sheet order and collect the next 500 App IDs
not already in the AppGoblin store, retry apps first.

Usage: scan_enrich.py <chart.xlsx> <date YYYY-MM-DD>
Writes enrich-batch-<n>-<date>.json (batches of 100) in this directory.
Prints a summary incl. where the scan stopped.
"""
import json
import os
import sys

import openpyxl

HERE = os.path.dirname(os.path.abspath(__file__))
STORE = os.path.join(HERE, "appgoblin-enrichment.json")
RETRY = []  # Dec 3: Dec 2 run completed all 324 collected apps; only errors were 9 permanent 404s, no 429 partials to retry
NEVER = {"6833870891"}  # permanent 404 on app endpoint
TARGET = 500
BATCH = 100

SHEET_ORDER = [
    "Top Free Apps", "Top Free Games", "Books", "Business", "Developer Tools",
    "Education", "Entertainment", "Finance", "Food & Drink", "Graphics & Design",
    "Health & Fitness", "Lifestyle", "Magazines & Newspapers", "Medical", "Music",
    "Navigation", "News", "Photo & Video", "Productivity", "Reference", "Shopping",
    "Social Networking", "Sports", "Travel", "Utilities", "Weather",
    "Games - Action", "Games - Adventure", "Games - Board", "Games - Card",
    "Games - Casino", "Games - Casual", "Games - Family", "Games - Music",
    "Games - Puzzle", "Games - Racing", "Games - Roleplaying", "Games - Simulation",
    "Games - Sports", "Games - Strategy", "Games - Trivia", "Games - Word",
]


def sheet_type(name):
    if name == "Top Free Apps":
        return "Apps"
    if name == "Top Free Games":
        return "Games"
    return name


def main():
    xlsx, date = sys.argv[1], sys.argv[2]
    store = json.load(open(STORE))
    in_store = set(store.keys())
    print(f"store size: {len(in_store)}")

    wb = openpyxl.load_workbook(xlsx, read_only=True, data_only=True)
    # index every chart row by app_id: first occurrence in sheet order
    chart = {}
    for sheet in SHEET_ORDER:
        ws = wb[sheet]
        rows = ws.iter_rows(values_only=True)
        header = next(rows)
        idx = {name: i for i, name in enumerate(header)}
        for r in rows:
            app_id = str(r[idx["App ID"]])
            if app_id in chart:
                continue
            chart[app_id] = {
                "rank": r[idx["Rank"]],
                "type": sheet_type(sheet),
                "app_id": app_id,
                "app": r[idx["App"]],
                "developer": r[idx["Developer"]],
                "seller": r[idx["Seller"]],
                "category": r[idx["Category"]],
                "avg_rating": r[idx["Avg Rating"]],
                "rating_count": r[idx["Rating Count"]],
                "_sheet": sheet,
            }
    print(f"chart unique apps: {len(chart)}")

    collected = []
    seen = set()

    def add(entry, why):
        if entry["app_id"] in seen or entry["app_id"] in NEVER:
            return False
        seen.add(entry["app_id"])
        collected.append(entry)
        return True

    # retry apps first (from their current chart row if present)
    missing_retry = []
    for aid in RETRY:
        e = chart.get(aid)
        if e is None:
            missing_retry.append(aid)
            continue
        add({k: v for k, v in e.items() if not k.startswith("_")}, "retry")
    if missing_retry:
        print(f"WARNING retry apps not in today's chart: {missing_retry}")

    stop_at = None
    for sheet in SHEET_ORDER:
        if len(collected) >= TARGET:
            break
        ws = wb[sheet]
        rows = ws.iter_rows(values_only=True)
        header = next(rows)
        idx = {name: i for i, name in enumerate(header)}
        for r in rows:
            if len(collected) >= TARGET:
                stop_at = (sheet, r[idx["Rank"]])
                break
            app_id = str(r[idx["App ID"]])
            if app_id in in_store or app_id in seen or app_id in NEVER:
                continue
            add({
                "rank": r[idx["Rank"]],
                "type": sheet_type(sheet),
                "app_id": app_id,
                "app": r[idx["App"]],
                "developer": r[idx["Developer"]],
                "seller": r[idx["Seller"]],
                "category": r[idx["Category"]],
                "avg_rating": r[idx["Avg Rating"]],
                "rating_count": r[idx["Rating Count"]],
            }, "scan")
        else:
            continue
        break

    print(f"collected: {len(collected)} (incl. {len(RETRY) - len(missing_retry)} retry apps)")
    print(f"scan stopped at: {stop_at}")
    from collections import Counter
    print("by type:", dict(Counter(c["type"] for c in collected)))
    print("first:", collected[0]["app"], collected[0]["app_id"], collected[0]["type"], collected[0]["rank"])
    print("last:", collected[-1]["app"], collected[-1]["app_id"], collected[-1]["type"], collected[-1]["rank"])

    for i in range(0, len(collected), BATCH):
        n = i // BATCH + 1
        path = os.path.join(HERE, f"enrich-batch-{n}-{date}.json")
        json.dump(collected[i:i + BATCH], open(path, "w"), indent=1)
        print(f"wrote {path} ({len(collected[i:i+BATCH])} apps)")


if __name__ == "__main__":
    main()
