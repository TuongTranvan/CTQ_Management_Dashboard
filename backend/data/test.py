import argparse
from pathlib import Path

import duckdb


# ============================================================
# CONFIG
# ============================================================

DEFAULT_PARQUET = Path(__file__).resolve().parent / "reflow_ctq.parquet"

DEFAULT_OUTPUT = "SMT2-3_CTQ_20261215_18.csv"

DEFAULT_MACHINE = "s2rf-a03"

DEFAULT_START = "2026-12-15"
DEFAULT_END = "2026-12-19"  # Exclusive: không lấy ngày 19


PARAMETERS = [
    "E_Zone10_Sensor_Left",
    "E_Zone10_Sensor_Right",
    "E_Zone11_Sensor_Left",
    "E_Zone11_Sensor_Right",
]


# ============================================================
# HELPERS
# ============================================================

def ident(name):
    """Escape tên column cho DuckDB."""
    return '"' + name.replace('"', '""') + '"'


def get_columns(con, parquet_path):
    """Lấy danh sách columns từ Parquet."""
    schema = con.execute(
        "DESCRIBE SELECT * FROM read_parquet(?)",
        [str(parquet_path)]
    ).fetchall()

    return [row[0] for row in schema]


# ============================================================
# MAIN
# ============================================================

def main():

    parser = argparse.ArgumentParser(
        description="Extract SMT2-3 Reflow CTQ data"
    )

    parser.add_argument(
        "parquet",
        nargs="?",
        default=str(DEFAULT_PARQUET),
        help="Path to reflow_ctq.parquet"
    )

    parser.add_argument(
        "--output",
        default=DEFAULT_OUTPUT,
        help="Output CSV path"
    )

    parser.add_argument(
        "--start",
        default=DEFAULT_START
    )

    parser.add_argument(
        "--end",
        default=DEFAULT_END,
        help="Exclusive end date"
    )

    parser.add_argument(
        "--machine",
        default=DEFAULT_MACHINE
    )

    args = parser.parse_args()

    parquet_path = Path(args.parquet).resolve()
    output_path = Path(args.output).resolve()

    # ========================================================
    # CHECK INPUT
    # ========================================================

    if not parquet_path.is_file():
        raise SystemExit(
            f"Parquet file not found: {parquet_path}"
        )

    if parquet_path == output_path:
        raise SystemExit(
            "Output cannot overwrite source Parquet."
        )

    # ========================================================
    # CONNECT DUCKDB
    # ========================================================

    con = duckdb.connect(database=":memory:")

    con.execute("SET threads=2")

    try:

        columns = get_columns(con, parquet_path)

        # ====================================================
        # REQUIRED COLUMNS
        # ====================================================

        base_columns = [
            "StartTime",
            "EndTime",
            "Machine_ID",
            "Panel_SN",
            "Source_File",
        ]

        missing_base = [
            col for col in base_columns
            if col not in columns
        ]

        if missing_base:
            raise SystemExit(
                f"Missing required columns: {missing_base}"
            )

        # ====================================================
        # PARAMETER COLUMNS + SPEC LIMITS
        # ====================================================

        parameter_columns = []

        for p in PARAMETERS:
            parameter_columns.extend([
                p,
                f"{p}_lowerlimit",
                f"{p}_upperlimit",
            ])

        missing_params = [
            col for col in parameter_columns
            if col not in columns
        ]

        if missing_params:
            raise SystemExit(
                f"Missing parameter/spec columns: {missing_params}"
            )

        # ====================================================
        # SELECT COLUMNS
        # ====================================================

        selected_columns = base_columns + parameter_columns

        selected_sql = ",\n                ".join(
            ident(col) for col in selected_columns
        )

        # ====================================================
        # FILTER QUERY
        # ====================================================

        sql = f"""
            SELECT
                {selected_sql}

            FROM read_parquet(?)

            WHERE
                TRY_CAST("StartTime" AS TIMESTAMP)
                    >= CAST(? AS TIMESTAMP)

                AND TRY_CAST("StartTime" AS TIMESTAMP)
                    < CAST(? AS TIMESTAMP)

                AND LOWER(
                    TRIM(
                        CAST("Machine_ID" AS VARCHAR)
                    )
                ) = LOWER(?)

            ORDER BY
                TRY_CAST("StartTime" AS TIMESTAMP)
        """

        params = [
            str(parquet_path),
            args.start,
            args.end,
            args.machine,
        ]

        # ====================================================
        # COUNT MATCHING RECORDS
        # ====================================================

        count_sql = """
            SELECT COUNT(*)

            FROM read_parquet(?)

            WHERE
                TRY_CAST("StartTime" AS TIMESTAMP)
                    >= CAST(? AS TIMESTAMP)

                AND TRY_CAST("StartTime" AS TIMESTAMP)
                    < CAST(? AS TIMESTAMP)

                AND LOWER(
                    TRIM(
                        CAST("Machine_ID" AS VARCHAR)
                    )
                ) = LOWER(?)
        """

        total_rows = con.execute(
            count_sql,
            params
        ).fetchone()[0]

        print("=" * 60)
        print("REFLOW CTQ DATA EXPORT")
        print("=" * 60)

        print(f"Parquet : {parquet_path}")
        print(f"Machine : {args.machine}")
        print(f"Start   : {args.start}")
        print(f"End     : {args.end} (exclusive)")
        print(f"Records : {total_rows:,}")

        if total_rows == 0:
            print("\nWARNING: No matching records found.")
            print("Please check Machine_ID and StartTime.")
            return

        # ====================================================
        # EXPORT CSV
        # ====================================================

        output_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        # DuckDB COPY xuất trực tiếp, không load toàn bộ vào RAM.
        # Dùng đường dẫn output đã escape an toàn.
        output_sql = str(output_path).replace("'", "''")

        export_sql = f"""
            COPY (
                {sql}
            )
            TO '{output_sql}'
            (
                FORMAT CSV,
                HEADER TRUE
            )
        """

        con.execute(
            export_sql,
            params
        )

        # ====================================================
        # FINISH
        # ====================================================

        print("\nEXPORT SUCCESS")

        print(f"Output  : {output_path}")
        print(f"Rows    : {total_rows:,}")
        print(f"Columns : {len(selected_columns)}")

        print("\nExported columns:")

        for col in selected_columns:
            print(f"  - {col}")

        print("\nSource Parquet was not modified.")

    finally:
        con.close()


if __name__ == "__main__":
    main()