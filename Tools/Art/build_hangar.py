"""Gera o galpão de integração nos três níveis (SM_IntegrationHangar_N1, _N2 e _N3) e exporta um FBX
por nível em Intermediate/Art/.

    blender -b -P Tools/Art/build_hangar.py               # só os FBX
    blender -b -P Tools/Art/build_hangar.py -- --review   # FBX e Intermediate/Art/Imagens/revisao/base/galpao/review_hangar*.png

Cada nível é o anterior mais peças: as mesmas funções, com as mesmas sementes, montam o galpão pequeno
igual nos três. A revisão põe o Kestrel 9 deitado numa baia do galpão principal, então rode
build_kestrel9.py antes. Medidas em hangar_params.py; regras em docs/Arte/ContratoDeModelagem.md,
seção Galpão de integração.
"""

import math
import random
import sys
import zlib
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from image_paths import image_path  # noqa: E402
import artlib  # noqa: E402
import hangar_params as H  # noqa: E402
import kestrel9_params as K  # noqa: E402
import jardim  # noqa: E402
from build_kestrel9 import export  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "Intermediate" / "Art"
D = H.DECK_Z


def seeded(name):
    """Sorteio com semente fixa pelo nome: a mesma peça sai igual em todos os níveis."""
    return random.Random(zlib.crc32(name.encode()))


# --- Chapas ---------------------------------------------------------------------------------------

def wave(u):
    """Profundidade da telha trapezoidal em u (metros ao longo da onda): vale, sobe, crista, desce."""
    f = (u % H.SHEET_PITCH) / H.SHEET_PITCH
    if f < 0.08:
        return H.SHEET_DEPTH * f / 0.08
    if f < 0.32:
        return H.SHEET_DEPTH
    if f < 0.40:
        return H.SHEET_DEPTH * (0.40 - f) / 0.08
    return 0.0


def wave_samples(length, corrugated, extra=()):
    """Posições ao longo de uma chapa: os cantos de cada onda, mais as pedidas (a cumeeira)."""
    us = {0.0, length}
    if corrugated:
        n = int(length / H.SHEET_PITCH)
        for k in range(n + 1):
            for f in (0.0, 0.08, 0.32, 0.40):
                u = (k + f) * H.SHEET_PITCH
                if u < length:
                    us.add(round(u, 6))
    us.update(u for u in extra if 0.0 < u < length)
    return sorted(us)


def strip(part, cols, slot, want, panel=None):
    """Faixa de quadriláteros entre colunas [(ponto de baixo, ponto de cima, u)], com a frente virada
    para `want` (vetor ou função do ponto). UV0 em metros: u ao longo, v na altura. `panel(u)` = R."""
    mi = part.slot(slot)
    bm = part.bm
    verts = [(bm.verts.new(a), bm.verts.new(b), u, a, b) for a, b, u in cols]
    for (a0, b0, u0, pa0, pb0), (a1, b1, u1, pa1, pb1) in zip(verts, verts[1:]):
        if (pa1 - pa0).length < 1e-6 and (pb1 - pb0).length < 1e-6:
            continue
        quad = [(a0, u0, 0.0), (a1, u1, 0.0), (b1, u1, (pb1 - pa1).length), (b0, u0, (pb0 - pa0).length)]
        n = (pa1 - pa0).cross(pb0 - pa0)
        if n.length < 1e-9:
            n = (pa1 - pa0).cross(pb1 - pa0)
        w = want(pa0) if callable(want) else Vector(want)
        if n.dot(w) < 0:
            quad.reverse()
        f = bm.faces.new([v for v, _, _ in quad])
        f.material_index = mi
        f.smooth = False
        r = panel((u0 + u1) / 2) if panel else 0.0
        for loop, (_, u, v) in zip(f.loops, quad):
            loop[part.uv].uv = (u, v + pa0.z)
            loop[part.color] = (r, 0.0, 0.0, 1.0)


def wall(part, a, b, zb, zt, out, slot, rng=None, corrugated=True, inset=0.0, extra=()):
    """Parede vertical de a até b (pontos em planta), de zb(u) até zt(u), virada para `out` (em planta).
    Telha trapezoidal para fora quando `corrugated`; `inset` empurra a chapa para dentro (o forro)."""
    a, b = Vector((*a, 0.0)), Vector((*b, 0.0))
    length = (b - a).length
    d = (b - a) / length
    o = Vector((*out, 0.0)).normalized()
    zb_ = zb if callable(zb) else (lambda u, z=zb: z)
    zt_ = zt if callable(zt) else (lambda u, z=zt: z)
    cols = []
    for u in wave_samples(length, corrugated, extra):
        p = a + d * u + o * ((wave(u) if corrugated else 0.0) - inset)
        lo, hi = zb_(u), zt_(u)
        if hi - lo < 1e-4:
            hi = lo + 1e-4
        cols.append((Vector((p.x, p.y, lo)), Vector((p.x, p.y, hi)), u))
    sheets = [rng.random() for _ in range(int(length) + 2)] if rng else None
    strip(part, cols, slot, o, (lambda u: sheets[int(u)]) if sheets else None)


def roof_z(h, y):
    """Altura do telhado (a face de cima da onda, no vale) em y, sem o beiral."""
    return h.eave + (h.ridge - h.eave) * (1.0 - abs(y - h.yc) / (h.width / 2))


# --- Galpão ---------------------------------------------------------------------------------------

OVERHANG = 0.6        # beiral nas laterais
VERGE = 0.4           # beiral nas fachadas
CURB = 0.5            # mureta de concreto na base das paredes
DADO = 3.15           # rodapé de telha na cor secundária, até 3 m acima do piso


def side_walls(part, h, rng):
    """As laterais (−Y e +Y) de um galpão: mureta, faixa de baixo com as portas, janelas, faixa de cima
    com a pintura. A fábrica (build_factory.py) usa as mesmas."""
    zw0, zw1 = h.windows
    for side, y in ((-1, h.y0), (+1, h.y1)):
        out = (0.0, float(side))
        doors = sorted(x for x, s in h.side_doors if s == side)
        cuts = [(x - 0.7, x + 0.7) for x in doors]
        edges = [h.x0] + [c for cut in cuts for c in cut] + [h.x1]
        for xa, xb in zip(edges[::2], edges[1::2]):
            wall(part, (xa, y), (xb, y), D, DADO, out, "Livery2", rng)
        for xa, xb in cuts:
            wall(part, (xa, y), (xb, y), D + 2.6, DADO, out, "Livery2", rng)
            door_detail(part, (xa + xb) / 2, y, side, "y")
        wall(part, (h.x0, y), (h.x1, y), DADO, zw0, out, "Body", rng)
        wall(part, (h.x0, y), (h.x1, y), zw1, h.eave, out, "Body", rng)
        # janelas altas: vidro, montantes nos pórticos, peitoril e verga
        g = y + side * 0.01
        part.quad([(h.x0 + 0.5, g, zw0), (h.x1 - 0.5, g, zw0), (h.x1 - 0.5, g, zw1), (h.x0 + 0.5, g, zw1)],
                  "Glass", normal=(0, side, 0))
        gi = y - side * H.LINER_GAP
        part.quad([(h.x0 + 0.5, gi, zw0), (h.x1 - 0.5, gi, zw0), (h.x1 - 0.5, gi, zw1), (h.x0 + 0.5, gi, zw1)],
                  "Glass", normal=(0, -side, 0))
        for x in frames(h):
            part.box((x, y + side * 0.05, (zw0 + zw1) / 2), (0.18, 0.14, zw1 - zw0), "Metal")
        for z in (zw0, zw1):
            part.box(((h.x0 + h.x1) / 2, y + side * 0.07, z), (h.x1 - h.x0 - 0.6, 0.18, 0.12), "Metal")
        # faixa da empresa sob o beiral
        yb = y + side * (H.SHEET_DEPTH + 0.02)
        z0, z1 = h.eave - 2.6, h.eave - 0.8
        part.quad([(h.x0 + 0.3, yb, z0), (h.x1 - 0.3, yb, z0), (h.x1 - 0.3, yb, z1), (h.x0 + 0.3, yb, z1)],
                  "Livery", normal=(0, side, 0))
        part.box(((h.x0 + h.x1) / 2, y + side * 0.15, D + CURB / 2), (h.x1 - h.x0 + 0.3, 0.30, CURB), "Concrete")


def side_liner(part, h):
    """O forro por dentro das laterais, para quem olha pelo portão."""
    zw0, zw1 = h.windows
    for side, y in ((-1, h.y0), (+1, h.y1)):
        inn = (0.0, float(-side))
        wall(part, (h.x0, y), (h.x1, y), D, zw0, inn, "Body", corrugated=False, inset=-H.LINER_GAP)
        wall(part, (h.x0, y), (h.x1, y), zw1, h.eave, inn, "Body", corrugated=False, inset=-H.LINER_GAP)


def hall_walls(part, h, rng):
    hw = h.door_w / 2
    gable = lambda y: roof_z(h, y)  # noqa: E731

    side_walls(part, h, rng)
    for side, y in ((-1, h.y0), (+1, h.y1)):
        # calha e descidas de água
        yg = y + side * (OVERHANG - 0.1)
        zg = roof_z(h, h.y0) - OVERHANG * (h.ridge - h.eave) / (h.width / 2) - 0.15
        part.box(((h.x0 + h.x1) / 2, yg, zg), (h.x1 - h.x0 + 2 * VERGE, 0.30, 0.25), "Metal")
        for x in frames(h)[1:-1:2]:
            part.tube((x + 0.5, y + side * 0.25, D + 0.2), (x + 0.5, y + side * 0.25, zg), 0.08, "Metal", 10)
            part.box((x + 0.5, (y + yg) / 2, zg), (0.16, abs(yg - y), 0.16), "Metal")

    # fundos (−X): oitão inteiro
    wall(part, (h.x0, h.y0), (h.x0, h.y1), D, DADO, (-1.0, 0.0), "Livery2", rng)
    wall(part, (h.x0, h.y0), (h.x0, h.y1), DADO, lambda u: gable(h.y0 + u), (-1.0, 0.0), "Body", rng, extra=(h.yc - h.y0,))
    part.box((h.x0 - 0.15, h.yc, D + CURB / 2), (0.30, h.width + 0.3, CURB), "Concrete")

    # frente (+X): o portão, com o oitão em volta
    yl, yr = h.yc - hw, h.yc + hw
    wall(part, (h.x1, h.y0), (h.x1, yl), D, DADO, (1.0, 0.0), "Livery2", rng)
    wall(part, (h.x1, h.y0), (h.x1, yl), DADO, lambda u: gable(h.y0 + u), (1.0, 0.0), "Body", rng)
    wall(part, (h.x1, yl), (h.x1, yr), D + h.door_h, lambda u: gable(yl + u), (1.0, 0.0), "Body", rng,
         extra=(hw,))
    wall(part, (h.x1, yr), (h.x1, h.y1), D, DADO, (1.0, 0.0), "Livery2", rng)
    wall(part, (h.x1, yr), (h.x1, h.y1), DADO, lambda u: gable(yr + u), (1.0, 0.0), "Body", rng)
    for ya, yb in ((h.y0, yl), (yr, h.y1)):
        part.box((h.x1 + 0.15, (ya + yb) / 2, D + CURB / 2), (0.30, yb - ya, CURB), "Concrete")
    # moldura do vão na cor secundária
    t = 0.7
    for y in (yl - t / 2, yr + t / 2):
        part.box((h.x1 + 0.12, y, D + h.door_h / 2), (0.24, t, h.door_h), "Livery2")
    part.box((h.x1 + 0.12, h.yc, D + h.door_h + t / 2), (0.24, h.door_w + 2 * t, t), "Livery2")

    # forro por dentro: as faces de dentro das paredes, para quem olha pelo portão
    g = H.LINER_GAP
    side_liner(part, h)
    lin = lambda y: roof_z(h, y) - 0.25  # noqa: E731
    wall(part, (h.x0, h.y0), (h.x0, h.y1), D, lambda u: lin(h.y0 + u), (1.0, 0.0), "Body", corrugated=False, inset=-g,
         extra=(h.yc - h.y0,))
    wall(part, (h.x1, h.y0), (h.x1, yl), D, lambda u: lin(h.y0 + u), (-1.0, 0.0), "Body", corrugated=False, inset=-g)
    wall(part, (h.x1, yl), (h.x1, yr), D + h.door_h + 0.9, lambda u: lin(yl + u), (-1.0, 0.0), "Body",
         corrugated=False, inset=-g, extra=(hw,))
    wall(part, (h.x1, yr), (h.x1, h.y1), D, lambda u: lin(yr + u), (-1.0, 0.0), "Body", corrugated=False, inset=-g)
    # o vão do portão: as espessuras da parede (do forro até a telha)
    for y, s in ((yl, 1), (yr, -1)):
        part.quad([(h.x1 - g, y, D), (h.x1 + 0.02, y, D), (h.x1 + 0.02, y, D + h.door_h), (h.x1 - g, y, D + h.door_h)],
                  "Body", normal=(0, s, 0))
    part.quad([(h.x1 - g, yl, D + h.door_h), (h.x1 + 0.02, yl, D + h.door_h), (h.x1 + 0.02, yr, D + h.door_h),
               (h.x1 - g, yr, D + h.door_h)], "Body", normal=(0, 0, -1))


def door_detail(part, x, y, side, _axis):
    """Porta de pessoal: folha recuada, soleira, marquise e luminária."""
    part.box((x, y - side * 0.02, D + 1.25), (1.2, 0.06, 2.5), "Dark")
    part.box((x, y + side * 0.05, D + 2.55), (1.5, 0.12, 0.12), "Metal")
    part.box((x, y + side * 0.55, D + 2.95), (1.9, 1.1, 0.10), "Livery2")
    part.box((x, y + side * 0.12, D + 3.25), (0.30, 0.18, 0.22), "Dark")
    part.box((x, y + side * 0.7, D + 0.06), (1.8, 1.4, 0.12), "Concrete")


def hall_roof(part, h, rng):
    """Duas águas de telha trapezoidal, com as ondas descendo do topo para o beiral; forro, cumeeira,
    rufos das fachadas, faixas de telha translúcida e ventiladores na cumeeira."""
    half = h.width / 2
    slope = (h.ridge - h.eave) / half
    cosa = 1.0 / math.sqrt(1.0 + slope * slope)
    xa, xb = h.x0 - VERGE, h.x1 + VERGE
    sheets = [rng.random() for _ in range(int(xb - xa) + 2)]
    for side in (-1, 1):
        n = Vector((0.0, side * slope * cosa, cosa))
        ye = h.yc + side * (half + OVERHANG)
        ze = h.eave - OVERHANG * slope
        cols = []
        for u in wave_samples(xb - xa, True):
            off = n * wave(u)
            cols.append((Vector((xa + u, ye, ze)) + off, Vector((xa + u, h.yc, h.ridge)) + off, u))
        strip(part, cols, "Body", n, lambda u: sheets[int(u)])
        # forro de baixo
        yi = h.yc + side * (half - H.LINER_GAP)
        part.quad([(h.x0, yi, roof_z(h, yi) - 0.25), (h.x1, yi, roof_z(h, yi) - 0.25),
                   (h.x1, h.yc, h.ridge - 0.25), (h.x0, h.yc, h.ridge - 0.25)], "Body", normal=-n)
        # faixas translúcidas, uma a cada dois pórticos, fora do lugar do logotipo (água −Y)
        mid = (h.x0 + h.x1) / 2
        for x in frames(h)[1:-1:2]:
            if side < 0 and h.level >= 2 and abs(x - mid) < 0.22 * (h.x1 - h.x0):
                continue
            t0, t1 = 0.15, 0.85
            p = lambda t, dx: Vector((x + dx, h.yc + side * half * (1 - t), roof_z(h, h.yc + side * half * (1 - t)))) \
                + n * (H.SHEET_DEPTH + 0.01)  # noqa: E731
            part.quad([p(t0, -0.6), p(t0, 0.6), p(t1, 0.6), p(t1, -0.6)], "Glass", normal=n)
        # rufo da fachada (testeira) nas duas pontas
        for x in (xa, xb):
            a = Vector((x, ye, ze + 0.1))
            b = Vector((x, h.yc, h.ridge + 0.1))
            part.beam(a, b, 0.25, "Livery2", height=0.45, up=tuple(n))
    part.box(((xa + xb) / 2, h.yc, h.ridge + 0.12), (xb - xa, 0.9, 0.18), "Metal")
    for x in frames(h)[1:-1:2]:
        part.box((x, h.yc, h.ridge + 0.55), (2.4, 1.6, 0.7), "Metal")
        part.box((x, h.yc, h.ridge + 0.95), (2.8, 2.0, 0.10), "Metal")


def frames(h):
    n = max(1, round((h.x1 - h.x0) / h.frame))
    return [h.x0 + (h.x1 - h.x0) * k / n for k in range(n + 1)]


def column_y(h):
    return h.y0 + H.LINER_GAP + 0.55, h.y1 - H.LINER_GAP - 0.55


def runway_y(h):
    c0, c1 = column_y(h)
    return c0 + 0.85, c1 - 0.85


def hall_structure(part, h):
    """Pórticos de aço: pilares, vigas do telhado, terças, contraventos e a viga do portão."""
    c0, c1 = column_y(h)
    top = lambda y: roof_z(h, y) - 0.25 - 0.45  # noqa: E731
    xs = frames(h)
    for i, x in enumerate(xs):
        x = min(max(x, h.x0 + H.LINER_GAP + 0.3), h.x1 - H.LINER_GAP - 0.3)
        for y in (c0, c1):
            part.box((x, y, (D + top(y)) / 2), (0.40, 0.80, top(y) - D), "Body")
            part.box((x, y, D + 0.05), (0.9, 1.2, 0.1), "Concrete")
        part.beam((x, c0, top(c0)), (x, h.yc, top(h.yc)), 0.35, "Body", height=0.9)
        part.beam((x, h.yc, top(h.yc)), (x, c1, top(c1)), 0.35, "Body", height=0.9)
        if 0 < i < len(xs) - 1 and i % 3 == 1:
            # contravento em X no vão do pórtico, nas paredes laterais
            xn = min(xs[i + 1], h.x1 - H.LINER_GAP - 0.3)   # sem furar a fachada
            for y in (c0, c1):
                part.beam((x, y, D + 1.0), (xn, y, top(y) - 1.0), 0.12, "Metal")
                part.beam((xn, y, D + 1.0), (x, y, top(y) - 1.0), 0.12, "Metal")
    # terças ao longo do galpão, sob o forro
    for t in (0.2, 0.45, 0.7, 0.95):
        for side in (-1, 1):
            y = h.yc + side * (h.width / 2 - H.LINER_GAP) * (1 - t)
            part.box(((h.x0 + h.x1) / 2, y, roof_z(h, y) - 0.25 - 0.15), (h.x1 - h.x0 - 0.6, 0.15, 0.30), "Metal")
    # viga do portão por dentro e os pilares do vão
    hw = h.door_w / 2
    part.box((h.x1 - H.LINER_GAP - 0.6, h.yc, D + h.door_h + 0.75), (1.0, h.door_w + 1.6, 1.5), "Body")
    for y in (h.yc - hw - 0.4, h.yc + hw + 0.4):
        part.box((h.x1 - H.LINER_GAP - 0.6, y, D + h.door_h / 2), (0.8, 0.8, h.door_h), "Body")


def hall_crane(part, h, hook_z):
    """Ponte rolante: viga de rolamento nos pilares, duas vigas-caixão, cabeceiras, carro e gancho."""
    if not h.crane_z:
        return
    r0, r1 = runway_y(h)
    c0, c1 = column_y(h)
    zc = h.crane_z
    for y, cy in ((r0, c0), (r1, c1)):
        part.box(((h.x0 + h.x1) / 2, y, zc - 0.12 - 0.6), (h.x1 - h.x0 - 1.0, 0.55, 1.2), "Body")
        part.box(((h.x0 + h.x1) / 2, y, zc - 0.06), (h.x1 - h.x0 - 1.0, 0.12, 0.12), "Metal")
        for x in frames(h)[1:-1]:
            part.box((x, (y + cy) / 2, zc - 1.6), (0.40, abs(y - cy) + 0.3, 1.1), "Body")
    x = h.crane_x
    span = r1 - r0
    for y in (r0, r1):
        part.box((x, y, zc + 0.55), (6.5, 0.9, 1.0), "Accent")
        for dx in (-2.6, 2.6):
            part.tube((x + dx, y - 0.3, zc + 0.35), (x + dx, y + 0.3, zc + 0.35), 0.35, "Dark", 16, caps=True)
    for dx in (-1.5, 1.5):
        part.box((x + dx, (r0 + r1) / 2, zc + 1.2), (0.9, span - 1.0, 1.9), "Accent")
        part.box((x + dx, (r0 + r1) / 2, zc + 2.2), (1.3, span - 1.0, 0.1), "Metal")  # passarela
    yt = h.yc
    part.box((x, yt, zc + 2.85), (4.2, 3.6, 1.2), "Accent")
    part.tube((x, yt - 1.4, zc + 2.6), (x, yt + 1.4, zc + 2.6), 0.55, "Metal", 20, caps=True)
    part.box((x - 1.6, yt + 1.2, zc + 3.7), (0.9, 1.0, 0.7), "Dark")
    for dx in (-0.35, 0.35):
        for dy in (-0.35, 0.35):
            part.tube((x + dx, yt + dy, zc + 0.2), (x + dx, yt + dy, hook_z + 0.8), 0.025, "Metal", 6)
    part.box((x, yt, hook_z + 0.5), (1.1, 1.3, 1.0), "Accent")
    part.box((x, yt, hook_z + 0.5), (0.4, 1.32, 0.3), "Dark")
    part.lathe([(0.0, hook_z - 0.9), (0.18, hook_z - 0.85), (0.22, hook_z - 0.3), (0.12, hook_z), (0.0, hook_z)],
               "Metal", 16, offset=(x, yt))


def hall_door(part, h):
    """Portas de correr: viga de rolamento na frente da fachada, as folhas estacionadas dos dois lados
    do vão e os pilares de apoio, quando as folhas passam da largura do galpão."""
    hw = h.door_w / 2
    lw = hw / H.DOOR_LEAVES + 0.3
    z_top = D + h.door_h
    ya, yb = h.yc - hw - lw - 0.3, h.yc + hw + lw + 0.3
    depth = H.DOOR_RAIL_DEPTH
    part.box((h.x1 + depth / 2 + 0.05, (ya + yb) / 2, z_top + 0.45), (depth, yb - ya, 0.9), "Livery2")
    for y in (ya + 0.3, yb - 0.3):
        if y < h.y0 - 0.2 or y > h.y1 + 0.2:
            part.box((h.x1 + depth / 2 + 0.05, y, (D + z_top) / 2), (0.6, 0.6, h.door_h), "Body")
            part.box((h.x1 + depth / 2 + 0.05, y, D + 0.1), (1.2, 1.2, 0.2), "Concrete")
    for side in (-1, 1):
        for k in range(H.DOOR_LEAVES):
            x = h.x1 + 0.35 + k * H.DOOR_LEAF_GAP
            y = h.yc + side * (hw + lw / 2)
            part.box((x, y, D + 0.08 + (h.door_h - 0.2) / 2), (0.30, lw, h.door_h - 0.2), "Livery")
            # nervuras horizontais e as bordas na cor de destaque, na face de fora
            for z in [D + 1.2 * i for i in range(1, int(h.door_h / 1.2))]:
                part.box((x + 0.17, y, z), (0.05, lw - 0.1, 0.10), "Livery")
            for e in (-1, 1):
                part.box((x + 0.17, y + e * (lw / 2 - 0.12), D + h.door_h / 2), (0.05, 0.24, h.door_h - 0.25), "Accent")
    # trilho no chão, de ponta a ponta
    part.box((h.x1 + 0.6, (ya + yb) / 2, D + 0.01), (0.9, yb - ya, 0.04), "Metal")


def bay_floor(part, h, bay, rng):
    """Trilhos, berço (um carro sobre os trilhos, com selas para o casco) e as faixas do piso."""
    rk = bay.rocket
    x_end = bay.x_engines - rk.length
    # trilhos: do fundo do galpão até a ponta do pátio, embutidos no piso
    for s in (-1, 1):
        y = bay.y + s * bay.gauge / 2
        part.box(((h.x0 + 2.0 + H.FRONT_APRON) / 2, y, D + 0.005), (H.FRONT_APRON - h.x0 - 2.0, 0.40, 0.03), "Metal")
        part.box(((h.x0 + 2.0 + H.FRONT_APRON) / 2, y, D + 0.06), (H.FRONT_APRON - h.x0 - 2.0, 0.08, 0.10), "Metal")
    # faixas no piso em volta da baia, na cor de destaque
    m = rk.half_width + 2.6
    xa, xb = x_end - 3.0, bay.x_engines + 3.0
    for y in (bay.y - m, bay.y + m):
        part.quad([(xa, y - 0.08, D + 0.004), (xb, y - 0.08, D + 0.004), (xb, y + 0.08, D + 0.004),
                   (xa, y + 0.08, D + 0.004)], "Accent", normal=(0, 0, 1))
    for x in (xa, xb):
        part.quad([(x - 0.08, bay.y - m, D + 0.004), (x + 0.08, bay.y - m, D + 0.004),
                   (x + 0.08, bay.y + m, D + 0.004), (x - 0.08, bay.y + m, D + 0.004)], "Accent", normal=(0, 0, 1))

    # carro do berço: duas longarinas sobre os trilhos, rodas, travessas e selas
    frame_top = rk.axis_z - rk.radius - 0.6
    fh = frame_top - (D + 0.18)
    x0c, x1c = x_end - 1.0, bay.x_engines + 1.5
    for s in (-1, 1):
        y = bay.y + s * bay.gauge / 2
        part.box(((x0c + x1c) / 2, y, D + 0.18 + fh / 2), (x1c - x0c, 0.7, fh), "Body")
        for x in [x0c + 1.5 + i * 6.0 for i in range(int((x1c - x0c - 3.0) / 6.0) + 1)]:
            part.box((x, y, D + 0.25), (2.2, 0.9, 0.35), "Dark")
            for dx in (-0.7, 0.7):
                part.tube((x + dx, y - 0.5, D + 0.32), (x + dx, y + 0.5, D + 0.32), 0.30, "Metal", 14, caps=True)
    n = max(3, round(rk.length / 10.0))
    for i in range(n + 1):
        x = bay.x_engines - 2.0 - (rk.length - 5.0) * i / n
        width = max(bay.gauge, 2 * rk.half_width) + 1.0
        part.box((x, bay.y, frame_top - 0.25), (0.8, width, 0.5), "Body")
        for off in rk.core_offsets():
            saddle(part, x, bay.y + off, rk, frame_top)
    # para-choques e engate na frente do carro
    part.box((x1c + 0.2, bay.y, D + 0.18 + fh / 2), (0.4, bay.gauge + 0.7, fh), "Accent")


def saddle(part, x, y, rk, frame_top):
    """Sela em arco sob o casco, com 2 cm de folga e um coxim escuro, sobre um pedestal."""
    r0, r1 = rk.radius + 0.02, rk.radius + 0.30
    zc = rk.axis_z
    a0, a1 = math.radians(215), math.radians(325)
    profile = [(r0, -0.25), (r1, -0.25), (r1, 0.25), (r0, 0.25), (r0, -0.25)]
    rot = Matrix.Translation((x, y, zc)) @ Matrix.Rotation(math.radians(90), 4, "Y") @ Matrix.Rotation(math.radians(90), 4, "Z")
    # o torno gira em volta do Z local; Z local vira X (o eixo do foguete)
    part.transformed(rot, lambda: part.lathe(profile, "Body", 48, theta0=a0, theta1=a1, smooth=False))
    bottom = zc - r1 * math.sin(math.radians(90))
    part.box((x, y, (frame_top + bottom + 0.15) / 2), (0.5, rk.radius * 0.9, bottom + 0.15 - frame_top), "Body")


def bay_platforms(part, h, bay):
    """Plataformas de trabalho dos dois lados do foguete, com guarda-corpo e escada na ponta."""
    rk = bay.rocket
    z = rk.axis_z - 0.6
    x0, x1 = bay.x_engines - rk.length + 2.0, bay.x_engines - 3.0
    for s in (-1, 1):
        yi = bay.y + s * (rk.half_width + 0.5)
        yo = yi + s * 1.6
        yc = (yi + yo) / 2
        part.box(((x0 + x1) / 2, yc, z - 0.05), (x1 - x0, 1.6, 0.10), "Metal")
        part.box(((x0 + x1) / 2, yc, z - 0.25), (x1 - x0, 1.6, 0.30), "Body")
        n = max(2, round((x1 - x0) / 4.0))
        for i in range(n + 1):
            x = x0 + (x1 - x0) * i / n
            for y in (yi + s * 0.1, yo - s * 0.1):
                part.box((x, y, (D + z - 0.4) / 2), (0.16, 0.16, z - 0.4 - D), "Body")
            part.tube((x, yo, z), (x, yo, z + 1.1), 0.03, "Accent", 8)
        for zz in (0.55, 1.1):
            part.tube((x0, yo, z + zz), (x1, yo, z + zz), 0.03, "Accent", 8)
        part.box(((x0 + x1) / 2, yi, z + 0.07), (x1 - x0, 0.04, 0.14), "Accent")
        # escada no fim do lado dos motores, descendo em +X
        steps = max(3, round((z - D) / 0.18))
        run = steps * 0.26
        for k in range(steps):
            zz = z - (k + 1) * (z - D) / steps
            part.box((x1 + 0.13 + k * 0.26, yc, zz), (0.26, 1.0, 0.05), "Metal")
        for y in (yc - 0.55, yc + 0.55):
            part.beam((x1, y, z), (x1 + run, y, D), 0.06, "Body", height=0.25)
            part.beam((x1, y, z + 1.0), (x1 + run, y, D + 1.0), 0.04, "Accent")


# --- Bloco de apoio, passarela e pátio ------------------------------------------------------------

def block(part, b, attached, rng):
    """Prédio de apoio: chapa na cor secundária, janelas em fita por andar, faixa de laje, platibanda,
    aparelhos de ar no teto e a entrada com marquise."""
    top = D + b.floors * b.floor_h
    part.box(((b.x0 + b.x1) / 2, (b.y0 + b.y1) / 2, (D + top) / 2), (b.x1 - b.x0, b.y1 - b.y0, top - D), "Livery2")
    part.box(((b.x0 + b.x1) / 2, (b.y0 + b.y1) / 2, top + 0.6), (b.x1 - b.x0, b.y1 - b.y0, 1.2), "Body")
    part.box(((b.x0 + b.x1) / 2, (b.y0 + b.y1) / 2, top + 1.21), (b.x1 - b.x0 - 0.6, b.y1 - b.y0 - 0.6, 0.02), "Concrete")
    sides = {"-X": ((b.x0, b.y1), (b.x0, b.y0), (-1, 0)), "+X": ((b.x1, b.y0), (b.x1, b.y1), (1, 0)),
             "-Y": ((b.x0, b.y0), (b.x1, b.y0), (0, -1)), "+Y": ((b.x1, b.y1), (b.x0, b.y1), (0, 1))}
    for name, (a, c, (ox, oy)) in sides.items():
        if name in attached:
            continue
        a, c = Vector((*a, 0)), Vector((*c, 0))
        o = Vector((ox, oy, 0)) * 0.03
        length = (c - a).length
        d = (c - a) / length
        for f in range(b.floors):
            z0 = D + f * b.floor_h + 1.0
            z1 = z0 + 2.1
            p0, p1 = a + d * 0.8 + o, c - d * 0.8 + o
            part.quad([(p0.x, p0.y, z0), (p1.x, p1.y, z0), (p1.x, p1.y, z1), (p0.x, p0.y, z1)], "Glass",
                      normal=(ox, oy, 0))
            for k in range(int((length - 1.6) / 1.5) + 1):
                p = a + d * (0.8 + k * 1.5) + o * 2
                part.box((p.x, p.y, (z0 + z1) / 2), (0.08 if ox == 0 else 0.10, 0.10 if ox == 0 else 0.08, z1 - z0), "Metal")
            pm = (a + c) / 2 + o * 4
            zl = D + f * b.floor_h
            if f:
                part.box((pm.x, pm.y, zl), (length if ox == 0 else 0.25, 0.25 if ox == 0 else length, 0.35), "Concrete")
    # entrada: na face livre mais comprida
    free = [s for s in sides if s not in attached]
    name = max(free, key=lambda s: (sides[s][1][0] - sides[s][0][0]) ** 2 + (sides[s][1][1] - sides[s][0][1]) ** 2)
    a, c, (ox, oy) = sides[name]
    mx, my = (a[0] + c[0]) / 2, (a[1] + c[1]) / 2
    along = (1, 0) if ox == 0 else (0, 1)
    part.box((mx + ox * 1.6, my + oy * 1.6, D + 3.3), (3.2 if ox else 6.0, 6.0 if ox else 3.2, 0.25), "Livery")
    for s in (-1, 1):
        part.tube((mx + ox * 3.0 + along[0] * s * 2.7, my + oy * 3.0 + along[1] * s * 2.7, D),
                  (mx + ox * 3.0 + along[0] * s * 2.7, my + oy * 3.0 + along[1] * s * 2.7, D + 3.2), 0.1, "Metal", 10)
    q = [(mx + ox * 0.05 + along[0] * s * 1.6, my + oy * 0.05 + along[1] * s * 1.6) for s in (-1, 1)]
    part.quad([(*q[0], D), (*q[1], D), (*q[1], D + 2.7), (*q[0], D + 2.7)], "Glass", normal=(ox, oy, 0))
    part.box((mx + ox * 1.5, my + oy * 1.5, D + 0.07), (3.0 if ox else 6.4, 6.4 if ox else 3.0, 0.14), "Concrete")
    # ar-condicionado no teto
    for i in range(max(2, int((b.x1 - b.x0) * (b.y1 - b.y0) / 120))):
        x = rng.uniform(b.x0 + 2.0, b.x1 - 2.0)
        y = rng.uniform(b.y0 + 2.0, b.y1 - 2.0)
        part.box((x, y, top + 0.55), (1.8, 1.1, 1.1), "Metal")
        part.lathe([(0.42, top + 1.11), (0.0, top + 1.11)], "Dark", 16, offset=(x, y))


def attached_sides(b, halls):
    """As faces do bloco encostadas num galpão, que ficam sem janelas."""
    out = set()
    for h in halls:
        if abs(b.x1 - h.x0) < 1e-6 and b.y0 >= h.y0 - 1e-6 and b.y1 <= h.y1 + 1e-6:
            out.add("+X")
        if abs(b.y0 - h.y1) < 1e-6:
            out.add("-Y")
        if abs(b.y1 - h.y0) < 1e-6:
            out.add("+Y")
    return out


def walkway(part):
    w = H.WALKWAY
    x, hw, y0, y1, z = w["x"], w["width"] / 2, w["y0"], w["y1"], D + w["z"]
    part.box((x, (y0 + y1) / 2, z - 0.2), (2 * hw, y1 - y0, 0.4), "Concrete")
    part.box((x, (y0 + y1) / 2, z + 3.2), (2 * hw + 0.4, y1 - y0, 0.4), "Livery2")
    for s in (-1, 1):
        part.quad([(x + s * hw, y0, z), (x + s * hw, y1, z), (x + s * hw, y1, z + 3.0), (x + s * hw, y0, z + 3.0)],
                  "Glass", normal=(s, 0, 0))
        part.box((x + s * hw, (y0 + y1) / 2, z + 1.0), (0.1, y1 - y0, 0.08), "Metal")
    part.box((x, (y0 + y1) / 2, D + (z - 0.4 - D) / 2), (1.0, 1.0, z - 0.4 - D), "Concrete")


def slab(part, footprint, seed):
    """Laje de concreto em placas, sob os galpões e no pátio da frente, com talude 1:1 em volta."""
    x0, x1, y0, y1 = footprint
    t = H.SLAB_TILE
    nx, ny = math.ceil((x1 - x0) / t), math.ceil((y1 - y0) / t)
    tiles = seeded(seed)
    for i in range(nx):
        for j in range(ny):
            a, b = x0 + i * t, min(x0 + (i + 1) * t, x1)
            c, d = y0 + j * t, min(y0 + (j + 1) * t, y1)
            part.quad([(a, c, D), (b, c, D), (b, d, D), (a, d, D)], "Concrete", normal=(0, 0, 1),
                      panel=tiles.random())
    s = D + H.SKIRT_DEPTH
    zb = -H.SKIRT_DEPTH
    top = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    bot = [(x0 - s, y0 - s), (x1 + s, y0 - s), (x1 + s, y1 + s), (x0 - s, y1 + s)]
    for k in range(4):
        a, b = top[k], top[(k + 1) % 4]
        c, d = bot[(k + 1) % 4], bot[k]
        mid = Vector((((a[0] + b[0]) / 2) - (x0 + x1) / 2, ((a[1] + b[1]) / 2) - (y0 + y1) / 2, 0)).normalized()
        part.quad([(*a, D), (*b, D), (*c, zb), (*d, zb)], "Concrete", normal=(mid.x, mid.y, 1.0))


# --- Montagem por nível ---------------------------------------------------------------------------

def build_level(level):
    """Cada nível é outra geração: hangar_n1.py (a tenda), hangar_n2.py (os galpões de aço, com as funções deste arquivo) e hangar_n3.py (as cascas
    brancas). As funções daqui também servem à fábrica e a outras construções."""
    import hangar_n1, hangar_n2, hangar_n3  # noqa: E401, PLC0415
    part = artlib.Part(H.asset(level))
    {1: hangar_n1, 2: hangar_n2, 3: hangar_n3}[level].build(part)
    check_fit(H.halls(level))
    check_exit(part, H.bays(level), level)
    check_clearance(part, H.bays(level), level)
    m = K.FBX_MIRROR_Y
    obj = part.build(mirror_y=m)
    for bay in H.bays(level):
        artlib.socket(obj, f"Bay_{bay.name}", (bay.x_engines, bay.y, bay.rocket.axis_z), m)
    for name, (loc, _) in H.logo_sockets(level).items():
        artlib.socket(obj, name, loc, m)
    return obj


# --- Verificação no Blender -----------------------------------------------------------------------

def check_fit(halls):
    """O foguete de cada baia cabe no galpão e passa pelo portão."""
    for h in halls:
        for bay in h.bays:
            rk = bay.rocket
            lo, hi = bay.y - rk.half_width, bay.y + rk.half_width
            assert h.yc - h.door_w / 2 + 1.0 <= lo and hi <= h.yc + h.door_w / 2 - 1.0, f"baia {bay.name} fora do portão"
            assert rk.axis_z + rk.radius + 1.0 <= D + h.door_h, f"baia {bay.name} mais alta que o portão"
            assert bay.x_engines - rk.length - 3.0 >= h.x0, f"baia {bay.name} maior que o galpão"


def check_exit(part, bays, level):
    """O foguete sai: nada fica no caminho dele, do plano dos bocais até a ponta do pátio, a não ser o próprio berço e os trilhos (abaixo da barriga)."""
    for bay in bays:
        rk = bay.rocket
        lo, hi = bay.y - rk.half_width - 0.3, bay.y + rk.half_width + 0.3
        floor_z = rk.axis_z - rk.radius - 0.05
        for v in part.bm.verts:
            p = v.co
            if bay.x_engines + 2.2 < p.x < H.FRONT_APRON and lo < p.y < hi and floor_z < p.z < rk.axis_z + rk.radius + 0.3:
                raise SystemExit(f"N{level}: a saída da baia {bay.name} está obstruída em ({p.x:.2f}, {p.y:.2f}, {p.z:.2f})")
    print(f"N{level}: as baias saem livres até a ponta do pátio")


def check_clearance(part, bays, level):
    """Nenhum vértice entra no casco deitado de nenhuma baia (as selas ficam 2 cm por fora)."""
    bad = []
    cores = [(bay, bay.y + off) for bay in bays for off in bay.rocket.core_offsets()]
    for v in part.bm.verts:
        p = v.co
        for bay, yc in cores:
            rk = bay.rocket
            if bay.x_engines - rk.length < p.x < bay.x_engines and math.hypot(p.y - yc, p.z - rk.axis_z) < rk.radius - 1e-3:
                bad.append((bay.name, tuple(round(c, 2) for c in p)))
                break
    gaps = []
    for bay, yc in cores:
        rk = bay.rocket
        near = min((math.hypot(v.co.y - yc, v.co.z - rk.axis_z) for v in part.bm.verts
                    if bay.x_engines - rk.length < v.co.x < bay.x_engines), default=99.0)
        gaps.append(f"{bay.name} {near - rk.radius:+.3f} m")
    print(f"N{level} folga até o casco: " + ", ".join(gaps))
    if bad:
        raise SystemExit(f"N{level}: {len(bad)} vértice(s) dentro do foguete deitado, ex. baia {bad[0][0]} em {bad[0][1]}")


# --- Revisão --------------------------------------------------------------------------------------

def at(x, y, z):  # coordenadas da Unreal para o Blender (Y espelhado)
    return Vector((x, -y if K.FBX_MIRROR_Y else y, z))


def lay_kestrel(bay):
    """O Kestrel 9 deitado na baia: bocais no socket, o nariz para −X, o conduíte (+X do foguete) para cima."""
    from build_mirante1 import place  # noqa: PLC0415
    base = Matrix.Translation(at(bay.x_engines, bay.y, bay.rocket.axis_z)) @ Matrix.Rotation(math.radians(-90), 4, "Y")
    stack = (("SM_Kestrel9_Stage1", 0.0), ("SM_Kestrel9_Stage2", K.STAGE1_LENGTH),
             ("SM_Kestrel9_Fairing_A", K.STAGE1_LENGTH + K.STAGE2_LENGTH),
             ("SM_Kestrel9_Fairing_B", K.STAGE1_LENGTH + K.STAGE2_LENGTH))
    for name, z in stack:
        bpy.ops.import_scene.fbx(filepath=str(OUT / f"{name}.fbx"))
        objs = list(bpy.context.selected_objects)
        for o in objs:
            if o.type == "EMPTY":
                o.hide_render = True
        mesh = [o for o in objs if o.type == "MESH"][0]
        mesh.matrix_world = base @ Matrix.Translation((0, 0, z)) @ mesh.matrix_world
        if "Stage" in name:
            engine = "SM_Harrier1" if name.endswith("1") else "SM_Harrier1Vac"
            bpy.ops.import_scene.fbx(filepath=str(OUT / f"{engine}.fbx"))
            eng = [e for e in bpy.context.selected_objects if e.type == "MESH"][0]
            for e in bpy.context.selected_objects:
                if e.type == "EMPTY":
                    e.hide_render = True
            eng.hide_render = True
            bpy.context.view_layer.update()
            for s in [c for c in mesh.children if c.name.startswith("SOCKET_Engine")]:
                place(eng, Matrix.Translation(s.matrix_world.translation) @ base.to_3x3().to_4x4() @ eng.matrix_world)


def review_scene(objs, sun_yaw=-125.0):
    """Chão, Sol, céu e câmera da revisão. Devolve shoot(arquivo, câmera, alvo, lente), em coordenadas da Unreal."""
    scene = bpy.context.scene
    for o in objs:
        o.hide_render = True
    mesh = bpy.data.meshes.new("Ground")
    far = 2000.0
    mesh.from_pydata([at(-far, -far, 0), at(far, -far, 0), at(far, far, 0), at(-far, far, 0)], [], [(0, 1, 2, 3)])
    ground = bpy.data.objects.new("Ground", mesh)
    scene.collection.objects.link(ground)
    gm = bpy.data.materials.new("Ground")
    gm.use_nodes = True
    gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.16, 0.22, 0.10, 1)
    gm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.95
    ground.data.materials.append(gm)

    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy = 4.0
    sun.data.angle = math.radians(1.5)
    sun.rotation_euler = (math.radians(50), 0, math.radians(sun_yaw))
    scene.collection.objects.link(sun)
    world = bpy.data.worlds.new("World")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.45, 0.60, 0.85, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.9
    scene.world = world

    artlib.review_render(scene, 48)
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = "AgX"
    if "--rascunho" in sys.argv:                # poucos pontos e amostras, para corrigir sem esperar
        scene.render.resolution_percentage, scene.cycles.samples = 100, 16
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    scene.collection.objects.link(cam)
    scene.camera = cam

    only = next((v.split("=", 1)[1].split(",") for v in sys.argv if v.startswith("--shots=")), None)      # --shots=N2,N3_cima faz só estas

    def shoot(path, location, target, lens, exposure=0.0):
        if only and str(path).split("review_")[-1].removesuffix(".png").split("_", 1)[-1] not in only:
            return
        scene.view_settings.exposure = exposure   # o interior, sem luzes, precisa de mais
        cam.location = at(*location)
        cam.rotation_euler = (at(*target) - cam.location).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = lens
        cam.data.clip_start = 0.1
        cam.data.clip_end = 3000
        scene.render.resolution_x, scene.render.resolution_y = 1600, 1000
        path = image_path(path)
        scene.render.filepath = str(path)
        jardim.show(scene)
        bpy.ops.render.render(write_still=True)
        print("revisão:", path)

    return shoot


def lay_mock(bay):
    """O foguete de projeto das baias dos níveis 1 e 3, deitado: uma maquete só para as imagens, como na plataforma."""
    import launchpad_n1, launchpad_n3  # noqa: E401, PLC0415
    mod = launchpad_n1 if bay.rocket is H.SMALL else launchpad_n3
    obj = mod.mock_rocket(artlib.Part(f"Maquete_{bay.name}")).build(mirror_y=K.FBX_MIRROR_Y)
    z0 = mod.P.rest if bay.rocket is H.SMALL else 0.0
    obj.matrix_world = Matrix.Translation(at(bay.x_engines, bay.y, bay.rocket.axis_z)) @ Matrix.Rotation(math.radians(-90), 4, "Y")
    return obj


def review(objs):
    import hangar_n1, hangar_n2, hangar_n3  # noqa: E401, PLC0415
    shots = next((a.split("=")[1].split(",") for a in sys.argv if a.startswith("--shots=")), [])
    shoot = review_scene(objs)
    heavy = [lay_mock(b) for b in H.HEAVY_HALL.bays]
    before = set(bpy.data.objects)
    for b in H.MAIN_HALL.bays:
        lay_kestrel(b)
    kestrel = [o for o in bpy.data.objects if o not in before and not o.hide_render]
    lay_mock(H.SMALL_HALL.bays[0])
    # sem place(): ele faz uma cópia que continua visível, e cada nível aparecia por cima do seguinte
    for o in objs:
        level = next(n for n in H.LEVELS if o.name == H.asset(n))
        o.hide_render = False
        for q in heavy:                 # cada foguete só aparece no nível que tem a baia dele
            q.hide_render = level < 3
        for q in kestrel:
            q.hide_render = level < 2
        for name, *view in {1: hangar_n1, 2: hangar_n2, 3: hangar_n3}[level].SHOTS:
            if not shots or name in shots:
                shoot(OUT / f"review_hangar_{name}.png", *view)
        o.hide_render = True


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    artlib.reset_scene()
    OUT.mkdir(parents=True, exist_ok=True)
    built = []
    only = next((a.split("=")[1].split(",") for a in args if a.startswith("--nivel=")), None)
    for level in H.LEVELS:
        if only and str(level) not in only:
            continue
        obj = build_level(level)
        built.append(obj)
        lo = Vector([min(v.co[i] for v in obj.data.vertices) for i in range(3)])
        hi = Vector([max(v.co[i] for v in obj.data.vertices) for i in range(3)])
        print(f"{obj.name:28s} tri={artlib.triangle_count(obj):8d}  slots={[m.name for m in obj.data.materials]}"
              f"  min=({lo.x:.3f}, {lo.y:.3f}, {lo.z:.3f}) max=({hi.x:.3f}, {hi.y:.3f}, {hi.z:.3f})")
        if "--no-export" not in args:
            print("  ->", export(obj))
        for child in obj.children:
            child.name = f"{obj.name}:{child.name}"
    if "--review" in args:
        review(built)


if __name__ == "__main__":
    main()
