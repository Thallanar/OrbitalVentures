"""Gera o centro de P&D nos três níveis (SM_ResearchCenter_N1, _N2 e _N3) e exporta um FBX por nível em
Intermediate/Art/.

    blender -b -P Tools/Art/build_research.py               # só os FBX
    blender -b -P Tools/Art/build_research.py -- --review   # FBX e Intermediate/Art/Imagens/revisao/base/ped/review_research*.png

Cada nível é outra geração, e a garagem do começo fica nos três. Os objetos estão em props.py e lab_props.py. Como no
controle de missão, os vãos das salas à vista só têm caixilhos. Medidas em research_params.py; regras em
docs/Arte/ContratoDeModelagem.md, seção Centro de P&D.
"""

import math
import sys
from pathlib import Path

from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artlib  # noqa: E402
import build_hangar as B  # noqa: E402
import build_mission as M  # noqa: E402
import build_teststand as S  # noqa: E402
import car  # noqa: E402
import kestrel9_params as K  # noqa: E402
import lab_props as X  # noqa: E402
import props as R  # noqa: E402
import research_params as P  # noqa: E402
import truck  # noqa: E402
from build_depot import solar  # noqa: E402
from build_kestrel9 import export  # noqa: E402
from build_mission import seeded, shrub  # noqa: E402
from build_teststand import pipe, rail, span  # noqa: E402
from lab_props import solid_lathe  # noqa: E402

OUT = B.OUT
D = P.DECK_Z
put = R.put


# --- A garagem -----------------------------------------------------------------------------------------------------------

def clapboard(part, a, b, z0, top, out, slot, holes=()):
    """Parede de tábuas horizontais que se sobrepõem, de a até b em planta. `top(u)`: a altura em cada ponto; `holes`:
    vãos (u0, u1, z0, z1)."""
    a, b, o = Vector((*a, 0)), Vector((*b, 0)), Vector((*out, 0))
    length = (b - a).length
    d = (b - a) / length
    h = 0.15
    z = z0
    zmax = max(top(length * k / 20) for k in range(21))
    while z < zmax - 0.01:
        zb = z + h
        # o trecho da tábua que cabe sob a empena
        us = [length * k / 120 for k in range(121) if top(length * k / 120) >= z + h * 0.5]
        if us:
            segs = [(us[0], us[-1])]
            for h0, h1, hz0, hz1 in holes:
                if z + h * 0.5 > hz0 and z + h * 0.5 < hz1:
                    segs = [s for u0, u1 in segs for s in ((u0, min(u1, h0)), (max(u0, h1), u1)) if s[1] - s[0] > 0.02]
            for u0, u1 in segs:
                p, q = a + d * u0, a + d * u1
                lo, hi = o * 0.035, o * 0.008
                part.quad([p + lo + Vector((0, 0, z)), q + lo + Vector((0, 0, z)), q + hi + Vector((0, 0, zb)), p + hi + Vector((0, 0, zb))], slot, normal=o)
                part.quad([p + lo + Vector((0, 0, z)), q + lo + Vector((0, 0, z)), q + Vector((0, 0, z)), p + Vector((0, 0, z))], slot, normal=(0, 0, -1))
                part.quad([p - o * 0.10 + Vector((0, 0, z)), q - o * 0.10 + Vector((0, 0, z)), q - o * 0.10 + Vector((0, 0, zb)), p - o * 0.10 + Vector((0, 0, zb))], "Oak", normal=-o)
        z = zb


def window(part, x, y, z, w, h, out):
    """Janela de guilhotina com moldura branca e cruzeta, numa parede ±Y."""
    s = out
    for dz in (-h / 2, 0.0, h / 2):
        part.box((x, y + s * 0.03, z + dz), (w + 0.16, 0.14, 0.07 if dz else 0.045), "GlossWhite")
    for dx in (-w / 2, 0.0, w / 2):
        part.box((x + dx, y + s * 0.03, z), (0.07 if dx else 0.035, 0.14, h), "GlossWhite")
    part.box((x, y + s * 0.10, z - h / 2 - 0.05), (w + 0.3, 0.20, 0.05), "GlossWhite")


def garage(part, level):
    rng = seeded("garagem")
    x0, x1, y0, y1, hw, hr = P.GARAGE
    yc, w = (y0 + y1) / 2, y1 - y0
    z0 = D + 0.12
    eave, ridge = D + hw, D + hr
    span(part, x0 - 0.3, x1 + 0.3, y0 - 0.3, y1 + 0.3, D, z0, "Concrete")
    flat_top = lambda u: eave  # noqa: E731
    gable = lambda u: eave + (ridge - eave) * (1 - abs(u - w / 2) / (w / 2))  # noqa: E731
    clapboard(part, (x0, y0), (x1, y0), z0, flat_top, (0, -1), "Livery", [(1.6, 3.2, D + 1.1, D + 2.2), (5.6, 7.2, D + 1.1, D + 2.2)])
    clapboard(part, (x0, y1), (x1, y1), z0, flat_top, (0, 1), "Livery", [(1.6, 3.2, D + 1.1, D + 2.2), (6.6, 7.6, z0, D + 2.25)])
    clapboard(part, (x0, y0), (x0, y1), z0, gable, (-1, 0), "Livery")
    door_w, door_h = 5.2, 2.75
    clapboard(part, (x1, y0), (x1, y1), z0, gable, (1, 0), "Livery", [((w - door_w) / 2, (w + door_w) / 2, z0, D + door_h), (w / 2 - 0.42, w / 2 + 0.42, D + 3.95, D + 4.6)])
    for x, side in ((x0 + 2.4, -1), (x0 + 6.4, -1), (x0 + 2.4, 1)):
        window(part, x, y0 if side < 0 else y1, D + 1.65, 1.6, 1.1, side)
    # cantos, moldura do portão e a janelinha redonda da empena
    for x in (x0, x1):
        for y in (y0, y1):
            part.box((x, y, (z0 + eave) / 2), (0.16, 0.16, eave - z0), "GlossWhite")
    for s in (-1, 1):
        part.box((x1 + 0.04, yc + s * (door_w / 2 + 0.08), (z0 + D + door_h) / 2), (0.18, 0.18, door_h), "GlossWhite")
    part.box((x1 + 0.04, yc, D + door_h + 0.10), (0.18, door_w + 0.5, 0.22), "GlossWhite")
    m = truck.along_x(x1 - 0.06, yc, D + 4.27)
    part.transformed(m, lambda: solid_lathe(part, [(0.34, 0.0), (0.34, 0.14), (0.44, 0.14), (0.44, 0.0)], "GlossWhite", 36))
    part.box((x1 + 0.03, yc, D + 4.27), (0.05, 0.68, 0.04), "GlossWhite")
    part.box((x1 + 0.03, yc, D + 4.27), (0.05, 0.04, 0.68), "GlossWhite")
    # porta lateral
    part.box((x0 + 7.1, y1 + 0.02, (z0 + D + 2.25) / 2), (1.0, 0.07, 2.13), "GlossWhite")
    for zz in (D + 0.65, D + 1.55):
        part.box((x0 + 7.1, y1 + 0.06, zz), (0.66, 0.02, 0.66), "Livery")
    car.put_ball(part, (x0 + 7.48, y1 + 0.10, D + 1.1), (0.035, 0.035, 0.035), "Metal", seg=12)
    # telhado: caibros, forro e telhas de madeira em escama
    slope = (ridge - eave) / (w / 2)
    over, ov_y = 0.45, 0.40
    for s in (-1, 1):
        n = Vector((0, s * slope, 1)).normalized()
        a, b = Vector((0, yc + s * (w / 2 + ov_y), eave - ov_y * slope)), Vector((0, yc, ridge))
        run = (b - a).length
        up = (b - a) / run
        part.quad([a + Vector((x0 - over, 0, 0)), a + Vector((x1 + over, 0, 0)), b + Vector((x1 + over, 0, 0)), b + Vector((x0 - over, 0, 0))], "Oak", normal=-n)
        rows = int(run / 0.22)
        for k in range(rows + 1):
            x = x0 - over - (0.16 if k % 2 else 0.0)
            while x < x1 + over:
                wid = rng.uniform(0.26, 0.36)
                xa, xb = max(x, x0 - over), min(x + wid - 0.012, x1 + over)
                if xb - xa > 0.03:
                    p = a + up * (k * 0.22)
                    q = a + up * min(run, k * 0.22 + 0.30)
                    lift, base = n * 0.040, n * 0.012
                    part.quad([p + lift + Vector((xa, 0, 0)), p + lift + Vector((xb, 0, 0)), q + base + Vector((xb, 0, 0)), q + base + Vector((xa, 0, 0))], "Dark", normal=n, panel=rng.random())
                    part.quad([p + lift + Vector((xa, 0, 0)), p + lift + Vector((xb, 0, 0)), p + Vector((xb, 0, 0)), p + Vector((xa, 0, 0))], "Dark", normal=-up)
                x += wid
        for xx in (x0 - over, x1 + over):
            part.beam(a + Vector((xx, 0, -0.03)), b + Vector((xx, 0, -0.03)), 0.05, "GlossWhite", height=0.22, up=tuple(n))
        for k in range(7):      # caibros à vista
            xx = x0 + 0.4 + k * (x1 - x0 - 0.8) / 6
            part.beam(a + up * 0.45 + Vector((xx, 0, 0)) - n * 0.07, b + Vector((xx, 0, 0)) - n * 0.07, 0.07, "Oak", height=0.13, up=tuple(n))
    for k in range(1, 4):       # linhas das tesouras, entre as águas do telhado
        xx = x0 + 0.4 + k * (x1 - x0 - 0.8) / 3
        part.beam((xx, y0 + 1.05, eave + 0.35), (xx, y1 - 1.05, eave + 0.35), 0.06, "Oak", height=0.14)
    for xx in (x0 - 0.03, x1 + 0.03):       # o friso branco que arremata as tábuas na empena
        for s in (-1, 1):
            part.beam((xx, yc + s * (w / 2 + 0.05), eave - 0.20), (xx, yc, ridge - 0.20), 0.07, "GlossWhite", height=0.24)
    part.box(((x0 + x1) / 2, yc, ridge + 0.05), (x1 - x0 + 2 * over, 0.26, 0.06), "Dark")
    # cata-vento em forma de foguete
    vx = x0 + 1.0
    part.tube((vx, yc, ridge), (vx, yc, P.VANE_Z - 0.1), 0.018, "Dark", 10, caps=True)
    zv = D + 5.9
    for a, b in (((vx - 0.3, yc, zv - 0.22), (vx + 0.3, yc, zv - 0.22)), ((vx, yc - 0.3, zv - 0.22), (vx, yc + 0.3, zv - 0.22))):
        part.tube(a, b, 0.010, "Dark", 8, caps=True)
    put_rocket = Matrix.Translation((vx - 0.35, yc, zv)) @ Matrix.Rotation(math.radians(90), 4, "Y")
    part.transformed(put_rocket, lambda: (solid_lathe(part, [(0.0, 0.0), (0.055, 0.0), (0.055, 0.5)], "Accent", 18), part.lathe(artlib.ogive(0.055, 0.5, 0.25, 0.008, 12), "Accent", 18),
                                          [part.prism([(0.05, 0.0), (0.16, -0.06), (0.16, 0.06), (0.05, 0.20)], math.pi / 2 * k, 0.012, "Accent") for k in range(4)]))
    part.tube((vx, yc, P.VANE_Z - 0.12), (vx, yc, P.VANE_Z), 0.012, "Dark", 8, caps=True)
    # portão seccionado, recolhido sob o teto
    for k in range(4):
        zz = D + door_h + 0.12
        span(part, x1 - 0.55 - (k + 1) * 0.62, x1 - 0.60 - k * 0.62, yc - door_w / 2, yc + door_w / 2, zz, zz + 0.05, "GlossWhite")
    for s in (-1, 1):
        part.sweep([(x1 - 0.12, yc + s * (door_w / 2 + 0.02), z0), (x1 - 0.12, yc + s * (door_w / 2 + 0.02), D + door_h - 0.3), (x1 - 0.30, yc + s * (door_w / 2 + 0.02), D + door_h + 0.08),
                    (x1 - 3.2, yc + s * (door_w / 2 + 0.02), D + door_h + 0.12)], [0.025] * 4, "Metal", sides=8)
    garage_inside(part, rng, x0, x1, y0, y1, z0)
    # luminárias do portão
    for s in (-1, 1):
        part.sweep([(x1 + 0.08, yc + s * 3.15, D + 2.75), (x1 + 0.35, yc + s * 3.15, D + 2.95), (x1 + 0.50, yc + s * 3.15, D + 2.80)], [0.018] * 3, "Dark", sides=8)
        solid_lathe(part, [(0.05, D + 2.80), (0.19, D + 2.64), (0.18, D + 2.64), (0.0, D + 2.76)], "Dark", 24, (x1 + 0.50, yc + s * 3.15))
        car.put_ball(part, (x1 + 0.50, yc + s * 3.15, D + 2.67), (0.05, 0.05, 0.06), "LightPanel", seg=12)


def garage_inside(part, rng, x0, x1, y0, y1, z0):
    yc = (y0 + y1) / 2
    put(part, (x0 + x1) / 2 + 0.4, yc + 0.4, z0, 25, lambda: X.engine_stand(part))
    # à esquerda de quem entra (+Y): a bancada com o motor desmontado; à direita, ferramentas e impressora
    put(part, -0.9, y0 + 0.52, z0, 90, lambda: X.workbench(part, 3.4, rng, tools=False))
    put(part, -0.9, y0 + 0.52, z0 + 0.90, 90, lambda: X.engine_parts(part, 2.4))
    put(part, -3.0, y1 - 0.52, z0, -90, lambda: X.workbench(part, 3.4, rng))
    put(part, -3.0, y1 - 0.12, z0 + 1.15, -90, lambda: X.pegboard(part, 3.2, 1.15, rng))
    put(part, -0.2, y1 - 0.50, z0, -90, lambda: X.workbench(part, 1.5, rng, tools=False))
    put(part, -0.2, y1 - 0.50, z0 + 0.90, -90, lambda: X.printer3d(part, rng))
    put(part, -4.3, y0 + 0.36, z0, 90, lambda: X.shelf(part, 2.2, 2.1, rng))
    # ao fundo, o computador com o projeto e o quadro de equações
    put(part, x0 + 0.62, yc + 1.5, z0, 0, lambda: R.folding_table(part, 1.9))
    put(part, x0 + 0.50, yc + 1.2, z0 + 0.74, 8, lambda: R.monitor(part, 0.62, 0.38, "launch", rng))
    put(part, x0 + 0.52, yc + 1.95, z0 + 0.74, -14, lambda: R.monitor(part, 0.56, 0.34, "ascent", rng))
    part.box((x0 + 0.85, yc + 1.5, z0 + 0.75), (0.14, 0.44, 0.02), "Dark")
    R.mug(part, x0 + 0.85, yc + 1.05, z0 + 0.74, "Accent")
    put(part, x0 + 1.55, yc + 1.5, z0, 24, lambda: R.chair(part))
    put(part, x0 + 0.16, yc - 1.7, z0 + 0.95, 0, lambda: R.whiteboard(part, rng, 2.4, 1.3))
    R.rounded(part, x0 + 0.45, y1 - 0.5, 0.33, 0.33, 0.06, z0 + 0.02, z0 + 1.65, "GlossRed", bevel=0.03)      # geladeira antiga
    part.tube((x0 + 0.80, y1 - 0.70, z0 + 0.95), (x0 + 0.80, y1 - 0.70, z0 + 1.35), 0.014, "Metal", 10, caps=True)
    part.box((x0 + 0.785, y1 - 0.5, z0 + 1.18), (0.012, 0.62, 0.02), "Dark")
    for k in range(3):          # maquetes sobre a geladeira
        solid_lathe(part, [(0.03, z0 + 1.67), (0.03, z0 + 1.90 + 0.05 * k), (0.0, z0 + 2.02 + 0.05 * k)], ("GlossWhite", "Livery", "Accent")[k], 16, (x0 + 0.35 + 0.1 * k, y1 - 0.65 + 0.14 * k))
    # pendentes
    for x, y in ((-1.0, yc - 2.2), (-1.0, yc + 2.2), (-4.6, yc)):
        part.tube((x, y, D + 2.75), (x, y, D + 4.2), 0.006, "Dark", 6)
        solid_lathe(part, [(0.04, D + 2.80), (0.24, D + 2.62), (0.23, D + 2.62), (0.0, D + 2.76)], "Dark", 28, (x, y))
        car.put_ball(part, (x, y, D + 2.66), (0.06, 0.06, 0.07), "LightPanel", seg=12)


def backyard(part):
    """O quintal do nível 1: trilho de lançamento, túnel de vento caseiro, o carro e a lenha de peças."""
    rng = seeded("quintal")
    put(part, 15.2, 38.5, D, 120, lambda: X.sounding_rocket(part))
    part.lathe([(1.9, D + 0.006), (0.0, D + 0.006)], "Dark", 40, offset=(15.2, 38.5))
    # túnel de vento de compensado: cone, seção com acrílico, e o ventilador de caixa
    y, z = 46.8, D + 1.15
    x = 10.4

    def frustum(xa, ha, xb, hb, slot):
        for s in (-1, 1):
            part.quad([(xa, y + s * ha, z - ha), (xb, y + s * hb, z - hb), (xb, y + s * hb, z + hb), (xa, y + s * ha, z + ha)], slot, normal=(0, s, 0))
            part.quad([(xa, y + s * ha, z - ha), (xb, y + s * hb, z - hb), (xb, y + s * hb, z + hb), (xa, y + s * ha, z + ha)], slot, normal=(0, -s, 0))
            part.quad([(xa, y - ha, z + s * ha), (xb, y - hb, z + s * hb), (xb, y + hb, z + s * hb), (xa, y + ha, z + s * ha)], slot, normal=(0, 0, s))
            part.quad([(xa, y - ha, z + s * ha), (xb, y - hb, z + s * hb), (xb, y + hb, z + s * hb), (xa, y + ha, z + s * ha)], slot, normal=(0, 0, -s))
    frustum(x, 0.85, x + 1.5, 0.42, "Oak")
    frustum(x + 3.0, 0.42, x + 5.2, 0.78, "Oak")
    for k in range(6):          # colmeia na boca
        for d in (-1, 1):
            part.box((x + 0.06, y, z - 0.7 + k * 0.28), (0.06, 1.58, 0.012), "Metal") if d > 0 else part.box((x + 0.06, y - 0.7 + k * 0.28, z), (0.06, 0.012, 1.58), "Metal")
    for s in (-1, 1):
        for t in (-1, 1):
            part.box((x + 2.25, y + s * 0.42, z + t * 0.42), (1.5, 0.05, 0.05), "Oak")
    span(part, x + 1.5, x + 3.0, y - 0.42, y + 0.42, z - 0.44, z - 0.42, "Oak")
    part.tube((x + 2.25, y, z - 0.42), (x + 2.25, y, z - 0.02), 0.012, "Metal", 10)
    part.transformed(Matrix.Translation((x + 2.65, y, z)) @ Matrix.Rotation(math.radians(-90), 4, "Y"), lambda: (solid_lathe(part, [(0.0, 0.0), (0.05, 0.0), (0.05, 0.5)], "GlossWhite", 22),
                     part.lathe(artlib.ogive(0.05, 0.5, 0.22, 0.008, 12), "GlossRed", 22), [part.prism([(0.045, 0.0), (0.14, -0.03), (0.14, 0.05), (0.045, 0.16)], math.pi / 2 * k + 0.78, 0.008, "GlossRed") for k in range(4)]))
    fx = x + 5.35
    part.transformed(truck.along_x(fx, y, z), lambda: (solid_lathe(part, [(0.80, -0.15), (0.88, -0.15), (0.88, 0.25), (0.80, 0.25), (0.80, -0.15)], "Accent", 40),
                     solid_lathe(part, [(0.0, -0.05), (0.14, -0.05), (0.14, 0.18), (0.0, 0.22)], "Dark", 24),
                     [part.box_matrix(Matrix.Rotation(2 * math.pi * k / 7, 4, "Z") @ Matrix.Translation((0.45, 0, 0.05)) @ Matrix.Rotation(0.55, 4, "X") @ Matrix.Diagonal((0.64, 0.20, 0.012, 1)), "Metal") for k in range(7)],
                     [solid_lathe(part, [(r, 0.24), (r + 0.012, 0.24), (r + 0.012, 0.252), (r, 0.252)], "Dark", 36) for r in (0.22, 0.38, 0.54, 0.70)]))
    for xx in (x + 0.5, x + 2.2, x + 4.4, fx):
        for s in (-1, 1):
            part.beam((xx, y + s * 0.75, D), (xx, y + s * 0.35, z - 0.45), 0.07, "Oak")
        part.box((xx, y, z - 0.62), (0.07, 1.3, 0.07), "Oak")
    put(part, x + 2.3, y + 1.7, D, 90, lambda: R.folding_table(part, 1.3))
    put(part, x + 2.3, y + 1.75, D + 0.74, 90, lambda: R.monitor(part, 0.5, 0.31, "bars", rng))
    put(part, x + 2.4, y + 2.6, D, 110, lambda: R.folding_chair(part))
    put(part, 14.4, 55.8, D + 0.01, 184, lambda: car.car(part, "hatch", "GlossBlue"))
    # materiais ao lado da garagem
    for k in range(5):
        part.tube((-6.2, 41.2, D + 0.12 + 0.11 * k), (-1.8, 41.2, D + 0.12 + 0.11 * k), 0.05, "Metal", 14, caps=True)
        part.tube((-6.0, 40.95, D + 0.12 + 0.11 * k), (-2.2, 40.95, D + 0.12 + 0.11 * k), 0.05, ("Metal", "Accent", "Metal", "Nozzle", "Metal")[k], 14, caps=True)
    for x in (-5.4, -2.6):
        part.box((x, 41.08, D + 0.04), (0.10, 0.5, 0.06), "Oak")
    for k in range(3):
        a, b = (0.2 + k * 0.62, 40.9)
        solid_lathe(part, [(0.0, D), (0.28, D), (0.28, D + 0.28), (0.295, D + 0.30), (0.28, D + 0.32), (0.28, D + 0.58), (0.295, D + 0.60), (0.28, D + 0.62), (0.28, D + 0.88), (0.0, D + 0.88)],
                    ("GlossBlue", "GlossRed", "Accent")[k], 28, (a, b))
    put(part, -12.6, 56.5, D, 40, lambda: R.tree(part, rng, 7.0, 3.0, 5200))
    put(part, -12.8, 37.5, D, 0, lambda: R.tree(part, rng, 5.8, 2.5))
    for x, y in ((-8.6, 41.8), (-8.7, 50.2), (3.4, 41.3), (3.4, 50.9)):
        shrub(part, x, y, D, 0.55, rng, 420)
    put(part, 6.0, 52.3, D, -100, lambda: R.bench(part))
    # varal de luzes, da garagem ao poste
    a, b = Vector((2.4, 49.6, D + 3.0)), Vector((9.0, 51.8, D + 3.0))
    part.tube((9.0, 51.8, D), (9.0, 51.8, D + 3.1), 0.035, "Oak", 10, caps=True)
    pts = [a.lerp(b, t) - Vector((0, 0, 0.5 * math.sin(math.pi * t))) for t in (k / 16 for k in range(17))]
    part.sweep(pts, [0.008] * 17, "Dark", sides=5)
    for p in pts[1:-1:2]:
        car.put_ball(part, (p.x, p.y, p.z - 0.07), (0.032, 0.032, 0.04), "LightPanel", seg=10)


def memorial(part, level):
    """O gramado em volta da garagem, com a placa. No nível 3, um abrigo de vidro sobre colunas finas."""
    rng = seeded("memorial")
    x0, x1, y0, y1 = P.solid("Garagem")
    gx0, gx1, gy0, gy1 = P.GARAGE[:4]
    hole = lambda x, y: (gx0 - 1.0 < x < gx1 + 1.0 and gy0 - 1.0 < y < gy1 + 1.0) or (x > gx1 and abs(y - 46.0) < 2.8)  # noqa: E731
    R.lawn(part, x0, x1, y0, y1, D, rng, hole=hole)
    R.rounded(part, 4.6, 42.4, 0.35, 0.75, 0.08, D, D + 1.0, "Concrete", bevel=0.04)
    part.box((4.97, 42.4, D + 0.62), (0.02, 1.2, 0.5), "Metal")
    R.sign(part, "ONDE TUDO COMEÇOU", 4.985, 42.4, D + 0.70, 0.105, "Dark", depth=0.012)
    R.sign(part, "2026", 4.985, 42.4, D + 0.50, 0.13, "Accent", depth=0.012)
    if level == 2:
        for x, y in ((-9.6, 40.4), (-9.6, 51.6), (4.4, 51.4)):
            put(part, x, y, D, rng.uniform(0, 360), lambda: R.tree(part, rng, 6.0, 2.3))
        return
    h = D + 8.2
    for x in (x0 + 0.5, (x0 + x1) / 2, x1 - 0.5):
        for y in (y0 + 0.5, y1 - 0.5):
            solid_lathe(part, [(0.16, D), (0.10, D + 1.0), (0.10, h)], "Body", 24, (x, y))
            for a in range(4):
                c, s = math.cos(a * math.pi / 2 + 0.785), math.sin(a * math.pi / 2 + 0.785)
                part.tube((x, y, h - 1.6), (x + 1.4 * c, y + 1.4 * s, h + 0.05), 0.04, "Body", 10)
    for k in range(9):
        y = y0 + (y1 - y0) * k / 8
        span(part, x0, x1, y - 0.06, y + 0.06, h, h + 0.30, "Body")
    for k in range(11):
        x = x0 + (x1 - x0) * k / 10
        span(part, x - 0.04, x + 0.04, y0, y1, h + 0.08, h + 0.28, "Body")
    for x in (x0, x1):
        span(part, x - 0.10, x + 0.10, y0 - 0.1, y1 + 0.1, h - 0.05, h + 0.45, "Livery")
    for y in (y0, y1):
        span(part, x0, x1, y - 0.10, y + 0.10, h - 0.05, h + 0.45, "Livery")
    for k in range(10):         # uma placa de vidro sim, outra não, em xadrez
        for j in range(8):
            if (k + j) % 2:
                xa, ya = x0 + (x1 - x0) * k / 10, y0 + (y1 - y0) * j / 8
                span(part, xa + 0.05, xa + (x1 - x0) / 10 - 0.05, ya + 0.07, ya + (y1 - y0) / 8 - 0.07, h + 0.30, h + 0.33, "Glass")


# --- Os laboratórios ---------------------------------------------------------------------------------------------------------

def laboratories(part, level):
    """Bloco de dois andares com cinco salas abertas para a frente. No nível 2, estrutura e dutos à vista; no 3, uma pele
    de losangos e o teto verde."""
    rng = seeded("laboratorios")
    modern = level == 3
    x0, x1, y0, y1 = P.solid("Laboratorios")
    h1, h2 = P.LAB_FLOORS
    z1, z2 = D + h1, D + h1 + h2
    fl = D + 0.15
    xb = -9.5                   # o fundo das salas à vista
    frame = "Body" if modern else "Livery2"
    span(part, x0, x1, y0, y1, D, fl, "Concrete")
    span(part, xb, x1 - 0.3, y0 + 0.2, y1 - 0.2, fl, fl + 0.012, "Body" if modern else "Livery2")
    for x, s in ((x0, -1),):
        B.wall(part, (x, y0), (x, y1), fl, z2, (-1.0, 0.0), "Body", rng)
        for z in (D + 1.6, z1 + 1.1):
            span(part, x - 0.06, x - 0.02, y0 + 1.0, y1 - 1.0, z, z + 1.6, "Glass")
            for k in range(18):
                part.box((x - 0.07, y0 + 1.0 + k * (y1 - y0 - 2.0) / 17, z + 0.8), (0.08, 0.09, 1.7), "Metal")
    for y, s in ((y0, -1), (y1, 1)):
        span(part, x0, x1, y - 0.15, y + 0.15, fl, z2, "Concrete" if not modern else "Body")
        span(part, x0 + 2.0, xb - 0.8, y + s * 0.15, y + s * 0.18, D + 1.5, D + 3.4, "Glass")
        span(part, x0 + 2.0, x1 - 2.0, y + s * 0.15, y + s * 0.18, z1 + 1.0, z1 + 2.8, "Glass")
    span(part, xb - 0.15, xb, y0 + 0.15, y1 - 0.15, fl, z1 - 0.4, "Body")
    span(part, x0, x1, y0, y1, z1 - 0.42, z1, frame)
    span(part, x0 - 0.3, x1 + 0.6, y0 - 0.3, y1 + 0.3, z2 - 0.30, z2 + 0.25, frame)
    rooms = [(-21.8, -13.0, "chem"), (-13.0, -4.4, "elec"), (-4.4, 4.4, "lobby"), (4.4, 13.0, "robot"), (13.0, 21.8, "mat")]
    for ya, yb, kind in rooms:
        if yb < 21:
            span(part, xb, x1 - 0.5, yb - 0.06, yb + 0.06, fl, z1 - 0.42, "Body")
            span(part, xb + 1.0, x1 - 1.4, yb - 0.07, yb + 0.07, fl + 1.1, fl + 2.6, "Glass")
        for k in range(3):
            for j in range(2):
                yy, xx = ya + (yb - ya) * (k + 0.5) / 3, xb + 2.4 + j * 4.2
                span(part, xx - 1.2, xx + 1.2, yy - 0.16, yy + 0.16, z1 - 0.50, z1 - 0.43, "Metal")
                span(part, xx - 1.15, xx + 1.15, yy - 0.12, yy + 0.12, z1 - 0.508, z1 - 0.50, "LightPanel")
        room(part, kind, xb, x1, ya, yb, fl, rng)
    # fachada: caixilhos no térreo e vidro com lâminas no andar de cima
    n = 20
    for k in range(n + 1):
        y = y0 + (y1 - y0) * k / n
        part.box((x1 - 0.12, y, (fl + z1 - 0.42) / 2), (0.12, 0.06, z1 - 0.42 - fl), "Metal")
    for z in (fl + 0.05, fl + 3.1):
        part.box((x1 - 0.12, 0, z), (0.12, y1 - y0, 0.08), "Metal")
    span(part, x1 - 0.9, x1 - 0.85, y0 + 0.3, y1 - 0.3, z1, z2 - 0.3, "Glass")
    for k in range(16):
        ya = y0 + 0.4 + k * (y1 - y0 - 0.8) / 16
        if rng.random() < 0.5:
            part.box((x1 - 0.84, ya + 1.2, z2 - 0.7), (0.012, 2.0, 0.08), "LightPanel")
        if rng.random() < 0.4:
            for j in range(rng.randint(5, 14)):
                part.box((x1 - 0.84, ya + 1.25, z2 - 0.40 - j * 0.12), (0.012, 2.4, 0.07), "Body")
    if modern:
        diamond_skin(part, x1 + 0.42, y0, y1, z1 + 0.05, z2 - 0.1)
        span(part, x1 - 0.1, x1 + 1.5, y0 - 0.3, y1 + 0.3, z1 - 0.30, z1 - 0.05, "Oak")
        R.lawn(part, x0 + 0.4, x1 - 0.4, y0 + 0.4, y1 - 0.4, z2 + 0.2, rng, density=16.0, curb=False)
        for _ in range(26):
            shrub(part, rng.uniform(x0 + 1.4, x1 - 1.4), rng.uniform(y0 + 1.4, y1 - 1.4), z2 + 0.25, rng.uniform(0.35, 0.75), rng, 220)
        for k in range(3):
            solar(part, x0 + 1.5, x1 - 2.0, y0 + 4.0 + k * 13.5, y0 + 10.0 + k * 13.5, z2 + 1.0, 6, 4, tilt=0.5)
        for s in (-1, 1):
            span(part, x0, x1, s * 22.2 - 0.1, s * 22.2 + 0.1, z2 + 0.25, z2 + 0.8, "Livery")
    else:
        exposed_frame(part, rng, x0, x1, y0, y1, z1, z2)
    if modern:
        R.sign(part, "PESQUISA E DESENVOLVIMENTO", x1 + 1.52, 0.0, z1 - 0.175, 0.22, "Body", depth=0.02)
    else:
        R.sign(part, "PESQUISA E DESENVOLVIMENTO", x1 + 0.72, 0.0, z2 + 0.78, 1.1, "Livery", depth=0.16)
    span(part, x1 + 0.6, x1 + 1.8, -4.2, 4.2, D, fl - 0.05, "Concrete")


def room(part, kind, xb, x1, ya, yb, z, rng):
    """O conteúdo de cada sala, voltado para quem olha da frente."""
    yc = (ya + yb) / 2
    if kind == "chem":
        put(part, xb + 0.55, yc - 2.9, z, 0, lambda: X.fume_hood(part, rng))
        put(part, xb + 0.55, yc - 1.2, z, 0, lambda: X.fume_hood(part, rng))
        put(part, xb + 0.50, yc + 2.0, z, 0, lambda: X.lab_bench(part, 4.2, rng, "chem"))
        for x in (-5.6, -2.8):
            put(part, x, yc, z, 0, lambda: X.lab_bench(part, 5.6, rng, "chem"))
            for k in range(3):
                put(part, x + 0.8, yc - 1.8 + k * 1.8, z, rng.uniform(-40, 40), lambda: R.chair(part, "Livery"))
        R.rounded(part, xb + 0.4, yb - 0.6, 0.3, 0.3, 0.03, z, z + 1.8, "Body", bevel=0.02)
    elif kind == "elec":
        put(part, xb + 0.50, yc, z, 0, lambda: X.lab_bench(part, 7.4, rng, "elec"))
        for x in (-5.4, -2.6):
            put(part, x, yc, z, 0, lambda: X.lab_bench(part, 5.6, rng, "elec"))
            for k in range(3):
                put(part, x + 0.85, yc - 1.8 + k * 1.8, z, rng.uniform(-40, 40), lambda: R.chair(part))
        put(part, xb + 0.06, yc, z + 2.2, 0, lambda: R.screen(part, R.flat(), -1.6, 1.6, 0, 1.5, "orbit", rng))
    elif kind == "lobby":
        put(part, -5.6, yc - 1.9, z, 15, lambda: X.engine_stand(part, wheels=False))
        R.rounded(part, -5.8, yc + 2.0, 0.45, 1.5, 0.3, z, z + 1.05, "Oak", bevel=0.04)         # balcão
        R.rounded(part, -5.8, yc + 2.0, 0.52, 1.58, 0.35, z + 1.05, z + 1.10, "GlossWhite", bevel=0.02)
        put(part, -6.0, yc + 1.6, z + 1.10, 180, lambda: R.monitor(part, 0.5, 0.31, "text", rng))
        put(part, -6.9, yc + 2.0, z, 160, lambda: R.chair(part, "Livery"))
        put(part, xb + 0.06, yc, z + 1.0, 0, lambda: R.screen(part, R.flat(), -3.2, 3.2, 0, 2.6, "map", rng))
        for y in (yc - 3.6, yc + 3.6):
            R.rounded(part, -1.6, y, 0.35, 0.35, 0.08, z, z + 0.55, "Body", bevel=0.03)
            R.soil(part, -1.6, y, 0.29, 0.29, z + 0.55)
            shrub(part, -1.6, y, z + 0.5, 0.55, rng, 420)
        part.lathe([(1.5, z + 0.016), (0.0, z + 0.016)], "Livery", 48, offset=(-2.6, yc))
    elif kind == "robot":
        put(part, xb + 0.50, yc + 2.4, z, 0, lambda: X.lab_bench(part, 3.4, rng, "elec"))
        put(part, -6.0, yc - 2.2, z, 0, lambda: X.robot_arm(part, (30, 10, 75, 45), "Accent", 1.15))
        put(part, -6.0, yc + 0.6, z, 0, lambda: X.robot_arm(part, (-40, 25, 60, 50), "Accent", 1.15))
        put(part, -3.0, yc + 1.2, z, 35, lambda: X.rover(part, rng))
        part.tube((-4.2, yc - 2.4, z + 2.2), (-4.2, yc - 2.4, z + 4.0), 0.006, "Dark", 6)
        put(part, -4.2, yc - 2.4, z + 2.15, 30, lambda: X.drone(part))
        for s in (-1, 1):       # faixa de segurança
            span(part, -8.0, -1.0, yc + s * 3.6 - 0.05, yc + s * 3.6 + 0.05, z + 0.014, z + 0.018, "Accent")
    else:
        put(part, -7.9, yc + 1.9, z, 0, lambda: X.cnc(part, rng))
        put(part, -8.2, yc - 1.6, z, 0, lambda: X.test_machine(part, rng))
        put(part, -8.3, yc - 3.4, z, 0, lambda: X.shelf(part, 1.4, 2.2, rng))
        put(part, -4.2, yc - 1.6, z, 0, lambda: X.lab_bench(part, 4.2, rng, "bio"))
        put(part, -3.3, yc - 2.2, z, 30, lambda: R.chair(part, "Livery"))
        put(part, -3.2, yc + 2.4, z, 0, lambda: X.workbench(part, 2.4, rng))


def exposed_frame(part, rng, x0, x1, y0, y1, z1, z2):
    """O nível 2: pórticos em X na fachada de cima e os dutos coloridos no teto."""
    xs = x1 + 0.35
    n = 8
    for k in range(n + 1):
        y = y0 + (y1 - y0) * k / n
        part.box((xs, y, (D + z2) / 2), (0.28, 0.28, z2 - D), "Accent")
        if k < n:
            yb = y0 + (y1 - y0) * (k + 1) / n
            part.tube((xs, y, z1), (xs, yb, z2 - 0.3), 0.05, "Accent", 10)
            part.tube((xs, yb, z1), (xs, y, z2 - 0.3), 0.05, "Accent", 10)
    for z in (z1 - 0.2, z2 - 0.1):
        part.box((xs, 0, z), (0.24, y1 - y0, 0.34), "Accent")
    zt = z2 + 0.25
    for k, (sl, r) in enumerate((("GlossBlue", 0.42), ("Livery", 0.55), ("GlossRed", 0.32), ("Metal", 0.48))):
        x = x0 + 2.4 + k * 2.5
        z = zt + 0.5 + r
        ya, yb = y0 + 2.0 + k * 1.5, y1 - 3.0 - k * 1.2
        pipe(part, [(x, ya, zt), (x, ya, z), (x, yb, z), (x, yb, zt + 3.2 + 0.5 * k)], r, sl)
        solid_lathe(part, [(r * 0.95, zt + 3.1 + 0.5 * k), (r * 1.5, zt + 3.5 + 0.5 * k), (r * 1.4, zt + 3.5 + 0.5 * k), (0.0, zt + 3.3 + 0.5 * k)], sl, 32, (x, yb))
        for j in range(7):
            y = ya + 1.0 + (yb - ya - 2.0) * j / 6
            part.box((x, y, zt + 0.3), (0.12, 0.12, 0.6), "Metal")
    for k in range(5):
        solid_lathe(part, [(0.16, zt), (0.16, zt + 2.6), (0.22, zt + 2.65), (0.0, zt + 2.8)], "Metal", 20, (x1 - 1.8, y0 + 2.0 + k * 1.0))
    for k in range(2):
        R.rounded(part, x1 - 3.2, 8.0 + k * 5.0, 1.4, 1.9, 0.12, zt, zt + 1.7, "Body", bevel=0.08)
        for s in (-1, 1):
            solid_lathe(part, [(0.62, zt + 1.7), (0.62, zt + 1.85), (0.55, zt + 1.85), (0.55, zt + 1.75), (0.0, zt + 1.75)], "Dark", 28, (x1 - 3.2, 8.0 + k * 5.0 + s * 0.85))


def diamond_skin(part, x, y0, y1, z0, z1):
    """A pele do nível 3: losangos brancos que abrem e fecham ao longo da fachada, como escamas."""
    nz, dy = 4, 1.1
    dz = (z1 - z0) / nz
    ny = int((y1 - y0) / dy)
    dy = (y1 - y0) / ny
    for i in range(ny + 1):
        for j in range(nz * 2 - 1):
            y = y0 + i * dy + (dy / 2 if j % 2 else 0.0)
            z = z0 + dz / 2 + j * dz / 2
            if not (y0 + dy * 0.3 < y < y1 - dy * 0.3):
                continue
            a = 0.12 + 0.75 * (0.5 + 0.5 * math.sin(y * 0.42 + z * 0.7))
            c, s = math.cos(a), math.sin(a)
            hy, hz = dy * 0.46, dz * 0.46
            pts = [Vector((x + s * hy * u, y + c * hy * u, z + hz * v)) for u, v in ((-1, 0), (0, -1), (1, 0), (0, 1))]
            n = Vector((c, -s, 0))
            part.quad(pts, "Body", normal=n)
            part.quad([p - n * 0.03 for p in pts], "Livery", normal=-n)
            for p, q in zip(pts, pts[1:] + pts[:1]):
                m = (p + q) / 2 - Vector((x, y, z))
                part.quad([p, q, q - n * 0.03, p - n * 0.03], "Body", normal=m)
    for k in range(ny // 4 + 1):
        part.box((x - 0.14, y0 + k * 4 * dy, (z0 + z1) / 2), (0.06, 0.06, z1 - z0), "Metal")


# --- Túnel de vento e câmara de vácuo ------------------------------------------------------------------------------------------

def wind_tunnel(part, level):
    """Túnel de circuito fechado: o ventilador na perna de trás, as curvas, a contração e o jato livre numa sala à vista."""
    t = P.TUNNEL
    x0, x1, ya, yb, z, r, rt = (t[k] for k in ("x0", "x1", "y0", "y1", "z", "r", "throat"))
    zc = D + z
    skin = "Metal" if level == 2 else "GlossWhite"
    e = 4.0                     # raio das curvas
    room0, room1 = -51.0, -42.0

    def leg(prof, y, x, way=1):
        """Trecho ao longo de X a partir de x: prof = [(distância, raio)]."""
        m = Matrix.Translation((x, y, zc)) @ Matrix.Rotation(math.radians(90 * way), 4, "Y")
        part.transformed(m, lambda: part.lathe([(rr, d) for d, rr in prof], skin, 72))
        part.transformed(m, lambda: part.lathe([(rr - 0.06, d) for d, rr in reversed(prof)], "Dark", 72))

    # perna da frente (y1): da curva de +X para −X: contração, jato na sala, difusor
    xa, xb = x1 - e, x0 + e
    smooth = lambda a, b, ra, rb, n=14: [(a + (b - a) * k / n, ra + (rb - ra) * (0.5 - 0.5 * math.cos(math.pi * k / n))) for k in range(n + 1)]  # noqa: E731
    leg(smooth(0.0, xa - room1 + 0.9, r, rt), yb, xa, -1)
    leg([(0.0, rt * 1.25), (0.5, rt * 1.08)] + smooth(0.6, room0 - xb + 0.6, rt * 1.08, r), yb, room0 + 0.6, -1)
    # perna de trás (y0), com o bojo do ventilador
    L = xa - xb
    leg([(0.0, r), (L * 0.28, r)] + smooth(L * 0.28, L * 0.40, r, r * 1.18, 6)[1:] + smooth(L * 0.62, L * 0.74, r * 1.18, r, 6) + [(L, r)], ya, xb, 1)
    for x, sx in ((x0, -1), (x1, 1)):       # as pontas: duas curvas e o trecho em Y
        pts = []
        for k in range(17):
            a = math.pi / 2 * k / 16
            pts.append((x - sx * e + sx * e * math.sin(a), yb - e + e * math.cos(a), zc))
        for k in range(17):
            a = math.pi / 2 * k / 16
            pts.append((x - sx * e + sx * e * math.cos(a), ya + e - e * math.sin(a), zc))
        part.sweep(pts, [r] * len(pts), skin, sides=72)
        for k in (0, 8, 16, 17, 25, 33):
            p, q = Vector(pts[max(0, k - 1)]), Vector(pts[min(33, k + 1)])
            m = Matrix.Translation(pts[k]) @ Vector((0, 0, 1)).rotation_difference((q - p).normalized()).to_matrix().to_4x4()
            part.transformed(m, lambda: solid_lathe(part, [(r, -0.12), (r + 0.20, -0.12), (r + 0.20, 0.12), (r, 0.12)], "Livery" if k in (0, 33) else "Livery2", 64))
        for yy in ((ya + yb) / 2,):
            saddle_leg(part, x, yy, zc, r, "y")
    for x in (xb + 2.0, xb + L * 0.30, xb + L * 0.72, xa - 2.0):
        saddle_leg(part, x, ya, zc, r, "x")
        part.transformed(truck.along_x(x, ya, zc), lambda: solid_lathe(part, [(r, -0.1), (r + 0.16, -0.1), (r + 0.16, 0.1), (r, 0.1)], "Livery2", 64))
    for x in (xa - 1.2, xb + 1.6):
        saddle_leg(part, x, yb, zc, r, "x")
    for k in range(10):         # nervuras do bojo
        x = xb + L * 0.40 + L * 0.22 * k / 9
        part.transformed(truck.along_x(x, ya, zc), lambda: solid_lathe(part, [(r * 1.18, -0.05), (r * 1.18 + 0.14, -0.05), (r * 1.18 + 0.14, 0.05), (r * 1.18, 0.05)], "Livery", 64))
    # motor do ventilador, fora do tubo, com o eixo
    mx = x1 + 1.6
    R.rounded(part, mx + 2.0, ya, 2.0, 1.3, 0.2, D, D + 1.2, "Concrete", bevel=0.05)
    part.transformed(truck.along_x(mx + 0.6, ya, zc - 1.6), lambda: (solid_lathe(part, [(0.0, 0.0), (1.25, 0.0), (1.35, 0.2), (1.35, 2.6), (1.1, 2.9), (0.0, 2.9)], "Livery", 48),
                     [part.box_matrix(Matrix.Rotation(2 * math.pi * k / 24, 4, "Z") @ Matrix.Translation((1.40, 0, 1.4)) @ Matrix.Diagonal((0.16, 0.04, 2.2, 1)), "Livery2") for k in range(24)]))
    for dx in (1.2, 3.0):
        part.box((mx + dx, ya, D + 1.8), (0.4, 2.2, 1.3), "Livery2")
    part.tube((x1 - r + 0.3, ya, zc - 1.6), (mx + 0.7, ya, zc - 1.6), 0.18, "Metal", 20)
    test_hall(part, room0, room1, yb, zc, rt, level)


def saddle_leg(part, x, y, zc, r, axis):
    """Berço de concreto e aço sob o tubo."""
    for s in (-1, 1):
        o = (0.0, s * r * 0.75) if axis == "x" else (s * r * 0.75, 0.0)
        p = (0.0, s * r * 0.55) if axis == "x" else (s * r * 0.55, 0.0)
        part.beam((x + o[0], y + o[1], D + 0.3), (x + p[0], y + p[1], zc - r * 0.80), 0.35, "Livery2")
    size = (1.0, 2 * r, 0.5) if axis == "x" else (2 * r, 1.0, 0.5)
    part.box((x, y, D + 0.25), size, "Concrete")


def test_hall(part, x0, x1, y, zc, rt, level):
    """A sala do jato livre, aberta para +Y e para cima em vidro: o modelo do Kestrel 9 no pedestal, fumaça de linhas e o controle."""
    rng = seeded("jato")
    y0, y1 = y - 4.2, y + 5.6
    fl = D + 2.2
    top = zc + 4.0
    span(part, x0, x1, y0, y1, D, fl, "Concrete")
    for x in (x0, x1):          # paredes de ponta, com o furo do tubo
        rh = rt * 1.02 if x == x1 else rt * 1.28
        n = 48
        for k in range(n):
            a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
            def edge(a):
                c, s = math.cos(a), math.sin(a)
                ks = [((y1 - y) / c if c > 0 else (y0 - y) / c) if abs(c) > 1e-6 else 99, ((top - zc) / s if s > 0 else (fl - zc) / s) if abs(s) > 1e-6 else 99]
                t = min(v for v in ks if v > 0)
                return (y + c * t, zc + s * t)
            pa, pb = edge(a0), edge(a1)
            for nx in (-1, 1):
                part.quad([(x + nx * 0.1, y + rh * math.cos(a0), zc + rh * math.sin(a0)), (x + nx * 0.1, y + rh * math.cos(a1), zc + rh * math.sin(a1)), (x + nx * 0.1, *pb), (x + nx * 0.1, *pa)],
                          "Body" if nx * (x - (x0 + x1) / 2) > 0 else "Livery2", normal=(nx, 0, 0))
        for yy in (y0, y1):
            part.box((x, yy, (fl + top) / 2), (0.3, 0.3, top - fl), "Accent" if level == 2 else "Body")
    span(part, x0, x1, y0 - 0.1, y0 + 0.1, fl, top, "Body")
    for k in range(7):          # frente (+Y) só com caixilhos
        part.box((x0 + (x1 - x0) * k / 6, y1, (fl + top) / 2), (0.08, 0.12, top - fl), "Metal")
    for z in (fl + 0.05, fl + 2.6):
        part.box(((x0 + x1) / 2, y1, z), (x1 - x0, 0.12, 0.08), "Metal")
    span(part, x0 - 0.4, x1 + 0.4, y0 - 0.4, y1 + 0.5, top, top + 0.4, "Livery" if level == 3 else "Livery2")
    for k in range(3):
        span(part, x0 + 1.2 + k * 2.6, x0 + 2.4 + k * 2.6, y - 2.4, y + 3.6, top - 0.05, top - 0.02, "LightPanel")
    xm = (x0 + x1) / 2
    solid_lathe(part, [(0.9, fl), (0.9, fl + 0.12), (0.35, fl + 0.2), (0.14, fl + 0.4), (0.10, zc - 0.15)], "Metal", 32, (xm + 0.6, y))
    nose = Matrix.Translation((xm - 1.9 + 0.2, y, zc)) @ Matrix.Rotation(math.radians(90), 4, "Y")

    def model():
        solid_lathe(part, [(0.0, 0.0), (0.16, 0.0), (0.16, 3.0)], "GlossWhite", 40)
        part.lathe(artlib.ogive(0.16, 3.0, 0.7, 0.02, 20), "GlossWhite", 40)
        for a, b in ((1.5, 1.68), (2.2, 2.35), (3.0, 3.12)):
            part.lathe([(0.1612, a), (0.1612, b)], "Livery", 40)
        for k in range(9):
            a = 2 * math.pi * k / 8
            rr = 0.11 if k < 8 else 0.0
            part.lathe([(0.034, -0.10), (0.016, 0.0)], "Nozzle", 12, offset=(rr * math.cos(a), rr * math.sin(a)))
    part.transformed(nose, model)
    for k in range(7):          # linhas de fumaça contornando o modelo
        a = math.radians(20 + k * 23.3)
        c, s = math.cos(a), math.sin(a)
        pts = []
        for j in range(22):
            x = x1 - 0.3 - (x1 - x0 - 0.8) * j / 21
            u = (x - (xm + 1.1)) / 1.2
            d = 0.10 + 0.17 / (1 + math.exp(u * 4))
            pts.append((x, y + c * d * 1.35, zc + s * d * 1.35))
        part.sweep(pts, [0.008] * 22, "LightPanel", sides=5)
    for k in range(2):
        put(part, xm - 2.0 + k * 3.2, y1 - 1.4, fl, 90, lambda: R.console(part, rng, modern=level == 3))
    for k in range(10):
        span(part, x1 + 0.1, x1 + 1.3, y1 - 1.6 + k * 0.28, y1 - 1.32 + k * 0.28, D, fl - 0.22 * k, "Metal") if fl - 0.22 * k > D else None


def vacuum_chamber(part, level):
    """Câmara de vácuo esférica com a escotilha aberta para a frente, um motor lá dentro, o trilho de acesso, as bombas e os
    tanques de nitrogênio."""
    cx, cy, cz, r = P.SPHERE
    cz += D
    skin = "Metal" if level == 2 else "GlossWhite"
    hole = math.asin(3.0 / r)
    m = Matrix.Translation((cx, cy, cz)) @ Matrix.Rotation(math.radians(90), 4, "Y")       # +Z do torno vira +X
    arc = [(r * math.sin(a), r * math.cos(a)) for a in (hole + (math.pi - hole) * k / 40 for k in range(41))]
    arc[-1] = (0.0, -r)
    part.transformed(m, lambda: part.lathe(arc[::-1], skin, 96))
    part.transformed(m, lambda: part.lathe([(a * 0.975, z * 0.975) for a, z in arc], "Dark", 80))
    zf = r * math.cos(hole)
    part.transformed(m, lambda: solid_lathe(part, [(2.90, zf - 0.3), (2.90, zf + 0.5), (3.45, zf + 0.5), (3.45, zf + 0.2), (3.05, zf + 0.2), (3.05, zf - 0.1)], "Livery", 72))
    for k in range(36):
        a = 2 * math.pi * k / 36
        part.transformed(m @ Matrix.Translation((3.28 * math.cos(a), 3.28 * math.sin(a), zf + 0.5)), lambda: solid_lathe(part, [(0.07, 0.0), (0.07, 0.09), (0.0, 0.09)], "Dark", 6))
    for k in range(12):         # meridianos de reforço
        a = 2 * math.pi * k / 12
        pts = [m @ Vector(((r + 0.05) * math.sin(b) * math.cos(a), (r + 0.05) * math.sin(b) * math.sin(a), (r + 0.05) * math.cos(b))) for b in (hole + 0.15 + (math.pi - hole - 0.35) * j / 24 for j in range(25))]
        part.sweep(pts, [0.09] * 25, "Livery2", sides=6)
        car.put_ball(part, tuple(pts[0]), (0.10, 0.10, 0.10), "Livery2", seg=10)
    for b in (1.15, 1.75, 2.35):
        part.transformed(m, lambda: solid_lathe(part, [((r + 0.02) * math.sin(b) - 0.05, r * math.cos(b) - 0.12), ((r + 0.2) * math.sin(b), (r + 0.2) * math.cos(b) - 0.1), ((r + 0.2) * math.sin(b), (r + 0.2) * math.cos(b) + 0.1), ((r + 0.02) * math.sin(b) - 0.05, r * math.cos(b) + 0.12)], "Livery2", 80))
    # porta: calota aberta para o lado, na dobradiça
    hx, hy = cx + zf + 0.75, cy + 3.75      # o eixo da dobradiça: aberta, a porta fica de lado, virada para +Y
    door = Matrix.Translation((hx + 3.75, hy + 0.35, cz)) @ Matrix.Rotation(math.radians(90), 4, "Z") @ Matrix.Rotation(math.radians(90), 4, "Y")
    cap = [(3.3 * k / 12, 1.0 * (1 - (k / 12) ** 2)) for k in range(13)]
    part.transformed(door, lambda: (part.lathe(cap[::-1], skin, 64), part.lathe([(a, z - 0.12) for a, z in cap], "Dark", 64), solid_lathe(part, [(3.25, -0.2), (3.5, -0.2), (3.5, 0.12), (3.25, 0.12)], "Livery", 64)))
    for z in (-1.2, 1.2):
        part.beam((cx + zf + 0.2, cy + 3.35, cz + z), (hx, hy + 0.2, cz + z), 0.35, "Livery2")
        part.beam((hx, hy + 0.2, cz + z), (hx + 1.6, hy + 0.35, cz + z), 0.35, "Livery2")
        part.tube((hx, hy + 0.2, cz + z - 0.35), (hx, hy + 0.2, cz + z + 0.35), 0.16, "Metal", 18, caps=True)
    # pernas
    for k in range(10):
        a = 2 * math.pi * (k + 0.5) / 10
        px, py = cx + r * 0.94 * math.cos(a), cy + r * 0.94 * math.sin(a)
        part.tube((px, py, D), (px, py, cz - r * 0.30), 0.28, "Livery2", 18, caps=True)
        part.box((px, py, D + 0.2), (1.1, 1.1, 0.4), "Concrete")
        b = 2 * math.pi * (k + 1.5) / 10
        if k not in (0, 9):     # sem tirante na frente, por onde passa a rampa
            part.tube((px, py, D + 0.5), (cx + r * 0.94 * math.cos(b), cy + r * 0.94 * math.sin(b), cz - r * 0.45), 0.06, "Metal", 8)
    # por dentro: anel de luz, piso e o motor de vácuo pendurado
    part.transformed(m, lambda: solid_lathe(part, [(3.6, zf - 1.2), (3.9, zf - 1.2)], "LightPanel", 64))
    part.transformed(m, lambda: part.lathe([(3.2, -4.2), (3.6, -4.1)], "LightPanel", 64))
    fl = cz - 2.6
    span(part, cx - 5.0, cx + zf + 6.6, cy - 1.7, cy + 1.7, fl - 0.12, fl, "Metal")
    for s in (-1, 1):
        span(part, cx - 5.0, cx + zf + 6.6, cy + s * 0.9 - 0.05, cy + s * 0.9 + 0.05, fl, fl + 0.10, "Dark")
        rail(part, (cx + zf + 1.0, cy + s * 1.7, fl), (cx + zf + 6.6, cy + s * 1.7, fl))
    for x in (cx + zf + 2.0, cx + zf + 6.2):
        for s in (-1, 1):
            part.box((x, cy + s * 1.4, (D + fl) / 2), (0.25, 0.25, fl - D), "Livery2")
        part.beam((x, cy - 1.4, D + 0.4), (x, cy + 1.4, fl - 0.3), 0.10, "Metal")
    part.tube((cx, cy, cz + r * 0.96), (cx, cy, cz + 2.9), 0.10, "Metal", 14)
    part.transformed(Matrix.Translation((cx, cy, cz + 2.0)) @ Matrix.Diagonal((1.5, 1.5, 1.5, 1.0)), lambda: X.engine(part))
    steps = int((fl - D) / 0.22)
    for k in range(steps):
        part.box((cx + zf + 6.8, cy - 1.2, fl - 0.11 - k * 0.22), (0.9, 0.9, 0.04), "Metal") if k == 0 else part.box((cx + zf + 6.8, cy - 1.2 - k * 0.26, fl - 0.11 - k * 0.22), (0.9, 0.27, 0.04), "Metal")
    for dx in (-0.48, 0.48):
        part.beam((cx + zf + 6.8 + dx, cy - 1.2, fl), (cx + zf + 6.8 + dx, cy - 1.2 - steps * 0.26, D), 0.07, "Livery2", height=0.26)
        part.beam((cx + zf + 6.8 + dx, cy - 1.2, fl + 1.0), (cx + zf + 6.8 + dx, cy - 1.2 - steps * 0.26, D + 1.0), 0.05, "Accent")
    # bombas e criogenia
    for k in range(4):
        y = cy - 7.0 + k * 4.6
        x = cx - r - 4.0
        part.transformed(truck.along_x(x - 1.2, y, D + 1.1), lambda: solid_lathe(part, [(0.0, 0.0), (0.62, 0.0), (0.66, 0.1), (0.66, 1.9), (0.5, 2.1), (0.0, 2.1)], ("Livery", "Accent")[k % 2], 32))
        R.rounded(part, x, y, 1.6, 0.8, 0.08, D, D + 0.45, "Concrete", bevel=0.04)
        pipe(part, [(x + 0.4, y, D + 1.7), (x + 0.4, y, D + 3.4 + 0.3 * k), (cx - r * 0.86, cy + (y - cy) * 0.5, D + 3.4 + 0.3 * k)], 0.22, "Metal")
    for k in range(2):
        S.vessel(part, cx - 2.5 + k * 5.0, cy - 10.4, 1.25, 7.5, "GlossWhite")
        pipe(part, [(cx - 2.5 + k * 5.0, cy - 9.2, D + 2.2), (cx - 2.5 + k * 5.0, cy - 6.4, D + 2.2), (cx - 2.5 + k * 5.0, cy - 5.6, cz - 4.0)], 0.10, "Body")


# --- Nível 3 -----------------------------------------------------------------------------------------------------------------------

def glass_bar(part, L, W, z0, fh, rng, index):
    """Um dos três volumes: dois andares de vidro com lâminas, a ponta +X aberta em pé-direito duplo e o terraço com jardim."""
    h = 2 * fh
    z1 = z0 + h
    span(part, -L / 2, L / 2 - 9.0, -W / 2 + 0.9, W / 2 - 0.9, z0 + 0.3, z1 - 0.3, "Dark")
    for z, e in ((z0, 0.0), (z0 + fh, -0.5), (z1, 0.0)):
        xb = L / 2 + e if z != z0 + fh else L / 2 - 9.0
        span(part, -L / 2 - e, xb, -W / 2 - e, W / 2 + e, z - 0.18, z + 0.22, "Body")
    span(part, -L / 2 + 0.1, L / 2 - 0.1, -W / 2 + 0.1, W / 2 - 0.1, z0 - 0.24, z0 - 0.18, "Oak")        # forro de madeira por baixo
    for s in (-1, 1):
        span(part, -L / 2, L / 2, s * W / 2, s * (W / 2 + 0.05), z1 - 0.18, z1 + 0.22, "Livery")
        for f in range(2):
            za, zb = z0 + f * fh + 0.22, z0 + (f + 1) * fh - 0.18
            span(part, -L / 2 + 0.4, L / 2 - 9.0, s * (W / 2 - 0.85), s * (W / 2 - 0.80), za, zb, "Glass")
            for k in range(9):
                if rng.random() < 0.5:
                    xa = -L / 2 + 1.4 + k * 3.0
                    part.box((xa + 1.0, s * (W / 2 - 0.79), zb - 0.3), (2.0, 0.012, 0.08), "LightPanel")
        n = 46
        for k in range(n + 1):
            x = -L / 2 + 0.2 + (L - 0.4) * k / n
            d = 0.35 + 0.45 * (0.5 + 0.5 * math.sin(k * 0.33 + index * 2 + (0 if s > 0 else 1.5)))
            part.box((x, s * (W / 2 - 0.35), (z0 + z1) / 2), (0.07, d, h - 0.35), "Body" if k % 9 else "Oak")
    span(part, -L / 2 + 0.25, -L / 2 + 0.3, -W / 2 + 0.6, W / 2 - 0.6, z0 + 0.22, z1 - 0.18, "Glass")
    for k in range(9):
        part.box((-L / 2 + 0.2, -W / 2 + 0.8 + k * (W - 1.6) / 8, (z0 + z1) / 2), (0.14, 0.08, h - 0.4), "Metal")
    # a ponta aberta
    xo = L / 2 - 9.0
    span(part, xo - 0.1, xo, -W / 2 + 0.9, W / 2 - 0.9, z0 + 0.22, z1 - 0.18, "Oak" if index == 0 else "Body")
    for k in range(8):
        y = -W / 2 + 0.35 + k * (W - 0.7) / 7
        part.box((L / 2 - 0.25, y, (z0 + z1) / 2), (0.14, 0.07, h - 0.4), "Metal")
    part.box((L / 2 - 0.25, 0, z0 + fh), (0.12, W - 0.6, 0.08), "Metal")
    for k in range(4):
        span(part, xo + 0.8 + k * 2.1, xo + 1.0 + k * 2.1, -W / 2 + 1.4, W / 2 - 1.4, z1 - 0.24, z1 - 0.19, "LightPanel")
    fl = z0 + 0.22
    # mezanino com guarda-corpo
    span(part, xo, xo + 2.6, -W / 2 + 0.9, W / 2 - 0.9, z0 + fh - 0.15, z0 + fh + 0.15, "Body")
    rail(part, (xo + 2.6, -W / 2 + 1.0, z0 + fh + 0.15), (xo + 2.6, W / 2 - 1.0, z0 + fh + 0.15), "Metal")
    for k in range(5):
        y = -W / 2 + 2.2 + k * (W - 4.4) / 4
        put(part, xo + 1.1, y, z0 + fh + 0.15, 0, lambda: R.console(part, rng, modern=True))
    if index == 0:
        R.sign(part, "CENTRO DE P&D", L / 2 - 0.05, 0.0, z0 + fh, 1.15, "Livery", depth=0.16)
    if index == 0:              # átrio: motores em exposição, telão e o jipe-robô
        put(part, xo + 5.2, -4.2, fl, 20, lambda: X.engine_stand(part, wheels=False))
        put(part, xo + 5.4, 4.4, fl, -150, lambda: X.rover(part, rng))
        part.lathe([(2.2, fl), (2.2, fl + 0.10), (0.0, fl + 0.10)], "GlossWhite", 48, offset=(xo + 5.2, -4.2), smooth=False)
        put(part, xo + 0.02, 0.0, fl + 0.5, 0, lambda: R.screen(part, R.flat(), -5.5, 5.5, 0, 2.9, "orbit", rng))
        for k in range(3):
            x, y, z = xo + 4.0 + k * 1.6, -1.2 + k * 1.4, z1 - 2.6 - 0.4 * k
            part.tube((x, y, z + 0.1), (x, y, z1 - 0.2), 0.006, "Dark", 6)
            put(part, x, y, z, 40 * k, lambda: X.drone(part))
    elif index == 1:            # linha de braços robóticos montando um satélite
        for k in range(4):
            x, y = xo + 4.2 + (k % 2) * 3.0, (-1 if k < 2 else 1) * 2.4
            put(part, x, y, fl, 90 if k < 2 else -90, lambda: X.robot_arm(part, (0, 22, 62, 45), "Accent", 1.25))
        R.rounded(part, xo + 5.7, 0, 1.6, 0.8, 0.1, fl, fl + 0.8, "Livery2", bevel=0.03)
        R.rounded(part, xo + 5.7, 0, 0.7, 0.6, 0.06, fl + 0.8, fl + 2.0, "Foil", bevel=0.03)
        for s in (-1, 1):
            span(part, xo + 5.7 + s * 0.7, xo + 5.7 + s * 1.9, -0.5, 0.5, fl + 1.35, fl + 1.39, "Solar")
        put(part, xo + 0.02, 0.0, fl + 0.5, 0, lambda: R.screen(part, R.flat(), -5.0, 5.0, 0, 2.9, "ascent", rng))
    else:                       # escritório panorâmico
        for k in range(6):
            put(part, xo + 4.2 + (k % 2) * 2.4, -4.4 + (k // 2) * 4.4, fl, 0, lambda: R.console(part, rng, modern=True))
        put(part, xo + 0.02, 0.0, fl + 0.5, 0, lambda: R.screen(part, R.flat(), -5.5, 5.5, 0, 2.9, "map", rng))


def stacked_tower(part):
    """Os três volumes de vidro empilhados e girados em volta do núcleo, com os terraços plantados e a antena."""
    t = P.TOWER
    cx, cy, L, W, fh = t["x"], t["y"], t["length"], t["width"], t["floor"]
    rng = seeded("torre")
    step = 2 * fh + 0.9
    span_r = math.hypot(L, W) / 2
    part.lathe([(span_r + 0.6, D), (span_r + 0.6, D + 0.12), (span_r - 0.4, D + 0.12), (span_r - 0.4, D + 0.24), (0.0, D + 0.24)], "Concrete", 96, offset=(cx, cy), smooth=False)
    for k, a in enumerate(t["angles"]):
        z0 = D + 0.5 + k * step
        m = Matrix.Translation((cx, cy, 0)) @ Matrix.Rotation(math.radians(a), 4, "Z")
        part.transformed(m, lambda: glass_bar(part, L, W, z0, fh, rng, k))
        ztop = z0 + 2 * fh + 0.22
        nxt = math.radians(t["angles"][k + 1] - a) if k < 2 else None

        def covered(x, y):
            """O ponto do terraço está sob o volume de cima?"""
            if nxt is None:
                return False
            u, v = x * math.cos(nxt) + y * math.sin(nxt), -x * math.sin(nxt) + y * math.cos(nxt)
            return abs(u) < L / 2 + 0.6 and abs(v) < W / 2 + 0.6

        def terrace():
            R.lawn(part, -L / 2 + 0.5, L / 2 - 0.5, -W / 2 + 0.5, W / 2 - 0.5, ztop - 0.05, rng, density=10.0, curb=False, hole=covered)
            for s in (-1, 1):
                rail(part, (-L / 2 + 0.2, s * (W / 2 - 0.2), ztop), (L / 2 - 0.2, s * (W / 2 - 0.2), ztop), "Metal")
                rail(part, (s * (L / 2 - 0.2), -W / 2 + 0.2, ztop), (s * (L / 2 - 0.2), W / 2 - 0.2, ztop), "Metal")
            done = 0
            while done < (7 if k < 2 else 9):
                x, y = rng.uniform(-L / 2 + 2, L / 2 - 2), rng.uniform(-W / 2 + 1.8, W / 2 - 1.8)
                if not covered(x, y) and not covered(x * 0.92, y * 0.92) and (k < 2 or math.hypot(x, y) > 5.5):
                    put(part, x, y, ztop, rng.uniform(0, 360), lambda: R.tree(part, rng, rng.uniform(3.2, 4.6), rng.uniform(1.3, 1.8), 1500))
                    done += 1
        part.transformed(m, terrace)
    top = D + 0.5 + 3 * step
    part.lathe([(3.6, D + 0.5 + step * 2 + 2 * fh), (3.6, top + 2.4)], "Glass", 48, offset=(cx, cy))
    for k in range(16):
        a = 2 * math.pi * k / 16
        part.box((cx + 3.65 * math.cos(a), cy + 3.65 * math.sin(a), top + 0.9), (0.12, 0.08, 3.0), "Body", rotation_z=a)
    solid_lathe(part, [(4.1, top + 2.4), (4.1, top + 2.8), (0.0, top + 3.1)], "Body", 48, (cx, cy))
    part.lathe([(4.12, top + 2.4), (4.12, top + 2.8)], "Livery", 48, offset=(cx, cy))
    part.lathe([(0.55, top + 3.0), (0.22, P.SPIRE_Z - 4.0), (0.08, P.SPIRE_Z - 0.4), (0.0, P.SPIRE_Z - 0.4)], "Body", 24, offset=(cx, cy))
    part.lathe([(0.0, P.SPIRE_Z - 0.4), (0.18, P.SPIRE_Z - 0.4), (0.18, P.SPIRE_Z - 0.1), (0.0, P.SPIRE_Z)], "Lamp", 16, offset=(cx, cy))


def mars_height(x, y):
    """O relevo do pátio: ondulação suave, duas dunas e uma cratera."""
    z = 0.28 * math.sin(x * 0.21 + 1.0) * math.cos(y * 0.17) + 0.14 * math.sin(x * 0.53 + y * 0.41)
    for cx, cy, h, a, b in ((-14.0, 13.0, 1.7, 8.0, 3.6), (15.0, -14.0, 1.3, 4.0, 8.5), (4.0, 19.0, 1.0, 9.0, 3.0)):
        u = ((x - cx) / a) ** 2 + ((y - cy) / b) ** 2
        z += h * math.exp(-u)
    d = math.hypot(x - 9.0, y - 4.0)
    z += 0.95 * math.exp(-((d - 5.6) / 1.5) ** 2) - 1.0 * math.exp(-(d / 4.2) ** 4)
    return z


def mars_yard(part):
    """Pátio de Marte: solo vermelho com dunas, cratera e pedras, dois jipes-robôs com rastro, a passarela dos visitantes e refletores."""
    rng = seeded("marte")
    x0, x1, y0, y1 = P.solid("Marte")
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    base = D + 1.55             # acima do fundo da cratera
    n = 96
    fade = lambda x, y: min(1.0, (x1 - 0.6 - x) / 3.0, (x - x0 - 0.6) / 3.0, (y1 - 0.6 - y) / 3.0, (y - y0 - 0.6) / 3.0)  # noqa: E731
    ground = lambda x, y: base + mars_height(x - cx, y - cy) * max(0.0, fade(x, y))  # noqa: E731
    xs = [x0 + 0.5 + (x1 - x0 - 1.0) * k / n for k in range(n + 1)]
    ys = [y0 + 0.5 + (y1 - y0 - 1.0) * k / n for k in range(n + 1)]
    part.grid([[(x, y, ground(x, y)) for y in ys] for x in xs], "Regolith", colors=[[(rng.random(), 0.0) for _ in ys] for _ in xs])
    for a, b, c, d in ((x0, x1, y0, y0 + 0.5), (x0, x1, y1 - 0.5, y1), (x0, x0 + 0.5, y0, y1), (x1 - 0.5, x1, y0, y1)):
        span(part, a, b, c, d, D, D + 1.95, "Concrete")
        span(part, a - 0.03, b + 0.03, c - 0.03, d + 0.03, D + 1.65, D + 1.80, "Livery")
    for k in range(150):
        x, y = rng.uniform(x0 + 1.5, x1 - 1.5), rng.uniform(y0 + 1.5, y1 - 1.5)
        X.rock(part, x, y, ground(x, y), rng.uniform(0.10, 0.42) if k > 12 else rng.uniform(0.6, 1.25), rng, "Regolith" if k % 4 else "Bark")
    # jipes-robôs e os rastros
    for (rx, ry), yaw, length in (((cx - 8.0, cy - 6.0), 25, 17.0), ((cx + 3.6, cy + 12.2), 160, 14.0)):
        a = math.radians(yaw)
        c, s = math.cos(a), math.sin(a)
        for side in (-1, 1):
            pts = []
            for k in range(46):
                d = length * k / 45
                bend = 0.020 * d * d
                x, y = rx - c * d - s * (side * 1.15 + bend), ry - s * d + c * (side * 1.15 + bend)
                if x0 + 1 < x < x1 - 1 and y0 + 1 < y < y1 - 1:
                    pts.append((x, y))
            for p, q in zip(pts, pts[1:]):
                v = Vector((q[0] - p[0], q[1] - p[1], 0))
                o = Vector((-v.y, v.x, 0)).normalized() * 0.17
                mid = Vector(((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, 0)) + v * 0.18
                quad = [mid - o - v * 0.18, mid + o - v * 0.18, mid + o + v * 0.12, mid - o + v * 0.12]
                part.quad([(w.x, w.y, ground(w.x, w.y) + 0.018) for w in quad], "Bark", normal=(0, 0, 1))
        put(part, rx, ry, ground(rx, ry) + 0.02, yaw, lambda: X.rover(part, rng))
    # passarela em arco dos visitantes
    pts = []
    for k in range(41):
        t = k / 40
        pts.append(Vector((x0 + 1.0 + (x1 - x0 - 2.0) * t, y0 + 8.0 + 5.0 * math.sin(math.pi * t), D + 1.97 + 2.6 * math.sin(math.pi * t) ** 0.8)))
    for p, q in zip(pts, pts[1:]):
        o = Vector((-(q - p).y, (q - p).x, 0)).normalized()
        part.quad([p - o * 0.9, q - o * 0.9, q + o * 0.9, p + o * 0.9], "Oak", normal=(0, 0, 1))
        part.quad([v - Vector((0, 0, 0.14)) for v in (p - o * 0.9, q - o * 0.9, q + o * 0.9, p + o * 0.9)], "Body", normal=(0, 0, -1))
        for s in (-1, 1):
            e0, e1 = p + o * s * 0.9, q + o * s * 0.9
            part.quad([e0, e1, e1 - Vector((0, 0, 0.14)), e0 - Vector((0, 0, 0.14))], "Livery", normal=o * s)
            part.beam(e0, e0 + Vector((0, 0, 1.0)), 0.035, "Metal")
            for z in (0.5, 1.0):
                part.beam(e0 + Vector((0, 0, z)), e1 + Vector((0, 0, z)), 0.035, "Metal")
    for xe, way in ((x0 + 1.0, -1), (x1 - 1.0, 1)):     # escadas de acesso, por fora da mureta
        for k in range(10):
            za = D + 1.97 - 0.197 * k
            span(part, xe + way * (0.9 + k * 0.28), xe + way * (1.20 + k * 0.28), y0 + 7.1, y0 + 8.9, D, za, "Concrete")
        span(part, xe, xe + way * 0.95, y0 + 7.1, y0 + 8.9, D + 1.85, D + 1.97, "Concrete")
    for k in (8, 16, 24, 32):
        p = pts[k]
        solid_lathe(part, [(0.22, ground(p.x, p.y) - 0.3), (0.13, p.z - 0.2)], "Body", 20, (p.x, p.y))
    for x, y in ((x0 + 0.25, y1 - 0.25), (x1 - 0.25, y1 - 0.25), (x1 - 0.25, y0 + 0.25), (x0 + 0.25, y0 + 0.25)):
        S.mast(part, x, y, 11.0, lights=True)


def geodesic(part):
    """Cúpula geodésica com o habitat: dois módulos, a estufa iluminada e o chão vermelho."""
    cx, cy, r = P.DOME
    rng = seeded("cupula")
    phi = (1 + math.sqrt(5)) / 2
    v = [Vector(p).normalized() for p in ((-1, phi, 0), (1, phi, 0), (-1, -phi, 0), (1, -phi, 0), (0, -1, phi), (0, 1, phi), (0, -1, -phi), (0, 1, -phi), (phi, 0, -1), (phi, 0, 1), (-phi, 0, -1), (-phi, 0, 1))]
    tilt = Vector(v[5]).rotation_difference(Vector((0, 0, 1)))
    v = [tilt @ p for p in v]
    faces = ((0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9),
             (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1))
    f = 4
    base = D + 1.0
    edges, tris, nodes = {}, [], {}
    key = lambda p: tuple(round(c, 3) for c in p)  # noqa: E731
    for a, b, c in faces:
        pt = {}
        for i in range(f + 1):
            for j in range(f + 1 - i):
                p = (v[a] * (f - i - j) + v[b] * i + v[c] * j).normalized()
                pt[i, j] = p
        for i in range(f):
            for j in range(f - i):
                tris.append((pt[i, j], pt[i + 1, j], pt[i, j + 1]))
                if i + j < f - 1:
                    tris.append((pt[i + 1, j], pt[i + 1, j + 1], pt[i, j + 1]))
    low = -0.06
    world = lambda p, k=1.0: Vector((cx + r * k * p.x, cy + r * k * p.y, base + max(0.0, r * k * p.z)))  # noqa: E731
    for t in tris:
        if min(p.z for p in t) < low - 0.16 or max(p.z for p in t) < 0.02:
            continue
        for p, q in zip(t, t[1:] + t[:1]):
            edges.setdefault(tuple(sorted((key(p), key(q)))), (p, q))
            nodes.setdefault(key(p), p)
        mid = (t[0] + t[1] + t[2]) / 3
        if mid.x < 0.30 or mid.z > 0.80:            # a frente fica sem placas, para ver o interior
            if rng.random() < (0.62 if mid.x < 0 else 0.30):
                q = [world(p, 0.995).lerp(world(mid.normalized(), 0.995), 0.05) for p in t]
                part.quad(q, "Glass", normal=mid)
                part.quad(q, "Glass", normal=-mid)
    for p, q in edges.values():
        part.tube(world(p), world(q), 0.085, "Body", 8)
    for p in nodes.values():
        w = world(p)
        car.put_ball(part, (w.x, w.y, w.z), (0.20, 0.20, 0.20), "Livery", seg=10)
    solid_lathe(part, [(r + 0.6, D), (r + 0.6, base), (r - 0.5, base), (r - 0.5, D + 0.5)], "Concrete", 96, (cx, cy))
    part.lathe([(r + 0.61, base - 0.35), (r + 0.61, base - 0.1)], "Livery", 96, offset=(cx, cy))
    part.lathe([(r - 0.5, D + 0.5), (r * 0.5, D + 0.62), (0.0, D + 0.55)], "Regolith", 72, offset=(cx, cy))
    g = D + 0.58
    for k in range(45):
        a, d = rng.uniform(0, 2 * math.pi), rng.uniform(5, r - 1.5)
        X.rock(part, cx + d * math.cos(a), cy + d * math.sin(a), g, rng.uniform(0.12, 0.5), rng, "Regolith" if k % 4 else "Bark")
    habitat(part, cx - 3.5, cy - 4.4, g, rng)
    greenhouse(part, cx + 1.0, cy + 6.2, g, rng)
    put(part, cx + 8.2, cy - 2.0, g, -20, lambda: X.rover(part, rng))


def habitat(part, x, y, g, rng):
    """Dois módulos cilíndricos ligados por um nó com a eclusa, sobre pernas, com painéis solares."""
    z = g + 2.5
    r = 1.75
    for dy in (-3.4, 3.4):
        m = truck.along_x(x - 4.2, y + dy, z)
        part.transformed(m, lambda: solid_lathe(part, [(0.0, -0.25), (1.2, -0.25), (r, 0.35)], "GlossWhite", 56))
        part.transformed(m, lambda: part.lathe([(r, 0.35), (r, 7.6)], "GlossWhite", 56))
        part.transformed(m, lambda: solid_lathe(part, [(r, 7.6), (1.2, 8.2), (0.0, 8.2)], "GlossWhite", 56))
        for a in (0.4, 2.8, 5.2, 7.5):
            part.transformed(m, lambda: solid_lathe(part, [(r, a), (r + 0.06, a), (r + 0.06, a + 0.12), (r, a + 0.12)], "Livery2", 56))
        part.transformed(m, lambda: part.lathe([(r + 0.005, 3.2), (r + 0.005, 4.6)], "Livery", 56))
        for k in range(3):      # escotilhas com luz
            xx = x - 2.6 + k * 2.4
            for s in (-1, 1):
                q = Matrix.Translation((xx, y + dy + s * r * 0.96, z + 0.35)) @ Matrix.Rotation(math.radians(-90 * s), 4, "X")
                part.transformed(q, lambda: (solid_lathe(part, [(0.30, 0.0), (0.42, 0.0), (0.42, 0.14), (0.30, 0.14)], "Metal", 28), solid_lathe(part, [(0.31, 0.06), (0.0, 0.06)], "LightPanel", 24)))
        for xx in (x - 3.2, x + 2.8):
            for s in (-1, 1):
                part.tube((xx, y + dy + s * 1.1, z - 1.35), (xx, y + dy + s * 1.7, g), 0.07, "Metal", 12)
                solid_lathe(part, [(0.28, g), (0.28, g + 0.06), (0.0, g + 0.08)], "Metal", 22, (xx, y + dy + s * 1.7))
        for k in range(2):
            xa = x - 3.4 + k * 3.6
            part.box((xa + 1.5, y + dy, z + r + 0.35), (3.0, 2.4, 0.05), "Solar")
            part.box((xa + 1.5, y + dy, z + r + 0.31), (3.08, 2.48, 0.04), "Metal")
            part.box((xa + 1.5, y + dy, z + r + 0.12), (0.1, 0.1, 0.4), "Metal")
    part.tube((x + 1.6, y - 2.0, z), (x + 1.6, y + 2.0, z), 1.15, "GlossWhite", 40)
    part.tube((x + 1.6, y - 1.8, z), (x + 1.6, y - 1.6, z), 1.22, "Accent", 40, caps=True)
    part.tube((x + 1.6, y + 1.6, z), (x + 1.6, y + 1.8, z), 1.22, "Accent", 40, caps=True)
    m = truck.along_x(x + 2.4, y, z)
    part.transformed(m, lambda: (solid_lathe(part, [(0.95, 0.0), (0.95, 0.9), (0.80, 0.9), (0.80, 0.75), (0.0, 0.75)], "Livery", 36), solid_lathe(part, [(0.22, 0.76), (0.28, 0.76), (0.28, 0.84), (0.22, 0.84)], "Metal", 24)))
    span(part, x + 3.2, x + 4.6, y - 0.8, y + 0.8, z - 1.05, z - 0.98, "Metal")
    n = 7
    for k in range(n):
        span(part, x + 4.6 + k * 0.28, x + 4.86 + k * 0.28, y - 0.7, y + 0.7, z - 1.05 - (k + 1) * (z - 1.0 - g) / n, z - 1.01 - (k + 1) * (z - 1.0 - g) / n, "Metal")


def greenhouse(part, x, y, g, rng):
    """Estufa: prateleiras de cultivo sob luz, dentro de um meio cilindro de arcos."""
    L, r = 9.0, 2.5
    for k in range(10):
        xx = x - L / 2 + L * k / 9
        pts = [(xx, y + r * math.cos(a), g + r * math.sin(a)) for a in (math.pi * j / 16 for j in range(17))]
        part.sweep(pts, [0.05] * 17, "Body", sides=8)
    for a in (0.6, 1.57, 2.54):
        part.tube((x - L / 2, y + r * math.cos(a), g + r * math.sin(a)), (x + L / 2, y + r * math.cos(a), g + r * math.sin(a)), 0.035, "Body", 8)
    for dy in (-1.3, 0.0, 1.3):
        for lv in range(2 if dy else 3):
            z = g + 0.45 + lv * 0.75
            span(part, x - L / 2 + 0.5, x + L / 2 - 0.5, y + dy - 0.35, y + dy + 0.35, z - 0.10, z, "GlossWhite")
            span(part, x - L / 2 + 0.5, x + L / 2 - 0.5, y + dy - 0.05, y + dy + 0.05, z + 0.56, z + 0.59, "ScreenWarm" if dy else "LightPanel")
            for _ in range(230):
                px, py = rng.uniform(x - L / 2 + 0.6, x + L / 2 - 0.6), rng.uniform(y + dy - 0.28, y + dy + 0.28)
                R.leaf(part, (px, py, z), (rng.uniform(-0.12, 0.12), rng.uniform(-0.12, 0.12), rng.uniform(0.12, 0.34)), 0.045, rng, rng.uniform(0.0, 0.1))
        for xx in (x - L / 2 + 0.5, x, x + L / 2 - 0.5):
            part.box((xx, y + dy, g + 1.0), (0.05, 0.05, 2.0), "Metal")


def landing_pad(part):
    """A área de pouso, marcada, com o protótipo em pé, o braço umbilical e os tanques."""
    cx, cy, r = P.PAD
    solid_lathe(part, [(r, D), (r, D + 0.2), (0.0, D + 0.2)], "Concrete", 96, (cx, cy))
    z = D + 0.206
    part.lathe([(r - 0.8, z), (r - 1.5, z)], "Livery", 96, offset=(cx, cy))
    part.lathe([(7.2, z), (6.8, z)], "Body", 96, offset=(cx, cy))
    part.lathe([(4.0, z), (0.0, z)], "Dark", 72, offset=(cx, cy))
    for k in range(4):
        a = math.pi / 2 * k
        part.box((cx + 9.3 * math.cos(a), cy + 9.3 * math.sin(a), z), (3.6, 0.5, 0.008), "Body", rotation_z=a)
    for k in range(24):
        a = 2 * math.pi * k / 24
        solid_lathe(part, [(0.12, D + 0.2), (0.10, D + 0.30), (0.0, D + 0.31)], "LightPanel" if k % 2 else "Accent", 14, (cx + (r - 0.4) * math.cos(a), cy + (r - 0.4) * math.sin(a)))
    put(part, cx, cy, D + 0.2, 20, lambda: X.hopper(part, P.HOPPER_H, 2.1))
    # torre umbilical
    tx, ty = cx - 9.2, cy + 6.0
    for sx in (-1, 1):
        for sy in (-1, 1):
            part.box((tx + sx * 0.8, ty + sy * 0.8, D + 6.2), (0.18, 0.18, 12.0), "Accent")
    for k in range(6):
        za, zb = D + 0.2 + k * 2.0, D + 0.2 + (k + 1) * 2.0
        for s in (-1, 1):
            part.beam((tx - 0.8, ty + s * 0.8, za), (tx + 0.8, ty + s * 0.8, zb), 0.09, "Accent")
            part.beam((tx + s * 0.8, ty - 0.8, za), (tx + s * 0.8, ty + 0.8, zb), 0.09, "Accent")
        part.box((tx, ty, zb), (1.7, 1.7, 0.08), "Metal")
    d = Vector((cx - tx, cy - ty, 0))
    e = Vector((tx, ty, D + 9.6)) + d.normalized() * (d.length - 2.5)
    part.beam((tx, ty, D + 9.6), e, 0.35, "Livery", height=0.5)
    part.sweep([(tx, ty, D + 9.2), Vector((tx, ty, D + 8.0)).lerp(e, 0.5), e - Vector((0, 0, 0.3))], [0.09] * 3, "Dark", sides=10)
    for k in range(3):
        S.vessel(part, cx - 11.0 + k * 3.2, cy + 12.0 + 0.4 * k, 1.1, 5.5, "GlossWhite")


def plaza(part, level):
    """O jardim do nível 2, com árvores e bancos, e a praça do 3, com a exposição."""
    rng = seeded("praca")
    if level == 2:
        x0, x1, y0, y1 = P.solid("Jardim")
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        hole = lambda x, y: abs(y - cy) < 1.5 or math.hypot(x - cx, y - cy) < 4.4  # noqa: E731
        R.lawn(part, x0, x1, y0, y1, D, rng, hole=hole)
        for dx in (-12.5, -6.5, 6.5, 12.5):
            for dy in (-8.5, 8.5):
                put(part, cx + dx, cy + dy, D, rng.uniform(0, 360), lambda: R.tree(part, rng, rng.uniform(5.5, 7.5), rng.uniform(2.2, 2.9)))
        solid_lathe(part, [(1.9, D), (1.9, D + 0.5), (0.0, D + 0.5)], "Concrete", 48, (cx, cy))
        put(part, cx, cy, D + 0.5, 30, lambda: X.engine_stand(part, wheels=False))
        for k in range(6):
            a = math.radians(60 * k + 30)
            put(part, cx + 3.5 * math.cos(a), cy + 3.5 * math.sin(a), D, math.degrees(a) + 180, lambda: R.bench(part))
        for x in (x0 - 1.2, x1 + 1.2):
            put(part, x, cy + 3.0, D, 0, lambda: R.lamp_post(part, 5.0))
        return
    x0, x1, y0, y1 = P.solid("Praca")
    cy = (y0 + y1) / 2
    strips = [(y0, y0 + 7.0), (y1 - 7.0, y1)]
    for ya, yb in strips:
        for k in range(3):
            xa = x0 + k * 18.2
            R.lawn(part, xa, xa + 16.4, ya, yb, D, rng, density=22.0)
            for j in range(3):
                put(part, xa + 2.8 + j * 5.4, (ya + yb) / 2 + rng.uniform(-0.8, 0.8), D, rng.uniform(0, 360), lambda: R.tree(part, rng, rng.uniform(5.5, 8.0), rng.uniform(2.2, 2.9), 4000))
            for j in range(5):
                shrub(part, xa + 1.4 + j * 3.4, ya + 1.0 if ya < cy else yb - 1.0, D + 0.05, rng.uniform(0.45, 0.75), rng, 300)
    for k in range(13):         # piso de faixas
        span(part, x0 + k * 4.2, x0 + k * 4.2 + 0.35, y0 + 7.4, y1 - 7.4, D + 0.002, D + 0.012, "Livery2")
    items = [lambda: X.engine_stand(part, wheels=False), lambda: X.rover(part, rng), lambda: X.hopper(part, 7.0, 0.75), lambda: X.robot_arm(part, (200, 5, 80, 50), "Livery", 1.8)]
    for k, f in enumerate(items):
        x = x0 + 7.0 + k * 13.0
        solid_lathe(part, [(2.8, D), (2.8, D + 0.45), (2.6, D + 0.55), (0.0, D + 0.55)], "GlossWhite", 64, (x, cy))
        part.lathe([(2.81, D + 0.12), (2.81, D + 0.20)], "LightPanel", 64, offset=(x, cy))
        put(part, x, cy, D + 0.55, (30, -20, 0, 0)[k], f)
        for s in (-1, 1):
            put(part, x + 6.5, cy + s * 5.0, D, 90, lambda: R.bench(part, 2.2))
            put(part, x + 6.5, cy + s * 6.3, D, 0, lambda: R.lamp_post(part, 4.4))


# --- Montagem por nível ------------------------------------------------------------------------------------------------------------------

def build_level(level):
    part = artlib.Part(P.asset(level))
    B.slab(part, P.footprint(level), f"ped{level}")
    garage(part, level)
    if level == 1:
        backyard(part)
    else:
        memorial(part, level)
        laboratories(part, level)
        wind_tunnel(part, level)
        vacuum_chamber(part, level)
        M.parking(part, P.solid("Vagas"), seeded("vagas-ped"), covered=level == 3)
        plaza(part, level)
    if level == 3:
        stacked_tower(part)
        mars_yard(part)
        geodesic(part)
        landing_pad(part)
        M.grove(part, P.solid("Bosque"))
    for x, y, top in P.masts(level):
        M.lattice_mast(part, x, y, top, w=0.45, guys=False)
    check_rooms(part, level)
    m = K.FBX_MIRROR_Y
    obj = part.build(mirror_y=m)
    for bay in P.bays(level):
        artlib.socket(obj, f"{P.SOCKET_PREFIX}{bay.name}", (bay.x_engines, bay.y, bay.rocket.axis_z), m)
    for name, (loc, _) in P.logo_sockets(level).items():
        artlib.socket(obj, name, loc, m)
    return obj


def check_rooms(part, level):
    """O ponto de vista de cada sala está livre, e de lá se vê o interior: olhando para −X, o raio entra pelo menos 2 m."""
    from mathutils.bvhtree import BVHTree  # noqa: PLC0415
    tree = BVHTree.FromBMesh(part.bm)
    for bay in P.bays(level):
        eye = Vector((bay.x_engines, bay.y, bay.rocket.axis_z))
        near = tree.find_nearest(eye)[3]
        deep = sorted(tree.ray_cast(eye, Vector((-1, dy, dz)).normalized())[3] or 99.0 for dy in (-0.3, -0.1, 0.1, 0.3) for dz in (-0.1, 0.1))
        print(f"N{level} vista {bay.name}: folga {near:.2f} m, profundidade {deep[len(deep) // 2]:.1f} m")
        if near < 0.3 or deep[len(deep) // 2] < 2.0:
            raise SystemExit(f"N{level}: a vista {bay.name} está encoberta")


# --- Revisão ---------------------------------------------------------------------------------------------------------------------------------

def review(objs):
    shoot = B.review_scene(objs, sun_yaw=-35.0)
    shots = {
        1: [("N1", (27.0, 28.5, 11.5), (2.0, 46.0, 1.0), 30), ("N1_garagem", (7.6, 43.9, 2.3), (-4.6, 46.6, 1.6), 24, 1.0), ("N1_dentro", (1.4, 48.6, 2.2), (-3.6, 43.6, 1.2), 20, 1.4),
            ("N1_tunel", (19.4, 42.6, 2.6), (12.6, 46.8, 1.3), 28, 0.3)],
        2: [("N2", (86.0, -62.0, 48.0), (-12.0, 4.0, 2.0), 30), ("N2_laboratorios", (13.0, -12.0, 3.6), (-4.0, 0.5, 3.2), 22, 0.6), ("N2_robos", (2.6, 6.2, 2.5), (-6.0, 10.4, 1.4), 22, 1.0),
            ("N2_tunel", (-40.0, 3.6, 8.6), (-47.0, -8.5, 5.0), 22, 0.6), ("N2_vacuo", (-17.5, 12.6, 12.2), (-35.0, 18.6, 9.0), 24, 0.8), ("N2_fundos", (-104.0, 52.0, 40.0), (-36.0, -2.0, 3.0), 30)],
        3: [("N3", (142.0, -108.0, 86.0), (0.0, -8.0, 4.0), 30), ("N3_torre", (52.0, -42.0, 13.0), (-6.0, -66.0, 14.0), 26, 0.4), ("N3_marte", (70.0, 46.0, 9.5), (36.0, 57.0, 0.5), 24, 0.2),
            ("N3_cupula", (-18.0, 50.0, 5.5), (-44.0, 57.5, 6.0), 24, 0.5), ("N3_pouso", (76.0, -58.0, 6.0), (46.0, -76.0, 11.5), 26), ("N3_praca", (68.0, 8.5, 4.2), (0.0, 8.0, 5.5), 26, 0.2),
            ("N3_cima", (-2.0, -6.0, 330.0), (-2.0, -5.9, 0.0), 34)],
    }
    for o in objs:
        o.hide_render = False
        level = next(n for n in P.LEVELS if o.name == P.asset(n))
        for name, *view in shots[level]:
            shoot(OUT / f"review_research_{name}.png", *view)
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
