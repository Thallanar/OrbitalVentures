"""Nível 2 do depósito, o industrial. Cada linha tem começo e fim:

  - querosene: o braço da vaga A, a bomba da ilha, os quatro tanques deitados, a bomba de envio e a tubulação elevada;
  - oxigênio: o braço da vaga B, a outra bomba da ilha, os oito vasos em pé, a casa de bombas e a tubulação elevada;
  - hélio e nitrogênio: os feixes de tubos, o coletor de cada um e a tubulação elevada;
  - água de incêndio: o reservatório, a bomba, a rede enterrada e os canhões nas torres.
"""

import math

from mathutils import Matrix, Vector

import antenna_props as A
import build_factory as FB
import build_hangar as B
import container_props as CT
import depot_n1 as N1
import depot_params as P
import depot_props as DP
import pad_props as G
import pavilion_props as PV
import props as R
import stairs_props as ST
import teststand_n2 as N2
import teststand_props as S
from lab_props import solid_lathe

D, TAU, UP = P.D, 2 * math.pi, Vector((0, 0, 1))
span, put, pipe = G.span, G.put, G.bend_pipe
RUN = D + 1.25                      # a altura dos troncos, por cima das muretas
YI, ISLE = -10.0, D + 0.25          # a ilha do posto
RACK = D + P.RACK_Z                 # o topo das travessas da tubulação elevada
LINES = {"lox": (-1.75, 0.17, "Body"), "fuel": (-1.05, 0.10, "Accent"), "lox2": (-0.35, 0.17, "Body"), "n2": (0.75, 0.05, "Nozzle"), "he": (1.15, 0.05, "Nozzle")}


def rack_line(name):
    """O y e a altura do eixo de uma linha na tubulação elevada."""
    dy, r, _ = LINES[name]
    return 28.0 + dy, RACK + 0.13 + r


END = [62.0]                        # onde a tubulação elevada acaba, em x; no nível 3, ela é mais longa


def supply(part, name, points):
    """Uma linha inteira, da origem à boca da tubulação elevada."""
    end = END[0]
    _, r, slot = LINES[name]
    y, z = rack_line(name)
    pipe(part, [*points, (points[-1][0], y, z), (end, y, z)], r, slot, flanges=False, bend=2.0)
    for x in (-20.0, 4.0, 28.0, 52.0, 76.8, 101.0):
        if points[-1][0] + 1.0 < x < end - 1.0:
            G.joint(part, Vector((x, y, z)), Vector((1, 0, 0)), r)
    G.joint(part, Vector((end - 0.1, y, z)), Vector((1, 0, 0)), r)
    part.tube((end - 0.01, y, z), (end + 0.03, y, z), r + 0.03, "Accent", 24, caps=True, smooth=False)          # o tampão, até a plataforma ser ligada


# --- Posto de descarga --------------------------------------------------------------------------------------------------------------------

def canopy(part):
    """A cobertura: nove colunas em H sobre blocos, as vigas, as terças, a telha e a testeira na cor da empresa, com as luminárias embaixo."""
    x0, x1, y0, y1 = P.solid("Posto")
    top = D + 6.4
    xs, ys = (x0 + 4.0, (x0 + x1) / 2, x1 - 4.0), (y0 + 0.4, YI, y1 - 0.4)
    for x in xs:
        for y in ys:
            z = ISLE if y == YI else D
            R.rounded(part, x, y, 0.30, 0.30, 0.03, z - 0.02, z + 0.30, "Concrete", bevel=0.03)
            S.footing(part, x, y, 0.44, z + 0.30, 0.025)
            N2.ibeam(part, (x, y, z + 0.31), (x, y, top - 0.02), 0.24, 0.24, "Body", up=(1, 0, 0), t=0.018)
            for s in (-1, 1):                   # as mãos-francesas
                if y0 + 0.5 < y + s * 1.2 < y1 - 0.5:
                    part.beam((x, y + s * 0.08, top - 1.15), (x, y + s * 1.10, top - 0.02), 0.09, "Body")
        N2.ibeam(part, (x, y0 + 0.12, top + 0.14), (x, y1 - 0.12, top + 0.14), 0.34, 0.18, "Body", t=0.018)
    zp = top + 0.31
    for k in range(9):
        y = y0 + 0.30 + (y1 - y0 - 0.60) * k / 8
        part.beam((x0 + 0.10, y, zp + 0.06), (x1 - 0.10, y, zp + 0.06), 0.07, "Metal", height=0.13)
    us = B.wave_samples(x1 - x0 - 0.2, True)
    zr = zp + 0.13
    for o, n in ((0.0, 1), (-0.006, -1)):
        B.strip(part, [(Vector((x0 + 0.1 + u, y0 + 0.08, zr + o + B.wave(u))), Vector((x0 + 0.1 + u, y1 - 0.08, zr + o + B.wave(u))), u) for u in us], "Body", (0, 0, n))
    lo, hi = top + 0.26, top + 1.02             # a testeira, com o friso claro e a pingadeira
    for a, b, c, d in ((x0 - 0.05, x1 + 0.05, y0 - 0.05, y0 + 0.08), (x0 - 0.05, x1 + 0.05, y1 - 0.08, y1 + 0.05), (x0 - 0.05, x0 + 0.08, y0 + 0.08, y1 - 0.08), (x1 - 0.08, x1 + 0.05, y0 + 0.08, y1 - 0.08)):
        span(part, a, b, c, d, lo, hi, "Livery")
        span(part, a - 0.02, b + 0.02, c - 0.02, d + 0.02, hi - 0.01, hi + 0.05, "Metal")
        span(part, a - 0.012, b + 0.012, c - 0.012, d + 0.012, lo + 0.06, lo + 0.11, "GlossWhite")
    for x in (-20.0, -14.9, -9.8, -0.2, 4.9, 10.0):         # as luminárias, penduradas nas terças
        for y in (-15.2, -11.9, -8.1, -4.8):
            R.rounded(part, x, y, 0.55, 0.16, 0.05, top + 0.10, top + 0.19, "Metal", bevel=0.02)
            span(part, x - 0.48, x + 0.48, y - 0.11, y + 0.11, top + 0.090, top + 0.102, "LightPanel")
            for s in (-1, 1):
                part.tube((x + s * 0.40, y, top + 0.18), (x + s * 0.40, y, zr + 0.01), 0.012, "Metal", 8, caps=True)
        for y in (-15.2, -11.9, -8.1, -4.8):
            part.tube((x + 0.40, y - 0.02, zp - 0.02), (x + 0.40, y + 0.02, zp - 0.02), 0.02, "Metal", 8, caps=True)


def loading_arm(part, x, y, zl, s, port):
    """Braço de carga: sobe da linha em (x, y, zl) e, pelas juntas giratórias, vai até a boca do caminhão `port` (x, y, z); sem caminhão, dobra para −X e
    descansa num apoio da ilha."""
    r, za = 0.070, D + 2.55
    solid_lathe(part, [(0.20, ISLE), (0.20, ISLE + 0.025), (r, ISLE + 0.025)], "Metal", 28, (x, y))
    part.tube((x, y, ISLE), (x, y, zl), r, "Metal", 24)
    if port:
        px, py, pz = port
        pts = [(x, y, zl), (x, y, za), (x, py, za), (x, py, pz), (px, py, pz)]
        mid = Vector((x, y + (py - y) * 0.45, za))
        G.joint(part, Vector((x, py - s * 0.30, za)), Vector((0, 1, 0)), r)
        G.joint(part, Vector((x, py, za - 0.32)), UP, r)
        G.line_valve(part, Vector((x, py, pz + 0.62)), (0, 0, 1), r, up=(-1, 0, 0))
        part.tube((px - 0.20, py, pz), (px + 0.03, py, pz), r * 1.55, "Accent", 24, caps=True, smooth=False)          # o engate rápido
        part.tube((px - 0.24, py, pz), (px - 0.20, py, pz), r * 1.8, "Metal", 24, caps=True, smooth=False)
        for q in (-1, 1):
            part.beam((px - 0.12, py + q * r * 1.5, pz), (px - 0.12, py + q * (r * 1.5 + 0.16), pz + 0.05), 0.025, "Dark")
    else:
        xe = x - 1.25
        pts = [(x, y, zl), (x, y, za), (xe, y, za), (xe, y, D + 1.02)]
        mid = Vector((x - 0.55, y, za))
        G.joint(part, Vector((xe, y, za - 0.32)), UP, r)
        G.line_valve(part, Vector((xe, y, D + 1.60)), (0, 0, 1), r, up=(-1, 0, 0))
        part.tube((xe, y, D + 1.03), (xe, y, D + 0.96), r * 1.7, "Accent", 24, caps=True, smooth=False)
        S.footing(part, xe, y, 0.22, ISLE)
        part.box((xe, y, (ISLE + D + 0.97) / 2), (0.07, 0.07, D + 0.97 - ISLE), "Metal")
    pipe(part, pts, r, "Accent", flanges=False, bend=1.7)
    G.joint(part, Vector((x, y, za - 0.34)), UP, r)
    G.joint(part, Vector((x, y, zl + 0.45)), UP, r)
    foot = Vector((x, y, za - 0.75))            # o cilindro que equilibra o peso do braço
    u = (mid - foot).normalized()
    part.tube(foot - UP * 0.05, foot + UP * 0.05, r + 0.03, "Metal", 24, caps=True)
    part.tube(foot, mid - UP * 0.02, 0.022, "GlossSilver", 12, caps=True)
    part.tube(foot + u * 0.10, foot + u * 0.48, 0.040, "Metal", 16, caps=True)


def kiosk(part, x, y, yaw):
    """O totem de comando de uma vaga: a tela, os botões e a parada de emergência."""
    def make():
        R.rounded(part, 0, 0, 0.13, 0.22, 0.03, 0.0, 1.50, "Livery", bevel=0.02)
        part.box((0.133, 0, 1.24), (0.012, 0.34, 0.26), "Dark")
        part.box((0.140, 0, 1.25), (0.004, 0.29, 0.19), "Screen")
        for k in range(3):
            part.box((0.143, 0, 1.31 - 0.045 * k), (0.003, 0.22 - 0.05 * k, 0.012), "ScreenLine")
        for k, sl in enumerate(("GlossSilver", "GlossBlue")):
            part.tube((0.125, -0.09 + 0.09 * k, 1.03), (0.150, -0.09 + 0.09 * k, 1.03), 0.022, sl, 16, caps=True)
        part.tube((0.125, 0.12, 1.03), (0.142, 0.12, 1.03), 0.042, "Accent", 20, caps=True)
        part.tube((0.140, 0.12, 1.03), (0.168, 0.12, 1.03), 0.028, "GlossRed", 20, caps=True)
    put(part, x, y, ISLE - 0.002, yaw, make)


def station(part, roof=canopy, fuel_end=None):
    """O posto. `roof`: a cobertura do nível; `fuel_end`: o x em que a linha de querosene entra numa parede, em vez de ir ao tronco dos tanques."""
    roof(part)
    x0, x1 = -21.2, 11.4
    R.rounded(part, (x0 + x1) / 2, YI, (x1 - x0) / 2, 0.92, 0.45, D - 0.02, ISLE, "Concrete", bevel=0.04)
    zl, ze = ISLE + 0.72, ISLE + 1.34           # a sucção e a descarga das bombas
    docks = {n: (dx, dy) for n, dx, dy in P.docks(2)}
    xa = docks["2A"][0] - 1.30
    loading_arm(part, xa, YI - 0.72, zl, -1, (docks["2A"][0] - 0.12, docks["2A"][1] + 0.5, D + 1.2))
    loading_arm(part, xa, YI + 0.55, zl, 1, None)
    # oxigênio: do braço à bomba, e dela, pela viga que cruza a pista, ao tronco dos vasos
    ins, out = DP.pump_at(part, -12.0, YI, ISLE, 0, "Livery2")
    pipe(part, [(xa, YI + 0.55, zl), (-15.0, YI + 0.55, zl), (-15.0, YI, zl), ins[0]], 0.070, "Body", flanges=False, bend=2.0)
    xr, yr, zb = 13.1, YI + 0.75, D + 5.6
    e = out[0]
    pipe(part, [e, (-10.2, e.y, ze), (-10.2, yr, ze), (xr, yr, ze), (xr, yr, zb), (xr, 5.0, zb), (xr, 5.0, RUN), (xr, 11.3, RUN), (7.9, 11.3, RUN)], 0.080, "Body", flanges=False, bend=2.0)
    G.line_valve(part, Vector((11.9, yr, ze)), (1, 0, 0), 0.080)
    N2.ibeam(part, (xr + 0.32, yr - 0.55, zb - 0.12), (xr + 0.32, 4.4, zb - 0.12), 0.26, 0.16, "Accent", t=0.014)
    for y in (yr - 0.42, -2.25, 2.35):          # as colunas da viga: no canteiro entre as pistas e do outro lado
        R.rounded(part, xr + 0.32, y, 0.26, 0.26, 0.03, D - 0.02, D + 0.25, "Concrete", bevel=0.03)
        S.footing(part, xr + 0.32, y, 0.34, D + 0.25)
        N2.ibeam(part, (xr + 0.32, y, D + 0.26), (xr + 0.32, y, zb - 0.24), 0.16, 0.16, "Accent", up=(0, 1, 0), t=0.012)
    for y in (yr + 1.2, -6.0, -3.4, -0.6, 2.0, 4.2):
        span(part, xr - 0.10, xr + 0.34, y - 0.04, y + 0.04, zb - 0.16, zb - 0.075, "Metal")
        part.tube((xr, y - 0.03, zb), (xr, y + 0.03, zb), 0.092, "Dark", 24, caps=True)
    # querosene: por fora da primeira bomba, até a segunda, e daí, no chão, até o tronco dos tanques
    ins, out = DP.pump_at(part, 1.5, YI, ISLE, 0, "Livery")
    pipe(part, [(xa, YI - 0.72, zl), (-1.4, YI - 0.72, zl), (-1.4, YI, zl), ins[0]], 0.070, "Accent", flanges=False, bend=2.0)
    e = out[0]
    last = [(fuel_end, YI - 0.62, ze)] if fuel_end else [(24.6, YI - 0.62, ze), (24.6, YI - 0.62, RUN), (26.1, YI - 0.62, RUN)]
    pipe(part, [e, (3.9, e.y, ze), (3.9, YI - 0.62, ze), *last], 0.080, "Accent", flanges=False, bend=2.0)
    G.line_valve(part, Vector((14.6, YI - 0.62, ze)), (1, 0, 0), 0.080)
    for x in (-16.8, -8.6, -4.0):
        N2.trestle(part, x, YI - 0.72, "x", [(0.0, 0.070, zl)])
    for x in (-8.0, -2.0, 4.6, 10.4):
        N2.trestle(part, x, yr, "x", [(0.0, 0.080, ze)])
    for x in (6.0, 12.6, 17.4, 21.4):
        N2.trestle(part, x, YI - 0.62, "x", [(0.0, 0.080, ze)])
    kiosk(part, -16.4, YI - 0.05, 180)
    for x in (x0 - 0.45, x1 + 0.45):
        for q in (-0.45, 0.45):
            DP.bollard(part, x, YI + q)
    for x in (-18.0, -5.0, 8.0) if roof is canopy else ():
        for y in (-18.35, -1.65):
            for q in (-0.55, 0.55):
                DP.bollard(part, x + q, y)
    for _, _, y in P.docks(2):                  # os limitadores: dois blocos de borracha por vaga, um para cada roda
        for q in (-0.95, 0.95):
            prof = [(-0.09, 0.0), (0.09, 0.0), (0.05, 0.11), (-0.05, 0.11)]
            for (xa_, za), (xb, zb_) in zip(prof, prof[1:] + prof[:1]):
                part.quad([(10.4 + xa_, y + q - 0.45, D + za), (10.4 + xa_, y + q + 0.45, D + za), (10.4 + xb, y + q + 0.45, D + zb_), (10.4 + xb, y + q - 0.45, D + zb_)], "Dark", normal=(zb_ - za, 0, xa_ - xb))
            for t in (-1, 1):
                part.quad([(10.4 + u, y + q + t * 0.45, D + v) for u, v in prof], "Dark", normal=(0, t, 0))
                span(part, 10.4 - 0.052, 10.4 + 0.052, y + q + t * 0.27 - 0.09, y + q + t * 0.27 + 0.09, D + 0.09, D + 0.112, "Accent")
    DP.cart_extinguisher(part, -21.9, -1.4, -60)
    DP.cart_extinguisher(part, 11.0, -1.4, -120)


# --- Oxigênio --------------------------------------------------------------------------------------------------------------------------------

XS, YS, YT = (-17.0, -10.0, -3.0, 4.0), (7.6, 15.0), 11.3


def top_walk(part, xs, y, zt, r):
    """A passarela sobre uma fila de tanques em pé, da escada do primeiro até depois do último, com a guarda em volta."""
    a, b, z, w = xs[0] - r - 0.02, xs[-1] + 1.4, zt + 0.10, 0.85
    for q in (-w, w):
        part.beam((a, y + q, z - 0.10), (b, y + q, z - 0.10), 0.08, "Metal", height=0.18)
    cuts = [a] + [c for x in xs for c in (x - 0.75, x + 0.75)] + [b]
    for k, (c, d) in enumerate(zip(cuts, cuts[1:])):
        if k % 2 == 0:
            N2.grate(part, c, d, y - w, y + w, z)
        else:                                   # em volta da saída do topo
            for q0, q1 in ((-w, -0.68), (0.68, w)):
                N2.grate(part, c, d, y + q0, y + q1, z)
    for x in xs:
        for u in (-1.2, 1.2):
            for q in (-w, w):
                zs = zt - 0.55 * r * (1 - math.sqrt(1 - (math.hypot(u, q) / r) ** 2))
                part.tube((x + u, y + q, zs - 0.05), (x + u, y + q, z - 0.02), 0.05, "Metal", 14, caps=True)
    for x in (a, b):
        part.beam((x, y - w, z - 0.10), (x, y + w, z - 0.10), 0.08, "Metal", height=0.18)
    o = w - 0.03
    ST.handrail(part, [(a - 0.18, y - 0.22, z), (a + 0.02, y - o, z), (b - 0.03, y - o, z), (b - 0.03, y + o, z), (a + 0.02, y + o, z), (a - 0.18, y + 0.22, z)])


def oxygen(part):
    x0, x1, y0, y1 = P.solid("Oxigenio")
    N2.dike(part, x0 + 0.5, x1 - 0.5, y0 + 0.5, y1 - 0.5, 0.85, [(x0 + 0.5, 8.6), (x1 - 0.5, 13.6)])
    r, h, zb = P.LOX_R, P.LOX_H, D + N2.LEG
    r1, r2 = 0.10, 0.15
    for y in YS:
        for k, x in enumerate(XS):
            N2.lox_tank(part, x, y, k == 0, r, h)
            s = 1 if y < YT else -1
            solid_lathe(part, [(0.30, zb + 0.07), (0.30, zb - 0.06), (r1, zb - 0.06)][::-1], "Metal", 28, (x, y))
            pipe(part, [(x, y, zb), (x, y, RUN), (x, YT, RUN)], r1, "Body", flanges=False, bend=2.0)
            G.joint(part, Vector((x, y, zb - 0.22)), UP, r1)
            G.line_valve(part, Vector((x, y + s * 2.75, RUN)), (0, s, 0), r1)
            G.joint(part, Vector((x, YT - s * (r2 + 0.10), RUN)), Vector((0, 1, 0)), r1)
        top_walk(part, XS, y, zb + h, r)
    pipe(part, [(7.9, YT, RUN), (-28.2, YT, RUN), (-28.2, YT, D + 0.80)], r2, "Body", flanges=False)
    part.tube((7.85, YT, RUN), (7.95, YT, RUN), r2 + 0.05, "Metal", 26, caps=True, smooth=False)
    G.line_valve(part, Vector((-19.8, YT, RUN)), (1, 0, 0), r2)
    for x in (-24.6, -20.6, -13.5, -6.5, 0.5, 6.6):
        N2.trestle(part, x, YT, "x", [(0.0, r2, RUN)])
    N2.trestle(part, 13.1, 8.6, "y", [(0.0, 0.080, RUN)])
    # o vaporizador: um pouco do líquido vira gás e volta ao alto de um vaso, para manter a pressão
    vx, vy = 10.6, 17.2
    base = D + 0.15
    R.rounded(part, vx, vy, 0.95, 1.45, 0.06, D - 0.02, base, "Concrete", bevel=0.03)
    a, b = DP.vaporizer(part, vx, vy, 3, 6, 4.2, base)
    pipe(part, [(7.4, YT, RUN), (7.4, 14.2, RUN), (a.x, 14.2, RUN), (a.x, 14.2, a.z - 0.08), (a.x, a.y, a.z - 0.08), (a.x, a.y, a.z + 0.05)], 0.026, "Nozzle", flanges=False, bend=2.0)
    G.line_valve(part, Vector((7.4, 12.6, RUN)), (0, 1, 0), 0.026)
    zg, zi, yv = b.z - 0.08, D + 14.0, YS[1] + r + 0.40
    pipe(part, [(b.x, b.y, b.z + 0.05), (b.x, b.y, zg), (b.x, 19.6, zg), (XS[-1], 19.6, zg), (XS[-1], yv, zg), (XS[-1], yv, zi), (XS[-1], yv - 0.44, zi)], 0.026, "Nozzle", flanges=False, bend=2.0)
    for z in (4.0, 7.5, 11.0):
        part.box((XS[-1], yv - 0.21, D + z), (0.05, 0.44, 0.05), "Metal")
        part.tube((XS[-1], yv, D + z - 0.03), (XS[-1], yv, D + z + 0.03), 0.040, "Dark", 16, caps=True)
    for x in (6.0, 8.6):
        part.box((x, 19.6, (D + zg) / 2 - 0.015), (0.06, 0.10, zg - D - 0.02), "Concrete")


# --- Casa de bombas -----------------------------------------------------------------------------------------------------------------------------

def clad(part, a, b, out, zt, holes, rng):
    """Parede de telha de `a` a `b` (em planta), com vãos de verdade: `holes` são (u0, u1, z0, z1) ao longo da parede. A telha de baixo tem a segunda cor."""
    a, b = Vector((*a, 0)), Vector((*b, 0))
    L = (b - a).length
    d = (b - a) / L
    top = zt if callable(zt) else (lambda u: zt)
    cuts = sorted({0.0, L, *(u for h in holes for u in h[:2]), *((L / 2,) if callable(zt) else ())})
    for u0, u1 in zip(cuts, cuts[1:]):
        m = (u0 + u1) / 2
        rows, z = [], D
        for h in sorted((h for h in holes if h[0] < m < h[1]), key=lambda h: h[2]):
            rows.append((z, h[2]))
            z = h[3]
        rows.append((z, None))
        p, q = a + d * u0, a + d * u1
        for lo, hi in rows:
            for c, e, slot in ((lo, B.DADO, "Livery2"), (max(lo, B.DADO), 99.0, "Body")):
                f = (lambda u, e=e, hi=hi, u0=u0: min(e, top(u0 + u) if hi is None else hi))
                if f((u1 - u0) / 2) - c > 0.01:
                    B.wall(part, (p.x, p.y), (q.x, q.y), c, f, out, slot, rng)
                    B.wall(part, (p.x, p.y), (q.x, q.y), c, f, (-out[0], -out[1]), "Body", None, corrugated=False, inset=-0.05)
    f = lambda u, o, z: (a.x + d.x * u + out[0] * o, a.y + d.y * u + out[1] * o, z)  # noqa: E731
    for u0, u1, z0, z1 in holes:                # o requadro de cada vão
        for c, e, g, i in ((u0 - 0.10, u0 + 0.04, z0, z1 + 0.10), (u1 - 0.04, u1 + 0.10, z0, z1 + 0.10), (u0, u1, z1 - 0.04, z1 + 0.10)) + (((u0, u1, z0 - 0.06, z0 + 0.03),) if z0 > D + 0.1 else ()):
            CT.box(part, f, c, e, -0.08, 0.09, g, i, "Metal")
    return f


def louvre_window(part, f, u0, u1, z0, z1):
    """Janela alta em basculantes: três folhas de vidro inclinadas em cada caixilho."""
    CT.box(part, f, u0 - 0.02, u1 + 0.02, -0.085, -0.070, z0, z1, "Dark")
    n = max(1, round((u1 - u0) / 1.3))
    for k in range(n):
        a, b = u0 + (u1 - u0) * k / n + 0.04, u0 + (u1 - u0) * (k + 1) / n - 0.04
        for c in (a - 0.02, b + 0.02):
            CT.box(part, f, c - 0.025, c + 0.025, -0.06, 0.05, z0, z1, "Metal")
        for j in range(3):
            lo, hi = z0 + (z1 - z0) * j / 3 + 0.03, z0 + (z1 - z0) * (j + 1) / 3 - 0.01
            p, q, s = Vector(f(a, 0.07, lo)), Vector(f(b, 0.07, lo)), Vector(f(a, -0.03, hi)) - Vector(f(a, 0.07, lo))
            nrm = Vector(f(0, 1, 0)) - Vector(f(0, 0, 0)) + UP * 0.3
            part.quad([p, q, q + s, p + s], "Glass", normal=nrm)
            part.quad([p - nrm * 0.012, q - nrm * 0.012, q + s - nrm * 0.012, p + s - nrm * 0.012], "Glass", normal=-nrm)
            part.beam(p, q, 0.025, "Metal")
            part.beam(p + s, q + s, 0.025, "Metal")


def pump_house(part):
    x0, x1, y0, y1 = P.solid("CasaBombas")
    rng = B.seeded("CasaBombas2")
    eave, ridge, ym = D + 6.0, D + 7.7, (y0 + y1) / 2
    gable = lambda u: eave + (ridge - eave) * (1 - abs(u - (y1 - y0) / 2) / ((y1 - y0) / 2))  # noqa: E731
    gates = [(2.4, 6.4, D, D + 4.3), (11.4, 15.6, D, D + 4.3)]
    south = clad(part, (x0, y0), (x1, y0), (0, -1), eave, gates, rng)
    clad(part, (x0, y1), (x1, y1), (0, 1), eave, [], rng)
    west = clad(part, (x0, y0), (x0, y1), (-1, 0), gable, [(3.0, 7.0, D + 4.2, D + 5.4), (9.0, 13.0, D + 4.2, D + 5.4)], rng)
    east = clad(part, (x1, y0), (x1, y1), (1, 0), gable, [(1.0, 5.0, D + 4.2, D + 5.4), (11.0, 15.0, D + 4.2, D + 5.4)], rng)
    for f, a in ((west, 3.0), (west, 9.0), (east, 1.0), (east, 11.0)):
        louvre_window(part, f, a, a + 4.0, D + 4.2, D + 5.4)
    # o telhado de duas águas, com a cumeeira, a calha e os condutores
    half = (y1 - y0) / 2 + 0.45
    fall = (ridge - eave) / ((y1 - y0) / 2)
    for s in (-1, 1):
        n = Vector((0, s * fall, 1)).normalized()
        for o, w in ((0.05, 1), (0.035, -1)):
            B.strip(part, [(Vector((x0 - 0.4 + u, ym + s * half, ridge - fall * half + o)) + n * B.wave(u), Vector((x0 - 0.4 + u, ym, ridge + o)) + n * B.wave(u), u) for u in B.wave_samples(x1 - x0 + 0.8, True)], "Livery2", n * w)
        yg, zg = ym + s * (half + 0.07), ridge - fall * half
        for a, b, c, d in ((-0.09, 0.09, -0.10, -0.085), (-0.09, -0.075, -0.10, 0.06), (0.075, 0.09, -0.10, 0.06)):
            span(part, x0 - 0.42, x1 + 0.42, yg + a, yg + b, zg + c, zg + d, "Metal")
        for x in (x0 + 0.25, x1 - 0.25):
            yw = (y1 if s > 0 else y0) + s * 0.13
            pipe(part, [(x, yg, zg - 0.08), (x, yg, zg - 0.30), (x, yw, zg - 0.62), (x, yw, D + 0.25), (x, yw + s * 0.22, D + 0.10)], 0.05, "Metal", flanges=False)
            part.tube((x, yw + s * 0.20, D + 0.12), (x, yw + s * 0.235, D + 0.088), 0.060, "Dark", 18, caps=True)
            for z in (1.2, 3.2, 5.0):
                part.box((x, yw - s * 0.06, D + z), (0.16, 0.14, 0.04), "Metal")
        for k in range(5):                      # as terças, que se veem pela porta aberta
            yy = ym + s * (y1 - y0) / 2 * (k + 0.5) / 5
            part.beam((x0 + 0.05, yy, ridge - fall * abs(yy - ym) - 0.05), (x1 - 0.05, yy, ridge - fall * abs(yy - ym) - 0.05), 0.06, "Metal", height=0.14)
        for x in (x0 + 0.06, x1 - 0.06):
            yy = [(x + (-0.46 if x < -35 else 0.46), ym + s * half, ridge - fall * half + 0.05), (x + (-0.46 if x < -35 else 0.46), ym, ridge + 0.05)]
            part.beam(*yy, 0.03, "Livery", height=0.28)
    part.box(((x0 + x1) / 2, ym, ridge + 0.13), (x1 - x0 + 0.84, 0.55, 0.05), "Metal")
    for x in (-41.0, -35.0, -29.0):             # os exaustores eólicos da cumeeira
        solid_lathe(part, [(0.30, ridge + 0.02), (0.30, ridge + 0.34), (0.36, ridge + 0.36), (0.36, ridge + 0.40), (0.0, ridge + 0.40)], "Metal", 32, (x, ym))
        for k in range(20):
            a = TAU * k / 20
            pts = [Vector((x + (0.30 + 0.12 * math.sin(math.pi * t / 6)) * math.cos(a + 0.10 * t), ym + (0.30 + 0.12 * math.sin(math.pi * t / 6)) * math.sin(a + 0.10 * t), ridge + 0.38 + 0.075 * t)) for t in range(7)]
            part.sweep(pts, [0.022] * 7, "Metal", sides=6)
        part.lathe([(0.27, ridge + 0.39), (0.33, ridge + 0.62), (0.27, ridge + 0.83)], "Dark", 24, offset=(x, ym))
        solid_lathe(part, [(0.0, ridge + 0.82), (0.33, ridge + 0.82), (0.33, ridge + 0.85), (0.10, ridge + 0.94), (0.0, ridge + 0.95)], "Metal", 32, (x, ym))
    # as portas de enrolar: a da esquerda fechada, a da direita aberta
    for (u0, u1, z0, z1), shut in zip(gates, (True, False)):
        for c in (u0 + 0.04, u1 - 0.12):
            CT.box(part, south, c, c + 0.08, -0.14, 0.03, z0, z1, "Metal")
        CT.box(part, south, u0 - 0.08, u1 + 0.08, 0.05, 0.42, z1 + 0.04, z1 + 0.44, "Livery")
        lo = z0 if shut else z1 - 0.42
        for k in range(round((z1 - lo) / 0.105)):
            z = lo + 0.105 * k
            CT.box(part, south, u0 + 0.06, u1 - 0.06, -0.085, -0.045 + 0.018 * (k % 2), z, z + 0.103, "Livery")
        CT.box(part, south, u0 + 0.06, u1 - 0.06, -0.10, -0.02, lo, lo + 0.09, "Dark")
        for u in (u0 - 0.45, u1 + 0.45):
            q = south(u, 0.40, 0)
            DP.bollard(part, q[0], q[1])
        CT.box(part, south, (u0 + u1) / 2 - 0.4, (u0 + u1) / 2 + 0.4, 0.42, 0.56, z1 + 0.30, z1 + 0.38, "Dark")
        CT.box(part, south, (u0 + u1) / 2 - 0.36, (u0 + u1) / 2 + 0.36, 0.44, 0.54, z1 + 0.29, z1 + 0.302, "LightPanel")
    N2.steel_door(part, lambda u, o, z: south(u, o + 0.05, z), 7.9, 8.9, D + 0.01, D + 2.15)
    R.sign(part, "CASA DE BOMBAS", *south(9.0, 0.07, D + 5.22), 0.62, "Livery", facing="-Y", depth=0.06)
    # as duas bombas de oxigênio, no coletor
    N2.sleeve(part, (x1 + 0.06, YT, RUN), (1, 0, 0), 0.15)
    zp = D + 0.72
    part.tube((-28.2, 7.3, zp), (-28.2, 15.6, zp), 0.13, "Body", 28, caps=True)
    for y in (7.27, 15.63):
        part.tube((-28.2, y - 0.03, zp), (-28.2, y + 0.03, zp), 0.18, "Metal", 28, caps=True, smooth=False)
    for y in (9.6, 13.2):
        S.footing(part, -28.2, y, 0.24)
        part.box((-28.2, y, (D + zp - 0.12) / 2), (0.10, 0.10, zp - 0.12 - D), "Metal")
    for y, name, zz in ((8.0, "lox", D + 4.45), (14.6, "lox2", D + 3.55)):
        ins, out = DP.pump_at(part, -31.0, y, D, 180, "Livery2", out=(0.0, -1.0), r_out=0.10)
        pipe(part, [(-28.2, y, zp), ins[0]], 0.075, "Body", flanges=False)
        G.line_valve(part, Vector((-29.0, y, zp)), (1, 0, 0), 0.075)
        e = out[0]
        _, r, _ = LINES[name]
        supply(part, name, [e, (e.x, e.y + 0.45, e.z), (e.x, e.y + 0.45, zz), (e.x, rack_line(name)[0], zz)])
        N2.sleeve(part, (e.x, y1 + 0.06, zz), (0, 1, 0), r)
        N2.trestle(part, e.x, 22.6, "y", [(0.0, r, zz)]) if name == "lox2" else None
    x = -30.4
    S.footing(part, x + 0.42, 22.6, 0.26)       # o cano de cima fica no mesmo cavalete, num braço
    part.box((x + 0.42, 22.6, (D + 4.45) / 2 + D / 2 - 0.10), (0.09, 0.09, 4.45 - 0.20), "Metal")
    part.box((x + 0.20, 22.6, D + 4.45 - 0.215), (0.52, 0.10, 0.08), "Metal")
    for k in range(5):                          # os painéis elétricos, na parede do fundo, e o leito dos cabos
        yy = 8.2 + 0.95 * k
        span(part, x0 + 0.12, x0 + 0.72, yy, yy + 0.92, D, D + 0.10, "Dark")
        span(part, x0 + 0.12, x0 + 0.72, yy + 0.01, yy + 0.91, D + 0.10, D + 2.15, "GlossWhite")
        span(part, x0 + 0.72, x0 + 0.735, yy + 0.05, yy + 0.87, D + 0.18, D + 2.08, "Body")
        span(part, x0 + 0.735, x0 + 0.745, yy + 0.18, yy + 0.50, D + 1.55, D + 1.78, "Screen")
        span(part, x0 + 0.735, x0 + 0.765, yy + 0.78, yy + 0.81, D + 1.0, D + 1.18, "Dark")
    G.tray(part, (x0 + 0.42, 7.6, D + 2.42), (x0 + 0.42, 13.6, D + 2.42))
    for yy in (7.57, 13.63):
        part.box((x0 + 0.42, yy, D + 2.44), (0.52, 0.08, 0.20), "Metal")
    for yy in (8.4, 10.6, 12.8):
        for q in (0.22, 0.62):
            part.box((x0 + q, yy, D + 2.25), (0.03, 0.03, 0.22), "Metal")
    for xx in (-40.5, -35.0, -29.5):            # as luminárias
        for yy in (8.5, 15.5):
            zc = ridge - fall * abs(yy - ym) - 0.12
            span(part, xx - 0.6, xx + 0.6, yy - 0.10, yy + 0.10, zc - 0.62, zc - 0.54, "Metal")
            span(part, xx - 0.57, xx + 0.57, yy - 0.08, yy + 0.08, zc - 0.632, zc - 0.618, "LightPanel")
            for s in (-1, 1):
                part.tube((xx + s * 0.5, yy, zc - 0.55), (xx + s * 0.5, yy, zc + 0.14), 0.008, "Metal", 6, caps=True)


# --- Querosene ------------------------------------------------------------------------------------------------------------------------------------

KY, KX, KZ, KR = (-18.4, -12.8, -7.2, -1.6), (24.4, 41.4), D + 4.4, 2.1


def send_fuel(part, start):
    """Do depósito de querosene, pelos pontos de `start`, à bomba de envio, que o empurra para a tubulação elevada."""
    r2 = 0.14
    ins, out = DP.pump_at(part, 19.4, 6.4, D, 90, "Livery")
    pipe(part, [*start, (19.4, 3.3, RUN), (19.4, 3.3, ins[0].z), (19.4, 3.95, ins[0].z)], r2, "Accent", flanges=False)
    part.transformed(Matrix.Translation((19.4, 3.95, ins[0].z)) @ Matrix.Rotation(math.radians(-90), 4, "X"), lambda: part.lathe([(r2, 0.0), (0.07, 0.40), (0.07, 0.80)], "Accent", 28))        # a redução, da linha à boca da bomba
    G.joint(part, Vector((19.4, 3.93, ins[0].z)), Vector((0, 1, 0)), r2)
    part.tube((19.4, 4.60, ins[0].z), ins[0], 0.070, "Accent", 24, caps=True)
    G.line_valve(part, Vector((23.4, 3.3, RUN)), (1, 0, 0), r2)
    N2.trestle(part, 21.6, 3.3, "x", [(0.0, r2, RUN)])
    e = out[0]
    supply(part, "fuel", [e, (e.x, rack_line("fuel")[0], e.z)])
    for y in (9.6, 14.0, 18.4, 22.8):
        N2.trestle(part, e.x, y, "y", [(0.0, LINES["fuel"][1], e.z)])
    G.line_valve(part, Vector((e.x, 11.6, e.z)), (0, 1, 0), LINES["fuel"][1])


def kerosene(part):
    x0, x1, y0, y1 = P.solid("Querosene")
    yc = (y0 + y1) / 2
    N2.dike(part, x0 + 0.95, x1 - 0.95, y0 + 0.85, y1 - 0.85, 0.85, [(x1 - 0.95, -10.0)])
    xo, r1, r2 = 26.2, 0.080, 0.14
    zb = KZ - KR
    for y in KY:
        N2.drum_tank(part, *KX, y, KZ, KR)
        solid_lathe(part, [(0.26, zb + 0.05), (0.26, zb - 0.05), (r1, zb - 0.05)][::-1], "Metal", 28, (xo, y))
        part.tube((xo, y, zb + 0.02), (xo, y, RUN), r1, "Accent", 24)
        G.line_valve(part, Vector((xo, y, zb - 0.42)), UP, r1, up=(-1, 0, 0))
    for a, b in ((KY[0], KY[1]), (KY[2], KY[3])):
        N2.drum_walk(part, a, b, KZ, KR, *KX)
    send_fuel(part, [(xo, KY[0] - 0.45, RUN), (xo, 3.3, RUN)])
    part.tube((xo, KY[0] - 0.50, RUN), (xo, KY[0] - 0.41, RUN), r2 + 0.05, "Metal", 26, caps=True, smooth=False)
    for y in (-15.6, -4.4):
        N2.trestle(part, xo, y, "y", [(0.0, r2, RUN)])
    # o telhado aberto: três pórticos de aço, as terças e a telha de duas águas
    eave, ridge = D + 7.9, D + 10.4
    hy = (y1 - y0) / 2 - 0.35
    fall = (ridge - eave) / hy
    for x in (x0 + 0.40, (x0 + x1) / 2, x1 - 0.40):
        for s in (-1, 1):
            y = yc + s * hy
            R.rounded(part, x, y, 0.30, 0.30, 0.03, D - 0.02, D + 0.35, "Concrete", bevel=0.03)
            S.footing(part, x, y, 0.42, D + 0.35, 0.025)
            N2.ibeam(part, (x, y, D + 0.36), (x, y, eave), 0.30, 0.20, "Body", up=(0, 1, 0), t=0.018)
            N2.ibeam(part, (x, y, eave - 0.05), (x, yc, ridge - 0.05), 0.32, 0.18, "Body", t=0.018)
            part.beam((x, y - s * 0.12, eave - 1.3), (x, y - s * 1.5, eave + 1.5 * fall - 0.22), 0.10, "Body")
        part.tube((x, yc - hy + 0.1, eave + 0.05), (x, yc + hy - 0.1, eave + 0.05), 0.022, "Metal", 10, caps=True)         # o tirante
        part.tube((x, yc, eave + 0.05), (x, yc, ridge - 0.2), 0.014, "Metal", 8, caps=True)
    half = hy + 0.6
    for s in (-1, 1):
        n = Vector((0, s * fall, 1)).normalized()
        for k in range(7):
            yy = hy * k / 6 + (0.12 if k == 0 else 0.0)
            z = ridge - fall * yy + 0.17
            part.beam((x0 - 0.1, yc + s * yy, z), (x1 + 0.1, yc + s * yy, z), 0.06, "Metal", height=0.14)
        for o, w in ((0.26, 1), (0.250, -1)):
            B.strip(part, [(Vector((x0 - 0.2 + u, yc + s * half, ridge - fall * half + o)) + n * B.wave(u), Vector((x0 - 0.2 + u, yc, ridge + o)) + n * B.wave(u), u) for u in B.wave_samples(x1 - x0 + 0.4, True)], "Body", n * w)
        for a, b in ((x0 + 0.40, (x0 + x1) / 2), ((x0 + x1) / 2, x1 - 0.40)):        # o contraventamento do pano de um dos lados
            if s > 0 or a > 30:
                y = yc + s * hy
                part.tube((a, y, D + 1.0), (b, y, eave - 0.4), 0.016, "Metal", 8, caps=True)
                part.tube((b, y, D + 1.0), (a, y, eave - 0.4), 0.016, "Metal", 8, caps=True)
    part.box(((x0 + x1) / 2, yc, ridge + 0.32), (x1 - x0 + 0.42, 0.6, 0.05), "Metal")
    DP.cart_extinguisher(part, 45.2, -12.6, 0)
    DP.cart_extinguisher(part, 45.2, 0.4, 0)


# --- Gases -----------------------------------------------------------------------------------------------------------------------------------------

def tube_bank(part, ya, slot, name, xl, text):
    """Trinta tubos de alta pressão numa estante: os berços, a válvula de cada tubo, os seis coletores em pé e o tronco que segue para a tubulação elevada."""
    r, pitch, x0, L = 0.42, 1.0, 23.4, 15.6
    y = [ya + 0.60 + pitch * i for i in range(6)]
    z = [D + 0.90 + pitch * j for j in range(5)]
    yb, xe = y[-1] + 0.60, x0 + L
    for yy in y:
        for zz in z:
            part.transformed(FB.along_x(x0, yy, zz), lambda: FB.tank(part, r, L, slot, 28, welds=False))
            part.transformed(FB.along_x(xe - 0.03, yy, zz), lambda: solid_lathe(part, [(0.13, 0.0), (0.13, 0.16), (0.075, 0.18), (0.075, 0.30), (0.0, 0.30)], "Metal", 20))       # o gargalo e a válvula
            part.tube((xe + 0.26, yy, zz), (xe + 0.62, yy, zz), 0.020, "Nozzle", 10)
            part.tube((xe + 0.20, yy, zz), (xe + 0.20, yy, zz + 0.15), 0.012, "Metal", 8, caps=True)
            part.lathe([(0.055 + 0.009 * math.cos(TAU * k / 6), zz + 0.15 + 0.009 * math.sin(TAU * k / 6)) for k in range(7)], "GlossRed", 16, offset=(xe + 0.20, yy))
            part.box((xe + 0.20, yy, zz + 0.15), (0.11, 0.014, 0.010), "GlossRed")
    for x in (x0 + 1.4, x0 + 7.8, x0 + 14.2):   # as estantes
        for yy in (ya + 0.04, yb - 0.04):
            R.rounded(part, x, yy, 0.22, 0.22, 0.03, D - 0.02, D + 0.16, "Concrete", bevel=0.02)
            S.footing(part, x, yy, 0.28, D + 0.16)
            part.box((x, yy, (D + 0.17 + z[-1] + 0.75) / 2), (0.14, 0.10, z[-1] + 0.58 - D), "Accent")
        for zz in z:
            span(part, x - 0.08, x + 0.08, ya, yb, zz - r - 0.115, zz - r - 0.015, "Accent")
            for yy in y:                        # o berço: duas cunhas de borracha
                for s in (-1, 1):
                    part.beam((x, yy + s * 0.13, zz - r - 0.03), (x, yy + s * 0.30, zz - r + 0.10), 0.14, "Dark", height=0.045)
        span(part, x - 0.08, x + 0.08, ya, yb, z[-1] + 0.64, z[-1] + 0.75, "Accent")
    for yy in (ya + 0.04, yb - 0.04):
        for a, b in ((x0 + 1.4, x0 + 7.8), (x0 + 7.8, x0 + 14.2)):
            s = -1 if yy < (ya + yb) / 2 else 1
            part.tube((a, yy + s * 0.07, D + 0.5), (b, yy + s * 0.07, z[-1] + 0.6), 0.018, "Metal", 10, caps=True)
            part.tube((b, yy + s * 0.07, D + 0.5), (a, yy + s * 0.07, z[-1] + 0.6), 0.018, "Metal", 10, caps=True)
    xh, zh = xe + 0.62, D + 0.45                # os coletores
    for yy in y:
        part.tube((xh, yy, zh), (xh, yy, z[-1] + 0.16), 0.032, "Nozzle", 16, caps=True)
        part.tube((xh, yy, z[-1] + 0.14), (xh, yy, z[-1] + 0.20), 0.045, "Metal", 16, caps=True)
        G.line_valve(part, Vector((xh, yy, zh + 0.0)) + UP * 0.92, UP, 0.032, up=(1, 0, 0))
    for yy in (y[0] - 0.5, (y[2] + y[3]) / 2, y[-1] + 0.5):
        S.footing(part, xh, yy, 0.18)
        part.box((xh, yy, (D + z[-1]) / 2), (0.06, 0.06, z[-1] - D), "Metal")
    for zz in (z[1] + 0.5, z[-1] - 0.05):
        part.box((xh, (y[0] + y[-1]) / 2, zz), (0.05, y[-1] - y[0] + 1.06, 0.07), "Metal")
    supply(part, name, [(xh, y[0] - 0.25, zh), (xh, y[-1] + 0.42, zh), (xl, y[-1] + 0.42, zh), (xl, rack_line(name)[0], zh)])
    part.tube((xh, y[0] - 0.29, zh), (xh, y[0] - 0.23, zh), 0.075, "Metal", 20, caps=True, smooth=False)
    ym = (ya + yb) / 2                          # a placa do gás
    span(part, x0 + 7.0, x0 + 8.6, ya - 0.10, ya - 0.06, z[2] - 0.36, z[2] + 0.36, "GlossWhite")
    part.box((x0 + 7.8, ya - 0.04, z[2]), (0.10, 0.10, 0.3), "Metal")
    R.sign(part, text, x0 + 7.8, ya - 0.10, z[2] - 0.02, 0.42, "Livery", facing="-Y", depth=0.02)
    return ym


def gases(part):
    tube_bank(part, 7.0, "GlossSilver", "he", 41.4, "He")
    tube_bank(part, 14.8, "Livery2", "n2", 40.9, "N2")
    for x, name, ys in ((41.4, "he", (15.0, 18.6, 22.6)), (40.9, "n2", (22.6,))):
        for y in ys:
            part.box((x, y, D + 0.19), (0.12, 0.14, 0.42), "Concrete")
            part.tube((x, y - 0.03, D + 0.45), (x, y + 0.03, D + 0.45), 0.062, "Dark", 18, caps=True)


# --- Água de incêndio ---------------------------------------------------------------------------------------------------------------------------------

def firewater(part):
    """O reservatório, com a escada em espiral até o telhado, a bomba e as torres dos canhões."""
    x0, x1, y0, y1 = P.solid("Incendio")
    x, y, r, h = (x0 + x1) / 2, (y0 + y1) / 2, 4.65, 9.6
    zt, slope = D + h, 0.16
    solid_lathe(part, [(r + 0.35, D - 0.02), (r + 0.35, D + 0.14), (r - 0.1, D + 0.14)], "Concrete", 96, (x, y))
    part.lathe([(r, D + 0.13), (r, zt)], "Body", 128, offset=(x, y))
    for k in range(1, 5):                       # as emendas das chapas
        z = D + h * k / 5
        part.lathe([(r, z - 0.03), (r + 0.010, z - 0.02), (r + 0.010, z + 0.02), (r, z + 0.03)], "Body", 128, offset=(x, y), panel=1.0)
    part.lathe([(r + 0.006, D + 1.05), (r + 0.006, D + 1.9)], "GlossRed", 128, offset=(x, y))
    solid_lathe(part, [(r - 0.01, zt - 0.14), (r + 0.09, zt - 0.14), (r + 0.09, zt), (0.29, zt + slope * (r - 0.29))], "Body", 128, (x, y))
    zc = zt + slope * (r - 0.40)
    solid_lathe(part, [(0.30, zc - 0.05), (0.30, zc + 0.45), (0.44, zc + 0.47), (0.44, zc + 0.58), (0.18, zc + 0.72), (0.0, zc + 0.73)], "Metal", 32, (x, y))
    ST.tank_access(part, x, y, r, zt, 1.0, slope, 0.45)
    m = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(math.radians(38), 4, "Z") @ Matrix.Translation((-x, -y, 0))
    for text, zz, size in (("ÁGUA", 6.6, 1.05), ("INCÊNDIO", 5.1, 0.85)):
        part.transformed(m, lambda: part.transformed(DP.Wrap(x, y, r), lambda: R.sign(part, text, 0.0, -0.02, D + zz, size, "GlossRed", facing="-Y", depth=0.016)))  # noqa: B023
    ins, out = DP.pump_at(part, -38.4, y, D, 0, "GlossRed", r_out=0.10)
    zp = ins[0].z
    a = Vector((x + r - 0.03, y, zp))
    part.transformed(FB.along_x(a.x, a.y, a.z), lambda: solid_lathe(part, [(0.30, 0.0), (0.30, 0.05), (0.12, 0.07)], "Body", 36))
    pipe(part, [a, ins[0]], 0.11, "GlossRed", flanges=False)
    G.line_valve(part, Vector((-41.9, y, zp)), (1, 0, 0), 0.11)
    N2.trestle(part, -40.6, y, "x", [(0.0, 0.11, zp)])
    e = out[0]
    pipe(part, [e, (-36.0, e.y, e.z), (-36.0, e.y, D - 0.02)], 0.10, "GlossRed", flanges=False)
    G.line_valve(part, Vector((-36.0, e.y, D + 0.62)), UP, 0.10, up=(1, 0, 0))
    DP.ground_sleeve(part, -36.0, e.y, 0.10)
    for mx, my, yaw in TOWERS:
        DP.monitor_tower(part, mx, my, yaw)
    from build_support import hydrant  # noqa: PLC0415
    for hx, hy in ((-23.6, -20.2), (14.8, -20.2), (46.4, 24.0), (-46.0, 1.6)):
        hydrant(part, hx, hy)


TOWERS = ((-24.4, 0.4, 40.0), (17.0, 0.2, 135.0), (18.8, -23.2, 45.0), (47.6, 3.6, -150.0))


# --- Cabine e tubulação elevada ----------------------------------------------------------------------------------------------------------------------------

def cabin(part):
    """A sala de operação: placas de concreto, janelas em fita recuadas, a porta automática, o ar-condicionado e o rádio na cobertura."""
    x0, x1, y0, y1 = P.solid("Cabine")
    f = PV.faces(x0, x1, y0, y1)
    top = D + 3.9
    zs = [D + 0.02, D + 1.0, D + 2.75, top]
    ue = [6.0, 7.2, 10.0, 12.8, 14.6, 17.0, 18.0]
    PV.facade(part, f["E"], ue, zs, [(7.2, 12.8, zs[1], zs[2]), (14.6, 17.0, zs[0], zs[2])], "Concrete")
    PV.glazing(part, f["E"], 7.2, 12.8, zs[1], zs[2], 4)
    PV.sliding_door(part, f["E"], 14.6, 17.0, zs[0], zs[2])
    un = [x0 + 2.0 * k for k in range(6)]
    PV.facade(part, f["N"], un, zs, [(x0 + 2.0, x0 + 8.0, zs[1], zs[2])], "Concrete")
    PV.glazing(part, f["N"], x0 + 2.0, x0 + 8.0, zs[1], zs[2], 4)
    PV.facade(part, f["S"], un, zs, [], "Concrete")
    PV.facade(part, f["W"], [y0 + 2.0 * k for k in range(7)], zs, [], "Concrete")
    PV.roof(part, x0, x1, y0, y1, top)
    PV.rooftop_unit(part, x0 + 3.4, y0 + 3.4, top + 0.12)
    R.sign(part, "OPERAÇÃO", x1 + 0.01, 10.0, D + 3.30, 0.46, "Livery", depth=0.05)
    mx, my, zr = x0 + 2.2, y1 - 2.2, top + 0.12
    part.box((mx, my, zr + 0.02), (0.40, 0.40, 0.04), "Metal")
    part.tube((mx, my, zr + 0.03), (mx, my, zr + 5.2), 0.038, "Metal", 14, caps=True)
    for k in range(3):
        a = TAU * k / 3 + 0.4
        part.tube((mx, my, zr + 2.6), (mx + 1.0 * math.cos(a), my + 1.0 * math.sin(a), zr), 0.012, "Metal", 8, caps=True)
        part.box((mx + 1.0 * math.cos(a), my + 1.0 * math.sin(a), zr + 0.01), (0.16, 0.16, 0.02), "Metal")
    for z in (3.9, 5.0):
        part.tube((mx - 0.5, my, zr + z), (mx + 0.5, my, zr + z), 0.014, "Metal", 10, caps=True)
        for s in (-1, 1):
            part.tube((mx + s * 0.46, my, zr + z - 0.08), (mx + s * 0.46, my, zr + z + 0.55), 0.012, "GlossWhite", 10, caps=True)


def rack(part):
    """A estrutura da tubulação elevada: catorze pórticos, as vigas ao longo, o contraventamento, as sapatas de cada cano e o leito dos cabos."""
    x0, x1, y0, y1 = P.solid("Tubulacao")
    yc, n = 28.0, 13
    xs = [x0 + 0.4 + (x1 - x0 - 0.8) * k / n for k in range(n + 1)]
    starts = {"lox": -30.4, "lox2": -30.4, "fuel": 19.6, "he": 41.4, "n2": 40.9}
    for k, x in enumerate(xs):
        for s in (-1, 1):
            y = yc + s * 2.35
            R.rounded(part, x, y, 0.32, 0.32, 0.03, D - 0.02, D + 0.28, "Concrete", bevel=0.03)
            S.footing(part, x, y, 0.42, D + 0.28, 0.022)
            N2.ibeam(part, (x, y, D + 0.29), (x, y, RACK - 0.02), 0.22, 0.20, "Accent", up=(0, 1, 0), t=0.014)
            part.beam((x, y - s * 0.10, RACK - 1.15), (x, y - s * 1.05, RACK - 0.26), 0.08, "Accent")
        N2.ibeam(part, (x, yc - 2.75, RACK - 0.13), (x, yc + 2.75, RACK - 0.13), 0.26, 0.18, "Accent", t=0.014)
        for name, (dy, r, _) in LINES.items():
            if x > starts[name] + 0.5:
                span(part, x - 0.11, x + 0.11, yc + dy - 0.05, yc + dy + 0.05, RACK - 0.005, RACK + 0.145, "Metal")
                part.tube((x - 0.04, yc + dy, RACK + 0.13 + r), (x + 0.04, yc + dy, RACK + 0.13 + r), r + 0.014, "Dark", 24, caps=True)
        if k < n:
            for s in (-1, 1):
                a, b = x + 0.10, xs[k + 1] - 0.10
                N2.ibeam(part, (a, yc + s * 2.35, RACK - 0.14), (b, yc + s * 2.35, RACK - 0.14), 0.22, 0.14, "Accent", t=0.012)
                if k in (1, 6, 11):
                    part.tube((x, yc + s * 2.35, D + 0.8), (xs[k + 1], yc + s * 2.35, RACK - 0.5), 0.022, "Metal", 10, caps=True)
                    part.tube((xs[k + 1], yc + s * 2.35, D + 0.8), (x, yc + s * 2.35, RACK - 0.5), 0.022, "Metal", 10, caps=True)
    G.tray(part, (x0 + 0.3, yc + 2.0, RACK + 0.07), (x1 - 0.3, yc + 2.0, RACK + 0.07), 0.5)
    part.box((x1 - 0.27, yc + 2.0, RACK + 0.12), (0.12, 0.60, 0.24), "Metal")
    # os cabos descem à casa de bombas numa prumada
    part.box((x0 + 0.42, yc + 2.0, RACK + 0.12), (0.30, 0.56, 0.24), "Metal")


def build(part):
    station(part)
    oxygen(part)
    pump_house(part)
    kerosene(part)
    gases(part)
    firewater(part)
    cabin(part)
    rack(part)
    N1.light_masts(part)
    for (x, y, top), out in zip(P.MASTS[2], ((-1.0, 0.0), (1.0, 0.0))):
        N2.lightning_pole(part, x, y, top, out)
