from app.repository.ctq_monaco.upload_rate_chart_repository import UploadRateChartRepository
from app.config.ctq_monaco.reflow_deflux_line_machine_config import (
    REFLOW_LINES,
    DEFLUX_LINES,
    MACHINE_MAPPING
)
from datetime import date, datetime, timedelta

class UploadRateService:

    # =====================================================
    # RESOLVE PERIOD WINDOW (ROLLING FOR CURRENT PERIOD)
    # =====================================================

    @staticmethod
    def resolve_period_window(period_type: str, period_value: str) -> tuple[date, date, list[str]]:
        """
        Trả về (start_date, end_date_exclusive, expected_periods):
        - Nếu là kỳ hiện tại chưa kết thúc: trượt lùi về quá khứ để luôn đủ 7 ngày / 5 tuần / 6 tháng.
        - Nếu là kỳ quá khứ đã kết thúc: lấy đúng khung lịch của kỳ đó.
        """
        p_type = (period_type or "").strip().lower()
        p_val = (period_value or "").strip()
        today = date.today()

        # 1. TUẦN (Luôn đủ 7 ngày)
        if p_type == "week":
            upper_val = p_val.upper()
            if "-W" in upper_val:
                year_str, week_str = upper_val.split("-W")
                year, week = int(year_str), int(week_str)
            else:
                year = today.year
                week = int(upper_val.replace("W", ""))

            monday = date.fromisocalendar(year, week, 1)
            sunday = monday + timedelta(days=6)

            if monday <= today < sunday:
                start_d = today - timedelta(days=6)
                end_d = today
            else:
                start_d = monday
                end_d = sunday

            periods = [(start_d + timedelta(days=i)).strftime("%Y-%m-%d") for i in range(7)]
            return start_d, end_d + timedelta(days=1), periods

        # 2. THÁNG (Luôn đủ 5 tuần nếu đang ở giữa tháng hiện tại)
        if p_type == "month":
            year_str, month_str = p_val.split("-")
            year, month = int(year_str), int(month_str)
            first_day = date(year, month, 1)
            next_month = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)
            last_day = next_month - timedelta(days=1)

            last_day_week = last_day.isocalendar()[:2]
            today_week = today.isocalendar()[:2]

            if first_day <= today <= last_day and today_week != last_day_week:
                cur_monday = today - timedelta(days=today.weekday())
                start_d = cur_monday - timedelta(weeks=4)
                end_d = today
                periods = []
                for w_offset in range(4, -1, -1):
                    w_date = cur_monday - timedelta(weeks=w_offset)
                    periods.append(f"W{w_date.isocalendar()[1]:02d}")
                return start_d, end_d + timedelta(days=1), periods
            else:
                periods = []
                cur = first_day
                while cur <= last_day:
                    w_label = f"W{cur.isocalendar()[1]:02d}"
                    if w_label not in periods:
                        periods.append(w_label)
                    cur += timedelta(days=1)
                return first_day, next_month, periods

        # 3. QUÝ / 6 THÁNG (Luôn đủ 6 tháng nếu đang ở giữa kỳ hiện tại)
        if p_type == "half_year":
            year_str, half_str = p_val.upper().split("-H")
            year = int(year_str)
            if half_str not in ("1", "2"):
                raise ValueError("Invalid half_year. Expected YYYY-H1 or YYYY-H2")

            start_month = 1 if half_str == "1" else 7
            end_month = start_month + 5

            first_day = date(year, start_month, 1)
            next_half = date(year + 1, 1, 1) if half_str == "2" else date(year, 7, 1)
            last_day = next_half - timedelta(days=1)

            if first_day <= today <= last_day and today.month != end_month:
                periods = []
                y, m = today.year, today.month
                for _ in range(6):
                    periods.append(f"{y}-{m:02d}")
                    m -= 1
                    if m == 0:
                        m = 12
                        y -= 1
                periods.reverse()
                first_y, first_m = map(int, periods[0].split("-"))
                start_d = date(first_y, first_m, 1)
                return start_d, today + timedelta(days=1), periods
            else:
                periods = [f"{year}-{m:02d}" for m in range(start_month, end_month + 1)]
                return first_day, next_half, periods

        raise ValueError(f"Unsupported period_type: {period_type}")

    # =====================================================
    # OVERVIEW CARDS
    # =====================================================

    @staticmethod
    def get_overview_cards(period_type: str, period_value: str):
        where_clause = UploadRateService.build_where_clause(
            process="reflow",
            period_type=period_type,
            period_value=period_value,
            scope="All"
        )
        overall_stats, process_stats, machine_rows = UploadRateChartRepository.get_overview_cards(where_clause)

        lot_count = UploadRateChartRepository.get_lot_count(where_clause)

        total_strip = overall_stats.get("total", 0)
        uploaded_strip = overall_stats.get("uploaded", 0)
        total_rate = round((uploaded_strip / total_strip * 100), 2) if total_strip else 0

        reflow_total = process_stats.get("Reflow", {}).get("total", 0)
        reflow_uploaded = process_stats.get("Reflow", {}).get("uploaded", 0)
        reflow_rate = round((reflow_uploaded / reflow_total * 100), 2) if reflow_total else 0

        deflux_total = process_stats.get("Deflux", {}).get("total", 0)
        deflux_uploaded = process_stats.get("Deflux", {}).get("uploaded", 0)
        deflux_rate = round((deflux_uploaded / deflux_total * 100), 2) if deflux_total else 0

        machine_stats_map = {}
        active_machine_set = set()

        for m_name, process, m_total, m_uploaded in machine_rows:
            if m_total > 0:
                active_machine_set.add(m_name)
            if m_name not in machine_stats_map:
                machine_stats_map[m_name] = {"total": 0, "uploaded": 0}
            machine_stats_map[m_name]["total"] += m_total
            machine_stats_map[m_name]["uploaded"] += m_uploaded

        active_machine_names = sorted(list(active_machine_set))
        active_machines = len(active_machine_names)
        total_machines = len(MACHINE_MAPPING)

        machine_strips = []
        for m_name, info in MACHINE_MAPPING.items():
            stats = machine_stats_map.get(m_name, {"total": 0, "uploaded": 0})
            m_total = stats["total"]
            m_uploaded = stats["uploaded"]
            machine_strips.append({
                "machine_name": m_name,
                "type": info.get("type", "Unknown"),
                "line": info.get("line", "Deflux"),
                "is_active": m_total > 0,
                "total_strip": m_total,
                "upload_strip": m_uploaded,
                "rate": round((m_uploaded / m_total * 100), 2) if m_total else 0
            })

        return {
            "period_type": period_type,
            "period_value": period_value,
            "cards": {
                "total_lot": lot_count,
                "total_strip": total_strip,
                "upload_strip": uploaded_strip,
                "total_rate": total_rate,
                "reflow": {
                    "total_strip": reflow_total,
                    "upload_strip": reflow_uploaded,
                    "rate": reflow_rate
                },
                "deflux": {
                    "total_strip": deflux_total,
                    "upload_strip": deflux_uploaded,
                    "rate": deflux_rate
                },
                "active_machines": active_machines,
                "total_machines": total_machines,
                "active_machine_names": active_machine_names,
                "machine_strips": machine_strips
            }
        }

    # =====================================================
    # REFLOW / DEFLUX UPLOAD RATE CHART
    # =====================================================

    @staticmethod
    def get_table(process: str) -> str:
        return "reflow_ctq" if process.lower() == "reflow" else "deflux_ctq"

    @staticmethod
    def normalize_scope(process: str, scope: str) -> str:
        if not scope or scope.strip().lower() == "all":
            return "All"

        clean_input = scope.replace(" ", "").lower()
        lines_config = REFLOW_LINES if process.lower() == "reflow" else DEFLUX_LINES

        for line_name in lines_config.keys():
            if line_name.replace(" ", "").lower() == clean_input:
                return line_name
        return scope.strip()

    @staticmethod
    def get_target_machines(process: str, scope: str) -> list:
        lines_config = REFLOW_LINES if process.lower() == "reflow" else DEFLUX_LINES
        norm_scope = UploadRateService.normalize_scope(process, scope)

        if norm_scope == "All":
            machines = []
            for m_list in lines_config.values():
                for m in m_list:
                    if m not in machines:
                        machines.append(m)
            return machines

        return lines_config.get(norm_scope, [])

    @staticmethod
    def get_station_from_config(machine_name: str, scope: str) -> str:
        info = MACHINE_MAPPING.get(machine_name, {})
        if "station" in info:
            return info["station"]
        if "stations" in info:
            for st_code, st_line in info["stations"].items():
                if st_line.lower() == scope.strip().lower():
                    return st_code
            return "/".join(info["stations"].keys())
        return "Unknown"

    @staticmethod
    def generate_expected_periods(period_type: str, period_value: str) -> list:
        try:
            _, _, periods = UploadRateService.resolve_period_window(period_type, period_value)
            return periods
        except Exception:
            return []

    @staticmethod
    def build_where_clause(process: str, period_type: str, period_value: str, scope: str) -> str:
        conditions = ["eff_time IS NOT NULL"]
        norm_scope = UploadRateService.normalize_scope(process, scope)

        start_d, end_d_exclusive, _ = UploadRateService.resolve_period_window(period_type, period_value)
        conditions.append(
            f"eff_time >= TIMESTAMP '{start_d.isoformat()} 00:00:00' "
            f"AND eff_time < TIMESTAMP '{end_d_exclusive.isoformat()} 00:00:00'"
        )

        if norm_scope != "All":
            safe_scope = norm_scope.replace("'", "''")
            conditions.append(f"LOWER(line) = LOWER('{safe_scope}')")

        return "WHERE " + " AND ".join(conditions)

    @staticmethod
    def get_summary(process: str, period_type: str, period_value: str, scope: str = "All"):
        table = UploadRateService.get_table(process)
        where_clause = UploadRateService.build_where_clause(process, period_type, period_value, scope)

        total, uploaded = UploadRateChartRepository.get_summary(table, where_clause)
        total = int(total or 0)
        uploaded = int(uploaded or 0)

        return {
            "uploaded": uploaded,
            "total": total,
            "rate": round((uploaded / total * 100), 2) if total else 0
        }

    @staticmethod
    def get_chart(process: str, period_type: str, period_value: str, scope: str = "All"):
        norm_scope = UploadRateService.normalize_scope(process, scope)
        table = UploadRateService.get_table(process)
        where_clause = UploadRateService.build_where_clause(process, period_type, period_value, norm_scope)

        if period_type.lower() == "half_year":
            x_field = "strftime(eff_time, '%Y-%m')"
        elif period_type.lower() == "month":
            x_field = "'W' || strftime(eff_time, '%V')"
        else:
            x_field = "strftime(eff_time, '%Y-%m-%d')"

        summary = UploadRateService.get_summary(
            process=process,
            period_type=period_type,
            period_value=period_value,
            scope=norm_scope
        )
        raw_data = UploadRateChartRepository.get_chart_data(table, where_clause, x_field)

        lines_config = REFLOW_LINES if process.lower() == "reflow" else DEFLUX_LINES
        target_machines = UploadRateService.get_target_machines(process, norm_scope)

        grouped_by_period = {}
        for period, line, station, machine_name, total, uploaded in raw_data:
            if period not in grouped_by_period:
                grouped_by_period[period] = {"machines": {}, "lines": {}}

            if machine_name not in grouped_by_period[period]["machines"]:
                grouped_by_period[period]["machines"][machine_name] = {"total": 0, "uploaded": 0}
            grouped_by_period[period]["machines"][machine_name]["total"] += int(total or 0)
            grouped_by_period[period]["machines"][machine_name]["uploaded"] += int(uploaded or 0)

            if line not in grouped_by_period[period]["lines"]:
                grouped_by_period[period]["lines"][line] = {"total": 0, "uploaded": 0}
            grouped_by_period[period]["lines"][line]["total"] += int(total or 0)
            grouped_by_period[period]["lines"][line]["uploaded"] += int(uploaded or 0)

        expected_periods = UploadRateService.generate_expected_periods(period_type, period_value)
        all_periods = expected_periods if expected_periods else sorted(grouped_by_period.keys())

        target_lines = (
            list(lines_config.keys())
            if norm_scope == "All"
            else [norm_scope]
        )

        chart_items = []
        for period in all_periods:
            period_bucket = grouped_by_period.get(period, {"machines": {}, "lines": {}})

            lines_breakdown = []
            for l_name in target_lines:
                l_stats = period_bucket["lines"].get(l_name, {"total": 0, "uploaded": 0})
                l_total = l_stats["total"]
                l_uploaded = l_stats["uploaded"]
                lines_breakdown.append({
                    "line": l_name,
                    "uploaded": l_uploaded,
                    "total": l_total,
                    "rate": round((l_uploaded / l_total * 100), 2) if l_total else 0
                })

            machines_breakdown = []
            for m_name in target_machines:
                m_stats = period_bucket["machines"].get(m_name, {"total": 0, "uploaded": 0})
                m_total = m_stats["total"]
                m_uploaded = m_stats["uploaded"]
                machines_breakdown.append({
                    "machine": m_name,
                    "station": UploadRateService.get_station_from_config(m_name, norm_scope),
                    "uploaded": m_uploaded,
                    "total": m_total,
                    "rate": round((m_uploaded / m_total * 100), 2) if m_total else 0
                })

            chart_items.append({
                "period": period,
                "lines": lines_breakdown,
                "machines": machines_breakdown
            })

        return {
            "process": process,
            "period_type": period_type,
            "period_value": period_value,
            "scope": norm_scope,
            "view_mode": "by_line" if norm_scope == "All" else "by_machine",
            "summary": summary,
            "chart": chart_items
        }
