import os
import re

from datetime import datetime
from pathlib import Path


class FPYAVIParser:

    # =====================================================
    # REGEX PATTERNS
    # =====================================================

    FILENAME_PATTERN = re.compile(
        r"(.+?)--(\d+)_(\d{8})_(\d{6})\.lot$",
        re.IGNORECASE
    )

    FIELD_PATTERN_TEMPLATE = r"(?im)^[ \t]*{field}[ \t]*:[ \t]*(.*)$"

    MACHINE_SUMMARY_PATTERN = re.compile(
        r"Total Reject units\s*:\s*(\d+).*?"
        r"Total Good units\s*:\s*(\d+).*?"
        r"Total units\s*:\s*(\d+).*?"
        r"Machine Yield\s*:\s*([\d.]+)\s*%",
        re.IGNORECASE | re.DOTALL
    )

    REJECT_SECTION_PATTERN = re.compile(
        r"^[ \t]*Reject Summary\s*-\s*"
        r"([^\r\n*]+)",
        re.IGNORECASE | re.MULTILINE
    )

    PASS_REJECT_PATTERN = re.compile(
        r"Total Reject units\s*:\s*(\d+)",
        re.IGNORECASE
    )

    PASS_TOTAL_PATTERN = re.compile(
        r"Total units\s*:\s*(\d+)",
        re.IGNORECASE
    )

    PASS_YIELD_PATTERN = re.compile(
        r"Cycle Yield\s*:\s*([\d.]+)\s*%",
        re.IGNORECASE
    )

    # =====================================================
    # HELPER FUNCTIONS
    # =====================================================

    @staticmethod
    def extract_value(
        content: str,
        field_name: str
    ):

        pattern = re.compile(
            FPYAVIParser.FIELD_PATTERN_TEMPLATE.format(
                field=re.escape(field_name)
            )
        )

        match = pattern.search(content)

        if match:
            return match.group(1).strip()

        return None

    @staticmethod
    def safe_int(value, default=0):

        try:
            return int(value)
        except (TypeError, ValueError):
            return default

    @staticmethod
    def safe_float(value, default=0.0):

        try:
            return float(value)
        except (TypeError, ValueError):
            return default

    @staticmethod
    def parse_datetime(
        date_value,
        time_value
    ):

        if not date_value or not time_value:
            return None

        try:
            return datetime.strptime(
                f"{date_value} {time_value}",
                "%m/%d/%Y %H:%M:%S"
            )

        except ValueError:
            return None

    # =====================================================
    # MACHINE SUMMARY
    # =====================================================

    @staticmethod
    def get_machine_summary(content: str):

        result = {
            "total_reject_units": 0,
            "total_good_units": 0,
            "total_units": 0,
            "machine_yield": 0.0
        }

        # Machine Summary được đọc riêng, không lấy
        # các giá trị trong Reject Summary sections.

        first_reject_section = (
            FPYAVIParser.REJECT_SECTION_PATTERN.search(
                content
            )
        )

        if first_reject_section:

            machine_content = content[
                :first_reject_section.start()
            ]

        else:

            machine_content = content

        match = (
            FPYAVIParser.MACHINE_SUMMARY_PATTERN.search(
                machine_content
            )
        )

        if not match:
            return result

        result["total_reject_units"] = int(
            match.group(1)
        )

        result["total_good_units"] = int(
            match.group(2)
        )

        result["total_units"] = int(
            match.group(3)
        )

        result["machine_yield"] = float(
            match.group(4)
        )

        return result

    # =====================================================
    # REJECT SUMMARY SECTIONS
    # =====================================================

    @staticmethod
    def get_reject_summaries(content: str):

        passes = []

        sections = list(
            FPYAVIParser.REJECT_SECTION_PATTERN.finditer(
                content
            )
        )

        for index, section_match in enumerate(sections):

            pass_name = (
                section_match.group(1).strip()
            )

            section_start = section_match.end()

            if index + 1 < len(sections):

                section_end = (
                    sections[index + 1].start()
                )

            else:

                section_end = len(content)

            section_content = content[
                section_start:section_end
            ]

            reject_match = (
                FPYAVIParser.PASS_REJECT_PATTERN.search(
                    section_content
                )
            )

            total_match = (
                FPYAVIParser.PASS_TOTAL_PATTERN.search(
                    section_content
                )
            )

            yield_match = (
                FPYAVIParser.PASS_YIELD_PATTERN.search(
                    section_content
                )
            )

            if not all([
                reject_match,
                total_match,
                yield_match
            ]):
                continue

            passes.append({
                "pass_name": pass_name,

                "pass_reject_units": int(
                    reject_match.group(1)
                ),

                "pass_total_units": int(
                    total_match.group(1)
                ),

                "pass_yield": float(
                    yield_match.group(1)
                )
            })

        return passes

    # =====================================================
    # PARSE FILE
    # =====================================================

    @staticmethod
    def parse_file(file_path: str):

        try:

            path = Path(file_path)

            # READ ONLY
            with path.open(
                "r",
                encoding="utf-8",
                errors="replace"
            ) as file:

                content = file.read()

            file_name = path.name

            # =============================================
            # FILE NAME INFORMATION
            # =============================================

            lot_number = None
            package_type = None
            lot_file_datetime = None

            filename_match = (
                FPYAVIParser.FILENAME_PATTERN.match(
                    file_name
                )
            )

            if filename_match:

                lot_number = filename_match.group(1)

                package_type = filename_match.group(2)

                date_part = filename_match.group(3)

                time_part = filename_match.group(4)

                try:

                    lot_file_datetime = (
                        datetime.strptime(
                            f"{date_part}{time_part}",
                            "%Y%m%d%H%M%S"
                        )
                    )

                except ValueError:
                    pass

            # =============================================
            # HEADER INFORMATION
            # =============================================

            machine_id = FPYAVIParser.extract_value(
                content,
                "Machine ID"
            )

            jobspec = FPYAVIParser.extract_value(
                content,
                "JobSpec"
            )

            handler_pkg = FPYAVIParser.extract_value(
                content,
                "Handler Pkg"
            )

            rescan_cycle = FPYAVIParser.extract_value(
                content,
                "Num. of Rescan Cycle"
            )

            lot_time = FPYAVIParser.extract_value(
                content,
                "Lot Time(Min)"
            )

            run_time = FPYAVIParser.extract_value(
                content,
                "Run Time(Min)"
            )

            start_date = FPYAVIParser.extract_value(
                content,
                "Start Date"
            )

            start_time = FPYAVIParser.extract_value(
                content,
                "Start Time"
            )

            end_date = FPYAVIParser.extract_value(
                content,
                "End Date"
            )

            end_time = FPYAVIParser.extract_value(
                content,
                "End Time"
            )

            # =============================================
            # DATE TIME
            # =============================================

            start_datetime = (
                FPYAVIParser.parse_datetime(
                    start_date,
                    start_time
                )
            )

            end_datetime = (
                FPYAVIParser.parse_datetime(
                    end_date,
                    end_time
                )
            )

            # =============================================
            # MACHINE SUMMARY
            # =============================================

            machine_summary = (
                FPYAVIParser.get_machine_summary(
                    content
                )
            )

            # =============================================
            # REJECT SUMMARY
            # =============================================

            passes = (
                FPYAVIParser.get_reject_summaries(
                    content
                )
            )

            # =============================================
            # FILE METADATA
            # =============================================

            file_stat = path.stat()

            file_modified_time = (
                datetime.fromtimestamp(
                    file_stat.st_mtime
                )
            )

            # =============================================
            # RETURN
            # =============================================

            return {

                "file_name": file_name,

                "file_path": str(path),

                "file_modified_time":
                    file_modified_time,

                "file_size": file_stat.st_size,

                "lot_number": lot_number,

                "package_type": package_type,

                "lot_file_datetime":
                    lot_file_datetime,

                "machine_id": machine_id,

                "jobspec": jobspec,

                "handler_pkg": handler_pkg,

                "rescan_cycle":
                    FPYAVIParser.safe_int(
                        rescan_cycle
                    ),

                "lot_time":
                    FPYAVIParser.safe_float(
                        lot_time
                    ),

                "run_time":
                    FPYAVIParser.safe_float(
                        run_time
                    ),

                "start_datetime":
                    start_datetime,

                "end_datetime":
                    end_datetime,

                "total_reject_units":
                    machine_summary[
                        "total_reject_units"
                    ],

                "total_good_units":
                    machine_summary[
                        "total_good_units"
                    ],

                "total_units":
                    machine_summary[
                        "total_units"
                    ],

                "machine_yield":
                    machine_summary[
                        "machine_yield"
                    ],

                "passes": passes
            }

        except Exception as ex:

            print(
                f"FPY AVI Parse Error: "
                f"{file_path} - {ex}"
            )

            return None