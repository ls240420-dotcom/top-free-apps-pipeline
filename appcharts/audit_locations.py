#!/usr/bin/env python3
"""Audit location coverage for the 371 strict buyers from raw provider files.

Sources (person-level location):
- GetProspect: data[].location {city, state, country, country_code}
- Prospeo:    results[].person.location {city, state, country, country_code}
- Clay:       contacts[].location_name "City, State, Country" (free text, parsed)

Universe: data.json buyers dict, deduped by normalized LinkedIn slug.
Output: coverage stats + per-person map written to buyer-locations-2026-11-17.json
"""
import json, glob, os, re, sys
from collections import Counter

BASE = os.path.expanduser("~/workspace/appcharts")

def slug_of(url):
    if not url:
        return None
    m = re.search(r"linkedin\.com/in/([^/?#]+)", url)
    if not m:
        return None
    return m.group(1).rstrip("/").lower()

COUNTRY_ALIASES = {
    "USA": "United States", "U.S.": "United States", "US": "United States",
    "UK": "United Kingdom", "U.K.": "United Kingdom",
    "UAE": "United Arab Emirates",
    "South Korea": "South Korea", "Korea": "South Korea",
    "Deutschland": "Germany",
}

# Clay location_name values that are not "City, State, Country" at all:
# metro-area strings, or non-Latin scripts. Exact-string fixes.
RAW_LOCATION_FIX = {
    "San Francisco Bay Area": ("San Francisco Bay Area", "United States"),
    "Los Angeles Metropolitan Area": ("Los Angeles", "United States"),
    "Greater Chicago Area": ("Chicago", "United States"),
    "Greater Delhi Area": ("New Delhi", "India"),
    "Greater Seattle Area": ("Seattle", "United States"),
    "New York City Metropolitan Area": ("New York", "United States"),
    "Greater Minneapolis-St. Paul Area": ("Minneapolis", "United States"),
    "Atlanta Metropolitan Area": ("Atlanta", "United States"),
    "دبي الإمارات العربية المتحدة": ("Dubai", "United Arab Emirates"),
    "دبي دبي الإمارات العربية المتحدة": ("Dubai", "United Arab Emirates"),
    "日本 東京都 東京": ("Tokyo", "Japan"),
}

def norm_country(c):
    if not c:
        return None
    c = c.strip()
    return COUNTRY_ALIASES.get(c, c)

def parse_clay_location_name(s):
    """'San Mateo, California, United States' -> (city, country)."""
    if not s:
        return None, None
    s = s.strip()
    if s in RAW_LOCATION_FIX:
        return RAW_LOCATION_FIX[s]
    parts = [p.strip() for p in s.split(",") if p.strip()]
    if len(parts) == 1:
        # country only, or city only — assume country if it looks like one
        return None, norm_country(parts[0])
    country = norm_country(parts[-1])
    city = parts[0]
    return city, country

# ---- universe ----
data = json.load(open(os.path.join(BASE, "app-intelligence/data.json")))
universe = {}  # slug -> {name, title, apps}
for app_id, rec in data["buyers"].items():
    for b in rec.get("buyers", []):
        s = slug_of(b.get("li"))
        if not s:
            continue
        if s not in universe:
            universe[s] = {"name": b.get("n"), "title": b.get("t"), "apps": []}
        universe[s]["apps"].append(rec.get("app") or app_id)
print(f"Universe: {len(universe)} distinct people with LinkedIn URLs")

# ---- collectors: slug -> (city, country, source) ----
found = {}   # slug -> dict
conflicts = []

def put(slug, city, country, source):
    if not slug or not country:
        return
    city = (city or "").strip() or None
    country = norm_country(country)
    if slug in found:
        prev = found[slug]
        if prev["country"] != country or (prev["city"] and city and prev["city"] != city):
            conflicts.append((slug, prev, {"city": city, "country": country, "source": source}))
        # keep first (priority order: GetProspect, Prospeo, Clay)
        return
    found[slug] = {"city": city, "country": country, "source": source}

# ---- GetProspect (structured, highest priority) ----
gp_files = sorted(glob.glob(os.path.join(BASE, "getprospect-*.json")))
gp_seen = 0
for f in gp_files:
    try:
        d = json.load(open(f))
    except Exception:
        continue
    recs = d.get("data") if isinstance(d, dict) else None
    if not isinstance(recs, list):
        continue
    for r in recs:
        loc = r.get("location") or {}
        put(slug_of(r.get("linkedin_url")), loc.get("city"), loc.get("country"), "getprospect")
        gp_seen += 1
print(f"GetProspect files scanned: {len(gp_files)}, person records: {gp_seen}")

# ---- Prospeo ----
pr_files = sorted(glob.glob(os.path.join(BASE, "prospeo-*.json")))
pr_seen = 0
for f in pr_files:
    try:
        d = json.load(open(f))
    except Exception:
        continue
    recs = d.get("results") if isinstance(d, dict) else None
    if not isinstance(recs, list):
        continue
    for r in recs:
        p = r.get("person") or {}
        loc = p.get("location") or {}
        put(slug_of(p.get("linkedin_url")), loc.get("city"), loc.get("country"), "prospeo")
        pr_seen += 1
print(f"Prospeo files scanned: {len(pr_files)}, person records: {pr_seen}")

# ---- Clay ----
def clay_contacts(obj):
    """Yield contact dicts from a Clay MCP envelope (dict or list)."""
    if isinstance(obj, dict):
        if "contacts" in obj and isinstance(obj["contacts"], list):
            yield from obj["contacts"]
            return
        for v in obj.values():
            yield from clay_contacts(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from clay_contacts(v)
    elif isinstance(obj, str) and obj.strip().startswith("{"):
        try:
            yield from clay_contacts(json.loads(obj))
        except Exception:
            pass

cl_files = sorted(glob.glob(os.path.join(BASE, "clay-*.json")))
cl_seen = 0
for f in cl_files:
    try:
        d = json.load(open(f))
    except Exception:
        continue
    for c in clay_contacts(d):
        city, country = parse_clay_location_name(c.get("location_name"))
        put(slug_of(c.get("url")), city, country, "clay")
        cl_seen += 1
print(f"Clay files scanned: {len(cl_files)}, contact records: {cl_seen}")

# ---- coverage ----
covered = {s: v for s, v in found.items() if s in universe}
missing = [s for s in universe if s not in found]
print(f"\nCOVERAGE: {len(covered)}/{len(universe)} = {len(covered)/len(universe)*100:.1f}%")
src_counts = Counter(v["source"] for v in covered.values())
print("By source:", dict(src_counts))
print("Countries:", dict(Counter(v["country"] for v in covered.values()).most_common(15)))
print("With city:", sum(1 for v in covered.values() if v["city"]), "| country-only:", sum(1 for v in covered.values() if not v["city"]))
print(f"Conflicts (same person, different country/city across sources): {len(conflicts)}")
country_conflicts = [c for c in conflicts if c[1]["country"] != c[2]["country"]]
print(f"  of which COUNTRY-level conflicts: {len(country_conflicts)}")
for c in country_conflicts[:10]:
    print("  COUNTRY-CONFLICT:", c)
for c in conflicts[:5]:
    print("  ", c)

# ---- write map ----
out = {}
for s, info in universe.items():
    loc = found.get(s)
    out[s] = {
        "name": info["name"],
        "city": loc["city"] if loc else None,
        "country": loc["country"] if loc else None,
        "source": loc["source"] if loc else None,
    }
with open(os.path.join(BASE, "buyer-locations-2026-11-17.json"), "w") as fh:
    json.dump(out, fh, indent=1)
print(f"\nWrote buyer-locations-2026-11-17.json ({len(out)} people)")
print(f"Missing ({len(missing)}):", ", ".join(universe[s]["name"] for s in missing[:40]))
