"""Medidas do Albatroz, o foguete pesado de aço cujos dois estágios voltam e pousam nos braços da torre, e da plataforma de nível 3 adaptada
para ele, em metros.

Fonte única para o gerador (build_albatroz.py) e para a verificação na Unreal (import_to_unreal.py). Regras em
docs/Arte/ContratoDeModelagem.md, seção Albatroz.

Eixos: o lado −X é o da torre, de aço à vista, com os umbilicais. O lado +X é o da barriga: na volta, ele enfrenta o ar, e por isso leva as
telhas pretas do escudo térmico. As asas, as grades e os pinos de captura ficam em ±Y.

Uma versão só, de ponta (fábrica nível 3). Não há carenagem: a carga vai dentro da nave.
"""

import math

import launchpad_levels_params as LL

N3 = LL.N3
REST = N3.rest                  # 3,00 m: o casco apoia a esta altura do plano dos bocais
MAX_HEIGHT = 110.0
R = 3.50
PROTRUSION = 0.15               # conduíte e tubulações, no lado −X
PIN_REACH = 0.48                # os pinos de captura, em ±Y

# A pilha, de baixo para cima: o 1º estágio, o anel da separação a quente e a nave
PARTS = {"BoosterTail": 4.50, "BoosterLower": 22.00, "BoosterUpper": 24.50, "BoosterTop": 6.00, "HotRing": 2.00, "ShipTail": 5.00, "ShipTank": 17.00, "ShipBay": 10.00, "ShipNose": 13.00}
STACK = tuple(PARTS)
ENGINE = (0.95, 2.90)           # motor de nível do mar: diâmetro da saída e comprimento do gimbal à saída
ENGINE_VAC = (2.20, 3.40)
BOOSTER_GIMBAL = 0.40
BOOSTER_RINGS = ((1, 0.0), (6, 1.15), (12, 2.35))
SHIP_GIMBAL = 3.75
SHIP_SEA, SHIP_VAC = (3, 0.85), (3, 2.15)       # três de mar no meio e três de vácuo por fora, alternados
PIN_Z = {"BoosterTop": 1.50, "ShipBay": 8.00}   # altura dos pinos de captura em cada peça
FIN_Z = 3.40                    # as grades, no BoosterTop, acima dos pinos: os braços passam por baixo
GRID_FIN = (2.60, 2.60, 0.45)   # para fora, largura e espessura
AFT_FLAP = (4.20, 13.0, 1.00)   # para fora, altura e a que altura do ShipTail fica a dobradiça de baixo
FORE_FLAP = (2.50, 6.0, 0.30)
FORE_HINGE_Y = 3.20
FLAP_SWING = {"AftFlap": 75.0, "ForeFlap": 45.0}        # graus que cada asa dobra para o lado das costas (−X)

# Massas e motores propostos, voados no simulador do jogo
MASS = {"booster_dry": 130000, "booster_prop": 1650000, "booster_reserve": 115000, "ship_dry": 78000, "ship_prop": 560000, "ship_reserve": 24000}
SEA = (1900, 350, 327)          # kN no vácuo, Isp no vácuo, Isp no mar
VAC = (1750, 368)
PAYLOAD, PAYLOAD_EXPENDED = 38000, 88000        # kg a 200 km: voltando os dois estágios, ou sem voltar

# A plataforma
PAD, ARM, CREW, CARRIAGE = "SM_LaunchPad_Albatroz", "SM_LaunchPad_Albatroz_Arm", "SM_LaunchPad_Albatroz_CrewArm", "SM_LaunchPad_Albatroz_Carriage"
CATCH = {"A": "SM_LaunchPad_Albatroz_Catch_A", "B": "SM_LaunchPad_Albatroz_Catch_B"}
CLEAR = R + PROTRUSION
ARMS = {"Arm_S2": 70.0, "Arm_Fairing": 80.0}    # o propelente da nave e o porão de carga
CREW_Z = 89.0
ARM_LENGTH = -N3.hinge_x - CLEAR - 0.05
RAIL_Z = (34.0, 65.0)           # os trilhos do carro, na face da torre
RAIL_Y, RAIL_X = 6.0, -16.65
CATCH_X, CATCH_Y = -13.60, 5.00         # a dobradiça dos braços de captura, no carro
CATCH_LENGTH = 17.2
CATCH_GAP = 0.12                # do casco à face de dentro do braço, fechado
CATCH_OPEN = 35.0               # graus que cada braço abre
PIN_CLEAR = 0.15                # folga do pino ao trilho do braço, com o foguete na mesa


def stack_z():
    out, z = [], 0.0
    for p in STACK:
        out.append((p, z))
        z += PARTS[p]
    return out, z


def base(part):
    return dict(stack_z()[0])[part]


CATCH_TABLE_Z = REST + base("BoosterTop") + PIN_Z["BoosterTop"] - 0.16 - PIN_CLEAR      # o topo do trilho com o 1º estágio na mesa


def booster_spots():
    return [(r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n)) for n, r in BOOSTER_RINGS for k in range(n)]


def ship_spots():
    """(x, y, é de vácuo) dos seis motores da nave."""
    (n, r), (m, q) = SHIP_SEA, SHIP_VAC
    return [(r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n), False) for k in range(n)] + \
           [(q * math.cos(2 * math.pi * (k + 0.5) / m), q * math.sin(2 * math.pi * (k + 0.5) / m), True) for k in range(m)]


def sockets(part):
    """Nome -> (posição, yaw em graus)."""
    out = {} if part == "ShipNose" else {"Top": ((0.0, 0.0, PARTS[part]), 0.0)} if part in PARTS else {}
    if part == "BoosterTail":
        out.update({f"Engine_{k:02d}": ((x, y, BOOSTER_GIMBAL), 0.0) for k, (x, y) in enumerate(booster_spots())})
    if part == "ShipTail":
        sea = [(x, y) for x, y, v in ship_spots() if not v]
        vac = [(x, y) for x, y, v in ship_spots() if v]
        out.update({f"Engine_{k:02d}": ((x, y, SHIP_GIMBAL), 0.0) for k, (x, y) in enumerate(sea)})
        out.update({f"EngineVac_{k:02d}": ((x, y, SHIP_GIMBAL), 0.0) for k, (x, y) in enumerate(vac)})
        out.update({"AftFlap_A": ((0.0, R, AFT_FLAP[2]), 0.0), "AftFlap_B": ((0.0, -R, AFT_FLAP[2]), 0.0)})
    if part == "ShipNose":
        out.update({"ForeFlap_A": ((0.0, FORE_HINGE_Y, FORE_FLAP[2]), 0.0), "ForeFlap_B": ((0.0, -FORE_HINGE_Y, FORE_FLAP[2]), 0.0)})
    if part == "BoosterTop":
        out.update({f"GridFin_{k + 1}": ((R * math.cos(math.radians(a)), R * math.sin(math.radians(a)), FIN_Z), float(a)) for k, a in enumerate((45, 135, 225, 315))})
    if part in PIN_Z:
        out.update({"Pin_A": ((0.0, R, PIN_Z[part]), 0.0), "Pin_B": ((0.0, -R, PIN_Z[part]), 0.0)})
    if part == "Engine":
        out["Exhaust"] = ((0.0, 0.0, -ENGINE[1]), 0.0)
    if part == "EngineVac":
        out["Exhaust"] = ((0.0, 0.0, -ENGINE_VAC[1]), 0.0)
    return out


PIECES = (*STACK, "Engine", "EngineVac", "GridFin", "AftFlap_A", "AftFlap_B", "ForeFlap_A", "ForeFlap_B")


def asset(part):
    return f"SM_Albatroz_{part}"


def pad_sockets():
    keep = {k: v for k, v in N3.sockets.items() if not k.startswith("Arm_")}
    return {**keep, **{k: (N3.hinge_x, 0.0, z) for k, z in ARMS.items()}, "Arm_Crew": (N3.hinge_x, 0.0, CREW_Z), "Carriage": (RAIL_X, 0.0, CATCH_TABLE_Z)}


def carriage_sockets():
    return {"Catch_A": (CATCH_X - RAIL_X, CATCH_Y, 0.0), "Catch_B": (CATCH_X - RAIL_X, -CATCH_Y, 0.0)}


def check():
    e = []
    if REST + stack_z()[1] > MAX_HEIGHT:
        e.append("mais alto que o limite do galpão pesado")
    d = [(a, b, ENGINE[0]) for a, b in booster_spots()]
    s = [(a, b, ENGINE_VAC[0] if v else ENGINE[0]) for a, b, v in ship_spots()]
    for who, spots in (("1º estágio", d), ("nave", s)):
        if max(math.hypot(x, y) + q / 2 for x, y, q in spots) > R - 0.10:
            e.append(f"os motores do {who} passam do casco")
        if min(math.dist(a[:2], b[:2]) - (a[2] + b[2]) / 2 for i, a in enumerate(spots) for b in spots[:i]) < 0.03:
            e.append(f"os bocais do {who} se tocam")
    if SHIP_GIMBAL - ENGINE_VAC[1] < 0.2 or BOOSTER_GIMBAL - ENGINE[1] < -REST:
        e.append("um bocal passa do limite de baixo")
    if not RAIL_Z[0] + 3 < CATCH_TABLE_Z < RAIL_Z[1] - 6 or RAIL_Z[1] > ARMS["Arm_S2"] - 2.5:
        e.append("o carro não tem curso para descer o foguete, ou bate no braço de cima")
    if FIN_Z - GRID_FIN[2] < PIN_Z["BoosterTop"] + 1.0:
        e.append("as grades ficam no caminho dos braços")
    if e:
        raise ValueError("albatroz_params: " + "; ".join(e))


check()
