from datetime import date
from typing import Literal

from fastapi import APIRouter, HTTPException, Query

from app.config.data_storage.share_folder_config import SHARE_FOLDER_CONFIG
from app.services.data_storage.FPY_AVI_service import FPYAVIService

import asyncio
from fastapi import Request
from fastapi.responses import StreamingResponse
from app.services.data_storage.FPY_AVI_watcher import FPYAVIWatcher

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

FolderType = Literal[
    "LotRec",
    "LotRec-1stScan",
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
    folder_type: FolderType | None,
    start_date: date | None,
    end_date: date | None,
    week: str | None,
    month: str | None,
) -> dict:
    """
    Validate and normalize Dashboard filters.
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
        "folder_type": folder_type,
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
        description="All, AVI-S01, AVI-A01...",
    ),
    folder_type: FolderType | None = Query(
        default=None,
        description="LotRec | LotRec-1stScan (để trống để lấy cả 2)",
    ),
    start_date: date | None = Query(default=None, description="YYYY-MM-DD"),
    end_date: date | None = Query(default=None, description="YYYY-MM-DD"),
    week: str | None = Query(default=None, description="YYYY-Www"),
    month: str | None = Query(default=None, description="YYYY-MM"),
):
    """
    Dashboard Summary từ DuckDB + Parquet.
    """
    filters = build_filters(
        period,
        machine_id,
        folder_type,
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
    folder_type: FolderType | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    week: str | None = Query(default=None),
    month: str | None = Query(default=None),
):
    """
    Summary theo từng máy AVI và từng loại thư mục (LotRec / LotRec-1stScan).
    """
    filters = build_filters(
        period,
        machine_id,
        folder_type,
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
    folder_type: FolderType | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    week: str | None = Query(default=None),
    month: str | None = Query(default=None),
    limit: int = Query(default=5000, ge=1, le=10000),
    offset: int = Query(default=0, ge=0),
):
    """
    Danh sách Lot AVI hỗ trợ phân trang và lọc theo thư mục.
    """
    filters = build_filters(
        period,
        machine_id,
        folder_type,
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
    folder_type: FolderType | None = Query(
        default=None,
        description="Optional folder filter: LotRec | LotRec-1stScan",
    ),
):
    """
    Chi tiết Lot: Bao gồm Performance Data, Reject Summary, Reject Break Down,
    và các Pass (First Pass, Rescan 1...) từ cả LotRec và LotRec-1stScan.
    """
    machine_id = validate_machine(machine_id)
    result = FPYAVIService.get_lot_detail(
        lot_number=lot_number,
        machine_id=machine_id,
        folder_type=folder_type,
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
    folder_type: FolderType | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    week: str | None = Query(default=None),
    month: str | None = Query(default=None),
):
    """
    Danh sách các Lot mới nhất trong khoảng thời gian đã chọn.
    """
    filters = build_filters(
        period,
        machine_id,
        folder_type,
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
    folder_type: FolderType | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    week: str | None = Query(default=None),
    month: str | None = Query(default=None),
):
    """
    Tổng số bản ghi đã lưu cache trong khoảng thời gian đã chọn.
    """
    filters = build_filters(
        period,
        machine_id,
        folder_type,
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
# MANUAL SYNC (.LOT FILES: LotRec & LotRec-1stScan)
# =====================================================

@router.post("/sync")
def sync_avi_files(
    machine_id: str | None = Query(
        default=None,
        description="Để trống để đồng bộ tất cả máy AVI. Ví dụ: AVI-S01",
    ),
    folder_type: FolderType | None = Query(
        default=None,
        description="Để trống để đồng bộ cả LotRec và LotRec-1stScan",
    ),
):
    """
    Đồng bộ dữ liệu file .lot từ Share Folder (LotRec & LotRec-1stScan) -> Parquet.
    Chỉ đọc các file mới hoặc có thay đổi.
    """
    machine_id = validate_machine(machine_id)
    result = FPYAVIService.sync_new_files(
        machine_id=machine_id,
        folder_type=folder_type,
    )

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


# =====================================================
# LOTINFO-*.DAT API (ONLY IN LotRec)
# =====================================================

@router.get("/lot-info")
def get_lot_info_dat(
    machine_id: str | None = Query(
        default=None,
        description="Để trống để lấy tất cả máy, hoặc chọn máy cụ thể (VD: AVI-S01)",
    ),
    year_month: str | None = Query(
        default=None,
        pattern=r"^\d{6}$",
        description="Lọc theo năm tháng YYYYMM (VD: 202612). Để trống để đọc tất cả file LotInfo.",
    ),
):
    """
    API đọc toàn bộ dữ liệu từ các file LotInfo-YYYYMM.dat trong thư mục LotRec.
    """
    machine_id = validate_machine(machine_id)
    try:
        return FPYAVIService.get_lot_info_data(
            machine_id=machine_id,
            year_month=year_month,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

# =====================================================
# lấy realtime data chạy ngầm liên tục để update data khi có file mới lên server gần như ngay lập tức
# =====================================================
@router.get("/stream")
async def stream_avi_updates(request: Request):
    """
    Kênh Server-Sent Events (SSE) đẩy thông báo real-time về Frontend
    ngay khi phát hiện file .lot mới.
    """
    queue = FPYAVIWatcher.subscribe()

    async def event_generator():
        try:
            yield 'data: {"event": "connected"}\n\n'
            while True:
                if await request.is_disconnected():
                    break
                try:
                    data = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield f"data: {data}\n\n"
                except asyncio.TimeoutError:
                    yield ": keep-alive\n\n"
        finally:
            FPYAVIWatcher.unsubscribe(queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


from app.services.data_storage.FPY_AVI_email_service import FPYAVIEmailService

##test gửi mail
@router.post("/test-alert-email")
def test_alert_email():
    """
    Gửi 1 email mẫu để kiểm tra kết nối SMTP server nội bộ.
    """
    sample_lots = [
        {
            "lot_number": "TEST-LOT-001",
            "machine_id": "AVI-S01",
            "folder_type": "LotRec",
            "jobspec": "SIPLET_TEST_DEVICE",
            "machine_yield": 78.50,
            "total_units": 1000,
            "total_reject_units": 215,
            "top_defects": "Bottom Vision: Chipping (120), Top Vision: Scratch (60)",
        }
    ]
    result = FPYAVIEmailService.check_and_send_low_yield_alerts(sample_lots)
    if not result.get("sent"):
        raise HTTPException(
            status_code=500,
            detail=f"Gửi mail thất bại: {result}",
        )
    return result
