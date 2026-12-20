"""Đối chiếu dự báo của trạm với số Google Search (đọc bằng trình duyệt) và ghi nhật ký sai số.

Dùng:  python tools/google_check.py <file.json>     (ghi nhật ký rồi báo cáo)
       python tools/google_check.py --report          (chỉ báo cáo, không ghi)
JSON:  {"hum_now": 88, "hours": [{"t": "2026-12-16T23:00", "temp": 25, "pop": 25}, ...]}
       Giờ địa phương; phần tử đầu tiên là giờ hiện tại của Google; hum_now là độ ẩm Google của giờ đó.
Nhiệt, ẩm: sai số tương đối |hệ thống − Google| / Google (%). Mưa: lệch điểm %.
Không lấy dữ liệu từ Google: số Google do người/Claude đọc trên trình duyệt rồi đưa vào file JSON.

Đánh giá theo LƯỢT PIN: một lượt pin là một quãng trạm gửi số liên tục, bắt đầu sau khoảng mất dữ liệu
> RUN_GAP_MIN phút (cùng quy ước station_run_gap_min của backend). Mỗi lượt báo sai số riêng; sai số chung gộp mọi
giờ của mọi lượt rồi lấy trung bình. Chỉ ghi "ĐẠT" khi lệch TB < LIMIT VÀ các cặp so sánh phủ ≥ MIN_DAYS ngày khác
nhau (tính theo ngày của giờ được dự báo, giờ địa phương). Cột run = giờ bắt đầu lượt pin (giờ địa phương);
để trống nếu lúc kiểm tra trạm không gửi số (dự báo mưa khi đó chỉ từ ensemble; nhiệt/ẩm từ số Open-Meteo, từ
18/12/2026). Nhiệt/ẩm lúc trạm không gửi số chỉ báo riêng, không tính vào cộng dồn (không phải dự báo từ trạm).
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import os
import sys
from pathlib import Path
from urllib.request import urlopen

API = "http://localhost:8000"
DEVICE = "station01"
LOG = Path(os.environ.get("GOOGLE_CHECK_LOG") or Path(__file__).resolve().parents[1] / "ml" / "data" / "google_check.csv")
COLS = ["checked_at", "valid_at", "target", "horizon", "system", "google", "run"]
TZ = dt.timezone(dt.timedelta(hours=7))
STALE_MIN = 30
LIMIT = 10.0
MIN_DAYS = 4
RUN_GAP_MIN = 10
NAMES = (("temp", "Nhiệt độ (%)"), ("hum", "Độ ẩm (%)"), ("rain_prob", "Mưa (điểm)"))


def error(row: dict) -> float:
    s, g = float(row["system"]), float(row["google"])
    return abs(s - g) if row["target"] == "rain_prob" else abs(s - g) / abs(g) * 100


def get(url: str):
    with urlopen(f"{API}{url}", timeout=30) as res:
        return json.load(res)


def runs_since(start: dt.datetime, now: dt.datetime) -> list[tuple[dt.datetime, dt.datetime]]:
    """Các lượt pin (bắt đầu, kết thúc) theo giờ địa phương, từ số đo theo phút của trạm."""
    q = f"/api/telemetry?device_id={DEVICE}&resolution=1m&limit=200000" \
        f"&from={start.astimezone(dt.timezone.utc):%Y-%m-%dT%H:%M:%SZ}&to={now.astimezone(dt.timezone.utc):%Y-%m-%dT%H:%M:%SZ}"
    ts = sorted(dt.datetime.fromisoformat(r["ts"].replace("Z", "+00:00")).astimezone(TZ) for r in get(q))
    out = []
    for t in ts:
        if out and (t - out[-1][1]).total_seconds() <= RUN_GAP_MIN * 60:
            out[-1][1] = t
        else:
            out.append([t, t])
    return [(a, b) for a, b in out]


def run_of(checked: str, runs) -> str:
    t = dt.datetime.fromisoformat(checked).replace(tzinfo=TZ)
    for a, b in runs:
        # số đo theo phút làm tròn xuống, nên nới 2 phút ở hai đầu
        if a - dt.timedelta(minutes=2) <= t <= b + dt.timedelta(minutes=2):
            return a.strftime("%Y-%m-%dT%H:%M")
    return ""


def report(rows: list[dict]) -> None:
    def line(label: str, pick: list[dict], verdict: bool) -> None:
        for t, name in NAMES:
            sel = [r for r in pick if r["target"] == t and r["google"] not in ("", None)]
            if not sel:
                print(f"  {name:14s} chưa có cặp so sánh")
                continue
            e = [error(r) for r in sel]
            m = sum(e) / len(e)
            days = len({r["valid_at"][:10] for r in sel})
            msg = f"  {name:14s} n={len(e):4d}  ngày={days}  lệch TB {m:6.2f}  lớn nhất {max(e):6.2f}"
            if verdict:
                msg += "  " + ("CHƯA ĐẠT" if m >= LIMIT else "ĐẠT" if days >= MIN_DAYS
                               else f"dưới {LIMIT:g}, chưa đủ {MIN_DAYS} ngày ({days}/{MIN_DAYS})")
            print(msg)

    keys = sorted({r.get("run") or "" for r in rows}, key=lambda k: (k == "", k))
    for k in keys:
        print(f"Lượt pin từ {k.replace('T', ' ')}:" if k else
              "Lúc trạm không gửi số (mưa từ ensemble; nhiệt/ẩm từ Open-Meteo, không tính vào cộng dồn):")
        line(k, [r for r in rows if (r.get("run") or "") == k], False)
    print(f"Cộng dồn mọi lượt (đạt khi lệch TB < {LIMIT:g} và đủ {MIN_DAYS} ngày khác nhau):")
    # nhiệt/ẩm lúc trạm không gửi số dự báo từ Open-Meteo (nhiệt ngoài trời), không phải từ trạm → không cộng dồn
    line("all", [r for r in rows if r.get("run") or r["target"] == "rain_prob"], True)


def assign(rows: list[dict], now: dt.datetime) -> None:
    """Gán lượt pin cho dòng mới và dòng chưa có lượt (run trống), từ số đo theo phút của trạm.

    Dòng trống được gán lại mỗi lần: lúc kiểm tra, số đo mới nhất có thể chưa tới (đồng hồ trạm chậm, như sau lần nối
    lại 01:39 ngày 18/12 đồng hồ lùi ~200 s) nên dòng bị coi nhầm là "trạm không gửi số"."""
    todo = [r for r in rows if r.get("run") in (None, "")]
    if todo:
        first = min(dt.datetime.fromisoformat(r["checked_at"]) for r in todo).replace(tzinfo=TZ)
        runs = runs_since(first - dt.timedelta(hours=72), now)
        for r in todo:
            r["run"] = run_of(r["checked_at"], runs)


def load() -> list[dict]:
    if not LOG.exists():
        return []
    with LOG.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def main(path: str | None) -> None:
    now = dt.datetime.now(TZ)
    rows = load()
    if path is None:
        assign(rows, now)  # chỉ trong bộ nhớ, không ghi file
        report(rows)
        return
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    google = {h["t"][:16]: h for h in data["hours"]}
    latest = get(f"/api/forecast/{DEVICE}")["latest"]

    stale = []
    for it in latest:
        t = it["target"]
        if t not in ("temp", "hum", "rain_prob"):
            continue
        age = (now - dt.datetime.fromisoformat(it["created_at"])).total_seconds() / 60
        if age > STALE_MIN:
            stale.append(t)
            continue
        valid = dt.datetime.fromisoformat(it["issued_for"]) + dt.timedelta(hours=it["horizon"])
        valid = valid.astimezone(TZ).strftime("%Y-%m-%dT%H:%M")
        g = google.get(valid, {}).get("temp" if t == "temp" else "pop") if t != "hum" else None
        value = it["value"] * 100 if t == "rain_prob" else it["value"]
        rows = [r for r in rows if not (r["valid_at"] == valid and r["target"] == t
                                        and r["horizon"] == str(it["horizon"]))]
        rows.append({"checked_at": now.strftime("%Y-%m-%dT%H:%M"), "valid_at": valid, "target": t,
                     "horizon": str(it["horizon"]), "system": round(value, 2), "google": "" if g is None else g,
                     "run": None})

    # độ ẩm: Google chỉ cho số của giờ hiện tại, nên điền vào các dự báo đã ghi trước đó cho giờ này
    cur = data["hours"][0]["t"][:16]
    for r in rows:
        if r["target"] == "hum" and not r["google"] and r["valid_at"] == cur and data.get("hum_now"):
            r["google"] = data["hum_now"]

    assign(rows, now)

    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(rows)

    if stale:
        print(f"CẢNH BÁO: dự báo cũ hơn {STALE_MIN} phút (trạm mất kết nối?), bỏ qua: {sorted(set(stale))}")
    report(rows)


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    arg = sys.argv[1] if len(sys.argv) > 1 else "--report"
    main(None if arg == "--report" else arg)
