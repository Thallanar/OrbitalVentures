"""Nível 3 do depósito, o de ponta: ele fabrica o próprio oxigênio e guarda metano. O posto, os vasos, os gases e a água de incêndio vêm do nível 2
(depot_n2.py), modernizados. Cada linha tem começo e fim:

  - ar: os filtros do telhado, os compressores, os dois purificadores, a torre fria e o tanque grande de oxigênio. A água que esfria os compressores
    circula pelas torres de resfriamento;
  - oxigênio e metano: do alto de cada tanque grande à ponte de tubos, dela à usina de sub-resfriamento, e de volta à ponte, até a plataforma;
  - o metano que evapora: do alto do tanque ao separador e à tocha;
  - querosene: o posto, o cofre de concreto, a bomba de envio e a ponte.
"""

import math

from mathutils import Matrix, Vector

import antenna_props as A
import build_factory as FB
import build_teststand as T
import container_props as CT
import depot_n1 as N1
import depot_n2 as N
import depot_params as P
import depot_props as DP
import energy_props as E
import pad_props as G
import pavilion_props as V
import props as R
import skid_props as H
import stairs_props as ST
import teststand_n2 as N2
import teststand_n3 as TS
import teststand_props as S
from build_support import lattice
from lab_props import solid_lathe

D, TAU, UP = P.D, 2 * math.pi, Vector((0, 0, 1))
span, put, rail, pipe = G.span, G.put, G.rail, G.bend_pipe
RUN, RACK, YC = N.RUN, N.RACK, 28.0
XE = P.solid("Ponte")[1]            # onde a ponte acaba
LOX, CH4 = (0.22, 0.17, "Body"), (1.68, 0.17, "Livery")         # as linhas que o nível 3 acrescenta à ponte: o y no quadro, o raio e a cor
IN_LOX, OUT_LOX, IN_CH4, OUT_CH4 = 75.6, 93.7, 95.2, 112.4       # onde elas descem à usina de sub-resfriamento e de onde voltam


def on_bridge(line):
    return YC + line[0], RACK + 0.13 + line[1]


# --- Posto --------------------------------------------------------------------------------------------------------------------------------------

def solar_canopy(part):
    """A cobertura nova: três colunas brancas em Y na ilha, uma asa fina com a linha de luz por baixo e as placas solares em cima."""
    x0, x1, y0, y1 = P.solid("Posto")
    top, yi = D + 6.4, N.YI
    for x in (x0 + 4.0, (x0 + x1) / 2, x1 - 4.0):
        R.rounded(part, x, yi, 0.42, 0.42, 0.10, N.ISLE - 0.02, N.ISLE + 0.12, "Concrete", bevel=0.03)
        S.footing(part, x, yi, 0.66, N.ISLE + 0.12, 0.03)
        for sx in (-1, 1):                      # o fuste são duas chapas, com a luz no meio
            for s in (-1, 1):
                S.plate(part, [(x + sx * 0.13, yi, N.ISLE + 0.14), (x + sx * 0.13, yi + s * 0.24, N.ISLE + 0.14), (x + sx * 0.13, yi + s * 0.20, D + 3.7), (x + sx * 0.13, yi, D + 4.15)], 0.07, "GlossWhite")
                S.plate(part, [(x + sx * 0.13, yi, D + 4.15), (x + sx * 0.13, yi + s * 0.20, D + 3.7), (x + sx * 0.13, yi + s * 5.6, top - 0.16), (x + sx * 0.13, yi + s * 5.6, top + 0.02), (x + sx * 0.13, yi + s * 4.9, top + 0.02)], 0.07, "GlossWhite")
        for s in (-1, 1):
            part.beam((x, yi + s * 0.10, D + 4.05), (x, yi + s * 5.3, top - 0.06), 0.20, "Metal", height=0.05)
            for k in range(4):
                t = 0.15 + 0.25 * k
                part.box((x, yi + s * (0.2 + 5.1 * t), D + 4.05 + (top - D - 4.1) * t), (0.26, 0.05, 0.12), "Metal")
        span(part, x - 0.10, x + 0.10, yi - 0.17, yi + 0.17, N.ISLE + 0.14, D + 3.9, "Metal")
        for s in (-1, 1):
            span(part, x - 0.03, x + 0.03, yi + s * 0.17 - 0.012, yi + s * 0.17 + 0.012, N.ISLE + 0.5, D + 3.6, "LightPanel")
    cx, cy, hx, hy = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
    R.rounded(part, cx, cy, hx - 0.15, hy - 0.15, 0.9, top, top + 0.14, "GlossWhite", bevel=0.02, seg=10)
    R.rounded(part, cx, cy, hx, hy, 1.05, top + 0.13, top + 0.52, "Livery", bevel=0.05, seg=10)
    for s in (-1, 1):
        span(part, x0 + 1.6, x1 - 1.6, cy + s * 3.6 - 0.07, cy + s * 3.6 + 0.07, top - 0.022, top + 0.01, "LightPanel")
        span(part, x0 + 1.6, x1 - 1.6, cy + s * 6.9 - 0.05, cy + s * 6.9 + 0.05, top - 0.022, top + 0.01, "LightPanel")
    V.solar_roof(part, x0 + 1.2, x1 - 1.2, y0 + 1.0, y1 - 1.0, top + 0.51, 12, 8, 0.10, 0.10)


# --- Vasos ---------------------------------------------------------------------------------------------------------------------------------------

def screen(part):
    """A tela de lâminas, na frente dos vasos: lâminas de alumínio que sobem e descem numa onda, em dois trilhos presos a postes."""
    x0, x1, y0, _ = P.solid("Oxigenio")
    a, b, y = x0 + 0.2, 12.2, y0 + 0.02
    for k in range(8):
        x = a + 0.4 + (b - a - 0.8) * k / 7
        R.rounded(part, x, y + 0.08, 0.20, 0.20, 0.03, D - 0.02, D + 0.16, "Concrete", bevel=0.02)
        S.footing(part, x, y + 0.08, 0.28, D + 0.16)
        N2.ibeam(part, (x, y + 0.08, D + 0.17), (x, y + 0.08, D + 8.3), 0.16, 0.14, "Livery2", up=(0, 1, 0), t=0.012)
    for z in (D + 2.4, D + 5.2, D + 8.0):
        part.box(((a + b) / 2, y - 0.04, z), (b - a, 0.08, 0.14), "Livery2")
    n = round((b - a) / 0.62)
    for k in range(n + 1):
        x = a + (b - a) * k / n
        h = 10.3 + 1.7 * math.sin(k * 0.23)
        lo = D + 1.35 + 0.45 * math.sin(k * 0.23 + 1.1)
        part.box((x, y - 0.22, (lo + D + h) / 2), (0.05, 0.36, D + h - lo), "GlossWhite", rotation_z=math.radians(24 * math.sin(k * 0.23)))
        for z in (D + 2.4, D + 5.2, D + 8.0):
            part.box((x, y - 0.10, z), (0.10, 0.10, 0.10), "Metal")
    for k in range(9):                          # as luzes de baixo
        x = a + 1.2 + (b - a - 2.4) * k / 8
        part.box((x, y - 0.55, D + 0.05), (0.34, 0.14, 0.10), "Dark")
        part.box((x, y - 0.55, D + 0.102), (0.30, 0.10, 0.006), "LightPanel")


# --- Cofre do querosene --------------------------------------------------------------------------------------------------------------------------

def vault(part):
    """O cofre: os tanques ficam sob taludes de concreto, atrás de quatro portas blindadas, com um respiro cada, e a cobertura é solar."""
    x0, x1, y0, y1 = P.solid("Querosene")
    top, e = D + 5.2, 2.6
    base, crown = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], [(x0 + e, y0 + e), (x1 - e, y0 + e), (x1 - e, y1 - e), (x0 + e, y1 - e)]
    for k, n in enumerate(((0, -1, 0.5), (1, 0, 0.5), (0, 1, 0.5), (-1, 0, 0.5))):
        a, b, c, d = base[k], base[(k + 1) % 4], crown[(k + 1) % 4], crown[k]
        q = [Vector((*a, D)), Vector((*b, D)), Vector((*c, top)), Vector((*d, top))]
        part.quad(q, "Concrete", normal=n)
        nn = (q[1] - q[0]).cross(q[3] - q[0]).normalized()
        nn = nn if nn.dot(Vector(n)) > 0 else -nn
        for t in (0.33, 0.67):                  # as juntas das formas
            part.beam(q[0].lerp(q[3], t), q[1].lerp(q[2], t), 0.025, "Dark", height=0.012, up=nn)
        for j in range(1, 6):
            part.beam(q[0].lerp(q[1], j / 6), q[3].lerp(q[2], j / 6), 0.025, "Dark", height=0.012, up=nn)
    part.quad([(*c, top) for c in crown], "Concrete", normal=(0, 0, 1))
    for (ax, ay), (bx, by) in zip(crown, crown[1:] + crown[:1]):
        part.beam((ax, ay, top + 0.12), (bx, by, top + 0.12), 0.24, "Livery", height=0.26)
    V.solar_roof(part, x0 + e + 0.5, x1 - e - 0.5, y0 + e + 0.5, y1 - e - 0.5, top, 6, 12, 0.45, 0.30)
    f = lambda u, o, z: (x1 + 0.10 + o, u, z)  # noqa: E731
    for k in range(4):
        y = y0 + 4.2 + k * 5.2
        for s in (-1, 1):                       # o portal: dois muros, a verga e a folha de aço, que corre num trilho
            span(part, x1 - 2.7, x1 + 0.5, y + s * 1.62 - 0.22, y + s * 1.62 + 0.22, D, D + 4.0, "Concrete")
        span(part, x1 - 2.7, x1 + 0.5, y - 1.84, y + 1.84, D + 3.55, D + 4.15, "Concrete")
        span(part, x1 - 0.3, x1 - 0.05, y - 1.42, y + 1.42, D, D + 3.56, "Dark")
        CT.box(part, f, y - 1.36, y + 1.36, -0.16, 0.02, D + 0.04, D + 3.42, "Livery")
        for u in (-1.30, -0.66, 0.0, 0.66, 1.30):
            CT.box(part, f, y + u - 0.05, y + u + 0.05, 0.01, 0.07, D + 0.06, D + 3.40, "Metal")
        for z in (0.12, 1.72, 3.32):
            CT.box(part, f, y - 1.34, y + 1.34, 0.01, 0.075, D + z - 0.05, D + z + 0.05, "Metal")
        for z in (0.9, 2.5):                    # as travas, com as alavancas
            CT.rod(part, f, (y - 1.40, 0.10, D + z), (y + 1.40, 0.10, D + z), 0.035, "GlossSilver", 16)
            for u in (-0.98, 0.98):
                CT.box(part, f, y + u - 0.09, y + u + 0.09, 0.06, 0.15, D + z - 0.08, D + z + 0.08, "Dark")
        m = Matrix.Translation(f(y, 0.09, D + 1.72)) @ Matrix.Rotation(math.radians(90), 4, "Y")
        part.transformed(m, lambda: (solid_lathe(part, [(0.05, -0.04), (0.05, 0.12), (0.0, 0.12)], "Metal", 20), part.lathe([(0.24 + 0.022 * math.cos(TAU * j / 10), 0.10 + 0.022 * math.sin(TAU * j / 10)) for j in range(11)], "Accent", 32),
                                     [part.box((0, 0, 0.10), (0.47, 0.03, 0.025), "Accent", rotation_z=math.pi / 3 * j) for j in range(3)]))
        g = lambda u, o, z, y=y: (x1 + 0.5 + o, u, z)  # noqa: E731
        CT.box(part, g, y - 1.80, y + 1.80, -0.01, 0.02, D + 3.62, D + 4.08, "Livery2")
        R.sign(part, f"T{k + 1}", x1 + 0.52, y - 1.2, D + 3.84, 0.34, "Livery", depth=0.02)
        CT.box(part, g, y + 0.1, y + 1.5, 0.0, 0.06, D + 3.58, D + 3.62, "LightPanel")
        xv, yv = x1 - 2.05, y + 1.0             # o respiro, com o corta-chamas
        solid_lathe(part, [(0.20, D + 4.14), (0.20, D + 4.18), (0.09, D + 4.18), (0.09, D + 6.3), (0.22, D + 6.36), (0.22, D + 6.86), (0.09, D + 6.92), (0.09, D + 7.2), (0.26, D + 7.22), (0.26, D + 7.30), (0.05, D + 7.52), (0.0, D + 7.53)], "Metal", 28, (xv, yv))
        for q in (-1.95, 1.95):
            if k in (0, 3) or q > 0:
                DP.bollard(part, x1 + 1.2, y + q)
    # as duas casinhas por onde os canos entram e saem
    yk = N.YI - 0.62
    span(part, x0 - 0.35, x0 + 1.4, yk - 0.75, yk + 0.75, D, D + 2.7, "Concrete")
    N2.sleeve(part, (x0 - 0.35, yk, N.ISLE + 1.34), (-1, 0, 0), 0.08)
    span(part, 25.4, 27.0, y1 - 1.4, y1 + 0.30, D, D + 2.4, "Concrete")
    N2.sleeve(part, (26.2, y1 + 0.30, RUN), (0, 1, 0), 0.14)
    N.send_fuel(part, [(26.2, y1 + 0.2, RUN), (26.2, 3.3, RUN)])


# --- Casa de bombas -------------------------------------------------------------------------------------------------------------------------------

def pump_house(part):
    """A mesma casa, com pele nova: placas brancas, a frente de vidro, o portão e o telhado solar."""
    x0, x1, y0, y1 = P.solid("CasaBombas")
    top = D + 6.6
    f, zs = V.faces(x0, x1, y0, y1), [D, D + 0.45, D + 4.6, top]
    xs, ys = V.grid(x0, x1, 9), V.grid(y0, y1, 8)
    big, win, way = (xs[1], xs[3], zs[0], zs[2]), (xs[6], xs[8], zs[1], zs[2]), (xs[4], xs[5], zs[0], zs[2])
    V.facade(part, f["N"], xs, zs, [big, way, win])
    TS.roller(part, f["N"], *big)
    V.sliding_door(part, f["N"], *way)
    V.glazing(part, f["N"], *win, 4, D + 1.25)
    V.facade(part, f["S"], xs, zs)
    CT.louver(part, V.raised(f["S"], 0.085), xs[2], D + 5.6, 1.6, 0.8)
    V.facade(part, f["W"], ys, zs, [(ys[2], ys[6], zs[1], zs[2])])
    V.glazing(part, f["W"], ys[2], ys[6], zs[1], zs[2], 6, D + 1.25)
    V.facade(part, f["E"], ys, zs)
    CT.louver(part, V.raised(f["E"], 0.085), ys[6], D + 5.6, 1.6, 0.8)
    V.roof(part, x0, x1, y0, y1, top)
    V.solar_roof(part, x0 + 0.4, x1 - 4.6, y0 + 0.4, y1 - 0.4, top + 0.12, 7, 8)
    for y in (y0 + 3.6, y0 + 8.0, y0 + 12.4):
        V.rooftop_unit(part, x1 - 2.4, y, top + 0.12)
    V.sleeve(part, f["E"], N.YT, RUN, 0.15)
    for name, x, zz in (("lox", -31.6, D + 3.6), ("lox2", -29.6, D + 3.6)):
        r = N.LINES[name][1]
        V.sleeve(part, f["S"], x, zz, r)
        N.supply(part, name, [(x, y1 - 0.05, zz), (x, N.rack_line(name)[0], zz)])
        N2.trestle(part, x, 22.8, "y", [(0.0, r, zz)])
    R.sign(part, "BOMBAS", *f["N"]((xs[4] + xs[5]) / 2, 0.01, D + 5.6), 0.7, "Livery", facing="-Y", depth=0.06)


# --- Ponte de tubos --------------------------------------------------------------------------------------------------------------------------------

def bridge(part):
    """A ponte de tubos: pilares de concreto em Y a cada 16 metros, duas vigas-caixa brancas, as travessas onde os canos se apoiam, a cobertura fina e a
    linha de luz."""
    x0, hy = P.solid("Tubulacao")[0], 2.62
    n = 10
    xs = [x0 + 0.9 + (XE - x0 - 1.8) * k / n for k in range(n + 1)]
    for x in xs:
        R.rounded(part, x, YC, 0.85, 1.25, 0.12, D - 0.02, D + 0.30, "Concrete", bevel=0.05)
        for s in (-1, 1):
            S.plate(part, [(x, YC, D + 0.28), (x, YC + s * 0.62, D + 0.28), (x, YC + s * 0.62, D + 2.6), (x, YC, D + 3.4)], 0.72, "Concrete")
            S.plate(part, [(x, YC, D + 3.4), (x, YC + s * 0.62, D + 2.6), (x, YC + s * 2.92, RACK - 0.62), (x, YC + s * 2.92, RACK - 0.56), (x, YC + s * 2.30, RACK - 0.56)], 0.72, "Concrete")
            span(part, x - 0.24, x + 0.24, YC + s * hy - 0.18, YC + s * hy + 0.18, RACK - 0.57, RACK - 0.50, "Dark")          # o aparelho de apoio
    for s in (-1, 1):
        span(part, x0, XE, YC + s * hy - 0.17, YC + s * hy + 0.17, RACK - 0.50, RACK + 0.06, "GlossWhite")
        span(part, x0, XE, YC + s * (hy + 0.172) - 0.004, YC + s * (hy + 0.172) + 0.004, RACK - 0.10, RACK - 0.05, "Livery")
        for x in xs[1:-1]:                      # as emendas aparafusadas
            span(part, x + 3.0, x + 3.5, YC + s * (hy + 0.175) - 0.012, YC + s * (hy + 0.175) + 0.012, RACK - 0.44, RACK - 0.12, "Metal")
    m = 40
    lines = [(N.LINES[k], a) for k, a in (("lox", -31.6), ("lox2", -29.6), ("fuel", 19.6), ("he", 41.4), ("n2", 40.9))]
    lines = [(dy, r, ((a, XE),)) for (dy, r, _), a in lines] + [(LOX[0], LOX[1], ((34.0, IN_LOX), (OUT_LOX, XE))), (CH4[0], CH4[1], ((84.0, IN_CH4), (OUT_CH4, XE)))]
    for k in range(m + 1):
        x = x0 + 0.25 + (XE - x0 - 0.5) * k / m
        span(part, x - 0.09, x + 0.09, YC - hy, YC + hy, RACK - 0.24, RACK, "Livery2")
        for dy, r, where in lines:
            if any(a + 0.6 < x < b - 0.4 for a, b in where):
                span(part, x - 0.10, x + 0.10, YC + dy - 0.05, YC + dy + 0.05, RACK - 0.005, RACK + 0.145, "Metal")
                part.tube((x - 0.04, YC + dy, RACK + 0.13 + r), (x + 0.04, YC + dy, RACK + 0.13 + r), r + 0.014, "Dark", 24, caps=True)
        for s in (-1, 1):                       # os montantes da cobertura
            part.beam((x, YC + s * hy, RACK + 0.05), (x, YC + s * (hy + 0.12), RACK + 2.45), 0.08, "GlossWhite", height=0.12)
        part.beam((x, YC - hy - 0.12, RACK + 2.45), (x, YC + hy + 0.12, RACK + 2.45), 0.10, "GlossWhite", height=0.12)
        if k % 2 == 0:
            span(part, x - 0.6 if k else x, x + 0.6 if k < m else x, YC - 0.05, YC + 0.05, RACK + 2.365, RACK + 2.392, "LightPanel")
    span(part, x0, XE, YC - 2.92, YC + 2.92, RACK + 2.50, RACK + 2.60, "GlossWhite")
    for s in (-1, 1):
        span(part, x0, XE, YC + s * 2.94 - 0.05, YC + s * 2.94 + 0.05, RACK + 2.40, RACK + 2.78, "Livery")
        for h in (0.55, 1.10):                  # os cabos de aço do guarda-corpo
            part.tube((x0 + 0.25, YC + s * (hy + 0.03 + 0.05 * h), RACK + h), (XE - 0.25, YC + s * (hy + 0.03 + 0.05 * h), RACK + h), 0.010, "Metal", 8, caps=True)
    G.tray(part, (x0 + 0.4, YC + 2.18, RACK + 0.07), (XE - 0.4, YC + 2.18, RACK + 0.07), 0.36, 4)
    for x in (x0 + 0.36, XE - 0.36):
        part.box((x, YC + 2.18, RACK + 0.13), (0.12, 0.46, 0.26), "Metal")


def cryo_run(part, line, a, x_in, x_out, drop, back):
    """Uma linha criogênica na ponte: chega do tanque grande em `a` (os pontos até a ponte), desce à usina em `x_in`, volta em `x_out` e segue até o fim."""
    y, z = on_bridge(line)
    _, r, slot = line
    pipe(part, [*a, (a[-1][0], y, z), (x_in, y, z), *drop], r, slot, flanges=False, bend=2.0)
    pipe(part, [*back, (x_out, y, z), (XE, y, z)], r, slot, flanges=False, bend=2.0)
    G.joint(part, Vector((XE - 0.1, y, z)), Vector((1, 0, 0)), r)
    part.tube((XE - 0.01, y, z), (XE + 0.03, y, z), r + 0.03, "Accent", 24, caps=True, smooth=False)


# --- Tanques grandes -------------------------------------------------------------------------------------------------------------------------------

class Dome:
    """A cúpula de um tanque: raio, base e flecha."""

    def __init__(self, x, y, r, zt):
        self.x, self.y, self.r, self.zt = x, y, r, zt
        self.rise = 0.22 * r
        self.R = (r * r + self.rise ** 2) / (2 * self.rise)

    def z(self, q):
        return self.zt + self.rise - self.R + math.sqrt(max(self.R ** 2 - q * q, 0.0))

    def at(self, q, a, z):
        return Vector((self.x + q * math.cos(a), self.y + q * math.sin(a), z))

    def pipe(self, part, a, rp, slot, zend, gap=0.80):
        """Um cano do alto da cúpula até a altura `zend`, por fora do costado, no ângulo `a`: acompanha a curva e desce preso ao tanque. Passa por cima das duas
        passarelas, a da saída e a da beira, com altura para uma pessoa andar embaixo. Devolve onde acaba."""
        lift, rim, over = rp + 0.35, self.r + gap, 2.45
        q0, q1, q2 = 0.95, 3.05, self.r - 1.75
        zw = max(self.zt + 0.22, self.z(self.r - 0.95) + 0.12) + over          # sobre a passarela da beira (stairs_props.tank_access)
        qs = [q1 + (q2 - q1) * k / 8 for k in range(9)]
        pts = [self.at(q0, a, self.z(q0) - 0.02), self.at(q0, a, self.z(q0) + over + 0.2), self.at(q1, a, self.z(q0) + over + 0.2)]
        pts += [self.at(q, a, self.z(q) + lift) for q in qs]
        pts += [self.at(q2, a, zw), self.at(rim, a, zw), self.at(rim, a, zend)]
        pipe(part, pts, rp, slot, flanges=False, bend=2.2)
        G.line_valve(part, self.at(q0, a, self.z(q0) + 1.15), UP, rp, up=(-math.sin(a), math.cos(a), 0))
        for q in qs[1::2]:                      # os pés na cúpula
            part.box(self.at(q, a, self.z(q) + (lift - rp) / 2), (0.16, 0.16, lift - rp + 0.06), "Metal", rotation_z=a)
        z = self.zt - 1.2
        while z > zend + 0.8:                   # os braços no costado, com a braçadeira
            part.beam(self.at(self.r - 0.02, a, z), self.at(rim - rp + 0.01, a, z), 0.12, "Metal", height=0.14)
            part.tube(self.at(rim, a, z - 0.06), self.at(rim, a, z + 0.06), rp + 0.018, "Dark", 24, caps=True)
            z -= 3.4
        return self.at(rim, a, zend)


def big_tank(part, spec, concrete, a0):
    """Tanque criogênico de fundo plano e parede dupla. O do oxigênio é de aço, com as soldas à vista; o do metano, de concreto protendido, com as formas e
    os quatro contrafortes onde os cabos são tracionados. A escada em espiral acaba na cúpula."""
    x, y, r, h = spec
    zt = D + 1.0 + h
    dome = Dome(x, y, r, zt)
    solid_lathe(part, [(r + 0.12, D - 0.02), (r + 0.12, D + 1.0), (r - 0.05, D + 1.0)], "Concrete", 160, (x, y))
    part.lathe([(r, D + 0.98), (r, zt)], "Concrete" if concrete else "GlossWhite", 160, offset=(x, y))
    cap = [(r * (1 - k / 24), dome.z(r * (1 - k / 24))) for k in range(25)]
    part.lathe(cap, "GlossWhite", 160, offset=(x, y))
    solid_lathe(part, [(r, zt - 0.40), (r + 0.10, zt - 0.40), (r + 0.10, zt + 0.02), (r - 0.10, zt + 0.05)], "Concrete" if concrete else "Metal", 160, (x, y))
    lo, hi = D + 1.0 + h * 0.50, D + 1.0 + h * 0.74
    part.lathe([(r + 0.022, lo), (r + 0.022, hi)], "Livery", 160, offset=(x, y))
    rows = round(h / 2.5)
    for k in range(1, rows):                    # as emendas: soldas no aço, juntas de forma no concreto
        z = D + 1.0 + h * k / rows
        if lo - 0.1 < z < hi + 0.1:
            continue
        if concrete:
            part.lathe([(r + 0.004, z - 0.012), (r + 0.004, z + 0.012)], "Dark", 160, offset=(x, y))
        else:
            part.lathe([(r - 0.002, z - 0.03), (r + 0.010, z - 0.02), (r + 0.010, z + 0.02), (r - 0.002, z + 0.03)], "GlossWhite", 160, offset=(x, y), panel=1.0)
    for j in range(1, 6):
        q = r * j / 6
        part.lathe([(q + 0.02, dome.z(q + 0.02) + 0.001), (q + 0.012, dome.z(q) + 0.012), (q - 0.012, dome.z(q) + 0.012), (q - 0.02, dome.z(q - 0.02) + 0.001)], "GlossWhite", 128, offset=(x, y), panel=1.0)
    if concrete:
        for k in range(4):
            a = TAU * (k + 0.5) / 4

            def rib():
                R.rounded(part, r + 0.10, 0, 0.42, 1.25, 0.06, D, zt - 0.38, "Concrete", bevel=0.05)
                m = round((zt - D - 2.5) / 1.1)
                for j in range(m):              # as tampas das ancoragens
                    for s in (-1, 1):
                        part.box((r + 0.10, s * 1.27, D + 1.6 + 1.1 * j), (0.34, 0.06, 0.34), "Metal")
            part.transformed(Matrix.Translation((x, y, 0)) @ Matrix.Rotation(a, 4, "Z"), rib)
    ST.tank_access(part, x, y, r, zt, a0, 0.0, 1.45, gap=0.72 if concrete else 0.30, roof=dome.z)
    zc = dome.z(0.0)                            # a saída do alto: o pescoço, a tampa parafusada, as válvulas de alívio e o instrumento
    solid_lathe(part, [(1.35, dome.z(1.35) - 0.05), (1.35, zc + 0.10), (1.48, zc + 0.10), (1.48, zc + 0.20), (0.0, zc + 0.20)], "Metal", 56, (x, y))
    for k in range(24):
        a = TAU * k / 24
        part.tube(dome.at(1.42, a, zc + 0.06), dome.at(1.42, a, zc + 0.26), 0.022, "Dark", 6, caps=True, smooth=False)
    for k in range(2):
        G.valve(part, x + 0.36 * math.cos(2.2 + 1.6 * k), y + 0.36 * math.sin(2.2 + 1.6 * k), zc + 0.19, 0.85, 0.075)
    return dome


def tanks(part):
    """Os dois tanques, com as linhas que sobem do fundo pelo alto da cúpula e descem até a ponte."""
    ox, oy, _, _ = P.BIG_O2
    mx, my, _, _ = P.BIG_CH4
    lox = big_tank(part, P.BIG_O2, False, 0.35)
    ch4 = big_tank(part, P.BIG_CH4, True, 1.35)
    south = math.radians(-90)
    za, zb = D + 4.2, D + 4.2
    e1 = lox.pipe(part, south, LOX[1], LOX[2], za + 0.55)
    e2 = ch4.pipe(part, south, CH4[1], CH4[2], zb + 0.55, gap=0.95)
    ey, lz = 13.0, D + 3.6                      # o coletor de entrada e o de saída da usina
    cryo_run(part, LOX, [e1 + UP * 0.02, (ox, e1.y, za), (ox, on_bridge(LOX)[0], za)], IN_LOX, OUT_LOX,
             [(IN_LOX, on_bridge(LOX)[0], lz), (IN_LOX, ey, lz), (IN_LOX, ey, RUN), (91.6, ey, RUN)], [(77.4, 4.4, lz), (OUT_LOX, 4.4, lz), (OUT_LOX, on_bridge(LOX)[0], lz)])
    cryo_run(part, CH4, [e2 + UP * 0.02, (mx, e2.y, zb), (mx, on_bridge(CH4)[0], zb)], IN_CH4, OUT_CH4,
             [(IN_CH4, on_bridge(CH4)[0], lz), (IN_CH4, ey, lz), (IN_CH4, ey, RUN), (110.8, ey, RUN)], [(96.6, 4.4, lz), (OUT_CH4, 4.4, lz), (OUT_CH4, on_bridge(CH4)[0], lz)])
    for x, y0_, line in ((ox, e1.y, LOX), (mx, e2.y, CH4)):
        for t in (0.12, 0.42, 0.72):
            N2.trestle(part, x, y0_ + (31.6 - y0_) * t, "y", [(0.0, line[1], za)])
        G.line_valve(part, Vector((x, y0_ - 7.4, za)), (0, 1, 0), line[1])
    for x, line, ys in ((IN_LOX, LOX, (22.0, 16.6)), (OUT_LOX, LOX, (22.0, 16.6, 10.2)), (IN_CH4, CH4, (22.0, 16.6)), (OUT_CH4, CH4, (22.0, 16.6, 10.2))):
        for y in ys:
            N2.trestle(part, x, y, "y", [(0.0, line[1], lz)])
    # o metano que evapora: do alto do tanque ao separador, e dele à tocha
    a = math.radians(12)
    e = ch4.pipe(part, a, 0.12, "Accent", RUN + 0.5, gap=0.95)
    fx, fy, _ = P.FLARE
    xk, yk, zk = 105.4, 90.6, D + 1.9
    pipe(part, [e + UP * 0.02, (e.x, e.y, RUN), (e.x, yk, RUN), (e.x, yk, zk), (xk - 2.45, yk, zk)], 0.12, "Accent", flanges=False, bend=2.0)
    for y in (71.0, 77.0, 83.0, 88.0):
        N2.trestle(part, e.x, y, "y", [(0.0, 0.12, RUN)])
    part.transformed(FB.along_x(xk - 2.5, yk, zk), lambda: FB.tank(part, 1.0, 5.0, "GlossWhite", 64))
    for dx in (-1.3, 1.3):
        N2.saddle(part, xk + dx, yk, zk, 1.0, 0.36)
    solid_lathe(part, [(0.24, zk + 0.94), (0.24, zk + 1.14), (0.30, zk + 1.14), (0.30, zk + 1.20), (0.0, zk + 1.21)], "Metal", 28, (xk - 0.9, yk))
    G.valve(part, xk + 0.2, yk, zk + 0.97, 0.5, 0.05)
    pipe(part, [(xk + 1.4, yk, zk + 0.95), (xk + 1.4, yk, zk + 1.55), (fx, yk, zk + 1.55), (fx, yk, RUN), (fx, fy - 0.30, RUN)], 0.16, "Accent", flanges=False, bend=2.0)
    N2.trestle(part, fx, 93.6, "y", [(0.0, 0.16, RUN)])
    N2.trestle(part, 110.6, yk, "x", [(0.0, 0.16, zk + 1.55)])


def flare(part):
    """A tocha: o tubo dentro da torre de três lances, com a escada, os patamares de descanso, as luzes de obstáculo e a ponta de aço com os pilotos."""
    x, y, top = P.FLARE
    body, w0, w1 = top - 7.0, 3.0, 0.95
    w = lambda z: w0 + (w1 - w0) * (z - D) / (body - D)  # noqa: E731
    n = 12
    zs = [D + 0.45 + (body - D - 0.45) * k / n for k in range(n + 1)]
    ring = ((-1, -1), (1, -1), (1, 1), (-1, 1))
    at = lambda q, z: Vector((x + q[0] * w(z), y + q[1] * w(z), z))  # noqa: E731
    for q in ring:
        p = at(q, D)
        R.rounded(part, p.x, p.y, 0.62, 0.62, 0.06, D - 0.02, D + 0.40, "Concrete", bevel=0.05)
        S.footing(part, p.x, p.y, 0.62, D + 0.40, 0.035)
    for k in range(n):
        slot = "GlossRed" if k % 4 in (2, 3) else "GlossWhite"
        for i, q in enumerate(ring):
            o = ring[(i + 1) % 4]
            part.tube(at(q, zs[k]), at(q, zs[k + 1]), 0.115 - 0.004 * k, slot, 18, caps=True)
            part.tube(at(q, zs[k + 1]), at(o, zs[k + 1]), 0.050, slot, 12, caps=True)
            part.tube(at(q, zs[k] + 0.05), at(o, zs[k + 1] - 0.05), 0.036, slot, 10, caps=True)
            part.tube(at(o, zs[k] + 0.05), at(q, zs[k + 1] - 0.05), 0.036, slot, 10, caps=True)
        if k % 2:                               # as guias do tubo
            z = zs[k + 1]
            for s in (-1, 1):
                for a, b in (((0, s * 0.37), (0, s * w(z))), ((s * 0.37, 0), (s * w(z), 0))):
                    part.tube((x + a[0], y + a[1], z), (x + b[0], y + b[1], z), 0.030, slot, 10, caps=True)
            part.tube((x, y, z - 0.05), (x, y, z + 0.05), 0.375, "Dark", 32, caps=True)
    solid_lathe(part, [(0.62, D), (0.62, D + 0.05), (0.35, D + 0.05), (0.35, top - 3.4)], "Metal", 36, (x, y))
    for k in range(1, 8):
        G.joint(part, Vector((x, y, D + 8.0 * k)), UP, 0.35)
    solid_lathe(part, [(0.35, top - 3.4), (0.50, top - 3.4), (0.50, top - 3.28), (0.38, top - 3.28), (0.38, top - 0.9)], "Metal", 36, (x, y))
    solid_lathe(part, [(0.40, top - 1.9), (0.60, top - 1.6), (0.60, top), (0.56, top), (0.56, top - 1.0), (0.0, top - 1.0)], "SootHeavy", 40, (x, y))         # o quebra-vento
    for k in range(3):                          # os pilotos, com o cano de gás de cada um
        a = TAU * k / 3 + 0.5
        c, s = math.cos(a), math.sin(a)
        part.tube((x + 0.68 * c, y + 0.68 * s, top - 3.3), (x + 0.68 * c, y + 0.68 * s, top + 0.02), 0.028, "Metal", 12, caps=True)
        part.tube((x + 0.68 * c, y + 0.68 * s, top - 0.30), (x + 0.68 * c, y + 0.68 * s, top + 0.10), 0.055, "Dark", 14, caps=True)
        for z in (top - 3.25, top - 1.3):
            part.beam((x + 0.36 * c, y + 0.36 * s, z), (x + 0.69 * c, y + 0.69 * s, z), 0.04, "Metal")
    # a plataforma do alto, a escada com um descanso a cada dois módulos e as luzes
    zp = body
    for s in (-1, 1):
        DP.grating(part, x - 1.55, x + 1.55, *sorted((y + s * 0.42, y + s * 1.55)), zp + 0.12)
        DP.grating(part, *sorted((x + s * 0.42, x + s * 1.55)), y - 0.42, y + 0.42, zp + 0.12)
        for q in (-1, 1):
            span(part, x - 1.55, x + 1.55, y + s * 0.95 - 0.04, y + s * 0.95 + 0.04, zp - 0.03, zp + 0.09, "GlossWhite") if q > 0 else span(part, x + s * 0.95 - 0.04, x + s * 0.95 + 0.04, y - 1.55, y + 1.55, zp - 0.03, zp + 0.09, "GlossWhite")
    o = 1.51
    ST.handrail(part, [(x + o + 0.14, y + 0.22, zp + 0.12), (x + o, y + 0.60, zp + 0.12), (x + o, y + o, zp + 0.12), (x - o, y + o, zp + 0.12), (x - o, y - o, zp + 0.12), (x + o, y - o, zp + 0.12), (x + o, y - 0.60, zp + 0.12), (x + o + 0.14, y - 0.22, zp + 0.12)])
    z, k = D, 0
    marks = [D] + [zs[i] for i in (3, 6, 9)] + [zp + 0.12]
    for a, b in zip(marks, marks[1:]):          # um lance de escada por trecho, encostado na torre
        xl = x + w(a) + 0.16 if b < zp else x + w(a) + 0.16
        A.ladder(part, xl, y, a, b, (1, 0))
        m = max(2, round((b - a) / 3.5))
        for j in range(m + 1):
            zz = a + 0.5 + (b - a - 1.0) * j / m
            for s in (-1, 1):
                part.beam((xl, y + s * 0.22, zz), (x + w(zz) - 0.03, y + s * w(zz) * 0.92, zz), 0.035, "Metal")
        if b < zp:                              # o descanso, da escada de baixo ao pé da de cima
            xa, xb = x + w(b) - 0.05, xl + 0.95
            DP.grating(part, xa, xl - 0.05, y - 0.70, y + 0.70, b)
            for s in (-1, 1):
                DP.grating(part, xl - 0.05, xb, *sorted((y + s * 0.40, y + s * 0.70)), b)
                part.beam((x + w(b) - 0.05, y + s * 0.68, b - 0.08), (xb, y + s * 0.68, b - 0.08), 0.05, "Metal", height=0.10)
                part.beam((x + w(b - 1.3), y + s * 0.62, b - 1.3), (xb - 0.25, y + s * 0.68, b - 0.12), 0.05, "Metal")
                part.tube((x + w(b - 1.3), y, b - 1.3), (x + w(b - 1.3), y + s * w(b - 1.3), b - 1.3), 0.035, "Metal", 10, caps=True)
                ST.handrail(part, [(xa + 0.24, y + s * 0.68, b), (xb - 0.02, y + s * 0.68, b)])
            part.beam((xb, y - 0.70, b - 0.08), (xb, y + 0.70, b - 0.08), 0.05, "Metal", height=0.10)
    for z in (zs[5], zs[9]):
        for s in (-1, 1):
            c = Vector((x - w(z) - 0.42, y + s * w(z) * 0.98, z + 0.12))
            part.beam((x - w(z), c.y, z), (c.x - 0.05, c.y, z + 0.02), 0.10, "Metal", height=0.06)
            G.lamp(part, c.x, c.y, c.z, 0.17)
    # a cerca baixa em volta, com a placa
    h = 5.0
    for a, b in (((-h, -h), (h, -h)), ((h, -h), (h, h)), ((h, h), (-h, h)), ((-h, h), (-h, 1.0)), ((-h, -1.0), (-h, -h))):
        if a[1] == -h and b[1] == -h:           # a linha de gás entra por este lado
            for u0, u1 in ((-h, -0.8), (0.8, h)):
                rail(part, (x + u0, y - h, D), (x + u1, y - h, D))
        else:
            rail(part, (x + a[0], y + a[1], D), (x + b[0], y + b[1], D))


# --- Usina de sub-resfriamento -------------------------------------------------------------------------------------------------------------------------

def subcooling(part):
    """O prédio dos compressores de frio, com a frente de vidro, e os seis trocadores em pé, três para o oxigênio e três para o metano."""
    x0, x1, y0, _ = P.solid("Subresfriamento")
    y1, top = y0 + 16.0, D + 9.4
    f, zs = V.faces(x0, x1, y0, y1), [D, D + 0.45, D + 4.4, D + 7.4, top]
    xs, ys = V.grid(x0, x1, 16), V.grid(y0, y1, 6)
    win, way = [(xs[1], xs[7], zs[1], zs[3]), (xs[10], xs[15], zs[1], zs[3])], (xs[7], xs[9], zs[0], zs[2])
    V.facade(part, f["S"], xs, zs, [*win, way])
    for h in win:
        V.glazing(part, f["S"], *h, 12, D + 4.0)
    V.sliding_door(part, f["S"], *way)
    big = [(xs[1], xs[3], zs[0], zs[2]), (xs[13], xs[15], zs[0], zs[2])]
    V.facade(part, f["N"], xs, zs, big + [(xs[4], xs[12], zs[2], zs[3])])
    for h in big:
        TS.roller(part, f["N"], *h)
    V.glazing(part, f["N"], xs[4], xs[12], zs[2], zs[3], 14)
    for side in "EW":
        h = (ys[1], ys[5], zs[2], zs[3])
        V.facade(part, f[side], ys, zs, [h])
        V.glazing(part, f[side], *h, 6)
        N2.steel_door(part, f[side], ys[2] + 0.3, ys[2] + 1.3, D + 0.02, D + 2.2)
    V.roof(part, x0, x1, y0, y1, top, 0.7)
    V.solar_roof(part, x0 + 0.6, x1 - 8.6, y0 + 0.6, y1 - 0.6, top + 0.12, 14, 8)
    for y in (y0 + 3.0, y0 + 6.4, y0 + 9.8, y0 + 13.2):
        for x in (x1 - 6.2, x1 - 2.6):
            V.rooftop_unit(part, x, y, top + 0.12)
    R.sign(part, "SUB-RESFRIAMENTO", *f["S"](xs[8], 0.01, D + 8.4), 0.85, "Livery", facing="+Y", depth=0.06)
    zb, ey, sy, lz = D + N2.LEG, 13.0, 4.4, D + 3.6
    r, h = 1.45, 9.0
    for g, x in enumerate((78.4, 84.4, 90.4, 97.6, 103.6, 109.6)):
        line = LOX if g < 3 else CH4
        y = 8.7
        N2.lox_tank(part, x, y, False, r, h)
        solid_lathe(part, [(0.26, zb + 0.06), (0.26, zb - 0.06), (0.10, zb - 0.06)][::-1], "Metal", 28, (x, y))
        pipe(part, [(x, y, zb), (x, y, RUN), (x, ey, RUN)], 0.10, line[2], flanges=False, bend=2.0)
        G.line_valve(part, Vector((x, y + 2.7, RUN)), (0, 1, 0), 0.10)
        ys_ = y - math.sqrt(r * r - 0.0) + 0.04
        zz = zb + 3.9
        pipe(part, [(x, ys_, zz), (x, sy, zz), (x, sy, lz)], 0.10, line[2], flanges=False, bend=2.0)          # a saída, para o coletor do lado do prédio
        N2.sleeve(part, (x, ys_ - 0.03, zz), (0, -1, 0), 0.10)
        G.line_valve(part, Vector((x, sy, (zz + lz) / 2 + 0.15)), UP, 0.10, up=(0, -1, 0))
    for x, y, z, line in ((77.4, sy, lz, LOX), (91.6, ey, RUN, LOX), (96.6, sy, lz, CH4), (110.8, ey, RUN, CH4)):
        part.tube((x - 0.05, y, z), (x + 0.05, y, z), line[1] + 0.05, "Metal", 26, caps=True, smooth=False)
    for x, line in ((81.4, LOX), (87.4, LOX), (100.6, CH4), (106.6, CH4)):
        N2.trestle(part, x, ey, "x", [(0.0, line[1], RUN)])
        N2.trestle(part, x, sy, "x", [(0.0, line[1], lz)])


# --- Fábrica de oxigênio ------------------------------------------------------------------------------------------------------------------------------

def box_tower(part, x0, x1, y0, y1, top, rows, cols):
    """Uma coluna da torre fria: a base de concreto, as quatro fachadas de placas, os cantos de aço e o telhado com a guarda."""
    R.rounded(part, (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2 + 0.6, (y1 - y0) / 2 + 0.6, 0.15, D - 0.02, D + 1.0, "Concrete", bevel=0.06)
    f, zs = V.faces(x0, x1, y0, y1), V.grid(D + 1.0, top, rows)
    band = zs[rows - 2]
    for side, (a, b) in (("E", (y0, y1)), ("W", (y0, y1)), ("N", (x0, x1)), ("S", (x0, x1))):
        us = V.grid(a, b, cols)
        V.facade(part, f[side], us, zs[:rows - 1])
        V.facade(part, f[side], us, zs[rows - 2:rows], slot="Livery")
        V.facade(part, f[side], us, zs[rows - 1:])
    for x in (x0, x1):
        for y in (y0, y1):
            sx, sy = (1 if x == x1 else -1), (1 if y == y1 else -1)
            span(part, *sorted((x - sx * 0.20, x + sx * 0.03)), *sorted((y - sy * 0.20, y + sy * 0.03)), D + 1.0, top, "Livery2")
    span(part, x0 - 0.05, x1 + 0.05, y0 - 0.05, y1 + 0.05, top - 0.02, top + 0.14, "Livery2")
    return f, band


def cold_box(part):
    """A torre fria, onde o ar vira líquido e se separa: as duas colunas, a escada até o alto, os trocadores ao pé e as linhas."""
    x0, x1, _, _ = P.solid("TorreFria")
    h = D + P.COLD_BOX_H
    big, small = (x0 + 5.0, x0 + 16.0, 60.5, 71.5, h), (x0 + 17.5, x0 + 25.5, 62.0, 70.0, h - 18.0)
    f, _ = box_tower(part, *big, 18, 4)
    fs, _ = box_tower(part, *small, 12, 3)
    # a escada, na face norte: a cada dois lances, uma ponte e uma porta de inspeção
    a, b, c, d, _ = big
    xc, w, run, n = (a + b) / 2, 2.4, 5.0, 20
    yc = d + 0.78 + 2.35 - 0.80
    ys0, ys1 = yc - w / 2, yc + w / 2
    zt = h + 0.14
    step = (zt - D - 0.25) / n
    R.rounded(part, xc, yc + 0.3, 4.4, 1.6, 0.08, D - 0.02, D + 0.25, "Concrete", bevel=0.05)
    T.stairs(part, xc, yc, D + 0.25, zt, step, w, run)
    for k in range(1, n + 1):
        z, s = D + 0.25 + step * k, (1 if k % 2 else -1)
        u0, u1 = sorted((xc + s * (run / 2 + 0.03), xc + s * (run / 2 + 1.17)))
        rail(part, (u0, ys1 - 0.03, z), (u1, ys1 - 0.03, z))
        for q in (-3.7, 3.7):
            part.beam((xc + q, d - 0.02, z - 0.17), (xc + q, ys1, z - 0.17), 0.10, "Metal", height=0.14)
        for y in (ys0, ys1):
            part.beam((xc - 3.7, y, z - 0.17), (xc + 3.7, y, z - 0.17), 0.10, "Metal", height=0.14)
        if k % 2 or (k % 4 and k != n):
            rail(part, (u0, ys0 + 0.03, z), (u1, ys0 + 0.03, z))
            continue
        N2.grate(part, xc - 3.72, xc - 2.48, d + (0.02 if k < n else -0.02), ys0 + 0.02, z)
        for q in (-3.68, -2.52):
            rail(part, (xc + q, d + 0.08, z), (xc + q, ys0, z))
        if k < n:
            N2.steel_door(part, f["S"], xc - 3.55, xc - 2.65, z + 0.01, z + 2.12, sign=False)
    rail(part, (xc - 2.53, ys0 + 0.05, zt), (xc - 2.53, yc - 0.02, zt))
    # os telhados: a guarda, aberta onde a escada chega, e os canos que ligam os topos por dentro
    for (p0, p1, q0, q1, t), gate in ((big, True), (small, False)):
        z, o = t + 0.14, 0.10
        ring = [(p0 + o, q1 - o, z), (p0 + o, q0 + o, z), (p1 - o, q0 + o, z), (p1 - o, q1 - o, z)]
        if gate:
            ST.handrail(part, [(xc - 3.68, q1 - o, z), *ring, (xc - 2.52, q1 - o, z)])
        else:
            ST.handrail(part, ring + ring[:1])
        cx, cy = (p0 + p1) / 2, (q0 + q1) / 2
        for dx, rr in ((-2.4, 0.32), (0.0, 0.24), (2.2, 0.18)):
            pipe(part, [(cx + dx, cy - 1.6, z - 0.05), (cx + dx, cy - 1.6, z + 1.9), (cx + dx, cy + 1.6, z + 1.9), (cx + dx, cy + 1.6, z - 0.05)], rr, "Metal", flanges=False, bend=1.8)
            for y in (cy - 1.6, cy + 1.6):
                solid_lathe(part, [(rr + 0.16, z - 0.01), (rr + 0.16, z + 0.04), (rr - 0.01, z + 0.04)], "Metal", 28, (cx + dx, y))
        G.lamp(part, p1 - 0.5, q0 + 0.5, z + 0.09, 0.18)
    A.ladder(part, small[1] + 0.22, 66.0, D, small[4] + 0.14, (1, 0))
    for k in range(10):
        z = D + 2.0 + 3.5 * k
        for q in (-0.22, 0.22):
            part.beam((small[1] - 0.02, 66.0 + q, z), (small[1] + 0.22, 66.0 + q, z), 0.03, "Metal")
    for z, rr in ((h - 14.5, 0.0), (D + 24.0, 0.40), (D + 14.0, 0.30)):       # as passagens entre as colunas
        if rr:
            part.tube((big[1] - 0.05, 66.0, z), (small[0] + 0.05, 66.0, z), rr, "Body", 32, caps=True)
            for xx, dr in ((big[1], 1), (small[0], -1)):
                N2.sleeve(part, (xx, 66.0, z), (dr, 0, 0), rr)
    # os quatro trocadores, na frente: recebem o gás frio da torre e o devolvem ao prédio dos compressores
    yv, zb = 55.6, D + N2.LEG
    for x, face in ((-20.5, big[2]), (-14.5, big[2]), (-8.6, small[2]), (-4.4, small[2])):
        N2.lox_tank(part, x, yv, False, 1.3, 8.0)
        zz = zb + 6.0
        pipe(part, [(x, yv + 1.26, zz), (x, face + 0.05, zz)], 0.16, "Body", flanges=False)
        N2.sleeve(part, (x, yv + 1.29, zz), (0, 1, 0), 0.16)
        N2.sleeve(part, (x, face, zz), (0, -1, 0), 0.16)
        solid_lathe(part, [(0.26, zb + 0.06), (0.26, zb - 0.06), (0.12, zb - 0.06)][::-1], "Metal", 28, (x, yv))
        pipe(part, [(x, yv, zb), (x, yv, RUN), (x, 52.9, RUN)], 0.12, "Body", flanges=False, bend=2.0)
    pipe(part, [(-3.6, 52.9, RUN), (-37.95, 52.9, RUN)], 0.18, "Body", flanges=False)
    part.tube((-3.65, 52.9, RUN), (-3.55, 52.9, RUN), 0.23, "Metal", 26, caps=True, smooth=False)
    G.line_valve(part, Vector((-30.0, 52.9, RUN)), (1, 0, 0), 0.18)
    for x in (-11.5, -17.5, -24.0, -34.0):
        N2.trestle(part, x, 52.9, "x", [(0.0, 0.18, RUN)])
    # o oxigênio líquido, da coluna menor ao tanque grande
    ox, oy, r, _ = P.BIG_O2
    z = D + 4.0
    xw = ox - r
    pipe(part, [(small[1] - 0.05, 63.4, z), (xw + 0.15, 63.4, z)], 0.20, "Body")
    N2.sleeve(part, (small[1], 63.4, z), (1, 0, 0), 0.20)
    N2.sleeve(part, (xw + 0.0, 63.4, z), (-1, 0, 0), 0.20)
    G.line_valve(part, Vector((6.0, 63.4, z)), (1, 0, 0), 0.20)
    for x in (1.6, 10.0, 16.4):
        N2.trestle(part, x, 63.4, "x", [(0.0, 0.20, z)])


def purifiers(part):
    """Os dois purificadores: tiram a água e o gás carbônico do ar comprimido antes da torre. Enquanto um trabalha, o outro se regenera."""
    x, ya, yb, r, h = -31.6, 60.6, 69.4, 1.7, 8.5
    ym, zb = 65.0, D + N2.LEG
    pipe(part, [(-38.05, ym, RUN), (x, ym, RUN)], 0.30, "Livery", flanges=False)
    part.tube((x, ya, RUN), (x, yb, RUN), 0.30, "Livery", 32, caps=True)
    G.line_valve(part, Vector((-35.4, ym, RUN)), (1, 0, 0), 0.30)
    zo = zb + h - 1.6
    for y in (ya, yb):
        s = 1 if y == ya else -1
        N2.lox_tank(part, x, y, False, r, h)
        solid_lathe(part, [(0.46, zb + 0.12), (0.46, zb - 0.04), (0.22, zb - 0.04)][::-1], "Metal", 28, (x, y))
        part.tube((x, y, zb + 0.02), (x, y, RUN), 0.22, "Livery", 28)
        G.joint(part, Vector((x, y, zb - 0.30)), UP, 0.22)
        G.joint(part, Vector((x, y + s * 2.4, RUN)), Vector((0, 1, 0)), 0.30)
        xs = x + math.sqrt(r * r)
        pipe(part, [(xs - 0.04, y, zo), (x + 3.4, y, zo), (x + 3.4, ym - s * 0.10, zo)], 0.22, "Livery", flanges=False, bend=1.8)
        N2.sleeve(part, (xs - 0.01, y, zo), (1, 0, 0), 0.22)
        G.line_valve(part, Vector((x + 3.4, y + s * 1.9, zo)), (0, 1, 0), 0.22)
    pipe(part, [(x + 3.3, ym, zo), (-22.95, ym, zo)], 0.30, "Livery", flanges=False)
    N2.sleeve(part, (-23.0, ym, zo), (-1, 0, 0), 0.30)
    R.rounded(part, x + 3.4, ym, 0.55, 0.55, 0.05, D - 0.02, D + 0.25, "Concrete", bevel=0.04)          # a torre que segura a linha
    lattice(part, (x + 3.4, ym, D + 0.24), (x + 3.4, ym, zo - 0.42), 0.62, 0.07, 9, "Livery2")
    part.box((x + 3.4, ym, zo - 0.38), (0.80, 0.80, 0.10), "Livery2")
    for s in (-1, 1):
        part.box((x + 3.4, ym + s * 0.20, zo - 0.30), (0.40, 0.08, 0.16), "Metal")
    N2.trestle(part, x, 65.9 + 0.9, "y", [(0.0, 0.30, RUN)])


def compressors(part):
    """O prédio dos compressores: a faixa de vidro, os dois portões, as venezianas e, no telhado, as três casas de filtro por onde o ar entra."""
    x0, x1, y0, y1 = P.solid("Compressores")
    top = D + 12.6
    f, zs = V.faces(x0, x1, y0, y1), [D, D + 0.45, D + 5.2, D + 6.4, D + 9.6, top]
    xs, ys = V.grid(x0, x1, 10), V.grid(y0, y1, 14)
    gates = [(ys[1], ys[3], zs[0], zs[2]), (ys[10], ys[12], zs[0], zs[2])]
    band = (ys[1], ys[13], zs[3], zs[4])
    V.facade(part, f["E"], ys, zs, [*gates, band])
    for g in gates:
        TS.roller(part, f["E"], *g)
        for u in (g[0] - 0.5, g[1] + 0.5):
            DP.bollard(part, x1 + 0.9, u)
    V.glazing(part, f["E"], *band, 20)
    V.facade(part, f["W"], ys, zs, [band])
    V.glazing(part, f["W"], *band, 20)
    for side in "NS":
        h = (xs[1], xs[9], zs[3], zs[4])
        V.facade(part, f[side], xs, zs, [h])
        V.glazing(part, f[side], *h, 14)
    for k in (2, 5, 8):
        CT.louver(part, V.raised(f["N"], 0.085), (xs[k] + xs[k + 1]) / 2, D + 2.6, 1.9, 2.2)
    N2.steel_door(part, f["E"], ys[4] + 0.4, ys[4] + 1.4, D + 0.02, D + 2.2)
    V.sleeve(part, f["E"], 65.0, RUN, 0.30)
    V.sleeve(part, f["E"], 52.9, RUN, 0.18) if not gates[0][0] < 52.9 < gates[0][1] else None
    V.roof(part, x0, x1, y0, y1, top, 0.6)
    zt = top + 0.12
    for y in (y0 + 7.0, y0 + 20.0, y0 + 33.0):  # as casas de filtro
        a, b = x0 + 3.0, x0 + 15.0
        for s in (-1, 1):
            for x in (a + 0.8, (a + b) / 2, b - 0.8):
                part.box((x, y + s * 3.2, zt + 0.25), (0.30, 0.30, 0.50), "Metal")
        span(part, a, b, y - 3.6, y + 3.6, zt + 0.48, zt + 0.66, "Livery2")
        span(part, a + 0.35, b - 0.35, y - 3.25, y + 3.25, zt + 0.65, zt + 4.3, "Dark")
        for u in range(5):                      # os montantes
            x = a + (b - a) * u / 4
            for s in (-1, 1):
                part.box((min(max(x, a + 0.09), b - 0.09), y + s * 3.51, zt + 2.48), (0.18, 0.18, 3.7), "Livery2")
        for j in range(13):                     # as venezianas, inclinadas para fora
            z = zt + 0.80 + 0.27 * j
            for s in (-1, 1):
                part.beam((a + 0.1, y + s * 3.42, z), (b - 0.1, y + s * 3.42, z), 0.018, "GlossWhite", height=0.26, up=(0, -s * 0.8, 1.0))
                part.beam(((a + 0.18) if s < 0 else (b - 0.18), y - 3.4, z), ((a + 0.18) if s < 0 else (b - 0.18), y + 3.4, z), 0.018, "GlossWhite", height=0.26, up=(-s * 0.8, 0, 1.0))
        span(part, a - 0.35, b + 0.35, y - 3.95, y + 3.95, zt + 4.28, zt + 4.44, "Livery")
        # o duto, da casa de filtro ao telhado, com os reforços
        r, xd = 0.95, b + 4.2
        pipe(part, [(b - 0.40, y, zt + 2.4), (xd, y, zt + 2.4), (xd, y, zt - 0.05)], r, "GlossSilver", flanges=False, bend=1.3)
        solid_lathe(part, [(r + 0.28, zt - 0.01), (r + 0.28, zt + 0.06), (r - 0.01, zt + 0.06)], "Metal", 40, (xd, y))
        for x in (b + 0.5, b + 1.7):
            part.tube((x - 0.05, y, zt + 2.4), (x + 0.05, y, zt + 2.4), r + 0.06, "Metal", 40, caps=True, smooth=False)
        N2.sleeve(part, (b - 0.05, y, zt + 2.4), (1, 0, 0), r)
        for s in (-1, 1):
            part.beam((b + 1.1, y + s * 0.8, zt), (b + 1.1, y + s * 0.62, zt + 1.70), 0.12, "Metal")
    for y in (y0 + 13.4, y0 + 26.6):
        V.rooftop_unit(part, x1 - 3.0, y, zt)


def cooling(part):
    """As torres de resfriamento: três células com venezianas, a bacia, o convés com guarda-corpo, os ventiladores à vista e as bombas que levam a água aos
    compressores."""
    x0, x1, y0, y1 = P.solid("Resfriamento")
    w, yc = (x1 - x0) / 3, (y0 + y1) / 2
    zb, zd = D + 1.0, D + 8.2
    span(part, x0, x1, y0, y0 + 0.30, D - 0.02, zb, "Concrete")
    span(part, x0, x1, y1 - 0.30, y1, D - 0.02, zb, "Concrete")
    for x in (x0 + 0.15, x1 - 0.15):
        span(part, x - 0.15, x + 0.15, y0 + 0.3, y1 - 0.3, D - 0.02, zb, "Concrete")
    part.quad([(x0 + 0.3, y0 + 0.3, zb - 0.18), (x1 - 0.3, y0 + 0.3, zb - 0.18), (x1 - 0.3, y1 - 0.3, zb - 0.18), (x0 + 0.3, y1 - 0.3, zb - 0.18)], "Glass", normal=(0, 0, 1))
    span(part, x0 + 1.5, x1 - 1.5, y0 + 1.9, y1 - 1.9, D + 0.7, zd - 0.05, "Dark")         # o enchimento, por onde a água escorre
    for k in range(4):                          # os pórticos entre as células
        x = min(max(x0 + k * w, x0 + 0.18), x1 - 0.18)
        for s in (-1, 1):
            ye = yc + s * ((y1 - y0) / 2 - 0.18)
            part.beam((x, ye, zb - 0.02), (x, ye, zd - 0.15), 0.26, "GlossWhite", height=0.26, up=(1, 0, 0))
            part.beam((x, ye - s * 1.8, zb - 0.15), (x, ye, zb + 2.4), 0.14, "GlossWhite")
        if k in (0, 3):                         # as pontas são fechadas com telha
            B_ = -1 if k == 0 else 1
            for j in range(26):
                y = y0 + 0.45 + (y1 - y0 - 0.9) * j / 25
                part.box((x + B_ * (0.02 if j % 2 else 0.06), y, (zb + zd) / 2 - 0.1), (0.05, 0.56, zd - zb - 0.2), "GlossWhite")
    for k in range(3):
        a, b = x0 + k * w + (0.18 if k == 0 else 0.13), x0 + (k + 1) * w - (0.18 if k == 2 else 0.13)
        for s in (-1, 1):
            ye = yc + s * ((y1 - y0) / 2 - 0.16)
            for j in range(11):
                z = zb + 0.42 + 0.58 * j
                part.beam((a, ye, z), (b, ye, z), 0.035, "GlossWhite", height=0.62, up=(0, -s * 0.75, 1.0))
            for u in (1, 2):
                x = a + (b - a) * u / 3
                part.beam((x, ye - s * 0.30, zb - 0.1), (x, ye - s * 0.30, zd - 0.1), 0.12, "Metal", up=(1, 0, 0))
    span(part, x0 - 0.10, x1 + 0.10, y0 - 0.10, y1 + 0.10, zd - 0.16, zd, "Livery2")
    span(part, x0 - 0.12, x1 + 0.12, y0 - 0.12, y0 - 0.08, zd - 0.40, zd + 0.02, "Livery")
    span(part, x0 - 0.12, x1 + 0.12, y1 + 0.08, y1 + 0.12, zd - 0.40, zd + 0.02, "Livery")
    for x, s in ((x0 - 0.10, -1), (x1 + 0.10, 1)):
        span(part, x - 0.02, x + 0.02, y0 - 0.12, y1 + 0.12, zd - 0.40, zd + 0.02, "Livery")
    for k in range(3):                          # os ventiladores: o difusor, as pás torcidas, o cubo e o eixo até o motor de fora
        cx = x0 + (k + 0.5) * w
        prof = [(4.45 - 0.62 * math.sin(math.pi * min(t / 0.55, 1.0) / 2) + (0.42 * ((t - 0.55) / 0.45) ** 1.5 if t > 0.55 else 0.0), zd + 2.9 * t) for t in (j / 12 for j in range(13))]
        part.lathe(prof, "GlossWhite", 80, offset=(cx, yc))
        part.lathe([(r - 0.07, z) for r, z in prof][::-1], "Livery2", 80, offset=(cx, yc))
        r1, z1 = prof[-1]
        solid_lathe(part, [(r1 - 0.07, z1), (r1 + 0.05, z1), (r1 + 0.05, z1 - 0.12), (r1 - 0.01, z1 - 0.12)][::-1], "GlossWhite", 80, (cx, yc))
        for j in range(12):                     # as nervuras do difusor
            an = TAU * j / 12
            for (ra, za), (rb, zz) in zip(prof[::3], prof[3::3]):
                part.beam((cx + ra * math.cos(an), yc + ra * math.sin(an), za), (cx + rb * math.cos(an), yc + rb * math.sin(an), zz), 0.07, "GlossWhite", height=0.09, up=(math.cos(an), math.sin(an), 0))
        part.lathe([(4.40, zd + 0.02), (0.0, zd + 0.02)], "Dark", 64, offset=(cx, yc))
        zf = zd + 1.55
        solid_lathe(part, [(0.55, zd + 0.02), (0.55, zd + 0.9), (0.40, zd + 1.0), (0.40, zf - 0.15), (0.70, zf - 0.15), (0.70, zf + 0.15), (0.45, zf + 0.35), (0.0, zf + 0.45)], "Metal", 36, (cx, yc))
        for j in range(8):
            an = TAU * j / 8 + 0.25 * k
            rows = []
            for q in range(7):
                rr = 0.62 + (3.62 - 0.62) * q / 6
                tw, ch = math.radians(34 - 20 * q / 6), 0.92 - 0.38 * q / 6
                rows.append([Matrix.Rotation(an, 4, "Z") @ Vector((rr, ch * u * math.cos(tw), ch * u * math.sin(tw) + 0.05 * (1 - (2 * u) ** 2))) + Vector((cx, yc, zf)) for u in (-0.5, -0.25, 0.0, 0.25, 0.5)])
            part.grid(rows, "Livery")
            part.grid([[p - UP * 0.035 for p in row] for row in rows][::-1], "Livery")
        ym = y0 + 1.0                           # o motor, no convés, e o eixo que entra no difusor
        part.tube((cx, yc - 0.40, zd + 0.62), (cx, ym + 0.45, zd + 0.62), 0.055, "GlossSilver", 16, caps=True)
        part.transformed(Matrix.Translation((cx, ym + 0.45, zd + 0.62)) @ Matrix.Rotation(math.radians(90), 4, "X"), lambda: solid_lathe(part, [(0.0, 0.0), (0.24, 0.0), (0.26, 0.04), (0.26, 0.72), (0.22, 0.80), (0.0, 0.80)], "Livery", 32))
        span(part, cx - 0.24, cx + 0.24, ym - 0.32, ym + 0.38, zd - 0.01, zd + 0.38, "Metal")
    o = 0.02                                    # o guarda-corpo do convés e a escada
    xl = x1 + 0.10
    ST.handrail(part, [(xl + 0.14, yc - 0.22, zd), (xl - o, yc - 0.62, zd), (xl - o, y0 - 0.06, zd), (x0 - 0.06, y0 - 0.06, zd), (x0 - 0.06, y1 + 0.06, zd), (xl - o, y1 + 0.06, zd), (xl - o, yc + 0.62, zd), (xl + 0.14, yc + 0.22, zd)], step=1.8)
    A.ladder(part, xl + 0.14, yc, D, zd, (1, 0))
    for z in (1.6, 4.4, 7.0):
        for q in (-0.22, 0.22):
            part.beam((xl + 0.14, yc + q, D + z), (x1 - 0.05, yc + q, D + z), 0.03, "Metal")
    # a água: duas bombas a levam da bacia ao prédio, e ela volta quente por cima, ao convés
    by = P.solid("Compressores")[3]
    for x in (-61.0, -57.0):
        ins, out = DP.pump_at(part, x, 88.6, D, -90, "Livery", r_out=0.10)
        pipe(part, [(x, y0 + 0.05, ins[0].z), ins[0]], 0.075, "Livery", flanges=False)
        N2.sleeve(part, (x, y0, ins[0].z), (0, -1, 0), 0.075)
        G.line_valve(part, Vector((x, 90.9, ins[0].z)), (0, 1, 0), 0.075)
        e = out[0]
        pipe(part, [e, (e.x, by - 0.05, e.z)], 0.10, "Livery", flanges=False)
        N2.sleeve(part, (e.x, by, e.z), (0, 1, 0), 0.10)
        N2.trestle(part, e.x, 85.6, "y", [(0.0, 0.10, e.z)])
    xr = -47.0
    pipe(part, [(xr, by - 0.05, D + 3.6), (xr, y0 - 0.62, D + 3.6), (xr, y0 - 0.62, zd + 0.55), (xr, y0 + 0.55, zd + 0.55), (xr, y0 + 0.55, zd - 0.05)], 0.20, "Accent", flanges=False, bend=1.8)
    N2.sleeve(part, (xr, by, D + 3.6), (0, 1, 0), 0.20)
    solid_lathe(part, [(0.40, zd - 0.01), (0.40, zd + 0.05), (0.19, zd + 0.05)], "Metal", 28, (xr, y0 + 0.55))
    N2.trestle(part, xr, 87.6, "y", [(0.0, 0.20, D + 3.6)])
    for z in (5.4, 7.2):
        part.box((xr, y0 - 0.32, D + z), (0.14, 0.60, 0.10), "Metal")
        part.tube((xr, y0 - 0.62, D + z - 0.05), (xr, y0 - 0.62, D + z + 0.05), 0.216, "Dark", 24, caps=True)


# --- Montagem --------------------------------------------------------------------------------------------------------------------------------------------

def yard(part):
    for i, (x, y, top) in enumerate(P.MASTS[2]):
        N2.lightning_pole(part, x, y, top, (-1.0, 0.0))
    for x, y, top in P.MASTS[3]:
        N2.lightning_pole(part, x, y, top, (0.0, 1.0) if y > 60 else (0.0, -1.0), 0.86, 0.26, 9)
    N1.light_masts(part)
    for x, y, t in ((12.0, 92.0, (-14, 66, 10)), (62.0, 104.0, (84, 64, 12)), (-68.0, 34.0, (-50, 60, 4)), (118.0, 40.0, (84, 64, 8)), (70.0, -36.0, (94, -8, 5))):
        G.flood_mast(part, x, y, 18.0, t, 2, 4)
    from build_support import hydrant  # noqa: PLC0415
    for x, y in ((-34.0, 40.0), (12.0, 46.0), (56.0, 50.0), (104.0, 44.0), (70.5, -4.0), (-26.0, 96.0)):
        hydrant(part, x, y)
    for x, y, a in ((60.6, 74.0, 20), (60.6, 54.0, 160)):       # canhões de espuma, virados para os tanques grandes
        H.monitor(part, x, y, a)
    E.substation_yard(part, P.solid("Subestacao"), 1)


def build(part):
    N.END[0] = XE
    try:
        N.station(part, solar_canopy, fuel_end=P.solid("Querosene")[0] - 0.33)
        N.oxygen(part)
        screen(part)
        vault(part)
        N.gases(part)
        pump_house(part)
        N.firewater(part)
        bridge(part)
        tanks(part)
        flare(part)
        subcooling(part)
        cold_box(part)
        purifiers(part)
        compressors(part)
        cooling(part)
        TS.ops_center(part, P.solid("Controle"))
        yard(part)
    finally:
        N.END[0] = 62.0
