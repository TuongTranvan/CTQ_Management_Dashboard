import os
import re
from datetime import datetime
from pathlib import Path

from app.config.data_storage.share_folder_config import SHARE_FOLDER_CONFIG


class FPYAVIFileReader:

    LOT_FILENAME_REGEX = re.compile(
        r"^.+?--\d+_\d{8}_\d{6}\.lot$",
        re.IGNORECASE,
    )

    LOTINFO_FILENAME_REGEX = re.compile(
        r"^LotInfo-\d{6}\.dat$",
        re.IGNORECASE,
    )

    # =====================================================
    # GET MACHINE FOLDERS
    # =====================================================

    @staticmethod
    def get_machine_folders(machine_id=None, folder_type=None):
        """
        Trả về danh sách tuple: (machine_id, folder_type, folder_path)
        folder_type: 'LotRec' | 'LotRec-1stScan' | None (lấy cả 2)
        """
        if machine_id:
            if machine_id not in SHARE_FOLDER_CONFIG:
                raise ValueError(f"Unknown AVI machine: {machine_id}")
            machines = {machine_id: SHARE_FOLDER_CONFIG[machine_id]}
        else:
            machines = SHARE_FOLDER_CONFIG

        targets = []
        for m_id, folders in machines.items():
            for f_type, f_path in folders.items():
                if not f_path:
                    continue
                if folder_type and f_type != folder_type:
                    continue
                targets.append((m_id, f_type, f_path))

        return targets

    # =====================================================
    # VALIDATE FILE NAMES
    # =====================================================

    @staticmethod
    def is_valid_lot_file(file_name: str) -> bool:
        return bool(FPYAVIFileReader.LOT_FILENAME_REGEX.match(file_name))

    @staticmethod
    def is_valid_lotinfo_file(file_name: str) -> bool:
        return bool(FPYAVIFileReader.LOTINFO_FILENAME_REGEX.match(file_name))

    # =====================================================
    # SCAN .LOT FILES (LotRec & LotRec-1stScan)
    # =====================================================

    @staticmethod
    def scan_lot_files(machine_id=None, folder_type=None):
        results = []
        targets = FPYAVIFileReader.get_machine_folders(machine_id, folder_type)

        for machine, f_type, folder_path in targets:
            folder = Path(folder_path)
            try:
                if not folder.is_dir():
                    print(f"AVI folder not found: {folder}")
                    continue

                with os.scandir(folder) as entries:
                    for entry in entries:
                        try:
                            if not entry.is_file(follow_symlinks=False):
                                continue
                            if not FPYAVIFileReader.is_valid_lot_file(entry.name):
                                continue

                            stat = entry.stat(follow_symlinks=False)
                            results.append({
                                "machine_id": machine,
                                "folder_type": f_type,
                                "file_name": entry.name,
                                "file_path": entry.path,
                                "file_size": stat.st_size,
                                "file_modified_time": datetime.fromtimestamp(stat.st_mtime),
                                "file_modified_timestamp": stat.st_mtime,
                            })
                        except OSError as ex:
                            print(f"Error reading metadata {entry.path}: {ex}")
            except OSError as ex:
                print(f"Error scanning AVI folder {folder}: {ex}")

        return results

    @staticmethod
    def get_changed_lot_files(file_index: dict, machine_id=None, folder_type=None):
        scanned = FPYAVIFileReader.scan_lot_files(
            machine_id=machine_id,
            folder_type=folder_type,
        )
        changed = []
        for f_info in scanned:
            key = (f_info["machine_id"], f_info["folder_type"], f_info["file_name"])
            prev = file_index.get(key)
            if (
                prev is None
                or prev.get("file_size") != f_info["file_size"]
                or prev.get("file_modified_timestamp") != f_info["file_modified_timestamp"]
            ):
                changed.append(f_info)
        return changed

    # =====================================================
    # SCAN LotInfo-YYYYMM.dat FILES (ONLY IN LotRec)
    # =====================================================

    @staticmethod
    def scan_lotinfo_files(machine_id=None):
        results = []
        targets = FPYAVIFileReader.get_machine_folders(
            machine_id=machine_id,
            folder_type="LotRec",
        )

        for machine, f_type, folder_path in targets:
            folder = Path(folder_path)
            try:
                if not folder.is_dir():
                    continue

                with os.scandir(folder) as entries:
                    for entry in entries:
                        try:
                            if not entry.is_file(follow_symlinks=False):
                                continue
                            if not FPYAVIFileReader.is_valid_lotinfo_file(entry.name):
                                continue

                            stat = entry.stat(follow_symlinks=False)
                            results.append({
                                "machine_id": machine,
                                "folder_type": f_type,
                                "file_name": entry.name,
                                "file_path": entry.path,
                                "file_size": stat.st_size,
                                "file_modified_time": datetime.fromtimestamp(stat.st_mtime),
                                "file_modified_timestamp": stat.st_mtime,
                            })
                        except OSError as ex:
                            print(f"Error reading LotInfo metadata {entry.path}: {ex}")
            except OSError as ex:
                print(f"Error scanning LotInfo folder {folder}: {ex}")

        return results
