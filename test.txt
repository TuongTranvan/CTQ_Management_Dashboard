from datetime import date
from typing import Literal

from fastapi import APIRouter, HTTPException, Query

from app.config.data_storage.share_folder_config import SHARE_FOLDER_CONFIG
from app.services.data_storage.FPY_AVI_service import FPYAVIService


# =====================================================
# ROUTER
# =====================================================

router = APIRouter(
    prefix="/fpy-avi",
    tags=["FPY AVI"],
)


# =====================================================
# FILTER HELPERS
# =====================================================

PeriodType = Literal[
    "daily",
    "weekly",
    "monthly",
    "custom",
]


def validate_machine(machine_id: str | None) -> str | None:
    if not machine_id:
        return None

    machine_id = machine_id.strip()
    if machine_id.lower() == "all":
        return None

    if machine_id not in SHARE_FOLDER_CONFIG:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown AVI machine: {machine_id}",
        )

    return machine_id


def build_filters(
    period: PeriodType,
    machine_id: str | None,
    start_date: date | None,
    end_date: date | None,
    week: str | None,
    month: str | None,
) -> dict:
    """
    Validate and normalize Dashboard filters.

    Service converts period selections into start_date/end_date.
    """
    machine_id = validate_machine(machine_id)

    if period == "custom":
        if start_date is None or end_date is None:
            raise HTTPException(
                status_code=400,
                detail="start_date and end_date are required when period=custom",
            )
        if start_date > end_date:
            raise HTTPException(
                status_code=400,
                detail="start_date must be <= end_date",
            )

    if period == "weekly" and week:
        try:
            year_str, week_str = week.upper().split("-W")
            date.fromisocalendar(int(year_str), int(week_str), 1)
        except (ValueError, TypeError) as exc:
            raise HTTPException(
                status_code=400,
                detail="Invalid week. Expected YYYY-Www",
            ) from exc

    if period == "monthly" and month:
        try:
            year_str, month_str = month.split("-")
            date(int(year_str), int(month_str), 1)
        except (ValueError, TypeError) as exc:
            raise HTTPException(
                status_code=400,
                detail="Invalid month. Expected YYYY-MM",
            ) from exc

    return {
        "period": period,
        "machine_id": machine_id,
        "start_date": start_date.isoformat() if start_date else None,
        "end_date": end_date.isoformat() if end_date else None,
        "week": week,
        "month": month,
    }


# =====================================================
# DASHBOARD SUMMARY
# =====================================================

@router.get("/dashboard-summary")
def get_dashboard_summary(
    period: PeriodType = Query(
        default="daily",
        description="daily | weekly | monthly | custom",
    ),
    machine_id: str | None = Query(
        default=None,
        description="All, AVI-S01, AVI-S02...",
    ),
    start_date: date | None = Query(default=None, description="YYYY-MM-DD"),
    end_date: date | None = Query(default=None, description="YYYY-MM-DD"),
    week: str | None = Query(default=None, description="YYYY-Www"),
    month: str | None = Query(default=None, description="YYYY-MM"),
):
    """
    Dashboard Summary.

    Default: Today.
    Data source: DuckDB + Parquet.
    """
    filters = build_filters(
        period,
        machine_id,
        start_date,
        end_date,
        week,
        month,
    )

    try:
        return FPYAVIService.get_dashboard_summary(**filters)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


# =====================================================
# MACHINE SUMMARY
# =====================================================

@router.get("/machine-summary")
def get_machine_summary(
    period: PeriodType = Query(default="daily"),
    machine_id: str | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    week: str | None = Query(default=None),
    month: str | None = Query(default=None),
):
    """
    Summary theo từng máy AVI.

    Default: Today.
    """
    filters = build_filters(
        period,
        machine_id,
        start_date,
        end_date,
        week,
        month,
    )

    try:
        return FPYAVIService.get_machine_summary(**filters)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


# =====================================================
# LOT LIST
# =====================================================

@router.get("/lots")
def get_lot_list(
    period: PeriodType = Query(default="daily"),
    machine_id: str | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    week: str | None = Query(default=None),
    month: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
):
    """
    Danh sách Lot AVI.

    Supports: Daily, Weekly, Monthly, Custom, Machine filter, Pagination.
    """
    filters = build_filters(
        period,
        machine_id,
        start_date,
        end_date,
        week,
        month,
    )

    try:
        return FPYAVIService.get_lot_list(
            **filters,
            limit=limit,
            offset=offset,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


# =====================================================
# LOT DETAIL
# =====================================================

@router.get("/lot/{lot_number}")
def get_lot_detail(
    lot_number: str,
    machine_id: str | None = Query(
        default=None,
        description="Optional machine filter",
    ),
):
    """
    Chi tiết Lot.

    Includes: Machine Summary, First Pass, Rescan 1, Rescan 2...
    Không áp dụng lọc ngày mặc định.
    """
    machine_id = validate_machine(machine_id)
    result = FPYAVIService.get_lot_detail(
        lot_number=lot_number,
        machine_id=machine_id,
    )

    if result is None:
        raise HTTPException(
            status_code=404,
            detail=f"Lot not found: {lot_number}",
        )

    return result


# =====================================================
# LATEST LOTS
# =====================================================

@router.get("/latest-lots")
def get_latest_lots(
    limit: int = Query(default=100, ge=1, le=1000),
    period: PeriodType = Query(default="daily"),
    machine_id: str | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    week: str | None = Query(default=None),
    month: str | None = Query(default=None),
):
    """
    Latest Lots within selected period.

    Default: Today.
    """
    filters = build_filters(
        period,
        machine_id,
        start_date,
        end_date,
        week,
        month,
    )

    try:
        return FPYAVIService.get_latest_lots(limit=limit, **filters)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


# =====================================================
# TOTAL RECORDS
# =====================================================

@router.get("/total-records")
def get_total_records(
    period: PeriodType = Query(default="daily"),
    machine_id: str | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    week: str | None = Query(default=None),
    month: str | None = Query(default=None),
):
    """
    Total cached pass records within the selected period.
    """
    filters = build_filters(
        period,
        machine_id,
        start_date,
        end_date,
        week,
        month,
    )

    try:
        total = FPYAVIService.get_total_records(**filters)
        return {"total_records": total}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


# =====================================================
# MANUAL SYNC
# =====================================================

@router.post("/sync")
def sync_avi_files(
    machine_id: str | None = Query(
        default=None,
        description="Leave empty to sync all AVI machines. Example: AVI-S01",
    ),
):
    """
    Incremental synchronization.

    Share Folder -> Parser -> Parquet.
    Only new or modified files are parsed.
    Source files are never modified.
    """
    machine_id = validate_machine(machine_id)
    result = FPYAVIService.sync_new_files(machine_id=machine_id)

    if result.get("status") == "already_running":
        raise HTTPException(
            status_code=409,
            detail="AVI synchronization is already running",
        )

    if not result.get("success"):
        raise HTTPException(
            status_code=500,
            detail=result.get("message", "AVI synchronization failed"),
        )

    return result
