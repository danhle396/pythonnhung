# Trạm AIoT giám sát môi trường — VKU Đà Nẵng

**Trạm AIoT giám sát môi trường, dự báo thời tiết ngắn hạn và cảnh báo khí dễ cháy, khói theo mức nguy hiểm với AI lai Edge–Cloud trên ESP32 và MQTT.**

*An AIoT Station for Environment Monitoring, Short-Term Weather Forecasts, and Warnings of Flammable Gas and Smoke by Danger Level, Using Edge–Cloud AI on ESP32 and MQTT.*

Sinh viên thực hiện: Lê Thành Danh (23CE010), Nguyễn Bá Thiện (23CE076).

ESP32 đọc DHT22, BMP280 (đã cháy, bỏ qua), BH1750, YL-83, MQ-2 → cảnh báo khí/khói 4 cấp **ngay tại edge** (theo luật: ngưỡng ppm,
độ dốc, nhiệt độ tăng + hysteresis/debounce; chạy cả khi mất mạng) → MQTT → backend Python dự báo thời tiết 1h/3h/6h (số đo trạm + dự báo Open-Meteo phát hành trước ≥ 1 ngày; trạm im thì dùng số Open-Meteo),
xác nhận và leo thang cảnh báo, gửi Telegram (cảnh báo khí, mất/có lại kết nối, tóm tắt thời tiết 3 giờ/lần) và Email
→ dashboard realtime. **Toàn bộ mã nguồn là Python** (firmware ESP32 viết bằng MicroPython); học máy chỉ dùng cho
dự báo thời tiết, bằng thư viện chuẩn: **LightGBM** (GBDT dự báo), **scikit-learn** (Ridge, Logistic, hiệu chỉnh isotonic),
**statsmodels** (Holt-Winters), **PyTorch** (GRU, chỉ để so sánh). Cảnh báo khí không dùng mô hình AI.

> ⚠ Nguyên mẫu học thuật — không thay thế thiết bị báo cháy/báo gas đã được chứng nhận.

```
firmware/   ESP32 + MicroPython: cảm biến, luật cảnh báo khí 4 cấp, MQTT client tự viết, đệm offline, màn TFT ST7735
ml/         pipeline huấn luyện/suy luận dự báo thời tiết (scikit-learn, LightGBM, statsmodels, PyTorch)
backend/    FastAPI + SQLAlchemy + MQTT ingest + alert/forecast service + Telegram
dashboard/  Streamlit (7 trang, có trang Bằng chứng giám sát so với Google; giao diện `theme.py` + `.streamlit/config.toml`) + smoke test · grafana/  dashboard Grafana provision sẵn (tuỳ chọn)
broker/     cấu hình Mosquitto (auth + ACL theo thiết bị, TLS tuỳ chọn)
tools/      label_logger.py (ghi nhãn thí nghiệm khí để đánh giá luật), load_test.py, render_drawio.py (draw.io → PNG), md_to_docx.py,
            google_check.py (sai số so với Google theo lượt pin, cộng dồn), evidence.py (lưu ảnh + số mỗi lượt kiểm tra)
docs/       kiến trúc, MQTT, sơ đồ, kết quả thực nghiệm, slide + kết quả thực nghiệm (docs/report/)
```

## Cài đặt từ đầu (≤ 10 bước)

**Cách 1 — Docker (khuyến nghị):**
1. `git clone https://github.com/danhle396/pythonnhung.git && cd pythonnhung`
2. (Tuỳ chọn) tạo `.env` ở thư mục gốc để đổi mặc định: `JWT_SECRET`, `ADMIN_PASS`, `MQTT_PASS`, `MQTT_DEVICE_PASS`, `TELEGRAM_TOKEN`, `TELEGRAM_CHAT_ID`
   (danh sách đầy đủ và giá trị mặc định: `backend/app/core/config.py`, `docker-compose.yml`).
3. `docker compose up -d --build` → API `http://localhost:8000/docs`, dashboard `http://localhost:8501`,
   bản cho link công khai (tự đăng nhập admin như 8501) `http://127.0.0.1:8502` — chia sẻ ra ngoài bằng
   `cloudflared tunnel --url http://127.0.0.1:8502` (link đổi mỗi lần chạy lại cloudflared)
   (Grafana: `docker compose --profile monitoring up -d` → `http://localhost:3000`, admin/admin).
   Trùng cổng với dịch vụ có sẵn trên máy (vd. Mosquitto Windows ở 1883): đặt `MQTT_HOST_PORT=11883` (tương tự
   `API_HOST_PORT`, `DASHBOARD_HOST_PORT`, `DB_HOST_PORT`, `GRAFANA_HOST_PORT`) trong `.env`.
4. Nạp firmware MicroPython (chi tiết: `firmware/README.md`): `pip install -r firmware/requirements.txt`; nạp MicroPython
   ESP32_GENERIC bằng `python -m esptool`; tạo `firmware/src/credentials.py` (Wi-Fi,
   IP broker, mật khẩu thiết bị — xem `firmware/README.md`) → `python firmware/deploy.py --port COM5` → `python -m mpremote connect COM5 repl`.
5. Sau 24–48 h burn-in MQ-2 trong không khí sạch: dashboard → Thiết bị → **Hiệu chuẩn R0**.

**Cách 2 — chạy trực tiếp (dev, SQLite):**
1. `python -m venv .venv` và kích hoạt; `pip install -r backend/requirements.txt -r dashboard/requirements.txt && pip install -e ml`
2. Chạy Mosquitto với `broker/mosquitto/mosquitto.conf` (tạo passwd: `python broker/mosquitto/make_passwd.py`; sửa 2 dòng
   `password_file`/`acl_file` trỏ tới file passwd và `acl` trên máy, `persistence_location` tới thư mục có quyền ghi).
3. `cd backend && uvicorn app.main:app --port 8000`
4. `streamlit run dashboard/app.py`
5. Cấp nguồn trạm ESP32 (dữ liệu chỉ lấy từ cảm biến thật)

Windows: đặt `PYTHONUTF8=1` để log tiếng Việt hiển thị đúng.

## Huấn luyện lại mô hình
```bash
pip install -r ml/requirements.txt   # scikit-learn, LightGBM, statsmodels (+ torch CPU nếu cần GRU)
cd ml
python -m aiot_ml.fetch_open_meteo --start 2024-03-01 --end 2026-12-31         # số liệu giờ tại VKU
python -m aiot_ml.fetch_open_meteo --start 2024-03-01 --end 2026-12-31 --nwp   # dự báo phát hành trước ≥ 1 ngày (Previous Runs)
python -m aiot_ml.train_forecast      # baseline + Open-Meteo Δ + Holt-Winters + Ridge + GBDT (LightGBM) + GRU (PyTorch) → models/, docs/report/
```
Model mới chỉ được thăng cấp trong `ml/models/registry.json` khi tốt hơn model đang dùng trên tập test
(`--force-promote` để thay bắt buộc, ví dụ khi đổi định dạng file model).

## Kiểm thử
```bash
cd ml && pytest -q                    # 29 test: feature, luật edge ≡ firmware, Holt-Winters ≡ statsmodels, ensemble mưa
cd backend && pytest -q tests         # 50 test API, ingest, cảnh báo, forecast (mưa ensemble, học theo số Google, Open-Meteo, BMP280 cháy), Telegram, integration với Mosquitto thật
pytest -q firmware/tests              # 39 test firmware MicroPython chạy trên PC (logic, driver, toàn luồng, mpy-cross)
pytest -q dashboard/tests             # 21 test: 7 trang (kể cả không còn chữ tiếng Việt) dashboard + ack + gửi cấu hình + khung mưa so với Google + trang Bằng chứng + nhãn tin kết nối (API giả)
python tools/load_test.py --devices 50 --duration 60 --api http://localhost:8000
```

## Kết quả chính
| Hạng mục                                    | KPI      | Kết quả                                                       |
| ------------------------------------------- | -------- | ------------------------------------------------------------- |
| MAE nhiệt độ 1h (GBDT, test 2026)           | < 1.0 °C | **0.36 °C**                                                   |
| MAE độ ẩm 1h                                | < 5 %RH  | **2.19 %RH**                                                  |
| F1 mưa 3h tới                               | > 0.75   | **0.845**                                                     |
| Xác suất mưa lệch Google (cùng giờ)         | ≤ 10 điểm % | 62 giờ nhập tay: lệch TB **8.84**, 64.5 % số giờ ≤ 10 (Open-Meteo Ensemble hiệu chỉnh theo Google) |
| Sai số so với Google, cộng dồn lượt pin     | < 10 %, ≥ 4 ngày | nhiệt **11.3 % (chưa đạt**, DHT22 trong vỏ nóng hơn ngoài trời), ẩm 4.9 %, mưa 9.6 điểm — mới 2/4 ngày |
| Mất gói MQTT (50 thiết bị × 1 msg/s, QoS 1) | < 1 %    | **0 %**                                                       |
| Độ trễ cảm biến → gửi thông báo             | < 5 s    | ⚙ chờ đo trên trạm thật                                       |
| Mất gói, Docker + TimescaleDB (50 thiết bị) | < 1 %    | **0 %**, P95 broker 3.4 ms, CPU backend ≈ 10 %                |
| Firmware ESP32 (MicroPython, có OTA)        | —        | ⚙ đo RAM/thời gian trên board bằng `firmware/bench_device.py` |

Chi tiết: `docs/report/results_*.md`. Dự án **chỉ dùng số liệu đo thật**. Cảnh báo khí
chỉ dùng luật 4 cấp (`firmware/src/edge_gas.py`, `alert.py`), không dùng mô hình AI; đánh giá luật bằng thí nghiệm khí có
nhãn ghi bởi `tools/label_logger.py`.

## Tài liệu
- Kế hoạch: `task.md` · Tiến độ: `PROGRESS.md`
- MQTT: `docs/architecture/mqtt.md` · Sơ đồ tuần tự: `docs/architecture/sequences.md`
- Sơ đồ (draw.io, 3 trang: sơ đồ khối · CSDL · luồng cảnh báo): `docs/architecture/system_block_diagram.drawio` ·
  giải thích: `docs/architecture/diagrams.md`
- Toàn dự án theo mô hình Input – Xử lý – Output: `docs/architecture/ipo.md` · Firmware: `firmware/README.md`
- **Slide**: `docs/report/VKU_SLIDE_Newbie_v4.pptx` (bản mới nhất 2026-12-23; `_v3` 2026-12-17, `_v2` bản 2026-12-16, `VKU_SLIDE_Newbie.pptx` bản 2026-11-27)
- Bằng chứng giám sát so với Google: `docs/evidence/google_check/` (ảnh + số mỗi lượt, mục lục `INDEX.md`), trang **Bằng chứng** trên dashboard

### Sinh lại sơ đồ
Mọi sơ đồ là file draw.io, ảnh PNG nằm cạnh file `.drawio` (slide 4–6 dùng các ảnh này).
```bash
python tools/render_drawio.py docs/architecture/system_block_diagram.drawio   # → system_block_diagram-1/2/3.png
python tools/render_drawio.py docs/hardware/wiring.drawio                     # → wiring-1/2.png
```
