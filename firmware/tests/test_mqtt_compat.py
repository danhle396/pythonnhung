import os
import socket
import struct
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from mqtt import MQTTClient, _varlen

FW = Path(__file__).resolve().parents[1]


def _read_packet(conn):
    first = conn.recv(1)
    n = sh = 0
    while True:
        b = conn.recv(1)[0]
        n |= (b & 0x7F) << sh
        if not b & 0x80:
            break
        sh += 7
    body = b""
    while len(body) < n:
        body += conn.recv(n - len(body))
    return first[0], body


def test_varlen_encoding():
    assert _varlen(0) == b"\x00"
    assert _varlen(127) == b"\x7f"
    assert _varlen(128) == b"\x80\x01"
    assert _varlen(16383) == b"\xff\x7f"


def test_protocol_with_minimal_broker():
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    port = srv.getsockname()[1]
    seen = {}

    def broker():
        conn, _ = srv.accept()
        h, body = _read_packet(conn)
        seen["connect"] = (h, body)
        conn.sendall(b"\x20\x02\x00\x00")
        h, body = _read_packet(conn)
        pid = body[:2]
        conn.sendall(b"\x90\x03" + pid + b"\x01")
        topic, msg = b"vku/aiot/st/cmd", b'{"cmd":"mute"}'
        pkt = struct.pack("!H", len(topic)) + topic + b"\x00\x07" + msg
        conn.sendall(bytes([0x32]) + _varlen(len(pkt)) + pkt)
        seen["puback"] = _read_packet(conn)
        seen["publish"] = _read_packet(conn)
        conn.close()

    th = threading.Thread(target=broker, daemon=True)
    th.start()
    got = []
    c = MQTTClient("st-1", "127.0.0.1", port, "station01", "pw", keepalive=15, timeout_s=2)
    c.set_last_will("vku/aiot/st/status", '{"state":"offline"}', retain=True, qos=1)
    c.set_callback(lambda t, p: got.append((t, p)))
    c.connect()
    c.subscribe("vku/aiot/st/cmd", 1)
    for _ in range(50):
        c.check_msg()
        if got:
            break
        time.sleep(0.02)
    c.publish("vku/aiot/st/telemetry", '{"x":1}', retain=True)
    th.join(3)
    c.close()
    h, body = seen["connect"]
    assert h == 0x10 and body[2:6] == b"MQTT" and body[6] == 4
    assert body[7] == 0x80 | 0x40 | 0x20 | 0x08 | 0x04 | 0x02
    assert got == [("vku/aiot/st/cmd", b'{"cmd":"mute"}')]
    assert seen["puback"] == (0x40, b"\x00\x07")
    h, body = seen["publish"]
    assert h == 0x31 and body.endswith(b'{"x":1}')


def _mosquitto_up(port=1883):
    try:
        socket.create_connection(("127.0.0.1", port), timeout=0.5).close()
        return True
    except OSError:
        return False


@pytest.mark.skipif(not _mosquitto_up(int(os.environ.get("MQTT_PORT", 1883))), reason="không có Mosquitto local")
def test_roundtrip_real_mosquitto():
    port = int(os.environ.get("MQTT_PORT", 1883))
    got = []
    sub = MQTTClient("fwtest-sub", "127.0.0.1", port, "backend", os.environ.get("MQTT_PASS", "backend-pass"))
    sub.set_callback(lambda t, p: got.append((t, p)))
    try:
        sub.connect()
    except Exception as e:
        pytest.skip(f"Mosquitto từ chối đăng nhập: {e}")
    sub.subscribe("vku/aiot/station01/telemetry", 1)
    pub = MQTTClient("fwtest-pub", "127.0.0.1", port, "station01", os.environ.get("MQTT_DEVICE_PASS", "change-me"))
    try:
        pub.connect()
    except Exception as e:
        pytest.skip(f"Mosquitto từ chối tài khoản thiết bị: {e}")
    pub.publish("vku/aiot/station01/telemetry", '{"probe":1}')
    for _ in range(100):
        sub.check_msg()
        if got:
            break
        time.sleep(0.02)
    pub.disconnect()
    sub.disconnect()
    assert got == [("vku/aiot/station01/telemetry", b'{"probe":1}')]


def test_all_firmware_compiles_for_micropython():
    pytest.importorskip("mpy_cross")
    r = subprocess.run([sys.executable, str(FW / "deploy.py"), "--check"], capture_output=True, text=True,
                       env={**os.environ, "PYTHONUTF8": "1"})
    assert r.returncode == 0, r.stdout + r.stderr


def test_no_c_sources_left():
    bad = [p for p in FW.rglob("*") if p.suffix in (".c", ".cpp", ".h", ".ino", ".ini") and "build" not in p.parts]
    assert not bad, bad



def test_keepalive_pings_while_publishing_often():
    """Gửi QoS 0 dày hơn keepalive/2 (trạm: 5 s, keepalive 15 s) vẫn phải ping để broker trả lời; trước đây trạm
    không ping, không nhận gì và tự ngắt sau 1,5×keepalive (mỗi 22–23 s). Thu nhỏ: keepalive 1 s, gửi mỗi 0,2 s."""
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    port = srv.getsockname()[1]
    pings = []
    stop = threading.Event()

    def broker():
        conn, _ = srv.accept()
        _read_packet(conn)
        conn.sendall(b"\x20\x02\x00\x00")
        conn.settimeout(0.2)
        while not stop.is_set():
            try:
                h, _ = _read_packet(conn)
            except (socket.timeout, IndexError, OSError):
                continue
            if h == 0xC0:
                pings.append(time.time())
                conn.sendall(b"\xd0\x00")
        conn.close()

    th = threading.Thread(target=broker, daemon=True)
    th.start()
    c = MQTTClient("st-ka", "127.0.0.1", port, "station01", "pw", keepalive=1, timeout_s=2)
    c.connect()
    t_end = time.time() + 3.5  # > 2 lần ngưỡng ngắt 1,5 s
    try:
        while time.time() < t_end:
            c.publish("vku/aiot/st/telemetry", '{"x":1}')
            c.check_msg()  # ném MQTTException("keepalive timeout") nếu không ping
            time.sleep(0.2)
    finally:
        stop.set()
        c.close()
        th.join(2)
    assert len(pings) >= 3, pings
    assert len(pings) <= 8, "không được ping dồn dập mỗi vòng lặp"
