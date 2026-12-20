"""Gera o controle de missão nos três níveis (SM_MissionControl_N1, _N2 e _N3) e exporta um FBX por nível em
Intermediate/Art/.

    blender -b -P Tools/Art/build_mission.py               # só os FBX
    blender -b -P Tools/Art/build_mission.py -- --review   # FBX e Intermediate/Art/Imagens/revisao/base/controle/review_mission*.png

Cada nível é outra geração. Os móveis, as telas e o jardim estão em props.py, os carros em car.py. Os vãos das
salas de controle não têm vidro, e sim caixilhos e lâminas: o vidro das construções é opaco, e o interior precisa
ser visto de fora. Medidas em mission_params.py; regras em docs/Arte/ContratoDeModelagem.md, seção Controle de missão.
"""

import math
import random
import sys
import zlib
from pathlib import Path

from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artlib  # noqa: E402
import build_hangar as B  # noqa: E402
import build_teststand as S  # noqa: E402
import car  # noqa: E402
import kestrel9_params as K  # noqa: E402
import mission_params as P  # noqa: E402
import props as R  # noqa: E402
import truck  # noqa: E402
from build_depot import solar  # noqa: E402
from build_kestrel9 import export  # noqa: E402
from build_teststand import rail, span  # noqa: E402

OUT = B.OUT
D = P.DECK_Z
put = R.put


def seeded(name):
    return random.Random(zlib.crc32(name.encode()))


# --- Antenas -----------------------------------------------------------------------------------------------------------

def dish(part, m, r, slot="Body"):
    """Parabólica com a boca para o +Z de `m`: refletor, nervuras atrás, o alimentador e os três braços."""
    def build():
        prof = [(r * t, 0.45 * r * t * t) for t in (k / 14 for k in range(15))]
        part.lathe(prof[::-1], slot, 56)
        part.lathe([(a, z - 0.03 - 0.02 * r) for a, z in prof], slot, 56)
        part.lathe([(r, 0.45 * r - 0.03 - 0.02 * r), (r * 1.02, 0.45 * r - 0.01), (r, 0.45 * r)], "Metal", 56)
        for k in range(12):
            a = 2 * math.pi * k / 12
            c, s = math.cos(a), math.sin(a)
            ts = (0.2, 0.4, 0.6, 0.78, 0.94)      # a nervura acompanha a curva, sempre por trás do prato
            for ta, tb in zip(ts, ts[1:]):
                part.beam((r * ta * c, r * ta * s, 0.45 * r * ta * ta - 0.065 * r), (r * tb * c, r * tb * s, 0.45 * r * tb * tb - 0.065 * r), 0.03 * r, "Metal", height=0.04 * r)
        part.lathe([(0.0, -0.26 * r), (0.22 * r, -0.26 * r), (0.26 * r, -0.04 * r), (0.0, -0.02 * r)], "Livery2", 28)
        f = 0.62 * r
        for k in range(3):
            a = 2 * math.pi * k / 3 + 0.5
            part.tube((r * 0.72 * math.cos(a), r * 0.72 * math.sin(a), 0.45 * r * 0.52), (0.05 * r * math.cos(a), 0.05 * r * math.sin(a), f), 0.014 * r, "Metal", 8)
        part.lathe([(0.0, f - 0.05 * r), (0.07 * r, f - 0.03 * r), (0.07 * r, f + 0.06 * r), (0.0, f + 0.08 * r)], "Dark", 18)
    part.transformed(m, build)


def aimed(x, y, z, azimuth, elevation):
    return Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(azimuth), 4, "Z") @ Matrix.Rotation(math.radians(90 - elevation), 4, "Y")


def station_dish(part, x, y, z, r, azimuth, elevation, h):
    """Antena grande: pedestal, anel de giro, garfo e contrapeso."""
    part.lathe([(0.55 * r, z), (0.50 * r, z + 0.15 * h), (0.30 * r, z + 0.75 * h), (0.30 * r, z + h)], "Body", 40, offset=(x, y))
    part.lathe([(0.0, z + h), (0.36 * r, z + h), (0.36 * r, z + h + 0.10 * r), (0.0, z + h + 0.10 * r)], "Livery", 40, offset=(x, y), smooth=False)
    top = z + h + 0.10 * r
    az = math.radians(azimuth)
    ax = top + 0.48 * r
    for s in (-1, 1):
        ox, oy = -math.sin(az) * s * 0.27 * r, math.cos(az) * s * 0.27 * r
        part.beam((x + ox, y + oy, top), (x + ox, y + oy, ax + 0.06 * r), 0.07 * r, "Livery2", height=0.22 * r)
    part.tube((x + math.sin(az) * 0.32 * r, y - math.cos(az) * 0.32 * r, ax), (x - math.sin(az) * 0.32 * r, y + math.cos(az) * 0.32 * r, ax), 0.07 * r, "Metal", 18, caps=True)
    m = aimed(x, y, ax, azimuth, elevation) @ Matrix.Translation((0, 0, 0.26 * r))
    dish(part, m, r)
    rung = int(h / 0.35)
    for k in range(rung):
        part.box((x - 0.50 * r - 0.02, y, z + 0.35 * (k + 0.5)), (0.04, 0.4, 0.04), "Accent")
    for s in (-1, 1):
        part.box((x - 0.50 * r - 0.02, y + s * 0.2, z + h / 2), (0.05, 0.05, h), "Accent")


def tripod(part, x, y, h, spread=0.8):
    for k in range(3):
        a = 2 * math.pi * k / 3 + 0.3
        part.tube((x + spread * math.cos(a), y + spread * math.sin(a), D), (x, y, D + h * 0.8), 0.025, "Metal", 10)
        part.lathe([(0.0, D), (0.09, D), (0.09, D + 0.03), (0.0, D + 0.03)], "Dark", 14, offset=(x + spread * math.cos(a), y + spread * math.sin(a)))
    part.tube((x, y, D + h * 0.35), (x, y, D + h), 0.035, "Metal", 12, caps=True)


def yagi(part, m, length, n):
    """Antena direcional de varetas cruzadas, ao longo do +Z de `m`."""
    def build():
        part.tube((0, 0, 0), (0, 0, length), 0.015, "Metal", 8, caps=True)
        for k in range(n):
            z, e = length * (k + 0.5) / n, 0.34 - 0.10 * k / n
            part.tube((-e, 0, z), (e, 0, z), 0.007, "Metal", 6, caps=True)
            part.tube((0, -e, z + 0.02), (0, e, z + 0.02), 0.007, "Metal", 6, caps=True)
    part.transformed(m, build)


def lattice_mast(part, x, y, top, w=0.45, guys=True):
    """Torre de rádio de treliça triangular, com estais, antenas e a luz no alto."""
    legs = [(x + w * math.cos(a), y + w * math.sin(a)) for a in (2 * math.pi * k / 3 for k in range(3))]
    body = top - 1.2
    part.box((x, y, D + 0.2), (w * 4, w * 4, 0.4), "Concrete")
    for px, py in legs:
        part.tube((px, py, D + 0.4), (px, py, body), 0.035, "Body", 8)
    n = int((body - D) / (w * 2.2))
    for k in range(n):
        za, zb = D + 0.4 + (body - D - 0.4) * k / n, D + 0.4 + (body - D - 0.4) * (k + 1) / n
        sl = "Accent" if (k // 4) % 2 else "Body"
        for (ax, ay), (bx, by) in zip(legs, legs[1:] + legs[:1]):
            part.beam((ax, ay, za), (bx, by, zb), 0.02, sl)
            part.beam((ax, ay, zb), (bx, by, zb), 0.02, sl)
    part.tube((x, y, body - 0.5), (x, y, top), 0.02, "Metal", 8, caps=True)
    part.lathe([(0.0, body), (0.10, body), (0.10, body + 0.22), (0.0, body + 0.28)], "Lamp", 14, offset=(x, y))
    for k in range(3):
        a = 2 * math.pi * k / 3 + 0.5
        yagi(part, aimed(x, y, body - 1.6 - k * 0.9, math.degrees(a), 5), 1.6, 7)
        if guys:
            for t in (0.55, 0.92):
                g = top * 0.30
                part.tube((x, y, D + (body - D) * t), (x + g * math.cos(a), y + g * math.sin(a), D), 0.012, "Metal", 6)
            part.box((x + top * 0.30 * math.cos(a), y + top * 0.30 * math.sin(a), D + 0.12), (0.5, 0.5, 0.24), "Concrete")


# --- Nível 1 -------------------------------------------------------------------------------------------------------------

def field_post(part):
    rng = seeded("posto")
    x0, x1, y0, y1 = -8.4, -5.9, -6.1, 6.1
    z0, h = D + 0.15, 2.75
    # contêiner de 40 pés: piso, teto, fundo e pontas em chapa dobrada, cantos
    span(part, x0, x1, y0, y1, z0 - 0.12, z0 + 0.06, "Dark")
    span(part, x0 + 0.05, x1 - 0.05, y0 + 0.08, y1 - 0.08, z0 + 0.06, z0 + 0.085, "Wood")
    span(part, x0, x1, y0, y1, z0 + h, z0 + h + 0.08, "Livery")
    for k in range(43):
        y = y0 + 0.2 + k * 0.28
        part.box((x0 + 0.02, y, z0 + h / 2), (0.06, 0.15, h), "Livery")
    span(part, x0 + 0.04, x0 + 0.07, y0, y1, z0, z0 + h, "Livery")
    for y, s in ((y0, 1), (y1, -1)):
        span(part, x0, x1, y, y + s * 0.06, z0, z0 + h, "Livery")
        for k in range(8):
            part.box((x0 + 0.25 + k * 0.28, y - s * 0.01, z0 + h / 2), (0.15, 0.05, h), "Livery")
    for x in (x0, x1):
        for y in (y0, y1):
            part.box((x, y, z0 + h / 2), (0.16, 0.16, h + 0.2), "Livery")
    span(part, x0 + 0.08, x0 + 0.10, y0 + 0.1, y1 - 0.1, z0 + 0.1, z0 + h - 0.02, "Body")          # forro
    for y in (y0 + 0.08, y1 - 0.08):
        span(part, x0 + 0.08, x1 - 0.1, y - 0.01, y + 0.01, z0 + 0.1, z0 + h - 0.02, "Body")
    span(part, x0 + 0.1, x1, y0 + 0.1, y1 - 0.1, z0 + h - 0.03, z0 + h - 0.01, "Body")
    for y in (-4.0, 0.0, 4.0):
        span(part, -7.5, -7.35, y - 1.3, y + 1.3, z0 + h - 0.09, z0 + h - 0.03, "Metal")
        span(part, -7.48, -7.37, y - 1.25, y + 1.25, z0 + h - 0.10, z0 + h - 0.089, "LightPanel")
    # a lateral aberta: meia parede erguida como toldo, com pistões, e a outra meia deitada como deque
    a, b = Vector((x1, 0, z0 + h)), Vector((x1 + 2.3, 0, z0 + h + 0.55))
    part.quad([(a.x, y0, a.z), (b.x, y0, b.z), (b.x, y1, b.z), (a.x, y1, a.z)], "Livery", normal=(-0.2, 0, 1))
    part.quad([(a.x, y0, a.z - 0.05), (b.x, y0, b.z - 0.05), (b.x, y1, b.z - 0.05), (a.x, y1, a.z - 0.05)], "Body", normal=(0.2, 0, -1))
    for k in range(22):
        y = y0 + 0.28 + k * 0.56
        part.beam((a.x, y, a.z + 0.03), (b.x, y, b.z + 0.03), 0.16, "Livery", height=0.05)
    part.box((b.x, 0.0, b.z - 0.02), (0.08, y1 - y0, 0.12), "Livery2")
    for y in (y0 + 0.2, 0.0, y1 - 0.2):
        part.tube((x1, y, z0 + 1.5), (x1 + 1.6, y, z0 + h + 0.33), 0.03, "Metal", 12)
        part.tube((x1, y, z0 + 1.5), (x1 + 0.8, y, z0 + 2.3), 0.05, "Dark", 12)
    for k in range(9):
        span(part, x1 + 0.10 + k * 0.17, x1 + 0.255 + k * 0.17, y0 + 0.1, y1 - 0.1, z0 - 0.02, z0 + 0.06, "Wood")
    for y in (-3.2, 3.2):
        span(part, x1 + 1.62, x1 + 2.0, y - 0.8, y + 0.8, D, z0 - 0.04, "Wood")
    # quatro postos em mesas dobráveis
    for k in range(4):
        y = -4.35 + k * 2.9
        put(part, -7.35, y, z0 + 0.085, 0, lambda: R.folding_table(part, 2.1))
        for j, (dy, w, hh) in enumerate(((-0.62, 0.56, 0.34), (0.02, 0.56, 0.34), (0.66, 0.50, 0.31))):
            put(part, -7.55, y + dy, z0 + 0.825, (-14, 0, 16)[j] * -1, lambda: R.monitor(part, w, hh, rng.choice(R.KINDS), rng))
        part.box((-7.12, y - 0.1, z0 + 0.84), (0.14, 0.44, 0.02), "Dark")
        part.box((-7.12, y - 0.1, z0 + 0.852), (0.10, 0.40, 0.008), "Livery2")
        R.mug(part, -7.12, y + 0.42, z0 + 0.825, ("Accent", "Body", "Livery", "Body")[k])
        put(part, -7.3, y - 0.72, z0 + 0.085, 0, lambda: span(part, -0.22, 0.22, -0.1, 0.1, 0.0, 0.45, "Dark"))       # gabinete
        put(part, -6.45 + rng.uniform(-0.1, 0.15), y + rng.uniform(-0.2, 0.2), z0 + 0.085, rng.uniform(-35, 35), lambda: R.chair(part))
    put(part, x0 + 0.13, -3.2, z0 + 1.35, 0, lambda: (span(part, -0.03, 0.0, -1.12, 1.12, -0.02, 1.22, "Dark"), R.screen(part, R.flat(0.004), -1.08, 1.08, 0.02, 1.18, "map", rng)))
    put(part, x0 + 0.13, -0.45, z0 + 1.35, 0, lambda: (span(part, -0.03, 0.0, -0.97, 0.97, -0.02, 1.22, "Dark"), R.screen(part, R.flat(0.004), -0.93, 0.93, 0.02, 1.18, "launch", rng)))
    put(part, x0 + 0.14, 2.6, z0 + 1.32, 0, lambda: R.whiteboard(part, rng, 2.6, 1.15))
    span(part, b.x - 0.02, b.x + 0.03, -3.1, 3.1, b.z + 0.02, b.z + 0.62, "Body")
    R.sign(part, "CONTROLE DE MISSÃO", b.x + 0.05, 0.0, b.z + 0.32, 0.46, "Livery", depth=0.05)
    # ar-condicionado, antenas no teto
    span(part, -7.7, -6.7, y0 - 0.55, y0, z0 + 1.5, z0 + 2.3, "Body")
    part.transformed(truck.along_y(-7.2, y0 - 0.55, z0 + 1.9, -1), lambda: part.lathe([(0.33, 0.0), (0.33, 0.02), (0.0, 0.03)], "Dark", 28))
    dish(part, aimed(-7.2, 3.8, z0 + h + 0.75, 35, 48), 0.75)
    part.tube((-7.2, 3.8, z0 + h), (-7.2, 3.8, z0 + h + 0.62), 0.05, "Metal", 12)
    for k in range(3):
        part.tube((-8.0 + k * 0.5, -5.0, z0 + h), (-8.0 + k * 0.5, -5.0, z0 + h + 1.5 + k * 0.5), 0.012, "Metal", 8)
    camp(part, rng)


def camp(part, rng):
    """O que cerca o contêiner: café sob o toldo, van, gerador, antenas em tripés e os cabos."""
    # toldo piramidal de 5 × 5 m
    cx, cy, half, h0, h1 = 1.8, 0.0, 2.7, D + 2.4, D + 3.7
    corners = [(cx - half, cy - half), (cx + half, cy - half), (cx + half, cy + half), (cx - half, cy + half)]
    for k, (x, y) in enumerate(corners):
        part.tube((x, y, D), (x, y, h0), 0.035, "Metal", 12)
        part.box((x, y, D + 0.02), (0.22, 0.22, 0.04), "Metal")
        span(part, x - 0.18, x + 0.18, y - 0.18, y + 0.18, D + 0.04, D + 0.26, "Dark")
        (ax, ay), (bx, by) = corners[k], corners[(k + 1) % 4]
        nx, ny = (ay - by), (bx - ax)
        n = 10
        for i in range(n):      # a lona, com barriga, e a saia recortada
            for j in range(6):
                def pt(u, v):
                    base = Vector((ax + (bx - ax) * u, ay + (by - ay) * u, h0))
                    p = base.lerp(Vector((cx, cy, h1)), v)
                    p.z -= 0.16 * math.sin(math.pi * v) * (0.4 + 0.6 * math.sin(math.pi * u))
                    return p
                q = [pt(i / n, j / 6), pt((i + 1) / n, j / 6), pt((i + 1) / n, (j + 1) / 6), pt(i / n, (j + 1) / 6)]
                sl = "Livery" if k % 2 == 0 else "Body"
                part.quad(q, sl, normal=(0, 0, 1))
                part.quad([p - Vector((0, 0, 0.012)) for p in q], "Body", normal=(0, 0, -1))
            a, b = pt(i / n, 0), pt((i + 1) / n, 0)
            m = (a + b) / 2
            for s in (-1, 1):
                part.quad([a, b, b - Vector((0, 0, 0.18)), m - Vector((0, 0, 0.30)), a - Vector((0, 0, 0.18))], "Livery" if k % 2 == 0 else "Body", normal=(nx * s, ny * s, 0))
        part.beam((ax, ay, h0), (bx, by, h0), 0.035, "Metal")
        part.beam((ax, ay, h0), (cx, cy, h1 - 0.05), 0.03, "Metal")
    # mesa do café
    put(part, 3.6, 0.0, D, 0, lambda: R.folding_table(part, 2.4))
    zt = D + 0.74
    part.lathe([(0.12, zt), (0.13, zt + 0.02), (0.13, zt + 0.36), (0.10, zt + 0.42), (0.03, zt + 0.44), (0.0, zt + 0.47)], "Metal", 28, offset=(3.6, 0.8))
    part.box((3.45, 0.8, zt + 0.09), (0.08, 0.03, 0.03), "Dark")
    for k in range(7):
        R.mug(part, 3.5 + (k % 3) * 0.12, 0.30 - (k // 3) * 0.13, zt, ("Body", "Livery", "Accent")[k % 3])
    span(part, 3.42, 3.80, -0.65, -0.20, zt, zt + 0.09, "Wood")         # caixa de salgados
    for k in range(6):
        car.put_ball(part, (3.50 + (k % 3) * 0.11, -0.53 + (k // 3) * 0.2, zt + 0.10), (0.045, 0.06, 0.035), "Accent")
    R.rounded(part, 3.6, -1.75, 0.22, 0.36, 0.05, D, D + 0.36, "Livery", bevel=0.02)      # caixa térmica
    R.rounded(part, 3.6, -1.75, 0.235, 0.375, 0.05, D + 0.36, D + 0.44, "Body", bevel=0.03)
    for x, y, yaw in ((1.2, -1.2, 60), (0.5, 0.4, 5), (1.3, 1.6, -50), (2.3, 1.9, -95)):
        put(part, x, y, D, yaw, lambda: R.folding_chair(part))
    # varal de lâmpadas do contêiner ao toldo e à antena
    for a, b in (((-3.5, -5.9, D + 3.3), (cx - half, cy - half, h0 + 0.1)), ((-3.5, 5.9, D + 3.3), (cx - half, cy + half, h0 + 0.1)),
                 ((cx + half, cy + half, h0 + 0.1), (5.4, 8.0, D + 2.72))):
        a, b = Vector(a), Vector(b)
        pts = [a.lerp(b, t) - Vector((0, 0, 0.55 * math.sin(math.pi * t))) for t in (k / 16 for k in range(17))]
        part.sweep(pts, [0.008] * len(pts), "Dark", sides=5)
        for p in pts[1:-1:2]:
            part.tube(p, p - Vector((0, 0, 0.05)), 0.012, "Dark", 8)
            car.put_ball(part, (p.x, p.y, p.z - 0.085), (0.032, 0.032, 0.04), "LightPanel")
    part.tube((5.4, 8.0, D + 0.05), (5.4, 8.0, D + 2.8), 0.025, "Metal", 12, caps=True)       # o poste da ponta do varal
    part.lathe([(0.0, D), (0.26, D), (0.26, D + 0.07), (0.05, D + 0.12), (0.0, D + 0.12)], "Dark", 28, offset=(5.4, 8.0))
    # van com a antena erguida
    def telemetry_van():
        car.van(part)
        dish(part, aimed(1.4, 0.0, 3.35, 160, 40), 0.85)
        part.tube((1.4, 0, 2.5), (1.4, 0, 3.25), 0.07, "Metal", 14)
        for x in (0.5, 3.0):
            part.box((x, 0.0, 2.56), (0.06, 1.5, 0.06), "Metal")
        part.tube((2.7, 0.55, 2.5), (2.7, 0.55, 4.4), 0.03, "Metal", 10, caps=True)
        part.tube((2.7, 0.55, 4.4), (2.7, 0.55, 5.6), 0.018, "Metal", 10, caps=True)
        yagi(part, aimed(2.7, 0.55, 5.5, 160, 10), 1.2, 6)
    put(part, -1.4, 10.0, D, 0, telemetry_van)
    # gerador cabinado
    gx, gy = -7.3, -11.0
    R.rounded(part, gx, gy, 1.4, 0.65, 0.08, D + 0.18, D + 1.75, "Accent", bevel=0.05)
    span(part, gx - 1.45, gx + 1.45, gy - 0.6, gy + 0.6, D + 0.04, D + 0.18, "Dark")
    for s in (-1, 1):
        for k in range(9):
            part.box((gx - 0.6, gy + s * 0.655, D + 0.55 + k * 0.10), (0.9, 0.02, 0.05), "Dark")
        part.box((gx + 0.7, gy + s * 0.655, D + 1.1), (0.7, 0.012, 0.9), "Dark")
        part.box((gx + 0.7, gy + s * 0.658, D + 1.1), (0.66, 0.016, 0.86), "Accent")
    part.tube((gx - 0.9, gy, D + 1.7), (gx - 0.9, gy, D + 2.25), 0.06, "Metal", 14)
    for k in range(3):
        R.rounded(part, gx + 2.0, gy - 0.5 + k * 0.4, 0.10, 0.16, 0.03, D, D + 0.42, "Livery", bevel=0.03)
        part.tube((gx + 2.0, gy - 0.56 + k * 0.4, D + 0.46), (gx + 2.0, gy - 0.42 + k * 0.4, D + 0.46), 0.015, "Livery", 8)
    # campo de antenas em tripés
    tripod(part, 10.5, -9.0, 1.9, 1.1)
    dish(part, aimed(10.5, -9.0, D + 2.15, -30, 52), 1.25)
    tripod(part, 8.2, -5.2, 1.7)
    for s in (-1, 1):
        for t in (-1, 1):
            base = aimed(8.2, -5.2, D + 1.75, -20, 40) @ Matrix.Translation((s * 0.28, t * 0.28, 0))
            pts = [base @ Vector((0.10 * math.cos(a), 0.10 * math.sin(a), 0.10 + 0.032 * a)) for a in (k * 0.45 for k in range(64))]
            part.sweep(pts, [0.009] * len(pts), "Accent", sides=5)
            part.transformed(base, lambda: part.lathe([(0.0, 0.08), (0.17, 0.08), (0.17, 0.095), (0.0, 0.095)], "Metal", 20))
    part.transformed(aimed(8.2, -5.2, D + 1.75, -20, 40), lambda: part.box((0, 0, 0.04), (0.8, 0.8, 0.04), "Metal"))
    tripod(part, 12.2, -5.0, 2.2)
    yagi(part, aimed(12.2, -5.0, D + 2.2, -35, 35), 2.4, 11)
    # cabos pelo chão, com as passadeiras
    for pts in ([(gx + 1.4, gy, D + 0.5), (gx + 2.3, gy + 0.9, D + 0.04), (-6.2, -8.4, D + 0.04), (-6.6, -6.9, D + 0.1), (-6.9, -6.3, D + 0.5)],
                [(10.1, -8.7, D + 1.5), (9.6, -8.4, D + 0.04), (6.0, -7.6, D + 0.04), (1.0, -5.6, D + 0.04), (-3.0, -6.6, D + 0.04), (-5.6, -6.6, D + 0.3)],
                [(8.0, -5.0, D + 1.2), (7.4, -5.2, D + 0.04), (4.0, -5.8, D + 0.04), (0.0, -5.0, D + 0.04), (-3.2, -6.0, D + 0.04), (-5.7, -6.5, D + 0.3)],
                [(-1.4, 9.6, D + 0.9), (-2.2, 9.2, D + 0.04), (-3.6, 8.0, D + 0.04), (-5.0, 7.2, D + 0.04), (-6.2, 6.4, D + 0.4)]):
        truck.hose(part, pts, r=0.028)
    for x, y, yaw in ((1.6, -5.45, 78), (-3.3, 8.2, 45)):
        def ramp():
            for s in (-1, 1):
                part.quad([(s * 0.28, -0.6, 0.0), (s * 0.28, 0.6, 0.0), (s * 0.10, 0.6, 0.07), (s * 0.10, -0.6, 0.07)], "Accent", normal=(s * 0.3, 0, 1))
            part.box((0, 0, 0.05), (0.20, 1.2, 0.05), "Dark")
        put(part, x, y, D, yaw, ramp)
    put(part, 9.0, 4.0, D, 0, lambda: R.flag(part, 8.0, "Livery"))
    for x, y in ((7.0, -12.0), (13.2, -11.5), (13.5, -3.2), (6.8, -3.6)):
        truck.cone(part, x, y)


# --- A sala e o prédio do nível 2, e a reforma do 3 ------------------------------------------------------------------------------

def historic_room(part, level):
    """A sala de controle clássica: três fileiras em degraus diante dos telões, vistas pela janela da fachada."""
    rng = seeded("sala")
    modern = level == 3
    x0, x1, y0, y1 = P.solid("Sala")
    h = D + P.ROOM_H
    # fundo e laterais por fora aparecem acima das alas; por dentro, forro escuro com ripas
    span(part, x0, x0 + 0.5, y0, y1, D, h, "Concrete" if not modern else "Body")
    for y, s in ((y0, 1), (y1, -1)):
        span(part, x0, x1, y, y + s * 0.5, D, h, "Concrete" if not modern else "Body")
        span(part, x0 + 0.5, x1 - 0.6, y + s * 0.5, y + s * 0.56, D, h, "Dark")
        for k in range(44):
            part.box((x0 + 0.9 + k * 0.42, y + s * 0.60, D + 5.6), (0.14, 0.10, 8.4), "Wood" if not modern else "Livery2")
    span(part, x0 + 0.5, x0 + 0.58, y0 + 0.5, y1 - 0.5, D, h, "Dark")
    span(part, x0 + 0.5, x1 - 0.5, y0 + 0.5, y1 - 0.5, D + 0.0, D + 0.12, "Livery2")
    # degraus: quatro patamares que sobem para a janela
    edges = (-11.3, -7.7, -4.1, x1 - 0.6)
    for k, xa in enumerate(edges[:-1]):
        z = D + 0.12 + 0.42 * (k + 1)
        span(part, xa, x1 - 0.6, y0 + 0.6, y1 - 0.6, D + 0.12, z, "Livery2")
        part.box((xa + 0.02, 0.0, z + 0.004), (0.06, y1 - y0 - 1.4, 0.012), "LightPanel" if modern else "Accent")
        for yc in (-12.1, 0.0, 12.1):
            span(part, xa - 0.32, xa, yc - 0.7, yc + 0.7, z - 0.42, z - 0.21, "Livery2")
    for k, x in enumerate((-13.6, -9.9, -6.3)):
        z = D + 0.12 + 0.42 * k
        for j in range(10):     # dois blocos de cinco, com o corredor no meio
            y = (1 if j > 4 else -1) * (1.75 + (j % 5) * 1.95)
            put(part, x, y, z, 0, lambda: R.console(part, rng, modern=modern, w=1.86))
    # galeria do diretor, no alto, com guarda-corpo
    zg = D + 0.12 + 0.42 * 3
    rail(part, (-3.6, y0 + 1.2, zg), (-3.6, -7.5, zg), "Metal")
    rail(part, (-3.6, 7.5, zg), (-3.6, y1 - 1.2, zg), "Metal")
    for j in (-1, 1):
        put(part, -2.9, j * 4.4, zg, 0, lambda: R.console(part, rng, modern=modern))
    # telões
    zs = D + 2.7
    frames = ((-11.6, -5.9, "ascent"), (-5.6, 5.6, "map"), (5.9, 11.6, "launch"))
    for a, b, kind in frames:
        span(part, x0 + 0.58, x0 + 0.95, -b - 0.12, -a + 0.12, zs - 0.12, zs + 6.12, "Dark")
        part.transformed(Matrix.Translation((x0 + 0.96, 0, zs)), lambda: R.screen(part, R.flat(), a, b, 0.0, 6.0, kind, rng, w=0.06))
    for k in range(7):      # relógios dos fusos, sobre os telões
        y = -9.0 + k * 3.0
        part.box((x0 + 0.72, y, D + 9.35), (0.2, 1.9, 0.62), "Dark")
        f = lambda u, v, off=0.0, yy=y: Vector((x0 + 0.83 + off, yy - u, D + 9.35 + v))  # noqa: E731
        for j in range(4):
            u = -0.62 + j * 0.36 + (0.12 if j > 1 else 0.0)
            # fusos de uma em uma hora, com os mesmos minutos
            digit = f"{(9 + k) % 24:02d}42"[j]
            segs = {"0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd", "9": "abcdfg"}[digit]
            for sname, (ua, va, ub, vb) in {"a": (0, .2, .2, .2), "b": (.2, 0, .2, .2), "c": (.2, -.2, .2, 0), "d": (0, -.2, .2, -.2), "e": (0, -.2, 0, 0), "f": (0, 0, 0, .2), "g": (0, 0, .2, 0)}.items():
                if sname in segs:
                    R.line(part, f, [(u + ua, va), (u + ub, vb)], 0.04, "ScreenWarm")
    # teto: forro com luminárias em linha
    span(part, x0 + 0.5, x1 - 0.5, y0 + 0.5, y1 - 0.5, h - 0.35, h - 0.2, "Livery2")
    for k in range(6):
        for j in range(3):
            xa = -15.0 + j * 4.6
            part.box((xa + 1.8, -10.0 + k * 4.0, h - 0.38), (3.0, 0.22, 0.06), "Metal")
            part.box((xa + 1.8, -10.0 + k * 4.0, h - 0.415), (2.9, 0.16, 0.01), "LightPanel")
    # a janela da fachada
    n = 12
    sill = D + 1.1
    span(part, x1 - 0.5, x1, y0, y1, D, sill, "Concrete" if not modern else "Body")
    span(part, x1 - 0.5, x1, y0, y1, h - 1.0, h, "Concrete" if not modern else "Body")
    for k in range(n + 1):
        y = y0 + (y1 - y0) * k / n
        if modern:
            part.box((x1 - 0.2, y, (sill + h - 1.0) / 2), (0.14, 0.07, h - 1.0 - sill), "Metal")
            if k % 2 == 0:
                part.box((x1 + 0.45, y, D + 5.2), (0.9, 0.06, 9.6), "Glass")
        else:
            part.box((x1 - 0.2, y, (sill + h - 1.0) / 2), (0.16, 0.12, h - 1.0 - sill), "Metal")
            if k % 2 == 0:      # pilares-brise de concreto, afilados
                part.beam((x1 + 0.45, y, D), (x1 + 0.60, y, h + 0.2), 0.34, "Concrete", height=0.9, up=(1, 0, 0))
    for z in ((sill, D + 4.0, D + 6.8) if not modern else (sill, D + 6.0)):
        part.box((x1 - 0.2, 0.0, z), (0.18, y1 - y0, 0.10), "Metal")
    # cobertura: laje em balanço, letreiro, dutos e a antena
    slot = "Concrete" if not modern else "Body"
    span(part, x0 - 0.4, x1 + 1.3, y0 - 0.6, y1 + 0.6, h, h + 0.55, slot)
    span(part, x1 + 1.28, x1 + 1.36, y0 - 0.62, y1 + 0.62, h + 0.02, h + 0.53, "Livery")
    for y in (y0 - 0.6, y1 + 0.6):
        span(part, x0 - 0.4, x1 + 1.3, y - 0.12, y + 0.12, h + 0.55, h + 1.0, slot)
    span(part, x0 - 0.4, x0 - 0.16, y0 - 0.6, y1 + 0.6, h + 0.55, h + 1.0, slot)
    for k in range(9):
        part.beam((x1 + 0.9, -8.8 + k * 2.2, h + 0.55), (x1 + 0.9, -8.8 + k * 2.2, h + 0.86), 0.05, "Metal")
    R.sign(part, "CONTROLE DE MISSÃO", x1 + 0.9, 0.0, h + 1.40, 1.75, "Livery", depth=0.22)
    station_dish(part, -13.0, 5.0, h + 0.55, 3.0, 25, 42, 2.4)
    for k in range(3):
        R.rounded(part, -14.0 + k * 3.6, -9.0, 1.2, 1.5, 0.15, h + 0.55, h + 2.1, "Body", bevel=0.08)
        part.lathe([(0.85, h + 2.1), (0.85, h + 2.3), (0.78, h + 2.3), (0.78, h + 2.16), (0.0, h + 2.16)], "Dark", 32, offset=(-14.0 + k * 3.6, -9.0))
        for j in range(5):
            m = Matrix.Translation((-14.0 + k * 3.6, -9.0, h + 2.22)) @ Matrix.Rotation(2 * math.pi * j / 5 + k, 4, "Z") @ Matrix.Translation((0.4, 0, 0)) @ Matrix.Rotation(0.4, 4, "X")
            part.box_matrix(m @ Matrix.Diagonal((0.68, 0.2, 0.02, 1.0)), "Metal")
    S.pipe(part, [(-14.0, -7.4, h + 1.3), (-14.0, -4.0, h + 1.3), (-8.0, -4.0, h + 1.3), (-8.0, -4.0, h + 0.5)], 0.35, "Metal")


def wing(part, name, level, entrance):
    """Ala de escritórios de dois andares. No nível 2, concreto com brises; no 3, pele branca de lâminas."""
    rng = seeded(name)
    x0, x1, y0, y1 = P.solid(name)
    fh, floors = 3.7, 2
    h = D + fh * floors
    modern = level == 3
    frame = "Body" if modern else "Concrete"
    span(part, x0 + 0.5, x1 - 0.9, y0 + 0.02, y1 - 0.02, D, h, "Dark")
    for f in range(floors + 1):
        z = D + f * fh
        span(part, x0, x1, y0, y1, z - (0.25 if f else 0.0), z + (0.20 if f < floors else 0.45), frame)
    outer = y1 if entrance else y0
    out = 1 if entrance else -1
    for f in range(floors):
        z0, z1 = D + f * fh + 0.2, D + (f + 1) * fh - 0.25
        span(part, x1 - 0.92, x1 - 0.86, y0 + 0.3, y1 - 0.3, z0, z1, "Glass")
        span(part, x0 + 0.44, x0 + 0.52, y0 + 0.3, y1 - 0.3, z0, z1, "Glass")
        span(part, x0 + 0.8, x1 - 1.2, outer - out * 0.10, outer - out * 0.02, z0 + 0.7, z1, "Glass")
        # persianas e luzes acesas em algumas salas
        for k in range(8):
            ya, yb = y0 + 0.4 + k * (y1 - y0 - 0.8) / 8, y0 + 0.4 + (k + 1) * (y1 - y0 - 0.8) / 8 - 0.12
            if rng.random() < 0.45:
                for j in range(rng.randint(5, 16)):
                    part.box((x1 - 0.85, (ya + yb) / 2, z1 - 0.06 - j * 0.12), (0.012, yb - ya, 0.07), "Body")
            part.box((x1 - 0.84, yb + 0.06, (z0 + z1) / 2), (0.10, 0.07, z1 - z0), "Metal")
        part.box((x1 - 0.84, (y0 + y1) / 2, z0 + 1.0), (0.10, y1 - y0 - 0.6, 0.06), "Metal")
    count = 13 if not modern else 30
    skip = (y1 - 6.4, y1 - 2.0) if entrance else (0, 0)
    for k in range(count + 1):
        y = y0 + 0.15 + (y1 - y0 - 0.3) * k / count
        low = D + fh + 0.1 if skip[0] < y < skip[1] else D + 0.2
        if modern:
            d = 0.30 + 0.28 * (0.5 + 0.5 * math.sin(k * 0.45))
            part.box((x1 - 0.15 + d / 2, y, (low + h) / 2), (d, 0.06, h - low), "Body")
        else:
            part.box((x1 - 0.28, y, (low + h) / 2), (0.62, 0.12, h - low), "Concrete")
    span(part, x1 - 0.02, x1 + (0.35 if modern else 0.06), y0, y1, h - 0.30, h + 0.48, "Livery")
    # cobertura
    for y in (y0 + 0.1, y1 - 0.1):
        span(part, x0, x1, y - 0.1, y + 0.1, h + 0.45, h + 0.95, frame)
    if modern:
        solar(part, x0 + 1.0, x1 - 1.5, y0 + 1.0, y1 - 1.0, h + 0.55, 6, 12, tilt=0.5)
    else:
        for k in range(3):
            R.rounded(part, x0 + 4.0 + k * 3.8, (y0 + y1) / 2 + rng.uniform(-3, 3), 0.9, 0.7, 0.08, h + 0.45, h + 1.5, "Metal", bevel=0.05)
        part.tube((x0 + 2.0, y0 + 2.5, h + 0.45), (x0 + 2.0, y0 + 2.5, h + 4.5), 0.03, "Metal", 10)
        yagi(part, aimed(x0 + 2.0, y0 + 2.5, h + 4.3, 40, 15), 1.6, 8)
    if entrance:
        ye = y1 - 4.2
        span(part, x1 - 0.9, x1 - 0.8, ye - 2.1, ye + 2.1, D + 0.2, D + 3.3, "Glass")
        for k in range(5):
            part.box((x1 - 0.78, ye - 2.1 + k * 1.05, D + 1.75), (0.08, 0.07, 3.1), "Metal")
        for s in (-1, 1):
            part.tube((x1 - 0.70, ye + s * 0.12, D + 0.9), (x1 - 0.70, ye + s * 0.12, D + 1.7), 0.02, "Metal", 10, caps=True)
        R.rounded(part, x1 + 1.4, ye, 2.3, 2.9, 0.4, D + 3.35, D + 3.62, "Livery", bevel=0.06)
        part.box((x1 + 1.4, ye, D + 3.335), (3.0, 0.2, 0.02), "LightPanel")
        for s in (-1, 1):
            part.lathe([(0.10, D), (0.10, D + 3.35)], "Metal", 20, offset=(x1 + 3.0, ye + s * 2.3))
            R.rounded(part, x1 + 1.2, ye + s * 3.4, 0.45, 0.45, 0.08, D, D + 0.65, "Concrete", bevel=0.05)
            shrub(part, x1 + 1.2, ye + s * 3.4, D + 0.62, 0.55, rng)
        for k in range(2):
            span(part, x1 - 0.9, x1 + 1.0 - k * 0.45, ye - 2.6, ye + 2.6, D + k * 0.1, D + (k + 1) * 0.1, "Concrete")


def bounds_of(where):
    """O retângulo de um nome das medidas, ou o próprio retângulo, para outras construções."""
    return P.solid(where) if isinstance(where, str) else where


def shrub(part, x, y, z, r, rng, count=420):
    """Arbusto redondo."""
    for _ in range(count):
        v = Vector((rng.gauss(0, 1), rng.gauss(0, 1), abs(rng.gauss(0, 1)))).normalized()
        R.leaf(part, (x + v.x * r * 0.8, y + v.y * r * 0.8, z + v.z * r), (v + Vector((0, 0, 0.2))) * 0.16, 0.05, rng, max(0, rng.gauss(0.08, 0.1)))


def parked(part, spots, rng, canopy=False):
    """Carros nas vagas: (x da traseira, y, giro)."""
    kinds = ("hatch", "suv", "hatch", "hatch", "suv")
    slots = ("GlossWhite", "GlossSilver", "GlossBlack", "GlossRed", "GlossSilver", "Livery", "GlossBlue", "GlossWhite")
    for k, (x, y, yaw) in enumerate(spots):
        put(part, x, y, D + 0.01, yaw + rng.uniform(-1.5, 1.5), lambda: car.car(part, kinds[(k * 3 + 1) % 5], slots[(k * 3 + 1) % 8]))


def parking(part, name, rng, covered, vans=0):
    """Estacionamento com as vagas em 90°, de frente uma para a outra; `covered` põe uma cobertura solar."""
    x0, x1, y0, y1 = bounds_of(name)
    part.quad([(x0, y0, D + 0.006), (x1, y0, D + 0.006), (x1, y1, D + 0.006), (x0, y1, D + 0.006)], "Dark", normal=(0, 0, 1))
    n = int((x1 - x0 - 2.0) / 2.8)
    spots = []
    for side, yb in ((1, y0 + 0.6), (-1, y1 - 0.6)):
        for k in range(n + 1):
            x = x0 + 1.0 + k * 2.8
            part.quad([(x - 0.06, yb, D + 0.012), (x + 0.06, yb, D + 0.012), (x + 0.06, yb + side * 5.4, D + 0.012), (x - 0.06, yb + side * 5.4, D + 0.012)], "Body", normal=(0, 0, 1))
            if k < n:
                part.box((x + 1.4, yb + side * 0.5, D + 0.06), (1.7, 0.18, 0.12), "Concrete")
                if rng.random() < 0.62:
                    spots.append((x + 1.4, yb + side * 5.1, -90 * side))
    for k in range(vans):
        x, y, yaw = spots.pop(0)
        put(part, x, y + 0.9, D + 0.01, yaw, lambda: car.van(part))
    parked(part, spots, rng)
    if covered:
        for side, yb in ((1, y0 + 0.6), (-1, y1 - 0.6)):
            zc = D + 3.0
            for k in range(5):
                x = x0 + 2.4 + (x1 - x0 - 4.8) * k / 4
                part.beam((x, yb + side * 0.1, D), (x, yb + side * 1.2, zc), 0.22, "Body", height=0.34, up=(0, 1, 0))
                part.beam((x, yb - side * 0.3, zc - 0.15), (x, yb + side * 5.6, zc + 0.25), 0.16, "Body", height=0.26)
            for i in range(round((x1 - x0) / 1.7)):
                xa = x0 + 0.1 + i * 1.7
                for j in range(5):
                    ya, yb2 = yb + side * (-0.3 + j * 1.18), yb + side * (-0.3 + (j + 1) * 1.18 - 0.05)
                    za, zb = zc + 0.02 + 0.4 * j / 5 + 0.06, zc + 0.02 + 0.4 * (j + 1) / 5 + 0.06
                    q = [(xa, ya, za), (xa + 1.65, ya, za), (xa + 1.65, yb2, zb), (xa, yb2, zb)]
                    part.quad(q, "Solar", normal=(0, -0.05 * side, 1))
                    part.quad([(a, b, c - 0.04) for a, b, c in q], "Metal", normal=(0, 0, -1))


def garden_classic(part):
    """O jardim do nível 2: gramado com caminho em cruz, árvores, bancos e as três bandeiras."""
    rng = seeded("jardim")
    x0, x1, y0, y1 = P.solid("Jardim")
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    path = lambda x, y: abs(x - cx) < 1.3 or abs(y - cy) < 1.3 or math.hypot(x - cx, y - cy) < 4.2  # noqa: E731
    R.lawn(part, x0, x1, y0, y1, D, rng, hole=path)
    for k in range(6):
        a = math.radians(30 + 60 * k)
        put(part, cx + 3.3 * math.cos(a), cy + 3.3 * math.sin(a), D, math.degrees(a) + 180, lambda: R.bench(part))
    for dx, dy in ((-9, -8.5), (9, -8), (-8.5, 8.5), (9.5, 9), (-10.5, 3.6), (10.5, -3.4)):
        put(part, cx + dx, cy + dy, D, rng.uniform(0, 360), lambda: R.tree(part, rng, rng.uniform(5.5, 7.5), rng.uniform(2.3, 3.0)))
    part.lathe([(1.5, D), (1.5, D + 0.5), (1.3, D + 0.5), (1.3, D + 0.35), (0.0, D + 0.35)], "Concrete", 48, offset=(cx, cy), smooth=False)
    shrub(part, cx, cy, D + 0.35, 1.2, rng, 1300)
    for s in (-1, 1):
        put(part, cx + s * 5.5, cy - s * 2.2, D, 0, lambda: R.lamp_post(part))


# --- Nível 3 ---------------------------------------------------------------------------------------------------------------------

def drum_room(part, index):
    """Sala redonda: telão curvo de 26 m, três fileiras em arco e a galeria, abertas para a frente."""
    cx, cy = P.DRUMS[index]
    rng = seeded(f"redonda{index}")
    r, h = P.DRUM_R, D + P.DRUM_H
    o = (cx, cy)
    rad = math.radians
    back = dict(theta0=rad(78), theta1=rad(282), offset=o)
    # embasamento e piso
    part.lathe([(r + 1.6, D), (r + 1.6, D + 0.12), (r + 1.0, D + 0.12), (r + 1.0, D + 0.24), (0.0, D + 0.24)], "Concrete", 96, offset=o, smooth=False)
    part.lathe([(r - 0.3, D + 0.26), (0.0, D + 0.26)], "Livery2", 96, offset=o)
    z0 = D + 0.26
    # parede de trás, por fora em painéis e por dentro escura
    part.lathe([(r, D + 0.24), (r, h)], "Body", 120, **back)
    part.lathe([(r - 0.35, h), (r - 0.35, z0)], "Dark", 120, **back)
    for k in range(18):
        a = rad(78 + 204 * k / 17)
        part.box((cx + (r + 0.005) * math.cos(a), cy + (r + 0.005) * math.sin(a), (D + h) / 2), (0.03, 0.05, h - D - 0.3), "Dark", rotation_z=a)
    for z, zt in ((D + 3.2, D + 4.6), (D + 7.4, D + 8.8)):
        part.lathe([(r + 0.02, z), (r + 0.02, zt)], "Glass", 120, theta0=rad(92), theta1=rad(140), offset=o)
        part.lathe([(r + 0.02, z), (r + 0.02, zt)], "Glass", 120, theta0=rad(220), theta1=rad(268), offset=o)
    for a in (78, 282):
        c, s = math.cos(rad(a)), math.sin(rad(a))
        part.box((cx + (r - 0.15) * c, cy + (r - 0.15) * s, (D + h) / 2), (0.7, 0.45, h - D), "Livery", rotation_z=rad(a))
    # telão curvo, em três janelas
    rl, zs, hs = 12.9, z0 + 2.2, 7.4
    part.lathe([(rl + 0.25, zs - 0.15), (rl + 0.25, zs + hs + 0.15), (rl + 0.01, zs + hs + 0.15), (rl + 0.01, zs - 0.15), (rl + 0.25, zs - 0.15)], "Dark", 160,
               theta0=rad(121), theta1=rad(239), offset=o, smooth=False)

    def led(u, v, off=0.0):
        a = math.pi + u / rl
        return Vector((cx + (rl - off) * math.cos(a), cy + (rl - off) * math.sin(a), zs + v))

    kinds = ("orbit", "map", "ascent") if index else ("launch", "map", "orbit")
    for (a, b), kind in zip(((-13.0, -6.7), (-6.5, 6.5), (6.7, 13.0)), kinds):
        R.screen(part, led, a, b, 0.0, hs, kind, rng, w=0.07, segs=72)
    # patamares e consoles em arco
    qx = cx - 9.0
    q = (qx, cy)
    reach = lambda rr: math.acos(max(-1.0, min(1.0, (rr * rr + 81.0 - (r - 1.0) ** 2) / (18.0 * rr)))) * 0.97  # noqa: E731
    rows = (7.0, 10.3, 13.6)
    for k, rr in enumerate(rows + (16.8,)):
        z = z0 + 0.45 * k
        ra, rb = rr - 1.25, min(rr + 2.05, 22.0)
        if k:
            amax = min(reach(rb), reach(ra))
            part.lathe([(ra, z0), (rb, z0), (rb, z), (ra, z), (ra, z0)], "Livery2", 160, theta0=-amax, theta1=amax, offset=q, smooth=False)
            part.lathe([(ra - 0.005, z - 0.04), (ra - 0.005, z - 0.09)], "LightPanel", 160, theta0=-amax * 0.98, theta1=amax * 0.98, offset=q)
        if k < 3:
            amax = reach(rr + 1.3) * 0.86
            n = int(2 * amax * rr / 1.95)
            for j in range(n):
                a = amax * (2 * (j + 0.5) / n - 1) if n > 1 else 0.0
                put(part, qx + rr * math.cos(a), cy + rr * math.sin(a), z, math.degrees(a), lambda: R.console(part, rng, modern=True))
    amax = reach(16.0) * 0.9
    for k in range(13):     # guarda-corpo da galeria
        a = amax * (2 * k / 12 - 1)
        px, py = qx + 15.7 * math.cos(a), cy + 15.7 * math.sin(a)
        part.box((px, py, z0 + 1.35 + 0.5), (0.05, 0.05, 1.0), "Metal")
    part.lathe([(15.67, z0 + 2.35), (15.73, z0 + 2.35), (15.73, z0 + 2.40), (15.67, z0 + 2.40), (15.67, z0 + 2.35)], "Metal", 160, theta0=-amax, theta1=amax, offset=q, smooth=False)
    # frente: caixilhos finos e lâminas de vidro por fora
    for k in range(20):
        a = rad(-76 + 8 * k)
        c, s = math.cos(a), math.sin(a)
        part.box((cx + (r - 0.15) * c, cy + (r - 0.15) * s, (D + 0.24 + h) / 2), (0.16, 0.07, h - D - 0.24), "Metal", rotation_z=a)
        if k % 2:
            part.box((cx + (r + 0.45) * c, cy + (r + 0.45) * s, (D + 0.4 + h) / 2), (0.75, 0.05, h - D - 0.4), "Glass", rotation_z=a)
    for z in (D + 0.45, D + 1.35, D + 6.2):
        part.lathe([(r - 0.10, z), (r - 0.10, z + 0.08), (r - 0.22, z + 0.08), (r - 0.22, z), (r - 0.10, z)], "Metal", 120, theta0=rad(-78), theta1=rad(78), offset=o, smooth=False)
    # teto: anéis de luz por dentro; por fora, a aba, o jardim e um anel que flutua
    part.lathe([(0.0, h - 0.3), (r - 0.2, h - 0.3)], "Livery2", 96, offset=o)
    for a, b in ((3.4, 3.75), (7.0, 7.35), (10.6, 10.95)):
        part.lathe([(a, h - 0.40), (b, h - 0.40)], "LightPanel", 96, offset=o)
        part.lathe([(b, h - 0.41), (b + 0.06, h - 0.41), (b + 0.06, h - 0.3)], "Metal", 96, offset=o, smooth=False)
        part.lathe([(a - 0.06, h - 0.3), (a - 0.06, h - 0.41), (a, h - 0.41)], "Metal", 96, offset=o, smooth=False)
    rr = r + 2.6
    part.lathe([(r - 0.4, h), (rr - 0.3, h + 0.25)], "Body", 128, offset=o)
    part.lathe([(rr - 0.3, h + 0.25), (rr, h + 0.40)], "Body", 128, offset=o)
    part.lathe([(rr, h + 0.40), (rr, h + 0.95)], "Livery", 128, offset=o)
    part.lathe([(rr, h + 0.95), (rr - 0.5, h + 0.95), (rr - 0.5, h + 0.7), (0.0, h + 0.7)], "Body", 128, offset=o, smooth=False)
    part.lathe([(r - 0.8, h + 0.74), (8.6, h + 0.74)], "Leaf", 64, offset=o, panel=0.1)
    for _ in range(5200):
        a, d = rng.uniform(0, 2 * math.pi), math.sqrt(rng.uniform(8.8 ** 2, (r - 1.0) ** 2))
        x, y = cx + d * math.cos(a), cy + d * math.sin(a)
        t, hh = rng.uniform(0, math.pi), rng.uniform(0.15, 0.45)
        dx, dy = 0.03 * math.cos(t), 0.03 * math.sin(t)
        part.ribbon([((x - dx, y - dy, h + 0.72), (x + dx, y + dy, h + 0.72)), ((x + dy * 3, y + dx * 3, h + 0.72 + hh),) * 2], "Leaf", panel=rng.uniform(0, 0.35))
    ring = [(7.9, h + 1.9), (8.5, h + 1.75), (8.5, h + 2.15), (7.9, h + 2.1), (7.9, h + 1.9)]
    part.lathe(ring, "Livery", 96, offset=o, smooth=False)
    part.lathe([(7.85, h + 0.7), (7.85, h + 1.7), (0.0, h + 3.4)], "Glass", 96, offset=o, smooth=False)
    for k in range(16):
        a = 2 * math.pi * k / 16
        c, s = math.cos(a), math.sin(a)
        part.beam((cx + 7.9 * c, cy + 7.9 * s, h + 1.72), (cx + 0.4 * c, cy + 0.4 * s, h + 3.40), 0.07, "Metal", height=0.12)
        part.box((cx + 8.2 * c, cy + 8.2 * s, h + 1.25), (0.10, 0.10, 1.1), "Metal")
    R.sign(part, ("SALA A", "SALA B")[index], cx + rr + 0.08, cy, h + 1.65, 1.35, "Livery", depth=0.2)


def arc_building(part):
    """Edifício em arco de quatro andares, que une as duas salas por trás: lajes brancas em balanço, vidro
    recuado e lâminas cujo espaçamento ondula."""
    cx, r0, r1, half, height = P.ARC
    o = (cx, 0.0)
    t0, t1 = math.radians(180 - half), math.radians(180 + half)
    kw = dict(theta0=t0, theta1=t1, offset=o)
    n = 420
    floors = 4
    fh = height / floors
    part.lathe([(r0 + 1.6, D), (r0 + 1.6, D + height)][::-1], "Glass", n, **kw)
    part.lathe([(r1 - 1.6, D), (r1 - 1.6, D + height)], "Glass", n, **kw)
    for f in range(floors + 1):
        z = D + f * fh
        a, b = (z, z + 0.3) if f == 0 else (z - 0.35, z + 0.25)
        e = 0.35 * math.sin(f * 1.4)
        prof = [(r0 + e, a), (r1 - e, a), (r1 - e, b), (r0 + e, b), (r0 + e, a)]
        part.lathe(prof, "Body", n, smooth=False, **kw)
        if f == floors:
            part.lathe([(r0 + e - 0.02, b), (r0 + e - 0.02, a)], "Livery", n, **kw)
            part.lathe([(r1 - e + 0.02, a), (r1 - e + 0.02, b)], "Livery", n, **kw)
        if 0 < f < floors:
            for rr in (r0 + e + 0.15, r1 - e - 0.15):       # peitoris
                part.lathe([(rr, b), (rr + 0.05, b), (rr + 0.05, b + 0.9), (rr, b + 0.9), (rr, b)], "Glass", n, smooth=False, **kw)
                part.lathe([(rr - 0.03, b + 0.9), (rr + 0.08, b + 0.9), (rr + 0.08, b + 0.96), (rr - 0.03, b + 0.96), (rr - 0.03, b + 0.9)], "Metal", n, smooth=False, **kw)
    # lâminas
    a = t0 + 0.004
    k = 0
    while a < t1:
        c, s = math.cos(a), math.sin(a)
        for rr, sg in ((r0 + 0.75, 1), (r1 - 0.75, -1)):
            part.box((cx + rr * c, rr * s, D + height / 2), (0.55, 0.07, height), "Body" if k % 7 else "Livery2", rotation_z=a)
        a += (0.010 + 0.007 * math.sin(k * 0.21)) * 1.15
        k += 1
    for t in (t0, t1):      # as pontas
        c, s = math.cos(t), math.sin(t)
        rm = (r0 + r1) / 2
        part.box((cx + rm * c, rm * s, D + height / 2), (r1 - r0 - 1.0, 0.5, height), "Body", rotation_z=t)
        part.box((cx + rm * c, rm * s, D + height / 2), (2.6, 0.62, height - 2.0), "Glass", rotation_z=t)
    # salas com luz, atrás do vidro de dentro
    rng = seeded("arco")
    for f in range(floors):
        for j in range(46):
            if rng.random() < 0.38:
                a = t0 + (t1 - t0) * (j + 0.5) / 46
                rr = r0 + 1.57
                z = D + f * fh + fh - 0.75
                part.box((cx + rr * math.cos(a), rr * math.sin(a), z), (0.02, 1.7, 0.10), "LightPanel", rotation_z=a)
    # cobertura: painéis solares, casas de máquinas e um caminho verde
    zt = D + height + 0.25
    m = 60
    for j in range(m):
        a = t0 + (t1 - t0) * (j + 0.5) / m
        c, s = math.cos(a), math.sin(a)
        if j % 12 == 6:
            part.box((cx + (r0 + 7.5) * c, (r0 + 7.5) * s, zt + 1.1), (6.0, 1.9, 2.2), "Body", rotation_z=a)
            part.box((cx + (r0 + 7.5) * c, (r0 + 7.5) * s, zt + 1.6), (6.1, 1.5, 0.6), "Dark", rotation_z=a)
            continue
        for i in range(5):
            rr = r0 + 2.6 + i * 2.15
            mm = Matrix.Translation((cx + rr * c, rr * s, zt + 0.42)) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Rotation(math.radians(12), 4, "Y")
            part.box_matrix(mm @ Matrix.Diagonal((1.9, rr * (t1 - t0) / m - 0.15, 0.05, 1.0)), "Solar")
            part.box_matrix(mm @ Matrix.Translation((0, 0, -0.035)) @ Matrix.Diagonal((1.95, rr * (t1 - t0) / m - 0.10, 0.03, 1.0)), "Metal")
    # passarela até o prédio central
    xa, xb = cx - r0 - 0.2, -20.0
    z = D + 4.25
    span(part, xa, xb, -1.9, 1.9, z - 0.3, z, "Body")
    span(part, xa, xb, -2.2, 2.2, z + 2.9, z + 3.2, "Livery")
    for s in (-1, 1):
        span(part, xa, xb, s * 1.85, s * 1.9, z, z + 2.9, "Glass")
        n2 = 12
        for j in range(n2 + 1):
            x = xa + (xb - xa) * j / n2
            part.box((x, s * 1.95, z + 1.45), (0.08, 0.12, 2.9), "Metal")
    part.beam(((xa + xb) / 2, 0, D), ((xa + xb) / 2, 0, z - 0.3), 0.7, "Concrete", height=1.4)


def deck_tower(part):
    """Torre de observação: fuste afilado, elevador panorâmico, o disco envidraçado e a antena."""
    x, y, top = P.DECK_TOWER
    o = (x, y)
    part.lathe([(5.5, D), (5.5, D + 0.5), (4.6, D + 0.5), (4.6, D + 0.9), (0.0, D + 0.9)], "Concrete", 72, offset=o, smooth=False)
    shaft = [(3.6 - 1.9 * (t ** 0.6), D + 0.9 + 37.5 * t) for t in (k / 24 for k in range(25))]
    part.lathe(shaft, "Body", 72, offset=o)
    for k in range(6):
        a = 2 * math.pi * k / 6 + 0.52
        for (ra, za), (rb, zb) in zip(shaft, shaft[1:]):
            part.beam((x + (ra + 0.04) * math.cos(a), y + (ra + 0.04) * math.sin(a), za), (x + (rb + 0.04) * math.cos(a), y + (rb + 0.04) * math.sin(a), zb), 0.22, "Livery", height=0.22)
    part.box((x + 2.9, y, D + 20.0), (1.3, 1.9, 38.0), "Glass")
    for k in range(19):
        part.box((x + 2.9, y, D + 1.4 + k * 2.05), (1.38, 1.98, 0.10), "Metal")
    z = D + 38.0
    part.lathe([(1.7, z - 2.6), (3.2, z - 1.6), (6.2, z - 0.4), (7.4, z + 0.2)], "Body", 96, offset=o)
    part.lathe([(7.4, z + 0.2), (7.6, z + 0.5), (7.6, z + 0.9), (7.3, z + 1.1)], "Livery", 96, offset=o)
    part.lathe([(7.2, z + 1.1), (7.9, z + 4.0)], "Glass", 96, offset=o)
    for k in range(36):
        a = 2 * math.pi * k / 36
        c, s = math.cos(a), math.sin(a)
        part.beam((x + 7.24 * c, y + 7.24 * s, z + 1.1), (x + 7.95 * c, y + 7.95 * s, z + 4.0), 0.07, "Metal", height=0.12)
    part.lathe([(7.9, z + 4.0), (8.3, z + 4.1), (8.3, z + 4.5), (6.5, z + 5.1), (3.0, z + 5.6), (0.0, z + 5.7)], "Body", 96, offset=o)
    part.lathe([(8.32, z + 4.15), (8.32, z + 4.45)], "LightPanel", 96, offset=o)
    part.lathe([(2.4, z + 5.6), (2.2, z + 7.2), (1.2, z + 7.6), (0.0, z + 7.6)], "Livery2", 48, offset=o, smooth=False)
    part.lathe([(0.5, z + 7.6), (0.28, z + 13.0), (0.12, top - 0.5), (0.0, top - 0.5)], "Accent", 18, offset=o)
    part.lathe([(0.0, top - 0.5), (0.2, top - 0.5), (0.2, top - 0.1), (0.0, top)], "Lamp", 16, offset=o)
    for k in range(4):
        a = 2 * math.pi * k / 4 + 0.4
        dish(part, aimed(x + 4.6 * math.cos(a), y + 4.6 * math.sin(a), z + 6.2, math.degrees(a), 30), 0.8)


def monument(part):
    """Espelho d'água com o monumento: um foguete branco sobre uma curva de aço, e os caminhos de pedra."""
    x0, x1, y0, y1 = P.solid("Espelho")
    cx, cy = (x0 + x1) / 2, 0.0
    for a, b, c, d in ((x0, x1, y0, y0 + 0.5), (x0, x1, y1 - 0.5, y1), (x0, x0 + 0.5, y0, y1), (x1 - 0.5, x1, y0, y1)):
        span(part, a, b, c, d, D, D + 0.45, "Concrete")
    part.quad([(x0 + 0.5, y0 + 0.5, D + 0.28), (x1 - 0.5, y0 + 0.5, D + 0.28), (x1 - 0.5, y1 - 0.5, D + 0.28), (x0 + 0.5, y1 - 0.5, D + 0.28)], "Glass", normal=(0, 0, 1))
    for k in range(11):
        for s in (-1, 1):
            R.rounded(part, x0 + 2.0 + k * 2.8, s * 8.5, 1.15, 0.8, 0.1, D + 0.1, D + 0.42, "Concrete", bevel=0.03)
    part.lathe([(3.4, D + 0.1), (3.4, D + 0.6), (2.8, D + 0.6), (2.8, D + 0.95), (0.0, D + 0.95)], "Concrete", 64, offset=(cx, cy), smooth=False)
    # a curva de subida, em aço, e o foguete na ponta
    curve = [Vector((cx + 1.6 - 5.5 * t ** 2.2, 0.0, D + 0.95 + 8.5 * t)) for t in (k / 20 for k in range(21))]
    for s in (-1, 1):
        part.sweep([(p.x, s * (0.9 - 0.75 * k / 20), p.z) for k, p in enumerate(curve)], [0.24 - 0.12 * k / 20 for k in range(21)], "Metal", sides=14, cap=True)
    d = (curve[-1] - curve[-2]).normalized()
    m = Matrix.Translation(curve[-1]) @ Vector((0, 0, 1)).rotation_difference(d).to_matrix().to_4x4()

    def rocket():
        part.lathe([(0.0, 0.0), (0.42, 0.0), (0.50, 0.15), (0.50, 5.6)], "Body", 40)
        part.lathe(artlib.ogive(0.50, 5.6, 1.9, 0.06), "Livery", 40)
        for a, b in ((1.1, 1.5), (4.4, 4.9)):
            part.lathe([(0.503, a), (0.503, b)], "Livery", 40)
        for k in range(9):
            a = 2 * math.pi * k / 8 if k < 8 else 0
            rr = 0.32 if k < 8 else 0.0
            part.lathe([(0.10, -0.30), (0.05, 0.0)], "Metal", 14, offset=(rr * math.cos(a), rr * math.sin(a)))
        for k in range(4):
            a = math.pi / 2 * k + math.pi / 4
            part.prism([(0.45, 0.0), (1.15, -0.35), (1.15, 0.35), (0.45, 1.6)], a, 0.06, "Accent")
    part.transformed(m, rocket)


def garden_modern(part, name, seed):
    """Jardim com a praça redonda, o caminho em S, canteiros, árvores e luminárias."""
    rng = seeded(seed)
    x0, x1, y0, y1 = P.solid(name)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2

    def path(x, y):
        bend = cy + 7.0 * math.sin((x - cx) * 0.16)
        return abs(y - bend) < 1.5 or math.hypot(x - cx, y - cy) < 5.6

    R.lawn(part, x0, x1, y0, y1, D, rng, density=20.0, hole=path)
    part.lathe([(5.4, D + 0.02), (0.0, D + 0.02)], "Livery2", 72, offset=(cx, cy))
    for rr in (1.9, 3.6, 5.3):
        part.lathe([(rr, D + 0.025), (rr - 0.12, D + 0.025)], "Livery", 72, offset=(cx, cy))
    part.lathe([(1.5, D), (1.65, D + 0.5), (1.4, D + 0.55), (1.3, D + 0.4), (0.0, D + 0.4)], "Concrete", 48, offset=(cx, cy), smooth=False)
    put(part, cx, cy, D + 0.3, 40, lambda: R.tree(part, rng, 8.5, 3.6, 4200))
    for k in range(6):
        a = math.radians(60 * k + 20)
        put(part, cx + 4.4 * math.cos(a), cy + 4.4 * math.sin(a), D, math.degrees(a) + 180, lambda: R.bench(part, 2.2))
    placed = []
    while len(placed) < 11:
        x, y = rng.uniform(x0 + 2.8, x1 - 2.8), rng.uniform(y0 + 2.8, y1 - 2.8)
        if path(x, y) or any(path(x + dx, y + dy) for dx in (-1, 1) for dy in (-1, 1)) or any(math.hypot(x - a, y - b) < 5.6 for a, b in placed) or math.hypot(x - cx, y - cy) < 9:
            continue
        placed.append((x, y))
        put(part, x, y, D, rng.uniform(0, 360), lambda: R.tree(part, rng, rng.uniform(5.5, 8.5), rng.uniform(2.3, 3.2)))
    for _ in range(16):
        x, y = rng.uniform(x0 + 1.5, x1 - 1.5), rng.uniform(y0 + 1.5, y1 - 1.5)
        if not any(path(x + dx, y + dy) for dx in (-0.9, 0, 0.9) for dy in (-0.9, 0, 0.9)):
            shrub(part, x, y, D + 0.05, rng.uniform(0.5, 0.95), rng, 380)
    for k in range(5):
        x = x0 + 3.0 + (x1 - x0 - 6.0) * k / 4
        y = cy + 7.0 * math.sin((x - cx) * 0.16) + 2.2
        if math.hypot(x - cx, y - cy) > 5.8:
            put(part, x, y, D, 0, lambda: R.lamp_post(part, 4.2))
    R.hedge(part, x0 + 0.4, x1 - 0.4, (y0 if cy < 0 else y1 - 1.1) + 0.1, (y0 if cy < 0 else y1 - 1.1) + 1.0, D, 1.0, rng)


def grove(part, name):
    """Bosque dos fundos, com um banco à sombra."""
    rng = seeded(str(name))
    x0, x1, y0, y1 = bounds_of(name)
    R.lawn(part, x0, x1, y0, y1, D, rng, density=14.0)
    placed = []
    while len(placed) < round((x1 - x0) * (y1 - y0) / 87.4):
        x, y = rng.uniform(x0 + 2.5, x1 - 2.5), rng.uniform(y0 + 2.5, y1 - 2.5)
        if all(math.hypot(x - a, y - b) > 5.2 for a, b in placed):
            placed.append((x, y))
            put(part, x, y, D, rng.uniform(0, 360), lambda: R.tree(part, rng, rng.uniform(6.0, 9.5), rng.uniform(2.5, 3.4)))
    for k in range(3):
        put(part, x1 + 0.9, y0 + (y1 - y0) * (k + 1) / 4, D, 0, lambda: R.bench(part))


def antenna_field(part):
    """Seis antenas iguais apontadas para o mesmo satélite, em duas fileiras."""
    x0, x1, y0, y1 = P.solid("CampoAntenas")
    for i in range(3):
        for j in range(2):
            x, y = x0 + 7.0 + i * 13.0, y0 + 6.5 + j * 13.0
            part.lathe([(3.2, D), (3.2, D + 0.2), (0.0, D + 0.2)], "Concrete", 40, offset=(x, y), smooth=False)
            station_dish(part, x, y, D + 0.2, 3.1, 28, 46, 2.6)
            R.rounded(part, x - 2.4, y - 2.2, 0.35, 0.5, 0.05, D + 0.2, D + 1.4, "Livery2", bevel=0.03)
    for a, b in (((x0, y0), (x1, y0)), ((x0, y1), (x1, y1)), ((x0, y0), (x0, y1)), ((x1, y0), (x1, y1))):
        n = round(math.dist(a, b) / 3.0)
        for k in range(n + 1):
            x, y = a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n
            part.tube((x, y, D), (x, y, D + 1.5), 0.03, "Metal", 8, caps=True)
        for z in (0.4, 0.8, 1.2, 1.48):
            part.beam((*a, D + z), (*b, D + z), 0.018, "Metal")


# --- Montagem por nível --------------------------------------------------------------------------------------------------------------

def build_level(level):
    part = artlib.Part(P.asset(level))
    B.slab(part, P.footprint(level), f"missao{level}")
    if level == 1:
        field_post(part)
        x, y, top = P.masts(1)[0]
        lattice_mast(part, x, y, top, w=0.18, guys=False)
    else:
        historic_room(part, level)
        wing(part, "AlaNorte", level, True)
        wing(part, "AlaSul", level, False)
    if level == 2:
        rng = seeded("patio")
        parking(part, "Estacionamento", rng, covered=False, vans=1)
        garden_classic(part)
        x, y, top = P.masts(2)[0]
        lattice_mast(part, x, y, top, w=0.55, guys=False)
        for k in range(3):
            put(part, 6.0, -4.0 + k * 4.0, D, 0, lambda: R.flag(part, 10.0, ("Livery", "Accent", "Livery")[k], phase=k * 1.3))
        for x, y in ((12.0, -8.0), (12.0, 6.0), (44.0, -22.0), (44.0, 21.0)):
            put(part, x, y, D, 0, lambda: R.lamp_post(part, 6.0))
        for a, b in ((-33.5, -22.5), (-21.0, -11.0)):
            R.hedge(part, 11.8, 12.7, a, b, D, 0.9, rng)
    if level == 3:
        for k in range(2):
            drum_room(part, k)
        arc_building(part)
        deck_tower(part)
        monument(part)
        garden_modern(part, "JardimNorte", "jardimN")
        garden_modern(part, "JardimSul", "jardimS")
        grove(part, "BosqueNorte")
        grove(part, "BosqueSul")
        parking(part, "Vagas", seeded("vagas"), covered=True, vans=1)
        antenna_field(part)
        for name, az in (("ParabolicaN", 30), ("ParabolicaS", 20)):
            x0, x1, y0, y1 = P.solid(name)
            x, y = (x0 + x1) / 2, (y0 + y1) / 2
            part.lathe([(7.5, D), (7.5, D + 0.4), (0.0, D + 0.4)], "Concrete", 64, offset=(x, y), smooth=False)
            station_dish(part, x, y, D + 0.4, 8.0, az, 44, 7.0)
        for k in range(5):
            put(part, 49.0, -8.0 + k * 4.0, D, 0, lambda: R.flag(part, 12.0, ("Livery", "Accent", "Livery2", "Accent", "Livery")[k], phase=k * 0.9))
        for s in (-1, 1):
            for k in range(6):
                put(part, 12.0 + k * 6.6, s * 16.2, D, 0, lambda: R.lamp_post(part, 5.0))
    check_rooms(part, level)
    m = K.FBX_MIRROR_Y
    obj = part.build(mirror_y=m)
    for bay in P.bays(level):
        artlib.socket(obj, f"{P.SOCKET_PREFIX}{bay.name}", (bay.x_engines, bay.y, bay.rocket.axis_z), m)
    for name, (loc, _) in P.logo_sockets(level).items():
        artlib.socket(obj, name, loc, m)
    return obj


def check_rooms(part, level):
    """O ponto de vista de cada sala está livre, e dele se vê o meio do telão."""
    part.bm.faces.ensure_lookup_table()
    from mathutils.bvhtree import BVHTree  # noqa: PLC0415
    tree = BVHTree.FromBMesh(part.bm)
    targets = {b: s for (b, s) in (("2", "Screen_2"), ("3A", "Screen_3A"), ("3B", "Screen_3B"))}
    for bay in P.bays(level):
        eye = Vector((bay.x_engines, bay.y, bay.rocket.axis_z))
        near = tree.find_nearest(eye)[3]
        msg = f"N{level} sala {bay.name}: folga {near:.2f} m"
        if near < 0.3:
            raise SystemExit(msg + ": ponto de vista dentro de alguma coisa")
        if bay.name in targets:
            goal = Vector(P.SCREENS[targets[bay.name]][2])
            d = goal - eye
            hit = tree.ray_cast(eye, d.normalized(), d.length - 0.3)
            if hit[0] is not None:
                raise SystemExit(f"{msg}; o telão está encoberto em {tuple(round(c, 2) for c in hit[0])}")
            msg += f", telão à vista a {d.length:.1f} m"
        print(msg)


# --- Revisão ---------------------------------------------------------------------------------------------------------------------------

def review(objs):
    shoot = B.review_scene(objs, sun_yaw=-35.0)
    shots = {
        1: [("N1", (23.0, -21.0, 13.5), (-0.6, -0.8, 0.8), 30), ("N1_posto", (-0.9, -5.4, 2.6), (-7.4, 0.6, 1.6), 22, 0.8), ("N1_van", (9.2, 5.2, 2.4), (1.6, 10.0, 1.5), 28, 0.3), ("N1_cafe", (6.4, -4.6, 2.0), (-1.2, 1.6, 1.4), 24, 0.4)],
        2: [("N2", (72.0, -58.0, 34.0), (6.0, -1.0, 3.0), 30), ("N2_fachada", (19.0, -7.5, 4.4), (-8.0, 0.6, 5.2), 22, 0.7), ("N2_sala", (-1.4, -9.5, 5.6), (-16.0, 2.0, 3.6), 20, 1.4),
            ("N2_patio", (36.5, -5.2, 2.3), (19.0, -12.5, 1.3), 26, 0.3), ("N2_carros", (30.5, -23.6, 1.7), (21.5, -31.5, 0.8), 28, 0.3)],
        3: [("N3", (150.0, -118.0, 84.0), (-8.0, -2.0, 4.0), 30), ("N3_sala", (4.5, 72.5, 6.6), (-13.0, 58.0, 4.4), 18, 1.2), ("N3_redonda", (25.0, 63.5, 4.0), (-4.0, 63.0, 6.2), 20, 0.7),
            ("N3_praca", (64.0, -17.0, 5.0), (0.0, 4.0, 9.0), 24, 0.2), ("N3_fundos", (-150.0, 70.0, 48.0), (-20.0, -4.0, 8.0), 28), ("N3_cima", (-9.0, 0.0, 360.0), (-9.0, 0.1, 0.0), 34)],
    }
    for o in objs:
        o.hide_render = False
        level = next(n for n in P.LEVELS if o.name == P.asset(n))
        for name, *view in shots[level]:
            shoot(OUT / f"review_mission_{name}.png", *view)
        o.hide_render = True


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    artlib.reset_scene()
    OUT.mkdir(parents=True, exist_ok=True)
    built = []
    for level in P.LEVELS:
        obj = build_level(level)
        built.append(obj)
        lo = [min(v.co[i] for v in obj.data.vertices) for i in range(3)]
        hi = [max(v.co[i] for v in obj.data.vertices) for i in range(3)]
        print(f"{obj.name:22s} tri={artlib.triangle_count(obj):8d}  slots={[m.name for m in obj.data.materials]}"
              f"  min={[round(c, 3) for c in lo]} max={[round(c, 3) for c in hi]}")
        if "--no-export" not in args:
            print("  ->", export(obj))
        for child in obj.children:
            child.name = f"{obj.name}:{child.name}"
    if "--review" in args:
        review(built)


if __name__ == "__main__":
    main()
