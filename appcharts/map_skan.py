#!/usr/bin/env python3
"""Map AppGoblin SKAdNetwork IDs to network names and companies, and add
the result to the top-100 enriched CSV.

Registry: skan-registry-2026-11-13.json (Unity partner list + Google 3p
list + IAB list). Adds three columns after "SKAdNetwork (n)":
"SKAdNetwork Companies (n)" (distinct companies), "SKAdNetwork
Unresolved (n)" (IDs no registry names), "SKAdNetwork Companies"
(the company list). The per-name "Networks" columns were dropped
2026-11-13: they differed from Companies on only 17 of 100 apps, never
by more than 2, so Companies alone carries the signal.

Usage: map_skan.py <top100.csv> <raw.json> [<raw.json> ...]
"""
import csv
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bot_sdklib import (
    extract_account_commerce_fraud_sdks,
    extract_bot_sdks,
    extract_device_behavioral_intelligence_sdks,
    extract_identity_verification_sdks,
    extract_identity_resolution_sdks,
    extract_liveramp_sdks,
    extract_marketing_advertising_fraud_sdks,
    extract_payment_risk_sdks,
)
from skanlib import resolve


def _file_date(path):
    """Date embedded in a raw filename, e.g. top-books-1-80-2026-11-13-raw.json."""
    m = re.search(r"(\d{4}-\d{2}-\d{2})", os.path.basename(path))
    return m.group(1) if m else ""


def main():
    csv_path = sys.argv[1]
    # Latest successful SDK payload per app wins. Process raw files in
    # filename-date order (not argv/glob order), and ignore sdks=None
    # entries so a 429 partial cannot erase SKAN/Bot SDK data from an
    # earlier successful payload.
    latest_sdks = {}
    for path in sorted(sys.argv[2:], key=lambda p: (_file_date(p), p)):
        for app_id, entry in json.load(open(path)).items():
            if entry.get("sdks") is not None:
                latest_sdks[str(app_id)] = entry["sdks"]
    rows = list(csv.DictReader(open(csv_path)))
    resolved_total = unresolved_total = bot_total = account_total = device_total = identity_total = payment_total = marketing_total = liveramp_total = identity_resolution_total = 0
    for r in rows:
        sdks = latest_sdks.get(r["App ID"]) or {}
        sk = sdks.get("skadnetwork") or []
        names, companies, unresolved = resolve(sk)
        r["SKAdNetwork Networks"] = "; ".join(names)
        r["SKAdNetwork Networks (n)"] = len(names)
        r["SKAdNetwork Companies"] = "; ".join(companies)
        r["SKAdNetwork Companies (n)"] = len(companies)
        r["SKAdNetwork Unresolved (n)"] = unresolved
        bot_sdks = extract_bot_sdks(sdks)
        r["Bot & Application Protection SDK"] = "; ".join(bot_sdks)
        account_sdks = extract_account_commerce_fraud_sdks(sdks)
        r["Account & Commerce Fraud SDK"] = "; ".join(account_sdks)
        device_sdks = extract_device_behavioral_intelligence_sdks(sdks)
        r["Device & Behavioral Intelligence SDK"] = "; ".join(device_sdks)
        identity_sdks = extract_identity_verification_sdks(sdks)
        r["Identity Verification & KYC SDK"] = "; ".join(identity_sdks)
        payment_sdks = extract_payment_risk_sdks(sdks)
        r["Payment Risk & Security SDK"] = "; ".join(payment_sdks)
        marketing_sdks = extract_marketing_advertising_fraud_sdks(sdks)
        r["Marketing & Advertising Fraud SDK"] = "; ".join(marketing_sdks)
        liveramp_sdks = extract_liveramp_sdks(sdks)
        r["LiveRamp SDK"] = "; ".join(liveramp_sdks)
        identity_resolution_sdks = extract_identity_resolution_sdks(sdks)
        r["Identity Resolution SDK"] = "; ".join(identity_resolution_sdks)
        resolved_total += len(names)
        unresolved_total += unresolved
        bot_total += 1 if bot_sdks else 0
        account_total += 1 if account_sdks else 0
        device_total += 1 if device_sdks else 0
        identity_total += 1 if identity_sdks else 0
        payment_total += 1 if payment_sdks else 0
        marketing_total += 1 if marketing_sdks else 0
        liveramp_total += 1 if liveramp_sdks else 0
        identity_resolution_total += 1 if identity_resolution_sdks else 0
    fields = list(rows[0].keys())
    dropped = ("SKAdNetwork Networks", "SKAdNetwork Networks (n)")
    for c in dropped + ("SKAdNetwork Companies", "SKAdNetwork Companies (n)", "SKAdNetwork Unresolved (n)", "Bot SDK", "Bot Defense SDK", "Bot & Application Protection SDK", "Fraud/Device SDK", "Device Intelligence SDK", "Fraud Decisioning SDK", "Account & Commerce Fraud SDK", "Device & Behavioral Intelligence SDK", "Identity Verification SDK", "Identity Verification & KYC SDK", "Payment Risk SDK", "Payment Risk & Security SDK", "Marketing & Advertising Fraud SDK", "LiveRamp SDK", "Identity Resolution SDK"):
        if c in fields:
            fields.remove(c)
    for r in rows:
        for c in dropped + ("Bot SDK", "Bot Defense SDK", "Fraud/Device SDK", "Device Intelligence SDK", "Fraud Decisioning SDK", "Identity Verification SDK", "Payment Risk SDK"):
            r.pop(c, None)
    if "SDK Categories" in fields:
        fields.insert(fields.index("SDK Categories") + 1, "Bot & Application Protection SDK")
    elif "SDK Vendors" in fields:
        fields.insert(fields.index("SDK Vendors") + 1, "Bot & Application Protection SDK")
    else:
        fields.insert(fields.index("SKAdNetwork (n)"), "Bot & Application Protection SDK")
    fields.insert(fields.index("Bot & Application Protection SDK") + 1, "Account & Commerce Fraud SDK")
    fields.insert(fields.index("Account & Commerce Fraud SDK") + 1, "Device & Behavioral Intelligence SDK")
    fields.insert(fields.index("Device & Behavioral Intelligence SDK") + 1, "Identity Verification & KYC SDK")
    fields.insert(fields.index("Identity Verification & KYC SDK") + 1, "Payment Risk & Security SDK")
    fields.insert(fields.index("Payment Risk & Security SDK") + 1, "Marketing & Advertising Fraud SDK")
    fields.insert(fields.index("Marketing & Advertising Fraud SDK") + 1, "LiveRamp SDK")
    fields.insert(fields.index("LiveRamp SDK") + 1, "Identity Resolution SDK")
    i = fields.index("SKAdNetwork (n)") + 1
    fields[i:i] = ["SKAdNetwork Companies (n)", "SKAdNetwork Unresolved (n)", "SKAdNetwork Companies"]
    with open(csv_path + ".tmp", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    os.replace(csv_path + ".tmp", csv_path)
    print(f"mapped {resolved_total} ID occurrences to names, {unresolved_total} unresolved, {bot_total} apps with Bot & Application Protection SDK, {account_total} apps with Account & Commerce Fraud SDK, {device_total} apps with Device & Behavioral Intelligence SDK, {identity_total} apps with Identity Verification & KYC SDK, {payment_total} apps with Payment Risk & Security SDK, {marketing_total} apps with Marketing & Advertising Fraud SDK, {liveramp_total} apps with LiveRamp SDK, {identity_resolution_total} apps with Identity Resolution SDK -> {csv_path}")


if __name__ == "__main__":
    main()
