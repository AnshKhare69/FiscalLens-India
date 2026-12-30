import requests
import pandas as pd
from bs4 import BeautifulSoup
from pathlib import Path
import re
import time


# ==========================================
# 1. PROJECT CONFIGURATION
# ==========================================

STATES = {
    "Uttar Pradesh": "uttar-pradesh",
    "Maharashtra": "maharashtra",
    "Gujarat": "gujarat",
    "Karnataka": "karnataka",
    "Tamil Nadu": "tamil-nadu",
    "Kerala": "kerala",
    "Bihar": "bihar",
    "Punjab": "punjab"
}

YEAR = "2024-25"

BUDGET_YEAR = "2026-27"

BASE_URL = "https://prsindia.org/budgets/states/"

PROJECT_ROOT = Path(__file__).resolve().parent.parent

OUTPUT_DIR = PROJECT_ROOT / "data" / "processed"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# ==========================================
# 2. FINANCIAL INDICATORS
# ==========================================

INDICATORS = {
    "revenue receipts": "revenue_receipts",

    "own tax revenue": "own_tax_revenue",

    "own non-tax revenue": "own_non_tax_revenue",

    "own non tax revenue": "own_non_tax_revenue",

    "share in central taxes": "central_tax_share",

    "grants-in-aid from the centre": "central_grants",

    "grants from centre": "central_grants",

    "grants from the centre": "central_grants",

    "revenue expenditure": "revenue_expenditure",

    "capital outlay": "capital_outlay",

    "fiscal deficit": "fiscal_deficit",

    "gsdp": "gsdp",

    "gross state domestic product": "gsdp",

    "state gst": "sgst_actual",

    "sgst": "sgst_actual",

    "state goods and services tax": "sgst_actual"
}


REQUIRED_FIELDS = [
    "revenue_receipts",
    "own_tax_revenue",
    "own_non_tax_revenue",
    "central_tax_share",
    "central_grants",
    "revenue_expenditure",
    "capital_outlay",
    "fiscal_deficit",
    "gsdp",
    "sgst_actual",
    "sgst_budget"
]


# ==========================================
# 3. TEXT NORMALIZATION
# ==========================================

def normalize(text):

    text = text.lower()

    text = text.replace("–", "-")
    text = text.replace("—", "-")
    text = text.replace("−", "-")
    text = text.replace("\xa0", " ")

    text = " ".join(text.split())

    return text.strip()


# ==========================================
# 4. NUMERICAL DATA CLEANING
# ==========================================

def clean_number(value):

    value = normalize(value)

    value = value.replace(",", "")
    value = value.replace("₹", "")
    value = value.strip()

    if re.fullmatch(r"-?\d+", value):
        return int(value)

    return None


# ==========================================
# 5. CLEAN FINANCIAL ROW LABELS
# ==========================================

def clean_label(label):

    label = normalize(label)

    # Remove numbering such as 1. or a.
    label = re.sub(
        r"^(?:\d+|[a-z])\.\s*",
        "",
        label
    )

    # Remove accounting references
    # Example: Revenue Receipts (a+b+c+d)
    label = re.sub(
        r"\s*\([a-z+]+\)$",
        "",
        label
    )

    return label.strip()


# ==========================================
# 6. STORE FINANCIAL VALUES
# ==========================================

def store_value(data, key, value):

    if value is None:
        return

    if key in data and data[key] is not None:

        if data[key] != value:

            raise ValueError(
                f"Conflicting values for {key}: "
                f"{data[key]} and {value}"
            )

    data[key] = value


# ==========================================
# 7. PRIMARY DATA EXTRACTION
# ==========================================

def extract_primary(tables, data, state):

    actual_header = f"{YEAR} actuals"

    budget_header = f"{YEAR} be"

    for table in tables:

        actual_col = None
        budget_col = None

        rows = table.find_all("tr")

        for row in rows:

            cells = row.find_all(["td", "th"])

            values = [
                cell.get_text(" ", strip=True)
                for cell in cells
            ]

            if not values:
                continue

            headers = [
                normalize(value)
                for value in values
            ]

            # Standard table format
            if (
                actual_header in headers
                and budget_header in headers
            ):

                actual_col = headers.index(
                    actual_header
                )

                budget_col = headers.index(
                    budget_header
                )

                continue

            # Alternative Karnataka format
            if (
                state == "Karnataka"
                and "actuals" in headers
                and budget_header in headers
            ):

                actual_col = headers.index(
                    "actuals"
                )

                budget_col = headers.index(
                    budget_header
                )

                continue

            if actual_col is None or budget_col is None:
                continue

            if len(values) <= max(actual_col, budget_col):
                continue

            label = clean_label(values[0])

            if label not in INDICATORS:
                continue

            key = INDICATORS[label]

            value = clean_number(
                values[actual_col]
            )

            store_value(data, key, value)

            # Extract budgeted GST separately
            if key == "sgst_actual":

                budget_value = clean_number(
                    values[budget_col]
                )

                store_value(
                    data,
                    "sgst_budget",
                    budget_value
                )


# ==========================================
# 8. FALLBACK DATA EXTRACTION
# ==========================================

def extract_fallback(tables, data, state):

    print("Checking additional tables...")

    actual_header = f"{YEAR} actuals"

    budget_header = f"{YEAR} be"

    for table in tables:

        actual_col = None
        budget_col = None

        for row in table.find_all("tr"):

            cells = row.find_all(["td", "th"])

            values = [
                cell.get_text(" ", strip=True)
                for cell in cells
            ]

            if not values:
                continue

            headers = [
                normalize(value)
                for value in values
            ]

            # Find actuals even when BE is absent
            if actual_header in headers:

                actual_col = headers.index(
                    actual_header
                )

                budget_col = (
                    headers.index(budget_header)
                    if budget_header in headers
                    else None
                )

                continue

            # Karnataka alternative format
            if (
                state == "Karnataka"
                and "actuals" in headers
                and budget_header in headers
            ):

                actual_col = headers.index(
                    "actuals"
                )

                budget_col = headers.index(
                    budget_header
                )

                continue

            if actual_col is None:
                continue

            if len(values) <= actual_col:
                continue

            label = clean_label(values[0])

            # Recover GSDP
            if (
                label in [
                    "gsdp",
                    "gross state domestic product"
                ]
                and data.get("gsdp") is None
            ):

                value = clean_number(
                    values[actual_col]
                )

                if value is not None and value > 0:

                    data["gsdp"] = value

                    print(
                        "GSDP recovered:",
                        value
                    )

            # Recover GST data
            if label in [
                "state gst",
                "sgst",
                "state goods and services tax"
            ]:

                if data.get("sgst_actual") is None:

                    value = clean_number(
                        values[actual_col]
                    )

                    if value is not None:

                        data["sgst_actual"] = value

                        print(
                            "GST actual recovered:",
                            value
                        )

                if (
                    budget_col is not None
                    and len(values) > budget_col
                    and data.get("sgst_budget") is None
                ):

                    value = clean_number(
                        values[budget_col]
                    )

                    if value is not None:

                        data["sgst_budget"] = value

                        print(
                            "GST budget recovered:",
                            value
                        )


# ==========================================
# 9. DATA VALIDATION
# ==========================================

def validate_data(data):

    missing = [
        field
        for field in REQUIRED_FIELDS
        if data.get(field) is None
    ]

    if missing:

        raise ValueError(
            f"Missing indicators: {missing}"
        )

    # Check revenue accounting identity

    calculated_revenue = (
        data["own_tax_revenue"]
        + data["own_non_tax_revenue"]
        + data["central_tax_share"]
        + data["central_grants"]
    )

    difference = abs(
        calculated_revenue
        - data["revenue_receipts"]
    )

    # Allow small differences due to rounding
    if difference > 2:

        raise ValueError(
            f"Revenue validation failed. "
            f"Difference: {difference} crore"
        )

    # Check important denominators
    positive_fields = [
        "gsdp",
        "revenue_receipts",
        "own_tax_revenue",
        "sgst_budget"
    ]

    for field in positive_fields:

        if data[field] <= 0:

            raise ValueError(
                f"Invalid value for {field}"
            )

    # SGST is a component of own tax revenue
    if not (
        0 <= data["sgst_actual"]
        <= data["own_tax_revenue"]
    ):

        raise ValueError(
            "Invalid State GST amount"
        )

    print("Revenue validation successful!")


# ==========================================
# 10. SCRAPE INDIVIDUAL STATE
# ==========================================

def scrape_state(state, slug):

    url = (
        f"{BASE_URL}{slug}"
        f"-budget-analysis-{BUDGET_YEAR}"
    )

    print("\n" + "=" * 55)

    print(f"Processing: {state}")

    print("=" * 55)

    print("Connecting to PRS...")

    response = requests.get(
        url,
        timeout=30
    )

    response.raise_for_status()

    print("Status code:", response.status_code)

    soup = BeautifulSoup(
        response.content,
        "html.parser"
    )

    tables = soup.find_all("table")

    print("Tables found:", len(tables))

    if not tables:

        raise ValueError(
            "No HTML tables found"
        )

    data = {
        "state": state,
        "financial_year": YEAR,
        "source_url": url
    }

    # First extraction attempt
    extract_primary(
        tables,
        data,
        state
    )

    # Independent fallback extraction
    extract_fallback(
        tables,
        data,
        state
    )

    # Validate all extracted figures
    validate_data(data)

    print("\nExtracted financial indicators:")

    for key in REQUIRED_FIELDS:

        print(f"{key}: {data[key]:,}")

    print(f"\nSUCCESS: {state}")

    return data


# ==========================================
# 11. MAIN PROGRAM
# ==========================================

def main():

    all_data = []

    failed_states = []

    print("=" * 55)

    print("FISCALLENS INDIA")

    print("MULTI-STATE FINANCIAL DATA SCRAPER")

    print("=" * 55)

    print("Financial year:", YEAR)

    print("Total states:", len(STATES))

    for state, slug in STATES.items():

        try:

            result = scrape_state(
                state,
                slug
            )

            all_data.append(result)

        except (
            requests.RequestException,
            ValueError
        ) as error:

            print(f"\nFAILED: {state}")

            print("Reason:", error)

            failed_states.append({
                "state": state,
                "error": str(error)
            })

        # Wait between requests
        time.sleep(3)


    # ======================================
    # 12. SAVE FINANCIAL DATA
    # ======================================

    if all_data:

        df = pd.DataFrame(all_data)

        df = df.sort_values("state")

        output_file = (
            OUTPUT_DIR
            / "state_finances_2024_25.csv"
        )

        # Save the latest complete or partial run
        latest_file = (
            OUTPUT_DIR
            / "latest_scraping_run.csv"
        )

        df.to_csv(
            latest_file,
            index=False
        )

        # Protect previously successful records
        save_main_file = True

        if output_file.exists():

            existing = pd.read_csv(output_file)

            previous_states = set(
                existing["state"]
            )

            new_states = set(
                df["state"]
            )

            if not previous_states.issubset(new_states):

                save_main_file = False

                print(
                    "\nPrevious dataset preserved."
                )

                print(
                    "Latest run is missing "
                    "previously collected states."
                )

        if save_main_file:

            df.to_csv(
                output_file,
                index=False
            )

            print("\nDataset saved successfully!")

            print(output_file)

        print("\nDATASET PREVIEW")

        print(
            df[
                [
                    "state",
                    "revenue_receipts",
                    "sgst_actual",
                    "sgst_budget",
                    "gsdp",
                    "fiscal_deficit"
                ]
            ].to_string(index=False)
        )


    # ======================================
    # 13. SAVE ERROR REPORT
    # ======================================

    error_df = pd.DataFrame(
        failed_states,
        columns=["state", "error"]
    )

    error_file = (
        OUTPUT_DIR
        / "scraping_errors.csv"
    )

    error_df.to_csv(
        error_file,
        index=False
    )


    # ======================================
    # 14. FINAL COLLECTION REPORT
    # ======================================

    success_rate = (
        len(all_data)
        / len(STATES)
        * 100
    )

    print("\n" + "=" * 55)

    print("FISCALLENS DATA COLLECTION REPORT")

    print("=" * 55)

    print("Total states:", len(STATES))

    print("Successful:", len(all_data))

    print("Failed:", len(failed_states))

    print(f"Success rate: {success_rate:.2f}%")

    if failed_states:

        print("\nFAILED STATES:")

        for item in failed_states:

            print(
                item["state"],
                "-",
                item["error"]
            )

    print("=" * 55)


# ==========================================
# 15. EXECUTE PROGRAM
# ==========================================

if __name__ == "__main__":

    main()