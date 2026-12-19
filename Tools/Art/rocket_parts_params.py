"""Medidas das peças de foguete que o jogador monta, por classe de diâmetro, em metros. Por enquanto, só a classe pequena (S).

Fonte única para o gerador (build_rocket_parts.py) e para a verificação na Unreal (import_to_unreal.py). Regras em
docs/Arte/ContratoDeModelagem.md, seção Peças de foguete.

O encaixe é por pontos definidos. Toda peça de pilha tem z = 0 no encaixe de baixo e o socket Top no de cima: montar é pôr a origem de
uma no Top da outra. Os motores vão nos sockets Engine_NN. Duas peças encaixam se têm o mesmo diâmetro.

A qualidade (Q1 a Q4) é a geração da peça, e segue o nível da fábrica: 1 libera Q1 e Q2; 2, também Q3; 3, também Q4.

Os números de desempenho e de massa são a proposta da arte para os dados do jogo (veja Pedidos no contrato). Foram conferidos com o
simulador do jogo: os quatro pré-definidos chegam a 200 km, de Alcântara, com pelo menos 60 m/s de sobra.
"""

import math
from dataclasses import dataclass, field

CLASS = "S"
DIAMETER = 1.20
R = DIAMETER / 2
PROTRUSION = 0.02           # a garra do mastro da plataforma de nível 1 fecha a 2 cm do casco
SEG = 96

# Limites da plataforma de nível 1 e do galpão pequeno (launchpad_levels_params.py, hangar_params.py)
MAX_HEIGHT = 20.0           # do plano dos bocais à ponta
REST = 1.20                 # o casco apoia a esta altura do plano dos bocais
ENGINE_CIRCLE = 0.58        # os bocais cabem neste raio

LENGTHS = {"Mount": 0.90, "MountVac": 0.35, "TankS": 1.50, "TankM": 3.00, "TankL": 6.00, "Interstage": 1.90, "Avionics": 0.40, "Fairing": 2.60}
GIMBAL_Z = 0.15             # no Mount
VAC_GIMBAL_Z = 0.10         # no MountVac
INTERSTAGE_WALL = 0.018
INTERSTAGE_FRAME = 0.028
DOME = 0.18                 # o domo do tanque, dentro do interestágio
FAIRING_WALL = 0.02
FAIRING_CYL = 0.95


@dataclass
class Engine:
    name: str
    exit_d: float
    length: float           # do gimbal à saída
    thrust_vac: float       # kN
    isp_vac: float
    isp_sl: float           # 0 = motor de vácuo
    mass: float             # kg


@dataclass
class Quality:
    q: int
    label: str
    factory: int            # nível da fábrica que a libera
    preset: str
    propellant: str
    engines: int
    engine: Engine
    vac: Engine
    tank_kg_m: float        # massa seca do tanque por metro
    prop_kg_m: float        # propelente por metro
    mount: float
    mount_vac: float
    interstage: float
    avionics: float
    fairing: float
    payload: float          # kg a 200 km, do simulador, com folga

    def asset(self, part):
        return f"SM_Part_{CLASS}_Q{self.q}_{part}"

    @property
    def assets(self):
        return [self.asset(p) for p in ("Engine", "EngineVac", *[k for k in LENGTHS if k != "Fairing"], "Fairing_A", "Fairing_B")]

    def engine_spots(self):
        """(x, y) dos motores do 1º estágio: o do meio e o anel."""
        if self.engines == 1:
            return [(0.0, 0.0)]
        n = self.engines - 1
        r = RING[self.q]
        return [(0.0, 0.0)] + [(r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n)) for k in range(n)]


RING = {2: 0.38, 3: 0.42, 4: 0.40}
QUALITIES = (
    Quality(1, "Básico", 1, "Sparrow 1", "querosene", 1, Engine("Kite-1", 0.80, 1.35, 208, 288, 252, 290), Engine("Kite-1 Vac", 0.80, 1.20, 24, 302, 0, 65), 55, 1077, 150, 30, 115, 40, 75, 120),
    Quality(2, "Padrão", 1, "Swallow 5", "querosene", 5, Engine("Shikra-1", 0.34, 0.88, 44, 303, 270, 58), Engine("Shikra-1 Vac", 0.90, 1.25, 25, 322, 0, 60), 50, 1077, 140, 25, 100, 35, 60, 280),
    Quality(3, "Avançado", 2, "Swift 9", "querosene", 9, Engine("Hobby-1", 0.26, 0.74, 25, 311, 283, 35), Engine("Hobby-1 Vac", 0.90, 1.30, 26, 338, 0, 52), 36, 1077, 105, 22, 76, 33, 45, 450),
    Quality(4, "De ponta", 3, "Martlet 7", "metano", 7, Engine("Besra-1", 0.30, 0.82, 29, 345, 312, 44), Engine("Besra-1 Vac", 0.90, 1.35, 26, 368, 0, 48), 36, 877, 100, 19, 68, 30, 40, 520),
)
# O pré-definido: a pilha de baixo para cima. Os quatro têm a mesma, cada um com as peças da sua qualidade
STACK = ("Mount", "TankL", "TankM", "Interstage", "MountVac", "TankM", "Avionics", "Fairing")


def stack_z():
    """Altura do encaixe de baixo de cada peça da pilha, a partir do casco."""
    out, z = [], 0.0
    for p in STACK:
        out.append((p, z))
        z += LENGTHS[p]
    return out, z


def dry_masses(q):
    """(1º estágio, 2º estágio) secos, em kg."""
    return (q.mount + q.engines * q.engine.mass + 9.0 * q.tank_kg_m + q.interstage, q.mount_vac + q.vac.mass + 3.0 * q.tank_kg_m + q.avionics)


def check():
    errors = []
    total = REST + stack_z()[1]
    if total > MAX_HEIGHT:
        errors.append(f"o pré-definido tem {total:.2f} m e não cabe no galpão")
    clear = R - INTERSTAGE_WALL - INTERSTAGE_FRAME
    for q in QUALITIES:
        e, spots = q.engine, q.engine_spots()
        if max(math.hypot(*s) for s in spots) + e.exit_d / 2 > ENGINE_CIRCLE:
            errors.append(f"{q.preset}: os motores não cabem na mesa da plataforma")
        if len(spots) > 1 and min(math.dist(a, b) for i, a in enumerate(spots) for b in spots[:i]) < e.exit_d + 0.02:
            errors.append(f"{q.preset}: os bocais se tocam")
        if GIMBAL_Z - e.length < -REST - 1e-9:
            errors.append(f"{q.preset}: o bocal passa do plano da plataforma")
        if q.vac.exit_d / 2 + q.vac.length * math.sin(math.radians(4)) > clear or LENGTHS["Interstage"] + VAC_GIMBAL_Z - q.vac.length < DOME + 0.25:
            errors.append(f"{q.preset}: o motor de vácuo não cabe no interestágio")
        m = sum(dry_masses(q)) + 12.0 * q.prop_kg_m + q.fairing + q.payload
        twr = q.engines * q.engine.thrust_vac * 1000 * q.engine.isp_sl / q.engine.isp_vac / (m * 9.80665)
        if twr < 1.2:
            errors.append(f"{q.preset}: empuxo/peso de {twr:.2f} na decolagem")
    if errors:
        raise ValueError("rocket_parts_params: " + "; ".join(errors))


check()
