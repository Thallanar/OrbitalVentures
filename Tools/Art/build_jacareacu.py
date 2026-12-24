"""Gera as peças do Jacaré-açu, a nave da viagem a Marte (SM_JacareAcu_*), e exporta um FBX por peça em Intermediate/Art/.

    blender -b -P Tools/Art/build_jacareacu.py               # só os FBX
    blender -b -P Tools/Art/build_jacareacu.py -- --no-export --check=pecas,paineis     # só algumas conferências, para rodar em partes
    blender -b -P Tools/Art/build_jacareacu.py -- --review   # FBX e Intermediate/Art/Imagens/revisao/naves/jacare-acu/review_jacareacu_*.png (--shots=a,b escolhe)

Os módulos são desenhados no sistema da nave montada (z = 0 na traseira da cauda) e descem para a origem de cada um. Confere o encaixe de cada peça,
as junções entre os módulos, os motores girando, os painéis abrindo e seguindo o Sol, as travas da sela, a porta, a antena e o encaixe da barriga, cada
módulo nas costas da Capivara, ela presa em cada face, o Jabuti no porto da cabeça, o espaço do Teiú no dorso, e cada módulo dobrado na carenagem da Sucuri. Medidas em jacareacu_params.py; regras em
docs/Arte/ContratoDeModelagem.md, seção Jacaré-açu.
"""

import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artlib  # noqa: E402
import build_capivara as BC  # noqa: E402
import build_gaviao as GV  # noqa: E402
import build_hangar as B  # noqa: E402
import build_jabuti as BJ  # noqa: E402
import build_rocket_parts as G  # noqa: E402
import build_ship_concepts as SC  # noqa: E402
import build_sucuri as BU  # noqa: E402
import capivara_params as CP  # noqa: E402
import croc_props as H  # noqa: E402
import encaixe  # noqa: E402
import jabuti_params as JP  # noqa: E402
import jacareacu_params as P  # noqa: E402
import kestrel9_params as K  # noqa: E402
import ship_props as X  # noqa: E402
import sucuri_params as S  # noqa: E402
from build_kestrel9 import export  # noqa: E402
from croc_props import R, adapter, at, belly_door, belly_ring, disc, drum, eyes, fill_port, flat, hatch, hatch_mount, hull, plate, pods, port_window, rail, rails, armor, sheet, stripe, surf, CREST_T, PLATES, WINDOWS  # noqa: E402
from lab_props import solid_lathe  # noqa: E402

OUT = B.OUT
PI, TAU = math.pi, 2 * math.pi
polar = X.polar
PROBLEMS = []
Tr = Matrix.Translation


# --- O casco ---------------------------------------------------------------------------------------------------------------------------------------------

def dock_at(p, z, way):
    """O encaixe de uma face: `way` +1 olha para o focinho, e −1 para a cauda, girado para as pétalas dos dois se cruzarem."""
    p.transformed(Tr((P.FACE_X, 0.0, z)) @ (Matrix() if way > 0 else R(180, "Y")), lambda: X.dock(p, 0.0, P.DOCK_R))


def face(p, z, way, rng):
    """Uma face de acoplamento, no plano z: a borda que toca a do outro módulo, a parede do rebaixo, o fundo com as nervuras, o encaixe no meio, as
    linhas que passam de um módulo ao outro e as travas do lado de fora, só no dorso (na barriga elas queimariam)."""
    zi = z - way * P.RECESS
    up = Vector((0, 0, way))
    for t0, t1 in zip(H.FULL, H.FULL[1:]):           # a borda, com a junta de vedação no meio, e a parede do rebaixo
        a, b = at(z, t0), at(z, t1)
        c, d = at(z, t0, 0.0, P.RIM), at(z, t1, 0.0, P.RIM)
        p.quad([a, b, d, c], "Metal", normal=up)
        e, f = Vector((c.x, c.y, zi)), Vector((d.x, d.y, zi))
        p.quad([c, d, f, e], "Body", normal=-(c + d))
        p.quad([e, f, Vector((P.FACE_X, 0, zi))], "Dark", normal=up)
    dock_at(p, zi, way)
    c = Vector((P.FACE_X, 0, zi))
    for k in range(12):                          # as nervuras do fundo, do colar do encaixe até a parede
        t = TAU * (k + 0.5) / 12
        d = Vector((math.cos(t), math.sin(t), 0))
        far = next(q for q in (r / 50 for r in range(40, 220)) if (lambda v: (abs(v.x) / (P.BOTTOM if v.x > 0 else P.TOP)) ** P.POWER + (abs(v.y) / P.HALF) ** P.POWER > (P.RIM - 0.01) ** P.POWER)(c + d * q))
        if all(abs((c + d * r).y - y) > 0.34 or abs((c + d * r).x - P.FACE_X) > 0.34 for y, _ in P.COUPLINGS for r in (1.4, 1.6, 1.8, 2.0)):
            p.beam(c + d * 0.72 + up * 0.03, c + d * far + up * 0.03, 0.09, "Metal", height=0.08, up=up)
    for y, slot in P.COUPLINGS:                  # as linhas entre os módulos: as duas pontas se tocam no plano da junção
        q = Vector((P.FACE_X, y, zi))
        disc(p, q - up * 0.01, up, 0.24, 0.07, "Metal", 36)
        disc(p, q + up * 0.05, up, 0.15, P.RECESS - 0.05, slot, 36)
        for k in range(8):
            a = TAU * k / 8
            p.tube(q + Vector((0.20 * math.cos(a), 0.20 * math.sin(a), 0)) + up * 0.055, q + Vector((0.20 * math.cos(a), 0.20 * math.sin(a), 0)) + up * 0.085, 0.016, "Dark", 6, caps=True, smooth=False)
    for t in LATCH_T:                            # as travas da junção: meia caixa em cada módulo
        m = surf(z - way * 0.30, t)
        p.transformed(m, lambda: (p.box((0.03, 0, 0.13 * way), (0.12, 0.26, 0.34), "Accent" if way > 0 else "Metal"), p.box((0.095, 0, 0.13 * way), (0.012, 0.16, 0.22), "Dark")))


LATCH_T = tuple(PI + s * a for s in (-1, 1) for a in (0.245, 0.78, 1.21, 1.45))


# --- A cauda -------------------------------------------------------------------------------------------------------------------------------------------------

def stern(p):
    """A traseira: a borda, a parede do vão, a placa dos motores com os anéis e as linhas de propelente, e os parafusos da separação."""
    zp, k = P.PLATE_Z, 0.90
    down = Vector((0, 0, -1))
    for t0, t1 in zip(H.FULL, H.FULL[1:]):
        a, b, c, d = at(0, t0), at(0, t1), at(0, t0, 0, k), at(0, t1, 0, k)
        p.quad([a, b, d, c], "Metal", normal=down)
        e, f = Vector((c.x, c.y, zp)), Vector((d.x, d.y, zp))
        p.quad([c, d, f, e], "Body", normal=-(c + d))
        p.quad([e, f, Vector((P.ENGINE_X, 0, zp))], "Dark", normal=down)
    for y in P.ENGINE_Y:
        c = Vector((P.ENGINE_X, y, zp))
        p.transformed(Tr(c), lambda: solid_lathe(p, [(0.0, P.GIMBAL_Z - zp - 0.02), (0.25, P.GIMBAL_Z - zp - 0.02), (0.36, -0.03), (0.36, 0.02), (0.0, 0.02)], "Metal", 40))
        for s in (-1, 1):
            q = c + Vector((s * 0.74, 0.0, 0.01))
            disc(p, q, down, 0.12, 0.04, "Metal", 24)
            disc(p, q, down, 0.075, 0.09, "GlossSilver" if s > 0 else "Accent", 24)
    for y in (-0.71, 0.71):                      # as vigas da estrutura de empuxo, entre os motores
        x0, x1 = H.bay_span(1, y)
        p.beam((x0, y, zp - 0.03), (x1, y, zp - 0.03), 0.09, "Metal", height=0.08, up=down)
    for s in (-1, 1):
        x = P.ENGINE_X + s * 1.02
        y0, y1 = H.bay_span(0, x)
        p.beam((x, y0, zp - 0.025), (x, y1, zp - 0.025), 0.07, "Metal", height=0.06, up=down)
    for t in H.FULL[::6]:
        q = at(0.05, t)
        n = surf(0.05, t).col[0].xyz
        p.tube(q - n * 0.01, q + n * 0.022, 0.016, "Dark", 6, caps=True, smooth=False)


def shoulder(p, z):
    """Os ombros dos painéis: a base no casco e o tambor onde o braço gira."""
    for s in (-1, 1):
        y = P.side_y(z, P.WING_X)
        M = Tr((P.WING_X, s * y, z)) @ R(90 * s, "Z")
        p.transformed(M, lambda: (p.box((-0.005, 0, 0), (0.08, 0.80, 0.62), "Metal"),
                                  p.tube((-0.05, 0, 0), (0.05, 0, 0), 0.19, "Accent", 36, caps=True), p.tube((0.04, 0, 0), (0.065, 0, 0), 0.13, "Metal", 30, caps=True),
                                  [p.tube((0.030, 0.33 * a, 0.24 * b), (0.050, 0.33 * a, 0.24 * b), 0.018, "Dark", 6, caps=True, smooth=False) for a in (-1, 1) for b in (-1, 1)]))
        for dz in (-1.10, -1.95, -2.70):         # os batentes onde a pilha dobrada encosta, com a borracha
            x = P.WING_X - 0.30                  # do lado do dorso: na barriga ficam as telhas
            top, low = P.side_y(z + dz, P.WING_X) + 0.105, P.side_y(z + dz, x)
            p.box((x, s * (top + low - 0.05) / 2, z + dz), (0.16, top - low + 0.03, 0.16), "Metal")
            p.box((x, s * (top - 0.005), z + dz), (0.12, 0.02, 0.12), "Dark")


def tail(p):
    rng = B.seeded("jacareacu-cauda")
    z0, z1 = P.MODULES["Tail"]
    hull(p, z0, z1, rng, P.BAY_Z["Tail"])
    stern(p)
    face(p, z1, 1, rng)
    for k, z in enumerate((3.55, 4.45, 5.35)):   # a cauda do jacaré: a crista dupla, que vira uma só mais à frente
        for s in (-1, 1):
            plate(p, z, PI + s * 0.17, 0.38, 0.13, 0.24 + 0.05 * k, "GlossWhite", "escudo", rng)
    armor(p, [6.75 + 1.68 * k for k in range(5)], "radiador", rng)
    rails(p, (6.1, 8.4, 10.9, 13.9))
    stripe(p, 5.6, 14.5)
    shoulder(p, P.WING_Z["Tail"])
    fill_port(p, 12.6, 1)
    fill_port(p, 12.6, -1)
    pods(p, 1.5, [PI + s * a for s in (-1, 1) for a in (0.62, 1.32)])
    for s in (-1, 1):                            # os respiros dos tanques
        for z in (2.6, 5.4):
            p.transformed(surf(z, PI + s * 1.12) @ Tr((-0.01, 0, 0)), lambda: X.vent(p, flat, 0.0, 0.0, "Accent" if z < 4 else "Livery"))
    x = -P.section(P.ANTENNA_Z)[1]               # o mastro da antena
    p.tube((x + 0.12, 0, P.ANTENNA_Z), (x - P.ANTENNA_MAST + 0.07, 0, P.ANTENNA_Z), 0.075, "Metal", 24, caps=True)
    p.tube((x + 0.12, 0, P.ANTENNA_Z), (x - 0.08, 0, P.ANTENNA_Z), 0.17, "Accent", 32, caps=True)
    for a in range(4):
        d = Vector((0, math.cos(PI / 4 + PI / 2 * a), math.sin(PI / 4 + PI / 2 * a)))
        c = Vector((0, 0, P.ANTENNA_Z)) + d * 0.42
        p.beam((-P.section(c.z)[1] + 0.03, c.y, c.z), Vector((x - 0.30, 0, P.ANTENNA_Z)) + d * 0.05, 0.04, "Metal")


# --- O meio ------------------------------------------------------------------------------------------------------------------------------------------------------

def saddle(p):
    """A sela do Teiú: a placa sobre os pés, o encaixe no meio com o túnel até a habitação, os garfos das almofadas e as luzes do encontro."""
    w, L, t = P.SADDLE
    zc, xt = P.SADDLE_Z, -P.SADDLE_TOP
    p.box((xt + t / 2, 0, zc), (t, w, L), "Metal")
    p.box((xt - 0.001, 0, zc), (0.004, w - 0.30, L - 0.30), "Dark")
    p.tube((xt + t - 0.01, 0, zc), (-P.TOP + 0.10, 0, zc), 0.66, "Body", 56, caps=True)         # o túnel da tripulação
    for z in (0.18, 0.30):
        p.tube((xt + z, 0, zc), (xt + z + 0.03, 0, zc), 0.68, "Metal", 56, caps=True)
    for y in (-1.02, 1.02):
        for dz in (-1.62, -0.90, 0.90, 1.62):    # os pés, até a pele curva
            x = P.back_x(zc + dz, y)
            p.box(((xt + t + x) / 2 + 0.02, y, zc + dz), (x - xt - t + 0.08, 0.15, 0.15), "Metal")
        for a, b in ((-1.62, -0.90), (0.90, 1.62)):                                              # as diagonais entre os pés
            p.beam((xt + t + 0.02, y, zc + a), (P.back_x(zc + b, y) - 0.02, y, zc + b), 0.06, "Metal")
    for y in (-P.LATCH_Y, P.LATCH_Y):            # os garfos onde cada almofada gira
        for dz in (-P.LATCH_DZ, P.LATCH_DZ):
            s = math.copysign(1, y)
            p.box((xt + 0.13, y - s * 0.16, zc + dz), (0.14, 0.06, 0.40), "Metal")
            for e in (-0.135, 0.135):
                p.box((xt + 0.02, y - s * 0.05, zc + dz + e), (0.20, 0.24, 0.05), "Accent")
            p.tube((xt + 0.02, y, zc + dz - 0.165), (xt + 0.02, y, zc + dz + 0.165), 0.025, "GlossSilver", 12, caps=True)
    for y, dz in ((-0.95, 0.0), (0.95, 0.0), (0.0, -1.55), (0.0, 1.55)):
        p.box((xt - 0.008, y, zc + dz), (0.02, 0.12 if y else 0.34, 0.34 if y else 0.12), "LightPanel")
    p.box((xt - 0.04, 0.62, zc - 1.05), (0.10, 0.44, 0.30), "GlossWhite")                       # o engate de força, dados e propelente do Teiú
    for k in range(3):
        p.tube((xt - 0.08, 0.49 + 0.13 * k, zc - 1.05), (xt - 0.105, 0.49 + 0.13 * k, zc - 1.05), 0.035, ("Accent", "Livery", "Dark")[k], 12, caps=True)
    p.transformed(Tr((xt, 0, zc)) @ R(-90, "Y"), lambda: X.dock(p, 0.0, P.DOCK_R))


def mid(p):
    rng = B.seeded("jacareacu-meio")
    z0, z1 = P.MODULES["Mid"]
    hull(p, z0, z1, rng, P.BAY_Z["Mid"])
    face(p, z0, -1, rng)
    face(p, z1, 1, rng)
    armor(p, [16.25 + 1.68 * k for k in range(8)], "agua", rng, P.CREST_GAP)
    rails(p, (15.8, 18.2, 20.6, 22.4))
    rails(p, (26.8, 28.0, 29.2))
    stripe(p, 15.5, 29.5)
    saddle(p)
    rest(p)
    shoulder(p, P.WING_Z["Mid"])
    for s in (-1, 1):                            # as vigias da habitação, no lado, abaixo da faixa, e os respiros
        for z in (22.6, 24.0):
            port_window(p, z, PI / 2 * s + s * 0.10, 0.21)
        p.transformed(surf(17.2, PI / 2 * s + s * 0.14) @ Tr((-0.01, 0, 0)), lambda: X.vent(p, flat, 0.0, 0.0, "Livery"))


# --- A cabeça ------------------------------------------------------------------------------------------------------------------------------------------------

def top_port(p):
    """O porto do dorso: o colar que sai do casco inclinado, com o encaixe em cima, as luzes e os corrimãos."""
    x, z = -P.section(P.PORT_Z)[1] - P.PORT_H, P.PORT_Z
    def build():
        solid_lathe(p, [(0.0, -0.80), (0.90, -0.80), (0.90, -0.14), (0.82, 0.0), (0.0, 0.0)], "GlossWhite", 64)
        solid_lathe(p, [(0.89, -0.22), (0.925, -0.20), (0.925, -0.15), (0.89, -0.13)], "Accent", 64)
        for k in range(4):
            q = polar(0.775, PI / 4 + PI / 2 * k, 0.006)
            p.tube((q[0], q[1], -0.01), (q[0], q[1], 0.02), 0.045, "LightPanel", 14, caps=True)
        X.dock(p, 0.0, P.DOCK_R)
    p.transformed(Tr((x, 0, z)) @ R(-90, "Y"), build)


def head(p):
    rng = B.seeded("jacareacu-cabeca")
    z0, z1 = P.MODULES["Head"]
    hull(p, z0, z1, rng, P.BAY_Z["Head"])
    H.snout(p, z1, P.TIP)
    face(p, z0, -1, rng)
    plate(p, 31.05, PI, 0.55, CREST_T, 0.36, "Accent", "escudo", rng)
    for s in (-1, 1):
        plate(p, 31.05, PI + s * 0.52, 0.50, 0.19, 0.25, "GlossWhite", "agua", rng)
        for z in P.WINDOWS_Z:
            port_window(p, z, PI / 2 * s + s * 0.52, 0.27)
        t = PI + s * 0.62                        # as narinas: os jatos da ponta
        p.transformed(surf(41.0, t) @ Tr((-0.012, 0, 0)), lambda: X.rcs(p, flat, 0.0, 0.0, 1.1))
        p.transformed(surf(39.3, PI / 2 * s + s * 0.30) @ Tr((-0.015, 0, 0)), lambda: X.rcs(p, flat, 0.0, 0.0, 1.3))
        for z in (37.3, 37.75):                  # os faróis, embaixo dos olhos
            p.transformed(surf(z, PI + s * 0.66), lambda: (p.box((0.01, 0, 0), (0.12, 0.30, 0.22), "Metal"), p.box((0.073, 0, 0), (0.008, 0.24, 0.16), "LightPanel")))
        o = surf(38.9, PI + s * 0.10).col[0].xyz
        rail(p, [at(z, PI + s * 0.22) for z in (37.4, 38.6, 39.8)], lambda _: o, off=0.08, r=0.016)
    eyes(p)
    top_port(p)
    hatch_mount(p)


# --- As peças que se movem -----------------------------------------------------------------------------------------------------------------------------------------

def engine(p):
    X.engine(p, P.ENGINE[0], P.ENGINE[1], (0.0, 0.0, 0.0), 4, True)


def wing_arm(p):
    """O braço do painel: o tambor que gira na ponta do ombro, as duas forquilhas e o pino da primeira dobradiça. O pivô é a dobradiça, com +X para fora."""
    back, w = P.WING_OUT - 0.065, P.PANEL_W
    p.tube((-back, 0, 0), (-0.062, 0, 0), 0.115, "GlossSilver", 32, caps=True)
    p.beam((-0.074, -w * 0.45, 0), (-0.074, w * 0.45, 0), 0.026, "Metal", height=0.10)
    for y in (-w * 0.44, -w * 0.20, w * 0.20, w * 0.44):
        p.box((-0.034, y, 0), (0.068, 0.035, 0.024), "Metal")
    p.tube((0, -w * 0.455, 0), (0, w * 0.455, 0), 0.0115, "GlossSilver", 14, caps=True)


def panel(k):
    return lambda p: X.leaf_panel(p, B.seeded(f"jacareacu{k}"), P.PANEL_W, P.PANEL_L, P.PANEL_GAP, P.PANEL_MID[k], P.PANEL_PIN.get(k))


def latch(p):
    """Uma almofada da sela: o olhal no pino (eixo Z), a haste para +X e o rolo de borracha na ponta, que encosta nas telhas da barriga do Teiú."""
    h, r = P.LATCH_H, P.CUSHION_R
    drum(p, (0, 0, -0.105), (0, 0, 0.105), 0.055, "Metal", 24)
    p.box(((h - r) / 2, 0, 0), (h - r - 0.02, 0.085, 0.17), "Accent")
    for z in (-0.089, 0.089):
        p.box(((h - r) / 2, 0, z), (h - 0.26, 0.05, 0.010), "Metal")
    p.box((h - r - 0.055, 0, 0), (0.05, 0.16, 0.34), "Metal")
    for z in (-0.155, 0.155):                    # o garfo do rolo
        p.box((h - r - 0.01, 0, z), (0.10, 0.06, 0.022), "Metal")
    drum(p, (h - r, 0, -0.140), (h - r, 0, 0.140), r, "Dark", 40)
    p.tube((h - r, 0, -0.175), (h - r, 0, 0.175), 0.020, "GlossSilver", 12, caps=True)


def rest(p):
    """O apoio de trás do Teiú, sobre a primeira placa da crista: a base, os quatro pés inclinados, a travessa e a almofada, que encosta nas telhas."""
    z, w = P.REST_Z, P.REST_W
    x0, x1 = -(P.TOP + 0.34), -(P.SADDLE_TOP + P.CARRY_GAP) + 0.018       # o topo da placa e as telhas da barriga
    p.box((x0 - 0.015, 0, z), (0.06, 1.00, 0.80), "Metal")
    for s in (-1, 1):
        for e in (-1, 1):
            p.beam((x0 - 0.02, s * 0.42, z + e * 0.32), (x1 + 0.13, s * 0.46, z + e * 0.10), 0.07, "Metal")
            p.tube((x0 - 0.04, s * 0.34, z + e * 0.30), (x0 - 0.065, s * 0.34, z + e * 0.30), 0.022, "Dark", 6, caps=True, smooth=False)
        p.beam((x0 - 0.05, s * 0.43, z), (x1 + 0.13, -s * 0.40, z), 0.045, "GlossSilver")
    p.box((x1 + 0.115, 0, z), (0.07, w, 0.30), "Accent")
    p.box((x1 + 0.040, 0, z), (0.08, w - 0.06, 0.26), "Dark")


def antenna(p):
    """A antena de Marte: a junta que gira em volta do mastro (eixo X local), o cotovelo e o prato, que olha 55° para o lado do +Z."""
    p.tube((-0.07, 0, 0), (0.09, 0, 0), 0.105, "Accent", 32, caps=True)
    p.tube((0.06, 0, 0), (0.24, 0, 0), 0.055, "Metal", 20, caps=True)
    p.tube((0.24, -0.10, 0), (0.24, 0.10, 0), 0.075, "Metal", 24, caps=True)
    X.dish(p, Tr((0.24, 0, 0)) @ R(35, "Y") @ Tr((0, 0, 0.42)), P.ANTENNA_DISH, 0.42)


SHIP = {"Tail": tail, "Mid": mid, "Head": head}
MAKE = {"Engine": engine, "WingArm": wing_arm, **{f"WingPanel_{k}": panel(k) for k in range(1, P.LEAVES + 1)}, "SaddleLatch": latch, "Hatch": hatch, "Antenna": antenna, "BellyDoor_A": belly_door(1), "BellyDoor_B": belly_door(-1), "BellyRing": belly_ring,
        **{a: adapter(P.ADAPTERS[a], P.MODULES["Tail" if a == "AdapterTail" else "Mid"][0], a) for a in P.ADAPTERS}}


def make(name):
    H.use(P)
    part = artlib.Part(P.asset(name))
    if name in SHIP:
        PLATES.clear()
        WINDOWS.clear()
        SHIP[name](part)
        PROBLEMS.extend(H.window_plate_clash(part.name))         # as janelas longe das placas
        for v in part.bm.verts:
            v.co.z -= P.MODULES[name][0]
    else:
        MAKE[name](part)
    return part


# --- Montagem -------------------------------------------------------------------------------------------------------------------------------------------------------

def module_items(part, wings=1.0, sun=0.0, latches=0.0, door=0.0, spin=0.0, gimbal=(0.0, 0.0), belly=0.0):
    """[(peça, matriz, grupo)] de um módulo, no sistema dele. `wings`: 0 dobrados, 1 abertos; `sun`: graus dos painéis; `latches` e `door`: 0 fechados,
    1 abertos; `spin`: graus da antena; `gimbal`: graus dos motores em X e Y;
    `belly`: o encaixe da barriga, de 0 (fechado) a 1 (as portas recuam no primeiro terço, correm no segundo, e o anel sai no último)."""
    step = lambda k: min(1.0, max(0.0, 3 * belly - k))  # noqa: E731
    out = [(part, Matrix(), part)]
    for sock, (q, yaw) in P.sockets(part).items():
        m = Tr(q) @ R(yaw, "Z")
        if sock.startswith("Engine_"):
            out.append(("Engine", m @ R(gimbal[0], "X") @ R(gimbal[1], "Y"), sock))
        elif sock.startswith("Wing_"):
            m = m @ R(sun if sock == "Wing_A" else -sun, "X")
            out.append(("WingArm", m, f"{part}:{sock}"))
            for k in range(1, P.LEAVES + 1):
                host = "WingArm" if k == 1 else f"WingPanel_{k - 1}"
                m = m @ Tr(P.sockets(host)[f"Panel_{k}"][0]) @ R(P.PANEL_FOLD[k] * (1 - wings), "Y")
                out.append((f"WingPanel_{k}", m, f"{part}:{sock}"))
        elif sock.startswith("Latch_"):          # abertas, deitam para fora: para +Y nas duas primeiras, para −Y nas outras
            out.append(("SaddleLatch", m @ R((-90.0 if sock in ("Latch_1", "Latch_2") else 90.0) * latches, "Z"), sock))
        elif sock == "Hatch":
            out.append(("Hatch", m @ R(P.HATCH_OPEN * door, "Z"), sock))
        elif sock.startswith("BellyDoor_"):
            out.append((sock, m @ Tr((-P.DOOR_IN * step(0), (1 if sock[-1] == "A" else -1) * P.DOOR_SIDE * step(1), 0)), sock))
        elif sock == "BellyRing":
            out.append((sock, m @ Tr((P.RING_IN + (P.RING_OUT - P.RING_IN) * step(2), 0, 0)), sock))
        elif sock == "Antenna":
            out.append(("Antenna", m @ R(spin, "X"), sock))
    return out


def transforms(**pose):
    """A nave montada, com z = 0 na traseira da cauda."""
    return [(n, Tr((0, 0, P.MODULES[part][0])) @ m, g) for part in P.MODULES for n, m, g in module_items(part, **pose)]


def capivara_at(part, sock):
    """A Capivara presa pelo focinho numa face de um módulo (no sistema do módulo): o eixo dela para fora da face."""
    q, _ = P.sockets(part)[sock]
    turn = {"Dock_Front": R(180, "Y"), "Dock_Rear": Matrix(), "Dock_Top": R(90, "Y")}[sock]
    way = {"Dock_Front": (0, 0, 1), "Dock_Rear": (0, 0, -1), "Dock_Top": (-1, 0, 0)}[sock]
    return Tr(Vector(q) + Vector(way) * P.DOCK_GAP) @ turn @ Tr((0, 0, -CP.NOSE_Z))


def capivara_items(part, sock):
    return [(f"Capivara:{n}", capivara_at(part, sock) @ m, g) for n, m, g in BC.transforms()]


def capivara_under(part, k, **pose):
    """A Capivara com o módulo nas costas: ela embaixo da barriga, os dois com o focinho para o mesmo lado, e o anel do módulo na junta do berço k (0 a 2)."""
    z = P.BAY_Z[part] - P.MODULES[part][0]
    m = Tr((P.BOTTOM + P.CARRY_GAP + CP.CRADLE_TOP, 0, z)) @ R(180, "Z") @ Tr((0, 0, -CP.CRADLE_Z[k]))
    return [(f"Capivara:{n}", m @ t, g) for n, t, g in BC.transforms(**pose)]


TOW = {"Tail": 1, "Mid": 1, "Head": 0}          # o berço em que cada módulo viaja na montagem


def jabuti_items():
    q, _ = P.sockets("Head")["Dock_Top"]
    m = Tr(Vector(q) + Vector((-P.DOCK_GAP, 0, 0))) @ R(90, "Y") @ Tr((0, 0, -JP.SERVICE_H - JP.CAPSULE_H))
    return [(f"Jabuti:{n}", m @ t, "Jabuti") for n, t, _ in BJ.transforms()]


# --- Conferências -----------------------------------------------------------------------------------------------------------------------------------------------------

def need(what, bad):
    if bad:
        PROBLEMS.append(f"{what}: {bad}")


def check_part(name, part):
    PROBLEMS.extend(encaixe.report(part) + encaixe.loose_ends(part))
    vs = [v.co for v in part.bm.verts]
    lo, hi = min(v.z for v in vs), max(v.z for v in vs)
    far = max(v.x for v in vs)
    if name in P.MODULES:
        z0, z1 = P.MODULES[name]
        want = (0.0 if name == "Tail" else P.RECESS - P.DOCK_TOP, z1 - z0 + (P.TIP if name == "Head" else P.DOCK_TOP - P.RECESS))
        ok = abs(lo - want[0]) < 0.03 and abs(hi - want[1]) < 0.03
    elif name in P.ADAPTERS:
        ok = abs(lo) < 0.005 and abs(hi - P.ADAPTERS[name]) < 0.005
    elif name in P.LEAF:
        ok = abs(far - P.STEP) < 0.03
    else:
        ok = {"Engine": abs(lo + P.ENGINE_DROP) < 0.01, "WingArm": far < 0.02, "SaddleLatch": abs(far - P.LATCH_H) < 0.01, "BellyDoor_A": 0.0 < far < 0.03, "BellyDoor_B": 0.0 < far < 0.03, "BellyRing": abs(far) < 0.002, "Hatch": abs(hi - P.HATCH[1] / 2 - 0.03) < 0.01, "Antenna": True}[name]
    if not ok:
        PROBLEMS.append(f"{part.name}: z de {lo:.3f} a {hi:.3f}, até x = {far:.3f}")


def dock_zone(q, axis, r=None):
    """Os pontos do encontro de dois encaixes: ali as pétalas se cruzam e os anéis macios se tocam, como devem."""
    q = Vector(q)
    r = r or P.DOCK_R * 1.15
    return lambda c: (lambda d: -0.05 < d.dot(Vector(axis)) < P.DOCK_GAP + 0.05 and (d - Vector(axis) * d.dot(Vector(axis))).length < r)(c - q)


def check_joints(parts):
    """Os módulos juntos: os encaixes se cruzam só no meio, as bordas, as linhas e as travas se tocam sem atravessar."""
    for a, b in (("Tail", "Mid"), ("Mid", "Head")):
        z = P.MODULES[a][1] - P.MODULES[a][0]
        ma, mb = GV.merged([(a, Matrix(), "")], parts), GV.merged([(b, Tr((0, 0, z)), "")], parts)
        skip = dock_zone((P.FACE_X, 0, z - P.RECESS), (0, 0, 1))
        need(f"{a} e {b} se atravessam na junção", GV.hits(mb, BVHTree.FromBMesh(ma), ma, lambda c: skip(c) or abs(c.z - z) < 0.003))
        ma.free()
        mb.free()


def check_wings(parts):
    """Os painéis abrindo em doze passos e girando, contra o módulo e entre as folhas."""
    for part in P.WING_Z:
        body = GV.merged([x for x in module_items(part, latches=1.0) if ":Wing_" not in x[2]], parts)
        tree = BVHTree.FromBMesh(body)
        low = 9.9
        for u, sun in [(k / 12, 0.0) for k in range(13)] + [(1.0, a) for a in range(-180, 181, 15)]:
            for sock in ("Wing_A", "Wing_B"):
                items = [x for x in module_items(part, u, sun) if x[2].endswith(sock)]
                leaves = [GV.merged([x], parts) for x in items]
                label = f"{part}, {sock}, {100 * u:.0f}% aberto, giro {sun:.0f}°"
                for (name, m, _), bm in zip(items, leaves):
                    pivot = Vector(P.sockets(part)[sock][0])
                    need(f"{label}: {name} bate no casco", GV.hits(bm, tree, body, (lambda c: (c - pivot).length < 0.25) if name == "WingArm" else lambda c: False))
                    if u == 0 and name != "WingArm":
                        low = min(low, min(tree.find_nearest(v.co)[3] for v in bm.verts))
                for i in range(1, len(items)):
                    inv = items[i][1].inverted()             # o pino entre a folha e a anterior é o eixo Y dela
                    need(f"{label}: {items[i][0]} atravessa {items[i - 1][0]}",
                         GV.hits(leaves[i], BVHTree.FromBMesh(leaves[i - 1]), leaves[i - 1], lambda c, inv=inv: (lambda q: math.hypot(q.x, q.z) < 0.055)(inv @ c)))
                    for j in range(i - 1) if u == 0 else ():
                        need(f"{label}: {items[i][0]} atravessa {items[j][0]}", GV.hits(leaves[i], BVHTree.FromBMesh(leaves[j]), leaves[j]))
                for bm in leaves:
                    bm.free()
        print(f"Jacaré-açu: os painéis dobrados do módulo {part} ficam a {100 * low:.1f} cm do casco")
        body.free()


def check_moving(parts):
    """Os motores, a antena, as travas e a porta, em todo o curso."""
    for part in P.MODULES:
        body = GV.merged([(part, Matrix(), "")], parts)
        tree = BVHTree.FromBMesh(body)
        if part == "Tail":
            for g in [(a, b) for a in (-6.0, 0.0, 6.0) for b in (-6.0, 0.0, 6.0)]:
                es = [GV.merged([x], parts) for x in module_items(part, gimbal=g) if x[0] == "Engine"]
                for k, e in enumerate(es):
                    q = Vector(P.sockets(part)[f"Engine_{k + 1}"][0])
                    need(f"motor {k + 1} a {g}: bate na cauda", GV.hits(e, tree, body, lambda c: (c - q).length < 0.36))
                    gap = min(tree.find_nearest(v.co)[3] for v in e.verts)
                    if gap > 0.02:
                        PROBLEMS.append(f"motor {k + 1}: a {100 * gap:.0f} cm da placa")
                    if k:
                        need(f"motores {k} e {k + 1} a {g} se tocam", GV.hits(e, BVHTree.FromBMesh(es[k - 1]), es[k - 1]))
                for e in es:
                    e.free()
        for u in [k / 8 for k in range(9)]:
            for name, m, sock in module_items(part, latches=u, door=u, spin=360 * u):
                if name not in ("SaddleLatch", "Hatch", "Antenna"):
                    continue
                bm = GV.merged([(name, m, "")], parts)
                q = m.translation.copy()
                near = {"SaddleLatch": lambda c: math.hypot(c.x - q.x, c.y - q.y) < 0.07, "Hatch": lambda c: math.hypot(c.x - q.x, c.y - q.y) < 0.11,
                        "Antenna": lambda c: (c - q).length < 0.13}[name]
                need(f"{sock} {100 * u:.0f}%: bate no casco", GV.hits(bm, tree, body, near))
                bm.free()
        for u in [k / 12 for k in range(13)]:    # o encaixe da barriga: as portas e o anel contra o casco e entre si
            items = [x for x in module_items(part, belly=u) if x[0].startswith("Belly")]
            ms = {x[0]: GV.merged([x], parts) for x in items}
            for n, bm in ms.items():
                need(f"{part}: {n} a {100 * u:.0f}% bate no casco", GV.hits(bm, tree, body))
            for a, b in (("BellyDoor_A", "BellyDoor_B"), ("BellyRing", "BellyDoor_A"), ("BellyRing", "BellyDoor_B")):
                need(f"{part}: {a} e {b} a {100 * u:.0f}% se tocam", GV.hits(ms[a], BVHTree.FromBMesh(ms[b]), ms[b]))
            for bm in ms.values():
                bm.free()
        body.free()


def check_guests(parts, guests):
    """A Capivara em cada face e no porto, o Jabuti no porto com a nave montada, e o espaço do Teiú sobre o dorso."""
    allp = {**parts, **guests}
    for part, sock in (("Tail", "Dock_Front"), ("Mid", "Dock_Rear"), ("Mid", "Dock_Front"), ("Head", "Dock_Rear"), ("Head", "Dock_Top")):
        ship = GV.merged(module_items(part, 0.0), parts)
        tug = GV.merged(capivara_items(part, sock), allp)
        q = P.sockets(part)[sock][0]
        axis = {"Dock_Front": (0, 0, 1), "Dock_Rear": (0, 0, -1), "Dock_Top": (-1, 0, 0)}[sock]
        bad = GV.hits(tug, BVHTree.FromBMesh(ship), ship, dock_zone(q, axis))
        print(f"Jacaré-açu: a Capivara em {part}.{sock}: {'cabe' if not bad else 'bate em ' + str(bad[:2])}")
        need(f"a Capivara em {part}.{sock} bate", bad)
        ship.free()
        tug.free()
    ship = GV.merged(transforms(latches=0.0), parts)
    tree = BVHTree.FromBMesh(ship)
    jab = GV.merged([(n, Tr((0, 0, P.MODULES["Head"][0])) @ m, g) for n, m, g in jabuti_items()], allp)
    q = Vector(P.sockets("Head")["Dock_Top"][0]) + Vector((0, 0, P.MODULES["Head"][0]))
    bad = GV.hits(jab, tree, ship, dock_zone(q, (-1, 0, 0)))
    print(f"Jacaré-açu: o Jabuti no porto da cabeça: {'cabe' if not bad else 'bate em ' + str(bad[:2])}")
    need("o Jabuti no porto da cabeça bate", bad)
    fore = min(v.co.z for v in jab.verts)
    print(f"Jacaré-açu: com o Jabuti no porto, ele começa em z = {fore:.1f} m, e o espaço do Teiú acaba em {P.GUEST_Z[1]:.1f}")
    if fore < P.GUEST_Z[1]:
        PROBLEMS.append("o Jabuti no porto invade o espaço do Teiú")
    jab.free()
    ship.free()
    solid = GV.merged([x for x in transforms() if x[0] != "SaddleLatch"], parts)
    high = [v.co for v in solid.verts if P.GUEST_Z[0] < v.co.z < P.GUEST_Z[1] and v.co.x < P.GUEST_X - 0.13
            and math.hypot(v.co.y, v.co.z - P.SADDLE_Z) > P.DOCK_R * 1.15 and not (abs(v.co.z - P.REST_Z) < 0.45 and abs(v.co.y) < P.REST_W / 2 + 0.01 and v.co.x > -(P.SADDLE_TOP + P.CARRY_GAP))]
    need("passa do plano da sela, onde o Teiú fica", [tuple(round(c, 2) for c in q) for q in high[:3]])
    solid.free()


def check_carry(parts, guests, modules):
    """Cada módulo nas costas da Capivara, sozinho, em cada berço, e, no berço da montagem, já encostado nos outros. O anel assenta na junta do berço, e nada
    mais se toca."""
    allp = {**parts, **guests}
    for part in modules:
        body = GV.merged([x for x in module_items(part, 0.0, latches=1.0, belly=1.0) if x[0] != "BellyRing"], parts)
        btree = BVHTree.FromBMesh(body)
        ring = GV.merged([x for x in module_items(part, belly=1.0) if x[0] == "BellyRing"], parts)
        for k in range(3):
            tug = GV.merged(capivara_under(part, k), allp)
            tree = BVHTree.FromBMesh(tug)
            bad = GV.hits(tug, btree, body)
            z = P.MODULES[part][0]
            note = ""
            if k == TOW[part]:                   # o módulo encostado nos outros: as portas dele estão abertas, e as dos vizinhos, fechadas
                other = tug.copy()
                other.transform(Tr((0, 0, z)))
                rest = GV.merged([(n, Tr((0, 0, P.MODULES[q][0])) @ m, g) for q in P.MODULES for n, m, g in module_items(q, latches=1.0, belly=1.0 if q == part else 0.0) if n != "BellyRing"], parts)
                bad += GV.hits(other, BVHTree.FromBMesh(rest), rest)
                gap = min(tree.find_nearest(v.co)[3] for v in ring.verts)
                need(f"o anel da barriga do módulo {part} atravessa o berço", GV.hits(ring, tree, tug))
                if gap > 0.004:
                    PROBLEMS.append(f"o anel da barriga do módulo {part} fica a {100 * gap:.1f} cm da junta do berço")
                note = f", também com a nave montada; o anel a {1000 * gap:.0f} mm da junta"
                other.free()
                rest.free()
            near = min(btree.find_nearest(v.co)[3] for v in tug.verts if abs(v.co.y) < 3.4)
            print(f"Jacaré-açu: {part} nas costas da Capivara, berço {k + 1}: {'cabe' if not bad else 'bate em ' + str(bad[:2])}, a {100 * near:.0f} cm do casco{note}")
            if k == TOW[part]:
                need(f"{part} nas costas da Capivara bate", bad)
            tug.free()
        body.free()
        ring.free()


def check_fairing(parts):
    """Cada módulo dobrado na carenagem da Sucuri, sobre o adaptador dele."""
    nose = {n: BU.make(n) for n in ("Unit", "Fairing_A", "Fairing_B")}
    shell = GV.merged([("Unit", Tr((0, 0, -S.PARTS["Unit"][0])), ""), ("Fairing_A", Matrix(), ""), ("Fairing_B", Matrix(), "")], nose)
    tree = BVHTree.FromBMesh(shell)
    for part, ad in P.ADAPTER_OF.items():
        a = GV.merged([(ad, Matrix(), "")], parts)
        atree = BVHTree.FromBMesh(a)
        seat = Tr(P.sockets(ad)["Ship"][0])
        ship = GV.merged([(n, seat @ m, g) for n, m, g in module_items(part, 0.0, latches=1.0)], parts)
        H = P.ADAPTERS[ad]
        need(f"{part} atravessa o adaptador", GV.hits(ship, atree, a, lambda c: abs(c.z - H) < 0.004))
        gap = min(tree.find_nearest(v.co)[3] for v in ship.verts)
        low = min(atree.find_nearest(v.co)[3] for v in ship.verts if v.co.z < H - 0.05) if part == "Tail" else None
        wide = min(tree.find_nearest(v.co)[3] for v in a.verts if v.co.z > 0.12)
        top = max(v.co.z for v in ship.verts)
        print(f"{part} na Sucuri: {100 * gap:.0f} cm até a carenagem, adaptador a {100 * wide:.0f} cm dela; {top:.1f} m com o adaptador" + (f"; bocais a {100 * low:.0f} cm dele" if low else ""))
        if min(gap, wide) < 0.08:
            PROBLEMS.append(f"{part} não cabe na carenagem da Sucuri: folga de {gap:.3f} m, e {wide:.3f} do adaptador")
        if low is not None and low < 0.10:
            PROBLEMS.append(f"os bocais passam a {low:.3f} m do adaptador")
        need(f"{part} toca na carenagem", GV.hits(ship, tree, shell))
        a.free()
        ship.free()
    shell.free()


# --- Revisão ----------------------------------------------------------------------------------------------------------------------------------------------------------

def put(objs, items, base=Matrix()):
    flip = Matrix.Diagonal((1, -1, 1, 1)) if K.FBX_MIRROR_Y else Matrix()
    out = []
    for name, m, *_ in items:
        o = bpy.data.objects.new("Vista_" + name, objs[name if ":" in name else P.asset(name)].data)
        o.matrix_world = flip @ base @ m @ flip
        bpy.context.scene.collection.objects.link(o)
        out.append(o)
    return out


def review(objs):
    shoot = G.big_scene(objs)
    zl = P.BOTTOM + 1.6
    lie = Tr((-P.LENGTH / 2, 0, zl)) @ R(90, "Y")            # deitada, como no estudo: o focinho para +X e a barriga para baixo
    base = S.PARTS["Unit"][0]
    high = Tr((0, 0, 7.0)) @ lie                             # mais alta, com a Capivara por baixo
    lie0, up = Tr((-7.5, 0, zl)) @ R(90, "Y"), Tr((7.5, 0, P.TOP + 1.6)) @ R(-90, "Y")          # um módulo sozinho: deitado, e de barriga para cima
    rocket = []
    for k, part in enumerate(P.MODULES):
        ad = P.ADAPTER_OF[part]
        seat = Tr((11.0 * (k - 1), 0, base))
        rocket += [(n, seat @ Tr(P.sockets(ad)["Ship"][0]) @ m, g) for n, m, g in module_items(part, 0.0, latches=1.0)] + [(ad, seat, "")]
        rocket += [("Sucuri:Unit", seat @ Tr((0, 0, -base)), ""), ("Sucuri:Fairing_B", seat, "")]
    apart = [(n, Tr((0, 0, {"Tail": -5.0, "Mid": 0.0, "Head": 5.0}[part])) @ Tr((0, 0, P.MODULES[part][0])) @ m, g) for part in P.MODULES for n, m, g in module_items(part, 0.0 if part != "Mid" else 1.0)]
    tug = [(n, Tr((0, 0, P.MODULES["Head"][0] + 7.0)) @ m, g) for n, m, g in module_items("Head", 0.0, belly=1.0) + capivara_under("Head", TOW["Head"])]
    built = [(n, m, g) for part in ("Tail", "Mid") for n, m, g in ((n, Tr((0, 0, P.MODULES[part][0])) @ m, g) for n, m, g in module_items(part))]
    jab = [(n, Tr((0, 0, P.MODULES["Head"][0])) @ m, g) for n, m, g in jabuti_items()]
    sets = {"nave": put(objs, transforms(), lie), "dobrada": put(objs, transforms(wings=0.0), lie), "abrindo": put(objs, transforms(wings=0.55, latches=1.0, door=1.0), lie),
            "modulos": put(objs, apart, lie), "montagem": put(objs, built + tug, high), "carga_meio": put(objs, module_items("Mid", 0.0, latches=1.0, belly=1.0) + capivara_under("Mid", TOW["Mid"]), Tr((0, 0, 7.0)) @ lie0),
            "vao_fechado": put(objs, module_items("Mid", 0.0), up), "vao_abrindo": put(objs, module_items("Mid", 0.0, belly=0.5), up), "vao_aberto": put(objs, module_items("Mid", 0.0, belly=1.0), up), "cauda_so": put(objs, [(n, Tr((0, 0, -5.0)) @ m, g) for n, m, g in module_items("Tail", 0.0)], lie), "sucuri": put(objs, rocket), "jabuti": put(objs, transforms() + jab, lie),
            "adaptadores": put(objs, [("AdapterTail", Tr((0, -4.5, 0)), ""), ("AdapterModule", Tr((0, 4.5, 0)), "")])}
    for g in sets.values():
        for o in g:
            o.hide_render = True
    only = next((a.split("=")[1].split(",") for a in sys.argv if a.startswith("--shots=")), [])
    X_ = lambda z: z - P.LENGTH / 2  # noqa: E731
    sx = X_(P.SADDLE_Z)
    shots = [("nave", (32.0, -30.0, 19.0), (1.0, 0.0, zl - 0.5), 32, 0.0), ("lado", (0.0, -52.0, 9.0), (0.0, 0.0, zl), 32, 0.0, "nave"), ("alto", (4.0, -14.0, 44.0), (0.0, 0.0, zl), 28, 0.0, "nave"),
             ("cabeca", (27.0, -10.0, zl + 5.5), (14.0, 0.0, zl + 0.6), 34, 0.0, "nave"), ("olhos", (20.5, -4.5, zl + 5.0), (14.0, 0.0, zl + 2.3), 34, 0.0, "nave"),
             ("couraca", (sx - 9.0, -7.5, zl + 7.5), (sx - 4.5, 0.0, zl + 2.6), 34, 0.0, "nave"), ("sela", (sx + 3.6, -5.6, zl + 6.6), (sx, 0.0, zl + 3.2), 34, 0.0, "nave"),
             ("traseira", (-30.0, -9.0, zl + 1.0), (-20.0, 0.0, zl), 34, 0.2, "nave"), ("cauda", (-27.5, -9.0, zl + 6.5), (-17.0, 0.0, zl + 1.6), 34, 0.0, "nave"),
             ("barriga", (24.0, -16.0, 0.7), (4.0, 0.0, zl - 1.0), 28, 0.4, "nave"), ("ombro", (X_(28.6) + 2.6, -5.8, zl + 2.4), (X_(28.6), -3.7, zl + 0.45), 40, 0.1, "nave"),
             ("painel_dobrado", (X_(28.6) + 2.4, -7.6, zl + 1.6), (X_(27.4), -3.5, zl + 0.4), 38, 0.1, "dobrada"), ("abrindo", (24.0, -22.0, 13.0), (1.0, 0.0, zl), 30, 0.0),
             ("porta", (X_(31.36) + 1.8, 7.6, zl + 2.0), (X_(31.36), 3.5, zl + 0.8), 40, 0.1, "abrindo"), ("travas", (sx + 3.0, -4.4, zl + 5.4), (sx + 1.2, -1.2, zl + 3.5), 40, 0.0, "abrindo"),
             ("modulos", (34.0, -38.0, 24.0), (0.0, 0.0, zl), 30, 0.0), ("face", (X_(15.0) + 3.6, -5.6, zl + 1.2), (X_(15.0) - 5.0, 0.0, zl + 0.2), 30, 0.3, "cauda_so"),
             ("montagem", (42.0, -46.0, 26.0), (5.0, 0.0, 8.2), 29, 0.0), ("carga", (20.0, -26.0, 16.0), (0.0, 0.0, 7.0), 30, 0.1, "carga_meio"),
             ("carga_encaixe", (4.5, -6.2, 8.9), (0.0, 0.0, 8.0), 34, 0.4, "carga_meio"), *((v, (3.0, -3.6, 9.6), (0.0, 0.0, 6.6), 36, 0.1) for v in ("vao_fechado", "vao_abrindo", "vao_aberto")),
             ("jabuti", (28.0, -20.0, 17.0), (9.0, 0.0, zl + 2.5), 32, 0.0),
             ("sucuri", (-16.0, 44.0, 17.0), (0.0, 0.0, 12.5), 30, 0.0), ("adaptadores", (11.0, -9.0, 7.5), (0.0, 0.0, 0.6), 34, 0.0),
             ("juncao", (X_(15.0) + 1.0, -5.2, zl + 4.6), (X_(15.0), -1.8, zl + 2.3), 40, 0.0, "nave"), ("antena", (X_(2.35) - 3.0, -3.6, zl + 4.8), (X_(2.35), 0.0, zl + 2.9), 38, 0.0, "nave")]
    for name, eye, aim, lens, light, *use in shots:
        if only and name not in only:
            continue
        group = sets[use[0] if use else name]
        for o in group:
            o.hide_render = False
        shoot(OUT / f"review_jacareacu_{name}.png", eye, aim, lens, light)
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
        obj.name = name
        for s, (q, yaw) in dict(socks).items():
            artlib.socket(obj, s, q, K.FBX_MIRROR_Y, math.radians(yaw))
        objs[name] = obj
        if save and picked is None:
            print(f"{name:30s} tri={artlib.triangle_count(obj):7d}  slots={[m.name for m in obj.data.materials]}")
        if save and "--no-export" not in args:
            export(obj)
        for c in obj.children:
            c.name = f"{name}:{c.name}"
    parts = {n: make(n) for n in P.PIECES}
    PROBLEMS.extend(encaixe.apart_report(transforms(), parts))
    picked = next((a.split("=")[1].split(",") for a in args if a.startswith("--check=")), None)      # só estas conferências: "pecas" e as de `checks`
    if picked is None or "pecas" in picked:
        for n, part in parts.items():
            check_part(n, part)
    picked = [k for k in picked if k != "pecas"] if picked is not None else None
    guests = {**{f"Capivara:{n}": BC.make(n) for n in CP.PIECES}, **{f"Jabuti:{n}": BJ.make(n) for n in JP.PIECES}}
    checks = {"juncoes": lambda: check_joints(parts), "paineis": lambda: check_wings(parts), "moveis": lambda: check_moving(parts),
              "visitas": lambda: check_guests(parts, guests), **{f"costas-{m}": (lambda m=m: check_carry(parts, guests, (m,))) for m in P.MODULES}, "carenagem": lambda: check_fairing(parts)}
    for k in picked if picked is not None else checks:
        checks[k]()
    nose = {n: BU.make(n) for n in ("Unit", "Fairing_A", "Fairing_B")} if "--review" in args else {}
    for n, part in parts.items():
        done(P.asset(n), part, P.sockets(n))
    for n, part in nose.items():                 # a ponta da Sucuri e as naves presas, só para as imagens
        done(f"Sucuri:{n}", part, save=False)
    for n, part in guests.items():
        done(n, part, save=False)
    print("Jacaré-açu: cheio, com o Teiú, %.0f m/s; sobram %.0f kg depois de 3,6 km/s; volta de %.0f m/s" % P.journey())
    print("Jacaré-açu: oxigênio %.0f m³ e metano %.0f; cauda %.0f m³ e tanque do meio %.0f" % P.tanks())
    if PROBLEMS:
        print("Jacaré-açu fora das medidas:\n  " + "\n  ".join(PROBLEMS))
        if "--force" not in args:
            raise SystemExit(1)
    if "--review" in args:
        review(objs)


if __name__ == "__main__":
    main()
