import atexit
import os
import duckdb

DB_PATH = "data/production_data.duckdb"
TEMP_DIR = "data/duckdb_temp"

os.makedirs(TEMP_DIR, exist_ok=True)

conn = duckdb.connect(
    database=DB_PATH,
    config={
        "memory_limit": "2GB",          # Giới hạn RAM tối đa cho DuckDB
        "threads": 4,                   # Giới hạn luồng CPU tránh quá tải máy
        "temp_directory": TEMP_DIR,     # Xả nháp ra ổ đĩa khi truy vấn lớn
        "wal_autocheckpoint": "64MB",   # Tự động gộp file .wal mỗi 64MB để không phình ổ cứng
    },
)


def checkpoint_db() -> None:
    """Gộp dữ liệu tạm (.wal) vào file chính mà không làm mất dữ liệu hay ngắt kết nối."""
    try:
        with conn.cursor() as cursor:
            cursor.execute("CHECKPOINT;")
    except Exception:
        # Bỏ qua nhẹ nhàng nếu đang có truy vấn khác chạy để không ảnh hưởng người dùng
        pass


def _close_db_on_exit() -> None:
    """Đóng kết nối sạch sẽ nếu có khởi động lại server."""
    checkpoint_db()
    try:
        conn.close()
    except Exception:
        pass


atexit.register(_close_db_on_exit)
