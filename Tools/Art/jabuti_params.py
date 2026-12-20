"""Medidas do Jabuti, a cápsula da Lua, em metros.

Fonte única para o gerador (build_jabuti.py) e para a verificação na Unreal (import_to_unreal.py). Regras em
docs/Arte/ContratoDeModelagem.md, seção Jabuti.

Duas partes: a cápsula, que volta com os quatro astronautas, e o módulo de serviço, com o motor, os tanques e os dois painéis em leque, que fica para
trás. A frente, com as janelas, é +X; a escotilha fica em −X, de frente para a passarela da torre; os painéis saem em ±Y.
"""

import math

import guara_params as GU

SERVICE_H, R = 2.75, 2.02       # o módulo de serviço: altura e raio
CAPSULE_H = 2.96                # da base da cápsula ao plano do encaixe de acoplamento
SHIELD, SHIELD_TILE = 0.30, 0.012               # quanto o escudo térmico desce abaixo da base da cápsula, para dentro do serviço, e a espessura dos blocos
PROFILE = [(0.0, 2.03), (0.30, 2.08), (0.9, 1.85), (1.7, 1.46), (2.5, 1.02), (2.95, 0.63)]       # (altura, raio) do casco
DOCK_R, DOCK_TOP = 0.62, 0.44
ENGINE, GIMBAL = (1.25, 1.75), 0.40             # diâmetro da saída e comprimento; altura do gimbal

# O painel em leque: o braço, que gira e dobra, e doze gomos iguais, que se abrem em volta do tambor
WING_AT = (2.20, 1.65)          # raio e altura do pivô do braço, no serviço
ARM, FAN_R, GORES = 2.80, 2.15, 12              # do pivô ao centro do leque, o raio do leque e quantos gomos
GORE_STEP = 0.004               # cada gomo fica um pouco acima do anterior, para não brigarem na tela
WING_YAWS = (90.0, 270.0)

RCS_YAWS = (45.0, 135.0, 225.0, 315.0)
RCS_Z, RCS_CAPSULE_Z, VENT_Z, VENT_TURN = 2.10, 0.16, 2.02, 5.7          # altura dos jatos e dos respiros; graus de cada respiro até o eixo X

MASS = {"capsule": 9000, "service_dry": 6000, "propellant": 12200}      # kg
ENGINE_ISP, ENGINE_KN = 325, 90
CREW = 4

PIECES = ("Capsule", "Service", "WingArm", "WingGore", "Engine")
CLEAR = 0.05                    # folga mínima até o adaptador e a capa do Guará


def asset(part):
    return f"SM_Jabuti_{part}"


def ring_sockets(name, yaws, r, z):
    return {f"{name}_{k + 1}": ((r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), z), a % 360.0) for k, a in enumerate(yaws)}


def sockets(part):
    """Nome -> (posição, yaw em graus)."""
    if part == "Capsule":
        return {"Dock": ((0.0, 0.0, CAPSULE_H), 0.0), **ring_sockets("Rcs", RCS_YAWS, 2.15, RCS_CAPSULE_Z)}
    if part == "Service":
        r, z = WING_AT
        return {"Top": ((0.0, 0.0, SERVICE_H), 0.0), "Engine_00": ((0.0, 0.0, GIMBAL), 0.0),
                **{f"Wing_{k}": ((r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), z), a) for k, a in zip("AB", WING_YAWS)},
                **ring_sockets("Rcs", RCS_YAWS, R + 0.10, RCS_Z), **ring_sockets("Vent", (-VENT_TURN, VENT_TURN, 180.0 - VENT_TURN, 180.0 + VENT_TURN), R + 0.11, VENT_Z - 0.06)}
    if part == "WingArm":
        return {f"Gore_{k:02d}": ((ARM, 0.0, GORE_STEP * k), (180.0 + 360.0 / GORES * k) % 360.0) for k in range(GORES)}
    if part == "Engine":
        return {"Exhaust": ((0.0, 0.0, -ENGINE[1]), 0.0)}
    return {}


def delta_v():
    """O que o módulo de serviço consegue mudar na velocidade da nave, em m/s."""
    dry = MASS["capsule"] + MASS["service_dry"]
    return ENGINE_ISP * 9.80665 * math.log((dry + MASS["propellant"]) / dry)


def check():
    e = []
    if abs(GU.SHIP_Z + SERVICE_H - GU.PARTS["ShipAdapter"][0] - 0.10) > 1e-6:
        e.append("a base da cápsula não fica 10 cm acima do adaptador do Guará")
    if GU.SHIP_Z + GIMBAL - ENGINE[1] < 0.35:
        e.append("o motor encosta no fundo do adaptador")
    if GU.SHIP_Z + WING_AT[1] - ARM - 0.35 < 0.15:
        e.append("o leque dobrado encosta no fundo do adaptador")
    if sum(MASS.values()) > GU.PAYLOAD_MOON:
        e.append("pesado demais para o Guará")
    if e:
        raise ValueError("jabuti_params: " + "; ".join(e))


check()
