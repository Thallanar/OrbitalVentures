"""Gera as peças do Jaburu (SM_Jaburu_*) e a plataforma de nível 2 adaptada para ele (SM_LaunchPad_Jaburu e os dois braços), e exporta um FBX por
peça em Intermediate/Art/.

    blender -b -P Tools/Art/build_jaburu.py               # só os FBX
    blender -b -P Tools/Art/build_jaburu.py -- --review   # FBX e Intermediate/Art/Imagens/revisao/foguetes/jaburu/review_jaburu_*.png (--shots=a,b escolhe)

A plataforma inteira é a do gerador de nível 2, rodado com outras medidas de mesa, garras e braços. A SM_LaunchPad não muda. Medidas em
jaburu_params.py; regras em docs/Arte/ContratoDeModelagem.md, seção Jaburu.
"""

import math
import sys
from pathlib import Path
from types import SimpleNamespace

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artlib  # noqa: E402
import build_gaviao as GV  # noqa: E402
import build_hangar as B  # noqa: E402
import build_launchpad as BL  # noqa: E402
import build_rocket_parts as G  # noqa: E402
import build_tucano as T  # noqa: E402
import encaixe  # noqa: E402
import jaburu_params as P  # noqa: E402
import kestrel9_params as K  # noqa: E402
import launchpad_params as L  # noqa: E402
import pad_props as PP  # noqa: E402
import rocket_props as D  # noqa: E402
from build_kestrel9 import export, offset_inward  # noqa: E402
from lab_props import solid_lathe  # noqa: E402

OUT = B.OUT
TAU = 2 * math.pi
SEG = 128
STEEL = "GlossSilver"
PROBLEMS = []


# --- Corpo ---------------------------------------------------------------------------------------------------------------------------------------

rad = math.radians


def body(z):
    return P.R


def studs(part, *zs, r=None, n=130, clear=()):
    """Fileiras de rebites em volta do corpo, menos sob o conduíte e nos ângulos (graus, meia largura em m) de `clear`."""
    r = r or P.R
    for z in zs:
        D.stud_ring(part, lambda q: r, z, n, 0.009, 0.005, "Metal", skip=lambda a: any(abs(math.remainder(a - rad(d), TAU)) * r < w for d, w in ((180.0, 0.23), *clear)))


def tank_kit(part, name, slot=STEEL):
    """Os respiros do oxigênio, cada um com a válvula de alívio ao lado."""
    for d, z in P.VENTS[name]:
        D.vent(part, body, rad(d), z, slot)
        D.relief(part, body, rad(d) - math.copysign(0.42 / P.R, d - 180.0), z)


def steel(part, r, z0, z1, name, bands=(), pitch=1.15, avoid=()):
    """O aço polido, soldado em anéis: cada anel reflete um pouco diferente, com o cordão de solda entre eles e as costuras verticais desencontradas.
    `avoid`: [(ângulo em graus, altura)] das peças do casco, onde não passa costura."""
    rng = B.seeded("jaburu" + name)
    n = max(1, round((z1 - z0) / pitch))
    seams = [z0 + (z1 - z0) * k / n for k in range(1, n)]
    cuts = sorted({z0, z1, *seams} | {c for a, b, _ in bands for c in (a, b)})
    for a, b in zip(cuts, cuts[1:]):
        if b - a > 1e-6:
            m = (a + b) / 2
            part.lathe([(r, a), (r, b)], next((s for x, y, s in bands if x <= m <= y), STEEL), SEG, panel=rng.random())
    for z in seams:
        if not any(x - 0.03 < z < y + 0.03 for x, y, _ in bands):
            part.lathe([(r, z - 0.020), (r + 0.005, z - 0.008), (r + 0.005, z + 0.008), (r, z + 0.020)], "Metal", SEG)
    marks = [z0, *seams, z1]
    for j, (a, b) in enumerate(zip(marks, marks[1:])):
        if any(x < b and y > a for x, y, _ in bands):
            continue
        for k in range(3):
            t = TAU * k / 3 + 0.7 * j
            if abs(math.remainder(t - math.pi, TAU)) > 0.2 and not any(a - 0.3 < z < b + 0.3 and abs(math.remainder(t - rad(d), TAU)) * r < 0.42 for d, z in avoid):
                part.box(((r + 0.001) * math.cos(t), (r + 0.001) * math.sin(t), (a + b) / 2), (0.008, 0.022, b - a - 0.05), "Metal", rotation_z=t)


def tail(part):
    H, r = P.PARTS["Tail"], P.R
    T.lay(part, r, H, lambda k: G.joint(part, 0.0, 1, 0.1))
    e, zf = T.ends_edge(r), P.TAIL_FLARE
    part.lathe([(P.R_TAIL - 0.06, 0.0), (P.R_TAIL, 0.02), (P.R_TAIL, 0.10)], "Metal", SEG)
    for a, b, s in ((0.10, 0.16, "Metal"), (0.16, zf, "Dark")):
        part.lathe([(P.radius(a) if a > 0.10 else P.R_TAIL, a), (P.radius(b), b)], s, SEG)
    part.lathe([(r, zf), (r, zf + 0.12)], "Accent", SEG)
    steel(part, r, zf + 0.12, H - e, "cauda", avoid=[(d, P.TSM_PLATE_Z) for d in P.TSM_YAWS])
    q, n = P.ENGINES                            # a placa térmica, com um poço para cada motor
    D.engine_plate(part, [(q * math.cos(TAU * k / n), q * math.sin(TAU * k / n)) for k in range(n)], P.R_TAIL - 0.06, 0.0, P.ENGINE[2], P.WELL_R, (0.27, 0.36, 0.014),
                   [(TAU * (k + 0.5) / n, 1.15, P.R_TAIL - 0.09) for k in range(n)], SEG)
    for d in P.CLAMPS:
        D.holddown(part, P.radius, rad(d), 0.12, 0.78, 0.36, 0.070)
    for d in (22.5, 337.5, 112.5, 247.5):
        D.door(part, P.radius, rad(d), 0.68, 0.40, 0.56, "Dark", "Metal", 0.05)
    for d, tag in zip(P.TSM_YAWS, ("Livery", "Accent")):         # de frente para os mastros da cauda
        D.umbilical(part, body, rad(d), P.TSM_PLATE_Z, 0.46, 0.48, [(0.0, 0.10, 0.085, tag), (0.0, -0.13, 0.060, tag)], [(-0.15, -0.13, 0.030), (0.15, -0.13, 0.030)], face=0.045)
    studs(part, zf + 0.17, clear=((45.0, 0.18), (135.0, 0.18), (225.0, 0.18), (315.0, 0.18)))
    for a in P.FIN_YAWS:                        # a chapa onde a aleta parafusa
        t = math.radians(a)
        c, s = math.cos(t), math.sin(t)
        part.beam(((P.radius(1.3) + 0.004) * c, (P.radius(1.3) + 0.004) * s, 1.3), ((r + 0.004) * c, (r + 0.004) * s, H - e - 0.02), 0.30, "Metal", height=0.03, up=(c, s, 0))
    T.conduit(part, r, 1.45, H, start=True)


def tank1(part):
    H, r = P.PARTS["Tank1"], P.R
    e = T.ends(part, r, H)
    steel(part, r, e, H - e, "tanque1", [(13.80, 13.95, "Accent"), (13.95, 16.60, "Livery"), (16.60, 16.75, "Accent")],
          avoid=[*P.VENTS["Tank1"], (60.0, 3.04), (300.0, 3.04), *((d, z) for d in P.FIN_YAWS for z in (0.6, 1.6, 12.48))])
    tank_kit(part, "Tank1")
    for d in (60.0, 300.0):
        D.manhole(part, body, rad(d), 3.04, 0.26, STEEL)
    for d in (30.0, 330.0):
        D.camera(part, body, rad(d), 20.74, STEEL)
    studs(part, 0.15, H - 0.15)
    for a in P.FIN_YAWS:                        # a ponta da raiz das aletas passa para esta peça
        t = math.radians(a)
        c, s = math.cos(t), math.sin(t)
        part.box(((r + 0.004) * c, (r + 0.004) * s, 1.06), (0.03, 0.30, 1.65), "Metal", rotation_z=t)
    x, q = r + 0.045, 0.04                      # a linha de pressurização e a de dreno, no lado +X
    for s, slot in ((-0.10, "Metal"), (0.10, "Dark")):
        a = s / r
        part.tube((x * math.cos(a), x * math.sin(a), 0.4), (x * math.cos(a), x * math.sin(a), H - 0.4), q, slot, 18, caps=True)
    for k in range(10):
        part.box((r + 0.035, 0, 1.2 + k * 2.2), (0.11, 0.36, 0.07), "Metal")
    for z in (0.44, H - 0.44):                  # onde os dois canos entram no casco: antes, acabavam no ar
        D.shoe(part, body, 0.0, z, 0.30, 0.30, 0.088)
    GV.hatches(part, r, 12.48, 4, 0.14, 0.14)
    T.conduit(part, r, 0.0, H)


def interstage(part):
    H, r = P.PARTS["Interstage"], P.R
    T.lay(part, r, 0.0, lambda k: G.joint(part, 0.0, -1, 0.1))
    e = T.ends_edge(r)
    ri = r - 0.04
    for a, b, s in ((e, 0.35, "Accent"), (0.35, H - 0.45, "GlossBlack"), (H - 0.45, H - 0.30, "Accent"), (H - 0.30, H, "Metal")):
        part.lathe([(r, a), (r, b)], s, SEG)
    part.lathe([(r, H), (ri, H)], "Metal", SEG)
    part.lathe([(ri, H), (ri, 0.04)], "Dark", SEG)
    part.lathe([(ri * math.cos(t), 0.04 + 0.40 * math.sin(t)) for t in (math.pi / 2 * k / 14 for k in range(15))], STEEL, SEG)
    for k in range(36):                         # longarinas por dentro
        a = TAU * (k + 0.5) / 36
        part.box(((ri - 0.025) * math.cos(a), (ri - 0.025) * math.sin(a), H / 2), (0.05, 0.045, H - 0.2), "Metal", rotation_z=a)
    for k in range(6):                          # empurradores da separação
        a = TAU * (k + 0.5) / 6
        c, s = (ri - 0.09) * math.cos(a), (ri - 0.09) * math.sin(a)
        part.tube((c, s, H - 0.75), (c, s, H - 0.01), 0.045, STEEL, 16, caps=True)
        for z in (H - 0.66, H - 0.26):          # as braçadeiras, da parede ao empurrador
            part.box(((ri - 0.045) * math.cos(a), (ri - 0.045) * math.sin(a), z), (0.11, 0.13, 0.07), "Metal", rotation_z=a)
    for k in range(4):                          # os motores que freiam o 1º estágio, em calotas
        a = TAU * (k + 0.5) / 4
        c, s = math.cos(a), math.sin(a)
        part.tube(((r - 0.02) * c, (r - 0.02) * s, 1.1), ((r + 0.07) * c, (r + 0.07) * s, 1.1), 0.15, "Metal", 28, caps=True)
        part.tube(((r + 0.065) * c, (r + 0.065) * s, 1.1), ((r + 0.078) * c, (r + 0.078) * s, 1.1), 0.10, "Dark", 24, caps=True)
    D.hatch(part, body, 0.0, 2.30, 0.64, 1.05, "GlossBlack")
    for d in (90.0, 270.0):
        D.door(part, body, rad(d), 2.30, 0.50, 0.58, "GlossBlack", "Metal", 0.05)
        D.camera(part, body, rad(d), 3.20, "GlossBlack")
    studs(part, 0.15, H - 0.15)
    T.conduit(part, r, 0.0, H)


def stage2(part):
    H, r = P.PARTS["Stage2"], P.R
    T.lay(part, r, 0.0, lambda k: G.joint(part, 0.0, -1))
    T.lay(part, r, H, lambda k: G.joint(part, 0.0, 1, 0.1))
    e = T.ends_edge(r)
    steel(part, r, e, H - e, "estagio2", [(7.0, 7.12, "Accent"), (7.12, 8.60, "Livery"), (8.60, 8.72, "Accent")],
          avoid=[*P.VENTS["Stage2"], *P.JETS["Stage2"], (165.0, P.ARM_S2_PLATE_Z), (195.0, P.ARM_S2_PLATE_Z), *((d, 0.67) for d in (22.0, 78.0, 282.0, 338.0))])
    tank_kit(part, "Stage2")
    for d, z in P.JETS["Stage2"]:               # os jatos de manobra
        D.rcs(part, body, rad(d), z, STEEL)
    for d in (22.0, 78.0, 282.0, 338.0):
        D.door(part, body, rad(d), 0.67, 0.46, 0.60, STEEL, "Dark", 0.05)
    for s in (-1, 1):                           # de frente para o braço da torre, uma placa de cada lado do conduíte
        tag = "Livery" if s > 0 else "Accent"
        D.umbilical(part, body, math.pi + s * 0.37 / r, P.ARM_S2_PLATE_Z, 0.24, 0.84, [(0.0, 0.20, 0.070, tag), (0.0, -0.02, 0.070, tag)], [(-0.045, -0.19, 0.030), (0.045, -0.19, 0.030), (0.0, -0.28, 0.030)], face=0.040)
    studs(part, 0.15, H - 0.15)
    ri, zg = r - 0.055 * r / G.RR, P.UPPER_ENGINE[2]
    part.lathe([(ri, 1.0), (ri, 0.0)], "Dark", SEG)
    part.lathe([(0.0, 1.05), (ri, 1.0)], "Foil", SEG)
    part.lathe([(0.20, zg + 0.01), (0.95, 1.01)], "Metal", 64)
    part.lathe([(0.0, zg + 0.005), (0.20, zg + 0.01)], "Metal", 48)
    for k in range(6):                          # as garrafas de hélio
        a = TAU * (k + 0.5) / 6
        c, f = Vector((1.12 * math.cos(a), 1.12 * math.sin(a), 0.60)), Vector((math.cos(a), math.sin(a), 0))
        D.bottle(part, c, 0.19, slot="Accent" if k % 2 else "GlossBlack")       # presa por um berço, com o cano até o fundo
        part.lathe([(0.14, 1.03), (0.14, 0.60 + 0.12)], "Metal", 28, offset=c[:2])
        D.pipe(part, [c - f * 0.185 - Vector((0, 0, 0.03)), c - f * 0.26 - Vector((0, 0, 0.03)), Vector((c.x, c.y, 1.02)) - f * 0.26], 0.015)
    T.conduit(part, r, 0.0, H)


def collar(part):
    """O colar vermelho do jaburu: os computadores e, em cima, o adaptador largo da carga."""
    H, r = P.PARTS["Collar"], P.R
    T.lay(part, r, 0.0, lambda k: G.joint(part, 0.0, -1, 0.1))
    T.lay(part, r, H, lambda k: G.joint(part, 0.0, 1))
    e = T.ends_edge(r)
    T.shell(part, r, e, H - e, 2, (), "GlossRed")
    ri, deck = r - 0.055 * r / G.RR, H - 0.70
    part.lathe([(ri, H), (ri, deck)], "Dark", SEG)
    part.lathe([(ri, deck), (0.0, deck)], "Foil", SEG)
    solid_lathe(part, [(1.15, deck), (0.92, H - 0.08), (1.00, H - 0.08), (1.00, H - 0.01), (0.84, H - 0.01), (0.84, deck + 0.05), (0.0, deck + 0.05)], "Metal", 72)
    for k in range(8):
        a = TAU * (k + 0.5) / 8
        part.box((1.26 * math.cos(a), 1.26 * math.sin(a), deck + 0.13), (0.14, 0.40, 0.26), ("Body", "Accent", "Livery2")[k % 3], rotation_z=a)
        D.cable(part, 1.26, TAU * k / 8, math.pi / 8 - math.atan(0.20 / 1.26), deck)
    GV.hatches(part, r, 1.30, 6, 0.18, 0.17, 0.5)
    for d in (0.0, 60.0, 120.0, 240.0, 300.0):
        D.patch(part, body, rad(d), 1.30, 0.26)
    studs(part, 0.15, H - 0.15)
    T.conduit(part, r, 0.0, H - 0.15, end=True)


def fairing(half):
    """A cabeça do jaburu: o cone preto que abre, o corpo branco, e a ogiva preta que termina num bico comprido."""
    H, r0, r, w = P.PARTS["Fairing"], P.R, P.R_HEAD, P.FAIRING_WALL
    part = artlib.Part(P.asset(f"Fairing_{half}"))
    t0, t1 = (0.0, math.pi) if half == "A" else (math.pi, TAU)
    za, z0 = P.FAIRING_FLARE, P.FAIRING_CYL
    curve = artlib.ogive(r, z0, H - z0, 0.20)
    neck = [(r0, 0.0), (r0, 0.12)] + [(r0 + (r - r0) * (3 * f * f - 2 * f ** 3), 0.12 + (za - 0.12) * f) for f in (k / 16 for k in range(1, 17))]
    outer = neck + curve
    inner = offset_inward(outer, w)
    inner[0] = (r0 - w, 0.0)
    part.lathe(neck[:2], "Metal", SEG, t0, t1)
    part.lathe(neck[1:], "GlossBlack", SEG, t0, t1)
    for a, b, s in ((za, za + 0.15, "Accent"), (za + 0.15, 6.2, "GlossWhite"), (6.2, 6.35, "Accent"), (6.35, 8.0, "Livery"), (8.0, 8.15, "Accent"), (8.15, z0, "GlossWhite")):
        part.lathe([(r, a), (r, b)], s, SEG, t0, t1)
    at = lambda f: next(k for k, (_, z) in enumerate(curve) if z > z0 + (H - z0) * f)  # noqa: E731
    c1, c2 = at(0.16), at(0.20)
    for a, b, s in ((0, c1, "GlossWhite"), (c1, c2, "GlossRed"), (c2, len(curve) - 1, "GlossBlack")):
        part.lathe(curve[a:b + 1], s, SEG, t0, t1)
    part.lathe(inner[::-1], "Livery2", SEG, t0, t1)
    part.lathe([(r0 - w, 0.0), (r0, 0.0)], "Metal", SEG, t0, t1)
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
    q = r - w
    for k in range(10):                         # as cavernas e as mantas de som, por dentro
        z = za + 0.25 + k * 0.96
        part.lathe([(q, z + 0.04), (q - 0.06, z + 0.04), (q - 0.06, z - 0.04), (q, z - 0.04)], "Metal", SEG, t0 + 0.02, t1 - 0.02, smooth=False)
        if k < 9:
            D.quilt(part, lambda h: q, t0 + 0.05, t1 - 0.05, z + 0.06, z + 0.90, 9, 1, B.seeded(f"forro{half}{k}"), 0.024, "Body")
    for k in range(6):                          # as saídas de ar, que deixam a pressão escapar na subida
        a = t0 + (t1 - t0) * (k + 0.5) / 6
        if abs(math.remainder(a - math.pi, TAU)) > 0.35:
            c, s = math.cos(a), math.sin(a)
            part.tube(((r - 0.01) * c, (r - 0.01) * s, 4.1), ((r + 0.012) * c, (r + 0.012) * s, 4.1), 0.13, "Metal", 28, caps=True)
            part.tube(((r + 0.010) * c, (r + 0.010) * s, 4.1), ((r + 0.016) * c, (r + 0.016) * s, 4.1), 0.10, "Dark", 24, caps=True)
    pts = sorted((z, x) for x, z in outer)

    def ro(z):
        for (za_, ra), (zb, rb) in zip(pts, pts[1:]):
            if za_ <= z <= zb and zb > za_:
                return ra + (rb - ra) * (z - za_) / (zb - za_)
        return pts[0][1] if z < pts[0][0] else pts[-1][1]
    arm, one = P.ARM_FAIRING_PLATE_Z, half == "A"
    for edge, way in ((t0, 1), (t0 + math.pi, -1)):         # a cinta da emenda, com os fechos, e a ligação com o braço da torre
        tower = math.cos(edge) < 0
        D.fairing_seam(part, ro, edge, way, H - 1.6, [z for z in (0.6 + 1.25 * j_ for j_ in range(14)) if not (tower and abs(z - arm) < 0.75)], 100, "Metal")
        if tower:
            D.umbilical(part, ro, edge + way * 0.256 / r, arm, 0.30, 0.62, [(0.0, 0.10, 0.092, "Livery") if one else (0.0, 0.16, 0.055, "Accent")],
                        [(-0.06, -0.19, 0.034), (0.06, -0.19, 0.034)] if one else [(x, y, 0.034) for x in (-0.06, 0.06) for y in (0.0, -0.10, -0.20)], face=0.036)
    mid = t0 + math.pi / 2
    D.hatch(part, ro, mid, 5.15, 0.80, 1.25, rails=False)
    for s in (-1, 1):
        D.door(part, ro, mid + s * 0.55, 5.15, 0.50, 0.50, "GlossWhite")
    D.stud_ring(part, ro, 0.06, 56, 0.010, 0.006, "Dark", t0=t0 + 0.05, t1=t1 - 0.05)
    D.stud_ring(part, ro, za + 0.24, 110, 0.009, 0.005, "Metal", t0=t0 + 0.05, t1=t1 - 0.05)
    return part


def fin(part):
    """Aleta de aço com a ponta na cor da empresa. O pivô é o pé da raiz, no casco, e ela se estende em +X."""
    W, H = P.FIN
    r0 = P.radius(P.FIN_Z)
    x = lambda h: P.radius(P.FIN_Z + h) - r0 - 0.005  # noqa: E731
    zs = [0.0, P.TAIL_FLARE - P.FIN_Z, H]
    root = [(x(h), h) for h in zs]
    tip = [(W, -0.12), (W, 1.15)]
    cut = 0.66
    mid = [(root[0][0] + (W - root[0][0]) * cut, -0.12 * cut), (root[2][0] + (W - root[2][0]) * cut, H + (1.15 - H) * cut)]
    th = lambda p: 0.085 - 0.055 * max(0.0, min(1.0, p[0] / W))  # noqa: E731
    for s in (-1, 1):
        for pts, slot in (([root[0], mid[0], mid[1], root[2], root[1]], STEEL), ([mid[0], tip[0], tip[1], mid[1]], "Livery")):
            a = pts[0]
            for b, c in zip(pts[1:], pts[2:]):
                part.quad([(p[0], s * th(p), p[1]) for p in (a, b, c)], slot, normal=(0, s, 0))
    edge = [root[0], mid[0], tip[0], tip[1], mid[1], root[2]]
    for (a, b), n in zip(zip(edge, edge[1:]), ((0, 0, -1), (0, 0, -1), (1, 0, 0), (1, 0, 1), (1, 0, 1))):
        part.quad([(a[0], -th(a), a[1]), (a[0], th(a), a[1]), (b[0], th(b), b[1]), (b[0], -th(b), b[1])], "Metal", normal=n)
    for s in (-1, 1):                           # a cantoneira da raiz, com os parafusos
        part.beam((0.02, s * 0.10, 0.12), (x(zs[1]) + 0.02, s * 0.10, zs[1]), 0.05, "Metal", height=0.06)
        part.beam((x(zs[1]) + 0.02, s * 0.10, zs[1]), (x(H) + 0.02, s * 0.10, H - 0.35), 0.05, "Metal", height=0.06)
        for k in range(9):
            h = 0.3 + k * 0.40
            part.tube((x(h) + 0.12, s * 0.06, h), (x(h) + 0.12, s * 0.098, h), 0.020, "Dark", 6, caps=True, smooth=False)


def main_engine(name):
    d, length, _ = P.ENGINE if name == "Engine" else P.UPPER_ENGINE
    G.use(G.P.MEDIUM)
    e = SimpleNamespace(exit_d=d, length=length)
    part, _ = G.engine(SimpleNamespace(q=2, engine=e, vac=e, asset=lambda n: P.asset(name)), name == "UpperEngine")
    G.to_metres(part)
    k, up = G.P.MEDIUM.radius / G.RR, name == "UpperEngine"
    G.use(G.P.SMALL)
    D.electronics(part, d / 2, -length, 0.22 * k if up else d / 2, -0.36 * (k if up else length))
    return part


def make(name):
    if name.startswith("Fairing"):
        return fairing(name[-1])
    if name.endswith("Engine"):
        return main_engine(name)
    part = artlib.Part(P.asset(name))
    {"Tail": tail, "Tank1": tank1, "Interstage": interstage, "Stage2": stage2, "Collar": collar, "Fin": fin}[name](part)
    return part


# --- A plataforma --------------------------------------------------------------------------------------------------------------------------------------

def patched(build, **more):
    """Roda o gerador do nível 2 com as medidas do Jaburu, e devolve as de antes."""
    new = {**P.PAD_CHANGES, **more}
    old = {k: getattr(L, k) for k in new}
    for k, v in new.items():
        setattr(L, k, v)
    try:
        return build()
    finally:
        for k, v in old.items():
            setattr(L, k, v)


def build_platform():
    """{asset: peça}: a plataforma e os dois braços, um para o corpo fino e outro para a carenagem."""
    out = {P.PAD: patched(BL.pad_part), **{name: patched(BL.arm_part, ARM_LENGTH=length) for name, (_, _, length) in P.ARMS.items()}}
    for name, part in out.items():
        part.name = name
    return out


# --- Conferências --------------------------------------------------------------------------------------------------------------------------------------

def check_part(name, part):
    vs = [q.co for q in part.bm.verts]
    lo, hi = min(q.z for q in vs), max(q.z for q in vs)
    key = name.split("_")[0]
    if name.endswith("Engine"):
        d, length, _ = P.ENGINE if name == "Engine" else P.UPPER_ENGINE
        wide = max(math.hypot(q.x, q.y) for q in vs)
        ok = abs(lo + length) < 5e-3 and hi < 0.03 and wide < d / 2 + 0.01
    elif key == "Fin":
        wide = max(q.x for q in vs)
        ok = abs(wide - P.FIN[0]) < 2e-3 and abs(hi - P.FIN[1]) < 2e-3
    else:
        z = P.base(key)
        edge = lambda h: P.R_HEAD if key == "Fairing" else P.radius(z + h)  # noqa: E731
        wide = sum(math.hypot(q.x, q.y) > edge(q.z) + P.PROTRUSION + 5e-3 for q in vs)
        ok = abs(lo) < (0.13 if key == "Tail" else 3e-3) and abs(hi - P.PARTS[key]) < 3e-3 and not wide
    if not ok:
        PROBLEMS.append(f"{part.name}: z de {lo:.3f} a {hi:.3f}, raio ou pontos fora: {wide}")


def transforms():
    """Onde cada peça fica no foguete montado, com o plano dos bocais em z = 0: [(peça, matriz, grupo)]."""
    Tr, Rz = Matrix.Translation, lambda a: Matrix.Rotation(math.radians(a), 4, "Z")
    out = []
    for name, z in P.stack_z()[0]:
        at = Tr((0, 0, P.REST + z))
        out += [(n, at, name) for n in (("Fairing_A", "Fairing_B") if name == "Fairing" else (name,))]
        for sock, (p, yaw) in P.sockets(name).items():
            if sock.startswith("Engine_"):
                out.append(("Engine" if name == "Tail" else "UpperEngine", at @ Tr(p), name))
            elif sock.startswith("Fin_"):
                out.append(("Fin", at @ Tr(p) @ Rz(yaw), name))
    return out


def check_fit(part):
    PROBLEMS.extend(encaixe.report(part) + encaixe.loose_ends(part))


def check_engines(parts):
    """Cada motor contra a peça em que se prende: fora do teto, onde ele encosta, nada se cruza."""
    for host in ("Tail", "Stage2"):
        shell_ = PP.triangulated(parts[host].bm)
        shell_.faces.ensure_lookup_table()
        tree = BVHTree.FromBMesh(shell_)
        for sock, (p, _) in P.sockets(host).items():
            if not sock.startswith("Engine_"):
                continue
            eng = PP.triangulated(parts["Engine" if host == "Tail" else "UpperEngine"].bm)
            eng.transform(Matrix.Translation(p))
            eng.faces.ensure_lookup_table()
            bad = [shell_.faces[i].calc_center_median() for i, j in tree.overlap(BVHTree.FromBMesh(eng)) if shell_.faces[i].calc_center_median().z < p[2] - 0.012 and eng.faces[j].calc_center_median().z < p[2] - 0.03]
            if bad:
                PROBLEMS.append(f"{sock} atravessa o {host}, em {len(bad)} faces, ex. {tuple(round(c, 2) for c in bad[0])}")
            eng.free()
        shell_.free()


def check_all(parts, platform):
    """O foguete montado na plataforma, e cada braço recolhendo contra ele e contra a torre."""
    check_engines(parts)
    rocket = GV.merged(transforms(), parts)
    tree = BVHTree.FromBMesh(rocket)
    still = PP.triangulated(platform[P.PAD].bm)
    bad = GV.hits(still, tree, rocket, lambda q: abs(q.z - P.REST) < 0.02 and math.hypot(q.x, q.y) < P.R_TAIL + 0.02)     # a garra toca a borda da cauda
    if bad:
        PROBLEMS.append(f"a plataforma entra no foguete em {bad}")
    still.free()
    for name, (sock, z, _) in P.ARMS.items():
        base = PP.triangulated(platform[name].bm)
        for deg in range(0, -71, -5):
            m = base.copy()
            m.transform(Matrix.Translation((L.TOWER_FACE_X, 0, z)) @ Matrix.Rotation(math.radians(deg), 4, "Z"))
            bad = GV.hits(m, tree, rocket)
            m.free()
            if bad:
                PROBLEMS.append(f"{name} bate no foguete a {deg}°, em {bad[0]}")
                break
        base.free()
        PP.sweep_check(name, platform[P.PAD], platform[name], (L.TOWER_FACE_X, 0.0, z), "Z", range(0, -71, -5), 1.0)
    rocket.free()


# --- Revisão -----------------------------------------------------------------------------------------------------------------------------------------------

def put(objs, items, base=Matrix()):
    flip = Matrix.Diagonal((1, -1, 1, 1)) if K.FBX_MIRROR_Y else Matrix()
    out = []
    for name, m, *_ in items:
        o = bpy.data.objects.new("Vista_" + name, objs[P.asset(name)].data)
        o.matrix_world = flip @ base @ m @ flip
        bpy.context.scene.collection.objects.link(o)
        out.append(o)
    return out


def explode(objs):
    lie = Matrix.Translation((0, 0, 6.5)) @ Matrix.Rotation(math.radians(-90), 4, "X")
    order = {n: k for k, n in enumerate(P.STACK)}
    items = []
    for name, m, group in transforms():
        d = Vector((0, 0, 2.6 * order[group]))
        if name == "Engine":
            d.z = -3.0
        elif name == "UpperEngine":
            d.z = 2.6 * order["Stage2"] - 0.1
        elif name == "Fin":
            d += Vector((m.translation.x, m.translation.y, 0)).normalized() * 1.4
        elif name.startswith("Fairing"):
            d.y += 2.0 if name.endswith("A") else -2.0
        items.append((name, Matrix.Translation(d) @ m))
    return put(objs, items, lie)


def opened(objs):
    """A carenagem se abrindo no espaço, com o 2º estágio e o colar."""
    items = []
    for name, m, group in transforms():
        if group in ("Stage2", "Collar", "Fairing"):
            if name.startswith("Fairing"):
                s = 1 if name.endswith("A") else -1
                h = Vector((0, s * P.R, m.translation.z))
                m = Matrix.Translation((0, s * 1.6, 0.6)) @ Matrix.Translation(h) @ Matrix.Rotation(math.radians(-s * 22), 4, "X") @ Matrix.Translation(-h) @ m
            items.append((name, m))
    return put(objs, items, Matrix.Translation((0, 0, -22.0)))


def review(objs):
    shoot = G.big_scene(objs)
    arms = [G.inst(objs, name, L.TOWER_FACE_X, 0.0, z) for name, (_, z, _) in P.ARMS.items()]
    sets = {"foguete": put(objs, transforms()), "plataforma": put(objs, transforms()) + [objs[P.PAD]] + arms, "explodido": explode(objs), "abrindo": opened(objs)}
    sets["traseira"] = put(objs, [x for x in transforms() if x[2] == "Stage2"], Matrix.Translation((0, 0, 9.6 - P.REST - P.base("Stage2"))))      # o 2º estágio visto por trás
    for g in sets.values():
        for o in g:
            o.hide_render = True
    if "--rascunho" in sys.argv:                # um quarto dos pontos e poucas amostras, para corrigir sem esperar
        bpy.context.scene.render.resolution_percentage, bpy.context.scene.cycles.samples = 100, 16
    only = next((a.split("=")[1].split(",") for a in sys.argv if a.startswith("--shots=")), [])
    shots = [("plataforma", (102.0, -26.0, 18.0), (-4.0, 0.0, 34.0), 28), ("foguete", (92.0, -22.0, 12.0), (0.0, 0.0, 32.0), 34), ("base", (11.0, -6.0, 5.6), (0.0, 0.0, 4.4), 28, 0.1), ("motores", (6.6, -3.4, 0.4), (0.0, 0.0, 2.0), 26, 0.1),
             ("mesa", (15.5, -11.0, 8.0), (0.0, 0.0, 3.8), 28, 0.1), ("aco", (12.0, -6.0, 17.5), (0.0, 0.0, 20.0), 36, 0.0), ("cabeca", (27.0, -14.0, 50.0), (0.0, 0.0, 52.5), 36, 0.0), ("bracos", (17.0, -23.0, 50.0), (-4.0, 0.0, 43.5), 32, 0.1),
             ("saia", (6.4, 1.6, 4.6), (1.5, 0.4, 3.4), 28, 0.1), ("fundo", (4.6, -1.4, 0.2), (0.3, 0.0, 2.2), 26, 0.1), ("mangueiras", (-5.6, 2.4, 4.8), (-1.4, 0.5, 4.2), 32, 0.1), ("respiro", (3.0, 4.4, 25.8), (0.4, 1.4, 25.2), 32, 0.1),
             ("escotilha", (6.0, 1.8, 30.4), (1.4, 0.2, 29.6), 30, 0.1), ("jatos", (4.0, 3.9, 42.0), (0.9, 1.1, 41.3), 32, 0.1), ("placa_s2", (-5.4, 1.4, 34.8), (-1.5, 0.0, 34.2), 32, 0.1), ("placa_carga", (-7.0, 2.0, 52.8), (-2.75, 0.0, 52.0), 32, 0.1),
             ("carenagem", (1.4, 8.8, 50.6), (0.0, 2.75, 49.6), 30, 0.1), ("traseira", (4.0, -2.4, 7.6), (0.0, 0.0, 10.4), 30, 0.1), ("computadores", (1.9, -1.1, 25.6), (0.95, -0.6, 22.0), 28, 0.1),
             ("abrindo", (62.0, -10.0, 30.0), (0.0, 0.0, 30.5), 38), ("explodido", (70.0, 36.0, 30.0), (0.0, 39.0, 5.0), 30)]
    use = {"base": "foguete", "motores": "foguete", "aco": "foguete", "cabeca": "foguete", "mesa": "plataforma", "bracos": "plataforma", "computadores": "abrindo",
           **{k: "foguete" for k in ("saia", "fundo", "mangueiras", "respiro", "escotilha", "jatos", "placa_s2", "placa_carga", "carenagem")}}
    ground = bpy.data.objects["Ground"]
    for name, *view in shots:
        if only and name not in only:
            continue
        key = use.get(name, name)
        ground.location.z = -21.0 if key == "plataforma" else 0.0
        for o in sets[key]:
            o.hide_render = False
        shoot(OUT / f"review_jaburu_{name}.png", *view)
        for o in sets[key]:
            o.hide_render = True


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    artlib.reset_scene()
    OUT.mkdir(parents=True, exist_ok=True)
    G.use(G.P.SMALL)
    G.SEG = SEG                                 # as mesmas divisões em todos os anéis, para as bordas não ficarem denteadas
    objs = {}

    def done(name, part, socks=()):
        obj = part.build(mirror_y=K.FBX_MIRROR_Y)
        for s, (p, yaw) in dict(socks).items():
            artlib.socket(obj, s, p, K.FBX_MIRROR_Y, math.radians(yaw))
        objs[name] = obj
        print(f"{name:32s} tri={artlib.triangle_count(obj):7d}  slots={[m.name for m in obj.data.materials]}")
        if "--no-export" not in args:
            export(obj)
        for c in obj.children:
            c.name = f"{name}:{c.name}"
    parts = {n: make(n) for n in P.PIECES}
    for n, part in parts.items():
        check_part(n, part)
        check_fit(part)
    platform = build_platform()
    for part in platform.values():
        check_fit(part)
    check_all(parts, platform)
    for n, part in parts.items():
        done(P.asset(n), part, P.sockets(n.split("_")[0]))
    for n, part in platform.items():
        done(n, part, {k: (p, 0.0) for k, p in P.pad_sockets().items()} if n == P.PAD else ())
    print(f"Jaburu: {P.REST + P.stack_z()[1]:.2f} m; {P.volume():.0f} m³ no trecho reto da carenagem")
    if PROBLEMS:
        raise SystemExit("Jaburu fora das medidas:\n  " + "\n  ".join(PROBLEMS))
    if "--review" in args:
        review(objs)


if __name__ == "__main__":
    main()
