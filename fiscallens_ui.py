"""Run with python -m streamlit run fiscallens_ui.py"""
import streamlit as st
import pandas as pd

st.set_page_config(page_title="FiscalLens India • Uttar Pradesh", layout="wide")
source = "https://prsindia.org/budgets/states/uttar-pradesh-budget-analysis-2026-27"
# FY 2024–25, PRS annexure tables 12 and 13. All amounts in crore.
from pathlib import Path

# Locate our automatically generated dataset
project_root = Path(__file__).resolve().parent

file_path = (
    project_root
    / "data"
    / "processed"
    / "up_finances_2024_25.csv"
)

# Load the dataset
if not file_path.exists():
    st.error("Dataset missing. Run scraper.py first.")
    st.stop()

data = pd.read_csv(file_path)

if data.empty:
    st.error("Dataset is empty.")
    st.stop()

# Extract the first record
record = data.iloc[0]

# Retrieve financial indicators dynamically
own = int(record["own_tax_revenue"])
other = int(record["own_non_tax_revenue"])
share = int(record["central_tax_share"])
grants = int(record["central_grants"])

total = int(record["revenue_receipts"])
budget = int(record["sgst_budget"])
actual = int(record["sgst_actual"])
deficit = int(record["fiscal_deficit"])
gsdp = int(record["gsdp"])

source = record["source_url"]

# Validate revenue components
if abs(own + other + share + grants - total) > 2:
    st.error("Revenue validation failed.")
    st.stop()

def money(n):
    digits = str(abs(int(n)))
    end, head = digits[-3:], digits[:-3]
    while head:
        end = head[-2:] + "," + end
        head = head[:-2]
    return ("−" if n < 0 else "") + "₹" + end

def pct(a, b):
    return f"{100*a/b:.2f}%"

def show(html):
    st.markdown(html, unsafe_allow_html=True)

show("""<style>
.block-container{padding-top:3.9rem;max-width:1250px}
.fl{font-family:system-ui,sans-serif;font-variant-numeric:tabular-nums}
.hero{background:linear-gradient(115deg,#10253e,#103d49);color:white;border-radius:18px;padding:22px 28px;display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:15px}
.brand{letter-spacing:2px;font-size:12px;font-weight:750;color:#85e3d3}
.state{font-size:clamp(26px,3vw,36px);font-weight:650;letter-spacing:-1px}
.hero small{color:#c4d9e2}
.tiles,.panels{display:grid;grid-template-columns:repeat(4,1fr);gap:14px}
.panels{grid-template-columns:1fr 1fr}
.tile,.panel{border:1px solid #839bad47;border-radius:16px;padding:19px;background:#8498af09}
.fl .muted{font-size:13px;opacity:.8}
.value{font-size:clamp(20px,2.1vw,30px);font-weight:650;letter-spacing:-.6px;margin:5px 0}
.line{display:flex;align-items:center;justify-content:space-between;gap:10px;font-size:14px}
.track{height:11px;border-radius:5px;overflow:hidden;background:#8ba1bf25;margin:7px 0 17px}
.track div{height:100%;border-radius:5px}
.panel strong{display:block;font-size:19px;margin-bottom:17px}
.note{padding:15px;border-left:3px solid #dd9841;background:#db953914;border-radius:5px;font-size:14px}
@media(max-width:880px){.tiles{grid-template-columns:1fr 1fr}.panels{grid-template-columns:1fr}}
@media(max-width:450px){.tiles{grid-template-columns:1fr}.line{flex-wrap:wrap}}
</style>""")
show("""<div class="fl hero"><div><div class="brand">FISCALLENS INDIA</div>
<div class="state">Uttar Pradesh</div><small>State finances &nbsp; / &nbsp; FY 2024–25</small></div>
<div><b>Revenue &amp; State GST</b><br><small>Amounts in ₹ crore</small></div></div>""")

metrics = [
    ("Revenue receipts",total,pct(own+other,total)+" from own sources"),
    ("Central transfers",share+grants,pct(share+grants,total)+" of receipts"),
    ("State GST",actual,pct(actual,own)+" of own taxes"),
    ("Fiscal deficit",deficit,pct(deficit,gsdp)+" of GSDP")]
cards = "".join(f'<div class="tile"><div class="muted">{name}</div><div class="value">{money(n)}</div><div class="muted">{detail}</div></div>' for name,n,detail in metrics)
show(f'<div class="fl tiles">{cards}</div>')

overview, scenario, data = st.tabs(["Overview","GST scenario","Data & sources"])
with overview:
    def bar(name,n,base,color,percent=True):
        label = money(n) + (" · "+pct(n,base) if percent else "")
        return f'<div class="line"><span>{name}</span><b>{label}</b></div><div class="track"><div style="background:{color};width:{100*n/base:.4f}%"></div></div>'
    bars = "".join(bar(k,n,total,c) for k,n,c in [
        ("Central tax share",share,"#5489db"),("Own tax revenue",own,"#1bab98"),
        ("Central grants",grants,"#8b83d9"),("Own non-tax revenue",other,"#dc9e43")])
    gap = budget-actual
    show(f"""<div class="fl panels"><div class="panel"><strong>Where revenue came from</strong>{bars}</div>
<div class="panel"><strong>State GST vs budget</strong>
{bar("Original estimate",budget,max(actual,budget),"#5489db",False)}
{bar("Actual receipts",actual,max(actual,budget),"#1bab98",False)}
<div class="note"><b>{money(abs(gap))} crore {'below' if gap>0 else 'above'} budget</b><br>Receipts reached {pct(actual,budget)} of the original estimate.</div></div></div>""")
with scenario:
    change = st.slider("Hypothetical change in State GST (%)",-20,20,-10)
    delta = actual*change/100
    st.caption("All other receipts, expenditure and GSDP stay fixed. This is a scenario, not a forecast.")
    a,b = st.columns(2)
    a.metric("Revised receipts (₹ crore)",money(round(total+delta)))
    b.metric("Revised deficit / GSDP",pct(deficit-delta,gsdp))
with data:
    df = pd.DataFrame({"Indicator":["Revenue receipts","Own tax","Own non-tax","Central tax share","Central grants","SGST actual","SGST budget","Fiscal deficit","GSDP"],"FY 2024-25 (INR crore)":[total,own,other,share,grants,actual,budget,deficit,gsdp]})
    st.dataframe(df,hide_index=True)
    st.caption("State GST is included in own tax revenue. Central transfers combine tax devolution and grants.")
    st.download_button("Download CSV",df.to_csv(index=False),"UP_2024_25.csv","text/csv")
st.caption(f"Ansh Khare  ·  [PRS Legislative Research, Uttar Pradesh Budget 2026–27, tables 12–13]({source})")
