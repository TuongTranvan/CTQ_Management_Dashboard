import os
import shutil
import duckdb

TEMP_DIR = "data/duckdb_temp"
DB_PATH = "data/production_data.duckdb"

# 1. Dọn sạch file tạm cũ bị kẹt (nếu lần trước app tắt đột ngột gây tốn ổ cứng)
shutil.rmtree(TEMP_DIR, ignore_errors=True)
os.makedirs(TEMP_DIR, exist_ok=True)

conn = duckdb.connect(
    database=DB_PATH,
    config={
        "memory_limit": "1.5GB",             # Khớp đúng comment và đủ dư cho các phép JOIN/GROUP BY trên dashboard
        "max_temp_directory_size": "3GB",    # Chặn tràn ổ SSD nếu có câu query dashboard bị lỗi quét toàn bộ dữ liệu
        "threads": 2,                        # Giữ 2 luồng để tránh nhân đôi buffer RAM trên mỗi luồng
        "temp_directory": TEMP_DIR,
        "preserve_insertion_order": False,   # Giảm ~40-50% RAM khi sort/create table
        "enable_object_cache": True,         # Cache metadata của file Parquet giúp dashboard lọc/chuyển tab nhanh mà cực ít tốn RAM
    },
)
