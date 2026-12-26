"""Nível 2 da bancada de teste, o industrial: a torre de treliça onde o 2º estágio é aceso em pé, com o balde de aço que vira o jato, o canal, a
caixa-d'água, o parque de tanques e a casamata; o banco do nível 1 ganha uma célula de concreto com silenciador e chaminé.

As linhas são de verdade: saem do fundo de cada tanque, passam pelos registros e chegam à placa de engate do estágio e à bomba do motor do banco. As
medidas que o jogo usa estão em teststand_params.py; aqui, as alturas dos pisos são as das vigas mais PISO."""

import math

from mathutils import Matrix, Vector

import antenna_props as A
import build_factory as FB
import build_hangar as B
import build_teststand as T
import car
import pad_props as G
import props as R
import skid_props as H
import stairs_props as ST
import teststand_n1 as N
import teststand_params as P
import teststand_props as S
import truck
from lab_props import solid_lathe

D, TAU = P.DECK_Z, 2 * math.pi
span, put, rail, pipe = G.span, G.put, G.rail, G.bend_pipe
YB = P.BENCH[1]
HX, HY = P.TOWER_HALF
PIER, TOP, STEP = P.TOWER_PIER, P.TOWER_TOP, P.TOWER_STEP
PISO = 0.30                         # do eixo das vigas ao topo da grade
LEVELS = [PIER + k * STEP for k in range(round((TOP - PIER) / STEP) + 1)]
Z0 = P.TOWER[2]                     # o plano de separação do estágio
HOLE = P.HULL + 0.45
UP = Vector((0, 0, 1))


# --- Peças de aço e de concreto ----------------------------------------------------------------------------------------------------------------

def ibeam(part, a, b, h, w, slot="Body", up=(0.0, 0.0, 1.0), t=0.03):
    """Perfil I de `a` a `b`, com a alma na direção `up`."""
    a, b, up = Vector(a), Vector(b), Vector(up)
    d = (b - a).normalized()
    n = (up - d * up.dot(d)).normalized()
    part.beam(a, b, t * 0.8, slot, height=h - 2 * t, up=n)
    for s in (-1, 1):
        o = n * s * (h - t) / 2
        part.beam(a + o, b + o, w, slot, height=t, up=n)


def bolts(part, spots, d, r=0.022, slot="Dark"):
    d = Vector(d)
    for p in spots:
        part.tube(p, Vector(p) + d * r * 1.3, r, slot, 6, caps=True, smooth=False)


def grate(part, x0, x1, y0, y1, z, pitch=0.11, slot="Metal"):
    """Piso de grade: o quadro, as barras ao longo de X e as varetas que as amarram. `z` é o topo."""
    for a, b, c, d in ((x0, x1, y0, y0 + 0.02), (x0, x1, y1 - 0.02, y1), (x0, x0 + 0.02, y0, y1), (x1 - 0.02, x1, y0, y1)):
        span(part, a, b, c, d, z - 0.06, z, slot)
    n = max(2, round((y1 - y0) / pitch))
    for k in range(1, n):
        y = y0 + (y1 - y0) * k / n
        span(part, x0 + 0.01, x1 - 0.01, y - 0.005, y + 0.005, z - 0.045, z, slot)
    n = max(2, round((x1 - x0) / 0.45))
    for k in range(1, n):
        x = x0 + (x1 - x0) * k / n
        span(part, x - 0.008, x + 0.008, y0 + 0.01, y1 - 0.01, z - 0.034, z - 0.018, slot)


def wall_hole(part, x0, x1, yc, zc, r, box, slot="Concrete"):
    """Parede perpendicular a X com um furo redondo: as duas faces e o miolo do furo. `box`: (y0, y1, z0, z1)."""
    y0, y1, z0, z1 = box
    angles = {TAU * k / 64 for k in range(64)} | {math.atan2(z - zc, y - yc) % TAU for y in (y0, y1) for z in (z0, z1)}
    angles = sorted(angles)

    def edge(a):
        c, s = math.cos(a), math.sin(a)
        k = min((((y1 if c > 0 else y0) - yc) / c) if abs(c) > 1e-9 else 1e9, (((z1 if s > 0 else z0) - zc) / s) if abs(s) > 1e-9 else 1e9)
        return yc + k * c, zc + k * s
    for a, b in zip(angles, angles[1:] + [angles[0] + TAU]):
        ia, ib = (yc + r * math.cos(a), zc + r * math.sin(a)), (yc + r * math.cos(b), zc + r * math.sin(b))
        oa, ob = edge(a), edge(b)
        for x, s in ((x0, -1), (x1, 1)):
            part.quad([(x, *ia), (x, *ib), (x, *ob), (x, *oa)], slot, normal=(s, 0, 0))
        m = (a + b) / 2
        part.quad([(x0, *ia), (x1, *ia), (x1, *ib), (x0, *ib)], slot, normal=(0, -math.cos(m), -math.sin(m)))


def form_lines(part, axis, at, s, u0, u1, z0, z1, rows, cols, ties=True):
    """As juntas das formas e os furos dos tirantes numa face de concreto: `axis` "x" ou "y" é o da normal, `at` a posição da face, `s` o lado."""
    def patch(ua, ub, za, zb):
        o0, o1 = sorted((at - s * 0.01, at + s * 0.004))
        if axis == "y":
            span(part, ua, ub, o0, o1, za, zb, "Dark")
        else:
            span(part, o0, o1, ua, ub, za, zb, "Dark")
    for k in range(1, rows):
        z = z0 + (z1 - z0) * k / rows
        patch(u0, u1, z - 0.010, z + 0.010)
    for k in range(1, cols):
        u = u0 + (u1 - u0) * k / cols
        patch(u - 0.008, u + 0.008, z0, z1)
    if ties:
        for i in range(cols):
            for j in range(rows):
                for f in (0.25, 0.75):
                    u, z = u0 + (u1 - u0) * (i + f) / cols, z0 + (z1 - z0) * (j + 0.5) / rows
                    p, q = (u, at - s * 0.01, z), (u, at + s * 0.005, z)
                    if axis == "x":
                        p, q = (p[1], u, z), (q[1], u, z)
                    part.tube(p, q, 0.035, "Dark", 10, caps=True)


def steel_door(part, f, u0, u1, z0, z1, slot="Livery", sign=True):
    """Porta de aço de sobrepor, numa parede de concreto: o marco saliente, a folha, as dobradiças, a barra de abrir, o visor e a luz."""
    import container_props as CT  # noqa: PLC0415
    w = 0.10
    for a, b, c, d in ((u0 - w, u0, z0, z1 + w), (u1, u1 + w, z0, z1 + w), (u0, u1, z1, z1 + w)):
        CT.box(part, f, a, b, -0.02, 0.09, c, d, "Metal")
    CT.box(part, f, u0 + 0.004, u1 - 0.004, -0.02, 0.045, z0 + 0.012, z1 - 0.004, slot)
    CT.box(part, f, u0 + 0.03, u1 - 0.03, 0.044, 0.050, z0 + 0.03, z0 + 0.28, "Metal")
    for t in (0.12, 0.5, 0.88):
        z = z0 + (z1 - z0) * t
        CT.rod(part, f, (u0 + 0.004, 0.055, z - 0.08), (u0 + 0.004, 0.055, z + 0.08), 0.018, "Metal")
    z = z0 + 1.05
    CT.box(part, f, u0 + 0.14, u1 - 0.08, 0.085, 0.115, z - 0.025, z + 0.025, "Metal")
    for u in (u0 + 0.18, u1 - 0.12):
        CT.box(part, f, u - 0.03, u + 0.03, 0.04, 0.115, z - 0.05, z + 0.05, "Metal")
    m = (u0 + u1) / 2
    CT.box(part, f, m - 0.17, m + 0.17, 0.04, 0.055, z0 + 1.45, z0 + 1.85, "Metal")
    CT.box(part, f, m - 0.14, m + 0.14, 0.05, 0.060, z0 + 1.48, z0 + 1.82, "Glass")
    CT.box(part, f, m - 0.20, m + 0.20, -0.02, 0.10, z1 + 0.28, z1 + 0.36, "Dark")
    CT.box(part, f, m - 0.18, m + 0.18, 0.03, 0.09, z1 + 0.272, z1 + 0.282, "LightPanel")
    if sign:
        CT.box(part, f, u1 + 0.22, u1 + 0.62, -0.01, 0.015, z0 + 1.45, z0 + 1.85, "Accent")
        CT.box(part, f, u1 + 0.40, u1 + 0.44, 0.012, 0.019, z0 + 1.58, z0 + 1.80, "Dark")
        CT.box(part, f, u1 + 0.40, u1 + 0.44, 0.012, 0.019, z0 + 1.50, z0 + 1.54, "Dark")


def sleeve(part, p, d, r, slot="Metal"):
    """A luva de um cano que atravessa uma parede: um disco na face, com os parafusos."""
    d = Vector(d).normalized()
    p = Vector(p)
    part.tube(p - d * 0.02, p + d * 0.03, r + 0.10, slot, 28, caps=True, smooth=False)
    u = d.cross(UP).normalized() if abs(d.z) < 0.9 else Vector((1, 0, 0))
    v = d.cross(u)
    bolts(part, [p + d * 0.03 + (u * math.cos(TAU * k / 8) + v * math.sin(TAU * k / 8)) * (r + 0.065) for k in range(8)], d, 0.012)


def trestle(part, x, y, along, tops, w=None):
    """Cavalete para um ou mais canos: `tops` é [(desvio, raio, altura do eixo)], com o desvio perpendicular a `along` ("x" ou "y")."""
    lo, hi = min(o - r for o, r, _ in tops) - 0.10, max(o + r for o, r, _ in tops) + 0.10
    base = min(z - r for _, r, z in tops)
    pos = lambda o, z: (x, y + o, z) if along == "x" else (x + o, y, z)  # noqa: E731
    for o in ((lo + 0.06, hi - 0.06) if hi - lo > 0.5 else ((lo + hi) / 2,)):
        q = pos(o, 0)
        S.footing(part, q[0], q[1], 0.26)
        part.box((q[0], q[1], (D + base - 0.08) / 2), (0.09, 0.09, base - 0.08 - D), "Metal")
    c = pos((lo + hi) / 2, base - 0.05)
    part.box(c, (0.12, hi - lo, 0.10) if along == "x" else (hi - lo, 0.12, 0.10), "Metal")
    for o, r, z in tops:
        if z - r - base > 0.01:                 # um cano mais alto que os outros tem o próprio calço
            q = pos(o, (base + z - r) / 2)
            part.box(q, (0.08, 0.08, z - r - base + 0.02), "Metal")
        d = Vector((1, 0, 0)) if along == "x" else Vector((0, 1, 0))
        part.tube(Vector(pos(o, z)) - d * 0.03, Vector(pos(o, z)) + d * 0.03, r + 0.014, "Dark", 24, caps=True)


# --- Célula do banco -----------------------------------------------------------------------------------------------------------------------------

def cell(part, s):
    """A célula de concreto sobre o banco do nível 1. `s`: o lado de Y por onde o propelente entra."""
    top, x0, x1 = D + 8.5, -6.0, 9.95
    for q in (-1, 1):
        span(part, x0, x1, YB + q * 6.0, YB + q * 7.2, D, top, "Concrete")
        span(part, x0 - 0.05, x1, YB + q * 7.2, YB + q * 7.32, D, D + 0.5, "Concrete")
        for x in (-5.3, 2.2, 5.7, 9.3):
            R.rounded(part, x, YB + q * 7.5, 0.45, 0.36, 0.05, D, top - 1.2, "Concrete", bevel=0.05)
        form_lines(part, "y", YB + q * 7.2, q, x0, x1, D, top, 4, 5)
        form_lines(part, "y", YB + q * 6.0, -q, x0 + 1.0, x1, D, top, 4, 5)
        span(part, x0, x1, YB + q * 7.2, YB + q * 7.26, top - 1.0, top - 0.25, "Livery")
        # por dentro: as luminárias e a eletrocalha
        for x in (-3.2, 0.6, 4.4, 8.2):
            span(part, x - 0.65, x + 0.65, YB + q * 5.86, YB + q * 6.0, D + 6.4, D + 6.62, "Dark")
            span(part, x - 0.60, x + 0.60, YB + q * 5.845, YB + q * 5.862, D + 6.43, D + 6.59, "LightPanel")
    ytray = YB - s * 5.78
    G.tray(part, (-4.6, ytray, D + 5.3), (9.6, ytray, D + 5.3), 0.36, 5)
    for x in (-4.72, 9.72):                     # as caixas das duas pontas da eletrocalha
        a, b = sorted((ytray - s * 0.22, ytray + s * 0.24))
        span(part, x - 0.14, x + 0.14, a, b, D + 5.10, D + 5.55, "Body")
    for x in (-4.0, -1.0, 2.0, 5.0, 8.0):
        part.beam((x, YB - s * 6.0, D + 5.22), (x, YB - s * 5.56, D + 5.22), 0.05, "Metal", height=0.05)
    # o teto: a laje com a platibanda, os exaustores e a escada do lado de fora
    span(part, x0 - 0.6, x1, YB - 7.6, YB + 7.6, top, top + 0.6, "Concrete")
    for a, b, c, d in ((x0 - 0.6, x1, YB - 7.6, YB - 7.35), (x0 - 0.6, x1, YB + 7.35, YB + 7.6), (x0 - 0.6, x0 - 0.35, YB - 7.35, YB + 7.35), (x1 - 0.25, x1, YB - 7.35, YB + 7.35)):
        span(part, a, b, c, d, top + 0.58, top + 0.95, "Concrete")
    span(part, x0 - 0.64, x1 + 0.03, YB - 7.64, YB - 7.31, top + 0.94, top + 0.99, "Metal")
    span(part, x0 - 0.64, x1 + 0.03, YB + 7.31, YB + 7.64, top + 0.94, top + 0.99, "Metal")
    for x, y in ((-3.0, YB - 3.6), (-3.0, YB + 3.6), (6.5, YB + 3.6)):
        R.rounded(part, x, y, 0.60, 0.60, 0.05, top + 0.55, top + 0.95, "Concrete", bevel=0.03)
        solid_lathe(part, [(0.48, top + 0.95), (0.48, top + 1.45), (0.72, top + 1.48), (0.72, top + 1.60), (0.40, top + 1.78), (0.0, top + 1.80)], "Metal", 32, (x, y))
    ylad = YB - s * 7.6
    A.ladder(part, 7.5, ylad - s * 0.20, D, top + 0.98, (0, -s))
    for z in (1.2, 3.6, 6.0, 8.4):
        for q in (-0.22, 0.22):
            part.beam((7.5 + q, ylad - s * 0.20, D + z), (7.5 + q, YB - s * 7.15, D + z), 0.03, "Metal")
    # a monovia: pende do teto em seis tirantes, com a talha e o gancho sobre o motor
    zr = top - 0.62
    ibeam(part, (-4.8, YB, zr), (9.7, YB, zr), 0.36, 0.20, "Accent")
    for x in (-4.4, -1.7, 1.0, 3.7, 6.4, 9.1):
        part.box((x, YB, top - 0.24), (0.16, 0.12, 0.50), "Metal")
        part.box((x, YB, top - 0.012), (0.36, 0.36, 0.03), "Metal")
    for x in (-4.8, 9.7):
        part.box((x, YB, zr), (0.03, 0.24, 0.42), "Dark")
    xh = -1.2
    for q in (-1, 1):
        part.box((xh, YB + q * 0.135, zr - 0.10), (0.50, 0.03, 0.34), "Metal")
        for u in (-0.15, 0.15):
            part.tube((xh + u, YB + q * 0.035, zr - 0.125), (xh + u, YB + q * 0.15, zr - 0.125), 0.045, "Dark", 16, caps=True)
    part.box((xh, YB, zr - 0.30), (0.44, 0.34, 0.08), "Metal")
    R.rounded(part, xh, YB, 0.36, 0.22, 0.05, zr - 0.72, zr - 0.33, "Livery2", bevel=0.03)
    part.tube((xh + 0.35, YB, zr - 0.52), (xh + 0.62, YB, zr - 0.52), 0.15, "Accent", 24, caps=True)
    low = D + 5.0
    for q in (-0.05, 0.05):
        part.tube((xh + q, YB, zr - 0.71), (xh + q, YB, low + 0.24), 0.012, "Metal", 8, caps=True)
    hook(part, xh, YB, low, 0.45)
    # o fundo, com a boca redonda do silenciador
    wall_hole(part, x0, x0 + 1.0, YB, P.BENCH[2], 1.92, (YB - 6.0, YB + 6.0, D, top))
    for k in range(1, 4):                       # as juntas de fora: param no flange do silenciador
        z = D + 8.5 * k / 4
        gapz = max(2.36 ** 2 - (z - P.BENCH[2]) ** 2, 0.0) ** 0.5
        for a, b in (((-7.2, -gapz), (gapz, 7.2)) if gapz else ((-7.2, 7.2),)):
            span(part, x0 - 0.004, x0 + 0.01, YB + a, YB + b, z - 0.010, z + 0.010, "Dark")
    for y in (-4.8, -2.4, 0.0, 2.4, 4.8):
        z = P.BENCH[2] + max(2.36 ** 2 - y * y, 0.0) ** 0.5 if abs(y) < 2.36 else D
        span(part, x0 - 0.004, x0 + 0.01, YB + y - 0.008, YB + y + 0.008, z, top, "Dark")
    # a frente aberta: a faixa de aviso no piso e as duas folhas de tela que a fecham durante o teste, recolhidas
    for q in (-1, 1):
        y0, y1 = sorted((YB + q * 6.0, YB + q * 3.9))
        for a, b, c, d in ((y0, y1, D + 0.08, D + 0.16), (y0, y1, D + 2.52, D + 2.60), (y0, y0 + 0.07, D + 0.08, D + 2.60), (y1 - 0.07, y1, D + 0.08, D + 2.60), (y0, y1, D + 1.30, D + 1.36)):
            span(part, 9.98, 10.05, a, b, c, d, "Accent")
        for k in range(1, 20):
            y = y0 + (y1 - y0) * k / 20
            part.tube((10.015, y, D + 0.12), (10.015, y, D + 2.56), 0.007, "Metal", 6)
        for z in (0.5, 2.2):
            part.tube((9.96, YB + q * 5.98, D + z - 0.10), (9.96, YB + q * 5.98, D + z + 0.10), 0.05, "Metal", 14, caps=True)
        part.tube((10.015, YB + q * 3.98, D), (10.015, YB + q * 3.98, D + 0.12), 0.04, "Dark", 14, caps=True)
    G.ground_paint(part, 10.4, 10.6, YB - 6.0, YB + 6.0)
    # a porta de serviço, no lado de fora, com a caixa dos cabos do banco
    q = -s
    f = lambda u, out, z: (u, YB + q * (7.2 + out), z)  # noqa: E731
    steel_door(part, f, 3.2, 4.3, D + 0.02, D + 2.2)
    span(part, -1.2, 0.2, YB + q * 7.18, YB + q * 7.55, D + 0.4, D + 2.1, "Body")
    span(part, -1.16, -0.52, YB + q * 7.54, YB + q * 7.565, D + 0.45, D + 2.05, "GlossWhite")
    span(part, -0.48, 0.16, YB + q * 7.54, YB + q * 7.565, D + 0.45, D + 2.05, "GlossWhite")
    for u in (-0.60, -0.40):
        span(part, u - 0.015, u + 0.015, YB + q * 7.56, YB + q * 7.59, D + 1.1, D + 1.25, "Dark")
    span(part, -1.2, 0.2, YB + q * 7.18, YB + q * 7.60, D, D + 0.42, "Concrete")


def hook(part, x, y, z, w):
    """O moitão com as duas roldanas e o gancho. `z`: o meio do moitão."""
    for q in (-1, 1):
        part.box((x, y + q * w * 0.22, z), (w * 0.8, 0.03, w * 1.1), "Accent")
        for u in (-1, 1):
            part.box((x + u * w * 0.36, y + q * w * 0.236, z - w * 0.2), (w * 0.06, 0.01, w * 0.6), "Dark")
    part.tube((x, y - w * 0.18, z + w * 0.12), (x, y + w * 0.18, z + w * 0.12), w * 0.42, "Metal", 28, caps=True)
    part.tube((x, y - w * 0.27, z + w * 0.12), (x, y + w * 0.27, z + w * 0.12), w * 0.08, "Dark", 14, caps=True)
    part.box((x, y, z - w * 0.55), (w * 0.34, w * 0.50, w * 0.20), "Metal")
    part.tube((x, y, z - w * 0.60), (x, y, z - w * 1.0), w * 0.10, "Metal", 16, caps=True)
    c = Vector((x, y, z - w * 1.35))
    pts = [c + Vector((math.sin(a), 0, math.cos(a))) * w * 0.36 for a in (math.radians(8 + 235 * k / 16) for k in range(17))]
    part.sweep([Vector((x, y, z - w * 0.96)), Vector((x + w * 0.01, y, z - w * 0.985))] + pts, [w * 0.10] * 12 + [w * (0.10 - 0.012 * k) for k in range(7)], "Metal", sides=12, cap=True)
    T.ball(part, pts[-1], w * 0.030, "Metal", 12)


def silencer(part):
    """O tubo que engole o jato do banco: anéis de reforço, selas, a junta que deixa o aço dilatar, a coroa de água e a chaminé com os abafadores."""
    zc, ri, ro, x0, x1 = P.BENCH[2], 1.65, 1.90, -36.4, -4.7
    turn = lambda x, prof, slot, seg=72: part.transformed(FB.along_x(x, YB, zc), lambda: solid_lathe(part, prof, slot, seg))  # noqa: E731
    L = x1 - x0
    turn(x0, [(ro, 0.0), (ro, L), (ri, L)], "Metal")
    part.transformed(FB.along_x(x0, YB, zc), lambda: part.lathe([(ri, L), (ri, 0.0)], "Dark", 72))
    turn(x1 - 0.02, [(ro, 0.0), (ro + 0.32, 0.0), (ro + 0.32, 0.05), (ri, 0.05)], "Metal")               # a boca, por dentro da célula
    for x, w in ((-6.05, 0.06), (-35.0, 0.06)):                                                             # os flanges nas duas paredes
        turn(x - (w if x > -20 else 0.0), [(ro - 0.01, 0.0), (ro + 0.42, 0.0), (ro + 0.42, w), (ro - 0.01, w)], "Metal")
        s = -1 if x > -20 else 1
        bolts(part, [(x + s * w, YB + (ro + 0.30) * math.cos(TAU * k / 28), zc + (ro + 0.30) * math.sin(TAU * k / 28)) for k in range(28)], (s, 0, 0), 0.035)
    for x in (-33.4, -31.2, -26.6, -24.4, -18.6, -16.4, -14.2, -10.0):                                    # anéis em T
        turn(x, [(ro, 0.0), (ro + 0.16, 0.0), (ro + 0.16, 0.03), (ro, 0.03)], "Livery2")
        turn(x - 0.05, [(ro + 0.155, 0.0), (ro + 0.185, 0.0), (ro + 0.185, 0.13), (ro + 0.155, 0.13), (ro + 0.155, 0.0)], "Livery2")
    prof = [(ro + (0.10 if k % 2 else 0.01), 0.09 * k) for k in range(13)]                                 # a junta de dilatação
    part.transformed(FB.along_x(-22.0, YB, zc), lambda: part.lathe(prof, "Metal", 72))
    for x in (-22.10, -20.95):
        turn(x, [(ro, 0.0), (ro + 0.24, 0.0), (ro + 0.24, 0.08), (ro, 0.08)], "Metal")
    for k in range(8):
        a = TAU * (k + 0.5) / 8
        c, s = YB + (ro + 0.17) * math.cos(a), zc + (ro + 0.17) * math.sin(a)
        part.tube((-22.2, c, s), (-20.75, c, s), 0.028, "Dark", 10, caps=True)
    for x in (-29.0, -12.4):                                                               # as selas
        saddle(part, x, YB, zc, ro, 0.60)
    saddle(part, -17.5, YB, zc, ro, 0.50)
    # a coroa de água: esfria o jato logo na entrada
    part.transformed(FB.along_x(-8.0, YB, zc), lambda: part.lathe([(ro + 0.34 + 0.09 * math.cos(TAU * k / 12), 0.09 * math.sin(TAU * k / 12)) for k in range(13)], "Livery", 72))
    for k in range(16):
        a = TAU * (k + 0.5) / 16
        c, s = math.cos(a), math.sin(a)
        part.tube((-8.0, YB + (ro + 0.30) * c, zc + (ro + 0.30) * s), (-8.22, YB + (ro - 0.02) * c, zc + (ro - 0.02) * s), 0.035, "Metal", 12, caps=True)
        part.tube((-8.13, YB + (ro + 0.11) * c, zc + (ro + 0.11) * s), (-8.19, YB + (ro + 0.02) * c, zc + (ro + 0.02) * s), 0.060, "Metal", 12, caps=True)
    yv = YB + ro + 1.35                         # a água vem por baixo do piso, sobe, passa pelo registro e entra na coroa de lado
    R.rounded(part, -8.0, yv, 0.50, 0.50, 0.06, D, D + 0.22, "Concrete", bevel=0.03)
    pipe(part, [(-8.0, yv, D + 0.10), (-8.0, yv, zc), (-8.0, YB + ro + 0.36, zc)], 0.10, "Livery", flanges=False)
    G.line_valve(part, Vector((-8.0, yv, D + 1.05)), (0, 0, 1), 0.10, up=(0, 1, 0))
    G.joint(part, Vector((-8.0, yv, D + 0.32)), UP, 0.10)
    chimney(part, zc, ro)


def saddle(part, x, y, zc, r, w):
    """Sela de um tubo grande: a chapa curva, as nervuras e o bloco de concreto."""
    a0, a1, base = math.radians(-90 - 55), math.radians(-90 + 55), D + 0.45
    n = 22
    arc = [(y + (r - 0.005) * math.cos(a0 + (a1 - a0) * k / n), zc + (r - 0.005) * math.sin(a0 + (a1 - a0) * k / n)) for k in range(n + 1)]
    out = [(y + (r + 0.05) * math.cos(a0 + (a1 - a0) * k / n), zc + (r + 0.05) * math.sin(a0 + (a1 - a0) * k / n)) for k in range(n + 1)]
    for k in range(n):
        m = a0 + (a1 - a0) * (k + 0.5) / n
        part.quad([(x - w / 2, *out[k]), (x + w / 2, *out[k]), (x + w / 2, *out[k + 1]), (x - w / 2, *out[k + 1])], "Livery2", normal=(0, math.cos(m), math.sin(m)))
        for s in (-1, 1):
            part.quad([(x + s * w / 2, *arc[k]), (x + s * w / 2, *arc[k + 1]), (x + s * w / 2, *out[k + 1]), (x + s * w / 2, *out[k])], "Livery2", normal=(s, 0, 0))
        if out[k][1] > base and out[k + 1][1] > base:
            for s in (-1, 1):                   # as duas almas, da curva até o bloco
                xx = x + s * w * 0.32
                for q in (-0.012, 0.012):
                    part.quad([(xx + q, out[k][0], base), (xx + q, out[k + 1][0], base), (xx + q, *out[k + 1]), (xx + q, *out[k])], "Livery2", normal=(q, 0, 0))
    half = abs(arc[0][0] - y)
    for t in (-0.92, -0.46, 0.0, 0.46, 0.92):
        yy = y + half * t
        z = zc - math.sqrt(max((r + 0.045) ** 2 - (yy - y) ** 2, 0.0))
        if z > base + 0.02:
            part.box((x, yy, (base + z) / 2), (w * 0.86, 0.024, z - base + 0.02), "Livery2")
    R.rounded(part, x, y, w / 2 + 0.15, half + 0.20, 0.05, D, base, "Concrete", bevel=0.04)
    part.box((x, y, base + 0.008), (w + 0.12, 2 * half + 0.16, 0.03), "Metal")


def chimney(part, zc, ro):
    x0, x1, cy, ht, t = -43.5, -35.0, 4.2, D + 17.0, 0.8
    for s in (-1, 1):
        span(part, x0, x1, YB + s * (cy - t), YB + s * cy, D, ht, "Concrete")
        form_lines(part, "y", YB + s * cy, s, x0, x1, D, ht, 7, 3)
        span(part, x0 - 0.05, x1 + 0.05, YB + s * cy, YB + s * (cy + 0.055), ht - 2.6, ht - 0.9, "Livery")
    span(part, x0, x0 + t, YB - cy + t, YB + cy - t, D, ht, "Concrete")
    form_lines(part, "x", x0, -1, YB - cy, YB + cy, D, ht, 7, 3)
    wall_hole(part, x1 - t, x1, YB, zc, ro + 0.02, (YB - cy + t, YB + cy - t, D, ht))
    form_lines(part, "x", x1, 1, YB - cy, YB + cy, zc + ro + 0.9, ht, 5, 3)
    for x, s in ((x0, -1), (x1, 1)):
        a, b = sorted((x, x + s * 0.055))
        span(part, a, b, YB - cy - 0.05, YB + cy + 0.05, ht - 2.6, ht - 0.9, "Livery")
    for a, b, c, d in ((x0 - 0.1, x1 + 0.1, -cy - 0.1, -cy + t + 0.05), (x0 - 0.1, x1 + 0.1, cy - t - 0.05, cy + 0.1), (x0 - 0.1, x0 + t + 0.05, -cy + t, cy - t), (x1 - t - 0.05, x1 + 0.1, -cy + t, cy - t)):
        span(part, a, b, YB + c, YB + d, ht, ht + 0.12, "Metal")
    # os abafadores: painéis grossos de chapa com a ponta em cunha, apoiados em duas vigas
    for x in (x0 + 2.2, x1 - 2.2):
        ibeam(part, (x, YB - cy + t - 0.05, ht - 4.45), (x, YB + cy - t + 0.05, ht - 4.45), 0.40, 0.22, "Metal")
    n = 6
    for k in range(n):
        y = YB - cy + t + (2 * cy - 2 * t) * (k + 0.5) / n
        span(part, x0 + t, x1 - t, y - 0.24, y + 0.24, ht - 4.25, ht - 0.75, "Metal")
        for s in (-1, 1):
            part.quad([(x0 + t, y + s * 0.24, ht - 0.75), (x1 - t, y + s * 0.24, ht - 0.75), (x1 - t, y, ht - 0.25), (x0 + t, y, ht - 0.25)], "Metal", normal=(0, s, 0.5))
        for j in range(1, 6):
            x = x0 + t + (x1 - x0 - 2 * t) * j / 6
            span(part, x - 0.02, x + 0.02, y - 0.25, y + 0.25, ht - 4.25, ht - 0.75, "Dark")
    part.quad([(x0 + t, YB - cy + t, ht - 4.7), (x1 - t, YB - cy + t, ht - 4.7), (x1 - t, YB + cy - t, ht - 4.7), (x0 + t, YB + cy - t, ht - 4.7)], "Dark", normal=(0, 0, 1))
    # a escada, com a plataforma de inspeção no alto
    xl, yl = x0 - 0.20, YB
    A.ladder(part, xl, yl, D, ht - 3.2, (-1, 0))
    for z in (1.2, 3.6, 6.0, 8.4, 10.8, 13.2):
        for q in (-0.22, 0.22):
            part.beam((xl, yl + q, D + z), (x0 + 0.05, yl + q, D + z), 0.03, "Metal")
    zp = ht - 3.2
    for ya, yb in ((yl - 2.0, yl - 0.40), (yl + 0.40, yl + 2.0)):
        grate(part, x0 - 1.3, x0, ya, yb, zp)
        for y in (ya + 0.1, yb - 0.1):
            part.beam((x0, y, zp - 1.0), (x0 - 1.2, y, zp - 0.05), 0.07, "Metal")
            part.beam((x0, y, zp - 0.09), (x0 - 1.28, y, zp - 0.09), 0.06, "Metal", height=0.08)
        rail(part, (x0 - 1.27, ya + 0.03, zp), (x0 - 1.27, yb - 0.03, zp))
    for y in (yl - 1.97, yl + 1.97):
        rail(part, (x0 - 1.27, y, zp), (x0 - 0.05, y, zp))
    f = lambda u, out, z: (u, YB - cy - out, z)  # noqa: E731
    steel_door(part, f, -39.8, -38.7, D + 0.02, D + 2.2)
    for y in (YB - cy + 0.4, YB + cy - 0.4):
        part.tube((x1 - 0.4, y, ht + 0.10), (x1 - 0.4, y, ht + 2.1), 0.025, "Metal", 10, caps=True)
    G.lamp(part, x0 + 0.4, YB, ht + 0.22, 0.18)


# --- Torre -----------------------------------------------------------------------------------------------------------------------------------------

def piers(part, sunk=True):
    """Os dois pilares de concreto, as vigas que os unem no alto e o maciço forrado de aço que vira o jato."""
    for s in (-1, 1):
        span(part, -9.4, 9.4, s * 6.4, s * 9.4, D, PIER, "Concrete")
        R.rounded(part, 0.0, s * 7.9, 9.8, 1.9, 0.08, D, D + 1.2, "Concrete", bevel=0.10)
        form_lines(part, "y", s * 9.4, s, -9.4, 9.4, D + 1.2, PIER - 2.3, 4, 6)
        for x, q in ((-9.4, -1), (9.4, 1)):
            form_lines(part, "x", x, q, min(s * 6.4, s * 9.4), max(s * 6.4, s * 9.4), D + 1.2, PIER, 5, 1)
        span(part, -9.45, 9.45, s * 9.40, s * 9.455, PIER - 2.2, PIER - 0.6, "Livery")
    for x in (-8.4, 8.4):
        span(part, x - 1.0, x + 1.0, -6.4, 6.4, PIER - 1.6, PIER, "Concrete")
    if sunk:
        bucket(part, 6.2, 11.0, 14.2, 9.85, 6.4, -10.0, "balde")


def bucket(part, xt, zt, lx, lz, hw, lip, seed, cols=5):
    """O maciço forrado de aço que vira o jato: um quarto de elipse de (xt, zt), `lx` para trás e `lz` para baixo, entre as paredes em ±hw, até a beira em
    `lip`; no alto, a cortina de água. Devolve o x e o z do coletor."""
    n = 18                                      # o maciço: um quarto de elipse, de onde o jato bate até o canal
    curve = [(xt - lx * (1 - math.cos(a)), zt - lz * math.sin(a)) for a in (math.pi / 2 * k / n for k in range(n + 1))]
    front, low = xt + 1.15, curve[-1][1] - 0.25
    line = [(front, zt)] + curve + [(lip, low)]
    for (xa, za), (xb, zb) in zip(line, line[1:]):
        part.quad([(xa, -hw, za), (xa, hw, za), (xb, hw, zb), (xb, -hw, zb)], "Concrete", normal=(zb - za, 0, xa - xb))
    part.quad([(front, -hw, D), (front, hw, D), (front, hw, zt), (front, -hw, zt)], "Concrete", normal=(1, 0, 0))
    part.quad([(lip, -hw, D), (lip, hw, D), (lip, hw, low), (lip, -hw, low)], "Concrete", normal=(-1, 0, 0))
    form_lines(part, "x", front, 1, -hw, hw, D, zt, round(zt / 2.75), 4)
    # o forro de aço: chapas em cinco colunas, com as juntas e os parafusos
    rng = B.seeded(seed)
    gap, wl = 0.012, hw - 0.3
    for i in range(0, n, 2):
        tri = [Vector((x, 0, z)) for x, z in curve[i:i + 3]]
        nrm = Vector((-(tri[0].z - tri[2].z), 0, tri[0].x - tri[2].x)).normalized()
        for c in range(cols):
            ya, yb = -wl + 2 * wl * c / cols + gap, -wl + 2 * wl * (c + 1) / cols - gap
            shade = rng.random()
            for p, q in zip(tri, tri[1:]):
                m = Vector((-(p.z - q.z), 0, p.x - q.x)).normalized()
                a, b = p + nrm * 0.05, q + nrm * 0.05
                part.quad([(a.x, ya, a.z), (a.x, yb, a.z), (b.x, yb, b.z), (b.x, ya, b.z)], "Nozzle", normal=m, panel=shade)
            a, b = tri[0] + nrm * 0.05, tri[2] + nrm * 0.05
            for t in (0.12, 0.88):
                k = tri[0].lerp(tri[1], t * 2) if t < 0.5 else tri[1].lerp(tri[2], t * 2 - 1)
                bolts(part, [k + nrm * 0.045 + Vector((0, ya + (yb - ya) * u, 0)) for u in (0.08, 0.36, 0.64, 0.92)], nrm, 0.030, "Metal")
            for p in (a, b):                    # a espessura, nas duas beiras
                part.quad([(p.x, ya, p.z), (p.x, yb, p.z), (p.x - nrm.x * 0.07, yb, p.z - nrm.z * 0.07), (p.x - nrm.x * 0.07, ya, p.z - nrm.z * 0.07)], "Dark", normal=(tri[2] - tri[0]) * (1 if p is b else -1))
    soot_curve(part, curve, wl - 0.05)
    # a cortina de água: o coletor no alto do balde, com os bicos virados para a chapa
    xm, zm = xt + 0.58, zt + 0.42
    part.tube((xm, -hw + 0.02, zm), (xm, hw - 0.02, zm), 0.26, "Livery", 28, caps=True)
    for k in range(5):
        part.box((xm, -5.2 + 2.6 * k, (zt + zm - 0.2) / 2), (0.50, 0.24, zm - 0.2 - zt + 0.06), "Metal")
    for k in range(15):
        y = -5.6 + 0.8 * k
        part.tube((xm - 0.20, y, zm), (xm - 0.50, y, zm - 0.16), 0.07, "Metal", 14, caps=True)
        part.tube((xm - 0.44, y, zm - 0.13), (xm - 0.58, y, zm - 0.205), 0.10, "Metal", 14, caps=True)
    return xm, zm


def soot_curve(part, curve, half):
    """A queimadura do balde: riscas que descem pela curva, da altura em que o jato bate até o canal, em dois tons, mais longas no meio."""
    rng = B.seeded("fuligem do balde")
    pts = [Vector((x, 0, z)) for x, z in curve]
    nrm = [Vector((-(a.z - b.z), 0, a.x - b.x)).normalized() for a, b in zip([pts[0]] + pts[:-1], pts[1:] + [pts[-1]])]
    n, m = len(pts) - 1, 150

    def at(t, y, up):
        k = min(int(t * n), n - 1)
        f = t * n - k
        return pts[k].lerp(pts[k + 1], f) + nrm[k].lerp(nrm[k + 1], f) * (0.05 + up) + Vector((0, y, 0))
    for i, (slot, wide, first) in enumerate((("SootHeavy", 0.94, 0.30), ("Dark", 0.52, 0.42))):
        w, up = half * wide, 0.006 + 0.005 * i
        for k in range(m):
            ya, yb = w * (2 * k / m - 1), w * (2 * (k + 1) / m - 1)
            c = (ya + yb) / (2 * w)
            edge = 1 - abs(c) ** 2.2
            t0 = min(first - 0.12 + 0.34 * (1 - edge) + 0.34 * rng.random() ** 0.7, 0.95)
            root = t0 + 0.05 + 0.10 * rng.random()
            t1 = 1.0 if i == 0 and edge > 0.35 else min(1.0, 0.62 + 0.38 * edge * (0.6 + 0.6 * rng.random()))
            if t1 - root < 0.08:
                continue
            last = t1 if t1 >= 1.0 else t1 - 0.05
            cuts = [root] + [j / n for j in range(n + 1) if root + 0.004 < j / n < last - 0.004] + [last]
            ym = ya + (yb - ya) * rng.random()
            part.quad([at(t0, ym, up), at(root, ya, up), at(root, yb, up)], slot, normal=nrm[min(int(t0 * n), n)])
            for a, b in zip(cuts, cuts[1:]):
                part.quad([at(a, ya, up), at(b, ya, up), at(b, yb, up), at(a, yb, up)], slot, normal=nrm[min(int(a * n), n)])
            if last < t1:
                part.quad([at(last, ya, up), at(t1, ym, up), at(last, yb, up)], slot, normal=nrm[min(int(last * n), n)])


def canal(part):
    """O canal do jato: as paredes baixam até a ponta, com pilaretes por fora, o chão queimado e a canaleta que recolhe a água."""
    x0, x1, h0, h1 = -59.0, -10.0, 1.4, 5.0
    top = lambda x: D + h0 + (h1 - h0) * (x - x0) / (x1 - x0)  # noqa: E731
    for s in (-1, 1):
        ya, yb = s * 7.8, s * 8.55
        ends = [(x0, D), (x1, D), (x1, top(x1)), (x0, top(x0))]
        for y, q in ((ya, -s), (yb, s)):
            part.quad([(x, y, z) for x, z in ends], "Concrete", normal=(0, q, 0))
        for x, q in ((x0, -1), (x1, 1)):
            part.quad([(x, ya, D), (x, yb, D), (x, yb, top(x)), (x, ya, top(x))], "Concrete", normal=(q, 0, 0))
        a, b = Vector((x0 - 0.05, (ya + yb) / 2, top(x0) + 0.05)), Vector((x1, (ya + yb) / 2, top(x1) + 0.05))
        part.beam(a, b, 0.95, "Concrete", height=0.16)                                                    # o coroamento
        n = 9
        for k in range(n + 1):
            x = x0 + 0.4 + (x1 - x0 - 0.8) * k / n
            zt = top(x) - 0.10
            c, d = sorted((yb - s * 0.02, yb + s * 0.40))
            span(part, x - 0.25, x + 0.25, c, d, D, zt, "Concrete")
            if 0 < k < n:
                for y, q in ((ya, -s),):
                    o0, o1 = sorted((y - q * 0.01, y + q * 0.004))
                    span(part, x - 0.010, x + 0.010, o0, o1, D, top(x), "Dark")
    part.transformed(Matrix.Rotation(math.pi, 4, "Z"), lambda: G.scorch(part, lambda _: D, [10.0, 44.0], 7.7, 10.05, 44.0))
    # a canaleta da ponta, com a grelha
    for a, b in ((x0 - 0.62, x0 - 0.50), (x0 - 0.12, x0)):
        span(part, a, b, -8.5, 8.5, D, D + 0.05, "Metal")
    span(part, x0 - 0.52, x0 - 0.10, -8.5, 8.5, D, D + 0.012, "Dark")
    for k in range(114):
        y = -8.43 + 0.149 * k
        span(part, x0 - 0.51, x0 - 0.11, y - 0.012, y + 0.012, D + 0.01, D + 0.045, "Metal")


def column(part, x, y):
    """Pilar em H, com a chapa de base chumbada e as emendas parafusadas."""
    t, w = 0.05, 0.62
    for s in (-1, 1):
        part.box((x, y + s * (w - t) / 2, (PIER + TOP + PISO) / 2), (w, t, TOP + PISO - PIER), "Body")
    part.box((x, y, (PIER + TOP + PISO) / 2), (t, w - 2 * t, TOP + PISO - PIER), "Body")
    S.footing(part, x, y, 1.15, PIER, 0.06)
    for s in (-1, 1):                           # as nervuras do pé
        for q in (-1, 1):
            S.plate(part, [(x + s * 0.02 + s * 0.29, y + q * 0.26, PIER + 0.05), (x + s * 0.54, y + q * 0.26, PIER + 0.05), (x + s * 0.31, y + q * 0.26, PIER + 0.55)], 0.03, "Body")
    for z in (LEVELS[1] + 1.4, LEVELS[3] + 1.4):
        for s in (-1, 1):
            part.box((x, y + s * (w / 2 + 0.012), z), (w - 0.08, 0.03, 0.9), "Body")
            bolts(part, [(x + i * 0.18, y + s * (w / 2 + 0.026), z + j * 0.15) for i in (-1, 1) for j in (-2.4, -1.4, -0.5, 0.5, 1.4, 2.4)], (0, s, 0), 0.024)


def frame(part):
    """A treliça: pilares, vigas em I nos três lados fechados e as diagonais em K, com as chapas dos nós."""
    for sx in (-1, 1):
        for sy in (-1, 1):
            column(part, sx * HX, sy * HY)
    for k, z in enumerate(LEVELS):
        zb = z + (0.0 if k else 0.28)           # as primeiras assentam no concreto
        h = 0.52
        for s in (-1, 1):
            ibeam(part, (-HX + 0.03, s * HY, zb), (HX - 0.03, s * HY, zb), h, 0.32)
        ibeam(part, (-HX, -HY + 0.27, zb), (-HX, HY - 0.27, zb), h, 0.32)
        if k in (0, len(LEVELS) - 1):
            ibeam(part, (HX, -HY + 0.27, zb), (HX, HY - 0.27, zb), h, 0.32)
        if k == len(LEVELS) - 1:
            continue
        z1 = LEVELS[k + 1] - 0.30
        z0 = zb + 0.30
        for s in (-1, 1):                       # cada face: (canto, meio)
            faces = [((s * HX * 0.955, HY * 1.0, z0), (0.0, HY, z1), (0, 1, 0)), ((s * HX * 0.955, -HY, z0), (0.0, -HY, z1), (0, 1, 0)), ((-HX, s * HY * 0.955, z0), (-HX, 0.0, z1), (1, 0, 0))]
            for a, b, nrm in faces:
                a, b, nrm = Vector(a), Vector(b), Vector(nrm)
                part.tube(a, b, 0.11, "Accent", 20, caps=True)
                out = Vector((a.x - b.x, a.y - b.y, 0)).normalized()
                S.plate(part, [a + out * 0.10 - UP * 0.10, a - out * 0.62 - UP * 0.10, a - out * 0.62 + UP * 0.22, a - out * 0.38 + UP * 0.52, a + out * 0.10 + UP * 0.52], 0.025, "Body")
                if s > 0:                       # a chapa do meio serve às duas diagonais
                    S.plate(part, [b + out * 0.75 + UP * 0.10, b - out * 0.75 + UP * 0.10, b - out * 0.40 - UP * 0.42, b + out * 0.40 - UP * 0.42], 0.025, "Body")


BRIDGE = (-3.72, -2.48)             # por onde se entra em cada piso, vindo da escada


def floors(part, roofed=False):
    """Os pisos de grade, abertos para a frente, por onde o estágio entra, com as vigotas, o rodapé e o guarda-corpo por dentro e por fora."""
    e = HX - 0.20
    for k in range(1, len(LEVELS) - (1 if roofed else 0)):       # com a torre coberta, o último vira telhado
        z = LEVELS[k] + PISO
        last = k == len(LEVELS) - 1
        if LEVELS[k] < Z0:                      # embaixo do estágio: só uma passarela em volta, para chegar à saia e ao bocal
            hole_x, hole_y = 5.2, 5.2
        else:
            hole_x = hole_y = 2.6 if last else HOLE
        blocks = [(-e, -hole_x, -e, e), (-hole_x, e, -e, -hole_y), (-hole_x, e, hole_y, e)]
        if last:
            blocks.append((hole_x, e, -hole_y, hole_y))
        for x0, x1, y0, y1 in blocks:
            grate(part, x0, x1, y0, y1, z)
        # as vigas por baixo da grade: duas que cruzam a torre junto ao vão, e as vigotas até as bordas
        zj = z - 0.06 - 0.13
        for s in (-1, 1):
            ibeam(part, (-HX + 0.05, s * (hole_y + 0.10), zj), (HX - (0.05 if last else 0.12), s * (hole_y + 0.10), zj), 0.26, 0.16, "Body", t=0.018)
            for x in (-5.4, -2.7, 0.0, 2.7, 5.4) + (() if last else (e - 0.08,)):
                ibeam(part, (x, s * (hole_y + 0.10), zj), (x, s * (HY - 0.02), zj), 0.24, 0.12, "Body", t=0.016)
        ibeam(part, (-hole_x - 0.10, -hole_y, zj), (-hole_x - 0.10, hole_y, zj), 0.26, 0.16, "Body", t=0.018)
        if last:
            ibeam(part, (hole_x + 0.10, -hole_y, zj), (hole_x + 0.10, hole_y, zj), 0.26, 0.16, "Body", t=0.018)
        i, o = 0.05, e - 0.03
        rail(part, (-o, -o, z), (-o, o, z))
        rail(part, (-o, -o, z), (o, -o, z))
        rail(part, (-o, o, z), (BRIDGE[0], o, z))
        rail(part, (BRIDGE[1], o, z), (o, o, z))
        rail(part, (-hole_x - i, -hole_y - i, z), (-hole_x - i, hole_y + i, z))
        for s in (-1, 1):
            rail(part, (-hole_x - i, s * (hole_y + i), z), (hole_x + i if last else o, s * (hole_y + i), z))
            if not last:
                rail(part, (o, s * (hole_y + i), z), (o, s * o, z))
        if last:
            rail(part, (hole_x + i, -hole_y - i, z), (hole_x + i, hole_y + i, z))
            rail(part, (o, -o, z), (o, o, z))
        for sx in (-1, 1):                      # as luminárias, embaixo das vigotas
            for sy in (-1, 1):
                c = (sx * 5.4, sy * (hole_y + HY) / 2, zj - 0.12)
                part.box((c[0], c[1], c[2] - 0.035), (0.16, 1.2, 0.07), "Dark")
                part.box((c[0], c[1], c[2] - 0.073), (0.12, 1.14, 0.008), "LightPanel")


def stairs(part, wall=None):
    """A escada, no lado +Y: quatro lances até o alto dos pilares e dois por piso. Cada patamar de piso tem a ponte que entra na torre.
    `wall`: o y da fachada, na torre fechada, onde as pontes param."""
    yc, w, run = HY + 3.1, 2.4, 5.0
    y0, y1, zs = yc - w / 2, yc + w / 2, [LEVELS[0] + PISO]
    R.rounded(part, 0.0, yc, 4.3, 1.75, 0.08, D, D + 0.25, "Concrete", bevel=0.05)
    T.stairs(part, 0.0, yc, D + 0.25, zs[0], (zs[0] - D - 0.25) / 4, w, run)
    T.stairs(part, 0.0, yc, zs[0], LEVELS[-1] + PISO, STEP / 2, w, run)
    flight = [D + 0.25 + (zs[0] - D - 0.25) * k / 4 for k in range(1, 5)] + [zs[0] + STEP / 2 * k for k in range(1, 2 * len(LEVELS) - 1)]
    floor_z = [z + PISO for z in LEVELS]
    for k, z in enumerate(flight):
        s = 1 if k % 2 == 0 else -1
        a, b = sorted((s * (run / 2 + 0.03), s * (run / 2 + 1.17)))
        rail(part, (a, y1 - 0.03, z), (b, y1 - 0.03, z))
        here = any(abs(z - f) < 0.02 for f in floor_z)
        for x in (-3.7, 3.7):                   # as colunas da escada se prendem umas às outras em todo patamar
            part.beam((x, y0, z - 0.17), (x, y1, z - 0.17), 0.10, "Metal", height=0.14)
        for y in (y0, y1):
            part.beam((-3.7, y, z - 0.17), (3.7, y, z - 0.17), 0.10, "Metal", height=0.14)
        if not here:
            rail(part, (a, y0 + 0.03, z), (b, y0 + 0.03, z))
            continue
        yi = wall or (HY - 0.20 if z > LEVELS[0] + 1 else HY + 0.2)
        grate(part, BRIDGE[0], BRIDGE[1], yi, y0 + 0.02, z)
        for x in BRIDGE:
            c = x + (0.04 if x == BRIDGE[0] else -0.04)
            part.beam((c, wall or HY - 0.05, z - 0.13), (c, y0 + 0.05, z - 0.13), 0.08, "Metal", height=0.14)
            rail(part, (c, yi + (0.02 if z > LEVELS[0] + 1 else 0.05), z), (c, y0, z))
        part.beam((3.7, wall or HY + 0.10, z - 0.17), (3.7, y0, z - 0.17), 0.10, "Metal", height=0.14)          # a outra coluna também se prende na torre
    # no fim, o corrimão que fecha o vão do último lance
    z = flight[-1]
    rail(part, (-2.53, y0 + 0.05, z), (-2.53, yc - 0.02, z))


def ring_body(part, r, z, h=0.80, free=lambda a: abs(math.sin(math.radians(a))) < 0.5 or a > 180):
    """O anel em volta da origem, para um casco de raio `r`, com a base em `z`; `free(graus)`: onde cabe uma garra. Devolve o raio de fora e a altura."""
    ri, ro = r + P.CLEAR, r + 0.62
    solid_lathe(part, [(ri, z), (ro, z), (ro, z + 0.05), (ro - 0.10, z + 0.05), (ro - 0.10, z + h - 0.05), (ro, z + h - 0.05), (ro, z + h), (ri, z + h), (ri, z)], "Accent", 96, (0.0, 0.0))
    for k in range(32):
        a = TAU * (k + 0.5) / 32
        put(part, 0, 0, 0, math.degrees(a), lambda: part.box((ro - 0.055, 0, z + h / 2), (0.10, 0.03, h - 0.09), "Accent"))
        c, s = math.cos(a), math.sin(a)
        part.tube(((ro - 0.08) * c, (ro - 0.08) * s, z + h), ((ro - 0.08) * c, (ro - 0.08) * s, z + h + 0.035), 0.026, "Dark", 6, caps=True, smooth=False)
    for k in range(8):                          # as garras: o macaco deitado e a sapata, que fecha até a folga do casco
        a = 45.0 * k + 22.5

        def clamp():
            part.box((ri + 0.07, 0, z + h + 0.11), (0.14, 0.34, 0.20), "Dark")
            part.tube((ri + 0.13, 0, z + h + 0.11), (ri + 0.34, 0, z + h + 0.11), 0.05, "GlossSilver", 16, caps=True)
            part.tube((ri + 0.28, 0, z + h + 0.11), (ro - 0.02, 0, z + h + 0.11), 0.085, "Livery", 20, caps=True)
            part.box((ro - 0.12, 0, z + h + 0.05), (0.16, 0.22, 0.12), "Metal")
        if free(a):
            put(part, 0, 0, 0, a, clamp)
    return ro, h


def thrust_ring(part):
    """O anel que segura o estágio pela base: a caixa de aço com as nervuras, as garras em volta e as vigas que levam o empuxo aos pilares."""
    r, z = P.HULL, Z0 + 0.10
    ro, h = ring_body(part, r, z)
    # as duas vigas mestras, de pilar a pilar, e as quatro travessas até o anel
    yg = HY - 0.55
    for s in (-1, 1):
        ibeam(part, (-HX, s * yg, z + 0.10), (HX, s * yg, z + 0.10), 1.0, 0.42, t=0.045)
        for x in (-HX, HX):                     # o console que a prende em cada pilar
            part.box((x, s * (HY - 0.42), z + 0.10), (0.56, 0.24, 1.1), "Body")
        for x in (-1.45, 1.45):
            y0 = math.sqrt((ro - 0.12) ** 2 - x * x)
            ibeam(part, (x, s * y0, z + 0.36), (x, s * (yg - 0.02), z + 0.36), 0.66, 0.34, t=0.035)
        for x in (-6.0, -4.0, 4.0, 6.0):
            for q in (-1, 1):
                part.box((x, s * yg + q * 0.11, z + 0.10), (0.03, 0.19, 0.91), "Body")
    # a placa de engate do propelente, em pé sobre o anel, com as três bocas a um palmo do casco
    zt = z + h
    part.box((0.25, 2.50, zt + 0.50), (1.9, 0.05, 1.0), "Metal")
    for x in (-0.6, 1.1):
        S.plate(part, [(x, 2.51, zt - 0.02), (x, 2.51, zt + 0.7), (x, 2.42, zt + 0.7), (x, 2.18, zt - 0.02)], 0.03, "Metal")
    bolts(part, [(-0.62 + 0.29 * k, 2.475, zt + q) for k in range(7) for q in (0.07, 0.93)], (0, -1, 0), 0.016)


ENGATE = {"lox": (0.90, 0.14), "fuel": (0.25, 0.11), "gas": (-0.40, 0.05)}       # x e raio de cada boca na placa


def umbilicals(part, wall=None):
    """Do lado de fora da torre até a placa de engate, por baixo do piso: as três linhas sobem juntas e entram acima da diagonal."""
    zt, zu = Z0 + 0.10 + 0.80 + 0.55, 22.55
    ends = {}
    for name, (xe, r) in ENGATE.items():
        xr, yi, slot = {"lox": (5.0, 6.2, "Body"), "fuel": (6.2, 5.2, "Accent"), "gas": (7.1, 4.4, "Metal")}[name]
        yr = 10.5
        ends[name] = (xr, yr, r)
        z0 = RUN_Z if name != "gas" else GAS_Z
        pts = RUNS[name][:-1] + [(xr, yr, z0), (xr, yr, zu), (xr, yi, zu), (xe, yi, zu), (xe, yi, zt), (xe, 2.49, zt)]
        pipe(part, pts, r, slot, bend=1.8)
        d = Vector((0, 1, 0))
        G.joint(part, Vector((xe, 2.62, zt)), d, r)
        part.tube((xe, 2.50, zt), (xe, P.HULL + 0.10, zt), r * 0.95, "Metal", 26, caps=True)               # a boca, com o fole e o anel de vedação
        bellows(part, xe, 2.40, P.HULL + 0.22, zt, r)
        part.tube((xe, P.HULL + 0.13, zt), (xe, P.HULL + 0.05, zt), r * 1.35, "Accent", 26, caps=True, smooth=False)
        for z in (3.4, 6.2, 9.0, 12.0):         # as braçadeiras no concreto e, para cima, nas vigas
            part.box((xr, 9.40 + (yr - r - 9.40) / 2, z), (0.10, yr - r - 9.38, 0.12), "Metal")
            part.tube((xr, yr, z - 0.04), (xr, yr, z + 0.04), r + 0.014, "Dark", 24, caps=True)
        for z in (LEVELS[1], LEVELS[0] + 0.30):
            part.beam((xr, wall or HY + 0.10, z), (xr, yr - r + 0.01, z), 0.10, "Metal", height=0.12)
            part.tube((xr, yr, z - 0.04), (xr, yr, z + 0.04), r + 0.014, "Dark", 24, caps=True)
        for x in (xe + 0.6, (xe + xr) / 2):     # os tirantes, do piso de cima
            part.tube((x - 0.03, yi, zu), (x + 0.03, yi, zu), r + 0.014, "Dark", 24, caps=True)
            part.tube((x, yi, zu + r), (x, yi, LEVELS[2] + PISO - 0.05), 0.014, "Metal", 10, caps=True)
            part.box((x, yi, LEVELS[2] + PISO - 0.052), (0.26, 0.26, 0.016), "Metal")                       # a presilha, por baixo da grade
    return ends


def bellows(part, x, ya, yb, z, r):
    n = 7
    prof = [(r * (1.18 if k % 2 else 0.98), abs(ya - yb) * k / (2 * n)) for k in range(2 * n + 1)]
    part.transformed(Matrix.Translation((x, ya, z)) @ Matrix.Rotation(math.radians(90), 4, "X"), lambda: part.lathe(prof, "Metal", 26))


def gantry(part):
    """O pórtico do alto: duas vigas-caixão em balanço para a frente, sobre quatro pernas, e o carro que iça o estágio do transportador."""
    zg, y0 = TOP + 5.4, 2.2
    x0, x1 = -8.2, 17.2
    for s in (-1, 1):
        part.box(((x0 + x1) / 2, s * y0, zg), (x1 - x0, 0.46, 1.0), "Accent")
        for z in (-0.52, 0.52):
            part.box(((x0 + x1) / 2, s * y0, zg + z), (x1 - x0, 0.66, 0.05), "Accent")
        for k in range(13):
            x = x0 + 0.6 + (x1 - x0 - 1.2) * k / 12
            for q in (-1, 1):
                part.box((x, s * y0 + q * 0.27, zg), (0.04, 0.09, 1.0), "Accent")
        part.box(((x0 + x1) / 2, s * y0, zg + 0.59), (x1 - x0 - 0.4, 0.08, 0.10), "Metal")                  # o trilho do carro
        for x in (x0 + 0.3, x1 - 0.3):
            part.box((x, s * y0, zg + 0.80), (0.20, 0.30, 0.52), "Dark")
        for sx in (-1, 1):                      # as pernas: descem ao alto dos pilares
            a, b = Vector((sx * HX, s * HY, TOP + PISO)), Vector((sx * 4.4, s * y0, zg - 0.54))
            part.box((sx * HX, s * HY, TOP + PISO + 0.02), (0.9, 0.9, 0.05), "Body")
            part.tube(a, b, 0.17, "Body", 24, caps=True)
            part.box((sx * 4.4, s * y0, zg - 0.56), (0.7, 0.6, 0.05), "Body")
        a, b = Vector((HX, s * HY, TOP + PISO)), Vector((14.6, s * y0, zg - 0.54))
        part.tube(a, b, 0.13, "Body", 22, caps=True)
        part.box((14.6, s * y0, zg - 0.56), (0.6, 0.6, 0.05), "Body")
    for x in (x0 + 0.2, -4.4, 4.4, 16.9):
        ibeam(part, (x, -y0 + 0.2, zg), (x, y0 - 0.2, zg), 0.7, 0.30, "Accent")
    ya = y0 + 0.42                              # a passarela de manutenção, com o guarda-corpo
    grate(part, x0, x1, ya - 0.08, ya + 0.72, zg + 0.20)
    for k in range(9):
        x = x0 + 0.4 + (x1 - x0 - 0.8) * k / 8
        part.beam((x, y0 + 0.2, zg - 0.40), (x, ya + 0.66, zg + 0.12), 0.06, "Metal")
        part.beam((x, y0 + 0.2, zg + 0.10), (x, ya + 0.70, zg + 0.10), 0.06, "Metal", height=0.08)
    rail(part, (x0 + 0.03, ya + 0.69, zg + 0.20), (x1 - 0.03, ya + 0.69, zg + 0.20))
    for x in (x0 + 0.03, x1 - 0.03):
        rail(part, (x, ya, zg + 0.20), (x, ya + 0.69, zg + 0.20))
    A.ladder(part, -6.8, ya + 0.95, TOP + PISO, zg + 0.20, (0, 1), cage=False)
    for z in (1.4, 3.2, 4.9):
        for q in (-0.22, 0.22):
            part.beam((-6.8 + q, ya + 0.95, TOP + PISO + z), (-6.8 + q, y0 + 0.2, max(TOP + PISO + z, zg - 0.45)), 0.03, "Metal")
    # o carro: as cabeceiras com as rodas no trilho, o guincho e os cabos
    xc, zr = 12.5, zg + 0.64
    for s in (-1, 1):
        part.box((xc, s * y0, zr + 0.36), (2.6, 0.34, 0.36), "Livery2")
        for u in (-0.95, 0.95):
            part.tube((xc + u, s * y0 - 0.10, zr + 0.17), (xc + u, s * y0 + 0.10, zr + 0.17), 0.18, "Metal", 26, caps=True)
            part.tube((xc + u, s * y0 - 0.19, zr + 0.18), (xc + u, s * y0 + 0.19, zr + 0.18), 0.05, "Dark", 14, caps=True)
    for u in (-1.1, 1.1):
        part.box((xc + u, 0, zr + 0.42), (0.26, 2 * y0, 0.30), "Livery2")
    zd = zr + 1.0
    for y in (-1.15, 0.95):
        part.box((xc, y, zr + 0.72), (0.9, 0.08, 1.0), "Livery2")
        for u in (-0.40, 0.40):
            part.box((xc + u * 1.7, y, zr + 0.52), (0.9, 0.10, 0.10), "Livery2")
    solid = [(0.0, 0.0), (0.46, 0.0), (0.46, 0.06), (0.36, 0.06)] + [(0.36 + (0.025 if k % 2 else 0.0), 0.06 + 0.058 * k) for k in range(33)] + [(0.36, 1.94), (0.46, 1.94), (0.46, 2.0), (0.0, 2.0)]
    part.transformed(Matrix.Translation((xc, 0.90, zd)) @ Matrix.Rotation(math.radians(90), 4, "X"), lambda: solid_lathe(part, solid, "Dark", 36))
    R.rounded(part, xc, 1.42, 0.34, 0.42, 0.05, zr + 0.55, zr + 1.35, "Livery", bevel=0.04)
    part.tube((xc, 1.42, zd), (xc, 0.95, zd), 0.10, "Metal", 16, caps=True)
    low = TOP - 3.0
    for dx in (-0.36, 0.36):
        for y in (-0.16, 0.16):
            part.tube((xc + dx, y, zd), (xc + dx * 0.75, y * 0.9, low + 0.15), 0.016, "Metal", 8, caps=True)
    hook(part, xc, 0.0, low, 0.75)
    G.lamp(part, x1 - 0.3, y0, zg + 1.15, 0.20)
    G.lamp(part, x0 + 0.3, -y0, zg + 1.15, 0.20)


# --- Caixa-d'água ------------------------------------------------------------------------------------------------------------------------------------

def water_tower(part):
    """O reservatório do dilúvio: o esferoide apoiado no equador por seis pernas, o tubo central, a passarela em volta e a escada até o alto."""
    x, y = 0.0, -28.0
    zc, r, h = 33.0, 7.0, 5.04
    at = lambda rr: h * math.sqrt(max(1 - (rr / r) ** 2, 0.0))  # noqa: E731
    prof = [(r * math.cos(a), zc + h * math.sin(a)) for a in (math.radians(-90 + 180 * k / 48) for k in range(49))]
    prof[0], prof[-1] = (0.0, zc - h), (0.0, zc + h)
    part.lathe(prof, "Body", 96, offset=(x, y))
    for deg in (-52, -26, 26, 52):              # os cordões de solda entre as faixas de chapa
        a = math.radians(deg)
        q = [((r + o) * math.cos(a + e), zc + (h + o) * math.sin(a + e)) for e, o in ((-0.006, 0.0), (-0.004, 0.012), (0.004, 0.012), (0.006, 0.0))]
        part.lathe(q, "Body", 96, offset=(x, y), panel=1.0)
    band = [((r + 0.012) * math.cos(a), zc + (h + 0.012) * math.sin(a)) for a in (math.radians(2 + 16 * k / 8) for k in range(9))]
    part.lathe(band, "Livery", 96, offset=(x, y))
    # o tubo central, que é por onde a água desce: a base, a porta de visita e a saia que abre no fundo do tanque
    R.rounded(part, x, y, 1.9, 1.9, 0.10, D, D + 0.45, "Concrete", bevel=0.08)
    solid_lathe(part, [(1.45, D + 0.45), (1.45, D + 0.52), (1.1, D + 0.52), (1.1, zc - 6.9), (1.9, zc - at(1.9) + 0.06)], "Body", 48, (x, y))
    for k in range(20):
        a = TAU * k / 20
        part.tube((x + 1.28 * math.cos(a), y + 1.28 * math.sin(a), D + 0.5), (x + 1.28 * math.cos(a), y + 1.28 * math.sin(a), D + 0.60), 0.035, "Dark", 6, caps=True, smooth=False)
    for z in (6.0, 12.0, 18.0, 24.0):
        solid_lathe(part, [(1.1, z), (1.17, z), (1.17, z + 0.10), (1.1, z + 0.10)], "Body", 48, (x, y))
    # as pernas, tangentes ao equador, com a chapa que espalha a carga no casco
    R0, zw = r + 0.02, zc - 1.75
    legs = [(x + R0 * math.cos(a), y + R0 * math.sin(a)) for a in (math.pi / 3 * k + math.pi / 6 for k in range(6))]
    rings = [D + 1.0, 11.0, 21.0, 30.2]
    for i, (lx, ly) in enumerate(legs):
        R.rounded(part, lx, ly, 0.62, 0.62, 0.06, D, D + 0.55, "Concrete", bevel=0.06)
        S.footing(part, lx, ly, 0.95, D + 0.55, 0.04)
        solid_lathe(part, [(0.28, D + 0.58), (0.28, zc + 0.10), (0.20, zc + 0.35), (0.0, zc + 0.42)], "Metal", 26, (lx, ly))
        nx, ny = legs[(i + 1) % 6]
        for z in rings[1:]:
            part.tube((lx, ly, z), (nx, ny, z), 0.10, "Metal", 16, caps=True)
        for za, zb in zip(rings, rings[1:]):    # os tirantes, que se cruzam num anel
            a, b, c, d = Vector((lx, ly, za + 0.25)), Vector((nx, ny, zb - 0.25)), Vector((nx, ny, za + 0.25)), Vector((lx, ly, zb - 0.25))
            m = (a + b) / 2
            n = Vector((m.x - x, m.y - y, 0)).normalized()
            for p in (a, b, c, d):
                part.tube(p, m + (p - m).normalized() * 0.16, 0.030, "Metal", 10, caps=True)
            q = n.to_track_quat("Z", "Y").to_matrix().to_4x4()
            part.transformed(Matrix.Translation(m) @ q, lambda: part.lathe([(0.19, -0.03), (0.19, 0.03), (0.14, 0.03), (0.14, -0.03), (0.19, -0.03)], "Metal", 28, smooth=False))
        for z in rings[1:-1]:                   # os raios que travam o tubo central
            d = Vector((lx - x, ly - y, 0)).normalized()
            part.tube((x + 1.08 * d.x, y + 1.08 * d.y, z), (lx, ly, z), 0.035, "Metal", 10, caps=True)
    # a passarela, com a falha por onde chega a escada
    ri, ro, lad = 6.62, 7.90, math.radians(210)
    n = 60
    gap = 0.42 / 7.6
    a0, a1 = lad + gap, lad + TAU - gap
    pt = lambda rr, a, z: (x + rr * math.cos(a), y + rr * math.sin(a), z)  # noqa: E731
    part.lathe([(ri - 0.10, zw - 0.06), (ro, zw - 0.06), (ro, zw), (ri - 0.10, zw)], "Metal", 96, theta0=a0, theta1=a1, offset=(x, y), smooth=False)
    part.lathe([(ri - 0.10, zw - 0.06), (6.95, zw - 0.06), (6.95, zw), (ri - 0.10, zw)], "Metal", 200, theta0=lad - gap - 0.01, theta1=lad + gap + 0.01, offset=(x, y), smooth=False)
    for k in range(24):
        a = a0 + (a1 - a0) * (k + 0.5) / 24
        part.beam(pt(6.45, a, zw - 0.62), pt(ro - 0.08, a, zw - 0.08), 0.07, "Metal")
    ringp = [Vector(pt(ro - 0.05, a0 + (a1 - a0) * k / n, zw)) for k in range(n + 1)]
    for z in (0.55, 1.08):
        part.sweep([p + UP * z for p in ringp], [0.022] * (n + 1), "Accent", sides=8, cap=True)
    part.sweep([p + UP * 0.07 for p in ringp], [0.045] * (n + 1), "Accent", sides=4, cap=True)
    for p in ringp[::2]:
        part.tube(p, p + UP * 1.09, 0.022, "Accent", 10, caps=True)
    out = Vector((math.cos(lad), math.sin(lad), 0))
    lx, ly = x + 7.62 * out.x, y + 7.62 * out.y
    A.ladder(part, lx, ly, D + 0.52, zw, (out.x, out.y))
    side = Vector((-out.y, out.x, 0))
    for k in range(9):
        z = D + 1.5 + k * 3.5
        for q in (-0.22, 0.22):
            c = Vector((lx, ly, z)) + side * q
            part.beam(c, c - out * 0.45, 0.03, "Metal")
    for q in (-1, 1):                           # o fim do guarda-corpo encontra os montantes da escada
        e = ringp[0 if q > 0 else -1]
        for z in (0.55, 0.98):
            part.tube(e + UP * z, Vector((lx, ly, zw + z)) + side * q * 0.22, 0.020, "Accent", 10, caps=True)
    # a escada curva até o topo, com a escotilha, o respiro e a luz
    a = math.radians(180)                       # entre duas pernas
    for q in (-1, 1):
        w = Vector((-math.sin(a), math.cos(a), 0)) * 0.22 * q
        pts = [Vector((x, y, zc)) + Vector((math.cos(a) * (r + 0.16) * math.cos(t), math.sin(a) * (r + 0.16) * math.cos(t), (h + 0.16) * math.sin(t))) + w for t in (math.radians(-20 + 98 * k / 40) for k in range(41))]
        pts.append(Vector((x, y, zc + h - 0.02)) + Vector((math.cos(a), math.sin(a), 0)) * 1.27 + w)          # morre na plataforma do topo
        part.sweep(pts, [0.022] * 42, "Accent", sides=10, cap=True)
        for k in range(2, 41, 6):
            p = pts[k]
            t = math.radians(-20 + 98 * k / 40)
            part.tube(p, p - Vector((math.cos(a) * math.cos(t), math.sin(a) * math.cos(t), math.sin(t))) * 0.19, 0.014, "Accent", 8, caps=True)
    for k in range(52):
        t = math.radians(-19 + 96 * k / 51)
        c = Vector((x, y, zc)) + Vector((math.cos(a) * (r + 0.16) * math.cos(t), math.sin(a) * (r + 0.16) * math.cos(t), (h + 0.16) * math.sin(t)))
        w = Vector((-math.sin(a), math.cos(a), 0)) * 0.22
        part.tube(c - w, c + w, 0.013, "Accent", 8)
    zt = zc + h
    solid_lathe(part, [(1.30, zt - 0.10), (1.30, zt + 0.06), (0.0, zt + 0.06)], "Metal", 48, (x, y))
    ring = [Vector((x + 1.26 * math.cos(b), y + 1.26 * math.sin(b), zt + 0.06)) for b in (a + 0.30 + (TAU - 0.60) * k / 30 for k in range(31))]
    for z in (0.55, 1.05):
        part.sweep([p + UP * z for p in ring], [0.020] * 31, "Accent", sides=8, cap=True)
    for p in ring[::3]:
        part.tube(p, p + UP * 1.06, 0.020, "Accent", 8, caps=True)
    solid_lathe(part, [(0.30, zt + 0.06), (0.30, zt + 0.60), (0.48, zt + 0.62), (0.48, zt + 0.74), (0.20, zt + 0.90), (0.0, zt + 0.92)], "Metal", 32, (x, y))
    part.tube((x + 0.75, y, zt + 0.05), (x + 0.75, y, zt + 1.99), 0.03, "Metal", 10, caps=True)
    G.lamp(part, x + 0.75, y, zt + 1.98, 0.16)


def deluge_main(part, end=((6.78, -6.36, 11.42),)):
    """A adutora: sai do pé do tubo central, passa por dois registros, sobe pela face do pilar e entra no coletor do balde."""
    r, z, xc = 0.36, D + 1.55, 6.78
    pts = [(0.0, -26.98, z), (0.0, -24.9, z), (3.1, -24.9, z), (3.1, -15.6, z), (xc, -15.6, z), (xc, -10.05, z), (xc, -10.05, 11.42), *end]
    pipe(part, pts, r, "Livery", bend=1.6)
    sleeve(part, (0.0, -26.90, z), (0, 1, 0), r)
    sleeve(part, (xc, -9.40, 11.42), (0, -1, 0), r)
    for y in (-20.2, -18.2):
        G.line_valve(part, Vector((3.1, y, z)), (0, 1, 0), r)
    for x, y, along in ((3.1, -22.2, "y"), (3.1, -16.9, "y"), (5.0, -15.6, "x"), (xc, -12.6, "y")):
        trestle(part, x, y, along, [(0.0, r, z)])
    for zz in (4.6, 7.8):
        part.box((xc, (-9.38 - 10.05 + r) / 2, zz), (0.30, 10.05 - r - 9.38 + 0.02, 0.16), "Metal")
        part.tube((xc, -10.05, zz - 0.06), (xc, -10.05, zz + 0.06), r + 0.03, "Dark", 32, caps=True)


# --- Parque de tanques ---------------------------------------------------------------------------------------------------------------------------------

RUN_Z, GAS_Z = D + 1.25, D + 1.80
TX0, TX1, TY0, TY1 = P.solid("Tanques")
RUNS = {"lox": [(3.6, 29.5, RUN_Z), (3.6, 14.8, RUN_Z), (5.0, 14.8, RUN_Z), (5.0, 10.5, RUN_Z)],
        "fuel": [(9.6, 29.8, RUN_Z), (9.6, 13.4, RUN_Z), (6.2, 13.4, RUN_Z), (6.2, 10.5, RUN_Z)],
        "gas": [(5.85, 38.9, GAS_Z), (5.85, 12.3, GAS_Z), (7.1, 12.3, GAS_Z), (7.1, 10.5, GAS_Z)]}


def dike(part, x0, x1, y0, y1, h, steps):
    """A bacia de contenção: as muretas com o coroamento, o fundo pintado e o passadiço por cima, em `steps` (x, y, eixo)."""
    t = 0.12
    for a, b, c, d in ((x0 - t, x1 + t, y0 - t, y0 + t), (x0 - t, x1 + t, y1 - t, y1 + t), (x0 - t, x0 + t, y0 + t, y1 - t), (x1 - t, x1 + t, y0 + t, y1 - t)):
        span(part, a, b, c, d, D, D + h, "Concrete")
        span(part, a - 0.04, b + 0.04, c - 0.04, d + 0.04, D + h - 0.005, D + h + 0.07, "Concrete")
    part.quad([(x0 + t, y0 + t, D + 0.006), (x1 - t, y0 + t, D + 0.006), (x1 - t, y1 - t, D + 0.006), (x0 + t, y1 - t, D + 0.006)], "Livery2", normal=(0, 0, 1))
    zt = D + h + 0.22
    for x, y in steps:                          # atravessa a mureta de X constante: três degraus de cada lado
        def bridge():
            grate(part, -0.40, 0.40, -0.45, 0.45, zt)
            for s in (-1, 1):
                for k in range(3):
                    u, zz = s * (0.54 + 0.27 * k), zt - (zt - D) * (k + 1) / 4
                    span(part, u - 0.14, u + 0.14, -0.45, 0.45, zz - 0.04, zz, "Metal")
                for q in (-0.47, 0.47):
                    part.beam((s * 0.40, q, zt - 0.06), (s * 1.25, q, D + 0.06), 0.04, "Metal", height=0.18)
                    part.box((s * 1.24, q, D + 0.04), (0.16, 0.07, 0.08), "Metal")
                    part.tube((s * 0.40, q, zt + 0.95), (s * 1.22, q, D + 1.0), 0.021, "Accent", 12, caps=True)
                    part.tube((s * 1.20, q, D + 0.05), (s * 1.20, q, D + 1.03), 0.021, "Accent", 12, caps=True)
                    part.tube((s * 0.40, q, zt - 0.10), (s * 0.40, q, zt + 0.96), 0.021, "Accent", 12, caps=True)
            for q in (-0.47, 0.47):
                part.tube((-0.40, q, zt + 0.95), (0.40, q, zt + 0.95), 0.021, "Accent", 12, caps=True)
        put(part, x, y, 0.0, 0, bridge)


LOX_TANKS = [(-7.4, 25.4), (0.4, 25.4), (-7.4, 33.6), (0.4, 33.6)]
LEG = 2.2                           # a altura do fundo dos tanques em pé


def lox_tank(part, x, y, stair, r=2.2, h=12.0):
    z0 = D + LEG
    FB.tank(part, r, h, "Body", 72, offset=(x, y), z0=z0, welds=True)
    solid_lathe(part, [(r + 0.012, z0 + h * 0.765), (r + 0.012, z0 + h * 0.885)], "Livery", 72, (x, y))
    for k in range(4):                          # as pernas: entram no casco por uma chapa, com os pés chumbados
        a = math.pi / 2 * k + math.pi / 4
        c, s = math.cos(a), math.sin(a)
        px, py = x + (r + 0.10) * c, y + (r + 0.10) * s
        R.rounded(part, px, py, 0.40, 0.40, 0.05, D, D + 0.25, "Concrete", bevel=0.03)
        S.footing(part, px, py, 0.52, D + 0.25, 0.03)
        part.tube((px, py, D + 0.27), (px, py, z0 + 3.1), 0.15, "Metal", 22, caps=True)
        part.lathe([(r - 0.004, z0 + 1.15), (r + 0.022, z0 + 1.15), (r + 0.022, z0 + 3.25), (r - 0.004, z0 + 3.25)], "Body", 160, theta0=a - 0.16, theta1=a + 0.16, offset=(x, y), smooth=False)
        b = a + math.pi / 2
        qx, qy = x + (r + 0.10) * math.cos(b), y + (r + 0.10) * math.sin(b)
        part.tube((px, py, D + 1.75), (qx, qy, D + 1.75), 0.055, "Metal", 14, caps=True)
    zt = z0 + h
    solid_lathe(part, [(0.62, zt - 0.14), (0.62, zt + 0.06), (0.0, zt + 0.06)], "Metal", 32, (x, y))
    for k in range(3):
        G.valve(part, x + 0.36 * math.cos(2.1 * k), y + 0.36 * math.sin(2.1 * k), zt + 0.05, 0.7, 0.055)
    if stair:                                   # num dos tanques de cada fila, a escada e a passarela que liga os dois
        A.ladder(part, x - r - 0.20, y, D, zt + 0.10, (-1, 0))
        for k in range(round((h - 2.5) / 2.3) + 1):
            z = z0 + 1.0 + k * 2.3
            for q in (-0.22, 0.22):
                part.beam((x - r - 0.20, y + q, z), (x - math.sqrt(r * r - q * q) + 0.03, y + q, z), 0.03, "Metal")


def drum_tank(part, x0, x1, y, zc, r):
    """O tanque de querosene, deitado em três berços, com as cintas, a boca de visita, o respiro e a saída por baixo."""
    part.transformed(FB.along_x(x0, y, zc), lambda: FB.tank(part, r, x1 - x0, "Livery2", 72))
    for t in (0.17, 0.5, 0.83):
        x = x0 + (x1 - x0) * t
        saddle(part, x, y, zc, r, 0.55)
        part.transformed(FB.along_x(x - 0.06, y, zc), lambda: solid_lathe(part, [(r - 0.002, 0.0), (r + 0.014, 0.0), (r + 0.014, 0.12), (r - 0.002, 0.12)], "Metal", 72))
    xm = (x0 + x1) / 2
    part.transformed(FB.along_x(xm + 1.80, y, zc), lambda: part.lathe([(r + 0.012, 0.0), (r + 0.012, 1.4)], "Livery", 96))
    hazard(part, xm - 1.6, y, zc, r)
    zt = zc + r
    solid_lathe(part, [(0.36, zt - 0.08), (0.36, zt + 0.20), (0.43, zt + 0.20), (0.43, zt + 0.27), (0.0, zt + 0.28)], "Metal", 32, (xm + 3.0, y))
    for k in range(14):
        a = TAU * k / 14
        part.tube((xm + 3.0 + 0.40 * math.cos(a), y + 0.40 * math.sin(a), zt + 0.26), (xm + 3.0 + 0.40 * math.cos(a), y + 0.40 * math.sin(a), zt + 0.30), 0.018, "Dark", 6, caps=True, smooth=False)
    xv = xm - 3.2
    part.sweep([(xv, y, zt - 0.05), (xv, y, zt + 1.05), (xv, y + 0.06, zt + 1.20), (xv, y + 0.20, zt + 1.26), (xv, y + 0.34, zt + 1.20), (xv, y + 0.38, zt + 1.08)], [0.06] * 6, "Metal", sides=14, cap=True)
    part.tube((xv, y + 0.38, zt + 1.11), (xv, y + 0.38, zt + 1.03), 0.072, "Dark", 18, caps=True)


def hazard(part, x, y, zc, r):
    """Os sinais de risco dos dois lados de um tanque deitado em `y`."""
    for s in (-1, 1):
        N.hazard(part, x, zc, r, s, y)


def tank_farm(part):
    dike(part, TX0 + 0.6, 4.9, TY0 + 0.6, TY1 - 0.6, 0.85, [(TX0 + 0.6, 29.5)])
    dike(part, 6.9, TX1 - 0.6, TY0 + 0.6, 34.0, 0.85, [(TX1 - 0.6, 26.9)])
    # oxigênio: a saída do fundo de cada tanque, com o registro, até o tronco entre as duas filas
    r1, r2 = 0.10, 0.14
    for k, (x, y) in enumerate(LOX_TANKS):
        lox_tank(part, x, y, k in (0, 2))
        s = 1 if y < 29.5 else -1
        zb = D + LEG
        solid_lathe(part, [(0.30, zb + 0.07), (0.30, zb - 0.06), (r1, zb - 0.06)][::-1], "Metal", 28, (x, y))
        pipe(part, [(x, y, zb), (x, y, RUN_Z), (x, 29.5, RUN_Z)], r1, "Body", flanges=False, bend=2.0)
        G.joint(part, Vector((x, y, zb - 0.22)), UP, r1)
        G.line_valve(part, Vector((x, y + s * 2.75, RUN_Z)), (0, s, 0), r1)
        G.joint(part, Vector((x, 29.5 - s * (r2 + 0.10), RUN_Z)), Vector((0, 1, 0)), r1)
    zt = D + LEG + 12.0
    for y in (25.4, 33.6):                      # a passarela entre os topos
        a, b, z = LOX_TANKS[0][0], LOX_TANKS[1][0], zt + 0.10
        for q in (-0.85, 0.85):
            part.beam((a - 2.22, y + q, z - 0.10), (b + 1.4, y + q, z - 0.10), 0.08, "Metal", height=0.18)
            rail(part, (a - 2.22, y + q, z), (b + 1.4, y + q, z))
        rail(part, (b + 1.4, y - 0.85, z), (b + 1.4, y + 0.85, z))
        for q0, q1 in ((-0.85, -0.68), (0.68, 0.85)):
            grate(part, a - 0.75, a + 0.75, y + q0, y + q1, z)
            grate(part, b - 0.75, b + 0.75, y + q0, y + q1, z)
        for c, d in ((a - 2.22, a - 0.75), (a + 0.75, b - 0.75), (b + 0.75, b + 1.4)):
            grate(part, c, d, y - 0.85, y + 0.85, z)
        for x in (a, b):
            for u in (-1.2, 1.2):
                for q in (-0.85, 0.85):
                    rr = math.hypot(u, q)
                    zs = zt - 0.55 * 2.2 * (1 - math.sqrt(1 - (rr / 2.2) ** 2))
                    part.tube((x + u, y + q, zs - 0.05), (x + u, y + q, z - 0.02), 0.05, "Metal", 14, caps=True)
        part.beam((a - 2.22, y - 0.85, z - 0.10), (a - 2.22, y + 0.85, z - 0.10), 0.08, "Metal", height=0.18)
        for q in (-1, 1):                       # a guarda fecha até os montantes da escada, que passam 1 m do piso
            for h in (0.55, 1.08):
                part.tube((a - 2.22, y + q * 0.85, z + h), (a - 2.40, y + q * 0.22, z + min(h, 0.98)), 0.020, "Accent", 10, caps=True)
    pipe(part, [(LOX_TANKS[0][0] - 0.55, 29.5, RUN_Z), (3.0, 29.5, RUN_Z)], r2, "Body", flanges=False)
    part.tube((LOX_TANKS[0][0] - 0.62, 29.5, RUN_Z), (LOX_TANKS[0][0] - 0.53, 29.5, RUN_Z), r2 + 0.05, "Metal", 26, caps=True, smooth=False)
    G.line_valve(part, Vector((2.35, 29.5, RUN_Z)), (1, 0, 0), r2)
    for x in (-5.4, -1.6, 1.4):
        trestle(part, x, 29.5, "x", [(0.0, r2, RUN_Z)])
    vaporizer(part, -9.6, 38.6)
    # querosene
    zc, rk = D + 4.2, 2.0
    for y in (24.2, 29.8):
        drum_tank(part, 7.9, 22.4, y, zc, rk)
        zb = zc - rk
        solid_lathe(part, [(0.28, zb + 0.04), (0.28, zb - 0.07), (r1, zb - 0.07)][::-1], "Metal", 28, (9.6, y))
        G.joint(part, Vector((9.6, y, zb - 0.22)), UP, r1)
    drum_walk(part, 24.2, 29.8, zc, rk)
    pipe(part, [(9.6, 24.2, zc - rk + 0.02), (9.6, 24.2, RUN_Z)], r1, "Accent", flanges=False)
    pipe(part, [(9.6, 29.8, zc - rk + 0.02), (9.6, 29.8, RUN_Z)], r1, "Accent", flanges=False)
    part.tube((9.6, 29.8 - 0.20, RUN_Z), (9.6, 29.8 + 0.20, RUN_Z), 0.145, "Metal", 28, caps=True)          # o tê, de onde sai também a linha do banco
    part.tube((9.6, 29.8, RUN_Z), (9.6, 29.8, RUN_Z + 0.22), 0.135, "Metal", 28, caps=True)
    G.line_valve(part, Vector((9.6, 22.4, RUN_Z)), (0, 1, 0), ENGATE["fuel"][1])
    for y in (21.4 - 0.3, 26.9):
        trestle(part, 9.6, y, "y", [(0.0, ENGATE["fuel"][1], RUN_Z)])
    gas_bank(part)
    # os cavaletes das linhas até a torre
    for y in (24.6, 17.6):
        trestle(part, 3.6, y, "y", [(0.0, ENGATE["lox"][1], RUN_Z)])
    for y in (36.0, 31.4, 26.8, 22.2, 17.6):
        trestle(part, 5.85, y, "y", [(0.0, ENGATE["gas"][1], GAS_Z)])
    trestle(part, 9.6, 16.8, "y", [(0.0, ENGATE["fuel"][1], RUN_Z)])
    trestle(part, 5.0, 12.6, "y", [(0.0, ENGATE["lox"][1], RUN_Z)])
    trestle(part, 6.2, 12.0, "y", [(0.0, ENGATE["fuel"][1], RUN_Z)])
    G.joint(part, Vector((3.6, 20.0, RUN_Z)), Vector((0, 1, 0)), ENGATE["lox"][1])


def drum_walk(part, ya, yb, zc, r, t0=7.9, t1=22.4):
    """A passarela entre os dois tanques deitados, com a escada numa ponta e um braço até a tampa de cada um."""
    x0, x1, ym, z, w = t0 + 3.7, t1 - 0.8, (ya + yb) / 2, zc + r - 0.30, 0.55
    xm = (t0 + t1) / 2 + 3.0                 # as bocas de visita (drum_tank)
    grate(part, x0, x1, ym - w, ym + w, z)
    for s in (-1, 1):
        ibeam(part, (x0, ym + s * (w - 0.06), z - 0.16), (x1, ym + s * (w - 0.06), z - 0.16), 0.20, 0.10, "Metal", t=0.012)
        for x in (x0 + 0.3, (x0 + x1) / 2 - 0.6, x1 - 0.3):
            S.footing(part, x, ym + s * (w - 0.06), 0.24)
            part.box((x, ym + s * (w - 0.06), (D + z - 0.25) / 2), (0.10, 0.10, z - 0.25 - D), "Metal")
        for x in (x0 + 0.3, x1 - 0.3):
            part.beam((x, ym - s * (w - 0.08), D + 0.6), (x, ym + s * (w - 0.08), z - 0.5), 0.05, "Metal")
        yt = yb if s > 0 else ya
        ye = yt - s * math.sqrt(r * r - (z - 0.10 - zc) ** 2)            # onde o braço encosta no casco
        grate(part, xm - 0.62, xm + 0.62, *sorted((ym + s * w, ye + s * 0.02)), z)
        for u in (-0.58, 0.58):
            part.beam((xm + u, ym + s * (w - 0.1), z - 0.10), (xm + u, ye + s * 0.05, z - 0.10), 0.05, "Metal", height=0.10)
        o = 0.03
        line = [(x0 + o, ym, z), (x0 + o, ym + s * (w - o), z), (xm - 0.59, ym + s * (w - o), z), (xm - 0.59, ye, z)]
        ST.handrail(part, line)
        ST.handrail(part, [(xm + 0.59, ye, z), (xm + 0.59, ym + s * (w - o), z), (x1 - o, ym + s * (w - o), z), (x1 + 0.14, ym + s * 0.22, z)])
    A.ladder(part, x1 + 0.16, ym, D, z, (1, 0), cage=False)
    for zz in (1.4, 3.4, 5.2):
        for q in (-0.22, 0.22):
            part.beam((x1 + 0.16, ym + q, D + zz), (x1 - 0.30, ym + q * 2.2, D + zz), 0.03, "Metal")


def vaporizer(part, x, y):
    """Aquece um pouco do oxigênio e o devolve como gás, para manter a pressão: oito aletados em pé, ligados por cima e por baixo."""
    R.rounded(part, x + 0.0, y + 0.9, 1.5, 2.1, 0.06, D, D + 0.18, "Concrete", bevel=0.03)
    z0, z1 = D + 0.55, D + 3.75
    pts = [(x - 0.75 + 1.5 * (k % 2), y - 0.55 + 0.95 * (k // 2)) for k in range(8)]
    for u, v in pts:
        part.tube((u, v, z0 - 0.12), (u, v, z1 + 0.12), 0.030, "Metal", 14, caps=True)
        for k in range(8):
            a = TAU * k / 8
            part.box((u + 0.16 * math.cos(a), v + 0.16 * math.sin(a), (z0 + z1) / 2), (0.28, 0.008, z1 - z0), "Metal", rotation_z=a)
        part.box((u, v, (D + 0.18 + z0) / 2), (0.05, 0.05, z0 - D - 0.16), "Metal")
    for s in (0, 1):
        u = x - 0.75 + 1.5 * s
        for z in (z0 - 0.10, z1 + 0.10):
            part.tube((u, y - 0.60, z), (u, y + 2.35, z), 0.045, "Metal", 16, caps=True)
    part.tube((x - 0.75, y + 2.30, z1 + 0.10), (x + 0.75, y + 2.30, z1 + 0.10), 0.045, "Metal", 16, caps=True)
    # a entrada, do tanque mais perto, e a volta do gás ao topo dele
    tx, ty = LOX_TANKS[2]
    pipe(part, [(x + 0.75, y - 0.56, z0 - 0.10), (x + 0.75, y - 1.55, z0 - 0.10), (x + 0.75, y - 1.55, D + 4.4), (x + 0.75, ty + math.sqrt(2.2 ** 2 - (x + 0.75 - tx) ** 2) - 0.06, D + 4.4)], 0.045, "Metal", flanges=False)
    G.line_valve(part, Vector((x + 0.75, y - 1.55, D + 1.5)), (0, 0, 1), 0.045, up=(0, 1, 0))
    pipe(part, [(x - 0.75, y - 0.56, z1 + 0.10), (x - 0.75, y - 1.35, z1 + 0.10), (tx - 1.2, y - 1.35, z1 + 0.10), (tx - 1.2, y - 1.35, D + 11.2), (tx - 1.2, ty + math.sqrt(2.2 ** 2 - 1.2 ** 2) - 0.06, D + 11.2)], 0.045, "Metal", flanges=False)


def gas_bank(part):
    """Os seis cilindros de gás em alta pressão, em pé num quadro, com o coletor e o painel de onde sai a linha."""
    x0, y, r, h = 11.6, 38.9, 0.45, 6.5
    pitch = 1.55
    x1 = x0 + 5 * pitch
    R.rounded(part, (x0 + x1) / 2 - 0.4, y, (x1 - x0) / 2 + 1.5, 1.1, 0.08, D, D + 0.30, "Concrete", bevel=0.04)
    zb, zm = D + 0.55, D + 0.55 + h + 0.42
    for k in range(6):
        x = x0 + pitch * k
        FB.tank(part, r, h, "Metal" if k % 2 else "GlossWhite", 40, offset=(x, y), z0=zb, welds=False)
        solid_lathe(part, [(r * 0.72, D + 0.30), (r * 0.72, zb + 0.16)], "Metal", 32, (x, y))
        solid_lathe(part, [(r * 0.98, D + 0.30), (r * 0.98, D + 0.33), (r * 0.70, D + 0.33)], "Metal", 32, (x, y))
        part.tube((x, y, zb + h - 0.04), (x, y, zm), 0.035, "Nozzle", 14, caps=True)
        solid_lathe(part, [(0.09, zb + h - 0.05), (0.09, zb + h + 0.06), (0.03, zb + h + 0.08)], "Metal", 20, (x, y))
        G.line_valve(part, Vector((x, y, zb + h + 0.22)), (0, 0, 1), 0.032, up=(0, -1, 0))
        for z in (zb + 1.6, zb + 4.9):
            solid_lathe(part, [(r - 0.003, z), (r + 0.012, z), (r + 0.012, z + 0.08), (r - 0.003, z + 0.08)], "Dark", 40, (x, y))
    for s in (-1, 1):                           # o quadro
        for x in (x0 - pitch / 2, x0 + 2.5 * pitch, x1 + pitch / 2):
            S.footing(part, x, y + s * 0.62, 0.24, D + 0.30)
            part.box((x, y + s * 0.62, (D + 0.30 + zb + 5.3) / 2), (0.10, 0.10, zb + 5.3 - D - 0.30), "Accent")
        for z in (zb + 1.64, zb + 4.94):
            part.box(((x0 + x1) / 2, y + s * 0.51, z), (x1 - x0 + pitch, 0.10, 0.12), "Accent")
    for x in (x0 - pitch / 2, x1 + pitch / 2):
        for z in (zb + 1.64, zb + 4.94):
            part.box((x, y, z), (0.10, 1.24, 0.10), "Accent")
    xe = x0 - 1.55
    pipe(part, [(x1 + 0.35, y, zm), (xe, y, zm), (xe, y, GAS_Z), (5.85, y, GAS_Z)], 0.05, "Nozzle", flanges=False)
    part.tube((x1 + 0.33, y, zm), (x1 + 0.39, y, zm), 0.075, "Metal", 20, caps=True)
    G.line_valve(part, Vector((xe, y, D + 3.3)), (0, 0, 1), 0.05, up=(0, -1, 0))
    for x in (8.4,):
        trestle(part, x, y, "x", [(0.0, 0.05, GAS_Z)])
    part.beam((x0 - pitch / 2, y, zb + 4.94), (xe, y, zb + 4.94), 0.06, "Metal")
    part.tube((xe, y, zb + 4.90), (xe, y, zb + 4.98), 0.064, "Dark", 18, caps=True)


CELL_Y = YB - S.INLET_Y


def cell_lines(part):
    """As duas linhas do banco: saem dos mesmos tanques, passam por cima das muretas, uma sob a outra no cruzamento, e entram pela parede da célula."""
    r, zi = 0.055, S.INLET_Z
    lx, kx = S.INLET_X["lox"], S.INLET_X["fuel"]
    lox = [(-3.5, 29.5 + 0.10, RUN_Z), (-3.5, 47.2, RUN_Z), (lx, 47.2, RUN_Z), (lx, 49.2, RUN_Z), (lx, 50.0, zi), (lx, CELL_Y, zi)]
    fuel = [(9.6, 29.8, RUN_Z), (9.6, 45.3, RUN_Z), (9.6, 45.3, D + 0.50), (kx, 45.3, D + 0.50), (kx, 45.3, zi), (kx, CELL_Y, zi)]
    for pts, slot, x in ((lox, "Body", lx), (fuel, "Accent", kx)):
        pipe(part, pts, r, slot, flanges=False, bend=2.4)
        G.joint(part, Vector((x, CELL_Y - 0.045, zi)), Vector((0, 1, 0)), r)
        sleeve(part, (x, YB - 7.2, zi), (0, -1, 0), r)
        sleeve(part, (x, YB - 6.0, zi), (0, 1, 0), r)
        S.stand(part, x, 55.2, zi, r)
        G.line_valve(part, Vector((x, 51.6, zi)), (0, 1, 0), r)
        S.stand(part, x, 50.9, zi, r)
    G.joint(part, Vector((-3.5, 29.5 + 0.24, RUN_Z)), Vector((0, 1, 0)), r)
    G.joint(part, Vector((9.6, 29.8 + 0.24, RUN_Z)), Vector((0, 1, 0)), r)
    for y in (32.0, 36.6, 40.8, 45.4):
        S.stand(part, -3.5, y, RUN_Z, r)
    for y in (32.6, 36.4, 41.4, 44.6):
        S.stand(part, 9.6, y, RUN_Z, r)
    for x in (7.0, 3.6, 0.8):
        put(part, x, 45.3, 0, 90, lambda: S.stand(part, 0, 0, D + 0.50, r))


# --- Casamata -------------------------------------------------------------------------------------------------------------------------------------------

def bunker(part):
    """A casamata: concreto com taludes, o visor blindado virado para a torre, os periscópios, o ar filtrado e a porta grossa, no fim de um corredor."""
    import container_props as CT  # noqa: PLC0415
    x0, x1, y0, y1 = P.solid("Casamata")
    top, zr = D + 4.6, D + 7.0
    ix0, ix1, iy0, iy1 = x0 + 4.0, x1 - 3.0, y0 + 4.0, y1 - 4.0
    ym = (y0 + y1) / 2
    base, crown = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], [(ix0, iy0), (ix1, iy0), (ix1, iy1), (ix0, iy1)]
    for k, n in enumerate(((0, -1, 1), (1, 0, 1), (0, 1, 1), (-1, 0, 1))):
        a, b, c, d = base[k], base[(k + 1) % 4], crown[(k + 1) % 4], crown[k]
        q = [Vector((*a, D)), Vector((*b, D)), Vector((*c, top)), Vector((*d, top))]
        if k == 1:                              # o lado da porta: o talude se abre para o corredor
            for lo, hi in ((0.0, (ym - 2.0 - y0) / (y1 - y0)), ((ym + 2.0 - y0) / (y1 - y0), 1.0)):
                part.quad([q[0].lerp(q[1], lo), q[0].lerp(q[1], hi), Vector((q[2].x, q[0].y + (q[1].y - q[0].y) * hi, top)) if 0 < hi < 1 else q[2], Vector((q[2].x, q[0].y + (q[1].y - q[0].y) * lo, top)) if 0 < lo < 1 else q[3]], "Concrete", normal=n)
        else:
            part.quad(q, "Concrete", normal=n)
        nn = (q[1] - q[0]).cross(q[3] - q[0]).normalized()
        nn = nn if nn.z > 0 else -nn
        for t in (0.25, 0.5, 0.75):             # as juntas do concreto, deitadas e ao longo da rampa
            a_, b_ = q[0].lerp(q[3], t), q[1].lerp(q[2], t)
            if k == 1:
                cut = (ym - 2.0 - y0) / (y1 - y0)
                part.beam(a_, q[0].lerp(q[1], cut) * (1 - t) + Vector((q[2].x, ym - 2.0, top)) * t, 0.03, "Dark", height=0.012, up=nn)
                part.beam(q[0].lerp(q[1], 1 - cut) * (1 - t) + Vector((q[2].x, ym + 2.0, top)) * t, b_, 0.03, "Dark", height=0.012, up=nn)
            else:
                part.beam(a_, b_, 0.03, "Dark", height=0.012, up=nn)
        m = 5
        for j in range(1, m):
            if k != 1:
                part.beam(q[0].lerp(q[1], j / m), q[3].lerp(q[2], j / m), 0.03, "Dark", height=0.012, up=nn)
    part.quad([(*c, top) for c in crown], "Concrete", normal=(0, 0, 1))
    span(part, x0 - 0.35, x0, y0 - 0.1, y1 + 0.1, D, D + 0.12, "Concrete")
    # a sala: a caixa de cima, com a fresta recuada entre dois beirais de concreto
    span(part, ix0 - 0.2, ix1, iy0, iy1, top - 0.2, top + 0.75, "Concrete")
    span(part, ix0 + 0.75, ix1, iy0, iy1, top + 0.70, top + 1.80, "Concrete")
    span(part, ix0 - 0.2, ix1, iy0, iy1, top + 1.75, zr, "Concrete")
    for s, y in ((-1, iy0), (1, iy1)):
        a, b = sorted((y, y - s * 0.6))
        span(part, ix0 - 0.2, ix0 + 0.8, a, b, top + 0.70, top + 1.80, "Concrete")
        form_lines(part, "y", y, s, ix0, ix1, top, zr, 2, 5)
    n = 7
    f = lambda u, out, z: (ix0 + 0.75 - out, u, z)  # noqa: E731
    w = (iy1 - iy0 - 1.2) / n
    for k in range(n):                          # sete vidros grossos, cada um no seu caixilho de aço
        a = iy0 + 0.6 + w * k
        for c, d, e, g in ((a, a + 0.09, 0.75, 1.75), (a + w - 0.09, a + w, 0.75, 1.75), (a + 0.09, a + w - 0.09, 0.75, 0.86), (a + 0.09, a + w - 0.09, 1.64, 1.75)):
            CT.box(part, f, c, d, -0.02, 0.16, top + e, top + g, "Metal")
        CT.box(part, f, a + 0.08, a + w - 0.08, -0.02, 0.06, top + 0.85, top + 1.65, "Glass")
        bolts(part, [f(a + 0.045, 0.16, top + z) for z in (0.95, 1.25, 1.55)], (-1, 0, 0), 0.016)
    span(part, ix0 - 0.24, ix0 - 0.2, iy0, iy1, top + 1.80, zr - 0.15, "Livery")
    # a laje: a pingadeira, a camada de cascalho e o que fica em cima
    span(part, ix0 - 0.9, ix1 + 0.4, iy0 - 0.4, iy1 + 0.4, zr, zr + 0.45, "Concrete")
    for a, b, c, d in ((ix0 - 0.9, ix1 + 0.4, iy0 - 0.4, iy0 - 0.2), (ix0 - 0.9, ix1 + 0.4, iy1 + 0.2, iy1 + 0.4), (ix0 - 0.9, ix0 - 0.7, iy0 - 0.2, iy1 + 0.2), (ix1 + 0.2, ix1 + 0.4, iy0 - 0.2, iy1 + 0.2)):
        span(part, a, b, c, d, zr + 0.44, zr + 0.62, "Livery2")
    zt = zr + 0.45
    for y in (iy0 + 2.6, iy1 - 2.6):
        periscope(part, ix0 + 1.2, y, zt)
    for k, y in enumerate((ym - 1.6, ym + 1.6)):  # as unidades de ar, sobre calços
        for q in (-0.7, 0.7):
            span(part, ix1 - 3.4 + q - 0.07, ix1 - 3.4 + q + 0.07, y - 0.75, y + 0.75, zt, zt + 0.18, "Metal")
        R.rounded(part, ix1 - 3.4, y, 1.05, 0.72, 0.05, zt + 0.17, zt + 1.35, "Body", bevel=0.03)
        for j in range(9):
            span(part, ix1 - 4.46, ix1 - 4.44, y - 0.60, y + 0.60, zt + 0.32 + j * 0.105, zt + 0.37 + j * 0.105, "Dark")
        solid_lathe(part, [(0.46, zt + 1.34), (0.46, zt + 1.46), (0.42, zt + 1.46), (0.42, zt + 1.38), (0.0, zt + 1.38)], "Dark", 36, (ix1 - 3.4, y))
        for j in range(4):
            part.box((ix1 - 3.4, y, zt + 1.46), (0.90, 0.02, 0.012), "Metal", rotation_z=math.pi / 4 * j)
    mast = (ix1 - 0.9, iy0 + 1.0)
    part.box((*mast, zt + 0.03), (0.5, 0.5, 0.06), "Metal")
    part.tube((*mast, zt + 0.04), (*mast, zt + 4.6), 0.045, "Metal", 14, caps=True)
    for z in (3.4, 4.3):
        part.tube((mast[0], mast[1] - 0.6, zt + z), (mast[0], mast[1] + 0.6, zt + z), 0.016, "Metal", 10, caps=True)
        for s in (-1, 1):
            part.tube((mast[0], mast[1] + s * 0.56, zt + z - 0.08), (mast[0], mast[1] + s * 0.56, zt + z + 0.62), 0.014, "GlossWhite", 10, caps=True)
    # o corredor: dois muros de arrimo, a cobertura e a porta blindada no fundo
    for s in (-1, 1):
        span(part, x1 - 5.0, x1 + 0.4, ym + s * 1.5, ym + s * 2.02, D, top + 0.15, "Concrete")
        form_lines(part, "y", ym + s * 1.5, -s, x1 - 4.4, x1 + 0.4, D, top, 3, 2)
    span(part, x1 - 5.0, x1 - 0.6, ym - 2.02, ym + 2.02, top - 0.45, top + 0.16, "Concrete")
    span(part, x1 - 4.6, x1 - 4.0, ym - 1.52, ym + 1.52, D, top - 0.4, "Concrete")
    g = lambda u, out, z: (x1 - 4.0 + out, u, z)  # noqa: E731
    CT.box(part, g, ym - 1.15, ym + 1.15, -0.02, 0.10, D + 0.02, D + 2.75, "Metal")
    CT.box(part, g, ym - 1.0, ym + 1.0, 0.09, 0.26, D + 0.05, D + 2.60, "Livery")
    for z in (0.55, 1.35, 2.15):                # as dobradiças pesadas e as travas
        CT.box(part, g, ym - 1.16, ym - 0.55, 0.25, 0.30, D + z - 0.07, D + z + 0.07, "Metal")
        CT.rod(part, g, (ym - 1.10, 0.20, D + z - 0.16), (ym - 1.10, 0.20, D + z + 0.16), 0.055, "Metal", 18)
        CT.box(part, g, ym + 0.80, ym + 1.12, 0.12, 0.31, D + z - 0.05, D + z + 0.05, "Metal")
    m = Matrix.Translation((x1 - 4.0 + 0.26, ym + 0.35, D + 1.35)) @ Matrix.Rotation(math.radians(90), 4, "Y")
    part.transformed(m, lambda: (solid_lathe(part, [(0.05, -0.02), (0.05, 0.14), (0.0, 0.14)], "Metal", 20), part.lathe([(0.24 + 0.022 * math.cos(TAU * k / 10), 0.12 + 0.022 * math.sin(TAU * k / 10)) for k in range(11)], "Accent", 36),
                                 [part.box((0, 0, 0.12), (0.47, 0.03, 0.025), "Accent", rotation_z=math.pi / 3 * k) for k in range(3)]))
    CT.box(part, g, ym - 0.35, ym + 0.35, -0.02, 0.12, D + 3.05, D + 3.17, "Dark")
    CT.box(part, g, ym - 0.32, ym + 0.32, 0.02, 0.11, D + 3.04, D + 3.055, "LightPanel")
    for s in (-1, 1):                           # a guarda no alto dos muros
        rail(part, (x1 - 2.95, ym + s * 1.76, top + 0.15), (x1 + 0.3, ym + s * 1.76, top + 0.15))
    rail(part, (x1 - 0.7, ym - 1.7, top + 0.16), (x1 - 0.7, ym + 1.7, top + 0.16))


def periscope(part, x, y, z):
    """Um periscópio blindado: o tubo, a cabeça com a janela e a câmera ao lado."""
    solid_lathe(part, [(0.34, z), (0.34, z + 0.08), (0.17, z + 0.10), (0.17, z + 1.45), (0.24, z + 1.47), (0.24, z + 1.55), (0.0, z + 1.55)], "Metal", 32, (x, y))
    for k in range(8):
        a = TAU * k / 8
        part.tube((x + 0.28 * math.cos(a), y + 0.28 * math.sin(a), z + 0.07), (x + 0.28 * math.cos(a), y + 0.28 * math.sin(a), z + 0.12), 0.018, "Dark", 6, caps=True, smooth=False)
    R.rounded(part, x - 0.06, y, 0.34, 0.27, 0.05, z + 1.54, z + 2.06, "Livery2", bevel=0.04)
    span(part, x - 0.415, x - 0.39, y - 0.19, y + 0.19, z + 1.64, z + 1.94, "Dark")
    span(part, x - 0.42, x - 0.41, y - 0.165, y + 0.165, z + 1.665, z + 1.915, "Glass")
    span(part, x - 0.58, x - 0.38, y - 0.24, y + 0.24, z + 1.96, z + 1.99, "Dark")


# --- Pátio --------------------------------------------------------------------------------------------------------------------------------------------------

def lightning_pole(part, x, y, top, out, r0=0.52, r1=0.18, n=5):
    """Para-raios de aço em trechos flangeados, com a escada, a plataforma, as luzes de obstáculo e a haste. `out`: o lado da escada."""
    R.rounded(part, x, y, r0 + 0.73, r0 + 0.73, 0.10, D, D + 0.7, "Concrete", bevel=0.08)
    tip = top - 6.0
    rad = lambda z: r0 - (r0 - r1) * (z - D - 0.7) / (tip - D - 0.7)  # noqa: E731
    solid_lathe(part, [(r0 + 0.28, D + 0.7), (r0 + 0.28, D + 0.77), (r0, D + 0.77)], "Metal", 40, (x, y))
    for k in range(16):
        a = TAU * k / 16
        part.tube((x + (r0 + 0.16) * math.cos(a), y + (r0 + 0.16) * math.sin(a), D + 0.76), (x + (r0 + 0.16) * math.cos(a), y + (r0 + 0.16) * math.sin(a), D + 0.90), 0.030, "Dark", 6, caps=True, smooth=False)
        if k % 2:
            put(part, x, y, 0, math.degrees(a), lambda: S.plate(part, [(r0 - 0.02, 0, D + 0.76), (r0 + 0.25, 0, D + 0.76), (r0 - 0.02, 0, D + 1.25)], 0.025, "Metal"))
    for k in range(n):
        za, zb = D + 0.75 + (tip - D - 0.75) * k / n, D + 0.75 + (tip - D - 0.75) * (k + 1) / n
        part.lathe([(rad(za), za), (rad(zb), zb)], "Accent" if k == n - 1 or k == n - 3 else "Body", 40, offset=(x, y))
        if k:
            solid_lathe(part, [(rad(za), za - 0.05), (rad(za) + 0.11, za - 0.05), (rad(za) + 0.11, za + 0.05), (rad(za), za + 0.05)], "Metal", 36, (x, y))
            for j in range(12):
                a = TAU * j / 12
                c, s = (rad(za) + 0.06) * math.cos(a), (rad(za) + 0.06) * math.sin(a)
                part.tube((x + c, y + s, za - 0.08), (x + c, y + s, za + 0.08), 0.016, "Dark", 6, caps=True, smooth=False)
    solid_lathe(part, [(rad(tip) - 0.02, tip - 0.03), (rad(tip) + 0.05, tip - 0.03), (rad(tip) + 0.05, tip + 0.05), (0.09, tip + 0.12), (0.09, tip + 0.22), (0.02, tip + 0.22)], "Metal", 32, (x, y))
    part.tube((x, y, tip + 0.02), (x, y, top - 0.35), 0.045, "Metal", 14, caps=True)
    part.lathe([(0.045, top - 0.40), (0.0, top)], "Nozzle", 14, offset=(x, y))
    o = Vector((*out, 0)).normalized()
    side = Vector((-o.y, o.x, 0))
    zl = D + 14.0
    xl = Vector((x, y, 0)) + o * (r0 + 0.26)
    A.ladder(part, xl.x, xl.y, D + 0.7, zl, (o.x, o.y))
    for k in range(6):
        z = D + 1.6 + 2.3 * k
        for q in (-0.22, 0.22):
            c = xl + side * q + UP * z
            part.beam(c, c - o * (r0 + 0.28 - math.sqrt(max(rad(z) ** 2 - 0.05, 0.01))), 0.03, "Metal")
    a0 = math.atan2(o.y, o.x)                   # a plataforma, um anel aberto na escada
    gap = 0.42
    ring = lambda rr, k, z: Vector((x + rr * math.cos(a0 + gap + (TAU - 2 * gap) * k / 28), y + rr * math.sin(a0 + gap + (TAU - 2 * gap) * k / 28), z))  # noqa: E731
    ri, ro = rad(zl) - 0.01, r0 + 0.78
    part.lathe([(ri, zl - 0.06), (ro, zl - 0.06), (ro, zl), (ri, zl)], "Metal", 48, theta0=a0 + gap, theta1=a0 + TAU - gap, offset=(x, y), smooth=False)
    for k in range(2, 28, 4):
        part.beam(ring(rad(zl - 0.7) - 0.02, k, zl - 0.7), ring(ro - 0.08, k, zl - 0.05), 0.05, "Metal")
    for z in (0.55, 1.08):
        part.sweep([ring(ro - 0.04, k, zl + z) for k in range(29)], [0.021] * 29, "Accent", sides=8, cap=True)
    for k in range(0, 29, 4):
        part.tube(ring(ro - 0.04, k, zl - 0.02), ring(ro - 0.04, k, zl + 1.09), 0.021, "Accent", 8, caps=True)
    for q, k in ((1, 0), (-1, 28)):
        for z in (0.55, 0.98):
            part.tube(ring(ro - 0.04, k, zl + z), xl + side * q * 0.22 + UP * (zl + z), 0.018, "Accent", 8, caps=True)
    for k in range(12):                         # os grampos da descida do aterramento, que passa por fora dos flanges
        z = D + 2.2 + k * (tip - D - 3.6) / 11
        c = Vector((x, y, z))
        part.beam(c - o * (rad(z) - 0.02), c - o * (rad(z) + 0.145), 0.05, "Metal", height=0.03)
    for z in (tip - 0.6, D + 0.75 + (tip - D) * 0.5):
        for s in (-1, 1):
            c = Vector((x, y, z)) + side * s * (rad(z) + 0.24)
            part.beam(Vector((x, y, z - 0.10)) + side * s * (rad(z) - 0.03), c - UP * 0.10, 0.08, "Metal", height=0.05)
            G.lamp(part, c.x, c.y, z + 0.0, 0.17)
    part.tube((x - o.x * (rad(D + 1) + 0.122), y - o.y * (rad(D + 1) + 0.122), D + 0.69), (x - o.x * (rad(tip) + 0.122), y - o.y * (rad(tip) + 0.122), tip - 1.0), 0.018, "Nozzle", 8, caps=True)


def covered_trench(part, pts, w=0.8):
    """A canaleta dos cabos, sob tampas de concreto rentes ao piso, com uma caixa em cada canto."""
    for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
        L = math.hypot(xb - xa, yb - ya)
        d = ((xb - xa) / L, (yb - ya) / L)
        n = max(1, round(L / 1.2))
        for k in range(n):
            a, b = L * k / n + 0.012, L * (k + 1) / n - 0.012
            cx, cy = xa + d[0] * (a + b) / 2, ya + d[1] * (a + b) / 2
            sx, sy = (b - a, w) if abs(d[0]) > 0.5 else (w, b - a)
            part.box((cx, cy, D + 0.012), (sx, sy, 0.034), "Concrete", panel=(k * 0.37) % 1.0)
            for q in (-0.28, 0.28):
                part.box((cx + d[1] * q, cy + d[0] * q, D + 0.030), (0.10, 0.03, 0.006) if abs(d[0]) > 0.5 else (0.03, 0.10, 0.006), "Dark")
    for x, y in pts[1:-1]:
        R.rounded(part, x, y, 0.60, 0.60, 0.04, D - 0.02, D + 0.045, "Metal")


def yard(part, start, level=2):
    G.rails_in_deck(part, "x", 10.2, 65.0, 5.0)
    for s in (-1, 1):                           # os para-choques, no fim dos trilhos, junto da torre
        put(part, 10.35, s * 2.5, D, 0, lambda: (R.rounded(part, 0, 0, 0.32, 0.45, 0.05, 0.0, 0.75, "Concrete", bevel=0.05), part.tube((0.30, 0, 0.55), (0.62, 0, 0.55), 0.12, "Dark", 20, caps=True), part.tube((0.60, 0, 0.55), (0.66, 0, 0.55), 0.18, "Accent", 24, caps=True)))
    if level == 2:
        T.road(part, *P.roads(2)[0])
    for k in range(12):                         # a faixa do meio
        G.ground_paint(part, 30.44, 30.56, 10.0 + k * 6.0, 13.0 + k * 6.0, "Body", 0.014)
    for i, (x, y, top) in enumerate(P.masts(2)):
        if i < len(P.MASTS[1]):
            G.flood_mast(part, x, y, top - 2.3, (0.0, 30.0, 8.0), 2, 3)
        else:
            lightning_pole(part, x, y, top, (1.0, 0.0) if x > 0 else (-1.0, 0.0))
    for x, y, t in ((24.0, -30.0, (0, 0, 24.0)), (-40.0 if level == 2 else -52.0, 30.0, (-6, 6, 16.0)), (48.0, 62.0, (10, 40, 6.0))):
        G.flood_mast(part, x, y, 18.0, t, 2, 4)
    from build_support import hydrant  # noqa: PLC0415
    for x, y in ((-14.5, 15.0), (25.4, 20.0), (12.8, 55.0), (-14.5, 46.5)):
        hydrant(part, x, y)
    for x, y, a in ((-13.4, 31.6, -8), (25.4, 33.0, 188)):  # canhões de espuma, virados para os tanques
        H.monitor(part, x, y, a)
    # os cabos: da casamata ao armário da torre, e do banco à caixa da célula
    covered_trench(part, [(44.0, 19.9), (44.0, 18.2), (8.7, 18.2), (8.7, 10.6)])
    span(part, 8.2, 9.2, 9.42, 10.1, D, D + 0.12, "Concrete")
    span(part, 8.25, 9.15, 9.46, 10.0, D + 0.12, D + 2.0, "Body")
    for k in range(2):
        span(part, 8.28 + 0.43 * k, 8.69 + 0.43 * k, 9.99, 10.015, D + 0.16, D + 1.96, "GlossWhite")
        span(part, 8.64 + 0.10 * k, 8.66 + 0.10 * k, 10.01, 10.035, D + 1.0, D + 1.14, "Dark")
    for k in range(3):
        part.tube((8.45 + 0.25 * k, 9.70, D + 1.95), (8.45 + 0.25 * k, 9.70, PIER + 0.4), 0.045, "Metal", 14, caps=True)
    for z in (3.2, 5.6, 8.0, 10.4, 12.4):
        span(part, 8.32, 9.08, 9.40, 9.72, z - 0.03, z + 0.03, "Metal")
    span(part, 8.28, 9.12, 9.40 - 0.6, 9.86, PIER + 0.02, PIER + 0.55, "Body")
    s = 1                                       # do pé da caixa do banco, no piso, até a parede da célula
    span(part, start.x - 0.16, start.x + 0.16, start.y, YB + s * 6.02, D + 0.0, D + 0.07, "Metal")
    span(part, start.x - 0.16, start.x + 0.16, YB + s * 5.90, YB + s * 6.02, D, D + 0.9, "Metal")
    G.camera_post(part, "", (-12.0, 12.6, D + 2.2), (0.0, 0.0), base=D)
    G.camera_post(part, "", (13.0, -9.0, D + 2.2), (0.0, 0.0), base=D)
    put(part, 36.6, 46.5, D, 90, lambda: car.van(part))
    for x, y in ((35.0, 43.0), (38.2, 43.0), (35.0, 50.0), (38.2, 50.0)):
        truck.cone(part, x, y)


def build(part):
    start = S.bench_head(part, -1)
    cell(part, -1)
    silencer(part)
    piers(part)
    canal(part)
    frame(part)
    floors(part)
    stairs(part)
    thrust_ring(part)
    umbilicals(part)
    gantry(part)
    water_tower(part)
    deluge_main(part)
    tank_farm(part)
    cell_lines(part)
    bunker(part)
    yard(part, start)
