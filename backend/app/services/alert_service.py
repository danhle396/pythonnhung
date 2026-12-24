from __future__ import annotations

import datetime as dt
import logging
import threading
import time

import numpy as np
from sqlalchemy import select

from app.core.config import Settings
from app.db.models import Alert, Device, Notification, Telemetry
from app.db.session import as_utc, session_scope


def fmt_duration(sec: float) -> str:
    """22 → 'khoảng 22 giây'; 300 → 'khoảng 5 phút'; 5700 → 'khoảng 1 giờ 35 phút'."""
    sec = max(0, round(sec))
    if sec < 60:
        return f"khoảng {sec} giây"
    m = round(sec / 60)
    return f"khoảng {m} phút" if m < 60 else f"khoảng {m // 60} giờ" + (f" {m % 60} phút" if m % 60 else "")

log = logging.getLogger(__name__)


def _slope_per_min(ts: np.ndarray, y: np.ndarray) -> float:
    if len(y) < 3:
        return 0.0
    t = (ts - ts[0]) / 60.0
    tc = t - t.mean()
    den = float(np.dot(tc, tc))
    return float(np.dot(tc, y - y.mean()) / den) if den > 0 else 0.0


class AlertService:
    def __init__(self, settings: Settings, notifier, publisher, hub):
        self.s = settings
        self.notifier = notifier
        self.publisher = publisher
        self.hub = hub
        self.lock = threading.RLock()
        self.last_notify: dict[tuple, float] = {}
        self.edge_level: dict[str, int] = {}
        self.cloud_level: dict[str, int] = {}

    def on_edge_alert(self, a, recv_t: float | None = None):
        all_clear = False  # khí về cấp 0 sau một đợt đã lên cấp 2–3 (kể cả khi hạ dần qua cấp 1) → gửi tin an toàn
        with self.lock, session_scope() as s:
            if a.seq is not None:
                dup = s.scalars(select(Alert).where(Alert.device_id == a.device_id, Alert.seq == a.seq,
                                                    Alert.ts == a.ts)).first()
                if dup:
                    return dup
            row = Alert(device_id=a.device_id, ts=a.ts, seq=a.seq, type=a.type, level=a.level,
                        prev_level=a.prev_level, cause=a.cause, gas_ppm=a.gas_ppm, source="edge",
                        message=", ".join(a.action) if a.action else None)
            s.add(row)
            s.flush()
            if a.type in ("gas", "test"):
                self.edge_level[a.device_id] = a.level
                if a.level == 0:
                    self.cloud_level[a.device_id] = 0
                    all_clear = a.type == "gas" and (a.prev_level or 0) >= 2
                    for o in s.scalars(select(Alert).where(Alert.device_id == a.device_id,
                                                           Alert.resolved_at.is_(None), Alert.level > 0,
                                                           Alert.type.in_(["gas", "test"]))):
                        o.resolved_at = dt.datetime.now(dt.timezone.utc)
                        all_clear = all_clear or (a.type == o.type == "gas" and o.level >= 2)
            s.expunge(row)
        self.hub.publish_threadsafe("alert", self.to_dict(row))
        self.dispatch(row, recv_t=recv_t, all_clear=all_clear)
        return row

    def dispatch(self, a: Alert, reminder=False, force=False, recv_t: float | None = None,
                 all_clear=False):
        channels = []
        if a.type == "test":
            return []
        if a.type in ("device_offline", "device_down", "device_online", "sensor_fault"):
            channels = ["telegram"]
        elif a.level >= 3:
            channels = ["telegram", "email"]
        elif a.level == 2:
            channels = ["telegram"]
        elif all_clear:
            channels = ["telegram"]
        if not channels:
            return []
        key = (a.device_id, a.type, a.level)
        now = time.time()
        if not (reminder or force or all_clear):
            last = self.last_notify.get(key)
            escalated = (a.prev_level or 0) < a.level
            if last and now - last < self.s.notify_cooldown_s and not escalated:
                return []
        self.last_notify[key] = now
        text = self.notifier.format_alert(a, reminder=reminder)
        sent = []
        for ch in channels:
            t0 = time.time()
            if ch == "telegram":
                ok = self.notifier.telegram(text, alert_id=a.id if a.level >= 2 else None)
            else:
                ok = self.notifier.email(f"[AIoT VKU] Cấp {a.level} — {a.device_id}", text.replace("\n", "<br>"))
            ts = as_utc(a.ts)
            e2e_ms = (time.time() - ts.timestamp()) * 1000 if ts else None
            with session_scope() as s:
                s.add(Notification(alert_id=a.id, channel=ch, ok=ok, latency_ms=e2e_ms, text=text[:2000]))
                al = s.get(Alert, a.id)
                if al:
                    al.notified_at = dt.datetime.now(dt.timezone.utc)
                    al.notify_count = (al.notify_count or 0) + 1
            log.info("Thông báo %s cấp %s qua %s (ok=%s, %.0f ms gửi, e2e %.0f ms)", a.device_id, a.level, ch, ok,
                     (time.time() - t0) * 1000, e2e_ms or -1)
            sent.append(ch)
        return sent

    def ack(self, alert_id: int, by: str) -> bool:
        now = dt.datetime.now(dt.timezone.utc)
        with session_scope() as s:
            a = s.get(Alert, alert_id)
            if a is None:
                return False
            for o in s.scalars(select(Alert).where(Alert.device_id == a.device_id, Alert.ack_ts.is_(None),
                                                   Alert.ts <= a.ts)):
                o.acknowledged_by, o.ack_ts = by, now
            a.acknowledged_by, a.ack_ts = by, now
            dev = a.device_id
        self.hub.publish_threadsafe("ack", {"alert_id": alert_id, "by": by, "device_id": dev})
        return True

    def reminders(self):
        """Nhắc lại cảnh báo khí cấp 3 khi khí chưa hết (chưa có tin cấp 0) và chưa ai bấm xác nhận."""
        now = dt.datetime.now(dt.timezone.utc)
        with session_scope() as s:
            rows = s.scalars(select(Alert).where(Alert.level >= 3, Alert.ack_ts.is_(None), Alert.type == "gas",
                                                 Alert.resolved_at.is_(None), Alert.notify_count < 60)).all()
            due = [r for r in rows if r.notified_at is None
                   or (now - as_utc(r.notified_at)).total_seconds() >= self.s.reminder_every_s]
            for r in due:
                s.expunge(r)
        for r in due:
            self.dispatch(r, reminder=True)
        return len(due)

    def evaluate(self, device_id: str, now: dt.datetime | None = None) -> int:
        now = now or dt.datetime.now(dt.timezone.utc)
        since = now - dt.timedelta(minutes=max(self.s.escalation_window_min, 60))
        with session_scope() as s:
            rows = s.execute(select(Telemetry.ts, Telemetry.gas_ppm, Telemetry.edge_risk, Telemetry.temp_dht,
                                    Telemetry.hum).where(Telemetry.device_id == device_id, Telemetry.ts >= since,
                                                         Telemetry.ts <= now).order_by(Telemetry.ts)).all()
        rows = [r for r in rows if r.gas_ppm is not None]
        if len(rows) < 20:
            return 0
        ts = np.array([as_utc(r.ts).timestamp() for r in rows])
        ppm = np.array([r.gas_ppm for r in rows], dtype=float)
        edge = int(rows[-1].edge_risk or 0)
        win = ts >= (now.timestamp() - self.s.escalation_window_min * 60)
        cause, level = [], 0
        if win.sum() >= 20:
            tw, pw = ts[win], ppm[win]
            half = len(tw) // 2
            s_all = _slope_per_min(tw, pw)
            s1, s2 = _slope_per_min(tw[:half], pw[:half]), _slope_per_min(tw[half:], pw[half:])
            thr = self.s.escalation_slope_ppm_min
            if s_all >= thr and s1 > 0.3 * thr and s2 > 0.3 * thr:
                if edge >= 1:
                    level = min(edge + 1, 3)
                elif pw[-1] >= 150:
                    level = 1
                cause.append(f"ppm_rising_{s_all:.0f}ppm/min_{self.s.escalation_window_min}min")
        prev_cloud = self.cloud_level.get(device_id, 0)
        if level > edge and level > prev_cloud:
            self.cloud_level[device_id] = level
            self._raise_cloud(device_id, level, edge, cause, float(ppm[-1]), now)
            return level
        if edge == 0 and level == 0:
            self.cloud_level[device_id] = 0
        return 0

    def _raise_cloud(self, device_id, level, edge, cause, ppm, now):
        with session_scope() as s:
            row = Alert(device_id=device_id, ts=now, type="gas", level=level, prev_level=edge, cause=cause,
                        gas_ppm=ppm, source="cloud", message="Cloud xác nhận/leo thang theo ngữ cảnh dài hạn")
            s.add(row)
            s.flush()
            s.expunge(row)
        self.publisher.cmd(device_id, "escalate", level=level)
        log.warning("Cloud leo thang %s: cấp %d -> %d (%s)", device_id, edge, level, cause)
        self.hub.publish_threadsafe("alert", self.to_dict(row))
        self.dispatch(row, force=True)

    def mark_seen(self, device_ids):
        """Trạm gửi số trở lại: đóng cảnh báo mất kết nối đang mở và báo "có lại kết nối" (một lần mỗi lần mất)."""
        now = dt.datetime.now(dt.timezone.utc)
        back = []
        with session_scope() as s:
            for dev in device_ids:
                opened = s.scalars(select(Alert).where(Alert.device_id == dev,
                                                       Alert.type.in_(("device_offline", "device_down")),
                                                       Alert.resolved_at.is_(None)).order_by(Alert.ts.desc())).all()
                off = [o for o in opened if o.type == "device_offline"]
                if not off:
                    continue
                for o in opened:
                    o.resolved_at = now
                # Mất từ lúc nhận số cuối cùng (không phải lúc broker báo, vì broker có thể báo trễ ~20 s)
                first_off = as_utc(off[-1].ts)
                last = s.scalars(select(Telemetry.ts).where(Telemetry.device_id == dev, Telemetry.ts <= first_off)
                                 .order_by(Telemetry.ts.desc()).limit(1)).first()
                start = min(as_utc(last), first_off) if last is not None else first_off
                lost = (now - start).total_seconds()
                since = f"{fmt_duration(lost)} (từ {start.astimezone(self.notifier.tz):%H:%M:%S %d/%m})"
                # 3 mức (người dùng đặt 2026-12-17): < offline_after_s (1 phút) = Wi-Fi chập chờn;
                # 1–10 phút = chưa rõ; > station_run_gap_min (10 phút) = hết pin hoặc rút nguồn
                if lost < self.s.offline_after_s:  # trạm tự nối lại sau 22,5 s khi Wi-Fi chập chờn
                    cause, msg = ["reconnect", "short"], (
                        f"Mất kết nối ngắn {since}. Nguyên nhân: Wi-Fi chập chờn (dưới "
                        f"{fmt_duration(self.s.offline_after_s).removeprefix('khoảng ')}), lượt pin vẫn tiếp tục.")
                elif lost < self.s.station_run_gap_min * 60:
                    cause, msg = ["reconnect", "medium"], (
                        f"Mất kết nối {since}. Nguyên nhân chưa rõ: mất Wi-Fi lâu hoặc trạm khởi động lại "
                        f"(1–{self.s.station_run_gap_min} phút); lượt pin vẫn tiếp tục.")
                else:  # lâu: trạm đã tắt (hết pin, rút nguồn) rồi được bật lại
                    cause, msg = ["reconnect", "long"], (
                        f"Mất kết nối lâu {since}. Nguyên nhân: hết pin hoặc rút nguồn (quá "
                        f"{self.s.station_run_gap_min} phút); bắt đầu lượt pin mới.")
                row = Alert(device_id=dev, ts=now, type="device_online", level=0, prev_level=None, cause=cause,
                            source="cloud", message=msg)
                s.add(row)
                s.flush()
                s.expunge(row)
                back.append(row)
        for row in back:
            self.hub.publish_threadsafe("alert", self.to_dict(row))
            self.dispatch(row)

    def device_offline(self, device_id, reason=""):
        now = dt.datetime.now(dt.timezone.utc)
        with session_scope() as s:
            d = s.get(Device, device_id)
            seen = as_utc(d.last_seen) if d is not None and d.last_seen is not None else None
            why = ("broker báo trạm mất kết nối (hết pin, mất Wi-Fi hoặc rút nguồn)" if reason.startswith("LWT")
                   else f"không nhận được số đo quá {self.s.offline_after_s} giây")
            last = f"Lần cuối nhận số lúc {seen.astimezone(self.notifier.tz):%H:%M:%S %d/%m}. " if seen else ""
            row = Alert(device_id=device_id, ts=now, type="device_offline", level=1, prev_level=None,
                        cause=["no_data" if not reason else "lwt"], source="cloud",
                        message=f"{last}Lý do: {why}. Sẽ báo lại khi trạm có kết nối.")
            s.add(row)
            s.flush()
            s.expunge(row)
        self.hub.publish_threadsafe("alert", self.to_dict(row))
        self.dispatch(row)

    def check_offline(self):
        now = dt.datetime.now(dt.timezone.utc)
        lim = now - dt.timedelta(seconds=self.s.offline_after_s)
        newly = []
        with session_scope() as s:
            for d in s.scalars(select(Device).where(Device.status == "online")):
                if d.last_seen is not None and as_utc(d.last_seen) < lim:
                    d.status = "offline"
                    newly.append(d.id)
        for dev in newly:
            self.device_offline(dev, reason=f"Không nhận dữ liệu > {self.s.offline_after_s} s")
        self.check_long_offline(now)
        return newly

    def check_long_offline(self, now=None):
        """Mất kết nối quá station_run_gap_min phút (mốc chốt lượt pin) → báo thêm một tin: hết pin hoặc rút nguồn.
        Wi-Fi chập chờn chỉ làm mất vài chục giây (trạm tự nối lại sau 22,5 s), nên mất lâu hơn mốc này là trạm đã tắt."""
        now = now or dt.datetime.now(dt.timezone.utc)
        gap = dt.timedelta(minutes=self.s.station_run_gap_min)
        rows = []
        with session_scope() as s:
            for d in s.scalars(select(Device).where(Device.status == "offline")):
                if d.last_seen is None or now - as_utc(d.last_seen) < gap:
                    continue
                open_off = s.scalars(select(Alert).where(Alert.device_id == d.id, Alert.type == "device_offline",
                                                         Alert.resolved_at.is_(None))).first()
                open_down = s.scalars(select(Alert).where(Alert.device_id == d.id, Alert.type == "device_down",
                                                          Alert.resolved_at.is_(None))).first()
                if open_off is None or open_down is not None:
                    continue
                seen = as_utc(d.last_seen)
                row = Alert(device_id=d.id, ts=now, type="device_down", level=1, prev_level=None, cause=["long_offline"],
                            source="cloud",
                            message=f"Trạm đã mất kết nối {fmt_duration((now - seen).total_seconds())} "
                                    f"(lần cuối nhận số lúc {seen.astimezone(self.notifier.tz):%H:%M:%S %d/%m}), quá "
                                    f"{self.s.station_run_gap_min} phút. Nguyên nhân: hết pin hoặc rút nguồn "
                                    f"(Wi-Fi chập chờn chỉ mất vài chục giây). Lượt pin kết thúc lúc "
                                    f"{seen.astimezone(self.notifier.tz):%H:%M:%S}; khi trạm chạy lại là lượt mới.")
                s.add(row)
                s.flush()
                s.expunge(row)
                rows.append(row)
        for row in rows:
            self.hub.publish_threadsafe("alert", self.to_dict(row))
            self.dispatch(row)
        return rows

    @staticmethod
    def to_dict(a: Alert) -> dict:
        return {c.name: getattr(a, c.name) for c in Alert.__table__.columns}
