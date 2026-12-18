"""Medidas do museu de foguetes e satélites, nos três níveis, em metros.

Fonte única para o gerador (build_museum.py) e para a verificação na Unreal (import_to_unreal.py). Regras em docs/Arte/ContratoDeModelagem.md,
seção Museu de foguetes e satélites.

É um prédio de renda: rende ingressos e cresce com a história da empresa. O centro de visitantes da administração mostra o Kestrel 9
deitado e aberto; aqui os foguetes ficam em pé, e os satélites, pendurados. Cada nível é outra geração:
  - Nível 1, improviso: uma galeria em dois contêineres de 40 pés, uma praça com o foguete pequeno de 20 m em pé, e o primeiro motor e
    o Mirante-1 sob um pergolado.
  - Nível 2, industrial: um pavilhão em abóbada de aço, com o 2º estágio do Kestrel 9 em pé, a carenagem aberta, a fila de motores e os
    satélites pendurados; a galeria vira a loja e o café; o jardim de foguetes na frente.
  - Nível 3, ponta: um anel de vidro elevado, de 104 m, em volta de um pátio com o Kestrel 9 inteiro e o pesado de 110 m em pé. O
    pavilhão ganha pele branca e teto solar.

Eixos: +X é a frente. O pivô (0, 0, 0) fica no chão do sítio, no meio da fachada do pavilhão do nível 2.
"""

import kestrel9_params as K
import layout
from hangar_params import DECK_Z, HEAVY, SKIRT_DEPTH, SMALL, Bay, Rocket  # noqa: F401

D = DECK_Z
FL = D + 0.15                   # o piso das construções e da praça, 15 cm acima da laje
LEVELS = (1, 2, 3)
SOCKET_PREFIX = "View_"

FOOTPRINTS = {1: (-32.0, 18.0, 36.0, 80.0), 2: (-92.0, 34.0, -40.0, 84.0), 3: (-222.0, 40.0, -62.0, 84.0)}

# O que ocupa o chão: nome -> (primeiro nível, último nível, x0, x1, y0, y1)
SOLIDS = {
    "Galeria": (1, 3, -29.0, -13.0, 41.0, 54.0),
    "Praca": (1, 3, -9.0, 15.0, 40.0, 78.0),
    "Pergolado": (1, 1, -30.0, -12.0, 58.0, 77.0),
    "Pavilhao": (2, 3, -84.0, -20.0, -32.0, 32.0),
    "Jardim": (2, 3, -8.0, 30.0, -36.0, 32.0),
    "Vagas": (2, 3, -86.0, -36.0, 58.0, 80.0),
    "Anel": (3, 3, -213.0, -107.0, -53.0, 53.0),
    "Ligacao": (3, 3, -107.0, -84.0, -3.5, 3.5),
    "Rampa": (3, 3, -107.0, -89.0, -8.2, -4.2),
}

# Foguetes em pé: nome -> (primeiro nível, x, y, altura do plano dos bocais sobre o piso, FL)
SMALL_ROCKET = (1, 3.0, 59.0, 1.6)                 # o pequeno de 20 m, na praça
STAGE2 = (2, -52.0, 0.0, 1.2)                       # o 2º estágio do Kestrel 9, no meio do pavilhão
RING = dict(x=-160.0, y=0.0, r_in=36.0, r_out=52.0, floor=8.0, top=17.0)
KESTREL = (3, -160.0, 14.0, 1.4)                    # o Kestrel 9 inteiro, no pátio do anel
HEAVY_ROCKET = (3, -160.0, -15.0, 1.8)              # o pesado de três núcleos
PAVILION = dict(x0=-84.0, x1=-20.0, half=32.0, h=22.0)
PAVILION_SKIN = 0.29            # a pele fica 25 cm por fora do arco de projeto, e as nervuras da chapa, mais 4 cm

ROCKET_HEIGHT = K.STAGE1_LENGTH + K.STAGE2_LENGTH + K.FAIRING_LENGTH


def solid(name):
    return SOLIDS[name][2:]


def masts(level):
    return []


def top_z(level):
    """O nariz do foguete pequeno, no nível 1; o alto da abóbada do pavilhão (com a pele), no 2; o nariz do pesado, no 3."""
    if level == 3:
        return FL + HEAVY_ROCKET[3] + HEAVY.length
    if level == 2:
        return FL + PAVILION["h"] + PAVILION_SKIN
    return FL + SMALL_ROCKET[3] + SMALL.length


# Pontos de vista de fora para dentro, olhando para −X: (nome, primeiro nível, último nível, x, y, z)
VIEWS = (("1", 1, 3, -12.2, 47.5, D + 1.7), ("2", 2, 3, -22.0, 0.0, D + 2.4), ("3", 3, 3, -126.0, 0.0, D + 2.0))


def bays(level):
    return [Bay(n, y, x, Rocket(n, 0.0, 0.0, z), 0.0) for n, a, b, x, y, z in VIEWS if a <= level <= b]


def footprint(level):
    return FOOTPRINTS[level]


def asset(level):
    return f"SM_Museum_N{level}"


def logo_sockets(level):
    out = {"Logo_Galeria": ((-12.85, 47.5, D + 3.4), "+X")}
    if level >= 2:
        out["Logo_Pavilhao"] = ((PAVILION["x1"] + 0.6, 0.0, D + 16.5), "+X")
    if level >= 3:
        out["Logo_Anel"] = ((RING["x"] + RING["r_out"] + 0.4, 0.0, D + RING["top"] - 2.0), "+X")
    return out


def check():
    layout.check("museum_params", SOLIDS, FOOTPRINTS, masts)
    if STAGE2[3] + (K.S2_GIMBAL_Z - K.HARRIER1_VAC.exit_z) + K.STAGE2_LENGTH + 1.0 > PAVILION["h"]:
        raise ValueError("museum_params: o 2º estágio encosta na abóbada")
    for _, x, y, _ in (KESTREL, HEAVY_ROCKET):
        if ((x - RING["x"]) ** 2 + (y - RING["y"]) ** 2) ** 0.5 + 11.0 > RING["r_in"]:
            raise ValueError("museum_params: um foguete do pátio encosta no anel")
    if abs(KESTREL[2] - HEAVY_ROCKET[2]) < K.RADIUS + HEAVY.half_width + 6.0:
        raise ValueError("museum_params: o Kestrel 9 e o pesado estão perto demais")


check()
