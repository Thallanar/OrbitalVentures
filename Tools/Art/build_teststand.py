"""Gera a bancada de teste nos três níveis (SM_TestStand_N1, _N2 e _N3) e exporta um FBX por nível em
Intermediate/Art/.

    blender -b -P Tools/Art/build_teststand.py               # só os FBX
    blender -b -P Tools/Art/build_teststand.py -- --review   # FBX e Intermediate/Art/Imagens/revisao/base/bancada-teste/review_teststand*.png

Cada nível é outra geração de tecnologia: as funções recebem o nível e trocam o que foi reformado (o toldo
pela célula de concreto, a treliça aberta pela torre fechada). A revisão põe os motores e os estágios do
Kestrel 9 nas posições de teste, então rode build_kestrel9.py antes. Medidas em teststand_params.py; regras
em docs/Arte/ContratoDeModelagem.md, seção Bancada de teste.
"""

import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artlib  # noqa: E402
import build_factory as FB  # noqa: E402
import build_hangar as B  # noqa: E402
import kestrel9_params as K  # noqa: E402
import teststand_params as T  # noqa: E402
from build_kestrel9 import export  # noqa: E402

OUT = B.OUT
D = T.DECK_Z


# --- Peças comuns -----------------------------------------------------------------------------------------

def span(part, x0, x1, y0, y1, z0, z1, slot):
    """Caixa pelos limites."""
    part.box(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)), slot)


def pipe(part, points, r, slot="Metal", flanges=True):
    """Tubulação por trechos retos, com uma curva cheia em cada quina e flanges nas pontas."""
    pts = [Vector(p) for p in points]
    for a, b in zip(pts, pts[1:]):
        part.tube(a, b, r, slot, 16, caps=True)
        if flanges and (b - a).length > 3.0:
            d = (b - a).normalized()
            for p in (a + d * 0.6, b - d * 0.6):
                part.tube(p - d * 0.06, p + d * 0.06, r * 1.35, "Metal", 16, caps=True, smooth=False)
    for p in pts[1:-1]:
        ball(part, p, r * 1.02, slot, 16)


def ball(part, center, r, slot, segments=48):
    c = Vector(center)
    n = max(8, segments // 2)
    prof = [(r * math.sin(math.pi * k / n), c.z - r * math.cos(math.pi * k / n)) for k in range(n + 1)]
    prof[0], prof[-1] = (0.0, c.z - r), (0.0, c.z + r)
    part.lathe(prof, slot, segments, offset=(c.x, c.y))


def rail(part, a, b, slot="Accent"):
    """Guarda-corpo reto entre dois pontos do piso."""
    a, b = Vector(a), Vector(b)
    n = max(1, round((b - a).length / 2.0))
    for k in range(n + 1):
        p = a.lerp(b, k / n)
        part.box((p.x, p.y, p.z + 0.55), (0.06, 0.06, 1.1), slot)
    for z in (0.55, 1.1):
        part.beam(a + Vector((0, 0, z)), b + Vector((0, 0, z)), 0.05, slot)


def floor_ring(part, x0, x1, y0, y1, z, hx0, hx1, hy0, hy1, slot="Metal", open_front=False):
    """Piso retangular com um vão no meio, e guarda-corpo por fora. `open_front` tira o lado +X, por onde
    o estágio entra."""
    t = 0.25
    span(part, x0, hx0, y0, y1, z - t, z, slot)
    span(part, hx0, x1, y0, hy0, z - t, z, slot)
    span(part, hx0, x1, hy1, y1, z - t, z, slot)
    if not open_front:
        span(part, hx1, x1, hy0, hy1, z - t, z, slot)
        rail(part, (x1, y0, z), (x1, y1, z))
    rail(part, (x0, y0, z), (x0, y1, z))
    rail(part, (x0, y0, z), (x1, y0, z))
    rail(part, (x0, y1, z), (x1, y1, z))


def stairs(part, x, y, z0, z1, step, w=2.4, run=5.0):
    """Torre de escada em zigue-zague ao longo de X, com patamares a cada `step` metros."""
    for dx in (-run / 2 - 1.2, run / 2 + 1.2):
        for dy in (-w / 2, w / 2):
            part.box((x + dx, y + dy, (z0 + z1 + 1.2) / 2), (0.18, 0.18, z1 + 1.2 - z0), "Metal")
    n = round((z1 - z0) / step)
    for k in range(n):
        za, zb = z0 + k * step, z0 + (k + 1) * step
        s = 1 if k % 2 == 0 else -1
        lane = y + (-w / 4 if k % 2 == 0 else w / 4)
        a, b = Vector((x - s * run / 2, lane, za)), Vector((x + s * run / 2, lane, zb))
        for dy in (-0.5, 0.5):
            o = Vector((0, dy, 0))
            part.beam(a + o, b + o, 0.07, "Body", height=0.28)
            part.beam(a + o + Vector((0, 0, 1.0)), b + o + Vector((0, 0, 1.0)), 0.05, "Accent")
            m = max(2, round((b - a).length / 1.4))
            for i in range(m + 1):      # os pés do corrimão, na longarina
                p = a.lerp(b, min(0.99, max(0.01, i / m))) + o
                part.box((p.x, p.y, p.z + 0.5), (0.05, 0.05, 1.0), "Accent")
        treads = round(step / 0.24)
        for i in range(treads):
            p = a.lerp(b, (i + 0.5) / treads)
            part.box((p.x, p.y, p.z), (0.28, 1.0, 0.04), "Metal")
        px = x + s * (run / 2 + 0.6)
        part.box((px, y, zb - 0.06), (1.2, w, 0.12), "Metal")
        rail(part, (x + s * (run / 2 + 1.2), y - w / 2, zb), (x + s * (run / 2 + 1.2), y + w / 2, zb))


def mast(part, x, y, top, lights):
    """Mastro afunilado. Com `lights`, um poste de projetores; sem, um para-raios com luzes de obstáculo."""
    r = max(0.12, top * 0.006)
    part.box((x, y, D + 0.3), (r * 6, r * 6, 0.6), "Concrete")
    if lights:
        part.lathe([(r, D + 0.6), (r * 0.6, top)], "Metal", 12, offset=(x, y))
        part.box((x, y, top - 0.5), (0.3, 2.8, 0.16), "Metal")
        for dy in (-1.1, 0.0, 1.1):
            part.box((x - 0.3, y + dy, top - 0.35), (0.35, 0.7, 0.5), "Dark")
        part.box((x, y, top - 0.05), (0.2, 0.2, 0.10), "Metal")
        return
    tip = top - 6.0
    part.lathe([(r, D + 0.6), (r * 0.45, tip)], "Body", 20, offset=(x, y))
    part.tube((x, y, tip), (x, y, top), 0.06, "Metal", 8, caps=True)
    for z in (tip, D + (tip - D) * 0.55):
        part.lathe([(0.0, z - 0.1), (r * 0.9 + 0.1, z - 0.1), (r * 0.9 + 0.1, z + 0.3), (0.0, z + 0.3)], "Lamp", 16, offset=(x, y))
    for k in range(int((tip - 8) / 12)):   # faixas de sinalização
        z = D + 8 + k * 12
        rz = r + (r * 0.45 - r) * (z - D) / (tip - D) + 0.015
        part.lathe([(rz, z), (rz - 0.01, z + 3.0)], "Accent", 20, offset=(x, y))


def vessel(part, x, y, r, h, slot="Body", band=True, legs=1.2):
    """Tanque vertical sobre pés, com a faixa da empresa."""
    for k in range(4):
        a = k * math.pi / 2 + 0.785
        part.box((x + r * 0.78 * math.cos(a), y + r * 0.78 * math.sin(a), D + legs / 2 + 0.3), (0.25, 0.25, legs + 0.6), "Metal")
    FB.tank(part, r, h, slot, 48, offset=(x, y), z0=D + legs, welds=False)
    if band:
        part.lathe([(r + 0.02, D + legs + h * 0.72), (r + 0.02, D + legs + h * 0.84)], "Livery", 48, offset=(x, y))


def drum(part, x0, x1, y, r, z, slot="Body", band=True):
    """Tanque deitado ao longo de X, sobre dois berços."""
    part.transformed(FB.along_x(x0, y, z), lambda: FB.tank(part, r, x1 - x0, slot, 48, welds=False))
    for t in (0.22, 0.78):
        x = x0 + (x1 - x0) * t
        span(part, x - 0.25, x + 0.25, y - r * 0.8, y + r * 0.8, D, z - r * 0.55, "Concrete")
    if band:
        part.transformed(FB.along_x(x0, y, z), lambda: part.lathe(
            [(r + 0.015, (x1 - x0) * 0.42), (r + 0.015, (x1 - x0) * 0.58)], "Livery", 48))


def dike(part, x0, x1, y0, y1, h=0.9):
    """Mureta de contenção em volta de tanques."""
    for y in (y0, y1):
        span(part, x0 - 0.15, x1 + 0.15, y - 0.15, y + 0.15, D, D + h, "Concrete")
    for x in (x0, x1):
        span(part, x - 0.15, x + 0.15, y0, y1, D, D + h, "Concrete")


def deflector(part, x0, z0, x1, z1, y0, y1, slot="Metal"):
    """Defletor curvo: recebe o jato de cima, em (x0, z0), e o entrega na horizontal, em (x1, z1). Chapa com
    os tubos de água atravessados, as costas fechadas e as nervuras."""
    n = 16
    pts = [(x0 + (x1 - x0) * (1 - math.cos(a)), z0 + (z1 - z0) * math.sin(a)) for a in (math.pi / 2 * k / n for k in range(n + 1))]
    for (xa, za), (xb, zb) in zip(pts, pts[1:]):
        nrm = Vector((za - zb, 0.0, xb - xa))
        if nrm.z < 0:
            nrm = -nrm
        if nrm.x > 0:
            nrm.x = -nrm.x
        part.quad([(xa, y0, za), (xb, y0, zb), (xb, y1, zb), (xa, y1, za)], slot, normal=nrm)
        nn = nrm.normalized() * 0.5
        part.quad([(xa - nn.x, y0, za - nn.z), (xb - nn.x, y0, zb - nn.z), (xb - nn.x, y1, zb - nn.z), (xa - nn.x, y1, za - nn.z)],
                  "Dark", normal=-nrm)
    for k in range(2, n, 2):
        x, z = pts[k]
        part.tube((x, y0, z + 0.05), (x, y1, z + 0.05), 0.09, "Dark", 8)
    return pts


def channel(part, x0, x1, y0, y1, h):
    """Canal do jato sobre o piso: duas paredes que descem para a ponta, e o chão queimado."""
    for y, s in ((y0, -1), (y1, 1)):
        n = 5
        for k in range(n):   # trechos em degraus, como as formas do concreto
            a = x1 + (x0 - x1) * k / n
            b = x1 + (x0 - x1) * (k + 1) / n
            span(part, b, a, y - 0.6 * (s < 0) * 2, y + 0.6 * (s > 0) * 2, D, D + h * (1 - 0.14 * k), "Concrete")
    yc, w = (y0 + y1) / 2, y1 - y0
    part.quad([(x0, yc - w * 0.46, D + 0.012), (x1, yc - w * 0.46, D + 0.012), (x1, yc + w * 0.46, D + 0.012), (x0, yc + w * 0.46, D + 0.012)],
              "Dark", normal=(0, 0, 1))


def road(part, x0, x1, y0, y1):
    """Pista de asfalto, com as bordas pintadas."""
    z = D + 0.006
    part.quad([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], "Dark", normal=(0, 0, 1))
    long_x = x1 - x0 > y1 - y0
    for e in (0.25, -0.25):
        if long_x:
            y = (y0 if e > 0 else y1) + e
            part.quad([(x0, y - 0.07, z + 0.006), (x1, y - 0.07, z + 0.006), (x1, y + 0.07, z + 0.006), (x0, y + 0.07, z + 0.006)], "Body", normal=(0, 0, 1))
        else:
            x = (x0 if e > 0 else x1) + e
            part.quad([(x - 0.07, y0, z + 0.006), (x + 0.07, y0, z + 0.006), (x + 0.07, y1, z + 0.006), (x - 0.07, y1, z + 0.006)], "Body", normal=(0, 0, 1))


def hold_ring(part, x, y, r, z, reach_y, height=0.8):
    """Anel que segura o estágio pelo casco, com quatro vigas até os lados."""
    ri, ro = r + T.CLEAR, r + 0.9
    part.lathe([(ri, z), (ro, z), (ro, z + height), (ri, z + height), (ri, z)], "Accent", 72, offset=(x, y), smooth=False)
    for dx in (-r * 0.7, r * 0.7):
        for s in (-1, 1):
            start = math.sqrt(max((ro - 0.1) ** 2 - dx * dx, 0.0))
            span(part, x + dx - 0.35, x + dx + 0.35, y + s * start, y + s * reach_y, z - 0.6, z + height * 0.7, "Body")


def buttress(part, x0, x1, y, w, z0, z1):
    """Contraforte: uma cunha de concreto encostada em x0, que desce até o piso em x1."""
    ya, yb = y - w / 2, y + w / 2
    for yy, s in ((ya, -1), (yb, 1)):
        part.quad([(x0, yy, z0), (x1, yy, z0), (x1, yy, z0 + 0.5), (x0, yy, z1)], "Concrete", normal=(0, s, 0))
    part.quad([(x0, ya, z1), (x0, yb, z1), (x1, yb, z0 + 0.5), (x1, ya, z0 + 0.5)], "Concrete", normal=(1, 0, 1))
    part.quad([(x1, ya, z0), (x1, yb, z0), (x1, yb, z0 + 0.5), (x1, ya, z0 + 0.5)], "Concrete", normal=(1, 0, 0))


# --- Banco horizontal ---------------------------------------------------------------------------------------

def bench(part, level):
    """O bloco de empuxo e o berço do motor são os mesmos nos três níveis; o que os cerca é reformado."""
    x, y, z = T.BENCH
    # bloco de empuxo, com contrafortes
    span(part, 2.6, 8.0, y - 3.2, y + 3.2, D, D + 4.8, "Concrete")
    for s in (-1, 1):
        buttress(part, 8.0, 9.9, y + s * 2.2, 0.9, D, D + 4.0)
    part.box((2.5, y, z), (0.2, 3.0, 3.0), "Metal")
    # treliça de empuxo: do bloco até o prato atrás do gimbal
    cone = 0.5
    for sy in (-1, 1):
        for sz in (-1, 1):
            part.beam((2.4, y + sy * 1.2, z + sz * 1.2), (cone + 0.12, y + sy * 0.3, z + sz * 0.3), 0.16, "Accent")
    part.transformed(FB.along_x(cone, y, z), lambda: part.lathe([(0.0, 0.0), (0.55, 0.0), (0.55, 0.18), (0.0, 0.18)], "Metal", 32, smooth=False))
    # base do banco e a cela de apoio
    span(part, -3.4, 2.6, y - 1.6, y + 1.6, D, D + 0.5, "Concrete")
    for dx in (-2.6, 1.6):
        for s in (-1, 1):
            part.box((dx, y + s * 1.3, D + 1.0), (0.2, 0.2, 1.2), "Metal")
    for s in (-1, 1):
        part.box((-0.5, y + s * 1.3, D + 1.65), (4.6, 0.2, 0.2), "Metal")
        pipe(part, [(2.2, y + s * 2.4, D + 0.9), (0.9, y + s * 2.4, D + 0.9), (0.9, y + s * 0.8, D + 0.9), (0.9, y + s * 0.8, z - 0.2)], 0.09)
    if level == 1:
        bench_improvised(part, x, y, z)
    else:
        bench_cell(part, x, y, z)


def bench_improvised(part, x, y, z):
    # defletor: uma rampa de concreto com a face queimada
    a, b = (-11.0, D + 0.1), (-16.5, D + 5.4)
    for s in (-1, 1):
        part.quad([(a[0], y + s * 4, D), (b[0], y + s * 4, b[1]), (-18.5, y + s * 4, b[1]), (-20.0, y + s * 4, D)], "Concrete", normal=(0, s, 0))
    part.quad([(a[0], y - 4, D), (a[0], y + 4, D), (b[0], y + 4, b[1]), (b[0], y - 4, b[1])], "Concrete", normal=(1, 0, 1))
    part.quad([(b[0], y - 4, b[1]), (b[0], y + 4, b[1]), (-18.5, y + 4, b[1]), (-18.5, y - 4, b[1])], "Concrete", normal=(0, 0, 1))
    part.quad([(-18.5, y - 4, b[1]), (-18.5, y + 4, b[1]), (-20.0, y + 4, D), (-20.0, y - 4, D)], "Concrete", normal=(-1, 0, 0.3))
    n = Vector((b[1] - a[1], 0, a[0] - b[0])).normalized() * 0.03
    p0, p1 = Vector((-12.0, 0, D + 1.06)), Vector((-15.8, 0, D + 4.72))
    part.quad([p0 + n + Vector((0, y - 2.2, 0)), p0 + n + Vector((0, y + 2.2, 0)), p1 + n + Vector((0, y + 2.6, 0)),
               p1 + n + Vector((0, y - 2.6, 0))], "Dark", normal=(1, 0, 1))
    part.quad([(-11.0, y - 1.8, D + 0.012), (-3.4, y - 0.9, D + 0.012), (-3.4, y + 0.9, D + 0.012), (-11.0, y + 1.8, D + 0.012)], "Dark", normal=(0, 0, 1))
    # toldo de lona sobre quatro postes, com estais
    hx0, hx1, hy, h0, h1 = -2.0, 7.0, 4.6, D + 5.6, D + 7.0
    for sx in (hx0, hx1):
        for s in (-1, 1):
            part.tube((sx, y + s * hy, D), (sx, y + s * hy, h0), 0.07, "Metal", 10)
            part.tube((sx, y + s * hy, h0), (sx + (1.8 if sx > 0 else -1.8), y + s * (hy + 2.0), D), 0.02, "Dark", 6)
            part.box((sx + (1.8 if sx > 0 else -1.8), y + s * (hy + 2.0), D + 0.2), (0.6, 0.6, 0.4), "Concrete")
    for s in (-1, 1):
        nx = 6
        for k in range(nx):   # a lona cede entre os postes
            xa, xb = hx0 + (hx1 - hx0) * k / nx, hx0 + (hx1 - hx0) * (k + 1) / nx
            sag = lambda xx: 0.35 * math.sin(math.pi * (xx - hx0) / (hx1 - hx0))  # noqa: E731
            q = [(xa, y + s * hy, h0 - sag(xa)), (xb, y + s * hy, h0 - sag(xb)), (xb, y, h1 - sag(xb) * 0.5), (xa, y, h1 - sag(xa) * 0.5)]
            part.quad(q, "Livery", normal=(0, s * 0.3, 1))
            part.quad([(a_, b_, c_ - 0.02) for a_, b_, c_ in q], "Livery2", normal=(0, -s * 0.3, -1))
    # barreiras de concreto entre o motor e o controle
    for k in range(6):
        yy = y - 7.5 + k * 3.0
        part.box((15.5, yy, D + 0.2), (0.8, 2.9, 0.4), "Concrete")
        part.box((15.5, yy, D + 0.65), (0.35, 2.9, 0.6), "Concrete")
    # contêineres: controle (com janela, ar e antena) e oficina
    FB.container(part, 28.0, 53.5, D + 0.15, "Livery")
    FB.container(part, 28.0, 60.0, D + 0.15, "Livery2")
    FB.container(part, 28.0, 60.0, D + 2.75, "Body")
    FB.container(part, 28.0, 66.5, D + 0.15, "Accent")
    part.box((24.95, 60.0, D + 4.2), (0.12, 1.7, 1.0), "Glass")
    part.box((24.95, 60.0, D + 1.7), (0.12, 1.7, 0.9), "Glass")
    part.box((31.4, 60.0, D + 4.4), (0.7, 1.0, 0.8), "Metal")
    part.tube((26.0, 60.8, D + 5.3), (26.0, 60.8, D + 8.3), 0.04, "Metal", 8)
    part.lathe([(0.0, D + 5.5), (0.5, D + 5.7), (0.7, D + 6.0), (0.66, D + 6.0), (0.0, D + 5.56)], "Body", 24, offset=(29.0, 60.0))
    for k in range(10):
        part.box((24.2, 57.6 - k * 0.26, D + 2.6 - k * 0.26), (0.9, 0.26, 0.05), "Metal")
    for dx in (-0.45, 0.45):
        part.beam((24.2 + dx, 57.75, D + 2.7), (24.2 + dx, 55.0, D), 0.06, "Metal", height=0.24)
        part.beam((24.2 + dx, 57.75, D + 3.75), (24.2 + dx, 55.0, D + 1.05), 0.05, "Accent")
    part.box((24.2, 59.4, D + 2.75), (1.3, 3.4, 0.08), "Metal")
    for yy in (57.8, 61.0):
        part.box((23.7, yy, D + 1.37), (0.1, 0.1, 2.74), "Metal")
    rail(part, (23.6, 57.8, D + 2.79), (23.6, 61.0, D + 2.79))
    # carreta com os tanques de propelente, e os cilindros de gás
    yt = 74.5
    span(part, -7.0, 7.0, yt - 1.2, yt + 1.2, D + 1.1, D + 1.35, "Accent")
    for wx in (-5.8, -4.5, 5.2):
        for s in (-1, 1):
            part.tube((wx, yt + s * 0.85, D + 0.52), (wx, yt + s * 1.2, D + 0.52), 0.52, "Dark", 20, caps=True)
            part.tube((wx, yt + s * 1.2, D + 0.52), (wx, yt + s * 1.22, D + 0.52), 0.26, "Metal", 12, caps=True)
    for x0, x1, slot in ((-6.6, -0.6, "Body"), (0.4, 6.4, "Metal")):
        part.transformed(FB.along_x(x0, yt, D + 2.45), lambda a=x0, b=x1, c=slot: FB.tank(part, 1.0, b - a, c, 40, welds=False))
        for t in (0.25, 0.75):
            part.box((x0 + (x1 - x0) * t, yt, D + 1.55), (0.25, 1.7, 0.45), "Body")
    for k in range(8):
        FB.tank(part, 0.13, 1.6, "Livery2" if k % 2 else "Body", 14, offset=(9.6 + (k % 4) * 0.32, 71.0 + (k // 4) * 0.32), z0=D, welds=False)
    for dx, s in ((-3.6, -1), (3.4, 1)):
        pipe(part, [(dx, yt - 1.0, D + 1.7), (dx, yt - 2.2, D + 0.12), (dx, y + 4.0, D + 0.12), (2.0, y + 2.6, D + 0.5)], 0.06, "Dark", flanges=False)


def bench_cell(part, x, y, z):
    """Célula de concreto sobre o mesmo banco: paredes, teto com monovia e o silenciador com chaminé."""
    top = D + 8.5
    for s in (-1, 1):
        span(part, -6.0, 9.95, y + s * 6.0, y + s * 7.2, D, top, "Concrete")
        for xx in (-5.0, 0.0, 5.0, 9.2):
            span(part, xx - 0.5, xx + 0.5, y + s * 7.2, y + s * 7.9, D, top - 1.0, "Concrete")
        span(part, -6.0, 9.95, y + s * 7.21, y + s * 7.26, top - 0.95, top - 0.2, "Livery")
    span(part, -6.6, 9.95, y - 7.6, y + 7.6, top, top + 0.8, "Concrete")
    part.box((2.0, y, top - 0.35), (15.0, 0.3, 0.5), "Accent")
    part.box((4.5, y, top - 1.0), (0.9, 0.9, 0.7), "Dark")
    # fundo, com a boca do silenciador
    w = 1.9
    for s in (-1, 1):
        span(part, -6.0, -5.0, y + s * w, y + s * 6.0, D, top, "Concrete")
    span(part, -6.0, -5.0, y - w, y + w, z + w, top, "Concrete")
    span(part, -6.0, -5.0, y - w, y + w, D, z - w, "Concrete")
    # silenciador: tubo de aço com anéis, que entra na chaminé de concreto
    ri, ro = 1.65, 1.9
    part.transformed(FB.along_x(-36.0, y, z), lambda: [part.lathe([p, q], "Metal", 56) for p, q in
                     (((ro, 0.0), (ro, 31.4)), ((ro, 31.4), (ri, 31.4)), ((ri, 31.4), (ri, 0.0)))])
    part.transformed(FB.along_x(-36.0, y, z), lambda: part.lathe([(ri, 22.0), (0.0, 22.0)], "Dark", 40))
    for k in range(9):
        part.transformed(FB.along_x(-33.5 + k * 3.2, y, z), lambda: part.lathe(
            [(ro, 0.0), (ro + 0.28, 0.0), (ro + 0.28, 0.25), (ro, 0.25)], "Livery2", 48, smooth=False))
    for xx in (-29.5, -21.0, -12.0):
        span(part, xx - 0.5, xx + 0.5, y - 1.6, y + 1.6, D, z - 1.4, "Concrete")
    # chaminé: paredes com a boca aberta, filtros acústicos
    cx0, cx1, cy, ht = -43.5, -35.0, 4.2, D + 17.0
    for s in (-1, 1):
        span(part, cx0, cx1, y + s * (cy - 0.8), y + s * cy, D, ht, "Concrete")
    span(part, cx0, cx0 + 0.8, y - cy + 0.8, y + cy - 0.8, D, ht, "Concrete")
    span(part, cx1 - 0.8, cx1, y - cy + 0.8, y + cy - 0.8, D, ht, "Concrete")
    for k in range(6):
        yy = y - cy + 1.5 + k * 1.08
        span(part, cx0 + 0.8, cx1 - 0.8, yy - 0.16, yy + 0.16, ht - 4.0, ht - 0.4, "Metal")
    part.quad([(cx0, y - cy, ht - 4.0), (cx1, y - cy, ht - 4.0), (cx1, y + cy, ht - 4.0), (cx0, y + cy, ht - 4.0)], "Dark", normal=(0, 0, 1))
    for s in (-1, 1):
        span(part, cx0 - 0.04, cx1 + 0.04, y + s * cy, y + s * (cy + 0.05), ht - 2.6, ht - 0.9, "Livery")


# --- Torre do 2º estágio ------------------------------------------------------------------------------------

def stage_tower(part, level):
    x, y, z0 = T.TOWER
    hx, hy = T.TOWER_HALF
    pier, top, step = T.TOWER_PIER, T.TOWER_TOP, T.TOWER_STEP
    # pilares de concreto: duas paredes em X, abertas na frente e atrás
    for s in (-1, 1):
        span(part, -9.4, 9.4, s * 6.4, s * 9.4, D, pier, "Concrete")
        span(part, -9.8, 9.8, s * 6.0, s * 9.8, D, D + 1.5, "Concrete")
        part.box((0.0, s * 9.45, pier - 1.4), (18.8, 0.12, 1.6), "Livery")
    for xx in (-8.4, 8.4):
        span(part, xx - 1.0, xx + 1.0, -6.4, 6.4, pier - 1.6, pier, "Concrete")
    if level == 2:
        pts = deflector(part, 6.2, pier - 2.0, -8.0, D + 1.0, -5.6, 5.6)
        for yy in (-4.5, -1.5, 1.5, 4.5):
            part.beam((6.6, yy, pier - 2.2), (8.6, yy, D + 0.2), 0.35, "Body")
            part.beam((pts[8][0] + 0.6, yy, pts[8][1] - 0.4), (8.0, yy, D + 0.2), 0.30, "Body")
    channel(part, -59.0, -10.0, -7.8, 7.8, 5.0 if level == 2 else 2.4)

    # treliça: pilares, travessas e X nos dois lados e atrás
    n = round((top - pier) / step)
    for sx in (-1, 1):
        for s in (-1, 1):
            part.box((sx * hx, s * hy, (pier + top) / 2), (0.7, 0.7, top - pier), "Body")
    for k in range(n + 1):
        z = pier + k * step
        for s in (-1, 1):
            part.box((0.0, s * hy, z), (2 * hx, 0.45, 0.6), "Body")
        part.box((-hx, 0.0, z), (0.45, 2 * hy, 0.6), "Body")
        if k in (0, n):
            part.box((hx, 0.0, z), (0.45, 2 * hy, 0.6), "Body")
        if k < n and level == 2:
            for s in (-1, 1):
                part.beam((-hx, s * hy, z), (0.0, s * hy, z + step), 0.28, "Accent")
                part.beam((hx, s * hy, z), (0.0, s * hy, z + step), 0.28, "Accent")
                part.beam((-hx, s * hy, z), (-hx, 0.0, z + step), 0.28, "Accent")
    # pisos, abertos para a frente
    r = T.HULL + 0.45
    for k in range(1, n):
        z = pier + k * step
        if z < z0:
            continue
        floor_ring(part, -hx + 0.4, hx - 0.4, -hy + 0.4, hy - 0.4, z, -r, r, -r, r, open_front=True)
    # mesa de empuxo: o anel que segura o estágio pela base
    hold_ring(part, x, y, T.HULL, z0 + 0.1, hy - 0.2)
    for s in (-1, 1):
        part.box((0.0, s * (hy - 0.1), z0 - 0.2), (2 * hx, 0.6, 1.0), "Body")
    stairs(part, 0.0, hy + 2.4, D + 0.1, pier + (n - 1) * step, (pier + (n - 1) * step - D - 0.1) / 9)
    for k in range(1, n):
        span(part, 2.6, 3.8, hy, hy + 1.3, pier + k * step - 0.15, pier + k * step, "Metal")
    if level == 2:
        tower_open_top(part, top, hx, hy)
        pipe(part, [(-3.5, -28.0, 29.6), (-3.5, -28.0, D + 3.0), (-3.5, -10.6, D + 3.0), (-3.5, -10.6, pier - 3.0), (-3.5, -5.8, pier - 3.0)], 0.45, "Livery")
    else:
        tower_enclosed(part, pier, top, hx, hy, z0)


def tower_open_top(part, top, hx, hy):
    """Pórtico no alto, com a monovia em balanço que iça o estágio do carro."""
    for s in (-1, 1):
        for sx in (-1, 1):
            part.beam((sx * hx, s * hy, top), (sx * hx * 0.55, s * 2.2, top + 5.0), 0.45, "Body")
        part.box((4.5, s * 2.2, top + 5.4), (25.0, 0.6, 1.1), "Accent")
        part.beam((hx, s * hy, top), (15.5, s * 2.2, top + 4.9), 0.30, "Body")
    for xx in (-7.5, 4.5, 16.5):
        part.box((xx, 0.0, top + 5.4), (0.5, 4.8, 0.8), "Accent")
    hook(part, 12.5, 0.0, top + 5.9, top - 4.0)
    floor_ring(part, -hx, hx, -hy, hy, top + 0.3, -2.6, 2.6, -2.6, 2.6)


def hook(part, x, y, z, low):
    """Carro da ponte com cabos e gancho."""
    part.box((x, y, z + 0.5), (2.6, 3.6, 1.0), "Livery2")
    part.tube((x, y - 1.0, z + 1.2), (x, y + 1.0, z + 1.2), 0.45, "Dark", 20, caps=True)
    for dx in (-0.3, 0.3):
        for dy in (-0.3, 0.3):
            part.tube((x + dx, y + dy, low + 0.8), (x + dx, y + dy, z), 0.03, "Dark", 6)
    part.box((x, y, low + 0.4), (1.1, 1.1, 0.9), "Accent")
    part.lathe([(0.0, low - 0.9), (0.18, low - 0.8), (0.2, low - 0.2), (0.1, low), (0.0, low)], "Metal", 14, offset=(x, y))


def tower_enclosed(part, pier, top, hx, hy, z0):
    """Reforma do nível 3: a treliça é fechada com painéis lisos e vidro, e o motor passa a soprar num difusor
    de vácuo, que simula a altitude: um tubo que desce, faz a curva e sai para o canal, com ejetores de vapor."""
    e = 0.55
    n = round((top - pier) / T.TOWER_STEP)
    for k in range(n):
        za, zb = pier + k * T.TOWER_STEP + 0.12, pier + (k + 1) * T.TOWER_STEP - 0.12
        for s in (-1, 1):
            for j in range(4):
                xa = -hx - e + (2 * hx + 2 * e) * j / 4
                slot = "Glass" if j == 2 else "Body"
                span(part, xa + 0.08, xa + (2 * hx + 2 * e) / 4 - 0.08, s * (hy + e - 0.12), s * (hy + e), za, zb, slot)
        for j in range(4):
            ya = -hy - e + (2 * hy + 2 * e) * j / 4
            span(part, -hx - e, -hx - e + 0.12, ya + 0.08, ya + (2 * hy + 2 * e) / 4 - 0.08, za, zb, "Body")
        for s in (-1, 1):   # a frente fica aberta no meio, entre duas folhas recolhidas
            span(part, hx + e - 0.12, hx + e, s * (hy + e), s * 4.2, za, zb, "Livery")
            span(part, hx + e, hx + e + 0.14, s * 4.2, s * 4.6, za, zb, "Accent")
    for s in (-1, 1):
        span(part, -hx - e + 0.12, hx + e - 0.12, s * (hy + e - 0.24), s * (hy + e - 0.14), pier, top, "Dark")
    span(part, -hx - e + 0.14, -hx - e + 0.24, -hy - e, hy + e, pier, top, "Dark")
    # cobertura técnica
    span(part, -hx - e - 0.4, hx + e + 5.0, -hy - e - 0.4, hy + e + 0.4, top + 0.3, top + 1.3, "Livery2")
    span(part, -hx + 1.0, hx - 1.0, -hy + 1.5, hy - 1.5, top + 1.3, top + 4.6, "Body")
    span(part, -hx + 0.9, hx - 0.9, -hy + 1.4, hy - 1.4, top + 2.4, top + 3.5, "Glass")
    for yy in (-4.0, 4.0):
        part.lathe([(1.0, top + 4.6), (1.0, top + 5.2), (0.0, top + 5.2)], "Dark", 28, offset=(0.0, yy))
    # difusor: uma célula de vácuo em volta do bocal, o tubo e o cotovelo
    ri, ro = 1.95, 2.25
    bottom = 7.0
    part.lathe([(ro, bottom), (ro, z0 - 1.6)], "Body", 72, offset=(0, 0))
    part.lathe([(ro, z0 - 1.6), (ri, z0 - 1.6)], "Metal", 72, offset=(0, 0))
    part.lathe([(ri, z0 - 1.6), (ri, bottom)], "Dark", 72, offset=(0, 0))
    for z in [bottom + 0.4 + 1.9 * k for k in range(6)]:
        part.lathe([(ro, z), (ro + 0.3, z), (ro + 0.3, z + 0.25), (ro, z + 0.25)], "Metal", 64, smooth=False)
    bend = [Vector((-(4.0 - 4.0 * math.cos(a)), 0.0, bottom - 4.0 * math.sin(a))) for a in (math.pi / 2 * k / 14 for k in range(15))]
    part.sweep([Vector((0, 0, bottom + 0.2))] + bend + [Vector((-4.4, 0, bottom - 4.0))], [ro] * 17, "Body", sides=64)
    part.transformed(FB.along_x(-26.0, 0.0, bottom - 4.0), lambda: [part.lathe([p, q], s, 64) for p, q, s in
                     (((ro, 0.0), (ro, 21.8), "Body"), ((ri, 0.0), (ro, 0.0), "Metal"), ((ri, 8.0), (ri, 0.0), "Dark"), ((0.0, 8.0), (ri, 8.0), "Dark"))])
    for xx in (-22.0, -16.0, -10.0):
        part.transformed(FB.along_x(xx, 0.0, bottom - 4.0), lambda: part.lathe(
            [(ro, 0.0), (ro + 0.4, 0.0), (ro + 0.4, 0.5), (ro, 0.5)], "Accent", 64, smooth=False))
        for s in (-1, 1):
            pipe(part, [(xx + 0.25, s * (ro + 0.2), bottom - 4.0), (xx + 0.25, s * 4.8, bottom - 4.0), (xx + 0.25, s * 4.8, D + 0.5)], 0.22)
        span(part, xx - 1.4, xx - 0.6, -1.8, 1.8, D, D + 0.9, "Concrete")
    pipe(part, [(-9.75, 4.8, D + 0.5), (-21.75, 4.8, D + 0.5), (-21.75, 11.5, D + 0.5), (-21.75, 11.5, D + 6.0), (-21.75, 19.0, D + 6.0), (-21.75, 19.0, D + 4.0)], 0.4, "Livery")


def steam_plant(part):
    """Vapor dos ejetores: três acumuladores deitados e a casa de caldeiras, ao lado do canal."""
    x0, x1, y0, y1 = T.solid("Vapor")
    for k in range(3):
        drum(part, x0 + 1.5, x0 + 17.5, y0 + 3.2 + k * 5.2, 1.9, D + 3.4, "Metal", band=True)
    pipe(part, [(x0 + 19.5, y0 + 3.2, D + 4.0), (x0 + 19.5, y0 + 13.6, D + 4.0)], 0.35, "Livery")
    for k in range(3):
        pipe(part, [(x0 + 17.0, y0 + 3.2 + k * 5.2, D + 4.0), (x0 + 19.5, y0 + 3.2 + k * 5.2, D + 4.0)], 0.22)
    pipe(part, [(-21.75, 19.0, D + 4.0), (x0 + 19.5, y0 + 3.2, D + 4.0)], 0.35, "Livery")
    by = y0 + 17.5
    span(part, x0 + 1.0, x1 - 1.0, by, y1 - 0.5, D, D + 6.0, "Body")
    span(part, x0 + 0.8, x1 - 0.8, by - 0.2, y1 - 0.3, D + 6.0, D + 6.7, "Livery2")
    span(part, x0 + 2.0, x1 - 2.0, by - 0.05, by, D + 3.4, D + 4.8, "Glass")
    for k in range(3):
        xx = x0 + 6.0 + k * 7.0
        part.lathe([(0.6, D + 6.7), (0.6, D + 13.0), (0.5, D + 13.0), (0.5, D + 12.0), (0.0, D + 12.0)], "Metal", 28, offset=(xx, (by + y1) / 2))
        part.lathe([(0.62, D + 11.2), (0.62, D + 12.4)], "Livery", 28, offset=(xx, (by + y1) / 2))


def water_tower(part):
    """Caixa-d'água esferoidal do dilúvio, sobre uma coluna com a saia aberta e seis pernas."""
    x, y = 0.0, -28.0
    zc, r = 33.0, 7.0
    prof = [(r * math.sin(a), zc - 0.72 * r * math.cos(a)) for a in (math.pi * k / 32 for k in range(33))]
    prof[0], prof[-1] = (0.0, zc - 0.72 * r), (0.0, zc + 0.72 * r)
    part.lathe(prof, "Body", 72, offset=(x, y))
    part.lathe([(r + 0.01, zc - 0.9), (r + 0.06, zc), (r + 0.01, zc + 0.9)], "Livery", 72, offset=(x, y))
    part.lathe([(1.1, D), (1.1, zc - 4.6)], "Body", 32, offset=(x, y))
    legs = [(x + 6.4 * math.cos(a), y + 6.4 * math.sin(a)) for a in (math.pi / 3 * k + math.pi / 6 for k in range(6))]
    for i, (lx, ly) in enumerate(legs):
        part.tube((lx, ly, D), (lx, ly, zc - 1.0), 0.30, "Metal", 14)
        part.box((lx, ly, D + 0.3), (1.4, 1.4, 0.6), "Concrete")
        nx, ny = legs[(i + 1) % 6]
        for za, zb in ((D + 1.0, 11.0), (11.0, 21.0), (21.0, 30.5)):
            part.beam((lx, ly, za), (nx, ny, zb), 0.08, "Metal")
            part.beam((nx, ny, za), (lx, ly, zb), 0.08, "Metal")
            part.beam((lx, ly, zb), (nx, ny, zb), 0.22, "Metal")
    zr = zc + 0.72 * r
    part.lathe([(0.0, zr + 0.8), (0.7, zr + 0.6), (0.7, zr - 0.2)][::-1], "Metal", 24, offset=(x, y))


def tank_farm(part):
    """Parque de tanques do nível 2: oxigênio em pé, querosene deitado, e os gases em alta pressão."""
    x0, x1, y0, y1 = T.solid("Tanques")
    dike(part, x0 + 0.5, x0 + 17.0, y0 + 0.5, y1 - 0.5)
    for k, (xx, yy) in enumerate(((x0 + 4.8, y0 + 5.5), (x0 + 12.2, y0 + 5.5), (x0 + 4.8, y0 + 13.5), (x0 + 12.2, y0 + 13.5))):
        vessel(part, xx, yy, 2.2, 12.0)
    for k in range(5):
        for j in range(8):   # vaporizadores de aletas
            part.box((x0 + 3.0 + k * 2.7 + (j - 4) * 0.22, y1 - 3.0, D + 2.2), (0.05, 2.4, 3.4), "Metal")
    dike(part, x0 + 18.5, x1 - 0.5, y0 + 0.5, y1 - 0.5)
    for k in range(2):
        drum(part, x0 + 19.5, x1 - 1.5, y0 + 4.0 + k * 5.6, 2.0, D + 3.2, "Livery2")
    for k in range(6):
        FB.tank(part, 0.45, 6.5, "Metal", 24, offset=(x0 + 21.0 + k * 2.3, y1 - 5.0), z0=D + 0.4, welds=False)
    span(part, x0 + 19.6, x1 - 1.6, y1 - 5.7, y1 - 4.3, D, D + 0.4, "Concrete")
    # as linhas até a torre, sobre cavaletes
    for dx, r in ((0.0, 0.28), (0.9, 0.22), (1.6, 0.12)):
        pipe(part, [(x0 + 17.6 + dx * 0.2, y0 + 2.0, D + 1.0), (6.0 + dx, y0 + 2.0, D + 1.0), (6.0 + dx, y0 + 2.0, D + 3.4), (6.0 + dx, 10.6, D + 3.4),
                    (6.0 + dx, 10.6, 19.0), (6.0 + dx, 8.0, 19.0)], r, "Body" if r > 0.25 else "Metal")
    for yy in (13.0, 17.5):
        for xx in (5.2, 8.4):
            part.box((xx, yy, D + 1.6), (0.2, 0.2, 3.2), "Metal")
        part.box((6.8, yy, D + 3.0), (3.4, 0.2, 0.2), "Metal")


def bunker(part):
    """Casamata de controle: concreto com taludes, fresta de vidro grosso virada para a torre e periscópios."""
    x0, x1, y0, y1 = T.solid("Casamata")
    top = D + 4.6
    ix0, ix1, iy0, iy1 = x0 + 4.0, x1 - 3.0, y0 + 4.0, y1 - 4.0
    # corpo com as laterais em talude
    base = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    crown = [(ix0, iy0), (ix1, iy0), (ix1, iy1), (ix0, iy1)]
    for k, n in enumerate(((0, -1, 1), (1, 0, 1), (0, 1, 1), (-1, 0, 1))):
        a, b, c, d = base[k], base[(k + 1) % 4], crown[(k + 1) % 4], crown[k]
        part.quad([(*a, D), (*b, D), (*c, top), (*d, top)], "Concrete", normal=n)
    part.quad([(*c, top) for c in crown], "Concrete", normal=(0, 0, 1))
    span(part, ix0 - 0.6, ix1, iy0, iy1, top - 0.2, top + 2.4, "Concrete")
    span(part, ix0 - 1.4, ix1 + 0.5, iy0 - 0.6, iy1 + 0.6, top + 2.4, top + 3.0, "Livery2")
    span(part, ix0 - 0.68, ix0 - 0.6, iy0 + 0.8, iy1 - 0.8, top + 0.9, top + 1.7, "Glass")
    for k in range(6):
        yy = iy0 + 0.8 + (iy1 - iy0 - 1.6) * k / 5
        part.box((ix0 - 0.7, yy, top + 1.3), (0.16, 0.14, 1.0), "Metal")
    for yy in (iy0 + 3.0, iy1 - 3.0):
        part.tube((ix0 + 2.0, yy, top + 3.0), (ix0 + 2.0, yy, top + 4.6), 0.16, "Metal", 12)
        part.box((ix0 + 1.9, yy, top + 4.7), (0.6, 0.45, 0.45), "Dark")
    # entrada pelos fundos
    span(part, x1 - 5.0, x1 + 0.2, (y0 + y1) / 2 - 2.0, (y0 + y1) / 2 - 1.5, D, top, "Concrete")
    span(part, x1 - 5.0, x1 + 0.2, (y0 + y1) / 2 + 1.5, (y0 + y1) / 2 + 2.0, D, top, "Concrete")
    span(part, x1 - 5.0, x1 + 0.2, (y0 + y1) / 2 - 2.0, (y0 + y1) / 2 + 2.0, top - 0.5, top, "Concrete")
    part.box((x1 - 0.1, (y0 + y1) / 2, D + 1.6), (0.12, 2.6, 3.2), "Livery")


def carrier_rails(part, x0, x1, y, gauge):
    for s in (-1, 1):
        yy = y + s * gauge / 2
        part.box(((x0 + x1) / 2, yy, D + 0.02), (x1 - x0, 0.40, 0.05), "Metal")
        part.box(((x0 + x1) / 2, yy, D + 0.08), (x1 - x0, 0.08, 0.12), "Metal")


# --- Bancada dupla --------------------------------------------------------------------------------------------

def twin_stand(part):
    """Três pilares de concreto de 100 m com dois vãos: o núcleo pesado e o 1º estágio do Kestrel 9."""
    dx = T.TWIN_DEPTH
    base, top, w = T.TWIN_BASE, T.TWIN_TOP, T.PYLON_W
    z0 = T.TWIN_A[2]
    for i, y in enumerate(T.PYLONS):
        # base alargada e o fuste, com juntas de concretagem
        span(part, -dx - 2.5, dx + 2.5, y - w / 2, y + w / 2, D, base, "Concrete")
        span(part, -dx, dx, y - w / 2, y + w / 2, base, top, "Body")
        for k in range(1, 10):
            z = base + k * (top - base) / 10
            span(part, -dx - 0.03, dx + 0.03, y - w / 2 - 0.03, y + w / 2 + 0.03, z - 0.06, z + 0.06, "Dark")
        # nervura de aresta na cor da empresa e o rasgo de vidro do elevador
        for s in (-1, 1):
            span(part, dx, dx + 0.5, y + s * (w / 2 - 0.9), y + s * w / 2, base, top, "Livery" if i != 1 else "Livery2")
        zg1 = top - 4.0 if i != 1 else top - 18.0
        span(part, dx, dx + 0.12, y - 1.4, y + 1.4, base + 3.0, zg1, "Glass")
        for k in range(int((zg1 - base - 3.0) / 4.0) + 1):
            part.box((dx + 0.12, y, base + 3.0 + k * 4.0), (0.16, 2.9, 0.18), "Metal")
        if i != 1:   # faces de fora: rasgo alto de vidro
            s = -1 if i == 0 else 1
            span(part, -2.0, 2.0, y + s * w / 2, y + s * (w / 2 + 0.1), base + 6.0, top - 8.0, "Glass")
            span(part, -dx, dx, y + s * w / 2, y + s * (w / 2 + 0.12), top - 5.0, top - 1.5, "Livery")
    # base: ponte sobre cada vão, na frente
    for (x, y, _), r, length in ((T.TWIN_A, T.CORE_RADIUS, T.CORE_LENGTH), (T.TWIN_B, T.HULL, K.STAGE1_LENGTH)):
        half = 7.0
        span(part, dx - 3.0, dx + 2.5, y - half, y + half, base - 3.0, base, "Concrete")
        span(part, -dx - 2.5, -dx + 2.0, y - half, y + half, base - 3.0, base, "Concrete")
        pts = deflector(part, dx - 3.4, base - 3.2, -dx - 1.0, D + 1.6, y - half + 0.1, y + half - 0.1)
        for yy in (y - 5.0, y, y + 5.0):
            part.beam((pts[6][0] + 0.8, yy, pts[6][1] - 0.5), (dx - 0.5, yy, D + 0.2), 0.7, "Concrete")
        # coroa de chuveiros do dilúvio em volta da boca
        for s in (-1, 1):
            pipe(part, [(-5.0, y + s * 6.2, base + 0.7), (7.5, y + s * 6.2, base + 0.7)], 0.4, "Livery")
            for k in range(7):
                xx = -4.5 + k * 1.9
                part.beam((xx, y + s * 6.0, base + 0.7), (xx, y + s * 4.4, base + 0.1), 0.22, "Metal")
        # mesa de fixação
        hold_ring(part, x, y, r, z0 + K.S1_GIMBAL_Z + 0.4, half, 1.0)
        # parede de trás e os pisos de trabalho em volta do estágio
        B.wall(part, (-dx + 0.5, y - half), (-dx + 0.5, y + half), base, top, (-1.0, 0.0), "Livery2", B.seeded(f"dupla{y}"))
        B.wall(part, (-dx + 0.5, y - half), (-dx + 0.5, y + half), base, top, (1.0, 0.0), "Body", corrugated=False, inset=-0.2)
        span(part, -dx + 0.3, -dx + 0.46, y - 2.2, y + 2.2, base + 8.0, top - 8.0, "Glass")
        count = int((length - 6.0) / 8.0) + 1
        hole = r + 0.5
        for k in range(count):
            z = z0 + 8.0 + k * 8.0
            span(part, -dx + 0.7, -hole, y - half, y + half, z - 0.4, z, "Metal")
            for s in (-1, 1):
                span(part, -hole, 6.5, y + s * hole, y + s * half, z - 0.4, z, "Metal")
                rail(part, (6.5, y + s * hole, z), (6.5, y + s * half, z))
                rail(part, (-hole, y + s * hole, z), (6.5, y + s * hole, z))
            rail(part, (-hole, y - hole, z), (-hole, y + hole, z))
        # braços de umbilical, do pilar de trás até perto do casco
        for zz in (z0 + length * 0.45, z0 + length * 0.9):
            part.beam((-dx + 0.8, y, zz), (-r - 0.25, y, zz), 1.0, "Accent", height=1.2)
            part.box((-r - 0.2, y, zz), (0.25, 1.4, 1.4), "Dark")
    # ponte do alto, com a faixa e os dois trilhos em balanço
    y0, y1 = T.PYLONS[0] - w / 2, T.PYLONS[-1] + w / 2
    span(part, -dx - 0.6, dx + 0.6, y0 - 0.6, y1 + 0.6, top, top + 1.2, "Livery2")
    for i in (0, 1):
        ya, yb = T.PYLONS[i] + w / 2, T.PYLONS[i + 1] - w / 2
        span(part, dx - 1.2, dx, ya, yb, top - 5.0, top, "Livery")
    span(part, -dx + 2.0, dx - 8.0, T.TWIN_Y - 16.0, T.TWIN_Y + 16.0, top + 1.2, top + 5.4, "Body")
    span(part, -dx + 1.9, dx - 7.9, T.TWIN_Y - 16.1, T.TWIN_Y + 16.1, top + 2.6, top + 4.2, "Glass")
    tower_crane(part, 7.0, T.TWIN_Y, top + 1.2)
    stairs(part, 0.0, y1 + 1.9 + 0.1, D + 0.1, base, (base - D - 0.1) / 6)
    channel(part, -74.0, -dx - 2.5, -118.6, -81.4, 8.0)
    span(part, -73.0, -dx - 2.6, T.TWIN_Y - 0.8, T.TWIN_Y + 0.8, D, D + 6.0, "Concrete")


def tower_crane(part, x, y, z):
    """Guindaste giratório sobre o pilar do meio, com a lança para a frente."""
    mast_top = z + 11.0
    for sx in (-1, 1):
        for sy in (-1, 1):
            part.box((x + sx * 1.2, y + sy * 1.2, (z + mast_top) / 2), (0.35, 0.35, mast_top - z), "Accent")
    for k in range(4):
        za, zb = z + k * 2.75, z + (k + 1) * 2.75
        for s in (-1, 1):
            part.beam((x - 1.2, y + s * 1.2, za), (x + 1.2, y + s * 1.2, zb), 0.16, "Accent")
            part.beam((x + s * 1.2, y - 1.2, za), (x + s * 1.2, y + 1.2, zb), 0.16, "Accent")
    part.lathe([(0.0, mast_top), (1.9, mast_top), (1.9, mast_top + 0.8), (0.0, mast_top + 0.8)], "Dark", 32, offset=(x, y), smooth=False)
    part.box((x + 2.0, y + 2.0, mast_top + 1.9), (2.2, 1.6, 2.2), "Glass")
    zj = mast_top + 1.4
    tip, tail = x + 34.0, x - 13.0
    for s in (-1, 1):
        part.beam((tail, y + s * 0.9, zj), (tip, y + s * 0.9, zj), 0.28, "Accent")
    part.beam((x - 2.0, y, zj + 2.0), (tip, y, zj + 2.0), 0.28, "Accent")
    n = 15
    for k in range(n):
        xa, xb = x - 2.0 + (tip - x + 2.0) * k / n, x - 2.0 + (tip - x + 2.0) * (k + 1) / n
        for s in (-1, 1):
            part.beam((xa, y + s * 0.9, zj), ((xa + xb) / 2, y, zj + 2.0), 0.12, "Accent")
            part.beam((xb, y + s * 0.9, zj), ((xa + xb) / 2, y, zj + 2.0), 0.12, "Accent")
    part.beam((x, y, mast_top + 0.8), (x, y, zj + 7.0), 0.6, "Accent")
    part.tube((x, y, zj + 6.8), (x + 24.0, y, zj + 2.1), 0.06, "Dark", 8)
    part.tube((x, y, zj + 6.8), (tail + 1.0, y, zj + 0.2), 0.06, "Dark", 8)
    part.box((tail + 1.6, y, zj - 0.9), (3.0, 2.2, 2.4), "Concrete")
    hook(part, x + 20.0, y, zj - 1.4, zj - 16.0)


def basin(part):
    """Bacia que recolhe a água do dilúvio, com a borda e a casa de bombas de reúso."""
    x0, x1, y0, y1 = T.solid("Bacia")
    dike(part, x0 + 0.6, x1 - 0.6, y0 + 0.6, y1 - 0.6, 1.4)
    part.quad([(x0 + 1, y0 + 1, D + 0.8), (x1 - 1, y0 + 1, D + 0.8), (x1 - 1, y1 - 1, D + 0.8), (x0 + 1, y1 - 1, D + 0.8)], "Glass", normal=(0, 0, 1))
    for k in range(1, 4):
        yy = y0 + (y1 - y0) * k / 4
        span(part, x0 + 4.0, x1 - 1.0, yy - 0.2, yy + 0.2, D, D + 1.2, "Concrete")


def spheres(part):
    """Duas esferas criogênicas, com as colunas tangentes, e o feixe de linhas até a bancada dupla."""
    x0, x1, y0, y1 = T.solid("Esferas")
    yc, r = (y0 + y1) / 2, 7.6
    for k, xx in enumerate((x0 + 10.5, x1 - 10.5)):
        zc = D + r + 3.2
        ball(part, (xx, yc, zc), r, "Body", 80)
        part.lathe([(r + 0.005, zc - 0.8), (r + 0.05, zc), (r + 0.005, zc + 0.8)], "Livery", 80, offset=(xx, yc))
        for j in range(10):
            a = 2 * math.pi * j / 10
            px, py = xx + (r + 0.05) * math.cos(a), yc + (r + 0.05) * math.sin(a)
            part.tube((px, py, D), (px, py, zc), 0.28, "Metal", 14, caps=True)
            b = 2 * math.pi * (j + 1) / 10
            qx, qy = xx + (r + 0.05) * math.cos(b), yc + (r + 0.05) * math.sin(b)
            part.tube((px, py, D + 0.6), (qx, qy, zc - 2.0), 0.05, "Metal", 8)
            part.tube((qx, qy, D + 0.6), (px, py, zc - 2.0), 0.05, "Metal", 8)
        part.box((xx, yc, zc + r + 0.3), (2.6, 2.6, 0.2), "Metal")
        for s in (-1, 1):
            rail(part, (xx - 1.3, yc + s * 1.3, zc + r + 0.4), (xx + 1.3, yc + s * 1.3, zc + r + 0.4))
        pipe(part, [(xx, yc, zc - r), (xx, yc, D + 1.4), (xx, y0 - 1.5, D + 1.4)], 0.35, "Body")
    dike(part, x0 + 0.6, x1 - 0.6, y0 + 0.6, y1 - 0.6, 1.0)
    for dz, rr, s in ((0.0, 0.4, "Body"), (1.0, 0.3, "Metal")):
        pipe(part, [(x0 + 10.5, y0 - 1.5, D + 1.4 + dz), (-10.0, y0 - 1.5, D + 1.4 + dz), (-10.0, y0 - 1.5, T.TWIN_BASE + 2.0 + dz),
                    (-10.0, T.PYLONS[-1] + T.PYLON_W / 2 - 0.2, T.TWIN_BASE + 2.0 + dz)], rr, s)


def deluge_tanks(part):
    """Os dois reservatórios do dilúvio de alta vazão, a casa de bombas e as adutoras."""
    x0, x1, y0, y1 = T.solid("Agua")
    yc = (y0 + y1) / 2
    r, h = 8.0, 15.0
    for xx in (x0 + 9.0, x1 - 9.0):
        part.lathe([(r, D), (r, D + h)], "Livery2", 96, offset=(xx, yc))
        part.lathe([(r, D + h), (0.0, D + h + 1.6)], "Body", 96, offset=(xx, yc))
        part.lathe([(r + 0.03, D + h - 3.4), (r + 0.03, D + h - 1.2)], "Livery", 96, offset=(xx, yc))
        for z in (D + 3.0, D + 6.0, D + 9.0):
            part.lathe([(r, z), (r + 0.12, z), (r + 0.12, z + 0.2), (r, z + 0.2)], "Metal", 96, offset=(xx, yc), smooth=False)
        n = 28   # escada em espiral
        for k in range(n):
            a = -0.5 + k * 0.085
            part.box((xx + (r + 0.6) * math.cos(a), yc + (r + 0.6) * math.sin(a), D + 0.4 + k * h / n), (1.0, 0.75, 0.06), "Metal", rotation_z=a)
            part.box((xx + (r + 1.05) * math.cos(a), yc + (r + 1.05) * math.sin(a), D + 0.95 + k * h / n), (0.05, 0.05, 1.1), "Accent", rotation_z=a)
    for k, xx in enumerate((x0 + 9.0, x1 - 9.0)):
        ym = y0 - 1.2 - k * 2.2
        pipe(part, [(xx, yc - r + 0.2, D + 1.3), (xx, ym, D + 1.3), (10.0 - k * 3.0, ym, D + 1.3), (10.0 - k * 3.0, ym, T.TWIN_BASE + 0.7),
                    (10.0 - k * 3.0, T.PYLONS[-1] + T.PYLON_W / 2 - 0.2, T.TWIN_BASE + 0.7)], 0.8, "Livery")


def ops_center(part, bounds):
    """Centro de operações: base de concreto e um volume de vidro em balanço, virado para −X."""
    x0, x1, y0, y1 = bounds
    span(part, x0 + 7.0, x1 - 1.0, y0 + 3.0, y1 - 3.0, D, D + 5.0, "Livery2")
    for k in range(9):
        yy = y0 + 5.0 + (y1 - y0 - 10.0) * k / 8
        span(part, x0 + 6.9, x0 + 7.0, yy - 1.3, yy + 1.3, D + 0.6, D + 4.2, "Glass")
    span(part, x0 + 2.2, x1, y0, y1, D + 5.0, D + 5.8, "Body")
    z1, z2 = D + 5.8, D + 13.0
    # fachada inclinada de vidro
    part.quad([(x0 + 2.6, y0 + 0.4, z1), (x0 + 2.6, y1 - 0.4, z1), (x0, y1 - 0.4, z2), (x0, y0 + 0.4, z2)], "Glass", normal=(-1, 0, -0.3))
    for s, y in ((-1, y0 + 0.4), (1, y1 - 0.4)):
        part.quad([(x0 + 2.6, y, z1), (x1 - 6.0, y, z1), (x1 - 6.0, y, z2), (x0, y, z2)], "Glass", normal=(0, s, 0))
        for k in range(1, 5):
            xx = x0 + 2.6 + k * 3.1
            part.box((xx, y, (z1 + z2) / 2), (0.10, 0.16, z2 - z1), "Metal")
    n = 20
    for k in range(n + 1):
        yy = y0 + 0.4 + (y1 - y0 - 0.8) * k / n
        part.beam((x0 + 2.55, yy, z1), (x0 - 0.05, yy, z2), 0.10, "Metal", height=0.18)
    part.beam((x0 + 1.25, y0 + 0.4, (z1 + z2) / 2), (x0 + 1.25, y1 - 0.4, (z1 + z2) / 2), 0.14, "Metal")
    span(part, x1 - 6.0, x1 - 0.4, y0 + 0.4, y1 - 0.4, z1, z2, "Body")
    span(part, x1 - 0.4, x1 - 0.3, y0 + 4.0, y1 - 4.0, z1 + 1.5, z1 + 3.4, "Glass")
    span(part, x0 - 1.4, x1 + 0.2, y0 - 0.6, y1 + 0.6, z2, z2 + 0.9, "Livery")
    span(part, x0 + 4.0, x1 - 4.0, y0 + 5.0, y1 - 5.0, z2 + 0.9, z2 + 1.0, "Concrete")
    for yy in (y0 + 10.0, y1 - 10.0):
        part.box((x1 - 8.0, yy, z2 + 1.9), (4.5, 3.4, 1.8), "Metal")
        part.lathe([(1.1, z2 + 2.8), (1.1, z2 + 3.2), (0.0, z2 + 3.2)], "Dark", 28, offset=(x1 - 8.0, yy))
    yc = (y0 + y1) / 2   # antena de telemetria
    part.tube((x1 - 9.0, yc, z2 + 0.9), (x1 - 9.0, yc, z2 + 4.0), 0.4, "Body", 20)
    rot = Matrix.Translation((x1 - 9.0, yc, z2 + 4.6)) @ Matrix.Rotation(math.radians(-50), 4, "Y")
    dish = [(2.6 * t, 0.9 * t * t) for t in (k / 10 for k in range(11))]
    part.transformed(rot, lambda: (part.lathe(dish, "Body", 48), part.lathe([(r, z + 0.05) for r, z in reversed(dish)], "Body", 48),
                                   part.tube((0, 0, 0.1), (0, 0, 1.9), 0.06, "Metal", 8), part.box((0, 0, 2.0), (0.4, 0.4, 0.4), "Dark")))


# --- Montagem por nível -----------------------------------------------------------------------------------------

def build_level(level):
    part = artlib.Part(T.asset(level))
    B.slab(part, T.footprint(level), f"bancada{level}")
    bench(part, level)
    if level == 1:
        road(part, 16.6, 22.0, 41.0, 83.0)
    if level >= 2:
        stage_tower(part, level)
        water_tower(part)
        tank_farm(part)
        bunker(part)
        carrier_rails(part, 10.5, 65.0, T.TOWER[1], 5.0)
        road(part, 27.0, 34.0, 8.0, 83.0)
    if level >= 3:
        steam_plant(part)
        twin_stand(part)
        basin(part)
        spheres(part)
        deluge_tanks(part)
        ops_center(part, T.solid("Controle"))
        for (_, y, _), g in ((T.TWIN_A, 7.0), (T.TWIN_B, 5.0)):
            carrier_rails(part, 18.0, 105.0, y, g)
        road(part, 99.0, 105.0, -78.0, 83.0)
        road(part, 34.0, 99.0, 70.0, 77.0)
    for i, (x, y, top) in enumerate(T.masts(level)):
        mast(part, x, y, top, lights=i < len(T.MASTS[1]))
    check_clearance(part, level)
    m = K.FBX_MIRROR_Y
    obj = part.build(mirror_y=m)
    for bay in T.bays(level):
        artlib.socket(obj, f"{T.SOCKET_PREFIX}{bay.name}", (bay.x_engines, bay.y, bay.rocket.axis_z), m)
    for name, (loc, _) in T.logo_sockets(level).items():
        artlib.socket(obj, name, loc, m)
    return obj


def check_clearance(part, level):
    """Nenhum vértice entra no motor deitado, nos estágios em pé nem nos bocais, e nada passa pela frente (+X)
    do estágio, por onde ele entra."""
    vac = K.HARRIER1_VAC
    tests = [("motor do banco", "x", T.BENCH, K.HARRIER1.exit_radius + 0.05, K.HARRIER1.exit_z, 0.35)]
    if level >= 2:
        tests += [("2º estágio", "z", T.TOWER, T.HULL, 0.02, K.STAGE2_LENGTH), ("bocal de vácuo", "z", T.TOWER, vac.exit_radius + 0.05, vac.exit_z, 0.0)]
    if level >= 3:
        tests += [("núcleo pesado", "z", T.TWIN_A, T.CORE_RADIUS, 0.0, T.CORE_LENGTH), ("1º estágio", "z", T.TWIN_B, T.HULL, 0.0, K.STAGE1_LENGTH)]
    for name, axis, (cx, cy, cz), r, a, b in tests:
        near, where = 99.0, None
        for v in part.bm.verts:
            p = v.co
            along = p.x - cx if axis == "x" else p.z - cz
            if a < along < b:
                d = math.hypot(p.y - cy, p.z - cz) if axis == "x" else math.hypot(p.x - cx, p.y - cy)
                if d < near:
                    near, where = d, tuple(round(c, 2) for c in p)
        print(f"N{level} folga {name}: {near - r:+.3f} m")
        if near < r - 1e-3:
            raise SystemExit(f"N{level}: vértice dentro de {name}, em {where}")
        if axis == "z" and b > 1.0:   # entrada pela frente: um corredor da largura do estágio
            for f in part.bm.faces:
                c = f.calc_center_median()
                if cx + r + 1.0 < c.x < cx + 20.0 and abs(c.y - cy) < r and cz + a + 4.0 < c.z < cz + b:
                    raise SystemExit(f"N{level}: entrada de {name} obstruída em {tuple(round(k, 1) for k in c)}")


# --- Revisão ------------------------------------------------------------------------------------------------------

def load(name):
    bpy.ops.import_scene.fbx(filepath=str(OUT / f"{name}.fbx"))
    mesh = None
    for o in list(bpy.context.selected_objects):
        if o.type == "MESH":
            mesh = o
        else:
            o.hide_render = True
    return mesh


def stand_stage(name, engine, spot):
    """Um estágio em pé na posição de teste, com os motores. Devolve os objetos, para mostrar e esconder."""
    from build_mirante1 import place  # noqa: PLC0415
    base = Matrix.Translation(B.at(*spot))
    mesh = load(name)
    mesh.matrix_world = base @ mesh.matrix_world
    eng = load(engine)
    eng.hide_render = True
    bpy.context.view_layer.update()
    before = set(bpy.data.objects)
    for s in [c for c in mesh.children if c.name.startswith("SOCKET_Engine")]:
        place(eng, Matrix.Translation(s.matrix_world.translation) @ eng.matrix_world)
    return [mesh] + [o for o in bpy.data.objects if o not in before]


def review(objs):
    shoot = B.review_scene(objs, sun_yaw=-35.0)
    eng = load("SM_Harrier1")
    eng.matrix_world = Matrix.Translation(B.at(*T.BENCH)) @ Matrix.Rotation(math.radians(90), 4, "Y") @ eng.matrix_world
    s2 = stand_stage("SM_Kestrel9_Stage2", "SM_Harrier1Vac", T.TOWER)
    s1 = stand_stage("SM_Kestrel9_Stage1", "SM_Harrier1", T.TWIN_B)
    shots = {
        1: [("N1", (42.0, 112.0, 34.0), (2.0, 61.0, 0.0), 28), ("N1_motor", (-13.0, 46.0, 5.5), (3.0, 61.0, 2.6), 26, 0.5)],
        2: [("N2", (112.0, 118.0, 70.0), (-4.0, 12.0, 12.0), 26), ("N2_torre", (-46.0, -40.0, 14.0), (2.0, -2.0, 22.0), 24, 0.6),
            ("N2_celula", (-62.0, 104.0, 26.0), (-14.0, 58.0, 4.0), 28)],
        3: [("N3", (175.0, 150.0, 115.0), (-12.0, -42.0, 32.0), 26), ("N3_dupla", (96.0, -78.0, 18.0), (0.0, -99.0, 52.0), 20, 0.8),
            ("N3_vacuo", (-58.0, 42.0, 24.0), (-4.0, 4.0, 18.0), 24, 0.3), ("N3_jato", (-112.0, -158.0, 34.0), (-8.0, -98.0, 40.0), 22, 0.6),
            ("N3_cima", (-9.0, -26.0, 400.0), (-9.0, -25.9, 0.0), 34)],
    }
    # sem place(): ele faz uma cópia que continua visível, e cada nível aparecia por cima do seguinte
    for o in objs:
        o.hide_render = False
        level = next(n for n in T.LEVELS if o.name == T.asset(n))
        for q in s2:
            q.hide_render = level < 2
        for q in s1:
            q.hide_render = level < 3
        for name, *view in shots[level]:
            shoot(OUT / f"review_teststand_{name}.png", *view)
        o.hide_render = True


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    artlib.reset_scene()
    OUT.mkdir(parents=True, exist_ok=True)
    built = []
    for level in T.LEVELS:
        obj = build_level(level)
        built.append(obj)
        lo = [min(v.co[i] for v in obj.data.vertices) for i in range(3)]
        hi = [max(v.co[i] for v in obj.data.vertices) for i in range(3)]
        print(f"{obj.name:16s} tri={artlib.triangle_count(obj):8d}  slots={[m.name for m in obj.data.materials]}"
              f"  min={[round(c, 3) for c in lo]} max={[round(c, 3) for c in hi]}")
        if "--no-export" not in args:
            print("  ->", export(obj))
        for child in obj.children:
            child.name = f"{obj.name}:{child.name}"
    if "--review" in args:
        review(built)


if __name__ == "__main__":
    main()
