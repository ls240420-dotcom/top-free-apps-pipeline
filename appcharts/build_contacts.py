#!/usr/bin/env python3
"""Regenerate contacts-enriched-YYYY-MM-DD.csv from app-intelligence/data.json.

One row per buyer-app pair (data.json buyers dict), with the app's identity
fields from the data.json apps list. Emails come from data.json itself
(buyer "em"/"emf", merged from the BlitzAPI full run by build_data.py) —
never re-joined from the BlitzAPI CSV here, so the Sheet and the app cannot
drift apart.

Columns: App ID, App, Developer, Seller, Category, Tier, Buyer Name, Title,
LinkedIn URL, Sources, Email, Email Note, Enriched Date (the date the email
was found, from data.json buyer "emd"; blank when there is no email —
mirrors the AppGoblin rule of stamping only successful enrichments).

Usage: python3 build_contacts.py [--date YYYY-MM-DD] [--order-from PREV.csv]
  (default date: today, ET). --order-from keeps the row order of a previous
  contacts CSV (same (App ID, Buyer Name) keys) so regenerations don't
  reshuffle the Sheet tab; rows not in it go at the end.
"""
import argparse
import csv
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
DATA_JSON = HERE / "app-intelligence/data.json"

COLUMNS = ["App ID", "App", "Developer", "Seller", "Category", "Tier",
           "Buyer Name", "Title", "LinkedIn URL", "Sources",
           "Email", "Email Note", "Enriched Date"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=None)
    ap.add_argument("--order-from", default=None)
    args = ap.parse_args()
    date = args.date or datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")

    data = json.load(open(DATA_JSON))
    apps = {str(a["id"]): a for a in data["apps"]}
    buyers = data["buyers"]

    rows = []
    missing_app = []
    for app_id, entry in buyers.items():
        a = apps.get(str(app_id))
        if not a:
            missing_app.append(app_id)
            continue
        for b in entry.get("buyers", []):
            rows.append({
                "App ID": int(app_id),
                "App": a["n"],
                "Developer": a["d"],
                "Seller": a["s"],
                "Category": a["c"],
                "Tier": entry.get("tier") or "",
                "Buyer Name": b["n"],
                "Title": b["t"],
                "LinkedIn URL": b.get("li", ""),
                "Sources": "; ".join(b.get("src", [])),
                "Email": b.get("em", ""),
                "Email Note": b.get("emf", ""),
                "Enriched Date": b.get("emd", "") if b.get("em") else "",
            })
    if missing_app:
        print(f"WARNING: {len(missing_app)} buyer apps not in enriched list: "
              f"{missing_app}")

    if args.order_from:
        prev = list(csv.DictReader(open(args.order_from)))
        order = {(r["App ID"], r["Buyer Name"]): i for i, r in enumerate(prev)}
        rows.sort(key=lambda r: order.get(
            (str(r["App ID"]), r["Buyer Name"]), len(order)))

    out = HERE / f"contacts-enriched-{date}.csv"
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    found = sum(1 for r in rows if r["Email"])
    flagged = sum(1 for r in rows if r["Email Note"])
    print(f"wrote {out} — {len(rows)} rows, {found} with email, "
          f"{flagged} flagged")


if __name__ == "__main__":
    main()
