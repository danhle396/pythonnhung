from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from unittest import mock

import pytest

st_testing = pytest.importorskip("streamlit.testing.v1")

HERE = Path(__file__).resolve().parent
APP = str(HERE.parent / "app.py")
FIX = json.loads((HERE / "api_fixture.json").read_text(encoding="utf-8"))
PAGES = ["overview", "charts", "forecast", "alerts", "device"]


class Resp:
    def __init__(self, data, status=200):
        self._data, self.status_code, self.ok, self.text = data, status, status < 400, json.dumps(data)

    def json(self):
        return self._data

    def raise_for_status(self):
        if not self.ok:
            raise RuntimeError(self.status_code)


def fake_get(url, params=None, **kw):
    path = "/" + url.split("://", 1)[-1].split("/", 1)[1]
    return Resp(FIX[path]) if path in FIX else Resp({"detail": "not found"}, 404)


def fake_post(url, data=None, **kw):
    return Resp({"access_token": "t", "token_type": "bearer"})


SENT = []


def fake_request(method, url, json=None, **kw):
    SENT.append((method, url, json))
    if url.endswith("/config"):
        return Resp({"version": 1})
    if "/ack" in url:
        return Resp({"ok": True})
    return Resp({"id": "0123456789abcdef"})


@pytest.fixture(autouse=True)
def patched(monkeypatch):
    monkeypatch.setenv("DASHBOARD_USER", "admin")
    monkeypatch.setenv("DASHBOARD_PASS", "x")
    with mock.patch("requests.get", fake_get), mock.patch("requests.post", fake_post), \
            mock.patch("requests.request", fake_request):
        yield


@pytest.mark.parametrize("page", PAGES)
def test_page_renders_without_exception(page):
    at = st_testing.AppTest.from_file(APP, default_timeout=60)
    at.query_params["page"] = page
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert at.radio[0].value == ["Overview", "Charts", "Forecast", "Alerts", "Device"][PAGES.index(page)]
    assert any("topbar" in h.proto.body for h in at.html), "thiếu thanh trên cùng"


def test_overview_shows_sensor_status():
    at = st_testing.AppTest.from_file(APP, default_timeout=60)
    at.query_params["page"] = "overview"
    at.run()
    html = " ".join(h.proto.body for h in at.html)
    assert "Sensor status" in html
    hidden = {"bmp", "bh"}  # khớp HIDDEN_SENSORS trong app.py
    shown = [s for s in FIX["/api/sensors/station01"]["sensors"] if s["sensor"] not in hidden]
    for s in shown:
        assert s["name"] in html
    for s in FIX["/api/sensors/station01"]["sensors"]:
        if s["sensor"] in hidden:
            assert s["name"] not in html, f"{s['name']} phải bị ẩn"
    assert "MSL pressure" not in html and "Light" not in html
    bad = [s for s in shown if s["status"] == "error"]
    if bad:
        assert "Faulty sensors" in html
        assert "card alert" in html and "⚠ Fault" in html


def test_ack_and_device_page():
    SENT.clear()
    at = st_testing.AppTest.from_file(APP, default_timeout=60)
    at.query_params["page"] = "alerts"
    at.run()
    ack = [b for b in at.button if b.key and b.key.startswith("ack")]
    assert ack, "phải có nút xác nhận cho cảnh báo chưa ack"
    ack[0].click().run()
    assert any("/ack" in u for _, u, _ in SENT)

    at = st_testing.AppTest.from_file(APP, default_timeout=60)
    at.query_params["page"] = "device"
    at.run()
    labels = [b.label for b in at.button]
    for keep in ("Test buzzer", "Mute buzzer 5 min", "Reboot", "Send weather to Telegram"):
        assert any(keep in x for x in labels), keep
    assert not any("Calibrate" in x or "Send configuration" in x for x in labels) and not at.number_input
    html = " ".join(h.proto.body for h in at.html)
    assert "Thresholds" not in html and "Configuration history" not in html and "Command history" not in html
    assert "Commands go through MQTT" not in html and not at.expander
    for text, cmd in (("Test buzzer", "test_alarm"), ("Mute buzzer", "mute"), ("Reboot", "reboot")):
        SENT.clear()
        next(b for b in at.button if text in b.label).click().run()
        assert [j for m, u, j in SENT if m == "POST" and u.endswith("/cmd")] == [{"cmd": cmd}]


def test_forecast_page_rain_from_ensemble_and_google_entry(monkeypatch):
    fc = json.loads(json.dumps(FIX["/api/forecast/station01"]))
    for part in ("latest", "history"):
        extra = []
        for row in fc[part]:
            if row["target"] == "rain_prob":
                extra.append({**row, "target": "rain_ens", "value": max(0.0, row["value"] - 0.05)})
                extra.append({**row, "target": "rain_ml", "value": min(1.0, row["value"] + 0.2)})
        fc[part] += extra
    monkeypatch.setitem(FIX, "/api/forecast/station01", fc)
    monkeypatch.setitem(FIX, "/api/rain/google", {
        "rows": [{"id": 1, "entered_at": "2026-11-19T09:00:00+00:00", "valid_at": "2026-11-20T10:00:00+00:00",
                  "google_pct": 70.0, "pred_pct": 66.0, "default_pct": 66.0},
                 {"id": 2, "entered_at": "2026-11-19T09:00:00+00:00", "valid_at": "2026-11-20T13:00:00+00:00",
                  "google_pct": 40.0, "pred_pct": 66.0, "default_pct": 66.0}],
        "metrics": {"n": 2, "MAE": 15.0, "within10": 0.5}, "min_fit_rows": 40,
        "calibration": {"version": "ens-default", "threshold": 1.0, "weights": {"ecmwf": 1, "gfs": 1, "icon": 1},
                        "n": 0, "metrics": None, "isotonic": False}})
    at = st_testing.AppTest.from_file(APP, default_timeout=60)
    at.query_params["page"] = "forecast"
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    html = " ".join(h.proto.body for h in at.html)
    assert "Rain at +1 h" in html and "Ensemble " in html
    assert "Rain probability vs. Google" in html and "2 hours entered" in html and "50 % of hours within ≤ 10" in html
    assert "17:00 20/11" in html and "❌" in html and "✅" in html
    assert any("Re-fit" in b.label and b.disabled for b in at.button), "chưa đủ 40 giờ thì không cho học lại"


def test_removed_pages_fall_back_to_overview():
    """Trang Models và Evidence đã bỏ (24/12/2026): link cũ mở trang Overview, không lỗi."""
    for page in ("models", "evidence"):
        at = st_testing.AppTest.from_file(APP, default_timeout=60)
        at.query_params["page"] = page
        at.run()
        assert not at.exception, [e.value for e in at.exception]
        assert at.radio[0].value == "Overview" and at.radio[0].options == ["Overview", "Charts", "Forecast", "Alerts", "Device"]


def test_connection_events_have_own_labels():
    """Tin mất/có lại kết nối không mang nhãn "1 · Attention" của thang cảnh báo khí."""
    alerts = [dict(FIX["/api/alerts"][0], id=901, type="device_offline", level=1, source="cloud", cause=["lwt"],
                   message="Lần cuối nhận số lúc 14:46:01 17/12.", ts="2026-12-17T07:46:25+00:00"),
              dict(FIX["/api/alerts"][0], id=902, type="device_online", level=0, source="cloud", cause=["reconnect"],
                   message="Mất kết nối khoảng 26 giây (từ 14:46:00 17/12).", ts="2026-12-17T07:46:26+00:00"),
              dict(FIX["/api/alerts"][0], id=903, type="gas", level=1, source="edge", cause=["gas_ppm>300"],
                   gas_ppm=350.0, ts="2026-12-17T07:50:00+00:00")]
    with mock.patch.dict(FIX, {"/api/alerts": alerts}):
        at = st_testing.AppTest.from_file(APP, default_timeout=60)
        at.query_params["page"] = "alerts"
        at.run()
    assert not at.exception, [e.value for e in at.exception]
    rows = [h.proto.body for h in at.html if "alert-row" in h.proto.body]
    off = next(r for r in rows if "Station offline" in r)
    on = next(r for r in rows if "Station reconnected" in r)  # cấp 0 vẫn hiện dù bộ lọc mặc định là 1–3
    gas = next(r for r in rows if "gas" in r)
    assert "🔴 Offline" in off and "Attention" not in off and "14:46:01" in off
    assert "🟢 Reconnected" in on and "about 26 s" in on
    assert "1 · Attention" in gas and "350 ppm" in gas
    # Bộ lọc có nhãn kết nối; bỏ chọn "Offline" thì tin đó biến mất, tin khí và tin có lại kết nối vẫn còn
    ms = at.multiselect[0]
    assert "🔴 Offline" in ms.options and "🪫 Long offline" in ms.options and "🟢 Reconnected" in ms.options and "⚠ Sensor fault" in ms.options
    with mock.patch.dict(FIX, {"/api/alerts": alerts}):
        ms.unselect("device_offline").run()
    rows = [h.proto.body for h in at.html if "alert-row" in h.proto.body]
    assert not any("Station offline" in r for r in rows)
    assert any("Station reconnected" in r for r in rows) and any("350 ppm" in r for r in rows)


VN = re.compile("[À-ÃÈ-ÊÌÍÒ-ÕÙÚÝà-ãè-êìíò-õùúýĂăĐđĨĩŨũƠơƯưẠ-ỹ]")


@pytest.mark.parametrize("page", PAGES)
def test_no_vietnamese_left_on_page(page):
    """Dashboard hiển thị toàn tiếng Anh, kể cả tin đã lưu trong CSDL và nhật ký giám sát thật."""
    at = st_testing.AppTest.from_file(APP, default_timeout=60)
    at.query_params["page"] = page
    at.run()
    texts = [h.proto.body for h in at.html] + [m.value for m in at.markdown] + [c.value for c in at.code]
    texts += [x.value for k in ("info", "warning", "error", "caption") for x in getattr(at, k)]
    texts += [w.label for k in ("button", "selectbox", "multiselect", "number_input", "toggle", "slider", "date_input",
                                "text_input", "radio", "expander") for w in at.get(k) if getattr(w, "label", None)]
    bad = [re.sub("<style>.*?</style>", "", t, flags=re.S) for t in texts]
    bad = [t[:300] for t in bad if VN.search(t)]
    assert not bad, bad


def _i18n():
    sys.path.insert(0, str(HERE.parent))
    import i18n
    return i18n


def test_i18n_keeps_numbers_and_unknown_text():
    tr = _i18n()
    assert tr.api("Mất kết nối ngắn khoảng 42 giây (từ 17:58:11 23/12). Nguyên nhân: Wi-Fi chập chờn (dưới 1 phút), "
                  "lượt pin vẫn tiếp tục.") == ("Short disconnection, about 42 s (since 17:58:11 23/12). Cause: unstable "
                                                "Wi-Fi (under 1 min); the battery run continues.")
    assert tr.api("led_green") == "led_green" and tr.api(None) == ""
    assert tr.note("khong-co", "ghi chú lạ\n") == "ghi chú lạ"


def test_i18n_covers_backend_sensor_messages():
    """Câu trong backend đổi mà quên dịch thì test này hỏng (chỉ chạy khi có mã nguồn backend)."""
    src = HERE.parents[1] / "backend" / "app"
    if not src.exists():
        pytest.skip("không có backend")
    tr = _i18n()
    for m in ["Trạm không gửi dữ liệu trong 10 phút (lần cuối 18:03:54 23/12)", "Trạm mất kết nối từ 18:03:54 23/12",
              "Mất dữ liệu: không đọc được cảm biến (kiểm tra dây, nguồn, địa chỉ I²C)",
              "Chập chờn: 3/40 lần đọc lỗi trong 10 phút", "Đang làm nóng — chưa đánh giá khí", "Hoạt động bình thường",
              "Cảm biến báo lỗi (tín hiệu đứng yên, mất tín hiệu hoặc bão hoà)",
              "Tín hiệu đứng yên ở mức thấp nhất ADC đo được (≈ 142 mV) ≥ 5 phút: không khí rất sạch hoặc AO chưa nối "
              "vào GPIO32 — thử xả gas bật lửa (không đánh lửa) gần cảm biến"]:
        assert not VN.search(tr.api(m)), tr.api(m)


def test_chart_breaks_line_where_station_sent_nothing():
    import pandas as pd
    sys.path.insert(0, str(HERE.parent))
    import theme as ui
    day = "2026-12-24 "
    df = pd.DataFrame({"ts": pd.to_datetime([day + t for t in ("15:40", "15:50", "16:00", "16:30", "19:50")]),
                       "hum": [77.2, 73.4, 74.2, 77.19, 77.5]})
    d = ui.break_gaps(df, "ts", "hum", pd.Timedelta(minutes=10))
    assert d["hum"].isna().tolist() == [False, False, False, True, False, True, False]
    assert d.loc[d["alone"], "ts"].dt.strftime("%H:%M").tolist() == ["16:30", "19:50"]
    assert d["hum"].dropna().tolist() == df["hum"].tolist()  # số đo giữ nguyên
    band = ui.break_gaps(df.assign(lower=70.0), "ts", "hum", pd.Timedelta(minutes=10), keep=["lower"])
    assert band["lower"].isna().tolist() == band["hum"].isna().tolist()  # dải tin cậy đứt cùng chỗ với đường
    full = ui.break_gaps(df.iloc[:3], "ts", "hum", pd.Timedelta(minutes=10))
    assert len(full) == 3 and not full["alone"].any()
    # cảm biến hỏng từ 16:00: trục giờ vẫn kéo tới 19:50 (dòng cuối của trạm), không rút ngắn về 16:00
    df["ts"] = df["ts"].dt.tz_localize("Asia/Ho_Chi_Minh")
    df.loc[3:, "hum"] = float("nan")
    d = ui.break_gaps(df, "ts", "hum", pd.Timedelta(minutes=10))
    assert d["ts"].max() == df["ts"].max() and d["hum"].dropna().tolist() == [77.2, 73.4, 74.2]
    ui.line_chart(df, "ts", "hum", "#000000", max_gap=pd.Timedelta(minutes=10)).to_dict()
