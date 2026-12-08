#!/usr/bin/env python3
"""GetProspect title sweep across top-100 domains (Nov 16, 2026).

Sequential, free search only. Cap 3 pages/domain. Resume-capable: skips
pages whose raw file already exists. Logs to getprospect-sweep-log-2026-11-16.txt.
"""
import json, os, subprocess, sys, time

DOMAINS_FILE = os.path.expanduser('~/workspace/appcharts/getprospect-sweep-domains-2026-11-16.json')
OUT_PREFIX = os.path.expanduser('~/workspace/appcharts/getprospect-sweep-2026-11-16-')
LOG_FILE = os.path.expanduser('~/workspace/appcharts/getprospect-sweep-log-2026-11-16.txt')
CLIENT = os.path.expanduser('~/workspace/custom-connectors/custom.getprospect/bin/client.py')
TITLE_BOOLEAN = "('growth' OR 'user acquisition' OR 'paid media' OR 'performance marketing')"
MAX_PAGES = 3
SLEEP_S = 3

def log(msg):
    line = f"{time.strftime('%H:%M:%S')} {msg}"
    print(line, flush=True)
    with open(LOG_FILE, 'a') as f:
        f.write(line + '\n')

def run_page(domain, page):
    fn = OUT_PREFIX + domain.replace('.', '-') + f'-p{page}.json'
    if os.path.exists(fn):
        return ('skipped', fn)
    cmd = ['python3', CLIENT, 'search-people', '--domain', domain,
           '--page', str(page), '--per-page', '25', '--title-boolean', TITLE_BOOLEAN]
    for attempt in (1, 2):
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            out = (r.stdout or '').strip()
            if r.returncode == 0 and out.startswith('{'):
                d = json.loads(out)
                with open(fn, 'w') as f:
                    f.write(out)
                if d.get('success'):
                    return ('ok', fn, d)
                return ('api_error', fn, d)
            log(f'  {domain} p{page} attempt {attempt}: rc={r.returncode} out={out[:200]} err={(r.stderr or "")[:200]}')
        except Exception as e:
            log(f'  {domain} p{page} attempt {attempt}: exception {e}')
        time.sleep(20)
    return ('failed', fn, None)

def main():
    domains = json.load(open(DOMAINS_FILE))
    only = set(sys.argv[1:]) if len(sys.argv) > 1 else None
    total_people = 0
    for i, entry in enumerate(domains):
        domain = entry['domain']
        if only and domain not in only:
            continue
        log(f'[{i+1}/{len(domains)}] {domain}')
        pages_seen = 0
        for page in range(1, MAX_PAGES + 1):
            res = run_page(domain, page)
            if res[0] == 'skipped':
                # already have it; count from the saved file
                try:
                    d = json.load(open(res[1]))
                    n = len(d.get('data', []))
                    total = d.get('metadata', {}).get('pagination', {}).get('total_count')
                    pages_seen = page
                    log(f'  p{page}: cached, {n} people (total {total})')
                    if n < 25:
                        break
                    continue
                except Exception:
                    pass
            if res[0] == 'ok':
                d = res[2]
                data = d.get('data', [])
                pag = d.get('metadata', {}).get('pagination', {}) or {}
                total = pag.get('total_count')
                total_pages = pag.get('total_pages')
                n = len(data)
                total_people += n
                pages_seen = page
                log(f'  p{page}: {n} people (total {total}, pages {total_pages})')
                if n < 25 or (total_pages is not None and page >= total_pages):
                    break
            else:
                log(f'  p{page}: {res[0]} — stopping domain')
                break
            time.sleep(SLEEP_S)
        if pages_seen >= MAX_PAGES:
            log(f'  NOTE: {domain} hit the 3-page cap (75+ people); results beyond page 3 unsearched')
        time.sleep(SLEEP_S)
    log(f'DONE. people seen this run: {total_people}')

if __name__ == '__main__':
    main()
