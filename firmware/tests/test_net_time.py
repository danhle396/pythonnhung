"""Đồng bộ giờ NTP (fw 2.1.2): sau mỗi lần khởi động phải đồng bộ dù RTC còn giờ, và đồng bộ lại mỗi giờ.

Lỗi 18/12/2026: trạm khởi động lại lúc ~01:39, RTC giữ giờ bằng dao động RC (sai ~1,5 %) nên chậm ~200 s; firmware cũ
chỉ gọi NTP khi has_time() sai nên giờ sai suốt tới lúc hết pin.
"""
import sys
import types

import pytest

import config
from net import NetLink


@pytest.fixture
def ntp(monkeypatch):
    calls = []
    mod = types.ModuleType("ntptime")
    mod.fail = False

    def settime():
        calls.append(mod.host)
        if mod.fail:
            raise OSError("timeout")
    mod.settime = settime
    monkeypatch.setitem(sys.modules, "ntptime", mod)
    return mod, calls


def link():
    return NetLink("ssid", "pw", "127.0.0.1", 1883, "u", "p")


def test_sync_after_boot_even_if_rtc_has_time(ntp, monkeypatch):
    import compat
    monkeypatch.setattr(compat, "has_time", lambda: True)  # RTC còn giờ (cũ) sau khi khởi động lại
    _, calls = ntp
    n = link()
    n._ensure_time(1000)
    assert calls == [config.NTP_SERVERS[0]], "phải đồng bộ ngay sau khi khởi động"
    assert n.ntp_ok == 1000


def test_resync_every_hour_not_more(ntp):
    _, calls = ntp
    n = link()
    n._ensure_time(0)
    n._ensure_time(config.NTP_RETRY_MS + 1)
    n._ensure_time(config.NTP_RESYNC_MS - 1)
    assert len(calls) == 1, "trong 1 giờ chỉ đồng bộ 1 lần"
    n._ensure_time(config.NTP_RESYNC_MS)
    assert len(calls) == 2 and n.ntp_ok == config.NTP_RESYNC_MS


def test_failed_sync_tries_all_servers_then_retries_after_60s(ntp):
    mod, calls = ntp
    mod.fail = True
    n = link()
    n._ensure_time(0)
    assert calls == list(config.NTP_SERVERS) and n.ntp_ok is None
    n._ensure_time(config.NTP_RETRY_MS - 1)
    assert len(calls) == len(config.NTP_SERVERS), "chưa tới 60 s thì không thử lại"
    mod.fail = False
    n._ensure_time(config.NTP_RETRY_MS)
    assert len(calls) == len(config.NTP_SERVERS) + 1 and n.ntp_ok == config.NTP_RETRY_MS
