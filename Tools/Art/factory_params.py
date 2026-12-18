"""Medidas da fábrica, nos três níveis, em metros.

Fonte única para o gerador (build_factory.py) e para a verificação na Unreal (import_to_unreal.py).
Regras em docs/Arte/ContratoDeModelagem.md, seção Fábrica.

Cada nível é outra geração (factory_n1.py, factory_n2.py e factory_n3.py), sobre a mesma planta: as linhas, os portões e os sockets ficam no lugar.
  - Nível 1: a oficina, que monta estágios pequenos com peças compradas, e o pátio de contêineres.
  - Nível 2: mais a fábrica de tanques e estruturas, de duas naves sob um telhado em dente de serra,
    a torre de solda vertical, os gases de solda, os escritórios e o pátio de chapas nos fundos.
  - Nível 3: mais a linha de produção dos núcleos pesados, com as estações em sequência, a torre
    grande, o almoxarifado, a ligação coberta com a fábrica e o segundo pátio de chapas.
A matéria-prima entra pelos fundos (−X), e o estágio pronto sai pela frente (+X), deitado num berço
sobre trilhos, para o galpão de integração.

Eixos e pivô como no galpão de integração: +X é a frente, e (0, 0, 0) fica no chão do sítio, na linha
das fachadas dos portões. As estruturas (Hall, Bay, Block, Rocket) são as de hangar_params.py.
"""

from dataclasses import dataclass, field

import kestrel9_params as K
from hangar_params import DECK_Z, FRONT_APRON, SKIRT_DEPTH, Bay, Block, Hall, Rocket  # noqa: F401

# O que sai de cada linha: o estágio pronto, deitado no berço
SMALL_STAGE = Rocket("estágio pequeno", 12.5, 0.60, DECK_Z + 1.65)
STAGE1 = Rocket("1º estágio do Kestrel 9", K.STAGE1_LENGTH, K.RADIUS + K.MAX_PROTRUSION, DECK_Z + 3.20)
STAGE2 = Rocket("2º estágio do Kestrel 9", K.STAGE2_LENGTH, K.RADIUS + K.MAX_PROTRUSION, DECK_Z + 3.20)
HEAVY_CORE = Rocket("núcleo pesado", 60.0, 2.60, DECK_Z + 4.40)


@dataclass
class SawHall:
    """Galpão de naves paralelas sob um telhado em dente de serra: cada dente sobe de −X para +X e
    termina num vidro vertical virado para a frente. Cada nave é um Hall, com portão, ponte e baia."""
    name: str
    level: int
    x0: float
    x1: float
    y0: float
    y1: float
    eave: float                  # topo das paredes, o fundo das calhas entre os dentes
    tooth: float                 # comprimento de um dente, em X
    rise: float                  # altura do dente
    windows: tuple
    side_doors: tuple
    naves: list = field(default_factory=list)

    @property
    def frame(self):
        return self.tooth        # um pórtico por dente, sob a calha

    @property
    def ridge(self):
        return self.eave + self.rise

    @property
    def width(self):
        return self.y1 - self.y0

    @property
    def yc(self):
        return (self.y0 + self.y1) / 2


@dataclass
class Tower:
    """Torre de solda vertical: o tanque é empilhado em pé, anel por anel, atrás de um portão alto."""
    name: str
    level: int
    x0: float
    x1: float
    y0: float
    y1: float
    eave: float                  # topo das paredes
    door_w: float
    door_h: float
    tank_r: float
    tank_h: float
    frame: float = 8.0
    bays: tuple = ()

    @property
    def yc(self):
        return (self.y0 + self.y1) / 2

    @property
    def width(self):
        return self.y1 - self.y0


@dataclass
class Yard:
    """Pátio de matéria-prima: chapas e anéis sob um pórtico rolante, ou contêineres na oficina."""
    name: str
    level: int
    x0: float
    x1: float
    y0: float
    y1: float
    gantry: float = 0.0          # altura do pórtico (0: pátio de contêineres)
    radius: float = 0.0          # raio dos anéis guardados


def naves(prefix, level, x0, x1, y0, width, eave, door_w, door_h, crane_z, crane_x, frame, bays):
    return [Hall(f"{prefix}{b.name[-1]}", level, x0, x1, y0 + i * width, y0 + (i + 1) * width, eave, eave,
                 door_w, door_h, frame, bays=[b], crane_z=crane_z, crane_x=crane_x[i]) for i, b in enumerate(bays)]


# --- Nível 1: a oficina -----------------------------------------------------------------------------
WORKSHOP = Hall(
    "Oficina", 1, x0=-48.0, x1=0.0, y0=36.0, y1=60.0, eave=10.0, ridge=12.8,
    door_w=12.0, door_h=7.0, frame=6.0, bays=[Bay("1", 48.0, -5.0, SMALL_STAGE, gauge=2.4)],
    windows=(5.5, 7.2), side_doors=((-9.0, +1), (-12.0, -1), (-33.0, -1)))
WORKSHOP_BLOCK = Block("EscritorioOficina", 1, x0=-44.0, x1=-16.0, y0=60.0, y1=68.0, floors=1)
WORKSHOP_YARD = Yard("Conteineres", 1, x0=-72.0, x1=-50.0, y0=48.0, y1=68.0)   # ao lado dos escritórios do nível 2

# --- Nível 2: a fábrica de tanques ------------------------------------------------------------------
TANK_HALL = SawHall(
    "Tanques", 2, x0=-120.0, x1=0.0, y0=-30.0, y1=30.0, eave=18.5, tooth=10.0, rise=4.5,
    windows=(11.5, 14.0), side_doors=((-44.0, +1), (-40.0, -1), (-80.0, -1)),
    naves=naves("Tanques", 2, -120.0, 0.0, -30.0, 30.0, 18.5, 14.0, 10.0, 12.5, (-30.0, -58.0), 10.0,
                [Bay("2A", -15.0, -7.0, STAGE1, gauge=5.0), Bay("2B", 15.0, -7.0, STAGE2, gauge=5.0)]))
TANK_TOWER = Tower("TorreTanques", 2, x0=-30.0, x1=0.0, y0=-56.0, y1=-30.0, eave=46.0,
                   door_w=10.0, door_h=37.0, tank_r=K.RADIUS, tank_h=K.S1_INTERSTAGE_BOTTOM_Z - K.S1_SKIRT_TOP_Z)
TANK_BLOCK = Block("EscritorioTanques", 2, x0=-116.0, x1=-60.0, y0=30.0, y1=46.0, floors=3)
TANK_YARD = Yard("Chapas", 2, x0=-156.0, x1=-124.0, y0=-30.0, y1=30.0, gantry=14.0, radius=K.RADIUS)
GAS_FARM = dict(level=2, x0=-62.0, x1=-38.0, y0=-54.0, y1=-38.0)   # argônio, hélio e nitrogênio da solda

# --- Nível 3: a linha de produção -------------------------------------------------------------------
LINE_HALL = SawHall(
    "Linha", 3, x0=-180.0, x1=0.0, y0=-130.0, y1=-62.0, eave=24.0, tooth=12.0, rise=5.5,
    windows=(15.5, 18.5), side_doors=((-60.0, +1), (-60.0, -1), (-150.0, -1)),
    naves=naves("Linha", 3, -180.0, 0.0, -130.0, 34.0, 24.0, 17.0, 13.0, 17.5, (-84.0, -40.0), 12.0,
                [Bay("3A", -113.0, -8.0, HEAVY_CORE, gauge=7.0), Bay("3B", -79.0, -8.0, HEAVY_CORE, gauge=7.0)]))
LINE_TOWER = Tower("TorreLinha", 3, x0=-38.0, x1=0.0, y0=-164.0, y1=-130.0, eave=68.0,
                   door_w=13.0, door_h=56.0, tank_r=2.60, tank_h=48.0)
LINE_BLOCK = Block("EscritorioLinha", 3, x0=-140.0, x1=-66.0, y0=-148.0, y1=-130.0, floors=4)
LINE_YARD = Yard("ChapasLinha", 3, x0=-220.0, x1=-184.0, y0=-130.0, y1=-62.0, gantry=16.0, radius=2.60)
WAREHOUSE = Hall(                                                  # almoxarifado: o estoque que dá cadência à linha
    "Almoxarifado", 3, x0=-218.0, x1=-168.0, y0=20.0, y1=60.0, eave=10.0, ridge=13.5,
    door_w=10.0, door_h=6.0, frame=10.0, windows=(6.5, 8.0), side_doors=((-180.0, +1), (-205.0, -1)))
LINK = dict(level=3, x0=-112.0, x1=-92.0, y0=LINE_HALL.y1, y1=TANK_HALL.y0, height=10.0)
STACKS = dict(level=3, xs=(-150.0, -145.0, -127.0, -122.0), y=-96.0, top=38.0)   # exaustão da pintura

SAW_HALLS = (TANK_HALL, LINE_HALL)
TOWERS = (TANK_TOWER, LINE_TOWER)
BLOCKS = (WORKSHOP_BLOCK, TANK_BLOCK, LINE_BLOCK)
YARDS = (WORKSHOP_YARD, TANK_YARD, LINE_YARD)
LEVELS = (1, 2, 3)
SOCKET_PREFIX = "Line_"


def saw_halls(level):
    return [h for h in SAW_HALLS if h.level <= level]


def towers(level):
    return [t for t in TOWERS if t.level <= level]


def blocks(level):
    return [b for b in BLOCKS if b.level <= level]


def yards(level):
    return [y for y in YARDS if y.level <= level]


def door_halls(level):
    """Tudo o que tem portão e baia: a oficina e cada nave."""
    return [WORKSHOP] + [n for h in saw_halls(level) for n in h.naves]


def bays(level):
    return [b for h in door_halls(level) for b in h.bays]


def volumes(level):
    extra = [WAREHOUSE] if level >= WAREHOUSE.level else []
    return [WORKSHOP] + saw_halls(level) + towers(level) + blocks(level) + yards(level) + extra


def footprint(level):
    """Retângulo da laje, antes do talude: (x0, x1, y0, y1)."""
    v = volumes(level)
    return min(a.x0 for a in v) - 6.0, FRONT_APRON, min(a.y0 for a in v) - 6.0, max(a.y1 for a in v) + 6.0


PARAPET = 1.5                 # platibanda das torres
MAST = 4.0                    # o mastro da luz de obstáculo, acima da platibanda


def top_z(level):
    """O ponto mais alto: o mastro da torre ou, no nível 1, a antena do escritório."""
    t = towers(level)
    return max(a.eave for a in t) + PARAPET + MAST if t else 15.0


def asset(level):
    return f"SM_Factory_N{level}"


def logo_sockets(level):
    """Nome -> (posição, direção para onde o logotipo olha): na fachada, entre os portões e o beiral, e no
    alto das torres."""
    w = WORKSHOP
    out = {"Logo_Front_Oficina": ((w.x1 + 0.12, w.yc, w.door_h + (w.eave - w.door_h) / 2 + 1.0), "+X")}
    for h in saw_halls(level):
        door = h.naves[0].door_h
        out[f"Logo_Front_{h.name}"] = ((h.x1 + 0.12, h.yc, (door + 1.2 + h.eave) / 2), "+X")
    for t in towers(level):
        out[f"Logo_{t.name}"] = ((t.x1 + 0.12, t.yc, (t.door_h + 1.2 + t.eave - 3.2) / 2), "+X")
    return out


def check():
    """Nenhum prédio ou pátio ocupa o lugar de outro no nível 3, que contém todos; encostar pode."""
    solids = [(v.name, v.x0, v.x1, v.y0, v.y1) for v in volumes(3)]
    solids += [(n, d["x0"], d["x1"], d["y0"], d["y1"]) for n, d in (("Gases", GAS_FARM), ("Ligacao", LINK))]
    for i, (na, ax0, ax1, ay0, ay1) in enumerate(solids):
        for nb, bx0, bx1, by0, by1 in solids[i + 1:]:
            if min(ax1, bx1) - max(ax0, bx0) > 1e-6 and min(ay1, by1) - max(ay0, by0) > 1e-6:
                raise ValueError(f"factory_params: {na} e {nb} ocupam o mesmo lugar")


check()
