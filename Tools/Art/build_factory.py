"""Gera a fábrica nos três níveis (SM_Factory_N1, _N2 e _N3) e exporta um FBX por nível em
Intermediate/Art/.

    blender -b -P Tools/Art/build_factory.py               # só os FBX
    blender -b -P Tools/Art/build_factory.py -- --review   # FBX e Intermediate/Art/review_factory*.png

Cada nível é o anterior mais peças, com as mesmas sementes. As paredes, os portões, as pontes rolantes,
os berços, os blocos e a laje são os do galpão de integração (build_hangar.py); aqui ficam o telhado em
dente de serra, as torres de solda, as estações de trabalho e os pátios. Medidas em factory_params.py;
regras em docs/Arte/ContratoDeModelagem.md, seção Fábrica.
"""

import math
import sys
from pathlib import Path

from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artlib  # noqa: E402
import build_hangar as B  # noqa: E402
import factory_params as P  # noqa: E402
import hangar_params as H  # noqa: E402
import kestrel9_params as K  # noqa: E402
from build_kestrel9 import export  # noqa: E402

OUT = B.OUT
D = P.DECK_Z
GAP = H.LINER_GAP


# --- Fachadas com portões ---------------------------------------------------------------------------

def front(part, x, y0, y1, top, doors, rng):
    """Fachada +X de y0 a y1, até `top`, com os vãos `doors` [(y do eixo, largura, altura)]: telha por
    fora, forro por dentro, mureta, moldura e a espessura dos vãos."""
    edges = [y0] + [e for y, w, _ in doors for e in (y - w / 2, y + w / 2)] + [y1]
    for a, b in zip(edges[::2], edges[1::2]):
        B.wall(part, (x, a), (x, b), D, B.DADO, (1.0, 0.0), "Livery2", rng)
        B.wall(part, (x, a), (x, b), B.DADO, top, (1.0, 0.0), "Body", rng)
        B.wall(part, (x, a), (x, b), D, top, (-1.0, 0.0), "Body", corrugated=False, inset=-GAP)
        part.box((x + 0.15, (a + b) / 2, D + B.CURB / 2), (0.30, b - a, B.CURB), "Concrete")
    t = 0.7
    for y, w, dh in doors:
        a, b, z = y - w / 2, y + w / 2, D + dh
        B.wall(part, (x, a), (x, b), z, top, (1.0, 0.0), "Body", rng)
        B.wall(part, (x, a), (x, b), z, top, (-1.0, 0.0), "Body", corrugated=False, inset=-GAP)
        for yy in (a - t / 2, b + t / 2):
            part.box((x + 0.12, yy, D + dh / 2), (0.24, t, dh), "Livery2")
        part.box((x + 0.12, y, z + t / 2), (0.24, w + 2 * t, t), "Livery2")
        for yy, s in ((a, 1), (b, -1)):
            part.quad([(x - GAP, yy, D), (x + 0.02, yy, D), (x + 0.02, yy, z), (x - GAP, yy, z)], "Body", normal=(0, s, 0))
        part.quad([(x - GAP, a, z), (x + 0.02, a, z), (x + 0.02, b, z), (x - GAP, b, z)], "Body", normal=(0, 0, -1))


def back(part, x, y0, y1, top, rng, rollers=()):
    """Parede dos fundos (−X), com portas de enrolar fechadas em `rollers` [(y, largura, altura)]."""
    B.wall(part, (x, y0), (x, y1), D, B.DADO, (-1.0, 0.0), "Livery2", rng)
    B.wall(part, (x, y0), (x, y1), B.DADO, top, (-1.0, 0.0), "Body", rng)
    B.wall(part, (x, y0), (x, y1), D, top, (1.0, 0.0), "Body", corrugated=False, inset=-GAP)
    part.box((x - 0.15, (y0 + y1) / 2, D + B.CURB / 2), (0.30, y1 - y0 + 0.3, B.CURB), "Concrete")
    for y, w, h in rollers:
        roller_door(part, x, y, w, h)


def roller_door(part, x, y, w, h):
    """Porta de enrolar fechada, na parede −X: folha com réguas, guias e a caixa do rolo."""
    part.box((x - 0.20, y, D + h / 2), (0.40, w, h), "Livery")
    for k in range(1, int(h / 0.5)):
        part.box((x - 0.41, y, D + k * 0.5), (0.04, w - 0.2, 0.06), "Livery")
    for s in (-1, 1):
        part.box((x - 0.25, y + s * (w / 2 + 0.15), D + h / 2), (0.50, 0.30, h), "Accent")
    part.box((x - 0.45, y, D + h + 0.4), (0.90, w + 0.6, 0.8), "Livery2")


# --- Galpão em dente de serra ------------------------------------------------------------------------

def teeth(h):
    n = round((h.x1 - h.x0) / h.tooth)
    return [h.x0 + k * h.tooth for k in range(n)]


def saw_roof(part, h, rng):
    """Um dente por vez: a água de telha que sobe para +X, o vidro vertical no fim dela, os triângulos
    das laterais, a calha e as testeiras."""
    p, r = h.tooth, h.rise
    run = math.hypot(p, r)
    n = Vector((-r, 0.0, p)) / run
    yc = h.yc
    samples = B.wave_samples(h.width, True)
    for x in teeth(h):
        sheets = [rng.random() for _ in range(int(h.width) + 2)]
        cols = []
        for u in samples:
            off = n * B.wave(u)
            cols.append((Vector((x, h.y0 + u, h.eave)) + off, Vector((x + p, h.y0 + u, h.ridge)) + off, u))
        B.strip(part, cols, "Body", n, lambda u: sheets[int(u)])
        part.quad([(x, h.y0 + GAP, h.eave - 0.25), (x, h.y1 - GAP, h.eave - 0.25),
                   (x + p, h.y1 - GAP, h.ridge - 0.25), (x + p, h.y0 + GAP, h.ridge - 0.25)], "Body", normal=-n)
        # vidro do dente, por fora e por dentro, com montantes
        xg = x + p
        z0, z1 = h.eave + 0.7, h.ridge - 0.35
        for dx, s in ((0.0, 1), (-GAP, -1)):
            part.quad([(xg + dx, h.y0 + 0.2, z0), (xg + dx, h.y1 - 0.2, z0), (xg + dx, h.y1 - 0.2, z1),
                       (xg + dx, h.y0 + 0.2, z1)], "Glass", normal=(s, 0, 0))
        part.box((xg - 0.05, yc, (h.eave - 0.3 + z0) / 2), (0.35, h.width - 0.1, z0 - h.eave + 0.3), "Livery2")
        part.box((xg - 0.02, yc, h.ridge - 0.12), (0.45, h.width + 0.3, 0.50), "Livery2")
        count = round(h.width / 2.5)
        for k in range(count + 1):
            y = h.y0 + 0.2 + (h.width - 0.4) * k / count
            part.box((xg, y, (z0 + z1) / 2), (0.14, 0.09, z1 - z0), "Metal")
        part.box((xg, yc, (z0 + z1) / 2), (0.12, h.width - 0.4, 0.07), "Metal")
        # laterais do dente e o rufo sobre elas
        for side, y in ((-1, h.y0), (+1, h.y1)):
            B.wall(part, (x, y), (xg, y), h.eave, lambda u: h.eave + r * u / p, (0.0, float(side)), "Body", rng)
            B.wall(part, (x, y), (xg, y), h.eave, lambda u: h.eave + r * u / p - 0.2, (0.0, float(-side)), "Body",
                   corrugated=False, inset=-GAP)
            part.beam((x, y + side * 0.05, h.eave + 0.1), (xg, y + side * 0.05, h.ridge + 0.1), 0.25, "Livery2",
                      height=0.40, up=tuple(n))
        if x > h.x0:
            part.box((x + 0.35, yc, h.eave + 0.22), (0.5, h.width - 0.3, 0.30), "Metal")   # calha
    # exaustores no meio de um dente sim, um não
    for x in teeth(h)[1::2]:
        for nave in h.naves:
            z = h.eave + r * 0.45
            part.box((x + p * 0.45, nave.yc, z + 0.5), (2.0, 2.0, 1.4), "Metal")
            part.lathe([(0.75, z + 1.2), (0.75, z + 1.6), (0.0, z + 1.6)], "Dark", 20, offset=(x + p * 0.45, nave.yc))


def nave_structure(part, h):
    """Pórticos da nave: pilares dos dois lados, a treliça de altura constante sob as calhas, os pilares
    do vão do portão e a viga sobre ele."""
    c0, c1 = B.column_y(h)
    zt, zb = h.eave - 0.35, h.eave - 1.45
    xs = B.frames(h)
    for i, x in enumerate(xs):
        x = min(max(x, h.x0 + GAP + 0.3), h.x1 - GAP - 0.3)
        for y in (c0, c1):
            part.box((x, y, (D + zt) / 2), (0.40, 0.80, zt - D), "Body")
            part.box((x, y, D + 0.05), (0.9, 1.2, 0.1), "Concrete")
        for z in (zt, zb):
            part.box((x, h.yc, z), (0.30, c1 - c0, 0.25), "Body")
        n = 2 * round((c1 - c0) / 4.4)
        ys = [c0 + (c1 - c0) * k / n for k in range(n + 1)]
        for k, (a, b) in enumerate(zip(ys, ys[1:])):
            za, zc = (zb, zt) if k % 2 == 0 else (zt, zb)
            part.beam((x, a, za), (x, b, zc), 0.14, "Body")
        if 0 < i < len(xs) - 1 and i % 3 == 1:
            xn = min(xs[i + 1], h.x1 - GAP - 0.3)
            for y in (c0, c1):
                part.beam((x, y, D + 1.0), (xn, y, zb), 0.12, "Metal")
                part.beam((xn, y, D + 1.0), (x, y, zb), 0.12, "Metal")
    part.box((h.x1 - GAP - 0.6, h.yc, D + h.door_h + 0.75), (1.0, h.door_w + 1.6, 1.5), "Body")
    for s in (-1, 1):
        part.box((h.x1 - GAP - 0.6, h.yc + s * (h.door_w / 2 + 0.4), D + h.door_h / 2), (0.8, 0.8, h.door_h), "Body")


def saw_hall(part, h):
    rng = B.seeded(h.name)
    B.side_walls(part, h, rng)
    B.side_liner(part, h)
    front(part, h.x1, h.y0, h.y1, h.eave, [(n.yc, n.door_w, n.door_h) for n in h.naves], rng)
    back(part, h.x0, h.y0, h.y1, h.eave, rng, [(n.yc, 9.0, 7.0) for n in h.naves])
    saw_roof(part, h, rng)
    # faixa da empresa na fachada, sob o primeiro vidro
    part.box((h.x1 + 0.08, h.yc, h.eave - 0.75), (0.10, h.width - 0.4, 1.1), "Livery")
    for n in h.naves:
        nave_structure(part, n)
        B.hall_door(part, n)
        nave_bay(part, n, rng)
        nave_stations(part, n, rng, h.level)


def nave_bay(part, n, rng):
    rk = n.bays[0].rocket
    B.hall_crane(part, n, rk.axis_z + rk.radius + 2.5)
    for bay in n.bays:
        B.bay_floor(part, n, bay, rng)
        B.bay_platforms(part, n, bay)


# --- Estações de trabalho --------------------------------------------------------------------------------

def along_x(x, y, z):
    """Leva o +Z do torno para o +X, com a origem em (x, y, z)."""
    return Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(90), 4, "Y")


def tank(part, r, length, slot="Metal", segments=64, offset=(0.0, 0.0), z0=0.0, welds=True):
    """Tanque em pé com os dois domos elípticos e os cordões de solda a cada 2,6 m. O casco é uma peça e
    cada cordão é outra: numa peça só, a sombra suave atravessa a solda e o tanque parece uma fila de bolhas."""
    dome = 0.55 * r
    pts = [(r * math.sin(a), dome * (1 - math.cos(a))) for a in (math.radians(90) * k / 12 for k in range(13))]
    pts[0] = (0.0, 0.0)
    top = [(rr, length - zz) for rr, zz in reversed(pts)]
    part.lathe([(rr, z0 + zz) for rr, zz in pts], slot, segments, offset=offset)
    part.lathe([(r, z0 + dome), (r, z0 + length - dome)], slot, segments, offset=offset)
    part.lathe([(rr, z0 + zz) for rr, zz in top], slot, segments, offset=offset)
    z = dome
    while welds and z < length - dome + 0.01:
        w = z0 + z
        part.lathe([(r, w - 0.05), (r + 0.015, w - 0.04), (r + 0.015, w + 0.04), (r, w + 0.05)], slot, segments,
                   offset=offset, smooth=False, panel=1.0)
        z += K.WELD_PITCH


def lying_tank(part, x0, x1, y, r, axis_z):
    """Tanque deitado em selas fixas no piso."""
    part.transformed(along_x(x0, y, axis_z), lambda: tank(part, r, x1 - x0))
    rk = H.Rocket("tanque", x1 - x0, r, axis_z)
    n = max(1, round((x1 - x0) / 8.0))
    for k in range(n + 1):
        x = x0 + r + (x1 - x0 - 2 * r) * k / n
        B.saddle(part, x, y, rk, D)
        part.box((x, y, D + 0.2), (1.0, 2 * r, 0.4), "Dark")


def weld_ring(part, x, y, r, axis_z):
    """Pórtico de solda orbital: um anel em volta do tanque, dois montantes e o cabeçote."""
    ri, ro = r + 0.25, r + 0.75
    part.transformed(along_x(x - 0.4, y, axis_z),
                     lambda: part.lathe([(ri, 0.0), (ro, 0.0), (ro, 0.8), (ri, 0.8), (ri, 0.0)], "Accent", 64, smooth=False))
    for s in (-1, 1):
        part.box((x, y + s * (ro + 0.2), (D + axis_z) / 2), (0.9, 0.5, axis_z - D), "Body")
        part.box((x, y + s * (ro + 0.2), D + 0.15), (2.4, 1.1, 0.3), "Dark")
    part.box((x, y + 0.9, axis_z + math.sqrt(max(ro * ro - 0.81, 0.0)) + 0.35), (0.9, 0.9, 0.9), "Body")


def ring(part, x, y, r, z=None, height=K.WELD_PITCH, pallet=True):
    """Anel de tanque em pé, aberto em cima, sobre um estrado."""
    z = D + 0.35 if z is None else z
    if pallet:
        part.box((x, y, D + 0.2), (2 * r + 0.4, 2 * r + 0.4, 0.3), "Dark")
    w = 0.05
    corners = [(r - w, z), (r, z), (r, z + height), (r - w, z + height), (r - w, z)]
    for a, b in zip(corners, corners[1:]):   # uma peça por face: quinas duras, e o anel se lê aberto
        part.lathe([a, b], "Metal", 56, offset=(x, y))


def dome(part, x, y, r):
    """Domo de tanque com a boca para baixo, numa mesa de usinagem."""
    h = 0.55 * r
    part.lathe([(0.0, D), (r * 0.7, D), (r * 0.7, D + 0.9), (0.0, D + 0.9)], "Body", 32, offset=(x, y), smooth=False)
    part.lathe([(0.0, D + 0.9), (r + 0.15, D + 0.9), (r + 0.15, D + 1.1), (0.0, D + 1.1)], "Dark", 48, offset=(x, y), smooth=False)
    arc = [(r * math.cos(a), D + 1.1 + h * math.sin(a)) for a in (math.radians(90) * k / 12 for k in range(13))]
    arc[-1] = (0.0, D + 1.1 + h)
    part.lathe(arc, "Metal", 56, offset=(x, y))


def robot(part, x, y, toward, reach):
    """Braço robótico sobre um pedestal, apontado para o lado `toward` (±1 em Y)."""
    part.box((x, y, D + 0.35), (1.3, 1.3, 0.7), "Dark")
    part.tube((x, y, D + 0.7), (x, y, D + 1.5), 0.45, "Accent", 20, caps=True)
    elbow = (x, y - toward * 0.5, D + 3.4)
    wrist = (x, y + toward * reach * 0.75, D + 3.9)
    part.beam((x, y, D + 1.4), elbow, 0.42, "Accent")
    part.tube((x - 0.35, elbow[1], elbow[2]), (x + 0.35, elbow[1], elbow[2]), 0.36, "Dark", 16, caps=True)
    part.beam(elbow, wrist, 0.32, "Accent")
    part.beam(wrist, (x, y + toward * reach, D + 3.5), 0.18, "Metal")


def rack(part, x0, x1, y, rng, height=5.0):
    """Prateleira industrial com caixas sorteadas, ao longo da parede."""
    n = max(1, round((x1 - x0) / 2.7))
    levels = [D + 0.15 + k * 1.6 for k in range(int(height / 1.6) + 1)]
    for k in range(n + 1):
        x = x0 + (x1 - x0) * k / n
        for dy in (-0.5, 0.5):
            part.box((x, y + dy, D + height / 2), (0.10, 0.10, height), "Livery")
    for z in levels:
        for dy in (-0.5, 0.5):
            part.box(((x0 + x1) / 2, y + dy, z), (x1 - x0, 0.06, 0.12), "Accent")
        part.box(((x0 + x1) / 2, y, z + 0.07), (x1 - x0, 1.0, 0.03), "Metal")
        for k in range(n):
            if rng.random() < 0.75:
                w, t = rng.uniform(1.2, 2.2), rng.uniform(0.5, 1.2)
                part.box((x0 + (x1 - x0) * (k + 0.5) / n, y, z + 0.085 + t / 2), (w, 0.9, t),
                         rng.choice(("Body", "Livery2", "Dark", "Metal")))


def bench(part, x, y, rng):
    """Bancada de montagem com painel de ferramentas."""
    part.box((x, y, D + 0.90), (2.4, 0.9, 0.08), "Metal")
    for dx in (-1.05, 1.05):
        part.box((x + dx, y, D + 0.43), (0.10, 0.8, 0.86), "Body")
    part.box((x + rng.uniform(-0.6, 0.6), y, D + 1.12), (0.7, 0.5, 0.36), rng.choice(("Dark", "Accent", "Livery")))


def floor_line(part, x, y0, y1):
    part.quad([(x - 0.1, y0, D + 0.004), (x + 0.1, y0, D + 0.004), (x + 0.1, y1, D + 0.004), (x - 0.1, y1, D + 0.004)],
              "Accent", normal=(0, 0, 1))


def nave_stations(part, h, rng, level):
    """O que vem antes do berço na linha, da frente para os fundos: o tanque na solda orbital, os anéis
    que esperam e os domos na mesa. Na linha de produção, dois tanques e robôs dos dois lados."""
    bay = h.bays[0]
    rk = bay.rocket
    r = rk.radius - (K.MAX_PROTRUSION if level == 2 else 0.0)
    y = bay.y
    axis = D + r + 1.3
    x = bay.x_engines - rk.length - 7.0
    half = h.width / 2 - 2.6
    for _ in range(2 if rk.length < 20.0 or level == 3 else 1):
        length = 24.0 if level == 2 else 26.0
        floor_line(part, x + 2.5, y - half, y + half)
        lying_tank(part, x - length, x, y, r, axis)
        weld_ring(part, x - length * 0.35, y, r, axis)
        if level == 3:
            weld_ring(part, x - length * 0.7, y, r, axis)
            for dx in (0.18, 0.52, 0.86):
                for s in (-1, 1):
                    robot(part, x - length * dx, y + s * (r + 3.0), -s, 2.4)
        x -= length + 6.0
    floor_line(part, x + 3.0, y - half, y + half)
    step = 2 * r + 2.0
    kinds = 0
    while x - r > h.x0 + 10.0:
        for s in (-1, 1):
            yy = y + s * (r + 1.6)
            if kinds % 3 == 2:
                dome(part, x - r, yy, r)
            else:
                ring(part, x - r, yy, r)
        kinds += 1
        x -= step
    for s in (-1, 1):
        wall_y = h.yc + s * (h.width / 2 - 2.1)
        for a, b in ((-28.0, -14.0), (-52.0, -38.0), (-76.0, -62.0)):
            if rng.random() < 0.8:
                rack(part, a, b, wall_y, rng)
        for xx in (-10.0, -32.0, -35.5):
            bench(part, xx, wall_y, rng)


# --- Oficina --------------------------------------------------------------------------------------------

def workshop(part):
    h = P.WORKSHOP
    rng = B.seeded(h.name)
    B.hall_walls(part, h, rng)
    B.hall_roof(part, h, rng)
    B.hall_structure(part, h)
    B.hall_door(part, h)
    nave_bay(part, h, rng)
    for y in (h.yc - 6.0, h.yc + 6.0):
        roller_door(part, h.x0, y, 5.0, 4.5)
    r = h.bays[0].rocket.radius
    for x1, length in ((-24.0, 6.0), (-33.0, 5.0)):
        lying_tank(part, x1 - length, x1, h.yc, r, D + 1.4)
    for s in (-1, 1):
        y = h.yc + s * (h.width / 2 - 2.1)
        rack(part, -24.0, -10.0, y, rng, 3.4)
        rack(part, -44.0, -34.0, y, rng, 3.4)
        for x in (-6.5, -27.0, -30.5):
            bench(part, x, y, rng)
        for x in (-23.0, -28.0, -33.0):
            bench(part, x, h.yc + s * 4.5, rng)


# --- Torres de solda --------------------------------------------------------------------------------------

def tower(part, t):
    """Torre de solda vertical: paredes altas com janelas em fita, o portão de correr da altura do tanque,
    e, dentro, o tanque em pé na mesa giratória, com as plataformas em volta e a ponte no alto."""
    rng = B.seeded(t.name)
    cx, cy = (t.x0 + t.x1) / 2, t.yc
    front(part, t.x1, t.y0, t.y1, t.eave, [(cy, t.door_w, t.door_h)], rng)
    back(part, t.x0, t.y0, t.y1, t.eave, rng)
    for side, y in ((-1, t.y0), (+1, t.y1)):
        out = (0.0, float(side))
        B.wall(part, (t.x0, y), (t.x1, y), D, B.DADO, out, "Livery2", rng)
        B.wall(part, (t.x0, y), (t.x1, y), B.DADO, t.eave, out, "Body", rng)
        B.wall(part, (t.x0, y), (t.x1, y), D, t.eave, (0.0, float(-side)), "Body", corrugated=False, inset=-GAP)
        part.box((cx, y + side * 0.15, D + B.CURB / 2), (t.x1 - t.x0 + 0.3, 0.30, B.CURB), "Concrete")
        # duas janelas em fita, de cima a baixo
        for x in (t.x0 + 5.0, t.x1 - 5.0):
            z0, z1 = D + 5.0, t.eave - 5.0
            part.box((x, y + side * 0.06, (z0 + z1) / 2), (2.9, 0.16, z1 - z0 + 0.3), "Livery2")
            part.quad([(x - 1.2, y + side * 0.15, z0), (x + 1.2, y + side * 0.15, z0), (x + 1.2, y + side * 0.15, z1),
                       (x - 1.2, y + side * 0.15, z1)], "Glass", normal=(0, side, 0))
            for k in range(int((z1 - z0) / 2.5) + 1):
                part.box((x, y + side * 0.16, z0 + k * 2.5), (2.5, 0.10, 0.10), "Metal")
    # cantoneiras e as faixas da empresa no alto
    for x in (t.x0, t.x1):
        for y in (t.y0, t.y1):
            part.box((x, y, (D + t.eave) / 2), (0.5, 0.5, t.eave - D), "Livery2")
    lx, ly = t.x1 - t.x0, t.y1 - t.y0
    for x in (t.x0, t.x1):
        part.box((x, cy, t.eave - 1.3), (0.24, ly + 0.24, 2.6), "Livery")
    for y in (t.y0, t.y1):
        part.box((cx, y, t.eave - 1.3), (lx + 0.24, 0.24, 2.6), "Livery")
    # cobertura: laje, platibanda oca, casa de máquinas e as luzes de obstáculo
    z = t.eave
    part.box((cx, cy, z - 0.15), (lx - 0.3, ly - 0.3, 0.5), "Concrete")
    for x in (t.x0, t.x1):
        part.box((x, cy, z + P.PARAPET / 2), (0.5, ly + 0.5, P.PARAPET), "Livery2")
    for y in (t.y0, t.y1):
        part.box((cx, y, z + P.PARAPET / 2), (lx + 0.5, 0.5, P.PARAPET), "Livery2")
    part.box((cx - lx * 0.22, cy, z + 1.5), (lx * 0.3, ly * 0.4, 2.8), "Body")
    for s in (-1, 1):
        part.box((cx + lx * 0.2, cy + s * ly * 0.22, z + 0.9), (3.0, 2.2, 1.4), "Metal")
        part.lathe([(0.8, z + 1.6), (0.8, z + 1.9), (0.0, z + 1.9)], "Dark", 20, offset=(cx + lx * 0.2, cy + s * ly * 0.22))
    for x in (t.x0 + 0.6, t.x1 - 0.6):
        for y in (t.y0 + 0.6, t.y1 - 0.6):
            top = z + P.PARAPET + P.MAST
            part.tube((x, y, z), (x, y, top - 0.4), 0.06, "Metal", 8)
            part.lathe([(0.0, top - 0.4), (0.16, top - 0.4), (0.16, top - 0.1), (0.0, top)], "Lamp", 12, offset=(x, y))
    B.hall_door(part, t)
    tower_inside(part, t)


def tower_inside(part, t):
    cx, cy = (t.x0 + t.x1) / 2, t.yc
    r = t.tank_r
    base = D + 2.0
    # pilares e travessas junto às paredes
    ya, yb = t.y0 + 0.9, t.y1 - 0.9
    xa, xb = t.x0 + 0.9, t.x1 - 1.1
    for x in (xa, cx, xb):
        for y in (ya, yb):
            part.box((x, y, (D + t.eave) / 2), (0.7, 0.7, t.eave - D - 0.8), "Body")
    z = D + 8.0
    while z < t.eave - 4.0:
        for y in (ya, yb):
            part.box((cx, y, z), (xb - xa, 0.35, 0.5), "Body")
        part.box((xa, cy, z), (0.35, yb - ya, 0.5), "Body")
        z += 8.0
    # mesa giratória e o tanque
    part.lathe([(0.0, D), (r + 1.4, D), (r + 1.4, D + 0.8), (r + 0.5, D + 1.0), (r + 0.5, base), (0.0, base)], "Body", 64,
               offset=(cx, cy), smooth=False)
    part.lathe([(r + 1.45, D + 0.3), (r + 1.45, D + 0.6)], "Accent", 64, offset=(cx, cy))
    tank(part, r, t.tank_h, segments=80, offset=(cx, cy), z0=base)
    # plataformas em ferradura, abertas para o portão, com guarda-corpo, presas aos pilares dos fundos
    a0, a1 = math.radians(55), math.radians(305)
    ri, ro = r + 0.35, r + 2.6
    z = base + 5.0
    while z < base + t.tank_h - 1.0:
        part.lathe([(ri, z - 0.3), (ro, z - 0.3), (ro, z), (ri, z), (ri, z - 0.3)], "Body", 64, theta0=a0, theta1=a1,
                   offset=(cx, cy), smooth=False)
        for dz in (0.55, 1.1):
            part.lathe([(ro - 0.10, z + dz - 0.03), (ro - 0.04, z + dz - 0.03), (ro - 0.04, z + dz + 0.03), (ro - 0.10, z + dz + 0.03),
                        (ro - 0.10, z + dz - 0.03)], "Accent", 64, theta0=a0, theta1=a1, offset=(cx, cy), smooth=False)
        for k in range(11):
            a = a0 + (a1 - a0) * k / 10
            px, py = cx + (ro - 0.07) * math.cos(a), cy + (ro - 0.07) * math.sin(a)
            part.box((px, py, z + 0.55), (0.06, 0.06, 1.1), "Accent")
        for s in (-1, 1):
            part.beam((cx - ro * 0.7, cy + s * ro * 0.6, z - 0.2), (xa, cy + s * (ro + 2.0), z - 0.2), 0.3, "Body")
            part.beam((cx, cy + s * (ro - 0.1), z - 0.2), (cx, cy + s * (t.y1 - cy - 0.9), z - 0.2), 0.3, "Body")
        z += 6.5
    # ponte rolante no alto
    zc = base + t.tank_h + 4.0
    for x in (cx - 1.3, cx + 1.3):
        part.box((x, cy, zc), (0.8, yb - ya, 1.5), "Accent")
    for y in (ya + 0.5, yb - 0.5):
        part.box((cx, y, zc - 0.9), (xb - xa, 0.6, 0.9), "Body")
    part.box((cx, cy, zc + 0.9), (3.4, 2.6, 0.9), "Accent")
    part.tube((cx, cy, base + t.tank_h + 1.4), (cx, cy, zc + 0.5), 0.10, "Metal", 10)
    part.box((cx, cy, base + t.tank_h + 1.1), (0.9, 0.9, 1.0), "Accent")
    part.tube((cx, cy, base + t.tank_h - 0.1), (cx, cy, base + t.tank_h + 0.7), 0.15, "Dark", 12)


# --- Pátios, gases, ligação e exaustão ---------------------------------------------------------------------

def container(part, x, y, z, slot):
    """Contêiner de 20 pés, com o comprimento em X: caixa, nervuras, cantoneiras e portas."""
    lx, ly, lz = 6.06, 2.44, 2.59
    part.box((x, y, z + lz / 2), (lx - 0.1, ly - 0.12, lz - 0.1), slot)
    for k in range(20):
        for s in (-1, 1):
            part.box((x - lx / 2 + 0.3 + k * 0.287, y + s * (ly / 2 - 0.05), z + lz / 2), (0.14, 0.06, lz - 0.3), slot)
    for sx in (-1, 1):
        for sy in (-1, 1):
            part.box((x + sx * (lx / 2 - 0.08), y + sy * (ly / 2 - 0.08), z + lz / 2), (0.16, 0.16, lz), slot)
    for sy in (-0.7, -0.25, 0.25, 0.7):
        part.tube((x + lx / 2 - 0.02, y + sy, z + 0.2), (x + lx / 2 - 0.02, y + sy, z + lz - 0.2), 0.025, "Metal", 6)


def container_yard(part, y):
    rng = B.seeded(y.name)
    for x in (y.x0 + 3.6, y.x0 + 11.0):
        for k in range(6):
            yy = y.y0 + 1.8 + k * 3.2
            for tier in range(rng.choice((1, 1, 2, 2))):
                container(part, x, yy, D + tier * 2.6, rng.choice(("Livery", "Livery2", "Body", "Accent")))


def plate_yard(part, y):
    """Chapas de alumínio em pilhas, anéis prontos e o pórtico rolante que anda em Y sobre trilhos."""
    rng = B.seeded(y.name)
    xr0, xr1 = y.x0 + 2.0, y.x1 - 4.0
    for x in (xr0, xr1):
        part.box((x, (y.y0 + y.y1) / 2, D + 0.04), (0.5, y.y1 - y.y0, 0.08), "Metal")
    n = int((y.y1 - y.y0 - 6.0) / 7.0)
    for k in range(n + 1):
        yy = y.y0 + 4.0 + (y.y1 - y.y0 - 8.0) * k / n
        xa = xr0 + 5.5
        sheets = rng.randint(3, 9)
        for i in range(sheets):
            part.box((xa + rng.uniform(-0.08, 0.08), yy + rng.uniform(-0.05, 0.05), D + 0.35 + i * 0.16), (8.0, 2.8, 0.06), "Metal",
                     panel=rng.random())
            for dx in (-3.0, 0.0, 3.0):
                part.box((xa + dx, yy, D + 0.27 + i * 0.16), (0.15, 2.8, 0.10), "Dark")
        for dx in (-3.0, 0.0, 3.0):
            part.box((xa + dx, yy, D + 0.11), (0.3, 3.0, 0.22), "Concrete")
    count = int((y.y1 - y.y0 - 4.0) / (2 * y.radius + 1.4))
    for k in range(count):
        yy = y.y0 + 4.0 + y.radius + k * (2 * y.radius + 1.4)
        if yy + y.radius > y.y1 - 2.0:
            break
        for j in range(rng.choice((1, 2, 2))):
            ring(part, xr1 - 2.0 - y.radius - 0.6, yy, y.radius, D + 0.35 + j * (K.WELD_PITCH + 0.12), pallet=j == 0)
    # pórtico
    yg, zt = y.y0 + 0.62 * (y.y1 - y.y0), D + y.gantry
    for x in (xr0, xr1):
        part.box((x, yg, D + 0.6), (0.8, 9.0, 0.8), "Accent")
        for dy in (-3.6, 3.6):
            part.tube((x - 0.3, yg + dy, D + 0.42), (x + 0.3, yg + dy, D + 0.42), 0.36, "Dark", 16, caps=True)
            part.beam((x, yg + dy, D + 0.9), (x, yg + dy * 0.35, zt - 0.5), 0.6, "Accent")
        part.box((x, yg, D + y.gantry * 0.5), (0.4, 4.6, 0.4), "Accent")
    for dy in (-1.1, 1.1):
        part.box(((xr0 + xr1) / 2, yg + dy, zt), (xr1 - xr0 + 5.0, 0.8, 1.5), "Accent")
    xt = xr0 + 5.5
    part.box((xt, yg, zt + 1.2), (3.0, 3.2, 1.0), "Livery2")
    for dy in (-0.4, 0.4):
        part.tube((xt, yg + dy, D + 5.5), (xt, yg + dy, zt + 0.9), 0.03, "Metal", 6)
    part.box((xt, yg, D + 5.2), (0.9, 1.2, 0.8), "Dark")
    part.box((xr1 - 1.2, yg, zt - 2.0), (1.8, 1.8, 2.2), "Glass")


def gas_farm(part):
    """Tanques verticais de argônio, hélio e nitrogênio da solda, com vaporizadores e a mureta."""
    g = P.GAS_FARM
    x0, x1, y0, y1 = g["x0"], g["x1"], g["y0"], g["y1"]
    for a, b, size in ((x0, x1, "x"), (x0, x1, "x2")):
        part.box(((a + b) / 2, y0 if size == "x" else y1, D + 0.4), (b - a, 0.3, 0.8), "Concrete")
    for x in (x0, x1):
        part.box((x, (y0 + y1) / 2, D + 0.4), (0.3, y1 - y0, 0.8), "Concrete")
    for k in range(4):
        x = x0 + 3.6 + k * 5.6
        y = y0 + 4.5
        r, h = 1.5, 9.0 if k < 3 else 6.5
        for a in range(4):
            c, s = math.cos(a * math.pi / 2 + 0.785), math.sin(a * math.pi / 2 + 0.785)
            part.box((x + 1.15 * c, y + 1.15 * s, D + 0.75), (0.22, 0.22, 1.5), "Metal")
        tank(part, r, h, "Body", 40, offset=(x, y), z0=D + 1.1, welds=False)
        part.lathe([(r + 0.025, D + h - 1.6), (r + 0.025, D + h - 0.6)], "Livery", 40, offset=(x, y))
        for i in range(6):   # vaporizador de aletas
            part.box((x - 1.0 + i * 0.4, y1 - 3.0, D + 2.0), (0.06, 1.6, 3.4), "Metal")
        part.tube((x, y + r, D + 0.7), (x, y1 - 3.0, D + 0.7), 0.07, "Metal", 10)
    part.tube((x0 + 1.0, y1 - 1.4, D + 1.1), (x1 - 1.0, y1 - 1.4, D + 1.1), 0.10, "Metal", 12)
    part.tube((x1 - 3.0, y1 - 1.4, D + 1.1), (x1 - 3.0, P.TANK_HALL.y0, D + 1.1), 0.10, "Metal", 12)


def link(part):
    """Ligação coberta entre a fábrica e a linha de produção, por onde passam anéis e domos."""
    k = P.LINK
    rng = B.seeded("Ligacao")
    x0, x1, y0, y1, h = k["x0"], k["x1"], k["y0"], k["y1"], k["height"]
    for x, s in ((x0, -1.0), (x1, 1.0)):
        B.wall(part, (x, y0), (x, y1), D, B.DADO, (s, 0.0), "Livery2", rng)
        B.wall(part, (x, y0), (x, y1), B.DADO, h, (s, 0.0), "Body", rng)
        part.box((x + s * 0.06, (y0 + y1) / 2, h - 2.6), (0.14, y1 - y0 - 2.0, 1.6), "Glass")
        part.box((x + s * 0.15, (y0 + y1) / 2, D + B.CURB / 2), (0.30, y1 - y0, B.CURB), "Concrete")
        part.box((x + s * 0.10, (y0 + y1) / 2, h + 0.1), (0.5, y1 - y0, 0.9), "Livery")
    part.box(((x0 + x1) / 2, (y0 + y1) / 2, h), (x1 - x0, y1 - y0, 0.4), "Body")
    for y in (y0 + 7.0, y1 - 7.0):
        part.box(((x0 + x1) / 2, y, h + 0.9), (4.0, 2.4, 1.4), "Metal")


def warehouse(part):
    h = P.WAREHOUSE
    rng = B.seeded(h.name)
    B.hall_walls(part, h, rng)
    B.hall_roof(part, h, rng)
    B.hall_structure(part, h)
    B.hall_door(part, h)
    for k in range(6):
        y = h.y0 + 4.0 + (h.width - 8.0) * k / 5
        rack(part, h.x0 + 4.0, h.x1 - 12.0, y, rng, 6.6)


def stacks(part):
    """Chaminés da cabine de pintura, sobre a linha de produção."""
    s = P.STACKS
    for x in s["xs"]:
        z0, z1 = P.LINE_HALL.eave, s["top"]
        part.lathe([(0.9, z0), (0.9, z1), (0.8, z1), (0.8, z1 - 1.0), (0.0, z1 - 1.0)], "Metal", 32, offset=(x, s["y"]))
        part.lathe([(0.93, z1 - 2.6), (0.93, z1 - 1.2)], "Livery", 32, offset=(x, s["y"]))
        for z in (z1 - 4.0, z1 - 8.0):
            part.lathe([(0.9, z), (1.0, z), (1.0, z + 0.2), (0.9, z + 0.2)], "Dark", 32, offset=(x, s["y"]), smooth=False)
    xs = s["xs"]
    for a, b in zip(xs[::2], xs[1::2]):
        part.beam((a, s["y"], s["top"] - 4.0), (b, s["y"], s["top"] - 4.0), 0.2, "Metal")


# --- Montagem por nível ---------------------------------------------------------------------------------

def build_level(level):
    part = artlib.Part(P.asset(level))
    B.slab(part, P.footprint(level), f"fabrica{level}")
    workshop(part)
    for h in P.saw_halls(level):
        saw_hall(part, h)
    for t in P.towers(level):
        tower(part, t)
    attach = [P.WORKSHOP] + P.saw_halls(level)
    for b in P.blocks(level):
        B.block(part, b, B.attached_sides(b, attach), B.seeded(b.name))
    for y in P.yards(level):
        (plate_yard if y.gantry else container_yard)(part, y)
    if level >= P.GAS_FARM["level"]:
        gas_farm(part)
    if level >= P.LINK["level"]:
        link(part)
        warehouse(part)
        stacks(part)
    B.check_fit(P.door_halls(level))
    B.check_clearance(part, P.bays(level), level)
    m = K.FBX_MIRROR_Y
    obj = part.build(mirror_y=m)
    for bay in P.bays(level):
        artlib.socket(obj, f"{P.SOCKET_PREFIX}{bay.name}", (bay.x_engines, bay.y, bay.rocket.axis_z), m)
    for name, (loc, _) in P.logo_sockets(level).items():
        artlib.socket(obj, name, loc, m)
    return obj


# --- Revisão ------------------------------------------------------------------------------------------------

def review(objs):
    shoot = B.review_scene(objs, sun_yaw=-35.0)
    shots = {
        1: [("N1", (58.0, 118.0, 48.0), (-16.0, 48.0, 0.0), 28),
            ("N1_portao", (22.0, 46.0, 5.0), (-30.0, 48.5, 3.0), 22, 1.5)],
        2: [("N2", (105.0, 140.0, 95.0), (-48.0, -6.0, 6.0), 28),
            ("N2_torre", (52.0, -34.0, 9.0), (-15.0, -39.0, 22.0), 20, 0.8),
            ("N2_dentro", (-26.0, -24.0, 9.0), (-84.0, -12.0, 2.5), 20, 3.2)],
        3: [("N3", (140.0, 160.0, 125.0), (-72.0, -50.0, 5.0), 26),
            ("N3_linha", (-60.0, -101.0, 12.0), (-120.0, -114.0, 3.0), 18, 3.2),
            ("N3_fundos", (-310.0, 125.0, 105.0), (-105.0, -42.0, 5.0), 26),
            ("N3_cima", (-90.0, -48.0, 480.0), (-90.0, -47.9, 0.0), 34)],
    }
    # sem place(): ele faz uma cópia que continua visível, e cada nível aparecia por cima do seguinte
    for o in objs:
        o.hide_render = False
        for level in P.LEVELS:
            if o.name == P.asset(level):
                for name, *view in shots[level]:
                    shoot(OUT / f"review_factory_{name}.png", *view)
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
        print(f"{obj.name:14s} tri={artlib.triangle_count(obj):8d}  slots={[m.name for m in obj.data.materials]}"
              f"  min={[round(c, 3) for c in lo]} max={[round(c, 3) for c in hi]}")
        if "--no-export" not in args:
            print("  ->", export(obj))
        for child in obj.children:
            child.name = f"{obj.name}:{child.name}"
    if "--review" in args:
        review(built)


if __name__ == "__main__":
    main()
