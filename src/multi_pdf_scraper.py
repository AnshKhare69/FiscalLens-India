import requests
import pymupdf
import pandas as pd
import re
import time

from pathlib import Path

from multi_state_scraper import validate_data


# ==========================================
# 1. PROJECT CONFIGURATION
# ==========================================

ROOT = Path(__file__).resolve().parent.parent

RAW_DIR = ROOT / "data" / "raw" / "2023_24"

OUTPUT_DIR = ROOT / "data" / "processed"

RAW_DIR.mkdir(parents=True, exist_ok=True)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

YEAR = "2023-24"

BASE_URL = (
    "https://prsindia.org/files/budget/"
    "budget_state/"
)


# ==========================================
# 2. VERIFIED PDF LOCATIONS
# ==========================================

REPORTS = {

    "Maharashtra": (
        "maharashtra/2025/"
        "MH_Budget_Analysis_2025-26.pdf"
    ),

    "Gujarat": (
        "gujarat/2025/"
        "Gujarat_Budget_Analysis_2025-26.pdf"
    ),

    "Karnataka": (
        "karnataka/2025/"
        "Karnataka_State_Budget_Analysis_2025-26.pdf"
    ),

    "Tamil Nadu": (
        "tamil-nadu/2025/"
        "TN_Budget_Analysis_2025-26.pdf"
    ),

    "Kerala": (
        "kerala/2025/"
        "Kerala_Budget_Analysis_2025-26.pdf"
    ),

    "Bihar": (
        "bihar/2025/"
        "Bihar_Budget_Analysis_2025-26.pdf"
    ),

    "Punjab": (
        "punjab/2025/"
        "Punjab_Budget_Analysis_2025-26.pdf"
    )

}


# ==========================================
# 3. FINANCIAL INDICATORS
# ==========================================

LABELS = {

    "revenue receipts": "revenue_receipts",

    "own tax revenue": "own_tax_revenue",

    "own non-tax revenue": "own_non_tax_revenue",

    "share in central taxes": "central_tax_share",

    "grants-in-aid from the centre": "central_grants",

    "revenue expenditure": "revenue_expenditure",

    "capital outlay": "capital_outlay",

    "fiscal deficit": "fiscal_deficit",

    "state gst": "sgst_actual"

}


# ==========================================
# 4. DOWNLOAD PDF REPORT
# ==========================================

def download_pdf(state, url):

    filename = (
        state.lower().replace(" ", "_")
        + "_2025_26.pdf"
    )

    file_path = RAW_DIR / filename

    if file_path.exists():

        print("Using previously downloaded PDF")

        return file_path

    print("Downloading PDF...")

    response = requests.get(
        url,
        timeout=60
    )

    response.raise_for_status()

    if not response.content.startswith(b"%PDF"):

        raise ValueError(
            "Downloaded file is not a PDF"
        )

    file_path.write_bytes(response.content)

    print("Download successful")

    return file_path


# ==========================================
# 5. CLEAN TEXT
# ==========================================

def normalize(text):

    text = str(text).lower()

    text = text.replace("–", "-")
    text = text.replace("—", "-")
    text = text.replace("\xa0", " ")

    return " ".join(text.split())


def clean_label(text):

    text = normalize(text)

    text = re.sub(
        r"^(?:\d+|[a-z])\.\s*",
        "",
        text
    )

    text = re.sub(
        r"\s*\([a-z+]+\)$",
        "",
        text
    )

    return text.strip()


def clean_number(value):

    if value is None:
        return None

    value = str(value).replace(",", "").strip()

    if re.fullmatch(r"-?\d+", value):
        return int(value)

    return None


# ==========================================
# 6. STORE EXTRACTED VALUES
# ==========================================

def store_value(data, key, value):

    if value is None:
        return

    if key in data and data[key] != value:

        raise ValueError(
            f"Conflicting values for {key}: "
            f"{data[key]} and {value}"
        )

    data[key] = value


# ==========================================
# 7. EXTRACT STRUCTURED PDF TABLES
# ==========================================

def extract_tables(document, data):

    for page in document:

        tables = page.find_tables()

        for table in tables.tables:

            rows = table.extract()

            actual_col = None
            budget_col = None

            for row in rows:

                if not row:
                    continue

                headers = [
                    normalize(cell)
                    for cell in row
                ]

                actual_header = f"{YEAR} actuals"
                budget_header = f"{YEAR} be"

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

                if actual_col is None:
                    continue

                if len(row) <= actual_col:
                    continue

                label = clean_label(row[0])

                # Extract GSDP from summary tables

                if label == "gsdp":

                    value = clean_number(
                        row[actual_col]
                    )

                    store_value(
                        data,
                        "gsdp",
                        value
                    )

                # Extract annexure indicators

                if budget_col is None:
                    continue

                if label not in LABELS:
                    continue

                key = LABELS[label]

                value = clean_number(
                    row[actual_col]
                )

                store_value(data, key, value)

                if (
                    key == "sgst_actual"
                    and len(row) > budget_col
                ):

                    budget = clean_number(
                        row[budget_col]
                    )

                    store_value(
                        data,
                        "sgst_budget",
                        budget
                    )


# ==========================================
# 8. FALLBACK TEXT EXTRACTION
# ==========================================

def extract_fallback(document, data):

    for page in document:

        text = page.get_text(
            "text",
            sort=True
        )

        normalized_text = normalize(text)

        # GSDP is typically in the summary table

        if "gsdp" not in data:

            if (
                "2023-24" in normalized_text
                and "actuals" in normalized_text
            ):

                match = re.search(
                    r"(?mi)^[ \t]*GSDP[ \t]+"
                    r"([\d,]+)[ \t]+"
                    r"(?=[\d,]+)",
                    text
                )

                if match:

                    value = clean_number(
                        match.group(1)
                    )

                    store_value(
                        data,
                        "gsdp",
                        value
                    )

        # Identify annexure pages

        if not (
            "2023-24 be" in normalized_text
            and "2023-24 actuals" in normalized_text
        ):

            continue

        for line in text.splitlines():

            line = normalize(line)

            match = re.match(
                r"^(.*?)\s+"
                r"([\d,]+)\s+"
                r"([\d,]+)"
                r"(?:\s+[-+\d.]+%)?$",
                line
            )

            if not match:
                continue

            label = clean_label(
                match.group(1)
            )

            if label not in LABELS:
                continue

            key = LABELS[label]

            budget = clean_number(
                match.group(2)
            )

            actual = clean_number(
                match.group(3)
            )

            store_value(data, key, actual)

            if key == "sgst_actual":

                store_value(
                    data,
                    "sgst_budget",
                    budget
                )


# ==========================================
# 9. PROCESS INDIVIDUAL STATE
# ==========================================

def process_state(state, relative_url):

    print("\n" + "=" * 55)

    print("Processing:", state)

    print("=" * 55)

    url = BASE_URL + relative_url

    pdf_path = download_pdf(state, url)

    data = {
        "state": state,
        "financial_year": YEAR,
        "source_url": url
    }

    with pymupdf.open(pdf_path) as document:

        print("Total pages:", len(document))

        print("Extracting PDF tables...")

        extract_tables(document, data)

        print("Running fallback extraction...")

        extract_fallback(document, data)

    validate_data(data)

    print("\nExtracted indicators:")

    for key, value in data.items():

        if key != "source_url":
            print(f"{key}: {value}")

    print(f"\nSUCCESS: {state}")

    return data


# ==========================================
# 10. LOAD EXISTING UP DATA
# ==========================================

def load_existing_data():

    up_file = (
        OUTPUT_DIR
        / "up_finances_2023_24.csv"
    )

    if not up_file.exists():

        raise FileNotFoundError(
            "UP historical CSV is missing."
        )

    df = pd.read_csv(up_file)

    if len(df) != 1 or df.isna().any().any():

        raise ValueError("Invalid UP dataset")

    record = df.iloc[0].to_dict()

    if (
        record["state"] != "Uttar Pradesh"
        or record["financial_year"] != YEAR
    ):

        raise ValueError("Unexpected UP record")

    validate_data(record)

    return record


# ==========================================
# 11. SAVE DATASETS
# ==========================================

def save_results(records, errors):

    df = pd.DataFrame(records)

    historical_file = (
        OUTPUT_DIR
        / "state_finances_2023_24.csv"
    )

    # Preserve previously extracted states

    if historical_file.exists():

        previous = pd.read_csv(
            historical_file
        )

        df = pd.concat(
            [previous, df],
            ignore_index=True
        )

        df = df.drop_duplicates(
            subset=["state", "financial_year"],
            keep="last"
        )

    df = df.sort_values("state")

    df.to_csv(
        historical_file,
        index=False
    )

    # Store extraction errors

    errors_df = pd.DataFrame(
        errors,
        columns=["state", "error"]
    )

    errors_df.to_csv(
        OUTPUT_DIR / "pdf_scraping_errors.csv",
        index=False
    )

    # Load FY 2024-25

    current_file = (
        OUTPUT_DIR
        / "state_finances_2024_25.csv"
    )

    current_df = pd.read_csv(current_file)

    # Combine both years

    combined = pd.concat(
        [df, current_df],
        ignore_index=True
    )

    if combined.duplicated(
        ["state", "financial_year"]
    ).any():

        raise ValueError(
            "Duplicate state-year records"
        )

    combined = combined.sort_values(
        ["state", "financial_year"]
    )

    combined.to_csv(
        OUTPUT_DIR / "fiscal_history_2023_25.csv",
        index=False
    )

    print("\nCombined dataset saved!")

    return combined


# ==========================================
# 12. CALCULATE GST GROWTH
# ==========================================

def calculate_growth(df):

    print("\n" + "=" * 55)

    print("STATE GST YEAR-ON-YEAR GROWTH")

    print("=" * 55)

    pivot = df.pivot(
        index="state",
        columns="financial_year",
        values="sgst_actual"
    )

    if (
        "2023-24" in pivot.columns
        and "2024-25" in pivot.columns
    ):

        previous = pivot["2023-24"]

        current = pivot["2024-25"]

        pivot["Growth (%)"] = (
            (current - previous)
            / previous.where(previous > 0)
            * 100
        )

        print(pivot.round(2).to_string())


# ==========================================
# 13. MAIN PROGRAM
# ==========================================

def main():

    print("=" * 55)

    print("FISCALLENS INDIA")

    print("MULTI-STATE HISTORICAL PDF SCRAPER")

    print("=" * 55)

    records = []
    errors = []

    # Load Uttar Pradesh

    up_record = load_existing_data()

    records.append(up_record)

    print("UP historical record loaded.")

    # Process remaining states

    for state, relative_url in REPORTS.items():

        try:

            record = process_state(
                state,
                relative_url
            )

            records.append(record)

        except Exception as error:

            print(f"\nFAILED: {state}")

            print("Reason:", error)

            errors.append({
                "state": state,
                "error": str(error)
            })

        time.sleep(3)

    combined = save_results(
        records,
        errors
    )

    calculate_growth(combined)

    print("\n" + "=" * 55)

    print("HISTORICAL PDF COLLECTION REPORT")

    print("=" * 55)

    print("Target states: 8")

    print("Successful:", len(records))

    print("Failed:", len(errors))

    print("Combined records:", len(combined))

    if errors:

        print("\nFAILED STATES")

        for item in errors:

            print(
                item["state"],
                "-",
                item["error"]
            )

    print("=" * 55)


if __name__ == "__main__":

    main()