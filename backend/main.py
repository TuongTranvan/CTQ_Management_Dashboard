# main.py
import asyncio
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database.connection import conn
from app.database.register_tables import init_duckdb_views
from app.api.ctq_monaco.upload import router as upload_router
from app.api.ctq_monaco.out_spec import router as out_spec_router
from app.api.ctq_monaco.cpk import router as cpk_router

##AVI-FPY
from app.api.data_storage.FPY_AVI_api import (
    router as fpy_avi_router
)
from app.services.data_storage.FPY_AVI_watcher import FPYAVIWatcher

PARQUET_FILES = [
    "data/reflow_ctq.parquet",
    "data/deflux_ctq.parquet",
]
CHECK_INTERVAL_SECONDS = 30  # Kiểm tra file Parquet mới mỗi 30 giây


def _get_parquets_signature() -> tuple:
    """Lấy thời gian sửa (mtime) và dung lượng của 2 file parquet."""
    sig = []
    for path in PARQUET_FILES:
        if os.path.exists(path):
            st = os.stat(path)
            sig.append((path, st.st_mtime, st.st_size))
        else:
            sig.append((path, 0, 0))
    return tuple(sig)


async def auto_refresh_duckdb_loop():
    """Chạy ngầm theo chu kỳ: chỉ gọi init_duckdb_views() khi có dữ liệu Parquet mới."""
    last_sig = _get_parquets_signature()
    while True:
        await asyncio.sleep(CHECK_INTERVAL_SECONDS)
        try:
            current_sig = _get_parquets_signature()
            if current_sig != last_sig:
                print("[Auto-Refresh] Phát hiện dữ liệu Parquet mới -> Đang làm mới DuckDB...")
                await asyncio.to_thread(init_duckdb_views)
                last_sig = current_sig
                print("[Auto-Refresh] Làm mới DuckDB hoàn tất!")
        except asyncio.CancelledError:
            break
        except Exception as e:
            print(f"[Auto-Refresh] Lỗi khi làm mới DuckDB: {e}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Registering DuckDB Macros & Views...")
    init_duckdb_views()

    print("Starting FPY AVI 24/7 Watcher...")
    FPYAVIWatcher.start()

    print("DuckDB & AVI Watcher Ready!")

    yield

    print("Stopping FPY AVI Watcher...")
    await FPYAVIWatcher.stop()

    print("Closing DuckDB connection & Shutting down API...")
    conn.close()


app = FastAPI(
    title="CTQ Monitoring API",
    version="1.0.0",
    lifespan=lifespan
)

# Cấu hình CORS để Frontend (React/Vue/Next.js) gọi được API không bị chặn
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def root():
    return {
        "message": "CTQ Monitoring API",
        "status": "running"
    }


# Upload APIs
app.include_router(
    upload_router,
    prefix="/api/upload",
    tags=["Upload"]
)

app.include_router(
    out_spec_router,
    prefix="/api/out-spec",
    tags=["Out Spec"]
)

app.include_router(
    cpk_router,
    prefix="/api/cpk",
    tags=["Cpk"]
)


#==============================
#========data storage#=========
#==============================
app.include_router(
    fpy_avi_router,
    prefix="/api/data-storage",
    tags=["Data Storage"]
)
