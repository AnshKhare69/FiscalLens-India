import requests
import pandas as pd
from bs4 import BeautifulSoup
from pathlib import Path
from urllib.parse import urljoin
import time
import re


BASE_DIR = Path(__file__).resolve().parent.parent

OUTPUT_DIR = BASE_DIR / "data" / "inspection"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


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


YEARS = {
    "2022-23": "2024-25",
    "2021-22": "2023-24",
    "2020-21": "2022-23"
}


BASE_URL = "https://prsindia.org/budgets/states/"


def normalize(text):

    text = text.lower()

    text = text.replace("–", "-")
    text = text.replace("—", "-")
    text = text.replace("−", "-")

    text = re.sub(r"\s+", " ", text)

    return text.strip()


def inspect_page(state, slug, year, report_year):

    url = (
        f"{BASE_URL}{slug}-budget-analysis-"
        f"{report_year}"
    )

    print(f"\nInspecting {state} | FY {year}")

    result = {
        "state": state,
        "financial_year": year,
        "report_year": report_year,
        "source_url": url,
        "status": None,
        "tables_found": 0,
        "actuals_found": False,
        "sgst_found": False,
        "gsdp_found": False,
        "budget_found": False,
        "pdf_url": "",
        "recommendation": "",
        "error": ""
    }

    try:

        response = requests.get(
            url,
            timeout=30,
            headers={
                "User-Agent":
                    "FiscalLensIndia/0.9 AcademicResearch"
            }
        )

        result["status"] = response.status_code

        response.raise_for_status()

        soup = BeautifulSoup(
            response.content,
            "html.parser"
        )

        tables = soup.find_all("table")

        result["tables_found"] = len(tables)

        # Inspect all table contents

        for table in tables:

            text = normalize(
                table.get_text(" ", strip=True)
            )

            actual_pattern = (
                re.escape(year) + r"\s*actuals?"
            )

            budget_pattern = (
                re.escape(year)
                + r"\s*(be\b|budget estimates?)"
            )

            has_actual = bool(
                re.search(actual_pattern, text)
            )

            has_budget = bool(
                re.search(budget_pattern, text)
            )

            if has_actual:
                result["actuals_found"] = True

            if has_budget:
                result["budget_found"] = True

            if has_actual and (
                "state gst" in text
                or "sgst" in text
                or "state goods and services tax" in text
            ):
                result["sgst_found"] = True

            if has_actual and (
                "gsdp" in text
                or "gross state domestic product" in text
            ):
                result["gsdp_found"] = True

        # Find candidate PDF links

        pdf_links = []

        for link in soup.find_all("a", href=True):

            href = link["href"]

            if ".pdf" in href.lower():

                full_url = urljoin(
                    response.url,
                    href
                )

                pdf_links.append(full_url)

        if pdf_links:

            matching_links = [
                link for link in pdf_links
                if "budget" in link.lower()
                and report_year in link
            ]

            if matching_links:
                result["pdf_url"] = matching_links[0]

            else:
                result["pdf_url"] = pdf_links[0]

        # Recommend extraction method

        if (
            result["actuals_found"]
            and result["sgst_found"]
            and result["budget_found"]
            and result["gsdp_found"]
        ):

            result["recommendation"] = "HTML"

        elif result["pdf_url"]:

            result["recommendation"] = "PDF candidate"

        elif result["tables_found"] > 0:

            result["recommendation"] = "Partial HTML"

        else:

            result["recommendation"] = "Manual inspection"

        print("Tables:", len(tables))
        print("Actuals:", result["actuals_found"])
        print("SGST:", result["sgst_found"])
        print("GSDP:", result["gsdp_found"])
        print("Budget:", result["budget_found"])
        print("Method:", result["recommendation"])

    except requests.RequestException as error:

        result["error"] = str(error)

        result["recommendation"] = "Request failed"

        print("ERROR:", error)

    return result


def main():

    results = []

    print("=" * 65)
    print("FISCALLENS HISTORICAL DATA INSPECTION")
    print("=" * 65)

    for year, report_year in YEARS.items():

        print("\n" + "=" * 65)
        print("FINANCIAL YEAR:", year)
        print("=" * 65)

        for state, slug in STATES.items():

            result = inspect_page(
                state,
                slug,
                year,
                report_year
            )

            results.append(result)

            # Avoid excessive requests
            time.sleep(2)

    df = pd.DataFrame(results)

    output_file = (
        OUTPUT_DIR / "historical_availability.csv"
    )

    df.to_csv(output_file, index=False)

    print("\n" + "=" * 75)
    print("FINAL HISTORICAL INSPECTION REPORT")
    print("=" * 75)

    print(
        df[[
            "state",
            "financial_year",
            "tables_found",
            "recommendation"
        ]].to_string(index=False)
    )

    print("\nEXTRACTION METHOD SUMMARY")

    print(
        df["recommendation"].value_counts()
    )

    print("\nYEAR-WISE AVAILABILITY")

    print(
        pd.crosstab(
            df["financial_year"],
            df["recommendation"]
        ).to_string()
    )

    print("\nTotal pages inspected:", len(df))

    print("Report saved at:", output_file)

    print("\nINSPECTION COMPLETED")


if __name__ == "__main__":
    main()