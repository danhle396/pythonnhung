"""Tạo ml/models/pres_climatology.json: áp suất mực nước biển trung bình theo (tháng, giờ địa phương) 2021–2025.

Nguồn: chính file dữ liệu huấn luyện mô hình nhiệt/ẩm (Open-Meteo, giờ Asia/Ho_Chi_Minh). Dùng thay BMP280 đã cháy.
Dùng:  python tools/make_pres_climatology.py
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "ml" / "data" / "external" / "vku_hourly_2021_2025.csv"
OUT = ROOT / "ml" / "models" / "pres_climatology.json"


def main() -> None:
    d = pd.read_csv(SRC, parse_dates=["time"])
    g = d.groupby([d["time"].dt.month, d["time"].dt.hour])["pressure_msl"].mean().unstack()
    assert g.shape == (12, 24) and not g.isna().any(axis=None)
    OUT.write_text(json.dumps({
        "source": SRC.relative_to(ROOT).as_posix(), "years": "2021-2025", "unit": "hPa",
        "layout": "pressure_msl[month-1][hour], giờ địa phương",
        "pressure_msl": g.round(2).values.tolist()}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Đã ghi {OUT} (tháng 12: {g.loc[12].min():.1f}–{g.loc[12].max():.1f} hPa)")


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    main()
