#!/usr/bin/env python3
"""Scan the newest daily chart XLSX for the next N apps not yet in the
AppGoblin store, retry-list apps first.

Usage: scan_next.py <chart.xlsx> <date YYYY-MM-DD> [N=500]
- Retry list: App IDs whose latest raw entry (top-enrich-batch-5-<yday>-raw.json
  or any top*-raw.json from yesterday) has an app_error or sdks_error from
  a 429, with list metadata taken from the matching enrich-batch-*-<yday>.json.
  They go first and count inside N.
- Then scans the chart XLSX from the top in sheet order, collecting App IDs
  not in appgoblin-enrichment.json and not already selected (an app charting
  in several sheets is collected once, at its first sheet).
- Writes enrich-batch-<n>-<date>.json, 100 apps each.
"""
import json
import os
import re
import sys
from datetime import date, timedelta

import openpyxl

HERE = os.path.dirname(os.path.abspath(__file__))
STORE = os.path.join(HERE, "appgoblin-enrichment.json")

SHEET_ORDER = [
    "Top Free Apps", "Top Free Games", "Books", "Business", "Developer Tools",
    "Education", "Entertainment", "Finance", "Food & Drink", "Graphics & Design",
    "Health & Fitness", "Lifestyle", "Magazines & Newspapers", "Medical",
    "Music", "Navigation", "News", "Photo & Video", "Productivity", "Reference",
    "Shopping", "Social Networking", "Sports", "Travel", "Utilities", "Weather",
    "Games - Action", "Games - Adventure", "Games - Board", "Games - Card",
    "Games - Casino", "Games - Casual", "Games - Family", "Games - Music",
    "Games - Puzzle", "Games - Racing", "Games - Roleplaying",
    "Games - Simulation", "Games - Sports", "Games - Strategy",
    "Games - Trivia", "Games - Word",
]


def sheet_type(sheet):
    if sheet == "Top Free Apps":
        return "Apps"
    if sheet == "Top Free Games":
        return "Games"
    return sheet


def is_rate_limit_error(err):
    """True only for an actual HTTP 429, not digits inside an App ID."""
    return bool(re.search(r'\bHTTP\s+429\b|"status_code"\s*:\s*429\b', err))


def main():
    chart_path, run_date = sys.argv[1], sys.argv[2]
    n_target = int(sys.argv[3]) if len(sys.argv) > 3 else 500
    store = json.load(open(STORE))
    in_store = set(store.keys())
    print(f"store has {len(in_store)} apps")

    # Retry list: yesterday's raw files with 429 errors.
    yday = (date.fromisoformat(run_date) - timedelta(days=1)).isoformat()
    retry_ids, retry_meta = [], {}
    for n in range(1, 6):
        raw_path = os.path.join(HERE, f"top-enrich-batch-{n}-{yday}-raw.json")
        list_path = os.path.join(HERE, f"enrich-batch-{n}-{yday}.json")
        if not os.path.exists(raw_path) or not os.path.exists(list_path):
            continue
        raw = json.load(open(raw_path))
        lst = {str(a["app_id"]): a for a in json.load(open(list_path))}
        for aid, entry in raw.items():
            err = " ".join(filter(None, [
                entry.get("app_error"), entry.get("sdks_error")]))
            # Retry any app whose latest raw entry 429'd, even if partial
            # data is already in the store (e.g. app OK, SDKs 429'd):
            # re-enriching refreshes it and the store merge keeps the
            # good data if the retry fails again.
            if is_rate_limit_error(err):
                retry_ids.append(aid)
                retry_meta[aid] = lst.get(aid)
    print(f"retry candidates (429, not in store): {len(retry_ids)}")
    selected, selected_ids = [], set()
    for aid in retry_ids:
        meta = retry_meta.get(aid)
        if meta is None:
            print(f"  WARN no list metadata for retry {aid}, skipping")
            continue
        selected.append(meta)
        selected_ids.add(str(aid))
    print(f"retry apps selected first: {len(selected)}")

    # Scan the chart from the top in sheet order.
    wb = openpyxl.load_workbook(chart_path, read_only=True, data_only=True)
    missing = [s for s in SHEET_ORDER if s not in wb.sheetnames]
    if missing:
        print(f"WARN sheets missing from chart: {missing}")
    scanned_sheets = []
    for sheet in SHEET_ORDER:
        if len(selected) >= n_target:
            break
        if sheet not in wb.sheetnames:
            continue
        ws = wb[sheet]
        rows = ws.iter_rows(values_only=True)
        header = next(rows)
        idx = {name: i for i, name in enumerate(header)}
        n_new = 0
        for row in rows:
            if len(selected) >= n_target:
                break
            aid = row[idx["App ID"]]
            if aid is None:
                continue
            aid = str(aid)
            if aid in in_store or aid in selected_ids:
                continue
            selected.append({
                "rank": row[idx["Rank"]],
                "type": sheet_type(sheet),
                "app_id": aid,
                "app": row[idx["App"]] or "",
                "developer": row[idx["Developer"]] or "",
                "seller": row[idx["Seller"]] or "",
                "category": row[idx["Category"]] or "",
                "avg_rating": row[idx["Avg Rating"]] if row[idx["Avg Rating"]] is not None else "",
                "rating_count": row[idx["Rating Count"]] if row[idx["Rating Count"]] is not None else "",
            })
            selected_ids.add(aid)
            n_new += 1
        scanned_sheets.append((sheet, n_new))
    wb.close()
    print(f"selected {len(selected)} apps (target {n_target})")
    for sheet, n_new in scanned_sheets:
        if n_new:
            print(f"  {sheet}: +{n_new}")

    for i in range(0, len(selected), 100):
        batch = selected[i:i + 100]
        out = os.path.join(HERE, f"enrich-batch-{i // 100 + 1}-{run_date}.json")
        json.dump(batch, open(out, "w"), indent=2)
        print(f"wrote {out}: {len(batch)} apps")


if __name__ == "__main__":
    main()
