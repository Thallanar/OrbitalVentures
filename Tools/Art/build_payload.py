"""Gera a preparação de cargas nos três níveis (SM_PayloadFacility_N1, _N2 e _N3) e exporta um FBX por nível em
Intermediate/Art/.

    blender -b -P Tools/Art/build_payload.py               # só os FBX
    blender -b -P Tools/Art/build_payload.py -- --review   # FBX e Intermediate/Art/Imagens/revisao/base/cargas/review_payload*.png

O satélite e a carenagem são as malhas de voo, copiadas por payload_props.py. Como nas outras construções, os vãos das salas
à vista só têm caixilhos. Medidas em payload_params.py; regras em docs/Arte/ContratoDeModelagem.md, seção Preparação de cargas.
"""

import math
import sys
from pathlib import Path

from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artlib  # noqa: E402
import build_hangar as B  # noqa: E402
import build_mission as M  # noqa: E402
import build_teststand as T  # noqa: E402
import car  # noqa: E402
import kestrel9_params as K  # noqa: E402
import lab_props as X  # noqa: E402
import payload_params as P  # noqa: E402
import payload_props as Y  # noqa: E402
import props as R  # noqa: E402
import truck  # noqa: E402
from build_depot import solar  # noqa: E402
from build_kestrel9 import export  # noqa: E402
from build_mission import seeded, shrub  # noqa: E402
from build_teststand import pipe, rail, span  # noqa: E402
from lab_props import solid_lathe  # noqa: E402

OUT = B.OUT
D = P.DECK_Z
put = R.put


def flex_duct(part, pts, r):
    """Duto flexível sanfonado, por uma curva suave."""
    p = [Vector(q) for q in pts]
    p = [p[0] * 2 - p[1]] + p + [p[-1] * 2 - p[-2]]
    cv = []
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        n = max(6, round((c - b).length / 0.07))
        for k in range(n):
            t = k / n
            cv.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    cv.append(p[-2].copy())
    part.sweep(cv, [r * (1.0 if k % 2 else 1.10) for k in range(len(cv))], "Metal", sides=20)


# --- O barracão --------------------------------------------------------------------------------------------------------------

def hut(part, level):
    """Barracão de chapa corrugada em meio cilindro. No nível 1, abriga a tenda limpa; depois, o recebimento de materiais."""
    rng = seeded("barracao")
    x0, x1, yc, r = P.HUT
    z0 = D + 0.15
    skin = "Metal" if level == 1 else "GlossWhite"
    span(part, x0 - 0.4, x1 + 0.4, yc - r - 0.4, yc + r + 0.4, D, z0, "Concrete")
    for s in (-1, 1):
        span(part, x0, x1, yc + s * r - 0.18, yc + s * r + 0.18, z0, z0 + 0.45, "Concrete")
    nx = round((x1 - x0) / 0.11)
    arc = [math.pi * k / 40 for k in range(41)]
    outer, inner = [], []
    for k in range(nx + 1):
        x = x0 + (x1 - x0) * k / nx
        rr = r + (0.035 if k % 2 else -0.015)
        outer.append([(x, yc + rr * math.cos(a), z0 + rr * math.sin(a)) for a in arc])
        inner.append([(x, yc + (rr - 0.02) * math.cos(a), z0 + (rr - 0.02) * math.sin(a)) for a in reversed(arc)])
    part.grid(outer[::-1], skin)
    part.grid(inner[::-1], skin if level == 1 else "Body")
    for k in range(8):          # arcos de aço por dentro
        x = x0 + 0.3 + (x1 - x0 - 0.6) * k / 7
        part.sweep([(x, yc + (r - 0.14) * math.cos(a), z0 + (r - 0.14) * math.sin(a)) for a in arc[::2]], [0.06] * 21, "Accent" if level == 1 else "Body", sides=8)
    for x, w in ((x1, 0.16), (x0, 0.16)):      # testeiras
        part.sweep([(x, yc + (r + 0.02) * math.cos(a), z0 + (r + 0.02) * math.sin(a)) for a in arc], [w * 0.6] * 41, "Livery", sides=10)
    # fundo fechado, com porta e exaustor
    n = 44
    for k in range(n):
        ya, yb = yc - r + 2 * r * k / n, yc - r + 2 * r * (k + 1) / n
        h = math.sqrt(max(0.0, r * r - (max(abs(ya - yc), abs(yb - yc))) ** 2))
        if h > 0.05:
            o = 0.03 if k % 2 else 0.0
            span(part, x0 - 0.02 - o, x0 + 0.04 - o, ya, yb, z0, z0 + h, skin)
    part.transformed(truck.along_x(x0 + 0.05, yc, z0 + 4.6), lambda: (solid_lathe(part, [(0.5, -0.2), (0.6, -0.2), (0.6, 0.12), (0.5, 0.12)], "Dark", 32),
                     [part.box_matrix(Matrix.Rotation(2 * math.pi * k / 6, 4, "Z") @ Matrix.Translation((0.28, 0, 0)) @ Matrix.Rotation(0.5, 4, "X") @ Matrix.Diagonal((0.4, 0.15, 0.01, 1)), "Metal") for k in range(6)]))
    # frente: viga com as folhas de correr abertas e o letreiro na empena
    zb = z0 + 4.2
    half = math.sqrt(r * r - 4.2 ** 2)
    m = 40
    for k in range(m):
        ya, yb = yc - r + 2 * r * k / m, yc - r + 2 * r * (k + 1) / m
        h = math.sqrt(max(0.0, r * r - (max(abs(ya - yc), abs(yb - yc))) ** 2))
        lo = 4.2 if abs((ya + yb) / 2 - yc) < 4.3 else 0.0
        if h > lo + 0.03:
            o = 0.03 if k % 2 else 0.0
            span(part, x1 - 0.06 + o, x1 + o, ya, yb, z0 + lo, z0 + h, skin)
    part.box((x1 + 0.12, yc, zb + 0.05), (0.22, 2 * half + 5.2, 0.26), "Livery2")
    for s in (-1, 1):
        span(part, x1 + 0.10, x1 + 0.18, yc + s * 4.3, yc + s * 6.9, z0 + 0.05, zb - 0.05, "Livery")
        for k in range(6):
            part.box((x1 + 0.195, yc + s * (4.5 + k * 0.44), (z0 + zb) / 2), (0.03, 0.06, zb - z0 - 0.2), "Livery")
        part.box((x1 + 0.22, yc + s * 4.6, z0 + 1.1), (0.04, 0.05, 0.4), "Metal")
    R.sign(part, "CARGAS" if level == 1 else "RECEBIMENTO", x1 + 0.06, yc, z0 + 5.05, 0.75, "Accent" if level == 1 else "Livery", depth=0.06)
    for x in (-17.0, -11.0, -5.0):
        for s in (-1, 1):
            span(part, x - 0.9, x + 0.9, yc + s * 2.4 - 0.08, yc + s * 2.4 + 0.08, z0 + 5.45, z0 + 5.50, "Metal")
            span(part, x - 0.85, x + 0.85, yc + s * 2.4 - 0.06, yc + s * 2.4 + 0.06, z0 + 5.44, z0 + 5.45, "LightPanel")
    if level == 1:
        clean_tent(part, rng, yc, z0)
    else:
        receiving(part, rng, yc, z0)


def clean_tent(part, rng, yc, z0):
    """Tenda limpa inflável: cinco arcos de ar, a lona no alto, cortinas nos cantos, os filtros com dutos sanfonados e o Mirante-1."""
    xa, xb, w, h = -14.5, -5.5, 3.6, 2.0
    xc = (xa + xb) / 2
    span(part, xa - 0.1, xb + 0.1, yc - w - 0.1, yc + w + 0.1, z0, z0 + 0.04, "GlossWhite")

    def prof(t):
        """O arco da tenda: paredes retas e o teto redondo. t de 0 a 1."""
        a = math.pi * t
        c, s = math.cos(a), math.sin(a)
        return yc + w * math.copysign(abs(c) ** 0.55, c), z0 + 5.35 * abs(s) ** 0.62
    ts = [k / 36 for k in range(37)]
    for k in range(5):
        x = xa + (xb - xa) * k / 4
        part.sweep([(x, *prof(t)) for t in ts], [0.19] * 37, "GlossWhite", sides=16)
    for t in (0.16, 0.33, 0.5, 0.67, 0.84):
        part.tube((xa, *prof(t)), (xb, *prof(t)), 0.12, "GlossWhite", 14)
    for k in range(4):          # a lona, só do meio para cima, para o interior ficar à vista
        x0_, x1_ = xa + (xb - xa) * k / 4 + 0.12, xa + (xb - xa) * (k + 1) / 4 - 0.12
        rows = []
        for i in range(7):
            u = i / 6
            puff = 0.10 * math.sin(math.pi * u)
            row = []
            for j in range(19):
                t = 0.20 + 0.60 * j / 18
                y, z = prof(t)
                row.append((x0_ + (x1_ - x0_) * u, yc + (y - yc) * (1 + puff / w), z + puff))
            rows.append(row)
        part.grid(rows[::-1], "GlossWhite")
        part.grid([[(x, y, z - 0.02) for x, y, z in r] for r in rows], "GlossWhite")
    for s in (-1, 1):           # cortinas de tiras presas nos cantos da entrada
        for k in range(9):
            y = yc + s * (w - 0.25 - k * 0.11)
            part.box((xb + 0.05 + 0.03 * math.sin(k * 2.1), y, z0 + 1.55), (0.012, 0.10, 2.95), "GlossWhite", rotation_z=0.3 * s)
    # filtros e dutos
    for k, s in enumerate((-1, 1)):
        x = -16.8
        y = yc + s * 3.1
        R.rounded(part, x, y, 0.75, 0.65, 0.06, z0, z0 + 1.5, "Livery", bevel=0.04)
        for j in range(7):
            part.box((x + 0.76, y, z0 + 0.3 + j * 0.15), (0.02, 1.0, 0.05), "Dark")
        flex_duct(part, [(x, y, z0 + 1.5), (x, y, z0 + 2.4), (x + 0.9, yc + s * 2.7, z0 + 3.6), (xa - 0.1, yc + s * 1.9, z0 + 4.0)], 0.24)
    # o satélite, com as asas recolhidas
    put(part, xc, yc, z0 + 0.04, 0, lambda: Y.stand(part, 0.55))
    Y.satellite(part, Matrix.Translation((xc, yc, z0 + 0.59)) @ Matrix.Diagonal((0.86, 0.86, 0.86, 1)), "stowed")
    put(part, xc + 2.6, yc + 2.7, z0 + 0.04, 100, lambda: R.folding_table(part, 1.6))
    put(part, xc + 2.5, yc + 2.8, z0 + 0.78, 100, lambda: R.monitor(part, 0.5, 0.31, "orbit", rng))
    for x in (xa + 1.4, xc + 0.8, xb - 1.0):
        span(part, x - 0.6, x + 0.6, yc - 0.1, yc + 0.1, z0 + 5.05, z0 + 5.08, "LightPanel")
    # fora da tenda: a outra metade da oficina
    for s in (-1, 1):
        put(part, -2.2, yc + s * 4.3, z0, 0 if s > 0 else 180, lambda: Y.crate(part, 1.5, 1.1, 1.0))
        put(part, -3.8, yc + s * 4.5, z0, 8 * s, lambda: Y.crate(part, 1.0, 0.9, 0.7))
    put(part, -3.9, yc + 4.5, z0 + 0.84, 20, lambda: Y.crate(part, 0.8, 0.7, 0.5))
    put(part, -2.6, yc - 2.4, z0, -65, lambda: Y.lockers(part, 3))


def receiving(part, rng, yc, z0):
    """O barracão depois da reforma: caixas em prateleiras, a empilhadeira e o contêiner do satélite recém-chegado."""
    for s in (-1, 1):
        for lv in range(3):
            z = z0 + 0.1 + lv * 1.35
            lim = math.sqrt(max(0.0, 6.0 ** 2 - (z - z0 + 1.1) ** 2))
            y = yc + s * min(4.6, lim - 0.75)
            span(part, -19.0, -4.0, y - 0.6, y + 0.6, z - 0.08, z, "Accent")
            for k in range(8):
                if rng.random() < 0.8:
                    put(part, -18.0 + k * 1.85, y, z, rng.uniform(-4, 4), lambda: Y.crate(part, 1.05, 1.0, rng.uniform(0.5, 0.95)))
        for k in range(6):
            part.box((-19.0 + k * 3.0, yc + s * 4.0, z0 + 1.45), (0.10, 0.10, 2.9), "Livery")
    put(part, -6.5, yc + 0.6, z0, 165, lambda: Y.forklift(part))
    put(part, -8.35, yc + 1.1, z0 + 0.13, 165, lambda: Y.crate(part, 1.2, 1.1, 1.0))
    R.rounded(part, -13.5, yc, 2.2, 1.35, 0.15, z0 + 0.35, z0 + 3.2, "GlossWhite", bevel=0.10)
    span(part, -15.71, -11.29, yc - 1.36, yc + 1.36, z0 + 1.2, z0 + 1.7, "Livery")
    for x in (-15.0, -12.0):
        for s in (-1, 1):
            part.tube((x, yc + s * 1.0 - 0.06, z0 + 0.16), (x, yc + s * 1.0 + 0.06, z0 + 0.16), 0.16, "Dark", 20, caps=True)


def yard1(part):
    """O pátio do nível 1: o caminhão que trouxe o satélite, com calços e cones, e o apoio."""
    rng = seeded("patio-cargas")
    Y.cargo_truck(part, 3.6, 58.0)
    for s in (-1, 1):
        truck.chock(part, 3.6 + 4.70 + 0.42, 58.0 + s * 1.05, 1)
    for x, y in ((2.4, 56.2), (2.4, 59.9), (10.0, 55.8), (17.0, 55.8), (22.8, 57.2), (22.8, 59.0)):
        truck.cone(part, x, y)
    put(part, 5.5, 40.5, D, 25, lambda: Y.forklift(part))
    put(part, 9.2, 40.2, D, -10, lambda: Y.crate(part, 1.5, 1.2, 1.1))
    put(part, 10.9, 41.2, D, 14, lambda: Y.crate(part, 1.1, 1.0, 0.8))
    for x, y in ((-25.0, 38.0), (-25.0, 58.5), (24.5, 46.0)):
        put(part, x, y, D, rng.uniform(0, 360), lambda: R.tree(part, rng, rng.uniform(5.5, 7.5), rng.uniform(2.3, 3.0)))
    put(part, 14.0, 46.0, D, 0, lambda: R.flag(part, 8.5, "Livery"))


# --- A sala limpa ------------------------------------------------------------------------------------------------------------------

def light_grid(part, x0, x1, y0, y1, z, nx, ny):
    """Forro de sala limpa: a malha de filtros com as luminárias alternadas."""
    for i in range(nx):
        for j in range(ny):
            xa, xb = x0 + (x1 - x0) * i / nx + 0.08, x0 + (x1 - x0) * (i + 1) / nx - 0.08
            ya, yb = y0 + (y1 - y0) * j / ny + 0.08, y0 + (y1 - y0) * (j + 1) / ny - 0.08
            span(part, xa, xb, ya, yb, z, z + 0.05, "LightPanel" if (i + j) % 3 == 0 else "Body")
    span(part, x0, x1, y0, y1, z + 0.05, z + 0.12, "Livery2")


def bridge_crane(part, x, y0, y1, z, xr0, xr1, hook_y, hook_z):
    """Ponte rolante branca: trilhos nas paredes, as duas vigas, o carro e o gancho."""
    for y in (y0 + 0.35, y1 - 0.35):
        span(part, xr0, xr1, y - 0.18, y + 0.18, z - 0.55, z - 0.10, "Body")
        span(part, xr0, xr1, y - 0.05, y + 0.05, z - 0.10, z, "Metal")
        R.rounded(part, x, y, 1.7, 0.28, 0.06, z, z + 0.55, "Accent", bevel=0.04)
    for dx in (-0.9, 0.9):
        span(part, x + dx - 0.24, x + dx + 0.24, y0 + 0.4, y1 - 0.4, z + 0.30, z + 1.25, "Accent")
    R.rounded(part, x, hook_y, 1.2, 1.0, 0.08, z + 1.25, z + 1.95, "Livery", bevel=0.05)
    for dx in (-0.16, 0.16):
        for dy in (-0.16, 0.16):
            part.tube((x + dx, hook_y + dy, hook_z + 0.6), (x + dx, hook_y + dy, z + 1.3), 0.018, "Dark", 8)
    R.rounded(part, x, hook_y, 0.30, 0.30, 0.06, hook_z, hook_z + 0.65, "Accent", bevel=0.04)
    part.sweep([(x, hook_y, hook_z), (x, hook_y, hook_z - 0.18), (x + 0.12, hook_y, hook_z - 0.32), (x, hook_y, hook_z - 0.44), (x - 0.12, hook_y, hook_z - 0.32)], [0.04, 0.04, 0.05, 0.045, 0.02], "Metal", sides=10)


def clean_room(part, level):
    """A sala limpa alta do nível 2: o Mirante-1 com uma asa aberta, as metades da carenagem em pé, e a ponte. No
    nível 3, a fachada ganha lâminas e o teto, painéis solares."""
    rng = seeded("sala-limpa")
    modern = level == 3
    x0, x1, y0, y1 = P.solid("SalaLimpa")
    x1 = 0.0
    h, xb = P.ROOM["h"], P.ROOM["back"]
    fl, top = D + 0.15, D + h + 1.6
    frame = "Body"
    span(part, x0, x1 + 1.2, y0, y1, D, fl, "Concrete")
    span(part, xb, x1 - 0.2, y0 + 0.5, y1 - 0.5, fl, fl + 0.015, "GlossWhite")
    for y, s in ((y0, -1), (y1, 1)):
        B.wall(part, (x0, y), (x1, y), fl, top, (0.0, float(s)), "Body", rng)
        span(part, x0 + 0.1, x1, y - s * 0.45, y - s * 0.30, fl, D + h, "Body")
        for k in range(9):      # painéis por dentro
            part.box((xb + 1.0 + k * 2.6, y - s * 0.455, fl + h / 2), (0.03, 0.02, h - 0.4), "Livery2")
        for z in (fl + 2.4, fl + 12.0):
            part.box(((xb + x1) / 2, y - s * 0.46, z), (x1 - xb, 0.03, 0.04), "Livery2")
    B.wall(part, (x0, y0), (x0, y1), fl, top, (-1.0, 0.0), "Body", rng)
    span(part, xb - 0.2, xb, y0 + 0.4, y1 - 0.4, fl, D + h, "Body")
    # fundo: a comporta, a janela da sala de controle e o telão
    span(part, xb, xb + 0.10, -4.6, 4.6, fl, fl + 9.0, "GlossWhite")
    for k in range(9):
        part.box((xb + 0.11, 0, fl + 0.5 + k), (0.03, 9.0, 0.05), "Livery2")
    for s in (-1, 1):
        span(part, xb, xb + 0.18, s * 4.6 - 0.15, s * 4.6 + 0.15, fl, fl + 9.2, "Accent")
        solid_lathe(part, [(0.12, fl + 9.6), (0.12, fl + 9.85), (0.0, fl + 9.9)], "Accent", 16, (xb + 0.25, s * 4.6))
    span(part, xb, xb + 0.05, 6.4, 12.6, fl + 4.2, fl + 6.4, "Glass")
    for k in range(5):
        part.box((xb + 0.07, 6.4 + k * 1.55, fl + 5.3), (0.06, 0.08, 2.3), "Metal")
    part.transformed(Matrix.Translation((xb + 0.06, -9.3, fl + 3.4)), lambda: (span(part, -0.06, -0.01, -2.9, 2.9, -0.1, 3.5, "Dark"), R.screen(part, R.flat(), -2.8, 2.8, 0, 3.4, "orbit", rng)))
    light_grid(part, xb + 0.2, x1 - 0.6, y0 + 0.6, y1 - 0.6, D + h - 0.1, 9, 11)
    bridge_crane(part, -13.0, y0 + 0.5, y1 - 0.5, D + h - 4.0, xb + 0.4, x1 - 0.8, 0.0, fl + 10.2)
    # o centro: o satélite com a asa em teste, pendurada por cabos, e a plataforma elevatória
    sx = -9.5
    put(part, sx, 0, fl, 0, lambda: Y.stand(part, 1.1))
    Y.satellite(part, Matrix.Translation((sx, 0, fl + 1.1)), "one")
    for k in range(3):
        y = 2.2 + k * 1.05
        part.tube((sx, y, fl + 4.95), (sx, y, fl + 7.4), 0.008, "Dark", 6)
    part.box((sx, 3.2, fl + 7.45), (0.10, 3.6, 0.12), "Accent")
    for y in (1.6, 4.9):
        part.box((sx - 1.6, y, fl + 3.75), (0.10, 0.10, 7.5), "Accent")
        part.box((sx - 0.8, y, fl + 7.45), (1.6, 0.10, 0.10), "Accent")
    put(part, sx + 0.2, -3.0, fl, 90, lambda: Y.scissor_lift(part, 3.2))
    # as metades da carenagem, uma de cada lado, e a tampa do adaptador
    put(part, -16.2, 7.4, fl, 0, lambda: Y.fairing_stand(part, "a"))
    put(part, -16.2, -7.4, fl, 0, lambda: Y.fairing_stand(part, "b"))
    for k in range(3):
        put(part, -5.2, 8.0 + k * 1.95, fl, 0, lambda: R.console(part, rng, modern=True))
    for y in (-11.2, -9.6):
        put(part, -5.6, y, fl, 0, lambda: X.lab_bench(part, 1.5, rng, "elec"))
    for s in (-1, 1):           # faixas do piso
        span(part, xb + 0.5, x1 - 0.4, s * 5.2 - 0.06, s * 5.2 + 0.06, fl + 0.016, fl + 0.020, "Livery")
    # a frente: pórtico, caixilhos e a faixa com o letreiro
    n = 12
    zt = D + h - 1.2
    for s in (-1, 1):
        span(part, x1 - 0.6, x1 + 0.5, s * 13.0, s * 14.2, D, top + 0.6, "Livery")
    span(part, x1 - 0.6, x1 + 0.5, -13.0, 13.0, zt, top + 0.6, frame)
    span(part, x1 + 0.5, x1 + 0.58, -13.0, 13.0, zt + 0.1, zt + 0.5, "Livery")
    for k in range(n + 1):
        y = -13.0 + 26.0 * k / n
        part.box((x1 - 0.15, y, (fl + zt) / 2), (0.22 if k % 3 == 0 else 0.12, 0.14 if k % 3 == 0 else 0.07, zt - fl), "Metal")
        if modern and k < n:
            part.box((x1 + 0.75, y + 13.0 / n, (fl + zt) / 2 + 1.0), (0.6, 0.06, zt - fl - 3.0), "Glass" if k % 2 else "Body")
    for z in (fl + 0.06, fl + 3.4, fl + 8.6, fl + 13.8):
        part.box((x1 - 0.15, 0, z), (0.16, 26.0, 0.10), "Metal")
    R.sign(part, "PREPARAÇÃO DE CARGAS", x1 + 0.55, 0.0, D + h + 0.85, 1.55, "Livery", depth=0.18)
    # cobertura
    span(part, x0 - 0.2, x1 + 0.5, y0 - 0.2, y1 + 0.2, top, top + 0.3, frame)
    for y in (y0, y1):
        span(part, x0 - 0.2, x1, y - 0.2, y + 0.2, top + 0.3, top + 1.0, frame)
        span(part, x0 - 0.1, x1 - 0.6, y + (0.06 if y > 0 else -0.14), y + (0.14 if y > 0 else -0.06), top - 2.4, top - 0.9, "Livery")
    span(part, x0 - 0.2, x0 + 0.2, y0, y1, top + 0.3, top + 1.0, frame)
    if modern:
        solar(part, x0 + 1.5, x1 - 2.0, y0 + 1.5, y1 - 1.5, top + 0.6, 9, 16, tilt=0.8)
    else:
        for k in range(4):
            R.rounded(part, -25.0 + k * 6.4, 5.5, 1.5, 2.0, 0.10, top + 0.3, top + 2.3, "Metal", bevel=0.08)
            for s in (-1, 1):
                solid_lathe(part, [(0.68, top + 2.3), (0.68, top + 2.5), (0.6, top + 2.5), (0.6, top + 2.38), (0.0, top + 2.38)], "Dark", 28, (-25.0 + k * 6.4, 5.5 + s * 0.95))
        pipe(part, [(-27.0, -4.0, top + 1.4), (-4.0, -4.0, top + 1.4)], 0.6, "Metal")


def back_wall(part):
    """Os fundos da sala limpa: a comporta de carga, com a antecâmara atrás dela, a escada de emergência até a cobertura, a casa de
    máquinas com as venezianas e as utilidades que sobem pela parede."""
    rng = seeded("fundos")
    x0, _, y0, y1 = P.solid("SalaLimpa")
    fl, roof = D + 0.15, D + P.ROOM["h"] + 1.9
    xw = x0 - 0.06          # a face da telha
    span(part, x0 - 0.14, xw, y0 + 0.1, y1 - 0.1, roof - 2.7, roof - 1.2, "Livery")
    # a comporta: a mesma largura e altura da que se vê por dentro
    w, h = 4.6, 9.0
    span(part, x0 - 0.22, x0, -w, w, D, fl + h, "Body")
    for k in range(9):
        span(part, x0 - 0.26, x0 - 0.22, -w + 0.1, w - 0.1, fl + k + 0.05, fl + k + 0.95, "Livery2" if k else "Accent")
        for j in range(8 if k == 2 else 0):
            span(part, x0 - 0.28, x0 - 0.26, -w + 0.55 + j * 1.08, -w + 1.15 + j * 1.08, fl + k + 0.28, fl + k + 0.74, "Glass")
    for s in (-1, 1):
        span(part, x0 - 0.42, x0, s * (w + 0.22) - 0.22, s * (w + 0.22) + 0.22, D, fl + h + 0.5, "Livery")
        for k in range(5):
            part.box((x0 - 0.43, s * (w + 0.22), D + 0.35 + k * 0.5), (0.02, 0.40, 0.22), "Accent")
        solid_lathe(part, [(0.11, fl + 2.9), (0.11, fl + 3.15), (0.0, fl + 3.2)], "Accent", 18, (x0 - 0.56, s * (w + 0.22)))
        part.box((x0 - 0.50, s * (w + 0.22), fl + 2.87), (0.24, 0.26, 0.06), "Dark")
        for k in range(2):      # balizas que protegem o batente
            solid_lathe(part, [(0.14, D), (0.14, D + 1.05), (0.10, D + 1.13), (0.0, D + 1.15)], "Accent", 20, (x0 - 1.1 - k * 1.5, s * (w + 0.45)))
            solid_lathe(part, [(0.142, D + 0.72), (0.142, D + 0.88)], "Dark", 20, (x0 - 1.1 - k * 1.5, s * (w + 0.45)))
    span(part, x0 - 0.42, x0, -w - 0.44, w + 0.44, fl + h + 0.02, fl + h + 0.5, "Livery")
    zc = fl + h + 0.9           # marquise atirantada
    span(part, x0 - 3.2, x0, -5.3, 5.3, zc, zc + 0.22, "Body")
    span(part, x0 - 3.28, x0 - 3.2, -5.3, 5.3, zc - 0.06, zc + 0.30, "Livery")
    for y in (-4.6, -1.55, 1.55, 4.6):
        part.beam((x0 - 3.0, y, zc + 0.2), (xw, y, zc + 2.2), 0.07, "Metal")
        part.box((xw, y, zc + 2.2), (0.12, 0.3, 0.4), "Metal")
    for y in (-3.1, 0.0, 3.1):
        span(part, x0 - 2.4, x0 - 0.8, y - 0.14, y + 0.14, zc - 0.05, zc, "LightPanel")
    R.sign(part, "COMPORTA DE CARGA", x0 - 0.16, 0.0, zc + 3.1, 0.95, "Livery", facing="-X", depth=0.10)
    # janelas altas da antecâmara
    span(part, x0 - 0.16, xw, -5.2, 5.2, fl + 15.2, fl + 17.6, "Glass")
    for k in range(9):
        part.box((x0 - 0.15, -5.2 + k * 1.3, fl + 16.4), (0.16, 0.09, 2.5), "Metal")
    for z in (fl + 15.15, fl + 16.4, fl + 17.65):
        part.box((x0 - 0.15, 0, z), (0.18, 10.5, 0.10), "Metal")
    # escada de emergência, com uma porta a cada dois lances e o acesso à cobertura
    ys, n = 9.75, 8
    step = (roof - D) / n
    put(part, x0 - 1.6, ys, 0, 90, lambda: T.stairs(part, 0, 0, D, roof, step))
    for k in range(0, n, 2):
        z = D + k * step + (0.15 if k == 0 else 0.0)
        y = ys - 3.1
        span(part, x0 - 0.16, xw, y - 0.62, y + 0.62, z, z + 2.25, "Livery2")
        span(part, x0 - 0.20, x0 - 0.16, y - 0.50, y + 0.50, z + 0.02, z + 2.12, "Livery")
        part.box((x0 - 0.24, y - 0.05, z + 1.05), (0.05, 0.80, 0.05), "Metal")
        part.box((x0 - 0.30, y, z + 2.48), (0.30, 0.36, 0.12), "Dark")
        part.box((x0 - 0.31, y, z + 2.41), (0.22, 0.28, 0.02), "LightPanel")
        if k:
            span(part, x0 - 0.42, x0 - 0.02, y - 0.60, y + 0.60, z - 0.12, z, "Metal")
    y = ys - 3.1                # do último patamar, dois degraus por cima da platibanda
    for k in range(1, 4):
        span(part, x0 - 0.75 + 0.26 * (k - 1), x0 - 0.45 + 0.26 * (k - 1), y - 0.5, y + 0.5, roof + 0.24 * k - 0.05, roof + 0.24 * k, "Metal")
    rail(part, (x0 - 2.75, y - 0.55, roof), (x0 - 2.75, y + 0.55, roof), "Accent")
    # casa de máquinas: duas venezianas grandes
    for zv in (fl + 11.0, fl + 15.2):
        span(part, x0 - 0.12, xw, -12.6, -7.4, zv, zv + 3.0, "Dark")
        for k in range(11):
            part.transformed(Matrix.Translation((x0 - 0.19, -10.0, zv + 0.18 + k * 0.265)) @ Matrix.Rotation(math.radians(-35), 4, "Y"), lambda: part.box((0, 0, 0), (0.20, 5.2, 0.025), "Livery2"))
        for y in (-12.65, -10.0, -7.35):
            part.box((x0 - 0.19, y, zv + 1.5), (0.26, 0.10, 3.16), "Body")
        for z in (zv - 0.04, zv + 3.04):
            part.box((x0 - 0.19, -10.0, z), (0.26, 5.4, 0.10), "Body")
    # utilidades: tubos, a eletrocalha, os quadros e o transformador
    for k, (c, r) in enumerate((("GlossBlue", 0.13), ("GlossRed", 0.09), ("Metal", 0.16))):
        y = -6.75 + k * 0.42
        pipe(part, [(x0 - 1.3, y, D), (x0 - 1.3, y, D + 1.2), (x0 - 0.42, y, D + 1.2), (x0 - 0.42, y, roof - 3.2), (x0 + 0.1, y, roof - 3.2)], r, c)
        for j in range(8):
            part.box((x0 - 0.22, y, D + 2.6 + j * 2.4), (0.34, 2 * r + 0.10, 0.06), "Dark")
    for s in (-0.28, 0.28):
        span(part, x0 - 0.34, x0 - 0.16, -13.2 + s - 0.02, -13.2 + s + 0.02, D + 2.3, roof - 3.0, "Metal")
    for k in range(36):
        part.box((x0 - 0.25, -13.2, D + 2.5 + k * 0.5), (0.04, 0.56, 0.03), "Metal")
    for k in range(5):
        part.tube((x0 - 0.25, -13.40 + k * 0.10, D + 2.2), (x0 - 0.25, -13.40 + k * 0.10, roof - 3.0), 0.030, "Dark", 8)
    for k in range(4):
        y = -13.2 + k * 1.05
        R.rounded(part, x0 - 0.60, y, 0.38, 0.49, 0.02, D + 0.12, D + 2.25, "Livery2", bevel=0.015)
        part.box((x0 - 0.985, y + 0.36, D + 1.2), (0.03, 0.03, 0.22), "Dark")
        part.box((x0 - 0.985, y, D + 1.85), (0.012, 0.22, 0.16), "Accent")
        for j in range(5):
            part.box((x0 - 0.985, y, D + 0.35 + j * 0.06), (0.012, 0.6, 0.02), "Dark")
    xt, yt = x0 - 3.4, -11.6
    span(part, xt - 1.3, xt + 1.3, yt - 1.7, yt + 1.7, D, D + 0.2, "Concrete")
    R.rounded(part, xt, yt, 0.62, 0.95, 0.08, D + 0.2, D + 1.75, "Livery2", bevel=0.04)
    for s in (-1, 1):           # as aletas do radiador
        for k in range(13):
            part.box((xt + s * 0.80, yt - 0.78 + k * 0.13, D + 0.98), (0.34, 0.03, 1.15), "Livery2")
    for k in range(3):
        y = yt - 0.5 + k * 0.5
        solid_lathe(part, [(0.05, D + 1.75)] + [(0.10 if j % 2 else 0.055, D + 1.80 + j * 0.05) for j in range(9)] + [(0.0, D + 2.26)], "Livery2", 18, (xt, y))
    for k in range(3):          # a cerca do transformador
        a, b = ((xt - 1.25, yt - 1.65), (xt - 1.25, yt + 1.65)) if k == 0 else (((xt - 1.25, yt + (1.65 if k == 1 else -1.65)), (xt + 1.25, yt + (1.65 if k == 1 else -1.65))))
        rail(part, (*a, D + 0.2), (*b, D + 0.2), "Accent")
    for y in (y0 + 0.35, y1 - 0.25):            # calhas
        part.tube((x0 - 0.22, y, D + 0.1), (x0 - 0.22, y, roof - 0.1), 0.09, "Body", 14)
    # o pátio da comporta: a faixa no piso, a empilhadeira, e caixas
    for s in (-1, 1):
        span(part, x0 - 7.6, x0 - 0.6, s * 4.0 - 0.07, s * 4.0 + 0.07, D + 0.002, D + 0.010, "Accent")
    put(part, x0 - 4.8, 2.0, D, 12, lambda: Y.forklift(part))
    put(part, x0 - 2.0, 2.5, D, 4, lambda: Y.crate(part, 1.4, 1.2, 1.1))
    put(part, x0 - 2.2, -2.9, D, -8, lambda: Y.crate(part, 1.2, 1.1, 0.9))


def air_plant(part, level):
    """Central de ar: as unidades de tratamento, os plenos e os dutos que sobem pela parede da sala."""
    x0, x1, y0, y1 = P.solid("CentralDeAr")
    top = D + 5.2
    skin = "Metal" if level == 2 else "GlossWhite"
    for k in range(4):
        xa = x0 + 0.8 + k * 6.3
        R.rounded(part, xa + 2.6, y0 + 4.6, 2.6, 3.6, 0.12, D + 0.35, top, "Body", bevel=0.08)
        span(part, xa, xa + 5.2, y0 + 1.0, y0 + 8.2, D, D + 0.35, "Concrete")
        for j in range(11):     # venezianas da tomada de ar
            part.box((xa + 2.6, y0 + 0.97, D + 1.0 + j * 0.34), (4.2, 0.10, 0.14), "Livery2")
        span(part, xa + 0.5, xa + 4.7, y0 + 0.98, y0 + 1.02, D + 0.8, D + 4.7, "Dark")
        for s in (-1, 1):
            solid_lathe(part, [(0.95, top), (0.95, top + 0.5), (0.86, top + 0.5), (0.86, top + 0.2), (0.0, top + 0.2)], "Livery", 36, (xa + 2.6 + s * 1.2, y0 + 3.0))
            for j in range(6):
                m = Matrix.Translation((xa + 2.6 + s * 1.2, y0 + 3.0, top + 0.34)) @ Matrix.Rotation(2 * math.pi * j / 6 + k, 4, "Z") @ Matrix.Translation((0.45, 0, 0)) @ Matrix.Rotation(0.45, 4, "X")
                part.box_matrix(m @ Matrix.Diagonal((0.72, 0.22, 0.015, 1)), "Metal")
        # o duto quadrado que sobe e entra na sala
        xd = xa + 2.6
        zs = D + 13.0 + (k % 2) * 3.2
        for a, b, c, d, e, f in ((xd - 0.8, xd + 0.8, y0 + 5.2, y0 + 6.8, top, zs), (xd - 0.8, xd + 0.8, y0 + 5.2, y1 + 0.05, zs, zs + 1.6)):
            span(part, a, b, c, d, e, f, skin)
        for j in range(int((zs - top) / 1.6) + 1):
            span(part, xd - 0.88, xd + 0.88, y0 + 5.12, y0 + 6.88, top + 0.3 + j * 1.6, top + 0.42 + j * 1.6, "Livery2")
        for j in range(3):
            span(part, xd - 0.88, xd + 0.88, y0 + 7.4 + j * 1.8, y0 + 7.52 + j * 1.8, zs - 0.08, zs + 1.68, "Livery2")
        for yy in (y0 + 6.0,):
            part.beam((xd - 0.7, yy, zs), (xd - 0.7, y1, zs - 2.6), 0.14, "Metal")
            part.beam((xd + 0.7, yy, zs), (xd + 0.7, y1, zs - 2.6), 0.14, "Metal")
    for k in range(3):
        c = ("GlossBlue", "GlossRed", "Accent")[k]
        pipe(part, [(x0 + 0.5, y0 + 9.2 + k * 0.5, D + 0.7), (x1 - 0.5, y0 + 9.2 + k * 0.5, D + 0.7)], 0.14, c)


def gowning(part, level):
    """Vestiário e escritórios: no térreo, à vista, os armários, os macacões e o chuveiro de ar; em cima, as salas."""
    rng = seeded("vestiario")
    x0, x1, y0, y1 = P.solid("Vestiario")
    h1, h2 = 4.2, 3.8
    fl, z1, z2 = D + 0.15, D + h1, D + h1 + h2
    modern = level == 3
    span(part, x0, x1, y0, y1, D, fl, "Concrete")
    xb = -10.5
    span(part, x0, xb, y0, y1, fl, z1, "Body")
    span(part, xb, xb + 0.05, y0 + 0.2, y1 - 0.2, fl, z1 - 0.35, "Livery2")
    span(part, xb, x1 - 0.2, y0 + 0.2, y1 - 0.2, fl, fl + 0.012, "GlossWhite")
    span(part, x0 - 0.2, x1 + 0.8, y0, y1 + 0.2, z1 - 0.35, z1, "Body")
    span(part, x0, x1 - 0.8, y0, y1, z1, z2, "Dark")
    span(part, x0 - 0.2, x1 + 0.8, y0, y1 + 0.2, z2 - 0.2, z2 + 0.4, "Body")
    span(part, x1 + 0.8, x1 + 0.86, y0, y1 + 0.2, z2 - 0.2, z2 + 0.4, "Livery")
    span(part, x1 - 0.82, x1 - 0.76, y0 + 0.2, y1 - 0.2, z1, z2 - 0.2, "Glass")
    span(part, x0 + 0.5, x1 - 1.2, y1 - 0.02, y1 + 0.05, z1 + 0.8, z2 - 0.5, "Glass")
    span(part, xb, x1 - 0.2, y1 - 0.2, y1, fl, z1 - 0.35, "Body")
    for k in range(27 if modern else 14):
        n = 26 if modern else 13
        y = y0 + 0.3 + (y1 - y0 - 0.4) * k / n
        part.box((x1 + 0.25, y, (z1 + z2) / 2), (0.5, 0.06, h2 - 0.3), ("Body" if k % 5 else "Oak") if modern else "Livery2")
    for k in range(8):
        y = y0 + 0.15 + (y1 - y0 - 0.3) * k / 7
        part.box((x1 - 0.15, y, (fl + z1 - 0.35) / 2), (0.12, 0.07, z1 - 0.35 - fl), "Metal")
    for k in range(4):
        for j in range(2):
            yy, xx = y0 + 1.8 + k * 3.1, xb + 2.2 + j * 4.0
            span(part, xx - 0.9, xx + 0.9, yy - 0.12, yy + 0.12, z1 - 0.41, z1 - 0.36, "LightPanel")
    put(part, xb + 0.55, y0 + 7.6, fl, 0, lambda: Y.lockers(part, 9))
    # chuveiro de ar, a porta para a sala
    ax, ay = -6.0, y0 + 1.5
    for s in (-1, 1):
        span(part, ax + s * 1.1 - 0.12, ax + s * 1.1 + 0.12, ay - 1.2, ay + 1.2, fl, fl + 2.7, "GlossWhite")
        for j in range(4):
            for i in range(3):
                part.tube((ax + s * 0.98, ay - 0.6 + i * 0.6, fl + 0.6 + j * 0.5), (ax + s * 0.94, ay - 0.6 + i * 0.6, fl + 0.6 + j * 0.5), 0.05, "Metal", 12, caps=True)
    span(part, ax - 1.22, ax + 1.22, ay - 1.2, ay + 1.2, fl + 2.7, fl + 3.1, "Livery")
    span(part, ax - 0.8, ax + 0.8, ay - 0.1, ay + 0.1, fl + 2.68, fl + 2.70, "LightPanel")
    R.sign(part, "CHUVEIRO DE AR", ax + 1.225, ay, fl + 2.9, 0.24, "Body", depth=0.02)
    span(part, ax - 0.9, ax + 0.9, ay + 1.3, ay + 2.2, fl + 0.012, fl + 0.03, "GlossBlue")       # tapete adesivo, que limpa a sola
    # a parede de se vestir: os passos no alto, os macacões no cabideiro e a estante de suprimentos
    span(part, xb + 0.05, xb + 0.07, y0 + 2.8, y1 - 0.4, fl + 2.42, fl + 3.02, "Livery")
    R.sign(part, "1 TOUCA   2 MACACÃO   3 BOTAS   4 LUVAS", xb + 0.075, y0 + 7.7, fl + 2.72, 0.34, "Body", depth=0.02)
    part.tube((xb + 0.45, y0 + 2.9, fl + 1.97), (xb + 0.45, y0 + 5.5, fl + 1.97), 0.02, "Metal", 12, caps=True)
    for y in (y0 + 2.9, y0 + 5.5):
        part.box((xb + 0.45, y, fl + 1.0), (0.05, 0.05, 2.0), "Metal")
        part.box((xb + 0.45, y, fl + 0.03), (0.60, 0.07, 0.05), "Metal")
    for k in range(5):
        put(part, xb + 0.45, y0 + 3.2 + k * 0.5, fl, rng.uniform(-14, 14), lambda: Y.hung_suit(part))
    put(part, xb + 0.40, y1 - 2.0, fl, 0, lambda: X.shelf(part, 2.4, 2.1, rng))
    # o banco de transpor: de um lado se pisa com o sapato da rua; do outro, só com a bota limpa
    bx = -6.1
    span(part, bx - 0.24, bx + 0.24, y0 + 4.6, y1 - 1.6, fl + 0.42, fl + 0.48, "Oak")
    span(part, bx - 0.17, bx + 0.17, y0 + 4.7, y1 - 1.7, fl, fl + 0.42, "GlossWhite")
    span(part, bx + 0.17, bx + 0.18, y0 + 4.7, y1 - 1.7, fl + 0.16, fl + 0.24, "Livery")
    span(part, bx + 0.30, x1 - 0.3, y0 + 3.0, y1 - 0.3, fl + 0.012, fl + 0.016, "Livery2")        # o piso do lado de fora
    span(part, bx + 0.26, bx + 0.34, y0 + 3.0, y1 - 0.3, fl + 0.012, fl + 0.020, "Accent")
    for k in range(3):          # botas à espera, embaixo do banco dos armários
        for s in (-1, 1):
            car.put_ball(part, (xb + 1.62, y0 + 6.5 + k * 0.9 + s * 0.07, fl + 0.06), (0.14, 0.055, 0.055), "Body", power=0.75, seg=14)
            solid_lathe(part, [(0.055, fl + 0.05), (0.062, fl + 0.26), (0.050, fl + 0.26), (0.045, fl + 0.10)], "Body", 16, (xb + 1.57, y0 + 6.5 + k * 0.9 + s * 0.07))
    # parede do lado: o espelho de corpo inteiro e o painel com as condições da sala
    ym = y1 - 0.2
    span(part, -8.9, -7.5, ym - 0.05, ym, fl + 0.25, fl + 2.15, "Metal")
    span(part, -8.84, -7.56, ym - 0.06, ym - 0.05, fl + 0.31, fl + 2.09, "GlossSilver")
    span(part, -8.9, -7.5, ym - 0.16, ym, fl + 2.20, fl + 2.26, "LightPanel")
    for k, (slot, z) in enumerate((("Livery", 0.95), ("Livery2", 0.80))):      # cestos: o macacão usado e o descarte
        yy = y1 - 0.65
        xx = -6.0 + k * 0.75
        solid_lathe(part, [(0.24, fl), (0.28, fl + z), (0.25, fl + z), (0.22, fl + 0.05)], slot, 28, (xx, yy))
        if k == 0:
            car.put_ball(part, (xx, yy, fl + z - 0.02), (0.23, 0.23, 0.13), "Body", seg=18)
    put(part, xb + 1.0, y0 + 2.35, fl + 0.0, 0, lambda: (part.box((0, 0, 0.55), (0.45, 0.45, 1.1), "Body"), part.box((0, 0, 1.12), (0.50, 0.50, 0.05), "Metal")))
    put(part, xb + 1.0, y0 + 2.35, fl + 1.15, 0, lambda: R.monitor(part, 0.52, 0.32, "orbit", rng))
    for y in (y1 - 1.0, y0 + 4.6):
        R.rounded(part, -3.4, y, 0.35, 0.35, 0.08, fl, fl + 0.5, "Body", bevel=0.03)
        shrub(part, -3.4, y, fl + 0.45, 0.5, rng, 380)
    if modern:
        solar(part, x0 + 1.0, x1 - 1.0, y0 + 1.0, y1 - 1.0, z2 + 0.6, 8, 8, tilt=0.5)
    else:
        for k in range(3):
            R.rounded(part, x0 + 4.0 + k * 6.0, y0 + 6.0, 1.0, 1.3, 0.08, z2 + 0.4, z2 + 1.6, "Metal", bevel=0.05)


def small_garden(part):
    """O jardim, com o Mirante-1 de asas abertas sobre um pedestal."""
    rng = seeded("jardim-cargas")
    x0, x1, y0, y1 = P.solid("Jardim")
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    hole = lambda x, y: abs(y - cy) < 1.4 or math.hypot(x - cx, y - cy) < 6.0  # noqa: E731
    R.lawn(part, x0, x1, y0, y1, D, rng, density=22.0, hole=hole)
    for dx, dy in ((-11, -7.5), (-11, 7.5), (11, -7.5), (11, 7.5), (-5.5, -9), (5.5, 9), (5.5, -9), (-5.5, 9)):
        put(part, cx + dx, cy + dy, D, rng.uniform(0, 360), lambda: R.tree(part, rng, rng.uniform(5.0, 7.0), rng.uniform(2.0, 2.7)))
    for a0 in (0.0, math.pi):       # o meio-fio redondo da praça, aberto nos dois caminhos
        arc = dict(theta0=a0 + 0.24, theta1=a0 + math.pi - 0.24, offset=(cx, cy))
        for p, q in (((6.55, D), (6.55, D + 0.15)), ((6.55, D + 0.15), (5.75, D + 0.15)), ((5.75, D + 0.15), (5.75, D))):
            part.lathe([p, q], "Concrete", 96, **arc)
    solid_lathe(part, [(2.4, D), (2.4, D + 0.45), (2.2, D + 0.5), (0.0, D + 0.5)], "GlossWhite", 64, (cx, cy))
    part.lathe([(2.41, D + 0.10), (2.41, D + 0.18)], "LightPanel", 64, offset=(cx, cy))
    solid_lathe(part, [(0.55, D + 0.5), (0.30, D + 2.2), (0.60, D + 3.0), (0.0, D + 3.0)], "Metal", 48, (cx, cy))
    Y.satellite(part, Matrix.Translation((cx, cy, D + 2.95)) @ Matrix.Rotation(math.radians(35), 4, "Z"), "open")
    for k in range(6):
        a = math.radians(60 * k + 30)
        put(part, cx + 4.9 * math.cos(a), cy + 4.9 * math.sin(a), D, math.degrees(a) + 180, lambda: R.bench(part))
    for k in range(7):
        shrub(part, x0 + 2.0 + k * 4.0, y1 - 1.0, D, rng.uniform(0.45, 0.7), rng, 260)


# --- Nível 3 -------------------------------------------------------------------------------------------------------------------------

def wave(y, yc):
    """Altura do teto em ondas: um arco por linha, que desce até a galeria."""
    h, rise = P.LINE_H
    t = (y - (yc - 13.5)) / 27.0
    return D + h + 0.8 + rise * math.sin(math.pi * min(1.0, max(0.0, t)))


def production_lines(part):
    """As duas linhas sob o teto em ondas, com a galeria de visitantes no meio."""
    rng = seeded("linhas")
    x0, _, y0, y1 = P.solid("Linhas")
    x1, xb = 0.0, -40.0
    fl = D + 0.15
    h = P.LINE_H[0]
    span(part, x0, x1 + 1.5, y0, y1, D, fl, "Concrete")
    # teto: uma casca lisa por fora e as nervuras por dentro, com rasgos de luz
    for yc in P.LINES_Y:
        ys = [yc - 13.5 + 27.0 * k / 48 for k in range(49)]
        xs = [x0 - 0.5 + (x1 + 4.5 - x0 + 0.5) * k / 30 for k in range(31)]
        lip = lambda x: 1.8 * max(0.0, (x + 6.0) / 10.5) ** 2  # noqa: E731  a aba sobe na frente
        top = [[(x, y, wave(y, yc) + lip(x) * math.sin(math.pi * (y - yc + 13.5) / 27.0)) for y in ys] for x in xs]
        part.grid(top, "GlossWhite")
        part.grid([[(x, y, z - 0.55) for x, y, z in r[::-1]] for r in top], "Body")
        for j, s in ((0, -1), (-1, 1)):     # o fecho das bordas laterais
            for p, q in zip(top, top[1:]):
                a, b = p[j], q[j]
                part.quad([a, b, (b[0], b[1], b[2] - 0.55), (a[0], a[1], a[2] - 0.55)], "Livery", normal=(0, s, 0))
        edge = top[-1]
        for p, q in zip(edge, edge[1:]):
            part.quad([p, q, (q[0], q[1], q[2] - 0.55), (p[0], p[1], p[2] - 0.55)], "Livery", normal=(1, 0, 0))
        for p, q in zip(top[0], top[0][1:]):
            part.quad([p, q, (q[0], q[1], q[2] - 0.55), (p[0], p[1], p[2] - 0.55)], "Livery", normal=(-1, 0, 0))
        for k in range(9):      # nervuras e luz
            x = xb + 2.0 + k * 4.6
            pts = [(x, y, wave(y, yc) - 0.75) for y in ys[2:-2:2]]
            part.sweep(pts, [0.16] * len(pts), "Oak", sides=8)
            for s in (-1, 0, 1):
                y = yc + s * 6.5
                span(part, x + 0.9, x + 3.7, y - 0.28, y + 0.28, wave(y, yc) - 0.80, wave(y, yc) - 0.74, "LightPanel")
        for k in range(7):      # painéis solares acompanhando a onda
            for j in range(8):
                xa = x0 + 3.0 + k * 5.0
                ya = yc - 8.0 + j * 2.0
                a, b = wave(ya, yc) + 0.12, wave(ya + 1.85, yc) + 0.12
                q = [(xa, ya, a), (xa + 4.7, ya, a), (xa + 4.7, ya + 1.85, b), (xa, ya + 1.85, b)]
                part.quad(q, "Solar", normal=(0, 0, 1))
                part.quad([(u, v, w - 0.05) for u, v, w in q], "Metal", normal=(0, 0, -1))
        line(part, yc, rng, xb, x1, fl, yc == P.LINES_Y[0])
    # laterais, fundo e a espinha central
    for y, s in ((y0 + 0.2, -1), (y1 - 0.2, 1)):
        B.wall(part, (x0, y), (x1, y), fl, D + h + 0.9, (0.0, float(s)), "Body", rng)
        span(part, x0, x1, y - s * 0.4, y - s * 0.25, fl, D + h + 0.4, "Body")
        span(part, x0 + 2.0, x1 - 2.0, y + s * 0.08, y + s * 0.14, D + 13.5, D + 16.0, "Glass")
        span(part, x0, x1, y + s * 0.06, y + s * 0.12, D + h - 1.8, D + h - 0.4, "Livery")
        for k in range(27):
            part.box((x0 + 2.0 + k * (x1 - x0 - 4.0) / 26, y + s * 0.18, D + 14.75), (0.10, 0.12, 2.7), "Metal")
    for yc in P.LINES_Y:        # fundos fechados até a onda, por fora e por dentro
        for x, nx in ((x0 + 0.1, -1), (xb, 1)):
            n = 36
            for k in range(n):
                ya, yb = yc - 13.5 + 27.0 * k / n, yc - 13.5 + 27.0 * (k + 1) / n
                part.quad([(x, ya, fl), (x, yb, fl), (x, yb, wave(yb, yc) - 0.5), (x, ya, wave(ya, yc) - 0.5)], "Body", normal=(nx, 0, 0))
    gallery(part, rng, xb, x1, fl)
    R.sign(part, "INTEGRAÇÃO ORBITAL", x1 + 2.15, -61.0, D + 11.6, 0.62, "Livery", depth=0.08)


def line(part, yc, rng, xb, x1, fl, first):
    """Uma linha robotizada: encapsulamento na frente, montagem no meio e teste das asas no fundo."""
    span(part, xb, x1 - 0.3, yc - 11.6, yc + 11.6, fl, fl + 0.015, "GlossWhite")
    h = P.LINE_H[0]
    # frente aberta, com caixilhos altos
    for k in range(11):
        y = yc - 11.7 + 23.4 * k / 10
        zt = wave(y, yc) - 0.5
        part.box((x1 - 0.2, y, (fl + zt) / 2), (0.26 if k % 5 == 0 else 0.14, 0.18 if k % 5 == 0 else 0.08, zt - fl), "Body" if k % 5 == 0 else "Metal")
    for z in (fl + 0.06, fl + 5.0, fl + 11.0, fl + 17.0):
        part.box((x1 - 0.2, yc, z), (0.16, 23.4, 0.10), "Metal")
    # trilho-guia no piso, com luz
    span(part, xb + 2.0, x1 - 1.0, yc - 0.10, yc + 0.10, fl + 0.016, fl + 0.022, "LightPanel")
    for s in (-1, 1):
        span(part, xb + 2.0, x1 - 1.0, yc + s * 3.6 - 0.07, yc + s * 3.6 + 0.07, fl + 0.016, fl + 0.022, "Livery")
    # estação 1: a carenagem grande se fechando sobre o satélite
    sx = -10.5
    s = P.BIG
    solid_lathe(part, [(2.7, fl), (2.7, fl + 0.35), (2.2, fl + 0.7), (1.0, fl + 1.1), (0.95, fl + 1.6), (0.0, fl + 1.6)], "Livery", 64, (sx, yc))
    part.lathe([(2.71, fl + 0.10), (2.71, fl + 0.22)], "LightPanel", 64, offset=(sx, yc))
    Y.satellite(part, Matrix.Translation((sx, yc, fl + 1.58)) @ Matrix.Diagonal((1.40, 1.40, 1.40, 1)), "stowed")
    for half, sg in (("a", 1), ("b", -1)):
        put(part, sx, yc + sg * (3.4 if first else 4.6), fl, 0, lambda: Y.fairing_stand(part, half, s))
    for dx in (-3.4, 3.4):
        for sg in (-1, 1):
            put(part, sx + dx, yc + sg * 2.3, fl, 180 if dx > 0 else 0, lambda: X.robot_arm(part, (sg * -22, 8, 66, 40), "Accent", 1.9))
    # estação 2: o barramento cercado de braços
    sx = -22.0
    solid_lathe(part, [(2.0, fl), (2.0, fl + 0.3), (0.9, fl + 0.9), (0.0, fl + 0.9)], "Livery2", 56, (sx, yc))
    Y.satellite(part, Matrix.Translation((sx, yc, fl + 0.9)), "stowed")
    for k in range(4):
        a = math.pi / 2 * k + math.pi / 4
        put(part, sx + 3.0 * math.cos(a), yc + 3.0 * math.sin(a), fl, math.degrees(a) + 180, lambda: X.robot_arm(part, (0, 12 + 6 * (k % 2), 64, 46), "Accent", 1.6))
    # estação 3: as asas abertas no teste
    sx = -33.0
    put(part, sx, yc, fl, 0, lambda: Y.stand(part, 1.0))
    Y.satellite(part, Matrix.Translation((sx, yc, fl + 1.0)), "open")
    for sg in (-1, 1):
        part.box((sx, yc + sg * 3.0, fl + 7.4), (0.14, 4.2, 0.14), "Accent")
        for k in range(3):
            part.tube((sx, yc + sg * (2.0 + k * 1.05), fl + 4.85), (sx, yc + sg * (2.0 + k * 1.05), fl + 7.4), 0.008, "Dark", 6)
        part.box((sx - 1.5, yc + sg * 3.0, fl + 3.7), (0.14, 0.14, 7.4), "Accent")
        part.box((sx - 0.75, yc + sg * 3.0, fl + 7.4), (1.5, 0.14, 0.14), "Accent")
    part.transformed(Matrix.Translation((xb + 0.08, yc, fl + 8.6)), lambda: (span(part, -0.07, -0.01, -8.2, 8.2, -0.15, 6.15, "Dark"), R.screen(part, R.flat(), -8.0, 8.0, 0, 6.0, "map" if first else "orbit", rng, w=0.07)))
    bridge_crane(part, -15.5, yc - 12.6, yc + 12.6, D + h - 0.9, xb + 0.5, x1 - 1.0, yc + (2.0 if first else -2.0), D + h - 3.6)
    # consoles e os carrinhos autônomos
    for k in range(3):
        put(part, -4.4, yc - 10.6 + k * 1.95 if first else yc + 6.8 + k * 1.95, fl, 0, lambda: R.console(part, rng, modern=True))
    for x, dy in ((-15.0, 9.4), (-26.5, -9.4)):
        agv(part, x, yc + dy, fl, rng)


def agv(part, x, y, z, rng):
    """Carrinho autônomo, com a luz em volta e uma caixa em cima."""
    R.rounded(part, x, y, 1.0, 0.65, 0.25, z + 0.06, z + 0.36, "GlossWhite", bevel=0.06)
    R.rounded(part, x, y, 1.01, 0.66, 0.26, z + 0.17, z + 0.20, "LightPanel")
    R.rounded(part, x, y, 0.6, 0.45, 0.05, z + 0.36, z + 0.36 + rng.uniform(0.4, 0.7), rng.choice(("Livery", "Foil", "Body")), bevel=0.03)
    solid_lathe(part, [(0.09, z + 0.36), (0.09, z + 0.48), (0.0, z + 0.50)], "Dark", 18, (x + 0.8, y))


def gallery(part, rng, xb, x1, fl):
    """A galeria de visitantes entre as linhas: o saguão no térreo e a passarela alta, com bancos, plantas e maquetes."""
    yc, w = -61.0, 1.75
    z = fl + 5.2
    for s in (-1, 1):
        span(part, xb, x1 - 0.5, yc + s * w - 0.12, yc + s * w + 0.12, fl, z - 0.4, "Body")
        for k in range(9):
            part.box((xb + 2.0 + k * 4.6, yc + s * w, (z + D + P.LINE_H[0]) / 2), (0.16, 0.16, D + P.LINE_H[0] + 0.4 - z), "Body")
        rail(part, (xb + 0.5, yc + s * w, z), (x1 + 1.6, yc + s * w, z), "Metal")
        span(part, xb, x1 + 1.8, yc + s * (w + 0.12), yc + s * (w + 0.18), z - 0.42, z - 0.02, "Livery")
        span(part, xb, x1 - 0.5, yc + s * (w + 0.12), yc + s * (w + 0.15), fl + 1.0, fl + 1.2, "Livery")
    span(part, xb, x1 + 1.8, yc - w - 0.12, yc + w + 0.12, z - 0.4, z - 0.05, "Body")
    span(part, xb, x1 + 1.7, yc - w, yc + w, z - 0.05, z, "Oak")
    span(part, xb + 1.0, x1 + 1.2, yc - 0.15, yc + 0.15, z - 0.43, z - 0.40, "LightPanel")
    # frente: a torre de acesso, com o elevador panorâmico
    part.box((x1 + 0.6, yc, D + 5.0), (2.4, 3.6, 10.0), "Glass")
    for k in range(5):
        part.box((x1 + 0.6, yc, D + 0.3 + k * 2.45), (2.5, 3.7, 0.14), "Metal")
    part.box((x1 + 0.6, yc, D + 11.4), (3.0, 4.4, 2.8), "Body")
    part.box((x1 + 2.0, yc, D + 17.0), (0.25, 3.4, 8.4), "Livery")
    for k in range(6):
        x = xb + 4.0 + k * 6.0
        put(part, x, yc, z, 0, lambda: R.bench(part, 1.5))
        R.rounded(part, x + 2.4, yc, 0.3, 0.3, 0.08, z, z + 0.5, "GlossWhite", bevel=0.03)
        if k % 2:
            shrub(part, x + 2.4, yc, z + 0.45, 0.42, rng, 260)
        else:
            solid_lathe(part, [(0.08, z + 0.5), (0.08, z + 1.1), (0.05, z + 1.25), (0.0, z + 1.45)], "GlossWhite", 22, (x + 2.4, yc))
            part.lathe([(0.0805, z + 0.8), (0.0805, z + 0.9)], "Livery", 22, offset=(x + 2.4, yc))


def test_block(part):
    """Bloco de testes: a câmara acústica, com as cunhas de espuma e as cornetas, e o cilindro de vácuo térmico, as duas de porta aberta."""
    rng = seeded("testes")
    x0, _, y0, y1 = P.solid("Testes")
    x1 = 0.0
    fl = D + 0.15
    span(part, x0, x1 + 1.0, y0, y1, D, fl, "Concrete")
    # câmara acústica: um cubo de paredes grossas
    ya, yb, h, t, xb = -110.0, -93.0, 19.0, 1.6, -15.0
    for a, b, c, d in ((xb - t, x1, ya, ya + t), (xb - t, x1, yb - t, yb), (xb - t, xb, ya, yb)):
        span(part, a, b, c, d, fl, D + h - t, "Concrete")
    span(part, xb - t, x1, ya, yb, D + h - t, D + h, "Concrete")
    span(part, x1 - 0.05, x1 + 0.12, ya - 0.05, yb + 0.05, D + h - 1.3, D + h - 0.4, "Livery")
    for k in range(6):          # juntas de concretagem
        z = fl + 3.0 * (k + 1)
        for y, s in ((ya, -1), (yb, 1)):
            part.box(((xb - t + x1) / 2, y + s * 0.004, z), (x1 - xb + t, 0.02, 0.05), "Dark")
    step = 0.95
    for y, s in ((ya + t, 1), (yb - t, -1)):        # cunhas de espuma nas laterais e no fundo
        for i in range(14):
            for j in range(17):
                wedge(part, Vector((xb + 0.6 + i * step, y, fl + 0.5 + j * step)), Vector((0, s, 0)), step, (i + j) % 2)
    for i in range(14):
        for j in range(17):
            yy = ya + t + 0.7 + i * step
            if not (4.0 < j * step < 13.0 and abs(yy - (ya + yb) / 2) < 4.6):
                wedge(part, Vector((xb, yy, fl + 0.5 + j * step)), Vector((1, 0, 0)), step, (i + j) % 2)
    yc = (ya + yb) / 2
    for k, (dy, dz, rr) in enumerate(((-2.4, 10.5, 1.7), (2.4, 10.5, 1.7), (0.0, 6.6, 2.0))):      # cornetas
        prof = [(0.22 + (rr - 0.22) * (u ** 2.2), 2.6 * u) for u in (q / 16 for q in range(17))]
        part.transformed(truck.along_x(xb + 0.1, yc + dy, fl + dz), lambda: (part.lathe(prof, "Livery", 48), part.lathe([(a - 0.05, z) for a, z in reversed(prof)], "Dark", 48)))
    sx = xb + 8.0
    solid_lathe(part, [(1.9, fl), (1.9, fl + 0.5), (1.3, fl + 0.7), (0.0, fl + 0.7)], "Accent", 56, (sx, yc))
    put(part, sx, yc, fl + 0.7, 0, lambda: Y.stand(part, 0.8))
    Y.satellite(part, Matrix.Translation((sx, yc, fl + 1.5)) @ Matrix.Diagonal((1.3, 1.3, 1.3, 1)), "stowed")
    for k in range(5):          # microfones em tripés
        a = 2 * math.pi * k / 5 + 0.5
        px, py = sx + 3.6 * math.cos(a), yc + 3.6 * math.sin(a)
        for j in range(3):
            b = 2 * math.pi * j / 3
            part.tube((px + 0.5 * math.cos(b), py + 0.5 * math.sin(b), fl), (px, py, fl + 0.9), 0.015, "Dark", 8)
        part.tube((px, py, fl + 0.8), (px, py, fl + 3.2 + 0.5 * (k % 2)), 0.014, "Dark", 8)
        car.put_ball(part, (px, py, fl + 3.3 + 0.5 * (k % 2)), (0.07, 0.07, 0.09), "Dark", seg=12)
    for y in (yc - 4.5, yc + 4.5):
        span(part, xb + 2.0, x1 - 1.0, y - 0.15, y + 0.15, D + h - t - 0.08, D + h - t - 0.02, "LightPanel")
    # a porta de correr, pesada, aberta para o lado
    R.rounded(part, x1 + 0.75, ya - 4.2, 0.55, 4.6, 0.1, fl + 0.05, D + h - 2.6, "Livery2", bevel=0.05)
    for k in range(5):
        part.box((x1 + 1.32, ya - 4.2, fl + 1.6 + k * 3.2), (0.10, 8.6, 0.35), "Livery")
    span(part, x1 + 0.2, x1 + 1.3, ya - 9.0, yb, D + h - 2.6, D + h - 2.1, "Accent")
    # vácuo térmico: o cilindro deitado, com a porta aberta e as lâmpadas do Sol
    ty, tz, r, L = -118.5, fl + 5.4, 4.6, 17.0
    m = truck.along_x(-18.5, ty, tz)
    part.transformed(m, lambda: (part.lathe([(r, 0.0), (r, L)], "GlossWhite", 80), part.lathe([(r - 0.14, L), (r - 0.14, 0.0)], "Dark", 80),
                                 part.lathe([(0.0, -1.6), (r * 0.5, -1.35), (r * 0.85, -0.7), (r, 0.0)], "GlossWhite", 80), part.lathe([(r - 0.14, 0.0), (0.0, 0.0)], "Dark", 64),
                                 solid_lathe(part, [(r - 0.14, L), (r - 0.14, L + 0.25), (r + 0.35, L + 0.25), (r + 0.35, L - 0.2), (r, L - 0.2)], "Livery", 80)))
    for k in range(6):
        part.transformed(m, lambda: solid_lathe(part, [(r, 1.2 + k * 2.7), (r + 0.2, 1.2 + k * 2.7), (r + 0.2, 1.4 + k * 2.7), (r, 1.4 + k * 2.7)], "Livery2", 80))
    for x in (-16.0, -9.5, -3.5):
        for s in (-1, 1):
            part.beam((x, ty + s * 3.6, D + 0.1), (x, ty + s * 3.2, tz - 3.0), 0.5, "Livery2")
        part.box((x, ty, D + 0.3), (0.8, 8.0, 0.6), "Concrete")
    for k in range(37):         # lâmpadas que imitam o Sol, no fundo
        a, d = k * 2.39996, 0.62 * math.sqrt(k)
        part.transformed(truck.along_x(-18.35, ty + d * math.cos(a), tz + d * math.sin(a)), lambda: (solid_lathe(part, [(0.10, 0.0), (0.25, 0.22), (0.22, 0.22)], "Metal", 18), solid_lathe(part, [(0.22, 0.16), (0.0, 0.16)], "LightPanel", 16)))
    span(part, -17.0, x1 + 0.5, ty - 1.4, ty + 1.4, tz - 3.1, tz - 2.95, "Metal")
    put(part, -8.0, ty, tz - 2.95, 0, lambda: Y.stand(part, 0.6))
    Y.satellite(part, Matrix.Translation((-8.0, ty, tz - 2.35)), "stowed")
    door = Matrix.Translation((x1 + 3.3 - 1.0, ty - 5.4, tz)) @ Matrix.Rotation(math.radians(-70), 4, "Z") @ Matrix.Rotation(math.radians(90), 4, "Y")
    part.transformed(door, lambda: (part.lathe([(r, 0.0), (r * 0.85, 0.7), (r * 0.5, 1.35), (0.0, 1.6)], "GlossWhite", 72), part.lathe([(0.0, 0.0), (r, 0.0)], "Dark", 64),
                                    solid_lathe(part, [(r - 0.1, -0.15), (r + 0.3, -0.15), (r + 0.3, 0.2), (r - 0.1, 0.2)], "Livery", 72)))
    for k in range(3):
        T.vessel(part, -26.5, -121.0 + k * 4.6, 1.5, 9.5, "GlossWhite")
        pipe(part, [(-25.1, -121.0 + k * 4.6, D + 2.0), (-21.5, -121.0 + k * 4.6, D + 2.0), (-20.5, ty + (k - 1) * 2.0, tz - 1.0 + k)], 0.14, "Body")


def wedge(part, c, n, w, turn):
    """Cunha de espuma acústica, com a aresta na horizontal ou na vertical."""
    a = Vector((0, 0, 1)) if turn else n.cross(Vector((0, 0, 1)))
    b = n.cross(a)
    h = w * 0.48
    tip = c + n * 0.85
    e0, e1 = tip - a * h, tip + a * h
    p = [c - a * h - b * h, c + a * h - b * h, c + a * h + b * h, c - a * h + b * h]
    part.quad([p[0], p[1], e1, e0], "Dark", normal=n - b)
    part.quad([p[3], p[2], e1, e0], "Dark", normal=n + b)
    for q0, q1, e, s in ((p[0], p[3], e0, -1), (p[1], p[2], e1, 1)):
        part.ribbon([(q0, q1), (e, e)], "Dark")
        part.ribbon([(q1, q0), (e, e)], "Dark")


# --- Montagem por nível --------------------------------------------------------------------------------------------------------------------

def build_level(level):
    part = artlib.Part(P.asset(level))
    B.slab(part, P.footprint(level), f"cargas{level}")
    hut(part, level)
    if level == 1:
        yard1(part)
    else:
        clean_room(part, level)
        back_wall(part)
        air_plant(part, level)
        gowning(part, level)
        M.parking(part, P.solid("Vagas"), seeded("vagas-cargas"), covered=level == 3)
        small_garden(part)
        for x, y in ((13.5, -10.0), (13.5, 12.0), (46.0, -19.0), (46.0, 22.0)):
            put(part, x, y, D, 0, lambda: R.lamp_post(part, 5.5))
    if level == 2:
        Y.cargo_truck(part, 4.0, 47.0)
    if level == 3:
        production_lines(part)
        test_block(part)
        put(part, 22.0, -74.0, D, 0, lambda: Y.transporter(part, P.BIG))
        M.grove(part, P.solid("Bosque"))
        for k in range(5):
            put(part, 40.0, -58.0 + k * 4.0, D, 0, lambda: R.flag(part, 11.0, ("Livery", "Accent", "Livery2", "Accent", "Livery")[k], phase=k * 0.8))
        for x, y in ((12.0, -69.2), (32.5, -69.2), (12.0, -79.0), (32.5, -79.0)):
            truck.cone(part, x, y)
    for x, y, top in P.masts(level):
        T.mast(part, x, y, top, lights=top < 20.0)
    check_rooms(part, level)
    m = K.FBX_MIRROR_Y
    obj = part.build(mirror_y=m)
    for bay in P.bays(level):
        artlib.socket(obj, f"{P.SOCKET_PREFIX}{bay.name}", (bay.x_engines, bay.y, bay.rocket.axis_z), m)
    for name, (loc, _) in P.logo_sockets(level).items():
        artlib.socket(obj, name, loc, m)
    return obj


def check_rooms(part, level):
    """O ponto de vista de cada sala está livre, e de lá se vê o interior: olhando para −X, o raio entra pelo menos 2 m."""
    from mathutils.bvhtree import BVHTree  # noqa: PLC0415
    tree = BVHTree.FromBMesh(part.bm)
    for bay in P.bays(level):
        eye = Vector((bay.x_engines, bay.y, bay.rocket.axis_z))
        near = tree.find_nearest(eye)[3]
        deep = sorted(tree.ray_cast(eye, Vector((-1, dy, dz)).normalized())[3] or 99.0 for dy in (-0.3, -0.1, 0.1, 0.3) for dz in (-0.05, 0.15))
        print(f"N{level} vista {bay.name}: folga {near:.2f} m, profundidade {deep[len(deep) // 2]:.1f} m")
        if near < 0.3 or deep[len(deep) // 2] < 2.0:
            raise SystemExit(f"N{level}: a vista {bay.name} está encoberta")


# --- Revisão -----------------------------------------------------------------------------------------------------------------------------------

def review(objs):
    shoot = B.review_scene(objs, sun_yaw=-35.0)
    shots = {
        1: [("N1", (24.0, 25.0, 15.0), (1.0, 49.5, 1.0), 28), ("N1_tenda", (3.6, 46.2, 2.6), (-9.0, 47.2, 2.4), 22, 1.2), ("N1_satelite", (-6.0, 49.0, 2.1), (-9.6, 46.4, 2.0), 20, 1.6)],
        2: [("N2", (78.0, -50.0, 42.0), (-8.0, 12.0, 6.0), 30), ("N2_sala", (9.0, -6.5, 4.0), (-12.0, 0.6, 7.0), 18, 0.8), ("N2_satelite", (-3.6, 4.4, 3.0), (-9.6, 0.2, 3.4), 22, 1.2),
            ("N2_vestiario", (3.2, 19.0, 2.6), (-8.0, 21.0, 1.7), 20, 0.9), ("N2_fundos", (-84.0, -48.0, 34.0), (-14.0, 2.0, 7.0), 30), ("N2_comporta", (-56.0, -13.0, 5.0), (-30.0, 1.0, 9.6), 20, 0.5)],
        3: [("N3", (130.0, -128.0, 74.0), (-8.0, -36.0, 6.0), 30), ("N3_linhas", (48.0, -80.0, 9.0), (-8.0, -60.0, 10.0), 22, 0.4), ("N3_linha", (3.6, -54.5, 4.6), (-16.0, -46.0, 6.0), 18, 0.9),
            ("N3_testes", (19.0, -96.0, 7.0), (-6.0, -106.0, 7.0), 20, 0.7), ("N3_galeria", (-4.0, -61.0, 7.3), (-26.0, -56.0, 5.0), 18, 1.0), ("N3_jardim", (47.0, -12.0, 3.2), (14.0, -22.0, 5.0), 24, 0.2),
            ("N3_cima", (-5.0, -32.0, 310.0), (-5.0, -31.9, 0.0), 34)],
    }
    for o in objs:
        o.hide_render = False
        level = next(n for n in P.LEVELS if o.name == P.asset(n))
        for name, *view in shots[level]:
            shoot(OUT / f"review_payload_{name}.png", *view)
        o.hide_render = True


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    artlib.reset_scene()
    OUT.mkdir(parents=True, exist_ok=True)
    built = []
    for level in P.LEVELS:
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
