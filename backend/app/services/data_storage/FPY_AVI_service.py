from datetime import date, datetime, timedelta
from threading import Lock

from app.repository.data_storage.FPY_AVI_file_reader import (
    FPYAVIFileReader,
)

from app.repository.data_storage.FPY_AVI_parser import (
    FPYAVIParser,
)

from app.repository.data_storage.FPY_AVI_repository import (
    FPYAVIRepository,
)


class FPYAVIService:

    _sync_lock = Lock()

    # =====================================================
    # DATE FILTER
    # =====================================================

    @staticmethod
    def resolve_date_range(
        period="daily",
        start_date=None,
        end_date=None,
        week=None,
        month=None,
    ):
        """
        Convert period selection into start_date/end_date.

        Supported periods:
            daily   - Today or selected date
            weekly  - Selected ISO week
            monthly - Selected month
            custom  - Selected date range

        Default:
            Today
        """

        today = date.today()

        period = (period or "daily").strip().lower()

        # =============================================
        # DAILY
        # =============================================

        if period == "daily":

            selected_date = start_date or end_date

            if selected_date is None:
                selected_date = today

            try:
                selected_date = date.fromisoformat(
                    str(selected_date)
                )

            except (ValueError, TypeError):
                raise ValueError(
                    "Invalid date. Expected YYYY-MM-DD"
                )

            return (
                selected_date.isoformat(),
                selected_date.isoformat(),
            )

        # =============================================
        # WEEKLY
        # =============================================

        if period == "weekly":

            if week:

                try:
                    year_str, week_str = (
                        week.strip().upper().split("-W")
                    )

                    year = int(year_str)
                    week_number = int(week_str)

                    monday = date.fromisocalendar(
                        year,
                        week_number,
                        1,
                    )

                except (ValueError, TypeError):
                    raise ValueError(
                        "Invalid week. Expected YYYY-Www"
                    )

            else:
                monday = today - timedelta(
                    days=today.weekday()
                )

            sunday = monday + timedelta(days=6)

            return (
                monday.isoformat(),
                sunday.isoformat(),
            )

        # =============================================
        # MONTHLY
        # =============================================

        if period == "monthly":

            if month:

                try:
                    first_day = date.strptime(
                        month.strip(),
                        "%Y-%m"
                    )

                except AttributeError:
                    try:
                        first_day = datetime.strptime(
                            month.strip(),
                            "%Y-%m"
                        ).date()

                    except (ValueError, TypeError):
                        raise ValueError(
                            "Invalid month. Expected YYYY-MM"
                        )

                except (ValueError, TypeError):
                    raise ValueError(
                        "Invalid month. Expected YYYY-MM"
                    )

                first_day = first_day.replace(day=1)

            else:
                first_day = today.replace(day=1)

            if first_day.month == 12:

                next_month = date(
                    first_day.year + 1,
                    1,
                    1,
                )

            else:
                next_month = date(
                    first_day.year,
                    first_day.month + 1,
                    1,
                )

            last_day = next_month - timedelta(days=1)

            return (
                first_day.isoformat(),
                last_day.isoformat(),
            )

        # =============================================
        # CUSTOM DATE RANGE
        # =============================================

        if period == "custom":

            if not start_date or not end_date:
                raise ValueError(
                    "start_date and end_date are required"
                )

            try:
                start = date.fromisoformat(
                    str(start_date)
                )

                end = date.fromisoformat(
                    str(end_date)
                )

            except (ValueError, TypeError):
                raise ValueError(
                    "Invalid date format. Expected YYYY-MM-DD"
                )

            if start > end:
                raise ValueError(
                    "start_date must be <= end_date"
                )

            return (
                start.isoformat(),
                end.isoformat(),
            )

        raise ValueError(
            f"Unsupported period: {period}"
        )

    # =====================================================
    # FILTER HELPER
    # =====================================================

    @staticmethod
    def _resolve_filters(
        period="daily",
        machine_id=None,
        start_date=None,
        end_date=None,
        week=None,
        month=None,
    ):

        resolved_start, resolved_end = (
            FPYAVIService.resolve_date_range(
                period=period,
                start_date=start_date,
                end_date=end_date,
                week=week,
                month=month,
            )
        )

        resolved_machine = None

        if machine_id:
            machine = machine_id.strip()

            if machine and machine.lower() != "all":
                resolved_machine = machine

        return {
            "start_date": resolved_start,
            "end_date": resolved_end,
            "machine_id": resolved_machine,
        }

    # =====================================================
    # SYNC NEW OR MODIFIED AVI FILES
    # =====================================================

    @staticmethod
    def sync_new_files(machine_id=None):
        """
        Incremental synchronization.

        Share Folder -> Parser -> Parquet

        Only new or modified files are parsed.

        Source files are read-only.
        """

        if not FPYAVIService._sync_lock.acquire(
            blocking=False
        ):
            return {
                "success": False,
                "status": "already_running",
                "message": "AVI synchronization is already running",
            }

        try:

            FPYAVIRepository.initialize_storage()

            file_index = (
                FPYAVIRepository.load_file_index()
            )

            changed_files = (
                FPYAVIFileReader.get_changed_files(
                    file_index=file_index,
                    machine_id=machine_id,
                )
            )

            total_changed = len(changed_files)

            if not changed_files:
                return {
                    "success": True,
                    "status": "completed",
                    "total_changed_files": 0,
                    "imported_files": 0,
                    "failed_files": 0,
                    "imported_records": 0,
                    "failed_details": [],
                }

            records = []
            successful_files = []
            failed_files = []

            # =============================================
            # PARSE CHANGED FILES
            # =============================================

            for file_info in changed_files:

                file_path = file_info["file_path"]
                machine_name = file_info["machine_id"]

                try:

                    lot_data = FPYAVIParser.parse_file(
                        file_path
                    )

                    if not lot_data:
                        failed_files.append({
                            "file_name": file_info["file_name"],
                            "machine_id": machine_name,
                            "error": "Parser returned no data",
                        })
                        continue

                    # =====================================
                    # VALIDATE LOT
                    # =====================================

                    if not lot_data.get("lot_number"):
                        failed_files.append({
                            "file_name": file_info["file_name"],
                            "machine_id": machine_name,
                            "error": "Missing lot_number",
                        })
                        continue

                    # Machine identity comes from the
                    # configured Share Folder.

                    lot_data["machine_id"] = machine_name

                    lot_data["file_path"] = file_path

                    lot_data["file_modified_time"] = (
                        file_info["file_modified_time"]
                    )

                    # =====================================
                    # PASS DATA
                    # =====================================

                    passes = lot_data.get("passes") or []

                    if not passes:
                        passes = [{
                            "pass_name": "No Pass Data",
                            "pass_reject_units": None,
                            "pass_total_units": None,
                            "pass_yield": None,
                        }]

                    file_records = []

                    for pass_info in passes:

                        file_records.append({
                            "file_name": lot_data.get("file_name"),
                            "pass_name": pass_info.get("pass_name"),
                            "lot_number": lot_data.get("lot_number"),
                            "machine_id": lot_data.get("machine_id"),
                            "jobspec": lot_data.get("jobspec"),
                            "handler_pkg": lot_data.get("handler_pkg"),
                            "rescan_cycle": lot_data.get("rescan_cycle"),
                            "lot_time": lot_data.get("lot_time"),
                            "run_time": lot_data.get("run_time"),
                            "start_datetime": lot_data.get("start_datetime"),
                            "end_datetime": lot_data.get("end_datetime"),
                            "total_reject_units": lot_data.get(
                                "total_reject_units"
                            ),
                            "total_good_units": lot_data.get(
                                "total_good_units"
                            ),
                            "total_units": lot_data.get("total_units"),
                            "machine_yield": lot_data.get("machine_yield"),
                            "pass_reject_units": pass_info.get(
                                "pass_reject_units"
                            ),
                            "pass_total_units": pass_info.get(
                                "pass_total_units"
                            ),
                            "pass_yield": pass_info.get("pass_yield"),
                            "file_path": file_path,
                            "file_modified_time": lot_data.get(
                                "file_modified_time"
                            ),
                        })

                    records.extend(file_records)

                    successful_files.append(file_info)

                except Exception as exc:

                    failed_files.append({
                        "file_name": file_info["file_name"],
                        "machine_id": machine_name,
                        "error": str(exc),
                    })

            # =============================================
            # SAVE PARQUET
            # =============================================

            if records:

                FPYAVIRepository.save_lot_data(
                    records
                )

                # Update index only after Lot data
                # has been saved successfully.

                FPYAVIRepository.save_file_index(
                    successful_files
                )

            return {
                "success": True,
                "status": "completed",
                "total_changed_files": total_changed,
                "imported_files": len(successful_files),
                "failed_files": len(failed_files),
                "imported_records": len(records),
                "failed_details": failed_files[:20],
            }

        except Exception as exc:

            return {
                "success": False,
                "status": "error",
                "message": str(exc),
            }

        finally:
            FPYAVIService._sync_lock.release()

    # =====================================================
    # DASHBOARD SUMMARY
    # =====================================================

    @staticmethod
    def get_dashboard_summary(
        period="daily",
        machine_id=None,
        start_date=None,
        end_date=None,
        week=None,
        month=None,
    ):

        filters = FPYAVIService._resolve_filters(
            period=period,
            machine_id=machine_id,
            start_date=start_date,
            end_date=end_date,
            week=week,
            month=month,
        )

        row = FPYAVIRepository.get_dashboard_summary(
            **filters
        )

        return {
            "total_lots": row[0],
            "total_machines": row[1],
            "total_units": row[2],
            "total_reject_units": row[3],
            "avg_yield": row[4],
        }

    # =====================================================
    # MACHINE SUMMARY
    # =====================================================

    @staticmethod
    def get_machine_summary(
        period="daily",
        machine_id=None,
        start_date=None,
        end_date=None,
        week=None,
        month=None,
    ):

        filters = FPYAVIService._resolve_filters(
            period=period,
            machine_id=machine_id,
            start_date=start_date,
            end_date=end_date,
            week=week,
            month=month,
        )

        rows = FPYAVIRepository.get_machine_summary(
            **filters
        )

        return [
            {
                "machine_id": row[0],
                "lot_count": row[1],
                "total_units": row[2],
                "reject_units": row[3],
                "avg_yield": row[4],
            }
            for row in rows
        ]

    # =====================================================
    # LOT LIST
    # =====================================================

    @staticmethod
    def get_lot_list(
        period="daily",
        machine_id=None,
        start_date=None,
        end_date=None,
        week=None,
        month=None,
        limit=100,
        offset=0,
    ):

        filters = FPYAVIService._resolve_filters(
            period=period,
            machine_id=machine_id,
            start_date=start_date,
            end_date=end_date,
            week=week,
            month=month,
        )

        rows = FPYAVIRepository.get_lot_list(
            **filters,
            limit=limit,
            offset=offset,
        )

        return [
            {
                "lot_number": row[0],
                "machine_id": row[1],
                "jobspec": row[2],
                "start_datetime": row[3],
                "end_datetime": row[4],
                "total_units": row[5],
                "total_reject_units": row[6],
                "machine_yield": row[7],
            }
            for row in rows
        ]

    # =====================================================
    # LOT DETAIL
    # =====================================================

    @staticmethod
    def get_lot_detail(
        lot_number: str,
        machine_id=None,
    ):

        rows = FPYAVIRepository.get_lot_detail(
            lot_number=lot_number,
            machine_id=machine_id,
        )

        if not rows:
            return None

        columns = FPYAVIRepository.get_lot_columns()

        records = [
            dict(zip(columns, row))
            for row in rows
        ]

        first_record = records[0]

        return {
            "file_name": first_record.get("file_name"),
            "lot_number": first_record.get("lot_number"),
            "machine_id": first_record.get("machine_id"),
            "jobspec": first_record.get("jobspec"),
            "handler_pkg": first_record.get("handler_pkg"),
            "rescan_cycle": first_record.get("rescan_cycle"),
            "lot_time": first_record.get("lot_time"),
            "run_time": first_record.get("run_time"),
            "start_datetime": first_record.get("start_datetime"),
            "end_datetime": first_record.get("end_datetime"),
            "total_reject_units": first_record.get(
                "total_reject_units"
            ),
            "total_good_units": first_record.get(
                "total_good_units"
            ),
            "total_units": first_record.get("total_units"),
            "machine_yield": first_record.get("machine_yield"),
            "passes": [
                {
                    "pass_name": record.get("pass_name"),
                    "pass_reject_units": record.get(
                        "pass_reject_units"
                    ),
                    "pass_total_units": record.get(
                        "pass_total_units"
                    ),
                    "pass_yield": record.get("pass_yield"),
                }
                for record in records
            ],
        }

    # =====================================================
    # LATEST LOTS
    # =====================================================

    @staticmethod
    def get_latest_lots(
        limit=100,
        period="daily",
        machine_id=None,
        start_date=None,
        end_date=None,
        week=None,
        month=None,
    ):

        filters = FPYAVIService._resolve_filters(
            period=period,
            machine_id=machine_id,
            start_date=start_date,
            end_date=end_date,
            week=week,
            month=month,
        )

        limit = max(
            1,
            min(int(limit), 1000)
        )

        rows = FPYAVIRepository.get_latest_lots(
            limit=limit,
            **filters,
        )

        return [
            {
                "lot_number": row[0],
                "machine_id": row[1],
                "start_datetime": row[2],
                "total_units": row[3],
                "total_reject_units": row[4],
                "machine_yield": row[5],
            }
            for row in rows
        ]

    # =====================================================
    # TOTAL RECORDS
    # =====================================================

    @staticmethod
    def get_total_records(
        period="daily",
        machine_id=None,
        start_date=None,
        end_date=None,
        week=None,
        month=None,
    ):

        filters = FPYAVIService._resolve_filters(
            period=period,
            machine_id=machine_id,
            start_date=start_date,
            end_date=end_date,
            week=week,
            month=month,
        )

        return FPYAVIRepository.get_total_records(
            **filters
        )
