#!/usr/bin/env python3
"""Run the GetProspect email-reveal sample: 20 BlitzAPI misses whose
GetProspect search records flag email.status valid. Person 1 was already
enriched interactively (response in /tmp/gp-test1.json) and is folded in.
Calls the connector client sequentially, one enrich per person, by
GetProspect id. Stops at the 20 in the sample file.
"""
import csv
import json
import glob
import re
import subprocess
import sys
import time

APPCHARTS = "/home/hatch/workspace/appcharts"
CLIENT = "/home/hatch/workspace/custom-connectors/custom.getprospect/bin/client.py"
SAMPLE = f"{APPCHARTS}/getprospect-reveal-sample-2026-11-21.csv"
OUT_JSON = f"{APPCHARTS}/getprospect-reveal-sample-results-2026-11-21.json"
OUT_CSV = f"{APPCHARTS}/getprospect-reveal-sample-results-2026-11-21.csv"


def slug(url):
    m = re.search(r"linkedin\.com/in/([^/?#]+)", url or "")
    return m.group(1).lower() if m else ""


def id_map(want_slugs):
    found = {}
    for path in glob.glob(f"{APPCHARTS}/getprospect-*.json"):
        if "reveal-sample" in path:
            continue
        try:
            data = json.load(open(path))
        except Exception:
            continue

        def walk(o):
            if isinstance(o, dict):
                url = o.get("linkedin_url")
                if url and slug(url) in want_slugs and o.get("id"):
                    found[slug(url)] = o["id"]
                for v in o.values():
                    walk(v)
            elif isinstance(o, list):
                for v in o:
                    walk(v)

        walk(data)
    return found


def run_client(*args):
    proc = subprocess.run(
        ["python3", CLIENT, *args], capture_output=True, text=True, timeout=180
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or f"client exited {proc.returncode}")
    return json.loads(proc.stdout)


def enrich(pid):
    """One enrich call, following the documented 'searching' retry once."""
    resp = run_client("enrich-person", "--id", pid)
    email = (resp.get("data") or {}).get("email") or {}
    tries = 0
    while email.get("status") == "searching" and tries < 2:
        wait = email.get("retry_after") or 30
        print(f"  status searching, waiting {wait}s", flush=True)
        time.sleep(wait)
        resp = run_client("enrich-person", "--id", pid)
        email = (resp.get("data") or {}).get("email") or {}
        tries += 1
    return resp


def main():
    sample = list(csv.DictReader(open(SAMPLE)))
    ids = id_map({slug(r["LinkedIn URL"]) for r in sample})

    credits_before = run_client("credits")["data"]["email_search"]["available"]
    print(f"email_search credits before: {credits_before}", flush=True)

    results = []
    for i, row in enumerate(sample, 1):
        person = row["Person"]
        pid = ids.get(slug(row["LinkedIn URL"]))
        entry = {
            "person": person,
            "title": row["Title"],
            "apps": row["Apps"],
            "linkedin_url": row["LinkedIn URL"],
            "getprospect_id": pid,
        }
        try:
            if i == 1:
                resp = json.load(open("/tmp/gp-test1.json"))
                print(f"[{i}/20] {person}: folded in interactive call", flush=True)
            else:
                if not pid:
                    raise RuntimeError("no GetProspect id found in raw search files")
                resp = enrich(pid)
                print(f"[{i}/20] {person}: done", flush=True)
            entry["response"] = resp
        except Exception as error:
            entry["error"] = str(error)
            print(f"[{i}/20] {person}: ERROR {error}", flush=True)
        results.append(entry)
        if i > 1:
            time.sleep(1)

    credits_after = run_client("credits")["data"]["email_search"]["available"]
    print(f"email_search credits after: {credits_after}", flush=True)

    with open(OUT_JSON, "w") as f:
        json.dump({
            "credits_before": credits_before,
            "credits_after": credits_after,
            "results": results,
        }, f, ensure_ascii=False, indent=2)

    with open(OUT_CSV, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Person", "Title", "Apps", "LinkedIn URL", "Email",
                    "Email Status", "Credits Used", "Company Domain",
                    "Domain Match"])
        for e in results:
            resp = e.get("response") or {}
            data = resp.get("data") or {}
            email = data.get("email") or {}
            address = email.get("address") or ""
            status = email.get("status") or ("error" if e.get("error") else "")
            company = ((data.get("primary_position") or {}).get("company") or {})
            company_domain = (company.get("website") or "").lower().removeprefix("www.")
            email_domain = address.rsplit("@", 1)[-1].lower() if "@" in address else ""
            match = ""
            if email_domain and company_domain:
                match = "yes" if email_domain == company_domain else "MISMATCH"
            w.writerow([e["person"], e["title"], e["apps"], e["linkedin_url"],
                        address, status, 1 if address else 0,
                        company_domain, match])
    print(f"wrote {OUT_JSON} and {OUT_CSV}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
