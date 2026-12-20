from __future__ import annotations

import datetime as dt
import logging
import threading
import time

import pandas as pd

from app.core.config import Settings
from sqlalchemy import select

from app.db.models import Forecast, GoogleRainObs, Telemetry
from app.db.session import session_scope

log = logging.getLogger(__name__)


class ForecastService:
    def __init__(self, settings: Settings, publisher, hub, notifier=None):
        self.s = settings
        self.publisher = publisher
        self.hub = hub
        self.notifier = notifier
        self._fc = None
        self._calib = None
        self._nwp = None  # (lúc lấy, DataFrame)
        self._om = None  # (lúc lấy, DataFrame) số Open-Meteo gần đây, đầu vào dự phòng khi trạm không gửi số
        self.lock = threading.Lock()
        self.last_run: dict | None = None

    def forecaster(self):
        if self._fc is None:
            from aiot_ml.forecast_infer import Forecaster
            self._fc = Forecaster(self.s.ml_registry)
        return self._fc

    def reload(self):
        self._fc = None

    STATION_COLS = ("temp_dht", "temp_bmp", "hum", "pressure_msl", "dew_point", "lux", "rain_level")

    def station_run(self, device_id: str) -> pd.DataFrame | None:
        """Số đo thô của lượt chạy liên tục hiện tại (cột ts UTC + STATION_COLS), hoặc None.

        Lượt chạy bắt đầu sau khoảng mất dữ liệu cuối cùng > station_run_gap_min phút (rút nguồn, hết pin). Trạm im lặng
        quá station_fresh_min phút thì lượt chạy coi như đã kết thúc → None (không dự báo từ số liệu cũ).
        """
        now = dt.datetime.now(dt.timezone.utc)
        since = now - dt.timedelta(hours=self.s.station_input_hours)
        cols = [getattr(Telemetry, c) for c in self.STATION_COLS]
        with session_scope() as s:
            rows = s.execute(select(Telemetry.ts, *cols).where(Telemetry.device_id == device_id, Telemetry.ts >= since)
                             .order_by(Telemetry.ts)).all()
        if not rows:
            return None
        df = pd.DataFrame(rows, columns=["ts", *self.STATION_COLS])
        df["ts"] = pd.to_datetime(df["ts"], utc=True)
        if (pd.Timestamp(now) - df["ts"].iloc[-1]) > pd.Timedelta(minutes=self.s.station_fresh_min):
            return None
        new_run = df["ts"].diff() > pd.Timedelta(minutes=self.s.station_run_gap_min)
        start = int(new_run.to_numpy().nonzero()[0][-1]) if new_run.any() else 0
        return df.iloc[start:].reset_index(drop=True)

    def build_input(self, device_id: str):
        """Đầu vào mô hình nhiệt/ẩm (và mưa LightGBM dự phòng) = số đo của trạm trong lượt chạy liên tục hiện tại,
        trung bình theo giờ (giờ địa phương), đã chuẩn hoá như Open-Meteo. Mô hình vẫn huấn luyện trên Open-Meteo
        2021–2025; trạm chỉ là đầu vào. Lượt chạy ngắn hơn 24 h thì các đặc trưng trễ chưa có được điền như lúc huấn luyện.
        """
        if not self.s.use_station_input:
            return None
        run = self.station_run(device_id)
        if run is None:
            return None
        from aiot_ml import features as fe
        run.index = run.pop("ts").dt.tz_convert(self.s.station_tz).dt.tz_localize(None)
        hourly = run.astype(float).resample("1h").mean()
        lvl = run["rain_level"].astype(float)
        wet_minute = ((lvl >= 1).astype(float).where(lvl.notna()).resample("1min").mean() > 0.5).astype(float)
        wet_minutes = wet_minute.resample("1h").sum()
        hourly["rain_level"] = (wet_minutes >= self.s.rain_wet_min_minutes).astype(float).where(hourly["hum"].notna()
                                                                                              | hourly["rain_level"].notna())
        can = fe.station_to_canonical(hourly)
        if can[["temp", "hum", "pres"]].dropna().empty:
            return None
        return can

    def _openmeteo_recent(self) -> pd.DataFrame | None:
        """Số Open-Meteo theo giờ 3 ngày gần nhất (Forecast API, past_days), nhớ đệm nwp_cache_min phút."""
        now = time.time()
        if self._om and now - self._om[0] < self.s.nwp_cache_min * 60:
            return self._om[1]
        from aiot_ml.fetch_open_meteo import fetch_recent
        try:
            df = fetch_recent(past_days=3)
            self._om = (now, df)
            return df
        except Exception as e:  # noqa: BLE001
            log.warning("Không lấy được số Open-Meteo gần đây: %s", e)
            return self._om[1] if self._om and now - self._om[0] < 6 * 3600 else None

    def openmeteo_input(self) -> pd.DataFrame | None:
        """Đầu vào dự phòng khi trạm không gửi số: số Open-Meteo theo giờ tới giờ hiện tại (không lấy giờ tương lai),
        chuẩn hoá như dữ liệu huấn luyện (open_meteo_to_canonical). Mô hình vốn học trên Open-Meteo nên không cần đổi."""
        if not self.s.use_openmeteo_fallback:
            return None
        df = self._openmeteo_recent()
        if df is None or df.empty:
            return None
        from aiot_ml import features as fe
        t_now = pd.Timestamp.now(tz=self.s.station_tz).tz_localize(None).floor("h")
        can = fe.open_meteo_to_canonical(df[df.index <= t_now])
        if len(can[["temp", "hum"]].dropna()) < self.forecaster().min_hours():
            return None
        return can

    def nwp(self) -> pd.DataFrame | None:
        """Dự báo số trị Open-Meteo (giờ địa phương), nhớ đệm nwp_cache_min phút; lỗi mạng → bản cũ nếu còn ≤ 6 giờ."""
        if not self.s.use_nwp_input:
            return None
        now = time.time()
        if self._nwp and now - self._nwp[0] < self.s.nwp_cache_min * 60:
            return self._nwp[1]
        from aiot_ml.fetch_open_meteo import fetch_nwp
        try:
            df = fetch_nwp(lat=self.s.station_lat, lon=self.s.station_lon)
            self._nwp = (now, df)
            return df
        except Exception as e:
            log.warning("Không lấy được dự báo Open-Meteo cho mô hình nhiệt/ẩm: %s", e)
            return self._nwp[1] if self._nwp and now - self._nwp[0] < 6 * 3600 else None

    # ------------------------------------------------------------------ xác suất mưa (miễn phí)
    def _ensemble_members(self):
        from aiot_ml import rain_ensemble as re_
        return re_.fetch_members(self.s.station_lat, self.s.station_lon, self.s.station_tz, forecast_days=3)

    def calibration(self) -> dict:
        if self._calib is None:
            from aiot_ml import rain_ensemble as re_
            self._calib = re_.load_calibration(self.s.rain_calib_path)
        return self._calib

    def station_rain_level(self, device_id: str) -> int | None:
        """Mức mưa YL-83 mới nhất (máy chủ tính từ rain_raw lúc nhận, xem ingest.rain_level_from_mv)
        nếu số đo còn mới (≤ station_fresh_min phút), ngược lại None."""
        since = dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=self.s.station_fresh_min)
        with session_scope() as s:
            return s.scalars(select(Telemetry.rain_level).where(Telemetry.device_id == device_id, Telemetry.ts >= since)
                             .order_by(Telemetry.ts.desc()).limit(1)).first()

    def ensemble_rain(self, device_id: str, t_local: pd.Timestamp):
        """Mưa từng giờ +1/+3/+6 h = ensemble đã hiệu chỉnh theo Google + điều chỉnh trạm (≤ rain_max_dev_pct)."""
        if not self.s.use_rain_ensemble:
            return None
        from aiot_ml import rain_ensemble as re_
        from aiot_ml.forecast_infer import ForecastItem
        try:
            members = self._ensemble_members()
        except Exception as e:
            log.warning("Không lấy được Open-Meteo Ensemble: %s", e)
            return None
        calib = self.calibration()
        level = self.station_rain_level(device_id)
        out = []
        for h in (1, 3, 6):
            f = re_.features_at(members, t_local + pd.Timedelta(hours=h))
            base = re_.predict_pct(f, calib) if f else None
            if base is None:
                continue
            adj, why = re_.station_adjustment(h, level)
            v = re_.blend(base, adj, self.s.rain_max_dev_pct)
            out.append(ForecastItem("rain_prob", h, v / 100, None, None, f"{calib['version']}+station",
                                    "Ensemble + trạm", {"source": "ensemble", "base": base / 100, "adj": adj,
                                                        "reason": why, "station_rain_level": level}))
            out.append(ForecastItem("rain_ens", h, base / 100, None, None, calib["version"], "Ensemble",
                                    {"source": "ensemble"}))
        return out or None

    def record_google(self, entries, user: str | None = None) -> dict:
        """Lưu số Google nhập tay [(giờ địa phương, %)] kèm đặc trưng ensemble của đúng giờ đó, chụp ngay lúc nhập."""
        from aiot_ml import rain_ensemble as re_
        members = self._ensemble_members()
        saved, skipped = [], []
        now = dt.datetime.now(dt.timezone.utc)
        with session_scope() as s:
            for t, pct in entries:
                t = pd.Timestamp(t)
                f = re_.features_at(members, t)
                if not f:
                    skipped.append(t.isoformat())
                    continue
                valid = t.tz_localize(self.s.station_tz).tz_convert("UTC").to_pydatetime()
                s.add(GoogleRainObs(entered_at=now, valid_at=valid, google_pct=float(pct), features=f, entered_by=user))
                saved.append(t.isoformat())
        return {"saved": saved, "skipped": skipped}

    def google_comparison(self, limit: int = 200) -> dict:
        """Số Google đã nhập so với dự báo ensemble (hiệu chỉnh hiện tại) và cấu hình mặc định."""
        from aiot_ml import rain_ensemble as re_
        calib = self.calibration()
        with session_scope() as s:
            obs = s.scalars(select(GoogleRainObs).order_by(GoogleRainObs.valid_at.desc(), GoogleRainObs.id.desc())).all()
            rows = [{"id": o.id, "entered_at": o.entered_at, "valid_at": o.valid_at, "google_pct": o.google_pct,
                     "pred_pct": re_.predict_pct(o.features or {}, calib),
                     "default_pct": re_.predict_pct(o.features or {}, re_.DEFAULT_CALIB)} for o in obs]
        err = [abs(r["pred_pct"] - r["google_pct"]) for r in rows if r["pred_pct"] is not None]
        metrics = {"n": len(err), "MAE": round(sum(err) / len(err), 2) if err else None,
                   "within10": round(sum(e <= 10 for e in err) / len(err), 3) if err else None}
        cal = {k: calib.get(k) for k in ("version", "threshold", "weights", "n", "metrics")}
        cal["isotonic"] = bool(calib.get("isotonic"))
        return {"rows": rows[:limit], "metrics": metrics, "min_fit_rows": re_.MIN_FIT_ROWS, "calibration": cal}

    def calibrate(self) -> dict:
        """Học lại hiệu chỉnh từ toàn bộ số Google đã nhập, lưu JSON và dùng ngay cho lượt dự báo sau."""
        from aiot_ml import rain_ensemble as re_
        with session_scope() as s:
            rows = [{"features": o.features, "google_pct": o.google_pct, "issued_at": o.entered_at.isoformat()}
                    for o in s.scalars(select(GoogleRainObs).order_by(GoogleRainObs.entered_at, GoogleRainObs.id))]
        calib = re_.fit_calibration(rows)
        re_.save_calibration(calib, self.s.rain_calib_path)
        self._calib = calib
        log.info("Hiệu chỉnh mưa mới %s: %s", calib["version"], calib["metrics"])
        return calib

    def run_once(self, device_id: str | None = None) -> dict:
        device_id = device_id or self.s.default_device_id
        with self.lock:
            t0 = time.perf_counter()
            st_in, src_in = self.build_input(device_id), "station"
            if st_in is None:  # trạm không gửi số → vẫn dự báo nhiệt/ẩm từ số Open-Meteo gần đây
                st_in, src_in = self.openmeteo_input(), "open-meteo"
            items, t_local = [], None
            if st_in is not None:
                t_local, items = self.forecaster().predict(st_in, source=src_in, nwp=self.nwp())
            if t_local is None:
                t_local = pd.Timestamp.now(tz=self.s.station_tz).tz_localize(None).floor("h")
            rain = self.ensemble_rain(device_id, pd.Timestamp(t_local))
            if rain:
                # LightGBM mưa vẫn chạy nhưng chỉ lưu để so sánh (rain_ml); số hiển thị là ensemble + trạm
                ml = [type(i)("rain_ml", i.horizon, i.value, None, None, i.model_ver, i.model_name, i.extra)
                      for i in items if i.target == "rain_prob"]
                items = [i for i in items if i.target != "rain_prob"] + rain + ml
            if not items:
                log.warning("Bỏ qua lượt dự báo %s: trạm không có lượt chạy đang hoạt động và không có ensemble", device_id)
                self.last_run = {"device_id": device_id, "source": "unavailable", "items": [],
                                 "elapsed_ms": (time.perf_counter() - t0) * 1000}
                return self.last_run
            source = "+".join(x for x, ok in ((src_in, st_in is not None), ("ensemble", bool(rain))) if ok)
            issued = pd.Timestamp(t_local).tz_localize(self.s.station_tz).tz_convert("UTC").to_pydatetime()
            now = dt.datetime.now(dt.timezone.utc)
            with session_scope() as s:
                for it in items:
                    s.add(Forecast(device_id=device_id, created_at=now, issued_for=issued, horizon=it.horizon,
                                   target=it.target, value=it.value, lower=it.lower, upper=it.upper,
                                   model_ver=it.model_ver, source=it.extra.get("source", source)))
            payload = self.payload(device_id, issued, items, source)
            self.publisher.forecast(device_id, payload)
            self.hub.publish_threadsafe("forecast", payload)
            payload["elapsed_ms"] = (time.perf_counter() - t0) * 1000
            self.last_run = payload
            log.info("Forecast %s (%s, %d mục, %.0f ms)", device_id, source, len(items), payload["elapsed_ms"])
            return payload

    @staticmethod
    def payload(device_id, issued, items, source):
        get = {(i.target, i.horizon): i for i in items}
        parts = []
        if ("temp", 1) in get:
            parts.append(f"1h {get[('temp', 1)].value:.1f}C")
        if ("temp", 3) in get:
            parts.append(f"3h {get[('temp', 3)].value:.1f}C")
        if ("rain_prob", 3) in get:
            parts.append(f"Mua3h {get[('rain_prob', 3)].value * 100:.0f}%")
        return {"device_id": device_id, "ts": int(issued.timestamp()), "source": source,
                "rain_source": "ensemble" if any(i.target == "rain_ens" for i in items) else "lightgbm",
                "items": [{"target": i.target, "h": i.horizon, "value": round(i.value, 3),
                           "lower": None if i.lower is None else round(i.lower, 3),
                           "upper": None if i.upper is None else round(i.upper, 3), "model_ver": i.model_ver}
                          for i in items],
                "summary": " ".join(parts)[:60]}

    @staticmethod
    def _vn(x: float, nd: int = 1) -> str:
        """Số kiểu Việt Nam: dấu phẩy thập phân."""
        return f"{x:.{nd}f}".replace(".", ",")

    def current_reading(self, device_id: str) -> dict | None:
        """Số đo mới nhất của trạm (giờ địa phương), kể cả khi đã cũ — người gọi tự xét độ mới."""
        with session_scope() as s:
            row = s.execute(select(Telemetry.ts, Telemetry.temp_dht, Telemetry.hum, Telemetry.rain_level)
                            .where(Telemetry.device_id == device_id).order_by(Telemetry.ts.desc()).limit(1)).first()
        if row is None:
            return None
        ts = pd.Timestamp(row.ts)
        ts = (ts.tz_localize("UTC") if ts.tzinfo is None else ts).tz_convert(self.s.station_tz)
        return {"ts": ts, "temp": row.temp_dht, "hum": row.hum, "rain_level": row.rain_level}

    def daily_summary(self, device_id: str | None = None):
        """Tin tóm tắt gửi Telegram (mỗi summary_every_h giờ): số đo hiện tại + dự báo theo giờ đồng hồ."""
        device_id = device_id or self.s.default_device_id
        p = self.run_once(device_id)
        it = {(i["target"], i["h"]): i for i in p["items"]}
        now = pd.Timestamp.now(tz=self.s.station_tz)
        v = self._vn
        lines = [f"🌤 <b>Thời tiết VKU, Đà Nẵng — {now:%H:%M %d/%m}</b>", ""]

        cur = self.current_reading(device_id)
        fresh = cur is not None and (now - cur["ts"]) <= pd.Timedelta(minutes=self.s.station_fresh_min)
        if fresh:
            parts = ([f"{v(cur['temp'])} °C"] if cur["temp"] is not None else []) \
                + ([f"ẩm {v(cur['hum'], 0)} %"] if cur["hum"] is not None else []) \
                + ([("đang mưa" if cur["rain_level"] >= 1 else "không mưa")] if cur["rain_level"] is not None else [])
            lines.append("<b>Bây giờ</b> (đo tại trạm): " + " · ".join(parts))
        elif cur is not None:
            lines.append(f"<b>Bây giờ</b>: trạm không gửi số từ {cur['ts']:%H:%M %d/%m}")
        else:
            lines.append("<b>Bây giờ</b>: chưa có số đo của trạm")

        if p["items"]:
            issued = pd.Timestamp(p["ts"], unit="s", tz="UTC").tz_convert(self.s.station_tz)
            lines += ["", "<b>Dự báo</b>"]
            for h in (1, 3, 6):
                t, hu, r = it.get(("temp", h)), it.get(("hum", h)), it.get(("rain_prob", h))
                parts = ([f"{v(t['value'])} °C"] if t else []) + ([f"ẩm {v(hu['value'], 0)} %"] if hu else []) \
                    + ([f"mưa {v(r['value'] * 100, 0)} %"] if r else [])
                if parts:
                    lines.append(f"{issued + pd.Timedelta(hours=h):%H:%M}: " + " · ".join(parts))
            if not any(k[0] == "temp" for k in it):
                lines.append("(Trạm không gửi số và không lấy được số Open-Meteo nên chưa có dự báo nhiệt và ẩm.)")
            elif p["source"].startswith("open-meteo"):
                lines.append("(Trạm không gửi số: nhiệt và ẩm dự báo từ số Open-Meteo, là nhiệt ngoài trời nên "
                             "thường thấp hơn số đo trong vỏ trạm.)")
        else:
            lines += ["", "Chưa có dự báo: trạm không gửi số và không lấy được dự báo mưa."]
        lines += ["", "<i>Nhiệt độ đo trong vỏ trạm, thường cao hơn ngoài trời vài độ do mạch điện toả nhiệt. "
                      "Mưa là khả năng có mưa trong giờ đó.</i>"]
        text = "\n".join(lines)
        self.last_summary_sent = bool(self.notifier.telegram(text)) if self.notifier else False
        return text

    def send_weather_now(self, device_id: str | None = None) -> dict:
        """Nút "Gửi thời tiết qua Telegram" trên dashboard: gửi ngay tin giống tin 3 giờ/lần."""
        text = self.daily_summary(device_id)
        return {"sent": self.last_summary_sent, "text": text}
