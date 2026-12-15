from functools import lru_cache
from app.database.connection import conn


class CpkRepository:
    @staticmethod
    def get_table(process: str) -> str:
        return (
            "reflow_ctq_cpk"
            if process.lower() == "reflow"
            else "deflux_ctq_cpk"
        )

    @staticmethod
    @lru_cache(maxsize=4)
    def get_columns(table_name: str) -> list[str]:
        """Cache danh sách cột để tránh query lại schema mỗi request."""
        with conn.cursor() as cursor:
            rel = cursor.execute(f"SELECT * FROM {table_name} LIMIT 0")
            return [col[0] for col in rel.description]

    @staticmethod
    @lru_cache(maxsize=4)
    def get_parameter_definitions(
        table_name: str
    ) -> list[dict]:

        columns = (
            CpkRepository.get_columns(
                table_name
            )
        )

        column_set = set(
            col.lower()
            for col in columns
        )

        parameters = []

        for col in columns:

            if (
                not col.lower().endswith(
                    "_result"
                )
            ):
                continue

            if col.lower() == "result":
                continue

            parameter = col[:-7]

            upper_col = (
                f"{parameter}_upperlimit"
            )

            lower_col = (
                f"{parameter}_lowerlimit"
            )

            if (
                upper_col.lower()
                not in column_set
            ):
                continue

            if (
                lower_col.lower()
                not in column_set
            ):
                continue

            parameters.append(
                {
                    "parameter": parameter,
                    "upper_col": upper_col,
                    "lower_col": lower_col,
                }
            )

        return parameters


    @staticmethod
    def get_daily_cpk_batch(
        table_name: str,
        parameters: list[dict],
        start_date: str,
        end_date: str,
        line: str = "All",
    ) -> dict[str, list[tuple]]:
        """
        Tính CPK theo từng ngày (production_date) cho TOÀN BỘ parameter
        chỉ trong 1 lần quét bảng duy nhất.
        """
        if not parameters:
            return {}

        line_filter = ""
        if line and line.strip().lower() != "all":
            safe_line = line.strip().replace("'", "''")
            line_filter = f"AND LOWER(line) = LOWER('{safe_line}')"

        safe_start = start_date.strip().replace("'", "''")
        safe_end = end_date.strip().replace("'", "''")

        cpk_exprs = []
        for idx, p_info in enumerate(parameters):
            p = p_info["parameter"]
            u = p_info["upper_col"]
            l = p_info["lower_col"]

            val_expr = f'TRY_CAST("{p}" AS DOUBLE)'
            usl_expr = f'AVG(TRY_CAST("{u}" AS DOUBLE))'
            lsl_expr = f'AVG(TRY_CAST("{l}" AS DOUBLE))'
            avg_expr = f"AVG({val_expr})"
            sigma_expr = f"NULLIF(3 * STDDEV_SAMP({val_expr}), 0)"

            cpk_exprs.append(
                f"""
                LEAST(
                    ({usl_expr} - {avg_expr}) / {sigma_expr},
                    ({avg_expr} - {lsl_expr}) / {sigma_expr}
                ) AS p_{idx}
                """
            )

        query = f"""
            SELECT
                production_date AS period,
                {", ".join(cpk_exprs)}
            FROM {table_name}
            WHERE
                production_date BETWEEN DATE('{safe_start}')
                AND DATE('{safe_end}')
                {line_filter}
            GROUP BY production_date
            ORDER BY production_date
        """

        with conn.cursor() as cursor:
            rows = cursor.execute(query).fetchall()

        result: dict[str, list[tuple]] = {
            p_info["parameter"]: [] for p_info in parameters
        }

        for row in rows:
            period = row[0]
            for idx, p_info in enumerate(parameters):
                cpk_val = row[idx + 1]
                if cpk_val is not None:
                    result[p_info["parameter"]].append((period, cpk_val))

        return result
