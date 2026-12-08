#!/usr/bin/env python3
import csv,json,subprocess,collections,os
csv.field_size_limit(10000000)
SID='1-oP-mUqIcGBz6riqd_fdrD9nwI54tveHpkfzWZk4B84'; CLI='/opt/hatch/bin/hatch_gws_cli'
def run(args):
    p=subprocess.run([CLI]+args,capture_output=True,text=True,timeout=180)
    if p.returncode: raise RuntimeError(p.stderr[:500])
    return json.loads(p.stdout) if p.stdout.strip() else {}
def col_letter(i):
    s=''; i+=1
    while i:
        i,r=divmod(i-1,26); s=chr(65+r)+s
    return s
def cell(v):
    v='' if v is None else str(v)
    return v[:49000]+'…[truncated in Sheet; full value in CSV]' if len(v)>49000 else v
def upload(tab,header,rows):
    values=[header]+[[cell(r.get(h,'')) for h in header] for r in rows]
    meta=run(['sheets','spreadsheets','get','--params',json.dumps({'spreadsheetId':SID,'fields':'sheets(properties(title,sheetId))'})])
    tabs={s['properties']['title']:s['properties'] for s in meta.get('sheets',[])}
    if tab not in tabs:
        run(['sheets','spreadsheets','batchUpdate','--params',json.dumps({'spreadsheetId':SID}),'--json',json.dumps({'requests':[{'addSheet':{'properties':{'title':tab,'gridProperties':{'rowCount':max(1000,len(values)+100),'columnCount':len(header)}}}}]})])
        meta=run(['sheets','spreadsheets','get','--params',json.dumps({'spreadsheetId':SID,'fields':'sheets(properties(title,sheetId))'})])
        tabs={s['properties']['title']:s['properties'] for s in meta.get('sheets',[])}
    sid=tabs[tab]['sheetId']
    run(['sheets','spreadsheets','batchUpdate','--params',json.dumps({'spreadsheetId':SID}),'--json',json.dumps({'requests':[{'updateSheetProperties':{'properties':{'sheetId':sid,'gridProperties':{'rowCount':max(1000,len(values)+100),'columnCount':len(header)}},'fields':'gridProperties.rowCount,gridProperties.columnCount'}}]})])
    run(['sheets','spreadsheets','values','clear','--params',json.dumps({'spreadsheetId':SID,'range':f"'{tab}'!A1:ZZ100000"})])
    start=0; cells=0
    while start<len(values):
        chunk=[]; size=0
        while start+len(chunk)<len(values):
            s=len(json.dumps(values[start+len(chunk)]))
            if chunk and size+s>90000: break
            chunk.append(values[start+len(chunk)]); size+=s
        rng=f"'{tab}'!A{start+1}:{col_letter(len(header)-1)}{start+len(chunk)}"
        out=run(['sheets','spreadsheets','values','update','--params',json.dumps({'spreadsheetId':SID,'range':rng,'valueInputOption':'USER_ENTERED'}),'--json',json.dumps({'values':chunk})])
        cells+=out.get('updatedCells',0); start+=len(chunk)
    run(['sheets','spreadsheets','batchUpdate','--params',json.dumps({'spreadsheetId':SID}),'--json',json.dumps({'requests':[{'updateSheetProperties':{'properties':{'sheetId':sid,'gridProperties':{'frozenRowCount':1}},'fields':'gridProperties.frozenRowCount'}},{'repeatCell':{'range':{'sheetId':sid,'startRowIndex':0,'endRowIndex':1},'cell':{'userEnteredFormat':{'textFormat':{'bold':True}}},'fields':'userEnteredFormat.textFormat.bold'}}]})])
    print(tab,len(values),'rows',cells,'cells',flush=True)

ios=list(csv.DictReader(open('top9814-enriched-2026-12-04.csv',encoding='utf-8')))
android=list(csv.DictReader(open('android-permissions-category-sample-2026-12-04.csv',encoding='utf-8')))
amap=json.load(open('android_app_map.json'))
ios_by_id={r['App ID']:r for r in ios}
# SDK Evidence long tab
ev=[]
human_cols=['Bot & Application Protection SDK','Account & Commerce Fraud SDK','Device & Behavioral Intelligence SDK','Identity Verification & KYC SDK','Payment Risk & Security SDK','Marketing & Advertising Fraud SDK','LiveRamp SDK','Identity Resolution SDK']
for r in ios:
    for v in [x.strip() for x in (r.get('SDK Vendors') or '').split(';') if x.strip()]:
        ev.append({'iOS App ID':r['App ID'],'App':r['App'],'Category':r['Category'],'Platform':'iOS','Vendor / Artifact':v,'SDK Category':'Mapped vendor','Evidence Type':'AppGoblin mapped vendor','Match Confidence':'High'})
    for c in human_cols:
        for v in [x.strip() for x in (r.get(c) or '').split(';') if x.strip()]:
            ev.append({'iOS App ID':r['App ID'],'App':r['App'],'Category':r['Category'],'Platform':'iOS','Vendor / Artifact':v,'SDK Category':c,'Evidence Type':'iOS SDK artifact','Match Confidence':'High'})
relevant=['fingerprint','socure','sift','riskified','forter','signifyd','lexisnexis','threatmetrix','persona','onfido','jumio','veriff','sumsub','seon','castle','datadome','perimeterx','human','akamai','kasada','arkose','radar','geocomply','appsflyer','adjust','branch','kochava','singular','stripe','paypal','braintree','plaid','kount','transunion','fraudforce','au10tix','yoti','fourthline','daon','incognia','clearsale','sardine','cheq']
for r in android:
    for v in [x.strip() for x in (r.get('Android SDK Vendors') or '').split(';') if x.strip()]:
        ev.append({'iOS App ID':r['iOS App ID'],'App':r['iOS App'],'Category':r['Category'],'Platform':'Android','Vendor / Artifact':v,'SDK Category':'Mapped vendor','Evidence Type':'AppGoblin mapped vendor','Match Confidence':r['Confidence']})
    for v in [x.strip() for x in (r.get('Android Unmapped SDKs') or '').split(';') if x.strip()]:
        if any(k in v.lower() for k in relevant):
            ev.append({'iOS App ID':r['iOS App ID'],'App':r['iOS App'],'Category':r['Category'],'Platform':'Android','Vendor / Artifact':v,'SDK Category':'Relevant unmapped artifact','Evidence Type':'Android unmapped SDK artifact','Match Confidence':r['Confidence']})
upload('SDK Evidence',['iOS App ID','App','Category','Platform','Vendor / Artifact','SDK Category','Evidence Type','Match Confidence'],ev)
# Match QA
qa=[]
for aid,m in amap.items():
    base=ios_by_id.get(aid,{})
    issue=''; nxt=''
    if m['status']=='Unmapped': issue='No Android package mapped'; nxt='Manual Play/AppGoblin recheck or leave unmapped'
    elif m['status']=='Mapped - not enriched': issue='Mapped but Android enrichment not run'; nxt='Run Android batch enrichment'
    elif m['status']=='Enriched - zero permissions': issue='Android payload returned zero permissions'; nxt='Verify package/version; treat signals as missing'
    elif m.get('confidence')=='Medium': issue='Medium-confidence package match'; nxt='Verify developer/title before outreach use'
    else: continue
    qa.append({'iOS App ID':aid,'App':base.get('App',''),'Category':base.get('Category',''),'Android Match Status':m['status'],'Android Package':m.get('package',''),'Match Confidence':m.get('confidence',''),'Batch':m.get('batch',''),'Issue':issue,'Next Action':nxt})
upload('Android Match QA',['iOS App ID','App','Category','Android Match Status','Android Package','Match Confidence','Batch','Issue','Next Action'],qa)
# Dashboard
import openpyxl
wb=openpyxl.load_workbook('/home/hatch/workspace/goals/daily-top-free-apps-digest/hidden_files/master-list-2026-12-06.xlsx',read_only=True,data_only=True)
ws=wb['Master List']; mrows=list(ws.iter_rows(values_only=True)); hdr=mrows[0]; idx={h:i for i,h in enumerate(hdr)}
data=mrows[1:]
def cnt(col,rows=data): return collections.Counter(r[idx[col]] for r in rows if r[idx[col]])
dash=[]
def sec(title): dash.append({'Section':title,'Metric':'','Value':'','Note':''})
def met(m,v,n=''): dash.append({'Section':'','Metric':m,'Value':v,'Note':n})
sec('Coverage'); met('Master apps',len(data)); met('iOS enriched',sum(1 for r in data if r[idx['Enriched Date']])); 
for k,v in cnt('Android Match Status').most_common(): met('Android: '+str(k),v)
sec('Android signals (enriched only)')
for col in ['Android Ad Attribution Signal','Android Geo Compliance Signal','Android Device Intelligence Signal','Android IDV/KYC Signal','Android Functional Capture Signal','Android Evidence Weight']:
    for k,v in cnt(col).most_common(): met(col.replace('Android ','')+': '+str(k),v)
sec('iOS SDK signal categories')
for col in ['Bot & Application Protection SDK','Account & Commerce Fraud SDK','Device & Behavioral Intelligence SDK','Identity Verification & KYC SDK','Payment Risk & Security SDK','Marketing & Advertising Fraud SDK','LiveRamp SDK','Identity Resolution SDK']:
    met(col,sum(1 for r in data if r[idx[col]]))
sec('Vendor platform overlap (mapped vendors)')
ios_v={}; and_v={}
for e in ev:
    if e['Evidence Type']=='AppGoblin mapped vendor':
        (ios_v if e['Platform']=='iOS' else and_v).setdefault(e['Vendor / Artifact'],set()).add(e['iOS App ID'])
both=sorted(set(ios_v)&set(and_v),key=lambda v:-(len(ios_v[v])+len(and_v[v])))[:25]
for v in both: met(v,f"iOS {len(ios_v[v])} / Android {len(and_v[v])}")
sec('Notes'); met('Android permissions are proxy capability surface','Manifest declaration does not prove active use, grant, or collection.'); met('Coverage denominator','Android coverage is partial; use Android Match Status before interpreting blanks.')
upload('Combined Dashboard',['Section','Metric','Value','Note'],dash)
print('evidence',len(ev),'qa',len(qa),'dashboard',len(dash))
