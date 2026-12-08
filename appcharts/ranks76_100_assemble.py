#!/usr/bin/env python3
"""Assemble ranks 76-100 strict/excluded CSVs + combined top-100 from raw provider output.

Dedupe: by LinkedIn URL first, then by name+domain (catches URL variants of the
same person, e.g. Celina Hui celina-hui vs celina-hui-b8a13b228).
Classifier verdicts come from strict_filter.py; MANUAL holds manual-review
overrides (wrong company, sell-side product lines, partnerships/strategy,
field/events, restaurant ops).
"""
import csv, glob, json, sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from strict_filter import classify

OUT = Path("/home/hatch/workspace/appcharts")

RANK_INFO = {
    76: ("NetShort - Popular Dramas & TV", "NETSTORY PTE. LTD.", "netshort.com"),
    77: ("Best Buy: Tech Deals & Savings", "Best Buy Co., Inc.", "bestbuy.com"),
    78: ("Giftful - Wishlist & Registry", "Giftful LLC", "giftful.com"),
    79: ("Disney+", "Disney", "disneyplus.com"),
    81: ("Costco", "Costco Wholesale Corporation", "costco.com"),
    83: ("FreeDrama: Watch Short Stories", "Kuku Technologies Limited", "freedrama.app"),
    84: ("Roku Remote (Official)", "ROKU INC", "roku.com"),
    85: ("DramaBox - Stream Drama Shorts", "STORYMATRIX PTE. LTD.", "dramabox.com"),
    86: ("Klarna: Smarter everyday money", "Klarna Bank AB", "klarna.com"),
    87: ("Lyft", "Lyft, Inc.", "lyft.com"),
    88: ("Suno - AI Songs, Music, Lyrics", "Suno, Inc.", "suno.com"),
    90: ("Walgreens", "Walgreen Co.", "walgreens.com"),
    91: ("Waymo", "Waymo LLC", "waymo.com"),
    92: ("LinkedIn: Community & Network", "LinkedIn Corporation", "linkedin.com"),
    93: ("CrimeRadar Dispatch Audio", "TownTalk Labs LLC", "crimeradar.us"),
    94: ("Grok Bot", "X Corp.", "x.ai"),
    95: ("eBay online shopping & selling", "eBay Inc.", "ebay.com"),
    96: ("SHEIN - Shopping Online", "ROADGET BUSINESS PTE. LTD.", "shein.com"),
    98: ("DramaWave - Dramas & Reels", "SKYWORK AI PTE LTD", "mydramawave.com"),
    99: ("Taco Bell Fast Food & Delivery", "Taco Bell", "tacobell.com"),
}
DOMAIN_TO_RANK = {v[2]: k for k, v in RANK_INFO.items()}

MANUAL = {
    "Kevin Kawai": ("exclude", "wrong company — NewsBreak person returned under crimeradar.us (Clay mis-resolution)"),
    "Yiwei Li": ("exclude", "wrong company — NewsBreak person returned under crimeradar.us (Clay mis-resolution)"),
    "Fabian Caceres": ("exclude", "partnerships/strategy role (Growth & Strategic Partnerships), not a media buyer"),
    "Jesse Greene": ("exclude", "sell-side — Costco retail media network (RMN) role; grows Costco's ad business, does not buy ads"),
    "Alexa Bakken, MBA": ("exclude", "sell-side — Costco retail media network (RMN) role; grows Costco's ad business, does not buy ads"),
    "Lisa Yaple": ("exclude", "sell-side — Costco retail media network (RMN) role; grows Costco's ad business, does not buy ads"),
    "Andrew Delinila": ("exclude", "sell-side — Costco retail media network (RMN) role; grows Costco's ad business, does not buy ads"),
    "Maggie Nogues": ("exclude", "sell-side — Costco retail media network (RMN) role; grows Costco's ad business, does not buy ads"),
    "Dominic Archibald": ("exclude", "sell-side — growth marketing for LinkedIn Marketing Solutions (B2B ads product)"),
    "Sheheryar Tariq": ("exclude", "growth & incubation (strategy/new ventures), not media buying"),
    "AZIM AHMED": ("exclude", "restaurant territory growth (ops), not media buying"),
    "Srinu Pagala": ("exclude", "restaurant growth manager (ops), not media buying"),
    "Rabiul Islam": ("exclude", "restaurant growth manager (ops), not media buying"),
    "Joshua Muxen": ("exclude", "Learning & Growth — not a media-buying function"),
    "Kathryn Trainor": ("exclude", "field growth manager (field/events), not media buying"),
    "Casey M.": ("exclude", "field growth manager (field/events), not media buying"),
    "Emma Stellwagen": ("exclude", "field growth manager (field/events), not media buying"),
    "Jimmy Harrington": ("exclude", "strategic partnerships & growth (partnerships/strategy), not media buying"),
    "John Riester": ("exclude", "strategic partnerships & growth (partnerships/strategy), not media buying"),
}
NOTES = {
    "Danielle Salinas Francisco": "Roku — sell-side company; Customer Acquisition via paid media (buys media to acquire Roku users)",
    "April Lonchar": "Roku — sell-side company; Subscriptions Growth Manager (borderline, growth role, no disqualifier)",
    "Sarah Erichsen": "Head of Growth Projects (borderline, growth role, no disqualifier)",
    "Jeff Oyang": "GetProspect title 'Growth Marketing & Analytics'; Prospeo records 'Growth & Analytics'",
    "Franklin Yang": "GetProspect title just 'Growth'; Prospeo records 'Head of Growth'",
    "Cono Onorato": "Founders fallback — tiny company, founders own growth spend (Liam-endorsed); not a strict title match",
    "Hannah Onorato": "Founders fallback — tiny company, founders own growth spend (Liam-endorsed); not a strict title match",
}
FOUNDERS_FALLBACK = {"Cono Onorato", "Hannah Onorato"}

def norm_url(u):
    return (u or "").rstrip("/").lower()

def collect():
    cands = []
    people = json.load(open(OUT / "clay-people-ranks76-100-raw.json"))
    attrib = {}
    for i in range(1, 8):
        d = json.load(open(OUT / f"clay-batch-{i}-ranks76-100-2026-11-13.json"))
        inner = json.loads(d["content"][0]["text"])
        for c in inner.get("contacts", []):
            attrib[c.get("name")] = c.get("companyIdentifier") or "?"
    for p in people:
        cands.append((p.get("name"), p.get("latest_experience_title") or "",
                      p.get("url") or "", "Clay", attrib.get(p.get("name"), "?")))
    for i in (1, 2):
        d = json.load(open(OUT / f"clay-76-100-founders-{i}-2026-11-13.json"))
        inner = json.loads(d["content"][0]["text"])
        for c in inner.get("contacts", []):
            cands.append((c.get("name"), c.get("latest_experience_title") or "",
                          c.get("url") or "", "Clay (founders fallback)",
                          c.get("companyIdentifier") or "?"))
    for fn in sorted(glob.glob(str(OUT / "getprospect-76-100-*-2026-11-13.json"))):
        g = json.load(open(fn))
        dom = Path(fn).name.split("getprospect-76-100-")[1].rsplit("-2026-11-13.json", 1)[0].replace("_", ".")
        for p in g.get("data", []):
            pos = p.get("primary_position") or {}
            cands.append((p.get("full_name"), pos.get("job_title") or "",
                          p.get("linkedin_url") or "", "GetProspect", dom))
    for fn in sorted(glob.glob(str(OUT / "prospeo-76-100-*-2026-11-13.json"))):
        try:
            d = json.load(open(fn))
        except Exception:
            continue
        if d.get("error"):
            continue
        dom = Path(fn).name.split("prospeo-76-100-")[1].rsplit("-2026-11-13.json", 1)[0].replace("_", ".").replace("-p2", "")
        for r in d.get("results", []):
            p = r["person"]
            cands.append((p.get("full_name"), p.get("current_job_title") or "",
                          p.get("linkedin_url") or "", "Prospeo", dom))
    return cands

def merge_into(store, by_url, by_name, row, key_url, key_name):
    """Merge a row into store, matching by URL first, then name+domain."""
    target = None
    if key_url and key_url in by_url:
        target = by_url[key_url]
    elif key_name in by_name:
        target = by_name[key_name]
    if target is None:
        store.append(row)
        if key_url:
            by_url[key_url] = row
        by_name[key_name] = row
        return
    if row["Source"] not in target["Source"]:
        target["Source"] += f"; {row['Source']}"
    if len(row["Title"]) > len(target["Title"]):
        target["Title"] = row["Title"]
        target["LinkedIn URL"] = row["LinkedIn URL"] or target["LinkedIn URL"]
    for bit in row["Notes"].split("; "):
        if bit and bit not in target["Notes"]:
            target["Notes"] += f"; {bit}"

def main():
    cands = collect()
    print(f"total candidates collected: {len(cands)}")
    strict, excluded = [], []
    by_url_s, by_name_s, by_url_e, by_name_e = {}, {}, {}, {}
    for name, title, li, src, dom in cands:
        if not name:
            continue
        if name in FOUNDERS_FALLBACK:
            verdict, reason = "include", "founders fallback"
        elif name in MANUAL:
            verdict, reason = MANUAL[name]
        else:
            verdict, reason = classify(title or "")
        rank = DOMAIN_TO_RANK.get(dom)
        app, company, _ = RANK_INFO.get(rank, ("?", "?", dom)) if rank else ("?", "?", dom)
        note = NOTES.get(name, "")
        if verdict == "include":
            row = {"Person": name, "Title": title, "LinkedIn URL": li, "Source": src,
                   "Apps": app, "Ranks": str(rank) if rank else "", "Companies": company,
                   "Notes": (f"domain {dom}" + (f"; {note}" if note else ""))}
            merge_into(strict, by_url_s, by_name_s, row,
                       norm_url(li), name.strip().lower() + "|" + dom)
        else:
            row = {"Person": name, "Title": title, "LinkedIn URL": li, "Source": src,
                   "Apps": app, "Ranks": str(rank) if rank else "", "Companies": company,
                   "Notes": reason}
            merge_into(excluded, by_url_e, by_name_e, row,
                       norm_url(li), name.strip().lower() + "|" + dom)
    strict.sort(key=lambda r: (int(r["Ranks"]) if r["Ranks"].isdigit() else 99, r["Person"]))
    excluded.sort(key=lambda r: (int(r["Ranks"]) if r["Ranks"].isdigit() else 99, r["Person"]))
    print(f"strict: {len(strict)} | excluded: {len(excluded)}")
    print("strict by app:", Counter(r["Apps"] for r in strict))
    print("excluded by app:", Counter(r["Apps"] for r in excluded))

    cols = ["Person", "Title", "LinkedIn URL", "Source", "Apps", "Ranks", "Companies", "Notes"]
    with open(OUT / "ranks-76-100-strict-2026-11-13.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader()
        for r in strict: w.writerow(r)
    with open(OUT / "ranks-76-100-excluded-2026-11-13.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader()
        for r in excluded: w.writerow(r)

    top75 = list(csv.DictReader(open(OUT / "top75-strict-buyers-2026-11-13.csv")))
    combo, c_url, c_name = [], {}, {}
    for r in top75 + strict:
        merge_into(combo, c_url, c_name, dict(r),
                   norm_url(r["LinkedIn URL"]),
                   r["Person"].strip().lower() + "|" + (r["Companies"] or ""))
    combo.sort(key=lambda r: (int(r["Ranks"].split(";")[0]) if r["Ranks"].split(";")[0].isdigit() else 99, r["Person"]))
    print(f"top75: {len(top75)} + new: {len(strict)} = combined: {len(combo)}")
    with open(OUT / "top100-strict-buyers-2026-11-13.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader()
        for r in combo: w.writerow(r)
    print("files written")

if __name__ == "__main__":
    main()
