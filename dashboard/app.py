from __future__ import annotations

import datetime as dt
import os
from pathlib import Path

import altair as alt
import pandas as pd
import requests
import streamlit as st

import i18n as tr
import theme as ui

API = os.environ.get("API_URL", "http://localhost:8000").rstrip("/")
TZ = "Asia/Ho_Chi_Minh"
REPO = Path(__file__).resolve().parents[1]
EVIDENCE = Path(os.environ.get("EVIDENCE_DIR") or REPO / "docs" / "evidence" / "google_check")

# Tin không phải cảnh báo khí: nhãn riêng thay cho "1 · Chú ý" / "0 · Bình thường" của thang 4 cấp gas
EVENT_LABEL = {"device_offline": ("🔴 Offline", "#dc2626", "Station offline"),
               "device_down": ("🪫 Long offline", "#7c3aed", "Station offline for long: battery empty or unplugged"),
               "device_online": ("🟢 Reconnected", "#16a34a", "Station reconnected"),
               "sensor_fault": ("⚠ Sensor fault", "#6b7686", "Sensor reported a fault")}


def alert_head(a) -> str:
    """Nhãn + tên của một cảnh báo: gas dùng thang 4 cấp, sự kiện kết nối/cảm biến dùng nhãn riêng."""
    if a["type"] in EVENT_LABEL:
        lab, color, name = EVENT_LABEL[a["type"]]
        return f"<span class='lvl' style='--c:{color}'>{ui.esc(lab)}</span><b>{ui.esc(name)}</b>"
    return f"{ui.level_badge(a['level'], LEVEL[int(a['level'])][1])}<b>{ui.esc(a['type'])}</b>"

LEVEL = {0: ("🟢", "Normal"), 1: ("🟡", "Attention"), 2: ("🟠", "Warning"), 3: ("🔴", "Danger")}
TARGET_NAME = {"temp": "Temperature (°C)", "hum": "Humidity (%)", "rain_prob": "Rain probability",
               "rain_ens": "Rain — ensemble", "rain_ml": "Rain — LightGBM"}
RAIN_MAX_DEV = 10  # mục tiêu: xác suất mưa không lệch số Google (nhập tay) quá 10 điểm %
WINDOWS = {"1 hour": (dt.timedelta(hours=1), "raw", "%H:%M"), "24 hours": (dt.timedelta(hours=24), "10m", "%H:%M"),
           "7 days": (dt.timedelta(days=7), "1h", "%d/%m")}
SERIES = {"temp_dht": ("Temperature", "°C", ui.COLORS["temp"]), "hum": ("Humidity", "%RH", ui.COLORS["hum"]),
          "pressure_msl": ("MSL pressure", "hPa", ui.COLORS["pressure"]), "lux": ("Light", "lux", ui.COLORS["light"]),
          "rain_level": ("Rain level", "0–3", ui.COLORS["rain"]), "gas_ppm": ("Gas", "ppm", ui.COLORS["gas"]),
          "edge_risk": ("Edge alert level", "0–3", ui.LEVEL_COLORS[3])}
# Cảm biến tạm ẩn khỏi web (BMP280, BH1750 hỏng bus I²C sau mưa 17/12). Xoá khỏi tập này để hiện lại.
HIDDEN_SENSORS = {"bmp", "bh"}
_HIDDEN_SERIES = {"bmp": "pressure_msl", "bh": "lux"}
SERIES = {k: v for k, v in SERIES.items() if k not in {_HIDDEN_SERIES[x] for x in HIDDEN_SENSORS}}
_HIDDEN_NAMES = {"bmp": "BMP280", "bh": "BH1750"}
RAIN = ["Dry", "Drizzle", "Moderate", "Heavy"]
PAGES = {"overview": "Overview", "charts": "Charts", "forecast": "Forecast", "alerts": "Alerts",
         "device": "Device", "models": "Models", "evidence": "Evidence"}
SENSOR_COLORS = {"ok": ui.LEVEL_COLORS[0], "warn": ui.LEVEL_COLORS[1], "error": ui.LEVEL_COLORS[3],
                 "unknown": "#8e9aab"}

st.set_page_config(page_title="VKU AIoT Station", page_icon="◐", layout="wide", initial_sidebar_state="collapsed")
st.html(ui.CSS)


def api_get(path, **params):
    try:
        r = requests.get(f"{API}{path}", params={k: v for k, v in params.items() if v is not None}, timeout=15)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        st.session_state["api_error"] = f"{path}: {e}"
        return None


def error_text(r) -> str:
    try:
        return str(r.json().get("detail", r.text))
    except Exception:
        return r.text


def api_write(method, path, json=None):
    tok = st.session_state.get("token")
    if not tok:
        st.error("Please log in (account button at the top right) to do this.")
        return None
    r = requests.request(method, f"{API}{path}", json=json, headers={"Authorization": f"Bearer {tok}"}, timeout=20)
    if r.status_code >= 400:
        st.error(f"Error {r.status_code}: {tr.api(error_text(r))[:300]}")
        return None
    return r.json()


def login(user, pw):
    try:
        r = requests.post(f"{API}/api/auth/token", data={"username": user, "password": pw}, timeout=10)
        if r.ok:
            st.session_state["token"] = r.json()["access_token"]
            st.session_state["user"] = user
            return True
    except Exception:
        pass
    return False


def to_local(s):
    return pd.to_datetime(s, utc=True, format="mixed").dt.tz_convert(TZ)


def local_ts(v, fmt_="%H:%M:%S %d/%m/%Y"):
    return "—" if not v else to_local(pd.Series([v]))[0].strftime(fmt_)


def fmt(v, nd=1, unit=""):
    return "—" if v is None or (isinstance(v, float) and pd.isna(v)) else f"{v:,.{nd}f}{unit}".replace(",", " ")


def gas_status(t, online, gas_sensor, last_alert):
    """(html, màu) cho dải trạng thái khí."""
    lvl = int(t.get("edge_risk") or 0) if t else 0
    if not t:
        return "No data from the station yet", "#8e9aab"
    if not online:
        return (f"Station offline since {local_ts(t.get('ts'), '%H:%M:%S')} — gas status unknown "
                f"<small>· last level {lvl} {LEVEL[lvl][1]}</small>"), "#6b7686"
    if last_alert.get("type") == "test" and int(last_alert.get("level") or 0) > 0:
        return "Buzzer test in progress — not a gas incident", "#2563eb"
    if gas_sensor == "error":
        return "MQ-2 gas sensor fault — gas cannot be assessed", "#6b7686"
    if (t.get("extra") or {}).get("warming_up"):
        return "MQ-2 is warming up — gas not assessed yet", "#8e9aab"
    return f"Gas alert level: <b>{lvl} — {LEVEL[lvl][1]}</b>", ui.LEVEL_COLORS[lvl]


def panel(key):
    return st.container(key=f"panel-{key}")


# ------------------------------------------------------------------ khung chung
if "token" not in st.session_state and os.environ.get("DASHBOARD_USER"):
    login(os.environ["DASHBOARD_USER"], os.environ.get("DASHBOARD_PASS", ""))

devices = api_get("/api/devices") or []
ids = [d["id"] for d in devices] or ["station01"]
want = st.query_params.get("device", os.environ.get("DEFAULT_DEVICE_ID", "station01"))
dev_key = st.session_state.get("device", want if want in ids else ids[0])
dev_row = next((d for d in devices if d["id"] == dev_key), {})
online = dev_row.get("status") == "online"
st.html(ui.topbar(" · ".join(x for x in ["ESP32", "DHT22", "BMP280", "BH1750", "YL-83", "MQ-2", "MQTT"]
                              if x not in {_HIDDEN_NAMES[h] for h in HIDDEN_SENSORS}), [
    ui.pill(dev_key, "ok" if online else ("bad" if dev_row else "")),
    ui.pill("Online" if online else ("Offline" if dev_row else "Unknown"), "ok" if online else "bad"),
    ui.pill("API", "bad" if not devices and st.session_state.get("api_error") else "ok"),
]))

nav, sel, acc = st.columns([5, 2, 1.2], vertical_alignment="center")
with nav:
    qp = st.query_params.get("page", "overview")
    keys = list(PAGES)
    with st.container(key="nav"):
        page = st.radio("Page", list(PAGES.values()), index=keys.index(qp) if qp in keys else 0, horizontal=True,
                        label_visibility="collapsed")
with sel:
    device = st.selectbox("Device", ids, index=ids.index(dev_key) if dev_key in ids else 0, key="device",
                          label_visibility="collapsed")
with acc:
    with st.popover(f"👤 {st.session_state['user']}" if st.session_state.get("token") else "Log in",
                    width="stretch"):
        if st.session_state.get("token"):
            st.caption(f"Logged in as: {st.session_state.get('user')}")
            if st.button("Log out", width="stretch"):
                st.session_state.pop("token", None)
                st.rerun()
        else:
            with st.form("login"):
                u = st.text_input("Username", "admin")
                p = st.text_input("Password", type="password")
                if st.form_submit_button("Log in", type="primary"):
                    st.toast("Logged in") if login(u, p) else st.error("Wrong username or password")


# ------------------------------------------------------------------ Tổng quan
def page_overview():
    @st.fragment(run_every=2)
    def live():
        dev = api_get(f"/api/devices/{device}") or {}
        t = api_get("/api/telemetry/latest", device_id=device) or {}
        health = api_get(f"/api/sensors/{device}", minutes=10) or {}
        health["sensors"] = [s for s in health.get("sensors") or [] if s.get("sensor") not in HIDDEN_SENSORS]
        stt = {s["sensor"]: s.get("status") for s in health.get("sensors") or []}
        last_alert = (api_get("/api/alerts", device_id=device, limit=1) or [{}])[0]
        is_online = dev.get("status") == "online"
        text, color = gas_status(t, is_online, stt.get("gas"), last_alert)
        st.html(ui.status(text, color))
        st.html(ui.info_bar([
            ("Updated", local_ts(t.get("ts"), "%H:%M:%S %d/%m")),
            ("Wi-Fi RSSI", f"{dev['rssi']} dBm" if dev.get("rssi") is not None else "—"),
            ("Status", "Online" if is_online else "Offline"),
        ]))

        def c(title, sensor, value, nd, unit, sub, color):
            bad = stt.get(sensor) == "error"
            return ui.card(title, "⚠ Fault" if bad else fmt(value, nd), "" if bad else unit, sub, color, alert=bad)

        rain_lvl = t.get("rain_level")
        rain = ui.card("Rain", "⚠ Fault" if stt.get("rain") == "error" else
                       (RAIN[int(rain_lvl)] if rain_lvl is not None else "—"), "", "YL-83", ui.COLORS["rain"],
                       alert=stt.get("rain") == "error")
        st.html(ui.cards([
            c("Temperature", "dht", t.get("temp_dht"), 1, "°C", "DHT22", ui.COLORS["temp"]),
            c("Humidity", "dht", t.get("hum"), 0, "%RH", "DHT22", ui.COLORS["hum"]),
            *([] if "bmp" in HIDDEN_SENSORS else
              [c("MSL pressure", "bmp", t.get("pressure_msl"), 1, "hPa", "BMP280", ui.COLORS["pressure"])]),
            *([] if "bh" in HIDDEN_SENSORS else [c("Light", "bh", t.get("lux"), 0, "lux", "BH1750", ui.COLORS["light"])]),
            rain,
            c("Gas", "gas", t.get("gas_ppm"), 0, "ppm", "MQ-2", ui.COLORS["gas"]),
        ]))

        a, b, d = st.columns([1.2, 1, 1])
        with a, panel("sensors"):
            rows = []
            for s in health.get("sensors") or []:
                extra = ""
                if s.get("status") != "ok":
                    extra = (f"<small>Last working: {local_ts(s['last_ok'], '%H:%M:%S %d/%m')}</small>"
                             if s.get("last_ok") else "<small>Never recorded as working</small>")
                rows.append(f"<div class='sensor' style='--c:{SENSOR_COLORS.get(s.get('status'), '#8e9aab')}'><i></i>"
                            f"<div><b>{ui.esc(s['name'])}</b> <small>{ui.esc(tr.api(s['measures']))}</small>"
                            f"{ui.esc(tr.api(s['message']))}{extra}</div></div>")
            bad = [s["name"] for s in health.get("sensors") or [] if s.get("status") == "error"]
            note = (f"<p class='note' style='color:var(--bad)'>⚠ Faulty sensors: {ui.esc(', '.join(bad))} — "
                    f"their readings are not reliable.</p>") if bad else ""
            st.html(ui.title("Sensor status", f"last {health.get('window_min', 10)} min")
                    + ("".join(rows) or "<p class='empty'>No data yet.</p>") + note)
        with b, panel("forecast"):
            fc = api_get(f"/api/forecast/{device}", history_h=1) or {}
            body = "<p class='empty'>No forecast yet.</p>"
            if fc.get("latest"):
                df = pd.DataFrame(fc["latest"])
                df = df[~df.target.isin(["rain_ml", "rain_ens"])]
                df["Quantity"] = df["target"].map(TARGET_NAME)
                df["v"] = df.apply(lambda r: f"{r.value * 100:.0f} %" if r.target.startswith("rain")
                                   else f"{r.value:.1f}", axis=1)
                pv = df.pivot(index="Quantity", columns="horizon", values="v")
                pv.columns = [f"+{h}h" for h in pv.columns]
                body = ui.table(pv.reset_index()) + f"<p class='note'>Source: {ui.esc(fc.get('source'))}</p>"
            st.html(ui.title("Latest forecast") + body)
        with d, panel("alerts"):
            al = (api_get("/api/alerts", device_id=device, limit=6) or [])[:6]
            items = "".join(
                f"<div class='alert-row'><time>{local_ts(x['ts'], '%H:%M:%S %d/%m')}</time>"
                f"{alert_head(x)} · {ui.esc(x['source'])}"
                f"{' · ✅' if x.get('ack_ts') else ''}</div>" for x in al)
            st.html(ui.title("Recent alerts") + (items or "<p class='empty'>No alerts yet.</p>"))
    live()


# ------------------------------------------------------------------ Biểu đồ
def page_charts():
    tb1, tb2 = st.columns([1, 2], vertical_alignment="center")
    win = tb1.segmented_control("Window", list(WINDOWS), default="24 hours", label_visibility="collapsed") or "24 hours"
    cols = tb2.multiselect("Quantity", list(SERIES), default=[c for c in ["temp_dht", "hum", "pressure_msl", "gas_ppm"] if c in SERIES],
                           format_func=lambda c: SERIES[c][0], label_visibility="collapsed")
    delta, res, xf = WINDOWS[win]
    now = dt.datetime.now(dt.timezone.utc)
    data = api_get("/api/telemetry", device_id=device, resolution=res, **{"from": (now - delta).timestamp()})
    if not data:
        st.info("No data in this window.")
        return
    df = pd.DataFrame(data)
    df["ts"] = to_local(df["ts"])
    grid = st.columns(2)
    for i, c in enumerate(x for x in cols if x in df):
        name, unit, color = SERIES[c]
        with grid[i % 2], panel(f"chart-{c}"):
            st.html(ui.title(f"{name} ({unit})"))
            st.altair_chart(ui.line_chart(df, "ts", c, color, x_format=xf), width="stretch", theme=None)
    left, right = st.columns([2, 1])
    with left, panel("stats"):
        rows = [{"Quantity": f"{SERIES[c][0]} ({SERIES[c][1]})", "Min": fmt(df[c].min(), 1),
                 "Max": fmt(df[c].max(), 1), "Mean": fmt(df[c].mean(), 1)} for c in SERIES if c in df]
        st.html(ui.title("Statistics", win) + ui.table(pd.DataFrame(rows)) + f"<p class='note'>{len(df)} data points</p>")
    with right, panel("export"):
        st.html(ui.title("Export data"))
        st.download_button("⇩ CSV for this window", df.to_csv(index=False).encode("utf-8"), f"{device}_{res}.csv", "text/csv",
                           width="stretch")
        st.link_button("⇩ CSV raw data, 24 hours", f"{API}/api/export.csv?device_id={device}", width="stretch")


# ------------------------------------------------------------------ Dự báo
def forecast_vs_station(h: pd.DataFrame, obs: pd.DataFrame, obs_col: dict) -> pd.DataFrame:
    """MAE và độ lệch trung bình của dự báo so với số đo trạm, theo đại lượng × tầm dự báo."""
    if not len(h) or not len(obs):
        return pd.DataFrame()
    o = obs.copy()
    o["t_mid"] = o["ts"] + pd.Timedelta(minutes=30)
    o = o.sort_values("t_mid")
    rows = []
    for tgt, col in obs_col.items():
        if col not in o:
            continue
        for hz in (1, 3, 6):
            d = h[(h.target == tgt) & (h.horizon == hz)].sort_values("valid_at").drop_duplicates("valid_at", keep="last")
            if not len(d):
                continue
            m = pd.merge_asof(d[["valid_at", "value"]], o[["t_mid", col]].dropna(), left_on="valid_at", right_on="t_mid",
                              direction="nearest", tolerance=pd.Timedelta(minutes=30)).dropna()
            if not len(m):
                continue
            e = m["value"] - m[col]
            rows.append({"Quantity": TARGET_NAME[tgt], "Horizon": f"+{hz}h", "Hours": len(m),
                         "MAE": round(float(e.abs().mean()), 2), "Mean dev. (forecast − measured)": round(float(e.mean()), 2)})
    return pd.DataFrame(rows)


def google_table(rows: list[dict]) -> pd.DataFrame:
    """Bảng số Google đã nhập so với dự báo ensemble đã hiệu chỉnh (giờ địa phương, điểm %)."""
    if not rows:
        return pd.DataFrame()
    d = pd.DataFrame(rows)
    d["Time"] = to_local(d["valid_at"]).dt.strftime("%H:%M %d/%m")
    d["Deviation"] = (d["pred_pct"] - d["google_pct"]).abs()
    out = pd.DataFrame({"Time": d["Time"], "Google (%)": d["google_pct"].round(0),
                        "System (%)": d["pred_pct"].round(0), "Deviation (points)": d["Deviation"].round(0)})
    out["≤ 10"] = ["✅" if e <= RAIN_MAX_DEV else "❌" for e in d["Deviation"]]
    return out


def google_panel():
    """Nhập số Google tra trên Google Search (miễn phí) → so sánh, rồi học hiệu chỉnh ensemble."""
    g = api_get("/api/rain/google", limit=24) or {}
    m, cal = g.get("metrics") or {}, g.get("calibration") or {}
    n, need = m.get("n") or 0, g.get("min_fit_rows", 40)
    with panel("fc-google"):
        summary = (f"{n} hours entered · mean deviation {m['MAE']:.1f} points · {m['within10'] * 100:.0f} % of hours within ≤ {RAIN_MAX_DEV}"
                   if n else "No Google figures entered yet")
        w = cal.get("weights") or {}
        how = (f"In use: <b>{ui.esc(cal.get('version', '?'))}</b> — threshold {cal.get('threshold')} mm, weights "
               + ", ".join(f"{ui.esc(k)} {v:g}" for k, v in w.items())
               + (", isotonic mapping" if cal.get("isotonic") else ""))
        st.html(ui.title("Rain probability vs. Google", "entered by hand, free") + f"<p class='note'>{summary}. {how}.</p>")
        now = pd.Timestamp.now(tz=TZ)
        with st.form("google-form", clear_on_submit=True, border=False):
            c1, c2 = st.columns(2)
            day = c1.date_input("Date shown by Google", value=now.date(), format="DD/MM/YYYY")
            first = c2.selectbox("First hour (leftmost box)", list(range(24)), index=(now.hour + 1) % 24,
                                 format_func=lambda x: f"{x:02d}:00")
            cols = st.columns(5)
            vals = [cols[k].number_input(f"Box {k + 1} (%)", 0, 100, value=None, step=10, key=f"g{k}") for k in range(5)]
            if st.form_submit_button("Save Google figures", width="stretch"):
                t0 = pd.Timestamp(day) + pd.Timedelta(hours=first)
                items = [{"valid_at": (t0 + pd.Timedelta(hours=k)).isoformat(), "pct": v}
                         for k, v in enumerate(vals) if v is not None]
                if not items:
                    st.warning("No box filled in.")
                elif api_write("POST", "/api/rain/google", {"items": items}):
                    st.toast(f"Saved {len(items)} hours")
                    st.rerun()
        if st.button(f"Re-fit calibration from Google figures ({n}/{need} hours)", disabled=n < need, width="stretch"):
            c = api_write("POST", "/api/rain/calibrate")
            if c:
                v = (c.get("metrics") or {}).get("valid_recent") or {}
                st.toast(f"New calibration {c['version']}: mean deviation {v.get('MAE')} points on the latest data")
                st.rerun()
        t = google_table(g.get("rows") or [])
        if len(t):
            st.html(ui.table(t))
        st.html("<p class='note'>Search \"weather at VKU\" on Google, pick the right date and enter the 5 hourly rain probabilities. "
                "The system stores the Open-Meteo ensemble forecast (ECMWF + GFS + ICON, free) for those hours; after "
                f"{need} hours, re-fit to choose the rain threshold and model weights closest to Google.</p>")


def page_forecast():
    fc = api_get(f"/api/forecast/{device}", history_h=72) or {}
    tb1, tb2 = st.columns([3, 1], vertical_alignment="center")
    horizon = tb1.segmented_control("Forecast horizon", [1, 3, 6], default=1, format_func=lambda x: f"+{x} h",
                                    label_visibility="collapsed") or 1
    if tb2.button("⟳ Run forecast now", width="stretch"):
        if api_write("POST", f"/api/forecast/{device}/run"):
            st.toast("Forecast done")
            st.rerun()
    if not fc.get("history"):
        st.info("No forecast yet. The backend runs a forecast every 10 minutes.")
        google_panel()
        return
    if {x["target"]: x.get("source") for x in fc.get("latest", [])}.get("temp") == "open-meteo":
        st.info("The station is not sending data: temperature and humidity are forecast from the last 48 hours of Open-Meteo data "
                "(outdoor temperature, usually a few degrees lower than the reading inside the enclosure).")
    h = pd.DataFrame(fc["history"])
    h["valid_at"] = to_local(h["valid_at"])
    r = h[h.target == "rain_prob"].sort_values("created_at").groupby("horizon").tail(1).sort_values("horizon")
    e = h[h.target == "rain_ens"].set_index(["created_at", "horizon"])["value"]

    def rain_card(row):
        ev = e.get((row.created_at, row.horizon))
        if ev is None:
            return ui.card(f"Rain in the next {int(row.horizon)} h", f"{row.value * 100:.0f}", "%",
                           "LightGBM (fallback, no ensemble)", ui.COLORS["hum"])
        return ui.card(f"Rain at +{int(row.horizon)} h", f"{row.value * 100:.0f}", "%",
                       f"Ensemble {ev * 100:.0f} % · station {(row.value - ev) * 100:+.0f}", ui.COLORS["hum"])
    st.html(ui.cards([rain_card(row) for _, row in r.iterrows()]))
    now = dt.datetime.now(dt.timezone.utc)
    obs = pd.DataFrame(api_get("/api/telemetry", device_id=device, resolution="1h",
                               **{"from": (now - dt.timedelta(hours=72)).timestamp()}) or [])
    if len(obs):
        obs["ts"] = to_local(obs["ts"])
    obs_col = {"temp": "temp_dht", "hum": "hum"}
    cols = st.columns(2)
    for i, tgt in enumerate(["temp", "hum"]):
        d = h[(h.target == tgt) & (h.horizon == horizon)].sort_values("valid_at").drop_duplicates("valid_at",
                                                                                                    keep="last")
        if not len(d):
            continue
        color = ui.COLORS["temp" if tgt == "temp" else "hum"]
        base = alt.Chart(d).encode(x=alt.X("valid_at:T", title=None, axis=alt.Axis(format="%H:%M %d/%m")))
        band = base.mark_area(opacity=0.15, color=color).encode(
            y=alt.Y("lower:Q", scale=alt.Scale(zero=False), title=None), y2="upper:Q")
        line = base.mark_line(color=color, strokeWidth=2, point=alt.OverlayMarkDef(color=color, size=30)).encode(
            y="value:Q", tooltip=[alt.Tooltip("valid_at:T", title="Time", format="%H:%M %d/%m"),
                                  alt.Tooltip("value:Q", title="Forecast", format=".1f"),
                                  alt.Tooltip("lower:Q", title="Low", format=".1f"),
                                  alt.Tooltip("upper:Q", title="High", format=".1f")])
        layers = [band, line]
        if len(obs) and obs_col[tgt] in obs:
            layers.append(alt.Chart(obs).mark_line(color=ui.COLORS["observed"], strokeDash=[4, 3]).encode(
                x="ts:T", y=f"{obs_col[tgt]}:Q"))
        with cols[i], panel(f"fc-{tgt}"):
            st.html(ui.title(TARGET_NAME[tgt], f"+{horizon} h"))
            st.altair_chart(alt.layer(*layers).properties(height=250), width="stretch", theme=None)
    st.html("<p class='note'>Coloured line: forecast; shaded area: 95 % confidence interval. Grey dashes: station readings.</p>")
    err = forecast_vs_station(h, obs, obs_col)
    if len(err):
        with panel("fc-err"):
            st.html(ui.title("Forecast error vs. station readings") + ui.table(err))
    google_panel()


# ------------------------------------------------------------------ Cảnh báo
def page_alerts():
    c1, c2, c3 = st.columns([2, 1, 1], vertical_alignment="center")
    # Bộ lọc gồm 4 cấp cảnh báo khí + các loại tin sự kiện (mất/có lại kết nối, cảm biến lỗi)
    opts = [3, 2, 1, 0] + list(EVENT_LABEL)
    pick = c1.multiselect("Filter", opts, default=[3, 2, 1, "device_offline", "device_down", "device_online"],
                          format_func=lambda x: EVENT_LABEL[x][0] if isinstance(x, str) else f"{x} · {LEVEL[x][1]}",
                          label_visibility="collapsed", placeholder="Choose gas levels or event types")
    lvl = [x for x in pick if not isinstance(x, str)]
    kinds = [x for x in pick if isinstance(x, str)]
    src = c2.selectbox("Source", ["all", "edge", "cloud"], label_visibility="collapsed")
    unacked = c3.toggle("Unacknowledged only")
    al = api_get("/api/alerts", device_id=device, limit=500, unacked=unacked or None,
                 source=None if src == "all" else src) or []
    df = pd.DataFrame(al)
    if not len(df):
        st.info("No alerts.")
        return
    event = df.type.isin(list(EVENT_LABEL))
    df = df[(~event & df.level.isin(lvl)) | df.type.isin(kinds)]  # cấp chỉ áp cho cảnh báo khí
    df["ts_local"] = to_local(df["ts"])
    if len(df):
        with panel("timeline"):
            st.html(ui.title("Timeline", f"{len(df)} alerts"))
            tl = alt.Chart(df).mark_circle(size=90, opacity=0.85).encode(
                x=alt.X("ts_local:T", title=None, axis=alt.Axis(format="%H:%M %d/%m")),
                y=alt.Y("level:Q", scale=alt.Scale(domain=[0, 3]), title=None, axis=alt.Axis(values=[0, 1, 2, 3])),
                color=alt.Color("source:N", title="Source", scale=alt.Scale(range=["#2563eb", "#e8590c"])),
                tooltip=[alt.Tooltip("ts_local:T", title="Time", format="%H:%M:%S %d/%m"), "level", "type", "source",
                         "gas_ppm"])
            st.altair_chart(tl.properties(height=190), width="stretch", theme=None)
    with panel("alert-list"):
        st.html(ui.title("List"))
        for _, a in df.head(50).iterrows():
            left, right = st.columns([6, 1], vertical_alignment="center")
            ppm = f" · {fmt(a.gas_ppm, 0)} ppm" if a.gas_ppm is not None and not pd.isna(a.gas_ppm) else ""
            cause = f" · {', '.join(a.cause)}" if isinstance(a.cause, list) and a.cause else ""
            detail = (f" · {ui.esc(tr.api(a.message))}" if a.type in EVENT_LABEL and isinstance(a.message, str) and a.message
                      else f" · {ui.esc(a.source)}{ui.esc(ppm)}{ui.esc(cause)}")
            left.html(f"<div class='alert-row'><time>{a.ts_local:%H:%M:%S %d/%m/%Y}</time>"
                      f"{alert_head(a)}{detail}</div>")
            if pd.isna(a.ack_ts) and a.level > 0:
                if right.button("Acknowledge", key=f"ack{a.id}", width="stretch"):
                    if api_write("POST", f"/api/alerts/{int(a.id)}/ack", json={"by": st.session_state.get("user")}):
                        st.toast("Alert acknowledged")
                        st.rerun()
            elif not pd.isna(a.ack_ts):
                right.html(f"<span class='pill ok'><i></i><b>{ui.esc(a.acknowledged_by)}</b></span>")


# ------------------------------------------------------------------ Thiết bị
def page_device():
    dev = api_get(f"/api/devices/{device}") or {}
    cfg = (dev.get("config") or {}).get("config") or {}
    st.html(ui.info_bar([("Device", tr.api(dev.get("name", device))), ("Location", tr.api(dev.get("location")) or "—"),
                         ("Firmware", dev.get("fw") or "—"),
                         ("Last seen", local_ts(dev.get("last_seen"), "%H:%M:%S %d/%m")),
                         ("Status", dev.get("status") or "—")]))
    left, right = st.columns([1, 2])
    with left, panel("cmd"):
        st.html(ui.title("Device control"))
        for cmd, label, kind in [("test_alarm", "🔔 Test buzzer", "primary"), ("mute", "🔇 Mute buzzer 5 min", "secondary"),
                                 ("calibrate", "🎯 Calibrate R0", "secondary"), ("reboot", "⏻ Reboot", "secondary")]:
            if st.button(label, width="stretch", type=kind):
                r = api_write("POST", f"/api/devices/{device}/cmd", json={"cmd": cmd})
                if r:
                    st.toast(f"Sent {cmd} (id {r['id'][:8]})")
        if st.button("📨 Send weather to Telegram", width="stretch"):
            with st.spinner("Running the forecast and sending…"):
                r = api_write("POST", f"/api/notify/weather/{device}")
            if r:
                st.toast("Weather message sent to Telegram")
        st.html("<p class='note'>Commands go through MQTT <code>…/cmd</code>; the device replies on <code>…/ack</code>. "
                "The Telegram button sends the current readings and the 1/3/6-hour forecast right away.</p>")
    with right, panel("cfg"):
        st.html(ui.title("Thresholds & interval"))
        with st.form("cfg", border=False):
            c = st.columns(3)
            th1 = c[0].number_input("Attention threshold (ppm)", 1.0, 9999.0, float(cfg.get("th1", 300)))
            th2 = c[1].number_input("Warning threshold (ppm)", 1.0, 9999.0, float(cfg.get("th2", 1000)))
            th3 = c[2].number_input("Danger threshold (ppm)", 1.0, 9999.0, float(cfg.get("th3", 2000)))
            c = st.columns(3)
            slope1 = c[0].number_input("Abnormal slope (ppm/s)", 0.1, 1000.0, float(cfg.get("slope1", 15)))
            hyst = c[1].slider("Hysteresis", 0.0, 0.45, float(cfg.get("hyst", 0.15)))
            tel = c[2].number_input("Telemetry interval (ms)", 1000, 600000, int(cfg.get("telemetry_ms", 5000)), step=1000)
            c = st.columns(3)
            dbu = c[0].number_input("Debounce up (samples)", 1, 30, int(cfg.get("debounce_up", 3)))
            dbd = c[1].number_input("Debounce down (samples)", 1, 60, int(cfg.get("debounce_down", 5)))
            dtemp3 = c[2].number_input("Temp. rise → Danger (°C/min)", 0.1, 20.0, float(cfg.get("dtemp3", 1.0)))
            if st.form_submit_button("💾 Send configuration to device", type="primary"):
                r = api_write("PUT", f"/api/devices/{device}/config",
                              json={"th1": th1, "th2": th2, "th3": th3, "slope1": slope1, "hyst": hyst,
                                    "telemetry_ms": int(tel), "debounce_up": int(dbu), "debounce_down": int(dbd),
                                    "dtemp3": dtemp3})
                if r:
                    st.toast(f"Configuration v{r['version']} sent — waiting for the device to confirm")
    hist = api_get(f"/api/devices/{device}/configs") or []
    cmds = api_get(f"/api/devices/{device}/commands") or []
    a, b = st.columns(2)
    with a, panel("cfg-hist"):
        body = "<p class='empty'>None yet.</p>"
        if hist:
            h = pd.DataFrame(hist)[["version", "created_at", "created_by", "acked"]]
            h["created_at"] = to_local(h["created_at"]).dt.strftime("%H:%M %d/%m")
            h["acked"] = h["acked"].map({True: "✅", False: "—"})
            body = ui.table(h.rename(columns={"version": "Version", "created_at": "Time", "created_by": "Sent by",
                                              "acked": "Received"}))
        st.html(ui.title("Configuration history") + body)
    with b, panel("cmd-hist"):
        body = "<p class='empty'>None yet.</p>"
        if cmds:
            c = pd.DataFrame(cmds)[["created_at", "cmd", "created_by", "acked"]]
            c["created_at"] = to_local(c["created_at"]).dt.strftime("%H:%M %d/%m")
            c["acked"] = c["acked"].map({True: "✅", False: "—"})
            body = ui.table(c.rename(columns={"created_at": "Time", "cmd": "Command", "created_by": "Sent by",
                                              "acked": "Received"}))
        st.html(ui.title("Command history") + body)
    if dev.get("last_status"):
        with st.expander("Detailed status"):
            st.json(dev["last_status"])


# ------------------------------------------------------------------ Mô hình
def page_models():
    ms = api_get("/api/models") or []
    if ms:
        df = pd.DataFrame(ms)
        act = df[df.active].sort_values("name")[["name", "model", "model_ver", "metric_name", "metric_value"]].copy()
        act["metric_value"] = act["metric_value"].map(lambda v: f"{v:.3f}")
        with panel("models"):
            st.html(ui.title("Active models", f"{len(act)} models") + ui.table(act.rename(columns={
                "name": "Name", "model": "Algorithm", "model_ver": "Version", "metric_name": "Metric",
                "metric_value": "Value"})))
        with st.expander("Full registry history"):
            st.dataframe(df[["name", "model_ver", "model", "metric_value", "active", "created_at"]], hide_index=True)
    for f, name in [("results_forecast.md", "Forecast results")]:
        p = REPO / "docs" / "report" / f
        if p.exists():
            with st.expander(name):
                st.markdown(tr.report(p.read_text(encoding="utf-8")))


# ------------------------------------------------------------------ Bằng chứng giám sát
EVIDENCE_SHOTS = {"01_google_nhiet_do": "Google Weather: current temperature, humidity and chance of rain",
                  "02_google_luong_mua": "Google Weather: Precipitation tab",
                  "03_dashboard_du_bao": "Dashboard: station forecast",
                  "04_dashboard_sai_so_tram": "Dashboard: forecast error vs. station readings",
                  "05_dashboard_mua_so_voi_google": "Dashboard: chance of rain vs. Google (after entry)"}


def _evidence_summary(d: Path) -> dict:
    """Đọc 3 dòng cộng dồn cuối trong check.txt (do tools/google_check.py in)."""
    row = {"Round": d.name.replace("_", " ")}
    if (d / "note.txt").exists():
        row["Result"] = "Note: " + tr.note(d.name, (d / "note.txt").read_text(encoding="utf-8"))
        return row
    txt = (d / "check.txt").read_text(encoding="utf-8") if (d / "check.txt").exists() else ""
    cum = txt.split("Cộng dồn")[-1] if "Cộng dồn" in txt else ""
    for name, key in [("Nhiệt độ", "Temp. (%)"), ("Độ ẩm", "Humidity (%)"), ("Mưa", "Rain (points)")]:
        ln = next((x for x in cum.splitlines() if x.strip().startswith(name)), "")
        if "lệch TB" in ln:
            parts = ln.split()
            row[key] = parts[parts.index("TB") + 1]
            row[key + " days"] = next((p.split("=")[1] for p in parts if p.startswith("ngày=")), "")
    row["Result"] = "MET" if cum.count("ĐẠT") - cum.count("CHƯA ĐẠT") >= 3 else "not met (see details)"
    return row


def page_evidence():
    runs = sorted([d for d in EVIDENCE.iterdir() if d.is_dir()], reverse=True) if EVIDENCE.exists() else []
    with panel("ev_sum"):
        st.html(ui.title("Evidence: forecast monitoring vs. Google Weather", f"{len(runs)} checks")
                + "<p class='note'>Each round (every 3 hours) captures the Google Weather widget and the dashboard, and stores all figures "
                  "read and the comparison. Target: accumulated error &lt; 10 % (temperature, humidity) and &lt; 10 points (rain), over "
                  "≥ 4 different days. Temperature is measured inside the enclosure, so it reads higher than "
                  "outdoors; figures are recorded as measured, without compensation. "
                  "Screenshots keep the language used when they were taken.</p>")
        if not runs:
            st.info("No saved checks yet.")
            return
        st.html(ui.table(pd.DataFrame([_evidence_summary(d) for d in runs]).fillna("—")))
    with panel("ev_run"):
        pick = st.selectbox("View round", [d.name for d in runs], format_func=lambda n: n.replace("_", " "))
        d = EVIDENCE / pick
        shots = sorted(p for p in d.iterdir() if p.suffix.lower() in (".png", ".jpg", ".jpeg"))
        for i in range(0, len(shots), 2):
            cols = st.columns(2)
            for c, p in zip(cols, shots[i:i + 2]):
                c.image(str(p), caption=EVIDENCE_SHOTS.get(p.stem, p.stem), width="stretch")
        if (d / "note.txt").exists():
            st.warning(tr.note(d.name, (d / "note.txt").read_text(encoding="utf-8")))
        if (d / "check.txt").exists():
            st.markdown("**Comparison result** (`check.txt`)")
            st.code(tr.check((d / "check.txt").read_text(encoding="utf-8")), language=None)
        if (d / "google.json").exists():
            import json as _json
            g = _json.loads((d / "google.json").read_text(encoding="utf-8"))
            st.markdown("**Figures read from Google** (`google.json`)" + (f": {tr.google(g['source'])}" if g.get("source") else ""))
            st.html(ui.table(pd.DataFrame(g.get("hours", [])).rename(
                columns={"t": "Time", "temp": "Temp. (°C)", "pop": "Chance of rain (%)"})))
        for f in sorted(p for p in d.iterdir() if p.suffix == ".json"):
            st.download_button(f"Download {f.name}", f.read_bytes(), file_name=f"{pick}_{f.name}", key=f"dl{f.name}")


{"overview": page_overview, "charts": page_charts, "forecast": page_forecast, "alerts": page_alerts,
 "device": page_device, "models": page_models, "evidence": page_evidence}[keys[list(PAGES.values()).index(page)]]()

if st.session_state.get("api_error"):
    st.warning(st.session_state.pop("api_error"))
