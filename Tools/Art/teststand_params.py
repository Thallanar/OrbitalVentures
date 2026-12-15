"""Medidas da bancada de teste, nos três níveis, em metros.

Fonte única para o gerador (build_teststand.py) e para a verificação na Unreal (import_to_unreal.py).
Regras em docs/Arte/ContratoDeModelagem.md, seção Bancada de teste.

Cada nível é outra geração de tecnologia. O que já existe fica no lugar e é modernizado:
  - Nível 1, improviso: um banco horizontal ao ar livre, para um motor. Bloco de empuxo de concreto,
    toldo, contêineres e tanques sobre uma carreta.
  - Nível 2, industrial: uma torre de treliça para o 2º estágio em pé, com o defletor, a caixa-d'água, o
    parque de tanques e a casamata. O banco vira uma célula de concreto, com silenciador.
  - Nível 3, ponta: uma bancada dupla de concreto, de 100 m, para o estágio inteiro do Kestrel 9 e o núcleo
    pesado. A torre do nível 2 é fechada e ganha um difusor de vácuo, e o controle vira um prédio de vidro.

Eixos: +X é a frente, por onde chegam os estágios; os jatos saem todos para −X. O pivô (0, 0, 0) fica no
chão do sítio, no eixo da torre do nível 2. Nada fica abaixo do piso além do talude da laje.
"""

import kestrel9_params as K
from hangar_params import DECK_Z, SKIRT_DEPTH, Bay, Rocket  # noqa: F401

D = DECK_Z
LEVELS = (1, 2, 3)
SOCKET_PREFIX = "Stand_"

# --- Posições de teste: (x, y, z) do socket ------------------------------------------------------------
BENCH = (0.0, 60.0, D + 2.4)       # gimbal do motor deitado, com o bocal para −X
TOWER = (0.0, 0.0, 20.0)           # plano de separação do 2º estágio em pé (o gimbal do motor de vácuo)
TWIN_A = (0.0, -111.0, 28.0)       # plano dos bocais do núcleo pesado em pé
TWIN_B = (0.0, -89.0, 28.0)        # plano dos bocais do 1º estágio do Kestrel 9 em pé

HULL = K.RADIUS + K.MAX_PROTRUSION  # casco com o conduíte
CORE_RADIUS = 2.60
CORE_LENGTH = 60.0
CLEAR = 0.02                        # folga do anel de fixação até o casco

# --- Torre (níveis 2 e 3) -------------------------------------------------------------------------------
TOWER_HALF = (8.0, 8.0)             # meia largura entre os eixos dos pilares, em X e Y
TOWER_PIER = 13.0                   # topo dos pilares de concreto
TOWER_TOP = 42.0                    # topo da treliça
TOWER_STEP = 5.8                    # altura de um módulo da treliça: cinco, dos pilares ao topo

# --- Bancada dupla (nível 3) ------------------------------------------------------------------------------
TWIN_Y = -100.0
TWIN_DEPTH = 14.0                   # meia profundidade, em X
PYLON_W = 8.0
PYLONS = (-122.0, -100.0, -78.0)    # eixos dos três pilares; entre eles, vãos de 14 m
TWIN_BASE = 24.0                    # topo da base maciça
TWIN_TOP = 100.0

MASTS = {                           # mastros: (x, y, altura). No nível 1, de luz; depois, para-raios
    1: ((-30.0, 46.0, 14.0), (28.0, 78.0, 14.0)),
    2: ((-22.0, -16.0, 58.0), (14.0, 14.0, 58.0)),
    3: ((-34.0, -130.0, 128.0), (-34.0, -70.0, 128.0)),
}

FOOTPRINTS = {1: (-40.0, 45.0, 40.0, 84.0), 2: (-70.0, 66.0, -42.0, 84.0), 3: (-124.0, 106.0, -136.0, 84.0)}

# O que ocupa o chão: nome -> (primeiro nível, último nível, x0, x1, y0, y1)
SOLIDS = {
    "Banco": (1, 3, -22.0, 10.0, 52.0, 68.0),
    "Conteineres": (1, 1, 22.0, 34.0, 50.0, 70.0),
    "Carreta": (1, 1, -8.0, 8.0, 72.0, 77.0),
    "Silenciador": (2, 3, -44.0, -22.0, 54.0, 66.0),
    "Torre": (2, 3, -10.0, 10.0, -10.0, 10.0),
    "Canal": (2, 3, -60.0, -10.0, -9.0, 9.0),
    "Caixa": (2, 3, -8.0, 8.0, -36.0, -20.0),
    "Tanques": (2, 3, -12.0, 24.0, 20.0, 44.0),
    "Casamata": (2, 3, 38.0, 58.0, 20.0, 42.0),
    "Vapor": (3, 3, -46.0, -18.0, 18.0, 44.0),
    "Dupla": (3, 3, -18.0, 18.0, -127.0, -73.0),
    "CanalDuplo": (3, 3, -74.0, -18.0, -120.0, -80.0),
    "Bacia": (3, 3, -116.0, -76.0, -122.0, -78.0),
    "Esferas": (3, 3, -64.0, -22.0, -68.0, -44.0),
    "Agua": (3, 3, 28.0, 66.0, -70.0, -48.0),
    "Controle": (3, 3, 74.0, 98.0, -66.0, -26.0),
}


def solid(name):
    return SOLIDS[name][2:]


def bays(level):
    """As posições de teste, no formato da verificação das construções (Bay, com o z no axis_z)."""
    spots = [("1", BENCH, 1), ("2", TOWER, 2), ("3A", TWIN_A, 3), ("3B", TWIN_B, 3)]
    return [Bay(n, y, x, Rocket(n, 0.0, 0.0, z), 0.0) for n, (x, y, z), first in spots if first <= level]


def footprint(level):
    return FOOTPRINTS[level]


def top_z(level):
    """O ponto mais alto: o mastro do nível."""
    return max(m[2] for n in LEVELS if n <= level for m in masts(level))


def masts(level):
    """Os postes de luz do nível 1 ficam; os para-raios entram com as torres."""
    return [m for n in LEVELS if n <= level for m in MASTS[n]]


def asset(level):
    return f"SM_TestStand_N{level}"


def logo_sockets(level):
    out = {"Logo_Bloco": ((8.02 + 0.1, BENCH[1], D + 3.2), "+X")}
    if level >= 2:
        out["Logo_Caixa"] = ((7.1, -28.0, 33.0), "+X")
    if level >= 3:
        out["Logo_Dupla"] = ((TWIN_DEPTH + 0.15, TWIN_Y, 90.0), "+X")
    return out


def check():
    """Nada ocupa o lugar de outra coisa, e tudo cabe na laje do nível em que aparece."""
    items = list(SOLIDS.items())
    for i, (na, a) in enumerate(items):
        f = FOOTPRINTS[a[0]]
        if a[2] < f[0] or a[3] > f[1] or a[4] < f[2] or a[5] > f[3]:
            raise ValueError(f"teststand_params: {na} fora da laje do nível {a[0]}")
        for nb, b in items[i + 1:]:
            same_time = max(a[0], b[0]) <= min(a[1], b[1])
            if same_time and min(a[3], b[3]) - max(a[2], b[2]) > 1e-6 and min(a[5], b[5]) - max(a[4], b[4]) > 1e-6:
                raise ValueError(f"teststand_params: {na} e {nb} ocupam o mesmo lugar")
        for lvl in range(a[0], a[1] + 1):
            for x, y, _ in masts(lvl):
                if a[2] < x < a[3] and a[4] < y < a[5]:
                    raise ValueError(f"teststand_params: mastro em ({x}, {y}) dentro de {na}")
    if K.HARRIER1_VAC.exit_z + TOWER[2] < TOWER_PIER:
        raise ValueError("teststand_params: o bocal do motor de vácuo entra nos pilares da torre")


check()
