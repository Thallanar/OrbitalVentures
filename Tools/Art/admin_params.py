"""Medidas da administração, nos três níveis, em metros.

Fonte única para o gerador (build_admin.py) e para a verificação na Unreal (import_to_unreal.py).
Regras em docs/Arte/ContratoDeModelagem.md, seção Administração.

É a cara da empresa para quem chega. Cada nível é outra geração:
  - Nível 1, improviso: um escritório de dois módulos pré-fabricados, aberto para um deque.
  - Nível 2, industrial: a sede de concreto, com o saguão, a sala do conselho em balanço e o auditório. O módulo vira o café
    do jardim.
  - Nível 3, ponta: a torre torcida, com jardins suspensos, e o centro de visitantes, com um Kestrel 9 inteiro em exposição,
    o planetário e a arquibancada. A sede do nível 2 ganha pele nova.

Eixos: +X é a frente. O pivô (0, 0, 0) fica no chão do sítio, no meio da fachada da sede do nível 2.
"""

import math

import kestrel9_params as K
import layout
from hangar_params import DECK_Z, SKIRT_DEPTH, Bay, Rocket  # noqa: F401

D = DECK_Z
LEVELS = (1, 2, 3)
SOCKET_PREFIX = "Hall_"

FOOTPRINTS = {1: (-18.0, 18.0, 42.0, 72.0), 2: (-40.0, 50.0, -58.0, 72.0), 3: (-112.0, 64.0, -154.0, 126.0)}

# O que ocupa o chão: nome -> (primeiro nível, último nível, x0, x1, y0, y1)
SOLIDS = {
    "Modulo": (1, 3, -12.0, 5.0, 50.0, 64.0),
    "Carros": (1, 1, 7.0, 13.0, 46.0, 56.0),
    "Sede": (2, 3, -18.0, 4.5, -26.0, 26.0),
    "Auditorio": (2, 3, -27.0, -3.0, -54.0, -30.0),
    "Marquise": (2, 3, 4.5, 12.0, -8.0, 8.0),
    "Fonte": (2, 3, 18.0, 44.0, -17.0, 17.0),
    "Vagas": (2, 3, 14.0, 46.0, -50.0, -26.0),
    "Horta": (2, 3, 14.0, 46.0, 26.0, 66.0),
    "Servico": (2, 3, -36.0, -24.0, -14.0, 6.0),
    "Torre": (3, 3, -86.0, -50.0, -20.0, 20.0),
    "Museu": (3, 3, -50.0, -10.0, -150.0, -62.0),
    "JardimMuseu": (3, 3, 12.0, 58.0, -108.0, -84.0),
    "Parquinho": (3, 3, 12.0, 46.0, -80.0, -58.0),
    "VagasMuseu": (3, 3, 12.0, 58.0, -148.0, -120.0),
    "Planetario": (3, 3, -46.0, -4.0, 78.0, 120.0),
    "Arquibancada": (3, 3, 6.0, 58.0, 74.0, 122.0),
    "Bosque": (3, 3, -108.0, -90.0, -50.0, 50.0),
    "ParqueSul": (3, 3, -108.0, -56.0, -146.0, -62.0),
    "BosqueNorte": (3, 3, -86.0, -54.0, 60.0, 84.0),
}

HQ = dict(x0=-18.0, x1=0.0, y0=-26.0, y1=26.0, ground=6.2, floor=3.9, floors=5)
HQ_TOP = HQ["ground"] + HQ["floor"] * HQ["floors"]          # altura da laje de cobertura, sobre o piso
LOBBY = 8.0                             # meia largura do saguão da sede
BOARD = (-10.0, 10.0, 3.6)              # a sala do conselho, no último andar: y0, y1 e o balanço
AUDITORIUM = (-15.0, -42.0, 11.0, 9.0)  # x, y, raio e altura
TOWER = dict(x=-68.0, y=0.0, r=15.0, taper=0.30, tri=0.10, twist=80.0, floor=4.1, floors=23, lobby=9.5)
TOWER_TOP = TOWER["lobby"] + TOWER["floor"] * TOWER["floors"]
SPIRE = 122.0                           # a ponta da agulha
MUSEUM = dict(x=-29.0, half=16.5, h=17.5, y0=-148.0, y1=-64.0)
ROCKET_AXIS = (-30.0, 6.0)              # x e altura do eixo do foguete, sobre o piso
GAPS = (4.0, 2.2)                       # os vãos entre os estágios e até a carenagem
PLANETARIUM = (-25.0, 99.0, 11.0, 8.6)  # x, y, raio da esfera e altura do centro
PLANETS_ASSET = "SM_Administration_Planets"
PLANETS = (-57.6, 0.0, 8.6)             # o móbile do saguão da torre: x, y e altura do ponto de fixação


def solid(name):
    return SOLIDS[name][2:]


def masts(level):
    return []


def top_z(level):
    """A antena do módulo, a da sede e a agulha da torre."""
    return {1: 9.0, 2: 36.0, 3: SPIRE}[level]


# Pontos de vista de fora para dentro: (nome, primeiro nível, último nível, x, y, z)
VIEWS = (("1", 1, 3, 1.6, 56.0, D + 2.0), ("2", 2, 3, 3.6, 0.0, D + 2.6), ("2B", 2, 3, BOARD[2] + 2.0, 0.0, D + HQ_TOP - 1.9),
         ("3A", 3, 3, TOWER["x"] + 17.5, 0.0, D + 3.2), ("3B", 3, 3, MUSEUM["x"] + MUSEUM["half"] + 2.5, -100.0, D + 4.5))


def bays(level):
    return [Bay(n, y, x, Rocket(n, 0.0, 0.0, z), 0.0) for n, a, b, x, y, z in VIEWS if a <= level <= b]


def footprint(level):
    return FOOTPRINTS[level]


def asset(level):
    return f"SM_Administration_N{level}"


def logo_sockets(level):
    """Logotipos, o telão da arquibancada e o ponto de onde pende o móbile."""
    out = {"Logo_Modulo": ((0.4, 57.0, D + 3.75), "+X")}
    if level >= 2:
        out["Logo_Sede"] = ((0.9, -19.0, D + HQ_TOP + 1.2), "+X")
    if level >= 3:
        out["Logo_Torre"] = ((TOWER["x"] + 12.5, 0.0, D + TOWER_TOP + 3.0), "+X")
        out["Logo_Museu"] = ((MUSEUM["x"] + MUSEUM["half"] + 0.6, -106.0, D + 5.4), "+X")
        out["Screen_Publico"] = ((55.0, 98.0, D + 6.0), "-X")
        out["Planets"] = ((PLANETS[0], PLANETS[1], D + PLANETS[2]), "+X")
    return out


def rocket_length():
    return K.STAGE1_LENGTH + GAPS[0] + K.STAGE2_LENGTH + GAPS[1] + K.FAIRING_LENGTH


def check():
    layout.check("admin_params", SOLIDS, FOOTPRINTS, masts)
    if rocket_length() + 4.0 > MUSEUM["y1"] - MUSEUM["y0"]:
        raise ValueError("admin_params: o foguete aberto não cabe no museu")
    if ROCKET_AXIS[1] + K.RADIUS + 3.0 > MUSEUM["h"]:
        raise ValueError("admin_params: o foguete encosta no teto do museu")
    x, y, r, _ = PLANETARIUM
    if math.hypot(x - TOWER["x"], y - TOWER["y"]) < r + TOWER["r"] + 20.0:
        raise ValueError("admin_params: o planetário está em cima da torre")


check()
