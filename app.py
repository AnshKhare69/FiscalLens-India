"""Run from the project root with python -m streamlit run fiscallens_v15.py"""
import sqlite3
from contextlib import closing
from pathlib import Path
import pandas as pd
import streamlit as st

st.set_page_config(page_title="FiscalLens India · State finances", layout="wide",initial_sidebar_state="auto")
path = Path(__file__).resolve().parent / "database/fiscallens_v09.db"
years = ["2020-21","2021-22","2022-23","2023-24", "2024-25"]
fields = """gsdp revenue_receipts own_tax_revenue own_non_tax_revenue central_tax_share
central_grants revenue_expenditure capital_outlay fiscal_deficit sgst_actual sgst_budget""".split()

def money(n):
    digits = str(round(abs(n)))
    head, tail = digits[:-3], digits[-3:]
    while head:
        tail = head[-2:] + "," + tail
        head = head[:-2]
    return ("−" if n < 0 else "") + "₹" + tail

try:
    sql = """
    WITH history AS (
      SELECT s.state_name AS state, f.*,
             LAG(sgst_actual) OVER (
               PARTITION BY f.state_id ORDER BY financial_year
             ) AS previous_actual,
             DENSE_RANK() OVER (
               PARTITION BY financial_year ORDER BY sgst_actual DESC
             ) AS sgst_rank
      FROM state_finances AS f JOIN states AS s USING (state_id)
      WHERE financial_year IN (?, ?, ?, ?, ?)
    )
    SELECT *,
           100.0 * (sgst_actual - previous_actual) / NULLIF(previous_actual,0) AS growth_pct,
           100.0 * (sgst_budget - previous_actual) / NULLIF(previous_actual,0) AS target_pct,
           sgst_actual - sgst_budget AS gap,
           100.0 * (sgst_actual - sgst_budget) / NULLIF(sgst_budget,0) AS deviation
    FROM history ORDER BY state, financial_year
    """
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)) as db:
        report = pd.read_sql_query(sql, db, params=years)
    df = report
    keys = ["state", "financial_year"]
    df = df[keys + ["source_url","gsdp_source_url","gsdp_source_note"] + fields].copy()
    df[fields] = df[fields].apply(pd.to_numeric)
    if df.isna().any().any() or df.duplicated(keys).any():
        raise ValueError("Missing values or duplicate state-year pairs.")
    if (len(df) != 40 or df.state.nunique() != 8 or set(df.financial_year) != set(years)):
        raise ValueError("Expected eight states with all five financial years.")
    if (df[["gsdp","revenue_receipts","own_tax_revenue","sgst_budget","sgst_actual"]] <= 0).any().any():
        raise ValueError("Check denominators before calculating ratios.")
    own = df.own_tax_revenue + df.own_non_tax_revenue
    transfers = df.central_grants + df.central_tax_share
    if (abs(own + transfers - df.revenue_receipts) > 2).any():
        raise ValueError("Revenue components differ from receipts by over ₹2 crore.")
except (sqlite3.Error, pd.errors.DatabaseError, OSError, ValueError, KeyError) as err:
    st.error(f"Check {path} — {err}")
    st.stop()

import altair as alt
df = report.copy()
df["Transfer share"] = 100*transfers/df.revenue_receipts
df["Own revenue share"] = 100*own/df.revenue_receipts
df["Deficit / GSDP"] = 100*df.fiscal_deficit/df.gsdp
df["SGST / own taxes"] = 100*df.sgst_actual/df.own_tax_revenue
amounts = {"State GST":"sgst_actual","Revenue receipts":"revenue_receipts",
           "Capital outlay":"capital_outlay","Fiscal deficit":"fiscal_deficit"}
metrics = {**amounts, **{k:k for k in ["Transfer share","Own revenue share","Deficit / GSDP","SGST / own taxes"]},"SGST vs budget":"deviation"}
states = sorted(df.state.unique())
def chart(frame, unit, rank=False):
    data = frame.rename_axis("FY").reset_index().melt("FY",var_name="Series",value_name="Value")
    line = alt.Chart(data).mark_line(point=True,strokeWidth=3).encode(
        x=alt.X("FY:O",title=None,axis=alt.Axis(labelAngle=0)),
        y=alt.Y("Value:Q",title=unit,scale=alt.Scale(domain=[8,1]) if rank else alt.Scale(zero=True)),
        color=alt.Color("Series:N",scale=alt.Scale(range=["#14b8a6","#6098f5"]),legend=alt.Legend(orient="top",title=None)),
        tooltip=["FY","Series",alt.Tooltip("Value:Q",format=",.2f")])
    st.altair_chart(line.properties(height=260),width="stretch")

def download(frame,name):
    st.download_button("Download "+name.replace("_"," "),frame.to_csv().encode("utf-8-sig"),name+".csv","text/csv")

from html import escape
from base64 import b64encode
def illustration(svg):
    src=b64encode(svg.replace("<svg ",'<svg xmlns="http://www.w3.org/2000/svg" ').encode()).decode()
    return f'<img alt="" src="data:image/svg+xml;base64,{src}">'
st.markdown("""<style>
.block-container{max-width:1560px;padding:4rem 3vw 3rem}
[data-testid="stSidebar"]{background:#101f32;color:#ecf4fa}
[data-testid="stSidebarContent"]{padding-top:0}
[data-testid="stSidebarUserContent"]{padding:0 1.1rem 1rem}
[data-testid="stSidebar"] [data-testid=stVerticalBlock]{gap:.25rem}
[data-testid="stSidebar"] button[kind]{justify-content:flex-start!important;border:0!important;color:#c8d6e4;background:transparent;border-radius:9px;padding:.45rem .85rem;min-height:39px}
[data-testid="stSidebar"] button[kind]:hover{background:#21384c;color:white}
[data-testid="stSidebar"] button[kind=primary]{background:#194449;color:#89f2da;font-weight:650;box-shadow:inset 3px 0 #42d5b1}
[data-testid="stSidebar"] button[kind]>div{justify-content:flex-start!important;width:100%}
[data-testid="stSidebar"] button p{color:inherit;font-size:15px}
[data-testid="stSidebar"] [data-testid="stIconMaterial"]{color:inherit}
.brand{display:flex;align-items:center;gap:12px;white-space:nowrap;font-size:19px;font-weight:750;letter-spacing:-1px;color:white;padding:0 12px 16px}
.brand em{color:#74e1c6;font-style:normal}
.group,.kicker{font-size:11px;letter-spacing:1.7px;font-weight:700;text-transform:uppercase}
.group{padding:10px 13px 12px;line-height:1.6;color:#92abc2}
.sidefoot{margin:24px 10px;padding-top:18px;border-top:1px solid #314358;color:#9eb4c9;font-size:13px;line-height:1.8}
.kicker{color:#159d89;padding-top:2px}
.headline{font-size:clamp(24px,2.45vw,38px);font-weight:730;letter-spacing:-1.3px;line-height:1.3}
.grid14{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px}
.tile{padding:17px 18px 10px;border:1px solid #8192a540;border-radius:16px;background:linear-gradient(145deg,#879aaf09,transparent);overflow:hidden}
.tile strong{font-size:clamp(21px,2.05vw,34px);letter-spacing:-1px;display:block;margin:3px 0}
.tile small,.faint{opacity:.75;font-size:13px}
.tile img{display:block;margin-top:10px;width:100%;height:38px;object-fit:fill}
.tag{font-size:14px;font-weight:550}
.flrow{display:flex;align-items:center;gap:8px;margin:17px 0;font-size:14px;flex-wrap:wrap}
.flrow i{width:9px;height:9px;border-radius:3px}
.flrow span{margin-left:auto;font-variant-numeric:tabular-nums}
.accent14{border-radius:12px;background:#15ac9412;padding:14px 18px;border-left:4px solid #10aa96;font-size:15px}
[data-testid=stMain] h3{letter-spacing:-.5px;font-size:1.24rem}
[data-testid=stMain] button[kind=secondary]{border-radius:10px}
@media(max-width:1050px){.grid14{grid-template-columns:repeat(2,minmax(0,1fr));gap:9px}.tile{padding:13px}.tile img{height:26px}.block-container{padding-inline:16px}}
@media(max-width:540px){.tile{padding:10px}.tile small{font-size:11px}.tag{font-size:13px}.tile strong{font-size:19px}}
</style>""",unsafe_allow_html=True)

def parliament_art():
    # Engraved circular facade with foreshortened columns.
    from math import sin,cos,pi
    s = ['''<svg viewBox="0 0 550 204" width="550" height="204">
    <defs><linearGradient id="stone" x2="0" y2="1"><stop stop-color="#ffda99"/><stop offset="1" stop-color="#bc7a47"/></linearGradient>
    <pattern id="h" width="3" height="3" patternUnits="userSpaceOnUse"><path d="M0 0H3" stroke="#462920" opacity=".4"/></pattern></defs>
    <circle cx="341" cy="119" r="107" fill="#f6ba68"/><circle cx="341" cy="119" r="118" fill="none" stroke="#f6ba68" opacity=".45"/>
    <circle cx="341" cy="119" r="130" fill="none" stroke="#f6ba68" opacity=".28"/>
    <g fill="none" stroke="#ffe6ad" opacity=".74"><path d="M130 46q7 -3 13 4q4 -8 12 -7M165 32q5 -2 10 3q4 -6 9 -5M110 67q5 -3 10 1q2 -5 8 -5M463 46q5 -3 10 1q2 -5 8 -5"/></g>
    <path d="M40 200Q110 92 224 158T550 82V204Z" fill="#34716d"/>
    <path d="M332 93V20" stroke="#fff2c6" stroke-width="2"/>
    <path d="M333 22q18 -7 38 0v24q-20 -7 -38 0" fill="#fff"/>
    <path d="M333 22q18 -7 38 0v8q-20 -7 -38 0" fill="#ff8b30"/>
    <path d="M333 38q18 -7 38 0v8q-20 -7 -38 0" fill="#078650"/>
    <circle cx="352" cy="30.5" r="3" stroke="#26395f" fill="none"/>
    <path d="M219 110V85Q332 40 445 85V110Z" fill="#73453a"/>
    <path d="M216 86Q332 39 448 86" stroke="#ffe0a2" stroke-width="6" fill="none"/>''']
    for i in range(-9,10):
        s.append(f'<rect x="{330+i*11}" y="{69+.23*i*i}" width="5" height="30" fill="#e6ad6f"/>')
    def band(y,height,colour):
        s.append(f'<path d="M76 {y+37} Q332 {y-37} 588 {y+37}v{height}Q332 {y-37+height} 76 {y+37+height}Z" fill="{colour}"/>')
    band(78,132,"#392c2a")
    for i in range(-20,21):
        t=i*pi/42
        x=332+254*sin(t)
        y=79+37*sin(t)**2
        s.append(f'<g transform="translate({x} {y}) scale({.38+.62*cos(t)} 1)"><path d="M-7 13H7V18H5V72H7V78H-7V72H-5V18H-7Z" fill="url(#stone)"/><path d="M-4 18v54" stroke="#fff0b9" stroke-width="2"/><path d="M3 18v54" stroke="#995934" stroke-width="2"/><path d="M-6 20H6M-6 69H6" stroke="#b87847"/></g>')
    for y,depth,colour in [(76,3,"#ffe1a3"),(79,8,"#aa5d37"),(82,2,"#e59b55"),(87,4,"#ffe5b6"),(92,3,"#b47445"),(155,5,"#ffd190"),(160,48,"#984b32"),(163,38,"url(#h)"),(169,2,"#ec985b"),(188,3,"#f0ac69")]:
        band(y,depth,colour)
    for i in range(-10,11):
        s.append(f'<rect x="{326+i*23}" y="{174+i*i*.29}" width="11" height="13" fill="#3b2a25"/>')
    s.append('''<path d="M287 205v-34q45-27 90 0v34" fill="#48291e" stroke="#f0b976" stroke-width="5"/>
    <path d="M0 204Q30 182 49 186Q64 149 83 165Q98 131 119 171Q147 151 149 182Q173 171 185 196L267 204M418 204Q429 177 451 187Q463 148 490 167Q506 120 525 151Q549 125 562 135V204" fill="#0d3937"/></svg>''')
    return illustration("".join(s))

st.markdown("""<style>
[data-testid=stAppViewContainer],[data-testid=stHeader]{background:color-mix(in srgb,var(--background-color,Canvas) 95%,#6b9386)}
[data-testid=stSidebar]{background:linear-gradient(160deg,#092f32,#0b2229 75%)}
[data-testid=stSidebar] button[kind=primary]{background:#e8bd78;color:#142e2d;box-shadow:none}
[data-testid=stSidebar] button[kind=primary]:hover{background:#ffda9f;color:#142e2d}
.brand em{color:#e8bd78}
.banner15{position:relative;overflow:hidden;border-radius:22px;background:linear-gradient(115deg,#092f32 20%,#165c58);isolation:isolate;color:#fff7e5;padding:28px 32px;min-height:175px;display:flex;align-items:center}
.banner15 img{position:absolute;right:0;bottom:0;height:100%;width:auto;max-width:55%;object-fit:contain;object-position:right bottom;z-index:-1}
.banner15 .eyebrow{color:#f3c783;font-size:11px;letter-spacing:2px;font-weight:700;text-transform:uppercase}
.banner15 .state15{font:normal clamp(33px,3.8vw,60px)/1.2 Georgia,serif;letter-spacing:-1.5px;margin:7px 0}
.banner15 .details{font-size:14px;color:#c4e3dc}
.tile,[data-testid=stVerticalBlockBorderWrapper], [data-testid=stMain] [data-testid=stVerticalBlock][style*="border: 1px"]{background:var(--background-color,Canvas);box-shadow:0 4px 16px #0a313508}
.tile{transition:transform .2s ease,box-shadow .2s ease;border-color:#78958f44}
.tile:hover{transform:translateY(-3px);box-shadow:0 9px 24px #16363415}
.tile strong{font-weight:650;letter-spacing:-1.1px}
.tile small{font-variant-numeric:tabular-nums}
.tile .tag{display:flex;align-items:center;gap:7px}
.tile .tag i{height:9px;width:9px;border-radius:3px}
.ring{height:140px;width:140px;border-radius:50%;display:grid;place-items:center;margin:0 auto}
.ring>div{background:var(--background-color,Canvas);border-radius:50%;height:106px;width:106px;display:flex;flex-direction:column;align-items:center;justify-content:center;font-size:12px}
.ring b{font-size:22px;letter-spacing:-.7px}
.flrow{margin:9px 0;font-size:13px}
.accent14{background:#13988713}
.block-container{padding-top:3.6rem}
.kicker{color:#299684}
@media(max-width:760px){.banner15{padding:18px;min-height:147px}.banner15 img{max-width:52%;opacity:.85}.banner15 .details{font-size:12px;max-width:47%}.banner15 .state15{font-size:28px;max-width:61%}.banner15 .eyebrow{font-size:9px;letter-spacing:1px}}
@media(prefers-reduced-motion:reduce){.tile:hover{transform:none}}
</style>""",unsafe_allow_html=True)

groups={
 "State finances":[("Overview","Overview","space_dashboard"),("Five-year trends","Five-year trends","monitoring"),("SGST budget","GST performance","receipt_long")],
 "Analysis":[("Compare","Compare states","compare_arrows"),("Rankings","Rankings","leaderboard"),("Scenario","Budget simulator","tune")],
 "Research":[("Constitution","Constitution","balance"),("Parliament","Parliament","account_balance"),("Policy brief","Policy brief","article"),("Sources","Data & sources","database")]}
def jump(dest):
    st.session_state["destination"]=dest
page=st.session_state.setdefault("destination","Overview")
with st.sidebar:
    st.html('<div class="brand">'+illustration('<svg width="36" height="36" viewBox="0 0 36 36"><rect width="36" height="36" rx="10" fill="#e8bd78"/><path d="M8 26V17H13V26ZM16 26V11H21V26ZM24 26V7H29V26Z" fill="#102439"/></svg>')+'<div>FiscalLens <em>India</em></div></div>')
    for group,items in groups.items():
        st.html(f'<div class="group">{group}</div>')
        for dest,title,icon in items:
            if dest==page:
                current_group,current_title=group,title
            st.button(title,icon=f":material/{icon}:",type="primary" if dest==page else "secondary",width="stretch",on_click=jump,args=(dest,),key="nav_"+dest)
    st.markdown('<div class="sidefoot">8 states　·　5 financial years<br>2020–21 through 2024–25<br>Ansh Khare　/　v1.5</div>',unsafe_allow_html=True)
left,a,b=st.columns([2.1,1.05,0.9])
state=a.selectbox("State",states,index=states.index("Uttar Pradesh") if "Uttar Pradesh" in states else 0)
year=b.selectbox("Snapshot year",years,index=4)
left.markdown(f'<div class="kicker">{current_group}</div><div class="headline">{current_title}</div>',unsafe_allow_html=True)
h=df[df.state==state].set_index("financial_year")
r=h.loc[year]
snap=df[df.financial_year==year].set_index("state")
below=int((h.gap<0).sum())
constitution="https://www.legislative.gov.in/static/uploads/2025/08/b9a933fb88c0a5afba254256bc55a3f0.pdf"
if page=="Overview":
    st.html(f'<div class="banner15">{parliament_art()}<div><div class="eyebrow">Fiscal profile　 /　 FY {year}</div><div class="state15">{escape(state)}</div><div class="details">State finances in ₹ crore　·　2020–21 to 2024–25</div></div></div>')
else:
    scope="2020–21 to 2024–25" if page in ("Five-year trends","Policy brief","SGST budget","Rankings") else "FY "+year
    st.html(f'<div class="banner15" style="min-height:92px;padding:16px 22px">{parliament_art()}<div><div class="eyebrow">{scope}　 ·　 ₹ crore</div><div class="state15" style="font-size:26px;margin:3px 0">{escape(state)}</div></div></div>')
if page=="Overview":
    idx=years.index(year)
    def spark(key,color):
        values=h[key].tolist()
        lo,hi=min(values),max(values)
        pts=[(5+50*i,34-29*(v-lo)/(hi-lo or 1)) for i,v in enumerate(values)]
        points=" ".join(f"{x},{y:.2f}" for x,y in pts)
        x,y=pts[idx]
        return f'<svg viewBox="0 0 210 40" preserveAspectRatio="none"><polygon points="5,40 {points} 205,40" fill="{color}" opacity=".09"/><polyline points="{points}" stroke="{color}" stroke-width="2.3" fill="none" stroke-linejoin="round"/><circle cx="{x}" cy="{y}" r="4" fill="{color}" stroke="#fff" stroke-width="1.2"/></svg>'
    cards=[]
    for (name,key),color in zip(amounts.items(),["#119e89","#5285ca","#9c76c5","#db8347"]):
        delta="First year in series"
        if idx and h[key].iloc[idx-1]>0:
            delta=f"{100*(r[key]/h[key].iloc[idx-1]-1):+.1f}% vs {years[idx-1]}"
        cards.append(f'<div class="tile"><div class="tag"><i style="background:{color}"></i>{name}</div><strong>{money(r[key])}</strong><small>{delta}</small>{illustration(spark(key,color))}</div>')
    st.html('<div class="grid14">'+"".join(cards)+'</div>')
    a,b=st.columns([1.25,1])
    with a.container(border=True):
        st.subheader("State GST against budget")
        st.caption("Annual collections and original budget estimates")
        plot=h[["sgst_actual","sgst_budget"]].set_axis(["Actual","Budget"],axis=1).reset_index().melt("financial_year",var_name="Measure",value_name="Amount")
        bars=alt.Chart(plot).mark_bar(cornerRadiusTopLeft=4,cornerRadiusTopRight=4).encode(
            x=alt.X("financial_year:O",axis=alt.Axis(labelAngle=0),title=None),
            xOffset="Measure:N",y=alt.Y("Amount:Q",title=None,axis=alt.Axis(format="~s",tickCount=5)),
            color=alt.Color("Measure:N",scale=alt.Scale(domain=["Actual","Budget"],range=["#139d8b","#efb972"]),legend=alt.Legend(orient="top",title=None)),
            tooltip=[alt.Tooltip("financial_year:O",title="FY"),"Measure",alt.Tooltip("Amount:Q",title="₹ crore",format=",")])
        st.altair_chart(bars.properties(height=252),width="stretch")
    with b.container(border=True):
        st.subheader("Revenue mix")
        st.caption(f"FY {year} · Share of receipts")
        parts=[("Own taxes","own_tax_revenue","#10ac96"),("Own non-tax","own_non_tax_revenue","#96d9ca"),("Central taxes","central_tax_share","#5285df"),("Central grants","central_grants","#e7ab50")]
        track=[]; rows=""; stop=0
        for title,key,color in parts:
            frac=r[key]/r.revenue_receipts
            track.append(f"{color} {stop}% {stop+100*frac}%")
            stop+=100*frac
            rows+=f'<div class="flrow"><i style="background:{color}"></i>{title}<span>{money(r[key])} · <b>{frac:.2%}</b></span></div>'
        fill=",".join(track)
        st.html(f'<div class="ring" style="background:conic-gradient({fill})"><div><b>{r["Transfer share"]:.1f}%</b>Transfers</div></div>'+rows)
    gap=f"{money(abs(r.gap))} crore {'below' if r.gap<0 else 'above'} budget" if r.gap else "on budget"
    st.markdown(f'<div class="accent14"><b>{escape(state)} · FY {year}</b>　 State GST receipts were <b>{gap}</b>. The fiscal deficit was <b>{r["Deficit / GSDP"]:.2f}% of GSDP</b>.</div>',unsafe_allow_html=True)
    for col,(title,dest) in zip(st.columns(3),[("Compare states","Compare"),("Model a revenue shock","Scenario"),("Draft a question","Parliament")]):
        col.button(title,on_click=jump,args=(dest,),width="stretch",key="action_"+dest)
if page=="Five-year trends":
    name=st.selectbox("Five-year measure",list(metrics))
    k=metrics[name]
    v=h[k]
    if name in amounts:
        rate = ((v.iloc[-1]/v.iloc[0])**0.25-1)*100 if v.iloc[0]>0 and v.iloc[-1]>=0 else None
        st.metric("Compound annual growth · four intervals",f"{rate:.2f}%" if rate is not None else "Unavailable")
        st.caption("Nominal growth from FY 2020–21 to 2024–25. The pandemic-year starting point can affect growth comparisons.")
    else:
        st.metric("Change over five observations",f"{v.iloc[-1]-v.iloc[0]:+.2f} percentage points")
    chart(v.to_frame(name),"₹ crore" if name in amounts else "%")
    st.dataframe(h[list(amounts.values())].set_axis(list(amounts),axis=1))
if page=="SGST budget":
    st.subheader("Did collections meet the original budget?")
    below=int((h.gap<0).sum())
    a,b=st.columns(2)
    a.metric("Years below budget",f"{below} / 5")
    b.metric("Mean absolute deviation",f"{h.deviation.abs().mean():.2f}%")
    st.caption("Each year's percentage gap uses that year's budget as denominator. The mean weights years equally.")
    g=h[["sgst_budget","sgst_actual","gap","deviation","growth_pct","target_pct"]].set_axis(
        ["Budget","Actual","Gap (₹ cr)","Gap (%)","Growth (%)","Implied growth (%)"],axis=1)
    st.dataframe(g.round(2))
    st.caption("Growth and budget-implied growth use prior-year actual receipts. These may have been unknown at budget time. The first year has no prior observation.")
    download(g,"sgst_history")
    st.subheader("Across states · "+year)
    st.dataframe(snap[["sgst_budget","sgst_actual","gap","deviation","sgst_rank"]].sort_values("deviation").round(2))
if page=="Compare":
    other=st.selectbox("Compare with",[s for s in states if s!=state])
    c=st.selectbox("Compare over five years",list(metrics),index=4)
    chart(df.pivot(index="financial_year",columns="state",values=metrics[c])[[state,other]],"₹ crore" if c in amounts else "%")
    ratios=snap.loc[[state,other],list(metrics.values())[4:]].T
    ratios.index=list(metrics)[4:]
    ratios["Difference (pp)"]=ratios[state]-ratios[other]
    st.dataframe(ratios.round(2))
    st.caption(f"FY {year} · {state} minus {other}, in percentage points. Own revenue and transfers are shares of receipts.")
if page=="Rankings":
    other=st.selectbox("Second state",[s for s in states if s!=state])
    choice=st.selectbox("Rank by",list(metrics))
    panel=df.pivot(index="financial_year",columns="state",values=metrics[choice])
    ranks=panel.rank(axis=1,ascending=False,method="dense").astype(int)
    st.caption("Rank 1 is the highest numeric value among eight states. Ties share a rank. Higher does not always mean better.")
    chart(ranks[[state,other]],"Rank",True)

    st.dataframe(ranks.T.sort_values(year))
    download(ranks.T,"state_rankings")
if page=="Scenario":
    st.subheader(f"Budget simulator · {state} · FY {year}")
    st.caption("Start with reported actuals. Adjust receipts and capital outlay independently. The cards above the tabs always show actuals.")
    controls = [
        ("sgst_actual", "State GST receipts"),
        ("central_tax_share", "Share of central taxes"),
        ("central_grants", "Central grants"),
        ("capital_outlay", "Capital outlay")]
    presets = {"As reported":[0,0,0,0], "SGST down 10%":[-10,0,0,0],
               "Transfers down 10%":[0,-10,-10,0], "Outlay up 10%":[0,0,0,10]}
    def apply_case(values):
        for (field,_), value in zip(controls,values):
            st.session_state["sim_"+field] = value

    for col,(label,values) in zip(st.columns(4),presets.items()):
        col.button(label,on_click=apply_case,args=(values,))
    st.caption("Choose a starting point or adjust the sliders. Percentages carry over when you switch states or years. As reported resets all four.")
    cols = st.columns(2)
    shocks = {}
    for i,(field,label) in enumerate(controls):
        shocks[field] = cols[i%2].slider(label+" (%)",-30,30,0,key="sim_"+field)

    # SGST is already included in own taxes. Add only the incremental change.
    change = {k:float(r[k])*pct/100 for k,pct in shocks.items()}
    receipts_change = sum(change[k] for k,_ in controls[:3])
    spending_change = change["capital_outlay"]
    impact = spending_change - receipts_change
    receipts = r.revenue_receipts + receipts_change
    deficit = r.fiscal_deficit + impact
    ratio = 100*deficit/r.gsdp
    a,b,c = st.columns(3)
    a.metric("Scenario receipts",money(receipts),money(receipts_change),border=True)
    b.metric("Scenario fiscal deficit",money(deficit),money(impact),delta_color="inverse",border=True)
    c.metric("Deficit / GSDP",f"{ratio:.2f}%",f"{100*impact/r.gsdp:+.2f} pp",delta_color="inverse",border=True)
    if deficit < 0:
        st.caption("A negative fiscal deficit represents a surplus.")
    st.subheader("How much of the revenue gap is covered?")
    if receipts_change < 0:
        gap = -receipts_change
        cut = max(0,-spending_change)
        covered = min(gap,cut)
        st.progress(float(covered/gap))
        st.write(f"Lower capital outlay offsets **{money(covered)} crore** of the **{money(gap)} crore** revenue loss ({covered/gap:.1%}).")
        if gap <= r.capital_outlay:
            st.write(f"To hold the original deficit steady using capital outlay alone, outlay would need to fall by **{100*gap/r.capital_outlay:.2f}%** from actuals, to {money(r.capital_outlay-gap)} crore.")
        else:
            st.write("Even eliminating capital outlay would leave part of the loss uncovered.")
    else:
        st.write("No revenue shortfall under these assumptions. Try **SGST down 10%** to explore the trade-off.")
    direction = "increases" if impact>0 else "decreases"
    summary = (f"The deficit {direction} by {money(abs(impact))} crore versus actuals." if abs(impact)>=0.5 else "The deficit is unchanged to the nearest crore.")
    st.info(summary)
    detail = pd.DataFrame([{
        "Item":label,"Input (%)":shocks[k],"Actual":r[k],"Scenario":r[k]+change[k],
        "Effect on deficit":change[k] if k=="capital_outlay" else -change[k]
        } for k,label in controls]).set_index("Item")
    st.dataframe(detail.round(2))
    assumptions = ("All figures in ₹ crore unless marked. Deficit change = capital outlay change minus receipts change. "
                   "Positive effects increase the deficit. GSDP, other revenue, other spending and non-debt capital receipts stay fixed. "
                   "The SGST input changes collections, not statutory tax rates. This is a hypothetical calculation, not a forecast or spending recommendation.")
    st.caption(assumptions)
    export = detail.assign(state=state,financial_year=year,baseline_deficit=r.fiscal_deficit,
        scenario_deficit=deficit,baseline_receipts=r.revenue_receipts,scenario_receipts=receipts,
        gsdp=r.gsdp,scenario_deficit_pct=ratio,source=r.source_url,gsdp_source=r.gsdp_source_url,
        assumptions=assumptions)
    download(export,"budget_scenario")
    st.markdown("**Question for the state legislature**")
    st.write(f"If {state} faced a revenue shortfall, which capital projects would the finance department protect, and what alternative funding could it use?")
if page=="Policy brief":
    worst=h.deviation.abs().idxmax()
    change=h["Transfer share"].iloc[-1]-h["Transfer share"].iloc[0]
    note=f"""### {state} · FY 2020–21 to 2024–25

State GST receipts rose from {money(h.sgst_actual.iloc[0])} crore to {money(h.sgst_actual.iloc[-1])} crore.""" if h.sgst_actual.iloc[-1]>h.sgst_actual.iloc[0] else f"### {state} · Five-year review"
    note+=f"""

Receipts fell below budget in **{below} of five years**. The largest percentage deviation occurred in FY {worst} ({h.at[worst,'deviation']:+.2f}%).

The share of receipts from central transfers changed by {change:+.2f} percentage points over the period.

**Question for the state legislature** — Which assumptions underpinned the FY {worst} SGST estimate, and how did the finance department explain the difference from collections?

These figures describe outcomes. They do not establish the causes of forecasting errors."""
    st.markdown(note)
    st.download_button("Download brief with sources",note+"\n\n"+'%s'%("\n\n".join(f"FY {y} · {u}" for y,u in h.source_url.items())),"policy_brief.md")
if page=="Sources":
    st.caption("Earlier GSDP estimates may use a different revision date from later PRS reports. Deficit ratios may differ from those published at budget time.")
    st.dataframe(h[["source_url","gsdp_source_url","gsdp_source_note"]])
    with st.expander("View SQLite query"):
        st.code(sql,language="sql")
        st.write(years)
    st.dataframe(df)
    download(df.set_index(keys),"fiscal_analysis")

if page=="Constitution":
    constitution = "https://www.legislative.gov.in/static/uploads/2025/08/b9a933fb88c0a5afba254256bc55a3f0.pdf"
    topics = {
        "270 · Tax devolution": (
            "Article 270 provides for sharing specified Union tax proceeds with states. Its exclusions include Article 271 surcharges and cesses for specific purposes.",
            "Share of central taxes","central_tax_share",
            "The state receipt alone cannot show how much Union tax revenue was excluded from the divisible pool.",
            "Union Ministry of Finance", "What adjustments explain the difference between estimated and actual tax devolution to this state?",
            "Union Budget tax devolution statements and final settlement figures"),
        "275 · Grants to states": (
            "Article 275(1) provides for grants from the Consolidated Fund of India to states Parliament determines need assistance.",
            "All central grants","central_grants",
            "This aggregate includes no breakdown by legal authority. Do not attribute the whole amount to Article 275.",
            "State finance department","Which receipts were sanctioned under Article 275, and how much was released for each purpose?",
            "Grant sanction orders and detailed state Finance Accounts"),
        "280 · Finance Commission": (
            "Under Article 280(3), the Finance Commission recommends how shareable taxes should be distributed and the principles governing grants-in-aid.",
            "Tax share plus grants","transfers",
            "Total transfers include flows outside Finance Commission recommendations.",
            "Union Ministry of Finance","How did actual releases compare with the accepted Finance Commission recommendations for the state?",
            "Applicable Finance Commission report, action taken memorandum and release statements"),
        "246A · GST lawmaking": (
            "Parliament and state legislatures have GST lawmaking powers. Article 246A(2) reserves GST lawmaking for inter-State supplies to Parliament.",
            "State GST receipts","sgst_actual",
            "Annual receipts cannot isolate the effect of an amendment to the state GST law.",
            "State finance department","Which state GST amendments took effect that year, and what revenue effects did the government estimate?",
            "State GST amendment acts, commencement notifications and fiscal memoranda"),
        "269A · Inter-State GST": (
            "Under Article 269A(1), the Union levies and collects GST on inter-State supplies. Parliament determines apportionment by law on the GST Council’s recommendations.",
            "State GST receipts","sgst_actual",
            "This database lacks separate IGST settlement amounts. SGST cannot serve as a measure of IGST apportionment.",
            "Union Ministry of Finance","What monthly IGST settlements and subsequent adjustments did the state receive?",
            "Monthly IGST settlement and reconciliation statements"),
        "279A · GST Council": (
            "Article 279A(4) assigns the Council a recommending role on GST matters including rates, exemptions and thresholds.",
            "State GST receipts","sgst_actual",
            "A gap between actual and budgeted SGST cannot establish the effect of a Council recommendation.",
            "State finance department","Which GST Council recommendations informed the budget forecast, and when did the corresponding notifications take effect?",
            "Council meeting recommendations, implementing notifications and state budget assumptions"),
        "293 · State borrowing": (
            "Article 293 covers domestic state borrowing. Under clause (3), outstanding Union loans or loans guaranteed by the Union can trigger a requirement for Union consent. Clause (4) permits conditions on consent.",
            "Fiscal deficit","fiscal_deficit",
            "A deficit ratio alone establishes neither the borrowing amount nor compliance with consent conditions. Article 293 sets no universal 3% threshold.",
            "State finance department","Was Union consent required for new borrowing, and what conditions applied if consent was granted?",
            "Outstanding loan schedules, borrowing approvals and consent letters")
    }
    st.subheader(f"Fiscal federalism · {state} · FY {year}")
    selected = st.selectbox("Constitutional provision",list(topics))
    rule,label,key,limit,recipient,question,evidence = topics[selected]
    series = h.central_tax_share+h.central_grants if key=="transfers" else h[key]
    denominator = h.gsdp if key=="fiscal_deficit" else h.revenue_receipts
    basis = "GSDP" if key=="fiscal_deficit" else "revenue receipts"
    share = 100*series/denominator
    a,b = st.columns(2)
    a.metric(label,money(series.loc[year]),border=True)
    b.metric("Share of "+basis,f"{share.loc[year]:.2f}%",border=True)
    st.write(rule)
    st.info(limit)
    chart(share.to_frame(label+" as % of "+basis),"%")
    st.caption("Five-year context · Reported actuals only. The scenario sliders do not change this evidence.")
    st.markdown("#### Draft question · "+recipient)
    st.write(f"{state}, FY {year} — {question}")
    st.write("**Records to request** — "+evidence)
    st.markdown(f"[Official Constitution PDF]({constitution}) · [Budget source]({r.source_url})")
    memo = f"""# Article {selected}

{state} · FY {year}

{rule}

{label} amounted to {money(series.loc[year])} crore, or {share.loc[year]:.2f}% of {basis}.

{limit}

## Draft question for the {recipient}
{question}

Records to request — {evidence}

[Constitution of India]({constitution}) · [Budget source]({r.source_url})
"""
    if key=="fiscal_deficit":
        memo += f"\n[GSDP source]({r.gsdp_source_url}) — {r.gsdp_source_note}"
        st.caption(r.gsdp_source_note)
    st.download_button("Download research note",memo,f"{state.replace(' ','_')}_{year}_Art{selected.split()[0]}.md","text/markdown")

# Each topic separates the reported measure from the administrative records requested.
if page=="Parliament":
    st.subheader("Legislative research")
    st.caption(f"{state} · FY {year} · Reported figures only. Change the state or year at the top of the dashboard.")
    where = f"{state} in FY {year}"
    # Title, series, article, Union request, state request, evidence limit, records
    cases = {
        "Tax devolution": (
            "Share of central taxes",h.central_tax_share,"270",
            f"(a) the amount estimated in the Union Budget for tax devolution to {where}; and\n(b) the amounts released by month, including any adjustments relating to earlier years?",
            f"(a) the amount of central tax devolution budgeted by {where}; and\n(b) the amounts booked by quarter and the recorded reasons for any variance?",
            "A state receipt total cannot establish the dates of Union releases.",
            "Union release statements and state treasury entries for the same period"),
        "Central grants": (
            "Central grants",h.central_grants,"275",
            f"(a) the grants sanctioned under Article 275(1) for {where}, by purpose; and\n(b) the amounts released against each sanction during that year?",
            f"(a) the amounts received by {where} under Article 275(1), by purpose; and\n(b) the amounts spent against those receipts by year-end?",
            "All central grants are shown together. The Article 275 component cannot be inferred from this figure.",
            "Article 275 sanction orders, release records and state utilisation statements"),
        "GST settlements and forecasts": (
            "State GST receipts",h.sgst_actual,"269A",
            f"(a) the monthly amounts of integrated GST apportioned to {where}; and\n(b) the amounts and dates of any subsequent adjustments for that financial year?",
            f"(a) the assumptions used to estimate State GST receipts for {where}; and\n(b) the recorded reasons for the difference between estimated and actual receipts?",
            "State GST receipts do not isolate integrated GST settlements. A budget gap alone cannot explain its cause.",
            "IGST settlement statements, State GST forecasts and actual receipts"),
        "Borrowing consent": (
            "Fiscal deficit",h.fiscal_deficit,"293",
            f"(a) whether the Union received any request for borrowing consent under Article 293(3) from {where}; and\n(b) if so, the dates, amounts and conditions of any consents granted?",
            f"(a) whether {state} sought Union consent under Article 293(3) in FY {year}; and\n(b) if so, the amounts requested and the terms of any approvals received?",
            "The fiscal deficit alone cannot establish whether consent was required or granted.",
            "Outstanding Union loan schedules, requests and consent letters")
    }
    left,right=st.columns(2)
    subject=left.selectbox("Research topic",list(cases))
    forum=right.selectbox("Forum",["Lok Sabha","State Legislative Assembly"])
    label,series,article,union,local,limit,records=cases[subject]
    national=forum=="Lok Sabha"
    route="Lok Sabha · Draft unstarred question for written reply" if national else f"{state} Legislative Assembly · Research draft"
    question=("Will the Minister of Finance be pleased to state —\n\n"+union if national else "For the state finance department —\n\n"+local)
    st.markdown("#### "+route)
    st.caption("Union records and decisions" if national else "State estimates, receipts or decisions. Check the Assembly’s own rules and departmental allocation.")
    edited=st.text_area("Edit draft before export",question,height=175,key=f"draft_{state}_{year}_{subject}_{forum}")
    st.caption(f"{len(edited.split())} words · Template-based draft for review. Nothing is submitted. Download edits before switching selections.")
    st.markdown("#### Evidence for the briefing note")
    prior=years.index(year)-1
    fact=f"{label} for {where} amounted to {money(series.loc[year])} crore."
    if prior>=0:
        fact+=f" The previous year’s figure was {money(series.loc[years[prior]])} crore."
    if subject.startswith("GST"):
        fact+=f" The original SGST estimate was {money(r.sgst_budget)} crore. Actual receipts differed by {r.deviation:+.2f}%."
    st.write(fact)
    st.info(limit)
    st.write("**Records to compare** — "+records)
    links=[f"[FY {year} budget analysis]({r.source_url})",f"[Constitution of India · Article {article}]({constitution})"]
    if prior>=0:
        links.append(f"[FY {years[prior]} budget analysis]({h.source_url.iloc[prior]})")
    if national:
        links.append("[Lok Sabha question archive and guidance](https://sansad.in/ls/questions/questions)")
    st.markdown(" · ".join(links))
    st.caption("Check the original tables, ministerial responsibility and previous replies before use. Admissibility has not been assessed.")
    stem=f"{state.replace(' ','_')}_{year}_{article}_{'LS' if national else 'Assembly'}"
    research=f"""# {subject} · {where}

{route}

{edited.strip()}

## Background for the researcher

{fact}

{limit}

## Records to compare

{records}

## Sources

"""+"\n\n".join(links)
    a,b=st.columns(2)
    a.download_button("Download question only",edited.strip(),stem+".txt","text/plain",disabled=not edited.strip())
    b.download_button("Download full research brief",research,stem+".md","text/markdown",disabled=not edited.strip())
