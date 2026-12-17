from __future__ import annotations

import datetime as dt
import json
import logging
import queue
import threading
import time
from collections import OrderedDict

import paho.mqtt.client as mqtt
from pydantic import ValidationError
from sqlalchemy import select

from app.core.config import Settings
from app.db.models import Command, Device, DeviceConfig, Telemetry
from app.db.session import session_scope
from app.schemas.payloads import AckIn, AlertIn, StatusIn, TelemetryIn

log = logging.getLogger(__name__)
TELEMETRY_COLS = [c.name for c in Telemetry.__table__.columns if c.name not in ("received_at", "extra")]


MIN_VALID_EPOCH = 1577836800


def insert_ignore(session, table, rows):
    if not rows:
        return 0
    dialect = session.bind.dialect.name
    if dialect == "postgresql":
        from sqlalchemy.dialects.postgresql import insert
    else:
        from sqlalchemy.dialects.sqlite import insert
    pk = list(table.primary_key.columns)[0]
    res = session.execute(insert(table).values(rows).on_conflict_do_nothing().returning(pk))
    return len(res.fetchall())


def rain_level_from_mv(mv: int | None, s: Settings) -> int | None:
    """Mức mưa 0–3 từ điện áp YL-83 (mV) theo ngưỡng của máy chủ; rain_level board gửi lên không được dùng."""
    if mv is None:
        return None
    if mv >= s.rain_mv_dry:
        return 0
    if mv >= s.rain_mv_drizzle:
        return 1
    if mv >= s.rain_mv_moderate:
        return 2
    return 3


class Deduper:

    def __init__(self, maxlen=20000):
        self.seen = OrderedDict()
        self.maxlen = maxlen

    def check_and_add(self, key) -> bool:
        if key in self.seen:
            self.seen.move_to_end(key)
            return False
        self.seen[key] = None
        if len(self.seen) > self.maxlen:
            self.seen.popitem(last=False)
        return True


class MqttService:
    def __init__(self, settings: Settings, publisher, hub, alert_service):
        self.s = settings
        self.publisher = publisher
        self.hub = hub
        self.alerts = alert_service
        self.q: queue.Queue = queue.Queue(maxsize=50000)
        self.dedupe = Deduper()
        self.client: mqtt.Client | None = None
        self.stop_evt = threading.Event()
        self.worker: threading.Thread | None = None
        self.stats = {"received": 0, "telemetry": 0, "duplicates": 0, "invalid": 0, "alerts": 0, "batches": 0,
                      "connected": False, "latency_ms_last": None}

    def start(self):
        self.worker = threading.Thread(target=self._work, name="ingest-worker", daemon=True)
        self.worker.start()
        if not self.s.mqtt_enabled:
            log.info("MQTT bị tắt (MQTT_ENABLED=false)")
            return
        c = mqtt.Client(callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
                        client_id=f"aiot-backend-{int(time.time())}", clean_session=True)
        if self.s.mqtt_user:
            c.username_pw_set(self.s.mqtt_user, self.s.mqtt_pass)
        c.on_connect = self._on_connect
        c.on_disconnect = self._on_disconnect
        c.on_message = self._on_message
        c.reconnect_delay_set(1, 30)
        c.connect_async(self.s.mqtt_host, self.s.mqtt_port, keepalive=30)
        c.loop_start()
        self.client = c
        self.publisher.client = c

    def stop(self):
        self.stop_evt.set()
        if self.client:
            self.client.loop_stop()
            self.client.disconnect()
        if self.worker:
            self.worker.join(timeout=3)

    def _on_connect(self, client, userdata, flags, reason_code, properties):
        p = self.s.mqtt_topic_prefix
        for suffix in ("telemetry", "alert", "status", "ack"):
            client.subscribe(f"{p}/+/{suffix}", qos=1)
        self.stats["connected"] = True
        log.info("MQTT đã kết nối %s:%s (rc=%s)", self.s.mqtt_host, self.s.mqtt_port, reason_code)

    def _on_disconnect(self, client, userdata, flags, reason_code, properties):
        self.stats["connected"] = False
        log.warning("MQTT mất kết nối rc=%s", reason_code)

    def _on_message(self, client, userdata, msg):
        try:
            self.q.put_nowait((msg.topic, msg.payload, time.time()))
        except queue.Full:
            log.error("Hàng đợi ingest đầy — bỏ tin")

    def handle(self, topic: str, payload: bytes, recv_t: float | None = None):
        self.stats["received"] += 1
        parts = topic.split("/")
        if len(parts) < 3:
            return None
        device_id, kind = parts[-2], parts[-1]
        try:
            text = payload.decode("utf-8") if isinstance(payload, (bytes, bytearray)) else payload
            if not text.strip():
                return None
            data = json.loads(text) if text.strip().startswith("{") else {"state": text.strip()}
        except Exception:
            self.stats["invalid"] += 1
            return None
        data.setdefault("device_id", device_id)
        ts = data.get("ts")
        if isinstance(ts, (int, float)) and ts < MIN_VALID_EPOCH:
            data["ts"] = int(recv_t or time.time())
            data["ts_server"] = True
        try:
            if kind == "telemetry":
                t = TelemetryIn.model_validate(data)
                if not self.dedupe.check_and_add((t.device_id, t.seq, int(t.ts.timestamp()))):
                    self.stats["duplicates"] += 1
                    return None
                row = {k: getattr(t, k, None) for k in TELEMETRY_COLS}
                extra = t.extra_fields()
                level = rain_level_from_mv(t.rain_raw, self.s)
                if t.rain_level is not None and t.rain_level != level:
                    extra["rain_level_board"] = t.rain_level  # mức do firmware tự quy đổi, giữ để đối chiếu
                row["rain_level"] = level
                row["extra"] = extra or None
                row["received_at"] = dt.datetime.now(dt.timezone.utc)
                return row
            if kind == "alert":
                a = AlertIn.model_validate(data)
                self.stats["alerts"] += 1
                self.alerts.on_edge_alert(a, recv_t=recv_t)
            elif kind == "status":
                self._on_status(device_id, StatusIn.model_validate(data))
            elif kind == "ack":
                self._on_ack(device_id, AckIn.model_validate(data))
        except ValidationError as e:
            self.stats["invalid"] += 1
            log.warning("Payload không hợp lệ %s: %s", topic, e.errors()[:2])
        return None

    def flush(self, rows: list[dict]):
        if not rows:
            return 0
        now = dt.datetime.now(dt.timezone.utc)
        with session_scope() as s:
            n = insert_ignore(s, Telemetry.__table__, rows)
            self.stats["duplicates"] += len(rows) - n
            last = {}
            for r in rows:
                last[r["device_id"]] = r
            for dev_id, r in last.items():
                d = s.get(Device, dev_id) or Device(id=dev_id, name=dev_id)
                d.last_seen = now
                if d.status != "online":
                    d.status = "online"
                d.fw = r.get("fw") or d.fw
                s.merge(d)
        self.stats["telemetry"] += n
        self.stats["batches"] += 1
        for r in rows:
            self.hub.publish_threadsafe("telemetry", r)
        self.alerts.mark_seen(list({r["device_id"] for r in rows}))
        return n

    def _work(self):
        batch, last_flush = [], time.time()
        while not self.stop_evt.is_set():
            try:
                topic, payload, recv_t = self.q.get(timeout=0.2)
                row = self.handle(topic, payload, recv_t)
                if row is not None:
                    batch.append(row)
            except queue.Empty:
                pass
            except Exception:
                log.exception("Lỗi xử lý tin MQTT")
            if batch and (len(batch) >= 200 or time.time() - last_flush > 0.5):
                try:
                    self.flush(batch)
                except Exception:
                    log.exception("Lỗi ghi lô telemetry")
                batch, last_flush = [], time.time()

    def _on_status(self, device_id, st: StatusIn):
        now = dt.datetime.now(dt.timezone.utc)
        with session_scope() as s:
            d = s.get(Device, device_id) or Device(id=device_id, name=device_id)
            prev = d.status
            d.status = "offline" if st.state == "offline" else "online"
            if st.state != "offline":
                d.last_seen = now
            d.rssi = st.rssi if st.rssi is not None else d.rssi
            d.fw = st.fw or d.fw
            d.last_status = st.model_dump(mode="json")
            s.merge(d)
        if st.state == "offline" and prev != "offline":
            self.alerts.device_offline(device_id, reason="LWT: broker báo mất kết nối")
        elif st.state != "offline":
            self.alerts.mark_seen([device_id])
        self.hub.publish_threadsafe("status", {"device_id": device_id, **st.model_dump(mode="json")})

    def _on_ack(self, device_id, ack: AckIn):
        now = dt.datetime.now(dt.timezone.utc)
        with session_scope() as s:
            if ack.ref == "config":
                cfg = s.scalars(select(DeviceConfig).where(DeviceConfig.device_id == device_id)
                                .order_by(DeviceConfig.version.desc())).first()
                if cfg and ack.ok:
                    cfg.acked, cfg.acked_at = True, now
            elif ack.id:
                c = s.get(Command, ack.id)
                if c:
                    c.acked, c.acked_at, c.ack_msg = ack.ok, now, ack.msg
        self.hub.publish_threadsafe("ack", {"device_id": device_id, **ack.model_dump(mode="json")})
