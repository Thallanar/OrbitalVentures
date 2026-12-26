"""Medidas do depósito de propelente, nos três níveis, em metros.

Fonte única para o gerador (build_depot.py) e para a verificação na Unreal (import_to_unreal.py).
Regras em docs/Arte/ContratoDeModelagem.md, seção Depósito de propelente.

Cada nível é outra geração de tecnologia; o que já existe é reformado ou sai:
  - Nível 1, improviso: um caminhão-tanque, três tanques em armação de contêiner, um vaso criogênico e uma
    bomba sob lona, ligados por mangueiras.
  - Nível 2, industrial: posto de descarga coberto, oxigênio em vasos em pé, querosene deitado em dique,
    hélio e nitrogênio em alta pressão, casa de bombas e a tubulação elevada até a plataforma.
  - Nível 3, ponta: o depósito fabrica o próprio oxigênio, separando o ar; guarda oxigênio e metano em
    tanques grandes de cúpula e os sub-resfria. O querosene vai para um cofre, e o posto ganha teto solar.

Eixos: +X é a frente, por onde a tubulação sai para a plataforma; os caminhões entram por −X. O pivô
(0, 0, 0) fica no chão do sítio, no meio do pátio do nível 1.
"""

import layout
from hangar_params import DECK_Z, SKIRT_DEPTH, Bay, Rocket  # noqa: F401

D = DECK_Z
LEVELS = (1, 2, 3)
SOCKET_PREFIX = "Dock_"

FOOTPRINTS = {1: (-26.0, 24.0, -18.0, 18.0), 2: (-64.0, 64.0, -34.0, 38.0), 3: (-72.0, 124.0, -48.0, 112.0)}

# O que ocupa o chão: nome -> (primeiro nível, último nível, x0, x1, y0, y1)
SOLIDS = {
    "Caminhao": (1, 1, -17.0, 2.0, -10.0, -6.5),
    "Contentores": (1, 1, -15.0, 10.0, 4.0, 7.5),
    "Vaso": (1, 1, 13.0, 18.0, 3.0, 8.0),
    "Bomba": (1, 1, 6.0, 14.0, -5.0, 0.0),
    "Escritorio": (1, 1, -16.0, -9.0, 11.0, 14.5),
    "Cilindros": (1, 1, -6.0, 2.0, 12.0, 14.0),
    "Posto": (2, 3, -22.0, 12.0, -18.0, -2.0),
    "Oxigenio": (2, 3, -22.0, 16.0, 3.0, 22.0),
    "Querosene": (2, 3, 22.0, 44.0, -22.0, 2.0),
    "Gases": (2, 3, 22.0, 44.0, 6.0, 22.0),
    "CasaBombas": (2, 3, -44.0, -26.0, 4.0, 20.0),
    "Incendio": (2, 3, -54.0, -42.0, -32.0, -20.0),
    "Cabine": (2, 2, -58.0, -48.0, 6.0, 18.0),
    "Tubulacao": (2, 3, -44.0, 62.0, 25.0, 31.0),
    "Subestacao": (3, 3, -64.0, -48.0, 4.0, 19.0),
    "Compressores": (3, 3, -66.0, -38.0, 44.0, 84.0),
    "Resfriamento": (3, 3, -66.0, -30.0, 92.0, 106.0),
    "TorreFria": (3, 3, -28.0, 6.0, 52.0, 80.0),
    "TanqueO2": (3, 3, 18.0, 50.0, 48.0, 80.0),
    "TanqueCH4": (3, 3, 66.0, 102.0, 46.0, 82.0),
    "Subresfriamento": (3, 3, 74.0, 114.0, -18.0, 16.0),
    "Controle": (3, 3, 50.0, 68.0, -46.0, -10.0),
    "Ponte": (3, 3, 62.0, 122.0, 25.0, 31.0),
}

MASTS = {                           # mastros: (x, y, altura). No nível 1, de luz; depois, para-raios
    1: ((-24.0, 14.0, 12.0), (20.0, -15.0, 12.0)),
    2: ((-24.0, 34.0, 42.0), (48.0, -28.0, 42.0)),
    3: ((58.0, 90.0, 84.0), (58.0, 40.0, 84.0)),
}
FLARE = (114.0, 98.0, 72.0)         # a tocha do metano: x, y, altura

# Vagas dos caminhões: o ponto do piso sob a válvula, na traseira da carreta; o caminhão aponta para +X
TRUCK_LENGTH = 17.5
DOCKS = {1: (("1", -16.0, -8.2),), 2: (("2A", -18.0, -13.5), ("2B", -18.0, -6.5)), 3: ()}

LOX_R, LOX_H = 2.4, 15.0            # vasos em pé do nível 2
BIG_O2 = (34.0, 64.0, 13.0, 20.0)   # x, y, raio, altura da parede
BIG_CH4 = (84.0, 64.0, 15.0, 25.0)
COLD_BOX_H = 54.0
RACK_Z = 6.5                        # altura da tubulação elevada


def solid(name):
    return SOLIDS[name][2:]


def docks(level):
    """As vagas do nível. No 2, o pátio do caminhão vira o posto de descarga, e a vaga do nível 1 sai."""
    return DOCKS[1] if level == 1 else DOCKS[2]


def bays(level):
    return [Bay(n, y, x, Rocket(n, 0.0, 0.0, D), 0.0) for n, x, y in docks(level)]


def footprint(level):
    return FOOTPRINTS[level]


def masts(level):
    return [m for n in LEVELS if n <= level for m in MASTS[n]]


def all_masts(level):
    return masts(level) + ([FLARE] if level >= 3 else [])


def top_z(level):
    return max(m[2] for m in all_masts(level))


def asset(level):
    return f"SM_PropellantDepot_N{level}"


def logo_sockets(level):
    """Logotipos, e Pipe_Out: o meio da boca da tubulação que segue para a plataforma."""
    if level == 1:
        return {"Logo_Escritorio": ((-12.5, 11.5, D + 2.0), "-Y")}
    out = {"Logo_Posto": ((12.1, -10.0, D + 7.1), "+X"), "Pipe_Out": ((62.0 if level == 2 else 122.0, 28.0, D + RACK_Z + 0.5), "+X")}
    if level >= 3:
        x, y, r, h = BIG_CH4
        out["Logo_Tanque"] = ((x + r + 0.6, y, D + h * 0.62), "+X")
        out["Logo_Torre"] = ((-11.9, 66.0, D + COLD_BOX_H - 8.0), "+X")
    return out


layout.check("depot_params", SOLIDS, FOOTPRINTS, all_masts)
