"""Nível 1 da fábrica: a oficina de fundo de quintal. Um barracão velho de alvenaria, alugado e reaproveitado: paredes rebocadas e pintadas, telhado de
fibrocimento ondulado sobre tesouras de madeira, portas de correr de chapa. Por dentro, as máquinas de quem começa: a calandra que enrola as chapas dos
tanques, a mesa de solda com as cortinas, o torno, a furadeira de coluna e um CNC pequeno. Lá fora, a sucata, os perfis em cavaletes, a picape e os contêineres."""

import math

from mathutils import Matrix, Vector

import build_factory as FB
import build_hangar as B
import car
import factory_params as P
import hangar_n1 as HN1
import lab_props as X
import pad_props as G
import payload_props as Y
import props as R
import truck
from lab_props import solid_lathe

D, TAU = P.DECK_Z, 2 * math.pi
span, put, rail = G.span, G.put, G.rail
W = P.WORKSHOP
PITCH, AMP = 0.177, 0.025           # a onda do fibrocimento
OVER = 0.7


def wavy(u):
    return AMP * (1 + math.sin(TAU * u / PITCH))


def gable(y):
    return W.eave + (W.ridge - W.eave) * (1 - abs(y - W.yc) / (W.width / 2))


def walls(part, rng):
    """Paredes de bloco rebocado, com a barra pintada embaixo, os pilares, as janelas de caixilho de ferro e as manchas da chuva."""
    pil = [W.x0 + k * 6.0 for k in range(9)]
    for side, y in ((-1, W.y0), (1, W.y1)):
        out = Vector((0, side, 0))
        span(part, W.x0, W.x1, y - 0.12, y + 0.12, D, W.eave, "Body")
        span(part, W.x0, W.x1, y + side * 0.12, y + side * 0.125, D, D + 1.2, "Livery2")
        for x in pil:
            span(part, x - 0.25, x + 0.25, y + side * 0.12, y + side * 0.25, D, W.eave, "Body")
        for xa, xb in zip(pil, pil[1:]):
            xm = (xa + xb) / 2
            if any(abs(xm - dx) < 2.6 and ds == side for dx, ds in W.side_doors):
                continue
            z0, z1 = D + 3.8, D + 6.6
            span(part, xm - 1.8, xm + 1.8, y - 0.13, y + 0.13, z0, z1, "Glass")      # o vão atravessa a parede, com o vidro dos dois lados
            for k in range(5):
                part.box((xm - 1.8 + k * 0.9, y + side * 0.14, (z0 + z1) / 2), (0.05, 0.05, z1 - z0), "Dark")
            for z in (z0, (z0 + z1) / 2, z1):
                part.box((xm, y + side * 0.14, z), (3.6, 0.05, 0.05), "Dark")
            part.box((xm, y + side * 0.16, z0 - 0.06), (3.9, 0.2, 0.10), "Concrete")
            for k in range(rng.randint(1, 3)):          # escorrido de chuva sob o peitoril
                xs = xm + rng.uniform(-1.6, 1.6)
                part.quad([(xs - 0.06, y + side * 0.126, z0 - 0.1), (xs + 0.06, y + side * 0.126, z0 - 0.1), (xs + 0.02, y + side * 0.126, z0 - rng.uniform(1.0, 2.6)), (xs - 0.02, y + side * 0.126, z0 - rng.uniform(1.0, 2.4))], "Dark", normal=out, panel=0.6)
        for x, s in W.side_doors:
            if s == side:
                span(part, x - 0.7, x + 0.7, y + side * 0.126, y + side * 0.15, D, D + 2.3, "Livery2")
                span(part, x - 0.85, x + 0.85, y + side * 0.13, y + side * 0.6, D + 2.6, D + 2.7, "Metal")
                part.box((x + 0.5, y + side * 0.17, D + 1.1), (0.04, 0.05, 0.16), "Metal")
    for x, s in ((W.x0, -1), (W.x1, 1)):        # oitões
        for ya, yb in ((W.y0, W.yc), (W.yc, W.y1)):
            pts = [(x, ya, W.eave), (x, yb, W.eave), (x, yb, gable(yb)), (x, ya, gable(ya))]
            part.quad(pts, "Body", normal=(s, 0, 0))
            part.quad([(x - s * 0.24, p[1], p[2]) for p in pts], "Body", normal=(-s, 0, 0))
        part.transformed(Matrix.Translation((x + s * 0.02, W.yc, W.eave + 0.9)) @ Matrix.Rotation(math.radians(90 * s), 4, "Y"), lambda: (solid_lathe(part, [(0.0, 0.0), (0.62, 0.0), (0.62, 0.06), (0.0, 0.06)], "Livery2", 28),
                                                                                                                                     [part.box((0, -0.55 + 0.22 * k, 0.07), (1.1, 0.05, 0.03), "Dark") for k in range(6)]))
    span(part, W.x0, W.x0 + 0.24, W.y0, W.y1, D, W.eave, "Body")
    # o vão da frente, com a verga de concreto, e o vazio por cima até o oitão
    hw = W.door_w / 2
    x = W.x1
    span(part, x - 0.24, x, W.y0, W.yc - hw, D, W.eave, "Body")
    span(part, x - 0.24, x, W.yc + hw, W.y1, D, W.eave, "Body")
    span(part, x - 0.24, x, W.yc - hw, W.yc + hw, D + W.door_h, W.eave, "Body")
    span(part, x - 0.30, x + 0.06, W.yc - hw - 0.3, W.yc + hw + 0.3, D + W.door_h, D + W.door_h + 0.45, "Concrete")
    span(part, x, x + 0.005, W.y0, W.yc - hw, D, D + 1.2, "Livery2")
    span(part, x, x + 0.005, W.yc + hw, W.y1, D, D + 1.2, "Livery2")
    span(part, W.x0, W.x0 + 0.005, W.y0, W.y1, D, D + 1.2, "Livery2")


def roof(part, rng):
    """Telhado de fibrocimento ondulado, com as telhas translúcidas, a cumeeira de peça e as tesouras de madeira por dentro."""
    half = W.width / 2
    slope = (W.ridge - W.eave) / half
    xa, xb = W.x0 - OVER, W.x1 + OVER
    us = sorted({round(k * PITCH / 4, 5) for k in range(int((xb - xa) / (PITCH / 4)) + 1)} | {round(xb - xa, 5)})
    clear = set(rng.sample(range(2, int((xb - xa) / 1.1) - 2), 5))
    for side in (-1, 1):
        n = Vector((0, side * slope, 1)).normalized()
        ye, ze = W.yc + side * (half + OVER), W.eave - OVER * slope
        cols = [(Vector((xa + u, ye, ze)) + n * wavy(u), Vector((xa + u, W.yc, W.ridge)) + n * wavy(u), u) for u in us]
        B.strip(part, cols, "Concrete", n, lambda u: rng.random() * 0.4 + 0.3)
        under = [(Vector((xa + u, ye, ze - 0.012)) + n * wavy(u), Vector((xa + u, W.yc, W.ridge - 0.012)) + n * wavy(u), u) for u in us]
        B.strip(part, under, "Concrete", -n)
        for k in clear:                 # telhas translúcidas, encaixadas na onda
            x0 = xa + k * 1.1
            t0, t1 = 0.25, 0.65
            p = lambda t, x: Vector((x, W.yc + side * half * (1 - t) + side * OVER * (1 - t), W.ridge - (W.ridge - ze) * (1 - t))) + n * (2 * AMP + 0.004)  # noqa: E731
            part.quad([p(t0, x0), p(t0, x0 + 1.05), p(t1, x0 + 1.05), p(t1, x0)], "Glass", normal=n)
        for k in range(6):              # musgo e manchas no beiral
            x0 = xa + rng.uniform(1, xb - xa - 4)
            p = lambda t, x: Vector((x, ye - side * (half + OVER) * t, ze + (W.ridge - ze) * t)) + n * (2 * AMP + 0.003)  # noqa: E731
            part.quad([p(0.0, x0), p(0.0, x0 + rng.uniform(1.5, 3.5)), p(0.12, x0 + 2.0), p(0.10, x0 + 0.4)], "Dark", normal=n, panel=0.5)
    part.beam((xa, W.yc, W.ridge + 0.05), (xb, W.yc, W.ridge + 0.05), 0.45, "Concrete", height=0.16)
    for x in [W.x0 + 3.0 + k * 6.0 for k in range(8)]:      # tesouras: banzos, tirante, pendural e diagonais
        zt = W.eave - 0.15
        a, b, c = Vector((x, W.y0 + 0.25, zt)), Vector((x, W.y1 - 0.25, zt)), Vector((x, W.yc, W.ridge - 0.35))
        for p, q in ((a, c), (c, b)):
            part.beam(p, q, 0.08, "Wood", height=0.22)
        part.beam(a, b, 0.08, "Wood", height=0.20)
        part.beam(c, Vector((x, W.yc, zt)), 0.10, "Wood")
        for s in (-1, 1):
            m = Vector((x, W.yc + s * half * 0.5, zt))
            part.beam(Vector((x, W.yc, zt + 0.1)), Vector((x, W.yc + s * half * 0.55, zt + (W.ridge - 0.35 - zt) * 0.45)), 0.07, "Wood", height=0.16)
            part.beam(m, Vector((x, W.yc + s * half * 0.5, zt + (W.ridge - 0.35 - zt) * 0.5)), 0.07, "Wood", height=0.14)
            for q in (-1, 1):
                part.box((x + q * 0.045, W.yc + s * 0.2, zt + 0.1), (0.012, 0.45, 0.30), "Metal")
    for t in (0.15, 0.4, 0.65, 0.9):    # terças
        for side in (-1, 1):
            y = W.yc + side * half * (1 - t)
            part.box(((W.x0 + W.x1) / 2, y, gable(y) - 0.12), (W.x1 - W.x0 - 0.4, 0.08, 0.16), "Wood")
    for k in range(7):                  # luminárias fluorescentes nas tesouras
        x = W.x0 + 6.0 + k * 6.0
        for y in (W.yc - 5.0, W.yc + 5.0):
            for q in (-0.5, 0.5):
                part.tube((x, y + q * 0.2, W.eave - 0.15), (x, y + q * 0.2, W.eave - 1.0), 0.006, "Dark", 4)
            span(part, x - 0.7, x + 0.7, y - 0.12, y + 0.12, W.eave - 1.08, W.eave - 1.0, "Body")
            span(part, x - 0.66, x + 0.66, y - 0.08, y + 0.08, W.eave - 1.10, W.eave - 1.08, "LightPanel")


def doors(part):
    """Duas folhas de correr de chapa, com o X de reforço, abertas sobre o trilho."""
    hw = W.door_w / 2
    x = W.x1 + 0.18
    span(part, x - 0.05, x + 0.15, W.yc - hw - 6.6, W.yc + hw + 6.6, D + W.door_h + 0.05, D + W.door_h + 0.25, "Metal")
    for s in (-1, 1):
        yc = W.yc + s * (hw + 3.15)
        span(part, x, x + 0.06, yc - 3.05, yc + 3.05, D + 0.05, D + W.door_h, "Livery")
        for k in range(1, 12):
            part.box((x + 0.07, yc - 3.05 + k * 0.508, D + W.door_h / 2), (0.03, 0.06, W.door_h - 0.1), "Livery")
        for a, b in (((yc - 2.9, D + 0.2), (yc + 2.9, D + W.door_h - 0.2)), ((yc + 2.9, D + 0.2), (yc - 2.9, D + W.door_h - 0.2))):
            part.beam((x + 0.12, a[0], a[1]), (x + 0.12, b[0], b[1]), 0.05, "Accent", height=0.14)
        for z in (D + 0.15, D + W.door_h - 0.15):
            part.box((x + 0.11, yc, z), (0.05, 6.1, 0.18), "Accent")
        for q in (-1, 1):
            part.tube((x + 0.05, yc + q * 2.6, D + W.door_h + 0.1), (x + 0.05, yc + q * 2.6, D + W.door_h - 0.05), 0.07, "Dark", 12, caps=True)


def roller(part, x, y, rng):
    """Calandra de três rolos: a máquina que enrola a chapa no anel do tanque, com uma chapa a meio caminho."""
    def make():
        for s in (-1, 1):
            R.rounded(part, 0, s * 1.7, 0.55, 0.30, 0.08, 0.0, 1.55, "Livery", bevel=0.05)
            for k in range(6):
                part.tube((s * 0.3 if k < 3 else -s * 0.3, s * 1.7 + 0.31 * (1 if s > 0 else -1), 0.3 + k * 0.2), (s * 0.3 if k < 3 else -s * 0.3, s * 1.7 + 0.33 * (1 if s > 0 else -1), 0.3 + k * 0.2), 0.03, "Dark", 6, caps=True)
        for xx, zz, r in ((-0.30, 0.95, 0.16), (0.30, 0.95, 0.16), (0.0, 1.30, 0.19)):
            part.tube((xx, -1.4, zz), (xx, 1.4, zz), r, "Metal", 24, caps=True)
        R.rounded(part, 0, -2.25, 0.40, 0.25, 0.06, 0.0, 1.20, "Livery2", bevel=0.04)
        span(part, -0.25, 0.25, -2.51, -2.49, 0.7, 1.05, "Screen")
        rows = []
        for j in range(26):             # a chapa: plana na entrada e curva depois dos rolos
            a = j / 25
            x_ = -2.2 + 2.2 * a if a < 0.5 else 0.0 + 1.15 * math.sin(math.pi * (a - 0.5) * 1.4)
            z_ = 1.12 if a < 0.5 else 1.12 + 1.15 * (1 - math.cos(math.pi * (a - 0.5) * 1.4))
            rows.append([(x_, y_, z_) for y_ in (-1.25, 1.25)])
        part.grid(rows, "Metal")
        part.grid([[(x_, y_, z_ - 0.006) for x_, y_, z_ in reversed(r)] for r in rows], "Metal")
        part.box((-1.7, 0, 0.55), (1.0, 2.4, 0.06), "Metal")
        for k in range(4):
            part.box((-1.7, -1.1 + k * 0.73, 0.27), (0.9, 0.06, 0.55), "Dark")
    put(part, x, y, D, 0, make)


def weld_bay(part, x, y, rng):
    """A mesa de solda com o anel em cima, as cortinas de proteção, a máquina MIG e o cilindro."""
    span(part, x - 1.2, x + 1.2, y - 1.0, y + 1.0, D + 0.85, D + 0.92, "Metal")
    for sx in (-1, 1):
        for sy in (-1, 1):
            part.box((x + sx * 1.1, y + sy * 0.9, D + 0.43), (0.08, 0.08, 0.85), "Dark")
    FB.ring(part, x, y, 0.60, D + 0.92, 1.2, pallet=False)
    for k in range(8):
        a = TAU * k / 8
        part.tube((x + 0.62 * math.cos(a), y + 0.62 * math.sin(a), D + 0.93), (x + 0.62 * math.cos(a), y + 0.62 * math.sin(a), D + 0.95), 0.03, "Dark", 6, caps=True)
    for s in (-1, 1):                   # cortinas penduradas em tubo
        yy = y + s * 2.1
        part.tube((x - 2.0, yy, D + 2.1), (x + 2.0, yy, D + 2.1), 0.025, "Metal", 8)
        for e in (-2.0, 2.0):
            part.tube((x + e, yy, D), (x + e, yy, D + 2.1), 0.025, "Metal", 8)
            part.box((x + e, yy, D + 0.02), (0.5, 0.06, 0.04), "Metal")
        rows = [[(x - 1.95 + 3.9 * j / 30, yy + 0.06 * math.sin(j * 1.1), z) for j in range(31)] for z in (D + 0.15, D + 2.05)]
        part.grid(rows, "Livery2")
        part.grid([[(a, b + 0.01, c) for a, b, c in reversed(r)] for r in rows], "Livery2")
    R.rounded(part, x + 1.9, y + 1.0, 0.28, 0.20, 0.04, D + 0.12, D + 0.85, "Accent", bevel=0.03)
    span(part, x + 2.18, x + 2.19, y + 0.9, y + 1.1, D + 0.6, D + 0.75, "Screen")
    FB.tank(part, 0.11, 1.45, "Livery2", 14, offset=(x + 1.95, y + 1.45), z0=D, welds=False)
    truck.hose(part, [(x + 1.8, y + 0.85, D + 0.5), (x + 1.4, y + 0.6, D + 0.1), (x + 0.6, y + 0.5, D + 0.5), (x + 0.4, y + 0.5, D + 0.95)], 0.015)


def lathe(part, x, y):
    """Torno mecânico: o barramento, a placa, o cabeçote, o carro e o pé de ferro fundido."""
    def make():
        for xx in (-1.2, 1.0):
            R.rounded(part, xx, 0, 0.28, 0.28, 0.04, 0.0, 0.85, "Livery2", bevel=0.02)
        span(part, -1.5, 1.3, -0.32, 0.32, 0.78, 0.86, "Dark")
        span(part, -1.4, 1.2, -0.20, 0.20, 0.86, 1.02, "Metal")
        R.rounded(part, -1.2, 0, 0.32, 0.32, 0.05, 0.86, 1.45, "Livery2", bevel=0.03)
        part.transformed(Matrix.Translation((-0.85, 0, 1.18)) @ Matrix.Rotation(math.radians(90), 4, "Y"), lambda: solid_lathe(part, [(0.0, 0.0), (0.16, 0.0), (0.16, 0.10), (0.0, 0.10)], "Metal", 24))
        part.tube((-0.75, 0, 1.18), (0.2, 0, 1.18), 0.04, "Metal", 14, caps=True)
        R.rounded(part, 0.25, 0, 0.18, 0.24, 0.03, 1.02, 1.22, "Livery2", bevel=0.02)
        R.rounded(part, 1.0, 0, 0.16, 0.16, 0.03, 1.02, 1.35, "Livery2", bevel=0.02)
        span(part, -1.5, 1.3, -0.40, 0.40, 0.0, 0.05, "Dark")
    put(part, x, y, D, 0, make)


def drill(part, x, y):
    """Furadeira de coluna."""
    def make():
        span(part, -0.25, 0.25, -0.30, 0.30, 0.0, 0.08, "Livery2")
        part.tube((-0.1, 0, 0.08), (-0.1, 0, 1.85), 0.05, "Metal", 16, caps=True)
        span(part, -0.05, 0.28, -0.18, 0.18, 0.78, 0.82, "Livery2")
        R.rounded(part, 0.1, 0, 0.25, 0.16, 0.05, 1.55, 1.95, "Livery2", bevel=0.04)
        part.tube((0.22, 0, 1.55), (0.22, 0, 1.32), 0.03, "Metal", 12, caps=True)
        for k in range(3):
            a = TAU * k / 3
            part.tube((0.1, 0.17, 1.6), (0.1 + 0.25 * math.cos(a), 0.17 + 0.03, 1.6 + 0.25 * math.sin(a)), 0.01, "Metal", 6, caps=True)
    put(part, x, y, D, 0, make)


def compressor(part, x, y):
    def make():
        part.transformed(FB.along_x(-0.7, 0, 0.45), lambda: FB.tank(part, 0.32, 1.4, "GlossRed", 28, welds=False))
        for s in (-1, 1):
            part.box((s * 0.45, 0, 0.12), (0.10, 0.5, 0.24), "Dark")
        R.rounded(part, -0.15, 0, 0.30, 0.20, 0.04, 0.77, 1.08, "Dark", bevel=0.03)
        solid_lathe(part, [(0.12, 0.80), (0.12, 0.95), (0.0, 0.95)], "Metal", 18, (0.3, 0.0))
    put(part, x, y, D, 0, make)


def inside(part, rng):
    b = W.bays[0]
    HN1.bay(part, b, rng, x_back=W.x0, scaffolds=((-9.0, -15.0), (-7.0, -14.0)), portal_x=-12.0)
    for k in range(rng.randint(5, 8)):  # manchas de óleo
        x, y, r = rng.uniform(W.x0 + 3, W.x1 - 3), rng.uniform(W.y0 + 2, W.y1 - 2), rng.uniform(0.3, 1.1)
        part.quad([(x + r * math.cos(TAU * j / 9), y + r * 0.7 * math.sin(TAU * j / 9), D + 0.003) for j in range(9)], "Dark", normal=(0, 0, 1), panel=0.7)
    roller(part, -28.0, W.yc - 5.0, rng)
    weld_bay(part, -36.0, W.yc + 4.5, rng)
    weld_bay(part, -28.0, W.yc + 6.2, rng)
    FB.ring(part, -21.5, W.yc - 7.0, 0.6, D + 0.35, 1.2)
    FB.ring(part, -23.2, W.yc - 7.0, 0.6, D + 0.35, 1.2)
    FB.dome(part, -40.0, W.yc - 6.5, 0.6)
    lathe(part, -44.0, W.y1 - 1.5)
    drill(part, -40.5, W.y1 - 1.0)
    put(part, -44.5, W.yc - 3.0, D, 90, lambda: X.cnc(part, rng))
    compressor(part, -46.6, W.y0 + 1.2)
    for x in (-8.0, -12.0, -18.0):
        put(part, x, W.y0 + 0.75, D, 90, lambda: X.workbench(part, 3.4, rng))
        put(part, x, W.y0 + 0.14, D + 1.25, 90, lambda: X.pegboard(part, 3.0, 1.1, rng))
    for x in (-22.5, -25.5, -47.0):
        put(part, x, W.y1 - 0.75, D, -90, lambda: X.shelf(part, 2.6, 2.4, rng))
    put(part, -18.0, W.y1 - 1.6, D, -90, lambda: (X.engine_stand(part), X.engine(part)))
    put(part, -14.5, W.y1 - 0.7, D, -90, lambda: HN2.toolchest(part))
    put(part, -33.0, W.y0 + 2.0, D, 20, lambda: Y.crate(part, 1.0, 1.3, 0.9))
    for k in range(6):
        FB.tank(part, 0.11, 1.45, ("Livery2", "Body", "Accent")[k % 3], 14, offset=(-46.6 + (k % 3) * 0.3, W.y1 - 3.2 + (k // 3) * 0.3), z0=D, welds=False)
    put(part, -30.0, W.y1 - 2.8, D, 180, lambda: (R.folding_table(part, 1.8), R.whiteboard(part, rng)))
    truck.hose(part, [(-46.2, W.y0 + 1.2, D + 0.6), (-44.0, W.y0 + 2.2, D + 0.05), (-38.0, W.y0 + 2.6, D + 0.05), (-29.0, W.yc - 3.3, D + 0.05)], 0.02)


def outside(part, rng):
    """Os perfis e os tubos nos cavaletes, a caçamba de sucata, a picape, o puxadinho e a antena."""
    y = W.y0 - 3.4
    for x in (-40.0, -34.0, -28.0):
        for s in (-1, 1):
            part.beam((x, y - 1.2, D), (x, y + 1.2 * s * 0, D + 1.2), 0.08, "Accent")
        part.box((x, y, D + 1.25), (0.1, 2.6, 0.1), "Accent")
        part.box((x, y, D + 0.6), (0.1, 2.6, 0.08), "Accent")
    for k in range(14):
        r = rng.choice((0.03, 0.05, 0.08))
        part.tube((-42.0, y - 1.1 + k * 0.16, D + 1.36 + r), (-26.0 + rng.uniform(-1.5, 0.5), y - 1.1 + k * 0.16, D + 1.36 + r), r, "Metal", 10, caps=True)
    for k in range(6):
        part.box((-34.0 + rng.uniform(-0.2, 0.2), y, D + 0.72 + k * 0.025), (12.0, 2.4, 0.02), "Metal", panel=rng.random())
    # caçamba com sobras
    def skip():
        q = [(-2.0, -0.9, 0.2), (2.0, -0.9, 0.2), (2.6, -1.0, 1.4), (-2.6, -1.0, 1.4)]
        for s in (-1, 1):
            part.quad([(a, s * b_, c) for a, b_, c in q], "Accent", normal=(0, s, 0.2))
            part.quad([(s * 2.0, -0.9, 0.2), (s * 2.0, 0.9, 0.2), (s * 2.6, 1.0, 1.4), (s * 2.6, -1.0, 1.4)], "Accent", normal=(s, 0, 0.3))
        span(part, -2.0, 2.0, -0.9, 0.9, 0.12, 0.2, "Accent")
        for k in range(9):
            part.beam((rng.uniform(-2, 2), rng.uniform(-0.8, 0.8), 0.4 + rng.uniform(0, 0.6)), (rng.uniform(-2, 2), rng.uniform(-0.8, 0.8), 0.5 + rng.uniform(0, 0.9)), rng.uniform(0.03, 0.12), "Metal")
        FB.ring(part, 0.8, 0.1, 0.6, 0.6, 0.5, pallet=False)
    put(part, -16.0, W.y0 - 3.6, D, 0, skip)
    put(part, -10.0, W.y0 - 4.2, D, 180, lambda: car.car(part, "suv", "GlossWhite"))
    put(part, 8.0, W.y1 + 2.0, D, 20, lambda: Y.forklift(part))
    # o puxadinho: escritório de alvenaria com telha, encostado no barracão
    b = P.WORKSHOP_BLOCK
    span(part, b.x0, b.x1, b.y0, b.y1 - 2.0, D, D + 3.0, "Body")
    span(part, b.x0, b.x1, b.y1 - 2.05, b.y1 - 2.0, D, D + 1.0, "Livery2")
    for x in (b.x0 + 3.0, b.x0 + 9.0, b.x0 + 15.0, b.x0 + 21.0):
        span(part, x - 0.9, x + 0.9, b.y1 - 2.03, b.y1 - 1.98, D + 1.1, D + 2.3, "Glass")
        for k in range(3):
            part.box((x - 0.9 + k * 0.9, b.y1 - 1.97, D + 1.7), (0.04, 0.04, 1.2), "Dark")
    span(part, b.x0 + 24.5, b.x0 + 25.5, b.y1 - 2.02, b.y1 - 1.96, D, D + 2.2, "Livery")
    q = [(b.x0 - 0.4, b.y0, D + 3.4), (b.x1 + 0.4, b.y0, D + 3.4), (b.x1 + 0.4, b.y1 - 0.8, D + 2.8), (b.x0 - 0.4, b.y1 - 0.8, D + 2.8)]
    part.quad(q, "Concrete", normal=(0, 0.2, 1))
    part.quad([(a, b_, c - 0.02) for a, b_, c in q], "Concrete", normal=(0, -0.2, -1))
    for x in (b.x0 + 6.0, b.x0 + 18.0):
        R.rounded(part, x, b.y1 - 1.75, 0.42, 0.16, 0.03, D + 2.4, D + 2.95, "Body", bevel=0.02)
    put(part, b.x0 + 12.0, b.y1 + 1.4, D, 0, lambda: AD.parasol_table(part, rng))
    top = P.top_z(1)                    # antena no puxadinho: o ponto mais alto
    x, y_ = b.x0 + 1.0, b.y0 + 1.0
    part.tube((x, y_, D + 3.3), (x, y_, top - 0.3), 0.04, "Metal", 10)
    for k in range(5):
        part.tube((x, y_ - 0.4 + 0.02 * k, top - 1.2 + 0.15 * k), (x, y_ + 0.4 - 0.02 * k, top - 1.2 + 0.15 * k), 0.008, "Metal", 6)
    solid_lathe(part, [(0.06, top - 0.3), (0.0, top)], "Metal", 10, (x, y_))


def build(part):
    rng = B.seeded("quintal")
    B.slab(part, P.footprint(1), "fabrica1")
    walls(part, rng)
    roof(part, rng)
    doors(part)
    inside(part, rng)
    outside(part, rng)
    FB.container_yard(part, P.WORKSHOP_YARD)


import build_admin as AD  # noqa: E402
import hangar_n2 as HN2  # noqa: E402

SHOTS = [("N1", (58.0, 118.0, 48.0), (-16.0, 48.0, 0.0), 28), ("N1_portao", (22.0, 46.0, 4.0), (-30.0, 48.5, 3.0), 22, 1.2), ("N1_dentro", (-3.0, 40.0, 3.0), (-40.0, 50.0, 2.0), 20, 2.4),
         ("N1_calandra", (-21.5, 37.5, 3.0), (-28.5, 42.4, 1.3), 24, 3.0), ("N1_lado", (-12.0, 22.0, 4.0), (-34.0, 34.0, 2.0), 22, 0.2), ("N1_cima", (-24.0, 48.0, 110.0), (-24.0, 48.1, 0.0), 34)]
