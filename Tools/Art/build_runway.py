"""Gera a pista de pouso da Arraia (SM_Runway) e a folha da porta do hangar (SM_Runway_HangarDoor), e exporta um FBX por peça em Intermediate/Art/.

    blender -b -P Tools/Art/build_runway.py               # só os FBX
    blender -b -P Tools/Art/build_runway.py -- --review   # FBX e Intermediate/Art/Imagens/revisao/base/pista/review_runway_*.png (--shots=a,b escolhe)

Confere as folhas da porta correndo sem bater, a Arraia passando pela porta e cabendo no hangar, e o encaixe de todas as partes. Medidas em
runway_params.py; regras em docs/Arte/ContratoDeModelagem.md, seção Pista de pouso.
"""

import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artlib  # noqa: E402
import build_gaviao as GV  # noqa: E402
import build_hangar as B  # noqa: E402
import build_rocket_parts as G  # noqa: E402
import encaixe  # noqa: E402
import kestrel9_params as K  # noqa: E402
import runway_params as P  # noqa: E402
from build_kestrel9 import export  # noqa: E402
from lab_props import solid_lathe  # noqa: E402

OUT = B.OUT
TAU = 2 * math.pi
D = P.D
PROBLEMS = []
Tr = Matrix.Translation


def flat(p, x0, x1, y0, y1, slot, z=0.0, panel=0.0):
    p.quad([(x0, y0, D + z), (x1, y0, D + z), (x1, y1, D + z), (x0, y1, D + z)], slot, normal=(0, 0, 1), panel=panel)


# --- O piso -----------------------------------------------------------------------------------------------------------------------------------------

def inside(x, y, rects, skip=None):
    return any(r is not skip and r[0] - 1e-6 <= x <= r[1] + 1e-6 and r[2] - 1e-6 <= y <= r[3] + 1e-6 for r in rects)


def skirt(p, rects):
    """O talude 1:1 em volta da união dos retângulos: em cada borda, só os trechos que dão para fora. As pontas de cada trecho descem alargadas, para
    fechar as quinas de fora; nas de dentro, as sobras ficam por baixo do vizinho."""
    s = D + P.SKIRT_DEPTH
    zb = -P.SKIRT_DEPTH
    for r in rects:
        x0, x1, y0, y1 = r
        for a, b, out in (((x0, y0), (x1, y0), (0, -1)), ((x1, y0), (x1, y1), (1, 0)), ((x1, y1), (x0, y1), (0, 1)), ((x0, y1), (x0, y0), (-1, 0))):
            n = max(2, int(math.dist(a, b) / 0.5))
            pts = [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(n + 1)]
            ext = [not inside(x + out[0] * 0.05, y + out[1] * 0.05, rects, r) for x, y in pts]
            k = 0
            while k < n:                        # os trechos de fora, de ponta a ponta
                if not (ext[k] and ext[k + 1]):
                    k += 1
                    continue
                j = k
                while j < n and ext[j] and ext[j + 1]:
                    j += 1
                pa, pb = Vector((*pts[k], 0)), Vector((*pts[j], 0))
                d = (pb - pa).normalized()
                o = Vector((*out, 0))
                qa, qb = pa - d * s + o * s, pb + d * s + o * s
                p.quad([(pa.x, pa.y, D), (pb.x, pb.y, D), (qb.x, qb.y, zb), (qa.x, qa.y, zb)], "Concrete", normal=(out[0], out[1], 1.0))
                k = j


def concrete(p, r, tile, seed):
    """Placas de concreto, com a variação de cada placa."""
    x0, x1, y0, y1 = r
    rng = B.seeded(seed)
    nx, ny = max(1, math.ceil((x1 - x0) / tile[0])), max(1, math.ceil((y1 - y0) / tile[1]))
    for i in range(nx):
        for j in range(ny):
            a, b = x0 + (x1 - x0) * i / nx, x0 + (x1 - x0) * (i + 1) / nx
            c, d = y0 + (y1 - y0) * j / ny, y0 + (y1 - y0) * (j + 1) / ny
            flat(p, a, b, c, d, "Concrete", panel=rng.random())


def asphalt(p, r, seed, slot="Dark"):
    x0, x1, y0, y1 = r
    rng = B.seeded(seed)
    n = max(1, math.ceil((x1 - x0) / 40.0))
    for i in range(n):
        flat(p, x0 + (x1 - x0) * i / n, x0 + (x1 - x0) * (i + 1) / n, y0, y1, slot, panel=rng.random() * 0.4)


# --- A pista ----------------------------------------------------------------------------------------------------------------------------------------

def runway_surface(p):
    L2, W2 = P.LENGTH / 2, P.WIDTH / 2
    concrete(p, (-L2, L2, -W2, W2), (15.0, 7.5), "pista")
    for s in (-1, 1):
        asphalt(p, (-L2, L2, s * W2, s * P.HALF) if s > 0 else (-L2, L2, -P.HALF, -W2), f"acostamento{s}")
        r = (L2, L2 + P.BLAST, -P.HALF, P.HALF) if s > 0 else (-L2 - P.BLAST, -L2, -P.HALF, P.HALF)
        asphalt(p, r, f"escape{s}")
        for k in range(6):                      # as divisas amarelas da área de escape, apontando para a cabeceira
            x = s * (L2 + 12.0 + k * 18.0)
            for w in (-1, 1):
                pts = [(x, w * 0.0), (x + s * 9.0, w * 0.0), (x + s * 9.0 + s * 18.0, w * 22.0), (x + s * 18.0, w * 22.0)]
                p.quad([(a, b, D + 0.012) for a, b in pts], "GlossYellow", normal=(0, 0, 1))
    for y in (-W2 + 0.5, W2 - 0.5):             # as faixas de borda
        flat(p, -L2, L2, y - 0.45, y + 0.45, "Body", 0.012)
    x = -L2 + 12.0
    while x + 30.0 < L2 - 12.0:                 # o eixo tracejado
        flat(p, x, x + 30.0, -0.45, 0.45, "Body", 0.012)
        x += 50.0
    for s in (-1, 1):
        e = s * L2
        for k in range(8):                      # a faixa de cabeceira, o "piano"
            for w in (-1, 1):
                y = w * (1.8 + k * 3.6)
                flat(p, e - s * 36.0 if s > 0 else e + 6.0, e - s * 6.0 if s > 0 else e + 36.0, y - 0.9, y + 0.9, "Body", 0.012)
        flat(p, min(e, e - s * 1.8), max(e, e - s * 1.8), -W2 + 1.0, W2 - 1.0, "Body", 0.012)       # a barra de cabeceira
        for d0, n, wid in ((150.0, 3, 1.8), (300.0, 2, 1.8), (600.0, 2, 1.8), (750.0, 1, 1.8), (900.0, 1, 1.8)):    # a zona de toque
            for w in (-1, 1):
                for q in range(n):
                    y = w * (5.0 + q * 3.0)
                    a = e - s * d0
                    flat(p, min(a, a - s * 22.5), max(a, a - s * 22.5), y - wid / 2, y + wid / 2, "Body", 0.012)
        a = e - s * 400.0                       # o ponto de mira
        for w in (-1, 1):
            flat(p, min(a, a - s * 60.0), max(a, a - s * 60.0), w * 6.5 - 5.0, w * 6.5 + 5.0, "Body", 0.012)


def lamp(p, x, y, h=0.36, slot="LightPanel"):
    """Uma luz de borda: o pé quebrável, a caixa e a lente."""
    p.tube((x, y, D), (x, y, D + h - 0.10), 0.045, "Metal", 10, caps=True)
    p.tube((x, y, D + h - 0.12), (x, y, D + h - 0.08), 0.06, "Accent", 12, caps=True)
    p.transformed(Tr((x, y, D)), lambda: solid_lathe(p, [(0.0, h - 0.10), (0.075, h - 0.10), (0.07, h - 0.02), (0.0, h)], slot, 16))


def inset(p, x, y, slot="LightPanel"):
    """Uma luz embutida no piso: o aro de aço e a lente."""
    p.transformed(Tr((x, y, D)), lambda: (solid_lathe(p, [(0.0, 0.0), (0.19, 0.0), (0.17, 0.018), (0.0, 0.02)], "Metal", 16),
                                          p.box((0.0, 0.0, 0.021), (0.12, 0.05, 0.006), slot)))


def sign(p, x, y, w, face, way=-1):
    """Uma placa de orientação, baixa e quebrável: os pés, a caixa e a face na cor da regra (vermelha, obrigatória; amarela, de posição). A face olha
    para `way` em Y."""
    for dx in (-w / 2 + 0.3, w / 2 - 0.3):
        p.tube((x + dx, y, D), (x + dx, y, D + 0.45), 0.04, "Metal", 10, caps=True)
    p.box((x, y, D + 0.95), (w, 0.30, 1.0), "Dark")
    p.box((x, y + way * 0.16, D + 0.95), (w - 0.12, 0.02, 0.88), face)
    p.box((x - w / 4, y + way * 0.175, D + 0.95), (w / 2 - 0.4, 0.01, 0.5), "Dark" if face != "Dark" else "GlossYellow")


def runway_lights(p):
    L2, W2 = P.LENGTH / 2, P.WIDTH / 2
    n = int(P.LENGTH / P.EDGE_LIGHTS)
    for k in range(n + 1):
        x = -L2 + P.LENGTH * k / n
        for y in (-W2 - 1.2, W2 + 1.2):
            lamp(p, x, y)
    x = -L2 + 7.5
    while x < L2 - 7.0:
        inset(p, x, 0.75)
        x += P.CENTER_LIGHTS
    for s in (-1, 1):                           # as luzes de cabeceira, de um lado a outro, e as de fim de pista, atrás delas
        for k in range(17):
            y = -W2 + P.WIDTH * k / 16
            inset(p, s * (L2 - 0.6), y)
            if k % 2 == 0:
                lamp(p, s * (L2 + 3.0), y, 0.42)
        a0 = s * (L2 + P.BLAST)                 # as luzes de aproximação, em barras sobre postes, cada vez mais altas
        a, step = P.APPROACH
        k = 1
        while k * step <= a + 1e-6:
            x = a0 + s * k * step
            h = 0.8 + 0.010 * k * step
            for y in (-1.2, 1.2):
                p.tube((x, y, D), (x, y, D + h), 0.07, "GlossWhite" if k % 2 else "GlossRed", 12, caps=True)
                p.box((x, y, D + 0.08), (0.40, 0.40, 0.16), "Concrete")
            half = 3.0 if k % 5 else 15.0       # a cada 150 m, uma barra larga
            p.beam((x, -half, D + h), (x, half, D + h), 0.12, "Metal", height=0.12)
            if half > 3.0:
                for y in (-half, half):
                    p.tube((x, y, D + h), (x, y, D + h - 0.6), 0.05, "Metal", 10, caps=True)
                    p.beam((x, y, D + h - 0.6), (x, y * 0.25, D + h - 0.06), 0.05, "Metal", height=0.05)
            p.tube((x, 0.0, D + h + 0.06), (x, 0.0, D + h + 0.45), 0.04, "Metal", 8, caps=True)        # o flash sequencial, no meio da barra
            p.box((x, 0.0, D + h + 0.55), (0.30, 0.30, 0.22), "GlossWhite")
            p.box((x - s * 0.16, 0.0, D + h + 0.55), (0.02, 0.22, 0.14), "LightPanel")
            q = -half + 0.5
            while q <= half - 0.5 + 1e-6:
                p.box((x, q, D + h + 0.12), (0.22, 0.30, 0.14), "Metal")
                p.box((x - s * 0.12, q, D + h + 0.12), (0.02, 0.24, 0.10), "LightPanel")
                q += 1.0
            k += 1
        e = s * L2                              # as luzes da zona de toque: barras de três, dos dois lados do eixo
        d = P.TDZ[1]
        while d <= P.TDZ[0] + 1e-6:
            for w in (-1, 1):
                for q in (9.0, 10.5, 12.0):
                    inset(p, e - s * d, w * q)
            d += P.TDZ[1]
        for w in (-1, 1):                       # as barras de asa da cabeceira, além das bordas
            for q in range(5):
                lamp(p, e - s * 0.6, w * (W2 + 2.2 + 1.2 * q), 0.40)
        x = P.localizer_x(s)                    # o localizador: a fileira de antenas, o quadro e a casa dos equipamentos
        hw, h = P.LOCALIZER
        for k in range(15):
            y = -hw / 2 + hw * k / 14
            p.tube((x, y, D), (x, y, D + h), 0.05, "Metal", 10, caps=True)
            for z in (0.8, 1.5, 2.2):
                p.beam((x - 0.5, y, D + z), (x + 0.5, y, D + z), 0.05, "GlossWhite", height=0.05)
                p.beam((x - 0.5, y, D + z), (x, y, D + z + 0.30), 0.02, "Metal", height=0.02)
                p.beam((x + 0.5, y, D + z), (x, y, D + z + 0.30), 0.02, "Metal", height=0.02)
        for z in (0.5, h - 0.1):
            p.beam((x, -hw / 2, D + z), (x, hw / 2, D + z), 0.10, "Metal", height=0.10)
        for y in (-hw / 2, -hw / 4, 0.0, hw / 4, hw / 2):
            p.box((x, y, D + 0.08), (0.6, 0.6, 0.16), "Concrete")
        hut = (x, hw / 2 + 3.2)
        p.box((hut[0], hut[1], D + 1.3), (3.0, 4.0, 2.6), "GlossWhite")
        p.box((hut[0], hut[1], D + 2.66), (3.3, 4.3, 0.12), "Metal")
        p.box((hut[0] - s * 1.52, hut[1], D + 1.05), (0.04, 0.9, 2.0), "Dark")
        p.box((hut[0] + s * 1.0, hut[1] - 2.02, D + 1.6), (0.6, 0.04, 0.5), "Metal")
        gx, gy, gh = P.glide_x(s), P.GLIDE[1], P.GLIDE[2]          # a rampa de planeio: o mastro em treliça, as três antenas e a casa
        for k in range(4):
            a = TAU * (k + 0.5) / 4
            p.box((gx + 0.9 * math.cos(a), gy + 0.9 * math.sin(a), D + 0.15), (0.5, 0.5, 0.3), "Concrete")
        import build_support as SP
        SP.lattice(p, (gx, gy, D + 0.3), (gx, gy, D + gh), 1.2, 0.08, 8, "Metal", w1=0.6)
        for z in (gh * 0.35, gh * 0.62, gh * 0.9):
            p.box((gx + 0.6, gy, D + z), (0.15, 1.6, 1.2), "GlossWhite")
            p.box((gx + 0.69, gy, D + z), (0.02, 1.4, 1.0), "Dark")
            p.beam((gx + 0.3, gy, D + z), (gx + 0.53, gy, D + z), 0.08, "Metal", height=0.08)
        p.tube((gx, gy, D + gh), (gx, gy, D + gh + 1.2), 0.03, "Metal", 8, caps=True)
        p.tube((gx, gy, D + gh + 1.2), (gx, gy, D + gh + 1.35), 0.08, "GlossRed", 12, caps=True)
        p.box((gx - 3.0, gy + 2.5, D + 1.3), (2.6, 3.0, 2.6), "GlossWhite")
        p.box((gx - 3.0, gy + 2.5, D + 2.66), (2.9, 3.3, 0.12), "Metal")
        p.box((gx - 3.0, gy + 0.98, D + 1.05), (0.9, 0.04, 2.0), "Dark")
        rng = B.seeded(f"pneus{s}")             # as marcas de pneu, escuras, onde as rodas tocam
        for k in range(46):
            a = e - s * rng.uniform(150.0, 650.0)
            ln = rng.uniform(8.0, 45.0)
            y = rng.choice((-1, 1)) * rng.uniform(1.6, 7.5)
            wdt = rng.uniform(0.25, 0.7)
            flat(p, min(a, a - s * ln), max(a, a - s * ln), y - wdt / 2, y + wdt / 2, "Dark", 0.007, rng.random())
        px = P.papi_x(s)                        # as luzes de rampa: quatro caixas, cada uma com a lente
        for k in range(4):
            x = px + (k - 1.5) * 3.2
            y = P.PAPI_Y
            for dx in (-0.5, 0.5):
                p.tube((x + dx, y, D), (x + dx, y, D + 0.6), 0.05, "Metal", 10, caps=True)
            p.box((x, y, D + 0.8), (1.6, 1.0, 0.50), "Body")
            p.box((x - s * 0.81, y, D + 0.8), (0.02, 0.70, 0.30), "LightPanel")
            p.box((x, y, D + 1.08), (1.7, 1.1, 0.06), "Metal")


# --- O taxiamento e o pátio --------------------------------------------------------------------------------------------------------------------

def taxiway(p):
    x0, x1, y0, y1 = P.TAXI
    w = P.TAXI_W / 2
    asphalt(p, (-w, w, y0, y1), "taxi")
    for s in (-1, 1):
        asphalt(p, (min(s * w, s * (w + P.TAXI_SHOULDER)), max(s * w, s * (w + P.TAXI_SHOULDER)), y0, y1), f"taxiacost{s}", "Concrete")
        flat(p, min(s * (w - 0.2), s * (w - 0.35)), max(s * (w - 0.2), s * (w - 0.35)), y0, y1, "GlossYellow", 0.012)       # as bordas
    flat(p, -0.075, 0.075, y0 - 32.0, y1, "GlossYellow", 0.013)                   # o eixo, que entra na pista e faz a curva
    for k in range(17):                         # a curva do eixo para a pista, para os dois lados
        a0, a1 = math.pi / 2 * k / 17, math.pi / 2 * (k + 1) / 17
        for s in (-1, 1):
            c = (s * 32.0, y0)
            pa = (c[0] - s * 32.0 * math.cos(a0), c[1] - 32.0 * math.sin(a0))
            pb = (c[0] - s * 32.0 * math.cos(a1), c[1] - 32.0 * math.sin(a1))
            d = Vector((pb[0] - pa[0], pb[1] - pa[1], 0)).normalized()
            n = Vector((-d.y, d.x, 0)) * 0.075
            p.quad([(pa[0] - n.x, pa[1] - n.y, D + 0.013), (pb[0] - n.x, pb[1] - n.y, D + 0.013), (pb[0] + n.x, pb[1] + n.y, D + 0.013), (pa[0] + n.x, pa[1] + n.y, D + 0.013)], "GlossYellow", normal=(0, 0, 1))
    yh = y0 + 30.0                              # a faixa de espera, antes de entrar na pista
    for k, y in enumerate((yh, yh + 0.45)):
        flat(p, -w + 0.4, w - 0.4, y - 0.075, y + 0.075, "GlossYellow", 0.012)
    for y in (yh + 1.35, yh + 1.80):
        x = -w + 0.4
        while x + 1.0 < w - 0.4:
            flat(p, x, x + 1.0, y - 0.075, y + 0.075, "GlossYellow", 0.012)
            x += 2.0
    y = y0 + 2.0
    while y < y1 - 2.0:                         # as luzes verdes do eixo, a cada 15 m
        inset(p, 0.35, y, "GlossGreen")
        y += 15.0
    for k in range(4):                          # e na curva até o eixo da pista, dos dois lados
        a = math.pi / 2 * (k + 0.5) / 4
        for s in (-1, 1):
            inset(p, s * 32.0 - s * 32.0 * math.cos(a) + 0.35 * s, y0 - 32.0 * math.sin(a), "GlossGreen")
    x = -w + 1.5
    while x < w - 1.0:                          # a barra de parada vermelha, na faixa de espera
        inset(p, x, yh - 1.0, "GlossRed")
        x += 3.0
    for s in (-1, 1):                           # as luzes de guarda, piscantes, e as placas da faixa de espera
        gx = s * (w + P.TAXI_SHOULDER - 0.7)     # no acostamento do taxiamento, onde há piso
        p.tube((gx, yh + 3.0, D), (gx, yh + 3.0, D + 0.6), 0.06, "Metal", 10, caps=True)
        p.box((gx, yh + 3.0, D + 0.85), (0.5, 0.30, 0.4), "Dark")
        for dx in (-0.12, 0.12):
            p.transformed(Tr((gx + dx, yh + 2.85, D + 0.85)) @ Matrix.Rotation(math.pi / 2, 4, "X"), lambda: solid_lathe(p, [(0.0, 0.0), (0.09, 0.0), (0.09, 0.03), (0.0, 0.05)], "GlossYellow", 16))
        sign(p, s * (w + P.TAXI_SHOULDER / 2 - 0.3), yh + 6.0, 3.4, "GlossRed")
        sign(p, s * (w + P.TAXI_SHOULDER / 2 - 0.3), y1 - 20.0, 2.6, "GlossYellow")
    y = y0 + 6.0
    while y < y1:                               # as luzes azuis de borda
        for s in (-1, 1):
            lamp(p, s * (w + 1.2), y, 0.30, "GlossBlue")
        y += 30.0


def apron(p):
    concrete(p, P.APRON, (7.5, 7.5), "patio")
    concrete(p, P.PAD, (6.0, 6.0), "piso")
    sx, sy = P.ARRAIA_STAND
    flat(p, sx - 0.075, sx + 0.075, P.APRON[2], sy + 6.0, "GlossYellow", 0.012)          # a linha de entrada até a vaga, e a barra de parada
    flat(p, sx - 3.0, sx + 3.0, sy - 0.15, sy + 0.15, "GlossYellow", 0.012)
    for s in (-1, 1):                           # o contorno da vaga, para a envergadura
        flat(p, s * 7.0 - 0.075, s * 7.0 + 0.075, sy - 14.0, sy + 2.0, "Body", 0.012)
    hx = P.ARRAIA_HANGAR[0]
    flat(p, hx - 0.075, hx + 0.075, sy + 8.0, P.APRON[3], "GlossYellow", 0.012)           # a linha do reboque até o hangar
    flat(p, min(hx, sx), max(hx, sx), sy + 7.925, sy + 8.075, "GlossYellow", 0.012)
    x0, x1, y0, y1 = P.APRON                    # as luzes azuis de borda do pátio, fora da entrada do taxiamento e do piso dos prédios
    for k in range(int((x1 - x0) / 20) + 1):
        x = x0 + 20.0 * k
        if abs(x) > P.TAXI[1] + 2.0:
            lamp(p, x, y0 + 1.0, 0.30, "GlossBlue")
    for k in range(1, int((y1 - y0) / 20)):
        for x in (x0 + 1.0, x1 - 1.0):
            lamp(p, x, y0 + 20.0 * k, 0.30, "GlossBlue")
    for k, x in enumerate((-110.0, -60.0, 60.0, 110.0)):          # os mastros de iluminação do pátio
        y = P.APRON[2] + 8.0 if abs(x) > 80 else P.APRON[3] - 8.0
        if P.HANGAR[0] - 2 < x < P.HANGAR[1] + 2 and y > P.APRON[3] - 10:
            y = P.APRON[3] - 14.0
        p.box((x, y, D + 0.3), (1.6, 1.6, 0.6), "Concrete")
        p.tube((x, y, D + 0.6), (x, y, D + 22.0), 0.22, "GlossWhite", 20, caps=True)
        p.tube((x, y, D + 21.0), (x, y, D + 22.4), 0.3, "Metal", 20, caps=True)
        for a in (0.0, TAU / 3, 2 * TAU / 3):
            c = Vector((x, y, D + 22.2)) + Vector((math.cos(a), math.sin(a), 0)) * 0.55
            p.box(c, (0.55, 0.40, 0.30), "Metal", rotation_z=a)
            p.box(c + Vector((0, 0, -0.16)), (0.48, 0.34, 0.02), "LightPanel", rotation_z=a)


# --- Os prédios --------------------------------------------------------------------------------------------------------------------------------------

def hangar(p):
    """O hangar da Arraia: pórtico de aço com o teto em arco, a parede de chapas, o vão da porta com os trilhos e o letreiro, e o interior."""
    x0, x1, y0, y1, H = P.HANGAR
    wall = 8.0                                  # a altura das paredes; o arco sobe até H
    rng = B.seeded("hangar-arraia")
    n = 10
    for i in range(n + 1):                      # os pórticos, por dentro, em arco
        y = y0 + 0.6 + (y1 - y0 - 1.2) * i / n
        pts = [(x0 + 0.3, y, D), (x0 + 0.3, y, D + wall)] + [((x0 + x1) / 2 - (x1 - x0 - 0.6) / 2 * math.cos(math.pi * t / 10), y, D + wall + (H - wall) * math.sin(math.pi * t / 10)) for t in range(11)] + [(x1 - 0.3, y, D + wall), (x1 - 0.3, y, D)]
        for a, b in zip(pts, pts[1:]):
            p.beam(a, b, 0.4, "Metal", height=0.5, up=(0, 1, 0))
    roof = lambda t: ((x0 + x1) / 2 - (x1 - x0) / 2 * math.cos(math.pi * t), D + wall + (H - wall) * math.sin(math.pi * t))  # noqa: E731
    for i in range(20):                         # o teto, em faixas, com as claraboias no meio
        t0, t1 = i / 20, (i + 1) / 20
        (xa, za), (xb, zb) = roof(t0), roof(t1)
        slot = "Glass" if i in (8, 11) else "GlossWhite"
        p.quad([(xa, y0, za), (xb, y0, zb), (xb, y1, zb), (xa, y1, za)], slot, normal=((xa + xb) / 2 - (x0 + x1) / 2, 0, 4.0), panel=rng.random() * 0.3)
        p.quad([(xa, y0, za - 0.05), (xb, y0, zb - 0.05), (xb, y1, zb - 0.05), (xa, y1, za - 0.05)], "Metal", normal=(-((xa + xb) / 2 - (x0 + x1) / 2), 0, -4.0))
    for x, way in ((x0, -1), (x1, 1)):          # as paredes dos lados, de chapas com as nervuras
        p.quad([(x, y0, D), (x, y1, D), (x, y1, D + wall), (x, y0, D + wall)], "GlossWhite", normal=(way, 0, 0))
        p.quad([(x - way * 0.05, y0, D), (x - way * 0.05, y1, D), (x - way * 0.05, y1, D + wall), (x - way * 0.05, y0, D + wall)], "Metal", normal=(-way, 0, 0))
        for k in range(1, 14):
            y = y0 + (y1 - y0) * k / 14
            p.box((x + way * 0.05, y, D + wall / 2), (0.10, 0.12, wall), "Metal")
        p.box((x + way * 0.04, (y0 + y1) / 2, D + wall - 1.5), (0.06, y1 - y0 - 4.0, 0.9), "Glass")       # a faixa de janelas
        p.box((x + way * 0.05, (y0 + y1) / 2, D + 0.6), (0.08, y1 - y0, 1.2), "Concrete")                  # o rodapé de concreto
    dx0, dx1 = (x0 + x1) / 2 - P.HANGAR_DOOR[0] / 2, (x0 + x1) / 2 + P.HANGAR_DOOR[0] / 2
    dh = P.HANGAR_DOOR[1]
    for ya, way in ((y0, -1), (y1, 1)):         # a frente (com o vão da porta) e o fundo
        lo = D + dh if way < 0 else D           # na frente, embaixo da altura da porta, ficam o vão e as duas partes do lado dele
        prof = [(x0, D + wall)] + [roof(t / 20) for t in range(21)] + [(x1, D + wall)]
        p.quad([(x0, ya, lo), (x1, ya, lo), (x1, ya, D + wall), (x0, ya, D + wall)], "GlossWhite", normal=(0, way, 0))
        for (xa, za), (xb, zb) in zip(prof[1:], prof[2:-1]):      # o arco, acima das paredes
            p.quad([(xa, ya, D + wall), (xb, ya, D + wall), (xb, ya, zb), (xa, ya, za)], "GlossWhite", normal=(0, way, 0))
        if way < 0:                             # as duas partes da frente ao lado do vão, até a altura da parede
            for a, b in ((x0, dx0), (dx1, x1)):
                p.quad([(a, ya, D), (b, ya, D), (b, ya, D + dh), (a, ya, D + dh)], "GlossWhite", normal=(0, -1, 0))
            g = P.DOOR_GAP
            p.beam((x0, ya - g, D + dh + 0.35), (x1, ya - g, D + dh + 0.35), 0.6, "Metal", height=0.7)              # a viga do trilho de cima, sobre as folhas
            p.box(((x0 + x1) / 2, ya - g - 0.32, D + dh + 0.35), (x1 - x0, 0.04, 0.36), "Livery")
            for k in range(13):                 # as mãos-francesas que seguram a viga na parede, fora do vão
                xs = x0 + 0.2 + (x1 - x0 - 0.4) * k / 12
                if dx0 - 0.3 < xs < dx1 + 0.3:
                    continue
                p.beam((xs, ya, D + dh + 0.35), (xs, ya - g + 0.28, D + dh + 0.35), 0.25, "Metal", height=0.30)
                p.beam((xs, ya, D + dh - 1.2), (xs, ya - g + 0.28, D + dh + 0.1), 0.12, "Metal", height=0.12)
            p.box(((x0 + x1) / 2, ya - g, D + 0.02), (x1 - x0, 0.30, 0.04), "Metal")         # o trilho de baixo
            p.box(((x0 + x1) / 2, ya - 0.06, D + dh + 3.2), (14.0, 0.12, 2.0), "Body")        # o painel do letreiro
    concrete(p, (x0 + 0.3, x1 - 0.3, y0 + 0.3, y1 - 0.3), (6.0, 6.0), "hangar-piso")
    flat(p, P.ARRAIA_HANGAR[0] - 0.075, P.ARRAIA_HANGAR[0] + 0.075, y0, P.ARRAIA_HANGAR[1] + 4.0, "GlossYellow", 0.012)
    for s in (-1, 1):                           # as plataformas de manutenção, nos lados da vaga
        xs = P.ARRAIA_HANGAR[0] + s * 9.5
        for k in range(4):
            for q in (-1, 1):
                p.tube((xs + q * 0.9, y0 + 8.0 + k * 5.0, D), (xs + q * 0.9, y0 + 8.0 + k * 5.0, D + 3.0), 0.06, "GlossYellow", 10, caps=True)
        p.box((xs, y0 + 15.5, D + 3.05), (2.2, 16.0, 0.10), "Metal")
        for q in (-1, 1):
            p.beam((xs + q * 1.05, y0 + 7.5, D + 4.1), (xs + q * 1.05, y0 + 23.5, D + 4.1), 0.04, "GlossYellow", height=0.04)
            for k in range(5):
                p.tube((xs + q * 1.05, y0 + 7.5 + 4.0 * k, D + 3.1), (xs + q * 1.05, y0 + 7.5 + 4.0 * k, D + 4.12), 0.02, "GlossYellow", 8, caps=True)
    for k in range(4):                          # as luminárias do teto
        for q in (-1, 1):
            c = Vector(((x0 + x1) / 2 + q * 12.0, y0 + 6.0 + k * 10.0, 0))
            z = roof(0.5 + q * 12.0 / (x1 - x0) * 0.6)[1] - 0.6
            p.box((c.x, c.y, z), (1.2, 0.5, 0.15), "Metal")
            p.box((c.x, c.y, z - 0.08), (1.1, 0.4, 0.02), "LightPanel")
            p.tube((c.x, c.y, z + 0.07), (c.x, c.y, roof(0.5 + q * 12.0 / (x1 - x0) * 0.6)[1] - 0.04), 0.012, "Dark", 6)


def tower(p):
    """A torre de controle: o fuste de concreto com a escada, a cabine de vidro inclinado, a passarela, as antenas e o farol."""
    x0, x1, y0, y1, H = P.TOWER
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    p.box((cx, cy, D + 2.0), (x1 - x0, y1 - y0, 4.0), "Concrete")           # a base, com a sala dos equipamentos
    p.box((cx, y0 - 0.02, D + 1.2), (3.0, 0.04, 2.4), "Dark")
    p.box((cx, cy, D + 4.0 + (H - 6.0) / 2), (5.0, 5.0, H - 6.0), "Concrete")
    for k in range(6):                          # as janelas da escada
        p.box((cx, cy - 2.52, D + 6.0 + k * 3.0), (0.8, 0.05, 1.6), "Glass")
    ri, ro, z0, z1 = 4.0, 5.2, D + H - 2.0, D + H + 2.2
    solid_lathe(p, [(0.0, z0 - 0.4), (ro + 0.4, z0 - 0.4), (ro + 0.4, z0), (0.0, z0)], "Concrete", 8, offset=(cx, cy))       # a laje da cabine
    for k in range(8):                          # a cabine de vidro, inclinada para fora
        a0, a1 = TAU * (k + 0.5) / 8, TAU * (k + 1.5) / 8
        lo = [(cx + ri * math.cos(a), cy + ri * math.sin(a), z0) for a in (a0, a1)]
        hi = [(cx + ro * math.cos(a), cy + ro * math.sin(a), z1) for a in (a0, a1)]
        p.quad([lo[0], lo[1], hi[1], hi[0]], "Glass", normal=(math.cos((a0 + a1) / 2), math.sin((a0 + a1) / 2), -0.2))
        p.tube(lo[0], hi[0], 0.06, "Metal", 8, caps=True)
        p.beam(lo[0], lo[1], 0.10, "Metal", height=0.12)
        p.beam(hi[0], hi[1], 0.10, "Metal", height=0.12)
    solid_lathe(p, [(0.0, z1), (ro + 0.8, z1), (ro + 0.8, z1 + 0.5), (0.0, z1 + 0.6)], "Dark", 8, offset=(cx, cy))      # o teto, com o beiral
    for k in range(16):                         # a grade do teto
        a = TAU * k / 16
        p.tube((cx + (ro + 0.6) * math.cos(a), cy + (ro + 0.6) * math.sin(a), z1 + 0.5), (cx + (ro + 0.6) * math.cos(a), cy + (ro + 0.6) * math.sin(a), z1 + 1.5), 0.03, "Metal", 8, caps=True)
    p.lathe([(ro + 0.6, z1 + 1.45), (ro + 0.6, z1 + 1.55)], "Accent", 32, offset=(cx, cy))
    p.tube((cx + 2.0, cy, z1 + 0.55), (cx + 2.0, cy, z1 + 6.5), 0.08, "Metal", 12, caps=True)        # o mastro do anemômetro e o farol
    p.tube((cx + 2.0, cy - 0.6, z1 + 6.3), (cx + 2.0, cy + 0.6, z1 + 6.3), 0.03, "Metal", 8, caps=True)
    for y in (-0.6, 0.6):
        p.transformed(Tr((cx + 2.0, cy + y, z1 + 6.3)), lambda: solid_lathe(p, [(0.0, -0.08), (0.09, -0.08), (0.09, 0.08), (0.0, 0.08)], "GlossWhite", 12))
    p.transformed(Tr((cx - 2.0, cy, z1 + 0.55)), lambda: (solid_lathe(p, [(0.0, 0.0), (0.5, 0.0), (0.5, 0.5), (0.0, 0.5)], "Metal", 16),
                                                        p.transformed(Tr((0, 0, 0.5)), lambda: (p.lathe([(0.75 * math.cos(t), 0.75 * math.sin(t)) for t in (math.pi / 2 * k / 10 for k in range(11))][::-1], "GlossWhite", 32),
                                                                                                 p.lathe([(0.0, 0.0), (0.75, 0.0)], "Metal", 32)))))      # o radome, fechado embaixo
    p.tube((cx, cy + 2.5, z1 + 0.55), (cx, cy + 2.5, z1 + 3.2), 0.05, "Metal", 10, caps=True)
    p.tube((cx, cy + 2.5, z1 + 3.2), (cx, cy + 2.5, z1 + 3.5), 0.12, "GlossRed", 16, caps=True)


def offices(p):
    """O prédio dos pilotos e dos passageiros: a sala de espera envidraçada para o pátio, a marquise, a entrada e as máquinas no teto."""
    x0, x1, y0, y1, H = P.OFFICES
    cx = (x0 + x1) / 2
    p.box((cx, (y0 + y1) / 2 + 0.3, D + H / 2), (x1 - x0, y1 - y0 - 0.6, H), "Body")
    p.box((cx, y0 + 0.28, D + H / 2 - 0.3), (x1 - x0 - 2.0, 0.06, H - 1.6), "Glass")         # a frente de vidro
    for k in range(13):
        x = x0 + 1.0 + (x1 - x0 - 2.0) * k / 12
        p.box((x, y0 + 0.25, D + H / 2 - 0.3), (0.12, 0.14, H - 1.6), "Metal")
    p.box((cx, (y0 + y1) / 2, D + H + 0.2), (x1 - x0 + 0.6, y1 - y0 + 0.6, 0.4), "Concrete")
    p.box((cx, y0 - 2.0, D + 3.6), (14.0, 4.6, 0.25), "GlossWhite")                          # a marquise da entrada
    for x in (cx - 6.5, cx + 6.5):
        p.tube((x, y0 - 4.0, D), (x, y0 - 4.0, D + 3.5), 0.10, "Metal", 12, caps=True)
    p.box((cx, y0 - 0.2, D + 1.3), (3.0, 0.08, 2.6), "Dark")
    p.box((cx, y0 - 4.31, D + 3.6), (14.0, 0.02, 0.18), "Livery")
    for k in range(3):                          # as máquinas do ar-condicionado no teto
        x = x0 + 8.0 + k * 12.0
        p.box((x, y1 - 4.0, D + H + 1.0), (3.0, 2.0, 1.2), "Metal")
        for q in (-0.7, 0.7):
            p.transformed(Tr((x + q, y1 - 4.0, D + H + 1.6)), lambda: solid_lathe(p, [(0.0, 0.0), (0.55, 0.0), (0.55, 0.03), (0.0, 0.03)], "Dark", 20))


def windsock_pads(p):
    for x, y in P.WINDSOCKS:
        p.box((x, y, D + 0.15), (1.4, 1.4, 0.30), "Concrete")


def body(p):
    rects = P.slabs()
    runway_surface(p)
    runway_lights(p)
    taxiway(p)
    apron(p)
    for r in rects[4:]:                         # as faixas das luzes e as bases das luzes de rampa e das birutas
        concrete(p, r, (6.0, 6.0), f"base{r[0]:.0f}")
    skirt(p, rects)
    hangar(p)
    tower(p)
    offices(p)
    windsock_pads(p)


def door(p):
    """Uma folha da porta do hangar: o quadro de aço, as chapas onduladas, a faixa de janelas, as rodas embaixo e a guia em cima. O pivô é o canto de
    baixo, do lado de −X; a folha vai em +X, e fica no plano y = 0 (a frente, em −Y)."""
    w = P.HANGAR_DOOR[0] / P.DOOR_LEAVES
    h = P.HANGAR_DOOR[1] - 0.05
    t = 0.30
    p.box((w / 2, 0, 0.30 + h / 2), (w - 0.04, t, h - 0.6), "Metal")
    for k in range(int(w / 0.25)):              # as chapas onduladas da frente
        x = 0.15 + k * 0.25
        if x > w - 0.15:
            break
        p.box((x, -t / 2 - 0.02, 0.30 + h / 2), (0.10, 0.04, h - 0.7), "GlossWhite")
    p.box((w / 2, -t / 2 - 0.045, 0.30 + h * 0.62), (w - 0.6, 0.02, 0.9), "Glass")
    p.box((w / 2, -t / 2 - 0.045, 0.30 + h * 0.22), (w - 0.6, 0.02, 0.35), "Livery")
    for x in (0.06, w - 0.06):
        p.box((x, 0, 0.30 + h / 2), (0.12, t + 0.06, h - 0.6), "Dark")
    for x in (0.9, w / 2, w - 0.9):             # as rodas no trilho de baixo e a guia no de cima
        p.box((x, 0, 0.20), (0.50, 0.24, 0.20), "Metal")
        p.transformed(Tr((x, 0, 0.12)) @ Matrix.Rotation(math.pi / 2, 4, "X"), lambda: solid_lathe(p, [(0.0, -0.06), (0.12, -0.06), (0.12, 0.06), (0.0, 0.06)], "Dark", 16))
        p.box((x, 0, h + 0.05), (0.30, 0.20, 0.20), "Metal")


# --- Conferências e revisão ------------------------------------------------------------------------------------------------------------------------

def door_matrix(k, opened):
    q, _ = P.sockets()[f"Door_{k + 1}"]
    way = -1 if k == 0 else 1
    return Tr(q) @ Tr((way * P.DOOR_TRAVEL * opened, 0, 0))


def check_all(parts):
    def need(what, bad):
        if bad:
            PROBLEMS.append(f"{what}: {bad}")
    PROBLEMS.extend(encaixe.report(parts["Body"]))
    PROBLEMS.extend(encaixe.report(parts["Door"]))
    body = GV.merged([("Body", Matrix(), "")], parts)
    tree = BVHTree.FromBMesh(body)
    for f in (0.0, 0.5, 1.0):
        for k in range(P.DOOR_LEAVES):
            bm = GV.merged([("Door", door_matrix(k, f), "")], parts)
            need(f"a folha {k + 1} da porta, {100 * f:.0f}% aberta, bate no hangar", GV.hits(bm, tree, body, lambda q: q.z < D + 0.45 or q.z > D + P.HANGAR_DOOR[1] - 0.3))
            bm.free()
    # a Arraia, deitada de trem baixado, rebocada da vaga do pátio até a do hangar, com as portas abertas
    import arraia_params as AR
    import build_arraia as BA
    ship = {AR.asset(n): BA.make(n) for n in AR.PIECES}
    doors = GV.merged([("Door", door_matrix(k, 1.0), "") for k in range(P.DOOR_LEAVES)], parts)
    every = GV.merged([("Body", Matrix(), "")], parts)
    sx, sy = P.ARRAIA_STAND
    hx, hy = P.ARRAIA_HANGAR
    path = [(sx, sy), (sx, sy + 8.0), (hx, sy + 8.0), (hx, P.HANGAR[2] - 6.0), (hx, P.HANGAR[2]), (hx, P.HANGAR[2] + 6.0), (hx, hy)]
    for x, y in path:
        lie = Tr((x, y, D + AR.GROUND_X)) @ Matrix.Rotation(math.radians(270.0), 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "Y")
        bm = GV.merged([(AR.asset(n), lie @ m, "") for n, m, g in BA.transforms(gear=1.0)], ship)
        need(f"a Arraia em ({x:.0f}, {y:.0f}) bate no hangar ou no pátio", GV.hits(bm, tree, body, lambda q: q.z < D + 0.02))
        need(f"a Arraia em ({x:.0f}, {y:.0f}) bate nas portas abertas", GV.hits(bm, BVHTree.FromBMesh(doors), doors))
        bm.free()
    lie = Tr((hx, hy, D + AR.GROUND_X)) @ Matrix.Rotation(math.radians(270.0), 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "Y")
    bm = GV.merged([(AR.asset(n), lie @ m, "") for n, m, g in BA.transforms(gear=1.0)], ship)
    top = max(v.co.z for v in bm.verts)
    span = max(v.co.x for v in bm.verts) - min(v.co.x for v in bm.verts)
    print(f"Pista: a Arraia no hangar tem {top - D:.1f} m de altura e {span:.1f} m de envergadura; a porta tem {P.HANGAR_DOOR[1]:.0f} por {P.HANGAR_DOOR[0]:.0f} m")
    for b in (bm, doors, every):
        b.free()
    body.free()


def put(objs, items, base=Matrix()):
    flip = Matrix.Diagonal((1, -1, 1, 1)) if K.FBX_MIRROR_Y else Matrix()
    out = []
    for name, m in items:
        o = bpy.data.objects.new("Vista_" + name, objs[name].data)
        o.matrix_world = flip @ base @ m @ flip
        bpy.context.scene.collection.objects.link(o)
        out.append(o)
    return out


def arraia(objs, where, yaw):
    """A Arraia deitada de barriga no chão (o código faz o mesmo): o nariz para `yaw`."""
    import arraia_params as AR
    import build_arraia as BA
    lie = Tr((*where, D + AR.GROUND_X)) @ Matrix.Rotation(math.radians(yaw), 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "Y")
    items = []
    for n, m, g in BA.transforms(gear=1.0):
        items.append((AR.asset(n), lie @ m))
    return put(objs, items)


def review(objs, arraia_objs):
    shoot = G.big_scene(objs)
    objs.update(arraia_objs)
    socks = P.sockets()
    open_doors = [(P.DOOR_ASSET, door_matrix(k, 1.0)) for k in range(P.DOOR_LEAVES)]
    shut = [(P.DOOR_ASSET, door_matrix(k, 0.0)) for k in range(P.DOOR_LEAVES)]
    sets = {"geral": put(objs, [(P.ASSET, Matrix())] + shut),
            "patio": put(objs, [(P.ASSET, Matrix())] + open_doors) + arraia(objs, socks["Arraia_Stand"][0][:2], 270.0) + arraia(objs, socks["Arraia_Hangar"][0][:2], 270.0)}
    for g in sets.values():
        for o in g:
            o.hide_render = True
    only = next((a.split("=")[1].split(",") for a in sys.argv if a.startswith("--shots=")), [])
    shots = [("geral", (-900.0, -1300.0, 700.0), (300.0, 60.0, 0.0), 30, 0.0), ("cabeceira", (1350.0, -140.0, 45.0), (1700.0, 0.0, 0.0), 30, 0.0, "geral"),
             ("aproximacao", (2050.0, 30.0, 12.0), (1650.0, 0.0, 2.0), 30, 0.1, "geral"), ("luzes", (1170.0, -70.0, 6.0), (1160.0, -40.0, 0.5), 30, 0.1, "geral"),
             ("patio", (120.0, 60.0, 70.0), (-20.0, 260.0, 4.0), 30, 0.0), ("hangar", (-40.0, 200.0, 12.0), (-40.0, 300.0, 6.0), 30, 0.1, "patio"),
             ("torre", (110.0, 250.0, 30.0), (67.0, 291.0, 22.0), 32, 0.1, "patio"), ("taxi", (40.0, 20.0, 18.0), (0.0, 90.0, 0.0), 30, 0.1, "patio"),
             ("toque", (1430.0, -70.0, 22.0), (1150.0, 0.0, 0.0), 30, 0.0, "geral"), ("localizador", (1662.0, -32.0, 7.0), (1632.0, 0.0, 1.6), 30, 0.1, "geral"),
             ("rampa", (1228.0, -152.0, 9.0), (1200.0, -125.0, 7.0), 30, 0.1, "geral"), ("espera", (26.0, 52.0, 5.0), (0.0, 72.0, 0.6), 30, 0.1, "patio")]
    for name, eye, aim, lens, light, *use in shots:
        if only and name not in only:
            continue
        group = sets[use[0] if use else name]
        for o in group:
            o.hide_render = False
        shoot(OUT / f"review_runway_{name}.png", eye, aim, lens, light)
        for o in group:
            o.hide_render = True


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    artlib.reset_scene()
    OUT.mkdir(parents=True, exist_ok=True)
    G.use(G.P.SMALL)
    parts = {"Body": artlib.Part(P.ASSET), "Door": artlib.Part(P.DOOR_ASSET)}       # a Arraia de build_arraia.py entra nas conferências e nas imagens
    body(parts["Body"])
    door(parts["Door"])
    check_all(parts)
    objs = {}
    for key, part in parts.items():
        obj = part.build(mirror_y=K.FBX_MIRROR_Y)
        if key == "Body":
            for s, (q, yaw) in P.sockets().items():
                artlib.socket(obj, s, q, K.FBX_MIRROR_Y, math.radians(yaw))
        objs[obj.name] = obj
        print(f"{obj.name:28s} tri={artlib.triangle_count(obj):8d}  slots={[m.name for m in obj.data.materials]}")
        if "--no-export" not in args:
            export(obj)
        for c in obj.children:
            c.name = f"{obj.name}:{c.name}"
    if PROBLEMS:
        print("Pista fora das medidas:\n  " + "\n  ".join(PROBLEMS))
        if "--force" not in args:
            raise SystemExit(1)
    if "--review" in args:
        import arraia_params as AR
        import build_arraia as BA
        arr = {}
        for n in AR.PIECES:
            o = BA.make(n).build(mirror_y=K.FBX_MIRROR_Y)
            arr[AR.asset(n)] = o
        review(objs, arr)


if __name__ == "__main__":
    main()
