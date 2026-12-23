import pandas as pd
from datetime import datetime

today = datetime.now().date()

def check_fail_strip(parquet_file):
    df = pd.read_parquet(parquet_file)

    df["StartTime"] = pd.to_datetime(df["StartTime"], errors="coerce")

    today_df = df[df["StartTime"].dt.date == today]

    result_col = next(
        (c for c in df.columns if c.lower() in ["result", "status", "judge"]),
        None,
    )

    strip_col = next(
        (c for c in df.columns if "strip" in c.lower()),
        None,
    )

    if not result_col or not strip_col:
        print(f"{parquet_file}: Không tìm thấy cột Result hoặc Strip")
        return

    fail_strip = (
        today_df[
            today_df[result_col]
            .astype(str)
            .str.upper()
            .ne("PASS")
        ][strip_col]
        .nunique()
    )

    print(f"{parquet_file}: {fail_strip:,} FAIL strips")


check_fail_strip("data/reflow_ctq.parquet")
check_fail_strip("data/deflux_ctq.parquet")
