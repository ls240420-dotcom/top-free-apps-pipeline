#!/usr/bin/env python3
"""Full BlitzAPI Find Work Email run over the distinct-buyer universe.

Usage: python3 blitzapi_full_run.py <people_csv> <out_json> <out_csv>
People CSV columns: Person, Title, Apps, LinkedIn URL.

Sequential calls, 1s gap (limit is 5 req/s). A hit costs 1 record, a
miss costs 0. One retry after 5s on a transport/provider error, then the
failure is recorded and the run moves on. Progress is checkpointed to
<out_json>.part.jsonl after every call, so a restart resumes by skipping
people already attempted (pass --resume to use the checkpoint).

Records floor: the run stops before a call if the last known
records_remaining minus the people still to attempt would drop below 50.
"""

import argparse
import csv
import json
import sys
import time

sys.path.insert(0, "/home/hatch/workspace/custom-connectors/custom.blitzapi/bin")
import client as blitz

FLOOR = 50


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("people_csv")
    parser.add_argument("out_json")
    parser.add_argument("out_csv")
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()

    people = list(csv.DictReader(open(args.people_csv)))
    checkpoint = args.out_json + ".part.jsonl"
    done = {}
    if args.resume:
        try:
            with open(checkpoint) as f:
                for line in f:
                    rec = json.loads(line)
                    done[rec["linkedin_url"]] = rec
            print(f"resuming: {len(done)} already attempted")
        except FileNotFoundError:
            pass

    results = [done[u] for u in done]
    remaining_records = None
    stopped_early = None

    with open(checkpoint, "a") as ckpt:
        for i, person in enumerate(people):
            url = person["LinkedIn URL"]
            if url in done:
                continue
            left = len(people) - i  # people still to attempt, incl. this one
            if remaining_records is not None and remaining_records - left < FLOOR:
                stopped_early = (
                    f"records floor: {remaining_records} remaining, {left} people "
                    f"left, would drop below {FLOOR} — stopping"
                )
                print(stopped_early)
                break
            name = person["Person"]
            response, error = None, None
            for attempt in (1, 2):
                try:
                    response = blitz.call(
                        "/v2/enrichment/email", {"person_linkedin_url": url})
                    error = None
                    break
                except Exception as exc:  # noqa: BLE001 - record and continue
                    error = str(exc)
                    if attempt == 1:
                        print(f"  retrying {name} after error: {error}")
                        time.sleep(5)
            found = bool(response and response.get("found"))
            email = response.get("email") if response else None
            fair = response.get("fair_usage") if response else None
            records_used = fair.get("records_used") if fair else None
            if fair and fair.get("records_remaining") is not None:
                remaining_records = fair["records_remaining"]
            # primary email's company (for the domain-flag check later)
            company_li = None
            if response and response.get("all_emails"):
                for e in response["all_emails"]:
                    if e.get("email") == email:
                        company_li = e.get("company_linkedin_url")
                        break
            rec = {
                "person": name,
                "title": person.get("Title", ""),
                "apps": person.get("Apps", ""),
                "linkedin_url": url,
                "found": found,
                "email": email,
                "verified": "verified" if found else "n/a (not found)",
                "records_used": records_used,
                "email_company_linkedin_url": company_li,
                "error": error,
                "raw": response,
            }
            results.append(rec)
            ckpt.write(json.dumps(rec, ensure_ascii=False) + "\n")
            ckpt.flush()
            print(f"[{len(results)}/{len(people)}] {name}: "
                  f"{'FOUND ' + email if found else ('ERROR ' + error if error else 'not found')}"
                  f" (records_used={records_used}, remaining={remaining_records})")
            time.sleep(1)

    with open(args.out_json, "w") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    with open(args.out_csv, "w", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=["Person", "Title", "Apps", "LinkedIn URL", "Email",
                           "Verified?", "Records used"])
        writer.writeheader()
        for r in results:
            writer.writerow({
                "Person": r["person"], "Title": r["title"], "Apps": r["apps"],
                "LinkedIn URL": r["linkedin_url"], "Email": r["email"] or "",
                "Verified?": r["verified"], "Records used": r["records_used"],
            })
    found_n = sum(1 for r in results if r["found"])
    used = sum(r["records_used"] or 0 for r in results)
    errors = sum(1 for r in results if r["error"])
    print(f"done: {found_n}/{len(results)} found, {used} records used, "
          f"{errors} errors, remaining={remaining_records}")
    if stopped_early:
        print(f"STOPPED EARLY: {stopped_early}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
