# Trạm AIoT VKU – Task List
## Giám sát môi trường, dự báo thời tiết ngắn hạn và cảnh báo khí dễ cháy/khói theo mức nguy hiểm — AI lai Edge–Cloud trên ESP32 + MQTT, 100 % Python
### Target: Nguyên mẫu trạm chạy thật tại VKU (Đà Nẵng) + báo cáo, slide, video demo bảo vệ đồ án môn *Python cho hệ thống nhúng*

**Platform:** ESP32 DevKit V1 (MicroPython) + Docker Compose (Mosquitto, TimescaleDB, FastAPI, Streamlit) | **Tool:** Python 3.12, scikit-learn, LightGBM, statsmodels, PyTorch, mpremote
**Goal:** Trạm đo 5 loại cảm biến, cảnh báo khí 4 cấp ngay tại edge (< 1 s, chạy cả khi mất mạng), dự báo T/H 1/3/6 h (MAE T 1h < 1 °C, H 1h < 5 %RH) và xác suất mưa lệch Google ≤ 10 điểm %.

> **Đề tài:** Trạm AIoT giám sát môi trường, dự báo thời tiết ngắn hạn và cảnh báo khí dễ cháy, khói theo mức nguy hiểm với AI lai Edge–Cloud trên ESP32 và MQTT.
> **Tên tiếng Anh:** An AIoT Station for Environment Monitoring, Short-Term Weather Forecasts, and Warnings of Flammable Gas and Smoke by Danger Level, Using Edge–Cloud AI on ESP32 and MQTT.
> **Sinh viên thực hiện:** Lê Thành Danh (23CE010), Nguyễn Bá Thiện (23CE076).

> **TRẠNG THÁI (2026-12-24): Phase 1 (phần mềm + ML) ✅ | 1.7 Mưa miễn phí ⚠️ 51 giờ Google khác nhau, 4 ngày: đủ điều kiện học lại, chưa bấm | 2.2 Phần cứng ✅ trạm chạy ngoài trời bằng sạc dự phòng | 2.5–2.6 Đo đạc hiện trường ⚠️ giám sát so với Google đang chạy, thí nghiệm khí ❌**
> - **Dự báo nhiệt/ẩm (huấn luyện lại 2026-12-17, người dùng duyệt):** đầu vào = số đo trạm (DHT22, lượt chạy liên tục hiện tại) + **dự báo Open-Meteo phát hành trước ≥ 1 ngày** (Previous Runs `*_previous_day1`: thay đổi nhiệt/ẩm, mây, mưa 1/3/6 h); **bỏ áp suất** (BMP280 đã cháy). Tập test 2026: MAE T 1h **0,358 °C** (target < 1,0) | MAE H 1h **2,186 %RH** (target < 5) | F1 mưa 3h **0,845** (target > 0,75). Không dùng Historical Forecast API (rò rỉ tương lai: thử ra MAE 0,05)
> - **Giám sát so với Google (luật ở `CLAUDE.md`)**: lịch `aiot-google-check` 3 giờ/lần, đánh giá theo **lượt pin** (mất số > 10 phút = lượt mới), sai số **cộng dồn**, chỉ "đạt" khi < 10 **và** ≥ **4 ngày**. Cộng dồn tới 13:52 17/12: nhiệt **11,34 % (chưa đạt** — DHT22 trong vỏ nóng hơn ngoài trời vài độ, người dùng chấp nhận, ghi đúng số), ẩm 4,87 % (1/4 ngày), mưa 9,56 điểm (2/4 ngày). Mỗi lượt lưu ảnh + số vào `docs/evidence/google_check/` (`tools/evidence.py`) (trang Bằng chứng trên dashboard đã bỏ 24/12)
> - Mưa hiển thị: Open-Meteo Ensemble hiệu chỉnh theo Google + YL-83; số Google đã nhập **102 lượt**, lệch TB **9,64 điểm**, **67,6 %** lệch ≤ 10; tính mỗi giờ một lần (51 giờ) là **10,93 điểm**
> - **Telegram** ✅ bot `@vku_aiot_station_bot` (token chỉ trong `.env`): cảnh báo khí cấp 2–3, **báo mất / có lại kết nối** (luật, ghi thời gian mất bằng giây/phút; có lại < 1 phút = Wi-Fi chập chờn, 1–10 phút = chưa rõ nguyên nhân, quá 10 phút thêm tin "🪫 mất kết nối lâu: hết pin hoặc rút nguồn"), tóm tắt thời tiết **3 giờ/lần** (số đo hiện tại + dự báo theo giờ đồng hồ), nút "📨 Gửi thời tiết qua Telegram" trên trang Thiết bị
> - **Link công khai cho thầy** (QR): `https://flood-messaging-style-scotland.trycloudflare.com/` → container `guest` (cùng code dashboard, tự đăng nhập admin giống localhost từ 2026-12-17 — ai có link cũng điều khiển được trạm). Mỗi lần sửa phải build lại `dashboard guest` và mở link kiểm tra. Quick tunnel: khởi động lại `cloudflared` là đổi tên miền, QR cũ chết
> - Test 24/12: **136 pass** (ml 29 · backend 50 · firmware 39 · dashboard 18) | Docker: backend + dashboard + guest build lại 2026-12-17, healthy
> - Phần cứng: **BMP280 đã cháy** (bỏ qua lỗi, áp suất không còn là đầu vào); BH1750 không có số; DHT22, YL-83, MQ-2 chạy. Firmware **2.1.3** (nạp qua USB COM5 24/12 15:48; MQ-2 bão hoà vẫn giữ còi) — đồng bộ NTP mỗi lần khởi động và mỗi giờ, `TELEMETRY_PERIOD_MS = 5000`, tự kết nối lại MQTT sau 22,5 s không nghe broker (lần 14:07 17/12: Wi-Fi nghẽn ~22 s, mất 4 mẫu QoS 0, trạm không reset)
> - **Mạng và board (2026-12-23):** trạm dùng Wi-Fi hotspot `test99` của laptop (broker 192.168.137.1); `credentials.py` quét lúc khởi động, không thấy hotspot thì lùi về Wi-Fi nhà (192.168.2.125). Đã đổi sang **board ESP32 mới** (USB tốt, COM5, MAC 5c:01:3b:9c:f7:30) nạp fw 2.1.2 qua USB; board cũ hỏng cổng USB nên chỉ nạp được qua OTA. Trạm không gửi số vẫn dự báo nhiệt/ẩm từ Open-Meteo (nguồn `open-meteo`, không tính vào cộng dồn Google). ⚠️ DHT22 trên board mới đã có số; MQ-2 chưa hiệu chuẩn (cả 2 board). ⚠️ **Link công khai đã đổi sang tên miền mới 23/12 18:45 — cần in QR mới.
> - Edge: **luật 4 cấp** ✅ (không mô hình AI cho khí) | ⚠️ chưa có thí nghiệm khí có nhãn → chưa có bảng Recall / báo động giả / độ trễ
> - Sơ đồ khối (drawio trang 1) khớp code 2026-12-23: BMP280 đã cháy, đầu vào dự báo = số đo trạm + Open-Meteo Previous Runs, Telegram (khí, kết nối, tóm tắt 3 giờ), trang Bằng chứng → ảnh mới ở slide 4 (`VKU_SLIDE_Newbie_v3.pptx`)
> - Tài liệu nộp: slide `VKU_SLIDE_Newbie_v4.pptx` (bản mới nhất 23/12; v1, v2, v3 giữ nguyên); báo cáo `bao_cao.md/.docx` **đã xoá** (người dùng, 2026-11-27)
> - **Bản tiếng Anh (24/12):** `BAOCAO_AIoT_Python_DoAn_EN.docx` (37 trang), `VKU_SLIDE_AIoT_Python_DoAn_EN.pptx` (39 slide); PDF nguồn công thức trong `docs/`; lưu đồ `docs/architecture/flowcharts_en.drawio`
> - **Bản tiếng Việt (24/12, cùng nội dung bản tiếng Anh):** `BAOCAO_AIoT_Python_DoAn.docx` (35 trang), `VKU_SLIDE_AIoT_Python_DoAn.pptx` (39 slide); lưu đồ `docs/architecture/flowcharts.drawio`
> - **Bước tiếp theo NGAY:** để lịch giám sát chạy thêm ≥ 2 ngày (đủ 4 ngày); ngày thứ 3 trở đi bấm **Học lại hiệu chỉnh** mưa; làm thí nghiệm khí có nhãn (độ trễ, Recall, báo động giả)

**Cách cập nhật file này (sau MỖI lần thay đổi):** (1) sửa khối **TRẠNG THÁI** ở trên — ngày, số liệu, số test, cảnh báo, bước
tiếp theo; (2) đánh dấu `[x]` / sửa mô tả mục liên quan cho khớp code; (3) ghi một đợt mới trong `PROGRESS.md` (nhật ký + CÒN LẠI);
(4) rà bảng đồng bộ ở Nguyên tắc 3; (5) khi người dùng nói **"đồng bộ dự án"** → làm **toàn bộ** checklist
"ĐỒNG BỘ DỰ ÁN" ở Nguyên tắc 3, gồm cả vẽ lại draw.io và sửa slide. Ký hiệu: `[x]` đã làm và đã kiểm chứng (test/chạy thật) · `[ ]` chưa làm · ⚙ cần phần
cứng/người làm · ~~gạch ngang~~ đã bỏ khỏi đề tài (có lý do) · ✅ xong · ⚠️ một phần/có vấn đề · ❌ chưa bắt đầu.

**Mục tiêu chức năng:**
1. Thu thập liên tục: nhiệt độ, độ ẩm (DHT22), áp suất và nhiệt độ phụ (BMP280 — **đã cháy 2026-12-17**, bỏ qua), cường độ ánh sáng (BH1750), mưa (YL-83), khí dễ cháy/khói (MQ-2).
2. Truyền dữ liệu thời gian thực qua **MQTT** lên server.
3. **Dự báo thời tiết ngắn hạn** (1h / 3h / 6h): nhiệt độ, độ ẩm, xác suất mưa. Áp suất chỉ là feature đầu vào, **không dự báo** (đã bỏ target `pres` và nowcast Zambretti ngày 2026-11-13). Xác suất mưa: xem 1.7.
4. **Cảnh báo đa cấp** khí dễ cháy/khói: 4 cấp (Bình thường → Chú ý → Cảnh báo → Nguy hiểm).
5. **AI lai Edge–Cloud:** Edge (ESP32) cảnh báo khí ngay tại chỗ **bằng luật 4 cấp** (không dùng mô hình AI), phát hiện lỗi cảm biến, vẫn hoạt động khi mất mạng. Cloud (Python) dự báo thời tiết bằng học máy, xác nhận/leo thang cảnh báo (xu hướng ppm 10 phút), đẩy cấu hình/ngưỡng xuống thiết bị.
6. Dashboard web (Streamlit) theo dõi realtime, lịch sử, dự báo và cảnh báo; thông báo qua Telegram/Email.

**Đối tượng xử lý:**
- **Type 1** (đo tại trạm, xử lý ở edge ESP32): DHT22 (T, RH), BMP280 (P, T phụ), BH1750 (lux), YL-83 (mức mưa 0–3), MQ-2 (Rs/R0, ppm)
- **Type 2** (nguồn ngoài, xử lý ở cloud): Open-Meteo Archive + Previous Runs 03/2024–2026 (huấn luyện; Previous Runs còn là đầu vào dự báo lúc chạy), Open-Meteo Ensemble ECMWF + GFS + ICON (xác suất mưa), số Google nhập tay (hiệu chỉnh mưa)

**Pipeline:**
```
Cảm biến → Lọc median/EWMA → ppm, độ dốc ppm, nhiệt tăng → Luật 4 cấp (hysteresis, debounce)
                                → max(luật, lệnh escalate từ cloud) → Còi/LED/TFT + MQTT alert
MQTT telemetry → Ingest (Pydantic) → TimescaleDB → API/WS → Dashboard, Telegram/Email
Số đo trạm (lượt chạy) → 56 feature → LightGBM (T, H 1/3/6 h) ──────────┐
Open-Meteo Ensemble → tỉ lệ phương án ≥ θ mm → hiệu chỉnh theo Google ─┐  │→ forecasts + MQTT forecast → TFT/dashboard
                                         YL-83 đang mưa → + ≤ 10 điểm ─┴──┘
```

---

## 0. NGUYÊN TẮC BẮT BUỘC

> **NGUYÊN TẮC 1 — CHỈ DÙNG PYTHON.** Đề tài thuộc môn *Python cho hệ thống nhúng*: **mọi mã nguồn của dự án
> phải viết bằng Python**.
> - Firmware ESP32 viết bằng **MicroPython** (`firmware/src/*.py`), nạp bằng `mpremote` (hoặc Thonny). **Không** dùng
>   C/C++, Arduino, PlatformIO, ESP-IDF.
> - Backend, ML, dashboard, công cụ (vẽ sơ đồ, tạo mật khẩu/chứng chỉ broker, kiểm thử tải) đều là Python.
>   **Không** viết script JavaScript/Node.js, shell, PowerShell trong repo.
> - Kiểm thử firmware bằng **pytest** trên PC (logic thuần Python chạy được cả CPython lẫn MicroPython).
> - Ngoại lệ duy nhất là file cấu hình không phải mã chương trình: `docker-compose.yml`, `Dockerfile`, `mosquitto.conf`,
>   `acl`, `.env`, JSON/YAML provisioning của Grafana.

> **NGUYÊN TẮC 2 — CHỈ DÙNG SỐ LIỆU ĐO THẬT.** Không dùng dữ liệu mô phỏng/giả lập cho huấn luyện, kết quả, hình,
> demo. Dữ liệu thời tiết lịch sử lấy từ Open-Meteo (số liệu tái phân tích thật). Cảnh báo khí dùng luật 4 cấp
> (không có mô hình AI); thí nghiệm khí chỉ dùng số đo MQ-2 thật để đánh giá luật.

> **NGUYÊN TẮC 3 — LUÔN ĐỒNG BỘ MỌI THỨ VỚI NHAU.** Code, tài liệu, sơ đồ, slide và kế hoạch phải luôn nói
> cùng một điều. **Mỗi thay đổi code phải cập nhật luôn mọi chỗ liên quan trong cùng một lần sửa**, không để "sửa sau".
> Trước khi coi một việc là xong, rà theo bảng dưới và chạy lại toàn bộ test.
>
> **"ĐỒNG BỘ DỰ ÁN" = ĐỒNG BỘ HẾT, không chỉ phần chữ** (yêu cầu của người dùng, 2026-11-19). Khi được yêu cầu đồng bộ
> dự án, hoặc khi có thay đổi mới, phải làm đủ các bước sau rồi mới báo xong:
> 1. **Sơ đồ draw.io:** so từng ô/mũi tên của `system_block_diagram.drawio` (trang 1 sơ đồ khối, 2 CSDL, 3 luồng cảnh báo)
>    và `wiring.drawio` với code hiện tại; chỗ nào thay đổi thì **vẽ lại** — sửa trực tiếp ô trong file (người dùng có chỉnh
>    tay, không sinh lại cả trang) → xuất PNG `tools/render_drawio.py` → mở ảnh kiểm tra chữ không tràn ô.
> 2. **Slide (bản mới nhất `VKU_SLIDE_Newbie_v4.pptx`, không ghi đè bản cũ):** thay ảnh (trang 4 = `system_block_diagram-1.png`, trang 5–6 = `wiring-1/2.png`) và sửa chữ
>    trên slide cho khớp; kiểm tra ảnh trong slide trùng với PNG mới nhất.
> 3. **Tài liệu:** `README.md`, `docs/architecture/*.md`, `firmware/README.md`, `task.md` (TRẠNG THÁI + mục liên quan),
>    `PROGRESS.md` (đợt mới).
> 4. `grep` tham chiếu cũ, chạy đủ 4 bộ test, số test ghi giống nhau ở mọi nơi.
>
> | Khi thay đổi…                                   | Phải cập nhật đồng bộ                                                                                                                                                                                         |
> | ----------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
> | Bất kỳ code nào                                 | `task.md` (**khối TRẠNG THÁI**, đánh dấu `[x]`, sửa mô tả cho khớp code), `PROGRESS.md` (nhật ký + mục CÒN LẠI), `README.md`                                                                                  |
> | Chân GPIO, linh kiện (`firmware/src/config.py`) | `task.md` §2.2.1, `docs/hardware/gen_wiring_drawio.py` → `wiring.drawio` → `wiring-*.png` (`tools/render_drawio.py`), `firmware/README.md` (checklist cấp điện), slide                                         |
> | Topic / payload MQTT                            | firmware (`station.py`, `payloads.py`, `net.py`), `broker/mosquitto/acl`, `backend/app/mqtt/ingest.py` + `schemas/payloads.py`, `docs/architecture/mqtt.md`, `task.md` §2.2.5, `sequences.md`                 |
> | Bảng / cột CSDL (`backend/app/db/models.py`)    | migration Alembic mới trong `backend/app/db/migrations/versions/`, ERD: trang 2 của `system_block_diagram.drawio` (xuất lại PNG) + bảng trong `diagrams.md`, `task.md` §2.2.6                                                              |
> | API REST/WS (`backend/app/api/`)                | `dashboard/app.py` + `dashboard/tests/` (fixture), `task.md` §2.2.6, `README.md`                                                                                                            |
> | Target / feature / model ML                     | `ml/configs/*.json`, `ml/src/features.py`, `ml/models/registry.json`, `docs/report/results_*.md`, forecast service, dashboard, `task.md` §1.3–1.7, slide |
> | Kiến trúc / luồng xử lý                         | `docs/architecture/system_block_diagram.drawio`, `ipo.md`, `diagrams.md`, `sequences.md`, xuất PNG `tools/render_drawio.py` → `system_block_diagram-N.png`, `task.md` Pipeline + §2.1, **slide 4** (thay ảnh + chữ)                                   |
> | Ảnh sơ đồ PNG bất kỳ                            | slide `VKU_SLIDE_Newbie_v4.pptx` (trang 4: sơ đồ khối; trang 5–6: đấu dây) phải dùng đúng ảnh mới                                                                                              |
> | Số lượng test                                   | `README.md` (mục Kiểm thử), `PROGRESS.md`, `task.md` TRẠNG THÁI + §2.3                                                                                     |
> | KPI / số liệu kết quả                           | `task.md` TRẠNG THÁI + Metrics Mục Tiêu, `README.md`, slide                                                                                                                               |
> | Xoá / đổi tên tính năng, file, module           | `grep` toàn repo tìm tham chiếu cũ (code, test, tài liệu, sơ đồ, slide) và xoá hết; bảng CSDL bị bỏ phải có migration `drop`                                                                                 |
>
> Lệnh kiểm tra trước khi kết thúc (Windows: đặt `PYTHONUTF8=1`):
> ```bash
> cd ml && pytest -q && cd ..            # 29 test
> cd backend && pytest -q tests && cd .. # 27 test
> pytest -q firmware/tests               # 37 test
> pytest -q dashboard/tests              # 9 test   → tổng 99
> ```

---

## PHASE 1 – PHẦN MỀM & HỌC MÁY (CLOUD)

### 1.1 Environment Setup ✅ Hoàn tất
> **Environment:** `.venv/` ở gốc repo (Python **3.12.10**) — activate: `.venv\Scripts\activate` (Windows)
> **Note:** scikit-learn và LightGBM **ghim phiên bản** trong `ml/pyproject.toml` để file `.joblib` nạp được ở backend; backend image cần `libgomp1` cho LightGBM; PyTorch chỉ cài trên máy phát triển (GRU so sánh), không cài trên backend.

- [x] Python 3.12 + venv, `pip install -e ml` → gói `aiot_ml` (`ml/src/`)
  - ML: numpy, pandas, scikit-learn==1.9.1, lightgbm==4.7.0, statsmodels==0.15.0, joblib (+ torch 2.15 CPU tuỳ chọn)
- [x] Backend: fastapi, uvicorn, sqlalchemy 2, alembic, psycopg 3, pydantic 2 + pydantic-settings, paho-mqtt 2, apscheduler 3, httpx, python-jose
- [x] Dashboard: streamlit ≥ 1.40, altair 5; firmware: esptool, mpremote, mpy-cross, pytest
- [x] Docker Desktop (Windows 11/WSL2, Docker 29.9) — `docker compose ps` = **4 container healthy** ✅
- [x] Git + `.gitignore` (`.env`, `__pycache__`, `firmware/build`, `firmware/src/credentials.py`, `broker/mosquitto/passwd`, `certs/`, `ml/data/raw`, `ml/data/processed`, `ml/models/*.npz`, `backend/*.db`). Không có `.env.example`/`credentials_example.py` — biến và cách tạo ghi trong README và `firmware/README.md`.
- [x] `.env` tuỳ chọn (mọi biến có mặc định trong `backend/app/core/config.py`, `docker-compose.yml`); cổng host broker **11883** (`MQTT_HOST_PORT`, vì Mosquitto Windows chiếm 1883).

```bash
# Cài lại từ đầu (nếu cần):
python -m venv .venv && .venv\Scripts\activate
pip install -r backend/requirements.txt -r dashboard/requirements.txt -r firmware/requirements.txt
pip install -e ml
docker compose up -d --build
```

---

### 1.2 Chuẩn bị Dữ liệu

> **Chiến lược:** Huấn luyện trên Open-Meteo 03/2024–2026 (tái phân tích thật tại toạ độ trạm + dự báo phát hành trước ≥ 1 ngày; từ 2026-12-17, trước đó 2021–2025) vì trạm chưa có đủ lịch sử (12 giờ tới 2026-12-16). **Đầu vào dự báo là số đo thật của trạm** (từ 2026-12-16): lượt chạy liên tục hiện tại, trung bình theo giờ; trạm đặt ở nhà trọ cách VKU ≈ 2 km (cùng ô lưới Open-Meteo). Dữ liệu khí chỉ lấy từ thí nghiệm đo thật có gán nhãn. Không dùng dữ liệu mô phỏng (Nguyên tắc 2). Mọi nguồn **miễn phí, không cần khoá API**.

> **Trạng thái (2026-11-19): ⚠️ dữ liệu thời tiết đủ, dữ liệu khí chưa có**
> - ✅ Open-Meteo Archive 2021–2025 (43 824 giờ): DONE (bảng áp suất khí hậu `pres_climatology.json`)
> - ✅ Open-Meteo Archive + Previous Runs `*_previous_day1` 03/2024–12/2026 (25 944 giờ, `vku_hourly_2024_2026.csv`, `vku_nwp_2024_2026.csv`): DONE 2026-12-17
> - ✅ Số đo trạm (lượt chạy hiện tại) + Open-Meteo Ensemble: lấy tự động mỗi 10 phút
> - ✅ Telemetry trạm thật: vào DB từ 2026-11-12 (trong nhà, chỉ để đối chiếu)
> - ⚠️ Số Google nhập tay: 0 / 40 giờ
> - ❌ Thí nghiệm khí/khói có gán nhãn (để đánh giá luật): chưa thu

---

#### Nhóm A – Tự tải hoàn toàn

- [x] **Open-Meteo Historical Weather (Archive)** ⭐⭐⭐ ✅ ACTIVE (huấn luyện)
  - `python -m aiot_ml.fetch_open_meteo` → `ml/data/external/vku_hourly_2021_2025.csv`
  - 43 824 giờ, 15.975 / 108.253, `Asia/Ho_Chi_Minh`; chỉ dùng biến trạm cũng đo được
  - Bản chất: mô hình lưới (ECMWF IFS ô ≈ 9 km, tâm ô cách VKU ≈ 4 km), **không** phải số đo tại VKU — License: CC BY 4.0
- [x] ~~Open-Meteo quan trắc 4 ngày gần nhất~~ — **bỏ 2026-12-16**, thay bằng số đo trạm (lượt chạy liên tục hiện tại) làm đầu vào dự báo
  - Trạm im lặng > 15 phút (hết pin) và không có ensemble → bỏ lượt (`source: unavailable`)
- [x] **Open-Meteo Ensemble API** ⭐⭐⭐ ✅ ACTIVE (xác suất mưa)
  - `https://ensemble-api.open-meteo.com/v1/ensemble`, `models=ecmwf_ifs025,gfs025,icon_seamless`
  - ECMWF 51 + GFS 31 + ICON 40 = 122 phương án, lượng mưa từng giờ, 3 ngày tới

#### Nhóm B – Cần người / phần cứng

- [x] **Telemetry trạm thật** — MQTT → TimescaleDB (từ 2026-11-12). Không huấn luyện dự báo; dùng cho bảng sai số đêm ngoài trời (2.5).
  ~~Thu liên tục ≥ 3–4 tuần~~ — bỏ (trạm ở mặt đất, chủ yếu trong nhà).
- [ ] ⚙ **Số Google nhập tay** — dashboard trang Dự báo → "Xác suất mưa so với Google" (5 ô/lần, 2–3 lần/ngày) → bảng `google_rain_obs`
  - **Pass criterion:** ≥ 40 giờ để học hiệu chỉnh (`MIN_FIT_ROWS`)
- [ ] ⚙ **Thí nghiệm khí/khói đo thật có gán nhãn** (đánh giá luật: Recall cấp ≥ 2, báo động giả, độ trễ — **không** huấn luyện mô hình) — `tools/label_logger.py --session N` (bấm phím đánh dấu sự kiện) → `ml/data/raw/gas_labeled.csv`
  - Kịch bản: không khí sạch (0), bật lửa gas xả không đốt ở 50/20/5 cm (1/2/3), khói nhang/giấy trong hộp kín, nhiễu (hơi nước, cồn, nước hoa)
  - **Thí nghiệm nơi thoáng, lượng nhỏ, có người giám sát, xa nguồn lửa.**

---

#### ⚠️ Rủi ro Dữ liệu

| Đối tượng | Trạng thái | Ghi chú |
|-----------|-----------|---------|
| **Dữ liệu mô phỏng** (`gas_sim.py`, `gas_simulated.csv`, `tools/simulator.py`, 496 bản ghi `fw=sim-1.0.0`, 50 thiết bị `loadtest*`) | ✅ REMOVED (2026-11-11/12) | Nguyên tắc 2 |
| **Nhãn mưa Open-Meteo ≥ 0,1 mm/h** | ⚠️ Lệch thực tế | Có ở 35 % số giờ, ~80 % số ngày (mưa phùn rải khắp ô lưới) → không dùng làm xác suất mưa hiển thị (1.7) |
| **Bias correction trạm → Open-Meteo** | ✅ REMOVED (2026-11-13) | Cần ≥ 2 tuần đo ngoài trời, không có |
| **Dữ liệu khí** | ❌ Chưa có | Chỉ để đánh giá luật 4 cấp; ~~mô hình ML khí~~ — bỏ 2026-11-27 |

**Nguồn đang THỰC SỰ được sử dụng:**
```
Dự báo T/H (LightGBM): Open-Meteo Archive + Previous Runs 03/2024–2026 (huấn luyện) + số đo trạm, lượt chạy hiện tại + Previous Runs mới nhất (suy luận, `fetch_nwp`, đệm 30 phút)
Xác suất mưa:          Open-Meteo Ensemble 122 phương án + hiệu chỉnh (số Google nhập tay) + YL-83 của trạm
Cảnh báo khí (edge):   số đo MQ-2 trực tiếp, luật ngưỡng (chưa có model)
```

**⚠️ Nguồn đã có nhưng CHƯA tích hợp vào huấn luyện:**
```
Telemetry trạm — chủ yếu trong nhà, không đại diện thời tiết ngoài trời; chỉ đối chiếu
```

---

### 1.3 Tiền xử lý & Feature

> **Quan trọng:** feature **không rò rỉ tương lai** (có test); chia dữ liệu **theo thời gian**, không xáo trộn.

- [x] **Xử lý chuỗi** ✅ → `ml/src/prep.py`
  - Resample về 1 giờ, nội suy khoảng trống ngắn, lọc ngoại lai median/MAD, trễ, cửa sổ trượt, sin/cos
- [x] **Feature dự báo** ✅ → `ml/src/features.py`
  - Thời gian (giờ, ngày trong năm, sin/cos), lag t−1..t−24, rolling mean/std (3h/6h/24h), điểm sương, chênh T − Td, mưa/mây, **dự báo Open-Meteo phát hành trước ≥ 1 ngày** (`nwp_dT/dH/cc/pr` 1/3/6 h) — **55 feature**, target Δ, seasonal naive. ~~Áp suất~~ — bỏ 2026-12-17 (BMP280 cháy); `pressure_climatology` chỉ để cột `pres` không rỗng
  - Chia: train 2024-03-02 → 2025-06-30, val 07–12/2025, test 2026 (Previous Runs chỉ có đủ 4 biến từ 03/2024)
  - StandardScaler (scikit-learn) chỉ `fit` trên train, lưu cùng model (Ridge/Logistic)
- [x] **Đầu vào luật khí (edge)** ✅ → `firmware/src/edge_gas.GasTrend` ≡ `ml/src/gas_edge.GasTrend`: `slope10` (độ dốc ppm 10 mẫu), `dtemp_min` (nhiệt tăng °C/phút, 60 mẫu). ~~10 feature cho mô hình khí~~ — bỏ 2026-11-27
- [x] Cố định `seed` (42) cho mọi thành phần ngẫu nhiên (`random_state`, `torch.manual_seed`).

> **Trạng thái 1.3 (2026-11-19):** xong, có test không rò rỉ tương lai.

---

### 1.4 Thiết kế Mô hình

> **Quyết định (2026-11-14):** dùng thư viện học máy chuẩn để bảo đảm tính đúng đắn của dự báo và để số liệu so sánh mô
> hình đáng tin: **scikit-learn** 1.9.1 (Ridge, Logistic, IsotonicRegression, StandardScaler,
> độ đo, permutation importance), **LightGBM** 4.7.0 (GBDT — mô hình triển khai), **statsmodels** 0.15.0 (Holt-Winters),
> **PyTorch** 2.15 CPU (GRU, chỉ để so sánh). ~~Thư viện `ml/mlcore` tự viết~~ — đã xoá.

| Module `ml/src/` (gói `aiot_ml`)             | Nội dung                                                                                                                 |
| -------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------ |
| `train_forecast.py`                          | So sánh Persistence, Seasonal naive, Holt-Winters, Ridge, GBDT, GRU (+ Logistic/GBDT cho mưa)                            |
| `forecast_infer.py`                          | Nạp model active trong registry cho forecast service                                                                     |
| `rain_ensemble.py`                           | Xác suất mưa từ Open-Meteo Ensemble; học θ + trọng số mô hình + IsotonicRegression bắt chước số Google; điều chỉnh YL-83 |
| `gas_edge.py`                                | Bản Python tham chiếu của luật khí trên firmware (kiểm tra tương đương)                                                  |
| `serialize.py`, `tracking.py`, `mdtable.py`  | joblib + JSON đầu mục (`model_ver`, hash dữ liệu, phiên bản thư viện); registry, log thí nghiệm; bảng Markdown           |

- [x] **Dự báo thời tiết (cloud)** — cấu hình `ml/configs/forecast.json`

  | Mô hình (thư viện)                                                | Vai trò                                                        | Trạng thái     |
  | ----------------------------------------------------------------- | -------------------------------------------------------------- | -------------- |
  | Persistence / Seasonal naive                                      | Baseline bắt buộc                                              | [x]            |
  | Holt-Winters (statsmodels)                                        | Baseline thống kê                                              | [x]            |
  | Ridge Regression trên lag features (scikit-learn)                 | Baseline tuyến tính                                            | [x]            |
  | **GBDT LightGBM (loss MSE)**                                      | **Mô hình chính** cho T/H, mỗi cặp target × horizon một model  | [x] triển khai |
  | **GBDT LightGBM (log-loss)**, so sánh với Logistic (scikit-learn) | Xác suất mưa 1h / 3h / 6h — **dự phòng** khi không có ensemble | [x] triển khai |
  | **Open-Meteo Ensemble + hiệu chỉnh theo Google + trạm**           | Xác suất mưa hiển thị từng giờ +1/+3/+6, miễn phí (1.7)        | [x] triển khai |
  | GRU (PyTorch)                                                     | So sánh với deep learning (không lưu, không triển khai)        | [x]            |

  - GBDT: `learning_rate = 0.05`, `max_depth = 6/5`, `num_leaves = 63/31`, `min_child_samples = 30/40`, subsample 0.8, colsample 0.8, `max_bin = 63`, early stopping 50 vòng trên val
  - Targets: `temp`, `hum` 1/3/6 h + mưa 1/3/6 h. ~~`pres_1/3/6h`~~ — bỏ (2026-11-13): trạm mặt đất không dự báo được trường khí áp
  - Re-train: `python -m aiot_ml.train_forecast` (`--force-promote` khi đổi định dạng)

- ~~**Mô hình cảnh báo khí (edge)** — Decision Tree / Random Forest trên 10 feature, xuất sang MicroPython~~ — **bỏ 2026-11-27**
  (người dùng: không cần thiết, luật 4 cấp là đủ). Đã xoá `train_gas_edge.py`, `export_micropython.py`, `firmware/src/gas_model.py`.
- ~~**Phát hiện bất thường (cloud)** — Isolation Forest, z-score theo giờ, CUSUM~~ — **bỏ 2026-11-27**; đã xoá `train_anomaly.py`,
  loại cảnh báo `anomaly`. Cloud chỉ leo thang theo xu hướng ppm (luật).

---

### 1.5 Huấn luyện Dự báo

- [x] `train_forecast.py` ✅ | `forecast_infer.py` ✅ | `registry.json` ✅ — **9 mô hình GBDT** active (`temp_*`, `hum_*`, `rain_*`, phiên bản `*-202612171144`) trong `ml/models/forecast/`
- [x] **Huấn luyện lại 2026-12-17** (người dùng duyệt): bỏ áp suất, thêm dự báo Open-Meteo phát hành trước ≥ 1 ngày (Previous Runs API `*_previous_day1`, `fetch_nwp`), dữ liệu 03/2024–12/2026 (`vku_hourly_2024_2026.csv`, `vku_nwp_2024_2026.csv`). Train tới 06/2025, val 07–12/2025, test 2026. 55 feature.

**Kết quả (tập test 2026, `docs/report/results_forecast.md`):**

| Đối tượng | Persistence | Open-Meteo Δ | Holt-Winters | Ridge / Logistic | GBDT (triển khai) | Target | Status |
|-----------|-------------|--------------|--------------|------------------|-------------------|--------|--------|
| MAE temp 1h (°C) | 0.677 | 0.432 | 0.452 | 0.389 | **0.358** | < 1.0 | ✅ |
| MAE temp 3h (°C) | 1.735 | 0.731 | 0.948 | 0.702 | **0.634** | — | ✅ |
| MAE temp 6h (°C) | 2.992 | 0.873 | 1.422 | 0.791 | **0.777** | — | ✅ |
| MAE hum 1h (%RH) | 3.399 | 2.775 | 2.617 | 2.346 | **2.186** | < 5 | ✅ |
| MAE hum 3h (%RH) | 8.509 | 4.716 | 5.228 | 4.102 | **3.773** | — | ✅ |
| MAE hum 6h (%RH) | 14.589 | 5.552 | 7.518 | 4.633 | **4.481** | — | ✅ |
| F1 mưa 1h / 3h / 6h | 0.802 / 0.756 / 0.698 | — | — | 0.806 / 0.806 / 0.837 | **0.806 / 0.845 / 0.859** | 3h > 0.75 | ✅ |

- GBDT tốt nhất mọi cặp; Open-Meteo Δ = lấy nguyên mức thay đổi của dự báo cũ ≥ 1 ngày (mốc so sánh). GRU chưa chạy lại trên dữ liệu mới nên không có trong bảng.
- So với mô hình cũ (có áp suất) **trên cùng tập test 2026**: MAE chung gần như bằng (T 1h 0,345 → 0,358; H 6h 4,74 → 4,48), nhưng ở 10 % giờ thay đổi mạnh nhất dự báo +6 h tốt hơn rõ (T 1,37 → 1,12 °C; H 8,19 → 6,44 %) — tức đường dự báo "đi trước" thay vì trễ theo số đo.
- Thời gian: temp_1h 0.3 s, 228 cây, suy luận 1.2 µs/mẫu.

**Vấn đề đã chẩn đoán (2026-11-19):** F1 mưa cao nhưng xác suất mưa lệch thực tế. Nhãn ≥ 0,1 mm/h có ở 35 % số giờ; GBDT mưa chủ yếu học persistence (`is_rain` + `hours_since_rain` = 52 % gain; F1 1h 0,830 so với 0,826). Đo thật 15:00 19/11: LightGBM 72/65/93 %, Open-Meteo 51/51/74 %; giờ 17–21 h 20/11 Open-Meteo 100 % so với Google 70/70/60/40/50 % (lệch 30–60 điểm) ⇒ không mô hình nào học từ Open-Meteo bám được Google ±10.

**Fix:** xác suất mưa hiển thị chuyển sang Open-Meteo Ensemble hiệu chỉnh theo Google (1.7); LightGBM mưa giữ làm dự phòng, lưu `rain_ml` để so sánh.

```bash
python -m aiot_ml.train_forecast    # ghi registry + experiments.csv, chỉ thăng cấp khi tốt hơn
```

---

### 1.6 Đánh giá & Phân tích

- [x] Metric MAE/RMSE (hồi quy), F1/ROC-AUC/Brier (mưa) → `docs/report/results_forecast.md`, `ml/experiments/forecast_results.json` ✅
- [x] Gain importance (LightGBM) + permutation importance (scikit-learn) → bảng trong `docs/report/results_forecast.md` ✅
- ~~Hình biểu đồ kết quả (matplotlib)~~ — bỏ 2026-11-19: báo cáo chỉ dùng bảng số liệu; hình chỉ còn sơ đồ draw.io
- [x] Log thí nghiệm `ml/experiments/experiments.csv` (tham số, metric, thời gian, `seed`) ✅
- [x] Bảng sai số dự báo so với số đo trạm (MAE, lệch TB theo biến × tầm) trên dashboard trang Dự báo ✅ — [ ] ⚙ chạy đêm ngoài trời (2.5)
- [ ] ⚙ Bảng metric luật cảnh báo (Recall cấp ≥ 2, tỉ lệ báo động giả, độ trễ) — chờ thí nghiệm khí có nhãn → báo cáo
- [ ] ⚙ Bảng xác suất mưa so với Google (số giờ, lệch TB, % giờ lệch ≤ 10 trước/sau khi học) — chờ ≥ 40 giờ số Google → báo cáo

---

### 1.7 Xác suất mưa miễn phí (Type 2) ⚠️ Chờ số Google

> **Yêu cầu (2026-11-19):** xác suất mưa hiển thị **không lệch quá 10 điểm %** so với Google Search ("dự báo thời tiết tại VKU", cùng giờ); **không tốn tiền**. ~~Google Maps Platform Weather API~~ — bỏ (cần bật billing), đã xoá `google_weather.py` và `GOOGLE_WEATHER_API_KEY`. Không scrape Google.

- [x] **`ml/src/rain_ensemble.py`** ✅
  - Xác suất mưa của một mô hình ở ngưỡng θ = tỉ lệ phương án có lượng mưa giờ đó ≥ θ (bỏ thành viên thiếu số liệu)
  - Đặc trưng: tỉ lệ ≥ 0,1 / 0,25 / 0,5 / 1 / 2 / 3 mm của từng mô hình (ECMWF, GFS, ICON)
  - Mặc định (chưa học): gộp 3 mô hình, θ = 1 mm
  - `fit_calibration`: tìm kiếm lưới θ + trọng số {0; 0,5; 1} từng mô hình (chấm MAE sau khớp tuyến tính) + `IsotonicRegression` chỉ giữ nếu giảm MAE trên 30 % dữ liệu mới nhất; cần ≥ 40 giờ → `rain_calib.json`
  - Điều chỉnh trạm: YL-83 đang báo mưa (số đo ≤ 15 phút) → +10 / +5 / 0 điểm ở +1/+3/+6 h, tối đa 10
- [x] **So nguồn miễn phí với 5 giờ Google (20/11, 17–21 h, Google 70/70/60/40/50):**

  | Cách tính | Lệch TB (điểm) |
  |-----------|----------------|
  | Open-Meteo ≥ 0,1 mm (cách cũ) | 42 |
  | Ensemble ICON ≥ 0,5 mm | 15 |
  | **Gộp 3 mô hình ≥ 1 mm (mặc định)** | **12** |
  | Ensemble ECMWF ≥ 2 mm | 9 |

  MET Norway và các mô hình JMA/KMA/CMA không có xác suất mưa ở VKU. Chạy thật: lấy được 51 + 31 + 40 phương án; mặc định 65/64/63/65/70 %.
- [x] Backend: bảng `google_rain_obs`, `POST/GET /api/rain/google`, `POST /api/rain/calibrate`; forecast lưu `rain_prob` (hiển thị), `rain_ens`, `rain_ml`; MQTT `forecast` có `rain_source` (`ensemble`/`lightgbm`); không có ensemble → LightGBM; không có cả hai → bỏ lượt
- [x] Cấu hình: `USE_RAIN_ENSEMBLE` (mặc định bật), `RAIN_CALIB_PATH` (Docker: volume `backend-data` → `/app/data/rain_calib.json`, không mất khi build lại), `RAIN_MAX_DEV_PCT = 10`, `STATION_FRESH_MIN = 15`, `RAIN_MV_DRY/DRIZZLE/MODERATE = 3130/2600/2000` (mức mưa YL-83 tính trên máy chủ từ `rain_raw`)
- [ ] ⚙ Nhập số Google ≥ 40 giờ (2–3 lần/ngày × 5 ô) → bấm **Học lại hiệu chỉnh** → ghi kết quả vào báo cáo
  - **Pass criterion:** % số giờ lệch ≤ 10 điểm trên số Google đã nhập (đo trung thực, **không bảo đảm 100 %**); học lại khi chuyển mùa

---

### 1.8 Luật Cảnh báo Khí/Khói tại Edge (không dùng mô hình AI)

- [x] **Rule engine** `firmware/src/alert.py` ✅ — 4 cấp (ngưỡng mặc định trong `config.py`, chỉnh qua topic `config`):

  | Cấp | Tên                | Điều kiện (LPG, ppm)                                                                 | Hành động tại edge                                       |
  | --- | ------------------ | ------------------------------------------------------------------------------------ | -------------------------------------------------------- |
  | 0   | Normal             | ppm < 300 và slope thấp                                                              | LED xanh sáng                                            |
  | 1   | Advisory (Chú ý)   | 300–1000 ppm **hoặc** slope ≥ `slope1` (15 ppm/s)                                     | LED xanh nhấp nháy (không có LED vàng), gửi alert        |
  | 2   | Warning (Cảnh báo) | 1000–2000 ppm                                                                        | LED đỏ nhấp nháy, còi ngắt quãng (relay/quạt: không lắp) |
  | 3   | Danger (Nguy hiểm) | > 2000 ppm (≈ 10 % LEL của LPG) **hoặc** cấp 2 kèm nhiệt độ tăng nhanh (> 1 °C/phút) | LED đỏ sáng liên tục, còi liên tục                       |

  - **Hysteresis** 15 %, **debounce** lên 3 / xuống 5 mẫu (cấp 3 lên ngay)
  - **Cấp cuối** = `max(luật, lệnh escalate từ cloud)`. ~~Fusion `max(rule, model)`, chế độ `rule`/`model`/`hybrid`~~ — bỏ 2026-11-27 cùng mô hình khí
  - **Priority (fixed): Danger > Warning > Advisory > Normal**; cấp ≥ 2 luôn chiếm màn TFT
- [x] Phát hiện **lỗi cảm biến** MQ-2: mất kết nối (< 5 mV), ADC bão hoà (> 3250 mV) → alert `sensor_fault` ✅. Bão hoà **vẫn giữ báo động khí**, chỉ mất tín hiệu mới đưa cấp về 0 (fw 2.1.3, đã nạp 2026-12-24). Bỏ lỗi "đứng yên" (fw 2.1.1): không khí sạch thì MQ-2 nằm ở đáy ADC ≈ 142 mV hàng giờ là bình thường
- [x] Tắt còi 5 phút bằng lệnh `mute` (không có nút vật lý), vẫn giữ cấp và LED; cấp tăng thêm thì còi kêu lại ✅
- [x] Publish `alert` mỗi khi đổi cấp, kèm `cause`, `edge_level`, `edge_latency_ms`; `test_alarm` gửi `type: test` (không Telegram/Email); `escalate` từ cloud nâng cấp ✅
- [x] Kiểm chứng trên trạm thật (2026-11-16): xịt gas bật lửa 2868 mV (Rs/R0 0,37 ≈ 5170 ppm) → cấp 3 (đèn đỏ + còi), hạ dần về 0 khi gas tan ✅
- ~~Model cây (`gas_model.py`)~~ — bỏ 2026-11-27: không cần thiết, luật 4 cấp là đủ

---

### 1.9 Tối ưu Edge

- [x] Luật chạy trên vòng đệm 10/60 mẫu, không cấp phát mới mỗi bước ✅
- [x] Firmware biên dịch `.mpy` (mpy-cross) để giảm RAM/thời gian nạp ✅
- [ ] ⚙ Đo RAM và µs một bước luật trên ESP32: `python -m mpremote connect COM3 run firmware/bench_device.py` → báo cáo
- ~~Model edge float32, `predict_proba()` duyệt cây thuần Python~~ — bỏ 2026-11-27 cùng mô hình khí

---

### 1.10 Export & Vòng đời Mô hình (MLOps tối giản)

- [x] Script `train_*.py` chạy bằng CLI (`python -m aiot_ml.train_forecast`…), cấu hình JSON ✅
- [x] Model cloud: `ml/models/forecast/*.joblib` + `*.json` (model card), `ml/models/registry.json` (đường dẫn POSIX để backend Linux nạp được) ✅
- [x] Chỉ thăng cấp model mới khi tốt hơn trên tập test (`tracking.py`). ~~Lịch huấn luyện lại hằng tuần~~ — bỏ (không thu dữ liệu dài ngày) ✅
- ~~Model edge: `export_micropython.py` → `firmware/src/gas_model.py`~~ — bỏ 2026-11-27
- [x] Đẩy ngưỡng luật qua MQTT `config`, firmware qua OTA ✅
- [x] Hiệu chỉnh mưa: `rain_calib.json` (`version` = `ens-YYYYmmddHHMM`, θ, trọng số, isotonic, metrics) ✅

---

### 1.11 Golden Reference / Kiểm chứng tương đương

- [x] Luật khí firmware (`edge_gas.py`, `alert.py`) ≡ `ml/src/gas_edge.py`: cùng độ dốc, cùng cấp trên 3 chuỗi ppm (`ml/tests/test_edge_parity.py`) ✅
- [x] Công thức Holt-Winters h bước trùng `forecast()` của statsmodels; tốt hơn persistence trên chuỗi mùa ✅
- [x] Lưu/nạp joblib giữ nguyên dự đoán (LightGBM, Ridge) ✅
- [x] Ensemble mưa: học hiệu chỉnh tìm lại đúng nguồn + ngưỡng của bài toán có đáp án (`ml/tests/test_rain_ensemble.py`) ✅

---

## PHASE 2 – PHẦN CỨNG, FIRMWARE, CLOUD & TRIỂN KHAI

### 2.1 Kiến trúc Hệ thống

Sơ đồ khối chính thức: `docs/architecture/system_block_diagram.drawio`; Input – Xử lý – Output: `docs/architecture/ipo.md`;
các trang 2–3 của sơ đồ khối là ERD và luồng cảnh báo (giải thích: `docs/architecture/diagrams.md`, `sequences.md`).

```
┌──────────────────── EDGE (ESP32, MicroPython) ───────────────┐
│ Sensors → Sampling → Filter (median/EWMA) → ppm, độ dốc      │
│     │                                         │              │
│     │                     ┌───────────────────┴───────────┐  │
│     │                     │ Luật khí 4 cấp (edge_gas.py)   │  │
│     │                     │ • Ngưỡng ppm + độ dốc + nhiệt  │  │
│     │                     │   tăng, hysteresis, debounce   │  │
│     │                     │ • Không dùng mô hình AI        │  │
│     │                     │ • Phát hiện lỗi cảm biến       │  │
│     │                     └───────────────┬───────────────┘  │
│     │           Local actuators ◄─────────┤ (buzzer/LED/TFT) │
│     │           Offline buffer (LittleFS)◄┤ khi mất mạng     │
└─────┼─────────────────────────────────────┼──────────────────┘
      │ MQTT (TLS tuỳ chọn), LWT, seq chống trùng│
┌─────▼─────────────────────────────────────▼──────── CLOUD ───┐
│ Mosquitto Broker (auth + ACL theo thiết bị)                   │
│   ├─► Ingestion (paho-mqtt) ─► TimescaleDB (Docker) / SQLite  │
│   ├─► Alert service: xác nhận / leo thang ─► Telegram/Email   │
│   ├─► Forecast service: LightGBM + Ensemble, 10 phút/lần      │
│   └─► Publisher: cmd / config / forecast xuống edge, OTA      │
│ REST API (FastAPI, JWT) + WebSocket ─► Dashboard (Streamlit)  │
│                                     └► Grafana (tuỳ chọn)     │
└───────────────────────────────────────────────────────────────┘
```

| Chức năng                  | Edge (ESP32)          | Cloud (Python)                 |
| -------------------------- | --------------------- | ------------------------------ |
| Lọc nhiễu, tính độ dốc     | ✅                    | —                              |
| Cảnh báo khí/khói tức thì  | ✅ (quyết định chính) | Xác nhận, leo thang, thông báo |
| Hoạt động khi mất mạng     | ✅ (đệm offline)      | —                              |
| Dự báo 1h/3h/6h            | —                     | ✅ (ML + ensemble)             |
| Huấn luyện mô hình dự báo  | —                     | ✅                             |
| Lưu trữ dài hạn, dashboard | —                     | ✅                             |
| Cập nhật ngưỡng / firmware | Nhận                  | Gửi (MQTT `config`, OTA)       |

**Địa điểm triển khai:**

| Thông số | Giá trị                                                                                                                                                 | Dùng cho                                                       |
| -------- | ------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------- |
| Vị trí   | Trường ĐH CNTT & TT Việt – Hàn (VKU), 470 Trần Đại Nghĩa, P. Hoà Quý, Q. Ngũ Hành Sơn, Đà Nẵng                                                          | —                                                              |
| Toạ độ   | ≈ **15.975°N, 108.253°E** (xác nhận lại trên Google Maps tại đúng chỗ đặt trạm)                                                                         | Tải Open-Meteo, tính góc mặt trời và lux khi trời quang        |
| Độ cao   | ≈ 5–10 m so với mực nước biển (đang dùng **8 m**)                                                                                                       | Quy áp suất về mực nước biển                                   |
| Múi giờ  | `Asia/Ho_Chi_Minh` (UTC+7)                                                                                                                              | NTP, Open-Meteo, feature giờ trong ngày                        |
| Khí hậu  | Nhiệt đới gió mùa. **Mùa mưa tháng 9–12** (cao điểm tháng 10–11, có bão và áp thấp nhiệt đới), mùa khô tháng 1–8. Gần biển, độ ẩm trung bình khoảng 80% | Tập test phải bao trọn mùa mưa. Nhãn mưa mất cân bằng theo mùa |

- [x] Giá trị đã đặt trong `firmware/src/config.py` (`STATION_LAT = 15.975`, `STATION_LON = 108.253`, `STATION_ALT_M = 8.0`, `TZ_HOURS = 7`) và backend (`STATION_LAT/LON/ALT_M/TZ` trong `backend/app/core/config.py`, ghi đè được bằng `.env`).

**Cấu trúc repo:**
```
final/
├── task.md                     # kế hoạch + trạng thái (file này)
├── PROGRESS.md                 # nhật ký tiến độ, mục CÒN LẠI
├── README.md                   # cài đặt ≤ 10 bước, kiểm thử, kết quả chính
├── docker-compose.yml          # mosquitto, db (TimescaleDB), backend, dashboard, grafana (profile monitoring)
├── .env                        # tuỳ chọn, gitignore — ghi đè mặc định (mọi biến có mặc định)
├── .gitignore, .gitattributes, .dockerignore, .streamlit/config.toml
├── docs/
│   ├── hardware/               # gen_wiring_drawio.py → wiring.drawio, wiring-1/2.png
│   ├── architecture/           # mqtt.md, ipo.md, diagrams.md, sequences.md; system_block_diagram.drawio (3 trang) → -1/2/3.png
│   └── report/                 # results_*.md, VKU_SLIDE_Newbie.pptx, _v2, _v3, VKU_SLIDE_Newbie_v4.pptx (mới nhất)
├── firmware/                   # MicroPython cho ESP32 (chỉ Python)
│   ├── README.md               # nạp MicroPython, credentials.py, deploy, checklist trước khi cấp điện
│   ├── deploy.py               # biên dịch .mpy (mpy-cross) + chép lên board bằng mpremote; tạo gói OTA
│   ├── bench_device.py         # chạy trên ESP32: đo thời gian suy luận, RAM
│   ├── config_reader.py        # đọc config.py của firmware từ PC (dùng cho tool/test)
│   ├── requirements.txt        # esptool, mpremote, mpy-cross, pytest
│   ├── src/                    # các file được chép vào thư mục gốc của ESP32
│   │   ├── boot.py, main.py    # khởi động: dựng phần cứng, luồng mạng + vòng lặp chính
│   │   ├── config.py           # pin, chu kỳ, ngưỡng mặc định, FW_VERSION = "2.1.2"
│   │   ├── credentials.py      # Wi-Fi/MQTT, tự tạo trên máy (gitignore)
│   │   ├── compat.py           # ticks/thời gian/khoá chạy được cả MicroPython lẫn CPython (test)
│   │   ├── filters.py, edge_gas.py, alert.py              # lọc, độ dốc ppm, luật 4 cấp, lỗi cảm biến
│   │   ├── station.py, readings.py, payloads.py, storage.py  # điều phối, đại lượng dẫn xuất, JSON, đệm offline + cấu hình
│   │   ├── sensors.py, drivers.py, st7735.py, display.py  # driver cảm biến (BMP280/BH1750 tự viết), màn TFT
│   │   └── mqtt.py, net.py, ota.py                        # MQTT client tự viết, Wi-Fi/NTP, OTA qua HTTP
│   └── tests/                  # pytest (37 test)
├── broker/mosquitto/
│   ├── mosquitto.conf, acl
│   ├── make_passwd.py          # sinh passwd (Docker tự sinh từ env)
│   └── gen_certs.py            # CA + chứng chỉ TLS 8883 (tuỳ chọn)
├── backend/                    # Python 3.11+, FastAPI
│   ├── Dockerfile, requirements.txt, alembic.ini
│   ├── app/
│   │   ├── main.py             # FastAPI + APScheduler (forecast, escalation, offline, reminders, tin 6h sáng)
│   │   ├── runtime.py          # dựng các service dùng chung
│   │   ├── core/ (config.py, security.py)     # Settings (env), JWT
│   │   ├── db/ (models.py, session.py, migrations/versions/0001_initial.py, 0002_drop_nowcasts.py, 0003_google_rain_obs.py, 0004_drop_gas_model_cols.py)
│   │   ├── mqtt/ (ingest.py, publisher.py)
│   │   ├── services/ (alert_service.py, forecast_service.py, notifier.py, hub.py)  # hub = WebSocket broadcast
│   │   ├── api/ (routes.py, ws.py)
│   │   └── schemas/payloads.py
│   └── tests/                  # 27 test (gồm integration với Mosquitto thật)
├── ml/                         # package cài bằng `pip install -e ml` → `aiot_ml`
│   ├── pyproject.toml, requirements.txt   # numpy, pandas, scikit-learn, lightgbm, statsmodels, joblib (+ torch tuỳ chọn)
│   ├── configs/forecast.json
│   ├── data/ (external/vku_hourly_2021_2025.csv, raw/, processed/)   # raw/processed gitignore
│   ├── src/ (= aiot_ml)
│   │   ├── config.py, fetch_open_meteo.py, prep.py, features.py, forecast_infer.py
│   │   ├── train_forecast.py, gas_edge.py (bản tham chiếu luật khí)
│   │   ├── rain_ensemble.py    # xác suất mưa từ Open-Meteo Ensemble (miễn phí) + hiệu chỉnh theo số Google + trạm
│   │   └── serialize.py (joblib + JSON), tracking.py (registry + log thí nghiệm), mdtable.py (bảng Markdown)
│   ├── models/ (forecast/*.joblib + *.json, registry.json)
│   ├── experiments/ (experiments.csv, forecast_results.json, train_forecast.log)
│   └── tests/                  # 29 test (lưu/nạp, Holt-Winters ≡ statsmodels, luật edge ≡ firmware, ensemble mưa)
├── dashboard/                  # Streamlit: app.py (6 trang), theme.py (CSS/HTML), Dockerfile, tests/ (9 test, fixture từ trạm thật)
├── grafana/                    # datasource + dashboard provision sẵn (vku_aiot.json)
└── tools/
    ├── label_logger.py         # ghi nhãn thí nghiệm khí để đánh giá luật
    ├── load_test.py            # kiểm thử tải N thiết bị (tự xoá thiết bị tạm)
    ├── render_drawio.py, browser_cdp.py   # draw.io → PNG (Edge/Chrome headless)
    └── md_to_docx.py           # Markdown → .docx (MS Word); không còn dùng cho báo cáo
```
(Không có `ml/notebooks/`, `evaluate.py` như kế hoạch ban đầu: đánh giá nằm trong `train_forecast.py`. Mô hình khí và phát hiện bất thường đã bỏ 2026-11-27.)

---

### 2.2 Hiện thực

#### 2.2.1 Phần cứng
> ⚠️ **Ghi chú phần cứng:** danh sách ban đầu (YL-83, BH1750, DHT22, BMP280) không có cảm biến khí → thêm **MQ-2** (LPG, propane, H₂, CH₄, khói; tuỳ chọn MQ-5/MQ-135 là hướng phát triển). Mọi chân analog nằm trên **ADC1** (GPIO32–39) vì ADC2 không dùng được khi Wi-Fi bật. Chỉ dùng **một** BH1750 (`0x23`; module thứ hai đổi ADDR → `0x5C` hoặc để dự phòng). Hệ thống chỉ là **nguyên mẫu học thuật**, không thay thế thiết bị báo cháy/báo gas đã chứng nhận (ghi trong README và báo cáo).

**BOM:**

| #   | Linh kiện                         | Chức năng                                                        | Giao tiếp           | Ghi chú                                                                                       |
| --- | --------------------------------- | ---------------------------------------------------------------- | ------------------- | --------------------------------------------------------------------------------------------- |
| 1   | ESP32 DevKit V1 (ESP-WROOM-32)    | Vi điều khiển, Wi-Fi, Edge AI                                    | —                   | Có sẵn                                                                                        |
| 2   | DHT22 (AM2302)                    | Nhiệt độ, độ ẩm                                                  | 1-Wire (GPIO)       | Có sẵn. Đọc tối đa 1 lần / 2 giây                                                             |
| 3   | BMP280                            | Áp suất, nhiệt độ                                                | I2C `0x76`          | Có sẵn                                                                                        |
| 4   | BH1750                            | Cường độ ánh sáng (lux)                                          | I2C `0x23`          | Có sẵn                                                                                        |
| 5   | YL-83 (+ module LM393)            | Phát hiện / mức độ mưa                                           | Analog + Digital    | Có sẵn. Cấp nguồn từ GPIO18 chỉ khi đọc                                                       |
| 6   | **MQ-2**                          | Khí dễ cháy, khói                                                | Analog + Digital    | Đã đo thật: sạch ≈ 400 mV, gas bật lửa tới 2868 mV                                            |
| 7   | Buzzer active 2 chân              | Còi cảnh báo (nối thẳng GPIO, `BUZZER_ACTIVE_LOW = False`)       | GPIO                | Có sẵn                                                                                        |
| 8   | LED xanh / đỏ (+ điện trở 220Ω)   | Đèn báo cấp cảnh báo (không có LED vàng: cấp 1 = xanh nhấp nháy) | GPIO                | `HAS_LED_YELLOW = False`                                                                      |
| 9   | Màn hình TFT 1.8" ST7735S 128×160 | Hiển thị tại chỗ (màu)                                           | SPI (CS/A0/SDA/SCK) | Có sẵn. Driver tự viết `st7735.py`                                                            |
| 10  | ~~Relay 5V hoặc quạt nhỏ~~        | Không dùng (nhóm không có) — hướng phát triển                    | GPIO                | `HAS_RELAY = False` (code vẫn giữ `PIN_RELAY = 23`)                                           |
| 11  | ~~Nút nhấn~~                      | Không dùng — tắt còi bằng lệnh `mute` trên dashboard             | —                   | Đã xoá code đọc GPIO13                                                                        |
| 12  | ~~Điện trở 10kΩ + 20kΩ~~          | Bỏ (2026-11-16) — MQ-2 AO nối thẳng GPIO32                       | —                   | `MQ2_DIVIDER = 1.0`                                                                           |
| 13  | Nguồn 5V/2A, breadboard, dây      | Cấp nguồn                                                        | —                   | MQ-2 tiêu thụ ≈ 150 mA. ⚙ Cấp qua USB làm board tự reset khi bật Wi-Fi → dùng 5 V/2 A vào VIN |
| 14  | Hộp nhựa có khe thông gió         | Đóng gói trạm                                                    | —                   | YL-83 đặt ngoài trời, DHT22 đặt trong vỏ che nắng                                             |

**Sơ đồ chân** (theo `firmware/src/config.py`; checklist cấp điện ở `firmware/README.md`):

| Thiết bị                 | Chân thiết bị               | Chân ESP32                                        |
| ------------------------ | --------------------------- | ------------------------------------------------- |
| I2C bus (BMP280, BH1750) | SDA / SCL                   | GPIO21 / GPIO22                                   |
| DHT22                    | DATA                        | GPIO4 (pull-up 10kΩ)                              |
| YL-83                    | VCC / AO / DO               | GPIO18 (cấp nguồn khi đọc) / GPIO34 / GPIO35      |
| MQ-2                     | AO (nối thẳng) / DO         | GPIO32 / GPIO33                                   |
| Buzzer                   | +                           | GPIO25                                            |
| LED xanh / đỏ            | Anode                       | GPIO26 / GPIO14                                   |
| TFT ST7735S              | CS / A0 / SDA / SCK / RESET | GPIO5 / GPIO16 (RX2) / GPIO17 (TX2) / GPIO19 / EN |

- [x] Sơ đồ đấu dây draw.io (thay Fritzing/KiCad): `docs/hardware/wiring.drawio` (2 trang: cảm biến / cảnh báo), sinh bằng `docs/hardware/gen_wiring_drawio.py` (sau đó sửa tay tại chỗ, không sinh lại đè), xuất `wiring-1.png`, `wiring-2.png`; checklist trước khi cấp điện ở `firmware/README.md`.
- [x] MQ-2 AO **nối thẳng GPIO32**, bỏ cầu phân áp 10 kΩ/20 kΩ (2026-11-16, `MQ2_DIVIDER = 1.0`). ADC 11 dB bão hoà ≈ 3,3 V; AO > 3,3 V khi nồng độ rất cao → `FAULT_SATURATED`. Đã đo (sau khi sửa dây AO → GPIO32): sạch ≈ 360–440 mV, gas bật lửa 2868 mV (≈ 5170 ppm) → cấp 3.
- [x] Quét I2C tự động lúc khởi động (log `[SENS] I2C [...] BMP280:1 BH1750:1`). [ ] ⚙ Chụp ảnh màn TFT hiển thị đúng màu/hướng.
- [x] Hiệu chuẩn MQ-2 có sẵn trong firmware: lệnh `calibrate` đo `R0` trong không khí sạch (`Rs/R0 ≈ 9.83`), `ppm = 574.25 · (Rs/R0)^−2.222`. [ ] ⚙ Chạy sau burn-in, đo lại `MQ2_RL_KOHM` trên module.
- [x] Hiệu chuẩn YL-83 theo số đo thật (2026-11-16, sau khi sửa dây module LM393 — trước đó cắm sai → AO kẹt ≈ 1,2 V cả khô lẫn ướt): tấm khô 3134 mV (trần ADC), vài giọt nước 2761–2964 mV → khô ≥ 3130 (firmware, chỉ hiện TFT; máy chủ dùng 3100 từ 2026-12-16 vì khô dao động 3127–3134 trên mạch in), mưa phùn 2600–3129, mưa vừa 2000–2599, mưa to < 2000 mV; giữ mức mưa 3 lần đọc. [ ] ⚙ Thử ướt nửa tấm / cả tấm để chốt mưa vừa/to, ghi bảng hiệu chuẩn vào báo cáo.
- [ ] ⚙ Test riêng từng cảm biến và ghi kết quả vào báo cáo.
- [ ] ⚙ **Burn-in MQ-2 24–48 giờ** trước khi hiệu chuẩn.
- [ ] ⚙ So sánh nhiệt độ DHT22 và BMP280 (dashboard có cả hai trường), đối chiếu nhiệt kế tham chiếu nếu có.
- [ ] ⚙ Nguồn 5 V/2 A vào VIN (cấp USB làm board reset khi bật Wi-Fi và mất MQTT ≈ 15–20 s sau mỗi lần báo động cấp 3).
- [ ] ⚙ Lắp ráp vào hộp, chụp ảnh thực tế cho báo cáo.

#### 2.2.2 Firmware — Nền tảng & Truyền thông
**Nền tảng:** **MicroPython** (bản ESP32_GENERIC chính thức, nạp bằng `esptool`). Chỉ dùng module có sẵn của MicroPython (`machine`,
`network`, `dht`, `framebuf`, `ntptime`, `_thread`, `json`, `socket`); driver BMP280, BH1750, ST7735 và MQTT client **tự viết bằng
Python**. Nạp code bằng `python firmware/deploy.py --port COM3` (mpremote) hoặc Thonny.

- [x] `deploy.py`: biên dịch `.mpy` (mpy-cross) + chép `firmware/src/` lên board; xem log bằng `python -m mpremote connect COM3 repl`.
- [x] `config.py` (pin, ngưỡng, chu kỳ) tách khỏi `credentials.py` (Wi-Fi/MQTT, gitignore).
- [x] Wi-Fi tự kết nối lại; MQTT keep-alive 15 s, backoff 2 → 30 s. ~~WiFiManager/captive portal~~ không làm (tuỳ chọn).
- [x] NTP (`pool.ntp.org`, `time.google.com`, `vn.pool.ntp.org`, GMT+7), khởi động lại SNTP khi Wi-Fi vừa lên (có giờ sau ≈ 20 s).
- [x] Watchdog `machine.WDT` 30 s; luồng mạng không báo nhịp > 60 s (`NET_STALL_MS`) thì ngừng feed WDT → board tự reset.
- [x] Hai luồng: **luồng chính** đọc cảm biến 1 s (DHT22 2 s, YL-83 10 s), độ dốc ppm, luật 4 cấp, còi/LED, màn hình — không phụ thuộc mạng; **luồng mạng** (`_thread`, `net.py`): Wi-Fi, NTP, MQTT, đệm offline, OTA. Giao tiếp qua hàng đợi có khoá (`_thread.allocate_lock`, `OUTBOX_MAX = 20`).
  - ⚠️ **Rủi ro heap IDF:** heap GC lớn làm Wi-Fi thiếu bộ nhớ → giữ `GC_THRESHOLD` / stack luồng 8 KB, theo dõi `idf_free_heap`
- [x] Telemetry 5 s (`TELEMETRY_PERIOD_MS = 5000`, cấu hình được qua `telemetry_ms`), 1 s khi đang có cảnh báo.
- [x] Đệm offline: file trên flash (LittleFS), vòng đệm 2000 bản ghi, gửi bù khi kết nối lại (tối đa 200 bản/lượt); `seq` lưu `/seq.txt` để chống trùng.
- [x] Subscribe `cmd`, `config`, `forecast`; kiểm tra hợp lệ (th1 < th2 < th3, dải giá trị), lưu `/config.json`, gửi `ack` (`ok:false` khi từ chối).
- [x] `status` mỗi 60 s: RSSI, uptime, free heap, số lần reconnect, bản ghi chờ gửi, fw, `config_ver`.
- [x] OTA qua HTTP: `cmd: ota` + `url` manifest (`ota.py`, gói tạo bằng `deploy.py`); API `POST /api/devices/{id}/cmd {"cmd":"ota","url":...}`. [ ] ⚙ Thử OTA trên board.

#### 2.2.3 Firmware — Đọc & Tiền xử lý Cảm biến
- [x] Driver từng cảm biến, xử lý lỗi (NaN, timeout I2C) và cờ `sensor_ok` (dht/bmp/bh/rain/gas).
- [x] Lọc median (cửa sổ 5) rồi EWMA.
- [x] ADC: `ADC.read_uv()` (hiệu chỉnh eFuse), suy giảm 11 dB, trung bình 16 mẫu.
- [x] MQ-2: `Rs = RL·(Vc − Vout)/Vout`, `Rs/R0`, ppm; warm-up 60 s (`warming_up`, chưa cảnh báo).
- [x] YL-83: ADC → `rain_level` 0–3 (chỉ để hiện trên TFT), cấp nguồn qua GPIO18 chỉ khi đọc. Máy chủ **không** dùng `rain_level` của board: tính lại từ `rain_raw` lúc nhận (`backend/app/mqtt/ingest.py`, ngưỡng `RAIN_MV_*`); mức board khác thì lưu ở `extra.rain_level_board`.
- [x] Áp suất quy về mực nước biển (`pressure_msl`, độ cao 8 m), so được với `pressure_msl` của Open-Meteo.
- [x] Đại lượng dẫn xuất: điểm sương, heat index.

#### 2.2.4 Firmware — Hiển thị cục bộ (TFT 1.8" ST7735, `display.py`)
- [x] Trang 1: T / H / P / Lux / Rain. Trang 2: Gas ppm, cấp cảnh báo. Trang 3: dự báo nhận từ cloud (`summary` của topic `forecast`).
- [x] Trạng thái Wi-Fi/MQTT ở dòng tiêu đề, đồng hồ + fw + số trang ở dòng cuối; cấp ≥ 2 luôn ưu tiên trang cảnh báo.

#### 2.2.5 MQTT (chi tiết và payload chuẩn: `docs/architecture/mqtt.md`)
Tiền tố: `vku/aiot/{device_id}/...` (`device_id = station01`). Broker trên máy phát triển: cổng host `11883`
(`MQTT_HOST_PORT` trong `.env`, vì Mosquitto Windows chiếm 1883); trong Docker vẫn là 1883.

| Topic           | Chiều        | QoS     | Retain | Nội dung                                                       |
| --------------- | ------------ | ------- | ------ | -------------------------------------------------------------- |
| `.../telemetry` | Edge → Cloud | 0*      | ❌     | Dữ liệu cảm biến + kết quả edge AI, 5 s (1 s khi cấp ≥ 1)      |
| `.../alert`     | Edge → Cloud | 0*      | ❌     | Sự kiện khí/khói (khi đổi cấp), `sensor_fault`, `test`         |
| `.../status`    | Edge → Cloud | 1 (LWT) | ✅     | `online` + RSSI, uptime, heap; LWT `{"state":"offline"}`       |
| `.../forecast`  | Cloud → Edge | 1       | ✅     | Dự báo 1h/3h/6h + `summary` cho màn TFT + `rain_source`        |
| `.../cmd`       | Cloud → Edge | 1       | ❌     | `mute`, `test_alarm`, `calibrate`, `reboot`, `escalate`, `ota` |
| `.../config`    | Cloud → Edge | 1       | ✅     | Ngưỡng luật, chu kỳ gửi, R0, `version`                         |
| `.../ack`       | Edge → Cloud | 0*      | ❌     | Xác nhận đã nhận/áp dụng cmd/config                            |

\* MQTT client tự viết trên ESP32 chỉ publish QoS 0; "ít nhất một lần" bảo đảm ở tầng ứng dụng bằng `seq` + đệm offline +
gửi bù, backend chống trùng theo `(device_id, ts, seq)`. Backend và `tools/load_test.py` dùng QoS 1 thật.
~~`.../nowcast`~~ đã bỏ (2026-11-13).

```json
// telemetry
{"device_id":"station01","ts":1762671600,"seq":10234,
 "temp_dht":29.4,"hum":78.2,"temp_bmp":29.9,"pressure":1008.6,"pressure_msl":1009.5,
 "lux":15230,"dew_point":25.1,"heat_index":34.2,"rain_raw":3810,"rain_level":0,
 "gas_raw":812,"gas_rs_r0":7.9,"gas_ppm":210,"gas_slope":0.4,
 "edge_risk":0,"warming_up":false,
 "sensor_ok":{"dht":true,"bmp":true,"bh":true,"rain":true,"gas":true},
 "fw":"2.1.0"}
```
```json
// alert
{"device_id":"station01","ts":1762671620,"seq":10240,"type":"gas",
 "level":2,"prev_level":1,"level_name":"warning","cause":["gas_ppm>300","slope_high","gas_ppm>1000"],
 "gas_ppm":1350,"edge_level":2,
 "action":["led_red_blink","buzzer_intermittent","fan_on"],"edge_latency_ms":3}
```
Giá trị lỗi gửi `null`; `ts = 0` khi ESP32 chưa có NTP (backend thay bằng giờ nhận nếu `ts` < 2020).

- [x] Mosquitto (Docker, `eclipse-mosquitto:2.0.20`), xác thực username/password, ACL theo thiết bị (thiết bị chỉ ghi topic của chính nó).
- [x] LWT: topic `.../status`, payload `{"state":"offline"}`, retain.
- [x] TLS cổng 8883: `broker/mosquitto/gen_certs.py`, firmware đặt `MQTT_CA_FILE`/`MQTT_PORT = 8883` trong `credentials.py`. [ ] ⚙ Chạy thử TLS trên board.
- [x] ~~`tools/simulator.py`~~ — đã bỏ (2026-11-11): đề tài chỉ dùng số liệu đo thật.

#### 2.2.6 Backend Cloud (`backend/`)
**Stack:** Python 3.11+, FastAPI, paho-mqtt, SQLAlchemy 2 + Alembic, PostgreSQL 16 + TimescaleDB 2.17 (Docker) hoặc SQLite (dev), Pydantic v2, APScheduler, gọi trực tiếp HTTP API của Telegram, SMTP, Docker Compose.

**Cơ sở dữ liệu** (`app/db/models.py`):
- [x] `devices` (id, name, location, lat, lon, altitude, fw, last_seen, status…).
- [x] `telemetry` (hypertable theo `ts`): toàn bộ trường payload + `extra` (giá trị bị loại).
- [x] `alerts` (id, device_id, ts, type, level, prev_level, cause, source = edge/cloud, acknowledged_by, ack_ts…).
- [x] `forecasts` (device_id, created_at, horizon, target, value, lower, upper, model_ver, source); target mưa: `rain_prob` (hiển thị), `rain_ens`, `rain_ml` (so sánh).
- [x] `google_rain_obs` (entered_at, valid_at, google_pct, features, entered_by): số Google nhập tay + đặc trưng ensemble chụp lúc nhập.
- [x] `device_configs`, `commands`, `model_registry`, `notifications`.
- [x] Alembic: `0001_initial` (bảng + hypertable + continuous aggregate 1 phút / 10 phút / 1 giờ + retention dữ liệu thô 90 ngày trên TimescaleDB), `0002_drop_nowcasts` (bỏ bảng `nowcasts`), `0003_google_rain_obs`, `0004_drop_gas_model_cols` (bỏ `telemetry.edge_score/model_ver`, `alerts.score`, `devices.model_ver` của mô hình khí đã bỏ; chạy lại được, không lỗi khi cột đã không có).

**Ingestion** (`app/mqtt/ingest.py`):
- [x] Subscribe `vku/aiot/+/telemetry|alert|status|ack`.
- [x] Validate Pydantic, loại giá trị ngoài dải vật lý (T −10..60 °C, P 900..1100 hPa, RH 0..100 %…) → lưu vào `extra.rejected`.
- [x] Chống trùng theo `(device_id, ts, seq)`; bỏ qua bản tin rỗng (xoá retained) thay vì tạo thiết bị ma.
- [x] Ghi DB theo lô, đẩy WebSocket (`services/hub.py`).
- [x] Cập nhật `last_seen`; > 60 s không có dữ liệu hoặc nhận LWT → offline + alert `device_offline`.

**Alert service** (`app/services/alert_service.py`):
- [x] Lưu alert từ edge + **xác nhận/leo thang** ở cloud (chạy mỗi 30 s): xu hướng ppm 10 phút so với 60 phút trước; cloud leo thang thì gửi `cmd: escalate` xuống edge.
- [x] Thông báo theo cấp: cấp 1 chỉ ghi log + dashboard; cấp 2 Telegram; cấp 3 Telegram + Email, nhắc lại tới khi khí về cấp 0 hoặc có người ack (`test` không gửi, không nhắc; `sensor_fault` không nhắc). Tin viết bằng câu dễ hiểu, không hiện mã kỹ thuật (2026-12-24). Đợt khí đã lên cấp 2–3 thì khi về cấp 0 luôn gửi tin "ĐÃ AN TOÀN", kể cả khi hạ dần qua cấp 1.
- [x] Cooldown chống spam, bảng `notifications` lưu lịch sử gửi.
- [x] Ack từ dashboard (`POST /api/alerts/{id}/ack`) và nút inline "Đã tiếp nhận" trên Telegram.

**Forecast service** (`app/services/forecast_service.py` + `ml/src/forecast_infer.py`):
- [x] APScheduler mỗi 10 phút (`FORECAST_EVERY_MIN`): lấy dữ liệu, tạo feature, gọi model, lưu `forecasts`, publish `.../forecast`.
- [x] Nạp model active từ `ml/models/registry.json` (joblib + JSON), suy luận bằng LightGBM; backend cài `pip install -e ml` (image có `libgomp1`).
- [x] Đầu vào dự báo (2026-12-16): **số đo trạm** của lượt chạy liên tục hiện tại (`STATION_RUN_GAP_MIN = 10`, tối đa `STATION_INPUT_HOURS = 72`), trung bình theo giờ → `features.station_to_canonical` (nắng = lux/110 so với trời quang; giờ có mưa khi YL-83 ướt ≥ `RAIN_WET_MIN_MINUTES = 2` phút). Trạm im lặng > `STATION_FRESH_MIN` thì không dự báo nhiệt/ẩm. Không đặt số giờ tối thiểu: lượt chạy < 24 h thì đặc trưng trễ được điền. Khoảng tin cậy; kẹp độ ẩm [0, 100].
- [x] Targets: `temp`, `hum` (1/3/6 h) + xác suất mưa 1/3/6 h — **không** dự báo áp suất. Mưa: 1.7.
- [x] Tin tóm tắt thời tiết 6h sáng (cron).

**REST API & WebSocket** (`app/api/routes.py`, `app/api/ws.py`, tiền tố `/api`):
- [x] `POST /api/auth/token` (JWT), `GET /api/health`
- [x] `GET /api/devices`, `GET /api/devices/{id}`, `DELETE /api/devices/{id}`
- [x] `PUT /api/devices/{id}/config` (publish `config`), `GET /api/devices/{id}/configs`
- [x] `POST /api/devices/{id}/cmd` (`mute`, `test_alarm`, `calibrate`, `reboot`, `escalate`, `ota`), `GET /api/devices/{id}/commands`
- [x] `GET /api/sensors/{id}` — tình trạng từng cảm biến (ok / chập chờn / lỗi / mất dữ liệu / trạm offline)
- [x] `GET /api/telemetry?device_id&from&to&resolution`, `GET /api/telemetry/latest`, `GET /api/export.csv`
- [x] `GET /api/alerts?level&from&to`, `POST /api/alerts/{id}/ack`
- [x] `GET /api/forecast/{device_id}`, `POST /api/forecast/{device_id}/run`
- [x] `POST /api/rain/google` (nhập số Google), `GET /api/rain/google` (so sánh + % giờ lệch ≤ 10), `POST /api/rain/calibrate` (học lại hiệu chỉnh)
- [x] `GET /api/models`
- [x] `WS /ws/live` đẩy telemetry và alert realtime.
- [x] JWT cho các API ghi; Swagger tại `/docs`.

#### 2.2.7 Dashboard & Thông báo
**Dashboard** (Streamlit, `dashboard/app.py`):
- [x] **Tổng quan:** thẻ giá trị hiện tại (T, H, P, Lux, Rain, Gas), banner cấp cảnh báo (riêng trạng thái offline / MQ-2 lỗi / thử còi / làm nóng), online/offline, RSSI, khung **Tình trạng cảm biến**; làm mới 2 s.
- [x] **Biểu đồ** từng đại lượng (1h / 24h / 7 ngày), tải CSV.
- [x] **Dự báo:** thực tế vs dự báo, khoảng tin cậy, xác suất mưa từng giờ +1/+3/+6 (thẻ ghi số ensemble và phần điều chỉnh của trạm), bảng sai số so với số đo trạm, khung **"Xác suất mưa so với Google"**: form nhập 5 ô Google, bảng Google vs hệ thống, % số giờ lệch ≤ 10, nút **Học lại hiệu chỉnh** (≥ 40 giờ).
- [x] **Cảnh báo:** timeline, lọc theo cấp, nút ack, nguồn edge/cloud.
- [x] **Thiết bị:** thông tin trạm, nút `test_alarm`, `mute`, `reboot`, gửi thời tiết lên Telegram (bỏ form ngưỡng, nút `calibrate`, lịch sử config/lệnh ngày 2026-12-24; API và firmware giữ nguyên).
- [x] ~~**Mô hình**, **Bằng chứng**~~: bỏ khỏi dashboard ngày 2026-12-24 (người dùng yêu cầu), còn 5 trang; số liệu vẫn ở `docs/report/results_forecast.md` và `docs/evidence/google_check/`.
- [x] URL `?page=` / `?device=`, giờ địa phương, trục 24h; dùng được trên điện thoại (layout Streamlit).
- [x] Giao diện theo phong cách dashboard bản giữa kỳ: thanh trên cùng, nút phân đoạn, thẻ số đo viền màu, panel bo góc, sáng/tối (`.streamlit/config.toml`, `dashboard/theme.py`).

**Thông báo** (`backend/app/services/notifier.py`):
- [x] Telegram bot: `TELEGRAM_TOKEN`, `TELEGRAM_CHAT_ID` trong `.env`. [ ] ⚙ Tạo bot thật (BotFather) và điền `chat_id`.
- [x] Mẫu tin theo cấp (emoji, giá trị, thời gian, vị trí, link dashboard); nút inline "Đã tiếp nhận" gọi ack; tin tóm tắt thời tiết 6h sáng.
- [x] Email SMTP cho cấp 3 (`SMTP_*`, `ALERT_EMAIL_TO`).

#### 2.2.8 Top-level — Docker Compose
- [x] `docker-compose.yml`: `mosquitto` (tự sinh passwd từ env), `db` (TimescaleDB 2.17 / PG16), `backend` (API + ingest + scheduler, chạy `alembic upgrade head`; volume `backend-data` giữ hiệu chỉnh mưa), `dashboard`, `grafana` (profile `monitoring`); healthcheck; cổng host đổi được (`MQTT_HOST_PORT`, `API_HOST_PORT`, `DASHBOARD_HOST_PORT`, `DB_HOST_PORT`, `GRAFANA_HOST_PORT`).
- [x] README liệt kê biến môi trường (`.env` tuỳ chọn, mặc định trong `backend/app/core/config.py`, `docker-compose.yml`); cài đặt từ đầu ≤ 10 bước (Docker hoặc chạy trực tiếp với SQLite).

---

### 2.3 Kiểm thử Chức năng — tổng **115 test pass** (2026-12-18)

#### Unit Tests (pytest)
- [x] `ml/tests/` — **29 test**: lưu/nạp joblib, Holt-Winters ≡ statsmodels, feature không rò rỉ, hysteresis/debounce, luật edge ≡ firmware, chọn ngưỡng F1, bảng Markdown, ensemble mưa (tách mô hình, tỉ lệ phương án bỏ thành viên thiếu số liệu, cấu hình mặc định, điều chỉnh trạm ≤ 10, học hiệu chỉnh theo Google, ánh xạ đẳng biến khi phi tuyến, cần ≥ 40 giờ).
- [x] `firmware/tests/` — **37 test**: đồng bộ NTP sau mỗi lần khởi động và mỗi giờ (fw 2.1.2), filter, MQ-2 đứng yên không phải lỗi, keepalive ping khi gửi dày, luật 4 cấp (không mô hình), alert manager, driver BMP280, đệm offline, toàn luồng trạm với schema backend, MQTT client với broker tối giản + Mosquitto thật, mpy-cross biên dịch mọi module, không còn file C/C++.
- [x] `dashboard/tests/` — **17 test** (24/12): 5 trang + ack + gửi config + khung mưa so với Google + nhãn riêng cho tin mất/có lại kết nối trên API giả (`streamlit.testing.AppTest`, fixture chụp từ trạm thật bằng `capture_fixture.py`).

#### Integration Tests
- [x] `backend/tests/` — **37 test**: schema, ingest, mức mưa tính từ `rain_raw`, dự báo từ lượt chạy trạm, xung mưa ngắn, chống trùng, cảnh báo (cấp, cooldown, leo thang, `test`), forecast (mưa từ ensemble, YL-83 ướt cộng điểm, dự phòng LightGBM khi ensemble lỗi, nhập số Google → học lại hiệu chỉnh), API, integration Mosquitto thật → ingest → DB → API (gửi bù, cmd, LWT). Thêm 2026-12-17: dự báo khi BMP280 cháy (DHT22 + áp suất khí hậu), giữ áp suất thật khi đủ, dự báo theo Open-Meteo, tin tóm tắt Telegram, nút gửi thời tiết, báo mất/có lại kết nối đúng 1 lần, ghi thời gian mất bằng giây/phút, mất quá 10 phút báo hết pin/rút nguồn đúng 1 lần. Thêm 2026-12-18: trạm không gửi số vẫn dự báo nhiệt/ẩm từ số Open-Meteo (không dùng giờ tương lai).
- [x] Load test (`tools/load_test.py`): 20 và 50 thiết bị × 1 msg/s, QoS 1 → mất gói **0 %**, P95 broker ≈ 2 ms (local) / 3.4 ms (Docker + TimescaleDB), CPU backend ≈ 10 % (Docker). Kết quả: `docs/report/results_load_*.md`.
- [x] Độ trễ đo thật trạm → server: trung vị 1,47 s, P95 2,33 s (86 bản tin).

#### Coverage Targets
- [x] Mọi thay đổi code chạy lại đủ 4 bộ test (lệnh ở Nguyên tắc 3) — 0 fail.
- [x] Corner cases: mất ensemble/Open-Meteo, YL-83 ướt, giá trị ngoài dải, bản tin trùng/rỗng, `ts = 0`, cấu hình không hợp lệ, bản tin firmware cũ còn `edge_score`/`model_ver` (bỏ qua).

---

### 2.4 Build & Nạp

- [x] Cloud: `docker compose up -d --build` → 4 container healthy (Docker Desktop, Windows 11/WSL2).
- [ ] Build lại backend + dashboard sau đợt 9 (bảng `google_rain_obs`, volume `backend-data`):
  ```bash
  docker compose up -d --build backend dashboard
  ```
- [ ] Chạy lại `docker compose up -d --build` sau khi đổi lệnh sinh passwd của container mosquitto sang Python.
- [x] Firmware — giá trị hiện tại trong `firmware/src/config.py`:
  ```python
  TELEMETRY_PERIOD_MS = 5000
  RAIN_MV_DRY, RAIN_MV_DRIZZLE, RAIN_MV_MODERATE = 3130, 2600, 2000
  MQ2_DIVIDER = 1.0
  ```
- [ ] ⚙ Nạp firmware: `python firmware/deploy.py --port COM3` (lỗi truyền → chép từng file bằng `mpremote fs cp`; hoặc đặt `telemetry_ms = 5000` ở trang Thiết bị khi trạm online).
- [ ] ⚙ Kiểm tra sau khi nạp:
  - [ ] Log `[SENS]` đủ 5 cảm biến, `sensor_ok` toàn `true`
  - [ ] Màn TFT đúng màu/hướng, 3 trang
  - [ ] Telemetry vào DB mỗi 5 s, `idf_free_heap` ổn định

---

### 2.5 Triển khai Hiện trường

- [x] Trạm thật chạy trong nhà, gửi dữ liệu vào DB (Wi-Fi = Mobile Hotspot laptop, MQTT `192.168.137.1:11883`).
- [ ] ⚙ Vị trí đặt: nơi thoáng, không bị mái che chắn mưa, tránh phản xạ nhiệt từ tường bê tông và máy lạnh. Tấm YL-83 nghiêng 30–45°.
- [ ] ⚙ Sau khi làm hộp bảo vệ mạch, đặt ngoài trời **một đêm** → ghi bảng sai số dự báo so với số đo (trang Dự báo) vào báo cáo. Không thu dữ liệu ngoài trời dài ngày.
- [ ] ⚙ Burn-in MQ-2 24–48 h → lệnh `calibrate` (đo R0).
- [ ] ⚙ Kiểm tra kết quả:
  - [ ] Chạy liên tục ≥ 72 giờ: heap, số lần reconnect, watchdog reset
  - [ ] 0 lần reset do nguồn (5 V/2 A vào VIN)

---

### 2.6 Sign-off — Kiểm thử Hệ thống (⚙ cần trạm thật)

- [ ] **Độ trễ cảnh báo** tại edge (xả gas → còi) và end-to-end (→ Telegram), P50/P95
  - [ ] Target: edge **< 1 s**, end-to-end **< 5 s**
- [ ] **Mất Wi-Fi**: edge vẫn cảnh báo, đệm offline, gửi bù đúng
  - [ ] Target: **0** bản ghi mất / trùng
- [ ] **Mất broker**: LWT và trạng thái offline trên dashboard.
- [ ] **Báo động giả**: hơi nước, cồn (MQ-2 nhạy chéo), nước hoa → tỉ lệ false positive.
- [ ] Bảng kết quả trong báo cáo:
  - [x] Bảng metric dự báo (các mô hình × các horizon)
  - [ ] Bảng metric luật cảnh báo (Recall, báo động giả) — chờ thí nghiệm khí có nhãn
  - [ ] Bảng độ trễ (edge, end-to-end, P50/P95) — có sẵn độ trễ broker từ load test
  - [ ] Tài nguyên edge: flash, RAM, thời gian một bước luật, công suất
  - [ ] Xác suất mưa so với Google (1.7)

**Definition of Done:**
- [ ] ⚙ Trạm đọc đủ 5 loại cảm biến, gửi MQTT ổn định ≥ 72 giờ (còn vấn đề nguồn USB).
- [x] Cảnh báo khí/khói 4 cấp chạy **tại edge kể cả khi mất mạng**, có hysteresis/debounce, tắt còi từ xa (mute) — kiểm chứng bằng pytest và gas bật lửa trên trạm thật.
- [x] Cloud lưu dữ liệu, xác nhận/leo thang cảnh báo, gửi Telegram/Email.
- [x] Dự báo 1h/3h/6h chạy tự động, có bảng so sánh, vượt baseline persistence.
- [x] Dashboard hiển thị realtime, lịch sử, dự báo, cảnh báo, chỉnh cấu hình thiết bị.
- [ ] ⚙ Số liệu chứng minh lợi ích hybrid edge–cloud (độ trễ, chạy offline, độ chính xác luật cảnh báo).
- [x] Mô hình dùng thư viện chuẩn (scikit-learn, LightGBM, statsmodels, PyTorch), phiên bản ghim; số liệu so sánh chạy lại được bằng `python -m aiot_ml.train_forecast`.
- [x] Toàn bộ mã nguồn bằng Python (firmware MicroPython), 0 file C/C++/JS/shell (có test kiểm tra).
- [x] `docker compose up` dựng lại toàn bộ backend; README đầy đủ.
- [ ] ⚙ Báo cáo (GVHD), slide và video demo hoàn chỉnh.
- [x] Mọi tài liệu, sơ đồ, báo cáo, slide đồng bộ với code (Nguyên tắc 3).

---

### 2.7 Tích hợp Mở rộng

- [x] Grafana (profile `monitoring`): datasource TimescaleDB + dashboard `grafana/dashboards/vku_aiot.json` (đã kiểm tra kết nối DB).
- [x] Bot Telegram thật `@vku_aiot_station_bot` + `chat_id` (2026-12-17): cảnh báo khí, mất/có lại kết nối, tóm tắt 3 giờ/lần, nút "Đã tiếp nhận" để ack, nút gửi thời tiết trên dashboard.
- [x] Link công khai Cloudflare quick tunnel → container `guest` (2026-12-17) (trang Bằng chứng đã bỏ 24/12).
- [ ] (Tuỳ chọn) VPS / Oracle Cloud / Raspberry Pi; HiveMQ/EMQX Cloud để demo từ xa.
- [ ] (Hướng phát triển) MQ-5/MQ-135, relay/quạt hút.

---

### 2.8 Báo cáo, Slide & Bảo vệ (`docs/report/`)

- ~~`bao_cao.md` → `bao_cao.docx` (6 chương, phụ lục A chạy lại kết quả, phụ lục B kịch bản demo)~~ — **người dùng đã xoá
  2026-11-27**; còn lại slide + tài liệu trong `docs/`. Kết quả đo/thực nghiệm ghi vào `docs/report/results_*.md` và `task.md`.
- [x] Họ tên, MSSV hai thành viên ở README, slide. [ ] ⚙ Điền GVHD vào slide (trang bìa).
- [x] Slide bảo vệ `docs/report/VKU_SLIDE_Newbie.pptx` (template VKU, 10 trang: bìa, giới thiệu, thành viên, sơ đồ hệ thống, 2 trang sơ đồ chân, 3 trang so sánh mô hình theo số liệu **bài báo đã công bố**, tài liệu tham khảo); số liệu trang 7–9 trích nguyên văn từ Dong 2026, Darmawan 2023, Ke 2017 (LightGBM), Yu 2021.
  - [x] 2026-11-27: trang 7–9 dùng **ảnh chụp bảng gốc** từ PDF bài báo (300 dpi): Dong Table I–II; Darmawan Table V + Fig. 7–8 (bảng RMSE theo ngày) + dòng RMSE trung bình nêu trong bài; Ke Table 2–3; Yu Table 2. PDF gốc ở `docs/*.pdf`. Bản cũ `VKU-SLIDE.pptx` đã xoá theo yêu cầu người dùng; slide hiện tại là `VKU_SLIDE_Newbie.pptx`.
- [ ] ⚙ Chụp lại ảnh 6 trang dashboard + Grafana từ dữ liệu trạm thật cho báo cáo.
- [ ] ⚙ Quay video demo trên trạm thật: dashboard đang chạy → đưa bật lửa gas lại gần → LED/còi đổi cấp → Telegram nhận tin → bấm ack → rút Wi-Fi để chứng minh edge vẫn cảnh báo.
- [ ] **Bảo vệ đồ án!** 🎯

---

## Timeline Ước Tính (10 tuần)

| Tuần | Phase | Công việc | Trạng thái (2026-11-19) | Rủi ro kiểm soát |
|------|-------|-----------|-------------------------|------------------|
| 1 | 1.1, 2.2.1 | Mua MQ-2 và linh kiện phụ, test từng cảm biến, I2C scan, dựng repo, Docker Mosquitto | ✅ Repo + broker; ⚙ test cảm biến | Thấp |
| 2 | 2.2.2–2.2.5 | Firmware: đọc + lọc + MQTT telemetry + NTP + LWT. Burn-in MQ-2 | ✅ Trạm gửi dữ liệu thật; ⚙ burn-in | Trung bình (heap IDF) |
| 3 | 1.2, 2.2.6 | Backend: ingest + DB + API. Open-Meteo. Pipeline ML nền tảng + unit test | ✅ | Thấp |
| 4 | 1.8, 2.2.1 | Hiệu chuẩn MQ-2 và YL-83. Luật đa cấp + còi/LED. Đệm offline. ~~CART/RF~~ (bỏ) | ✅ Phần mềm + dây đã sửa | Cao (cắm sai dây — đã gặp) |
| 5 | 1.8, 1.11 | Thí nghiệm khí có gán nhãn để đánh giá luật; luật firmware ≡ bản Python tham chiếu. ~~Mô hình khí edge~~ (bỏ 2026-11-27) | ✅ Kiểm tra tương đương; ⚙ thí nghiệm khí | Cao (thí nghiệm gas cần an toàn) |
| 6 | 1.3–1.5 | EDA và feature. Holt-Winters, GBDT (MSE, log-loss). Baseline + GBDT trên Open-Meteo | ✅ | Thấp |
| 7 | 1.4, 2.2.6 | ~~Isolation Forest + CUSUM~~ (bỏ). GRU (PyTorch) đối chứng. Forecast service + publish `forecast` | ✅ | Thấp |
| 8 | 2.2.7 | Dashboard + Telegram + alert service (leo thang, ack). Màn TFT | ✅; ⚙ bot Telegram thật | Thấp |
| 9 | 1.7, 2.3, 2.6 | Kiểm thử (unit, integration, load, 72 h, mất mạng, báo động giả). Xác suất mưa theo Google | ✅ Unit/integration/load; ⚠️ mưa chờ số Google; ⚙ phần cứng | Cao (phụ thuộc trạm thật) |
| 10 | 2.8 | Báo cáo, slide, video demo, đóng hộp hoàn thiện | ⚠️ Slide xong (báo cáo đã xoá); ⚙ video, đóng hộp, GVHD | Trung bình |
| **Buffer** | — | Dự phòng sửa phần cứng (nguồn, dây), thu dữ liệu khí | — | Bắt buộc |

> ⚠️ Phần mềm vượt tiến độ; phần còn lại phụ thuộc phần cứng và người làm (thí nghiệm khí, nguồn 5 V/2 A, đêm ngoài trời, số Google, video).

---

## Metrics Mục Tiêu

> **Cập nhật 2026-12-17:** mô hình huấn luyện lại (bỏ áp suất, thêm Open-Meteo Previous Runs), số đo trên tập test 2026; giám sát so với Google theo lượt pin, cộng dồn, ≥ 4 ngày.

### KPI Đề tài

| Hạng mục | Config | Current (đã đo) | Target | Pass Criterion trung gian |
|----------|--------|-----------------|--------|---------------------------|
| **Độ trễ cảnh báo tại edge** (vượt ngưỡng → còi) | rule, debounce 3 | ⚙ chờ đo (trường `edge_latency_ms`) | < 1 s | — |
| **Độ trễ end-to-end** (cảm biến → Telegram) | trạm QoS 0 + seq, cấp 2–3 | ⚙ chờ đo (trạm → server: P95 2,33 s) | < 5 s | — |
| **Tỉ lệ mất gói MQTT** | QoS 1, 50 thiết bị × 1 msg/s | **0 %** | < 1 % | — |
| **MAE nhiệt độ 1h** | GBDT, test 2026 | **0,358 °C** | < 1,0 °C | — |
| **MAE độ ẩm 1h** | GBDT, test 2026 | **2,186 %RH** | < 5 %RH | — |
| **F1 mưa / không mưa 3h** | GBDT, test 2026 | **0,845** | > 0,75 | — |
| **Xác suất mưa lệch Google** (cùng giờ) | Ensemble ≥ 1 mm + hiệu chỉnh | 62 giờ nhập: lệch TB **8,84**, 64,5 % giờ ≤ 10; giám sát cộng dồn 9,56 điểm (2/4 ngày) | ≤ 10 điểm % | ≥ 4 ngày; học lại khi ≥ 3 ngày |
| **Sai số nhiệt / ẩm so với Google** (cộng dồn lượt pin) | DHT22 trong vỏ + GBDT | nhiệt **11,34 % ❌**, ẩm 4,87 % (1/4 ngày) | < 10 %, ≥ 4 ngày | — |
| **Recall cảnh báo khí cấp ≥ 2** | luật 4 cấp | ⚙ chờ thí nghiệm khí có nhãn | ≥ 0,95 (ưu tiên không bỏ sót) | — |
| **Chạy liên tục không treo** | WDT 30 s | ⚙ chờ chạy trạm | ≥ 72 giờ | — |

> ⚠️ Chỉ tiêu mưa ±10 **không bảo đảm** cho mọi giờ vì không có số Google tự động (không trả phí, không scrape); dashboard đo và hiển thị trung thực % số giờ đạt.

### Hệ thống & Edge Targets

| Metric | Target |
|--------|--------|
| Chu kỳ telemetry | 5 s (1 s khi cấp ≥ 1) |
| Dashboard Tổng quan làm mới | 2 s |
| Chu kỳ dự báo | 10 phút |
| P95 độ trễ broker (50 thiết bị) | đo: 2 ms local / 3,4 ms Docker |
| CPU backend (50 thiết bị, Docker) | đo: ≈ 10 % |
| Đệm offline | 2000 bản ghi, gửi bù ≤ 200 bản/lượt |
| RAM / µs một bước luật edge | ⚙ đo bằng `bench_device.py` |
| Bản ghi trùng sau gửi bù | 0 |
| File C/C++/JS/shell trong repo | 0 |

---

## Rủi ro và Phương án Dự phòng

| Rủi ro                                          | Phương án                                                                                                                      |
| ----------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------ |
| Dữ liệu tự thu quá ít để huấn luyện dự báo      | Huấn luyện trên Open-Meteo 03/2024–2026; đầu vào dự báo là số đo trạm (lượt chạy hiện tại) + dự báo Open-Meteo phát hành trước. DHT22 trong vỏ nóng hơn ngoài trời → ghi đúng số, không bù |
| Xác suất mưa lệch Google                        | Ensemble miễn phí + học hiệu chỉnh từ số Google nhập tay; LightGBM dự phòng; đo trung thực % giờ đạt                            |
| Luật chưa được đánh giá trên khí đo thật        | Thí nghiệm có nhãn (`label_logger.py`) đo Recall / báo động giả; chỉnh ngưỡng qua MQTT `config`                               |
| MQ-2 trôi giá trị, nhạy với nhiệt độ/độ ẩm      | Burn-in, hiệu chuẩn R0 bằng lệnh `calibrate`, hysteresis 15 %                                                                  |
| YL-83 bị ăn mòn khi để ngoài trời lâu           | Chỉ cấp nguồn khi đọc (GPIO18), phủ lớp bảo vệ, có module dự phòng                                                             |
| DHT22 đọc lỗi hoặc NaN                          | Retry, dùng nhiệt độ BMP280 làm dự phòng, cờ `sensor_ok`                                                                       |
| Wi-Fi không ổn định / board reset khi bật Wi-Fi | Đệm offline, tự kết nối lại, cảnh báo edge độc lập với mạng; cấp nguồn 5 V/2 A vào VIN thay vì USB                             |
| Heap IDF cạn làm Wi-Fi treo                     | Giữ `GC_THRESHOLD`, stack luồng 8 KB, theo dõi `idf_free_heap`                                                                 |
| Trùng cổng broker 1883 với Mosquitto Windows    | Docker map ra cổng host 11883 (`MQTT_HOST_PORT`), board dùng 11883                                                             |
| Không có phần cứng khi phát triển backend       | Integration test MQTT (`backend/tests/`); dữ liệu thật chờ phần cứng                                                           |
| Báo động giả gây phiền                          | Hysteresis, debounce, cooldown thông báo                                                                                       |
| Sai số do cài đặt mô hình                       | Dùng thư viện chuẩn (scikit-learn, LightGBM, statsmodels, PyTorch); luật firmware ≡ bản Python tham chiếu (test)                 |
| Phiên bản thư viện lệch khi nạp model           | Ghim scikit-learn/LightGBM trong `ml/pyproject.toml`; file JSON đầu mục ghi phiên bản thư viện lúc huấn luyện                  |
| Tài liệu lệch với code                          | Nguyên tắc 3: sửa code là sửa luôn tài liệu/sơ đồ/slide và khối TRẠNG THÁI, grep tham chiếu cũ, chạy lại toàn bộ test |
| An toàn khi thí nghiệm gas                      | Lượng nhỏ, nơi thoáng, không có nguồn lửa, có người giám sát                                                                   |

---

## Tài Liệu Tham Khảo

| Tài liệu | Nội dung | Link |
|----------|----------|------|
| Ke et al. 2017 | LightGBM — GBDT dùng cho mô hình dự báo triển khai | NIPS 30, pp. 3146–3154 |
| Friedman 2001 | Gradient Boosting Machine | Annals of Statistics 29(5) |
| Holt 1957; Winters 1960 | Holt-Winters — baseline thống kê | Management Science 6 |
| Cho et al. 2014 | GRU — đối chứng deep learning | EMNLP 2014 |
| Pedregosa et al. 2011 | scikit-learn | JMLR 12 |
| Seabold, Perktold 2010 | statsmodels | SciPy 2010 |
| Paszke et al. 2019 | PyTorch | NeurIPS 2019 |
| Dong 2026 | So sánh mô hình ML dự báo nhiệt độ/độ ẩm theo giờ (slide 7–9) | arXiv:2603.23282 |
| Darmawan et al. 2023 | GRU và XGBoost cho hệ thống dự báo thời tiết IoT | IJASEIT 13(3), pp. 851–862 |
| Yu et al. 2021 | LSTM + IoT dự báo nhiệt độ bề mặt đô thị | arXiv:2102.02892 |
| Open-Meteo | Historical Weather API (ERA5 / ECMWF IFS) — dữ liệu huấn luyện | https://open-meteo.com |
| Open-Meteo | Ensemble API (ECMWF IFS 0,25° ENS, NCEP GEFS 0,25°, DWD ICON EPS) — xác suất mưa | https://open-meteo.com/en/docs/ensemble-api |
| OASIS 2014 | MQTT Version 3.1.1 | https://mqtt.org |
| Hanwei; Bosch; Aosong; ROHM | Datasheet MQ-2, BMP280, DHT22, BH1750 | — |
| NIOSH / OSHA | LPG — LEL 2,0 % (ngưỡng cấp 3 ≈ 10 % LEL) | NIOSH Pocket Guide |
