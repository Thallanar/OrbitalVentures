"""Medidas da estação de rastreamento, nos três níveis, em metros.

Fonte única para o gerador (build_tracking.py) e para a verificação na Unreal (import_to_unreal.py).
Regras em docs/Arte/ContratoDeModelagem.md, seção Estação de rastreamento.

É daqui que a empresa ouve e enxerga o foguete. Cada nível é outra geração:
  - Nível 1, improviso: uma antena de 7 m num reboque, uma cabine de equipamentos e uma luneta.
  - Nível 2, industrial: um prédio de concreto com a torre do radar, a antena de 18 m, o radome e a cúpula da luneta. A
    antena do nível 1 vira monumento no jardim.
  - Nível 3, ponta: três antenas de 34 m sobre trilhos, a pirâmide do radar de painéis, três cúpulas e a sala de operações
    nova. O que é do nível 2 é reformado.

As antenas que apontam não fazem parte do prédio: são peças separadas (ANTENNAS), postas nos sockets Ant_*.

Eixos: +X é a frente. O pivô (0, 0, 0) fica no chão do sítio, no meio da fachada do prédio do nível 2.
"""

from dataclasses import dataclass

import layout
from hangar_params import DECK_Z, SKIRT_DEPTH, Bay, Rocket  # noqa: F401

D = DECK_Z
LEVELS = (1, 2, 3)
SOCKET_PREFIX = "View_"


@dataclass(frozen=True)
class Antenna:
    """Uma antena de duas peças. `axis`: altura do eixo de elevação sobre o rolamento de azimute; `vertex`: distância desse
    eixo ao vértice do prato; `half_width`: meia abertura do garfo; `low`: a menor elevação, em graus."""
    name: str
    kind: str           # mesh (tela), radar, dish (garfo) ou deep (sobre trilho)
    radius: float
    axis: float
    vertex: float
    half_width: float
    arm: float = 0.0        # espessura do braço
    foot: float = 0.0       # meia largura do pé do braço
    bearing: float = 0.0    # raio do rolamento de azimute
    gear: float = 0.0       # raio do arco dentado
    track: float = 0.0      # raio do trilho
    low: float = 0.0

    @property
    def mount(self):
        return f"SM_TrackingStation_{self.name}_Mount"

    @property
    def dish(self):
        return f"SM_TrackingStation_{self.name}_Dish"

    @property
    def rim(self):
        """Distância do eixo de elevação ao plano da borda do prato."""
        return self.vertex + self.radius / 3.2

    @property
    def sweep(self):
        """Raio que a antena varre em planta."""
        return (self.radius ** 2 + self.rim ** 2) ** 0.5


ANTENNAS = {a.name: a for a in (
    Antenna("Antenna7", "mesh", 3.65, 2.60, 1.15, 0.75, arm=0.22, foot=0.55, bearing=0.70),
    Antenna("Radar9", "radar", 4.50, 4.10, 2.30, 1.35, arm=0.50, foot=0.95, bearing=1.45),
    Antenna("Antenna18", "dish", 9.00, 7.20, 3.60, 2.60, arm=0.95, foot=1.90, bearing=2.60, gear=3.40),
    Antenna("Antenna34", "deep", 17.00, 19.60, 6.60, 4.20, gear=6.60, track=12.0),
)}

FOOTPRINTS = {1: (-16.0, 18.0, -16.0, 16.0), 2: (-48.0, 48.0, -46.0, 46.0), 3: (-120.0, 66.0, -100.0, 100.0)}

# O que ocupa o chão: nome -> (primeiro nível, último nível, x0, x1, y0, y1)
SOLIDS = {
    "Reboque": (1, 1, -11.0, -1.0, -12.0, -2.0),
    "Cabine": (1, 1, -12.0, -6.4, 3.0, 10.0),
    "Gerador": (1, 1, -14.5, -11.5, -15.0, -12.5),
    "Van": (1, 1, 5.0, 11.5, 9.5, 12.5),
    "Luneta": (1, 1, 5.0, 10.0, -9.5, -4.5),
    "Toldo": (1, 1, 1.5, 6.5, 0.0, 5.0),
    "Predio": (2, 3, -22.0, 0.0, -18.0, 12.0),
    "TorreRadar": (2, 3, -19.0, -5.0, 13.5, 27.5),
    "Antena18": (2, 3, -42.0, -23.0, -44.0, -25.0),
    "Radome": (2, 3, -44.0, -30.0, 24.0, 38.0),
    "Energia": (2, 3, -44.0, -30.0, -2.0, 12.0),
    "Cupula": (2, 2, 18.0, 32.0, -42.0, -28.0),
    "Vagas": (2, 3, 14.0, 42.0, 14.0, 38.0),
    "Monumento": (2, 3, 14.0, 42.0, -20.0, 6.0),
    "Antena34A": (3, 3, -114.0, -74.0, -82.0, -42.0),
    "Antena34B": (3, 3, -114.0, -74.0, -20.0, 20.0),
    "Antena34C": (3, 3, -114.0, -74.0, 42.0, 82.0),
    "Piramide": (3, 3, -34.0, 8.0, 50.0, 92.0),
    "Operacoes": (3, 3, -30.0, 10.0, -92.0, -52.0),
    "Cupulas": (3, 3, 42.0, 62.0, -94.0, -56.0),
    "JardimSul": (3, 3, 22.0, 60.0, -51.0, -27.0),
    "GramadoN": (3, 3, -112.0, -76.0, 24.0, 38.0),
    "GramadoS": (3, 3, -112.0, -76.0, -38.0, -24.0),
    "Bosque": (3, 3, 18.0, 60.0, 48.0, 92.0),
}

RADAR_TOWER = (-12.0, 20.5, 17.0)       # x, y e altura do rolamento do radar; o piso da torre fica 2 m abaixo
PEDESTAL18 = (-32.5, -34.5, 6.2)        # a antena de 18 m: x, y e a altura do pedestal
RADOME = (-37.0, 31.0, 12.0, 5.6)       # x, y, altura da torre e raio da esfera
TRAILER = (-6.0, -7.0, 2.75)            # x, y e a altura do rolamento no reboque
DISHES34 = ((-94.0, -62.0), (-94.0, 0.0), (-94.0, 62.0))
PLINTH34 = 0.55                         # altura do topo do trilho sobre o piso
PYRAMID = (-13.0, 71.0, 17.5, 9.0, 26.0)    # x, y, meia base, meio topo e altura
BUILDING_H = 10.4                       # altura do prédio do nível 2
OPS = dict(x0=-28.0, x1=4.0, y0=-90.0, y1=-54.0, h0=8.5, h1=15.5)

GLOBE = (-1.4, -80.5, 1.7)              # o globo de luz da sala de operações: x, y e raio
GLOBE_Z = 0.18 + 1.15 + GLOBE[2]        # altura do centro sobre o piso
GLOBE_ASSET = "SM_TrackingStation_Globe"
# Arcos em volta do globo: nome -> (raio em raios do globo, inclinação e nó em graus, cor, posição dos satélites em voltas). Os dois satélites de cada
# arco ficam em lados opostos (meia volta), como numa constelação: enquanto um passa por cima, o outro passa por baixo.
ORBITS = {"SM_TrackingStation_Orbit_A": (1.14, 28.0, 10.0, "ScreenWarm", (0.10, 0.60)),
          "SM_TrackingStation_Orbit_B": (1.22, 63.0, 80.0, "ScreenLine", (0.10, 0.60)),
          "SM_TrackingStation_Orbit_C": (1.10, 97.0, 150.0, "ScreenLine", (0.10, 0.60))}

MASTS = {1: ((13.0, -1.0, 12.0),), 2: ((-42.0, -14.0, 38.0),), 3: ((54.0, 8.0, 62.0),)}


def solid(name):
    return SOLIDS[name][2:]


def masts(level):
    return list(MASTS[level])


def top_z(level):
    return MASTS[level][0][2]


def antennas(level):
    """Antenas de cada nível: socket -> (modelo, (x, y, z) do rolamento de azimute)."""
    if level == 1:
        return {"Ant_7": ("Antenna7", (TRAILER[0], TRAILER[1], D + TRAILER[2]))}
    out = {"Ant_Radar": ("Radar9", (RADAR_TOWER[0], RADAR_TOWER[1], D + RADAR_TOWER[2])),
           "Ant_18": ("Antenna18", (PEDESTAL18[0], PEDESTAL18[1], D + PEDESTAL18[2]))}
    if level == 3:
        for n, (x, y) in zip("ABC", DISHES34):
            out[f"Ant_34{n}"] = ("Antenna34", (x, y, D + PLINTH34))
    return out


# Pontos de vista de fora para dentro: (nome, primeiro nível, último nível, x, y, z)
VIEWS = (("1", 1, 1, -5.4, 6.5, D + 1.9), ("2", 2, 3, 3.0, -4.0, D + 3.4), ("3", 3, 3, 9.0, -72.0, D + 3.6))


def bays(level):
    return [Bay(n, y, x, Rocket(n, 0.0, 0.0, z), 0.0) for n, a, b, x, y, z in VIEWS if a <= level <= b]


def footprint(level):
    return FOOTPRINTS[level]


def asset(level):
    return f"SM_TrackingStation_N{level}"


def logo_sockets(level):
    """Logotipos e os sockets das peças que se mexem: as antenas e o globo."""
    out = {k: (p, "+X") for k, (_, p) in antennas(level).items()}
    if level == 1:
        out["Logo_Cabine"] = ((-8.2, 6.5, D + 3.35), "+X")
    else:
        out["Logo_Predio"] = ((0.6, -13.5, D + 9.0), "+X")
    if level == 3:
        out["Globe"] = ((GLOBE[0], GLOBE[1], D + GLOBE_Z), "+X")
        out["Logo_Operacoes"] = ((4.5, -72.0, D + 11.4), "+X")
    return out


def check():
    layout.check("tracking_params", SOLIDS, FOOTPRINTS, masts)
    for level in LEVELS:
        ants = antennas(level)
        for k, (name, (x, y, z)) in ants.items():
            a = ANTENNAS[name]
            if z + a.axis - a.radius < D + 0.4:
                raise ValueError(f"tracking_params: {k} raspa no chão apontando para o horizonte")
            for j, (other, (u, v, _)) in ants.items():
                if j > k and ((x - u) ** 2 + (y - v) ** 2) ** 0.5 < a.sweep + ANTENNAS[other].sweep:
                    raise ValueError(f"tracking_params: {k} e {j} podem se tocar")


check()
