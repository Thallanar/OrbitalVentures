"""Medidas da pista de pouso da Arraia, em metros.

Fonte única para o gerador (build_runway.py) e para a verificação na Unreal (import_to_unreal.py). Regras em docs/Arte/ContratoDeModelagem.md, seção
Pista de pouso.

Uma construção de nível único, comprada quando o jogador libera a Arraia: a pista de 3 km por 60 m, com os acostamentos, as áreas de escape, as
pinturas e as luzes; a pista de taxiamento; o pátio; a torre de controle; e o hangar da Arraia, com as portas de correr em peças soltas. O jogador
escolhe onde ela fica, e o código aplaina o chão embaixo.

Eixos: a pista corre em X, com o meio dela em (0, 0); o pátio, o hangar e a torre ficam do lado +Y. O pivô (0, 0, 0) é o chão do sítio. Não há
números de cabeceira pintados: eles dependem da direção em que o jogador põe a pista.
"""

import arraia_params as AR
import layout
from hangar_params import DECK_Z, SKIRT_DEPTH  # noqa: F401

D = DECK_Z
ASSET, DOOR_ASSET = "SM_Runway", "SM_Runway_HangarDoor"

LENGTH, WIDTH = 3000.0, 60.0                   # a pista pavimentada, de cabeceira a cabeceira
SHOULDER = 7.5                                  # o acostamento de cada lado
BLAST = 120.0                                   # a área de escape depois de cada cabeceira, pintada em divisas amarelas
APPROACH = (300.0, 30.0)                        # as luzes de aproximação: até onde vão, depois da área de escape, e de quanto em quanto
EDGE_LIGHTS = 60.0                              # de quanto em quanto ficam as luzes de borda
CENTER_LIGHTS = 15.0
PAPI_AT = 330.0                                 # as quatro luzes de rampa, depois de cada cabeceira, do lado −Y
TDZ = (900.0, 30.0)                             # as luzes da zona de toque: até onde vão, a partir da cabeceira, e de quanto em quanto
LOCALIZER_AT = 12.0                             # a antena do localizador, logo depois da área de escape de cada lado
LOCALIZER = (28.0, 2.6)                         # largura e altura da fileira de antenas
GLIDE = (300.0, -125.0, 16.0)                   # o mastro da rampa de planeio: distância da cabeceira, y e altura
GLIDE_PAD = (10.0, 10.0)

HALF = WIDTH / 2 + SHOULDER
RUNWAY = (-(LENGTH / 2 + BLAST), LENGTH / 2 + BLAST, -HALF, HALF)

TAXI_W, TAXI_SHOULDER = 23.0, 5.0               # a pista de taxiamento, do meio da pista até o pátio
APRON = (-130.0, 130.0, 160.0, 280.0)           # o pátio
TAXI = (-(TAXI_W / 2 + TAXI_SHOULDER), TAXI_W / 2 + TAXI_SHOULDER, HALF, APRON[2])

HANGAR = (-80.0, 0.0, 280.0, 322.0, 15.0)     # x0, x1, y0, y1 e a altura da cumeeira; a porta abre para o pátio (−Y)
HANGAR_DOOR = (36.0, 10.0)                      # o vão da porta: largura e altura
DOOR_LEAVES = 2                                 # duas folhas, que correm para os lados
DOOR_GAP = 0.90                                 # da parede da frente ao plano das folhas, onde correm os trilhos
TOWER = (60.0, 74.0, 284.0, 298.0, 26.0)        # a torre de controle: base e altura da cabine (o topo da antena vai acima)
OFFICES = (8.0, 50.0, 286.0, 300.0, 6.0)        # o prédio baixo dos pilotos e dos passageiros, entre o hangar e a torre

PAD = (HANGAR[0] - 4.0, TOWER[1] + 4.0, APRON[3], max(HANGAR[3], TOWER[3], OFFICES[3]) + 6.0)      # o piso em volta dos prédios
APPROACH_STRIP = 3.0                            # a faixa de serviço das luzes de aproximação, de cada lado do eixo
PAPI_PAD = (14.0, 5.0)                          # a base das luzes de rampa: comprimento (em X) e largura
PAPI_Y = -(HALF + 10.0)
WINDSOCK_PAD = 3.0
WINDSOCKS = ((-LENGTH / 2 + 300.0, HALF + 25.0), (LENGTH / 2 - 300.0, HALF + 25.0))      # onde vão as birutas do cenário


def papi_x(s):
    """O meio das luzes de rampa da cabeceira do lado `s` (±1 em X)."""
    return s * (LENGTH / 2 - PAPI_AT)


def slabs():
    """Os retângulos do piso (x0, x1, y0, y1): a pista, o taxiamento, o pátio, o piso dos prédios, as faixas das luzes de aproximação e as bases
    das luzes de rampa e das birutas. O talude contorna a união deles."""
    a = APPROACH[0]
    out = [RUNWAY, TAXI, APRON, PAD,
           (RUNWAY[0] - a, RUNWAY[0], -APPROACH_STRIP, APPROACH_STRIP), (RUNWAY[1], RUNWAY[1] + a, -APPROACH_STRIP, APPROACH_STRIP)]
    for s in (-1, 1):
        out.append((papi_x(s) - PAPI_PAD[0] / 2, papi_x(s) + PAPI_PAD[0] / 2, PAPI_Y - PAPI_PAD[1] / 2, RUNWAY[2]))
    for x, y in WINDSOCKS:
        out.append((x - WINDSOCK_PAD / 2, x + WINDSOCK_PAD / 2, RUNWAY[3], y + WINDSOCK_PAD / 2))
    for s in (-1, 1):                           # a base de cada localizador, de través na faixa das luzes de aproximação
        x = localizer_x(s)
        out.append((x - 2.5, x + 2.5, -LOCALIZER[0] / 2 - 2.0, LOCALIZER[0] / 2 + 6.0))
    for s in (-1, 1):                           # a base de cada mastro da rampa de planeio, com o caminho até a pista
        x = glide_x(s)
        out.append((x - GLIDE_PAD[0] / 2, x + GLIDE_PAD[0] / 2, GLIDE[1] - GLIDE_PAD[1] / 2, GLIDE[1] + GLIDE_PAD[1] / 2))
        out.append((x - 1.5, x + 1.5, GLIDE[1] + GLIDE_PAD[1] / 2, PAPI_Y - PAPI_PAD[1] / 2 if abs(x - papi_x(s)) < PAPI_PAD[0] / 2 else RUNWAY[2]))
    return out


def localizer_x(s):
    return s * (LENGTH / 2 + BLAST + LOCALIZER_AT)


def glide_x(s):
    return s * (LENGTH / 2 - GLIDE[0])


FOOTPRINT = (RUNWAY[0] - APPROACH[0], RUNWAY[1] + APPROACH[0], GLIDE[1] - GLIDE_PAD[1] / 2, PAD[3])

# O que ocupa o chão (o "nível" é sempre 1)
SOLIDS = {
    "Pista": (1, 1, *RUNWAY),
    "Taxiamento": (1, 1, *TAXI),
    "Patio": (1, 1, *APRON),
    "Hangar": (1, 1, *HANGAR[:4]),
    "Torre": (1, 1, *TOWER[:4]),
    "Escritorios": (1, 1, *OFFICES[:4]),
}

ARRAIA_STAND = (0.0, 225.0)                     # a vaga da Arraia no pátio, com o nariz para a pista de taxiamento (−Y)
ARRAIA_HANGAR = ((HANGAR[0] + HANGAR[1]) / 2, (HANGAR[2] + HANGAR[3]) / 2 + 2.0)


def door_rest(k):
    """A posição de cada folha da porta, fechada: o canto de baixo, do lado de fora, no meio do vão. As folhas correm em ±X para abrir."""
    x0, x1 = (HANGAR[0] + HANGAR[1]) / 2 - HANGAR_DOOR[0] / 2, (HANGAR[0] + HANGAR[1]) / 2 + HANGAR_DOOR[0] / 2
    w = HANGAR_DOOR[0] / DOOR_LEAVES
    return (x0 + k * w, HANGAR[2] - DOOR_GAP, D)


DOOR_TRAVEL = HANGAR_DOOR[0] / 2 + 0.6          # quanto cada folha corre para abrir

LOGO = ((HANGAR[0] + HANGAR[1]) / 2, HANGAR[2] - 0.10, D + HANGAR_DOOR[1] + 2.4)


def sockets():
    """Nome -> (posição, yaw em graus)."""
    out = {f"Door_{k + 1}": (door_rest(k), 0.0) for k in range(DOOR_LEAVES)}
    out["Arraia_Stand"] = ((*ARRAIA_STAND, D), 270.0)
    out["Arraia_Hangar"] = ((*ARRAIA_HANGAR, D), 270.0)
    out.update({f"Windsock_{k + 1}": ((x, y, D), 0.0) for k, (x, y) in enumerate(WINDSOCKS)})
    out["View_Tower"] = (((TOWER[0] + TOWER[1]) / 2, TOWER[2] - 2.0, D + TOWER[4] + 1.6), 270.0)
    out["View_Hangar"] = ((HANGAR[0] + 6.0, HANGAR[3] - 6.0, D + 6.0), 300.0)
    out["Logo_Hangar"] = (LOGO, 270.0)
    return out


def check():
    e = []
    layout.check("runway_params", SOLIDS, {1: FOOTPRINT}, lambda level: [])
    wings = 2 * AR.half(0.80)
    if HANGAR_DOOR[0] < wings + 8.0 or HANGAR_DOOR[1] < 7.0:
        e.append("a Arraia não passa folgada pela porta do hangar")
    if TAXI_W < wings + 8.0:
        e.append("a pista de taxiamento é estreita para a envergadura da Arraia")
    if HANGAR[1] - HANGAR[0] < 2 * HANGAR_DOOR[0] + 2.0:
        e.append("as folhas da porta não cabem abertas ao lado do vão")
    if e:
        raise ValueError("runway_params: " + "; ".join(e))


check()
