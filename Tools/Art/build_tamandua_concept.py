"""Estudo da usina de propelente de Marte, o Tamanduá, antes das peças. Não exporta nada; renderiza
Intermediate/Art/Imagens/conceitos/naves/conceito_nave_tamandua_*.png.

    blender -b -P Tools/Art/build_tamandua_concept.py               # --shots=a,b escolhe

O focinho fura o chão e derrete o gelo; o peito junta a água com o ar de Marte e faz metano e oxigênio; o corpo os guarda em dois tanques; e a cauda leva
o reator para longe, com os radiadores como o pelo da bandeira. Medidas aproximadas, em metros: x para o focinho, z = 0 no chão.
"""

import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artlib  # noqa: E402
import build_hangar as B  # noqa: E402
import build_rocket_parts as G  # noqa: E402
import build_teiu as T  # noqa: E402
import encaixe  # noqa: E402
import kestrel9_params as K  # noqa: E402
import ship_props as X  # noqa: E402
import teiu_params as TP  # noqa: E402
from croc_props import R, disc, drum, rail, sheet  # noqa: E402
from lab_props import solid_lathe  # noqa: E402

PI, TAU = math.pi, 2 * math.pi
Tr = Matrix.Translation
polar = X.polar
UP = Vector((0, 0, 1))
CHEST_X, CHEST_R, AXIS = (3.70, 6.90), 1.62, 3.62             # o peito: onde começa e acaba, o raio e a altura do eixo
TANKS = ((1.04, 1.05, 8.40, "GlossWhite", "Livery"), (-1.12, 0.95, 7.80, "Foil", "Accent"))               # y, raio, comprimento, cor e faixa: oxigênio e metano
TANK_X1, TANK_Z = 3.95, 3.72
DECK = 2.45


def along_x(p, x, y, z, build):
    """Desenha com o eixo Z local ao longo do +X."""
    p.transformed(Tr((x, y, z)) @ R(90, "Y"), build)


def tank(p, y, r, length, slot, band, rng):
    """Um tanque deitado: o cilindro com as pontas redondas, as cintas, as emendas e os berços que o seguram no quadro."""
    x0 = TANK_X1 - length
    prof = [(r * math.sin(a), r - r * math.cos(a)) for a in (PI / 2 * k / 12 for k in range(13))]
    prof += [(q, length - z) for q, z in prof[::-1]]
    along_x(p, x0, y, TANK_Z, lambda: p.lathe(prof, slot, 72, panel=rng.random() * 0.3))
    for k in range(4):
        x = x0 + r + 0.35 + (length - 2 * r - 0.7) * k / 3
        along_x(p, x, y, TANK_Z, lambda: solid_lathe(p, [(r - 0.01, -0.06), (r + 0.03, -0.06), (r + 0.03, 0.06), (r - 0.01, 0.06)], "Metal", 72))
        for s in (-1, 1):                        # o berço
            p.beam((x, y + s * r * 0.62, TANK_Z - r * 0.80), (x, y + s * r * 0.80, DECK), 0.10, "Metal")
        p.box((x, y, DECK + (TANK_Z - r - DECK) / 2), (0.12, r * 1.2, TANK_Z - r - DECK + 0.03), "Metal")
    xm = x0 + length * 0.5
    along_x(p, xm, y, TANK_Z, lambda: p.lathe([(r + 0.006, -0.32), (r + 0.006, 0.32)], band, 72))
    along_x(p, x0 + 0.02, y, TANK_Z, lambda: solid_lathe(p, [(0.0, -0.10), (0.16, -0.10), (0.16, 0.06), (0.0, 0.06)], "Metal", 32))
    top = TANK_Z + r
    p.tube((xm - 1.6, y, top - 0.02), (xm - 1.6, y, top + 0.20), 0.05, "GlossSilver", 16, caps=True)         # o respiro
    p.tube((xm - 1.6, y, top + 0.18), (xm - 1.75, y, top + 0.24), 0.035, "Dark", 14, caps=True)
    out = 1 if y > 0 else -1
    p.sweep([(TANK_X1 - 0.5, y + out * r * 0.70, TANK_Z + r * 0.70), (TANK_X1 + 0.1, y + out * r * 0.72, TANK_Z + r * 0.55), (TANK_X1 + 0.6, y + out * 0.25, TANK_Z + 0.35)], [0.05] * 3, "GlossSilver", sides=12)


def frame(p):
    """O quadro: as longarinas, as travessas e as diagonais, com o piso por cima."""
    x0, x1 = -4.75, 6.4
    for y in (-1.95, 0.0, 1.95):
        p.beam((x0, y, DECK - 0.12), (x1, y, DECK - 0.12), 0.18, "Metal", height=0.24)
        p.beam((x0 + 0.5, y, DECK - 0.62), (x1 - 0.5, y, DECK - 0.62), 0.12, "Metal", height=0.14)
    n = 8
    for k in range(n + 1):
        x = x0 + (x1 - x0) * k / n
        p.beam((x, -2.0, DECK - 0.12), (x, 2.0, DECK - 0.12), 0.14, "Metal", height=0.20)
        if 0 < k < n:
            p.beam((x, -1.95, DECK - 0.62), (x, 1.95, DECK - 0.62), 0.10, "Metal")
        for y in (-1.95, 1.95):
            if k < n:
                a, b = (x, y, DECK - 0.12), (x0 + (x1 - x0) * (k + 1) / n, y, DECK - 0.62)
                if k == 0:
                    b = (x0 + (x1 - x0) / n, y, DECK - 0.62)
                if k == n - 1:
                    a, b = (x, y, DECK - 0.62), (x1, y, DECK - 0.12)
                p.beam(a, b, 0.08, "Metal")
                if 0 < k:
                    p.beam((x, y, DECK - 0.12), (x, y, DECK - 0.62), 0.08, "Metal")


def chest(p, rng):
    """O peito: a química e a eletrônica, com a listra preta do tamanduá, as entradas de ar, os radiadores e o engate da mangueira."""
    x0, x1 = CHEST_X
    L, r = x1 - x0, CHEST_R
    prof = [(0.0, 0.9), (0.18, 1.45), (0.45, r), (L - 0.95, r), (L - 0.45, 1.38), (L - 0.12, 0.98), (L, 0.72)]

    def rf(z):
        for (z0, r0), (z1, r1) in zip(prof, prof[1:]):
            if z <= z1:
                return r0 + (r1 - r0) * (z - z0) / (z1 - z0)
        return prof[-1][1]
    def build():
        p.lathe([(0.0, 0.0), *[(q, z) for z, q in prof[:3]]], "Body", 96)
        X.skin(p, rf, 0.45, L - 0.95, "GlossWhite", rng, 0.6, (), 96, vertical=10)
        p.lathe([(q, z) for z, q in prof[3:]] + [(0.0, L)], "GlossWhite", 96)
        for lo, hi, slot, off in ((-0.40, 0.40, "GlossBlack", 0.012), (-0.52, -0.40, "Body", 0.013), (0.40, 0.52, "Body", 0.013)):       # a listra, inclinada para trás em cima
            rows = []
            for e in (0, 1):
                row = []
                for k in range(97):
                    a = TAU * k / 96
                    z = 1.28 + 0.36 * math.cos(a) + (lo if e == 0 else hi)               # a = 0 embaixo (+x local), π em cima
                    row.append(polar(rf(z) + off, a, z))
                rows.append(row)
            m = 6                                # subdivide ao comprido, para seguir o casco
            grid = []
            for q in range(m + 1):
                line = []
                for k in range(97):
                    a, z = TAU * k / 96, rows[0][k][2] + (rows[1][k][2] - rows[0][k][2]) * q / m
                    line.append(polar(rf(z) + off, a, z))
                grid.append(line)
            p.grid(grid, slot)
    along_x(p, x0, 0, AXIS, build)
    for x in (x0 + 0.7, x0 + 2.1):               # os berços do peito
        for s in (-1, 1):
            p.beam((x, s * 1.05, AXIS - 1.20), (x, s * 1.35, DECK - 0.05), 0.14, "Metal")
        p.box((x, 0, (DECK + AXIS - r) / 2 - 0.05), (0.2, 1.6, abs(DECK - AXIS + r) + 0.20), "Metal")
    for s in (-1, 1):                            # as entradas de ar, dos dois lados, com as pás e a grade
        c = Vector((x0 + 2.32, s * (r - 0.05), AXIS + 0.15))
        m = Tr(c) @ Vector((0, s, 0)).to_track_quat("Z", "Y").to_matrix().to_4x4()
        def fan():
            solid_lathe(p, [(0.46, -0.45), (0.52, -0.45), (0.52, 0.12), (0.46, 0.16), (0.40, 0.12), (0.40, -0.05)], "Accent", 48)
            p.lathe([(0.41, -0.04), (0.0, -0.04)][::-1], "Dark", 48)
            for k in range(9):
                a = TAU * k / 9
                p.beam(polar(0.08, a, 0.0), polar(0.39, a + 0.25, 0.03), 0.10, "Metal", height=0.012)
            solid_lathe(p, [(0.0, -0.05), (0.10, -0.05), (0.10, 0.05), (0.0, 0.08)], "Metal", 24)
            for q in range(-3, 4):
                w = math.sqrt(0.43 ** 2 - (q * 0.11) ** 2)
                p.tube((q * 0.11, -w, 0.13), (q * 0.11, w, 0.13), 0.009, "Metal", 8)
        p.transformed(m, fan)
    top = AXIS + r
    for k, (x, y) in enumerate(((x0 + 0.95, 0.35), (x0 + 0.95, -0.35))):                 # as caixas de cima e as luzes
        p.box((x, y, top + 0.05), (0.62, 0.50, 0.34), "GlossWhite")
        p.box((x, y, top + 0.225), (0.46, 0.34, 0.012), "Dark" if k else "Livery")
    p.tube((x0 + 0.5, 0, top - 0.05), (x0 + 0.5, 0, top + 1.0), 0.035, "Metal", 14, caps=True)
    X.dish(p, Tr((x0 + 0.351, 0, top + 1.20)) @ R(-35, "Y"), 0.42, 0.26)
    hx = x0 + 0.9                                # o engate da mangueira, no lado −Y, embaixo
    p.box((hx, -1.98, DECK + 0.30), (0.95, 0.30, 0.80), "GlossWhite")
    for k, slot in enumerate(("GlossSilver", "Accent")):
        disc(p, (hx - 0.22 + 0.44 * k, -2.12, DECK + 0.34), (0, -1, 0), 0.15, 0.14, slot, 28)
    p.box((hx, -2.135, DECK + 0.61), (0.60, 0.012, 0.06), "Livery")


def snout(p):
    """O pescoço e o focinho: o braço em dois trechos, os olhos na junta e a broca que desce até o gelo."""
    a, b, c = Vector((CHEST_X[1] - 0.12, 0, AXIS - 0.02)), Vector((9.15, 0, 3.72)), Vector((11.35, 0, 1.62))
    drum(p, a + Vector((0.05, -0.62, 0)), a + Vector((0.05, 0.62, 0)), 0.50, "Metal", 48)
    def limb(p0, p1, r0, r1, slot, n=5):
        d = (p1 - p0).normalized()
        L = (p1 - p0).length
        def build():
            pts = [(r0 + (r1 - r0) * k / n, L * k / n) for k in range(n + 1)]
            for k in range(n):
                p.lathe([pts[k], pts[k + 1]], slot, 40, panel=0.2 * (k % 2))
                solid_lathe(p, [(pts[k + 1][0] - 0.01, pts[k + 1][1] - 0.03), (pts[k + 1][0] + 0.018, pts[k + 1][1] - 0.03), (pts[k + 1][0] + 0.018, pts[k + 1][1] + 0.03), (pts[k + 1][0] - 0.01, pts[k + 1][1] + 0.03)], "Metal", 40)
            p.lathe([(0.0, 0.0), (r0, 0.0)], "Metal", 40)
            p.lathe([(r1, L), (0.0, L)], "Metal", 40)
        p.transformed(Tr(p0) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4(), build)
    limb(a + Vector((0.1, 0, 0)), b, 0.62, 0.46, "GlossWhite")
    limb(b, c, 0.44, 0.20, "Body", 6)
    drum(p, b + Vector((0, -0.55, 0)), b + Vector((0, 0.55, 0)), 0.42, "Accent", 48)
    for s in (-1, 1):                            # os olhos e os faróis, na junta
        q = b + Vector((0.12, s * 0.40, 0.42))
        p.transformed(Tr(q), lambda: (solid_lathe(p, [(0.0, -0.16), (0.17, -0.16), (0.17, 0.06), (0.15, 0.06)], "GlossWhite", 32), p.lathe([(0.15 * math.cos(t), 0.06 + 0.13 * math.sin(t)) for t in (PI / 2 * k / 8 for k in range(9))], "Glass", 32)))
        q = b + Vector((0.42, s * 0.36, -0.02))
        p.box(q, (0.16, 0.24, 0.18), "Metal")
        p.box(q + Vector((0.085, 0, 0)), (0.012, 0.19, 0.13), "LightPanel")
    x = c.x                                      # a torre da broca, na ponta do focinho
    drum(p, (x - 0.05, -0.30, c.z), (x - 0.05, 0.30, c.z), 0.26, "Accent", 40)
    for s in (-1, 1):
        p.beam((x + 0.32, s * 0.26, 0.10), (x + 0.32, s * 0.26, 2.95), 0.09, "Metal")
        p.beam((x, s * 0.26, c.z), (x + 0.32, s * 0.26, c.z), 0.12, "Metal")
    for z in (0.12, 0.95, 2.05, 2.93):
        p.box((x + 0.32, 0, z), (0.12, 0.60, 0.10), "Metal")
    p.box((x + 0.36, 0, 2.52), (0.42, 0.42, 0.55), "Accent")             # o motor, que desce pelos trilhos
    p.box((x + 0.575, 0, 2.55), (0.012, 0.28, 0.30), "Dark")
    p.tube((x + 0.36, 0, 2.30), (x + 0.36, 0, -0.10), 0.055, "GlossSilver", 20, caps=True)
    pts = [(x + 0.36 + 0.12 * math.cos(t), 0.12 * math.sin(t), 0.18 + 0.115 * t / TAU * 1.6) for t in (TAU * k / 16 for k in range(16 * 8 + 1))]
    p.sweep(pts, [0.016] * len(pts), "Metal", sides=6)                   # a rosca que traz o entulho
    p.transformed(Tr((x + 0.36, 0, 0)), lambda: solid_lathe(p, [(0.15, 0.0), (0.62, 0.0), (0.62, 0.05), (0.50, 0.09), (0.20, 0.12), (0.15, 0.12)], "Metal", 48))
    for s in (-1, 1):
        p.beam((x + 0.32, s * 0.26, 0.55), (x + 0.36, s * 0.56, 0.06), 0.05, "Metal")
    hose = [(x + 0.10, 0.20, 0.30), (x - 0.30, 0.40, 1.15), (10.2, 0.42, 2.45), (9.5, 0.62, 3.25), (8.4, 0.58, 3.50), (7.3, 0.72, 3.62), (6.72, 0.80, 3.75)]
    p.sweep([Vector(q) for q in smooth(hose)], [0.045] * len(smooth(hose)), "Dark", sides=12, cap=True)          # a mangueira da água


def smooth(pts, n=8):
    """Uma curva suave que passa pelos pontos."""
    ps = [Vector(q) for q in pts]
    ps = [2 * ps[0] - ps[1], *ps, 2 * ps[-1] - ps[-2]]
    out = []
    for a, b, c, d in zip(ps, ps[1:], ps[2:], ps[3:]):
        out += [0.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3) for t in (k / n for k in range(n))]
    return out + [ps[-2]]


def tail(p):
    """A cauda: a treliça comprida, os radiadores em pé, como o pelo da bandeira, e o reator na ponta, atrás do escudo."""
    a, b = Vector((-4.65, 0, DECK - 0.05)), Vector((-15.2, 0, 1.75))
    n = 12
    def at(t, dy, dz):
        k = 1 - 0.35 * t
        return a.lerp(b, t) + Vector((0, dy * k, dz * k))
    rails_ = ((-0.42, -0.30), (0.42, -0.30), (0.0, 0.42))
    for dy, dz in rails_:
        p.tube(at(0, dy, dz), at(1, dy, dz), 0.055, "Metal", 14, caps=True)
    for k in range(n + 1):
        t = k / n
        for q in range(3):
            p.tube(at(t, *rails_[q]), at(t, *rails_[(q + 1) % 3]), 0.030, "Metal", 10)
            if k < n:
                p.tube(at(t, *rails_[q]), at((k + 1) / n, *rails_[(q + 1) % 3]), 0.024, "Metal", 8)
    m = 15                                       # os radiadores: folhas em pé, mais altas no meio, inclinadas para trás
    for k in range(m):
        t = 0.10 + 0.80 * k / (m - 1)
        c = at(t, 0, 0.42)
        h = 1.15 + 1.75 * math.sin(PI * (0.12 + 0.80 * k / (m - 1))) ** 0.8
        w, lean = 0.50, -0.42
        q = [c + Vector((-w / 2, 0, 0.02)), c + Vector((w / 2, 0, 0.02)), c + Vector((w / 2 + lean * h * 0.9, 0, h * 0.93)), c + Vector((lean * h - w * 0.10, 0, h)), c + Vector((-w / 2 + lean * h * 0.9, 0, h * 0.86))]
        for y in (-0.018, 0.018):
            p.quad([v + Vector((0, y, 0)) for v in q], "GlossWhite" if k % 3 else "Body", normal=(0, y, 0), panel=0.15 * (k % 4))
        for v, u in zip(q, q[1:] + q[:1]):
            p.tube(v, u, 0.022, "Metal", 8, caps=True)
        for e in (0.25, 0.5, 0.75):              # os tubos de calor
            v0, v1 = q[0].lerp(q[1], e), q[4].lerp(q[2], e)
            p.tube(v0, v1, 0.016, "GlossSilver", 8)
        p.box(c, (w * 0.9, 0.12, 0.10), "Accent" if k % 3 == 0 else "Metal")
    c = b                                        # o reator
    along_x(p, c.x - 0.02, 0, c.z, lambda: solid_lathe(p, [(0.0, -0.16), (0.92, -0.16), (0.80, 0.06), (0.0, 0.06)], "Dark", 56))         # o escudo, que faz sombra para a frente
    along_x(p, c.x - 0.02, 0, c.z, lambda: solid_lathe(p, [(0.905, -0.17), (0.94, -0.17), (0.94, -0.11), (0.905, -0.11)], "Accent", 56))
    along_x(p, c.x - 1.62, 0, c.z, lambda: (solid_lathe(p, [(0.0, 0.0), (0.42, 0.0), (0.50, 0.10), (0.50, 1.40), (0.44, 1.48), (0.0, 1.48)], "GlossSilver", 56),
                                          [solid_lathe(p, [(0.495, z), (0.53, z), (0.53, z + 0.06), (0.495, z + 0.06)], "Metal", 56) for z in (0.25, 0.70, 1.15)],
                                          solid_lathe(p, [(0.0, -0.12), (0.16, -0.12), (0.16, 0.02), (0.0, 0.02)], "Accent", 28)))
    for k in range(12):
        t = TAU * k / 12
        p.beam((c.x - 1.50, 0.51 * math.cos(t), c.z + 0.51 * math.sin(t)), (c.x - 0.30, 0.51 * math.cos(t), c.z + 0.51 * math.sin(t)), 0.03, "Metal", height=0.05, up=(0, math.cos(t), math.sin(t)))
    for s in (-1, 1):                            # o cavalete que o apoia no chão
        p.beam((c.x - 0.10, s * 0.45, c.z - 0.55), (c.x + 0.25, s * 1.25, 0.12), 0.10, "Metal")
        p.beam((c.x - 1.30, s * 0.30, c.z - 0.36), (c.x + 0.18, s * 1.09, 0.33), 0.07, "Metal")
        p.transformed(Tr((c.x + 0.27, s * 1.27, 0)), lambda: X.foot(p, (0, 0, 0), 0.34))
    p.beam((c.x + 0.10, -1.03, 0.62), (c.x + 0.10, 1.03, 0.62), 0.06, "Metal")
    p.box((c.x + 0.09, 0, c.z + 0.02), (0.12, 0.60, 0.60), "Metal")


def legs(p):
    """As quatro patas, as mesmas do Teiú."""
    for x in (-3.3, 5.2):
        for s in (1, -1):
            base = Tr((x, 0, TP.GROUND)) @ R(90, "Y") @ Tr((TP.HIP_X, s * (2.0 + 0.24), 0)) @ R(90 if s > 0 else 270, "Z")
            a, b, c = (s * v for v in TP.LEG_OPEN)
            t = base @ R(a, "Z")
            n = t @ Tr(TP.sockets("LegThigh")["Knee"][0]) @ R(b, "Z")
            f = n @ Tr(TP.sockets("LegShin")["Ankle"][0]) @ R(c, "Z")
            for m, make in ((t, T.thigh), (n, T.shin), (f, T.foot)):
                p.transformed(m, lambda: make(p))
            z = TP.GROUND - TP.HIP_X
            p.box((x, s * 2.02, (z + DECK - 0.5) / 2), (0.62, 0.10, z - DECK + 0.95), "Metal")
            for e in (-1, 1):
                p.box((x + e * 0.215, s * 2.14, z), (0.06, 0.30, 0.24), "Metal")
                drum(p, (x + e * 0.215 - 0.034, s * 2.24, z), (x + e * 0.215 + 0.034, s * 2.24, z), 0.12, "Accent", 32)
            nx = x - 1.05                        # o motor de pouso, embaixo do quadro
            p.box((nx, s * 1.48, DECK - 0.63), (0.62, 1.04, 0.12), "Metal")
            p.transformed(Tr((nx, s * 1.55, DECK - 0.70)), lambda: solid_lathe(p, [(0.0, 0.0), (0.30, 0.0), (0.30, 0.12), (0.0, 0.12)], "Metal", 32))
            X.engine(p, 0.60, 0.75, (nx, s * 1.55, DECK - 0.69), 4, True)


def tamandua(p):
    rng = B.seeded("tamandua")
    frame(p)
    for q in TANKS:
        tank(p, *q, rng)
    chest(p, rng)
    snout(p)
    tail(p)
    legs(p)
    out = Vector((0, 0, 1))
    for s in (-1, 1):
        rail(p, [(x, s * 1.95, DECK) for x in (-4.5, -2.2, 0.2, 2.6)], lambda _: out, off=0.55, r=0.022)


def hose(p, a, b, rng):
    """As duas mangueiras da usina até o Teiú, pousadas no chão."""
    for k, slot in enumerate(("GlossSilver", "Accent")):
        dx = -0.22 + 0.44 * k
        a0, b0 = a + Vector((dx, 0, 0)), b + Vector((-0.17 + 0.34 * k, 0, 0))
        mid = (a0 + b0) / 2
        pts = smooth([a0, a0 + Vector((0, -0.45, -0.25)), Vector((a0.x + 0.1, a0.y - 1.4, 0.09)), Vector((mid.x + (0.9 if k else 0.3), mid.y, 0.09)), Vector((b0.x - 0.1, b0.y + 1.3, 0.09)), b0 + Vector((0, 0.40, -0.40)), b0], 10)
        pts = [Vector((q.x, q.y, max(q.z, 0.088))) for q in pts]
        p.sweep(pts, [0.085] * len(pts), "Dark", sides=14, cap=True)
        for q in (3, len(pts) // 2, len(pts) - 5):
            d = (pts[q + 1] - pts[q - 1]).normalized()
            p.tube(pts[q] - d * 0.07, pts[q] + d * 0.07, 0.105, slot, 18, caps=True)


def main():
    artlib.reset_scene()
    G.use(G.P.SMALL)
    tam = artlib.Part("tamandua")
    tamandua(tam)
    print("\n".join(encaixe.report(tam)) or "Tamanduá: nada solto")
    vs = [v.co for v in tam.bm.verts]
    print("Tamanduá: %.1f m de comprimento, %.1f de largura, %.1f de altura" % tuple(max(v[i] for v in vs) - min(v[i] for v in vs) for i in range(3)))
    teiu = {n: T.make(n) for n in (*TP.PIECES, *TP.SHARED) if n != "Adapter"}
    ty = -13.0                                   # o Teiú pousado ao lado, com o engate (o lado −Y dele) virado para a usina
    land = Tr((4.0, ty, TP.GROUND + 0.004)) @ R(180, "Z") @ Tr((-8.5, 0, 0)) @ R(90, "Y")
    port = land @ Vector((-0.30, -TP.side_y(7.0, -0.30) - 0.20, 7.0))
    link = artlib.Part("mangueira")
    hose(link, Vector((CHEST_X[0] + 0.9, -2.25, DECK + 0.34)), port, B.seeded("mangueira"))
    man = artlib.Part("pessoa")
    man.box((0, 0, 0.875), (0.35, 0.5, 1.75), "GlossRed")
    objs = {}
    for n, part in {"tam": tam, "link": link, "man": man, **teiu}.items():
        objs[n] = part.build(mirror_y=K.FBX_MIRROR_Y)
    shoot = G.big_scene(objs)
    bpy.data.objects["Ground"].data.materials[0].node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.42, 0.17, 0.08, 1)
    alone = T.put(objs, [("tam", Matrix(), "")]) + T.put(objs, [("man", Tr((8.6, 3.4, 0)), "")])
    both = T.put(objs, [("tam", Matrix(), ""), ("link", Matrix(), ""), ("man", Tr((1.5, -6.2, 0)), "")] + [(n, land @ m, g) for n, m, g in T.transforms(door=1.0, ladder=1.0)])
    for o in alone + both:
        o.hide_render = True
    only = next((a.split("=")[1].split(",") for a in sys.argv if a.startswith("--shots=")), [])
    for name, group, eye, aim, lens in (("tamandua", alone, (17.0, 21.0, 8.5), (-1.6, 0.0, 2.3), 33), ("tamandua_focinho", alone, (15.5, 7.5, 4.4), (8.2, 0.0, 2.6), 36),
                                        ("tamandua_cauda", alone, (-17.5, 13.0, 6.0), (-8.5, 0.0, 2.5), 36), ("tamandua_teiu", both, (24.0, 9.0, 17.0), (0.0, -7.0, 1.6), 30)):
        if only and name not in only:
            continue
        for o in group:
            o.hide_render = False
        shoot(B.OUT / f"conceito_nave_{name}.png", eye, aim, lens)
        for o in group:
            o.hide_render = True


if __name__ == "__main__":
    main()
