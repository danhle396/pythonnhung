# Kết quả dự báo thời tiết (tập test 2026)

Dữ liệu: Open-Meteo theo giờ tại VKU + dự báo Open-Meteo phát hành trước ≥ 1 ngày (Previous Runs). Train 2024-03-02 → 2025-06-30, val 2025-07-01 → 2025-12-31, test 2026-01-01 → 2026-12-16. 55 feature.

Thư viện: Holt-Winters — statsmodels; Ridge, Logistic — scikit-learn; GBDT — LightGBM; GRU — PyTorch. Độ đo — scikit-learn.

## Hồi quy — MAE (RMSE)

| Mô hình        | temp_1h           | temp_3h           | temp_6h           | hum_1h            | hum_3h            | hum_6h            |
| -------------- | ----------------- | ----------------- | ----------------- | ----------------- | ----------------- | ----------------- |
| Persistence    | 0.677 (0.947)     | 1.735 (2.321)     | 2.992 (3.763)     | 3.399 (4.913)     | 8.509 (11.474)    | 14.589 (18.271)   |
| Seasonal naive | 0.966 (1.374)     | 0.965 (1.373)     | 0.965 (1.373)     | 5.368 (7.830)     | 5.366 (7.829)     | 5.369 (7.830)     |
| Open-Meteo Δ   | 0.432 (0.714)     | 0.731 (1.117)     | 0.873 (1.257)     | 2.775 (4.399)     | 4.716 (6.935)     | 5.552 (7.903)     |
| Holt-Winters   | 0.452 (0.665)     | 0.948 (1.278)     | 1.422 (1.829)     | 2.617 (3.792)     | 5.228 (7.000)     | 7.518 (9.590)     |
| Ridge          | 0.389 (0.588)     | 0.702 (0.989)     | 0.791 (1.090)     | 2.346 (3.412)     | 4.102 (5.622)     | 4.633 (6.297)     |
| GBDT           | **0.358 (0.556)** | **0.634 (0.921)** | **0.777 (1.066)** | **2.186 (3.290)** | **3.773 (5.406)** | **4.481 (6.267)** |

## Dự báo mưa — F1 / ROC-AUC / Brier (ngưỡng chọn trên val)

| Mô hình     | rain_1h               | rain_3h               | rain_6h               |
| ----------- | --------------------- | --------------------- | --------------------- |
| Persistence | 0.802 / 0.856 / 0.123 | 0.756 / 0.799 / 0.177 | 0.698 / 0.756 / 0.247 |
| Logistic    | 0.806 / 0.931 / 0.093 | 0.806 / 0.921 / 0.110 | 0.837 / 0.913 / 0.120 |
| GBDT        | 0.806 / 0.940 / 0.088 | 0.845 / 0.935 / 0.098 | 0.859 / 0.929 / 0.105 |

## Thời gian huấn luyện GBDT (giây) / số cây

- temp_1h: 0.3s, 228 cây, suy luận 1.2 µs/mẫu
- temp_3h: 0.2s, 229 cây, suy luận 1.3 µs/mẫu
- temp_6h: 0.2s, 160 cây, suy luận 0.9 µs/mẫu
- hum_1h: 0.2s, 175 cây, suy luận 1.4 µs/mẫu
- hum_3h: 0.3s, 271 cây, suy luận 1.6 µs/mẫu
- hum_6h: 0.2s, 150 cây, suy luận 0.9 µs/mẫu
- rain_1h: GBDT 0.2s (152 cây), Logistic 0.3s
- rain_3h: GBDT 0.2s (177 cây), Logistic 0.3s
- rain_6h: GBDT 0.1s (153 cây), Logistic 0.4s

## Mức quan trọng feature (temp_1h, GBDT)

| Feature    | Gain (chuẩn hoá) |     | Feature    | Permutation ΔMAE |
| ---------- | ---------------- | --- | ---------- | ---------------- |
| nwp_dT3    | 0.571            |     | nwp_dT3    | 0.1480           |
| nwp_dH3    | 0.072            |     | cos_zenith | 0.0687           |
| nwp_dT1    | 0.066            |     | temp_d1    | 0.0478           |
| hour_sin   | 0.048            |     | hour_sin   | 0.0474           |
| cos_zenith | 0.036            |     | nwp_dT1    | 0.0434           |
| temp_d1    | 0.019            |     | temp       | 0.0113           |
| temp       | 0.015            |     | hour_cos   | 0.0058           |
| nwp_dT6    | 0.011            |     | sky        | 0.0040           |
| sky_d1     | 0.009            |     | sky_mean3  | 0.0038           |
| dpd        | 0.008            |     | hum_d1     | 0.0031           |
