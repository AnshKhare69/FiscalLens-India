"""Run from FiscalLens-India with python src/historical_v09.py."""
from pathlib import Path
import re
import sys
import time
import pandas as pd
import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "data/raw/v09"
OUT = ROOT / "data/processed/v09"
STATES = "Uttar Pradesh|Maharashtra|Gujarat|Karnataka|Tamil Nadu|Kerala|Bihar|Punjab".split("|")
REPORTS = {"2020-21":"2022-23","2021-22":"2023-24","2022-23":"2024-25"}
FIELDS = """gsdp revenue_receipts own_tax_revenue own_non_tax_revenue central_tax_share
central_grants revenue_expenditure capital_outlay fiscal_deficit sgst_actual sgst_budget""".split()
KEYS = ["state","financial_year"]
COLS = KEYS + ["source_url"] + FIELDS

def token(s):
    return re.sub("[^a-z0-9]", "", s.lower())

def field(label):
    if "%" in label:
        return None
    s = token(re.sub(r"^\s*(?:\d+|[a-dA-D])[.)]\s*", "", label))
    s = re.sub("^states?", "", s)
    for prefix, key in [
        ("gsdp","gsdp"), ("grossstatedomesticproduct","gsdp"),
        ("revenuereceipts","revenue_receipts"), ("owntax","own_tax_revenue"),
        ("ownnontax","own_non_tax_revenue"), ("shareincentral","central_tax_share"),
        ("shareofcentral","central_tax_share"), ("grantsinaid","central_grants"),
        ("grantsfrom","central_grants"), ("revenueexpenditure","revenue_expenditure"),
        ("capitaloutlay","capital_outlay"), ("fiscaldeficit","fiscal_deficit")]:
        if s.startswith(prefix):
            return key
    if s in ("gst","sgst","goodsandservicestax","gstsgst","goodsandservicestaxsgst"):
        return "sgst_actual"

def extract(html,year,audit):
    hits = {k:set() for k in FIELDS}
    soup = BeautifulSoup(html, "html.parser")
    fy = token(year)
    for i,t in enumerate(soup.find_all("table"),1):
        a = b = None
        for tr in t.find_all("tr"):
            cells = [c.get_text(" ",strip=True) for c in tr.find_all(["td","th"],recursive=False)]
            if len(cells)<2:
                continue
            h = list(map(token,cells))
            def find(names):
                return next((j for j,v in enumerate(h) if v in names),None)
            actual = find({fy+"actuals",fy+"actual","actuals"+fy,"actual"+fy})
            if actual is not None:
                a = actual
                b = find({fy+x for x in ("be","budget","budgeted","budgetestimate","budgetestimates")})
                continue
            if a is None:
                continue
            k = field(cells[0])
            if not k:
                continue
            def read(key,j):
                if j is None or j>=len(cells):
                    return
                raw = cells[j]
                v = re.sub(r"[,\s*#]","",raw).replace("−","-")
                audit.append(dict(table=i,label=cells[0],indicator=key,raw=raw,column=j+1))
                if re.fullmatch(r"-?\d+(?:\.0+)?",v):
                    hits[key].add(int(float(v)))
            read(k,a)
            if k=="sgst_actual":
                read("sgst_budget",b)
    if not hits["gsdp"]:
        hits["gsdp"].add(None)
    problems = [f"{k}={sorted(v)}" for k,v in hits.items() if len(v)!=1]
    if problems:
        raise ValueError("Missing or conflicting: "+", ".join(problems))
    return {k:next(iter(v)) for k,v in hits.items()}

def validate(d):
    total = sum(d[k] for k in FIELDS[2:6])
    if abs(total-d["revenue_receipts"])>2:
        raise ValueError(f"Receipts mismatch: {total} vs {d['revenue_receipts']}")
    if pd.notna(d["gsdp"]) and d["gsdp"]<=0:
        raise ValueError("Invalid GSDP")
    if min(d[k] for k in ("revenue_receipts","own_tax_revenue","sgst_budget"))<=0 or not 0<d["sgst_actual"]<=d["own_tax_revenue"]:
        raise ValueError("Invalid denominator or SGST outside own taxes")

def main():
    CACHE.mkdir(parents=True,exist_ok=True)
    OUT.mkdir(parents=True,exist_ok=True)
    rows, errors, log = [],[],[]
    for year, report in REPORTS.items():
        for state in STATES:
            slug = state.lower().replace(" ","-")
            url = f"https://prsindia.org/budgets/states/{slug}-budget-analysis-{report}"
            p = CACHE / f"{slug}-{report}.html"
            meta = dict(state=state,financial_year=year,source_url=url)
            audit = []
            try:
                if not p.exists() or "--refresh" in sys.argv:
                    time.sleep(1.5)
                    response = requests.get(url,timeout=35)
                    response.raise_for_status()
                    if b"<table" not in response.content.lower():
                        raise ValueError("No HTML tables returned")
                    p.write_bytes(response.content)
                values = extract(p.read_bytes(),year,audit)
                validate(values)
                rows.append({**meta,**values})
                print("OK",state,year,flush=True)
            except (requests.RequestException,ValueError,OSError) as exc:
                errors.append({**meta,"error":str(exc)})
                print("REVIEW",state,year,exc,flush=True)
            log.extend({**meta,**item} for item in audit)
    history = pd.DataFrame(rows,columns=COLS)
    history.to_csv(OUT/"historical_staging.csv",index=False)
    pd.DataFrame(errors,columns=COLS[:3]+["error"]).to_csv(OUT/"review.csv",index=False)
    pd.DataFrame(log).to_csv(OUT/"source_cells.csv",index=False)
    print(f"Historical records: {len(rows)}/24 | Review: {len(errors)}")
    if errors:
        sys.exit("No combined file written this run. See data/processed/v09/review.csv")
    recent = pd.read_csv(ROOT/"data/processed/fiscal_history_2023_25.csv")[COLS]
    full = pd.concat([history,recent],ignore_index=True).sort_values(KEYS)
    expected = {(s,y) for s in STATES for y in [*REPORTS,"2023-24","2024-25"]}
    if len(full)!=40 or set(full[KEYS].itertuples(index=False,name=None))!=expected or full.drop(columns="gsdp").isna().any().any() or recent.gsdp.isna().any():
        sys.exit("Unexpected coverage or missing data. Check the existing two-year CSV.")
    for row in full.to_dict("records"):
        validate(row)
    full["gsdp"] = full.gsdp.astype("Int64")
    missing = full[full.gsdp.isna()]
    missing[COLS[:3]].to_csv(OUT/"missing_gsdp.csv",index=False)
    print("Missing GSDP:",len(missing))
    print("Complete rows:",len(full)-len(missing))
    dest = OUT/"five_year_staging.csv"
    full.to_csv(dest.with_suffix(".tmp"),index=False)
    dest.with_suffix(".tmp").replace(dest)
    print("Combined records: 40/40",dest)

if __name__=="__main__":
    main()
