from pathlib import Path
from datetime import date
import threading
import uuid
import duckdb


# =====================================================
# PATH CONFIGURATION
# =====================================================

BACKEND_DIR = Path(__file__).resolve().parents[3]
AVI_DATA_DIR = BACKEND_DIR / "data" / "data_storage" / "avi"
LOT_PARQUET = AVI_DATA_DIR / "avi_lot_data.parquet"
INDEX_PARQUET = AVI_DATA_DIR / "avi_file_index.parquet"


# =====================================================
# PARQUET COLUMNS & SCHEMA
# =====================================================

LOT_COLUMNS = [
    "file_name",
    "folder_type",
    "pass_name",
    "lot_number",
    "lot_quantity",
    "machine_id",
    "jobspec",
    "handler_pkg",
    "output_type",
    "rescan_cycle",
    "lot_time",
    "run_time",
    "start_datetime",
    "end_datetime",
    "total_reject_units",
    "total_good_units",
    "total_units",
    "machine_yield",
    "reject_summary_json",
    "reject_breakdown_json",
    "pass_reject_units",
    "pass_total_units",
    "pass_yield",
    "file_path",
    "file_modified_time",
]

LOT_SCHEMA = """
    file_name VARCHAR,
    folder_type VARCHAR,
    pass_name VARCHAR,
    lot_number VARCHAR,
    lot_quantity INTEGER,
    machine_id VARCHAR,
    jobspec VARCHAR,
    handler_pkg VARCHAR,
    output_type VARCHAR,
    rescan_cycle INTEGER,
    lot_time DOUBLE,
    run_time DOUBLE,
    start_datetime TIMESTAMP,
    end_datetime TIMESTAMP,
    total_reject_units INTEGER,
    total_good_units INTEGER,
    total_units INTEGER,
    machine_yield DOUBLE,
    reject_summary_json VARCHAR,
    reject_breakdown_json VARCHAR,
    pass_reject_units INTEGER,
    pass_total_units INTEGER,
    pass_yield DOUBLE,
    file_path VARCHAR,
    file_modified_time TIMESTAMP
"""

INDEX_SCHEMA = """
    machine_id VARCHAR,
    folder_type VARCHAR,
    file_name VARCHAR,
    file_path VARCHAR,
    file_size BIGINT,
    file_modified_timestamp DOUBLE
"""


# =====================================================
# REPOSITORY
# =====================================================

class FPYAVIRepository:

    _write_lock = threading.RLock()

    @staticmethod
    def _sql_path(path):
        return str(path).replace("\\", "/").replace("'", "''")

    @staticmethod
    def _write_parquet(db, table_name, target_path):
        temp_path = target_path.with_name(
            f"{target_path.stem}.{uuid.uuid4().hex}.tmp.parquet"
        )
        temp_sql_path = FPYAVIRepository._sql_path(temp_path)
        try:
            db.execute(f"COPY {table_name} TO '{temp_sql_path}' (FORMAT PARQUET)")
            temp_path.replace(target_path)
        finally:
            if temp_path.exists():
                temp_path.unlink()

    @staticmethod
    def initialize_storage():
        with FPYAVIRepository._write_lock:
            AVI_DATA_DIR.mkdir(parents=True, exist_ok=True)
            with duckdb.connect() as db:
                if not LOT_PARQUET.exists():
                    db.execute(f"CREATE TEMP TABLE empty_lots ({LOT_SCHEMA})")
                    FPYAVIRepository._write_parquet(db, "empty_lots", LOT_PARQUET)

                if not INDEX_PARQUET.exists():
                    db.execute(f"CREATE TEMP TABLE empty_index ({INDEX_SCHEMA})")
                    FPYAVIRepository._write_parquet(db, "empty_index", INDEX_PARQUET)

    @staticmethod
    def load_file_index():
        FPYAVIRepository.initialize_storage()
        with duckdb.connect() as db:
            rows = db.execute(
                """
                SELECT
                    machine_id,
                    folder_type,
                    file_name,
                    file_size,
                    file_modified_timestamp
                FROM read_parquet(?)
                """,
                [str(INDEX_PARQUET)],
            ).fetchall()

        return {
            (row[0], row[1], row[2]): {
                "file_size": row[3],
                "file_modified_timestamp": row[4],
            }
            for row in rows
        }

    @staticmethod
    def save_file_index(records: list):
        if not records:
            return

        FPYAVIRepository.initialize_storage()
        with FPYAVIRepository._write_lock:
            with duckdb.connect() as db:
                db.execute(f"CREATE TEMP TABLE index_data ({INDEX_SCHEMA})")
                db.execute(
                    "INSERT INTO index_data SELECT * FROM read_parquet(?)",
                    [str(INDEX_PARQUET)],
                )

                keys = {
                    (r["machine_id"], r["folder_type"], r["file_name"])
                    for r in records
                }
                db.executemany(
                    """
                    DELETE FROM index_data
                    WHERE machine_id = ?
                      AND folder_type = ?
                      AND file_name = ?
                    """,
                    list(keys),
                )

                values = [
                    (
                        r["machine_id"],
                        r["folder_type"],
                        r["file_name"],
                        r["file_path"],
                        r["file_size"],
                        r["file_modified_timestamp"],
                    )
                    for r in records
                ]
                db.executemany("INSERT INTO index_data VALUES (?, ?, ?, ?, ?, ?)", values)
                FPYAVIRepository._write_parquet(db, "index_data", INDEX_PARQUET)

    @staticmethod
    def save_lot_data(records: list):
        if not records:
            return

        FPYAVIRepository.initialize_storage()
        with FPYAVIRepository._write_lock:
            with duckdb.connect() as db:
                db.execute(f"CREATE TEMP TABLE lot_data ({LOT_SCHEMA})")
                db.execute(
                    "INSERT INTO lot_data SELECT * FROM read_parquet(?)",
                    [str(LOT_PARQUET)],
                )

                file_paths = {r["file_path"] for r in records}
                db.executemany(
                    "DELETE FROM lot_data WHERE file_path = ?",
                    [(fp,) for fp in file_paths],
                )

                values = [
                    tuple(r.get(col) for col in LOT_COLUMNS)
                    for r in records
                ]
                placeholders = ", ".join(["?"] * len(LOT_COLUMNS))
                db.executemany(f"INSERT INTO lot_data VALUES ({placeholders})", values)
                FPYAVIRepository._write_parquet(db, "lot_data", LOT_PARQUET)

    @staticmethod
    def _query(sql, params=None):
        FPYAVIRepository.initialize_storage()
        parquet_path = FPYAVIRepository._sql_path(LOT_PARQUET)
        with duckdb.connect() as db:
            db.execute(
                f"""
                CREATE TEMP VIEW avi_lot_cache AS
                SELECT * FROM read_parquet('{parquet_path}')
                """
            )
            return db.execute(sql, params or []).fetchall()

    @staticmethod
    def resolve_date_range(start_date=None, end_date=None):
        today = date.today()
        if start_date is None and end_date is None:
            today_str = today.isoformat()
            return today_str, today_str

        if start_date is None:
            start_date = end_date
        if end_date is None:
            end_date = start_date

        try:
            start = date.fromisoformat(str(start_date))
            end = date.fromisoformat(str(end_date))
        except (ValueError, TypeError):
            raise ValueError("Invalid date format. Expected YYYY-MM-DD")

        if start > end:
            raise ValueError("start_date must be <= end_date")

        return start.isoformat(), end.isoformat()

    @staticmethod
    def _build_filters(
        start_date=None,
        end_date=None,
        machine_id=None,
        folder_type=None,
        use_default=True,
    ):
        conditions = []
        params = []

        if use_default or start_date is not None or end_date is not None:
            resolved_start, resolved_end = FPYAVIRepository.resolve_date_range(
                start_date=start_date,
                end_date=end_date,
            )
            conditions.append("start_datetime >= CAST(? AS DATE)")
            params.append(resolved_start)
            conditions.append("start_datetime < CAST(? AS DATE) + INTERVAL 1 DAY")
            params.append(resolved_end)

        if machine_id and machine_id.strip().lower() != "all":
            conditions.append("machine_id = ?")
            params.append(machine_id.strip())

        if folder_type and folder_type.strip().lower() != "all":
            conditions.append("folder_type = ?")
            params.append(folder_type.strip())

        where_sql = "WHERE " + " AND ".join(conditions) if conditions else ""
        return where_sql, params

    @staticmethod
    def _unique_lot_cte():
        return """
            WITH unique_lots AS (
                SELECT *
                FROM avi_lot_cache
                QUALIFY ROW_NUMBER() OVER (
                    PARTITION BY file_path
                    ORDER BY
                        CASE
                            WHEN LOWER(pass_name) = 'first pass' THEN 0
                            WHEN LOWER(pass_name) LIKE 'rescan%' THEN 1
                            ELSE 2
                        END,
                        pass_name
                ) = 1
            )
        """

    @staticmethod
    def get_dashboard_summary(
        start_date=None,
        end_date=None,
        machine_id=None,
        folder_type=None,
    ):
        where_sql, params = FPYAVIRepository._build_filters(
            start_date=start_date,
            end_date=end_date,
            machine_id=machine_id,
            folder_type=folder_type,
        )
        sql = (
            FPYAVIRepository._unique_lot_cte()
            + f"""
            SELECT
                COUNT(DISTINCT lot_number) AS total_lots,
                COUNT(DISTINCT machine_id) AS total_machines,
                COALESCE(SUM(total_units), 0) AS total_units,
                COALESCE(SUM(total_reject_units), 0) AS total_reject_units,
                COALESCE(ROUND(AVG(machine_yield), 2), 0) AS avg_yield
            FROM unique_lots
            {where_sql}
            """
        )
        rows = FPYAVIRepository._query(sql, params)
        return rows[0]

    @staticmethod
    def get_machine_summary(
        start_date=None,
        end_date=None,
        machine_id=None,
        folder_type=None,
    ):
        where_sql, params = FPYAVIRepository._build_filters(
            start_date=start_date,
            end_date=end_date,
            machine_id=machine_id,
            folder_type=folder_type,
        )
        sql = (
            FPYAVIRepository._unique_lot_cte()
            + f"""
            SELECT
                machine_id,
                folder_type,
                COUNT(DISTINCT lot_number) AS lot_count,
                COALESCE(SUM(total_units), 0) AS total_units,
                COALESCE(SUM(total_reject_units), 0) AS reject_units,
                COALESCE(ROUND(AVG(machine_yield), 2), 0) AS avg_yield
            FROM unique_lots
            {where_sql}
            GROUP BY machine_id, folder_type
            ORDER BY machine_id, folder_type
            """
        )
        return FPYAVIRepository._query(sql, params)

    @staticmethod
    def get_lot_list(
        machine_id=None,
        folder_type=None,
        start_date=None,
        end_date=None,
        limit=100,
        offset=0,
    ):
        where_sql, params = FPYAVIRepository._build_filters(
            start_date=start_date,
            end_date=end_date,
            machine_id=machine_id,
            folder_type=folder_type,
        )
        sql = (
            FPYAVIRepository._unique_lot_cte()
            + f"""
            SELECT
                lot_number,
                machine_id,
                folder_type,
                jobspec,
                start_datetime,
                end_datetime,
                lot_quantity,
                total_units,
                total_reject_units,
                machine_yield
            FROM unique_lots
            {where_sql}
            ORDER BY start_datetime DESC, file_path
            LIMIT ?
            OFFSET ?
            """
        )
        limit = max(1, min(int(limit), 10000))
        offset = max(0, int(offset))
        params.extend([limit, offset])
        return FPYAVIRepository._query(sql, params)

    @staticmethod
    def get_lot_detail(
        lot_number: str,
        machine_id=None,
        folder_type=None,
    ):
        sql = """
            SELECT *
            FROM avi_lot_cache
            WHERE lot_number = ?
        """
        params = [lot_number]

        if machine_id and machine_id.strip().lower() != "all":
            sql += " AND machine_id = ?"
            params.append(machine_id.strip())

        if folder_type and folder_type.strip().lower() != "all":
            sql += " AND folder_type = ?"
            params.append(folder_type.strip())

        sql += """
            ORDER BY
                folder_type,
                CASE
                    WHEN LOWER(pass_name) = 'first pass' THEN 0
                    WHEN LOWER(pass_name) LIKE 'rescan%' THEN 1
                    ELSE 2
                END,
                TRY_CAST(REGEXP_EXTRACT(pass_name, '[0-9]+') AS INTEGER),
                file_path
        """
        return FPYAVIRepository._query(sql, params)

    @staticmethod
    def get_latest_lots(
        limit=100,
        start_date=None,
        end_date=None,
        machine_id=None,
        folder_type=None,
    ):
        where_sql, params = FPYAVIRepository._build_filters(
            start_date=start_date,
            end_date=end_date,
            machine_id=machine_id,
            folder_type=folder_type,
        )
        sql = (
            FPYAVIRepository._unique_lot_cte()
            + f"""
            SELECT
                lot_number,
                machine_id,
                folder_type,
                start_datetime,
                total_units,
                total_reject_units,
                machine_yield
            FROM unique_lots
            {where_sql}
            ORDER BY start_datetime DESC, file_path
            LIMIT ?
            """
        )
        limit = max(1, min(int(limit), 10000))
        params.append(limit)
        return FPYAVIRepository._query(sql, params)

    @staticmethod
    def get_total_records(
        start_date=None,
        end_date=None,
        machine_id=None,
        folder_type=None,
    ):
        where_sql, params = FPYAVIRepository._build_filters(
            start_date=start_date,
            end_date=end_date,
            machine_id=machine_id,
            folder_type=folder_type,
        )
        sql = f"SELECT COUNT(*) FROM avi_lot_cache {where_sql}"
        rows = FPYAVIRepository._query(sql, params)
        return rows[0][0]

    @staticmethod
    def get_lot_columns():
        return LOT_COLUMNS.copy()
