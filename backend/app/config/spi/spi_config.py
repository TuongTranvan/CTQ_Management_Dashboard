from pathlib import Path

# Đường dẫn thực tế trên Share Folder (như ảnh Explorer: \\v1cifsn1\v1smtlog$\SPI_Dashboard_DB)
SPI_DASHBOARD_DIR = Path(r"\\v1cifsn1\v1smtlog$\SPI_Dashboard_DB")

SPI_SUBDIRS = {
    "summary_yield": SPI_DASHBOARD_DIR / "summary_yield",
    "unit_defect_summary": SPI_DASHBOARD_DIR / "unit_defect_summary",
    "comp_defect_summary": SPI_DASHBOARD_DIR / "comp_defect_summary",
    "defect_details": SPI_DASHBOARD_DIR / "defect_details",
}

# Tự động sinh danh sách đầy đủ A01 -> A05 cho SMT1, SMT2, SMT3, SMT4
# Hỗ trợ cả các kiểu đặt tên file: S1SPI-A01, S1SPIA01, S1SP-A01, S1SPA01
SPI_MACHINES: dict[str, str] = {}
for line_idx in range(1, 5):
    line_name = f"SMT{line_idx}"
    for mach_idx in range(1, 6):
        num_str = f"{mach_idx:02d}"
        variants = [
            f"S{line_idx}SPI-A{num_str}",
            f"S{line_idx}SPIA{num_str}",
            f"S{line_idx}SP-A{num_str}",
            f"S{line_idx}SPA{num_str}",
        ]
        for v in variants:
            SPI_MACHINES[v] = line_name

# Thời gian lưu Cache trên RAM (giây) để phục vụ 20-30 người dùng đồng thời
SPI_CACHE_TTL = 60
