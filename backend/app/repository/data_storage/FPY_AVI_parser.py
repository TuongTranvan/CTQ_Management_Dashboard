import csv
import json
import re
from datetime import datetime
from pathlib import Path


class FPYAVIParser:

    FILENAME_PATTERN = re.compile(
        r"^(.+?)--(\d+)_(\d{8})_(\d{6})\.lot$",
        re.IGNORECASE,
    )

    FIELD_PATTERN_TEMPLATE = r"(?im)^[ \t]*{field}[ \t]*:[ \t]*(.*)$"

    # Nhận diện các section ***Title***
    SECTION_HEADER_PATTERN = re.compile(
        r"^\*{5,}\s*([^\*\r\n]+?)\s*\*{5,}\s*$",
        re.MULTILINE,
    )

    MACHINE_SUMMARY_TOTALS_PATTERN = re.compile(
        r"Total Reject units\s*:\s*(\d+).*?"
        r"Total Good units\s*:\s*(\d+).*?"
        r"Total units\s*:\s*(\d+).*?"
        r"Machine Yield\s*:\s*([\d.]+)\s*%",
        re.IGNORECASE | re.DOTALL,
    )

    PASS_REJECT_PATTERN = re.compile(r"Total Reject units\s*:\s*(\d+)", re.IGNORECASE)
    PASS_TOTAL_PATTERN = re.compile(r"Total units\s*:\s*(\d+)", re.IGNORECASE)
    PASS_YIELD_PATTERN = re.compile(r"Cycle Yield\s*:\s*([\d.]+)\s*%", re.IGNORECASE)

    # =====================================================
    # HELPERS
    # =====================================================

    @staticmethod
    def extract_value(content: str, field_name: str):
        pattern = re.compile(
            FPYAVIParser.FIELD_PATTERN_TEMPLATE.format(field=re.escape(field_name))
        )
        match = pattern.search(content)
        return match.group(1).strip() if match else None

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
    def parse_datetime(date_value, time_value):
        if not date_value or not time_value:
            return None
        try:
            return datetime.strptime(f"{date_value} {time_value}", "%m/%d/%Y %H:%M:%S")
        except ValueError:
            return None

    @staticmethod
    def _split_sections(content: str) -> list[tuple[str, str]]:
        """
        Tách nội dung file .lot thành danh sách (section_title, section_body)
        dựa trên các dòng phân cách *****Title*****.
        """
        headers = list(FPYAVIParser.SECTION_HEADER_PATTERN.finditer(content))
        sections = []
        for idx, match in enumerate(headers):
            title = match.group(1).strip()
            start = match.end()
            end = headers[idx + 1].start() if idx + 1 < len(headers) else len(content)
            sections.append((title, content[start:end]))
        return sections

    # =====================================================
    # PARSE REJECT SUMMARY (MAIN)
    # =====================================================

    @staticmethod
    def parse_main_reject_summary(section_body: str) -> dict:
        """
        Lấy toàn bộ các trường trong phần Reject Summary chính
        và 4 trường tổng kết bên dưới dấu ===.
        """
        items = {}
        parts = re.split(r"={10,}", section_body)
        items_block = parts[0] if parts else ""

        for line in items_block.splitlines():
            line = line.strip()
            if not line or ":" not in line:
                continue
            key, val = line.split(":", 1)
            key = key.strip()
            val = val.strip()
            if key:
                items[key] = FPYAVIParser.safe_int(val, val)

        totals = {
            "total_reject_units": 0,
            "total_good_units": 0,
            "total_units": 0,
            "machine_yield": 0.0,
        }
        match = FPYAVIParser.MACHINE_SUMMARY_TOTALS_PATTERN.search(section_body)
        if match:
            totals["total_reject_units"] = int(match.group(1))
            totals["total_good_units"] = int(match.group(2))
            totals["total_units"] = int(match.group(3))
            totals["machine_yield"] = float(match.group(4))

        return {
            "summary_items": items,
            **totals,
        }

    # =====================================================
    # PARSE REJECT BREAK DOWN (STRICTLY BOUNDED)
    # =====================================================

    @staticmethod
    def parse_reject_breakdown(section_body: str) -> dict:
        """
        Chỉ lấy dữ liệu nằm bên trong section Reject Break Down.
        Không đọc vượt ra ngoài section này.
        """
        breakdown = {}
        current_category = "General"

        for raw_line in section_body.splitlines():
            line = raw_line.strip()
            if not line:
                continue

            # Dòng phân nhóm con: -----Bottom Vision-----
            cat_match = re.match(r"^-{3,}\s*([^-]+?)\s*-{3,}$", line)
            if cat_match:
                current_category = cat_match.group(1).strip()
                breakdown.setdefault(current_category, {})
                continue

            if ":" in line:
                defect_name, count_str = line.rsplit(":", 1)
                defect_name = defect_name.strip()
                count_val = FPYAVIParser.safe_int(count_str.strip(), None)
                if defect_name and count_val is not None:
                    breakdown.setdefault(current_category, {})
                    breakdown[current_category][defect_name] = count_val

        return breakdown

    # =====================================================
    # PARSE .LOT FILE
    # =====================================================

    @staticmethod
    def parse_lot_file(file_path: str):
        try:
            path = Path(file_path)
            with path.open("r", encoding="utf-8", errors="replace") as f:
                content = f.read()

            file_name = path.name
            lot_number_from_file = None
            process_code = None
            lot_file_datetime = None

            fn_match = FPYAVIParser.FILENAME_PATTERN.match(file_name)
            if fn_match:
                lot_number_from_file = fn_match.group(1).strip()
                process_code = fn_match.group(2).strip()
                try:
                    lot_file_datetime = datetime.strptime(
                        f"{fn_match.group(3)}{fn_match.group(4)}",
                        "%Y%m%d%H%M%S",
                    )
                except ValueError:
                    pass

            # Header fields (Ưu tiên giá trị trong Performance Data, fallback tên file)
            lot_number = (
                FPYAVIParser.extract_value(content, "Lot Number")
                or lot_number_from_file
            )
            lot_quantity = FPYAVIParser.safe_int(
                FPYAVIParser.extract_value(content, "Lot Quantity")
            )
            machine_id = FPYAVIParser.extract_value(content, "Machine ID")
            jobspec = FPYAVIParser.extract_value(content, "JobSpec")
            handler_pkg = FPYAVIParser.extract_value(content, "Handler Pkg")
            output_type = FPYAVIParser.extract_value(content, "Output Type")
            rescan_cycle = FPYAVIParser.safe_int(
                FPYAVIParser.extract_value(content, "Num. of Rescan Cycle")
            )
            lot_time = FPYAVIParser.safe_float(
                FPYAVIParser.extract_value(content, "Lot Time(Min)")
            )
            run_time = FPYAVIParser.safe_float(
                FPYAVIParser.extract_value(content, "Run Time(Min)")
            )
            start_datetime = FPYAVIParser.parse_datetime(
                FPYAVIParser.extract_value(content, "Start Date"),
                FPYAVIParser.extract_value(content, "Start Time"),
            )
            end_datetime = FPYAVIParser.parse_datetime(
                FPYAVIParser.extract_value(content, "End Date"),
                FPYAVIParser.extract_value(content, "End Time"),
            )

            # Tách sections để đảm bảo không đọc lấn vùng
            sections = FPYAVIParser._split_sections(content)

            main_summary = {
                "summary_items": {},
                "total_reject_units": 0,
                "total_good_units": 0,
                "total_units": 0,
                "machine_yield": 0.0,
            }
            reject_breakdown = {}
            passes = []

            for title, body in sections:
                title_lower = title.lower()

                if title_lower == "reject summary":
                    main_summary = FPYAVIParser.parse_main_reject_summary(body)

                elif title_lower == "reject break down":
                    reject_breakdown = FPYAVIParser.parse_reject_breakdown(body)

                elif title_lower.startswith("reject summary -"):
                    pass_name = title.split("-", 1)[1].strip()
                    r_match = FPYAVIParser.PASS_REJECT_PATTERN.search(body)
                    t_match = FPYAVIParser.PASS_TOTAL_PATTERN.search(body)
                    y_match = FPYAVIParser.PASS_YIELD_PATTERN.search(body)
                    if r_match and t_match and y_match:
                        passes.append({
                            "pass_name": pass_name,
                            "pass_reject_units": int(r_match.group(1)),
                            "pass_total_units": int(t_match.group(1)),
                            "pass_yield": float(y_match.group(1)),
                        })

            file_stat = path.stat()

            return {
                "file_name": file_name,
                "file_path": str(path),
                "file_modified_time": datetime.fromtimestamp(file_stat.st_mtime),
                "file_size": file_stat.st_size,
                "lot_number": lot_number,
                "process_code": process_code,
                "lot_file_datetime": lot_file_datetime,
                "lot_quantity": lot_quantity,
                "machine_id": machine_id,
                "jobspec": jobspec,
                "handler_pkg": handler_pkg,
                "output_type": output_type,
                "rescan_cycle": rescan_cycle,
                "lot_time": lot_time,
                "run_time": run_time,
                "start_datetime": start_datetime,
                "end_datetime": end_datetime,
                "total_reject_units": main_summary["total_reject_units"],
                "total_good_units": main_summary["total_good_units"],
                "total_units": main_summary["total_units"],
                "machine_yield": main_summary["machine_yield"],
                "reject_summary_json": json.dumps(
                    main_summary["summary_items"], ensure_ascii=False
                ),
                "reject_breakdown_json": json.dumps(
                    reject_breakdown, ensure_ascii=False
                ),
                "passes": passes,
            }

        except Exception as ex:
            print(f"FPY AVI Parse Error: {file_path} - {ex}")
            return None

    # =====================================================
    # PARSE LotInfo-YYYYMM.dat FILE
    # =====================================================

    @staticmethod
    def parse_lotinfo_dat_file(file_path: str, machine_id: str) -> list[dict]:
        """
        Đọc toàn bộ dữ liệu từ file LotInfo-YYYYMM.dat trong LotRec.
        Tự động nhận diện delimiter (tab, comma, semicolon, pipe).
        """
        path = Path(file_path)
        records = []

        with path.open("r", encoding="utf-8", errors="replace") as f:
            lines = [line.strip() for line in f if line.strip()]

        if not lines:
            return records

        sample = lines[0]
        delimiter = "\t"
        for cand in ["\t", ",", "|", ";"]:
            if cand in sample:
                delimiter = cand
                break

        reader = csv.reader(lines, delimiter=delimiter)
        rows = list(reader)
        if not rows:
            return records

        headers = [h.strip() for h in rows[0]]
        for row_idx, row in enumerate(rows[1:], start=1):
            row_dict = {}
            for col_idx, header in enumerate(headers):
                col_name = header or f"col_{col_idx}"
                row_dict[col_name] = row[col_idx].strip() if col_idx < len(row) else None

            records.append({
                "machine_id": machine_id,
                "file_name": path.name,
                "row_number": row_idx,
                "data": row_dict,
            })

        return records
