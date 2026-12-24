import json
from datetime import date, datetime, timedelta
from threading import Lock

from app.repository.data_storage.FPY_AVI_file_reader import FPYAVIFileReader
from app.repository.data_storage.FPY_AVI_parser import FPYAVIParser
from app.repository.data_storage.FPY_AVI_repository import FPYAVIRepository
from app.services.data_storage.FPY_AVI_email_service import FPYAVIEmailService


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
        today = date.today()
        period = (period or "daily").strip().lower()

        if period == "daily":
            selected_date = start_date or end_date or today
            try:
                selected_date = date.fromisoformat(str(selected_date))
            except (ValueError, TypeError):
                raise ValueError("Invalid date. Expected YYYY-MM-DD")
            return selected_date.isoformat(), selected_date.isoformat()

        if period == "weekly":
            if week:
                try:
                    year_str, week_str = week.strip().upper().split("-W")
                    monday = date.fromisocalendar(int(year_str), int(week_str), 1)
                except (ValueError, TypeError):
                    raise ValueError("Invalid week. Expected YYYY-Www")
            else:
                monday = today - timedelta(days=today.weekday())
            sunday = monday + timedelta(days=6)
            return monday.isoformat(), sunday.isoformat()

        if period == "monthly":
            if month:
                try:
                    first_day = datetime.strptime(month.strip(), "%Y-%m").date().replace(day=1)
                except (ValueError, TypeError):
                    raise ValueError("Invalid month. Expected YYYY-MM")
            else:
                first_day = today.replace(day=1)

            if first_day.month == 12:
                next_month = date(first_day.year + 1, 1, 1)
            else:
                next_month = date(first_day.year, first_day.month + 1, 1)

            last_day = next_month - timedelta(days=1)
            return first_day.isoformat(), last_day.isoformat()

        if period == "custom":
            if not start_date or not end_date:
                raise ValueError("start_date and end_date are required")
            try:
                start = date.fromisoformat(str(start_date))
                end = date.fromisoformat(str(end_date))
            except (ValueError, TypeError):
                raise ValueError("Invalid date format. Expected YYYY-MM-DD")
            if start > end:
                raise ValueError("start_date must be <= end_date")
            return start.isoformat(), end.isoformat()

        raise ValueError(f"Unsupported period: {period}")

    @staticmethod
    def _resolve_filters(
        period="daily",
        machine_id=None,
        folder_type=None,
        start_date=None,
        end_date=None,
        week=None,
        month=None,
    ):
        resolved_start, resolved_end = FPYAVIService.resolve_date_range(
            period=period,
            start_date=start_date,
            end_date=end_date,
            week=week,
            month=month,
        )

        resolved_machine = None
        if machine_id:
            machine = machine_id.strip()
            if machine and machine.lower() != "all":
                resolved_machine = machine

        resolved_folder = None
        if folder_type:
            f_type = folder_type.strip()
            if f_type and f_type.lower() != "all":
                resolved_folder = f_type

        return {
            "start_date": resolved_start,
            "end_date": resolved_end,
            "machine_id": resolved_machine,
            "folder_type": resolved_folder,
        }

    # =====================================================
    # SYNC NEW OR MODIFIED .LOT FILES
    # =====================================================

    @staticmethod
    def sync_new_files(machine_id=None, folder_type=None):
        if not FPYAVIService._sync_lock.acquire(blocking=False):
            return {
                "success": False,
                "status": "already_running",
                "message": "AVI synchronization is already running",
            }

        try:
            FPYAVIRepository.initialize_storage()
            file_index = FPYAVIRepository.load_file_index()

            changed_files = FPYAVIFileReader.get_changed_lot_files(
                file_index=file_index,
                machine_id=machine_id,
                folder_type=folder_type,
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
            newly_synced_lots = []

            for file_info in changed_files:
                file_path = file_info["file_path"]
                machine_name = file_info["machine_id"]
                f_type = file_info["folder_type"]

                try:
                    lot_data = FPYAVIParser.parse_lot_file(file_path)
                    if not lot_data:
                        failed_files.append({
                            "file_name": file_info["file_name"],
                            "machine_id": machine_name,
                            "folder_type": f_type,
                            "error": "Parser returned no data",
                        })
                        continue

                    if not lot_data.get("lot_number"):
                        failed_files.append({
                            "file_name": file_info["file_name"],
                            "machine_id": machine_name,
                            "folder_type": f_type,
                            "error": "Missing lot_number",
                        })
                        continue

                    passes = lot_data.get("passes") or [
                        {
                            "pass_name": "Main Summary",
                            "pass_reject_units": None,
                            "pass_total_units": None,
                            "pass_yield": None,
                        }
                    ]

                    for pass_info in passes:
                        records.append({
                            "file_name": lot_data.get("file_name"),
                            "folder_type": f_type,
                            "pass_name": pass_info.get("pass_name"),
                            "lot_number": lot_data.get("lot_number"),
                            "lot_quantity": lot_data.get("lot_quantity"),
                            "machine_id": machine_name,
                            "jobspec": lot_data.get("jobspec"),
                            "handler_pkg": lot_data.get("handler_pkg"),
                            "output_type": lot_data.get("output_type"),
                            "rescan_cycle": lot_data.get("rescan_cycle"),
                            "lot_time": lot_data.get("lot_time"),
                            "run_time": lot_data.get("run_time"),
                            "start_datetime": lot_data.get("start_datetime"),
                            "end_datetime": lot_data.get("end_datetime"),
                            "total_reject_units": lot_data.get("total_reject_units"),
                            "total_good_units": lot_data.get("total_good_units"),
                            "total_units": lot_data.get("total_units"),
                            "machine_yield": lot_data.get("machine_yield"),
                            "reject_summary_json": lot_data.get("reject_summary_json"),
                            "reject_breakdown_json": lot_data.get("reject_breakdown_json"),
                            "pass_reject_units": pass_info.get("pass_reject_units"),
                            "pass_total_units": pass_info.get("pass_total_units"),
                            "pass_yield": pass_info.get("pass_yield"),
                            "file_path": file_path,
                            "file_modified_time": file_info["file_modified_time"],
                        })

                    successful_files.append(file_info)
                    newly_synced_lots.append({
                        "lot_number": lot_data.get("lot_number"),
                        "machine_id": machine_name,
                        "folder_type": f_type,
                        "jobspec": lot_data.get("jobspec"),
                        "machine_yield": lot_data.get("machine_yield"),
                        "total_units": lot_data.get("total_units"),
                        "total_reject_units": lot_data.get("total_reject_units"),
                        "reject_breakdown_json": lot_data.get("reject_breakdown_json"),
                    })

                except Exception as exc:
                    failed_files.append({
                        "file_name": file_info["file_name"],
                        "machine_id": machine_name,
                        "folder_type": f_type,
                        "error": str(exc),
                    })

            if records:
                FPYAVIRepository.save_lot_data(records)
                FPYAVIRepository.save_file_index(successful_files)

            # Kiểm tra và gửi email cảnh báo tự động (chỉ dòng Siplet & folder LotRec < 85%)
            if newly_synced_lots:
                FPYAVIEmailService.check_and_send_low_yield_alerts(newly_synced_lots)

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
        folder_type=None,
        start_date=None,
        end_date=None,
        week=None,
        month=None,
    ):
        filters = FPYAVIService._resolve_filters(
            period=period,
            machine_id=machine_id,
            folder_type=folder_type,
            start_date=start_date,
            end_date=end_date,
            week=week,
            month=month,
        )
        row = FPYAVIRepository.get_dashboard_summary(**filters)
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
        folder_type=None,
        start_date=None,
        end_date=None,
        week=None,
        month=None,
    ):
        filters = FPYAVIService._resolve_filters(
            period=period,
            machine_id=machine_id,
            folder_type=folder_type,
            start_date=start_date,
            end_date=end_date,
            week=week,
            month=month,
        )
        rows = FPYAVIRepository.get_machine_summary(**filters)
        return [
            {
                "machine_id": row[0],
                "folder_type": row[1],
                "lot_count": row[2],
                "total_units": row[3],
                "reject_units": row[4],
                "avg_yield": row[5],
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
        folder_type=None,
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
            folder_type=folder_type,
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
                "folder_type": row[2],
                "jobspec": row[3],
                "start_datetime": row[4],
                "end_datetime": row[5],
                "lot_quantity": row[6],
                "total_units": row[7],
                "total_reject_units": row[8],
                "machine_yield": row[9],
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
        folder_type=None,
    ):
        rows = FPYAVIRepository.get_lot_detail(
            lot_number=lot_number,
            machine_id=machine_id,
            folder_type=folder_type,
        )
        if not rows:
            return None

        columns = FPYAVIRepository.get_lot_columns()
        records = [dict(zip(columns, row)) for row in rows]

        files_map = {}
        for rec in records:
            fp = rec["file_path"]
            if fp not in files_map:
                files_map[fp] = {
                    "file_name": rec.get("file_name"),
                    "folder_type": rec.get("folder_type"),
                    "lot_number": rec.get("lot_number"),
                    "lot_quantity": rec.get("lot_quantity"),
                    "machine_id": rec.get("machine_id"),
                    "jobspec": rec.get("jobspec"),
                    "handler_pkg": rec.get("handler_pkg"),
                    "output_type": rec.get("output_type"),
                    "rescan_cycle": rec.get("rescan_cycle"),
                    "lot_time": rec.get("lot_time"),
                    "run_time": rec.get("run_time"),
                    "start_datetime": rec.get("start_datetime"),
                    "end_datetime": rec.get("end_datetime"),
                    "total_reject_units": rec.get("total_reject_units"),
                    "total_good_units": rec.get("total_good_units"),
                    "total_units": rec.get("total_units"),
                    "machine_yield": rec.get("machine_yield"),
                    "reject_summary": json.loads(rec.get("reject_summary_json") or "{}"),
                    "reject_breakdown": json.loads(rec.get("reject_breakdown_json") or "{}"),
                    "passes": [],
                }

            files_map[fp]["passes"].append({
                "pass_name": rec.get("pass_name"),
                "pass_reject_units": rec.get("pass_reject_units"),
                "pass_total_units": rec.get("pass_total_units"),
                "pass_yield": rec.get("pass_yield"),
            })

        sources = list(files_map.values())
        return {
            "lot_number": lot_number,
            "sources_count": len(sources),
            "sources": sources,
        }

    # =====================================================
    # LATEST LOTS
    # =====================================================

    @staticmethod
    def get_latest_lots(
        limit=100,
        period="daily",
        machine_id=None,
        folder_type=None,
        start_date=None,
        end_date=None,
        week=None,
        month=None,
    ):
        filters = FPYAVIService._resolve_filters(
            period=period,
            machine_id=machine_id,
            folder_type=folder_type,
            start_date=start_date,
            end_date=end_date,
            week=week,
            month=month,
        )
        limit = max(1, min(int(limit), 50000))
        rows = FPYAVIRepository.get_latest_lots(limit=limit, **filters)
        return [
            {
                "lot_number": row[0],
                "machine_id": row[1],
                "folder_type": row[2],
                "start_datetime": row[3],
                "total_units": row[4],
                "total_reject_units": row[5],
                "machine_yield": row[6],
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
        folder_type=None,
        start_date=None,
        end_date=None,
        week=None,
        month=None,
    ):
        filters = FPYAVIService._resolve_filters(
            period=period,
            machine_id=machine_id,
            folder_type=folder_type,
            start_date=start_date,
            end_date=end_date,
            week=week,
            month=month,
        )
        return FPYAVIRepository.get_total_records(**filters)

    # =====================================================
    # LOTINFO-*.DAT READER (ONLY IN LotRec)
    # =====================================================

    @staticmethod
    def get_lot_info_data(machine_id=None, year_month: str | None = None):
        """
        Đọc toàn bộ dữ liệu từ file LotInfo-YYYYMM.dat trong thư mục LotRec.
        """
        files = FPYAVIFileReader.scan_lotinfo_files(machine_id=machine_id)

        if year_month:
            target_prefix = f"lotinfo-{year_month.strip()}"
            files = [
                f for f in files
                if f["file_name"].lower().startswith(target_prefix)
            ]

        all_records = []
        file_summaries = []

        for f_info in files:
            rows = FPYAVIParser.parse_lotinfo_dat_file(
                file_path=f_info["file_path"],
                machine_id=f_info["machine_id"],
            )
            all_records.extend(rows)
            file_summaries.append({
                "machine_id": f_info["machine_id"],
                "file_name": f_info["file_name"],
                "record_count": len(rows),
            })

        return {
            "total_files": len(files),
            "total_records": len(all_records),
            "files": file_summaries,
            "data": all_records,
        }
