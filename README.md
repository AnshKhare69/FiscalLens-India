# FiscalLens India

[![Open in Streamlit](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://fiscallens-india.streamlit.app/)

[**Explore the Live Dashboard →**](https://fiscallens-india.streamlit.app/)

---


**How can a state's GST receipts grow and still fall short of budget?** FiscalLens India lets readers compare original estimates with actual receipts, explore transfers from the Union and draft questions for legislative research.

**8 states · 5 financial years · 40 state-year records · 11 financial measures**

![FiscalLens overview showing Uttar Pradesh, State GST against budget and revenue composition](assets/overview.png)

*Illustrative dashboard preview from a test database. Use the source links in the running app to check figures.*

## Try a research question

Choose **Uttar Pradesh** and **2024–25**, then open **GST performance**. Compare two calculations from the project dataset.

| Question | Calculation | Result |
|---|---|---:|
| Did State GST grow? | ₹82,872 crore compared with ₹75,147 crore the previous year | +10.28% |
| Did receipts reach the original estimate? | ₹82,872 crore compared with a budget of ₹1,14,249 crore | −27.46% |

The state collected ₹7,725 crore more than the previous year and ₹31,377 crore less than budgeted. The two comparisons use different baselines. The figures alone cannot explain the forecast error.

In **Parliament**, choose **GST settlements and forecasts**. Select the State Legislative Assembly to ask about the state's forecasting assumptions, or Lok Sabha to ask about Union records of inter-State GST settlements. Drafts are editable research aids. The app does not submit questions or determine admissibility.

## Run locally

Use Python in a virtual environment. The following commands are for macOS or Linux.

```bash
git clone https://github.com/AnshKhare69/FiscalLens-India.git
cd FiscalLens-India
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

The dashboard reads `database/fiscallens_v09.db` in read-only mode. Its filename reflects the database version. The dashboard release is v1.5. No API key is required.

## Explore the dashboard

| Workspace | What you can do |
|---|---|
| State finances | Inspect revenue composition, annual changes and five-year trends |
| Analysis | Compare two states, track ranks and simulate changes to receipts or capital outlay |
| Research | Explore constitutional provisions, draft questions and download policy briefs |
| Data & sources | Inspect the SQL query, follow sources and export data |

## Data and methods

Coverage spans FY 2020–21 through FY 2024–25 for Bihar, Gujarat, Karnataka, Kerala, Maharashtra, Punjab, Tamil Nadu and Uttar Pradesh. Rankings apply only to these eight states. Monetary figures are nominal ₹ crore.

```mermaid
flowchart LR
    A[PRS HTML and PDF tables] --> B[Python extraction]
    B --> C[Staging CSV]
    D[Historical GSDP table] --> E[Validation and import]
    C --> E
    E --> F[(SQLite)]
    F --> G[Streamlit dashboard]
```

The database joins `states` to `state_finances` by `state_id`. Each state and financial year has one record. SQL window functions calculate prior-year SGST and annual ranks. Pandas and Altair support comparison tables and interactive charts.

| Measure | Definition |
|---|---|
| Own revenue share | Own tax and non-tax revenue divided by revenue receipts |
| Central transfer share | Share of Union taxes plus central grants, divided by revenue receipts |
| SGST budget deviation | Actual minus original estimate, divided by original estimate |
| Deficit ratio | Fiscal deficit divided by current-price gross state domestic product (GSDP) |
| Five-year CAGR | Final value divided by starting value, raised to the power 1/4, minus one |

Ratios are displayed as percentages. Five annual observations span four growth intervals. The pandemic-year baseline can affect comparisons.

The simulator changes collections and spending while holding GSDP and other budget components fixed. A ₹1 crore fall in receipts increases the simulated deficit by ₹1 crore if spending stays constant. This accounting exercise does not predict behavioural responses to changes in tax rates.

## Reproduce and check the data

Install the development dependencies for extraction. To rebuild locally from the existing staging CSV, run the following from the project root. The first script writes to the local database and updates the consolidated CSV.

```bash
python -m pip install -r requirements-dev.txt
python src/complete_v09.py
python src/verify_fiscallens.py
```

To check the existing database without rebuilding it, run only `python src/verify_fiscallens.py`. It compares the database with the staging and consolidated CSVs under `data/processed/v09/`. Revenue components may differ from reported totals by up to ₹2 crore for rounding. The audit flags SGST gaps above 25% in absolute terms for review. Flags can reflect real budget differences. Internal checks cannot independently verify the original publications.

## Sources and limitations

- [PRS Legislative Research state budgets](https://prsindia.org/budgets/states) supply budget estimates and actuals. The report publication year can differ from the financial year analysed. See the [Uttar Pradesh report](https://prsindia.org/budgets/states/uttar-pradesh-budget-analysis-2026-27) for the worked example.
- [State Domestic Product 2022–23, Statement 1](https://ecostatistics.arunachal.gov.in/State%20Publications/State%20Domestic%20Product%202022-23.pdf#page=48) supplies historical current-price GSDP for FY 2020–21 and FY 2021–22. These estimates are dated 15 March 2023. Different revision dates can change deficit ratios.
- [Constitution of India](https://www.legislative.gov.in/documents/constitution-of-india) and [Lok Sabha question guidance](https://sansad.in/ls/questions/questions) provide institutional context. Aggregate grants do not identify Article 275 transfers, and SGST totals do not isolate IGST settlements.

**Author** · Ansh Khare · Independent student research project
