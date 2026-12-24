"""Gera as peças do Tamanduá, a usina de propelente de Marte (SM_Tamandua_*), e exporta um FBX por peça em Intermediate/Art/.

    blender -b -P Tools/Art/build_tamandua.py               # só os FBX
    blender -b -P Tools/Art/build_tamandua.py -- --no-export --check=pecas,casulo     # só algumas conferências, para rodar em partes (--cruzamentos lista as partes que se cruzam)
    blender -b -P Tools/Art/build_tamandua.py -- --review   # FBX e Intermediate/Art/Imagens/revisao/naves/tamandua/review_tamandua_*.png (--shots=a,b escolhe)

As patas são as do Teiú, e o anel da barriga do casulo, o do Jacaré-açu. O corpo é desenhado no sistema do chão (x para a frente, z para cima) e passa
para o da nave no fim. Confere o encaixe de cada peça, as patas, o braço com a broca, a cauda com os radiadores e o cavalete, a antena e as ventoinhas em
todo o curso, tudo no chão, encolhido no casulo, o casulo se abrindo, nas costas da Capivara e na carenagem da Sucuri. Medidas em tamandua_params.py;
regras em docs/Arte/ContratoDeModelagem.md, seção Tamanduá.
"""

import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artlib  # noqa: E402
import build_capivara as BC  # noqa: E402
import build_gaviao as GV  # noqa: E402
import build_hangar as B  # noqa: E402
import build_rocket_parts as G  # noqa: E402
import build_sucuri as BU  # noqa: E402
import build_teiu as T  # noqa: E402
import capivara_params as CP  # noqa: E402
import croc_props as H  # noqa: E402
import encaixe  # noqa: E402
import kestrel9_params as K  # noqa: E402
import ship_props as X  # noqa: E402
import sucuri_params as S  # noqa: E402
import tamandua_params as P  # noqa: E402
import teiu_params as TP  # noqa: E402
from build_kestrel9 import export  # noqa: E402
from croc_props import R, at, disc, drum, rail, sheet  # noqa: E402
from lab_props import solid_lathe  # noqa: E402

OUT = B.OUT
PI, TAU = math.pi, 2 * math.pi
polar = X.polar
PROBLEMS = []
Tr = Matrix.Translation
FLOOR = Tr((P.GROUND, 0, P.ZB)) @ R(-90, "Y")                # do sistema do chão para o da nave
UP = Vector((0, 0, 1))


def along_x(p, x, y, z, build):
    """No sistema do chão: desenha com o eixo Z local ao longo do +X."""
    p.transformed(Tr((x, y, z)) @ R(90, "Y"), build)


def smooth(pts, n=8):
    """Uma curva suave que passa pelos pontos. As tangentes levam em conta o tamanho dos trechos: sem isso, um trecho comprido antes de um curto fazia a
    curva passar do ponto e voltar, num laço."""
    ps = [Vector(q) for q in pts]
    d = [(b - a).length for a, b in zip(ps, ps[1:])]
    v = [(b - a) / L for a, b, L in zip(ps, ps[1:], d)]          # a direção de cada trecho
    m = [v[0]] + [(v[k - 1] * d[k] + v[k] * d[k - 1]) / (d[k - 1] + d[k]) for k in range(1, len(v))] + [v[-1]]
    out = []
    for a, b, ma, mb, L in zip(ps, ps[1:], m, m[1:], d):
        for t in (k / n for k in range(n)):
            out.append((2 * t ** 3 - 3 * t * t + 1) * a + (t ** 3 - 2 * t * t + t) * L * ma + (3 * t * t - 2 * t ** 3) * b + (t ** 3 - t * t) * L * mb)
    return out + [ps[-1]]


def pipe(p, pts, r, slot, clamps=(), flange=True):
    """Um cano ou cabo que sai de uma flange e entra em outra: a curva suave, as duas flanges e as braçadeiras nos pontos `clamps` (frações). Devolve o
    centro de cada braçadeira, para o suporte ficar embaixo dela."""
    c, at = smooth(pts), []
    p.sweep(c, [r] * len(c), slot, sides=12, cap=True)
    for a, b in ((c[0], c[1]), (c[-1], c[-2])) if flange else ():
        d = (b - a).normalized()
        disc(p, a - d * 0.012, d, r * 1.9, 0.045, "Metal", 20)
    for f in clamps:
        k = min(len(c) - 2, max(1, round(f * (len(c) - 1))))
        d = (c[k + 1] - c[k - 1]).normalized()
        p.tube(c[k] - d * 0.025, c[k] + d * 0.025, r * 1.35, "Metal", 16, caps=True)
        at.append(c[k])
    return at


# --- O corpo, no sistema do chão -------------------------------------------------------------------------------------------------------------------------

def frame(p):
    """O quadro: as longarinas dos lados, as travessas em cima e embaixo, com o túnel da cauda no meio, as diagonais, o piso e o colar por onde ela sai."""
    x0, x1 = P.FRAME_X
    top, low, w = P.DECK - 0.12, P.KEEL + 0.07, P.FRAME_Y
    n = 9
    xs = [x0 + (x1 - x0) * k / n for k in range(n + 1)]
    for y in (-w, w):
        p.beam((x0, y, top), (x1, y, top), 0.16, "Metal", height=0.24, up=UP)
        p.beam((x0, y, low), (x1, y, low), 0.12, "Metal", height=0.14, up=UP)
        for k, x in enumerate(xs):
            p.beam((x, y, low), (x, y, top), 0.09, "Metal")
            if k < n:
                a, b = (low, top) if k % 2 else (top, low)
                p.beam((x, y, a), (xs[k + 1], y, b), 0.07, "Metal")
    for k, x in enumerate(xs):
        p.beam((x, -w, top + 0.02), (x, w, top + 0.02), 0.12, "Metal", height=0.16, up=UP)
        p.beam((x, -w, low - 0.01), (x, w, low - 0.01), 0.10, "Metal", height=0.08, up=UP)
    for s in (-1, 1):
        for x in (x0, x1):                       # os nós dos cantos: um bloco fundido onde as três vigas chegam, com os parafusos
            for z, d, h in ((top, 0.21, 0.29), (low, 0.17, 0.20)):
                p.box((x, s * w, z), (d, d, h), "GlossSilver")
                for dz in (-h * 0.30, h * 0.30):
                    for q in (-d * 0.28, d * 0.28):
                        c = Vector((x + q, s * (w + d / 2), z + dz))
                        p.tube(c - Vector((0, s * 0.004, 0)), c + Vector((0, s * 0.014, 0)), 0.014, "Dark", 6, caps=True, smooth=False)
                        c = Vector((x + (d / 2 if x > 0 else -d / 2), s * w + q, z + dz))
                        o = Vector((1 if x > 0 else -1, 0, 0))
                        p.tube(c - o * 0.004, c + o * 0.014, 0.014, "Dark", 6, caps=True, smooth=False)
        for x in (q for q in xs[1:-1] if min(abs(q - g) for g in P.LEG_X) > 0.55):       # as chapas dos outros nós (nos das patas, a chapa do quadril já os cobre)
            for z, up in ((top - 0.19, -1), (low + 0.14, 1)):
                p.box((x, s * (w + 0.052), z), (0.34, 0.016, 0.18), "GlossSilver")
                for q in (-0.12, 0.12):
                    c = Vector((x + q, s * (w + 0.060), z + up * 0.045))
                    p.tube(c - Vector((0, s * 0.004, 0)), c + Vector((0, s * 0.012, 0)), 0.013, "Dark", 6, caps=True, smooth=False)
    for y in (-1.70, 1.70):                      # o piso dos lados, por onde se anda para a manutenção
        for k in range(n):
            p.box(((xs[k] + xs[k + 1]) / 2, y, P.DECK + 0.005), (xs[k + 1] - xs[k] - 0.03, 0.46, 0.03), "Body")
    z = P.BOOM_Z                                 # o colar da cauda, com os roletes que a guiam
    for s in (-1, 1):
        p.box((x0 - 0.02, s * 0.56, z), (0.16, 0.12, 0.98), "Accent")
        p.box((x0 - 0.02, s * 1.24, z + 0.42), (0.12, 1.34, 0.10), "Metal")
        for dz in (-0.02,):
            drum(p, (x0 - 0.02, s * 0.455, z + 0.10 + dz), (x0 - 0.02, s * 0.455, z + 0.24 + dz), 0.05, "Dark", 20)
    p.box((x0 - 0.02, 0, z - 0.47), (0.16, 1.24, 0.10), "Accent")
    p.box((x0 - 0.02, 0, z + 0.44), (0.16, 1.24, 0.10), "Accent")
    p.box((x0 - 0.12, 0.82, z + 0.12), (0.12, 0.36, 0.44), "GlossWhite")                        # a caixa das escovas, que tiram a energia do reator
    p.box((x0 - 0.185, 0.82, z + 0.16), (0.012, 0.22, 0.16), "Livery")
    pipe(p, [(x0 - 0.14, 0.82, z + 0.32), (x0 - 0.14, 0.86, z + 0.60), (x0 + 0.10, 1.30, P.DECK + 0.09), (x0 + 0.75, 1.74, P.DECK + 0.075), (-3.5, 1.80, P.DECK + 0.075), (-3.0, 1.80, P.DECK + 0.075), (-1.6, 1.80, P.DECK + 0.075), (0.8, 1.80, P.DECK + 0.075), (2.6, 1.80, P.DECK + 0.075), (3.1, 1.80, P.DECK + 0.075), (3.45, 1.72, P.DECK + 0.10), (3.80, 1.36, 2.80), (4.02, 1.08, 3.02)],
         0.032, "Dark", (0.32, 0.42, 0.52, 0.62, 0.72))


def tank(p, name, slot, rng):
    """Um tanque deitado: a pele em anéis ou a manta, as cintas, os berços até o quadro, o respiro, o nível e o cano até o peito."""
    y, r, L = P.TANKS[name]
    x0, z = P.TANK_X1 - L, P.TANK_Z
    cap = [(r * math.sin(a), r - r * math.cos(a)) for a in (PI / 2 * k / 14 for k in range(15))]
    out = 1 if y > 0 else -1

    def build():
        p.lathe(cap, slot, 80, panel=rng.random() * 0.3)
        p.lathe([(q, L - h) for q, h in cap[::-1]], slot, 80, panel=rng.random() * 0.3)
        band = [(L / 2 - 0.34, L / 2 + 0.34, "Livery" if name == "lox" else "Accent")]
        if name == "lox":
            X.skin(p, lambda h: r, r, L - r, slot, rng, 0.8, band, 80, vertical=6)
        else:
            X.blanket(p, lambda h: r, r, L / 2 - 0.40, rng, "Foil", 12, 4)
            X.blanket(p, lambda h: r, L / 2 + 0.40, L - r, rng, "Foil", 12, 4)
            p.lathe([(r, r), (r, L - r)], slot, 80)
            p.lathe([(r + 0.012, L / 2 - 0.40), (r + 0.012, L / 2 + 0.40)], "Accent", 80)
        for h in (r, L - r):
            solid_lathe(p, [(r - 0.01, h - 0.05), (r + 0.035, h - 0.05), (r + 0.035, h + 0.05), (r - 0.01, h + 0.05)], "Metal", 80)
        solid_lathe(p, [(0.0, -0.07), (0.17, -0.07), (0.20, 0.02), (0.20, 0.06), (0.0, 0.06)], "Metal", 36)     # a boca de visita
        for k in range(10):
            q = polar(0.14, TAU * k / 10, -0.07)
            p.tube((q[0], q[1], -0.065), (q[0], q[1], -0.085), 0.012, "Dark", 6, caps=True, smooth=False)
    along_x(p, x0, y, z, build)
    n = 9
    xs = [P.FRAME_X[0] + (P.FRAME_X[1] - P.FRAME_X[0]) * k / n for k in range(n + 1)]
    p.beam((2.28, y - r * 0.9, P.DECK - 0.10), (2.28, y + r * 0.9, P.DECK - 0.10), 0.12, "Metal", height=0.16, up=UP)
    for x in (xs[2], xs[4], 2.28):               # os berços, sobre as travessas
        along_x(p, x, y, z, lambda: solid_lathe(p, [(r - 0.01, -0.07), (r + 0.045, -0.07), (r + 0.045, 0.07), (r - 0.01, 0.07)], "Metal", 80))
        p.box((x, y, (P.DECK - 0.03 + z - r) / 2), (0.13, r * 1.25, z - r - P.DECK + 0.13), "Metal")
        for s in (-1, 1):
            p.beam((x, y + s * r * 0.60, P.DECK - 0.03), (x, y + s * r * 0.80, z - r * 0.58), 0.09, "Metal")
    top, xm = z + r, x0 + L / 2
    p.tube((xm - 1.7, y, top - 0.02), (xm - 1.7, y, top + 0.04), 0.10, "Metal", 24, caps=True)               # o respiro
    p.tube((xm - 1.7, y, top + 0.02), (xm - 1.7, y, top + 0.18), 0.045, "GlossSilver", 16, caps=True)
    p.tube((xm - 1.7, y, top + 0.16), (xm - 1.84, y, top + 0.21), 0.034, "Dark", 14, caps=True)
    pipe(p, [(P.TANK_X1 - r - 0.62, y, top - 0.005), (P.TANK_X1 - r - 0.57, y, top + 0.11), (P.TANK_X1 - r + 0.15, y - out * 0.10, top + 0.10), (P.TANK_X1 - 0.10, y - out * 0.35, z + 1.16), (P.CHEST_X[0] + 0.32, y - out * 0.50, z + 1.18)],
         0.045, "GlossSilver")


def chest_r(h):
    prof = CHEST
    for (z0, r0), (z1, r1) in zip(prof, prof[1:]):
        if h <= z1:
            return r0 + (r1 - r0) * (h - z0) / (z1 - z0)
    return prof[-1][1]


CHEST = [(0.0, 0.90), (0.10, 1.14), (0.22, 1.30), (0.36, 1.42), (0.55, P.CHEST_R), (2.20, P.CHEST_R), (2.40, 1.47), (2.58, 1.39), (2.76, 1.27), (2.92, 1.11), (3.05, 0.93), (3.14, 0.77), (3.20, 0.62)]


def chest(p, rng):
    """O peito: a química e a eletrônica sob a pele, com a listra do tamanduá, as entradas de ar, a porta de serviço, os engates das mangueiras e as
    caixas de cima."""
    x0, z = P.CHEST_X[0], P.CHEST_Z

    def build():
        p.lathe([(0.0, 0.0), (CHEST[0][1], 0.0)], "Body", 96)
        X.skin(p, chest_r, 0.0, 3.20, "GlossWhite", rng, 0.64, (), 96, vertical=10)
        p.lathe([(CHEST[-1][1], 3.20), (0.0, 3.20)], "Metal", 64)
        mid = lambda a: 1.22 + 0.42 * math.cos(a)  # noqa: E731                      # a listra desce do ombro para a frente; a = 0 embaixo
        for lo, hi, slot, off in ((-0.38, 0.38, "GlossBlack", 0.016), (-0.50, -0.38, "Body", 0.015), (0.38, 0.50, "Body", 0.015)):
            m = 8
            p.grid([[polar(chest_r(mid(TAU * k / 96) + lo + (hi - lo) * q / m) + off, TAU * k / 96, mid(TAU * k / 96) + lo + (hi - lo) * q / m) for k in range(97)] for q in range(m + 1)], slot)
        X.hatch(p, chest_r, PI / 2 + 0.95, 1.78, 0.66, 0.72)                        # a porta de serviço, no alto do lado
    along_x(p, x0, 0, z, build)
    for x in (4.18, 5.42):                       # os berços do peito
        for s in (-1, 1):
            p.beam((x, s * 0.95, z - 1.10), (x, s * 1.30, P.DECK - 0.03), 0.12, "Metal")
        p.box((x, 0, z - P.CHEST_R + 0.10), (0.16, 1.7, 0.18), "Metal")
        p.beam((x, -1.95, P.DECK - 0.07), (x, 1.95, P.DECK - 0.07), 0.12, "Metal", height=0.14, up=UP)
    fx, fz, fr = P.FAN
    for s in (-1, 1):                            # as entradas de ar: o duto que entra no peito, o fundo e a grade; as pás são outra peça
        m = Tr((fx, s * P.FAN_Y, fz)) @ Vector((0, s, 0)).to_track_quat("Z", "Y").to_matrix().to_4x4()

        def duct():
            solid_lathe(p, [(fr + 0.04, -0.62), (fr + 0.13, -0.62), (fr + 0.13, 0.13), (fr + 0.08, 0.18), (fr + 0.03, 0.13), (fr + 0.03, -0.12)], "Accent", 56)
            p.lathe([(fr + 0.035, -0.115), (0.0, -0.115)], "Dark", 48)
            drum(p, (0, 0, -0.12), (0, 0, -0.055), 0.09, "Metal", 28)
            for q in range(-3, 4):
                w = math.sqrt((fr + 0.045) ** 2 - (q * 0.115) ** 2)
                p.tube((q * 0.115, -w, 0.135), (q * 0.115, w, 0.135), 0.010, "Metal", 8, caps=True)
            p.tube((-fr - 0.04, 0, 0.145), (fr + 0.04, 0, 0.145), 0.010, "Metal", 8, caps=True)
            for k in range(8):
                q = polar(fr + 0.13, TAU * (k + 0.5) / 8, 0.03)
                n = Vector((q[0], q[1], 0)).normalized()
                p.tube(Vector(q) - n * 0.01, Vector(q) + n * 0.014, 0.014, "Dark", 6, caps=True, smooth=False)
        p.transformed(m, duct)
    top = z + P.CHEST_R
    for x, slot in ((4.72, "Livery"), (5.42, "Dark")):                               # as caixas de cima, em fila no meio, longe da porta: o rádio e o comando
        p.box((x, 0, top - 0.01), (0.60, 0.50, 0.26), "GlossWhite")
        p.box((x, 0, top + 0.125), (0.42, 0.34, 0.012), slot)
        for sx in (-0.25, 0.25):
            for sy in (-0.20, 0.20):
                p.tube((x + sx, sy, top + 0.115), (x + sx, sy, top + 0.135), 0.014, "Dark", 6, caps=True, smooth=False)
    ax, az = P.ANTENNA                           # o suporte da antena, atrás da listra
    p.box((ax + 0.10, 0, az - 0.12), (0.34, 0.34, 0.12), "Metal")
    for s in (-1, 1):
        p.box((ax, s * 0.105, az), (0.12, 0.05, 0.22), "Accent")
    p.tube((ax, -0.14, az), (ax, 0.14, az), 0.022, "GlossSilver", 12, caps=True)
    hx, hz = P.HOSE_X, P.HOSE_Z                  # os engates das mangueiras, no lado −Y, com os canos que descem dos tanques por dentro
    p.box((hx, -1.93, hz - 0.02), (0.90, 0.44, 0.66), "GlossWhite")
    p.box((hx, -2.155, hz + 0.24), (0.70, 0.012, 0.07), "Livery")
    for k, slot in enumerate(("GlossSilver", "Accent")):
        c = (hx + P.HOSE_GAP * (k - 0.5), -2.14, hz - 0.03)
        disc(p, c, (0, -1, 0), 0.165, 0.05, "Metal", 32)
        disc(p, c, (0, -1, 0), 0.115, 0.16, slot, 32)
    for s in (-1, 1):                            # as garrafas de gás e as caixas do piso, dos dois lados do peito
        for k in range(3 if s < 0 else 0):
            y, x = -1.80, 2.70 + 0.30 * k
            drum(p, (x, y, P.DECK + 0.01), (x, y, P.DECK + 0.34), 0.115, "GlossSilver", 28)
            drum(p, (x, y, P.DECK + 0.32), (x, y, P.DECK + 0.41), 0.042, "Accent", 18)
        sx = P.SHOULDER[0]                       # os lados do ombro, onde o pescoço gira
        p.box((sx - 0.12, s * 0.64, P.SHOULDER[1]), (0.44, 0.10, 0.66), "Metal")
        drum(p, (sx, s * 0.55, P.SHOULDER[1]), (sx, s * 0.74, P.SHOULDER[1]), 0.36, "Accent", 48)
        seam = [(y, 0.36) for y in (0.56, 0.62, 0.68, 0.73)] + [(0.745, 0.33 - 0.66 * k / 12) for k in range(13)] + [(y, -0.36) for y in (0.73, 0.68, 0.62, 0.56)]
        rim = []                                 # o rebordo parafusado, por onde o ombro entra na pele do peito
        for y, dz in seam:
            want = math.hypot(y, P.SHOULDER[1] + dz - z)
            h = next(k / 200 for k in range(640, 440, -1) if chest_r(k / 200) >= want)
            rim.append(Vector((x0 + h, s * y, P.SHOULDER[1] + dz)))
        p.sweep(rim, [0.035] * len(rim), "Metal", sides=12, cap=True)
    p.box((P.SHOULDER[0] - 0.22, 0, P.SHOULDER[1]), (0.24, 1.30, 0.70), "Metal")


def landers(p):
    """Os quatro motores de pouso, dentro do quadro: duas vigas entre as travessas, a placa de empuxo embaixo delas, o gimbal, e os canos que saem da
    caixa de válvulas e descem pela placa até as bombas."""
    n = 9
    xs = [P.FRAME_X[0] + (P.FRAME_X[1] - P.FRAME_X[0]) * k / n for k in range(n + 1)]
    for x in P.ENGINE_X:
        xa, xb = max(q for q in xs if q < x), min(q for q in xs if q > x)
        for s in (-1, 1):
            y, z = s * P.ENGINE_Y, P.ENGINE_TOP
            for e in (-1, 1):                    # as vigas, de travessa a travessa, com a sapata parafusada em cada ponta
                p.beam((xa, y + e * 0.27, z + 0.20), (xb, y + e * 0.27, z + 0.20), 0.09, "Metal", height=0.14, up=UP)
                for q, o in ((xa, 1), (xb, -1)):
                    p.box((q + o * 0.075, y + e * 0.27, z + 0.20), (0.03, 0.17, 0.19), "GlossSilver")
                    for d in (-0.062, 0.062):
                        for h in (-0.07, 0.07):
                            c = Vector((q + o * 0.090, y + e * 0.27 + d, z + 0.20 + h))
                            p.tube(c - Vector((o * 0.004, 0, 0)), c + Vector((o * 0.012, 0, 0)), 0.011, "Dark", 6, caps=True, smooth=False)
            p.box((x, y, z + 0.115), (0.56, 0.70, 0.04), "Metal")                    # a placa de empuxo
            for e in (-1, 1):
                for q in (-0.22, -0.075, 0.075, 0.22):
                    p.tube((x + q, y + e * 0.315, z + 0.084), (x + q, y + e * 0.315, z + 0.099), 0.014, "Dark", 6, caps=True, smooth=False)
                p.box((x + e * 0.235, y, z + 0.165), (0.03, 0.46, 0.07), "Metal")    # os reforços em cima dela, entre as vigas
            p.transformed(Tr((x, y, z)), lambda: X.gimbal_mount(p, 0.100))
            c = Vector((x, y - s * 0.02, z + 0.225))                                 # a caixa de válvulas, na placa, de onde saem os dois canos
            p.box(c, (0.20, 0.30, 0.18), "GlossWhite")
            for e, slot in ((-1, "GlossSilver"), (1, "Foil")):
                q = Vector((x + e * X.PUMP_X, y, z + 0.13))
                p.sweep([q, q + Vector((0, 0, 0.06)), q + Vector((-e * 0.025, 0, 0.088)), Vector((x + e * 0.095, y, z + 0.225))], [0.024] * 4, slot, sides=14, cap=True)
            X.engine(p, P.LANDER[0], P.LANDER[1], (x, y, z), 4, True)


def hips(p):
    """Os quadris das patas do Teiú, em chapas nas longarinas."""
    for x in P.LEG_X:
        for s in (-1, 1):
            z = P.GROUND - TP.HIP_X
            p.box((x, s * (P.FRAME_Y + 0.115), (z + 0.32 + P.KEEL) / 2), (0.66, 0.08, z + 0.32 - P.KEEL), "Metal")
            for e in (-1, 1):
                p.beam((x + e * 0.28, s * (P.FRAME_Y + 0.05), z - 0.05), (x + e * 0.48, s * P.FRAME_Y, P.DECK - 0.04), 0.08, "Metal")
                xx = x + e * 0.215
                p.box((xx, s * (P.HIP_Y - 0.03), z), (0.06, 0.24, 0.24), "Metal")
                drum(p, (xx - 0.034, s * P.HIP_Y, z), (xx + 0.034, s * P.HIP_Y, z), 0.12, "Accent", 32)
                for dz in (-0.9, 0.24):
                    q = Vector((x + e * 0.26, s * (P.FRAME_Y + 0.15), z + dz))
                    p.tube(q, q + Vector((0, s * 0.024, 0)), 0.02, "Dark", 6, caps=True, smooth=False)
            drum(p, (x - 0.265, s * P.HIP_Y, z), (x + 0.265, s * P.HIP_Y, z), 0.045, "GlossSilver", 20)


def body(p):
    rng = B.seeded("tamandua-corpo")

    def build():
        frame(p)
        tank(p, "lox", "GlossWhite", rng)
        tank(p, "ch4", "Foil", rng)
        chest(p, rng)
        landers(p)
        hips(p)
        for s in (-1, 1):
            rail(p, [(x, s * 1.92, P.DECK - 0.01) for x in (-2.35, -0.9, 0.7, 2.2)] if s < 0 else [(x, s * 1.92, P.DECK - 0.01) for x in (-2.35, -0.9, 0.7, 1.9)], lambda _: UP, off=0.62, r=0.022)
    p.transformed(FLOOR, build)


# --- As peças que se movem, no sistema da nave (o dorso em −X) -----------------------------------------------------------------------------------------------

def fan(p):
    """As pás da entrada de ar: giram em torno do X local, que sai do peito."""
    r = P.FAN[2]

    def build():
        solid_lathe(p, [(0.0, -0.055), (0.10, -0.055), (0.10, 0.04), (0.05, 0.085), (0.0, 0.09)], "Metal", 28)
        for k in range(9):
            a = TAU * k / 9
            t = Vector((-math.sin(a), math.cos(a), 0))
            u = Vector((math.cos(a), math.sin(a), 0))
            q = [u * 0.08 - t * 0.035 + UP * -0.02, u * 0.08 + t * 0.035 + UP * 0.03, u * r * 0.98 + t * 0.11 + UP * 0.035, u * r * 0.98 - t * 0.02 + UP * -0.03]
            p.quad(q, "GlossSilver", normal=(0, 0, 1))
            p.quad([v - UP * 0.006 for v in q], "Metal", normal=(0, 0, -1))
    p.transformed(R(90, "Y"), build)


def limb(p, z0, z1, r0, r1, slot, n, rng):
    """Um trecho do braço ao longo do +Z: a pele em anéis que afina, com os rebites e os cordões."""
    pts = [(r0 + (r1 - r0) * k / n, z0 + (z1 - z0) * k / n) for k in range(n + 1)]
    p.lathe([(0.0, z0), (r0, z0)], "Metal", 48)
    p.lathe([(r1, z1), (0.0, z1)], "Metal", 48)
    for (ra, a), (rb, b) in zip(pts, pts[1:]):
        p.lathe([(ra, a), (rb, b)], slot, 48, panel=rng.random() * 0.5)
        solid_lathe(p, [(rb - 0.01, b - 0.030), (rb + 0.016, b - 0.026), (rb + 0.016, b + 0.026), (rb - 0.01, b + 0.030)] if b < z1 - 0.01 else [(rb - 0.01, b - 0.05), (rb + 0.02, b - 0.05), (rb + 0.02, b), (rb - 0.01, b)], "Metal", 48)
        for k in range(12):
            q = polar(ra + (rb - ra) * 0.12, TAU * (k + 0.5) / 12, a + (b - a) * 0.12)
            d = Vector((q[0], q[1], 0)).normalized()
            p.tube(Vector(q) - d * 0.006, Vector(q) + d * 0.007, 0.009, "Metal", 6, caps=True, smooth=False)


def union(p, x, y, z, way):
    """A junta giratória da mangueira, na ponta do eixo de uma articulação: o tambor e o bocal, virado para ±Z."""
    s = 1 if y > 0 else -1
    drum(p, (x, y - s * 0.02, z), (x, y + s * 0.10, z), 0.085, "GlossSilver", 28)
    disc(p, (x, y + s * 0.05, z + way * 0.06), (0, 0, way), 0.050, 0.07, "Metal", 20)


def neck(p):
    """O pescoço: o tambor do ombro na origem (eixo Y), o tubo, o garfo do cotovelo e a mangueira da água por um lado."""
    L, rng = P.NECK, B.seeded("pescoco")
    drum(p, (0, -0.53, 0), (0, 0.53, 0), 0.40, "Metal", 48)
    limb(p, 0.12, L - 0.44, 0.50, 0.42, "GlossWhite", 4, rng)
    for s in (-1, 1):
        p.box((0, s * 0.45, L - 0.28), (0.44, 0.09, 0.62), "Metal")
        drum(p, (0, s * 0.405, L), (0, s * 0.52, L), 0.30, "Accent", 44)
        for k in range(8):
            q = polar(0.21, TAU * k / 8, 0)
            p.tube((q[0], s * 0.515, L + q[1]), (q[0], s * 0.535, L + q[1]), 0.016, "Dark", 6, caps=True, smooth=False)
    p.box((0, 0, L - 0.47), (0.44, 0.96, 0.10), "Metal")
    drum(p, (0, 0.50, 0), (0, 0.86, 0), 0.10, "Metal", 28)                          # o eixo do ombro, por onde a água entra no peito
    union(p, 0, 0.86, 0, 1)
    union(p, 0, 0.52, L, -1)
    held = pipe(p, [(0, 0.91, 0.12), (0, 0.88, 0.45), (0, 0.64, 1.00), (0, 0.565, 1.60), (0, 0.57, L - 0.12)], 0.038, "Dark", (0.42, 0.66))
    for _, y, z in held:                         # os suportes, embaixo das braçadeiras
        r = 0.50 - 0.08 * (z - 0.12) / (L - 0.56)
        p.box((0, (r + y) / 2 - 0.02, z), (0.06, y - r + 0.02, 0.05), "Metal")


def snout(p):
    """O focinho: o tambor do cotovelo na origem, com os olhos e os faróis, o tubo que afina, o garfo da broca e a mangueira."""
    L, rng = P.SNOUT, B.seeded("focinho")
    drum(p, (0, -0.395, 0), (0, 0.395, 0), 0.38, "GlossWhite", 48)
    limb(p, 0.20, L - 0.30, 0.375, 0.185, "GlossWhite", 7, rng)
    p.lathe([(0.1915, L - 0.62), (0.188, L - 0.36)], "GlossBlack", 48)              # a ponta do focinho, preta
    for s in (-1, 1):
        p.box((0, s * 0.215, L - 0.17), (0.22, 0.06, 0.38), "Metal")
        drum(p, (0, s * 0.185, L), (0, s * 0.275, L), 0.15, "Accent", 36)
        c = Vector((-0.30, s * 0.22, 0.10))      # os olhos: as câmeras que acham o gelo, num pedestal
        p.transformed(Tr(c) @ R(-90, "Y"), lambda: (solid_lathe(p, [(0.0, -0.20), (0.155, -0.20), (0.155, 0.16), (0.135, 0.18)], "GlossWhite", 36), solid_lathe(p, [(0.150, 0.10), (0.170, 0.11), (0.170, 0.15), (0.150, 0.16)], "Metal", 36),
                                                  p.lathe([(0.140 * math.cos(t), 0.17 + 0.12 * math.sin(t)) for t in (PI / 2 * k / 9 for k in range(10))], "Glass", 36)))
        q = Vector((0.02, s * 0.415, 0.42))       # os faróis, embaixo dos olhos
        p.box(q, (0.17, 0.15, 0.14), "Metal")
        p.box(q + Vector((0, 0, 0.075)), (0.13, 0.11, 0.012), "LightPanel")
    p.box((0, 0, L - 0.33), (0.20, 0.44, 0.07), "Metal")
    drum(p, (0, 0.39, 0), (0, 0.66, 0), 0.075, "Metal", 28)                          # o eixo do cotovelo, que atravessa o garfo do pescoço
    union(p, 0, 0.68, 0, 1)
    union(p, 0, 0.27, L, -1)
    held = pipe(p, [(0, 0.73, 0.12), (0, 0.70, 0.45), (0, 0.44, 1.05), (0, 0.345, 1.90), (0, 0.30, 2.60), (0, 0.32, L - 0.12)], 0.034, "Dark", (0.36, 0.58, 0.79))
    for _, y, z in held:                         # os suportes, embaixo das braçadeiras
        r = 0.375 - 0.19 * (z - 0.20) / (L - 0.50)
        p.box((0, (r + y) / 2 - 0.02, z), (0.055, y - r + 0.02, 0.05), "Metal")


def drill(p):
    """A torre da broca: o pivô na origem (eixo Y), os dois trilhos ao longo do Z, a sapata em +Z, que assenta no chão, e o cano da água."""
    x, a, b = -P.MAST_OFF + 0.14, P.MAST_BASE, -P.MAST_BACK
    drum(p, (0, -0.175, 0), (0, 0.175, 0), 0.14, "Metal", 36)
    p.box((x / 2, 0, 0), (abs(x) + 0.06, 0.30, 0.26), "Metal")
    for s in (-1, 1):
        p.beam((x, s * 0.27, a - 0.05), (x, s * 0.27, b), 0.07, "Metal")
        p.box((x - 0.045, s * 0.27, (a + b) / 2 - 0.03), (0.025, 0.035, a - b - 0.20), "GlossSilver")
        p.beam((x + 0.02, s * 0.27, 0.42), (x - 0.10, s * 0.38, a - 0.05), 0.045, "Metal")
        for z0, z1 in ((0.10, -0.70), (-0.72, -1.90)):
            p.beam((x + 0.03, s * 0.24, z0), (x + 0.03, -s * 0.24, z1), 0.035, "Metal")
    for z in (0.60, 0.0, -0.71, b + 0.04):
        p.box((x + 0.035, 0, z), (0.07, 0.60, 0.08), "Metal")
    c = -P.MAST_OFF - 0.08                       # a sapata, furada no meio, e o tubo que guia a broca
    p.transformed(Tr((c, 0, a)) @ R(180, "X"), lambda: (solid_lathe(p, [(0.17, 0.0), (0.44, 0.0), (0.44, 0.045), (0.36, 0.075), (0.20, 0.09), (0.20, 0.26), (0.17, 0.26)], "Metal", 56),
                                                       solid_lathe(p, [(0.195, 0.20), (0.225, 0.20), (0.225, 0.25), (0.195, 0.25)], "Accent", 56),
                                                       [p.beam(polar(0.21, TAU * k / 8, 0.10), polar(0.41, TAU * k / 8, 0.07), 0.03, "Metal", height=0.06, up=UP) for k in range(8)]))
    p.box((x - 0.02, 0.0, a - 0.13), (0.10, 0.62, 0.14), "Metal")
    drum(p, (0, 0.17, 0), (0, 0.40, 0), 0.060, "Metal", 24)                          # o eixo da ponta, por onde a água sobe
    union(p, 0, 0.40, 0, 1)
    pipe(p, [(0, 0.45, 0.12), (-0.06, 0.45, 0.35), (c + 0.12, 0.36, 0.62), (c, 0.24, a - 0.20)], 0.030, "Dark")


def bit(p):
    """A broca: o carro do motor na origem, que corre nos trilhos, e a haste com a rosca, para +Z."""
    L = P.BIT_L
    p.box((-0.06, 0, 0), (0.34, 0.38, 0.52), "Accent")
    p.box((-0.235, 0, 0.02), (0.012, 0.24, 0.30), "Dark")
    p.box((0.13, 0, 0), (0.05, 0.30, 0.40), "Metal")
    for s in (-1, 1):
        for z in (-0.16, 0.16):                  # os patins, em volta dos trilhos
            p.box((0.1205, s * 0.215, z), (0.081, 0.10, 0.09), "Metal")
    drum(p, (0, 0, 0.25), (0, 0, 0.36), 0.105, "Metal", 28)
    drum(p, (0, 0, 0.34), (0, 0, L - 0.10), 0.050, "GlossSilver", 24)
    turns, z0, z1, m = 9, 0.44, L - 0.14, 9 * 20      # a rosca que traz o entulho: uma lâmina em espiral, presa na haste
    edge = [(TAU * turns * k / m, z0 + (z1 - z0) * k / m) for k in range(m + 1)]
    for off, way in ((0.0, 1), (-0.012, -1)):
        rows = [[polar(r, t, z + off) for t, z in edge] for r in (0.046, 0.132)]
        sheet(p, rows, "Metal", (0, 0, way))
    p.sweep([polar(0.132, t, z - 0.006) for t, z in edge], [0.010] * len(edge), "GlossSilver", sides=6, cap=True)
    p.transformed(Tr((0, 0, L - 0.12)), lambda: solid_lathe(p, [(0.0, 0.0), (0.12, 0.0), (0.13, 0.04), (0.05, 0.12), (0.0, 0.12)], "Accent", 24))


def boom(p):
    """A cauda: a treliça de quatro cantos, o trilho dos radiadores em cima, o cabo por dentro, o escudo e o reator na ponta. A origem é a borda do quadro, e
    ela se estende para −Z."""
    z0, z1 = P.BOOM_IN, -P.BOOM_OUT
    top, low, w = -0.24, 0.36, 0.36
    corners = ((top, -w), (top, w), (low, 0.0))
    n = 15
    zs = [z0 + (z1 + 0.14 - z0) * k / n for k in range(n + 1)]
    for x, y in corners:
        p.tube((x, y, z0), (x, y, z1 + 0.10), 0.045, "Metal", 14, caps=True)
    for k, z in enumerate(zs):
        for (xa, ya), (xb, yb) in zip(corners, corners[1:] + corners[:1]):
            p.tube((xa, ya, z), (xb, yb, z), 0.026, "Metal", 10)
            if k < n:
                p.tube((xa, ya, z), (xb, yb, zs[k + 1]), 0.020, "Metal", 8)
    a, b = z0 - 0.05, z1 + 0.20                  # o trilho: a chapa e os treze canais
    p.box((-P.BOOM_TOP + 0.020, 0, (a + b) / 2), (0.030, 0.74, a - b), "Metal")
    for k in range(P.FINS + 1):
        p.box((-P.BOOM_TOP + 0.002, (k - P.FINS / 2) * P.FIN_DY, (a + b) / 2), (0.012, 0.010, a - b), "GlossSilver")
    p.tube((0.05, 0, z0), (0.05, 0, z1 + 0.05), 0.050, "Dark", 16, caps=True)       # o cabo de força, no meio, preso nas travessas
    for z in zs[::2]:
        p.box((-0.06, 0, z), (0.30, 0.10, 0.05), "Metal")
    r, L = P.REACTOR

    def core():                                  # para −Z: o escudo, que faz sombra para a frente, e o reator
        solid_lathe(p, [(0.0, 0.0), (0.76, 0.0), (0.84, 0.05), (0.84, 0.13), (0.78, 0.22), (0.0, 0.22)], "Dark", 64)
        solid_lathe(p, [(0.835, 0.055), (0.862, 0.06), (0.862, 0.12), (0.835, 0.125)], "Accent", 64)
        solid_lathe(p, [(0.0, 0.20), (r - 0.12, 0.20), (r - 0.12, 0.34), (r, 0.40), (r, 0.20 + L - 0.10), (r - 0.10, 0.20 + L), (0.0, 0.20 + L)], "GlossSilver", 64)
        for z in (0.55, 0.95, 1.35):
            solid_lathe(p, [(r - 0.005, z), (r + 0.03, z), (r + 0.03, z + 0.06), (r - 0.005, z + 0.06)], "Metal", 64)
        for k in range(16):                      # as aletas em volta
            t = TAU * (k + 0.5) / 16
            p.beam(polar(r + 0.01, t, 0.46), polar(r + 0.01, t, 0.20 + L - 0.14), 0.018, "Body", height=0.09, up=(math.cos(t), math.sin(t), 0))
        solid_lathe(p, [(0.0, 0.18 + L), (0.17, 0.18 + L), (0.17, 0.30 + L), (0.0, 0.30 + L)], "Accent", 32)
    p.transformed(Tr((0, 0, z1 + 0.10)) @ R(180, "X"), core)
    zs_ = P.STAND_AT                             # o suporte do cavalete, embaixo do reator
    for s in (-1, 1):
        p.box(((r + P.STAND_DROP) / 2 - 0.01, s * 0.085, zs_), (P.STAND_DROP - r + 0.10, 0.055, 0.20), "Metal")
    p.tube((P.STAND_DROP, -0.25, zs_), (P.STAND_DROP, 0.25, zs_), 0.026, "GlossSilver", 14, caps=True)


def fin(h):
    """Um radiador: a sapata no trilho e a folha em pé (para −X), inclinada para trás, com os tubos de calor. É fina em Y, para todas caberem juntas."""
    def build(p):
        w, lean, t = P.FIN_W, P.FIN_LEAN, 0.010
        p.box((-0.030, 0, 0), (0.052, 0.034, w - 0.04), "Accent")
        F = lambda u, v: Vector((-0.05 - v * h, 0, -u - v * h * lean))  # noqa: E731                # u ao comprido, v para cima (de 0 a 1)
        lo, hi = -w / 2, w / 2
        q = [F(lo, 0.0), F(hi, 0.0), F(hi, 0.86), F(hi - 0.20, 1.0), F(lo, 0.94)]
        for y in (-t, t):
            p.quad([v + Vector((0, y, 0)) for v in q], "GlossWhite", normal=(0, y, 0))
        for v, u in zip(q, q[1:] + q[:1]):
            p.tube(v, u, 0.013, "Metal", 8, caps=True)
        for e in (0.2, 0.4, 0.6, 0.8):
            v0, v1 = q[0].lerp(q[1], e), q[4].lerp(q[3], e) if e > 0.01 else q[4]
            p.tube(v0, v1, 0.0125, "GlossSilver", 8, caps=True)
    return build


def stand(p):
    """O cavalete do reator: o olhal na origem (eixo Y), as duas pernas para +X e as sapatas."""
    L = P.BOOM_Z - P.STAND_DROP
    for s in (-1, 1):
        drum(p, (0, s * 0.135, 0), (0, s * 0.235, 0), 0.060, "Accent", 28)
        p.beam((0.02, s * 0.195, 0), (L - 0.055, s * 0.88, 0), 0.085, "Metal")
        p.transformed(Tr((L, s * 0.88, 0)) @ R(-90, "Y"), lambda: X.foot(p, (0, 0, 0), 0.24))
    p.beam((L * 0.56, -0.54, 0), (L * 0.56, 0.54, 0), 0.055, "Metal")


def antenna(p):
    """A antena: o olhal na origem (eixo Y), a haste para −X e o prato."""
    m = P.ANTENNA_MAST
    p.tube((0, -0.075, 0), (0, 0.075, 0), 0.050, "Metal", 24, caps=True)
    p.tube((-0.02, 0, 0), (-m, 0, 0), 0.030, "Metal", 16, caps=True)
    drum(p, (-m, -0.06, 0), (-m, 0.06, 0), 0.050, "Accent", 24)
    X.dish(p, Tr((-m, 0, 0)) @ R(-55, "Y") @ Tr((0, 0, 0.22)), P.ANTENNA_DISH, 0.22)


def hose(p):
    """Um metro de mangueira ao longo do +X, com os anéis, para o código esticar e curvar da usina até o Teiú."""
    n = 24
    prof = []
    for k in range(n + 1):
        prof += [(0.078, k / n)] if k in (0, n) else [(0.078, k / n - 0.010), (0.088, k / n), (0.078, k / n + 0.010)]
    p.transformed(R(90, "Y"), lambda: p.lathe(prof, "Dark", 20))


def hose_end(p):
    """A ponta da mangueira: o bocal que entra no engate, na origem, com as alavancas, e a manga onde ela começa, em +X."""
    drum(p, (0.0, 0, 0), (0.13, 0, 0), 0.150, "Metal", 36)
    drum(p, (0.11, 0, 0), (0.24, 0, 0), 0.115, "Accent", 32)
    drum(p, (0.22, 0, 0), (0.36, 0, 0), 0.096, "Metal", 28)
    for s in (-1, 1):
        p.box((0.065, s * 0.17, 0), (0.05, 0.08, 0.05), "Accent")
        p.beam((0.065, s * 0.20, 0), (0.24, s * 0.20, 0), 0.035, "Accent", height=0.02, up=(0, 1, 0))


# --- O casulo ------------------------------------------------------------------------------------------------------------------------------------------------

def caps(p, ts, slot, tip_slot):
    """As duas pontas de uma metade: o fundo reto e o focinho arredondado."""
    c = Vector((0, 0, 0))
    z1 = P.LENGTH
    for t0, t1 in zip(ts, ts[1:]):
        p.quad([at(0, t0), at(0, t1), c], slot, normal=(0, 0, -1))
        p.quad([at(P.WALL, t0, -P.WALL), at(P.WALL, t1, -P.WALL), c + UP * P.WALL], "Metal", normal=(0, 0, 1))
        prof = [(math.cos(a), z1 + P.TIP * math.sin(a)) for a in (PI / 2 * k / 6 for k in range(7))]
        for (k0, h0), (k1, h1) in zip(prof, prof[1:]):
            q = [Vector((*at(z1, t, 0.0, max(k, 1e-4)).xy, h)) for t, k, h in ((t0, k0, h0), (t1, k0, h0), (t1, k1, h1), (t0, k1, h1))]
            f = p.quad(q if k1 > 1e-3 else q[:3], tip_slot, normal=(q[0].x, q[0].y, 0.5))
            f.smooth = True
        p.quad([Vector((*at(z1, t0, -P.WALL).xy, z1)), Vector((*at(z1, t1, -P.WALL).xy, z1)), Vector((0, 0, z1))], "Metal", normal=(0, 0, -1))


def shell_belly(p):
    """A metade da barriga: as telhas, o vão do encaixe da Capivara, os pés que seguram o quadro e a face de dentro."""
    rng = B.seeded("casulo-barriga")
    ts = H.arcs(2 * P.TILE_COLS, -PI / 2, PI / 2)
    zs = H.rows_of(0.0, P.LENGTH)
    H.belly_skin(p, 0.0, P.LENGTH, P.BAY_AT)
    H.belly_tiles(p, 0.0, P.LENGTH, rng, P.BAY_AT)
    i0 = round(P.BAY_AT / P.TILE_Z) - P.BAY_ROWS // 2         # a face de dentro contorna a gaveta das portas
    za, zb = 2 * i0 - 1, 2 * (i0 + P.BAY_ROWS) + 1
    j0, j1 = P.TILE_COLS - 2 * P.BAY_COLS - 1, P.TILE_COLS + 2 * P.BAY_COLS + 1
    w = P.WALL
    for a, b, c, d in ((0, za, 0, len(ts) - 1), (zb, len(zs) - 1, 0, len(ts) - 1), (za, zb, 0, j0), (za, zb, j1, len(ts) - 1)):
        p.grid([[at(z, t, -w) for t in ts[c:d + 1][::-1]] for z in zs[a:b + 1]], "Metal")
    for z in zs[4::6]:
        rows = [ts] if not zs[za] < z < zs[zb] else [ts[:j0 + 1], ts[j1:]]
        for r in rows:
            p.sweep([at(z, t, -w - 0.012) for t in r], [0.024] * len(r), "Metal", sides=6, cap=True)
    edges(p, zs, 1)
    caps(p, ts, "Dark", "GlossBlack")
    ye = at(P.BAY_AT, H.BAY_T[1]).y + 0.04        # a caixa que fecha o vão e as gavetas do lado de dentro
    hz, out, skin = P.BAY_ROWS * P.TILE_Z / 2 + 0.04, ye + P.DOOR_SIDE + 0.03, P.BOTTOM - w
    f, sh = P.BOTTOM - P.BAY_DEPTH - 0.03, P.BOTTOM - P.BAY_SHELF - 0.03
    low = lambda y: P.point(P.BAY_AT, H.angle_y(y))[0] - w + 0.01  # noqa: E731
    z0, z1 = P.BAY_AT - hz, P.BAY_AT + hz
    p.quad([(f, -ye, z0), (f, ye, z0), (f, ye, z1), (f, -ye, z1)], "Body", normal=(-1, 0, 0))
    for s in (-1, 1):
        p.quad([(f, s * ye, z0), (f, s * ye, z1), (sh, s * ye, z1), (sh, s * ye, z0)], "Body", normal=(0, s, 0))
        p.quad([(sh, s * ye, z0), (sh, s * ye, z1), (sh, s * out, z1), (sh, s * out, z0)], "Body", normal=(-1, 0, 0))
        p.quad([(sh, s * out, z0), (sh, s * out, z1), (low(out), s * out, z1), (low(out), s * out, z0)], "Body", normal=(0, s, 0))
        for z, way in ((z0, -1), (z1, 1)):
            if s > 0:
                p.quad([(f, -ye, z), (f, ye, z), (skin + 0.01, ye, z), (skin + 0.01, -ye, z)], "Body", normal=(0, 0, way))
            p.quad([(sh, s * ye, z), (sh, s * out, z), (low(out), s * out, z), (skin + 0.01, s * ye, z)], "Body", normal=(0, 0, way))
        for z in (P.BAY_AT - 0.4, P.BAY_AT + 0.4):
            p.beam((f + 0.02, s * (ye - 0.01), z), (sh - 0.02, s * (ye + 0.50), z), 0.07, "Metal")
    for x in P.POST_X:                           # os pés, até a longarina de baixo do quadro
        for s in (-1, 1):
            q = Vector(P.ship(x, s * P.FRAME_Y, P.KEEL))
            deep = P.point(q.z, H.angle_y(q.y))[0] - w + 0.02
            p.box((q.x + 0.03, q.y, q.z), (0.06, 0.12, 0.34), "Accent")
            for e in (-1, 1):
                p.beam((q.x + 0.05, q.y, q.z + e * 0.10), (deep, q.y - s * 0.02, q.z + e * 0.42), 0.09, "Metal")
            p.beam((q.x + 0.05, q.y, q.z), (P.point(q.z, H.angle_y(q.y - s * 0.75))[0] - w + 0.02, q.y - s * 0.75, q.z), 0.08, "Metal")


def edges(p, zs, way):
    """As bordas de uma metade (`way` 1 na barriga e −1 no dorso) e os parafusos que as soltam, meia caixa em cada uma."""
    w = P.WALL
    for s in (-1, 1):
        a = Vector
        for z0, z1 in zip(zs, zs[1:]):
            h0, h1 = P.section(z0)[0], P.section(z1)[0]
            p.quad([a((0, s * h0, z0)), a((0, s * h1, z1)), a((0, s * (h1 - w), z1)), a((0, s * (h0 - w), z0))], "Metal", normal=(-way, 0, 0))
        for z in zs[5:-4:9]:
            h = P.section(z)[0]
            p.box((way * 0.085, s * (h - w - 0.035), z), (0.17, 0.11, 0.20), "Accent" if way > 0 else "Metal")
            p.box((way * 0.085, s * (h - w - 0.094), z), (0.09, 0.012, 0.12), "Dark")


def shell_back(p):
    """A metade do dorso: a pele branca com as cavernas e os rebites, a tampa do paraquedas, as faixas e a face de dentro."""
    zs = H.rows_of(0.0, P.LENGTH)
    p.grid([[at(z, t) for t in H.BACK] for z in zs], "GlossWhite")
    p.grid([[at(z, t, -P.WALL) for t in H.BACK[::-1]] for z in zs], "Metal")
    for z in zs[4::6]:
        p.sweep([at(z, t, -P.WALL - 0.012) for t in H.BACK], [0.024] * len(H.BACK), "Metal", sides=6, cap=True)
    H.seams(p, 0.0, P.LENGTH)
    edges(p, zs, -1)
    caps(p, H.BACK, "GlossWhite", "GlossBlack")
    for s in (-1, 1):
        for a, b, slot in ((0.42, 0.52, "Livery"), (0.53, 0.555, "Accent")):         # as faixas da empresa, dos lados
            sheet(p, [[at(z, PI + s * (PI / 2 - q * 0.62), 0.012) for q in (a, (a + b) / 2, b)] for z in zs[6:-14]], slot, (0, -s, 0))
        p.sweep([at(z, PI + s * PI / 2, 0.004) - Vector((0.02, 0, 0)) for z in zs], [0.022] * len(zs), "Metal", sides=8, cap=True)
    for z in (5.0, 9.6):                         # as tampas dos dois paraquedas
        m = H.surf(z, PI)
        p.transformed(m, lambda: (p.box((0.0, 0, 0), (0.09, 1.30, 1.30), "Metal"), p.box((0.05, 0, 0), (0.03, 1.18, 1.18), "Accent"), p.box((0.068, 0, 0), (0.012, 0.70, 0.12), "Dark"),
                                  [p.tube((0.040, a * 0.62, b * 0.62), (0.058, a * 0.62, b * 0.62), 0.022, "Dark", 6, caps=True, smooth=False) for a in (-1, 0, 1) for b in (-1, 0, 1) if a or b]))
    for z in (1.0, 19.6):                        # os jatos que acertam a entrada
        for s in (-1, 1):
            p.transformed(H.surf(z, PI + s * 0.80) @ Tr((-0.012, 0, 0)), lambda: X.rcs(p, H.flat, 0.0, 0.0, 1.5))


MAKE = {"Body": body, "Fan": fan, "Neck": neck, "Snout": snout, "Drill": drill, "Bit": bit, "Boom": boom, **{f"Fin_{k + 1}": fin(h) for k, h in enumerate(P.FIN_H)}, "Stand": stand, "Antenna": antenna,
        "Hose": hose, "HoseEnd": hose_end, "ShellBelly": shell_belly, "ShellBack": shell_back, "BellyDoor_A": H.belly_door(1), "BellyDoor_B": H.belly_door(-1), "Adapter": H.adapter(P.ADAPTER_H, 0.0, "adaptador-tamandua")}


def make(name):
    if name in P.SHARED:
        return T.make(name)
    H.use(P)
    part = artlib.Part(P.asset(name))
    MAKE[name](part)
    return part


# --- Montagem -------------------------------------------------------------------------------------------------------------------------------------------------

def transforms(legs=1.0, tail=1.0, fins=None, stand=None, arm=1.0, dig=0.0, antenna=1.0, fan=0.0):
    """[(peça, matriz, grupo)] da usina, sem o casulo. Cada medida vai de 0 (encolhida) a 1 (no chão): `tail` corre a cauda, `fins` espalha os radiadores e
    `stand` baixa o cavalete (sem elas, seguem a cauda); `dig` desce a broca; `fan`: graus das pás."""
    fins, stand = tail if fins is None else fins, tail if stand is None else stand
    out = [("Body", Matrix(), "Body")]
    for sock, (q, yaw) in P.sockets("Body").items():
        m = Tr(q) @ R(yaw, "Z")
        if sock.startswith("Leg_"):
            way = 1 if "_A" in sock else -1
            a, b, c = (way * (f + (o - f) * legs) for f, o in zip(TP.LEG_FOLDED, TP.LEG_OPEN))
            t = m @ R(a, "Z")
            n = t @ Tr(TP.sockets("LegThigh")["Knee"][0]) @ R(b, "Z")
            out += [("LegThigh", t, sock), ("LegShin", n, sock), ("LegFoot", n @ Tr(TP.sockets("LegShin")["Ankle"][0]) @ R(c, "Z"), sock)]
        elif sock.startswith("Fan_"):
            out.append(("Fan", m @ R(fan, "X"), sock))
        elif sock == "Neck":
            a, b, c = (v * arm for v in P.ARM_OPEN)
            n = m @ R(a, "Y")
            s = n @ Tr(P.sockets("Neck")["Snout"][0]) @ R(b, "Y")
            d = s @ Tr(P.sockets("Snout")["Drill"][0]) @ R(c, "Y")
            out += [("Neck", n, "Arm"), ("Snout", s, "Arm"), ("Drill", d, "Arm"), ("Bit", d @ Tr(Vector(P.sockets("Drill")["Bit"][0]) + Vector((0, 0, P.BIT_TRAVEL * dig))), "Arm")]
        elif sock == "Boom":
            b = m @ Tr((0, 0, P.BOOM_SLIDE * (1 - tail)))
            out.append(("Boom", b, "Tail"))
            for k in range(P.FINS):
                (x, y, _), _ = P.sockets("Boom")[f"Fin_{k + 1:02d}"]
                out.append((P.fin_piece(k), b @ Tr((x, y, P.fin_z(k, fins))), "Fins"))
            out.append(("Stand", b @ Tr(P.sockets("Boom")["Stand"][0]) @ R(90.0 * (1 - stand), "Y"), "Tail"))
        elif sock == "Antenna":
            out.append(("Antenna", m @ R(P.ANTENNA_FOLD * (1 - antenna), "Y"), "Antenna"))
    return out


FOLDED = {"legs": 0.0, "tail": 0.0, "arm": 0.0, "antenna": 0.0}


def shell(gap=0.0, belly=0.0):
    """O casulo: as duas metades, afastadas `gap` metros, com as portas e o anel (`belly`, como no Jacaré-açu)."""
    step = lambda k: min(1.0, max(0.0, 3 * belly - k))  # noqa: E731
    m = Tr((gap, 0, 0))
    out = [("ShellBack", Tr((-gap, 0, 0)), "ShellBack"), ("ShellBelly", m, "ShellBelly")]
    for n, (q, _) in P.sockets("ShellBelly").items():
        if n == "BellyRing":
            out.append((n, m @ Tr(q) @ Tr((P.RING_IN + (P.RING_OUT - P.RING_IN) * step(2), 0, 0)), "Bay"))
        else:
            out.append((n, m @ Tr(q) @ Tr((-P.DOOR_IN * step(0), (1 if n[-1] == "A" else -1) * P.DOOR_SIDE * step(1), 0)), "Bay"))
    return out


# --- Conferências -----------------------------------------------------------------------------------------------------------------------------------------------

def need(what, bad):
    if bad:
        PROBLEMS.append(f"{what}: {bad}")


def check_parts(parts):
    for n in P.PIECES:
        PROBLEMS.extend(encaixe.report(parts[n]) + encaixe.loose_ends(parts[n]))
    if "--cruzamentos" in sys.argv:              # a lista das partes que se cruzam, para olhar uma a uma
        for n in P.PIECES:
            print("\n".join(encaixe.crossings(parts[n])))
    vs = [v.co for v in parts["ShellBelly"].bm.verts] + [v.co for v in parts["ShellBack"].bm.verts]
    print(f"Tamanduá: o casulo tem {max(v.z for v in vs) - min(v.z for v in vs):.1f} m por {max(v.y for v in vs) - min(v.y for v in vs):.1f} m")


def sweep(parts, what, group, poses, still, near=lambda name, q: (lambda c: False), pairs=True):
    """Um grupo de peças em várias poses, contra o resto parado e, nas vizinhas, entre si."""
    base = GV.merged([x for x in transforms(**still) if x[2] not in group], parts)
    tree = BVHTree.FromBMesh(base)
    for label, pose in poses:
        items = [x for x in transforms(**{**still, **pose}) if x[2] in group]
        ms = [(n, m, GV.merged([(n, m, "")], parts)) for n, m, _ in items]
        for n, m, bm in ms:
            need(f"{what} {label}: {n} bate no resto", GV.hits(bm, tree, base, near(n, m.translation.copy())))
        for (na, ma, a), (nb, mb, b) in zip(ms, ms[1:]) if pairs else ():
            q = mb.translation.copy()
            need(f"{what} {label}: {nb} atravessa {na}", GV.hits(b, BVHTree.FromBMesh(a), a, near(f"{na}>{nb}", q)))
        for _, _, bm in ms:
            bm.free()
    base.free()


def axis_y(q, r):
    return lambda c: math.hypot(c.x - q.x, c.z - q.z) < r


def check_legs(parts):
    still = {"tail": 0.0, "arm": 0.0, "antenna": 0.0}
    legs = {f"Leg_{s}{k}" for s in "AB" for k in (1, 2)}
    base = GV.merged([x for x in transforms(**still) if x[2] not in legs], parts)
    tree = BVHTree.FromBMesh(base)
    for u in [k / 12 for k in range(13)]:
        for n, m, g in transforms(legs=u, **still):
            if g not in legs:
                continue
            pin = Vector(P.sockets("Body")[g][0])
            bm = GV.merged([(n, m, "")], parts)
            need(f"{g} {100 * u:.0f}%: {n} bate no resto", GV.hits(bm, tree, base, (lambda c: math.hypot(c.x - pin.x, c.y - pin.y) < 0.125) if n == "LegThigh" else (lambda c: False)))
            if u == 1 and n == "LegFoot" and abs(max(v.co.x for v in bm.verts) - P.GROUND) > 0.004:
                PROBLEMS.append(f"{g}: a sapata não fica no chão")
            bm.free()
    base.free()


def check_arm(parts):
    """O braço descendo com a broca recolhida, e a broca furando, com a cauda recolhida; a sapata da torre no chão."""
    near = lambda n, q: axis_y(q, {"Neck": 0.42, "Neck>Snout": 0.40, "Snout>Drill": 0.17}.get(n, 0.0)) if n != "Drill>Bit" else (lambda c: False)  # noqa: E731
    sweep(parts, "o braço", {"Arm"}, [(f"{10 * k}%", {"arm": k / 10}) for k in range(11)] + [(f"furando {25 * k}%", {"dig": k / 4}) for k in range(5)], {"tail": 0.0}, near)
    d = next(m for n, m, _ in transforms() if n == "Drill")
    low = max((d @ v.co).x for v in parts["Drill"].bm.verts)
    print(f"Tamanduá: a sapata da broca fica a {1000 * (P.GROUND - low):.0f} mm do chão, e a broca desce {P.BIT_UP + P.BIT_TRAVEL + P.BIT_L - P.MAST_BASE:.2f} m abaixo dele")
    if not -0.002 < P.GROUND - low < 0.006:
        PROBLEMS.append(f"a sapata da broca fica a {P.GROUND - low:.3f} m do chão")
    for a in range(0, 360, 20):                  # as pás das entradas de ar
        b = GV.merged([x for x in transforms() if x[0] == "Body"], parts) if a == 0 else b
        t = BVHTree.FromBMesh(b) if a == 0 else t
        f = GV.merged([x for x in transforms(fan=float(a)) if x[0] == "Fan"], parts)
        need(f"as pás a {a}° batem no duto", GV.hits(f, t, b, lambda c: math.hypot(c.x - (P.GROUND - P.FAN[1]), c.z - P.FAN[0] - P.ZB) < 0.11))
        f.free()


def check_tail(parts):
    """A cauda correndo para fora com os radiadores juntos, o cavalete baixando e os radiadores se espalhando; as sapatas no chão."""
    still = {}
    near = lambda n, q: axis_y(q, 0.075) if n in ("Stand",) or n.endswith(">Stand") else (lambda c: False)  # noqa: E731
    moving = {"Tail", "Fins"}
    base = GV.merged([x for x in transforms() if x[2] not in moving], parts)
    tree = BVHTree.FromBMesh(base)
    poses = [(k / 10, 0.0, 0.0) for k in range(11)] + [(1.0, 0.0, k / 6) for k in range(1, 7)] + [(1.0, k / 10, 1.0) for k in range(1, 11)]
    for a, f, s in poses:
        items = [x for x in transforms(tail=a, fins=f, stand=s) if x[2] in moving]
        label = f"cauda {100 * a:.0f}%, radiadores {100 * f:.0f}%, cavalete {100 * s:.0f}%"
        all_ = GV.merged(items, parts)
        need(f"{label}: bate no corpo", GV.hits(all_, tree, base))
        all_.free()
        b, st = (GV.merged([x for x in items if x[0] == n], parts) for n in ("Boom", "Stand"))
        fs = [GV.merged([x], parts) for x in items if x[2] == "Fins"]
        bt = BVHTree.FromBMesh(b)
        q = next(m for n, m, _ in items if n == "Stand").translation.copy()
        need(f"{label}: o cavalete bate na cauda", GV.hits(st, bt, b, axis_y(q, 0.075)))
        for k, x in enumerate(fs):
            need(f"{label}: o radiador {k + 1} entra na cauda", GV.hits(x, bt, b))
            if k:
                need(f"{label}: os radiadores {k} e {k + 1} se tocam", GV.hits(x, BVHTree.FromBMesh(fs[k - 1]), fs[k - 1]))
        if (a, f, s) == (1.0, 1.0, 1.0):
            low = max(v.co.x for v in st.verts)
            lift = max(min(bt.find_nearest(v.co)[3] for v in x.verts) for x in fs)
            print(f"Tamanduá: o cavalete fica a {1000 * (P.GROUND - low):.0f} mm do chão, e os radiadores, a {1000 * lift:.0f} mm do trilho")
            if abs(P.GROUND - low) > 0.004 or lift > 0.01:
                PROBLEMS.append("o cavalete ou os radiadores fora do lugar")
        for bm in (b, st, *fs):
            bm.free()
    base.free()
    sweep(parts, "a antena", {"Antenna"}, [(f"{10 * k}%", {"antenna": k / 10}) for k in range(11)], still, lambda n, q: axis_y(q, 0.06), False)


def check_shell(parts):
    """Encolhido no casulo: a folga, os pés no quadro, as portas da barriga e as metades se abrindo."""
    me = GV.merged(transforms(**FOLDED), parts)
    tree = BVHTree.FromBMesh(me)
    for gap in (0.0, 0.05, 0.2, 0.6, 1.2, 2.5):
        c = GV.merged([x for x in shell(gap) if x[0] != "BellyRing"], parts)
        need(f"o casulo {gap} m aberto bate na usina", GV.hits(me, BVHTree.FromBMesh(c), c, lambda q: abs(q.x - (P.GROUND - P.KEEL)) < 0.003))
        c.free()
    for n in ("ShellBack", "ShellBelly"):
        half = GV.merged([x for x in shell() if x[0] == n], parts)
        ht = BVHTree.FromBMesh(half)
        far = [ht.find_nearest(v.co)[3] for v in me.verts if n == "ShellBack" or v.co.x < P.GROUND - P.KEEL - 0.01 or abs(abs(v.co.y) - P.FRAME_Y) > 0.4]
        print(f"Tamanduá: encolhido, passa a {100 * min(far):.0f} cm da metade {'do dorso' if n == 'ShellBack' else 'da barriga'} do casulo")
        if min(far) < 0.015:
            PROBLEMS.append(f"encolhido, fica a {min(far):.3f} m de {n}")
        if n == "ShellBelly":
            feet = min(tree.find_nearest(v.co)[3] for v in half.verts)
            if feet > 0.005:
                PROBLEMS.append(f"os pés do casulo ficam a {feet:.3f} m do quadro")
        half.free()
    half = GV.merged([x for x in shell() if x[0].startswith("Shell")], parts)
    ht = BVHTree.FromBMesh(half)
    for u in [k / 12 for k in range(13)]:
        ms = {x[0]: GV.merged([x], parts) for x in shell(0.0, u) if x[2] == "Bay"}
        for n, bm in ms.items():
            need(f"{n} {100 * u:.0f}% bate no casulo", GV.hits(bm, ht, half))
            need(f"{n} {100 * u:.0f}% bate na usina", GV.hits(bm, tree, me))
        for a, b in (("BellyDoor_A", "BellyDoor_B"), ("BellyRing", "BellyDoor_A"), ("BellyRing", "BellyDoor_B")):
            need(f"{a} e {b} {100 * u:.0f}% se tocam", GV.hits(ms[a], BVHTree.FromBMesh(ms[b]), ms[b]))


def capivara_items(k):
    """A Capivara com o casulo nas costas, como os módulos do Jacaré-açu."""
    m = Tr((P.BOTTOM + P.CARRY_GAP + CP.CRADLE_TOP, 0, P.BAY_AT)) @ R(180, "Z") @ Tr((0, 0, -CP.CRADLE_Z[k]))
    return [(f"Capivara:{n}", m @ t, g) for n, t, g in BC.transforms()]


def check_carry(parts):
    allp = {**parts, **{f"Capivara:{n}": BC.make(n) for n in CP.PIECES}}
    c = GV.merged([x for x in shell(0.0, 1.0) if x[0] != "BellyRing"], parts)
    ring = GV.merged([x for x in shell(0.0, 1.0) if x[0] == "BellyRing"], parts)
    fits = []
    for k in range(3):
        tug = GV.merged(capivara_items(k), allp)
        t = BVHTree.FromBMesh(tug)
        bad = GV.hits(tug, BVHTree.FromBMesh(c), c) + GV.hits(ring, t, tug)
        gap = min(t.find_nearest(v.co)[3] for v in ring.verts)
        print(f"Tamanduá: o casulo nas costas da Capivara, berço {k + 1}: {'cabe' if not bad else 'bate em ' + str(bad[:2])}; o anel a {1000 * gap:.0f} mm da junta")
        if not bad and gap < 0.004:
            fits.append(k)
        tug.free()
    if CARRY not in fits:
        PROBLEMS.append(f"o casulo não cabe no berço {CARRY + 1} da Capivara")


CARRY = 1


def check_fairing(parts):
    nose = {n: BU.make(n) for n in ("Unit", "Fairing_A", "Fairing_B")}
    hull = GV.merged([("Unit", Tr((0, 0, -S.PARTS["Unit"][0])), ""), ("Fairing_A", Matrix(), ""), ("Fairing_B", Matrix(), "")], nose)
    tree = BVHTree.FromBMesh(hull)
    a = GV.merged([("Adapter", Matrix(), "")], parts)
    seat = Tr(P.sockets("Adapter")["Ship"][0])
    c = GV.merged([(n, seat @ m, g) for n, m, g in shell() if n != "BellyRing"], parts)
    need("o casulo atravessa o adaptador", GV.hits(c, BVHTree.FromBMesh(a), a, lambda q: abs(q.z - P.ADAPTER_H) < 0.004))
    near = min(((tree.find_nearest(v.co)[3], v.co.copy()) for v in c.verts), key=lambda x: x[0])
    print(f"Tamanduá na Sucuri: {100 * near[0]:.0f} cm até a carenagem, em ({near[1].x:.2f}, {near[1].y:.2f}, {near[1].z:.2f}); {max(v.co.z for v in c.verts):.1f} m com o adaptador")
    if near[0] < 0.08:
        PROBLEMS.append(f"não cabe na carenagem da Sucuri: {near[0]:.3f} m")
    need("toca na carenagem", GV.hits(c, tree, hull))


# --- Revisão ----------------------------------------------------------------------------------------------------------------------------------------------------

def hose_mesh(p, a, b, slot, bend):
    """A mangueira já curvada, só para as imagens: no jogo, o código curva a peça Hose."""
    pts = smooth([a, a + Vector((0, -0.5, -0.12)), Vector((a.x + bend * 0.3, a.y - 1.7, 0.09)), Vector(((a.x + b.x) / 2 + bend, (a.y + b.y) / 2, 0.09)), Vector((b.x, b.y + 1.5, 0.09)), b + Vector((0, 0.45, -0.30)), b], 12)
    pts = [Vector((q.x, q.y, max(q.z, 0.089))) for q in pts]
    p.sweep(pts, [0.08] * len(pts), "Dark", sides=16, cap=True)
    for k in range(3, len(pts) - 2, 6):
        d = (pts[k + 1] - pts[k - 1]).normalized()
        p.tube(pts[k] - d * 0.03, pts[k] + d * 0.03, 0.090, slot, 18, caps=True)


def review(objs, teiu):
    shoot = G.big_scene(objs)
    lift = Tr((0, 0, 0.004))
    floor = lift @ FLOOR.inverted()              # da nave para o chão: x para a frente, z para cima
    fly = Tr((0, 0, 4.0)) @ floor
    seat = Tr((4.0, -13.5, TP.GROUND + 0.004)) @ R(180, "Z") @ Tr((-8.5, 0, 0)) @ R(90, "Y")         # o Teiú pousado, com o engate virado para a usina
    base = S.PARTS["Unit"][0]
    up = Tr((0, 0, base)) @ Tr(P.sockets("Adapter")["Ship"][0])
    link = artlib.Part("mangueira")
    ends = []
    zt = 7.0
    y7 = TP.side_y(zt, -0.30)
    for k, slot in enumerate(("GlossSilver", "Accent")):
        a = floor @ Vector(P.sockets("Body")[f"Hose_{k + 1}"][0])
        ends.append(("HoseEnd", Tr(a) @ R(-90, "Z"), ""))
        b = seat @ Vector((-0.30 - 0.17 + 0.34 * k, -y7 - 0.18, zt))
        ends.append(("HoseEnd", Tr(b) @ R(90, "Z"), ""))
        hose_mesh(link, a + Vector((0, -0.34, 0)), b + Vector((0, 0.34, 0)), slot, 0.8 if k else 0.1)
    objs["link"] = link.build(mirror_y=K.FBX_MIRROR_Y)
    objs["link"].hide_render = True
    man = artlib.Part("pessoa")
    man.box((0, 0, 0.875), (0.35, 0.5, 1.75), "GlossRed")
    objs["man"] = man.build(mirror_y=K.FBX_MIRROR_Y)
    objs["man"].hide_render = True
    me = T.put(objs, transforms(fan=20.0), floor)
    sets = {"marte": me + T.put(objs, [("man", Tr((8.4, 3.6, 0)), "")]),
            "teiu": T.put(objs, transforms(dig=1.0), floor) + T.put(objs, ends + [("link", Matrix(), ""), ("man", Tr((0.6, -6.6, 0)), "")] + [(f"Teiu:{n}", seat @ m, g) for n, m, g in T.transforms(door=1.0, ladder=1.0)]),
            "encolhido": T.put(objs, transforms(**FOLDED), fly), "abrindo": T.put(objs, transforms(legs=1.0, tail=0.45, fins=0.0, stand=0.0, arm=0.45, antenna=0.6), floor),
            "casulo": T.put(objs, shell(), Tr((0, 0, 3.0)) @ floor), "solta": T.put(objs, transforms(**FOLDED) + shell(3.4), Tr((0, 0, 9.0)) @ floor),
            "capivara": T.put(objs, shell(0.0, 1.0) + capivara_items(CARRY), Tr((0, 0, 10.5)) @ floor),
            "sucuri": T.put(objs, [(n, up @ m, g) for n, m, g in shell() if n == "ShellBelly" or n.startswith("Belly")] + [(n, up @ m, g) for n, m, g in transforms(**FOLDED)]
                            + [("Adapter", Tr((0, 0, base)), ""), ("Sucuri:Unit", Matrix(), ""), ("Sucuri:Fairing_B", Tr((0, 0, base)), "")])}
    for g in sets.values():
        for o in g:
            o.hide_render = True
    ground = bpy.data.objects["Ground"].data.materials[0].node_tree.nodes["Principled BSDF"].inputs["Base Color"]
    only = next((a.split("=")[1].split(",") for a in sys.argv if a.startswith("--shots=")), [])
    shots = [("marte", (17.0, 21.0, 8.0), (-1.8, 0.0, 2.2), 33, 0.0), ("teiu", (24.0, 9.0, 16.0), (0.5, -7.2, 1.6), 30, 0.0), ("focinho", (15.0, 7.0, 4.2), (8.6, 0.0, 2.4), 36, 0.0, "marte"),
             ("broca", (13.6, 3.4, 1.9), (11.1, 0.0, 1.0), 38, 0.1, "marte"), ("cotovelo", (11.2, 3.4, 4.9), (9.1, 0.2, 3.6), 40, 0.0, "marte"), ("peito", (9.4, 7.4, 6.4), (5.0, 0.6, 3.6), 36, 0.0, "marte"),
             ("topo", (8.6, 4.6, 8.0), (4.9, 0.5, 4.7), 38, 0.0, "marte"), ("tanques", (-4.5, 9.0, 8.4), (-0.6, 0.0, 3.4), 32, 0.0, "marte"), ("quadro", (-7.4, 5.4, 1.5), (-3.6, 0.6, 1.8), 34, 0.3, "marte"), ("pouso", (-6.3, 4.6, 1.75), (-4.1, 1.5, 2.0), 40, 0.4, "marte"), ("canto", (-6.6, 3.9, 2.9), (-4.6, 1.8, 2.1), 40, 0.2, "marte"), ("cauda", (-17.5, 12.0, 5.6), (-9.6, 0.0, 2.4), 36, 0.0, "marte"),
             ("reator", (-18.6, 3.8, 2.7), (-15.6, 0.0, 1.5), 36, 0.1, "marte"), ("trilho", (-7.6, 2.6, 3.6), (-6.0, 0.0, 2.2), 40, 0.1, "marte"), ("engates", (6.6, -5.4, 3.6), (4.6, -2.0, 2.7), 40, 0.2, "teiu"),
             ("encolhido", (16.0, 20.0, 12.0), (1.6, 0.0, 7.0), 33, 0.0), ("abrindo", (17.0, 21.0, 8.0), (0.0, 0.0, 2.2), 33, 0.0), ("casulo", (20.0, 20.0, 11.0), (2.6, 0.0, 5.6), 32, 0.0),
             ("casulo_dentro", (16.0, 16.0, 18.0), (3.0, 0.0, 9.5), 30, 0.2, "solta"), ("solta", (24.0, 26.0, 17.0), (2.6, 0.0, 11.4), 30, 0.0), ("capivara", (24.0, 26.0, 15.0), (3.0, 0.0, 8.6), 30, 0.0),
             ("sucuri", (-22.0, 30.0, 16.0), (0.0, 0.0, 13.6), 30, 0.0)]
    for name, eye, aim, lens, light, *use in shots:
        if only and name not in only:
            continue
        which = use[0] if use else name
        ground.default_value = (0.42, 0.17, 0.08, 1) if which in ("marte", "teiu", "abrindo") else (0.34, 0.34, 0.34, 1)
        for o in sets[which]:
            o.hide_render = False
        shoot(OUT / f"review_tamandua_{name}.png", eye, aim, lens, light)
        for o in sets[which]:
            o.hide_render = True


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    artlib.reset_scene()
    OUT.mkdir(parents=True, exist_ok=True)
    G.use(G.P.SMALL)
    objs = {}

    def done(name, part, socks=(), save=True):
        obj = part.build(mirror_y=K.FBX_MIRROR_Y)
        obj.name = name
        for s, (q, yaw) in dict(socks).items():
            artlib.socket(obj, s, q, K.FBX_MIRROR_Y, math.radians(yaw))
        objs[name] = obj
        if save:
            print(f"{name:30s} tri={artlib.triangle_count(obj):7d}  slots={[m.name for m in obj.data.materials]}")
        if save and "--no-export" not in args:
            export(obj)
        for c in obj.children:
            c.name = f"{name}:{c.name}"
    parts = {n: make(n) for n in (*P.PIECES, *P.SHARED)}
    PROBLEMS.extend(encaixe.apart_report(transforms(), parts))
    checks = {"pecas": check_parts, "patas": check_legs, "braco": check_arm, "cauda": check_tail, "casulo": check_shell, "capivara": check_carry, "carenagem": check_fairing}
    picked = next((a.split("=")[1].split(",") for a in args if a.startswith("--check=")), None)
    for k in picked if picked is not None else checks:
        checks[k](parts)
    if picked is None or "--review" in args:
        for n in P.PIECES:
            done(P.asset(n), parts[n], P.sockets(n), save=picked is None)
    print("Tamanduá: para encher um Teiú, %.0f kg de gelo e %.0f kg de ar, %.0f MWh e %.0f dias" % P.production())
    if PROBLEMS:
        print("Tamanduá fora das medidas:\n  " + "\n  ".join(PROBLEMS))
        if "--force" not in args:
            raise SystemExit(1)
    if "--review" in args:
        for n in P.PIECES:
            objs[n] = objs[P.asset(n)]
        for n in P.SHARED:
            done(n, parts[n], save=False)
        teiu = {n: T.make(n) for n in (*TP.PIECES, *TP.SHARED) if n != "Adapter"}
        for n, part in teiu.items():
            done(f"Teiu:{n}", part, save=False)
        for n in CP.PIECES:
            done(f"Capivara:{n}", BC.make(n), save=False)
        for n in ("Unit", "Fairing_B"):
            done(f"Sucuri:{n}", BU.make(n), save=False)
        review(objs, teiu)


if __name__ == "__main__":
    main()
