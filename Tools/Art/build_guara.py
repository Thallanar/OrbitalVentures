"""Gera as peças do Guará (SM_Guara_*) e a plataforma de nível 3 adaptada para ele (SM_LaunchPad_Guara, com os dois braços e a passarela), e exporta
um FBX por peça em Intermediate/Art/.

    blender -b -P Tools/Art/build_guara.py               # só os FBX
    blender -b -P Tools/Art/build_guara.py -- --review   # FBX e Intermediate/Art/Imagens/revisao/foguetes/guara/review_guara_*.png (--shots=a,b escolhe)

A plataforma é a do gerador do nível 3, com a mesa para um casco de 8,4 m e braços de comprimentos diferentes; a SM_LaunchPad_N3 não muda. Medidas em
guara_params.py; regras em docs/Arte/ContratoDeModelagem.md, seção Guará.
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
import build_rocket_parts as G  # noqa: E402
import build_support as SP  # noqa: E402
import build_tucano as T  # noqa: E402
import encaixe  # noqa: E402
import guara_params as P  # noqa: E402
import kestrel9_params as K  # noqa: E402
import launchpad_n3 as N3  # noqa: E402
import pad_props as PP  # noqa: E402
import rocket_props as D  # noqa: E402
from build_kestrel9 import export, offset_inward  # noqa: E402
from lab_props import solid_lathe  # noqa: E402

OUT = B.OUT
TAU = 2 * math.pi
SEG = 144
RED, BLACK, WHITE = "GlossRed", "GlossBlack", "GlossWhite"
PROBLEMS = []


# --- Casco ---------------------------------------------------------------------------------------------------------------------------------------

def rad(name, z):
    h, r0, r1 = P.PARTS[name]
    return r0 + (r1 - r0) * z / h


def polar(r, a, z):
    return (r * math.cos(a), r * math.sin(a), z)


def shell(name):
    """O raio do casco da peça, como função da altura, para as peças do rocket_props."""
    return lambda z: rad(name, z)


def studs(part, name, *zs, n=264, slot="Metal"):
    """Fileiras de rebites em volta da peça, menos sob o conduíte."""
    for z in zs:
        r = rad(name, z)
        D.stud_ring(part, shell(name), z, round(n * r / 4.2), 0.012, 0.007, slot, skip=lambda a: abs(math.remainder(a - CONDUIT, TAU)) * r < 0.30)


def tank_kit(part, name, slot, manholes=(), reliefs=()):
    """Os respiros do tanque, cada um com a válvula de alívio ao lado, e as tampas de inspeção: [(ângulo em graus, altura)]."""
    rf = shell(name)
    for d, z in P.VENTS.get(name, ()):
        D.vent(part, rf, math.radians(d), z, slot)
        D.relief(part, rf, math.radians(d) - 0.48 / rf(z), z)
    for d, z in reliefs:
        D.relief(part, rf, math.radians(d), z)
    for d, z in manholes:
        D.manhole(part, rf, math.radians(d), z, 0.32, slot)


def jets(part, name, slot):
    for d, z in P.JETS[name]:
        D.rcs(part, shell(name), math.radians(d), z, slot)


def doors(part, name, spots, w, h, slot):
    for d, z in spots:
        D.door(part, shell(name), math.radians(d), z, w, h, slot, "Metal", 0.06)


def hull(part, name, z0, z1, bands=(), slot=RED, pitch=2.4, plain=()):
    """A pele soldada em anéis, com o cordão entre eles, as costuras verticais e os rebites das cintas. `bands`: [(z0, z1, cor)];
    `plain`: [(z0, z1)] sem soldas, onde há longarinas ou pintura por cima."""
    rng = B.seeded("guara" + name)
    r = lambda z: rad(name, z)  # noqa: E731
    n = max(1, round((z1 - z0) / pitch))
    seams = [z for z in (z0 + (z1 - z0) * k / n for k in range(1, n)) if not any(a - 0.05 < z < b + 0.05 for a, b in plain)]
    cuts = sorted({z0, z1, *seams} | {c for a, b, _ in bands for c in (a, b)})
    for a, b in zip(cuts, cuts[1:]):
        if b - a > 1e-6:
            m = (a + b) / 2
            part.lathe([(r(a), a), (r(b), b)], next((s for x, y, s in bands if x <= m <= y), slot), SEG, panel=rng.random())
    marks = sorted({z0, *seams, z1} | {c for q in plain for c in q if z0 < c < z1})
    for z in seams:
        part.lathe([(r(z - 0.03), z - 0.03), (r(z) + 0.010, z - 0.012), (r(z) + 0.010, z + 0.012), (r(z + 0.03), z + 0.03)], "Metal", SEG)
    for j, (a, b) in enumerate(zip(marks, marks[1:])):
        for k in range(4):
            t = TAU * k / 4 + 0.5 * j + 0.3
            if abs(math.remainder(t - math.pi, TAU)) > 0.45 and not any(x < b - 1e-6 and y > a + 1e-6 for x, y, *_ in (*bands, *plain)):
                part.beam(polar(r(a) + 0.002, t, a + 0.04), polar(r(b) + 0.002, t, b - 0.04), 0.035, "Metal", height=0.012, up=(math.cos(t), math.sin(t), 0))


def stringers(part, name, z0, z1, n, slot, skip=(), holes=()):
    """As longarinas por fora, onde a estrutura leva carga fora dos tanques. `skip`: [(ângulo, meia largura)] sem longarina; `holes`: as peças que as
    interrompem, [(ângulo em graus, meia largura em m, z de baixo, z de cima)]."""
    for k in range(n):
        a = TAU * (k + 0.5) / n
        if any(abs(math.remainder(a - c, TAU)) < w for c, w in skip):
            continue
        spans = [(z0, z1)]
        for deg, w, lo, hi in holes:
            if abs(math.remainder(a - math.radians(deg), TAU)) * rad(name, (lo + hi) / 2) < w + 0.06:
                spans = [q for u, v in spans for q in (((u, v),) if hi <= u or lo >= v else ((u, lo), (hi, v)))]
        for u, v in spans:
            if v - u > 0.20:
                part.beam(polar(rad(name, u) + 0.025, a, u), polar(rad(name, v) + 0.025, a, v), 0.10, slot, height=0.07, up=(math.cos(a), math.sin(a), 0))


def hoop(part, name, z, slot="Metal", h=0.09, out=0.05):
    r = rad(name, z)
    part.lathe([(r - 0.01, z - h), (r + out, z - h * 0.7), (r + out, z + h * 0.7), (r - 0.01, z + h)], slot, SEG, smooth=False)


def checker(part, name, z0, rows=2, n=36, size=None):
    """A faixa fina de xadrez, que mostra nas câmeras se o foguete gira."""
    size = size or TAU * rad(name, z0) / n
    for j in range(rows):
        a, b = z0 + j * size, z0 + (j + 1) * size
        for k in range(n):
            part.lathe([(rad(name, a) + 0.004, a), (rad(name, b) + 0.004, b)], WHITE if (j + k) % 2 else BLACK, SEG, TAU * k / n, TAU * (k + 1) / n)
    return z0 + rows * size


CONDUIT = math.pi + 0.24        # ao lado de −X, fora do caminho dos braços
FREE = [(math.pi, 0.34)]        # o lado dos umbilicais


def conduit(part, name, z0, z1):
    """O conduíte, em trechos: emenda com o da peça vizinha quando chega perto do encaixe, e termina em rampa quando não."""
    D.raceway(part, lambda z: rad(name, z), CONDUIT, z0, z1, 0.42, P.PROTRUSION - 0.045, "Livery2", 1.9, z0 > 0.2, P.PARTS[name][0] - z1 > 0.07)


def lines(part, name, z0, z1, angles, q=0.05, slot="Metal", pitch=2.2):
    """Tubos finos que descem rentes ao casco, com as braçadeiras."""
    for a in angles:
        up = (math.cos(a), math.sin(a), 0)
        part.tube(polar(rad(name, z0) + q + 0.02, a, z0), polar(rad(name, z1) + q + 0.02, a, z1), q, slot, 16, caps=True)
        n = max(1, round((z1 - z0) / pitch))
        for k in range(n):
            z = z0 + (z1 - z0) * (k + 0.5) / n
            r = rad(name, z) + q
            part.beam(polar(r, a, z - 0.04), polar(r, a, z + 0.04), q * 2 + 0.12, "Metal", height=q * 2 + 0.045, up=up)


def shoes(part, name, z, angles):
    """A carenagem em que um tubo entra no casco."""
    for a in angles:
        up = (math.cos(a), math.sin(a), 0)
        part.beam(polar(rad(name, z) + 0.045, a, z - 0.22), polar(rad(name, z) + 0.045, a, z + 0.16), 0.32, "Metal", height=0.19, up=up)          # cobre o cano, que antes furava a tampa por 1 cm
        for s in (-1, 1):
            for dz in (-0.15, 0.09):
                b = a + s * 0.11 / rad(name, z)
                part.tube(polar(rad(name, z) + 0.135, b, z + dz), polar(rad(name, z) + 0.152, b, z + dz), 0.022, "Dark", 6, caps=True, smooth=False)


def port(part, r, z, w=1.5, h=1.5):
    """A placa onde encosta um braço da torre, em −X: dois engates grandes, dois menores e os conectores."""
    if w < 1.15:                                # num casco fino, a placa é estreita, para não passar por cima do conduíte: os engates ficam em coluna
        D.umbilical(part, lambda q: r, math.pi, z, w - 0.07, h - 0.07, [(0.0, 0.44, 0.17, "Livery"), (0.0, -0.06, 0.17, "Accent")], [(y, dz, 0.045) for y in (-0.18, 0.0, 0.18) for dz in (-0.42, -0.57)], face=0.05)
        return
    D.umbilical(part, lambda q: r, math.pi, z, w - 0.07, h - 0.07, [(y, dz, q, "Livery" if y < 0 else "Accent") for y in (-0.32, 0.32) for dz, q in ((-0.22, 0.17), (0.30, 0.10))],
                [(y, dz, 0.045) for y in (-0.06, 0.06) for dz in (-0.35, -0.10, 0.15)], face=0.05)


def tail_plate(part, r):
    """A placa da saia, de frente para o mastro da cauda da plataforma de nível 3: um engate para cada mangueira dele."""
    D.umbilical(part, lambda q: r, math.pi, 2.2, 1.36, 2.3, [(0.36, 0.80, 0.19, "Accent"), (-0.36, 0.80, 0.19, "Livery"), (0.36, -0.50, 0.105, "Accent"), (-0.36, -0.50, 0.105, "Livery"), (0.0, -0.70, 0.085, "Accent")],
                [(y, 0.15, 0.05) for y in (-0.36, -0.18, 0.0, 0.18, 0.36)], face=0.05)


def pods(part, name, z, n, length, q, turn=0.5, slot=BLACK):
    """Os motores pequenos da separação, cada um na sua carenagem em gota, rente ao casco."""
    for k in range(n):
        a = TAU * (k + turn) / n
        if abs(math.remainder(a - math.pi, TAU)) < 0.40:
            continue
        r = rad(name, z - length / 2) - q + 0.13
        part.sweep([polar(rad(name, z - length / 2 + length * f) - q + 0.13, a, z - length / 2 + length * f) for f in (0.0, 0.10, 0.75, 0.90, 1.0)], [q * 0.92, q, q, q * 0.62, 0.01], slot, sides=24)
        part.tube(polar(r, a, z - length / 2 - 0.02), polar(r, a, z - length / 2 + 0.01), q * 0.92, "Metal", 24, caps=True)
        part.tube(polar(r, a, z - length / 2 - 0.035), polar(r, a, z - length / 2 - 0.015), q * 0.6, "Dark", 24, caps=True)


def boots(part, spots, z, r):
    """A manta sanfonada em volta de cada motor."""
    for x, y in spots:
        prof = [(r * 1.25, z)] + [(r * (1.0 - 0.10 * (j % 2)), z - 0.01 - 0.045 * j) for j in range(6)] + [(r * 0.45, z - 0.24)]
        part.lathe(prof[::-1], "Foil", 36, offset=(x, y))


def stage_base(part, name, gimbal, spots, deck):
    """O fundo de um estágio de cima, visto quando o interestágio cai: a parede, a manta, a estrutura que leva o empuxo e as garrafas de gás."""
    r = P.PARTS[name][1]
    ri = r - 0.055 * r / G.RR
    part.lathe([(ri, deck), (ri, 0.0)], "Dark", SEG)
    part.lathe([(0.0, deck + 0.05), (ri, deck)], "Foil", SEG)
    for x, y in spots:
        part.lathe([(0.0, gimbal + 0.005), (0.24, gimbal + 0.01)], "Metal", 40, offset=(x, y))
        part.lathe([(0.24, gimbal + 0.01), (0.62, deck + 0.02)], "Metal", 40, offset=(x, y))
    if len(spots) > 1:
        for x, y in spots[1:]:                  # a cruz entre os motores
            part.beam((x * 0.14, y * 0.14, deck - 0.12), (x * 1.42, y * 1.42, deck - 0.12), 0.24, "Metal", height=0.26)
    n = 8
    for k in range(n):
        a = TAU * (k + (0.0 if len(spots) > 1 else 0.5)) / n
        if len(spots) > 1 and k % 2:
            continue
        c = Vector(polar(ri - 0.46, a, deck - 0.46))
        D.bottle(part, c, 0.36, slot="Accent" if k % 4 else BLACK)              # presa por um berço no fundo, com o cano até ele: antes, ficava 6 cm no ar
        part.lathe([(0.27, deck + 0.03), (0.27, deck - 0.46 + 0.22)], "Metal", 32, offset=c[:2])
        f = Vector((math.cos(a), math.sin(a), 0))
        D.pipe(part, [c - f * 0.355 - Vector((0, 0, 0.05)), c - f * 0.60 - Vector((0, 0, 0.05)), Vector((c.x, c.y, deck + 0.01)) - f * 0.60], 0.028)


def ends(part, name, low=True, top=True, low_dome=0.1, top_dome=0.1):
    """Os encaixes de baixo e de cima; devolve as alturas em que a pele começa e termina."""
    h, r0, r1 = P.PARTS[name]
    G.SEG, before = SEG, G.SEG                  # as mesmas divisões da pele: com menos, a borda do anel ficava denteada
    if low:
        T.lay(part, r0, 0.0, lambda k: G.joint(part, 0.0, -1, low_dome))
    if top:
        T.lay(part, r1, h, lambda k: G.joint(part, 0.0, 1, top_dome))
    G.SEG = before
    return T.ends_edge(r0) if low else 0.0, h - (T.ends_edge(r1) if top else 0.0)


def cone_edges(part, name, e0, e1):
    """Num cone, a cinta reta do encaixe deixa um degrau pequeno: um anel o fecha."""
    h, r0, r1 = P.PARTS[name]
    part.lathe([(r0, e0), (rad(name, e0), e0 + 0.001)], "Metal", SEG)
    part.lathe([(rad(name, e1), e1 - 0.001), (r1, e1)], "Metal", SEG)


# --- 1º estágio -------------------------------------------------------------------------------------------------------------------------------------

def s1_tail(part):
    name, (H, r, _) = "S1Tail", P.PARTS["S1Tail"]
    _, e1 = ends(part, name, low=False)
    hull(part, name, 0.25, e1, [(0.25, 0.62, "Metal"), (4.95, 5.07, WHITE)], plain=[(0.62, 4.95)])
    part.lathe([(r - 0.30, 0.0), (r, 0.0)], "Metal", SEG)
    part.lathe([(r, 0.0), (r, 0.25)], "Metal", SEG)
    part.lathe([(r - 0.30, P.PLATE_Z), (r - 0.30, 0.0)], "Dark", SEG)
    D.engine_plate(part, P.spots(1), r - 0.30, P.PLATE_Z, P.GIMBAL1, P.WELL_R, (0.42, 0.54), [(TAU * (k + 0.5) / 6, 2.0, r - 0.33) for k in range(6)], SEG)
    fins = [(math.radians(a), 0.16) for a in P.FIN_YAWS]
    low = [(d, 2.45) for d in (0.0, 90.0, 270.0)]
    holes = [(d, 0.23, 0.0, 1.30) for d in P.CLAMPS] + [(d, 0.37, 1.90, 3.00) for d, _ in low]
    stringers(part, name, 0.79, 4.77, 96, RED, FREE + fins, holes)
    hoop(part, name, 0.70)
    hoop(part, name, 4.86)
    for d in P.CLAMPS:
        D.holddown(part, shell(name), math.radians(d), 0.05, 1.10, 0.46, 0.110)
    doors(part, name, low, 0.62, 0.95, RED)
    doors(part, name, [(d, 5.38) for d in (15.0, 345.0, 75.0, 105.0, 255.0, 285.0)], 0.62, 0.44, RED)
    studs(part, name, 0.34, 0.52, 5.69)
    for a, _ in fins:                           # a chapa em que a aleta parafusa
        part.box(polar(r + 0.004, a, 3.15), (0.05, 0.95, 4.70), "Metal", rotation_z=a)
        for s in (-1, 1):
            for k in range(12):
                b = a + s * 0.40 / r
                part.tube(polar(r + 0.02, b, 1.0 + k * 0.39), polar(r + 0.055, b, 1.0 + k * 0.39), 0.04, "Dark", 6, caps=True, smooth=False)
    tail_plate(part, r)
    conduit(part, name, 0.6, H)


LOX_LINES = [TAU * k / 4 + 0.22 for k in (0, 1, 3)]


def s1_fuel(part):
    name, (H, r, _) = "S1Fuel", P.PARTS["S1Fuel"]
    e0, e1 = ends(part, name)
    hull(part, name, e0, e1, [(7.30, 7.42, WHITE)], plain=[(7.55, e1)])
    stringers(part, name, 7.75, H - 0.45, 96, RED, FREE)        # o trecho entre os tanques
    hoop(part, name, 7.65)
    hoop(part, name, H - 0.38)
    lines(part, name, 0.75, H, LOX_LINES)
    shoes(part, name, 0.75, LOX_LINES)
    doors(part, name, [(d, 6.6) for d in (30.0, 120.0, 240.0, 310.0)], 0.70, 0.60, RED)
    tank_kit(part, name, RED, [(65.0, 1.60), (245.0, 1.60)], [(82.0, 6.6), (262.0, 6.6)])
    studs(part, name, 0.38, H - 0.27)
    conduit(part, name, 0.0, H)


def s1_lox(part):
    name, (H, r, _) = "S1Lox", P.PARTS["S1Lox"]
    e0, e1 = ends(part, name)
    hull(part, name, e0, e1, [(10.8, 11.0, WHITE), (11.0, 15.2, "Livery"), (15.2, 15.4, WHITE)])
    lines(part, name, 0.0, H - 0.8, LOX_LINES)
    shoes(part, name, H - 0.8, LOX_LINES)
    tank_kit(part, name, RED, [(60.0, 1.40), (240.0, 1.40)])
    for d in (330.0, 150.0):
        D.camera(part, shell(name), math.radians(d), 17.60, RED)
    studs(part, name, 0.38, H - 0.38)
    conduit(part, name, 0.0, H)


def interstage(part, name, slot_n, pod, pod_slot=RED, holes=()):
    """O cone (ou o cilindro) preto entre dois estágios: longarinas, a faixa de xadrez, as carenagens dos motores de separação e, por dentro, a estrutura à vista."""
    H, r0, r1 = P.PARTS[name]
    T.lay(part, r0, 0.0, lambda k: G.joint(part, 0.0, -1, 0.1))
    e0 = T.ends_edge(r0)
    hull(part, name, e0, H - 0.22, (), BLACK, 1.4, [(e0, H - 0.22)])
    part.lathe([(r0, e0), (rad(name, e0), e0 + 0.001)], "Metal", SEG)
    part.lathe([(rad(name, H - 0.22), H - 0.221), (r1, H - 0.20)], "Metal", SEG)
    part.lathe([(r1, H - 0.20), (r1, H)], "Metal", SEG)
    zc = checker(part, name, 0.42, 2, slot_n) if slot_n else 0.42        # sem número, sem xadrez
    stringers(part, name, zc + 0.15, H - 0.35, 72, BLACK, FREE, [*holes, *((45.0 * (k + 0.5), 0.17, zc + 1.12 - pod / 2, zc + 1.20 + pod / 2) for k in range(8))])       # e nas carenagens dos motores de separação
    hoop(part, name, zc + 0.08)
    hoop(part, name, H - 0.28)
    ri = lambda z: (r0 - 0.06) + (r1 - r0) * z / H  # noqa: E731
    part.lathe([(r1, H), (ri(H), H)], "Metal", SEG)
    part.lathe([(ri(H), H), (ri(0.05), 0.05)], "Dark", SEG)
    top = 0.75
    part.lathe([(ri(0.05) * math.cos(t), 0.05 + top * math.sin(t)) for t in (math.pi / 2 * k / 18 for k in range(19))], "Metal", SEG)       # o domo do tanque de baixo
    for k in range(48):
        a = TAU * (k + 0.5) / 48
        part.beam(polar(ri(0.5) - 0.04, a, 0.5), polar(ri(H - 0.05) - 0.04, a, H - 0.05), 0.06, "Metal", height=0.09, up=(math.cos(a), math.sin(a), 0))
    for k in range(1, 4):
        z = H * k / 4
        part.lathe([(ri(z) - 0.002, z + 0.05), (ri(z) - 0.13, z + 0.05), (ri(z) - 0.13, z - 0.05), (ri(z) - 0.002, z - 0.05)], "Metal", SEG, smooth=False)
    for k in range(8):                          # os empurradores
        a = TAU * (k + 0.5) / 8
        part.tube(polar(ri(H) - 0.20, a, H - 0.95), polar(ri(H) - 0.20, a, H - 0.01), 0.065, "GlossSilver", 20, caps=True)
        x0, x1 = ri(H) - 0.24, ri(H - 0.90) + 0.01      # a braçadeira vai até a parede, que no cone fica mais longe embaixo
        part.box(polar((x0 + x1) / 2, a, H - 0.90), (x1 - x0, 0.22, 0.10), "Metal", rotation_z=a)
    pods(part, name, zc + 1.15, 8, pod, 0.17, 0.5, pod_slot)
    conduit(part, name, 0.03, H - 0.05)


# --- 2º e 3º estágios ---------------------------------------------------------------------------------------------------------------------------------

def inter(part, name, n, pod, z, w, h):
    """Um interestágio do Guará, com a escotilha dos técnicos em +X, duas câmeras que olham para baixo e os rebites."""
    top = P.PARTS[name][0]
    interstage(part, name, n, pod, RED, ((0.0, w / 2 + 0.44, z - h / 2 - 0.25, z + h / 2 + 0.25), (90.0, 0.17, z + 0.18, z + 0.62), (270.0, 0.17, z + 0.18, z + 0.62)))
    D.hatch(part, shell(name), 0.0, z, w, h, BLACK)
    for d in (90.0, 270.0):
        D.camera(part, shell(name), math.radians(d), z + 0.40, BLACK)
    studs(part, name, 0.33, top - 0.11)


def port_z(sock, name):
    return P.ARMS[sock] - P.REST - P.base(name)


def s2_lox(part):
    name, (H, r, _) = "S2Lox", P.PARTS["S2Lox"]
    e0, e1 = ends(part, name, low_dome=None)
    hull(part, name, e0, e1, [(6.45, 6.57, WHITE)], plain=[(e0, 1.92)])
    stringers(part, name, 0.55, 1.75, 84, RED, FREE)
    hoop(part, name, 0.48)
    hoop(part, name, 1.82)
    stage_base(part, name, P.GIMBAL2, P.spots(2), 1.10)
    pods(part, name, 3.3, 4, 1.9, 0.20, 0.5)
    lines(part, name, 2.3, H, LOX_LINES, 0.045)
    shoes(part, name, 2.3, LOX_LINES)
    doors(part, name, [(d, 5.85) for d in (30.0, 120.0, 240.0, 310.0)], 0.70, 0.55, RED)
    tank_kit(part, name, RED)
    studs(part, name, 0.33, H - 0.30)
    conduit(part, name, 0.0, H)


def s2_fuel(part):
    name, (H, r, _) = "S2Fuel", P.PARTS["S2Fuel"]
    e0, e1 = ends(part, name)
    z = port_z("Arm_S2", name)
    hull(part, name, e0, e1, [(5.0, 5.15, WHITE), (5.15, 8.60, "Livery"), (8.60, 8.75, WHITE)])
    port(part, r, z, 1.20, 1.5)
    lines(part, name, 0.0, H - 0.9, LOX_LINES, 0.045)
    shoes(part, name, H - 0.9, LOX_LINES)
    tank_kit(part, name, RED, [(60.0, 1.30), (240.0, 1.30)])
    jets(part, name, RED)
    studs(part, name, 0.33, H - 0.33)
    conduit(part, name, 0.0, H)


def s3(part):
    name, (H, r, _) = "S3", P.PARTS["S3"]
    e0, e1 = ends(part, name, low_dome=None)
    z = port_z("Arm_Fairing", name)
    hull(part, name, e0, e1, [(8.90, 9.02, WHITE), (9.02, 11.20, "Livery"), (11.20, 11.32, WHITE)], pitch=2.0, plain=[(e0, 1.52)])
    stringers(part, name, 0.45, 1.35, 64, RED, FREE)
    hoop(part, name, 0.38)
    hoop(part, name, 1.42)
    stage_base(part, name, P.GIMBAL3, P.spots(3), 0.95)
    port(part, r, z, 0.78, 1.5)
    jets(part, name, BLACK)                     # os que apontam o estágio na espera em órbita
    lines(part, name, 1.85, H - 0.7, LOX_LINES, 0.04)
    shoes(part, name, 1.85, LOX_LINES)
    shoes(part, name, H - 0.7, LOX_LINES)
    doors(part, name, [(d, 7.25) for d in (32.0, 122.0, 232.0, 322.0)], 0.60, 0.55, RED)
    tank_kit(part, name, RED)
    studs(part, name, 0.30, H - 0.30)
    conduit(part, name, 0.0, H)


def unit(part):
    """O anel dos computadores, preto, com o suporte da carga embutido no topo."""
    name, (H, r, _) = "Unit", P.PARTS["Unit"]
    e0, e1 = ends(part, name, top_dome=None)
    hull(part, name, e0, e1, [(e0, 0.34, WHITE), (1.10, e1, WHITE)], BLACK)
    ri, deck = r - 0.055 * r / G.RR, H - 0.75
    part.lathe([(ri, H), (ri, deck)], "Dark", SEG)
    part.lathe([(ri, deck), (0.0, deck)], "Foil", SEG)
    solid_lathe(part, [(1.60, deck), (1.30, H - 0.10), (1.40, H - 0.10), (1.40, H - 0.02), (1.20, H - 0.02), (1.20, deck + 0.05), (0.0, deck + 0.05)], "Metal", 96)
    for k in range(12):
        a = TAU * (k + 0.5) / 12
        part.box(polar(2.02, a, deck + 0.17), (0.30, 0.62, 0.34), ("Body", "Accent", "Livery2")[k % 3], rotation_z=a)
        part.box(polar(1.86, a, deck + 0.22), (0.03, 0.30, 0.10), "Dark", rotation_z=a)
        D.cable(part, 2.02, TAU * k / 12, math.pi / 12 - math.atan(0.31 / 2.02), deck)
    studs(part, name, 0.08, H - 0.08)
    for k in range(8):                          # as antenas
        a = TAU * (k + 0.5) / 8
        if abs(math.remainder(a - CONDUIT, TAU)) > 0.20:
            D.patch(part, shell(name), a, 0.72, 0.36)
    conduit(part, name, 0.0, H - 0.1)


# --- As duas cabeças ----------------------------------------------------------------------------------------------------------------------------------

def ship_adapter(part):
    """O adaptador que envolve a nave por baixo: quatro painéis que se abrem em pétalas, com as dobradiças e as linhas de corte."""
    name, (H, r, _) = "ShipAdapter", P.PARTS["ShipAdapter"]
    e0, e1 = ends(part, name, low_dome=None, top_dome=None)
    hull(part, name, e0, e1, [(0.55, 0.67, RED), (H - 0.75, H - 0.63, RED)], WHITE, 9.0)
    ri = r - 0.055 * r / G.RR                   # por dentro: a parede com as cavernas e o anel em que a nave apoia
    part.lathe([(ri, H), (ri, 0.12)], "Livery2", SEG)
    part.lathe([(ri, 0.12), (0.0, 0.12)], "Foil", SEG)
    for z in (0.30, 3.0, H - 0.25):             # a de baixo fica sob os painéis dobrados da nave
        part.lathe([(ri, z + 0.05), (ri - 0.05, z + 0.05), (ri - 0.05, z - 0.05), (ri, z - 0.05)], "Metal", SEG, smooth=False)
    zs = P.SHIP_Z
    solid_lathe(part, [(1.84, zs - 0.10), (2.02, zs - 0.10), (2.02, zs), (1.84, zs), (1.84, zs - 0.10)], "Metal", SEG)
    for k in range(24):                         # os tirantes, menos onde ficam os painéis dobrados da nave
        a = TAU * (k + 0.5) / 24
        if min(abs(math.remainder(a - s * math.pi / 2, TAU)) for s in (-1, 1)) > 0.36:
            for q in (-1, 1):
                part.beam(polar(1.94, a, zs - 0.06), polar(ri - 0.02, a + q * 0.12, zs - 0.95), 0.06, "Metal")
    for k in range(4):
        a = TAU * (k + 0.5) / 4
        up = (math.cos(a), math.sin(a), 0)
        part.beam(polar(r + 0.01, a, 0.75), polar(r + 0.01, a, H - 0.82), 0.14, "Dark", height=0.04, up=up)
        for j in range(16):
            z = 0.95 + j * (H - 1.95) / 15
            for s in (-1, 1):
                b = a + s * 0.12 / r
                part.tube(polar(r, b, z), polar(r + 0.022, b, z), 0.022, "Metal", 6, caps=True, smooth=False)
        a = TAU * k / 4
        if k != 2:
            for s in (-0.6, 0.0, 0.6):
                b = a + s / r
                part.box(polar(r + 0.03, b, 0.72), (0.09, 0.30, 0.26), "Metal", rotation_z=b)
            w = 1.15 / r                        # o painel da empresa, seguindo a curva
            D.pad(part, shell(name), a, 2.35, 2 * w * r, 1.32, 0.012, RED, 0.02, cols=24)           # antes, a pintura pairava a 2 cm do casco
            D.pad(part, shell(name), a, 2.35, 2 * w * r, 1.20, 0.014, "Livery", 0.02, cols=24)
    for z in (1.6, 3.1):
        hoop(part, name, z, WHITE, 0.05, 0.02)
    studs(part, name, 0.30, H - 0.30)
    conduit(part, name, 0.0, H - 0.9)


def escape_cover(part):
    """A capa que protege a nave na subida: cone escarlate, com a escotilha da passarela, as janelas e os pés da torre."""
    name, (H, r, rt) = "EscapeCover", P.PARTS["EscapeCover"]
    T.lay(part, r, 0.0, lambda k: G.joint(part, 0.0, -1))
    e0 = T.ends_edge(r)
    hull(part, name, e0, H - 0.12, [(3.70, 3.80, WHITE), (3.80, H - 0.12, BLACK)], pitch=1.3)
    part.lathe([(r, e0), (rad(name, e0), e0 + 0.001)], "Metal", SEG)
    part.lathe([(rad(name, H - 0.12), H - 0.12), (rt, H - 0.10), (rt, H)], "Metal", 72, smooth=False)
    part.lathe([(rt, H), (0.0, H)], "Metal", 72)
    ri = r - 0.055 * r / G.RR                   # por dentro, vista quando a torre a leva embora
    part.lathe([(0.0, H - 0.4), (0.30, H - 0.4), (ri, 0.0)], "Livery2", SEG)
    for k in range(16):
        a = TAU * k / 16
        part.beam(polar(ri - 0.01, a, 0.08), polar(0.42, a, H - 0.62), 0.06, "Metal", height=0.03)
    z = P.CREW_HATCH                            # a escotilha, num batente vertical em que o fole da passarela encosta
    x = P.SILL_X
    zb, zt, w = z - 1.02, z + 1.02, 0.82
    side = lambda q: math.sqrt(max(rad(name, q) ** 2 - w * w, 0.0)) - 0.06  # noqa: E731
    for s in (-1, 1):
        part.quad([(-side(zb), s * w, zb), (-x, s * w, zb), (-x, s * w, zt), (-side(zt), s * w, zt)], RED, normal=(0, s, 0))
    part.quad([(-side(zt), -w, zt), (-x, -w, zt), (-x, w, zt), (-side(zt), w, zt)], RED, normal=(0, 0, 1))
    if x > side(zb):
        part.quad([(-side(zb), -w, zb), (-x, -w, zb), (-x, w, zb), (-side(zb), w, zb)], RED, normal=(0, 0, -1))
    part.quad([(-x, -w, zb), (-x, w, zb), (-x, w, zt), (-x, -w, zt)], "Metal", normal=(-1, 0, 0))
    for s in (-1, 1):                           # a moldura branca do batente e os reforços dos lados
        part.box((-(x - 0.03), s * (w - 0.05), z), (0.10, 0.14, 2.06), WHITE)
        part.box((-(x - 0.03), 0, z + s * 0.97), (0.10, 1.66, 0.12), WHITE)
        for dz in (-0.55, 0.05, 0.65):
            part.box((-(side(z + dz) + x) / 2, s * (w + 0.012), z + dz), (x - side(z + dz) - 0.10, 0.03, 0.06), "Metal")
    part.box((-(x + 0.02), 0, z), (0.05, 1.36, 1.80), "Accent")
    part.box((-(x + 0.045), 0, z), (0.05, 1.14, 1.58), WHITE)
    part.tube((-(x + 0.065), 0, z + 0.30), (-(x + 0.085), 0, z + 0.30), 0.19, "Metal", 32, caps=True)
    part.tube((-(x + 0.080), 0, z + 0.30), (-(x + 0.092), 0, z + 0.30), 0.145, "Glass", 32, caps=True)
    part.box((-(x + 0.075), 0.36, z - 0.15), (0.04, 0.06, 0.34), "Metal")
    for dz in (-0.55, 0.55):                    # as dobradiças, de um lado, e os fechos, do outro
        part.box((-(x + 0.060), -0.60, z + dz), (0.035, 0.20, 0.13), "Metal")
        part.tube((-(x + 0.080), -0.60, z + dz - 0.10), (-(x + 0.080), -0.60, z + dz + 0.10), 0.018, "GlossSilver", 14, caps=True)
        part.box((-(x + 0.058), 0.59, z + dz), (0.030, 0.13, 0.06), "Metal")
    studs(part, name, 0.55, n=200)
    slope = (rt - r) / H
    for a in (0.0, 0.42, -0.42, math.pi / 2, -math.pi / 2):     # as janelas
        zz = 2.55
        nrm = Vector((math.cos(a), math.sin(a), -slope)).normalized()
        m = Matrix.Translation(polar(rad(name, zz), a, zz)) @ nrm.to_track_quat("Z", "Y").to_matrix().to_4x4()
        part.transformed(m, lambda: (solid_lathe(part, [(0.25, -0.10), (0.25, 0.03), (0.20, 0.04), (0.20, 0.02), (0.0, 0.02)][:4], "Metal", 36), part.lathe([(0.20, 0.022), (0.0, 0.028)], "Glass", 36)))
    for k in range(8):                          # os parafusos que soltam a capa
        a = TAU * (k + 0.5) / 8
        part.box(polar(r - 0.02, a, 0.30), (0.12, 0.22, 0.28), "Metal", rotation_z=a)


def escape_tower(part):
    """A torre de escape: a treliça, o motor com os quatro bocais virados para fora, o motor que a joga longe e a ponta em bico."""
    name, (H, r, _) = "EscapeTower", P.PARTS["EscapeTower"]
    part.lathe([(0.0, 0.0), (r, 0.0)][::-1], "Metal", 72)
    part.lathe([(r, 0.0), (r, 0.10), (0.34, 0.16), (0.0, 0.16)], "Metal", 72, smooth=False)
    SP.lattice(part, (0, 0, 0.12), (0, 0, 3.5), 0.66, 0.075, 5, BLACK, 0.50)
    part.tube((0.0, 0.0, 0.16), (0.0, 0.0, 3.5), 0.05, "Metal", 14)
    q = 0.40
    part.lathe([(0.0, 3.42), (0.10, 3.42), (0.34, 3.46), (q, 3.62)], "Metal", 64)        # fechado no meio, onde o tubo da treliça chega
    for a, b, s in ((3.62, 4.35, BLACK), (4.35, 4.47, WHITE), (4.47, 7.60, RED), (7.60, 7.72, WHITE), (7.72, 9.00, BLACK)):
        part.lathe([(q, a), (q, b)], s, 64)
    for z in (5.2, 6.4, 8.35):
        part.lathe([(q, z - 0.05), (q + 0.02, z - 0.035), (q + 0.02, z + 0.035), (q, z + 0.05)], "Metal", 64)
    for k in range(4):                          # os bocais do escape, que jogam a chama para fora da capa
        a = TAU * (k + 0.5) / 4
        d = Vector((math.cos(a) * 0.62, math.sin(a) * 0.62, -0.78)).normalized()
        m = Matrix.Translation(polar(q - 0.04, a, 4.02)) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4()
        prof = artlib.bell(0.085, 0.24, 0.10, 0.72, 14)
        part.transformed(m, lambda: (part.lathe([(0.14, -0.05), (0.14, 0.06), (0.085, 0.10)], "Metal", 32), part.lathe(prof, "Nozzle", 36), part.lathe([(x * 0.95, z) for x, z in prof][::-1], "Dark", 36)))
    for k in range(8):                          # os jatinhos que viram a nave depois do escape
        a = TAU * k / 8
        part.tube(polar(q - 0.02, a, 8.72), polar(q + 0.05, a, 8.72), 0.055, "Metal", 18, caps=True)
        part.tube(polar(q + 0.04, a, 8.72), polar(q + 0.055, a, 8.72), 0.035, "Dark", 16, caps=True)
    curve = [(q * (1 - f) ** 0.72 * (1.0 - 0.45 * math.sin(math.pi * f) * f) if f < 1 else 0.0, 9.00 + (H - 9.00) * f) for f in (k / 28 for k in range(29))]
    part.lathe(curve[:20], BLACK, 64)
    part.lathe(curve[19:], "Metal", 64)


PAINT = SimpleNamespace(door=RED, door_z=3.05, bands=((0.2, 2.0, RED), (2.0, 2.12, WHITE), (2.12, 5.4, RED), (5.4, 5.55, WHITE), (5.55, 8.6, "Livery"), (8.6, 8.75, WHITE), (8.75, P.FAIRING_CYL, RED)), hoops=(2.9, 4.4, 9.8, 11.2),
                        tip=((0.50, RED), (0.53, WHITE), (1.0, BLACK)), tip_r=0.22)


def fairing(half, paint=PAINT):
    """A carenagem da carga: escarlate, com a ponta preta. `paint`: as faixas do trecho reto, os anéis e as cores da ogiva, até que fração dela."""
    H, r, _ = P.PARTS["Fairing"]
    w, z0 = P.FAIRING_WALL, P.FAIRING_CYL
    part = artlib.Part(P.asset(f"Fairing_{half}"))
    t0, t1 = (0.0, math.pi) if half == "A" else (math.pi, TAU)
    curve = artlib.ogive(r, z0, H - z0, paint.tip_r)
    outer = [(r, 0.0), (r, 0.2)] + curve
    inner = offset_inward(outer, w)
    inner[0] = (r - w, 0.0)
    part.lathe(outer[:2], "Metal", SEG, t0, t1)
    for a, b, s in paint.bands:
        part.lathe([(r, a), (r, b)], s, SEG, t0, t1)
    at = lambda f: next(k for k, (_, z) in enumerate(curve) if z > z0 + (H - z0) * f)  # noqa: E731
    a = 0
    for f, s in paint.tip:
        b = at(f) if f < 1 else len(curve) - 1
        part.lathe(curve[a:b + 1], s, SEG, t0, t1)
        a = b
    for z in paint.hoops:
        part.lathe([(r, z - 0.03), (r + 0.008, z - 0.012), (r + 0.008, z + 0.012), (r, z + 0.03)], "Metal", SEG, t0, t1)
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
    q = r - w
    n = int((z0 - 0.3) / 1.02) + 1
    for k in range(n):                          # as cavernas e as mantas de som, por dentro
        z = 0.4 + k * 1.02
        part.lathe([(q, z + 0.04), (q - 0.06, z + 0.04), (q - 0.06, z - 0.04), (q, z - 0.04)], "Metal", SEG, t0 + 0.02, t1 - 0.02, smooth=False)
        if k < n - 1:
            D.quilt(part, lambda h: q, t0 + 0.05, t1 - 0.05, z + 0.07, z + 0.95, 9, 1, B.seeded(f"forro{half}{k}"), 0.024, "Body")
    for k in range(6):                          # as saídas de ar, que deixam a pressão escapar na subida
        a = t0 + (t1 - t0) * (k + 0.5) / 6
        part.tube(polar(r - 0.01, a, 1.1), polar(r + 0.012, a, 1.1), 0.14, "Metal", 28, caps=True)
        part.tube(polar(r + 0.010, a, 1.1), polar(r + 0.016, a, 1.1), 0.11, "Dark", 24, caps=True)
    pts = sorted((z, x) for x, z in outer)

    def ro(z):
        for (za, ra), (zb, rb) in zip(pts, pts[1:]):
            if za <= z <= zb and zb > za:
                return ra + (rb - ra) * (z - za) / (zb - za)
        return pts[0][1] if z < pts[0][0] else pts[-1][1]
    arm = P.ARMS["Arm_Fairing"] - P.REST - P.base("Fairing") if "Fairing" in getattr(P, "STACK", ()) else -9.0       # a carenagem do Guará é uma peça à parte
    for edge, way in ((t0, 1), (t0 + math.pi, -1)):         # as cintas da emenda, com os fechos, e a ligação com o braço da torre
        tower = math.cos(edge) < 0 and arm > 0
        D.fairing_seam(part, ro, edge, way, H - 1.8, [z for z in (0.9 + 1.3 * j for j in range(int((H - 3.5) / 1.3))) if not (tower and abs(z - arm) < 0.95)], 90)
        if tower:
            one = half == "A"
            D.umbilical(part, ro, edge + way * 0.40 / r, arm, 0.52, 1.10, [(0.0, 0.18, 0.165 if one else 0.095, "Livery" if one else "Accent")],
                        [(x, y, 0.045) for x in (-0.13, 0.0, 0.13) for y in ((-0.26, -0.38) if one else (-0.05, -0.20, -0.35))], face=0.045)
    for z in (0.06, 0.15):
        D.stud_ring(part, ro, z, 120, 0.012, 0.007, "Dark", t0=t0 + 0.03, t1=t1 - 0.03)
    zd = getattr(paint, "door_z", 2.75)
    if P.FAIRING_CYL > 5.0:
        D.hatch(part, ro, t0 + math.pi / 2, zd, 0.9, 1.5, getattr(paint, "door", WHITE), rails=False)
        for s in (-1, 1):
            D.door(part, ro, t0 + math.pi / 2 + s * 0.42, zd, 0.6, 0.6, getattr(paint, "door", WHITE))
    return part


# --- Aleta e motores -----------------------------------------------------------------------------------------------------------------------------------

def fin(part):
    """Aleta enflechada, escarlate com a ponta preta, como a asa da ave. O pivô é o pé da raiz, no casco, e ela se estende em +X."""
    W, H = P.FIN
    x0, cut = 0.02, 0.70
    root = [(x0, 0.0), (x0, H)]
    tip = [(W, -0.30), (W, 1.70)]
    at = lambda a, b, f: (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)  # noqa: E731
    th = lambda p: 0.20 - 0.135 * max(0.0, min(1.0, p[0] / W))  # noqa: E731
    strip = cut - 0.035
    for f0, f1, slot in ((0.0, strip, RED), (strip, cut, WHITE), (cut, 1.0, BLACK)):
        a, b, c, d = at(root[0], tip[0], f0), at(root[0], tip[0], f1), at(root[1], tip[1], f1), at(root[1], tip[1], f0)
        for s in (-1, 1):
            part.quad([(p[0], s * th(p), p[1]) for p in (a, b, c, d)], slot, normal=(0, s, 0))
        for p, q, n in ((a, b, (0, 0, -1)), (d, c, (0.6, 0, 1))):
            part.quad([(p[0], -th(p), p[1]), (p[0], th(p), p[1]), (q[0], th(q), q[1]), (q[0], -th(q), q[1])], slot, normal=n)
    p, q = tip
    part.quad([(p[0], -th(p), p[1]), (p[0], th(p), p[1]), (q[0], th(q), q[1]), (q[0], -th(q), q[1])], BLACK, normal=(1, 0, 0))
    for s in (-1, 1):
        for k in range(1, 5):                   # as emendas das chapas
            f = k / 5
            a = at((x0, H * f), (W, -0.30 + 2.0 * f), 0.06)
            b = at((x0, H * f), (W, -0.30 + 2.0 * f), 0.62)
            part.beam((a[0], s * (th(a) + 0.002), a[1]), (b[0], s * (th(b) + 0.002), b[1]), 0.012, "Metal", height=0.03)
        part.beam((0.10, s * 0.27, 0.10), (0.10, s * 0.27, H - 0.15), 0.12, "Metal", height=0.14)    # a cantoneira da raiz
        for k in range(14):
            part.tube((0.12, s * 0.32, 0.30 + k * 0.33), (0.12, s * 0.36, 0.30 + k * 0.33), 0.035, "Dark", 6, caps=True, smooth=False)


def engine(name, quality=None):
    d, length = P.ENGINES[name]
    G.use(G.P.HEAVY)
    e = SimpleNamespace(exit_d=d, length=length)
    part, _ = G.engine(SimpleNamespace(q=quality or (2 if name == "Engine" else 4), engine=e, vac=e, asset=lambda n: P.asset(name)), name != "Engine")
    G.to_metres(part)
    k, vac = G.P.HEAVY.radius / G.RR, name != "Engine"
    G.use(G.P.SMALL)
    q4 = (quality or (2 if name == "Engine" else 4)) == 4
    D.electronics(part, d / 2, -length, 0.22 * k if vac else d / 2, -0.36 * (k if vac else length), 305.0 if q4 else 200.0, (-1.0, 0.0, 0.19) if q4 else (0.55, -0.80, 0.12))
    return part


MAKE = {"S1Tail": s1_tail, "S1Fuel": s1_fuel, "S1Lox": s1_lox, "Inter12": lambda p: inter(p, "Inter12", 48, 1.7, 3.30, 0.80, 1.30), "S2Lox": s2_lox, "S2Fuel": s2_fuel, "Inter23": lambda p: inter(p, "Inter23", 40, 1.3, 2.75, 0.66, 1.10),
        "S3": s3, "Unit": unit, "ShipAdapter": ship_adapter, "EscapeCover": escape_cover, "EscapeTower": escape_tower, "Fin": fin}


def make(name):
    if name.startswith("Fairing"):
        return fairing(name[-1])
    if name in P.ENGINES:
        return engine(name)
    part = artlib.Part(P.asset(name))
    MAKE[name](part)
    return part


# --- Plataforma ------------------------------------------------------------------------------------------------------------------------------------------

def patched(build, clear, length=10.0):
    """Roda uma função do gerador do nível 3 com as medidas do Guará, e devolve as de antes."""
    ns = P.N3
    new = {"arms": P.ARMS, "crew_z": P.CREW_Z, "clear": clear, "arm_length": length}
    old = {k: getattr(ns, k) for k in new}
    ns.__dict__.update(new)
    try:
        return build()
    finally:
        ns.__dict__.update(old)


def build_platform():
    """{asset: peça}: a plataforma, os dois braços e a passarela."""
    def named(name, fn):
        part = artlib.Part(name)
        fn(part)
        return part
    degs = (22, -22, 68, -68, 112, -112, 158, -158)
    out = {P.PAD: patched(lambda: N3.build(P.PAD, lambda part: N3.table(part, [0.0], 1.36, degs)), P.R1 + P.PROTRUSION)}
    for name, fn in ((P.ARM_S2, N3.arm), (P.ARM_S3, N3.arm), (P.CREW, N3.crew_arm)):
        out[name] = patched(lambda: named(name, fn), 0.0, P.ARM_LENGTHS[name])
    return out


ARM_AT = {P.ARM_S2: P.ARMS["Arm_S2"], P.ARM_S3: P.ARMS["Arm_Fairing"], P.CREW: P.CREW_Z}


# --- Montagem e conferências ----------------------------------------------------------------------------------------------------------------------------------

def transforms(head="crew"):
    """Onde cada peça fica no foguete montado, com o plano dos bocais em z = 0: [(peça, matriz, grupo)]."""
    Tr = Matrix.Translation
    out = []
    for name, z in P.stack_z(head)[0]:
        at = Tr((0, 0, P.REST + z))
        out += [(n, at, name) for n in (("Fairing_A", "Fairing_B") if name == "Fairing" else (name,))]
        for sock, (p, yaw) in P.sockets(name).items():
            if sock.startswith("Engine_"):
                out.append((P.ENGINE_HOST[name][2], at @ Tr(p), name))
            elif sock.startswith("Fin_"):
                out.append(("Fin", at @ Tr(p) @ Matrix.Rotation(math.radians(yaw), 4, "Z"), name))
    return out


def check_part(name, part):
    vs = [q.co for q in part.bm.verts]
    lo, hi = min(q.z for q in vs), max(q.z for q in vs)
    key = name.split("_")[0]
    extra = ""
    if name in P.ENGINES:
        d, length = P.ENGINES[name]
        wide = max(math.hypot(q.x, q.y) for q in vs)
        ok = abs(lo + length) < 8e-3 and hi < 0.05 and wide < d / 2 + 0.02
    elif name == "Fin":
        wide = max(q.x for q in vs)
        ok = abs(wide - P.FIN[0]) < 2e-3 and abs(hi - P.FIN[1]) < 0.02
    else:
        H = P.PARTS[key][0]
        edge = {"Fairing": lambda z: P.R3, "EscapeTower": lambda z: 0.95, "EscapeCover": lambda z: max(rad(key, z), P.SILL_X + 0.05)}.get(key, lambda z: rad(key, z))
        bad = [q for q in vs if math.hypot(q.x, q.y) > edge(q.z) + P.PROTRUSION + 0.02]
        wide, ok = len(bad), abs(lo) < 5e-3 and abs(hi - H) < 5e-3 and not bad
        extra = f", ex. {tuple(round(c, 2) for c in bad[0])}" if bad else ""
    if not ok:
        PROBLEMS.append(f"{part.name}: z de {lo:.3f} a {hi:.3f}, raio ou pontos fora: {wide}{extra}")


def check_fit(part):
    PROBLEMS.extend(encaixe.report(part) + encaixe.loose_ends(part))


def check_all(parts, platform):
    """Os motores de cima dentro dos interestágios; as duas cabeças na plataforma; e os braços recolhendo contra o foguete e contra a torre."""
    Tr, Rz = Matrix.Translation, lambda a: Matrix.Rotation(math.radians(a), 4, "Z")
    hinge = P.N3.hinge_x
    for host, shell in (("S2Lox", "Inter12"), ("S3", "Inter23")):
        eng = GV.merged([x for x in transforms() if x[2] == host and x[0] in P.ENGINES], parts)
        wall = GV.merged([x for x in transforms() if x[0] == shell], parts)
        bad = GV.hits(eng, BVHTree.FromBMesh(wall), wall)
        if bad:
            PROBLEMS.append(f"os motores do {host} tocam no {shell} em {bad}")
        eng.free()
        wall.free()
    still = PP.triangulated(platform[P.PAD].bm)
    soft = {n: PP.triangulated(platform[n].bm) for n in ARM_AT}
    for head in P.HEADS:
        rocket = GV.merged(transforms(head), parts)
        tree = BVHTree.FromBMesh(rocket)
        bad = GV.hits(still, tree, rocket, lambda q: abs(q.z - P.REST) < 0.03)         # as garras tocam a borda de baixo
        if bad:
            PROBLEMS.append(f"{head}: a plataforma entra no foguete em {bad}")
        for name, z in ARM_AT.items():
            for deg in ((-70,) if name == P.CREW and head == "cargo" else range(0, -71, -5)):       # com a carga, a passarela fica recolhida
                m = soft[name].copy()
                m.transform(Tr((hinge, 0, z)) @ Rz(deg))
                bad = GV.hits(m, tree, rocket)
                m.free()
                if bad:
                    PROBLEMS.append(f"{head}: {name} bate no foguete a {deg}°, em {bad}")
                    break
        rocket.free()
    for name, z in ARM_AT.items():
        PP.sweep_check(name, platform[P.PAD], platform[name], (hinge, 0.0, z), "Z", range(0, -71, -5), 1.3)
    for b in (still, *soft.values()):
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


def arms(deg=0.0, crew=None):
    return [(n, Matrix.Translation((P.N3.hinge_x, 0, z)) @ Matrix.Rotation(math.radians(crew if n == P.CREW and crew is not None else deg), 4, "Z")) for n, z in ARM_AT.items()]


def explode(objs):
    lie = Matrix.Translation((0, 0, 9.0)) @ Matrix.Rotation(math.radians(-90), 4, "X")
    order = {n: k for k, n in enumerate(P.BODY + P.HEADS["crew"])}
    items = []
    for name, m, group in transforms():
        d = Vector((0, 0, 2.6 * order[group] + 3.6 * (order[group] >= 4) + 3.4 * (order[group] >= 7)))      # mais espaço onde há motores
        if name in P.ENGINES:
            d.z -= 3.2 if name == "Engine" else 0.2
        elif name == "Fin":
            d += Vector((m.translation.x, m.translation.y, 0)).normalized() * 2.0
        items.append((name, Matrix.Translation(d) @ m))
    return put(objs, items, lie)


def separating(objs):
    """O 2º estágio se afastando do 1º, com os motores à vista."""
    out = []
    for name, m, group in transforms():
        k = P.BODY.index(group) if group in P.BODY else 99
        if k in (2, 3):
            out.append((name, Matrix.Translation((0, 0, -9.0)) @ m))
        elif 4 <= k <= 5:
            out.append((name, m))
    return put(objs, out, Matrix.Translation((0, 0, -15.0)))


def opened(objs):
    """A carenagem se abrindo, com o 3º estágio."""
    out = []
    for name, m, group in transforms("cargo"):
        if group in ("S3", "Unit", "Fairing"):
            if name.startswith("Fairing"):
                s = 1 if name.endswith("A") else -1
                h = Vector((0, s * P.R3, m.translation.z))
                m = Matrix.Translation((0, s * 1.2, 0.6)) @ Matrix.Translation(h) @ Matrix.Rotation(math.radians(-s * 20), 4, "X") @ Matrix.Translation(-h) @ m
            out.append((name, m))
    return put(objs, out, Matrix.Translation((0, 0, -60.0)))


def review(objs):
    shoot = G.big_scene(objs)
    Tr = Matrix.Translation
    pad = [objs[P.PAD]]
    sets = {"plataforma": put(objs, transforms()) + put(objs, arms()) + pad, "carga": put(objs, transforms("cargo")) + put(objs, arms(0.0, -70)) + pad,
            "foguete": put(objs, transforms(), Tr((0, 11, 0))) + put(objs, transforms("cargo"), Tr((0, -11, 0))), "solo": put(objs, transforms()),
            "explodido": explode(objs), "separacao": separating(objs), "abrindo": opened(objs)}
    sets["fundo_s3"] = put(objs, [x for x in transforms() if x[2] == "S3"], Tr((0, 0, 9.6 - P.REST - P.base("S3"))))      # o 3º estágio visto por trás
    sets["carga_solo"] = put(objs, transforms("cargo"), Tr((0, 0, 24.0 - P.REST - P.base("Fairing"))))
    for g in sets.values():
        for o in g:
            o.hide_render = True
    if "--rascunho" in sys.argv:                # um quarto dos pontos e poucas amostras, para corrigir sem esperar
        bpy.context.scene.render.resolution_percentage, bpy.context.scene.cycles.samples = 100, 16
    only = next((a.split("=")[1].split(",") for a in sys.argv if a.startswith("--shots=")), [])
    shots = [("plataforma", (158.0, -66.0, 46.0), (-8.0, 0.0, 60.0), 29), ("foguete", (190.0, -20.0, 24.0), (0.0, 0.0, 55.0), 32), ("base", (21.0, -13.0, 5.0), (0.0, 0.0, 8.0), 26, 0.3), ("motores", (10.5, -6.0, 0.6), (0.0, 0.0, 2.6), 26, 0.1),
             ("mesa", (25.0, -20.0, 13.0), (0.0, 0.0, 5.5), 26, 0.1), ("degrau", (22.0, -15.0, 46.0), (0.0, 0.0, 42.0), 30, 0.0), ("cabeca", (24.0, -20.0, 98.0), (0.0, 0.0, 97.5), 33, 0.0), ("passarela", (9.0, -20.0, 97.0), (-5.0, 0.0, 92.0), 30, 0.1),
             ("bracos", (22.0, -27.0, 78.0), (-4.0, 0.0, 72.0), 30, 0.1), ("separacao", (28.0, -17.0, 22.0), (0.0, 0.0, 24.5), 30, 0.0), ("abrindo", (62.0, -10.0, 27.0), (0.0, 0.0, 28.0), 38), ("carga", (120.0, -60.0, 80.0), (-4.0, 0.0, 78.0), 34),
             ("saia", (9.6, 0.0, 6.4), (4.2, 0.0, 5.9), 26, 0.1), ("fundo", (7.8, -0.6, 0.4), (1.0, 0.0, 3.0), 22, 0.1), ("mangueiras", (-9.4, 3.0, 6.4), (-4.2, 0.0, 5.4), 32, 0.1),
             ("tanque", (3.6, 9.4, 37.6), (1.0, 4.1, 37.4), 32, 0.1), ("cano", (6.4, 2.2, 39.0), (4.1, 0.9, 38.1), 40, 0.05), ("escotilha", (9.4, -1.8, 43.2), (3.8, 0.0, 42.4), 30, 0.1), ("jatos", (6.6, 6.2, 67.6), (2.4, 2.4, 66.8), 32, 0.1), ("braco", (-8.4, 2.6, 63.0), (-3.5, 0.0, 62.0), 32, 0.1),
             ("braco_s3", (-7.6, 2.4, 81.0), (-2.7, 0.0, 80.0), 32, 0.1), ("alto", (3.4, 6.6, 84.8), (0.7, 2.6, 84.2), 30, 0.1), ("capa", (-7.8, 2.8, 94.0), (-2.4, 0.0, 92.8), 30, 0.1), ("torre_escape", (4.6, -3.4, 101.4), (0.0, 0.0, 100.6), 28, 0.0),
             ("carga_porta", (1.4, 8.6, 27.9), (0.0, 2.7, 27.0), 30, 0.1), ("traseira", (6.4, -3.8, 6.6), (0.0, 0.0, 10.6), 30, 0.1), ("computadores", (2.6, -1.6, 28.4), (1.5, -1.1, 24.4), 30, 0.1),
             ("explodido", (140.0, 60.0, 56.0), (0.0, 74.0, 6.0), 27)]
    use = {"base": "solo", "motores": "solo", "degrau": "solo", "cabeca": "solo", "mesa": "plataforma", "passarela": "plataforma", "bracos": "plataforma", "carga_porta": "carga_solo", "traseira": "fundo_s3", "computadores": "abrindo",
           **{k: "solo" for k in ("saia", "fundo", "mangueiras", "tanque", "cano", "escotilha", "jatos", "braco", "braco_s3", "capa", "torre_escape")}}
    use["alto"] = "solo"
    ground = bpy.data.objects["Ground"]
    for name, *view in shots:
        if only and name not in only:
            continue
        group = sets[use.get(name, name)]
        ground.location.z = -20.0 if objs[P.PAD] in group else 0.0
        for o in group:
            o.hide_render = False
        shoot(OUT / f"review_guara_{name}.png", *view)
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
        done(P.asset(n), part, P.sockets(n.split("_")[0]))
    for n, part in platform.items():
        done(n, part, {k: (p, 0.0) for k, p in P.pad_sockets().items()} if n == P.PAD else ())
    print(f"Guará: {P.REST + P.stack_z()[1]:.1f} m com a torre de escape e {P.REST + P.stack_z('cargo')[1]:.1f} m com a carenagem")
    if PROBLEMS:
        print("Guará fora das medidas:\n  " + "\n  ".join(PROBLEMS))
        if "--force" not in args:
            raise SystemExit(1)
    if "--review" in args:
        review(objs)


if __name__ == "__main__":
    main()
