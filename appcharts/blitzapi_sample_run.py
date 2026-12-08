#!/usr/bin/env python3
"""Run BlitzAPI Find Work Email over a people CSV, one call per person.

Usage: python3 blitzapi_sample_run.py <people_csv> <out_json> <out_csv>
People CSV columns: Person, Title, Apps, LinkedIn URL.
Sequential calls with a 1s gap (free-trial limit is 5 req/s). A hit costs
1 record; a miss costs 0. Raw responses go to out_json; a flat summary
goes to out_csv.
"""

import csv
import json
import sys
import time

sys.path.insert(0, "/home/hatch/workspace/custom-connectors/custom.blitzapi/bin")
import client as blitz


def main():
    people_csv, out_json, out_csv = sys.argv[1], sys.argv[2], sys.argv[3]
    people = list(csv.DictReader(open(people_csv)))
    results = []
    for i, person in enumerate(people):
        name = person["Person"]
        url = person["LinkedIn URL"]
        try:
            response = blitz.call("/v2/enrichment/email", {"person_linkedin_url": url})
            error = None
        except Exception as exc:  # noqa: BLE001 - record and continue
            response = None
            error = str(exc)
        found = bool(response and response.get("found"))
        email = response.get("email") if response else None
        fair = response.get("fair_usage") if response else None
        records_used = fair.get("records_used") if fair else None
        results.append({
            "person": name,
            "title": person.get("Title", ""),
            "app": person.get("Apps", "").split(";")[0].strip(),
            "linkedin_url": url,
            "found": found,
            "email": email,
            # BlitzAPI only ever returns verified work emails (live
            # mail-server verification, never pattern-guessed); the
            # response carries no separate verification-status field.
            "verified": "verified" if found else "n/a (not found)",
            "records_used": records_used,
            "error": error,
            "raw": response,
        })
        print(f"[{i+1}/{len(people)}] {name}: "
              f"{'FOUND ' + email if found else ('ERROR ' + error if error else 'not found')}"
              f" (records_used={records_used})")
        time.sleep(1)
    with open(out_json, "w") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    with open(out_csv, "w", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=["Person", "Title", "App", "LinkedIn URL", "Email", "Verified?", "Records used"]
        )
        writer.writeheader()
        for r in results:
            writer.writerow({
                "Person": r["person"], "Title": r["title"], "App": r["app"],
                "LinkedIn URL": r["linkedin_url"], "Email": r["email"] or "",
                "Verified?": r["verified"], "Records used": r["records_used"],
            })
    found_n = sum(1 for r in results if r["found"])
    used = sum(r["records_used"] or 0 for r in results)
    print(f"done: {found_n}/{len(results)} found, {used} records used")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
