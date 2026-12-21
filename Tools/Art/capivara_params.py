"""Medidas da Capivara, o rebocador reutilizável entre a Terra e a Lua, em metros.

Fonte única para o gerador (build_capivara.py) e para a verificação na Unreal (import_to_unreal.py). Regras em docs/Arte/ContratoDeModelagem.md,
seção Capivara.

Um barril de tanques de metano e oxigênio que mora no espaço: sobe uma vez, inteira, na carenagem da Sucuri, e depois é reabastecida em órbita. No
dorso (+X), três berços com o encaixe de acoplamento, onde as outras naves se prendem para a viagem; no focinho (+Z), o encaixe principal, os olhos
(as câmeras) e as orelhas (as antenas); dos lados (±Y), os radiadores em sanfona; atrás, os quatro motores e os dois painéis em leque.
z = 0 é o plano da traseira, que assenta no adaptador; o adaptador fica no foguete.
"""

import math

import sucuri_params as S

# O casco: (altura, raio). Reto de 1,5 a 12,6 m (os pontos a 2,0 e 12,1 m seguram a curva suave, que senão estufava 5 cm no meio); o focinho fecha
# no encaixe
R = 3.00
STRAIGHT = (1.5, 12.6)
PROFILE = [(0.0, 2.30), (0.6, 2.80), (STRAIGHT[0], R), (2.0, R), (12.1, R), (STRAIGHT[1], R), (14.0, 2.72), (15.3, 1.95), (16.0, 1.00)]
NOSE_Z = PROFILE[-1][0]
DOCK_R, DOCK_TOP = 0.62, 0.44
DOCK_GAP = 0.43                 # entre as bases de dois encaixes acoplados: os anéis macios se tocam, as pétalas se cruzam

# A traseira e os motores
PLATE = (1.90, 0.38)            # o raio da placa funda dos motores e a altura dela no meio
ENGINE = (1.25, 1.90)           # diâmetro da saída e comprimento pedido ao gerador de motores
ENGINE_AT, GIMBAL_Z = 1.15, 0.38
ENGINE_YAWS = (45.0, 135.0, 225.0, 315.0)
ENGINE_DROP = 1.90              # do gimbal à saída do bocal, medido na malha (o gerador confere)

# O adaptador, que fica no foguete: do suporte da Sucuri (o anel de 1,96 a 2,24 m no topo do anel dos computadores) até a traseira da nave
ADAPTER_H = 2.30
ADAPTER_R = (2.10, 2.30)        # o raio de fora embaixo e em cima

# Os berços do dorso: o centro de cada um, a placa e o encaixe em cima dela
CRADLE_Z = (3.00, 7.20, 11.40)
CRADLE = (2.60, 3.40, 0.20)     # em volta (Y), ao longo (Z) e a espessura da placa
CRADLE_TOP = R + 0.48           # a face de cima da placa, onde o encaixe assenta

# Os radiadores: quatro de cada lado, cada um com duas folhas em sanfona. A de dentro gira na dobradiça do casco; a de fora, na ponta da de dentro
RADIATOR_Z = (3.85, 6.35, 8.85, 11.35)
RADIATOR_H = 2.40               # a altura de cada folha (ao longo da nave)
RADIATOR_W = 2.00               # da dobradiça à ponta de cada folha
HINGE_R = R + 0.10              # o raio das dobradiças do casco: a folha dobrada passa por cima da chapa e da linha do líquido
LEAF_OFF = 0.13                 # a dobradiça da folha de fora fica para fora do plano da de dentro, para as duas dobrarem uma sobre a outra
RADIATOR_SIDES = (("A", 90.0), ("B", 270.0))

# As orelhas: o mastro sai do casco perto do focinho, e a antena gira em volta dele (eixo Z local)
EAR_Z, EAR_YAWS, EAR_MAST = 14.00, (-52.0, 52.0), 0.50
EAR_DISH = 0.42

# Os painéis em leque, atrás: o braço gira no garfo, e doze gomos se abrem em volta do tambor
WING_Z, WING_R, WING_YAWS = 2.00, R + 0.30, (60.0, 300.0)
ARM, FAN_R, GORES = 3.20, 2.60, 12
GORE_STEP = 0.004

# Os olhos, as narinas e os jatos de trás
EYE_Z, EYE_YAWS = 14.80, (-30.0, 30.0)
NOSE_RCS_Z, NOSE_RCS_YAWS = 15.00, (70.0, 290.0, 150.0, 210.0)
AFT_RCS_Z, AFT_RCS_YAWS = 2.40, (32.0, 328.0, 125.0, 235.0)
FILL_Z = 1.90                   # o engate de abastecimento, na barriga, por onde ela recebe propelente em órbita

# Massa, em kg, e o motor
MASS = {"dry": 22000, "propellant": 120000}
ENGINE_ISP = 370
MIX = 3.6                       # oxigênio por metano, em massa
DENSITY = {"lox": 1140.0, "ch4": 422.0}
ROCKET_PAYLOAD = S.PAYLOAD

# As naves que se prendem no dorso, conferidas pelo gerador: o Jabuti e o Quero-quero Lunar cabem em qualquer berço, e dois Quero-quero Lunar em
# quaisquer dois; dois Jabutis, só nos berços 1 e 3 (vizinhos, eles se tocam). A Saúva não se prende: as antenas dela passam do encaixe e batem no berço
CRADLE_GUESTS = {"Jabuti": (1, 2, 3), "QueroLunar": (1, 2, 3)}
CRADLE_PAIRS = {("Jabuti", "Jabuti"): ((1, 3),)}

PIECES = ("Body", "Engine", "Adapter", "RadiatorInner", "RadiatorOuter", "Ear", "WingArm", "WingGore")


def asset(part):
    return f"SM_Capivara_{part}"


def hull_r(z, profile=PROFILE):
    """O raio do casco: a mesma curva suave do gerador (build_ship_concepts.shape)."""
    for k, ((z0, r0), (z1, r1)) in enumerate(zip(profile, profile[1:])):
        if z <= z1:
            m0 = (profile[k + 1][1] - profile[k - 1][1]) / (profile[k + 1][0] - profile[k - 1][0]) if k else (r1 - r0) / (z1 - z0)
            m1 = (profile[k + 2][1] - r0) / (profile[k + 2][0] - z0) if k + 2 < len(profile) else (r1 - r0) / (z1 - z0)
            h, t = z1 - z0, (z - z0) / (z1 - z0)
            return (2 * t ** 3 - 3 * t * t + 1) * r0 + (t ** 3 - 2 * t * t + t) * h * m0 + (3 * t * t - 2 * t ** 3) * r1 + (t ** 3 - t * t) * h * m1
    return profile[-1][1]


def polar(r, a, z):
    t = math.radians(a)
    return (r * math.cos(t), r * math.sin(t), z)


def sockets(part):
    """Nome -> (posição, yaw em graus)."""
    if part == "Body":
        out = {"Dock": ((0.0, 0.0, NOSE_Z), 0.0)}
        out.update({f"Engine_{k + 1}": (polar(ENGINE_AT, a, GIMBAL_Z), a) for k, a in enumerate(ENGINE_YAWS)})
        out.update({f"Cradle_{k + 1}": ((CRADLE_TOP, 0.0, z), 0.0) for k, z in enumerate(CRADLE_Z)})
        for s, a in RADIATOR_SIDES:
            out.update({f"Radiator_{s}{k + 1}": (polar(HINGE_R, a, z), a) for k, z in enumerate(RADIATOR_Z)})
        out.update({f"Ear_{k + 1}": (polar(hull_r(EAR_Z) + EAR_MAST, a, EAR_Z), a % 360.0) for k, a in enumerate(EAR_YAWS)})
        out.update({f"Wing_{s}": (polar(WING_R, a, WING_Z), a) for s, a in zip("AB", WING_YAWS)})
        return out
    if part == "Engine":
        return {"Exhaust": ((0.0, 0.0, -ENGINE_DROP), 0.0)}
    if part == "RadiatorInner":
        return {"Leaf": ((RADIATOR_W + 0.06, LEAF_OFF, 0.0), 0.0)}
    if part == "WingArm":
        return {f"Gore_{k:02d}": ((ARM, 0.0, GORE_STEP * k), (180.0 + 360.0 / GORES * k) % 360.0) for k in range(GORES)}
    if part == "Adapter":
        return {"Ship": ((0.0, 0.0, 0.0), 0.0)}
    return {}


def delta_v(cargo=0.0, propellant=None):
    """O que ela muda na velocidade, em m/s, com `cargo` kg presos no dorso."""
    dry = MASS["dry"] + cargo
    fuel = MASS["propellant"] if propellant is None else propellant
    return ENGINE_ISP * 9.80665 * math.log((dry + fuel) / dry)


def tank_volume():
    """O volume que o propelente pede, em m³, e o do trecho reto do casco."""
    m = MASS["propellant"]
    lox, ch4 = m * MIX / (1 + MIX), m / (1 + MIX)
    need = lox / DENSITY["lox"] + ch4 / DENSITY["ch4"]
    have = math.pi * (R - 0.15) ** 2 * (STRAIGHT[1] - STRAIGHT[0])
    return need, have


def check():
    e = []
    need, have = tank_volume()
    if need > have * 0.8:
        e.append("o propelente não cabe nos tanques")
    if sum(MASS.values()) > ROCKET_PAYLOAD:
        e.append("pesada demais para a Sucuri")
    if ENGINE_AT + ENGINE[0] / 2 > ADAPTER_R[0] - 0.20:
        e.append("os bocais encostam no adaptador")
    if GIMBAL_Z - ENGINE_DROP < -ADAPTER_H + 0.30:
        e.append("os bocais descem até o fundo do adaptador")
    folded = math.hypot(RADIATOR_W + 0.10, HINGE_R + LEAF_OFF + 0.05)
    if folded > S.R - S.FAIRING_WALL - 0.15:
        e.append("os radiadores dobrados não cabem na carenagem")
    for z0, z1 in zip(RADIATOR_Z, RADIATOR_Z[1:]):
        if z1 - z0 < RADIATOR_H + 0.05:
            e.append("dois radiadores se tocam")
    if RADIATOR_Z[0] - RADIATOR_H / 2 < STRAIGHT[0] or RADIATOR_Z[-1] + RADIATOR_H / 2 > STRAIGHT[1]:
        e.append("um radiador sai do trecho reto do casco")
    for z0, z1 in zip(CRADLE_Z, CRADLE_Z[1:]):
        if z1 - z0 < CRADLE[1] + 0.20:
            e.append("dois berços se tocam")
    if e:
        raise ValueError("capivara_params: " + "; ".join(e))


check()
