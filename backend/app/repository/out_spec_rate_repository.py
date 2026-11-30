# app/repository/out_spec_rate_repository.py

from app.database.connection import conn


class OutSpecRateRepository:

    @staticmethod
    def get_total_strip(table_name: str, where_clause: str) -> int:
        query = f"""
            SELECT COUNT(DISTINCT Panel_SN) AS total_strip
            FROM {table_name}
            {where_clause}
        """
<<<<<<< HEAD
<<<<<<< HEAD
        row = conn.cursor().execute(query).fetchone()
        return int(row[0] or 0)
=======
        with conn.cursor() as cursor:
            row = cursor.execute(query).fetchone()
            return int(row[0] or 0)
>>>>>>> c2497e521bddd95d03b60b8bbd7736c90e83830e
=======
        with conn.cursor() as cursor:
            row = cursor.execute(query).fetchone()
            return int(row[0] or 0)
>>>>>>> c2497e521bddd95d03b60b8bbd7736c90e83830e

    @staticmethod
    def get_fail_rows(fail_table: str, where_clause: str, x_field: str):
        query = f"""
            SELECT Panel_SN, machine_name, line, station, {x_field} AS period, *
            FROM {fail_table}
            {where_clause}
        """
<<<<<<< HEAD
<<<<<<< HEAD
        return conn.cursor().execute(query).df()

    @staticmethod
    def get_result_columns(fail_table: str) -> list[str]:
        rel = conn.cursor().execute(
            f"SELECT * FROM {fail_table} LIMIT 1"
        )
        cols = [col[0] for col in rel.description]
        return [
            col
            for col in cols
            if col.lower() != "result"
            and col.lower().endswith("_result")
        ]
=======
=======
>>>>>>> c2497e521bddd95d03b60b8bbd7736c90e83830e
        with conn.cursor() as cursor:
            return cursor.execute(query).df()

    @staticmethod
    def get_result_columns(fail_table: str) -> list[str]:
        """Lấy tất cả cột *_result ngoại trừ Result."""
        with conn.cursor() as cursor:
            rel = cursor.execute(f"SELECT * FROM {fail_table} LIMIT 1")
            cols = [col[0] for col in rel.description]
            return [col for col in cols if col.lower() != "result" and col.lower().endswith("_result")]
<<<<<<< HEAD
>>>>>>> c2497e521bddd95d03b60b8bbd7736c90e83830e
=======
>>>>>>> c2497e521bddd95d03b60b8bbd7736c90e83830e

    @staticmethod
    def get_period_line_total_strip(
        table_name: str,
        where_clause: str,
        x_field: str
    ):
        query = f"""
            SELECT {x_field} AS period,
                   line,
                   COUNT(DISTINCT Panel_SN) AS total_strip
            FROM {table_name}
            {where_clause}
            GROUP BY period, line
        """
<<<<<<< HEAD
<<<<<<< HEAD
        return conn.cursor().execute(query).fetchall()
=======
        with conn.cursor() as cursor:
            return cursor.execute(query).fetchall()
>>>>>>> c2497e521bddd95d03b60b8bbd7736c90e83830e
=======
        with conn.cursor() as cursor:
            return cursor.execute(query).fetchall()
>>>>>>> c2497e521bddd95d03b60b8bbd7736c90e83830e

    @staticmethod
    def get_period_machine_total_strip(
        table_name: str,
        where_clause: str,
        x_field: str
    ):
        query = f"""
            SELECT {x_field} AS period,
                   machine_name,
                   COUNT(DISTINCT Panel_SN) AS total_strip
            FROM {table_name}
            {where_clause}
            GROUP BY period, machine_name
        """
<<<<<<< HEAD
<<<<<<< HEAD
        return conn.cursor().execute(query).fetchall()
=======
        with conn.cursor() as cursor:
            return cursor.execute(query).fetchall()
>>>>>>> c2497e521bddd95d03b60b8bbd7736c90e83830e
=======
        with conn.cursor() as cursor:
            return cursor.execute(query).fetchall()
>>>>>>> c2497e521bddd95d03b60b8bbd7736c90e83830e
