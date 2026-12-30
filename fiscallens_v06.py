"""Run from FiscalLens-India with python -m streamlit run fiscallens_v06.py"""
from pathlib import Path
from html import escape
import pandas as pd
import streamlit as st

st.set_page_config(page_title="FiscalLens India | State finances", layout="wide")
path = Path(__file__).resolve().parent / "data/processed/state_finances_2024_25.csv"
fields = "revenue_receipts own_tax_revenue own_non_tax_revenue central_tax_share central_grants revenue_expenditure capital_outlay fiscal_deficit gsdp sgst_actual sgst_budget".split()
expected = {"Uttar Pradesh","Maharashtra","Gujarat","Karnataka","Tamil Nadu","Kerala","Bihar","Punjab"}

def load_data():
    df = pd.read_csv(path)
    missing = set(fields + ["state","financial_year","source_url"]) - set(df)
    if missing:
        raise ValueError("Missing columns: " + ", ".join(sorted(missing)))
    if df.empty or df.isna().any().any():
        raise ValueError("Empty dataset or missing values. Check the scraper report.")
    df["state"] = df.state.str.strip()
    if df.state.duplicated().any() or not df.financial_year.eq("2024-25").all():
        raise ValueError("Expected one FY 2024-25 row per state.")
    for field in fields:
        df[field] = pd.to_numeric(df[field], errors="raise")
    if not df[fields].apply(lambda col: col.map(lambda x: float(x).is_integer())).all().all():
        raise ValueError("Expected whole crore values from the scraper.")
    df["transfers"] = df.central_tax_share + df.central_grants
    df["own"] = df.own_tax_revenue + df.own_non_tax_revenue
    bad = ((df.own + df.transfers - df.revenue_receipts).abs() > 2)
    bad |= (df[["gsdp","revenue_receipts","own_tax_revenue","sgst_budget"]] <= 0).any(axis=1)
    bad |= (df.sgst_actual < 0) | (df.sgst_actual > df.own_tax_revenue)
    if bad.any():
        raise ValueError("Check revenue or denominators for " + ", ".join(df.state[bad]))
    df["Central transfers (%)"] = 100 * df.transfers / df.revenue_receipts
    df["Own revenue (%)"] = 100 * df.own / df.revenue_receipts
    df["GST share of own taxes (%)"] = 100 * df.sgst_actual / df.own_tax_revenue
    df["Fiscal deficit / GSDP (%)"] = 100 * df.fiscal_deficit / df.gsdp
    df["GST vs budget (%)"] = 100 * (df.sgst_actual - df.sgst_budget) / df.sgst_budget
    return df.sort_values("state").set_index("state")

try:
    df = load_data()
except (OSError, ValueError) as error:
    st.error(f"Could not load {path.name}. {error}")
    st.code("python src/multi_state_scraper.py")
    st.stop()

def money(value):
    n = round(value)
    head, tail = str(abs(n))[:-3], str(abs(n))[-3:]
    while head:
        tail = head[-2:] + "," + tail
        head = head[:-2]
    return ("−" if n < 0 else "") + "₹" + tail

def show(html):
    st.markdown(html, unsafe_allow_html=True)

show("""<style>
.block-container{padding-top:4.2rem;max-width:1240px}
.fl{font-family:system-ui,sans-serif;font-variant-numeric:tabular-nums}
.banner{background:linear-gradient(112deg,#10253e,#0e5056);padding:20px 26px;border-radius:17px;color:white;display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px}
.brand{font-weight:750;letter-spacing:2px;color:#8ae8d6;font-size:12px}
.big{font-size:30px;font-weight:700;letter-spacing:-1px}
.tiles,.panels{display:grid;gap:14px;grid-template-columns:repeat(4,1fr)}
.panels{grid-template-columns:1fr 1fr}
.tile,.panel{border:1px solid #8299ad50;background:#8299ad09;padding:18px;border-radius:15px}
.minor{font-size:13px;opacity:.8}
.num{font-weight:670;font-size:clamp(20px,2.2vw,29px);margin:6px 0}
.panel strong{display:block;font-size:19px;margin-bottom:18px}
.row{display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap;font-size:14px}
.track{height:10px;border-radius:8px;background:#8ba1bf30;margin:7px 0 16px;overflow:hidden}
.track div{height:100%;border-radius:8px}
.note{background:#8299ad14;padding:14px;font-size:14px;border-radius:7px}
@media(max-width:900px){.tiles{grid-template-columns:1fr 1fr}.panels{grid-template-columns:1fr}}
@media(max-width:460px){.tiles{grid-template-columns:1fr}}
</style>""")
states = df.index.tolist()
start = states.index("Uttar Pradesh") if "Uttar Pradesh" in states else 0
show(f'<div class="fl banner"><div><div class="brand">FISCALLENS INDIA</div><div class="big">State finances</div></div><div>FY 2024–25 · {len(states)} states<br><small>Amounts in ₹ crore</small></div></div>')
if expected - set(states):
    st.warning("Missing from this run: " + ", ".join(sorted(expected-set(states))))
state = st.selectbox("Explore a state",states,index=start)
r = df.loc[state]
metrics = [
    ("Revenue receipts",r.revenue_receipts,f"{r['Own revenue (%)']:.2f}% from own sources"),
    ("Central transfers",r.transfers,f"{r['Central transfers (%)']:.2f}% of receipts"),
    ("State GST",r.sgst_actual,f"{r['GST share of own taxes (%)']:.2f}% of own taxes"),
    ("Fiscal deficit",r.fiscal_deficit,f"{r['Fiscal deficit / GSDP (%)']:.2f}% of GSDP")]
show('<div class="fl tiles">'+''.join(f'<div class="tile"><div class="minor">{label}</div><div class="num">{money(value)}</div><div class="minor">{detail}</div></div>' for label,value,detail in metrics)+'</div>')

def bar(label,value,base,color,percent=True):
    width = 100*value/base
    text = money(value) + (f" · {width:.2f}%" if percent else "")
    return f'<div class="row"><span>{escape(label)}</span><b>{text}</b></div><div class="track"><div style="width:{max(0,min(width,100))}%;background:{color}"></div></div>'

def cite(name):
    url = df.loc[name,"source_url"]
    if url.startswith("https://prsindia.org/"):
        st.caption(f"[{name} · PRS Legislative Research]({url})")

overview, comparison, scenario, sources = st.tabs(["Overview","Compare states","GST scenario","Data & sources"])
with overview:
    bars = "".join(bar(label,value,r.revenue_receipts,color) for label,value,color in [
        ("Central tax share",r.central_tax_share,"#538ae1"),("Own tax revenue",r.own_tax_revenue,"#16ac99"),
        ("Central grants",r.central_grants,"#9886e2"),("Own non-tax revenue",r.own_non_tax_revenue,"#df9c42")])
    base = max(r.sgst_actual,r.sgst_budget)
    gst = bar("Original estimate",r.sgst_budget,base,"#538ae1",False)+bar("Actual receipts",r.sgst_actual,base,"#16ac99",False)
    gap = r.sgst_actual-r.sgst_budget
    result = "On budget" if gap==0 else f"{money(abs(gap))} crore {'above' if gap>0 else 'below'} budget"
    show(f'<div class="fl panels"><div class="panel"><strong>Where revenue came from</strong>{bars}</div><div class="panel"><strong>State GST vs budget</strong>{gst}<div class="note"><b>{result}</b><br>Receipts reached {100*r.sgst_actual/r.sgst_budget:.2f}% of the estimate.</div></div></div>')
    cite(state)

with comparison:
    options = [s for s in states if s!=state]
    if options:
        other = st.selectbox("Compare with",options,index=options.index("Maharashtra") if "Maharashtra" in options else 0)
        columns = list(df.columns[-5:])
        rows = []
        for col in columns:
            a,b = r[col], df.loc[other,col]
            rows.append([col,f"{a:.2f}%",f"{b:.2f}%",f"{a-b:+.2f} pp"])
        st.dataframe(pd.DataFrame(rows,columns=["Indicator",state,other,"Difference"]),hide_index=True)
        st.caption(f"Difference = {state} minus {other}, in percentage points (pp). Positive GST vs budget means receipts exceeded the estimate.")
        cite(other)
    st.subheader("Central transfers as a share of revenue receipts")
    chart = df["Central transfers (%)"].sort_values(ascending=False)
    show('<div class="fl panel">'+''.join(f'<div class="row">{escape(s)}<b>{v:.2f}%</b></div><div class="track"><div style="width:{v}%;background:{"#16ac99" if s==state else "#538ae1"}"></div></div>' for s,v in chart.items())+'</div>')
    st.caption("Shares describe revenue composition. They do not measure governance quality.")

with scenario:
    change = st.slider("Change in actual State GST (%)",-20,20,-10)
    delta = r.sgst_actual * change / 100
    a,b = st.columns(2)
    a.metric("Revised revenue receipts (₹ crore)",money(r.revenue_receipts+delta))
    b.metric("Revised fiscal deficit / GSDP",f"{100*(r.fiscal_deficit-delta)/r.gsdp:.2f}%")
    st.caption("All other receipts, expenditure and GSDP stay fixed. This is a hypothetical scenario.")

with sources:
    st.dataframe(r.rename("Value").astype(str).to_frame())
    cite(state)
    st.caption("State GST is included in own tax revenue. Central transfers combine tax devolution and grants. CSV files include calculated percentages.")
    st.download_button("Download selected state",df.loc[[state]].to_csv().encode("utf-8-sig"),state.replace(" ","_")+"_2024_25.csv","text/csv")
    st.download_button("Download all states",df.to_csv().encode("utf-8-sig"),"FiscalLens_2024_25.csv","text/csv")
st.caption("Ansh Khare · FiscalLens India")
