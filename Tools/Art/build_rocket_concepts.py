"""Estudo de volumes dos foguetes pré-definidos novos, lado a lado com os que já existem, para aprovar o visual antes de modelar as peças.
Não exporta nada: só renderiza Intermediate/Art/conceito_<classe>.png (em cor) e conceito_<classe>_silhueta.png.

    blender -b -P Tools/Art/build_rocket_concepts.py               # as três classes
    blender -b -P Tools/Art/build_rocket_concepts.py -- --classe=S

Medidas aproximadas, em metros, com z = 0 no plano dos bocais. As definitivas vêm com as peças, em rocket_parts_params.py.
"""

import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artlib  # noqa: E402
import build_hangar as B  # noqa: E402
import build_rocket_parts as G  # noqa: E402
import build_support as SP  # noqa: E402
import kestrel9_params as K  # noqa: E402
import rocket_parts_params as P  # noqa: E402

TAU = 2 * math.pi


# --- Formas --------------------------------------------------------------------------------------------------------------------------------

def body(part, rows, at=(0.0, 0.0), seg=72):
    """Corpo de revolução: [(z, raio, cor do trecho que começa aqui)]. O último ponto só fecha."""
    for (z0, r0, slot), (z1, r1, _) in zip(rows, rows[1:]):
        part.lathe([(r0, z0), (r1, z1)], slot, seg, offset=at)


def nose(part, r, z, length, slot, at=(0.0, 0.0), tip=0.12, tip_slot=None, cut=0.6):
    pts = artlib.ogive(r, z, length, r * tip)
    k = next(i for i, (_, h) in enumerate(pts) if h > z + length * cut)
    part.lathe(pts[:k + 1], slot, 72, offset=at)
    part.lathe(pts[k:], tip_slot or slot, 72, offset=at)


def bell(part, r, z, length, at=(0.0, 0.0), slot="Nozzle"):
    """Bocal com a saída em `z`."""
    prof = artlib.bell(r * 0.28, r, z + length, z, n=20)
    part.lathe(prof[::-1], slot, 40, offset=at)
    part.lathe([(a * 0.97, b) for a, b in prof], "Dark", 40, offset=at)
    part.lathe([(r * 0.28, z + length), (r * 0.55, z + length * 1.15), (r * 0.55, z + length * 1.5)], "Metal", 32, offset=at)


def fin(part, pts, angle, thick, slot, edge=None):
    """Aleta: o contorno [(r, z)] no plano radial `angle`."""
    part.prism(pts, angle, thick, slot)
    if edge:
        part.prism(edge, angle, thick * 1.15, "Accent")


def checker(part, r, z0, z1, n, rows=1, seg_slots=("Dark", "GlossWhite")):
    """Xadrez em volta do corpo."""
    for j in range(rows):
        a, b = z0 + (z1 - z0) * j / rows, z0 + (z1 - z0) * (j + 1) / rows
        for k in range(n):
            part.lathe([(r * 1.002, a), (r * 1.002, b)], seg_slots[(k + j) % 2], 96, TAU * k / n, TAU * (k + 1) / n)


# --- Pequenos --------------------------------------------------------------------------------------------------------------------------------

def carcara(p):
    """Quatro estágios de combustível sólido, cada um mais fino, e quatro aletas grandes."""
    bell(p, 0.42, 0.0, 0.8)
    body(p, [(0.9, 0.60, "Metal"), (1.2, 0.60, "GlossWhite"), (3.6, 0.60, "Dark"), (3.75, 0.60, "GlossWhite"), (6.2, 0.60, "Dark"), (6.35, 0.60, "GlossWhite"), (8.7, 0.60, "Metal"), (9.5, 0.47, "GlossWhite"),
             (11.2, 0.47, "Dark"), (11.35, 0.47, "GlossWhite"), (12.9, 0.47, "Metal"), (13.5, 0.36, "GlossBlack"), (15.4, 0.36, "Metal"), (15.9, 0.42, "GlossWhite"), (17.4, 0.42, "GlossWhite")])
    checker(p, 0.60, 7.4, 8.7, 4)
    p.lathe([(0.425, 16.2), (0.425, 16.7)], "Livery", 64)
    nose(p, 0.42, 17.4, 2.4, "GlossBlack", tip=0.10, tip_slot="Accent", cut=0.7)
    for k in range(4):
        a = TAU * (k + 0.5) / 4
        fin(p, [(0.58, 0.95), (1.55, 0.35), (1.55, 1.25), (0.58, 3.4)], a, 0.07, "GlossBlack", [(1.35, 0.46), (1.57, 0.34), (1.57, 1.26), (1.35, 1.72)])
    p.box((-0.61, 0, 5.2), (0.06, 0.12, 7.0), "Dark")


def colibri(p):
    """Cone curto, com o motor em anel em volta de um tampão (aerospike) e quatro pernas recolhidas."""
    p.lathe([(0.0, 0.25), (0.20, 0.25), (0.42, 0.55), (0.72, 1.10)], "Nozzle", 64)
    for k in range(16):
        a = TAU * k / 16
        bell(p, 0.10, 0.95, 0.22, (0.86 * math.cos(a), 0.86 * math.sin(a)), "Metal")
    r = lambda z: 1.02 - 0.62 * (max(0.0, z - 1.2) / 8.3) ** 1.15  # noqa: E731
    zs = [1.2 + 8.3 * k / 24 for k in range(25)]
    cols = lambda z: "GlossBlack" if z < 2.2 else "Accent" if z < 2.45 else "Livery" if z < 5.2 else "Accent" if z < 5.4 else "GlossWhite"  # noqa: E731
    cuts = sorted(set(zs) | {2.2, 2.45, 5.2, 5.4})
    for a, b in zip(cuts, cuts[1:]):
        p.lathe([(r(a), a), (r(b), b)], cols((a + b) / 2), 80)
    nose(p, r(9.5), 9.5, 1.9, "GlossWhite", tip=0.30, tip_slot="GlossBlack", cut=0.55)
    for k in range(4):                          # as pernas, coladas no corpo
        a = TAU * (k + 0.5) / 4
        fin(p, [(r(1.3) - 0.05, 0.75), (r(1.3) + 0.26, 0.55), (r(3.6) + 0.10, 3.7), (r(3.8) - 0.03, 3.9)], a, 0.26, "GlossWhite")
        b = TAU * k / 4
        fin(p, [(r(8.2) - 0.03, 7.9), (r(8.2) + 0.34, 8.0), (r(8.2) + 0.34, 8.45), (r(8.6) - 0.03, 8.6)], b, 0.05, "Dark")


def quero_quero(p):
    """Tanques esféricos à mostra numa treliça; só a ponta é fechada."""
    bell(p, 0.36, 0.0, 0.8)

    def ball(z, r, slot):
        p.lathe([(r * math.cos(t), z + r * math.sin(t)) for t in (math.pi * (k / 24 - 0.5) for k in range(25))], slot, 56)
        p.lathe([(r * 1.01, z - 0.04), (r * 1.01, z + 0.04)], "Metal", 56)
    for z in (1.15, 5.55, 8.6):
        p.lathe([(0.56, z - 0.06), (0.60, z - 0.06), (0.60, z + 0.06), (0.56, z + 0.06), (0.56, z - 0.06)], "Accent", 48, smooth=False)
    ball(2.25, 0.54, "GlossSilver")
    ball(3.40, 0.54, "Foil")
    ball(4.55, 0.54, "GlossSilver")
    bell(p, 0.26, 5.75, 0.55)
    ball(7.0, 0.44, "Foil")
    ball(7.95, 0.44, "GlossSilver")
    for z0, z1, n in ((1.15, 5.55, 5), (5.55, 8.6, 4)):
        SP.lattice(p, (0, 0, z0), (0, 0, z1), 0.86, 0.045, n, "Metal")
    for k in range(4):
        a = TAU * (k + 0.5) / 4
        p.tube((0.57 * math.cos(a), 0.57 * math.sin(a), 1.2), (0.57 * math.cos(a), 0.57 * math.sin(a), 8.5), 0.028, "Dark", 10)
    body(p, [(8.6, 0.60, "Dark"), (9.1, 0.60, "GlossWhite"), (9.5, 0.60, "Livery"), (10.2, 0.60, "GlossWhite"), (10.5, 0.60, "GlossWhite")])
    nose(p, 0.60, 10.5, 1.5, "GlossWhite", tip=0.35, tip_slot="Accent", cut=0.6)


# --- Médios ------------------------------------------------------------------------------------------------------------------------------------

def tucano(p):
    """Tanque largo de espuma laranja, dois sólidos brancos e a ponta preta com o bico laranja."""
    bell(p, 1.15, 0.0, 2.6)
    body(p, [(2.8, 2.3, "Metal"), (4.4, 2.7, "Accent"), (34.0, 2.7, "Accent"), (34.0, 2.72, "Livery2"), (36.2, 2.72, "GlossWhite"), (44.0, 2.72, "Livery"), (45.2, 2.72, "GlossBlack"), (51.5, 2.72, "GlossBlack")])
    for k in range(9):
        p.lathe([(2.73, 6.5 + k * 3.1), (2.73, 6.7 + k * 3.1)], "Oak", 72)
    nose(p, 2.72, 51.5, 9.5, "GlossBlack", tip=0.14, tip_slot="Accent", cut=0.42)
    for s in (-1, 1):
        at = (0.0, s * 4.75)
        bell(p, 1.25, 0.0, 2.2, at)
        body(p, [(2.2, 1.75, "Metal"), (3.4, 1.55, "GlossWhite"), (12.0, 1.55, "Dark"), (12.4, 1.55, "GlossWhite"), (21.0, 1.55, "Dark"), (21.4, 1.55, "GlossWhite"), (28.5, 1.55, "Livery"), (30.0, 1.55, "GlossWhite")], at)
        nose(p, 1.55, 30.0, 4.6, "GlossWhite", at, 0.2)
        for z in (5.0, 28.0):
            p.box((0, s * 2.95, z), (0.7, 0.8, 0.5), "Metal")


def gaviao(p):
    """Quatro laterais cônicos abraçados ao núcleo, e um interestágio de treliça."""
    for x, y in ((0.55, 0.55), (0.55, -0.55), (-0.55, 0.55), (-0.55, -0.55)):
        bell(p, 0.46, 0.0, 1.3, (x, y))
    body(p, [(1.6, 1.15, "Livery2"), (14.0, 1.15, "Livery2"), (19.5, 1.60, "Accent"), (20.2, 1.60, "Livery2"), (27.0, 1.60, "Metal"), (27.5, 1.60, "Metal")])
    SP.lattice(p, (0, 0, 27.4), (0, 0, 30.2), 2.2, 0.11, 2, "GlossSilver")
    bell(p, 0.8, 27.9, 1.6)
    body(p, [(30.1, 1.60, "Metal"), (30.6, 1.60, "Livery2"), (39.0, 1.60, "Accent"), (39.6, 1.60, "GlossWhite"), (40.4, 2.0, "GlossWhite"), (43.0, 2.0, "Livery"), (44.2, 2.0, "GlossWhite"), (46.5, 2.0, "GlossWhite")])
    nose(p, 2.0, 46.5, 5.2, "GlossWhite", tip=0.2, tip_slot="Livery", cut=0.66)
    for k in range(4):
        a = TAU * (k + 0.5) / 4
        c, s = math.cos(a), math.sin(a)
        for u, v in ((0.5, 0.5), (0.5, -0.5), (-0.5, 0.5), (-0.5, -0.5)):
            bell(p, 0.42, 0.0, 1.3, (2.75 * c + u * 0.95, 2.75 * s + v * 0.95))
        tilt = Matrix.Translation((2.75 * c, 2.75 * s, 1.6)) @ Vector((0, 0, 1)).rotation_difference(Vector((-1.42 * c, -1.42 * s, 17.2))).to_matrix().to_4x4()
        p.transformed(tilt, lambda: (body(p, [(0.0, 1.38, "Metal"), (0.7, 1.38, "Livery2"), (6.5, 1.22, "Accent"), (7.1, 1.19, "Livery2"), (16.0, 0.42, "GlossWhite"), (17.0, 0.22, "GlossWhite")]), p.lathe([(0.22, 17.0), (0.0, 17.35)], "GlossWhite", 40)))
        fin(p, [(4.05, 1.6), (5.15, 1.0), (5.15, 2.3), (3.95, 4.0)], a, 0.14, "Dark")


def jaburu(p):
    """Corpo fino de aço polido, o colar vermelho e uma carenagem bem mais larga."""
    for k in range(5):
        a = TAU * k / 5
        bell(p, 0.50, 0.0, 1.7, (0.92 * math.cos(a), 0.92 * math.sin(a)))
    body(p, [(2.0, 1.70, "Dark"), (3.2, 1.52, "GlossSilver"), (27.0, 1.52, "Dark"), (30.5, 1.52, "GlossSilver"), (40.5, 1.52, "GlossRed"), (43.2, 1.52, "GlossBlack"), (46.4, 2.75, "GlossWhite"), (52.0, 2.75, "GlossBlack"), (52.8, 2.75, "GlossWhite"), (55.5, 2.75, "GlossWhite")])
    for k in range(13):
        z = 4.5 + k * 1.75
        p.lathe([(1.525, z), (1.525, z + 0.05)], "Metal", 72)
    nose(p, 2.75, 55.5, 7.6, "GlossWhite", tip=0.22, tip_slot="GlossBlack", cut=0.72)
    for k in range(4):
        a = TAU * (k + 0.5) / 4
        fin(p, [(1.5, 2.1), (2.35, 1.7), (2.35, 3.0), (1.5, 6.2)], a, 0.16, "GlossSilver")


# --- Pesados --------------------------------------------------------------------------------------------------------------------------------------

def albatroz(p):
    """Aço inteiriço, sem carenagem: o 1º estágio com aletas em grade e o 2º com asas móveis e o lado escuro do escudo térmico."""
    r = 3.5
    for n, q in ((3, 0.8), (9, 2.35)):
        for k in range(n):
            a = TAU * k / n
            bell(p, 0.62, 0.0, 1.9, (q * math.cos(a), q * math.sin(a)))
    body(p, [(2.2, r, "Dark"), (3.4, r, "GlossSilver"), (58.0, r, "Dark"), (61.0, r, "GlossSilver"), (90.0, r, "GlossSilver")])
    for k in range(48):
        z = 5.0 + k * 1.8
        if not 57.0 < z < 62.0:
            p.lathe([(r + 0.006, z), (r + 0.006, z + 0.05)], "Metal", 72)
    nose(p, r, 90.0, 13.0, "GlossSilver", tip=0.42)
    for k in range(4):                          # grades, perto do topo do 1º estágio
        a = TAU * (k + 0.5) / 4
        p.transformed(Matrix.Rotation(a, 4, "Z"), lambda: [p.box((r + 1.3, (j - 2) * 0.62, 54.5), (2.6, 0.10, 0.35), "Dark") for j in range(5)] + [p.box((r + 0.25 + j * 0.62, 0, 54.5), (0.10, 2.6, 0.35), "Dark") for j in range(5)])
    half = [(r + 0.03, 61.2), (r + 0.03, 90.0)]
    p.lathe(half, "GlossBlack", 96, -math.pi / 2 - 0.15, math.pi / 2 + 0.15)
    tip = [(a * 1.006 + 0.01, b + 0.02) for a, b in artlib.ogive(r, 90.0, 13.0, r * 0.42)]
    p.lathe(tip, "GlossBlack", 96, -math.pi / 2 - 0.15, math.pi / 2 + 0.15)
    for s in (-1, 1):
        a = s * math.pi / 2
        fin(p, [(r - 0.1, 62.0), (r + 4.2, 62.4), (r + 4.2, 66.5), (r + 1.2, 74.5), (r - 0.1, 76.0)], a, 0.45, "GlossBlack")
        fin(p, [(r - 0.5, 91.0), (r + 2.5, 91.4), (r + 2.5, 94.0), (r - 0.9, 99.0)], a, 0.40, "GlossBlack")
        p.box((0.0, s * (r + 0.1), 82.0), (2.6, 0.06, 5.0), "Livery")


def guara(p):
    """O foguete da Lua: três estágios em degraus, xadrez preto e branco, faixas de escarlate e a torre de escape."""
    for k in range(5):
        a = TAU * k / 4
        bell(p, 1.45, 0.0, 3.4, (0.0, 0.0) if k == 4 else (2.6 * math.cos(a + 0.785), 2.6 * math.sin(a + 0.785)))
    body(p, [(3.8, 4.6, "GlossWhite"), (7.5, 4.2, "GlossWhite"), (41.0, 4.2, "GlossWhite"), (44.0, 4.2, "GlossBlack"), (48.0, 3.3, "GlossWhite"), (67.0, 3.3, "GlossBlack"), (70.5, 2.5, "GlossWhite"), (84.0, 2.5, "GlossBlack"), (84.8, 2.5, "Livery2"), (88.5, 2.5, "Livery2"), (93.0, 1.7, "GlossWhite")])
    checker(p, 4.2, 9.0, 17.0, 8, 2)
    checker(p, 4.2, 34.0, 41.0, 8, 1)
    checker(p, 3.3, 60.0, 67.0, 8, 1)
    for z0, z1, r in ((20.0, 23.0, 4.2), (50.0, 52.2, 3.3), (72.0, 73.6, 2.5)):
        p.lathe([(r * 1.004, z0), (r * 1.004, z1)], "GlossRed", 96)
    p.lathe([(1.7, 93.0), (0.35, 97.0)], "GlossSilver", 56)
    SP.lattice(p, (0, 0, 97.0), (0, 0, 100.5), 0.6, 0.07, 4, "GlossRed")
    body(p, [(100.5, 0.36, "GlossRed"), (106.0, 0.36, "GlossRed"), (107.6, 0.02, "GlossRed")], seg=32)
    for k in range(4):
        a = TAU * k / 4
        fin(p, [(4.3, 3.8), (7.0, 2.6), (7.0, 5.6), (4.1, 11.0)], a, 0.35, "GlossRed")


def sucuri(p):
    """Núcleo largo e verde-escuro com as manchas da cobra, e quatro sólidos altos em volta."""
    for k in range(4):
        a = TAU * (k + 0.5) / 4
        bell(p, 1.25, 0.0, 3.2, (2.2 * math.cos(a), 2.2 * math.sin(a)))
    r = 4.2
    part_rows = [(3.6, r, "Metal"), (5.5, r, "Leaf"), (62.0, r, "Metal"), (63.5, r, "Leaf"), (78.0, r, "SignYellow"), (79.5, r, "GlossWhite"), (92.0, r, "GlossWhite")]
    body(p, part_rows)
    rng = B.seeded("sucuri")
    for j in range(17):                         # as manchas, alternadas
        z = 9.0 + j * 4.1
        if 60.0 < z < 66.0 or z > 76.0:
            continue
        for k in range(6):
            a0 = TAU * (k + 0.5 * (j % 2)) / 6 + rng.uniform(-0.05, 0.05)
            h, w, lean = 1.45 * rng.uniform(0.85, 1.1), 0.34 * rng.uniform(0.85, 1.1), rng.uniform(-0.25, 0.25)
            wob = [1 + 0.13 * math.sin(3 * TAU * t / 28 + j + k) + 0.06 * math.sin(5 * TAU * t / 28 + 2 * k) for t in range(28)]
            v = lambda f, t, off: ((r + off) * math.cos(a0 + w * f * wob[t % 28] * (math.cos(TAU * t / 28) + lean * math.sin(TAU * t / 28))),  # noqa: E731
                                   (r + off) * math.sin(a0 + w * f * wob[t % 28] * (math.cos(TAU * t / 28) + lean * math.sin(TAU * t / 28))), z + h * f * wob[t % 28] * math.sin(TAU * t / 28))
            for scale, slot, off in ((1.20, "SignYellow", 0.015), (1.0, "GlossBlack", 0.035)):
                for q in range(5):              # em anéis, para a mancha seguir a curva do casco
                    for t in range(28):
                        f0, f1 = scale * q / 5, scale * (q + 1) / 5
                        quad = [v(f0, t, off), v(f1, t, off), v(f1, t + 1, off), v(f0, t + 1, off)]
                        p.quad(quad if q else quad[:3], slot, normal=(math.cos(a0), math.sin(a0), 0))
    p.lathe([(r * 1.004, 84.0), (r * 1.004, 87.0)], "Livery", 96)
    nose(p, r, 92.0, 16.5, "GlossWhite", tip=0.18, tip_slot="SignYellow", cut=0.7)
    for k in range(4):
        a = TAU * (k + 0.5) / 4
        at = (6.35 * math.cos(a), 6.35 * math.sin(a))
        bell(p, 1.5, 0.0, 2.8, at)
        body(p, [(2.8, 2.1, "Metal"), (4.2, 1.85, "GlossWhite"), (16.0, 1.85, "Dark"), (16.6, 1.85, "GlossWhite"), (28.0, 1.85, "Dark"), (28.6, 1.85, "GlossWhite"), (40.0, 1.85, "Dark"), (40.6, 1.85, "GlossWhite"), (48.0, 1.85, "SignYellow"), (49.5, 1.85, "GlossWhite")], at)
        nose(p, 1.85, 49.5, 6.5, "GlossWhite", at, 0.2)


MODELS = {"S": (("Quero-quero", quero_quero), ("Colibri", colibri), ("Carcará", carcara)),
          "M": (("Jaburu", jaburu), ("Gavião", gaviao), ("Tucano", tucano)),
          "H": (("Sucuri", sucuri), ("Guará", guara), ("Albatroz", albatroz))}
SPACING = {"S": 5.2, "M": 19.0, "H": 31.0}


# --- Imagens ---------------------------------------------------------------------------------------------------------------------------------------

def existing(cls):
    """A versão padrão do foguete que a classe já tem, montada com as peças."""
    G.use(cls)
    q = cls.qualities[1]
    objs = {q.asset(n): G.make(q, n) for n in cls.part_names()}
    if cls.link:
        objs[cls.link] = G.side_link()
    for o in objs.values():
        o.hide_render = True
    return q, objs


def render(letter):
    artlib.reset_scene()
    cls = P.CLASSES[letter]
    q, objs = existing(cls)
    shown, n = [], len(MODELS[letter]) + 1
    step = SPACING[letter]
    ys = [(k - (n - 1) / 2) * step for k in range(n)]
    for (name, make), y in zip(MODELS[letter], ys):
        part = artlib.Part(name)
        make(part)
        top = max(v.co.z for v in part.bm.verts)
        wide = 2 * max(abs(v.co.y) for v in part.bm.verts)
        print(f"{name}: {top:.1f} m de altura, {wide:.1f} m de largura")
        obj = part.build(mirror_y=K.FBX_MIRROR_Y)
        obj.location.y = -y if K.FBX_MIRROR_Y else y
        shown.append(obj)
    shown += G.triple(q, objs, 0.0, ys[-1]) if cls.side else G.assemble(q, objs, 0.0, ys[-1])
    H = cls.max_height
    part = artlib.Part("pessoa")                # a régua: uma pessoa de 1,75 m, e nas classes grandes um poste de 10 m
    for j in range(1 if letter == "S" else 5):
        part.box((0.0, 0.0, 0.875 if letter == "S" else 1.0 + 2 * j), (0.35, 0.5, 1.75) if letter == "S" else (0.6, 0.6, 2.0), "GlossRed" if j % 2 == 0 else "GlossWhite")
    ruler = part.build()
    ruler.location.y = -(ys[0] - step * 0.62)
    shown.append(ruler)
    shoot = B.review_scene([], sun_yaw=60.0)
    ground = bpy.data.objects["Ground"]
    ground.data.materials[0].node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.36, 0.36, 0.36, 1)
    span = step * (n + 0.5)
    shoot(B.OUT / f"conceito_{letter}.png", (H * 3.2, -H * 0.55, H * 0.42), (0.0, 0.0, H * 0.49), 36 * 3.2 * H / max(span, H * 1.16 * 1.6) * 0.98)
    # a silhueta: de frente, sem perspectiva, tudo preto sobre branco
    cam = bpy.context.scene.camera.data
    cam.type, cam.ortho_scale = "ORTHO", max(span, H * 1.16 * 1.6)
    ground.hide_render = True
    black = bpy.data.materials.new("Silhueta")
    black.use_nodes = True
    bsdf = black.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.0, 0.0, 0.0, 1)
    bsdf.inputs["Specular IOR Level"].default_value = 0.0
    bpy.context.view_layer.material_override = black
    back = bpy.context.scene.world.node_tree.nodes["Background"].inputs
    back["Color"].default_value, back["Strength"].default_value = (1, 1, 1, 1), 1.0
    bpy.data.objects["Sun"].hide_render = True
    bpy.context.scene.view_settings.view_transform = "Standard"
    shoot(B.OUT / f"conceito_{letter}_silhueta.png", (H * 4, 0.0, H * 0.50), (0.0, 0.0, H * 0.50), 50)


if __name__ == "__main__":
    only = next((a.split("=")[1].split(",") for a in sys.argv if a.startswith("--classe=")), list(MODELS))
    B.OUT.mkdir(parents=True, exist_ok=True)
    for c in only:
        render(c)
