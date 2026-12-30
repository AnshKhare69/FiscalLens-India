import requests
import pandas as pd
from bs4 import BeautifulSoup
from pathlib import Path
import re

# Source information
state = "Uttar Pradesh"
year = "2024-25"

url = (
    "https://prsindia.org/budgets/states/"
    "uttar-pradesh-budget-analysis-2026-27"
)

# Step 1: Retrieve webpage
print("Connecting to PRS Legislative Research...")

response = requests.get(url, timeout=30)

print("Status code:", response.status_code)

response.raise_for_status()

soup = BeautifulSoup(response.content, "html.parser")

# Step 2: Find HTML tables
tables = soup.find_all("table")

print("Total tables found:", len(tables))

# Step 3: Define required indicators
indicators = {
    "revenue receipts": "revenue_receipts",
    "own tax revenue": "own_tax_revenue",
    "own non-tax revenue": "own_non_tax_revenue",
    "share in central taxes": "central_tax_share",
    "grants-in-aid from the centre": "central_grants",
    "revenue expenditure": "revenue_expenditure",
    "capital outlay": "capital_outlay",
    "fiscal deficit": "fiscal_deficit",
    "gsdp": "gsdp",
    "state gst": "sgst_actual"
}

data = {
    "state": state,
    "financial_year": year,
    "source_url": url
}


# Step 4: Clean numerical values
def clean_number(value):
    value = value.replace(",", "").strip()

    if re.fullmatch(r"-?\d+", value):
        return int(value)

    return None


def normalize(text):
    return " ".join(
        text.lower().replace("–", "-").split()
    )


# Step 5: Extract relevant rows
for table in tables:

    rows = table.find_all("tr")
    actual_col = None
    budget_col = None

    for row in rows:

        cells = row.find_all(["td", "th"])

        values = [
            cell.get_text(" ", strip=True)
            for cell in cells
        ]

        if not values:
            continue

        headers = [normalize(v) for v in values]

        if "2024-25 actuals" in headers and "2024-25 be" in headers:
            actual_col = headers.index("2024-25 actuals")
            budget_col = headers.index("2024-25 be")
            continue

        if actual_col is None:
            continue

        if len(values) <= max(actual_col, budget_col):
            continue

        label = normalize(values[0])

        # Remove row numbering such as "1." or "a."
        label = re.sub(r"^(?:\d+|[a-z])\.\s*", "", label)

        # Remove accounting references such as (a+b+c+d)
        label = re.sub(r"\s*\([a-z+]+\)$", "", label)

        if label in indicators:

            key = indicators[label]
            value = clean_number(values[actual_col])

            if value is not None:
                data[key] = value

            if key == "sgst_actual":
                data["sgst_budget"] = clean_number(
                    values[budget_col]
                )

# Step 6: Display extracted data
print("\nEXTRACTED FINANCIAL DATA\n")

for key, value in data.items():
    print(f"{key}: {value}")

# Step 7: Check for missing values
required = list(indicators.values()) + ["sgst_budget"]

missing = [
    key for key in required
    if data.get(key) is None
]

if missing:
    raise ValueError(f"Missing indicators: {missing}")

# Step 8: Validate revenue components
calculated_revenue = (
    data["own_tax_revenue"]
    + data["own_non_tax_revenue"]
    + data["central_tax_share"]
    + data["central_grants"]
)

if abs(calculated_revenue - data["revenue_receipts"]) > 2:
    raise ValueError("Revenue components do not match")

print("\nRevenue validation successful!")

# Step 9: Save CSV
df = pd.DataFrame([data])

project_root = Path(__file__).resolve().parent.parent

output = (
    project_root
    / "data"
    / "processed"
    / "up_finances_2024_25.csv"
)

output.parent.mkdir(parents=True, exist_ok=True)

df.to_csv(output, index=False)

print("\nCSV successfully created!")
print(output)