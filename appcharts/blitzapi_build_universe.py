#!/usr/bin/env python3
"""Build the distinct-person universe for the full BlitzAPI email run.

Sources:
  - ~/workspace/appcharts/app-intelligence/data.json `buyers` dict
    (504 buyer-app pairs; includes Chime/Dave/Coin Master side inputs)
  - ~/workspace/appcharts/top100-strict-buyers-2026-11-13.csv (311 rows)
    cross-checked; anyone in the CSV but missing from data.json is added
  - ~/workspace/appcharts/blitzapi-sample-2026-11-16.csv (30 already tested)

Dedupe key: normalized LinkedIn URL slug (lower-cased, trailing slash
stripped, /in/<slug> only). People with no LinkedIn URL are listed
separately and excluded from the run (BlitzAPI email endpoint takes a
LinkedIn URL only).

Outputs:
  - blitzapi-full-people-2026-11-16.csv  (run list: Person, Title, Apps, LinkedIn URL)
  - blitzapi-full-universe-2026-11-16.json (audit: counts + cross-check detail)
"""

import csv
import json
import re
import unicodedata
from urllib.parse import urlparse

BASE = "/home/hatch/workspace/appcharts"
DATA_JSON = f"{BASE}/app-intelligence/data.json"
CSV_TOP100 = f"{BASE}/top100-strict-buyers-2026-11-13.csv"
SAMPLE_CSV = f"{BASE}/blitzapi-sample-2026-11-16.csv"
OUT_PEOPLE = f"{BASE}/blitzapi-full-people-2026-11-16.csv"
OUT_AUDIT = f"{BASE}/blitzapi-full-universe-2026-11-16.json"


def norm_slug(url):
    """Return the lower-cased /in/<slug> or None if no usable slug."""
    if not url:
        return None
    url = url.strip()
    if not url:
        return None
    parsed = urlparse(url)
    path = parsed.path or ""
    m = re.search(r"/in/([^/?#]+)", path)
    if not m:
        return None
    slug = m.group(1).rstrip("/").lower()
    # percent-decode then normalize unicode so accented slugs compare sanely
    slug = unicodedata.normalize("NFKC", slug)
    return slug or None


def norm_name(name):
    return re.sub(r"\s+", " ", (name or "").strip().lower())


def main():
    data = json.load(open(DATA_JSON))
    app_names = {}
    for app in data.get("apps", []):
        app_names[str(app["id"])] = app.get("n", str(app["id"]))

    # people keyed by normalized slug; each: {name, title, apps set, url, sources}
    people = {}
    no_url_data = []  # (name, title, app) with no usable LinkedIn URL
    for app_id, entry in data.get("buyers", {}).items():
        app_name = app_names.get(str(app_id), str(app_id))
        for b in entry.get("buyers", []):
            slug = norm_slug(b.get("li", ""))
            if not slug:
                no_url_data.append({
                    "name": b.get("n", ""), "title": b.get("t", ""),
                    "app": app_name, "linkedin_url": b.get("li", "") or "",
                })
                continue
            rec = people.setdefault(slug, {
                "name": b.get("n", ""), "title": b.get("t", ""),
                "apps": set(), "linkedin_url": b.get("li", "").strip(),
                "sources": set(),
            })
            rec["apps"].add(app_name)
            for s in b.get("src", []):
                rec["sources"].add(s)
            # prefer the longest (fullest) title on conflicts
            if len(b.get("t", "")) > len(rec["title"]):
                rec["title"] = b.get("t", "")
            # prefer a URL with the www host + trailing slash canonical form
            if len(b.get("li", "")) > len(rec["linkedin_url"]):
                rec["linkedin_url"] = b.get("li", "").strip()

    data_slugs = set(people.keys())

    # Cross-check the top100 CSV
    csv_people = {}
    csv_no_url = []
    with open(CSV_TOP100, newline="") as f:
        for row in csv.DictReader(f):
            slug = norm_slug(row.get("LinkedIn URL", ""))
            if not slug:
                csv_no_url.append(row)
                continue
            csv_people.setdefault(slug, row)
    csv_slugs = set(csv_people.keys())

    csv_only = sorted(csv_slugs - data_slugs)
    data_only = sorted(data_slugs - csv_slugs)
    for slug in csv_only:
        row = csv_people[slug]
        apps = [a.strip() for a in (row.get("Apps") or "").split(";") if a.strip()]
        people[slug] = {
            "name": row.get("Person", ""), "title": row.get("Title", ""),
            "apps": set(apps), "linkedin_url": row.get("LinkedIn URL", "").strip(),
            "sources": {row.get("Source", "")},
        }

    # name-based check: CSV no-URL rows vs data.json people (by name)
    data_names = {norm_name(p["name"]): s for s, p in people.items()}
    csv_no_url_covered = []
    csv_no_url_uncovered = []
    for row in csv_no_url:
        if norm_name(row.get("Person", "")) in data_names:
            csv_no_url_covered.append(row.get("Person", ""))
        else:
            csv_no_url_uncovered.append(row)

    # sample 30 (skip list)
    sample = {}
    with open(SAMPLE_CSV, newline="") as f:
        for row in csv.DictReader(f):
            slug = norm_slug(row.get("LinkedIn URL", ""))
            if slug:
                sample[slug] = row
    sample_slugs = set(sample.keys())
    sample_in_universe = sample_slugs & set(people.keys())
    sample_not_in_universe = sorted(sample_slugs - set(people.keys()))

    # run list = universe minus sample, minus no-URL (already excluded)
    run = [p for s, p in sorted(people.items()) if s not in sample_slugs]

    with open(OUT_PEOPLE, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["Person", "Title", "Apps", "LinkedIn URL"])
        w.writeheader()
        for p in run:
            w.writerow({
                "Person": p["name"], "Title": p["title"],
                "Apps": "; ".join(sorted(p["apps"])),
                "LinkedIn URL": p["linkedin_url"],
            })

    audit = {
        "data_json_pairs": sum(len(e.get("buyers", [])) for e in data.get("buyers", {}).values()),
        "data_json_distinct_people": len(data_slugs),
        "data_json_no_url_people": len(no_url_data),
        "data_json_no_url": no_url_data,
        "csv_rows": len(csv_people) + len(csv_no_url),
        "csv_distinct_people": len(csv_slugs),
        "csv_no_url_rows": len(csv_no_url),
        "csv_no_url_covered_by_name_in_data": csv_no_url_covered,
        "csv_no_url_uncovered": [
            {"person": r.get("Person", ""), "title": r.get("Title", ""),
             "apps": r.get("Apps", "")} for r in csv_no_url_uncovered],
        "csv_only_added": [
            {"slug": s, "person": people[s]["name"], "title": people[s]["title"],
             "apps": sorted(people[s]["apps"])} for s in csv_only],
        "data_only_count": len(data_only),
        "universe_distinct_people": len(people),
        "sample_people": len(sample_slugs),
        "sample_in_universe": len(sample_in_universe),
        "sample_not_in_universe": sample_not_in_universe,
        "run_list_people": len(run),
        "run_list_no_url_skipped_total": len(no_url_data) + len(csv_no_url_uncovered),
    }
    with open(OUT_AUDIT, "w") as f:
        json.dump(audit, f, indent=2, ensure_ascii=False)

    print(json.dumps({k: v for k, v in audit.items()
                      if k not in ("data_json_no_url", "csv_no_url_uncovered", "csv_only_added")},
                     indent=2))
    print("CSV-ONLY ADDED:")
    for c in audit["csv_only_added"]:
        print("  ", c)
    print("NO-URL (data.json):")
    for n in no_url_data:
        print("  ", n)
    print("NO-URL CSV uncovered:")
    for n in audit["csv_no_url_uncovered"]:
        print("  ", n)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
