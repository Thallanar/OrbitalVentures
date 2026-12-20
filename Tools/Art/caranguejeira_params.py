"""Medidas da Caranguejeira, o módulo que pousa a carga pesada na Lua, e do estágio de frenagem que a leva até a órbita da Lua, em metros.

Fonte única para o gerador (build_caranguejeira.py) e para a verificação na Unreal (import_to_unreal.py). Regras em
docs/Arte/ContratoDeModelagem.md, seção Caranguejeira.

A nave pousa sobre seis patas, com a carga pendurada embaixo do corpo, e a desce até o chão com guinchos: um módulo inteiro da base, sem guindaste.
z = 0 é o chão, com as patas abertas. A frente é +X. As patas giram no quadril, no joelho e no tornozelo, sempre no plano que sai do eixo.

A viagem: a Sucuri põe na rota da Lua o estágio de frenagem, o berço e a nave, com a carga presa embaixo dela. O estágio a freia na chegada, para ficar
em órbita da Lua, e é descartado; a nave desce sozinha. O mesmo estágio serve ao Quero-quero Lunar, com menos propelente.
"""

import math

import sucuri_params as SU

ENVELOPE_R = SU.R - SU.FAIRING_WALL - 0.10      # o espaço livre na carenagem da Sucuri: 4,04 m de raio
SIDES = 12                                      # o corpo é um prisma de 12 faces; as quinas ficam nos múltiplos de 30°

# O corpo: (raio das quinas, altura), de baixo para cima
ZB = 5.60
BODY = ((2.40, ZB), (2.80, ZB + 0.35), (2.80, ZB + 0.95), (2.55, ZB + 1.30))
ZT = BODY[-1][1]                                # o convés de cima, onde ficam os tanques

# Os tanques de metano e oxigênio: (x, y, z do centro, raio)
LOX = (-1.20, 0.0, ZT + 0.30 + 1.585, 1.585)
CH4 = tuple((1.35, s * 1.25, ZT + 0.25 + 1.15, 1.15) for s in (1, -1))

# Os seis motores, nas quinas entre as patas, inclinados para fora para o jato não bater na carga
ENGINE, ENGINE_AT, ENGINE_TILT = (0.66, 0.95), (2.86, ZB + 0.22), 14.0         # saída e comprimento; raio e altura do gimbal; graus para fora
ENGINE_YAWS = tuple(60.0 * k for k in range(6))

# As patas: o quadril, o joelho e o tornozelo, no plano da pata (x para fora, z para cima), com as patas abertas
LEG_YAWS = tuple(30.0 + 60.0 * k for k in range(6))
HIP = (2.95, ZB + 0.65)
KNEE = (5.00, 7.90)
ANKLE = (6.90, 0.38)
PAD_R = 0.62
THIGH = (KNEE[0] - HIP[0], KNEE[1] - HIP[1])
SHIN = (ANKLE[0] - KNEE[0], ANKLE[1] - KNEE[1])
THIGH_LEN, SHIN_LEN = math.hypot(*THIGH), math.hypot(*SHIN)
FORK = 0.30                                     # meia largura da coxa: a canela dobra entre as duas longarinas

# Dobradas, as coxas sobem quase em pé, as canelas descem retas por fora do corpo, e os pés ficam de lado, colados nelas
FOLD_KNEE_R = 3.48                              # o raio do joelho, com a pata dobrada
_open_thigh = math.degrees(math.atan2(THIGH[1], THIGH[0]))
_fold_thigh = math.degrees(math.acos((FOLD_KNEE_R - HIP[0]) / THIGH_LEN))
_open_shin = math.degrees(math.atan2(SHIN[1], SHIN[0]))
# giros em torno do Y local, como a Unreal e o Blender: o ângulo positivo leva o +X para −Z
FOLD = {"Thigh": _open_thigh - _fold_thigh, "Shin": (_open_shin + 90.0) - (_open_thigh - _fold_thigh), "Foot": None}
FOLD["Foot"] = -90.0 - FOLD["Thigh"] - FOLD["Shin"]

# Os guinchos: seis polias embaixo do corpo, nas quinas dos motores, e os olhais no topo da carga
WINCH_R, WINCH_Z = 1.62, ZB - 0.14              # o ponto em que o cabo sai da polia
LATCH = 0.30                                    # presa, a carga fica com o topo a esta distância do fundo do corpo

# A carga de exemplo: um módulo de habitação da base
MODULE_R, MODULE_H, MODULE_FEET = 2.15, 3.60, 0.35      # o raio, a altura do casco e a dos pés
MODULE_TOP = MODULE_FEET + MODULE_H             # o topo do casco, a partir do fundo dos pés
EYE_H = 0.12                                    # quanto os olhais sobem acima do topo
MODULE_LOW = ZB - LATCH - MODULE_TOP            # o fundo dos pés da carga presa, com a nave pousada: 1,35 m

# O berço, que fica no estágio: do topo do estágio ao fundo do corpo, em volta da carga
CRADLE_BASE = MODULE_LOW - 0.30                 # o topo do estágio, no sistema da nave pousada
CRADLE_H = ZB - CRADLE_BASE
CRADLE_R = (2.50, 2.40)                         # o raio do anel de baixo e o dos pontos de apoio no corpo

RCS_YAWS, RCS_Z = (60.0, 180.0, 300.0), ZB + 0.80     # nas quinas dos motores, acima deles
VENT_YAWS, VENT_Z = (165.0, 195.0), ZB + 0.19       # na chanfradura de baixo, longe dos motores do quadril

MASS = {"dry": 9500, "propellant": 23500, "cargo": 20000}       # kg
ENGINE_ISP, ENGINE_KN, MIXTURE = 350, 30, 3.5   # metano e oxigênio, estrangulável
LOX_DENSITY, CH4_DENSITY, ULLAGE = 1141, 423, 1.03

# O estágio de frenagem: quatro tanques em cápsula, um motor no meio. z = 0 é o anel que apoia no topo da Sucuri
STAGE_R, STAGE_H = 2.45, 3.80
STAGE_RING = (1.96, 2.24)                       # o anel de baixo, que assenta no suporte da carga da Sucuri
STAGE_TANK = (0.85, 0.70, 1.40, 2.50)           # raio, trecho reto, distância do eixo e altura do centro
STAGE_ENGINE, STAGE_GIMBAL = (1.20, 1.65), 1.80
STAGE_MASS = {"dry": 2800, "cradle": 600, "propellant": 19000}  # kg; o berço fica no estágio e é descartado com ele
STAGE_ISP, STAGE_KN, STAGE_DENSITY = 325, 100, 1180             # hipergólico: aguenta a viagem sem ferver
STAGE_RCS_YAWS, STAGE_RCS_Z = (0.0, 90.0, 180.0, 270.0), 3.30

TLI_SUCURI = 80000              # kg que a Sucuri põe na rota da Lua, voado no simulador: 3.406 m/s de sobra a 200 km com 80 t, e a TLI pede 3.131
LOI, DESCENT = 900, 1950        # m/s: frear na chegada à Lua e descer da órbita baixa até o chão

PIECES = ("Body", "Engine", "Thigh", "Shin", "Foot", "Cable", "Module", "Cradle")
STAGE_PIECES = ("Stage", "Engine")


def asset(part):
    return f"SM_Caranguejeira_{part}"


def stage_asset(part):
    return f"SM_LunarBrake_{part}"


def turn(p, deg):
    """Gira o ponto (x, z) em torno do Y local, como a Unreal e o Blender: o ângulo positivo leva o +X para −Z."""
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return p[0] * c + p[1] * s, -p[0] * s + p[1] * c


def leg_angles(f):
    """Os giros do quadril, do joelho e do tornozelo, em graus em torno do Y local, com a pata `f` aberta (de 0, dobrada, a 1, aberta)."""
    return tuple(FOLD[k] * (1 - f) for k in ("Thigh", "Shin", "Foot"))


def engine_exit():
    """A saída do bocal no sistema do motor: inclinado para +X."""
    x, z = turn((0.0, -ENGINE[1]), -ENGINE_TILT)
    return x, z


def ring_sockets(name, yaws, r, z):
    return {f"{name}_{k + 1}": ((r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), z), a % 360.0) for k, a in enumerate(yaws)}


def sockets(part):
    """Nome -> (posição, yaw em graus)."""
    if part == "Body":
        engines = {f"Engine_{k:02d}": (p, a) for k, (p, a) in enumerate(ring_sockets("E", ENGINE_YAWS, *ENGINE_AT).values())}
        return {**engines, **ring_sockets("Leg", LEG_YAWS, *HIP), **ring_sockets("Winch", ENGINE_YAWS, WINCH_R, WINCH_Z),
                **ring_sockets("Rcs", RCS_YAWS, 2.95, RCS_Z), **ring_sockets("Vent", VENT_YAWS, 2.65, VENT_Z)}
    if part == "Module":
        return ring_sockets("Lift", ENGINE_YAWS, WINCH_R, MODULE_TOP + EYE_H)
    x, z = engine_exit()
    return {"Engine": {"Exhaust": ((x, 0.0, z), 0.0)}, "Thigh": {"Knee": ((THIGH[0], 0.0, THIGH[1]), 0.0)}, "Shin": {"Ankle": ((SHIN[0], 0.0, SHIN[1]), 0.0)},
            "Cradle": {"Ship": ((0.0, 0.0, CRADLE_H), 0.0)}}.get(part, {})


def stage_sockets(part):
    if part == "Stage":
        return {"Top": ((0.0, 0.0, STAGE_H), 0.0), "Engine_00": ((0.0, 0.0, STAGE_GIMBAL), 0.0), **ring_sockets("Rcs", STAGE_RCS_YAWS, STAGE_R + 0.02, STAGE_RCS_Z)}
    return {"Exhaust": ((0.0, 0.0, -STAGE_ENGINE[1]), 0.0)}


def sphere(r):
    return 4 / 3 * math.pi * r ** 3


def delta_v(cargo=None):
    m = MASS["dry"] + (MASS["cargo"] if cargo is None else cargo)
    return ENGINE_ISP * 9.80665 * math.log((m + MASS["propellant"]) / m)


def stage_delta_v(payload=None):
    """Quanto o estágio freia uma carga (por padrão, a Caranguejeira cheia, com a carga)."""
    m = (sum(MASS.values()) if payload is None else payload) + STAGE_MASS["dry"] + STAGE_MASS["cradle"]
    return STAGE_ISP * 9.80665 * math.log((m + STAGE_MASS["propellant"]) / m)


def stack_mass():
    return sum(MASS.values()) + sum(STAGE_MASS.values())


def check():
    e = []
    lox = MASS["propellant"] * MIXTURE / (1 + MIXTURE)
    if sphere(LOX[3]) < lox / LOX_DENSITY * ULLAGE or 2 * sphere(CH4[0][3]) < (MASS["propellant"] - lox) / CH4_DENSITY * ULLAGE:
        e.append("o propelente não cabe nos tanques")
    if math.dist(LOX[:2], CH4[0][:2]) < LOX[3] + CH4[0][3] + 0.08 or math.dist(CH4[0][:2], CH4[1][:2]) < 2 * CH4[0][3] + 0.08:
        e.append("os tanques se tocam")
    r, L, at, _ = STAGE_TANK
    if 4 * (sphere(r) + math.pi * r * r * L) < STAGE_MASS["propellant"] / STAGE_DENSITY * ULLAGE:
        e.append("o propelente não cabe nos tanques do estágio")
    if at + r > STAGE_R - 0.08 or at * math.sqrt(2) < 2 * r + 0.10:
        e.append("os tanques do estágio passam do casco ou se tocam")
    if STAGE_GIMBAL - STAGE_ENGINE[1] < 0.10:
        e.append("o bocal do estágio passa do anel de baixo")
    if delta_v() < DESCENT or stage_delta_v() < LOI:
        e.append(f"{delta_v():.0f} m/s para descer e {stage_delta_v():.0f} m/s para frear não bastam")
    if stack_mass() > TLI_SUCURI:
        e.append(f"{stack_mass() / 1000:.1f} t, mais do que a Sucuri leva à Lua")
    if 6 * ENGINE_KN * 1000 < 2.0 * 1.62 * sum(MASS.values()):
        e.append("os motores não dão o dobro do peso na Lua")
    if MODULE_LOW < 0.6:
        e.append("a carga presa fica perto demais do chão")
    if STAGE_H + CRADLE_H + LOX[2] + LOX[3] * 1.10 - ZB > SU.FAIRING_CYL:
        e.append("mais alto que o trecho reto da carenagem da Sucuri")
    if e:
        raise ValueError("caranguejeira_params: " + "; ".join(e))


check()
