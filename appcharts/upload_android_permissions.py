#!/usr/bin/env python3
import csv,json,subprocess,sys
csv.field_size_limit(10000000)
csv.field_size_limit(sys.maxsize)
SID='1-oP-mUqIcGBz6riqd_fdrD9nwI54tveHpkfzWZk4B84'
CLI='/opt/hatch/bin/hatch_gws_cli'
TAB='Android Permissions'
path=sys.argv[1] if len(sys.argv)>1 else 'android-permissions-category-sample-2026-12-04.csv'
def run(args):
    p=subprocess.run([CLI]+args,capture_output=True,text=True,timeout=180)
    if p.returncode: raise RuntimeError(p.stderr[:500])
    return json.loads(p.stdout) if p.stdout.strip() else {}
rows=list(csv.DictReader(open(path,encoding='utf-8')))
header=list(rows[0].keys())
def cell(v):
    v='' if v is None else str(v)
    return v[:49000]+'…[truncated in Sheet; full value in CSV]' if len(v)>49000 else v
values=[header]+[[cell(r[h]) for h in header] for r in rows]
meta=run(['sheets','spreadsheets','get','--params',json.dumps({'spreadsheetId':SID,'fields':'sheets(properties(title,sheetId,index))'})])
tabs={s['properties']['title']:s['properties'] for s in meta.get('sheets',[])}
if TAB not in tabs:
    run(['sheets','spreadsheets','batchUpdate','--params',json.dumps({'spreadsheetId':SID}),'--json',json.dumps({'requests':[{'addSheet':{'properties':{'title':TAB,'gridProperties':{'rowCount':max(1000,len(values)+100),'columnCount':len(header)}}}}]})])
    meta=run(['sheets','spreadsheets','get','--params',json.dumps({'spreadsheetId':SID,'fields':'sheets(properties(title,sheetId))'})])
    tabs={s['properties']['title']:s['properties'] for s in meta.get('sheets',[])}
sheet_id=tabs[TAB]['sheetId']
run(['sheets','spreadsheets','batchUpdate','--params',json.dumps({'spreadsheetId':SID}),'--json',json.dumps({'requests':[{'updateSheetProperties':{'properties':{'sheetId':sheet_id,'gridProperties':{'rowCount':max(1000,len(values)+100),'columnCount':len(header)}},'fields':'gridProperties.rowCount,gridProperties.columnCount'}}]})])
run(['sheets','spreadsheets','values','clear','--params',json.dumps({'spreadsheetId':SID,'range':f"'{TAB}'!A1:ZZ5000"})])
# chunk by bytes
start=0; cells=0
while start<len(values):
    chunk=[]; size=0
    while start+len(chunk)<len(values):
        s=len(json.dumps(values[start+len(chunk)]))
        if chunk and size+s>90000: break
        chunk.append(values[start+len(chunk)]); size+=s
    def col_letter(i):
        s=''; i+=1
        while i:
            i,r=divmod(i-1,26); s=chr(65+r)+s
        return s
    rng=f"'{TAB}'!A{start+1}:{col_letter(len(header)-1)}{start+len(chunk)}"
    out=run(['sheets','spreadsheets','values','update','--params',json.dumps({'spreadsheetId':SID,'range':rng,'valueInputOption':'USER_ENTERED'}),'--json',json.dumps({'values':chunk})])
    cells+=out.get('updatedCells',0); start+=len(chunk)
run(['sheets','spreadsheets','batchUpdate','--params',json.dumps({'spreadsheetId':SID}),'--json',json.dumps({'requests':[{'updateSheetProperties':{'properties':{'sheetId':sheet_id,'gridProperties':{'frozenRowCount':1}},'fields':'gridProperties.frozenRowCount'}},{'repeatCell':{'range':{'sheetId':sheet_id,'startRowIndex':0,'endRowIndex':1},'cell':{'userEnteredFormat':{'textFormat':{'bold':True}}},'fields':'userEnteredFormat.textFormat.bold'}}]})])
print(f'{TAB}: {len(values)} rows ({cells} cells)')
