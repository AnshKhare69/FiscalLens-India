import sqlite3
import pandas as pd
from pathlib import Path

# Project directory
BASE_DIR = Path(__file__).resolve().parent.parent

# File locations
CSV_PATH = (
    BASE_DIR
    / "data"
    / "processed"
    / "fiscal_history_2023_25.csv"
)

DB_PATH = BASE_DIR / "database" / "fiscallens.db"

DB_PATH.parent.mkdir(exist_ok=True)


def main():

    print("=" * 60)
    print("FISCALLENS INDIA - DATABASE INTEGRATION")
    print("=" * 60)

    # Step 1: Load CSV
    df = pd.read_csv(CSV_PATH)

    print("\nDataset loaded successfully")
    print("Total records:", len(df))
    print("Total states:", df["state"].nunique())

    # Step 2: Validate dataset
    if df.isnull().any().any():
        raise ValueError("Missing values detected")

    if df.duplicated(["state", "financial_year"]).any():
        raise ValueError("Duplicate records detected")

    if (
        len(df) != 16
        or df["state"].nunique() != 8
        or set(df["financial_year"]) != {"2023-24", "2024-25"}
    ):
        raise ValueError("Unexpected state or year coverage")

    # Step 3: Connect to SQLite
    conn = sqlite3.connect(DB_PATH)

    try:
        conn.execute("PRAGMA foreign_keys = ON")

        cursor = conn.cursor()

        print("\nDatabase connected successfully")

        # Step 4: Create states table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS states (
                state_id INTEGER PRIMARY KEY,
                state_name TEXT NOT NULL UNIQUE
            )
        """)

        # Step 5: Create financial table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS state_finances (
                id INTEGER PRIMARY KEY,

                state_id INTEGER NOT NULL,
                financial_year TEXT NOT NULL,

                gsdp INTEGER NOT NULL CHECK(gsdp > 0),
                revenue_receipts INTEGER NOT NULL,
                own_tax_revenue INTEGER NOT NULL,
                own_non_tax_revenue INTEGER NOT NULL,

                central_tax_share INTEGER NOT NULL,
                central_grants INTEGER NOT NULL,

                revenue_expenditure INTEGER NOT NULL,
                capital_outlay INTEGER NOT NULL,
                fiscal_deficit INTEGER NOT NULL,

                sgst_actual INTEGER NOT NULL,
                sgst_budget INTEGER NOT NULL
                    CHECK(sgst_budget > 0),

                source_url TEXT NOT NULL,

                FOREIGN KEY (state_id)
                    REFERENCES states(state_id),

                UNIQUE(state_id, financial_year)
            )
        """)

        print("Tables created successfully")

        # Step 6: Insert unique states
        for state in sorted(df["state"].unique()):

            cursor.execute("""
                INSERT INTO states (state_name)
                VALUES (?)
                ON CONFLICT(state_name) DO NOTHING
            """, (state,))

        # Step 7: Insert financial records
        for _, row in df.iterrows():

            cursor.execute("""
                SELECT state_id
                FROM states
                WHERE state_name = ?
            """, (row["state"],))

            state_id = cursor.fetchone()[0]

            cursor.execute("""
                INSERT INTO state_finances (
                    state_id,
                    financial_year,
                    gsdp,
                    revenue_receipts,
                    own_tax_revenue,
                    own_non_tax_revenue,
                    central_tax_share,
                    central_grants,
                    revenue_expenditure,
                    capital_outlay,
                    fiscal_deficit,
                    sgst_actual,
                    sgst_budget,
                    source_url
                )

                VALUES (
                    ?, ?, ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?, ?, ?
                )

                ON CONFLICT(state_id, financial_year)
                DO UPDATE SET
                    gsdp = excluded.gsdp,
                    revenue_receipts = excluded.revenue_receipts,
                    own_tax_revenue = excluded.own_tax_revenue,
                    own_non_tax_revenue = excluded.own_non_tax_revenue,
                    central_tax_share = excluded.central_tax_share,
                    central_grants = excluded.central_grants,
                    revenue_expenditure = excluded.revenue_expenditure,
                    capital_outlay = excluded.capital_outlay,
                    fiscal_deficit = excluded.fiscal_deficit,
                    sgst_actual = excluded.sgst_actual,
                    sgst_budget = excluded.sgst_budget,
                    source_url = excluded.source_url
            """, (
                state_id,
                row["financial_year"],
                int(row["gsdp"]),
                int(row["revenue_receipts"]),
                int(row["own_tax_revenue"]),
                int(row["own_non_tax_revenue"]),
                int(row["central_tax_share"]),
                int(row["central_grants"]),
                int(row["revenue_expenditure"]),
                int(row["capital_outlay"]),
                int(row["fiscal_deficit"]),
                int(row["sgst_actual"]),
                int(row["sgst_budget"]),
                row["source_url"]
            ))

        # Step 8: Verify database
        cursor.execute("SELECT COUNT(*) FROM states")
        state_count = cursor.fetchone()[0]

        cursor.execute("""
            SELECT COUNT(*) FROM state_finances
        """)
        record_count = cursor.fetchone()[0]

        cursor.execute("PRAGMA foreign_key_check")

        if cursor.fetchall():
            raise ValueError("Foreign key validation failed")

        conn.commit()

        print("\nData inserted successfully")

        # Step 9: First analytical SQL query
        query = """
            SELECT
                s.state_name AS State,
                f.financial_year AS Year,
                f.revenue_receipts AS Revenue,
                f.sgst_actual AS SGST,
                f.fiscal_deficit AS Deficit,

                ROUND(
                    100.0 * f.fiscal_deficit / f.gsdp,
                    2
                ) AS Deficit_Percentage

            FROM state_finances f

            JOIN states s
                ON f.state_id = s.state_id

            ORDER BY
                s.state_name,
                f.financial_year
        """

        result = pd.read_sql_query(query, conn)

        print("\nFINANCIAL DATABASE PREVIEW\n")
        print(result.to_string(index=False))

        # Final report
        print("\n" + "=" * 60)
        print("DATABASE CREATION REPORT")
        print("=" * 60)

        print("States stored:", state_count)
        print("Financial records stored:", record_count)
        print("Database location:", DB_PATH)
        print("Foreign key validation: PASSED")

        print("\nDATABASE INTEGRATION SUCCESSFUL")

        print("=" * 60)

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


if __name__ == "__main__":
    main()