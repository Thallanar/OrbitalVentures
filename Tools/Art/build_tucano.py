"""Gera as peças do Tucano (SM_Tucano_V1_* e _V2_*), o suporte dos sólidos (SM_Tucano_Link) e a plataforma de nível 2 adaptada para ele
(SM_LaunchPad_Tucano e SM_LaunchPad_Tucano_Arm), e exporta um FBX por peça em Intermediate/Art/.

    blender -b -P Tools/Art/build_tucano.py               # só os FBX
    blender -b -P Tools/Art/build_tucano.py -- --review   # FBX e Intermediate/Art/Imagens/revisao/foguetes/tucano/review_tucano_*.png (--shots=a,b escolhe)

O pátio, a torre, a vala e os para-raios são os do gerador da plataforma de nível 2; só a mesa, os braços e a esfera de hidrogênio são daqui.
A SM_LaunchPad não muda. Medidas em tucano_params.py; regras em docs/Arte/ContratoDeModelagem.md, seção Tucano.
"""

import math
import random
import sys
from pathlib import Path
from types import SimpleNamespace

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artlib  # noqa: E402
import build_carcara as C  # noqa: E402
import build_hangar as B  # noqa: E402
import build_launchpad as BL  # noqa: E402
import build_rocket_parts as G  # noqa: E402
import encaixe  # noqa: E402
import kestrel9_params as K  # noqa: E402
import launchpad_n2 as N2  # noqa: E402
import launchpad_params as L  # noqa: E402
import pad_props as PP  # noqa: E402
import rocket_props as D_  # noqa: E402 — D é a altura do pátio
import tucano_params as P  # noqa: E402
from build_kestrel9 import export, offset_inward  # noqa: E402
from build_teststand import pipe, rail, span  # noqa: E402
from lab_props import solid_lathe  # noqa: E402

OUT = B.OUT
TAU = 2 * math.pi
SEG = 128
D = L.DECK_Z
PROBLEMS = []


# --- Casco ---------------------------------------------------------------------------------------------------------------------------------------

def lay(part, r, z, build):
    """Desenha com as funções da classe pequena (raio 0,6) num corpo de raio `r`, em escala uniforme, a partir da altura `z`."""
    k = r / G.RR
    part.transformed(Matrix.Translation((0, 0, z)) @ Matrix.Diagonal((k, k, k, 1.0)), lambda: build(k))


def ends_edge(r):
    """Altura da cinta de metal de um encaixe, num corpo de raio `r`."""
    return G.EDGE * r / G.RR


def ends(part, r, length, low=0.1, top=0.1):
    lay(part, r, 0.0, lambda k: G.joint(part, 0.0, -1, low))
    lay(part, r, length, lambda k: G.joint(part, 0.0, 1, top))
    return G.EDGE * r / G.RR


def shell(part, r, z0, z1, style, bands=(), slot=None):
    lay(part, r, 0.0, lambda k: G.skin(part, z0 / k, z1 / k, style, [(a / k, b / k, s) for a, b, s in bands], slot))


def foam(part, r, z0, z1, name):
    """A espuma projetada: ondula alguns milímetros e muda de tom em manchas, como sai da pistola."""
    rng = B.seeded("espuma" + name)
    n, m = SEG, max(4, round((z1 - z0) / 0.22))
    waves = [(rng.randint(2, 9), rng.uniform(0.4, 2.6), rng.uniform(0, TAU), rng.uniform(0.0008, 0.0022)) for _ in range(9)]
    rows = []
    for j in range(m + 1):
        z = z0 + (z1 - z0) * j / m
        edge = min(1.0, min(j, m - j) / 2)
        rows.append([(lambda q: (q * math.cos(TAU * i / n), q * math.sin(TAU * i / n), z))(r + 0.012 * edge + edge * (sum(a * math.sin(f * TAU * i / n + w * z + p) for f, w, p, a in waves) + 0.0015 * (rng.random() - 0.5))) for i in range(n)])
    tone = [[0.5 + 0.5 * math.sin(3 * TAU * i / n + 1.3 * rows[j][0][2]) * math.sin(0.9 * rows[j][0][2] + 2) for i in range(n)] for j in range(m + 1)]
    part.grid([r_ + r_[:1] for r_ in rows], "Foam", [[(t, 0.0) for t in q] + [(q[0], 0.0)] for q in tone])


rad = math.radians


def core(z):
    return P.R


def conduit(part, r, z0, z1, start=False, end=False, w=0.34):
    """O conduíte, no lado −X. Emenda com o da peça vizinha, menos onde nasce (`start`) e onde termina (`end`)."""
    D_.raceway(part, lambda z: r, math.pi, z0, z1, w, P.PROTRUSION - 0.020, "Livery2", 1.6, start, end)


def studs(part, *zs, r=None, n=180, slot="Metal", clear=()):
    """Fileiras de rebites em volta do casco, menos sob o conduíte e nos ângulos (graus, meia largura em m) de `clear`."""
    r = r or P.R
    spots = ((180.0, 0.24), *clear)
    for z in zs:
        D_.stud_ring(part, lambda q: r, z, n, 0.010, 0.006, slot, skip=lambda a: any(abs(math.remainder(a - rad(d), TAU)) * r < w for d, w in spots))


def feedline(part, z0, z1, elbow_top=False, elbow_low=False):
    """A tubulação de oxigênio, por fora do tanque de hidrogênio, no lado +X."""
    x, q = P.R + 0.26, 0.17
    pts = [(x, 0, z0), (x, 0, z1)]
    if elbow_low:
        pts = [(P.R - 0.10, 0, z0 - 0.62), (x, 0, z0 - 0.32), (x, 0, z1)]
    if elbow_top:
        pts = pts[:-1] + [(x, 0, z1 - 0.42), (P.R - 0.10, 0, z1 - 0.12)]
    D_.pipe(part, pts, q, "GlossWhite", collars=False, bend=12, sides=24)
    for on, z in ((elbow_low, z0 - 0.58), (elbow_top, z1 - 0.16)):
        if on:                                  # a chapa por onde ela entra no casco
            D_.pad(part, core, 0.0, z, 0.60, 0.56, 0.014, "Metal", 0.14)
            D_.edge_screws(part, core, 0.0, z, 0.60, 0.56, 0.014, 0.12, 0.010, "Dark", 0.045)
    n = max(1, round((z1 - z0) / 2.2))
    for k in range(n):
        z = z0 + (z1 - z0) * (k + 0.5) / n
        if elbow_top and z > z1 - 0.62:
            continue
        solid_lathe(part, [(q, z - 0.06), (q + 0.035, z - 0.06), (q + 0.035, z + 0.06), (q, z + 0.06)], "Metal", 28, (x, 0.0))
        for s in (-1, 1):
            part.beam((P.R - 0.02, s * 0.28, z), (x, s * 0.10, z), 0.05, "Metal")


def hardpoints(part, r, z):
    for s in (-1, 1):
        part.box((0, s * (r + 0.005), z), (0.80, 0.05, 0.62), "Metal")
        for x in (-0.32, 0.32):
            for dz in (-0.22, 0.0, 0.22):
                part.tube((x, s * (r + 0.02), z + dz), (x, s * (r + 0.055), z + dz), 0.03, "Dark", 6, caps=True, smooth=False)


# --- Peças do núcleo ---------------------------------------------------------------------------------------------------------------------------------

def core_tail(v):
    H, r = P.PARTS["CoreTail"]
    part = artlib.Part(v.asset("CoreTail"))
    lay(part, r, H, lambda k: G.joint(part, 0.0, 1, 0.1))
    e = G.EDGE * r / G.RR
    shell(part, r, 0.12, H - e, 2, [(0.12, 0.55, "Metal")], "Livery2" if v.v == 1 else "GlossWhite")
    part.lathe([(r - 0.08, 0.0), (r, 0.04), (r, 0.12)], "Metal", SEG)
    D_.engine_plate(part, [(0.0, 0.0)], r - 0.08, 0.0, P.CORE_ENGINE[2], P.WELL_R, (0.34, 0.46), [(TAU * (k + 0.5) / 8, P.WELL_R + 0.03, r - 0.11) for k in range(8)], SEG)
    hardpoints(part, r, P.SIDE["CoreTail"])
    slot = "Livery2" if v.v == 1 else "GlossWhite"
    for a in (38, 142, 218, 322):
        D_.door(part, core, rad(a), 1.15, 0.60, 0.72, slot, "Dark", 0.05)
    for a, tag in ((140, "Livery"), (220, "Accent")):           # onde os mastros da cauda se ligam: hidrogênio de um lado, oxigênio do outro
        D_.umbilical(part, core, rad(a), P.TSM_PLATE_Z, 0.66, 0.42, [(-0.17, 0.0, 0.11, tag), (0.17, 0.0, 0.11, tag)], face=0.045)
    studs(part, 0.20, 0.47, 1.72, clear=((0.0, 0.34),))
    feedline(part, 1.95, H, elbow_low=True)
    conduit(part, r, 0.6, H, start=True)
    return part


def tank_lh2(v):
    H, r = P.PARTS["TankLH2"]
    part = artlib.Part(v.asset("TankLH2"))
    e = ends(part, r, H)
    foam(part, r, e, H - e, f"LH2{v.v}")
    for k in range(1, 5):                       # as emendas dos gomos, um pouco mais grossas
        z = H * k / 5
        part.lathe([(r + 0.010, z - 0.10), (r + 0.026, z - 0.06), (r + 0.026, z + 0.06), (r + 0.010, z + 0.10)], "Foam", SEG, panel=0.9)
    feedline(part, 0.0, H)
    conduit(part, r, 0.0, H)
    return part


def intertank(v):
    """Entre os dois tanques: a casca de nervuras à vista, que recebe o empurrão dos sólidos."""
    H, r = P.PARTS["Intertank"]
    part = artlib.Part(v.asset("Intertank"))
    e = ends(part, r, H)
    part.lathe([(r - 0.03, e), (r - 0.03, H - e)], "Livery", SEG)
    plates = [(d, 0.36) for d, _ in P.VENTS["Intertank"]] + [(d, 0.42) for d in (135.0, 315.0)] + [(0.0, 0.36)]
    for d, w in plates:                         # chapas lisas no lugar das nervuras, onde ficam os respiros e as portas
        D_.pad(part, core, rad(d), H / 2, 2 * w, H - 2 * e - 0.06, 0.0, "Livery", 0.02, base=-0.031)
    for d, z in P.VENTS["Intertank"]:
        D_.vent(part, core, rad(d), z, "Livery")
    for d in (135.0, 315.0):
        D_.door(part, core, rad(d), H / 2, 0.62, 0.95, "Livery", "Dark", 0.05)
    for k in range(96):
        a = TAU * (k + 0.5) / 96
        if min(abs(math.remainder(a - x, TAU)) for x in (math.pi / 2, -math.pi / 2)) < 0.19 or any(abs(math.remainder(a - rad(d), TAU)) * r < w + 0.03 for d, w in plates):
            continue
        part.box(((r - 0.018) * math.cos(a), (r - 0.018) * math.sin(a), H / 2), (0.036, 0.06, H - 2 * e - 0.02), "Livery", rotation_z=a)
    for s in (-1, 1):
        for k in range(8):                      # chapa lisa em volta do encaixe, seguindo a curva
            a0, a1 = s * math.pi / 2 - 0.19 + 0.38 * k / 8, s * math.pi / 2 - 0.19 + 0.38 * (k + 1) / 8
            part.quad([(r * math.cos(t), r * math.sin(t), z) for t, z in ((a0, e), (a1, e), (a1, H - e), (a0, H - e))], "Accent", normal=(0, s, 0))
    hardpoints(part, r, P.SIDE["Intertank"])
    feedline(part, 0.0, H * 0.82, elbow_top=True)
    conduit(part, r, 0.0, H)
    return part


def tank_lox(v):
    H, r = P.PARTS["TankLOX"]
    part = artlib.Part(v.asset("TankLOX"))
    e = ends(part, r, H)
    foam(part, r, e, H - e, f"LOX{v.v}")
    for z in (H * 0.35, H * 0.70):
        part.lathe([(r + 0.010, z - 0.10), (r + 0.026, z - 0.06), (r + 0.026, z + 0.06), (r + 0.010, z + 0.10)], "Foam", SEG, panel=0.9)
    conduit(part, r, 0.0, H)
    return part


def interstage(v):
    H, r = P.PARTS["Interstage"]
    part = artlib.Part(v.asset("Interstage"))
    e = G.EDGE * r / G.RR
    lay(part, r, 0.0, lambda k: G.joint(part, 0.0, -1, 0.1))
    shell(part, r, e, H - e, 2 if v.v == 1 else 3, [(1.6, 3.8, "Livery")], "GlossWhite" if v.v == 1 else "Dark")
    ri = r - 0.05
    part.lathe([(r, H - e), (r, H)], "Metal", SEG)
    part.lathe([(r, H), (ri, H)], "Metal", SEG)
    part.lathe([(ri, H), (ri, 0.04)], "Dark", SEG)
    part.lathe([(ri * math.cos(t), 0.04 + 0.55 * math.sin(t)) for t in (math.pi / 2 * k / 14 for k in range(15))], "Foam", SEG)
    for z in (1.5, 3.0, 4.6):
        part.lathe([(ri, z + 0.06), (ri - 0.10, z + 0.06), (ri - 0.10, z - 0.06), (ri, z - 0.06)], "Metal", SEG, smooth=False)
    for k in range(48):
        a = TAU * (k + 0.5) / 48
        part.box(((ri - 0.03) * math.cos(a), (ri - 0.03) * math.sin(a), H / 2), (0.06, 0.05, H - 0.2), "Metal", rotation_z=a)
    D_.hatch(part, core, rad(22.0), 2.70, 0.72, 1.15)
    for d in (90.0, 270.0):
        D_.camera(part, core, rad(d), 4.55, "GlossWhite")
    for d in (75.0, 285.0):
        D_.blade(part, core, rad(d), 0.95)
    studs(part, 0.24, H - 0.05, H - 0.24)
    for k in range(4):                          # motores que acomodam o propelente, em calotas
        a = TAU * (k + 0.5) / 4
        c, s = math.cos(a), math.sin(a)
        part.tube(((r - 0.02) * c, (r - 0.02) * s, 4.4), ((r + 0.08) * c, (r + 0.08) * s, 4.4), 0.20, "Metal", 28, caps=True)
        part.tube(((r + 0.075) * c, (r + 0.075) * s, 4.4), ((r + 0.09) * c, (r + 0.09) * s, 4.4), 0.13, "Dark", 24, caps=True)
    conduit(part, r, 0.0, H)
    return part


def upper(v):
    """O 2º estágio: o anel do motor, o tanque de hidrogênio, o anel do meio e o de oxigênio, na cor branca do isolamento pintado."""
    H, r = P.PARTS["Upper"]
    part = artlib.Part(v.asset("Upper"))
    lay(part, r, 0.0, lambda k: G.joint(part, 0.0, -1))
    lay(part, r, H, lambda k: G.joint(part, 0.0, 1, 0.1))
    e = G.EDGE * r / G.RR
    shell(part, r, e, 1.5, 2, (), "Metal")
    shell(part, r, 1.5, H - e, v.style, [(1.5, 1.7, "Accent"), (5.4, 6.0, "Dark"), (6.8, 7.9, "Livery")], "GlossWhite")
    ri = r - 0.055 * r / G.RR
    zg = P.UPPER_ENGINE[2]
    part.lathe([(ri, 1.1), (ri, 0.0)], "Dark", SEG)
    part.lathe([(0.0, 1.15), (ri, 1.10)], "Foil", SEG)
    part.lathe([(0.25, zg + 0.01), (1.20, 1.135)], "Metal", 64)          # chega ao fundo: antes, parava 2 cm antes
    part.lathe([(0.0, zg + 0.005), (0.25, zg + 0.01)], "Metal", 48)
    for k in range(6):                          # garrafas de hélio em volta do motor
        a = TAU * (k + 0.5) / 6
        c = Vector((1.62 * math.cos(a), 1.62 * math.sin(a), 0.62))
        f = Vector((math.cos(a), math.sin(a), 0))
        D_.bottle(part, c, 0.27, slot="GlossBlack" if k % 2 else "GlossSilver")          # presa por um berço, com o cano até o fundo
        part.lathe([(0.20, 1.13), (0.20, 0.62 + 0.17)], "Metal", 30, offset=c[:2])
        D_.pipe(part, [c - f * 0.265 - Vector((0, 0, 0.04)), c - f * 0.36 - Vector((0, 0, 0.04)), Vector((c.x, c.y, 1.12)) - f * 0.36], 0.020)
    for d, z in P.JETS["Upper"]:
        D_.rcs(part, core, rad(d), z)
    for d, z in P.VENTS["Upper"]:
        D_.vent(part, core, rad(d), z, "GlossWhite")
        D_.relief(part, core, rad(d) + math.copysign(0.42 / r, d - 180.0), z)
    for s in (-1, 1):                           # de frente para o braço da torre, uma placa de cada lado do conduíte
        tag = "Livery" if s > 0 else "Accent"
        D_.umbilical(part, core, math.pi + s * 0.37 / r, P.ARM_S2_PLATE_Z, 0.24, 0.84, [(0.0, 0.20, 0.070, tag), (0.0, -0.02, 0.070, tag)], [(-0.045, -0.19, 0.030), (0.045, -0.19, 0.030), (0.0, -0.28, 0.030)], face=0.040)
    for d in (15.0, 75.0, 285.0, 345.0):
        D_.door(part, core, rad(d), 0.80, 0.55, 0.62, "Metal", "Dark", 0.05)
    studs(part, 0.24, 1.36, H - 0.24)
    conduit(part, r, 0.0, H)
    return part


def avionics(v):
    H, r = P.PARTS["Avionics"]
    part = artlib.Part(v.asset("Avionics"))
    lay(part, r, 0.0, lambda k: G.joint(part, 0.0, -1, 0.1))
    lay(part, r, H, lambda k: G.joint(part, 0.0, 1))
    e = G.EDGE * r / G.RR
    shell(part, r, e, H - e, 2, (), "Livery2")
    ri, deck = r - 0.055 * r / G.RR, H - 0.62
    part.lathe([(ri, H), (ri, deck)], "Dark", SEG)
    part.lathe([(ri, deck), (0.0, deck)], "Foil", SEG)
    solid_lathe(part, [(1.15, deck), (0.62, H - 0.06), (0.70, H - 0.06), (0.70, H - 0.01), (0.50, H - 0.01), (0.50, deck + 0.05), (0.0, deck + 0.05)], "Metal", 64)
    for k in range(8):
        a = TAU * (k + 0.5) / 8
        part.box((1.62 * math.cos(a), 1.62 * math.sin(a), deck + 0.17), (0.34, 0.50, 0.34), ("Body", "Accent", "Livery2", "Metal")[k % 4], rotation_z=a)
        b = TAU * k / 8
        D_.cable(part, 1.62, b, math.pi / 8 - math.atan(0.25 / 1.62), deck)
        if k != 4:                              # a 180° passa o conduíte
            D_.door(part, core, b, H / 2, 0.50, 0.50, "Livery2", "Dark", 0.05)
    for d in (22.5, 157.5, 292.5):
        D_.patch(part, core, rad(d), H / 2, 0.26)
    studs(part, 0.07, H - 0.07)
    conduit(part, r, 0.0, H - 0.15, end=True)
    return part


def fairing(v, half):
    """A carenagem preta com o bico laranja, a marca do Tucano: o reto, a ogiva e o bico com a risca clara."""
    H, r = P.PARTS["Fairing"]
    part = artlib.Part(v.asset(f"Fairing_{half}"))
    t0, t1 = (0.0, math.pi) if half == "A" else (math.pi, TAU)
    z0, w = P.FAIRING_CYL, 0.05
    curve = artlib.ogive(r, z0, H - z0, 0.28)
    outer = [(r, 0.0)] + curve
    inner = offset_inward(outer, w)
    inner[0] = (r - w, 0.0)
    for a, b, s in ((0.0, 0.14, "Metal"), (0.14, 0.9, "GlossWhite"), (0.9, 2.1, "Livery"), (2.1, 2.3, "GlossWhite"), (2.3, z0, "GlossBlack")):
        part.lathe([(r, a), (r, b)], s, SEG, t0, t1)
    c1 = next(k for k, (_, z) in enumerate(curve) if z > z0 + (H - z0) * 0.36)
    c2 = c1 + 1
    part.lathe(curve[:c1 + 1], "GlossBlack", SEG, t0, t1)
    part.lathe(curve[c1:c2 + 1], "GlossWhite", SEG, t0, t1)
    part.lathe(curve[c2:], "Foam", SEG, t0, t1, panel=0.2)
    part.lathe(inner[::-1], "Livery2", SEG, t0, t1)
    part.lathe([(r - w, 0.0), (r, 0.0)], "Metal", SEG, t0, t1)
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
    for k in range(9):                          # as cavernas e as mantas de som, por dentro
        z = 0.3 + k * 0.85
        q = r - w
        part.lathe([(q, z + 0.04), (q - 0.06, z + 0.04), (q - 0.06, z - 0.04), (q, z - 0.04)], "Metal", SEG, t0 + 0.02, t1 - 0.02, smooth=False)
        if k < 8:
            D_.quilt(part, lambda h: q, t0 + 0.06, t1 - 0.06, z + 0.06, z + 0.79, 8, 1, B.seeded(f"forro{half}{k}"), 0.024, "Body")
    pts = sorted((z, x) for x, z in outer)

    def ro(z):
        for (za, ra), (zb, rb) in zip(pts, pts[1:]):
            if za <= z <= zb and zb > za:
                return ra + (rb - ra) * (z - za) / (zb - za)
        return pts[0][1] if z < pts[0][0] else pts[-1][1]
    za, one = P.ARM_FAIRING_PLATE_Z, half == "A"
    for edge, way in ((t0, 1), (t0 + math.pi, -1)):         # a cinta da emenda, com os fechos, e a ligação com o braço da torre
        tower = math.cos(edge) < 0
        D_.fairing_seam(part, ro, edge, way, H - 1.3, [z for z in (0.55 + 1.15 * j for j in range(11)) if not (tower and abs(z - za) < 0.75)], 80, "Metal")
        if tower:
            D_.umbilical(part, ro, edge + way * 0.256 / r, za, 0.30, 0.62, [(0.0, 0.10, 0.092, "Livery") if one else (0.0, 0.16, 0.055, "Accent")],
                         [(-0.06, -0.19, 0.034), (0.06, -0.19, 0.034)] if one else [(x, y, 0.034) for x in (-0.06, 0.06) for y in (0.0, -0.10, -0.20)], face=0.036)
    mid = t0 + math.pi / 2
    D_.hatch(part, ro, mid, 3.40, 0.70, 1.10, "GlossBlack", rails=False)
    for s in (-1, 1):
        D_.door(part, ro, mid + s * 0.62, 3.40, 0.44, 0.44, "GlossBlack", "Metal")
    for k in range(5):                          # as saídas de ar, com a lâmina que só abre para fora
        a = t0 + math.pi * (k + 0.5) / 5
        D_.pad(part, ro, a, 0.52, 0.30, 0.16, 0.005, "Metal", 0.07)
        D_.pad(part, ro, a, 0.52, 0.24, 0.10, 0.009, "Dark", 0.05)
        D_.pad(part, ro, a, 0.535, 0.22, 0.05, 0.016, "Metal", 0.02)
    for z in (0.045, 0.105):
        D_.stud_ring(part, ro, z, 72, 0.010, 0.006, "Dark", t0=t0 + 0.04, t1=t1 - 0.04)
    return part


# --- Sólidos ------------------------------------------------------------------------------------------------------------------------------------------

def booster(v):
    """O foguete lateral: a saia que apoia na mesa, os segmentos do motor e o anel de cima, onde prende o suporte."""
    H, r = P.BOOSTER["Booster"]
    part = artlib.Part(v.asset("Booster"))
    zs = 1.9                                    # a saia
    part.lathe([(P.RS, 0.0), (P.RS, 0.14)], "Metal", SEG)
    part.lathe([(P.RS, 0.14), (r, zs)], "GlossWhite", SEG)
    part.lathe([(P.RS - 0.12, 0.0), (P.RS, 0.0)], "Metal", SEG)
    part.lathe([(r - 0.10, zs - 0.2), (P.RS - 0.12, 0.0)], "Dark", SEG)
    wall = P.RS - 0.12 + (r - 0.10 - P.RS + 0.12) * 0.55 / (zs - 0.2)
    part.lathe([(0.0, 0.62), (wall, 0.55)], "Dark", SEG)         # o fundo vai até a parede da saia: antes, parava 7 cm antes
    cone = lambda z: P.RS + (r - P.RS) * (min(max(z, 0.14), zs) - 0.14) / (zs - 0.14)  # noqa: E731
    clamps = [s * d for d in P.HOLD_ANGLES for s in (-1, 1)]         # o mesmo sólido serve dos dois lados
    holes = [(d, 0.17, 0.0, 0.66) for d in clamps] + [(0.0, 0.25, 0.55, 1.45)] + [(s * 90.0, 0.42, 0.55, 1.25) for s in (-1, 1)]
    for k in range(16):                         # as nervuras da saia, interrompidas nas garras, na porta e nas chapas dos suportes
        a = TAU * (k + 0.5) / 16
        spans = [(0.16, zs)]
        for d, w, lo, hi in holes:
            if abs(math.remainder(a - rad(d), TAU)) * P.RS < w + 0.04:
                spans = [q for u, v_ in spans for q in (((u, v_),) if hi <= u or lo >= v_ else ((u, lo), (hi, v_)))]
        for u, v_ in spans:
            if v_ - u > 0.15:
                part.beam(((cone(u) + 0.005) * math.cos(a), (cone(u) + 0.005) * math.sin(a), u), ((cone(v_) + 0.005) * math.cos(a), (cone(v_) + 0.005) * math.sin(a), v_), 0.06, "GlossWhite", height=0.05, up=(math.cos(a), math.sin(a), 0))
    for d in clamps:
        D_.holddown(part, cone, rad(d), 0.16, 0.40, 0.26, 0.050)
    D_.door(part, cone, 0.0, 1.0, 0.40, 0.66, "GlossWhite", "Dark", 0.05)
    lay(part, r, H, lambda k: G.joint(part, 0.0, 1, 0.1))
    e = G.EDGE * r / G.RR
    bands = [(H - 3.2, H - 1.8, "Livery"), (H - 3.35, H - 3.2, "Accent"), (zs, zs + 0.2, "Metal")]
    n = 5 if v.v == 1 else 3
    joints_z = [zs + (H - 4.2 - zs) * k / n for k in range(1, n + 1)]
    if v.v == 1:
        cuts = sorted({zs, H - e} | {c for a, b, _ in bands for c in (a, b)} | set(joints_z))
        rng = B.seeded("solido")
        for a, b in zip(cuts, cuts[1:]):
            m = (a + b) / 2
            part.lathe([(r, a), (r, b)], next((s for x, y, s in bands if x <= m <= y), "GlossWhite"), SEG, panel=rng.random())
    else:
        shell(part, r, zs, H - e, 3, bands)
    for z in joints_z:
        for dz in (-0.16, 0.0):
            part.lathe([(r, z + dz), (r + 0.028, z + dz + 0.01), (r + 0.028, z + dz + 0.12), (r, z + dz + 0.13)], "Metal", SEG, smooth=False)
        for k in range(72):
            a = TAU * k / 72
            c, s = math.cos(a), math.sin(a)
            part.tube(((r + 0.026) * c, (r + 0.026) * s, z - 0.095), ((r + 0.038) * c, (r + 0.038) * s, z - 0.095), 0.020, "Dark", 8, caps=True, smooth=False)
    for z in (P.SIDE["CoreTail"], P.stack_height("Intertank") + P.SIDE["Intertank"]):      # as chapas dos suportes, nos dois lados: o sólido serve dos dois
        for d in (90.0, 270.0):                 # acompanha a inclinação da saia: antes, a parte de baixo afundava nela
            D_.on(part, cone, rad(d), z, lambda: (part.box((-0.03, 0, 0), (0.12, 0.80, 0.62), "Metal"),
                                                  D_.studs(part, [((0.03, y, h), (1, 0, 0)) for y in (-0.36, -0.12, 0.12, 0.36) for h in (-0.27, 0.27)] + [((0.03, y, 0.0), (1, 0, 0)) for y in (-0.36, 0.36)], "Dark", 0.022, 0.016)))
    conduit(part, r, zs + 0.25, H - 0.16, start=True, end=True, w=0.28)
    D_.camera(part, lambda z: r, rad(40.0), H - 0.75, "GlossWhite")         # olha para baixo, ao longo do sólido
    studs(part, zs + 0.10, H - 1.55, H - 0.20, r=r, n=100)
    nz = P.BOOSTER_NOZZLE
    C.nozzle(part, *nz, big=True)
    re = nz[0] / 2                              # o fundo do motor, que leva o bocal, e os suportes dos dois atuadores: antes, o bocal ficava 60 cm no ar
    part.lathe([(re * 0.70, -0.004), (re * 0.74, 0.03), (re * 0.82, 0.34), (re * 0.98, 0.592)], "Metal", 64)
    part.lathe([(re * 0.79, 0.10), (re * 0.86, 0.11), (re * 0.86, 0.17), (re * 0.80, 0.18)], "Metal", 64, smooth=False)
    for a in (math.radians(45), math.radians(135)):
        c, s = math.cos(a), math.sin(a)
        part.tube((re * 0.92 * c, re * 0.92 * s, -0.03), (re * 1.02 * c, re * 1.02 * s, 0.592), 0.038, "Metal", 14, caps=True)
    return part


def booster_nose(v):
    H, r = P.BOOSTER["BoosterNose"]
    part = artlib.Part(v.asset("BoosterNose"))
    z0 = 0.60
    lay(part, r, 0.0, lambda k: G.joint(part, 0.0, -1, 0.1))
    e = G.EDGE * r / G.RR
    part.lathe([(r, e), (r, z0)], "GlossWhite", SEG)
    curve = artlib.ogive(r, z0, H - z0, 0.22)
    cut = next(k for k, (_, z) in enumerate(curve) if z > z0 + (H - z0) * 0.62)
    part.lathe(curve[:cut + 1], "GlossWhite", SEG)
    part.lathe(curve[cut:], "GlossBlack", SEG)
    studs(part, 0.035, 0.12, 0.60, r=r, n=100)
    for s in (-1, 1):                           # os motores de afastamento, quatro de cada lado
        for k in range(4):
            a = s * math.pi / 2 + (k - 1.5) * 0.17
            c, q = math.cos(a), math.sin(a)
            part.tube(((r - 0.03) * c, (r - 0.03) * q, 0.40), ((r + 0.05) * c, (r + 0.05) * q, 0.40), 0.085, "Metal", 24, caps=True)
            part.tube(((r + 0.045) * c, (r + 0.045) * q, 0.40), ((r + 0.056) * c, (r + 0.056) * q, 0.40), 0.058, "Dark", 20, caps=True)
    return part


def link():
    """O suporte entre o núcleo e um sólido. O pivô é o casco do núcleo, e ele se estende em +Y."""
    part = artlib.Part(P.LINK_ASSET)
    g = P.GAP
    for y0, y1 in ((0.02, 0.09), (g - 0.09, g - 0.02)):
        span(part, -0.34, 0.34, y0, y1, -0.26, 0.26, "Metal")
    for x in (-0.18, 0.18):
        for s in (-1, 1):
            part.tube((x, 0.08, s * 0.16), (x, g - 0.08, -s * 0.16), 0.040, "GlossSilver", 16)
        part.tube((x - 0.06, g / 2, 0), (x + 0.06, g / 2, 0), 0.065, "Accent", 20, caps=True)
    part.tube((0, 0.06, 0), (0, g - 0.06, 0), 0.075, "Body", 24)
    return part


def main_engine(v, up):
    """Os motores de hidrogênio, com o desenho de motor da geração da versão."""
    d, length, _ = P.UPPER_ENGINE if up else P.CORE_ENGINE
    G.use(G.P.MEDIUM)
    e = SimpleNamespace(exit_d=d, length=length)
    q = SimpleNamespace(q=v.style, engine=e, vac=e, asset=lambda n: v.asset("UpperEngine" if up else "CoreEngine"))
    part, _ = G.engine(q, up)
    G.to_metres(part)
    k = G.P.MEDIUM.radius / G.RR
    G.use(G.P.SMALL)
    q4 = v.style == 4
    D_.electronics(part, d / 2, -length, 0.22 * k if up else d / 2, -0.36 * (k if up else length), 305.0 if q4 else 200.0, (-1.0, 0.0, 0.19) if q4 else (0.55, -0.80, 0.12))
    return part


def make(v, name):
    return {"CoreTail": core_tail, "TankLH2": tank_lh2, "Intertank": intertank, "TankLOX": tank_lox, "Interstage": interstage, "Upper": upper, "Avionics": avionics, "Booster": booster,
            "BoosterNose": booster_nose, "CoreEngine": lambda v: main_engine(v, False), "UpperEngine": lambda v: main_engine(v, True), "Fairing_A": lambda v: fairing(v, "A"), "Fairing_B": lambda v: fairing(v, "B")}[name](v)


# --- A plataforma --------------------------------------------------------------------------------------------------------------------------------------

def feet():
    """Quem apoia na mesa: [(x, y, ângulos das garras em graus)]."""
    return [(0.0, s * P.OFFSET, tuple(s * d for d in P.HOLD_ANGLES)) for s in (-1, 1)]


def table(part, q=P, stands=None, beam_x=3.3, masts=None):
    """A mesa do Tucano: um furo só para os três jatos, e as garras em volta da saia de cada sólido. Outro foguete com laterais passa as medidas dele
    em `q` (hole, HOLE_BOOSTER, RS e REST), os apoios em `stands`, as vigas e os mastros da cauda."""
    stands = stands or feet()
    h, z1 = L.TABLE_HALF, L.TABLE_TOP_Z
    z0 = z1 - L.TABLE_PLATE
    zg = z0 - L.TABLE_GIRDER_DEPTH
    n = 288
    for z, up in ((z1, 1), (z0, -1)):
        for j in range(n):
            pts = []
            for a, outer in ((TAU * j / n, 0), (TAU * j / n, 1), (TAU * (j + 1) / n, 1), (TAU * (j + 1) / n, 0)):
                r = h / max(abs(math.cos(a)), abs(math.sin(a))) if outer else q.hole(a)
                pts.append((r * math.cos(a), r * math.sin(a), z))
            part.quad(pts, "Metal", normal=(0, 0, up))
    for j in range(n):                          # a parede do furo e o friso escuro em volta
        a, b = TAU * j / n, TAU * (j + 1) / n
        pa, pb = (q.hole(a) * math.cos(a), q.hole(a) * math.sin(a)), (q.hole(b) * math.cos(b), q.hole(b) * math.sin(b))
        part.quad([(*pa, zg), (*pb, zg), (*pb, z1), (*pa, z1)], "Dark", normal=(-(pa[0] + pb[0]), -(pa[1] + pb[1]), 0))
    for s in (-1, 1):
        span(part, -h, h, s * h - 0.01, s * h + 0.01, z0, z1, "Metal")
        span(part, s * h - 0.01, s * h + 0.01, -h, h, z0, z1, "Metal")
        span(part, -h, h, s * (h - 0.5) - 0.5, s * (h - 0.5) + 0.5, zg, z0, "Metal")
        span(part, s * (h - 0.5) - 0.5, s * (h - 0.5) + 0.5, -h + 1, h - 1, zg, z0, "Metal")
        span(part, -h + 1, h - 1, s * 5.35 - 0.28, s * 5.35 + 0.28, zg, z0, "Metal")        # as vigas que levam os sólidos, por cima da vala
        for x in (-beam_x, beam_x):
            span(part, x - 0.3, x + 0.3, s * 5.07, 0.0, zg, z0, "Metal")
        for t in (-1, 1):
            c = L.TABLE_LEG_XY
            span(part, s * c - 0.8, s * c + 0.8, t * c - 0.8, t * c + 0.8, D, zg, "Concrete")
            span(part, s * c - 0.9, s * c + 0.9, t * c - 0.9, t * c + 0.9, zg, zg + 0.1, "Metal")
    for fx, fy, angles in stands:               # as garras: a sapata sob a saia, o poste e o cilindro que solta
        for deg in angles:
            a = math.radians(deg)

            def hold():
                span(part, q.HOLE_BOOSTER + 0.02, q.RS + 0.30, -0.20, 0.20, z1, q.REST, "Dark")
                span(part, q.RS + 0.06, q.RS + 0.42, -0.18, 0.18, q.REST, q.REST + 0.85, "Accent")
                part.tube((q.RS + 0.95, 0, z1 + 0.18), (q.RS + 0.40, 0, q.REST + 0.65), 0.085, "Metal", 16, caps=True)
                part.tube((q.RS + 1.15, 0, z1 + 0.12), (q.RS + 0.85, 0, z1 + 0.32), 0.14, "Livery", 18, caps=True)
            part.transformed(Matrix.Translation((fx, fy, 0)) @ Matrix.Rotation(a, 4, "Z"), hold)
    for k in range(72):                         # os parafusos em volta do furo
        a = TAU * (k + 0.5) / 72
        r = q.hole(a) + 0.45
        x, y = r * math.cos(a), r * math.sin(a)
        if min(math.hypot(x - fx, y - fy) for fx, fy, _ in stands) > q.RS + 0.55:
            part.tube((x, y, z1), (x, y, z1 + 0.05), 0.045, "Dark", 6, caps=True, smooth=False)
    for x, y in ((6.6, -3.0), (6.6, 3.0), (4.2, 6.9), (4.2, -6.9), (-4.2, 6.9), (-4.2, -6.9)):
        PP.nozzle(part, x, y, z1, 1.5, math.degrees(math.atan2(-y, -x)), 0.20)
    e = h - 0.15
    rail(part, (e, -e, z1), (e, -0.9, z1))
    rail(part, (e, 0.9, z1), (e, e, z1))
    for s in (-1, 1):
        rail(part, (-e, s * e, z1), (e, s * e, z1))
    for k in range(7):                          # a escada, no canto que cai fora da vala
        part.box((h + 0.2 + k * 0.28, 6.6, z1 - 0.16 - k * 0.25), (0.30, 1.2, 0.04), "Metal")
    for t in (-1, 1):
        part.beam((h, 6.6 + t * 0.63, z1 - 0.1), (h + 2.05, 6.6 + t * 0.63, D), 0.06, "Body", height=0.26)
        part.beam((h, 6.6 + t * 0.63, z1 + 0.95), (h + 2.05, 6.6 + t * 0.63, D + 1.05), 0.05, "Accent")
    if masts:
        return masts(part)
    for deg in L.TSM_ANGLES_DEG:                # os mastros da cauda: hidrogênio de um lado, oxigênio do outro
        def tsm():
            r, t = L.TSM_RADIUS, L.TSM_SIZE / 2
            span(part, r - t, r + t, -t, t, z1, L.TSM_TOP_Z, "Body")
            span(part, r - t - 0.1, r + t + 0.1, -t - 0.1, t + 0.1, L.TSM_TOP_Z, L.TSM_TOP_Z + 0.2, "Metal")
            span(part, r + t, r + t + 0.025, -0.42, 0.42, z1 + 0.4, z1 + 2.4, "Livery2")
            for s in (-1, 1):
                span(part, r - t, r + t, s * (t + 0.005) - 0.008, s * (t + 0.005) + 0.008, L.TSM_TOP_Z - 0.8, L.TSM_TOP_Z - 0.3, "Livery" if deg < 180 else "Accent")
            for dz in (-0.16, 0.16):
                part.tube((r - t, 0, L.TSM_HOSE_Z + dz), (P.CLEAR + 0.16, 0, L.TSM_HOSE_Z + dz), 0.12, "GlossWhite", 14)
            part.box((P.CLEAR + 0.12, 0, L.TSM_HOSE_Z), (0.14, 0.9, 0.7), "Metal")
        part.transformed(Matrix.Rotation(math.radians(deg), 4, "Z"), tsm)


def build_pad():
    """A plataforma de nível 2 com a mesa do Tucano. O resto vem do gerador dela, com a altura do braço da carenagem trocada só aqui."""
    old = L.ARM_FAIRING_Z
    L.ARM_FAIRING_Z = P.ARM_FAIRING_Z
    try:
        part = artlib.Part(P.PAD_ASSET)
        BL.apron(part, random.Random(17))
        table(part)
        BL.tower(part)
        BL.lightning(part)
        BL.propellants(part)
        for extra in (N2.tower, N2.trench, N2.propellants, N2.yard):
            extra(part)
        x, y, r = P.LH2_SPHERE                  # a esfera de hidrogênio, longe da de oxigênio, e a linha que desce para o duto
        PP.cryo_sphere(part, x, y, r, "GlossWhite", band="Accent")
        pipe(part, [(x - r - 0.2, y, D + 2.2), (x - r - 2.2, y, D + 2.2), (x - r - 2.2, y, D + 0.2)], 0.18, "GlossWhite")
        span(part, x - r - 2.9, x - r - 1.5, y - 0.7, y + 0.7, D, D + 0.35, "Concrete")
        BL.cameras(part)
    finally:
        L.ARM_FAIRING_Z = old
    return part


def build_arm():
    old = L.ARM_LENGTH
    L.ARM_LENGTH = P.ARM_LENGTH
    try:
        part = BL.arm_part()
    finally:
        L.ARM_LENGTH = old
    part.name = P.ARM_ASSET
    return part


def pad_sockets():
    return {"Vehicle": (0.0, 0.0, 0.0), "Arm_S2": (L.TOWER_FACE_X, 0.0, L.ARM_S2_Z), "Arm_Fairing": (L.TOWER_FACE_X, 0.0, P.ARM_FAIRING_Z), "Plume": (0.0, 0.0, L.PLUME_Z),
            "Trench_Exit": (L.TRENCH_END_X, 0.0, D), **L.CAMERAS}


# --- Conferências --------------------------------------------------------------------------------------------------------------------------------------

def check_part(v, name, part):
    vs = [q.co for q in part.bm.verts]
    lo, hi = min(q.z for q in vs), max(q.z for q in vs)
    if name in ("CoreEngine", "UpperEngine"):
        d, length, _ = P.CORE_ENGINE if name == "CoreEngine" else P.UPPER_ENGINE
        if abs(lo + length) > 5e-3 or hi > 0.03 or max(math.hypot(q.x, q.y) for q in vs) > d / 2 + 0.01:
            PROBLEMS.append(f"{part.name}: z de {lo:.3f} a {hi:.3f}, raio {max(math.hypot(q.x, q.y) for q in vs):.3f}")
        return
    H, r = {**P.PARTS, **P.BOOSTER}[name.split("_")[0]]
    floor = -P.BOOSTER_NOZZLE[1] if name == "Booster" else 0.0
    rmax = (P.RS + 0.06 if name == "Booster" else r) + P.PROTRUSION
    out = [q for q in vs if math.hypot(q.x, q.y) > rmax + 1e-3 and not (name in ("CoreTail", "TankLH2", "Intertank") and 0 < q.x < r + P.FEED_REACH and abs(q.y) < 0.4)]
    if abs(lo - floor) > (0.02 if name == "CoreTail" else 3e-3) or abs(hi - H) > 3e-3 or out:
        PROBLEMS.append(f"{part.name}: z de {lo:.3f} a {hi:.3f} (esperado {floor} a {H}), {len(out)} pontos além do raio {rmax:.2f}" + (f", ex. {tuple(round(c, 2) for c in out[0])}" if out else ""))


def check_fit(part):
    PROBLEMS.extend(encaixe.report(part) + encaixe.loose_ends(part))


def transforms(v):
    """Onde cada peça fica no foguete montado, com o plano dos bocais em z = 0: [(peça, matriz)]."""
    T = Matrix.Translation
    out = []
    for name, z in P.stack_z()[0]:
        at = T((0, 0, P.REST + z))
        out += [(n, at) for n in (("Fairing_A", "Fairing_B") if name == "Fairing" else (name,))]
        if name == "CoreTail":
            out.append(("CoreEngine", at @ T((0, 0, P.CORE_ENGINE[2]))))
        if name == "Upper":
            out.append(("UpperEngine", at @ T((0, 0, P.UPPER_ENGINE[2]))))
        if name in P.SIDE:
            out += [("Link", at @ T((0, s * P.R, P.SIDE[name])) @ Matrix.Rotation(0 if s > 0 else math.pi, 4, "Z")) for s in (1, -1)]
    for s in (1, -1):
        out += [("Booster", T((0, s * P.OFFSET, P.REST))), ("BoosterNose", T((0, s * P.OFFSET, P.REST + P.BOOSTER["Booster"][0])))]
    return out


def check_pad(v, parts, pad, arm):
    """O foguete montado na plataforma: nada da mesa, da torre nem dos braços entra nele, e os braços recolhem sem bater."""
    full = artlib.Part("montado")
    for name, m in transforms(v):
        if name != "UpperEngine":
            C.copy(full, parts[name], m)
    for host, name, z in (("CoreTail", "CoreEngine", P.CORE_ENGINE[2]), ("Upper", "UpperEngine", P.UPPER_ENGINE[2])):         # os motores no lugar deles
        shell_, eng = PP.triangulated(parts[host].bm), PP.triangulated(parts[name].bm)
        eng.transform(Matrix.Translation((0, 0, z)))
        for bm in (shell_, eng):
            bm.faces.ensure_lookup_table()
        far = {tuple(round(c, 1) for c in shell_.faces[i].calc_center_median()) for i, j in BVHTree.FromBMesh(shell_).overlap(BVHTree.FromBMesh(eng)) if eng.faces[j].calc_center_median().z < z - 0.06 and shell_.faces[i].calc_center_median().z < z - 0.02}         # no teto, ele se prende
        if far:
            PROBLEMS.append(f"{v.preset}: o {name} atravessa o {host} em {sorted(far)[:4]}")
        shell_.free()
        eng.free()
    rocket = PP.triangulated(full.bm)
    tree = BVHTree.FromBMesh(rocket)

    def hits(bm, skip=lambda q: False):
        bm.faces.ensure_lookup_table()
        out = []
        for i, j in BVHTree.FromBMesh(bm).overlap(tree):
            out += [q for q in (*PP.crossings(bm.faces[i], rocket.faces[j]), *PP.crossings(rocket.faces[j], bm.faces[i])) if not skip(q)]
        return out
    still = PP.triangulated(pad.bm)
    bad = hits(still, lambda q: abs(q.z - P.REST) < 0.02 and min(math.hypot(q.x, q.y - s * P.OFFSET) for s in (1, -1)) < P.RS + 0.02)       # a sapata toca a borda da saia
    if bad:
        PROBLEMS.append(f"{v.preset}: a plataforma entra no foguete em {[tuple(round(c, 2) for c in q) for q in bad[:4]]}")
    still.free()
    base = PP.triangulated(arm.bm)
    for z in (L.ARM_S2_Z, P.ARM_FAIRING_Z):
        for deg in range(0, -71, -5):
            m = base.copy()
            m.transform(Matrix.Translation((L.TOWER_FACE_X, 0, z)) @ Matrix.Rotation(math.radians(deg), 4, "Z"))
            bad = hits(m)
            m.free()
            if bad:
                PROBLEMS.append(f"{v.preset}: o braço em {z} m bate no foguete a {deg}°, em {tuple(round(c, 2) for c in bad[0])}")
                break
    base.free()
    rocket.free()
    full.bm.free()
    print(f"{v.preset}: conferido na plataforma, com os braços recolhendo")


# --- Revisão -----------------------------------------------------------------------------------------------------------------------------------------------

def put_rocket(v, objs, base=Matrix()):
    flip = Matrix.Diagonal((1, -1, 1, 1)) if K.FBX_MIRROR_Y else Matrix()
    out = []
    for name, m in transforms(v):
        o = bpy.data.objects.new("Vista_" + name, objs[P.LINK_ASSET if name == "Link" else v.asset(name)].data)
        o.matrix_world = flip @ base @ m @ flip
        bpy.context.scene.collection.objects.link(o)
        out.append(o)
    return out


def explode(v, objs):
    """O foguete desmontado e deitado: o núcleo numa linha e os sólidos afastados para os lados."""
    out = []
    flip = Matrix.Diagonal((1, -1, 1, 1)) if K.FBX_MIRROR_Y else Matrix()
    lie = Matrix.Translation((0, 0, 7.5)) @ Matrix.Rotation(math.radians(-90), 4, "X")
    order = {n: k for k, n in enumerate(P.STACK)}
    for name, m in transforms(v):
        key = name.split("_")[0]
        p = m.translation.copy()
        if name == "Link":
            continue
        shift = Vector((0, 0, 2.6 * order.get(key, 0)))
        if name == "CoreEngine":
            shift.z = -3.4
        elif name == "UpperEngine":
            shift.z = 2.6 * order["Upper"] - 1.2
        elif key == "Fairing":
            shift.y += 2.2 if name.endswith("A") else -2.2
        elif key.startswith("Booster"):
            s = 1 if p.y > 0 else -1
            shift = Vector((0, s * 2.6, 2.6 * (key == "BoosterNose") + 2.0))
        o = bpy.data.objects.new("Solta_" + name, objs[v.asset(name)].data)
        o.matrix_world = flip @ lie @ Matrix.Translation(shift) @ m @ flip
        bpy.context.scene.collection.objects.link(o)
        out.append(o)
    return out


def review(objs):
    shoot = G.big_scene(objs)
    v1, v2 = P.VERSIONS
    pad = [objs[P.PAD_ASSET]]
    arms = []
    for z in (L.ARM_S2_Z, P.ARM_FAIRING_Z):
        arms.append(G.inst(objs, P.ARM_ASSET, L.TOWER_FACE_X, 0.0, z))
    sets = {"versoes": put_rocket(v1, objs, Matrix.Translation((0, 11.0, 0))) + put_rocket(v2, objs, Matrix.Translation((0, -11.0, 0))), "plataforma": put_rocket(v1, objs) + pad + arms,
            "V1_explodido": explode(v1, objs), "motores": [G.inst(objs, v.asset(n), 0, y + k * 6.0 - 3.0, 3.9) for k, v in enumerate(P.VERSIONS) for n, y in (("CoreEngine", -1.4), ("UpperEngine", 1.4))]}
    sets.update({"solo": put_rocket(v1, objs), "solo2": put_rocket(v2, objs), "traseira": [G.inst(objs, v1.asset("Upper"), 0, 0, 8.2), G.inst(objs, v1.asset("UpperEngine"), 0, 0, 8.5)],
                 "computadores": [G.inst(objs, v1.asset("Avionics"), 0, 0, 2.0)]})
    for g in sets.values():
        for o in g:
            o.hide_render = True
    if "--rascunho" in sys.argv:                # um quarto dos pontos e poucas amostras, para corrigir sem esperar
        bpy.context.scene.render.resolution_percentage, bpy.context.scene.cycles.samples = 100, 16
    only = next((a.split("=")[1].split(",") for a in sys.argv if a.startswith("--shots=")), [])
    shots = [("versoes", (118.0, -26.0, 16.0), (0.0, 0.0, 32.5), 32), ("base", (21.0, -22.0, 7.5), (0.0, -11.5, 6.5), 26, 0.1), ("plataforma", (104.0, -20.0, 20.0), (-4.0, 0.0, 36.0), 27), ("mesa", (19.0, -16.0, 9.5), (0.0, 0.0, 3.8), 26, 0.1),
             ("bracos", (16.0, -22.0, 58.0), (-4.5, 0.0, 50.0), 30, 0.1), ("bico", (20.0, 18.0, 52.0), (0.0, 0.0, 56.5), 34, 0.0), ("suporte", (9.5, 11.5, 28.5), (0.0, 2.4, 25.6), 34, 0.2), ("motores", (14.0, -2.0, 1.6), (0.0, 0.0, 2.2), 34, 0.1),
             ("saia", (8.4, 3.6, 5.0), (1.8, 1.0, 3.6), 28, 0.1), ("fundo", (5.6, -1.6, 0.0), (0.3, 0.0, 2.2), 26, 0.1), ("mangueiras", (-6.4, 4.4, 5.0), (-1.7, 1.4, 4.2), 32, 0.1),
             ("anel", (5.6, 3.6, 26.8), (1.5, 1.3, 25.8), 32, 0.1), ("escotilha", (7.4, 1.6, 38.6), (2.2, 0.7, 37.4), 30, 0.1), ("jatos", (4.6, 5.6, 47.4), (1.0, 1.9, 46.6), 32, 0.1), ("placa_s2", (-6.4, 1.6, 47.0), (-2.3, 0.0, 46.1), 32, 0.1),
             ("placa_carga", (-6.6, 2.0, 56.2), (-2.3, 0.0, 55.6), 32, 0.1), ("carenagem", (1.4, 7.6, 54.4), (0.0, 2.3, 53.2), 30, 0.1), ("solido", (6.0, 9.6, 5.2), (0.9, 4.2, 3.6), 30, 0.1), ("solido_v2", (6.0, 9.6, 26.0), (0.6, 4.2, 25.2), 30, 0.1),
             ("traseira", (5.4, -3.2, 5.6), (0.0, 0.0, 9.2), 30, 0.1), ("computadores", (2.6, -1.6, 6.4), (1.2, -0.8, 2.6), 30, 0.1),
             ("V1_explodido", (72.0, 34.0, 34.0), (0.0, 41.0, 5.0), 27)]
    use = {"base": "versoes", "mesa": "plataforma", "bracos": "plataforma", "bico": "plataforma", "suporte": "plataforma", "solido_v2": "solo2",
           **{k: "solo" for k in ("saia", "fundo", "mangueiras", "anel", "escotilha", "jatos", "placa_s2", "placa_carga", "carenagem", "solido")}}
    ground = bpy.data.objects["Ground"]
    for name, *view in shots:
        if only and name not in only:
            continue
        group = sets[use.get(name, name)]
        ground.location.z = -21.0 if group is sets["plataforma"] else 0.0       # o talude da plataforma desce 20 m
        for o in group:
            o.hide_render = False
        shoot(OUT / f"review_tucano_{name}.png", *view)
        for o in group:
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
        print(f"{name:26s} tri={artlib.triangle_count(obj):7d}  slots={[m.name for m in obj.data.materials]}")
        if "--no-export" not in args:
            export(obj)
        for c in obj.children:
            c.name = f"{name}:{c.name}"
    pad, arm, joint = build_pad(), build_arm(), link()
    for v in P.VERSIONS:
        parts = {n: make(v, n) for n in v.parts}
        for n in v.parts:
            check_part(v, n, parts[n])
            check_fit(parts[n])
        check_pad(v, {**parts, "Link": joint}, pad, arm)
        for n in v.parts:
            done(v.asset(n), parts[n], P.sockets(n.split("_")[0]))
        print(f"{v.preset}: {P.REST + P.stack_z()[1]:.2f} m")
    done(P.LINK_ASSET, joint)
    done(P.PAD_ASSET, pad, {k: (p, 0.0) for k, p in pad_sockets().items()})
    done(P.ARM_ASSET, arm)
    if PROBLEMS:
        raise SystemExit("Tucano fora das medidas:\n  " + "\n  ".join(PROBLEMS))
    if "--review" in args:
        review(objs)


if __name__ == "__main__":
    main()
