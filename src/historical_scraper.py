import pandas as pd
import requests
import time

from pathlib import Path

import multi_state_scraper as scraper


# ==========================================
# 1. PROJECT CONFIGURATION
# ==========================================

ROOT = Path(__file__).resolve().parent.parent

OUTPUT_DIR = ROOT / "data" / "processed"

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True
)

YEAR = "2023-24"

BUDGET_YEAR = "2025-26"

STATES = scraper.STATES


# ==========================================
# 2. CONFIGURE EXISTING SCRAPER
# ==========================================

scraper.YEAR = YEAR

scraper.BUDGET_YEAR = BUDGET_YEAR


# ==========================================
# 3. LOAD EXISTING UP DATA
# ==========================================

def load_up_data():

    file_path = (
        OUTPUT_DIR
        / "up_finances_2023_24.csv"
    )

    if not file_path.exists():

        raise FileNotFoundError(
            "Run extract_up_2023_24.py first."
        )

    df = pd.read_csv(file_path)

    if len(df) != 1:
        raise ValueError(
            "Expected exactly one UP record."
        )

    if df.isna().any().any():
        raise ValueError(
            "UP dataset contains missing values."
        )

    record = df.iloc[0].to_dict()

    if record["state"] != "Uttar Pradesh":
        raise ValueError("Incorrect state")

    if record["financial_year"] != YEAR:
        raise ValueError("Incorrect financial year")

    scraper.validate_data(record)

    print("Uttar Pradesh PDF data loaded successfully.")

    return record


# ==========================================
# 4. HISTORICAL DATA COLLECTION
# ==========================================

def collect_historical_data():

    successful_records = []

    failed_records = []

    # Reuse previously extracted PDF data

    up_record = load_up_data()

    successful_records.append(up_record)

    # Process remaining states

    for state, slug in STATES.items():

        if state == "Uttar Pradesh":
            continue

        print("\n" + "=" * 55)

        print("State:", state)
        print("Financial Year:", YEAR)
        print("Budget Report:", BUDGET_YEAR)

        print("=" * 55)

        try:

            record = scraper.scrape_state(
                state,
                slug
            )

            successful_records.append(record)

        except (
            requests.RequestException,
            ValueError
        ) as error:

            print(f"FAILED: {state}")

            print("Reason:", error)

            failed_records.append({
                "state": state,
                "financial_year": YEAR,
                "error": str(error),
                "source_url": (
                    f"{scraper.BASE_URL}{slug}"
                    f"-budget-analysis-{BUDGET_YEAR}"
                )
            })

        time.sleep(3)

    return successful_records, failed_records


# ==========================================
# 5. SAVE HISTORICAL DATA
# ==========================================

def save_data(records, errors):

    df = pd.DataFrame(records)

    df = df.sort_values("state")

    output_file = (
        OUTPUT_DIR
        / "state_finances_2023_24.csv"
    )

    # Preserve previously collected records

    if output_file.exists():

        previous_df = pd.read_csv(output_file)

        df = pd.concat(
            [previous_df, df],
            ignore_index=True
        )

        df = df.drop_duplicates(
            subset=[
                "state",
                "financial_year"
            ],
            keep="last"
        )

        df = df.sort_values("state")

    df.to_csv(
        output_file,
        index=False
    )

    print("\nHistorical dataset saved!")

    print(output_file)

    # Save failed extraction report

    errors_df = pd.DataFrame(
        errors,
        columns=[
            "state",
            "financial_year",
            "error",
            "source_url"
        ]
    )

    error_file = (
        OUTPUT_DIR
        / "historical_errors_2023_24.csv"
    )

    errors_df.to_csv(
        error_file,
        index=False
    )

    return df


# ==========================================
# 6. COMBINE BOTH FINANCIAL YEARS
# ==========================================

def combine_datasets(historical_df):

    current_file = (
        OUTPUT_DIR
        / "state_finances_2024_25.csv"
    )

    if not current_file.exists():

        raise FileNotFoundError(
            "2024-25 dataset is missing."
        )

    current_df = pd.read_csv(current_file)

    combined_df = pd.concat(
        [
            historical_df,
            current_df
        ],
        ignore_index=True
    )

    if combined_df.duplicated(
        ["state", "financial_year"]
    ).any():

        raise ValueError(
            "Duplicate state-year records found."
        )

    combined_df = combined_df.sort_values(
        ["state", "financial_year"]
    )

    combined_file = (
        OUTPUT_DIR
        / "fiscal_history_2023_25.csv"
    )

    combined_df.to_csv(
        combined_file,
        index=False
    )

    print("\nCombined historical dataset created!")

    return combined_df


# ==========================================
# 7. CALCULATE YEAR-ON-YEAR GROWTH
# ==========================================

def calculate_growth(df):

    print("\n" + "=" * 55)

    print("YEAR-ON-YEAR GST GROWTH")

    print("=" * 55)

    for state in STATES:

        state_data = df[
            df["state"] == state
        ]

        previous = state_data[
            state_data["financial_year"] == "2023-24"
        ]

        current = state_data[
            state_data["financial_year"] == "2024-25"
        ]

        if previous.empty or current.empty:

            print(f"{state}: Data incomplete")

            continue

        old_gst = previous.iloc[0]["sgst_actual"]

        new_gst = current.iloc[0]["sgst_actual"]

        if old_gst <= 0:

            print(f"{state}: Invalid baseline")

            continue

        growth = (
            (new_gst - old_gst)
            / old_gst
        ) * 100

        print(f"{state}: {growth:+.2f}%")


# ==========================================
# 8. MAIN PROGRAM
# ==========================================

def main():

    print("=" * 55)

    print("FISCALLENS INDIA")

    print("HISTORICAL DATA COLLECTION ENGINE")

    print("=" * 55)

    records, errors = collect_historical_data()

    historical_df = save_data(
        records,
        errors
    )

    combined_df = combine_datasets(
        historical_df
    )

    calculate_growth(combined_df)

    print("\n" + "=" * 55)

    print("HISTORICAL COLLECTION REPORT")

    print("=" * 55)

    print("Financial Year:", YEAR)

    print("Total states:", len(STATES))

    print("Successful this run:", len(records))

    print("Failed this run:", len(errors))

    print(
        "Historical records available:",
        len(historical_df)
    )

    print(
        "Combined records:",
        len(combined_df)
    )

    print(
        "Target records for two years: 16"
    )

    if errors:

        print("\nSTATES REQUIRING FURTHER EXTRACTION")

        for error in errors:

            print(
                error["state"],
                "-",
                error["error"]
            )

    print("=" * 55)


# ==========================================
# 9. EXECUTION
# ==========================================

if __name__ == "__main__":

    main()