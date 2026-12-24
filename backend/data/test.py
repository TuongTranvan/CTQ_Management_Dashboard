import csv
import sys
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

try:
    import duckdb
    HAS_DUCKDB = True
except ImportError:
    HAS_DUCKDB = False

try:
    import openpyxl
    HAS_OPENPYXL = True
except ImportError:
    HAS_OPENPYXL = False


# ==============================================================================
# BANG ANH XA CHUAN TU FILE reflow_deflux_line_machine_config.py
# ==============================================================================
MACHINE_ID_TO_INFO = {
    # SMT1
    "2023-1100022": ("SMT1", "S1RF-A01"),
    "2024-1100104": ("SMT1", "S1RF-A02"),
    "2024-1100380": ("SMT1", "S1RF-A03"),
    "2025-1100068": ("SMT1", "S1RF-A04"),
    "2026-1100124": ("SMT1", "S1RF-A05"),
    # SMT2
    "2023-1100116": ("SMT2", "S2RF-A01"),
    "2024-1100396": ("SMT2", "S2RF-A03"),
    "2025-1100091": ("SMT2", "S2RF-A04"),
    "2026-1100147": ("SMT2", "S2RF-A05"),
    # SMT3
    "2023-1100115": ("SMT3", "S3RF-A01"),
    "2025-1100019": ("SMT3", "S3RF-A02"),
    "2025-1100512": ("SMT3", "S3RF-A03"),
    # Deflux (tên máy)
    "2023-1100121": ("Deflux", "FFC-A01"),
    "2025-1100094": ("Deflux", "FFC-A02"),
}

STATION_TO_LINE = {
    "961": "SMT1",
    "962": "SMT2",
    "963": "SMT3",
    "964": "Deflux1",
    "965": "Deflux2",
    "966": "Deflux3",
}


def get_app_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def detect_default_data_dir() -> Path:
    app_dir = get_app_dir()
    candidates = [
        app_dir,
        app_dir / "data",
        app_dir / "backend" / "data",
        app_dir.parent / "backend" / "data",
        Path(r"C:\Users\702305\Downloads\ToolPE1\backend\data"),
    ]
    for c in candidates:
        if (c / "reflow_ctq.parquet").exists() or (c / "deflux_ctq.parquet").exists():
            return c
    return app_dir


class TempUploadRateApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Temp Upload Rate Calculator - Theo Line & Week/Ngày")
        self.root.geometry("1260x720")
        self.root.minsize(1040, 580)
        self.root.configure(bg="#F1F5F9")

        self.data_dir_var = tk.StringVar(value=str(detect_default_data_dir()))
        self.process_var = tk.StringVar(value="Reflow")
        self.group_mode_var = tk.StringVar(value="WEEK")   # WEEK hoặc DATE
        self.line_level_var = tk.StringVar(value="MAIN")   # MAIN (SMT1/2/3, Deflux1/2/3) hoặc SUB (S1RF-A01...)
        self.line_filter_var = tk.StringVar(value="ALL")

        self.current_rows = []
        self._build_ui()
        self.refresh_data(reload_lines=True)

    def _build_ui(self):
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(2, weight=1)

        # HEADER
        header = tk.Frame(self.root, bg="#0F4C81", height=48)
        header.grid(row=0, column=0, sticky="ew")
        header.pack_propagate(False)

        tk.Label(
            header,
            text="TẠM TÍNH UPLOAD SUCCESS RATE THEO LINE & WEEK / NGÀY",
            font=("Segoe UI", 11, "bold"),
            fg="white",
            bg="#0F4C81",
        ).pack(side="left", padx=14)

        tk.Label(
            header,
            text="Rate tạm = (BACKUP + Pending CSV) / Total Strips",
            font=("Consolas", 9, "bold"),
            fg="#FDE047",
            bg="#0F4C81",
        ).pack(side="right", padx=14)

        # THANH DIEU KHIEN
        ctrl_card = tk.Frame(
            self.root,
            bg="white",
            highlightbackground="#CBD5E1",
            highlightthickness=1,
            padx=12,
            pady=10,
        )
        ctrl_card.grid(row=1, column=0, sticky="ew", padx=12, pady=(10, 6))
        ctrl_card.columnconfigure(1, weight=1)

        tk.Label(
            ctrl_card,
            text="Thư mục Parquet:",
            font=("Segoe UI", 9, "bold"),
            fg="#1E293B",
            bg="white",
        ).grid(row=0, column=0, sticky="w", padx=(0, 8), pady=(0, 8))

        ent_dir = tk.Entry(
            ctrl_card,
            textvariable=self.data_dir_var,
            font=("Consolas", 9),
            bg="#F8FAFC",
            fg="#0F172A",
            relief="flat",
            highlightbackground="#CBD5E1",
            highlightthickness=1,
        )
        ent_dir.grid(row=0, column=1, sticky="ew", ipady=4, padx=(0, 8), pady=(0, 8))

        tk.Button(
            ctrl_card,
            text="📂 Chọn thư mục...",
            font=("Segoe UI", 9, "bold"),
            fg="#1E293B",
            bg="#E2E8F0",
            activebackground="#CBD5E1",
            relief="flat",
            padx=10,
            pady=3,
            cursor="hand2",
            command=self.browse_data_dir,
        ).grid(row=0, column=2, pady=(0, 8))

        filter_row = tk.Frame(ctrl_card, bg="white")
        filter_row.grid(row=1, column=0, columnspan=3, sticky="ew")

        tk.Label(filter_row, text="Công đoạn:", font=("Segoe UI", 9, "bold"), fg="#1E293B", bg="white").pack(
            side="left", padx=(0, 4)
        )
        for proc in ("Reflow", "Deflux"):
            tk.Radiobutton(
                filter_row,
                text=proc,
                variable=self.process_var,
                value=proc,
                font=("Segoe UI", 9, "bold"),
                fg="#0F172A",
                bg="white",
                activebackground="white",
                cursor="hand2",
                command=self.on_process_or_level_changed,
            ).pack(side="left", padx=(0, 8))

        ttk.Separator(filter_row, orient="vertical").pack(side="left", fill="y", padx=8, pady=2)

        tk.Label(filter_row, text="Xem theo:", font=("Segoe UI", 9, "bold"), fg="#1E293B", bg="white").pack(
            side="left", padx=(0, 4)
        )
        for mode_val, mode_lbl in [("WEEK", "Tuần (Week)"), ("DATE", "Ngày (Date)")]:
            tk.Radiobutton(
                filter_row,
                text=mode_lbl,
                variable=self.group_mode_var,
                value=mode_val,
                font=("Segoe UI", 9, "bold"),
                fg="#0284C7",
                bg="white",
                activebackground="white",
                cursor="hand2",
                command=lambda: self.refresh_data(reload_lines=False),
            ).pack(side="left", padx=(0, 8))

        ttk.Separator(filter_row, orient="vertical").pack(side="left", fill="y", padx=8, pady=2)

        tk.Label(filter_row, text="Nhóm theo:", font=("Segoe UI", 9, "bold"), fg="#1E293B", bg="white").pack(
            side="left", padx=(0, 4)
        )
        for lvl_val, lvl_lbl in [("MAIN", "Line (SMT1/2/3, Deflux1/2/3)"), ("SUB", "Máy (S1RF-A01, FFC-A01...)")]:
            tk.Radiobutton(
                filter_row,
                text=lvl_lbl,
                variable=self.line_level_var,
                value=lvl_val,
                font=("Segoe UI", 9),
                fg="#1E293B",
                bg="white",
                activebackground="white",
                cursor="hand2",
                command=self.on_process_or_level_changed,
            ).pack(side="left", padx=(0, 6))

        self.cmb_line = ttk.Combobox(
            filter_row,
            textvariable=self.line_filter_var,
            values=["ALL"],
            state="readonly",
            width=15,
            font=("Segoe UI", 9),
        )
        self.cmb_line.pack(side="left", padx=(4, 10))
        self.cmb_line.bind("<<ComboboxSelected>>", lambda e: self.refresh_data(reload_lines=False))

        tk.Button(
            filter_row,
            text="↻ Tính lại",
            font=("Segoe UI", 9, "bold"),
            fg="white",
            bg="#16A34A",
            activebackground="#15803D",
            activeforeground="white",
            relief="flat",
            padx=12,
            pady=4,
            cursor="hand2",
            command=lambda: self.refresh_data(reload_lines=True),
        ).pack(side="left", padx=(0, 6))

        tk.Button(
            filter_row,
            text="📥 Xuất Excel / CSV",
            font=("Segoe UI", 9, "bold"),
            fg="white",
            bg="#0284C7",
            activebackground="#0369A1",
            activeforeground="white",
            relief="flat",
            padx=12,
            pady=4,
            cursor="hand2",
            command=self.export_table,
        ).pack(side="right")

        # BANG KET QUA
        table_card = tk.Frame(
            self.root,
            bg="white",
            highlightbackground="#CBD5E1",
            highlightthickness=1,
            padx=10,
            pady=10,
        )
        table_card.grid(row=2, column=0, sticky="nsew", padx=12, pady=(0, 12))
        table_card.columnconfigure(0, weight=1)
        table_card.rowconfigure(1, weight=1)

        self.lbl_status = tk.Label(
            table_card,
            text="Đang tải dữ liệu...",
            font=("Segoe UI", 9, "bold"),
            fg="#334155",
            bg="white",
            anchor="w",
        )
        self.lbl_status.grid(row=0, column=0, sticky="ew", pady=(0, 6))

        cols = (
            "period",
            "line_name",
            "total_strips",
            "backup_strips",
            "pending_strips",
            "fail_strips",
            "old_rate",
            "temp_rate",
        )
        self.tree = ttk.Treeview(table_card, columns=cols, show="headings")

        self.tree.heading("period", text="Tuần / Ngày")
        self.tree.heading("line_name", text="Line / Máy")
        self.tree.heading("total_strips", text="Tổng Strips (Total)")
        self.tree.heading("backup_strips", text="Đã vào BACKUP")
        self.tree.heading("pending_strips", text="Pending ở CSV")
        self.tree.heading("fail_strips", text="Fail / Error")
        self.tree.heading("old_rate", text="Rate cũ (Chỉ Backup)")
        self.tree.heading("temp_rate", text="Rate tạm (Backup + CSV)")

        self.tree.column("period", width=135, anchor="center")
        self.tree.column("line_name", width=130, anchor="center")
        self.tree.column("total_strips", width=140, anchor="center")
        self.tree.column("backup_strips", width=135, anchor="center")
        self.tree.column("pending_strips", width=135, anchor="center")
        self.tree.column("fail_strips", width=115, anchor="center")
        self.tree.column("old_rate", width=165, anchor="center")
        self.tree.column("temp_rate", width=185, anchor="center")

        style = ttk.Style()
        style.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"))
        style.configure("Treeview", font=("Consolas", 10), rowheight=26)

        self.tree.tag_configure("total_row", background="#DBEAFE", foreground="#1E3A8A", font=("Consolas", 10, "bold"))
        self.tree.tag_configure("subtotal_row", background="#E2E8F0", foreground="#0F172A", font=("Consolas", 10, "bold"))
        self.tree.tag_configure("good", background="#F0FDF4", foreground="#166534")
        self.tree.tag_configure("warn", background="#FEFCE8", foreground="#854D0E")
        self.tree.tag_configure("low", background="#FEF2F2", foreground="#991B1B")

        self.tree.grid(row=1, column=0, sticky="nsew")

        sc_y = ttk.Scrollbar(table_card, orient="vertical", command=self.tree.yview)
        sc_y.grid(row=1, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=sc_y.set)

    def browse_data_dir(self):
        chosen = filedialog.askdirectory(title="Chọn thư mục chứa file reflow_ctq.parquet / deflux_ctq.parquet")
        if chosen:
            self.data_dir_var.set(chosen)
            self.line_filter_var.set("ALL")
            self.refresh_data(reload_lines=True)

    def on_process_or_level_changed(self):
        self.line_filter_var.set("ALL")
        self.refresh_data(reload_lines=True)

    def _get_target_parquet(self) -> Path:
        base = Path(self.data_dir_var.get().strip())
        proc = self.process_var.get().lower()
        return base / f"{proc}_ctq.parquet"

    def _build_timestamp_sql_expr(self, cols: list) -> str:
        col_map = {c.lower(): c for c in cols}
        for candidate in ("out_time", "outtime", "work_date", "date", "timestamp", "time", "created_at"):
            if candidate in col_map:
                actual = col_map[candidate]
                return f"TRY_CAST(\"{actual}\" AS TIMESTAMP)"

        if "source_file" in col_map:
            actual = col_map["source_file"]
            return (
                f"TRY_STRPTIME("
                f"REGEXP_EXTRACT(CAST(\"{actual}\" AS VARCHAR), '(20[0-9]{{6}})', 1), "
                f"'%Y%m%d')"
            )
        return "NULL"

    def _build_line_sql_expr(self, cols: list) -> str:
        """Anh xa chuan sang SMT1/SMT2/SMT3, Deflux1/2/3 hoac ten may S1RF-A01, FFC-A01..."""
        col_map = {c.lower(): c for c in cols}
        level = self.line_level_var.get()  # "MAIN" hoac "SUB"

        mid_col = next((col_map[k] for k in ("machine_id", "equipment_id", "machine", "eqp_id") if k in col_map), None)
        st_col = next((col_map[k] for k in ("station", "station_id", "line_id", "st_id", "workstation") if k in col_map), None)
        line_col = next((col_map[k] for k in ("line", "smt_line") if k in col_map), None)
        sf_col = col_map.get("source_file")

        mid_sources = []
        if mid_col:
            mid_sources.append(f"TRIM(CAST(\"{mid_col}\" AS VARCHAR))")
        if sf_col:
            mid_sources.append(f"REGEXP_EXTRACT(CAST(\"{sf_col}\" AS VARCHAR), '(20[0-9]{{2}}-[0-9]{{7}})', 1)")
        mid_expr = f"COALESCE({', '.join(mid_sources)}, '')" if mid_sources else "''"

        st_sources = []
        if st_col:
            st_sources.append(f"TRIM(CAST(\"{st_col}\" AS VARCHAR))")
        if line_col:
            st_sources.append(f"TRIM(CAST(\"{line_col}\" AS VARCHAR))")
        if sf_col:
            st_sources.append(f"REGEXP_EXTRACT(CAST(\"{sf_col}\" AS VARCHAR), '(?:^|[^0-9])(96[1-6])(?:[^0-9]|$)', 1)")
        wrapped_st = [f"NULLIF({s}, '')" for s in st_sources]
        st_expr = f"COALESCE({', '.join(wrapped_st)}, '')" if wrapped_st else "''"


        cases = []

        if level == "SUB":
            for mid, (_, mach_name) in MACHINE_ID_TO_INFO.items():
                cases.append(f"WHEN {mid_expr} = '{mid}' THEN '{mach_name}'")
                if sf_col:
                    cases.append(f"WHEN CAST(\"{sf_col}\" AS VARCHAR) LIKE '%{mid}%' THEN '{mach_name}'")
        else:
            # 1. Uu tien ma tram 961..966 tu cot station hoac bat ky vi tri doc lap trong ten file
            for st_code, line_lbl in STATION_TO_LINE.items():
                cases.append(f"WHEN {st_expr} = '{st_code}' THEN '{line_lbl}'")
                if sf_col:
                    cases.append(
                        f"WHEN REGEXP_MATCHES(CAST(\"{sf_col}\" AS VARCHAR), '(?:^|[^0-9]){st_code}(?:[^0-9]|$)') "
                        f"THEN '{line_lbl}'"
                    )

            # 2. Anh xa theo Machine ID cho Reflow (SMT1, SMT2, SMT3)
            for mid, (line_lbl, _) in MACHINE_ID_TO_INFO.items():
                if line_lbl.startswith("SMT"):
                    cases.append(f"WHEN {mid_expr} = '{mid}' THEN '{line_lbl}'")
                    if sf_col:
                        cases.append(f"WHEN CAST(\"{sf_col}\" AS VARCHAR) LIKE '%{mid}%' THEN '{line_lbl}'")

            # 3. Neu cot line da ghi san ten SMT1..3 hoac Deflux1..3
            if line_col:
                cases.append(
                    f"WHEN UPPER(TRIM(CAST(\"{line_col}\" AS VARCHAR))) LIKE 'SMT%' "
                    f"OR UPPER(TRIM(CAST(\"{line_col}\" AS VARCHAR))) LIKE 'DEFLUX%' "
                    f"THEN TRIM(CAST(\"{line_col}\" AS VARCHAR))"
                )

            # 4. Fallback cuoi cung neu file Deflux khong ghi ma tram 964/965/966
            for mid, (line_lbl, _) in MACHINE_ID_TO_INFO.items():
                if line_lbl == "Deflux":
                    cases.append(f"WHEN {mid_expr} = '{mid}' THEN 'Deflux'")
                    if sf_col:
                        cases.append(f"WHEN CAST(\"{sf_col}\" AS VARCHAR) LIKE '%{mid}%' THEN 'Deflux'")

        if not cases:
            return "'Unknown'"
        return f"CASE {' '.join(cases)} ELSE 'Unknown' END"

    def refresh_data(self, reload_lines: bool = True):
        for r in self.tree.get_children():
            self.tree.delete(r)
        self.current_rows = []

        if not HAS_DUCKDB:
            messagebox.showerror(
                "Thiếu thư viện duckdb",
                "Chưa cài thư viện 'duckdb'. Hãy chạy lệnh:\npip install duckdb",
            )
            return

        pq_path = self._get_target_parquet()
        if not pq_path.exists():
            self.lbl_status.config(text=f"Không tìm thấy file: {pq_path}", fg="#DC2626")
            return

        pq_str = pq_path.as_posix()
        mode = self.group_mode_var.get()
        self.tree.heading("period", text="Tuần (Week)" if mode == "WEEK" else "Ngày (Date)")

        try:
            schema_df = duckdb.sql(f"DESCRIBE SELECT * FROM read_parquet('{pq_str}')").df()
            cols = schema_df["column_name"].tolist()
            col_lower_map = {c.lower(): c for c in cols}

            panel_col = col_lower_map.get("panel_sn", cols[0])
            folder_col = col_lower_map.get("source_folder")

            if not folder_col:
                self.lbl_status.config(
                    text=f"File {pq_path.name} không có cột Source_Folder!",
                    fg="#DC2626",
                )
                return

            ts_expr = self._build_timestamp_sql_expr(cols)
            line_expr = self._build_line_sql_expr(cols)

            if reload_lines:
                lines_df = duckdb.sql(
                    f"SELECT DISTINCT {line_expr} AS ln "
                    f"FROM read_parquet('{pq_str}') ORDER BY ln"
                ).df()
                line_opts = ["ALL"] + [x for x in lines_df["ln"].tolist() if x]
                self.cmb_line["values"] = line_opts
                if self.line_filter_var.get() not in line_opts:
                    self.line_filter_var.set("ALL")

            selected_line = self.line_filter_var.get()
            where_line = ""
            if selected_line != "ALL":
                safe_line = selected_line.replace("'", "''")
                where_line = f"WHERE {line_expr} = '{safe_line}'"

            if mode == "WEEK":
                period_expr = f"COALESCE('W' || STRFTIME({ts_expr}, '%V'), 'Unknown')"
                sort_key_expr = f"COALESCE(STRFTIME({ts_expr}, '%G-W%V'), '0000-W00')"
            else:
                period_expr = f"COALESCE(STRFTIME({ts_expr}, '%Y-%m-%d'), 'Unknown')"
                sort_key_expr = period_expr

            query = f"""
                WITH base AS (
                    SELECT
                        {sort_key_expr} AS sort_key,
                        {period_expr} AS period_lbl,
                        {line_expr} AS line_name,
                        CAST("{panel_col}" AS VARCHAR) AS panel_sn,
                        CAST("{folder_col}" AS VARCHAR) AS src_folder
                    FROM read_parquet('{pq_str}')
                    {where_line}
                ),
                dedup AS (
                    SELECT
                        sort_key,
                        period_lbl,
                        line_name,
                        panel_sn,
                        MIN(
                            CASE
                                WHEN src_folder = '/CSV/BACKUP' THEN 1
                                WHEN src_folder = '/CSV' THEN 2
                                ELSE 3
                            END
                        ) AS status_code
                    FROM base
                    WHERE panel_sn IS NOT NULL AND panel_sn <> ''
                    GROUP BY sort_key, period_lbl, line_name, panel_sn
                )
                SELECT
                    sort_key,
                    period_lbl,
                    line_name,
                    COUNT(*) AS total_strips,
                    SUM(CASE WHEN status_code = 1 THEN 1 ELSE 0 END) AS backup_strips,
                    SUM(CASE WHEN status_code = 2 THEN 1 ELSE 0 END) AS pending_strips,
                    SUM(CASE WHEN status_code = 3 THEN 1 ELSE 0 END) AS fail_strips
                FROM dedup
                GROUP BY sort_key, period_lbl, line_name
                ORDER BY sort_key DESC, line_name ASC
            """

            df = duckdb.sql(query).df()
            if df.empty:
                self.lbl_status.config(
                    text=f"File {pq_path.name} không có dữ liệu phù hợp bộ lọc.",
                    fg="#D97706",
                )
                return

            tot_all = int(df["total_strips"].sum())
            tot_bkp = int(df["backup_strips"].sum())
            tot_pnd = int(df["pending_strips"].sum())
            tot_fail = int(df["fail_strips"].sum())

            old_tot_pct = (tot_bkp * 100.0 / tot_all) if tot_all > 0 else 0.0
            new_tot_pct = ((tot_bkp + tot_pnd) * 100.0 / tot_all) if tot_all > 0 else 0.0

            # 1. Dong TONG CONG
            grand_row = (
                "TỔNG CỘNG",
                selected_line,
                f"{tot_all:,}",
                f"{tot_bkp:,}",
                f"{tot_pnd:,}",
                f"{tot_fail:,}",
                f"{old_tot_pct:.2f}%",
                f"{new_tot_pct:.2f}%",
            )
            self.tree.insert("", "end", values=grand_row, tags=("total_row",))
            self.current_rows.append(grand_row)

            # 2. Tong theo tung Line / May
            if selected_line == "ALL" and df["line_name"].nunique() > 1:
                line_grp = (
                    df.groupby("line_name", as_index=False)[
                        ["total_strips", "backup_strips", "pending_strips", "fail_strips"]
                    ]
                    .sum()
                    .sort_values("line_name")
                )
                for _, lr in line_grp.iterrows():
                    lt = int(lr["total_strips"])
                    lb = int(lr["backup_strips"])
                    lp = int(lr["pending_strips"])
                    lf = int(lr["fail_strips"])
                    lo_pct = (lb * 100.0 / lt) if lt > 0 else 0.0
                    ln_pct = ((lb + lp) * 100.0 / lt) if lt > 0 else 0.0
                    sub_row = (
                        "Tổng theo Line",
                        str(lr["line_name"]),
                        f"{lt:,}",
                        f"{lb:,}",
                        f"{lp:,}",
                        f"{lf:,}",
                        f"{lo_pct:.2f}%",
                        f"{ln_pct:.2f}%",
                    )
                    self.tree.insert("", "end", values=sub_row, tags=("subtotal_row",))
                    self.current_rows.append(sub_row)

            # 3. Tung dong chi tiet
            for _, r in df.iterrows():
                p_str = str(r["period_lbl"])
                l_str = str(r["line_name"])
                t_cnt = int(r["total_strips"])
                b_cnt = int(r["backup_strips"])
                p_cnt = int(r["pending_strips"])
                f_cnt = int(r["fail_strips"])

                o_pct = (b_cnt * 100.0 / t_cnt) if t_cnt > 0 else 0.0
                n_pct = ((b_cnt + p_cnt) * 100.0 / t_cnt) if t_cnt > 0 else 0.0

                if n_pct >= 98.0:
                    tag = "good"
                elif n_pct >= 90.0:
                    tag = "warn"
                else:
                    tag = "low"

                row_vals = (
                    p_str,
                    l_str,
                    f"{t_cnt:,}",
                    f"{b_cnt:,}",
                    f"{p_cnt:,}",
                    f"{f_cnt:,}",
                    f"{o_pct:.2f}%",
                    f"{n_pct:.2f}%",
                )
                self.tree.insert("", "end", values=row_vals, tags=(tag,))
                self.current_rows.append(row_vals)

            self.lbl_status.config(
                text=(
                    f"{pq_path.name}  |  Chế độ: {mode}  |  Lọc: {selected_line}  |  "
                    f"Rate cũ: {old_tot_pct:.2f}%  -->  Rate tạm (Backup + CSV): {new_tot_pct:.2f}%"
                ),
                fg="#166534",
            )

        except Exception as ex:
            self.lbl_status.config(text=f"Lỗi đọc dữ liệu: {ex}", fg="#DC2626")
            messagebox.showerror("Lỗi truy vấn Parquet", str(ex))

    def export_table(self):
        if not self.current_rows:
            messagebox.showwarning("Trống", "Chưa có dữ liệu để xuất!")
            return

        proc = self.process_var.get()
        mode = self.group_mode_var.get()
        line = self.line_filter_var.get()
        default_name = f"Temp_Upload_Rate_{proc}_{mode}_{line}"

        if HAS_OPENPYXL:
            fp = filedialog.asksaveasfilename(
                defaultextension=".xlsx",
                initialfile=default_name,
                filetypes=[("Excel Workbook", "*.xlsx"), ("CSV File", "*.csv")],
            )
        else:
            fp = filedialog.asksaveasfilename(
                defaultextension=".csv",
                initialfile=default_name,
                filetypes=[("CSV File", "*.csv")],
            )

        if not fp:
            return

        headers = [
            "Tuan / Ngay",
            "Line / May",
            "Tong Strips (Total)",
            "Da vao BACKUP",
            "Pending o CSV",
            "Fail / Error",
            "Rate cu (Chi Backup)",
            "Rate tam (Backup + CSV)",
        ]

        try:
            if fp.lower().endswith(".xlsx") and HAS_OPENPYXL:
                wb = openpyxl.Workbook()
                ws = wb.active
                ws.title = f"{proc}_{mode}"
                ws.append(headers)
                for row in self.current_rows:
                    ws.append(list(row))
                wb.save(fp)
            else:
                with open(fp, "w", newline="", encoding="utf-8-sig") as f:
                    writer = csv.writer(f)
                    writer.writerow(headers)
                    writer.writerows(self.current_rows)

            messagebox.showinfo("Xuất file thành công", f"Đã lưu báo cáo tại:\n{fp}")
        except Exception as ex:
            messagebox.showerror("Lỗi xuất file", str(ex))


if __name__ == "__main__":
    root = tk.Tk()
    app = TempUploadRateApp(root)
    root.mainloop()
