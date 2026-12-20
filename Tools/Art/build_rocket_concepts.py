"""Estudo de volumes dos foguetes pré-definidos novos, lado a lado com os que já existem, para aprovar o visual antes de modelar as peças.
Não exporta nada: só renderiza Intermediate/Art/Imagens/conceitos/foguetes/conceito_<classe>.png (em cor) e conceito_<classe>_silhueta.png.

    blender -b -P Tools/Art/build_rocket_concepts.py               # as três classes e os três usos do Quero-quero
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


def ball(p, z, r, slot, at=(0.0, 0.0)):
    """Tanque esférico, com a cinta no meio."""
    p.lathe([(r * math.cos(t), z + r * math.sin(t)) for t in (math.pi * (k / 24 - 0.5) for k in range(25))], slot, 56, offset=at)
    p.lathe([(r * 1.01, z - 0.03), (r * 1.01, z + 0.03)], "Metal", 56, offset=at)


def window_wall(p, r, z0, z1, windows, slot, seg=144, dz=0.03):
    """Parede cilíndrica com janelas redondas abertas: [(ângulo, z, raio)], cada uma com o aro e os parafusos."""
    n = round((z1 - z0) / dz)
    for k in range(n):
        a, b = z0 + (z1 - z0) * k / n, z0 + (z1 - z0) * (k + 1) / n
        for q in range(seg):
            t0, t1 = TAU * q / seg, TAU * (q + 1) / seg
            t, z = (t0 + t1) / 2, (a + b) / 2
            if any(math.hypot(math.remainder(t - w, TAU) * r, z - wz) < wr for w, wz, wr in windows):
                continue
            c = [(r * math.cos(x), r * math.sin(x), y) for x, y in ((t0, a), (t1, a), (t1, b), (t0, b))]
            p.quad(c, slot, normal=(math.cos(t), math.sin(t), 0))
    for w, wz, wr in windows:
        pt = lambda x, rr, off: Vector(((r + off) * math.cos(w + rr * math.cos(x) / r), (r + off) * math.sin(w + rr * math.cos(x) / r), wz + rr * math.sin(x)))  # noqa: E731
        p.sweep([pt(TAU * k / 48, wr + 0.02, 0.0) for k in range(49)], [0.045] * 49, "Accent", sides=10)
        for k in range(12):
            e = pt(TAU * k / 12, wr + 0.02, 0.04)
            p.tube(e, e + Vector((math.cos(w), math.sin(w), 0)) * 0.018, 0.014, "Metal", 8, caps=True)


def quero_quero(p):
    """O lançador: baixo e gordo, de chapa rebitada, com janelas redondas por onde se veem os tanques esféricos."""
    r = 0.80
    bell(p, 0.46, 0.0, 0.9)
    body(p, [(1.1, r, "Metal"), (1.5, r, "Body")])
    rows = ((2.15, 0.70, "GlossSilver"), (3.60, 0.70, "Foil"), (5.05, 0.70, "GlossSilver"), (7.55, 0.60, "Foil"), (8.75, 0.55, "GlossSilver"))
    for z, rs, slot in rows:
        ball(p, z, rs, slot)
    wins = lambda zs, wr: [(TAU * k / 4, z, wr) for z in zs for k in range(4)]  # noqa: E731
    window_wall(p, r, 1.5, 5.9, wins((2.15, 3.60, 5.05), 0.36), "Body")
    body(p, [(5.9, r, "Dark"), (6.6, r, "Dark")])
    window_wall(p, r, 6.6, 9.4, wins((7.55, 8.75), 0.30), "Body")
    for z in (1.5, 2.87, 4.32, 5.88, 6.62, 8.15, 9.4):       # as emendas rebitadas
        p.lathe([(r, z - 0.05), (r + 0.015, z - 0.05), (r + 0.015, z + 0.05), (r, z + 0.05)], "Livery2", 72, smooth=False)
        for k in range(48):
            a = TAU * k / 48
            e = Vector(((r + 0.012) * math.cos(a), (r + 0.012) * math.sin(a), z))
            p.tube(e, e + Vector((math.cos(a), math.sin(a), 0)) * 0.012, 0.014, "Metal", 6, caps=True)
    body(p, [(9.4, r, "Livery"), (10.2, r, "GlossWhite"), (10.5, r, "GlossWhite")])
    nose(p, r, 10.5, 1.7, "GlossWhite", tip=0.40, tip_slot="Accent", cut=0.6)
    for k in range(4):
        a = TAU * (k + 0.5) / 4
        fin(p, [(r - 0.02, 1.15), (r + 0.42, 0.75), (r + 0.42, 1.4), (r - 0.02, 2.5)], a, 0.06, "Accent")


def quero_quero_sonda(p):
    """O primeiro foguete da empresa: um estágio só, aberto, que sobe alguns quilômetros e volta de paraquedas."""
    bell(p, 0.30, 0.35, 0.65)
    for z, slot in ((1.95, "GlossSilver"), (2.95, "Foil"), (3.90, "GlossSilver")):
        ball(p, z, 0.44, slot)
    SP.lattice(p, (0, 0, 1.25), (0, 0, 4.6), 0.80, 0.045, 4, "Metal")
    for z in (1.25, 4.6):
        p.lathe([(0.50, z - 0.05), (0.56, z - 0.05), (0.56, z + 0.05), (0.50, z + 0.05), (0.50, z - 0.05)], "Accent", 48, smooth=False)
    p.tube((0.50, 0.1, 1.3), (0.50, 0.1, 4.5), 0.03, "Dark", 10)
    body(p, [(4.65, 0.56, "Dark"), (5.0, 0.56, "Livery"), (5.4, 0.56, "GlossWhite"), (5.7, 0.56, "GlossWhite")])
    nose(p, 0.56, 5.7, 1.4, "GlossWhite", tip=0.32, tip_slot="Accent", cut=0.55)
    for k in range(4):                          # pés de apoio com uma aleta de chapa em cada um
        a = TAU * (k + 0.5) / 4
        c, s = math.cos(a), math.sin(a)
        foot = (1.05 * c, 1.05 * s, 0.08)
        p.tube((0.52 * c, 0.52 * s, 1.3), foot, 0.035, "Metal", 10)
        p.tube((0.52 * c, 0.52 * s, 2.3), foot, 0.028, "Metal", 10)
        p.tube((foot[0], foot[1], 0.0), (foot[0], foot[1], 0.08), 0.13, "Dark", 20, caps=True)
        fin(p, [(0.56, 1.25), (0.98, 0.35), (0.98, 0.55), (0.56, 2.1)], a, 0.02, "Accent")


def quero_quero_lunar(p):
    """O módulo de pouso: as mesmas esferas em volta do motor, quatro pernas abertas e a plataforma de carga em cima."""
    bell(p, 0.62, 0.75, 0.95)
    for z in (1.55, 3.05):                      # o quadro octogonal
        ring = [Vector((1.75 * math.cos(TAU * (k + 0.5) / 8), 1.75 * math.sin(TAU * (k + 0.5) / 8), z)) for k in range(8)]
        for a, b in zip(ring, ring[1:] + ring[:1]):
            p.beam(a, b, 0.09, "Accent")
    for k in range(8):
        a, b = TAU * (k + 0.5) / 8, TAU * (k + 1.5) / 8
        lo, hi = (1.75 * math.cos(a), 1.75 * math.sin(a)), (1.75 * math.cos(b), 1.75 * math.sin(b))
        p.tube((*lo, 1.55), (*lo, 3.05), 0.035, "Metal", 10)
        p.tube((*lo, 1.55), (*hi, 3.05), 0.022, "Metal", 8)
    for k in range(4):
        a = TAU * k / 4
        ball(p, 2.30, 0.66, "Foil" if k % 2 else "GlossSilver", (1.05 * math.cos(a), 1.05 * math.sin(a)))
    for k in range(4):                          # as pernas, com as sapatas largas
        a = TAU * (k + 0.5) / 4
        c, s = math.cos(a), math.sin(a)
        foot = Vector((3.0 * c, 3.0 * s, 0.12))
        p.tube((1.72 * c, 1.72 * s, 2.95), foot, 0.075, "GlossSilver", 14)
        for q in (-0.35, 0.35):
            b = a + q
            p.tube((1.72 * math.cos(b), 1.72 * math.sin(b), 1.6), foot.lerp(Vector((1.72 * c, 1.72 * s, 2.95)), 0.22), 0.035, "Metal", 10)
        p.lathe([(0.0, 0.0), (0.42, 0.03), (0.46, 0.10), (0.10, 0.16)], "Foil", 32, offset=(foot.x, foot.y))
    body(p, [(3.10, 1.78, "Foil"), (3.22, 1.78, "Foil")], seg=8)
    p.lathe([(1.78, 3.22), (0.0, 3.22)], "Livery2", 8)
    body(p, [(3.22, 0.85, "GlossWhite"), (3.7, 0.95, "GlossWhite"), (4.3, 0.95, "Livery"), (4.55, 0.95, "GlossWhite"), (4.9, 0.95, "GlossWhite"), (5.2, 0.60, "GlossWhite")])
    p.lathe([(0.60, 5.2), (0.0, 5.25)], "Metal", 48)
    for s in (-1, 1):                           # os painéis e as antenas
        p.box((0.0, s * 1.55, 4.1), (0.05, 1.0, 1.3), "Solar")
        p.box((-0.03, s * 1.55, 4.1), (0.03, 1.06, 1.36), "Metal")
    p.transformed(Matrix.Translation((0.45, 0.45, 5.2)) @ Matrix.Rotation(math.radians(35), 4, "Y"), lambda: (p.tube((0, 0, 0), (0, 0, 0.4), 0.025, "Metal", 8), p.lathe([(0.0, 0.4), (0.30, 0.50)][::-1], "Body", 32), p.lathe([(0.0, 0.39), (0.30, 0.49)], "Body", 32)))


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
SPACING = {"S": 5.2, "M": 19.0, "H": 31.0, "Q": 6.4}
# O Quero-quero em três usos: o módulo de pouso, o lançador e a sonda do tutorial
MODELS["Q"] = (("Quero-quero Lunar", quero_quero_lunar), ("Quero-quero", quero_quero), ("Quero-quero Sonda", quero_quero_sonda))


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
    cls = P.CLASSES.get(letter)                 # o conjunto Q não tem um foguete da classe ao lado
    q, objs = existing(cls) if cls else (None, {})
    shown, n = [], len(MODELS[letter]) + (1 if cls else 0)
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
    if cls:
        shown += G.triple(q, objs, 0.0, ys[-1]) if cls.side else G.assemble(q, objs, 0.0, ys[-1])
    H = cls.max_height if cls else 13.0
    part = artlib.Part("pessoa")                # a régua: uma pessoa de 1,75 m, e nas classes grandes um poste de 10 m
    for j in range(1 if H < 25.0 else 5):
        part.box((0.0, 0.0, 0.875 if H < 25.0 else 1.0 + 2 * j), (0.35, 0.5, 1.75) if H < 25.0 else (0.6, 0.6, 2.0), "GlossRed" if j % 2 == 0 else "GlossWhite")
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
