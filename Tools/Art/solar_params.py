"""Medidas da fazenda solar, nos três níveis, em metros.

Fonte única para o gerador (build_solar.py) e para a verificação na Unreal (import_to_unreal.py).
Regras em docs/Arte/ContratoDeModelagem.md, seção Fazenda solar.

A fazenda cresce como numa cidade de simulação: o centro é um prédio, e os campos de placas são módulos que o jogador compra e encaixa.
  - Centro (asset(nível)): a sala de controle, os inversores, o transformador e, no nível 3, as baterias e o jardim das flores.
  - Campos (FIELDS): um módulo por modelo. O nível do centro libera os modelos até ele; no 3, todos.
      N1: mesas fixas de placas policristalinas sobre a grama.
      N2: fileiras que seguem o Sol de leste a oeste.
      N3: fileiras duplas de placas de dupla face sobre pedra branca, com robôs de limpeza.
      Flor: duas flores solares num jardim.
  - Cerca (FENCE_ASSET): trechos de 2 m, para contornar o conjunto, qualquer que seja o formato.

Os campos encostam na borda de trás do centro (x = x0 da laje, o socket Fields), que é a mesma linha nos três níveis: subir de nível
cresce para a frente e para os lados, e não mexe nos campos.

As fileiras e as flores são peças soltas, presas aos sockets Tracker_* e Flower_*: o jogo as gira com o Sol.

Eixos: +X é a frente, o lado da entrada. O tubo das fileiras corre em Y, e por isso o modelo posto sem giro (X para leste, Y para
sul) já acompanha o Sol de leste a oeste. O pivô (0, 0, 0) fica no chão do sítio; nos campos, no meio do módulo.
"""

import math
from dataclasses import dataclass

import layout
from hangar_params import DECK_Z, SKIRT_DEPTH, Bay, Rocket  # noqa: F401

D = DECK_Z
LEVELS = (1, 2, 3)
SOCKET_PREFIX = "View_"
FOOTPRINTS = {1: (2.0, 26.0, -22.0, 22.0), 2: (20.0, 56.0, -44.0, 44.0), 3: (0.0, 76.0, -66.0, 66.0)}

# O que ocupa o chão: nome -> (primeiro nível, último nível, x0, x1, y0, y1)
SOLIDS = {
    "Conteiner": (1, 1, 8.5, 14.5, -14.0, -7.4),
    "Transformador1": (1, 1, 8.5, 12.0, -20.5, -17.0),
    "Caixotes": (1, 1, 7.0, 14.0, 8.0, 20.0),
    "Vaga": (1, 1, 17.0, 25.0, -6.0, 6.0),
    "Controle2": (2, 2, 34.0, 46.0, -11.0, 11.0),
    "Inversores2": (2, 2, 27.0, 44.0, 15.0, 37.0),
    "Trafo2": (2, 2, 28.0, 42.0, -37.0, -23.0),
    "Baterias3": (3, 3, 6.0, 36.0, 24.0, 60.0),
    "Trafo3": (3, 3, 8.0, 34.0, -60.0, -40.0),
    "Flores3": (3, 3, 44.0, 74.0, -60.0, -26.0),
    "Pavilhao3": (3, 3, 26.0, 52.0, -13.0, 13.0),
    "Jardim3": (3, 3, 44.0, 74.0, 26.0, 60.0),
}


@dataclass
class Tracker:
    """Uma fileira móvel: o tubo em Y, com o pivô no meio dele. O giro é em torno de Y, de −swing a +swing graus."""
    asset: str
    along: int          # placas ao longo do tubo
    across: int         # placas na largura
    module: tuple       # placa: largura (em Y) e comprimento (em X)
    gap: float          # vão do motor, no meio
    axis: float         # altura do tubo sobre o piso
    swing: float

    @property
    def length(self):
        return self.along * (self.module[0] + 0.02) + self.gap

    @property
    def chord(self):
        return self.across * self.module[1] + (self.across - 1) * 0.12


TRACKERS = {2: Tracker("SM_SolarFarm_N2_Tracker", 26, 1, (1.134, 2.278), 0.60, 1.65, 55.0),
            3: Tracker("SM_SolarFarm_N3_Tracker", 30, 2, (1.134, 2.278), 0.80, 2.70, 60.0)}
FLOWER_ASSET = "SM_SolarFarm_N3_Flower"
FLOWER_R = 5.2              # raio da flor aberta
FLOWER_AXIS = 6.4           # altura do eixo sobre o piso
FLOWER_SWING = 70.0         # inclinação máxima, a partir do zênite
FLOWERS = ((52.0, -50.0), (66.0, -43.0), (52.0, -34.0))

# Nível 1: as mesas fixas, inclinadas para −Y (o lado do equador num sítio do hemisfério sul)
TABLE_TILT = 12.0
TABLE_MODULE = (0.992, 1.65)
TABLE_N = 13                # placas na largura; duas na altura

FENCE_ASSET = "SM_SolarFarm_Fence"
FENCE_STEP = 2.0            # todo lado de campo e de centro é múltiplo disto


@dataclass
class Field:
    """Um módulo de campo: a laje de size[0] (X) por size[1] (Y), centrada no pivô, e onde ficam as mesas, as fileiras ou as flores."""
    asset: str
    level: int              # o nível do centro que o libera
    size: tuple
    spots: tuple            # (x, y) de cada mesa, fileira ou flor
    kind: str               # table, tracker ou flower
    kw: float               # potência de pico estimada

    @property
    def sockets(self):
        if self.kind == "table":
            return {}
        z = D + (FLOWER_AXIS if self.kind == "flower" else TRACKERS[self.level].axis)
        return {f"{self.kind.title()}_{k + 1}": (x, y, z) for k, (x, y) in enumerate(self.spots)}


def tracker_kw(level, watts):
    t = TRACKERS[level]
    return t.along * t.across * t.module[0] * t.module[1] * watts / 1000


# A potência é uma estimativa pela área de placas: 160, 200 e 225 W por m²; a flor tem uns 60 m² de placas
FIELDS = (
    Field("SM_SolarFarm_N1_Field", 1, (16.0, 22.0), ((0.0, -5.5), (0.0, 5.5)), "table", 4 * TABLE_N * TABLE_MODULE[0] * TABLE_MODULE[1] * 0.160),
    Field("SM_SolarFarm_N2_Field", 2, (24.0, 44.0), tuple((x, 2.2) for x in (-9.0, -3.0, 3.0, 9.0)), "tracker", 4 * tracker_kw(2, 200)),
    Field("SM_SolarFarm_N3_Field", 3, (20.0, 44.0), ((-5.0, 0.0), (5.0, 0.0)), "tracker", 2 * tracker_kw(3, 225)),
    Field("SM_SolarFarm_N3_FlowerField", 3, (16.0, 22.0), ((-2.6, -5.5), (2.6, 5.5)), "flower", 2 * 60 * 0.225),
)
FIELD_ROAD = 3.0            # no campo do nível 2, a meia pista na borda −Y: dois módulos, um girado 180°, formam a via


def solid(name):
    return SOLIDS[name][2:]


def masts(level):
    """Para-raios: x, y e altura da ponta."""
    return {1: [(6.0, 0.0, 12.0)], 2: [(25.0, -14.0, 22.0), (25.0, 14.0, 22.0)], 3: [(3.0, -20.0, 28.0), (3.0, 20.0, 28.0)]}[level]


def top_z(level):
    return max(m[2] for m in masts(level))


VIEWS = {1: (("Control", 15.4, -10.7, D + 1.8),), 2: (("Control", 47.0, 0.0, D + 2.0),), 3: (("Control", 53.5, 0.0, D + 2.2),)}


def bays(level):
    return [Bay(n, y, x, Rocket(n, 0.0, 0.0, z), 0.0) for n, x, y, z in VIEWS[level]]


def footprint(level):
    return FOOTPRINTS[level]


def asset(level):
    return f"SM_SolarFarm_N{level}"


def logo_sockets(level):
    """O logotipo, as flores do jardim e o socket Fields: o meio da borda de trás, onde os campos encostam."""
    x0 = FOOTPRINTS[level][0]
    out = {"Fields": ((x0, 0.0, D), "+X")}
    if level == 3:
        out.update({f"Flower_{k + 1}": ((x, y, D + FLOWER_AXIS), "+X") for k, (x, y) in enumerate(FLOWERS)})
    out["Logo_Controle"] = ({1: (14.62, -8.4, D + 2.0), 2: (47.2, 0.0, D + 4.7), 3: (53.2, 0.0, D + 5.9)}[level], "+X")
    return out


def check():
    layout.check("solar_params", SOLIDS, FOOTPRINTS, masts)
    for level, t in TRACKERS.items():
        low = t.axis - t.chord / 2 * math.sin(math.radians(t.swing))
        if low < 0.45:
            raise ValueError(f"solar_params: a fileira do nível {level} desce a {low:.2f} m do piso no fim do curso")
    for a, b in ((1, 2), (2, 3)):               # cada centro cabe no seguinte, a partir da borda dos campos
        fa, fb = FOOTPRINTS[a], FOOTPRINTS[b]
        if fa[1] - fa[0] > fb[1] - fb[0] or fa[2] < fb[2] or fa[3] > fb[3]:
            raise ValueError(f"solar_params: o centro do nível {a} não cabe no do nível {b}")
    sides = [v for f in FOOTPRINTS.values() for v in (f[1] - f[0], f[3] - f[2])] + [v for f in FIELDS for v in f.size]
    if any(abs(v / FENCE_STEP - round(v / FENCE_STEP)) > 1e-6 for v in sides):
        raise ValueError("solar_params: um lado não é múltiplo do trecho de cerca")
    for f in FIELDS:                            # as peças cabem no módulo e não tocam as do módulo vizinho
        t = TRACKERS.get(f.level)
        hx, hy = {"table": (TABLE_N * (TABLE_MODULE[0] + 0.02) / 2, TABLE_MODULE[1] + 0.1), "flower": (FLOWER_R, FLOWER_R), "tracker": (t.chord / 2, t.length / 2) if t else (0, 0)}[f.kind]
        for x, y in f.spots:
            if abs(x) + hx > f.size[0] / 2 or abs(y) + hy > f.size[1] / 2:
                raise ValueError(f"solar_params: {f.asset} não cabe no módulo")
        near = [(xa - xb + i * f.size[0], ya - yb + j * f.size[1]) for xa, ya in f.spots for xb, yb in f.spots for i in (0, 1) for j in (-1, 0, 1)]
        for dx, dy in near:
            if (dx or dy) and (math.hypot(dx, dy) < 2 * FLOWER_R + 0.5 if f.kind == "flower" else abs(dx) < 2 * hx and abs(dy) < 2 * hy):
                raise ValueError(f"solar_params: {f.asset} não encaixa noutro igual")
    if FLOWER_AXIS - FLOWER_R * math.sin(math.radians(FLOWER_SWING)) < 1.0:
        raise ValueError("solar_params: a flor solar encosta no chão")
    for i, (xa, ya) in enumerate(FLOWERS):
        for xb, yb in FLOWERS[i + 1:]:
            if math.hypot(xa - xb, ya - yb) < 2 * FLOWER_R + 1.0:
                raise ValueError("solar_params: flores solares se tocam")


check()
