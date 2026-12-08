import json,subprocess,time,csv,os,sys
apps=json.load(open('android-map-batch4-2026-12-08.json'))
mapping=json.load(open('android-map-batch4-mapping-2026-12-08.json'))
assert len(apps)==150 and len(mapping)==150, (len(apps),len(mapping))
consumer_ad={'Action','Adventure','Board','Card','Casino','Casual','Entertainment','Family','Finance','Food & Drink','Games','Graphics & Design','Health & Fitness','Lifestyle','Music','News','Photo & Video','Puzzle','Racing','Reference','Roleplaying','Shopping','Simulation','Social Networking','Sports','Strategy','Travel','Trivia','Weather','Word','Book'}
regulated={'Finance','Casino','Medical','Shopping','Food & Drink','Health & Fitness','Travel','Navigation'}
functional_cats={'Business','Productivity','Photo & Video','Music','Social Networking','Entertainment','Graphics & Design','Utilities','Navigation','Book'}
def has(perms,*xs): return any(any(x in p.upper() for x in xs) for p in perms)
def group(perms):
    g={'Attribution Permissions':[],'Location/Geo Permissions':[],'Device/Network Permissions':[],'IDV/Auth Permissions':[],'Functional/Sensitive Access Permissions':[],'Notable Other Permissions':[]}
    keep_other=['PACKAGE_USAGE_STATS','DETECT_SCREEN_CAPTURE','ATTEST','SYSTEM_ALERT_WINDOW','BILLING','REQUEST_INSTALL_PACKAGES','LOCAL_MAC_ADDRESS','CAPTURE_AUDIO_OUTPUT','ACCESS_COARSE_UPDATES','POST_PROMOTED_NOTIFICATIONS']
    for p in perms:
        u=p.upper()
        if any(x in u for x in ['AD_ID','ADSERVICES','INSTALL_REFERRER','GET_COMMON_DATA','READ_GSERVICES','AD_SERVICES']): g['Attribution Permissions'].append(p)
        elif any(x in u for x in ['ACCESS_COARSE_LOCATION','ACCESS_FINE_LOCATION','BACKGROUND_LOCATION','ACCESS_MEDIA_LOCATION','ACCESS_LOCATION_EXTRA_COMMANDS','FOREGROUND_SERVICE_LOCATION']): g['Location/Geo Permissions'].append(p)
        elif any(x in u for x in ['PHONE_STATE','NETWORK_STATE','CHANGE_NETWORK','WIFI','BLUETOOTH','QUERY_ALL_PACKAGES','READ_APP_INFO','CHECK_LICENSE']): g['Device/Network Permissions'].append(p)
        elif any(x in u for x in ['CAMERA','RECORD_AUDIO','NFC','BIOMETRIC','FINGERPRINT','EXTERNAL_STORAGE','READ_MEDIA','MANAGE_EXTERNAL_STORAGE']): g['IDV/Auth Permissions'].append(p)
        elif any(x in u for x in ['CONTACTS','CALL_LOG','SMS','GET_ACCOUNTS','CALENDAR','BODY_SENSORS','ACTIVITY_RECOGNITION','READ_PHONE_NUMBERS']): g['Functional/Sensitive Access Permissions'].append(p)
        elif any(x in u for x in keep_other): g['Notable Other Permissions'].append(p)
    return {k:'; '.join(v) for k,v in g.items()}
sets={'Ad SDK':['appsflyer','adjust','branch','kochava','singular','admob'],'Geo SDK':['radar','geocomply','xpoint'],'Device/Fraud SDK':['fingerprint','lexisnexis','socure','sift','riskified','forter','signifyd','incognia','seon','castle.io','datadome','perimeterx','human','akamai'],'IDV SDK':['socure','persona','onfido','jumio','veriff','sumsub'],'Payment SDK':['paypal','stripe','braintree','plaid','square']}
client=os.path.expanduser('~/workspace/custom-connectors/custom.appgoblin/bin/client.py')
raw_path='android-permissions-batch4-2026-12-08-raw.json'
raw=json.load(open(raw_path)) if os.path.exists(raw_path) else {}
calls=0
for a,m in zip(apps,mapping):
    pkg,conf=m['package'],m['confidence']
    if pkg=='unmapped' or pkg in raw: continue
    if calls: time.sleep(2.2)
    calls+=1
    p=subprocess.run(['python3',client,'sdks',pkg],capture_output=True,text=True,timeout=90)
    raw[pkg]=json.loads(p.stdout) if p.returncode==0 else {'error':p.stderr.strip()}
    json.dump(raw,open(raw_path,'w'),ensure_ascii=False,indent=2)
    print(calls,pkg,'ok' if p.returncode==0 else 'ERR',flush=True)
    if p.returncode!=0 and '429' in p.stderr: break
rows=[]
for a,m in zip(apps,mapping):
    pkg,conf=m['package'],m['confidence']
    if pkg=='unmapped': continue
    d=raw.get(pkg,{})
    if 'error' in d: continue
    perms=d.get('permissions') or []; cat=a['category']
    r={'iOS App ID':a['app_id'],'Category':cat,'iOS App':a['app'],'Android Package':pkg,'Confidence':conf,'Permissions (n)':len(perms)}
    if not perms:
        r.update({'Ad Attribution Signal':'None','Geo Compliance Signal':'None','Device Intelligence Signal':'None','IDV/KYC Signal':'None','Functional Capture Signal':'None','Advertising Product Fit':'Not signaled','HUMAN Fit Signal':'Not signaled','Grouping Note':'No permission payload returned.','SDK Corroboration':'','Evidence Weight':'Low','SDK-Origin Discount Note':''})
    else:
        ad_strong=has(perms,'ACCESS_ADSERVICES_ATTRIBUTION','ACCESS_ADSERVICES_TOPICS','ACCESS_ADSERVICES_CUSTOM_AUDIENCE') or (has(perms,'AD_ID') and has(perms,'ACCESS_ADSERVICES_AD_ID'))
        ad_weak=has(perms,'INSTALL_REFERRER','AD_ID','GET_COMMON_DATA','READ_GSERVICES')
        r['Ad Attribution Signal']='Strong' if ad_strong else ('Weak' if ad_weak else 'None')
        fine=has(perms,'ACCESS_FINE_LOCATION'); coarse=has(perms,'ACCESS_COARSE_LOCATION'); geo_support=has(perms,'READ_PHONE_STATE','QUERY_ALL_PACKAGES','PACKAGE_USAGE_STATS','READ_APP_INFO')
        r['Geo Compliance Signal']='Strong' if fine and geo_support else ('Moderate' if fine or coarse else ('Weak' if has(perms,'BACKGROUND_LOCATION','ACCESS_MEDIA_LOCATION') else 'None'))
        dev_strong=has(perms,'READ_PHONE_STATE','QUERY_ALL_PACKAGES','PACKAGE_USAGE_STATS','READ_APP_INFO','DETECT_SCREEN_CAPTURE','PRIVACYPASS')
        dev_mod=has(perms,'ACCESS_WIFI_STATE','BLUETOOTH','READ_BASIC_PHONE_STATE')
        r['Device Intelligence Signal']='Strong' if dev_strong else ('Moderate' if dev_mod else 'Weak')
        capture=has(perms,'CAMERA','RECORD_AUDIO','READ_MEDIA','NFC'); auth=has(perms,'USE_BIOMETRIC','USE_FINGERPRINT')
        r['IDV/KYC Signal']='Strong' if cat in regulated and capture and auth else ('Moderate' if capture and auth else ('Weak' if auth else 'None'))
        r['Functional Capture Signal']='Likely feature-driven' if capture and cat in functional_cats else ('Possible' if capture else 'None')
        r['Advertising Product Fit']='Strong' if r['Ad Attribution Signal']=='Strong' and cat in consumer_ad else ('Moderate' if r['Ad Attribution Signal']=='Strong' else ('Weak' if r['Ad Attribution Signal']=='Weak' and cat in consumer_ad else 'Not signaled'))
        score=(r['Geo Compliance Signal']=='Strong')+(r['Device Intelligence Signal']=='Strong')+(r['IDV/KYC Signal']=='Strong')
        if score>=2 and cat in regulated: r['HUMAN Fit Signal']='Strong'
        elif score>=1 or r['IDV/KYC Signal']=='Moderate': r['HUMAN Fit Signal']='Moderate'
        elif r['Device Intelligence Signal'] in ('Strong','Moderate'): r['HUMAN Fit Signal']='Weak'
        else: r['HUMAN Fit Signal']='Not signaled'
        if r['HUMAN Fit Signal']=='Moderate' and not (r['IDV/KYC Signal'] in ('Moderate','Strong') or r['Ad Attribution Signal']=='Strong'): r['HUMAN Fit Signal']='Weak'
        notes=[]
        if r['Functional Capture Signal']=='Likely feature-driven': notes.append('Capture permissions likely product functionality; do not read as IDV without corroborating SDK/context.')
        if r['Ad Attribution Signal']=='Weak': notes.append('Attribution is install/ID plumbing only; weak advertising-product signal.')
        if r['HUMAN Fit Signal']=='Strong': notes.append('Geo/device/IDV permissions align with regulated or commerce fraud surface.')
        r['Grouping Note']=' '.join(notes)
        vendors=[]
        for comp in (d.get('company_categories') or {}).values(): vendors += [v.lower() for v in comp.keys()]
        corr=[]
        for label,keys in sets.items():
            hits=sorted(set(v for v in vendors if any(k in v for k in keys)))
            if hits: corr.append(f"{label}: {', '.join(hits)}")
        r['SDK Corroboration']='; '.join(corr)
        high=(r['Ad Attribution Signal']=='Strong' and 'Ad SDK' in r['SDK Corroboration']) or (r['Geo Compliance Signal']=='Strong' and 'Geo SDK' in r['SDK Corroboration']) or (r['Device Intelligence Signal']=='Strong' and 'Device/Fraud SDK' in r['SDK Corroboration']) or (r['IDV/KYC Signal']=='Strong' and 'IDV SDK' in r['SDK Corroboration'])
        strong=any(r[c]=='Strong' for c in ['Ad Attribution Signal','Geo Compliance Signal','Device Intelligence Signal','IDV/KYC Signal'])
        r['Evidence Weight']='High' if high else ('Medium' if strong or r['HUMAN Fit Signal'] in ('Strong','Moderate') else 'Low')
        aq=' '.join(d.get('app_queries') or []).lower(); dnotes=[]
        if 'vpn' in aq or 'fakegps' in aq or 'emulator' in aq or 'magisk' in aq: dnotes.append('App queries include VPN/fake-GPS/emulator/root packages, corroborating geo/device fraud checks.')
        elif any(x in aq for x in ['facebook','paypal','venmo','instagram']) and not any(x in r['SDK Corroboration'] for x in ['Device/Fraud SDK','Geo SDK']): dnotes.append('Package/app queries discounted: likely attribution, social, or payment integration origins, not independent device-intelligence evidence.')
        if r['Functional Capture Signal']=='Likely feature-driven': dnotes.append('Capture permissions discounted unless tied to a relevant IDV/fraud SDK.')
        r['SDK-Origin Discount Note']=' '.join(dnotes)
    r.update(group(perms)); r['All Permissions']='; '.join(perms)
    cc=d.get('company_categories') or {}
    vend=sorted({v for comp in cc.values() for v in comp.keys()})
    r['Android SDK Vendors (n)']=len(vend)
    r['Android SDK Vendors']='; '.join(vend)
    r['Android SDK Categories']='; '.join(f"{c}: {', '.join(sorted(comp.keys()))}" for c,comp in sorted(cc.items()))
    aq=d.get('app_queries') or []
    r['Android App Queries (n)']=len(aq)
    r['Android App Queries']='; '.join(aq)
    um=d.get('unmapped_sdks') or {}
    r['Android Unmapped SDKs (n)']=len(um)
    r['Android Unmapped SDKs']='; '.join(um.keys())
    r['SKAdNetwork IDs']='; '.join(d.get('skadnetwork') or [])
    rows.append(r)
path='android-permissions-category-sample-2026-12-04.csv'
existing=list(csv.DictReader(open(path,encoding='utf-8'))); fields=list(existing[0].keys())
existing_pkgs={r['Android Package'] for r in existing}
new=[r for r in rows if r['Android Package'] not in existing_pkgs]
with open(path,'w',newline='',encoding='utf-8') as f:
    w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(existing); w.writerows(new)
print('calls',calls,'new_rows',len(new),'total_rows',len(existing)+len(new),'unmapped',sum(1 for m in mapping if m['package']=='unmapped'),'errors',sum(1 for v in raw.values() if 'error' in v),flush=True)
