"""Gera as peças do Carcará (SM_Carcara_V1_* de aço e SM_Carcara_V2_* de fibra de carbono) e o colar do mastro (SM_Carcara_Collar), e exporta
um FBX por peça em Intermediate/Art/.

    blender -b -P Tools/Art/build_carcara.py               # só os FBX
    blender -b -P Tools/Art/build_carcara.py -- --review   # FBX e Intermediate/Art/Imagens/revisao/foguetes/carcara/review_carcara_*.png (--shots=a,b escolhe)

O encaixe e os acabamentos são os das peças da classe pequena (build_rocket_parts.py). O gerador confere o foguete montado contra a mesa e o
mastro da plataforma de nível 1. Medidas em carcara_params.py; regras em docs/Arte/ContratoDeModelagem.md, seção Carcará.
"""

import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artlib  # noqa: E402
import build_hangar as B  # noqa: E402
import build_rocket_parts as G  # noqa: E402
import carcara_params as P  # noqa: E402
import encaixe  # noqa: E402
import kestrel9_params as K  # noqa: E402
import launchpad_levels_params as LL  # noqa: E402
import launchpad_n1 as N1  # noqa: E402
import pad_props as PP  # noqa: E402
import rocket_props as D  # noqa: E402
from build_kestrel9 import export, offset_inward  # noqa: E402
from lab_props import solid_lathe  # noqa: E402

OUT = B.OUT
TAU = 2 * math.pi
SEG = 96
PROBLEMS = []
rad = math.radians


def at_r(part, r, build, z=0.0):
    """As peças da classe pequena são desenhadas com raio 0,6: aqui, o mesmo desenho num corpo de raio `r`."""
    k = r / G.RR
    part.transformed(Matrix.Translation((0, 0, z)) @ Matrix.Diagonal((k, k, 1.0, 1.0)), build)


FOOT = {D.rcs: (0.46, 0.46), D.camera: (0.22, 0.34), D.patch: (0.29, 0.29), D.relief: (0.22, 0.24)}


def put(part, rf, v, s, fn, deg, z, *args):
    """Uma peça da biblioteca na escala `s`. No carbono, ela assenta numa base por cima das fitas."""
    a, lift = rad(deg), 0.0021 * rf(z) / G.RR if v.skin == 3 else 0.0
    if lift:
        w, h = (args[0] + 0.07, args[1] + 0.07) if fn is D.door else FOOT[fn]
        D.pad(part, rf, a, z, w * s + 0.006, h * s + 0.006, lift, "Dark", 0.05 * s)
    D.mini(part, lambda q: rf(q) + lift, s, fn, a, z, *args)


def rivets(part, rf, z, skip=lambda a: False):
    """Uma fileira de rebites, com o vão do conduíte."""
    r = rf(z)
    D.stud_ring(part, rf, z, round(80 * r / G.RR), 0.0045, 0.0025, "Metal", skip=lambda a: abs(math.remainder(a - math.pi, TAU)) * r < 0.075 or skip(a))


def joints(part, r0, r1, L, dome0=0.1, dome1=0.1):
    at_r(part, r0, lambda: G.joint(part, 0.0, -1, dome0))
    at_r(part, r1, lambda: G.joint(part, L, 1, dome1))


def seam(part, r, z, n=48):
    """A junta de pinos entre dois segmentos do motor: a cinta dupla e a fileira de pinos."""
    part.lathe([(r, z - 0.07), (r + 0.010, z - 0.065), (r + 0.010, z - 0.005), (r + 0.004, z), (r + 0.010, z + 0.005), (r + 0.010, z + 0.065), (r, z + 0.07)], "Metal", SEG, smooth=False)
    for k in range(n):
        a = TAU * k / n
        c, s = math.cos(a), math.sin(a)
        part.tube(((r + 0.009) * c, (r + 0.009) * s, z - 0.035), ((r + 0.014) * c, (r + 0.014) * s, z - 0.035), 0.009, "Dark", 8, caps=True, smooth=False)


def conduit(part, r, z0, z1, q):
    """O conduíte, no lado −X."""
    w = 0.10 if q == 1 else 0.07
    h = math.sqrt((r + P.PROTRUSION) ** 2 - (w / 2 + 0.012) ** 2) - r - 0.002
    part.box((-(r + h / 2 - 0.006), 0, (z0 + z1) / 2), (h + 0.012, w, z1 - z0), "Metal" if q == 1 else "Livery")
    n = max(1, round((z1 - z0) / 0.6))
    for k in range(n):
        part.box((-(r + h / 2 - 0.0055), 0, z0 + (z1 - z0) * (k + 0.5) / n), (h + 0.013, w + 0.022, 0.03), "Dark")


def casing(part, r, z0, z1, v, bands, seams):
    """O envelope do motor sólido: segmentos de aço lisos, ou a fibra enrolada da versão 2, com as faixas pintadas."""
    if v.skin == 3:
        at_r(part, r, lambda: G.skin(part, z0, z1, 3, bands))
    else:
        cuts = sorted({z0, z1} | {c for a, b, _ in bands for c in (a, b)})
        rng = B.seeded(f"carcara{r}")
        for a, b in zip(cuts, cuts[1:]):
            m = (a + b) / 2
            part.lathe([(r, a), (r, b)], next((s for x, y, s in bands if x <= m <= y), "GlossWhite"), SEG, panel=rng.random())
    for z in seams:
        seam(part, r, z)


def nozzle(part, d, length, big=False):
    """O bocal de um motor sólido: a garganta funda, o sino de carbono com as cintas, a junta flexível e os dois atuadores."""
    re, rt = d / 2, d * 0.15
    zt = -length * 0.30
    outer = artlib.bell(rt + 0.02, re, zt, -length, n=36)
    part.lathe(outer[::-1], "Dark", 64)
    part.lathe(artlib.bell(rt, re - 0.012, zt, -length, n=36), "Nozzle", 64)
    part.lathe([(re - 0.012, -length), (re, -length)], "Dark", 64)
    part.lathe([(rt + 0.02, zt), (rt + 0.05, zt * 0.7), (re * 0.62, zt * 0.35), (re * 0.70, 0.0)], "Metal", 64)
    part.lathe([(0.0, zt + 0.002), (rt, zt)], "Nozzle", 40)

    def radius(z):
        s = (z - zt) / (-length - zt)
        return rt + 0.02 + (re - rt - 0.02) * (1 - (1 - s) ** 2.4)
    for s in (0.35, 0.65):                      # as cintas
        z = zt + (-length - zt) * s
        e = min(radius(z) + 0.012, re)
        part.lathe([(radius(z) - 0.003, z - 0.018), (e, z - 0.018), (e, z + 0.018), (radius(z) - 0.003, z + 0.018)], "Metal", 64, smooth=False)
    for k in range(6):                          # as pregas da junta flexível
        z = -0.006 - k * abs(zt) * 0.055
        part.lathe([(re * (0.72 - 0.015 * k), z - 0.004), (re * (0.76 - 0.015 * k), z), (re * (0.72 - 0.015 * k), z + 0.004)], "Dark", 48)
    solid_lathe(part, [(re * 0.70, -0.012), (re * 0.82, -0.012), (re * 0.82, 0.10)], "Metal", 64)      # a flange que prende o bocal no fundo do motor: antes, ele estava solto
    D.studs(part, [((re * 0.76 * math.cos(q), re * 0.76 * math.sin(q), -0.012), (0, 0, -1)) for q in (TAU * k / 24 for k in range(24))], "Dark", 0.008 if big else 0.005, 0.006)
    for a in (math.radians(45), math.radians(135)):
        c, s = math.cos(a), math.sin(a)
        w = 0.060 if big else 0.038             # os dois suportes do atuador, no fundo do motor e no bocal
        part.box((re * 0.92 * c, re * 0.92 * s, 0.024), (w, w, 0.085), "Metal", rotation_z=a)
        q = radius(zt * 1.5)
        part.box(((q + 0.012) * c, (q + 0.012) * s, zt * 1.5), (0.045, w, w), "Metal", rotation_z=a)
        top, low = Vector((re * 0.92 * c, re * 0.92 * s, -0.01)), Vector(((radius(zt * 1.5) + 0.02) * c, (radius(zt * 1.5) + 0.02) * s, zt * 1.5))
        part.tube(top, top.lerp(low, 0.6), 0.030 if big else 0.018, "Livery2", 14, caps=True)
        part.tube(top.lerp(low, 0.55), low, 0.015 if big else 0.009, "GlossSilver", 12, caps=True)


def motor(v, name):
    L, r, _ = P.PARTS[name]
    part = artlib.Part(v.asset(name))
    joints(part, r, r, L)
    e, hull = G.EDGE, lambda z: r
    paint = "GlossBlack" if name == "Motor3" and v.skin == 1 else None
    if name == "Motor1":
        bands = [(L - 1.35, L - 0.55, "Livery"), (L - 1.43, L - 1.35, "Accent"), (e, 0.42, "Metal")]
        casing(part, r, e, L - e, v, bands, (2.75, 5.35) if v.skin == 1 else (2.75,))
        if v.skin == 1:                         # o quadriculado, para acompanhar o giro nas câmeras
            for k in range(4):
                part.lathe([(r + 0.0015, 5.60), (r + 0.0015, 6.75)], "GlossBlack" if k % 2 else "GlossWhite", SEG, TAU * k / 4 + 0.4, TAU * (k + 1) / 4 + 0.4)
        for n, a in P.FIN_YAWS.items():         # a base de cada aleta
            t = math.radians(a)
            z = P.FIN_Z + P.FIN_HEIGHT / 2
            part.box(((r + 0.004) * math.cos(t), (r + 0.004) * math.sin(t), z), (0.014, 0.16, P.FIN_HEIGHT + 0.04), "Metal", rotation_z=t)
            o, w = Vector((math.cos(t), math.sin(t), 0)), Vector((-math.sin(t), math.cos(t), 0))
            D.studs(part, [(o * (r + 0.011) + w * s * 0.066 + Vector((0, 0, P.FIN_Z + 0.04 + 0.12 * j)), o) for s in (-1, 1) for j in range(20)], "Dark", 0.006, 0.004)
        for k in range(4):                      # onde a mesa segura
            t = TAU * (k + 0.5) / 4
            D.pad(part, hull, t, 0.12, 0.24, 0.17, 0.006, "Metal", 0.02)         # rente e só por fora: por dentro, atravessava a parede do fundo
            D.edge_screws(part, hull, t, 0.12, 0.24, 0.17, 0.006, 0.07, 0.007, "Dark", 0.020)
        for deg in (45.0, 225.0):               # os sensores do motor, as antenas do comando de destruição e as câmeras que olham as aletas
            put(part, hull, v, 0.30, D.door, deg, 3.20, 0.60, 0.70, "Metal", "Dark", 0.05)
            put(part, hull, v, 0.40, D.patch, deg, 4.55)
        for deg in (135.0, 315.0):
            put(part, hull, v, 0.22, D.camera, deg, 4.55)
        rivets(part, hull, L - 0.050)
        conduit(part, r, P.FIN_Z + P.FIN_HEIGHT + 0.10, L, v.skin)
    else:
        bands = [(L - 0.75, L - 0.35, "Livery")] if name == "Motor2" else [(e, L - e, paint)] if paint else [(L - 0.50, L - 0.25, "Livery")]
        casing(part, r, e, L - e, v, bands, (L * 0.5,) if name == "Motor2" and v.skin == 1 else ())
        for deg in (0.0, 120.0, 240.0):
            put(part, hull, v, 0.26 if name == "Motor2" else 0.21, D.door, deg, 0.24, 0.60, 0.70, "Metal", "Dark", 0.05)
        for deg in (60.0, 300.0):
            put(part, hull, v, 0.32 if name == "Motor2" else 0.26, D.patch, deg, 0.24)
        for z in (0.050, L - 0.050):
            rivets(part, hull, z)
        conduit(part, r, 0.0, L, v.skin)
    nozzle(part, *P.NOZZLES[name], big=name == "Motor1")
    return part


def interstage(v, name):
    """A saia entre dois motores: o cone de casca fina com reforços por dentro e a linha de corte, em cima."""
    L, r0, r1 = P.PARTS[name]
    part = artlib.Part(v.asset(name))
    wall = 0.012
    at = lambda z: r0 + (r1 - r0) * z / L  # noqa: E731
    e = G.EDGE
    slot = "Metal" if v.skin == 1 else "Dark"
    for a, b, s in ((0.0, e, "Metal"), (e, L - 0.16, slot), (L - 0.16, L - 0.11, "Accent"), (L - 0.11, L - e, slot), (L - e, L, "Metal")):
        part.lathe([(at(a), a), (at(b), b)], s, SEG)
    part.lathe([(at(L) - wall, L), (at(0) - wall, 0.0)], "Dark", SEG)
    part.lathe([(at(0) - wall, 0.0), (at(0), 0.0)], "Metal", SEG)
    part.lathe([(at(L), L), (at(L) - wall, L)], "Metal", SEG)
    doors = [(rad(d), 0.17 if name == "Inter12" else 0.12) for d in (0.0, 120.0, 240.0)] if L > 0.5 else []
    zm, half = L * 0.45, (0.13 if name == "Inter12" else 0.095)
    n = 24
    for k in range(n):                          # longarinas, por fora no aço e por dentro no carbono
        a = TAU * (k + 0.5) / n
        c, s = math.cos(a), math.sin(a)
        off = 0.004 if v.skin == 1 else -wall - 0.006
        if v.skin == 1 and abs(math.remainder(a - math.pi, TAU)) * r1 < 0.085:
            continue                            # onde passa o conduíte
        cut = v.skin == 1 and any(abs(math.remainder(a - d, TAU)) * at(zm) < w / 2 + 0.035 for d, w in doors)
        for za, zb in ((e + 0.01, zm - half), (zm + half, L - 0.18)) if cut else ((e + 0.01, L - 0.18),):      # param em volta das portas
            part.beam(((at(za) + off) * c, (at(za) + off) * s, za), ((at(zb) + off) * c, (at(zb) + off) * s, zb), 0.018, slot, height=0.012, up=(c, s, 0))
    for d, w in doors:
        D.mini(part, at, 0.30, D.door, d, zm, w / 0.30, (2 * half - 0.05) / 0.30, "Metal" if v.skin == 3 else "GlossWhite", "Dark", 0.05)
    h, w = 0.0165, 0.10 if v.skin == 1 else 0.07           # o conduíte: antes, parava de um motor ao outro
    up = Vector((-1, 0, -(r1 - r0) / L)).normalized()
    part.beam(Vector((-at(0.004), 0, 0.004)) + up * (h / 2 - 0.004), Vector((-at(L - 0.004), 0, L - 0.004)) + up * (h / 2 - 0.004), w, "Metal" if v.skin == 1 else "Livery", height=h + 0.006, up=up)
    for k in range(6):                          # furos de alívio: deixam sair o gás quando o motor de cima acende
        a = TAU * (k + 0.5) / 6
        z = L * 0.45
        c, s = math.cos(a), math.sin(a)
        part.tube(((at(z) - 0.004) * c, (at(z) - 0.004) * s, z), ((at(z) + 0.005) * c, (at(z) + 0.005) * s, z), 0.045 if L > 0.5 else 0.025, "Dark", 20, caps=True)
    return part


def stage4(v):
    """O estágio líquido que acerta a órbita: o anel com as esferas de propelente à vista por baixo, o motor pequeno e os jatos de controle."""
    L, r, _ = P.PARTS["Stage4"]
    part = artlib.Part(v.asset("Stage4"))
    at_r(part, r, lambda: G.joint(part, 0.0, -1))
    at_r(part, r, lambda: G.joint(part, L, 1))
    e = G.EDGE
    part.lathe([(r, e), (r, L - e)], "Livery2" if v.skin == 1 else "GlossBlack", SEG)
    ri = r - 0.055 * r / G.RR
    part.lathe([(ri, L), (ri, 0.0)], "Dark", SEG)
    part.lathe([(ri, 0.40), (0.0, 0.40)][::-1], "Foil", SEG)
    part.lathe([(0.0, 0.42), (ri, 0.42)][::-1], "Foil" if v.skin == 3 else "Body", SEG)
    for k in range(4):                          # duas de combustível e duas de oxidante
        a = TAU * k / 4
        c = (0.215 * math.cos(a), 0.215 * math.sin(a))
        part.lathe([(0.135 * math.cos(t), 0.20 + 0.135 * math.sin(t)) for t in (math.pi * (j / 18 - 0.5) for j in range(19))], "GlossSilver" if k % 2 else "Accent", 36, offset=c)
        part.lathe([(0.055, 0.40), (0.055, 0.315)], "Metal", 28, offset=c)                   # o berço, no teto, e o cano até a coluna do motor
        part.tube((0.090 * math.cos(a), 0.090 * math.sin(a), 0.20), (0.022 * math.cos(a), 0.022 * math.sin(a), 0.20), 0.009, "GlossSilver", 12, caps=True)
        b = a + TAU / 8                         # as garrafas do gás que empurra o propelente
        g = Vector((0.310 * math.cos(b), 0.310 * math.sin(b), 0.30))
        D.bottle(part, g, 0.044)
        part.lathe([(0.026, 0.40), (0.026, 0.33)], "Metal", 20, offset=g[:2])
        f = Vector((math.cos(b), math.sin(b), 0))
        D.pipe(part, [g - f * 0.042, g - f * 0.062, Vector((g.x, g.y, 0.401)) - f * 0.062], 0.005)
    part.tube((0, 0, 0.13), (0, 0, 0.405), 0.028, "Metal", 24, caps=True)                    # a coluna que leva a força do motor ao piso: antes, ele flutuava
    d, length = P.NOZZLES["Stage4"]
    part.lathe([(0.035, -0.08), (0.05, 0.0), (0.05, 0.14), (0.0, 0.15)], "Metal", 28)
    prof = artlib.bell(0.02, d / 2, -0.08, -length, n=18)
    part.lathe([(a + 0.003 * (b > -length + 0.01), b) for a, b in prof][::-1], "Nozzle", 36)
    part.lathe([(a * 0.96, b) for a, b in prof], "Dark", 36)
    solid_lathe(part, [(0.24, 0.42), (0.16, L - 0.02), (0.18, L - 0.02), (0.18, L - 0.004), (0.12, L - 0.004), (0.12, 0.43), (0.0, 0.43)], "Metal", 40)    # o adaptador da carga
    for k in range(5):                          # as caixas dos computadores
        a = TAU * (k + 0.5) / 5
        part.box((0.30 * math.cos(a), 0.30 * math.sin(a), 0.463), (0.10, 0.12, 0.09), ("Body", "Accent", "Livery2", "Body", "Metal")[k], rotation_z=a)
        g = 0.25
        part.transformed(Matrix.Translation((0, 0, 0.42)) @ Matrix.Scale(g, 4), lambda: D.cable(part, 0.30 / g, a + TAU / 10, TAU / 10 - 0.18, 0.0, 0.016))
    hull = lambda z: r  # noqa: E731
    flat = P.Version(0, "", 0, "", (), 0, 0, 1)             # este anel é liso nas duas versões
    for deg, z in P.JETS:                       # os jatos de controle, agora com quatro bocais cada um
        put(part, hull, flat, P.S_JET, D.rcs, deg, z)
    for deg in (0.0, 90.0, 270.0):
        put(part, hull, flat, 0.24, D.door, deg, 0.31, 0.55, 0.60, "Metal" if v.skin == 1 else "Livery2", "Dark", 0.05)
    for deg in (22.0, 202.0):
        put(part, hull, flat, 0.20, D.camera, deg, 0.31)
    for deg in (112.0, 248.0, 338.0):
        put(part, hull, flat, 0.24, D.patch, deg, 0.31)
    for z in (0.055, L - 0.055):
        rivets(part, hull, z)
    conduit(part, r, 0.0, L - 0.06, v.skin)
    return part


def fairing(v, half):
    """Metade da carenagem: o trecho reto curto e a ogiva afiada, com a ponta na cor de destaque."""
    H, R, _ = P.PARTS["Fairing"]
    part = artlib.Part(v.asset(f"Fairing_{half}"))
    t0, t1 = (0.0, math.pi) if half == "A" else (math.pi, TAU)
    z0, w = 0.45, 0.015
    curve = artlib.ogive(R, z0, H - z0, 0.05 if v.skin == 1 else 0.07)
    outer = [(R, 0.0)] + curve
    inner = offset_inward(outer, w)
    inner[0] = (R - w, 0.0)
    base = "GlossBlack" if v.skin == 1 else "Dark"
    part.lathe([(R, 0.0), (R, 0.03)], "Metal", SEG, t0, t1)
    part.lathe([(R, 0.03), (R, 0.14)], base, SEG, t0, t1)
    part.lathe([(R, 0.14), (R, 0.36)], "Livery", SEG, t0, t1)
    part.lathe([(R, 0.36), (R, z0)], base, SEG, t0, t1)
    cut = next(k for k, (_, z) in enumerate(curve) if z > z0 + (H - z0) * 0.72)
    part.lathe(curve[:cut + 1], base, SEG, t0, t1)
    part.lathe(curve[cut:], "Accent", SEG, t0, t1)
    part.lathe(inner[::-1], "Livery2", SEG, t0, t1)
    part.lathe([(R - w, 0.0), (R, 0.0)], "Metal", SEG, t0, t1)
    for theta, want in ((t0, -1.0), (t1, 1.0)):
        c, s = math.cos(theta), math.sin(theta)
        for k in range(len(outer) - 1):
            pts = []
            for r, z in (outer[k], outer[k + 1], inner[k + 1], inner[k]):
                q = Vector((r * c, r * s, z))
                if all((q - o).length > 1e-6 for o in pts):
                    pts.append(q)
            if len(pts) > 2:
                part.quad(pts, "Metal", normal=Vector((-s, c, 0)) * want)
    for z in (0.08, 0.40):
        ro = R - w
        part.lathe([(ro, z + 0.01), (ro - 0.014, z + 0.01), (ro - 0.014, z - 0.01), (ro, z - 0.01)], "Metal", SEG, t0 + 0.03, t1 - 0.03, smooth=False)
        for t, way in ((t0 + 0.03, -1), (t1 - 0.03, 1)):    # as pontas da caverna, fechadas
            part.quad([(a * math.cos(t), a * math.sin(t), b) for a, b in ((ro, z + 0.01), (ro - 0.014, z + 0.01), (ro - 0.014, z - 0.01), (ro, z - 0.01))], "Metal", normal=(-math.sin(t) * way, math.cos(t) * way, 0))
    ro = lambda z: G.profile(outer, z)  # noqa: E731
    g = 0.40
    for edge, way in ((t0, 1), (t0 + math.pi, -1)):         # a cinta da emenda, com os fechos
        part.transformed(Matrix.Scale(g, 4), lambda: D.fairing_seam(part, lambda h: ro(h * g) / g, edge, way, 1.85 / g, [z / g for z in (0.20, 0.55, 0.90, 1.25)], 70, "Metal"))
    mid = t0 + math.pi / 2
    if half == "A":                             # a porta por onde se liga a carga
        D.mini(part, ro, 0.155, D.hatch, mid, 0.25, 0.70, 1.10, "GlossWhite", False)
    else:
        D.mini(part, ro, 0.32, D.patch, mid, 0.25)
    for s in (-1, 1):
        D.mini(part, ro, 0.28, D.door, mid + s * 0.70, 0.25, 0.36, 0.44, "GlossWhite", "Metal", 0.05)
    for j in range(4):                          # as saídas de ar, com a lâmina que só abre para fora
        a = t0 + math.pi * (j + 0.5) / 4
        D.pad(part, ro, a, 0.095, 0.090, 0.048, 0.003, "Metal", 0.020)
        D.pad(part, ro, a, 0.095, 0.072, 0.030, 0.0045, "Dark", 0.013)
        D.pad(part, ro, a, 0.099, 0.066, 0.015, 0.008, "Metal", 0.006)
    D.stud_ring(part, ro, 0.050, 26, 0.0045, 0.0025, "Metal", t0=t0 + 0.12, t1=t0 + math.pi - 0.12)
    for z0_, z1_ in ((0.10, 0.38), (0.43, 0.80), (0.82, 1.20)):
        D.quilt(part, lambda h: ro(h) - w, t0 + 0.08, t1 - 0.08, z0_, z1_, 5, 1, B.seeded(f"forro{v.v}{half}{z0_}"), 0.009, "Body")
    return part


def fin(v):
    """Aleta: perfil em losango, com o bordo de ataque reforçado. O pivô é o pé dela no casco, e ela se estende em +X."""
    part = artlib.Part(v.asset("Fin"))
    S_, H, t = P.FIN_SPAN, P.FIN_HEIGHT, P.FIN_THICK
    skin = "GlossBlack" if v.skin == 1 else "Dark"
    trail, lead = [(0.0, 0.08), (S_, 0.0)], [(0.0, H), (S_, 0.95)]         # o bordo de fuga, embaixo, e o de ataque, em cima, na raiz e na ponta
    n = 10
    rows = {1: [], -1: []}
    for k in range(n + 1):
        u = k / n
        x = S_ * u
        z0, z1 = trail[0][1] + (trail[1][1] - trail[0][1]) * u, lead[0][1] + (lead[1][1] - lead[0][1]) * u
        half = t / 2 * (1 - 0.55 * u)
        for s in (1, -1):
            rows[s].append([(x, s * h * half, z0 + (z1 - z0) * f) for f, h in ((0.0, 0.10), (0.12, 0.75), (0.45, 1.0), (0.80, 0.75), (1.0, 0.06))])
    for s in (1, -1):
        for j, slot in enumerate((skin, skin, skin, "Metal")):
            for a, b in zip(rows[s], rows[s][1:]):
                part.quad([a[j], b[j], b[j + 1], a[j + 1]], slot, normal=(0, s, 0))
    for j in range(n):                          # fecha os dois bordos e a ponta
        for e, nz in ((0, -1), (4, 1)):
            a, b = rows[1][j][e], rows[1][j + 1][e]
            c, d = rows[-1][j + 1][e], rows[-1][j][e]
            part.quad([a, b, c, d], "Metal" if e else skin, normal=(0, 0, nz))
    part.quad(rows[1][-1] + rows[-1][-1][::-1], "Accent", normal=(1, 0, 0))
    for s in (1, -1):                           # a faixa da ponta e a cantoneira da raiz, com os parafusos
        a, b = rows[s][8], rows[s][10]
        for j in range(3):
            part.quad([Vector(q) + Vector((0, s * 0.002, 0)) for q in (a[j], b[j], b[j + 1], a[j + 1])], "Accent", normal=(0, s, 0))
        part.box((0.035, s * (t / 2 + 0.006), H * 0.48), (0.07, 0.014, H * 0.86), "Metal")
        for k in range(12):
            z = H * (0.08 + 0.80 * k / 11)
            part.tube((0.045, s * (t / 2 + 0.012), z), (0.045, s * (t / 2 + 0.020), z), 0.009, "Dark", 6, caps=True, smooth=False)
    return part


def collar():
    """O colar do mastro: uma meia-lua que preenche o vão entre a garra de cima e o 3º motor. Vai presa ao mastro e deita com ele. O pivô é o
    eixo do foguete, na altura da garra, e o lado aberto é +X."""
    part = artlib.Part(P.COLLAR_ASSET)
    ri, ro, h = P.R3 + P.PROTRUSION + 0.005, LL.N1.clear + 0.03, P.COLLAR_H / 2
    a0, a1 = math.radians(96), math.radians(264)
    for prof, slot in (([(ri + 0.03, -h), (ro, -h)], "Accent"), ([(ro, -h), (ro, h)], "Accent"), ([(ro, h), (ri + 0.03, h)], "Accent"), ([(ri, h * 0.8), (ri, -h * 0.8)], "Dark"),
                       ([(ri + 0.03, h), (ri + 0.03, h * 0.8)], "Dark"), ([(ri + 0.03, h * 0.8), (ri, h * 0.8)], "Dark"), ([(ri, -h * 0.8), (ri + 0.03, -h * 0.8)], "Dark"), ([(ri + 0.03, -h * 0.8), (ri + 0.03, -h)], "Dark")):
        part.lathe(prof, slot, SEG, a0, a1)
    for t, w in ((a0, 1), (a1, -1)):
        c, s = math.cos(t), math.sin(t)
        part.quad([(r * c, r * s, z) for r, z in ((ri, -h * 0.8), (ro, -h), (ro, h), (ri, h * 0.8))], "Accent", normal=(s * w, -c * w, 0))
    for k in range(5):                          # nervuras, em cima e embaixo
        t = a0 + (a1 - a0) * (k + 0.5) / 5
        for z in (-h - 0.012, h + 0.012):
            m = (ri + ro) / 2 + 0.02
            part.box((m * math.cos(t), m * math.sin(t), z), (ro - ri - 0.06, 0.03, 0.024), "Metal", rotation_z=t)
    return part


def make(v, name):
    if name == "Fin":
        return fin(v)
    if name.startswith("Fairing"):
        return fairing(v, name[-1])
    return motor(v, name) if name.startswith("Motor") else interstage(v, name) if name.startswith("Inter") else stage4(v)


# --- Conferências -------------------------------------------------------------------------------------------------------------------------------

def check_part(v, name, part):
    vs = [q.co for q in part.bm.verts]
    lo, hi = min(q.z for q in vs), max(q.z for q in vs)
    who = part.name
    PROBLEMS.extend(encaixe.report(part) + encaixe.loose_ends(part))
    if name == "Fin":
        if min(q.x for q in vs) < -0.001 or abs(max(q.x for q in vs) - P.FIN_SPAN) > 0.002 or lo < -0.001 or hi > P.FIN_HEIGHT + 0.001:
            PROBLEMS.append(f"{who}: fora das medidas")
        return
    L, r0, r1 = P.PARTS[name.split("_")[0]]
    floor = -P.NOZZLES[name][1] if name in P.NOZZLES else 0.0
    reach = max(math.hypot(q.x, q.y) - (r0 + (max(r1, 0.0) - r0) * min(max(q.z / L, 0.0), 1.0) if r1 else r0) for q in vs)
    if abs(lo - floor) > 2e-3 or abs(hi - L) > 2e-3 or reach > P.PROTRUSION + 1e-3:
        PROBLEMS.append(f"{who}: z de {lo:.3f} a {hi:.3f} (esperado {floor} a {L}), saliência {reach:.3f}")


def check_nozzles(v, parts):
    """Cada bocal dentro da saia, sem tocar nela."""
    for motor_, inter in (("Motor2", "Inter12"), ("Motor3", "Inter23"), ("Stage4", "Inter34")):
        a, b = PP.triangulated(parts[inter].bm), PP.triangulated(parts[motor_].bm)
        b.transform(Matrix.Translation((0, 0, P.PARTS[inter][0])))
        a.faces.ensure_lookup_table()
        b.faces.ensure_lookup_table()
        bad = [q for i, j in BVHTree.FromBMesh(b).overlap(BVHTree.FromBMesh(a)) for q in (*PP.crossings(b.faces[i], a.faces[j]), *PP.crossings(a.faces[j], b.faces[i])) if q.z < P.PARTS[inter][0] - 0.004]
        if bad:
            PROBLEMS.append(f"{v.preset}: o {motor_} bate no {inter}, em {[tuple(round(c, 2) for c in q) for q in bad[:3]]}")
        a.free()
        b.free()


def check_pad(v, parts):
    """O foguete montado na plataforma de nível 1: não entra na mesa nem no mastro, que sai de ré sem tocar nas aletas."""
    full = artlib.Part("montado")
    for name, z in P.stack_z()[0]:
        for n in (("Fairing_A", "Fairing_B") if name == "Fairing" else (name,)):
            copy(full, parts[n], Matrix.Translation((0, 0, P.REST + z)))
    for a in P.FIN_YAWS.values():
        copy(full, parts["Fin"], Matrix.Translation((0, 0, P.REST)) @ Matrix.Rotation(math.radians(a), 4, "Z") @ Matrix.Translation((P.R1, 0, P.FIN_Z)))
    rocket = PP.triangulated(full.bm)
    tree = BVHTree.FromBMesh(rocket)
    table, mast, neck = artlib.Part("mesa"), artlib.Part("mastro"), collar()
    N1.table(table)
    N1.mast(mast)
    PROBLEMS.extend(N1.loose(mast))
    copy(mast, neck, Matrix.Translation((-LL.N1.hinge[0], 0, P.COLLAR_Z - LL.N1.hinge[2])))

    def hits(bm, skip):
        bm.faces.ensure_lookup_table()
        out = []
        for i, j in BVHTree.FromBMesh(bm).overlap(tree):
            f, g = bm.faces[i], rocket.faces[j]
            out += [q for q in (*PP.crossings(f, g), *PP.crossings(g, f)) if not skip(q)]
        return out
    still = PP.triangulated(table.bm)
    bad = hits(still, lambda q: math.hypot(q.x, q.y) < 0.80 and q.z < P.REST + 0.02)        # as garras encostam na borda de baixo do casco
    if bad:
        PROBLEMS.append(f"Carcará V{v.v}: bate na mesa em {[tuple(round(c, 2) for c in q) for q in bad[:3]]}")
    still.free()
    base = PP.triangulated(mast.bm)
    for deg in (0, -1, -2, -4, -7, -12, -20, -40):
        m = base.copy()
        m.transform(Matrix.Translation(LL.N1.hinge) @ Matrix.Rotation(math.radians(deg), 4, "Y"))
        bad = hits(m, lambda q: False)
        m.free()
        if bad:
            PROBLEMS.append(f"Carcará V{v.v}: o mastro bate a {deg}° em {[tuple(round(c, 2) for c in q) for q in bad[:3]]}")
            break
    for p in (full, table, mast, neck):
        p.bm.free()
    base.free()
    rocket.free()
    print(f"{v.preset}: conferido na mesa e no mastro da plataforma de nível 1")


def copy(part, src, m):
    """Copia a geometria de outra peça em construção, só para as conferências."""
    vs = [part.bm.verts.new(m @ q.co) for q in src.bm.verts]
    src.bm.verts.index_update()
    for f in src.bm.faces:
        g = part.bm.faces.new([vs[q.index] for q in f.verts])
        g.material_index = 0


# --- Revisão ---------------------------------------------------------------------------------------------------------------------------------------

def assemble(v, objs, x=0.0, y=0.0, z=P.REST, gap=0.0, opened=0.0):
    out = []
    for k, (name, zz) in enumerate(P.stack_z()[0]):
        at = z + zz + gap * k
        if name == "Fairing":
            out += [G.inst(objs, v.asset(f"Fairing_{h}"), x, y + s * opened, at) for s, h in ((1, "A"), (-1, "B"))]
            continue
        out.append(G.inst(objs, v.asset(name), x, y, at))
        if name == "Motor1":
            for a in P.FIN_YAWS.values():
                t = math.radians(a)
                flip = -1 if K.FBX_MIRROR_Y else 1
                d = P.R1 + gap * 0.5
                out.append(G.inst(objs, v.asset("Fin"), x + d * math.cos(t), y + d * math.sin(t), at + P.FIN_Z, Matrix.Rotation(flip * t, 4, "Z")))
    return out


def review(objs):
    shoot = G.big_scene(objs)
    v1, v2 = P.VERSIONS
    sets = {"versoes": assemble(v1, objs, 0, 2.2) + assemble(v2, objs, 0, -2.2)}
    for v in P.VERSIONS:
        pile = assemble(v, objs, 0, 0, 0.0, gap=0.95, opened=0.6)
        for o in pile:
            o.matrix_world = Matrix.Translation((0, 0, 2.0)) @ Matrix.Rotation(math.radians(90), 4, "X") @ o.matrix_world
        sets[f"V{v.v}_explodido"] = pile
    table, mast = artlib.Part("mesa"), artlib.Part("mastro")
    N1.table(table)
    N1.mast(mast)
    pad = [table.build(mirror_y=K.FBX_MIRROR_Y), mast.build(mirror_y=K.FBX_MIRROR_Y)]
    pad[1].location = LL.N1.hinge
    sets["plataforma"] = assemble(v1, objs) + pad + [G.inst(objs, P.COLLAR_ASSET, 0, 0, P.COLLAR_Z)]
    sets["bocais"] = [G.inst(objs, v.asset(n), 0, y + k * 4.6 - 2.3, 1.7) for k, v in enumerate(P.VERSIONS) for n, y in (("Motor2", -1.2), ("Motor3", 0.0), ("Stage4", 1.0))]
    Rz = lambda d: Matrix.Rotation(rad(d), 4, "Z")  # noqa: E731
    sets["computadores"] = [G.inst(objs, v.asset("Stage4"), 0, 1.1 * k - 0.55, 1.6) for k, v in enumerate(P.VERSIONS)]
    sets["dentro"] = [G.inst(objs, v.asset("Fairing_A"), 0, 1.2 * k - 0.6, 0.0, Rz(-90)) for k, v in enumerate(P.VERSIONS)]
    sets["saias"] = [G.inst(objs, v.asset(n), 0, y + 2.6 * k - 1.3, 0.0, Rz(d)) for k, v in enumerate(P.VERSIONS) for n, y, d in (("Inter12", -0.7, 0.0), ("Inter23", 0.35, 200.0))]
    for g in sets.values():
        for o in g:
            o.hide_render = True
    if "--rascunho" in sys.argv:                # um quarto dos pontos e poucas amostras, para corrigir sem esperar
        bpy.context.scene.render.resolution_percentage, bpy.context.scene.cycles.samples = 100, 16
    only = next((a.split("=")[1].split(",") for a in sys.argv if a.startswith("--shots=")), [])
    shots = [("versoes", (34.0, -8.0, 5.0), (0.0, 0.0, 9.8), 34), ("base", (5.6, -4.2, 2.0), (0.0, 0.6, 2.2), 26, 0.1), ("plataforma", (17.5, -18.5, 5.5), (-0.6, 0.0, 9.9), 25, 0.1), ("colar", (1.6, -4.2, 17.4), (-0.5, 0.0, 16.2), 34, 0.2),
             ("aletas", (3.4, 4.6, 3.3), (0.2, 2.3, 2.5), 28, 0.1), ("motor1", (3.0, 4.4, 6.0), (0.0, 2.2, 5.3), 26, 0.1), ("bocal", (1.7, 1.0, 0.75), (0.0, 2.15, 1.0), 28, 0.2), ("topo", (2.6, 3.8, 16.9), (0.0, 2.2, 16.6), 24, 0.1),
             ("topo2", (2.6, -0.6, 16.9), (0.0, -2.2, 16.6), 24, 0.1), ("costas", (-3.2, 4.0, 11.0), (0.0, 2.2, 10.4), 24, 0.1), ("carenagem", (0.6, 5.4, 18.5), (0.0, 2.3, 18.2), 28, 0.1), ("fundo4", (1.5, -0.9, 0.75), (0.0, 0.0, 1.65), 34, 0.2),
             ("computadores", (1.9, -0.9, 3.4), (0.0, 0.0, 2.0), 30, 0.1), ("dentro", (3.4, 0.0, 1.6), (0.0, 0.0, 0.75), 30, 0.1), ("saias", (5.0, 0.0, 1.9), (0.0, 0.0, 0.6), 32, 0.1),
             ("garra", (0.3, -2.9, 17.0), (-1.2, 0.0, 16.2), 30, 0.2), ("garra2", (-1.0, 2.6, 17.2), (-1.0, 0.0, 16.2), 28, 0.2), ("mesa", (4.2, -5.0, 3.4), (0.0, 0.0, 1.9), 28, 0.2), ("bocais", (7.0, -1.0, 0.5), (0.0, 0.0, 1.9), 30, 0.2)]
    shots += [(f"V{v.v}_explodido", (24.0, 9.0, 6.0), (0.0, 11.6, 1.8), 27) for v in P.VERSIONS]
    use = {**{k: "versoes" for k in ("aletas", "motor1", "bocal", "topo", "topo2", "costas", "carenagem")}, "fundo4": "computadores", "base": "versoes", "colar": "plataforma", "mesa": "plataforma", "garra": "plataforma", "garra2": "plataforma"}
    for name, *view in shots:
        if only and name not in only:
            continue
        for o in sets[use.get(name, name)]:
            o.hide_render = False
        shoot(OUT / f"review_carcara_{name}.png", *view)
        for o in sets[use.get(name, name)]:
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
        print(f"{name:26s} tri={artlib.triangle_count(obj):7d}  slots={[m.name for m in obj.data.materials]}")
        if "--no-export" not in args:
            export(obj)
        for c in obj.children:
            c.name = f"{name}:{c.name}"
    for v in P.VERSIONS:
        names = [a.split(f"_V{v.v}_")[1] for a in v.assets]
        parts = {n: make(v, n) for n in names}
        for n in names:
            check_part(v, n, parts[n])
        check_nozzles(v, parts)
        check_pad(v, parts)
        for n in names:
            done(v.asset(n), parts[n], P.sockets(n.split("_")[0]))
        print(f"{v.preset}: {P.REST + P.stack_z()[1]:.2f} m")
    done(P.COLLAR_ASSET, collar())
    if PROBLEMS:
        raise SystemExit("Carcará fora das medidas:\n  " + "\n  ".join(PROBLEMS))
    if "--review" in args:
        review(objs)


if __name__ == "__main__":
    main()
