"""Gera as peças do Sucuri (SM_Sucuri_*) e a plataforma de nível 3 adaptada para ele (SM_LaunchPad_Sucuri e o braço), e exporta um FBX por peça em
Intermediate/Art/.

    blender -b -P Tools/Art/build_sucuri.py               # só os FBX
    blender -b -P Tools/Art/build_sucuri.py -- --review   # FBX e Intermediate/Art/Imagens/revisao/foguetes/sucuri/review_sucuri_*.png (--shots=a,b escolhe)

O casco usa as funções do Guará (build_guara.py), com as medidas do Sucuri no lugar. A plataforma é a do gerador do nível 3, com um furo em trevo para
o núcleo e os quatro sólidos; a SM_LaunchPad_N3 não muda. Medidas em sucuri_params.py; regras em docs/Arte/ContratoDeModelagem.md, seção Sucuri.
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
import build_guara as GR  # noqa: E402
import build_hangar as B  # noqa: E402
import build_rocket_parts as G  # noqa: E402
import build_tucano as T  # noqa: E402
import encaixe  # noqa: E402
import kestrel9_params as K  # noqa: E402
import launchpad_n3 as N3  # noqa: E402
import pad_props as PP  # noqa: E402
import rocket_props as D  # noqa: E402
import sucuri_params as P  # noqa: E402
from build_kestrel9 import export  # noqa: E402
from lab_props import solid_lathe  # noqa: E402

GR.P = P                        # as funções de casco do Guará leem as medidas deste módulo
OUT = B.OUT
TAU = 2 * math.pi
SEG, R = GR.SEG, P.R
GREEN, YELLOW, BLACK, WHITE = "GlossGreen", "GlossYellow", "GlossBlack", "GlossWhite"
polar = GR.polar
rad = math.radians
PROBLEMS = []


def shell(z):
    return R


def near(a, z, spots, w, h):
    """O ponto (ângulo em radianos, altura) está a menos de `w` por `h` metros de uma das peças de `spots`, [(ângulo em graus, altura)]?"""
    return any(abs(math.remainder(a - rad(d), TAU)) * R < w and abs(z - q) < h for d, q in spots)


def studs(part, *zs, r=R, n=264, slot="Metal", rf=None):
    for z in zs:
        D.stud_ring(part, rf or (lambda q: r), z, n, 0.012, 0.007, slot, skip=lambda a: r == R and abs(math.remainder(a - GR.CONDUIT, TAU)) * R < 0.30)


# --- A pele da cobra ---------------------------------------------------------------------------------------------------------------------------------

def blob(part, a0, z0, h, w, phase, layers):
    """Uma mancha de contorno irregular, em camadas que seguem a curva do casco: [(escala de dentro, escala de fora, cor, altura sobre o casco)]."""
    n = 64
    wob = [1 + 0.11 * math.sin(3 * TAU * t / n + phase) + 0.06 * math.sin(5 * TAU * t / n + 2.3 * phase) for t in range(n)]

    def v(f, t, off):
        t %= n
        c, s = math.cos(TAU * t / n), math.sin(TAU * t / n)
        return polar(R + off, a0 + w * f * wob[t] * c / R, z0 + h * f * wob[t] * s)
    for f0, f1, slot, off in layers:            # é pintura grossa: 1 cm de espessura, com a borda até o casco
        m = max(1, round((f1 - f0) * 6))
        part.grid([[v(f0 + (f1 - f0) * q / m, -t, off) for t in range(n + 1)] for q in range(m + 1)], slot)
        part.grid([[v(f1, -t, h_) for t in range(n + 1)] for h_ in (off, -0.002)], slot)


def skin(part, name, z0, z1, clear=()):
    """As manchas da sucuri entre duas alturas da peça: as grandes, pretas com a borda amarela, em fileiras desencontradas, e as miúdas nos vãos.
    `clear`: [(ângulo, altura)] das peças do casco, onde a mancha não vai."""
    rng = B.seeded("sucuri" + name)
    pitch = 3.05
    rows = max(1, int((z1 - z0 - 2.7) / pitch) + 1)
    first = (z0 + z1) / 2 - pitch * (rows - 1) / 2
    cols = 7
    for j in range(rows):
        z = first + j * pitch
        for k in range(cols):
            a = TAU * (k + 0.5 * (j % 2)) / cols + rng.uniform(-0.05, 0.05)
            s = rng.uniform(0.86, 1.04)
            zz, phase = z + rng.uniform(-0.10, 0.10), rng.uniform(0, TAU)
            if not near(a, zz, clear, 1.75, 1.60):
                blob(part, a, zz, 0.98 * s, 1.18 * s, phase, ((0.98, 1.20, YELLOW, 0.013), (0.001, 1.0, BLACK, 0.016)))
            b = a + TAU * 0.5 / cols
            zz, phase = z + rng.uniform(-0.22, 0.22), rng.uniform(0, TAU)
            if not near(b, zz, clear, 0.65, 0.70):
                blob(part, b, zz, 0.30 * s, 0.26 * s, phase, ((0.001, 1.0, BLACK, 0.014),))


def belt(part, z, h=0.55):
    """O cinturão reforçado em que os suportes dos sólidos prendem, com uma chapa em cada diagonal."""
    part.lathe([(R - 0.01, z - h), (R + 0.04, z - h + 0.05), (R + 0.04, z + h - 0.05), (R - 0.01, z + h)], BLACK, SEG, smooth=False)
    for s in (-1, 1):
        part.lathe([(R + 0.03, z + s * h * 0.72 - 0.05), (R + 0.06, z + s * h * 0.72 - 0.03), (R + 0.06, z + s * h * 0.72 + 0.03), (R + 0.03, z + s * h * 0.72 + 0.05)], "Metal", SEG, smooth=False)
    for k in range(48):
        a = TAU * (k + 0.5) / 48
        part.tube(polar(R + 0.03, a, z), polar(R + 0.065, a, z), 0.045, "Metal", 6, caps=True, smooth=False)


# --- Núcleo -------------------------------------------------------------------------------------------------------------------------------------------


def core_tail(part):
    name, H = "CoreTail", P.PARTS["CoreTail"][0]
    _, e1 = GR.ends(part, name, low=False)
    GR.hull(part, name, 0.25, e1, [(0.25, 0.62, "Metal")], GREEN, plain=[(0.62, e1)])
    part.lathe([(R - 0.30, 0.0), (R, 0.0)], "Metal", SEG)
    part.lathe([(R, 0.0), (R, 0.25)], "Metal", SEG)
    part.lathe([(R - 0.30, P.PLATE_Z), (R - 0.30, 0.0)], "Dark", SEG)
    D.engine_plate(part, P.spots(1), R - 0.30, P.PLATE_Z, P.GIMBAL1, P.WELL_R, (0.42, 0.54), [(TAU * (k + 0.5) / 6, 2.0, R - 0.33) for k in range(6)], SEG)
    doors = [(d, 2.45) for d in (0.0, 90.0, 270.0, 26.0, 334.0)]
    holes = [(d, 0.23, 0.0, 1.30) for d in P.CORE_CLAMPS] + [(d, 0.37, 1.90, 3.00) for d, _ in doors]
    GR.stringers(part, name, 0.79, 3.93, 108, GREEN, GR.FREE, holes)
    GR.hoop(part, name, 0.70)
    GR.hoop(part, name, 4.02)
    for d in P.CORE_CLAMPS:
        D.holddown(part, shell, rad(d), 0.05, 1.10, 0.46, 0.110)
    for d, z in doors:
        D.door(part, shell, rad(d), z, 0.62, 0.95, GREEN, "Dark", 0.07)
    studs(part, 0.34, 0.52, 5.35)
    belt(part, P.LINK_Z[name])
    GR.tail_plate(part, R)
    GR.conduit(part, name, 0.6, H)


def tank_kit(part, name, manholes):
    """Os respiros, as válvulas de alívio ao lado deles e as tampas de inspeção de um tanque. Devolve os lugares, para as manchas os contornarem."""
    vents = P.VENTS[name]
    reliefs = [(d + (6.5 if d < 180 else -6.5), z) for d, z in vents]
    for d, z in vents:
        D.vent(part, shell, rad(d), z, GREEN)
    for d, z in reliefs:
        D.relief(part, shell, rad(d), z)
    for d, z in manholes:
        D.manhole(part, shell, rad(d), z, 0.32, GREEN)
    return [*vents, *manholes]


def feed(part, z0, z1, low=False, high=False):
    """A linha grossa de oxigênio, que passa por fora do tanque de baixo, com as braçadeiras."""
    GR.lines(part, "CoreLower", z0, z1, [-0.10, 0.10], 0.055, "Metal")
    for z, on in ((z0, low), (z1, high)):
        if on:
            for a in (-0.10, 0.10):
                GR.shoes(part, "CoreLower", z, [a])


def core_lower(part):
    name, H = "CoreLower", P.PARTS["CoreLower"][0]
    e0, e1 = GR.ends(part, name)
    GR.hull(part, name, e0, e1, (), GREEN, 3.05)
    skin(part, name, e0 + 0.2, e1 - 0.2, tank_kit(part, name, ((98.0, 2.2), (262.0, 2.2))))
    studs(part, 0.38, H - 0.38)
    feed(part, 0.8, H, low=True)
    GR.conduit(part, name, 0.0, H)


def core_upper(part):
    name, H = "CoreUpper", P.PARTS["CoreUpper"][0]
    e0, e1 = GR.ends(part, name)
    z = P.LINK_Z[name]
    GR.hull(part, name, e0, e1, [(18.4, 18.6, YELLOW), (18.6, 22.4, "Livery"), (22.4, 22.6, YELLOW)], GREEN, 3.05, plain=[(z - 0.7, 18.38)])       # sem solda onde ficam as portas
    tank_kit(part, name, ())
    skin(part, name, e0 + 0.2, z - 0.6)
    belt(part, z)
    studs(part, 0.38, H - 0.42)
    for d in (90.0, 270.0):
        D.camera(part, shell, rad(d), 17.75, GREEN)
    feed(part, 0.0, 8.0, high=True)
    for d in (13.0, 347.0, 76.0, 104.0, 256.0, 284.0, 160.0):
        D.door(part, shell, rad(d), 17.78, 0.62, 0.62, GREEN, "Dark", 0.06)
    GR.conduit(part, name, 0.0, H)


def interstage(part):
    """O do Guará, com a escotilha dos técnicos, as câmeras que olham para baixo e os rebites."""
    spots = ((0.0, 0.84, 1.30, 3.10), (90.0, 0.17, 2.70, 3.15), (270.0, 0.17, 2.70, 3.15))
    GR.interstage(part, "Interstage", 0, 1.5, YELLOW, spots)
    D.hatch(part, shell, 0.0, 2.2, 0.80, 1.35, BLACK)
    for d in (90.0, 270.0):
        D.camera(part, shell, rad(d), 2.92, BLACK)
    studs(part, 0.36, P.PARTS["Interstage"][0] - 0.11)


def s2_lower(part):
    name, H = "S2Lower", P.PARTS["S2Lower"][0]
    e0, e1 = GR.ends(part, name, low_dome=None)
    GR.hull(part, name, e0, e1, (), GREEN, 3.05, plain=[(e0, 1.85)])
    GR.stringers(part, name, 0.55, 1.65, 96, GREEN, GR.FREE)
    GR.hoop(part, name, 0.48)
    GR.hoop(part, name, 1.75)
    GR.stage_base(part, name, P.GIMBAL2, P.spots(2), 1.10)
    skin(part, name, 1.9, e1 - 0.1)
    studs(part, 0.36, H - 0.38)
    GR.conduit(part, name, 0.0, H)


def s2_upper(part):
    name, H = "S2Upper", P.PARTS["S2Upper"][0]
    e0, e1 = GR.ends(part, name)
    z = P.ARMS["Arm_S2"] - P.REST - P.base(name)
    GR.hull(part, name, e0, e1, [(8.6, 8.8, YELLOW), (8.8, 12.0, "Livery"), (12.0, 12.2, YELLOW)], GREEN, 3.05)
    skin(part, name, e0 + 0.1, 8.5, [(180.0, z)])
    GR.port(part, R, z, 1.45, 1.5)
    tank_kit(part, name, ())
    for d, h in P.JETS[name]:
        D.rcs(part, shell, rad(d), h, GREEN)
    for d in (0.0, 14.0, 346.0, 160.0, 116.0, 244.0):
        D.door(part, shell, rad(d), 12.95, 0.62, 0.62, GREEN, "Dark", 0.06)
    studs(part, 0.38, H - 0.38)
    GR.conduit(part, name, 0.0, H)


def unit(part):
    """O anel dos computadores, preto, com o suporte largo da carga embutido no topo."""
    name, H = "Unit", P.PARTS["Unit"][0]
    e0, e1 = GR.ends(part, name, top_dome=None)
    GR.hull(part, name, e0, e1, [(e0, 0.36, YELLOW), (1.12, e1, YELLOW)], BLACK)
    ri, deck = R - 0.055 * R / G.RR, H - 0.80
    part.lathe([(ri, H), (ri, deck)], "Dark", SEG)
    part.lathe([(ri, deck), (0.0, deck)], "Foil", SEG)
    solid_lathe(part, [(2.60, deck), (2.10, H - 0.10), (2.24, H - 0.10), (2.24, H - 0.02), (1.96, H - 0.02), (1.96, deck + 0.05), (0.0, deck + 0.05)], "Metal", 112)
    for k in range(18):
        a = TAU * (k + 0.5) / 18
        part.box(polar(3.12, a, deck + 0.19), (0.42, 0.72, 0.38), ("Body", "Accent", "Livery2")[k % 3], rotation_z=a)
        part.box(polar(2.90, a, deck + 0.24), (0.03, 0.34, 0.12), "Dark", rotation_z=a)
        D.cable(part, 3.12, TAU * k / 18, math.pi / 18 - math.atan(0.36 / 3.12), deck)
    studs(part, 0.10, H - 0.10)
    for k in range(10):                         # as antenas
        a = TAU * (k + 0.5) / 10
        if abs(math.remainder(a - GR.CONDUIT, TAU)) > 0.12:
            D.patch(part, shell, a, 0.74, 0.40)
    GR.conduit(part, name, 0.0, H - 0.1)


FAIRING = SimpleNamespace(bands=((0.2, 1.6, YELLOW), (1.6, 1.8, BLACK), (1.8, 7.2, WHITE), (7.2, 7.4, YELLOW), (7.4, 11.4, "Livery"), (11.4, 11.6, YELLOW), (11.6, P.FAIRING_CYL, WHITE)), hoops=(4.4, 13.0, 14.8),
                          tip=((0.40, WHITE), (0.45, BLACK), (1.0, YELLOW)), tip_r=0.42)


# --- Sólidos --------------------------------------------------------------------------------------------------------------------------------------------

def field_joint(part, z):
    """A emenda entre dois segmentos do motor: a garra dupla com os pinos."""
    r = P.RB
    part.lathe([(r - 0.01, z - 0.20), (r + 0.05, z - 0.18), (r + 0.05, z - 0.03), (r + 0.02, z - 0.02), (r + 0.02, z + 0.02), (r + 0.05, z + 0.03), (r + 0.05, z + 0.18), (r - 0.01, z + 0.20)], "Metal", 96, smooth=False)
    for k in range(48):
        a = TAU * (k + 0.5) / 48
        part.tube(polar(r + 0.045, a, z + 0.10), polar(r + 0.07, a, z + 0.10), 0.028, "Dark", 6, caps=True, smooth=False)


def cable(part, z0, z1, start=False, end=False):
    """O conduíte do sólido, do lado de fora."""
    D.raceway(part, lambda z: P.RB, 0.0, z0, z1, 0.34, 0.10, "Livery2", 1.7, start, end)


def rings(part, *zs, slot="Metal"):
    for z in zs:
        D.stud_ring(part, lambda q: P.RB, z, 120, 0.012, 0.007, slot, skip=lambda a: abs(math.remainder(a, TAU)) * P.RB < 0.26)


DOORS_B = (100.0, 260.0)


def booster_aft(part):
    """A saia que apoia na mesa, com as nervuras, os atuadores do bocal e a cortina térmica."""
    H, r, rs = P.BOOSTER["BoosterAft"], P.RB, P.RB_SKIRT
    zs = 1.90
    part.lathe([(rs - 0.14, 0.0), (rs, 0.0), (rs, 0.20)], "Metal", 96, smooth=False)
    part.lathe([(rs, 0.20), (r, zs)], WHITE, 96)
    part.lathe([(r, zs), (r, H)], WHITE, 96)
    part.lathe([(r, H), (0.0, H)], "Metal", 96)
    part.lathe([(r - 0.10, 1.30), (rs - 0.14, 0.0)], "Dark", 96)
    part.lathe([(0.0, 1.34), (r - 0.10, 1.30)], "Dark", 96)
    part.lathe([(0.78, 1.12), (1.10, 1.20), (1.24, 1.08), (1.42, 1.22), (r - 0.10, 1.26)], "Foil", 64)
    cone = lambda z: rs + (r - rs) * (max(z, 0.20) - 0.20) / (zs - 0.20) if z < zs else r  # noqa: E731
    holes = [(d, 0.23, 0.0, 1.22) for d in P.BOOSTER_CLAMPS] + [(d, 0.27, 0.66, 1.44) for d in DOORS_B]
    for k in range(24):                         # as nervuras, interrompidas nas garras e nas portas
        a = TAU * (k + 0.5) / 24
        spans = [(0.22, zs)]
        for d, w, lo, hi in holes:
            if abs(math.remainder(a - rad(d), TAU)) * rs < w + 0.05:
                spans = [q for u, v in spans for q in (((u, v),) if hi <= u or lo >= v else ((u, lo), (hi, v)))]
        for u, v in spans:
            if v - u > 0.2:
                part.beam(polar(cone(u) + 0.01, a, u), polar(cone(v) + 0.01, a, v), 0.07, WHITE, height=0.08, up=(math.cos(a), math.sin(a), 0))
    part.lathe([(r, zs - 0.08), (r + 0.06, zs - 0.05), (r + 0.06, zs + 0.05), (r, zs + 0.08)], "Metal", 96, smooth=False)
    part.lathe([(r + 0.004, 2.25), (r + 0.004, 2.60)], BLACK, 96)
    for d in P.BOOSTER_CLAMPS:                  # as ferragens das três garras
        D.holddown(part, cone, rad(d), 0.24, 0.90, 0.40, 0.055)
    for d in DOORS_B:                           # as portas dos atuadores e as baterias deles
        D.door(part, cone, rad(d), 1.05, 0.42, 0.62, WHITE, "Dark", 0.05)
    rings(part, 2.12, 2.72)
    cable(part, 2.10, H, start=True)
    for a in (math.radians(35), math.radians(-35)):             # os atuadores
        part.tube(polar(1.62, a, 1.25), polar(1.05, a, 0.66), 0.07, "GlossSilver", 16, caps=True)
        part.box(polar(1.62, a, 1.16), (0.24, 0.24, 0.24), "Metal", rotation_z=a)


def booster_segment(part):
    """Um segmento do motor, igual nos quatro lugares: a emenda fica no topo."""
    H, r = P.BOOSTER["BoosterSegment"], P.RB
    part.lathe([(0.0, 0.0), (r, 0.0)][::-1], "Metal", 96)
    rng = B.seeded("segmento")
    for a, b, s in ((0.0, 4.75, WHITE), (4.75, 4.95, YELLOW), (4.95, 5.55, GREEN), (5.55, 5.75, YELLOW), (5.75, H, WHITE)):
        part.lathe([(r, a), (r, b)], s, 96, panel=rng.random())
    part.lathe([(r, H), (0.0, H)], "Metal", 96)
    for z in (2.5, 7.9):
        part.lathe([(r, z - 0.03), (r + 0.010, z - 0.012), (r + 0.010, z + 0.012), (r, z + 0.03)], "Metal", 96)
    field_joint(part, H - 0.22)
    rings(part, 0.10, 2.36, 2.64, 7.76, 8.04)
    cable(part, 0.0, H)


def booster_nose(part):
    """A ponta: o anel em que o suporte prende, os motores que afastam o sólido do núcleo e o cone, inclinado para fora do núcleo só na pintura."""
    H, r = P.BOOSTER["BoosterNose"], P.RB
    z0 = 2.0
    part.lathe([(0.0, 0.0), (r, 0.0)][::-1], "Metal", 96)
    for a, b, s in ((0.0, 0.30, WHITE), (0.30, 1.30, BLACK), (1.30, 1.50, YELLOW), (1.50, z0, WHITE)):
        part.lathe([(r, a), (r, b)], s, 96)
    for z in (0.36, 1.24):
        part.lathe([(r, z - 0.05), (r + 0.04, z - 0.03), (r + 0.04, z + 0.03), (r, z + 0.05)], "Metal", 96, smooth=False)
    curve = artlib.ogive(r, z0, H - z0, 0.30)
    k1 = next(k for k, (_, z) in enumerate(curve) if z > z0 + (H - z0) * 0.48)
    part.lathe(curve[:k1 + 1], WHITE, 96)
    part.lathe(curve[k1:k1 + 2], BLACK, 96)
    part.lathe(curve[k1 + 1:], YELLOW, 96)
    for a in (-0.42, -0.14, 0.14, 0.42):        # os bocais dos motores de separação, do lado do núcleo
        t = math.pi + a
        d = Vector((math.cos(t), math.sin(t), -0.45)).normalized()
        p = Vector(polar(r - 0.16, t, 2.45))
        part.tube(p, p + d * 0.26, 0.15, "Metal", 24, caps=True)
        part.tube(p + d * 0.255, p + d * 0.27, 0.115, "Dark", 24, caps=True)
    cable(part, 0.0, 1.9, end=True)
    rings(part, 0.12, 1.62, 1.90)
    ro = lambda z: r if z <= z0 else next((ra + (rb - ra) * (z - za) / (zb - za) for (ra, za), (rb, zb) in zip(curve, curve[1:]) if za <= z <= zb and zb > za), 0.05)  # noqa: E731
    D.camera(part, ro, rad(34.0), 0.80, WHITE)  # olha para baixo, ao longo do sólido
    for d in (90.0, 270.0):
        D.door(part, ro, rad(d), 0.80, 0.50, 0.55, WHITE, "Metal", 0.05)
    D.blade(part, ro, rad(325.0), 0.80, 0.24, 0.09)


def booster_nozzle(part):
    d, length = P.NOZZLE
    prof = artlib.bell(0.62, d / 2, 0.0, -length, 24)
    part.lathe([(0.0, 0.16), (0.50, 0.16), (0.74, 0.06), (0.74, -0.10), (0.66, -0.16)][::-1], "Metal", 64)
    part.lathe([(x, z) for x, z in prof][::-1], "Nozzle", 72)
    part.lathe([(x * 0.955, z) for x, z in prof], "Dark", 72)
    part.lathe([(prof[-1][0] * 0.955, -length), (prof[-1][0], -length)], "Metal", 72)
    for f in (6, 12, 18):
        x, z = prof[f]
        part.lathe([(x - 0.01, z - 0.05), (x + 0.035, z - 0.04), (x + 0.035, z + 0.04), (x - 0.01, z + 0.05)], "Metal", 72, smooth=False)


def link(part):
    """O suporte entre o núcleo e um sólido: duas chapas, o bloco com o parafuso que se parte e quatro tirantes. O pivô é o casco do núcleo, com +X para fora."""
    L = P.LINK
    part.box((0.03, 0, 0), (0.14, 1.10, 0.92), "Metal")
    part.box((L - 0.02, 0, 0), (0.14, 0.78, 0.92), "Metal")
    part.box((L / 2, 0, 0), (L, 0.36, 0.40), YELLOW)
    part.tube((L / 2, 0, -0.30), (L / 2, 0, 0.30), 0.11, "GlossSilver", 20, caps=True)
    for s in (-1, 1):
        for q in (-1, 1):
            part.tube((0.06, s * 0.46, q * 0.34), (L - 0.04, s * 0.24, q * 0.34), 0.05, BLACK, 14, caps=True)
            part.tube((0.09, s * 0.46, q * 0.12), (0.14, s * 0.46, q * 0.12), 0.045, "Dark", 6, caps=True, smooth=False)


MAKE = {"CoreTail": core_tail, "CoreLower": core_lower, "CoreUpper": core_upper, "Interstage": interstage, "S2Lower": s2_lower, "S2Upper": s2_upper, "Unit": unit,
        "BoosterAft": booster_aft, "BoosterSegment": booster_segment, "BoosterNose": booster_nose, "BoosterNozzle": booster_nozzle, "Link": link}


def make(name):
    if name.startswith("Fairing"):
        return GR.fairing(name[-1], FAIRING)
    if name in P.ENGINES:
        return GR.engine(name, 4)
    part = artlib.Part(P.asset(name))
    MAKE[name](part)
    return part


# --- Plataforma ------------------------------------------------------------------------------------------------------------------------------------------

def patched(build):
    """Roda uma função do gerador do nível 3 com as medidas do Sucuri, e devolve as de antes."""
    ns = P.N3
    new = {"arms": P.ARMS, "clear": P.CLEAR, "arm_length": P.ARM_LENGTH}
    old = {k: getattr(ns, k) for k in new}
    ns.__dict__.update(new)
    try:
        return build()
    finally:
        ns.__dict__.update(old)


def build_platform():
    def arm():
        part = artlib.Part(P.ARM)
        N3.arm(part)
        return part
    grip = P.RB_SKIRT + 0.21 - 3.05
    extra = [(*P.booster_xy(a), a + d, grip) for a in P.BOOSTER_YAWS for d in P.BOOSTER_CLAMPS]
    return {P.PAD: patched(lambda: N3.build(P.PAD, lambda part: N3.table(part, [0.0], 1.36, P.CORE_CLAMPS, P.hole, extra))), P.ARM: patched(arm)}


# --- Montagem e conferências ----------------------------------------------------------------------------------------------------------------------------------

def transforms():
    """Onde cada peça fica no foguete montado, com o plano dos bocais em z = 0: [(peça, matriz, grupo)]."""
    Tr, Rz = Matrix.Translation, lambda a: Matrix.Rotation(math.radians(a), 4, "Z")
    out = []
    for name, z in P.stack_z()[0]:
        at = Tr((0, 0, P.REST + z))
        out += [(n, at, name) for n in (("Fairing_A", "Fairing_B") if name == "Fairing" else (name,))]
        for sock, (p, yaw) in P.sockets(name).items():
            m = at @ Tr(p) @ Rz(yaw)
            if sock.startswith("Engine_"):
                out.append((P.ENGINE_HOST[name][2], m, name))
            elif sock.startswith("Side_"):
                out.append(("Link", m, "Link"))
            elif sock.startswith("Booster_"):
                for n, h in P.booster_z()[0]:
                    out.append((n, m @ Tr((0, 0, h)), sock))
                out.append(("BoosterNozzle", m @ Tr((0, 0, P.GIMBAL_B)), sock))
    return out


def check_part(name, part):
    vs = [q.co for q in part.bm.verts]
    lo, hi = min(q.z for q in vs), max(q.z for q in vs)
    wide = max(math.hypot(q.x, q.y) for q in vs)
    key = "Fairing" if name.startswith("Fairing") else name
    if name in P.ENGINES or name == "BoosterNozzle":
        d, length = P.ENGINES.get(name) or P.NOZZLE
        ok = abs(lo + length) < 8e-3 and hi < 0.20 and wide < d / 2 + 0.03
    elif name == "Link":
        ok = min(q.x for q in vs) > -0.06 and max(q.x for q in vs) < P.LINK + 0.08
    elif key in P.PARTS:
        ok = abs(lo) < 5e-3 and abs(hi - P.PARTS[key][0]) < 5e-3 and wide < R + P.PROTRUSION + 0.03
    else:
        ok = abs(lo) < 5e-3 and abs(hi - P.BOOSTER[key]) < 5e-3 and wide < P.RB_SKIRT + 0.06
    if not ok:
        PROBLEMS.append(f"{part.name}: z de {lo:.3f} a {hi:.3f}, raio {wide:.3f}")


def check_fit(part):
    PROBLEMS.extend(encaixe.report(part) + encaixe.loose_ends(part))


def check_all(parts, platform):
    """Os motores de cima no interestágio; os sólidos contra o núcleo, montados e se soltando; o foguete na plataforma; e os braços recolhendo."""
    Tr, Rz = Matrix.Translation, lambda a: Matrix.Rotation(math.radians(a), 4, "Z")
    items = transforms()
    core = GV.merged([x for x in items if not x[2].startswith("Booster") and x[2] != "Link"], parts)
    ctree = BVHTree.FromBMesh(core)

    def need(what, bad):
        if bad:
            PROBLEMS.append(f"{what}: {bad}")
    eng = GV.merged([x for x in items if x[0] == "Engine2"], parts)
    wall = GV.merged([x for x in items if x[0] == "Interstage"], parts)
    need("os motores de cima tocam no interestágio", GV.hits(eng, BVHTree.FromBMesh(wall), wall))
    for k, yaw in enumerate(P.BOOSTER_YAWS):
        side = GV.merged([x for x in items if x[2] == f"Booster_{k + 1}"], parts)
        out = Vector((math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), 0))
        for step in (0.0, 0.5, 1.5, 4.0) if k == 0 else (0.0,):         # ao se soltar, ele se afasta e cai para trás
            m = side.copy()
            m.transform(Tr(out * step - Vector((0, 0, step * 2))))
            need(f"sólido {k + 1} afastado {step} m, no núcleo", GV.hits(m, ctree, core))
            m.free()
        side.free()
    rocket = GV.merged([x for x in items if x[2] != "Link"], parts)
    tree = BVHTree.FromBMesh(rocket)
    still = PP.triangulated(platform[P.PAD].bm)
    need("a plataforma entra no foguete", GV.hits(still, tree, rocket, lambda q: abs(q.z - P.REST) < 0.03))        # as garras tocam as bordas de baixo
    soft = PP.triangulated(platform[P.ARM].bm)
    for sock, z in P.ARMS.items():
        for deg in range(0, -71, -5):
            m = soft.copy()
            m.transform(Tr((P.N3.hinge_x, 0, z)) @ Rz(deg))
            bad = GV.hits(m, tree, rocket)
            m.free()
            if bad:
                need(f"{sock} bate no foguete a {deg}°", bad)
                break
        PP.sweep_check(sock, platform[P.PAD], platform[P.ARM], (P.N3.hinge_x, 0.0, z), "Z", range(0, -71, -5), 1.3)
    for b in (core, eng, wall, rocket, still, soft):
        b.free()


# --- Revisão -----------------------------------------------------------------------------------------------------------------------------------------------

def put(objs, items, base=Matrix()):
    flip = Matrix.Diagonal((1, -1, 1, 1)) if K.FBX_MIRROR_Y else Matrix()
    out = []
    for name, m, *_ in items:
        o = bpy.data.objects.new("Vista_" + name, objs[name if name.startswith("SM_") else P.asset(name)].data)
        o.matrix_world = flip @ base @ m @ flip
        bpy.context.scene.collection.objects.link(o)
        out.append(o)
    return out


def arms(deg=0.0):
    return [(P.ARM, Matrix.Translation((P.N3.hinge_x, 0, z)) @ Matrix.Rotation(math.radians(deg), 4, "Z")) for z in P.ARMS.values()]


def explode(objs):
    lie = Matrix.Translation((0, 0, 17.0)) @ Matrix.Rotation(math.radians(-90), 4, "X")
    order = {n: k for k, n in enumerate(P.STACK)}
    items = []
    for name, m, group in transforms():
        if group.startswith("Booster") or group == "Link":
            yaw = P.BOOSTER_YAWS[int(group[-1]) - 1] if group != "Link" else math.degrees(math.atan2(m.translation.y, m.translation.x))
            d = Vector((math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), 0)) * (6.5 if group != "Link" else 1.8)
            z = m.translation.z - P.REST
            if group == "Link":
                d.z = 0.0 if z < 10 else 5.2
            else:
                d.z = 2.2 * round((z - 3.0) / 10.2) - (1.8 if name == "BoosterAft" else 0.0) if name != "BoosterNozzle" else -5.0
        else:
            d = Vector((0, 0, 2.6 * order[group] + 3.8 * (order[group] >= 4)))
            if name in P.ENGINES:
                d.z -= 3.2 if name == "Engine" else 0.2
        items.append((name, Matrix.Translation(d) @ m))
    return put(objs, items, lie)


def letting_go(objs):
    """Os quatro sólidos se afastando do núcleo, no alto."""
    out = []
    for name, m, group in transforms():
        if group == "Link":
            continue
        if group.startswith("Booster"):
            yaw = math.radians(P.BOOSTER_YAWS[int(group[-1]) - 1])
            o = Vector((math.cos(yaw), math.sin(yaw), 0))
            foot = o * P.BOOSTER_AT + Vector((0, 0, P.REST))
            tip = Matrix.Translation(o * 5.0 - Vector((0, 0, 9.0))) @ Matrix.Translation(foot) @ Matrix.Rotation(math.radians(9), 4, Vector((-o.y, o.x, 0))) @ Matrix.Translation(-foot)
            m = tip @ m
        out.append((name, m))
    return put(objs, out, Matrix.Translation((0, 0, 45.0)))


def opened(objs):
    """A carenagem se abrindo, com o 2º estágio."""
    out = []
    for name, m, group in transforms():
        if group in ("S2Lower", "S2Upper", "Unit", "Fairing"):
            if name.startswith("Fairing"):
                s = 1 if name.endswith("A") else -1
                h = Vector((0, s * R, m.translation.z))
                m = Matrix.Translation((0, s * 1.4, 0.8)) @ Matrix.Translation(h) @ Matrix.Rotation(math.radians(-s * 20), 4, "X") @ Matrix.Translation(-h) @ m
            out.append((name, m))
    return put(objs, out, Matrix.Translation((0, 0, -48.0)))


def review(objs):
    shoot = G.big_scene(objs)
    pad = [objs[P.PAD]]
    sets = {"plataforma": put(objs, transforms()) + put(objs, arms()) + pad, "mesa_vazia": put(objs, arms(-70)) + pad, "foguete": put(objs, transforms()), "explodido": explode(objs), "separacao": letting_go(objs), "abrindo": opened(objs)}
    alto = [x for x in transforms() if x[2] in ("S2Lower", "S2Upper")]
    sets["alto"] = put(objs, alto, Matrix.Translation((0, 0, 11.0 - P.REST - P.base("S2Lower"))))         # o 2º estágio visto por trás, sem o interestágio
    for g in sets.values():
        for o in g:
            o.hide_render = True
    if "--rascunho" in sys.argv:                # um quarto dos pontos e poucas amostras, para corrigir sem esperar
        bpy.context.scene.render.resolution_percentage, bpy.context.scene.cycles.samples = 100, 16
    only = next((a.split("=")[1].split(",") for a in sys.argv if a.startswith("--shots=")), [])
    shots = [("plataforma", (158.0, -66.0, 46.0), (-8.0, 0.0, 58.0), 29), ("foguete", (190.0, -20.0, 24.0), (0.0, 0.0, 55.0), 34), ("base", (27.0, -13.0, 5.0), (0.0, 0.0, 8.5), 26, 0.3), ("motores", (15.0, -7.5, 0.6), (0.0, 0.0, 2.8), 24, 0.1),
             ("mesa", (27.0, -20.0, 14.0), (0.0, 0.0, 5.0), 25, 0.1), ("mesa_vazia", (25.0, -17.0, 22.0), (0.0, 0.0, 1.0), 27, 0.1), ("pele", (27.0, -13.0, 27.0), (0.0, 0.0, 25.0), 30, 0.0), ("pontas", (36.0, -14.0, 56.0), (0.0, 0.0, 52.0), 30, 0.0),
             ("cabeca", (52.0, -24.0, 92.0), (0.0, 0.0, 91.0), 32, 0.0), ("bracos", (26.0, -32.0, 88.0), (-4.0, 0.0, 81.0), 28, 0.1), ("separacao", (170.0, -60.0, 60.0), (0.0, 0.0, 93.0), 34, 0.0), ("abrindo", (84.0, -14.0, 34.0), (0.0, 0.0, 37.0), 36),
             ("saia", (10.4, 0.0, 6.6), (4.2, 0.0, 5.6), 28, 0.1), ("fundo", (8.0, -0.6, 0.4), (1.0, 0.0, 3.0), 22, 0.1), ("mangueiras", (-9.4, 3.0, 6.4), (-4.2, 0.0, 5.4), 32, 0.1),
             ("tanque", (1.6, 11.6, 29.6), (0.3, 4.2, 28.8), 30, 0.1), ("cinturao", (1.0, 13.0, 52.5), (0.0, 4.2, 51.0), 28, 0.1), ("suporte", (6.0, 0.2, 48.9), (3.2, 3.0, 48.6), 34, 0.05), ("escotilha", (9.8, -1.6, 58.0), (4.2, 0.0, 57.3), 32, 0.1),
             ("jatos", (7.4, 7.6, 81.0), (2.7, 3.0, 80.2), 32, 0.1), ("carenagem", (1.5, 12.0, 87.4), (0.0, 4.2, 86.0), 30, 0.1), ("torre", (-10.6, -3.4, 91.4), (-4.2, 0.0, 90.0), 34, 0.1),
             ("solido", (13.0, 4.0, 4.4), (6.3, 5.4, 4.6), 26, 0.1), ("solido_ponta", (12.6, 3.4, 49.0), (6.1, 5.2, 48.0), 28, 0.1),
             ("traseira", (9.0, -5.0, 7.6), (0.0, 0.0, 12.0), 30, 0.1), ("computadores", (6.4, -3.6, 37.4), (1.7, -1.2, 34.6), 34, 0.1),
             ("explodido", (150.0, 58.0, 62.0), (0.0, 72.0, 12.0), 27)]
    use = {"base": "foguete", "motores": "foguete", "pele": "foguete", "pontas": "foguete", "cabeca": "foguete", "mesa": "plataforma", "bracos": "plataforma",
           **{k: "foguete" for k in ("saia", "fundo", "mangueiras", "tanque", "cinturao", "suporte", "escotilha", "jatos", "carenagem", "torre", "solido", "solido_ponta")}, "traseira": "alto", "computadores": "abrindo"}
    ground = bpy.data.objects["Ground"]
    for name, *view in shots:
        if only and name not in only:
            continue
        group = sets[use.get(name, name)]
        ground.location.z = -20.0 if objs[P.PAD] in group else 0.0
        for o in group:
            o.hide_render = False
        shoot(OUT / f"review_sucuri_{name}.png", *view)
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
        done(P.asset(n), part, P.sockets("Fairing" if n.startswith("Fairing") else n))
    for n, part in platform.items():
        done(n, part, {k: (p, 0.0) for k, p in P.pad_sockets().items()} if n == P.PAD else ())
    print(f"Sucuri: {P.REST + P.stack_z()[1]:.1f} m; sólidos até {P.REST + P.booster_z()[1]:.1f} m; {math.pi * (R - P.FAIRING_WALL - 0.15) ** 2 * P.FAIRING_CYL:.0f} m³ no trecho reto da carenagem")
    if PROBLEMS:
        print("Sucuri fora das medidas:\n  " + "\n  ".join(PROBLEMS))
        if "--force" not in args:
            raise SystemExit(1)
    if "--review" in args:
        review(objs)


if __name__ == "__main__":
    main()
