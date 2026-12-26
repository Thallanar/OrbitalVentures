"""Peças comuns da fazenda solar e do parque eólico: placas, inversores, baterias, transformadores, o contêiner de campanha, as salas
de controle e as telas de geração. Os objetos em volta da origem local têm o piso em z = 0 e a frente em +X, e vão para o lugar por `put`.
"""

import math

from mathutils import Matrix, Vector

import build_support as SP
import props as R
import truck
from hangar_params import DECK_Z as D
from lab_props import solid_lathe
from build_mission import shrub
from build_teststand import span

TAU = 2 * math.pi
FL = D + 0.15
put = R.put
ALONG_X = Matrix.Rotation(math.radians(90), 4, "Y")     # leva o +Z do torno para +X


def outward(part, n0, center):
    """Vira para fora as faces criadas desde `n0`; `center(p)` dá o ponto do miolo mais perto de p."""
    part.bm.faces.ensure_lookup_table()
    for f in part.bm.faces[n0:]:
        f.normal_update()
        c = f.calc_center_median()
        if f.normal.dot(c - Vector(center(c))) < 0:
            f.normal_flip()


def loft(part, rings, slot, caps=True, smooth=True):
    """Casca fechada por anéis [(x, y, z), ...] de mesmo número de pontos, da frente para trás."""
    n0 = len(part.bm.faces)
    part.grid([list(r) + [r[0]] for r in rings], slot, smooth=smooth)
    mids = [sum((Vector(p) for p in r), Vector()) / len(r) for r in rings]
    outward(part, n0, lambda c: min(mids, key=lambda m: (m - c).length))
    if caps:
        for r, way in ((rings[0], mids[0] - mids[1]), (rings[-1], mids[-1] - mids[-2])):
            part.quad(r, slot, normal=way)


def box_ring(x, hy, z0, z1, r, seg=5):
    """Anel retangular de cantos redondos no plano x."""
    pts = []
    for k, (sy, sz) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        for j in range(seg + 1):
            a = math.pi / 2 * (k + j / seg)
            cz = z1 - r if sz > 0 else z0 + r
            pts.append((x, sy * (hy - r) + r * math.cos(a), cz + r * math.sin(a)))
    return pts


# --- Placas -------------------------------------------------------------------------------------------------------------------

def module(part, m, w, l, kind, rng):
    """Uma placa de `w` × `l` no plano XY de `m` (w em X, l em Y), com as células para +Z. Tipos: poly (policristalina, com o fundo branco
    entre as células), mono (preta, de meias células) e bifacial (vidro nas duas faces)."""
    def make():
        t = 0.035
        edge = "Metal" if kind != "mono" else "Dark"
        for s in (-1, 1):
            part.box((s * (w / 2 - 0.012), 0, 0), (0.024, l, t), edge)
            part.box((0, s * (l / 2 - 0.012), 0), (w - 0.048, 0.024, t), edge)
        back = "Body" if kind == "poly" else "Dark"
        a, b = w / 2 - 0.02, l / 2 - 0.02
        part.quad([(-a, -b, 0.010), (a, -b, 0.010), (a, b, 0.010), (-a, b, 0.010)], back, normal=(0, 0, 1))
        part.quad([(-a, -b, 0.004), (a, -b, 0.004), (a, b, 0.004), (-a, b, 0.004)], back if kind != "mono" else "Body", normal=(0, 0, -1))
        nx, ny = (6, 10) if kind == "poly" else (6, 24)
        mid = 0.0 if kind == "poly" else 0.022      # a emenda do meio das placas de meias células
        g = 0.006 if kind == "poly" else 0.0025
        cw, cl = (w - 0.07) / nx, (l - 0.09 - mid) / ny
        tone = rng.random()
        for z, up in ((0.0135, 1),) + (((0.0005, -1),) if kind == "bifacial" else ()):
            for i in range(nx):
                for j in range(ny):
                    x = -(w - 0.07) / 2 + cw * (i + 0.5)
                    y = -(l - 0.09) / 2 + cl * (j + 0.5) + (mid if j >= ny // 2 else 0.0)
                    hx, hy, c = cw / 2 - g, cl / 2 - g, 0.0 if kind == "poly" else min(cw, cl) * 0.09
                    q = [(x - hx, y - hy + c, z), (x - hx + c, y - hy, z), (x + hx - c, y - hy, z), (x + hx, y - hy + c, z), (x + hx, y + hy - c, z), (x + hx - c, y + hy, z),
                         (x - hx + c, y + hy, z), (x - hx, y + hy - c, z)] if c else [(x - hx, y - hy, z), (x + hx, y - hy, z), (x + hx, y + hy, z), (x - hx, y + hy, z)]
                    part.quad(q, "Solar", normal=(0, 0, up), panel=rng.random() if kind == "poly" else tone)
            for i in range(nx):                 # os fios de prata
                for q in ((-0.22, 0.22) if kind == "poly" else (0.0,)):
                    x = -(w - 0.07) / 2 + cw * (i + 0.5 + q)
                    e = 0.0012
                    part.quad([(x - e, -b + 0.03, z + up * 0.0015), (x + e, -b + 0.03, z + up * 0.0015), (x + e, b - 0.03, z + up * 0.0015), (x - e, b - 0.03, z + up * 0.0015)], "Metal", normal=(0, 0, up))
        for x in ((0.0,) if kind == "poly" else (-0.22, 0.0, 0.22)):      # as caixas de ligação, atrás
            part.box((x, 0.36 * l if kind == "poly" else 0.0, -0.008), (0.10, 0.05, 0.022), "Dark")
    part.transformed(m, make)


# --- Elétrica -----------------------------------------------------------------------------------------------------------------

def fan(part, x, y, z, r, slot="Dark"):
    """Ventilador de teto: o anel, as pás e a grade."""
    solid_lathe(part, [(r, z), (r, z + 0.14), (r * 0.90, z + 0.14), (r * 0.90, z + 0.03), (0.0, z + 0.03)], slot, 32, (x, y))
    part.lathe([(r * 0.24, z + 0.03), (r * 0.24, z + 0.10), (0.0, z + 0.11)], "Metal", 20, offset=(x, y))
    for k in range(7):
        m = Matrix.Translation((x, y, z + 0.075)) @ Matrix.Rotation(TAU * k / 7, 4, "Z") @ Matrix.Translation((r * 0.55, 0, 0)) @ Matrix.Rotation(0.45, 4, "X")
        part.box_matrix(m @ Matrix.Diagonal((r * 0.62, r * 0.28, 0.010, 1)), "Metal")
    for k in range(1, 4):
        q = r * 0.9 * k / 3.2
        part.lathe([(q, z + 0.135), (q + 0.012, z + 0.145), (q, z + 0.150)], "Metal", 28, offset=(x, y))


def louver(part, xf, y0, y1, z0, z1, n, slot="Dark"):
    """Veneziana na face +X, com as lâminas inclinadas."""
    span(part, xf - 0.01, xf + 0.004, y0, y1, z0, z1, "Dark")
    for k in range(n):
        z = z0 + (z1 - z0) * (k + 0.5) / n
        h = (z1 - z0) / n
        part.quad([(xf + 0.004, y0, z + h * 0.4), (xf + 0.004, y1, z + h * 0.4), (xf + 0.035, y1, z - h * 0.35), (xf + 0.035, y0, z - h * 0.35)], slot, normal=(1, 0, 0.6))
    for y in (y0, y1):
        span(part, xf - 0.01, xf + 0.04, y - 0.02, y + 0.02, z0 - 0.02, z1 + 0.02, slot)
    for z in (z0, z1):
        span(part, xf - 0.01, xf + 0.04, y0, y1, z - 0.02, z + 0.02, slot)


def inverter(part, w=2.8, slot="Body"):
    """Armário de inversor central: portas com venezianas, a tela, os ventiladores no teto e a faixa da empresa."""
    span(part, -0.75, 0.75, -w / 2 - 0.1, w / 2 + 0.1, 0.0, 0.16, "Concrete")
    R.rounded(part, 0, 0, 0.62, w / 2, 0.04, 0.16, 2.36, slot, bevel=0.03)
    n = max(2, round(w / 0.95))
    for k in range(n):
        y0, y1 = -w / 2 + w * k / n + 0.04, -w / 2 + w * (k + 1) / n - 0.04
        for s in (1, -1):
            part.transformed(Matrix.Rotation(0 if s > 0 else math.pi, 4, "Z"), lambda: (
                span(part, 0.62, 0.645, y0, y1, 0.26, 2.22, slot), louver(part, 0.645, y0 + 0.12, y1 - 0.12, 0.40, 0.95, 8, "Livery2"),
                louver(part, 0.645, y0 + 0.12, y1 - 0.12, 1.75, 2.10, 5, "Livery2"), part.box((0.67, y1 - 0.09, 1.25), (0.05, 0.035, 0.24), "Metal")))
        fan(part, 0, (y0 + y1) / 2, 2.36, 0.34)
    span(part, 0.646, 0.652, -w / 2 + 0.04, w / 2 - 0.04, 1.02, 1.10, "Livery")
    yc = -w / 2 + w / n / 2
    span(part, 0.645, 0.665, yc - 0.17, yc + 0.17, 1.38, 1.62, "Dark")
    part.box((0.667, yc, 1.50), (0.006, 0.28, 0.18), "ScreenLine")
    warning(part, 0.654, yc + 0.95 if n > 1 else yc, 1.52)


def warning(part, x, y, z, h=0.22):
    """O triângulo de risco elétrico, na face +X."""
    for k, (s, slot) in enumerate(((1.0, "Dark"), (0.80, "SignYellow"))):
        part.quad([(x + k * 0.002, y - h * 0.58 * s, z - h * 0.33 * s), (x + k * 0.002, y + h * 0.58 * s, z - h * 0.33 * s), (x + k * 0.002, y, z + h * 0.67 * s)], slot, normal=(1, 0, 0))
    for q in (((0.012, 0.34), (-0.16, 0.0), (-0.02, 0.0)), ((0.16, 0.06), (-0.012, -0.28), (0.02, 0.06))):
        part.quad([(x + 0.005, y + a * h, z + b * h) for a, b in q], "Dark", normal=(1, 0, 0))


def unit_transformer(part, slot="Livery2"):
    """Transformador compacto de pedestal: o tanque, as aletas dos dois lados, a caixa dos cabos e a bacia."""
    span(part, -1.6, 1.6, -1.6, 1.6, 0.0, 0.14, "Concrete")
    for a in (-1, 1):
        span(part, a * 1.6 - 0.08, a * 1.6 + 0.08, -1.68, 1.68, 0.0, 0.34, "Concrete")
        span(part, -1.6, 1.6, a * 1.6 - 0.08, a * 1.6 + 0.08, 0.0, 0.34, "Concrete")
    R.rounded(part, 0, 0, 0.72, 0.62, 0.06, 0.26, 1.80, slot, bevel=0.03)
    span(part, -0.78, 0.78, -0.68, 0.68, 1.76, 1.84, slot)
    for s in (-1, 1):
        for k in range(15):
            part.box((-0.63 + k * 0.09, s * 0.82, 1.02), (0.022, 0.40, 1.15), slot)
        for z in (0.50, 1.55):
            part.tube((-0.66, s * 0.80, z), (0.66, s * 0.80, z), 0.028, slot, 10, caps=True)
    R.rounded(part, 0.96, 0, 0.24, 0.56, 0.03, 0.20, 1.60, "Body", bevel=0.02)
    span(part, 1.20, 1.215, -0.50, -0.02, 0.28, 1.50, "Body")
    span(part, 1.20, 1.215, 0.02, 0.50, 0.28, 1.50, "Body")
    part.box((1.235, 0.06, 0.9), (0.04, 0.03, 0.18), "Metal")
    warning(part, 1.218, -0.26, 1.15)
    for k in range(3):
        SP.insulator(part, (-0.35, (k - 1) * 0.40, 1.82), (-0.35, (k - 1) * 0.40, 2.35), 0.085)
        part.tube((-0.35, (k - 1) * 0.40, 2.33), (-0.35, (k - 1) * 0.40, 2.45), 0.02, "GlossSilver", 8, caps=True)
    part.tube((0.35, 0.30, 1.84), (0.35, 0.30, 2.05), 0.06, "Metal", 14, caps=True)


def battery(part, modern=True, L=6.1, band="Livery"):
    """Contêiner de baterias: portas nos dois lados, ventiladores no teto, a luz de estado e os extintores. O comprimento corre em X."""
    hx, hy, h = L / 2, 1.22, 2.75
    for s in (-1, 1):
        span(part, s * (hx - 0.9) - 0.25, s * (hx - 0.9) + 0.25, -1.35, 1.35, 0.0, 0.25, "Concrete")
    slot = "GlossWhite" if modern else "Body"
    R.rounded(part, 0, 0, hx, hy, 0.06, 0.25, h, slot, bevel=0.05)
    n = round(L / 1.0)
    w = (L - 0.16) / n
    for s in (-1, 1):
        def side():
            for k in range(n):                  # cada porta, na face +X local, levada para a lateral
                a, b = -L / 2 + 0.08 + w * k + 0.02, -L / 2 + 0.08 + w * (k + 1) - 0.02
                span(part, hy, hy + 0.03, a, b, 0.42, 2.58, slot)
                louver(part, hy + 0.03, a + 0.10, b - 0.10, 0.55, 1.35, 10, "Livery2")
                span(part, hy + 0.03, hy + 0.037, a, b, 1.98, 2.10, band)
                part.box((hy + 0.05, b - 0.07, 1.62), (0.04, 0.03, 0.26), "Metal")
                for z in (0.6, 1.5, 2.4):
                    part.tube((hy + 0.035, a + 0.01, z - 0.05), (hy + 0.035, a + 0.01, z + 0.05), 0.016, "Metal", 8, caps=True)
            span(part, hy + 0.03, hy + 0.04, -L / 2 + 0.14, L / 2 - 0.14, 2.40, 2.43, "ScreenLine" if modern else "Accent")
        part.transformed(Matrix.Rotation(math.radians(90 * s), 4, "Z"), side)
    for k in range(3 if L > 5 else 2):
        fan(part, (k - 1) * L * 0.30 if L > 5 else (k - 0.5) * L * 0.45, 0, h, 0.50)
    span(part, hx, hx + 0.03, -0.95, 0.95, 0.45, 2.55, slot)
    warning(part, hx + 0.034, 0.45, 1.75, 0.34)
    for k in range(2):
        part.tube((hx + 0.10, -0.60 + k * 0.2, 0.55), (hx + 0.10, -0.60 + k * 0.2, 1.15), 0.07, "GlossRed", 16, caps=True)


def trench(part, pts, w=0.5):
    """Canaleta de cabos no piso, com as tampas de concreto, por trechos retos em X ou em Y."""
    for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
        along = abs(xb - xa) > abs(yb - ya)
        a, b = sorted((xa, xb) if along else (ya, yb))
        n = max(1, round((b - a) / 0.8))
        for k in range(n):
            p, q = a + (b - a) * k / n + 0.012, a + (b - a) * (k + 1) / n - 0.012
            box = (p, q, ya - w / 2, ya + w / 2) if along else (xa - w / 2, xa + w / 2, p, q)
            span(part, *box, D, D + 0.05 + 0.002 * (k % 2), "Livery2" if k % 9 == 8 else "Concrete")


def met_station(part, h=4.0, slot="Body"):
    """Estação solarimétrica e de vento: o anemômetro de conchas, o cata-vento, os medidores de radiação e a caixa."""
    part.lathe([(0.22, 0.0), (0.22, 0.05), (0.06, 0.07), (0.05, h)], "Metal", 14)
    part.beam((-0.9, 0, h - 0.5), (0.9, 0, h - 0.5), 0.05, "Metal")
    for x in (-0.85, -0.45):                    # radiômetros de cúpula
        part.lathe([(0.10, h - 0.47), (0.10, h - 0.40), (0.06, h - 0.39), (0.045, h - 0.35), (0.0, h - 0.33)], slot, 18, offset=(x, 0))
    part.tube((0, 0, h), (0, 0, h + 0.25), 0.02, "Dark", 8)
    for k in range(3):
        a = TAU * k / 3
        c, s = math.cos(a), math.sin(a)
        part.tube((0, 0, h + 0.24), (0.20 * c, 0.20 * s, h + 0.24), 0.008, "Dark", 6)
        part.transformed(Matrix.Translation((0.22 * c, 0.22 * s, h + 0.24)) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Rotation(math.radians(90), 4, "X"),
                         lambda: part.lathe([(0.0, -0.05), (0.035, -0.035), (0.05, 0.0)], "Dark", 12))
    part.tube((0.85, 0, h - 0.5), (0.85, 0, h - 0.1), 0.015, "Dark", 8)
    part.beam((0.60, 0, h - 0.1), (1.15, 0, h - 0.1), 0.02, "Dark")
    part.quad([(0.50, 0, h - 0.22), (0.72, 0, h - 0.14), (0.72, 0, h - 0.06), (0.50, 0, h + 0.02)], "Accent", normal=(0, 1, 0))
    part.quad([(0.50, -0.004, h - 0.22), (0.72, -0.004, h - 0.14), (0.72, -0.004, h - 0.06), (0.50, -0.004, h + 0.02)], "Accent", normal=(0, -1, 0))
    R.rounded(part, 0.16, 0, 0.11, 0.18, 0.02, 1.2, 1.75, slot, bevel=0.015)
    part.transformed(Matrix.Translation((0.30, 0, 2.2)) @ Matrix.Rotation(math.radians(30), 4, "Y"), lambda: (part.box((0, 0, 0), (0.5, 0.4, 0.025), "Metal"), part.quad([(-0.23, -0.18, 0.014), (0.23, -0.18, 0.014), (0.23, 0.18, 0.014), (-0.23, 0.18, 0.014)], "Solar", normal=(0, 0, 1))))


def substation_yard(part, solid, units=1, wall=True):
    """O pátio do transformador que leva a energia para a rede da base: brita, cerca com portão, o transformador, o pórtico de saída e os
    para-raios de linha."""
    x0, x1, y0, y1 = solid
    part.quad([(x0, y0, D + 0.01), (x1, y0, D + 0.01), (x1, y1, D + 0.01), (x0, y1, D + 0.01)], "Stone", normal=(0, 0, 1), panel=0.25)
    gate = (y0 + y1) / 2
    for p, q in (((x0, y0), (x1, y0)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0)), ((x1, y0), (x1, gate - 2.2)), ((x1, gate + 2.2), (x1, y1))):
        SP.fence(part, p, q)
    for s in (-1, 1):                           # os batentes do portão, aberto
        part.tube((x1, gate + s * 2.2, D), (x1, gate + s * 2.2, D + 2.9), 0.06, "Accent", 12, caps=True)
    n = units
    for k in range(n):
        yc = gate + (k - (n - 1) / 2) * 11.4
        xc = x0 + (x1 - x0) * 0.50
        tips = []
        part.transformed(Matrix.Translation((xc - 9.4, yc, 0)), lambda: tips.extend(SP.power_transformer(part, 0.0, bus=False)))
        tips = [t + Vector((xc - 9.4, yc, 0)) for t in tips]
        xg = x0 + 1.4                           # o pórtico de saída
        for s in (-1, 1):
            part.box((xg, yc + s * 3.9, D + 0.2), (0.9, 0.9, 0.4), "Concrete")
            SP.lattice(part, (xg, yc + s * 3.9, D + 0.35), (xg, yc + s * 3.9, D + 8.6), 0.55, 0.07, 9, w1=0.40)
        SP.lattice(part, (xg, yc - 4.2, D + 8.3), (xg, yc + 4.2, D + 8.3), 0.45, 0.06, 10)
        for j, t in enumerate(tips):
            a = Vector((xg, yc + (j - 1) * 2.3, D + 8.05))
            b = a + Vector((0.25, 0, -1.2))
            SP.insulator(part, a, b, 0.13)
            SP.wire(part, b, t, 0.35)
            px, py = xg + 1.3, yc + (j - 1) * 2.3     # para-raios de linha
            part.tube((px, py, D), (px, py, D + 2.3), 0.07, "Metal", 12)
            part.box((px, py, D + 0.1), (0.5, 0.5, 0.2), "Concrete")
            SP.insulator(part, (px, py, D + 2.3), (px, py, D + 3.6), 0.12)
            part.lathe([(0.20, D + 3.62), (0.22, D + 3.66), (0.20, D + 3.70)], "Metal", 20, offset=(px, py))
            part.tube((px, py, D + 3.52), (px, py, D + 3.66), 0.10, "Metal", 18, caps=True)          # a tampa, de onde sai o cabo
            for q in (0.0, math.pi / 2):        # as travessas que seguram o anel
                part.box((px, py, D + 3.655), (0.42, 0.03, 0.02), "Metal", rotation_z=q)
            part.tube((px, py, D + 3.64), b, 0.016, "Metal", 6)
    if wall and n > 1:
        ym = gate
        span(part, x0 + 4.0, x1 - 4.0, ym - 0.2, ym + 0.2, D, D + 6.2, "Concrete")


# --- Telas de geração ---------------------------------------------------------------------------------------------------------

class _Curved:
    """Os traços de `props`, cortados em pedaços curtos: numa tela curva, um traço comprido seria uma corda à frente da tela."""
    STEP = 0.35

    @classmethod
    def line(cls, part, f, pts, width, slot, off=0.004):
        fine = [pts[0]]
        for (ua, va), (ub, vb) in zip(pts, pts[1:]):
            n = max(1, math.ceil(abs(ub - ua) / cls.STEP))
            fine += [(ua + (ub - ua) * k / n, va + (vb - va) * k / n) for k in range(1, n + 1)]
        R.line(part, f, fine, width, slot, off)

    @classmethod
    def rect(cls, part, f, u0, u1, v0, v1, slot, off=0.004):
        n = max(1, math.ceil(abs(u1 - u0) / cls.STEP))
        for k in range(n):
            R.rect(part, f, u0 + (u1 - u0) * k / n, u0 + (u1 - u0) * (k + 1) / n, v0, v1, slot, off)


def power_screen(part, f, u0, u1, v0, v1, kind, rng, curved=False):
    """Tela acesa. Tipos: day (a curva da geração do dia), wind (a potência contra o vento), field (as fileiras), park (as turbinas),
    flow (da usina à base, passando pelas baterias); os outros são os de `props.screen`."""
    if kind not in ("day", "wind", "field", "park", "flow"):
        return R.screen(part, f, u0, u1, v0, v1, kind, rng)
    G = _Curved if curved else R
    G.rect(part, f, u0, u1, v0, v1, "Screen", 0.0)
    W, H = u1 - u0, v1 - v0
    U, V = (lambda t: u0 + W * t), (lambda t: v0 + H * t)
    w = H * 0.012
    if kind in ("day", "wind"):
        for k in range(1, 5):
            G.line(part, f, [(U(0.07), V(0.12 + 0.17 * k)), (U(0.95), V(0.12 + 0.17 * k))], w * 0.35, "ScreenLine")
        G.line(part, f, [(U(0.07), V(0.92)), (U(0.07), V(0.12)), (U(0.95), V(0.12))], w * 0.8, "ScreenLine")
        if kind == "day":
            g = lambda t: max(0.0, math.sin(math.pi * (t - 0.12) / 0.76)) ** 1.3  # noqa: E731
            for k in range(40):                 # a energia já gerada, em barras, até a hora de agora
                t = (k + 0.5) / 40
                dip = 0.55 if k in (17, 18) else 0.9 if k == 19 else 1.0
                if t < 0.62 and g(t) > 0.01:
                    G.rect(part, f, U(0.07 + 0.88 * t - 0.008), U(0.07 + 0.88 * t + 0.008), V(0.125), V(0.125 + 0.70 * g(t) * dip), "ScreenWarm")
            curve = g
        else:
            curve = lambda t: min(1.0, max(0.0, (t - 0.12) / 0.38)) ** 2.2 * (t < 0.92)  # noqa: E731
            for _ in range(90):
                t = rng.uniform(0.14, 0.9)
                v = min(1.0, max(0.0, curve(t) + rng.gauss(0, 0.03)))
                G.rect(part, f, U(0.07 + 0.88 * t) - w * 0.7, U(0.07 + 0.88 * t) + w * 0.7, V(0.12 + 0.72 * v) - w * 0.7, V(0.12 + 0.72 * v) + w * 0.7, "ScreenWarm", 0.007)
        G.line(part, f, [(U(0.07 + 0.88 * k / 48), V(0.125 + 0.72 * curve(k / 48))) for k in range(49)], w * 1.3, "ScreenLine", 0.009)
    elif kind == "field":
        for i in range(14):
            for j in range(3):
                slot = "ScreenWarm" if (i, j) in ((4, 1), (11, 2)) else "ScreenLine"
                G.rect(part, f, U(0.06 + i * 0.065), U(0.06 + i * 0.065 + 0.034), V(0.08 + j * 0.30), V(0.08 + j * 0.30 + 0.25), slot)
    elif kind == "park":
        for k, (a, b, s) in enumerate(((0.18, 0.40, 1.0), (0.42, 0.30, 1.25), (0.68, 0.42, 0.95), (0.87, 0.34, 0.8))):
            c, d, r = U(a), V(b + 0.22 * s), H * 0.20 * s
            G.line(part, f, [(c, V(0.10)), (c, d)], w * 1.6, "ScreenLine")
            for q in range(3):
                g = TAU * q / 3 + k * 0.7 + 0.3
                G.line(part, f, [(c, d), (c + r * math.cos(g), d + r * math.sin(g))], w * 1.9, "ScreenWarm" if k == 1 else "ScreenLine", 0.007)
        G.line(part, f, [(U(0.04), V(0.10)), (U(0.96), V(0.10))], w, "ScreenLine")
    else:
        boxes = ((0.06, 0.60), (0.06, 0.16), (0.40, 0.38), (0.74, 0.60), (0.74, 0.16))
        for k, (a, b) in enumerate(boxes):
            s = "ScreenWarm" if k == 2 else "ScreenLine"
            G.line(part, f, [(U(a), V(b)), (U(a + 0.20), V(b)), (U(a + 0.20), V(b + 0.24)), (U(a), V(b + 0.24)), (U(a), V(b))], w, s)
            G.rect(part, f, U(a + 0.03), U(a + 0.03 + 0.14 * (0.9, 0.5, 0.7, 0.8, 0.35)[k]), V(b + 0.06), V(b + 0.11), s)
        for p in (((0.26, 0.72), (0.33, 0.72), (0.33, 0.52), (0.40, 0.52)), ((0.26, 0.28), (0.33, 0.28), (0.33, 0.48), (0.40, 0.48)),
                  ((0.60, 0.52), (0.67, 0.52), (0.67, 0.72), (0.74, 0.72)), ((0.60, 0.48), (0.67, 0.48), (0.67, 0.28), (0.74, 0.28))):
            G.line(part, f, [(U(a), V(b)) for a, b in p], w * 1.2, "ScreenWarm")


# --- Contêiner de campanha (nível 1) ---------------------------------------------------------------------------------------------

def field_container(part, rng, kinds, title):
    """Contêiner de 6,06 m ao longo de Y, aberto para +X, com os inversores e as baterias à vista. Origem no chão, no meio da face +X."""
    L, W, h = 6.06, 2.44, 2.59
    zb = 0.18
    for y in (-L / 2 + 0.4, L / 2 - 0.4):
        span(part, -W, 0.0, y - 0.25, y + 0.25, 0.0, zb, "Concrete")
    for y in (-L / 2, L / 2):                    # cantoneiras e travessas
        for x in (-W, 0.0):
            span(part, x - 0.08 if x == 0 else x, x if x == 0 else x + 0.08, y - 0.08 if y > 0 else y, y if y > 0 else y + 0.08, zb, zb + h, "Livery")
    for z in (zb, zb + h - 0.12):
        for x in (-W, -0.10):
            span(part, x, x + 0.10, -L / 2, L / 2, z, z + 0.12, "Livery")
        for y in (-L / 2, L / 2 - 0.10):
            span(part, -W, 0.0, y, y + 0.10, z, z + 0.12, "Livery")

    def sheet(a, b, n, out):
        """Chapa corrugada entre dois cantos, com as duas faces."""
        a, b, out = Vector(a), Vector(b), Vector(out)
        pts = []
        for k in range(n):
            for t, d in ((0.0, 0.0), (0.30, 0.0), (0.45, 1.0), (0.85, 1.0)):
                pts.append(a.lerp(b, (k + t) / n) - out * 0.036 * d)
        pts.append(b)
        for p, q in zip(pts, pts[1:]):
            side = (q - p).normalized()
            nrm = Vector((side.y, -side.x, 0))
            nrm = nrm if nrm.dot(out) > 0 else -nrm
            quad = [p, q, q + Vector((0, 0, h - 0.24)), p + Vector((0, 0, h - 0.24))]
            part.quad(quad, "Livery", normal=nrm)
            part.quad([v - out * 0.012 for v in quad], "Body", normal=-nrm)
    z = zb + 0.12
    sheet((-W + 0.02, -L / 2, z), (-W + 0.02, L / 2, z), 21, (-1, 0, 0))
    for s in (-1, 1):
        sheet((-W, s * (L / 2 - 0.02), z), (0.0, s * (L / 2 - 0.02), z), 8, (0, s, 0))
    sheet((-0.02, -L / 2 + 0.08, z), (-0.02, -L / 2 + 0.9, z), 3, (1, 0, 0))
    span(part, -W + 0.08, -0.09, -L / 2 + 0.05, L / 2 - 0.05, zb + 0.06, zb + 0.14, "Wood")
    span(part, -W, 0.0, -L / 2, L / 2, zb + h - 0.03, zb + h, "Livery")
    span(part, -W + 0.1, -0.1, -L / 2 + 0.1, L / 2 - 0.1, zb + h - 0.14, zb + h - 0.12, "Body")
    floor = zb + 0.14
    for k in range(3):                          # os inversores na parede do fundo
        y = -1.55 + k * 1.0
        R.rounded(part, -W + 0.24, y, 0.14, 0.33, 0.03, floor + 0.95, floor + 1.75, ("Body", "Accent", "Body")[k], bevel=0.02)
        part.box((-W + 0.385, y, floor + 1.52), (0.008, 0.30, 0.12), "ScreenLine" if k != 1 else "ScreenWarm")
        for j in range(10):
            part.box((-W + 0.39, y - 0.24 + j * 0.053, floor + 1.18), (0.03, 0.012, 0.30), "Livery2")
        for dy in (-0.12, 0.0, 0.12):
            part.sweep([(-W + 0.22, y + dy, floor + 0.96), (-W + 0.20, y + dy, floor + 0.6), (-W + 0.14, y + dy * 2, floor + 0.35), (-W + 0.13, y + dy * 2, floor + 0.02)], [0.014] * 4, ("Dark", "GlossRed", "Dark")[round(dy / 0.12) + 1], sides=7)
    for r in range(2):                          # a estante de baterias
        span(part, -W + 0.12, -W + 0.72, 1.15, 2.85, floor + 0.30 + r * 0.75, floor + 0.34 + r * 0.75, "Metal")
        for k in range(6):
            y = 1.32 + k * 0.27
            span(part, -W + 0.18, -W + 0.66, y - 0.11, y + 0.11, floor + 0.34 + r * 0.75, floor + 0.72 + r * 0.75, "Livery2" if r else "Dark")
            for s in (-1, 1):
                part.tube((-W + 0.42 + s * 0.14, y, floor + 0.72 + r * 0.75), (-W + 0.42 + s * 0.14, y, floor + 0.76 + r * 0.75), 0.018, "GlossRed" if s > 0 else "Metal", 10, caps=True)
            if k < 5:
                part.sweep([(-W + 0.56, y, floor + 0.77 + r * 0.75), (-W + 0.5, y + 0.13, floor + 0.84 + r * 0.75), (-W + 0.28, y + 0.27, floor + 0.77 + r * 0.75)], [0.012] * 3, "Dark", sides=6)
    for x in (-W + 0.12, -W + 0.70):
        for y in (1.15, 2.85):
            span(part, x - 0.02, x + 0.02, y - 0.02, y + 0.02, floor, floor + 1.5, "Metal")
    put(part, -0.95, 1.95, floor, 180, lambda: R.folding_chair(part, "Accent"))
    put(part, -1.05, -0.2, floor, 0, lambda: (R.folding_table(part, 1.7), R.mug(part, 0.1, -0.45, 0.74, "Accent")))
    for k, kind in enumerate(kinds):
        put(part, -1.15, -0.62 + k * 0.72, floor + 0.74, 0, lambda: (part.box((-0.02, 0, 0.17), (0.03, 0.50, 0.32), "Dark"), power_screen(part, R.flat(-0.002, 0.02), -0.23, 0.23, 0.01, 0.29, kind, rng), part.box((0.17, 0, 0.012), (0.15, 0.36, 0.02), "Dark")))
    for y in (-1.0, 1.6):
        span(part, -1.35, -1.20, y - 0.6, y + 0.6, zb + h - 0.19, zb + h - 0.14, "LightPanel")
    R.sign(part, title, 0.012, 0.65, zb + h + 0.30, 0.42, "Body", depth=0.04)
    span(part, -0.03, 0.0, -1.35, 2.65, zb + h + 0.02, zb + h + 0.58, "Dark")
    for y in (-1.2, 2.5):
        part.beam((-0.04, y, zb + h + 0.45), (-0.65, y, zb + h), 0.04, "Metal")
    span(part, 0.0, 0.85, -1.9, 2.95, 0.0, 0.12, "Wood")
    span(part, 0.0, 0.42, -1.9, 2.95, 0.12, 0.24, "Wood")
    R.rounded(part, -W - 0.30, -1.6, 0.24, 0.42, 0.04, zb + 1.5, zb + 2.15, "Body", bevel=0.02)      # ar-condicionado
    part.transformed(Matrix.Translation((-W - 0.54, -1.6, zb + 1.83)) @ Matrix.Rotation(math.radians(-90), 4, "Y"), lambda: solid_lathe(part, [(0.26, 0.0), (0.26, 0.02), (0.22, 0.02), (0.0, 0.012)], "Dark", 28))


# --- Casa de controle (nível 2) e pavilhão (nível 3) --------------------------------------------------------------------------------

def control_house(part, rng, solid, title, wall_kinds):
    """Prédio baixo de concreto e vidro: a sala com o telão e duas filas de postos, a casa de equipamentos atrás e o ar-condicionado."""
    x0, x1, y0, y1 = solid
    h = 4.6
    top = FL + h
    xb = x0 + 3.6
    span(part, x0, x1 + 0.9, y0, y1, D, FL, "Concrete")
    span(part, x0, xb, y0, y1, FL, top, "Concrete")
    for k in range(9):                          # fundos e lados: placas com juntas e venezianas
        y = y0 + (y1 - y0) * (k + 0.5) / 9
        span(part, x0 - 0.10, x0, y - (y1 - y0) / 18 + 0.04, y + (y1 - y0) / 18 - 0.04, FL + 0.1, top - 0.1, "Body" if k % 2 else "Livery2")
    for y, s in ((y0, -1), (y1, 1)):
        span(part, xb, x1, y, y - s * 0.30, FL, top, "Concrete")
        for k in range(6):
            a = x0 + (x1 - x0) * k / 6 + 0.05
            span(part, a, a + (x1 - x0) / 6 - 0.10, y, y + s * 0.08, FL + 0.1, top - 0.1, "Body")
        part.transformed(truck.along_y((x0 + xb) / 2, y + s * 0.08, FL + 1.1, s), lambda: part.box((0, 0, 0.03), (1.1, 2.1, 0.06), "Livery"))
    span(part, xb, xb + 0.06, y0 + 0.3, y1 - 0.3, FL, top, "Livery2")
    span(part, xb, x1 - 0.2, y0 + 0.3, y1 - 0.3, FL, FL + 0.02, "Livery2")
    for k in range(1, 10):
        y = y0 + 0.3 + (y1 - y0 - 0.6) * k / 10
        span(part, xb + 0.06, x1 - 0.2, y - 0.006, y + 0.006, FL + 0.02, FL + 0.023, "Dark")
    span(part, x0 - 0.5, x1 + 1.9, y0 - 0.5, y1 + 0.5, top, top + 0.40, "Concrete")
    span(part, x1 + 1.9, x1 + 1.98, y0 - 0.55, y1 + 0.55, top - 0.04, top + 0.44, "Livery")
    for y in (y0 + 0.2, y1 - 0.2):
        part.tube((x1 + 1.5, y, D), (x1 + 1.5, y, top), 0.09, "Metal", 18)
    R.sign(part, title, x1 + 1.6, 0.0, top + 0.98, 0.95, "Livery", depth=0.14)
    for k in range(9):                          # a fachada: só os caixilhos, para o interior ficar à vista
        part.box((x1 - 0.15, y0 + 0.3 + (y1 - y0 - 0.6) * k / 8, (FL + top) / 2), (0.14, 0.08, h), "Dark")
    for z in (FL + 0.05, FL + 2.75, top - 0.05):
        part.box((x1 - 0.15, (y0 + y1) / 2, z), (0.12, y1 - y0 - 0.6, 0.08), "Dark")
    xw = xb + 0.22                              # o telão
    half = (y1 - y0) / 2 - 1.1
    span(part, xb + 0.06, xw, -half - 0.1, half + 0.1, FL + 1.15, FL + 3.95, "Dark")
    n = len(wall_kinds)
    for k, kind in enumerate(wall_kinds):
        u0, u1 = -half + 2 * half * k / n + 0.05, -half + 2 * half * (k + 1) / n - 0.05
        power_screen(part, R.flat(xw + 0.004, FL), u0, u1, 1.25, 3.85, kind, rng)
    for x, ys in ((xb + 3.3, (-4.4, 0.0, 4.4)), (xb + 6.0, (-6.4, -2.2, 2.2, 6.4))):
        for y in ys:
            if x + 1.2 < x1:
                put(part, x, y, FL + 0.02, 0, lambda: R.console(part, rng, modern=True, w=1.9))
    for x in (xb + 2.0, xb + 5.0):
        for y in (-6.5, 0.0, 6.5):
            span(part, x - 0.12, x + 0.12, y - 2.4, y + 2.4, top - 0.07, top - 0.01, "LightPanel")
    for k in range(2):
        cx, cy = x0 + 1.8, -5.0 + k * 10.0
        R.rounded(part, cx, cy, 1.0, 1.6, 0.06, top + 0.40, top + 1.70, "Body", bevel=0.05)
        for dy in (-0.75, 0.75):
            fan(part, cx, cy + dy, top + 1.70, 0.55)
        part.transformed(Matrix.Translation((cx, cy, top + 0.4)), lambda: louver(part, 1.0, -1.4, 1.4, 0.2, 1.1, 9, "Livery2"))
    for s in (-1, 1):
        R.rounded(part, x1 + 1.0, s * (y1 - 2.4), 0.35, 1.3, 0.08, D, D + 0.55, "Body", bevel=0.02)
        R.soil(part, x1 + 1.0, s * (y1 - 2.4), 0.28, 1.22, D + 0.55)
        for k in range(3):
            shrub(part, x1 + 1.0, s * (y1 - 2.4) + (k - 1) * 0.82, D + 0.5, 0.38, rng, 160)


def pavilion(part, rng, solid, title, roof, wall_kinds):
    """O pavilhão de controle: um disco branco sobre colunas finas, com a parede de vidro aberta, a sala em anfiteatro e o telão curvo.
    `roof`: solar (o telhado de placas em raios) ou garden (o telhado verde)."""
    x0, x1, y0, y1 = solid
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    r = min(x1 - x0, y1 - y0) / 2
    ri = r - 2.4                                # a parede
    h = 5.2
    top = FL + h
    at = (cx, cy)
    solid_lathe(part, [(r, D), (r, D + 0.08), (r - 0.5, D + 0.08), (r - 0.5, FL), (0.0, FL)], "Concrete", 96, at)
    part.lathe([(ri - 0.2, FL + 0.012), (0.0, FL + 0.012)], "Livery2", 96, offset=at)
    edge = [(0.0, top), (ri - 0.4, top), (r - 0.6, top + 0.30), (r, top + 0.62), (r - 0.05, top + 0.80), (r - 0.8, top + 0.98)]
    part.lathe(edge[:3], "Body", 128, offset=at)
    part.lathe(edge[2:], "GlossWhite", 128, offset=at)
    part.lathe([(r + 0.012, top + 0.60), (r + 0.012, top + 0.655)], "LightPanel", 128, offset=at)
    part.lathe([(r - 0.8, top + 0.98), (0.0, top + 1.02)], "Livery2", 96, offset=at)
    back = math.radians(95)                     # meia abertura da parte fechada, atrás
    a0, a1 = math.pi - back, math.pi + back
    part.lathe([(ri, FL), (ri, top)], "GlossWhite", 128, a0, a1, at)
    part.lathe([(ri - 0.3, top), (ri - 0.3, FL)], "Livery2", 128, a0, a1, at)
    for a in (a0, a1):
        c, s = math.cos(a), math.sin(a)
        part.beam((cx + (ri - 0.15) * c, cy + (ri - 0.15) * s, FL), (cx + (ri - 0.15) * c, cy + (ri - 0.15) * s, top), 0.34, "GlossWhite", up=(c, s, 0))
    part.lathe([(ri + 0.012, FL + 1.1), (ri + 0.012, FL + 1.5)], "Livery", 128, a0 + 0.02, a1 - 0.02, at)
    n = 15
    for k in range(n + 1):                      # os montantes da frente, sem o vidro: o interior fica à vista
        a = a1 - TAU + (a0 - a1 + TAU) * k / n
        c, s = math.cos(a), math.sin(a)
        part.tube((cx + ri * c, cy + ri * s, FL), (cx + ri * c, cy + ri * s, top), 0.045, "Metal", 12)
    part.lathe([(ri - 0.05, FL + 0.02), (ri + 0.05, FL + 0.02), (ri + 0.05, FL + 0.10), (ri - 0.05, FL + 0.10), (ri - 0.05, FL + 0.02)], "Metal", 96, a1 - TAU, a0, at, smooth=False)
    for k in range(12):                         # colunas inclinadas da beirada
        a = TAU * (k + 0.5) / 12
        c, s = math.cos(a), math.sin(a)
        part.tube((cx + (r - 0.8) * c, cy + (r - 0.8) * s, FL - 0.07), (cx + (r - 1.5) * c, cy + (r - 1.5) * s, top + 0.16), 0.075, "Body", 16)
    rs = ri - 0.75                              # o telão curvo
    span_a = math.radians(74)
    zt = FL + 1.35

    def curved(u, v, off=0.0):
        a = math.pi + u / rs                    # u cresce para −Y na vista de quem olha de +X, como em R.flat
        q = rs - off
        return Vector((cx + q * math.cos(a), cy + q * math.sin(a), zt + v))
    part.lathe([(rs + 0.06, zt - 0.08), (rs + 0.06, zt + 3.08)], "Dark", 96, math.pi - span_a - 0.02, math.pi + span_a + 0.02, at)
    part.lathe([(rs + 0.02, zt + 3.08), (rs + 0.02, zt - 0.08)], "Dark", 96, math.pi - span_a - 0.02, math.pi + span_a + 0.02, at)
    m = len(wall_kinds)
    for k, kind in enumerate(wall_kinds):
        u0, u1 = rs * span_a * (-1 + 2 * k / m) + 0.05, rs * span_a * (-1 + 2 * (k + 1) / m) - 0.05
        power_screen(part, lambda u, v, off=0.0: curved(u, v, off * 2.5 + 0.03), u0, u1, 0.0, 3.0, kind, rng, curved=True)
    for rr, count, lift in ((ri - 4.6, 5, 0.0), (ri - 7.0, 3, 0.0)):      # os postos, em arcos voltados para o telão
        for k in range(count):
            a = math.pi + (k - (count - 1) / 2) * 2.5 / rr
            put(part, cx + rr * math.cos(a), cy + rr * math.sin(a), FL + 0.02 + lift, math.degrees(a) + 180, lambda: R.console(part, rng, modern=True, w=2.0))
    solid_lathe(part, [(1.15, FL + 0.01), (1.05, FL + 0.85), (1.25, FL + 0.90), (1.25, FL + 0.96), (0.0, FL + 0.96)], "GlossWhite", 48, (cx + 2.6, cy))
    part.lathe([(1.12, FL + 0.968), (0.0, FL + 0.968)], "Screen", 48, offset=(cx + 2.6, cy))
    for k in range(2):                          # anéis de luz no teto
        q = (3.2, 6.2)[k]
        solid_lathe(part, [(q, top - 0.02), (q, top - 0.10), (q + 0.16, top - 0.10), (q + 0.16, top - 0.02)], "LightPanel", 72, at)
    n0 = top + 1.02
    if roof == "solar":
        for k in range(24):
            a = TAU * k / 24
            for q0, q1 in ((2.2, 4.6), (4.75, 7.3), (7.45, r - 1.2)):
                w0, w1 = q0 * math.tan(math.pi / 24) - 0.06, q1 * math.tan(math.pi / 24) - 0.06
                part.transformed(Matrix.Translation((cx, cy, n0 + 0.10)) @ Matrix.Rotation(a, 4, "Z"), lambda: (
                    part.quad([(q0, -w0, 0.05), (q1, -w1, 0.02), (q1, w1, 0.02), (q0, w0, 0.05)], "Solar", normal=(0, 0, 1), panel=(k % 5) / 5),
                    part.quad([(q0 - 0.03, -w0 - 0.03, 0.03), (q1 + 0.03, -w1 - 0.03, 0.0), (q1 + 0.03, w1 + 0.03, 0.0), (q0 - 0.03, w0 + 0.03, 0.03)], "Metal", normal=(0, 0, 1))))
        solid_lathe(part, [(1.9, n0), (1.8, n0 + 0.5), (0.0, n0 + 0.9)], "Glass", 48, at)
        part.lathe([(1.9, n0), (2.0, n0 + 0.05), (1.9, n0 + 0.14)], "Metal", 48, offset=at)
    else:
        R.lawn_arc(part, cx, cy, 2.45, r - 1.05, n0 + 0.04)
        part.lathe([(r - 1.0, n0 + 0.02), (0.0, n0 + 0.04)], "Leaf", 72, offset=at, panel=0.12)
        solid_lathe(part, [(2.4, n0), (2.3, n0 + 0.6), (0.0, n0 + 1.0)], "Glass", 48, at)
    R.sign(part, title, x1 - 0.55, cy, top + 1.50, 1.05, "Livery", depth=0.16)
    part.beam((x1 - 0.55, cy - 5.2, top + 0.95), (x1 - 0.55, cy + 5.2, top + 0.95), 0.10, "Metal")


def spare_crates(part, rng, x0, x1, y0, y1):
    """Caixotes de madeira e paletes com peças."""
    k = 0
    y = y0 + 1.0
    while y < y1 - 0.8:
        for x in (x0 + 1.1, x0 + 3.1):
            if x > x1 - 0.9 or rng.random() < 0.15:
                continue
            put(part, x, y, D, rng.uniform(-4, 4), lambda: crate(part, rng, rng.choice((0.7, 1.0, 1.35))))
            k += 1
        y += 1.9
    return k


def crate(part, rng, h, w=1.5, d=1.2):
    for y in (-w / 2 + 0.08, 0.0, w / 2 - 0.08):
        span(part, -d / 2, d / 2, y - 0.05, y + 0.05, 0.0, 0.11, "Wood")
    n = max(3, round(h / 0.14))
    for k in range(n):
        z0, z1 = 0.12 + h * k / n, 0.12 + h * (k + 1) / n - 0.012
        part.box((0, 0, (z0 + z1) / 2), (d, w, z1 - z0), "Wood", panel=rng.random() * 0.5)
    for sx in (-1, 1):
        for sy in (-1, 1):
            part.box((sx * (d / 2 + 0.012), sy * (w / 2 - 0.07), 0.12 + h / 2), (0.024, 0.10, h), "Wood", panel=0.1)
            part.box((sx * (d / 2 - 0.07), sy * (w / 2 + 0.012), 0.12 + h / 2), (0.10, 0.024, h), "Wood", panel=0.1)
    part.box((0, 0, 0.12 + h + 0.012), (d + 0.05, w + 0.05, 0.024), "Wood", panel=0.15)


def grass_bed(part, x0, x1, y0, y1, rng, density, dry=0.1, skip=None):
    """Chão de grama sob as placas, sem meio-fio, com tufos esparsos."""
    R.lawn(part, x0, x1, y0, y1, D - 0.07, rng, density=density, curb=False, hole=skip)


def gravel(part, x0, x1, y0, y1, rng, slot="Stone", stones=1.2, z=0.012, size=(0.03, 0.07), kerb=True):
    """Brita: o fundo em placas de tom variado e pedras soltas por cima."""
    nx, ny = max(1, round((x1 - x0) / 2.0)), max(1, round((y1 - y0) / 2.0))
    for i in range(nx):
        for j in range(ny):
            a, b = x0 + (x1 - x0) * i / nx, x0 + (x1 - x0) * (i + 1) / nx
            c, d = y0 + (y1 - y0) * j / ny, y0 + (y1 - y0) * (j + 1) / ny
            part.quad([(a, c, D + z), (b, c, D + z), (b, d, D + z), (a, d, D + z)], slot, normal=(0, 0, 1), panel=rng.uniform(0.05, 0.28))
    for _ in range(int((x1 - x0) * (y1 - y0) * stones)):
        x, y, s = rng.uniform(x0 + 0.1, x1 - 0.1), rng.uniform(y0 + 0.1, y1 - 0.1), rng.uniform(*size)
        a = rng.uniform(0, TAU)
        ring = [(x + s * math.cos(a + TAU * k / 5) * rng.uniform(0.7, 1.1), y + s * math.sin(a + TAU * k / 5) * rng.uniform(0.7, 1.1)) for k in range(5)]
        peak = (x + rng.uniform(-0.2, 0.2) * s, y + rng.uniform(-0.2, 0.2) * s, D + z + s * rng.uniform(0.4, 0.8))
        tone = rng.uniform(0.0, 0.6)
        for k in range(5):
            part.quad([(*ring[k], D + z), (*ring[(k + 1) % 5], D + z), peak], slot, normal=(ring[k][0] - x, ring[k][1] - y, s), panel=tone)
    for (p, q) in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))) if kerb else ():
        part.beam((*p, D + 0.03), (*q, D + 0.03), 0.12, "Concrete", height=0.10)
