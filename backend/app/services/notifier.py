from __future__ import annotations

import datetime as dt
import html
import logging
import re
import smtplib
import threading
from email.mime.text import MIMEText
from zoneinfo import ZoneInfo

import httpx

from app.core.config import Settings

log = logging.getLogger(__name__)
LEVEL_INFO = {0: ("🟢", "Bình thường"), 1: ("🟡", "Chú ý"), 2: ("🟠", "Cảnh báo"), 3: ("🔴", "NGUY HIỂM")}
TYPE_NAME = {"gas": "Khí dễ cháy / khói", "sensor_fault": "Lỗi cảm biến",
             "device_offline": "Mất kết nối thiết bị", "device_down": "Mất kết nối lâu (hết pin / rút nguồn)",
             "device_online": "Có lại kết nối", "test": "Thử còi"}
# Mã do firmware/máy chủ gửi → câu dễ hiểu trong tin nhắn. CSDL vẫn giữ mã gốc; mã lạ thì hiện nguyên.
CAUSE_TEXT = {"slope_high": "khí tăng nhanh", "temp_rising": "nhiệt độ cũng đang tăng",
              "cloud_escalation": "máy chủ nâng mức cảnh báo", "test_alarm": "thử còi"}
ACTION_TEXT = {"led_green": "đèn xanh, còi đã tắt", "led_green_blink": "đèn xanh nhấp nháy", "led_yellow": "đèn vàng",
               "led_red_blink": "đèn đỏ nhấp nháy", "led_red_solid": "đèn đỏ sáng",
               "buzzer_intermittent": "còi kêu ngắt quãng", "buzzer_continuous": "còi kêu liên tục",
               "fan_on": "quạt hút bật"}
SOURCE_TEXT = {"edge": "trạm", "cloud": "máy chủ (khí tăng kéo dài)"}
CLOUD_MESSAGE = "Cloud xác nhận/leo thang theo ngữ cảnh dài hạn"  # trùng ý với SOURCE_TEXT["cloud"]


def cause_text(causes) -> str:
    """["gas_ppm>300", "slope_high", "gas_ppm>2000"] → "khí vượt 2000 ppm, khí tăng nhanh" (chỉ nêu ngưỡng cao nhất)."""
    over, out = [], []
    for c in causes:
        m = re.fullmatch(r"gas_ppm>(\d+)", c)
        rise = re.fullmatch(r"ppm_rising_(-?\d+)ppm/min_(\d+)min", c)
        if m:
            over.append(int(m[1]))
        elif rise:
            out.append(f"khí tăng khoảng {rise[1]} ppm mỗi phút trong {rise[2]} phút")
        else:
            out.append(CAUSE_TEXT.get(c, c))
    return ", ".join(([f"khí vượt {max(over)} ppm"] if over else []) + out)


class Notifier:
    def __init__(self, settings: Settings):
        self.s = settings
        self.sent: list[dict] = []
        self._offset = 0
        self.tz = ZoneInfo(settings.station_tz)

    @property
    def telegram_enabled(self):
        return bool(self.s.telegram_token and self.s.telegram_chat_id)

    def _api(self, method):
        return f"https://api.telegram.org/bot{self.s.telegram_token}/{method}"

    def format_alert(self, a, reminder=False) -> str:
        emoji, name = LEVEL_INFO.get(a.level, ("⚪", str(a.level)))
        ts = a.ts if a.ts.tzinfo else a.ts.replace(tzinfo=dt.timezone.utc)
        if a.type in ("device_offline", "device_down", "device_online"):  # tin ngắn, không từ kỹ thuật
            head = {"device_offline": "🔴 <b>Trạm mất kết nối</b>",
                    "device_down": "🪫 <b>Trạm mất kết nối lâu: hết pin hoặc rút nguồn</b>",
                    "device_online": "🟢 <b>Trạm có lại kết nối</b>"}[a.type]
            return "\n".join([f"{head} — {html.escape(a.device_id)} (VKU, Đà Nẵng)",
                              f"Lúc {ts.astimezone(self.tz):%H:%M:%S %d/%m/%Y}",
                              html.escape(a.message or "")])
        safe = a.type == "gas" and a.level == 0
        head = ("🟢 <b>ĐÃ AN TOÀN</b> — Khí đã xuống dưới ngưỡng" if safe else
                f"{emoji} <b>{'[NHẮC LẠI] ' if reminder else ''}{name}</b> — {TYPE_NAME.get(a.type, a.type)}")
        lines = [head,
                 f"Thiết bị: <code>{html.escape(a.device_id)}</code> (VKU, Ngũ Hành Sơn, Đà Nẵng)",
                 f"Thời gian: {ts.astimezone(self.tz):%H:%M:%S %d/%m/%Y}"]
        if a.gas_ppm is not None:
            lines.append(f"{'Khí lúc bắt đầu báo' if a.level else 'Khí hiện tại'}: khoảng <b>{a.gas_ppm:.0f} ppm</b>")
        if a.cause:
            lines.append("Lý do: " + html.escape(cause_text(a.cause)))
        if a.message and a.message != CLOUD_MESSAGE:
            lines.append("Trạm đang: " + html.escape(", ".join(ACTION_TEXT.get(x, x) for x in a.message.split(", "))))
        if safe:
            lines.append("Mức hiện tại: Bình thường (cấp 0)")
        elif a.prev_level is not None and a.prev_level != a.level:
            lines.append(f"Mức trước đó: {LEVEL_INFO[a.prev_level][1]}")
        lines.append(f"Phát hiện bởi: {html.escape(SOURCE_TEXT.get(a.source, str(a.source)))}")
        if safe:
            lines.append("Vẫn nên mở cửa thông thoáng và kiểm tra nguồn khí.")
        if reminder:
            lines.append("Chưa có tin khí đã hết và chưa ai bấm xác nhận.")
        lines.append(f'<a href="{self.s.dashboard_url}">Mở dashboard</a>')
        return "\n".join(lines)

    def telegram(self, text: str, alert_id: int | None = None) -> bool:
        rec = {"channel": "telegram", "text": text, "alert_id": alert_id, "at": dt.datetime.now(dt.timezone.utc)}
        self.sent.append(rec)
        if not self.telegram_enabled:
            log.info("[telegram:dev] %s", text.replace("\n", " | "))
            return False
        body = {"chat_id": self.s.telegram_chat_id, "text": text, "parse_mode": "HTML",
                "disable_web_page_preview": True}
        if alert_id is not None:
            body["reply_markup"] = {"inline_keyboard": [[{"text": "✅ Đã tiếp nhận", "callback_data": f"ack:{alert_id}"}]]}
        try:
            r = httpx.post(self._api("sendMessage"), json=body, timeout=10)
            ok = r.status_code == 200 and r.json().get("ok", False)
            if not ok:
                log.warning("Telegram lỗi: %s", r.text[:200])
            return ok
        except Exception as e:
            log.warning("Telegram lỗi: %s", e)
            return False

    def email(self, subject: str, body: str) -> bool:
        self.sent.append({"channel": "email", "text": subject, "at": dt.datetime.now(dt.timezone.utc)})
        if not (self.s.smtp_host and self.s.alert_email_to):
            log.info("[email:dev] %s", subject)
            return False
        msg = MIMEText(body, "html", "utf-8")
        msg["Subject"], msg["From"], msg["To"] = subject, self.s.smtp_user, self.s.alert_email_to
        try:
            with smtplib.SMTP_SSL(self.s.smtp_host, self.s.smtp_port, timeout=15) as smtp:
                smtp.login(self.s.smtp_user, self.s.smtp_pass)
                smtp.sendmail(self.s.smtp_user, self.s.alert_email_to.split(","), msg.as_string())
            return True
        except Exception as e:
            log.warning("Email lỗi: %s", e)
            return False

    def handle_callback(self, cq: dict | None, on_ack):
        """Người dùng bấm "Đã tiếp nhận": nút hiện tên người bấm; CSDL (dashboard công khai) chỉ lưu username hoặc mã số."""
        if not cq or not str(cq.get("data", "")).startswith("ack:"):
            return
        alert_id = int(cq["data"].split(":", 1)[1])
        sender = cq.get("from", {})
        user = sender.get("username") or str(sender.get("id"))
        name = " ".join(x for x in (sender.get("first_name"), sender.get("last_name")) if x) or user
        ok = on_ack(alert_id, f"telegram:{user}")
        httpx.post(self._api("answerCallbackQuery"),
                   json={"callback_query_id": cq["id"], "text": "Đã xác nhận ✅" if ok else "Không tìm thấy"},
                   timeout=10)
        msg = cq.get("message")
        if msg and ok:
            httpx.post(self._api("editMessageReplyMarkup"),
                       json={"chat_id": msg["chat"]["id"], "message_id": msg["message_id"],
                             "reply_markup": {"inline_keyboard": [[{"text": f"✅ {name} đã tiếp nhận",
                                                                    "callback_data": "noop"}]]}},
                       timeout=10)

    def poll_forever(self, on_ack, stop: threading.Event):
        if not self.telegram_enabled:
            return
        while not stop.is_set():
            try:
                r = httpx.get(self._api("getUpdates"), params={"offset": self._offset, "timeout": 25,
                                                              "allowed_updates": '["callback_query"]'}, timeout=35)
                for upd in r.json().get("result", []):
                    self._offset = upd["update_id"] + 1
                    self.handle_callback(upd.get("callback_query"), on_ack)
            except Exception as e:
                log.debug("poll lỗi: %s", e)
                stop.wait(5)
