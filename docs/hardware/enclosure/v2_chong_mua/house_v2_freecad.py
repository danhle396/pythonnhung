"""Vỏ trạm v2 chống mưa (mm), dựng bằng FreeCAD. Bản cũ (../house_freecad.py) giữ nguyên.

Chạy:  "%LOCALAPPDATA%\\Programs\\FreeCAD 1.1\\bin\\FreeCAD.exe" house_v2_freecad.py
       (dùng FreeCAD.exe có giao diện để file .FCStd lưu cả màu và trạng thái hiện; xong tự đóng)

Một vỏ hai tầng: mạch nguồn 100 x 100 x 30 nằm dưới đáy, bo trạm 87 x 103 (cảm biến hàn trên bo) trên kệ.
4 file STL đã đặt đúng tư thế in:
  than_vo.stl  thân 170 x 160 x 125: khe thông gió có lá chớp bè ra ngoài ở 3 mặt cho khí vào, đáy kín,
               lỗ luồn dây Ø10 + 2 lỗ vít ở mặt +x cho giá tấm mưa, 6 gân kê nguồn cao 15 mm, 4 cột góc đỡ kệ
  gia_mua.stl  giá tấm mưa YL-83 bắt vít ngoài mặt +x: khay dốc 15° (tấm lộ trời), chụp che đầu chân cắm
               và lỗ dây, miệng chụp quay xuống + gờ nhỏ giọt (nước phải đi ngược lên mới tới lỗ dây)
  ke.stl       kệ khung đỡ bo (viền + thanh chữ thập, 4 ô trống cho khí và dây đi qua)
  nap.stl      nắp có gờ úp ra ngoài thân, bắt vít ngang, in lật ngược
  mai.stl      mái chóp dán lên nắp bằng silicone
Không kín hoàn toàn (MQ-2, DHT22 trên bo cần không khí): chống mưa bằng mái, lá chớp, bo kê cao, xa thành có khe.
"""

import os

import FreeCAD as App
import Part

V = App.Vector
OUT = os.path.dirname(os.path.abspath(__file__))
BED = 180.0

L, W, H = 170.0, 160.0, 125.0  # rộng tối đa còn in được (mái 180 = hết bàn in), cao thêm chỗ đi dây
WALL = 2.4  # thành gờ nắp (chỗ bắt vít) và tấm lưng giá
FLOOR, LID_T = 1.6, 1.6  # đáy thân, mặt nắp (mỏng bớt để đỡ tốn nhựa)
CLEAR = 0.3  # hở giữa gờ nắp và thành hộp
SKIRT = 10.0  # gờ nắp úp xuống
PILOT, THROUGH = 2.6, 3.4  # vít M3 tự ren vào hộp / lỗ trơn trên gờ nắp
SCREW_Y, SCREW_DOWN = 45.0, 5.0
RIB_H, RIB_T, RIB_LEN = 15.0, 2.0, 120.0  # gân kê mạch nguồn cao khỏi đáy (nước đọng chảy ra lỗ đáy)
POWER = (100.0, 100.0, 30.0)  # mạch nguồn (người dùng đo 17/12)
Z_SHELF, SHELF_T, POST = 57.0, 2.0, 8.0  # kệ đỡ bo: mặt dưới ở z = 57 (10 mm trên nguồn cho dây USB), cột góc 8 x 8
RIB_X = (-62.0, -37.5, -12.5, 12.5, 37.5, 62.0)
ROOF_L, ROOF_W, ROOF_H, ROOF_T = 180.0, 170.0, 70.0, 1.6
# Tấm mưa YL-83 (đã đo 40 x 54 mm): rộng 40, dày 1,6; đầu có chân cắm nằm trong lồng, chặn tấm không tuột ra
PLATE_W, PLATE_T = 40.0, 1.6
TRAY_Z, SLOT_TILT = 85.0, 15.0  # mặt khay ở sát thành, dốc 15° xuống phía ngoài
HOOD_D, HOOD_H, WIRE_D = 18.0, 26.0, 10.0  # chụp: sâu 18 (che đầu chân cắm), cao 26; lỗ dây Ø10 (lọt đầu dupont 2 chân)
CT = 2.4  # thành thân vỏ (lá chớp đã nằm ngoài nên thành không cần dày)
VENT_H, VENT_PITCH, VENT_Z0 = 4.0, 10.0, 14.0  # khe thông gió cao 4, cách nhau 10, khe thấp nhất ở z = 14
VENT_SEG = 20.0  # mỗi đoạn khe dài ~20 mm
BLADE_T, BLADE_OUT = 1.6, 8.0  # lá chớp dày 1,6, bè ra 8 mm dốc 45°: mép lá thấp hơn đáy khe 3 mm


def box(x0, y0, z0, x1, y1, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def cbox(cx, cy, sx, sy, z0, z1):
    return box(cx - sx / 2, cy - sy / 2, z0, cx + sx / 2, cy + sy / 2, z1)


def side_hole(x_from, sign, y, z, d, depth):
    return Part.makeCylinder(d / 2, depth, V(x_from, y, z), V(sign, 0, 0))


def make_lid():
    """Toạ độ lắp: mặt dưới tấm nắp ở z = 0 (đặt lên miệng hộp)."""
    ol, ow = L + 2 * (CLEAR + WALL), W + 2 * (CLEAR + WALL)
    s = cbox(0, 0, ol, ow, -SKIRT, LID_T).cut(cbox(0, 0, L + 2 * CLEAR, W + 2 * CLEAR, -SKIRT - 1, 0))
    for sx in (-1, 1):
        for sy in (-1, 1):
            s = s.cut(side_hole(sx * (ol / 2 + 1), -sx, sy * SCREW_Y, -SCREW_DOWN, THROUGH, 5))
    return s.removeSplitter()


def pyramid(hl, hw, h, z0):
    c = [V(-hl, -hw, z0), V(hl, -hw, z0), V(hl, hw, z0), V(-hl, hw, z0)]
    apex = V(0, 0, z0 + h)
    faces = [Part.Face(Part.makePolygon(c + [c[0]]))]
    for i in range(4):
        faces.append(Part.Face(Part.makePolygon([c[i], c[(i + 1) % 4], apex, c[i]])))
    return Part.Solid(Part.Shell(faces))


def make_roof():
    outer = pyramid(ROOF_L / 2, ROOF_W / 2, ROOF_H, 0)
    # lòng mái: hạ cùng một hình chóp xuống để bề dày vuông góc mặt dốc ≈ ROOF_T
    drop = ROOF_T * (ROOF_H**2 + (ROOF_W / 2) ** 2) ** 0.5 / (ROOF_W / 2)
    return outer.cut(pyramid(ROOF_L / 2, ROOF_W / 2, ROOF_H, -drop))


def vent(face, length, z):
    """Một khe thông gió + lá chớp bè ra ngoài (dốc 45°, in không cần đỡ) + 2 má chắn ở 2 đầu.

    face: "+y", "-y" hoặc "-x". Trả về (phần đắp thêm, phần khoét).
    """
    zr = z + VENT_H + 1  # chân lá trên mép khe 1 mm
    tip = zr - BLADE_OUT  # = z - 3: thấp hơn đáy khe nên mưa xiên/ngang không chiếu thẳng vào khe
    blade = [(-0.1, zr), (BLADE_OUT, tip), (BLADE_OUT, tip + BLADE_T), (-0.1, zr + BLADE_T)]
    cheek = [(-0.1, zr + BLADE_T), (BLADE_OUT, tip + BLADE_T), (BLADE_OUT, tip), (-0.1, tip)]

    def solid(pts, a, b):
        sign = 1 if face[0] == "+" else -1
        if face[1] == "y":
            vs = [V(a, sign * (W / 2 + n), zz) for n, zz in pts]
            return Part.Face(Part.makePolygon(vs + [vs[0]])).extrude(V(b - a, 0, 0))
        vs = [V(sign * (L / 2 + n), a, zz) for n, zz in pts]
        return Part.Face(Part.makePolygon(vs + [vs[0]])).extrude(V(0, b - a, 0))

    add = solid(blade, -length / 2 - 1.6, length / 2 + 1.6)
    for a in (-length / 2 - 1.6, length / 2):
        add = add.fuse(solid(cheek, a, a + 1.6))
    sign = 1 if face[0] == "+" else -1
    seg = (length + 2.0) / round((length + 2.0) / (VENT_SEG + 2.0))  # đoạn khe + trụ 2 mm: trần khe chỉ bắc cầu ~20 mm
    hole = None
    a = -length / 2
    while a < length / 2 - 1:
        b = min(a + seg - 2.0, length / 2)
        if face[1] == "y":
            h = box(a, min(sign * (W / 2 - CT - 1), sign * (W / 2 + 1)), z, b, max(sign * (W / 2 - CT - 1), sign * (W / 2 + 1)), z + VENT_H)
        else:
            h = box(min(sign * (L / 2 - CT - 1), sign * (L / 2 + 1)), a, z, max(sign * (L / 2 - CT - 1), sign * (L / 2 + 1)), b, z + VENT_H)
        hole = h if hole is None else hole.fuse(h)
        a += seg
    return add, hole


def make_body():
    s = cbox(0, 0, L, W, 0, H).cut(cbox(0, 0, L - 2 * CT, W - 2 * CT, FLOOR, H + 1))
    z = VENT_Z0
    while z + VENT_H + 1 + BLADE_T <= H - SKIRT - 1:  # lá trên cùng nằm dưới gờ nắp
        for face, length in (("+y", L - 30), ("-y", L - 30), ("-x", 70)):  # mặt +x dành cho giá tấm mưa
            add, hole = vent(face, length, z)
            s = s.fuse(add).cut(hole)
        z += VENT_PITCH
    for sx in (-1, 1):
        for sy in (-1, 1):
            s = s.fuse(cbox(sx * (L / 2 - WALL - 4), sy * SCREW_Y, 8.2, 10, FLOOR - 0.1, H))
    for sx in (-1, 1):
        for sy in (-1, 1):
            s = s.cut(side_hole(sx * (L / 2 + 1), -sx, sy * SCREW_Y, H - SCREW_DOWN, PILOT, 10))
    for x in RIB_X:  # đáy kín (người dùng yêu cầu 17/12), không còn lỗ
        s = s.fuse(cbox(x, 0, RIB_T, RIB_LEN, FLOOR - 0.1, WALL + RIB_H))
    for sx in (-1, 1):
        for sy in (-1, 1):  # cột ở 4 góc trong (không có lá chớp ở góc) đỡ kệ
            s = s.fuse(cbox(sx * (L / 2 - CT - POST / 2 + 0.1), sy * (W / 2 - CT - POST / 2 + 0.1), POST, POST, FLOOR - 0.1, Z_SHELF))
    s = s.cut(side_hole(L / 2 + 1, -1, 0, TRAY_Z + 15, WIRE_D, CT + 2))  # lỗ dây, nằm trong chụp của giá
    for sy in (-1, 1):
        s = s.cut(side_hole(L / 2 + 1, -1, sy * 31, TRAY_Z + 5, PILOT, CT + 2))  # vít M3 bắt giá
    return s.removeSplitter()


def make_shelf():
    """Kệ đỡ bo, toạ độ lắp: mặt dưới ở z = Z_SHELF."""
    sl, sw = L - 2 * CT - 1.0, W - 2 * CT - 1.0
    s = cbox(0, 0, sl, sw, Z_SHELF, Z_SHELF + SHELF_T)
    for sx in (-1, 1):
        for sy in (-1, 1):  # chừa gân vít
            s = s.cut(cbox(sx * (L / 2 - WALL - 4), sy * SCREW_Y, 9.2, 11, Z_SHELF - 1, Z_SHELF + SHELF_T + 1))
    rim, bar = 10.0, 12.0  # kệ dạng khung: viền 10 + thanh chữ thập 12, 4 ô trống (đỡ tốn nhựa, khí và dây đi qua)
    for sx in (-1, 1):
        for sy in (-1, 1):
            x0, x1 = sorted((sx * bar / 2, sx * (sl / 2 - rim)))
            y0, y1 = sorted((sy * bar / 2, sy * (sw / 2 - rim)))
            s = s.cut(box(x0, y0, Z_SHELF - 1, x1, y1, Z_SHELF + SHELF_T + 1))
    return s.removeSplitter()


def tilted(shape):
    """Xoay quanh mép khay sát thành: phía ngoài thấp xuống SLOT_TILT độ."""
    shape.rotate(V(L / 2, 0, TRAY_Z), V(0, 1, 0), SLOT_TILT)
    return shape


def local(u0, u1, y0, y1, w0, w1):
    """Hộp trong hệ khay (u ra ngoài theo mặt khay, w vuông góc mặt khay), đã xoay về toạ độ lắp."""
    return tilted(box(L / 2 + u0, y0, TRAY_Z + w0, L / 2 + u1, y1, TRAY_Z + w1))


def make_rain_mount():
    """Giá tấm mưa YL-83, toạ độ lắp (mặt ngoài thành +x ở x = L/2)."""
    gw = PLATE_W / 2 + 1  # nửa khoảng giữa 2 ray
    tray = local(3, 63, -gw - 2, gw + 2, -3, 0)
    for sy in (-1, 1):
        tray = tray.fuse(local(3, 63, sy * gw if sy > 0 else -gw - 2, gw + 2 if sy > 0 else -gw, 0, 2.5))  # ray 2 bên
        tray = tray.fuse(local(3 + 54.5, 63, gw - 4 if sy > 0 else -gw, gw if sy > 0 else -gw + 4, 0, 2.5))  # vấu chặn cuối
    hood = local(-12, HOOD_D, -gw - 4, gw + 4, HOOD_H - 2.5, HOOD_H)  # mái chụp, kéo sát tận thành (phần thừa cắt ở dưới)
    for sy in (-1, 1):
        hood = hood.fuse(local(-12, HOOD_D, sy * (gw + 2) if sy > 0 else -gw - 4, gw + 4 if sy > 0 else -gw - 2, -3, HOOD_H))  # má 2 bên
    hood = hood.fuse(local(HOOD_D - 2, HOOD_D, -gw - 4, gw + 4, PLATE_T + 3, HOOD_H))  # gờ nhỏ giọt, cách mặt tấm 3 mm
    back = box(L / 2, -36, TRAY_Z - 16, L / 2 + 3, 36, H - SKIRT - 1)  # tấm lưng dừng dưới gờ nắp
    s = back.fuse(tray).fuse(hood)
    for sy in (-1, 1):  # gân đỡ dưới khay
        g = Part.Face(Part.makePolygon([V(L / 2 + 2, 0, TRAY_Z - 2), V(L / 2 + 45, 0, TRAY_Z - 3 - 45 * 0.27),
                                        V(L / 2 + 2, 0, TRAY_Z - 15), V(L / 2 + 2, 0, TRAY_Z - 2)])).extrude(V(0, 2, 0))
        g.translate(V(0, sy * (gw + 1) - 1, 0))
        s = s.fuse(g)
    s = s.common(box(L / 2, -50, TRAY_Z - 40, L / 2 + 80, 50, H - SKIRT - 1))
    s = s.cut(side_hole(L / 2 + 5, -1, 0, TRAY_Z + 15, WIRE_D, 10))
    for sy in (-1, 1):
        s = s.cut(side_hole(L / 2 + 5, -1, sy * 31, TRAY_Z + 5, THROUGH, 10))
    return s.removeSplitter()


def printable(shape, flip):
    s = shape.copy()
    if flip:
        s.rotate(V(0, 0, 0), V(1, 0, 0), 180)
    s.translate(V(0, 0, -s.BoundBox.ZMin))
    return s


body, lid, roof, shelf, mount = make_body(), make_lid(), make_roof(), make_shelf(), make_rain_mount()
placed = lid.copy()
placed.translate(V(0, 0, H))
assert body.common(placed).Volume < 1e-3, "nắp đè lên thân"

mount_print = mount.copy()
mount_print.rotate(V(L / 2, 0, 0), V(0, 1, 0), -90)  # in nằm trên tấm lưng
for name, shape, flip in (("than_vo", body, False), ("ke", shelf, False), ("nap", lid, True), ("mai", roof, False),
                          ("gia_mua", mount_print, False)):
    p = printable(shape, flip)
    bb = p.BoundBox
    assert p.isValid() and len(p.Solids) == 1, f"{name}: khối lỗi ({len(p.Solids)} mảnh)"
    assert max(bb.XLength, bb.YLength, bb.ZLength) <= BED, f"{name}: không vừa bàn in"
    p.exportStl(os.path.join(OUT, name + ".stl"))
    print(f"{name:9s} {bb.XLength:6.1f} x {bb.YLength:6.1f} x {bb.ZLength:6.1f} mm  {p.Volume / 1000:6.1f} cm3")

# ---- File mở bằng FreeCAD: 5 chi tiết in ở tư thế lắp ----
BOARD = (-68.0, -43.5, 103.0, 87.0)  # x0, y0, dài, rộng của bo 103 x 87
zb = Z_SHELF + SHELF_T + 5  # bo bắt trên trụ đồng 5 mm
board = box(BOARD[0], BOARD[1], zb, BOARD[0] + BOARD[2], BOARD[1] + BOARD[3], zb + 1.6)
power = cbox(-20, 0, POWER[0], POWER[1], WALL + RIB_H, WALL + RIB_H + POWER[2])
doc = App.newDocument("VoTramV2")
objs = []
for name, shape, dz, color, show in (
        ("ThanVo", body, 0, (0.93, 0.84, 0.45), True),
        ("Nap", lid, H, (0.55, 0.70, 0.85), True),
        ("Mai", roof, H + LID_T, (0.45, 0.68, 0.38), True),
        ("Ke", shelf, 0, (0.80, 0.80, 0.80), True),
        ("GiaTamMua", mount, 0, (0.93, 0.60, 0.30), True)):

    o = doc.addObject("Part::Feature", name)
    o.Shape = shape
    o.Placement.Base = V(0, 0, dz)
    if App.GuiUp:
        o.ViewObject.ShapeColor = color
        o.ViewObject.Visibility = show
        if name in ("Nap", "Mai"):
            o.ViewObject.Transparency = 60  # nhìn xuyên vào trong
    if not name.startswith("MoPhong"):
        objs.append(o)
doc.recompute()
if App.GuiUp:
    import FreeCADGui as Gui
    Gui.activeDocument().activeView().viewIsometric()
    Gui.SendMsgToActiveView("ViewFit")
doc.saveAs(os.path.join(OUT, "house_v2.FCStd"))
Part.export(objs, os.path.join(OUT, "house_v2.step"))
print("Da luu house_v2.FCStd va house_v2.step")
if App.GuiUp:
    from PySide import QtCore
    QtCore.QTimer.singleShot(500, Gui.getMainWindow().close)  # tạo file xong thì tự đóng FreeCAD
