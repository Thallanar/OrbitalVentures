"""Gera as peças da Saúva, o cargueiro de contêineres (SM_Sauva_*), e exporta um FBX por peça em Intermediate/Art/.

    blender -b -P Tools/Art/build_sauva.py               # só os FBX
    blender -b -P Tools/Art/build_sauva.py -- --review   # FBX e Intermediate/Art/Imagens/revisao/naves/sauva/review_sauva_*.png (--shots=a,b escolhe)

Confere o motor, os quatro tipos de contêiner em cada lugar da espinha, os painéis abrindo e girando, e a nave dobrada na carenagem do Jaburu. Medidas em
sauva_params.py; regras em docs/Arte/ContratoDeModelagem.md, seção Saúva.
"""

import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artlib  # noqa: E402
import encaixe  # noqa: E402
import build_gaviao as GV  # noqa: E402
import build_hangar as B  # noqa: E402
import build_jaburu as JB  # noqa: E402
import build_rocket_parts as G  # noqa: E402
import build_ship_concepts as SC  # noqa: E402
import build_support as SP  # noqa: E402
import jaburu_params as J  # noqa: E402
import kestrel9_params as K  # noqa: E402
import sauva_params as P  # noqa: E402
import ship_props as X  # noqa: E402
from build_kestrel9 import export  # noqa: E402
from lab_props import solid_lathe  # noqa: E402

OUT = B.OUT
TAU = 2 * math.pi
polar = X.polar
PROBLEMS = []
Tr = Matrix.Translation


def R(a, ax):
    return Matrix.Rotation(math.radians(a), 4, ax)


def out_of(a):
    """O vetor para fora, no ângulo `a` em radianos."""
    return Vector((math.cos(a), math.sin(a), 0.0))


def around(a):
    return Vector((-math.sin(a), math.cos(a), 0.0))


# --- O corpo ---------------------------------------------------------------------------------------------------------------------------------------

def propulsion(p, rng):
    """O anel que prende no Jaburu, a treliça em cone, os quatro tanques, o anel dos jatos e o convés em cima."""
    r0, r1, h = P.RING
    solid_lathe(p, [(r0, 0.0), (r1, 0.0), (r1, h), (r0 + 0.04, h), (r0 + 0.04, h + 0.05), (r0, h + 0.05)], "Metal", 96)
    p.lathe([(r1 + 0.001, 0.035), (r1 + 0.001, 0.07)], "Accent", 96)
    for k in range(24):                          # os parafusos da separação e as molas que empurram a nave para longe do foguete
        t = TAU * k / 24
        p.tube(polar(r1 - 0.01, t, 0.055), polar(r1 + 0.012, t, 0.055), 0.012, "Dark", 6, caps=True, smooth=False)
        if k % 6 == 3:
            p.tube(polar((r0 + r1) / 2, t, h), polar((r0 + r1) / 2, t, h + 0.10), 0.035, "GlossSilver", 14, caps=True)
    fz, fr = P.FRAME_Z, P.FRAME_R
    n = 8
    for k in range(n):                           # a treliça em cone: pares de tirantes em V, do anel ao quadro
        t0, t1 = TAU * k / n, TAU * (k + 0.5) / n
        for a, b in ((t0, t1), (t0 + TAU / n, t1)):
            X.strut(p, polar(0.93, a, h + 0.03), polar(fr, b, fz), 0.032)
    for k in range(n):                           # o quadro de baixo, um octógono de vigas
        a, b = TAU * (k + 0.5) / n, TAU * (k + 1.5) / n
        p.beam(polar(fr, a, fz), polar(fr, b, fz), 0.09, "Metal", height=0.07)
        p.box(polar(fr, a, fz), (0.14, 0.14, 0.10), "Accent", rotation_z=a)
    dz, dr, dh = P.DECK_Z, P.DECK_R, P.DECK_H
    for k in range(4):                           # os montantes entre o quadro e o convés, entre os tanques
        t = TAU * (k + 0.5) / n * 2 - TAU / n
        p.beam(polar(fr, t + TAU / 16, fz + 0.04), polar(dr - 0.10, t + TAU / 16, dz), 0.08, "Metal", height=0.06, up=(math.cos(t), math.sin(t), 0))
    nt, tq, tz, tr = P.TANKS
    for k in range(nt):
        a = TAU * (k + 0.5) / nt
        c = polar(tq, a, tz)
        X.tank(p, c, tr, "Foil" if k % 2 else "GlossSilver", rng)
        X.strut(p, polar(tq, a, tz + tr * 1.10), polar(tq * 0.75, a, dz), 0.03)            # pendurado no convés
        X.strut(p, polar(tq + 0.10, a, tz - tr * 0.9), polar(fr - 0.04, a, fz + 0.04), 0.03)
        X.strut(p, polar(tq + tr * 0.98, a, tz), polar(dr - 0.12, a + 0.30, dz), 0.026)
        p.tube(polar(tq - tr * 0.99, a, tz + 0.08), polar(0.20, a, P.GIMBAL_Z + 0.62), 0.032, "GlossSilver", 14, caps=True)     # a linha até o coletor
        p.tube(polar(tq - tr * 0.98, a, tz + 0.08), polar(tq - tr * 1.04, a, tz + 0.08), 0.045, "Accent", 14, caps=True)
    gz = P.GIMBAL_Z
    solid_lathe(p, [(0.0, gz + 0.70), (0.22, gz + 0.70), (0.22, gz + 0.55), (0.16, gz + 0.50), (0.16, gz + 0.14), (0.225, gz + 0.12), (0.225, gz + 0.09), (0.0, gz + 0.09)], "Metal", 32)   # o coletor e a válvula do motor
    p.transformed(Tr((0, 0, gz)) @ Matrix.Rotation(TAU / 8, 4, "Z"), lambda: X.gimbal_mount(p, 0.100))       # o gimbal e os canos, entre as pernas da estrutura de empuxo
    p.lathe([(0.225, gz + 0.60), (0.225, gz + 0.66)], "Accent", 32)
    for k in range(4):                           # a estrutura de empuxo, do gimbal ao convés
        t = TAU * k / 4
        X.strut(p, polar(0.20, t, gz + 0.13), polar(0.62, t, dz), 0.036)
    rd = lambda z: dr  # noqa: E731
    p.lathe([(dr - 0.02, dz), (0.0, dz)], "Foil", 96)
    solid_lathe(p, [(dr - 0.02, dz), (dr, dz), (dr, dz + dh), (dr - 0.02, dz + dh)], "Accent", 96)
    X.ring(p, rd, dz + 0.02, 0.04, 0.02, "Metal", 96, 48)
    X.ring(p, rd, dz + dh - 0.02, 0.04, 0.02, "Metal", 96, 48)
    zc = dz + dh / 2
    for a in P.RCS_YAWS:
        X.rcs(p, rd, math.radians(a), zc, 0.62)
    for a, slot in zip(P.VENT_YAWS, ("Accent", "Livery")):
        X.vent(p, rd, math.radians(a), zc - 0.05, slot)
        X.on(p, rd, math.radians(a) + 0.22, zc, lambda: [p.tube((0.0, 0, z), (0.035, 0, z), 0.022, "GlossSilver", 12, caps=True) for z in (-0.04, 0.04)])     # as válvulas de abastecer
    for a in P.WING_YAWS:                        # a placa em que o braço do painel gira
        t = math.radians(a)
        p.box(polar(dr + 0.012, t, zc), (0.03, 0.26, 0.20), "Metal", rotation_z=t)
        for y in (-0.10, 0.10):
            for z in (-0.07, 0.07):
                c = Vector(polar(dr + 0.026, t, zc + z)) + around(t) * y
                p.tube(c, c + out_of(t) * 0.010, 0.011, "Dark", 6, caps=True)
    top = dz + dh
    p.lathe([(0.0, top), (dr - 0.02, top)], "Foil", 96)
    for k in range(6):                           # no convés: os computadores e as baterias, rentes, por baixo dos contêineres
        t = TAU * (k + 0.5) / 6
        p.box(polar(0.95, t, top + 0.05), (0.30, 0.46, 0.10), ("Body", "Livery2", "Accent")[k % 3], rotation_z=t)
        p.box(polar(0.95, t, top + 0.104), (0.24, 0.38, 0.008), "Metal", rotation_z=t)
        for s in (-1, 1):                        # os cabos, de cada caixa até a calha em volta da espinha
            p.tube(Vector(polar(0.81, t, top + 0.05)) + around(t) * s * 0.15, Vector(polar(0.62, t, top + 0.05)) + around(t) * s * 0.10, 0.014, "Dark", 8)
    solid_lathe(p, [(0.545, top - 0.002), (0.640, top - 0.002), (0.640, top + 0.085), (0.545, top + 0.085)], "Metal", 64)


def spine(p):
    """A espinha de treliça, os cabos por dentro, e em cada contêiner as garras e o engate de força, dados e fluido."""
    z0, z1 = P.DECK_Z + P.DECK_H, P.HEAD[0][0]
    w = P.SPINE_W
    SP.lattice(p, (0, 0, z0), (0, 0, z1), w, 0.075, 10, "GlossSilver")
    for k in range(4):                           # as placas nos cantos, onde a treliça senta no convés e na cabeça
        a = TAU * (k + 0.5) / 4
        for z in (z0 + 0.03, z1 - 0.03):
            p.box(polar(w / math.sqrt(2), a, z), (0.16, 0.16, 0.06), "Metal", rotation_z=a)
    for s in (-1, 1):
        p.tube((s * 0.12, 0.10, z0), (s * 0.12, 0.10, z1), 0.035, "Livery" if s > 0 else "Accent", 12)
    p.tube((0, -0.12, z0), (0, -0.12, z1), 0.05, "Dark", 12)
    p.tube((0.10, -0.14, z0), (0.10, -0.14, z1), 0.028, "GlossYellow", 12)       # a linha de fluido dos contêineres-tanque
    inner = P.CONTAINER_R - P.CONTAINER[0] / 2
    face = w / 2
    for k in range(6):
        (x, y, zc), yaw = P.container_at(k)
        a = math.radians(yaw)
        u, t = out_of(a), around(a)
        for dz in (-P.GRIP_DZ, P.GRIP_DZ):        # as garras: dois braços em V, a trava e o pino que entra no contêiner
            z = zc + dz
            c0, c1 = u * face + Vector((0, 0, z)), u * (inner - 0.13) + Vector((0, 0, z))
            for s in (-1, 1):
                p.beam(c0 + t * s * 0.26, c1 + t * s * 0.40, 0.08, "Accent", height=0.07)
                p.box(c1 + t * s * 0.40 + u * 0.04, (0.10, 0.12, 0.14), "Metal", rotation_z=a)
                p.tube(c1 + t * s * 0.40 + u * 0.09, c1 + t * s * 0.40 + u * 0.085 + u * 0.003, 0.035, "GlossSilver", 14, caps=True)
            p.beam(c0, c1 + u * 0.02, 0.06, "Metal", height=0.05)
            p.tube(c1 - t * 0.40, c1 + t * 0.40, 0.025, "Metal", 10, caps=True)
        c = Vector((0, 0, zc))                    # o engate: força, dados e o fluido, que só o tanque usa
        for s in (-1, 1):                         # sai de um quadro de vigas em volta da treliça
            p.box((s * face, 0, zc), (0.05, w + 0.05, 0.06), "Metal")
            p.box((0, s * face, zc), (w + 0.05, 0.05, 0.06), "Metal")
        p.tube(c + u * (face / max(abs(u.x), abs(u.y)) - 0.02), c + u * (inner - 0.08), 0.045, "GlossSilver", 16, caps=True)
        p.box(c + u * (inner - 0.05), (0.06, 0.20, 0.16), "Accent", rotation_z=a)
        for dy in (-0.05, 0.05):
            p.tube(c + u * (inner - 0.02) + t * dy, c + u * (inner - 0.015) + t * dy, 0.022, "Dark", 10, caps=True)


def head(p, rng):
    """A cabeça preta: as câmeras de aproximação (os olhos), os faróis, os jatos que freiam no encontro, as antenas de formiga e o encaixe."""
    rh = SC.shape(P.HEAD)
    z0, z1 = P.HEAD[0][0], P.HEAD_TOP
    p.lathe([(0.0, z0), (P.HEAD[0][1], z0)][::-1], "Metal", 72)
    X.skin(p, rh, z0, z1, "GlossBlack", rng, 0.30, [(z0 + 0.23, z0 + 0.35, "Accent")], 96, vertical=8)
    p.lathe([(P.HEAD[-1][1], z1), (0.0, z1)], "Metal", 72)
    X.dock(p, z1, P.DOCK_R)
    for a in (-0.55, 0.55):                      # os olhos
        X.window(p, rh, a, 10.45, 0.12, "GlossSilver")
    for a in (-0.22, 0.22):                      # os faróis que iluminam o alvo da estação
        X.on(p, rh, a, 10.20, lambda: (p.box((0.02, 0, 0), (0.05, 0.14, 0.10), "Metal"), p.box((0.047, 0, 0), (0.01, 0.11, 0.07), "LightPanel")))
    X.on(p, rh, math.pi, 10.40, lambda: (p.box((0.010, 0, 0), (0.02, 0.62, 0.24), "GlossWhite"), p.box((0.022, -0.14, 0), (0.008, 0.26, 0.15), "Livery")))
    for a in P.RCS_YAWS:
        X.rim_jets(p, lambda z: rh(z) + 0.02, math.radians(a), P.RCS_HEAD_Z, 0.06)
    for a in (math.pi - 0.75, math.pi + 0.75):
        X.handrail(p, [polar(rh(z) + 0.01, a, z) for z in (10.05, 10.30, 10.55)], X.radial, off=0.06)
    for s in (-1, 1):                            # as antenas, articuladas como as da formiga
        b, e, t = Vector((0.46, s * 0.70, 10.40)), Vector((1.0, s * 1.25, 11.20)), Vector((1.50, s * 1.52, 11.52))
        p.tube(b - (e - b).normalized() * 0.05, e, 0.030, "GlossBlack", 14, caps=True)
        p.tube(b, b + (e - b).normalized() * 0.16, 0.050, "Metal", 16, caps=True)
        p.tube(e, t, 0.018, "GlossSilver", 12, caps=True)
        X.joint(p, e, (0, 1, 0), 0.055, 0.04)
        p.tube(t, t + (t - e).normalized() * 0.14, 0.05, "Accent", 18, caps=True)
    X.dish(p, Tr((-1.10, 0.0, 10.50)) @ R(-35, "Y"), 0.34, 0.50)


def body(p):
    rng = B.seeded("sauva")
    propulsion(p, rng)
    spine(p)
    head(p, rng)


def engine(p):
    X.engine(p, P.ENGINE[0], P.ENGINE[1], (0.0, 0.0, 0.0), 4, True, Matrix.Rotation(TAU / 8, 4, "Z"))


def wing_arm(p):
    """O braço do painel: a junta que gira para o Sol, a viga e o garfo do cotovelo. O pivô é a junta, no anel dos jatos, com +X para fora."""
    A = P.sockets("WingArm")["Leaf"][0][0]
    p.tube((-0.012, 0, 0), (0.18, 0, 0), 0.070, "GlossSilver", 28, caps=True)
    p.tube((0.06, 0, 0), (0.12, 0, 0), 0.080, "Accent", 28, caps=True)
    p.beam((0.16, 0, 0), (A - 0.20, 0, 0), 0.11, "Metal", height=0.09)
    p.tube((0.18, 0.0, 0.055), (A - 0.22, 0.0, 0.055), 0.014, "Dark", 8)
    for s in (-1, 1):                            # o garfo, com o pino em Y
        p.beam((A - 0.24, s * 0.06, 0), (A - 0.12, s * 0.145, 0), 0.04, "Metal", height=0.09)
        p.box((A - 0.04, s * 0.145, 0), (0.22, 0.03, 0.20), "Metal")
        p.tube((A, s * 0.13, 0), (A, s * 0.19, 0), 0.07, "Accent", 24, caps=True)
    p.tube((A, -0.20, 0), (A, 0.20, 0), 0.025, "GlossSilver", 12, caps=True)


def wing_leaf(p):
    """A folha. O pivô é o cotovelo; aberta, ela se estende em +X, com as células para +Z."""
    X.leaf_wing(p, R(-90, "Z"), B.seeded("folha-sauva"), P.LEAF[0], P.LEAF[1], P.LEAF_STALK)


# --- Os contêineres --------------------------------------------------------------------------------------------------------------------------------

def fittings(p, w, d, h):
    """O que todos os tipos têm: os encaixes das garras e o engate na face de dentro, e o pino do braço da estação no teto."""
    for z in (-P.GRIP_DZ, P.GRIP_DZ):
        for y in (-0.40, 0.40):
            p.box((-w / 2 + 0.03, y, z), (0.06, 0.18, 0.20), "Metal")
            p.tube((-w / 2 + 0.005, y, z), (-w / 2 - 0.005, y, z), 0.045, "Dark", 14, caps=True)
    p.box((-w / 2 + 0.02, 0, 0), (0.04, 0.24, 0.20), "Metal")
    for dy in (-0.05, 0.05):
        p.tube((-w / 2 + 0.005, dy, 0), (-w / 2 - 0.005, dy, 0), 0.026, "Accent", 10, caps=True)
    solid_lathe(p, [(0.0, h / 2 - 0.01), (0.20, h / 2 - 0.01), (0.20, h / 2 + 0.02), (0.06, h / 2 + 0.02), (0.06, h / 2 + 0.07), (0.09, h / 2 + 0.08), (0.0, h / 2 + 0.08)], "GlossSilver", 32,
                offset=(0.25, 0.0))
    p.box((0.25 + 0.30, 0.0, h / 2 + 0.01), (0.20, 0.04, 0.02), "Accent")


def frame(p, w, d, h, post="Metal", rail="Metal"):
    """A armação dos contêineres abertos e do tanque: os montantes, as travessas e os cantos fundidos."""
    for x in (-1, 1):
        for y in (-1, 1):
            p.box((x * (w / 2 - 0.05), y * (d / 2 - 0.05), 0), (0.10, 0.10, h), post)
            for z in (-1, 1):
                p.box((x * (w / 2 - 0.07), y * (d / 2 - 0.07), z * (h / 2 - 0.07)), (0.17, 0.17, 0.17), "GlossSilver")
    for z in (-1, 1):
        for x in (-1, 1):
            p.box((x * (w / 2 - 0.05), 0, z * (h / 2 - 0.05)), (0.10, d - 0.2, 0.10), rail)
        for y in (-1, 1):
            p.box((0, y * (d / 2 - 0.05), z * (h / 2 - 0.05)), (w - 0.2, 0.10, 0.10), rail)


def container_pressurized(slot):
    def build(p):
        w, d, h = P.CONTAINER
        SC.container(p, Matrix(), w, d, h, slot, B.seeded(f"conteiner-{slot}"))
        fittings(p, w, d, h)
    return build


def container_tank(p):
    """O tanque: a armação com as diagonais, o cilindro amarelo deitado em pé com as cintas, e o painel de engates na face de fora."""
    w, d, h = P.CONTAINER
    rng = B.seeded("conteiner-tanque")
    frame(p, w, d, h)
    p.box((-w / 2 + 0.05, 0, 0), (0.06, d - 0.2, h - 0.2), "Dark")             # a parede de dentro, que leva o engate
    r = min(w, d) / 2 - 0.10
    z0, z1 = -h / 2 + 0.16, h / 2 - 0.16
    prof = [(0.0, z0)] + [(r * math.sin(t), z0 + r * 0.55 * (1 - math.cos(t))) for t in (math.pi / 2 * k / 10 for k in range(1, 11))]
    prof += [(r * math.sin(t), z1 - r * 0.55 * (1 - math.cos(t))) for t in (math.pi / 2 * k / 10 for k in range(10, 0, -1))] + [(0.0, z1)]
    p.lathe(prof[::-1], "GlossYellow", 64, panel=rng.random() * 0.3)
    for z in (z0 + r * 0.55, z1 - r * 0.55):     # as soldas das tampas
        X.ring(p, lambda q: r, z, 0.03, 0.006, "Metal", 64)
    for z in (-0.70, 0.0, 0.70):                 # as cintas e os berços que prendem o tanque na armação
        X.ring(p, lambda q: r, z, 0.08, 0.012, "Dark", 64)
        for x in (-1, 1):
            for y in (-1, 1):
                a = math.atan2(y * d, x * w)
                p.beam(polar(r + 0.01, a, z), (x * (w / 2 - 0.10), y * (d / 2 - 0.10), z), 0.06, "Metal", height=0.05)
    for y in (-1, 1):                            # as diagonais nos lados
        for z0_, z1_ in ((-h / 2 + 0.10, 0.0), (h / 2 - 0.10, 0.0)):
            p.beam((-w / 2 + 0.12, y * (d / 2 - 0.05), z0_), (w / 2 - 0.12, y * (d / 2 - 0.05), z1_), 0.05, "Metal", height=0.04, up=(0, 1, 0))
    p.box((w / 2 - 0.04, 0, -0.25), (0.06, 0.70, 0.60), "Metal")              # o painel de engates
    for k, y in enumerate((-0.20, 0.0, 0.20)):
        p.tube((w / 2 - 0.01, y, -0.15), (w / 2 + 0.05, y, -0.15), 0.045, "GlossSilver", 16, caps=True)
        p.tube((w / 2 + 0.05, y, -0.15), (w / 2 + 0.07, y, -0.15), 0.036, ("Accent", "Livery", "Dark")[k], 16, caps=True)
        p.tube((w / 2 - 0.01, y, -0.40), (w / 2 + 0.03, y, -0.40), 0.018, "Dark", 8, caps=True)
    for y in (-0.22, 0.22):                      # a placa do conteúdo, em duas hastes que sobem do painel
        p.box((w / 2 - 0.030, y, 0.22), (0.045, 0.04, 0.42), "Metal")
    p.box((w / 2 - 0.004, 0, 0.30), (0.01, 0.56, 0.24), "GlossWhite")
    p.box((w / 2 + 0.002, 0, 0.30), (0.006, 0.46, 0.06), "Accent")
    for y in (-d / 2 + 0.05, d / 2 - 0.05):     # nos montantes, onde há em que prender
        X.handrail(p, [(w / 2 - 0.005, y, z) for z in (-0.85, 0.0, 0.85)], lambda q: Vector((1, 0, 0)))
    for t in (0.0, math.pi):                     # a tubulação do tanque até o engate de dentro
        p.tube(polar(r * 0.98, t, z1 - r * 0.40), polar(r * 0.98 + 0.08, t, z1 - r * 0.40), 0.03, "GlossSilver", 12, caps=True)
    p.sweep([(r * 0.98 + 0.08, 0.0, z1 - r * 0.40), (w / 2 - 0.08, 0.10, z1 - r * 0.40), (w / 2 - 0.08, 0.10, -0.15)], [0.025] * 3, "GlossSilver", sides=10)
    p.sweep([(-r * 0.98 - 0.08, 0.0, z1 - r * 0.40), (-w / 2 + 0.14, 0.0, z1 - r * 0.40), (-w / 2 + 0.14, 0.0, 0.03), (-w / 2 + 0.11, 0.0, 0.0), (-w / 2 + 0.065, 0.0, 0.0)], [0.025] * 5, "GlossSilver", sides=10)
    fittings(p, w, d, h)


def container_open(p):
    """O aberto: a armação verde, duas prateleiras de experimentos expostos ao espaço, uma antena e um sensor."""
    w, d, h = P.CONTAINER
    rng = B.seeded("conteiner-aberto")
    frame(p, w, d, h, "GlossGreen", "GlossGreen")
    p.box((-w / 2 + 0.05, 0, 0), (0.06, d - 0.18, h - 0.18), "Foil")             # a parede de dentro, de manta
    for z in (-h / 2 + 0.12, -0.05):             # as prateleiras, com a grade de furos para prender os experimentos
        p.box((0.03, 0, z), (w - 0.23, d - 0.18, 0.04), "Metal")
        for k in range(7):
            p.box((0.03, -d / 2 + 0.22 + (d - 0.44) * k / 6, z + 0.022), (w - 0.30, 0.012, 0.006), "Dark")
    boxes = [((0.10, -0.45, -h / 2 + 0.14), (0.70, 0.60, 0.50), "GlossWhite"), ((0.20, 0.35, -h / 2 + 0.14), (0.55, 0.70, 0.36), "Foil"),
             ((0.35, 0.50, -h / 2 + 0.50), (0.30, 0.30, 0.22), "Livery"), ((-0.20, 0.30, -0.03), (0.60, 0.80, 0.42), "Body"), ((0.30, -0.40, -0.03), (0.40, 0.45, 0.62), "Foil")]
    for (x, y, z), (sx, sy, sz), slot in boxes:
        p.box((x, y, z + sz / 2), (sx, sy, sz), slot, panel=rng.random() * 0.3)
        p.box((x + sx / 2 + 0.005, y, z + sz * 0.6), (0.01, sy * 0.6, sz * 0.18), "Accent")
        for dx in (-1, 1):
            for dy in (-1, 1):
                p.tube((x + dx * (sx / 2 - 0.04), y + dy * (sy / 2 - 0.04), z), (x + dx * (sx / 2 - 0.04), y + dy * (sy / 2 - 0.04), z + 0.02), 0.014, "Dark", 6, caps=True)
    solid_lathe(p, [(0.0, 0.0), (0.22, 0.0), (0.22, 0.06)], "Metal", 40, offset=(0.25, -0.45))       # o sensor, em cúpula, em cima da caixa branca
    p.transformed(Tr((0.25, -0.45, 0.09)), lambda: p.lathe([(0.20 * math.cos(t), 0.20 * math.sin(t)) for t in (math.pi / 2 * k / 12 for k in range(13))][::-1], "Glass", 40))
    X.dish(p, Tr((-0.15, 0.30, 0.82)) @ R(25, "Y"), 0.26, 0.475)
    for y in (-d / 2 + 0.05, d / 2 - 0.05):
        X.handrail(p, [(w / 2 - 0.005, y, z) for z in (-0.85, 0.0, 0.85)], lambda q: Vector((1, 0, 0)))
    fittings(p, w, d, h)


MAKE = {"Body": body, "Engine": engine, "WingArm": wing_arm, "WingLeaf": wing_leaf, "Container_Pressurized": container_pressurized("GlossWhite"),
        "Container_Livery": container_pressurized("Livery"), "Container_Tank": container_tank, "Container_Open": container_open}


def make(name):
    part = artlib.Part(P.asset(name))
    MAKE[name](part)
    return part


# --- Montagem e conferências ----------------------------------------------------------------------------------------------------------------------------------

LOAD = ("Pressurized", "Tank", "Open", "Livery", "Open", "Pressurized")         # a carga de exemplo, um de cada tipo


def transforms(opened=1.0, sun=0.0, load=LOAD):
    """[(peça, matriz, grupo)] da nave, com z = 0 no anel do adaptador. `opened`: os painéis, de 0 (dobrados) a 1; `sun`: graus que eles giram, em
    sentidos opostos dos dois lados; `load`: o tipo de contêiner em cada lugar, ou None para vazio."""
    out = [("Body", Matrix(), "Body"), ("Engine", Tr((0, 0, P.GIMBAL_Z)), "Engine")]
    socks = P.sockets("Body")
    for k, kind in enumerate(load):
        if kind:
            q, yaw = socks[f"Container_{k + 1}"]
            out.append((f"Container_{kind}", Tr(q) @ R(yaw, "Z"), f"Container_{k + 1}"))
    for c in "AB":
        q, yaw = socks[f"Wing_{c}"]
        m = Tr(q) @ R(yaw, "Z") @ R(sun if c == "A" else -sun, "X")
        out.append(("WingArm", m, f"Wing_{c}"))
        out.append(("WingLeaf", m @ Tr(P.sockets("WingArm")["Leaf"][0]) @ R(P.WING_FOLD * (1 - opened), "Y"), f"Wing_{c}"))
    return out


def check_part(name, part):
    vs = [v.co for v in part.bm.verts]
    lo, hi = min(v.z for v in vs), max(v.z for v in vs)
    w, d, h = P.CONTAINER
    if name.startswith("Container"):
        ok = max(abs(v.x) for v in vs) < w / 2 + 0.11 and max(abs(v.y) for v in vs) < d / 2 + 0.03 and lo > -h / 2 - 0.02 and hi < h / 2 + 0.09
        far = max(abs(v.x) for v in vs)
    else:
        far = max(v.x for v in vs)
        ok = {"Body": abs(lo) < 0.005 and abs(hi - P.HEAD_TOP - P.DOCK_TOP) < 0.80, "Engine": abs(lo + P.ENGINE_DROP) < 0.01 and hi < 0.02,
              "WingArm": abs(far - P.sockets("WingArm")["Leaf"][0][0]) < 0.10, "WingLeaf": abs(far - P.LEAF_STALK - P.LEAF[0] - 0.05) < 0.08}[name]
    if not ok:
        PROBLEMS.append(f"{part.name}: z de {lo:.3f} a {hi:.3f}, até x = {far:.3f}")


def check_all(parts):
    """O motor; os quatro tipos de contêiner em cada lugar; os painéis abrindo e girando; e a nave dobrada na carenagem do Jaburu."""
    def need(what, bad):
        if bad:
            PROBLEMS.append(f"{what}: {bad}")
    base = GV.merged([("Body", Matrix(), "")], parts)
    btree = BVHTree.FromBMesh(base)
    eng = GV.merged([("Engine", Tr((0, 0, P.GIMBAL_Z)), "")], parts)
    need("o motor toca no corpo", GV.hits(eng, btree, base, lambda q: (q - Vector((0, 0, P.GIMBAL_Z))).length < 0.21))
    eng.free()
    socks = P.sockets("Body")
    for kind in P.CONTAINERS:
        for k in range(6):
            q, yaw = socks[f"Container_{k + 1}"]
            c = GV.merged([(f"Container_{kind}", Tr(q) @ R(yaw, "Z"), "")], parts)
            need(f"o contêiner {kind} no lugar {k + 1} toca no corpo", GV.hits(c, btree, base))
            c.free()
    for load in (LOAD, ("Tank", "Open", "Pressurized", "Open", "Tank", "Livery")):
        cs = [GV.merged([x], parts) for x in transforms(load=load) if x[2].startswith("Container_")]
        for i in range(6):
            for j in range(i + 1, 6):
                need(f"os contêineres {i + 1} e {j + 1} se tocam", GV.hits(cs[i], BVHTree.FromBMesh(cs[j]), cs[j]))
        for c in cs:
            c.free()
    ship = GV.merged([x for x in transforms() if x[2] == "Body" or x[2].startswith("Container_")], parts)
    stree = BVHTree.FromBMesh(ship)
    q0 = Vector(socks["Wing_A"][0])
    for u, sun in [(k / 12, 0.0) for k in range(13)] + [(1.0, s) for s in (30.0, 60.0, 90.0, 135.0, 180.0)]:
        wing = GV.merged([x for x in transforms(u, sun) if x[2] == "Wing_A"], parts)
        need(f"painel {100 * u:.0f}% aberto, giro {sun:.0f}°, bate na nave", GV.hits(wing, stree, ship, lambda q: (q - q0).length < 0.15))
        wing.free()
    leaf = GV.merged([x for x in transforms(0.0) if x[0] == "WingLeaf"], parts)
    gap = min(stree.find_nearest(v.co)[3] for v in leaf.verts)
    print(f"Saúva: a folha dobrada passa a {100 * gap:.0f} cm dos contêineres")
    leaf.free()
    ship.free()
    base.free()
    # a nave dobrada na carenagem do Jaburu, presa no colar
    nose = {n: JB.make(n) for n in ("Collar", "Fairing_A", "Fairing_B")}
    shell = GV.merged([("Collar", Tr((0, 0, -J.PARTS["Collar"])), ""), ("Fairing_A", Matrix(), ""), ("Fairing_B", Matrix(), "")], nose)
    tree = BVHTree.FromBMesh(shell)
    whole = GV.merged(transforms(0.0), parts)
    wide = max(math.hypot(v.co.x, v.co.y) for v in whole.verts)
    gap = min(tree.find_nearest(v.co)[3] for v in whole.verts if v.co.z > 0.15)
    top = max(v.co.z for v in whole.verts)
    print(f"Saúva no Jaburu: raio de {wide:.2f} m dobrada (livre: {P.ENVELOPE_R:.2f}); a menor folga é de {100 * gap:.0f} cm; ela tem {top:.2f} m (o trecho reto vai a {J.FAIRING_CYL:.1f})")
    if gap < 0.05:
        PROBLEMS.append(f"não cabe na carenagem do Jaburu: folga de {gap:.3f} m")
    need("a nave toca na carenagem ou no colar", GV.hits(whole, tree, shell, lambda q: abs(q.z) < 0.03 and math.hypot(q.x, q.y) < P.RING[1] + 0.02))
    whole.free()
    shell.free()
    return nose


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


def review(objs):
    shoot = G.big_scene(objs)
    H = J.PARTS["Collar"]
    lift = Tr((0, 0, 2.0))
    socks = P.sockets("Body")

    def swap(items):
        """Um contêiner saindo do lugar 4, como o braço da estação o tira."""
        q, yaw = socks["Container_4"]
        a = math.radians(yaw)
        return [(n, Tr(out_of(a) * 1.6 + Vector((0, 0, 0.5))) @ m if g == "Container_4" else m, g) for n, m, g in items]

    def boom(n, g):
        if g.startswith("Container_"):
            q, _ = socks[g]
            return Vector((q[0], q[1], 0)).normalized() * 1.5
        return {"Engine": Vector((0, 0, -1.4)), "WingArm": Vector((0, 0, -0.2))}.get(n, Vector((0, 0, -0.2)) if g.startswith("Wing") else Vector())
    kinds = [(f"Container_{c}", Tr((0.0, -3.3 + 2.2 * k, P.CONTAINER[2] / 2)) @ R(-90, "Z"), "") for k, c in enumerate(P.CONTAINERS)]
    sets = {"nave": put(objs, transforms(1.0, 0.0), lift), "dobrada": put(objs, transforms(0.0), lift), "abrindo": put(objs, transforms(0.5), lift),
            "troca": put(objs, swap(transforms(1.0, 0.0)), lift), "conteineres": put(objs, kinds),
            "vazia": put(objs, transforms(1.0, 0.0, (None,) * 6), lift),
            "jaburu": put(objs, transforms(0.0), Tr((0, 0, H))) + put(objs, [(J.asset("Collar"), Matrix(), ""), (J.asset("Fairing_B"), Tr((0, 0, H)), "")]),
            "explodida": put(objs, [(n, Tr(boom(n, g)) @ m, g) for n, m, g in transforms(1.0, 0.0)], lift)}
    for g in sets.values():
        for o in g:
            o.hide_render = True
    only = next((a.split("=")[1].split(",") for a in sys.argv if a.startswith("--shots=")), [])
    shots = [("folha", (6.6, 1.4, 10.4), (5.3, 0.0, 5.2), 28, 0.1, "nave"), ("porta", (6.6, -2.2, 7.2), (1.8, 0.3, 6.4), 26, 0.1, "nave"), ("conves", (3.2, 2.4, 6.9), (0.0, 0.0, 5.3), 34, 0.3, "vazia"),
             ("nave", (21.0, -12.0, 12.0), (0.0, 0.0, 7.0), 34, 0.0), ("painel", (9.0, 6.0, 9.5), (4.5, 0.0, 5.2), 34, 0.0, "nave"),
             ("cabeca", (4.8, -2.6, 14.0), (0.3, 0.0, 12.3), 36, 0.1, "nave"), ("propulsao", (5.4, -3.6, 2.4), (0.0, 0.0, 4.0), 32, 0.3, "nave"),
             ("espinha", (5.0, 4.2, 9.8), (0.0, 0.0, 8.4), 34, 0.2, "vazia"), ("costas", (-16.0, 11.0, 11.0), (0.0, 0.0, 7.0), 34, 0.1, "nave"),
             ("troca", (14.0, 12.0, 9.0), (0.5, 0.5, 9.0), 34, 0.0), ("conteineres", (9.5, -1.0, 3.2), (0.0, 0.0, 1.5), 30, 0.1),
             ("dobrada", (14.0, -9.0, 10.0), (0.0, 0.0, 7.0), 34, 0.0), ("abrindo", (16.0, 10.0, 10.0), (0.0, 0.0, 7.0), 34, 0.0),
             ("jaburu", (13.0, 16.0, 10.0), (0.0, 0.0, 8.0), 34, 0.0), ("explodida", (22.0, -14.0, 12.0), (0.0, 0.0, 6.5), 34, 0.0)]
    for name, eye, aim, lens, light, *use in shots:
        if only and name not in only:
            continue
        group = sets[use[0] if use else name]
        for o in group:
            o.hide_render = False
        shoot(OUT / f"review_sauva_{name}.png", eye, aim, lens, light)
        for o in group:
            o.hide_render = True


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    artlib.reset_scene()
    OUT.mkdir(parents=True, exist_ok=True)
    G.use(G.P.SMALL)
    objs = {}

    def done(name, part, socks=(), save=True):
        obj = part.build(mirror_y=K.FBX_MIRROR_Y)
        for s, (q, yaw) in dict(socks).items():
            artlib.socket(obj, s, q, K.FBX_MIRROR_Y, math.radians(yaw))
        objs[name] = obj
        print(f"{name:30s} tri={artlib.triangle_count(obj):7d}  slots={[m.name for m in obj.data.materials]}")
        if save and "--no-export" not in args:
            export(obj)
        for c in obj.children:
            c.name = f"{name}:{c.name}"
    parts = {n: make(n) for n in P.PIECES}
    PROBLEMS.extend(encaixe.apart_report(transforms(), parts))
    for n, part in parts.items():
        check_part(n, part)
        PROBLEMS.extend(encaixe.report(part) + encaixe.loose_ends(part))
    nose = check_all(parts)
    for n, part in parts.items():
        done(P.asset(n), part, P.sockets(n))
    for n, part in nose.items():                # a ponta do Jaburu, só para as imagens
        done(J.asset(n), part, save=False)
    print(f"Saúva: {P.HEAD_TOP + P.DOCK_TOP:.2f} m, {sum(P.MASS.values()) / 1000:.1f} t, {P.delta_v():.0f} m/s cheia ({P.delta_v(0):.0f} sem carga), {P.container_volume():.0f} m³ nos contêineres")
    if PROBLEMS:
        print("Saúva fora das medidas:\n  " + "\n  ".join(PROBLEMS))
        if "--force" not in args:
            raise SystemExit(1)
    if "--review" in args:
        review(objs)


if __name__ == "__main__":
    main()
