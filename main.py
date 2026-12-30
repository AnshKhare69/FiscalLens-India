import streamlit as st
import pandas as pd
import plotly.express as px

st.set_page_config(
    page_title="FiscalLens India",
    page_icon="🏛️",
    layout="wide"
)

# Sidebar
st.sidebar.title("🏛️ FiscalLens India")
st.sidebar.caption("Fiscal Policy Research Platform")

st.sidebar.divider()

state = st.sidebar.selectbox(
    "Select State",
    ["Uttar Pradesh"]
)

year = st.sidebar.selectbox(
    "Financial Year",
    ["2024-25"]
)

st.sidebar.divider()

st.sidebar.info(
    "Research Project by Ansh Khare"
)

# Header
st.title("FiscalLens India")

st.markdown(
    "GST, Fiscal Federalism and Centre–State Financial Relations"
)

st.divider()

st.header(f"{state} | FY {year}")

st.caption("All monetary values are in ₹ crore.")

# Fiscal data
revenue = 510213
own_tax = 212243
non_tax = 16785
central_taxes = 230855
grants = 50330
sgst = 82872
sgst_budget = 114249
gsdp = 2978224
deficit = 62258

# Calculations
self_reliance = (own_tax + non_tax) / revenue * 100
dependency = (central_taxes + grants) / revenue * 100
gst_share = sgst / own_tax * 100
deficit_ratio = deficit / gsdp * 100

# Main indicators
c1, c2, c3, c4 = st.columns(4)

c1.metric("Revenue Receipts", f"₹{revenue:,}")
c2.metric("Own Tax Revenue", f"₹{own_tax:,}")
c3.metric("State GST", f"₹{sgst:,}")
c4.metric("Fiscal Deficit", f"₹{deficit:,}")

st.divider()

st.subheader("Fiscal Indicators")

c1, c2, c3, c4 = st.columns(4)

c1.metric("Fiscal Self-Reliance", f"{self_reliance:.2f}%")
c2.metric("Central Dependence", f"{dependency:.2f}%")
c3.metric("GST Share in Own Taxes", f"{gst_share:.2f}%")
c4.metric("Deficit to GSDP", f"{deficit_ratio:.2f}%")

st.divider()

# Revenue composition
df = pd.DataFrame({
    "Source": [
        "Own Tax Revenue",
        "Own Non-Tax Revenue",
        "Central Tax Share",
        "Central Grants"
    ],
    "Amount": [
        own_tax,
        non_tax,
        central_taxes,
        grants
    ]
})

left, right = st.columns(2)

with left:
    st.subheader("Revenue Composition")

    fig = px.pie(
        df,
        names="Source",
        values="Amount",
        hole=0.55,
        color_discrete_sequence=[
            "#2563EB",
            "#14B8A6",
            "#F59E0B",
            "#8B5CF6"
        ]
    )

    st.plotly_chart(fig, use_container_width=True)

with right:
    st.subheader("GST Budget vs Actual")

    gst_df = pd.DataFrame({
        "Category": ["Budget Estimate", "Actual Revenue"],
        "Amount": [sgst_budget, sgst]
    })

    fig2 = px.bar(
        gst_df,
        x="Category",
        y="Amount",
        color="Category",
        text="Amount",
        color_discrete_sequence=[
            "#2563EB",
            "#14B8A6"
        ]
    )

    fig2.update_layout(showlegend=False)

    st.plotly_chart(fig2, use_container_width=True)

# Research findings
st.divider()

st.subheader("Key Research Findings")

shortfall = sgst_budget - sgst
shortfall_pct = shortfall / sgst_budget * 100

st.warning(
    f"State GST revenue fell short of the original "
    f"budget estimate by ₹{shortfall:,} crore "
    f"({shortfall_pct:.2f}%)."
)

st.info(
    f"Central transfers accounted for "
    f"{dependency:.2f}% of total revenue receipts."
)

# Data table
with st.expander("View underlying revenue data"):
    st.dataframe(df, use_container_width=True)

# Footer
st.divider()

st.caption(
    "Source: PRS Legislative Research — "
    "Uttar Pradesh Budget Analysis 2026-27."
)

st.markdown(
    "[View original data source]"
    "(https://prsindia.org/budgets/states/"
    "uttar-pradesh-budget-analysis-2026-27)"
)
