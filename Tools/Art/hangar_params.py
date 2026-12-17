"""Medidas do galpão de integração, nos três níveis, em metros.

Fonte única para o gerador (build_hangar.py) e para a verificação na Unreal (import_to_unreal.py).
Regras em docs/Arte/ContratoDeModelagem.md, seção Galpão de integração.

O complexo cresce no mesmo terreno, sem demolir nada: cada nível é o anterior mais peças.
  - Nível 1: o galpão pequeno, uma baia para lançadores de uns 20 m (como o Electron).
  - Nível 2: mais o galpão principal, com duas baias para o Kestrel 9 (66,9 m) e ponte rolante,
    e o bloco de apoio nos fundos. O galpão pequeno continua, para os lançadores pequenos.
  - Nível 3: mais o galpão pesado, com uma baia larga para foguetes de núcleos laterais, a
    passarela coberta até o galpão principal e o bloco de apoio dele.
A montagem é horizontal: o foguete fica deitado num berço sobre trilhos e sai pelo portão,
com os motores na frente, para ser erguido na plataforma.

Eixos do modelo: +X é a frente, o lado dos portões e do pátio (onde os trilhos seguem para a
plataforma); +Y e +Z como nos outros modelos. O pivô (0, 0, 0) fica no chão do sítio, no meio da
linha das fachadas dos portões. O piso fica em z = 0,15 m, como o pátio da plataforma.
"""

from dataclasses import dataclass, field

import kestrel9_params as K

DECK_Z = 0.15                 # piso dos galpões e do pátio: 15 cm acima do chão do sítio
SKIRT_DEPTH = 3.0             # a laje desce 3 m em talude 1:1 em volta, para o terreno
SLAB_TILE = 6.0               # placas de concreto do pátio
FRONT_APRON = 45.0            # o pátio vai até x = 45 m na frente dos portões

# Telha trapezoidal (tipo TR40): passo de 25 cm, onda de 4 cm
SHEET_PITCH = 0.25
SHEET_DEPTH = 0.04
LINER_GAP = 0.20              # o forro de dentro fica 20 cm para dentro da telha


@dataclass
class Rocket:
    """O foguete de projeto de uma baia: comprimento, raio e altura do eixo sobre o piso."""
    name: str
    length: float
    radius: float
    axis_z: float                # altura do eixo acima de z = 0 (o chão do sítio)
    cores: int = 1               # núcleos lado a lado (os laterais do pesado)
    core_gap: float = 0.0        # vão entre os cascos de dois núcleos vizinhos

    @property
    def half_width(self):
        """Meia largura do conjunto de núcleos, do eixo do meio até a borda do casco de fora."""
        return max(abs(o) for o in self.core_offsets()) + self.radius

    def core_offsets(self):
        """Deslocamento em Y de cada núcleo, a partir do eixo do meio."""
        step = 2 * self.radius + self.core_gap
        return [(i - (self.cores - 1) / 2) * step for i in range(self.cores)]


SMALL = Rocket("pequeno", 20.0, 0.60, DECK_Z + 1.65)                       # classe Electron: 18 m, 1,2 m
MEDIUM = Rocket("Kestrel 9", K.STAGE1_LENGTH + K.STAGE2_LENGTH + K.FAIRING_LENGTH,
                K.RADIUS + K.MAX_PROTRUSION, DECK_Z + 3.20)                 # 66,9 m, casco + conduíte 1,93 m
HEAVY = Rocket("pesado", 110.0, 2.60, DECK_Z + 4.40, cores=3, core_gap=0.60)  # três núcleos de 5,2 m


@dataclass
class Bay:
    """Uma baia: o eixo do foguete corre em X, a partir do plano dos bocais (no `x` dado) para −X."""
    name: str                    # sufixo do socket: Bay_<name>
    y: float                     # eixo do meio, em Y
    x_engines: float             # x do plano de saída dos bocais (perto do portão)
    rocket: Rocket
    gauge: float                 # distância entre os trilhos


@dataclass
class Hall:
    """Um galpão de pórticos de aço com telhado de duas águas, o portão na fachada +X."""
    name: str
    level: int                   # nível em que ele aparece
    x0: float                    # fundos
    x1: float                    # fachada do portão
    y0: float
    y1: float
    eave: float                  # altura do beiral (topo da parede)
    ridge: float                 # altura da cumeeira
    door_w: float                # vão livre do portão
    door_h: float
    frame: float                 # espaçamento dos pórticos
    bays: list = field(default_factory=list)
    crane_z: float = 0.0         # topo do trilho da ponte rolante (0: sem ponte)
    crane_x: float = 0.0         # onde a ponte está parada
    windows: tuple = (0.0, 0.0)  # faixa de janelas altas nas laterais (z de baixo, z de cima)
    side_doors: tuple = ()       # portas de pessoal nas laterais: (x, lado ±1)

    @property
    def width(self):
        return self.y1 - self.y0

    @property
    def yc(self):
        return (self.y0 + self.y1) / 2


@dataclass
class Block:
    """Bloco de apoio de alvenaria e vidro: escritórios, oficinas e vestiários."""
    name: str
    level: int
    x0: float
    x1: float
    y0: float
    y1: float
    floors: int
    floor_h: float = 4.0


# --- Nível 1: o galpão pequeno ---------------------------------------------------------------------
SMALL_HALL = Hall(
    "Pequeno", 1, x0=-42.0, x1=0.0, y0=28.0, y1=50.0, eave=11.0, ridge=13.5,
    door_w=12.0, door_h=9.0, frame=6.0,
    bays=[Bay("1", 39.0, -6.0, SMALL, gauge=2.4)],
    windows=(5.5, 7.5), side_doors=((-10.0, +1), (-30.0, +1)))
SMALL_BLOCK = Block("ApoioPequeno", 1, x0=-38.0, x1=-14.0, y0=50.0, y1=58.0, floors=1)

# --- Nível 2: o galpão principal ------------------------------------------------------------------
MAIN_HALL = Hall(
    "Principal", 2, x0=-96.0, x1=0.0, y0=-22.0, y1=22.0, eave=20.0, ridge=24.5,
    door_w=32.0, door_h=16.0, frame=8.0,
    bays=[Bay("2A", -9.0, -8.0, MEDIUM, gauge=5.0), Bay("2B", 9.0, -8.0, MEDIUM, gauge=5.0)],
    crane_z=16.5, crane_x=-48.0, windows=(12.0, 14.5),
    side_doors=((-20.0, -1), (-52.0, -1), (-36.0, +1), (-76.0, +1)))
MAIN_BLOCK = Block("ApoioPrincipal", 2, x0=-112.0, x1=-96.0, y0=-22.0, y1=22.0, floors=2)

# --- Nível 3: o galpão pesado ---------------------------------------------------------------------
HEAVY_HALL = Hall(
    "Pesado", 3, x0=-150.0, x1=0.0, y0=-86.0, y1=-32.0, eave=30.0, ridge=36.0,
    door_w=40.0, door_h=24.0, frame=10.0,
    bays=[Bay("3", -59.0, -10.0, HEAVY, gauge=12.0)],
    crane_z=25.5, crane_x=-70.0, windows=(19.0, 22.0),
    side_doors=((-30.0, -1), (-80.0, -1), (-120.0, -1)))
HEAVY_BLOCK = Block("ApoioPesado", 3, x0=-168.0, x1=-150.0, y0=-86.0, y1=-32.0, floors=3)
# passarela coberta entre o galpão pesado e o principal, no meio do comprimento do principal
WALKWAY = dict(level=3, x=-60.0, width=4.0, y0=HEAVY_HALL.y1, y1=MAIN_HALL.y0, z=6.0)

HALLS = (SMALL_HALL, MAIN_HALL, HEAVY_HALL)
BLOCKS = (SMALL_BLOCK, MAIN_BLOCK, HEAVY_BLOCK)
LEVELS = (1, 2, 3)

# portas de correr do portão: quatro folhas, duas de cada lado, estacionadas em frente à parede
DOOR_LEAVES = 2               # por lado
DOOR_LEAF_GAP = 0.55          # distância em X entre as folhas empilhadas
DOOR_RAIL_DEPTH = 1.4         # a viga do portão avança até aqui na frente da fachada


# Cada nível é outra geração (docs/Arte/ContratoDeModelagem.md, "Galpão de integração"): as baias, os portões e as lajes são os mesmos, e o que
# muda é o que está em volta. No nível 1, o galpão pequeno é uma tenda; no 2, galpões de aço; no 3, cascas brancas, com estas alturas.
N3_HEIGHT = {"Pequeno": 15.0, "Principal": 26.0, "Pesado": 38.0}
TOP = {1: 16.0, 2: 27.5, 3: 41.0}       # o ponto mais alto de cada nível: a antena da tenda e os para-raios


def top_z(level):
    return TOP[level]


def halls(level):
    return [h for h in HALLS if h.level <= level]


def blocks(level):
    return [b for b in BLOCKS if b.level <= level]


def bays(level):
    return [b for h in halls(level) for b in h.bays]


def footprint(level):
    """Retângulo da laje (o pátio de concreto em volta de tudo), antes do talude: (x0, x1, y0, y1)."""
    xs = [h.x0 for h in halls(level)] + [b.x0 for b in blocks(level)]
    ys0 = [h.y0 for h in halls(level)] + [b.y0 for b in blocks(level)]
    ys1 = [h.y1 for h in halls(level)] + [b.y1 for b in blocks(level)]
    return min(xs) - 6.0, FRONT_APRON, min(ys0) - 6.0, max(ys1) + 6.0


def asset(level):
    return f"SM_IntegrationHangar_N{level}"


def logo_sockets(level):
    """Nome -> (posição, direção para onde o logotipo olha). Na fachada, acima do portão; no telhado,
    na água sul (−Y) de cada galpão, deitado sobre a telha."""
    out = {}
    for h in halls(level):
        top = h.door_h + (h.eave - h.door_h) / 2 + 1.0
        out[f"Logo_Front_{h.name}"] = ((h.x1 + 0.12, h.yc, top), "+X")
        if h.level >= 2:
            # meio da água −Y, logo acima do telhado; no nível 3, sobre a casca
            t = 0.5
            y = h.y0 + (h.yc - h.y0) * t
            z = h.eave + (h.ridge - h.eave) * t + 0.15
            if level == 3:
                u = 0.5 ** (1 / 0.4)        # o expoente da seção da casca, em hangar_n3.py
                z = DECK_Z + (N3_HEIGHT[h.name] - DECK_Z) * (1 - u) ** 0.4 + 0.15
            out[f"Logo_Roof_{h.name}"] = (((h.x0 + h.x1) / 2, y, z), "+Z")
    return out
