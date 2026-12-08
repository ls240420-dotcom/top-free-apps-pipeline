#!/usr/bin/env python3
"""Second-pass GetProspect title searches (free) for the 17 second-pass apps.

One page (25) per domain with the wide title boolean; page 2 only where page 1
returns a full 25. Saves raw JSON per domain to
getprospect-second-pass-<domain>-2026-11-13.json.
"""
import json, subprocess, time
from pathlib import Path

CLIENT = "/home/hatch/workspace/custom-connectors/custom.getprospect/bin/client.py"
OUT = Path("/home/hatch/workspace/appcharts")
TITLE = "('growth' OR 'user acquisition' OR 'paid media' OR 'performance marketing')"
DOMAINS = [
    "x.com", "paypal.com", "discord.com", "life360.com", "onepay.com",
    "vizio.com", "dealseek.com", "freecash.com", "koupon.ai",
    "trustwallet.com", "reelshort.com", "thebiblechat.com",
    "blinkdrama.life", "depop.com", "x.ai", "crazymaple.com",
    "bytedance.com", "etsy.com", "binance.com",
]

def run(dom, page):
    fn = OUT / f"getprospect-second-pass-{dom.replace('.', '_')}{'-p2' if page == 2 else ''}-2026-11-13.json"
    proc = subprocess.run(
        ["python3", CLIENT, "search-people", "--domain", dom,
         "--title-boolean", TITLE, "--page", str(page), "--per-page", "25"],
        capture_output=True, text=True, timeout=120)
    fn.write_text(proc.stdout)
    if proc.returncode != 0:
        print(f"  {dom} p{page}: ERROR rc={proc.returncode}: {proc.stderr.strip()[:200]}")
        return 0
    try:
        d = json.loads(proc.stdout)
    except json.JSONDecodeError:
        print(f"  {dom} p{page}: ERROR non-JSON output")
        return 0
    people = d.get("data", [])
    print(f"  {dom} p{page}: {len(people)} people" + (f" (total {d.get('metadata', {}).get('pagination', {}).get('total_count')})" if d.get("metadata") else ""))
    for p in people:
        pos = p.get("primary_position") or {}
        print(f"      {p.get('full_name')} | {pos.get('job_title') or '?'} | {p.get('linkedin_url') or ''}")
    return len(people)

for dom in DOMAINS:
    print(f"== {dom} ==")
    n = run(dom, 1)
    if n == 25:
        time.sleep(2)
        run(dom, 2)
    time.sleep(2)
print("done")
