import ctypes
import ctypes.wintypes
import gc
import os
import pickle
import shutil
import sys
import time
from datetime import datetime, timedelta
from io import StringIO
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

ROOT_DIR = Path(__file__).resolve().parent.parent

if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from data.ftp_reader_raw import get_folder_files, get_ftp, read_file
from data.station_master import get_asset_mapping


# ==================================================
# 1. GIỚI HẠN TRẦN RAM CỨNG TRÊN WINDOWS (JOB OBJECT)
# ==================================================
def limit_process_memory_mb(max_mb: int = 1024) -> None:
    """Giới hạn trần RAM tối đa (MB) cho tiến trình Python trên Windows."""
    if os.name != "nt":
        return
    try:
        kernel32 = ctypes.windll.kernel32
        job = kernel32.CreateJobObjectW(None, None)
        if not job:
            return

        class JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
            _fields_ = [
                ("PerProcessUserTimeLimit", ctypes.c_int64),
                ("PerJobUserTimeLimit", ctypes.c_int64),
                ("LimitFlags", ctypes.wintypes.DWORD),
                ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t),
                ("ActiveProcessLimit", ctypes.wintypes.DWORD),
                ("Affinity", ctypes.POINTER(ctypes.c_ulong)),
                ("PriorityClass", ctypes.wintypes.DWORD),
                ("SchedulingClass", ctypes.c_uint32),
            ]

        class IO_COUNTERS(ctypes.Structure):
            _fields_ = [
                ("ReadOperationCount", ctypes.c_uint64),
                ("WriteOperationCount", ctypes.c_uint64),
                ("OtherOperationCount", ctypes.c_uint64),
                ("ReadTransferCount", ctypes.c_uint64),
                ("WriteTransferCount", ctypes.c_uint64),
                ("OtherTransferCount", ctypes.c_uint64),
            ]

        class JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
            _fields_ = [
                ("BasicLimitInformation", JOBOBJECT_BASIC_LIMIT_INFORMATION),
                ("IoInfo", IO_COUNTERS),
                ("ProcessMemoryLimit", ctypes.c_size_t),
                ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t),
                ("PeakJobMemoryUsed", ctypes.c_size_t),
            ]

        JOB_OBJECT_LIMIT_PROCESS_MEMORY = 0x00000100
        JobObjectExtendedLimitInformation = 9

        info = JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
        info.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_PROCESS_MEMORY
        info.ProcessMemoryLimit = max_mb * 1024 * 1024

        kernel32.SetInformationJobObject(
            job,
            JobObjectExtendedLimitInformation,
            ctypes.byref(info),
            ctypes.sizeof(info),
        )
        kernel32.AssignProcessToJobObject(job, kernel32.GetCurrentProcess())
    except Exception:
        pass


# ==================================================
# 2. CONFIG
# ==================================================
TARGET_FOLDERS = [
    "/CSV/BACKUP",
    "/CSV",
    "/CSV/ERROR",
    "/CTQ_Fail",
    "/CTQ_FAIL_COV",
    "/CTQ_FAIL_COV_AND_SPEC",
    "/CTQ_FAIL_OUTTIME_NULL",
    "/CTQ_FAIL_SPEC",
]

# Yêu cầu 4: Không quét từ tháng 8, chỉ quét file mới (mặc định 7 ngày gần nhất hoặc tính từ file mới nhất đã có)
LOOKBACK_DAYS = 7
MIN_START_DATE = datetime(2026, 8, 1).date()

SAVE_EVERY = 25     # Cứ 25 file xả ra 1 file part nhỏ trên ổ đĩa rồi giải phóng RAM
MAX_RAM_MB = 1024     # Trần RAM tối đa 1024MB (1GB)

DATA_DIR = ROOT_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

TMP_PARTS_DIR = DATA_DIR / "_tmp_parquet_parts"

REFLOW_PARQUET = DATA_DIR / "reflow_ctq.parquet"
DEFLUX_PARQUET = DATA_DIR / "deflux_ctq.parquet"

REFLOW_SCANNED = DATA_DIR / "reflow_ctq_scanned.pkl"
DEFLUX_SCANNED = DATA_DIR / "deflux_ctq_scanned.pkl"

REFLOW_ERROR = DATA_DIR / "reflow_ctq_error.pkl"
DEFLUX_ERROR = DATA_DIR / "deflux_ctq_error.pkl"


# ==================================================
# 3. UTIL & CHỐNG TRÀN RAM
# ==================================================
def load_set(path: Path) -> set:
    if os.path.exists(path):
        try:
            with open(path, "rb") as f:
                return pickle.load(f)
        except Exception:
            return set()
    return set()


def atomic_save_set(path: Path, data: set) -> None:
    """Lưu file .pkl an toàn qua file tạm để tránh hỏng file nếu sập nguồn."""
    tmp_path = str(path) + ".tmp"
    with open(tmp_path, "wb") as f:
        pickle.dump(data, f)
    safe_replace_file(tmp_path, path)


def cleanup_temp_files() -> None:
    """Xóa sạch toàn bộ thư mục tạm, file .tmp và các file .old đã hết phiên đọc."""
    shutil.rmtree(TMP_PARTS_DIR, ignore_errors=True)
    for pattern in ("*.tmp", "*.old"):
        for tmp_file in DATA_DIR.glob(pattern):
            try:
                tmp_file.unlink()
            except Exception:
                pass


def safe_replace_file(src: str | Path, dst: str | Path, retries: int = 20, delay: float = 0.5) -> None:
    """Ghi đè an toàn trên Windows ngay cả khi DuckDB/Backend đang mở đọc file dst."""
    src_str = str(src)
    dst_str = str(dst)

    for attempt in range(retries):
        try:
            os.replace(src_str, dst_str)
            return
        except PermissionError:
            # Trên Windows: nếu dst đang bị khóa đọc, đổi tên dst sang .old rồi đưa src vào thay thế
            if os.path.exists(dst_str):
                old_backup = f"{dst_str}.{int(time.time() * 1000)}.old"
                try:
                    os.rename(dst_str, old_backup)
                    os.replace(src_str, dst_str)
                    try:
                        os.remove(old_backup)
                    except Exception:
                        pass
                    return
                except PermissionError:
                    pass

            if attempt == retries - 1:
                raise
            time.sleep(delay)



def fix_parquet_types_inplace(df: pd.DataFrame) -> pd.DataFrame:
    """Ép kiểu trực tiếp theo vị trí cột (an toàn kể cả khi CSV có cột trùng tên)."""
    for idx in range(df.shape[1]):
        if df.iloc[:, idx].dtype == object:
            df.iloc[:, idx] = df.iloc[:, idx].astype(str)
    return df


def get_dynamic_start_date(scanned_sets: list[set], lookback_days: int = LOOKBACK_DAYS):
    """Tự động tính ngày bắt đầu quét dựa trên mốc mới nhất đã quét (trừ lùi lookback_days để vét file trễ)
    hoặc (hôm nay - lookback_days), không quét lại từ tận tháng 8."""
    latest_date = None
    for s in scanned_sets:
        for fname in s:
            info = parse_filename(fname)
            if info:
                try:
                    d = datetime.strptime(info["timestamp"][:8], "%Y%m%d").date()
                    if latest_date is None or d > latest_date:
                        latest_date = d
                except Exception:
                    pass

    if latest_date is not None:
        cutoff = latest_date - timedelta(days=lookback_days)
    else:
        cutoff = datetime.now().date() - timedelta(days=lookback_days)

    return max(cutoff, MIN_START_DATE)


def update_source_folder_streaming(parquet_path: Path, folder_map: dict) -> None:
    """Cập nhật Source_Folder theo từng lô nhỏ 5.000 dòng bằng PyArrow (tốn < 50MB RAM)."""
    if not parquet_path.exists() or not folder_map:
        return

    tmp_out = str(parquet_path) + ".tmp"
    pf = pq.ParquetFile(parquet_path)
    writer = None
    updated_any = False

    try:
        for batch in pf.iter_batches(batch_size=5000):
            df_chunk = batch.to_pandas()
            if "Source_File" in df_chunk.columns and "Source_Folder" in df_chunk.columns:
                mapped = df_chunk["Source_File"].map(folder_map)
                mask = mapped.notna() & (mapped != df_chunk["Source_Folder"])
                if mask.any():
                    df_chunk.loc[mask, "Source_Folder"] = mapped[mask]
                    updated_any = True

            table_chunk = pa.Table.from_pandas(
                df_chunk, schema=pf.schema_arrow, preserve_index=False
            )
            if writer is None:
                writer = pq.ParquetWriter(tmp_out, pf.schema_arrow)
            writer.write_table(table_chunk)

            del df_chunk, table_chunk
            gc.collect()
    finally:
        if writer is not None:
            writer.close()
        del pf
        gc.collect()

    if os.path.exists(tmp_out):
        if updated_any:
            safe_replace_file(tmp_out, parquet_path)
        else:
            os.remove(tmp_out)


# ==================================================
# 4. FILE PARSER & PANEL BUILDER (LỌC TRÙNG THEO STRIP + PROCESS)
# ==================================================
def parse_filename(filename: str):
    try:
        if not filename.lower().endswith(".csv"):
            return None

        parts = filename.replace(".csv", "").replace(".CSV", "").split("_")
        if len(parts) < 4:
            return None

        # Tìm process (Reflow hoặc Deflux) ở bất kỳ vị trí nào trong tên file (vd: parts[2] = Reflow1, Deflux3)
        process = None
        for p in parts:
            if p.lower().startswith("reflow") or p.lower().startswith("deflux"):
                process = p
                break

        if not process:
            return None


        # Tìm phần tử chứa chuỗi ngày YYYYMMDD (bắt đầu bằng 202...) thay vì cố định parts[2]/parts[3]
        timestamp_str = None
        for p in parts[1:]:
            if len(p) >= 8 and p[:8].isdigit() and p.startswith("202"):
                timestamp_str = p
                break

        if not timestamp_str:
            return None

        # Lấy asset_no ở phần tử cuối cùng (hoặc parts[5]/parts[6] như cũ)
        asset_no = parts[-1]

        return {
            "process": process,
            "timestamp": timestamp_str,
            "asset_no": asset_no,
        }
    except Exception:
        return None



def build_panel_level_df(df: pd.DataFrame) -> pd.DataFrame:
    """Chuẩn hóa về cấp độ Panel (Strip), loại bỏ dòng rỗng và trùng lặp ngay trong file CSV."""
    if df.empty:
        return pd.DataFrame()

    # Xóa cột trùng tên & cột MLB_SN nếu còn sót
    df = df.loc[:, ~df.columns.duplicated()].copy()
    drop_mlb = [c for c in df.columns if str(c).strip().upper() == "MLB_SN"]
    if drop_mlb:
        df.drop(columns=drop_mlb, inplace=True)

    panel_col = None
    for col in df.columns:
        if str(col).strip().upper() == "PANEL_SN":
            panel_col = col
            break

    if panel_col is None:
        return pd.DataFrame()

    # Chuẩn hóa tên cột về Panel_SN để đồng nhất toàn bộ hệ thống
    if panel_col != "Panel_SN":
        df.rename(columns={panel_col: "Panel_SN"}, inplace=True)

    df["Panel_SN"] = df["Panel_SN"].astype(str).str.strip()
    df = df[(df["Panel_SN"] != "") & (df["Panel_SN"].str.lower() != "nan")]

    if df.empty:
        return pd.DataFrame()

    # Lọc trùng trong cùng 1 file CSV
    if "Asset_No" in df.columns:
        df.drop_duplicates(subset=["Panel_SN", "Asset_No"], keep="first", inplace=True)
    else:
        df.drop_duplicates(subset=["Panel_SN"], keep="first", inplace=True)

    return df


# ==================================================
# 5. GHI BATCH & GỘP PARQUET (KHÓA LỌC TRÙNG: Panel_SN + Process)
# ==================================================
def flush_batch_to_part(
    part_dir: Path,
    part_idx: int,
    batch_list: list[pd.DataFrame],
) -> None:
    """Ghi lô hiện tại ra 1 file Parquet con rồi giải phóng sạch RAM ngay lập tức.
    Lưu ý: Chỉ ghi ra part tạm, CHƯA lưu .pkl ở đây để đảm bảo an toàn nếu gãy giữa chừng."""
    if not batch_list:
        return

    part_dir.mkdir(parents=True, exist_ok=True)
    batch_df = pd.concat(batch_list, ignore_index=True, sort=False)

    # Yêu cầu 1: Lọc strip (Panel_SN) trùng nếu trùng Process (giữ lại nếu khác Process)
    batch_df.drop_duplicates(
        subset=["Panel_SN", "Process"],
        keep="first",
        inplace=True,
    )
    batch_df = batch_df.loc[:, ~batch_df.columns.duplicated()]
    fix_parquet_types_inplace(batch_df)

    part_file = part_dir / f"part_{part_idx:06d}.parquet"
    batch_df.to_parquet(part_file, index=False)

    del batch_df
    batch_list.clear()
    gc.collect()


def merge_parts_into_main_parquet(main_parquet: Path, part_dir: Path) -> bool:
    """Gộp file cũ + các file part mới theo từng lô nhỏ 5.000 dòng bằng PyArrow (< 60MB RAM).
    Lọc trùng theo cặp (Panel_SN, Process): giữ nguyên dữ liệu cũ (keep='first'),
    nếu strip chạy Reflow rồi chạy Deflux thì giữ cả 2; nếu trùng cả Strip + Process thì bỏ qua."""
    if not part_dir.exists():
        return False

    part_files = sorted(part_dir.glob("*.parquet"))
    if not part_files:
        return False

    # 1. Lấy tập khóa ứng viên (Panel_SN, Process) từ các file part (chỉ đọc 2 cột nên cực nhẹ RAM)
    candidate_keys = set()
    for p in part_files:
        key_df = pd.read_parquet(p, columns=["Panel_SN", "Process"])
        candidate_keys.update(
            zip(
                key_df["Panel_SN"].astype(str).str.strip(),
                key_df["Process"].astype(str).str.strip(),
            )
        )
        del key_df
    gc.collect()

    # Nếu chưa có file chính từ trước thì gộp từng part một
    if not main_parquet.exists():
        tmp_out = str(main_parquet) + ".tmp"
        seen_keys = set()
        writer = None
        base_schema = None
        for p in part_files:
            part_df = pd.read_parquet(p)
            part_df.drop_duplicates(subset=["Panel_SN", "Process"], keep="first", inplace=True)
            fix_parquet_types_inplace(part_df)
            keys = list(zip(part_df["Panel_SN"].astype(str).str.strip(), part_df["Process"].astype(str).str.strip()))
            keep = [k not in seen_keys for k in keys]
            seen_keys.update(keys)
            part_df = part_df[keep]
            if not part_df.empty:
                if base_schema is None:
                    base_schema = pa.Table.from_pandas(part_df, preserve_index=False).schema
                    writer = pq.ParquetWriter(tmp_out, base_schema)
                part_df = part_df.reindex(columns=[f.name for f in base_schema])
                writer.write_table(pa.Table.from_pandas(part_df, schema=base_schema, preserve_index=False, safe=False))
            del part_df
            gc.collect()
        if writer is not None:
            writer.close()
            safe_replace_file(tmp_out, main_parquet)
        shutil.rmtree(part_dir, ignore_errors=True)
        return True

    existing_matched_keys = set()
    tmp_out = str(main_parquet) + ".tmp"
    pf = pq.ParquetFile(main_parquet)
    base_schema = pf.schema_arrow
    writer = None

    try:
        # 2. Đọc và ghi lại dữ liệu cũ theo từng lô 5.000 dòng (giữ ưu tiên dữ liệu cũ)
        for batch in pf.iter_batches(batch_size=5000):
            df_chunk = batch.to_pandas()
            chunk_keys = zip(
                df_chunk["Panel_SN"].astype(str).str.strip(),
                df_chunk["Process"].astype(str).str.strip(),
            )
            for k in chunk_keys:
                if k in candidate_keys:
                    existing_matched_keys.add(k)

            table_chunk = pa.Table.from_pandas(
                df_chunk, schema=base_schema, preserve_index=False
            )
            if writer is None:
                writer = pq.ParquetWriter(tmp_out, base_schema)
            writer.write_table(table_chunk)

            del df_chunk, table_chunk
            gc.collect()

        # 3. Đọc và ghi nối tiếp TỪNG file part mới (không concat tất cả cùng lúc -> chống tràn 1GB RAM)
        target_cols = [field.name for field in base_schema]
        for p in part_files:
            part_df = pd.read_parquet(p)
            part_df.drop_duplicates(subset=["Panel_SN", "Process"], keep="first", inplace=True)
            fix_parquet_types_inplace(part_df)

            new_keys = list(
                zip(
                    part_df["Panel_SN"].astype(str).str.strip(),
                    part_df["Process"].astype(str).str.strip(),
                )
            )
            keep_mask = [k not in existing_matched_keys for k in new_keys]
            existing_matched_keys.update(new_keys)
            part_df = part_df[keep_mask]

            if not part_df.empty:
                part_df = part_df.reindex(columns=target_cols)
                for field in base_schema:
                    col_name = field.name
                    if pa.types.is_string(field.type) or pa.types.is_large_string(field.type):
                        part_df[col_name] = part_df[col_name].fillna("").astype(str)

                new_table = pa.Table.from_pandas(
                    part_df, schema=base_schema, preserve_index=False, safe=False
                )
                if writer is None:
                    writer = pq.ParquetWriter(tmp_out, base_schema)
                writer.write_table(new_table)
                del new_table

            del part_df
            gc.collect()

    finally:
        if writer is not None:
            writer.close()
        del pf, candidate_keys, existing_matched_keys
        gc.collect()

    if os.path.exists(tmp_out):
        safe_replace_file(tmp_out, main_parquet)
    shutil.rmtree(part_dir, ignore_errors=True)
    return True



# ==================================================
# 6. MAIN
# ==================================================
def build_panel_history():
    limit_process_memory_mb(MAX_RAM_MB)
    cleanup_temp_files()

    reflow_part_dir = TMP_PARTS_DIR / "reflow"
    deflux_part_dir = TMP_PARTS_DIR / "deflux"

    ftp = None
    try:
        mapping = get_asset_mapping()

        reflow_scanned = load_set(REFLOW_SCANNED)
        deflux_scanned = load_set(DEFLUX_SCANNED)
        reflow_error = load_set(REFLOW_ERROR)
        deflux_error = load_set(DEFLUX_ERROR)

        # Yêu cầu 4: Chỉ quét các file mới thay vì quét từ tận tháng 8
        start_date = get_dynamic_start_date([reflow_scanned, deflux_scanned], LOOKBACK_DAYS)
        print(f"DYNAMIC START DATE : {start_date}")

        ftp = get_ftp()

        files_to_scan = []
        folder_map = {}

        print("\nSCAN FTP")

        for folder in TARGET_FOLDERS:
            try:
                folder_files = get_folder_files(folder)

                for filename in folder_files:

                    # Uu tien BACKUP neu trung voi CSV
                    if filename not in folder_map:
                        folder_map[filename] = folder

                    elif (
                        folder == "/CSV"
                        and folder_map[filename] == "/CSV/BACKUP"
                    ):
                        pass

                    else:
                        folder_map[filename] = folder

                    info = parse_filename(filename)
                    if not info:
                        continue

                    process = info["process"]

                    try:
                        file_date = datetime.strptime(
                            info["timestamp"][:8], "%Y%m%d"
                        ).date()
                    except Exception:
                        continue

                    if file_date < start_date:
                        continue

                    if process.startswith("Reflow"):
                        if filename in reflow_scanned or filename in reflow_error:
                            continue
                    elif process.startswith("Deflux"):
                        if filename in deflux_scanned or filename in deflux_error:
                            continue
                    else:
                        continue

                    files_to_scan.append((folder, filename, info))

            except Exception as e:
                # Lỗi kết nối / đọc danh sách thư mục FTP -> bỏ qua, không lưu gì
                print(f"[FTP FOLDER ERROR] {folder}: {e}")

        print(f"FILES TO SCAN : {len(files_to_scan):,}")

        # Cập nhật Source_Folder theo lô nhỏ (< 50MB RAM)
        update_source_folder_streaming(REFLOW_PARQUET, folder_map)
        update_source_folder_streaming(DEFLUX_PARQUET, folder_map)
        del folder_map
        gc.collect()

        reflow_batch = []
        deflux_batch = []

        # Chỉ lưu tạm tên file đã đọc xong trong phiên này; chỉ ghi vào .pkl sau khi merge Parquet thành công
        session_reflow_scanned = set()
        session_deflux_scanned = set()
        session_reflow_error = set()
        session_deflux_error = set()

        for idx, (folder, filename, info) in enumerate(files_to_scan, start=1):
            process = info["process"]
            asset_no = info["asset_no"]

            print(f"[{idx}/{len(files_to_scan)}] {filename}")

            # --------------------------------------------------
            # BƯỚC A: TẢI FILE TỪ FTP (Tách riêng để bắt lỗi FTP/Windows)
            # --------------------------------------------------
            MAX_RETRY = 5
            csv_text = None
            ftp_failed = False

            for attempt in range(MAX_RETRY):
                try:
                    csv_text = read_file(ftp, folder, filename)
                    break
                except Exception as ex:
                    print(f"FTP ERROR ({attempt + 1}/{MAX_RETRY}) {filename}: {repr(ex)}")
                    try:
                        ftp.quit()
                    except Exception:
                        pass
                    try:
                        ftp = get_ftp()
                    except Exception:
                        pass
            else:
                ftp_failed = True

            # Yêu cầu 3: Lỗi kết nối FTP -> KHÔNG lưu vào error.pkl hay parquet/pkl nào
            if ftp_failed or csv_text is None:
                print(f"[SKIP - FTP CONNECTION FAILED] {filename}")
                continue

            # --------------------------------------------------
            # BƯỚC B: ĐỌC CSV & XỬ LÝ DỮ LIỆU
            # --------------------------------------------------
            try:
                df = pd.read_csv(
                    StringIO(csv_text),
                    usecols=lambda c: str(c).strip().upper() != "MLB_SN",
                    low_memory=True,
                )
                del csv_text
            except (OSError, MemoryError) as sys_err:
                # Yêu cầu 3: Lỗi hệ thống Windows / bộ nhớ / I/O -> KHÔNG lưu vào error.pkl hay pkl nào
                print(f"[SKIP - WINDOWS/IO ERROR] {filename}: {sys_err}")
                continue
            except Exception as parse_err:
                # File CSV bị hỏng định dạng thực sự mới đưa vào error list
                print(f"[CORRUPT CSV] {filename}: {parse_err}")
                if process.startswith("Reflow"):
                    session_reflow_error.add(filename)
                else:
                    session_deflux_error.add(filename)
                continue

            try:
                if df.empty:
                    print(f"[EMPTY CSV] {filename}")
                    if process.startswith("Reflow"):
                        session_reflow_error.add(filename)
                    else:
                        session_deflux_error.add(filename)
                    del df
                    continue

                # Đưa về cấp độ Panel (Strip) và lọc trùng nội bộ file
                df = build_panel_level_df(df)

                if df.empty:
                    print(f"[INVALID - NO PANEL_SN] {filename}")
                    if process.startswith("Reflow"):
                        session_reflow_error.add(filename)
                    else:
                        session_deflux_error.add(filename)
                    del df
                    continue

                machine_id = mapping.get(asset_no, {}).get("machine_id")

                meta_cols = ["Process", "Machine_ID", "Asset_No", "Source_File", "Source_Folder"]
                df.drop(columns=[c for c in meta_cols if c in df.columns], inplace=True)

                meta_df = pd.DataFrame(
                    {
                        "Process": [process] * len(df),
                        "Machine_ID": [machine_id] * len(df),
                        "Asset_No": [asset_no] * len(df),
                        "Source_File": [filename] * len(df),
                        "Source_Folder": [folder] * len(df),
                    },
                    index=df.index,
                )
                df = pd.concat([df, meta_df], axis=1)
                del meta_df

                if process.startswith("Reflow"):
                    reflow_batch.append(df)
                    session_reflow_scanned.add(filename)
                else:
                    deflux_batch.append(df)
                    session_deflux_scanned.add(filename)

                if idx % SAVE_EVERY == 0:
                    print(f"SAVE CHECKPOINT {idx}")
                    flush_batch_to_part(reflow_part_dir, idx, reflow_batch)
                    flush_batch_to_part(deflux_part_dir, idx, deflux_batch)

            except Exception as e:
                # Yêu cầu 3: Bất kỳ lỗi Windows / runtime bất ngờ nào -> không ghi vào error.pkl hay parquet
                print(f"[SKIP - RUNTIME/WINDOWS ERROR] {filename}: {e}")
                continue

        # Xả nốt phần còn lại trong batch ra part tạm
        flush_batch_to_part(reflow_part_dir, len(files_to_scan) + 1, reflow_batch)
        flush_batch_to_part(deflux_part_dir, len(files_to_scan) + 1, deflux_batch)

        # Gộp tất cả các file part vào file Parquet chính (< 60MB RAM)
        print("MERGING PARQUET FILES...")
        merge_parts_into_main_parquet(REFLOW_PARQUET, reflow_part_dir)
        merge_parts_into_main_parquet(DEFLUX_PARQUET, deflux_part_dir)

        # Yêu cầu 3: CHỈ lưu .pkl SAU KHI toàn bộ file Parquet đã gộp xong thành công không lỗi
        reflow_scanned.update(session_reflow_scanned)
        deflux_scanned.update(session_deflux_scanned)
        reflow_error.update(session_reflow_error)
        deflux_error.update(session_deflux_error)

        atomic_save_set(REFLOW_SCANNED, reflow_scanned)
        atomic_save_set(DEFLUX_SCANNED, deflux_scanned)
        atomic_save_set(REFLOW_ERROR, reflow_error)
        atomic_save_set(DEFLUX_ERROR, deflux_error)

        print("BUILD COMPLETED")

    except Exception as fatal_err:
        # Nếu gặp lỗi Windows / mất kết nối FTP giữa chừng -> thoát an toàn, không lưu đè .pkl hay parquet lỗi
        print(f"[ABORTED - SYSTEM/FTP ERROR]: {fatal_err}")

    finally:
        if ftp is not None:
            try:
                ftp.quit()
            except Exception:
                pass
        # Luôn dọn sạch 100% file tạm & thư mục nháp dù chạy xong hay bị ngắt ngang
        cleanup_temp_files()
        gc.collect()


if __name__ == "__main__":
    build_panel_history()
