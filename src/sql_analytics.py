import sqlite3
import pandas as pd
from pathlib import Path


# Project paths
BASE_DIR = Path(__file__).resolve().parent.parent

DB_PATH = BASE_DIR / "database" / "fiscallens.db"

OUTPUT_DIR = BASE_DIR / "data" / "analytics"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# Display and export SQL query results
def execute_query(conn, title, query, filename):

    print("\n" + "=" * 75)
    print(title)
    print("=" * 75)

    result = pd.read_sql_query(query, conn)

    print(result.to_string(index=False))

    result.to_csv(
        OUTPUT_DIR / filename,
        index=False
    )

    return result


def main():

    if not DB_PATH.exists():
        raise FileNotFoundError("Database not found")

    conn = sqlite3.connect(DB_PATH)

    conn.execute("PRAGMA query_only = ON")

    print("=" * 75)
    print("FISCALLENS INDIA - SQL ANALYTICS ENGINE")
    print("=" * 75)

    try:

        # QUERY 1
        # Fiscal self-reliance

        query1 = """
        SELECT
            s.state_name AS State,

            ROUND(
                100.0 * (
                    f.own_tax_revenue +
                    f.own_non_tax_revenue
                ) / NULLIF(f.revenue_receipts, 0),
                2
            ) AS Self_Reliance_Percent

        FROM state_finances f

        JOIN states s
            ON f.state_id = s.state_id

        WHERE f.financial_year = '2024-25'

        ORDER BY Self_Reliance_Percent DESC
        """

        execute_query(
            conn,
            "1. FISCAL SELF-RELIANCE RANKING",
            query1,
            "fiscal_self_reliance.csv"
        )


        # QUERY 2
        # States receiving over 50% of revenue
        # from central transfers

        query2 = """
        SELECT
            s.state_name AS State,

            f.central_tax_share +
            f.central_grants AS Central_Transfers,

            ROUND(
                100.0 * (
                    f.central_tax_share +
                    f.central_grants
                ) / NULLIF(f.revenue_receipts, 0),
                2
            ) AS Dependency_Percent

        FROM state_finances f

        JOIN states s
            ON f.state_id = s.state_id

        WHERE f.financial_year = '2024-25'

        AND (
            f.central_tax_share +
            f.central_grants
        ) > 0.5 * f.revenue_receipts

        ORDER BY Dependency_Percent DESC
        """

        execute_query(
            conn,
            "2. CENTRAL TRANSFERS ABOVE 50% OF RECEIPTS",
            query2,
            "central_dependency.csv"
        )


        # QUERY 3
        # GST year-on-year growth

        query3 = """
        WITH gst_history AS (

            SELECT
                s.state_name AS State,
                f.financial_year AS Year,
                f.sgst_actual AS Current_GST,

                LAG(f.sgst_actual) OVER (
                    PARTITION BY f.state_id
                    ORDER BY f.financial_year
                ) AS Previous_GST

            FROM state_finances f

            JOIN states s
                ON f.state_id = s.state_id

            WHERE f.financial_year IN (
                '2023-24', '2024-25'
            )
        )

        SELECT
            State,
            Year,
            Previous_GST,
            Current_GST,

            ROUND(
                100.0 * (
                    Current_GST - Previous_GST
                ) / NULLIF(Previous_GST, 0),
                2
            ) AS GST_Growth_Percent

        FROM gst_history

        WHERE Previous_GST IS NOT NULL

        ORDER BY GST_Growth_Percent DESC
        """

        execute_query(
            conn,
            "3. STATE GST YEAR-ON-YEAR GROWTH",
            query3,
            "gst_growth.csv"
        )


        # QUERY 4
        # Fiscal deficit ranking

        query4 = """
        SELECT
            s.state_name AS State,

            f.fiscal_deficit AS Fiscal_Deficit,

            ROUND(
                100.0 * f.fiscal_deficit
                / NULLIF(f.gsdp, 0),
                2
            ) AS Deficit_Percent,

            RANK() OVER (
                ORDER BY
                100.0 * f.fiscal_deficit
                / NULLIF(f.gsdp, 0) ASC
            ) AS Deficit_Rank

        FROM state_finances f

        JOIN states s
            ON f.state_id = s.state_id

        WHERE f.financial_year = '2024-25'

        ORDER BY Deficit_Rank
        """

        execute_query(
            conn,
            "4. FISCAL DEFICIT TO GSDP RANKING",
            query4,
            "deficit_ranking.csv"
        )


        # QUERY 5
        # GST budget accuracy

        query5 = """
        SELECT
            s.state_name AS State,

            f.sgst_budget AS Budget_Estimate,

            f.sgst_actual AS Actual_Revenue,

            f.sgst_actual -
            f.sgst_budget AS Revenue_Gap,

            ROUND(
                100.0 * (
                    f.sgst_actual - f.sgst_budget
                ) / NULLIF(f.sgst_budget, 0),
                2
            ) AS Deviation_Percent,

            CASE

                WHEN f.sgst_actual > f.sgst_budget
                    THEN 'Above Budget'

                WHEN f.sgst_actual < f.sgst_budget
                    THEN 'Below Budget'

                ELSE 'On Target'

            END AS Budget_Status

        FROM state_finances f

        JOIN states s
            ON f.state_id = s.state_id

        WHERE f.financial_year = '2024-25'

        ORDER BY ABS(
            100.0 * (f.sgst_actual - f.sgst_budget)
            / NULLIF(f.sgst_budget, 0)
        ) DESC
        """

        execute_query(
            conn,
            "5. GST BUDGET ACCURACY ANALYSIS",
            query5,
            "gst_budget_accuracy.csv"
        )


        # QUERY 6
        # Capital outlay growth

        query6 = """
        WITH capital_history AS (

            SELECT
                s.state_name AS State,

                f.financial_year AS Year,

                f.capital_outlay AS Current_Outlay,

                LAG(f.capital_outlay) OVER (
                    PARTITION BY f.state_id
                    ORDER BY f.financial_year
                ) AS Previous_Outlay

            FROM state_finances f

            JOIN states s
                ON f.state_id = s.state_id

            WHERE f.financial_year IN (
                '2023-24', '2024-25'
            )
        )

        SELECT
            State,
            Previous_Outlay,
            Current_Outlay,

            ROUND(
                100.0 * (
                    Current_Outlay - Previous_Outlay
                ) / NULLIF(Previous_Outlay, 0),
                2
            ) AS Growth_Percent

        FROM capital_history

        WHERE Previous_Outlay IS NOT NULL

        ORDER BY Growth_Percent DESC
        """

        execute_query(
            conn,
            "6. CAPITAL OUTLAY GROWTH",
            query6,
            "capital_outlay_growth.csv"
        )


        # QUERY 7
        # Fiscal deficit threshold analysis
        # Illustrative research thresholds

        query7 = """
        SELECT
            s.state_name AS State,

            ROUND(
                100.0 * f.fiscal_deficit
                / NULLIF(f.gsdp, 0),
                2
            ) AS Deficit_Percent,

            CASE

                WHEN 100.0 * f.fiscal_deficit
                    / f.gsdp > 4
                    THEN 'Above 4%'

                WHEN 100.0 * f.fiscal_deficit
                    / f.gsdp > 3
                    THEN 'Above 3% to 4%'

                ELSE '3% or below'

            END AS Deficit_Category

        FROM state_finances f

        JOIN states s
            ON f.state_id = s.state_id

        WHERE f.financial_year = '2024-25'

        ORDER BY Deficit_Percent DESC
        """

        execute_query(
            conn,
            "7. FISCAL DEFICIT THRESHOLD ANALYSIS",
            query7,
            "deficit_thresholds.csv"
        )


        # QUERY 8
        # Changes in GST revenue rankings

        query8 = """
        WITH gst_ranking AS (

            SELECT
                s.state_name AS State,

                f.financial_year AS Year,

                DENSE_RANK() OVER (
                    PARTITION BY f.financial_year
                    ORDER BY f.sgst_actual DESC
                ) AS GST_Rank

            FROM state_finances f

            JOIN states s
                ON f.state_id = s.state_id

            WHERE f.financial_year IN (
                '2023-24', '2024-25'
            )
        ),

        ranking_comparison AS (

            SELECT
                State,

                MAX(
                    CASE WHEN Year = '2023-24'
                    THEN GST_Rank END
                ) AS Previous_Rank,

                MAX(
                    CASE WHEN Year = '2024-25'
                    THEN GST_Rank END
                ) AS Current_Rank

            FROM gst_ranking

            GROUP BY State
        )

        SELECT
            State,
            Previous_Rank,
            Current_Rank,

            Previous_Rank -
            Current_Rank AS Rank_Improvement

        FROM ranking_comparison

        ORDER BY Current_Rank
        """

        execute_query(
            conn,
            "8. GST REVENUE RANKING CHANGES",
            query8,
            "gst_ranking_changes.csv"
        )


        print("\n" + "=" * 75)
        print("SQL ANALYTICS REPORT")
        print("=" * 75)

        print("Queries executed: 8")
        print("CSV reports generated: 8")
        print("Output directory:", OUTPUT_DIR)

        print("\nSQL ANALYTICS COMPLETED SUCCESSFULLY")

        print("=" * 75)

    finally:
        conn.close()


if __name__ == "__main__":
    main()