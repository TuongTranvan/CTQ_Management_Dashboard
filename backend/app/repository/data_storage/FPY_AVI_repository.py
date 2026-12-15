from pathlib import Path
from datetime import date
import threading
import uuid

import duckdb


# =====================================================
# PATH CONFIGURATION
# =====================================================

BACKEND_DIR = Path(__file__).resolve().parents[3]

AVI_DATA_DIR = (
    BACKEND_DIR
    / "data"
    / "data_storage"
    / "avi"
)

LOT_PARQUET = AVI_DATA_DIR / "avi_lot_data.parquet"

INDEX_PARQUET = AVI_DATA_DIR / "avi_file_index.parquet"


# =====================================================
# PARQUET COLUMNS
# =====================================================

LOT_COLUMNS = [
    "file_name",
    "pass_name",
    "lot_number",
    "machine_id",
    "jobspec",
    "handler_pkg",
    "rescan_cycle",
    "lot_time",
    "run_time",
    "start_datetime",
    "end_datetime",
    "total_reject_units",
    "total_good_units",
    "total_units",
    "machine_yield",
    "pass_reject_units",
    "pass_total_units",
    "pass_yield",
    "file_path",
    "file_modified_time",
]


# =====================================================
# PARQUET SCHEMA
# =====================================================

LOT_SCHEMA = """
    file_name VARCHAR,
    pass_name VARCHAR,
    lot_number VARCHAR,
    machine_id VARCHAR,
    jobspec VARCHAR,
    handler_pkg VARCHAR,
    rescan_cycle INTEGER,
    lot_time DOUBLE,
    run_time DOUBLE,
    start_datetime TIMESTAMP,
    end_datetime TIMESTAMP,
    total_reject_units INTEGER,
    total_good_units INTEGER,
    total_units INTEGER,
    machine_yield DOUBLE,
    pass_reject_units INTEGER,
    pass_total_units INTEGER,
    pass_yield DOUBLE,
    file_path VARCHAR,
    file_modified_time TIMESTAMP
"""


INDEX_SCHEMA = """
    machine_id VARCHAR,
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

    # =================================================
    # SQL PATH HELPER
    # =================================================

    @staticmethod
    def _sql_path(path):
        """
        Escape đường dẫn dùng trong SQL.
        """

        return str(path).replace("\\", "/").replace("'", "''")

    # =================================================
    # SAFE PARQUET WRITE
    # =================================================

    @staticmethod
    def _write_parquet(
        db,
        table_name,
        target_path
    ):
        """
        Ghi dữ liệu vào file tạm trước.

        Chỉ thay thế Parquet chính sau khi
        DuckDB ghi file tạm thành công.
        """

        temp_path = target_path.with_name(
            f"{target_path.stem}."
            f"{uuid.uuid4().hex}.tmp.parquet"
        )

        temp_sql_path = (
            FPYAVIRepository._sql_path(temp_path)
        )

        try:

            db.execute(
                f"""
                COPY {table_name}
                TO '{temp_sql_path}'
                (FORMAT PARQUET)
                """
            )

            temp_path.replace(target_path)

        finally:

            if temp_path.exists():
                temp_path.unlink()

    # =================================================
    # INITIALIZE STORAGE
    # =================================================

    @staticmethod
    def initialize_storage():
        """
        Khởi tạo thư mục và Parquet nếu chưa tồn tại.

        Không ghi đè dữ liệu Parquet hiện có.
        """

        with FPYAVIRepository._write_lock:

            AVI_DATA_DIR.mkdir(
                parents=True,
                exist_ok=True
            )

            with duckdb.connect() as db:

                # =====================================
                # LOT DATA
                # =====================================

                if not LOT_PARQUET.exists():

                    db.execute(
                        f"""
                        CREATE TEMP TABLE empty_lots (
                            {LOT_SCHEMA}
                        )
                        """
                    )

                    FPYAVIRepository._write_parquet(
                        db,
                        "empty_lots",
                        LOT_PARQUET
                    )

                # =====================================
                # FILE INDEX
                # =====================================

                if not INDEX_PARQUET.exists():

                    db.execute(
                        f"""
                        CREATE TEMP TABLE empty_index (
                            {INDEX_SCHEMA}
                        )
                        """
                    )

                    FPYAVIRepository._write_parquet(
                        db,
                        "empty_index",
                        INDEX_PARQUET
                    )

    # =================================================
    # LOAD FILE INDEX
    # =================================================

    @staticmethod
    def load_file_index():
        """
        Đọc danh sách file đã đồng bộ.

        Key:
            machine_id + file_name

        Value:
            file_size
            file_modified_timestamp
        """

        FPYAVIRepository.initialize_storage()

        with duckdb.connect() as db:

            rows = db.execute(
                """
                SELECT
                    machine_id,
                    file_name,
                    file_size,
                    file_modified_timestamp
                FROM read_parquet(?)
                """,
                [str(INDEX_PARQUET)]
            ).fetchall()

        return {
            (row[0], row[1]): {
                "file_size": row[2],
                "file_modified_timestamp": row[3]
            }
            for row in rows
        }

    # =================================================
    # SAVE FILE INDEX
    # =================================================

    @staticmethod
    def save_file_index(records: list):
        """
        Cập nhật index của các file đã xử lý.

        File đã tồn tại trong index sẽ được
        cập nhật metadata.

        File mới sẽ được thêm vào.
        """

        if not records:
            return

        FPYAVIRepository.initialize_storage()

        with FPYAVIRepository._write_lock:

            with duckdb.connect() as db:

                db.execute(
                    f"""
                    CREATE TEMP TABLE index_data (
                        {INDEX_SCHEMA}
                    )
                    """
                )

                db.execute(
                    """
                    INSERT INTO index_data
                    SELECT *
                    FROM read_parquet(?)
                    """,
                    [str(INDEX_PARQUET)]
                )

                # =====================================
                # REMOVE OLD INDEX RECORDS
                # =====================================

                keys = {
                    (
                        record["machine_id"],
                        record["file_name"]
                    )
                    for record in records
                }

                db.executemany(
                    """
                    DELETE FROM index_data
                    WHERE machine_id = ?
                      AND file_name = ?
                    """,
                    list(keys)
                )

                # =====================================
                # INSERT UPDATED RECORDS
                # =====================================

                values = [
                    (
                        record["machine_id"],
                        record["file_name"],
                        record["file_path"],
                        record["file_size"],
                        record["file_modified_timestamp"]
                    )
                    for record in records
                ]

                db.executemany(
                    """
                    INSERT INTO index_data
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    values
                )

                # =====================================
                # SAVE PARQUET
                # =====================================

                FPYAVIRepository._write_parquet(
                    db,
                    "index_data",
                    INDEX_PARQUET
                )

    # =================================================
    # SAVE LOT DATA
    # =================================================

    @staticmethod
    def save_lot_data(records: list):
        """
        Lưu dữ liệu Lot đã parse.

        Một file .lot có thể có nhiều record:

            First Pass
            Rescan 1
            Rescan 2

        Khi file thay đổi, thay thế toàn bộ
        record thuộc file_path đó.
        """

        if not records:
            return

        FPYAVIRepository.initialize_storage()

        with FPYAVIRepository._write_lock:

            with duckdb.connect() as db:

                db.execute(
                    f"""
                    CREATE TEMP TABLE lot_data (
                        {LOT_SCHEMA}
                    )
                    """
                )

                # =====================================
                # LOAD EXISTING DATA
                # =====================================

                db.execute(
                    """
                    INSERT INTO lot_data
                    SELECT *
                    FROM read_parquet(?)
                    """,
                    [str(LOT_PARQUET)]
                )

                # =====================================
                # REMOVE OLD FILE RECORDS
                # =====================================

                file_paths = {
                    record["file_path"]
                    for record in records
                }

                db.executemany(
                    """
                    DELETE FROM lot_data
                    WHERE file_path = ?
                    """,
                    [
                        (file_path,)
                        for file_path in file_paths
                    ]
                )

                # =====================================
                # INSERT NEW RECORDS
                # =====================================

                values = [
                    tuple(
                        record.get(column)
                        for column in LOT_COLUMNS
                    )
                    for record in records
                ]

                placeholders = ", ".join(
                    ["?"] * len(LOT_COLUMNS)
                )

                db.executemany(
                    f"""
                    INSERT INTO lot_data
                    VALUES ({placeholders})
                    """,
                    values
                )

                # =====================================
                # SAVE PARQUET
                # =====================================

                FPYAVIRepository._write_parquet(
                    db,
                    "lot_data",
                    LOT_PARQUET
                )

    # =================================================
    # QUERY HELPER
    # =================================================

    @staticmethod
    def _query(sql, params=None):
        """
        Truy vấn dữ liệu Parquet bằng DuckDB.

        Không truy cập Share Folder.
        """

        FPYAVIRepository.initialize_storage()

        parquet_path = (
            FPYAVIRepository._sql_path(LOT_PARQUET)
        )

        with duckdb.connect() as db:

            db.execute(
                f"""
                CREATE TEMP VIEW avi_lot_cache AS

                SELECT *
                FROM read_parquet('{parquet_path}')
                """
            )

            return db.execute(
                sql,
                params or []
            ).fetchall()

    # =================================================
    # DATE RANGE
    # =================================================

    @staticmethod
    def resolve_date_range(
        start_date=None,
        end_date=None
    ):
        """
        Default:
            Today

        Supported:
            Single Date
            Date Range
            Weekly
            Monthly

        Service chịu trách nhiệm chuyển
        Weekly / Monthly thành khoảng ngày.
        """

        today = date.today()

        # =====================================
        # DEFAULT: TODAY
        # =====================================

        if start_date is None and end_date is None:

            today_str = today.isoformat()

            return today_str, today_str

        # =====================================
        # SINGLE DATE
        # =====================================

        if start_date is None:
            start_date = end_date

        if end_date is None:
            end_date = start_date

        # =====================================
        # VALIDATE DATE
        # =====================================

        try:

            start = date.fromisoformat(
                str(start_date)
            )

            end = date.fromisoformat(
                str(end_date)
            )

        except (ValueError, TypeError):

            raise ValueError(
                "Invalid date format. Expected YYYY-MM-DD"
            )

        if start > end:

            raise ValueError(
                "start_date must be <= end_date"
            )

        return (
            start.isoformat(),
            end.isoformat()
        )

    # =================================================
    # FILTER BUILDER
    # =================================================

    @staticmethod
    def _build_filters(
        start_date=None,
        end_date=None,
        machine_id=None,
        use_default=True
    ):
        """
        Xây dựng SQL WHERE.

        Default:
            Today

        Optional:
            Date Range
            Machine
        """

        conditions = []
        params = []

        # =====================================
        # DATE FILTER
        # =====================================

        if (
            use_default
            or start_date is not None
            or end_date is not None
        ):

            resolved_start, resolved_end = (
                FPYAVIRepository.resolve_date_range(
                    start_date=start_date,
                    end_date=end_date
                )
            )

            conditions.append(
                "start_datetime >= CAST(? AS DATE)"
            )

            params.append(resolved_start)

            conditions.append(
                """
                start_datetime <
                CAST(? AS DATE) + INTERVAL 1 DAY
                """
            )

            params.append(resolved_end)

        # =====================================
        # MACHINE FILTER
        # =====================================

        if (
            machine_id
            and machine_id.strip().lower() != "all"
        ):

            conditions.append(
                "machine_id = ?"
            )

            params.append(machine_id.strip())

        # =====================================
        # BUILD WHERE
        # =====================================

        if conditions:

            where_sql = (
                "WHERE "
                + " AND ".join(conditions)
            )

        else:

            where_sql = ""

        return where_sql, params

    # =================================================
    # UNIQUE LOT CTE
    # =================================================

    @staticmethod
    def _unique_lot_cte():
        """
        Mỗi file_path chỉ lấy một record đại diện.

        Tránh cộng trùng Total Units và Reject Units
        khi file có nhiều Pass.
        """

        return """
            WITH unique_lots AS (

                SELECT *
                FROM avi_lot_cache

                QUALIFY ROW_NUMBER() OVER (

                    PARTITION BY file_path

                    ORDER BY

                        CASE
                            WHEN LOWER(pass_name) = 'first pass'
                            THEN 0

                            WHEN LOWER(pass_name) LIKE 'rescan%'
                            THEN 1

                            ELSE 2
                        END,

                        pass_name

                ) = 1

            )
        """

    # =================================================
    # DASHBOARD SUMMARY
    # =================================================

    @staticmethod
    def get_dashboard_summary(
        start_date=None,
        end_date=None,
        machine_id=None
    ):

        where_sql, params = (
            FPYAVIRepository._build_filters(
                start_date=start_date,
                end_date=end_date,
                machine_id=machine_id
            )
        )

        sql = (
            FPYAVIRepository._unique_lot_cte()
            + f"""
            SELECT

                COUNT(DISTINCT lot_number)
                    AS total_lots,

                COUNT(DISTINCT machine_id)
                    AS total_machines,

                COALESCE(SUM(total_units), 0)
                    AS total_units,

                COALESCE(SUM(total_reject_units), 0)
                    AS total_reject_units,

                COALESCE(
                    ROUND(AVG(machine_yield), 2),
                    0
                ) AS avg_yield

            FROM unique_lots

            {where_sql}
            """
        )

        rows = FPYAVIRepository._query(
            sql,
            params
        )

        return rows[0]

    # =================================================
    # MACHINE SUMMARY
    # =================================================

    @staticmethod
    def get_machine_summary(
        start_date=None,
        end_date=None,
        machine_id=None
    ):

        where_sql, params = (
            FPYAVIRepository._build_filters(
                start_date=start_date,
                end_date=end_date,
                machine_id=machine_id
            )
        )

        sql = (
            FPYAVIRepository._unique_lot_cte()
            + f"""
            SELECT

                machine_id,

                COUNT(DISTINCT lot_number)
                    AS lot_count,

                COALESCE(SUM(total_units), 0)
                    AS total_units,

                COALESCE(SUM(total_reject_units), 0)
                    AS reject_units,

                COALESCE(
                    ROUND(AVG(machine_yield), 2),
                    0
                ) AS avg_yield

            FROM unique_lots

            {where_sql}

            GROUP BY machine_id

            ORDER BY machine_id
            """
        )

        return FPYAVIRepository._query(
            sql,
            params
        )

    # =================================================
    # LOT LIST
    # =================================================

    @staticmethod
    def get_lot_list(
        machine_id=None,
        start_date=None,
        end_date=None,
        limit=100,
        offset=0
    ):

        where_sql, params = (
            FPYAVIRepository._build_filters(
                start_date=start_date,
                end_date=end_date,
                machine_id=machine_id
            )
        )

        sql = (
            FPYAVIRepository._unique_lot_cte()
            + f"""
            SELECT

                lot_number,
                machine_id,
                jobspec,
                start_datetime,
                end_datetime,
                total_units,
                total_reject_units,
                machine_yield

            FROM unique_lots

            {where_sql}

            ORDER BY
                start_datetime DESC,
                file_path

            LIMIT ?
            OFFSET ?
            """
        )

        limit = max(
            1,
            min(int(limit), 1000)
        )

        offset = max(
            0,
            int(offset)
        )

        params.extend([
            limit,
            offset
        ])

        return FPYAVIRepository._query(
            sql,
            params
        )

    # =================================================
    # LOT DETAIL
    # =================================================

    @staticmethod
    def get_lot_detail(
        lot_number: str,
        machine_id=None
    ):
        """
        Trả toàn bộ Pass của Lot.

        Không mặc định lọc ngày vì người dùng
        có thể xem chi tiết Lot cũ.
        """

        sql = """
            SELECT *
            FROM avi_lot_cache

            WHERE lot_number = ?
        """

        params = [lot_number]

        if (
            machine_id
            and machine_id.strip().lower() != "all"
        ):

            sql += """
                AND machine_id = ?
            """

            params.append(machine_id.strip())

        sql += """
            ORDER BY

                CASE

                    WHEN LOWER(pass_name) = 'first pass'
                    THEN 0

                    WHEN LOWER(pass_name) LIKE 'rescan%'
                    THEN 1

                    ELSE 2

                END,

                TRY_CAST(
                    REGEXP_EXTRACT(
                        pass_name,
                        '[0-9]+'
                    ) AS INTEGER
                ),

                file_path
        """

        return FPYAVIRepository._query(
            sql,
            params
        )

    # =================================================
    # LATEST LOTS
    # =================================================

    @staticmethod
    def get_latest_lots(
        limit=100,
        start_date=None,
        end_date=None,
        machine_id=None
    ):

        where_sql, params = (
            FPYAVIRepository._build_filters(
                start_date=start_date,
                end_date=end_date,
                machine_id=machine_id
            )
        )

        sql = (
            FPYAVIRepository._unique_lot_cte()
            + f"""
            SELECT

                lot_number,
                machine_id,
                start_datetime,
                total_units,
                total_reject_units,
                machine_yield

            FROM unique_lots

            {where_sql}

            ORDER BY
                start_datetime DESC,
                file_path

            LIMIT ?
            """
        )

        limit = max(
            1,
            min(int(limit), 1000)
        )

        params.append(limit)

        return FPYAVIRepository._query(
            sql,
            params
        )

    # =================================================
    # TOTAL RECORDS
    # =================================================

    @staticmethod
    def get_total_records(
        start_date=None,
        end_date=None,
        machine_id=None
    ):

        where_sql, params = (
            FPYAVIRepository._build_filters(
                start_date=start_date,
                end_date=end_date,
                machine_id=machine_id
            )
        )

        sql = f"""
            SELECT COUNT(*)
            FROM avi_lot_cache

            {where_sql}
        """

        rows = FPYAVIRepository._query(
            sql,
            params
        )

        return rows[0][0]

    # =================================================
    # LOT COLUMNS
    # =================================================

    @staticmethod
    def get_lot_columns():
        """
        Trả về thứ tự cột trong Parquet.

        Sử dụng khi chuyển dữ liệu tuple
        thành dictionary trong Service.
        """

        return LOT_COLUMNS.copy()