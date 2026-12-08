#!/usr/bin/env python3
"""Build and optionally upload an SDK vendor counts tab.

Counts distinct apps per mapped AppGoblin vendor domain and per unmapped
framework/bundle artifact, using the latest non-null SDK payload per app.
Rows are ranked by app count descending.
"""
import csv
import glob
import json
import os
import re
import subprocess
import sys
from collections import defaultdict

SPREADSHEET_ID = "1-oP-mUqIcGBz6riqd_fdrD9nwI54tveHpkfzWZk4B84"
TAB = "SDK Vendor Counts"
CLI = "/opt/hatch/bin/hatch_gws_cli"

BOT = "Bot & Application Protection"
ACCOUNT = "Account & Commerce Fraud"
DEVICE = "Device & Behavioral Intelligence"
IDENTITY = "Identity Verification & KYC"
PAYMENT = "Payment Risk & Security"
MARKETING = "Marketing & Advertising Fraud"
IDENTITY_RESOLUTION = "Identity Resolution"

ARTIFACT_CATEGORY_PATTERNS = [
    (BOT, re.compile(r"perimeterx|^HUMAN\.framework$|datadome|arkose|akamai(bap|bmp)|wafmobilesdk|kasada|netacea|imperva|radware|distil|recaptcha(?!interop)|hcaptcha|castlesdk|castle_flutter|^Castle\.framework$|devicecheck|appattest", re.I)),
    (ACCOUNT, re.compile(r"^Sift|riskified|fortersdk|^FTR(Auth|Common|3DS)|signifyd|^CSBehavior\.framework$|sardine|bpkount|kountdatacollector|^Kount\.", re.I)),
    (DEVICE, re.compile(r"fingerprintpro|fingerprintjs|fingerprintffi|TMXProfiling|RLTMXProfiling|^DeviceRisk\.|radarsdkfraud|incognia|seon|fraudforce", re.I)),
    (IDENTITY, re.compile(r"socuredocv|persona2|^(AW)?Onfido\.framework$|jumio|veriff|au10tix|stripeidentity|yotisdk|yotidocument|yotiface|fourthline|daon(document|face)", re.I)),
    (IDENTITY_RESOLUTION, re.compile(r"^UID2(\.framework|GMAPlugin\.framework)$", re.I)),
    (PAYMENT, re.compile(r"ppriskmagnes|braintreedatacollector|dyscanfraud", re.I)),
    (MARKETING, re.compile(r"cheq", re.I)),
]

VENDOR_CATEGORY_PATTERNS = [
    (BOT, re.compile(r"datadome|humansecurity|perimeterx|kasada|arkose|cloudflare\.com", re.I)),
    (ACCOUNT, re.compile(r"forter\.com|sift\.com|riskified\.com|signifyd\.com|clearsale\.com\.br", re.I)),
    (DEVICE, re.compile(r"lexisnexis\.com|fingerprint\.com|incognia\.com", re.I)),
    (IDENTITY, re.compile(r"veriff\.com|onfido\.com|jumio\.com", re.I)),
    (IDENTITY_RESOLUTION, re.compile(r"lotame\.com|id5\.io", re.I)),
    (MARKETING, re.compile(r"cheq\.ai|cheq\.com", re.I)),
]


def file_date(path):
    m = re.search(r"(\d{4}-\d{2}-\d{2})", os.path.basename(path))
    return m.group(1) if m else ""


def load_latest_sdks():
    latest = {}
    for path in sorted(glob.glob("top*-raw.json"), key=lambda p: (file_date(p), p)):
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        for app_id, entry in data.items():
            if entry.get("sdks") is not None:
                latest[str(app_id)] = entry["sdks"]
    return latest


def collect_artifacts(value, out):
    if isinstance(value, dict):
        for key, child in value.items():
            if isinstance(key, str) and (key.endswith(".framework") or key.endswith(".bundle")):
                out.add(key)
            collect_artifacts(child, out)
    elif isinstance(value, list):
        for child in value:
            collect_artifacts(child, out)
    elif isinstance(value, str) and (value.endswith(".framework") or value.endswith(".bundle")):
        out.add(value)


def artifact_category(name):
    for category, pattern in ARTIFACT_CATEGORY_PATTERNS:
        if pattern.search(name):
            return category
    return "Unknown"


def vendor_category(vendor, appgoblin_categories):
    for category, pattern in VENDOR_CATEGORY_PATTERNS:
        if pattern.search(vendor):
            return category
    if appgoblin_categories:
        return "; ".join(sorted(appgoblin_categories))
    return "Unknown"


KNOWN_UNMAPPED_VENDORS = [
    ("Incognia", DEVICE, re.compile(r"incognia", re.I), None),
    ("Sift", ACCOUNT, re.compile(r"^Sift", re.I), None),
    ("PerimeterX / HUMAN", BOT, re.compile(r"perimeterx|^HUMAN\.framework$", re.I), None),
    ("DataDome", BOT, re.compile(r"datadome", re.I), None),
    ("Arkose", BOT, re.compile(r"arkose", re.I), None),
    ("Akamai Bot Protection", BOT, re.compile(r"akamai(bap|bmp)", re.I), None),
    ("AWS WAF Mobile", BOT, re.compile(r"wafmobilesdk", re.I), None),
    ("Riskified", ACCOUNT, re.compile(r"riskified", re.I), None),
    ("Signifyd", ACCOUNT, re.compile(r"signifyd", re.I), None),
    ("FingerprintPro", DEVICE, re.compile(r"fingerprintpro", re.I), None),
    ("LexisNexis ThreatMetrix", DEVICE, re.compile(r"TMXProfiling|RLTMXProfiling", re.I), None),
    ("DeviceRisk", DEVICE, re.compile(r"^DeviceRisk\.", re.I), None),
    ("Radar", DEVICE, re.compile(r"radarsdkfraud", re.I), None),
    ("Socure DocV", IDENTITY, re.compile(r"socuredocv", re.I), None),
    ("Persona", IDENTITY, re.compile(r"persona2", re.I), None),
    ("PayPal Magnes", PAYMENT, re.compile(r"ppriskmagnes", re.I), None),
    ("Braintree DataCollector", PAYMENT, re.compile(r"braintreedatacollector", re.I), None),
    ("Dyneti", PAYMENT, re.compile(r"dyscanfraud", re.I), None),
    ("CHEQ", MARKETING, re.compile(r"cheq", re.I), None),
    ("ClearSale", ACCOUNT, re.compile(r"^CSBehavior\.framework$", re.I), re.compile(r"clearsale\.com\.br|clearsaleapikey", re.I)),
    ("reCAPTCHA", BOT, re.compile(r"recaptcha(?!interop)", re.I), None),
    ("hCaptcha", BOT, re.compile(r"hcaptcha", re.I), None),
    ("Castle", BOT, re.compile(r"castlesdk|castle_flutter|^Castle\.framework$", re.I), None),
    ("Distil", BOT, re.compile(r"distil", re.I), None),
    ("Apple DeviceCheck/App Attest", BOT, re.compile(r"devicecheck|appattest", re.I), None),
    ("SEON", DEVICE, re.compile(r"seon", re.I), None),
    ("FingerprintJS", DEVICE, re.compile(r"fingerprintjs|fingerprintffi", re.I), None),
    ("Sardine", ACCOUNT, re.compile(r"sardine", re.I), None),
    ("Onfido", IDENTITY, re.compile(r"^(AW)?Onfido\.framework$", re.I), None),
    ("Jumio", IDENTITY, re.compile(r"jumio", re.I), None),
    ("UID2", IDENTITY_RESOLUTION, re.compile(r"^UID2(\.framework|GMAPlugin\.framework)$", re.I), None),
    ("TransUnion FraudForce/Device Risk", DEVICE, re.compile(r"fraudforce", re.I), None),
    ("Kount", ACCOUNT, re.compile(r"bpkount|kountdatacollector|^Kount\.", re.I), None),
    ("AU10TIX", IDENTITY, re.compile(r"au10tix", re.I), None),
    ("Stripe Identity", IDENTITY, re.compile(r"stripeidentity", re.I), re.compile(r"stripeidentity", re.I)),
    ("Yoti", IDENTITY, re.compile(r"yotisdk|yotidocument|yotiface", re.I), None),
    ("Fourthline", IDENTITY, re.compile(r"fourthline", re.I), None),
    ("Daon (Document/Face)", IDENTITY, re.compile(r"daon(document|face)", re.I), None),
]


def collect_strings(value, out):
    if isinstance(value, dict):
        for key, child in value.items():
            if isinstance(key, str):
                out.append(key)
            collect_strings(child, out)
    elif isinstance(value, list):
        for child in value:
            collect_strings(child, out)
    elif isinstance(value, str):
        out.append(value)


def build_rows():
    latest = load_latest_sdks()
    mapped_apps = defaultdict(set)
    mapped_categories = defaultdict(set)
    mapped_artifacts = set()
    unmapped_apps = defaultdict(set)
    known_apps = {name: set() for name, _, _, _ in KNOWN_UNMAPPED_VENDORS}

    for app_id, sdks in latest.items():
        for category, vendor_map in (sdks.get("company_categories") or {}).items():
            if not isinstance(vendor_map, dict):
                continue
            for vendor in vendor_map.keys():
                mapped_apps[vendor].add(app_id)
                if category:
                    mapped_categories[vendor].add(category)
        collect_artifacts(sdks.get("company_categories") or {}, mapped_artifacts)

        artifacts = set()
        collect_artifacts(sdks.get("unmapped_sdks") or {}, artifacts)
        strings = []
        collect_strings(sdks, strings)
        for name, _, pattern, string_pattern in KNOWN_UNMAPPED_VENDORS:
            if any(pattern.search(a) for a in artifacts) or (string_pattern and any(string_pattern.search(s) for s in strings)):
                known_apps[name].add(app_id)
        for artifact in artifacts:
            if not artifact.endswith(".framework"):
                continue
            if artifact in mapped_artifacts:
                continue
            if any(pattern.search(artifact) for _, _, pattern, _ in KNOWN_UNMAPPED_VENDORS):
                continue
            unmapped_apps[artifact].add(app_id)

    rows = []
    for vendor, apps in mapped_apps.items():
        rows.append({
            "Vendor / SDK": vendor,
            "Apps": len(apps),
            "Mapped": "Yes",
            "Category": vendor_category(vendor, mapped_categories[vendor]),
        })
    for name, category, _, _ in KNOWN_UNMAPPED_VENDORS:
        apps = known_apps[name]
        if apps:
            rows.append({
                "Vendor / SDK": name,
                "Apps": len(apps),
                "Mapped": "No",
                "Category": category,
            })
    for artifact, apps in unmapped_apps.items():
        rows.append({
            "Vendor / SDK": artifact,
            "Apps": len(apps),
            "Mapped": "No",
            "Category": artifact_category(artifact),
        })

    rows.sort(key=lambda r: (-r["Apps"], r["Vendor / SDK"].lower()))
    for i, row in enumerate(rows, start=1):
        row["Rank"] = i
    return rows, len(latest), len(mapped_apps), len(unmapped_apps) + sum(1 for apps in known_apps.values() if apps)


def run_cli(args, timeout=120):
    proc = subprocess.run([CLI] + args, capture_output=True, text=True, timeout=timeout)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or proc.stdout.strip())
    return proc.stdout


def upload(rows):
    header = ["Rank", "Vendor / SDK", "Apps", "Mapped", "Category"]
    values = [header] + [[r["Rank"], r["Vendor / SDK"], r["Apps"], r["Mapped"], r["Category"]] for r in rows]

    meta = json.loads(run_cli(["sheets", "spreadsheets", "get", "--params", json.dumps({"spreadsheetId": SPREADSHEET_ID, "fields": "sheets(properties(title,sheetId,gridProperties))"})]))
    sheets = {s["properties"]["title"]: s["properties"] for s in meta["sheets"]}
    if TAB not in sheets:
        run_cli(["sheets", "spreadsheets", "batchUpdate", "--params", json.dumps({"spreadsheetId": SPREADSHEET_ID}), "--json", json.dumps({"requests": [{"addSheet": {"properties": {"title": TAB, "gridProperties": {"rowCount": len(values) + 10, "columnCount": len(header)}}}}]})])
        meta = json.loads(run_cli(["sheets", "spreadsheets", "get", "--params", json.dumps({"spreadsheetId": SPREADSHEET_ID, "fields": "sheets(properties(title,sheetId,gridProperties))"})]))
        sheets = {s["properties"]["title"]: s["properties"] for s in meta["sheets"]}

    props = sheets[TAB]
    grid = props["gridProperties"]
    if grid["rowCount"] < len(values) or grid["columnCount"] < len(header):
        run_cli(["sheets", "spreadsheets", "batchUpdate", "--params", json.dumps({"spreadsheetId": SPREADSHEET_ID}), "--json", json.dumps({"requests": [{"updateSheetProperties": {"properties": {"sheetId": props["sheetId"], "gridProperties": {"rowCount": max(grid["rowCount"], len(values) + 10), "columnCount": max(grid["columnCount"], len(header))}}, "fields": "gridProperties"}}]})])

    run_cli(["sheets", "spreadsheets", "values", "clear", "--params", json.dumps({"spreadsheetId": SPREADSHEET_ID, "range": f"{TAB}!A1:E{grid['rowCount']}"})])
    chunk = 1000
    for start in range(0, len(values), chunk):
        batch = values[start:start + chunk]
        rng = f"{TAB}!A{start + 1}:E{start + len(batch)}"
        run_cli(["sheets", "spreadsheets", "values", "update", "--params", json.dumps({"spreadsheetId": SPREADSHEET_ID, "range": rng, "valueInputOption": "RAW"}), "--json", json.dumps({"values": batch})])
        print(f"uploaded {start + len(batch)}/{len(values)}", flush=True)


def main():
    rows, apps_with_sdks, mapped_count, unmapped_count = build_rows()
    out = "sdk-vendor-counts-2026-12-04.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["Rank", "Vendor / SDK", "Apps", "Mapped", "Category"])
        writer.writeheader()
        writer.writerows(rows)
    print(f"apps_with_sdks={apps_with_sdks} mapped_vendors={mapped_count} unmapped_artifacts={unmapped_count} rows={len(rows)} -> {out}")
    for row in rows[:20]:
        print(row)
    if "--upload" in sys.argv:
        upload(rows)


if __name__ == "__main__":
    main()
