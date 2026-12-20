"""Medidas do Tatu, a cápsula pequena, em metros.

Fonte única para o gerador (build_tatu.py) e para a verificação na Unreal (import_to_unreal.py). Regras em
docs/Arte/ContratoDeModelagem.md, seção Tatu.

Duas partes: a cápsula, que volta com os dois astronautas, e o módulo de serviço. Vai dentro da carenagem do Kestrel 9, no mesmo flange do Mirante-1.
A frente, com as janelas, é +X; a escotilha fica em −X, do lado da torre; os painéis saem em ±Y.
"""

import math

import kestrel9_params as K
import mirante1_params as M

ENVELOPE_R, ENVELOPE_H = M.ENVELOPE_RADIUS, K.FAIRING_CYL_HEIGHT        # o espaço livre na carenagem: 1,68 m de raio e 6,2 m de altura
SERVICE_H, R = 2.35, 1.28       # o módulo de serviço, da interface com o foguete à base da cápsula, e o raio
BASE_Z = 0.56                   # o fundo do casco: abaixo dele, só o anel que prende no flange e os motores
CAPSULE_H = 2.45                # da base da cápsula ao plano do encaixe de acoplamento
SHIELD, SHIELD_TILE = 0.22, 0.012               # quanto o escudo desce abaixo da base, e a espessura dos blocos
PROFILE = [(0.0, 1.36), (0.35, 1.50), (0.9, 1.50), (1.5, 1.28), (2.1, 0.86), (2.45, 0.66)]       # (altura, raio) do casco
DOCK_R, DOCK_TOP = 0.62, 0.44
ENGINES, ENGINE, GIMBAL_Z = (4, 0.98), (0.36, 0.50), 0.62          # quantos e o raio do círculo; diâmetro da saída e comprimento; altura do gimbal

# Os painéis: três folhas por lado, que dobram em sanfona. As dobradiças ficam ora na frente, ora nas costas, para as folhas se empilharem
WING_AT = (1.37, 1.75)          # raio e altura da primeira dobradiça
PANEL_W, PANEL_L, PANEL_GAP = 0.96, 0.98, 0.045
HINGE_FRONT, HINGE_BACK = 0.032, 0.052          # do meio da folha ao pino da dobradiça
WING_YAWS = (90.0, 270.0)
STEP = PANEL_L + PANEL_GAP

RCS_YAWS = (45.0, 135.0, 225.0, 315.0)
RCS_Z, RCS_CAPSULE_Z, VENT_Z = 1.78, 0.14, 1.80
VENTS = (-9.0, 9.0)             # graus em volta da frente: um respiro para cada propelente

MASS = {"capsule": 3000, "service_dry": 800, "propellant": 500}         # kg
ENGINE_ISP, CREW = 310, 2
ROCKET_PAYLOAD = 10000          # kg: o Kestrel 9 padrão a 200 km

PIECES = ("Capsule", "Service", "WingArm", "WingPanel_1", "WingPanel_2", "WingPanel_3")


def asset(part):
    return f"SM_Tatu_{part}"


def ring_sockets(name, yaws, r, z):
    return {f"{name}_{k + 1}": ((r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), z), a % 360.0) for k, a in enumerate(yaws)}


def sockets(part):
    """Nome -> (posição, yaw em graus)."""
    if part == "Capsule":
        return {"Dock": ((0.0, 0.0, CAPSULE_H), 0.0), **ring_sockets("Rcs", RCS_YAWS, 1.50, RCS_CAPSULE_Z)}
    if part == "Service":
        r, z = WING_AT
        n, q = ENGINES
        return {"Top": ((0.0, 0.0, SERVICE_H), 0.0), **{f"Exhaust_{k:02d}": ((q * math.cos(2 * math.pi * k / n), q * math.sin(2 * math.pi * k / n), GIMBAL_Z - ENGINE[1]), 0.0) for k in range(n)},
                **{f"Wing_{k}": ((r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), z), a) for k, a in zip("AB", WING_YAWS)},
                **ring_sockets("Rcs", RCS_YAWS, R + 0.06, RCS_Z), **ring_sockets("Vent", VENTS, R + 0.11, VENT_Z - 0.06)}
    return {"WingArm": {"Panel_1": ((0.0, 0.0, 0.0), 0.0)}, "WingPanel_1": {"Panel_2": ((STEP, 0.0, HINGE_FRONT), 0.0)},
            "WingPanel_2": {"Panel_3": ((STEP, 0.0, -HINGE_FRONT - HINGE_BACK), 0.0)}}.get(part, {})


PANEL_MID = {1: 0.0, 2: -HINGE_FRONT, 3: HINGE_BACK}    # a altura do meio de cada folha em relação à dobradiça dela
PANEL_FOLD = {1: 90.0, 2: -180.0, 3: 180.0}             # graus em torno do Y local com a asa dobrada; aberta, zero


def delta_v():
    dry = MASS["capsule"] + MASS["service_dry"]
    return ENGINE_ISP * 9.80665 * math.log((dry + MASS["propellant"]) / dry)


def check():
    e = []
    if SERVICE_H + CAPSULE_H + DOCK_TOP > ENVELOPE_H - 0.10:
        e.append("mais alto que o trecho reto da carenagem do Kestrel 9")
    if GIMBAL_Z - ENGINE[1] < 0.05 or ENGINES[1] + ENGINE[0] / 2 > R - 0.05 or ENGINES[1] - ENGINE[0] / 2 < M.CLAMP_OUTER + 0.05:
        e.append("os motores batem no flange do foguete, no anel ou saem do casco")
    if WING_AT[1] - STEP < BASE_Z:
        e.append("os painéis dobrados passam do fundo do serviço")
    if sum(MASS.values()) > ROCKET_PAYLOAD:
        e.append("pesado demais para o Kestrel 9")
    if e:
        raise ValueError("tatu_params: " + "; ".join(e))


check()
