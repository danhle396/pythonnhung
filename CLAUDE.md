# Luật riêng: trạm AIoT VKU

Đọc thêm `D:\hoctap\CLAUDE.md`. Trạng thái dự án ở `task.md`, nhật ký ở `PROGRESS.md`.

## Cảm biến đã hỏng (đặt 2026-12-17, theo người dùng)

- **BMP280 đã cháy.** Bỏ qua mọi lỗi của nó (`sensor_ok.bmp` false, `pressure`/`pressure_msl`/`temp_bmp` rỗng): không báo
  lỗi, không đề nghị sửa, không coi là trạm hỏng.
- Dự báo nhiệt và ẩm lấy nhiệt và ẩm từ **DHT22**. Từ 17/12/2026 mô hình **không dùng áp suất** nữa (huấn luyện lại,
  người dùng duyệt). Bảng áp suất trung bình `ml/models/pres_climatology.json` chỉ còn để cột `pres` không rỗng.
- DHT22 đo cao hơn Google vài độ, người dùng cho là do mạch trong vỏ toả nhiệt. Người dùng chấp nhận: cứ ghi đúng số đo
  và sai số vào nhật ký, không bù trừ, không lọc bỏ, không coi là lỗi cần báo động.

## Link công khai cho thầy (đặt 2026-12-17, theo người dùng) — LUẬT

- Người dùng chỉ đưa mã QR của link `https://flood-messaging-style-scotland.trycloudflare.com/` cho thầy quét.
  Link là Cloudflare quick tunnel: `C:\Users\ADMIN\cloudflared\cloudflared.exe tunnel --url http://127.0.0.1:8502`
  → container `vku-aiot-guest` (service `guest` trong `docker-compose.yml`, cùng code dashboard, **tự đăng nhập admin giống localhost** — người dùng chọn 2026-12-17, chấp nhận ai có link cũng bấm được nút điều khiển).
- **Mỗi lần sửa gì phải đưa lên link này luôn**, không chỉ localhost:8501. Sửa dashboard:
  `docker compose up -d --build dashboard guest`; sửa backend/ml: `docker compose up -d --build backend` (guest dùng
  chung backend). Sau đó mở link kiểm tra chức năng mới hiện đúng rồi mới báo xong.
- Không tắt hay khởi động lại `cloudflared`: quick tunnel đổi tên miền mỗi lần chạy lại, QR cũ sẽ chết. Nếu link chết
  (máy khởi động lại, cloudflared tắt) thì báo người dùng ngay: phải chạy lại và in QR mới.

## Thông báo Telegram (đặt 2026-12-17, theo người dùng)

- Bot `@vku_aiot_station_bot`; token và chat ID chỉ nằm trong `.env` (git bỏ qua). Claude không tự nhập hay in token.
- **Luật:** trạm mất kết nối thì phải báo qua Telegram ("Trạm mất kết nối", kèm giờ nhận số lần cuối và lý do), và khi
  trạm gửi số trở lại thì báo "Trạm có lại kết nối" kèm thời gian đã mất. Không được tắt hay bỏ thông báo này.
- **Phân loại theo thời gian (đặt 2026-12-17, theo người dùng), dùng các mốc đã có:** mất kết nối → báo ngay
  "🔴 Trạm mất kết nối" (broker báo hoặc > 60 s không có số). Có lại **dưới 1 phút** (`OFFLINE_AFTER_S`) → tin "có lại"
  ghi **mất ngắn, do Wi-Fi chập chờn**; **1–10 phút** → ghi **nguyên nhân chưa rõ** (mất Wi-Fi lâu hoặc trạm khởi động
  lại); cả hai lượt pin tiếp tục. Quá 10 phút (`STATION_RUN_GAP_MIN`) vẫn chưa có → thêm một tin
  "🪫 Trạm mất kết nối lâu: **hết pin hoặc rút nguồn**", lượt pin kết thúc; có lại sau đó → tin "có lại" ghi **mất lâu**,
  bắt đầu lượt mới. (Firmware tự nối lại sau 22,5 s không nghe broker nên Wi-Fi chập chờn chỉ mất vài chục giây.)
- Tóm tắt dự báo gửi 3 giờ/lần (`SUMMARY_EVERY_H`): số đo hiện tại + dự báo theo giờ đồng hồ; cảnh báo khí gửi ngay.

## Mô hình dự báo nhiệt/ẩm (huấn luyện lại 2026-12-17, người dùng duyệt)

- Đầu vào = số đo trạm + **dự báo Open-Meteo phát hành trước ≥ 1 ngày** (Previous Runs API, `*_previous_day1`): mức thay
  đổi nhiệt/ẩm, mây, mưa 1/3/6 giờ tới. Lúc chạy, backend lấy cùng nguồn đó (`fetch_nwp`, đệm 30 phút).
- **Trạm không gửi số (đặt 2026-12-18, theo người dùng: "phải dự báo chứ"):** vẫn dự báo nhiệt/ẩm, đầu vào là số
  Open-Meteo theo giờ tới giờ hiện tại (`fetch_recent`, `USE_OPENMETEO_FALLBACK`), nguồn ghi `open-meteo`. Đây là nhiệt
  ngoài trời (thấp hơn DHT22 vài độ); dashboard và Telegram ghi rõ. `google_check.py` báo riêng nhiệt/ẩm lúc này, **không
  tính vào cộng dồn** (không phải dự báo từ trạm).
- **Không dùng Historical Forecast API làm dữ liệu huấn luyện**: chuỗi ghép từ lượt chạy mới nhất nên đã chứa thông
  tin tương lai (thử ngày 17/12: sai số 0,05 °C, mưa F1 = 1). Kết quả đẹp bất thường thì phải nghi rò rỉ trước.
- Dữ liệu 03/2024–12/2026: train tới 06/2025, val 07–12/2025, test 2026. So mô hình cũ và mới phải dùng **cùng tập test**.

## Giám sát dự báo so với website chính thống (đặt 2026-12-16, theo yêu cầu người dùng)

**Mục tiêu:** sai số trung bình so với Google Thời tiết < 10 % (nhiệt, ẩm: sai số tương đối; mưa: lệch < 10 điểm %).

**Cách tính (sửa 2026-12-17 theo yêu cầu người dùng):** đánh giá theo **lượt pin**, tức một quãng trạm gửi số liên tục.
Mất dữ liệu quá 10 phút thì tính là lượt mới. Mỗi lượt báo sai số riêng. Sai số chung **cộng dồn mọi lượt**: gộp tất cả
các giờ rồi lấy trung bình, không lấy trung bình của các trung bình. Chỉ ghi "đạt" khi sai số cộng dồn < 10 **và** các cặp
so sánh phủ **≥ 4 ngày khác nhau**, tính theo ngày của giờ được dự báo. Chưa đủ 4 ngày thì không được ghi là "đạt".
`tools/google_check.py` tự gán lượt và in kết luận này; `--report` chỉ in báo cáo, không ghi gì.

**Mỗi lượt kiểm tra, Claude tự làm:**
1. Mở Chrome (Claude in Chrome) trong tab mới, tìm `weather Ngu Hanh Son Da Nang` trên Google (`hl=vi`).
2. Đọc widget thời tiết (không lấy số ở phần "tổng quan do AI tạo"): giờ hiện tại, độ ẩm hiện tại, và theo giờ
   nhiệt độ + khả năng mưa (các phần tử có `aria-label`; mưa nằm trong `#wob_pg`).
3. Ghi JSON vào thư mục tạm, chạy `python tools/google_check.py <file.json>`.
4. Mở `http://localhost:8501/` → Dự báo → "Xác suất mưa so với Google", nhập 10 giờ tới (2 lượt × 5 ô).
   Không nhập lại giờ đã nhập trong cùng lượt.
5. Báo ngắn: sai số từng đại lượng, trạm online hay không, việc gì cần người làm.
6. **Lưu bằng chứng (luật, đặt 2026-12-17):** mỗi lượt một thư mục `docs/evidence/google_check/<YYYY-MM-DD_HHMM>/`
   do `tools/evidence.py` tạo: ảnh chụp widget Google (nhiệt + lượng mưa), ảnh dashboard (dự báo, sai số tại trạm,
   bảng mưa so với Google sau khi nhập), `google.json`, `check.txt`, `station.json`; mục lục ở `INDEX.md`.
   Lượt không kiểm tra được cũng phải có thư mục với `note.txt` ghi lý do. Không sửa hay xoá ảnh, số đã lưu.
   Thư mục này gắn sẵn vào dashboard và `guest` (trang **Bằng chứng**, `?page=evidence`), lượt mới tự hiện trên link
   công khai, không cần build lại.

**Hiệu chỉnh:** chỉ bấm "Học lại hiệu chỉnh" khi có ≥ 40 giờ lấy từ ≥ 3 ngày khác nhau (một lần tra là một kiểu
thời tiết, học trên đó sẽ quá khớp). Sau khi học, ghi số đo trên phần kiểm định vào `PROGRESS.md`.

**Không được làm:**
- Không chép số Google vào làm đầu ra dự báo, không sửa nhật ký hay ngưỡng đánh giá để sai số đẹp hơn.
- Không vượt CAPTCHA, không đăng nhập hay đổi mật khẩu; gặp thì dừng và báo người dùng.
- Không đổi kiến trúc đầu vào mô hình, không commit/push khi người dùng chưa đồng ý.
