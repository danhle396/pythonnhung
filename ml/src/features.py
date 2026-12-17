from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from . import prep as pp

from .config import STATION

TARGETS = ["temp", "hum"]  # áp suất chỉ là feature đầu vào, không dự báo
HORIZONS = [1, 3, 6]
RAIN_MM = 0.1
LUX_PER_WM2 = 120.0


def dew_point(temp_c, rh):
    a, b = 17.62, 243.12
    rh = np.clip(np.asarray(rh, dtype=float), 1e-3, 100)
    g = np.log(rh / 100.0) + a * np.asarray(temp_c, dtype=float) / (b + np.asarray(temp_c, dtype=float))
    return b * g / (a - g)


def heat_index(temp_c, rh):
    T = np.asarray(temp_c, dtype=float) * 9 / 5 + 32
    R = np.asarray(rh, dtype=float)
    hi = (-42.379 + 2.04901523 * T + 10.14333127 * R - 0.22475541 * T * R - 6.83783e-3 * T * T
          - 5.481717e-2 * R * R + 1.22874e-3 * T * T * R + 8.5282e-4 * T * R * R - 1.99e-6 * T * T * R * R)
    out = (hi - 32) * 5 / 9
    return np.where(np.asarray(temp_c) < 27, temp_c, out)


def sea_level_pressure(p_station_hpa, temp_c, alt_m=STATION["alt_m"]):
    p = np.asarray(p_station_hpa, dtype=float)
    t = np.asarray(temp_c, dtype=float)
    return p * (1 - 0.0065 * alt_m / (t + 0.0065 * alt_m + 273.15)) ** (-5.257)


def solar_cos_zenith(times: pd.DatetimeIndex, lat=STATION["lat"], lon=STATION["lon"], tz_offset_h=7.0):
    t = pd.DatetimeIndex(times) - pd.Timedelta(minutes=30)
    doy = t.day_of_year.values
    hour = t.hour.values + t.minute.values / 60.0
    gamma = 2 * np.pi / 365 * (doy - 1 + (hour - 12) / 24)
    decl = (0.006918 - 0.399912 * np.cos(gamma) + 0.070257 * np.sin(gamma) - 0.006758 * np.cos(2 * gamma)
            + 0.000907 * np.sin(2 * gamma) - 0.002697 * np.cos(3 * gamma) + 0.00148 * np.sin(3 * gamma))
    eqt = 229.18 * (0.000075 + 0.001868 * np.cos(gamma) - 0.032077 * np.sin(gamma)
                    - 0.014615 * np.cos(2 * gamma) - 0.040849 * np.sin(2 * gamma))
    tst = hour * 60 + eqt + 4 * lon - 60 * tz_offset_h
    ha = np.deg2rad(tst / 4 - 180)
    phi = np.deg2rad(lat)
    return np.clip(np.sin(phi) * np.sin(decl) + np.cos(phi) * np.cos(decl) * np.cos(ha), -1, 1)


def clear_sky_ghi(cos_z):
    cz = np.asarray(cos_z, dtype=float)
    out = np.zeros_like(cz)
    m = cz > 0.02
    out[m] = 1098 * cz[m] * np.exp(-0.057 / cz[m])
    return out


def open_meteo_to_canonical(df: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    out["temp"] = df["temperature_2m"]
    out["hum"] = df["relative_humidity_2m"]
    out["pres"] = df["pressure_msl"]
    out["dew"] = df["dew_point_2m"]
    cz = solar_cos_zenith(df.index)
    ghi_c = clear_sky_ghi(cz)
    out["sky"] = np.where(ghi_c > 50, np.clip(df["shortwave_radiation"] / np.maximum(ghi_c, 1), 0, 1.5), np.nan)
    out["is_rain"] = (df["precipitation"].fillna(0) >= RAIN_MM).astype(float)
    out["precip_mm"] = df["precipitation"]
    return out


LUX_PER_WM2 = 110.0  # quy đổi gần đúng ánh sáng mặt trời: 1 W/m² bức xạ ≈ 110 lux
PRES_CLIM_PATH = Path(__file__).resolve().parents[1] / "models" / "pres_climatology.json"


@lru_cache(maxsize=1)
def _pres_table() -> np.ndarray:
    return np.asarray(json.loads(PRES_CLIM_PATH.read_text(encoding="utf-8"))["pressure_msl"], dtype=float)


def pressure_climatology(index: pd.DatetimeIndex) -> np.ndarray:
    """Áp suất mực nước biển trung bình 2021–2025 theo (tháng, giờ địa phương), lấy từ dữ liệu huấn luyện Open-Meteo.

    Dùng thay BMP280 (đã cháy, 17/12/2026): giữ đúng mức áp suất và dao động ngày (thuỷ triều khí quyển ~3,6 hPa)
    mà mô hình đã thấy lúc huấn luyện; các đặc trưng xu hướng áp suất khi đó chỉ còn phần dao động ngày bình thường.
    """
    idx = pd.DatetimeIndex(index)
    return _pres_table()[idx.month.values - 1, idx.hour.values]


def station_to_canonical(df: pd.DataFrame) -> pd.DataFrame:
    """Số đo trạm (index giờ địa phương, đã lấy trung bình theo giờ) → cùng các cột với open_meteo_to_canonical.

    temp = DHT22 (thiếu thì BMP280), pres = áp suất quy về mực nước biển; lượt chạy thiếu áp suất ở bất kỳ giờ nào
    (BMP280 cháy) thì cả lượt dùng pressure_climatology, không trộn số thật với số khí hậu (tránh bước nhảy giả),
    sky = bức xạ ước từ lux (BH1750) / trời quang,
    is_rain = YL-83 có báo mưa (rain_level ≥ 1, mức do máy chủ tính từ rain_raw) trong giờ đó. Không có lượng mưa mm.
    """
    out = pd.DataFrame(index=df.index)
    out["temp"] = df["temp_dht"].fillna(df["temp_bmp"]) if "temp_bmp" in df else df["temp_dht"]
    out["hum"] = df["hum"]
    pres = df["pressure_msl"] if "pressure_msl" in df else pd.Series(np.nan, index=df.index)
    if pres.isna().any():
        pres = pd.Series(pressure_climatology(df.index), index=df.index)
    out["pres"] = pres
    dew = df["dew_point"] if "dew_point" in df else pd.Series(np.nan, index=df.index)
    out["dew"] = dew.fillna(pd.Series(dew_point(out["temp"], out["hum"]), index=df.index))
    ghi_c = clear_sky_ghi(solar_cos_zenith(df.index))
    out["sky"] = np.where(ghi_c > 50, np.clip(df["lux"] / LUX_PER_WM2 / np.maximum(ghi_c, 1), 0, 1.5), np.nan)
    out["is_rain"] = (df["rain_level"] >= 1).astype(float).where(df["rain_level"].notna())
    out["precip_mm"] = np.nan
    return out


def clean(df: pd.DataFrame, max_gap_h=3) -> pd.DataFrame:
    df = df.asfreq("1h")
    out = df.copy()
    for c in ["temp", "hum", "pres", "dew"]:
        x = out[c].to_numpy(dtype=float, copy=True)
        x[pp.rolling_zscore_outlier_mask(x, window=49, z_thr=6.0)] = np.nan
        out[c] = pp.interpolate_gaps(x, max_gap=max_gap_h)
    out["is_rain"] = out["is_rain"].fillna(0.0)
    return out


NWP_H = (1, 3, 6)


def nwp_features(nwp: pd.DataFrame | None, index: pd.DatetimeIndex) -> pd.DataFrame:
    """Đặc trưng "thời tiết sắp tới" từ dự báo số trị Open-Meteo (cột NWP_VARS, index giờ địa phương), tại mỗi giờ t:
    nwp_dT{k}/nwp_dH{k} = mức thay đổi nhiệt/ẩm Open-Meteo dự báo từ t tới t+k, nwp_cc{k} = mây lúc t+k (nwp_cc0 lúc t),
    nwp_pr{k} = tổng mưa dự báo t+1..t+k (mm). Chỉ dùng mức THAY ĐỔI của nhiệt/ẩm, không dùng giá trị tuyệt đối,
    để trạm lệch mức nền (mạch toả nhiệt trong vỏ) không làm đầu vào khác với lúc huấn luyện. Không có nwp → NaN."""
    cols = ["nwp_cc0"] + [f"nwp_{n}{k}" for k in NWP_H for n in ("dT", "dH", "cc", "pr")]
    if nwp is None or not len(nwp):
        return pd.DataFrame(np.nan, index=index, columns=cols)
    n = nwp[~nwp.index.duplicated()].sort_index().asfreq("1h")
    T, H = n["temperature_2m"].astype(float), n["relative_humidity_2m"].astype(float)
    C, P = n["cloud_cover"].astype(float), n["precipitation"].astype(float)
    out = pd.DataFrame(index=n.index)
    out["nwp_cc0"] = C
    for k in NWP_H:
        out[f"nwp_dT{k}"] = T.shift(-k) - T
        out[f"nwp_dH{k}"] = H.shift(-k) - H
        out[f"nwp_cc{k}"] = C.shift(-k)
        out[f"nwp_pr{k}"] = P.rolling(k).sum().shift(-k)
    return out[cols].reindex(index)


def build_features(df: pd.DataFrame, nwp: pd.DataFrame | None = None) -> pd.DataFrame:
    """Đặc trưng tại mỗi giờ: nhiệt, ẩm, điểm sương, mây (ước từ bức xạ), mưa của chính điểm đo + nwp_features.
    Không dùng áp suất (BMP280 của trạm đã cháy, 17/12/2026; mô hình huấn luyện lại không có áp suất)."""
    f = pd.DataFrame(index=df.index)
    T, H, D = (df[c].to_numpy(dtype=float) for c in ["temp", "hum", "dew"])
    R = df["is_rain"].to_numpy(dtype=float)
    S = np.nan_to_num(df["sky"].to_numpy(dtype=float), nan=0.0)
    f["temp"], f["hum"], f["dew"] = T, H, D
    f["dpd"] = T - D
    f["sky"] = S
    f["is_rain"] = R
    for name, x in [("temp", T), ("hum", H)]:
        L = pp.lag_matrix(x, [1, 2, 3, 6, 12, 24])
        for j, lag in enumerate([1, 2, 3, 6, 12, 24]):
            f[f"{name}_d{lag}"] = x - L[:, j]
        for w in (3, 6, 24):
            f[f"{name}_mean{w}"] = pp.rolling_stat(x, w, "mean") - x
            f[f"{name}_std{w}"] = pp.rolling_stat(x, w, "std")
    f["dpd_d3"] = f["dpd"] - pp.lag_matrix(f["dpd"].to_numpy(), [3])[:, 0]
    for w in (3, 6, 24):
        f[f"rain_frac{w}"] = pp.rolling_stat(R, w, "mean")
    since = np.zeros(len(R))
    c = 72.0
    for i, r in enumerate(R):
        c = 0.0 if r > 0 else min(c + 1.0, 72.0)
        since[i] = c
    f["hours_since_rain"] = since
    f["sky_mean3"] = pp.rolling_stat(S, 3, "mean")
    f["sky_d1"] = S - pp.lag_matrix(S, [1])[:, 0]
    idx = pd.DatetimeIndex(df.index)
    f["hour_sin"], f["hour_cos"] = pp.cyclic_encode(idx.hour.values, 24)
    f["doy_sin"], f["doy_cos"] = pp.cyclic_encode(idx.day_of_year.values, 365.25)
    f["cos_zenith"] = solar_cos_zenith(idx)
    return pd.concat([f, nwp_features(nwp, idx)], axis=1)


def build_targets(df: pd.DataFrame, horizons=HORIZONS) -> pd.DataFrame:
    t = pd.DataFrame(index=df.index)
    for c in TARGETS:
        x = df[c].to_numpy(dtype=float)
        for h in horizons:
            fut = np.full(len(x), np.nan)
            fut[:-h] = x[h:]
            t[f"{c}_{h}h"] = fut - x
    R = df["is_rain"].to_numpy(dtype=float)
    for h in horizons:
        fut = np.full(len(R), np.nan)
        win = np.lib.stride_tricks.sliding_window_view(R, h)
        fut[:len(R) - h] = win[1:].max(axis=1) if h > 0 else R
        t[f"rain_{h}h"] = fut
    return t


def seasonal_naive(df: pd.DataFrame, target: str, h: int) -> np.ndarray:
    x = df[target].to_numpy(dtype=float)
    pred = np.full(len(x), np.nan)
    lag = 24 - h
    pred[lag:] = x[:-lag] - x[lag:]
    return pred


FEATURE_COLUMNS: list[str] | None = None


def feature_columns(f: pd.DataFrame) -> list[str]:
    return list(f.columns)
