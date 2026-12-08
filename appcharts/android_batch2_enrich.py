import json,subprocess,time,csv,os,sys
apps=json.load(open('android-map-batch2-2026-12-04.json'))
mapping=[('unmapped','unmapped'),('com.indeed.android.jobsearch','High'),('com.grandgames.magicsort','High'),('unmapped','unmapped'),('com.github.android','High'),('com.duolingo','High'),('com.nytimes.android','High'),('edu.berkeley.bsl.myshake','High'),('com.overdrive.mobile.android.libby','High'),('us.zoom.videomeetings','High'),('chat.sekai.app','High'),('unmapped','unmapped'),('unmapped','unmapped'),('com.thepourover.news','High'),('com.accuweather.android','High'),('com.amazon.kindle','High'),('com.adpmobile.android','High'),('unmapped','unmapped'),('com.deepstash','Medium'),('com.sibeliusstudios.gallerie','High'),('com.openai.chatgpt','High'),('gridplus.busjam.carpuzzle','High'),('unmapped','unmapped'),('com.biblewatch.android','Medium'),('com.linkedin.android','High'),('unmapped','unmapped'),('ai.opencode.mobilecode','High'),('com.polywise.lucid','High'),('com.google.android.apps.labs.whisk','High'),('unmapped','unmapped'),('com.ecw.healow','High'),('com.shell.sitibv.motorist.america','High'),('com.particlenews.newsbreak','High'),('unmapped','unmapped'),('com.hoopladigital.android','High'),('com.doordash.driverapp','High'),('jp.co.goodroid.hyper.busflow','High'),('unmapped','unmapped'),('com.parentsquare.psapp','High'),('com.zerone.hidesktop','Medium'),('com.simplepractice.clients','High'),('com.amazon.mp3','High'),('onxmaps.hunt','High'),('com.cnn.mobile.android.phone','High'),('com.nextdoor','High'),('com.anthropic.claude','High'),('unmapped','unmapped'),('com.windyty.android','High'),('com.goodreads','High'),('com.walmart.sparkdriver','High'),('com.okampro.oksmart','Medium'),('com.google.android.apps.classroom','High'),('com.ss.android.ttmd.video','High'),('unmapped','unmapped'),('com.athenahealth.athenapatient','High'),('unmapped','unmapped'),('faceoff.app','Medium'),('app.organicmaps','High'),('com.theatlantic.newsstand','High'),('com.visionwizard.holybible','Medium'),('com.deeporbit.regenradarlivenl','High'),('unmapped','unmapped'),('com.ukg.oneapp','High'),('host.exp.exponent','Medium'),('unmapped','unmapped'),('unmapped','unmapped'),('com.widget.icon.theme','High'),('unmapped','unmapped'),('com.zocdoc.android','High'),('com.bandlab.bandlab','High'),('com.spothero.spothero','High'),('com.scannerradio','High'),('wsj.reader_sp','High'),('com.google.android.apps.bard','High'),('com.collectrinc.collectr','High'),('com.fanatics','High'),('unmapped','unmapped'),('wp.wattpad','High'),('com.workday.workdroidapp','High'),('bus.sand.pixel.fever.jam.car.traffic','High'),('unmapped','unmapped'),('com.education.android.h.intelligence','High'),('es.monkimun.lingokids','High'),('ar.drawing.sketch.paint.trace.draw.picture.paper','Medium'),('com.viraldevelopment.calai','High'),('com.klara.app','Medium'),('com.bose.bosemusic','High'),('unmapped','unmapped'),('sp0n.citizen','High'),('com.block.juggle','High'),('com.hrd.biblewidgets','High'),('com.espn.score_center','High'),('unmapped','unmapped'),('com.snjtoday.weatherapp','High'),('com.read.goodnovel','Medium'),('com.amazon.flex.rabbit','High'),('com.t3tools.t3code','High'),('com.tocaboca.tocalifeworld','High'),('themify.aesthetic.themes.widget.wallpaper.app.icon.changer.pack','High'),('com.weward','High'),('com.dotdashmdp.people','High'),('com.labcorp.patientportal','High'),('com.audiomack','High'),('unmapped','unmapped'),('com.mapquest.android.ace','High'),('unmapped','unmapped'),('com.betfanatics.sportsbook.android','Medium'),('com.driveweather','High'),('com.luckystargame.fs','Medium'),('com.janitor.ai','High'),('com.ubercab.driver','High'),('com.server.auditor.ssh.client','High'),('jp.ne.ibis.ibispaintx.app','High'),('com.myhealthymenu.app','High'),('com.myquest','High'),('com.musicchic.offline.music.player','Medium'),('com.bp.app.bpme.global.ros','High'),('unmapped','unmapped'),('com.vitrinnews.app','High'),('com.playrix.township','High'),('com.live.translator.ai','High'),('com.walmart.android','High'),('com.pazugames.avatarworld','High'),('com.nbaimd.gametime.nba2011','High'),('no.mobitroll.kahoot.android','High'),('com.ricocorp.spotiguess','Medium'),('com.aws.android','High'),('com.barnesandnoble.app','High'),('com.okta.android.auth','High'),('dev.herdr.app','High'),('com.hellosimply.simplydraw','High'),('com.konylabs.capitalone','High'),('com.wallapers.sillysmiles.live.wallpaper','Medium'),('com.eosfitness','Medium'),('com.goodrx','High'),('com.hellosimply.simplysingdroid','High'),('games.calico.guessthesong','High'),('com.goxradar.hudnavigationapp21','High'),('bbc.mobile.news.ww','High'),('com.ashtoncofer.Buzz','High'),('unmapped','unmapped'),('com.tcgworth.identifier','High'),('com.vaultystudios.eightytwoand0','High'),('com.naturalmotion.customstreetracer2','High'),('us.novig.app','High'),('com.tencent.igfit','Medium'),('com.geoguessr.app','High'),('com.acmeaom.android.myradar','Medium'),('co.fable.fable','Medium'),('com.whatsapp.w4b','High')]
assert len(apps)==150 and len(mapping)==150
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
raw_path='android-permissions-batch2-2026-12-04-raw.json'
raw=json.load(open(raw_path)) if os.path.exists(raw_path) else {}
calls=0
for a,(pkg,conf) in zip(apps,mapping):
    if pkg=='unmapped' or pkg in raw: continue
    if calls: time.sleep(2.2)
    calls+=1
    p=subprocess.run(['python3',client,'sdks',pkg],capture_output=True,text=True,timeout=90)
    raw[pkg]=json.loads(p.stdout) if p.returncode==0 else {'error':p.stderr.strip()}
    json.dump(raw,open(raw_path,'w'),ensure_ascii=False,indent=2)
    print(calls,pkg,'ok' if p.returncode==0 else 'ERR',flush=True)
    if p.returncode!=0 and '429' in p.stderr: break
rows=[]
for a,(pkg,conf) in zip(apps,mapping):
    if pkg=='unmapped': continue
    d=raw.get(pkg,{})
    if 'error' in d: continue
    perms=d.get('permissions') or []; cat=a['category']
    r={'Category':cat,'iOS App':a['app'],'Android Package':pkg,'Confidence':conf,'Permissions (n)':len(perms)}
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
    r.update(group(perms)); r['All Permissions']='; '.join(perms); rows.append(r)
path='android-permissions-category-sample-2026-12-04.csv'
existing=list(csv.DictReader(open(path,encoding='utf-8'))); fields=list(existing[0].keys())
existing_pkgs={r['Android Package'] for r in existing}
new=[r for r in rows if r['Android Package'] not in existing_pkgs]
with open(path,'w',newline='',encoding='utf-8') as f:
    w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(existing); w.writerows(new)
print('calls',calls,'new_rows',len(new),'total_rows',len(existing)+len(new),'unmapped',sum(1 for p,c in mapping if p=='unmapped'),'errors',sum(1 for v in raw.values() if 'error' in v),flush=True)
