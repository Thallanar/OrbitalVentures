"""Gera as peças do Quero-quero (SM_QueroQuero_*), da Sonda do tutorial (SM_Sonda*) e a plataforma de nível 1 adaptada (SM_LaunchPad_QueroQuero e
o mastro), e exporta um FBX por peça em Intermediate/Art/.

    blender -b -P Tools/Art/build_quero.py               # só os FBX
    blender -b -P Tools/Art/build_quero.py -- --review   # FBX e Intermediate/Art/Imagens/revisao/foguetes/quero-quero/review_quero_*.png (--shots=a,b escolhe)

A plataforma é a do gerador do nível 1, com as garras e o mastro para um casco mais largo; a SM_LaunchPad_N1 não muda. Medidas em
quero_params.py; regras em docs/Arte/ContratoDeModelagem.md, seção Quero-quero.
"""

import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artlib  # noqa: E402
import build_carcara as C  # noqa: E402
import build_hangar as B  # noqa: E402
import build_rocket_concepts as CN  # noqa: E402
import build_rocket_parts as G  # noqa: E402
import build_support as SP  # noqa: E402
import kestrel9_params as K  # noqa: E402
import launchpad_n1 as N1  # noqa: E402
import pad_props as PP  # noqa: E402
import quero_params as P  # noqa: E402
from build_kestrel9 import export, offset_inward  # noqa: E402
from lab_props import solid_lathe  # noqa: E402

OUT = B.OUT
TAU = 2 * math.pi
SEG = 96
R = P.R
PROBLEMS = []


# --- Chapa, emendas e janelas ----------------------------------------------------------------------------------------------------------------------

def joints(part, H, low=True, top=True):
    k = R / G.RR
    if low:
        C.at_r(part, R, lambda: G.joint(part, 0.0, -1))
    if top:
        C.at_r(part, R, lambda: G.joint(part, H, 1))
    return G.EDGE, k


def seam(part, z, r=R, n=60):
    """Emenda rebitada: a cinta e duas fileiras de rebites de cabeça redonda."""
    part.lathe([(r, z - 0.06), (r + 0.010, z - 0.06), (r + 0.010, z + 0.06), (r, z + 0.06)], "Livery2", SEG, smooth=False)
    for dz in (-0.032, 0.032):
        for k in range(n):
            a = TAU * (k + 0.5 * (dz > 0)) / n
            c, s = math.cos(a), math.sin(a)
            part.transformed(Matrix.Translation(((r + 0.010) * c, (r + 0.010) * s, z + dz)) @ Vector((0, 0, 1)).rotation_difference(Vector((c, s, 0))).to_matrix().to_4x4(),
                             lambda: part.lathe([(0.011, 0.0), (0.008, 0.005), (0.0, 0.007)], "Metal", 7))


def holed(part, r, z0, z1, windows, slot, way=1, seg=180, dz=0.025):
    """Parede cilíndrica com furos redondos, virada para fora (way = 1) ou para dentro."""
    n = max(1, round((z1 - z0) / dz))
    open_ = lambda t, z: any(math.hypot(math.remainder(t - w, TAU) * r, z - wz) < wr for w, wz, wr in windows)  # noqa: E731
    for k in range(n):
        a, b = z0 + (z1 - z0) * k / n, z0 + (z1 - z0) * (k + 1) / n
        z = (a + b) / 2
        near = [w for w in windows if abs(z - w[1]) < w[2]]
        if not near:                            # sem janela nesta altura: um anel só
            part.lathe([(r, a), (r, b)] if way > 0 else [(r, b), (r, a)], slot, SEG)
            continue
        for q in range(seg):
            t0, t1 = TAU * q / seg, TAU * (q + 1) / seg
            if open_((t0 + t1) / 2, z):
                continue
            part.quad([(r * math.cos(t), r * math.sin(t), y) for t, y in ((t0, a), (t1, a), (t1, b), (t0, b))], slot, normal=(way * math.cos((t0 + t1) / 2), way * math.sin((t0 + t1) / 2), 0))


def porthole(part, w, z, wr):
    """O aro da janela: o anel polido, o colar que atravessa a parede e os parafusos."""
    e = Vector((math.cos(w), math.sin(w), 0))
    t = Vector((-math.sin(w), math.cos(w), 0))

    def at(x, rr, off):
        a = w + rr * math.cos(x) / R
        return Vector(((R + off) * math.cos(a), (R + off) * math.sin(a), z + rr * math.sin(x)))
    n = 48
    for r0, o0, r1, o1, slot in ((wr + 0.075, 0.0, wr + 0.065, 0.030, "Accent"), (wr + 0.065, 0.030, wr + 0.005, 0.038, "Accent"), (wr + 0.005, 0.038, wr - 0.012, 0.020, "Metal"), (wr - 0.012, 0.020, wr - 0.012, -0.055, "Metal")):
        for k in range(n):
            x0, x1 = TAU * k / n, TAU * (k + 1) / n
            m = (x0 + x1) / 2
            out = e * (o1 - o0 + 0.02) + (t * math.cos(m) + Vector((0, 0, 1)) * math.sin(m)) * (r0 - r1 + 0.0 if r0 != r1 else -1.0)
            if r0 == r1:
                out = -(t * math.cos(m) + Vector((0, 0, 1)) * math.sin(m))
            elif abs(o1 - o0) < 0.02:
                out = e
            part.quad([at(x0, r0, o0), at(x1, r0, o0), at(x1, r1, o1), at(x0, r1, o1)], slot, normal=out)
    for k in range(12):
        p = at(TAU * (k + 0.5) / 12, wr + 0.036, 0.034)
        part.tube(p, p + e * 0.014, 0.011, "Dark", 6, caps=True, smooth=False)


def tank_bay(part, name, H, slot="Body", band=None):
    """Um estágio: o casco de chapa com as janelas, o forro, os tanques esféricos, os anéis que os seguram e as luzes entre eles."""
    e, _ = joints(part, H)
    zs, rs = P.SPHERES[name]
    wr = P.WINDOW[name]
    windows = [(TAU * k / 4, z, wr) for z in zs for k in range(4)]
    cuts = [e, H - e]
    if band:
        cuts = [e, band[0], band[1], H - e]
    for k, (a, b) in enumerate(zip(cuts, cuts[1:])):
        holed(part, R, a, b, windows, "Livery" if band and k == 1 else slot)
    holed(part, R - 0.045, 0.01, H - 0.01, windows, "Livery2", way=-1)
    for w in windows:
        porthole(part, *w)
    for z in [(a + b) / 2 for a, b in zip(zs, zs[1:])] + [zs[0] - rs - 0.04, zs[-1] + rs + 0.02]:
        if 0.12 < z < H - 0.12:
            seam(part, z)
    for i, z in enumerate(zs):
        CN.ball(part, z, rs, ("GlossSilver", "Foil")[i % 2])
        for k in range(8):                      # as tiras que prendem o tanque ao casco
            a = TAU * (k + 0.5) / 8
            part.beam(((rs - 0.01) * math.cos(a), (rs - 0.01) * math.sin(a), z), ((R - 0.05) * math.cos(a), (R - 0.05) * math.sin(a), z), 0.05, "Metal", height=0.03)
    for z in [(a + b) / 2 for a, b in zip(zs, zs[1:])]:     # o tubo que liga os tanques e o anel de luz
        part.tube((0, 0, z - 0.12), (0, 0, z + 0.12), 0.07, "Metal", 20)
        part.lathe([(R - 0.05, z + 0.025), (R - 0.075, z + 0.02), (R - 0.075, z - 0.02), (R - 0.05, z - 0.025)][::-1], "LightPanel", 64)
    for a in (TAU / 8, 5 * TAU / 8):            # os canos, entre as janelas
        part.tube((0.83 * math.cos(a), 0.83 * math.sin(a), 0.02), (0.83 * math.cos(a), 0.83 * math.sin(a), H - 0.02), 0.022, "Accent", 10)


# --- Peças do lançador ----------------------------------------------------------------------------------------------------------------------------------

def tail(part, H):
    joints(part, H, low=False)
    e = G.EDGE
    part.lathe([(R - 0.03, 0.0), (R, 0.0)], "Metal", SEG)
    part.lathe([(R, 0.0), (R, 0.10)], "Metal", SEG)
    part.lathe([(R, 0.10), (R, H - e)], "Body", SEG)
    seam(part, 0.14)
    seam(part, H - 0.12)
    d, _, zg, _ = P.ENGINES["Engine1"]
    part.lathe([(R - 0.03, zg + 0.10), (R - 0.03, 0.0)], "Livery2", SEG)
    part.lathe([(0.0, zg + 0.04), (R - 0.03, zg + 0.10)], "Dark", SEG)
    for k in range(6):
        a = TAU * k / 6
        part.beam((0.10 * math.cos(a), 0.10 * math.sin(a), zg + 0.02), ((R - 0.05) * math.cos(a), (R - 0.05) * math.sin(a), zg + 0.07), 0.05, "Metal", height=0.08)
    for a in P.FIN_YAWS.values():
        t = math.radians(a)
        part.box(((R + 0.004) * math.cos(t), (R + 0.004) * math.sin(t), (P.FIN[2] + H) / 2 + 0.0), (0.014, 0.16, H - P.FIN[2]), "Metal", rotation_z=t)
    for k in range(4):                          # portas de inspeção
        t = TAU * k / 4
        C.at_r(part, R, lambda: G.hatch(part, t, 0.62, 0.22, 0.34))


def inter12(part, H):
    joints(part, H, top=False)
    e = G.EDGE
    part.lathe([(R, e), (R, 0.45)], "Body", SEG)
    part.lathe([(R, 0.45), (R, 1.0)], "Dark", SEG)
    part.lathe([(R, 1.0), (R, H)], "Body", SEG)
    part.lathe([(R, H), (R - 0.03, H)], "Metal", SEG)
    part.lathe([(R - 0.03, H), (R - 0.03, 0.02)], "Dark", SEG)
    seam(part, 0.30)
    seam(part, H - 0.14)
    for k in range(10):                         # os vãos por onde sai o gás, com a tampa de estouro
        a = TAU * k / 10
        c, s = math.cos(a), math.sin(a)
        part.tube(((R - 0.005) * c, (R - 0.005) * s, 0.72), ((R + 0.010) * c, (R + 0.010) * s, 0.72), 0.11, "Metal", 28, caps=True)
        part.tube(((R + 0.009) * c, (R + 0.009) * s, 0.72), ((R + 0.014) * c, (R + 0.014) * s, 0.72), 0.085, "Accent", 24, caps=True)


def inter23(part, H):
    joints(part, H, top=False)
    part.lathe([(R, G.EDGE), (R, H)], "Dark", SEG)
    part.lathe([(R, H), (R - 0.03, H)], "Metal", SEG)
    part.lathe([(R - 0.03, H), (R - 0.03, 0.02)], "Dark", SEG)
    seam(part, H / 2)


def stage3(part, H):
    """O último estágio: um anel baixo com quatro tanques pequenos, as garrafas de gás, os computadores e o adaptador da carga."""
    joints(part, H)
    part.lathe([(R, G.EDGE), (R, H - G.EDGE)], "Livery", SEG)
    seam(part, 0.16)
    seam(part, H - 0.16)
    ri = R - 0.055 * R / G.RR
    part.lathe([(ri, H), (ri, 0.0)], "Dark", SEG)
    deck = 0.56
    part.lathe([(ri, deck), (0.0, deck)], "Body", SEG)
    part.lathe([(0.0, deck - 0.02), (ri, deck - 0.02)], "Dark", SEG)
    for k in range(4):
        a = TAU * k / 4
        CN.ball(part, 0.27, 0.25, ("GlossSilver", "Foil")[k % 2], (0.50 * math.cos(a), 0.50 * math.sin(a)))
        b = a + TAU / 8
        CN.ball(part, 0.20, 0.12, "Accent", (0.60 * math.cos(b), 0.60 * math.sin(b)))
    solid_lathe(part, [(0.36, deck), (0.22, H - 0.03), (0.25, H - 0.03), (0.25, H - 0.005), (0.17, H - 0.005), (0.17, deck + 0.02), (0.0, deck + 0.02)], "Metal", 48)
    for k in range(5):
        a = TAU * (k + 0.3) / 5
        part.box((0.58 * math.cos(a), 0.58 * math.sin(a), deck + 0.10), (0.18, 0.26, 0.20), ("Body", "Accent", "Livery2", "Metal", "Body")[k], rotation_z=a)
    part.tube((0, 0, P.ENGINES["Engine3"][2] - 0.005), (0, 0, deck - 0.02), 0.05, "Metal", 20)


def fairing(half):
    H = P.PARTS["Fairing"]
    part = artlib.Part(P.asset(f"Fairing_{half}"))
    t0, t1 = (0.0, math.pi) if half == "A" else (math.pi, TAU)
    z0, w = 0.35, 0.025
    curve = artlib.ogive(R, z0, H - z0, 0.36)
    outer = [(R, 0.0)] + curve
    inner = offset_inward(outer, w)
    inner[0] = (R - w, 0.0)
    part.lathe([(R, 0.0), (R, 0.05)], "Metal", SEG, t0, t1)
    part.lathe([(R, 0.05), (R, z0)], "GlossWhite", SEG, t0, t1)
    cut = next(k for k, (_, z) in enumerate(curve) if z > z0 + (H - z0) * 0.58)
    part.lathe(curve[:cut + 1], "GlossWhite", SEG, t0, t1)
    part.lathe(curve[cut:], "Accent", SEG, t0, t1)
    part.lathe(inner[::-1], "Livery2", SEG, t0, t1)
    part.lathe([(R - w, 0.0), (R, 0.0)], "Metal", SEG, t0, t1)
    for theta, want in ((t0, -1.0), (t1, 1.0)):
        c, s = math.cos(theta), math.sin(theta)
        for k in range(len(outer) - 1):
            pts = []
            for q, z in (outer[k], outer[k + 1], inner[k + 1], inner[k]):
                x = Vector((q * c, q * s, z))
                if all((x - o).length > 1e-6 for o in pts):
                    pts.append(x)
            if len(pts) > 2:
                part.quad(pts, "Metal", normal=Vector((-s, c, 0)) * want)
    for k in range(7):                          # parafusos de estouro ao longo da borda
        a = t0 + (t1 - t0) * (k + 0.5) / 7
        part.tube(((R - 0.004) * math.cos(a), (R - 0.004) * math.sin(a), 0.14), ((R + 0.014) * math.cos(a), (R + 0.014) * math.sin(a), 0.14), 0.018, "Dark", 8, caps=True)
    return part


def fin(part):
    """Aleta de chapa dobrada, com as nervuras. O pivô é o pé dela no casco, e ela se estende em +X."""
    W, H, _ = P.FIN
    pts = [(0.0, 0.12), (W, 0.0), (W, 0.62), (0.0, H)]
    for s in (-1, 1):
        part.quad([(x, s * 0.018, z) for x, z in pts], "Accent", normal=(0, s, 0))
        for k in range(3):
            z = 0.28 + k * 0.32
            part.beam((0.02, s * 0.022, z), (W - 0.03 - 0.10 * (k == 2), s * 0.022, z - 0.06), 0.03, "Metal", height=0.016, up=(0, 1, 0))
        part.box((0.03, s * 0.026, H * 0.46), (0.06, 0.018, H * 0.82), "Metal")
        for k in range(9):
            part.tube((0.035, s * 0.034, 0.22 + k * 0.17), (0.035, s * 0.041, 0.22 + k * 0.17), 0.009, "Dark", 6, caps=True)
    for (xa, za), (xb, zb) in zip(pts, pts[1:] + pts[:1]):
        mid = Vector(((xa + xb) / 2 - W * 0.45, 0, (za + zb) / 2 - H * 0.4))
        part.quad([(xa, -0.018, za), (xa, 0.018, za), (xb, 0.018, zb), (xb, -0.018, zb)], "Metal", normal=mid)


def engine(name, d, length):
    """Motor sem bombas: o injetor, a câmara comprida, o sino liso de material que se gasta e os dois canos com as válvulas."""
    part = artlib.Part(P.asset(name))
    re = d / 2
    u = re * 0.62
    rt, rc = re * 0.30, re * 0.46
    zt = -length * 0.45
    zc = zt + (rc - rt) * 1.4
    outer = artlib.bell(rt + 0.015, re, zt, -length, n=36)
    part.lathe(outer[::-1], "Dark", 64)
    part.lathe(artlib.bell(rt, re - 0.015, zt, -length, n=36), "Nozzle", 64)
    part.lathe([(re - 0.015, -length), (re, -length)], "Metal", 64)
    part.lathe([(0.0, zt + 0.001), (rt, zt)], "Nozzle", 40)
    part.lathe([(rt + 0.015 + (rc - rt - 0.015) * (0.5 - 0.5 * math.cos(math.pi * k / 8)), zt + (zc - zt) * k / 8) for k in range(9)] + [(rc, -0.16 * u - 0.05)], "Livery2", 56)
    solid_lathe(part, [(rc, -0.16 * u - 0.05), (rc * 1.18, -0.16 * u - 0.05), (rc * 1.18, -0.16 * u), (rc * 0.9, -0.10 * u), (u * 0.25, -0.03 * u), (u * 0.25, 0.0), (0.0, 0.0)], "Metal", 56)
    for k in range(16):
        a = TAU * k / 16
        part.tube((rc * 1.09 * math.cos(a), rc * 1.09 * math.sin(a), -0.16 * u - 0.002), (rc * 1.09 * math.cos(a), rc * 1.09 * math.sin(a), -0.16 * u + 0.018 * u + 0.004), 0.030 * u, "Dark", 6, caps=True, smooth=False)
    for z in (zt, zt - (length + zt) * 0.45, zt - (length + zt) * 0.86):      # cintas, longe da borda, para não disputar o mesmo plano
        s = (z - zt) / (-length - zt)
        r = rt + 0.015 + (re - rt - 0.015) * (1 - (1 - min(max(s, 0), 1)) ** 2.4)
        part.lathe([(r - 0.004, z - 0.012), (min(r + 0.012, re), z - 0.012), (min(r + 0.012, re), z + 0.012), (r - 0.004, z + 0.012)], "Metal", 56, smooth=False)
    for s, slot in ((-1, "GlossSilver"), (1, "Accent")):
        x = s * (rc + 0.20 * u)
        part.sweep([(s * rc * 0.55, 0, -0.07 * u), (x * 0.9, 0, -0.06 * u), (x, 0, -0.16 * u), (x, 0, zc * 0.8), (s * (rc + 0.02), 0, zc)], [0.075 * u] * 5, slot, sides=14)
        solid_lathe(part, [(0.0, zc * 0.55 - 0.10 * u), (0.12 * u, zc * 0.55 - 0.10 * u), (0.12 * u, zc * 0.55 + 0.10 * u), (0.0, zc * 0.55 + 0.10 * u)], "Livery", 24, (x, 0.0))
    return part


# --- A Sonda -------------------------------------------------------------------------------------------------------------------------------------------------

def sonda_frame(part, H):
    """A treliça com os três tanques à mostra, o painel e os fios. É o primeiro foguete da empresa: tudo parafusado, nada escondido."""
    r = P.SR
    for z in (0.05, H / 2, H - 0.05):
        part.lathe([(r - 0.07, z - 0.05), (r, z - 0.05), (r, z + 0.05), (r - 0.07, z + 0.05), (r - 0.07, z - 0.05)], "Accent", 64, smooth=False)
        for k in range(16):
            a = TAU * k / 16
            c, s = math.cos(a), math.sin(a)
            part.tube(((r - 0.005) * c, (r - 0.005) * s, z), ((r + 0.012) * c, (r + 0.012) * s, z), 0.012, "Dark", 6, caps=True, smooth=False)
    n = 4
    q = r - 0.045
    P4 = lambda k, z: (q * math.cos(TAU * (k + 0.5) / 4), q * math.sin(TAU * (k + 0.5) / 4), z)  # noqa: E731
    for k in range(4):
        part.tube(P4(k, 0.05), P4(k, H - 0.05), 0.026, "GlossSilver", 14)
        for j in range(n):
            a, b = 0.08 + (H - 0.16) * j / n, 0.08 + (H - 0.16) * (j + 1) / n
            part.tube(P4(k, a if j % 2 else b), P4(k + 1, b if j % 2 else a), 0.014, "Metal", 10)
            part.tube(P4(k, b), P4(k + 1, b), 0.014, "Metal", 10)
    for z, slot in ((0.70, "GlossSilver"), (1.70, "Foil"), (2.65, "GlossSilver")):
        CN.ball(part, z, 0.44, slot)
        for k in range(4):
            p = Vector(P4(k, z))
            part.beam(p * 0.86 + Vector((0, 0, z * 0.14)), p, 0.05, "Accent", height=0.03)
            part.tube((0.0, 0.0, z - 0.47), (0.0, 0.0, z - 0.40), 0.06, "Metal", 16)
    part.tube((0, 0, P.SONDA_ENGINE[2]), (0, 0, 0.30), 0.05, "Metal", 16)
    for k in range(4):                          # a cruz do motor
        part.beam(P4(k, 0.05), (0.04 * math.cos(TAU * (k + 0.5) / 4), 0.04 * math.sin(TAU * (k + 0.5) / 4), 0.07), 0.05, "Accent", height=0.07)
    part.sweep([(0.10, 0.0, 0.16), (0.40, 0.06, 0.30), (0.46, 0.05, 0.9), (0.46, 0.0, 2.2), (0.30, 0.0, 2.95), (0.10, 0.0, 3.12)], [0.022] * 6, "Accent", sides=10)
    part.sweep([(-0.10, 0.0, 0.16), (-0.42, -0.05, 0.28), (-0.47, -0.04, 0.8), (-0.44, 0.0, 1.35), (-0.30, 0.0, 1.45)], [0.022] * 5, "GlossSilver", sides=10)
    part.box((0.0, r - 0.02, 1.72), (0.36, 0.06, 0.46), "Body")             # a caixa de controle, com as luzes
    part.box((0.0, r + 0.013, 1.82), (0.24, 0.008, 0.14), "ScreenLine")
    for k, s in enumerate(("GlossRed", "Accent", "Livery")):
        part.tube((-0.10 + k * 0.10, r + 0.005, 1.62), (-0.10 + k * 0.10, r + 0.022, 1.62), 0.018, s, 12, caps=True)
    for k in range(3):
        part.sweep([(-0.12 + k * 0.12, r - 0.03, 1.48), (-0.20 + k * 0.2, r - 0.05, 1.2), (0.12 * (k - 1), r - 0.14, 0.8), (0.0, 0.25, 0.22)], [0.009] * 4, ("Dark", "GlossRed", "Livery")[k], sides=6)


def sonda_nose(part, H):
    """A ponta fechada: o compartimento do paraquedas, os instrumentos e a haste que mede o ar."""
    r = P.SR
    tip = 0.28
    part.lathe([(0.0, 0.0), (r, 0.0)], "Metal", 64)
    part.lathe([(r, 0.0), (r, 0.10)], "Metal", 64)
    part.lathe([(r, 0.10), (r, 0.42)], "Dark", 64)
    part.lathe([(r, 0.42), (r, 0.80)], "Livery", 64)
    part.lathe([(r, 0.80), (r, 1.00)], "GlossWhite", 64)
    curve = artlib.ogive(r, 1.00, H - tip - 1.00, 0.12)
    cut = next(k for k, (_, z) in enumerate(curve) if z > 1.55)
    part.lathe(curve[:cut + 1], "GlossWhite", 64)
    part.lathe(curve[cut:], "Accent", 64)
    part.tube((0, 0, H - tip - 0.03), (0, 0, H), 0.016, "GlossSilver", 12, caps=True)
    part.lathe([(0.030, H - 0.16), (0.030, H - 0.12), (0.016, H - 0.10)], "Metal", 14)
    for z in (0.06, 0.90):
        for k in range(28):
            a = TAU * k / 28
            part.tube(((r - 0.002) * math.cos(a), (r - 0.002) * math.sin(a), z), ((r + 0.009) * math.cos(a), (r + 0.009) * math.sin(a), z), 0.010, "Dark", 6, caps=True)
    k = r / G.RR
    part.transformed(Matrix.Diagonal((k, k, k, 1.0)), lambda: (G.hatch(part, math.pi / 2, 0.28, 0.30, 0.24), G.hatch(part, -math.pi / 2, 0.28, 0.30, 0.24)))
    for s in (-1, 1):                           # as antenas de fita
        part.beam((s * (r - 0.01), 0, 0.86), (s * (r + 0.30), 0, 0.98), 0.035, "GlossSilver", height=0.006)


def sonda_leg(part):
    """Uma perna com a aleta de chapa. O pivô é o anel de baixo da treliça, e ela desce e se abre em +X, até o pé no chão."""
    x, z = P.SONDA_FOOT - P.SR, -P.SONDA_REST
    foot = Vector((x, 0, z + 0.07))
    part.tube((-0.03, 0, 0.02), foot, 0.030, "GlossSilver", 14)
    part.tube((-0.03, 0, 1.10), foot, 0.022, "GlossSilver", 12)
    part.tube((-0.03, 0, 0.55), foot.lerp(Vector((-0.03, 0, 0.02)), 0.45), 0.015, "Metal", 10)
    part.box((-0.02, 0, 0.03), (0.06, 0.12, 0.14), "Accent")
    part.box((-0.02, 0, 1.10), (0.06, 0.10, 0.10), "Accent")
    part.lathe([(0.0, z), (0.14, z), (0.15, z + 0.03), (0.05, z + 0.08), (0.0, z + 0.08)], "Dark", 28, offset=(x, 0.0))
    pts = [(0.02, 0.02), (x * 0.86, z + 0.35), (x * 0.95, z + 0.62), (0.02, 1.02)]
    for s in (-1, 1):
        part.quad([(a, s * 0.006, b) for a, b in pts], "Accent", normal=(0, s, 0))


def make(name):
    if name.startswith("Fairing"):
        return fairing(name[-1])
    if name in P.ENGINES:
        return engine(name, *P.ENGINES[name][:2])
    if name == "SondaEngine":
        return engine(name, *P.SONDA_ENGINE[:2])
    part = artlib.Part(P.asset(name))
    H = {**P.PARTS, **P.SONDA}.get(name)
    {"Tail": lambda: tail(part, H), "Stage1": lambda: tank_bay(part, "Stage1", H, band=(H - 0.62, H - 0.16)), "Inter12": lambda: inter12(part, H), "Stage2": lambda: tank_bay(part, "Stage2", H), "Inter23": lambda: inter23(part, H),
     "Stage3": lambda: stage3(part, H), "Fin": lambda: fin(part), "SondaFrame": lambda: sonda_frame(part, H), "SondaNose": lambda: sonda_nose(part, H), "SondaLeg": lambda: sonda_leg(part)}[name]()
    return part


# --- Plataforma ---------------------------------------------------------------------------------------------------------------------------------------------------

def patched(build):
    """Roda uma função do gerador do nível 1 com as medidas do Quero-quero, e devolve as de antes."""
    ns, new = P.N1, {"clear": P.CLEAR, "jaws": P.JAWS, "mast_h": P.MAST_H}
    old = {k: getattr(ns, k) for k in new}
    for k, v in new.items():
        setattr(ns, k, v)
    try:
        return build()
    finally:
        for k, v in old.items():
            setattr(ns, k, v)


def build_pad():
    return patched(lambda: N1.build(P.PAD, lambda part: N1.table(part, P.GRIP)))


def build_mast():
    part = artlib.Part(P.MAST)
    patched(lambda: N1.mast(part, P.HOSES))
    return part


# --- Conferências ------------------------------------------------------------------------------------------------------------------------------------------------------

def transforms(sonda=False):
    """[(peça, matriz)]: o lançador com o plano dos bocais em z = 0, ou a Sonda com os pés no chão."""
    Tr, Rz = Matrix.Translation, lambda a: Matrix.Rotation(math.radians(a), 4, "Z")
    if sonda:
        at = Tr((0, 0, P.SONDA_REST))
        return [("SondaFrame", at), ("SondaNose", at @ Tr((0, 0, P.SONDA["SondaFrame"]))), ("SondaEngine", at @ Tr((0, 0, P.SONDA_ENGINE[2])))] + \
               [("SondaLeg", at @ Tr(p) @ Rz(a)) for n, (p, a) in P.sockets("SondaFrame").items() if n.startswith("Leg_")]
    out = []
    for name, z in P.stack_z()[0]:
        at = Tr((0, 0, P.REST + z))
        out += [(n, at) for n in (("Fairing_A", "Fairing_B") if name == "Fairing" else (name,))]
        out += [(e, at @ Tr((0, 0, v[2]))) for e, v in P.ENGINES.items() if v[3] == name]
        out += [("Fin", at @ Tr(p) @ Rz(a)) for n, (p, a) in P.sockets(name).items() if n.startswith("Fin_")]
    return out


def check_part(name, part):
    vs = [v.co for v in part.bm.verts]
    lo, hi = min(v.z for v in vs), max(v.z for v in vs)
    reach = max(math.hypot(v.x, v.y) for v in vs)
    key = name.split("_")[0]
    if key in P.ENGINES or key == "SondaEngine":
        d, length = (P.ENGINES.get(key) or P.SONDA_ENGINE)[:2]
        ok = abs(lo + length) < 2e-3 and hi < 0.02 and reach < d / 2 + 0.003
    elif key in P.PARTS:
        ok = abs(lo) < 2e-3 and abs(hi - P.PARTS[key]) < 2e-3 and reach < R + P.PROTRUSION
    elif key in P.SONDA:
        ok = abs(lo) < 2e-3 and abs(hi - P.SONDA[key]) < 2e-3
    elif key == "Fin":
        ok = min(v.x for v in vs) > -1e-3 and abs(max(v.x for v in vs) - P.FIN[0]) < 0.02
    else:
        ok = abs(lo + P.SONDA_REST) < 2e-3
    if not ok:
        PROBLEMS.append(f"{part.name}: z de {lo:.3f} a {hi:.3f}, raio {reach:.3f}")


def check_pad(parts, pad, mast):
    full = artlib.Part("montado")
    for name, m in transforms():
        C.copy(full, parts[name], m)
    rocket = PP.triangulated(full.bm)
    tree = BVHTree.FromBMesh(rocket)

    def hits(bm, skip=lambda q: False):
        bm.faces.ensure_lookup_table()
        out = []
        for i, j in BVHTree.FromBMesh(bm).overlap(tree):
            out += [q for q in (*PP.crossings(bm.faces[i], rocket.faces[j]), *PP.crossings(rocket.faces[j], bm.faces[i])) if not skip(q)]
        return [tuple(round(c, 2) for c in q) for q in out[:4]]
    still = PP.triangulated(pad.bm)
    bad = hits(still, lambda q: abs(q.z - P.REST) < 0.02)       # as garras tocam a borda de baixo
    if bad:
        PROBLEMS.append(f"a plataforma entra no foguete em {bad}")
    base = PP.triangulated(mast.bm)
    for deg in (0, -1, -2, -4, -7, -12, -20, -40, -70):
        m = base.copy()
        m.transform(Matrix.Translation(P.N1.hinge) @ Matrix.Rotation(math.radians(deg), 4, "Y"))
        bad = hits(m)
        m.free()
        if bad:
            PROBLEMS.append(f"o mastro bate no foguete a {deg}°, em {bad}")
            break
    for b in (still, base, rocket, full.bm):
        b.free()
    PP.sweep_check("mastro do Quero-quero", pad, mast, P.N1.hinge, "Y", list(range(0, -90, -10)) + [-89.5], 0.75)
    print("Quero-quero: conferido na mesa e no mastro")


# --- Revisão -----------------------------------------------------------------------------------------------------------------------------------------------------------

def show(objs, items, base=Matrix()):
    flip = Matrix.Diagonal((1, -1, 1, 1)) if K.FBX_MIRROR_Y else Matrix()
    out = []
    for name, m in items:
        o = bpy.data.objects.new("Vista_" + name, objs[name if name.startswith("SM_") else P.asset(name)].data)
        o.matrix_world = flip @ base @ m @ flip
        bpy.context.scene.collection.objects.link(o)
        out.append(o)
    return out


def explode(objs):
    order = {n: k for k, n in enumerate(P.STACK)}
    lie = Matrix.Translation((0, 0, 2.2)) @ Matrix.Rotation(math.radians(-90), 4, "X")
    items, k = [], 0
    for name, m in transforms():
        k = order.get(name.split("_")[0], k)
        d = Vector((0, 0, 1.0 * k))
        if name in P.ENGINES:
            d.z -= 0.75 if name != "Engine1" else 1.3
        if name == "Fin":
            d += Vector((m.translation.x, m.translation.y, 0)).normalized() * 0.6
        if name.startswith("Fairing"):
            d.y += 0.7 if name.endswith("A") else -0.7
        items.append((name, lie @ Matrix.Translation(d) @ m))
    return show(objs, items)


def review(objs):
    shoot = G.big_scene(objs)
    Tr = Matrix.Translation
    sets = {"plataforma": show(objs, transforms()) + [objs[P.PAD]] + show(objs, [(P.MAST, Tr(P.N1.hinge))]), "familia": show(objs, transforms(), Tr((0, 2.4, 0))) + show(objs, transforms(True), Tr((0, -2.6, 0))), "explodido": explode(objs),
            "motores": show(objs, [(n, Tr((0, y, 2.1))) for n, y in (("Engine1", -1.5), ("Engine2", 0.0), ("Engine3", 1.05), ("SondaEngine", 1.8))])}
    for g in sets.values():
        for o in g:
            o.hide_render = True
    only = next((a.split("=")[1].split(",") for a in sys.argv if a.startswith("--shots=")), [])
    shots = [("plataforma", (25.0, -6.5, 7.0), (-1.5, 0.0, 8.6), 27, 0.1), ("familia", (25.0, -5.0, 4.5), (0.0, 0.3, 8.4), 30), ("janelas", (4.6, -0.2, 5.6), (0.0, 2.2, 5.0), 26, 0.3), ("janela", (2.7, 2.1, 5.35), (0.0, 2.4, 5.1), 30, 0.6), ("sonda", (10.5, -8.6, 3.4), (0.0, -2.2, 3.6), 30, 0.2),
             ("sonda_perto", (2.2, -0.6, 2.9), (0.0, -2.5, 2.75), 28, 0.3), ("mesa", (5.2, -5.4, 3.6), (0.0, 0.0, 2.2), 26, 0.2), ("motores", (6.0, -0.4, 1.6), (0.0, 0.1, 1.3), 34, 0.2), ("explodido", (22.0, 9.0, 6.0), (0.0, 11.0, 2.0), 27)]
    use = {"janelas": "familia", "janela": "familia", "sonda": "familia", "sonda_perto": "familia", "mesa": "plataforma"}
    ground = bpy.data.objects["Ground"]
    for name, *view in shots:
        if only and name not in only:
            continue
        group = sets[use.get(name, name)]
        ground.location.z = -6.0 if objs[P.PAD] in group else 0.0
        for o in group:
            o.hide_render = False
        shoot(OUT / f"review_quero_{name}.png", *view)
        for o in group:
            o.hide_render = True


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    artlib.reset_scene()
    OUT.mkdir(parents=True, exist_ok=True)
    G.use(G.P.SMALL)
    objs = {}

    def done(name, part, socks=()):
        obj = part.build(mirror_y=K.FBX_MIRROR_Y)
        for s, (p, yaw) in dict(socks).items():
            artlib.socket(obj, s, p, K.FBX_MIRROR_Y, math.radians(yaw))
        objs[name] = obj
        print(f"{name:30s} tri={artlib.triangle_count(obj):7d}  slots={[m.name for m in obj.data.materials]}")
        if "--no-export" not in args:
            export(obj)
        for c in obj.children:
            c.name = f"{name}:{c.name}"
    parts = {n: make(n) for n in P.PIECES}
    for n, part in parts.items():
        check_part(n, part)
    pad, mast = build_pad(), build_mast()
    check_pad(parts, pad, mast)
    for n, part in parts.items():
        done(P.asset(n), part, P.sockets(n.split("_")[0]))
    done(P.PAD, pad, {k: (p, 0.0) for k, p in P.N1.sockets.items()})
    done(P.MAST, mast)
    if PROBLEMS:
        raise SystemExit("Quero-quero fora das medidas:\n  " + "\n  ".join(PROBLEMS))
    if "--review" in args:
        review(objs)


if __name__ == "__main__":
    main()
