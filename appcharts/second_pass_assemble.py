#!/usr/bin/env python3
"""Assemble second-pass strict/excluded CSVs + rebuilt combined top-100.

Second pass = parent-company / alternate-domain angles + API cuts for domains the
first-pass Clay search already covered. Classifier verdicts come from
strict_filter.py; MANUAL holds manual-review overrides.

Product-line rule applied here (consistent with prior batches: Xbox for
Microsoft, Amazon Music for Amazon Shopping): parent-org people count for the
subsidiary app ONLY when the subsidiary has no separate growth/marketing org
of its own. ByteDance growth counts for CapCut (no separate CapCut growth org
visible; Julia Yan is already multi-app across ByteDance apps). Etsy people do
NOT count for Depop (Depop has its own marketing org + its own paid-media team,
found via depop.com). Binance-exchange people do NOT count for Trust Wallet
(Trust Wallet has its own growth person, Jin Pengcheng).

CRM/operations override rule: the classifier's \bcrm\b / operations exclusions
are overridden ONLY when the title's PRIMARY function (first element) is an
unambiguous paid-media-director title (Freire, Wensley). A specialist-level
title where CRM is half the remit (Leblanc) stays excluded.
"""
import csv, glob, json, sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from strict_filter import classify

OUT = Path("/home/hatch/workspace/appcharts")

RANK_INFO = {
    15: ("CapCut: Photo & Video Editor", "Bytedance Pte. Ltd.", "capcut.com"),
    17: ("Depop - Buy & Sell Clothes", "Depop Limited", "depop.com"),
    24: ("BlinkDrama - Short Dramas", "Atlas Ventures Culture & Technology Limited", "blinkdrama.life"),
    25: ("X", "X Corp.", "x.com"),
    27: ("VIZIO Remote (Official)", "VIZIO, Inc.", "vizio.com"),
    30: ("DealSeek: Coupons & Discounts", "DealSeek LLC", "dealseek.com"),
    38: ("Grok", "X Corp.", "x.ai"),
    39: ("Capital One Shopping: Save Now", "Wikibuy, LLC", "capitaloneshopping.com"),
    41: ("Koupon: Promo Codes & Deals", "Student Outlets Inc", "koupon.ai"),
    42: ("Freecash - Get Paid Real Money", "Almedia Ops UK LTD", "freecash.com"),
    45: ("PayPal - Pay, Send, Save", "PayPal, Inc.", "paypal.com"),
    48: ("Trust: Crypto & Bitcoin Wallet", "DApps Platform Software Services Ltd.", "trustwallet.com"),
    51: ("Discord - Talk, Play, Hang Out", "Discord Inc.", "discord.com"),
    52: ("Bible Chat: Daily Devotional", "Book Vitals Inc.", "thebiblechat.com"),
    55: ("Life360: Family Safety & GPS", "Life360", "life360.com"),
    56: ("OnePay – Mobile Banking", "One Finance, Inc.", "onepay.com"),
    59: ("ReelShort - Stream Drama & TV", "New Leaf Publishing, Inc.", "reelshort.com"),
}
# Domain -> rank. Parent domains map to the subsidiary app they were searched for.
DOMAIN_TO_RANK = {
    "bytedance.com": 15, "capcut.com": 15,
    "etsy.com": 17, "depop.com": 17,
    "blinkdrama.life": 24,
    "x.com": 25,
    "vizio.com": 27,
    "dealseek.com": 30,
    "x.ai": 38,
    "capitaloneshopping.com": 39,
    "koupon.ai": 41,
    "freecash.com": 42,
    "paypal.com": 45,
    "binance.com": 48, "trustwallet.com": 48,
    "discord.com": 51,
    "thebiblechat.com": 52,
    "life360.com": 55,
    "onepay.com": 56,
    "crazymaple.com": 59, "reelshort.com": 59,
}

MANUAL = {
    # --- product-line / function excludes (classifier said include) ---
    "Hongxiao Luo": ("exclude", "wrong product line — Dreamina/Jimeng AI growth at ByteDance, not CapCut"),
    "Menglong Tan": ("exclude", "growth algo/engineering team lead, not media buying"),
    "Qinchi Song": ("exclude", "wrong product line — TikTok Shop e-commerce growth at ByteDance, not CapCut"),
    "Chenyao William": ("exclude", "wrong product line — TTS (TikTok Shop) EMEA growth, not CapCut"),
    "Alyssa Collier": ("exclude", "Etsy marketplace (parent) — wrong product line for Depop; Depop has its own paid-media team"),
    "Abraham Mosqueda": ("exclude", "Etsy marketplace (parent) — wrong product line for Depop; Depop has its own paid-media team"),
    "Brett Wagner": ("exclude", "Etsy marketplace (parent) — wrong product line for Depop; Depop has its own paid-media team"),
    "Maya W.": ("exclude", "Etsy marketplace (parent) — wrong product line for Depop; Depop has its own paid-media team"),
    "Gabe Trumbo": ("exclude", "Etsy marketplace (parent) — wrong product line for Depop; Depop has its own paid-media team"),
    "Thomas Escourrou": ("exclude", "Etsy marketplace (parent) — VP Product, Growth; wrong product line for Depop"),
    "Steve Bonino": ("exclude", "Etsy marketplace (parent) — wrong product line for Depop; Depop has its own paid-media team"),
    "Humberto Busto": ("exclude", "Etsy marketplace (parent) — wrong product line for Depop; Depop has its own paid-media team"),
    "Daniel Campbell": ("exclude", "Etsy marketplace (parent) — wrong product line for Depop; Depop has its own paid-media team"),
    "Melissa Sacks": ("exclude", "Etsy marketplace (parent) — wrong product line for Depop; Depop has its own paid-media team"),
    "Naveen C T": ("exclude", "Binance exchange (parent) — wrong product line for Trust Wallet"),
    "Nuaman Khan": ("exclude", "Binance exchange (parent) — wrong product line for Trust Wallet"),
    "Victoria C.": ("exclude", "Binance exchange (parent) — wrong product line for Trust Wallet"),
    "Alexey Makarov": ("exclude", "Binance exchange (parent) — wrong product line for Trust Wallet"),
    "Anka Tsintsadze": ("exclude", "Binance exchange (parent) — wrong product line for Trust Wallet"),
    "Ewelina Pendino": ("exclude", "Binance exchange (parent) — app growth for the Binance app, not Trust Wallet"),
    "Daria Holynska": ("exclude", "Binance exchange (parent) — wrong product line for Trust Wallet"),
    "Jesus Carreño": ("exclude", "Binance exchange (parent) — wrong product line for Trust Wallet"),
    "Lei S.": ("exclude", "Binance exchange (parent) — wrong product line for Trust Wallet"),
    "Jorge Oseguera": ("exclude", "Binance exchange (parent) — wrong product line for Trust Wallet"),
    "Jones Leung": ("exclude", "Binance exchange (parent) — wrong product line for Trust Wallet"),
    "Jordelia Tan": ("exclude", "Binance exchange (parent) — wrong product line for Trust Wallet"),
    "Karla Salazar Carbonell": ("exclude", "Binance exchange (parent) — wrong product line for Trust Wallet"),
    "Basant Abdalla": ("exclude", "Binance exchange (parent) — wrong product line for Trust Wallet"),
    "Dani Posser": ("exclude", "Binance exchange (parent) — wrong product line for Trust Wallet"),
    "Amil Roshan Mukadam": ("exclude", "Binance exchange (parent) — paid media creatives for Binance, not Trust Wallet"),
    "Suphatthana Kanjanawibool": ("exclude", "Binance exchange (parent) — wrong product line for Trust Wallet"),
    "Jhorman Muñoz": ("exclude", "Binance exchange (parent) — wrong product line for Trust Wallet"),
    "Jalim Bauyrzhan": ("exclude", "Binance exchange (parent) — wrong product line for Trust Wallet"),
    "Laura Zachrau": ("exclude", "strategy role (Strategic Growth Manager)"),
    "Clare Manser": ("exclude", "strategy role (Strategic Growth Manager)"),
    "Jimmy Harrington": ("exclude", "strategic partnerships & growth (partnerships/strategy), not media buying"),
    "John Riester": ("exclude", "strategic partnerships & growth (partnerships/strategy), not media buying"),
    "Ashley Goodwin": ("exclude", "field growth (field/events), not media buying"),
    "Emma Stellwagen": ("exclude", "field growth manager, not media buying"),
    "Helena Griffiths": ("exclude", "community growth lead (organic/community), not media buying"),
    # --- overrides of classifier excludes (include) ---
    "Fernando Freire": ("include", "Paid Media Director — classifier excluded via operations rule; overridden: paid media is the core function"),
    "Jack Wensley": ("include", "Director, Paid Media & CRM — classifier excluded via CRM rule; overridden: paid media is the core function"),
}
NOTES = {
    "Julia Yan": "domain bytedance.com; ByteDance-level growth (product line unconfirmed — may cover CapCut among ByteDance apps)",
    "Virginia Zhu": "domain bytedance.com; ByteDance-level growth (product line unconfirmed — may cover CapCut among ByteDance apps)",
    "Mengwei Liu": "domain bytedance.com; ByteDance-level growth (product line unconfirmed — may cover CapCut among ByteDance apps)",
    "Alicia Shan": "domain bytedance.com; ByteDance-level growth (product line unconfirmed — may cover CapCut among ByteDance apps)",
    "Xiaoyun Zhu": "domain bytedance.com; Growth Marketing Creative Director (creative qualifier — leads creative for growth marketing)",
    "Justin Zhu": "domain bytedance.com; Head of Digital Media — Growth Marketing/Sports Marketing (sports qualifier)",
    "Abigail Chang": "domain bytedance.com; Creative Manager, Global User Growth Marketing (creative qualifier)",
    "Qi Zhao": "domain bytedance.com; ByteDance-level growth (product line unconfirmed — may cover CapCut among ByteDance apps)",
    "Wang Cecilia": "domain bytedance.com; ByteDance-level growth (product line unconfirmed — may cover CapCut among ByteDance apps)",
    "Chen Xue": "domain bytedance.com; ByteDance-level growth (product line unconfirmed — may cover CapCut among ByteDance apps)",
    "Christopher Everett": "bare 'Growth Manager' title at xAI (Grok's maker) — thin, but the classifier's growth-manager pattern fires",
    "Carlton van Putten": "Sr. Director Growth, Payment Services & Crypto (PayPal's core payments business)",
    "Shalaka Kathapurkar": "VP Growth and Commercialization — PayPal Checkout (commercialization qualifier)",
    "Rui Jin": "Founders fallback — tiny company (12 employees), founders own growth spend (Liam-endorsed); not a strict title match",
    "Michael S.": "Founders fallback — tiny company (12 employees), founders own growth spend (Liam-endorsed); not a strict title match",
}
FOUNDERS_FALLBACK = {"Rui Jin", "Michael S."}

def norm_url(u):
    return (u or "").rstrip("/").lower()

def collect():
    cands = []
    d = json.load(open(OUT / "clay-batch-1-second-pass-2026-11-13.json"))
    inner = json.loads(d["content"][0]["text"])
    attrib = {}
    for c in inner.get("contacts", []):
        attrib[c.get("name")] = c.get("companyIdentifier") or "?"
    for c in inner.get("contacts", []):
        cands.append((c.get("name"), c.get("latest_experience_title") or "",
                      c.get("url") or "", "Clay", attrib.get(c.get("name"), "?")))
    d = json.load(open(OUT / "clay-second-pass-founders-2026-11-13.json"))
    inner = json.loads(d["content"][0]["text"])
    for c in inner.get("contacts", []):
        cands.append((c.get("name"), c.get("latest_experience_title") or "",
                      c.get("url") or "", "Clay (founders fallback)",
                      c.get("companyIdentifier") or "?"))
    for fn in sorted(glob.glob(str(OUT / "getprospect-second-pass-*-2026-11-13.json"))):
        g = json.load(open(fn))
        dom = Path(fn).name.split("getprospect-second-pass-")[1].rsplit("-2026-11-13.json", 1)[0].replace("_", ".").replace("-p2", "")
        for p in g.get("data", []):
            pos = p.get("primary_position") or {}
            cands.append((p.get("full_name"), pos.get("job_title") or "",
                          p.get("linkedin_url") or "", "GetProspect", dom))
    for fn in sorted(glob.glob(str(OUT / "prospeo-second-pass-*-2026-11-13.json"))):
        try:
            d = json.load(open(fn))
        except Exception:
            continue
        if d.get("error"):
            continue
        dom = Path(fn).name.split("prospeo-second-pass-")[1].rsplit("-2026-11-13.json", 1)[0].replace("_", ".").replace("-p2", "")
        for r in d.get("results", []):
            p = r["person"]
            cands.append((p.get("full_name"), p.get("current_job_title") or "",
                          p.get("linkedin_url") or "", "Prospeo", dom))
    return cands

def merge_into(store, by_url, by_name, row, key_url, key_name, merge_apps=False):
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
    src_tokens = [s for s in target["Source"].split("; ") if s]
    for tok in row["Source"].split("; "):
        if tok and tok not in src_tokens:
            src_tokens.append(tok)
    target["Source"] = "; ".join(src_tokens)
    if len(row["Title"]) > len(target["Title"]):
        target["Title"] = row["Title"]
        target["LinkedIn URL"] = row["LinkedIn URL"] or target["LinkedIn URL"]
    for bit in row["Notes"].split("; "):
        if bit and bit not in target["Notes"].split("; "):
            target["Notes"] = (target["Notes"] + "; " + bit) if target["Notes"] else bit
    if merge_apps:
        for col in ("Apps", "Ranks", "Companies"):
            for bit in row[col].split("; "):
                if bit and bit not in target[col].split("; "):
                    target[col] = (target[col] + "; " + bit) if target[col] else bit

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
    with open(OUT / "second-pass-strict-2026-11-13.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader()
        for r in strict: w.writerow(r)
    with open(OUT / "second-pass-excluded-2026-11-13.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader()
        for r in excluded: w.writerow(r)

    top100 = list(csv.DictReader(open(OUT / "top100-strict-buyers-2026-11-13.csv")))
    combo, c_url, c_name = [], {}, {}
    for r in top100 + strict:
        merge_into(combo, c_url, c_name, dict(r),
                   norm_url(r["LinkedIn URL"]),
                   r["Person"].strip().lower() + "|" + (r["Companies"] or ""),
                   merge_apps=True)
    combo.sort(key=lambda r: (int(r["Ranks"].split(";")[0]) if r["Ranks"].split(";")[0].isdigit() else 99, r["Person"]))
    print(f"top100: {len(top100)} + new: {len(strict)} = combined: {len(combo)}")
    with open(OUT / "top100-strict-buyers-2026-11-13.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader()
        for r in combo: w.writerow(r)
    print("files written")

if __name__ == "__main__":
    main()
