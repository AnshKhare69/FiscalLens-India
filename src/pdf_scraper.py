import requests
import pymupdf
from pathlib import Path

# =====================================
# 1. PROJECT CONFIGURATION
# =====================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent

RAW_DIR = PROJECT_ROOT / "data" / "raw"

RAW_DIR.mkdir(parents=True, exist_ok=True)


# =====================================
# 2. PDF SOURCE
# =====================================

URL = (
    "https://prsindia.org/files/budget/"
    "budget_state/uttar-pradesh/2025/"
    "UP_Budget_Analysis_2025-26.pdf"
)

PDF_PATH = RAW_DIR / "up_budget_2025_26.pdf"

TEXT_PATH = RAW_DIR / "up_budget_2025_26.txt"


# =====================================
# 3. DOWNLOAD PDF
# =====================================

def download_pdf():

    if PDF_PATH.exists():

        print("PDF already downloaded.")

        return

    print("Downloading budget report...")

    response = requests.get(
        URL,
        timeout=60
    )

    response.raise_for_status()

    if not response.content.startswith(b"%PDF"):

        raise ValueError(
            "Downloaded file is not a valid PDF."
        )

    PDF_PATH.write_bytes(response.content)

    print("PDF downloaded successfully.")

    print("Saved at:", PDF_PATH)


# =====================================
# 4. EXTRACT TEXT FROM PDF
# =====================================

def extract_text():

    all_text = []

    with pymupdf.open(PDF_PATH) as document:

        print("\nTotal pages:", len(document))

        for page_number, page in enumerate(
            document,
            start=1
        ):

            text = page.get_text(
                "text",
                sort=True
            )

            all_text.append(
                f"\n--- PAGE {page_number} ---\n"
            )

            all_text.append(text)

    result = "\n".join(all_text)

    TEXT_PATH.write_text(
        result,
        encoding="utf-8"
    )

    print("Text extraction successful.")

    return result


# =====================================
# 5. IDENTIFY FINANCIAL INFORMATION
# =====================================

def find_financial_data(text):

    keywords = [
        "State GST",
        "Own Tax Revenue",
        "Revenue Receipts",
        "Fiscal Deficit",
        "Capital Outlay",
        "GSDP",
        "Revenue Expenditure",
        "Share in central taxes",
        "Grants-in-aid"
    ]

    print("\n" + "=" * 60)

    print("FINANCIAL INFORMATION FOUND")

    print("=" * 60)

    lines = text.splitlines()

    for line in lines:

        if any(
            keyword.lower() in line.lower()
            for keyword in keywords
        ):

            print(line.strip())


# =====================================
# 6. INSPECT ANNEXURE TABLES
# =====================================

def inspect_tables():

    with pymupdf.open(PDF_PATH) as document:

        page = document[-1]

        tables = page.find_tables()

        print("\n" + "=" * 60)

        print("LAST PAGE TABLE EXTRACTION")

        print("=" * 60)

        print("Tables detected:", len(tables.tables))

        for index, table in enumerate(
            tables.tables,
            start=1
        ):

            print(f"\nTABLE {index}")

            extracted = table.extract()

            for row in extracted:

                print(row)


# =====================================
# 7. MAIN PROGRAM
# =====================================

def main():

    print("=" * 60)

    print("FISCALLENS INDIA")

    print("HISTORICAL PDF DATA EXTRACTION")

    print("=" * 60)

    download_pdf()

    text = extract_text()

    find_financial_data(text)

    inspect_tables()

    print("\n" + "=" * 60)

    print("PDF INSPECTION COMPLETED")

    print("=" * 60)


if __name__ == "__main__":

    main()