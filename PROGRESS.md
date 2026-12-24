# Tiến độ thực hiện task.md

> File này ghi lại phần nào của `task.md` **đã xong / đã kiểm chứng** và phần nào **còn lại**.
> Phiên làm việc tiếp theo: đọc `task.md` (mục 0 — 3 nguyên tắc bắt buộc, trong đó **Nguyên tắc 3: luôn đồng bộ mọi thứ**)
> → file này, rồi làm tiếp mục "CÒN LẠI" theo thứ tự. Cập nhật file này và `task.md` sau mỗi hạng mục hoàn thành.

Cập nhật lần cuối: 2026-12-23 (trạm chuyển sang hotspot laptop, home Wi-Fi là đường lùi; 115 test pass)

## ĐÃ XONG (đã chạy và kiểm chứng)

### ML — `ml/` (task.md §1.2–1.11), chỉ dùng NumPy/pandas, không dùng thư viện ML
- [x] `ml/mlcore/`: preprocessing, model_selection, metrics, linear (OLS/Ridge/Logistic + GD), smoothing (Holt-Winters),
      tree (CART histogram: hồi quy MSE/Newton, phân loại Gini/Entropy có trọng số lớp), ensemble (RF, GBDT MSE/log-loss,
      early stopping), anomaly (Isolation Forest, CUSUM, z-score theo giờ), nn (MLP, GRU + BPTT), optim (SGD/Momentum/Adam),
      explain (split gain, permutation), serialize (JSON/.npz + header), export_micropython (sinh `gas_model.py` cho ESP32).
- [x] Test: `ml/tests/` **46 test pass** (dữ liệu đồ chơi có đáp án, gradient check < 1e-5 cho Logistic/MLP/GRU,
      module MicroPython sinh ra khớp mlcore 0 lệch + biên dịch được bằng mpy-cross, edge firmware ≡ `gas_edge.py`,
      round-trip serialize, feature không rò rỉ tương lai, hysteresis/debounce).
- [x] `ml/src/fetch_open_meteo.py`: đã tải `ml/data/external/vku_hourly_2021_2025.csv` (43 824 giờ).
- [x] `ml/src/train_forecast.py`: kết quả trong `docs/report/results_forecast.md`. GBDT tốt nhất mọi cặp target × horizon:
      MAE T 1h = 0.30 °C, H 1h = 1.86 %RH, F1 mưa 3h = 0.839 (đạt toàn bộ KPI §1.2, vượt persistence). Có GRU NumPy để so sánh.
- [x] Model registry + log thí nghiệm: `ml/models/registry.json`, `ml/experiments/experiments.csv` (chỉ thăng cấp khi tốt hơn).
- [x] `ml/src/train_gas_edge.py` (chọn DT/RF, so sánh Rule/Model/Hybrid, xuất `firmware/src/gas_model.py`) — **bắt buộc `--data`** (dữ liệu đo thật).
- [x] `ml/src/train_anomaly.py` (Isolation Forest + CUSUM R0) — **bắt buộc `--data`** (telemetry thật).
- [x] 2026-11-11: **bỏ toàn bộ dữ liệu mô phỏng** theo yêu cầu (chỉ dùng số liệu đo thật): xoá `gas_sim.py`,
      `gas_simulated.csv`, `tools/simulator.py`, model/kết quả khí và bất thường, hình và ảnh chụp dashboard từ dữ liệu giả lập.
      `gas_model` → không có model (`AVAILABLE = False`), firmware/`gas_edge.py` tự chạy rule khi chưa có model.
- [x] `ml/src/forecast_infer.py`: suy luận dùng chung, bias correction trạm→Open-Meteo, khoảng tin cậy, fallback.

### Firmware — `firmware/` (task.md §2.2.2–2.2.4) — **MicroPython** (từ 2026-11-12, xem Đợt 4)
- [x] 2 luồng (chính: cảm biến/edge/còi/TFT; mạng: `_thread`), `machine.WDT` 30 s, NTP, Wi-Fi/MQTT reconnect + LWT,
      đọc DHT22/BMP280/BH1750/YL-83/MQ-2 + lọc median/EWMA, rule engine 4 cấp (hysteresis/debounce), model cây,
      fusion hybrid, mute 5 phút, sensor_fault, đệm offline trên flash (2000 bản ghi), `/config.json` + ack,
      màn TFT 1.8" ST7735 (SPI) 3 trang, publish telemetry/alert/status, OTA qua HTTP (manifest).
- [x] Driver BMP280, BH1750, ST7735 và MQTT client tự viết bằng Python; `deploy.py` (mpy-cross + mpremote), `bench_device.py`.
- [x] `pytest firmware/tests` **33 test pass** (logic port từ bộ test C++, driver, đệm offline, toàn luồng trạm với
      schema backend, MQTT với broker tối giản + Mosquitto thật, mpy-cross biên dịch toàn bộ 20 module).

### Backend — `backend/` (task.md §2.2.6–2.2.7)
- [x] FastAPI + SQLAlchemy 2 (Postgres/Timescale hoặc SQLite), Alembic migration (hypertable, continuous aggregate, retention 90 ngày).
- [x] MQTT ingest (validate Pydantic, loại giá trị ngoài dải vật lý, chống trùng, ghi lô, WebSocket), publisher cmd/config/forecast.
- [x] Alert service: chính sách thông báo theo cấp, cooldown, nhắc lại cấp 3 tới khi ack, leo thang cloud (xu hướng ppm 10 phút,
      Isolation Forest), offline (> 60 s / LWT), ack qua API + nút inline Telegram.
- [x] Forecast service (APScheduler 10 phút, nguồn trạm → Open-Meteo → persistence), tin 6h sáng, notifier Telegram/Email.
- [x] REST API đủ danh sách §7.5 + JWT + `/docs`; `WS /ws/live`.
- [x] `backend/tests/` 14 test pass (đợt 1; đợt 2 thêm integration test → 15).
- [x] Integration test với Mosquitto thật (ingest, chống trùng, lệnh, LWT) — `backend/tests/`.

### Broker & công cụ
- [x] `broker/mosquitto/` (mosquitto.conf, acl theo thiết bị, `make_passwd.py`, `gen_certs.py` cho TLS).
- [x] `tools/load_test.py`, `tools/label_logger.py`.
- [x] `.gitignore` (bỏ file mẫu `.env.example`, `credentials_example.py` — cấu hình ghi trong README).

### Đợt 2 (2026-11-10)
- [x] **Dashboard** `dashboard/app.py` (Streamlit): Tổng quan, Biểu đồ (1h/24h/7 ngày, tải CSV), Dự báo (thực tế vs dự báo
      + khoảng tin cậy, xác suất mưa), Cảnh báo (timeline, lọc, nút ack), Thiết bị (lệnh, form ngưỡng/chu kỳ,
      lịch sử config/lệnh), Mô hình (registry + kết quả). Kiểm thử headless bằng `streamlit.testing.AppTest` trên API giả
      (fixture): 6/6 trang không lỗi, ack và gửi config hoạt động (thiết bị ack config).
- [x] **Docker**: `docker-compose.yml` (mosquitto tự tạo passwd từ env, timescaledb, backend chạy `alembic upgrade head`,
      dashboard, grafana profile `monitoring`), `backend/Dockerfile`, `dashboard/Dockerfile`, `.dockerignore`, healthcheck.
      Đã kiểm tra cú pháp YAML và migration Alembic (upgrade/downgrade trên SQLite). ⚠ **Chưa chạy thử `docker compose up`**
      vì máy phát triển không cài Docker — cần chạy thử trên máy có Docker.
- [x] **README.md** (cài đặt ≤ 10 bước), `docs/architecture/mqtt.md`, `docs/architecture/sequences.md` (Mermaid).
- [x] **Kiểm thử**: load test 20 và 50 thiết bị × 1 msg/s × 30 s, QoS 1 → `docs/report/results_load_20.md`, `results_load_50.md`
      (mất gói 0 %, P95 broker ≈ 2 ms, 100 % vào DB, CPU backend TB ≈ 55–61 % một lõi, SQLite).
      `backend/tests/test_integration_mqtt.py`: Mosquitto thật → ingest → DB → API, chống trùng khi gửi bù, cmd xuống thiết bị,
      LWT → offline (tự bỏ qua nếu không có mosquitto). Backend tổng cộng **15 test pass** (2026-11-12: thêm 2 → **17**).
- [x] `docs/report/bao_cao_khung.md`: khung 6 chương + nguồn số liệu/hình cho từng mục, tài liệu tham khảo, kịch bản demo.
- [x] OTA firmware qua HTTP (`cmd: ota` + `url`, API `POST /api/devices/{id}/cmd {"cmd":"ota","url":...}`); TLS 8883 có sẵn
      (`gen_certs.py`, `MQTT_CA_FILE`/`MQTT_PORT = 8883` trong `credentials.py`) — chưa thử TLS trên board.

### Đợt 3 (2026-11-10) — hoàn thiện phần mềm, báo cáo, slide
- [x] **Docker chạy thật** trên Docker Desktop (Windows 11/WSL2): `docker compose up -d --build` → 4 container healthy;
      migration tạo hypertable + 3 continuous aggregate + retention trên TimescaleDB 2.17/PG16; broker → DB → API;
      forecast service chạy trong container. Đã sửa: passwd Mosquitto sinh vào `/mosquitto/auth` (chủ mosquitto, 0700) thay vì
      thư mục mount; healthcheck không dùng `$SYS` (ACL chặn); cổng host cấu hình được (`MQTT_HOST_PORT`...);
      **registry.json lưu đường dẫn Windows** (`models\forecast\…`) làm backend Linux không nạp được model → sửa
      `train_forecast` (as_posix) + `forecast_infer` (chuẩn hoá) + chuẩn hoá registry.json; `.gitattributes` (eol=lf cho sh/conf/py).
- [x] Load test 50 thiết bị trên Docker + TimescaleDB → `docs/report/results_load_50_docker.md` (0 % mất, P95 3.4 ms, CPU backend ≈ 10 %).
- [x] Bias correction: khi hệ số góc trạm→Open-Meteo ngoài [0.5, 1.5] chỉ hiệu chỉnh độ lệch (trước đây clip 0.5 làm khoảng tin cậy
      rộng gấp đôi); kẹp độ ẩm dự báo trong [0, 100]. Thêm test → **ml 42 test pass**.
- [x] Dashboard: `?page=` / `?device=` trên URL, mặc định `station01`, trục giờ 24h, điểm + thanh CI cho dự báo, giờ địa phương.
      **Smoke test** `dashboard/tests/test_app.py` (6 trang + ack + gửi config) → 7 pass. 2026-11-12: fixture chụp lại từ trạm thật (`capture_fixture.py`).
- [x] Grafana: datasource uid cố định + dashboard provision sẵn `grafana/dashboards/vku_aiot.json` (đã kiểm tra: kết nối DB OK).
- [x] Hình báo cáo: `tools/make_report_figures.py` (MAE, F1 mưa, Rule/Model/Hybrid, load, diễn biến cảnh báo),
      `tools/render_mermaid.py` (kiến trúc, ERD, 3 sơ đồ tuần tự từ `docs/architecture/*.md`), ảnh chụp 6 trang dashboard + Grafana.
- [x] **Báo cáo đầy đủ 6 chương**: `docs/report/bao_cao.md` → `bao_cao.docx` (33 trang, `tools/md_to_docx.py` qua MS Word).
- [x] **Slide 18 trang**: `docs/report/slides_bao_ve.pptx` (nay sinh bằng `tools/slides/build_slides.py` — python-pptx, 19 trang, có speaker notes, biểu đồ native).
- [x] Kịch bản demo + video 4 phút + câu hỏi bảo vệ: `docs/report/kich_ban_demo.md`.
- [x] Sơ đồ đấu dây draw.io: `docs/hardware/wiring.drawio` (2 trang: cảm biến / cảnh báo; + `wiring-1.png`, `wiring-2.png`, bảng đấu dây `docs/hardware/README.md`,
      sinh từ `gen_wiring_drawio.py`, xuất PNG bằng `tools/render_drawio.py`); đã chèn vào báo cáo mục 3.2.

### 2026-11-12 — trạm thật lên mạng, dọn sạch dữ liệu giả lập
- [x] Đổi màn hình sang **TFT 1.8" ST7735 (SPI)**: firmware, sơ đồ đấu dây, báo cáo, slide. Còi 2 chân.
- [x] Nạp firmware vào ESP32 thật (COM3, Wi-Fi = Mobile Hotspot laptop, MQTT `192.168.137.1:11883`); dữ liệu thật vào DB từ 17:02.
- [x] **Xoá dữ liệu giả lập còn trong DB Docker**: 496 bản ghi `fw=sim-1.0.0`, 50 thiết bị `loadtest*` (1 505 bản ghi),
      64 cảnh báo + 178 thông báo cũ, 4 320 dự báo cũ; xoá retained cũ trên broker; refresh continuous aggregate.
- [x] Backend: sửa bộ đếm telemetry âm (TimescaleDB trả rowcount −1 → đếm bằng RETURNING); bỏ qua bản tin rỗng
      (xoá retained) thay vì tạo thiết bị ma; thêm `DELETE /api/devices/{id}`; `tools/load_test.py` tự xoá thiết bị tạm sau khi đo.
- [x] Fixture dashboard chụp lại từ trạm thật (bỏ fixture từ thời giả lập).
- [x] YL-83: ngưỡng theo số đo thật (khô ≥ 3100 mV; vài giọt nước 2853–3074 mV) + giữ mức mưa 30 s.
- [x] YL-83 hiệu chỉnh lại theo dataset (608 mẫu khô = 3134 mV trần ADC; 54 mẫu ướt P10/P25/P50 = 2930/2997/3088 mV):
      khô ≥ 3130, mưa phùn 3000–3129, mưa vừa 2900–2999, mưa to < 2900 mV.
- [x] Sơ đồ đấu dây: sửa cầu phân áp MQ-2 (nút giữa R1/R2 ở phía GPIO32, không phải phía AO).
- [x] Giờ đo: backend thay ts < 2020 (ESP32 chưa có NTP) bằng giờ nhận; firmware gửi ts = 0 thay vì giây-từ-lúc-bật,
      khởi động lại SNTP khi Wi-Fi vừa lên (+2 máy chủ dự phòng) → có giờ sau ≈ 20 s thay vì vài phút.
- [x] **Tình trạng từng cảm biến**: API `GET /api/sensors/{id}` (ok / chập chờn / lỗi / mất dữ liệu / trạm offline, lý do,
      lần cuối còn tốt) + khung "Tình trạng cảm biến" ở trang Tổng quan; ô số liệu của cảm biến lỗi hiện "⚠ Lỗi".
- [x] Thử còi (cmd `test_alarm`): firmware gửi `type: test` (trước bị ghi nhầm cấp 3 `cloud_escalation`); backend không
      gửi Telegram/Email và không nhắc lại cảnh báo `test`; sửa 4 bản ghi thử còi 18:24–18:25 thành `test`.
- [x] **Bỏ nút tắt còi** (theo yêu cầu nhóm): xoá code đọc GPIO13, khỏi sơ đồ và tài liệu; tắt còi bằng lệnh `mute` trên dashboard.
- [x] Dashboard: banner khí chỉ hiện cấp khi đánh giá được — trạm offline / MQ-2 lỗi / đang thử còi / MQ-2 làm nóng hiện riêng.

### Đợt 4 (2026-11-12) — chuyển toàn bộ dự án sang Python (yêu cầu môn *Python cho hệ thống nhúng*)
- [x] Nguyên tắc **chỉ dùng Python** ghi vào `task.md` §0 (`CLAUDE.md` đã xoá, nội dung gộp vào `task.md`).
- [x] Firmware C++/PlatformIO → **MicroPython** (`firmware/src/`, 21 module); xoá toàn bộ `.cpp/.h`, `platformio.ini`,
      `include/`, test Unity. Cấu hình Wi-Fi/MQTT cũ chuyển sang `firmware/src/credentials.py` (gitignore).
- [x] `mlcore/export_c.py` → `mlcore/export_micropython.py` (`gas_model.py`, mảng nút đóng gói bytes, float32);
      `train_gas_edge.py` kiểm tra khớp bằng Python thay cho g++; thêm `ml/tests/test_edge_parity.py`.
- [x] Công cụ Node.js → Python: `tools/render_mermaid.py`, `tools/render_drawio.py` (Edge headless qua CDP, `browser_cdp.py`),
      `tools/slides/build_slides.py` (python-pptx, thêm slide IPO và firmware MicroPython); script shell broker →
      `make_passwd.py`, `gen_certs.py` (container mosquitto sinh passwd bằng lệnh trong docker-compose.yml).
- [x] Tài liệu (README, báo cáo, sơ đồ khối, sơ đồ đấu dây, IPO, MQTT, tuần tự) cập nhật theo firmware MicroPython.

### Đợt 5 (2026-11-13) — bỏ dự báo áp suất, vẽ lại sơ đồ khối
- [x] **Bỏ target dự báo áp suất** (`pres` 1/3/6 h): trạm đo ở mặt đất, không dự báo được trường khí áp. Áp suất BMP280
      vẫn đo và vẫn là feature đầu vào. Sửa `ml/configs/forecast.json`, `features.TARGETS`,
      `forecast_infer.persistence_fallback`, forecast service, dashboard (2 biểu đồ), xoá `models/forecast/pres_*.json`
      và mục registry; bỏ cột `pres_*` trong `results_forecast.md`/`forecast_results.json` (không train lại — số liệu
      temp/hum/mưa giữ nguyên, model GBDT khớp MAE); vẽ lại hình `forecast_mae_compare.png`, `forecast_3h_nov2025.png`.
      Còn 9 mô hình GBDT (6 hồi quy + 3 mưa). `gru_all` (chỉ để so sánh) vẫn có đầu ra `pres` từ lần train cũ.
- [x] `docs/architecture/system_block_diagram.drawio` vẽ lại kiểu khối ngang: Cảm biến → ESP32 → Mosquitto → Backend
      → Dashboard/Telegram, hàng dưới là ngoại vi (nút, còi/LED, TFT) và DB, Open-Meteo, huấn luyện offline.
- [x] **Bỏ nowcast Zambretti tại edge** (cũng là dự báo dựa trên áp suất): xoá `firmware/src/nowcast.py`, topic
      `…/nowcast` (firmware, ACL, ingest), bảng `nowcasts` (migration `0002_drop_nowcasts`), API `/api/nowcast/{id}`,
      phần nowcast trên dashboard và tin 6 h sáng; trang 3 màn TFT chỉ còn dự báo nhận từ cloud. Firmware: 20 module, 33 test.
- [x] **Dự báo luôn lấy đầu vào từ Open-Meteo** (quan trắc 4 ngày gần nhất tại toạ độ trạm): trạm ở mặt đất, chủ yếu
      trong nhà, chỉ ra ngoài trời từng đêm nên số đo trạm không dùng làm đầu vào. Bỏ `BiasCorrector`,
      `station_to_canonical`, `persistence_fallback`; không lấy được Open-Meteo → bỏ qua lượt (`source: unavailable`).
      Biến môi trường `USE_OPEN_METEO_FALLBACK` → `USE_OPEN_METEO`. Dashboard trang Dự báo thêm bảng sai số dự báo so với
      số đo trạm (MAE, lệch TB theo biến × tầm) để đánh giá đêm đặt ngoài trời. Test: ML 46, backend 21.

### Đợt 6 (2026-11-13) — đồng bộ task.md với code
- [x] **`task.md` viết lại theo code hiện tại**: đánh dấu `[x]`/`[ ]`/⚙ cho từng mục, sửa mô tả lệch code (cây thư mục,
      sơ đồ chân có GPIO18 cấp nguồn YL-83, topic/payload theo `mqtt.md`, bảng CSDL có `commands`/`notifications`,
      danh sách API đầy đủ, LittleFS thay SPIFFS, OTA manifest thay `HTTPUpdate`, xuất model sang MicroPython thay C,
      bảng KPI có cột hiện trạng, kế hoạch 10 tuần có cột trạng thái).
- [x] Thêm **Nguyên tắc 2 (chỉ số liệu đo thật)** và **Nguyên tắc 3 (luôn đồng bộ mọi thứ)** vào `task.md` §0 — bảng
      "khi đổi X phải cập nhật Y" + lệnh chạy toàn bộ test trước khi kết thúc.
- [x] Đồng bộ số test thực tế **ml 48 · backend 21 · firmware 33 · dashboard 8 = 110** vào README, báo cáo
      (chương 4, 6, phụ lục), `build_slides.py` (`TESTS`), `kich_ban_demo.md`; `mqtt.md` bỏ nhắc "Simulator", fw mẫu `2.0.0`.

### Đợt 7 (2026-11-14) — khớp kế hoạch với thực tế trạm (trong nhà + một đêm ngoài trời)
- [x] Số test thật sau khi bỏ bias correction: **ml 46 · backend 21 · firmware 33 · dashboard 8 = 108** (task.md, PROGRESS).
- [x] Sơ đồ khối (sửa tại chỗ, không sinh lại): bỏ ô "Nút nhấn" (đã bỏ trong firmware), bỏ dòng chú thích cuối,
      ô Open-Meteo ghi 2 vai trò (2021–2025 huấn luyện · 4 ngày gần nhất làm đầu vào), backend bỏ Isolation Forest.
- [x] Bỏ các mục cần trạm chạy ngoài trời nhiều tuần: thu ≥ 3–4 tuần, "thu 24/7", huấn luyện lại hằng tuần,
      so sánh độ lệch cảm biến dài ngày → thay bằng **một đêm ngoài trời** + bảng sai số trên dashboard (báo cáo 5.1).
- [x] **Isolation Forest + CUSUM: "đã cài, có test, không triển khai"** (task.md §1.1/§7.3/§8.7/§14/§16, báo cáo
      2.2/2.4.5/3.x/4/5.3/6.2/phụ lục, `ipo.md`, `sequences.md`, `bao_cao_khung.md`, kịch bản demo, README, slide).
      Code không đổi: alert service chỉ dùng Isolation Forest nếu có `gas_anomaly.json` (không có) → leo thang theo độ dốc ppm.
- [x] **Bỏ bộ slide sinh tự động**: xoá `docs/report/slides_bao_ve.pptx` và `tools/slides/build_slides.py`;
      gỡ tham chiếu trong README, task.md (§0, cây thư mục, §13, §15), báo cáo phụ lục A.
- [x] **Slide bảo vệ** trên template VKU: `docs/report/VKU-SLIDE.pptx` (8 trang — bìa, giới thiệu, thành viên Lê Thành Danh
      23CE010 · Nguyễn Bá Thiện 23CE076, sơ đồ khối, sơ đồ chân 1/2 và 2/2, bảng so sánh mô hình hồi quy và mưa).
- [x] **Chuyển mô hình học máy sang thư viện chuẩn** (yêu cầu: số liệu so sánh phải đúng đắn) — xoá `ml/mlcore` và
      `test_mlcore.py`. GBDT → **LightGBM** 4.7 (triển khai), Ridge/Logistic/Decision Tree/Random Forest/Isolation Forest/độ đo →
      **scikit-learn** 1.9.1, Holt-Winters → **statsmodels** 0.15 (công thức h bước kiểm tra trùng `forecast()`), GRU →
      **PyTorch** 2.15 CPU (chỉ so sánh, không cài trên backend). Mới: `ml/src/prep.py`, `serialize.py` (joblib + JSON),
      `export_micropython.py` (Random Forest scikit-learn → `gas_model.py`), `tests/test_library_models.py`. Huấn luyện lại
      (`--force-promote`): MAE nhiệt 1 h 0,299 · ẩm 1 h 1,870 · F1 mưa 3 h 0,833; GBDT tốt nhất 4/6 cặp + 3/3 tầm mưa, GRU
      nhỉnh hơn 0,002 ở tầm 3 h. Backend image thêm `libgomp1`; alert service dùng `decision_function` của IsolationForest.
      Test: **ml 21 · backend 21 · firmware 33 · dashboard 8 = 83**. Cập nhật README, task.md §0/§3/§5/§7/§8/§12/§13/§14/§16,
      báo cáo (tóm tắt, 1.2, 1.4, 2.4, 4.2, 4.3, 5.1, 5.3, 6.1, TLTK, phụ lục) + `.docx`, `ipo.md`, `diagrams.md`,
      `sequences.md`, sơ đồ khối (sửa tại chỗ ô Huấn luyện offline), hình kết quả, sơ đồ Mermaid, `bao_cao_khung.md`,
      kịch bản demo, slide 1/2/4/7/8 (giữ chỉnh sửa tay của nhóm).
- [x] **Slide so sánh mô hình dùng số liệu bài báo** (yêu cầu nhóm): trang 7–9 của `VKU-SLIDE.pptx` thay kết quả tự chạy
      bằng số trích nguyên văn từ Dong 2026 (arXiv:2603.23282, Bảng I–II), Darmawan 2023 (IJASEIT 13(3), Bảng V), Ke 2017
      (LightGBM, NIPS 30, Bảng 2–3), Yu 2021 (arXiv:2102.02892, Bảng 2); thêm trang 10 tài liệu tham khảo. Báo cáo §2.5 thêm
      Bảng 2.1–2.4 và TLTK [19]–[21]; chương 5 vẫn giữ kết quả thực nghiệm của trạm (`results_forecast.md`).
      Đồng bộ tên đề tài chính thức + bản tiếng Anh B1, họ tên/MSSV hai thành viên vào README, task.md, báo cáo, backend, dashboard.
- [x] Sơ đồ chân `wiring.drawio` (sửa tại chỗ): bỏ dòng chú thích ký hiệu và 2 câu ghi chú trang 2; `gen_wiring_drawio.py` bỏ theo;
      xuất lại `wiring-1/2.png` (cả `docs/report/figures/`), cập nhật slide 5–6 và `bao_cao.docx`. Slide viết gọn: bỏ câu bình
      luận, ghi chú trong ngoặc; nguồn số liệu trang 7–9 chỉ ghi tác giả — tên bài báo.
- [x] **Giao diện dashboard theo phong cách bản giữa kỳ (mid)**: `.streamlit/config.toml` (bảng màu sáng/tối), `dashboard/theme.py`
      (CSS + HTML tĩnh: thanh trên cùng, thanh thông tin, thẻ số đo viền màu, panel, bảng, biểu đồ Altair cùng tông); thanh điều
      hướng chuyển từ sidebar lên đầu trang, đăng nhập trong nút tài khoản; Dockerfile chép `.streamlit/`. Test dashboard cập nhật (8 pass).
- [x] **Docker đã kiểm tra lại** (Docker 29.9): build lại backend + dashboard; container backend nạp 9 mô hình LightGBM
      (lightgbm 4.7.0, scikit-learn 1.9.1, có `libgomp1`), `POST /api/forecast/station01/run` trả dự báo mới từ Open-Meteo;
      dashboard trong container đọc `.streamlit/config.toml`, hiển thị giao diện mới với dữ liệu trạm thật.
### Đợt 8 (2026-11-16 → 19) — hiệu chỉnh phần cứng trạm thật, dashboard gọn, giảm độ trễ
- [x] **Bỏ cầu phân áp MQ-2 (2026-11-16)**: AO nối thẳng GPIO32, `MQ2_DIVIDER = 1.0` (`config.py`, mặc định `Mq2Params`).
      `wiring.drawio` sửa tại chỗ (xoá R1/R2, nối thẳng AO → GPIO32, rút ngắn thanh GND), `gen_wiring_drawio.py` theo;
      xuất lại `wiring-1/2.png`; cập nhật `docs/hardware/README.md`, `task.md` §0.1/§2.1/§2.2, `ipo.md`, báo cáo §3.2. Nạp lại firmware lên bo.
- [x] **YL-83**: AO kẹt ≈ 1,2 V cả khô lẫn ướt (DO ≈ 0,6 V) do **cắm sai dây module LM393**; sau khi sửa: khô 3134 mV, DO cao,
      nhỏ vài giọt 2761–2964 mV (ngưỡng cũ 3130/3000/2900 báo nhầm "mưa to") → khô ≥ 3130, mưa phùn 2600–3129, mưa vừa
      2000–2599, mưa to < 2000 mV. Ngưỡng tạm 1100/800/500 đặt nhầm lúc dây sai đã bỏ. ⚙ Thử thêm nhiều nước để chốt mưa vừa/to.
- [x] **MQ-2 đo được**: trước đó GPIO32 bị ghim 0 V (142 mV = sàn ADC) do cắm sai dây AO; sửa xong: sạch ≈ 360–440 mV,
      xịt gas bật lửa 2868 mV (Rs/R0 0,37 ≈ 5170 ppm) → edge báo cấp 3 (đèn đỏ + còi), hạ dần về 0 khi gas tan. AO max < 3,3 V.
- [x] Backend `/api/sensors`: bỏ cảnh báo "YL-83 AO kẹt mức trần ADC 10 phút" — tấm khô đúng là đọc 3134 mV (trần), không phải lỗi.
- [x] Dashboard trang Tổng quan: bỏ mục Firmware / Mô hình edge / Điểm AI edge khỏi thanh thông tin (vẫn xem ở trang Thiết bị).
- [x] **Giảm độ trễ hiển thị**: telemetry 10 s → 5 s (`TELEMETRY_PERIOD_MS = 5000`, vẫn 1 s khi cấp ≥ 1), trang Tổng quan
      làm mới 5 s → 2 s; cập nhật `mqtt.md`, `ipo.md`, `sequences.md` (vẽ lại PNG), báo cáo, kịch bản demo. Độ trễ đo thật
      trạm → server: trung vị 1,47 s, P95 2,33 s (86 bản tin). Dashboard đã build lại; **firmware chưa nạp** (bo chưa cắm).
- [x] Dashboard: bỏ dòng chân trang (địa chỉ API + câu "nguyên mẫu học thuật"); câu lưu ý vẫn giữ trong README và báo cáo.
- [x] Slide `VKU-SLIDE.pptx`: bỏ dòng "Ràng buộc: 100 % Python, firmware MicroPython" (trang 2) và xoá ghi chú thuyết trình
      (notes) của cả 10 trang; sửa bằng python-pptx, giữ nguyên chỉnh sửa tay của nhóm.
- [x] `system_block_diagram.drawio` (sửa tại chỗ): ô TFT bỏ chữ "3 trang", nhãn MQTT "telemetry 10 s" → "telemetry 5 s";
      xuất lại ảnh và thay vào slide 4 (cùng kích thước 3754×1014).

### Đợt 9 (2026-11-19) — xác suất mưa miễn phí, học bắt chước Google
- [x] **Chẩn đoán dự báo mưa sai**: nhãn Open-Meteo "mưa ≥ 0,1 mm/h" có ở 35 % số giờ, ~80 % số ngày (mô hình lưới ECMWF IFS
      ô ≈ 9 km, tâm ô cách VKU ≈ 4 km, rải mưa phùn khắp ô); GBDT mưa chủ yếu học persistence (`is_rain` + `hours_since_rain`
      = 52 % gain; F1 1h 0,830 so với 0,826). Đo thật 15:00 19/11: LightGBM 72/65/93 %, Open-Meteo 51/51/74 %;
      giờ 17–21 h 20/11: Open-Meteo 100 % so với Google 70/70/60/40/50 % (lệch 30–60 điểm).
- [x] **Yêu cầu mới**: xác suất mưa không lệch quá 10 điểm % so với Google tra cùng giờ tại VKU; **không tốn tiền**.
- [x] Thử Google Maps Platform Weather API (cần bật billing) → **bỏ** theo yêu cầu không tốn tiền; đã xoá code
      (`google_weather.py`) và biến `GOOGLE_WEATHER_API_KEY`.
- [x] So nguồn miễn phí với 5 giờ Google: Open-Meteo ≥ 0,1 mm lệch TB 42; ensemble ICON ≥ 0,5 mm 15; gộp ECMWF + GFS + ICON
      ≥ 1 mm 12 (chọn làm mặc định); ECMWF ≥ 2 mm 9. MET Norway và các mô hình JMA/KMA/CMA không có xác suất mưa ở VKU.
- [x] `ml/src/rain_ensemble.py`: Open-Meteo Ensemble (ECMWF 51 + GFS 31 + ICON 40 phương án), đặc trưng = tỉ lệ phương án
      ≥ 0,1/0,25/0,5/1/2/3 mm từng mô hình; `fit_calibration` (tìm kiếm lưới θ + trọng số, chấm MAE sau khớp tuyến tính;
      IsotonicRegression nếu giảm MAE trên 30 % dữ liệu mới nhất; cần ≥ 40 giờ) → `ml/models/rain_calib.json`;
      điều chỉnh trạm YL-83 (+10 / +5 / 0 điểm, tối đa 10).
- [x] Backend: bảng `google_rain_obs` (migration `0003`), `POST/GET /api/rain/google`, `POST /api/rain/calibrate`;
      forecast lưu `rain_prob` (hiển thị), `rain_ens`, `rain_ml`; bản tin `forecast` có `rain_source` (`ensemble`/`lightgbm`).
      Cấu hình: `USE_RAIN_ENSEMBLE`, `RAIN_CALIB_PATH` (Docker: volume `backend-data`, giữ qua lần build lại), `RAIN_MAX_DEV_PCT = 10`, `STATION_FRESH_MIN = 15`.
- [x] Dashboard trang Dự báo: thẻ "Mưa lúc +h giờ" (số ensemble + phần của trạm); khung "Xác suất mưa so với Google":
      form nhập 5 ô, bảng Google vs hệ thống, % số giờ lệch ≤ 10, nút "Học lại hiệu chỉnh" (khoá khi < 40 giờ).
- [x] Test: ml +10 (`test_rain_ensemble.py`), backend +3, dashboard +1 → **97 test pass** (ml 31, backend 24, firmware 33, dashboard 9).
      Chạy thật với mạng: lấy được 51 + 31 + 40 phương án; 5 giờ trong ảnh Google → mặc định 65/64/63/65/70 %.
- [x] Đồng bộ: `task.md` (§1, §1.2, §5 cây thư mục, §7.1, §7.4, §7.5, §8.1, §8.2, §8.5, §9, §10, §12.1), `README.md`,
      `ipo.md` + `sequences.md` + `diagrams.md` (vẽ lại PNG), `mqtt.md`, báo cáo (§1.3, §3, §4.4, §4.5, §5.1, §6.1, phụ lục,
      tài liệu tham khảo [22]) + `.docx`, khung báo cáo, kịch bản demo, slide 4.
- [ ] ⚙ **Nhập số Google** ở trang Dự báo (2–3 lần/ngày, 5 ô) tới ≥ 40 giờ → bấm "Học lại hiệu chỉnh" → điền kết quả vào báo cáo §5.1.

### Đợt 10 (2026-11-19) — dọn tài liệu .md
- [x] Xoá `docs/report/bao_cao_khung.md` (khung báo cáo), `docs/report/kich_ban_demo.md`, `docs/hardware/README.md`
      — không code nào đọc. Kịch bản demo (chuẩn bị + bảng mốc thời gian) chuyển vào phụ lục B `bao_cao.md` (+ `.docx`);
      checklist cấp điện chuyển sang `firmware/README.md`. Giữ các `.md` mà code đọc: `bao_cao.md` (→ `.docx`),
      `docs/architecture/*.md` (→ PNG sơ đồ), `results_forecast.md`, `results_load_*.md` (dashboard, hình báo cáo).

### Đợt 11 (2026-11-19) — tài liệu kiến trúc dễ đọc hơn
- [x] Viết lại `docs/architecture/{ipo,diagrams,sequences,mqtt}.md` cho dễ đọc: mỗi file mở đầu bằng "dùng để làm gì", bảng
      Input/Xử lý/Output tách thành gạch đầu dòng + bảng nhỏ, bảng tổng quan đánh số khớp IPO-1..6 (MQTT không có sơ đồ
      riêng), `mqtt.md` tách topic chiều lên/chiều xuống và thêm bảng giải thích trường telemetry. Khối mermaid và tiêu đề
      `##` giữ nguyên → không cần vẽ lại PNG.

### Đợt 12 (2026-11-19) — `task.md` theo template
- [x] Viết lại `task.md` theo template Task List: tiêu đề + Platform/Tool/Goal, **khối TRẠNG THÁI** ở đầu (số liệu chính, số
      test, cảnh báo, bước tiếp theo — cập nhật sau mỗi lần thay đổi), đối tượng xử lý Type 1/Type 2, Pipeline; giữ §0 (3 nguyên
      tắc, bảng đồng bộ thêm dòng "KPI / số liệu kết quả"); **Phase 1** phần mềm & ML (1.1 môi trường … 1.7 mưa miễn phí, 1.8
      fusion edge, 1.11 kiểm chứng tương đương), **Phase 2** phần cứng/firmware/cloud/triển khai (2.1 kiến trúc + cấu trúc
      repo, 2.2.1–2.2.8 hiện thực, 2.3 kiểm thử, 2.4 build & nạp, 2.5 hiện trường, 2.6 sign-off + Definition of Done, 2.8 báo
      cáo); Timeline, Metrics Mục Tiêu (KPI), Rủi ro, Tài liệu tham khảo. Nội dung cũ giữ nguyên, chỉ sắp xếp lại.
- [x] Sửa tham chiếu số mục cũ: `PROGRESS.md` (tiêu đề ML/Firmware/Backend), báo cáo §1.2 (`task.md` §1.2 → mục Metrics
      Mục Tiêu) + sinh lại `.docx`.

### Đợt 13 (2026-11-19) — hình chỉ còn sơ đồ draw.io
- [x] Xoá toàn bộ `docs/report/figures/` (12 ảnh Mermaid, 5 biểu đồ matplotlib, 2 bản sao ảnh đấu dây).
- [x] `system_block_diagram.drawio` thêm 2 trang (trang 1 giữ nguyên): **2 — Lược đồ CSDL** (9 bảng theo `models.py`),
      **3 — Luồng cảnh báo khí** (sơ đồ tuần tự 13 bước). Xuất `system_block_diagram-1/2/3.png` bằng `tools/render_drawio.py`.
- [x] Báo cáo còn 4 hình: 3.1 sơ đồ khối, 3.2 đấu dây (`docs/hardware/wiring-1/2.png`), 3.3 CSDL, 3.4 luồng cảnh báo;
      bỏ 6 hình IPO (giữ bảng), 2 sơ đồ tuần tự (thay bằng mô tả từng bước) và 4 biểu đồ chương 5 (giữ bảng số liệu);
      sinh lại `.docx`. Slide không đổi (vốn dùng ảnh draw.io).
- [x] Xoá `tools/render_mermaid.py`, `tools/make_report_figures.py`; `train_forecast.py` không vẽ hình nữa; bỏ `matplotlib`
      khỏi `ml/requirements.txt`; dashboard trang Mô hình bỏ lưới ảnh. `docs/architecture/*.md` bỏ khối Mermaid, trỏ tới trang draw.io.
- [x] Đồng bộ: `README.md`, `task.md` (bảng đồng bộ §0, §1.1, §1.6, §2.1, cây thư mục), báo cáo phụ lục A. **97 test pass.**

### Đợt 14 (2026-11-19) — sơ đồ khối khớp code, quy tắc "đồng bộ dự án = đồng bộ hết"
- [x] So từng ô `system_block_diagram.drawio` trang 1 với code, sửa trực tiếp các ô (không sinh lại trang):
      Backend "GBDT nhiệt độ, độ ẩm; Mưa: ensemble hiệu chỉnh theo Google + YL-83"; Open-Meteo thêm "Ensemble ECMWF/GFS/ICON → mưa";
      nhãn mũi tên "4 ngày gần nhất + ensemble mưa"; Dashboard "Nhập số mưa Google"; TimescaleDB thêm `google_rain_obs`;
      ml "RF khí (chờ dữ liệu MQ-2)"; ESP32 → Mosquitto "QoS 0 + seq" (client MicroPython chỉ publish QoS 0, trước ghi sai QoS 1).
      Trang 2–3 và `wiring.drawio` đã kiểm tra: PNG xuất lại trùng khớp, không đổi.
- [x] Xuất lại `system_block_diagram-1.png`; thay ảnh trang 4 `VKU-SLIDE.pptx` (`ppt/media/image3.png`); sinh lại `bao_cao.docx`
      (Hình 3.1). `diagrams.md` mô tả trang 1 thêm phần mưa và QoS 0; `task.md` Metrics sửa "QoS 1" → "trạm QoS 0 + seq".
- [x] `task.md` Nguyên tắc 3 thêm checklist **"ĐỒNG BỘ DỰ ÁN" = đồng bộ hết** (vẽ lại draw.io → PNG → slide → báo cáo → tài liệu
      → test) và dòng bảng "Ảnh sơ đồ PNG → slide trang 4–6". **97 test pass.**

### Đợt 15 (2026-11-19) — gọn ô "Huấn luyện offline" trên sơ đồ khối
- [x] Theo yêu cầu người dùng: bỏ chữ "(chờ dữ liệu MQ-2)" trong ô ml của `system_block_diagram.drawio` trang 1 (còn
      "LightGBM (dự báo) · RF khí"); xuất lại `system_block_diagram-1.png`, thay ảnh slide 4, sinh lại `bao_cao.docx`.
      Việc mô hình khí còn chờ dữ liệu MQ-2 vẫn ghi trong `diagrams.md`, `task.md` và báo cáo. **97 test pass.**

### Đợt 16 (2026-11-27) — slide 7–9 chụp bảng gốc từ bài báo
- [x] Theo yêu cầu: thay bảng tự gõ ở trang 7–9 bằng ảnh chụp bảng gốc (render PDF 300 dpi, cắt sát bảng kèm tên bảng):
      trang 7 Dong Table I + II; trang 8 Darmawan Table V + Fig. 7, Fig. 8 (bài này không có bảng RMSE hồi quy, số nằm trong
      hình) + khung "RMSE trung bình" lấy từ nội dung bài (BMKG 1,2728 / 1,5517; IoT 2,28 / 2,23); trang 9 Ke Table 2 + 3,
      Yu Table 2 + dòng kết quả chính (2,99 °C so với persistence 3,80 °C).
- [x] Lưu bản mới (trang 1–6, 10 giữ nguyên); theo yêu cầu người dùng đã **xoá `VKU-SLIDE.pptx` cũ** và đổi tên bản mới
      thành **`docs/report/VKU_SLIDE_Newbie.pptx`** (README, task.md đã sửa tên; các đợt cũ trong file này giữ tên cũ). Kiểm tra bằng
      ảnh xuất từ PowerPoint. Không đổi code → không ảnh hưởng test.

### Đợt 17 (2026-11-27) — bỏ báo cáo Word/Markdown
- [x] Người dùng xoá `docs/report/bao_cao.md` và `bao_cao.docx` (gồm cả phụ lục B kịch bản demo). Gỡ mọi tham chiếu:
      `task.md` (TRẠNG THÁI, checklist "ĐỒNG BỘ DỰ ÁN" còn 4 bước, bảng đồng bộ bỏ phần báo cáo + dòng "Báo cáo nguồn",
      cây thư mục, §2.8, Timeline, Rủi ro, tài liệu tham khảo; các mục "ghi vào báo cáo §x" bỏ số mục), `README.md`,
      `docs/architecture/diagrams.md`, mục CÒN LẠI ở file này (kết quả đo ghi vào `task.md`/slide, GVHD điền vào slide).
- [x] `tools/md_to_docx.py` giữ lại nhưng bỏ đường dẫn mặc định tới `bao_cao.md` (giờ phải truyền file `.md`).
      Các đợt cũ trong file này vẫn nhắc báo cáo vì là nhật ký lịch sử.

### Đợt 18 (2026-11-27) — bỏ mô hình AI cho khí, cảnh báo khí chỉ còn luật 4 cấp
- [x] Theo yêu cầu người dùng ("bỏ model AI vì không cần thiết, phát hiện theo luật 4 mức là được"); **tên đề tài giữ nguyên**.
- [x] **Firmware 2.1.0**: `edge_ai.py` → `edge_gas.py` (`EdgeGas`, `GasTrend`: độ dốc ppm 10 mẫu + nhiệt tăng 60 mẫu → `RuleEngine`);
      xoá `gas_model.py`, `ModelLevelFilter`, chế độ rule/model/hybrid, vector 10 feature, `CAUSE_MODEL`; bản tin bỏ `edge_score`,
      `model_ver`, `score`, `rule_level`/`model_level` (alert có `edge_level`), status bỏ `edge_mode`/`inference_us`;
      màn TFT trang khí thay "AI score" bằng tốc độ tăng ppm/s; `bench_device.py` đo một bước luật. Ngưỡng/hysteresis/debounce giữ nguyên.
- [x] **ML**: xoá `train_gas_edge.py`, `export_micropython.py`, `train_anomaly.py`, `test_export_micropython.py`, `HourlyZScore`/`CUSUM`
      trong `prep.py`; `gas_edge.py` chỉ còn bản tham chiếu luật (`GasTrend`, `RuleEngine`, `EdgeGas`); test tương đương firmware giữ.
- [x] **Backend**: bỏ phát hiện bất thường (Isolation Forest) và loại cảnh báo `anomaly` khỏi `alert_service`/`notifier`, bỏ
      `ANOMALY_MODEL`; schema bỏ `edge_score`/`model_ver`/`score`/`mode` (bản tin firmware cũ vẫn nhận, trường cũ bị bỏ qua);
      migration **`0004_drop_gas_model_cols`** (bỏ `telemetry.edge_score/model_ver`, `alerts.score`, `devices.model_ver`; thử trên
      SQLite tạm: nâng cấp, chạy lại, quay lại đều đúng).
- [x] **Dashboard**: trang Thiết bị bỏ ô "Mô hình" và "Chế độ edge" (thay bằng ngưỡng "Nhiệt tăng → Nguy hiểm"), trang Mô hình
      chỉ còn kết quả dự báo; fixture bỏ các trường cũ.
- [x] **Sơ đồ** `system_block_diagram.drawio` (sửa tại chỗ): trang 1 ESP32 "Độ dốc ppm 10 s, nhiệt tăng 60 s · Luật 4 cấp",
      ô ml "LightGBM: nhiệt độ, độ ẩm 1/3/6 h"; trang 2 bỏ `edge_score`, `model_ver` (devices), `score` (alerts); trang 3 bước 2
      "lọc nhiễu → độ dốc ppm → luật 4 cấp". Xuất lại 3 PNG.
- [x] **Slide** `VKU_SLIDE_Newbie.pptx` (làm ở bản `_v2` rồi thay bản cũ theo yêu cầu người dùng): ảnh trang 4 mới, trang 2 và 4
      ghi "cảnh báo khí 4 cấp theo luật".
- [x] Tài liệu: `README.md`, `firmware/README.md`, `docs/architecture/ipo.md` (IPO-1, IPO-6, vòng phản hồi), `mqtt.md` (payload,
      config), `diagrams.md`, `tools/label_logger.py` (dùng để đánh giá luật), `task.md` (TRẠNG THÁI, mục tiêu, pipeline, Nguyên tắc 1–2,
      1.2–1.4, 1.6, 1.8–1.11, 2.1, cây thư mục, 2.2, 2.3, 2.6, Timeline, Metrics, Rủi ro, tài liệu tham khảo).
- [x] Test: ml 29 (−2), backend 24, firmware 32 (−1), dashboard 9 → **94 test pass**.
- [x] ⚙ Nạp firmware 2.1.0 lên board (2026-12-16, `python firmware/deploy.py --port COM3`); file cũ `edge_ai.mpy`, `gas_model.mpy` trên board
      không còn được dùng → đã xoá 2026-12-16 (đợt 21).

### Đợt 19 (2026-11-27) — tên đề tài bỏ chữ "sớm"
- [x] Tên mới: **Trạm AIoT giám sát môi trường, dự báo thời tiết ngắn hạn và cảnh báo khí dễ cháy, khói theo mức nguy hiểm với
      AI lai Edge–Cloud trên ESP32 và MQTT** (EN bỏ "Early"). Sửa `README.md`, `task.md` (tiêu đề, đề tài, mục tiêu 4),
      mô tả API trong `backend/app/main.py`, trang bìa slide `VKU_SLIDE_Newbie.pptx`.

### Đợt 20 (2026-11-27) — mạch in KiCad (board đế cắm ESP32 DevKit V1)
- [x] `docs/hardware/kicad/gen_kicad.py` (chạy bằng Python của KiCad 10) sinh `aiot_station.kicad_sch/.kicad_pcb/.kicad_pro`:
      ESP32 DevKit V1 30 chân cắm 2 hàng socket (cách 25,4 mm), header cho MQ-2, YL-83, BH1750, BMP280, TFT ST7735S, DHT22,
      LED xanh/đỏ + 220 Ω, còi, tụ 100 µF trên 5 V, 4 lỗ M3; chân theo `config.py`/`gen_wiring_drawio.py` (không LED vàng, không relay).
- [x] PCB 2 lớp 106,7 × 82,6 mm, tự đi dây **chỉ góc 45°** (bộ định tuyến lưới trong script), đổ GND 2 lớp, cấm đồng dưới anten.
- [x] Kiểm chứng: ERC 0, DRC 0 lỗi, 0 net hở, khớp schematic–PCB; đối chiếu 72/72 chân với bảng chân. Xuất `schematic.pdf`,
      `pcb_routing.pdf`, `pcb_3d_top.png`, `aiot_station_gerber.zip` (Gerber + khoan).
- [x] Bản **1 lớp** (`gen_kicad.py --1layer` → `docs/hardware/kicad/1layer/`, 139,7 × 101,6 mm, chỉ B.Cu, không via):
      đi đủ 17 net tín hiệu, 0 dây nhảy, DRC 0 vi phạm; **GND, +5V, +3V3 cố ý để hở** (ratsnest) để tự nối tay.
- [ ] ⚙ Đo khoảng cách 2 hàng chân của bo ESP32 thật trước khi đặt mạch (bản 30 chân thường 25,4 mm; nếu khác thì sửa `J2` trong script).

### Đợt 21 (2026-12-16) — trạm chạy trên mạch in; mức mưa YL-83 tính trên máy chủ
- [x] Nạp firmware 2.1.0 (`python firmware/deploy.py --port COM3`, MicroPython 1.29 có sẵn). Log: `[BOOT] ... fw 2.1.0`,
      `[SENS] I2C ['0x23', '0x76'] BMP280:1 BH1750:1` trên mạch in 1 lớp.
- [x] Cấp USB máy tính: sụt nguồn ngay sau khi đọc cảm biến (lúc bật Wi-Fi), mất cả cổng COM mỗi 2–5 s. Đổi sang **sạc dự phòng**:
      chạy liên tục từ 15:31 (5 s/bản tin); khoảng trống 16:10–16:23 do người dùng rút nguồn/mở nhà, không phải sụt nguồn.
- [x] Backend tự tính `rain_level` từ `rain_raw` lúc nhận (`ingest.rain_level_from_mv`, ngưỡng `RAIN_MV_DRY/DRIZZLE/MODERATE`
      = 3130/2600/2000 mV, đổi qua `.env`); mức board gửi khác thì lưu `extra.rain_level_board`. Lý do: YL-83 khô đo 3134 mV, chỉ
      hơn ngưỡng 4 mV; ngưỡng nằm trên máy chủ thì chỉnh được khi nhà trạm đã đóng kín. Test backend +1 (đã thử cài lỗi `>=`→`>`, test FAIL).
- [x] Build lại backend + dashboard (`docker compose up -d --build backend dashboard`), bản tin mới có `rain_level` do máy chủ tính.
- [x] **Lỗi MQTT tự ngắt mỗi 22–23 s** (233 lần ngắt, 241 cảnh báo `device_offline` từ 15:32): `mqtt.check_msg` chỉ ping khi 7,5 s
      không GỬI; gửi QoS 0 mỗi 5 s thì không bao giờ ping, broker không trả gì → trạm tự ngắt sau 1,5×keepalive. Sửa: ping cả khi
      7,5 s không NHẬN (tối đa 1 lần / 7,5 s). Test mới (keepalive 1 s, gửi 0,2 s) FAIL trên code cũ, pass trên code mới.
- [x] **MQ-2 "đứng yên" không còn là lỗi**: không khí sạch thì tín hiệu nằm ở đáy ADC (142 mV) → firmware cũ báo `FAULT_STUCK`
      sau 300 mẫu, dashboard hiện "Lỗi" (khi xịt gas vẫn báo đúng cấp 2–3). Bỏ luật này; chỉ còn lỗi mất tín hiệu / bão hoà.
      Test mới FAIL trên code cũ. Firmware 34 test pass.
- [x] Nạp **fw 2.1.1** (17:33:57). Theo dõi 6 phút: 0 lần ngắt MQTT, 0 cảnh báo `device_offline` mới, không khoảng trống > 12 s,
      `gas_ok` đúng suốt dù MQ-2 đứng yên 142 mV; API sức khoẻ cảm biến: cả 5 cảm biến "Hoạt động bình thường".
- [ ] ⚙ Quan sát: nhiệt độ trong nhà tăng ≈ 2 °C trong 15 phút sau khi đóng (29,5 → 31,5 °C, ẩm 82,7 → 72 %) — kiểm tra DHT22 có bị
      MQ-2/ESP32 làm nóng không trước khi dùng số đo trạm cho mô hình.
- [x] Xoá file cũ trên board (`gas_model.mpy`, `edge_ai.mpy`, `nowcast.mpy`, `nowcast.json`, `main_off.py`; firmware không còn
      tham chiếu) sau khi sao lưu vào `_backup_board_files_2026-12-16/`. Flash trống 1960 KB.

### Đợt 22 (2026-12-16) — đầu vào dự báo là số đo thật của trạm, không còn 4 ngày Open-Meteo
- [x] `forecast_service.station_run`: lấy số đo của **lượt chạy liên tục hiện tại** (mất dữ liệu > `STATION_RUN_GAP_MIN = 10` phút
      là lượt mới; tối đa 72 h); trạm im lặng > 15 phút thì không dự báo nhiệt/ẩm. Không đặt số giờ tối thiểu (yêu cầu người dùng:
      trạm chạy liên tục tới khi hết pin). `features.station_to_canonical`: temp DHT22, ẩm, áp suất MSL, điểm sương, nắng từ lux/110.
      Mô hình vẫn học trên Open-Meteo 2021–2025 (trạm mới có 12 giờ dữ liệu). Bỏ `_open_meteo_recent`, `USE_OPEN_METEO` →
      `USE_STATION_INPUT` (đã đổi trong `.env`).
- [x] Chạy thật: giờ 17:00 bị tính "có mưa" do xung YL-83 lúc khởi động (286 / 2645 mV, 17:02:43–17:03:06) và dao động khô
      3127–3134 mV quanh ngưỡng 3130 → LightGBM mưa 69–86 %. Sửa: `RAIN_MV_DRY` máy chủ 3130 → **3100**; giờ có mưa khi ướt
      ≥ `RAIN_WET_MIN_MINUTES = 2` phút (phút ướt = quá nửa bản tin ướt). Sau sửa: is_rain = 0, LightGBM mưa 10–31 %.
- [x] Test backend 25 → 27 (viết lại test dự báo: lượt chạy hiện tại, lượt chạy ngắn 20 phút, trạm không chạy; thêm xung mưa ngắn). Cài lỗi giả
      (bỏ cắt lượt chạy / bỏ kiểm tra trạm còn chạy / ướt 1 phút là mưa) → test FAIL. Tổng **99 test pass** (ml 29 · backend 27 · firmware 34 · dashboard 9).
- [x] Sơ đồ khối trang 1 sửa tại chỗ: Open-Meteo chỉ còn "lịch sử → huấn luyện" + ensemble; Backend thêm "Đầu vào: số đo trạm,
      lượt chạy hiện tại", Ingest tính mức mưa; nhãn DB "SQLAlchemy / số đo trạm"; nhãn Open-Meteo → Backend "ensemble mưa".
      Xuất lại PNG; slide **`VKU_SLIDE_Newbie_v2.pptx`** (trang 4 ảnh mới; không ghi đè bản cũ). Sửa `ipo.md`, `sequences.md`,
      `mqtt.md`, `diagrams.md`, `README.md`, `task.md`.
- [ ] ⚙ Rủi ro đã báo người dùng: trạm trong nhà / DHT22 có thể bị MQ-2 làm nóng (≈ 30 °C) → đầu vào lệch → dự báo lệch.

## CÒN LẠI (cần người / phần cứng — phần mềm đã xong)
- [ ] **Nhập số Google** (trang Dự báo → "Xác suất mưa so với Google") ≥ 40 giờ rồi bấm "Học lại hiệu chỉnh"; ghi % số giờ
      lệch ≤ 10 trước/sau khi học vào `task.md` (Metrics) và slide.
- [x] **Nạp firmware** có `TELEMETRY_PERIOD_MS = 5000` (2026-12-16) (`python firmware/deploy.py --port COM3`; nếu lỗi truyền thì chép từng file
      bằng `mpremote fs cp`) — hoặc đặt `telemetry_ms = 5000` ở trang Thiết bị khi trạm online.
- [x] **Nguồn trạm** (2026-12-16: chạy bằng sạc dự phòng): board tự khởi động lại khi bật Wi-Fi (POWERON_RESET) khi cấp nguồn qua USB → dùng nguồn 5 V/2 A vào VIN.
- [ ] Trạm mất kết nối MQTT (LWT) ≈ 15–20 s sau mỗi lần báo động cấp 3 (còi + đèn đỏ + đốt MQ-2) khi cấp nguồn USB → nguồn 5 V/2 A vào VIN.
- [ ] YL-83: thử ướt nửa tấm / cả tấm để chốt ngưỡng mưa vừa/to (đang ước lượng 2600/2000 mV); ghi bảng hiệu chuẩn vào `task.md` §2.2.1.
- [ ] Điền GVHD vào trang bìa slide `docs/report/VKU_SLIDE_Newbie.pptx`.
- [ ] Quay video demo theo các bước ở `task.md` §2.8 (cần trạm thật).
- [ ] Thí nghiệm khí có nhãn (`tools/label_logger.py`) → đo Recall cấp ≥ 2, báo động giả, độ trễ của **luật**;
      ghi vào `task.md` §1.8 / Metrics và slide.
- [ ] Chụp lại ảnh dashboard/Grafana khi trạm thật đã gửi dữ liệu (ảnh cũ chụp từ dữ liệu giả lập đã bị xoá).
- [ ] **Nạp firmware MicroPython lên board thật** (`firmware/README.md`): nạp MicroPython ESP32_GENERIC bằng esptool →
      `python firmware/deploy.py --port COM3` → kiểm tra log `[SENS]`, màn TFT, telemetry vào DB (`credentials.py` đã chuyển
      sẵn Wi-Fi/MQTT từ cấu hình cũ). Đo `firmware/bench_device.py` (µs/bước edge, RAM trống), ghi vào `task.md` §1.9.
- [ ] Đo đạc phần cứng (⚙ trong `task.md` §2.6 và Metrics): độ trễ edge, end-to-end Telegram P50/P95, 72 h, mất Wi-Fi, báo động giả,
      công suất; chụp ảnh lắp ráp.

## VIỆC CẦN NGƯỜI LÀM (phần cứng — Claude không làm được)
- Phần cứng của nhóm: còi active 2 chân (nối thẳng GPIO25, `BUZZER_ACTIVE_LOW = False`), màn TFT 1.8" ST7735 (SPI), LED xanh/đỏ (không có LED vàng, S8050, relay — `config.py`: `HAS_LED_YELLOW = False`, `HAS_RELAY = False`).
- MQ-2 AO nối thẳng GPIO32 (không phân áp); lắp theo `firmware/src/config.py`; đo lại `MQ2_RL_KOHM` trên module.
- `firmware/src/credentials.py` (Wi-Fi/MQTT). Nạp: `python firmware/deploy.py --port COM3` (hoặc Thonny với `--source`).
- Burn-in MQ-2 24–48 h → lệnh `calibrate` (đo R0). Hiệu chuẩn YL-83 (`RAIN_MV_*`).
- `python -m mpremote connect COM3 run firmware/bench_device.py` trên ESP32 thật để đo µs một bước luật và RAM.
- Thí nghiệm khí có nhãn bằng `tools/label_logger.py` để đánh giá luật (không huấn luyện mô hình).
- Kiểm tra báo động giả do cồn (MQ-2 nhạy chéo theo datasheet) khi thí nghiệm; cân nhắc thêm MQ-135/MQ-5.

### Giám sát so với Google (2026-12-16)
- [x] `CLAUDE.md` của dự án: luật đối chiếu (mục tiêu < 10 %, ≥ 7 ngày dữ liệu); `tools/google_check.py` ghi `ml/data/google_check.csv`.
- [x] Lịch tự động `aiot-google-check` (3 giờ/lần, khi app mở và máy thức).
- [x] Đo lần đầu (3 cặp mỗi loại): nhiệt lệch 23,3 % (CHƯA ĐẠT), mưa 16,7 điểm (CHƯA ĐẠT); ẩm chưa có cặp. 10 giờ mưa đã nhập: lệch TB 7,5 điểm
      nhưng phần lớn là giờ 0 %, một lần tra, chưa phải kết quả đánh giá.
- [ ] ⚙ Đưa trạm ra ngoài trời (chỗ râm, tránh mưa) hoặc người dùng quyết định đổi đầu vào mô hình.
- [ ] Đủ 40 giờ từ ≥ 3 ngày → Học lại hiệu chỉnh.
- [x] Trạm đưa ra ngoài trời ~22:05 16/12. 22:26 thử YL-83 bằng nước miếng (không mưa thật) → bản ghi mưa giả; khi đánh giá sai số, bỏ số liệu trước lượt chạy mới sau đó.
- [x] 22:56 16/12, lượt chạy ngoài trời đầu tiên (sau khi tắt 20,9 phút): nhiệt +1/+3/+6h = 26,0/25,5/24,8 so Google 26/25/23 (lệch TB 3,3 %); mưa 0/0/0 so 25/25/0. 3 dòng này ghi đè 3 dòng đo trong nhà cùng giờ trong `google_check.csv`.
- [ ] 16/12 23h: theo người dùng, giám sát đến khi trạm hết pin; lịch `aiot-google-check` tự tạm dừng khi trạm offline và không có số đo mới suốt 60 phút. Chưa đủ 7 ngày dữ liệu nên chưa đánh giá được mục tiêu < 10 %.
- [x] 16/12 23:18, theo phản hồi người dùng (0 % dễ hiểu là không mưa): đặt ngưỡng mưa 1,0 → 0,25 mm bằng `/app/data/rain_calib.json` (xoá file = về mặc định). Chọn trên 13 giờ Google của một đêm (MAE 10,5 so với 13,7 ở 1 mm; 0,1 mm: 15,0) — chưa kiểm định; học lại khi đủ ≥ 40 giờ từ ≥ 3 ngày.
- [x] 17/12 00:00 đo lúc trời mưa thật (YL-83 mức 2): dự báo mưa giờ đó 21 % so Google 35 %. Sửa `google_check.py`: độ ẩm giờ hiện tại giờ cũng điền cho dự báo ghi ngay trong lượt đó.
- [ ] 17/12: trạm bị vào nước ngoài mưa (vỏ cũ hở nắp + khe 22 mm). Thiết kế vỏ v2 ở `docs/hardware/enclosure/v2_chong_mua/` (hộp kín 162×146×95, nắp gờ úp, mái, lồng cảm biến lá chớp); mới dựng STL, **chưa in, chưa thử nước**.
- [ ] Vỏ v2: lồng cảm biến thêm khe dốc 15° + ống dẫn 10 mm cho tấm YL-83 (40 × 54 × 1,6 mm, người dùng đo 17/12), mái che nhỏ trên khe; mặt +x bỏ lá chớp. Kiểm tra mô hình: tấm vừa, mưa rơi không lọt qua khe. Chưa in.
- [ ] Vỏ v2 làm lại thành **một vỏ** (bo trạm có cảm biến hàn sẵn + mạch nguồn chung một khối): `than_vo.stl` 168×146×95 (lá chớp 3 mặt, 15 lỗ đáy, 6 gân kê cao 15 mm, khe tấm mưa dốc 15°), `nap.stl`, `mai.stl`; bỏ hộp kín riêng. Kiểm tra mô hình: vừa bo + linh kiện 45 mm, chỗ mạch nguồn 103×39×30, tấm mưa vừa, mưa không xuyên thẳng. Chưa in, chưa thử nước.
- [ ] Mạch nguồn đo 100×100×30 → vỏ 2 tầng: nguồn trên gân đáy, bo trên `ke.stl` (đặt lên 4 cột góc, z = 50); thân cao 105, khe tấm mưa dời lên z = 75, 8 hàng lá chớp. Kiểm tra mô hình: các chi tiết không đè nhau, bo còn 5,4 mm tới nắp (linh kiện ≤ 40 mm), mưa không xuyên thẳng. Chưa in.
- [ ] Vỏ nới tới giới hạn bàn in 18 cm: thân 170×160×125 (lòng 162×152), mái 180×170, kệ z = 57, khe tấm mưa z = 95, 10 hàng lá chớp. Kiểm tra mô hình đạt; tổng ~640 cm3. Chưa in.
- [ ] Bỏ khe tấm mưa trên thân (người dùng: nhỏ, mưa tạt vào). Thay bằng `gia_mua.stl` bắt 2 vít M3 ngoài mặt +x: khay dốc 15°, tấm lộ trời 39 mm, chụp che đầu chân cắm + lỗ dây Ø10 (miệng quay xuống, gờ nhỏ giọt; nước phải đi ngược lên 9,7 mm). Mô hình: 0/567 tia mưa tới thẳng lỗ dây, không chạm nắp/mái. Chưa in.
- [x] 17/12: bỏ 15 lỗ đáy thân theo yêu cầu, đáy kín; khí chỉ vào qua lá chớp 3 mặt (~100 cm2).
- [ ] 17/12: khe thông gió đổi sang khe ngang 4 mm có lá chớp bè ra 8 mm dốc 45° + má 2 đầu (mép lá thấp hơn đáy khe 3 mm), 10 hàng, khe chia đoạn ~20 mm để in bắc cầu được. Thân 178×176×125 (sát bàn in 180). Mô hình: 0/6804 tia mưa chiếu thẳng vào khe. Chưa in.
- [ ] 17/12: làm mỏng vỏ giữ nguyên kiến trúc (thành 2,4; lá chớp 1,6; đáy/nắp/mái 1,6; kệ dạng khung 2 mm): tổng ~497 cm3 (~5,4 lần nhà cũ). Mô hình: không chi tiết nào đè nhau, kệ tựa 4/4 cột, nhịp bắc cầu ≤ 22 mm, 0/1320 tia mưa chiếu thẳng vào khe. Chưa in, chưa thử nước.
- [ ] 17/12 11:16: trạm online lại (lượt pin từ 10:26) nhưng BMP280 + BH1750 báo hỏng (`sensor_ok` false, áp suất rỗng) → không có đầu vào nhiệt/ẩm, trạm chỉ dự báo mưa. Người dùng xác nhận BMP280 đã cháy (xem dòng dưới). DHT22 34,1 °C so Google 28 °C lúc 11:00. Đã lưu thêm 10 giờ mưa Google (12:00–21:00), tổng 50 giờ / 2 ngày → chưa học lại hiệu chỉnh.
- [x] 17/12, theo quyết định người dùng: mục tiêu < 10 % đánh giá theo **lượt pin** (mất số > 10 phút = lượt mới), báo từng lượt + cộng dồn mọi lượt; "đạt" khi cộng dồn < 10 và phủ ≥ 4 ngày khác nhau (thay cho 7 ngày). `google_check.py` thêm cột `run`, tự gán lượt từ số đo theo phút, thêm `--report`. Hiện: nhiệt 5,4 % (2/4 ngày), ẩm 1,6 % (1/4), mưa 8,2 điểm (2/4) → chưa đủ ngày.
- [x] 17/12 11:28, theo người dùng: BMP280 cháy → bỏ qua lỗi của nó (ghi trong `CLAUDE.md`). Dự báo nhiệt/ẩm dùng nhiệt + ẩm DHT22; áp suất (đầu vào bắt buộc của mô hình) thay bằng trung bình 2021–2025 theo tháng × giờ của dữ liệu huấn luyện (`ml/models/pres_climatology.json`, `tools/make_pres_climatology.py`); lượt thiếu áp suất ở bất kỳ giờ nào thì cả lượt dùng bảng này. Mô hình không huấn luyện lại. Test backend 29/29, ml 29/29. Sau khi build lại backend: có lại 15 mục dự báo; nhiệt +1 h 34,9 °C vì DHT22 đang đo 34 °C (Google 28 °C) → sai số nhiệt sẽ lớn tới khi vỏ che nắng. BH1750 cũng đang rỗng (sky = 0 ban ngày).
- [x] 17/12 11:50, người dùng duyệt: huấn luyện lại mô hình nhiệt/ẩm **bỏ áp suất, thêm dự báo Open-Meteo phát hành trước 1 ngày** (Previous Runs API; mức thay đổi nhiệt/ẩm, mây, mưa +1/+3/+6 h). Lần thử đầu dùng Historical Forecast API bị **rò rỉ** (Open-Meteo Δ MAE 0,05 °C, mưa F1 = 1) → đã khôi phục mô hình cũ, xoá dữ liệu đó. Dữ liệu mới 03/2024–12/2026 (train → 06/2025, val 07–12/2025, test 2026). So trên cùng test 2026 với mô hình cũ chạy áp suất trung bình (như trạm hiện nay), MAE cũ → mới: nhiệt +1/+3/+6 h 0,345/0,626/0,758 → 0,358/0,634/0,777 (kém 2–4 %); ẩm 2,13/3,87/4,74 → 2,18/3,77/4,48. Ở 10 % giờ đổi mạnh nhất: nhiệt +6 h 1,37 → 1,12, ẩm +6 h 8,19 → 6,44 (≈ −20 %), +1 h gần như không đổi. Đáp án là tái phân tích Open-Meteo, chưa phải số đo trạm. Triển khai bản `fc-*-202612171144`, backend lấy NWP trực tiếp (đệm 30 phút, mất mạng → coi như không đổi). Test backend 30/30 (thêm test Open-Meteo báo lạnh đi 5 °C → dự báo +6 h thấp hơn), ml 29/29. GRU chưa chạy lại (`--no-gru`), `docs/report/results_forecast.md` sinh lại không có dòng GRU.
- [x] 17/12 12:05, theo người dùng: Telegram bật (bot `@vku_aiot_station_bot`, token + chat ID trong `.env`, git bỏ qua). Tin tóm tắt dự báo đổi từ 06:00 mỗi ngày sang **3 giờ/lần** (00, 03, …, 21 giờ VN; `SUMMARY_EVERY_H`, 24 = về như cũ); tin ghi giờ gửi, có cả dòng chỉ có mưa khi trạm không gửi số. Test backend 31/31.
- [x] 17/12 12:25, luật của người dùng: báo Telegram khi trạm **mất kết nối** (tin mới: giờ nhận số lần cuối + lý do, không còn từ kỹ thuật) và khi **có lại kết nối** (mới: cảnh báo `device_online`, kèm số phút đã mất; đóng cảnh báo mất kết nối đang mở). Tóm tắt 3 giờ/lần đổi định dạng: dòng "Bây giờ" (nhiệt, ẩm, có mưa), dự báo theo giờ đồng hồ, dấu phẩy, ghi chú nhiệt trong vỏ. Test backend 32/32.

### 2026-12-17 13:50 — Nút "Gửi thời tiết qua Telegram"
- Dashboard → Thiết bị → Điều khiển thiết bị: thêm nút 📨 gửi ngay tin thời tiết (số đo hiện tại + dự báo 1/3/6 giờ, cùng mẫu tin 3 giờ/lần).
- Backend: `POST /api/notify/weather/{device_id}` (cần đăng nhập; 503 khi chưa cấu hình Telegram, 502 khi Telegram không nhận).
- Test backend 33/33, dashboard 9/9; đã build lại backend + dashboard, gửi thử thật: Telegram trả ok.

### 2026-12-17 13:55 — Link công khai cho thầy (luật mới)
- Link `https://connect-heroes-make-particles.trycloudflare.com/` (cloudflared quick tunnel → 127.0.0.1:8502 → container `vku-aiot-guest`).
- Container guest trước đó chạy ảnh cũ (tạo tay lúc 13:34, trước khi có nút Telegram). Đã đưa vào `docker-compose.yml` thành service `guest` và build lại: link đã có nút "📨 Gửi thời tiết qua Telegram" (khách phải đăng nhập mới bấm được).
- Luật ghi vào CLAUDE.md: mỗi lần sửa phải `docker compose up -d --build dashboard guest` (hoặc backend) và mở link kiểm tra.

### 2026-12-17 13:55 — Lưu bằng chứng giám sát (ảnh + số liệu)
- `tools/evidence.py` (new / add / check / note): mỗi lượt kiểm tra một thư mục `docs/evidence/google_check/<YYYY-MM-DD_HHMM>/` với ảnh chụp Google + dashboard, `google.json`, `check.txt`, `station.json`; mục lục `INDEX.md`.
- Lịch `aiot-google-check` và CLAUDE.md (bước 6) đã thêm việc lưu bằng chứng bắt buộc.
- Lượt thử 13:52: Google 13:00 28 °C, ẩm 72 %, mưa 0 %. Nhập thêm mưa 23:00 (15 %) và 00:00 18/12 (5 %), các giờ 13–22 đã nhập ở lượt 12:28.
  Cộng dồn: nhiệt 11,34 % CHƯA ĐẠT (n=12, 2 ngày; lượt pin hiện tại 17,2 % do DHT22 trong vỏ nóng ~34 °C so với Google 28 °C); ẩm 4,87 % (1/4 ngày); mưa 9,56 điểm (2/4 ngày).

### 2026-12-17 14:00 — Trang "Bằng chứng" trên dashboard và link công khai
- Dashboard thêm trang **Bằng chứng** (`?page=evidence`): bảng tóm tắt sai số cộng dồn mọi lượt, chọn lượt để xem 5 ảnh chụp, `check.txt`, bảng số Google, nút tải các file JSON.
- `docker-compose.yml`: gắn `./docs/evidence/google_check` (chỉ đọc) vào `dashboard` và `guest`, nên lượt kiểm tra mới hiện ngay, không cần build lại.
- Test dashboard 11/11 (thêm test trang Bằng chứng). Đã build lại dashboard + guest; mở link công khai thấy đủ 5 ảnh của lượt 13:52.

### 2026-12-17 14:20 — Tin "có lại kết nối" ghi đúng thời gian mất
- 14:07: Wi-Fi nghẽn ~22 s (trạm không reset: uptime 12 352 s, reconnects 1→2), trạm tự kết nối lại; broker phát LWT khi đóng phiên cũ → cặp tin mất/có lại kết nối, tin sau ghi "khoảng 0 phút". Mất 4 mẫu seq 19834–19837.
- Sửa `alert_service.mark_seen`: thời gian mất tính từ mẫu số đo cuối cùng trước khi mất (không từ lúc broker báo), `fmt_duration`: dưới 1 phút ghi giây, dưới 1 giờ ghi phút, còn lại giờ + phút.
- Test backend 34/34; build lại backend.


### Đợt 23 (2026-12-17) — đồng bộ task.md, README, tài liệu, sơ đồ, slide
- `task.md`: khối TRẠNG THÁI viết lại (mô hình mới, giám sát Google theo lượt pin ≥ 4 ngày, Telegram, link công khai, BMP280 cháy, 108 test); §1.3 feature (55, Open-Meteo Previous Runs, bỏ áp suất); §1.5 bảng kết quả test 2026 (thêm Open-Meteo Δ, bỏ GRU vì chưa chạy lại); §2.3 số test; §2.7 Telegram ✅; Metrics KPI.
- `README.md`: mô tả, lệnh tải dữ liệu `--nwp`, số test, bảng kết quả, bản cho khách / cloudflared, slide v3, thư mục bằng chứng.
- `docs/architecture/ipo.md`, `diagrams.md`: đầu vào dự báo, 7 trang, kênh Telegram mới.
- `docs/report/results_forecast.md` + `train_forecast.write_report`: tiêu đề "test 2026", ghi đúng khoảng val (trước ghi nhầm "test 2025", "val 2024").
- Sơ đồ khối trang 1 (sửa tại chỗ 7 ô): BMP280 (đã cháy), đầu vào dự báo + Open-Meteo, Telegram (khí, kết nối, tóm tắt 3 giờ), Open-Meteo Previous Runs, ml 03/2024–2026, nhãn "ensemble + NWP", dashboard "Trang Bằng chứng" → `system_block_diagram-1.png`.
- Slide **`VKU_SLIDE_Newbie_v3.pptx`** (v2 giữ nguyên): trang 4 ảnh sơ đồ mới + chữ Cloud/Offline; trang 1 "Đà Nẵng, 12/2026". `validate.py` PASSED; xem lại trang 4 bằng PowerPoint export.
- Test: ml 29 · backend 34 · firmware 34 · dashboard 11 = **108 pass**. Bản sao trước khi sửa: `_backup_sync_2026-12-17/`.

### 2026-12-17 16:00 — Nhãn riêng cho tin kết nối trên dashboard
- Trang Cảnh báo và ô "Cảnh báo gần đây" (Tổng quan): `device_offline` → "🔴 Mất kết nối · Trạm mất kết nối", `device_online` → "🟢 Có lại kết nối", `sensor_fault` → "⚠ Cảm biến lỗi", kèm nội dung tin (giờ nhận số cuối, thời gian mất). Trước đó tin mất kết nối hiện "1 · Chú ý" giống gas cấp 1. Cảnh báo khí giữ thang 4 cấp; bộ lọc "Cấp" chỉ áp cho cảnh báo khí.
- Test dashboard 12/12 (thêm `test_connection_events_have_own_labels`), tổng 109. Build lại dashboard + guest, link công khai hiển thị đúng.

### 2026-12-17 15:40 — Link công khai tự đăng nhập admin như localhost
- Theo yêu cầu người dùng (đã được báo: ai có link/QR cũng bấm được thử còi, khởi động lại, đổi ngưỡng, gửi Telegram): service `guest` thêm `DASHBOARD_USER/DASHBOARD_PASS` giống `dashboard`. Tạo lại container; mở link thấy "👤 admin" và đủ nút điều khiển.
- Sửa CLAUDE.md, task.md, README, ipo.md (trước ghi "không tự đăng nhập admin").

### 2026-12-17 15:45 — Bộ lọc trang Cảnh báo có nhãn kết nối
- Ô lọc gồm 4 cấp khí (3 · Nguy hiểm … 0 · Bình thường) + "🔴 Mất kết nối", "🟢 Có lại kết nối", "⚠ Cảm biến lỗi". Mặc định chọn cấp 3/2/1 + mất/có lại kết nối. Cấp chỉ áp cho cảnh báo khí; tin sự kiện lọc theo loại.
- Test `test_connection_events_have_own_labels` thêm bước bỏ chọn "Mất kết nối" → tin đó ẩn, tin khí và tin có lại kết nối còn. Dashboard 12/12. Build lại dashboard + guest; link công khai hiển thị đúng.

### 2026-12-17 15:46 — Hết pin sạc dự phòng (người dùng xác nhận)
- Lượt pin 10:26 → 15:46:27 (board chạy liên tục từ 10:44, ~5 giờ; 2 lần đứt MQTT ngắn 14:07, 14:46). Broker 15:46:52 "exceeded timeout"; Telegram "Trạm mất kết nối" gửi 15:46:53. Trạm rời Wi-Fi (không ping được, không còn trong ARP).
- Sai số lượt này so với Google: nhiệt 18,29 % (n=9), ẩm 9,85 % (n=2), mưa 8,79 điểm (n=12). Cộng dồn: nhiệt 13,15 % CHƯA ĐẠT (2 ngày), ẩm 7,08 % (1/4 ngày), mưa 9,30 điểm (2/4 ngày).
- Ping 15:08–15:46: trạm mất phản hồi ngắn ~30 lần, router (phía máy tính) ~7 lần → Wi-Fi 2,4 GHz của trạm kém ổn định hơn.

### 2026-12-17 16:15 — Phân loại mất kết nối ngắn (Wi-Fi) / lâu (hết pin, rút nguồn) qua Telegram
- Theo yêu cầu người dùng, dùng mốc đã có `STATION_RUN_GAP_MIN` = 10 phút (mốc chốt lượt pin):
  - `AlertService.check_long_offline` (chạy cùng `check_offline` 15 s/lần): offline quá 10 phút, có cảnh báo `device_offline` đang mở, chưa có `device_down` → tạo `device_down` "🪫 Trạm mất kết nối lâu: hết pin hoặc rút nguồn", gửi Telegram một lần.
  - `mark_seen`: có lại < 10 phút → "Mất kết nối ngắn … Nguyên nhân: Wi-Fi chập chờn, lượt pin vẫn tiếp tục"; ≥ 10 phút → "Mất kết nối lâu … hết pin hoặc rút nguồn; bắt đầu lượt pin mới". Đóng cả `device_offline` và `device_down`.
  - Dashboard: nhãn + bộ lọc "🪫 Mất kết nối lâu".
- Test backend 35 (thêm `test_long_offline_reported_as_power_loss`), dashboard 12 → tổng 110. Build lại backend + dashboard + guest. Ngay khi chạy, trạm đang tắt từ 15:46 (hết pin) → tin 🪫 gửi Telegram lúc 16:14:45 (ok).

### 2026-12-17 16:30 — Phân loại có lại kết nối 3 mức (người dùng chọn)
- Dưới 1 phút (`OFFLINE_AFTER_S` = 60 s): "Wi-Fi chập chờn"; 1–10 phút: "nguyên nhân chưa rõ: mất Wi-Fi lâu hoặc trạm khởi động lại", lượt pin tiếp tục; quá 10 phút (`STATION_RUN_GAP_MIN`): tin 🪫 "hết pin hoặc rút nguồn", có lại = lượt pin mới.
- Test backend 36 (thêm `test_reconnect_after_few_minutes_is_unclear_cause`), tổng 111. Build lại backend.

### 2026-12-18 11:30 — Lượt pin 21:54 → 05:02, dòng mưa nhập nhầm giữ nguyên
- Lượt pin thứ 3 trên sạc dự phòng: 17/12 21:54 → 18/12 05:02 (khoảng 7 giờ 8 phút), 1 lần ngắt ngắn 42 s lúc 01:39 (Wi-Fi). Tin 🪫 gửi lúc 05:12; lịch `aiot-google-check` tự tạm dừng lúc 06:28.
- Lượt kiểm tra 03:28 ghi trùng ô 07:00 18/12: `google_rain_obs` id 76 = 20 % (đúng Google), id 77 = 10 % (nhập nhầm); và nhập lại 07–09 giờ đã nhập lúc 00:31. Lúc đầu người dùng chọn để nguyên; **12:10 người dùng yêu cầu xoá** ("ghi nhầm thì xoá đi") → đã xoá đúng dòng id 77 khỏi `google_rain_obs` (bản sao trước khi xoá lưu ở thư mục tạm của phiên). Ô 07:00 còn id 70 và 76, đều 20 % như Google.
- Cộng dồn (lượt 03:28): nhiệt 16,29 % CHƯA ĐẠT (3 ngày), ẩm 8,79 % (2/4 ngày), mưa 8,66 điểm (3/4 ngày).

### 2026-12-18 12:00 — Trạm không gửi số vẫn dự báo nhiệt/ẩm (người dùng yêu cầu)
- Trước: trạm im quá `STATION_FRESH_MIN` (15 phút) thì bỏ dự báo nhiệt/ẩm, chỉ còn mưa ensemble.
- Nay: đầu vào dự phòng = số Open-Meteo theo giờ 3 ngày gần nhất tới giờ hiện tại (`fetch_recent`, đệm 30 phút, bỏ giờ tương lai), cùng mô hình (vốn học trên Open-Meteo), nguồn `open-meteo` / `open-meteo+ensemble`. Cờ `USE_OPENMETEO_FALLBACK` (mặc định bật, test tắt). Dashboard trang Dự báo và tin Telegram ghi rõ "nhiệt ngoài trời, thường thấp hơn số đo trong vỏ trạm".
- `tools/google_check.py`: nhiệt/ẩm lúc trạm không gửi số báo riêng, không cộng dồn; dòng có lượt trống được gán lại mỗi lần. Lý do: lượt 03:29 gán nhầm "không gửi số" vì **đồng hồ trạm lùi ~200 s sau lần nối lại 01:39** (received_at − ts từ ~1 s lên ~200 s tới hết lượt; trùng ts 01:37:04–01:38:49 với seq khác). Gán lại xong cộng dồn không đổi: nhiệt 16,29 %, ẩm 8,79 %, mưa 8,66.
- Test backend 37 (thêm `test_forecast_from_open_meteo_when_station_offline`), tổng 112. Build lại backend + dashboard + guest; chạy thật lúc 11:28: `open-meteo+ensemble`, +1h 27,7 °C / 73 %; link công khai hiện ghi chú nguồn.
- Chưa sửa: nguyên nhân đồng hồ firmware lùi 200 s sau khi nối lại.

### 2026-12-18 12:40 — Lỗi đồng hồ trạm lùi ~200 s: nguyên nhân và fw 2.1.2 (chưa nạp)
- Bằng chứng: lúc ~01:39 18/12 trạm **khởi động lại** (seq nhảy 23953 → 24001, tức đầu khối 100 đọc lại từ `seq.txt`; dừng gửi 01:38:49, nối lại 01:39:29; broker "already connected, closing old connection"). Sau đó `received_at − ts` từ ~1 s lên ~200 s tới hết lượt; ts 01:36:07–01:38:49 bị trùng.
- Nguyên nhân: sau khi khởi động lại, ESP32 lấy giờ từ RTC giữ bằng dao động RC (sai ~1,5 %: 200 s / 3 giờ 42 phút từ lần đặt giờ 21:57); `net.py` chỉ gọi NTP khi `has_time()` sai nên không sửa. Lý do khởi động lại chưa rõ (watchdog do vòng lặp treo hoặc sạc dự phòng sụt áp): trạng thái `reset_reason` không lưu lịch sử.
- Ảnh hưởng: giờ số đo lệch ~3 phút; tin "có lại kết nối" có thể tính thời gian mất dài thêm 200 s (phân loại sai mức); lệch lớn dần nếu chạy lâu (24 h → ~22 phút, quá `STATION_FRESH_MIN` thì backend coi trạm đã ngưng).
- Sửa (fw **2.1.2**): `_ntp_due` — đồng bộ ngay sau mỗi lần khởi động dù RTC còn giờ, lại mỗi `NTP_RESYNC_MS` (1 giờ), lỗi thì thử lại sau `NTP_RETRY_MS` (60 s). 3 test mới `firmware/tests/test_net_time.py`; cài lại logic cũ vào bản sao thư mục tạm → cả 3 FAIL. `deploy.py --check` biên dịch được. Firmware 37 test, tổng 115.
- **Đã nạp 12:40 18/12 qua Wi-Fi (OTA), lần đầu dùng OTA trên board thật.** USB không dùng được: cắm 2 cáp, board có điện (khởi động lại) nhưng Windows không thấy thiết bị nào (không CH9102/COM3, không sự kiện PnP) → nghi cáp chỉ sạc hoặc giắc USB trên board lỏng. Cách làm: `deploy.py --ota firmware/build/ota` (18 file, không có `credentials.py`), `http.server 8099` (8080 đã bị AgentService giữ), `POST /api/devices/station01/cmd {"cmd":"ota","url":"http://192.168.2.125:8099/manifest.json"}`. Trạm tải đủ 18 file trong 4 s rồi tự khởi động lại; tắt máy chủ tạm sau đó.
- Kiểm tra sau nạp: status fw **2.1.2**, `idf_free_heap` 14636 (như cũ), `received_at − ts` TB 1,56 s / max 2,46 s, không khoảng hở > 8 s, 1 lần nối MQTT. Chưa thấy trực tiếp NTP chạy (không có cổng nối tiếp để xem log); sẽ biết qua độ lệch giờ ở lần khởi động lại sau hoặc sau 1 giờ.
- Loạt tin "mất kết nối ngắn" 12:37–12:40 là do cắm rút cáp (trạm khởi động lại) và lần khởi động lại sau OTA, không phải Wi-Fi. Bật lại lịch `aiot-google-check`.

### 2026-12-23 17:44 — Trạm chuyển sang Wi-Fi hotspot của laptop (người dùng yêu cầu)
- Hotspot Windows (Mobile hotspot) của laptop: tên `test99`, băng tần 2,4 GHz đặt cố định (đọc qua WinRT), laptop trong mạng này luôn có IP **192.168.137.1** nên broker ở đó, cổng 11883.
- `firmware/src/credentials.py` (git bỏ qua) viết lại: mỗi lần khởi động quét Wi-Fi (2 lần); **thấy `test99` thì dùng hotspot + broker 192.168.137.1, không thấy thì dùng Wi-Fi nhà** `Tro Bao Tran T4.1` + broker 192.168.2.125. Chọn mạng chỉ lúc khởi động. Đường lùi này có vì cổng USB board vẫn hỏng: nếu hotspot lỗi, tắt hotspot rồi rút/cắm nguồn trạm là về lại Wi-Fi nhà. Bản gốc lưu thư mục tạm của phiên (`bak_cred_2026-12-23`). Kiểm tra logic bằng `network` giả: 5 tình huống đúng; `mpy-cross` biên dịch được.
- Nạp bằng OTA chỉ gồm `credentials.py` (manifest `cred-2026-12-23`), máy chủ HTTP tạm gắn riêng 192.168.2.125:8099 rồi tắt. Trạm tải 17:44:25, khởi động lại, **nối hotspot sau ~12 s** (khách của hotspot: MAC ec:e3:34:23:21:44, 192.168.137.213, RSSI −18/−23), fw 2.1.2, bộ nhớ Wi-Fi 14,7 KB, không khoảng hở sau 17:45:10.
- Lần khởi động lại thứ hai 17:45:10 có `reset_reason` = 1 (mất điện rồi có lại), không phải lỗi firmware; nghi dây nguồn/giắc.
- Lưu ý khi dùng: hotspot phải bật **trước** khi cấp nguồn cho trạm; Windows có thể tự tắt hotspot khi không có thiết bị; ở trường laptop cần có Internet cho link và Telegram.

### 2026-12-23 17:57 — Đổi sang board ESP32 mới (USB tốt), nạp fw 2.1.2 qua COM5
- Board cũ không còn nhận USB (2 cáp). Board mới: ESP32 thường, flash 4 MB, MAC 5c:01:3b:9c:f7:30, cầu USB CP210x → **COM5**, đã có MicroPython 1.29.0 ESP32_GENERIC nên không nạp lại MicroPython.
- Trên board mới có sẵn `boot.py`, `config.py`, `main.py` của **dự án khác** (ESP32 + DHT → Node-RED qua MQTT); đã sao lưu vào `_backup_board_moi_2026-12-23/` trước khi ghi đè. `deploy.py` tự xoá `config.py` cũ nên không che `config.mpy`.
- `python firmware/deploy.py --port COM5`: 19 file (18 firmware + `credentials.py` ưu tiên hotspot `test99`, lùi về Wi-Fi nhà). Log nối tiếp: chọn `test99` → broker 192.168.137.1; **NTP chạy ngay sau khởi động** (pool.ntp.org ETIMEDOUT, time.google.com thành công) — bằng chứng đầu tiên cho sửa NTP của fw 2.1.2; MQTT nối; hotspot ghi nhận 5c:01:3b:9c:f7:30 ở 192.168.137.248.
- Backend: online, fw 2.1.2, idf_free_heap 14812, RSSI −31, trễ ~2 s. Cảm biến: **DHT22 không có số** (`sensor_ok.dht` false: chưa cắm hoặc sai chân GPIO 4), YL-83 có số (3145, khô), MQ-2 142 mV (đáy ADC, giống lúc không khí sạch nên chưa biết đã cắm hay chưa), BMP280/BH1750 không có (đúng như cũ).
- Chưa commit. Chưa hiệu chuẩn MQ-2: bảng `device_configs` trống và chưa có lệnh calibrate nào, `gas_rs_r0` = 17,106 trùng board cũ nên board cũ cũng chưa hiệu chuẩn; cần quyết định có hiệu chuẩn không.

### 2026-12-23 18:10 — Rà đồng bộ tài liệu
- Mã đã commit và push tới `3359284` (20/12): dự báo `open-meteo`, NTP fw 2.1.2, 115 test pass (ml 29, backend 37, firmware 37, dashboard 12) — chạy lại 18:07, đều pass.
- Sửa cho khớp: `task.md` (TRẠNG THÁI 23/12: hotspot, board mới COM5, dự báo khi trạm im, link công khai chết), `firmware/README.md` (OTA cổng khác + credentials chỉ gồm 1 file, quét hotspot, NTP), `docs/architecture/ipo.md` (IPO-4 nguồn Open-Meteo khi trạm im).
- **Chưa làm** (cần người dùng quyết): sơ đồ khối draw.io chưa có luồng Open-Meteo→backend lúc trạm im; slide `VKU_SLIDE_Newbie_v3.pptx` (17/12) chưa nói tới dự báo dự phòng, hotspot, NTP, board mới (làm slide `_v4` + vẽ lại sơ đồ nếu "đồng bộ dự án" đầy đủ); link công khai đang chết; chưa commit các sửa 18–23/12 của PROGRESS/task/README/ipo.

### 2026-12-23 18:30 — Đồng bộ đầy đủ (người dùng tự commit/push)
- `system_block_diagram.drawio` sửa tại chỗ (chỉ đổi chữ ô ESP32, Backend, Open-Meteo và nới 3 ô dưới); vẽ lại `system_block_diagram-1.png`. Thêm: NTP mỗi giờ, Wi-Fi hotspot laptop lùi về Wi-Fi nhà, đầu vào dự báo "trạm + NWP (trạm im: Open-Meteo)".
- Slide mới **`VKU_SLIDE_Newbie_v4.pptx`** (v1–v3 giữ nguyên): trang 4 thay ảnh sơ đồ, chữ Edge và Cloud ghi hotspot/NTP/dự báo khi trạm im. Kiểm bằng PowerPoint, validate đạt.
- Cập nhật `README.md`, `task.md`, `docs/architecture/diagrams.md`. Sao lưu bản cũ ở `_backup_sync_2026-12-23/`.
- Mục "chưa làm" của ghi chú 18:10 nay đã xong, trừ link công khai (đang chết) và commit/push (người dùng tự làm).

### 2026-12-23 18:45 — Link công khai chạy lại
- `cloudflared` đã tắt (không rõ lý do), link cũ `connect-heroes-make-particles` chết. Người dùng đồng ý chạy lại: link mới **`https://flood-messaging-style-scotland.trycloudflare.com/`** → container `guest`, trả 200 và đúng trang Streamlit. **Mã QR cũ không dùng được, cần in QR mới cho thầy.** Đã sửa link trong `CLAUDE.md`, `task.md`. (Các dòng cũ trong PROGRESS giữ nguyên làm lịch sử.)

### 2026-12-24 — Báo cáo và slide: vẽ lại sơ đồ, thêm nội dung, đổi tên demo
- Vẽ lại 5 sơ đồ trắng đen (khối, luồng cảnh báo khí, CSDL, đấu dây 2 trang), bản Việt và `_en`; file `.drawio` sinh bằng script rồi vẫn sửa tay được. Đã thay vào 2 báo cáo và 2 bộ slide (VN, EN).
- Báo cáo (VN + EN) thêm: Hình 3.1 luồng cảnh báo khí (mục 3.6), Bảng 3.3 tham số luật khí, mục 2.7 Docker Compose (Bảng 2.5), mục 5.7 sự cố mưa vào mạch (Hình 5.6, Bảng 5.8), thêm từ viết tắt. Người dùng xác nhận: BMP280 cháy và BH1750 hỏng sau khi dính nước, trước đó chạy bình thường.
- Header báo cáo: Khoa (trái), GVHD (phải), tên chương + số trang ở footer. Tên khoa EN: Faculty of Electronics and Computer Engineering.
- `demo/`: đổi tên 32 file theo nội dung; bảng tên cũ → mới ở `demo/_ten_cu_ten_moi.txt`.
- Chưa commit.

### 2026-12-24 — Dashboard tiếng Anh, thay ảnh báo cáo/slide EN

- Dashboard (localhost + link công khai) chuyển hết sang tiếng Anh. Tin tiếng Việt từ backend/CSDL/nhật ký giám sát được dịch lúc hiển thị (`dashboard/i18n.py`), dữ liệu gốc giữ nguyên. Thêm câu mới ở backend thì thêm luật dịch vào file này.
- Test dashboard 21/21 đạt (chạy trong container), có test bắt chữ tiếng Việt còn sót ở cả 7 trang.
- Hình 5.3–5.5 (báo cáo EN) và slide 17–19 (EN): dựng lại giao diện tiếng Anh từ số thật trong CSDL đúng thời điểm ảnh gốc (13:30 17/12, 18:29–18:30 18/12). RSSI −55 dBm lấy từ ảnh gốc vì CSDL không lưu.
- Bỏ phần vỏ chống mưa (chưa làm thật) khỏi báo cáo và slide EN. Hai file tiếng Việt không sửa nữa.
- Chưa commit.

### 2026-12-24 — Slide EN: thay ô chữ và biểu đồ Python bằng kết quả thật

- Slide 4, 13, 14, 21, 22, 26: dùng ảnh thật trong `demo/`, dashboard dựng lại từ CSDL đúng thời điểm (16/12 17:23 khí 5166 ppm; 17/12 13:30 BMP280, BH1750 lỗi), bảng kết quả trang Models, nhật ký so với Google, ảnh terminal chạy test.
- CSDL: áp suất và ánh sáng có số tới 00:16 17/12 (mức mưa 2), sau đó mất hẳn.
- Test 124 đạt: ml 29, backend 37, firmware 37, dashboard 21 (chạy trong container, chung mạng Mosquitto).
- Chưa commit.

### 2026-12-24 — Firmware 2.1.3: MQ-2 bão hoà không còn làm tắt còi

- Lỗi: MQ-2 > 3250 mV trong 5 mẫu → `FAULT_SATURATED` → `gas_ok = False` → cấp bị ép về 0, còi tắt khi khí rất đậm.
- Thực tế chưa từng xảy ra: trần ADC đo qua kênh YL-83 là 3134 mV (board cũ), 3145 mV (board mới, 184 mẫu); MQ-2 cao nhất 3079 mV.
- Sửa ở `station.py`: bão hoà vẫn chạy luật và gửi `sensor_fault`; chỉ mất tín hiệu (< 5 mV) mới đưa cấp về 0. Giữ mốc 3250 mV.
- Thêm 2 test (bão hoà giữ còi rồi tự tắt khi hết khí; mất tín hiệu thì im). Test bão hoà FAIL trên code cũ. Firmware 39 pass, đối chiếu luật khí (ml) 2 pass, chạy bằng `.venv` (Python hệ thống thiếu `mpy_cross`, `aiot_ml`).
- **Đã nạp board** qua USB COM5 (15:48, MAC 5c:01:3b:9c:f7:30): khởi động 2.1.3, Wi-Fi `test99`, NTP, MQTT đều nối; DHT22, YL-83, MQ-2 có số. I2C không thấy BMP280/BH1750 (đã hỏng từ trước).
- Sau khi nạp, MQ-2 có 2 đợt tăng từ nền 142 mV (người dùng xác nhận: thử bằng bật lửa): 15:49:30 đỉnh 2805 mV, còn trong 60 s làm nóng nên không báo động; 15:50:10–15:50:20 đỉnh 2926 mV (5759 ppm), trạm báo cấp 3 rồi tự về 0.
- ⚙ Chưa thử bão hoà bằng khí thật trên board. Chưa commit.

### 2026-12-24 — Telegram: ngừng nhắc khi hết khí, tin dễ hiểu

- Lỗi (người dùng phát hiện khi thử bật lửa): khí về cấp 0 lúc 15:50:20 nhưng 15:51, 15:52 vẫn "[NHẮC LẠI] NGUY HIỂM", vì `reminders()` chỉ xét đã ack chưa, không xét `resolved_at`.
- Sửa `alert_service.py`: chỉ nhắc cảnh báo **khí** cấp 3 **chưa kết thúc** và chưa ack. `sensor_fault` không nhắc (từ fw 2.1.3 có thể mang cấp 3 khi MQ-2 bão hoà, không bao giờ có `resolved_at`).
- Sửa `notifier.py`: đổi mã (`led_red_solid`, `gas_ppm>2000`, `edge`…) thành câu tiếng Việt, chỉ nêu ngưỡng cao nhất; CSDL vẫn giữ mã gốc. Nút hiện tên Telegram của người bấm; CSDL vẫn lưu username/mã số vì dashboard công khai.
- Thêm 8 ca test, đều FAIL trên code cũ. Backend 45 pass. Build lại backend; không cần nạp board, không cần build dashboard/guest.
- Chưa commit.

### 2026-12-24 — Telegram: luôn báo "ĐÃ AN TOÀN" khi khí về cấp 0

- Người dùng thử khí bật lửa lúc 16:03 (fw 2.1.3): đỉnh 3033 mV (7013 ppm), tin đỏ tới Telegram sau 3,4 s kể từ mốc giờ của trạm (1 lần đo). Trạm hạ cấp 3 → 1 → 0 nên **không có tin kết thúc**: backend chỉ xét cấp ngay trước đó.
- Sửa `alert_service.py`: đợt khí đã có cảnh báo cấp 2–3 thì khi về 0 luôn gửi một tin, không bị thời gian chờ 120 s chặn (hai đợt sát nhau vẫn có đủ tin). Đợt chỉ cấp 1 không gửi, vì không có tin báo động.
- Tin mới: "🟢 ĐÃ AN TOÀN — Khí đã xuống dưới ngưỡng", kèm câu nhắc mở cửa và kiểm tra nguồn khí (người dùng chọn chữ "đã an toàn").
- Thêm 5 ca test (4 ca FAIL trên code cũ). Backend 50 pass, đã build lại backend.
- **Thử lại bằng khí bật lửa 16:32:** cấp 0 → 2 → 3 → 1 → 0, đỉnh 3031 mV (6981 ppm). Telegram nhận đủ tin cam, đỏ (3,3 s) và "ĐÃ AN TOÀN" (3,3 s sau khi trạm về cấp 0), đúng đường 3 → 1 → 0 trước đây bị thiếu tin.
- ⚙ Còn lại: việc ngừng nhắc chưa kiểm chứng được trên thực tế, vì cả hai lần thử đều ack trước mốc nhắc 60 s (test đã phủ). Giới hạn đã biết: MQ-2 đứt dây giữa lúc báo động cũng làm cấp về 0 nên vẫn gửi tin an toàn, kèm tin lỗi cảm biến.
- Chưa commit.

### 2026-12-24 — Báo cáo và slide EN: sửa chỗ sai, thêm công thức, 3 lưu đồ, slide mới

- Lưu đồ mới `docs/architecture/flowcharts_en.drawio` (firmware 2 luồng, luật khí 4 cấp, dự báo). Sửa tại chỗ `system_block_diagram_en.drawio`: khoá telemetry `(device_id, ts, seq)`, bỏ "< 1 s", thêm bước về cấp 0 và tin an toàn.
- Báo cáo EN (38 trang): 19 công thức có đánh số, 3 lưu đồ, mục 5.8 thử khí bật lửa; sửa theo code: fw 2.1.3, luật mức mưa, bão hoà MQ-2, θ = 0,25 mm chọn tay, isotonic chưa bật, Email chưa cấu hình, link `guest` điều khiển được trạm, R0 chưa hiệu chuẩn nên ppm là ước lượng.
- Slide EN 28 → 38: 3 lưu đồ, bảng cấp khí, 2 slide công thức, dữ liệu huấn luyện, thử tải, thử khí, hạn chế. Hai video đổi phụ đề sang tiếng Anh; ảnh test cập nhật.
- Test 139 đạt: ml 29, backend 50, firmware 39, dashboard 21. Ảnh terminal ở slide 36 vẽ lại từ kết quả của lần chạy này.
- Mưa so với Google: 102 lượt nhập lệch 9,64 điểm; tính mỗi giờ một lần (51 giờ, 4 ngày) là **10,93 điểm, quá 10**. Đã đủ điều kiện "Học lại hiệu chỉnh", chưa bấm.
- Hai file tiếng Việt không sửa. Chưa commit.

### 2026-12-24 — Ghi nguồn công thức vào báo cáo, slide EN và thư mục docs

- Thêm 7 PDF vào `docs/`: datasheet MQ-2 (Hanwei), ví dụ MQ-2 của thư viện MQUnifiedsensor, Suomela (lọc trung vị), NIST (EWMA, bình phương tối thiểu), Sensirion (điểm sương), NIOSH (LPG).
- Dự báo mưa, nhiệt, ẩm chỉ dẫn 4 bài báo có sẵn trong `docs/` (người dùng yêu cầu). Cả 4 bài không có: khoảng 95 % (1,96·RMSE), tỉ lệ ensemble (4.3), cộng điểm YL-83 (4.4). Báo cáo ghi (4.3), (4.4) là công thức của nhóm; (4.2) ghi giả định sai số phân bố chuẩn.
- Báo cáo thêm mục [15]–[19]; slide 9, 23 ghi nguồn cạnh công thức, slide 8 ghi nguồn ngưỡng ppm, thêm slide 38 "References (2/2)" (39 slide).
- Chưa commit.

### 2026-12-24 — Rút gọn phần khí gas trong báo cáo, slide EN

- Người dùng thấy quá nhiều file và phần khí khó hiểu. `docs/` chỉ giữ 3 PDF nguồn: MQ-2, MQUnifiedsensor, NIOSH; bỏ 4 PDF (lọc trung vị, NIST ×2, điểm sương).
- Lưu đồ khí vẽ lại: so ppm với 2000/1000/300 → cấp 3/2/1/0. Luật phụ (ppm tăng nhanh, nhiệt tăng, trễ 15 %, 3/5 mẫu) chỉ còn ở Bảng 3.3 của báo cáo.
- Báo cáo còn 14 công thức (bỏ R0, trung vị, độ dốc, luật cấp dạng công thức, max), tài liệu tham khảo [1]–[18]. Slide 9 còn 4 bước: lọc → Rs → ppm → cấp; danh mục slide [1]–[11].
- Firmware và backend không đổi. Chưa commit.

## 2026-12-24 — Bản tiếng Việt làm lại cho giống bản tiếng Anh (người dùng yêu cầu)

- `BAOCAO_AIoT_Python_DoAn.docx` (38 trang, 14 công thức, nguồn [1]–[18]) và `VKU_SLIDE_AIoT_Python_DoAn.pptx` (39 slide): cùng nội dung, số liệu, công thức, thứ tự với bản tiếng Anh; dùng lại câu chữ bản Việt cũ khi còn đúng. Bỏ phần "vỏ chống mưa làm lại" (chưa làm thật), 115 → 139 test.
- Lưu đồ mới `docs/architecture/flowcharts.drawio` (+3 PNG). Sửa tại chỗ `system_block_diagram.drawio`: khoá telemetry `device_id, ts, seq`; luồng khí bỏ "< 1 s", thêm bước 13–14.
- Slide 28, 29 dùng bảng lấy từ `results_forecast.md` và 4 dòng cuối `check.txt` lượt 18/12 18:28. Video là bản gốc phụ đề tiếng Việt.
- Còn chữ tiếng Anh: ảnh dashboard ở slide 18 và ảnh cấp 3 ở slide 36 (không có ảnh gốc tiếng Việt).
- Đã xem bản xuất PDF của cả hai file; chưa phát thử video trong PowerPoint. Hai file tiếng Anh không đổi. Chưa commit.
- Slide 20 (cả bản Việt và Anh): thay bằng video `demo/Video trong nhà 01 mái che trên tay và dashboard.mp4` (người dùng yêu cầu): xịt khí bật lửa, dashboard lên cấp 3. Giữ nguyên thời lượng 14,5 s và âm thanh gốc, thêm nền mờ hai bên và phụ đề theo từng ngôn ngữ.
- Bỏ số "22 mm" của khe hở dưới mái ở slide 17, mục 5.7 và Bảng 5.8, cả bản Việt và Anh (người dùng yêu cầu).
- Slide 15: chú thích ảnh mạch in đổi thành "Mạch PCB" / "PCB" (người dùng yêu cầu).
- Slide 15 (cả hai bản): ảnh mạch thay bằng `demo/Ảnh phần cứng 03 mặt sau mạch in nền sáng.jpg` (người dùng yêu cầu).
- Slide 4: chú thích "tại edge" / "at the edge" đổi thành "tại trạm" / "on the station" (người dùng yêu cầu).
- Slide 8, 9, 23 (cả hai bản): thêm link mở nguồn công thức ở cuối slide (đường dẫn tương đối tới `docs/*.pdf`, file báo cáo, trang NIST). Slide phải nằm cùng thư mục với `docs/` và file báo cáo thì link mới mở được. Đối chiếu: 12/14 công thức báo cáo có trên slide; thiếu (3.2) điểm sương và (4.7) sai số cộng dồn.
- Slide 9 thêm công thức điểm sương (3.2), slide 23 thêm sai số cộng dồn (4.7), slide 38 thêm tài liệu [12] Sensirion; thêm `docs/Sensirion Dew-point Calculation.pdf`. Cả hai bản slide nay có đủ 14/14 công thức của báo cáo.
- Slide 9, 23: bỏ link tới file báo cáo, chỉ giữ link nguồn công thức (người dùng yêu cầu).
- Báo cáo (cả hai bản) xếp lại còn 3 chương theo yêu cầu người dùng: chương 3 cũ → mục 2.7, chương 4 cũ → 2.8, Docker Compose → 2.9, chương 5 cũ → chương 3, chương 6 cũ → phần Kết luận không đánh số; thêm đề mục 2.3.1, 2.3.2. Nội dung giữ nguyên, chỉ viết lại đoạn "Kết cấu báo cáo" và đánh lại số hình, bảng, công thức, tham chiếu (điểm sương nay là (2.2), sai số cộng dồn (2.9)).
- Slide 20 (cả hai bản): chèn nguyên clip `demo/test khói.mp4` (7,1 s, không dựng) bên phải video xịt khí; video cũ thu nhỏ khoảng 5 % để đủ chỗ, nội dung không đổi (người dùng yêu cầu).
- Nút Telegram đổi chữ "Đã xử lý" → "Đã tiếp nhận" (người dùng yêu cầu; nút chỉ xác nhận đã có người nhận, không tắt còi). Sửa `notifier.py`, test, `ipo.md`, `sequences.md`, `task.md`. Test backend 50 đạt. Đổi cả bước 11 trong `system_block_diagram.drawio` (xuất lại `system_block_diagram-3.png`), báo cáo và slide tiếng Việt; báo cáo EN "Handled" → "Acknowledge". Chưa commit.
- Dashboard trang Device (người dùng yêu cầu): bỏ form ngưỡng, nút Calibrate R0, lịch sử cấu hình và lịch sử lệnh; giữ thông tin trạm, Test buzzer, Mute, Reboot, Send weather to Telegram. API, firmware, ngưỡng trên trạm không đổi. Bỏ thêm dòng ghi chú MQTT và khung Detailed status. Hai báo cáo đã sửa 3 chỗ cho khớp (ngưỡng đổi qua API, các nút của trang Device, mô tả test dashboard). Chưa commit.
- Dashboard bỏ hai trang Models và Evidence (người dùng yêu cầu), còn 5 trang; `?page=models|evidence` mở Overview; bỏ mount `docs/evidence` trong `docker-compose.yml`. Bỏ 5 test, thêm 1: dashboard 17, tổng **135 test đạt** (ml 29, backend 50, firmware 39). Hai báo cáo: 5 trang, 135 test. Slide 28 EN bỏ chữ "Models page". Bằng chứng trong `docs/evidence/` không đụng tới. Chưa commit.
- Slide 36 (hai bản): "139 test" → "135 test", ảnh terminal vẽ lại từ kết quả chạy 24/12 (29 + 50 + 39 + 17). Xuất lại `BAOCAO_AIoT_Python_DoAn_EN.pdf`. Chưa commit.

### 2026-12-24 — Trang Charts: đứt nét khi trạm không gửi số (người dùng yêu cầu)

- Trước đây đường nối thẳng qua lúc trạm tắt, trông như đo liên tục. Nay `theme.break_gaps` chèn khoảng trống khi hai điểm cách nhau quá 60 s (1 giờ), 10 phút (24 giờ), 1 giờ (7 ngày); điểm lẻ vẽ chấm tròn; thêm một dòng chú thích. Số đo, thống kê, CSV, API không đổi.
- Thêm 1 test: dashboard 18 đạt (chạy lại 24/12); chạy lại cả 4 bộ: ml 29, backend 50, firmware 39, tổng **136 test đạt**. Build lại `dashboard guest`, đã xem cả localhost và link công khai. Chưa commit.
- Hai báo cáo và slide 36 (hai bản): 135 → 136 test, dashboard 17 → 18; ảnh terminal vẽ lại từ kết quả lần chạy này; xuất lại `BAOCAO_AIoT_Python_DoAn_EN.pdf`.
- Slide (hai bản, người dùng yêu cầu cho đồng nhất): ảnh dashboard ở slide 4, 18, 24, 25, 36 thay bằng giao diện hiện tại (5 trang, biểu đồ đứt nét). Bản tiếng Việt dùng cùng ảnh tiếng Anh ở slide 4, 24, 25, 26 vì dashboard nay chỉ có tiếng Anh. Ảnh mới chụp từ bản sao dashboard phát lại số đo thật trong database ở đúng thời điểm ảnh cũ (16/12 17:23:28, 17/12 13:30:51, 18/12 18:30); trạng thái Online và RSSI lấy theo ảnh cũ vì database không lưu lịch sử hai mục này; slide 18 bật lại hai cảm biến đang ẩn.
- Sửa lỗi của lần đổi biểu đồ ở trên: cảm biến hỏng hẳn thì trục giờ bị rút ngắn, không thấy lúc ngừng; nay trục giờ giữ theo toàn bộ số trạm gửi. Test dashboard 18 đạt, đã build lại `dashboard guest`. Chưa commit.
- Báo cáo (hai bản, người dùng yêu cầu): Hình 3.3 thay bằng giao diện 5 trang; bản tiếng Việt dùng cùng ảnh tiếng Anh ở Hình 3.3–3.5. Bỏ trang "Nhận xét của giảng viên hướng dẫn". Bản tiếng Việt còn 35 trang, tiếng Anh 37 trang; đã đối chiếu số trang mục lục, danh mục hình, bảng; xuất lại PDF tiếng Anh. Chưa commit.
- Trang Forecast cũng đứt nét khi không có dữ liệu (đường dự báo, dải tin cậy, số đo trạm; người dùng yêu cầu), thêm một câu chú thích. Test dashboard 18 đạt, build lại `dashboard guest`. Thay ảnh ở slide 4, 25 và Hình 3.3, 3.4 của báo cáo (hai bản), xuất lại PDF tiếng Anh. Chưa commit.
