"""Medidas da preparação de cargas, nos três níveis, em metros.

Fonte única para o gerador (build_payload.py) e para a verificação na Unreal (import_to_unreal.py).
Regras em docs/Arte/ContratoDeModelagem.md, seção Preparação de cargas.

É onde o satélite é testado e fechado na carenagem. Cada nível é outra geração:
  - Nível 1, improviso: um barracão de chapa em arco, com uma tenda limpa inflável dentro.
  - Nível 2, industrial: a sala limpa alta, com ponte rolante, as metades da carenagem em pé, o vestiário e a central de
    ar. O barracão vira recebimento.
  - Nível 3, ponta: duas linhas robotizadas sob um teto em ondas, com a galeria de visitantes no meio, e o bloco de testes,
    de ruído e de vácuo térmico. A sala do nível 2 ganha pele nova.

Eixos: +X é a frente, para onde dão as salas e saem as cargas. O pivô (0, 0, 0) fica no chão do sítio, no meio da fachada da
sala do nível 2.
"""

import kestrel9_params as K
import layout
from hangar_params import DECK_Z, SKIRT_DEPTH, Bay, Rocket  # noqa: F401

D = DECK_Z
LEVELS = (1, 2, 3)
SOCKET_PREFIX = "Clean_"

FOOTPRINTS = {1: (-28.0, 30.0, 34.0, 66.0), 2: (-42.0, 48.0, -36.0, 66.0), 3: (-66.0, 56.0, -130.0, 66.0)}

# O que ocupa o chão: nome -> (primeiro nível, último nível, x0, x1, y0, y1)
SOLIDS = {
    "Barracao": (1, 3, -22.0, 0.5, 40.0, 54.0),
    "Carreta": (1, 1, 3.0, 22.0, 56.0, 60.0),
    "Apoio": (1, 1, 3.0, 12.0, 38.0, 43.0),
    "SalaLimpa": (2, 3, -30.0, 1.5, -14.0, 14.0),
    "Fundos": (2, 3, -38.0, -30.0, -14.0, 14.0),        # a comporta de carga, a escada e as utilidades, com a via de acesso
    "CentralDeAr": (2, 3, -30.0, -4.0, -26.0, -14.0),
    "Vestiario": (2, 3, -26.0, -2.0, 14.0, 27.0),
    "Vagas": (2, 3, 16.0, 44.0, 10.0, 34.0),
    "Jardim": (2, 3, 16.0, 44.0, -30.0, -8.0),
    "Linhas": (3, 3, -56.0, 2.0, -88.0, -34.0),
    "Testes": (3, 3, -32.0, 1.0, -126.0, -92.0),
    "Transportador": (3, 3, 12.0, 32.0, -78.0, -70.0),
    "Bosque": (3, 3, -63.0, -44.0, -24.0, 26.0),
}

HUT = (-21.0, 0.0, 47.0, 6.2)           # barracão: x0, x1, eixo em y, raio
ROOM = dict(h=22.0, back=-23.0)         # sala limpa: altura interna e o fundo à vista
LINES_Y = (-74.5, -47.5)                # eixos das duas linhas; a galeria fica entre elas
LINE_W = 24.0
LINE_H = (20.0, 5.5)                    # altura da parede e da onda do teto
BIG = 1.42                              # a carenagem grande: 5,2 m de diâmetro, como o núcleo pesado

MASTS = {1: ((27.0, 37.0, 10.0),), 2: ((-34.0, 32.0, 31.0),), 3: ()}    # poste de luz, e o para-raios da sala


def solid(name):
    return SOLIDS[name][2:]


def masts(level):
    return [m for n in LEVELS if n <= level for m in MASTS[n]]


def top_z(level):
    return 10.0 if level == 1 else 31.0


# Pontos de vista de fora para dentro: (nome, primeiro nível, último nível, x, y, z)
ROOMS = (("1", 1, 3, 3.0, 47.0, D + 1.8), ("2", 2, 3, 3.4, 1.1, D + 3.0), ("3A", 3, 3, 5.0, -74.5, D + 3.0), ("3B", 3, 3, 5.0, -47.5, D + 3.0), ("3C", 3, 3, 4.0, -101.5, D + 3.0))


def bays(level):
    return [Bay(n, y, x, Rocket(n, 0.0, 0.0, z), 0.0) for n, a, b, x, y, z in ROOMS if a <= level <= b]


def footprint(level):
    return FOOTPRINTS[level]


def asset(level):
    return f"SM_PayloadFacility_N{level}"


def logo_sockets(level):
    """Logotipos, e no nível 3 o Carrier: o meio do transportador, se o código quiser pôr outro em movimento."""
    out = {"Logo_Barracao": ((0.45, 47.0, D + 5.2), "+X")}
    if level >= 2:
        out["Logo_Sala"] = ((0.7, 0.0, D + 23.4), "+X")
    if level >= 3:
        out["Logo_Linhas"] = ((2.2, -61.0, D + 17.0), "+X")
        out["Carrier"] = ((22.0, -74.0, D), "+X")
    return out


def check():
    layout.check("payload_params", SOLIDS, FOOTPRINTS, masts)
    if K.FAIRING_LENGTH + 2.0 > ROOM["h"] - 4.0 or K.FAIRING_LENGTH * BIG + 1.0 > LINE_H[0]:
        raise ValueError("payload_params: a carenagem em pé não cabe sob a ponte rolante")


check()
