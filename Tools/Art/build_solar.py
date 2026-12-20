"""Gera a fazenda solar: o centro nos três níveis (SM_SolarFarm_N1, _N2 e _N3), os campos que o jogador encaixa (_N1_Field, _N2_Field,
_N3_Field e _N3_FlowerField), o trecho de cerca (_Fence), as fileiras que seguem o Sol (_N2_Tracker e _N3_Tracker) e a flor solar
(_N3_Flower), e exporta um FBX por peça em Intermediate/Art/.

    blender -b -P Tools/Art/build_solar.py               # só os FBX
    blender -b -P Tools/Art/build_solar.py -- --review   # FBX e Intermediate/Art/Imagens/revisao/base/energia/review_solar*.png (--shots=a,b escolhe as vistas)

Na revisão, o gerador monta fazendas inteiras como o jogo faria: os campos encostados no centro, a cerca em volta do conjunto e as
fileiras e flores viradas para o Sol. Medidas em solar_params.py; regras em docs/Arte/ContratoDeModelagem.md, seção Fazenda solar.
"""

import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artlib  # noqa: E402
import build_hangar as B  # noqa: E402
import build_support as SP  # noqa: E402
import build_teststand as T  # noqa: E402
import car  # noqa: E402
import energy_props as E  # noqa: E402
import kestrel9_params as K  # noqa: E402
import pad_props as PP  # noqa: E402
import props as R  # noqa: E402
import solar_params as P  # noqa: E402
from build_kestrel9 import export  # noqa: E402
from build_mission import seeded, shrub  # noqa: E402
from build_teststand import span  # noqa: E402
from lab_props import solid_lathe  # noqa: E402

OUT = B.OUT
D = P.DECK_Z
TAU = 2 * math.pi
put = R.put


# --- Nível 1: mesas fixas ----------------------------------------------------------------------------------------------------------

def table(part, x, y, rng):
    """Mesa fixa de duas placas na altura, inclinada para −Y: as estacas, as terças e as placas."""
    w, l = P.TABLE_MODULE
    n = P.TABLE_N
    L = n * (w + 0.02)
    tilt = math.radians(P.TABLE_TILT)
    zc = D + 1.45
    m = Matrix.Translation((x, y, zc)) @ Matrix.Rotation(tilt, 4, "X")
    half = l + 0.03

    def on(u, v, z=0.0):
        return m @ Vector((u, v, z))
    for k in range(5):
        u = -L / 2 + 0.7 + (L - 1.4) * k / 4
        ends = []
        for v in (-half * 0.62, half * 0.62):
            p = on(u, v, -0.13)
            part.tube((p.x, p.y, D - 0.1), p, 0.038, "Metal", 12)
            part.lathe([(0.10, D - 0.07), (0.10, D + 0.02), (0.045, D + 0.04)], "Concrete", 14, offset=(p.x, p.y))
            ends.append(p)
        part.beam(on(u, -half * 0.92, -0.11), on(u, half * 0.92, -0.11), 0.06, "Metal", height=0.09)
        part.beam((ends[0].x, ends[0].y, D + 0.35), ends[1] - Vector((0, 0, 0.15)), 0.035, "Metal")
    for v in (-half * 0.80, -half * 0.22, half * 0.22, half * 0.80):
        part.beam(on(-L / 2 - 0.06, v, -0.045), on(L / 2 + 0.06, v, -0.045), 0.045, "Metal", height=0.045)
    for r in (-1, 1):
        for k in range(n):
            E.module(part, m @ Matrix.Translation((-L / 2 + (k + 0.5) * (w + 0.02), r * half / 2, 0.0)), w, l, "poly", rng)
    # os cabos, pendurados na terça, e a caixa de junção
    part.sweep([on(-L / 2 + L * k / 40, -0.1, -0.09 - 0.035 * abs(math.sin(k * 1.57))) for k in range(41)], [0.012] * 41, "Dark", sides=6)
    p = on(L / 2 - 0.7, half * 0.62, -0.75)
    R.rounded(part, p.x, p.y + 0.10, 0.17, 0.08, 0.02, p.z - 0.2, p.z + 0.2, "Body", bevel=0.01)


def first_generation(part):
    rng = seeded("solar-n1")
    E.trench(part, [(5.1, -20.0), (5.1, 20.0)], 0.4)
    E.trench(part, [(2.0, 0.0), (4.9, 0.0)], 0.4)
    E.trench(part, [(5.1, -10.7), (9.3, -10.7)], 0.4)
    cx0, cx1, cy0, cy1 = P.solid("Conteiner")
    put(part, 14.5, (cy0 + cy1) / 2, D, 0, lambda: E.field_container(part, rng, ("day", "field"), "ENERGIA SOLAR"))
    tx = P.solid("Transformador1")
    put(part, (tx[0] + tx[1]) / 2, (tx[2] + tx[3]) / 2, D, 0, lambda: E.unit_transformer(part))
    c = P.solid("Caixotes")                     # as placas que chegaram, em paletes, para o próximo campo
    for k, (x, y, n) in enumerate(((8.6, 10.0, 12), (8.6, 13.2, 7))):
        for j in range(3):
            span(part, x - 0.6, x + 0.6, y - 0.8 + j * 0.75, y - 0.7 + j * 0.75, D, D + 0.12, "Wood")
        for j in range(n):
            E.module(part, Matrix.Translation((x, y, D + 0.16 + j * 0.045)), *P.TABLE_MODULE, "poly", rng) if j == n - 1 else part.box((x, y, D + 0.16 + j * 0.045), (P.TABLE_MODULE[0], P.TABLE_MODULE[1], 0.035), "Metal")
    E.spare_crates(part, rng, 10.6, c[1], 14.6, c[3])
    for k in range(5):                          # perfis de alumínio no chão
        part.beam((8.0 + k * 0.12, 15.6, D + 0.05), (8.0 + k * 0.12, 19.6, D + 0.05), 0.06, "Metal")
    vx0, vx1, vy0, vy1 = P.solid("Vaga")
    SP.asphalt(part, vx0 - 1.0, 26.0, vy0 - 1, vy1 + 1)
    for y in (vy0, 0.0, vy1):
        SP.paint(part, vx0, vx1 - 1.0, y - 0.05, y + 0.05)
    put(part, 18.2, -3.0, D + 0.01, 0, lambda: car.van(part))
    put(part, 19.0, 3.0, D + 0.01, 0, lambda: car.car(part, "suv", "GlossSilver"))
    put(part, 16.5, -19.0, D, 0, lambda: E.met_station(part, 3.6))
    for x, y in ((24.5, -15.0), (24.5, 15.0)):
        put(part, x, y, D, 0, lambda: R.lamp_post(part, 5.5))
    front_fence(part, P, 1, 7.0, 2.0)


# --- Fileiras que seguem o Sol --------------------------------------------------------------------------------------------------------

def tracker(part, level):
    """A parte que gira: o tubo em Y, os trilhos e as placas, com o motor no meio. O pivô é o eixo do tubo, e o repouso, na horizontal."""
    t = P.TRACKERS[level]
    rng = seeded(f"fileira{level}")
    w, l = t.module
    L = t.length
    rt = 0.065 if level == 2 else 0.11
    side = 8 if level == 2 else 24              # tubo octogonal no nível 2
    up = rt + 0.085
    part.transformed(Matrix.Rotation(math.radians(-90), 4, "X"), lambda: part.lathe([(rt, -L / 2), (rt, L / 2)], "Metal", side, smooth=level == 3))
    for s in (-1, 1):
        part.transformed(Matrix.Translation((0, s * L / 2, 0)) @ Matrix.Rotation(math.radians(-90 * s), 4, "X"), lambda: part.lathe([(rt, 0.0), (0.0, 0.006)], "Dark", side, smooth=False))
    rows = [0.0] if t.across == 1 else [-(l + 0.12) / 2, (l + 0.12) / 2]
    for s in (-1, 1):
        for k in range(t.along // 2):
            y = s * (t.gap / 2 + (k + 0.5) * (w + 0.02))
            for x in rows:                      # a placa tem o comprimento em X: o plano dela é girado 90° em volta de Z
                E.module(part, Matrix.Translation((x, y, up)) @ Matrix.Rotation(math.radians(90), 4, "Z"), w, l, "mono" if level == 2 else "bifacial", rng)
            for dy in (-0.33, 0.33):            # os trilhos, presos ao tubo por abraçadeiras
                h = t.chord / 2 - (0.45 if level == 2 else 0.35)
                part.beam((-h, y + dy, up - 0.045), (h, y + dy, up - 0.045), 0.035, "Metal", height=0.05)
                part.box((0, y + dy, (up - 0.07) / 2 + rt * 0.35), (rt * 2.3, 0.05, up - 0.07 - rt * 0.5), "Metal")
                if level == 3:                  # mãos-francesas
                    for sx in (-1, 1):
                        part.beam((0.0, y + dy, -rt - 0.02), (sx * h * 0.62, y + dy, up - 0.07), 0.022, "Metal")
    part.transformed(Matrix.Rotation(math.radians(-90), 4, "X"), lambda: solid_lathe(part, [(rt, -0.10), (rt * 2.1, -0.10), (rt * 2.1, 0.10), (rt, 0.10)], "Accent", 40))      # a coroa do motor
    if level == 2:                              # a placa pequena que alimenta o motor
        part.box((0.0, 0.0, up + 0.02), (0.50, 0.36, 0.025), "Dark")
        part.quad([(-0.23, -0.16, up + 0.034), (0.23, -0.16, up + 0.034), (0.23, 0.16, up + 0.034), (-0.23, 0.16, up + 0.034)], "Solar", normal=(0, 0, 1))
    else:                                       # o robô de limpeza, parado na ponta
        cleaning_robot(part, t, L / 2 - 0.35, up + 0.02)
        for y in (-L / 2 + 0.015, L / 2 - 0.015):
            part.box((0, y, up), (t.chord, 0.03, 0.06), "Accent")


def cleaning_robot(part, t, y, z):
    """Uma barra leve com a escova giratória em espiral, de borda a borda da fileira."""
    h = t.chord / 2
    R.rounded(part, 0, y, h + 0.10, 0.20, 0.06, z + 0.13, z + 0.24, "GlossWhite", bevel=0.03)
    part.quad([(-h + 0.3, y - 0.10, z + 0.245), (h - 0.3, y - 0.10, z + 0.245), (h - 0.3, y + 0.10, z + 0.245), (-h + 0.3, y + 0.10, z + 0.245)], "Solar", normal=(0, 0, 1))
    for s in (-1, 1):
        part.box((s * (h + 0.06), y, z + 0.06), (0.10, 0.46, 0.20), "Accent")
        for dy in (-0.16, 0.16):
            part.transformed(Matrix.Translation((s * (h + 0.02) - 0.03, y + dy, z - 0.02)) @ E.ALONG_X, lambda: solid_lathe(part, [(0.0, 0.0), (0.05, 0.0), (0.05, 0.06), (0.0, 0.06)], "Dark", 16))
    part.tube((-h, y, z + 0.07), (h, y, z + 0.07), 0.025, "Metal", 10)
    n = int(2 * h / 0.035)
    for j in range(2):
        part.ribbon([((-h + 2 * h * k / n, y, z + 0.07), (-h + 2 * h * k / n, y + 0.085 * math.cos(k * 0.22 + j * math.pi), z + 0.07 + 0.065 * math.sin(k * 0.22 + j * math.pi))) for k in range(n + 1)], "Livery")


def tracker_posts(part, level, x, y):
    """A parte fixa de uma fileira: as estacas com os mancais e o motor no meio."""
    t = P.TRACKERS[level]
    z = D + t.axis
    L = t.length
    rt = 0.065 if level == 2 else 0.11
    n = 3 if level == 2 else 2                  # estacas de cada lado do motor
    ys = [s * (0.55 + (L / 2 - 1.75) * k / n) for s in (-1, 1) for k in range(1, n + 1)]
    for dy in ys + [0.0]:
        # as estacas ficam nos vãos entre os trilhos (o meio de uma placa)
        if dy:
            pitch = t.module[0] + 0.02
            k = round((abs(dy) - t.gap / 2) / pitch)
            dy = math.copysign(t.gap / 2 + k * pitch, dy)
        yy = y + dy
        part.box((x, yy, D + 0.03), (0.55, 0.55, 0.06), "Concrete")
        hw = 0.07 if level == 2 else 0.11
        for s in (-1, 1):                       # perfil em H
            part.box((x + s * hw, yy, (D + z - rt * 1.9) / 2), (0.012, hw * 1.5, z - rt * 1.9 - D), "Metal")
        part.box((x, yy, (D + z - rt * 1.9) / 2), (hw * 2, 0.010, z - rt * 1.9 - D), "Metal")
        if dy:
            part.transformed(Matrix.Translation((x, yy, z)) @ Matrix.Rotation(math.radians(-90), 4, "X"), lambda: part.lathe([(rt * 1.12, 0.045), (rt * 1.55, 0.045), (rt * 1.55, -0.045), (rt * 1.12, -0.045), (rt * 1.12, 0.045)][::-1], "Dark", 32, smooth=False))
            part.box((x, yy, z - rt * 1.75), (hw * 2.2, 0.10, 0.03), "Metal")
        else:                                   # o motor de giro, ao lado da coroa
            R.rounded(part, x, yy, rt * 1.5, 0.13, 0.02, z - rt * 3.6, z - rt * 2.15, "Livery", bevel=0.01)
            part.tube((x + rt * 1.2, yy, z - rt * 2.9), (x + rt * 1.2 + 0.30, yy, z - rt * 2.9), 0.065, "Dark", 18, caps=True)
            R.rounded(part, x - 0.22, yy, 0.07, 0.16, 0.02, D + 0.75, D + 1.2, "Body", bevel=0.01)
    if level == 3:                              # sensores de luz refletida e a canaleta de cabos da fileira
        part.box((x, y - L / 2 + 1.3, D + 0.02), (0.3, 0.3, 0.04), "Livery")


# --- Nível 2 ---------------------------------------------------------------------------------------------------------------------------

def second_generation(part):
    rng = seeded("solar-n2")
    SP.asphalt(part, 20.0, 26.0, -3.0, 3.0)
    SP.asphalt(part, 26.0, 32.5, -42.0, 42.0)
    SP.asphalt(part, 47.8, 55.6, -42.0, 42.0)
    SP.asphalt(part, 32.5, 47.8, -20.6, -13.2)
    for y in (-3.4, 3.4):
        E.trench(part, [(20.0, y), (26.0, y)], 0.5)
    E.control_house(part, rng, P.solid("Controle2"), "FAZENDA SOLAR", ("day", "field", "flow"))
    a = P.solid("Inversores2")
    for k in range(3):
        put(part, a[0] + 8.0, a[2] + 3.2 + k * 7.2, D, 0, lambda: E.inverter(part, 3.8))
        put(part, a[0] + 13.2, a[2] + 3.2 + k * 7.2, D, 0, lambda: E.unit_transformer(part))
        E.trench(part, [(a[0] + 8.9, a[2] + 3.2 + k * 7.2), (a[0] + 11.4, a[2] + 3.2 + k * 7.2)], 0.4)
    E.trench(part, [(a[0] + 6.6, 3.4), (a[0] + 6.6, 36.0)], 0.5)
    E.substation_yard(part, P.solid("Trafo2"))
    for k, (kind, slot) in enumerate((("suv", "Livery"), ("hatch", "GlossWhite"))):
        put(part, 36.0 + k * 3.4, -14.6, D + 0.01, -90, lambda: car.car(part, kind, slot))
    for k in range(4):
        SP.paint(part, 34.0 + k * 3.4, 34.1 + k * 3.4, -19.5, -14.2)
    put(part, 24.0, 8.0, D, 0, lambda: E.met_station(part, 5.0))
    for x, y, top in P.masts(2):
        T.mast(part, x, y, top, False)
    for x, y in ((33.3, -22.0), (33.3, 14.0), (47.0, 14.0), (47.0, -22.0), (46.8, 38.5)):
        put(part, x, y, D, 0, lambda: R.lamp_post(part, 6.5))
    front_fence(part, P, 2, 6.0)


def front_fence(part, params, level, gate, h=2.4):
    """Só a frente da cerca, com a entrada. Os outros lados são trechos soltos (FENCE_ASSET), porque mudam com a expansão."""
    f = params.footprint(level)
    x = f[1] - 0.4
    for a, b in ((f[2], -gate), (gate, f[3])):
        SP.fence(part, (x, a), (x, b), h)
    gate_posts(part, x, gate)


def fenced(part, params, level, gate):
    """A cerca em volta do terreno, com a entrada em +X."""
    f = params.footprint(level)
    a = (f[0] + 0.4, f[1] - 0.4, f[2] + 0.4, f[3] - 0.4)
    for p, q in (((a[0], a[2]), (a[1], a[2])), ((a[1], a[3]), (a[0], a[3])), ((a[0], a[3]), (a[0], a[2])), ((a[1], a[2]), (a[1], -gate)), ((a[1], gate), (a[1], a[3]))):
        SP.fence(part, p, q)
    gate_posts(part, a[1], gate)


def gate_posts(part, x, gate):
    for s in (-1, 1):
        R.rounded(part, x, s * gate, 0.35, 0.35, 0.05, D, D + 2.9, "Livery", bevel=0.05)
        part.box((x, s * gate, D + 2.93), (0.5, 0.5, 0.05), "LightPanel")


# --- Nível 3 -----------------------------------------------------------------------------------------------------------------------------

def flower(part):
    """A flor solar: doze pétalas de placas em volta do miolo. O pivô é o eixo de inclinação, e o repouso, de frente para o zênite."""
    rng = seeded("flor")
    r = P.FLOWER_R
    n = 12
    solid_lathe(part, [(0.0, 0.18), (0.80, 0.18), (0.80, 0.46), (0.55, 0.60), (0.0, 0.66)], "GlossWhite", 48)
    part.lathe([(0.56, 0.605), (0.50, 0.632), (0.46, 0.645)], "Accent", 48)
    for k in range(n):
        a = TAU * k / n

        def petal():
            q0, q1 = 0.92, r
            half = lambda q: (0.22 + 1.10 * ((q - q0) / (q1 - q0)) ** 0.85 * (1.0 if q < r * 0.86 else max(0.0, 1 - ((q - r * 0.86) / (r * 0.14)) ** 2.2) ** 0.5 * 0.92 + 0.08)) * 0.985  # noqa: E731
            z = lambda q: 0.34 + 0.055 * (q - q0) + 0.012 * (q - q0) ** 2  # noqa: E731
            qs = [q0 + (q1 - q0) * j / 22 for j in range(23)]
            rim = [Vector((q, -half(q), z(q))) for q in qs] + [Vector((q, half(q), z(q))) for q in reversed(qs)]
            part.grid([[(q, -half(q), z(q) - 0.03), (q, half(q), z(q) - 0.03)] for q in qs][::-1], "GlossWhite")
            part.grid([[(q, -half(q), z(q)), (q, half(q), z(q))] for q in qs], "GlossWhite")
            part.sweep(rim + rim[:1], [0.032] * (len(rim) + 1), "GlossWhite", sides=8)
            rows = 13
            for j in range(rows):               # as células, que acompanham a pétala
                qa, qb = q0 + 0.10 + (q1 - q0 - 0.30) * j / rows, q0 + 0.10 + (q1 - q0 - 0.30) * (j + 1) / rows - 0.018
                m = max(1, round(2 * half((qa + qb) / 2) / 0.36))
                tone = rng.random()
                for i in range(m):
                    e = 0.94
                    ya0, ya1 = half(qa) * e * (-1 + 2 * i / m) + 0.008, half(qa) * e * (-1 + 2 * (i + 1) / m) - 0.008
                    yb0, yb1 = half(qb) * e * (-1 + 2 * i / m) + 0.008, half(qb) * e * (-1 + 2 * (i + 1) / m) - 0.008
                    part.quad([(qa, ya0, z(qa) + 0.012), (qb, yb0, z(qb) + 0.012), (qb, yb1, z(qb) + 0.012), (qa, ya1, z(qa) + 0.012)], "Solar", normal=(0, 0, 1), panel=tone)
            part.beam((0.55, 0, 0.20), (r * 0.80, 0, z(r * 0.80) - 0.07), 0.07, "Metal", height=0.11)
        part.transformed(Matrix.Rotation(a, 4, "Z"), petal)
    part.transformed(Matrix.Rotation(math.radians(-90), 4, "X"), lambda: solid_lathe(part, [(0.0, -0.46), (0.17, -0.46), (0.17, 0.46), (0.0, 0.46)], "Dark", 28))      # o eixo
    for s in (-1, 1):
        part.box((0.0, s * 0.26, 0.10), (0.40, 0.08, 0.34), "Metal")


def flower_stem(part, x, y):
    """O caule fixo da flor: a base, o tronco afilado e o garfo com os mancais."""
    z = D + P.FLOWER_AXIS
    solid_lathe(part, [(2.1, D), (2.1, D + 0.35), (1.75, D + 0.45), (0.62, D + 0.45)], "Concrete", 64, (x, y))
    part.lathe([(1.95, D + 0.40), (1.90, D + 0.425)], "LightPanel", 64, offset=(x, y))
    part.lathe([(0.60, D + 0.45), (0.44, D + 1.0), (0.32, D + 2.4), (0.27, z - 1.1), (0.30, z - 0.62), (0.0, z - 0.62)], "GlossWhite", 40, offset=(x, y))
    part.lathe([(0.283, z - 1.5), (0.284, z - 1.2)], "Livery", 40, offset=(x, y))
    for s in (-1, 1):
        part.box((x, y + s * 0.40, z - 0.36), (0.30, 0.10, 0.62), "GlossWhite")
        part.transformed(Matrix.Translation((x, y + s * 0.40, z)) @ Matrix.Rotation(math.radians(-90 * s), 4, "X"), lambda: solid_lathe(part, [(0.24, -0.05), (0.24, 0.07), (0.0, 0.07)], "Accent", 32))
    part.box((x, y, z - 0.64), (0.36, 0.92, 0.08), "GlossWhite")


def third_generation(part):
    rng = seeded("solar-n3")
    for y in (-22.0, 22.0):
        E.trench(part, [(0.0, y), (4.2, y)], 0.6)
    SP.asphalt(part, 4.2, 5.8, -62.0, 62.0)
    SP.asphalt(part, 37.6, 43.4, -62.0, -15.0)
    SP.asphalt(part, 37.6, 43.4, 15.0, 62.0)
    SP.asphalt(part, 60.0, 75.6, -8.0, 8.0)
    SP.asphalt(part, 55.0, 60.0, -23.5, 23.5)   # a rua que liga a entrada às vias de serviço
    for s in (-1, 1):
        SP.asphalt(part, 43.4, 55.0, *sorted((s * 18.5, s * 23.5)))
    b = P.solid("Baterias3")
    E.gravel(part, *b, rng, stones=0.7)
    for i in range(3):                          # o banco de baterias, que guarda o dia para a noite
        for j in range(6):
            put(part, b[0] + 5.2 + i * 9.8, b[2] + 3.2 + j * 5.9, D, 0, lambda: E.battery(part, True, 7.2))
    for j in range(5):
        E.trench(part, [(b[0] + 1.0, b[2] + 6.15 + j * 5.9), (b[1] - 1.0, b[2] + 6.15 + j * 5.9)], 0.4)
    E.substation_yard(part, P.solid("Trafo3"), 1)
    for k in range(4):                          # inversores, entre o campo e o pavilhão
        put(part, 12.0 + (k % 2) * 6.0, -32.0 + (k // 2) * 8.0, D, 0, lambda: E.inverter(part, 4.6, "GlossWhite"))
        put(part, 12.0 + (k % 2) * 6.0, 6.0 + (k // 2) * 8.0, D, 0, lambda: E.inverter(part, 4.6, "GlossWhite"))
    E.pavilion(part, rng, P.solid("Pavilhao3"), "ENERGIA SOLAR", "solar", ("field", "day", "flow", "wind"))
    f = P.solid("Flores3")                      # o jardim das flores solares
    R.lawn(part, *f, D, rng, density=14.0, hole=lambda x, y: any(math.hypot(x - a, y - c) < 1.7 for a, c in P.FLOWERS))
    for x, y in P.FLOWERS:
        flower_stem(part, x, y)
    for x, y in ((46.5, -57.5), (71.5, -57.5), (71.5, -29.0), (59.5, -29.0), (59.0, -57.0)):
        for _ in range(3):
            shrub(part, x + rng.uniform(-1, 1), y + rng.uniform(-1, 1), D + 0.06, rng.uniform(0.45, 0.75), rng, 260)
    g = P.solid("Jardim3")
    R.lawn(part, *g, D, rng, density=14.0, hole=lambda x, y: math.hypot(x - 59.0, y - 43.0) < 4.5)
    solid_lathe(part, [(5.0, D), (5.0, D + 0.42), (4.55, D + 0.42), (4.55, D + 0.22), (0.0, D + 0.22)], "Concrete", 80, (59.0, 43.0))     # o espelho d'água
    part.lathe([(4.55, D + 0.34), (0.0, D + 0.34)], "Glass", 80, offset=(59.0, 43.0))
    first_panel(part, 59.0, 43.0, rng)
    for dx, dy in ((-11, -12), (11, -12), (-11, 12), (11, 12), (0, 13.5), (-12, 0)):
        put(part, 59.0 + dx, 43.0 + dy, D, rng.uniform(0, 360), lambda: R.tree(part, rng, rng.uniform(5.0, 6.6), rng.uniform(2.0, 2.7)))
    for a in (0, 90, 180, 270):
        put(part, 59.0 + 7.2 * math.cos(math.radians(a)), 43.0 + 7.2 * math.sin(math.radians(a)), D + 0.09, a, lambda: R.bench(part))
    for k in range(6):                          # vagas com carregadores
        SP.paint(part, 62.0 + k * 2.4, 62.08 + k * 2.4, 9.0, 14.0)
        if k < 5:
            R.rounded(part, 63.2 + k * 2.4, 14.6, 0.16, 0.22, 0.04, D, D + 1.5, "GlossWhite", bevel=0.03)
            part.box((63.2 + k * 2.4, 14.37, D + 1.2), (0.2, 0.01, 0.16), "ScreenLine")
    for k, (kind, slot) in ((0, ("hatch", "GlossWhite")), (2, ("suv", "Livery")), (3, ("hatch", "GlossBlue"))):
        put(part, 63.2 + k * 2.4, 9.4, D + 0.01, 90, lambda: car.car(part, kind, slot))
    for k in range(3):
        put(part, 53.6, 13.0 + k * 2.0, D, 0, lambda: R.flag(part, 9.0, ("Livery", "Accent", "Livery2")[k], phase=k * 0.8))
    for x, y, top in P.masts(3):
        T.mast(part, x, y, top, False)
    put(part, 6.9, -10.0, D, 0, lambda: E.met_station(part, 6.0))
    for x, y in ((36.6, -20.0), (36.6, 20.0), (44.6, -24.8), (44.6, 24.8), (72.0, -12.0), (72.0, 20.0), (36.8, 61.0), (36.8, -61.0)):
        put(part, x, y, D, 0, lambda: R.lamp_post(part, 7.0))
    front_fence(part, P, 3, 9.0)


def first_panel(part, x, y, rng):
    """No espelho d'água, a primeira placa da empresa, do nível 1, num pedestal: a memória de onde tudo começou."""
    solid_lathe(part, [(0.95, D + 0.22), (0.95, D + 0.75), (0.55, D + 0.90), (0.0, D + 0.90)], "GlossWhite", 48, (x, y))
    part.tube((x, y, D + 0.9), (x, y, D + 2.3), 0.09, "Metal", 20)
    E.module(part, Matrix.Translation((x, y, D + 2.75)) @ Matrix.Rotation(math.radians(90), 4, "Z") @ Matrix.Rotation(math.radians(-35), 4, "X"), *P.TABLE_MODULE, "poly", rng)


# --- Campos: os módulos da expansão -------------------------------------------------------------------------------------------------------

def build_field(f):
    """Um módulo de campo, com a própria laje. Nada marca a borda, para a emenda entre dois módulos sumir."""
    part = artlib.Part(f.asset)
    rng = seeded(f.asset)
    hx, hy = f.size[0] / 2, f.size[1] / 2
    B.slab(part, (-hx, hx, -hy, hy), f.asset)
    if f.kind == "table":
        E.grass_bed(part, -hx, hx, -hy, hy, rng, 9.0)
        for x, y in f.spots:
            table(part, x, y, rng)
    elif f.kind == "flower":
        R.lawn(part, -hx, hx, -hy, hy, D - 0.07, rng, density=14.0, curb=False, hole=lambda x, y: any(math.hypot(x - a, y - b) < 1.7 for a, b in f.spots))
        for x, y in f.spots:
            flower_stem(part, x, y)
        for x, y in ((5.6, -7.5), (-5.6, 7.5), (5.2, -2.6), (-5.2, 2.6)):
            for _ in range(3):
                shrub(part, x + rng.uniform(-0.8, 0.8), y + rng.uniform(-0.8, 0.8), D, rng.uniform(0.4, 0.65), rng, 260)
    elif f.level == 2:
        yr = -hy + P.FIELD_ROAD
        E.gravel(part, -hx, hx, yr, hy, rng, stones=0.8, kerb=False)
        for _ in range(650):
            x, y = rng.uniform(-hx + 0.1, hx - 0.1), rng.uniform(yr + 1.0, hy - 0.1)
            h, g = rng.uniform(0.06, 0.20), rng.uniform(0, TAU)
            part.ribbon([((x - 0.02 * math.cos(g), y - 0.02 * math.sin(g), D), (x + 0.02 * math.cos(g), y + 0.02 * math.sin(g), D)), ((x + rng.uniform(-0.07, 0.07), y + rng.uniform(-0.07, 0.07), D + h),) * 2], "Leaf", panel=rng.uniform(0.1, 0.6))
        SP.asphalt(part, -hx, hx, -hy, yr)
        for k in range(6):                      # meia largura da faixa do meio: a outra metade vem do módulo girado
            SP.paint(part, -hx + 1.0 + k * 4.0, -hx + 3.0 + k * 4.0, -hy, -hy + 0.06)
        E.trench(part, [(-hx, yr + 0.35), (hx, yr + 0.35)], 0.5)
        for x, y in f.spots:
            tracker_posts(part, 2, x, y)
            part.box((x + 0.5, yr + 0.95, D + 0.55), (0.06, 0.06, 1.1), "Metal")        # a caixa de junção da fileira
            R.rounded(part, x + 0.5, yr + 0.95, 0.32, 0.12, 0.02, D + 0.75, D + 1.45, "Body", bevel=0.015)
    else:
        E.gravel(part, -hx, hx, -hy + 1.2, hy - 1.2, rng, "Body", 1.1, size=(0.04, 0.10), kerb=False)     # pedra branca
        for s in (-1, 1):
            E.trench(part, [(-hx, s * (hy - 0.3)), (hx, s * (hy - 0.3))], 0.5)
        for x, y in f.spots:
            tracker_posts(part, 3, x, y)
    over = max(max(abs(v.co.x) - hx, abs(v.co.y) - hy) for v in part.bm.verts if v.co.z > D + 0.05)
    print(f"{f.asset}: {f.kw:.1f} kW; passa {max(over, 0.0):.3f} m da borda")
    if over > 0.02:
        raise SystemExit(f"{f.asset}: invade o módulo vizinho")
    obj = part.build(mirror_y=K.FBX_MIRROR_Y)
    for name, loc in f.sockets.items():
        artlib.socket(obj, name, loc, K.FBX_MIRROR_Y)
    return obj


def build_fence():
    """Trecho de cerca de FENCE_STEP ao longo de +Y, com o mourão só no começo: num contorno fechado, o próximo trecho traz o seu. O
    pivô é o pé do mourão, no chão do sítio, e os fios do alto inclinam para +X, o lado de fora."""
    part = artlib.Part(P.FENCE_ASSET)
    SP.fence(part, (0.0, 0.0), (0.0, P.FENCE_STEP), end=False)
    return part.build(mirror_y=K.FBX_MIRROR_Y)


BUILD = {1: first_generation, 2: second_generation, 3: third_generation}


# --- Montagem ---------------------------------------------------------------------------------------------------------------------------

def build_level(level):
    part = artlib.Part(P.asset(level))
    B.slab(part, P.footprint(level), f"solar{level}")
    BUILD[level](part)
    if level == 1:
        for x, y, top in P.masts(1):
            T.mast(part, x, y, top, False)
    check_views(part, P, level)
    m = K.FBX_MIRROR_Y
    obj = part.build(mirror_y=m)
    for bay in P.bays(level):
        artlib.socket(obj, f"{P.SOCKET_PREFIX}{bay.name}", (bay.x_engines, bay.y, bay.rocket.axis_z), m)
    for name, (loc, _) in P.logo_sockets(level).items():
        artlib.socket(obj, name, loc, m)
    return obj


def check_views(part, params, level):
    """De cada ponto de vista, livre, enxerga-se pelo menos 1,5 m de interior."""
    tree = BVHTree.FromBMesh(part.bm)
    for bay in params.bays(level):
        eye = Vector((bay.x_engines, bay.y, bay.rocket.axis_z))
        near = tree.find_nearest(eye)[3]
        deep = sorted(tree.ray_cast(eye, Vector((-1, dy, dz)).normalized())[3] or 99.0 for dy in (-0.3, -0.1, 0.1, 0.3) for dz in (-0.05, 0.15))
        print(f"{params.asset(level)} vista {bay.name}: folga {near:.2f} m, profundidade {deep[len(deep) // 2]:.1f} m")
        if near < 0.3 or deep[len(deep) // 2] < 1.5:
            raise SystemExit(f"{params.asset(level)}: a vista {bay.name} está encoberta")


def build_piece(name):
    part = artlib.Part(name)
    if name == P.FLOWER_ASSET:
        flower(part)
        fixed = artlib.Part("caule")
        flower_stem(fixed, 0.0, 0.0)
        swing, pivot = range(-int(P.FLOWER_SWING), int(P.FLOWER_SWING) + 1, 5), (0.0, 0.0, D + P.FLOWER_AXIS)
        ignore = 0.62
    else:
        level = next(n for n, t in P.TRACKERS.items() if t.asset == name)
        tracker(part, level)
        t = P.TRACKERS[level]
        xs, zs = [abs(v.co.x) for v in part.bm.verts], [v.co.z for v in part.bm.verts]
        print(f"{name}: meia largura {max(xs):.2f} m, de {min(zs):.2f} a {max(zs):.2f} m do eixo")
        fixed = artlib.Part("estacas")
        tracker_posts(fixed, level, 0.0, 0.0)
        swing, pivot = range(-int(t.swing), int(t.swing) + 1, 5), (0.0, 0.0, D + t.axis)
        ignore = 0.0
        low = min((Matrix.Rotation(math.radians(a), 4, "Y") @ v.co).z for a in (-t.swing, t.swing) for v in part.bm.verts) + t.axis
        print(f"{name}: a borda passa a {low:.2f} m do piso no fim do curso")
        if low < 0.4:
            raise SystemExit(f"{name}: encosta no piso")
    if name == P.FLOWER_ASSET:                  # o garfo e o eixo se tocam dentro do mancal
        PP.sweep_check(name, fixed, part, pivot, "Y", list(swing), ignore)
    else:
        axis_check(name, fixed, part, pivot, swing, 0.30 if level == 3 else 0.18)
    fixed.bm.free()
    return part.build(mirror_y=K.FBX_MIRROR_Y)


def axis_check(what, fixed, piece, pivot, angles, ignore):
    """Como o sweep_check, mas o que se ignora é um cilindro em volta do eixo Y: a fileira tem um mancal em cada estaca."""
    still = PP.triangulated(fixed.bm)
    tree = BVHTree.FromBMesh(still)
    base = PP.triangulated(piece.bm)
    for deg in angles:
        moving = base.copy()
        moving.transform(Matrix.Translation(pivot) @ Matrix.Rotation(math.radians(deg), 4, "Y"))
        moving.faces.ensure_lookup_table()
        for i, j in BVHTree.FromBMesh(moving).overlap(tree):
            f, g = moving.faces[i], still.faces[j]
            for q in (*PP.crossings(f, g), *PP.crossings(g, f)):
                if math.hypot(q.x - pivot[0], q.z - pivot[2]) > ignore:
                    raise SystemExit(f"{what}: bate a {deg}° em ({q.x:.2f}, {q.y:.2f}, {q.z:.2f}), {fixed.slots[g.material_index]}")
        moving.free()
    still.free()
    base.free()
    print(f"{what}: livre de {angles[0]}° a {angles[-1]}°")


# --- Revisão ------------------------------------------------------------------------------------------------------------------------------

# As fazendas das imagens: o nível do centro e os campos, (módulo, colunas a partir da borda do centro, começo em x, linhas em y, giro)
def farm(level):
    """Os campos de uma fazenda de exemplo, (Field, x, y, giro em graus), nas coordenadas do centro."""
    f1, f2, f3, fl = P.FIELDS
    e = P.FOOTPRINTS[level][0]

    def grid(f, x_edge, cols, ys, yaw=lambda y: 0):
        return [(f, x_edge - f.size[0] * (c + 0.5), y, yaw(y)) for c in range(cols) for y in ys]
    if level == 1:
        return grid(f1, e, 2, (-11.0, 11.0))
    if level == 2:
        return grid(f2, e, 3, (-22.0, 22.0), lambda y: 180 if y < 0 else 0) + grid(f1, e - 72.0, 1, (-11.0, 11.0))
    out = grid(f3, e, 4, (-44.0, 0.0, 44.0)) + grid(f3, e - 80.0, 2, (44.0,))      # no nível 3, todos os modelos juntos
    out += grid(f2, e - 80.0, 2, (-44.0, 0.0), lambda y: 180 if y < -20 else 0)
    return out + grid(fl, e - 120.0, 2, (33.0, 55.0)) + grid(f1, e - 128.0, 2, (-55.0, -33.0, -11.0, 11.0))


def outline(level, fields):
    """Os trechos de cerca em volta do conjunto: cada lado de um retângulo, em passos de FENCE_STEP, sem vizinho do outro lado. A frente do
    centro fica de fora, porque já vem com a cerca e a entrada. Devolve (x, y, giro em graus) do começo de cada trecho."""
    f = P.FOOTPRINTS[level]
    rects = [f] + [(x - a.size[0] / 2, x + a.size[0] / 2, y - a.size[1] / 2, y + a.size[1] / 2) for a, x, y, _ in fields]
    inside = lambda x, y: any(r[0] < x < r[1] and r[2] < y < r[3] for r in rects)  # noqa: E731
    st, out = P.FENCE_STEP, []
    for k, (x0, x1, y0, y1) in enumerate(rects):
        for j in range(round((y1 - y0) / st)):
            y = y0 + j * st
            if k and not inside(x1 + 0.1, y + st / 2):
                out.append((x1, y, 0))
            if not inside(x0 - 0.1, y + st / 2):
                out.append((x0, y + st, 180))
        for j in range(round((x1 - x0) / st)):
            x = x0 + j * st
            if not inside(x + st / 2, y1 + 0.1):
                out.append((x + st, y1, 90))
            if not inside(x + st / 2, y0 - 0.1):
                out.append((x, y0, -90))
    return out


def place(pieces):
    """Monta as fazendas de exemplo como o jogo faria, com as fileiras e as flores viradas para o Sol das imagens."""
    flip = -1 if K.FBX_MIRROR_Y else 1
    out = {n: [] for n in P.LEVELS}
    sun = {"Tracker": Matrix.Rotation(math.radians(38), 4, "Y"), "Flower": Matrix.Rotation(math.radians(-flip * 30), 4, "Z") @ Matrix.Rotation(math.radians(48), 4, "Y")}

    def add(level, src, x, y, z, rot):
        o = bpy.data.objects.new(f"Posto_{src.name}", src.data)
        o.matrix_world = Matrix.Translation((x, flip * y, z)) @ rot
        bpy.context.scene.collection.objects.link(o)
        o.hide_render = True
        out[level].append(o)
    moving = {"Tracker": lambda lv: pieces[P.TRACKERS[lv].asset], "Flower": lambda lv: pieces[P.FLOWER_ASSET]}
    for level in P.LEVELS:
        for sock, (p, _) in P.logo_sockets(level).items():
            if sock.startswith("Flower_"):
                add(level, pieces[P.FLOWER_ASSET], *p, sun["Flower"])
        fields = farm(level)
        for f, x, y, yaw in fields:
            add(level, pieces[f.asset], x, y, 0.0, Matrix.Rotation(math.radians(flip * yaw), 4, "Z"))
            s = -1 if yaw == 180 else 1
            for sock, p in f.sockets.items():   # as peças móveis não giram com o módulo: o Sol é o mesmo
                kind = sock.split("_")[0]
                add(level, moving[kind](f.level), x + s * p[0], y + s * p[1], p[2], sun[kind])
        for x, y, yaw in outline(level, fields):
            add(level, pieces[P.FENCE_ASSET], x, y, 0.0, Matrix.Rotation(math.radians(flip * yaw), 4, "Z"))
        print(f"fazenda do nível {level}: {len(fields)} campos, {sum(f.kw for f, *_ in fields):.0f} kW")
    return out


SHOTS = {
    1: [("N1", (50.0, -42.0, 24.0), (-2.0, 0.0, 0.5), 28), ("N1_mesas", (1.0, -20.5, 2.6), (-13.0, -6.0, 1.3), 24, 0.1), ("N1_conteiner", (19.5, -13.6, 2.3), (12.0, -10.2, 1.5), 22, 0.5),
        ("N1_placa", (3.0, -12.5, 2.6), (-1.5, -6.5, 1.4), 34, 0.0)],
    2: [("N2", (92.0, -80.0, 46.0), (-8.0, 0.0, 0.0), 28), ("N2_fileiras", (21.0, -1.0, 5.0), (-25.0, 16.0, 1.0), 24, 0.1), ("N2_controle", (51.0, -5.5, 2.8), (38.0, 1.0, 2.2), 20, 0.7),
        ("N2_inversores", (46.0, 13.0, 3.4), (36.0, 24.0, 1.3), 26, 0.1), ("N2_trafo", (47.0, -20.0, 5.0), (34.0, -31.0, 3.0), 26, 0.1), ("N2_cima", (-6.0, 0.0, 165.0), (-6.0, 0.1, 0.0), 36)],
    3: [("N3", (120.0, -125.0, 78.0), (-28.0, -4.0, 0.0), 27), ("N3_expansao", (-195.0, 95.0, 48.0), (-95.0, 4.0, 0.0), 28), ("N3_pavilhao", (70.0, -9.0, 4.0), (40.0, 1.0, 3.6), 24, 0.2), ("N3_sala", (51.2, -2.5, 3.2), (30.0, 0.8, 2.0), 18, 0.8),
        ("N3_flores", (80.0, -66.0, 5.5), (57.0, -42.0, 4.2), 28, 0.1), ("N3_campo_flores", (-112.0, 70.0, 7.0), (-136.0, 46.0, 3.4), 26, 0.0), ("N3_emenda", (-74.0, 15.0, 7.0), (-92.0, 30.0, 1.0), 24, 0.0),
        ("N3_robo", (4.0, -26.0, 5.2), (-5.2, -27.0, 2.4), 30, 0.1), ("N3_baterias", (42.0, 20.0, 6.0), (20.0, 42.0, 1.5), 26, 0.0), ("N3_jardim", (59.0, 33.5, 4.2), (59.0, 43.0, 1.9), 24, 0.1),
        ("N3_cima", (-42.0, 0.0, 285.0), (-42.0, 0.1, 0.0), 38)],
}


def review(objs, pieces):
    posted = place(pieces)
    for o in pieces.values():
        o.hide_render = True
    shoot = B.review_scene(objs, sun_yaw=60.0)
    only = next((v.split("=")[1].split(",") for v in sys.argv if v.startswith("--shots=")), [])
    for o in objs:
        level = next(n for n in P.LEVELS if o.name == P.asset(n))
        for q in [o] + posted[level]:
            q.hide_render = False
        for name, *view in SHOTS[level]:
            if not only or name in only:
                shoot(OUT / f"review_solar_{name}.png", *view)
        for q in [o] + posted[level]:
            q.hide_render = True


def finish(obj, args):
    lo = [min(v.co[i] for v in obj.data.vertices) for i in range(3)]
    hi = [max(v.co[i] for v in obj.data.vertices) for i in range(3)]
    print(f"{obj.name:28s} tri={artlib.triangle_count(obj):8d}  min={[round(c, 3) for c in lo]} max={[round(c, 3) for c in hi]}  slots={[m.name for m in obj.data.materials]}")
    if "--no-export" not in args:
        print("  ->", export(obj))
    for child in obj.children:
        child.name = f"{obj.name}:{child.name}"
    return obj


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    artlib.reset_scene()
    OUT.mkdir(parents=True, exist_ok=True)
    only = next((a.split("=")[1].split(",") for a in args if a.startswith("--nivel=")), None)
    pieces = {n: finish(build_piece(n), args) for n in [t.asset for t in P.TRACKERS.values()] + [P.FLOWER_ASSET]}
    pieces.update({f.asset: finish(build_field(f), args) for f in P.FIELDS})
    pieces[P.FENCE_ASSET] = finish(build_fence(), args)
    built = [finish(build_level(n), args) for n in P.LEVELS if not only or str(n) in only]
    if "--review" in args:
        review(built, pieces)


if __name__ == "__main__":
    main()
