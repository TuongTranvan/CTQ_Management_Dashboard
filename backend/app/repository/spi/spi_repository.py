import os
import tempfile
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path
import duckdb

from app.config.spi.spi_config import SPI_SUBDIRS, SPI_MACHINES

# Lưu cache gộp ở thư mục Temp của Windows: vừa không ngốn RAM, vừa không dính vào Git dự án
LOCAL_CACHE_DIR = Path(tempfile.gettempdir()) / "ctq_spi_dashboard_cache"
LOCAL_CACHE_DIR.mkdir(parents=True, exist_ok=True)

SYNC_INTERVAL_SECONDS = 60  # Kiểm tra dữ liệu mới trên Share Folder mỗi 60 giây
CACHE_DAYS_WINDOW = 60      # Gom sẵn 60 ngày gần nhất

# Các bảng nhẹ dùng cho Overview & Pareto (đồng bộ nền liên tục)
LIGHT_SUBDIRS = ["summary_yield", "unit_defect_summary", "comp_defect_summary"]

_sync_lock = threading.Lock()
_last_sync_sig: dict[str, tuple] = {}
_bg_started = False


def _to_duckdb_path(p: Path) -> str:
    return str(p).replace("\\", "/")


def _machine_to_line_sql(col_expr: str = 'TRIM(CAST("Machine" AS VARCHAR))') -> str:
    cases = [
        f"WHEN UPPER({col_expr}) = '{m.upper()}' THEN '{ln}'"
        for m, ln in SPI_MACHINES.items()
    ]
    return f"CASE {' '.join(cases)} ELSE 'Other' END"


def _device_from_machine_sql(col_expr: str = 'TRIM(CAST("Machine" AS VARCHAR))') -> str:
    """
    Suy ra Device (A, S, C, ...) từ ký tự đầu tiên ngay sau dấu '-' của mã máy Machine.
    Ví dụ: S1API-A01 -> A, S2API-A02 -> A, S1SPI-S01 -> S, S3SPI-S05 -> S, S1SPI-C01 -> C.
    """
    return f"""
        CASE
            WHEN STRPOS({col_expr}, '-') > 0
                 AND LENGTH(SPLIT_PART({col_expr}, '-', 2)) > 0
            THEN UPPER(SUBSTR(TRIM(SPLIT_PART({col_expr}, '-', 2)), 1, 1))
            ELSE 'UNKNOWN'
        END
    """


def _open_local_con():
    con = duckdb.connect(database=":memory:")
    con.execute("SET memory_limit='256MB';")
    con.execute("SET threads=4;")
    return con


def _scan_recent_smb_files(subdir_key: str, days_back: int = CACHE_DAYS_WINDOW) -> tuple[list[str], tuple]:
    """Quét mọi file .parquet gần đây trên Share Folder (tự động nhận cả máy mới dòng -S, -C...)."""
    folder = SPI_SUBDIRS[subdir_key]
    if not folder.exists():
        return [], ()

    cutoff_day = (datetime.now() - timedelta(days=days_back)).strftime("%Y-%m-%d")

    matched = []
    sig = []
    try:
        with os.scandir(folder) as entries:
            for entry in entries:
                if not entry.is_file() or not entry.name.endswith(".parquet"):
                    continue
                stem = entry.name[:-8]
                parts = stem.split("_")
                if len(parts) < 2:
                    continue
                day_str = parts[1]
                if day_str < cutoff_day:
                    continue
                try:
                    st = entry.stat()
                    mt = (entry.name, st.st_mtime, st.st_size)
                except OSError:
                    mt = (entry.name, 0.0, 0)
                matched.append(_to_duckdb_path(Path(entry.path)))
                sig.append(mt)
    except OSError:
        return [], ()

    matched.sort()
    sig.sort()
    return matched, tuple(sig)


def sync_subdir_to_local(sub: str, days_back: int = CACHE_DAYS_WINDOW):
    """Đồng bộ 1 thư mục con từ Share Folder về file Parquet nén ZSTD trong Temp."""
    with _sync_lock:
        local_file = LOCAL_CACHE_DIR / f"{sub}_merged.parquet"
        tmp_file = LOCAL_CACHE_DIR / f"{sub}_merged.tmp.parquet"

        smb_files, sig = _scan_recent_smb_files(sub, days_back=days_back)
        if not smb_files:
            return

        if local_file.exists() and _last_sync_sig.get(sub) == sig:
            return

        con = _open_local_con()
        try:
            tmp_sql = _to_duckdb_path(tmp_file)
            con.execute(
                f"""
                COPY (
                    SELECT * FROM read_parquet(?, union_by_name=True)
                ) TO '{tmp_sql}' (FORMAT PARQUET, COMPRESSION ZSTD)
                """,
                [smb_files],
            )
            os.replace(tmp_file, local_file)
            _last_sync_sig[sub] = sig
        except Exception as e:
            print(f"[SPI Sync Warning] {sub}: {e}")
            if tmp_file.exists():
                try:
                    tmp_file.unlink()
                except OSError:
                    pass
        finally:
            con.close()


def _bg_sync_worker():
    while True:
        for sub in LIGHT_SUBDIRS:
            try:
                sync_subdir_to_local(sub)
            except Exception as e:
                print(f"[SPI BG Sync Error] {sub}: {e}")
        time.sleep(SYNC_INTERVAL_SECONDS)


def ensure_local_cache_ready(subdir_key: str) -> Path | None:
    """Đảm bảo có file cache cục bộ; chỉ đồng bộ defect_details khi thực sự được gọi."""
    global _bg_started
    if not _bg_started:
        _bg_started = True
        t = threading.Thread(target=_bg_sync_worker, daemon=True)
        t.start()

    local_file = LOCAL_CACHE_DIR / f"{subdir_key}_merged.parquet"
    if not local_file.exists():
        days = 14 if subdir_key == "defect_details" else CACHE_DAYS_WINDOW
        sync_subdir_to_local(subdir_key, days_back=days)
    elif subdir_key == "defect_details":
        try:
            if time.time() - local_file.stat().st_mtime > 180:
                threading.Thread(
                    target=sync_subdir_to_local,
                    args=("defect_details", 14),
                    daemon=True,
                ).start()
        except OSError:
            pass

    return local_file if local_file.exists() else None


def _build_where(
    start_date: str | None,
    end_date: str | None,
    line: str | None,
    machine: str | None,
    model: str | None,
    lane: str | None,
    lot: str | None,
) -> tuple[str, list]:
    clauses = ["1=1"]
    params = []

    if start_date:
        clauses.append('SUBSTR(CAST("WorkDate" AS VARCHAR), 1, 10) >= ?')
        params.append(start_date[:10])
    if end_date:
        clauses.append('SUBSTR(CAST("WorkDate" AS VARCHAR), 1, 10) <= ?')
        params.append(end_date[:10])

    if line and line.upper() != "ALL":
        line_machines = [
            m.upper() for m, ln in SPI_MACHINES.items() if ln.upper() == line.upper()
        ]
        if line_machines:
            placeholders = ", ".join(["?"] * len(line_machines))
            clauses.append(
                f'UPPER(TRIM(CAST("Machine" AS VARCHAR))) IN ({placeholders})'
            )
            params.extend(line_machines)
        else:
            clauses.append("1=0")

    if machine and machine.upper() != "ALL":
        clauses.append('UPPER(TRIM(CAST("Machine" AS VARCHAR))) = UPPER(TRIM(?))')
        params.append(machine)

    if model and model.upper() != "ALL":
        dev_expr = _device_from_machine_sql('TRIM(CAST("Machine" AS VARCHAR))')
        clauses.append(f"{dev_expr} = UPPER(TRIM(?))")
        params.append(model)

    if lane and lane.upper() != "ALL":
        clauses.append('UPPER(TRIM(CAST("Lane" AS VARCHAR))) = UPPER(TRIM(?))')
        params.append(lane)

    if lot and lot.strip():
        clauses.append('UPPER(CAST("Lot" AS VARCHAR)) LIKE UPPER(?)')
        params.append(f"%{lot.strip()}%")

    return " AND ".join(clauses), params


def _attach_pareto(items: list[dict], value_key: str) -> list[dict]:
    total = sum(int(x.get(value_key, 0) or 0) for x in items)
    cum = 0
    for item in items:
        val = int(item.get(value_key, 0) or 0)
        cum += val
        item["pct"] = round((val * 100.0 / total), 2) if total > 0 else 0.0
        item["cum_pct"] = round((cum * 100.0 / total), 2) if total > 0 else 0.0
    return items


class SPIRepository:
    @staticmethod
    def get_filter_options() -> dict:
        local_file = ensure_local_cache_ready("summary_yield")
        lines = sorted(set(SPI_MACHINES.values()))
        if not local_file:
            return {
                "lines": lines,
                "machines": [],
                "models": [],
                "lanes": [],
                "min_date": None,
                "max_date": None,
            }

        p = _to_duckdb_path(local_file)
        dev_expr = _device_from_machine_sql('TRIM(CAST("Machine" AS VARCHAR))')
        con = _open_local_con()
        try:
            df_meta = con.execute(
                f"""
                SELECT
                    MIN(SUBSTR(CAST("WorkDate" AS VARCHAR), 1, 10)) AS min_date,
                    MAX(SUBSTR(CAST("WorkDate" AS VARCHAR), 1, 10)) AS max_date
                FROM read_parquet('{p}')
                """
            ).df()
            machines = con.execute(
                f"""
                SELECT DISTINCT UPPER(TRIM(CAST("Machine" AS VARCHAR))) AS m
                FROM read_parquet('{p}')
                WHERE "Machine" IS NOT NULL
                ORDER BY 1
                """
            ).df()["m"].tolist()
            models = con.execute(
                f"""
                SELECT DISTINCT {dev_expr} AS d
                FROM read_parquet('{p}')
                WHERE "Machine" IS NOT NULL AND {dev_expr} <> 'UNKNOWN'
                ORDER BY 1
                """
            ).df()["d"].tolist()
            lanes = con.execute(
                f"""
                SELECT DISTINCT TRIM(CAST("Lane" AS VARCHAR)) AS l
                FROM read_parquet('{p}')
                WHERE "Lane" IS NOT NULL AND TRIM(CAST("Lane" AS VARCHAR)) <> ''
                ORDER BY 1
                """
            ).df()["l"].tolist()
        finally:
            con.close()

        return {
            "lines": lines,
            "machines": machines,
            "models": models,
            "lanes": lanes,
            "min_date": df_meta["min_date"].iloc[0] if not df_meta.empty else None,
            "max_date": df_meta["max_date"].iloc[0] if not df_meta.empty else None,
        }

    @staticmethod
    def get_summary_and_trend(
        start_date: str | None = None,
        end_date: str | None = None,
        line: str | None = "ALL",
        machine: str | None = "ALL",
        model: str | None = "ALL",
        lane: str | None = "ALL",
        lot: str | None = None,
    ) -> dict:
        local_file = ensure_local_cache_ready("summary_yield")
        if not local_file:
            return {
                "summary": {
                    "total_units": 0,
                    "fpy_pass_units": 0,
                    "fpy_fail_units": 0,
                    "fpy_rate": 0.0,
                    "py_pass_units": 0,
                    "py_fail_units": 0,
                    "pass_yield_rate": 0.0,
                    "total_lots": 0,
                },
                "daily_trend": [],
                "line_performance": [],
            }

        p = _to_duckdb_path(local_file)
        where_sql, params = _build_where(
            start_date, end_date, line, machine, model, lane, lot
        )
        line_sql = _machine_to_line_sql()

        con = _open_local_con()
        try:
            con.execute(
                f"""
                CREATE TEMP TABLE tmp_sum AS
                SELECT
                    SUBSTR(CAST("WorkDate" AS VARCHAR), 1, 10) AS work_date,
                    {line_sql} AS line,
                    UPPER(TRIM(CAST("Machine" AS VARCHAR))) AS machine,
                    CAST("Lot" AS VARCHAR) AS lot,
                    COALESCE("total_units", 0) AS total_units,
                    COALESCE("fpy_pass_units", 0) AS fpy_pass_units,
                    COALESCE("fpy_fail_units", 0) AS fpy_fail_units,
                    COALESCE("py_pass_units", 0) AS py_pass_units,
                    COALESCE("py_fail_units", 0) AS py_fail_units
                FROM read_parquet('{p}')
                WHERE {where_sql}
                """,
                params,
            )

            r = con.execute(
                """
                SELECT
                    COALESCE(SUM(total_units), 0) AS total_units,
                    COALESCE(SUM(fpy_pass_units), 0) AS fpy_pass_units,
                    COALESCE(SUM(fpy_fail_units), 0) AS fpy_fail_units,
                    COALESCE(SUM(py_pass_units), 0) AS py_pass_units,
                    COALESCE(SUM(py_fail_units), 0) AS py_fail_units,
                    COUNT(DISTINCT lot) AS total_lots
                FROM tmp_sum
                """
            ).df().iloc[0]

            tot_u = int(r["total_units"] or 0)
            fpy_pass = int(r["fpy_pass_units"] or 0)
            py_pass = int(r["py_pass_units"] or 0)

            summary = {
                "total_units": tot_u,
                "fpy_pass_units": fpy_pass,
                "fpy_fail_units": int(r["fpy_fail_units"] or 0),
                "fpy_rate": round(fpy_pass * 100.0 / tot_u, 2) if tot_u > 0 else 0.0,
                "py_pass_units": py_pass,
                "py_fail_units": int(r["py_fail_units"] or 0),
                "pass_yield_rate": round(py_pass * 100.0 / tot_u, 2)
                if tot_u > 0
                else 0.0,
                "total_lots": int(r["total_lots"] or 0),
            }

            df_trend = con.execute(
                """
                SELECT
                    work_date AS date,
                    SUM(total_units) AS total_units,
                    SUM(fpy_fail_units) AS fail_units,
                    SUM(fpy_pass_units) AS fpy_pass_units,
                    SUM(py_pass_units) AS py_pass_units
                FROM tmp_sum
                WHERE work_date IS NOT NULL
                GROUP BY 1
                ORDER BY 1 ASC
                """
            ).df()
            daily_trend = [
                {
                    "date": str(tr["date"]),
                    "total_units": int(tr["total_units"] or 0),
                    "fail_units": int(tr["fail_units"] or 0),
                    "fpy_rate": round(
                        int(tr["fpy_pass_units"] or 0)
                        * 100.0
                        / int(tr["total_units"]),
                        2,
                    )
                    if int(tr["total_units"] or 0) > 0
                    else 0.0,
                    "pass_yield_rate": round(
                        int(tr["py_pass_units"] or 0)
                        * 100.0
                        / int(tr["total_units"]),
                        2,
                    )
                    if int(tr["total_units"] or 0) > 0
                    else 0.0,
                }
                for _, tr in df_trend.iterrows()
            ]

            df_line = con.execute(
                """
                SELECT
                    line, machine,
                    SUM(total_units) AS total_units,
                    SUM(fpy_fail_units) AS fail_units,
                    SUM(fpy_pass_units) AS fpy_pass_units,
                    SUM(py_pass_units) AS py_pass_units
                FROM tmp_sum
                GROUP BY 1, 2
                ORDER BY 1 ASC, 2 ASC
                """
            ).df()
            line_perf = [
                {
                    "line": lr["line"],
                    "machine": lr["machine"],
                    "total_units": int(lr["total_units"] or 0),
                    "fail_units": int(lr["fail_units"] or 0),
                    "fpy_rate": round(
                        int(lr["fpy_pass_units"] or 0)
                        * 100.0
                        / int(lr["total_units"]),
                        2,
                    )
                    if int(lr["total_units"] or 0) > 0
                    else 0.0,
                    "pass_yield_rate": round(
                        int(lr["py_pass_units"] or 0)
                        * 100.0
                        / int(lr["total_units"]),
                        2,
                    )
                    if int(lr["total_units"] or 0) > 0
                    else 0.0,
                }
                for _, lr in df_line.iterrows()
            ]
        finally:
            con.close()

        return {
            "summary": summary,
            "daily_trend": daily_trend,
            "line_performance": line_perf,
        }

    @staticmethod
    def get_pareto_charts(
        start_date: str | None = None,
        end_date: str | None = None,
        line: str | None = "ALL",
        machine: str | None = "ALL",
        model: str | None = "ALL",
        lane: str | None = "ALL",
        lot: str | None = None,
    ) -> dict:
        ud_file = ensure_local_cache_ready("unit_defect_summary")
        cd_file = ensure_local_cache_ready("comp_defect_summary")
        where_sql, params = _build_where(
            start_date, end_date, line, machine, model, lane, lot
        )

        unit_defects, comp_defects = [], []
        con = _open_local_con()
        try:
            if ud_file:
                p_ud = _to_duckdb_path(ud_file)
                df_ud = con.execute(
                    f"""
                    SELECT
                        COALESCE(TRIM(CAST("DefectName" AS VARCHAR)), 'Unknown') AS defect_type,
                        COALESCE(SUM("fail_unit_count"), 0) AS fail_units
                    FROM read_parquet('{p_ud}')
                    WHERE {where_sql}
                    GROUP BY 1
                    ORDER BY fail_units DESC
                    LIMIT 12
                    """,
                    params,
                ).df()
                if not df_ud.empty:
                    unit_defects = _attach_pareto(
                        df_ud.to_dict(orient="records"), "fail_units"
                    )

            if cd_file:
                p_cd = _to_duckdb_path(cd_file)
                df_cd = con.execute(
                    f"""
                    SELECT
                        COALESCE(TRIM(CAST("ComponentId" AS VARCHAR)), 'Unknown') AS comp_id,
                        FIRST(COALESCE(TRIM(CAST("DefectName" AS VARCHAR)), 'Unknown')) AS main_defect,
                        COALESCE(SUM("fail_comp_count"), 0) AS fail_comps
                    FROM read_parquet('{p_cd}')
                    WHERE {where_sql}
                    GROUP BY 1
                    ORDER BY fail_comps DESC
                    LIMIT 12
                    """,
                    params,
                ).df()
                if not df_cd.empty:
                    comp_defects = _attach_pareto(
                        df_cd.to_dict(orient="records"), "fail_comps"
                    )
        finally:
            con.close()

        return {"unit_defects": unit_defects, "comp_defects": comp_defects}

    @staticmethod
    def get_pareto_drilldown(
        kind: str,
        target_value: str,
        start_date: str | None = None,
        end_date: str | None = None,
        line: str | None = "ALL",
        machine: str | None = "ALL",
        model: str | None = "ALL",
        lane: str | None = "ALL",
        lot: str | None = None,
    ) -> dict:
        sub_key = (
            "unit_defect_summary" if kind == "defect" else "comp_defect_summary"
        )
        local_file = ensure_local_cache_ready(sub_key)
        if not local_file:
            return {"by_machine": [], "by_lot": []}

        p = _to_duckdb_path(local_file)
        base_where, params = _build_where(
            start_date, end_date, line, machine, model, lane, lot
        )
        line_sql = _machine_to_line_sql()
        dev_expr = _device_from_machine_sql('TRIM(CAST("Machine" AS VARCHAR))')

        if kind == "defect":
            where_sql = f'{base_where} AND UPPER(TRIM(CAST("DefectName" AS VARCHAR))) = UPPER(TRIM(?))'
            count_col = "fail_unit_count"
        else:
            where_sql = f'{base_where} AND UPPER(TRIM(CAST("ComponentId" AS VARCHAR))) = UPPER(TRIM(?))'
            count_col = "fail_comp_count"

        params.append(target_value)

        con = _open_local_con()
        try:
            df_mach = con.execute(
                f"""
                SELECT
                    {line_sql} AS line,
                    UPPER(TRIM(CAST("Machine" AS VARCHAR))) AS machine,
                    COALESCE(TRIM(CAST("Lane" AS VARCHAR)), '-') AS lane,
                    CAST("DefectName" AS VARCHAR) AS detail_label,
                    COALESCE(SUM("{count_col}"), 0) AS fail_count
                FROM read_parquet('{p}')
                WHERE {where_sql}
                GROUP BY 1, 2, 3, 4
                ORDER BY fail_count DESC
                LIMIT 20
                """,
                params,
            ).df()

            df_lot = con.execute(
                f"""
                SELECT
                    SUBSTR(CAST("WorkDate" AS VARCHAR), 1, 10) AS date,
                    {line_sql} AS line,
                    UPPER(TRIM(CAST("Machine" AS VARCHAR))) AS machine,
                    {dev_expr} AS model,
                    CAST("Lot" AS VARCHAR) AS lot,
                    CAST("DefectName" AS VARCHAR) AS detail_label,
                    COALESCE(SUM("{count_col}"), 0) AS fail_count
                FROM read_parquet('{p}')
                WHERE {where_sql}
                GROUP BY 1, 2, 3, 4, 5, 6
                ORDER BY fail_count DESC, date DESC
                LIMIT 30
                """,
                params,
            ).df()
        finally:
            con.close()

        return {
            "by_machine": df_mach.to_dict(orient="records")
            if not df_mach.empty
            else [],
            "by_lot": df_lot.to_dict(orient="records")
            if not df_lot.empty
            else [],
        }

    @staticmethod
    def get_defect_details(
        start_date: str | None = None,
        end_date: str | None = None,
        line: str | None = "ALL",
        machine: str | None = "ALL",
        model: str | None = "ALL",
        lane: str | None = "ALL",
        lot: str | None = None,
        defect_type: str | None = "ALL",
        comp_id: str | None = None,
        search: str | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> dict:
        det_file = ensure_local_cache_ready("defect_details")
        if not det_file:
            return {
                "items": [],
                "total": 0,
                "page": page,
                "page_size": page_size,
            }

        p = _to_duckdb_path(det_file)
        base_where, params = _build_where(
            start_date, end_date, line, machine, model, lane, lot
        )
        clauses = [base_where]

        if defect_type and defect_type.upper() != "ALL":
            clauses.append(
                'UPPER(TRIM(CAST("DefectName" AS VARCHAR))) = UPPER(TRIM(?))'
            )
            params.append(defect_type)
        if comp_id and comp_id.strip():
            clauses.append(
                'UPPER(TRIM(CAST("ComponentId" AS VARCHAR))) = UPPER(TRIM(?))'
            )
            params.append(comp_id.strip())
        if search and search.strip():
            clauses.append(
                '(UPPER(CAST("Lot" AS VARCHAR)) LIKE UPPER(?) '
                'OR UPPER(CAST("MasterBarcode" AS VARCHAR)) LIKE UPPER(?) '
                'OR UPPER(CAST("ComponentId" AS VARCHAR)) LIKE UPPER(?) '
                'OR UPPER(CAST("PadId" AS VARCHAR)) LIKE UPPER(?))'
            )
            kw = f"%{search.strip()}%"
            params.extend([kw, kw, kw, kw])

        where_sql = " AND ".join(clauses)
        line_sql = _machine_to_line_sql()
        dev_expr = _device_from_machine_sql('TRIM(CAST("Machine" AS VARCHAR))')
        offset = max(0, (page - 1) * page_size)

        con = _open_local_con()
        try:
            cnt_df = con.execute(
                f"SELECT COUNT(*) AS cnt FROM read_parquet('{p}') WHERE {where_sql}",
                params,
            ).df()
            total = int(cnt_df["cnt"].iloc[0] or 0)

            df = con.execute(
                f"""
                SELECT
                    SUBSTR(CAST("WorkDate" AS VARCHAR), 1, 10) AS date,
                    {line_sql} AS line,
                    UPPER(TRIM(CAST("Machine" AS VARCHAR))) AS machine,
                    {dev_expr} AS model,
                    CAST("Lot" AS VARCHAR) AS lot,
                    CAST("Lane" AS VARCHAR) AS lane,
                    CAST("MasterBarcode" AS VARCHAR) AS barcode,
                    COALESCE("PanelIndex", 0) AS board_no,
                    CAST("ComponentId" AS VARCHAR) AS comp_id,
                    CAST("PadId" AS VARCHAR) AS pad_no,
                    CAST("Pin" AS VARCHAR) AS pin_no,
                    CAST("DefectName" AS VARCHAR) AS defect_type,
                    CAST("ResultGroup" AS VARCHAR) AS result_group,
                    ROUND(COALESCE("Volume", 0), 2) AS vol_pct,
                    ROUND(COALESCE("Height", 0), 2) AS height_um,
                    ROUND(COALESCE("Area", 0), 2) AS area_pct,
                    ROUND(COALESCE("OffsetX", 0), 2) AS offset_x_um,
                    ROUND(COALESCE("OffsetY", 0), 2) AS offset_y_um
                FROM read_parquet('{p}')
                WHERE {where_sql}
                ORDER BY "WorkDate" DESC
                LIMIT ? OFFSET ?
                """,
                params + [page_size, offset],
            ).df()
            items = df.to_dict(orient="records") if not df.empty else []
        finally:
            con.close()

        return {
            "items": items,
            "total": total,
            "page": page,
            "page_size": page_size,
        }
