#!/usr/bin/env python3
"""Rebuild app-intelligence/data.json from the latest daily run + buyer layer.

Inputs (all under ~/workspace/appcharts unless noted):
  - top1864-enriched-YYYY-MM-DD.csv  (merged AppGoblin enrichment)
  - goal hidden_files/US_Free_Charts_YYYY-MM-DD.xlsx (charts, same date)
  - hidden_files/US_Free_Charts_2026-11-13.xlsx (Nov 13 Top Free Apps rank->App ID,
    used to join the Nov 13 buyer CSV and the Nov 13 tier cross-ref)
  - top75-strict-buyers-2026-11-13.csv (92 strict buyers, ranks 1-75)
  - coinmaster-strict-buyers-2026-11-16.csv (45 buyers, app 6745761596)
  - prospeo-chime-titled-wide-2026-11-16.json + -p2, getprospect-chime-2026-11-16.json + -p2
    (Chime 13 buyers, app 836215269)
  - buyer-seeds/dave-seed-2026-11-16.json (Dave 4 buyers, app 1193801909)

Output: app-intelligence/data.json with the same schema as the Nov 15 build, plus:
  - per-app "bc" (buyer count) and "tier" ("A"/"B"/"C"/null)
  - top-level "buyers": {app_id: {"tier": ..., "buyers": [{n, t, li, src}]}}
  - top-level "prospecting": totals, tier counts, prospected_no_buyer app ids

Tiers are the Nov 13 cross-ref assignments (prospect-priority-crossref-2026-11-13.md),
joined by Top Free Apps rank. Chime = B (AppsFlyer, 0 SKAN), Dave = C and
Coin Master = C (no usable enrichment signal in the store) by the same rule.

Usage: python3 build_data.py [--date YYYY-MM-DD]  (default: latest enriched CSV)
"""
import argparse
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
APPCHARTS = HERE.parent
GOAL = Path.home() / "workspace/goals/daily-top-free-apps-digest"
sys.path.insert(0, str(APPCHARTS))
from strict_filter import classify  # noqa: E402

# Tier assignments from the Nov 13 cross-ref, by Top Free Apps rank.
TIER_A_RANKS = [1, 3, 7, 22, 26, 31, 44, 64, 65, 70, 74]
TIER_B_RANKS = [4, 9, 10, 11, 12, 19, 20, 33, 34, 36, 43, 47, 49, 50, 54, 63, 67, 69, 71, 73, 75]
TIER_C_RANKS = [5, 6, 8, 18, 23, 29, 32, 35, 37, 40, 53, 57, 66, 68]
SECOND_PASS_RANKS = [15, 24, 25, 17, 42, 59, 55, 52, 27, 30, 38, 39, 41, 45, 48, 51, 56]

# Single-app tests (app_id -> tier by the same rule on available signals).
SINGLE_APP_TIERS = {
    836215269: "B",   # Chime — AppsFlyer attribution, 0 SKAN
    1193801909: "C",  # Dave — no usable enrichment signal
    6745761596: "C",  # Coin Master — no usable enrichment signal
}

CHIME_ID = 836215269
DAVE_ID = 1193801909
COINMASTER_ID = 6745761596

# BlitzAPI email enrichment (Nov 16-17): verified work emails keyed by
# normalized LinkedIn slug. 7 addresses sit on a different company's domain
# than the person's app (likely a previous employer) — flagged, not dropped.
BLITZ_CSV = APPCHARTS / "blitzapi-full-2026-11-16.csv"
BLITZ_DATE = "2026-11-16"  # date the BlitzAPI full run returned these emails
EMAIL_NOTE = "email domain differs from company domain — verify before using"
# Buyer locations (Nov 17): audited from the raw provider files already on
# disk — GetProspect person.location, Prospeo person.location, Clay
# location_name (free text, parsed). Priority GetProspect > Prospeo > Clay;
# city conflicts within one country are kept from the first source seen.
# 355/371 distinct buyers covered (95.7%); the other 16 have no location
# in any provider file and keep loc="" (never invented).
LOC_JSON = APPCHARTS / "buyer-locations-2026-11-17.json"
FLAGGED_EMAILS = {
    "cono@beanai.com", "amy.frater@vccp.com", "buse.sevinc@masomo.com",
    "gal.bar-hen@cyberark.com", "mor@vybs.co", "pavel@stoica.co",
    "mariel@fishbowlapp.com",
}


def num(s):
    s = (s or "").strip()
    if not s:
        return None
    try:
        return int(float(s))
    except ValueError:
        return None


def flt(s):
    s = (s or "").strip()
    if not s:
        return None
    try:
        return float(s)
    except ValueError:
        return None


def split_list(s):
    return [x.strip() for x in (s or "").split(";") if x.strip()]


def norm_slug(url):
    """Normalized /in/<slug> from a LinkedIn URL (same rule as the BlitzAPI
    universe builder: lower-cased, percent-decoded, NFKC-normalized)."""
    import unicodedata
    from urllib.parse import urlparse
    if not url:
        return None
    m = re.search(r"/in/([^/?#]+)", urlparse(url.strip()).path or "")
    if not m:
        return None
    slug = unicodedata.normalize("NFKC", m.group(1).rstrip("/").lower())
    return slug or None


def load_blitz_emails():
    """BlitzAPI full run: {linkedin slug: (email, flag-or-'', enriched_date)}.

    Only found emails are present. A missing slug means no email found (or
    the person had no LinkedIn URL to attempt). Never invents an address.
    The date is when the run returned the email (mirrors the AppGoblin
    enriched_date rule: stamped only on a successful find, never on a miss).
    """
    emails = {}
    if not BLITZ_CSV.exists():
        print("WARNING: no BlitzAPI CSV — buyers will have no emails")
        return emails
    with open(BLITZ_CSV, newline="") as f:
        for row in csv.DictReader(f):
            slug = norm_slug(row.get("LinkedIn URL", ""))
            email = (row.get("Email") or "").strip()
            if slug and email:
                flag = EMAIL_NOTE if email.lower() in FLAGGED_EMAILS else ""
                emails[slug] = (email, flag, BLITZ_DATE)
    return emails


def merge_emails(buyers, emails):
    """Attach em/emf to every buyer entry, joined by LinkedIn slug.

    Returns (pairs_with_email, flagged_pairs, distinct_people_with_email):
    one person can appear at several apps, so pairs > distinct people.
    """
    found = flagged = 0
    distinct = set()
    for entry in buyers.values():
        for b in entry.get("buyers", []):
            slug = norm_slug(b.get("li", "")) or ""
            email, flag, edate = emails.get(slug, ("", "", ""))
            b["em"] = email
            b["emf"] = flag
            b["emd"] = edate if email else ""
            if email:
                found += 1
                distinct.add(slug)
                if flag:
                    flagged += 1
    return found, flagged, len(distinct)


def load_locations():
    """Buyer locations: {linkedin slug: "City, Country" | "Country" | ""}.

    Source is buyer-locations-2026-11-17.json (audit of the raw provider
    files). A missing slug means no location in any provider file.
    """
    locs = {}
    if not LOC_JSON.exists():
        print("WARNING: no buyer-locations JSON — buyers will have no locations")
        return locs
    raw = json.load(open(LOC_JSON))
    for slug, v in raw.items():
        city = (v.get("city") or "").strip()
        country = (v.get("country") or "").strip()
        if country:
            locs[slug] = f"{city}, {country}" if city else country
        else:
            locs[slug] = ""
    return locs


def merge_locations(buyers, locations):
    """Attach loc to every buyer entry, joined by LinkedIn slug.

    Returns (pairs_with_location, distinct_people_with_location).
    Buyers with no location keep loc="" and render as "Unknown" in the app.
    """
    found = 0
    distinct = set()
    for entry in buyers.values():
        for b in entry.get("buyers", []):
            slug = norm_slug(b.get("li", "")) or ""
            loc = locations.get(slug, "")
            b["loc"] = loc
            if loc:
                found += 1
                distinct.add(slug)
    return found, len(distinct)


def load_rank_map():
    """Nov 13 Top Free Apps rank -> App ID (from the Nov 13 XLSX)."""
    import openpyxl
    wb = openpyxl.load_workbook(
        GOAL / "hidden_files/US_Free_Charts_2026-11-13.xlsx",
        read_only=True, data_only=True)
    ws = wb["Top Free Apps"]
    m = {}
    names = {}
    for row in ws.iter_rows(min_row=2, values_only=True):
        if row and row[0] and row[4]:
            m[int(row[0])] = int(row[4])
            names[int(row[0])] = row[5]
    wb.close()
    return m, names


def load_apps(enriched_csv):
    apps = []
    with open(enriched_csv, newline="") as f:
        for row in csv.DictReader(f):
            app_id = num(row["App ID"])
            if not app_id:
                continue
            if not (row.get("Enriched Date") or "").strip():
                continue  # 429-pending rows sit in the merged CSV but are not enriched yet
            apps.append({
                "id": app_id,
                "n": row["App"],
                "d": row["Developer"],
                "s": row["Seller"],
                "c": row["Category"],
                "t": row["Type"],
                "r": num(row["Rank"]),
                "ar": round(flt(row["Avg Rating"]), 2) if flt(row["Avg Rating"]) is not None else None,
                "rc": num(row["Rating Count"]),
                "rcw": num(row["Rating Count Weekly (est)"]),
                "ins": num(row["Installs (est)"]),
                "insw": num(row["Installs Weekly (est)"]),
                "insm": num(row["Installs Monthly (est)"]),
                "wau": num(row["WAU (est)"]),
                "mau": num(row["MAU (est)"]),
                "adr": flt(row["Monthly Ad Revenue (est)"]),
                "iapr": flt(row["Monthly IAP Revenue (est)"]),
                "ads": split_list(row["Attribution SDKs"]),
                "adn": split_list(row["Ad Network SDKs"]),
                "skn": num(row["SKAdNetwork (n)"]) or 0,
                "skc": split_list(row["SKAdNetwork Companies"]),
                "rel": row["Release Date"] or None,
                "ed": row["Enriched Date"] or None,
            })
    return apps


def load_apps_master(xlsx):
    """Apps from the combined Master List snapshot (iOS + Android columns)."""
    import openpyxl
    wb = openpyxl.load_workbook(xlsx, read_only=True, data_only=True)
    ws = wb["Master List"]
    rows = list(ws.iter_rows(values_only=True))
    hdr = rows[0]
    idx = {h: i for i, h in enumerate(hdr)}
    apps = []
    for row in rows[1:]:
        if len(row) < len(hdr):
            row = row + (None,) * (len(hdr) - len(row))
        if not row[idx["Enriched Date"]]:
            continue
        g = lambda h: row[idx[h]] if h in idx else None
        apps.append({
            "id": int(g("App ID")),
            "n": g("App"), "d": g("Developer"), "s": g("Seller"),
            "c": g("Category"), "t": g("Type"),
            "r": g("Current Rank") if g("Current Rank") is not None else g("Best Rank"),
            "ar": round(g("Avg Rating"), 2) if g("Avg Rating") is not None else None,
            "rc": g("Rating Count"), "rcw": g("Rating Count Weekly (est)"),
            "ins": g("Installs (est)"), "insw": g("Installs Weekly (est)"),
            "insm": g("Installs Monthly (est)"), "wau": g("WAU (est)"),
            "mau": g("MAU (est)"), "adr": g("Monthly Ad Revenue (est)"),
            "iapr": g("Monthly IAP Revenue (est)"),
            "ads": split_list(g("Attribution SDKs")),
            "adn": split_list(g("Ad Network SDKs")),
            "skn": g("SKAdNetwork (n)") or 0,
            "skc": split_list(g("SKAdNetwork Companies")),
            "rel": None, "ed": str(g("Enriched Date"))[:10],
            "bot": split_list(g("Bot & Application Protection SDK")),
            "acct": split_list(g("Account & Commerce Fraud SDK")),
            "dev": split_list(g("Device & Behavioral Intelligence SDK")),
            "idv": split_list(g("Identity Verification & KYC SDK")),
            "pay": split_list(g("Payment Risk & Security SDK")),
            "adf": split_list(g("Marketing & Advertising Fraud SDK")),
            "lr": split_list(g("LiveRamp SDK")),
            "idr": split_list(g("Identity Resolution SDK")),
            "ams": g("Android Match Status"), "apk": g("Android Package"),
            "amc": g("Android Match Confidence"),
            "aperm": g("Android Permissions (n)"),
            "aad": g("Android Ad Attribution Signal"),
            "ageo": g("Android Geo Compliance Signal"),
            "adev": g("Android Device Intelligence Signal"),
            "aidv": g("Android IDV/KYC Signal"),
            "afunc": g("Android Functional Capture Signal"),
            "aev": g("Android Evidence Weight"),
            "asdk_n": g("Android SDK Vendors (n)"),
            "aaq_n": g("Android App Queries (n)"),
            "aun_n": g("Android Unmapped SDKs (n)"),
            "acorr": g("Android SDK Corroboration"),
        })
    wb.close()
    return apps


def load_charts(xlsx):
    import openpyxl
    wb = openpyxl.load_workbook(xlsx, read_only=True, data_only=True)
    charts = {}
    for ws in wb.worksheets:
        rows = []
        for row in ws.iter_rows(min_row=2, values_only=True):
            if not row or row[0] is None or row[4] is None:
                continue
            rows.append({
                "id": int(row[4]),
                "n": row[5],
                "d": row[6],
                "r": int(row[0]),
                "p": int(row[1]) if row[1] is not None else None,
                "c": int(row[2]) if row[2] is not None else None,
                "nw": row[3] == "Yes",
            })
        charts[ws.title] = rows
    wb.close()
    return charts


def add_buyer(buyers, app_id, name, title, li, src, force=False):
    if not name or not app_id:
        return
    if not force:
        v, reason = classify(title or "")
        if v != "include":
            # Override (second-pass rule, Nov 16): a CRM/operations exclusion
            # does not apply when the title's primary function is an
            # unambiguous paid-media-director title — e.g. "Director, Paid
            # Media & CRM" and "Paid Media Director & Operations Leader".
            # Lives here, not in strict_filter.py, so Liam's classifier
            # itself is unchanged pending his call.
            if not (("crm" in reason or "operations" in reason)
                    and re.search(r'paid media director|director.{0,12}paid media',
                                  title or "", re.I)):
                return
    entry = buyers.setdefault(str(app_id), {})
    lst = entry.setdefault("buyers", [])
    key = name.strip().lower()
    for b in lst:
        if b["n"].strip().lower() == key:
            # merge: keep the longest title, union sources
            if len(title or "") > len(b["t"] or ""):
                b["t"] = title
                b["li"] = li or b["li"]
            for s in src:
                if s not in b["src"]:
                    b["src"].append(s)
            return
    lst.append({"n": name.strip(), "t": title or "", "li": li or "",
                "src": sorted(set(src))})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=None)
    args = ap.parse_args()

    if args.date:
        date = args.date
    else:
        dated = []
        for p in APPCHARTS.glob("top*-enriched-*.csv"):
            m = re.search(r"(\d{4}-\d{2}-\d{2})", p.name)
            if m:
                dated.append((m.group(1), p))
        date = max(dated)[0]
    enriched_csv = APPCHARTS / f"top1864-enriched-{date}.csv"
    if not enriched_csv.exists():
        # fall back to whatever top<N>-enriched-<date>.csv exists — prefer
        # the merged store (largest N), not the daily batch file
        # (alphabetical order picks top500 over top2364, which is wrong)
        cands = sorted(APPCHARTS.glob(f"top*-enriched-{date}.csv"))
        enriched_csv = max(
            cands,
            key=lambda p: int(re.search(r"top(\d+)-enriched", p.name).group(1)))
    # Combined refresh: use the newest Master List snapshot (Dec 6) for apps
    # and charts when it is newer than the last iOS enrichment date.
    master_files = sorted((GOAL / "hidden_files").glob("master-list-*.xlsx"))
    master_xlsx = master_files[-1] if master_files else None
    master_date = None
    if master_xlsx:
        m = re.search(r"(\d{4}-\d{2}-\d{2})", master_xlsx.name)
        master_date = m.group(1) if m else None
    if master_date and master_date >= date:
        date = master_date
    xlsx = GOAL / f"files/US_Free_Charts_{date}.xlsx"
    print(f"date: {date}\nenriched: {enriched_csv.name}\ncharts: {xlsx.name}\nmaster: {master_xlsx.name if master_xlsx else None}")

    apps = load_apps_master(master_xlsx) if master_xlsx else load_apps(enriched_csv)
    charts = load_charts(xlsx)
    rank_map, rank_names = load_rank_map()
    print(f"apps: {len(apps)}, charts: {len(charts)} sheets, "
          f"chart rows: {sum(len(v) for v in charts.values())}")

    # ---- buyers ----
    buyers = {}
    # 1. Top-100 CSV (top75 + ranks 76-100), joined by Top Free Apps rank.
    # Falls back to the top-75 file if the combined file is not there yet.
    buyers_csv = APPCHARTS / "top100-strict-buyers-2026-11-13.csv"
    if not buyers_csv.exists():
        buyers_csv = APPCHARTS / "top75-strict-buyers-2026-11-13.csv"
    missed_ranks = []
    with open(buyers_csv, newline="") as f:
        for row in csv.DictReader(f):
            for rank_s in row["Ranks"].split(";"):
                rank_s = rank_s.strip()
                if not rank_s:
                    continue
                app_id = rank_map.get(int(rank_s))
                if not app_id:
                    missed_ranks.append(rank_s)
                    continue
                add_buyer(buyers, app_id, row["Person"], row["Title"],
                          row["LinkedIn URL"], [row["Source"]],
                          force="Founders fallback" in (row.get("Notes") or ""))
    # 2. Coin Master CSV (45 buyers).
    with open(APPCHARTS / "coinmaster-strict-buyers-2026-11-16.csv", newline="") as f:
        for row in csv.DictReader(f):
            add_buyer(buyers, COINMASTER_ID, row["Name"], row["Title"],
                      row["LinkedIn URL"], split_list(row["Sources"]))
    # 3. Chime raw JSONs (Prospeo wide p1/p2, GetProspect p1/p2).
    for fn, src in [
        ("prospeo-chime-titled-wide-2026-11-16.json", "Prospeo"),
        ("prospeo-chime-titled-wide-p2-2026-11-16.json", "Prospeo"),
        ("getprospect-chime-2026-11-16.json", "GetProspect"),
        ("getprospect-chime-p2-2026-11-16.json", "GetProspect"),
    ]:
        d = json.load(open(APPCHARTS / fn))
        if "results" in d:  # Prospeo
            for r in d["results"]:
                p = r["person"]
                add_buyer(buyers, CHIME_ID, p.get("full_name"),
                          p.get("current_job_title") or "", p.get("linkedin_url"), [src])
        else:  # GetProspect
            for p in d.get("data", []):
                pos = p.get("primary_position") or {}
                add_buyer(buyers, CHIME_ID, p.get("full_name"),
                          pos.get("job_title") or "", p.get("linkedin_url"), [src])
    # 4. Dave seed file (4 buyers; Holmes is excluded by the classifier).
    seed = json.load(open(APPCHARTS / "buyer-seeds/dave-seed-2026-11-16.json"))
    dave_src = {
        "Ryan Maloney": ["Clay"],
        "Veronica T.": ["Clay"],
        "Melissa Lertsmitivanta": ["Prospeo", "GetProspect"],
        "Daniel Son": ["GetProspect"],
    }
    for s in seed["seeds"]:
        add_buyer(buyers, DAVE_ID, s["name"], s["title"] or "",
                  s["linkedin"], dave_src.get(s["name"], ["Liam"]))

    # 5. BlitzAPI verified work emails (Nov 16-17 full run, 192 found).
    # Joined by LinkedIn slug; buyers with no email keep em="" (never invented).
    emails = load_blitz_emails()
    emails_pairs, emails_flagged, emails_found = merge_emails(buyers, emails)
    print(f"emails: {emails_found} distinct people ({emails_pairs} pairs), "
          f"{emails_flagged} flagged pairs "
          f"(BlitzAPI full run, {len(emails)} in CSV)")

    # 6. Buyer locations (Nov 17 audit of the raw provider files).
    # Joined by LinkedIn slug; buyers with no location keep loc="".
    locations = load_locations()
    loc_pairs, loc_found = merge_locations(buyers, locations)
    print(f"locations: {loc_found} distinct people ({loc_pairs} pairs) "
          f"of {sum(len(v['buyers']) for v in buyers.values())} total")

    # ---- tiers ----
    tiers = {}
    for rank in TIER_A_RANKS:
        tiers[str(rank_map[rank])] = "A"
    for rank in TIER_B_RANKS:
        tiers[str(rank_map[rank])] = "B"
    for rank in TIER_C_RANKS:
        tiers[str(rank_map[rank])] = "C"
    for app_id, tier in SINGLE_APP_TIERS.items():
        tiers[str(app_id)] = tier
    for app_id, entry in buyers.items():
        entry["tier"] = tiers.get(app_id)
    # Apps with buyers but no recorded cross-ref tier (ranks 76-100 and later):
    # compute from the enrichment store by the same rule (buyer + attribution
    # SDK + >=1 SKAN = A; buyer + one signal = B; buyer only = C).
    by_id = {a["id"]: a for a in apps}
    for app_id, entry in buyers.items():
        if entry.get("tier"):
            continue
        a = by_id.get(int(app_id))
        if not a:
            entry["tier"] = "C"
        elif a["ads"] and a["skn"] > 0:
            entry["tier"] = "A"
        elif a["ads"] or a["skn"] > 0:
            entry["tier"] = "B"
        else:
            entry["tier"] = "C"
        tiers[app_id] = entry["tier"]
    second_pass = [rank_map[r] for r in SECOND_PASS_RANKS if r in rank_map]

    # Attach buyer counts + tiers to app records.
    app_ids = {a["id"] for a in apps}
    for a in apps:
        b = buyers.get(str(a["id"]))
        a["bc"] = len(b["buyers"]) if b else 0
        a["tier"] = tiers.get(str(a["id"]))
    buyers_outside = {k: v for k, v in buyers.items() if int(k) not in app_ids}
    print(f"apps with buyers: {len(buyers)}; total buyers: "
          f"{sum(len(v['buyers']) for v in buyers.values())}")
    print(f"tier counts: {Counter(tiers.get(k) for k in buyers)}")
    print(f"buyers on apps NOT in enriched list: {list(buyers_outside)}")
    if missed_ranks:
        print(f"WARNING missed ranks: {missed_ranks}")

    # ---- summary ----
    attr_counts = Counter()
    skan_counts = Counter()
    for a in apps:
        for s in a["ads"]:
            attr_counts[s] += 1
        for c in a["skc"]:
            skan_counts[c] += 1
    top_mau = sorted(
        ({"id": a["id"], "n": a["n"], "mau": a["mau"]} for a in apps if a["mau"]),
        key=lambda x: -x["mau"])[:10]
    summary = {
        "enriched": len(apps),
        "with_attr": sum(1 for a in apps if a["ads"]),
        "with_skan": sum(1 for a in apps if a["skn"] > 0),
        "attr_counts": dict(attr_counts.most_common()),
        "top_skan": skan_counts.most_common(15),
        "top_mau": top_mau,
        "android_match": dict(Counter(a.get("ams") for a in apps if a.get("ams"))),
        "android_signal_counts": {
            "ad_attribution": dict(Counter(a.get("aad") for a in apps if a.get("aad"))),
            "geo": dict(Counter(a.get("ageo") for a in apps if a.get("ageo"))),
            "device": dict(Counter(a.get("adev") for a in apps if a.get("adev"))),
            "idv": dict(Counter(a.get("aidv") for a in apps if a.get("aidv"))),
            "functional_capture": dict(Counter(a.get("afunc") for a in apps if a.get("afunc"))),
            "evidence_weight": dict(Counter(a.get("aev") for a in apps if a.get("aev"))),
        },
        "sdk_signal_counts": {
            "bot": sum(1 for a in apps if a.get("bot")),
            "account": sum(1 for a in apps if a.get("acct")),
            "device": sum(1 for a in apps if a.get("dev")),
            "idv": sum(1 for a in apps if a.get("idv")),
            "payment": sum(1 for a in apps if a.get("pay")),
            "ad_fraud": sum(1 for a in apps if a.get("adf")),
            "liveramp": sum(1 for a in apps if a.get("lr")),
            "identity_resolution": sum(1 for a in apps if a.get("idr")),
        },
    }
    total_pairs = sum(len(v["buyers"]) for v in buyers.values())
    distinct_people = len({norm_slug(b.get("li", "")) for v in buyers.values()
                           for b in v.get("buyers", []) if norm_slug(b.get("li", ""))})
    prospecting = {
        "date": date,
        "total_buyers": total_pairs,
        "apps_with_buyers": len(buyers),
        "tier_counts": dict(Counter(tiers.get(k) for k in buyers)),
        "emails_found": emails_found,
        "emails_pairs": emails_pairs,
        "emails_flagged": emails_flagged,
        "locations_found": loc_found,
        "locations_pairs": loc_pairs,
        "prospected_no_buyer": sorted(second_pass),
        "notes": [
            "Buyers are strict-rule only: growth / performance marketing / user acquisition / paid media titles.",
            "Tiers are the Nov 13 prospect cross-ref for ranks 1-75; ranks 76-100 computed from the enrichment store by the same rule; Chime B, Dave C, Coin Master C by the same rule.",
            f"Emails: {emails_found} verified work emails from BlitzAPI (full run Nov 16-17); {emails_flagged} flagged where the email domain differs from the person's company domain — verify before using.",
            f"Locations: known for {loc_found} of {distinct_people} distinct buyers ({loc_pairs} of {total_pairs} buyer-app pairs); {distinct_people - loc_found} unknown — filter by country, Unknown bucket holds the rest.",
            "All installs/MAU/revenue are AppGoblin modelled estimates, not Apple data.",
        ],
    }

    out = {"date": date, "apps": apps, "charts": charts,
           "summary": summary, "buyers": buyers, "prospecting": prospecting}

    # Backup the current file, then write.
    cur = HERE / "data.json"
    if cur.exists():
        bak = HERE / f"data-{json.load(open(cur)).get('date', 'prev')}.json"
        if not bak.exists():
            bak.write_bytes(cur.read_bytes())
            print(f"backed up current data.json -> {bak.name}")
    cur.write_text(json.dumps(out))
    print(f"wrote {cur} ({cur.stat().st_size/1e6:.2f} MB)")
    print(f"buyers: {len(buyers)} apps, "
          f"{sum(len(v['buyers']) for v in buyers.values())} people; "
          f"prospected_no_buyer: {len(second_pass)} apps")


if __name__ == "__main__":
    main()
