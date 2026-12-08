#!/usr/bin/env python3
"""Assemble GetProspect sweep candidates: load raw sweep files, dedupe,
classify with strict_filter, apply standing judgment calls.
Writes getprospect-sweep-candidates-2026-11-16.json for manual review.
"""
import glob, json, os, re, sys
sys.path.insert(0, os.path.expanduser('~/workspace/appcharts'))
from strict_filter import classify

BASE = os.path.expanduser('~/workspace/appcharts')
DOMAINS = json.load(open(f'{BASE}/getprospect-sweep-domains-2026-11-16.json'))
DOMAIN_APPS = {d['domain']: d['apps'] for d in DOMAINS}
SLUG_TO_DOMAIN = {d['domain'].replace('.', '-'): d['domain'] for d in DOMAINS}
PAID_MEDIA_DIRECTOR = re.compile(r'paid media director|director.{0,12}paid media', re.I)

def norm_url(u):
    return (u or '').strip().rstrip('/').lower()

def verdict(title):
    t = (title or '').strip()
    v, reason = classify(t)
    # interns: no buying authority even if the title matches a buyer pattern.
    # Word-boundary match: 'International' must NOT match (31 false
    # positives in the Nov 16 run were International-growth titles).
    if re.search(r'\bintern\b|\binternship\b', t, re.I):
        return ('exclude', 'intern — no buying authority')
    if v != 'include':
        # Wensley/Freire override: CRM/operations exclusion does not apply
        # when the title's primary function is an unambiguous paid-media-director title
        if (('crm' in reason or 'operations' in reason)
                and PAID_MEDIA_DIRECTOR.search(t)):
            return ('include', 'buyer: paid media director (CRM/ops override)')
        return (v, reason)
    return (v, reason)

cands = {}  # norm linkedin url -> candidate
no_url = []
for fn in sorted(glob.glob(f'{BASE}/getprospect-sweep-2026-11-16-*.json')):
    if 'candidates' in fn or 'domains' in fn:
        continue
    m = re.search(r'getprospect-sweep-2026-11-16-(.+)-p\d+\.json$', fn)
    slug = m.group(1) if m else '?'
    domain = SLUG_TO_DOMAIN.get(slug, slug.replace('-', '.'))
    try:
        d = json.load(open(fn))
    except Exception as e:
        print('BAD FILE', fn, e)
        continue
    for p in d.get('data', []) or []:
        pos = p.get('primary_position') or {}
        comp = pos.get('company') or {}
        name = p.get('full_name') or ''
        title = pos.get('job_title') or ''
        li = p.get('linkedin_url') or ''
        key = norm_url(li)
        v, reason = verdict(title)
        rec = {
            'name': name, 'title': title, 'linkedin_url': li,
            'company': comp.get('name') or '', 'company_website': comp.get('website') or '',
            'sweep_domain': domain, 'verdict': v, 'reason': reason,
            # COPY the apps list: DOMAIN_APPS lists are shared, and the
            # duplicate-merge below mutates; aliasing would pollute every
            # other candidate from the same domain.
            'apps': [dict(a) for a in DOMAIN_APPS.get(domain, [])],
            'source_file': os.path.basename(fn),
        }
        if not key:
            no_url.append(rec)
            continue
        if key in cands:
            old = cands[key]
            # merge apps (a person can surface under two domains, e.g. google.com + youtube.com)
            seen = {(a['rank'], a['app']) for a in old['apps']}
            for a in rec['apps']:
                if (a['rank'], a['app']) not in seen:
                    old['apps'].append(a)
            old['sweep_domain'] += ';' + domain
            if old['verdict'] == 'exclude' and v == 'include':
                old['verdict'], old['reason'] = v, reason
                old['title'] = title
            continue
        cands[key] = rec

out = list(cands.values()) + no_url
json.dump(out, open(f'{BASE}/getprospect-sweep-candidates-2026-11-16.json', 'w'), indent=1)
inc = [c for c in out if c['verdict'] == 'include']
exc = [c for c in out if c['verdict'] == 'exclude']
print(f'candidates: {len(out)} total | include {len(inc)} | exclude {len(exc)} | no-url {len(no_url)}')
from collections import Counter
print('include by domain:', dict(Counter(c['sweep_domain'] for c in inc)))
print('exclude reasons:', dict(Counter(c['reason'] for c in exc).most_common(12)))
