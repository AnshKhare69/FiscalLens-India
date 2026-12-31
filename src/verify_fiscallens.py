"""Offline FiscalLens v1.5 consistency checks. Save in src/. Run from project root."""
import csv, math, sqlite3, sys
from pathlib import Path
from urllib.parse import urlsplit
from contextlib import closing
from datetime import datetime

root = Path(__file__).resolve().parent.parent
db = root/'database/fiscallens_v09.db'
folder = root/'data/processed/v09'
keys = ['state','financial_year']
fields = 'gsdp revenue_receipts own_tax_revenue own_non_tax_revenue central_tax_share central_grants revenue_expenditure capital_outlay fiscal_deficit sgst_actual sgst_budget'.split()
meta = ['source_url','gsdp_source_url','gsdp_source_note']
states = 'Bihar|Gujarat|Karnataka|Kerala|Maharashtra|Punjab|Tamil Nadu|Uttar Pradesh'.split('|')
years = ['2020-21','2021-22','2022-23','2023-24','2024-25']
expected = {(s,y) for s in states for y in years}
issues = []
def flag(level, location, message):
    issues.append([level,location,message])

def index(rows,name,staging=False):
    result={}
    for row in rows:
        d=dict(row)
        k=tuple(d[x] for x in keys)
        if k in result: flag('ERROR',name,str(k)+' duplicate')
        for f in fields:
            if staging and f=='gsdp' and not d[f] and k[1] in years[:2]:
                d[f]=None
                continue
            try:
                n=float(d[f])
                if not math.isfinite(n) or not n.is_integer(): raise ValueError
                d[f]=int(n)
            except (ValueError,TypeError):
                flag('ERROR',str(k),name+' invalid '+f)
                d[f]=None
        result[k]=d
    for k in set(result)^expected: flag('ERROR',name,'Missing or unexpected '+str(k))
    return result

def main():
    with closing(sqlite3.connect(db.as_uri()+'?mode=ro',uri=True)) as con:
        if con.execute('PRAGMA integrity_check').fetchall()!=[('ok',)]:
            flag('ERROR','SQLite','Integrity check failed')
        if con.execute('PRAGMA foreign_key_check').fetchall():
            flag('ERROR','SQLite','Foreign key violations')
        if con.execute('SELECT count(*) FROM states').fetchone()[0]!=8 or con.execute('SELECT count(*) FROM state_finances').fetchone()[0]!=40:
            flag('ERROR','SQLite','Expected 8 states and 40 records')
        con.row_factory=sqlite3.Row
        data=index(con.execute('SELECT state_name AS state,f.* FROM state_finances f JOIN states USING(state_id)'),'SQLite')
    for filename,stage in [('fiscal_history_2020_25.csv',False),('five_year_staging.csv',True)]:
        with (folder/filename).open(encoding='utf-8-sig',newline='') as handle:
            other=index(csv.DictReader(handle),filename,stage)
        for k in data.keys() & other.keys():
            for f in fields+(['source_url'] if stage else meta):
                if stage and f=='gsdp' and other[k][f] is None: continue
                if data[k][f]!=other[k][f]: flag('ERROR',str(k),filename+' differs on '+f)
    for k,d in sorted(data.items()):
        for f in meta[:2]:
            u=urlsplit(d[f] or '')
            host=(u.hostname or '').lower()
            if u.scheme not in ('http','https') or not host:
                flag('ERROR',str(k),'Malformed '+f)
            elif host not in ('prsindia.org','www.prsindia.org','ecostatistics.arunachal.gov.in'):
                flag('REVIEW',str(k),'Check '+f+' domain '+host)
        if not (d['gsdp_source_note'] or '').strip(): flag('ERROR',str(k),'Missing GSDP source note')
        if any(d[f] is None for f in fields): continue
        if min(d[f] for f in ['gsdp','sgst_budget','sgst_actual','own_tax_revenue','revenue_receipts'])<=0 or d['sgst_actual']>d['own_tax_revenue']:
            flag('ERROR',str(k),'Invalid amount or SGST exceeds own taxes')
        diff=sum(d[f] for f in fields[2:6])-d['revenue_receipts']
        if abs(diff)>2: flag('ERROR',str(k),f'Revenue mismatch {diff} crore')
        if abs(d['sgst_actual']-d['sgst_budget'])>0.25*d['sgst_budget']:
            flag('REVIEW',str(k),'SGST differs from budget by over 25%. Check original table.')
    # Regression checks against previously recorded figures, not independent verification.
    for k,values in [(('Uttar Pradesh','2022-23'),(64141,77653)),(('Uttar Pradesh','2024-25'),(82872,114249)),(('Maharashtra','2024-25'),(163151,155756))]:
        if k in data and tuple(data[k][f] for f in ('sgst_actual','sgst_budget'))!=values:
            flag('REVIEW',str(k),'SGST changed since earlier extraction. Check for revisions.')
    print('Unique database records:',len(data))
    print('Financial fields per record:',len(fields))
    print('Checks cover consistency only. Source documents were not downloaded.')

if __name__=='__main__':
    try: main()
    except (OSError,sqlite3.Error,KeyError,ValueError,csv.Error) as exc:
        flag('ERROR','Incomplete audit',str(exc))
    out=root/'reports'
    out.mkdir(exist_ok=True)
    report=out/datetime.now().strftime('audit_%Y%m%d_%H%M%S_%f.csv')
    with report.open('x',newline='',encoding='utf-8-sig') as fh:
        w=csv.writer(fh)
        w.writerow(['severity','location','finding'])
        w.writerows(issues)
    errors=sum(x[0]=='ERROR' for x in issues)
    for row in issues[:10]: print(*row,sep=' | ')
    print('Errors:',errors,'| Review flags:',len(issues)-errors)
    print('Report:',report)
    sys.exit(1 if errors else 0)
