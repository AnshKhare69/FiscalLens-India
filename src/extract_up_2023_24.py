import ast
import re
import pandas as pd
from pathlib import Path


# ==========================================
# 1. PROJECT CONFIGURATION
# ==========================================

ROOT = Path(__file__).resolve().parent.parent

INPUT_FILE = ROOT / "data" / "raw" / "pdf_output.txt"

OUTPUT_DIR = ROOT / "data" / "processed"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

SOURCE = (
    "https://prsindia.org/files/budget/"
    "budget_state/uttar-pradesh/2025/"
    "UP_Budget_Analysis_2025-26.pdf"
)


# ==========================================
# 2. FINANCIAL INDICATORS
# ==========================================

LABELS = {
    "1. Revenue Receipts (a+b+c+d)": "revenue_receipts",
    "a. Own Tax Revenue": "own_tax_revenue",
    "b. Own Non-Tax Revenue": "own_non_tax_revenue",
    "c. Share in central taxes": "central_tax_share",
    "d. Grants-in-aid from the Centre": "central_grants",
    "4. Revenue Expenditure": "revenue_expenditure",
    "5. Capital Outlay": "capital_outlay",
    "Fiscal Deficit": "fiscal_deficit"
}


# ==========================================
# 3. CLEAN NUMERICAL VALUES
# ==========================================

def clean_number(value):

    return int(
        value.strip().replace(",", "")
    )


# ==========================================
# 4. EXTRACT HISTORICAL DATA
# ==========================================

def extract_data(text):

    body, marker, annex = text.partition(
        "LAST PAGE TABLE EXTRACTION"
    )

    if not marker:
        raise ValueError("Table section not found")

    if "Uttar Pradesh for 2025-26" not in body:
        raise ValueError("Incorrect budget report")

    data = {
        "state": "Uttar Pradesh",
        "financial_year": "2023-24",
        "source_url": SOURCE
    }

    # Extract GSDP separately

    matches = re.findall(
        r"(?m)^[ \t]*GSDP[ \t]+([0-9,]+)[ \t]+(?=[0-9])",
        body
    )

    if len(matches) != 1:
        raise ValueError("Unable to identify GSDP")

    data["gsdp"] = clean_number(matches[0])

    header = None

    # Extract financial table rows

    for line in annex.splitlines():

        if line.startswith("TABLE "):
            header = None
            continue

        if not line.startswith("["):
            continue

        cells = ast.literal_eval(line)

        if header is None:
            header = cells
            continue

        label = cells[0]

        if label not in LABELS and label != "State GST":
            continue

        key = LABELS.get(label, "sgst_actual")

        if key in data:
            raise ValueError(
                f"Duplicate indicator: {key}"
            )

        actual_index = header.index(
            "2023-24 Actuals"
        )

        data[key] = clean_number(
            cells[actual_index]
        )

        if label == "State GST":

            budget_index = header.index(
                "2023-24 BE"
            )

            data["sgst_budget"] = clean_number(
                cells[budget_index]
            )

    return data


# ==========================================
# 5. VALIDATE DATA
# ==========================================

def validate_data(data):

    required = list(LABELS.values()) + [
        "gsdp",
        "sgst_actual",
        "sgst_budget"
    ]

    missing = [
        key for key in required
        if key not in data
    ]

    if missing:
        raise ValueError(
            f"Missing indicators: {missing}"
        )

    calculated_revenue = (
        data["own_tax_revenue"]
        + data["own_non_tax_revenue"]
        + data["central_tax_share"]
        + data["central_grants"]
    )

    difference = (
        calculated_revenue
        - data["revenue_receipts"]
    )

    if abs(difference) > 2:
        raise ValueError("Revenue validation failed")

    if not (
        0 <= data["sgst_actual"]
        <= data["own_tax_revenue"]
    ):
        raise ValueError("Invalid GST data")

    if min(
        data["gsdp"],
        data["sgst_budget"],
        data["revenue_receipts"]
    ) <= 0:
        raise ValueError("Invalid financial values")

    print("Revenue validation successful!")

    print(
        "Rounding difference:",
        difference,
        "crore"
    )


# ==========================================
# 6. MAIN PROGRAM
# ==========================================

def main():

    print("=" * 50)
    print("FISCALLENS HISTORICAL DATA EXTRACTION")
    print("=" * 50)

    text = INPUT_FILE.read_text(
        encoding="utf-8-sig"
    )

    data = extract_data(text)

    validate_data(data)

    print("\nEXTRACTED FINANCIAL DATA\n")

    for key, value in data.items():

        print(f"{key}: {value}")

    # Create DataFrame

    df = pd.DataFrame([data])

    output_file = (
        OUTPUT_DIR / "up_finances_2023_24.csv"
    )

    df.to_csv(output_file, index=False)

    print("\nCSV successfully created!")
    print(output_file)

    # Calculate historical GST growth

    current_file = (
        OUTPUT_DIR / "state_finances_2024_25.csv"
    )

    if current_file.exists():

        current_df = pd.read_csv(current_file)

        up_data = current_df[
            current_df["state"] == "Uttar Pradesh"
        ]

        if not up_data.empty and data["sgst_actual"] > 0:

            current_gst = up_data.iloc[0]["sgst_actual"]

            previous_gst = data["sgst_actual"]

            growth = (
                (current_gst - previous_gst)
                / previous_gst
            ) * 100

            print(
                f"\nGST Year-on-Year Growth: {growth:.2f}%"
            )

    print("\nHISTORICAL EXTRACTION COMPLETED")


if __name__ == "__main__":

    main()