import datetime as dt
import json
import re
import time

import numpy as np
import pytest

from app.schemas.payloads import AlertIn, TelemetryIn


def now_ts():
    return int(time.time())


def tel(seq, ts=None, **kw):
    d = {"device_id": "station01", "ts": ts or now_ts(), "seq": seq, "temp_dht": 28.5, "hum": 80.0,
         "temp_bmp": 29.0, "pressure": 1009.0, "pressure_msl": 1010.0, "lux": 1200.0, "rain_raw": 3134,
         "rain_level": 0, "gas_raw": 300, "gas_rs_r0": 9.1, "gas_ppm": 5.0, "gas_slope": 0.0, "edge_risk": 0,
         "fw": "2.1.0"}
    d.update(kw)
    return json.dumps(d).encode()


def rt():
    from app.runtime import rt as _rt
    return _rt()


def test_schema_rejects_out_of_range():
    t = TelemetryIn.model_validate({"device_id": "x", "ts": 1762671600, "seq": 1, "temp_dht": 99.0,
                                    "pressure": 1009, "hum": 120, "foo": "bar"})
    assert t.temp_dht is None and t.hum is None and t.pressure == 1009
    assert any("temp_dht" in r for r in t.rejected)
    assert t.extra_fields()["foo"] == "bar"
    with pytest.raises(Exception):
        AlertIn.model_validate({"device_id": "x", "ts": 1, "level": 7})


def test_ingest_dedupe_and_api(app_client):
    m = rt().mqtt
    rows = [m.handle("vku/aiot/station01/telemetry", tel(i, now_ts() - 60 + i)) for i in range(1, 6)]
    rows.append(m.handle("vku/aiot/station01/telemetry", tel(3, now_ts() - 60 + 3)))
    assert rows[-1] is None and m.stats["duplicates"] == 1
    assert m.flush([r for r in rows if r]) == 5
    assert m.flush([r for r in rows[:2] if r]) == 0
    data = app_client.get("/api/telemetry", params={"device_id": "station01"}).json()
    assert len(data) == 5 and data[0]["temp_dht"] == 28.5
    latest = app_client.get("/api/telemetry/latest", params={"device_id": "station01"}).json()
    assert latest["seq"] == 5
    dev = app_client.get("/api/devices/station01").json()
    assert dev["status"] == "online"
    agg = app_client.get("/api/telemetry", params={"device_id": "station01", "resolution": "1h"}).json()
    assert len(agg) >= 1
    csv = app_client.get("/api/export.csv", params={"device_id": "station01"})
    assert csv.status_code == 200 and csv.text.startswith("device_id")


def test_ingest_invalid_json_and_status(app_client):
    m = rt().mqtt
    m.handle("vku/aiot/station01/telemetry", b"not json")
    assert m.stats["invalid"] >= 1
    m.handle("vku/aiot/station01/status", json.dumps({"state": "online", "rssi": -60, "fw": "1.0.0"}).encode())
    assert app_client.get("/api/devices/station01").json()["rssi"] == -60
    m.handle("vku/aiot/station01/status", json.dumps({"state": "offline"}).encode())
    assert app_client.get("/api/devices/station01").json()["status"] == "offline"
    a = app_client.get("/api/alerts", params={"device_id": "station01"}).json()
    assert a[0]["type"] == "device_offline"


def test_offline_and_reconnect_notified_once(app_client):
    """Mất kết nối → một tin Telegram "Trạm mất kết nối"; gửi số trở lại → đúng một tin "Trạm có lại kết nối"."""
    r = rt()
    m, sent = r.mqtt, r.notifier.sent
    m.flush([x for x in [m.handle("vku/aiot/station01/telemetry", tel(70000))] if x])
    n0 = len(sent)
    m.handle("vku/aiot/station01/status", json.dumps({"state": "offline"}).encode())
    off = [x["text"] for x in sent[n0:]]
    assert len(off) == 1 and "Trạm mất kết nối" in off[0] and "Lần cuối nhận số lúc" in off[0] and "Nguồn:" not in off[0]
    for k in range(3):
        m.flush([x for x in [m.handle("vku/aiot/station01/telemetry", tel(70001 + k))] if x])
    back = [x["text"] for x in sent[n0 + 1:]]
    assert len(back) == 1 and "Trạm có lại kết nối" in back[0] and "Mất kết nối ngắn khoảng" in back[0], back
    assert "khoảng 0 phút" not in back[0] and re.search(r"khoảng \d+ giây \(từ \d\d:\d\d:\d\d", back[0]), back[0]
    assert "Wi-Fi chập chờn (dưới 1 phút)" in back[0] and "hết pin" not in back[0]
    types = [x["type"] for x in app_client.get("/api/alerts", params={"device_id": "station01"}).json()]
    assert "device_online" in types


def test_sensor_health_reports_each_sensor(app_client):
    r = rt()
    ok = {"dht": True, "bmp": True, "bh": True, "rain": True, "gas": True}
    t0 = now_ts() - 50
    rows = []
    for i in range(5):
        flags = dict(ok, gas=i < 3, bh=i != 1)
        kw = {"sensor_ok": flags, "gas_raw": 142}
        if i == 4:
            kw["temp_dht"] = None
        rows.append(r.mqtt.handle("vku/aiot/station01/telemetry", tel(100 + i, t0 + i * 10, **kw)))
    r.mqtt.flush(rows)
    h = app_client.get("/api/sensors/station01").json()
    st = {s["sensor"]: s for s in h["sensors"]}
    assert h["online"] is True
    assert st["dht"]["status"] == "error" and "Mất dữ liệu" in st["dht"]["message"]
    assert st["gas"]["status"] == "error" and "142 mV" in st["gas"]["message"]
    assert st["bh"]["status"] == "warn" and "1/5" in st["bh"]["message"]
    assert st["bmp"]["status"] == st["rain"]["status"] == "ok"
    assert st["gas"]["last_ok"] is not None
    assert app_client.get("/api/sensors/khongco").json()["sensors"][0]["status"] == "unknown"


def test_sensor_health_dry_rain_plate_at_adc_ceiling_is_ok(app_client):
    r = rt()
    t0 = now_ts() - 50
    rows = [r.mqtt.handle("vku/aiot/station01/telemetry", tel(200 + i, t0 + i * 10, rain_raw=3134))
            for i in range(5)]
    r.mqtt.flush(rows)
    st = {s["sensor"]: s for s in app_client.get("/api/sensors/station01").json()["sensors"]}
    assert st["rain"]["status"] == "ok"
    rows = [r.mqtt.handle("vku/aiot/station01/telemetry", tel(300, t0 + 55, rain_raw=3010))]
    r.mqtt.flush(rows)
    st = {s["sensor"]: s for s in app_client.get("/api/sensors/station01").json()["sensors"]}
    assert st["rain"]["status"] == "ok"


def test_unsynced_device_time_replaced_by_server_time(app_client):
    m = rt().mqtt
    before = int(time.time())
    row = m.handle("vku/aiot/station01/telemetry", tel(7, ts=74))
    assert row is not None and int(row["ts"].timestamp()) >= before
    assert row["extra"]["ts_server"] is True


def test_empty_payload_is_retained_clear_not_status(app_client):
    m = rt().mqtt
    invalid = m.stats["invalid"]
    for kind in ("status", "telemetry", "forecast"):
        m.handle(f"vku/aiot/ghost99/{kind}", b"")
    assert app_client.get("/api/devices/ghost99").status_code == 404
    assert m.stats["invalid"] == invalid


def alert_payload(level, prev, seq, ppm=1200.0):
    return json.dumps({"device_id": "station01", "ts": now_ts(), "seq": seq, "type": "gas", "level": level,
                       "prev_level": prev, "cause": ["gas_ppm>1000"], "gas_ppm": ppm,
                       "action": ["buzzer_intermittent"]}).encode()


def test_test_alarm_not_notified_or_reminded(app_client):
    r = rt()
    p = json.loads(alert_payload(3, 0, 900))
    p.update(type="test", cause=["test_alarm"])
    r.mqtt.handle("vku/aiot/station01/alert", json.dumps(p).encode())
    a = app_client.get("/api/alerts", params={"device_id": "station01"}).json()[0]
    assert a["type"] == "test" and a["notify_count"] == 0
    assert r.alerts.reminders() == 0


def test_notification_policy_and_cooldown(app_client):
    r = rt()
    r.notifier.sent.clear()
    r.mqtt.handle("vku/aiot/station01/alert", alert_payload(1, 0, 101, 400))
    assert r.notifier.sent == []
    r.mqtt.handle("vku/aiot/station01/alert", alert_payload(2, 1, 102))
    assert [s["channel"] for s in r.notifier.sent] == ["telegram"]
    r.mqtt.handle("vku/aiot/station01/alert", alert_payload(2, 2, 103))
    assert len(r.notifier.sent) == 1
    r.mqtt.handle("vku/aiot/station01/alert", alert_payload(3, 2, 104, 2500))
    assert [s["channel"] for s in r.notifier.sent[1:]] == ["telegram", "email"]
    r.mqtt.handle("vku/aiot/station01/alert", alert_payload(3, 2, 104, 2500))
    alerts = app_client.get("/api/alerts", params={"device_id": "station01"}).json()
    assert len(alerts) == 4


def test_level3_reminders_until_ack(app_client, token):
    r = rt()
    r.settings.reminder_every_s = 0
    r.mqtt.handle("vku/aiot/station01/alert", alert_payload(3, 0, 201, 3000))
    n0 = len(r.notifier.sent)
    assert r.alerts.reminders() == 1 and len(r.notifier.sent) > n0
    aid = app_client.get("/api/alerts", params={"min_level": 3}).json()[0]["id"]
    assert app_client.post(f"/api/alerts/{aid}/ack").status_code == 401
    assert app_client.post(f"/api/alerts/{aid}/ack", headers=token).json()["ok"]
    assert r.alerts.reminders() == 0
    a = app_client.get("/api/alerts", params={"min_level": 3}).json()[0]
    assert a["acknowledged_by"] == "admin" and a["ack_ts"]


def test_reminders_stop_when_gas_is_gone(app_client):
    """Khí về cấp 0 thì ngừng nhắc dù chưa ai bấm xác nhận; báo động mới vẫn được nhắc (2026-12-24)."""
    r = rt()
    r.settings.reminder_every_s = 0
    r.mqtt.handle("vku/aiot/station01/alert", alert_payload(3, 0, 211, 2715))
    assert r.alerts.reminders() == 1  # khí còn đậm, chưa ai xác nhận: vẫn nhắc
    r.mqtt.handle("vku/aiot/station01/alert", alert_payload(0, 3, 212, 216))
    assert r.alerts.reminders() == 0
    r.mqtt.handle("vku/aiot/station01/alert", alert_payload(3, 0, 213, 2600))
    assert r.alerts.reminders() == 1


def safe_messages(r):
    return [m["text"] for m in r.notifier.sent if m["channel"] == "telegram" and "ĐÃ AN TOÀN" in m["text"]]


@pytest.mark.parametrize("path", [(3, 0), (3, 1, 0), (3, 2, 1, 0), (1, 2, 1, 0)])
def test_safe_message_after_danger_whatever_the_path_down(app_client, path):
    """Đã báo cấp 2–3 thì khi về 0 luôn có đúng một tin an toàn, kể cả khi ghé qua cấp 1 (lần thử 16:03 24/12/2026)."""
    r = rt()
    seq, prev = 240, 0
    for episode in range(2):  # đợt thứ hai ngay sau đợt đầu: thời gian chờ chống tin lặp không được nuốt tin an toàn
        r.notifier.sent.clear()
        for level in path:
            assert safe_messages(r) == []
            seq += 1
            r.mqtt.handle("vku/aiot/station01/alert", alert_payload(level, prev, seq, 2600 if level else 80))
            prev = level
        assert len(safe_messages(r)) == 1, (episode, path)
        assert "80 ppm" in safe_messages(r)[0]


def test_no_safe_message_after_level1_only(app_client):
    """Cấp 1 không gửi tin báo động nên về 0 cũng không gửi, kể cả sau một đợt nguy hiểm đã kết thúc."""
    r = rt()
    for seq, (level, prev) in enumerate([(3, 0), (0, 3), (1, 0), (0, 1)], start=260):
        if seq == 262:
            r.notifier.sent.clear()
        r.mqtt.handle("vku/aiot/station01/alert", alert_payload(level, prev, seq, 400))
    assert r.notifier.sent == []


def test_sensor_fault_is_not_reminded(app_client):
    """Firmware ≥ 2.1.3 gửi sensor_fault cấp 3 khi MQ-2 bão hoà; báo một lần, việc nhắc lại do cảnh báo khí lo."""
    r = rt()
    r.settings.reminder_every_s = 0
    p = {"device_id": "station01", "ts": now_ts(), "seq": 221, "type": "sensor_fault", "sensor": "mq2", "fault": 3,
         "level": 3, "prev_level": 3}
    r.mqtt.handle("vku/aiot/station01/alert", json.dumps(p).encode())
    assert r.alerts.reminders() == 0


def test_alert_text_is_plain_vietnamese(app_client):
    r = rt()
    p = json.loads(alert_payload(3, 0, 231, 2715))
    p.update(cause=["gas_ppm>300", "slope_high", "gas_ppm>1000", "gas_ppm>2000"],
             action=["led_red_solid", "buzzer_continuous"])
    r.notifier.sent.clear()
    r.settings.reminder_every_s = 0
    r.mqtt.handle("vku/aiot/station01/alert", json.dumps(p).encode())
    r.alerts.reminders()
    p.update(level=0, prev_level=3, seq=232, cause=[], action=["led_green"], gas_ppm=216)
    r.mqtt.handle("vku/aiot/station01/alert", json.dumps(p).encode())
    texts = [m["text"] for m in r.notifier.sent if m["channel"] == "telegram"]
    assert len(texts) == 3
    start, remind, end = texts
    for t in texts:
        assert not re.search(r"led_|buzzer_|slope_|gas_ppm|\bedge\b|Cấp trước", t), t
    assert "vượt 2000 ppm" in start and "vượt 300" not in start and "tăng nhanh" in start
    assert "còi kêu liên tục" in start and "2715 ppm" in start
    assert "NHẮC LẠI" in remind and "Bình thường" in end and "216 ppm" in end


def test_alert_text_keeps_unknown_codes(app_client):
    from types import SimpleNamespace
    a = SimpleNamespace(level=2, prev_level=1, type="gas", ts=dt.datetime.now(dt.timezone.utc), device_id="station01",
                        gas_ppm=900.0, cause=["ma_moi<1"], message="hanh_dong_moi", source="cloud")
    t = rt().notifier.format_alert(a)
    assert "ma_moi&lt;1" in t and "hanh_dong_moi" in t and "áy chủ" in t


@pytest.mark.parametrize("sender,label", [
    ({"id": 123456, "first_name": "An", "last_name": "Trần"}, "An Trần"),
    ({"id": 123456, "first_name": "An", "username": "an_tran"}, "An"),
    ({"id": 123456, "username": "an_tran"}, "an_tran"),
    ({"id": 123456}, "123456")])
def test_ack_button_shows_person_name(app_client, monkeypatch, sender, label):
    from app.services import notifier as nt
    posts, acks = [], []
    monkeypatch.setattr(nt.httpx, "post", lambda url, json=None, timeout=None: posts.append((url, json)))
    cq = {"id": "q1", "data": "ack:7", "from": sender, "message": {"chat": {"id": 1}, "message_id": 2}}
    rt().notifier.handle_callback(cq, lambda i, by: acks.append((i, by)) or True)
    button = posts[-1][1]["reply_markup"]["inline_keyboard"][0][0]["text"]
    assert button == f"✅ {label} đã tiếp nhận"
    # CSDL hiện trên dashboard công khai: không lưu họ tên thật
    assert acks == [(7, f"telegram:{sender.get('username') or sender['id']}")]


def test_back_to_normal_resolves_and_notifies(app_client):
    r = rt()
    r.mqtt.handle("vku/aiot/station01/alert", alert_payload(2, 0, 301))
    r.notifier.sent.clear()
    r.mqtt.handle("vku/aiot/station01/alert", alert_payload(0, 2, 302, 50))
    assert r.notifier.sent and "Bình thường" in r.notifier.sent[0]["text"]
    open_ = [a for a in app_client.get("/api/alerts").json() if a["level"] > 0 and not a["resolved_at"]]
    assert open_ == []


def test_cloud_escalation_on_sustained_rise(app_client):
    r = rt()
    m = r.mqtt
    t0 = now_ts() - 600
    rows = []
    for i in range(60):
        ppm = 300 + 40 * (i * 10 / 60)
        rows.append(m.handle("vku/aiot/station01/telemetry", tel(1000 + i, t0 + i * 10, gas_ppm=ppm, edge_risk=1)))
    m.flush(rows)
    lvl = r.alerts.evaluate("station01")
    assert lvl == 2
    cloud = app_client.get("/api/alerts", params={"source": "cloud"}).json()
    assert cloud and cloud[0]["level"] == 2 and cloud[0]["prev_level"] == 1
    assert any(t.endswith("/cmd") and p["cmd"] == "escalate" and p["level"] == 2 for t, p, _ in r.publisher.published)
    assert r.alerts.evaluate("station01") == 0


def test_no_escalation_when_flat(app_client):
    r = rt()
    t0 = now_ts() - 600
    rows = [r.mqtt.handle("vku/aiot/station01/telemetry", tel(2000 + i, t0 + i * 10, gas_ppm=400 + np.sin(i), edge_risk=1))
            for i in range(60)]
    r.mqtt.flush(rows)
    assert r.alerts.evaluate("station01") == 0


def test_offline_detection(app_client):
    from app.db.models import Device
    from app.db.session import session_scope
    with session_scope() as s:
        d = s.get(Device, "station01")
        d.status, d.last_seen = "online", dt.datetime.now(dt.timezone.utc) - dt.timedelta(seconds=120)
    assert rt().alerts.check_offline() == ["station01"]
    assert app_client.get("/api/devices/station01").json()["status"] == "offline"


def test_delete_device_removes_all_its_data(app_client, token):
    r = rt()
    rows = [r.mqtt.handle("vku/aiot/loadtest000/telemetry", tel(i, device_id="loadtest000")) for i in range(1, 4)]
    r.mqtt.flush([x for x in rows if x])
    r.mqtt.flush([r.mqtt.handle("vku/aiot/station01/telemetry", tel(1))])
    assert app_client.delete("/api/devices/loadtest000").status_code == 401
    res = app_client.delete("/api/devices/loadtest000", headers=token).json()
    assert res["deleted"]["telemetry"] == 3 and res["deleted"]["device"] == 1
    assert app_client.get("/api/devices/loadtest000").status_code == 404
    assert app_client.get("/api/telemetry", params={"device_id": "loadtest000"}).json() == []
    assert len(app_client.get("/api/telemetry", params={"device_id": "station01"}).json()) == 1
    assert ("vku/aiot/loadtest000/forecast", {}, True) in r.publisher.published


def test_config_and_cmd_require_auth_and_publish(app_client, token):
    r = rt()
    assert app_client.put("/api/devices/station01/config", json={"th1": 250}).status_code == 401
    bad = app_client.put("/api/devices/station01/config", json={"th1": 900, "th2": 800, "th3": 2000}, headers=token)
    assert bad.status_code == 422
    ok = app_client.put("/api/devices/station01/config", json={"th1": 250}, headers=token).json()
    assert ok["version"] == 1 and ok["config"]["th1"] == 250
    t, p, retain = r.publisher.published[-1]
    assert t == "vku/aiot/station01/config" and retain and p["version"] == 1
    ok2 = app_client.put("/api/devices/station01/config", json={"telemetry_ms": 5000}, headers=token).json()
    assert ok2["config"] == {"th1": 250, "telemetry_ms": 5000, "version": 2}
    r.mqtt.handle("vku/aiot/station01/ack", json.dumps({"ref": "config", "ok": True, "msg": "v2"}).encode())
    assert app_client.get("/api/devices/station01").json()["config"]["acked"] is True
    c = app_client.post("/api/devices/station01/cmd", json={"cmd": "test_alarm"}, headers=token).json()
    r.mqtt.handle("vku/aiot/station01/ack", json.dumps({"ref": "cmd", "id": c["id"], "ok": True}).encode())
    cmds = app_client.get("/api/devices/station01/commands").json()
    assert cmds[0]["acked"] is True
    assert app_client.post("/api/devices/station01/cmd", json={"cmd": "format_disk"}, headers=token).status_code == 422


def _station_run(m, hours, end_ago_s=0, temp_mean=26.0, seq0=5000, step_s=600, bmp=True):
    """Ghi số đo trạm giả (mỗi 10 phút, có chu kỳ ngày) cho `hours` giờ, kết thúc `end_ago_s` giây trước, không gọi mạng."""
    end = now_ts() - end_ago_s
    n = int(hours * 3600 / step_s)
    rows = []
    for i in range(n + 1):
        ts = end - (n - i) * step_s
        hr = (ts / 3600 + 7) % 24
        rows.append(m.handle("vku/aiot/station01/telemetry", tel(
            seq0 + i, ts, temp_dht=temp_mean + 3 * np.sin(2 * np.pi * (hr - 9) / 24),
            hum=80 - 8 * np.sin(2 * np.pi * (hr - 9) / 24),
            pressure_msl=1010 + 0.5 * np.sin(i / 120) if bmp else None, pressure=None if not bmp else 1009.0,
            temp_bmp=None if not bmp else 29.0, lux=max(0.0, 60000 * np.sin(np.pi * (hr - 6) / 12)))))
    m.flush([r for r in rows if r])


def test_forecast_input_is_current_station_run(app_client, monkeypatch):
    r = rt()
    m = r.mqtt
    # lượt chạy cũ (trước khi rút nguồn 2 giờ) rất nóng 40 °C, lượt hiện tại 30 giờ quanh 26 °C
    _station_run(m, 20, end_ago_s=32 * 3600, temp_mean=40.0, seq0=1000)
    _station_run(m, 30, temp_mean=26.0, seq0=5000)
    monkeypatch.setattr(r.forecast.s, "use_station_input", True)
    run = r.forecast.station_run("station01")
    assert (run["ts"].iloc[-1] - run["ts"].iloc[0]).total_seconds() == 30 * 3600, "chỉ lấy lượt chạy liên tục hiện tại"
    can = r.forecast.build_input("station01")
    assert can["temp"].max() < 32, "không lẫn số đo của lượt chạy trước"
    p = r.forecast.run_once("station01")
    assert p["source"] == "station"
    targets = {(i["target"], i["h"]) for i in p["items"]}
    assert ("temp", 1) in targets and ("hum", 6) in targets and ("rain_prob", 3) in targets
    t1 = next(i for i in p["items"] if i["target"] == "temp" and i["h"] == 1)
    assert 18 < t1["value"] < 34, "dự báo theo số đo trạm (≈ 26 °C)"
    assert t1["lower"] < t1["value"] < t1["upper"]
    assert any(t.endswith("/forecast") for t, _, ret in r.publisher.published)
    assert len(app_client.get("/api/forecast/station01").json()["latest"]) == len(p["items"])


def test_forecast_without_bmp280_uses_dht22_and_pressure_climatology(app_client, monkeypatch):
    """BMP280 cháy (áp suất rỗng): vẫn dự báo nhiệt/ẩm từ DHT22, áp suất lấy khí hậu tháng × giờ của dữ liệu huấn luyện."""
    from aiot_ml import features as fe
    r = rt()
    _station_run(r.mqtt, 30, temp_mean=26.0, bmp=False)
    monkeypatch.setattr(r.forecast.s, "use_station_input", True)
    can = r.forecast.build_input("station01")
    assert can is not None, "thiếu áp suất không được chặn dự báo"
    assert np.allclose(can["pres"].to_numpy(), fe.pressure_climatology(can.index))
    assert 1000 < can["pres"].min() and can["pres"].max() < 1025
    p = r.forecast.run_once("station01")
    t1 = next(i for i in p["items"] if i["target"] == "temp" and i["h"] == 1)
    h1 = next(i for i in p["items"] if i["target"] == "hum" and i["h"] == 1)
    assert 18 < t1["value"] < 34 and 50 < h1["value"] <= 100, "dự báo theo DHT22 (≈ 26 °C, ẩm 72–88 %)"


def test_forecast_uses_open_meteo_outlook(app_client, monkeypatch):
    """Open-Meteo báo trời sắp lạnh đi 5 °C trong 6 giờ thì dự báo nhiệt +6 h phải thấp hơn khi Open-Meteo báo không đổi."""
    import pandas as pd
    r = rt()
    _station_run(r.mqtt, 30, temp_mean=26.0, bmp=False)
    monkeypatch.setattr(r.forecast.s, "use_station_input", True)
    now = pd.Timestamp.now(tz="Asia/Ho_Chi_Minh").tz_localize(None).floor("h")
    idx = pd.date_range(now - pd.Timedelta(hours=30), now + pd.Timedelta(hours=12), freq="1h")

    def outlook(cooling):
        k = np.clip(((idx - now) / pd.Timedelta(hours=1)).to_numpy(dtype=float), 0, 6)
        return pd.DataFrame({"temperature_2m": 26.0 - cooling * k / 6, "relative_humidity_2m": 80.0 + 2 * cooling * k / 6,
                             "cloud_cover": 90.0, "precipitation": 0.5 if cooling else 0.0}, index=idx)

    vals = {}
    for c in (0.0, 5.0):
        monkeypatch.setattr(r.forecast, "nwp", lambda c=c: outlook(c))
        p = r.forecast.run_once("station01")
        t6 = next(i for i in p["items"] if i["target"] == "temp" and i["h"] == 6)
        vals[c] = t6["value"]
    # mô hình chỉ tin một phần Open-Meteo: báo lạnh 5 °C thì hạ ≈ 0,9–1,3 °C tuỳ giờ trong ngày (đo 17/12/2026)
    assert vals[5.0] < vals[0.0] - 0.5, vals


def test_summary_message_sent_to_telegram(app_client, monkeypatch):
    """Tin tóm tắt (gửi mỗi 3 giờ) có giờ gửi và đủ +1/+3/+6 h; gọi đúng notifier.telegram."""
    r = rt()
    _station_run(r.mqtt, 30, temp_mean=26.0, bmp=False)
    monkeypatch.setattr(r.forecast.s, "use_station_input", True)
    sent = []
    monkeypatch.setattr(r.forecast, "notifier", type("N", (), {"telegram": lambda self, text: sent.append(text)})())
    text = r.forecast.daily_summary("station01")
    assert sent == [text]
    import re
    assert "Bây giờ</b> (đo tại trạm):" in text and "Dự báo</b>" in text
    assert len(re.findall(r"^\d\d:00: \d+,\d °C · ẩm \d+ %", text, re.M)) == 3, text  # giờ đồng hồ, dấu phẩy
    assert "+1h" not in text and "station+" not in text and "toả nhiệt" in text


def test_station_to_canonical_keeps_real_pressure_when_complete():
    """Có đủ áp suất BMP280 thì dùng số thật; thiếu một giờ thì cả lượt chuyển sang khí hậu (không trộn)."""
    import pandas as pd
    from aiot_ml import features as fe
    idx = pd.date_range("2026-12-17 00:00", periods=6, freq="1h")
    df = pd.DataFrame({"temp_dht": 26.0, "temp_bmp": 26.5, "hum": 80.0, "pressure_msl": 1009.0, "dew_point": np.nan,
                       "lux": 0.0, "rain_level": 0.0}, index=idx)
    assert (fe.station_to_canonical(df)["pres"] == 1009.0).all()
    df.loc[idx[2], "pressure_msl"] = np.nan
    assert np.allclose(fe.station_to_canonical(df)["pres"].to_numpy(), fe.pressure_climatology(idx))


def test_forecast_from_short_run_right_after_power_on(app_client, monkeypatch):
    """Không đặt số giờ tối thiểu: vừa cắm nguồn 20 phút đã có dự báo từ lượt chạy đó."""
    r = rt()
    _station_run(r.mqtt, 20 / 60, temp_mean=27.0, step_s=60)
    monkeypatch.setattr(r.forecast.s, "use_station_input", True)
    p = r.forecast.run_once("station01")
    assert p["source"] == "station"
    t1 = next(i for i in p["items"] if i["target"] == "temp" and i["h"] == 1)
    assert 18 < t1["value"] < 36


def test_forecast_skipped_when_station_not_running(app_client, monkeypatch):
    r = rt()
    n_pub = len(r.publisher.published)
    monkeypatch.setattr(r.forecast.s, "use_station_input", True)
    p = r.forecast.run_once("station01")
    assert p["source"] == "unavailable" and p["items"] == [], "chưa có số đo trạm"
    _station_run(r.mqtt, 10, end_ago_s=40 * 60)  # hết pin 40 phút trước (> station_fresh_min)
    assert r.forecast.run_once("station01")["source"] == "unavailable", "không dự báo từ lượt chạy đã kết thúc"
    assert len(r.publisher.published) == n_pub
    assert app_client.get("/api/forecast/station01").json()["latest"] == []


def _members(fracs, n=10):
    """Ensemble giả theo giờ địa phương (giờ hiện tại = fracs[0]): tỉ lệ thành viên mưa 5 mm = fracs[k], không gọi mạng."""
    import pandas as pd
    t0 = pd.Timestamp.now(tz="Asia/Ho_Chi_Minh").tz_localize(None).floor("h")
    idx = [t0 + pd.Timedelta(hours=k) for k in range(len(fracs))]
    rows = [[5.0 if j < round(f * n) else 0.0 for j in range(n)] for f in fracs]
    df = pd.DataFrame(rows, index=pd.DatetimeIndex(idx), columns=[f"m{j}" for j in range(n)])
    return {"ecmwf": df, "gfs": df.copy(), "icon": df.copy()}


FRACS = [0.6, 0.1, 0.5, 0.3, 0.5, 0.6, 0.7, 0.8]


def test_rain_from_free_ensemble_with_station_adjustment(app_client, monkeypatch):
    r = rt()
    _station_run(r.mqtt, 30)
    monkeypatch.setattr(r.forecast.s, "use_station_input", True)
    monkeypatch.setattr(r.forecast.s, "use_rain_ensemble", True)
    monkeypatch.setattr(r.forecast, "_ensemble_members", lambda: _members(FRACS))
    p = r.forecast.run_once("station01")
    assert p["source"] == "station+ensemble" and p["rain_source"] == "ensemble"
    get = {(i["target"], i["h"]): i["value"] for i in p["items"]}
    for h in (1, 3, 6):
        assert get[("rain_ens", h)] == pytest.approx(FRACS[h]), "mặc định: gộp 3 mô hình, ngưỡng 1 mm"
        assert get[("rain_prob", h)] == pytest.approx(FRACS[h]), "trạm không báo mưa → giữ nguyên"
        assert ("rain_ml", h) in get
    assert ("temp", 1) in get
    fc = app_client.get("/api/forecast/station01").json()
    assert {x["target"] for x in fc["latest"]} >= {"rain_prob", "rain_ens", "rain_ml", "temp", "hum"}

    # YL-83 đang báo mưa → +10 điểm ở +1h, +5 ở +3h, 0 ở +6h
    m = r.mqtt
    m.flush([m.handle("vku/aiot/station01/telemetry", tel(9000, now_ts() + 1, rain_raw=2400, rain_level=0))])
    get = {(i["target"], i["h"]): i["value"] for i in r.forecast.run_once("station01")["items"]}
    assert get[("rain_prob", 1)] == pytest.approx(0.20)
    assert get[("rain_prob", 3)] == pytest.approx(0.35)
    assert get[("rain_prob", 6)] == pytest.approx(0.70)


def test_rain_ensemble_without_station_and_lightgbm_fallback(app_client, monkeypatch):
    r = rt()
    monkeypatch.setattr(r.forecast.s, "use_rain_ensemble", True)
    monkeypatch.setattr(r.forecast, "_ensemble_members", lambda: _members([0.5] * 8))
    p = r.forecast.run_once("station01")
    assert p["source"] == "ensemble"
    assert {i["target"] for i in p["items"]} == {"rain_prob", "rain_ens"}

    def boom():
        raise OSError("mất mạng")
    monkeypatch.setattr(r.forecast, "_ensemble_members", boom)
    monkeypatch.setattr(r.forecast.s, "use_station_input", True)
    _station_run(r.mqtt, 30)
    p = r.forecast.run_once("station01")
    assert p["source"] == "station" and p["rain_source"] == "lightgbm"
    assert ("rain_prob", 3) in {(i["target"], i["h"]) for i in p["items"]}


def test_google_numbers_entered_by_hand_then_calibrate(app_client, token, monkeypatch):
    import pandas as pd
    r = rt()
    fracs = [0.1 * (k % 11) for k in range(60)]
    monkeypatch.setattr(r.forecast, "_ensemble_members", lambda: _members(fracs))
    t0 = pd.Timestamp.now(tz="Asia/Ho_Chi_Minh").tz_localize(None).floor("h")
    google = lambda k: 20 + 50 * fracs[k]  # "Google" nén thang xác suất: 0 % → 20 %, 100 % → 70 %
    body = {"items": [{"valid_at": (t0 + pd.Timedelta(hours=k)).isoformat(), "pct": google(k)} for k in range(1, 6)]}
    assert app_client.post("/api/rain/google", json=body).status_code == 401
    res = app_client.post("/api/rain/google", json=body, headers=token).json()
    assert len(res["saved"]) == 5 and res["skipped"] == []
    out = app_client.get("/api/rain/google").json()
    assert out["metrics"]["n"] == 5 and out["calibration"]["version"] == "ens-default"
    assert app_client.post("/api/rain/calibrate", headers=token).status_code == 422, "chưa đủ dữ liệu"
    bad = {"items": [{"valid_at": t0.isoformat(), "pct": 130}]}
    assert app_client.post("/api/rain/google", json=bad, headers=token).status_code == 422

    body = {"items": [{"valid_at": (t0 + pd.Timedelta(hours=k)).isoformat(), "pct": google(k)} for k in range(6, 54)]}
    assert len(app_client.post("/api/rain/google", json=body, headers=token).json()["saved"]) == 48
    before = app_client.get("/api/rain/google").json()["metrics"]
    c = app_client.post("/api/rain/calibrate", headers=token).json()
    assert c["version"].startswith("ens-") and c["n"] == 53
    after = app_client.get("/api/rain/google").json()
    assert after["calibration"]["version"] == c["version"]
    assert after["metrics"]["MAE"] < before["MAE"] and after["metrics"]["within10"] == 1.0

    # lượt dự báo sau dùng ngay hiệu chỉnh mới
    monkeypatch.setattr(r.forecast.s, "use_rain_ensemble", True)
    get = {(i["target"], i["h"]): i["value"] for i in r.forecast.run_once("station01")["items"]}
    assert get[("rain_ens", 1)] * 100 == pytest.approx(google(1), abs=2)


def test_models_endpoint_and_health(app_client):
    ms = app_client.get("/api/models").json()
    assert any(m["name"] == "forecast_temp_1h" and m["active"] for m in ms)
    assert app_client.get("/api/health").json()["status"] == "ok"


def test_websocket_receives_telemetry(app_client):
    with app_client.websocket_connect("/ws/live") as wsc:
        assert wsc.receive_json()["type"] == "hello"
        r = rt()
        r.mqtt.flush([r.mqtt.handle("vku/aiot/station01/telemetry", tel(9001))])
        msg = wsc.receive_json()
        assert msg["type"] == "telemetry" and msg["data"]["seq"] == 9001


def test_rain_level_computed_on_server_from_rain_raw(app_client, monkeypatch):
    """Mức mưa lấy từ rain_raw theo ngưỡng máy chủ; rain_level board gửi lên chỉ giữ trong extra để đối chiếu."""
    m = rt().mqtt
    for mv, want in ((3134, 0), (3100, 0), (3099, 1), (2600, 1), (2599, 2), (2000, 2), (1999, 3)):
        row = m.handle("vku/aiot/station01/telemetry", tel(9100 + mv, rain_raw=mv, rain_level=0))
        assert row["rain_level"] == want, mv
    row = m.handle("vku/aiot/station01/telemetry", tel(9200, rain_raw=2400, rain_level=0))
    assert row["rain_level"] == 2 and row["extra"]["rain_level_board"] == 0
    row = m.handle("vku/aiot/station01/telemetry", tel(9201, rain_raw=-1, rain_level=3))
    assert row["rain_level"] is None, "YL-83 lỗi (-1 mV) → không có mức mưa"
    monkeypatch.setattr(m.s, "rain_mv_dry", 3200)
    row = m.handle("vku/aiot/station01/telemetry", tel(9202, rain_raw=3134, rain_level=0))
    assert row["rain_level"] == 1, "đổi ngưỡng trên máy chủ có tác dụng ngay, không cần nạp lại board"


def test_rain_hour_ignores_short_spike_but_counts_real_rain(app_client, monkeypatch):
    """Xung ≈ 20 s lúc khởi động (đo thật 2026-12-16: 286 / 2645 mV) không biến cả giờ thành 'có mưa'; ướt ≥ 2 phút thì có."""
    import pandas as pd
    r = rt()
    m = r.mqtt
    monkeypatch.setattr(r.forecast.s, "use_station_input", True)
    end = now_ts()
    t_hour = end - (end % 3600)  # đầu giờ hiện tại
    t0 = t_hour - 7200  # giờ A: xung 20 s; giờ B: mưa 3 phút; giờ hiện tại: khô
    rows = []
    for i in range(int((end - t0) / 5) + 1):
        ts = t0 + i * 5
        spike = t0 + 3000 <= ts < t0 + 3040  # chiếm quá nửa một phút → 1 phút ướt (như 17:02 thật), chưa đủ 2 phút
        rain = t0 + 3600 + 1200 <= ts < t0 + 3600 + 1380
        rows.append(m.handle("vku/aiot/station01/telemetry",
                             tel(20000 + i, ts, rain_raw=2645 if spike else 2400 if rain else 3134)))
    rows = [x for x in rows if x]
    for k in range(0, len(rows), 200):  # như ingest thật: lô ≤ 200
        m.flush(rows[k:k + 200])
    can = r.forecast.build_input("station01")
    prev = pd.Timestamp(t0, unit="s").tz_localize("UTC").tz_convert("Asia/Ho_Chi_Minh").tz_localize(None)
    assert can.loc[prev, "is_rain"] == 0, "xung < 1 phút không phải mưa"
    assert can.loc[prev + pd.Timedelta(hours=1), "is_rain"] == 1, "ướt 3 phút là có mưa"
    assert can["is_rain"].iloc[-1] == 0


def test_send_weather_button(app_client, token, monkeypatch):
    """Nút "Gửi thời tiết qua Telegram": cần đăng nhập, báo lỗi rõ khi chưa có Telegram, gửi đúng 1 tin khi có."""
    r = rt()
    _station_run(r.mqtt, 30, temp_mean=26.0, bmp=False)
    monkeypatch.setattr(r.forecast.s, "use_station_input", True)
    assert app_client.post("/api/notify/weather/station01").status_code == 401
    assert app_client.post("/api/notify/weather/station01", headers=token).status_code == 503  # chưa cấu hình
    sent = []
    monkeypatch.setattr(type(r.notifier), "telegram_enabled", property(lambda self: True))
    monkeypatch.setattr(r.notifier, "telegram", lambda text, alert_id=None: sent.append(text) or True)
    res = app_client.post("/api/notify/weather/station01", headers=token)
    assert res.status_code == 200 and res.json()["sent"] is True
    assert sent == [res.json()["text"]] and "Bây giờ</b> (đo tại trạm):" in sent[0]
    monkeypatch.setattr(r.notifier, "telegram", lambda text, alert_id=None: False)
    assert app_client.post("/api/notify/weather/station01", headers=token).status_code == 502


def test_fmt_duration_seconds_minutes_hours():
    """Mất kết nối ngắn ghi bằng giây, không ghi "0 phút" (lỗi 17/12 14:07: Wi-Fi nghẽn 22 s)."""
    from app.services.alert_service import fmt_duration
    assert fmt_duration(0.6) == "khoảng 1 giây" and fmt_duration(22.4) == "khoảng 22 giây"
    assert fmt_duration(59) == "khoảng 59 giây" and fmt_duration(61) == "khoảng 1 phút"
    assert fmt_duration(300) == "khoảng 5 phút" and fmt_duration(3600) == "khoảng 1 giờ"
    assert fmt_duration(5700) == "khoảng 1 giờ 35 phút"


def test_long_offline_reported_as_power_loss(app_client):
    """Mất kết nối quá station_run_gap_min (10 phút) → thêm đúng một tin "hết pin hoặc rút nguồn";
    khi có lại kết nối, tin ghi mất lâu và bắt đầu lượt pin mới."""
    import datetime as dt
    from app.db.models import Alert
    from app.db.session import session_scope
    r = rt()
    m, sent = r.mqtt, r.notifier.sent
    m.flush([x for x in [m.handle("vku/aiot/station01/telemetry", tel(80000))] if x])
    m.handle("vku/aiot/station01/status", json.dumps({"state": "offline"}).encode())
    n0 = len(sent)
    now = dt.datetime.now(dt.timezone.utc)
    assert r.alerts.check_long_offline(now + dt.timedelta(minutes=5)) == []  # chưa tới 10 phút
    later = now + dt.timedelta(minutes=11)
    assert len(r.alerts.check_long_offline(later)) == 1
    assert r.alerts.check_long_offline(later + dt.timedelta(minutes=5)) == []  # không báo lặp
    down = [x["text"] for x in sent[n0:]]
    assert len(down) == 1 and "hết pin hoặc rút nguồn" in down[0] and "quá 10 phút" in down[0], down
    with session_scope() as s:  # giả lập đã mất 15 phút
        for a in s.query(Alert).filter(Alert.type == "device_offline", Alert.resolved_at.is_(None)):
            a.ts = now - dt.timedelta(minutes=15)
    m.flush([x for x in [m.handle("vku/aiot/station01/telemetry", tel(80001))] if x])
    back = [x["text"] for x in sent[n0 + 1:]]
    assert len(back) == 1 and "Mất kết nối lâu" in back[0] and "lượt pin mới" in back[0], back
    with session_scope() as s:
        assert s.query(Alert).filter(Alert.type.in_(("device_offline", "device_down")),
                                     Alert.resolved_at.is_(None)).count() == 0


def test_reconnect_after_few_minutes_is_unclear_cause(app_client):
    """Mất 1–10 phút: không nói chắc là Wi-Fi hay hết pin; lượt pin vẫn tiếp tục, không có tin 🪫."""
    import datetime as dt
    from app.db.models import Alert
    from app.db.session import session_scope
    r = rt()
    m, sent = r.mqtt, r.notifier.sent
    m.flush([x for x in [m.handle("vku/aiot/station01/telemetry", tel(90000))] if x])
    m.handle("vku/aiot/station01/status", json.dumps({"state": "offline"}).encode())
    n0 = len(sent)
    with session_scope() as s:
        for a in s.query(Alert).filter(Alert.type == "device_offline", Alert.resolved_at.is_(None)):
            a.ts = dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=5)
    m.flush([x for x in [m.handle("vku/aiot/station01/telemetry", tel(90001))] if x])
    back = [x["text"] for x in sent[n0:]]
    assert len(back) == 1 and "Nguyên nhân chưa rõ" in back[0] and "khoảng 5 phút" in back[0], back
    assert "hết pin" not in back[0] and "Wi-Fi chập chờn" not in back[0] and "lượt pin vẫn tiếp tục" in back[0]


def _open_meteo_recent(hours_past=60, hours_future=24, temp=27.0):
    """Số Open-Meteo giả theo giờ địa phương (giống fetch_recent), có cả giờ tương lai để kiểm tra không bị dùng."""
    import numpy as np
    import pandas as pd
    t0 = pd.Timestamp.now(tz="Asia/Ho_Chi_Minh").tz_localize(None).floor("h")
    idx = pd.date_range(t0 - pd.Timedelta(hours=hours_past), t0 + pd.Timedelta(hours=hours_future), freq="h")
    k = np.arange(len(idx))
    tt = temp + 3 * np.sin(2 * np.pi * (idx.hour.values - 9) / 24)
    tt = np.where(idx > t0, 99.0, tt)  # giờ tương lai: số vô lý, nếu bị dùng thì dự báo sẽ lộ ra
    return pd.DataFrame({"temperature_2m": tt, "relative_humidity_2m": 75 + 0 * k, "dew_point_2m": tt - 4,
                         "surface_pressure": 1010.0, "pressure_msl": 1011.0, "precipitation": 0.0, "rain": 0.0,
                         "shortwave_radiation": 0.0, "cloud_cover": 50.0}, index=pd.DatetimeIndex(idx, name="time"))


def test_forecast_from_open_meteo_when_station_offline(app_client, monkeypatch):
    """Trạm không gửi số (hết pin 18/12 05:02) → vẫn dự báo nhiệt/ẩm, đầu vào là số Open-Meteo tới giờ hiện tại."""
    import pandas as pd
    r = rt()
    monkeypatch.setattr(r.forecast.s, "use_station_input", True)
    monkeypatch.setattr(r.forecast.s, "use_openmeteo_fallback", True)
    monkeypatch.setattr(r.forecast, "_openmeteo_recent", lambda: _open_meteo_recent())
    _station_run(r.mqtt, 10, end_ago_s=40 * 60)  # lượt pin đã kết thúc 40 phút trước
    p = r.forecast.run_once("station01")
    assert p["source"] == "open-meteo"
    get = {(i["target"], i["h"]): i["value"] for i in p["items"]}
    for h in (1, 3, 6):
        assert ("temp", h) in get and ("hum", h) in get
        assert 15 < get[("temp", h)] < 40, "không dùng số giờ tương lai (99 °C)"
    t0 = pd.Timestamp.now(tz="Asia/Ho_Chi_Minh").tz_localize(None).floor("h")
    assert pd.Timestamp(p["ts"], unit="s", tz="UTC").tz_convert("Asia/Ho_Chi_Minh").tz_localize(None) == t0
    fc = app_client.get("/api/forecast/station01").json()
    assert {x["source"] for x in fc["latest"] if x["target"] in ("temp", "hum")} == {"open-meteo"}

    sent = []
    monkeypatch.setattr(r.notifier, "telegram", lambda text, alert_id=None: sent.append(text) or True)
    text = r.forecast.daily_summary("station01")
    assert "trạm không gửi số từ" in text and "dự báo từ số Open-Meteo" in text and " °C" in text.split("Dự báo")[1]

    # trạm gửi số trở lại → đầu vào lại là trạm
    _station_run(r.mqtt, 30, temp_mean=26.0, seq0=9000)
    assert r.forecast.run_once("station01")["source"] == "station"

    # tắt nguồn dự phòng hoặc không lấy được Open-Meteo → như cũ: không có dự báo nhiệt/ẩm
    monkeypatch.setattr(r.forecast, "_openmeteo_recent", lambda: None)
    monkeypatch.setattr(r.forecast.s, "use_station_input", False)
    assert r.forecast.run_once("station01")["source"] == "unavailable"
