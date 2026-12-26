"""Gera as construções de apoio, de nível único (SM_Support_Gatehouse, _Substation e _FireStation), a cancela
(SM_Support_Barrier_Arm) e os veículos dos bombeiros (SM_Support_FireEngine, _CrashTender e _Ambulance), e exporta um FBX por
peça em Intermediate/Art/.

    blender -b -P Tools/Art/build_support.py               # só os FBX
    blender -b -P Tools/Art/build_support.py -- --review   # FBX e Intermediate/Art/Imagens/revisao/base/apoio/review_support*.png

As cancelas e os veículos são postos nos sockets: na revisão, o gerador os monta no lugar. Medidas em support_params.py; regras em
docs/Arte/ContratoDeModelagem.md, seção Construções de apoio.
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
import build_admin as AD  # noqa: E402
import build_hangar as B  # noqa: E402
import build_mission as M  # noqa: E402
import build_teststand as T  # noqa: E402
import build_tracking as TK  # noqa: E402
import car  # noqa: E402
import fire_trucks as F  # noqa: E402
import kestrel9_params as K  # noqa: E402
import lab_props as X  # noqa: E402
import payload_props as Y  # noqa: E402
import props as R  # noqa: E402
import support_params as P  # noqa: E402
import truck  # noqa: E402
from build_depot import solar  # noqa: E402
from build_kestrel9 import export  # noqa: E402
from build_mission import seeded, shrub  # noqa: E402
from build_teststand import pipe, rail, span  # noqa: E402
from lab_props import solid_lathe  # noqa: E402

OUT = B.OUT
D = P.DECK_Z
FL = D + 0.15
TAU = 2 * math.pi
put = R.put


def asphalt(part, x0, x1, y0, y1, z=0.006):
    part.quad([(x0, y0, D + z), (x1, y0, D + z), (x1, y1, D + z), (x0, y1, D + z)], "Dark", normal=(0, 0, 1))


def paint(part, x0, x1, y0, y1, slot="Body", z=0.012):
    part.quad([(x0, y0, D + z), (x1, y0, D + z), (x1, y1, D + z), (x0, y1, D + z)], slot, normal=(0, 0, 1))


def arrow(part, x, y, way, slot="Body"):
    """Seta no asfalto, no sentido `way` de X."""
    z = D + 0.012
    part.quad([(x - way * 1.4, y - 0.09, z), (x + way * 0.2, y - 0.09, z), (x + way * 0.2, y + 0.09, z), (x - way * 1.4, y + 0.09, z)], slot, normal=(0, 0, 1))
    part.quad([(x + way * 0.2, y - 0.38, z), (x + way * 1.3, y, z), (x + way * 0.2, y + 0.38, z)], slot, normal=(0, 0, 1))


def fence(part, p, q, h=2.4, end=True):
    """Trecho reto de cerca de tela, com três fios inclinados no alto. `end`: com o mourão do fim."""
    p, q = Vector((*p, D)), Vector((*q, D))
    L = (q - p).length
    n = max(1, round(L / 2.5))
    up = Vector((0, 0, 1))
    d = (q - p) / L
    out = Vector((d.y, -d.x, 0))
    for k in range(n + 1 if end else n):
        e = p.lerp(q, k / n)
        part.tube(e, e + up * h, 0.035, "Metal", 8)
        part.tube(e + up * h, e + up * (h + 0.35) + out * 0.28, 0.028, "Metal", 8, caps=True)
        part.box((e.x, e.y, D + 0.05), (0.3, 0.3, 0.10), "Concrete")
    for z in (0.08, h / 2, h):
        part.tube(p + up * z, q + up * z, 0.018, "Metal", 6)
    for t in (0.35, 0.7, 1.0):
        part.tube(p + up * (h + 0.35 * t) + out * 0.28 * t, q + up * (h + 0.35 * t) + out * 0.28 * t, 0.006, "Metal", 4)
    step, hh = 0.14, h - 0.1
    m = int((L + hh) / step)
    for j in range(m):                  # a malha, em diagonais cortadas nos limites
        for s in (-1, 1):
            a = -hh + j * step
            u0, u1 = max(0.0, a), min(L, a + hh)
            if u1 - u0 < 0.05:
                continue
            z0, z1 = u0 - a, u1 - a
            if s < 0:
                z0, z1 = hh - z0, hh - z1
            part.tube(p + d * u0 + up * (0.08 + z0), p + d * u1 + up * (0.08 + z1), 0.0045, "Metal", 3)


# --- A portaria ----------------------------------------------------------------------------------------------------------------

def barrier_arm(part):
    """A cancela: um braço de seção chata, branco e vermelho, com a luz na ponta e o contrapeso. O pivô é o eixo, e ela se estende
    em +Y, na horizontal."""
    L = P.BARRIER_LENGTH
    n = 8
    for k in range(n):
        a, b = 0.35 + (L - 0.35) * k / n, 0.35 + (L - 0.35) * (k + 1) / n
        part.box((0, (a + b) / 2, 0), (0.05, b - a, 0.12), "GlossRed" if k % 2 else "GlossWhite")
    part.box((0, 0.1, 0), (0.09, 0.62, 0.17), "Metal")
    part.box((0, -0.34, 0), (0.12, 0.34, 0.24), "Dark")
    part.tube((-0.10, 0, 0), (0.10, 0, 0), 0.09, "Metal", 24, caps=True)
    for k in range(9):                  # luzes embaixo do braço e a franja de borracha
        part.box((0, 0.65 + k * 0.46, 0.068), (0.03, 0.10, 0.018), "Lamp")
    part.box((0, 0.35 + (L - 0.35) / 2, -0.085), (0.02, L - 0.4, 0.05), "Dark")


def gatehouse(part):
    """O pórtico de entrada: a cobertura em asa sobre quatro faixas, o arco da trajetória, a guarita e a casa de identificação."""
    rng = seeded("portaria")
    x0, x1, y0, y1 = P.solid("Pista")
    asphalt(part, x0, x1, y0 + 0.2, y1 - 0.2)
    for a, b in P.LANES:
        yc = (a + b) / 2
        way = -1 if yc < 0 else 1       # as duas primeiras entram na base (−X)
        for x in (-24.0, 16.0, 27.0):
            arrow(part, x, yc, way)
        xs = P.BARRIER_X + (1.6 if way < 0 else -1.6)
        paint(part, xs - 0.2, xs + 0.2, a + 0.1, b - 0.1)
        for x in (xs + 7.5 * -way, ):   # lombada
            for k in range(8):
                ya, yb = a + (b - a) * k / 8, a + (b - a) * (k + 1) / 8
                part.quad([(x - 0.3, ya, D + 0.01), (x, ya, D + 0.07), (x, yb, D + 0.07), (x - 0.3, yb, D + 0.01)], "Accent" if k % 2 else "Dark", normal=(-0.2, 0, 1))
                part.quad([(x, ya, D + 0.07), (x + 0.3, ya, D + 0.01), (x + 0.3, yb, D + 0.01), (x, yb, D + 0.07)], "Accent" if k % 2 else "Dark", normal=(0.2, 0, 1))
    for xa, xb in ((x0, -11.0), (11.0, x1)):
        for (_, b), (c, _) in ((P.LANES[0], P.LANES[1]), (P.LANES[2], P.LANES[3])):
            for k in range(int((xb - xa) / 3)):
                paint(part, xa + 0.5 + k * 3, xa + 2.0 + k * 3, (b + c) / 2 - 0.07, (b + c) / 2 + 0.07)
        for y in (-0.2, 0.2):
            paint(part, xa, xb, y - 0.07, y + 0.07, "Accent")
    zi = D + P.ISLAND_H
    for k, (a, b) in enumerate(P.ISLANDS):      # ilhas, de ponta redonda, com as balizas
        yc, hw = (a + b) / 2, (b - a) / 2
        R.rounded(part, 0.0, yc, 9.0, hw, min(hw * 0.95, 0.9), D, zi, "Concrete", bevel=0.03)
        for s in (-1, 1):
            for j in range(5):
                part.box((s * (8.2 - j * 0.5), yc, zi + 0.004), (0.26, (b - a) * 0.7, 0.006), "Accent")
            for dy in ((-0.5, 0.5) if hw > 1 else (0.0,)):
                solid_lathe(part, [(0.13, zi), (0.13, zi + 1.0), (0.09, zi + 1.08), (0.0, zi + 1.1)], "Accent", 22, (s * 7.2, yc + dy))
                for z in (0.55, 0.80):
                    solid_lathe(part, [(0.132, zi + z), (0.132, zi + z + 0.1)], "GlossWhite", 22, (s * 7.2, yc + dy))
    for a, _ in P.LANES:                        # os gabinetes das cancelas, os leitores e os apoios
        y = a - 0.30
        xb = P.BARRIER_X
        R.rounded(part, xb + 0.34, y, 0.17, 0.22, 0.04, zi, zi + 1.28, "Livery", bevel=0.03)
        span(part, xb + 0.16, xb + 0.52, y - 0.16, y + 0.16, zi + 0.62, zi + 0.74, "GlossWhite")
        part.tube((xb + 0.09, y, zi + P.BARRIER_Z), (xb + 0.20, y, zi + P.BARRIER_Z), 0.06, "Metal", 20, caps=True)
        beacon_z = zi + 1.28
        solid_lathe(part, [(0.06, beacon_z), (0.06, beacon_z + 0.10), (0.0, beacon_z + 0.13)], "Lamp", 18, (xb + 0.34, y))
        way = -1 if a < 0 else 1
        xr = xb - way * 3.2
        part.tube((xr, y, zi), (xr, y, zi + 1.1), 0.04, "Dark", 14)
        part.transformed(Matrix.Translation((xr, y, zi + 1.2)) @ Matrix.Rotation(math.radians(90 - 90 * way), 4, "Z"), lambda: (R.rounded(part, 0, 0, 0.08, 0.14, 0.03, -0.16, 0.16, "Livery2", bevel=0.02), part.box((-0.082, 0, 0.05), (0.008, 0.18, 0.12), "ScreenLine"), part.box((-0.082, 0, -0.08), (0.008, 0.10, 0.05), "ScreenWarm")))
    for _, b in P.LANES:
        if b + 0.35 < 14:
            yr = b + 0.12                       # a forquilha em que a ponta descansa
            part.tube((P.BARRIER_X, yr, zi), (P.BARRIER_X, yr, zi + P.BARRIER_Z - 0.16), 0.035, "Metal", 12)
            for s in (-1, 1):
                part.beam((P.BARRIER_X, yr, zi + P.BARRIER_Z - 0.18), (P.BARRIER_X + s * 0.07, yr, zi + P.BARRIER_Z - 0.02), 0.03, "Metal")
    booth(part, rng, zi)
    portico(part)
    identification(part, rng)
    special_gate(part)
    entrance_gardens(part, rng)
    M.parking(part, P.solid("Vagas"), seeded("vagas-portaria"), covered=False)
    # cercas até os limites, e os postes das câmeras
    for a, b in (((0.0, -58.6), (0.0, -57.5)), ((0.0, -42.5), (0.0, -24.7)), ((0.0, -21.3), (0.0, -14.3)), ((-0.6, 14.3), (-0.6, 18.0)), ((-0.6, 36.0), (-0.6, 39.6))):
        fence(part, a, b)
    for x, y, yaw in ((9.5, -15.4, 20), (9.5, 15.4, -20), (-9.5, -15.4, 160), (-9.5, 15.4, 200)):
        part.lathe([(0.11, D), (0.07, D + 6.0)], "Metal", 14, offset=(x, y))
        part.transformed(Matrix.Translation((x, y, D + 5.9)) @ Matrix.Rotation(math.radians(yaw), 4, "Z") @ Matrix.Rotation(math.radians(18), 4, "Y"),
                         lambda: (part.box((0.35, 0, 0), (0.5, 0.06, 0.06), "Metal"), R.rounded(part, 0.75, 0, 0.22, 0.09, 0.03, -0.09, 0.09, "GlossWhite", bevel=0.02), part.box((0.975, 0, 0), (0.012, 0.13, 0.12), "GlossBlack")))
    for x in (-20.0, 24.0):
        for y in (-14.6, 14.6):
            put(part, x, y, D, 0, lambda: R.lamp_post(part, 7.0))


def booth(part, rng, zi):
    """A guarita, na ilha do meio: uma cabine de vidro de cantos redondos, aberta à vista pela frente."""
    x0, x1, hw, h = -3.2, 2.2, 1.35, 2.9
    R.rounded(part, (x0 + x1) / 2, 0, (x1 - x0) / 2 + 0.1, hw + 0.1, 0.3, zi, zi + 0.08, "Livery2")
    z = zi + 0.08
    for s in (-1, 1):
        span(part, x0 + 0.25, x1 - 0.2, s * hw - 0.05, s * hw + 0.05, z, z + 0.95, "Livery")
        span(part, x0 + 0.25, x1 - 0.2, s * hw - 0.02, s * hw + 0.02, z + 0.95, z + h - 0.35, "Glass") if s > 0 else None
        for k in range(5):
            part.box((x0 + 0.25 + k * (x1 - x0 - 0.45) / 4, s * hw, z + h / 2), (0.07, 0.10, h), "Metal")
        span(part, x0 + 1.4, x0 + 2.6, s * (hw + 0.02), s * (hw + 0.35), z + 0.95, z + 1.0, "Metal")     # o balcão de passar documentos
    span(part, x0 - 0.02, x0 + 0.08, -hw, hw, z, z + h, "Livery")
    span(part, x0 + 0.08, x0 + 0.10, -hw + 0.05, hw - 0.05, z, z + h - 0.3, "Oak")
    for y in (-hw, 0.0, hw):
        part.box((x1, y, z + h / 2), (0.08, 0.08, h), "Metal")
    span(part, x1 - 0.05, x1 + 0.05, -hw, hw, z, z + 0.55, "Livery")
    part.box((x1, 0, z + 0.95), (0.06, 2 * hw, 0.06), "Metal")
    R.rounded(part, (x0 + x1) / 2, 0, (x1 - x0) / 2 + 0.55, hw + 0.45, 0.4, z + h - 0.02, z + h + 0.22, "GlossWhite", bevel=0.05)
    span(part, x0 + 0.5, x1 - 0.5, -0.08, 0.08, z + h - 0.05, z + h - 0.02, "LightPanel")
    # dentro: a bancada em L, os monitores das câmeras e a cadeira
    span(part, x0 + 0.12, x0 + 0.72, -hw + 0.1, hw - 0.1, z + 0.72, z + 0.76, "Oak")
    for s in (-1, 1):
        part.box((x0 + 0.42, s * (hw - 0.2), z + 0.36), (0.5, 0.04, 0.72), "Body")
    for k, kind in enumerate(("map", "launch", "text")):
        put(part, x0 + 0.34, -0.80 + k * 0.80, z + 0.76, (12, 0, -12)[k], lambda: R.monitor(part, 0.62, 0.38, kind, rng))
    part.box((x0 + 0.62, 0.0, z + 0.775), (0.14, 0.44, 0.02), "Dark")
    R.mug(part, x0 + 0.60, 0.62, z + 0.76, "Accent")
    put(part, x0 + 1.35, 0.1, z, 15, lambda: R.chair(part))
    put(part, x0 + 0.12, 0.0, z + 1.55, 0, lambda: (span(part, -0.01, 0.0, -0.95, 0.95, -0.03, 0.68, "Dark"), R.screen(part, R.flat(0.004), -0.92, 0.92, 0.0, 0.65, "map", rng)))


def portico(part):
    """A cobertura em asa, sobre pilares em Y, e o arco que desenha a trajetória de um foguete, com ele no alto."""
    hx, hy = 8.0, 17.0
    f = lambda x, y: D + 6.1 + 0.9 * (abs(x) / hx) ** 2 + 1.5 * (abs(y) / hy) ** 2.2  # noqa: E731
    e = lambda y: hx * (1 - 0.22 * (abs(y) / hy) ** 2)  # noqa: E731  a planta estreita nas pontas
    ys = [-hy + 2 * hy * k / 48 for k in range(49)]
    us = [-1 + 2 * k / 20 for k in range(21)]
    th = lambda u: 0.12 + 0.50 * (1 - abs(u) ** 3)  # noqa: E731
    low = [[(u * e(y), y, f(u * e(y), y)) for y in ys] for u in us]
    top = [[(u * e(y), y, f(u * e(y), y) + th(u)) for y in ys] for u in us]
    part.grid(top, "GlossWhite")
    part.grid([r[::-1] for r in low], "Oak")
    for a, b, n in ((low[-1], top[-1], (1, 0, 0)), (low[0], top[0], (-1, 0, 0)), ([r[0] for r in low], [r[0] for r in top], (0, -1, 0)), ([r[-1] for r in low], [r[-1] for r in top], (0, 1, 0))):
        for p, q, r, s in zip(a, a[1:], b[1:], b):
            part.quad([p, q, r, s], "Livery", normal=n)
    part.sweep([(1.004 * e(y), y, f(e(y), y) + 0.06) for y in ys], [0.05] * 49, "LightPanel", sides=6)
    for y in (-10.1, -3.9, 3.9, 10.1):          # rasgos de luz sobre as faixas
        pts = [(x, f(x, y) - 0.02) for x in (-5.0 + k for k in range(11))]
        part.grid([[(x, y + s * 0.16, z) for x, z in pts] for s in (1, -1)], "LightPanel")
    for y in (-13.1, -7.0, 7.0, 13.1):          # pilares em Y
        for s in (-1, 1):
            part.beam((s * 5.2, y, D + P.ISLAND_H), (s * 5.2, y, D + 3.4), 0.42, "GlossWhite", height=0.42)
            for d in (-1, 1):
                x = s * 5.2 + d * 1.5
                part.beam((s * 5.2, y, D + 3.3), (x, y, f(x, y) + 0.05), 0.26, "GlossWhite", height=0.36)
    R.sign(part, "ORBITAL VENTURES", 7.7, 0.0, D + 8.25, 1.75, "Livery", depth=0.25)
    for k in range(10):
        y = -8.1 + k * 1.8
        part.beam((7.45, y, f(7.4, y) + 0.1), (7.6, y, D + 7.55), 0.06, "Metal")
    # o arco: sai do chão de um lado, sobe e se deita no alto
    z_top = P.ARCH_H
    pts, rad = [], []
    for k in range(61):
        t = k / 60
        y = -23.0 + 34.0 * t ** 1.25
        z = D + (z_top - D) * math.sin(math.pi / 2 * t) ** 0.75
        pts.append((-1.0, y, z))
        rad.append(0.75 * (1 - t) ** 1.1 + 0.10)
    part.sweep(pts, rad, "Livery", sides=28, shape=lambda a: 1.0)
    part.sweep([(x + 0.0, y, z) for x, y, z in pts], [r * 1.02 if 8 < k < 12 or 14 < k < 16 else r * 0.5 for k, r in enumerate(rad)], "Accent", sides=28)
    solid_lathe(part, [(1.6, D), (1.6, D + 0.35), (1.1, D + 0.45), (0.0, D + 0.45)], "Concrete", 44, (-1.0, -23.0))
    part.lathe([(1.61, D + 0.12), (1.61, D + 0.18)], "LightPanel", 44, offset=(-1.0, -23.0))
    d = (Vector(pts[-1]) - Vector(pts[-3])).normalized()
    up = Matrix.Translation(Vector(pts[-1]) - d * 0.1) @ d.to_track_quat("Z", "X").to_matrix().to_4x4()
    part.transformed(up, lambda: small_rocket(part, 5.2))
    part.tube((-1.0, pts[-1][1] - 1.2, f(-1.0, 9.8) + 0.4), (-1.0, pts[-1][1] - 1.2, pts[-3][2] - 0.02), 0.09, "GlossWhite", 16)
    top_ = Vector((-1.0, pts[-1][1] - 1.2, P.top_z(P.GATE)))
    part.tube((top_.x, top_.y, pts[-3][2] - 0.05), top_, 0.035, "Metal", 10, caps=True)
    solid_lathe(part, [(0.0, top_.z - 0.35), (0.12, top_.z - 0.32), (0.12, top_.z - 0.12), (0.0, top_.z - 0.06)], "Lamp", 16, (top_.x, top_.y))


def small_rocket(part, h):
    """Foguete estilizado, com o bocal em z = 0."""
    r = h * 0.085
    solid_lathe(part, [(r * 0.75, 0.0), (r * 0.45, h * 0.06), (r, h * 0.08), (r, h * 0.66)] + [(r * math.cos(math.pi / 2 * k / 12) ** 0.75, h * (0.66 + 0.34 * math.sin(math.pi / 2 * k / 12))) for k in range(1, 12)] + [(0.0, h)], "GlossWhite", 36)
    solid_lathe(part, [(r * 1.01, h * 0.30), (r * 1.01, h * 0.36)], "Livery", 36)
    solid_lathe(part, [(r * 1.01, h * 0.58), (r * 1.01, h * 0.62)], "Accent", 36)
    for k in range(4):
        part.prism([(r * 0.9, h * 0.08), (r * 0.9, h * 0.26), (r * 2.1, h * 0.06), (r * 2.1, h * 0.0)], TAU * k / 4 + math.pi / 4, r * 0.12, "Livery")


def identification(part, rng):
    """A casa de identificação: a recepção de vidro, os bancos da espera, as catracas e os armários."""
    x0, x1, y0, y1 = P.solid("Identificacao")
    x1 = 0.0
    h = 3.9
    top = FL + h
    yc = (y0 + y1) / 2
    span(part, x0, x1 + 0.9, y0, y1, D, FL, "Concrete")
    xb = -9.0
    span(part, x0, xb, y0, y1, FL, top, "Body")
    for y, s in ((y0, 1), (y1, -1)):
        span(part, xb, x1, y, y + s * 0.3, FL, top, "Body")
        span(part, x0 + 1.5, xb - 1.0, y - 0.03, y + 0.03, FL + 1.1, FL + 2.7, "Glass")
        for k in range(5):
            part.box((x0 + 1.5 + k * (xb - x0 - 2.5) / 4, y - s * 0.05, FL + 1.9), (0.08, 0.10, 1.7), "Metal")
    span(part, x0 - 0.04, x0, y0 + 2.0, y1 - 6.0, FL + 1.1, FL + 2.7, "Glass")
    for k in range(8):
        part.box((x0 - 0.06, y0 + 2.0 + k * (y1 - y0 - 8.0) / 7, FL + 1.9), (0.10, 0.08, 1.7), "Metal")
    span(part, x0 - 0.06, x0, y1 - 4.2, y1 - 3.0, FL, FL + 2.3, "Livery")
    span(part, xb, xb + 0.08, y0 + 0.3, y1 - 0.3, FL, top, "Oak")
    span(part, xb, x1 - 0.2, y0 + 0.3, y1 - 0.3, FL, FL + 0.02, "GlossWhite")
    span(part, x0 - 0.5, x1 + 2.4, y0 - 0.5, y1 + 0.5, top, top + 0.35, "GlossWhite")
    span(part, x1 + 2.4, x1 + 2.48, y0 - 0.5, y1 + 0.5, top - 0.04, top + 0.40, "Livery")
    solar(part, x0 + 0.5, x1 - 1.5, y0 + 1.0, y1 - 1.0, top + 0.5, 5, 9, tilt=0.5)
    for s in (-1, 1):
        part.tube((x1 + 2.0, yc + s * 8.2, D), (x1 + 2.0, yc + s * 8.2, top), 0.11, "GlossWhite", 20)
    for k in range(4):
        for j in range(3):
            span(part, -7.6 + j * 2.6, -6.2 + j * 2.6, y0 + 2.6 + k * 4.2 - 0.12, y0 + 2.6 + k * 4.2 + 0.12, top - 0.05, top - 0.01, "LightPanel")
    for k in range(13):
        part.box((x1 - 0.15, y0 + 0.3 + (y1 - y0 - 0.6) * k / 12, (FL + top) / 2), (0.12, 0.07, h), "Metal")
    part.box((x1 - 0.15, yc, FL + 2.6), (0.10, y1 - y0 - 0.6, 0.07), "Metal")
    R.sign(part, "IDENTIFICAÇÃO", x1 + 2.5, yc, top + 0.82, 0.85, "Livery", depth=0.10)
    # o balcão, com quatro postos
    xc = xb + 1.9
    span(part, xc - 0.35, xc + 0.35, yc - 5.2, yc + 2.4, FL, FL + 1.05, "Livery")
    span(part, xc - 0.42, xc + 0.45, yc - 5.3, yc + 2.5, FL + 1.05, FL + 1.10, "GlossWhite")
    span(part, xc + 0.35, xc + 0.36, yc - 5.2, yc + 2.4, FL + 0.12, FL + 0.18, "LightPanel")
    for k in range(4):
        y = yc - 4.3 + k * 1.9
        put(part, xc - 0.12, y, FL + 1.10, 0, lambda: R.monitor(part, 0.46, 0.28, R.KINDS[k], rng))
        put(part, xc - 1.0, y, FL, 180 + rng.uniform(-20, 20), lambda: R.chair(part))
        part.tube((xc + 0.25, y + 0.5, FL + 1.10), (xc + 0.25, y + 0.5, FL + 1.35), 0.012, "Metal", 8)      # a câmera do crachá
        car.put_ball(part, (xc + 0.25, y + 0.5, FL + 1.40), (0.05, 0.05, 0.05), "Dark", seg=14)
    put(part, xb + 0.09, yc - 1.4, FL + 1.75, 0, lambda: (span(part, -0.01, 0.0, -2.2, 2.2, -0.04, 1.34, "Dark"), R.screen(part, R.flat(0.004), -2.15, 2.15, 0.0, 1.30, "map", rng)))
    for k in range(4):                          # catracas
        y = yc + 3.6 + k * 1.05
        R.rounded(part, xc, y, 0.55, 0.09, 0.06, FL + 0.02, FL + 1.02, "Metal", bevel=0.03)
        part.box((xc + 0.3, y, FL + 1.03), (0.12, 0.06, 0.012), "ScreenLine")
        if k < 3:
            part.box((xc, y + 0.30, FL + 0.65), (0.03, 0.38, 0.7), "Livery")
    for k in range(3):
        put(part, -1.9, yc - 5.6 + k * 2.9, FL + 0.02, 180, lambda: AD.sofa(part, 2.2, "Livery"))
    for y in (yc - 7.6, yc + 7.4):
        AD.planter(part, -1.6, y, FL + 0.02, 0.6, 0.42, rng)


def special_gate(part):
    """A via das cargas grandes, separada das outras, e o portão dela: duas folhas de correr, por onde passa um estágio de foguete."""
    x0, x1, y0, y1 = P.solid("Cargas")
    asphalt(part, x0, x1, y0, y1)
    for y in (y0 + 0.5, y1 - 0.5):
        paint(part, x0, x1, y - 0.07, y + 0.07)
    for k in range(round((x1 - x0) / 4)):
        paint(part, x0 + 0.8 + k * 4, x0 + 2.8 + k * 4, (y0 + y1) / 2 - 0.08, (y0 + y1) / 2 + 0.08, "Accent")
    ya, yb, ym = y0 + 0.4, y1 - 0.4, (y0 + y1) / 2
    span(part, -0.10, 0.10, ya, yb, D, D + 0.03, "Metal")
    for a, b in ((ya + 0.3, ym - 0.06), (ym + 0.06, yb - 0.3)):
        for z in (0.22, 1.5, 2.9):
            part.box((0, (a + b) / 2, D + z), (0.10, b - a, 0.12), "Livery")
        n = round((b - a) / 0.16)
        for k in range(n + 1):
            part.box((0, a + (b - a) * k / n, D + 1.56), (0.035, 0.035, 2.75), "Livery")
        for y in (a + 0.06, b - 0.06):
            part.box((0, y, D + 1.56), (0.12, 0.12, 2.85), "Livery")
        for y in (a + 0.8, b - 0.8):
            part.tube((-0.05, y, D + 0.12), (0.05, y, D + 0.12), 0.10, "Dark", 20, caps=True)
        part.box((0.06, (a + b) / 2, D + 1.8), (0.02, 3.4, 0.75), "GlossWhite")
        R.sign(part, "CARGAS ESPECIAIS", 0.075, (a + b) / 2, D + 1.8, 0.34, "Livery", depth=0.015)
    for y in (ya - 0.2, yb + 0.2):
        part.box((-0.35, y, D + 1.7), (0.36, 0.36, 3.4), "GlossWhite")
        solid_lathe(part, [(0.09, D + 3.4), (0.09, D + 3.55), (0.0, D + 3.6)], "Lamp", 18, (-0.35, y))


def entrance_gardens(part, rng):
    """Os jardins de fora: a maquete grande do Kestrel 9 de um lado e o muro com o nome da base do outro."""
    for name in ("JardimNorte", "JardimSul"):
        x0, x1, y0, y1 = P.solid(name)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        north = name == "JardimNorte"
        hole = (lambda x, y: math.hypot(x - cx, y - cy) < 5.0 or (abs(y - cy) < 1.2 and x > cx)) if north else (lambda x, y: abs(x - cx - 6.0) < 1.1 and abs(y - cy) < 7.5)
        R.lawn(part, x0, x1, y0, y1, D, rng, density=22.0, hole=hole)
        if north:
            solid_lathe(part, [(4.0, D), (4.0, D + 0.3), (3.0, D + 0.3), (3.0, D + 0.6), (0.0, D + 0.6)], "Concrete", 72, (cx, cy))
            part.lathe([(3.01, D + 0.40), (3.01, D + 0.48)], "LightPanel", 72, offset=(cx, cy))
            put(part, cx, cy, D + 0.6, 0, lambda: AD.rocket_model(part, 15.0))
            spots = ((-9.5, -7.5), (-9.5, 7.5), (9.5, -7.5), (9.5, 7.5), (0, -8.2), (0, 8.2))
            for k in range(4):
                a = math.radians(45 + 90 * k)
                put(part, cx + 4.5 * math.cos(a), cy + 4.5 * math.sin(a), D, math.degrees(a) + 180, lambda: R.bench(part))
        else:
            xw = cx + 6.0                       # o muro curvo com o letreiro
            span(part, xw - 0.35, xw + 0.25, cy - 7.2, cy + 7.2, D, D + 2.3, "Concrete")
            span(part, xw - 0.45, xw + 0.35, cy - 7.3, cy + 7.3, D + 2.3, D + 2.42, "Livery")
            R.sign(part, "BASE DE LANÇAMENTO", xw + 0.30, cy, D + 1.45, 1.02, "GlossWhite", depth=0.10)
            span(part, xw + 0.5, xw + 0.7, cy - 6.6, cy + 6.6, D + 0.03, D + 0.10, "LightPanel")
            R.hedge(part, xw - 1.5, xw - 0.6, cy - 7.0, cy + 7.0, D, 1.0, rng)
            for k in range(14):
                shrub(part, xw + 1.4, cy - 6.5 + k, D, rng.uniform(0.3, 0.45), rng, 170)
            spots = ((-9.5, -7.5), (-9.5, 7.5), (-9.5, 0), (-2.5, -8.0), (-2.5, 8.0), (-3.0, 0.5))
            for k in range(3):
                put(part, cx - 0.5, cy - 4.0 + k * 4.0, D, 0, lambda: R.flag(part, 11.0, ("Livery", "Accent", "Livery2")[k], phase=k * 0.8))
        for dx, dy in spots:
            put(part, cx + dx, cy + dy, D, rng.uniform(0, 360), lambda: R.tree(part, rng, rng.uniform(5.0, 7.0), rng.uniform(2.0, 2.7)))


# --- A subestação ---------------------------------------------------------------------------------------------------------------

PHASE = 2.9                                 # distância entre as fases
BAYS = (-11.0, 11.0)                        # eixos dos dois vãos


def insulator(part, a, b, r=0.13, slot="Oak"):
    """Isolador de saias entre dois pontos, com as ferragens nas pontas."""
    a, b = Vector(a), Vector(b)
    L = (b - a).length
    n = max(3, round(L / 0.085))
    prof = [(0.0, 0.0), (r * 0.62, 0.0), (r * 0.62, 0.05)]
    for k in range(n):
        z = 0.05 + (L - 0.10) * k / n
        dz = (L - 0.10) / n
        prof += [(r * 0.42, z + dz * 0.15), (r, z + dz * 0.40), (r * 0.96, z + dz * 0.55), (r * 0.42, z + dz * 0.85)]
    prof += [(r * 0.62, L - 0.05), (r * 0.62, L), (0.0, L)]
    m = Matrix.Translation(a) @ (b - a).to_track_quat("Z", "X").to_matrix().to_4x4()
    part.transformed(m, lambda: (part.lathe(prof[2:-2], slot, 18), solid_lathe(part, [(0.0, 0.0), (r * 0.64, 0.0), (r * 0.64, 0.06), (0.0, 0.06)], "Metal", 16), solid_lathe(part, [(0.0, L - 0.06), (r * 0.64, L - 0.06), (r * 0.64, L), (0.0, L)], "Metal", 16)))


def wire(part, a, b, sag, r=0.022):
    """Cabo em catenária."""
    a, b = Vector(a), Vector(b)
    n = 18
    part.sweep([a.lerp(b, k / n) - Vector((0, 0, sag * 4 * (k / n) * (1 - k / n))) for k in range(n + 1)], [r] * (n + 1), "Metal", sides=7)


def lattice(part, a, b, w, t, n, slot="Metal", w1=None):
    """Treliça quadrada entre dois pontos na vertical ou na horizontal, com largura `w` no pé e `w1` no topo."""
    a, b = Vector(a), Vector(b)
    d = (b - a).normalized()
    u = Vector((1, 0, 0)) if abs(d.x) < 0.9 else Vector((0, 1, 0))
    v = d.cross(u).normalized()
    w1 = w if w1 is None else w1
    corner = lambda k, s: a.lerp(b, s) + (u * (1 if k in (0, 3) else -1) + v * (1 if k < 2 else -1)) * (w + (w1 - w) * s) / 2  # noqa: E731
    for k in range(4):
        part.beam(corner(k, 0), corner(k, 1), t, slot)
        for j in range(n):
            s0, s1 = j / n, (j + 1) / n
            p, q = (k, (k + 1) % 4) if j % 2 else ((k + 1) % 4, k)
            part.beam(corner(p, s0), corner(q, s1), t * 0.55, slot)
            part.beam(corner(k, s1), corner((k + 1) % 4, s1), t * 0.5, slot)


def line_tower(part):
    """A torre da linha de transmissão, com três mísulas de cada lado e os cabos que descem até os pórticos."""
    x0, x1, y0, y1 = P.solid("Torre")
    x, y = (x0 + x1) / 2, (y0 + y1) / 2
    top = P.top_z(P.SUBSTATION)
    for sx in (-1, 1):
        for sy in (-1, 1):
            part.box((x + sx * 3.2, y + sy * 3.2, D + 0.3), (1.3, 1.3, 0.6), "Concrete")
    lattice(part, (x, y, D + 0.5), (x, y, 21.0), 6.4, 0.20, 7, w1=1.6)
    lattice(part, (x, y, 21.0), (x, y, top - 2.0), 1.6, 0.14, 8, w1=1.0)
    part.tube((x, y, top - 2.1), (x, y, top - 0.3), 0.05, "Metal", 10, caps=True)
    solid_lathe(part, [(0.0, top - 0.5), (0.14, top - 0.45), (0.14, top - 0.15), (0.0, top)], "Lamp", 16, (x, y))
    ends = []
    for k, z in enumerate((21.5, 25.0, 28.5)):
        for s in (-1, 1):
            tip = Vector((x, y + s * (5.6 - 0.7 * k), z + 0.4))
            for dx in (-0.6, 0.6):
                part.beam((x + dx, y + s * 0.7, z), tip, 0.10, "Metal")
                part.beam((x + dx, y + s * 0.6, z + 1.5), tip, 0.08, "Metal")
            part.beam((x - 0.5, y + s * 3.0, z + 0.2), (x + 0.5, y + s * 3.0, z + 0.2), 0.06, "Metal")
            e = tip + Vector((1.5, 0, -0.5))
            insulator(part, tip, e, 0.15)
            ends.append((s, k, e))
    for s, k, e in ends:                        # cada lado alimenta um vão
        yb = BAYS[0 if s < 0 else 1]
        tgt = Vector((-28.4, yb + (k - 1) * PHASE, D + 11.0))
        insulator(part, tgt - Vector((1.3, 0, -0.4)), tgt, 0.14)
        wire(part, e, tgt - Vector((1.3, 0, -0.4)), 0.7)
    for k in range(int((19.0 - D) / 0.45)):     # os degraus de subida
        z = D + 1.0 + k * 0.45
        u = 3.2 - (3.2 - 0.8) * (z - D - 0.5) / (20.5 - D)
        part.tube((x + u, y - u, z), (x + u + 0.2, y - u, z), 0.014, "Accent", 6, caps=True)


def support(part, x, y, h, w=0.30):
    """Suporte de treliça de um aparelho, com a base de concreto."""
    part.box((x, y, D + 0.12), (0.8, 0.8, 0.24), "Concrete")
    lattice(part, (x, y, D + 0.2), (x, y, D + h), w, 0.05, 5)
    part.box((x, y, D + h + 0.03), (w + 0.14, w + 0.14, 0.06), "Metal")


def switchyard(part):
    """O pátio de alta tensão: em cada vão, o pórtico, os para-raios, a seccionadora, o disjuntor, os transformadores de medida
    e o barramento."""
    rng = seeded("patio-subestacao")
    x0, x1, y0, y1 = P.solid("Patio")
    # a brita, com as bordas
    part.quad([(x0, y0, D + 0.02), (x1 + 13.0, y0, D + 0.02), (x1 + 13.0, y1, D + 0.02), (x0, y1, D + 0.02)], "Stone", normal=(0, 0, 1), panel=0.30)
    for a, b, c, d in ((x0, x1 + 13.0, y0 - 0.15, y0), (x0, x1 + 13.0, y1, y1 + 0.15), (x0 - 0.15, x0, y0, y1), (x1 + 13.0, x1 + 13.15, y0, y1)):
        span(part, a, b, c, d, D, D + 0.10, "Concrete")
    for _ in range(12000):
        p = (rng.uniform(x0 + 0.1, x1 + 12.9), rng.uniform(y0 + 0.1, y1 - 0.1), D + 0.03)
        r = rng.uniform(0.018, 0.045)
        a, tone = rng.uniform(0, TAU), rng.uniform(0.0, 0.8)
        q = [(p[0] + r * math.cos(a + TAU * k / 3), p[1] + r * math.sin(a + TAU * k / 3), p[2] - 0.01) for k in range(3)]
        t = (p[0], p[1], p[2] + r * 0.8)
        for k in range(3):
            part.quad([q[k], q[(k + 1) % 3], t], "Stone", panel=tone, normal=(math.cos(a + TAU * (k + 0.5) / 3), math.sin(a + TAU * (k + 0.5) / 3), 0.5))
    zb = D + 7.6                                # altura do barramento
    for yb in BAYS:
        ph = [yb + (k - 1) * PHASE for k in range(3)]
        hw = PHASE * 1.75
        for s in (-1, 1):                       # o pórtico de entrada
            part.box((-28.0, yb + s * hw, D + 0.2), (1.4, 1.4, 0.4), "Concrete")
            lattice(part, (-28.0, yb + s * hw, D + 0.3), (-28.0, yb + s * hw, D + 12.4), 0.9, 0.10, 11, w1=0.6)
            part.tube((-28.0, yb + s * hw, D + 12.3), (-28.0, yb + s * hw, D + 15.5), 0.04, "Metal", 8, caps=True)
        lattice(part, (-28.0, yb - hw, D + 11.0), (-28.0, yb + hw, D + 11.0), 0.7, 0.08, 12)
        for y in ph:
            drop = Vector((-27.6, y, D + 11.0))
            insulator(part, (-27.6, y, D + 10.6), (-27.6, y, D + 9.2), 0.14)
            part.tube(drop, (-27.6, y, D + 10.6), 0.02, "Metal", 6)
            # para-raios de linha
            support(part, -25.2, y, 2.6)
            insulator(part, (-25.2, y, D + 2.7), (-25.2, y, D + 5.0), 0.17)
            ring = [(-25.2 + 0.42 * math.cos(TAU * k / 20), y + 0.42 * math.sin(TAU * k / 20), D + 4.75) for k in range(21)]
            part.sweep(ring, [0.03] * 21, "Metal", sides=8)
            wire(part, (-27.6, y, D + 9.2), (-25.2, y, D + 5.05), 0.5)
            # seccionadora: dois postes e a lâmina que abre para o lado
            for x in (-22.6, -20.2):
                support(part, x, y, 2.6)
                insulator(part, (x, y, D + 2.7), (x, y, D + 4.6), 0.15)
                solid_lathe(part, [(0.12, D + 4.6), (0.12, D + 4.75), (0.0, D + 4.78)], "Metal", 18, (x, y))
            part.tube((-22.6, y, D + 4.72), (-20.2, y, D + 4.72), 0.04, "GlossSilver", 12)
            part.box((-21.4, y, D + 4.72), (0.28, 0.14, 0.14), "Metal")
            wire(part, (-25.2, y, D + 5.05), (-22.6, y, D + 4.75), 0.12)
            # disjuntor: o tanque, com as duas buchas inclinadas
            xd = -16.6
            for dx in (-0.8, 0.8):
                part.box((xd + dx, y, D + 0.8), (0.14, 0.7, 1.5), "Body")
                part.box((xd + dx, y, D + 0.06), (0.5, 1.0, 0.12), "Concrete")
            part.transformed(truck.along_x(xd - 1.15, y, D + 2.0), lambda: solid_lathe(part, [(0.0, -0.10), (0.30, -0.06), (0.48, 0.05), (0.48, 2.25), (0.30, 2.36), (0.0, 2.40)], "Body", 36))
            part.transformed(truck.along_x(xd - 0.1, y, D + 2.0), lambda: solid_lathe(part, [(0.485, 0.0), (0.485, 0.2)], "Livery", 36))
            for s in (-1, 1):
                a, b = (xd + s * 0.7, y, D + 2.35), (xd + s * 1.35, y, D + 4.65)
                part.tube((xd + s * 0.62, y, D + 2.1), a, 0.22, "Body", 20)
                insulator(part, a, b, 0.19)
                part.tube(b, (b[0] + s * 0.05, y, b[2] + 0.2), 0.04, "Metal", 10, caps=True)
            wire(part, (-20.2, y, D + 4.75), (xd - 1.38, y, D + 4.80), 0.15)
            # transformadores de corrente e de tensão
            xc = -11.8
            support(part, xc, y, 2.2, 0.36)
            solid_lathe(part, [(0.30, D + 2.26), (0.30, D + 2.75), (0.16, D + 2.9), (0.0, D + 2.9)], "Body", 28, (xc, y))
            insulator(part, (xc, y, D + 2.85), (xc, y, D + 4.5), 0.20)
            part.transformed(truck.along_x(xc - 0.42, y, D + 4.80), lambda: solid_lathe(part, [(0.0, 0.0), (0.26, 0.04), (0.34, 0.16), (0.34, 0.68), (0.26, 0.80), (0.0, 0.84)], "Body", 30))
            wire(part, (xd + 1.38, y, D + 4.80), (xc - 0.42, y, D + 4.80), 0.15)
            wire(part, (xc + 0.42, y, D + 4.80), (-6.8 + (ph.index(y)) * 2.6, y, zb), -0.1)
        # os gabinetes de comando do vão
        R.rounded(part, -14.2, yb - hw - 0.2, 0.4, 0.6, 0.04, D + 0.15, D + 2.0, "Livery2", bevel=0.03)
        part.box((-13.79, yb - hw - 0.2, D + 1.4), (0.012, 0.26, 0.2), "Accent")
    # o barramento: três tubos ao longo de Y, sobre colunas
    for k in range(3):
        x = -6.8 + k * 2.6
        part.tube((x, y0 + 2.0, zb), (x, y1 - 2.0, zb), 0.075, "GlossSilver", 20, caps=True)
        for s in (-1, 1):
            car.put_ball(part, (x, s * (y1 - 2.0), zb), (0.13, 0.13, 0.13), "GlossSilver", seg=16)
    for y in (y0 + 3.0, -6.6, 0.0, 6.6, y1 - 3.0):
        for dx in (-8.2, -0.2):
            part.box((dx, y, D + 0.15), (0.9, 0.9, 0.3), "Concrete")
            lattice(part, (dx, y, D + 0.25), (dx, y, zb - 1.9), 0.42, 0.06, 9)
        lattice(part, (-8.4, y, zb - 1.75), (0.0, y, zb - 1.75), 0.34, 0.05, 14)
        for k in range(3):
            x = -6.8 + k * 2.6
            insulator(part, (x, y, zb - 1.55), (x, y, zb - 0.10), 0.14)
    # as canaletas dos cabos de comando
    for pts in ([(-24.0, 0.0), (19.0, 0.0)], [(-14.0, -17.0), (-14.0, 17.0)]):
        TK.trench(part, pts)
    fence(part, (-32.0, -24.0), (16.5, -24.0))
    fence(part, (16.5, -24.0), (16.5, -3.0))
    fence(part, (16.5, 3.0), (16.5, 24.0))
    fence(part, (16.5, 24.0), (-32.0, 24.0))
    fence(part, (-32.0, 24.0), (-32.0, -24.0))
    for s in (-1, 1):                           # o portão, aberto
        part.beam((16.5, s * 3.0, D + 1.2), (18.6, s * 4.9, D + 1.2), 0.05, "Metal")
        for z in (0.15, 2.3):
            part.beam((16.5, s * 3.0, D + z), (18.6, s * 4.9, D + z), 0.06, "Accent")
        for k in range(14):
            p = Vector((16.5, s * 3.0, 0)).lerp(Vector((18.6, s * 4.9, 0)), k / 13)
            part.tube((p.x, p.y, D + 0.15), (p.x, p.y, D + 2.3), 0.012, "Metal", 6)


def power_transformer(part, y, bus=True):
    """Transformador de potência: o tanque, os radiadores com ventiladores, o conservador, as buchas e a bacia de contenção.
    `bus`: com os cabos até o barramento da subestação."""
    x = 9.4
    for a, b, c, d in ((x - 4.2, x + 4.2, y - 5.2, y - 5.0), (x - 4.2, x + 4.2, y + 5.0, y + 5.2), (x - 4.4, x - 4.2, y - 5.2, y + 5.2), (x + 4.2, x + 4.4, y - 5.2, y + 5.2)):
        span(part, a, b, c, d, D, D + 0.45, "Concrete")
    span(part, x - 2.2, x + 2.2, y - 1.6, y + 1.6, D, D + 0.5, "Concrete")
    z0 = D + 0.62
    for s in (-1, 1):
        span(part, x - 2.3, x + 2.3, y + s * 0.9 - 0.12, y + s * 0.9 + 0.12, D + 0.5, z0, "Dark")
    R.rounded(part, x, y, 2.0, 1.35, 0.18, z0, z0 + 3.1, "Livery2", bevel=0.05)
    span(part, x - 2.1, x + 2.1, y - 1.45, y + 1.45, z0 + 3.02, z0 + 3.14, "Livery2")
    for s in (-1, 1):
        for k in range(6):                      # nervuras do tanque
            part.box((x - 1.6 + k * 0.64, y + s * 1.38, z0 + 1.5), (0.08, 0.10, 2.8), "Livery2")
        for g in (-1, 1):                       # dois blocos de radiadores de cada lado
            xc = x + g * 1.05
            for k in range(11):
                part.box((xc - 0.75 + k * 0.15, y + s * 2.75, z0 + 1.6), (0.035, 1.5, 2.5), "Body")
            for z in (z0 + 0.5, z0 + 2.75):
                part.tube((xc, y + s * 1.3, z), (xc, y + s * 2.2, z), 0.11, "Body", 16)
                part.tube((xc - 0.78, y + s * 2.2, z), (xc + 0.78, y + s * 2.2, z), 0.09, "Body", 14, caps=True)
            for z in (z0 + 0.95, z0 + 2.2):
                part.transformed(truck.along_y(xc, y + s * 3.485, z, s), lambda: ([part.box((0, 0, 0.03), (1.06, 0.035, 0.03), "Dark", rotation_z=math.pi / 3 * j) for j in range(3)], solid_lathe(part, [(0.50, 0.0), (0.54, 0.0), (0.54, 0.16), (0.50, 0.16)], "Dark", 32), solid_lathe(part, [(0.12, 0.05), (0.12, 0.14), (0.0, 0.14)], "Dark", 20),
                                 [part.box_matrix(Matrix.Rotation(TAU * j / 5, 4, "Z") @ Matrix.Translation((0.28, 0, 0.09)) @ Matrix.Rotation(0.5, 4, "X") @ Matrix.Diagonal((0.36, 0.16, 0.012, 1)), "Metal") for j in range(5)]))
    part.transformed(truck.along_y(x + 1.35, y - 1.5, z0 + 4.85, 1), lambda: solid_lathe(part, [(0.0, -0.10), (0.35, -0.06), (0.48, 0.05), (0.48, 2.95), (0.35, 3.06), (0.0, 3.10)], "Body", 36))     # conservador
    for dy in (-0.9, 0.9):
        part.beam((x + 1.35, y + dy, z0 + 3.1), (x + 1.35, y + dy, z0 + 4.45), 0.14, "Body")
    part.sweep([(x + 1.35, y + 0.31, z0 + 4.45), (x + 1.3, y + 0.31, z0 + 3.75), (x + 0.9, y + 0.31, z0 + 3.5), (x + 0.6, y + 0.31, z0 + 3.45), (x + 0.4, y + 0.31, z0 + 3.12)], [0.06] * 5, "Body", sides=12)
    tips = []
    for k in range(3):                          # buchas de alta, inclinadas, e de baixa
        dy = (k - 1) * 0.95
        a = Vector((x - 1.15, y + dy, z0 + 3.12))
        b = a + Vector((-0.55, dy * 0.35, 2.5))
        solid_lathe(part, [(0.28, z0 + 3.1), (0.26, z0 + 3.35), (0.0, z0 + 3.35)], "Body", 24, (a.x, a.y))
        insulator(part, a + Vector((-0.03, 0, 0.2)), b, 0.21)
        part.tube(b, b + Vector((-0.04, 0, 0.22)), 0.04, "GlossSilver", 10, caps=True)
        tips.append(b + Vector((-0.04, 0, 0.2)))
        c = (x + 0.15, y + (k - 1) * 0.62, z0 + 3.12)
        insulator(part, c, (c[0] + 0.1, c[1], c[2] + 0.9), 0.14)
        part.sweep([(c[0] + 0.1, c[1], c[2] + 0.9), (x + 2.2, c[1], c[2] + 1.0), (x + 2.9, c[1], z0 + 2.4), (x + 2.9, c[1], D - 0.01)], [0.055] * 4, "Dark", sides=10)
    R.rounded(part, x + 2.27, y - 0.9, 0.28, 0.45, 0.04, z0 + 0.5, z0 + 2.0, "Livery", bevel=0.03)
    part.box((x + 2.555, y - 0.9, z0 + 1.6), (0.012, 0.3, 0.2), "Accent")
    if not bus:
        return tips
    zb = D + 7.6
    for k, t in enumerate(tips):                # a ligação com o barramento
        wire(part, (-6.8 + k * 2.6, y + (k - 1) * 1.6, zb), t, 0.5)


def control_house(part):
    """A casa de controle: os painéis de proteção à vista, a mesa do operador e a central de ar."""
    rng = seeded("controle-subestacao")
    x0, x1, y0, y1 = P.solid("Controle")
    x1 = 30.0
    h = 4.6
    top = FL + h
    span(part, x0, x1 + 0.9, y0, y1, D, FL, "Concrete")
    xb = 23.4
    span(part, x0, xb, y0, y1, FL, top, "Concrete")
    for y, s in ((y0, 1), (y1, -1)):
        span(part, xb, x1, y, y + s * 0.35, FL, top, "Concrete")
        for k in range(8):
            part.box((x0 + 0.8 + k * 1.28, y - s * 0.10, (FL + top) / 2), (0.30, 0.22, h), "Concrete")
    for k in range(12):
        part.box((x0 - 0.10, y0 + 0.9 + k * (y1 - y0 - 1.8) / 11, (FL + top) / 2), (0.22, 0.30, h), "Concrete")
    span(part, x0 - 0.14, x0, -1.0, 1.0, FL, FL + 2.5, "Livery")
    span(part, xb, xb + 0.06, y0 + 0.35, y1 - 0.35, FL, top, "Body")
    span(part, xb, x1 - 0.2, y0 + 0.35, y1 - 0.35, FL, FL + 0.02, "Livery2")
    span(part, x0 - 0.5, x1 + 1.6, y0 - 0.5, y1 + 0.5, top, top + 0.45, "Concrete")
    span(part, x1 + 1.6, x1 + 1.68, y0 - 0.5, y1 + 0.5, top - 0.02, top + 0.47, "Livery")
    R.sign(part, "SUBESTAÇÃO", x1 + 1.5, 0.0, top + 1.0, 1.05, "Livery", depth=0.14)
    for k in range(9):
        part.box((x1 - 0.15, y0 + 0.35 + (y1 - y0 - 0.7) * k / 8, (FL + top) / 2), (0.14, 0.09, h), "Metal")
    for z in (FL + 0.05, FL + 2.7):
        part.box((x1 - 0.15, 0, z), (0.12, y1 - y0 - 0.7, 0.08), "Metal")
    for k in range(3):
        for j in range(2):
            span(part, 25.2 + j * 2.8, 25.45 + j * 2.8, -7.5 + k * 7.5 - 1.2, -7.5 + k * 7.5 + 1.2, top - 0.06, top - 0.01, "LightPanel")
    for k in range(13):                         # os painéis de proteção, com o diagrama unifilar
        y = y0 + 1.3 + k * (y1 - y0 - 2.6) / 12
        R.rounded(part, xb + 0.50, y, 0.40, 0.74, 0.02, FL + 0.10, FL + 2.45, "Body", bevel=0.015)
        span(part, xb + 0.1, xb + 0.9, y - 0.74, y + 0.74, FL, FL + 0.10, "Dark")
        xf = xb + 0.905
        for j in range(3):
            part.box((xf, y - 0.42 + j * 0.42, FL + 2.05), (0.012, 0.26, 0.20), "Dark")
            part.box((xf + 0.005, y - 0.42 + j * 0.42, FL + 2.05), (0.010, 0.20, 0.13), "Screen" if (k + j) % 3 else "ScreenLine")
        part.box((xf, y, FL + 1.55), (0.012, 1.2, 0.03), "Livery")
        part.box((xf, y, FL + 1.20), (0.012, 0.03, 0.70), "Livery")
        for j in range(5):
            part.transformed(truck.along_x(xf, y - 0.44 + j * 0.22, FL + 1.35), lambda: solid_lathe(part, [(0.035, 0.0), (0.03, 0.025), (0.0, 0.03)], rng.choice(("ScreenWarm", "GlossRed", "ScreenLine", "ScreenLine")), 14))
            part.box((xf + 0.02, y - 0.44 + j * 0.22, FL + 0.98), (0.05, 0.03, 0.10), "Dark")
        part.box((xf, y, FL + 0.5), (0.012, 1.1, 0.5), "Livery2")
    for s in (-1, 1):
        put(part, 27.0, s * 2.4, FL + 0.02, 0, lambda: R.console(part, rng, modern=False, w=1.9))
    for k in range(2):
        R.rounded(part, x0 + 1.8, -5.0 + k * 10.0, 1.0, 1.5, 0.08, top + 0.45, top + 1.8, "Metal", bevel=0.05)
        solid_lathe(part, [(0.7, top + 1.8), (0.7, top + 1.95), (0.0, top + 1.95)], "Dark", 30, (x0 + 1.8, -5.0 + k * 10.0))


def batteries(part):
    """O banco de baterias: seis contêineres brancos com ventiladores, que seguram a base se a linha cair."""
    x0, x1, y0, y1 = P.solid("Baterias")
    for k in range(2):
        for j in range(3):
            x, y = x0 + 4.0 + k * 8.0, y0 + 1.6 + j * 4.2
            span(part, x - 3.4, x + 3.4, y - 1.45, y + 1.45, D, D + 0.2, "Concrete")
            R.rounded(part, x, y, 3.05, 1.2, 0.05, D + 0.2, D + 2.85, "GlossWhite", bevel=0.04)
            for s in (-1, 1):
                ys = y + s * 1.205
                span(part, x - 3.0, x + 3.0, ys - 0.004, ys + 0.004, D + 0.42, D + 0.62, "Livery")
                for i in range(6):
                    part.box((x - 2.5 + i * 1.0, ys, D + 1.65), (0.92, 0.02, 1.9), "Body")
                    for q in range(6):
                        part.box((x - 2.5 + i * 1.0, ys + s * 0.015, D + 1.9 + q * 0.11), (0.70, 0.02, 0.05), "Livery2")
                    part.box((x - 2.13 + i * 1.0, ys + s * 0.03, D + 1.3), (0.03, 0.04, 0.20), "Metal")
            for i in range(3):
                solid_lathe(part, [(0.48, D + 2.85), (0.48, D + 3.0), (0.43, D + 3.0), (0.43, D + 2.90), (0.0, D + 2.90)], "Dark", 28, (x - 1.9 + i * 1.9, y))
            part.box((x + 3.055, y, D + 2.3), (0.012, 0.5, 0.06), "ScreenLine")


def substation(part):
    asphalt(part, 17.2, 37.5, -13.6, 12.6)
    line_tower(part)
    switchyard(part)
    for y in BAYS:
        power_transformer(part, y)
    for a in (-0.35,):                          # a parede corta-fogo entre os transformadores
        span(part, 4.6, 14.4, a, a + 0.7, D, D + 6.6, "Concrete")
        span(part, 4.5, 14.5, a - 0.08, a + 0.78, D + 6.6, D + 6.8, "Livery")
    control_house(part)
    batteries(part)
    x0, x1, y0, y1 = P.solid("Gerador")
    for k in range(2):
        cx, cy = x0 + 4.5, y0 + 2.2 + k * 4.4
        span(part, cx - 3.5, cx + 3.5, cy - 1.5, cy + 1.5, D, D + 0.2, "Concrete")
        R.rounded(part, cx, cy, 3.1, 1.2, 0.08, D + 0.2, D + 2.95, "Accent", bevel=0.05)
        for s in (-1, 1):
            for j in range(14):
                part.box((cx - 1.2, cy + s * 1.21, D + 0.7 + j * 0.14), (2.4, 0.03, 0.07), "Dark")
        part.tube((cx - 2.2, cy, D + 2.95), (cx - 2.2, cy, D + 4.7), 0.16, "Metal", 20)
    part.transformed(truck.along_y(x1 - 1.6, y0 + 1.6, D + 1.6, 1), lambda: solid_lathe(part, [(0.0, -0.2), (0.6, -0.14), (0.9, 0.0), (0.9, 5.6), (0.6, 5.74), (0.0, 5.8)], "Body", 40))
    for q in (2.4, 6.4):
        span(part, x1 - 2.3, x1 - 0.9, y0 + q - 0.15, y0 + q + 0.15, D, D + 0.9, "Concrete")
    for x, y, top in P.masts(P.SUBSTATION):
        T.mast(part, x, y, top, False)
    for x, y in ((35.5, -8.0), (35.5, 8.0)):
        put(part, x, y, D, 0, lambda: R.lamp_post(part, 6.0))


# --- Os bombeiros -----------------------------------------------------------------------------------------------------------------

def station(part):
    """O quartel: o galpão de quatro baias, com as portas erguidas, e a ala da equipe, com a sala de alarme envidraçada."""
    rng = seeded("quartel")
    q = P.HALL
    x0, x1, y0, y1, h = q["x0"], q["x1"], q["y0"], q["y1"], q["h"]
    top = FL + h
    span(part, x0, x1 + 1.0, y0, y1, D, FL, "Concrete")
    part.quad([(x1 + 1.0, y0, FL), (x1 + 2.4, y0, D), (x1 + 2.4, y1, D), (x1 + 1.0, y1, FL)], "Concrete", normal=(0.1, 0, 1))
    dw, dh = P.DOOR
    B.wall(part, (x0, y0), (x1, y0), FL, top, (0.0, -1.0), "Body", rng)
    B.wall(part, (x0, y0), (x0, y1), FL, top, (-1.0, 0.0), "Body", rng)
    span(part, x0 + 0.06, x0 + 0.3, y0 + 0.1, y1 - 0.1, FL, top, "Body")
    span(part, x0, x1, y0 + 0.06, y0 + 0.3, FL, top, "Body")
    span(part, x0, x1, y1 - 0.3, y1, FL, top, "Body")
    edges = [y0] + [v for c in P.BAYS_Y for v in (c - dw / 2, c + dw / 2)] + [y1]
    for a, b in zip(edges[::2], edges[1::2]):   # pilares entre as portas
        span(part, x1 - 0.5, x1 + 0.3, a, b, FL, FL + dh, "Livery")
        for z in (0.0, 0.5):
            span(part, x1 + 0.30, x1 + 0.31, a, b, FL + 0.25 + z, FL + 0.50 + z, "Accent")
    span(part, x1 - 0.5, x1 + 0.3, y0, y1, FL + dh, top + 0.8, "Livery")
    R.sign(part, "BOMBEIROS", x1 + 0.36, 0.0, FL + dh + 1.45, 1.55, "GlossWhite", depth=0.16)
    for k, c in enumerate(P.BAYS_Y):
        for j in range(5):                      # a porta seccional, recolhida sob o teto
            xa = x1 - 0.7 - j * 1.05
            span(part, xa - 1.0, xa, c - dw / 2, c + dw / 2, FL + dh + 0.15, FL + dh + 0.21, "GlossRed" if j else "GlossWhite")
            for i in range(4 if j in (1, 2) else 0):
                span(part, xa - 0.8, xa - 0.2, c - 2.4 + i * 1.25, c - 1.4 + i * 1.25, FL + dh + 0.135, FL + dh + 0.15, "Glass")
        for s in (-1, 1):
            part.tube((x1 - 0.6, c + s * (dw / 2 + 0.06), FL + 0.2), (x1 - 0.6, c + s * (dw / 2 + 0.06), FL + dh + 0.1), 0.03, "Metal", 8)
            part.tube((x1 - 0.6, c + s * (dw / 2 + 0.06), FL + dh + 0.18), (x1 - 6.2, c + s * (dw / 2 + 0.06), FL + dh + 0.18), 0.03, "Metal", 8)
            paint_y = c + s * 2.6
            span(part, x0 + 2.0, x1 + 0.8, paint_y - 0.06, paint_y + 0.06, FL + 0.002, FL + 0.008, "Accent")
        R.sign(part, str(k + 1), x1 + 0.34, c - dw / 2 - 1.0 if k else c - dw / 2 - 0.5, FL + 3.4, 1.0 if k else 0.8, "GlossWhite", depth=0.06)
        for x in (-16.0, -10.5, -5.0):
            span(part, x - 0.9, x + 0.9, c - 0.12, c + 0.12, top - 0.75, top - 0.68, "LightPanel")
            span(part, x - 0.95, x + 0.95, c - 0.16, c + 0.16, top - 0.68, top - 0.60, "Metal")
        part.transformed(truck.along_x(-17.6, c + 2.9, FL + 4.4), lambda: (solid_lathe(part, [(0.24, 0.0), (0.24, 0.30), (0.0, 0.30)], "Livery2", 24),))      # o exaustor de escape
        truck.hose(part, [(-17.45, c + 2.9, FL + 4.2), (-17.3, c + 2.75, FL + 3.2), (-17.0, c + 2.5, FL + 1.8), (-16.8, c + 2.3, FL + 0.9), (-16.7, c + 2.1, FL + 1.2)], r=0.06)
    for k in range(5):                          # vigas do teto
        x = x0 + 2.0 + k * 4.0
        part.beam((x, y0 + 0.3, top - 0.35), (x, y1 - 0.3, top - 0.35), 0.22, "Body", height=0.5)
    # ao fundo: os armários abertos, com os casacos, capacetes e botas
    for k in range(30):
        y = y0 + 1.2 + k * (y1 - y0 - 2.4) / 29
        if any(abs(y - c - 2.9) < 0.45 for c in P.BAYS_Y):
            continue
        gear_locker(part, x0 + 0.65, y, FL, k)
    for k in range(8):                          # mangueiras enroladas na parede de −Y
        for j in range(2):
            part.transformed(truck.along_y(x0 + 5.0 + k * 1.3, y0 + 0.34, FL + 1.3 + j * 0.9, 1), lambda: (solid_lathe(part, [(0.08, 0.0), (0.34, 0.0), (0.34, 0.10), (0.08, 0.10)], "GlossWhite" if (k + j) % 2 else "Accent", 30), solid_lathe(part, [(0.07, 0.0), (0.07, 0.13), (0.0, 0.13)], "Metal", 16)))
    part.tube((-15.4, 14.4, FL), (-15.4, 14.4, top), 0.045, "GlossSilver", 18)                # o poste de descer
    solid_lathe(part, [(0.75, FL + 0.02), (0.75, FL + 0.10), (0.0, FL + 0.12)], "Livery", 32, (-15.4, 14.4))
    solid_lathe(part, [(0.70, top - 0.10), (0.80, top - 0.10), (0.80, top - 0.02), (0.70, top - 0.02)], "Accent", 32, (-15.4, 14.4))
    # cobertura do galpão
    span(part, x0 - 0.3, x1 - 0.5, y0 - 0.3, y1 + 0.1, top, top + 0.4, "Body")
    for a, b, c, d in ((x0 - 0.3, x1 - 0.5, y0 - 0.3, y0 - 0.1), (x0 - 0.3, x0 - 0.1, y0 - 0.3, y1)):
        span(part, a, b, c, d, top + 0.4, top + 0.9, "Body")
    solar(part, x0 + 1.0, x1 - 2.0, y0 + 1.0, y1 - 1.5, top + 0.55, 6, 14, tilt=0.5)
    crew_wing(part, rng)
    # fundos: janelas altas e a porta de serviço
    for k in range(6):
        y = y0 + 3.0 + k * 5.2
        span(part, x0 - 0.12, x0, y - 1.6, y + 1.6, FL + 4.6, FL + 6.2, "Glass")
        for i in range(4):
            part.box((x0 - 0.14, y - 1.6 + i * 3.2 / 3, FL + 5.4), (0.12, 0.08, 1.7), "Metal")
    span(part, x0 - 0.16, x0, -0.7, 0.7, FL, FL + 2.4, "Livery")
    for k in range(3):
        R.rounded(part, x0 - 1.0, y0 + 4.0 + k * 1.6, 0.5, 0.6, 0.05, D + 0.1, D + 1.2, ("GlossBlue", "GlossRed", "Accent")[k], bevel=0.04)


def gear_locker(part, x, y, z, k):
    """Um vão de armário de tela, com o casaco, a calça sobre as botas e o capacete."""
    for s in (-1, 1):
        part.box((x, y + s * 0.46, z + 1.1), (0.60, 0.025, 2.2), "Metal")
    for zz in (0.35, 1.85, 2.2):
        part.box((x, y, z + zz), (0.60, 0.92, 0.025), "Metal")
    part.box((x - 0.29, y, z + 1.1), (0.02, 0.92, 2.2), "Livery2")
    part.box((x + 0.31, y, z + 2.06), (0.012, 0.86, 0.16), "GlossWhite")
    sl = "Accent" if k % 4 else "Livery"
    R.rounded(part, x - 0.04, y - 0.12, 0.13, 0.24, 0.08, z + 0.80, z + 1.62, sl, bevel=0.07)      # o casaco
    for s in (-1, 1):
        part.sweep([(x - 0.04, y - 0.12 + s * 0.20, z + 1.55), (x - 0.02, y - 0.12 + s * 0.29, z + 1.25), (x, y - 0.12 + s * 0.27, z + 0.95)], [0.075, 0.065, 0.055], sl, sides=10)
    for zz in (0.92, 1.22):
        part.box((x - 0.04, y - 0.12, z + zz), (0.275, 0.495, 0.05), "GlossWhite")
    part.tube((x - 0.04, y - 0.12, z + 1.6), (x - 0.04, y - 0.12, z + 1.84), 0.01, "Metal", 6)
    for s in (-1, 1):                           # botas com a calça em volta
        car.put_ball(part, (x + 0.10, y + 0.25 + s * 0.08, z + 0.43), (0.15, 0.06, 0.06), "Dark", power=0.75, seg=12)
        solid_lathe(part, [(0.062, z + 0.40), (0.068, z + 0.62), (0.085, z + 0.60), (0.095, z + 0.72), (0.07, z + 0.74), (0.0, z + 0.74)], sl if k % 3 else "Dark", 14, (x + 0.04, y + 0.25 + s * 0.08))
    hx, hy, hz = x, y + 0.05, z + 1.865         # o capacete
    solid_lathe(part, [(0.20, hz), (0.20, hz + 0.012), (0.145, hz + 0.03), (0.135, hz + 0.09), (0.09, hz + 0.145), (0.0, hz + 0.165)], ("GlossRed", "GlossWhite", "GlossRed", "Accent")[k % 4], 24, (hx, hy))
    part.box((hx, hy, hz + 0.12), (0.25, 0.018, 0.10), ("GlossRed", "GlossWhite", "GlossRed", "Accent")[k % 4])


def crew_wing(part, rng):
    """A ala da equipe: dois andares, com a sala de alarme à vista no térreo e o terraço no alto."""
    x0, x1, y0, y1 = P.solid("Ala")
    x1 = 0.0
    h1, h2 = 4.2, 3.8
    z1, z2 = FL + h1, FL + h1 + h2
    span(part, x0, x1 + 1.5, y0, y1, D, FL, "Concrete")
    xb = -7.0
    span(part, x0, xb, y0, y1, FL, z1, "Body")
    span(part, xb, x1, y0, y0 + 0.3, FL, z1, "Body")
    span(part, xb, x1, y1 - 0.3, y1, FL, z1, "Livery")
    span(part, xb, xb + 0.08, y0 + 0.3, y1 - 0.3, FL, z1, "Oak")
    span(part, xb, x1 - 0.2, y0 + 0.3, y1 - 0.3, FL, FL + 0.02, "GlossWhite")
    span(part, x0 - 0.1, x1 + 1.0, y0, y1 + 0.2, z1 - 0.25, z1 + 0.15, "Body")
    span(part, x1 + 1.0, x1 + 1.07, y0, y1 + 0.2, z1 - 0.27, z1 + 0.17, "Livery")
    for k in range(9):
        part.box((x1 - 0.15, y0 + 0.3 + (y1 - y0 - 0.6) * k / 8, (FL + z1) / 2), (0.12, 0.07, h1), "Metal")
    part.box((x1 - 0.15, (y0 + y1) / 2, FL + 2.7), (0.10, y1 - y0 - 0.6, 0.07), "Metal")
    # a sala de alarme
    yc = y0 + 5.6
    put(part, xb + 0.09, yc, FL + 1.55, 0, lambda: (span(part, -0.01, 0.0, -2.9, 2.9, -0.05, 1.75, "Dark"), R.screen(part, R.flat(0.004), -2.85, 2.85, 0.0, 1.70, "map", rng)))
    for k in range(3):
        put(part, xb + 2.4, yc - 2.2 + k * 2.2, FL + 0.02, 0, lambda: R.console(part, rng, modern=True, w=2.0))
    for k in range(3):
        for j in range(2):
            span(part, -5.6 + j * 3.0, -4.2 + j * 3.0, y0 + 2.6 + k * 5.0 - 0.12, y0 + 2.6 + k * 5.0 + 0.12, z1 - 0.30, z1 - 0.26, "LightPanel")
    for s in (0, 1):
        put(part, -1.9, y1 - 4.6 + 2.6 * s, FL + 0.02, 180, lambda: AD.sofa(part, 2.1, "Livery"))
    put(part, -3.4, y1 - 3.3, FL + 0.02, 0, lambda: AD.low_table(part, 0.45))
    # o sino antigo, no pedestal da recepção
    solid_lathe(part, [(0.35, FL), (0.35, FL + 0.9), (0.30, FL + 0.95), (0.0, FL + 0.95)], "Oak", 32, (-4.9, y1 - 1.6))
    solid_lathe(part, [(0.28, FL + 1.12), (0.25, FL + 1.16), (0.17, FL + 1.40), (0.13, FL + 1.55), (0.0, FL + 1.60)], "Accent", 32, (-4.9, y1 - 1.6))
    for s in (-1, 1):
        part.tube((-4.9, y1 - 1.6 + s * 0.32, FL + 0.95), (-4.9, y1 - 1.6 + s * 0.32, FL + 1.72), 0.02, "Metal", 10)
    part.tube((-4.9, y1 - 1.92, FL + 1.70), (-4.9, y1 - 1.28, FL + 1.70), 0.025, "Metal", 10, caps=True)
    # andar de cima, recuado, com o terraço
    xt = -5.5
    span(part, x0, xt, y0, y1, z1, z2, "Body")
    span(part, xt, xt + 0.06, y0 + 0.5, y1 - 0.5, z1 + 0.3, z2 - 0.4, "Glass")
    for k in range(11):
        part.box((xt + 0.08, y0 + 0.5 + (y1 - y0 - 1.0) * k / 10, (z1 + z2) / 2), (0.14, 0.08, h2 - 0.5), "Metal")
    for k in range(27):
        part.box((xt + 1.3, y0 + 0.2 + k * (y1 - y0 - 0.4) / 26, z2 + 0.06), (2.8, 0.06, 0.14), "Oak")
    for y in (y0 + 0.3, (y0 + y1) / 2, y1 - 0.3):
        part.box((xt + 2.6, y, (z1 + z2) / 2 + 0.05), (0.12, 0.12, h2 - 0.1), "Oak")
    span(part, x0 - 0.2, xt + 0.2, y0, y1 + 0.2, z2, z2 + 0.35, "Body")
    span(part, xt + 0.2, xt + 0.27, y0, y1 + 0.2, z2 - 0.02, z2 + 0.37, "Livery")
    rail(part, (x1 + 0.8, y0 + 0.2, z1 + 0.15), (x1 + 0.8, y1 + 0.1, z1 + 0.15), "Metal")
    rail(part, (xt, y1 + 0.1, z1 + 0.15), (x1 + 0.8, y1 + 0.1, z1 + 0.15), "Metal")
    for k in range(2):
        put(part, -1.8, y0 + 4.0 + k * 6.5, z1 + 0.15, 20 * k, lambda: AD.parasol_table(part, rng, ("GlossRed", "Livery")[k]))
    for y, s in ((y1, 1),):                     # janelas da lateral e dos fundos
        for lv, zz in enumerate((FL + 1.1, z1 + 1.0)):
            span(part, x0 + 1.2, xb - 1.0, y - 0.03, y + 0.04, zz, zz + 1.7, "Glass")
            for k in range(8):
                part.box((x0 + 1.2 + k * (xb - x0 - 2.2) / 7, y + 0.06, zz + 0.85), (0.08, 0.10, 1.8), "Metal")
    for zz in (FL + 1.1, z1 + 1.0):
        span(part, x0 - 0.04, x0, y0 + 1.2, y1 - 1.2, zz, zz + 1.7, "Glass")
        for k in range(9):
            part.box((x0 - 0.06, y0 + 1.2 + k * (y1 - y0 - 2.4) / 8, zz + 0.85), (0.10, 0.08, 1.8), "Metal")
    # sirene e a antena
    xs, ys = -14.0, 25.0
    part.lathe([(0.14, z2 + 0.35), (0.05, P.top_z(P.FIRE) - 0.2)], "Metal", 14, offset=(xs, ys))
    for k in range(4):
        part.transformed(Matrix.Translation((xs, ys, z2 + 3.2)) @ Matrix.Rotation(TAU * k / 4, 4, "Z") @ Matrix.Translation((0.2, 0, 0)) @ Matrix.Rotation(math.radians(90), 4, "Y"), lambda: solid_lathe(part, [(0.07, 0.0), (0.09, 0.25), (0.28, 0.55), (0.24, 0.55), (0.0, 0.2)], "GlossRed", 24))
    for k in range(3):
        M.yagi(part, M.aimed(xs, ys, z2 + 6.5 + k * 1.2, 120 * k + 20, 5), 1.4, 7)
    solid_lathe(part, [(0.0, P.top_z(P.FIRE) - 0.4), (0.12, P.top_z(P.FIRE) - 0.36), (0.12, P.top_z(P.FIRE) - 0.12), (0.0, P.top_z(P.FIRE))], "Lamp", 16, (xs, ys))


def soot(part, x, z, half, seed, h=0.65):
    """Marcas de fumaça sobre uma janela, na face x: línguas finas, de alturas diferentes, mais altas no meio."""
    rng = seeded(f"fuligem{seed}")
    n = 17
    for k in range(n):
        u = -1 + 2 * (k + 0.5) / n
        w = half * 1.15 / n
        t = h * (1 - 0.65 * u * u) * rng.uniform(0.45, 1.0)
        y = u * half * 1.1
        part.quad([(x + 0.005, y - w, z), (x + 0.005, y + w, z), (x + 0.005, y + w * 0.25 + rng.uniform(-0.03, 0.03), z + t)], "Dark", normal=(1, 0, 0))


def drill_tower(part):
    """A torre de treinamento: seis andares de concreto, com janelas vazadas, sacadas, a escada externa e as marcas de fogo."""
    x0, x1, y0, y1 = P.solid("TorreTreino")
    x, y = -11.0, -29.5
    hw, fh, n = 2.9, 3.0, 6
    top = FL + fh * n
    span(part, x - hw - 0.4, x + hw + 0.4, y - hw - 0.4, y + hw + 0.4, D, FL, "Concrete")
    w = 0.25
    for lv in range(n):
        z = FL + lv * fh
        span(part, x - hw + 0.05, x + hw - 0.05, y - hw + 0.05, y + hw - 0.05, z - 0.05 if lv else z, z + 0.15, "Concrete")
        for side in range(4):
            m = Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.pi / 2 * side, 4, "Z")
            sill, head, half = (0.0, 2.3, 0.6) if (lv == 0 and side == 0) or side == 3 else (1.0, 2.3, 0.65)

            def wall():
                span(part, hw - w, hw, -hw, -half, 0, fh, "Concrete")
                span(part, hw - w, hw, half, hw - w, 0, fh, "Concrete")      # a quina é da parede vizinha: duas no mesmo plano piscariam
                span(part, hw - w, hw, -half, half, head, fh, "Concrete")
                if sill:
                    span(part, hw - w, hw, -half, half, 0, sill, "Concrete")
                    span(part, hw - w - 0.05, hw + 0.10, -half - 0.1, half + 0.1, sill, sill + 0.08, "Livery")
                if side in (0, 2) and lv in (1, 3, 4):      # fuligem acima das janelas
                    soot(part, hw, head, half, side * 10 + lv)
            part.transformed(m, wall)
        part.box((x, y, z + fh), (2 * hw + 0.12, 2 * hw + 0.12, 0.16), "Livery" if lv % 2 else "Concrete")
        if lv in (2, 4):                        # sacadas de frente
            span(part, x + hw, x + hw + 1.2, y - 1.5, y + 1.5, z, z + 0.12, "Metal")
            rail(part, (x + hw + 1.15, y - 1.5, z + 0.12), (x + hw + 1.15, y + 1.5, z + 0.12), "Accent")
            for s in (-1, 1):
                rail(part, (x + hw, y + s * 1.5, z + 0.12), (x + hw + 1.15, y + s * 1.5, z + 0.12), "Accent")
    for a, b in (((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1))):
        rail(part, (x + a[0] * hw * 0.96, y + a[1] * hw * 0.96, top + 0.08), (x + b[0] * hw * 0.96, y + b[1] * hw * 0.96, top + 0.08), "Accent")
    put(part, x, y - hw - 1.45, 0, 0, lambda: T.stairs(part, 0, 0, D, top, (top - D) / n, w=2.2, run=4.2))
    for s in (-1, 1):                           # a viga de içar e as mangueiras que secam
        part.beam((x + hw * 0.9, y + s * 1.2, top + 2.6), (x + hw + 1.9, y + s * 1.2, top + 2.6), 0.18, "Accent", height=0.24)
        part.beam((x + hw * 0.9, y + s * 1.2, top), (x + hw * 0.9, y + s * 1.2, top + 2.6), 0.18, "Accent")
    part.tube((x + hw + 1.7, y - 1.3, top + 2.45), (x + hw + 1.7, y + 1.3, top + 2.45), 0.05, "Metal", 12, caps=True)
    for k in range(5):
        yy = y - 1.0 + k * 0.5
        part.sweep([(x + hw + 1.62, yy, top - 10.0 + k * 0.6), (x + hw + 1.62, yy, top + 2.3), (x + hw + 1.70, yy, top + 2.52), (x + hw + 1.78, yy, top + 2.3), (x + hw + 1.80, yy, top - 8.0)], [0.045] * 5, "GlossWhite" if k % 2 else "Accent", sides=8)
    R.sign(part, "TREINAMENTO", x + hw + 0.03, y, FL + fh * 5 + 2.62, 0.5, "GlossWhite", depth=0.05)
    part.box((x + hw + 0.005, y, FL + fh * 5 + 2.62), (0.02, 4.4, 0.72), "Livery")


def training_yard(part):
    """O pátio de treino: um tanque de aço chamuscado sobre uma bacia, a casa de fumaça de contêineres e a pista de obstáculos."""
    rng = seeded("treino-bombeiros")
    x0, x1, y0, y1 = P.solid("Treino")
    asphalt(part, x0, x1, y0, y1)
    cx, cy = x0 + 8.0, y0 + 6.5
    solid_lathe(part, [(6.0, D + 0.01), (6.0, D + 0.35), (5.7, D + 0.35), (5.7, D + 0.02), (0.0, D + 0.02)], "Concrete", 72, (cx, cy))
    part.transformed(truck.along_x(cx - 3.6, cy, D + 2.3), lambda: (solid_lathe(part, [(0.0, -0.55), (0.7, -0.42), (1.2, -0.10), (1.3, 0.2), (1.3, 7.0), (1.2, 7.3), (0.7, 7.62), (0.0, 7.75)], "Nozzle", 48),))
    for k in range(5):
        part.transformed(truck.along_x(cx - 3.0 + k * 1.5, cy, D + 2.3), lambda: solid_lathe(part, [(1.3, 0.0), (1.35, 0.0), (1.35, 0.08), (1.3, 0.08)], "Dark", 48))
    for dx in (-2.2, 2.2):
        for s in (-1, 1):
            part.beam((cx + dx, cy + s * 1.3, D + 0.02), (cx + dx, cy + s * 0.8, D + 1.5), 0.22, "Dark")
        part.beam((cx + dx, cy - 1.2, D + 0.9), (cx + dx, cy + 1.2, D + 0.9), 0.14, "Dark")
    for k in range(10):                         # queimadores
        a = TAU * k / 10
        part.tube((cx + 3.9 * math.cos(a), cy + 3.2 * math.sin(a), D + 0.02), (cx + 3.9 * math.cos(a), cy + 3.2 * math.sin(a), D + 0.32), 0.04, "Metal", 10, caps=True)
    for k, (x, y, z, yaw, sl) in enumerate(((x0 + 4.6, y1 - 4.2, 0.0, 0, "GlossRed"), (x0 + 11.2, y1 - 4.2, 0.0, 0, "Livery2"), (x0 + 6.4, y1 - 4.2, 2.6, 0, "Livery"))):
        def box_():
            R.rounded(part, 0, 0, 3.03, 1.22, 0.03, 0.0, 2.55, sl, bevel=0.02)
            for s in (-1, 1):
                for i in range(20):
                    if not (7 < i < 12):
                        part.box((-2.85 + i * 0.30, s * 1.235, 1.27), (0.15, 0.05, 2.3), sl)
                span(part, -0.55, 0.55, s * 1.22, s * 1.25, 1.0, 1.95, "Dark")
                part.transformed(Matrix.Rotation(math.radians(90 * s), 4, "Z"), lambda: soot(part, 1.252, 1.97, 0.5, 7 * s, 0.45))
            span(part, 3.0, 3.05, -0.9, 0.9, 0.05, 2.3, "Dark")
        put(part, x, y, D + z, yaw, box_)
    for k in range(4):                          # a barreira, o túnel de manilha e os cones
        x = x0 + 2.4 + k * 3.8
        truck.cone(part, x, y1 - 8.0)
    hy = y0 + 14.2
    part.transformed(truck.along_x(x1 - 4.6, hy, D + 0.62), lambda: solid_lathe(part, [(0.48, 0.0), (0.62, 0.0), (0.62, 3.2), (0.48, 3.2), (0.48, 0.0)], "Concrete", 36))
    for s in (-1, 1):
        part.tube((x0 + 1.5, hy + s * 1.2, D), (x0 + 1.5, hy + s * 1.2, D + 2.0), 0.06, "Accent", 12)
    part.box((x0 + 1.5, hy, D + 1.0), (0.10, 2.4, 2.0), "Oak")


def water_tower(part):
    """A caixa d'água dos bombeiros: uma esfera achatada sobre um fuste afilado."""
    x0, x1, y0, y1 = P.solid("CaixaDagua")
    x, y = (x0 + x1) / 2, (y0 + y1) / 2
    solid_lathe(part, [(3.4, D), (3.4, D + 0.3), (2.4, D + 0.35), (1.5, D + 2.0), (1.15, D + 6.0), (1.15, D + 11.5), (1.6, D + 13.0)], "GlossWhite", 64, (x, y))
    R_, h = 5.0, 3.1
    prof = [(R_ * math.cos(a), D + 16.0 + h * math.sin(a)) for a in (math.radians(-72 + 162 * k / 30) for k in range(31))]
    solid_lathe(part, prof + [(0.0, D + 16.0 + h)], "GlossWhite", 72, (x, y))
    solid_lathe(part, [(R_ * 1.004, D + 15.55), (R_ * 1.004, D + 16.45)], "Livery", 72, (x, y))
    solid_lathe(part, [(R_ * 0.985, D + 16.62), (R_ * 0.975, D + 16.80)], "Accent", 72, (x, y))
    ring = [(x + 5.6 * math.cos(TAU * k / 48), y + 5.6 * math.sin(TAU * k / 48)) for k in range(49)]
    solid_lathe(part, [(4.9, D + 14.95), (5.7, D + 14.95), (5.7, D + 15.03), (4.9, D + 15.03)], "Metal", 72, (x, y))
    for zz in (0.55, 1.05):
        part.sweep([(u, v, D + 15.03 + zz) for u, v in ring], [0.025] * 49, "Accent", sides=6)
    for u, v in ring[:-1:2]:
        part.tube((u, v, D + 15.03), (u, v, D + 16.08), 0.022, "Accent", 6)
    A.ladder(part, x - 1.32, y, D + 2.2, D + 12.2, (-1, 0))
    part.tube((x, y, D + 19.0), (x, y, D + 20.2), 0.03, "Metal", 8, caps=True)
    car.put_ball(part, (x, y, D + 19.4), (0.13, 0.13, 0.15), "Lamp", seg=14)
    span(part, x + 1.9, x + 2.3, y - 0.6, y + 0.6, D + 0.3, D + 2.5, "Livery")


def hydrant(part, x, y):
    solid_lathe(part, [(0.20, D), (0.20, D + 0.05), (0.12, D + 0.08), (0.12, D + 0.58), (0.16, D + 0.60), (0.16, D + 0.66), (0.10, D + 0.76), (0.04, D + 0.80), (0.04, D + 0.86), (0.0, D + 0.86)], "GlossRed", 24, (x, y))
    for k in range(3):
        a = math.pi / 2 * (k - 1)
        part.transformed(Matrix.Translation((x, y, D + 0.44)) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((0.10, 0, 0)) @ Matrix.Rotation(math.radians(90), 4, "Y"), lambda: solid_lathe(part, [(0.07, 0.0), (0.07, 0.08), (0.085, 0.08), (0.085, 0.13), (0.0, 0.14)], "Accent", 18))


def fire_station(part):
    rng = seeded("bombeiros")
    asphalt(part, 2.4, 33.6, -37.0, 17.0)
    station(part)
    drill_tower(part)
    training_yard(part)
    water_tower(part)
    for c in P.BAYS_Y:                          # a saída das viaturas, zebrada
        for s in (-1, 1):
            paint(part, 2.6, 13.0, c + s * 2.7 - 0.07, c + s * 2.7 + 0.07, "Accent")
        arrow(part, 10.5, c, 1)
    for k in range(22):
        y = -15.5 + k * 1.45
        part.quad([(15.0, y, D + 0.012), (17.4, y + 1.2, D + 0.012), (17.4, y + 1.7, D + 0.012), (15.0, y + 0.5, D + 0.012)], "Accent", normal=(0, 0, 1))
    for x in (14.85, 17.55):
        paint(part, x - 0.08, x + 0.08, -15.6, 16.6, "Accent")
    x0, x1, y0, y1 = P.solid("Jardim")
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    R.lawn(part, x0, x1, y0, y1, D, rng, density=22.0, hole=lambda x, y: math.hypot(x - cx, y - cy) < 3.0)
    solid_lathe(part, [(2.2, D), (2.2, D + 0.4), (1.5, D + 0.4), (1.5, D + 0.8), (0.0, D + 0.8)], "Concrete", 48, (cx, cy))
    monument(part, cx, cy, D + 0.8)
    for dx, dy in ((-7, -5.5), (-7, 5.5), (7, -5.5), (7, 5.5)):
        put(part, cx + dx, cy + dy, D, rng.uniform(0, 360), lambda: R.tree(part, rng, rng.uniform(5.0, 6.5), rng.uniform(2.0, 2.6)))
    for k in range(3):
        put(part, 8.0, 21.0 + k * 4.0, D, 0, lambda: R.flag(part, 10.0, ("Livery", "GlossRed", "Accent")[k], phase=k * 0.8))
    for x, y in ((4.0, -18.5), (24.0, 18.6), (-23.0, 12.0), (-23.5, -24.0)):
        hydrant(part, x, y)
    for x, y in ((31.5, -30.0), (31.5, -4.0), (31.5, 14.0), (3.6, -33.0)):
        put(part, x, y, D, 0, lambda: R.lamp_post(part, 7.0))


def monument(part, x, y, z):
    """O monumento da brigada: o capacete grande e os dois machados cruzados."""
    for s in (-1, 1):
        a, b = Vector((x - 0.1, y - s * 1.15, z + 0.1)), Vector((x - 0.1, y + s * 1.15, z + 2.9))
        part.beam(a, b, 0.13, "Oak")
        d = (b - a).normalized()
        m = Matrix.Translation(b - d * 0.35) @ Matrix(((1, 0, 0, 0), (0, d.z, d.y, 0), (0, -d.y, d.z, 0), (0, 0, 0, 1)))
        part.transformed(m, lambda: [part.quad(q, "GlossRed" if i else "GlossSilver", normal=n) for i, (q, n) in enumerate(((((0.07, 0.1 * s, -0.16), (0.07, 0.62 * s, -0.34), (0.07, 0.62 * s, 0.34), (0.07, 0.1 * s, 0.16)), (1, 0, 0)), (((-0.07, 0.1 * s, -0.16), (-0.07, 0.62 * s, -0.34), (-0.07, 0.62 * s, 0.34), (-0.07, 0.1 * s, 0.16)), (-1, 0, 0)),
                                             (((0.07, 0.62 * s, -0.34), (-0.07, 0.62 * s, -0.34), (-0.07, 0.62 * s, 0.34), (0.07, 0.62 * s, 0.34)), (0, s, 0)), (((0.07, 0.1 * s, 0.16), (-0.07, 0.1 * s, 0.16), (-0.07, 0.62 * s, 0.34), (0.07, 0.62 * s, 0.34)), (0, 0, 1)), (((0.07, 0.1 * s, -0.16), (-0.07, 0.1 * s, -0.16), (-0.07, 0.62 * s, -0.34), (0.07, 0.62 * s, -0.34)), (0, 0, -1))))])
        part.box_matrix(m @ Matrix.Translation((0, -0.12 * s, 0)) @ Matrix.Diagonal((0.15, 0.5, 0.24, 1)), "GlossRed")
    zc = z + 1.15
    part.transformed(Matrix.Translation((x + 0.45, y, zc)) @ Matrix.Rotation(math.radians(58), 4, "Y"), lambda: (
        solid_lathe(part, [(0.98, 0.0), (1.0, 0.05), (0.72, 0.14), (0.66, 0.40), (0.44, 0.68), (0.0, 0.80)], "GlossRed", 56), part.box((0, 0, 0.58), (1.25, 0.08, 0.50), "GlossRed"),
        part.box((0.74, 0, 0.30), (0.06, 0.46, 0.40), "Accent")))


BUILD = {P.GATE: gatehouse, P.SUBSTATION: substation, P.FIRE: fire_station}


# --- Montagem ------------------------------------------------------------------------------------------------------------------------

def build_one(which):
    part = artlib.Part(P.asset(which))
    B.slab(part, P.footprint(which), f"apoio{which}")
    BUILD[which](part)
    check_views(part, which)
    m = K.FBX_MIRROR_Y
    obj = part.build(mirror_y=m)
    for bay in P.bays(which):
        artlib.socket(obj, f"{P.SOCKET_PREFIX}{bay.name}", (bay.x_engines, bay.y, bay.rocket.axis_z), m)
    for name, (loc, _) in P.logo_sockets(which).items():
        artlib.socket(obj, name, loc, m)
    return obj


def check_views(part, which):
    """Cada ponto de vista está livre e enxerga pelo menos 2 m de interior; a cancela sobe sem bater, e cada veículo cabe na baia e
    sai por ela."""
    tree = BVHTree.FromBMesh(part.bm)
    name = P.NAMES[which]
    for bay in P.bays(which):
        eye = Vector((bay.x_engines, bay.y, bay.rocket.axis_z))
        near = tree.find_nearest(eye)[3]
        deep = sorted(tree.ray_cast(eye, Vector((-1, dy, dz)).normalized())[3] or 99.0 for dy in (-0.3, -0.1, 0.1, 0.3) for dz in (-0.05, 0.15))
        print(f"{name} vista {bay.name}: folga {near:.2f} m, profundidade {deep[len(deep) // 2]:.1f} m")
        if near < 0.3 or deep[len(deep) // 2] < 2.0:
            raise SystemExit(f"{name}: a vista {bay.name} está encoberta")
    if which == P.GATE:
        arm = artlib.Part("cancela")
        barrier_arm(arm)
        for sock, (p, _) in P.logo_sockets(which).items():
            if not sock.startswith("Barrier_"):
                continue
            for up in range(0, 86, 5):
                moving = arm.bm.copy()
                moving.transform(Matrix.Translation(p) @ Matrix.Rotation(math.radians(up), 4, "X"))
                moving.faces.ensure_lookup_table()
                hits = [moving.faces[j].calc_center_median() for _, j in tree.overlap(BVHTree.FromBMesh(moving))]
                hits = [h for h in hits if (h - Vector(p)).length > 0.45]
                moving.free()
                if hits:
                    raise SystemExit(f"{name}: {sock} bate a {up}°, em ({hits[0].x:.2f}, {hits[0].y:.2f}, {hits[0].z:.2f})")
        arm.bm.free()
        print(f"{name}: as quatro cancelas sobem livres")
    if which == P.FIRE:
        for sock, asset in P.TRUCKS.items():
            L, W, H = P.VEHICLES[asset]
            (x, y, z), _ = P.logo_sockets(which)[sock]
            for v in part.bm.verts:             # o corredor do veículo, da vaga até a rua
                if x - L / 2 < v.co.x < 12.0 and abs(v.co.y - y) < W / 2 + 0.15 and z + 0.12 < v.co.z < z + H + 0.1:
                    raise SystemExit(f"{name}: {asset} não sai da {sock}: ({v.co.x:.1f}, {v.co.y:.1f}, {v.co.z:.1f})")
        print(f"{name}: os veículos cabem e saem das baias")


def build_vehicle(name):
    part = artlib.Part(name)
    F.BUILDERS[name](part)
    xs, ys, zs = ([v.co[i] for v in part.bm.verts] for i in range(3))
    for v, limit, what in ((max(xs) - min(xs), P.VEHICLES[name][0], "comprimento"), (max(ys) - min(ys), P.VEHICLES[name][1], "largura"), (max(zs), P.VEHICLES[name][2], "altura")):
        if v > limit:
            raise SystemExit(f"{name}: {what} de {v:.2f} m, máximo {limit} em support_params")
    return part.build(mirror_y=K.FBX_MIRROR_Y)


# --- Revisão ---------------------------------------------------------------------------------------------------------------------------

def place(pieces):
    """As cancelas (duas erguidas) e os veículos nos sockets, só para as imagens."""
    flip = -1 if K.FBX_MIRROR_Y else 1
    out = {w: [] for w in P.LEVELS}

    def add(which, src, loc, rot):
        o = bpy.data.objects.new(f"Posto_{src.name}", src.data)
        o.matrix_world = Matrix.Translation((loc[0], flip * loc[1], loc[2])) @ rot
        bpy.context.scene.collection.objects.link(o)
        o.hide_render = True
        out[which].append(o)
    for k in range(4):
        loc = P.logo_sockets(P.GATE)[f"Barrier_{k + 1}"][0]
        add(P.GATE, pieces[P.BARRIER_ASSET], loc, Matrix.Rotation(math.radians(flip * (80 if k in (1, 2) else 0)), 4, "X"))
    for sock, asset in P.TRUCKS.items():
        add(P.FIRE, pieces[asset], P.logo_sockets(P.FIRE)[sock][0], Matrix())
    add(P.FIRE, pieces["SM_Support_CrashTender"], (24.0, -24.0, D), Matrix.Rotation(math.radians(flip * 25), 4, "Z"))
    add(P.FIRE, pieces["SM_Support_FireEngine"], (21.0, 2.0, D), Matrix.Rotation(math.radians(flip * -20), 4, "Z"))
    return out


def review(objs, pieces):
    posted = place(pieces)
    for o in pieces.values():
        o.hide_render = True
    shoot = B.review_scene(objs, sun_yaw=-35.0)
    shots = {
        P.GATE: [("Portaria", (62.0, -60.0, 34.0), (-2.0, -6.0, 3.0), 28), ("Portaria_frente", (34.0, -3.0, 3.2), (0.0, 0.0, 7.0), 24, 0.2), ("Portaria_guarita", (8.5, 4.6, 2.6), (-2.0, -0.4, 1.9), 26, 0.4),
                 ("Portaria_recepcao", (3.0, 21.5, 2.4), (-7.5, 28.0, 1.7), 18, 0.8), ("Portaria_fundos", (-56.0, 40.0, 24.0), (0.0, 0.0, 4.0), 30), ("Portaria_cima", (2.0, -9.0, 150.0), (2.0, -8.9, 0.0), 34)],
        P.SUBSTATION: [("Subestacao", (70.0, -52.0, 36.0), (-5.0, 0.0, 4.0), 30), ("Subestacao_patio", (-13.5, -23.0, 3.2), (-18.0, 10.0, 5.0), 20, 0.2), ("Subestacao_transformador", (16.0, -21.5, 3.6), (9.0, -11.0, 2.9), 26, 0.2),
                       ("Subestacao_controle", (34.5, -5.0, 2.8), (24.0, 1.5, 1.9), 20, 0.8), ("Subestacao_torre", (-12.0, 34.0, 9.0), (-34.0, 4.0, 14.0), 26, 0.2), ("Subestacao_cima", (-4.0, 0.0, 130.0), (-4.0, 0.1, 0.0), 34)],
        P.FIRE: [("Bombeiros", (62.0, -52.0, 28.0), (-6.0, -2.0, 4.0), 28), ("Bombeiros_frente", (34.0, -12.0, 3.6), (-2.0, 1.0, 4.6), 24, 0.3), ("Bombeiros_baia", (5.5, -8.6, 2.6), (-14.0, -5.0, 2.2), 20, 0.9),
                 ("Bombeiros_armarios", (-15.2, 5.6, 2.0), (-19.4, 2.6, 1.25), 24, 1.5), ("Bombeiros_alarme", (4.6, 19.0, 2.6), (-6.0, 23.5, 1.9), 20, 0.8), ("Bombeiros_torre", (8.0, -52.0, 10.0), (-12.0, -28.0, 9.5), 28, 0.2),
                 ("Bombeiros_treino", (-52.0, -32.0, 9.0), (-33.0, -7.0, 2.5), 28, 0.2), ("Bombeiros_fundos", (-72.0, 46.0, 30.0), (-10.0, 0.0, 4.0), 30), ("Bombeiros_caminhao", (34.0, -30.0, 3.2), (23.5, -23.8, 1.7), 34, 0.2)],
    }
    only = next((v.split("=")[1] for v in sys.argv if v.startswith("--shots=")), "")
    for o in objs:
        which = next(n for n in P.LEVELS if o.name == P.asset(n))
        for q in [o] + posted[which]:
            q.hide_render = False
        for name, *view in shots[which]:
            if not only or name in only.split(","):
                shoot(OUT / f"review_support_{name}.png", *view)
        for q in [o] + posted[which]:
            q.hide_render = True


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    artlib.reset_scene()
    OUT.mkdir(parents=True, exist_ok=True)

    def finish(obj):
        lo = [min(v.co[i] for v in obj.data.vertices) for i in range(3)]
        hi = [max(v.co[i] for v in obj.data.vertices) for i in range(3)]
        print(f"{obj.name:28s} tri={artlib.triangle_count(obj):8d}  min={[round(c, 3) for c in lo]} max={[round(c, 3) for c in hi]}  slots={[m.name for m in obj.data.materials]}")
        if "--no-export" not in args:
            print("  ->", export(obj))
        for child in obj.children:
            child.name = f"{obj.name}:{child.name}"
        return obj
    arm = artlib.Part(P.BARRIER_ASSET)
    barrier_arm(arm)
    pieces = {P.BARRIER_ASSET: finish(arm.build(mirror_y=K.FBX_MIRROR_Y))}
    for name in P.VEHICLES:
        pieces[name] = finish(build_vehicle(name))
    built = [finish(build_one(w)) for w in P.LEVELS]
    if "--review" in args:
        review(built, pieces)


if __name__ == "__main__":
    main()
