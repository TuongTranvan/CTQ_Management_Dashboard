from fastapi import APIRouter, Query
from app.repository.spi.spi_repository import SPIRepository

router = APIRouter(prefix="/api/spi", tags=["SPI Dashboard"])

@router.get("/filters")
def get_spi_filters():
    return SPIRepository.get_filter_options()

@router.get("/summary-trend")
def get_spi_summary_trend(
    start_date: str | None = Query(None),
    end_date: str | None = Query(None),
    line: str | None = Query("ALL"),
    machine: str | None = Query("ALL"),
    model: str | None = Query("ALL"),
    lane: str | None = Query("ALL"),
    lot: str | None = Query(None),
):
    return SPIRepository.get_summary_and_trend(
        start_date=start_date,
        end_date=end_date,
        line=line,
        machine=machine,
        model=model,
        lane=lane,
        lot=lot,
    )

@router.get("/pareto")
def get_spi_pareto(
    start_date: str | None = Query(None),
    end_date: str | None = Query(None),
    line: str | None = Query("ALL"),
    machine: str | None = Query("ALL"),
    model: str | None = Query("ALL"),
    lane: str | None = Query("ALL"),
    lot: str | None = Query(None),
):
    return SPIRepository.get_pareto_charts(
        start_date=start_date,
        end_date=end_date,
        line=line,
        machine=machine,
        model=model,
        lane=lane,
        lot=lot,
    )

@router.get("/pareto/drilldown")
def get_spi_pareto_drilldown(
    kind: str = Query(..., pattern="^(defect|component)$"),
    target: str = Query(...),
    start_date: str | None = Query(None),
    end_date: str | None = Query(None),
    line: str | None = Query("ALL"),
    machine: str | None = Query("ALL"),
    model: str | None = Query("ALL"),
    lane: str | None = Query("ALL"),
    lot: str | None = Query(None),
):
    return SPIRepository.get_pareto_drilldown(
        kind=kind,
        target_value=target,
        start_date=start_date,
        end_date=end_date,
        line=line,
        machine=machine,
        model=model,
        lane=lane,
        lot=lot,
    )

@router.get("/defects")
def get_spi_defect_details(
    start_date: str | None = Query(None),
    end_date: str | None = Query(None),
    line: str | None = Query("ALL"),
    machine: str | None = Query("ALL"),
    model: str | None = Query("ALL"),
    lane: str | None = Query("ALL"),
    lot: str | None = Query(None),
    defect_type: str | None = Query("ALL"),
    comp_id: str | None = Query(None),
    search: str | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
):
    return SPIRepository.get_defect_details(
        start_date=start_date,
        end_date=end_date,
        line=line,
        machine=machine,
        model=model,
        lane=lane,
        lot=lot,
        defect_type=defect_type,
        comp_id=comp_id,
        search=search,
        page=page,
        page_size=page_size,
    )
