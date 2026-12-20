"""Medidas do Quero-quero Lunar, o módulo de pouso para dois astronautas, em metros.

Fonte única para o gerador (build_quero_lunar.py) e para a verificação na Unreal (import_to_unreal.py). Regras em
docs/Arte/ContratoDeModelagem.md, seção Quero-quero Lunar.

Um estágio só: desce, sobe inteiro e pode ser reabastecido. z = 0 é o chão, com as pernas abertas. A frente, com a porta e a escada, é +X. Viaja na
carenagem de carga do Guará, em cima de um berço, com as pernas e os painéis dobrados.
"""

import math

import guara_params as GU

ENVELOPE_R = GU.R3 - GU.FAIRING_WALL - 0.10             # o espaço livre na carenagem do Guará: 2,55 m de raio
FRAME_R, FRAME_Z = 2.02, (1.55, 3.05)           # o quadro octogonal: o raio dos nós e as duas alturas
DECK_Z, CABIN_TOP, DOCK_R, DOCK_TOP = 3.22, 5.23, 0.62, 0.44
TANK_R, TANK_AT, TANK_Z = 0.72, 1.10, 2.30      # os quatro tanques: raio, distância do eixo e altura
ENGINE, GIMBAL_Z, ENGINE_YAW = (1.10, 1.55), 2.15, 50.0         # diâmetro da saída e comprimento; altura do gimbal; o giro que põe a bomba entre dois tanques

# As pernas: giram no quadril, e um braço de dois elos, com joelho, as trava abertas
LEG_YAWS = (45.0, 135.0, 225.0, 315.0)
HIP = (2.02, 2.95)              # raio e altura do quadril
ANKLE = (3.30, 0.22)            # raio e altura do tornozelo, com a perna aberta
PAD_R = 0.46
BRACE_AT = (1.90, 1.42)         # onde o braço prende no quadro
BRACE_ON = 0.55                 # e em que fração da perna, do quadril ao tornozelo
LEG = (ANKLE[0] - HIP[0], ANKLE[1] - HIP[1])            # do quadril ao tornozelo, aberta, no sistema da perna (x para fora, z para cima)
LEG_FOLD = math.degrees(math.atan2(LEG[0], -LEG[1]))    # graus em torno do Y local para a perna ficar na vertical

# Os painéis, como os do Tatu, com duas folhas
WING_AT, WING_YAWS = (1.12, 4.62), (90.0, 270.0)
PANEL_W, PANEL_L, PANEL_GAP, HINGE_FRONT = 1.10, 0.74, 0.045, 0.032
STEP = PANEL_L + PANEL_GAP

RCS_YAWS, RCS_Z = (45.0, 135.0, 225.0, 315.0), 4.86
VENT_YAWS, VENT_Z = (130.0, 230.0), 4.52
CRADLE_H = 0.32                 # quanto o berço levanta a nave: o z = 0 dela, acima do encaixe do foguete

MASS = {"dry": 3000, "propellant": 7100}        # kg
ENGINE_ISP, ENGINE_KN, CREW = 325, 40, 2
DENSITY = 1180                  # kg/m³, a média dos dois propelentes

PIECES = ("Body", "Engine", "Leg", "BraceA", "BraceB", "WingArm", "WingPanel_1", "WingPanel_2", "Cradle")


def asset(part):
    return f"SM_QueroLunar_{part}"


def turn(p, deg):
    """Gira o ponto (x, z) em torno do Y local, como a Unreal e o Blender: o ângulo positivo leva o +X para −Z."""
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return p[0] * c + p[1] * s, -p[0] * s + p[1] * c


def brace_point(fold):
    """Onde o braço prende na perna, com ela dobrada `fold` graus, a partir do quadril."""
    return turn((LEG[0] * BRACE_ON, LEG[1] * BRACE_ON), fold)


BRACE_BASE = (BRACE_AT[0] - HIP[0], BRACE_AT[1] - HIP[1])
LINK = math.dist(brace_point(0.0), BRACE_BASE) / 2 + 0.0004             # cada elo: abertos, os dois ficam em linha reta


def brace_angles(fold):
    """Os giros do 1º elo, no quadro, e do 2º, em relação ao 1º, em graus em torno do Y local. O joelho dobra para baixo."""
    (px, pz), (bx, bz) = brace_point(fold), BRACE_BASE
    dx, dz = px - bx, pz - bz
    d = min(math.hypot(dx, dz), 2 * LINK - 1e-9)
    aim, bend = math.degrees(math.atan2(-dz, dx)), math.degrees(math.acos(d / 2 / LINK))
    return aim + bend, -2 * bend


def ring_sockets(name, yaws, r, z):
    return {f"{name}_{k + 1}": ((r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), z), a % 360.0) for k, a in enumerate(yaws)}


def sockets(part):
    """Nome -> (posição, yaw em graus)."""
    if part == "Body":
        wings = {f"Wing_{k}": (p, a) for k, (p, a) in zip("AB", ring_sockets("W", WING_YAWS, *WING_AT).values())}
        return {"Dock": ((0.0, 0.0, CABIN_TOP), 0.0), "Engine_00": ((0.0, 0.0, GIMBAL_Z), ENGINE_YAW), **ring_sockets("Leg", LEG_YAWS, *HIP), **ring_sockets("Brace", LEG_YAWS, *BRACE_AT), **wings,
                **ring_sockets("Rcs", RCS_YAWS, 0.99, RCS_Z), **ring_sockets("Vent", VENT_YAWS, 1.07, VENT_Z - 0.06)}
    return {"Engine": {"Exhaust": ((0.0, 0.0, -ENGINE[1]), 0.0)}, "BraceA": {"Knee": ((LINK, 0.0, 0.0), 0.0)}, "WingArm": {"Panel_1": ((0.0, 0.0, 0.0), 0.0)},
            "WingPanel_1": {"Panel_2": ((STEP, 0.0, HINGE_FRONT), 0.0)}, "Cradle": {"Ship": ((0.0, 0.0, CRADLE_H), 0.0)}}.get(part, {})


PANEL_MID, PANEL_FOLD = {1: 0.0, 2: -HINGE_FRONT}, {1: 90.0, 2: -180.0}


def delta_v():
    return ENGINE_ISP * 9.80665 * math.log(sum(MASS.values()) / MASS["dry"])


def check():
    e = []
    if 4 * 4 / 3 * math.pi * TANK_R ** 3 * DENSITY < MASS["propellant"]:
        e.append("o propelente não cabe nos tanques")
    if GIMBAL_Z - ENGINE[1] < 0.45:
        e.append("o bocal fica perto demais do chão")
    if sum(MASS.values()) > GU.PAYLOAD_MOON:
        e.append("pesado demais para o Guará")
    if CRADLE_H + CABIN_TOP + DOCK_TOP > GU.FAIRING_CYL:
        e.append("mais alto que o trecho reto da carenagem do Guará")
    if delta_v() < 3800:
        e.append(f"{delta_v():.0f} m/s não dão para descer na Lua e subir")
    if e:
        raise ValueError("quero_lunar_params: " + "; ".join(e))


check()
