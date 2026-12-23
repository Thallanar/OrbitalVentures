"""Gera as peças do Gavião (SM_Gaviao_*) e a plataforma de nível 2 adaptada para ele (SM_LaunchPad_Gaviao e SM_LaunchPad_Gaviao_Arm), e exporta um
FBX por peça em Intermediate/Art/.

    blender -b -P Tools/Art/build_gaviao.py               # só os FBX
    blender -b -P Tools/Art/build_gaviao.py -- --review   # FBX e Intermediate/Art/Imagens/revisao/foguetes/gaviao/review_gaviao_*.png (--shots=a,b escolhe)

O pátio, a torre, a vala e os para-raios são os do gerador da plataforma de nível 2, e a mesa é a do Tucano com outros apoios. A SM_LaunchPad não
muda. Medidas em gaviao_params.py; regras em docs/Arte/ContratoDeModelagem.md, seção Gavião.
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
import build_tucano as T  # noqa: E402
import encaixe  # noqa: E402
import gaviao_params as P  # noqa: E402
import kestrel9_params as K  # noqa: E402
import launchpad_n2 as N2  # noqa: E402
import launchpad_params as L  # noqa: E402
import pad_props as PP  # noqa: E402
import rocket_props as D  # noqa: E402
from build_kestrel9 import export, offset_inward  # noqa: E402
from build_teststand import span  # noqa: E402
from lab_props import solid_lathe  # noqa: E402

OUT = B.OUT
TAU = 2 * math.pi
SEG = 128
PROBLEMS = []


# --- Casco ---------------------------------------------------------------------------------------------------------------------------------------

def feathers(part, r, z0, rows, pitch, n, slot="Dark", lift=0.004):
    """O peito barrado do gavião: fileiras de penas em V, pintadas no casco. Faixas estreitas, para acompanhar a curva."""
    m = 10
    for j in range(rows):
        z = z0 + j * pitch
        w, h = 0.46 * TAU / n, pitch * (0.62 - 0.03 * j)
        t = pitch * (0.40 - 0.035 * j)
        for k in range(n):
            a = TAU * (k + (0.5 if j % 2 else 0.0)) / n
            if abs(math.remainder(a - math.pi, TAU)) < w + 0.25 / r:        # o conduíte
                continue
            for i in range(m):
                u0, u1 = -1 + 2 * i / m, -1 + 2 * (i + 1) / m
                low = lambda u: z + h * abs(u) ** 1.6  # noqa: E731
                high = lambda u: low(u) + t * (1 - abs(u) ** 2.5) + 0.004  # noqa: E731
                q = r + lift
                part.quad([(q * math.cos(a + u * w), q * math.sin(a + u * w), y) for u, y in ((u0, low(u0)), (u1, low(u1)), (u1, high(u1)), (u0, high(u0)))], slot, normal=(math.cos(a), math.sin(a), 0))


rad = math.radians


def tube_of(r):
    """O raio constante de um trecho reto, como função da altura."""
    return lambda z: r


def studs(part, *zs, r, clear=()):
    """Fileiras de rebites em volta do casco, menos sob o conduíte e nos ângulos (graus, meia largura em m) de `clear`."""
    for z in zs:
        D.stud_ring(part, tube_of(r), z, round(84 * r), 0.009, 0.005, "Metal", skip=lambda a: any(abs(math.remainder(a - rad(d), TAU)) * r < w for d, w in ((180.0, 0.23), *clear)))


def tank_kit(part, name, r, slot="GlossWhite"):
    """Os respiros do oxigênio, cada um com a válvula de alívio ao lado."""
    for d, z in P.VENTS[name]:
        D.vent(part, tube_of(r), rad(d), z, slot)
        D.relief(part, tube_of(r), rad(d) + math.copysign(0.42 / r, 180.0 - d), z)


def hatches(part, r, z, n, w=0.18, h=0.16, turn=0.5):
    for k in range(n):
        a = TAU * (k + turn) / n
        if abs(math.remainder(a - math.pi, TAU)) > 0.30:
            D.door(part, lambda q: r, a, z, w * r / G.RR, h * r / G.RR, "Metal", "Dark", 0.05)      # antes, a chapa ficava 3 cm no ar


# --- O núcleo ----------------------------------------------------------------------------------------------------------------------------------------

def core_tail(part):
    H, r = P.PARTS["CoreTail"], P.R0
    T.lay(part, r, H, lambda k: G.joint(part, 0.0, 1, 0.1))
    e = T.ends_edge(r)
    T.shell(part, r, 0.10, H - e, 2, [(0.10, 0.42, "Metal"), (1.75, 1.95, "Accent")], "Livery2")
    part.lathe([(r - 0.05, 0.0), (r, 0.03), (r, 0.10)], "Metal", SEG)
    D.engine_plate(part, [(0.0, 0.0)], r - 0.05, 0.0, P.CORE_ENGINE[2], P.WELL_CORE, (0.30, 0.40, 0.020), [(TAU * (k + 0.5) / 8, P.WELL_CORE + 0.03, r - 0.08) for k in range(8)], SEG)
    for d in P.TSM_YAWS:                        # de frente para os mastros da cauda, nos vãos dos laterais
        D.umbilical(part, tube_of(r), rad(d), P.TSM_PLATE_Z, 0.40, 0.42, [(0.0, 0.09, 0.075, "Livery"), (0.0, -0.11, 0.055, "Accent")], face=0.045)
    studs(part, 0.16, 0.36, r=r)
    for a in P.BOOSTER_YAWS:                    # o berço de cada lateral: a cinta, os dois braços e os empurradores que o soltam
        def cradle():
            z = 1.15
            end = r + P.gap(z + 0.25) - 0.015       # o lateral chega mais perto em cima
            part.box((r + 0.02, 0, z), (0.07, 0.86, 0.52), "Metal")
            for s in (-1, 1):
                part.tube((r + 0.02, s * 0.30, z - 0.16), (end, s * 0.20, z - 0.10), 0.050, "GlossSilver", 18, caps=True)
                part.tube((r + 0.02, s * 0.30, z + 0.18), (end, s * 0.16, z + 0.12), 0.036, "GlossSilver", 18, caps=True)
                for dz in (-0.18, 0.18):
                    part.tube((r + 0.05, s * 0.38, z + dz), (r + 0.075, s * 0.38, z + dz), 0.028, "Dark", 6, caps=True, smooth=False)
            part.tube((r + 0.02, 0, z), (end, 0, z), 0.070, "Accent", 24, caps=True)
        part.transformed(Matrix.Rotation(math.radians(a), 4, "Z"), cradle)
    hatches(part, r, 0.95, 4, 0.16, 0.16, 0.0)
    T.conduit(part, r, 0.5, H, start=True)


def core_tank(part):
    H, r = P.PARTS["CoreTank"], P.R0
    e = T.ends(part, r, H)
    T.shell(part, r, e, H - e, 2, [(7.10, 7.28, "Accent"), (7.28, 8.10, "Dark"), (8.10, 8.28, "Accent")], "GlossWhite")
    for a in P.BOOSTER_YAWS:                    # o encaixe da ponta de cada lateral: a chapa, a mísula e a concha
        def cup():
            z = P.BOOSTER_TIP - P.base("CoreTank")
            part.box((r + 0.004, 0, z), (0.04, 0.40, 0.80), "Metal")
            x = P.OFFSET - P.LEAN * P.BOOSTER_TIP           # o eixo do lateral ali
            for dz in (-0.07, 0.12):
                span(part, r + 0.01, x - P.RT - 0.030, -0.13, 0.13, z + dz - 0.03, z + dz + 0.03, "Metal")
            part.lathe([(P.RT + 0.018, z - 0.10), (P.RT + 0.045, z - 0.10), (P.RT + 0.045, z + 0.16), (P.RT + 0.018, z + 0.16), (P.RT + 0.018, z - 0.10)], "Accent", 32, math.radians(105), math.radians(255), offset=(x, 0.0), smooth=False)
            for s in (-1, 1):
                for dz in (-0.32, 0.36):
                    part.tube((r + 0.02, s * 0.15, z + dz), (r + 0.042, s * 0.15, z + dz), 0.022, "Dark", 6, caps=True, smooth=False)
        part.transformed(Matrix.Rotation(math.radians(a), 4, "Z"), cup)
    for s in (-1, 1):                           # as linhas de oxigênio, por fora do tanque de querosene, nos vãos dos laterais
        part.tube((0, s * (r + 0.040), 0.35), (0, s * (r + 0.040), 8.6), 0.045, "GlossSilver", 18, caps=True)
        for k in range(6):
            part.box((0, s * (r + 0.037), 0.9 + k * 1.45), (0.17, 0.10, 0.07), "Metal")
        for z in (0.38, 8.57):                  # onde o cano entra no casco: antes, acabava no ar
            D.shoe(part, tube_of(r), s * math.pi / 2, z, 0.22, 0.24, 0.089)
    studs(part, 0.14, H - 0.14, r=r)
    T.conduit(part, r, 0.0, H)


def core_flare(part):
    """Onde o núcleo se alarga, logo acima da ponta dos laterais."""
    H = P.PARTS["CoreFlare"]
    T.lay(part, P.R0, 0.0, lambda k: G.joint(part, 0.0, -1, 0.1))
    T.lay(part, P.R1, H, lambda k: G.joint(part, 0.0, 1, 0.1))
    e0, e1 = T.ends_edge(P.R0), T.ends_edge(P.R1)
    z = P.base("CoreFlare")
    at = lambda h: P.core_radius(z + h)  # noqa: E731
    part.lathe([(P.R0, e0), (at(e0 + 0.06), e0 + 0.06)], "Metal", SEG)
    cuts = [e0 + 0.06, 0.55, 0.75, 1.65, 2.55, 2.75, H - e1 - 0.06]
    for a, b, slot in zip(cuts, cuts[1:], ("GlossWhite", "Accent", "Livery", "Livery", "Accent", "GlossWhite")):
        part.lathe([(at(a), a), (at(b), b)], slot, SEG)
    part.lathe([(at(H - e1 - 0.06), H - e1 - 0.06), (P.R1, H - e1)], "Metal", SEG)
    for a in (1.65,):
        part.lathe([(at(a - 0.03), a - 0.03), (at(a) + 0.008, a - 0.012), (at(a) + 0.008, a + 0.012), (at(a + 0.03), a + 0.03)], "Metal", SEG)
    D.raceway(part, at, math.pi, 0.016, H - 0.016, 0.34, P.PROTRUSION - 0.020, "Livery2", 1.2, False, False)
    for d in (90.0, 270.0):                     # olham para baixo, para a separação dos laterais
        D.camera(part, at, rad(d), 3.05, "GlossWhite")


def core_top(part):
    H, r = P.PARTS["CoreTop"], P.R1
    e = T.ends(part, r, H)
    T.shell(part, r, e, H - e, 2, [(H - 0.75, H - 0.60, "Accent"), (H - 0.60, H - e, "Dark")], "GlossWhite")
    hatches(part, r, H - 0.36, 6, 0.13, 0.10, 0.0)
    tank_kit(part, "CoreTop", r)
    for d in (55.0, 305.0):
        D.manhole(part, tube_of(r), rad(d), 0.85, 0.26, "GlossWhite")
    studs(part, 0.16, r=r)
    T.conduit(part, r, 0.0, H)


def truss(part):
    """O interestágio de treliça: aberto, para o motor de cima acender antes de o núcleo se soltar e o jato sair pelos lados."""
    H, r = P.PARTS["Truss"], P.R1
    for z0, z1 in ((0.0, 0.20), (H - 0.20, H)):
        part.lathe([(r, z0), (r, z1)], "Metal", SEG)
        part.lathe([(r - 0.12, z1), (r - 0.12, z0)], "Metal", SEG)
        part.lathe([(r, z1), (r - 0.12, z1)], "Metal", SEG)
        part.lathe([(r - 0.12, z0), (r, z0)], "Metal", SEG)
    n = 12
    c = r - 0.06
    pt = lambda k, z: Vector((c * math.cos(TAU * k / n), c * math.sin(TAU * k / n), z))  # noqa: E731
    for k in range(n):                          # as barras em W e os nós
        part.tube(pt(k, 0.19), pt(k + 0.5, H - 0.19), 0.050, "GlossSilver", 20)
        part.tube(pt(k + 0.5, H - 0.19), pt(k + 1, 0.19), 0.050, "GlossSilver", 20)
        for q, z in ((k, 0.24), (k + 0.5, H - 0.24)):
            a = TAU * q / n
            part.box((c * math.cos(a), c * math.sin(a), z), (0.11, 0.26, 0.14), "Accent", rotation_z=a)
            o, w = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
            D.studs(part, [(o * (c + 0.055) + w * y + Vector((0, 0, z + h)), o) for y in (-0.09, 0.09) for h in (-0.04, 0.04)], "Dark", 0.013, 0.008)
    for z in (0.10, H - 0.10):
        D.stud_ring(part, tube_of(r), z, 72, 0.012, 0.007, "Dark")
    prof = [(0.0, 0.62), (0.45, 0.58), (0.95, 0.42), (r - 0.13, 0.12)]      # o escudo que protege o núcleo do jato
    part.lathe(prof[::-1], "Foil", 96)
    part.lathe([(r - 0.13, 0.11), (0.0, 0.11)][::-1], "Dark", 64)
    part.tube((-(r - 0.02), 0, 0.0), (-(r - 0.02), 0, H), 0.055, "Livery2", 18, caps=True)      # os cabos que sobem


def upper(part):
    H, r = P.PARTS["Upper"], P.R1
    T.lay(part, r, 0.0, lambda k: G.joint(part, 0.0, -1))
    T.lay(part, r, H, lambda k: G.joint(part, 0.0, 1, 0.1))
    e = T.ends_edge(r)
    T.shell(part, r, e, H - e, 2, [(0.60, 0.75, "Accent"), (0.75, 1.50, "Livery"), (H - 0.45, H - e, "Accent")], "GlossWhite")
    feathers(part, r, 3.30, 7, 0.70, 14)
    ri = r - 0.055 * r / G.RR
    zg = P.UPPER_ENGINE[2]
    part.lathe([(ri, 0.95), (ri, 0.0)], "Dark", SEG)
    part.lathe([(0.0, 1.00), (ri, 0.95)], "Foil", SEG)
    part.lathe([(0.20, zg + 0.01), (0.95, 0.975)], "Metal", 64)
    part.lathe([(0.0, zg + 0.005), (0.20, zg + 0.01)], "Metal", 48)
    for k in range(6):                          # as garrafas de hélio
        a = TAU * (k + 0.5) / 6
        c_, f = Vector((1.18 * math.cos(a), 1.18 * math.sin(a), 0.55)), Vector((math.cos(a), math.sin(a), 0))
        D.bottle(part, c_, 0.20, slot="GlossSilver" if k % 2 else "Accent")              # presa por um berço, com o cano até o fundo
        part.lathe([(0.15, 0.98), (0.15, 0.55 + 0.12)], "Metal", 28, offset=c_[:2])
        D.pipe(part, [c_ - f * 0.195 - Vector((0, 0, 0.03)), c_ - f * 0.27 - Vector((0, 0, 0.03)), Vector((c_.x, c_.y, 0.97)) - f * 0.27], 0.015)
    tank_kit(part, "Upper", r)
    for d, h in P.JETS["Upper"]:
        D.rcs(part, tube_of(r), rad(d), h)
    for d in (0.0, 25.0, 335.0):                # longe dos jatos, que ficam a 45°
        D.door(part, tube_of(r), rad(d), 2.30, 0.46, 0.56, "GlossWhite", "Metal", 0.05)
    studs(part, 0.16, 1.62, r=r, clear=((180.0, 0.80),))
    z = P.ARM_S2_Z - P.REST - P.base("Upper")   # a caixa de ligações, que chega ao raio da carenagem, de frente para o braço
    w, d = 0.62, P.UMBILICAL_R + P.PROTRUSION
    for s in (-1, 1):
        part.quad([(-r + 0.05, s * w, z - 1.7), (-d, s * w * 0.8, z - 0.75), (-d, s * w * 0.8, z + 0.75), (-r + 0.05, s * w, z + 1.7)], "Livery2", normal=(0, s, 0))
    part.quad([(-d, -w * 0.8, z - 0.75), (-d, w * 0.8, z - 0.75), (-d, w * 0.8, z + 0.75), (-d, -w * 0.8, z + 0.75)], "Metal", normal=(-1, 0, 0))
    for s in (-1, 1):
        part.quad([(-r + 0.05, -w, z + s * 1.7), (-r + 0.05, w, z + s * 1.7), (-d, w * 0.8, z + s * 0.75), (-d, -w * 0.8, z + s * 0.75)], "Livery2", normal=(-1, 0, s))
    def face():                                 # os engates da caixa, para o braço da torre
        for y, tag in ((-0.22, "Livery"), (0.22, "Accent")):
            D.coupling(part, y, 0.30, 0.0, 0.110, tag, 0.026)
            D.coupling(part, y, -0.08, 0.0, 0.080, tag, 0.026)
        for y in (-0.30, -0.10, 0.10, 0.30):
            D.plug(part, y, -0.42, 0.0, 0.042)
        D.studs(part, [((0.0, y, h), (1, 0, 0)) for y in (-0.45, 0.45) for h in (-0.65, -0.39, -0.13, 0.13, 0.39, 0.65)] + [((0.0, y, h), (1, 0, 0)) for y in (-0.27, -0.09, 0.09, 0.27) for h in (-0.69, 0.69)], "Dark", 0.009, 0.005)
    part.transformed(Matrix.Translation((-d, 0, z)) @ Matrix.Rotation(math.pi, 4, "Z"), face)
    T.conduit(part, r, 0.0, z - 1.5)
    T.conduit(part, r, z + 1.5, H)


def avionics(part):
    H, r = P.PARTS["Avionics"], P.R1
    T.lay(part, r, 0.0, lambda k: G.joint(part, 0.0, -1, 0.1))
    T.lay(part, r, H, lambda k: G.joint(part, 0.0, 1))
    e = T.ends_edge(r)
    T.shell(part, r, e, H - e, 2, (), "Dark")
    ri, deck = r - 0.055 * r / G.RR, H - 0.50
    part.lathe([(ri, H), (ri, deck)], "Dark", SEG)
    part.lathe([(ri, deck), (0.0, deck)], "Foil", SEG)
    solid_lathe(part, [(0.80, deck), (0.48, H - 0.06), (0.56, H - 0.06), (0.56, H - 0.01), (0.40, H - 0.01), (0.40, deck + 0.05), (0.0, deck + 0.05)], "Metal", 64)
    for k in range(6):
        a = TAU * (k + 0.5) / 6
        part.box((1.13 * math.cos(a), 1.13 * math.sin(a), deck + 0.14), (0.26, 0.38, 0.28), ("Body", "Accent", "Livery2")[k % 3], rotation_z=a)
        D.cable(part, 1.13, TAU * k / 6, math.pi / 6 - math.atan(0.19 / 1.13), deck)
    hatches(part, r, H / 2, 8, 0.14, 0.13)
    for d in (0.0, 90.0, 270.0):
        D.patch(part, tube_of(r), rad(d), H / 2, 0.26)
    T.conduit(part, r, 0.0, H - 0.12, end=True)


def fairing(half):
    """A carenagem, mais larga que o corpo: o cone que abre, o trecho reto, o capuz e o bico."""
    H, r0, r = P.PARTS["Fairing"], P.R1, P.R2
    part = artlib.Part(P.asset(f"Fairing_{half}"))
    t0, t1 = (0.0, math.pi) if half == "A" else (math.pi, TAU)
    za, z0, w = P.FAIRING_FLARE, P.FAIRING_CYL, 0.05
    curve = artlib.ogive(r, z0, H - z0, 0.24)
    outer = [(r0, 0.0), (r0, 0.12), (r, za)] + curve
    inner = offset_inward(outer, w)
    inner[0] = (r0 - w, 0.0)
    for a, b, s in (((r0, 0.0), (r0, 0.12), "Metal"), ((r0, 0.12), (r, za), "Dark"), ((r, za), (r, 1.7), "GlossWhite"), ((r, 1.7), (r, 1.85), "Accent"), ((r, 1.85), (r, 2.9), "Livery"), ((r, 2.9), (r, 3.05), "Accent"), ((r, 3.05), (r, z0), "GlossWhite")):
        part.lathe([a, b], s, SEG, t0, t1)
    at = lambda f: next(k for k, (_, z) in enumerate(curve) if z > z0 + (H - z0) * f)  # noqa: E731
    c1, c2, c3 = at(0.30), at(0.36), at(0.80)
    for a, b, s in ((0, c1, "GlossWhite"), (c1, c2, "Accent"), (c2, c3, "Livery"), (c3, len(curve) - 1, "GlossBlack")):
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
    for k in range(7):                          # as cavernas e as mantas de som, por dentro
        z = za + 0.25 + k * 0.85
        part.lathe([(q, z + 0.04), (q - 0.05, z + 0.04), (q - 0.05, z - 0.04), (q, z - 0.04)], "Metal", SEG, t0 + 0.02, t1 - 0.02, smooth=False)
        if k < 6:
            D.quilt(part, lambda h: q, t0 + 0.06, t1 - 0.06, z + 0.06, z + 0.79, 7, 1, B.seeded(f"forro{half}{k}"), 0.022, "Body")
    pts = sorted((z, x) for x, z in outer)

    def ro(z):
        for (za_, ra), (zb, rb) in zip(pts, pts[1:]):
            if za_ <= z <= zb and zb > za_:
                return ra + (rb - ra) * (z - za_) / (zb - za_)
        return pts[0][1] if z < pts[0][0] else pts[-1][1]
    arm, one = P.ARM_FAIRING_PLATE_Z, half == "A"
    for edge, way in ((t0, 1), (t0 + math.pi, -1)):         # a cinta da emenda, com os fechos, e a ligação com o braço da torre
        tower = math.cos(edge) < 0
        D.fairing_seam(part, ro, edge, way, H - 1.2, [z for z in (1.35 + 1.05 * j for j in range(9)) if not (tower and abs(z - arm) < 0.60)], 80, "Metal")
        if tower:
            D.umbilical(part, ro, edge + way * 0.256 / r, arm, 0.30, 0.62, [(0.0, 0.10, 0.092, "Livery") if one else (0.0, 0.16, 0.055, "Accent")],
                        [(-0.06, -0.19, 0.034), (0.06, -0.19, 0.034)] if one else [(x, y, 0.034) for x in (-0.06, 0.06) for y in (0.0, -0.10, -0.20)], face=0.036)
    mid = t0 + math.pi / 2
    D.hatch(part, ro, mid, 4.30, 0.70, 1.10, rails=False)
    for s in (-1, 1):
        D.door(part, ro, mid + s * 0.62, 4.30, 0.44, 0.44, "GlossWhite")
    for k in range(5):                          # as saídas de ar, com a lâmina que só abre para fora
        a = t0 + math.pi * (k + 0.5) / 5
        D.pad(part, ro, a, 1.36, 0.30, 0.16, 0.005, "Metal", 0.07)
        D.pad(part, ro, a, 1.36, 0.24, 0.10, 0.009, "Dark", 0.05)
        D.pad(part, ro, a, 1.375, 0.22, 0.05, 0.016, "Metal", 0.02)
    D.stud_ring(part, ro, 0.06, 60, 0.010, 0.006, "Dark", t0=t0 + 0.05, t1=t1 - 0.05)
    return part


# --- Laterais e motores ------------------------------------------------------------------------------------------------------------------------------------

def booster(part):
    """O lateral: a base plana com os três motores, o cone que se inclina para o núcleo, a aleta e a ponta que encaixa na concha."""
    r, zt = P.RB, P.BOOSTER_TAIL
    lean = Matrix.Identity(4)
    lean[0][2] = -P.LEAN
    at = P.booster_radius

    def body():
        bands = [(0.0, 0.10, "Metal"), (0.10, 0.50, "Metal"), (0.50, zt, "Dark"), (zt, zt + 0.16, "Accent"), (zt + 0.16, 4.60, "GlossWhite"), (4.60, 4.76, "Accent"), (4.76, 6.20, "Livery"), (6.20, 6.36, "Accent"), (6.36, 13.40, "GlossWhite"),
                 (13.40, 15.60, "Livery"), (15.60, 15.72, "Accent"), (15.72, P.BOOSTER_TIP - 0.35, "GlossWhite"), (P.BOOSTER_TIP - 0.35, P.BOOSTER_TIP, "Metal")]
        for a, b, s in bands:
            part.lathe([(at(a), a), (at(b), b)], s, SEG)
        tip = P.BOOSTER_H - P.BOOSTER_TIP
        part.lathe([(P.RT * math.cos(t), P.BOOSTER_TIP + tip * math.sin(t)) for t in (math.pi / 2 * k / 12 for k in range(13))], "GlossSilver", 48)
        for z in (0.50, 3.2, 7.9, 9.5, 11.1, 12.6):     # os cordões de solda
            part.lathe([(at(z - 0.03), z - 0.03), (at(z) + 0.008, z - 0.012), (at(z) + 0.008, z + 0.012), (at(z + 0.03), z + 0.03)], "Metal", SEG)
        for s in (-1, 1):                       # a tubulação de oxigênio e os cabos, deitados no cone, do lado de fora
            for a, q, slot in ((s * 0.62, 0.055, "GlossSilver"), (s * 0.80, 0.030, "Livery2")):
                pts = [((at(z) + q * 0.7) * math.cos(a), (at(z) + q * 0.7) * math.sin(a), z) for z in (1.9, 5.0, 9.0, 12.9)]
                part.sweep(pts, [q] * 4, slot, sides=14)
                for j in range(9):
                    z = 2.5 + j * 1.2
                    part.box(((at(z) + 0.03) * math.cos(a), (at(z) + 0.03) * math.sin(a), z), (0.10, q * 2 + 0.10, 0.07), "Metal", rotation_z=a)
            for z, w in ((1.98, 0.46), (12.82, 0.30)):          # onde os canos entram no casco: antes, acabavam no ar
                D.shoe(part, at, s * 0.71, z, w, 0.28, 0.112)
        for k in range(3):                      # os motorzinhos que empurram a ponta para fora, na separação
            a = math.radians(-24 + 24 * k)
            z = 16.6
            part.tube(((at(z) - 0.02) * math.cos(a), (at(z) - 0.02) * math.sin(a), z), ((at(z) + 0.035) * math.cos(a), (at(z) + 0.035) * math.sin(a), z), 0.045, "Metal", 20, caps=True)
            part.tube(((at(z) + 0.03) * math.cos(a), (at(z) + 0.03) * math.sin(a), z), ((at(z) + 0.038) * math.cos(a), (at(z) + 0.038) * math.sin(a), z), 0.030, "Dark", 16, caps=True)
        for a in (-100, -60, 60, 100):
            D.door(part, at, rad(a), 1.0, 0.42, 0.40, "Dark", "Metal", 0.05)
        for a in P.BOOSTER_CLAMPS:              # as ferragens das duas garras
            D.holddown(part, at, rad(a), 0.08, 0.62, 0.30, 0.050)
        d, z = P.BOOSTER_PLATE
        for s in (-1, 1):                       # de frente para as mangueiras do mastro da cauda
            D.umbilical(part, at, rad(s * d), z, 0.34, 0.22, [(-0.09, 0.0, 0.060, "Livery"), (0.09, 0.0, 0.060, "Accent")], face=0.018)      # rente: a placa da mangueira para a 6 cm do casco
        for d, z in P.VENTS["Booster"]:
            D.vent(part, at, rad(d), z, "GlossWhite")
        for z in (0.30, zt + 0.24, P.BOOSTER_TIP - 0.50):
            D.stud_ring(part, at, z, round(84 * at(z)), 0.009, 0.005, "Metal", skip=lambda a: z < 1.0 and min(abs(math.remainder(a - rad(q), TAU)) for q in (*P.BOOSTER_CLAMPS, 0.0)) * r < 0.20)
    part.transformed(lean, body)
    part.lathe([(r - 0.05, 0.0), (r, 0.0)], "Metal", SEG)
    q, n = P.BOOSTER_ENGINES                    # a placa térmica, com um poço para cada motor
    D.engine_plate(part, [(q * math.cos(TAU * k / n), q * math.sin(TAU * k / n)) for k in range(n)], r - 0.05, 0.0, P.BOOSTER_ENGINE[2], P.WELL_BOOSTER, (0.24, 0.31, 0.014),
                   [(TAU * (k + 0.5) / n, 0.42, r - 0.08) for k in range(n)], SEG)
    span_, z0, z1 = P.FIN                       # a aleta, varrida para baixo, com a ponta escura
    x = lambda z: at(z) - P.LEAN * z - 0.02  # noqa: E731
    root0, root1, t0, t1 = (x(z0), z0), (x(z1), z1), (r + span_, z0 - 0.05), (r + span_, z0 + 1.05)
    mid = lambda p, o, f: (p[0] + (o[0] - p[0]) * f, p[1] + (o[1] - p[1]) * f)  # noqa: E731
    m0, m1 = mid(root0, t0, 0.68), mid(root1, t1, 0.68)
    th0, thm, th1 = 0.075, 0.045, 0.028
    for s in (-1, 1):
        for pts, slot in (([(root0, th0), (m0, thm), (m1, thm), (root1, th0)], "Livery"), ([(m0, thm), (t0, th1), (t1, th1), (m1, thm)], "Dark")):
            part.quad([(p[0], s * h, p[1]) for p, h in pts], slot, normal=(0, s, 0))
    for (p, hp), (o, ho) in (((root0, th0), (m0, thm)), ((m0, thm), (t0, th1)), ((t0, th1), (t1, th1)), ((t1, th1), (m1, thm)), ((m1, thm), (root1, th0))):
        n_ = (0.0, 0.0, -1.0) if p[1] < z0 + 0.1 and o[1] < z0 + 0.1 else (1.0, 0.0, 0.4)
        part.quad([(p[0], -hp, p[1]), (p[0], hp, p[1]), (o[0], ho, o[1]), (o[0], -ho, o[1])], "Metal", normal=n_)
    part.box((r - 0.07, 0, 0.95), (0.22, 0.34, 1.1), "Metal")            # entra no casco, que se inclina: antes, o alto dela ficava a 4 cm dele


def main_engine(name):
    """Os motores de querosene, com o desenho da geração padrão."""
    d, length, _ = {"BoosterEngine": P.BOOSTER_ENGINE, "CoreEngine": P.CORE_ENGINE, "UpperEngine": P.UPPER_ENGINE}[name]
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
    {"CoreTail": core_tail, "CoreTank": core_tank, "CoreFlare": core_flare, "CoreTop": core_top, "Truss": truss, "Upper": upper, "Avionics": avionics, "Booster": booster}[name](part)
    return part


# --- A plataforma --------------------------------------------------------------------------------------------------------------------------------------

def masts(part):
    """Os mastros da cauda, nos vãos entre os laterais: cada um abastece o núcleo e os dois laterais vizinhos."""
    z1, zh = L.TABLE_TOP_Z, L.TSM_HOSE_Z
    for deg in P.TSM_YAWS:
        def tsm():
            r, t = L.TSM_RADIUS + 0.6, L.TSM_SIZE / 2
            span(part, r - t, r + t, -t, t, z1, L.TSM_TOP_Z, "Body")
            span(part, r - t - 0.1, r + t + 0.1, -t - 0.1, t + 0.1, L.TSM_TOP_Z, L.TSM_TOP_Z + 0.2, "Metal")
            span(part, r + t, r + t + 0.025, -0.42, 0.42, z1 + 0.4, z1 + 2.4, "Livery2")
            for s in (-1, 1):
                span(part, r - t, r + t, s * (t + 0.005) - 0.008, s * (t + 0.005) + 0.008, L.TSM_TOP_Z - 0.8, L.TSM_TOP_Z - 0.3, "Livery")
            for dz in (-0.16, 0.16):            # as do núcleo, pelo vão
                part.tube((r - t, 0, zh + dz), (P.R0 + P.PROTRUSION + 0.22, 0, zh + dz), 0.085, "GlossWhite" if dz > 0 else "Dark", 16)
            part.box((P.R0 + P.PROTRUSION + 0.17, 0, zh), (0.14, 0.50, 0.66), "Metal")
            h = zh - 0.9 - P.REST               # as dos laterais, mais baixas
            for s in (-1, 1):
                a = math.radians(s * 45.0)
                o = P.OFFSET - P.LEAN * h
                c = Vector((o * math.cos(a), o * math.sin(a), zh - 0.9))
                start = Vector((r - t, s * 0.40, zh - 0.9))
                d = (c - start).normalized()
                tip = c - d * (P.booster_radius(h) + 0.16)
                for dz in (-0.13, 0.13):
                    part.tube(start + Vector((0, 0, dz)), tip + Vector((0, 0, dz)), 0.065, "GlossWhite" if dz > 0 else "Dark", 16)
                part.box(tip + d * 0.04, (0.12, 0.40, 0.52), "Metal", rotation_z=math.atan2(d.y, d.x))
        part.transformed(Matrix.Rotation(math.radians(deg), 4, "Z"), tsm)


def patched(build):
    """Roda funções do gerador do nível 2 com as alturas e o comprimento dos braços do Gavião, e devolve as de antes."""
    new = {"ARM_S2_Z": P.ARM_S2_Z, "ARM_FAIRING_Z": P.ARM_FAIRING_Z, "ARM_LENGTH": P.ARM_LENGTH}
    old = {k: getattr(L, k) for k in new}
    for k, v in new.items():
        setattr(L, k, v)
    try:
        return build()
    finally:
        for k, v in old.items():
            setattr(L, k, v)


def build_pad():
    def build():
        part = artlib.Part(P.PAD)
        BL.apron(part, random.Random(17))
        T.table(part, P, P.FEET, 4.0, masts)
        BL.tower(part)
        BL.lightning(part)
        BL.propellants(part)
        for extra in (N2.tower, N2.trench, N2.propellants, N2.yard):
            extra(part)
        BL.cameras(part)
        return part
    return patched(build)


def build_arm():
    part = patched(BL.arm_part)
    part.name = P.ARM
    return part


# --- Conferências --------------------------------------------------------------------------------------------------------------------------------------

def check_part(name, part):
    vs = [q.co for q in part.bm.verts]
    lo, hi = min(q.z for q in vs), max(q.z for q in vs)
    key = name.split("_")[0]
    if name.endswith("Engine"):
        d, length, _ = {"BoosterEngine": P.BOOSTER_ENGINE, "CoreEngine": P.CORE_ENGINE, "UpperEngine": P.UPPER_ENGINE}[name]
        wide = max(math.hypot(q.x, q.y) for q in vs)
        ok = abs(lo + length) < 5e-3 and hi < 0.03 and wide < d / 2 + 0.01
    elif key == "Booster":
        ok = abs(hi - P.BOOSTER_H) < 3e-3 and lo > -0.13
        wide = 0
    else:
        z = P.base(key)
        cup = lambda q: key == "CoreTank" and q.z > 15.0 or key == "CoreTail" and 0.7 < q.z < 1.6 or key == "Upper" and q.x < 0 and abs(q.y) < 0.7  # noqa: E731
        edge = lambda h: P.R2 if key == "Fairing" else P.core_radius(z + h)  # noqa: E731
        out = [q for q in vs if math.hypot(q.x, q.y) > edge(q.z) + P.PROTRUSION + 5e-3 and not cup(q)]
        wide = len(out)
        ok = abs(lo) < (0.02 if key == "CoreTail" else 3e-3) and abs(hi - P.PARTS[key]) < 3e-3 and not out
    if not ok:
        PROBLEMS.append(f"{part.name}: z de {lo:.3f} a {hi:.3f}, raio ou pontos fora: {wide}")


def transforms():
    """Onde cada peça fica no foguete montado, com o plano dos bocais em z = 0: [(peça, matriz, grupo)]."""
    Tr, Rz = Matrix.Translation, lambda a: Matrix.Rotation(math.radians(a), 4, "Z")
    out = []
    for name, z in P.stack_z()[0]:
        at = Tr((0, 0, P.REST + z))
        out += [(n, at, "core") for n in (("Fairing_A", "Fairing_B") if name == "Fairing" else (name,))]
        for sock, (p, yaw) in P.sockets(name).items():
            m = at @ Tr(p) @ Rz(yaw)
            if sock == "Engine_00":
                out.append(("CoreEngine" if name == "CoreTail" else "UpperEngine", m, "core"))
            elif sock.startswith("Booster_"):
                out.append(("Booster", m, sock))
                out += [("BoosterEngine", m @ Tr(q), sock) for s, (q, _) in P.sockets("Booster").items() if s.startswith("Engine_")]
    return out


def merged(items, parts):
    full = artlib.Part("montado")
    for name, m, _ in items:
        C.copy(full, parts[name], m)
    bm = PP.triangulated(full.bm)
    full.bm.free()
    return bm


def hits(bm, tree, other, skip=lambda q: False):
    bm.faces.ensure_lookup_table()
    out = []
    for i, j in BVHTree.FromBMesh(bm).overlap(tree):
        out += [q for q in (*PP.crossings(bm.faces[i], other.faces[j]), *PP.crossings(other.faces[j], bm.faces[i])) if not skip(q)]
    return [tuple(round(c, 2) for c in q) for q in out[:4]]


def check_fit(part):
    PROBLEMS.extend(encaixe.report(part) + encaixe.loose_ends(part))


def check_engines(parts):
    """Cada motor contra a peça em que se prende: fora do teto, onde ele encosta, nada se cruza."""
    for host, name in (("CoreTail", "CoreEngine"), ("Booster", "BoosterEngine"), ("Upper", "UpperEngine")):
        shell_ = PP.triangulated(parts[host].bm)
        shell_.faces.ensure_lookup_table()
        tree = BVHTree.FromBMesh(shell_)
        for sock, (p, _) in P.sockets(host).items():
            if not sock.startswith("Engine_"):
                continue
            eng = PP.triangulated(parts[name].bm)
            eng.transform(Matrix.Translation(p))
            eng.faces.ensure_lookup_table()
            bad = [shell_.faces[i].calc_center_median() for i, j in tree.overlap(BVHTree.FromBMesh(eng)) if shell_.faces[i].calc_center_median().z < p[2] - 0.012 and eng.faces[j].calc_center_median().z < p[2] - 0.03]
            if bad:
                PROBLEMS.append(f"{sock} atravessa o {host}, em {len(bad)} faces, ex. {tuple(round(c, 2) for c in bad[0])}")
            eng.free()
        shell_.free()


def check_all(parts, pad, arm):
    """Os laterais contra o núcleo e entre si, montados e se soltando; o foguete na plataforma; e os braços recolhendo."""
    check_engines(parts)
    Tr = Matrix.Translation
    items = transforms()
    core = merged([x for x in items if x[2] == "core"], parts)
    side = merged([x for x in items if x[2] == "Booster_1"], parts)
    other = merged([x for x in items if x[2] in ("Booster_2", "Booster_4")], parts)
    ctree, otree = BVHTree.FromBMesh(core), BVHTree.FromBMesh(other)
    out = Vector((math.cos(math.radians(45)), math.sin(math.radians(45)), 0))
    hinge = out * P.OFFSET + Vector((0, 0, P.REST))
    axis = Vector((-out.y, out.x, 0))
    for push, deg in ((0.0, 0), (0.3, 1), (0.6, 3), (1.0, 6), (2.0, 12), (3.5, 25)):   # solta: vai para fora e para baixo, com a ponta abrindo
        m = side.copy()
        m.transform(Tr(out * push - Vector((0, 0, push * 0.8))) @ Tr(hinge) @ Matrix.Rotation(math.radians(deg), 4, axis) @ Tr(-hinge))
        for name, tree, bm in (("no núcleo", ctree, core), ("no lateral vizinho", otree, other)):
            bad = hits(m, tree, bm)
            if bad:
                PROBLEMS.append(f"o lateral, a {push} m, bate {name} em {bad}")
        m.free()
    rocket = merged(items, parts)
    tree = BVHTree.FromBMesh(rocket)
    still = PP.triangulated(pad.bm)
    feet = [(x, y) for x, y, _ in P.FEET]
    bad = hits(still, tree, rocket, lambda q: abs(q.z - P.REST) < 0.02 and min(math.hypot(q.x - x, q.y - y) for x, y in feet) < P.RB + 0.02)
    if bad:
        PROBLEMS.append(f"a plataforma entra no foguete em {bad}")
    base = PP.triangulated(arm.bm)
    for z in (P.ARM_S2_Z, P.ARM_FAIRING_Z):
        for deg in range(0, -71, -5):
            m = base.copy()
            m.transform(Tr((L.TOWER_FACE_X, 0, z)) @ Matrix.Rotation(math.radians(deg), 4, "Z"))
            bad = hits(m, tree, rocket)
            m.free()
            if bad:
                PROBLEMS.append(f"o braço em {z} m bate no foguete a {deg}°, em {bad[0]}")
                break
    for b in (core, side, other, rocket, still, base):
        b.free()
    patched(lambda: N2.check(pad, arm))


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
    """O foguete desmontado e deitado: o núcleo numa linha e os laterais afastados."""
    lie = Matrix.Translation((0, 0, 8.0)) @ Matrix.Rotation(math.radians(-90), 4, "X") @ Matrix.Rotation(math.radians(0), 4, "Z")
    order = {n: k for k, n in enumerate(P.STACK)}
    items = []
    for name, m, group in transforms():
        key = name.split("_")[0]
        d = Vector((0, 0, 2.2 * order.get(key, 0)))
        if group.startswith("Booster"):
            a = math.radians(P.BOOSTER_YAWS[int(group[-1]) - 1])
            d = Vector((math.cos(a), math.sin(a), 0)) * 2.4 + Vector((0, 0, -2.2 if name == "BoosterEngine" else 0.0))
        elif name == "CoreEngine":
            d.z = -2.6
        elif name == "UpperEngine":
            d.z = 2.2 * order["Upper"] - 0.1
        elif key == "Fairing":
            d.y = 1.8 if name.endswith("A") else -1.8
        items.append((name, Matrix.Translation(d) @ m))
    return put(objs, items, lie)


def leaving(objs):
    """A separação dos laterais, em voo."""
    items = []
    for name, m, group in transforms():
        if group != "core":
            a = math.radians(P.BOOSTER_YAWS[int(group[-1]) - 1])
            out = Vector((math.cos(a), math.sin(a), 0))
            h = out * P.OFFSET + Vector((0, 0, P.REST))
            m = Matrix.Translation(out * 3.5 - Vector((0, 0, 4.5))) @ Matrix.Translation(h) @ Matrix.Rotation(math.radians(22), 4, Vector((-out.y, out.x, 0))) @ Matrix.Translation(-h) @ m
        items.append((name, m))
    return put(objs, items, Matrix.Translation((0, 0, 12.0)))


def review(objs):
    shoot = G.big_scene(objs)
    arms = [G.inst(objs, P.ARM, L.TOWER_FACE_X, 0.0, z) for z in (P.ARM_S2_Z, P.ARM_FAIRING_Z)]
    sets = {"foguete": put(objs, transforms()), "plataforma": put(objs, transforms()) + [objs[P.PAD]] + arms, "explodido": explode(objs), "separacao": leaving(objs)}
    sets["traseira"] = put(objs, [(n, Matrix.Translation((0, 0, z))) for n, z in (("Upper", 9.0), ("UpperEngine", 9.0 + P.UPPER_ENGINE[2]))])         # o 2º estágio visto por trás
    sets["computadores"] = put(objs, [("Avionics", Matrix.Translation((0, 0, 1.6)))])
    for g in sets.values():
        for o in g:
            o.hide_render = True
    if "--rascunho" in sys.argv:                # um quarto dos pontos e poucas amostras, para corrigir sem esperar
        bpy.context.scene.render.resolution_percentage, bpy.context.scene.cycles.samples = 100, 16
    only = next((a.split("=")[1].split(",") for a in sys.argv if a.startswith("--shots=")), [])
    shots = [("plataforma", (96.0, -24.0, 18.0), (-4.0, 0.0, 30.0), 27), ("foguete", (84.0, -20.0, 10.0), (0.0, 0.0, 27.5), 30), ("base", (15.5, -9.5, 6.5), (0.0, 0.0, 5.0), 26, 0.1), ("motores", (9.0, -5.0, 0.5), (0.0, 0.0, 2.6), 24, 0.1),
             ("mesa", (17.5, -12.0, 8.5), (0.0, 0.0, 4.0), 26, 0.1), ("pontas", (9.5, -4.0, 22.5), (0.0, 0.0, 20.5), 30, 0.1), ("trelica", (11.0, -5.0, 31.5), (0.0, 0.0, 31.4), 30, 0.0), ("alto", (21.0, -12.0, 44.0), (0.0, 0.0, 44.5), 30, 0.0),
             ("bracos", (14.0, -19.0, 46.0), (-4.5, 0.0, 40.0), 28, 0.1), ("separacao", (52.0, -30.0, 4.0), (0.0, 0.0, 32.0), 24), ("lateral", (8.4, 3.6, 5.2), (2.8, 2.2, 3.6), 28, 0.1), ("fundo", (6.4, -0.4, 0.2), (1.2, 0.0, 2.2), 24, 0.1), ("mangueiras", (1.0, 8.0, 4.8), (0.2, 1.8, 3.9), 30, 0.1), ("canos", (7.0, 2.4, 16.2), (1.6, 1.5, 14.9), 32, 0.1),
             ("respiro", (3.4, 4.6, 27.8), (0.5, 1.5, 27.1), 32, 0.1), ("jatos", (4.6, 4.2, 34.8), (1.0, 1.2, 33.9), 32, 0.1), ("caixa", (-7.0, 2.6, 35.0), (-1.9, 0.0, 34.1), 32, 0.1), ("placa_carga", (-6.2, 1.8, 46.8), (-2.1, 0.0, 46.1), 32, 0.1),
             ("carenagem", (1.2, 7.4, 46.8), (0.0, 2.1, 45.6), 30, 0.1), ("traseira", (4.2, -2.6, 6.6), (0.0, 0.0, 9.6), 30, 0.1), ("computadores", (2.1, -1.2, 5.4), (0.95, -0.55, 2.4), 28, 0.1),
             ("mastro", (4.6, 6.4, 5.4), (1.1, 3.6, 3.8), 26, 0.1), ("explodido", (62.0, 30.0, 30.0), (0.0, 34.0, 6.0), 27)]
    use = {"base": "foguete", "motores": "foguete", "mesa": "plataforma", "pontas": "foguete", "trelica": "foguete", "alto": "foguete", "bracos": "plataforma", "mastro": "plataforma",
           **{k: "foguete" for k in ("lateral", "fundo", "mangueiras", "canos", "respiro", "jatos", "caixa", "placa_carga", "carenagem")}}
    ground = bpy.data.objects["Ground"]
    for name, *view in shots:
        if only and name not in only:
            continue
        key = use.get(name, name)
        ground.location.z = -21.0 if key == "plataforma" else 0.0
        for o in sets[key]:
            o.hide_render = False
        shoot(OUT / f"review_gaviao_{name}.png", *view)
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
        print(f"{name:28s} tri={artlib.triangle_count(obj):7d}  slots={[m.name for m in obj.data.materials]}")
        if "--no-export" not in args:
            export(obj)
        for c in obj.children:
            c.name = f"{name}:{c.name}"
    parts = {n: make(n) for n in P.PIECES}
    for n, part in parts.items():
        check_part(n, part)
        check_fit(part)
    pad, arm = build_pad(), build_arm()
    check_all(parts, pad, arm)
    for n, part in parts.items():
        done(P.asset(n), part, P.sockets(n.split("_")[0]))
    done(P.PAD, pad, {k: (p, 0.0) for k, p in P.pad_sockets().items()})
    done(P.ARM, arm)
    print(f"Gavião: {P.REST + P.stack_z()[1]:.2f} m")
    if PROBLEMS:
        raise SystemExit("Gavião fora das medidas:\n  " + "\n  ".join(PROBLEMS))
    if "--review" in args:
        review(objs)


if __name__ == "__main__":
    main()
