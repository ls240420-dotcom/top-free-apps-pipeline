#!/usr/bin/env python3
"""Run Hunter find-email over hunter-batch2-2026-11-22.csv (41 BlitzAPI misses).

Spends the 41 Hunter Free credits that reset on 2026-11-24; misses are free,
a found email costs 1 credit. Sequential client calls, one per person.
Writes hunter-batch2-results-2026-11-22.json/.csv next to the input.
"""
import csv
import json
import subprocess
import time

APPCHARTS = "/home/hatch/workspace/appcharts"
CLIENT = "/home/hatch/workspace/custom-connectors/custom.hunter/bin/client.py"
IN_CSV = f"{APPCHARTS}/hunter-batch2-2026-11-22.csv"
OUT_JSON = f"{APPCHARTS}/hunter-batch2-results-2026-11-22.json"
OUT_CSV = f"{APPCHARTS}/hunter-batch2-results-2026-11-22.csv"


def run_client(*args):
    proc = subprocess.run(
        ["python3", CLIENT, *args], capture_output=True, text=True, timeout=120
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or f"client exited {proc.returncode}")
    return json.loads(proc.stdout)


def main():
    with open(IN_CSV) as f:
        people = list(csv.DictReader(f))
    results = []
    for p in people:
        name = p["Person"]
        domain = p["Domain"]
        try:
            resp = run_client("find-email", "--domain", domain, "--full-name", name)
        except Exception as e:
            results.append({**p, "email": "", "score": "", "verification_status": "",
                            "verification_date": "", "error": str(e), "http_status": ""})
            print(f"ERROR {name} @{domain}: {e}", flush=True)
            continue
        data = resp.get("data", {}) or {}
        email = data.get("email", "") or ""
        results.append({**p, "email": email, "score": data.get("score", ""),
                        "verification_status": data.get("verification_status", ""),
                        "verification_date": data.get("verification_date", "") or data.get("verificationDate", ""),
                        "error": "", "http_status": resp.get("http_status", "")})
        print(f"{name} @{domain}: {email or '(miss)'}", flush=True)
        time.sleep(1)

    with open(OUT_JSON, "w") as f:
        json.dump(results, f, indent=2)
    with open(OUT_CSV, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["Person", "Title", "App", "Domain", "LinkedIn URL",
                                          "email", "score", "verification_status",
                                          "verification_date", "error", "http_status"])
        w.writeheader()
        w.writerows(results)
    found = [r for r in results if r["email"]]
    print(f"FOUND {len(found)}/{len(results)}")
    for r in found:
        print(f"  {r['Person']} <{r['email']}> score={r['score']} status={r['verification_status']}")


if __name__ == "__main__":
    main()
