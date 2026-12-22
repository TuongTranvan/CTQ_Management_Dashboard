# app/repository/out_spec_rate_repository.py

from app.database.connection import conn


class OutSpecRateRepository:

    @staticmethod
    def get_total_strip(table_name: str, where_clause: str) -> int:
        """Tổng strip của process. Mẫu số dùng để tính %."""
        query = f"""
            SELECT COUNT(DISTINCT Panel_SN) AS total_strip
            FROM {table_name}
            {where_clause}
        """
        with conn.cursor() as cursor:
            row = cursor.execute(query).fetchone()
            return int(row[0] or 0)

    @staticmethod
    def get_fail_rows(fail_table: str, where_clause: str, x_field: str):
        """Chỉ lấy 5 cột đã lọc sẵn has_fail = TRUE, không kéo hàng trăm cột về RAM."""
        query = f"""
            SELECT DISTINCT
                Panel_SN,
                machine_name,
                line,
                station,
                {x_field} AS period,
                'FAIL' AS dummy_result
            FROM {fail_table}
            {where_clause}
              AND has_fail = TRUE
        """
        with conn.cursor() as cursor:
            return cursor.execute(query).df()

    @staticmethod
    def get_result_columns(fail_table: str) -> list[str]:
        """Trả về cột dummy_result đã được lọc sẵn has_fail = TRUE trong DuckDB."""
        return ["dummy_result"]

    @staticmethod
    def get_period_line_total_strip(table_name: str, where_clause: str, x_field: str):
        """Tổng strip theo period + line."""
        query = f"""
            SELECT {x_field} AS period, line, COUNT(DISTINCT Panel_SN) AS total_strip
            FROM {table_name}
            {where_clause}
            GROUP BY period, line
        """
        with conn.cursor() as cursor:
            return cursor.execute(query).fetchall()

    @staticmethod
    def get_period_machine_total_strip(table_name: str, where_clause: str, x_field: str):
        """Tổng strip theo period + machine."""
        query = f"""
            SELECT {x_field} AS period, machine_name, COUNT(DISTINCT Panel_SN) AS total_strip
            FROM {table_name}
            {where_clause}
            GROUP BY period, machine_name
        """
        with conn.cursor() as cursor:
            return cursor.execute(query).fetchall()

