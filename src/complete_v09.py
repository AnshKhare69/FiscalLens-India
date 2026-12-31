"""Run python src/complete_v09.py from FiscalLens-India."""
from pathlib import Path
import sqlite3
import pandas as pd

root = Path(__file__).resolve().parent.parent
out = root / "data/processed/v09"
db_path = root / "database/fiscallens_v09.db"
source = "https://ecostatistics.arunachal.gov.in/State%20Publications/State%20Domestic%20Product%202022-23.pdf#page=48"
# Statement 1, current prices, 2011-12 series, crore, as of 15 March 2023.
# Explicit transcription so this step can run offline.
values = {
    "Bihar": (587154,675448), "Gujarat": (1636781,1957583),
    "Karnataka": (1625073,1962725), "Kerala": (771009,906921),
    "Maharashtra": (2627542,3108022), "Punjab": (530340,583891),
    "Tamil Nadu": (1808239,2065436), "Uttar Pradesh": (1641801,1916913)
}
years = ["2020-21","2021-22","2022-23","2023-24","2024-25"]
keys = ["state","financial_year"]
fields = """gsdp revenue_receipts own_tax_revenue own_non_tax_revenue central_tax_share central_grants
revenue_expenditure capital_outlay fiscal_deficit sgst_actual sgst_budget""".split()
df = pd.read_csv(out/"five_year_staging.csv")[keys+["source_url"]+fields].copy()
expected = {(s,y) for s in values for y in years}
if len(df)!=40 or set(zip(df.state,df.financial_year))!=expected:
    raise SystemExit("Expected exactly one row per state and year. Check staging and review.csv.")
df["gsdp_source_url"] = df.source_url
df["gsdp_source_note"] = "PRS report for this row"
count = 0
for i,r in df.iterrows():
    if pd.isna(r.gsdp) and r.financial_year in years[:2]:
        df.at[i,"gsdp"] = values[r.state][years.index(r.financial_year)]
        df.at[i,"gsdp_source_url"] = source
        df.at[i,"gsdp_source_note"] = "Statement 1, current prices, 2011-12 series, 2023-03-15, INR crore"
        count += 1
if df.isna().any().any():
    raise SystemExit("Unexpected missing values. Stopping before export.")
for col in fields:
    v = pd.to_numeric(df[col])
    if (v%1!=0).any():
        raise SystemExit("Check non-integer amounts in "+col)
    df[col] = v.astype("int64")
if (df[["gsdp","revenue_receipts","sgst_budget","own_tax_revenue","sgst_actual"]]<=0).any().any() or (df.sgst_actual>df.own_tax_revenue).any():
    raise SystemExit("Invalid amount or SGST above own taxes.")
if ((df[fields[2:6]].sum(axis=1)-df.revenue_receipts).abs()>2).any():
    raise SystemExit("Revenue totals do not reconcile.")
db_path.parent.mkdir(exist_ok=True)
states = {s:i for i,s in enumerate(sorted(values),1)}
con = sqlite3.connect(db_path)
try:
    con.execute("PRAGMA foreign_keys=ON")
    with con:
        con.execute("BEGIN")
        con.execute("CREATE TABLE IF NOT EXISTS states(state_id INTEGER PRIMARY KEY, state_name TEXT UNIQUE NOT NULL)")
        con.execute("CREATE TABLE IF NOT EXISTS state_finances(id INTEGER PRIMARY KEY, state_id INTEGER NOT NULL REFERENCES states(state_id), financial_year TEXT NOT NULL, " +
                    ", ".join(f"{f} INTEGER NOT NULL" for f in fields) +
                    ", source_url TEXT NOT NULL, gsdp_source_url TEXT NOT NULL, gsdp_source_note TEXT NOT NULL, UNIQUE(state_id,financial_year))")
        con.executemany("INSERT OR IGNORE INTO states(state_name) VALUES (?)",[(s,) for s in states])
        ids = dict(con.execute("SELECT state_name,state_id FROM states"))
        cols = fields + ["source_url","gsdp_source_url","gsdp_source_note"]
        sql = "INSERT INTO state_finances(state_id,financial_year,"+",".join(cols)+") VALUES ("+",".join(["?"]*(2+len(cols)))+") ON CONFLICT(state_id,financial_year) DO UPDATE SET "+",".join(f"{c}=excluded.{c}" for c in cols)
        for r in df.to_dict("records"):
            con.execute(sql,[ids[r["state"]],r["financial_year"]]+[r[c] for c in cols])
        readback = pd.read_sql_query("SELECT state_name AS state,financial_year,"+",".join(cols)+" FROM states JOIN state_finances USING(state_id) ORDER BY state,financial_year",con)
        pd.testing.assert_frame_equal(df[keys+cols].sort_values(keys).reset_index(drop=True),readback,check_dtype=False)
        if con.execute("PRAGMA foreign_key_check").fetchall():
            raise ValueError("Foreign key error")
finally:
    con.close()
readback.to_csv(out/"fiscal_history_2020_25.csv",index=False)
print("GSDP gaps filled:",count)
print("Verified SQLite records:",len(readback))
print("Missing cells:",int(readback.isna().sum().sum()))
print("Saved:",db_path)
print(readback.groupby("financial_year").size())
