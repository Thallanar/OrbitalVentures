"""Medidas do centro de P&D, nos três níveis, em metros.

Fonte única para o gerador (build_research.py) e para a verificação na Unreal (import_to_unreal.py).
Regras em docs/Arte/ContratoDeModelagem.md, seção Centro de P&D.

Cada nível é outra geração, e a garagem onde tudo começou fica nos três:
  - Nível 1, improviso: a garagem do inventor, com o motor desmontado, e o foguetinho no trilho.
  - Nível 2, industrial: um bloco de laboratórios à vista, de estrutura e dutos aparentes, o túnel de vento em
    circuito fechado e a câmara de vácuo esférica. A garagem vira memorial, num gramado.
  - Nível 3, ponta: três volumes de vidro empilhados e girados, o pátio de Marte, a cúpula geodésica com o habitat
    e o protótipo que pousa em pé. Os laboratórios ganham pele nova, e a garagem, um abrigo de vidro.

Eixos: +X é a frente, para onde dão as salas abertas. O pivô (0, 0, 0) fica no chão do sítio, no meio da fachada dos
laboratórios.
"""

import layout
from hangar_params import DECK_Z, SKIRT_DEPTH, Bay, Rocket  # noqa: F401

D = DECK_Z
LEVELS = (1, 2, 3)
SOCKET_PREFIX = "Lab_"

FOOTPRINTS = {1: (-15.0, 22.0, 34.0, 62.0), 2: (-72.0, 50.0, -38.0, 62.0), 3: (-76.0, 72.0, -96.0, 84.0)}

# O que ocupa o chão: nome -> (primeiro nível, último nível, x0, x1, y0, y1)
SOLIDS = {
    "Garagem": (1, 3, -11.0, 6.0, 39.0, 53.0),
    "Trilho": (1, 1, 13.0, 18.0, 36.0, 41.0),
    "Tunelzinho": (1, 1, 10.0, 18.0, 45.0, 48.5),
    "Carro": (1, 1, 9.5, 15.0, 54.0, 57.5),
    "Laboratorios": (2, 3, -16.0, 0.0, -22.0, 22.0),
    "Tunel": (2, 3, -67.0, -22.0, -30.0, -1.0),
    "Vacuo": (2, 3, -52.0, -22.0, 5.0, 31.0),
    "Vagas": (2, 3, 18.0, 46.0, -35.0, -11.0),
    "Jardim": (2, 2, 14.0, 46.0, -5.0, 22.0),
    "Praca": (3, 3, 12.0, 66.0, -6.0, 23.0),
    "Torre": (3, 3, -29.0, 17.0, -89.0, -43.0),
    "Pouso": (3, 3, 34.0, 62.0, -90.0, -62.0),
    "Marte": (3, 3, 17.0, 68.0, 29.0, 79.0),
    "Cupula": (3, 3, -61.0, -27.0, 40.0, 74.0),
    "Bosque": (3, 3, -73.0, -34.0, -92.0, -36.0),
}

GARAGE = (-7.0, 2.0, 42.0, 50.0, 3.0, 5.1)      # x0, x1, y0, y1, altura da parede e da cumeeira
VANE_Z = 6.6                                    # a ponta do cata-vento da garagem
LAB_FLOORS = (4.6, 4.0)                         # altura de cada andar dos laboratórios
TUNNEL = dict(x0=-60.0, x1=-29.0, y0=-23.5, y1=-7.5, z=5.0, r=3.0, throat=1.5)
SPHERE = (-38.0, 18.0, 9.6, 7.5)                # centro e raio da câmara de vácuo
TOWER = dict(x=-6.0, y=-66.0, length=38.0, width=16.0, floor=4.2, angles=(-14.0, 14.0, 42.0))
SPIRE_Z = 47.0
DOME = (-44.0, 57.0, 16.0)
PAD = (48.0, -76.0, 13.0)
HOPPER_H = 22.0

MASTS = {1: (), 2: ((-69.0, 35.0, 26.0),), 3: ()}    # a torre de meteorologia fica do nível 2 em diante


def solid(name):
    return SOLIDS[name][2:]


def masts(level):
    return [m for n in LEVELS if n <= level for m in MASTS[n]]


def top_z(level):
    """O ponto mais alto, sem contar as árvores, que no nível 1 passam do cata-vento."""
    return {1: VANE_Z, 2: 26.0, 3: SPIRE_Z}[level]


# Pontos de vista: (nome, primeiro nível, último nível, x, y, z)
ROOMS = (("1", 1, 3, 3.2, 46.0, D + 1.7), ("2", 2, 3, 1.4, -8.0, D + 1.9), ("3", 3, 3, 13.5, -71.0, D + 2.6))


def bays(level):
    return [Bay(n, y, x, Rocket(n, 0.0, 0.0, z), 0.0) for n, a, b, x, y, z in ROOMS if a <= level <= b]


def footprint(level):
    return FOOTPRINTS[level]


def asset(level):
    return f"SM_ResearchCenter_N{level}"


def logo_sockets(level):
    """Logotipos, e no nível 3 os pontos do pátio de Marte e do pouso, para o código animar."""
    out = {"Logo_Garagem": ((GARAGE[1] + 0.12, 46.0, D + 3.4), "+X")}
    if level >= 2:
        out["Logo_Laboratorios"] = ((0.5, 15.0, D + 8.9), "+X")
    if level >= 3:
        out["Yard_Mars"] = ((42.0, 54.0, D + 1.8), "+X")
        out["Pad_Hopper"] = ((PAD[0], PAD[1], D + 0.2), "+Z")
    return out


layout.check("research_params", SOLIDS, FOOTPRINTS, masts)
