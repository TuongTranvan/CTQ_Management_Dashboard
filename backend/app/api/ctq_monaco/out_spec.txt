import threading
import time
from typing import Literal

from fastapi import APIRouter, HTTPException, Query

from app.services.ctq_monaco.out_of_spec_list_service import OutOfSpecListService
from app.services.ctq_monaco.out_spec_rate_service import OutSpecRateService

router = APIRouter()

_API_CACHE: dict[tuple, tuple[float, dict]] = {}
_CACHE_LOCK = threading.Lock()
CACHE_TTL_SECONDS = 120
MAX_CACHE_ENTRIES = 100


def _get_cached_or_compute(cache_key: tuple, compute_fn):
    now = time.time()
    cached = _API_CACHE.get(cache_key)
    if cached and (now - cached[0] < CACHE_TTL_SECONDS):
        return cached[1]

    # Khóa theo luồng để nếu 5 người bấm cùng 1 giây thì 4 người sau đợi kết quả của người đầu tiên
    with _CACHE_LOCK:
        cached = _API_CACHE.get(cache_key)
        if cached and (time.time() - cached[0] < CACHE_TTL_SECONDS):
            return cached[1]

        result = compute_fn()

        # Giới hạn tối đa 100 mục trong cache để không làm phình RAM theo thời gian
        if len(_API_CACHE) >= MAX_CACHE_ENTRIES:
            _API_CACHE.pop(next(iter(_API_CACHE)))

        _API_CACHE[cache_key] = (time.time(), result)
        return result


@router.get("/chart")
def get_out_spec_chart(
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
    cache_key = ("chart", process, period_type, period_value, scope)
    return _get_cached_or_compute(
        cache_key,
        lambda: OutSpecRateService.get_chart(
            process=process,
            period_type=period_type,
            period_value=period_value,
            scope=scope,
        ),
    )


@router.get("/table/list")
def get_out_spec_list(
    process: Literal["reflow", "deflux"] = Query(
        ..., description="reflow | deflux"
    ),
    period_type: Literal["month", "week", "half_year"] = Query(
        ..., description="month | week | half_year"
    ),
    period_value: str = Query(
        ..., description="Ví dụ: 2026-11 hoặc 2026-W45"
    ),
    scope: str = Query(
        default="All",
        description="All | SMT1 | SMT2 | SMT3 | Deflux1 | Deflux2 | Deflux3",
    ),
):
    try:
        cache_key = ("table_list", process, period_type, period_value, scope)
        return _get_cached_or_compute(
            cache_key,
            lambda: OutOfSpecListService.get_list(
                process=process,
                period_type=period_type,
                period_value=period_value,
                scope=scope,
            ),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
