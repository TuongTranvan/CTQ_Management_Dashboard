# app/api/cpk.py

from fastapi import APIRouter, HTTPException

from app.services.ctq_monaco.cpk_service import CpkService
from app.database.connection import conn
from app.repository.ctq_monaco.cpk_repository import CpkRepository

router = APIRouter()


@router.get("/chart")
def get_cpk_chart(
    process: str, #reflow| deflux
    view_type: str, #daily | weekly
    start_date: str | None = None, #yyyy-mm-dd 
    end_date: str | None = None,
    week: str | None = None, #w46
    line: str = "All",
):
    try:
        return CpkService.get_chart(
            process=process,
            view_type=view_type,
            start_date=start_date,
            end_date=end_date,
            line=line,
            week=week,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc


@router.get("/debug")
def debug_cpk():

    table_name = "reflow_ctq_cpk"

    params = CpkRepository.get_parameter_definitions(
        table_name
    )

    return {
        "table_exists": conn.execute(
            """
            SELECT COUNT(*)
            FROM duckdb_tables()
            WHERE table_name = 'reflow_ctq_cpk'
            """
        ).fetchone()[0],

        "rows": conn.execute(
            """
            SELECT COUNT(*)
            FROM reflow_ctq_cpk
            """
        ).fetchone()[0],

        "date_range": conn.execute(
            """
            SELECT
                MIN(production_date),
                MAX(production_date)
            FROM reflow_ctq_cpk
            """
        ).fetchone(),

        "param_count": len(params),

        "first_10_params": params[:10],

        "sample_dates": conn.execute(
            """
            SELECT
                production_date,
                COUNT(*) AS qty
            FROM reflow_ctq_cpk
            GROUP BY production_date
            ORDER BY production_date DESC
            LIMIT 10
            """
        ).fetchall(),

        "sample_columns": CpkRepository.get_columns(
            table_name
        )[:50],
    }
