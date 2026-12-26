"""Gera a administração nos três níveis (SM_Administration_N1, _N2 e _N3) e o móbile dos planetas (SM_Administration_Planets), e
exporta um FBX por peça em Intermediate/Art/.

    blender -b -P Tools/Art/build_admin.py               # só os FBX
    blender -b -P Tools/Art/build_admin.py -- --review   # FBX e Intermediate/Art/Imagens/revisao/base/administracao/review_admin*.png

O foguete do museu são as malhas de voo do Kestrel 9 e do Mirante-1, em tamanho real. Medidas em admin_params.py; regras em
docs/Arte/ContratoDeModelagem.md, seção Administração.
"""

import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import admin_params as P  # noqa: E402
import artlib  # noqa: E402
import build_hangar as B  # noqa: E402
import build_kestrel9 as KB  # noqa: E402
import build_mission as M  # noqa: E402
import build_teststand as T  # noqa: E402
import car  # noqa: E402
import kestrel9_params as K  # noqa: E402
import lab_props as X  # noqa: E402
import payload_props as Y  # noqa: E402
import props as R  # noqa: E402
import truck  # noqa: E402
from build_depot import solar  # noqa: E402
from build_kestrel9 import export  # noqa: E402
from build_mission import seeded, shrub  # noqa: E402
from build_teststand import rail, span  # noqa: E402
from lab_props import solid_lathe  # noqa: E402

OUT = B.OUT
D = P.DECK_Z
FL = D + 0.15
TAU = 2 * math.pi
put = R.put


# --- Peças comuns -------------------------------------------------------------------------------------------------------------

def sofa(part, w=1.9, slot="Livery"):
    """Sofá de frente para +X, com almofadas e pés de madeira."""
    R.rounded(part, 0.0, 0.0, 0.40, w / 2, 0.08, 0.14, 0.34, slot, bevel=0.03)
    R.rounded(part, -0.34, 0.0, 0.07, w / 2 - 0.04, 0.05, 0.14, 0.76, slot, bevel=0.04)      # a estrutura do encosto
    n = max(1, round(w / 0.75))
    for k in range(n):
        y = -w / 2 + 0.14 + (w - 0.28) * (k + 0.5) / n
        R.rounded(part, 0.06, y, 0.35, (w - 0.30) / n / 2, 0.07, 0.33, 0.46, slot, bevel=0.05)
        R.rounded(part, -0.20, y, 0.10, (w - 0.30) / n / 2, 0.06, 0.44, 0.82, slot, bevel=0.05)
    for s in (-1, 1):
        R.rounded(part, 0.0, s * (w / 2 - 0.02), 0.40, 0.10, 0.07, 0.14, 0.60, slot, bevel=0.05)
        for x in (-0.3, 0.3):
            part.tube((x, s * (w / 2 - 0.15), 0.0), (x, s * (w / 2 - 0.15), 0.15), 0.022, "Oak", 10)


def low_table(part, r=0.45):
    solid_lathe(part, [(r, 0.36), (r, 0.40), (0.0, 0.40)], "Oak", 36)
    solid_lathe(part, [(0.0, 0.36), (r, 0.36)], "Oak", 36)
    for k in range(3):
        a = TAU * k / 3
        part.tube((r * 0.8 * math.cos(a), r * 0.8 * math.sin(a), 0.0), (r * 0.5 * math.cos(a), r * 0.5 * math.sin(a), 0.36), 0.018, "Metal", 10)


def planter(part, x, y, z, h, r, rng, tree=False):
    """Um vaso com terra: uma planta de interior ou, com `tree`, uma árvore pequena."""
    R.rounded(part, x, y, r, r, r * 0.35, z, z + h, "GlossWhite", bevel=0.04)
    R.soil(part, x, y, r - 0.07, r - 0.07, z + h)
    if tree:
        put(part, x, y, z + h, 0, lambda: R.tree(part, rng, 3.6, 1.2))
    else:
        R.potted(part, x, y, z + h, r * 1.35, rng)


def rocket_model(part, h):
    """Maquete do Kestrel 9 em pé, sobre uma base de madeira, com `h` metros de altura."""
    s = h / K.TOTAL if hasattr(K, "TOTAL") else h / (K.STAGE1_LENGTH + K.STAGE2_LENGTH + K.FAIRING_LENGTH)
    r, rf = K.RADIUS * s, K.FAIRING_DIAMETER / 2 * s
    z1, z2 = K.STAGE1_LENGTH * s, (K.STAGE1_LENGTH + K.STAGE2_LENGTH) * s
    b = 0.12 * h ** 0.5
    solid_lathe(part, [(r * 2.6, 0.0), (r * 2.6, b), (r * 2.3, b * 1.15), (0.0, b * 1.15)], "Oak", 48)
    z0 = b * 1.15 + 0.02 * h
    for k in range(9):
        a = TAU * k / 8
        q = r * 0.68 if k < 8 else 0.0
        part.lathe([(r * 0.20, z0 - 0.012 * h), (r * 0.11, z0 + 0.012 * h)], "Nozzle", 16, offset=(q * math.cos(a), q * math.sin(a)))
    part.tube((0, 0, b), (0, 0, z0 + 0.02 * h), r * 0.18, "Metal", 12)
    solid_lathe(part, [(0.0, z0 + 0.008 * h), (r, z0 + 0.008 * h), (r, z0 + z1 * 0.84), (r * 1.001, z0 + z1 * 0.84)], "GlossWhite", 40)
    solid_lathe(part, [(r, z0 + z1 * 0.84), (r, z0 + z1)], "GlossBlack", 40)
    solid_lathe(part, [(r * 1.004, z0 + z1 * 0.62), (r * 1.004, z0 + z1 * 0.74)], "Livery", 40)
    solid_lathe(part, [(r, z0 + z1), (r, z0 + z2), (rf, z0 + z2 + 0.012 * h)], "GlossWhite", 40)
    n = 14
    nose = [(rf, z0 + z2 + 0.012 * h), (rf, z0 + z2 + 0.095 * h)] + [(rf * math.cos(math.pi / 2 * k / n) ** 0.8, z0 + z2 + 0.095 * h + (h * 0.10) * math.sin(math.pi / 2 * k / n)) for k in range(1, n)] + [(0.0, z0 + z2 + 0.195 * h)]
    solid_lathe(part, nose, "GlossWhite", 40)
    solid_lathe(part, [(rf * 1.004, z0 + z2 + 0.03 * h), (rf * 1.004, z0 + z2 + 0.05 * h)], "Accent", 40)


def parasol_table(part, rng, slot="Livery"):
    """Mesa de café com guarda-sol e quatro cadeiras."""
    solid_lathe(part, [(0.30, 0.0), (0.30, 0.03), (0.03, 0.05), (0.03, 0.72), (0.42, 0.72), (0.42, 0.75), (0.0, 0.75)], "Metal", 32)
    part.tube((0, 0, 0.7), (0, 0, 2.55), 0.022, "Oak", 12)
    n = 8
    for k in range(n):
        a, b = TAU * k / n, TAU * (k + 1) / n
        p, q, t = (1.45 * math.cos(a), 1.45 * math.sin(a), 2.18), (1.45 * math.cos(b), 1.45 * math.sin(b), 2.18), (0, 0, 2.62)
        sl = slot if k % 2 else "Body"
        part.quad([p, q, t], sl, normal=(0, 0, 1))
        part.quad([(u, v, w - 0.015) for u, v, w in (p, q, t)], "Body", normal=(0, 0, -1))
        part.tube((0, 0, 2.30), ((p[0]) * 0.55, (p[1]) * 0.55, 2.42), 0.008, "Oak", 6)
        for s in (-1, 1):
            part.quad([p, q, (q[0], q[1], 2.04), (p[0], p[1], 2.04)], sl, normal=(s * math.cos((a + b) / 2), s * math.sin((a + b) / 2), 0))
    for k in range(4):
        a = TAU * k / 4 + rng.uniform(0.2, 0.9)
        put(part, 0.80 * math.cos(a), 0.80 * math.sin(a), 0, math.degrees(a) + 180 + rng.uniform(-15, 15), lambda: R.folding_chair(part, slot))
    R.mug(part, 0.18, 0.10, 0.75, "Body")


# --- O módulo, escritório no nível 1 e café depois ------------------------------------------------------------------------------

def module(part, level):
    """Dois módulos pré-fabricados lado a lado, abertos para um deque de madeira com pergolado."""
    rng = seeded("modulo")
    cafe = level > 1
    x0, x1, y0, y1 = -11.0, -4.0, 51.0, 63.0
    z0, h = D + 0.45, 2.85
    top = z0 + h
    skin = "Body" if not cafe else "Livery"
    for x in (x0 + 0.4, (x0 + x1) / 2, x1 - 0.4):
        for k in range(5):
            y = y0 + 0.4 + (y1 - y0 - 0.8) * k / 4
            span(part, x - 0.2, x + 0.2, y - 0.2, y + 0.2, D, z0 - 0.15, "Concrete")
    span(part, x0, x1, y0, y1, z0 - 0.15, z0, "Dark")
    n = 40
    for k in range(n):                  # piso de tábuas
        y = y0 + 0.1 + (y1 - y0 - 0.2) * k / n
        span(part, x0 + 0.1, x1, y, y + (y1 - y0 - 0.2) / n - 0.012, z0, z0 + 0.03, "Oak")
    span(part, x0, x0 + 0.12, y0, y1, z0, top, skin)
    for y, s in ((y0, 1), (y1, -1)):
        span(part, x0, x1, y, y + s * 0.12, z0, top, skin)
    for k in range(int((y1 - y0) / 0.30)):      # frisos da chapa
        part.box((x0 - 0.015, y0 + 0.15 + k * 0.30, (z0 + top) / 2), (0.03, 0.12, h - 0.1), skin)
    for y, s in ((y0, -1), (y1, 1)):
        for k in range(int((x1 - x0) / 0.30)):
            if not (6 < k < 15):
                part.box((x0 + 0.15 + k * 0.30, y + s * 0.015, (z0 + top) / 2), (0.12, 0.03, h - 0.1), skin)
        span(part, x0 + 2.2, x0 + 4.4, y - 0.05, y + 0.05, z0 + 0.95, z0 + 2.25, "Glass")
        for a, b, c, d in ((2.1, 4.5, 0.88, 0.95), (2.1, 4.5, 2.25, 2.32), (2.1, 2.2, 0.88, 2.32), (4.4, 4.5, 0.88, 2.32)):
            span(part, x0 + a, x0 + b, y - 0.08, y + 0.08, z0 + c, z0 + d, "Dark")
    ym = (y0 + y1) / 2
    for x in (x0, x1):                  # quadros dos dois módulos
        for y in (y0, ym - 0.08, ym + 0.08, y1):
            if x == x0 or y in (y0, y1):
                part.box((x, y, (z0 + top) / 2), (0.16, 0.16, h + 0.15), "Dark")
    part.box((x1, ym, (z0 + top) / 2), (0.14, 0.14, h), "Dark")
    span(part, x0 - 0.15, x1 + 0.35, y0 - 0.15, y1 + 0.15, top, top + 0.16, "Body" if not cafe else "Oak")
    span(part, x1 + 0.35, x1 + 0.42, y0 - 0.15, y1 + 0.15, top - 0.06, top + 0.22, "Livery" if not cafe else "Accent")
    span(part, x0 + 0.12, x1, y0 + 0.12, y1 - 0.12, top - 0.02, top - 0.005, "Body")
    for y in (y0 + 2.2, ym, y1 - 2.2):
        for x in (-9.2, -6.2):
            span(part, x - 0.08, x + 0.08, y - 0.7, y + 0.7, top - 0.08, top - 0.02, "LightPanel")
    for y, s in ((y0 + 0.13, 1), (y1 - 0.13, -1)):
        span(part, x0 + 0.12, x1, y - 0.01, y + 0.01, z0, top, "Body")
    span(part, x0 + 0.12, x0 + 0.14, y0 + 0.12, y1 - 0.12, z0, top, "Body" if not cafe else "Oak")
    # deque com pergolado e degraus
    for k in range(22):
        span(part, x1 + 0.03 + k * 0.205, x1 + 0.22 + k * 0.205, y0, y1, z0 - 0.08, z0 - 0.03, "Wood")
    xd = x1 + 4.55
    span(part, x1, xd, y0 + 0.05, y0 + 0.12, D, z0 - 0.08, "Wood")
    span(part, x1, xd, y1 - 0.12, y1 - 0.05, D, z0 - 0.08, "Wood")
    for k in range(2):
        span(part, xd, xd + 0.38 * (2 - k), ym - 1.8, ym + 1.8, D + 0.15 * k, D + 0.15 * (k + 1), "Wood")
    for y in (y0 + 0.15, ym - 2.0, ym + 2.0, y1 - 0.15):
        part.box((xd - 0.15, y, (z0 + top) / 2), (0.12, 0.12, h + 0.1), "Oak")
    part.box((xd - 0.15, ym, top + 0.05), (0.10, y1 - y0, 0.20), "Oak")
    for k in range(25):
        part.box(((x1 + xd) / 2 + 0.2, y0 + 0.2 + k * (y1 - y0 - 0.4) / 24, top + 0.20), (4.7, 0.05, 0.14), "Oak")
    for ya, yb in ((y0 + 0.15, ym - 2.0), (ym + 2.0, y1 - 0.15)):
        for zz in (0.5, 0.95):
            part.beam((xd - 0.15, ya, z0 + zz), (xd - 0.15, yb, z0 + zz), 0.06, "Oak")
    for k in range(9):                  # varal de luzes
        a, b = Vector((x1 + 0.4, y0 + 0.5 + k * 1.35, top)), Vector((xd - 0.2, y0 + 0.5 + k * 1.35, top))
        if k % 2 == 0:
            pts = [a.lerp(b, t) - Vector((0, 0, 0.35 * math.sin(math.pi * t))) for t in (j / 12 for j in range(13))]
            part.sweep(pts, [0.007] * 13, "Dark", sides=5)
            for p in pts[1:-1:2]:
                car.put_ball(part, (p.x, p.y, p.z - 0.06), (0.032, 0.032, 0.042), "LightPanel", seg=12)
    zf = z0 + 0.03
    if cafe:
        cafe_inside(part, rng, x0, x1, y0, y1, zf)
        R.sign(part, "CAFÉ DO MÓDULO", xd - 0.02, ym, top + 0.66, 0.66, "Livery", depth=0.06)
        for k in range(5):
            part.beam((xd - 0.07, ym - 2.6 + k * 1.3, top + 0.12), (xd - 0.07, ym - 2.6 + k * 1.3, top + 0.55), 0.03, "Metal")
        for y in (y0 + 2.4, y1 - 2.4):
            put(part, x1 + 2.3, y, z0 - 0.03, rng.uniform(0, 90), lambda: parasol_table(part, rng, "Accent"))
        for y in (y0 - 0.2,):
            planter(part, x1 + 3.6, y - 0.6, D, 0.6, 0.5, rng)
    else:
        office_inside(part, rng, x0, x1, y0, y1, zf)
        R.sign(part, "ORBITAL VENTURES", xd - 0.02, ym, top + 0.66, 0.66, "Livery", depth=0.06)
        for k in range(5):
            part.beam((xd - 0.07, ym - 2.9 + k * 1.45, top + 0.12), (xd - 0.07, ym - 2.9 + k * 1.45, top + 0.55), 0.03, "Metal")
        for y, yaw in ((y0 + 2.0, 60), (y0 + 3.6, 110)):
            put(part, x1 + 2.2, y, z0 - 0.03, yaw, lambda: R.folding_chair(part))
        put(part, x1 + 1.2, y0 + 2.8, z0 - 0.03, 0, lambda: low_table(part))
        for y in (y1 - 1.2, y1 - 3.0):
            planter(part, x1 + 3.7, y, z0 - 0.03, 0.5, 0.38, rng)
    # no teto: o ar-condicionado e a antena
    R.rounded(part, -9.0, y0 + 2.0, 0.6, 0.45, 0.05, top + 0.16, top + 0.95, "Livery2", bevel=0.03)
    solid_lathe(part, [(0.32, top + 0.95), (0.32, top + 0.99), (0.0, top + 1.0)], "Dark", 28, (-9.0, y0 + 2.0))
    if level == 1:
        part.tube((-9.5, y1 - 1.2, top), (-9.5, y1 - 1.2, P.top_z(1)), 0.035, "Metal", 12, caps=True)
        M.yagi(part, M.aimed(-9.5, y1 - 1.2, P.top_z(1) - 1.0, 10, 8), 1.4, 7)
    solar(part, -8.2, -4.4, y0 + 0.6, y1 - 4.0, top + 0.20, 2, 5, tilt=0.35)


def office_inside(part, rng, x0, x1, y0, y1, z):
    """O escritório dos fundadores: as mesas, o quadro de planos, a primeira maquete e o cantinho do café."""
    for k, y in enumerate((y0 + 1.7, y0 + 4.2)):
        put(part, x0 + 1.5, y, z, 0, lambda: R.folding_table(part, 2.0))
        for dy, kind in ((-0.42, "text"), (0.30, ("ascent", "orbit")[k])):
            put(part, x0 + 1.28, y + dy, z + 0.74, -8 if dy > 0 else 8, lambda: R.monitor(part, 0.56, 0.34, kind, rng))
        part.box((x0 + 1.72, y - 0.05, z + 0.755), (0.14, 0.44, 0.02), "Dark")
        R.mug(part, x0 + 1.70, y + 0.62, z + 0.74, ("Accent", "Livery")[k])
        part.box((x0 + 1.6, y - 0.75, z + 0.765), (0.30, 0.21, 0.05), "Body", rotation_z=0.2)
        put(part, x0 + 2.45, y, z, rng.uniform(-30, 30), lambda: R.chair(part))
    put(part, x0 + 0.17, y0 + 3.0, z + 1.15, 0, lambda: R.whiteboard(part, rng, 3.6, 1.25))
    put(part, x0 + 1.0, (y0 + y1) / 2 + 0.6, z, 0, lambda: rocket_model(part, 2.1))
    put(part, x0 + 0.45, y1 - 4.0, z, 0, lambda: X.shelf(part, 1.6, 1.9, rng))
    # balcão do café
    xb, yb = x0 + 0.55, y1 - 1.7
    span(part, xb - 0.35, xb + 0.35, yb - 1.1, yb + 1.1, z, z + 0.88, "Body")
    span(part, xb - 0.38, xb + 0.40, yb - 1.13, yb + 1.13, z + 0.88, z + 0.92, "Oak")
    R.rounded(part, xb, yb + 0.6, 0.16, 0.14, 0.03, z + 0.92, z + 1.27, "Dark", bevel=0.02)
    solid_lathe(part, [(0.07, z + 0.94), (0.08, z + 1.06), (0.05, z + 1.10)], "Glass", 20, (xb + 0.08, yb + 0.25))
    for k in range(4):
        R.mug(part, xb + 0.1, yb - 0.2 - k * 0.14, z + 0.92, ("Body", "Livery", "Accent", "Body")[k])
    solid_lathe(part, [(0.15, z), (0.15, z + 0.95), (0.13, z + 0.98), (0.135, z + 1.02), (0.135, z + 1.32), (0.05, z + 1.40), (0.0, z + 1.40)], "GlossBlue", 28, (xb + 0.1, yb + 1.45))
    put(part, x0 + 4.6, y1 - 1.0, z, -90, lambda: sofa(part, 2.0, "Livery"))
    put(part, x0 + 4.6, y1 - 2.2, z, 0, lambda: low_table(part, 0.40))
    put(part, x0 + 0.17, y1 - 4.0, z + 2.0, 0, lambda: (span(part, -0.02, 0.0, -0.75, 0.75, 0.0, 0.62, "Dark"), R.screen(part, R.flat(0.004), -0.72, 0.72, 0.02, 0.60, "map", rng)))


def cafe_inside(part, rng, x0, x1, y0, y1, z):
    """O café: o balcão, a máquina de expresso, a vitrine, o cardápio e as mesinhas."""
    ym = (y0 + y1) / 2
    xb = x0 + 2.0
    span(part, xb - 0.35, xb + 0.35, ym - 3.2, ym + 3.2, z, z + 1.02, "Body")
    for k in range(32):
        part.box((xb + 0.36, ym - 3.1 + k * 0.2, z + 0.5), (0.03, 0.12, 0.96), "Oak")
    span(part, xb - 0.40, xb + 0.46, ym - 3.28, ym + 3.28, z + 1.02, z + 1.07, "GlossWhite")
    R.rounded(part, xb - 0.02, ym - 1.9, 0.26, 0.42, 0.05, z + 1.12, z + 1.55, "Metal", bevel=0.03)      # máquina de expresso
    for s in (-1, 1):
        part.tube((xb + 0.24, ym - 1.9 + s * 0.18, z + 1.36), (xb + 0.36, ym - 1.9 + s * 0.18, z + 1.36), 0.035, "Metal", 14, caps=True)
        part.tube((xb + 0.34, ym - 1.9 + s * 0.18, z + 1.33), (xb + 0.52, ym - 1.9 + s * 0.18, z + 1.31), 0.014, "Dark", 8, caps=True)
        part.box((xb + 0.1, ym - 1.9 + s * 0.35, z + 1.095), (0.05, 0.05, 0.05), "Dark")
    for k in range(6):
        R.mug(part, xb - 0.1 + 0.11 * (k % 2), ym - 2.15 + 0.12 * (k // 2), z + 1.55, "Body")
    span(part, xb - 0.28, xb + 0.30, ym + 0.3, ym + 2.1, z + 1.07, z + 1.10, "Dark")       # vitrine
    for zz in (1.10, 1.30):
        for k in range(8):
            car.put_ball(part, (xb + 0.05, ym + 0.45 + k * 0.21, z + zz + 0.045), (0.07, 0.06, 0.04), ("Accent", "Oak", "Body")[k % 3], seg=12)
        span(part, xb - 0.25, xb + 0.26, ym + 0.3, ym + 2.1, z + zz + 0.17, z + zz + 0.18, "Metal")
    for s in (0.3, 2.1):
        span(part, xb - 0.28, xb + 0.28, ym + s - 0.01, ym + s + 0.01, z + 1.07, z + 1.50, "Metal")
    for k, (kind, w) in enumerate((("text", 1.5), ("text", 1.5), ("launch", 1.1))):
        y = ym - 2.2 + k * 1.75
        put(part, x0 + 0.17, y, z + 1.75, 0, lambda: (span(part, -0.02, 0.0, -w / 2 - 0.04, w / 2 + 0.04, -0.03, 0.83, "Dark"), R.screen(part, R.flat(0.004), -w / 2, w / 2, 0.0, 0.80, kind, rng)))
    for x, y in ((x1 - 1.6, y0 + 1.3), (x1 - 1.6, y1 - 1.3), (x1 - 3.4, y1 - 1.2)):
        solid_lathe(part, [(0.24, z), (0.24, z + 0.03), (0.03, z + 0.05), (0.03, z + 0.72), (0.36, z + 0.72), (0.36, z + 0.75), (0.0, z + 0.75)], "Oak", 30, (x, y))
        for s in (-1, 1):
            put(part, x + s * 0.65, y, z, 180 if s > 0 else 0, lambda: R.folding_chair(part, "Accent"))
        R.mug(part, x + 0.1, y - 0.1, z + 0.75, "Body")
    for k in range(5):
        y = ym - 2.6 + k * 1.3
        part.tube((xb + 0.1, y, z + 2.80), (xb + 0.1, y, z + 2.32), 0.006, "Dark", 6)
        solid_lathe(part, [(0.03, z + 2.32), (0.14, z + 2.16), (0.135, z + 2.16), (0.0, z + 2.28)], "Accent", 24, (xb + 0.1, y))
        car.put_ball(part, (xb + 0.1, y, z + 2.19), (0.04, 0.04, 0.05), "LightPanel", seg=12)


def module_yard(part):
    """O pátio do nível 1: o carro, as bicicletas, a caixa de correio e as árvores."""
    rng = seeded("patio-admin")
    put(part, 10.0, 48.2, D, 180, lambda: car.car(part, "hatch", "GlossRed"))
    put(part, 10.0, 52.4, D, 180, lambda: car.car(part, "suv", "GlossSilver"))
    for y in (46.4, 50.2, 54.4):
        span(part, 7.2, 12.6, y - 0.05, y + 0.05, D + 0.002, D + 0.008, "Body")
    for k in range(3):
        put(part, 8.6, 58.0 + k * 0.75, D, 4 * (k - 1), lambda: bicycle(part, ("Accent", "Livery", "GlossRed")[k]))
    for k in range(4):                  # o paraciclo
        y = 57.62 + k * 0.75
        part.sweep([(8.1, y, D), (8.1, y, D + 0.7), (8.3, y, D + 0.82), (8.7, y, D + 0.82), (8.9, y, D + 0.7), (8.9, y, D)], [0.025] * 6, "Metal", sides=10)
    part.box((6.0, 54.6, D + 0.55), (0.07, 0.07, 1.1), "Oak")
    part.transformed(Matrix.Translation((5.75, 54.6, D + 1.18)) @ Matrix.Rotation(math.radians(90), 4, "Y"), lambda: solid_lathe(part, [(0.0, 0.0), (0.13, 0.0), (0.13, 0.5), (0.0, 0.5)], "Livery", 24))
    part.box((6.1, 54.76, D + 1.32), (0.03, 0.02, 0.20), "Accent")
    put(part, 12.0, 64.0, D, 0, lambda: R.flag(part, 9.0 - D - 0.2, "Livery"))
    for x, y in ((-14.5, 46.5), (-14.5, 68.5), (2.0, 68.5), (14.5, 69.0)):
        put(part, x, y, D, rng.uniform(0, 360), lambda: R.tree(part, rng, rng.uniform(5.0, 6.8), rng.uniform(2.2, 2.9)))


def bicycle(part, slot):
    """Bicicleta ao longo de X, com rodas raiadas."""
    for x in (-0.52, 0.52):
        ring = [(x + 0.33 * math.cos(TAU * k / 32), 0, 0.35 + 0.33 * math.sin(TAU * k / 32)) for k in range(33)]
        part.sweep(ring, [0.018] * 33, "Dark", sides=8)
        for k in range(14):
            a = TAU * k / 14
            part.tube((x, 0, 0.35), (x + 0.32 * math.cos(a), 0, 0.35 + 0.32 * math.sin(a)), 0.002, "Metal", 3)
        part.tube((x, -0.05, 0.35), (x, 0.05, 0.35), 0.022, "Metal", 12, caps=True)
    bb, seat, head, rear, front = (-0.08, 0, 0.32), (-0.22, 0, 0.82), (0.36, 0, 0.84), (-0.52, 0, 0.35), (0.52, 0, 0.35)
    for a, b, r in ((bb, seat, 0.016), (bb, head, 0.019), (seat, head, 0.016), (seat, rear, 0.009), (bb, rear, 0.010), (head, front, 0.014)):
        part.tube(a, b, r, slot, 10)
    part.tube(seat, (-0.25, 0, 0.94), 0.012, "Metal", 10)
    car.put_ball(part, (-0.25, 0, 0.96), (0.13, 0.065, 0.030), "Dark", seg=14)
    part.tube(head, (0.33, 0, 0.98), 0.012, "Metal", 10)
    part.sweep([(0.28, -0.28, 0.97), (0.36, -0.20, 1.0), (0.36, 0.20, 1.0), (0.28, 0.28, 0.97)], [0.012] * 4, "Dark", sides=8)
    part.transformed(Matrix.Translation(bb) @ Matrix.Rotation(math.radians(90), 4, "X"), lambda: solid_lathe(part, [(0.0, 0.02), (0.085, 0.02), (0.085, 0.03), (0.0, 0.03)], "Metal", 24))
    part.beam((-0.08, 0.06, 0.32), (0.02, 0.06, 0.20), 0.02, "Metal")
    part.beam((-0.08, -0.06, 0.32), (-0.18, -0.06, 0.44), 0.02, "Metal")


# --- A sede ----------------------------------------------------------------------------------------------------------------------

def headquarters(part, level):
    """A sede: uma lâmina de concreto sobre pilares, com a fachada em grelha funda, o saguão alto no meio e a sala do conselho
    em balanço no último andar. No nível 3, a grelha é branca e ganha jardineiras."""
    rng = seeded("sede")
    modern = level == 3
    q = P.HQ
    x0, x1, y0, y1 = q["x0"], q["x1"], q["y0"], q["y1"]
    top = FL + P.HQ_TOP
    z1 = FL + q["ground"]
    wall = "GlossWhite" if modern else "Concrete"
    lob = P.LOBBY
    span(part, x0, x1 + 4.5, y0, y1, D, FL, "Concrete")
    # térreo: alas recuadas de vidro atrás dos pilares, e o saguão aberto
    for ya, yb in ((y0, -lob), (lob, y1)):
        span(part, x0, x1 - 2.2, ya, yb, FL, z1, wall)
        span(part, x1 - 2.2, x1 - 2.14, ya + 0.3, yb - 0.3, FL + 0.3, z1 - 0.6, "Glass")
        for k in range(8):
            part.box((x1 - 2.10, ya + 0.3 + (yb - ya - 0.6) * k / 7, (FL + z1) / 2), (0.14, 0.10, z1 - FL - 0.4), "Metal")
    for k in range(14):
        y = y0 + (y1 - y0) * k / 13
        if abs(y) > 2.5:
            part.beam((x1 - 0.55, y, FL), (x1 - 0.55, y, z1), 0.42, wall, height=0.85, up=(1, 0, 0))
    lobby(part, rng, level, x1, z1, lob)
    # andares: o miolo, e a grelha por fora
    ba, bb, bo = P.BOARD
    zb = top - q["floor"]
    span(part, x0 + 0.9, x1 - 0.9, y0 + 0.3, y1 - 0.3, z1, zb, "Body")
    for a, b in ((y0 + 0.3, ba), (bb, y1 - 0.3)):
        span(part, x0 + 0.9, x1 - 0.9, a, b, zb, top, "Body")
    span(part, x0 + 0.9, -8.2, ba, bb, zb, top, "Body")
    nb = 26
    for face, s in ((x1, 1), (x0, -1)):
        for lv in range(q["floors"]):
            za = z1 + lv * q["floor"]
            for k in range(nb):
                ya, yb = y0 + (y1 - y0) * k / nb, y0 + (y1 - y0) * (k + 1) / nb
                if s > 0 and lv == q["floors"] - 1 and ya > ba - 0.1 and yb < bb + 0.1:
                    continue
                xg = face - s * 0.88
                part.quad([(xg, ya + 0.2, za + 0.75), (xg, yb - 0.2, za + 0.75), (xg, yb - 0.2, za + q["floor"] - 0.35), (xg, ya + 0.2, za + q["floor"] - 0.35)], "Glass", normal=(s, 0, 0))
                part.quad([(xg, ya + 0.2, za + 0.75), (xg, yb - 0.2, za + 0.75), (face, yb - 0.2, za + 0.42), (face, ya + 0.2, za + 0.42)], wall, normal=(s * 0.2, 0, 1))      # peitoril inclinado
                part.box((xg + s * 0.02, (ya + yb) / 2, za + 2.0), (0.06, 0.06, 2.6), "Metal")
                if modern and s > 0 and (k + 2 * lv) % 5 < 2:       # jardineiras em diagonal
                    for j in range(60):
                        p = (face - 0.25 + rng.uniform(-0.2, 0.15), rng.uniform(ya + 0.25, yb - 0.25), za + 0.55 + rng.uniform(0, 0.45))
                        R.leaf(part, p, Vector((rng.uniform(0.1, 0.5), rng.uniform(-0.3, 0.3), rng.uniform(-0.2, 0.9))).normalized() * rng.uniform(0.2, 0.34), 0.07, rng, max(0, rng.gauss(0.08, 0.1)))
            # as peças horizontais e verticais da grelha
            a0 = [(y0, y1)] if not (s > 0 and lv == q["floors"] - 1) else [(y0, ba), (bb, y1)]
            for a, b in a0:
                span(part, min(face, face - s * 0.9), max(face, face - s * 0.9), a, b, za, za + 0.42, wall)
                for k in range(nb + 1):
                    y = y0 + (y1 - y0) * k / nb
                    if a - 0.01 <= y <= b + 0.01:
                        w = 0.26 if k in (0, nb) else 0.20
                        span(part, min(face, face - s * 0.9), max(face, face - s * 0.9), max(y0, y - w), min(y1, y + w), za + 0.42, za + q["floor"], wall)
    for y, s in ((y0, -1), (y1, 1)):            # empenas cegas, com um rasgo de vidro
        span(part, x0, x1, y - 0.3 * (s > 0), y + 0.3 * (s < 0), z1 - 0.0, top, wall)
        span(part, (x0 + x1) / 2 - 0.9, (x0 + x1) / 2 + 0.9, y - 0.04, y + 0.04, z1 + 0.8, top - 0.9, "Glass")
        for k in range(10):
            part.box(((x0 + x1) / 2, y + s * 0.06, z1 + 0.8 + k * (top - z1 - 1.7) / 9), (1.8, 0.10, 0.10), "Metal")
        for k in range(1, 5):
            part.box(((x0 + x1) / 2, y + s * 0.005, z1 + k * q["floor"]), (x1 - x0, 0.02, 0.05), "Livery2")
    ground_back(part, x0, y0, y1, z1, wall)
    boardroom(part, rng, modern, zb, top)
    # cobertura
    span(part, x0 - 0.3, x1 + 0.3, y0 - 0.3, y1 + 0.3, top, top + 0.5, wall)
    span(part, x1 + 0.28, x1 + 0.36, y0 - 0.3, y1 + 0.3, top + 0.05, top + 0.45, "Livery")
    for y in (y0 - 0.3, y1 + 0.1):
        span(part, x0 - 0.3, x1 + 0.3, y, y + 0.2, top + 0.5, top + 1.1, wall)
    span(part, x0 - 0.3, x0 - 0.1, y0, y1, top + 0.5, top + 1.1, wall)
    R.sign(part, "ORBITAL VENTURES", x1 + 0.1, 0.0, top + 1.45, 1.9, "Livery", depth=0.25)
    for k in range(11):
        part.beam((x1, -9.5 + k * 1.9, top + 0.5), (x1, -9.5 + k * 1.9, top + 0.95), 0.06, "Metal")
    R.rounded(part, -11.0, 0.0, 3.0, 5.0, 0.2, top + 0.5, top + 3.4, wall, bevel=0.08)       # casa de máquinas dos elevadores
    if modern:
        solar(part, x0 + 1.0, x1 - 2.0, y0 + 1.5, -6.5, top + 0.8, 6, 9, tilt=0.6)
        solar(part, x0 + 1.0, x1 - 2.0, 6.5, y1 - 1.5, top + 0.8, 6, 9, tilt=0.6)
    else:
        for k in range(3):
            y = 11.0 + k * 4.6
            R.rounded(part, -10.0, y, 1.7, 1.6, 0.12, top + 0.5, top + 2.3, "Metal", bevel=0.08)
            solid_lathe(part, [(1.1, top + 2.3), (1.1, top + 2.5), (1.0, top + 2.5), (1.0, top + 2.36), (0.0, top + 2.36)], "Dark", 32, (-10.0, y))
    zt = P.top_z(2)
    part.lathe([(0.16, top + 3.4), (0.06, zt)], "Metal", 14, offset=(-11.0, 0.0))
    car.put_ball(part, (-11.0, 0.0, zt - 0.15), (0.14, 0.14, 0.15), "Lamp", seg=14)
    for k in range(3):
        M.yagi(part, M.aimed(-11.0, 0.0, top + 4.6 + k * 0.9, 120 * k, 5), 1.4, 7)
    canopy(part, modern)


def ground_back(part, x0, y0, y1, z1, wall):
    """O térreo visto por trás e de lado: janelas em fita, a doca com a porta de enrolar e a saída de serviço."""
    for ya, yb in ((y0 + 1.5, -9.0), (9.0, y1 - 1.5)):
        span(part, x0 - 0.05, x0 + 0.1, ya, yb, FL + 2.0, FL + 4.6, "Glass")
        n = round((yb - ya) / 1.6)
        for k in range(n + 1):
            part.box((x0 - 0.08, ya + (yb - ya) * k / n, FL + 3.3), (0.16, 0.10, 2.7), "Metal")
        span(part, x0 - 0.45, x0, ya - 0.2, yb + 0.2, FL + 4.7, FL + 4.9, wall)
        span(part, x0 - 0.18, x0, ya - 0.2, yb + 0.2, FL + 1.8, FL + 1.95, wall)
    span(part, x0 - 0.12, x0, -5.6, -0.8, D, FL + 3.9, "Livery")
    for k in range(18):
        part.box((x0 - 0.14, -3.2, FL + 0.15 + k * 0.2), (0.05, 4.3, 0.16), "Livery2")
    span(part, x0 - 1.8, x0, -6.0, -0.4, FL + 4.1, FL + 4.3, wall)
    span(part, x0 - 1.82, x0 - 1.76, -6.0, -0.4, FL + 4.06, FL + 4.34, "Livery")
    for y in (3.2, 5.6):
        span(part, x0 - 0.08, x0, y - 0.6, y + 0.6, FL, FL + 2.4, "Livery2")
        span(part, x0 - 0.11, x0 - 0.08, y - 0.48, y + 0.48, FL + 0.03, FL + 2.28, "Livery")
        part.box((x0 - 0.15, y + 0.3, FL + 1.1), (0.05, 0.04, 0.22), "Metal")
        part.box((x0 - 0.15, y, FL + 2.75), (0.3, 0.4, 0.10), "Dark")
        part.box((x0 - 0.16, y, FL + 2.69), (0.22, 0.32, 0.02), "LightPanel")
    for y, s in ((y0, -1), (y1, 1)):
        for k in range(5):
            x = x0 + 2.4 + k * 2.9
            span(part, x - 0.95, x + 0.95, y - 0.05, y + 0.05, FL + 1.0, FL + 4.8, "Glass")
            for q in (-0.98, 0.0, 0.98):
                part.box((x + q, y + s * 0.07, FL + 2.9), (0.09, 0.12, 3.9), "Metal")


def lobby(part, rng, level, x1, z1, lob):
    """O saguão: a recepção, a parede de madeira, a escada, a maquete de cinco metros e os sofás."""
    modern = level == 3
    xb = -12.0
    span(part, P.HQ["x0"], xb, -lob, lob, FL, z1, "GlossWhite" if modern else "Concrete")
    span(part, xb, x1 - 0.2, -lob, lob, FL, FL + 0.02, "GlossWhite")
    for i in range(6):                          # o piso em xadrez largo
        for j in range(8):
            if (i + j) % 2:
                span(part, xb + i * 2.0, xb + (i + 1) * 2.0 - 0.2 * (i == 5), -lob + j * 2.0, -lob + (j + 1) * 2.0, FL + 0.02, FL + 0.023, "Livery2")
    for k in range(40):
        y = -lob + 0.2 + k * (2 * lob - 0.4) / 39
        part.box((xb + 0.06, y, (FL + z1) / 2), (0.12, 0.22, z1 - FL - 0.1), "Oak")
    for y, s in ((-lob, 1), (lob, -1)):
        span(part, xb, x1 - 2.2, y - 0.02, y + 0.02, FL, z1, "Body")
    span(part, xb, x1 - 0.3, -lob, lob, z1 - 0.12, z1 - 0.02, "Body")
    for i in range(4):
        for j in range(6):
            x, y = xb + 1.8 + i * 2.7, -6.6 + j * 2.64
            part.lathe([(0.0, z1 - 0.20), (0.42, z1 - 0.20)], "LightPanel", 32, offset=(x, y))
            solid_lathe(part, [(0.42, z1 - 0.22), (0.48, z1 - 0.22), (0.48, z1 - 0.12), (0.42, z1 - 0.12)], "Accent" if not modern else "GlossWhite", 32, (x, y))
    R.sign(part, "ORBITAL VENTURES", xb + 0.15, 0.0, FL + 4.4, 0.72, "GlossWhite", depth=0.08)
    # recepção em curva
    pts = [(-9.0 + 1.1 * math.cos(a) - 1.1, 3.1 * math.sin(a)) for a in (math.radians(-80 + 160 * k / 24) for k in range(25))]
    for (xa, ya), (xc, yc) in zip(pts, pts[1:]):
        for za, zc, sl, o in ((0.0, 1.04, "Oak" if not modern else "GlossWhite", 0.0), (0.10, 0.16, "LightPanel", 0.012), (0.52, 0.64, "Livery", 0.010)):
            part.quad([(xa + o, ya, FL + za), (xc + o, yc, FL + za), (xc + o, yc, FL + zc), (xa + o, ya, FL + zc)], sl, normal=(1, ya * 0.3, 0))
        part.quad([(xa + 0.05, ya, FL + 1.06), (xc + 0.05, yc, FL + 1.06), (xc - 0.55, yc * 0.9, FL + 1.06), (xa - 0.55, ya * 0.9, FL + 1.06)], "GlossWhite", normal=(0, 0, 1))
        part.quad([(xa + 0.05, ya, FL + 1.02), (xc + 0.05, yc, FL + 1.02), (xc + 0.05, yc, FL + 1.06), (xa + 0.05, ya, FL + 1.06)], "GlossWhite", normal=(1, 0, 0))
    for y in (-1.3, 1.3):
        put(part, -9.5, y, FL + 1.06, 0, lambda: R.monitor(part, 0.5, 0.30, "text", rng))
        put(part, -10.6, y, FL, 180, lambda: R.chair(part))
    put(part, -3.6, -4.9, FL + 0.02, 0, lambda: rocket_model(part, 5.0))
    # a escada que sobe pela parede do lado +Y
    n = 22
    for k in range(n):
        x, z = -2.6 - k * 0.36, FL + 0.16 + k * (z1 - FL - 1.0) / n
        span(part, x - 0.19, x + 0.19, lob - 2.1, lob - 0.3, z, z + 0.07, "Oak")
    for y in (lob - 2.15, lob - 0.30):
        a, b = Vector((-2.4, y, FL)), Vector((-2.6 - n * 0.36, y, z1 - 0.85))
        part.beam(a, b, 0.06, "Body" if modern else "Dark", height=0.30)
        part.beam(a + Vector((0, 0, 1.05)), b + Vector((0, 0, 1.05)), 0.05, "Metal")
        for k in range(9):
            e = a.lerp(b, k / 8)
            part.tube(e, e + Vector((0, 0, 1.05)), 0.015, "Metal", 8)
    for y, yaw in ((1.6, 180), (4.1, 180)):
        put(part, -2.4, y, FL + 0.02, yaw, lambda: sofa(part, 1.9, "Livery" if modern else "Accent"))
    put(part, -3.7, 2.85, FL + 0.02, 0, lambda: low_table(part, 0.5))
    for y in (-7.0, 5.9):
        planter(part, -1.4, y, FL, 0.6, 0.42, rng, tree=False)
    # a frente só tem caixilhos
    for k in range(9):
        y = -lob + 2 * lob * k / 8
        part.box((x1 - 0.5, y, (FL + z1) / 2), (0.14, 0.08, z1 - FL), "Metal")
    for z in (FL + 0.05, FL + 2.9):
        part.box((x1 - 0.5, 0, z), (0.12, 2 * lob, 0.08), "Metal")


def boardroom(part, rng, modern, zb, top):
    """A sala do conselho: uma caixa que avança da fachada, aberta para a vista, com a mesa comprida."""
    ba, bb, bo = P.BOARD
    sl = "Livery"
    xb = -8.0
    span(part, -0.9, bo, ba - 0.3, bb + 0.3, zb - 0.35, zb, sl)
    span(part, xb, -0.9, ba, bb, zb - 0.02, zb, "Body")
    span(part, xb, bo, ba - 0.3, bb + 0.3, top - 0.30, top + 0.02, sl)
    for y, s in ((ba, -1), (bb, 1)):
        span(part, xb, bo, min(y, y + s * 0.3), max(y, y + s * 0.3), zb, top - 0.3, sl)
    z = zb + 0.02
    span(part, xb, bo - 0.1, ba, bb, zb, z, "Oak")
    span(part, xb - 0.2, xb, ba, bb, z, top - 0.3, "Body")
    for k in range(48):
        part.box((xb + 0.04, ba + 0.2 + k * (bb - ba - 0.4) / 47, (z + top - 0.3) / 2), (0.08, 0.16, top - 0.5 - z), "Oak" if not modern else "Livery2")
    put(part, xb + 0.12, 0.0, z + 0.9, 0, lambda: (span(part, -0.03, 0.0, -2.1, 2.1, -0.05, 1.75, "Dark"), R.screen(part, R.flat(0.004), -2.05, 2.05, 0.0, 1.70, "map", rng)))
    for s in (-1, 1):
        put(part, xb + 0.12, s * 4.6, z + 0.9, 0, lambda: (span(part, -0.03, 0.0, -1.2, 1.2, -0.05, 1.45, "Dark"), R.screen(part, R.flat(0.004), -1.15, 1.15, 0.0, 1.40, ("bars", "ascent")[s > 0], rng)))
    # a mesa ao longo de Y, com catorze lugares
    xt = -2.6
    n = 24
    half = lambda t: 0.62 + 0.22 * math.cos(math.pi * t / 2)  # noqa: E731  mais larga no meio
    ts = [-1 + 2 * k / n for k in range(n + 1)]
    for zz, d in ((0.74, 1), (0.69, -1)):
        part.grid([[(xt + s * half(t), 6.2 * t, z + zz) for t in (ts if d > 0 else ts[::-1])] for s in (1, -1)], "Oak")
    for s in (-1, 1):
        for a, b in zip(ts, ts[1:]):
            part.quad([(xt + s * half(a), 6.2 * a, z + 0.69), (xt + s * half(b), 6.2 * b, z + 0.69), (xt + s * half(b), 6.2 * b, z + 0.74), (xt + s * half(a), 6.2 * a, z + 0.74)], "Oak", normal=(s, 0, 0))
        span(part, xt - 0.62, xt + 0.62, s * 6.2 - 0.01, s * 6.2 + 0.01, z + 0.69, z + 0.74, "Oak")
        R.rounded(part, xt, s * 3.2, 0.28, 0.75, 0.1, z, z + 0.69, "Dark")
        for k in range(6):
            y = -4.8 + k * 1.92
            put(part, xt + s * 1.25, y, z, 180 if s > 0 else 0, lambda: R.chair(part, "Dark"))
            part.box((xt + s * 0.45, y, z + 0.748), (0.21, 0.297, 0.012), "Body", rotation_z=rng.uniform(-0.15, 0.15))
        put(part, xt, s * 7.0, z, -90 * s, lambda: R.chair(part, "Livery"))
    put(part, xt, 0.0, z + 0.74, 0, lambda: rocket_model(part, 0.75))
    for k in range(5):
        y = -5.2 + k * 2.6
        span(part, xt - 0.06, xt + 0.06, y - 1.0, y + 1.0, top - 0.62, top - 0.56, "LightPanel")
        for s in (-1, 1):
            part.tube((xt, y + s * 0.8, top - 0.56), (xt, y + s * 0.8, top - 0.3), 0.005, "Dark", 5)
    for k in range(9):                          # caixilhos e o guarda-corpo
        y = ba + (bb - ba) * k / 8
        part.box((bo - 0.12, y, (zb + top - 0.3) / 2), (0.10, 0.06, top - 0.3 - zb), "Metal")
    part.box((bo - 0.12, 0, z + 1.0), (0.06, bb - ba, 0.05), "Metal")
    for s in (-1, 1):
        planter(part, bo - 0.8, s * 8.9, z, 0.5, 0.34, rng)


def canopy(part, modern):
    """A marquise da entrada: uma asa de concreto, dobrada para cima, sobre dois pilares em V."""
    xs = [0.2 + 11.4 * k / 20 for k in range(21)]
    f = lambda x, y: FL + 4.5 + 1.1 * ((x - 0.2) / 11.4) ** 2 + 0.9 * (abs(y) / 7.0) ** 2  # noqa: E731
    ys = [-7.0 + 14.0 * k / 24 for k in range(25)]
    part.grid([[(x, y, f(x, y) + 0.28) for y in ys] for x in xs], "GlossWhite" if modern else "Concrete")
    part.grid([[(x, y, f(x, y)) for y in ys[::-1]] for x in xs], "Oak")
    g = [[(x, y, f(x, y)) for y in ys] for x in xs]
    for e, n in ((g[-1], (1, 0, 0)), (g[0], (-1, 0, 0)), ([r[0] for r in g], (0, -1, 0)), ([r[-1] for r in g], (0, 1, 0))):
        for p, q in zip(e, e[1:]):
            part.quad([p, q, (q[0], q[1], q[2] + 0.28), (p[0], p[1], p[2] + 0.28)], "Livery", normal=n)
    for s in (-1, 1):
        for d in (-1, 1):
            part.beam((8.0, s * 4.2, D), (8.0 + d * 1.7, s * 4.2, f(8.0 + d * 1.7, 4.2) + 0.05), 0.30, "GlossWhite" if modern else "Concrete", height=0.42)
        for x in (3.2, 6.4, 9.6):
            part.lathe([(0.0, f(x, s * 2.4) - 0.03), (0.28, f(x, s * 2.4) - 0.03)], "LightPanel", 28, offset=(x, s * 2.4))
    span(part, 4.5, 11.5, -1.6, 1.6, D + 0.002, D + 0.02, "Livery")           # o tapete


def auditorium(part, level):
    """O auditório: um tambor de teto inclinado, com nervuras em volta e o letreiro."""
    modern = level == 3
    x, y, r, h = P.AUDITORIUM
    wall = "GlossWhite" if modern else "Concrete"
    n = 72
    f = lambda a: D + h + 1.6 * math.cos(a)  # noqa: E731  mais alto do lado +X
    ring = [TAU * k / n for k in range(n + 1)]
    part.grid([[(x + r * math.cos(a), y + r * math.sin(a), z(a)) for a in ring] for z in (lambda a: D, f)], wall)
    for k in range(48):
        a = TAU * k / 48
        u, v = math.cos(a), math.sin(a)
        if abs(math.atan2(v, u)) > 0.34:
            part.beam((x + (r + 0.18) * u, y + (r + 0.18) * v, D), (x + (r + 0.18) * u, y + (r + 0.18) * v, f(a) + 0.15), 0.22, "Oak" if modern else wall, height=0.45, up=(u, v, 0))
    part.grid([[(x + q * math.cos(a), y + q * math.sin(a), D + h + 1.6 * q / r * math.cos(a) + dz) for a in ring] for q, dz in ((r + 0.5, 0.0), (r + 0.5, 0.45), (r, 0.45), (0.01, 0.45))], "Livery" if modern else wall)
    part.sweep([(x + (r + 0.52) * math.cos(a), y + (r + 0.52) * math.sin(a), D + h + 1.6 * (r + 0.5) / r * math.cos(a) + 0.22) for a in ring], [0.10] * (n + 1), "Livery", sides=8)
    for s in (-1, 1):
        span(part, x + r - 0.3, x + r + 0.25, y + s * 1.0 - 0.9, y + s * 1.0 + 0.9, D + 0.02, D + 2.6, "Glass")
        part.tube((x + r + 0.32, y + s * 0.2, D + 0.8), (x + r + 0.32, y + s * 0.2, D + 1.7), 0.02, "Metal", 10, caps=True)
    span(part, x + r - 0.8, x + r + 2.0, y - 3.4, y + 3.4, D + 3.0, D + 3.3, "Livery")
    span(part, x + r - 0.5, x + r + 1.8, y - 3.0, y + 3.0, D + 2.96, D + 3.0, "LightPanel")
    span(part, x + r + 1.9, x + r + 2.02, y - 3.4, y + 3.4, D + 2.96, D + 4.0, "Livery")
    R.sign(part, "AUDITÓRIO", x + r + 2.05, y, D + 3.48, 0.74, "GlossWhite", depth=0.06)


def fountain(part, level):
    """A fonte da entrada: o espelho d'água redondo e a escultura de órbitas, cercados de gramado."""
    rng = seeded("fonte")
    x0, x1, y0, y1 = P.solid("Fonte")
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    hole = lambda x, y: abs(y - cy) < 1.6 or abs(x - cx) < 1.2 or math.hypot(x - cx, y - cy) < 8.4  # noqa: E731
    R.lawn(part, x0, x1, y0, y1, D, rng, density=22.0, hole=hole)
    solid_lathe(part, [(6.2, D), (6.2, D + 0.45), (5.8, D + 0.50), (5.6, D + 0.48), (5.6, D + 0.30)], "Concrete", 96, (cx, cy))
    part.lathe([(0.0, D + 0.32), (5.62, D + 0.32)][::-1], "Glass", 96, offset=(cx, cy))
    part.lathe([(6.22, D + 0.12), (6.22, D + 0.18)], "LightPanel", 96, offset=(cx, cy))
    solid_lathe(part, [(1.1, D + 0.3), (0.9, D + 0.9), (0.35, D + 1.3), (0.25, D + 2.4), (0.0, D + 2.5)], "GlossWhite", 48, (cx, cy))
    c = Vector((cx, cy, D + 4.4))
    car.put_ball(part, c, (0.75, 0.75, 0.75), "Livery", seg=48)
    for inc, node, r, sl in ((25, 0, 1.7, "Metal"), (70, 60, 2.0, "Accent"), (110, 120, 2.3, "Metal")):
        m = Matrix.Rotation(math.radians(node), 4, "Z") @ Matrix.Rotation(math.radians(inc), 4, "X")
        part.sweep([c + m @ Vector((r * math.cos(TAU * k / 72), r * math.sin(TAU * k / 72), 0)) for k in range(73)], [0.055] * 73, sl, sides=10)
        car.put_ball(part, c + m @ Vector((r, 0, 0)), (0.16, 0.16, 0.16), "GlossWhite", seg=16)
    part.tube((cx, cy, D + 2.4), (cx, cy, D + 3.7), 0.10, "Metal", 18)
    for k in range(12):                         # bicos d'água
        a = TAU * k / 12
        solid_lathe(part, [(0.07, D + 0.3), (0.05, D + 0.46), (0.0, D + 0.47)], "Metal", 14, (cx + 4.4 * math.cos(a), cy + 4.4 * math.sin(a)))
    for k in range(8):
        a = TAU * (k + 0.5) / 8
        put(part, cx + 7.4 * math.cos(a), cy + 7.4 * math.sin(a), D, math.degrees(a) + 180, lambda: R.bench(part))
    for dx in (-10.5, 10.5):
        for dy in (-13.5, -8.5, 8.5, 13.5):
            put(part, cx + dx, cy + dy, D, rng.uniform(0, 360), lambda: R.palm(part, rng, rng.uniform(9.0, 12.5)))      # palmeiras-imperiais, como numa entrada de honra


def coffee_garden(part):
    """O jardim do café: mesas com guarda-sol entre canteiros e árvores."""
    rng = seeded("jardim-cafe")
    x0, x1, y0, y1 = P.solid("Horta")
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    path = lambda x, y: abs(y - 57.0) < 1.5 or math.hypot(x - cx, y - cy) < 7.0 or (abs(x - cx) < 1.3 and y < cy)  # noqa: E731
    R.lawn(part, x0, x1, y0, y1, D, rng, density=18.0, hole=path)
    for k in range(5):
        a = TAU * k / 5 + 0.4
        put(part, cx + 4.6 * math.cos(a), cy + 4.6 * math.sin(a), D, rng.uniform(0, 90), lambda: parasol_table(part, rng, ("Livery", "Accent")[k % 2]))
    put(part, cx, cy, D, 0, lambda: R.tree(part, rng, 7.5, 3.0, 6000))
    for s in (-1, 1):
        R.hedge(part, cx + s * 10.5 - 4.0, cx + s * 10.5 + 4.0, y0 + 1.6, y0 + 2.4, D, 0.9, rng)
    for dx, dy in ((-13, -15), (13, -15), (-13, -5), (13, -5), (-13, 5), (13, 5), (-12, 17), (12, 17), (0, 17)):
        put(part, cx + dx, cy + dy, D, rng.uniform(0, 360), lambda: R.tree(part, rng, rng.uniform(5.0, 7.0), rng.uniform(2.1, 2.8)))


def service(part):
    """O apoio dos fundos: a torre de resfriamento, o gerador e a doca do lixo."""
    x0, x1, y0, y1 = P.solid("Servico")
    for k in range(2):
        y = y0 + 4.0 + k * 6.0
        span(part, x0 + 0.6, x0 + 6.0, y - 2.5, y + 2.5, D, D + 0.3, "Concrete")
        R.rounded(part, x0 + 3.3, y, 2.5, 2.3, 0.15, D + 0.5, D + 4.2, "Livery2", bevel=0.08)
        for s in (-1, 1):
            for j in range(10):
                part.box((x0 + 3.3, y + s * 2.31, D + 1.0 + j * 0.26), (4.4, 0.08, 0.10), "Dark")
        solid_lathe(part, [(1.7, D + 4.2), (1.6, D + 4.9), (1.5, D + 4.9), (1.5, D + 4.35), (0.0, D + 4.35)], "Body", 44, (x0 + 3.3, y))
        for j in range(6):
            m = Matrix.Translation((x0 + 3.3, y, D + 4.6)) @ Matrix.Rotation(TAU * j / 6 + k, 4, "Z") @ Matrix.Translation((0.75, 0, 0)) @ Matrix.Rotation(0.4, 4, "X")
            part.box_matrix(m @ Matrix.Diagonal((1.3, 0.34, 0.02, 1)), "Metal")
    R.rounded(part, x1 - 2.4, y0 + 4.0, 1.6, 2.6, 0.08, D + 0.2, D + 2.7, "Livery", bevel=0.05)
    part.tube((x1 - 2.4, y0 + 5.6, D + 2.7), (x1 - 2.4, y0 + 5.6, D + 3.9), 0.12, "Metal", 16)
    for k in range(3):
        R.rounded(part, x1 - 2.4, y0 + 10.6 + k * 1.7, 0.55, 0.65, 0.06, D + 0.12, D + 1.25, ("GlossBlue", "GlossRed", "Accent")[k], bevel=0.04)


# --- Nível 3: a torre ---------------------------------------------------------------------------------------------------------------

def tower_point(a, z, scale=1.0):
    """Ponto da fachada: um triângulo de cantos redondos que afina e torce com a altura. `a` é o ângulo no corpo da torre."""
    t = P.TOWER
    u = max(0.0, min(1.0, (z - P.TOWER["lobby"]) / (P.TOWER_TOP - P.TOWER["lobby"])))
    r = t["r"] * (1.0 - t["taper"] * u ** 1.5) * (1.0 + t["tri"] * math.cos(3 * a)) * scale
    b = a + math.radians(t["twist"]) * u
    return Vector((t["x"] + r * math.cos(b), t["y"] + r * math.sin(b), D + z))


def tower(part):
    """A torre da sede nova: vinte e três andares torcidos, três jardins suspensos e a coroa com a agulha."""
    rng = seeded("torre-admin")
    t = P.TOWER
    n = 96
    angs = [TAU * k / n for k in range(n + 1)]
    z0, fh = t["lobby"], t["floor"]
    # jardins: (primeiro andar, ângulo do canto)
    gardens = ((4, 0.0), (10, TAU / 3), (16, 2 * TAU / 3))

    def cut(lv, k):
        a = (k + 0.5) * TAU / n
        for g, c in gardens:
            if g <= lv < g + 3 and abs((a - c + math.pi) % TAU - math.pi) < 0.46:
                return True
        return False

    def ring(z, s):
        return [tower_point(a, z, s) for a in angs]
    for lv in range(t["floors"] + 1):
        z = z0 + lv * fh
        open_ = [lv < t["floors"] and cut(lv, k) and cut(lv - 1, k) for k in range(n)]      # vazada no meio de um jardim
        k = 0
        while k < n:                                        # a laje avança da fachada, em trechos iguais
            e = k
            while e < n and open_[e] == open_[k]:
                e += 1
            s = 0.64 if open_[k] else 1.03
            seg = angs[k:e + 1]
            lo, hi = [tower_point(a, z, s) for a in seg], [tower_point(a, z + 0.42, s) for a in seg]
            part.grid([lo, hi], "GlossWhite")
            part.grid([hi, [tower_point(a, z + 0.42, 0.50) for a in seg]], "GlossWhite")
            part.grid([[tower_point(a, z, 0.50) for a in seg], lo], "GlossWhite")
            for j in (k, e):
                if open_[k] and 0 < j < n:                  # o topo cortado da laje
                    a = angs[j]
                    part.quad([tower_point(a, z, 0.64), tower_point(a, z, 1.03), tower_point(a, z + 0.42, 1.03), tower_point(a, z + 0.42, 0.64)], "GlossWhite", normal=(tower_point((seg[0] + seg[-1]) / 2, z) - tower_point(a, z)))
            k = e
        if lv == t["floors"]:
            break
        for k in range(n):
            a, b = angs[k], angs[k + 1]
            za, zb = z + 0.42, z + fh
            s = 0.62 if cut(lv, k) else 0.985
            part.quad([tower_point(a, za, s), tower_point(b, za, s), tower_point(b, zb, s), tower_point(a, zb, s)], "Glass", panel=rng.random() * 0.4,
                      normal=tower_point((a + b) / 2, z, 1.0) - Vector((t["x"], t["y"], D + z)))
            if cut(lv, k) != cut(lv, k - 1):            # as paredes laterais do jardim
                q = [tower_point(a, za, 0.62), tower_point(a, za, 1.0), tower_point(a, zb, 1.0), tower_point(a, zb, 0.62)]
                part.quad(q, "Oak")
                part.quad(q[::-1], "Oak")
    # as lâminas que seguem a torção
    zs = [z0 + (P.TOWER_TOP - z0) * k / 60 for k in range(61)]
    for j in range(48):
        a = TAU * j / 48
        sl = "Livery" if j % 8 == 0 else "Body"
        k = j * 2
        prev = None
        for za, zb in zip(zs, zs[1:]):
            lv = int((za - z0 + 0.01) / fh)
            if cut(min(lv, t["floors"] - 1), k) or cut(min(lv, t["floors"] - 1), k - 1):
                prev = None
                continue
            p, q = tower_point(a, za, 1.045), tower_point(a, zb, 1.045)
            out = (p - Vector((t["x"], t["y"], p.z))).normalized()
            part.beam(p, q, 0.12, sl, height=0.42 if sl == "Body" else 0.60, up=out)
            prev = q
    for g, c in gardens:                                  # as árvores e os guarda-corpos dos jardins
        z = z0 + g * fh + 0.42
        for da, s, h in ((-0.26, 0.84, 6.4), (0.02, 0.90, 7.6), (0.28, 0.82, 5.8)):
            p = tower_point(c + da, z, s)
            part.transformed(Matrix.Translation(p), lambda: (solid_lathe(part, [(0.95, 0.0), (1.0, 0.55), (0.85, 0.55), (0.85, 0.45), (0.0, 0.45)], "GlossWhite", 32),
                                                              solid_lathe(part, [(0.85, 0.47), (0.0, 0.49)], "Bark", 32), put(part, 0, 0, 0.48, 0, lambda: R.tree(part, rng, h, 1.9))))
        for k in range(9):
            p = tower_point(c - 0.36 + k * 0.09, z, 0.95)
            solid_lathe(part, [(0.24, p.z), (0.32, p.z + 0.34), (0.28, p.z + 0.34), (0.27, p.z + 0.28)], "GlossWhite", 28, (p.x, p.y))
            solid_lathe(part, [(0.275, p.z + 0.29), (0.0, p.z + 0.30)], "Bark", 28, (p.x, p.y))
            shrub(part, p.x, p.y, p.z + 0.30, 0.42, rng)
        for zz in (0.55, 1.05):
            part.sweep([tower_point(c - 0.45 + 0.9 * k / 16, z, 1.0) + Vector((0, 0, zz)) for k in range(17)], [0.03] * 17, "Metal", sides=8)
    # a coroa, cortada em diagonal, com o jardim do terraço e a agulha
    zt = P.TOWER_TOP + 0.42
    rise = lambda a: 3.2 + 3.0 * math.cos(a + math.radians(t["twist"]))  # noqa: E731  mais alta do lado +X
    part.grid([ring(zt, 1.03), [tower_point(a, zt, 1.0) + Vector((0, 0, rise(a))) for a in angs]], "Livery")
    part.grid([[tower_point(a, zt, 0.97) + Vector((0, 0, rise(a))) for a in angs], [tower_point(a, zt, 0.97) for a in angs]], "Body")
    part.grid([[tower_point(a, zt, 1.0) + Vector((0, 0, rise(a))) for a in angs], [tower_point(a, zt, 0.97) + Vector((0, 0, rise(a))) for a in angs]], "GlossWhite")
    part.sweep([tower_point(a, zt, 1.012) + Vector((0, 0, rise(a) - 0.5)) for a in angs], [0.10] * (n + 1), "LightPanel", sides=8)
    part.quad([tower_point(a, zt - 0.02, 0.98) for a in angs[:-1]], "Livery2", normal=(0, 0, 1))
    for k in range(6):
        p = tower_point(TAU * k / 6 + 0.3, zt, 0.62)
        planter(part, p.x, p.y, p.z, 0.6, 0.7, rng)
    cx, cy = t["x"], t["y"]
    solid_lathe(part, [(2.6, D + zt), (2.6, D + zt + 3.0), (2.2, D + zt + 3.4), (0.9, D + zt + 3.8), (0.45, D + zt + 5.0), (0.10, P.SPIRE - 0.6), (0.0, P.SPIRE)], "GlossWhite", 40, (cx, cy))
    for k in range(3):
        zz = D + zt + 5.4 + k * 2.0
        solid_lathe(part, [(0.5, zz), (0.62, zz + 0.1), (0.62, zz + 0.3), (0.5, zz + 0.4)], "Lamp" if k == 1 else "Livery", 24, (cx, cy))
    tower_lobby(part, rng)


def tower_lobby(part, rng):
    """O saguão da torre, com dois andares de altura: o núcleo de madeira, a recepção, as catracas e os sofás em volta."""
    t = P.TOWER
    cx, cy, r, h = t["x"], t["y"], t["r"], t["lobby"]
    solid_lathe(part, [(r + 3.0, D), (r + 3.0, FL), (0.0, FL)], "Concrete", 96, (cx, cy))
    solid_lathe(part, [(r * 0.93, FL), (r * 0.93, FL + 0.02), (0.0, FL + 0.02)], "GlossWhite", 96, (cx, cy))
    for q in (0.55, 0.72):
        solid_lathe(part, [(r * q + 0.06, FL + 0.02), (r * q + 0.06, FL + 0.026), (r * q - 0.06, FL + 0.026), (r * q - 0.06, FL + 0.02)], "Livery", 96, (cx, cy))
    solid_lathe(part, [(5.0, FL), (5.0, D + h)], "Body", 64, (cx, cy))
    for k in range(72):
        a = TAU * k / 72
        part.box((cx + 5.06 * math.cos(a), cy + 5.06 * math.sin(a), (FL + D + h) / 2), (0.16, 0.26, h - 0.2), "Oak", rotation_z=a)
    for k, a in enumerate((-0.55, 0.0, 0.55)):  # os elevadores
        m = Matrix.Translation((cx, cy, FL)) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((5.12, 0, 0))
        part.transformed(m, lambda: (span(part, 0.0, 0.10, -1.0, 1.0, 0.0, 2.7, "Dark"), span(part, 0.10, 0.13, -0.86, -0.01, 0.02, 2.5, "Metal"), span(part, 0.10, 0.13, 0.01, 0.86, 0.02, 2.5, "Metal"),
                                     span(part, 0.10, 0.12, -0.25, 0.25, 2.55, 2.66, "ScreenWarm")))
    R.sign(part, "ORBITAL VENTURES", cx + 5.30, cy, FL + 4.4, 0.62, "GlossWhite", depth=0.08)
    # o teto e as luzes em anel
    solid_lathe(part, [(5.0, D + h - 0.05), (r * 1.0, D + h - 0.05)], "Body", 96, (cx, cy))
    for q in (0.50, 0.66, 0.82):
        solid_lathe(part, [(r * q - 0.10, D + h - 0.10), (r * q + 0.10, D + h - 0.10)], "LightPanel", 96, (cx, cy))
    # pilares inclinados que continuam as lâminas, e os caixilhos: a metade de trás é fechada
    for k in range(24):
        a = TAU * k / 24
        p = tower_point(a, h, 1.0)
        u = Vector((math.cos(a - 0.12), math.sin(a - 0.12), 0))
        part.beam((cx + (r + 1.2) * u.x, cy + (r + 1.2) * u.y, FL), tuple(p), 0.34, "GlossWhite", height=0.5, up=tuple(u))
    for k in range(72):
        a, b = TAU * k / 72, TAU * (k + 1) / 72
        q = r * 0.93
        mid = (a + b) / 2
        if math.cos(mid) < 0.15:
            part.quad([(cx + q * math.cos(a), cy + q * math.sin(a), FL), (cx + q * math.cos(b), cy + q * math.sin(b), FL), (cx + q * math.cos(b), cy + q * math.sin(b), D + h), (cx + q * math.cos(a), cy + q * math.sin(a), D + h)], "Glass", normal=(math.cos(mid), math.sin(mid), 0))
        if k % 2 == 0:
            part.box((cx + q * math.cos(a), cy + q * math.sin(a), (FL + D + h) / 2), (0.16, 0.07, h - 0.15), "Metal", rotation_z=a)
    for z in (FL + 0.05, FL + 3.2):
        part.sweep([(cx + r * 0.93 * math.cos(TAU * k / 72), cy + r * 0.93 * math.sin(TAU * k / 72), z) for k in range(73)], [0.045] * 73, "Metal", sides=6)
    # balcões, catracas, sofás e plantas
    for s in (-1, 1):
        a = s * 0.95
        m = Matrix.Translation((cx, cy, FL + 0.02)) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((8.0, 0, 0))
        part.transformed(m, lambda: (R.rounded(part, 0, 0, 0.42, 1.9, 0.38, 0.0, 1.05, "GlossWhite", bevel=0.04), R.rounded(part, 0, 0, 0.43, 1.91, 0.39, 0.42, 0.50, "LightPanel"),
                                     put(part, -0.1, 0.7, 1.05, 0, lambda: R.monitor(part, 0.5, 0.30, "text", rng)), put(part, -0.1, -0.7, 1.05, 0, lambda: R.monitor(part, 0.5, 0.30, "map", rng))))
        for q in (1.45, 1.75):
            m2 = Matrix.Translation((cx, cy, FL + 0.02)) @ Matrix.Rotation(s * q, 4, "Z") @ Matrix.Translation((11.2, 0, 0)) @ Matrix.Rotation(math.pi, 4, "Z")
            part.transformed(m2, lambda: sofa(part, 2.4, "Livery"))
        planter(part, cx + 11.6 * math.cos(s * 1.1), cy + 11.6 * math.sin(s * 1.1), FL + 0.02, 0.7, 0.6, rng, tree=True)
    for k in range(6):
        y = cy - 2.75 + k * 1.1
        R.rounded(part, cx + 6.9, y, 0.55, 0.09, 0.06, FL + 0.02, FL + 1.02, "Metal", bevel=0.03)
        part.box((cx + 7.2, y, FL + 1.03), (0.12, 0.06, 0.012), "ScreenLine")
        if k < 5:
            part.box((cx + 6.9, y + 0.32, FL + 0.65), (0.03, 0.42, 0.7), "Livery")


def build_planets():
    """O móbile do saguão: o Sol e os planetas em hastes, pendurados por um cabo. O pivô é o ponto de fixação, no alto."""
    part = artlib.Part(P.PLANETS_ASSET)
    part.tube((0, 0, -2.2), (0, 0, 0), 0.02, "Metal", 12)
    solid_lathe(part, [(0.16, -0.06), (0.16, 0.0), (0.0, 0.0)], "Metal", 28)
    solid_lathe(part, [(0.0, -2.26), (0.10, -2.2), (0.10, -2.0), (0.0, -1.94)], "Metal", 24)
    car.put_ball(part, (0, 0, -3.0), (0.62, 0.62, 0.62), "LightPanel", seg=40)
    part.tube((0, 0, -2.5), (0, 0, -2.2), 0.015, "Metal", 10)
    planets = ((1.05, 20, -0.35, 0.085, "Livery2"), (1.45, 200, -0.60, 0.15, "Oak"), (1.90, 95, -0.25, 0.16, "GlossBlue"), (2.30, 300, -0.75, 0.12, "GlossRed"),
               (2.85, 150, -0.45, 0.40, "Accent"), (3.35, 345, -0.90, 0.33, "SAT"), (3.75, 60, -0.30, 0.22, "Livery"), (4.05, 245, -0.65, 0.21, "GlossBlue"))
    for q, deg, dz, r, sl in planets:
        a = math.radians(deg)
        tip = Vector((q * math.cos(a), q * math.sin(a), -2.10))
        part.tube((0, 0, -2.10), tip, 0.012, "Metal", 8)
        back = -tip * 0.16
        part.tube((0, 0, -2.10), (back.x, back.y, -2.10), 0.012, "Metal", 8)
        car.put_ball(part, (back.x, back.y, -2.10), (0.045, 0.045, 0.045), "Accent", seg=12)
        part.tube(tip, tip + Vector((0, 0, dz)), 0.006, "Metal", 6)
        c = tip + Vector((0, 0, dz - r))
        car.put_ball(part, c, (r, r, r), "Accent" if sl == "SAT" else sl, seg=32)
        if sl == "SAT":
            m = Matrix.Translation(c) @ Matrix.Rotation(math.radians(24), 4, "X")
            part.transformed(m, lambda: [part.lathe(p, s_, 48) for s_ in ("Body",) for p in ([(r * 1.35, 0.008), (r * 2.0, 0.008)][::-1], [(r * 1.35, -0.008), (r * 2.0, -0.008)])])
        if sl == "Accent":
            for k in (-0.35, 0.0, 0.3):
                rr = r * math.sqrt(1 - k * k) * 1.006
                part.lathe([(c.z * 0 + rr, c.z + r * k - 0.025), (rr, c.z + r * k + 0.025)], "Oak", 32, offset=(c.x, c.y))
    return part.build(mirror_y=K.FBX_MIRROR_Y)


# --- Nível 3: o centro de visitantes ---------------------------------------------------------------------------------------------------

def flight_mesh(part, name, builder, m):
    """Uma peça de voo do Kestrel 9, gerada uma vez e copiada para dentro do modelo."""
    if name not in Y._CACHE:
        obj = builder()
        mesh = obj.data
        for o in list(obj.children) + [obj]:
            bpy.data.objects.remove(o)
        Y._CACHE[name] = mesh
    Y.merge(part, name, m)


def full_rocket(part):
    """O Kestrel 9 inteiro, deitado ao longo de Y e aberto em partes: o 1º estágio, o 2º com o motor de vácuo à mostra, e o
    Mirante-1 entre as metades da carenagem."""
    ax, az = P.ROCKET_AXIS
    L = P.rocket_length()
    ys = (P.MUSEUM["y0"] + P.MUSEUM["y1"]) / 2 - L / 2
    base = Matrix.Translation((ax, ys, FL + az)) @ Matrix.Rotation(math.radians(-90), 4, "X")       # +Z do foguete vai para +Y
    at_ = lambda z: base @ Matrix.Translation((0, 0, z))  # noqa: E731
    flight_mesh(part, "stage1", KB.build_stage1, at_(0))
    for x, y in K.stage1_engine_positions():
        flight_mesh(part, "engine", lambda: KB.build_engine(K.HARRIER1), at_(0) @ Matrix.Translation((x, y, K.S1_GIMBAL_Z)))
    z2 = K.STAGE1_LENGTH + P.GAPS[0]
    flight_mesh(part, "stage2", KB.build_stage2, at_(z2))
    flight_mesh(part, "vac", lambda: KB.build_engine(K.HARRIER1_VAC), at_(z2 + K.S2_GIMBAL_Z))
    z3 = z2 + K.STAGE2_LENGTH + P.GAPS[1]
    Y.satellite(part, at_(z3), "stowed")
    for half, s in (("a", 1), ("b", -1)):       # as metades, afastadas para cima e para baixo
        Y.fairing(part, at_(z3) @ Matrix.Translation((0, s * 2.0, 0)), half)
    # berços de aço com almofada
    for z, r in [(z, K.RADIUS) for z in (5.0, 15.0, 25.0, 33.0)] + [(z2 + 3.0, K.RADIUS), (z2 + 10.0, K.RADIUS)]:
        cradle(part, ax, ys + z, r, az)
    for z in (z3 + 2.0, z3 + 7.5):              # a carenagem e o satélite, em suportes próprios
        for s in (-1, 1):
            part.beam((ax + s * 2.9, ys + z, FL), (ax + s * 2.9, ys + z, FL + az + 2.4), 0.16, "Dark")
            part.beam((ax + s * 2.9, ys + z, FL + az), (ax + s * 1.2, ys + z, FL + az), 0.12, "Dark")
            part.beam((ax + s * 2.9, ys + z, FL + az + 2.4), (ax + s * 2.5, ys + z, FL + az + 2.4), 0.12, "Dark")
            part.beam((ax + s * 2.9, ys + z, FL + az - 2.4), (ax + s * 2.5, ys + z, FL + az - 2.4), 0.12, "Dark")


def cradle(part, x, y, r, az):
    c = Vector((x, y, FL + az))
    n = 18
    arc = [math.radians(200 + 140 * k / n) for k in range(n + 1)]
    for a, b in zip(arc, arc[1:]):
        for q0, q1, sl, w in ((r + 0.03, r + 0.10, "Livery", 0.34), (r + 0.10, r + 0.36, "Body", 0.26)):
            p = [(c.x + q * math.cos(t), c.z + q * math.sin(t)) for q, t in ((q0, a), (q1, a), (q1, b), (q0, b))]
            for s in (-1, 1):
                part.quad([(u, y + s * w / 2, v) for u, v in p], sl, normal=(0, s, 0))
            for (e, f), sg in (((p[1], p[2]), 1), ((p[0], p[3]), -1)):
                mid = (a + b) / 2
                part.quad([(e[0], y - w / 2, e[1]), (f[0], y - w / 2, f[1]), (f[0], y + w / 2, f[1]), (e[0], y + w / 2, e[1])], sl, normal=(sg * math.cos(mid), 0, sg * math.sin(mid)))
    for s in (-1, 1):
        a = math.radians(270 + s * 48)
        part.beam((c.x + (r + 0.3) * math.cos(a), y, c.z + (r + 0.3) * math.sin(a)), (x + s * 2.3, y, FL + 0.1), 0.24, "Body", height=0.34)
        span(part, x + s * 2.3 - 0.35, x + s * 2.3 + 0.35, y - 0.4, y + 0.4, FL, FL + 0.12, "Dark")
    part.beam((x - 2.3, y, FL + 0.5), (x + 2.3, y, FL + 0.5), 0.16, "Body")


def museum(part):
    """O salão do foguete: uma abóbada de 84 m, branca por trás e aberta numa malha de losangos para a frente."""
    rng = seeded("museu")
    q = P.MUSEUM
    cx, a, h, y0, y1 = q["x"], q["half"], q["h"], q["y0"], q["y1"]
    span(part, cx - a - 1.0, cx + a + 2.5, y0 - 1.0, y1 + 1.0, D, FL, "Concrete")
    span(part, cx - a + 0.3, cx + a - 0.3, y0 + 0.3, y1 - 0.3, FL, FL + 0.02, "Livery2")

    def pt(f, y, s=0.0):
        """Ponto da abóbada: f de 0 (chão da frente) a 1 (chão dos fundos)."""
        t = math.pi * f
        c, sn = math.cos(t), math.sin(t)
        return Vector((cx + (a + s) * math.copysign(abs(c) ** 0.8, c), y, FL + (h + s) * sn ** 0.8))
    open_to = 0.44
    ny, nf = 84, 40
    ys = [y0 + (y1 - y0) * k / ny for k in range(ny + 1)]
    fs = [open_to + (1 - open_to) * k / nf for k in range(nf + 1)]
    part.grid([[pt(f, y, 0.35) for y in ys] for f in fs[::-1]], "GlossWhite")
    part.grid([[pt(f, y, 0.0) for y in ys] for f in fs], "Body")
    for i in range(12):                         # placas solares no dorso, entre as costelas
        for j in range(5):
            fa, fb = 0.50 + j * 0.045, 0.50 + (j + 1) * 0.045 - 0.004
            for u in range(3):
                ya = y0 + (y1 - y0) * (i + 0.08 + u * 0.285) / 12
                yb = ya + (y1 - y0) * 0.27 / 12
                g = [pt(fa, ya, 0.47), pt(fa, yb, 0.47), pt(fb, yb, 0.47), pt(fb, ya, 0.47)]
                part.quad(g, "Solar", normal=(-0.2, 0, 1))
                part.quad([v - Vector((0, 0, 0.05)) for v in g], "Metal", normal=(0.2, 0, -1))
    for i in range(11):                         # e as venezianas do ar na base dos fundos
        yy = y0 + (y1 - y0) * (i + 1.0) / 12
        for j in range(7):
            p, r = pt(0.985 - j * 0.0065, yy - 2.0, 0.40), pt(0.985 - j * 0.0065, yy + 2.0, 0.40)
            part.beam(p, r, 0.10, "Dark", height=0.05)
    part.sweep([pt(open_to, y, 0.18) for y in ys], [0.30] * len(ys), "Livery", sides=12)
    for k in range(13):                         # costelas brancas por dentro e por fora
        y = y0 + (y1 - y0) * k / 12
        part.sweep([pt(f, y, 0.16) for f in (j / 48 for j in range(49))], [0.26 if k % 12 else 0.42] * 49, "GlossWhite" if k % 12 else "Livery", sides=10)
    for k in range(12):                         # rasgos de luz entre as costelas
        ya, yb = y0 + (y1 - y0) * (k + 0.35) / 12, y0 + (y1 - y0) * (k + 0.65) / 12
        g = [[pt(0.50 + 0.22 * j / 12, y, -0.04) for y in (ya, yb)] for j in range(13)]
        part.grid(g, "LightPanel")
    n, m = 42, 11                               # a malha de losangos da frente
    node = lambda i, j: pt(open_to * j / m, y0 + (y1 - y0) * (i + 0.5 * (j % 2)) / n, 0.16)  # noqa: E731
    door = lambda p: abs(p.y - (y0 + y1) / 2) < 4.2 and p.z < FL + 4.6  # noqa: E731
    for j in range(m):
        for i in range(n + 1):
            for di in ((0, -1) if j % 2 == 0 else (0, 1)):
                k = i + di
                if 0 <= k <= n and (k + 0.5 * ((j + 1) % 2)) <= n and (i + 0.5 * (j % 2)) <= n:
                    p, r = node(i, j), node(k, j + 1)
                    if not door(p) and not door(r):
                        part.tube(p, r, 0.065, "GlossWhite", 8)
    for j in (2, 5, 8):
        pts = [pt(open_to * j / m, y, 0.16) for y in ys]
        for p, r in zip(pts, pts[1:]):
            if not door(p) and not door(r):
                part.tube(p, r, 0.05, "GlossWhite", 6)
    # topos: vidro com montantes
    for y, s in ((y0, -1), (y1, 1)):
        for k in range(32):
            fa, fb = k / 64, (k + 1) / 64
            p, r = pt(fa, y), pt(fb, y)
            u, v = pt(1 - fa, y), pt(1 - fb, y)
            if r.z - p.z > 1e-3:
                for sg in (-1, 1):
                    part.quad([p, r, v, u], "Glass", normal=(0, sg, 0))
        for k in range(15):
            x = cx - a + 2 * a * (k + 0.5) / 15
            c = abs((x - cx) / a) ** (1 / 0.8)
            z = FL + h * math.sqrt(max(0.0, 1 - c * c)) ** 0.8
            part.box((x, y + s * 0.12, (FL + z) / 2), (0.12, 0.22, z - FL), "Metal")
        for z in (FL + 4.0, FL + 8.0, FL + 12.0):
            c = math.sqrt(max(0.0, 1 - ((z - FL) / h) ** 2.5)) ** 0.8
            part.box((cx, y + s * 0.12, z), (2 * a * c, 0.16, 0.12), "Metal")
    # o pórtico da entrada
    ym = (y0 + y1) / 2
    xf = cx + a
    for s in (-1, 1):
        span(part, xf - 2.8, xf + 1.4, ym + s * 4.3 - 0.3, ym + s * 4.3 + 0.3, FL, FL + 4.8, "Livery")
    span(part, xf - 2.8, xf + 1.4, ym - 4.6, ym + 4.6, FL + 4.8, FL + 6.1, "Livery")
    R.sign(part, "CENTRO DE VISITANTES", xf + 1.44, ym, FL + 5.45, 0.72, "GlossWhite", depth=0.06)
    span(part, xf - 2.0, xf + 1.0, ym - 3.6, ym + 3.6, FL + 4.74, FL + 4.79, "LightPanel")
    full_rocket(part)
    exhibits(part, rng)
    # o mezanino dos fundos, para ver o foguete de cima
    xm, zm = cx - a + 6.6, FL + 5.6
    span(part, cx - a + 1.6, xm, y0 + 3.0, y1 - 3.0, zm - 0.35, zm, "Body")
    span(part, xm, xm + 0.08, y0 + 3.0, y1 - 3.0, zm - 0.42, zm + 0.04, "Livery")
    span(part, cx - a + 2.0, xm - 0.1, y0 + 3.2, y1 - 3.2, zm, zm + 0.02, "Oak")
    rail(part, (xm - 0.1, y0 + 3.0, zm), (xm - 0.1, y1 - 3.0, zm), "Metal")
    for k in range(13):
        y = y0 + 4.0 + k * (y1 - y0 - 8.0) / 12
        part.tube((xm - 0.5, y, FL), (xm - 0.5, y, zm - 0.35), 0.14, "GlossWhite", 18)
        if k % 3 == 1:
            put(part, xm - 2.6, y, zm + 0.02, 0, lambda: R.bench(part, 2.0))
    n = 30                                      # e a escada que chega nele
    for k in range(n):
        z = FL + (zm - FL) * (k + 1) / n
        span(part, xm + 0.2, xm + 1.9, y1 - 4.0 - (n - k) * 0.30, y1 - 4.0 - (n - k - 1) * 0.30 + 0.03, z - 0.06, z, "Oak")
    for x in (xm + 0.2, xm + 1.9):
        p, r = Vector((x, y1 - 4.0 - n * 0.30, FL)), Vector((x, y1 - 4.0, zm))
        part.beam(p, r, 0.07, "Body", height=0.34)
        part.beam(p + Vector((0, 0, 1.05)), r + Vector((0, 0, 1.05)), 0.05, "Metal")
    span(part, xm, xm + 2.0, y1 - 4.0, y1 - 2.6, zm - 0.2, zm, "Body")


def exhibits(part, rng):
    """O que fica na frente do foguete: o motor no pedestal, o jipe-robô, a gota do tempo e os painéis."""
    q = P.MUSEUM
    xf = q["x"] + q["half"] - 5.6
    def plinth(x, y, r):
        solid_lathe(part, [(r, FL), (r, FL + 0.35), (r - 0.08, FL + 0.40), (0.0, FL + 0.40)], "GlossWhite", 56, (x, y))
        solid_lathe(part, [(r + 0.005, FL + 0.10), (r + 0.005, FL + 0.16)], "LightPanel", 56, (x, y))
    y = -122.0
    plinth(xf, y, 1.6)
    put(part, xf, y, FL + 0.40, 0, lambda: (X.engine_stand(part, wheels=False),))
    put(part, xf, y, FL + 0.40 + 1.75, 0, lambda: X.engine(part))
    plinth(xf, -88.0, 2.2)
    solid_lathe(part, [(2.0, FL + 0.40), (1.9, FL + 0.47), (0.0, FL + 0.50)], "Regolith", 48, (xf, -88.0))
    put(part, xf, -88.0, FL + 0.49, 25, lambda: X.rover(part, rng))
    plinth(xf, -136.0, 1.2)
    put(part, xf, -136.0, FL + 0.40, 0, lambda: rocket_model(part, 3.4))
    plinth(xf, -74.0, 1.5)
    put(part, xf, -74.0, FL + 1.6, 20, lambda: X.drone(part))
    part.tube((xf, -74.0, FL + 0.4), (xf, -74.0, FL + 1.65), 0.04, "Metal", 14)
    # a linha do tempo, em totens com tela
    for k in range(9):
        y = P.MUSEUM["y0"] + 8.0 + k * 8.5
        if abs(y - (P.MUSEUM["y0"] + P.MUSEUM["y1"]) / 2) < 4.5:
            continue
        x = P.ROCKET_AXIS[0] + 5.6
        R.rounded(part, x, y, 0.14, 0.75, 0.06, FL + 0.02, FL + 2.3, "GlossWhite", bevel=0.03)
        put(part, x + 0.145, y, FL + 0.95, 0, lambda: R.screen(part, R.flat(0.002), -0.62, 0.62, 0.0, 1.15, R.KINDS[k % 8], rng))
        span(part, x + 0.14, x + 0.15, y - 0.75, y + 0.75, FL + 0.30, FL + 0.42, "Livery")
    for k in range(4):
        put(part, xf + 1.6, P.MUSEUM["y0"] + 18.0 + k * 5.0 + (30.0 if k > 1 else 0.0), FL + 0.02, 180, lambda: R.bench(part, 2.0))
    # a barreira em volta do foguete
    x = P.ROCKET_AXIS[0] + 4.2
    ys = [P.MUSEUM["y0"] + 4.0 + k * 2.6 for k in range(30)]
    for y in ys:
        solid_lathe(part, [(0.16, FL + 0.02), (0.16, FL + 0.05), (0.025, FL + 0.08), (0.025, FL + 0.95), (0.04, FL + 1.0), (0.0, FL + 1.02)], "Metal", 18, (x, y))
    for a, b in zip(ys, ys[1:]):
        part.sweep([(x, a + (b - a) * t, FL + 0.90 - 0.18 * math.sin(math.pi * t)) for t in (j / 8 for j in range(9))], [0.018] * 9, "Livery", sides=8)


def planetarium(part):
    """O planetário: uma esfera branca com o anel de Saturno em volta, sobre um saguão redondo."""
    x, y, r, zc = P.PLANETARIUM
    c = Vector((x, y, D + zc))
    solid_lathe(part, [(r + 2.0, D), (r + 2.0, FL), (0.0, FL)], "Concrete", 96, (x, y))
    nu, nv = 48, 22
    for i in range(nv):                         # a esfera, em chapas
        a0, a1 = math.pi * i / nv, math.pi * (i + 1) / nv
        if c.z - r * math.cos(a1) < FL + 0.2:
            continue
        g = 0.0025
        for k in range(nu):
            b0, b1 = TAU * k / nu + g / max(math.sin((a0 + a1) / 2), 0.1), TAU * (k + 1) / nu - g / max(math.sin((a0 + a1) / 2), 0.1)
            p = lambda a, b: c + Vector((r * math.sin(a) * math.cos(b), r * math.sin(a) * math.sin(b), -r * math.cos(a)))  # noqa: E731
            rows = [[p(a0 + g + (a1 - a0 - 2 * g) * u / 2, b0 + (b1 - b0) * v / 2) for v in range(3)] for u in range(3)]
            part.grid(rows, "GlossWhite", colors=[[(((i * 5 + k * 3) % 7) / 7, 0.0)] * 3] * 3)
    rows = [[c + Vector(((r - 0.06) * math.sin(a) * math.cos(b), (r - 0.06) * math.sin(a) * math.sin(b), -(r - 0.06) * math.cos(a))) for b in (TAU * k / 64 for k in range(65))] for a in (math.pi * (0.12 + 0.879 * i / 24) for i in range(25))]
    part.grid(rows, "Dark")
    tilt = Matrix.Translation(c) @ Matrix.Rotation(math.radians(-16), 4, "Y") @ Matrix.Rotation(math.radians(8), 4, "X")

    def rings():
        for a, b, sl in ((12.9, 14.3, "Livery"), (14.45, 16.9, "Accent"), (17.05, 17.7, "Body"), (17.95, 19.2, "Livery")):
            solid_lathe(part, [(a, -0.10), (b, -0.10), (b, 0.10), (a, 0.10), (a, -0.10)], sl, 128)
        for k in range(16):                     # os raios que prendem o anel à esfera
            t = TAU * k / 16
            part.beam((10.8 * math.cos(t), 10.8 * math.sin(t), -0.18), (19.0 * math.cos(t), 19.0 * math.sin(t), -0.18), 0.12, "Metal", height=0.20)
        part.lathe([(12.75, 0.0), (12.88, 0.0)], "LightPanel", 128)
        part.sweep([(12.8 * math.cos(TAU * k / 128), 12.8 * math.sin(TAU * k / 128), 0) for k in range(129)], [0.07] * 129, "LightPanel", sides=6)
    part.transformed(tilt, rings)
    # o saguão embaixo, e as escoras
    solid_lathe(part, [(8.6, FL), (8.6, FL + 3.4)], "Glass", 72, (x, y))
    for k in range(36):
        a = TAU * k / 36
        part.box((x + 8.64 * math.cos(a), y + 8.64 * math.sin(a), FL + 1.7), (0.12, 0.08, 3.4), "Metal", rotation_z=a)
    for k in range(12):
        a = TAU * (k + 0.5) / 12
        part.beam((x + 11.6 * math.cos(a), y + 11.6 * math.sin(a), FL), (x + 9.6 * math.cos(a), y + 9.6 * math.sin(a), D + zc - 5.2), 0.30, "GlossWhite", height=0.42)
    span(part, x + 7.6, x + 12.6, y - 2.2, y + 2.2, FL + 3.0, FL + 3.35, "Livery")
    span(part, x + 8.6, x + 8.75, y - 1.6, y + 1.6, FL, FL + 2.8, "Dark")
    for s in (-1, 1):
        part.tube((x + 12.2, y + s * 1.9, D), (x + 12.2, y + s * 1.9, FL + 3.0), 0.09, "Metal", 16)
    span(part, x + 12.5, x + 12.64, y - 2.9, y + 2.9, FL + 2.96, FL + 4.0, "Livery")
    R.sign(part, "PLANETÁRIO", x + 12.67, y, FL + 3.48, 0.74, "GlossWhite", depth=0.06)


def grandstand(part):
    """A arquibancada: degraus em arco, de concreto e grama, diante do palco e do telão."""
    rng = seeded("arquibancada")
    x0, x1, y0, y1 = P.solid("Arquibancada")
    cx, cy = 34.0, (y0 + y1) / 2
    a0, a1 = math.radians(112), math.radians(248)
    n = 40
    for k in range(9):
        r0, r1 = 10.0 + k * 1.75, 10.0 + (k + 1) * 1.75
        z = D + 0.45 * (k + 1)
        arc = [a0 + (a1 - a0) * j / n for j in range(n + 1)]
        p = lambda r, a, z_: (cx + r * math.cos(a), cy + r * math.sin(a), z_)  # noqa: E731
        part.grid([[p(r0, a, z - 0.45) for a in arc], [p(r0, a, z) for a in arc]], "Concrete", smooth=False)
        part.grid([[p(r0, a, z) for a in arc], [p(r0 + 0.65, a, z) for a in arc]], "Wood" if k % 3 == 0 else "Concrete", smooth=False)
        part.grid([[p(r0 + 0.65, a, z) for a in arc], [p(r1, a, z) for a in arc]], "Leaf", smooth=False)
        R.lawn_arc(part, cx, cy, r0 + 0.70, r1 - 0.05, z + 0.004, a0 + 0.05 / r0, a1 - 0.05 / r0)
        for e in (a0, a1):
            part.quad([p(r0, e, D), p(r1, e, D), p(r1, e, z), p(r0, e, z)], "Concrete", normal=(math.cos(e + (1.57 if e == a1 else -1.57)), math.sin(e + (1.57 if e == a1 else -1.57)), 0))
    rr = 10.0 + 9 * 1.75
    part.grid([[(cx + rr * math.cos(a), cy + rr * math.sin(a), z_) for a in (a1 - (a1 - a0) * j / n for j in range(n + 1))] for z_ in (D, D + 4.05)], "Concrete")
    rail_pts = [(cx + (rr - 0.15) * math.cos(a), cy + (rr - 0.15) * math.sin(a), D + 4.05) for a in (a0 + (a1 - a0) * j / 24 for j in range(25))]
    for p, q in zip(rail_pts, rail_pts[1:]):
        for zz in (0.55, 1.05):
            part.tube((p[0], p[1], p[2] + zz), (q[0], q[1], q[2] + zz), 0.025, "Metal", 8)
        part.tube(p, (p[0], p[1], p[2] + 1.05), 0.025, "Metal", 8)
    for e in (a0 + 0.35, (a0 + a1) / 2, a1 - 0.35):     # as escadinhas
        for k in range(18):
            r = 10.0 + k * 0.875
            m = Matrix.Translation((cx, cy, 0)) @ Matrix.Rotation(e, 4, "Z")
            part.transformed(m, lambda: span(part, r - 0.02, min(r + 0.90, rr - 0.06), -0.75, 0.75, D, D + 0.225 * (k + 1) + 0.012, "Concrete"))
        for s in (-0.8, 0.8):
            m = Matrix.Translation((cx, cy, 0)) @ Matrix.Rotation(e, 4, "Z")
            p, q = m @ Vector((10.2, s, D + 1.25)), m @ Vector((rr - 0.3, s, D + 5.05))
            part.tube(p, q, 0.028, "Accent", 10)
            for j in range(8):
                g = p.lerp(q, j / 7)
                part.tube(g - Vector((0, 0, 1.0)), g, 0.022, "Accent", 8)
    solid_lathe(part, [(6.5, D), (6.5, D + 0.6), (0.0, D + 0.6)], "Oak", 72, (cx + 8.0, cy))        # o palco
    solid_lathe(part, [(6.52, D + 0.42), (6.52, D + 0.50)], "LightPanel", 72, (cx + 8.0, cy))
    # o telão, virado para o público (−X)
    xs, w, hh = 55.0, 9.0, 9.4
    for s in (-1, 1):
        part.box((xs + 0.5, cy + s * (w + 0.5), D + 6.2), (0.8, 0.5, 12.4), "Livery")
        part.beam((xs + 2.6, cy + s * (w + 0.5), D), (xs + 0.7, cy + s * (w + 0.5), D + 8.0), 0.22, "Metal")
        R.rounded(part, xs + 0.2, cy + s * (w + 1.7), 0.5, 0.6, 0.06, D + 2.0, D + 10.5, "Dark", bevel=0.04)       # caixas de som
    span(part, xs + 0.1, xs + 0.8, cy - w - 0.2, cy + w + 0.2, D + 1.6, D + 1.8 + hh + 0.2, "Dark")
    part.transformed(Matrix.Translation((xs + 0.09, cy, D + 1.8)) @ Matrix.Rotation(math.pi, 4, "Z"), lambda: R.screen(part, R.flat(), -w, w, 0.0, hh, "launch", rng, w=0.10))


def playground(part):
    """O parquinho: o foguete de escalar com o escorregador, a cúpula de cordas e os balanços, num piso de borracha."""
    rng = seeded("parquinho")
    x0, x1, y0, y1 = P.solid("Parquinho")
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    for x, y, r, sl in ((cx - 6, cy, 7.5, "Livery"), (cx + 7, cy + 1.5, 6.6, "Accent"), (cx + 1, cy - 5.0, 4.4, "Livery2"), (cx + 13, cy - 5.5, 3.2, "Livery")):
        solid_lathe(part, [(r, D), (r, D + 0.03 + r * 0.002), (0.0, D + 0.03 + r * 0.002)], sl, 72, (x, y))
    # o foguete
    x, y = cx - 7.5, cy
    solid_lathe(part, [(0.9, D + 1.1), (1.15, D + 1.4), (1.2, D + 4.4), (1.05, D + 5.4), (0.7, D + 6.5), (0.25, D + 7.4), (0.0, D + 7.6)], "GlossWhite", 48, (x, y))
    solid_lathe(part, [(0.0, D + 1.1), (0.9, D + 1.1)], "Dark", 48, (x, y))
    solid_lathe(part, [(1.06, D + 5.36), (0.71, D + 6.5), (0.26, D + 7.42), (0.0, D + 7.63)], "GlossRed", 48, (x, y))
    solid_lathe(part, [(1.205, D + 2.6), (1.205, D + 2.9)], "Livery", 48, (x, y))
    for k in range(4):
        a = TAU * k / 4 + math.pi / 4
        part.transformed(Matrix.Translation((x, y, D)) , lambda: part.prism([(1.05, 1.5), (1.05, 3.0), (1.6, 2.2), (2.2, 0.4), (2.2, 0.0), (1.85, 0.0), (1.6, 0.9)], a, 0.14, "GlossRed"))
    for a in (math.radians(90), math.radians(-90), math.radians(180)):
        part.transformed(Matrix.Translation((x, y, D + 3.9)) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((1.15, 0, 0)) @ Matrix.Rotation(math.radians(90), 4, "Y"),
                         lambda: (solid_lathe(part, [(0.28, 0.0), (0.38, 0.0), (0.38, 0.10), (0.28, 0.10)], "Accent", 28), solid_lathe(part, [(0.28, 0.05), (0.0, 0.07)], "Glass", 28)))
    slide = [(x + 1.0 + 4.6 * t, y + 0.9 * math.sin(math.pi * t), D + 3.1 - 2.75 * (1 - (1 - t) ** 1.6) * 1.0) for t in (k / 24 for k in range(25))]
    prof = [(-0.42, 0.30), (-0.36, 0.06), (-0.2, 0.0), (0.2, 0.0), (0.36, 0.06), (0.42, 0.30)]
    for d, sl in ((0.0, "Accent"), (-0.04, "Accent")):
        g = [[(px, py + u, pz + v + d) for u, v in prof] for px, py, pz in slide]
        part.grid(g if d == 0.0 else [r[::-1] for r in g], sl)
    for s in (0, -1):
        part.sweep([(px, py + prof[s][0], pz + prof[s][1]) for px, py, pz in slide], [0.04] * 25, "Livery", sides=8)
    for t in (10, 18):
        px, py, pz = slide[t]
        part.tube((px, py, D), (px, py, pz), 0.05, "Metal", 12)
    for k in range(9):                          # a escada de marinheiro
        part.tube((x - 1.55 + 0.02 * k, y - 0.25, D + 0.3 + k * 0.32), (x - 1.55 + 0.02 * k, y + 0.25, D + 0.3 + k * 0.32), 0.025, "Accent", 10, caps=True)
    for s in (-1, 1):
        part.tube((x - 1.58, y + s * 0.25, D), (x - 1.36, y + s * 0.25, D + 3.3), 0.03, "Livery", 10, caps=True)
    # a cúpula de escalar
    bx, by, br = cx + 7.0, cy + 1.5, 3.0
    lev = [[(bx + br * math.cos(e) * math.cos(TAU * (k + 0.5 * (i % 2)) / 10), by + br * math.cos(e) * math.sin(TAU * (k + 0.5 * (i % 2)) / 10), D + 0.05 + br * math.sin(e)) for k in range(10)] for i, e in enumerate((0.0, 0.42, 0.84, 1.22))]
    for i, row in enumerate(lev):
        for k in range(10):
            if i:
                part.tube(row[k], row[(k + 1) % 10], 0.028, "Livery", 8)
            car.put_ball(part, row[k], (0.06, 0.06, 0.06), "GlossWhite", seg=10)
            if i < 3:
                up = lev[i + 1]
                for j in ((k, k - 1) if i % 2 == 0 else (k, (k + 1) % 10)):
                    part.tube(row[k], up[j % 10], 0.028, "Accent" if i == 1 else "Livery", 8)
    # os balanços
    sx, sy = cx + 1.0, cy - 5.0
    for e in (-2.0, 2.0):
        for s in (-1, 1):
            part.tube((sx + e, sy + s * 1.1, D), (sx + e, sy, D + 2.6), 0.05, "Livery", 12)
    part.tube((sx - 2.1, sy, D + 2.6), (sx + 2.1, sy, D + 2.6), 0.05, "Livery", 14, caps=True)
    for e in (-0.95, 0.95):
        for s in (-1, 1):
            part.tube((sx + e + s * 0.22, sy, D + 2.58), (sx + e + s * 0.22, sy, D + 0.52), 0.008, "Metal", 6)
        R.rounded(part, sx + e, sy, 0.26, 0.10, 0.03, D + 0.48, D + 0.52, "Dark")
    for px, py, yaw in ((x0 + 1.2, cy - 6, 0), (x0 + 1.2, cy + 6, 0), (x1 - 1.2, cy, 180), (cx, y1 - 1.0, -90)):
        put(part, px, py, D, yaw, lambda: R.bench(part))
    for dx, dy in ((-15, -9), (-15, 9), (15.5, 9), (3, 9.6)):
        put(part, cx + dx, cy + dy, D, rng.uniform(0, 360), lambda: R.tree(part, rng, rng.uniform(5.0, 6.5), rng.uniform(2.0, 2.6)))


def park(part, name, trees):
    """Parque dos fundos: gramado aberto, um caminho sinuoso com bancos e postes, e árvores soltas."""
    rng = seeded(name)
    x0, x1, y0, y1 = P.solid(name)
    cx = (x0 + x1) / 2
    way = lambda y: cx + 11.0 * math.sin((y - y0) / (y1 - y0) * TAU)  # noqa: E731
    R.lawn(part, x0, x1, y0, y1, D, rng, density=5.0, hole=lambda x, y: abs(x - way(y)) < 1.7)
    placed = []
    while len(placed) < trees:
        x, y = rng.uniform(x0 + 3, x1 - 3), rng.uniform(y0 + 3, y1 - 3)
        if abs(x - way(y)) > 4.0 and all(math.hypot(x - a, y - b) > 7.5 for a, b in placed):
            placed.append((x, y))
            put(part, x, y, D, rng.uniform(0, 360), lambda: R.tree(part, rng, rng.uniform(6.5, 10.0), rng.uniform(2.6, 3.8), 3800))
    for k in range(6):
        y = y0 + (y1 - y0) * (k + 0.5) / 6
        put(part, way(y) + 2.4, y, D, 180, lambda: R.bench(part))
        put(part, way(y) - 2.4, y + 4.0, D, 0, lambda: R.lamp_post(part, 5.0))


def skybridge(part):
    """A passarela de vidro que liga a sede antiga à torre."""
    z = FL + P.HQ["ground"] + 2 * P.HQ["floor"]
    xa, xb = P.TOWER["x"] + 12.0, P.HQ["x0"] + 0.6
    span(part, xa, xb, -1.7, 1.7, z - 0.4, z, "GlossWhite")
    span(part, xa, xb, -1.7, 1.7, z + 3.1, z + 3.4, "GlossWhite")
    for s in (-1, 1):
        span(part, xa, xb, s * 1.66 - 0.03, s * 1.66 + 0.03, z, z + 3.1, "Glass")
        span(part, xa, xb, s * 1.72 - 0.03, s * 1.72 + 0.03, z - 0.36, z - 0.06, "Livery")
        n = 16
        for k in range(n):
            x = xa + (xb - xa) * k / n
            x2 = xa + (xb - xa) * (k + 1) / n
            part.beam((x, s * 1.74, z - 0.1 if k % 2 else z + 3.2), (x2, s * 1.74, z + 3.2 if k % 2 else z - 0.1), 0.12, "GlossWhite")
    xm = (xa + xb) / 2
    for s in (-1, 1):
        part.beam((xm, s * 3.2, D), (xm, s * 0.8, z - 0.4), 0.45, "GlossWhite", height=0.7)


# --- Montagem por nível ----------------------------------------------------------------------------------------------------------------

def build_level(level):
    part = artlib.Part(P.asset(level))
    B.slab(part, P.footprint(level), f"admin{level}")
    module(part, level)
    if level == 1:
        module_yard(part)
    else:
        headquarters(part, level)
        auditorium(part, level)
        fountain(part, level)
        coffee_garden(part)
        service(part)
        M.parking(part, P.solid("Vagas"), seeded("vagas-admin"), covered=level == 3)
        for k in range(3):
            put(part, 13.0, 12.0 + k * 3.4, D, 0, lambda: R.flag(part, 11.0, ("Livery", "Accent", "Livery2")[k], phase=k * 0.8))
        for x, y in ((12.0, -20.0), (12.0, 23.0), (47.5, -22.0), (47.5, 21.0), (8.0, 40.0)):
            put(part, x, y, D, 0, lambda: R.lamp_post(part, 5.5))
    if level == 3:
        tower(part)
        skybridge(part)
        museum(part)
        planetarium(part)
        grandstand(part)
        playground(part)
        M.parking(part, P.solid("VagasMuseu"), seeded("vagas-museu"), covered=False, vans=3)
        park(part, "ParqueSul", 26)
        for name in ("JardimMuseu", "Bosque", "BosqueNorte"):
            M.grove(part, P.solid(name))
        for k in range(8):
            put(part, 0.0, -146.0 + k * 11.5, D, 0, lambda: R.lamp_post(part, 5.5))
    check_views(part, level)
    m = K.FBX_MIRROR_Y
    obj = part.build(mirror_y=m)
    for bay in P.bays(level):
        artlib.socket(obj, f"{P.SOCKET_PREFIX}{bay.name}", (bay.x_engines, bay.y, bay.rocket.axis_z), m)
    for name, (loc, _) in P.logo_sockets(level).items():
        artlib.socket(obj, name, loc, m)
    return obj


def check_views(part, level):
    """Cada ponto de vista está livre e enxerga pelo menos 2 m de interior; e o móbile do saguão gira sem encostar em nada."""
    tree = BVHTree.FromBMesh(part.bm)
    for bay in P.bays(level):
        eye = Vector((bay.x_engines, bay.y, bay.rocket.axis_z))
        near = tree.find_nearest(eye)[3]
        deep = sorted(tree.ray_cast(eye, Vector((-1, dy, dz)).normalized())[3] or 99.0 for dy in (-0.3, -0.1, 0.1, 0.3) for dz in (-0.05, 0.15))
        print(f"N{level} vista {bay.name}: folga {near:.2f} m, profundidade {deep[len(deep) // 2]:.1f} m")
        if near < 0.3 or deep[len(deep) // 2] < 2.0:
            raise SystemExit(f"N{level}: a vista {bay.name} está encoberta")
    if level == 3:
        x, y, z = P.PLANETS
        for v in part.bm.verts:
            if math.hypot(v.co.x - x, v.co.y - y) < 4.5 and D + z - 4.0 < v.co.z < D + z - 1.9:
                raise SystemExit(f"N3: o móbile dos planetas bate em ({v.co.x:.1f}, {v.co.y:.1f}, {v.co.z:.1f})")
        print("N3 móbile: giro livre")


# --- Revisão ---------------------------------------------------------------------------------------------------------------------------

def review(objs, planets):
    flip = -1 if K.FBX_MIRROR_Y else 1
    planets.hide_render = True
    hung = bpy.data.objects.new("Posto_Planets", planets.data)
    hung.location = (P.PLANETS[0], flip * P.PLANETS[1], D + P.PLANETS[2])
    bpy.context.scene.collection.objects.link(hung)
    hung.hide_render = True
    shoot = B.review_scene(objs, sun_yaw=-35.0)
    shots = {
        1: [("N1", (19.0, 41.0, 9.0), (-3.0, 57.0, 1.6), 30), ("N1_escritorio", (-0.6, 55.0, 2.5), (-10.0, 57.4, 1.6), 18, 0.8), ("N1_deque", (8.0, 49.5, 2.6), (-4.0, 57.0, 2.0), 24, 0.2)],
        2: [("N2", (92.0, -66.0, 48.0), (-2.0, 4.0, 8.0), 30), ("N2_frente", (34.0, -30.0, 5.0), (-4.0, -1.0, 12.5), 22, 0.2), ("N2_saguao", (3.0, 3.2, 3.2), (-9.0, -1.6, 2.6), 18, 0.8), ("N2_sofa", (-4.6, 0.2, 1.7), (-2.4, 3.0, 0.6), 24, 0.9),
            ("N2_conselho", (9.5, -9.0, 26.0), (-3.0, 0.6, 24.2), 24, 0.6), ("N2_cafe", (6.5, 49.0, 3.2), (-5.0, 57.6, 1.8), 24, 0.3), ("N2_auditorio", (20.0, -58.0, 6.0), (-14.0, -40.0, 4.5), 26, 0.2),
            ("N2_fundos", (-84.0, 50.0, 36.0), (-12.0, 0.0, 9.0), 30)],
        3: [("N3", (190.0, -170.0, 120.0), (-26.0, -8.0, 16.0), 30), ("N3_torre", (6.0, 62.0, 34.0), (-68.0, 0.0, 54.0), 24, 0.2), ("N3_jardim_suspenso", (-22.0, 18.0, 41.0), (-60.0, 5.0, 35.0), 34, 0.2),
            ("N3_saguao", (-47.5, -5.5, 3.0), (-66.0, 1.5, 4.6), 18, 0.7), ("N3_museu", (34.0, -70.0, 9.0), (-26.0, -110.0, 6.0), 24, 0.2), ("N3_foguete", (-16.5, -141.0, 4.2), (-30.0, -112.0, 5.6), 18, 0.9),
            ("N3_mezanino", (-40.5, -72.0, 8.2), (-27.0, -108.0, 4.6), 18, 0.9), ("N3_planetario", (34.0, 66.0, 12.0), (-22.0, 98.0, 7.5), 26, 0.2), ("N3_arquibancada", (6.0, 74.0, 11.0), (44.0, 102.0, 3.0), 22, 0.2),
            ("N3_parquinho", (46.5, -52.0, 6.0), (24.0, -69.0, 2.0), 26, 0.2), ("N3_fundos", (-210.0, 130.0, 80.0), (-40.0, -10.0, 16.0), 30), ("N3_cima", (-24.0, -14.0, 470.0), (-24.0, -13.9, 0.0), 34)],
    }
    only = next((v.split("=")[1] for v in sys.argv if v.startswith("--shots=")), "")
    for o in objs:
        level = next(n for n in P.LEVELS if o.name == P.asset(n))
        o.hide_render = False
        hung.hide_render = level != 3
        for name, *view in shots[level]:
            if not only or name in only.split(","):
                shoot(OUT / f"review_admin_{name}.png", *view)
        o.hide_render = True


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    artlib.reset_scene()
    OUT.mkdir(parents=True, exist_ok=True)
    built = []
    planets = build_planets()
    for make in [lambda: planets] + [lambda n=n: build_level(n) for n in P.LEVELS]:
        obj = make()
        if obj is not planets:
            built.append(obj)
        lo = [min(v.co[i] for v in obj.data.vertices) for i in range(3)]
        hi = [max(v.co[i] for v in obj.data.vertices) for i in range(3)]
        print(f"{obj.name:28s} tri={artlib.triangle_count(obj):8d}  min={[round(c, 3) for c in lo]} max={[round(c, 3) for c in hi]}  slots={[m.name for m in obj.data.materials]}")
        if "--no-export" not in args:
            print("  ->", export(obj))
        for child in obj.children:
            child.name = f"{obj.name}:{child.name}"
    if "--review" in args:
        review(built, planets)


if __name__ == "__main__":
    main()
