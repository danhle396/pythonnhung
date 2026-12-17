from __future__ import annotations

USAGE = """Tải lịch sử thời tiết theo giờ tại VKU từ Open-Meteo Historical API (miễn phí, không cần key).

    python -m aiot_ml.fetch_open_meteo --start 2021-01-01 --end 2025-12-31
Kết quả: ml/data/external/vku_hourly_<start>_<end>.csv

    python -m aiot_ml.fetch_open_meteo --nwp --start 2024-01-01 --end 2026-12-16
Dự báo số trị PHÁT HÀNH TRƯỚC ÍT NHẤT 1 NGÀY (Previous Runs API, biến *_previous_day1, đủ 4 biến từ 03/2024)
→ ml/data/external/vku_nwp_<start>_<end>.csv, cột đã bỏ hậu tố. Dùng làm đặc trưng "thời tiết sắp tới".
Không dùng Historical Forecast API: chuỗi đó ghép từ lượt chạy mới nhất nên giá trị ở t+6 giờ là dự báo phát hành sát
t+6, tức đã chứa thông tin tương lai (thử 17/12/2026: mức thay đổi nhiệt của nó gần trùng số tái phân tích, mưa F1 = 1).
"""

import argparse
import datetime as dt
import time
from pathlib import Path

import pandas as pd
import requests

from .config import DATA_DIR, STATION

ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
PREV_RUNS_URL = "https://previous-runs-api.open-meteo.com/v1/forecast"
NWP_VARS = ["temperature_2m", "relative_humidity_2m", "cloud_cover", "precipitation"]
NWP_SUFFIX = "_previous_day1"


def _strip_suffix(df: pd.DataFrame) -> pd.DataFrame:
    return df.rename(columns={c: c.removesuffix(NWP_SUFFIX) for c in df.columns})
HOURLY_VARS = ["temperature_2m", "relative_humidity_2m", "dew_point_2m", "surface_pressure",
               "pressure_msl", "precipitation", "rain", "shortwave_radiation", "cloud_cover"]


def _get(url, params, retries=4):
    for k in range(retries):
        try:
            r = requests.get(url, params=params, timeout=60, headers={"User-Agent": "vku-aiot-station/1.0"})
            r.raise_for_status()
            return r.json()
        except Exception as e:
            if k == retries - 1:
                raise
            wait = 2 ** k * 3
            print(f"  lỗi {e!r}, thử lại sau {wait}s")
            time.sleep(wait)


def fetch_archive(start: str, end: str, lat=STATION["lat"], lon=STATION["lon"], url=ARCHIVE_URL,
                  hourly=HOURLY_VARS) -> pd.DataFrame:
    frames = []
    s = dt.date.fromisoformat(start)
    e = dt.date.fromisoformat(end)
    while s <= e:
        chunk_end = min(dt.date(s.year, 12, 31), e)
        print(f"  tải {s} -> {chunk_end}")
        js = _get(url, {"latitude": lat, "longitude": lon, "start_date": s.isoformat(),
                        "end_date": chunk_end.isoformat(), "hourly": ",".join(hourly),
                                "timezone": STATION["tz"]})
        frames.append(pd.DataFrame(js["hourly"]))
        s = chunk_end + dt.timedelta(days=1)
    df = pd.concat(frames, ignore_index=True)
    df["time"] = pd.to_datetime(df["time"])
    return df.drop_duplicates("time").set_index("time").sort_index()


def fetch_recent(past_days=7, lat=STATION["lat"], lon=STATION["lon"]) -> pd.DataFrame:
    js = _get(FORECAST_URL, {"latitude": lat, "longitude": lon, "past_days": past_days, "forecast_days": 1,
                             "hourly": ",".join(HOURLY_VARS), "timezone": STATION["tz"]})
    df = pd.DataFrame(js["hourly"])
    df["time"] = pd.to_datetime(df["time"])
    return df.set_index("time").sort_index()


def fetch_nwp(past_days=1, forecast_days=2, lat=STATION["lat"], lon=STATION["lon"], timeout=30) -> pd.DataFrame:
    """Dự báo phát hành trước 1 ngày (NWP_VARS, giờ địa phương, index không múi giờ) cho đặc trưng nwp_* lúc suy luận;
    cùng nguồn với dữ liệu huấn luyện để đầu vào cùng phân phối."""
    r = requests.get(PREV_RUNS_URL, params={"latitude": lat, "longitude": lon, "past_days": past_days,
                                            "forecast_days": forecast_days,
                                            "hourly": ",".join(v + NWP_SUFFIX for v in NWP_VARS),
                                            "timezone": STATION["tz"]},
                     timeout=timeout, headers={"User-Agent": "vku-aiot-station/1.0"})
    r.raise_for_status()
    df = _strip_suffix(pd.DataFrame(r.json()["hourly"]))
    df["time"] = pd.to_datetime(df["time"])
    return df.set_index("time").sort_index()


def main(argv=None):
    ap = argparse.ArgumentParser(description=USAGE)
    ap.add_argument("--start", default="2021-01-01")
    ap.add_argument("--end", default="2025-12-31")
    ap.add_argument("--out", default=None)
    ap.add_argument("--nwp", action="store_true", help="tải dự báo số trị đã lưu trữ thay cho số liệu tái phân tích")
    a = ap.parse_args(argv)
    name = "vku_nwp" if a.nwp else "vku_hourly"
    out = Path(a.out) if a.out else DATA_DIR / "external" / f"{name}_{a.start[:4]}_{a.end[:4]}.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    df = _strip_suffix(fetch_archive(a.start, a.end, url=PREV_RUNS_URL, hourly=[v + NWP_SUFFIX for v in NWP_VARS])) \
        if a.nwp else fetch_archive(a.start, a.end)
    df.to_csv(out)
    print(f"Đã lưu {len(df)} dòng ({df.index.min()} -> {df.index.max()}) vào {out}")
    print(df.describe().T[["mean", "min", "max"]].round(2))


if __name__ == "__main__":
    main()
