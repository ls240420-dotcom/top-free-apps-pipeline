#!/usr/bin/env python3
"""Finalize the GetProspect sweep: apply manual review decisions, write the
sweep strict/excluded CSVs, rebuild the top-100 file.
"""
import csv, json, os, re, sys
sys.path.insert(0, os.path.expanduser('~/workspace/appcharts'))

BASE = os.path.expanduser('~/workspace/appcharts')
TOP100 = f'{BASE}/top100-strict-buyers-2026-11-13.csv'

# (sweep_domain, name) -> exclusion reason (manual review overrides classifier include)
MANUAL_EXCLUDE = {
    # airbnb — host/community = supply side; creative = not a buyer
    ('airbnb.com', 'Arnaud Breillot'): 'community growth — host/community side (supply)',
    ('airbnb.com', 'Jessica Palana'): 'community growth — host/community side (supply)',
    ('airbnb.com', 'Luca Castaneda'): 'community growth, host services (supply)',
    ('airbnb.com', 'Scott Brownlee'): 'host champions growth — supply side',
    ('airbnb.com', 'Stefan Portay'): 'host engagement growth — supply side',
    ('airbnb.com', 'Vince Ho'): 'community growth — host/community side (supply)',
    ('airbnb.com', 'Maya Rioux'): 'creative director — not a media buyer',
    # amazon — wrong product line / sell-side / B2B
    ('amazon.com', 'Diego R.'): 'Amazon Music — wrong product line',
    ('amazon.com', 'Franck Welter'): 'AWS Aerospace and Satellite — wrong product line',
    ('amazon.com', 'Manish Jain'): 'Fulfillment by Amazon (FBA) — sell-side',
    ('amazon.com', 'Marina Marinangelo'): 'startups portfolio growth — B2B',
    ('amazon.com', 'Mayra Gianoni'): 'Amazon Marketplace — seller-side',
    ('amazon.com', 'Nishit Raipure'): 'category growth — merchandising, not media buying',
    ('amazon.com', 'Renata Cabral'): 'Amazon Music — wrong product line',
    ('amazon.com', 'Rohan Gupta'): 'Amazon Fuse — generic marketing leadership, non-Shopping product',
    ('amazon.com', 'Sameer Puranik'): 'AI growth — not Amazon Shopping',
    ('amazon.com', 'Sameer Rashid'): 'portfolio growth — B2B, no consumer signal',
    ('amazon.com', 'Toan Do'): 'Growth Industries — AWS B2B',
    # best buy — product role
    ('bestbuy.com', 'Sonali L.'): 'product — app growth product role, not media buying',
    # binance — parent company; Trust Wallet has its own growth org (second-pass rule)
    ('binance.com', 'Alexey Makarov'): 'Binance — parent company; Trust Wallet has its own growth org',
    ('binance.com', 'Amil Roshan Mukadam'): 'Binance — parent company; Trust Wallet has its own growth org',
    ('binance.com', 'Anka Tsintsadze'): 'Binance — parent company; Trust Wallet has its own growth org',
    ('binance.com', 'Basant Abdalla'): 'Binance — parent company; Trust Wallet has its own growth org',
    ('binance.com', 'Dani Posser'): 'Binance — parent company; Trust Wallet has its own growth org',
    ('binance.com', 'Daria Holynska'): 'Binance — parent company; Trust Wallet has its own growth org',
    ('binance.com', 'Ewelina Pendino'): 'Binance — parent company; Trust Wallet has its own growth org',
    ('binance.com', 'Jalim Bauyrzhan'): 'Binance — parent company; Trust Wallet has its own growth org',
    ('binance.com', 'Jesus Carreño'): 'Binance — parent company; Trust Wallet has its own growth org',
    ('binance.com', 'Jhorman Muñoz'): 'Binance — parent company; Trust Wallet has its own growth org',
    ('binance.com', 'Jones Leung'): 'Binance — parent company; Trust Wallet has its own growth org',
    ('binance.com', 'Jordelia Tan'): 'Binance — parent company; Trust Wallet has its own growth org',
    ('binance.com', 'Jorge Oseguera'): 'Binance — parent company; Trust Wallet has its own growth org',
    ('binance.com', 'Karla Salazar Carbonell'): 'Binance — parent company; Trust Wallet has its own growth org',
    ('binance.com', 'Karman Dhupar'): 'Binance — parent company; Trust Wallet has its own growth org',
    ('binance.com', 'Lei S.'): 'Binance — parent company; Trust Wallet has its own growth org',
    ('binance.com', 'Livia Undefined'): 'Binance — parent company; Trust Wallet has its own growth org',
    ('binance.com', 'Louis Hee'): 'Binance — parent company; Trust Wallet has its own growth org',
    ('binance.com', 'Naveen C T'): 'Binance — parent company; Trust Wallet has its own growth org',
    ('binance.com', 'Nuaman Khan'): 'Binance — parent company; Trust Wallet has its own growth org',
    ('binance.com', 'Suphatthana Kanjanawibool'): 'Binance — parent company; Trust Wallet has its own growth org',
    # canva — UGC/creative, not buyers
    ('canva.com', 'Eli Fortaleza'): 'UGC manager — creator function, not a media buyer',
    ('canva.com', 'Jay Alexander Santos'): 'creative director — not a media buyer',
    ('canva.com', 'Simon Jackson'): 'creative director — not a media buyer',
    # capital one — product/project/analytics/servicing/wrong product
    ('capitalone.com', 'Amshuman Ramachandran'): 'growth/analytics/partnerships — no marketing function named',
    ('capitalone.com', 'Caresse Giles'): 'product management — not media buying',
    ('capitalone.com', 'Carol Chen'): 'product manager — mobile growth product role',
    ('capitalone.com', 'Carrie Holland'): 'Capital One Business Travel — wrong product line',
    ('capitalone.com', 'Grace Goodey'): 'core growth and servicing — servicing/ops, not marketing',
    ('capitalone.com', 'Katey Mejia Perez'): 'project manager — not media buying',
    ('capitalone.com', 'Megan Pawlowski'): 'social channels — organic social, not paid media',
    ('capitalone.com', 'Mehmet Ozbilge'): 'performance marketing analytics & AdTech — analytics, not buying',
    ('capitalone.com', 'Nkiruka Ogbuchiekwe'): 'learning/L&D for growth job family — not a buyer',
    ('capitalone.com', 'Sandra S.'): 'product management — not media buying',
    # cash app — wrong product
    ('cash.app', 'Asya Berlin'): 'Afterpay — wrong product line (not Cash App)',
    # codeway — partnerships & social = core function, not paid media
    ('codeway.co', 'Ecem Karaçam'): 'partnerships & social growth — partnerships/social core',
    ('codeway.co', 'Ekin Eryazar'): 'partnerships & social growth — partnerships/social core',
    ('codeway.co', 'Gökçe Güneyi'): 'partnerships & social growth — partnerships/social core',
    ('codeway.co', 'İpek Şevval Esen'): 'partnerships & social growth — partnerships/social core',
    ('codeway.co', 'Şevval Kavak'): 'partnerships & social growth — partnerships/social core',
    # costco — retail media network = sell-side (standing 76-100 precedent)
    ('costco.com', 'Alexa Bakken'): 'retail media growth — sell-side (RMN)',
    ('costco.com', 'Andrew Delinila'): 'retail media growth — sell-side (RMN)',
    ('costco.com', 'James Magnusen'): 'growth manager — no buying function named; Costco growth is retail-media-led',
    ('costco.com', 'Krishna Parasu'): 'RMN growth — sell-side (retail media network)',
    ('costco.com', 'Lisa Yaple'): 'RMN growth director — sell-side (retail media network)',
    ('costco.com', 'Maggie Nogues'): 'retail media growth — sell-side (RMN)',
    # duolingo — wrong product
    ('duolingo.com', 'Shan Huang'): 'Duolingo English Test — wrong product line',
    # facebook — partnerships/community/B2B product
    ('facebook.com', 'Rafael Paguio'): 'growth manager, partnerships — partnerships core',
    ('facebook.com', 'Reinaldo Moutinho'): 'community growth — community side',
    ('facebook.com', 'Rossa Brown'): 'Workplace from Meta — B2B enterprise product',
    # google — B2B / sell-side products
    ('google.com', 'Alkarim Nasser AK'): 'Applied AI and Martech — B2B',
    ('google.com', 'Amir Assif'): 'strategic startups growth — B2B',
    ('google.com', 'Estefania Delgado'): 'Large Customer Solutions — B2B ads sales org',
    ('google.com', 'Hang Guo 郭航'): 'Global AppDev — B2B developer business',
    ('google.com', 'Rebecca Rosen Weitman'): 'Commerce AI Solutions — B2B',
    ('google.com', 'Sofía Benjumea'): 'Google for Startups — B2B',
    # indeed — program managers, not buyers
    ('indeed.com', 'Elizabeth Farrar'): 'program manager — not media buying',
    ('indeed.com', 'Jennifer Cupp'): 'program manager — not media buying',
    ('indeed.com', 'Jessica Dube'): 'program manager — not media buying',
    ('indeed.com', 'Liana Gross Furini'): 'program manager — not media buying',
    # instagram — external consultant, not an employee
    ('instagram.com', 'Lionel Prevot'): 'external paid-media consultant — not an Instagram employee',
    # klarna — wrong product
    ('klarna.com', 'Markus Sjökvist'): 'PriceRunner — wrong product line (Klarna-owned comparison site)',
    # linkedin — B2B/sell-side/strategy
    ('linkedin.com', 'Carolyn Davidson'): 'growth marketing & monetization, Online Jobs — B2B monetization',
    ('linkedin.com', 'Chiamaka Ike'): 'growth marketing strategist — strategy',
    ('linkedin.com', 'Dave Yang'): 'growth and mid-market — B2B mid-market',
    ('linkedin.com', 'Louise Lou Wilson'): 'LinkedIn Marketing Solutions — sell-side ads',
    ('linkedin.com', 'Nivedita Chanana'): 'head of growth business — sales/business org',
    ('linkedin.com', 'Rudra Modgal'): 'growth business, LTS (Talent Solutions) — B2B',
    # --- resumed sweep Nov 17: domains 34-76 + Lyft p2 ---
    # lyft p2 — driver side = supply
    ('lyft.com', 'Anthony Sledge'): 'growth manager, driver engagement — supply side',
    # mcdonalds — revenue growth management = pricing/promo, not media buying
    ('mcdonalds.com', 'Matthew Liberatore'): 'revenue growth management — pricing, not media buying',
    ('mcdonalds.com', 'Renee Ryan'): 'revenue growth management — pricing, not media buying',
    ('mcdonalds.com', 'Rich Fox'): 'revenue growth management — pricing, not media buying',
    ('mcdonalds.com', 'Zhivko G.'): 'revenue growth management analytics — analytics, not buying',
    # microsoft — B2B/sales; Xbox is not a mapped app (mapped: Outlook, Authenticator, Teams, Copilot)
    ('microsoft.com', 'Ankur Goel'): 'customer success and payer growth — B2B',
    ('microsoft.com', 'Carina Bustos'): 'security & AI customer growth marketing — B2B',
    ('microsoft.com', 'Daren Norman'): 'account director, major growth — sales',
    ('microsoft.com', 'Erica Fox'): 'AI growth, retail & consumer goods — B2B',
    ('microsoft.com', 'Jonathan McKay'): 'head of growth, Xbox — Xbox is not a mapped app',
    ('microsoft.com', 'Olatomiwa Williams M. CIoD'): 'chief growth & AI officer, regional growth market — B2B/geo',
    ('microsoft.com', 'Shelly Bakke'): 'AI ERP growth — B2B',
    ('microsoft.com', 'Steve Linden'): 'account director, majors growth — sales',
    ('microsoft.com', 'Victor Temple'): 'global growth marketing manager — no mapped-app product signal; Microsoft growth is B2B-led',
    # netflix — wrong product / consultant / analytics
    ('netflix.com', 'Erin Weinger'): 'publishing innovation / product innovation — not media buying',
    ('netflix.com', 'Jamie Wei'): 'growth marketing, Experiences — live-events product, not the Netflix app',
    ('netflix.com', 'Juan Cardoso'): 'growth marketing consultant — external, not an employee',
    ('netflix.com', 'Michael Mueller'): 'growth & commerce insights — analytics, not buying',
    # openai — producer / partnerships
    ('openai.com', 'Andrew Kappel'): 'producer, performance marketing — creative production, not buying',
    ('openai.com', 'Kelly Liang'): 'head of growth partnerships — partnerships core',
    # partiful — campus growth lead, not a media buyer
    ('partiful.com', 'Saanvi Dhingra'): 'UChicago growth lead — campus ambassador role, not media buying',
    # prime video — partnerships / TVOD business & monetization
    ('primevideo.com', 'Isabella Bittencourt Rego'): 'partnerships and growth, TVOD — partnerships core',
    ('primevideo.com', 'Keiichiro Sawada'): 'TVOD business lead and monetization — monetization, not buying',
    ('primevideo.com', 'Tiffany Otoya'): 'growth, engagement and monetization, Prime Video Marketplace — monetization',
    # shopify — B2B merchant growth; Shop app has its own growth head (Archie Abrams)
    ('shopify.com', 'Andrew Klegman'): 'growth marketing lead — Shopify B2B merchant growth, not the Shop app',
    ('shopify.com', 'Boris Jovic'): 'director, growth — Shopify B2B merchant growth, not the Shop app',
    ('shopify.com', 'Bradley Moggach'): 'growth lead — Shopify B2B merchant growth, not the Shop app',
    ('shopify.com', 'Corey Eng'): 'senior growth lead — Shopify B2B merchant growth, not the Shop app',
    ('shopify.com', 'Elena Polit'): 'growth lead — Shopify B2B merchant growth, not the Shop app',
    ('shopify.com', 'Heather Pujals'): 'staff product manager, Shop app growth — product, not media buying',
    ('shopify.com', 'Jeff Thomas'): 'head, global growth marketing — Shopify B2B merchant growth',
    ('shopify.com', 'John Kalis'): 'growth lead, partnerships — partnerships core',
    ('shopify.com', 'Katie Lynch'): 'senior growth lead — Shopify B2B merchant growth, not the Shop app',
    ('shopify.com', 'Kim Wike'): 'VP, growth marketing & paid acquisition — B2B merchant acquisition',
    ('shopify.com', 'Lindsay Craig'): 'director of growth — Shopify B2B merchant growth, not the Shop app',
    ('shopify.com', 'Luiz de Amorim'): 'senior manager, growth marketing — Shopify B2B merchant growth',
    ('shopify.com', 'Mario Fasce'): 'paid media lead — B2B merchant acquisition, not the Shop app',
    ('shopify.com', 'Matt Bertrand'): 'director of growth, loyalty & incentives — B2B merchant programs',
    ('shopify.com', 'McKenna Wilbur DiSenso'): 'performance marketing lead — B2B merchant acquisition',
    ('shopify.com', 'Olivia Bleeker'): 'senior manager, growth marketing — Shopify B2B merchant growth',
    ('shopify.com', 'Salvatore Rapisarldi'): 'senior lead, growth marketing — Shopify B2B merchant growth',
    ('shopify.com', 'Sarah Nick Whitfield'): 'director, growth marketing — Shopify B2B merchant growth',
    ('shopify.com', 'Shaun McQuaker'): 'senior growth lead — Shopify B2B merchant growth, not the Shop app',
    ('shopify.com', 'Shelby Taylor Catania'): 'global head of paid social, performance marketing — B2B merchant acquisition',
    ('shopify.com', 'Tiffany Tsui'): 'merchandising & growth lead — merchandising, not media buying',
    ('shopify.com', 'Yassine Ateq'): 'growth marketing specialist — Shopify B2B merchant growth, not the Shop app',
    # t-mobile — base growth = existing-customer retention, not acquisition
    ('t-mobile.com', 'Haley Carey'): 'integrated marketing director, base growth — retention, not acquisition',
    # taco bell — field/restaurant growth leaders, not media buyers
    ('tacobell.com', 'Azim Ahmed'): 'area growth manager — field/restaurant ops, not media buying',
    ('tacobell.com', 'David Burton'): 'growth leader — restaurant-level role, not media buying',
    ('tacobell.com', 'David Rutter'): 'California growth leader — field/restaurant ops',
    ('tacobell.com', 'Drucilla Griffin'): 'growth leader — restaurant-level role, not media buying',
    ('tacobell.com', 'Jeffrey Walk'): 'growth leader — restaurant-level role, not media buying',
    ('tacobell.com', 'Justina Torma'): 'growth leader II — restaurant-level role, not media buying',
    ('tacobell.com', 'Meloree Fernandez'): 'growth leader — restaurant-level role, not media buying',
    ('tacobell.com', 'Mohammed Monsur'): 'growth leader — restaurant-level role, not media buying',
    ('tacobell.com', 'Rabiul Islam'): 'restaurant growth manager — restaurant ops, not media buying',
    # target — loyalty / generic leadership
    ('target.com', 'Emily Salter'): 'senior director, loyalty growth & engagement — loyalty, not acquisition media',
    ('target.com', 'Lloyd Roadlander'): 'chief growth officer — generic marketing leadership',
    # ticketmaster — analyst, not a buyer
    ('ticketmaster.com', 'Niamh Turner'): 'senior performance marketing analyst — analytics, not buying',
    # walgreens — pharmacy ops / partnerships / field role
    ('walgreens.com', 'Dorothy Loy'): 'senior director pharmacy growth and modernization — pharmacy ops',
    ('walgreens.com', 'Fabian Caceres'): 'national director, growth & strategic partnerships — partnerships core',
    ('walgreens.com', 'Gary Cain'): 'growth leader — field/retail role, not media buying',
    # whatsapp — product, not a buyer
    ('whatsapp.com', 'Sahil Gupta'): 'staff product manager, WhatsApp growth — product, not media buying',
    # youtube — partnerships / YouTube TV (separate app, not mapped) / Music & Premium partnerships
    ('youtube.com', 'Blaire Nichols'): 'head of growth, YouTube Music & Premium partnerships — partnerships + separate product',
    ('youtube.com', 'Kelvin Paulino'): 'global head of mobile growth & commerce partnerships — partnerships core',
    ('youtube.com', 'Lucy Guo'): 'product partnerships, mobile growth — partnerships core',
    ('youtube.com', 'Pamela King'): 'head of growth marketing, NFL Sunday Ticket — YouTube TV product, not the YouTube app',
    ('youtube.com', 'Shiv Grover'): 'head of product & growth marketing, YouTube TV — separate app, not mapped',
    ('youtube.com', 'Steven Bonalle'): 'growth marketing manager, YouTube TV — separate app, not mapped',
    # zoom — geographic market director, not growth marketing
    ('zoom.com', 'Goshi Terashima'): 'director of growth market department — geographic market role, not growth marketing',
}

# name -> (apps, ranks, companies, notes) overrides for remaps/merges
KERR_APPS = ([{'rank': 47, 'app': 'YouTube', 'seller': 'Google LLC'}],
             'YouTube Growth Lead — mapped to YouTube, found via google.com sweep')
GAUTHIER_APPS = ([{'rank': 47, 'app': 'YouTube', 'seller': 'Google LLC'}],
             'YouTube Growth Lead EMEA — mapped to YouTube, found via google.com sweep')

def norm_url(u):
    return (u or '').strip().rstrip('/').lower()

def split_multi(s):
    return [x.strip() for x in (s or '').split(';') if x.strip()]

def join_multi(vals):
    out = []
    for v in vals:
        if v not in out:
            out.append(v)
    return '; '.join(out)

cands = json.load(open(f'{BASE}/getprospect-sweep-candidates-2026-11-16.json'))
top = list(csv.DictReader(open(TOP100)))
top_fields = list(top[0].keys()) if top else ['Person', 'Title', 'LinkedIn URL', 'Source', 'Apps', 'Ranks', 'Companies', 'Notes']

# --- classify final verdicts ---
strict_rows, excluded_rows = [], []
merges = []  # (top100 row, extra apps, extra ranks, note)
for c in cands:
    key = (c['sweep_domain'], c['name'])
    if key in MANUAL_EXCLUDE:
        excluded_rows.append({
            'Person': c['name'], 'Title': c['title'], 'LinkedIn URL': c['linkedin_url'],
            'Source': 'GetProspect', 'Apps': '; '.join(a['app'] for a in c['apps']),
            'Ranks': '; '.join(str(a['rank']) for a in c['apps']),
            'Companies': '; '.join(sorted({a['seller'] for a in c['apps']})),
            'Notes': 'manual review: ' + MANUAL_EXCLUDE[key]})
        continue
    if c['verdict'] != 'include':
        excluded_rows.append({
            'Person': c['name'], 'Title': c['title'], 'LinkedIn URL': c['linkedin_url'],
            'Source': 'GetProspect', 'Apps': '; '.join(a['app'] for a in c['apps']),
            'Ranks': '; '.join(str(a['rank']) for a in c['apps']),
            'Companies': '; '.join(sorted({a['seller'] for a in c['apps']})),
            'Notes': 'classifier: ' + c['reason']})
        continue
    # already in top100 under a URL variant / missing URL — handled by the
    # special merges below, not as new rows
    if c['name'] in ('Chris Campione', 'Darius Contractor'):
        continue
    # include — build the row
    apps = c['apps']
    notes = 'GetProspect title sweep Nov 16'
    if c['name'] == 'Charles Kerr':
        apps, extra = KERR_APPS
        notes += '; ' + extra
    elif c['name'] == 'Fabio Gauthier':
        apps, extra = GAUTHIER_APPS
        notes += '; ' + extra
    elif c['sweep_domain'] == 'codeway.co':
        notes += '; Codeway-level growth, Cleanup product line unconfirmed'
    elif c['sweep_domain'] in ('amazon.com', 'google.com', 'facebook.com'):
        notes += '; product line unconfirmed (record does not name the product)'
    strict_rows.append({
        'Person': c['name'], 'Title': c['title'], 'LinkedIn URL': c['linkedin_url'],
        'Source': 'GetProspect',
        'Apps': '; '.join(a['app'] for a in apps),
        'Ranks': '; '.join(str(a['rank']) for a in apps),
        'Companies': '; '.join(sorted({a['seller'] for a in apps})),
        'Notes': notes})

# --- dedupe strict rows against top100 by URL, then by name ---
have_urls = {norm_url(r['LinkedIn URL']): r for r in top if r['LinkedIn URL'].strip()}
have_names = {r['Person'].strip().lower(): r for r in top}
new_rows, merged_count = [], 0
for row in strict_rows:
    u = norm_url(row['LinkedIn URL'])
    existing = have_urls.get(u)
    if not existing:
        # name match (URL variant / missing URL in top100)
        by_name = have_names.get(row['Person'].strip().lower())
        if by_name and by_name['Companies'].strip().lower() in row['Companies'].lower():
            existing = by_name
    if existing:
        # merge Apps/Ranks onto the existing row
        existing['Apps'] = join_multi(split_multi(existing['Apps']) + split_multi(row['Apps']))
        existing['Ranks'] = join_multi(split_multi(existing['Ranks']) + split_multi(row['Ranks']))
        if not existing['LinkedIn URL'].strip() and row['LinkedIn URL'].strip():
            existing['LinkedIn URL'] = row['LinkedIn URL']
        if 'GetProspect' not in existing['Source']:
            existing['Source'] = existing['Source'] + '; GetProspect' if existing['Source'] else 'GetProspect'
        merged_count += 1
        merges.append((existing['Person'], row['Apps']))
        continue
    new_rows.append(row)

# special merges: Campione (fill URL + add Capital One Shopping #39), Contractor (URL variant)
for r in top:
    if r['Person'] == 'Chris Campione' and not r['LinkedIn URL'].strip():
        r['LinkedIn URL'] = 'https://www.linkedin.com/in/chris-campione-77882480/'
        r['Apps'] = join_multi(split_multi(r['Apps']) + ['Capital One Shopping: Save Now'])
        r['Ranks'] = join_multi(split_multi(r['Ranks']) + ['39'])
        r['Notes'] = (r.get('Notes') or '') + ' | LinkedIn URL filled from GetProspect sweep Nov 16'
        merged_count += 1
    if r['Person'] == 'Darius Contractor':
        old = r['LinkedIn URL']
        r['LinkedIn URL'] = 'https://www.linkedin.com/in/dariusmc/'
        r['Notes'] = (r.get('Notes') or '') + f' | GetProspect sweep Nov 16: alternate URL {old}'
        merged_count += 1

out = top + new_rows
with open(TOP100, 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=top_fields)
    w.writeheader()
    w.writerows(out)
with open(f'{BASE}/getprospect-sweep-strict-2026-11-16.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=top_fields)
    w.writeheader()
    w.writerows(new_rows)
with open(f'{BASE}/getprospect-sweep-excluded-2026-11-16.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=top_fields)
    w.writeheader()
    w.writerows(excluded_rows)

print(f'new strict rows: {len(new_rows)} | merged into existing: {merged_count}')
print(f'top100 now: {len(out)} rows')
urls = [norm_url(r['LinkedIn URL']) for r in out if r['LinkedIn URL'].strip()]
print('distinct non-empty URLs:', len(set(urls)), 'of', len(urls))
apps = set()
for r in out:
    for a in split_multi(r['Apps']):
        apps.add(a)
print('distinct apps:', len(apps))
print('excluded rows:', len(excluded_rows))
print('merges:', merges[:5])
from collections import Counter
print('new by app:', dict(Counter(a for r in new_rows for a in split_multi(r['Apps']))))
