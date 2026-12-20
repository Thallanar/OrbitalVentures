"""Gera a estação de rastreamento nos três níveis (SM_TrackingStation_N1, _N2 e _N3) e as antenas que apontam
(SM_TrackingStation_<modelo>_Mount e _Dish), mais o globo de luz e os arcos dele (_Globe e _Orbit_*), e exporta um FBX por peça em Intermediate/Art/.

    blender -b -P Tools/Art/build_tracking.py               # só os FBX
    blender -b -P Tools/Art/build_tracking.py -- --review   # FBX e Intermediate/Art/Imagens/revisao/base/rastreio/review_tracking*.png

As antenas são peças separadas, postas nos sockets Ant_*: na revisão, o gerador as monta no lugar. Medidas em
tracking_params.py; regras em docs/Arte/ContratoDeModelagem.md, seção Estação de rastreamento.
"""

import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import antenna_props as A  # noqa: E402
import artlib  # noqa: E402
import build_hangar as B  # noqa: E402
import build_mission as M  # noqa: E402
import build_teststand as T  # noqa: E402
import car  # noqa: E402
import kestrel9_params as K  # noqa: E402
import lab_props as X  # noqa: E402
import props as R  # noqa: E402
import tracking_params as P  # noqa: E402
import truck  # noqa: E402
from build_depot import solar  # noqa: E402
from build_kestrel9 import export  # noqa: E402
from build_mission import seeded, shrub  # noqa: E402
from build_teststand import pipe, rail, span  # noqa: E402
from lab_props import solid_lathe  # noqa: E402

OUT = B.OUT
D = P.DECK_Z
TAU = 2 * math.pi
put = R.put


# --- Peças comuns -------------------------------------------------------------------------------------------------------------

def theodolite(part, seat=False):
    """Câmera de rastreio: pedestal, garfo e o tambor com as duas lunetas, apontadas para +X e 25° para cima."""
    solid_lathe(part, [(0.0, 0.0), (0.42, 0.0), (0.42, 0.06), (0.24, 0.12), (0.20, 0.80), (0.30, 0.86), (0.30, 0.98), (0.0, 0.98)], "Body", 40)
    solid_lathe(part, [(0.305, 0.88), (0.305, 0.95)], "Livery", 40)
    R.rounded(part, 0, 0, 0.26, 0.46, 0.06, 0.98, 1.08, "Body", bevel=0.02)
    for s in (-1, 1):
        R.rounded(part, 0, s * 0.40, 0.15, 0.06, 0.03, 1.08, 1.72, "Body", bevel=0.03)
        part.tube((0, s * 0.46, 1.58), (0, s * 0.50, 1.58), 0.11, "Livery", 28, caps=True)

    def optics():
        part.tube((0, -0.34, 0), (0, 0.34, 0), 0.17, "Livery2", 32, caps=True)
        for y, r, l0, l1 in ((0.17, 0.115, -0.45, 0.95), (-0.18, 0.075, -0.35, 0.75)):
            m = Matrix.Translation((0, y, 0.10)) @ Matrix.Rotation(math.radians(90), 4, "Y")
            part.transformed(m, lambda: (solid_lathe(part, [(0.0, l0), (r * 0.7, l0), (r * 0.7, l0 + 0.18), (r, l0 + 0.24), (r, l1 - 0.25), (r * 1.18, l1 - 0.22), (r * 1.18, l1), (r * 1.08, l1)], "Body", 36), solid_lathe(part, [(r * 1.08, l1), (r * 1.02, l1 - 0.12)], "Dark", 36),
                                         solid_lathe(part, [(r * 1.02, l1 - 0.12), (r * 0.94, l1 - 0.12)], "Metal", 36), solid_lathe(part, [(r * 0.94, l1 - 0.12), (r * 0.6, l1 - 0.085), (0.0, l1 - 0.07)], "Glass", 36), solid_lathe(part, [(r * 1.005, 0.10), (r * 1.005, 0.18)], "Accent", 36)))
            part.box((l0 - 0.06, y, 0.10), (0.14, r * 1.1, r * 1.1), "Dark")
        part.box((-0.2, 0.0, 0.17), (0.22, 0.10, 0.08), "Dark")
    part.transformed(Matrix.Translation((0, 0, 1.58)) @ Matrix.Rotation(math.radians(-25), 4, "Y"), optics)
    if seat:            # o assento do operador e as manivelas
        part.beam((-0.2, 0, 0.92), (-0.95, 0, 0.60), 0.07, "Body")
        R.rounded(part, -1.0, 0, 0.20, 0.22, 0.08, 0.62, 0.70, "Dark", bevel=0.03)
        part.beam((-1.18, 0, 0.66), (-1.28, 0, 1.15), 0.06, "Metal")
        R.rounded(part, -1.28, 0, 0.04, 0.20, 0.03, 0.95, 1.30, "Dark", bevel=0.02)
        for s in (-1, 1):
            part.tube((-0.30, s * 0.30, 1.12), (-0.48, s * 0.30, 1.16), 0.018, "Metal", 10, caps=True)
            part.transformed(Matrix.Translation((-0.49, s * 0.30, 1.16)) @ Matrix.Rotation(math.radians(80), 4, "Y"),
                             lambda: part.sweep([(0.12 * math.cos(TAU * k / 24), 0.12 * math.sin(TAU * k / 24), 0) for k in range(25)], [0.012] * 25, "Dark", sides=8))


def dome(part, x, y, z, r, opening=118.0):
    """Cúpula com a fenda aberta para +X, as folhas corridas para os lados e o trilho da base."""
    w = math.asin(0.27)

    def pt(theta, phi, rr):
        return (x + rr * math.cos(phi) * math.cos(theta), y + rr * math.sin(phi), z + rr * math.cos(phi) * math.sin(theta))

    def shell(t0, t1, p0, p1, rr, slot, flip=False, n=(40, 14)):
        g = [[pt(t0 + (t1 - t0) * i / n[0], p0 + (p1 - p0) * j / n[1], rr) for j in range(n[1] + 1)] for i in range(n[0] + 1)]
        part.grid([q[::-1] for q in g] if flip else g, slot)
    top = math.radians(opening)
    e = math.radians(89.5)
    for rr, slot, flip in ((r, "GlossWhite", True), (r - 0.10, "Dark", False)):
        shell(0, math.pi, -e, -w, rr, slot, flip)
        shell(0, math.pi, w, e, rr, slot, flip)
        shell(top, math.pi, -w, w, rr, slot, flip, (14, 6))
    for s in (-1, 1):           # as folhas abertas e as guias da fenda
        a, b = sorted((s * w * 1.05, s * w * 1.95))
        shell(0.03, top, a, b, r + 0.10, "Livery", True, (30, 6))
        shell(0.03, top, a, b, r + 0.06, "Livery", False, (30, 6))
        for rr, slot in ((r + 0.02, "Metal"), (r - 0.06, "Body")):
            part.sweep([pt(top * k / 30, s * w, rr) for k in range(31)], [0.06] * 31, slot, sides=8)
        for q in (0.45, 0.80, 1.15):
            part.sweep([pt(math.pi * k / 40, s * q, r + 0.008) for k in range(41)], [0.018] * 41, "Body", sides=6)
    part.sweep([pt(top, -w + 2 * w * k / 8, r) for k in range(9)], [0.07] * 9, "Metal", sides=8)
    solid_lathe(part, [(r - 0.25, z - 0.35), (r + 0.16, z - 0.35), (r + 0.16, z - 0.12), (r + 0.06, z), (r - 0.10, z)], "Body", 72, (x, y))
    solid_lathe(part, [(r + 0.165, z - 0.30), (r + 0.165, z - 0.17)], "Livery", 72, (x, y))


def observatory(part, x, y, r, h, modern):
    """Cúpula sobre um tambor, com a câmera de rastreio à vista pela fenda."""
    wall = "GlossWhite" if modern else "Concrete"
    solid_lathe(part, [(r + 0.5, D), (r + 0.5, D + 0.3), (r, D + 0.3), (r, D + h - 0.35), (r - 0.4, D + h - 0.35)], wall, 72, (x, y))
    solid_lathe(part, [(r - 0.2, D + h - 0.6), (0.0, D + h - 0.6)], "Livery2", 64, (x, y))
    if not modern:
        for k in range(18):
            a = TAU * k / 18
            part.box((x + (r + 0.05) * math.cos(a), y + (r + 0.05) * math.sin(a), D + h / 2), (0.22, 0.34, h - 0.8), wall, rotation_z=a)
    else:
        for zb in (0.35, 0.62):
            solid_lathe(part, [(r + 0.01, D + h * zb), (r + 0.01, D + h * zb + 0.5)], "Glass", 72, (x, y))
        solid_lathe(part, [(r + 0.02, D + 0.35), (r + 0.02, D + 0.42)], "LightPanel", 72, (x, y))
    # porta e a varanda da manutenção
    span(part, x + r - 0.25, x + r + 0.10, y - 0.95, y + 0.95, D + 0.3, D + 2.75, "Livery")
    span(part, x + r + 0.10, x + r + 0.13, y - 0.65, y + 0.65, D + 0.3, D + 2.5, "Livery2")
    span(part, x + r, x + r + 1.5, y - 1.4, y + 1.4, D + 2.95, D + 3.10, "Body")
    span(part, x + r - 0.05, x + r + 1.3, y - 1.2, y + 1.2, D, D + 0.15, "Concrete")
    zg = D + h - 1.0
    n = 40
    ring = [(x + (r + 0.95) * math.cos(TAU * k / n), y + (r + 0.95) * math.sin(TAU * k / n)) for k in range(n + 1)]
    solid_lathe(part, [(r - 0.05, zg - 0.10), (r + 1.0, zg - 0.10), (r + 1.0, zg), (r - 0.05, zg)], "Metal", 72, (x, y))
    for zz in (0.55, 1.05):
        part.sweep([(u, v, zg + zz) for u, v in ring], [0.025] * len(ring), "Accent", sides=6)
    for u, v in ring[:-1:2]:
        part.tube((u, v, zg), (u, v, zg + 1.05), 0.022, "Accent", 6)
    A.ladder(part, x - r - 0.14, y, D, zg, (-1, 0))
    dome(part, x, y, D + h, r)
    solid_lathe(part, [(0.9, D + h - 0.6), (0.7, D + h + 0.58), (0.0, D + h + 0.58)], "Body", 40, (x, y))
    s = r / 4.0 * 1.35
    part.transformed(Matrix.Translation((x, y, D + h + 0.55)) @ Matrix.Scale(s, 4), lambda: theodolite(part))


def icosphere(level):
    """Vértices e triângulos de uma esfera geodésica."""
    t = (1 + 5 ** 0.5) / 2
    v = [Vector(p).normalized() for p in ((-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t), (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1))]
    f = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    for _ in range(level):
        mid, out = {}, []

        def half(a, b):
            k = (min(a, b), max(a, b))
            if k not in mid:
                v.append(((v[a] + v[b]) / 2).normalized())
                mid[k] = len(v) - 1
            return mid[k]
        for a, b, c in f:
            ab, bc, ca = half(a, b), half(b, c), half(c, a)
            out += [(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)]
        f = out
    return v, f


def radome(part, level):
    """Esfera geodésica sobre uma torre de aço: protege o radar de vigilância da chuva e do sal."""
    rng = seeded("radome")
    x, y, h, r = P.RADOME
    z0, zt = D, D + h
    b, t = 3.6, 2.9
    legs = [(sx, sy) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    at = lambda c, u: Vector((x + c[0] * (b + (t - b) * u), y + c[1] * (b + (t - b) * u), z0 + 0.5 + (h - 0.9) * u))  # noqa: E731
    for c in legs:
        part.box((x + c[0] * b, y + c[1] * b, z0 + 0.25), (1.2, 1.2, 0.5), "Concrete")
        part.beam(at(c, 0), at(c, 1), 0.28, "Body")
    for k in range(3):
        u0, u1 = k / 3, (k + 1) / 3
        for c, d in zip(legs, legs[1:] + legs[:1]):
            part.beam(at(c, u1), at(d, u1), 0.18, "Body")
            part.beam(at(c, u0), at(d, u1), 0.12, "Body")
            part.beam(at(d, u0), at(c, u1), 0.12, "Body")
    solid_lathe(part, [(0.0, zt - 0.4), (r * 0.92, zt - 0.4), (r * 0.92, zt), (0.0, zt)], "Body", 64, (x, y))
    solid_lathe(part, [(r * 0.925, zt - 0.32), (r * 0.925, zt - 0.08)], "Livery", 64, (x, y))
    n = 36
    ring = [(x + r * 0.90 * math.cos(TAU * k / n), y + r * 0.90 * math.sin(TAU * k / n)) for k in range(n + 1)]
    for zz in (0.55, 1.05):
        part.sweep([(u, v, zt + zz) for u, v in ring], [0.025] * len(ring), "Accent", sides=6)
    for u, v in ring[:-1:2]:
        part.tube((u, v, zt), (u, v, zt + 1.05), 0.022, "Accent", 6)
    cz = zt + r * 0.80
    vs, fs = icosphere(2)
    c0 = Vector((x, y, cz))
    edges = set()
    for a, b_, c in fs:
        q = [c0 + vs[k] * r for k in (a, b_, c)]
        if max(p.z for p in q) < zt + 0.05:
            continue
        part.quad(q, "GlossWhite" if level == 3 else "Body", normal=sum((vs[k] for k in (a, b_, c)), Vector()), panel=rng.random())
        edges |= {tuple(sorted(e)) for e in ((a, b_), (b_, c), (c, a))}
    for a, b_ in edges:
        part.tube(c0 + vs[a] * (r + 0.004), c0 + vs[b_] * (r + 0.004), 0.035, "Livery2", 5)
    for k in sorted({i for e in edges for i in e}):
        car.put_ball(part, c0 + vs[k] * (r + 0.01), (0.07, 0.07, 0.07), "Livery2", seg=8)
    part.tube((x, y, cz + r), (x, y, cz + r + 1.0), 0.03, "Metal", 8, caps=True)
    car.put_ball(part, (x, y, cz + r + 0.25), (0.14, 0.14, 0.16), "Lamp", seg=14)
    solid_lathe(part, [(0.8, D), (0.8, zt - 0.4)], "Livery2", 32, (x, y))        # o poço dos cabos
    A.ladder(part, x + b + 0.5, y, D, zt - 0.1, (1, 0))
    R.rounded(part, x, y - b - 1.4, 1.8, 0.8, 0.06, D, D + 2.3, "Livery2", bevel=0.04)


def trench(part, pts):
    """Canaleta dos cabos, com as tampas de chapa."""
    for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
        a, b = Vector((xa, ya, 0)), Vector((xb, yb, 0))
        L = (b - a).length
        ang = math.atan2(yb - ya, xb - xa)
        m = Matrix.Translation((a.x, a.y, D)) @ Matrix.Rotation(ang, 4, "Z")

        def lid():
            span(part, 0, L, -0.62, 0.62, 0.0, 0.015, "Dark")
            n = max(1, round(L / 1.5))
            for k in range(n):
                span(part, L * k / n + 0.02, L * (k + 1) / n - 0.02, -0.52, 0.52, 0.015, 0.04, "Metal")
                for s in (-1, 1):
                    part.box((L * (k + 0.5) / n, s * 0.35, 0.042), (0.18, 0.05, 0.008), "Dark")
        part.transformed(m, lid)


# --- Nível 1 ---------------------------------------------------------------------------------------------------------------------

def dish_trailer(part):
    """Reboque de dois eixos com as sapatas baixadas, o pedestal da antena e o quadro de comando."""
    cx, cy, zt = P.TRAILER
    top = D + 1.15
    for s in (-1, 1):
        part.box((cx, cy + s * 0.62, top - 0.16), (7.6, 0.14, 0.30), "Livery")
    for k in range(8):
        part.box((cx - 3.6 + k * 1.03, cy, top - 0.14), (0.10, 1.3, 0.18), "Livery")
    for k in range(26):
        span(part, cx - 3.8 + k * 0.293, cx - 3.8 + k * 0.293 + 0.275, cy - 1.15, cy + 1.15, top, top + 0.045, "Wood")
    for s in (-1, 1):
        part.box((cx, cy + s * 1.18, top - 0.02), (7.7, 0.07, 0.16), "Livery")
        for k in range(5):
            part.box((cx - 3.1 + k * 1.55, cy + s * 1.22, top - 0.02), (0.30, 0.012, 0.06), "Accent" if k % 2 else "GlossRed")
    for x in (cx + 1.9, cx + 2.85):
        for s in (-1, 1):
            truck.wheel(part, x, cy + s * 1.02, s, False)
        part.tube((x, cy - 0.9, D + 0.5), (x, cy + 0.9, D + 0.5), 0.07, "Dark", 14)
        for s in (-1, 1):
            truck.chock(part, x + 0.44, cy + s * 1.05, 1)
    # lança e o pé da frente
    for s in (-1, 1):
        part.beam((cx - 3.8, cy + s * 0.62, top - 0.18), (cx - 5.0, cy, top - 0.30), 0.12, "Livery")
    part.tube((cx - 4.95, cy, D + 0.02), (cx - 4.95, cy, top - 0.1), 0.05, "Metal", 14)
    solid_lathe(part, [(0.17, D), (0.17, D + 0.04), (0.0, D + 0.05)], "Dark", 20, (cx - 4.95, cy))
    # sapatas: quatro braços até o chão, com o macaco e o calço de madeira
    for sx in (-1, 1):
        for sy in (-1, 1):
            a, b = Vector((cx + sx * 1.1, cy + sy * 0.7, top - 0.16)), Vector((cx + sx * 2.5, cy + sy * 3.6, top - 0.28))
            part.beam(a, b, 0.16, "Accent", height=0.20)
            part.tube((b.x, b.y, D + 0.16), (b.x, b.y, top + 0.35), 0.055, "Metal", 16, caps=True)
            part.tube((b.x, b.y, top - 0.45), (b.x, b.y, top + 0.05), 0.085, "Accent", 18, caps=True)
            solid_lathe(part, [(0.24, D + 0.10), (0.24, D + 0.14), (0.08, D + 0.20), (0.0, D + 0.20)], "Metal", 24, (b.x, b.y))
            span(part, b.x - 0.36, b.x + 0.36, b.y - 0.36, b.y + 0.36, D, D + 0.10, "Wood")
    solid_lathe(part, [(0.95, top + 0.045), (0.95, top + 0.12), (0.66, top + 0.20), (0.60, D + zt - 0.10), (0.72, D + zt - 0.04), (0.72, D + zt), (0.0, D + zt)], "Body", 48, (cx, cy))
    for k in range(8):
        a = TAU * k / 8
        part.beam((cx + 0.92 * math.cos(a), cy + 0.92 * math.sin(a), top + 0.08), (cx + 0.60 * math.cos(a), cy + 0.60 * math.sin(a), D + zt - 0.35), 0.03, "Body", height=0.06)
    for k, (hh, sl) in enumerate(((0.34, "Livery2"), (0.30, "Body"), (0.36, "Livery2"))):          # baixos, para o prato passar
        R.rounded(part, cx - 2.3 - k * 0.55, cy + 0.55, 0.24, 0.40, 0.03, top + 0.045, top + 0.045 + hh, sl, bevel=0.02)
    part.sweep([(cx - 3.2, cy - 0.6, top + 0.07)] + [(cx - 2.7 + 0.32 * math.cos(a) * (1 - a / 60), cy - 0.6 + 0.32 * math.sin(a) * (1 - a / 60), top + 0.07 + a * 0.004) for a in (k * 0.4 for k in range(60))], [0.022] * 61, "Dark", sides=7)


def cabin(part):
    """Cabine de equipamentos: um contêiner de 20 pés com a lateral aberta, os bastidores e o posto do operador."""
    rng = seeded("cabine-rastreio")
    x0, x1, y0, y1 = -11.8, -9.35, 3.5, 9.5
    z0, h = D + 0.35, 2.55
    for x in (x0 + 0.1, x1 - 0.1):
        for y in (y0 + 0.2, (y0 + y1) / 2, y1 - 0.2):
            span(part, x - 0.2, x + 0.2, y - 0.2, y + 0.2, D, z0 - 0.12, "Concrete")
    span(part, x0, x1, y0, y1, z0 - 0.12, z0 + 0.05, "Dark")
    span(part, x0 + 0.06, x1 - 0.05, y0 + 0.08, y1 - 0.08, z0 + 0.05, z0 + 0.075, "Livery2")
    span(part, x0, x1, y0, y1, z0 + h, z0 + h + 0.08, "Body")
    for k in range(21):
        part.box((x0 + 0.02, y0 + 0.2 + k * 0.28, z0 + h / 2), (0.06, 0.15, h), "Body")
    span(part, x0 + 0.04, x0 + 0.08, y0, y1, z0, z0 + h, "Body")
    for y, s in ((y0, 1), (y1, -1)):
        span(part, x0, x1, y, y + s * 0.07, z0, z0 + h, "Body")
        for k in range(8):
            part.box((x0 + 0.25 + k * 0.28, y - s * 0.01, z0 + h / 2), (0.15, 0.05, h), "Body")
        span(part, x0 + 0.1, x1 - 0.05, y - s * 0.045, y - s * 0.035, z0 + 1.55, z0 + 1.95, "Livery")
    for x in (x0, x1):
        for y in (y0, y1):
            part.box((x, y, z0 + h / 2), (0.16, 0.16, h + 0.2), "Livery")
    span(part, x0 + 0.08, x1, y0 + 0.1, y1 - 0.1, z0 + h - 0.03, z0 + h - 0.01, "Body")
    for y in (5.0, 8.0):
        span(part, -10.7, -10.5, y - 0.6, y + 0.6, z0 + h - 0.06, z0 + h - 0.03, "LightPanel")
    # a lateral erguida em toldo
    a, b = Vector((x1, 0, z0 + h)), Vector((x1 + 1.9, 0, z0 + h + 0.5))
    for d, n, sl in ((0.0, 1, "Livery"), (-0.05, -1, "Body")):
        part.quad([(a.x, y0, a.z + d), (b.x, y0, b.z + d), (b.x, y1, b.z + d), (a.x, y1, a.z + d)], sl, normal=(0, 0, n))
    part.box((b.x, (y0 + y1) / 2, b.z - 0.02), (0.07, y1 - y0, 0.12), "Livery2")
    for y in (y0 + 0.2, y1 - 0.2):
        part.tube((x1, y, z0 + 1.4), (x1 + 1.4, y, z0 + h + 0.33), 0.028, "Metal", 12)
        part.tube((x1, y, z0 + 1.4), (x1 + 0.7, y, z0 + 2.1), 0.045, "Dark", 12)
    R.sign(part, "RASTREAMENTO", b.x + 0.04, 6.5, b.z + 0.22, 0.42, "Livery", depth=0.04)
    for k in range(2):
        span(part, x1 + 0.05, x1 + 0.45 + 0.35 * (1 - k), 5.5, 7.5, D + 0.16 * k, D + 0.16 * (k + 1), "Metal")
    z = z0 + 0.075
    for k in range(4):          # bastidores de rádio, no lado da antena
        put(part, x0 + 0.42, y0 + 0.50 + k * 0.62, z, 0, lambda: rack(part, rng))
    put(part, x0 + 0.62, 7.75, z, 0, lambda: R.folding_table(part, 2.6))
    for dy, w, hh, kind, yaw in ((-0.80, 0.56, 0.34, "ascent", 14), (-0.10, 0.62, 0.38, "map", 0), (0.62, 0.56, 0.34, "text", -14)):
        put(part, x0 + 0.42, 7.75 + dy, z + 0.74, yaw, lambda: R.monitor(part, w, hh, kind, rng))
    part.box((x0 + 0.90, 7.6, z + 0.755), (0.14, 0.44, 0.02), "Dark")
    R.mug(part, x0 + 0.92, 8.15, z + 0.74, "Accent")
    X.scope(part, x0 + 0.55, 8.8, z + 0.74, rng)
    put(part, x0 + 1.55, 7.65, z, 20, lambda: R.chair(part))
    put(part, x0 + 0.11, 7.6, z + 1.35, 0, lambda: (span(part, -0.02, 0.0, -0.95, 0.95, -0.03, 1.0, "Dark"), R.screen(part, R.flat(0.004), -0.92, 0.92, 0.0, 0.97, "map", rng)))
    # ar-condicionado, o relógio de vento e as antenas pequenas do teto
    span(part, -11.1, -10.1, y1, y1 + 0.5, z0 + 1.4, z0 + 2.2, "Livery2")
    part.transformed(truck.along_y(-10.6, y1 + 0.5, z0 + 1.8, 1), lambda: part.lathe([(0.32, 0.0), (0.32, 0.02), (0.0, 0.03)], "Dark", 28))
    part.tube((-11.4, 4.0, z0 + h), (-11.4, 4.0, z0 + h + 1.9), 0.03, "Metal", 12, caps=True)
    M.yagi(part, M.aimed(-11.4, 4.0, z0 + h + 1.8, 0, 12), 1.5, 8)
    for k in range(2):
        part.tube((-11.5 + k * 0.6, 9.2, z0 + h), (-11.5 + k * 0.6, 9.2, z0 + h + 1.5 + k * 0.5), 0.012, "Metal", 8)


def rack(part, rng):
    """Bastidor de 19 polegadas, com os módulos, as luzes e os cabos."""
    h = 1.95
    for s in (-1, 1):
        span(part, -0.30, 0.28, s * 0.29 - 0.012, s * 0.29 + 0.012, 0.0, h, "Dark")
    span(part, -0.30, -0.28, -0.29, 0.29, 0.0, h, "Dark")
    span(part, -0.30, 0.28, -0.30, 0.30, h, h + 0.03, "Dark")
    z = 0.10
    while z < h - 0.12:
        u = rng.choice((0.09, 0.13, 0.18, 0.27))
        u = min(u, h - 0.04 - z)
        sl = rng.choice(("Livery2", "Body", "Dark", "Livery2"))
        span(part, -0.25, 0.25, -0.265, 0.265, z, z + u - 0.012, sl)
        for s in (-1, 1):
            part.box((0.262, s * 0.24, z + u / 2), (0.022, 0.012, u * 0.6), "Metal")
        kind = rng.random()
        if kind < 0.35:
            for k in range(8):
                part.box((0.252, -0.18 + k * 0.035, z + u * 0.5), (0.006, 0.014, 0.014), rng.choice(("ScreenLine", "ScreenLine", "ScreenWarm", "Dark")))
        elif kind < 0.65:
            span(part, 0.250, 0.253, -0.18, 0.04, z + u * 0.2, z + u * 0.75, "Screen")
            span(part, 0.253, 0.255, -0.16, rng.uniform(-0.08, 0.02), z + u * 0.42, z + u * 0.52, "ScreenLine")
            for k in range(2):
                part.tube((0.25, 0.10 + k * 0.07, z + u * 0.5), (0.275, 0.10 + k * 0.07, z + u * 0.5), 0.020, "Metal", 14, caps=True)
        else:
            for k in range(9):
                part.box((0.252, -0.2 + k * 0.05, z + u * 0.5), (0.006, 0.03, u * 0.55), "Dark" if sl != "Dark" else "Livery2")
        z += u


def tape_cabinet(part, rng):
    """Gravador de fita dos anos da corrida espacial: dois carretéis atrás de um vidro e a fita em laço."""
    R.rounded(part, 0, 0, 0.36, 0.40, 0.03, 0.06, 1.95, "Body", bevel=0.02)
    span(part, -0.34, 0.34, -0.38, 0.38, 0.0, 0.06, "Dark")
    span(part, 0.355, 0.366, -0.34, 0.34, 0.72, 1.86, "Dark")
    for k, z in enumerate((1.56, 1.16)):
        y = (-1) ** k * 0.05
        part.transformed(truck.along_x(0.366, y, z), lambda: (solid_lathe(part, [(0.0, 0.0), (0.165, 0.0), (0.165, 0.010), (0.0, 0.010)], "Metal", 36), solid_lathe(part, [(0.0, 0.010), (0.092, 0.010), (0.092, 0.014), (0.0, 0.014)], "Oak", 32),
                         [part.box((0.118 * math.cos(q), 0.118 * math.sin(q), 0.011), (0.050, 0.075, 0.004), "Dark", rotation_z=q) for q in (TAU * n / 3 + k for n in range(3))],
                         solid_lathe(part, [(0.0, 0.016), (0.045, 0.016), (0.045, 0.030), (0.0, 0.030)], "Livery", 24)))
    part.sweep([(0.376, 0.20, 1.54), (0.376, 0.27, 1.36), (0.376, 0.24, 0.98), (0.376, 0.0, 0.80), (0.376, -0.22, 0.95), (0.376, -0.20, 1.14)], [0.006] * 6, "Dark", sides=5)
    span(part, 0.36, 0.368, -0.34, 0.34, 0.50, 0.66, "Livery")
    for k in range(7):
        part.box((0.372, -0.27 + k * 0.09, 0.58), (0.012, 0.045, 0.05), rng.choice(("ScreenWarm", "Body", "Body", "ScreenLine", "Accent")))


def awning(part, rng):
    """Vela de lona esticada entre postes de alturas diferentes, com a mesa de mapas embaixo."""
    x0, x1, y0, y1 = P.solid("Toldo")
    h = ((x0, y0, 3.3), (x1, y0, 2.4), (x1, y1, 3.3), (x0, y1, 2.4))
    n = 16

    def pt(u, v):
        uu = u + (0.5 - u) * 0.16 * math.sin(math.pi * v)
        vv = v + (0.5 - v) * 0.16 * math.sin(math.pi * u)
        z = h[0][2] * (1 - u) * (1 - v) + h[1][2] * u * (1 - v) + h[2][2] * u * v + h[3][2] * (1 - u) * v
        return (x0 + (x1 - x0) * uu, y0 + (y1 - y0) * vv, D + z - 0.06)
    g = [[pt(i / n, j / n) for j in range(n + 1)] for i in range(n + 1)]
    part.grid(g, "Body")
    part.grid([[(a, b, c + 0.012) for a, b, c in q[::-1]] for q in g], "Livery")
    for i, j in ((0, 0), (n, 0), (n, n), (0, n)):
        edge = {(0, 0): [(k, 0) for k in range(n + 1)], (n, 0): [(n, k) for k in range(n + 1)], (n, n): [(n - k, n) for k in range(n + 1)], (0, n): [(0, n - k) for k in range(n + 1)]}[(i, j)]
        part.sweep([g[a][b] for a, b in edge], [0.018] * (n + 1), "Body", sides=6)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    for x, y, z in h:
        ox, oy = (0.25 if x > cx else -0.25), (0.25 if y > cy else -0.25)
        part.tube((x + ox, y + oy, D), (x, y, D + z), 0.045, "Metal", 14, caps=True)
        part.tube((x, y, D + z - 0.05), (x + ox * 5, y + oy * 5, D + 0.05), 0.010, "Dark", 6)
        span(part, x + ox * 5 - 0.15, x + ox * 5 + 0.15, y + oy * 5 - 0.15, y + oy * 5 + 0.15, D, D + 0.14, "Concrete")
        solid_lathe(part, [(0.14, D), (0.14, D + 0.03), (0.0, D + 0.03)], "Metal", 18, (x + ox, y + oy))
    put(part, cx - 0.4, cy, D, 0, lambda: R.folding_table(part, 2.4, 1.0))
    span(part, cx - 0.82, cx + 0.02, cy - 0.95, cy + 0.65, D + 0.742, D + 0.746, "Body")           # o mapa da trajetória
    f = lambda u, v, off=0.0: Vector((cx - 0.40 - v, cy - 0.15 - u, D + 0.748 + off))  # noqa: E731
    for r in (0.12, 0.22, 0.32):
        R.line(part, f, [(-0.45 + r * math.cos(a), r * math.sin(a)) for a in (TAU * k / 24 for k in range(25))], 0.008, "Livery", 0.0)
    R.line(part, f, [(-0.45 + t * 1.1, 0.26 * t * t) for t in (k / 12 for k in range(13))], 0.014, "Accent", 0.001)
    R.mug(part, cx - 0.1, cy + 0.95, D + 0.74, "Body")
    for x, y, yaw in ((cx + 0.75, cy - 0.5, 10), (cx + 0.8, cy + 0.6, -20), (cx - 1.5, cy + 0.2, 175)):
        put(part, x, y, D, yaw, lambda: R.folding_chair(part))
    R.rounded(part, cx - 1.5, cy - 1.5, 0.22, 0.36, 0.05, D, D + 0.36, "Accent", bevel=0.02)
    R.rounded(part, cx - 1.5, cy - 1.5, 0.235, 0.375, 0.05, D + 0.36, D + 0.44, "Body", bevel=0.03)


def field_station(part):
    rng = seeded("estacao-de-campo")
    dish_trailer(part)
    cabin(part)
    awning(part, rng)
    # a luneta, num tablado
    x0, x1, y0, y1 = P.solid("Luneta")
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    for k in range(17):
        span(part, cx - 1.9 + k * 0.224, cx - 1.9 + k * 0.224 + 0.205, cy - 1.9, cy + 1.9, D + 0.16, D + 0.20, "Wood")
    for y in (-1.7, 0.0, 1.7):
        span(part, cx - 1.9, cx + 1.9, cy + y - 0.06, cy + y + 0.06, D, D + 0.16, "Wood")
    put(part, cx, cy, D + 0.20, 0, lambda: theodolite(part, seat=True))
    put(part, cx - 1.2, cy + 1.2, D + 0.20, 25, lambda: (R.rounded(part, 0, 0, 0.28, 0.42, 0.04, 0.0, 0.34, "Dark", bevel=0.02), part.box((0, 0, 0.36), (0.10, 0.22, 0.03), "Metal")))
    put(part, 5.6, 11.0, D, 0, lambda: car.van(part))
    # gerador
    gx, gy = -13.0, -13.75
    R.rounded(part, gx, gy, 1.3, 0.62, 0.08, D + 0.18, D + 1.65, "Accent", bevel=0.05)
    span(part, gx - 1.35, gx + 1.35, gy - 0.58, gy + 0.58, D + 0.04, D + 0.18, "Dark")
    for k in range(9):
        part.box((gx - 0.5, gy + 0.625, D + 0.5 + k * 0.10), (0.9, 0.02, 0.05), "Dark")
    span(part, gx + 0.35, gx + 1.05, gy + 0.62, gy + 0.632, D + 0.6, D + 1.45, "Livery2")
    part.tube((gx - 0.9, gy, D + 1.6), (gx - 0.9, gy, D + 2.15), 0.06, "Metal", 14)
    for k in range(3):
        R.rounded(part, gx + 1.75, gy - 0.4 + k * 0.4, 0.10, 0.16, 0.03, D, D + 0.42, "Livery", bevel=0.03)
    # cabos pelo chão e os cones em volta do giro da antena
    tx, ty, _ = P.TRAILER
    for pts in ([(tx - 3.0, ty + 0.9, D + 1.1), (tx - 3.4, ty + 2.4, D + 0.04), (-9.6, -1.0, D + 0.04), (-10.3, 2.2, D + 0.04), (-10.4, 3.45, D + 0.6)],
                [(tx - 3.4, ty + 0.9, D + 1.1), (tx - 3.9, ty + 2.2, D + 0.04), (-10.4, -1.2, D + 0.04), (-10.9, 2.2, D + 0.04), (-10.9, 3.45, D + 0.6)],
                [(gx + 0.7, gy + 0.65, D + 0.7), (gx + 0.7, gy + 1.6, D + 0.04), (-14.2, -4.0, D + 0.04), (-13.2, 3.0, D + 0.04), (-12.4, 5.0, D + 0.04), (-11.85, 5.2, D + 0.6)],
                [(cx - 0.5, cy + 0.4, D + 0.5), (cx - 2.4, cy + 1.6, D + 0.04), (1.0, -2.0, D + 0.04), (-5.0, 1.6, D + 0.04), (-8.6, 3.6, D + 0.04), (-9.3, 4.4, D + 0.4)]):
        truck.hose(part, pts, r=0.026)
    for k in range(7):
        a = math.radians(-70 + k * 28)
        truck.cone(part, tx + 5.0 * math.cos(a), ty + 4.8 * math.sin(a))
    x, y, top = P.MASTS[1][0]
    M.lattice_mast(part, x, y, top, w=0.30, guys=False)
    put(part, 14.0, 6.0, D, 0, lambda: R.flag(part, 8.0, "Livery"))


# --- Nível 2, e a reforma do 3 ---------------------------------------------------------------------------------------------------

def main_building(part, level):
    """O prédio de concreto: a sala de rastreio à vista, de dois andares, entre as alas de escritórios."""
    rng = seeded("predio-rastreio")
    modern = level == 3
    x0, x1, y0, y1 = P.solid("Predio")
    fl, h = D + 0.15, D + P.BUILDING_H
    wall = "Body" if modern else "Concrete"
    ra, rb = -11.0, 3.0                         # a sala, em y
    xb = -12.5                                  # o fundo da sala
    span(part, x0, x1 + 1.0, y0, y1, D, fl, "Concrete")
    for ya, yb in ((y0, ra), (rb, y1)):         # as alas, maciças atrás das janelas
        span(part, x0, x1 - 1.0, ya, yb, fl, h, wall)
        n = round((yb - ya) / 1.2)
        for lv in range(2):
            za = fl + 0.9 + lv * 4.9
            span(part, x1 - 1.02, x1 - 0.96, ya + 0.3, yb - 0.3, za, za + 3.0, "Glass")
            span(part, x1 - 1.0, x1 - 0.05, ya, yb, za + 3.3, za + 4.0 if lv == 0 else h, wall)
            span(part, x1 - 1.0, x1 - 0.05, ya, yb, za - 0.75, za - 0.1, wall)
        for k in range(n + 1):                  # lâminas de concreto; no nível 3, finas e alternadas
            y = ya + 0.18 + (yb - ya - 0.36) * k / n
            if modern:
                part.box((x1 + 0.10, y, (fl + h) / 2), (0.55, 0.07, h - fl), "Oak" if k % 3 == 1 else "Body")
            else:
                part.beam((x1 - 0.35, y, fl), (x1 + 0.12, y, h), 0.26, "Concrete", height=0.75, up=(1, 0, 0))
    span(part, x0, xb - 0.1, ra, rb, fl, h, wall)
    for y, s in ((ra, 1), (rb, -1)):
        span(part, xb, x1 - 0.2, y, y + s * 0.4, fl, h, wall)
        span(part, xb, x1 - 0.6, y + s * 0.4, y + s * 0.46, fl, h - 0.4, "Livery2" if not modern else "Body")
    span(part, xb - 0.1, xb, ra + 0.4, rb - 0.4, fl, h - 0.4, "Dark" if not modern else "Livery2")
    span(part, xb, x1 - 0.4, ra + 0.4, rb - 0.4, fl, fl + 0.05, "Livery2")
    span(part, xb, x1, ra + 0.4, rb - 0.4, h - 0.4, h, "Body")
    for i in range(4):
        for j in range(5):
            span(part, -11.0 + i * 2.7, -9.3 + i * 2.7, ra + 1.4 + j * 2.5, ra + 1.75 + j * 2.5, h - 0.46, h - 0.40, "LightPanel")
    yc = (ra + rb) / 2
    # o painel de trajetória no fundo, entre dois menores
    for a, b, kind in ((-6.2, -3.5, "orbit"), (-3.2, 3.2, "map"), (3.5, 6.2, "ascent")):
        span(part, xb, xb + 0.18, yc - b - 0.1, yc - a + 0.1, fl + 2.7, fl + 6.3, "Dark")
        part.transformed(Matrix.Translation((xb + 0.19, yc, fl + 2.8)), lambda: R.screen(part, R.flat(), a, b, 0.0, 3.4, kind, rng, w=0.045))
    # os gravadores de fita, no nível 2; no 3, bastidores
    for k in range(11 if not modern else 14):
        if modern:
            put(part, xb + 0.75, yc - 4.6 + k * 0.70, fl + 0.05, 0, lambda: rack(part, rng))
        else:
            put(part, xb + 0.75, yc - 4.6 + k * 0.92, fl + 0.05, 0, lambda: tape_cabinet(part, rng))
    for row, x in enumerate((-8.0, -4.6)):
        z = fl + 0.05 + 0.45 * row
        if row:
            span(part, x - 1.2, x1 - 0.7, ra + 0.5, rb - 0.5, fl + 0.05, z, "Livery2")
            part.box((x - 1.19, yc, z + 0.004), (0.06, rb - ra - 1.1, 0.012), "Accent" if not modern else "LightPanel")
        for k in range(6):
            put(part, x, yc - 4.9 + k * 1.96, z, 0, lambda: R.console(part, rng, modern=modern, w=1.86))
    # a janela
    for k in range(11):
        y = ra + 0.4 + (rb - ra - 0.8) * k / 10
        part.box((x1 - 0.2, y, (fl + h - 1.0) / 2), (0.14, 0.07 if modern else 0.12, h - 1.0 - fl), "Metal")
    for z in (fl + 0.06, fl + 3.4, fl + 6.6):
        part.box((x1 - 0.2, yc, z), (0.16, rb - ra - 0.8, 0.09), "Metal")
    span(part, x1 - 0.6, x1 + 0.15, ra, rb, h - 1.0, h, wall)
    for y in (ra, rb):
        span(part, x1 - 0.8, x1 + 0.35, y - 0.35, y + 0.35, fl, h + 0.3, "Livery")
    # cobertura
    span(part, x0 - 0.3, x1 + 0.6, y0 - 0.3, y1 + 0.3, h, h + 0.4, wall)
    span(part, x1 + 0.58, x1 + 0.66, y0 - 0.3, y1 + 0.3, h + 0.04, h + 0.36, "Livery")
    for y in (y0 - 0.3, y1 + 0.1):
        span(part, x0 - 0.3, x1 + 0.6, y, y + 0.2, h + 0.4, h + 1.0, wall)
    span(part, x0 - 0.3, x0 - 0.1, y0, y1, h + 0.4, h + 1.0, wall)
    R.sign(part, "RASTREAMENTO", x1 + 0.4, yc, h + 1.15, 1.45, "Livery", depth=0.2)
    for k in range(7):
        part.beam((x1 + 0.35, yc - 5.4 + k * 1.8, h + 0.4), (x1 + 0.35, yc - 5.4 + k * 1.8, h + 0.7), 0.05, "Metal")
    # entrada
    ye = 8.0
    span(part, x1 - 0.2, x1 + 0.3, ye - 1.9, ye + 1.9, fl, fl + 3.2, "Livery")
    for s in (-1, 1):
        span(part, x1 + 0.30, x1 + 0.36, ye + s * 0.75 - 0.68, ye + s * 0.75 + 0.68, fl + 0.05, fl + 2.6, "Glass")
        part.tube((x1 + 0.42, ye + s * 0.14, fl + 0.8), (x1 + 0.42, ye + s * 0.14, fl + 1.6), 0.02, "Metal", 10, caps=True)
        part.tube((x1 + 3.2, ye + s * 2.1, D), (x1 + 3.2, ye + s * 2.1, fl + 3.3), 0.09, "Body", 18)
    span(part, x1, x1 + 3.6, ye - 2.5, ye + 2.5, fl + 3.3, fl + 3.55, "Body")
    span(part, x1 + 3.6, x1 + 3.67, ye - 2.5, ye + 2.5, fl + 3.26, fl + 3.6, "Livery")
    span(part, x1 + 0.8, x1 + 2.8, ye - 0.15, ye + 0.15, fl + 3.27, fl + 3.30, "LightPanel")
    for s in (-1, 1):
        R.rounded(part, x1 + 2.0, ye + s * 3.2, 0.45, 0.45, 0.06, D, D + 0.6, "Concrete", bevel=0.04)
        shrub(part, x1 + 2.0, ye + s * 3.2, D + 0.55, 0.6, rng, 380)
    # fundos e laterais: janelas em fita, porta de serviço e a central de ar
    for lv in range(2):
        z = fl + 1.2 + lv * 4.9
        span(part, x0 - 0.04, x0 + 0.1, y0 + 2.0, y1 - 2.0, z, z + 1.7, "Glass")
        for k in range(14):
            part.box((x0 - 0.05, y0 + 2.0 + k * (y1 - y0 - 4.0) / 13, z + 0.85), (0.12, 0.10, 1.8), "Metal")
        span(part, x0 - 0.5, x0, y0 + 1.8, y1 - 1.8, z + 1.75, z + 1.87, wall)
        span(part, x0 + 3.0, x1 - 4.0, y0 - 0.04, y0 + 0.1, z, z + 1.7, "Glass")
        for k in range(10):
            part.box((x0 + 3.0 + k * (x1 - x0 - 7.0) / 9, y0 - 0.05, z + 0.85), (0.10, 0.12, 1.8), "Metal")
    if modern:
        solar(part, x0 + 1.0, x1 - 5.5, y0 + 1.2, y1 - 1.2, h + 0.75, 7, 14, tilt=0.6)
    else:
        for k in range(3):
            R.rounded(part, -18.0 + k * 4.0, -13.5, 1.4, 1.6, 0.12, h + 0.4, h + 2.2, "Metal", bevel=0.08)
            solid_lathe(part, [(0.95, h + 2.2), (0.95, h + 2.4), (0.86, h + 2.4), (0.86, h + 2.26), (0.0, h + 2.26)], "Dark", 32, (-18.0 + k * 4.0, -13.5))
            for j in range(5):
                m = Matrix.Translation((-18.0 + k * 4.0, -13.5, h + 2.32)) @ Matrix.Rotation(TAU * j / 5 + k, 4, "Z") @ Matrix.Translation((0.45, 0, 0)) @ Matrix.Rotation(0.4, 4, "X")
                part.box_matrix(m @ Matrix.Diagonal((0.75, 0.22, 0.02, 1.0)), "Metal")
        pipe(part, [(-18.0, -11.8, h + 1.2), (-18.0, -7.0, h + 1.2), (-9.0, -7.0, h + 1.2), (-9.0, -7.0, h + 0.4)], 0.35, "Metal")
        for k in range(4):              # antenas pequenas do telhado
            x, y = -17.0 + k * 3.6, 5.5
            part.tube((x, y, h + 0.4), (x, y, h + 2.0 + 0.5 * (k % 2)), 0.05, "Metal", 12, caps=True)
            if k % 2:
                M.dish(part, M.aimed(x, y, h + 2.5, 20, 40), 0.9)
            else:
                M.yagi(part, M.aimed(x, y, h + 2.0, -15, 20), 2.0, 9)


def radar_tower(part, level):
    """A torre do radar: um fuste de concreto com frisos, a sala no alto e o piso com guarda-corpo."""
    modern = level == 3
    x, y, zr = P.RADAR_TOWER
    deck = D + zr - 2.0
    wall = "GlossWhite" if modern else "Concrete"
    solid_lathe(part, [(5.6, D), (5.6, D + 0.4), (4.4, D + 0.4), (4.1, deck - 4.6), (5.4, deck - 3.6), (5.4, deck - 3.3)], wall, 72, (x, y))
    if modern:
        for k in range(9):              # anéis de luz e brises em espiral
            a = TAU * k / 9
            pts = [(x + 4.5 * math.cos(a + 0.10 * j), y + 4.5 * math.sin(a + 0.10 * j), D + 0.5 + (deck - 5.4 - D) * j / 12) for j in range(13)]
            part.sweep(pts, [0.09] * 13, "Livery" if k % 3 == 0 else "Body", sides=8)
        solid_lathe(part, [(4.45, D + 0.45), (4.45, D + 0.55)], "LightPanel", 72, (x, y))
    else:
        for k in range(16):
            a = TAU * (k + 0.5) / 16
            part.beam((x + 4.42 * math.cos(a), y + 4.42 * math.sin(a), D + 0.4), (x + 4.12 * math.cos(a), y + 4.12 * math.sin(a), deck - 4.7), 0.45, "Concrete", height=0.40, up=(math.cos(a), math.sin(a), 0))
        for k in range(5):
            z = D + 2.5 + k * 1.75
            a = 0.0
            part.box((x + 4.36 * math.cos(a), y, z), (0.18, 0.55, 1.1), "Glass")
    solid_lathe(part, [(5.30, deck - 3.3), (5.30, deck - 0.9)], "Glass", 72, (x, y))         # a sala envidraçada
    for k in range(24):
        a = TAU * k / 24
        part.box((x + 5.33 * math.cos(a), y + 5.33 * math.sin(a), deck - 2.1), (0.12, 0.09, 2.4), "Metal", rotation_z=a)
    solid_lathe(part, [(5.2, deck - 0.9), (6.1, deck - 0.7), (6.1, deck), (0.0, deck)], wall, 72, (x, y))
    solid_lathe(part, [(6.11, deck - 0.55), (6.11, deck - 0.15)], "Livery", 72, (x, y))
    n = 40
    ring = [(x + 5.9 * math.cos(TAU * k / n), y + 5.9 * math.sin(TAU * k / n)) for k in range(n + 1)]
    for zz in (0.5, 0.95):
        part.sweep([(u, v, deck + zz) for u, v in ring], [0.025] * len(ring), "Accent", sides=6)
    for u, v in ring[:-1:2]:
        part.tube((u, v, deck), (u, v, deck + 0.95), 0.022, "Accent", 6)
    solid_lathe(part, [(1.9, deck), (1.9, deck + 0.25), (1.5, deck + 0.5), (1.5, D + zr)], "Body", 56, (x, y))
    for k in range(4):
        a = TAU * k / 4 + 0.4
        part.box((x + 3.6 * math.cos(a), y + 3.6 * math.sin(a), deck + 0.35), (0.7, 1.0, 0.7), "Livery2", rotation_z=a)
    # a ligação com o prédio
    span(part, x - 1.5, x + 1.5, 11.5, y - 3.9, D + 5.2, D + 8.0, "Glass" if modern else "Concrete")
    for k in range(4):
        part.box((x, 12.1 + k * 1.4, D + 6.6), (3.1, 0.10, 2.9), "Body" if modern else "Livery2")
    span(part, x + 4.3, x + 4.7, y - 0.8, y + 0.8, D + 0.15, D + 2.5, "Livery")


def big_pedestal(part, level):
    """O pedestal da antena de 18 m: um tronco de concreto com a sala dos amplificadores embaixo."""
    x, y, h = P.PEDESTAL18
    top = D + h
    wall = "GlossWhite" if level == 3 else "Concrete"
    solid_lathe(part, [(6.0, D), (6.0, D + 0.35), (4.4, D + 0.35), (3.1, top - 1.6), (3.1, top - 0.25), (2.75, top - 0.2), (2.75, top), (0.0, top)], wall, 64, (x, y))
    solid_lathe(part, [(3.11, top - 1.2), (3.11, top - 0.6)], "Livery", 64, (x, y))
    for k in range(12):
        a = TAU * k / 12
        part.beam((x + 5.2 * math.cos(a), y + 5.2 * math.sin(a), D + 0.35), (x + 3.1 * math.cos(a), y + 3.1 * math.sin(a), top - 1.7), 0.35, wall, height=0.45)
    a = math.atan2(-y - 8.0, -x - 10.0)
    put(part, x, y, 0, math.degrees(a), lambda: (span(part, 3.2, 4.75, -0.8, 0.8, D + 0.35, D + 2.9, "Livery"), span(part, 4.75, 4.79, -0.5, 0.5, D + 0.4, D + 2.5, "Livery2")))
    A.ladder(part, x - 3.25, y, D + 0.35, top - 1.3, (-1, 0))
    for k in range(2):
        R.rounded(part, x + 7.0 + 0.0, y - 1.5 + k * 2.4, 0.6, 0.9, 0.05, D, D + 1.7, "Livery2", bevel=0.03)
        yy = y - 1.5 + k * 2.4
        for j in range(7):
            part.box((x + 7.61, yy, D + 0.35 + j * 0.09), (0.02, 1.3, 0.035), "Dark")
        part.box((x + 7.61, yy, D + 1.30), (0.02, 0.36, 0.26), "Accent")
        part.box((x + 7.62, yy + 0.7, D + 1.0), (0.04, 0.04, 0.24), "Dark")


def power_yard(part):
    """Geradores, o tanque de diesel e o transformador: a estação não pode apagar no meio do voo."""
    x0, x1, y0, y1 = P.solid("Energia")
    for k in range(2):
        cx, cy = x0 + 4.8, y0 + 3.0 + k * 4.2
        span(part, cx - 3.3, cx + 3.3, cy - 1.4, cy + 1.4, D, D + 0.2, "Concrete")
        R.rounded(part, cx, cy, 3.0, 1.15, 0.08, D + 0.2, D + 2.9, "Livery", bevel=0.05)
        for s in (-1, 1):
            for j in range(14):
                part.box((cx - 1.2, cy + s * 1.16, D + 0.7 + j * 0.14), (2.4, 0.03, 0.07), "Dark")
            span(part, cx + 0.6, cx + 2.4, cy + s * 1.155 - 0.01, cy + s * 1.155 + 0.01, D + 0.5, D + 2.5, "Livery2")
        part.tube((cx - 2.2, cy, D + 2.9), (cx - 2.2, cy, D + 4.6), 0.16, "Metal", 20)
        part.tube((cx - 2.2, cy, D + 3.2), (cx - 2.2, cy, D + 4.2), 0.26, "Metal", 24, caps=True)
        part.transformed(truck.along_x(cx + 3.0, cy, D + 1.6), lambda: solid_lathe(part, [(0.85, 0.0), (0.85, 0.10), (0.78, 0.10), (0.78, 0.04), (0.0, 0.04)], "Dark", 40))
    tx, ty = x0 + 11.2, y0 + 4.2
    span(part, tx - 1.5, tx + 1.5, ty - 2.6, ty + 2.6, D, D + 0.5, "Concrete")
    part.transformed(truck.along_y(tx, ty - 2.0, D + 1.65, 1), lambda: solid_lathe(part, [(0.0, -0.22), (0.6, -0.16), (0.95, 0.0), (0.95, 4.0), (0.6, 4.16), (0.0, 4.22)], "Body", 44))
    for q in (-1.3, 1.3):
        span(part, tx - 0.8, tx + 0.8, ty + q - 0.15, ty + q + 0.15, D + 0.5, D + 1.1, "Concrete")
        part.transformed(truck.along_y(tx, ty + q - 0.10, D + 1.65, 1), lambda: solid_lathe(part, [(0.96, 0.0), (0.98, 0.0), (0.98, 0.2), (0.96, 0.2)], "Livery", 44))
    cx, cy = x0 + 10.8, y0 + 11.2
    R.rounded(part, cx, cy, 1.1, 0.8, 0.06, D + 0.2, D + 2.0, "Livery2", bevel=0.04)
    for s in (-1, 1):
        for k in range(12):
            part.box((cx - 0.9 + k * 0.165, cy + s * 0.98, D + 1.1), (0.03, 0.34, 1.3), "Livery2")
    a = (x0, y0), (x1, y0), (x1, y1), (x0, y1)
    fence(part, a, gap=1)


def fence(part, corners, gap=None):
    """Cerca de tela, com mourões e três fios no alto; o lado `gap` tem um portão."""
    for i, (p, q) in enumerate(zip(corners, corners[1:] + corners[:1])):
        p, q = Vector((*p, D)), Vector((*q, D))
        L = (q - p).length
        n = round(L / 2.5)
        for k in range(n + 1):
            e = p.lerp(q, k / n)
            part.tube(e, e + Vector((0, 0, 2.2)), 0.035, "Metal", 8, caps=True)
        for k in range(n):
            if gap == i and k == n // 2:
                continue
            a, b = p.lerp(q, k / n), p.lerp(q, (k + 1) / n)
            for z in (0.08, 1.0, 1.95, 2.08, 2.18):
                part.beam(a + Vector((0, 0, z)), b + Vector((0, 0, z)), 0.020, "Metal")
            m = 22
            for j in range(m):          # a malha, em diagonais
                for s in (-1, 1):
                    u = j / m
                    v = u + s * 1.9 / 2.5
                    v0, v1 = max(0.0, min(1.0, u)), max(0.0, min(1.0, v))
                    if abs(v1 - v0) > 0.02:
                        part.tube(a.lerp(b, v0) + Vector((0, 0, 0.06)), a.lerp(b, v1) + Vector((0, 0, 0.06 + 1.89 * abs(v1 - v0) * 2.5 / 1.9)), 0.005, "Metal", 3)


def monument_garden(part):
    """O jardim com a primeira antena, aposentada sobre um pedestal."""
    rng = seeded("monumento-rastreio")
    x0, x1, y0, y1 = P.solid("Monumento")
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    hole = lambda x, y: abs(y - cy) < 1.5 or math.hypot(x - cx, y - cy) < 6.4  # noqa: E731
    R.lawn(part, x0, x1, y0, y1, D, rng, density=22.0, hole=hole)
    for a0 in (0.0, math.pi):
        arc = dict(theta0=a0 + 0.25, theta1=a0 + math.pi - 0.25, offset=(cx, cy))
        for p, q in (((6.9, D), (6.9, D + 0.15)), ((6.9, D + 0.15), (6.2, D + 0.15)), ((6.2, D + 0.15), (6.2, D))):
            part.lathe([p, q], "Concrete", 96, **arc)
    solid_lathe(part, [(2.6, D), (2.6, D + 0.35), (2.0, D + 0.35), (2.0, D + 0.7), (1.4, D + 0.7), (0.95, D + 2.2), (0.85, D + 2.4), (0.0, D + 2.4)], "Concrete", 64, (cx, cy))
    part.lathe([(2.01, D + 0.45), (2.01, D + 0.55)], "LightPanel", 64, offset=(cx, cy))
    a = P.ANTENNAS["Antenna7"]
    m = Matrix.Translation((cx, cy, D + 2.4)) @ Matrix.Rotation(math.radians(25), 4, "Z")
    part.transformed(m, lambda: A.build_mount(part, a))
    part.transformed(m @ Matrix.Translation((0, 0, a.axis)) @ Matrix.Rotation(math.radians(-52), 4, "Y"), lambda: A.build_dish(part, a))
    R.rounded(part, cx + 4.2, cy, 0.25, 1.3, 0.05, D, D + 0.9, "Concrete", bevel=0.04)
    part.quad([(cx + 4.46, cy + 1.15, D + 0.15), (cx + 4.46, cy - 1.15, D + 0.15), (cx + 4.46, cy - 1.15, D + 0.80), (cx + 4.46, cy + 1.15, D + 0.80)], "Livery", normal=(1, 0, 0))
    R.sign(part, "A PRIMEIRA ANTENA", cx + 4.47, cy, D + 0.48, 0.20, "Body", depth=0.02)
    for dx, dy in ((-11, -9), (-11, 9), (11, -9), (11, 9), (-4.5, -10.5), (4.5, 10.5), (4.5, -10.5), (-4.5, 10.5)):
        put(part, cx + dx, cy + dy, D, rng.uniform(0, 360), lambda: R.tree(part, rng, rng.uniform(5.0, 7.0), rng.uniform(2.0, 2.7)))
    for k in range(6):
        b = math.radians(60 * k + 30)
        put(part, cx + 5.3 * math.cos(b), cy + 5.3 * math.sin(b), D, math.degrees(b) + 180, lambda: R.bench(part))


# --- Nível 3 ---------------------------------------------------------------------------------------------------------------------

def track_plinth(part, x, y, name):
    """A base da antena de 34 m: o anel de concreto com o trilho, o bloco do centro e a escada."""
    r = P.ANTENNAS["Antenna34"].track
    zt = D + P.PLINTH34
    solid_lathe(part, [(r + 2.4, D), (r + 2.4, zt - 0.16), (r - 2.4, zt - 0.16), (r - 2.4, D)], "Concrete", 120, (x, y))
    solid_lathe(part, [(r + 0.55, zt - 0.16), (r + 0.55, zt - 0.12), (r - 0.55, zt - 0.12), (r - 0.55, zt - 0.16)], "Dark", 120, (x, y))
    solid_lathe(part, [(r + 0.22, zt - 0.12), (r + 0.20, zt), (r - 0.20, zt), (r - 0.22, zt - 0.12)], "Metal", 120, (x, y))
    for k in range(120):
        a = TAU * k / 120
        for q in (-0.42, 0.42):
            part.box((x + (r + q) * math.cos(a), y + (r + q) * math.sin(a), zt - 0.09), (0.18, 0.12, 0.08), "Metal", rotation_z=a)
    solid_lathe(part, [(2.6, D), (2.4, zt), (0.0, zt)], "Concrete", 48, (x, y))
    ring = [(x + (r + 2.25) * math.cos(TAU * k / 72), y + (r + 2.25) * math.sin(TAU * k / 72)) for k in range(73)]
    for zz in (0.5, 1.0):
        part.sweep([(u, v, zt - 0.16 + zz) for u, v in ring[3:70]], [0.025] * 67, "Accent", sides=6)
    for u, v in ring[3:70:2]:
        part.tube((u, v, zt - 0.16), (u, v, zt + 0.84), 0.022, "Accent", 6)
    for k in range(2):
        span(part, x + r + 2.4, x + r + 3.3 - 0.4 * k, y - 1.2, y + 1.2, D, D + 0.13 * (k + 1), "Concrete")
    for k in range(4):                  # refletores que iluminam o prato
        a = TAU * k / 4 + math.pi / 4
        u, v = x + (r + 4.6) * math.cos(a), y + (r + 4.6) * math.sin(a)
        span(part, u - 0.5, u + 0.5, v - 0.5, v + 0.5, D, D + 0.3, "Concrete")
        part.transformed(Matrix.Translation((u, v, D + 0.65)) @ Matrix.Rotation(a + math.pi, 4, "Z") @ Matrix.Rotation(math.radians(-50), 4, "Y"),
                         lambda: (R.rounded(part, 0, 0, 0.16, 0.42, 0.04, -0.28, 0.28, "Dark", bevel=0.03), part.box((0.165, 0, 0), (0.02, 0.74, 0.46), "LightPanel")))
    px = x + r + 6.6
    span(part, px - 0.2, px + 0.2, y + 2.2, y + 4.4, D, D + 2.6, "Livery")
    R.sign(part, name, px + 0.21, y + 3.3, D + 1.55, 1.5, "Body", depth=0.04)


def pyramid(part):
    """O radar de painéis: uma pirâmide sem ponta, com três faces cheias de elementos que apontam o feixe sem se mexer."""
    rng = seeded("piramide")
    x, y, b, t, h = P.PYRAMID
    z0, z1 = D + 0.6, D + h
    span(part, x - b - 2.0, x + b + 2.0, y - b - 2.0, y + b + 2.0, D, D + 0.3, "Concrete")
    span(part, x - b - 0.6, x + b + 0.6, y - b - 0.6, y + b + 0.6, D + 0.3, z0, "Dark")
    L = math.hypot(b - t, z1 - z0)
    for k in range(4):
        a = math.pi / 2 * k
        rot = Matrix.Rotation(a, 4, "Z")
        lean = math.atan2(b - t, z1 - z0)
        # plano da face: u na horizontal, v subindo, n para fora
        m = Matrix.Translation((x, y, z0)) @ rot @ Matrix.Translation((b, 0, 0)) @ Matrix.Rotation(-lean, 4, "Y")
        half = lambda v: b + (t - b) * v / L  # noqa: E731

        def face():
            nv, nu = 9, 10
            for i in range(nv):         # chapas com frestas
                va, vb = L * i / nv, L * (i + 1) / nv
                for j in range(nu):
                    q = []
                    for v, u in ((va, j), (va, j + 1), (vb, j + 1), (vb, j)):
                        uu = -half(v) + 2 * half(v) * u / nu
                        q.append((0.0, uu + (0.03 if u == j else -0.03), v + (0.03 if v == va else -0.03)))
                    part.quad(q, "Body" if (i + j) % 7 else "Livery2", normal=(1, 0, 0), panel=rng.random())
            part.quad([(-0.05, -half(0), 0), (-0.05, half(0), 0), (-0.05, half(L), L), (-0.05, -half(L), L)], "Dark", normal=(1, 0, 0))
            for s in (-1, 1):           # as quinas
                part.beam((-0.10, s * half(0), 0), (-0.10, s * half(L), L), 0.45, "Livery")
            if k == 2:
                back_side(part, half, L)
                return
            vc, rr = L * 0.54, 8.4
            tilt = Matrix.Translation((0, 0, vc)) @ Matrix.Rotation(math.radians(90), 4, "Y")

            def array():
                solid_lathe(part, [(rr + 0.9, 0.0), (rr + 0.9, 0.35), (rr + 0.35, 0.55), (rr + 0.35, 0.30)], "Livery2", 8)
                solid_lathe(part, [(rr + 0.45, 0.30), (0.0, 0.30)], "Dark", 8)
                solid_lathe(part, [(rr + 0.92, 0.10), (rr + 0.92, 0.20)], "LightPanel", 8)
                pitch = 0.52
                n = int(rr / pitch) + 1
                for i in range(-n, n + 1):
                    for j in range(-n, n + 1):
                        u, v = (i + 0.5 * (j % 2)) * pitch, j * pitch * 0.866
                        ang = (math.atan2(v, u)) % (math.pi / 4) - math.pi / 8
                        if math.hypot(u, v) * math.cos(ang) < (rr - 0.1) * math.cos(math.pi / 8):
                            part.lathe([(0.20, 0.30), (0.20, 0.38), (0.05, 0.40), (0.04, 0.50), (0.0, 0.50)], "GlossWhite" if (i * 7 + j * 3) % 11 else "Livery", 8, offset=(u, v))
            part.transformed(tilt @ Matrix.Rotation(math.pi / 8, 4, "Z"), array)
        part.transformed(m, face)
    # cobertura: platibanda, resfriamento e a luz de topo
    span(part, x - t, x + t, y - t, y + t, z1 - 0.3, z1, "Body")
    for s in (-1, 1):
        span(part, x - t, x + t, y + s * t - 0.15, y + s * t + 0.15, z1, z1 + 0.9, "Livery")
        span(part, x + s * t - 0.15, x + s * t + 0.15, y - t, y + t, z1, z1 + 0.9, "Livery")
    for i in range(3):
        for j in range(2):
            u, v = x - 5.0 + i * 5.0, y - 3.2 + j * 6.4
            R.rounded(part, u, v, 1.9, 2.3, 0.12, z1, z1 + 2.0, "Metal", bevel=0.08)
            for s in (-1, 1):
                solid_lathe(part, [(0.9, z1 + 2.0), (0.9, z1 + 2.2), (0.82, z1 + 2.2), (0.82, z1 + 2.06), (0.0, z1 + 2.06)], "Dark", 32, (u, v + s * 1.1))
    for sx in (-1, 1):
        for sy in (-1, 1):
            u, v = x + sx * (t - 0.5), y + sy * (t - 0.5)
            part.tube((u, v, z1), (u, v, z1 + 3.4), 0.05, "Metal", 10, caps=True)
            car.put_ball(part, (u, v, z1 + 2.9), (0.13, 0.13, 0.16), "Lamp", seg=14)


def back_side(part, half, L):
    """O lado de serviço da pirâmide, no plano inclinado dela: venezianas, a doca e as tubulações."""
    for v in (9.0, 14.5, 20.0):
        w = half(v) - 2.6
        part.box((0.08, 0, v + 1.6), (0.16, 2 * w, 3.4), "Dark")
        for j in range(12):
            part.box((0.22, 0, v + 0.15 + j * 0.27), (0.22, 2 * w, 0.05), "Livery2")
        for j in range(7):
            part.box((0.22, -w + 2 * w * j / 6, v + 1.6), (0.26, 0.14, 3.4), "Body")
    part.box((0.5, 0, 2.4), (1.4, 7.4, 5.0), "Livery")
    part.box((1.15, 0, 2.2), (0.16, 5.6, 4.2), "Livery2")
    for k in range(8):
        part.box((1.24, 0, 0.5 + k * 0.5), (0.04, 5.4, 0.05), "Dark")
    for s in (-1, 1):
        for k in range(3):
            part.tube((0.35, s * (6.2 + k * 0.7), 0.2), (0.35, s * (6.2 + k * 0.7), 8.6), 0.20, ("GlossBlue", "Metal", "GlossBlue")[k], 18)
            for j in range(4):
                part.box((0.2, s * (6.2 + k * 0.7), 1.2 + j * 2.1), (0.5, 0.5, 0.08), "Dark")


def globe_stand(part, x, y, z, r):
    """A base iluminada do globo. O globo e os arcos são peças separadas, que o código gira."""
    solid_lathe(part, [(r * 0.95, z), (r * 1.05, z + 0.10), (r * 1.05, z + 0.72), (r * 0.98, z + 0.80), (0.0, z + 0.80)], "GlossWhite", 64, (x, y))
    solid_lathe(part, [(r * 1.055, z + 0.55), (r * 1.055, z + 0.62)], "LightPanel", 64, (x, y))
    solid_lathe(part, [(r * 0.75, z + 0.803), (0.0, z + 0.803)], "Screen", 48, (x, y))


def build_globe():
    """O globo de luz, com os continentes em pontos. O pivô é o centro, e o norte é o +Z."""
    part = artlib.Part(P.GLOBE_ASSET)
    r = P.GLOBE[2]
    q = r * 0.985
    part.grid([[(q * math.sin(a) * math.cos(b), q * math.sin(a) * math.sin(b), -q * math.cos(a)) for b in (TAU * k / 72 for k in range(73))] for a in (math.pi * (i + 0.02) / 36.04 for i in range(37))], "Screen")
    n = 60
    for i in range(n):
        lat = -75 + 155 * (i + 0.5) / n
        m = max(4, round(n * 2.3 * math.cos(math.radians(lat))))
        for k in range(m):
            lon = -180 + 360 * (k + 0.5) / m
            if R.on_land(lon, lat):
                a, b = math.radians(lat), -math.radians(lon) - 0.7
                d = Vector((math.cos(a) * math.cos(b), math.cos(a) * math.sin(b), math.sin(a)))
                e = Vector((-math.sin(b), math.cos(b), 0)) * r * 0.015
                g = d.cross(e).normalized() * r * 0.015
                part.quad([d * r - e - g, d * r + e - g, d * r + e + g, d * r - e + g], "ScreenLine", normal=d)
    return part.build(mirror_y=K.FBX_MIRROR_Y)


def build_orbit(name):
    """Um arco, deitado no plano XY em volta do centro do globo, com os satélites. Girar em torno do Z os faz correr pela órbita."""
    rr, _, _, slot, sats = P.ORBITS[name]
    part = artlib.Part(name)
    r = P.GLOBE[2]
    part.sweep([(r * rr * math.cos(TAU * k / 96), r * rr * math.sin(TAU * k / 96), 0) for k in range(97)], [0.010 * r] * 97, slot, sides=8)
    for q in sats:
        car.put_ball(part, (r * rr * math.cos(TAU * q), r * rr * math.sin(TAU * q), 0), (0.045 * r,) * 3, slot, seg=20)
    return part.build(mirror_y=K.FBX_MIRROR_Y)


def operations(part):
    """A sala de operações nova: uma asa de madeira e vidro que se abre para a frente, com o paredão de telas e o globo."""
    rng = seeded("operacoes-rastreio")
    o = P.OPS
    x0, x1, y0, y1 = o["x0"], o["x1"], o["y0"], o["y1"]
    yc, hw = (y0 + y1) / 2, (y1 - y0) / 2
    fl = D + 0.15

    def roof(x, y):
        u = max(0.0, (x - x0) / (x1 - x0))
        return D + o["h0"] + (o["h1"] - o["h0"]) * u ** 1.5 - 1.3 * ((y - yc) / hw) ** 2
    span(part, x0, x1 + 1.5, y0, y1, D, fl, "Concrete")
    xs = [x0 - 1.2 + (x1 + 5.2 - x0 + 1.2) * k / 40 for k in range(41)]
    ys = [y0 - 1.4 + (y1 - y0 + 2.8) * k / 30 for k in range(31)]
    top = [[(x, y, roof(x, y) + 0.55) for y in ys] for x in xs]
    part.grid(top, "GlossWhite")
    part.grid([[(x, y, roof(x, y)) for y in ys[::-1]] for x in xs], "Oak")
    edges = [(top[-1], (1, 0, 0)), (top[0], (-1, 0, 0)), ([q[0] for q in top], (0, -1, 0)), ([q[-1] for q in top], (0, 1, 0))]
    for e, n in edges:
        for p, q in zip(e, e[1:]):
            part.quad([p, q, (q[0], q[1], q[2] - 0.55), (p[0], p[1], p[2] - 0.55)], "Livery", normal=n)
    for k in range(13):                 # nervuras de madeira e rasgos de luz entre elas
        y = y0 + 1.2 + (y1 - y0 - 2.4) * k / 12
        pts = [(x, y, roof(x, y) - 0.16) for x in xs[2:]]
        part.sweep(pts, [0.15] * len(pts), "Oak", sides=6)
        if k < 12:
            ym = y + (y1 - y0 - 2.4) / 24
            for xa, xb in ((-21.0, -14.5), (-12.5, -6.0), (-4.0, 2.0)):
                q = [xa + (xb - xa) * n / 10 for n in range(11)]
                part.sweep([(u, ym, roof(u, ym) - 0.12) for u in q], [0.09] * 11, "Metal", sides=8)
                part.grid([[(u, ym + s * 0.07, roof(u, ym) - 0.215) for u in q] for s in (1, -1)], "LightPanel")
    for i in range(7):                  # teto solar, acompanhando a curva
        for j in range(12):
            xa, ya = x0 + 1.0 + i * 2.5, y0 + 3.0 + j * 2.5
            q = [(a, b, roof(a, b) + 0.66) for a, b in ((xa, ya), (xa + 2.35, ya), (xa + 2.35, ya + 2.35), (xa, ya + 2.35))]
            part.quad(q, "Solar", normal=(0, 0, 1))
            part.quad([(a, b, c - 0.05) for a, b, c in q], "Metal", normal=(0, 0, -1))
    # fundo e laterais, até o teto
    n = 24
    for k in range(n):
        ya, yb = y0 + (y1 - y0) * k / n, y0 + (y1 - y0) * (k + 1) / n
        for x, s in ((x0, -1), (x0 + 3.0, 1)):
            part.quad([(x, ya, fl), (x, yb, fl), (x, yb, roof(x, yb)), (x, ya, roof(x, ya))], "Body", normal=(s, 0, 0))
        if k % 2 == 0:
            part.box((x0 - 0.12, (ya + yb) / 2, D + 3.6), (0.24, 0.5, 6.4), "Glass")
    m = 30
    for y, s in ((y0, -1), (y1, 1)):
        for k in range(m):
            xa, xb = x0 + (x1 - x0) * k / m, x0 + (x1 - x0) * (k + 1) / m
            glass = k % 5 in (3, 4) and k > 8
            part.quad([(xa, y, fl), (xb, y, fl), (xb, y, roof(xb, y)), (xa, y, roof(xa, y))], "Glass" if glass else "Body", normal=(0, s, 0))
            part.quad([(xa, y - s * 0.3, fl), (xb, y - s * 0.3, fl), (xb, y - s * 0.3, roof(xb, y)), (xa, y - s * 0.3, roof(xa, y))], "Oak" if k % 5 < 3 else "Body", normal=(0, -s, 0))
            part.box((xa, y + s * 0.08, (fl + roof(xa, y)) / 2), (0.08, 0.2, roof(xa, y) - fl - 0.05), "Metal")
        part.box((x1 - 0.1, y - s * 0.15, (fl + roof(x1, y)) / 2), (0.5, 0.7, roof(x1, y) - fl), "Livery")
    span(part, x0 + 3.0, x1 - 0.2, y0 + 0.3, y1 - 0.3, fl, fl + 0.03, "Livery2")
    # o paredão de telas, em três painéis
    xs_ = x0 + 4.2
    for k, (yaw, dy, w, kind) in enumerate(((0.0, 0.0, 14.0, "map"), (-17.0, 11.6, 9.0, "orbit"), (17.0, -11.6, 9.0, "ascent"))):
        dx = 0.0 if k == 0 else 1.35
        m4 = Matrix.Translation((xs_ + dx, yc + dy, fl + 2.1)) @ Matrix.Rotation(math.radians(yaw), 4, "Z")
        part.transformed(m4, lambda: (span(part, -0.25, -0.02, -w / 2 - 0.15, w / 2 + 0.15, -0.15, 5.55, "Dark"), R.screen(part, R.flat(), -w / 2, w / 2, 0.0, 5.4, kind, rng, w=0.06)))
        part.transformed(m4, lambda: span(part, -0.2, -0.05, -w / 2 - 0.15, w / 2 + 0.15, -0.22, -0.17, "LightPanel"))
    # três fileiras, que sobem para a frente
    for row, x in enumerate((-17.5, -13.4, -9.3)):
        z = fl + 0.03 + 0.42 * row
        if row:
            span(part, x - 1.35, -6.6, y0 + 1.0, y1 - 1.0, fl, z, "Body")
            part.box((x - 1.36, yc, z - 0.05), (0.03, y1 - y0 - 2.2, 0.05), "LightPanel")
            for q in (-1, 1):
                span(part, x - 1.70, x - 1.35, yc + q * 1.0 - 0.8, yc + q * 1.0 + 0.8, fl, z - 0.21, "Body")
        for k in range(12):
            y = yc + (1 if k > 5 else -1) * (2.1 + (k % 6) * 2.15)
            put(part, x, y, z, 0, lambda: R.console(part, rng, modern=True, w=1.9))
    rail(part, (-6.7, y0 + 1.2, fl + 0.87), (-6.7, yc - 2.4, fl + 0.87), "Metal")
    rail(part, (-6.7, yc + 2.4, fl + 0.87), (-6.7, y1 - 1.2, fl + 0.87), "Metal")
    for k in range(2):
        span(part, -6.6, -6.2 + 0.4 * (1 - k), yc - 2.2, yc + 2.2, fl, fl + 0.29 * (k + 1), "Body")
    globe_stand(part, P.GLOBE[0], P.GLOBE[1], fl + 0.03, P.GLOBE[2])
    for k in range(3):                  # sofás e plantas do saguão
        y = yc + 5.0 + k * 3.6
        R.rounded(part, -2.6, y, 0.45, 1.2, 0.12, fl + 0.12, fl + 0.46, "Livery", bevel=0.06)
        R.rounded(part, -3.0, y, 0.14, 1.2, 0.08, fl + 0.12, fl + 0.88, "Livery", bevel=0.05)
    for y in (yc + 3.0, yc + 14.6, yc - 14.2):
        R.rounded(part, -1.6, y, 0.45, 0.45, 0.10, fl, fl + 0.65, "GlossWhite", bevel=0.04)
        shrub(part, -1.6, y, fl + 0.6, 0.65, rng, 420)
    # a frente: só caixilhos, e as portas
    for k in range(13):
        y = y0 + 0.6 + (y1 - y0 - 1.2) * k / 12
        part.box((x1 - 0.2, y, (fl + roof(x1, y)) / 2), (0.22 if k % 3 == 0 else 0.12, 0.12 if k % 3 == 0 else 0.07, roof(x1, y) - fl), "Metal")
    for z in (fl + 0.06, fl + 3.6):
        part.box((x1 - 0.2, yc, z), (0.14, y1 - y0 - 1.2, 0.09), "Metal")
    for s in (-1, 1):
        part.tube((x1 + 3.6, yc + s * 12.0, D), (x1 + 2.8, yc + s * 12.0, roof(x1 + 2.8, yc + s * 12.0)), 0.20, "Body", 24)
    span(part, x1 - 0.35, x1 + 0.10, y0 + 0.4, y1 - 0.4, fl + 8.3, fl + 10.1, "Livery")
    R.sign(part, "REDE DE RASTREAMENTO", x1 + 0.14, yc, fl + 9.2, 1.15, "GlossWhite", depth=0.10)


def dome_row(part):
    """As três cúpulas sobre um embasamento comum, lado a lado, para todas enxergarem o +X."""
    x0, x1, y0, y1 = P.solid("Cupulas")
    xc = (x0 + x1) / 2
    span(part, xc - 4.0, xc + 4.0, y0 + 1.0, y1 - 1.0, D, D + 3.4, "Body")
    span(part, xc - 4.4, xc + 4.4, y0 + 0.6, y1 - 0.6, D + 3.4, D + 3.7, "GlossWhite")
    span(part, xc - 4.42, xc + 4.42, y0 + 0.58, y1 - 0.58, D + 3.46, D + 3.60, "Livery")
    for s in (-1, 1):
        for k in range(13):
            y = y0 + 2.2 + k * (y1 - y0 - 4.4) / 12
            part.box((xc + s * 4.02, y, D + 1.8), (0.08, 1.9, 2.1), "Glass")
    for y, r, h in ((y0 + 7.2, 4.2, 7.0), ((y0 + y1) / 2, 5.6, 9.0), (y1 - 7.2, 4.2, 7.0)):
        observatory(part, xc, y, r, h, True)


def sundial_garden(part):
    """Jardim com um relógio de sol gigante: a mais antiga das estações de rastreamento."""
    rng = seeded("relogio-de-sol")
    x0, x1, y0, y1 = P.solid("JardimSul")
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    hole = lambda x, y: abs(y - cy) < 1.6 or math.hypot(x - cx, y - cy) < 9.0  # noqa: E731
    R.lawn(part, x0, x1, y0, y1, D, rng, density=18.0, hole=hole)
    for a0 in (0.0, math.pi):
        arc = dict(theta0=a0 + 0.19, theta1=a0 + math.pi - 0.19, offset=(cx, cy))
        for p, q in (((9.5, D), (9.5, D + 0.15)), ((9.5, D + 0.15), (8.9, D + 0.15)), ((8.9, D + 0.15), (8.9, D))):
            part.lathe([p, q], "Concrete", 96, **arc)
    solid_lathe(part, [(7.2, D), (7.2, D + 0.10), (0.0, D + 0.10)], "GlossWhite", 96, (cx, cy))
    for k in range(25):
        a = math.radians(-90 + k * 7.5) + math.pi / 2 + math.pi / 2
        w = 0.14 if k % 2 == 0 else 0.06
        r0 = 5.2 if k % 2 == 0 else 5.9
        part.box((cx + (r0 + 6.8) / 2 * math.cos(a), cy + (r0 + 6.8) / 2 * math.sin(a), D + 0.105), (6.8 - r0, w, 0.014), "Livery", rotation_z=a)
    for s in (-1, 1):
        part.quad([(cx + 3.0, cy + s * 0.16, D + 0.10), (cx - 3.4, cy + s * 0.16, D + 0.10), (cx - 3.4, cy + s * 0.05, D + 5.0)], "Livery", normal=(0, s, 0))
    part.quad([(cx + 3.0, cy - 0.16, D + 0.10), (cx + 3.0, cy + 0.16, D + 0.10), (cx - 3.4, cy + 0.05, D + 5.0), (cx - 3.4, cy - 0.05, D + 5.0)], "Accent", normal=(1, 0, 1))
    part.quad([(cx - 3.4, cy - 0.16, D + 0.10), (cx - 3.4, cy + 0.16, D + 0.10), (cx - 3.4, cy + 0.05, D + 5.0), (cx - 3.4, cy - 0.05, D + 5.0)], "Livery", normal=(-1, 0, 0))
    for dx, dy in ((-15, -12), (-15, 12), (15, -12), (15, 12), (-7, -13), (7, 13), (7, -13), (-7, 13), (-16, -5), (16, 5), (-16, 5), (16, -5)):
        put(part, cx + dx, cy + dy, D, rng.uniform(0, 360), lambda: R.tree(part, rng, rng.uniform(5.0, 7.5), rng.uniform(2.0, 2.9)))


# --- Montagem por nível ------------------------------------------------------------------------------------------------------------

def build_level(level):
    part = artlib.Part(P.asset(level))
    B.slab(part, P.footprint(level), f"rastreio{level}")
    if level == 1:
        field_station(part)
    else:
        main_building(part, level)
        radar_tower(part, level)
        big_pedestal(part, level)
        radome(part, level)
        power_yard(part)
        M.parking(part, P.solid("Vagas"), seeded("vagas-rastreio"), covered=level == 3)
        monument_garden(part)
        x, y, _ = P.PEDESTAL18
        trench(part, [(x + 8.4, y + 1.0), (-18.0, y + 1.0), (-18.0, -18.2)])
        trench(part, [(-33.0, 26.0), (-26.0, 26.0), (-26.0, 5.0), (-22.6, 5.0)])
        for x, y in ((11.0, -16.0), (11.0, 2.0), (11.0, 26.0), (44.0, 10.0), (44.0, -22.0)):
            put(part, x, y, D, 0, lambda: R.lamp_post(part, 5.5))
    if level == 2:
        x0, x1, y0, y1 = P.solid("Cupula")
        observatory(part, (x0 + x1) / 2, (y0 + y1) / 2, 4.2, 6.0, False)
        for k in range(3):
            put(part, 7.0, -32.0 + k * 4.0, D, 0, lambda: R.flag(part, 10.0, ("Livery", "Accent", "Livery2")[k], phase=k * 0.8))
    if level == 3:
        for n, (x, y) in zip("123", P.DISHES34):
            track_plinth(part, x, y, n)
            trench(part, [(x + 15.4, y - 4.0), (-66.0, y - 4.0)])
        trench(part, [(-66.0, P.DISHES34[0][1] - 4.0), (-66.0, P.DISHES34[2][1] - 4.0)])
        trench(part, [(-66.0, -8.0), (-22.4, -8.0)])
        for name in ("GramadoN", "GramadoS"):
            M.grove(part, P.solid(name))
        pyramid(part)
        operations(part)
        dome_row(part)
        sundial_garden(part)
        M.grove(part, P.solid("Bosque"))
        for k in range(5):
            put(part, 15.0, -46.0 + k * 4.0, D, 0, lambda: R.flag(part, 11.0, ("Livery", "Accent", "Livery2", "Accent", "Livery")[k], phase=k * 0.8))
    if level > 1:
        x, y, top = P.masts(level)[0]
        M.lattice_mast(part, x, y, top, w=0.6 if level == 2 else 0.9, guys=False)
    check_views(part, level)
    m = K.FBX_MIRROR_Y
    obj = part.build(mirror_y=m)
    for bay in P.bays(level):
        artlib.socket(obj, f"{P.SOCKET_PREFIX}{bay.name}", (bay.x_engines, bay.y, bay.rocket.axis_z), m)
    for name, (loc, _) in P.logo_sockets(level).items():
        artlib.socket(obj, name, loc, m)
    return obj


def check_views(part, level):
    """Cada ponto de vista está livre e enxerga pelo menos 2 m de interior, e nada do prédio invade o giro de uma antena."""
    tree = BVHTree.FromBMesh(part.bm)
    for bay in P.bays(level):
        eye = Vector((bay.x_engines, bay.y, bay.rocket.axis_z))
        near = tree.find_nearest(eye)[3]
        deep = sorted(tree.ray_cast(eye, Vector((-1, dy, dz)).normalized())[3] or 99.0 for dy in (-0.3, -0.1, 0.1, 0.3) for dz in (-0.05, 0.15))
        print(f"N{level} vista {bay.name}: folga {near:.2f} m, profundidade {deep[len(deep) // 2]:.1f} m")
        if near < 0.3 or deep[len(deep) // 2] < 2.0:
            raise SystemExit(f"N{level}: a vista {bay.name} está encoberta")
    for sock, (name, (x, y, z)) in P.antennas(level).items():
        a = P.ANTENNAS[name]
        rf = A.Reflector(a)
        # o prato no horizonte, girando: a borda fica num cilindro em volta do eixo de azimute, do ponto mais baixo para cima
        zlow = z + a.axis - a.radius - 0.15
        worst = None
        for v in part.bm.verts:
            d = math.hypot(v.co.x - x, v.co.y - y)
            if d < a.sweep + 0.3 and v.co.z > zlow:
                # de frente, o prato ocupa, na altura h do eixo, a meia largura sqrt(R² − h²), a `rim` do centro
                hh = min(abs(v.co.z - (z + a.axis)), a.radius)
                reach = math.hypot(a.rim, math.sqrt(a.radius ** 2 - hh ** 2)) if v.co.z < z + a.axis + a.radius else 0.0
                behind = rf.z(hh) - rf.depth(hh) - 0.25      # mais perto do eixo que isto, é atrás do prato
                if behind < d < reach + 0.15 and (worst is None or v.co.z > worst.z):
                    worst = v.co.copy()
        if worst is not None:
            raise SystemExit(f"N{level}: {sock} bate no prédio em ({worst.x:.1f}, {worst.y:.1f}, {worst.z:.1f})")
        print(f"N{level} {sock}: giro livre")


def build_antenna(a):
    """As duas peças de uma antena, conferidas uma contra a outra em todo o curso de elevação."""
    mount, dish = artlib.Part(a.mount), artlib.Part(a.dish)
    A.build_mount(mount, a)
    A.build_dish(dish, a)
    fixed = BVHTree.FromBMesh(mount.bm)
    near = a.radius * 0.16                      # em volta do eixo, os mancais se encaixam de propósito
    for el in range(0, 91, 10):
        m = Matrix.Translation((0, 0, a.axis)) @ Matrix.Rotation(math.radians(-el), 4, "Y")
        moving = dish.bm.copy()
        moving.transform(m)
        moving.faces.ensure_lookup_table()
        hits = [moving.faces[j].calc_center_median() for _, j in fixed.overlap(BVHTree.FromBMesh(moving))]
        hits = [p for p in hits if math.hypot(p.x, p.z - a.axis) > near]
        if a.kind == "deep":            # o pinhão morde o arco dentado, no ponto mais baixo dele
            hits = [p for p in hits if math.hypot(p.x, p.z - (a.axis - a.gear)) > 0.7]
        moving.free()
        if hits:
            p = hits[0]
            raise SystemExit(f"{a.name}: o prato bate na base a {el}°, em ({p.x:.2f}, {p.y:.2f}, {p.z:.2f}), {len(hits)} faces")
    print(f"{a.name}: 0 a 90° de elevação sem bater")
    m = K.FBX_MIRROR_Y
    om, od = mount.build(mirror_y=m), dish.build(mirror_y=m)
    artlib.socket(om, "Elev", (0.0, 0.0, a.axis), m)
    return om, od


# --- Revisão -----------------------------------------------------------------------------------------------------------------------

AIM = {"Ant_7": (20, 38), "Ant_Radar": (20, 24), "Ant_18": (20, 38), "Ant_34A": (20, 38), "Ant_34B": (20, 38), "Ant_34C": (20, 38)}


def place_globe(globe, orbits):
    """O globo e os arcos no socket Globe, com a inclinação de cada arco (só para as imagens)."""
    flip = -1 if K.FBX_MIRROR_Y else 1
    x, y, _ = P.GLOBE
    base = Matrix.Translation((x, flip * y, D + P.GLOBE_Z))
    out = []
    for src, m in [(globe, base)] + [(o, base @ Matrix.Rotation(math.radians(flip * P.ORBITS[o.name][2]), 4, "Z") @ Matrix.Rotation(math.radians(flip * P.ORBITS[o.name][1]), 4, "X")) for o in orbits]:
        o = bpy.data.objects.new(f"Posto_{src.name}", src.data)
        o.matrix_world = m
        bpy.context.scene.collection.objects.link(o)
        o.hide_render = src.hide_render = True
        out.append(o)
    return out


def place(level, pieces):
    """Cópias das antenas postas nos sockets, todas apontadas para o mesmo foguete (só para as imagens)."""
    out = []
    flip = -1 if K.FBX_MIRROR_Y else 1
    for sock, (name, (x, y, z)) in P.antennas(level).items():
        az, el = AIM[sock]
        a = P.ANTENNAS[name]
        base = Matrix.Translation((x, flip * y, z)) @ Matrix.Rotation(math.radians(flip * az), 4, "Z")
        for src, m in ((pieces[name][0], base), (pieces[name][1], base @ Matrix.Translation((0, 0, a.axis)) @ Matrix.Rotation(math.radians(-el), 4, "Y"))):
            o = bpy.data.objects.new(f"{sock}_{src.name}", src.data)
            o.matrix_world = m
            bpy.context.scene.collection.objects.link(o)
            o.hide_render = True
            out.append(o)
    return out


def review(objs, pieces, globe, orbits):
    placed = {n: place(n, pieces) for n in P.LEVELS}
    placed[3] += place_globe(globe, orbits)
    for pair in pieces.values():
        for o in pair:
            o.hide_render = True
    shoot = B.review_scene(objs, sun_yaw=-35.0)
    shots = {
        1: [("N1", (27.0, -25.0, 13.0), (-2.0, -0.5, 2.0), 30), ("N1_antena", (3.4, -15.2, 2.6), (-6.0, -6.6, 3.7), 24, 0.2), ("N1_cabine", (-4.6, 3.6, 2.2), (-11.0, 7.2, 1.7), 24, 0.8),
            ("N1_luneta", (11.2, -10.2, 2.2), (7.0, -6.8, 1.4), 30, 0.2)],
        2: [("N2", (84.0, -66.0, 44.0), (-6.0, -2.0, 6.0), 30), ("N2_frente", (46.0, -24.0, 9.0), (-10.0, 2.0, 9.0), 26, 0.2), ("N2_sala", (4.0, -7.0, 3.6), (-11.0, -3.4, 3.4), 18, 0.9),
            ("N2_torre", (10.0, 41.0, 13.0), (-12.0, 20.5, 14.0), 28, 0.2), ("N2_antena18", (-12.0, -58.0, 5.0), (-32.0, -35.0, 10.5), 26, 0.2), ("N2_cupula", (43.0, -46.0, 8.0), (25.0, -35.0, 5.6), 28, 0.2),
            ("N2_fundos", (-88.0, 52.0, 34.0), (-20.0, 2.0, 6.0), 30), ("N2_monumento", (41.5, -7.6, 2.6), (27.5, -6.8, 4.0), 24, 0.2)],
        3: [("N3", (165.0, -135.0, 92.0), (-28.0, -6.0, 4.0), 30), ("N3_antenas", (-38.0, -104.0, 16.0), (-94.0, -22.0, 17.0), 26, 0.2), ("N3_trilho", (-70.0, -82.0, 5.0), (-92.0, -63.0, 9.0), 24, 0.2),
            ("N3_piramide", (48.0, 40.0, 14.0), (-12.0, 70.0, 13.0), 26, 0.2), ("N3_operacoes", (38.0, -60.0, 6.0), (-10.0, -72.0, 7.0), 24, 0.4), ("N3_sala", (6.5, -66.0, 4.6), (-18.0, -73.0, 4.2), 17, 0.9),
            ("N3_globo", (2.8, -75.6, 3.2), (-2.0, -80.8, 2.8), 22, 0.9), ("N3_cupulas", (86.0, -54.0, 12.0), (52.0, -75.0, 6.5), 28, 0.2), ("N3_fundos", (-175.0, 95.0, 60.0), (-50.0, 0.0, 6.0), 30),
            ("N3_cima", (-27.0, 0.0, 330.0), (-27.0, 0.1, 0.0), 34)],
    }
    only = next((v.split("=")[1] for v in sys.argv if v.startswith("--shots=")), "")
    for o in objs:
        level = next(n for n in P.LEVELS if o.name == P.asset(n))
        for q in [o] + placed[level]:
            q.hide_render = False
        for name, *view in shots[level]:
            if not only or name in only.split(","):
                shoot(OUT / f"review_tracking_{name}.png", *view)
        for q in [o] + placed[level]:
            q.hide_render = True


def report(obj):
    lo = [min(v.co[i] for v in obj.data.vertices) for i in range(3)]
    hi = [max(v.co[i] for v in obj.data.vertices) for i in range(3)]
    print(f"{obj.name:40s} tri={artlib.triangle_count(obj):8d}  min={[round(c, 3) for c in lo]} max={[round(c, 3) for c in hi]}  slots={[m.name for m in obj.data.materials]}")


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    artlib.reset_scene()
    OUT.mkdir(parents=True, exist_ok=True)

    def finish(obj):
        report(obj)
        if "--no-export" not in args:
            print("  ->", export(obj))
        for child in obj.children:
            child.name = f"{obj.name}:{child.name}"
    pieces = {}
    for a in P.ANTENNAS.values():       # uma de cada vez: todas têm o socket Elev, e o Blender não repete nomes
        pieces[a.name] = build_antenna(a)
        for obj in pieces[a.name]:
            finish(obj)
    globe, orbits = build_globe(), [build_orbit(n) for n in P.ORBITS]
    for obj in [globe] + orbits:
        finish(obj)
    built = []
    for level in P.LEVELS:
        built.append(build_level(level))
        finish(built[-1])
    if "--review" in args:
        review(built, pieces, globe, orbits)


if __name__ == "__main__":
    main()
