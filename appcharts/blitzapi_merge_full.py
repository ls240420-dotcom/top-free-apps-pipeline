#!/usr/bin/env python3
"""Merge the BlitzAPI full run (341) with the carried-forward sample (30)
into the final deliverables, and analyze misses + domain flags.

Outputs:
  - blitzapi-full-2026-11-16.json  (per-person raw results, all 371 attempted
    + 2 no-LinkedIn-URL skips)
  - blitzapi-full-2026-11-16.csv  (one row per distinct person)
  - prints the analysis summary for the report
"""

import csv
import json
import re
from collections import Counter, defaultdict
from urllib.parse import urlparse

BASE = "/home/hatch/workspace/appcharts"
RUN_JSON = f"{BASE}/blitzapi-full-run-2026-11-16.json"
SAMPLE_JSON = f"{BASE}/blitzapi-sample-2026-11-16.json"
UNIVERSE_AUDIT = f"{BASE}/blitzapi-full-universe-2026-11-16.json"
OUT_JSON = f"{BASE}/blitzapi-full-2026-11-16.json"
OUT_CSV = f"{BASE}/blitzapi-full-2026-11-16.csv"

PERSONAL_DOMAINS = {
    "gmail.com", "googlemail.com", "yahoo.com", "yahoo.co.uk", "outlook.com",
    "hotmail.com", "live.com", "msn.com", "icloud.com", "me.com", "mac.com",
    "aol.com", "protonmail.com", "proton.me", "mail.com", "gmx.com",
    "zoho.com", "yandex.com",
}


def norm_slug(url):
    if not url:
        return None
    m = re.search(r"/in/([^/?#]+)", urlparse(url.strip()).path or "")
    return m.group(1).rstrip("/").lower() if m else None


def domain_of(email):
    return email.rsplit("@", 1)[-1].lower() if email and "@" in email else ""


def main():
    run = json.load(open(RUN_JSON))
    sample = json.load(open(SAMPLE_JSON))
    audit = json.load(open(UNIVERSE_AUDIT))

    # universe apps per person (from the build script's people file)
    people = {}
    with open(f"{BASE}/blitzapi-full-people-2026-11-16.csv", newline="") as f:
        for row in csv.DictReader(f):
            people[norm_slug(row["LinkedIn URL"])] = row
    # sample people not in the run list (they were excluded from it)
    sample_people = {}
    with open(f"{BASE}/blitzapi-sample-people-2026-11-16.csv", newline="") as f:
        for row in csv.DictReader(f):
            sample_people[norm_slug(row["LinkedIn URL"])] = row

    merged = {}  # slug -> record
    for r in run:
        slug = norm_slug(r["linkedin_url"])
        rec = dict(r)
        rec["source"] = "full_run"
        rec["apps"] = people.get(slug, {}).get("Apps", r.get("apps", ""))
        merged[slug] = rec
    for r in sample:
        slug = norm_slug(r["linkedin_url"])
        rec = dict(r)
        rec["source"] = "sample_carried_forward"
        sp = sample_people.get(slug, {})
        rec["apps"] = sp.get("Apps", r.get("app", ""))
        rec["email_company_linkedin_url"] = None
        # pull company linkedin url from raw all_emails if present
        if r.get("raw") and r["raw"].get("all_emails"):
            for e in r["raw"]["all_emails"]:
                if e.get("email") == r.get("email"):
                    rec["email_company_linkedin_url"] = e.get("company_linkedin_url")
                    break
        merged[slug] = rec
    # no-URL skips
    skips = []
    for n in audit["data_json_no_url"]:
        skips.append({
            "person": n["name"], "title": n["title"], "apps": n["app"],
            "linkedin_url": "", "found": False, "email": None,
            "verified": "skipped — no LinkedIn URL", "records_used": 0,
            "email_company_linkedin_url": None, "error": None,
            "raw": None, "source": "skipped_no_linkedin_url",
        })

    final = [merged[s] for s in sorted(merged, key=lambda s: merged[s]["person"].lower())]
    final += sorted(skips, key=lambda r: r["person"].lower())

    with open(OUT_JSON, "w") as f:
        json.dump(final, f, indent=2, ensure_ascii=False)
    with open(OUT_CSV, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["Person", "Title", "Apps", "LinkedIn URL",
                                          "Email", "Found?", "Records used"])
        w.writeheader()
        for r in final:
            w.writerow({
                "Person": r["person"], "Title": r["title"], "Apps": r["apps"],
                "LinkedIn URL": r["linkedin_url"], "Email": r["email"] or "",
                "Found?": ("yes" if r["found"] else
                           ("skipped — no LinkedIn URL" if not r["linkedin_url"] else "no")),
                "Records used": r["records_used"] if r["records_used"] is not None else "",
            })

    attempted = [r for r in final if r["linkedin_url"]]
    found = [r for r in attempted if r["found"]]
    missed = [r for r in attempted if not r["found"] and not r["error"]]
    errored = [r for r in attempted if r["error"]]
    spent = sum(r["records_used"] or 0 for r in attempted)
    print(f"UNIVERSE: {len(final)} distinct people "
          f"({len(attempted)} with LinkedIn URL, {len(skips)} without)")
    print(f"ATTEMPTED: {len(attempted)} (run {len(run)} + sample {len(sample)})")
    print(f"FOUND: {len(found)} ({100*len(found)/len(attempted):.1f}%)")
    print(f"  run: {sum(1 for r in run if r['found'])}/{len(run)} | "
          f"sample: {sum(1 for r in sample if r['found'])}/{len(sample)}")
    print(f"RECORDS SPENT: {spent} (run {sum(r['records_used'] or 0 for r in run)}, "
          f"sample {sum(r['records_used'] or 0 for r in sample)})")
    print(f"ERRORS: {len(errored)}")
    print(f"MISSED: {len(missed)}")

    # miss clusters by app (first app in the Apps list)
    miss_by_app = Counter()
    found_by_app = Counter()
    for r in attempted:
        first_app = (r["apps"].split(";")[0].strip() if r["apps"] else "unknown")
        if r["found"]:
            found_by_app[first_app] += 1
        elif not r["error"]:
            miss_by_app[first_app] += 1
    print("\nMISS CLUSTERS (apps with >=3 misses, first-app attribution):")
    for app, n in miss_by_app.most_common():
        if n >= 3:
            print(f"  {app}: {n} missed / {n + found_by_app.get(app, 0)} attempted")
    print("\nAPPS WITH ZERO FOUND (attempted >=2):")
    for app in sorted(set(list(miss_by_app) + list(found_by_app))):
        if found_by_app.get(app, 0) == 0 and miss_by_app.get(app, 0) >= 2:
            print(f"  {app}: 0/{miss_by_app[app]} found")

    # domain flags
    print("\nFLAGGED ADDRESSES (personal mailbox domains):")
    flagged = [r for r in found if domain_of(r["email"]) in PERSONAL_DOMAINS]
    for r in flagged:
        print(f"  {r['person']} ({r['apps'].split(';')[0].strip()}): {r['email']}")
    if not flagged:
        print("  none")
    print("\nFOUND EMAIL DOMAINS (top 25):")
    for d, n in Counter(domain_of(r["email"]) for r in found).most_common(25):
        print(f"  {d}: {n}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
