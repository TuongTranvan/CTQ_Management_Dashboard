import os
from datetime import datetime
from pathlib import Path

from app.config.data_storage.share_folder_config import (
    SHARE_FOLDER_CONFIG
)


class FPYAVIFileReader:

    # =====================================================
    # FILE FILTER
    # =====================================================

    FILE_EXTENSION = ".lot"
    FILE_NAME_PATTERN = "--446_"

    # =====================================================
    # GET MACHINE FOLDERS
    # =====================================================

    @staticmethod
    def get_machine_folders(machine_id=None):
        """
        Lấy danh sách thư mục AVI từ cấu hình.

        Nếu machine_id được truyền:
            Chỉ lấy thư mục của máy đó.

        Nếu machine_id = None:
            Lấy tất cả máy AVI.
        """

        if machine_id:

            if machine_id not in SHARE_FOLDER_CONFIG:
                raise ValueError(
                    f"Unknown AVI machine: {machine_id}"
                )

            return {
                machine_id: SHARE_FOLDER_CONFIG[machine_id]["path"]
            }

        return {
            machine: config["path"]
            for machine, config in SHARE_FOLDER_CONFIG.items()
        }

    # =====================================================
    # VALIDATE FILE NAME
    # =====================================================

    @staticmethod
    def is_valid_file(file_name: str) -> bool:
        """
        Chỉ nhận file .lot có --446_ trong tên.
        """

        return (
            file_name.lower().endswith(
                FPYAVIFileReader.FILE_EXTENSION
            )
            and
            FPYAVIFileReader.FILE_NAME_PATTERN
            in file_name
        )

    # =====================================================
    # SCAN FILE METADATA
    # =====================================================

    @staticmethod
    def scan_files(machine_id=None):
        """
        Quét Share Folder và lấy metadata.

        Không đọc nội dung file.
        Không parse file.
        Không thay đổi file nguồn.
        """

        results = []

        machine_folders = (
            FPYAVIFileReader.get_machine_folders(
                machine_id
            )
        )

        for machine, folder_path in machine_folders.items():

            folder = Path(folder_path)

            try:

                if not folder.is_dir():

                    print(
                        f"AVI folder not found: {folder}"
                    )

                    continue

                with os.scandir(folder) as entries:

                    for entry in entries:

                        try:

                            if not entry.is_file(
                                follow_symlinks=False
                            ):
                                continue

                            if not FPYAVIFileReader.is_valid_file(
                                entry.name
                            ):
                                continue

                            stat = entry.stat(
                                follow_symlinks=False
                            )

                            results.append({

                                "machine_id": machine,

                                "file_name": entry.name,

                                "file_path": entry.path,

                                "file_size": stat.st_size,

                                "file_modified_time":
                                    datetime.fromtimestamp(
                                        stat.st_mtime
                                    ),

                                "file_modified_timestamp":
                                    stat.st_mtime

                            })

                        except OSError as ex:

                            print(
                                f"Error reading metadata "
                                f"{entry.path}: {ex}"
                            )

            except OSError as ex:

                print(
                    f"Error scanning AVI folder "
                    f"{folder}: {ex}"
                )

        return results

    # =====================================================
    # DETECT NEW OR MODIFIED FILES
    # =====================================================

    @staticmethod
    def get_changed_files(
        file_index: dict,
        machine_id=None
    ):
        """
        So sánh metadata trên Share Folder
        với file index đã lưu.

        file_index có cấu trúc:

        {
            ("AVI-S01", "LOT001.lot"): {
                "file_size": 1024,
                "file_modified_timestamp": 1765000000.0
            }
        }

        Trả về file mới hoặc file đã thay đổi.
        """

        scanned_files = (
            FPYAVIFileReader.scan_files(
                machine_id=machine_id
            )
        )

        changed_files = []

        for file_info in scanned_files:

            file_key = (
                file_info["machine_id"],
                file_info["file_name"]
            )

            previous = file_index.get(
                file_key
            )

            # File chưa từng được xử lý
            if previous is None:

                changed_files.append(
                    file_info
                )

                continue

            # File thay đổi kích thước
            if (
                previous.get("file_size")
                != file_info["file_size"]
            ):

                changed_files.append(
                    file_info
                )

                continue

            # File thay đổi thời gian sửa
            if (
                previous.get("file_modified_timestamp")
                != file_info["file_modified_timestamp"]
            ):

                changed_files.append(
                    file_info
                )

        return changed_files

    # =====================================================
    # GET FILE METADATA
    # =====================================================

    @staticmethod
    def get_file_info(
        machine_id: str,
        file_name: str
    ):
        """
        Lấy metadata của một file cụ thể.

        Chỉ cho phép đọc file thuộc thư mục
        máy AVI đã cấu hình.
        """

        machine_folders = (
            FPYAVIFileReader.get_machine_folders(
                machine_id
            )
        )

        folder = Path(
            machine_folders[machine_id]
        )

        # Không cho phép truyền đường dẫn tùy ý
        if Path(file_name).name != file_name:
            raise ValueError(
                "Invalid file name"
            )

        if not FPYAVIFileReader.is_valid_file(
            file_name
        ):
            return None

        file_path = folder / file_name

        if file_path.is_symlink():
            return None

        if not file_path.is_file():
            return None

        stat = file_path.stat()

        return {

            "machine_id": machine_id,

            "file_name": file_name,

            "file_path": str(file_path),

            "file_size": stat.st_size,

            "file_modified_time":
                datetime.fromtimestamp(
                    stat.st_mtime
                ),

            "file_modified_timestamp":
                stat.st_mtime

        }