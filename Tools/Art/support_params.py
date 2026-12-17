"""Medidas das construções de apoio, de nível único, em metros: a portaria, a subestação elétrica e os bombeiros.

Fonte única para o gerador (build_support.py) e para a verificação na Unreal (import_to_unreal.py).
Regras em docs/Arte/ContratoDeModelagem.md, seção Construções de apoio.

As três seguem a mesma interface das construções com níveis (LEVELS, asset, footprint, bays, logo_sockets, top_z); aqui, o "nível" é
só o número da construção.

As cancelas e os caminhões são peças separadas, postas nos sockets Barrier_* e Truck_*.

Eixos de cada uma: +X é a frente (na portaria, o lado de fora da base), e o pivô (0, 0, 0) fica no chão do sítio.
"""

import layout
from hangar_params import DECK_Z, SKIRT_DEPTH, Bay, Rocket  # noqa: F401

D = DECK_Z
GATE, SUBSTATION, FIRE = LEVELS = (1, 2, 3)
NAMES = {GATE: "Gatehouse", SUBSTATION: "Substation", FIRE: "FireStation"}
SOCKET_PREFIX = "View_"

FOOTPRINTS = {GATE: (-32.0, 36.0, -59.0, 40.0), SUBSTATION: (-46.0, 38.0, -30.0, 30.0), FIRE: (-44.0, 34.0, -38.0, 38.0)}

# O que ocupa o chão: nome -> (construção, construção, x0, x1, y0, y1)
SOLIDS = {
    "Pista": (1, 1, -32.0, 36.0, -14.0, 14.0),
    "Identificacao": (1, 1, -16.0, 1.0, 18.0, 36.0),
    "Vagas": (1, 1, -30.0, -8.0, -38.0, -18.0),
    "Cargas": (1, 1, -32.0, 36.0, -57.5, -42.5),     # a via das cargas grandes, de ponta a ponta
    "Arco": (1, 1, -2.8, 0.8, -24.8, -21.2),
    "JardimNorte": (1, 1, 8.0, 33.0, 17.0, 37.0),
    "JardimSul": (1, 1, 8.0, 33.0, -37.0, -17.0),
    "Torre": (2, 2, -44.0, -34.0, -6.0, 6.0),
    "Patio": (2, 2, -31.0, 2.0, -22.0, 22.0),
    "Transformadores": (2, 2, 4.0, 15.0, -22.0, 22.0),
    "Controle": (2, 2, 20.0, 31.0, -11.0, 11.0),
    "Baterias": (2, 2, 18.0, 34.0, 14.0, 26.0),
    "Gerador": (2, 2, 20.0, 32.0, -25.0, -15.0),
    "Quartel": (3, 3, -22.0, 1.0, -16.0, 16.0),
    "Ala": (3, 3, -20.0, 1.5, 16.0, 32.0),
    "TorreTreino": (3, 3, -18.0, -6.0, -35.0, -20.0),
    "Treino": (3, 3, -42.0, -25.0, -20.0, 6.0),
    "CaixaDagua": (3, 3, -41.0, -29.0, 16.0, 28.0),
    "Jardim": (3, 3, 12.0, 30.0, 20.0, 36.0),
}

LANES = ((-12.2, -8.0), (-6.0, -1.8), (1.8, 6.0), (8.0, 12.2))      # faixas da portaria, em y: duas de entrada e duas de saída
ISLANDS = ((-14.0, -12.2), (-8.0, -6.0), (-1.8, 1.8), (6.0, 8.0), (12.2, 14.0))
BARRIER_X = 3.4
BARRIER_Z = 1.05                        # altura do eixo da cancela sobre a ilha (que fica 0,18 m acima do piso)
BARRIER_LENGTH = 4.55
BARRIER_ASSET = "SM_Support_Barrier_Arm"
ISLAND_H = 0.18
ARCH_H = 19.0

HALL = dict(x0=-20.0, x1=0.0, y0=-16.0, y1=16.0, h=7.4)
BAYS_Y = (-12.0, -4.0, 4.0, 12.0)       # eixos das baias dos caminhões
DOOR = (6.0, 5.2)                       # vão de cada porta: largura e altura

# Veículos: nome -> (comprimento, largura, altura máximos). O pivô é o chão, no meio do veículo, com a frente em +X.
VEHICLES = {"SM_Support_FireEngine": (12.6, 3.3, 4.3), "SM_Support_CrashTender": (13.0, 3.95, 4.3), "SM_Support_Ambulance": (5.8, 2.5, 2.75)}
TRUCKS = {"Truck_1": "SM_Support_FireEngine", "Truck_2": "SM_Support_CrashTender", "Truck_3": "SM_Support_CrashTender", "Truck_4": "SM_Support_Ambulance"}


def solid(name):
    return SOLIDS[name][2:]


def masts(level):
    return [(-26.0, -26.0, 24.0), (-26.0, 26.0, 24.0)] if level == SUBSTATION else []


def top_z(level):
    """O arco da portaria, a torre da linha e a antena dos bombeiros."""
    return {GATE: 22.5, SUBSTATION: 34.0, FIRE: 25.0}[level]


VIEWS = {GATE: (("Gate", 4.6, 0.0, D + 2.0), ("Reception", 3.0, 27.0, D + 2.0)),
         SUBSTATION: (("Control", 33.0, 0.0, D + 2.0),),
         FIRE: (("Hall", 4.0, -8.0, D + 2.4), ("Watch", 3.6, 24.0, D + 2.2))}


def bays(level):
    return [Bay(n, y, x, Rocket(n, 0.0, 0.0, z), 0.0) for n, x, y, z in VIEWS[level]]


def footprint(level):
    return FOOTPRINTS[level]


def asset(level):
    return f"SM_Support_{NAMES[level]}"


def logo_sockets(level):
    """Logotipos e os sockets das peças que se mexem."""
    if level == GATE:
        out = {f"Barrier_{k + 1}": ((BARRIER_X, lane[0] - 0.30, D + ISLAND_H + BARRIER_Z), "+X") for k, lane in enumerate(LANES)}
        out["Logo_Portico"] = ((8.4, 0.0, D + 7.4), "+X")
        return out
    if level == SUBSTATION:
        return {"Logo_Controle": ((31.2, 0.0, D + 4.6), "+X")}
    out = {k: ((-9.0, y, D + 0.15), "+X") for k, y in zip(TRUCKS, BAYS_Y)}
    out["Logo_Quartel"] = ((0.8, 0.0, D + 6.9), "+X")
    return out


def check():
    layout.check("support_params", SOLIDS, FOOTPRINTS, masts)
    if solid("Cargas")[3] - solid("Cargas")[2] < 12.0:
        raise ValueError("support_params: a via das cargas é estreita para o transportador de um estágio")
    for (a, b), (c, d) in zip(LANES, LANES[1:]):
        if c - b < 1.2:
            raise ValueError("support_params: ilha estreita demais entre as faixas")
    for length, width, height in VEHICLES.values():
        if width + 0.8 > DOOR[0] or height + 0.4 > DOOR[1] or length > HALL["x1"] - HALL["x0"] - 3.0:
            raise ValueError("support_params: um veículo não cabe na baia")


check()
