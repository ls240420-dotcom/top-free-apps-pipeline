#!/usr/bin/env python3
"""Enrich developer HQ country via Wikidata (free, no key, no signup).

Method: for each developer, search Wikidata by name (legal suffixes stripped),
accept the candidate whose official website (P856) matches the developer URL
or whose label matches the developer name — restricted to organisation entities
(P31 business/organisation/company). Read HQ (P159) -> country (P17, preferred
rank, sovereign state). If the entity has no HQ, fall back one level to the
parent organisation (P749) and use its HQ.

Join keys come from the AppGoblin enrichment store: Developer + Developer URL.
Tested 2026-11-15 on the top 30 developers: 17/30 clean; org filter + parent
fallback expected to take it to ~23/30. Remaining gaps are small studios not on
Wikidata (Atlas/BlinkDrama, DealSeek, Triumph Arcade, Wikibuy, Freecash) and
entities with no HQ and no parent (Koupon, Partiful).

Caveat: Wikidata HQ is sometimes the legal domicile, not the operating HQ
(e.g. TikTok Limited -> George Town, Cayman Islands; Vinted Limited -> London,
while Crunchbase lists Vilnius). Cross-check Tier A manually.
"""
import csv
import json
import re
import sys
import time
import urllib.parse
import urllib.request

UA = {"User-Agent": "Muse-HQ-enrich/1.0 (research; contact@example.com)"}
ORG_QIDS = {"Q4830453", "Q43229", "Q783794", "Q6881511"}  # business, organisation, company, enterprise

def get_json(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)

def search_entities(name, limit=5):
    q = urllib.parse.urlencode({
        "action": "wbsearchentities", "search": name, "language": "en",
        "type": "item", "limit": limit, "format": "json",
    })
    return get_json(f"https://www.wikidata.org/w/api.php?{q}").get("search", [])

def entity_json(qid):
    return get_json(f"https://www.wikidata.org/wiki/Special:EntityData/{qid}.json")["entities"][qid]

def claims(ent, prop):
    return [c["mainsnak"]["datavalue"]["value"]
            for c in ent.get("claims", {}).get(prop, [])
            if c.get("mainsnak", {}).get("datavalue")]

def claims_ranked(ent, prop):
    return [(c["mainsnak"]["datavalue"]["value"], c.get("rank", "normal"))
            for c in ent.get("claims", {}).get(prop, [])
            if c.get("mainsnak", {}).get("datavalue")]

def reg_domain(host):
    parts = host.split(".")
    return ".".join(parts[-2:]) if len(parts) >= 2 else host

SUFFIX = re.compile(
    r"\b(inc\.?|llc|ltd\.?|limited|corp\.?|corporation|pbc|co\.?|company|pte\.?\s*ltd\.?|aps|fz-llc|fz\.?|gmbh|s\.a\.?|b\.v\.?|n\.v\.?)\b\.?",
    re.I)

def strip_legal(name):
    n = SUFFIX.sub("", name)
    n = re.sub(r"\s+", " ", n).strip(" ,.")
    return n or name

def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())

def is_org(ent):
    p31 = [v["id"] if isinstance(v, dict) else str(v) for v in claims(ent, "P31")]
    return not p31 or bool(set(p31) & ORG_QIDS)

def is_sovereign_state(qid):
    try:
        ent = entity_json(qid)
        return any((v.get("id") if isinstance(v, dict) else v) == "Q3624078"
                   for v in claims(ent, "P31"))
    except Exception:
        return False

def pick_country(hq_ent):
    vals = claims_ranked(hq_ent, "P17")
    if not vals:
        return None
    pref = [v for v, r in vals if r == "preferred"]
    pool = pref or [v for v, r in vals]
    ids = [v["id"] if isinstance(v, dict) else str(v) for v in pool]
    for c in ids:
        if is_sovereign_state(c):
            ent = entity_json(c)
            return ent.get("labels", {}).get("en", {}).get("value", c)
    ent = entity_json(ids[0])
    return ent.get("labels", {}).get("en", {}).get("value", ids[0])

def resolve_hq(ent):
    """Return (hq_label, country, via_parent) or (None, None, False)."""
    for via_parent, target in [(False, ent)]:
        hqs = claims(target, "P159")
        if hqs:
            hq = hqs[0]
            hq_qid = hq["id"] if isinstance(hq, dict) else None
            if not hq_qid:
                return str(hq), None, via_parent
            hq_ent = entity_json(hq_qid)
            hq_label = hq_ent.get("labels", {}).get("en", {}).get("value", hq_qid)
            return hq_label, pick_country(hq_ent), via_parent
    parents = claims(ent, "P749")
    if parents:
        p = parents[0]
        p_qid = p["id"] if isinstance(p, dict) else None
        if p_qid:
            p_ent = entity_json(p_qid)
            hqs = claims(p_ent, "P159")
            if hqs:
                hq = hqs[0]
                hq_qid = hq["id"] if isinstance(hq, dict) else None
                if not hq_qid:
                    return str(hq), None, True
                hq_ent = entity_json(hq_qid)
                hq_label = hq_ent.get("labels", {}).get("en", {}).get("value", hq_qid)
                return hq_label, pick_country(hq_ent), True
    return None, None, False

def lookup(dev, host):
    base = strip_legal(dev)
    queries = [dev] if dev != base else []
    queries.append(base)
    cands_all = []
    for q in queries:
        try:
            for cand in search_entities(q):
                if cand["id"] not in [c["id"] for c in cands_all]:
                    cands_all.append(cand)
        except Exception:
            pass
    tried = []
    for mode in ("website", "name"):
        for cand in cands_all:
            label = cand.get("label", cand["id"])
            if label not in tried:
                tried.append(label)
            try:
                ent = entity_json(cand["id"])
            except Exception:
                continue
            time.sleep(0.05)
            if not is_org(ent):
                continue
            sites = claims(ent, "P856")
            site_hit = bool(host) and any(host in s or reg_domain(host) in s for s in sites)
            name_hit = norm(base) and (norm(base) in norm(label) or norm(label) in norm(base))
            if (mode == "website" and site_hit) or (mode == "name" and name_hit):
                hq_label, country, via_parent = resolve_hq(ent)
                return {
                    "developer": dev, "entity": label, "via": mode,
                    "hq": hq_label, "country": country,
                    "via_parent": via_parent, "tried": tried,
                }
    return {"developer": dev, "entity": None, "via": None,
            "hq": None, "country": None, "via_parent": False, "tried": tried}

if __name__ == "__main__":
    infile = sys.argv[1] if len(sys.argv) > 1 else \
        "/home/hatch/workspace/appcharts/top1370-enriched-2026-11-15.csv"
    limit = int(sys.argv[2]) if len(sys.argv) > 2 else 30
    devs, seen = [], set()
    with open(infile) as f:
        for row in csv.DictReader(f):
            dev = row["Developer"]
            if dev in seen:
                continue
            seen.add(dev)
            host = row["Developer URL"].strip().lower()
            host = host.replace("https://", "").replace("http://", "").split("/")[0]
            if host.startswith("www."):
                host = host[4:]
            devs.append((dev, host))
            if len(devs) >= limit:
                break
    n = 0
    out = csv.writer(sys.stdout)
    out.writerow(["Developer", "Entity", "Match", "HQ", "Country", "ViaParent"])
    for dev, host in devs:
        r = lookup(dev, host)
        out.writerow([dev, r["entity"] or "", r["via"] or "",
                      r["hq"] or "", r["country"] or "",
                      "yes" if r["via_parent"] else ""])
        if r["country"]:
            n += 1
        time.sleep(0.05)
    print(f"# Matched {n}/{len(devs)} developers with HQ country", file=sys.stderr)
