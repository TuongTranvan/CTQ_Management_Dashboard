import math
from collections import defaultdict
from datetime import datetime, timedelta
from app.repository.ctq_monaco.cpk_repository import CpkRepository


class CpkService:
    BASELINE = 1.33

    @staticmethod
    def _resolve_date_range(
        view_type: str,
        start_date: str | None = None,
        end_date: str | None = None,
        week: str | None = None,
    ) -> tuple[str, str]:
        if view_type.strip().lower() == "weekly":
            token = (week or start_date or "").strip().upper()
            if "W" in token:
                if "-W" in token:
                    year_str, week_str = token.split("-W", 1)
                    year, week_num = int(year_str), int(week_str)
                else:
                    year = datetime.now().year
                    week_num = int(token.replace("W", ""))

                monday = datetime.fromisocalendar(year, week_num, 1).date()
                sunday = monday + timedelta(days=6)
                return monday.isoformat(), sunday.isoformat()

            if start_date:
                base_dt = datetime.strptime(
                    start_date.strip()[:10], "%Y-%m-%d"
                ).date()
                monday = base_dt - timedelta(days=base_dt.weekday())
                sunday = monday + timedelta(days=6)
                return monday.isoformat(), sunday.isoformat()

        if not start_date:
            raise ValueError("start_date is required")

        resolved_start = start_date.strip()[:10]
        resolved_end = (end_date or start_date).strip()[:10]
        return resolved_start, resolved_end

    @staticmethod
    def get_chart(
        process: str,
        view_type: str,
        start_date: str | None = None,
        end_date: str | None = None,
        line: str = "All",
        week: str | None = None,
    ) -> dict:
        resolved_start, resolved_end = CpkService._resolve_date_range(
            view_type=view_type,
            start_date=start_date,
            end_date=end_date,
            week=week,
        )

        table_name = CpkRepository.get_table(process)
        parameters = CpkRepository.get_parameter_definitions(table_name)

        daily_cpk_map = CpkRepository.get_daily_cpk_batch(
            table_name=table_name,
            parameters=parameters,
            start_date=resolved_start,
            end_date=resolved_end,
            line=line,
        )

        chart = []
        by_date_map: dict[str, list[dict]] = defaultdict(list)

        for parameter_info in parameters:
            parameter = parameter_info["parameter"]
            rows = daily_cpk_map.get(parameter, [])
            if not rows:
                continue

            points = []
            cpk_values = []

            for period, cpk in rows:
                if cpk is None:
                    continue

                raw_val = float(cpk)
                if not math.isfinite(raw_val):
                    continue

                cpk_val = round(raw_val, 4)
                period_str = str(period)

                points.append({"period": period_str, "cpk": cpk_val})
                cpk_values.append(cpk_val)

                # Gom dữ liệu theo từng ngày để xếp hạng Top 5 của ngày đó
                by_date_map[period_str].append(
                    {"parameter": parameter, "cpk": cpk_val}
                )

            if not cpk_values:
                continue

            avg_cpk = round(sum(cpk_values) / len(cpk_values), 4)
            chart.append(
                {
                    "parameter": parameter,
                    "avg_cpk": avg_cpk,
                    "points": points,
                }
            )

        # Top 5 parameter có Avg CPK thấp nhất trong khoảng ngày

        chart.sort(
            key=lambda x: x["avg_cpk"]
        )

        chart = chart[:5]

        top5_parameters = {
            item["parameter"]
            for item in chart
        }

        # 2. Top 5 parameter có CPK cao nhất theo TỪNG NGÀY
        daily_top5 = []

        for date_str in sorted(by_date_map.keys()):

            filtered_items = [
                item
                for item in by_date_map[date_str]
                if item["parameter"] in top5_parameters
            ]

            filtered_items.sort(
                key=lambda x: x["cpk"]
            )

            daily_top5.append(
                {
                    "date": date_str,
                    "top5": filtered_items,
                }
            )

        summary_cpk = None
        if chart:
            summary_cpk = round(
                sum(item["avg_cpk"] for item in chart) / len(chart), 2
            )

        return {
            "process": process,
            "view_type": view_type,
            "start_date": resolved_start,
            "end_date": resolved_end,
            "line": line,
            "baseline": CpkService.BASELINE,
            "summary_cpk": summary_cpk,
            "chart": chart,            # Top 5 trung bình cả khoảng ngày (vẽ biểu đồ đường)
            "daily_top5": daily_top5,  # Top 5 của từng ngày trong khoảng ngày đó
        }
