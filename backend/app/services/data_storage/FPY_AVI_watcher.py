import asyncio
import json
import threading
import time
from pathlib import Path
from typing import Set

from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer

from app.config.data_storage.share_folder_config import SHARE_FOLDER_CONFIG
from app.services.data_storage.FPY_AVI_service import FPYAVIService


class _LotFileEventHandler(FileSystemEventHandler):
    def __init__(self, on_trigger):
        super().__init__()
        self._on_trigger = on_trigger

    def _handle(self, src_path: str):
        if src_path and src_path.lower().endswith(".lot"):
            self._on_trigger()

    def on_created(self, event):
        if not event.is_directory:
            self._handle(event.src_path)

    def on_modified(self, event):
        if not event.is_directory:
            self._handle(event.src_path)

    def on_moved(self, event):
        if not event.is_directory:
            self._handle(event.dest_path)


class FPYAVIWatcher:
    _subscribers: Set[asyncio.Queue] = set()
    _observer: Observer | None = None
    _task: asyncio.Task | None = None
    _last_event_ts: float = 0.0
    _has_pending_event: bool = False
    _lock = threading.Lock()

    @classmethod
    def subscribe(cls) -> asyncio.Queue:
        queue: asyncio.Queue = asyncio.Queue()
        cls._subscribers.add(queue)
        return queue

    @classmethod
    def unsubscribe(cls, queue: asyncio.Queue):
        cls._subscribers.discard(queue)

    @classmethod
    async def broadcast(cls, payload: dict):
        if not cls._subscribers:
            return
        message = json.dumps(payload, ensure_ascii=False)
        for queue in list(cls._subscribers):
            await queue.put(message)

    @classmethod
    def _mark_file_event(cls):
        with cls._lock:
            cls._last_event_ts = time.monotonic()
            cls._has_pending_event = True

    @classmethod
    def _start_watchdog(cls):
        if cls._observer is not None:
            return

        observer = Observer()
        handler = _LotFileEventHandler(cls._mark_file_event)
        watched_count = 0

        for machine_id, folders in SHARE_FOLDER_CONFIG.items():
            if not isinstance(folders, dict):
                continue
            for folder_type, folder_path in folders.items():
                p = Path(str(folder_path))
                if p.exists() and p.is_dir():
                    try:
                        observer.schedule(handler, str(p), recursive=True)
                        watched_count += 1
                    except Exception as exc:
                        print(f"[FPYAVIWatcher] Không thể watch {p}: {exc}")

        observer.daemon = True
        observer.start()
        cls._observer = observer
        print(f"[FPYAVIWatcher] Đang giám sát 24/7 trên {watched_count} thư mục AVI.")

    @classmethod
    async def _coordinator_loop(cls):
        last_fallback_check = time.monotonic()
        debounce_seconds = 2.0
        fallback_interval = 15.0  # Dự phòng nhẹ cho ổ mạng SMB

        while True:
            await asyncio.sleep(0.5)
            now = time.monotonic()
            should_sync = False

            with cls._lock:
                if cls._has_pending_event and (now - cls._last_event_ts) >= debounce_seconds:
                    cls._has_pending_event = False
                    should_sync = True

            if not should_sync and (now - last_fallback_check) >= fallback_interval:
                should_sync = True

            if should_sync:
                last_fallback_check = now
                try:
                    result = await asyncio.to_thread(FPYAVIService.sync_new_files)
                    if result.get("success") and result.get("imported_files", 0) > 0:
                        await cls.broadcast({
                            "event": "new_data",
                            "imported_files": result["imported_files"],
                            "imported_records": result["imported_records"],
                        })
                except Exception as exc:
                    print(f"[FPYAVIWatcher] Sync error: {exc}")

    @classmethod
    def start(cls):
        cls._start_watchdog()
        if cls._task is None or cls._task.done():
            cls._task = asyncio.create_task(cls._coordinator_loop())

    @classmethod
    async def stop(cls):
        if cls._task and not cls._task.done():
            cls._task.cancel()
            try:
                await cls._task
            except asyncio.CancelledError:
                pass
        if cls._observer is not None:
            cls._observer.stop()
            cls._observer.join(timeout=3)
            cls._observer = None
