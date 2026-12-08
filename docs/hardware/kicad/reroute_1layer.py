"""Di lai toan bo day (1 lop, B.Cu, goc 45 do) tren bo tri linh kien ma nguoi dung da sap xep trong KiCad.

Chay bang Python cua KiCad:
    "C:/Program Files/KiCad/10.0/bin/python.exe" docs/hardware/kicad/reroute_1layer.py <file.kicad_pcb> [--keep-power]

- Giu nguyen vi tri linh kien va duong vien board (Edge.Cuts) trong file.
- Xoa dau day cu (va day nhay W*), dung bo dinh tuyen luoi cua gen_kicad.py di lai.
- Ban cu duoc sao luu thanh <ten>_ban_tay.kicad_pcb truoc khi ghi de.
"""
import math
import random
import shutil
import sys
from pathlib import Path

import numpy as np
import pcbnew

src = Path(sys.argv[1]).resolve()
KEEP = "--keep" in sys.argv  # giu day nguoi dung da di, chi noi phan con thieu
sys.argv = [sys.argv[0], "--1layer"]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import gen_kicad as gk  # noqa: E402

board = pcbnew.LoadBoard(str(src))
bb = board.GetBoardEdgesBoundingBox()
OX, OY = pcbnew.ToMM(bb.GetX()) + 0.05, pcbnew.ToMM(bb.GetY()) + 0.05
W, H = pcbnew.ToMM(bb.GetWidth()) - 0.1, pcbnew.ToMM(bb.GetHeight()) - 0.1

# cap nhat cac hang so luoi theo kich thuoc board moi
gk.OX, gk.OY, gk.W, gk.H = OX, OY, W, H
gk.NXF, gk.NYF = int(round(W / gk.F)) + 1, int(round(H / gk.F)) + 1
gk.NXN, gk.NYN = (gk.NXF - 1) // 4 + 1, (gk.NYF - 1) // 4 + 1
gk.NN = gk.NXN * gk.NYN
gk.XF, gk.YF = np.arange(gk.NXF) * gk.F, np.arange(gk.NYF) * gk.F
gk.WIDTH = {"GND": 0.6, "+5V": 0.6, "+3V3": 0.5}


def mm(v):
    return pcbnew.FromMM(v)


def pt(x, y):
    return pcbnew.VECTOR2I(mm(OX + x), mm(OY + y))


fps = {f.GetReference(): f for f in board.GetFootprints()}
j1, j2 = fps["J1"].GetPosition(), fps["J2"].GetPosition()
j1x, j1y = pcbnew.ToMM(j1.x) - OX, pcbnew.ToMM(j1.y) - OY
j2x = pcbnew.ToMM(j2.x) - OX
gk.KEEPOUT = (j1x - 2.21, j1y - 10.94, j2x + 2.19, j1y - 1.74)

pads, obstacles, courts = [], [], []
for ref, fp in fps.items():
    if ref.startswith("W"):
        continue
    cb = fp.GetCourtyard(pcbnew.F_CrtYd).BBox()
    if cb.GetWidth() > 0:
        cx0, cy0 = pcbnew.ToMM(cb.GetX()) - OX, pcbnew.ToMM(cb.GetY()) - OY
        cw, ch = pcbnew.ToMM(cb.GetWidth()), pcbnew.ToMM(cb.GetHeight())
        courts.append(dict(kind="rect", x=cx0 + cw / 2, y=cy0 + ch / 2, hw=cw / 2 + 0.2, hh=ch / 2 + 0.2, net="__court"))
    for pad in fp.Pads():
        num, nname = pad.GetNumber(), pad.GetNetname()
        if nname.startswith("unconnected") or nname == "":
            nname = None
        c = pad.GetPosition()
        x, y = pcbnew.ToMM(c.x) - OX, pcbnew.ToMM(c.y) - OY
        key = nname or f"__nc_{ref}_{num}"
        if pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
            r = pcbnew.ToMM(pad.GetDrillSize().x) / 2 + (gk.CLR + 0.05)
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
        o.update(net=key, layers=(0, 1), ref=ref, num=num)
        obstacles.append(o)
        if nname:
            pads.append(o)

for ref, fp in fps.items():
    if not ref.startswith("J"):
        continue
    ps = [o for o in obstacles if o.get("ref") == ref]
    for a in ps:
        for b in ps:
            if a is not b and a["num"] < b["num"] and abs(math.hypot(a["x"] - b["x"], a["y"] - b["y"]) - 2.54) < 0.05:
                ux, uy = (b["x"] - a["x"]) / 2.54, (b["y"] - a["y"]) / 2.54
                obstacles.append(dict(kind="seg", x1=a["x"] + 1.2 * ux, y1=a["y"] + 1.2 * uy,
                                      x2=b["x"] - 1.2 * ux, y2=b["y"] - 1.2 * uy, r=0.35, x=(a["x"] + b["x"]) / 2, y=(a["y"] + b["y"]) / 2, hw=0.1,
                                      net="__between", layers=(0, 1)))

nets_all = sorted({p["net"] for p in pads})
multi = [n for n in nets_all if sum(p["net"] == n for p in pads) > 1]
sig = [n for n in multi if n not in gk.POWER]
order = sig + ["+3V3", "+5V", "GND"]

kept = []
if KEEP:
    # day cu: bo doan cut (dau mut khong cham pad/day cung net), roi xac dinh net da noi du
    segs = [t for t in board.GetTracks() if t.GetClass() == "PCB_TRACK"]
    def touches(t, P):
        n = t.GetNetname()
        for pad in board.GetPads():
            if pad.GetNetname() == n and pad.HitTest(P):
                return True
        for u in segs:
            if u is not t and u.GetNetname() == n and (u.HitTest(P) or u.GetStart() == P or u.GetEnd() == P):
                return True
        return False
    changed = True
    while changed:
        changed = False
        for t in list(segs):
            if not (touches(t, t.GetStart()) and touches(t, t.GetEnd())):
                segs.remove(t)
                changed = True
    open_nets = set()
    parent = {}
    def fnd(a):
        while parent.setdefault(a, a) != a:
            a = parent[a]
        return a
    def uni(a, b):
        parent[fnd(a)] = fnd(b)
    items = [(t, [t.GetStart(), t.GetEnd()]) for t in segs]
    for i, (t, ends) in enumerate(items):
        for j, (u, _) in enumerate(items):
            if j > i and u.GetNetname() == t.GetNetname() and any(u.HitTest(P) for P in ends) or                (j > i and u.GetNetname() == t.GetNetname() and any(t.HitTest(P) for P in (u.GetStart(), u.GetEnd()))):
                uni(("t", i), ("t", j))
        for pd in board.GetPads():
            if pd.GetNetname() == t.GetNetname() and any(pd.HitTest(P) for P in ends):
                uni(("t", i), ("p", pd.GetParentFootprint().GetReference(), pd.GetNumber()))
    for n in multi:
        roots = {fnd(("p", pd.GetParentFootprint().GetReference(), pd.GetNumber()))
                 for pd in board.GetPads() if pd.GetNetname() == n}
        if len(roots) > 1:
            open_nets.add(n)
    for t in segs:
        if t.GetNetname() not in open_nets:
            x1, y1 = pcbnew.ToMM(t.GetStart().x) - OX, pcbnew.ToMM(t.GetStart().y) - OY
            x2, y2 = pcbnew.ToMM(t.GetEnd().x) - OX, pcbnew.ToMM(t.GetEnd().y) - OY
            w = pcbnew.ToMM(t.GetWidth())
            kept.append(dict(kind="seg", x1=x1, y1=y1, x2=x2, y2=y2, r=w / 2, w=w, net=t.GetNetname(), layers=(1,)))
    order = [n for n in order if n in open_nets]
    print("giu day cac net:", sorted({k["net"] for k in kept}), "| di lai:", order, flush=True)

best = None
for attempt in range(4):
    r = gk.Router(obstacles, pads, courts)
    r.tracks = list(kept)
    failed = [n for n in order if not r.route(n)]
    print(f"[route] lan {attempt + 1}: loi {failed}", flush=True)
    if best is None or len(failed) < len(best[1]) or (len(failed) == len(best[1]) and len(r.jumpers) < len(best[0].jumpers)):
        best = (r, failed)
    if not failed:
        break
    order = failed + [n for n in order if n not in failed]
router, failed = best
rng = random.Random(7)
for t in range(40):
    if not failed:
        break
    f = rng.choice(failed)
    near = [n for n in router.nets_near(f, pads) if n in order]
    if not near:
        continue
    k = rng.randint(1, min(4, len(near)))
    rip = rng.sample(near[:max(k, min(8, len(near)))], k)
    snap = router.snapshot()
    for n in rip:
        router.rip(n)
    redo = rip[:]
    rng.shuffle(redo)
    ok = router.route(f) and all(router.route(n) for n in redo)
    print(f"[sua] lan {t + 1}: {f} <- go {rip}: {'OK' if ok else 'that bai'}", flush=True)
    if ok:
        failed.remove(f)
    else:
        router.restore(snap)

# ---- ghi ket qua
bak = src.with_name(src.stem + "_ban_tay.kicad_pcb")
if not bak.exists():
    shutil.copy2(src, bak)
for t in list(board.GetTracks()):
    board.Delete(t)
for ref, fp in list(fps.items()):
    if ref.startswith("W"):
        board.Delete(fp)
netmap = {n: board.FindNet(n) for n in nets_all}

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
        pad.SetSize(pcbnew.VECTOR2I(mm(gk.JP_PAD), mm(gk.JP_PAD)))
        pad.SetDrillSize(pcbnew.VECTOR2I(mm(gk.JP_DRILL), mm(gk.JP_DRILL)))
        pad.SetLayerSet(pad.PTHMask())
        pad.SetPosition(pt(x, y))
        pad.SetNet(netmap[jn])
        fp.Add(pad)
    ln = pcbnew.PCB_SHAPE(fp)
    ln.SetShape(pcbnew.SHAPE_T_SEGMENT)
    d = math.hypot(x2 - x1, y2 - y1)
    ux, uy = (x2 - x1) / d, (y2 - y1) / d
    gap = gk.JP_PAD / 2 + 0.25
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
    if o.get("jumper") or o["kind"] != "seg":
        continue
    t = pcbnew.PCB_TRACK(board)
    t.SetStart(pt(o["x1"], o["y1"]))
    t.SetEnd(pt(o["x2"], o["y2"]))
    t.SetWidth(mm(o["w"]))
    t.SetLayer(pcbnew.B_Cu)
    t.SetNet(netmap[o["net"]])
    board.Add(t)

board.Save(str(src))
print(f"Da ghi {src.name}; sao luu ban tay: {bak.name}; day nhay: {len(router.jumpers)}; net chua noi: {failed or 'khong'}")
