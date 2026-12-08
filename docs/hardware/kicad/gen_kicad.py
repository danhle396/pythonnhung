"""Sinh dự án KiCad (schematic + PCB 2 lớp đi dây 45°) cho board đế cắm ESP32 DevKit V1 của trạm.

Chạy bằng Python đi kèm KiCad (có pcbnew + numpy):
    "C:/Program Files/KiCad/10.0/bin/python.exe" docs/hardware/kicad/gen_kicad.py
Chân GPIO theo firmware/src/config.py, đấu dây theo docs/hardware/gen_wiring_drawio.py.
"""
from __future__ import annotations

import heapq
import json
import math
import re
import subprocess
import sys
import uuid
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SINGLE = "--1layer" in sys.argv
NAME = "aiot_station_1layer" if SINGLE else "aiot_station"
OUT = HERE / "1layer" if SINGLE else HERE
KICAD = Path(sys.executable).resolve().parents[1]
CLI = str(KICAD / "bin" / "kicad-cli.exe")
SYMLIB = KICAD / "share" / "kicad" / "symbols"
FPLIB = KICAD / "share" / "kicad" / "footprints"

# ---------------------------------------------------------------- linh kiện và nối dây
ESP_L = ["EN", "VP", "VN", "D34", "D35", "D32", "D33", "D25", "D26", "D27", "D14", "D12", "D13", "GND", "VIN"]
ESP_R = ["D23", "D22", "TX0", "RX0", "D21", "D19", "D18", "D5", "TX2", "RX2", "D4", "D2", "D15", "GND", "3V3"]
NET_L = ["EN", None, None, "RAIN_AO", "RAIN_DO", "MQ2_AO", None, "BUZZER", "LED_G", None, "LED_R", None, None, "GND", "+5V"]
NET_R = [None, "SCL", None, None, "SDA", "TFT_SCK", "RAIN_PWR", "TFT_CS", "TFT_SDA", "TFT_DC", "DHT_DATA", None, None,
         "GND", "+3V3"]
HDR = "Connector_PinHeader_2.54mm:PinHeader_1x{:02d}_P2.54mm_Vertical"
SOCK = "Connector_PinSocket_2.54mm:PinSocket_1x{:02d}_P2.54mm_Vertical"


def header(ref, value, title, at, names, nets, sch, lab, socket=False):
    n = len(names)
    return dict(ref=ref, sym=f"Connector_Generic:Conn_01x{n:02d}", value=value, title=title,
                fp=(SOCK if socket else HDR).format(n), at=at, rot=0, sch=sch, lab=lab, names=names,
                nets={str(i + 1): v for i, v in enumerate(nets)})


def part(ref, sym, value, fp, at, rot, nets, sch):
    return dict(ref=ref, sym=sym, value=value, fp=fp, at=at, rot=rot, sch=sch, nets=nets)


R_FP = "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal"
PARTS = [
    header("J1", "ESP32 DevKit V1 - hang trai", "", (41.91, 27.94), ESP_L, NET_L, (76.2, 71.12), -1, socket=True),
    header("J2", "ESP32 DevKit V1 - hang phai", "", (67.31, 27.94), ESP_R, NET_R, (76.2, 137.16), 1, socket=True),
    header("J7", "MQ-2", "MQ-2 GAS", (5.08, 12.7), ["VCC", "GND", "DO", "AO"], ["+5V", "GND", None, "MQ2_AO"],
           (177.8, 50.8), 1),
    header("J6", "YL-83 + LM393", "YL-83 MUA", (5.08, 27.94), ["VCC", "GND", "DO", "AO"],
           ["RAIN_PWR", "GND", "RAIN_DO", "RAIN_AO"], (177.8, 78.74), 1),
    header("J4", "BH1750 (GY-302)", "BH1750", (101.6, 10.16), ["VCC", "GND", "SCL", "SDA", "ADDR"],
           ["+3V3", "GND", "SCL", "SDA", "GND"], (177.8, 109.22), -1),
    header("J5", "BMP280 (GY-BMP280)", "BMP280", (101.6, 25.4), ["VCC", "GND", "SCL", "SDA", "CSB", "SDO"],
           ["+3V3", "GND", "SCL", "SDA", "+3V3", "GND"], (279.4, 50.8), -1),
    header("J8", "TFT 1.8in ST7735S", "TFT ST7735", (101.6, 43.18),
           ["VCC", "GND", "CS", "RST", "A0", "SDA", "SCK", "LED"],
           ["+3V3", "GND", "TFT_CS", "EN", "TFT_DC", "TFT_SDA", "TFT_SCK", "+3V3"], (279.4, 88.9), -1),
    header("J3", "DHT22 (AM2302)", "DHT22", (101.6, 66.04), ["VCC", "DATA", "GND"], ["+3V3", "DHT_DATA", "GND"],
           (279.4, 127.0), -1),
    part("R1", "Device:R", "220", R_FP, (5.08, 57.15), 0, {"1": "LED_G", "2": "LED_G_A"}, (152.4, 177.8)),
    part("D1", "Device:LED", "LED xanh 5mm", "LED_THT:LED_D5.0mm", (20.32, 57.15), 180,
         {"1": "GND", "2": "LED_G_A"}, (177.8, 177.8)),
    part("R2", "Device:R", "220", R_FP, (5.08, 64.77), 0, {"1": "LED_R", "2": "LED_R_A"}, (203.2, 177.8)),
    part("D2", "Device:LED", "LED do 5mm", "LED_THT:LED_D5.0mm", (20.32, 64.77), 180,
         {"1": "GND", "2": "LED_R_A"}, (228.6, 177.8)),
    part("BZ1", "Device:Buzzer", "Coi active 5V", "Buzzer_Beeper:Buzzer_12x9.5RM7.6", (13.97, 45.72), 0,
         {"1": "BUZZER", "2": "GND"}, (254.0, 177.8)),
    part("C1", "Device:C_Polarized", "100uF 10V", "Capacitor_THT:CP_Radial_D6.3mm_P2.50mm", (17.78, 15.24), 0,
         {"1": "+5V", "2": "GND"}, (279.4, 177.8)),
] + [part(f"H{i + 1}", "Mechanical:MountingHole", "M3", "MountingHole:MountingHole_3.2mm_M3", at, 0, {},
          (317.5 + 12.7 * i, 177.8))
     for i, at in enumerate([(3.81, 3.81), (102.87, 3.81), (3.81, 78.74), (102.87, 78.74)])]

PLACE_1L = {"J1": (50.8, 33.02), "J2": (76.2, 33.02), "J7": (6.35, 15.24), "C1": (19.05, 17.78), "J6": (6.35, 33.02),
            "BZ1": (15.24, 53.34), "R1": (6.35, 71.12), "D1": (22.86, 71.12), "R2": (6.35, 80.01), "D2": (22.86, 80.01),
            "J4": (133.35, 12.7), "J5": (133.35, 30.48), "J8": (133.35, 50.8), "J3": (133.35, 78.74),
            "H1": (3.81, 3.81), "H2": (135.89, 3.81), "H3": (3.81, 97.79), "H4": (135.89, 97.79)}
if SINGLE:
    for _p in PARTS:
        _p["at"] = PLACE_1L[_p["ref"]]
AT = {p["ref"]: p["at"] for p in PARTS}
POWER = {"GND", "+3V3", "+5V"}
SCH_NOTES = [
    "VKU AIoT Station - board de cam ESP32 DevKit V1 (30 chan). Chan GPIO theo firmware/src/config.py",
    "MQ-2: VCC 5V (VIN), AO noi thang GPIO32 (ADC 11 dB), DO de trong",
    "YL-83: VCC lay tu GPIO18 (chi cap khi doc)  |  DHT22: module 3 chan da co tro keo 10k",
    "BH1750: ADDR->GND (0x23)  |  BMP280: CSB->3V3 (I2C), SDO->GND (0x76)",
    "TFT ST7735S: RST noi EN (reset cung ESP32), LED (den nen) -> 3V3  |  Coi active noi thang GPIO25",
]

# ---------------------------------------------------------------- s-expression


def tokenize(s):
    return re.findall(r'\(|\)|"(?:\\.|[^"\\])*"|[^\s()"]+', s)


def parse(s):
    stack = [[]]
    for t in tokenize(s):
        if t == "(":
            stack.append([])
        elif t == ")":
            x = stack.pop()
            stack[-1].append(x)
        else:
            stack[-1].append(t)
    return stack[0][0]


def unq(t):
    return t[1:-1].replace('\\"', '"').replace("\\\\", "\\") if t.startswith('"') else t


def q(s):
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


def dump(x, ind=0):
    if not isinstance(x, list):
        return x
    if all(not isinstance(c, list) for c in x):
        return "(" + " ".join(x) + ")"
    pad = "\t" * (ind + 1)
    return "(" + " ".join(c for c in x if not isinstance(c, list)) + "".join(
        "\n" + pad + dump(c, ind + 1) for c in x if isinstance(c, list)) + ")"


def find(node, key):
    return [c for c in node if isinstance(c, list) and c and c[0] == key]


def get(node, key):
    r = find(node, key)
    return r[0] if r else None


_libs = {}


def lib_symbol(lib_id):
    lib, name = lib_id.split(":")
    if lib not in _libs:
        _libs[lib] = parse((SYMLIB / f"{lib}.kicad_sym").read_text(encoding="utf-8"))
    for s in find(_libs[lib], "symbol"):
        if unq(s[1]) == name:
            s = [x for x in s]
            s[1] = q(lib_id)
            return s
    raise KeyError(lib_id)


def sym_pins(sym):
    pins = {}

    def walk(n):
        for c in n:
            if isinstance(c, list) and c:
                if c[0] == "pin":
                    at = get(c, "at")
                    pins[unq(get(c, "number")[1])] = (float(at[1]), float(at[2]), float(at[3]) if len(at) > 3 else 0.0)
                elif c[0] == "symbol":
                    walk(c)
    walk(sym)
    return pins


# ---------------------------------------------------------------- schematic


def uid():
    return str(uuid.uuid4())


ROOT = uid()


def prop(name, value, x, y, hide=False, size=1.27, justify=None):
    eff = ["effects", ["font", ["size", str(size), str(size)]]]
    if justify:
        eff.append(["justify", justify])
    if hide:
        eff.append(["hide", "yes"])
    return ["property", q(name), q(value), ["at", f"{x:.2f}", f"{y:.2f}", "0"], eff]


def instance(lib_id, ref, value, fp, x, y, rot, pins, hide_ref=False, in_bom=True):
    in_bom = in_bom and not ref.startswith("H")
    u = uid()
    node = ["symbol", ["lib_id", q(lib_id)], ["at", f"{x:.2f}", f"{y:.2f}", str(rot)], ["unit", "1"],
            ["exclude_from_sim", "no"], ["in_bom", "yes" if in_bom else "no"], ["on_board", "yes"], ["dnp", "no"],
            ["uuid", q(u)]]
    ys = [p[1] for p in pins.values()] or [0]
    node.append(prop("Reference", ref, x + 2.54, y - max(ys) - 3.81, hide=hide_ref, justify="left"))
    node.append(prop("Value", value, x + 2.54, y - min(ys) + 3.81, justify="left"))
    node.append(prop("Footprint", fp, x, y, hide=True))
    node.append(prop("Datasheet", "", x, y, hide=True))
    for n in pins:
        node.append(["pin", q(n), ["uuid", q(uid())]])
    node.append(["instances", ["project", q(NAME), ["path", q("/" + ROOT), ["reference", q(ref)], ["unit", "1"]]]])
    return node, u


def rot_for(default, out):
    v = default
    for r in (0, 90, 180, 270):
        if v == out:
            return r
        v = (v[1], -v[0])
    return 0


def gen_schematic():
    items, libs, sym_uuid, pwr_n = [], {}, {}, [0]
    lib_ids = {p["sym"] for p in PARTS} | {"power:GND", "power:+3V3", "power:+5V", "power:PWR_FLAG"}
    for lid in sorted(lib_ids):
        libs[lid] = lib_symbol(lid)
    flagged = set()

    def power(net, x, y, out):
        pwr_n[0] += 1
        default = (0, 1) if net == "GND" else (0, -1)
        node, _ = instance(f"power:{net}", f"#PWR{pwr_n[0]:02d}", net, "", x, y, rot_for(default, out), {"1": (0, 0, 0)},
                           hide_ref=True, in_bom=False)
        items.append(node)
        if net not in flagged:
            flagged.add(net)
            pwr_n[0] += 1
            node, _ = instance("power:PWR_FLAG", f"#FLG{pwr_n[0]:02d}", "PWR_FLAG", "", x, y,
                               0, {"1": (0, 0, 0)},
                               hide_ref=True, in_bom=False)
            items.append(node)

    for p in PARTS:
        pins = sym_pins(libs[p["sym"]])
        x0, y0 = p["sch"]
        node, u = instance(p["sym"], p["ref"], p["value"], p["fp"], x0, y0, 0, pins)
        sym_uuid[p["ref"]] = u
        items.append(node)
        for num, (px, py, ang) in pins.items():
            cx, cy = x0 + px, y0 - py
            ox, oy = -round(math.cos(math.radians(ang))), round(math.sin(math.radians(ang)))
            net = p["nets"].get(num)
            if net is None:
                items.append(["no_connect", ["at", f"{cx:.2f}", f"{cy:.2f}"], ["uuid", q(uid())]])
                continue
            ex, ey = cx + 5.08 * ox, cy + 5.08 * oy
            items.append(["wire", ["pts", ["xy", f"{cx:.2f}", f"{cy:.2f}"], ["xy", f"{ex:.2f}", f"{ey:.2f}"]],
                          ["stroke", ["width", "0"], ["type", "default"]], ["uuid", q(uid())]])
            if net in POWER and oy:
                power(net, ex, ey, (ox, oy))
                continue
            ang_l, just = {(-1, 0): (180, "right"), (1, 0): (0, "left"), (0, -1): (90, "left"), (0, 1): (270, "right")}[
                (ox, oy)]
            items.append(["global_label", q(net), ["shape", "passive"], ["at", f"{ex:.2f}", f"{ey:.2f}", str(ang_l)],
                          ["fields_autoplaced", "yes"],
                          ["effects", ["font", ["size", "1.27", "1.27"]], ["justify", just]], ["uuid", q(uid())],
                          prop("Intersheetrefs", "${INTERSHEET_REFS}", ex, ey, hide=True)])
        if p.get("names"):
            for num, (px, py, ang) in pins.items():
                items.append(["text", q(p["names"][int(num) - 1]), ["exclude_from_sim", "no"],
                              ["at", f"{x0 + 1.27:.2f}", f"{y0 - py:.2f}", "0"],
                              ["effects", ["font", ["size", "1.27", "1.27"]], ["justify", "left"]], ["uuid", q(uid())]])
    for i, t in enumerate(SCH_NOTES):
        items.append(["text", q(t), ["exclude_from_sim", "no"], ["at", "30.48", f"{215.9 + 6.35 * i:.2f}", "0"],
                      ["effects", ["font", ["size", "2" if i == 0 else "1.6", "2" if i == 0 else "1.6"]],
                       ["justify", "left"]], ["uuid", q(uid())]])
    sch = ["kicad_sch", ["version", "20250114"], ["generator", q("eeschema")], ["generator_version", q("9.0")],
           ["uuid", q(ROOT)], ["paper", q("A3")],
           ["title_block", ["title", q("VKU AIoT Station - board de cam ESP32")], ["date", q("2026-11-27")],
            ["rev", q("1.0")], ["company", q("VKU Da Nang")],
            ["comment", "1", q("Le Thanh Danh (23CE010), Nguyen Ba Thien (23CE076)")]],
           ["lib_symbols"] + [libs[k] for k in sorted(libs)]] + items + [
        ["sheet_instances", ["path", q("/"), ["page", q("1")]]], ["embedded_fonts", "no"]]
    (OUT / f"{NAME}.kicad_sch").write_text(dump(sch) + "\n", encoding="utf-8")
    return sym_uuid


def write_project():
    pro = {
        "board": {"design_settings": {
            "defaults": {"board_outline_line_width": 0.1, "copper_line_width": 0.2, "silk_line_width": 0.12,
                         "silk_text_size_h": 1.0, "silk_text_size_v": 1.0, "silk_text_thickness": 0.15},
            "rules": {"min_clearance": 0.2, "min_track_width": 0.2, "min_via_diameter": 0.6,
                      "min_through_hole_diameter": 0.3, "min_hole_to_hole": 0.25, "min_copper_edge_clearance": 0.5,
                      "min_hole_clearance": 0.25, "min_via_annular_width": 0.1, "min_silk_clearance": 0.0},
            "track_widths": [0.0, 0.3, 0.5, 0.6], "via_dimensions": [{"diameter": 0.0, "drill": 0.0},
                                                                     {"diameter": 0.8, "drill": 0.4}]}},
        "net_settings": {"classes": [
            {"name": "Default", "clearance": 0.2, "track_width": 0.3, "via_diameter": 0.8, "via_drill": 0.4,
             "microvia_diameter": 0.3, "microvia_drill": 0.1, "diff_pair_gap": 0.25, "diff_pair_width": 0.2,
             "diff_pair_via_gap": 0.25, "wire_width": 6, "bus_width": 12, "line_style": 0, "pcb_color": "rgba(0, 0, 0, 0.000)",
             "schematic_color": "rgba(0, 0, 0, 0.000)", "priority": 2147483647},
            {"name": "Power", "clearance": 0.2, "track_width": 0.6, "via_diameter": 0.8, "via_drill": 0.4,
             "microvia_diameter": 0.3, "microvia_drill": 0.1, "diff_pair_gap": 0.25, "diff_pair_width": 0.2,
             "diff_pair_via_gap": 0.25, "wire_width": 6, "bus_width": 12, "line_style": 0, "pcb_color": "rgba(0, 0, 0, 0.000)",
             "schematic_color": "rgba(0, 0, 0, 0.000)", "priority": 0}],
            "meta": {"version": 4}, "net_colors": None,
            "netclass_assignments": None,
            "netclass_patterns": [{"netclass": "Power", "pattern": n} for n in sorted(POWER)]},
        "meta": {"filename": f"{NAME}.kicad_pro", "version": 3},
        "sheets": [[ROOT, "Root"]],
    }
    (OUT / f"{NAME}.kicad_pro").write_text(json.dumps(pro, indent=2), encoding="utf-8")


def export_netlist():
    out = OUT / "build" / f"{NAME}.net"
    out.parent.mkdir(exist_ok=True)
    subprocess.run([CLI, "sch", "export", "netlist", "--format", "kicadsexpr", "-o", str(out),
                    str(OUT / f"{NAME}.kicad_sch")], check=True)
    root = parse(out.read_text(encoding="utf-8"))
    pad_net = {}
    for net in find(get(root, "nets"), "net"):
        name = unq(get(net, "name")[1])
        for nd in find(net, "node"):
            pad_net[(unq(get(nd, "ref")[1]), unq(get(nd, "pin")[1]))] = name
    return pad_net


# ---------------------------------------------------------------- router 45°
G = 0.635
F = G / 4
W, H = (139.7, 101.6) if SINGLE else (106.68, 82.55)
OX, OY = 50.8, 50.8
CLR, EDGE_CLR, MARGIN = 0.2, 0.5, 0.12
VIA_D, VIA_DRILL = 0.8, 0.4
WIDTH = {"GND": 0.4, "+5V": 0.5, "+3V3": 0.4} if SINGLE else {"GND": 0.6, "+5V": 0.6, "+3V3": 0.5}
SIG_W = 0.3
VIA_COST, TURN_COST = 7.0, 0.3
KEEPOUT = (AT["J1"][0] - 2.21, AT["J1"][1] - 10.94, AT["J2"][0] + 2.19, AT["J1"][1] - 1.74)
CX, EY = (AT["J1"][0] + AT["J2"][0]) / 2, AT["J1"][1]
JP_PAD, JP_DRILL, JP_COST, JP_K = 1.5, 0.8, 30.0, set(range(4, 41, 2))
NXF, NYF = int(round(W / F)) + 1, int(round(H / F)) + 1
NXN, NYN = (NXF - 1) // 4 + 1, (NYF - 1) // 4 + 1
NN = NXN * NYN
DIRS = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]
CAP = 2.0
XF = np.arange(NXF) * F
YF = np.arange(NYF) * F


def window(x0, y0, x1, y1):
    i0, i1 = max(0, int((x0 - CAP) / F)), min(NXF, int((x1 + CAP) / F) + 2)
    j0, j1 = max(0, int((y0 - CAP) / F)), min(NYF, int((y1 + CAP) / F) + 2)
    return j0, j1, i0, i1


def shape_dist(o, X, Y):
    k = o["kind"]
    if k == "circle":
        return np.hypot(X - o["x"], Y - o["y"]) - o["r"]
    if k == "rect":
        qx, qy = np.abs(X - o["x"]) - o["hw"], np.abs(Y - o["y"]) - o["hh"]
        return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0)
    x1, y1, x2, y2 = o["x1"], o["y1"], o["x2"], o["y2"]
    dx, dy = x2 - x1, y2 - y1
    ll = dx * dx + dy * dy
    t = np.clip(((X - x1) * dx + (Y - y1) * dy) / ll, 0, 1) if ll else 0
    return np.hypot(X - x1 - t * dx, Y - y1 - t * dy) - o["r"]


def bbox(o):
    if o["kind"] == "circle":
        return o["x"] - o["r"], o["y"] - o["r"], o["x"] + o["r"], o["y"] + o["r"]
    if o["kind"] == "rect":
        return o["x"] - o["hw"], o["y"] - o["hh"], o["x"] + o["hw"], o["y"] + o["hh"]
    return (min(o["x1"], o["x2"]) - o["r"], min(o["y1"], o["y2"]) - o["r"],
            max(o["x1"], o["x2"]) + o["r"], max(o["y1"], o["y2"]) + o["r"])


def stamp(d, o):
    j0, j1, i0, i1 = window(*bbox(o))
    X, Y = np.meshgrid(XF[i0:i1], YF[j0:j1])
    np.minimum(d[j0:j1, i0:i1], shape_dist(o, X, Y), out=d[j0:j1, i0:i1])


class Router:
    def __init__(self, obstacles, pads, courtyards=()):
        self.obs = obstacles
        self.pads = pads
        self.fobs = list(courtyards) + [dict(o, kind="circle", r=o.get("hw", o.get("r", 0.8)) + 0.3)
                                        if o["kind"] != "circle" else dict(o, r=o["r"] + 0.3) for o in obstacles]
        self.jumpers = []
        X, Y = np.meshgrid(XF, YF)
        base = np.minimum(np.minimum(X, W - X), np.minimum(Y, H - Y)) - (EDGE_CLR - CLR)
        kx0, ky0, kx1, ky1 = KEEPOUT
        stamp(base, dict(kind="rect", x=(kx0 + kx1) / 2, y=(ky0 + ky1) / 2, hw=(kx1 - kx0) / 2, hh=(ky1 - ky0) / 2))
        self.base = base
        self.tracks, self.vias = [], []

    def snapshot(self):
        return list(self.tracks), list(self.fobs), list(self.jumpers)

    def restore(self, snap):
        self.tracks, self.fobs, self.jumpers = (list(x) for x in snap)

    def rip(self, net):
        self.tracks = [o for o in self.tracks if o["net"] != net]
        self.fobs = [o for o in self.fobs if not (o.get("jp") and o["net"] == net)]
        self.jumpers = [j for j in self.jumpers if j[0] != net]

    def nets_near(self, net, pads, margin=5.0):
        ps = [p for p in pads if p["net"] == net]
        x0, x1 = min(p["x"] for p in ps) - margin, max(p["x"] for p in ps) + margin
        y0, y1 = min(p["y"] for p in ps) - margin, max(p["y"] for p in ps) + margin
        hits = {}
        for o in self.tracks:
            if o["net"] == net:
                continue
            if o["kind"] == "seg":
                pts = [(o["x1"] + (o["x2"] - o["x1"]) * t / 4, o["y1"] + (o["y2"] - o["y1"]) * t / 4) for t in range(5)]
            else:
                pts = [(o["x"], o["y"])]
            n = sum(1 for x, y in pts if x0 <= x <= x1 and y0 <= y <= y1)
            if n:
                hits[o["net"]] = hits.get(o["net"], 0) + n
        return sorted(hits, key=hits.get, reverse=True)

    def field(self, net):
        d = [self.base.copy(), self.base.copy()]
        for o in self.obs + self.tracks:
            if o["net"] != net:
                for L in o["layers"]:
                    stamp(d[L], o)
        return d

    def route(self, net):
        w = WIDTH.get(net, SIG_W)
        d = self.field(net)
        req = w / 2 + CLR
        loose = [(x >= req).tobytes() for x in (np.ascontiguousarray(d[0]), np.ascontiguousarray(d[1]))]
        strict = [(x >= req + MARGIN).tobytes() for x in (np.ascontiguousarray(d[0]), np.ascontiguousarray(d[1]))]
        vreq = VIA_D / 2 + CLR
        vnode = ((d[0][::4, ::4] >= vreq) & (d[1][::4, ::4] >= vreq))
        viaok = bytes(NN) if SINGLE else np.ascontiguousarray(vnode).tobytes()
        pads = [p for p in self.pads if p["net"] == net]
        groups, centers, thnodes = [], [], set()
        X, Y = np.meshgrid(np.arange(NXN) * G, np.arange(NYN) * G)
        for p in pads:
            inside = shape_dist(p, X, Y) <= -0.05
            bs, as_ = np.nonzero(inside)
            nodes = set()
            for L in ((1,) if SINGLE else p["layers"]):
                for b, a in zip(bs.tolist(), as_.tolist()):
                    if loose[L][(4 * b) * NXF + 4 * a]:
                        nodes.add(L * NN + b * NXN + a)
            if len(p["layers"]) == 2 and not SINGLE:
                thnodes.update(n % NN for n in nodes)
            if not nodes:
                raise RuntimeError(f"pad {p['ref']}.{p['num']} ({net}) khong co nut luoi")
            groups.append(nodes)
            centers.append((p["x"] / G, p["y"] / G, max(p.get("hw", p.get("r", 0.8)), 0.3) / G))
        jumps = None
        if SINGLE:
            dF = np.full((NYF, NXF), 9.0)
            for o in self.fobs:
                stamp(dF, o)
            fok = np.ascontiguousarray(dF[::4, ::4] >= 0.45).tobytes()
            jok = np.ascontiguousarray(d[1][::4, ::4] >= JP_PAD / 2 + CLR).tobytes()
            jumps = (jok, fok, 5.0 if net == "GND" else JP_COST, set(range(4, 121, 2)) if net == "GND" else JP_K)
        tree = set(groups[0])
        left = list(range(1, len(groups)))
        lc = [1.0, 1.25] if net not in POWER else ([1.3, 1.0] if net == "GND" else [1.1, 1.1])
        new_tracks, new_vias, new_jp, fobs0 = [], [], [], len(self.fobs)
        while left:
            target = {n: i for i in left for n in groups[i]}
            cs = [centers[i] for i in left]
            res = self.astar(tree, target, cs, loose, strict, viaok, thnodes, lc)
            if res is None and jumps:
                res = self.astar(tree, target, cs, loose, strict, viaok, thnodes, lc, jumps)
            if res is None:
                del self.fobs[fobs0:]
                return False
            path, gi = res
            tree.update(n for n in path)
            tree.update(groups[gi])
            left.remove(gi)
            segs, vias, jps = self.geometry(path, thnodes)
            for (x1, y1, x2, y2) in jps:
                for x, y in ((x1, y1), (x2, y2)):
                    new_vias.append(dict(kind="circle", x=x, y=y, r=JP_PAD / 2, net=net, layers=(1,), jumper=True))
                    self.fobs.append(dict(kind="circle", x=x, y=y, r=JP_PAD / 2 + 0.3, net=net, jp=True))
                self.fobs.append(dict(kind="seg", x1=x1, y1=y1, x2=x2, y2=y2, r=0.5, net=net, jp=True))
                new_jp.append((net, x1, y1, x2, y2))
            for (L, x1, y1, x2, y2) in segs:
                new_tracks.append(dict(kind="seg", x1=x1, y1=y1, x2=x2, y2=y2, r=w / 2, net=net, layers=(L,), w=w))
            for (x, y) in vias:
                new_vias.append(dict(kind="circle", x=x, y=y, r=VIA_D / 2, net=net, layers=(0, 1)))
        self.tracks += new_tracks + new_vias
        self.jumpers += new_jp
        return True

    @staticmethod
    def astar(sources, target, centers, loose, strict, viaok, thnodes, lc, jumps=None):
        def h(a, b):
            best = 1e9
            for cx, cy, r in centers:
                dx, dy = abs(a - cx), abs(b - cy)
                best = min(best, max(dx, dy) - min(dx, dy) + 1.4142 * min(dx, dy) - r)
            return max(best, 0.0)

        gs, parent, heap = {}, {}, []
        for s in sources:
            st = s * 10 + 8
            gs[st] = 0.0
            parent[st] = None
            r = s % NN
            heapq.heappush(heap, (h(r % NXN, r // NXN), 0.0, st))
        sq2 = math.sqrt(2)
        while heap:
            _, gc, st = heapq.heappop(heap)
            if gc > gs[st] + 1e-9:
                continue
            node, dd = divmod(st, 10)
            if node in target and node not in sources:
                path = []
                while st is not None:
                    path.append(st // 10)
                    st = parent[st]
                return path[::-1], target[node]
            L, rem = divmod(node, NN)
            b, a = divmod(rem, NXN)
            fx, fy = 4 * a, 4 * b
            lm, sm = loose[L], strict[L]
            for nd in (range(8) if dd >= 8 else (dd, (dd + 1) & 7, (dd - 1) & 7)):
                dx, dy = DIRS[nd]
                na, nb = a + dx, b + dy
                if not (0 <= na < NXN and 0 <= nb < NYN):
                    continue
                if not lm[(fy + 4 * dy) * NXF + fx + 4 * dx]:
                    continue
                chk = sm if dx and dy else lm
                if not (chk[(fy + dy) * NXF + fx + dx] and chk[(fy + 2 * dy) * NXF + fx + 2 * dx]
                        and chk[(fy + 3 * dy) * NXF + fx + 3 * dx]):
                    continue
                cost = gc + (sq2 if dx and dy else 1.0) * lc[L] + (TURN_COST if dd < 8 and nd != dd else 0.0)
                ns = (node + dx + dy * NXN) * 10 + nd
                if cost < gs.get(ns, 1e18) - 1e-9:
                    gs[ns] = cost
                    parent[ns] = st
                    heapq.heappush(heap, (cost + h(na, nb) * min(lc), cost, ns))
            if jumps and dd != 9 and jumps[0][rem] and jumps[1][rem]:
                jok, fok, jcost, jk = jumps
                for dx, dy in ((1, 0), (0, 1), (-1, 0), (0, -1)):
                    for k in range(1, max(jk) + 1):
                        na, nb = a + k * dx, b + k * dy
                        if not (0 <= na < NXN and 0 <= nb < NYN):
                            break
                        r2 = nb * NXN + na
                        if not fok[r2]:
                            break
                        if k in jk and jok[r2] and lm[(4 * nb) * NXF + 4 * na]:
                            ns = (L * NN + r2) * 10 + 9
                            cost = gc + jcost + 0.3 * k
                            if cost < gs.get(ns, 1e18) - 1e-9:
                                gs[ns] = cost
                                parent[ns] = st
                                heapq.heappush(heap, (cost + h(na, nb) * min(lc), cost, ns))
            if rem in thnodes:
                c = 0.05
            elif viaok[rem]:
                c = VIA_COST
            else:
                continue
            ns = (rem + (1 - L) * NN) * 10 + 8
            cost = gc + c
            if cost < gs.get(ns, 1e18) - 1e-9:
                gs[ns] = cost
                parent[ns] = st
                heapq.heappush(heap, (cost + h(a, b) * min(lc), cost, ns))
        return None

    @staticmethod
    def geometry(path, thnodes):
        segs, vias, jps, runs, cur = [], [], [], [], [path[0]]
        for n in path[1:]:
            pa, pb = (cur[-1] % NN) % NXN, (cur[-1] % NN) // NXN
            na, nb = (n % NN) % NXN, (n % NN) // NXN
            if n // NN == cur[-1] // NN and max(abs(na - pa), abs(nb - pb)) > 1:
                jps.append((pa * G, pb * G, na * G, nb * G))
                runs.append(cur)
                cur = [n]
            elif n // NN != cur[-1] // NN:
                if n % NN not in thnodes:
                    r = n % NN
                    vias.append(((r % NXN) * G, (r // NXN) * G))
                runs.append(cur)
                cur = [n]
            else:
                cur.append(n)
        runs.append(cur)
        for run in runs:
            if len(run) < 2:
                continue
            L = run[0] // NN
            pts = [((n % NN) % NXN, (n % NN) // NXN) for n in run]
            keep = [pts[0]]
            for i in range(1, len(pts) - 1):
                d1 = (pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1])
                d2 = (pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1])
                if d1 != d2:
                    keep.append(pts[i])
            keep.append(pts[-1])
            for (a1, b1), (a2, b2) in zip(keep, keep[1:]):
                segs.append((L, a1 * G, b1 * G, a2 * G, b2 * G))
        return segs, vias, jps


# ---------------------------------------------------------------- PCB


def gen_pcb(pad_net, sym_uuid):
    import pcbnew

    def mm(v):
        return pcbnew.FromMM(v)

    def pt(x, y):
        return pcbnew.VECTOR2I(mm(OX + x), mm(OY + y))

    path = OUT / f"{NAME}.kicad_pcb"
    board = pcbnew.NewBoard(str(path))
    board.SetCopperLayerCount(2)
    nets = {}

    def net(name):
        if name not in nets:
            ni = pcbnew.NETINFO_ITEM(board, name)
            board.Add(ni)
            nets[name] = ni
        return nets[name]

    def text(s, x, y, size=1.0, layer=None, just="center", bold=False):
        t = pcbnew.PCB_TEXT(board)
        t.SetText(s)
        t.SetPosition(pt(x, y))
        t.SetLayer(layer if layer is not None else pcbnew.F_SilkS)
        t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
        t.SetTextThickness(mm(0.2 if bold else 0.15))
        t.SetHorizJustify({"left": pcbnew.GR_TEXT_H_ALIGN_LEFT, "right": pcbnew.GR_TEXT_H_ALIGN_RIGHT,
                           "center": pcbnew.GR_TEXT_H_ALIGN_CENTER}[just])
        board.Add(t)

    pads, obstacles, courts = [], [], []
    for p in PARTS:
        lib, name = p["fp"].split(":")
        fp = pcbnew.FootprintLoad(str(FPLIB / f"{lib}.pretty"), name)
        fp.SetFPID(pcbnew.LIB_ID(lib, name))
        fp.SetReference(p["ref"])
        fp.SetValue(p["value"])
        fp.SetPosition(pt(*p["at"]))
        fp.SetOrientationDegrees(p["rot"])
        fp.SetPath(pcbnew.KIID_PATH("/" + sym_uuid[p["ref"]]))
        fp.SetSheetname("Root")
        fp.SetSheetfile(f"{NAME}.kicad_sch")
        if p["ref"].startswith(("J", "H")):
            fp.Reference().SetVisible(False)
        board.Add(fp)
        cb = fp.GetCourtyard(pcbnew.F_CrtYd).BBox()
        cx0, cy0 = pcbnew.ToMM(cb.GetX()) - OX, pcbnew.ToMM(cb.GetY()) - OY
        cw, ch = pcbnew.ToMM(cb.GetWidth()), pcbnew.ToMM(cb.GetHeight())
        courts.append(dict(kind="rect", x=cx0 + cw / 2, y=cy0 + ch / 2, hw=cw / 2 + 0.2, hh=ch / 2 + 0.2, net="__court"))
        for pad in fp.Pads():
            num = pad.GetNumber()
            nname = pad_net.get((p["ref"], num))
            if nname:
                pad.SetNet(net(nname))
            c = pad.GetPosition()
            x, y = pcbnew.ToMM(c.x) - OX, pcbnew.ToMM(c.y) - OY
            key = nname or f"__nc_{p['ref']}_{num}"
            if pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                r = pcbnew.ToMM(pad.GetDrillSize().x) / 2 + (CLR + 0.05)
                obstacles.append(dict(kind="circle", x=x, y=y, r=r, net="__hole", layers=(0, 1)))
                continue
            sz = pad.GetSize(pcbnew.F_Cu)
            sw, sh = pcbnew.ToMM(sz.x), pcbnew.ToMM(sz.y)
            if round(pad.GetOrientation().AsDegrees()) % 180 == 90:
                sw, sh = sh, sw
            shape = pad.GetShape(pcbnew.F_Cu)
            if shape == pcbnew.PAD_SHAPE_CIRCLE:
                o = dict(kind="circle", x=x, y=y, r=sw / 2)
            elif shape == pcbnew.PAD_SHAPE_OVAL and abs(sw - sh) > 1e-3:
                r = min(sw, sh) / 2
                ex, ey = (sw / 2 - r, 0) if sw > sh else (0, sh / 2 - r)
                o = dict(kind="seg", x1=x - ex, y1=y - ey, x2=x + ex, y2=y + ey, r=r, hw=max(sw, sh) / 2, x=x, y=y)
            elif shape == pcbnew.PAD_SHAPE_OVAL:
                o = dict(kind="circle", x=x, y=y, r=sw / 2)
            else:
                o = dict(kind="rect", x=x, y=y, hw=sw / 2, hh=sh / 2)
            o.update(net=key, layers=(0, 1), ref=p["ref"], num=num)
            obstacles.append(o)
            if nname:
                pads.append(o)
        if p.get("names"):
            px, py = p["at"]
            dx = 1.75 * p["lab"]
            for i, nm in enumerate(p["names"]):
                text(nm, px + dx, py + 2.54 * i, 0.9, just="left" if p["lab"] > 0 else "right")
            if p["title"]:
                text(p["title"], px + (1.0 if p["lab"] > 0 else -1.0), py - 2.6, 1.0,
                     just="left" if p["lab"] > 0 else "right", bold=True)

    rect = pcbnew.PCB_SHAPE(board)
    rect.SetShape(pcbnew.SHAPE_T_RECT)
    rect.SetStart(pt(0, 0))
    rect.SetEnd(pt(W, H))
    rect.SetLayer(pcbnew.Edge_Cuts)
    rect.SetWidth(mm(0.1))
    board.Add(rect)

    text("VKU AIoT STATION", CX, 5.5, 1.6, bold=True)
    text(f"Board de cam ESP32 DevKit V1 - {'1 lop' if SINGLE else '2 lop'} - rev 1.0 - 2026", CX, 8.5, 0.9)
    text("ESP32 DEVKIT V1 (30 pin)", CX, EY + 16.51, 1.0, bold=True)
    text("anten - khong do dong", CX, EY - 6.34, 0.9)
    text("USB", CX, EY + 40.06, 1.2, bold=True)
    text("Le Thanh Danh - Nguyen Ba Thien", CX, H - 3.15, 0.9)
    text("LED XANH", AT["D1"][0] + 5.08, AT["D1"][1], 0.9, just="left")
    text("LED DO", AT["D2"][0] + 5.08, AT["D2"][1], 0.9, just="left")

    order_sig = sorted({v for v in pad_net.values() if not v.startswith("unconnected")} - POWER)
    # Ban 1 lop: chi di day tin hieu; GND/+5V/+3V3 de lai (ratsnest) cho nguoi dung tu noi
    order = order_sig if SINGLE else ["+5V", "+3V3"] + order_sig + ["GND"]
    best = None
    for attempt in range(3):
        r = Router(obstacles, pads, courts)
        failed = [n for n in order if len([p for p in pads if p["net"] == n]) > 1 and not r.route(n)]
        print(f"[route] lan {attempt + 1}: thu tu {order[:4]}... loi {failed}")
        if best is None or len(failed) < len(best[1]):
            best = (r, failed)
        if not failed:
            break
        order = failed + [n for n in order if n not in failed]
    router, failed = best
    import random
    rng = random.Random(7)
    multi = {n for n in order if len([p for p in pads if p["net"] == n]) > 1}
    for t in range(60):
        if not failed:
            break
        f = rng.choice(failed)
        near = [n for n in router.nets_near(f, pads) if n in multi]
        if not near:
            continue
        k = rng.randint(1, min(4, len(near)))
        pool = near[:max(k, min(8, len(near)))]
        rip = rng.sample(pool, k)
        snap = router.snapshot()
        for n in rip:
            router.rip(n)
        redo = rip[:]
        rng.shuffle(redo)
        ok = router.route(f) and all(router.route(n) for n in redo)
        print(f"[sua] lan {t + 1}: {f} <- go {rip}: {'OK' if ok else 'that bai'}")
        if ok:
            failed.remove(f)
        else:
            router.restore(snap)

    for i, (jn, x1, y1, x2, y2) in enumerate(router.jumpers):
        fp = pcbnew.FOOTPRINT(board)
        fp.SetReference(f"W{i + 1}")
        fp.SetValue("Day nhay")
        fp.SetBoardOnly(True)
        fp.SetExcludedFromPosFiles(True)
        fp.SetAllowMissingCourtyard(True)
        fp.SetDuplicatePadNumbersAreJumpers(True)
        fp.SetPosition(pt((x1 + x2) / 2, (y1 + y2) / 2))
        board.Add(fp)
        for x, y in ((x1, y1), (x2, y2)):
            pad = pcbnew.PAD(fp)
            pad.SetNumber("1")
            pad.SetAttribute(pcbnew.PAD_ATTRIB_PTH)
            pad.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
            pad.SetSize(pcbnew.VECTOR2I(mm(JP_PAD), mm(JP_PAD)))
            pad.SetDrillSize(pcbnew.VECTOR2I(mm(JP_DRILL), mm(JP_DRILL)))
            pad.SetLayerSet(pad.PTHMask())
            pad.SetPosition(pt(x, y))
            pad.SetNet(nets[jn])
            fp.Add(pad)
        ln = pcbnew.PCB_SHAPE(fp)
        ln.SetShape(pcbnew.SHAPE_T_SEGMENT)
        ux, uy = (x2 - x1) / math.hypot(x2 - x1, y2 - y1), (y2 - y1) / math.hypot(x2 - x1, y2 - y1)
        gap = JP_PAD / 2 + 0.25
        ln.SetStart(pt(x1 + ux * gap, y1 + uy * gap))
        ln.SetEnd(pt(x2 - ux * gap, y2 - uy * gap))
        ln.SetLayer(pcbnew.F_SilkS)
        ln.SetWidth(mm(0.3))
        fp.Add(ln)
        fp.Reference().SetPosition(pt((x1 + x2) / 2 + (1.2 if x1 == x2 else 0), (y1 + y2) / 2 - (0 if x1 == x2 else 1.2)))
        fp.Reference().SetTextSize(pcbnew.VECTOR2I(mm(0.8), mm(0.8)))
        fp.Reference().SetTextThickness(mm(0.12))
        fp.Reference().SetLayer(pcbnew.F_SilkS)
        fp.Value().SetVisible(False)

    for o in router.tracks:
        if o.get("jumper"):
            continue
        if o["kind"] == "seg":
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(pt(o["x1"], o["y1"]))
            t.SetEnd(pt(o["x2"], o["y2"]))
            t.SetWidth(mm(o["w"]))
            t.SetLayer(pcbnew.F_Cu if o["layers"][0] == 0 else pcbnew.B_Cu)
        else:
            t = pcbnew.PCB_VIA(board)
            t.SetPosition(pt(o["x"], o["y"]))
            t.SetViaType(pcbnew.VIATYPE_THROUGH)
            t.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
            t.SetDrill(mm(VIA_DRILL))
            t.SetWidth(mm(VIA_D))
        t.SetNet(nets[o["net"]])
        board.Add(t)

    def outline(z, x0, y0, x1, y1):
        z.Outline().NewOutline()
        for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            z.Outline().Append(pt(x, y))

    for layer in (() if SINGLE else (pcbnew.B_Cu, pcbnew.F_Cu)):
        z = pcbnew.ZONE(board)
        z.SetLayer(layer)
        z.SetNet(nets["GND"])
        outline(z, 0, 0, W, H)
        z.SetLocalClearance(mm(0.3))
        z.SetMinThickness(mm(0.25))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL if layer == pcbnew.B_Cu else pcbnew.ZONE_CONNECTION_FULL)
        z.SetThermalReliefGap(mm(0.4))
        z.SetThermalReliefSpokeWidth(mm(0.5))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        z.SetZoneName(f"GND_{'B' if layer == pcbnew.B_Cu else 'F'}")
        board.Add(z)
    k = pcbnew.ZONE(board)
    k.SetIsRuleArea(True)
    k.SetLayerSet(pcbnew.LSET.AllCuMask())
    k.SetDoNotAllowTracks(True)
    k.SetDoNotAllowVias(True)
    k.SetDoNotAllowPads(False)
    k.SetDoNotAllowFootprints(False)
    k.SetDoNotAllowZoneFills(True)
    k.SetZoneName("ANTENNA_KEEPOUT")
    outline(k, *KEEPOUT)
    board.Add(k)

    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(str(path))
    return failed


def main():
    OUT.mkdir(exist_ok=True)
    sym_uuid = gen_schematic()
    write_project()
    subprocess.run([CLI, "sch", "upgrade", str(OUT / f"{NAME}.kicad_sch")], check=True)
    pad_net = export_netlist()
    failed = gen_pcb(pad_net, sym_uuid)
    print("Da ghi", OUT / f"{NAME}.kicad_pcb", "- net chua noi:", failed or "khong")


if __name__ == "__main__":
    main()
