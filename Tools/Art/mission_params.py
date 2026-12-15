"""Medidas do controle de missão, nos três níveis, em metros.

Fonte única para o gerador (build_mission.py) e para a verificação na Unreal (import_to_unreal.py).
Regras em docs/Arte/ContratoDeModelagem.md, seção Controle de missão.

Cada nível é outra geração; o que já existe é reformado ou sai:
  - Nível 1, improviso: um contêiner com a lateral aberta, quatro postos em mesas dobráveis, a van de
    telemetria, antenas em tripés e um toldo com café.
  - Nível 2, industrial: um prédio de concreto com brises, dos anos da corrida espacial, e a sala de controle
    atrás de uma janela de dois andares. A van vai para o estacionamento.
  - Nível 3, ponta: duas salas redondas de vidro, com telões curvos, um edifício em arco que as une por trás, a
    torre de observação, o espelho d'água e o campo de antenas. O prédio do nível 2 fica no centro, reformado.

Eixos: +X é a frente, para onde dão as janelas das salas; os operadores olham para −X, para os telões. O pivô
(0, 0, 0) fica no chão do sítio, no meio da fachada da sala do nível 2.
"""

import math

import layout
from hangar_params import DECK_Z, SKIRT_DEPTH, Bay, Rocket  # noqa: F401

D = DECK_Z
LEVELS = (1, 2, 3)
SOCKET_PREFIX = "Room_"

FOOTPRINTS = {1: (-14.0, 18.0, -15.0, 15.0), 2: (-36.0, 46.0, -38.0, 38.0), 3: (-84.0, 66.0, -96.0, 96.0)}

# O que ocupa o chão: nome -> (primeiro nível, último nível, x0, x1, y0, y1)
SOLIDS = {
    "Conteiner": (1, 1, -8.6, -5.0, -6.2, 6.2),
    "Toldo": (1, 1, -1.5, 5.0, -3.5, 3.5),
    "Van": (1, 1, -2.0, 4.5, 8.5, 11.5),
    "Gerador": (1, 1, -9.0, -5.5, -12.5, -9.5),
    "Antenas": (1, 1, 7.0, 13.0, -12.0, -4.0),
    "Sala": (2, 3, -20.0, 0.0, -14.0, 14.0),
    "AlaNorte": (2, 3, -20.0, -4.0, 14.0, 30.0),
    "AlaSul": (2, 3, -20.0, -4.0, -30.0, -14.0),
    "Estacionamento": (2, 2, 14.0, 42.0, -34.0, -10.0),
    "Jardim": (2, 2, 14.0, 42.0, 8.0, 34.0),
    "SalaNorte": (3, 3, -20.0, 14.0, 46.0, 80.0),
    "SalaSul": (3, 3, -20.0, 14.0, -80.0, -46.0),
    "Espelho": (3, 3, 12.0, 44.0, -13.0, 13.0),
    "JardimNorte": (3, 3, 18.0, 58.0, 20.0, 60.0),
    "JardimSul": (3, 3, 18.0, 58.0, -60.0, -20.0),
    "Vagas": (3, 3, 22.0, 62.0, -92.0, -66.0),
    "CampoAntenas": (3, 3, 22.0, 62.0, 66.0, 92.0),
    "Torre": (3, 3, -74.0, -62.0, -6.0, 6.0),
    "BosqueNorte": (3, 3, -81.0, -58.0, 16.0, 54.0),
    "BosqueSul": (3, 3, -81.0, -58.0, -54.0, -16.0),
    "ParabolicaN": (3, 3, -80.0, -62.0, 60.0, 78.0),
    "ParabolicaS": (3, 3, -80.0, -62.0, -78.0, -60.0),
}

ROOM_H = 10.5                       # altura da sala do nível 2, do piso ao teto
DRUMS = ((-3.0, 63.0), (-3.0, -63.0))   # centros das salas redondas
DRUM_R, DRUM_H = 15.0, 11.5
ARC = (40.0, 79.0, 94.0, 43.0, 16.5)    # edifício em arco: x do centro (y = 0), raios de dentro e de fora, meio ângulo, altura
DECK_TOWER = (-68.0, 0.0, 58.0)         # torre de observação: x, y, altura total com a antena

MASTS = {                           # mastros: (x, y, altura)
    1: ((-11.0, 9.0, 12.0),),
    2: ((-28.0, 33.0, 34.0),),
    3: (),
}


def solid(name):
    return SOLIDS[name][2:]


def masts(level):
    """O mastro de rádio do nível 1 é desmontado; o do nível 2 sai no 3, quando a torre assume."""
    return list(MASTS[level])


# Salas: (nome, primeiro nível, último nível, x, y, z). O ponto de vista do diretor de voo, em pé atrás dos consoles.
ROOMS = (("1", 1, 1, -5.0, 1.5, D + 1.95), ("2", 2, 3, -1.6, 0.0, D + 2.95), ("3A", 3, 3, 8.0, 63.0, D + 3.4), ("3B", 3, 3, 8.0, -63.0, D + 3.4))
# Telões: nome -> (primeiro, último nível, centro). O código pode pôr neles a telemetria viva.
SCREENS = {"Screen_2": (2, 3, (-18.6, 0.0, D + 6.1)), "Screen_3A": (3, 3, (-15.9, 63.0, D + 6.2)), "Screen_3B": (3, 3, (-15.9, -63.0, D + 6.2))}


def bays(level):
    return [Bay(n, y, x, Rocket(n, 0.0, 0.0, z), 0.0) for n, a, b, x, y, z in ROOMS if a <= level <= b]


def footprint(level):
    return FOOTPRINTS[level]


def top_z(level):
    return DECK_TOWER[2] if level == 3 else max(m[2] for m in masts(level))


def asset(level):
    return f"SM_MissionControl_N{level}"


def logo_sockets(level):
    out = {n: (p, "+X") for n, (a, b, p) in SCREENS.items() if a <= level <= b}
    if level == 1:
        out["Logo_Van"] = ((1.2, 8.98, D + 1.75), "-Y")
    else:
        out["Logo_Sala"] = ((0.75, -10.6, D + ROOM_H + 0.9), "+X")
    if level == 3:
        out["Logo_Torre"] = ((DECK_TOWER[0] + 3.4, 0.0, D + 36.0), "+X")
    return out


def check():
    layout.check("mission_params", SOLIDS, FOOTPRINTS, masts)
    cx, r0, r1, half, _ = ARC               # o arco não é um retângulo: nada do nível 3 pode cair dentro dele
    for name, (a, b, x0, x1, y0, y1) in SOLIDS.items():
        if b < 3 or name.startswith("Sala") and name != "Sala":
            continue
        for x in (x0, (x0 + x1) / 2, x1):
            for y in (y0, (y0 + y1) / 2, y1):
                r, ang = math.hypot(x - cx, y), abs(math.degrees(math.atan2(y, cx - x)))
                if r0 - 0.5 < r < r1 + 0.5 and ang < half:
                    raise ValueError(f"mission_params: {name} encosta no edifício em arco em ({x}, {y})")


check()
