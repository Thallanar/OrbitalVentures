"""Gera as peças da Caranguejeira (SM_Caranguejeira_*) e do estágio de frenagem (SM_LunarBrake_*), e exporta um FBX por peça em Intermediate/Art/.

    blender -b -P Tools/Art/build_caranguejeira.py               # só os FBX
    blender -b -P Tools/Art/build_caranguejeira.py -- --review   # FBX e Intermediate/Art/Imagens/revisao/naves/caranguejeira/review_caranguejeira_*.png (--shots=a,b escolhe)

Confere as patas abrindo, a carga presa e no chão, os motores, e a pilha dobrada (estágio, berço, nave e carga) na carenagem da Sucuri. Medidas em
caranguejeira_params.py; regras em docs/Arte/ContratoDeModelagem.md, seção Caranguejeira.
"""

import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artlib  # noqa: E402
import build_gaviao as GV  # noqa: E402
import encaixe  # noqa: E402
import build_hangar as B  # noqa: E402
import build_rocket_parts as G  # noqa: E402
import build_sucuri as SB  # noqa: E402
import caranguejeira_params as P  # noqa: E402
import kestrel9_params as K  # noqa: E402
import ship_props as X  # noqa: E402
import sucuri_params as SU  # noqa: E402
from build_kestrel9 import export  # noqa: E402
from lab_props import solid_lathe  # noqa: E402

OUT = B.OUT
TAU = 2 * math.pi
polar = X.polar
PROBLEMS = []
Tr = Matrix.Translation


def R(a, ax):
    return Matrix.Rotation(math.radians(a), 4, ax)


def body_r(z):
    """O raio das quinas do corpo na altura z."""
    pts = P.BODY
    for (ra, za), (rb, zb) in zip(pts, pts[1:]):
        if z <= zb:
            return ra + (rb - ra) * (z - za) / (zb - za)
    return pts[-1][0]


def corner(r, k, z):
    return Vector(polar(r, TAU * k / P.SIDES, z))


def leg_frame(yaw):
    """O sistema de uma pata: para fora, em volta e para cima."""
    a = math.radians(yaw)
    return Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))


# --- O corpo ---------------------------------------------------------------------------------------------------------------------------------------

def hull(p, rng):
    """O prisma de 12 faces em chapas afastadas, com os parafusos, as cintas e os fundos."""
    n, sec = P.SIDES, P.BODY
    for k in range(n):
        for j, ((ra, za), (rb, zc)) in enumerate(zip(sec, sec[1:])):
            q = [corner(ra, k, za), corner(ra, k + 1, za), corner(rb, k + 1, zc), corner(rb, k, zc)]
            m = sum(q, Vector()) / 4
            nrm = (q[1] - q[0]).cross(q[3] - q[0]).normalized()
            p.quad(q, "Dark", normal=nrm)
            mid = 15 + 30 * k                   # o meio da face, em graus
            crowded = any(abs(math.remainder(mid - a, 360)) < 20 for a in P.LEG_YAWS) and j == 1
            for f, off, slot in ((0.93, 0.025, "GlossWhite" if j == 1 else "GlossBlack"), (0.62, 0.040, "Foil" if j == 1 and not crowded and k % 2 else "GlossWhite" if j == 1 else "GlossBlack")):
                p.quad([m + (v - m) * f + nrm * off for v in q], slot, normal=nrm, panel=rng.random())
            for v in q:
                b = m + (v - m) * 0.86 + nrm * 0.025
                p.tube(b, b + nrm * 0.015, 0.022, "Metal", 8, caps=True)
        for z in (P.BODY[1][1] + 0.01, P.BODY[2][1] - 0.01):            # as cintas na cor da empresa, em cima e embaixo da faixa reta
            a, b = corner(2.815, k, z), corner(2.815, k + 1, z)
            p.beam(a, b, 0.05, "Livery", height=0.06)
        p.beam(corner(2.40, k, P.ZB - 0.02), corner(2.40, k + 1, P.ZB - 0.02), 0.06, "Metal", height=0.06)
        p.beam(corner(2.55, k, P.ZT + 0.02), corner(2.55, k + 1, P.ZT + 0.02), 0.06, "Metal", height=0.06)
        p.quad([Vector((0, 0, P.ZT)), corner(2.55, k, P.ZT), corner(2.55, k + 1, P.ZT)], "Foil", normal=(0, 0, 1))
        p.quad([Vector((0, 0, P.ZB)), corner(2.40, k, P.ZB), corner(2.40, k + 1, P.ZB)], "Foil", normal=(0, 0, -1))
        p.beam(corner(0.35, k, P.ZB - 0.04), corner(2.36, k, P.ZB - 0.04), 0.07, "Metal", height=0.08)       # as vigas do fundo, que levam a carga


def hips(p):
    """Os suportes do quadril: as duas chapas, o motor de cada lado e a caixa dele."""
    hr, hz = P.HIP
    for yaw in P.LEG_YAWS:
        u, t = leg_frame(yaw)
        axis = u * hr + Vector((0, 0, hz))
        face = body_r(hz) * math.cos(0.0)
        wall = body_r(hz + 0.45) * math.cos(TAU / 24) + 0.03
        for s in (-1, 1):
            o = t * s * 0.46
            for dz in (-0.30, 0.30):            # cada chapa: uma viga de cima e uma de baixo, até o eixo
                p.beam(u * (face - 0.10) + o + Vector((0, 0, hz + dz)), axis + o, 0.05, "Metal", height=0.14)
            p.box(u * (face + 0.02) + o + Vector((0, 0, hz)), (0.16, 0.06, 0.72), "Metal", rotation_z=math.radians(yaw))
            p.tube(axis + t * s * 0.40, axis + t * s * 0.52, 0.15, "Metal", 28, caps=True)
            p.tube(axis + t * s * 0.52, axis + t * s * 0.72, 0.21, "Accent", 32, caps=True)                 # o motor do quadril
            p.tube(axis + t * s * 0.72, axis + t * s * 0.76, 0.17, "Metal", 28, caps=True)
            for k in range(8):
                c = axis + t * s * 0.762 + Vector(polar(0.12, TAU * k / 8, 0)).x * u + Vector((0, 0, 0.12 * math.sin(TAU * k / 8)))
                p.tube(c, c + t * s * 0.015, 0.014, "Dark", 6, caps=True)
            p.sweep([axis + t * s * 0.62 + Vector((0, 0, 0.21)), axis + t * s * 0.55 + Vector((0, 0, 0.42)) - u * 0.10, u * wall + t * s * 0.40 + Vector((0, 0, hz + 0.45))], [0.022] * 3, "Dark", sides=10, cap=True)
            c = u * wall + t * s * 0.40 + Vector((0, 0, hz + 0.45))                  # o passa-cabo na parede, que ali já afina
            p.tube(c - u * 0.06, c + u * 0.035, 0.040, "Metal", 14, caps=True)
        p.box(u * (body_r(hz + 0.48) + 0.04) + Vector((0, 0, hz + 0.48)), (0.10, 0.50, 0.12), "Accent", rotation_z=math.radians(yaw))      # rente ao casco, que afina ali


def engine_mounts(p):
    """A nacele de cada motor, na quina do corpo: a caixa que nasce da parede, a placa de empuxo embaixo dela, o cone do gimbal que segura a cabeça do
    motor, as escoras até o fundo do corpo, os canos de metano e oxigênio até as bombas e o escudo de calor nas duas faces."""
    r, z = P.ENGINE_AT
    b, w = z + 0.17, 0.27                        # o fundo e a meia largura da caixa

    def mount():
        side = [(2.60, b), (3.13, b), (3.13, b + 0.10), (3.05, b + 0.16), (2.70, b + 0.22), (2.60, b + 0.22)]       # o perfil da caixa: x para fora, z para cima
        mid = Vector((2.86, 0, b + 0.10))
        for y in (-w, w):
            p.quad([Vector((x, y, h)) for x, h in side[:4]], "GlossWhite", normal=(0, y, 0))
            p.quad([Vector((x, y, h)) for x, h in (side[0], side[3], side[4], side[5])], "GlossWhite", normal=(0, y, 0))
        for (x0, h0), (x1, h1) in zip(side[1:], side[2:]):
            q = [Vector((x0, -w, h0)), Vector((x0, w, h0)), Vector((x1, w, h1)), Vector((x1, -w, h1))]
            n = (q[1] - q[0]).cross(q[3] - q[0]).normalized()
            p.quad(q, "GlossWhite", normal=n if n.dot(sum(q, Vector()) / 4 - mid) > 0 else -n)
        p.box((2.86, 0, b - 0.005), (0.62, 2 * w + 0.07, 0.05), "Metal")             # a placa de empuxo
        p.box((3.132, 0, b + 0.055), (0.012, 0.34, 0.05), "Livery")
        for y in (-w - 0.018, w + 0.018):
            for x in (2.90, 3.00, 3.10):
                p.tube((x, y, b + 0.015), (x, y, b + 0.033), 0.012, "Dark", 6, caps=True)
        for y in (-0.17, 0.17):                 # os parafusos da tampa de cima
            for x, h in ((2.86, b + 0.1925), (3.00, b + 0.1685)):
                p.tube((x, y, h - 0.005), (x, y, h + 0.012), 0.013, "Metal", 6, caps=True)
        for s in (-1, 1):                       # as escoras, da ponta da placa até a beira do fundo do corpo, por fora do motor
            X.strut(p, Vector((3.04, s * 0.245, b - 0.03)), Vector((2.48, s * 0.31, P.ZB + 0.13)), 0.026)
            p.box((2.45, s * 0.31, P.ZB + 0.10), (0.16, 0.12, 0.14), "Metal")
            p.box((3.04, s * 0.245, b - 0.045), (0.10, 0.09, 0.05), "Metal")

        p.transformed(Tr((r, 0, z)) @ R(-P.ENGINE_TILT, "Y"), lambda: X.gimbal_mount(p, 0.215))

        def on_face(s, q, h, out):              # um ponto da chanfradura de baixo: `q` da quina para o lado `s`, na altura h, `out` para fora
            c = body_r(P.ZB + h) + out
            a, e = Vector((c, 0, P.ZB + h)), Vector((c * math.cos(TAU / 12), s * c * math.sin(TAU / 12), P.ZB + h))
            return a.lerp(e, q)
        for s in (-1, 1):                       # o escudo de calor, dobrado na quina
            q = [on_face(s, 0, 0.03, 0.065), on_face(s, 0.30, 0.03, 0.065), on_face(s, 0.30, 0.31, 0.065), on_face(s, 0, 0.31, 0.065)]
            i = [on_face(s, 0, 0.03, -0.01), on_face(s, 0.30, 0.03, -0.01), on_face(s, 0.30, 0.31, -0.01), on_face(s, 0, 0.31, -0.01)]
            n = (q[1] - q[0]).cross(q[3] - q[0]).normalized() * s
            p.quad(q, "GlossBlack", normal=n)
            for k, o in ((0, Vector((0, 0, -1))), (1, Vector((0, s, 0))), (2, Vector((0, 0, 1)))):
                p.quad([q[k], q[k + 1], i[k + 1], i[k]], "Metal", normal=o)
            for f, h in ((0.26, 0.07), (0.26, 0.27), (0.13, 0.27)):
                c = on_face(s, f, h, 0.065)
                p.tube(c - n * 0.005, c + n * 0.012, 0.014, "Metal", 8, caps=True)
    for yaw in P.ENGINE_YAWS:
        p.transformed(R(yaw, "Z"), mount)


def underside(p):
    """O fundo: as polias dos guinchos, as travas que prendem a carga, os pontos de apoio do berço, os faróis e as câmeras que olham a carga."""
    for yaw in P.ENGINE_YAWS:                   # cada guincho: o tambor embutido, a caixa e a polia de onde sai o cabo
        u, t = leg_frame(yaw)
        a = math.radians(yaw)
        top = u * P.WINCH_R + Vector((0, 0, P.ZB))
        p.box(top - Vector((0, 0, 0.03)), (0.46, 0.34, 0.06), "Accent", rotation_z=a)
        p.tube(top - Vector((0, 0, 0.03)) - t * 0.22, top - Vector((0, 0, 0.03)) + t * 0.22, 0.05, "Metal", 16, caps=True)
        for s in (-1, 1):
            p.box(top + t * s * 0.05 - Vector((0, 0, 0.08)), (0.16, 0.02, 0.10), "Metal", rotation_z=a)
        c = top + Vector((0, 0, P.WINCH_Z - P.ZB + 0.045))
        p.tube(c - t * 0.035, c + t * 0.035, 0.045, "GlossSilver", 20, caps=True)
        p.tube(c - t * 0.045, c + t * 0.045, 0.012, "Dark", 8, caps=True)
    edge = P.MODULE_TOP + P.MODULE_LOW          # o topo da carga presa
    for yaw in P.LEG_YAWS:
        u, t = leg_frame(yaw)
        a = math.radians(yaw)
        for s in (-1, 1):                       # a trava: o braço que desce e a garra que encosta no aro da carga
            p.box(u * 1.98 + t * s * 0.16 + Vector((0, 0, P.ZB - 0.11)), (0.10, 0.04, 0.22), "Metal", rotation_z=a)
        p.box(u * 1.98 + Vector((0, 0, P.ZB - 0.06)), (0.24, 0.28, 0.10), "GlossBlack", rotation_z=a)
        rim = edge + 0.05 + 0.012               # a garra encosta no aro de cima da carga
        p.box(u * 2.06 + Vector((0, 0, (rim + P.ZB - 0.11) / 2)), (0.14, 0.24, P.ZB - 0.11 - rim), "Accent", rotation_z=a)
        p.box(u * P.CRADLE_R[1] + Vector((0, 0, P.ZB - 0.025)), (0.18, 0.18, 0.05), "Metal", rotation_z=a)            # onde o berço apoia
        for s in (-1, 1):
            p.tube(u * P.CRADLE_R[1] + t * s * 0.06 + Vector((0, 0, P.ZB - 0.05)), u * P.CRADLE_R[1] + t * s * 0.06 + Vector((0, 0, P.ZB - 0.055)), 0.025, "Dark", 8, caps=True)
    for yaw in (90.0, 210.0, 330.0):            # as câmeras que olham a carga descer e os faróis
        u, _ = leg_frame(yaw)
        p.box(u * 1.10 + Vector((0, 0, P.ZB - 0.07)), (0.16, 0.16, 0.14), "Metal", rotation_z=math.radians(yaw))
        p.tube(u * 1.10 + Vector((0, 0, P.ZB - 0.14)), u * 1.10 + Vector((0, 0, P.ZB - 0.17)), 0.045, "GlossBlack", 16, caps=True)
    for yaw in (30.0, 150.0, 270.0):
        u, _ = leg_frame(yaw)
        p.box(u * 1.25 + Vector((0, 0, P.ZB - 0.05)), (0.24, 0.30, 0.10), "Metal", rotation_z=math.radians(yaw))
        p.box(u * 1.25 + Vector((0, 0, P.ZB - 0.105)), (0.20, 0.26, 0.01), "LightPanel", rotation_z=math.radians(yaw))


def sides(p, rng):
    """As faces do corpo: jatos nas quinas, respiros, faróis da frente, o radiador de trás e as caixas de bordo."""
    for a in P.RCS_YAWS:
        X.rcs(p, lambda z: 2.80, math.radians(a), P.RCS_Z, 1.1)
    for a, slot in zip(P.VENT_YAWS, ("Accent", "Livery")):
        X.vent(p, lambda z: body_r(z) * math.cos(TAU / 24) + 0.04, math.radians(a), P.VENT_Z, slot)
    apo = lambda z: body_r(z) * math.cos(TAU / 24) + 0.04  # noqa: E731
    for s in (-1, 1):                           # os faróis de pouso, na face da frente
        for z in (P.ZB + 0.52, P.ZB + 0.78):
            X.on(p, apo, math.radians(s * 12.0), z, lambda: (p.box((0.04, 0, 0), (0.08, 0.30, 0.18), "Metal"), p.box((0.082, 0, 0), (0.01, 0.24, 0.13), "LightPanel")))
    for a in (105.0, 255.0):                    # as grelhas do radiador, nas faces de lado
        X.on(p, apo, math.radians(a), P.ZB + 1.12, lambda: (p.box((0.02, 0, 0), (0.04, 0.34, 0.24), "Metal"), [p.box((0.045, 0, z), (0.012, 0.30, 0.012), "Dark") for z in (-0.08, -0.04, 0.0, 0.04, 0.08)]))
    for a in (45.0, 135.0, 225.0, 315.0):       # placas de acesso com fechos, na chanfradura de baixo
        X.on(p, apo, math.radians(a), P.ZB + 0.19, lambda: (p.box((0.012, 0, 0), (0.02, 0.26, 0.34), "GlossWhite"), [p.box((0.024, y, 0.12), (0.008, 0.04, 0.02), "Metal") for y in (-0.08, 0.08)]))
    zc = (P.BODY[2][1] + P.BODY[3][1]) / 2      # a etiqueta na chanfradura de cima, de frente
    X.on(p, lambda z: body_r(z) * math.cos(TAU / 24) + 0.03, math.radians(195.0 - 180.0 + 180.0), zc, lambda: p.box((0.01, 0, 0), (0.01, 0.80, 0.12), "Livery2"))


def top(p, rng):
    """O convés de cima: os três tanques e os berços deles, os canos, as garrafas de hélio, a antena, os sensores de estrelas e os computadores."""
    zt = P.ZT
    x, y, z, r = P.LOX
    X.tank(p, (x, y, z), r, "Foil", rng)
    for k in range(6):                          # o berço do tanque grande
        t = TAU * (k + 0.5) / 6
        X.strut(p, (x + 0.90 * math.cos(t), y + 0.90 * math.sin(t), zt + 0.02), (x + (r + 0.02) * math.cos(t) * 0.80, y + (r + 0.02) * math.sin(t) * 0.80, z - r * 0.58), 0.050)
    p.tube((x, y, zt), (x, y, z - r * 1.08), 0.11, "Metal", 20, caps=True)
    for cx, cy, cz, cr in P.CH4:
        X.tank(p, (cx, cy, cz), cr, "GlossSilver", rng)
        for k in range(4):
            t = TAU * (k + 0.5) / 4
            X.strut(p, (cx + 0.62 * math.cos(t), cy + 0.62 * math.sin(t), zt + 0.02), (cx + cr * 0.78 * math.cos(t), cy + cr * 0.78 * math.sin(t), cz - cr * 0.62), 0.034)
        p.tube((cx, cy, zt), (cx, cy, cz - cr * 1.08), 0.07, "Metal", 16, caps=True)
        s = 1 if cy > 0 else -1                 # o cano de pressão, do topo do metano ao do oxigênio
        p.sweep([(cx, cy, cz + cr * 1.10), (cx - 0.2, cy * 0.9, cz + cr * 1.25), (x + 0.9, y + s * 0.55, P.LOX[2] + r * 0.95), (x + 0.40, y + s * 0.10, z + r * 1.08), (x + r * 0.10, y + s * 0.05, z + r * 1.05)], [0.030] * 5, "Metal", sides=10, cap=True)
    for cx, cy in ((-2.05, 0.95), (-2.05, -0.95)):     # as garrafas de hélio, atrás
        X.tank(p, (cx, cy, zt + 0.32), 0.27, "GlossBlack", rng)
        p.box((cx, cy, zt + 0.03), (0.30, 0.30, 0.06), "Metal")
    for a, slot in ((math.radians(130), "Body"), (math.radians(230), "Accent"), (math.radians(100), "Livery2"), (math.radians(260), "Body")):
        c = Vector(polar(2.05, a, zt + 0.19))   # os computadores, em caixas com tampa e fechos
        p.box(c, (0.36, 0.52, 0.34), slot, rotation_z=a)
        p.box(c + Vector((0, 0, 0.18)), (0.38, 0.54, 0.03), "Metal", rotation_z=a)
        for q in (-0.16, 0.16):
            p.box(c + Vector((-math.sin(a), math.cos(a), 0)) * q + Vector(polar(0.19, a, 0.04)), (0.02, 0.06, 0.08), "Metal", rotation_z=a)
    X.dish(p, Tr((1.95, 0.0, zt + 0.30)) @ R(35, "Y"), 0.36, 0.365)          # a antena, na frente, entre os dois tanques de metano, por dentro do guarda-corpo
    for a in (math.radians(75), math.radians(285)):     # os sensores de estrelas, com os para-sóis
        c = Vector(polar(2.25, a, zt + 0.088))
        p.box(c, (0.16, 0.16, 0.18), "Metal", rotation_z=a)
        p.tube(c + Vector((0, 0, 0.09)), c + Vector((0, 0, 0.09)) + Vector(polar(0.10, a, 0.16)), 0.06, "GlossBlack", 16, caps=True)
    for k in range(P.SIDES):                    # o guarda-corpo de manutenção, rente à borda do convés
        a, b = corner(2.46, k, zt + 0.02), corner(2.46, k + 1, zt + 0.02)
        p.tube(a, a + Vector((0, 0, 0.12)), 0.012, "Accent", 8, caps=True)
        p.tube(a + Vector((0, 0, 0.12)), b + Vector((0, 0, 0.12)), 0.010, "Accent", 8)


def body(p):
    rng = B.seeded("caranguejeira")
    hull(p, rng)
    hips(p)
    engine_mounts(p)
    underside(p)
    sides(p, rng)
    top(p, rng)


def engine(p):
    X.engine(p, *P.ENGINE, (0.0, 0.0, 0.0), 4, True, R(-P.ENGINE_TILT, "Y"))


# --- As patas ----------------------------------------------------------------------------------------------------------------------------------------

def thigh(p):
    """A coxa: o tambor do quadril, duas longarinas abertas embaixo, para a canela dobrar entre elas, e as travessas por cima. O pivô é o quadril."""
    K_ = Vector((P.THIGH[0], 0, P.THIGH[1]))
    d = K_.normalized()
    up = Vector((-d.z, 0, d.x))                 # o lado de cima da coxa
    y = Vector((0, 1, 0))
    X.joint(p, (0, 0, 0), y, 0.27, 0.36)
    for s in (-1, 1):
        a, b = y * s * P.FORK, K_ + y * s * P.FORK
        p.beam(a + d * 0.18, b - d * 0.05, 0.09, "GlossBlack", height=0.26, up=up)
        p.beam(a + d * 0.22 + y * s * 0.05, b - d * 0.20 + y * s * 0.05, 0.012, "Accent", height=0.08, up=up)
        p.beam(a + up * 0.0, a + d * 0.22, 0.10, "Metal", height=0.36, up=up)              # a chapa que abraça o tambor
        p.beam(b - d * 0.10, b + d * 0.02, 0.10, "Metal", height=0.40, up=up)
        p.tube(b + y * s * 0.045, b + y * s * 0.20, 0.19, "Accent", 32, caps=True)          # o motor do joelho, por fora
        p.tube(b + y * s * 0.20, b + y * s * 0.24, 0.15, "Metal", 28, caps=True)
        for k in range(6):
            c = b + y * s * 0.242 + d * 0.10 * math.cos(TAU * k / 6) + up * 0.10 * math.sin(TAU * k / 6)
            p.tube(c, c + y * s * 0.014, 0.012, "Dark", 6, caps=True)
        c0, c1 = a + up * 0.15 + d * 0.25, b + up * 0.12 - d * 0.15 + y * s * 0.12          # o cabo do motor do joelho: sai do tambor do quadril, corre sobre a longarina
        p.sweep([c0, a.lerp(b, 0.5) + up * 0.15 + y * s * 0.03, c1], [0.020] * 3, "Dark", sides=10, cap=True)              # e entra no motor do joelho
        for f in (0.25, 0.5, 0.75):             # as braçadeiras que o prendem na longarina
            q = a.lerp(b, f) + y * s * 0.03 * min(1.0, 2 * f)
            p.box(q + up * 0.14, (0.06, 0.08, 0.05), "Metal")
    for j in range(4):                          # as travessas em zigue-zague, pelo lado de cima; perto do joelho, a canela dobrada passa rente
        f0, f1 = 0.10 + 0.15 * j, 0.10 + 0.15 * (j + 1)
        e = 1 if j % 2 else -1
        p.beam(K_ * f0 + y * e * (P.FORK - 0.03) + up * 0.09, K_ * f1 - y * e * (P.FORK - 0.03) + up * 0.09, 0.045, "Metal", up=up)
    for f in (0.10, 0.70):
        p.beam(K_ * f - y * (P.FORK - 0.03) + up * 0.09, K_ * f + y * (P.FORK - 0.03) + up * 0.09, 0.05, "Metal", height=0.08, up=up)
    p.box(K_ * 0.5 + up * 0.15, (0.10, 0.10, 0.10), "Metal")


def shin(p):
    """A canela: o tambor do joelho, o tubo grosso com os anéis, o amortecedor e o garfo do tornozelo. O pivô é o joelho."""
    A = Vector((P.SHIN[0], 0, P.SHIN[1]))
    d = A.normalized()
    y = Vector((0, 1, 0))
    side = Vector((-d.z, 0, d.x))
    X.joint(p, (0, 0, 0), y, 0.24, 0.235, "GlossSilver")
    p.tube(d * 0.10, A * 0.52, 0.165, "GlossBlack", 28, caps=True)
    for f in (0.06, 0.18, 0.32, 0.46):
        c = A * f
        p.tube(c, c + d * 0.07, 0.182, "Accent" if f > 0.4 else "Metal", 28, caps=True)
    p.tube(A * 0.50, A * 0.53, 0.19, "Livery", 28, caps=True)
    p.tube(A * 0.52, A * 0.95, 0.100, "GlossSilver", 24, caps=True)            # a haste do amortecedor
    p.tube(A * 0.52, A * 0.56, 0.125, "Metal", 24, caps=True)
    p.tube(A * 0.93, A * 0.975, 0.115, "Metal", 24, caps=True)
    for s in (-1, 1):                           # o garfo do tornozelo
        p.beam(A * 0.955 + y * s * 0.13, A + y * s * 0.13, 0.05, "Metal", height=0.20, up=side)
        p.tube(A + y * s * 0.105, A + y * s * 0.16, 0.085, "Metal", 20, caps=True)
        q = lambda f, h=0.203: A * f + y * s * h  # noqa: E731
        L_ = A.length                            # a garrafa de nitrogênio do amortecedor, entre os dois anéis de cima, em duas selas com cinta
        prof = [(0.0, 0.0), (0.022, 0.004), (0.036, 0.030), (0.038, 0.060)]
        a, b = 0.077 * L_, 0.172 * L_
        p.transformed(Matrix.Translation(q(0.0)) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4(), lambda: solid_lathe(
            p, [(r, a + z) for r, z in prof] + [(r, b - z) for r, z in prof[::-1]], "Livery", 24))
        for f in (0.095, 0.154):
            p.beam(A * f + y * s * 0.150, q(f, 0.185), 0.05, "Metal", height=0.06, up=side)
            p.tube(q(f) - d * 0.018, q(f) + d * 0.018, 0.0405, "Metal", 24, caps=True)
        p.tube(q(0.170), q(0.176), 0.022, "Metal", 16, caps=True)                    # o registro, e o cano que desce até o colar do amortecedor
        p.sweep([q(0.174), q(0.178, 0.200), q(0.300, 0.200), q(0.506, 0.200)], [0.014] * 4, "GlossSilver", sides=12, cap=True)
        for f in (0.1845, 0.250, 0.3245, 0.390, 0.4645):                             # as braçadeiras, nos anéis e entre eles
            p.tube(q(f, 0.200) - d * 0.014, q(f, 0.200) + d * 0.014, 0.021, "Metal", 14, caps=True)
            p.beam(A * f + y * s * 0.150, q(f, 0.190), 0.030, "Metal", height=0.026, up=side)
        p.beam(A * 0.515 + y * s * 0.170, A * 0.515 + y * s * 0.224, 0.055, "Metal", height=A.length * 0.018, up=d)        # a entrada, no colar
    # o cabo dos sensores do pé: sai do tambor do joelho, desce preso nos anéis e entra no colar do tornozelo
    p.sweep([d * 0.10 + side * 0.17, d * 0.26 + side * 0.185, A * 0.063 + side * 0.194, A * 0.30 + side * 0.194, A * 0.498 + side * 0.202, A * 0.534 + side * 0.202, A * 0.552 + side * 0.140, A * 0.575 + side * 0.117,
             A * 0.80 + side * 0.117, A * 0.925 + side * 0.117, A * 0.945 + side * 0.100], [0.018] * 11, "Dark", sides=10, cap=True)
    for f, r in ((0.120, 0.172), (0.250, 0.172), (0.390, 0.172), (0.620, 0.106), (0.710, 0.106), (0.800, 0.106), (0.880, 0.106)):        # as abraçadeiras dele, em volta do tubo
        p.tube(A * f - d * 0.010, A * f + d * 0.010, r, "Metal", 28, caps=True)
        c = A * f + side * (0.194 if f < 0.5 else 0.117)
        p.tube(c - d * 0.016, c + d * 0.016, 0.025, "Metal", 14, caps=True)


def foot(p):
    """O pé: a orelha que gira no garfo, o pino e a sapata larga. O pivô é o tornozelo."""
    y = Vector((0, 1, 0))
    p.tube(-y * 0.10, y * 0.10, 0.075, "GlossSilver", 22, caps=True)
    p.tube(-y * 0.07, y * 0.07, 0.09, "Accent", 22, caps=True)
    p.tube((0, 0, -0.04), (0, 0, -P.ANKLE[1] + P.PAD_R * 0.30), 0.075, "Metal", 20, caps=True)
    p.tube((0, 0, -P.ANKLE[1] + P.PAD_R * 0.30), (0, 0, -P.ANKLE[1] + P.PAD_R * 0.36), 0.12, "Metal", 20, caps=True)
    X.foot(p, (0.0, 0.0, -P.ANKLE[1]), P.PAD_R)
    for s in (-1, 1):                           # as sondas que sentem o chão antes do toque
        p.tube((s * 0.42, 0, -P.ANKLE[1] + 0.12), (s * 0.48, 0, -P.ANKLE[1] + 0.03), 0.012, "Metal", 8, caps=True)


def cable(p):
    """Um metro de cabo, do pivô para baixo: o código estica a peça até o olhal da carga."""
    p.tube((0, 0, 0), (0, 0, -1.0), 0.014, "Metal", 10)
    for k in range(3):
        p.tube(Vector(polar(0.006, TAU * k / 3, 0)), Vector(polar(0.006, TAU * k / 3, -1.0)), 0.0085, "GlossSilver", 6)


# --- A carga de exemplo -------------------------------------------------------------------------------------------------------------------------------

def module(p):
    """Um módulo de habitação da base, como carga de exemplo: o casco branco, o escudo em painéis, a escotilha, as janelas, o radiador, os pés e os olhais."""
    rng = B.seeded("caranguejeira-modulo")
    r, z0, z1 = P.MODULE_R, P.MODULE_FEET, P.MODULE_TOP
    rm = lambda z: r  # noqa: E731
    solid_lathe(p, [(0.0, z0 - 0.02), (r - 0.25, z0 - 0.02), (r, z0 + 0.12)], "Metal", 96)
    X.skin(p, rm, z0 + 0.12, z1 - 0.10, "GlossWhite", rng, 0.78, [(z0 + 1.0, z0 + 1.26, "Livery")], vertical=12)
    for z in (z0 + 0.12, z1 - 0.10):
        X.ring(p, rm, z, 0.08, 0.05, "Metal", 128, 48)
    solid_lathe(p, [(r, z1 - 0.10), (r - 0.05, z1), (r - 0.12, z1)], "GlossWhite", 96)
    p.lathe([(r - 0.12, z1), (0.0, z1)], "Foil", 96)               # o teto, em manta térmica, com as nervuras
    for k in range(12):
        t = TAU * (k + 0.5) / 12
        p.beam(Vector(polar(0.30, t, z1 + 0.015)), Vector(polar(r - 0.14, t, z1 + 0.015)), 0.05, "Metal", height=0.03)
    solid_lathe(p, [(0.0, z1), (0.32, z1), (0.32, z1 + 0.05), (0.0, z1 + 0.05)], "Metal", 32)
    p.lathe([(r - 0.05, z1 + 0.002), (r - 0.05, z1 + 0.05), (r - 0.12, z1 + 0.05), (r - 0.12, z1 + 0.002)], "Metal", 96)        # o aro em que as travas encostam
    for k in range(10):                         # o escudo contra micrometeoritos, em painéis
        t = TAU * (k + 0.5) / 10
        if abs(math.remainder(t, TAU)) < 0.75 or abs(math.remainder(t - math.pi, TAU)) < 0.45:
            continue
        X.on(p, rm, t, z0 + 2.45, lambda: (p.box((0.03, 0, 0), (0.05, 1.10, 1.40), "GlossWhite"), [p.tube((0.05, y, z), (0.068, y, z), 0.022, "Metal", 8, caps=True) for y in (-0.48, 0.48) for z in (-0.62, 0.0, 0.62)]))
    X.hatch(p, rm, 0.0, z0 + 2.05, 0.80, 1.35)
    for a in (-0.52, 0.52):
        X.window(p, rm, a, z0 + 2.55, 0.25, "GlossBlack")
    for a in (-0.28, 0.28):
        X.handrail(p, [polar(r, a, z) for z in (z0 + 1.55, z0 + 2.15, z0 + 2.75)], X.radial)
    X.radiator(p, rm, math.pi - 0.42, math.pi + 0.42, z0 + 1.80, z0 + 3.05, 9)
    for a in (math.pi / 2, -math.pi / 2):       # as tomadas da base: energia, água e ar
        X.on(p, rm, a, z0 + 0.55, lambda: (p.box((0.04, 0, 0), (0.08, 0.40, 0.24), "Metal"), [p.tube((0.08, y, 0), (0.13, y, 0), 0.04, s, 14, caps=True) for y, s in ((-0.12, "Accent"), (0.0, "Livery"), (0.12, "GlossBlack"))]))
    for k in range(4):                          # os pés, com a sapata
        t = TAU * (k + 0.5) / 4
        p.tube(polar(1.85, t, z0 + 0.02), polar(1.85, t, 0.08), 0.07, "Metal", 16, caps=True)
        p.tube(polar(1.85, t, 0.08), polar(1.85, t, 0.0), 0.20, "Metal", 24, caps=True)
        X.strut(p, polar(1.55, t + 0.12, z0), polar(1.85, t, 0.14), 0.025)
    for yaw in P.ENGINE_YAWS:                   # os olhais de içamento
        u, tt = leg_frame(yaw)
        c = u * P.WINCH_R + Vector((0, 0, z1))
        p.box(c + Vector((0, 0, 0.02)), (0.22, 0.16, 0.04), "Metal", rotation_z=math.radians(yaw))
        p.beam(c + Vector((0, 0, 0.03)), c + Vector((0, 0, P.EYE_H - 0.035)), 0.03, "Accent", height=0.12, up=u)
        p.tube(c + Vector((0, 0, P.EYE_H - 0.035)) - tt * 0.02, c + Vector((0, 0, P.EYE_H - 0.035)) + tt * 0.02, 0.035, "Accent", 16, caps=True)


# --- O berço e o estágio de frenagem -----------------------------------------------------------------------------------------------------------------------

def cradle(p):
    """O berço, que fica no estágio: o anel de baixo e doze tirantes em V até os seis apoios do corpo, em volta da carga."""
    rb, rt = P.CRADLE_R
    H = P.CRADLE_H
    solid_lathe(p, [(rb - 0.22, 0.0), (rb + 0.02, 0.0), (rb + 0.02, 0.10), (rb - 0.06, 0.15), (rb - 0.22, 0.15), (rb - 0.22, 0.0)], "Metal", 96)
    p.lathe([(rb + 0.022, 0.025), (rb + 0.022, 0.075)], "Accent", 96)
    for k in range(48):
        t = TAU * k / 48
        p.tube(polar(rb - 0.12, t, 0.15), polar(rb - 0.12, t, 0.165), 0.016, "Dark", 6, caps=True, smooth=False)
    for yaw in P.ENGINE_YAWS:
        a = math.radians(yaw)
        p.box(polar(rb - 0.06, a, 0.20), (0.22, 0.26, 0.10), "Accent", rotation_z=a)
        for q in (-1, 1):
            X.strut(p, polar(rb - 0.06, a, 0.24), polar(rt, a + q * math.radians(28), H - 0.16), 0.045, "GlossWhite")
    for yaw in P.LEG_YAWS:                      # os apoios, com os parafusos que se soltam na separação
        a = math.radians(yaw)
        p.box(polar(rt, a, H - 0.12), (0.22, 0.22, 0.12), "Accent", rotation_z=a)
        p.tube(polar(rt, a, H - 0.18), polar(rt, a, H - 0.065), 0.05, "Metal", 14, caps=True)


def capsule_tank(p, c, r, L, slot, rng):
    """Um tanque em cápsula, de pé: os gomos, as cintas e os tubos nos polos."""
    def build():
        prof = [(r * math.cos(t), -L / 2 + r * math.sin(t)) for t in (math.pi * (q / 14 - 0.5) for q in range(8))]
        prof += [(r * math.cos(t), L / 2 + r * math.sin(t)) for t in (math.pi * (q / 14) for q in range(8))]
        for k in range(8):
            p.lathe(prof, slot, 64, TAU * k / 8, TAU * (k + 1) / 8, panel=rng.random() * 0.5)
        for z in (-L / 2, L / 2):
            solid_lathe(p, [(r * 0.998, z - 0.04), (r * 1.03, z - 0.04), (r * 1.03, z + 0.04), (r * 0.998, z + 0.04)], "Metal", 64)
        for s in (-1, 1):
            p.lathe([(0.0, s * (L / 2 + r * 1.10)), (r * 0.10, s * (L / 2 + r * 1.10)), (r * 0.10, s * (L / 2 + r * 0.99))][::-s], "Metal", 20, smooth=False)
    p.transformed(Tr(c), build)


def brake_stage(p):
    """O estágio de frenagem: a saia que esconde o motor, o quadro com os quatro tanques, os jatos, as garrafas e o anel de cima."""
    rng = B.seeded("freio-lunar")
    R0, H = P.STAGE_R, P.STAGE_H
    r, L, at, zc = P.STAGE_TANK
    zl, zh = zc - L / 2 - r, zc + L / 2 + r
    lo, hi = P.STAGE_RING
    solid_lathe(p, [(lo, 0.0), (hi, 0.0), (hi, 0.10), (lo, 0.10), (lo, 0.0)], "Metal", 96)
    skirt = lambda z: hi + (R0 - hi) * min(1.0, max(0.0, (z - 0.10) / (zl - 0.10)))  # noqa: E731
    X.skin(p, skirt, 0.10, zl, "GlossWhite", rng, 0.55, [(0.30, 0.48, "Livery")], vertical=16)
    p.lathe([(R0 - 0.06, zl), (hi - 0.06, 0.10)], "Dark", 96)
    X.ring(p, skirt, zl - 0.02, 0.06, 0.03, "Metal", 128, 48)
    for k in range(8):                          # o quadro octogonal dos tanques
        n0, n1 = (Vector(polar(R0 - 0.08, TAU * (k + q) / 8, 0)) for q in (0, 1))
        for z in (zl, zh):
            p.beam(n0 + Vector((0, 0, z)), n1 + Vector((0, 0, z)), 0.08, "Accent", height=0.08)
            p.box(n0 + Vector((0, 0, z)), (0.14, 0.14, 0.12), "Metal", rotation_z=TAU * k / 8)
        X.strut(p, n0 + Vector((0, 0, zl)), n0 + Vector((0, 0, zh)), 0.035)
        if k % 2:
            X.strut(p, n0 + Vector((0, 0, zl)), n1 + Vector((0, 0, zh)), 0.020)
    for k in range(4):
        a = TAU * (k + 0.5) / 4
        capsule_tank(p, polar(at, a, zc), r, L, "Foil" if k % 2 else "GlossSilver", rng)
        for dz in (-0.45, 0.45):                 # as escoras do tanque, do montante do quadro até ele
            p.beam(Vector(polar(R0 - 0.10, a, zc + dz)), Vector(polar(at + r - 0.02, a, zc + dz)), 0.06, "Metal", height=0.06)
        p.sweep([polar(at, a, zl - 0.02), polar(0.85, a, zl - 0.18), polar(0.33, a, P.STAGE_GIMBAL + 0.275)], [0.045] * 3, "GlossSilver" if k % 2 else "Foil", sides=12, cap=True)
        b = TAU * k / 4                         # entre os tanques: a viga do motor, a garrafa de hélio e os computadores
        p.beam(Vector(polar(R0 - 0.12, b, zl + 0.05)), Vector(polar(0.36, b, P.STAGE_GIMBAL + 0.30)), 0.07, "Metal", height=0.09)
        X.tank(p, polar(1.75, b, zc + 0.55), 0.26, "GlossBlack", rng)
        for z, end in ((zc + 0.55, 1.75 + 0.25), (zc - 0.33, 1.95), (zc - 0.57, 1.95)):        # os braços que os prendem no montante do quadro
            p.beam(Vector(polar(R0 - 0.08, b, z)), Vector(polar(end, b, z)), 0.05, "Metal", height=0.06)
        p.box(polar(1.95, b, zc - 0.45), (0.30, 0.46, 0.40), ("Body", "Accent", "Livery2", "Body")[k], rotation_z=b)
        p.box(polar(1.95, b, zc - 0.24), (0.32, 0.48, 0.03), "Metal", rotation_z=b)
    solid_lathe(p, [(0.0, P.STAGE_GIMBAL + 0.26), (0.38, P.STAGE_GIMBAL + 0.26), (0.40, P.STAGE_GIMBAL + 0.36), (0.0, P.STAGE_GIMBAL + 0.36)], "Metal", 32)
    for a in P.STAGE_RCS_YAWS:                  # os jatos, num braço curto em cada nó
        t = math.radians(a)
        p.beam(Vector(polar(R0 - 0.10, t, P.STAGE_RCS_Z)), Vector(polar(R0 + 0.02, t, P.STAGE_RCS_Z)), 0.08, "Metal", height=0.08)
        X.rcs(p, lambda z: R0 - 0.02, t, P.STAGE_RCS_Z, 0.9)
    solid_lathe(p, [(R0 - 0.30, zh), (R0, zh), (R0, H - 0.03), (R0 - 0.05, H), (R0 - 0.30, H), (R0 - 0.30, zh)], "Metal", 96)
    p.lathe([(R0 + 0.002, zh + 0.03), (R0 + 0.002, zh + 0.07)], "Livery", 96)
    for k in range(24):                         # as molas que empurram o berço na separação
        t = TAU * (k + 0.5) / 24
        p.tube(polar(R0 - 0.15, t, H), polar(R0 - 0.15, t, H + 0.012), 0.02, "Dark", 6, caps=True, smooth=False)
    for a in (math.radians(22.5), math.radians(202.5)):     # as antenas planas, no anel de cima
        X.on(p, lambda z: R0, a, (zh + H) / 2 - 0.02, lambda: (p.box((0.012, 0, 0), (0.02, 0.36, 0.06), "GlossWhite"), p.box((0.024, 0, 0), (0.006, 0.30, 0.04), "Dark")))


def brake_engine(p):
    X.engine(p, *P.STAGE_ENGINE, (0.0, 0.0, 0.0))


MAKE = {"Body": body, "Engine": engine, "Thigh": thigh, "Shin": shin, "Foot": foot, "Cable": cable, "Module": module, "Cradle": cradle, "Brake_Stage": brake_stage, "Brake_Engine": brake_engine}
KEYS = (*P.PIECES, *(f"Brake_{n}" for n in P.STAGE_PIECES))


def asset(key):
    return P.stage_asset(key[6:]) if key.startswith("Brake_") else P.asset(key)


def sockets(key):
    return P.stage_sockets(key[6:]) if key.startswith("Brake_") else P.sockets(key)


def make(key):
    part = artlib.Part(asset(key))
    MAKE[key](part)
    return part


# --- Montagem e conferências ----------------------------------------------------------------------------------------------------------------------------------

def transforms(legs=1.0, cargo=None, cable=True):
    """[(peça, matriz, grupo)] da nave, com z = 0 no chão. `legs`: de 0 (dobradas) a 1 (abertas). `cargo`: a altura do fundo da carga, ou None sem
    carga; presa, ela fica em P.MODULE_LOW."""
    out = [("Body", Matrix(), "Body")]
    a_t, a_k, a_f = P.leg_angles(legs)
    socks = P.sockets("Body")
    for sock, (q, yaw) in socks.items():
        m = Tr(q) @ R(yaw, "Z")
        if sock.startswith("Engine_"):
            out.append(("Engine", m, sock))
        elif sock.startswith("Leg_"):
            m = m @ R(a_t, "Y")
            out.append(("Thigh", m, sock))
            m = m @ Tr(P.sockets("Thigh")["Knee"][0]) @ R(a_k, "Y")
            out.append(("Shin", m, sock))
            m = m @ Tr(P.sockets("Shin")["Ankle"][0]) @ R(a_f, "Y")
            out.append(("Foot", m, sock))
    if cargo is not None:
        out.append(("Module", Tr((0, 0, cargo)), "Module"))
        if cable:
            for k, ((x, y, z), yaw) in enumerate(P.sockets("Module").values()):
                top = Vector(socks[f"Winch_{k + 1}"][0])
                eye = Vector((x, y, z + cargo))
                out.append(("Cable", Tr(top) @ Matrix.Diagonal((1, 1, max(0.01, top.z - eye.z), 1)), "Cable"))
    return out


def stack(legs=0.0):
    """A pilha da viagem, a partir do topo da Sucuri: o estágio, o motor dele, o berço, a nave dobrada e a carga presa."""
    top = P.stage_sockets("Stage")["Top"][0][2]
    ship = Tr((0, 0, top + P.CRADLE_H - P.ZB))
    out = [("Brake_Stage", Matrix(), "Stage"), ("Brake_Engine", Tr((0, 0, P.STAGE_GIMBAL)), "Stage"), ("Cradle", Tr((0, 0, top)), "Cradle")]
    return out + [(n, ship @ m, g) for n, m, g in transforms(legs, P.MODULE_LOW, cable=False)]


def check_part(name, part):
    PROBLEMS.extend(encaixe.report(part) + encaixe.loose_ends(part))
    vs = [v.co for v in part.bm.verts]
    lo, hi, far = min(v.z for v in vs), max(v.z for v in vs), max(v.x for v in vs)
    ex, ez = P.engine_exit()
    ok = {"Body": lo > P.MODULE_TOP + P.MODULE_LOW and abs(hi - P.LOX[2] - P.LOX[3] * 1.10) < 0.05, "Engine": abs(lo - ez) < 0.10, "Foot": abs(lo + P.ANKLE[1]) < 0.005,
          "Module": abs(lo) < 0.005 and abs(hi - P.MODULE_TOP - P.EYE_H) < 0.005, "Cradle": abs(lo) < 0.005 and hi < P.CRADLE_H - 0.055,
          "Brake_Stage": abs(lo) < 0.005 and hi < P.STAGE_H + 0.02, "Brake_Engine": abs(lo + P.STAGE_ENGINE[1]) < 0.01}.get(name, True)
    if not ok:
        PROBLEMS.append(f"{part.name}: z de {lo:.3f} a {hi:.3f}, até x = {far:.3f}")


def check_all(parts):
    """Os motores; as patas abrindo, peça contra peça e contra o corpo; a carga presa e no chão; e a pilha dobrada na carenagem da Sucuri."""
    def need(what, bad):
        if bad:
            PROBLEMS.append(f"{what}: {bad}")

    def near_line(q, p0, axis, r):              # perto de um eixo de articulação
        return ((q - p0) - axis * (q - p0).dot(axis)).length < r
    base = GV.merged([("Body", Matrix(), "")], parts)
    btree = BVHTree.FromBMesh(base)
    engines = GV.merged([x for x in transforms() if x[0] == "Engine"], parts)
    etree = BVHTree.FromBMesh(engines)
    need("um motor toca no corpo", GV.hits(engines, btree, base, lambda q: math.hypot(q.x, q.y) > P.ENGINE_AT[0] - 0.25 and q.z > P.ENGINE_AT[1] + X.PUMP_Z - X.PUMP_X * math.sin(math.radians(P.ENGINE_TILT)) - 0.01))      # só o gimbal e a entrada das bombas encostam
    u, t = leg_frame(P.LEG_YAWS[0])
    hip = u * P.HIP[0] + Vector((0, 0, P.HIP[1]))
    for k in range(11):
        items = {n: m for n, m, g in transforms(k / 10) if g == "Leg_1"}
        knee, ankle = items["Shin"].translation, items["Foot"].translation
        bms = {n: GV.merged([(n, m, "")], parts) for n, m in items.items()}
        for n, bm in bms.items():
            need(f"patas {10 * k}% abertas, {n} no corpo", GV.hits(bm, btree, base, lambda q: near_line(q, hip, t, 0.30)))
            need(f"patas {10 * k}% abertas, {n} num motor", GV.hits(bm, etree, engines))
        for a, b, c in (("Thigh", "Shin", knee), ("Shin", "Foot", ankle), ("Thigh", "Foot", None)):
            need(f"patas {10 * k}% abertas, {a} e {b}", GV.hits(bms[a], BVHTree.FromBMesh(bms[b]), bms[b], lambda q: c is not None and near_line(q, c, t, 0.30)))
        for bm in bms.values():
            bm.free()
    feet = GV.merged([x for x in transforms() if x[0] == "Foot"], parts)
    low = min(v.co.z for v in feet.verts)
    feet.free()
    if abs(low) > 0.005:
        PROBLEMS.append(f"as sapatas ficam a {1000 * low:.0f} mm do chão")
    legs = GV.merged([x for x in transforms() if x[0] in ("Thigh", "Shin", "Foot")], parts)
    ltree = BVHTree.FromBMesh(legs)
    for what, z in (("presa", P.MODULE_LOW), ("no chão", 0.0)):
        cargo = GV.merged([("Module", Tr((0, 0, z)), "")], parts)
        for name, tree, bm in (("no corpo", btree, base), ("numa pata", ltree, legs), ("num motor", etree, engines)):
            need(f"a carga {what} toca {name}", GV.hits(cargo, tree, bm))
        cargo.free()
    legs.free()
    top = P.MODULE_LOW + P.MODULE_TOP + P.EYE_H
    print(f"Caranguejeira: a carga presa fica a {100 * P.MODULE_LOW:.0f} cm do chão, com {100 * (P.WINCH_Z - top):.0f} mm de cabo; o bocal mais baixo, a {P.ENGINE_AT[1] + P.engine_exit()[1]:.2f} m")
    # a pilha na carenagem da Sucuri
    nose = {n: SB.make(n) for n in ("Unit", "Fairing_A", "Fairing_B")}
    H = SU.PARTS["Unit"][0]
    shell = GV.merged([("Unit", Tr((0, 0, -H)), ""), ("Fairing_A", Matrix(), ""), ("Fairing_B", Matrix(), "")], nose)
    tree = BVHTree.FromBMesh(shell)
    items = stack()
    st = GV.merged([x for x in items if x[2] == "Stage"], parts)
    cr = GV.merged([x for x in items if x[2] == "Cradle"], parts)
    ship = GV.merged([x for x in items if x[2] not in ("Stage", "Cradle", "Module")], parts)
    cargo = GV.merged([x for x in items if x[2] == "Module"], parts)
    whole = GV.merged(items, parts)
    wide = max(math.hypot(v.co.x, v.co.y) for v in whole.verts)
    gap = min(tree.find_nearest(v.co)[3] for v in whole.verts if v.co.z > 0.15)      # o anel de baixo do estágio apoia no suporte da carga
    print(f"Caranguejeira na Sucuri: raio de {wide:.2f} m dobrada (livre: {P.ENVELOPE_R:.2f}); a menor folga é de {100 * gap:.0f} cm; a pilha tem {max(v.co.z for v in whole.verts):.2f} m")
    if wide > P.ENVELOPE_R or gap < 0.05:
        PROBLEMS.append(f"não cabe na carenagem da Sucuri: raio {wide:.3f}, folga {gap:.3f}")
    need("a pilha toca na carenagem", GV.hits(whole, tree, shell, lambda q: abs(q.z) < 0.03 and math.hypot(q.x, q.y) < P.STAGE_RING[1] + 0.02))
    top = P.STAGE_H
    rest = top + P.CRADLE_H
    need("o berço toca no estágio", GV.hits(cr, BVHTree.FromBMesh(st), st, lambda q: abs(q.z - top) < 0.03))
    need("a nave toca no estágio", GV.hits(ship, BVHTree.FromBMesh(st), st))
    need("a nave toca no berço", GV.hits(ship, BVHTree.FromBMesh(cr), cr, lambda q: abs(q.z - rest) < 0.08))
    need("a carga toca no berço", GV.hits(cargo, BVHTree.FromBMesh(cr), cr))
    need("a carga toca no estágio", GV.hits(cargo, BVHTree.FromBMesh(st), st))
    eng = GV.merged([x for x in items if x[0] == "Brake_Engine"], parts)
    body_only = GV.merged([x for x in items if x[0] == "Brake_Stage"], parts)
    need("o motor do estágio toca nele", GV.hits(eng, BVHTree.FromBMesh(body_only), body_only, lambda q: q.z > P.STAGE_GIMBAL - 0.05))
    for bm in (base, engines, shell, st, cr, ship, cargo, whole, eng, body_only):
        bm.free()
    return nose


# --- Revisão -----------------------------------------------------------------------------------------------------------------------------------------------

def put(objs, items, base=Matrix()):
    flip = Matrix.Diagonal((1, -1, 1, 1)) if K.FBX_MIRROR_Y else Matrix()
    out = []
    for name, m, *_ in items:
        o = bpy.data.objects.new("Vista_" + name, objs[name if name.startswith("SM_") else asset(name)].data)
        o.matrix_world = flip @ base @ m @ flip
        bpy.context.scene.collection.objects.link(o)
        out.append(o)
    return out


def review(objs):
    shoot = G.big_scene(objs)
    H = SU.PARTS["Unit"][0]
    unit, half = SU.asset("Unit"), SU.asset("Fairing_B")
    lowered = 0.0

    def push(name, group):
        if group.startswith("Leg_"):
            a = math.radians(P.LEG_YAWS[int(group[-1]) - 1])
            return Vector((math.cos(a), math.sin(a), 0)) * {"Thigh": 1.6, "Shin": 2.8, "Foot": 3.6}[name] + Vector((0, 0, {"Thigh": 0.4, "Shin": 0.0, "Foot": -0.2}[name]))
        if group.startswith("Engine_"):
            a = math.radians(P.ENGINE_YAWS[int(group[-2:])])
            return Vector((math.cos(a), math.sin(a), -0.6)) * 1.3
        return {"Module": Vector((0, 0, -1.3)), "Cable": Vector((0, 0, -0.65))}.get(group, Vector())
    sets = {"pousada": put(objs, transforms(1.0, lowered)), "carga": put(objs, transforms(1.0, P.MODULE_LOW)), "abrindo": put(objs, transforms(0.45, P.MODULE_LOW, cable=False), Tr((0, 0, 1.5))),
            "dobrada": put(objs, stack()),
            "sucuri": put(objs, stack(), Tr((0, 0, H))) + put(objs, [(unit, Matrix(), ""), (half, Tr((0, 0, H)), "")]),
            "estagio": put(objs, [x for x in stack() if x[2] == "Stage"]),
            "explodida": put(objs, [(n, Tr(push(n, g)) @ m, g) for n, m, g in transforms(1.0, P.MODULE_LOW)], Tr((0, 0, 1.6)))}
    for g in sets.values():
        for o in g:
            o.hide_render = True
    only = next((a.split("=")[1].split(",") for a in sys.argv if a.startswith("--shots=")), [])
    shots = [("pousada", (21.0, -9.5, 8.6), (0.0, 0.0, 4.6), 36, 0.0), ("frente", (22.0, 1.2, 5.0), (0.0, 0.0, 4.6), 40, 0.0, "pousada"), ("carga", (19.0, 10.0, 6.0), (0.0, 0.0, 4.2), 36, 0.0),
             ("topo", (7.2, -5.2, 13.2), (-0.2, 0.0, 7.8), 34, 0.1, "pousada"), ("guinchos", (5.6, -3.4, 1.4), (0.6, 0.0, 4.9), 30, 0.3, "carga"),
             ("motor_perto", (4.7, -1.5, 5.75), (2.80, 0.0, 5.75), 38, 0.3, "pousada"),
             ("motor_lado", (3.9, 2.9, 5.3), (2.75, 0.0, 5.7), 40, 0.3, "pousada"), ("pata", (8.6, 6.6, 6.0), (3.4, 2.0, 5.2), 34, 0.1, "pousada"), ("canela", (7.7, 4.9, 7.4), (5.2, 2.9, 6.5), 40, 0.1, "pousada"), ("canela_baixo", (8.6, 4.4, 4.6), (5.9, 3.3, 3.4), 40, 0.1, "pousada"), ("pe", (9.8, 5.8, 1.4), (6.0, 3.4, 0.8), 34, 0.1, "pousada"), ("motor", (6.4, -2.6, 4.2), (2.9, 0.0, 5.6), 32, 0.2, "pousada"),
             ("abrindo", (20.0, -9.0, 9.0), (0.0, 0.0, 5.8), 36, 0.0), ("dobrada", (19.0, -10.4, 8.4), (0.0, 0.0, 6.4), 36, 0.0), ("sucuri", (16.0, 21.0, 12.0), (0.0, 0.0, 9.0), 34, 0.0),
             ("estagio", (7.6, -4.6, 3.2), (0.0, 0.0, 1.9), 34, 0.1), ("explodida", (24.0, -14.0, 11.0), (0.0, 0.0, 4.4), 34, 0.0)]
    for name, eye, aim, lens, light, *use in shots:
        if only and name not in only:
            continue
        group = sets[use[0] if use else name]
        for o in group:
            o.hide_render = False
        shoot(OUT / f"review_caranguejeira_{name}.png", eye, aim, lens, light)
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
        for s, (p, yaw) in dict(socks).items():
            artlib.socket(obj, s, p, K.FBX_MIRROR_Y, math.radians(yaw))
        objs[name] = obj
        print(f"{name:30s} tri={artlib.triangle_count(obj):7d}  slots={[m.name for m in obj.data.materials]}")
        if save and "--no-export" not in args:
            export(obj)
        for c in obj.children:
            c.name = f"{name}:{c.name}"
    parts = {k: make(k) for k in KEYS}
    PROBLEMS.extend(encaixe.apart_report(transforms(), parts))
    for k, part in parts.items():
        check_part(k, part)
    nose = check_all(parts)
    for k, part in parts.items():
        done(asset(k), part, sockets(k))
    for n, part in nose.items():                # a ponta da Sucuri, só para as imagens
        done(SU.asset(n), part, save=False)
    print(f"Caranguejeira: {sum(P.MASS.values()) / 1000:.1f} t com a carga, {P.delta_v():.0f} m/s ({P.delta_v(0):.0f} sem carga); estágio {sum(P.STAGE_MASS.values()) / 1000:.1f} t, "
          f"{P.stage_delta_v():.0f} m/s; pilha {P.stack_mass() / 1000:.1f} t; dobra {tuple(round(a, 1) for a in P.leg_angles(0))}")
    if PROBLEMS:
        print("Caranguejeira fora das medidas:\n  " + "\n  ".join(PROBLEMS))
        if "--force" not in args:
            raise SystemExit(1)
    if "--review" in args:
        review(objs)


if __name__ == "__main__":
    main()
