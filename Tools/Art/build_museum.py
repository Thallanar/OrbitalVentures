"""Gera o museu de foguetes e satélites nos três níveis (SM_Museum_N1, _N2 e _N3) e exporta um FBX por nível em Intermediate/Art/.

    blender -b -P Tools/Art/build_museum.py               # só os FBX
    blender -b -P Tools/Art/build_museum.py -- --review   # FBX e Intermediate/Art/review_museum*.png

Os foguetes e os satélites expostos são as peças de verdade: o Kestrel 9 e o Mirante-1 vêm dos geradores deles, e o pequeno e o pesado são
os foguetes de projeto das plataformas (launchpad_n1.py e launchpad_n3.py). Medidas em museum_params.py; regras em
docs/Arte/ContratoDeModelagem.md, seção Museu de foguetes e satélites.
"""

import math
import sys
from pathlib import Path

from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artlib  # noqa: E402
import build_admin as AD  # noqa: E402
import build_depot as DP  # noqa: E402
import build_factory as FB  # noqa: E402
import build_hangar as B  # noqa: E402
import build_kestrel9 as KB  # noqa: E402
import build_mission as M  # noqa: E402
import kestrel9_params as K  # noqa: E402
import lab_props as X  # noqa: E402
import launchpad_n1 as PN1  # noqa: E402
import launchpad_n3 as PN3  # noqa: E402
import museum_params as P  # noqa: E402
import pad_props as G  # noqa: E402
import payload_props as Y  # noqa: E402
import props as R  # noqa: E402
from build_kestrel9 import export  # noqa: E402
from lab_props import solid_lathe  # noqa: E402

OUT = B.OUT
D, TAU = P.DECK_Z, 2 * math.pi
FL = P.FL
span, put, rail = G.span, G.put, G.rail
seeded = B.seeded


# --- Peças de exposição ----------------------------------------------------------------------------------------------------------

def plaque(part, x, y, yaw, rng, w=1.2):
    """Placa de informação inclinada sobre um pé, com a tela."""
    def make():
        part.tube((0, 0, FL - D), (0, 0, 0.75), 0.04, "Metal", 12)
        m = Matrix.Translation((0.02, 0, 0.95)) @ Matrix.Rotation(math.radians(-30), 4, "Y")
        part.transformed(m, lambda: (R.rounded(part, 0, 0, 0.03, w / 2, 0.04, -0.35, 0.35, "Dark", bevel=0.01),
                                     R.screen(part, R.flat(0.031), -w / 2 + 0.05, w / 2 - 0.05, -0.30, 0.30, rng.choice(R.KINDS), rng)))
    put(part, x, y, D, yaw, make)


def kestrel_upright(part, x, y, z0):
    """O Kestrel 9 inteiro em pé, com o plano dos bocais em z0, montado com as peças de voo."""
    base = Matrix.Translation((x, y, z0))
    AD.flight_mesh(part, "stage1", KB.build_stage1, base)
    for ex, ey in K.stage1_engine_positions():
        AD.flight_mesh(part, "engine", lambda: KB.build_engine(K.HARRIER1), base @ Matrix.Translation((ex, ey, K.S1_GIMBAL_Z)))
    z2 = K.STAGE1_LENGTH
    AD.flight_mesh(part, "stage2", KB.build_stage2, base @ Matrix.Translation((0, 0, z2)))
    AD.flight_mesh(part, "vac", lambda: KB.build_engine(K.HARRIER1_VAC), base @ Matrix.Translation((0, 0, z2 + K.S2_GIMBAL_Z)))
    z3 = z2 + K.STAGE2_LENGTH
    Y.satellite(part, base @ Matrix.Translation((0, 0, z3)), "stowed")
    for half in ("a", "b"):
        Y.fairing(part, base @ Matrix.Translation((0, 0, z3)), half)


def stage2_upright(part, x, y, z0):
    """O 2º estágio sozinho, em pé, com o motor de vácuo à mostra."""
    base = Matrix.Translation((x, y, z0))
    AD.flight_mesh(part, "stage2", KB.build_stage2, base)
    AD.flight_mesh(part, "vac", lambda: KB.build_engine(K.HARRIER1_VAC), base @ Matrix.Translation((0, 0, K.S2_GIMBAL_Z)))


def stand(part, x, y, z0, hole, cores, hull, rest, label, rng):
    """O pedestal de um foguete em pé: o bloco de concreto, a mesa de aço com o furo dos bocais, as garras sob o casco de cada núcleo, a
    faixa de luz e a placa. z0 é o plano dos bocais; `rest`, a altura do apoio acima dele."""
    R_ = hole + (2.2 if hole > 2.0 else 1.1)
    zt = z0 + rest
    solid_lathe(part, [(R_ + 0.8, FL), (R_ + 0.8, z0 - 0.15), (R_ + 0.5, z0 - 0.05), (0.0, z0 - 0.05)], "Concrete", 72, (x, y))
    part.lathe([(R_ + 0.805, FL + 0.25), (R_ + 0.805, FL + 0.35)], "LightPanel", 72, offset=(x, y))
    part.lathe([(hole, zt - 0.3), (R_, zt - 0.3), (R_, zt), (hole, zt), (hole, zt - 0.3)], "Metal", 72, offset=(x, y), smooth=False)
    for k in range(6):
        a = TAU * k / 6 + 0.26
        px, py = x + (R_ - 0.6) * math.cos(a), y + (R_ - 0.6) * math.sin(a)
        w = 0.5 if hole > 2.0 else 0.25
        part.box((px, py, (z0 + zt - 0.3) / 2), (w, w, zt - 0.3 - z0), "Body")
    for cy in cores:                    # duas garras por núcleo, de cada lado em X: ficam fora dos vizinhos
        for s in (-1, 1):
            xa, xb = x + s * (hull - 0.15), x + s * (hole + 0.3)
            span(part, min(xa, xb), max(xa, xb), y + cy - 0.18, y + cy + 0.18, zt - 0.3, zt, "Dark")
            span(part, x + s * (hull + 0.05) - 0.12, x + s * (hull + 0.05) + 0.12, y + cy - 0.16, y + cy + 0.16, zt, zt + 0.45, "Accent")
    if label:
        plaque(part, x + R_ + 1.6, y, 180, rng, 1.4)


def satellite_hung(part, x, y, z, yaw=0.0, wings="open", cables=3.0):
    """Um Mirante-1 pendurado por três cabos, com o corpo em z (a interface de carga)."""
    Y.satellite(part, Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(yaw), 4, "Z"), wings)
    for k in range(3):
        a = TAU * k / 3 + math.radians(yaw)
        p = Vector((x + 0.9 * math.cos(a), y + 0.9 * math.sin(a), z + 4.0))
        part.tube(p, p + Vector((0, 0, cables)), 0.006, "Dark", 4)


def engine_plinth(part, x, y, rng, full=True):
    """Um Harrier-1 no cavalete, sobre um pedestal redondo com a placa."""
    solid_lathe(part, [(1.1, FL), (1.1, FL + 0.4), (1.0, FL + 0.45), (0.0, FL + 0.45)], "GlossWhite", 48, (x, y))
    part.lathe([(1.105, FL + 0.12), (1.105, FL + 0.18)], "LightPanel", 48, offset=(x, y))
    put(part, x, y, FL + 0.45, 0, lambda: X.engine_stand(part, wheels=False))
    put(part, x, y, FL + 0.45 + 1.75, 0, lambda: X.engine(part, full=full))


def vitrine(part, x, y, w, d, h, rng):
    """Vitrine: base branca, os montantes finos nos cantos, a tampa com a luz e uma peça pequena dentro. Sem as faces de vidro: o vidro
    do projeto é opaco e esconderia a peça."""
    R.rounded(part, x, y, w / 2, d / 2, 0.05, FL, FL + 0.9, "GlossWhite", bevel=0.03)
    for sx in (-1, 1):
        for sy in (-1, 1):
            part.box((x + sx * (w / 2 - 0.03), y + sy * (d / 2 - 0.03), FL + 0.9 + h / 2), (0.03, 0.03, h), "Metal")
    R.rounded(part, x, y, w / 2, d / 2, 0.05, FL + 0.9 + h, FL + 1.0 + h, "GlossWhite", bevel=0.02)
    span(part, x - w / 2 + 0.1, x + w / 2 - 0.1, y - d / 2 + 0.1, y + d / 2 - 0.1, FL + 0.88 + h, FL + 0.9 + h, "LightPanel")
    kind = rng.random()
    if kind < 0.4:
        put(part, x, y, FL + 0.9, rng.uniform(0, 90), lambda: AD.rocket_model(part, min(h - 0.15, 1.2)))
    elif kind < 0.7:
        FB.ring(part, x, y, min(w, d) * 0.3, FL + 0.9, 0.35, pallet=False)
    else:
        put(part, x, y, FL + 0.9, rng.uniform(0, 90), lambda: X.engine_parts(part, min(w, 1.2)))


# --- Nível 1: a galeria e a praça --------------------------------------------------------------------------------------------------

def gallery(part, level, rng):
    """Dois contêineres de 40 pés com as pontas de vidro e janelas recortadas, unidos por uma cobertura; no nível 2 em diante, a loja e o café."""
    x0, x1, y0, y1 = P.solid("Galeria")
    L, W, Hc = 12.19, 2.44, 2.89
    xc = (x0 + x1) / 2
    yc = (y0 + y1) / 2
    ys = (yc - 3.6, yc + 3.6)
    for k, y in enumerate(ys):
        slot = ("Livery", "Livery2")[k]
        span(part, xc - L / 2, xc + L / 2, y - W / 2, y + W / 2, FL, FL + 0.25, "Dark")
        span(part, xc - L / 2, xc + L / 2, y - W / 2, y + W / 2, FL + 0.25 + Hc - 0.12, FL + 0.25 + Hc, slot)
        for s in (-1, 1):               # as laterais em chapa ondulada, com duas janelas recortadas do lado do pátio
            yy = y + s * (W / 2 - 0.04)
            cuts = [(-4.0, -1.5), (1.5, 4.0)] if (s > 0) == (k == 0) else []
            edges = [xc - L / 2] + [xc + c for cut in cuts for c in cut] + [xc + L / 2]
            for a, b in zip(edges[::2], edges[1::2]):
                span(part, a, b, yy - 0.04, yy + 0.04, FL + 0.25, FL + 0.25 + Hc - 0.12, slot)
                for j in range(int((b - a) / 0.287)):
                    part.box((a + 0.15 + j * 0.287, yy + s * 0.05, FL + 0.25 + (Hc - 0.12) / 2), (0.14, 0.05, Hc - 0.4), slot)
            for a, b in cuts:
                span(part, xc + a, xc + b, yy - 0.04, yy + 0.04, FL + 0.25, FL + 1.1, slot)
                span(part, xc + a, xc + b, yy - 0.04, yy + 0.04, FL + 2.6, FL + 0.25 + Hc - 0.12, slot)
                span(part, xc + a, xc + b, yy - 0.01, yy + 0.01, FL + 1.1, FL + 2.6, "Glass")
                span(part, xc + a - 0.06, xc + b + 0.06, yy + s * 0.07 - 0.04, yy + s * 0.07 + 0.04, FL + 1.05, FL + 2.65, "Metal")
        for e in (-1, 1):               # as pontas de vidro, com a moldura
            xe = xc + e * (L / 2 - 0.04)
            span(part, xe - 0.01, xe + 0.01, y - W / 2 + 0.12, y + W / 2 - 0.12, FL + 0.25, FL + 0.25 + Hc - 0.12, "Glass")
            for q in (-1, 1):
                part.box((xe, y + q * (W / 2 - 0.08), FL + 0.25 + Hc / 2), (0.16, 0.16, Hc), slot)
        span(part, xc - L / 2 + 0.3, xc + L / 2 - 0.3, y - 0.12, y + 0.12, FL + Hc - 0.02, FL + Hc + 0.02, "LightPanel")
        for j in range(4):              # o que tem dentro: vitrines, ou o balcão da loja e o café
            xx = xc - L / 2 + 1.8 + j * 2.9
            if level == 1 or k == 0:
                vitrine(part, xx, y + 0.5 * (1 if k == 0 else -1), 1.0, 0.7, 0.8, seeded(f"vitrine{k}{j}"))
            else:
                span(part, xx - 0.6, xx + 0.6, y + 0.4, y + 1.0, FL + 0.25, FL + 1.25, "Oak")
                R.mug(part, xx, y + 0.7, FL + 1.25)
    # a cobertura entre os dois, o deque e a entrada
    q = [(xc - L / 2 - 0.4, ys[0] + W / 2, FL + 3.4), (xc + L / 2 + 1.6, ys[0] + W / 2, FL + 3.4), (xc + L / 2 + 1.6, ys[1] - W / 2, FL + 3.4), (xc - L / 2 - 0.4, ys[1] - W / 2, FL + 3.4)]
    part.quad(q, "Livery", normal=(0, 0, 1))
    part.quad([(a, b, c - 0.05) for a, b, c in q], "Body", normal=(0, 0, -1))
    for k in range(26):
        part.box((xc - L / 2 + 0.2 + k * 0.49, yc, FL + 0.27), (0.44, 2 * 3.6 - W - 0.1, 0.04), "Oak", panel=0.2 * (k % 4))
    span(part, xc - L / 2, xc + L / 2 + 1.6, ys[0] + W / 2, ys[1] - W / 2, FL, FL + 0.25, "Concrete")
    for x in (xc - L / 2 + 0.3, xc + L / 2 + 1.4):
        for y in (ys[0] + W / 2 + 0.2, ys[1] - W / 2 - 0.2):
            part.tube((x, y, FL + 0.25), (x, y, FL + 3.35), 0.06, "Metal", 12)
    for k in range(6):
        part.box((xc + L / 2 + 0.4 + k * 0.32, yc, FL + 0.25 - k * 0.04), (0.32, 2.0, 0.04), "Concrete")
    put(part, xc + L / 2 + 2.6, ys[1] + W / 2 + 0.3, D, 0, lambda: ticket(part))
    R.sign(part, "MUSEU" if level == 1 else "LOJA E CAFÉ", xc + L / 2 + 1.61, yc, FL + 3.75, 0.5, "Livery", depth=0.08)
    span(part, xc + L / 2 + 1.55, xc + L / 2 + 1.6, yc - 2.4, yc + 2.4, FL + 3.45, FL + 4.05, "GlossWhite")


def ticket(part):
    """A bilheteria: uma guarita branca de cantos redondos, com o balcão e a janela."""
    R.rounded(part, 0, 0, 0.9, 0.9, 0.35, 0.0, 2.6, "GlossWhite", bevel=0.08, seg=8)
    span(part, 0.88, 0.92, -0.6, 0.6, 1.0, 2.0, "Glass")
    span(part, 0.9, 1.15, -0.7, 0.7, 0.98, 1.03, "Oak")
    R.rounded(part, 0, 0, 1.0, 1.0, 0.4, 2.6, 2.75, "Livery", bevel=0.04, seg=8)
    span(part, 0.92, 0.95, -0.5, 0.5, 2.2, 2.5, "Screen")


def plaza(part, level, rng):
    """A praça com o foguete pequeno em pé, os canteiros, os bancos e os postes."""
    x0, x1, y0, y1 = P.solid("Praca")
    span(part, x0, x1, y0, y1, D, FL, "Concrete")
    for i in range(int((x1 - x0) / 1.2)):       # o piso em placas, com as juntas
        x = x0 + i * 1.2
        span(part, x - 0.015, x + 0.015, y0, y1, FL, FL + 0.003, "Dark")
    _, x, y, z = P.SMALL_ROCKET
    stand(part, x, y, FL + z, 0.85, [0.0], 0.6, PN1.P.rest, True, rng)
    put(part, x, y, FL + z, 0, lambda: PN1.mock_rocket(part))
    for k in range(6):                  # anel de pilaretes com corrente em volta do foguete
        a = TAU * k / 6
        px, py = x + 5.6 * math.cos(a), y + 5.6 * math.sin(a)
        solid_lathe(part, [(0.08, FL), (0.08, FL + 0.85), (0.11, FL + 0.9), (0.0, FL + 0.95)], "Metal", 16, (px, py))
    ring = [(x + 5.6 * math.cos(TAU * k / 48), y + 5.6 * math.sin(TAU * k / 48), FL + 0.8 - 0.12 * abs(math.sin(TAU * k / 8))) for k in range(49)]
    part.sweep(ring, [0.02] * 49, "Livery", sides=6)
    for xx, yy in ((x0 + 2.0, y0 + 2.0), (x0 + 2.0, y1 - 2.0), (x1 - 2.0, y0 + 2.0), (x1 - 2.0, y1 - 2.0)):
        put(part, xx, yy, FL, 0, lambda: R.lamp_post(part, 4.5))
    for xx, yy, yaw in ((x1 - 3.0, y + 8.5, 90), (x1 - 3.0, y - 8.5, 90), (x0 + 3.0, y + 9.5, 90)):
        put(part, xx, yy, FL, yaw, lambda: R.bench(part, 2.0))
    for xx, yy in ((x1 - 2.6, y + 13.5), (x1 - 2.6, y - 13.5)):
        solid_lathe(part, [(1.1, FL), (1.1, FL + 0.6), (1.0, FL + 0.6), (1.0, FL + 0.5), (0.0, FL + 0.5)], "Concrete", 32, (xx, yy))
        put(part, xx, yy, FL + 0.5, 0, lambda: R.tree(part, rng, 5.0, 1.9, 2200))
    for k in range(3):
        put(part, x1 - 0.8, y0 + 1.5 + k * 1.3, D, 0, lambda: R.flag(part, 8.0, ("Livery", "Accent", "Livery2")[k], phase=0.9 * k))


def pergola(part, rng):
    """O pergolado do nível 1: o primeiro motor no pedestal e o Mirante-1 numa vitrine alta, sob vigas de madeira."""
    x0, x1, y0, y1 = P.solid("Pergolado")
    span(part, x0, x1, y0, y1, D, FL, "Concrete")
    for x in (x0 + 1.0, (x0 + x1) / 2, x1 - 1.0):
        for y in (y0 + 1.0, y1 - 1.0):
            span(part, x - 0.15, x + 0.15, y - 0.15, y + 0.15, FL, FL + 4.6, "Wood")
    for y in (y0 + 1.0, y1 - 1.0):
        span(part, x0 + 0.6, x1 - 0.6, y - 0.12, y + 0.12, FL + 4.6, FL + 4.95, "Wood")
    for k in range(int((y1 - y0 - 1.0) / 0.6)):
        yy = y0 + 0.8 + k * 0.6
        span(part, x0 + 0.4, x1 - 0.4, yy - 0.05, yy + 0.05, FL + 4.95, FL + 5.2, "Oak")
    engine_plinth(part, x0 + 5.0, y0 + 5.0, rng)
    # o Mirante-1 numa vitrine alta
    cx, cy = x1 - 5.5, y1 - 7.0
    R.rounded(part, cx, cy, 1.8, 1.8, 0.1, FL, FL + 0.6, "GlossWhite", bevel=0.04)
    for sx in (-1, 1):                  # a vitrine alta: só os montantes (o vidro do projeto é opaco)
        for sy in (-1, 1):
            part.box((cx + sx * 1.75, cy + sy * 1.75, FL + 2.5), (0.05, 0.05, 3.8), "Metal")
    R.rounded(part, cx, cy, 1.8, 1.8, 0.1, FL + 4.4, FL + 4.55, "GlossWhite", bevel=0.03)
    put(part, cx, cy, FL + 0.6, 0, lambda: Y.stand(part, 0.3))
    Y.satellite(part, Matrix.Translation((cx, cy, FL + 0.9)), "stowed")
    plaque(part, cx + 2.6, cy, 180, rng)
    plaque(part, x0 + 7.2, y0 + 5.0, 180, rng)
    put(part, x0 + 4.0, y1 - 2.0, FL, 0, lambda: R.bench(part, 2.0))


# --- Nível 2: o pavilhão -------------------------------------------------------------------------------------------------------------

def vault(pv, f, x, inset=0.0):
    """Ponto da abóbada do pavilhão: f de 0 (lado −Y, no chão) a 1 (lado +Y)."""
    a = math.pi * f
    c, s = math.cos(a), math.sin(a)
    return Vector((x, -(pv["half"] - inset) * math.copysign(abs(c) ** 0.85, c), FL + (pv["h"] - inset) * s ** 0.75))


def pavilion(part, level, rng):
    """A abóbada de 64 m: arcos de treliça, a pele (chapa com nervuras no nível 2, painéis brancos e teto solar no 3), a fachada de vidro na
    frente e a parede dos fundos."""
    pv = P.PAVILION
    x0, x1 = pv["x0"], pv["x1"]
    white = level == 3
    span(part, x0 - 1.0, x1 + 1.0, -pv["half"] - 1.0, pv["half"] + 1.0, D, FL, "Concrete")
    span(part, x0, x1, -pv["half"] + 0.3, pv["half"] - 0.3, FL, FL + 0.02, "GlossWhite" if white else "Oak")
    fs = [k / 64 for k in range(65)]
    nx = round((x1 - x0) / 4.0)
    xs = [x0 + (x1 - x0) * k / nx for k in range(nx + 1)]
    for i, (xa, xb) in enumerate(zip(xs, xs[1:])):
        rows = [[vault(pv, f, x, -0.25) for f in fs] for x in (xa, xb)]
        part.grid(rows, "GlossWhite" if white else "Body", [[(0.3 * (i % 3), 0.0)] * 65] * 2)
        part.grid([[vault(pv, f, x, 0.0) for f in fs] for x in (xb, xa)], "GlossWhite" if white else "Livery2")
        for j in range(0, 64, 2 if white else 1):        # nervuras da chapa (nível 2) ou juntas dos painéis (nível 3)
            p, q = vault(pv, fs[j], xa, -0.27), vault(pv, fs[j], xb, -0.27)
            part.beam(p, q, 0.05, "Dark" if white else "Metal", height=0.04, up=tuple((p - Vector((p.x, 0, FL))).normalized()))
        if white and i % 2 == 0:        # teto solar na metade +Y
            for j in range(36, 54):
                g = [vault(pv, fs[j] + 0.002, xa + 0.2, -0.36), vault(pv, fs[j + 1] - 0.002, xa + 0.2, -0.36),
                     vault(pv, fs[j + 1] - 0.002, xb - 0.2, -0.36), vault(pv, fs[j] + 0.002, xb - 0.2, -0.36)]
                part.quad(g, "Solar", normal=tuple((g[0] - Vector((g[0].x, 0, FL))).normalized()))
        if not white and i % 3 == 1:    # claraboias
            g = [vault(pv, 0.46, xa + 0.6, -0.30), vault(pv, 0.54, xa + 0.6, -0.30), vault(pv, 0.54, xb - 0.6, -0.30), vault(pv, 0.46, xb - 0.6, -0.30)]
            part.quad(g, "Glass", normal=(0, 0, 1))
    for k, x in enumerate(xs):          # os arcos de treliça por dentro
        outer = [vault(pv, f, x, 0.1) for f in fs[::2]]
        inner = [vault(pv, f, x, 1.2) for f in fs[::2]]
        for line in (outer, inner):
            part.sweep(line, [0.10] * len(line), "GlossWhite" if white else "Accent", sides=8)
        for j in range(len(outer) - 1):
            a, b = (outer[j], inner[j + 1]) if j % 2 else (inner[j], outer[j + 1])
            part.tube(a, b, 0.05, "GlossWhite" if white else "Accent", 8)
        if white:
            pts = [vault(pv, f, x, 1.4) for f in fs[4:-4]]
            part.sweep(pts, [0.05] * len(pts), "LightPanel", sides=6)
    if not white:                       # luminárias penduradas no nível 2
        for x in xs[1:-1]:
            for f in (0.35, 0.5, 0.65):
                p = vault(pv, f, x, 1.3)
                part.tube(p, p - Vector((0, 0, 2.0)), 0.012, "Dark", 6)
                solid_lathe(part, [(0.08, p.z - 2.0), (0.40, p.z - 2.3), (0.40, p.z - 2.36), (0.0, p.z - 2.36)], "Metal", 24, (p.x, p.y))
                part.lathe([(0.0, p.z - 2.34), (0.38, p.z - 2.34)], "LightPanel", 24, offset=(p.x, p.y))
    # frente de vidro e fundos
    for x, front in ((x1, True), (x0, False)):
        for k in range(32):
            fa, fb = k / 64, (k + 1) / 64
            p, q, u, v = vault(pv, fa, x), vault(pv, fb, x), vault(pv, 1 - fa, x), vault(pv, 1 - fb, x)
            if q.z - p.z < 1e-3:
                continue
            for sg in (-1, 1):
                part.quad([p, q, v, u], "Glass" if front else ("GlossWhite" if white else "Body"), normal=(sg, 0, 0))
        if front:
            for k in range(17):
                y = -pv["half"] + 2 * pv["half"] * (k + 0.5) / 17
                u = min(abs(y) / pv["half"], 1.0)
                z = FL + pv["h"] * max(0.0, 1 - u ** (1 / 0.85)) ** 0.75
                part.box((x + 0.1, y, (FL + z) / 2), (0.18, 0.12, z - FL), "Metal" if not white else "GlossWhite")
            for z in (FL + 4.5, FL + 9.0, FL + 13.5):
                u = (1 - ((z - FL) / pv["h"]) ** (1 / 0.75)) ** 0.85
                part.box((x + 0.1, 0, z), (0.14, 2 * pv["half"] * u, 0.12), "Metal" if not white else "GlossWhite")
    # a entrada: marquise e o letreiro
    xe = x1
    span(part, xe, xe + 6.0, -7.0, 7.0, FL + 4.6, FL + 5.0, "Livery")
    span(part, xe + 0.2, xe + 5.8, -6.8, 6.8, FL + 4.56, FL + 4.6, "LightPanel")
    for s in (-1, 1):
        part.tube((xe + 5.4, s * 6.4, FL), (xe + 5.4, s * 6.4, FL + 4.6), 0.14, "GlossWhite" if white else "Metal", 16)
    span(part, xe + 0.3, xe + 0.5, -14.0, 14.0, FL + 15.6, FL + 17.4, "Livery2" if not white else "GlossWhite")
    R.sign(part, "MUSEU DE FOGUETES E SATÉLITES", xe + 0.52, 0.0, FL + 16.5, 1.0, "Livery", depth=0.08)


def pavilion_inside(part, rng):
    """O 2º estágio em pé no meio, a carenagem aberta com o satélite, a fila de motores, os satélites pendurados e a linha do tempo."""
    _, x, y, z = P.STAGE2
    noz = K.S2_GIMBAL_Z - K.HARRIER1_VAC.exit_z     # o bocal de vácuo desce 5,5 m abaixo do estágio: a mesa fica alta, e ele, à mostra
    stand(part, x, y, FL + z, K.HARRIER1_VAC.exit_radius + 0.4, [0.0], K.RADIUS, noz, True, rng)
    stage2_upright(part, x, y, FL + z + noz)
    # a carenagem aberta, com o Mirante-1 no carrinho
    put(part, -36.0, 15.0, FL, 0, lambda: Y.fairing_stand(part, "a"))
    put(part, -36.0, 7.0, FL, 0, lambda: Y.fairing_stand(part, "b"))
    put(part, -36.0, 11.0, FL, 0, lambda: Y.stand(part, 0.7))
    Y.satellite(part, Matrix.Translation((-36.0, 11.0, FL + 0.7)), "stowed")
    # a fila de motores
    for k in range(5):
        engine_plinth(part, -76.0 + k * 5.2, -20.0, rng, full=k != 2)
        plaque(part, -76.0 + k * 5.2, -17.3, 90, rng, 0.9)
    # satélites pendurados, de asas abertas
    for k, (sx, sy, sz, yaw) in enumerate(((-66.0, 12.0, 13.0, 20), (-44.0, -10.0, 14.5, -35), (-30.0, -2.0, 12.0, 80))):
        satellite_hung(part, sx, sy, FL + sz, yaw, cables=P.PAVILION["h"] - sz - 5.4)     # até a treliça, por dentro da abóbada
    # a linha do tempo
    for k in range(10):
        xx = -80.0 + k * 6.0
        R.rounded(part, xx, 24.0, 0.75, 0.14, 0.06, FL + 0.02, FL + 2.3, "GlossWhite", bevel=0.03)
        put(part, xx, 23.855, FL + 0.95, -90, lambda: R.screen(part, R.flat(0.002), -0.62, 0.62, 0.0, 1.15, R.KINDS[k % len(R.KINDS)], rng))
    for k in range(4):
        put(part, -70.0 + k * 12.0, 6.0, FL, 0, lambda: R.bench(part, 2.0))
    for k in range(5):
        vitrine(part, -76.0 + k * 5.2, -26.0, 1.4, 0.9, 0.9, seeded(f"vitrine-pav{k}"))


def rocket_garden(part, level, rng):
    """O jardim de foguetes na frente do pavilhão: gramado, caminhos e réplicas menores em pé."""
    x0, x1, y0, y1 = P.solid("Jardim")
    R.lawn(part, x0, x1, y0, y1, D, rng, density=6.0, hole=lambda x, y: abs(y) < 3.0 or abs(x - (x0 + x1) / 2) < 1.5)
    span(part, x0, x1, -3.0, 3.0, D, FL, "Concrete")
    span(part, (x0 + x1) / 2 - 1.5, (x0 + x1) / 2 + 1.5, y0, y1, D, FL, "Concrete")
    for k, (rx, ry) in enumerate(((x0 + 6.0, y0 + 8.0), (x1 - 7.0, y0 + 9.0), (x0 + 7.0, y1 - 8.0), (x1 - 6.0, y1 - 9.0))):
        solid_lathe(part, [(2.0, D), (2.0, FL + 0.4), (0.0, FL + 0.4)], "Concrete", 40, (rx, ry))
        put(part, rx, ry, FL + 0.4, 25 * k, lambda h=6.0 + 1.5 * k: X.sounding_rocket(part, h, 0.12 + 0.02 * k))
        plaque(part, rx + 2.6, ry, 180, rng, 0.9)
    for xx in (x0 + 2.0, x1 - 2.0):
        for yy in (-4.5, 4.5):
            put(part, xx, yy, FL, 0, lambda: R.lamp_post(part, 4.5))


# --- Nível 3: o anel ---------------------------------------------------------------------------------------------------------------------

def ring(part, rng):
    """O anel de vidro, elevado sobre pilares: o piso e a cobertura em coroa, o vidro por fora e por dentro com as lâminas brancas, a faixa de luz,
    o teto solar e os satélites pendurados lá dentro."""
    g = P.RING
    cx, cy, ri, ro = g["x"], g["y"], g["r_in"], g["r_out"]
    zf, zt = FL + g["floor"], FL + g["top"]
    n = 144
    off = (cx, cy)
    solid_lathe(part, [(ri, zf - 0.8), (ro, zf - 0.8), (ro + 0.4, zf - 0.2), (ro + 0.4, zf), (ri - 0.4, zf), (ri - 0.4, zf - 0.2), (ri, zf - 0.8)], "GlossWhite", n, off)
    part.lathe([(ri + 0.3, zf + 0.01), (ro - 0.3, zf + 0.01)][::-1], "Oak", n, offset=off)
    solid_lathe(part, [(ri - 0.8, zt), (ro + 0.8, zt), (ro + 0.8, zt + 0.9), (ri - 0.8, zt + 0.9), (ri - 0.8, zt)], "GlossWhite", n, off)
    part.lathe([(ro + 0.81, zt + 0.2), (ro + 0.81, zt + 0.7)], "Livery", n, offset=off)
    part.lathe([(ri - 0.81, zt + 0.7), (ri - 0.81, zt + 0.2)], "Livery", n, offset=off)
    part.lathe([(ro - 0.6, zt - 0.02), (ri + 0.6, zt - 0.02)], "GlossWhite", n, offset=off)
    for r, way in ((ro, 1), (ri, -1)):  # o vidro, dos dois lados, e as lâminas
        for dr, sl in ((0.0, "Glass"), (-0.06 * way, "Glass")):
            prof = [(r + dr, zf), (r + dr, zt)] if (way > 0) == (dr == 0.0) else [(r + dr, zt), (r + dr, zf)]
            part.lathe(prof, sl, n, offset=off, smooth=False)
        m = 96 if way > 0 else 72
        for k in range(m):
            a = TAU * k / m
            part.box((cx + (r + way * 0.25) * math.cos(a), cy + (r + way * 0.25) * math.sin(a), (zf + zt) / 2), (0.5, 0.12, zt - zf), "GlossWhite", rotation_z=a)
    part.lathe([(ro - 1.0, zt - 0.05), (ro - 1.4, zt - 0.05)], "LightPanel", n, offset=off)
    part.lathe([(ri + 1.4, zt - 0.05), (ri + 1.0, zt - 0.05)], "LightPanel", n, offset=off)
    for k in range(48):                 # o teto solar em coroa
        a0, a1 = TAU * (k + 0.06) / 48, TAU * (k + 0.94) / 48
        for r0, r1 in ((ri + 1.0, ri + 7.5), (ri + 8.0, ro - 1.0)):
            q = [(cx + r0 * math.cos(a0), cy + r0 * math.sin(a0), zt + 0.95), (cx + r1 * math.cos(a0), cy + r1 * math.sin(a0), zt + 0.95),
                 (cx + r1 * math.cos(a1), cy + r1 * math.sin(a1), zt + 0.95), (cx + r0 * math.cos(a1), cy + r0 * math.sin(a1), zt + 0.95)]
            part.quad(q, "Solar", normal=(0, 0, 1))
    for k in range(24):                 # os pilares, em V
        a = TAU * k / 24
        for dr in (-1.5, 1.5):
            r = (ri + ro) / 2 + dr * 3.0
            p = Vector((cx + r * math.cos(a), cy + r * math.sin(a), zf - 0.8))
            base = Vector((cx + (ri + ro) / 2 * math.cos(a), cy + (ri + ro) / 2 * math.sin(a), FL))
            part.beam(base, p, 0.7, "GlossWhite")
        solid_lathe(part, [(1.0, FL), (1.0, FL + 0.3), (0.0, FL + 0.3)], "Concrete", 24, (cx + (ri + ro) / 2 * math.cos(a), cy + (ri + ro) / 2 * math.sin(a)))
    for k in range(12):                 # lá dentro: os satélites, os painéis e os bancos
        a = TAU * (k + 0.5) / 12
        r = (ri + ro) / 2
        sx, sy = cx + r * math.cos(a), cy + r * math.sin(a)
        satellite_hung(part, sx, sy, zf + 2.2, math.degrees(a) + 90, "open" if k % 2 else "one", cables=zt - zf - 6.4)
        put(part, cx + (ro - 2.0) * math.cos(a + 0.12), cy + (ro - 2.0) * math.sin(a + 0.12), zf, math.degrees(a) + 90, lambda: R.bench(part, 2.0))
    # a rampa que sobe do pátio da frente ao anel, e o saguão de vidro no pé dela
    x0r = cx + ro
    yr = -6.2                           # ao lado do corredor de vidro, que entra no anel pelo eixo
    n_ = 24
    for k in range(n_):
        t0, t1 = k / n_, (k + 1) / n_
        xa, xb = x0r + 18.0 * (1 - t0), x0r + 18.0 * (1 - t1)
        za, zb = FL + (zf - FL) * t0, FL + (zf - FL) * t1
        for s in (-1, 1):
            part.quad([(xa, yr - 1.8, za), (xb, yr - 1.8, zb), (xb, yr + 1.8, zb), (xa, yr + 1.8, za)], "Oak", normal=(0, 0, 1))
        part.quad([(xa, yr - 1.8, za - 0.4), (xa, yr + 1.8, za - 0.4), (xb, yr + 1.8, zb - 0.4), (xb, yr - 1.8, zb - 0.4)], "GlossWhite", normal=(0, 0, -1))
    for s in (-1, 1):
        part.beam((x0r + 18.0, yr + s * 1.85, FL + 1.05), (x0r, yr + s * 1.85, zf + 1.05), 0.05, "Metal")
        for k in range(10):
            t = k / 9
            part.box((x0r + 18.0 * (1 - t), yr + s * 1.85, FL + (zf - FL) * t + 0.52), (0.05, 0.05, 1.05), "Metal")
    for k in (0.3, 0.65):
        x = x0r + 18.0 * (1 - k)
        part.box((x, yr, (FL + FL + (zf - FL) * k) / 2), (0.6, 0.6, (zf - FL) * k - 0.4), "GlossWhite")


def courtyard(part, rng):
    """O pátio dentro do anel: o piso claro, o gramado em volta, o Kestrel 9 e o pesado em pé, os bancos e as árvores."""
    g = P.RING
    cx, cy, ri = g["x"], g["y"], g["r_in"]
    solid_lathe(part, [(ri - 1.0, D), (ri - 1.0, FL), (0.0, FL)], "Concrete", 96, (cx, cy))
    for k in range(6):                  # anéis de piso, como as órbitas
        r = 8.0 + k * 4.4
        part.lathe([(r - 0.06, FL + 0.003), (r + 0.06, FL + 0.003)][::-1], "Livery" if k % 2 else "GlossWhite", 96, offset=(cx, cy))
    _, x, y, z = P.KESTREL
    stand(part, x, y, FL + z, 2.25, [0.0], K.RADIUS, K.S1_HEATSHIELD_Z, True, rng)
    kestrel_upright(part, x, y, FL + z)
    _, x, y, z = P.HEAVY_ROCKET
    stand(part, x, y, FL + z, 8.8, P.HEAVY.core_offsets(), P.HEAVY.radius, PN3.P.rest, True, rng)
    put(part, x, y, FL + z, 0, lambda: PN3.mock_rocket(part))
    for k in range(8):
        a = TAU * k / 8 + 0.2
        r = ri - 5.0
        put(part, cx + r * math.cos(a), cy + r * math.sin(a), FL, math.degrees(a) + 90, lambda: R.bench(part, 2.4))
        solid_lathe(part, [(1.3, FL), (1.3, FL + 0.55), (1.2, FL + 0.55), (1.2, FL + 0.45), (0.0, FL + 0.45)], "GlossWhite", 32, (cx + (r + 2.6) * math.cos(a + 0.18), cy + (r + 2.6) * math.sin(a + 0.18)))
        put(part, cx + (r + 2.6) * math.cos(a + 0.18), cy + (r + 2.6) * math.sin(a + 0.18), FL + 0.45, 0, lambda: R.tree(part, rng, 6.0, 2.2, 2600))


def link(part):
    """O corredor de vidro entre o pavilhão e o anel."""
    x0, x1, y0, y1 = P.solid("Ligacao")
    span(part, x0, x1, y0, y1, D, FL, "Concrete")
    span(part, x0, x1, y0 + 0.2, y1 - 0.2, FL, FL + 0.02, "GlossWhite")
    for y, s in ((y0 + 0.2, -1), (y1 - 0.2, 1)):
        part.quad([(x0, y, FL), (x1, y, FL), (x1, y, FL + 4.2), (x0, y, FL + 4.2)], "Glass", normal=(0, s, 0))
        for k in range(int((x1 - x0) / 2.0) + 1):
            part.box((x0 + k * 2.0, y, FL + 2.1), (0.1, 0.12, 4.2), "GlossWhite")
    span(part, x0, x1, y0, y1, FL + 4.2, FL + 4.6, "GlossWhite")
    span(part, x0 + 0.5, x1 - 0.5, -0.1, 0.1, FL + 4.16, FL + 4.2, "LightPanel")


# --- Montagem por nível ------------------------------------------------------------------------------------------------------------------

def build_level(level):
    part = artlib.Part(P.asset(level))
    rng = seeded(f"museu{level}")
    B.slab(part, P.footprint(level), f"museu{level}")
    gallery(part, level, rng)
    plaza(part, level, rng)
    if level == 1:
        pergola(part, rng)
    else:
        pavilion(part, level, rng)
        pavilion_inside(part, rng)
        rocket_garden(part, level, rng)
        M.parking(part, P.solid("Vagas"), seeded("vagas-museu"), covered=level == 3, vans=2)
    if level == 3:
        ring(part, rng)
        courtyard(part, rng)
        link(part)
    check_views(part, level)
    m = K.FBX_MIRROR_Y
    obj = part.build(mirror_y=m)
    for bay in P.bays(level):
        artlib.socket(obj, f"{P.SOCKET_PREFIX}{bay.name}", (bay.x_engines, bay.y, bay.rocket.axis_z), m)
    for name, (loc, _) in P.logo_sockets(level).items():
        artlib.socket(obj, name, loc, m)
    return obj


def check_views(part, level):
    """Cada ponto de vista está livre e enxerga pelo menos 2 m para dentro."""
    tree = BVHTree.FromBMesh(part.bm)
    for bay in P.bays(level):
        eye = Vector((bay.x_engines, bay.y, bay.rocket.axis_z))
        near = tree.find_nearest(eye)[3]
        deep = sorted(tree.ray_cast(eye, Vector((-1, dy, dz)).normalized())[3] or 99.0 for dy in (-0.3, -0.1, 0.1, 0.3) for dz in (-0.05, 0.15))
        print(f"N{level} vista {bay.name}: folga {near:.2f} m, profundidade {deep[len(deep) // 2]:.1f} m")
        if near < 0.3 or deep[len(deep) // 2] < 2.0:
            raise SystemExit(f"N{level}: a vista {bay.name} está encoberta")
    zs = [v.co.z for v in part.bm.verts]
    print(f"N{level}: ponto mais alto {max(zs):.2f} m (esperado {P.top_z(level):.2f})")
    if abs(max(zs) - P.top_z(level)) > 0.02:
        raise SystemExit(f"N{level}: o ponto mais alto não é o nariz do foguete")


# --- Revisão -----------------------------------------------------------------------------------------------------------------------------

SHOTS = {
    1: [("N1", (40.0, 30.0, 16.0), (-8.0, 58.0, 6.0), 26), ("N1_galeria", (-6.0, 46.5, 2.6), (-22.0, 47.5, 1.8), 22, 0.5), ("N1_foguete", (12.0, 48.0, 2.0), (3.0, 59.0, 9.0), 22, 0.2),
        ("N1_pergolado", (-8.0, 64.0, 3.0), (-22.0, 68.0, 2.2), 24, 0.6), ("N1_cima", (-7.0, 58.0, 90.0), (-7.0, 58.1, 0.0), 34)],
    2: [("N2", (80.0, -70.0, 40.0), (-38.0, 10.0, 8.0), 26), ("N2_frente", (30.0, -10.0, 4.0), (-20.0, 0.0, 10.0), 22, 0.2), ("N2_dentro", (-24.0, -22.0, 4.0), (-60.0, 6.0, 8.0), 18, 1.8),
        ("N2_estagio", (-36.0, -9.0, 2.4), (-52.0, 0.0, 9.0), 22, 1.8), ("N2_motores", (-58.0, -12.0, 3.0), (-74.0, -21.0, 1.6), 22, 1.8), ("N2_jardim", (36.0, 30.0, 6.0), (6.0, -4.0, 3.0), 24, 0.2)],
    3: [("N3", (120.0, -160.0, 110.0), (-110.0, 0.0, 20.0), 24), ("N3_anel", (-60.0, -90.0, 18.0), (-150.0, -20.0, 22.0), 24, 0.2), ("N3_patio", (-128.0, 18.0, 3.0), (-160.0, 0.0, 30.0), 18, 0.3),
        ("N3_dentro", (-112.0, -14.0, 10.2), (-130.0, -36.0, 12.0), 18, 1.8), ("N3_rampa", (-86.0, -30.0, 5.0), (-104.0, -2.0, 5.0), 24, 0.2), ("N3_cima", (-100.0, 10.0, 420.0), (-100.0, 10.1, 0.0), 32)],
}


def review(objs):
    shoot = B.review_scene(objs, sun_yaw=-35.0)
    only = next((v.split("=")[1].split(",") for v in sys.argv if v.startswith("--shots=")), [])
    for o in objs:
        level = next(n for n in P.LEVELS if o.name == P.asset(n))
        o.hide_render = False
        for name, *view in SHOTS[level]:
            if not only or name in only:
                shoot(OUT / f"review_museum_{name}.png", *view)
        o.hide_render = True


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    artlib.reset_scene()
    OUT.mkdir(parents=True, exist_ok=True)
    pick = next((a.split("=")[1].split(",") for a in args if a.startswith("--nivel=")), None)
    built = []
    for level in P.LEVELS:
        if pick and str(level) not in pick:
            continue
        obj = build_level(level)
        built.append(obj)
        lo = [min(v.co[i] for v in obj.data.vertices) for i in range(3)]
        hi = [max(v.co[i] for v in obj.data.vertices) for i in range(3)]
        print(f"{obj.name:14s} tri={artlib.triangle_count(obj):8d}  min={[round(c, 3) for c in lo]} max={[round(c, 3) for c in hi]}  slots={[m.name for m in obj.data.materials]}")
        if "--no-export" not in args:
            print("  ->", export(obj))
        for child in obj.children:
            child.name = f"{obj.name}:{child.name}"
    if "--review" in args:
        review(built)


if __name__ == "__main__":
    main()
