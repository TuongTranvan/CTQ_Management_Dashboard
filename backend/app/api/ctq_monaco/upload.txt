from typing import Literal
from fastapi import APIRouter, Query
from app.services.ctq_monaco.upload_rate_chart_service import UploadRateService

router = APIRouter()


@router.get("/card")
def get_overview_cards(
    period_type: Literal["month", "week", "half_year"] = Query(
        ..., description="month | week | half_year"
    ),
    period_value: str = Query(
        ..., description="Ví dụ: 2026-11 (tháng), 2026-W45 (tuần), 2026-H1 hoặc 2026-H2 (6 tháng)"
    ),
):
    return UploadRateService.get_overview_cards(
        period_type=period_type,
        period_value=period_value,
    )


@router.get("/rate/chart")
def get_chart(
    process: Literal["reflow", "deflux"] = Query(
        ..., description="reflow | deflux"
    ),
    period_type: Literal["month", "week", "half_year"] = Query(
        ..., description="month | week | half_year"
    ),
    period_value: str = Query(
        ..., description="Ví dụ: 2026-11 (tháng), 2026-W45 (tuần), 2026-H1 hoặc 2026-H2 (6 tháng)"
    ),
    scope: str = Query(
        default="All",
        description="All | SMT1 | SMT2 | SMT3 | Deflux1 | Deflux2 | Deflux3",
    ),
):
    return UploadRateService.get_chart(
        process=process,
        period_type=period_type,
        period_value=period_value,
        scope=scope,
    )
