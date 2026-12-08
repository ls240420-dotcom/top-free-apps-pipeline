#!/usr/bin/env python3
"""Second-pass Prospeo title searches (1 credit/page) for the 17 second-pass apps.

1 page per domain with the wide title boolean. 15 domains = max 15 credits.
Skipped: etsy.com, binance.com (parent-org people are wrong product line for
Depop/Trust Wallet — Etsy buys for Etsy, Binance buys for the exchange);
freecash.com (1 employee — Clay founders query is the angle, not Prospeo);
thebiblechat.com (GetProspect already found its only growth person).
Saves raw JSON per domain to prospeo-second-pass-<domain>-2026-11-13.json.
"""
import json, subprocess, time
from pathlib import Path

CLIENT = "/home/hatch/workspace/custom-connectors/custom.prospeo/bin/client.py"
OUT = Path("/home/hatch/workspace/appcharts")
TITLE = "('growth' OR 'user acquisition' OR 'paid media' OR 'performance marketing')"
DOMAINS = [
    "paypal.com", "x.com", "discord.com", "life360.com", "vizio.com",
    "onepay.com", "dealseek.com", "koupon.ai", "trustwallet.com",
    "reelshort.com", "blinkdrama.life", "depop.com", "x.ai",
    "bytedance.com", "crazymaple.com",
]

for dom in DOMAINS:
    fn = OUT / f"prospeo-second-pass-{dom.replace('.', '_')}-2026-11-13.json"
    proc = subprocess.run(
        ["python3", CLIENT, "search-person", "--website", dom,
         "--page", "1", "--title-boolean", TITLE],
        capture_output=True, text=True, timeout=120)
    fn.write_text(proc.stdout)
    if proc.returncode != 0:
        print(f"== {dom}: ERROR rc={proc.returncode}: {proc.stderr.strip()[:200]}")
        continue
    try:
        d = json.loads(proc.stdout)
    except json.JSONDecodeError:
        print(f"== {dom}: ERROR non-JSON output")
        continue
    if d.get("error"):
        print(f"== {dom}: {d.get('error')} (no credit spent)")
        continue
    results = d.get("results", [])
    pg = d.get("pagination", {})
    print(f"== {dom}: {len(results)} people (total {pg.get('total_count')}, {pg.get('total_page')} pages)")
    for r in results:
        p = r.get("person", {})
        print(f"    {p.get('full_name')} | {p.get('current_job_title') or '?'} | {p.get('linkedin_url') or ''}")
    time.sleep(2)
print("done")
