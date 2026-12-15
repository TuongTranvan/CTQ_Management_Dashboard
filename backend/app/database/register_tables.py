# app/database/register_tables.py
import os
from app.config.reflow_deflux_line_machine_config import MACHINE_MAPPING
from app.database.connection import conn


def _build_mapping_sql(process_type: str) -> tuple[str, str, str]:
    """Sinh cÃ¢u lá»‡nh CASE WHEN riÃªng cho tá»«ng process Ä‘á»ƒ giáº£m Ä‘á»™ dÃ i SQL."""
    name_cases = []
    line_cases = []
    station_cases = []

    for m_name, info in MACHINE_MAPPING.items():
        if info["type"].lower() != process_type.lower():
            continue

        serial = info["machine_id"]
        cond = (
            f"(Machine_ID = '{m_name}' OR Machine_ID = '{serial}' "
            f"OR get_file_serial(Source_File) = '{serial}')"
        )
        name_cases.append(f"WHEN {cond} THEN '{m_name}'")

        if info["type"] == "Reflow":
            line_cases.append(f"WHEN {cond} THEN '{info['line']}'")
            station_cases.append(f"WHEN {cond} THEN '{info['station']}'")
        else:
            for st_code, st_line in info["stations"].items():
                deflux_cond = (
                    f"{cond} AND LOWER(get_deflux_tag(Source_File)) = "
                    f"LOWER('{st_line}')"
                )
                line_cases.append(f"WHEN {deflux_cond} THEN '{st_line}'")
                station_cases.append(f"WHEN {deflux_cond} THEN '{st_code}'")

    name_sql = (
        f"CASE {' '.join(name_cases)} ELSE COALESCE(Machine_ID, 'Unknown') END"
        if name_cases
        else "COALESCE(Machine_ID, 'Unknown')"
    )
    line_sql = (
        f"CASE {' '.join(line_cases)} ELSE get_deflux_tag(Source_File) END"
        if line_cases
        else "get_deflux_tag(Source_File)"
    )
    station_sql = (
        f"CASE {' '.join(station_cases)} ELSE 'Unknown' END"
        if station_cases
        else "'Unknown'"
    )

    return name_sql, line_sql, station_sql


def init_duckdb_views():
    conn.execute("SET memory_limit = '1.5GB';")
    conn.execute("SET preserve_insertion_order = false;")
    conn.execute("SET threads = 2;")

    # 1. Macro bÃ³c tÃ¡ch thá»i gian 14 sá»‘ (YYYYMMDDHHMMSS) tá»« Source_File
    conn.execute(
        """
        CREATE OR REPLACE MACRO get_effective_time(fname, fallback_time) AS
            COALESCE(
                try_strptime(
                    regexp_extract(
                        CAST(fname AS VARCHAR),
                        '(?:^|_)(\\d{14})(?:_|\\.|$)',
                        1
                    ),
                    '%Y%m%d%H%M%S'
                ),
                try_cast(fallback_time AS TIMESTAMP)
            );
        """
    )

    # 2. Macro bÃ³c tÃ¡ch Serial (VD: 2025-1100019) tá»« Source_File
    conn.execute(
        """
        CREATE OR REPLACE MACRO get_file_serial(fname) AS
            regexp_extract(
                CAST(fname AS VARCHAR),
                '(?:^|_)(\\d{4}-\\d{5,10})(?:_|\\.|$)',
                1
            );
        """
    )

    # 3. Macro bÃ³c tÃ¡ch tag Deflux1/2/3 tá»« Source_File
    conn.execute(
        """
        CREATE OR REPLACE MACRO get_deflux_tag(fname) AS
            COALESCE(
                NULLIF(
                    regexp_extract(
                        CAST(fname AS VARCHAR),
                        '(?:^|_)(Deflux\\d+)(?:_|\\.|$)',
                        1
                    ),
                    ''
                ),
                'Unknown'
            );
        """
    )

    # 3.1. Macro láº¥y Lot No
    conn.execute(
        """
        CREATE OR REPLACE MACRO get_lot_no(fname) AS
            regexp_extract(
                CAST(fname AS VARCHAR),
                '^([0-9]+)',
                1
            );
        """
    )

    # 4. Sinh CASE WHEN tÃ¡ch biá»‡t cho Reflow vÃ  Deflux
    reflow_name, reflow_line, reflow_station = _build_mapping_sql("Reflow")
    deflux_name, deflux_line, deflux_station = _build_mapping_sql("Deflux")

    # HÃ m há»— trá»£ kiá»ƒm tra rebuild báº£ng váº­t liá»‡u hÃ³a
    def _need_rebuild_cpk(table_name: str, parquet_path: str) -> bool:
        """Chá»‰ táº¡o láº¡i báº£ng khi báº£ng chÆ°a tá»“n táº¡i hoáº·c file parquet cÃ³ dá»¯ liá»‡u má»›i."""
        if not os.path.exists(parquet_path):
            return False

        current_mtime = os.path.getmtime(parquet_path)
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS _cpk_table_metadata (
                table_name VARCHAR PRIMARY KEY,
                parquet_mtime DOUBLE
            );
            """
        )

        exists = conn.execute(
            "SELECT COUNT(*) FROM duckdb_tables() WHERE table_name = ?",
            [table_name],
        ).fetchone()[0]
        if not exists:
            return True

        row = conn.execute(
            "SELECT parquet_mtime FROM _cpk_table_metadata WHERE table_name = ?",
            [table_name],
        ).fetchone()
        return row is None or abs(row[0] - current_mtime) > 1e-3

    def _mark_cpk_built(table_name: str, parquet_path: str) -> None:
        conn.execute(
            """
            INSERT OR REPLACE INTO _cpk_table_metadata (table_name, parquet_mtime)
            VALUES (?, ?)
            """,
            [table_name, os.path.getmtime(parquet_path)],
        )

    # ======================
    # UPLOAD RATE and cards
    # ======================

    # 5. View Reflow cho card vÃ  upload rate
    conn.execute(
        f"""
        CREATE OR REPLACE VIEW reflow_ctq AS
        SELECT
            Panel_SN,
            get_lot_no(Source_File) AS lot_no,
            {reflow_name} AS machine_name,
            {reflow_line} AS line,
            {reflow_station} AS station,
            get_effective_time(Source_File, StartTime) AS eff_time,
            Source_Folder
        FROM read_parquet('data/reflow_ctq.parquet');
        """
    )

    # 6. View Deflux cho card vÃ  upload rate
    conn.execute(
        f"""
        CREATE OR REPLACE VIEW deflux_ctq AS
        SELECT
            Panel_SN,
            get_lot_no(Source_File) AS lot_no,
            {deflux_name} AS machine_name,
            {deflux_line} AS line,
            {deflux_station} AS station,
            get_effective_time(Source_File, START_TIME) AS eff_time,
            Source_Folder
        FROM read_parquet('data/deflux_ctq.parquet');
        """
    )

    # ======================
    # Spec rate upload success full (Materialized Table siÃªu nháº¹)
    # ======================

    # 7. Báº£ng váº­t liá»‡u hÃ³a reflow cho pháº§n out spec rate
    if _need_rebuild_cpk("reflow_ctq_fail_v2", "data/reflow_ctq.parquet"):
        conn.execute("DROP TABLE IF EXISTS reflow_ctq_fail;")
        conn.execute(
            f"""
            CREATE OR REPLACE TABLE reflow_ctq_fail AS
            SELECT
                Panel_SN,
                {reflow_name} AS machine_name,
                {reflow_line} AS line,
                {reflow_station} AS station,
                get_effective_time(Source_File, StartTime) AS eff_time,
                COALESCE(
                    list_bool_or(
                        list_transform(
                            list_value(* COLUMNS('(?i).*result$')),
                            lambda x : UPPER(CAST(x AS VARCHAR)) = 'FAIL'
                        )
                    ),
                    FALSE
                ) AS has_fail
            FROM read_parquet('data/reflow_ctq.parquet')
            WHERE
                Source_Folder LIKE '%CTQ_FAIL_SPEC%'
                OR Source_Folder LIKE '%CTQ_FAIL_COV_AND_SPEC%';
            """
        )
        _mark_cpk_built("reflow_ctq_fail_v2", "data/reflow_ctq.parquet")

    # 8. Báº£ng váº­t liá»‡u hÃ³a deflux cho pháº§n out spec rate
    if _need_rebuild_cpk("deflux_ctq_fail_v2", "data/deflux_ctq.parquet"):
        conn.execute("DROP TABLE IF EXISTS deflux_ctq_fail;")
        conn.execute(
            f"""
            CREATE OR REPLACE TABLE deflux_ctq_fail AS
            SELECT
                Panel_SN,
                {deflux_name} AS machine_name,
                {deflux_line} AS line,
                {deflux_station} AS station,
                get_effective_time(Source_File, START_TIME) AS eff_time,
                COALESCE(
                    list_bool_or(
                        list_transform(
                            list_value(* COLUMNS('(?i).*result$')),
                            lambda x : UPPER(CAST(x AS VARCHAR)) = 'FAIL'
                        )
                    ),
                    FALSE
                ) AS has_fail
            FROM read_parquet('data/deflux_ctq.parquet')
            WHERE
                Source_Folder LIKE '%CTQ_FAIL_SPEC%'
                OR Source_Folder LIKE '%CTQ_FAIL_COV_AND_SPEC%';
            """
        )
        _mark_cpk_built("deflux_ctq_fail_v2", "data/deflux_ctq.parquet")

    # ======================
    # Out of spec list (Materialized Table)
    # ======================

    # 9. Báº£ng váº­t liá»‡u hÃ³a cho Reflow Out Spec List
    if _need_rebuild_cpk("reflow_ctq_analysis", "data/reflow_ctq.parquet"):
        conn.execute(
            f"""
            CREATE OR REPLACE TABLE reflow_ctq_analysis AS
            SELECT
                *,
                {reflow_name} AS machine_name,
                {reflow_line} AS line,
                {reflow_station} AS station,
                get_effective_time(Source_File, StartTime) AS eff_time
            FROM read_parquet('data/reflow_ctq.parquet')
            WHERE
                Source_Folder LIKE '%CTQ_FAIL_SPEC%'
                OR Source_Folder LIKE '%CTQ_FAIL_COV%';
            """
        )
        _mark_cpk_built("reflow_ctq_analysis", "data/reflow_ctq.parquet")

        # 10. Báº£ng váº­t liá»‡u hÃ³a cho Deflux Out Spec List
    if _need_rebuild_cpk("deflux_ctq_analysis", "data/deflux_ctq.parquet"):
        conn.execute(
            f"""
            CREATE OR REPLACE TABLE deflux_ctq_analysis AS
            SELECT
                *,
                {deflux_name} AS machine_name,
                {deflux_line} AS line,
                {deflux_station} AS station,
                get_effective_time(Source_File, START_TIME) AS eff_time
            FROM read_parquet('data/deflux_ctq.parquet')
            WHERE
                Source_Folder LIKE '%CTQ_FAIL_SPEC%'
                OR Source_Folder LIKE '%CTQ_FAIL_COV%';
            """
        )
        _mark_cpk_built("deflux_ctq_analysis", "data/deflux_ctq.parquet")

    # ======================
    # CPK (Full production data)
    # ======================

    # 11. Báº£ng váº­t liá»‡u hÃ³a cho Reflow CPK
    if _need_rebuild_cpk("reflow_ctq_cpk_v2", "data/reflow_ctq.parquet"):
        conn.execute(
            f"""
            CREATE OR REPLACE TABLE reflow_ctq_cpk AS
            SELECT
                *,
                {reflow_name} AS machine_name,
                {reflow_line} AS line,
                {reflow_station} AS station,
                get_effective_time(Source_File, StartTime) AS eff_time,
                CAST(get_effective_time(Source_File, StartTime) AS DATE) AS production_date
            FROM read_parquet('data/reflow_ctq.parquet')
            WHERE
                Source_Folder NOT LIKE '%CTQ_FAIL_OUTTIME_NULL%'
                AND Source_Folder NOT LIKE '%ERROR%';
            """
        )
        _mark_cpk_built("reflow_ctq_cpk_v2", "data/reflow_ctq.parquet")

    # 12. Báº£ng váº­t liá»‡u hÃ³a cho Deflux CPK
    if _need_rebuild_cpk("deflux_ctq_cpk_v2", "data/deflux_ctq.parquet"):
        conn.execute(
            f"""
            CREATE OR REPLACE TABLE deflux_ctq_cpk AS
            SELECT
                *,
                {deflux_name} AS machine_name,
                {deflux_line} AS line,
                {deflux_station} AS station,
                get_effective_time(Source_File, START_TIME) AS eff_time,
                CAST(get_effective_time(Source_File, START_TIME) AS DATE) AS production_date
            FROM read_parquet('data/deflux_ctq.parquet')
            WHERE
                Source_Folder NOT LIKE '%CTQ_FAIL_OUTTIME_NULL%'
                AND Source_Folder NOT LIKE '%ERROR%';
            """
        )
        _mark_cpk_built("deflux_ctq_cpk_v2", "data/deflux_ctq.parquet")

    conn.execute("SET threads = 2;")




