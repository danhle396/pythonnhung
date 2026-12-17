"""Lưu bằng chứng cho mỗi lượt giám sát dự báo so với Google (ảnh chụp + toàn bộ số liệu).

Mỗi lượt một thư mục docs/evidence/google_check/<YYYY-MM-DD_HHMM>/ gồm:
  01_google_*.png, 02_dashboard_*.png ...  ảnh chụp màn hình (Claude in Chrome, save_to_disk) chép vào
  google.json         số đọc từ widget Google Thời tiết
  check.txt           kết quả in của tools/google_check.py (sai số từng giờ, theo lượt pin, cộng dồn)
  station.json        trạng thái trạm, số đo mới nhất, dự báo mới nhất, số mưa Google đã nhập (lấy từ API)
và một dòng trong docs/evidence/google_check/INDEX.md.

Cách dùng (chạy từ thư mục dự án):
  python tools/evidence.py new                      -> tạo thư mục lượt mới, in đường dẫn
  python tools/evidence.py add <dir> <ảnh> <tên>    -> chép ảnh vào thư mục lượt (tên không cần đuôi)
  python tools/evidence.py check <dir> <file.json>  -> chạy google_check.py, lưu check.txt, station.json, INDEX.md
  python tools/evidence.py note <dir> <ghi chú>     -> lượt không kiểm tra được (vd. Docker tắt): lưu lý do + ảnh nếu có
"""
import datetime as dt
import json
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "docs" / "evidence" / "google_check"
INDEX = BASE / "INDEX.md"
API = "http://localhost:8000"
TZ = dt.timezone(dt.timedelta(hours=7))


def _get(path):
    try:
        with urllib.request.urlopen(API + path, timeout=15) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception as e:  # backend tắt vẫn phải lưu được bằng chứng
        return {"error": str(e)}


def _index_line(d: Path, text: str):
    if not INDEX.exists():
        INDEX.write_text("# Bằng chứng giám sát dự báo so với Google Thời tiết\n\n"
                         "Mỗi dòng là một lượt kiểm tra; bấm vào tên thư mục để xem ảnh chụp và số liệu.\n\n"
                         "| Lượt | Trạm | Kết quả |\n|---|---|---|\n", encoding="utf-8")
    with INDEX.open("a", encoding="utf-8") as f:
        f.write(f"| [{d.name}]({d.name}/) | {text} |\n")


def new():
    d = BASE / dt.datetime.now(TZ).strftime("%Y-%m-%d_%H%M")
    d.mkdir(parents=True, exist_ok=True)
    print(d)


def add(d, src, name):
    d, src = Path(d), Path(src)
    dst = d / (name if Path(name).suffix else name + (src.suffix or ".png"))
    shutil.copy2(src, dst)
    print(dst)


def _station_state():
    dev = _get("/api/devices")
    st = next((x for x in dev if isinstance(x, dict) and x.get("id") == "station01"), {}) if isinstance(dev, list) else {}
    seen = st.get("last_seen")
    if seen:  # giờ Việt Nam cho dễ đọc
        seen = dt.datetime.fromisoformat(seen).astimezone(TZ).strftime("%H:%M:%S %d/%m")
    return dev, (st.get("status") or "không rõ"), seen


def check(d, js):
    d = Path(d)
    shutil.copy2(js, d / "google.json")
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "google_check.py"), str(d / "google.json")],
                       cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                       env={**__import__("os").environ, "PYTHONIOENCODING": "utf-8"})
    out = r.stdout + (("\n[stderr]\n" + r.stderr) if r.stderr.strip() else "")
    (d / "check.txt").write_text(out, encoding="utf-8")
    dev, status, seen = _station_state()
    data = {"saved_at": dt.datetime.now(TZ).isoformat(timespec="seconds"), "devices": dev,
            "telemetry_latest": _get("/api/telemetry/latest"), "forecast": _get("/api/forecast/station01?history_h=1"),
            "google_rain_entered": _get("/api/rain/google?limit=60")}
    (d / "station.json").write_text(json.dumps(data, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    cum = [ln.strip() for ln in out.splitlines() if "ngày=" in ln][-3:]  # 3 dòng cộng dồn cuối
    summary = "<br>".join(" ".join(c.split()) for c in cum) or "xem check.txt"
    _index_line(d, f"{status} (lần cuối {seen or '—'}) | {summary}")
    print(out)
    print("Đã lưu:", d)


def note(d, text):
    d = Path(d)
    dev, status, seen = _station_state()
    (d / "note.txt").write_text(f"{dt.datetime.now(TZ):%H:%M %d/%m/%Y}: {text}\n", encoding="utf-8")
    (d / "station.json").write_text(json.dumps({"devices": dev}, ensure_ascii=False, indent=1, default=str),
                                    encoding="utf-8")
    _index_line(d, f"{status} | KHÔNG KIỂM TRA ĐƯỢC: {text}")
    print("Đã lưu:", d)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    a = sys.argv[1:]
    {"new": lambda: new(), "add": lambda: add(*a[1:4]), "check": lambda: check(a[1], a[2]),
     "note": lambda: note(a[1], " ".join(a[2:]))}[a[0]]()
