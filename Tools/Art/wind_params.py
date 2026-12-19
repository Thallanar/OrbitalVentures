"""Medidas do parque eólico, nos três níveis, em metros.

Fonte única para o gerador (build_wind.py) e para a verificação na Unreal (import_to_unreal.py).
Regras em docs/Arte/ContratoDeModelagem.md, seção Parque eólico.

Cada nível é outra geração de tecnologia:
  - Nível 1: três turbinas pequenas em torres de treliça, com leme, e um contêiner de baterias.
  - Nível 2: turbinas de torre tubular, de 82 m de rotor, com a casa de controle e o transformador.
  - Nível 3: turbinas gigantes de acionamento direto, de 160 m de rotor, com baterias e o pavilhão de controle.

Uma turbina é feita de três peças soltas, encaixadas por sockets: a torre (socket Nacelle), a nacele (socket Rotor), que gira com o
vento, e o rotor. A torre traz a própria fundação: o centro do parque tem as turbinas dos sockets Turbine_*, e o jogo pode pôr outras
no terreno.

Eixos: +X é a frente. Na nacele, +X aponta para o vento. O pivô (0, 0, 0) do centro e da torre fica no chão.
"""

from dataclasses import dataclass

import layout
from hangar_params import DECK_Z, SKIRT_DEPTH, Bay, Rocket  # noqa: F401

D = DECK_Z
LEVELS = (1, 2, 3)
SOCKET_PREFIX = "View_"
FOOTPRINTS = {1: (-28.0, 26.0, -40.0, 40.0), 2: (-34.0, 58.0, -42.0, 42.0), 3: (-46.0, 86.0, -58.0, 58.0)}

# O que ocupa o chão: nome -> (primeiro nível, último nível, x0, x1, y0, y1)
SOLIDS = {
    "Turbina1a": (1, 1, -17.0, -11.0, -30.0, -24.0),
    "Turbina1b": (1, 1, -17.0, -11.0, -3.0, 3.0),
    "Turbina1c": (1, 1, -17.0, -11.0, 24.0, 30.0),
    "Conteiner": (1, 1, 6.0, 12.0, -8.0, -1.4),
    "Transformador1": (1, 1, 6.0, 9.5, -16.0, -12.5),
    "Pecas1": (1, 1, 3.0, 14.0, 10.0, 24.0),
    "Vaga": (1, 1, 17.0, 25.0, -6.0, 6.0),
    "Turbina2": (2, 2, -24.0, -4.0, -10.0, 10.0),
    "Pa2": (2, 2, 10.0, 17.0, -21.5, 21.5),
    "Controle2": (2, 2, 34.0, 46.0, -11.0, 11.0),
    "Trafo2": (2, 2, 28.0, 42.0, -37.0, -23.0),
    "Oficina2": (2, 2, 27.0, 46.0, 18.0, 36.0),
    "Turbina3": (3, 3, -32.0, -4.0, -14.0, 14.0),
    "Pa3": (3, 3, 12.0, 22.0, -41.0, 41.0),
    "Baterias3": (3, 3, 32.0, 62.0, 22.0, 56.0),
    "Trafo3": (3, 3, 30.0, 58.0, -56.0, -36.0),
    "Pavilhao3": (3, 3, 34.0, 60.0, -13.0, 13.0),
    "Monumento3": (3, 3, 66.0, 82.0, -50.0, -26.0),
    "Jardim3": (3, 3, 66.0, 84.0, 22.0, 56.0),
}


@dataclass
class Turbine:
    level: int
    hub: float              # altura do eixo do rotor sobre o pé da torre
    radius: float           # raio do rotor, do eixo à ponta da pá
    yaw_z: float            # altura do socket Nacelle, o rolamento de giro no alto da torre
    overhang: float         # do eixo da torre ao plano do rotor, em +X
    base: float             # raio (ou meia largura, na treliça) da torre no pé
    top: float              # idem, no alto
    chord: float            # corda máxima da pá
    root: float             # raio do pé da pá
    hub_r: float            # raio do cubo, onde a pá começa
    prebend: float          # a ponta da pá nasce curvada para o vento
    cone: float             # graus, idem
    power_kw: float
    low: float              # o ponto mais baixo da torre (a fundação)
    nacelle_low: float = 0.0  # até onde a nacele desce abaixo do rolamento: o anel do gerador, na frente da torre

    @property
    def tower(self):
        return f"SM_WindFarm_N{self.level}_Tower"

    @property
    def nacelle(self):
        return f"SM_WindFarm_N{self.level}_Nacelle"

    @property
    def rotor(self):
        return f"SM_WindFarm_N{self.level}_Rotor"

    def tower_radius(self, z):
        """Meia largura da torre na altura z; na treliça, a meia diagonal."""
        t = min(max(z / self.yaw_z, 0.0), 1.0)
        r = self.base + (self.top - self.base) * t
        return r * 1.4143 if self.level == 1 else r


TURBINES = {1: Turbine(1, 24.0, 5.5, 23.30, 1.10, 1.10, 0.24, 0.62, 0.13, 0.30, 0.0, 0.0, 30.0, -1.2),
            2: Turbine(2, 78.0, 41.0, 76.30, 4.30, 2.15, 1.25, 3.30, 0.95, 1.45, 0.8, 1.5, 2300.0, -2.5),
            3: Turbine(3, 118.0, 80.0, 115.20, 7.60, 3.70, 2.10, 5.60, 1.75, 2.80, 3.2, 2.5, 6800.0, -2.5, -0.75)}
SPOTS = {1: ((-14.0, -27.0), (-14.0, 0.0), (-14.0, 27.0)), 2: ((-14.0, 0.0),), 3: ((-18.0, 0.0),)}
MIN_SPACING = 3.0           # distância mínima entre turbinas, lado a lado ao vento, em diâmetros do rotor (7 na direção do vento)


def solid(name):
    return SOLIDS[name][2:]


def masts(level):
    return {1: [(16.0, 12.0, 12.0)], 2: [(22.0, -28.0, 22.0), (52.0, 26.0, 22.0)], 3: [(27.0, -40.0, 28.0), (27.0, 36.0, 28.0)]}[level]


def top_z(level):
    """O ponto mais alto do centro, sem as turbinas, que são peças soltas."""
    return max(m[2] for m in masts(level))


VIEWS = {1: (("Control", 13.0, -4.7, D + 1.8),), 2: (("Control", 47.0, 0.0, D + 2.0),), 3: (("Control", 61.5, 0.0, D + 2.2),)}


def bays(level):
    return [Bay(n, y, x, Rocket(n, 0.0, 0.0, z), 0.0) for n, x, y, z in VIEWS[level]]


def footprint(level):
    return FOOTPRINTS[level]


def asset(level):
    return f"SM_WindFarm_N{level}"


def logo_sockets(level):
    out = {f"Turbine_{k + 1}": ((x, y, D), "+X") for k, (x, y) in enumerate(SPOTS[level])}
    out["Logo_Controle"] = ({1: (12.12, -2.4, D + 2.0), 2: (47.2, 0.0, D + 4.7), 3: (61.2, 0.0, D + 5.9)}[level], "+X")
    return out


def check():
    layout.check("wind_params", SOLIDS, FOOTPRINTS, masts)
    for t in TURBINES.values():
        if t.hub - t.radius < 12.0:
            raise ValueError(f"wind_params: a pá do nível {t.level} passa a {t.hub - t.radius:.1f} m do chão")
        for x, y, top in masts(t.level):        # o rotor varre todas as direções em volta da torre
            for sx, sy in SPOTS[t.level]:
                if top > t.hub - t.radius - 2.0 and ((x - sx) ** 2 + (y - sy) ** 2) ** 0.5 < (t.radius ** 2 + t.overhang ** 2) ** 0.5 + 1.0:
                    raise ValueError(f"wind_params: a pá do nível {t.level} alcança um para-raios")
    s = SPOTS[1]
    if min(b[1] - a[1] for a, b in zip(s, s[1:])) < 2.4 * 2 * TURBINES[1].radius:
        raise ValueError("wind_params: turbinas do nível 1 juntas demais")


check()
