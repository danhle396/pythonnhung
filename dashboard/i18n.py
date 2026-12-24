"""Dịch sang tiếng Anh lúc hiển thị những câu tiếng Việt đến từ backend, CSDL và nhật ký giám sát.

Dữ liệu gốc (tin cảnh báo đã lưu, check.txt, note.txt, google.json) giữ nguyên tiếng Việt; câu lạ thì hiện nguyên văn.
"""
from __future__ import annotations

import re

_DUR = [(r"khoảng (\d+) giờ (\d+) phút", r"about \1 h \2 min"), (r"khoảng (\d+) giờ", r"about \1 h"),
        (r"khoảng (\d+) phút", r"about \1 min"), (r"khoảng (\d+) giây", r"about \1 s")]

# Tình trạng cảm biến (backend/app/api/routes.py) và tin cảnh báo (backend/app/services/alert_service.py)
_API = _DUR + [
    (r"Trạm không gửi dữ liệu trong (\d+) phút", r"No data from the station for \1 min"),
    (r"\(lần cuối nhận số lúc ([^)]*)\)", r"(last reading at \1)"),
    (r"\(lần cuối ([^)]*)\)", r"(last seen \1)"),
    (r"Trạm mất kết nối từ", "Station offline since"),
    (r"Mất dữ liệu: không đọc được cảm biến \(kiểm tra dây, nguồn, địa chỉ I²C\)",
     "No data: sensor cannot be read (check wiring, power, I²C address)"),
    (r"Tín hiệu đứng yên ở mức thấp nhất ADC đo được \(≈ 142 mV\) ≥ 5 phút: không khí rất sạch hoặc AO chưa nối vào "
     r"GPIO32 — thử xả gas bật lửa \(không đánh lửa\) gần cảm biến",
     "Signal stuck at the lowest level the ADC can read (≈ 142 mV) for ≥ 5 min: very clean air, or AO is not wired to "
     "GPIO32 — release lighter gas (no flame) near the sensor to check"),
    (r"Cảm biến báo lỗi \(tín hiệu đứng yên, mất tín hiệu hoặc bão hoà\)",
     "Sensor fault (stuck, lost or saturated signal)"),
    (r"Chập chờn: (\d+)/(\d+) lần đọc lỗi trong (\d+) phút", r"Intermittent: \1/\2 failed readings in \3 min"),
    (r"Đang làm nóng — chưa đánh giá khí", "Warming up — gas not assessed yet"),
    (r"Hoạt động bình thường", "Working normally"),
    (r"Nhiệt độ, độ ẩm", "Temperature, humidity"), (r"Khí gas, khói", "Gas, smoke"), (r"^Áp suất$", "Pressure"),
    (r"^Ánh sáng$", "Light"), (r"^Mưa$", "Rain"),
    (r"Trạm đã mất kết nối", "The station has been offline for"),
    (r"quá (\d+) phút\. Nguyên nhân: hết pin hoặc rút nguồn", r"more than \1 min. Cause: battery empty or unplugged"),
    (r"\(Wi-Fi chập chờn chỉ mất vài chục giây\)", "(a Wi-Fi drop lasts only tens of seconds)"),
    (r"Lượt pin kết thúc lúc ([\d:]+); khi trạm chạy lại là lượt mới",
     r"The battery run ended at \1; a new run starts when the station is back"),
    (r"Lần cuối nhận số lúc", "Last reading at"),
    (r"Lý do: broker báo trạm mất kết nối \(hết pin, mất Wi-Fi hoặc rút nguồn\)",
     "Reason: the broker reported the station offline (battery empty, Wi-Fi lost or unplugged)"),
    (r"Lý do: không nhận được số đo quá (\d+) giây", r"Reason: no reading for more than \1 s"),
    (r"Sẽ báo lại khi trạm có kết nối", "You will be notified when it reconnects"),
    (r"Mất kết nối ngắn", "Short disconnection,"), (r"Mất kết nối lâu", "Long disconnection,"),
    (r"Nguyên nhân: Wi-Fi chập chờn \(dưới (\d+) phút\), lượt pin vẫn tiếp tục",
     r"Cause: unstable Wi-Fi (under \1 min); the battery run continues"),
    (r"Nguyên nhân chưa rõ: mất Wi-Fi lâu hoặc trạm khởi động lại \(1–(\d+) phút\); lượt pin vẫn tiếp tục",
     r"Cause unknown: long Wi-Fi loss or station restart (1–\1 min); the battery run continues"),
    (r"Nguyên nhân: hết pin hoặc rút nguồn \(quá (\d+) phút\); bắt đầu lượt pin mới",
     r"Cause: battery empty or unplugged (over \1 min); a new battery run starts"),
    (r"LWT: broker báo mất kết nối", "LWT: the broker reported a disconnection"),
    (r"Không nhận dữ liệu > (\d+) s", r"No data for > \1 s"),
    (r"Mất kết nối", "Offline for"), (r"\(từ ", "(since "),
    (r"Cloud xác nhận/leo thang theo ngữ cảnh dài hạn", "Confirmed/escalated by the cloud from long-term context"),
    (r"Trạm VKU", "VKU Station"), (r"470 Trần Đại Nghĩa, Ngũ Hành Sơn, Đà Nẵng", "470 Tran Dai Nghia, Ngu Hanh Son, Da Nang"),
    # lỗi HTTP
    (r"Sai tài khoản hoặc mật khẩu", "Wrong username or password"), (r"Không có thiết bị", "Device not found"),
    (r"Không có cảnh báo", "Alert not found"), (r"cần th1 < th2 < th3", "th1 < th2 < th3 is required"),
    (r"Chưa cấu hình Telegram \(TELEGRAM_TOKEN, TELEGRAM_CHAT_ID trong \.env\)",
     "Telegram is not configured (TELEGRAM_TOKEN, TELEGRAM_CHAT_ID in .env)"),
    (r"Telegram không nhận tin, xem log backend", "Telegram did not accept the message, see the backend log"),
    (r"Không lấy được Open-Meteo Ensemble để chụp đặc trưng", "Could not fetch the Open-Meteo ensemble"),
]

# check.txt do tools/google_check.py in; giữ thẳng cột
_CHECK = [
    (r"Lượt pin từ", "Battery run from"),
    (r"Lúc trạm không gửi số \(mưa từ ensemble; nhiệt/ẩm từ Open-Meteo, không tính vào cộng dồn\)",
     "While the station was offline (rain from the ensemble; temperature/humidity from Open-Meteo, not accumulated)"),
    (r"Lúc trạm không gửi số \(mưa chỉ từ ensemble\)", "While the station was offline (rain from the ensemble only)"),
    (r"Cộng dồn mọi lượt \(đạt khi lệch TB < (\S+) và đủ (\d+) ngày khác nhau\)",
     r"Accumulated over all runs (met when mean dev. < \1 over at least \2 different days)"),
    (r"Cộng dồn mọi lượt", "Accumulated over all runs"),
    (r"Nhiệt độ \(%\)  ", "Temperature (%)"), (r"Độ ẩm \(%\)     ", "Humidity (%)   "), (r"Mưa \(điểm\)    ", "Rain (points)  "),
    (r"chưa có cặp so sánh", "no pairs to compare yet"), (r"ngày=", "days="), (r"lệch TB", "mean dev."),
    (r"lớn nhất", "max"), (r"CHƯA ĐẠT", "NOT MET"), (r"ĐẠT", "MET"),
    (r"dưới (\d+), chưa đủ (\d+) ngày", r"below \1, fewer than \2 days"), (r"dưới 10", "below 10"),
    (r"CẢNH BÁO: dự báo cũ hơn (\d+) phút \(trạm mất kết nối\?\), bỏ qua",
     r"WARNING: forecast older than \1 min (station offline?), skipped"),
]

_GOOGLE = [(r"hiển thị", "showing"), (r"theo giờ", "hourly"), (r"ẩm", "humidity"), (r"mưa", "rain"),
           (r"Nhiều mây", "Cloudy"), (r"Mây rải rác", "Scattered clouds"), (r"Có mây", "Partly cloudy"),
           (r"Thứ Hai", "Monday"), (r"Thứ Ba", "Tuesday"), (r"Thứ Tư", "Wednesday"), (r"Thứ Năm", "Thursday"),
           (r"Thứ Sáu", "Friday"), (r"Thứ Bảy", "Saturday"), (r"Chủ Nhật", "Sunday")]

# Ghi chú viết tay của từng lượt giám sát, tra theo tên thư mục
_NOTES = {
    "2026-12-17_1528": "15:29 17/12/2026: No new rain figures entered: the next 10 hours (15:00 17/12 – 00:00 18/12) had "
                       "already been entered in this battery run (at 12:17, 12:29–12:30 and 13:53 local time); Google's "
                       "figures at 15:28 matched them. Screenshot 05 shows the existing table.",
    "2026-12-17_1828": "18:28 17/12/2026: Station battery empty: status offline, last reading 2026-12-17 15:46:26 (local "
                       "time), 2 h 42 min old at check time 18:28. Backend and Mosquitto still running. The "
                       "aiot-google-check schedule was paused; Google was not checked in this round.",
    "2026-12-18_0328": "03:32 18/12/2026: Entered Google rain for 03:00–12:00 18/12. Input mistake: the 2nd submission "
                       "(id 77, 20:30:43 UTC) recorded 07:00 = 10% by mistake (Google showed 20%; the correct row is id "
                       "76). Not deleted because there is no delete API; left for the user to decide.",
    "2026-12-18_0628": "06:28 18/12/2026: Station battery empty by our rule: status offline and last reading "
                       "2026-12-17T21:59:13Z (04:59:13 on 18/12 local time), more than 60 min old at check time 23:28 UTC "
                       "(06:28 local). Backend and Mosquitto still running. The aiot-google-check schedule was paused; "
                       "Google was not checked in this round.",
    "2026-12-18_2128": "21:28 18/12/2026: Station battery empty: status offline, latest reading 2026-12-18T12:27:52Z "
                       "(19:27:52 local time), more than 60 min old (~2 h). Backend and Mosquitto running. The "
                       "aiot-google-check schedule was stopped.",
}

# docs/report/results_forecast.md
_REPORT = [
    (r"Kết quả dự báo thời tiết \(tập test 2026\)", "Weather forecast results (2026 test set)"),
    (r"Dữ liệu: Open-Meteo theo giờ tại VKU \+ dự báo Open-Meteo phát hành trước ≥ 1 ngày",
     "Data: hourly Open-Meteo at VKU + Open-Meteo forecasts issued ≥ 1 day ahead"),
    (r"Thư viện:", "Libraries:"), (r"Độ đo — scikit-learn", "Metrics — scikit-learn"),
    (r"Hồi quy — MAE", "Regression — MAE"), (r"Mô hình", "Model"),
    (r"Dự báo mưa — F1 / ROC-AUC / Brier \(ngưỡng chọn trên val\)",
     "Rain forecast — F1 / ROC-AUC / Brier (threshold chosen on val)"),
    (r"Thời gian huấn luyện GBDT \(giây\) / số cây", "GBDT training time (seconds) / number of trees"),
    (r"suy luận", "inference"), (r"/mẫu", "/sample"), (r"(\d+) cây", r"\1 trees"),
    (r"Mức quan trọng feature", "Feature importance"), (r"Gain \(chuẩn hoá\)", "Gain (normalised)"),
]


def _sub(rules, text: str) -> str:
    for pat, rep in rules:
        text = re.sub(pat, rep, text, flags=re.M)
    return text


def api(text) -> str:
    return "" if text is None else _sub(_API, str(text))


def check(text: str) -> str:
    return _sub(_CHECK, text)


def google(text: str) -> str:
    return _sub(_GOOGLE, text)


def report(text: str) -> str:
    return _sub(_REPORT, text)


def note(run: str, text: str) -> str:
    return _NOTES.get(run, text.strip())
