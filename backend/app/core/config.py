from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(REPO_DIR / ".env", ".env"), extra="ignore")

    app_name: str = "VKU AIoT Station API"
    database_url: str = f"sqlite:///{(REPO_DIR / 'backend' / 'aiot.db').as_posix()}"

    mqtt_host: str = "localhost"
    mqtt_port: int = 1883
    mqtt_user: str = "backend"
    mqtt_pass: str = "backend-pass"
    mqtt_topic_prefix: str = "vku/aiot"
    mqtt_enabled: bool = True

    jwt_secret: str = "change-me-in-production"
    jwt_expire_min: int = 720
    admin_user: str = "admin"
    admin_pass: str = "admin123"

    telegram_token: str = ""
    telegram_chat_id: str = ""
    telegram_poll: bool = True
    smtp_host: str = ""
    smtp_port: int = 465
    smtp_user: str = ""
    smtp_pass: str = ""
    alert_email_to: str = ""
    dashboard_url: str = "http://localhost:8501"

    station_lat: float = 15.975
    station_lon: float = 108.253
    station_alt_m: float = 8.0
    station_tz: str = "Asia/Ho_Chi_Minh"
    default_device_id: str = "station01"

    offline_after_s: int = 60
    notify_cooldown_s: int = 120
    reminder_every_s: int = 60
    forecast_every_min: int = 10
    escalation_window_min: int = 10
    escalation_slope_ppm_min: float = 20.0
    ml_registry: str = str(REPO_DIR / "ml" / "models" / "registry.json")
    scheduler_enabled: bool = True
    # Đầu vào dự báo nhiệt/ẩm (và mưa LightGBM dự phòng) = số đo của trạm, trung bình theo giờ, lấy trong LƯỢT CHẠY
    # LIÊN TỤC hiện tại (từ lúc cắm nguồn tới giờ). Một khoảng mất dữ liệu > station_run_gap_min phút (rút nguồn, hết pin)
    # bắt đầu lượt mới. Chỉ dùng tối đa station_input_hours giờ gần nhất (đặc trưng cần ≤ 48 h).
    use_station_input: bool = True
    # Một giờ tính "có mưa" khi YL-83 báo ướt ở ≥ N phút (phút ướt = quá nửa số bản tin ướt): bỏ xung ≈ 20 s lúc khởi động
    rain_wet_min_minutes: int = 2
    station_run_gap_min: int = 10
    station_input_hours: int = 72
    # Dự báo số trị Open-Meteo (miễn phí) cho đặc trưng nwp_* của mô hình nhiệt/ẩm: mức thay đổi nhiệt/ẩm, mây, mưa
    # dự báo 1/3/6 giờ tới, để dự báo đi trước thay đổi thời tiết. Lấy lại sau nwp_cache_min phút.
    use_nwp_input: bool = True
    # Trạm không gửi số (không có lượt chạy đang hoạt động): mô hình nhiệt/ẩm lấy đầu vào từ số Open-Meteo theo giờ của
    # 48 giờ gần nhất (đúng loại dữ liệu mô hình đã học), nguồn ghi "open-meteo". Nhiệt khi đó là nhiệt ngoài trời.
    use_openmeteo_fallback: bool = True
    summary_every_h: int = 3  # gửi tóm tắt dự báo qua Telegram mỗi N giờ; 24 = một lần lúc 06:00
    nwp_cache_min: int = 30
    # Xác suất mưa: Open-Meteo Ensemble (miễn phí) + hiệu chỉnh học bắt chước số Google nhập tay + trạm (YL-83)
    use_rain_ensemble: bool = True
    rain_calib_path: str = str(REPO_DIR / "ml" / "models" / "rain_calib.json")
    rain_max_dev_pct: float = 10.0
    station_fresh_min: int = 15
    # Ngưỡng mức mưa YL-83 tính trên máy chủ từ rain_raw (mV, khô thì cao): ≥ dry → 0, ≥ drizzle → 1,
    # ≥ moderate → 2, thấp hơn → 3. Đổi bằng biến môi trường RAIN_MV_* — không cần nạp lại board.
    # Đo trên mạch in 2026-12-16: khô dao động 3127–3134 mV → ngưỡng khô 3100 (cách 27 mV); thử ướt xuống 2613 mV.
    rain_mv_dry: int = 3100
    rain_mv_drizzle: int = 2600
    rain_mv_moderate: int = 2000


@lru_cache
def get_settings() -> Settings:
    return Settings()
