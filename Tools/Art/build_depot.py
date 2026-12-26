"""Gera o depósito de propelente nos três níveis (SM_PropellantDepot_N1, _N2 e _N3) e exporta um FBX por nível
em Intermediate/Art/.

    blender -b -P Tools/Art/build_depot.py               # só os FBX
    blender -b -P Tools/Art/build_depot.py -- --review   # FBX e Intermediate/Art/Imagens/revisao/base/deposito/review_depot*.png

Cada nível é outra geração de tecnologia. Os tanques, tubos, diques e mastros são os da bancada de teste
(build_teststand.py). Medidas em depot_params.py; regras em docs/Arte/ContratoDeModelagem.md, seção Depósito
de propelente.
"""

import math
import sys
from pathlib import Path

from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artlib  # noqa: E402
import build_factory as FB  # noqa: E402
import build_hangar as B  # noqa: E402
import build_teststand as S  # noqa: E402
import depot_params as P  # noqa: E402
import kestrel9_params as K  # noqa: E402
import truck  # noqa: E402
from build_kestrel9 import export  # noqa: E402
from build_teststand import dike, drum, pipe, rail, road, span  # noqa: E402

OUT = B.OUT
D = P.DECK_Z
REVISED = (1, 2, 3)                  # os níveis que já passaram pelo repasse: neles, uma parte solta para o gerador


# --- Peças comuns --------------------------------------------------------------------------------------------

def frame_tank(part, x, y, z, slot):
    """Tanque em armação de contêiner de 20 pés, com o comprimento em X."""
    lx, ly, lz = 6.06, 2.44, 2.59
    for sx in (-1, 1):
        for sy in (-1, 1):
            part.box((x + sx * (lx / 2 - 0.08), y + sy * (ly / 2 - 0.08), z + lz / 2), (0.16, 0.16, lz), "Accent")
        for zz in (z + 0.08, z + lz - 0.08):
            part.box((x + sx * (lx / 2 - 0.08), y, zz), (0.16, ly, 0.16), "Accent")
        for sy in (-1, 1):
            part.beam((x + sx * (lx / 2 - 0.08), y + sy * 1.1, z + 0.1), (x + sx * (lx / 2 - 0.08), y, z + 0.75), 0.1, "Accent")
    for sy in (-1, 1):
        for zz in (z + 0.08, z + lz - 0.08):
            part.box((x, y + sy * (ly / 2 - 0.06), zz), (lx, 0.12, 0.12), "Accent")
    part.transformed(FB.along_x(x - 2.85, y, z + 1.3), lambda: FB.tank(part, 1.08, 5.7, slot, 44, welds=False))
    for dx in (-1.9, 1.9):                      # os berços, nas longarinas da armação
        part.box((x + dx, y, z + 0.08), (0.20, ly - 0.10, 0.11), "Accent")
        for sy in (-1, 1):
            part.box((x + dx, y + sy * 0.55, z + 0.24), (0.20, 0.28, 0.26), "Accent")
    part.box((x, y, z + lz - 0.08), (1.4, 0.7, 0.14), "Metal")
    part.tube((x, y, z + 2.3), (x, y, z + 2.62), 0.22, "Metal", 16, caps=True)


def pump_skid(part, x, y, slot="Livery"):
    """Bomba e motor sobre uma base de aço, com eixo em X."""
    part.box((x, y, D + 0.15), (3.4, 1.4, 0.3), "Dark")
    for dx, w, h in ((-1.15, 0.12, 0.20), (-0.35, 0.12, 0.20), (0.85, 0.36, 0.12)):         # os pés do motor e da bomba
        part.box((x + dx, y, D + 0.30 + h / 2), (w, 0.62, h), "Dark")
    part.tube((x - 1.4, y, D + 0.85), (x + 0.1, y, D + 0.85), 0.42, slot, 24, caps=True)
    for k in range(6):
        part.tube((x - 1.3 + k * 0.22, y, D + 0.85), (x - 1.24 + k * 0.22, y, D + 0.85), 0.47, slot, 24, caps=True)
    part.tube((x + 0.1, y, D + 0.85), (x + 0.6, y, D + 0.85), 0.12, "Metal", 14)
    part.tube((x + 0.6, y, D + 0.85), (x + 1.1, y, D + 0.85), 0.5, "Metal", 28, caps=True)
    part.tube((x + 0.85, y, D + 0.9), (x + 0.85, y, D + 1.9), 0.16, "Metal", 14, caps=True)


def panels(part, x0, x1, y0, y1, z0, z1, rows, cols_x, cols_y, slot="Body", gap=0.06):
    """Prédio de painéis lisos com juntas escuras: um miolo escuro e as placas por fora."""
    span(part, x0 + 0.1, x1 - 0.1, y0 + 0.1, y1 - 0.1, z0, z1, "Dark")
    for r in range(rows):
        za, zb = z0 + (z1 - z0) * r / rows + gap, z0 + (z1 - z0) * (r + 1) / rows - gap
        for c in range(cols_x):
            xa, xb = x0 + (x1 - x0) * c / cols_x + gap, x0 + (x1 - x0) * (c + 1) / cols_x - gap
            span(part, xa, xb, y0, y0 + 0.1, za, zb, slot)
            span(part, xa, xb, y1 - 0.1, y1, za, zb, slot)
        for c in range(cols_y):
            ya, yb = y0 + (y1 - y0) * c / cols_y + gap, y0 + (y1 - y0) * (c + 1) / cols_y - gap
            span(part, x0, x0 + 0.1, ya, yb, za, zb, slot)
            span(part, x1 - 0.1, x1, ya, yb, za, zb, slot)
    span(part, x0, x1, y0, y1, z1, z1 + 0.15, slot)


def solar(part, x0, x1, y0, y1, z, nx, ny, tilt=0.0, deck=None):
    """Placas solares em fileiras; `tilt` ergue a borda +X de cada uma. `deck`: a altura da cobertura, para pôr os trilhos e os pés que as prendem."""
    for i in range(nx):
        if deck is not None:
            xa, xb = x0 + (x1 - x0) * i / nx + 0.16, x0 + (x1 - x0) * (i + 1) / nx - 0.16
            rise = tilt * 0.08 / ((x1 - x0) / nx - 0.16)
            for x, top in ((xa, z + 0.036 + rise), (xb, z + 0.036 + tilt - rise)):
                part.box((x, (y0 + y1) / 2, top - 0.025), (0.05, y1 - y0 - 0.08, 0.06), "Metal")
                for k in range(ny // 2 + 1):
                    y = y0 + 0.12 + (y1 - y0 - 0.24) * k / (ny // 2)
                    part.box((x, y, (deck + top) / 2 - 0.02), (0.05, 0.05, top - deck), "Metal")
                    part.box((x, y, deck + 0.01), (0.18, 0.14, 0.02), "Metal")
        for j in range(ny):
            xa, xb = x0 + (x1 - x0) * i / nx + 0.08, x0 + (x1 - x0) * (i + 1) / nx - 0.08
            ya, yb = y0 + (y1 - y0) * j / ny + 0.04, y0 + (y1 - y0) * (j + 1) / ny - 0.04
            n = Vector((-tilt, 0.0, xb - xa)).normalized()
            q = [Vector((xa, ya, z + 0.06)), Vector((xb, ya, z + 0.06 + tilt)), Vector((xb, yb, z + 0.06 + tilt)), Vector((xa, yb, z + 0.06))]
            part.quad(q, "Solar", normal=n)
            part.quad([p - n * 0.018 for p in q], "Metal", normal=-n)


# --- Nível 1 ---------------------------------------------------------------------------------------------------

def improvised(part):
    import depot_n1  # noqa: PLC0415 — ele usa módulos que importam este
    depot_n1.build(part)


# --- Nível 2, e o que o nível 3 reforma ----------------------------------------------------------------------------

def station(part, level):
    """Posto de descarga: duas vagas sob uma cobertura, com os braços de carregamento numa ilha."""
    x0, x1, y0, y1 = P.solid("Posto")
    top = D + 6.4
    yi = -10.0              # a ilha entre as vagas
    for x in (x0 + 4.0, (x0 + x1) / 2, x1 - 4.0):
        if level == 2:
            for y in (y0 + 0.6, yi, y1 - 0.6):
                part.box((x, y, (D + top) / 2), (0.35, 0.35, top - D), "Body")
        else:               # pilares em Y, só na ilha
            part.box((x, yi, D + 2.0), (0.6, 0.6, 4.0), "Body")
            for s in (-1, 1):
                part.beam((x, yi, D + 3.8), (x, yi + s * 5.5, top), 0.4, "Body", height=0.5)
    if level == 2:
        B.strip(part, [(Vector((x0 + u, y0, top + 0.6 + B.wave(u))), Vector((x0 + u, y1, top + 0.6 + B.wave(u))), u)
                       for u in B.wave_samples(x1 - x0, True)], "Body", (0, 0, 1))
        span(part, x0, x1, y0, y1, top, top + 0.55, "Body")
    else:
        span(part, x0, x1, y0, y1, top, top + 0.6, "Body")
        solar(part, x0 + 0.6, x1 - 0.6, y0 + 0.6, y1 - 0.6, top + 0.62, 16, 8)
    for y in (y0, y1):
        part.box(((x0 + x1) / 2, y, top + 0.35), (x1 - x0 + 0.3, 0.24, 1.1), "Livery")
    for x in (x0, x1):
        part.box((x, (y0 + y1) / 2, top + 0.35), (0.24, y1 - y0 + 0.3, 1.1), "Livery")
    for k in range(6):
        for y in (-13.5, -6.5):
            part.box((x0 + 3.5 + k * 5.4, y, top - 0.05), (1.4, 0.4, 0.1), "Dark")
    span(part, x0 + 2.0, x1 - 2.0, yi - 0.9, yi + 0.9, D, D + 0.25, "Concrete")
    for n, (_, dx, dy) in enumerate(P.docks(level)):    # braços
        s = 1 if dy > yi else -1
        x = dx + 1.0
        part.tube((x, yi + s * 0.4, D + 0.25), (x, yi + s * 0.4, D + 3.0), 0.12, "Metal", 16, caps=True)
        pipe(part, [(x, yi + s * 0.4, D + 2.9), (x - 1.6, yi + s * 1.3, D + 3.2), (x - 1.6, yi + s * 1.3, D + 1.5)], 0.09, "Accent")
        part.box((x + 1.2, yi, D + 1.0), (0.8, 0.5, 1.5), "Body" if level == 2 else "Livery")
    for x in (-6.0, 2.0):
        pump_skid(part, x, yi) if level == 2 else span(part, x - 1.6, x + 1.6, yi - 0.75, yi + 0.75, D + 0.25, D + 2.1, "Livery2")
    for (_, _, y) in P.docks(level):
        part.box((x1 - 1.0, y, D + 0.15), (0.3, 2.6, 0.3), "Accent")      # batente
    pipe(part, [(4.0, yi, D + 1.2), (13.5, yi, D + 1.2), (13.5, yi, D + 0.5), (13.5, 1.6, D + 0.5), (13.5, 1.6, D + 1.2), (13.5, 4.5, D + 1.2)], 0.2, "Body")
    pipe(part, [(4.0, yi - 0.5, D + 1.7), (15.0, yi - 0.5, D + 1.7), (21.0, yi - 0.5, D + 1.7), (23.5, yi - 0.5, D + 1.7)], 0.16, "Metal")


def lox_farm(part, level):
    """Oito vasos de oxigênio em pé, em dique, com vaporizadores e uma passarela no alto. No nível 3, uma tela de
    lâminas os envolve."""
    x0, x1, y0, y1 = P.solid("Oxigenio")
    dike(part, x0 + 0.5, x1 - 0.5, y0 + 0.5, y1 - 0.5)
    xs = [x0 + 5.0 + k * 7.0 for k in range(4)]
    ys = (y0 + 4.6, y0 + 12.0)
    for x in xs:
        for y in ys:
            S.vessel(part, x, y, P.LOX_R, P.LOX_H)
            pipe(part, [(x, y, D + 1.3), (x, y, D + 0.6), (x + 3.4, y, D + 0.6)], 0.12, "Metal", flanges=False)
    for x in xs:
        pipe(part, [(x + 3.4, ys[0] - 2.0, D + 0.6), (x + 3.4, y1 - 2.0, D + 0.6)], 0.16, "Metal")
    pipe(part, [(xs[0] + 3.4, y1 - 2.0, D + 0.6), (xs[-1] + 3.4, y1 - 2.0, D + 0.6), (xs[-1] + 3.4, y1 - 2.0, D + 2.0), (xs[-1] + 3.4, 26.6, D + 2.0),
                (xs[-1] + 3.4, 26.6, D + P.RACK_Z)], 0.24, "Body")
    zt = D + 1.2 + P.LOX_H + 0.2
    for y in ys:            # passarela sobre cada fileira
        span(part, xs[0] - 1.0, xs[-1] + 1.0, y - 0.6, y + 0.6, zt, zt + 0.12, "Metal")
        for s in (-1, 1):
            rail(part, (xs[0] - 1.0, y + s * 0.6, zt + 0.12), (xs[-1] + 1.0, y + s * 0.6, zt + 0.12))
    span(part, xs[-1] + 1.0, xs[-1] + 2.2, ys[0] - 0.6, ys[1] + 0.6, zt, zt + 0.12, "Metal")
    rail(part, (xs[-1] + 2.2, ys[0] - 0.6, zt + 0.12), (xs[-1] + 2.2, ys[1] + 0.6, zt + 0.12))
    if level == 2:
        # escada de marinheiro no último vaso, e os vaporizadores
        lx = xs[-1] + 3.0
        for s in (-1, 1):
            part.box((lx, ys[0] + s * 0.25, (D + zt) / 2), (0.06, 0.06, zt - D), "Accent")
        for k in range(int((zt - D) / 0.3)):
            part.box((lx, ys[0], D + 0.3 * (k + 1)), (0.04, 0.5, 0.04), "Accent")
        for x in xs:
            for k in range(7):
                part.box((x - 0.9 + k * 0.3, y1 - 2.9, D + 2.3), (0.05, 1.4, 3.6), "Metal")
    else:
        n = int((x1 - x0) / 1.1)
        for k in range(n + 1):
            x = x0 + 0.1 + (x1 - x0 - 0.2) * k / n
            h = 10.5 + 2.2 * math.sin(k * 0.42)
            part.box((x, y0 - 0.1, D + h / 2 + 0.8), (0.12, 0.6, h), "Body")
        m = int((y1 - y0) / 1.1)
        for k in range(1, m + 1):
            y = y0 - 0.1 + (y1 - y0) * k / m
            h = 10.5 + 2.2 * math.sin((n + k) * 0.42)
            part.box((x1 - 0.1, y, D + h / 2 + 0.8), (0.6, 0.12, h), "Body")
            h = 10.5 + 2.2 * math.sin(-k * 0.42)
            part.box((x0 + 0.1, y, D + h / 2 + 0.8), (0.6, 0.12, h), "Body")
        for z in (D + 3.0, D + 7.6):
            part.box(((x0 + x1) / 2, y0 + 0.15, z), (x1 - x0, 0.15, 0.3), "Livery")
            for x in (x0 + 0.35, x1 - 0.35):
                part.box((x, (y0 + y1) / 2, z), (0.15, y1 - y0, 0.3), "Livery")


def kerosene(part, level):
    x0, x1, y0, y1 = P.solid("Querosene")
    if level == 2:          # quatro tanques deitados em dique, sob um telhado aberto
        dike(part, x0 + 0.5, x1 - 0.5, y0 + 0.5, y1 - 0.5, 1.3)
        for k in range(4):
            drum(part, x0 + 2.5, x1 - 2.5, y0 + 3.6 + k * 5.6, 2.1, D + 3.3, "Livery2")
            pipe(part, [(x1 - 2.6, y0 + 3.6 + k * 5.6, D + 2.2), (x1 - 1.4, y0 + 3.6 + k * 5.6, D + 2.2), (x1 - 1.4, y0 + 3.6 + k * 5.6, D + 1.0)], 0.12)
        pipe(part, [(x1 - 1.4, y0 + 2.0, D + 1.0), (x1 - 1.4, y1 - 1.5, D + 1.0)], 0.2)
        for x in (x0 + 1.4, (x0 + x1) / 2, x1 - 0.9):
            for y in (y0 + 0.9, y1 - 0.9):
                part.box((x, y, D + 3.7), (0.3, 0.3, 7.4), "Body")
            for s in (-1, 1):
                part.beam((x, (y0 + y1) / 2 + s * (y1 - y0) / 2, D + 7.2), (x, (y0 + y1) / 2, D + 9.4), 0.25, "Body", height=0.4)
        yc, half = (y0 + y1) / 2, (y1 - y0) / 2 + 0.6
        for s in (-1, 1):
            n = Vector((0, s * 2.3, half)).normalized()
            cols = [(Vector((x0 + u, yc + s * half, D + 7.4)) + n * B.wave(u), Vector((x0 + u, yc, D + 9.7)) + n * B.wave(u), u)
                    for u in B.wave_samples(x1 - x0, True)]
            B.strip(part, cols, "Body", n)
            part.quad([a for a in (cols[0][0] - n * 0.03, cols[-1][0] - n * 0.03, cols[-1][1] - n * 0.03, cols[0][1] - n * 0.03)], "Body", normal=-n)
        part.box(((x0 + x1) / 2, yc, D + 9.75), (x1 - x0, 0.7, 0.14), "Metal")
        return
    # cofre: paredes inclinadas de concreto, teto solar e quatro portas blindadas
    top, inset = D + 5.2, 2.6
    crown = [(x0 + inset, y0 + inset), (x1 - inset, y0 + inset), (x1 - inset, y1 - inset), (x0 + inset, y1 - inset)]
    base = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    for k, n in enumerate(((0, -1, 0.5), (1, 0, 0.5), (0, 1, 0.5), (-1, 0, 0.5))):
        part.quad([(*base[k], D), (*base[(k + 1) % 4], D), (*crown[(k + 1) % 4], top), (*crown[k], top)], "Concrete", normal=n)
    part.quad([(*c, top) for c in crown], "Concrete", normal=(0, 0, 1))
    solar(part, x0 + inset + 0.6, x1 - inset - 0.6, y0 + inset + 0.8, y1 - inset - 0.8, top + 0.5, 6, 12, tilt=0.55)
    for k in range(4):
        y = y0 + 4.2 + k * 5.2
        span(part, x1 - 2.6, x1 + 0.2, y - 1.9, y + 1.9, D, D + 3.9, "Body")
        span(part, x1 + 0.2, x1 + 0.3, y - 1.5, y + 1.5, D, D + 3.4, "Livery")
        part.box((x1 + 0.34, y, D + 1.7), (0.08, 0.15, 2.6), "Accent")
        part.tube((x1 - 2.0, y, D + 3.9), (x1 - 2.0, y, D + 7.4), 0.14, "Metal", 12)
        part.lathe([(0.0, D + 7.4), (0.3, D + 7.4), (0.3, D + 7.6), (0.0, D + 7.8)], "Metal", 16, offset=(x1 - 2.0, y))


def gases(part, level):
    """Hélio e nitrogênio: feixes de tubos de alta pressão em armações, cada gás numa cor."""
    x0, x1, y0, y1 = P.solid("Gases")
    for b, (ya, slot) in enumerate(((y0 + 1.0, "Metal"), (y0 + 8.8, "Livery2"))):
        for i in range(6):
            for j in range(5):
                part.transformed(FB.along_x(x0 + 2.0, ya + 0.6 + i * 0.98, D + 0.9 + j * 0.98),
                                 lambda s=slot: FB.tank(part, 0.42, 16.0, s, 24, welds=False))
        for x in (x0 + 3.2, x0 + 10.0, x0 + 16.8):
            for i in range(7):
                part.box((x, ya + 0.11 + i * 0.98, D + 2.75), (0.25, 0.10, 5.5), "Accent" if level == 2 else "Body")
            for j in range(6):
                part.box((x, ya + 3.05, D + 0.41 + j * 0.98), (0.25, 5.98, 0.10), "Accent" if level == 2 else "Body")
        for i in range(6):
            part.tube((x0 + 18.3, ya + 0.6 + i * 0.98, D + 0.6), (x0 + 18.3, ya + 0.6 + i * 0.98, D + 5.2), 0.07, "Metal", 10)
        pipe(part, [(x0 + 18.3, ya + 0.4, D + 5.2), (x0 + 18.3, ya + 5.7, D + 5.2)], 0.1)
    pipe(part, [(x0 + 18.3, y1 - 2.0, D + 5.2), (x0 + 18.3, 27.0, D + 5.2), (x0 + 18.3, 27.0, D + P.RACK_Z)], 0.1)


def pump_house(part, level):
    x0, x1, y0, y1 = P.solid("CasaBombas")
    if level == 2:
        h = 7.0
        rng = B.seeded("CasaBombas")
        for a, b, out in (((x0, y0), (x1, y0), (0, -1)), ((x0, y1), (x1, y1), (0, 1)), ((x0, y0), (x0, y1), (-1, 0)), ((x1, y0), (x1, y1), (1, 0))):
            B.wall(part, a, b, D, B.DADO, out, "Livery2", rng)
            B.wall(part, a, b, B.DADO, h, out, "Body", rng)
        span(part, x0 - 0.4, x1 + 0.4, y0 - 0.4, y1 + 0.4, h, h + 0.5, "Livery2")
        for x in (x0 + 4.5, x1 - 4.5):
            span(part, x - 2.0, x + 2.0, y0 - 0.16, y0, D, D + 4.2, "Livery")
            span(part, x - 2.2, x + 2.2, y0 - 0.22, y0, D + 4.2, D + 4.5, "Accent")
        for k in range(3):
            span(part, x1, x1 + 0.12, y0 + 2.0 + k * 4.6, y0 + 4.6 + k * 4.6, D + 4.2, D + 5.6, "Dark")
    else:
        h = 8.0
        panels(part, x0, x1, y0, y1, D, h, 3, 6, 5)
        span(part, x0 + 1.2, x1 - 1.2, y0 - 0.12, y0 + 0.05, D + 0.4, D + 5.0, "Glass")
        for k in range(8):
            part.box((x0 + 1.2 + (x1 - x0 - 2.4) * k / 7, y0 - 0.14, D + 2.7), (0.12, 0.14, 4.6), "Metal")
        span(part, x0 - 0.3, x1 + 0.3, y0 - 1.6, y1 + 0.3, h + 0.15, h + 0.75, "Livery")
        solar(part, x0 + 0.8, x1 - 0.8, y0 + 1.0, y1 - 0.8, h + 0.8, 8, 7)
    for k in range(3):
        x = x0 + 4.0 + k * 4.5
        pipe(part, [(x, y1 - 0.2, D + 1.2), (x, 26.4 + k * 0.6, D + 1.2), (x, 26.4 + k * 0.6, D + P.RACK_Z)], 0.22, ("Body", "Metal", "Livery")[k])
        part.tube((x, y1 + 1.6, D + 1.2), (x, y1 + 1.6, D + 2.2), 0.06, "Metal", 10)
        part.lathe([(0.3, D + 2.2), (0.34, D + 2.2), (0.34, D + 2.28), (0.3, D + 2.28), (0.3, D + 2.2)], "Accent", 24, offset=(x, y1 + 1.6), smooth=False)


def firewater(part):
    """Reserva de água de incêndio e os canhões em torres."""
    x0, x1, y0, y1 = P.solid("Incendio")
    x, y, r, h = (x0 + x1) / 2, (y0 + y1) / 2, 5.2, 10.0
    part.lathe([(r, D), (r, D + h)], "Accent", 64, offset=(x, y))
    part.lathe([(r, D + h), (0.0, D + h + 1.2)], "Body", 64, offset=(x, y))
    for z in (D + 2.5, D + 5.0, D + 7.5):
        part.lathe([(r, z), (r + 0.1, z), (r + 0.1, z + 0.15), (r, z + 0.15)], "Metal", 64, offset=(x, y), smooth=False)
    for mx, my in ((-24.0, 0.5), (19.0, -24.0), (19.0, 0.5), (47.0, 4.0)):
        for sx in (-1, 1):
            for sy in (-1, 1):
                part.beam((mx + sx * 0.9, my + sy * 0.9, D), (mx + sx * 0.45, my + sy * 0.45, D + 9.0), 0.14, "Accent")
        for k in range(3):
            w = 0.9 - 0.15 * (k + 1)
            z = D + 3.0 * (k + 1)
            for s in (-1, 1):
                part.box((mx, my + s * w, z), (2 * w, 0.1, 0.1), "Accent")
                part.box((mx + s * w, my, z), (0.1, 2 * w, 0.1), "Accent")
        part.box((mx, my, D + 9.05), (1.6, 1.6, 0.1), "Metal")
        part.tube((mx, my, D), (mx, my, D + 9.9), 0.1, "Metal", 12)
        part.beam((mx - 0.2, my, D + 9.8), (mx + 1.3, my, D + 10.3), 0.22, "Accent")


def cabin(part):
    """Cabine de operação do nível 2, de alvenaria, com janelas em fita."""
    x0, x1, y0, y1 = P.solid("Cabine")
    span(part, x0, x1, y0, y1, D, D + 3.8, "Concrete")
    span(part, x0 - 0.5, x1 + 0.9, y0 - 0.5, y1 + 0.5, D + 3.8, D + 4.3, "Livery2")
    span(part, x1, x1 + 0.06, y0 + 0.8, y1 - 3.2, D + 1.2, D + 2.8, "Glass")
    span(part, x1, x1 + 0.08, y1 - 2.4, y1 - 1.2, D, D + 2.4, "Livery")
    span(part, x0 + 1.0, x1 - 1.0, y0 - 0.06, y0, D + 1.2, D + 2.8, "Glass")
    part.box((x0 + 3.0, y0 + 3.0, D + 4.9), (2.0, 1.4, 1.2), "Metal")
    part.tube((x0 + 2.0, y1 - 2.0, D + 4.3), (x0 + 2.0, y1 - 2.0, D + 9.5), 0.05, "Metal", 8)


def rack(part, level):
    """A tubulação elevada até a plataforma. No nível 3, ela vira uma ponte fechada, mais longa, com as linhas a vácuo."""
    x0, x1, y0, y1 = P.solid("Tubulacao")
    yc = (y0 + y1) / 2
    z = D + P.RACK_Z
    if level == 3:
        x1 = P.solid("Ponte")[1]
    lines = ((-1.7, 0.30, "Body"), (-0.9, 0.22, "Metal"), (-0.2, 0.22, "Livery"), (0.5, 0.12, "Metal"), (0.9, 0.12, "Metal"), (1.6, 0.30, "Body"))
    for dy, r, slot in lines:
        rr = r * (1.35 if level == 3 else 1.0)
        pipe(part, [(x0, yc + dy, z + 0.2 + rr), (x1, yc + dy, z + 0.2 + rr)], rr, slot)
        for k in range(1, int((x1 - x0) / 12.0)):
            part.tube((x0 + k * 12.0 - 0.1, yc + dy, z + 0.2 + rr), (x0 + k * 12.0 + 0.1, yc + dy, z + 0.2 + rr), rr * 1.3, "Metal", 16, caps=True, smooth=False)
    n = round((x1 - x0) / (8.0 if level == 2 else 16.0))
    for k in range(n + 1):
        x = x0 + (x1 - x0) * k / n
        x = min(max(x, x0 + 0.5), x1 - 0.5)
        if level == 2:
            for s in (-1, 1):
                part.box((x, yc + s * 2.4, (D + z) / 2), (0.3, 0.3, z - D), "Accent")
                part.box((x, yc + s * 2.4, D + 0.15), (0.8, 0.8, 0.3), "Concrete")
            part.box((x, yc, z), (0.3, 5.2, 0.35), "Accent")
            part.beam((x, yc - 2.4, D + 0.4), (x, yc + 2.4, z - 0.2), 0.10, "Metal")
        else:
            part.box((x, yc, D + 1.8), (0.9, 1.5, 3.6), "Concrete")
            for s in (-1, 1):
                part.beam((x, yc + s * 0.4, D + 3.2), (x, yc + s * 2.6, z), 0.6, "Concrete", height=0.7)
    for s in (-1, 1):
        part.box(((x0 + x1) / 2, yc + s * 2.4, z), (x1 - x0, 0.22, 0.35), "Accent" if level == 2 else "Body")
    if level == 3:          # teto e lâminas laterais
        span(part, x0, x1, yc - 3.0, yc + 3.0, z + 2.6, z + 2.9, "Body")
        for s in (-1, 1):
            part.box(((x0 + x1) / 2, yc + s * 2.95, z + 2.5), (x1 - x0, 0.15, 0.9), "Livery")
            for k in range(int((x1 - x0) / 4.0) + 1):
                part.box((x0 + 0.1 + k * 4.0 * 0.998, yc + s * 2.7, z + 1.3), (0.2, 0.2, 2.7), "Body")


# --- Nível 3: a fábrica de oxigênio e os tanques grandes ---------------------------------------------------------------

def cold_box(part):
    """Torre fria da separação do ar: duas colunas revestidas, a escada, os tubos que entram e saem e o
    trocador de calor ao pé."""
    x0, x1, y0, y1 = P.solid("TorreFria")
    h = D + P.COLD_BOX_H
    for (xa, xb, ya, yb, top, rows) in ((x0 + 5.0, x0 + 16.0, 60.5, 71.5, h, 12), (x0 + 17.5, x0 + 25.5, 62.0, 70.0, h - 18.0, 8)):
        panels(part, xa, xb, ya, yb, D + 1.2, top, rows, 2, 2)
        span(part, xa - 0.5, xb + 0.5, ya - 0.5, yb + 0.5, D, D + 1.2, "Concrete")
        span(part, xa - 0.06, xb + 0.06, ya - 0.06, yb + 0.06, top - 4.6, top - 1.2, "Livery")
        for s in (0, 1):
            xx = xb if s else xa
            part.box((xx, ya, (D + 1.2 + top) / 2), (0.4, 0.4, top - D - 1.2), "Livery2")
            part.box((xx, yb, (D + 1.2 + top) / 2), (0.4, 0.4, top - D - 1.2), "Livery2")
        for s in (-1, 1):
            rail(part, (xa + 0.2, (ya + yb) / 2 + s * ((yb - ya) / 2 - 0.2), top + 0.15), (xb - 0.2, (ya + yb) / 2 + s * ((yb - ya) / 2 - 0.2), top + 0.15))
        pipe(part, [((xa + xb) / 2 - 1.5, (ya + yb) / 2, top), ((xa + xb) / 2 - 1.5, (ya + yb) / 2, top + 2.0), ((xa + xb) / 2 + 1.5, (ya + yb) / 2, top + 2.0),
                    ((xa + xb) / 2 + 1.5, (ya + yb) / 2, top)], 0.35, "Metal")
    S.stairs(part, x0 + 10.5, 73.4, D + 0.1, h - 3.0, (h - 3.0 - D - 0.1) / 14)
    for k in range(1, 7):   # ligações da escada à torre
        z = D + 0.1 + 2 * k * (h - 3.0 - D - 0.1) / 14
        span(part, x0 + 6.6, x0 + 8.0, 71.4, 72.3, z - 0.12, z, "Metal")
    pipe(part, [(x0 + 16.0, 64.0, h - 12.0), (x0 + 17.0, 64.0, h - 12.0), (x0 + 17.0, 64.0, h - 20.0), (x0 + 17.6, 64.0, h - 20.0)], 0.4, "Metal")
    for dy, r, z in ((62.5, 0.5, 14.0), (69.5, 0.35, 22.0)):
        pipe(part, [(x0 + 5.1, dy, z), (x0 + 2.5, dy, z), (x0 + 2.5, dy, D + 3.0), (x0 - 10.1, dy, D + 3.0)], r, "Livery")
    # trocadores principais, em fileira, e a linha até o tanque
    for k in range(4):
        S.vessel(part, x0 + 8.0 + k * 5.0, 56.0, 1.3, 9.0, "Metal", band=False)
        pipe(part, [(x0 + 8.0 + k * 5.0, 57.2, D + 8.0), (x0 + 8.0 + k * 5.0, 60.6, D + 8.0)], 0.2, "Metal")
    pipe(part, [(x0 + 25.4, 66.0, D + 4.0), (x1 + 2.0, 66.0, D + 4.0), (P.BIG_O2[0] - P.BIG_O2[2] + 0.2, 66.0, D + 4.0)], 0.35, "Body")
    for x in (x1 - 1.0, x1 + 7.0):
        part.box((x, 66.0, D + 1.8), (0.3, 0.3, 3.6), "Metal")


def compressors(part):
    """Prédio dos compressores, liso e com uma faixa de vidro, e as tomadas de ar no teto."""
    x0, x1, y0, y1 = P.solid("Compressores")
    h = D + 13.0
    panels(part, x0, x1, y0, y1, D, h, 4, 7, 10)
    span(part, x0 - 0.06, x1 + 0.06, y0 + 4.0, y1 - 4.0, D + 6.6, D + 9.5, "Glass")
    span(part, x0 - 0.5, x1 + 0.5, y0 - 0.5, y1 + 0.5, h + 0.15, h + 0.9, "Livery")
    for y in (y0 + 8.0, y0 + 20.0, y0 + 32.0):     # filtros de ar
        span(part, x0 + 4.0, x1 - 10.0, y - 3.6, y + 3.6, h + 0.9, h + 6.0, "Body")
        for k in range(6):
            span(part, x0 + 3.6, x1 - 9.6, y - 4.0, y + 4.0, h + 1.5 + k * 0.72, h + 1.62 + k * 0.72, "Livery2")
        pipe(part, [(x1 - 10.2, y, h + 3.2), (x1 - 5.0, y, h + 3.2), (x1 - 5.0, y, h + 0.6)], 0.9, "Metal")
    for y in (y0 + 10.0, y0 + 30.0):
        span(part, x1, x1 + 0.12, y - 3.0, y + 3.0, D, D + 5.4, "Livery")
        span(part, x1, x1 + 0.16, y - 3.25, y - 3.0, D, D + 5.6, "Accent")
        span(part, x1, x1 + 0.16, y + 3.0, y + 3.25, D, D + 5.6, "Accent")


def cooling(part):
    """Torres de resfriamento: três células com venezianas e o ventilador à vista."""
    x0, x1, y0, y1 = P.solid("Resfriamento")
    w = (x1 - x0) / 3
    yc = (y0 + y1) / 2
    for k in range(3):
        a, b = x0 + k * w + 0.3, x0 + (k + 1) * w - 0.3
        span(part, a + 0.5, b - 0.5, y0 + 0.5, y1 - 0.5, D, D + 8.0, "Dark")
        for j in range(9):
            span(part, a, b, y0, y1, D + 1.0 + j * 0.72, D + 1.12 + j * 0.72, "Body")
        for x in (a, b):
            for y in (y0, y1):
                part.box((x, y, D + 4.0), (0.4, 0.4, 8.0), "Livery2")
        span(part, a - 0.1, b + 0.1, y0 - 0.1, y1 + 0.1, D + 7.8, D + 8.5, "Livery2")
        cx, z = (a + b) / 2, D + 8.5
        outer = [(4.3, z), (4.0, z + 1.2), (4.2, z + 2.6)]
        part.lathe(outer, "Body", 56, offset=(cx, yc))
        part.lathe([(r - 0.12, zz) for r, zz in reversed(outer)], "Livery2", 56, offset=(cx, yc))
        part.lathe([(4.2, z + 2.6), (4.08, z + 2.6)], "Body", 56, offset=(cx, yc))
        part.lathe([(4.2, z + 0.05), (0.0, z + 0.05)], "Dark", 40, offset=(cx, yc))
        for j in range(8):
            ang = j * math.pi / 4 + k * 0.3
            m = Matrix.Translation((cx, yc, z + 1.5)) @ Matrix.Rotation(ang, 4, "Z") @ Matrix.Translation((2.1, 0, 0)) @ Matrix.Rotation(0.35, 4, "X") \
                @ Matrix.Diagonal((3.4, 0.75, 0.06, 1.0))
            part.box_matrix(m, "Metal")
        part.lathe([(0.0, z + 1.2), (0.6, z + 1.2), (0.6, z + 1.8), (0.0, z + 2.0)], "Accent", 24, offset=(cx, yc))
    pipe(part, [(x0 + 6.0, y0 + 0.4, D + 1.2), (x0 + 6.0, 83.8, D + 1.2)], 0.6, "Livery")
    pipe(part, [(x0 + 10.0, y0 + 0.4, D + 1.2), (x0 + 10.0, 83.8, D + 1.2)], 0.6, "Body")


def big_tank(part, spec, slot, ribs):
    """Tanque criogênico de fundo plano e parede dupla, com cúpula, escada em espiral e plataforma no alto.
    `ribs`: os contrafortes do concreto protendido, no do metano."""
    x, y, r, h = spec
    top = D + 1.0 + h
    part.lathe([(0.0, D), (r + 0.9, D), (r + 0.9, D + 1.0), (r, D + 1.0)], "Concrete", 128, offset=(x, y), smooth=False)
    part.lathe([(r, D + 1.0), (r, top)], slot, 128, offset=(x, y))
    rise = r * 0.36
    R = (r * r + rise * rise) / (2 * rise)
    a1 = math.asin(r / R)
    cap = [(R * math.sin(a1 * (1 - k / 20)), top + rise - R + R * math.cos(a1 * (1 - k / 20))) for k in range(21)]
    cap[-1] = (0.0, top + rise)
    part.lathe(cap, "Body", 128, offset=(x, y))
    part.lathe([(r, top - 0.5), (r + 0.4, top - 0.5), (r + 0.4, top + 0.1), (r - 0.2, top + 0.1)], "Livery2", 128, offset=(x, y), smooth=False)
    part.lathe([(r + 0.03, D + 1.0 + h * 0.50), (r + 0.03, D + 1.0 + h * 0.74)], "Livery", 128, offset=(x, y))
    for k in range(ribs):
        a = 2 * math.pi * (k + 0.5) / ribs
        m = Matrix.Translation((x + (r + 0.15) * math.cos(a), y + (r + 0.15) * math.sin(a), (D + top) / 2)) @ Matrix.Rotation(a, 4, "Z") \
            @ Matrix.Diagonal((0.9, 2.2, top - D, 1.0))
        part.box_matrix(m, slot)
    n = 84                  # escada em espiral
    sweep = 3.6
    for k in range(n):
        a = -2.4 + sweep * k / n
        z = D + 1.0 + h * (k + 1) / n
        part.box((x + (r + 0.95) * math.cos(a), y + (r + 0.95) * math.sin(a), z), (1.1, 0.8, 0.06), "Metal", rotation_z=a)
        part.box((x + (r + 1.45) * math.cos(a), y + (r + 1.45) * math.sin(a), z + 0.55), (0.05, 0.05, 1.1), "Accent", rotation_z=a)
        if k:
            b = -2.4 + sweep * (k - 1) / n
            part.beam((x + (r + 1.45) * math.cos(b), y + (r + 1.45) * math.sin(b), z + 1.1 - h / n), (x + (r + 1.45) * math.cos(a), y + (r + 1.45) * math.sin(a), z + 1.1),
                      0.05, "Accent")
    m = 48                  # guarda-corpo da borda
    ring = [(x + (r + 0.3) * math.cos(2 * math.pi * k / m), y + (r + 0.3) * math.sin(2 * math.pi * k / m), top + 0.1) for k in range(m)]
    for k in range(m):
        a, b = Vector(ring[k]), Vector(ring[(k + 1) % m])
        part.box((a.x, a.y, a.z + 0.5), (0.05, 0.05, 1.0), "Accent")
        for dz in (0.5, 1.0):
            part.beam(a + Vector((0, 0, dz)), b + Vector((0, 0, dz)), 0.04, "Accent")
    # plataforma das bombas, no topo, e a linha que desce para a ponte
    zt = top + rise
    part.lathe([(0.0, zt - 0.3), (3.0, zt - 0.3), (3.0, zt + 0.5), (0.0, zt + 0.5)], "Metal", 40, offset=(x, y), smooth=False)
    for k in range(3):
        a = 2 * math.pi * k / 3
        part.lathe([(0.5, zt + 0.5), (0.5, zt + 2.2), (0.0, zt + 2.4)], "Livery2", 24, offset=(x + 1.6 * math.cos(a), y + 1.6 * math.sin(a)))
    pipe(part, [(x, y - 1.0, zt + 1.2), (x, y - r - 1.0, zt + 1.2), (x, y - r - 1.0, D + P.RACK_Z + 0.6), (x, 30.0, D + P.RACK_Z + 0.6)], 0.45, "Body")
    for yy in (y - r - 1.0,):
        for s in (-1, 1):
            part.box((x + s * 1.1, yy, (D + zt) / 2), (0.3, 0.3, zt - D + 2.0), "Metal")
        for j in range(int((zt - D) / 4.0)):
            part.beam((x - 1.1, yy, D + j * 4.0), (x + 1.1, yy, D + (j + 1) * 4.0), 0.12, "Metal")
            part.box((x, yy, D + (j + 1) * 4.0), (2.2, 0.2, 0.2), "Metal")


def subcooling(part):
    """Usina de sub-resfriamento: trocadores a vácuo em fileira na frente de um prédio de vidro."""
    x0, x1, y0, y1 = P.solid("Subresfriamento")
    h = D + 10.0
    panels(part, x0, x1, y0, y0 + 16.0, D, h, 3, 10, 4)
    span(part, x0 + 1.5, x1 - 1.5, y0 + 15.95, y0 + 16.12, D + 0.5, h - 1.6, "Glass")
    for k in range(13):
        part.box((x0 + 1.5 + (x1 - x0 - 3.0) * k / 12, y0 + 16.15, (D + h) / 2 - 0.5), (0.14, 0.2, h - D - 2.1), "Metal")
    span(part, x0 - 0.5, x1 + 0.5, y0 - 0.5, y0 + 19.5, h + 0.15, h + 0.95, "Livery")
    solar(part, x0 + 1.0, x1 - 1.0, y0 + 1.0, y0 + 18.0, h + 1.0, 16, 8)
    yv = y0 + 25.5
    for k in range(6):
        x = x0 + 4.0 + k * 6.4
        S.vessel(part, x, yv, 1.7, 13.0, "Metal" if k % 2 else "Body")
        pipe(part, [(x, yv - 1.6, D + 3.0), (x, y0 + 16.1, D + 3.0)], 0.22, "Metal")
        pipe(part, [(x, yv + 1.6, D + 4.0), (x, yv + 4.5, D + 4.0)], 0.22, "Body")
    pipe(part, [(x0 + 3.0, yv + 4.5, D + 4.0), (x1 - 3.0, yv + 4.5, D + 4.0)], 0.4, "Body")
    pipe(part, [(x1 - 3.0, yv + 4.5, D + 4.0), (x1 - 3.0, 26.0, D + 4.0), (x1 - 3.0, 26.0, D + P.RACK_Z + 0.4)], 0.4, "Body")
    dike(part, x0 + 0.5, x1 - 0.5, y0 + 21.5, y1 - 0.6, 0.6)


def flare(part):
    """Tocha do metano que evapora: um tubo alto dentro de uma torre de treliça."""
    x, y, top = P.FLARE
    body = top - 7.0
    w0, w1 = 3.2, 0.9
    legs = lambda z: w0 + (w1 - w0) * (z - D) / (body - D)  # noqa: E731
    n = 11
    for sx in (-1, 1):
        for sy in (-1, 1):
            part.beam((x + sx * w0, y + sy * w0, D), (x + sx * w1, y + sy * w1, body), 0.26, "Body")
            part.box((x + sx * w0, y + sy * w0, D + 0.3), (1.4, 1.4, 0.6), "Concrete")
    for k in range(n):
        za, zb = D + (body - D) * k / n, D + (body - D) * (k + 1) / n
        a, b = legs(za), legs(zb)
        slot = "Accent" if k % 2 else "Body"
        for s in (-1, 1):
            part.beam((x - a, y + s * a, za), (x + b, y + s * b, zb), 0.12, slot)
            part.beam((x + s * a, y - a, za), (x + s * b, y + b, zb), 0.12, slot)
            part.box((x, y + s * b, zb), (2 * b, 0.12, 0.12), slot)
            part.box((x + s * b, y, zb), (0.12, 2 * b, 0.12), slot)
    part.tube((x, y, D), (x, y, top - 2.0), 0.4, "Metal", 24)
    part.lathe([(0.4, top - 3.0), (0.75, top - 2.0), (0.75, top), (0.62, top), (0.62, top - 1.2), (0.0, top - 1.2)], "Dark", 28, offset=(x, y), smooth=False)
    for z in (body, D + 34.0):
        part.box((x + legs(z) + 0.2, y, z), (0.3, 0.3, 0.4), "Lamp")
    cx, cy, r, _ = P.BIG_CH4
    pipe(part, [(x, y, D + 1.0), (x, cy + 8.0, D + 1.0), (cx + r * 0.75, cy + 8.0, D + 1.0)], 0.3, "Livery")


# --- Montagem por nível ---------------------------------------------------------------------------------------------------

def build_level(level):
    part = artlib.Part(P.asset(level))
    B.slab(part, P.footprint(level), f"deposito{level}")
    if level == 1:
        improvised(part)
    elif level == 2:
        import depot_n2  # noqa: PLC0415
        depot_n2.build(part)
    else:
        import depot_n3  # noqa: PLC0415
        depot_n3.build(part)
    if level > 1:
        x0 = P.footprint(level)[0] + 1.0
        road(part, x0, 19.0, -17.0, -10.95)
        road(part, x0, 19.0, -9.05, -3.0)
    check_docks(part, level)
    if level == 1:
        truck.truck(part, *P.docks(1)[0][1:])
    if level == 2:
        truck.truck(part, *P.docks(2)[0][1:])
    if level in REVISED:
        import encaixe  # noqa: PLC0415
        bad = encaixe.report(part) + encaixe.loose_ends(part)
        if bad:
            raise SystemExit("\n  ".join([f"Depósito N{level}:", *bad]))
    m = K.FBX_MIRROR_Y
    obj = part.build(mirror_y=m)
    for bay in P.bays(level):
        artlib.socket(obj, f"{P.SOCKET_PREFIX}{bay.name}", (bay.x_engines, bay.y, bay.rocket.axis_z), m)
    for name, (loc, _) in P.logo_sockets(level).items():
        artlib.socket(obj, name, loc, m)
    return obj


def check_docks(part, level):
    """O caminhão cabe em cada vaga, e o caminho dele até a borda da laje, por −X, está livre."""
    x_in = P.footprint(level)[0]
    for name, dx, dy in P.docks(level):
        near = 99.0
        for v in part.bm.verts:
            p = v.co
            if D + 0.35 < p.z < D + 4.3 and x_in < p.x < dx + P.TRUCK_LENGTH + 0.3:
                gap = abs(p.y - dy) - 1.25
                if gap < near:
                    near, where = gap, p.copy()
                # atrás da válvula podem chegar o braço e a mangueira
                if gap < 0.2 and p.x > dx + 0.6:
                    raise SystemExit(f"N{level}: vaga {name} obstruída em {tuple(round(c, 2) for c in p)}")
        print(f"N{level} vaga {name}: o mais perto do corredor fica a {near:+.2f} m, em {tuple(round(c, 1) for c in where)}")


# --- Revisão ----------------------------------------------------------------------------------------------------------------

def review(objs):
    shoot = B.review_scene(objs, sun_yaw=-35.0)
    shots = {
        1: [("N1", (34.0, -40.0, 24.0), (-2.0, 0.0, 0.0), 28), ("N1_caminhao", (6.6, -14.6, 2.6), (-4.6, -7.6, 1.9), 28, 0.3),
            ("N1_cabine", (5.2, -11.6, 2.5), (0.1, -8.2, 1.9), 35, 0.3), ("N1_traseira", (-21.5, -12.6, 2.9), (-13.5, -7.9, 1.6), 30, 0.3),
            ("N1_bomba", (5.0, -7.0, 2.1), (9.4, -1.8, 0.9), 26, 0.3), ("N1_divisor", (3.0, -0.6, 2.2), (6.6, 2.3, 0.4), 26, 0.2), ("N1_tanque", (2.6, 0.6, 2.7), (-3.0, 5.9, 1.4), 28, 0.2),
            ("N1_passarela", (-8.6, 1.9, 4.3), (-4.4, 5.7, 2.5), 30, 0.2), ("N1_vaso", (20.5, -7.0, 3.4), (15.9, 5.6, 4.7), 27, 0.2), ("N1_valvulas", (13.6, 1.5, 1.8), (15.1, 5.0, 1.1), 28, 0.2),
            ("N1_vaporizador", (20.6, 1.4, 2.6), (17.0, 5.6, 1.9), 26, 0.2), ("N1_escritorio", (-18.4, 6.9, 2.4), (-13.0, 12.6, 1.4), 24, 0.3), ("N1_tambores", (2.6, 8.8, 2.0), (6.4, 13.0, 0.8), 26, 0.3),
            ("N1_extintor", (-3.2, -4.6, 1.3), (-5.2, -3.3, 0.68), 36, 0.2), ("N1_cima", (0.0, 0.0, 58.0), (0.0, 0.1, 0.0), 38)],
        2: [("N2", (82.0, -92.0, 58.0), (-2.0, -2.0, 0.0), 28), ("N2_posto", (4.0, -33.0, 5.2), (-6.0, -9.0, 3.4), 26, 0.3),
            ("N2_tanques", (-30.0, 52.0, 20.0), (12.0, 12.0, 5.0), 26, 0.3),
            ("N2_descarga", (-25.0, -21.5, 3.4), (-15.0, -10.0, 1.4), 28, 0.3), ("N2_bomba", (-6.6, -8.2, 2.9), (-12.6, -10.1, 1.0), 30, 0.5), ("N2_vasos", (-21.6, -1.0, 4.4), (-6.0, 10.4, 2.6), 24, 0.2),
            ("N2_topo", (-26.0, 26.0, 22.0), (-8.0, 12.0, 16.0), 28, 0.1), ("N2_querosene", (50.5, -19.0, 5.6), (33.0, -8.0, 3.6), 22, 0.2), ("N2_gases", (50.0, 13.6, 4.4), (36.0, 14.6, 2.6), 26, 0.2),
            ("N2_casa", (-40.0, -9.5, 4.4), (-34.0, 9.0, 3.2), 26, 0.2), ("N2_incendio", (-34.0, -37.0, 6.4), (-46.0, -26.0, 4.0), 26, 0.2), ("N2_canhao", (24.6, -29.4, 10.4), (18.8, -23.0, 9.0), 36, 0.1),
            ("N2_torre", (29.0, -33.0, 5.0), (18.8, -23.2, 4.8), 28, 0.1), ("N2_dentro", (-29.2, 1.6, 2.3), (-32.6, 12.0, 1.5), 22, 1.3), ("N2_envio", (13.8, 3.4, 3.0), (19.6, 6.0, 1.0), 28, 0.2),
            ("N2_ponte", (66.0, 18.0, 5.0), (44.0, 28.0, 6.0), 24, 0.2), ("N2_cabine", (-44.0, 1.0, 3.6), (-53.0, 11.0, 2.2), 26, 0.2), ("N2_cima", (0.0, 2.0, 150.0), (0.0, 2.1, 0.0), 38)],
        3: [("N3", (178.0, -150.0, 112.0), (16.0, 26.0, 6.0), 28), ("N3_ar", (34.0, 132.0, 40.0), (-26.0, 66.0, 20.0), 26, 0.3),
            ("N3_frente", (142.0, 2.0, 22.0), (40.0, 44.0, 12.0), 22, 0.3), ("N3_posto", (30.0, -50.0, 15.0), (-4.0, 2.0, 5.0), 24, 0.3),
            ("N3_torrefria", (-46.0, 34.0, 14.0), (-12.0, 66.0, 20.0), 24, 0.2), ("N3_compressores", (-30.0, 38.0, 7.0), (-52.0, 62.0, 3.0), 24, 0.2),
            ("N3_resfriamento", (-22.0, 114.0, 9.0), (-48.0, 99.0, 4.0), 26, 0.2), ("N3_tanque_o2", (6.0, 40.0, 9.0), (34.0, 64.0, 10.0), 24, 0.2), ("N3_tanque_ch4", (112.0, 34.0, 10.0), (84.0, 64.0, 13.0), 22, 0.2),
            ("N3_topo_ch4", (112.0, 92.0, 48.0), (84.0, 64.0, 31.0), 26, 0.1), ("N3_subfrio", (122.0, -26.0, 9.0), (94.0, 0.0, 3.0), 26, 0.2), ("N3_tocha", (100.0, 112.0, 6.0), (114.0, 98.0, 8.0), 26, 0.2),
            ("N3_ops", (84.0, -40.0, 5.0), (59.0, -28.0, 3.5), 26, 0.2), ("N3_cofre", (52.0, -28.0, 6.0), (40.0, -10.0, 2.6), 24, 0.2), ("N3_ponte", (128.0, 18.0, 6.0), (100.0, 28.0, 6.5), 24, 0.2),
            ("N3_cupula", (92.0, 55.5, 37.0), (84.0, 63.6, 30.8), 24, 0.1), ("N3_beira", (90.0, 40.5, 33.5), (84.0, 50.0, 28.0), 28, 0.1), ("N3_trafo", (-46.0, 0.5, 6.5), (-56.5, 11.0, 3.0), 26, 0.2), ("N3_ventilador", (-26.0, 88.0, 16.0), (-37.0, 99.0, 9.4), 28, 0.1), ("N3_ponta", (120.0, 92.0, 71.5), (114.0, 98.0, 67.6), 32, 0.1),
            ("N3_porta", (50.2, -20.6, 2.6), (44.4, -17.4, 1.9), 28, 0.2), ("N3_purificador", (-28.0, 46.5, 5.0), (-31.0, 64.0, 5.4), 24, 0.2), ("N3_filtros", (-34.0, 40.0, 21.0), (-54.0, 54.0, 14.4), 26, 0.1),
            ("N3_trocadores", (70.0, 20.5, 5.0), (88.0, 6.0, 3.4), 24, 0.2),
            ("N3_descarga", (-25.0, -21.5, 3.4), (-15.0, -10.0, 1.4), 28, 0.3), ("N3_vasos", (24.5, -1.0, 6.0), (4.0, 11.0, 4.0), 24, 0.2), ("N3_casa", (-40.0, -9.5, 4.4), (-34.0, 9.0, 3.2), 26, 0.2),
            ("N3_cima", (26.0, 32.0, 330.0), (26.0, 32.1, 0.0), 34)],
    }
    for o in objs:
        o.hide_render = False
        level = next(n for n in P.LEVELS if o.name == P.asset(n))
        for name, *view in shots[level]:
            shoot(OUT / f"review_depot_{name}.png", *view)
        o.hide_render = True


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    artlib.reset_scene()
    OUT.mkdir(parents=True, exist_ok=True)
    built = []
    levels = next(([int(c) for c in a.split("=")[1].split(",")] for a in args if a.startswith("--nivel=")), P.LEVELS)      # --nivel=1: só um
    for level in levels:
        obj = build_level(level)
        built.append(obj)
        lo = [min(v.co[i] for v in obj.data.vertices) for i in range(3)]
        hi = [max(v.co[i] for v in obj.data.vertices) for i in range(3)]
        print(f"{obj.name:22s} tri={artlib.triangle_count(obj):8d}  slots={[m.name for m in obj.data.materials]}"
              f"  min={[round(c, 3) for c in lo]} max={[round(c, 3) for c in hi]}")
        if "--no-export" not in args:
            print("  ->", export(obj))
        for child in obj.children:
            child.name = f"{obj.name}:{child.name}"
    if "--review" in args:
        review(built)


if __name__ == "__main__":
    main()
