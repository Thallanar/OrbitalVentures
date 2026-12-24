"""Gera as peças do Quero-quero Lunar, o módulo de pouso (SM_QueroLunar_*), e exporta um FBX por peça em Intermediate/Art/.

    blender -b -P Tools/Art/build_quero_lunar.py               # só os FBX
    blender -b -P Tools/Art/build_quero_lunar.py -- --review   # FBX e Intermediate/Art/Imagens/revisao/naves/quero-quero-lunar/review_lunar_*.png (--shots=a,b escolhe)

Confere as pernas e os painéis abrindo, e a nave dobrada na carenagem do Guará. Medidas em quero_lunar_params.py; regras em
docs/Arte/ContratoDeModelagem.md, seção Quero-quero Lunar.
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
import build_guara as GR  # noqa: E402
import build_hangar as B  # noqa: E402
import build_rocket_parts as G  # noqa: E402
import build_ship_concepts as SC  # noqa: E402
import kestrel9_params as K  # noqa: E402
import quero_lunar_params as P  # noqa: E402
import ship_props as X  # noqa: E402
from build_kestrel9 import export  # noqa: E402
from lab_props import solid_lathe  # noqa: E402

OUT = B.OUT
TAU = 2 * math.pi
polar = X.polar
PROBLEMS = []
ZL, ZH = P.FRAME_Z
EDGE = P.FRAME_R * math.cos(TAU / 16)           # a distância do eixo ao meio de um lado do octógono


# --- Peças -----------------------------------------------------------------------------------------------------------------------------------------

def node(k, z, r=P.FRAME_R):
    return Vector(polar(r, TAU * (k + 0.5) / 8, z))


def frame(p, rng):
    """O quadro octogonal, com os tanques, o apoio do motor e os olhais das pernas."""
    for k in range(8):
        for z in (ZL, ZH):
            p.beam(node(k, z), node(k + 1, z), 0.09, "Accent", height=0.07)
            p.box(node(k, z), (0.15, 0.15, 0.13), "Metal", rotation_z=TAU * (k + 0.5) / 8)
            for s in (-1, 1):
                c = node(k, z) + Vector((0, 0, s * 0.065))
                p.tube(c, c + Vector((0, 0, s * 0.012)), 0.035, "Dark", 8, caps=True)
        X.strut(p, node(k, ZL), node(k, ZH), 0.036)
        if k % 2 == 0:                          # os lados das pernas ficam abertos; os outros levam a diagonal em X
            continue
        for a, b in ((ZL, ZH), (ZH, ZL)):
            X.strut(p, node(k, a), node(k + 1, b), 0.018)
    for k in range(4):
        a = TAU * k / 4
        c, s = math.cos(a), math.sin(a)
        X.tank(p, (P.TANK_AT * c, P.TANK_AT * s, P.TANK_Z), P.TANK_R, "Foil" if k % 2 else "GlossSilver", rng)
        for q in (-1, 1):                       # o berço de cada tanque, preso no convés
            p.tube(polar(P.TANK_AT, a + q * 0.30, P.TANK_Z + P.TANK_R * 0.90), polar(P.TANK_AT + 0.05, a + q * 0.42, 3.10), 0.030, "Metal", 14, caps=True)
        low = P.TANK_Z - P.TANK_R * 1.08
        p.sweep([(P.TANK_AT * c, P.TANK_AT * s, low), (P.TANK_AT * 0.95 * c, P.TANK_AT * 0.95 * s, low - 0.09), (0.825 * c, 0.825 * s, low - 0.12)], [0.034] * 3, "Metal", sides=14, cap=True)
        b = a + TAU / 8                         # entre os tanques: as vigas do motor, a garrafa de gás e os olhais
        u = Vector((math.cos(b), math.sin(b), 0))
        t = Vector((-u.y, u.x, 0))
        for z, zc in ((ZL + 0.05, 2.30), (ZH - 0.04, 2.40)):
            p.beam(u * (EDGE - 0.03) + Vector((0, 0, z)), u * 0.34 + Vector((0, 0, zc)), 0.05, "Metal", height=0.07)
        X.tank(p, polar(1.46, b, 2.42), 0.17, "GlossBlack", rng)
        f = (1.46 - 0.34) / (EDGE - 0.37)       # a garrafa fica entre as duas vigas do motor, presa por uma haste em cada polo
        for q, (z, zc) in ((-1, (ZL + 0.05, 2.30)), (1, (ZH - 0.04, 2.40))):
            p.tube(polar(1.46, b, 2.42 + q * 0.17), polar(1.46, b, zc + (z - zc) * f), 0.024, "Metal", 14, caps=True)
        hr, hz = P.HIP
        for q in (-1, 1):                       # os dois olhais do quadril e os do braço
            o = t * q * 0.53
            p.beam(u * (EDGE - 0.04) + o + Vector((0, 0, ZH - 0.02)), u * (hr + 0.02) + o + Vector((0, 0, hz)), 0.05, "Metal", height=0.15)
            p.tube(u * hr + o * 0.94 + Vector((0, 0, hz)), u * hr + o * 1.09 + Vector((0, 0, hz)), 0.070, "Accent", 24, caps=True)
            br, bz = P.BRACE_AT
            p.beam(u * (EDGE - 0.02) + t * q * 0.085 + Vector((0, 0, ZL - 0.02)), u * br + t * q * 0.085 + Vector((0, 0, bz)), 0.032, "Metal", height=0.10)
            p.tube(u * br + t * q * 0.070 + Vector((0, 0, bz)), u * br + t * q * 0.115 + Vector((0, 0, bz)), 0.040, "Accent", 20, caps=True)
    z = P.TANK_Z - P.TANK_R * 1.08 - 0.12       # o anel que junta os canos dos tanques, em volta do motor
    p.sweep([polar(0.80, TAU * k / 48, z) for k in range(49)], [0.040] * 49, "GlossSilver", sides=14)
    for k in range(4):                          # a luva em que o cano de cada tanque entra no anel
        t = TAU * k / 4
        c, d = Vector(polar(0.80, t, z)), Vector((-math.sin(t), math.cos(t), 0)) * 0.075
        p.tube(c - d, c + d, 0.054, "Metal", 18, caps=True)
    for k in range(4):
        b = TAU * (k + 0.5) / 4
        p.tube(polar(0.80, b, z + 0.03), polar(0.80, b, 2.12), 0.018, "Metal", 12, caps=True)
    solid_lathe(p, [(0.0, 2.20), (0.36, 2.20), (0.40, 2.28), (0.40, 2.46), (0.16, 2.58), (0.0, 2.58)], "Metal", 32)
    g = P.GIMBAL_Z                              # o assento do gimbal, que encosta na cabeça do motor
    solid_lathe(p, [(0.0, g - 0.004), (0.13, g - 0.004), (0.13, g + 0.020), (0.22, 2.21), (0.0, 2.21)], "Metal", 32)


def deck(p):
    """O convés: a chapa dourada, a grade de metal, o guarda-corpo, os faróis e a escada."""
    R, zd = P.FRAME_R + 0.07, P.DECK_Z
    turn = Matrix.Rotation(TAU / 16, 4, "Z")
    p.transformed(turn, lambda: (solid_lathe(p, [(0.0, 3.10), (R, 3.10), (R, zd), (0.0, zd)], "Foil", 8), p.lathe([(R + 0.008, 3.135), (R + 0.008, 3.185)], "Accent", 8)))
    edge, tan = R * math.cos(TAU / 16), math.tan(TAU / 16)
    c8 = math.cos(TAU / 16)
    p.transformed(turn, lambda: (p.lathe([(R - 0.004, zd + 0.004), ((edge - 0.10) / c8, zd + 0.004)], "Metal", 8),           # a moldura, onde pisam os postes
                                 p.lathe([((edge - 0.10) / c8, zd + 0.004), (0.88, zd + 0.004)], "Dark", 8)))                # o fundo, sob a grade
    solid_lathe(p, [(0.88, zd - 0.01), (1.00, zd - 0.01), (1.00, zd + 0.030), (0.88, zd + 0.045), (0.88, zd - 0.01)], "Metal", 64)              # o colar em volta da cabine
    d0, d1, n = 1.01, edge - 0.12, 15
    for k in range(8):                          # a grade do piso: um painel inteiro em cada lado, com a moldura e as barras de uma ponta à outra
        def panel_():
            w = lambda d: d * tan - 0.012  # noqa: E731
            z = zd + 0.014
            for d in (d0, d1):
                p.beam((d, -w(d), z), (d, w(d), z), 0.030, "Metal", height=0.028, up=(0, 0, 1))
            for q in (-1, 1):
                p.beam((d0, q * (w(d0) - 0.012), z), (d1, q * (w(d1) - 0.012), z), 0.024, "Metal", height=0.028, up=(0, 0, 1))
            for m in range(1, n):
                d = d0 + (d1 - d0) * m / n
                p.beam((d, 0.01 - w(d), zd + 0.013), (d, w(d) - 0.01, zd + 0.013), 0.012, "Metal", height=0.024, up=(0, 0, 1))
            for y in (-0.22, 0.0, 0.22):
                p.beam((d0, y, zd + 0.011), (d1, y, zd + 0.011), 0.010, "Metal", height=0.018, up=(0, 0, 1))
            for q in (-1, 1):                   # os parafusos que prendem o painel na moldura
                p.tube((d1, q * (w(d1) - 0.10), zd + 0.026), (d1, q * (w(d1) - 0.10), zd + 0.034), 0.011, "Dark", 8, caps=True)
        p.transformed(Matrix.Rotation(TAU * k / 8, 4, "Z"), panel_)
    for k in range(8):
        a, b = node(k, zd, R - 0.06), node(k + 1, zd, R - 0.06)
        p.tube(a, a + Vector((0, 0, 0.80)), 0.018, "Accent", 12, caps=True)
        p.tube(a, a + Vector((0, 0, 0.03)), 0.045, "Metal", 16, caps=True)
        gap = 0.31 if k == 7 else None          # o lado da frente tem a passagem da escada
        for h in (0.42, 0.79):
            z = Vector((0, 0, h))
            if gap is None:
                p.tube(a + z, b + z, 0.014, "Accent", 12)
                continue
            for q, e in ((a, -1), (b, 1)):
                p.tube(q + z, Vector((q.x, e * gap, zd + h)), 0.014, "Accent", 12, caps=True)
        if gap:
            for e in (-1, 1):
                q = Vector((a.x, e * gap, zd))
                p.tube(q, q + Vector((0, 0, 0.80)), 0.018, "Accent", 12, caps=True)
                p.tube(q, q + Vector((0, 0, 0.03)), 0.045, "Metal", 16, caps=True)
    head, foot = Vector((edge + 0.05, 0, zd)), Vector((2.42, 0, 0.36))
    for s in (-1, 1):
        o = Vector((0, s * 0.23, 0))
        p.tube(head + o, foot + o, 0.022, "Accent", 14, caps=True)
        p.sweep([head + o, head + o + Vector((0.02, 0, 0.45)), head + o + Vector((-0.10, 0, 0.78)), Vector((edge - 0.06, s * 0.31, zd + 0.79))], [0.018] * 4, "Accent", sides=10, cap=True)
        p.tube(Vector((EDGE, s * 0.23, ZL)), head.lerp(foot, (zd - ZL) / (zd - 0.36)) + o, 0.018, "Metal", 12, caps=True)
        for q in (0.48, 0.66):                  # os faróis de pouso
            p.box((edge - 0.02, s * q, 3.00), (0.10, 0.13, 0.14), "Metal")
            p.box((edge + 0.034, s * q, 3.00), (0.012, 0.10, 0.11), "LightPanel")
    for k in range(10):
        q = head.lerp(foot, (k + 0.6) / 10)
        for d in (-0.018, 0.018):
            p.tube(q + Vector((d, -0.23, 0)), q + Vector((d, 0.23, 0)), 0.012, "Metal", 10)


def cabin(p, rng):
    """A cabine de dois: a porta para a escada, as janelas de pouso, os jatos, os respiros e o encaixe em cima."""
    zd, H = P.DECK_Z, P.CABIN_TOP
    rc = SC.shape([(zd, 0.90), (3.5, 0.98), (4.4, 0.98), (4.85, 0.92), (H - 0.03, 0.66)])
    X.blanket(p, rc, zd, 3.62, rng, "Foil", 10, 1, 0.010)
    X.skin(p, rc, 3.62, H - 0.03, "GlossWhite", rng, 0.40, [(4.42, 4.66, "Livery"), (5.02, H - 0.03, "GlossBlack")], vertical=7)
    X.ring(p, rc, 3.63, 0.05, 0.022, "Metal", 96, 40)
    X.hatch(p, rc, 0.0, 3.98, 0.58, 0.86)
    for a in (-0.52, 0.52):
        X.window(p, rc, a, 4.60, 0.18, "GlossBlack")
    for a in (-0.42, 0.42):
        X.handrail(p, [polar(rc(z), a, z) for z in (3.68, 3.98, 4.28)], X.radial)
    for a in P.RCS_YAWS:
        X.rcs(p, rc, math.radians(a), P.RCS_Z, 0.8)
    for a, slot in zip(P.VENT_YAWS, ("Accent", "Livery")):
        X.vent(p, rc, math.radians(a), P.VENT_Z, slot)
    X.radiator(p, rc, math.pi - 0.60, math.pi + 0.60, 3.70, 4.36, 11)
    for a in (1.15, -1.15):                     # as grelhas do ar da cabine e as caixas de bordo, no convés
        X.on(p, rc, a, 4.05, lambda: (p.box((0.015, 0, 0), (0.04, 0.17, 0.11), "Metal"), [p.box((0.038, 0, z), (0.010, 0.14, 0.010), "Dark") for z in (-0.033, -0.011, 0.011, 0.033)]))
    for a, slot in ((math.pi - 0.62, "Body"), (math.pi, "Accent"), (math.pi + 0.62, "Livery2")):
        p.box(polar(1.36, a, zd + 0.20), (0.40, 0.56, 0.36), slot, rotation_z=a)
        p.box(polar(1.36, a, zd + 0.39), (0.42, 0.58, 0.03), "Metal", rotation_z=a)
        for q in (-0.17, 0.17):
            c = Vector(polar(1.57, a, zd + 0.28)) + Vector((-math.sin(a), math.cos(a), 0)) * q
            p.box(c, (0.03, 0.07, 0.09), "Metal", rotation_z=a)
    for a in P.WING_YAWS:                       # a placa em que a junta do painel gira
        t = math.radians(a)
        p.box(polar(rc(P.WING_AT[1]) + 0.012, t, P.WING_AT[1]), (0.05, 0.22, 0.22), "Metal", rotation_z=t)
    solid_lathe(p, [(0.66, H - 0.05), (0.72, H - 0.05), (0.72, H + 0.005), (0.0, H + 0.005)], "Metal", 64)
    X.dock(p, H, P.DOCK_R)
    X.dish(p, Matrix.Translation((-1.02, 0.0, 5.35)) @ Matrix.Rotation(math.radians(-38), 4, "Y"), 0.28, 0.62)


def body(p):
    rng = B.seeded("quero-lunar")
    frame(p, rng)
    deck(p)
    cabin(p, rng)


def engine(p):
    X.engine(p, *P.ENGINE, (0.0, 0.0, 0.0))


def leg(p):
    """A perna aberta: duas longarinas que se juntam no amortecedor, e a sapata. O pivô é o quadril, com +X para fora."""
    F = Vector((P.LEG[0], 0, P.LEG[1]))
    d = F.normalized()
    y = Vector((0, 1, 0))
    w, join = 0.42, 0.80
    half = lambda f: w + (0.055 - w) * f / join  # noqa: E731
    p.tube(-y * (w + 0.05), y * (w + 0.05), 0.050, "GlossSilver", 24, caps=True)
    for s in (-1, 1):
        a, b = y * s * w, F * join + y * s * 0.055
        p.tube(a, b, 0.045, "GlossSilver", 20, caps=True)
        p.tube(a, a.lerp(b, 0.06), 0.072, "Metal", 22, caps=True)
        p.tube(a.lerp(b, 0.14), a.lerp(b, 0.50), 0.054, "Foil", 20, caps=True)
        p.sweep([a.lerp(b, f) + Vector((0.055, 0, 0.02)) for f in (0.05, 0.3, 0.6, 0.95)], [0.010] * 4, "Dark", sides=8)
    for f in (0.12, 0.30):                      # as travessas, acima do pino do braço
        p.tube(F * f - y * half(f), F * f + y * half(f), 0.026, "Metal", 16)
    p.beam(F * 0.12 - y * half(0.12), F * 0.30 + y * half(0.30), 0.030, "Metal")
    q = F * P.BRACE_ON
    p.tube(q - y * (half(P.BRACE_ON) + 0.03), q + y * (half(P.BRACE_ON) + 0.03), 0.026, "Accent", 18, caps=True)
    p.tube(F * (join - 0.05), F * 0.88, 0.088, "GlossBlack", 28, caps=True)                 # o amortecedor: a camisa e a haste
    p.tube(F * 0.865, F * 0.885, 0.104, "Accent", 28, caps=True)
    p.tube(F * 0.87, F, 0.056, "GlossSilver", 24, caps=True)
    X.joint(p, F, y, 0.085, 0.075, "Metal")
    X.foot(p, (F.x, 0, -P.HIP[1]), P.PAD_R)
    assert d.z < 0


def brace(second):
    """Um elo do braço que trava a perna. O pivô é a ponta de dentro, com +X ao longo dele."""
    def build(p):
        L = P.LINK
        if not second:
            p.beam((0.0, 0, 0), (L - 0.02, 0, 0), 0.045, "GlossBlack", height=0.060)
            p.tube((0, -0.062, 0), (0, 0.062, 0), 0.034, "GlossSilver", 20, caps=True)
            p.tube((L, -0.026, 0), (L, 0.026, 0), 0.040, "Accent", 22, caps=True)
            for s in (-1, 1):
                p.beam((0.08, s * 0.024, 0), (L - 0.08, s * 0.024, 0), 0.006, "Accent", height=0.022)
            return
        for s in (-1, 1):                       # o segundo elo é um garfo, e o primeiro dobra por dentro dele
            p.beam((0.0, s * 0.040, 0), (L, s * 0.040, 0), 0.018, "GlossSilver", height=0.055)
            p.tube((0, s * 0.030, 0), (0, s * 0.058, 0), 0.040, "Metal", 22, caps=True)
            p.tube((L, s * 0.030, 0), (L, s * 0.056, 0), 0.042, "Metal", 22, caps=True)
        p.tube((L * 0.62, -0.032, 0), (L * 0.62, 0.032, 0), 0.012, "Metal", 12)
    return build


def wing_arm(p):
    """A junta que gira a asa para o Sol e a barra da primeira dobradiça. O pivô é a dobradiça, com +X para fora."""
    back = P.WING_AT[0] - 0.98
    p.tube((-back, 0, 0), (-0.012, 0, 0), 0.058, "GlossSilver", 28, caps=True)
    p.tube((-back * 0.60, 0, 0), (-back * 0.32, 0, 0), 0.070, "Accent", 28, caps=True)
    w = P.PANEL_W
    p.tube((0, -w * 0.44, 0), (0, w * 0.44, 0), 0.011, "GlossSilver", 14, caps=True)
    p.beam((-0.014, -w * 0.42, 0), (-0.014, w * 0.42, 0), 0.018, "Metal", height=0.030)


def panel(k):
    return lambda p: X.leaf_panel(p, B.seeded(f"lunar{k}"), P.PANEL_W, P.PANEL_L, P.PANEL_GAP, P.PANEL_MID[k], P.HINGE_FRONT if k == 1 else None)


def cradle(p):
    """O berço, que fica no foguete: o anel que prende no Guará e oito escoras até os nós de baixo do quadro."""
    solid_lathe(p, [(1.20, 0.0), (1.46, 0.0), (1.46, 0.09), (1.36, 0.14), (1.28, 0.14), (1.20, 0.09), (1.20, 0.0)], "Metal", 96)
    p.lathe([(1.462, 0.025), (1.462, 0.065)], "Accent", 96)
    for k in range(48):
        t = TAU * k / 48
        p.tube(polar(1.41, t, 0.112), polar(1.41, t, 0.130), 0.016, "Dark", 6, caps=True, smooth=False)
    z = P.CRADLE_H + ZL - 0.085                 # o topo das escoras, logo abaixo dos nós
    for k in range(8):
        t = TAU * (k + 0.5) / 8
        top = Vector(polar(P.FRAME_R, t, z))
        for q in (-1, 1):
            X.strut(p, polar(1.32, t + q * 0.20, 0.13), top - Vector((0, 0, 0.07)), 0.034, "GlossWhite")
        p.box(top - Vector((0, 0, 0.045)), (0.15, 0.15, 0.09), "Accent", rotation_z=t)


MAKE = {"Body": body, "Engine": engine, "Leg": leg, "BraceA": brace(False), "BraceB": brace(True), "WingArm": wing_arm, "WingPanel_1": panel(1), "WingPanel_2": panel(2), "Cradle": cradle}


def make(name):
    part = artlib.Part(P.asset(name))
    MAKE[name](part)
    return part


# --- Montagem e conferências ----------------------------------------------------------------------------------------------------------------------------------

Tr = Matrix.Translation


def R(a, ax):
    return Matrix.Rotation(math.radians(a), 4, ax)


def transforms(legs=1.0, wings=1.0, sun=0.0):
    """[(peça, matriz, grupo)] da nave, com z = 0 no chão. `legs` e `wings`: de 0 (dobrados) a 1 (abertos); `sun`: graus que os painéis giram."""
    out = [("Body", Matrix(), "Body")]
    fold = P.LEG_FOLD * (1 - legs)
    first, second = P.brace_angles(fold)
    for sock, (q, yaw) in P.sockets("Body").items():
        m = Tr(q) @ R(yaw, "Z")
        if sock == "Engine_00":
            out.append(("Engine", m, "Engine"))
        elif sock.startswith("Leg_"):
            out.append(("Leg", m @ R(fold, "Y"), sock))
        elif sock.startswith("Brace_"):
            a = m @ R(first, "Y")
            out += [("BraceA", a, sock), ("BraceB", a @ Tr(P.sockets("BraceA")["Knee"][0]) @ R(second, "Y"), sock)]
        elif sock.startswith("Wing_"):
            m = m @ R(sun if sock == "Wing_A" else -sun, "X")
            out.append(("WingArm", m, sock))
            for k, host in ((1, "WingArm"), (2, "WingPanel_1")):
                m = m @ Tr(P.sockets(host)[f"Panel_{k}"][0]) @ R(P.PANEL_FOLD[k] * (1 - wings), "Y")
                out.append((f"WingPanel_{k}", m, sock))
    return out


def check_part(name, part):
    vs = [v.co for v in part.bm.verts]
    lo, hi, far = min(v.z for v in vs), max(v.z for v in vs), max(v.x for v in vs)
    ok = {"Body": abs(hi - P.CABIN_TOP - P.DOCK_TOP) < 0.25 and lo > 0.3, "Engine": abs(lo + P.ENGINE[1]) < 0.01, "Leg": abs(lo + P.HIP[1]) < 0.005 and abs(far - P.LEG[0] - P.PAD_R) < 0.01,
          "BraceA": abs(far - P.LINK - 0.04) < 0.005, "BraceB": abs(far - P.LINK - 0.042) < 0.005, "Cradle": abs(lo) < 0.005}.get(name, True)
    if not ok:
        PROBLEMS.append(f"{part.name}: z de {lo:.3f} a {hi:.3f}, até x = {far:.3f}")


def check_all(parts):
    """As pernas e os braços abrindo, com as pontas do braço no lugar; os painéis; o motor; e a nave dobrada no berço, dentro da carenagem do Guará."""
    def need(what, bad):
        if bad:
            PROBLEMS.append(f"{what}: {bad}")

    def near_line(q, p0, p1, r):                # perto de um eixo de dobradiça
        d = (p1 - p0).normalized()
        return ((q - p0) - d * (q - p0).dot(d)).length < r
    base = GV.merged([("Body", Matrix(), "")], parts)
    btree = BVHTree.FromBMesh(base)
    eng = GV.merged([x for x in transforms() if x[0] == "Engine"], parts)
    need("o motor toca no corpo", GV.hits(eng, btree, base, lambda q: q.z > P.GIMBAL_Z - 0.10))
    eng.free()
    u = Vector((math.cos(math.radians(45)), math.sin(math.radians(45)), 0))
    t = Vector((-u.y, u.x, 0))
    hip, root = u * P.HIP[0] + Vector((0, 0, P.HIP[1])), u * P.BRACE_AT[0] + Vector((0, 0, P.BRACE_AT[1]))
    for k in range(11):
        items = {n: m for n, m, g in transforms(k / 10) if g in ("Leg_1", "Brace_1")}
        end = items["BraceB"] @ Vector((P.LINK, 0, 0))
        pin = items["Leg"] @ Vector((P.LEG[0] * P.BRACE_ON, 0, P.LEG[1] * P.BRACE_ON))
        if (end - pin).length > 0.002:
            PROBLEMS.append(f"pernas {10 * k}% abertas: o braço erra o pino por {1000 * (end - pin).length:.0f} mm")
        knee = items["BraceB"].translation
        bms = {n: GV.merged([(n, m, "")], parts) for n, m in items.items()}
        for n, bm in bms.items():
            need(f"pernas {10 * k}% abertas, {n} no corpo", GV.hits(bm, btree, base, lambda q: near_line(q, hip, hip + t, 0.10) or near_line(q, root, root + t, 0.07)))
        for a, b, c in (("Leg", "BraceA", None), ("Leg", "BraceB", pin), ("BraceA", "BraceB", knee)):
            need(f"pernas {10 * k}% abertas, {a} e {b}", GV.hits(bms[a], BVHTree.FromBMesh(bms[b]), bms[b], lambda q: c is not None and near_line(q, c, c + t, 0.06)))
        for bm in bms.values():
            bm.free()
    c = Vector(P.sockets("Body")["Wing_A"][0])
    for w, sun in [(k / 10, 0.0) for k in range(11)] + [(1.0, s) for s in (45.0, 90.0, 135.0, 180.0)]:
        bm = GV.merged([x for x in transforms(1.0, w, sun) if x[2] == "Wing_A"], parts)
        need(f"painéis {100 * w:.0f}% abertos, giro {sun:.0f}°", GV.hits(bm, btree, base, lambda q: (q - c).length < 0.16))
        bm.free()
    base.free()
    foot = min(v.co.z for v in parts["Leg"].bm.verts) + P.HIP[1]
    print(f"Quero-quero Lunar: as sapatas ficam a {1000 * foot:.0f} mm do chão, e o bocal, a {100 * (P.GIMBAL_Z - P.ENGINE[1]):.0f} cm")
    GU = GR.P
    nose = {n: GR.make(n) for n in ("Unit", "Fairing_A", "Fairing_B")}
    H = GU.PARTS["Unit"][0]
    shell = GV.merged([("Unit", Tr((0, 0, -H)), ""), ("Fairing_A", Matrix(), ""), ("Fairing_B", Matrix(), "")], nose)
    tree = BVHTree.FromBMesh(shell)
    up = Tr((0, 0, P.CRADLE_H))
    ship = GV.merged([(n, up @ m, g) for n, m, g in transforms(0.0, 0.0)], parts)
    stand = GV.merged([("Cradle", Matrix(), "")], parts)
    wide = max(math.hypot(v.co.x, v.co.y) for v in ship.verts)
    gap = min(tree.find_nearest(v.co)[3] for v in ship.verts)
    print(f"Quero-quero Lunar no Guará: raio de {wide:.2f} m dobrado (livre: {P.ENVELOPE_R:.2f}); a menor folga é de {100 * gap:.0f} cm")
    if wide > P.ENVELOPE_R or gap < 0.05:
        PROBLEMS.append(f"não cabe na carenagem do Guará: raio {wide:.3f}, folga {gap:.3f}")
    need("a nave toca na carenagem", GV.hits(ship, tree, shell))
    need("o berço toca na nave", GV.hits(stand, BVHTree.FromBMesh(ship), ship, lambda q: abs(q.z - (P.CRADLE_H + ZL - 0.085)) < 0.03))
    need("o berço toca no foguete", GV.hits(stand, tree, shell, lambda q: abs(q.z) < 0.03))
    for bm in (shell, ship, stand):
        bm.free()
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
    GU = GR.P
    up, H = Tr((0, 0, P.CRADLE_H)), GU.PARTS["Unit"][0]
    unit, half = GU.asset("Unit"), GU.asset("Fairing_B")
    boom = {"Engine": Vector((0, 0, -1.7)), "Wing_A": Vector((0, 1.1, 0.3)), "Wing_B": Vector((0, -1.1, 0.3))}

    def push(name, group):
        if name == "Leg" or group.startswith("Brace_"):
            a = math.radians(P.LEG_YAWS[int(group[-1]) - 1])
            return Vector((math.cos(a), math.sin(a), 0)) * (2.1 if name == "Leg" else 0.8 if name == "BraceA" else 1.4)
        return boom.get(group, Vector())
    sets = {"pousado": put(objs, transforms(1.0, 1.0, 70.0)), "abrindo": put(objs, transforms(0.45, 0.5), Tr((0, 0, 1.2))), "dobrado": put(objs, transforms(0.0, 0.0), Tr((0, 0, 1.2))),
            "guara": put(objs, transforms(0.0, 0.0), Tr((0, 0, H)) @ up) + put(objs, [("Cradle", Tr((0, 0, H)), ""), (unit, Matrix(), ""), (half, Tr((0, 0, H)), "")]),
            "explodido": put(objs, [(n, Tr(push(n, g)) @ m, g) for n, m, g in transforms(1.0, 1.0, 90.0)], Tr((0, 0, 1.9))) + put(objs, [("Cradle", Tr((0, 0, 0.0)), "")], Tr((0, -7.4, 0)))}
    for g in sets.values():
        for o in g:
            o.hide_render = True
    only = next((a.split("=")[1].split(",") for a in sys.argv if a.startswith("--shots=")), [])
    shots = [("conves", (4.3, -1.7, 5.3), (1.15, 0.0, 3.35), 40, 0.1, "pousado"), ("conves_costas", (-2.6, -3.6, 5.4), (-0.7, -0.8, 3.3), 38, 0.2, "pousado"),
             ("garrafas", (3.1, 1.3, 2.1), (0.9, 0.95, 2.4), 34, 0.4, "pousado"), ("painel_costas", (-3.2, 3.0, 5.3), (0.0, 2.0, 4.6), 34, 0.2, "pousado"),
             ("pousado", (10.5, -5.4, 5.0), (0.0, 0.0, 2.8), 38, 0.0), ("frente", (12.0, 0.8, 3.2), (0.0, 0.0, 2.8), 42, 0.0, "pousado"), ("cabine", (4.6, -2.6, 5.6), (0.2, 0.0, 4.35), 36, 0.0, "pousado"), ("perna", (5.6, 0.4, 2.1), (1.9, 1.9, 1.55), 34, 0.1, "pousado"),
             ("motor", (4.8, -3.6, 0.9), (0.0, 0.0, 1.9), 30, 0.3, "pousado"), ("costas", (-8.6, 5.6, 5.4), (0.0, 0.0, 2.9), 36, 0.2, "pousado"), ("abrindo", (10.0, -5.6, 5.0), (0.0, 0.0, 3.6), 36, 0.0), ("dobrado", (9.5, -5.2, 5.2), (0.0, 0.0, 3.9), 37, 0.0),
             ("guara", (9.5, 13.0, 8.5), (0.0, 0.0, 4.8), 34, 0.0), ("explodido", (15.5, -9.5, 8.0), (0.0, -1.3, 3.2), 33, 0.0)]
    for name, eye, aim, lens, light, *use in shots:
        if only and name not in only:
            continue
        group = sets[use[0] if use else name]
        for o in group:
            o.hide_render = False
        shoot(OUT / f"review_lunar_{name}.png", eye, aim, lens, light)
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
    parts = {n: make(n) for n in P.PIECES}
    PROBLEMS.extend(encaixe.apart_report(transforms(), parts))
    for n, part in parts.items():
        check_part(n, part)
        PROBLEMS.extend(encaixe.report(part) + encaixe.loose_ends(part))
    nose = check_all(parts)
    for n, part in parts.items():
        done(P.asset(n), part, P.sockets(n))
    for n, part in nose.items():                # a ponta do Guará, só para as imagens
        done(GR.P.asset(n), part, save=False)
    print(f"Quero-quero Lunar: {sum(P.MASS.values()) / 1000:.1f} t, {P.delta_v():.0f} m/s; perna dobra {P.LEG_FOLD:.1f}°; braço aberto {tuple(round(a, 1) for a in P.brace_angles(0))}, dobrado {tuple(round(a, 1) for a in P.brace_angles(P.LEG_FOLD))}")
    if PROBLEMS:
        print("Quero-quero Lunar fora das medidas:\n  " + "\n  ".join(PROBLEMS))
        if "--force" not in args:
            raise SystemExit(1)
    if "--review" in args:
        review(objs)


if __name__ == "__main__":
    main()
