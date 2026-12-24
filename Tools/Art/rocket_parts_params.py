"""Medidas das peças de foguete que o jogador monta, por classe de diâmetro, em metros: a pequena (S, 1,2 m), a média (M, 3,66 m) e a
pesada (H, 5,2 m).

Fonte única para os geradores (build_rocket_parts.py, _medium.py e _heavy.py) e para a verificação na Unreal (import_to_unreal.py).
Regras em docs/Arte/ContratoDeModelagem.md, seção Peças de foguete.

O encaixe é por pontos definidos. Toda peça de pilha tem z = 0 no encaixe de baixo e o socket Top no de cima: montar é pôr a origem de
uma no Top da outra. Os motores vão nos sockets Engine_NN. Duas peças encaixam se têm o mesmo diâmetro; o adaptador liga dois.

Na classe pesada há também o encaixe lateral: os sockets Side_A (+Y) e Side_B (−Y) da seção de motores e do interestágio recebem um
suporte (SideLink), que prende um núcleo lateral inteiro, terminado numa ponta (SideNose) no lugar do interestágio.

A qualidade (Q1 a Q4) é a geração da peça, e segue o nível da fábrica: 1 libera Q1 e Q2; 2, também Q3; 3, também Q4.

Os números de desempenho e de massa são a proposta da arte para os dados do jogo (veja Pedidos no contrato), conferidos com o simulador
do jogo. Na classe média, as peças Q2 somadas dão o Kestrel 9 de ReferenceVehicles.h: aqui, os dados mandam.
"""

import math
from dataclasses import dataclass, field

import hangar_params as H
import kestrel9_params as K

SEG = 96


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
    ring: float             # raio do anel de motores, ou ((quantos, raio), ...) se houver mais de um
    engine: Engine
    vac: Engine
    tanks: dict             # tanque -> (massa seca, propelente), em kg
    mount: float
    mount_vac: float
    interstage: float
    avionics: float
    fairing: float
    payload: float          # kg a 200 km, do simulador, com folga
    side_nose: float = 0.0  # kg da ponta do núcleo lateral
    payload3: float = 0.0   # kg a 200 km com os dois núcleos laterais, de um equivalente em série no simulador
    letter: str = ""        # a classe, preenchida por ela

    def asset(self, part):
        return f"SM_Part_{self.letter}_Q{self.q}_{part}"

    def engine_spots(self):
        """(x, y) dos motores do 1º estágio: o do meio e o anel."""
        rings = self.ring if isinstance(self.ring, tuple) else ((self.engines - 1, self.ring),)
        return [(0.0, 0.0)] + [(r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n)) for n, r in rings for k in range(n)]


@dataclass
class RocketClass:
    letter: str
    name: str
    folder: str
    diameter: float
    protrusion: float       # saliência máxima, por causa das garras e dos braços da plataforma
    max_height: float       # do plano dos bocais à ponta
    rest: float             # o casco apoia a esta altura do plano dos bocais
    engine_circle: float    # os bocais cabem neste raio
    lengths: dict
    gimbal_z: float         # no Mount
    vac_gimbal_z: float     # no MountVac
    interstage_wall: float
    interstage_frame: float
    dome: float             # o domo do tanque, dentro do interestágio
    gimbal_tilt: float      # graus que o motor de vácuo pode estar girado dentro do interestágio
    fairing_wall: float
    fairing_cyl: float
    stack1: tuple           # os tanques de cada estágio do pré-definido
    stack2: tuple
    qualities: tuple
    adapters: dict = field(default_factory=dict)    # asset -> (classe de cima, comprimento, massa)
    side: dict = field(default_factory=dict)        # peça -> altura do encaixe lateral nela
    core_gap: float = 0.0   # vão entre os cascos de dois núcleos
    link: str = ""          # o suporte entre dois núcleos
    link_mass: float = 0.0

    def __post_init__(self):
        for q in self.qualities:
            q.letter = self.letter

    @property
    def radius(self):
        return self.diameter / 2

    @property
    def stack(self):
        """O pré-definido, de baixo para cima. Os quatro têm a mesma pilha, cada um com as peças da sua qualidade."""
        return ("Mount", *self.stack1, "Interstage", "MountVac", *self.stack2, "Avionics", "Fairing")

    def part_names(self):
        return ["Engine", "EngineVac", *[k for k in self.lengths if k != "Fairing"], "Fairing_A", "Fairing_B"]

    def assets(self, q):
        return [q.asset(p) for p in self.part_names()]

    @property
    def side_stack(self):
        """Um núcleo lateral: o 1º estágio com a ponta no lugar do interestágio."""
        return ("Mount", *self.stack1, "SideNose")

    def side_mass(self, q):
        """(seca, propelente) de um núcleo lateral, sem os suportes, em kg."""
        return q.mount + q.engines * q.engine.mass + sum(q.tanks[t][0] for t in self.stack1) + q.side_nose, self.propellant(q)[0]

    def stack_z(self):
        """A altura do encaixe de baixo de cada peça da pilha, a partir do casco, e a altura total."""
        out, z = [], 0.0
        for p in self.stack:
            out.append((p, z))
            z += self.lengths[p]
        return out, z

    def dry_masses(self, q):
        """(1º estágio, 2º estágio) secos, em kg."""
        return (q.mount + q.engines * q.engine.mass + sum(q.tanks[t][0] for t in self.stack1) + q.interstage,
                q.mount_vac + q.vac.mass + sum(q.tanks[t][0] for t in self.stack2) + q.avionics)

    def propellant(self, q):
        return sum(q.tanks[t][1] for t in self.stack1), sum(q.tanks[t][1] for t in self.stack2)

    @property
    def scale(self):
        """O tamanho das peças da biblioteca (rocket_props.py) nesta classe: elas foram feitas para a média, e na pequena só cabem 2 cm de saliência."""
        return {"S": 0.18, "M": 1.0, "H": 1.25}[self.letter]

    def hull_sockets(self, part):
        """Os respiros dos tanques e os jatos de manobra dos computadores: nome -> (posição, yaw em graus)."""
        k, s, out = self.radius / 0.6, self.scale, {}
        if part.startswith("Tank"):
            spots = [(f"Vent_{n + 1}", a, self.lengths[part] - 0.155 * k, 0.040, 0.17) for n, a in enumerate((140.0, 220.0))]
        elif part == "Avionics":
            spots = [(f"Rcs_{n + 1}", a, self.lengths[part] * 0.5, 0.070, 0.0) for n, a in enumerate((45.0, 135.0, 225.0, 315.0))]
        else:
            return out
        for name, a, z, off, drop in spots:
            r = self.radius + off * s
            out[name] = ((r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), z - drop * s), a)
        return out

    def check(self):
        errors = []
        total = self.rest + self.stack_z()[1]
        if total > self.max_height + 1e-9:
            errors.append(f"o pré-definido tem {total:.2f} m e não cabe nos prédios")
        clear = self.radius - self.interstage_wall - self.interstage_frame
        if self.side:                           # o suporte de cima liga o interestágio à ponta: os dois encaixes na mesma altura
            top = self.lengths["Mount"] + sum(self.lengths[t] for t in self.stack1)
            if self.side["Interstage"] != self.side["SideNose"] or self.lengths["SideNose"] > self.lengths["Interstage"]:
                errors.append(f"o núcleo lateral não casa com o central em {top:.1f} m")
        for q in self.qualities:
            if len(q.engine_spots()) != q.engines:
                errors.append(f"{q.preset}: {len(q.engine_spots())} lugares para {q.engines} motores")
            e, spots = q.engine, q.engine_spots()
            if max(math.hypot(*s) for s in spots) + e.exit_d / 2 > self.engine_circle + 1e-9:
                errors.append(f"{q.preset}: os motores não cabem na mesa da plataforma")
            if len(spots) > 1 and min(math.dist(a, b) for i, a in enumerate(spots) for b in spots[:i]) < e.exit_d * 1.03:
                errors.append(f"{q.preset}: os bocais se tocam")
            if self.gimbal_z - e.length < -self.rest - 1e-9:
                errors.append(f"{q.preset}: o bocal passa do plano da plataforma")
            tilt = math.sin(math.radians(self.gimbal_tilt))
            if q.vac.exit_d / 2 + q.vac.length * tilt > clear or self.lengths["Interstage"] + self.vac_gimbal_z - q.vac.length < self.dome + 0.25:
                errors.append(f"{q.preset}: o motor de vácuo não cabe no interestágio")
            m = sum(self.dry_masses(q)) + sum(self.propellant(q)) + q.fairing + q.payload
            twr = q.engines * q.engine.thrust_vac * 1000 * q.engine.isp_sl / q.engine.isp_vac / (m * 9.80665)
            if twr < 1.2:
                errors.append(f"{q.preset}: empuxo/peso de {twr:.2f} na decolagem")
        if errors:
            raise ValueError("rocket_parts_params: " + "; ".join(errors))


def per_metre(lengths, dry, prop):
    """Tanques com massa e propelente proporcionais ao comprimento."""
    return {k: (v * dry, v * prop) for k, v in lengths.items() if k.startswith("Tank")}


# --- Classe pequena: os limites são os da plataforma de nível 1 e do galpão pequeno -------------------------------------------------------------
_S = {"Mount": 0.90, "MountVac": 0.35, "TankS": 1.50, "TankM": 3.00, "TankL": 6.00, "Interstage": 1.90, "Avionics": 0.40, "Fairing": 2.60}
SMALL = RocketClass(
    "S", "pequena", "Small", 1.20, 0.02, 20.0, 1.20, 0.58, _S, 0.15, 0.10, 0.018, 0.028, 0.18, 4.0, 0.02, 0.95, ("TankL", "TankM"), ("TankM",), (
        Quality(1, "Básico", 1, "Swift 1", "querosene", 1, 0.0, Engine("Kite-1", 0.80, 1.35, 208, 288, 252, 290), Engine("Kite-1 Vac", 0.80, 1.20, 24, 302, 0, 65), per_metre(_S, 55, 1077), 150, 30, 115, 40, 75, 120),
        Quality(2, "Padrão", 1, "Swift 5", "querosene", 5, 0.38, Engine("Shikra-1", 0.34, 0.88, 44, 303, 270, 58), Engine("Shikra-1 Vac", 0.90, 1.25, 25, 322, 0, 60), per_metre(_S, 50, 1077), 140, 25, 100, 35, 60, 280),
        Quality(3, "Avançado", 2, "Swift 9", "querosene", 9, 0.42, Engine("Hobby-1", 0.26, 0.74, 25, 311, 283, 35), Engine("Hobby-1 Vac", 0.90, 1.30, 26, 338, 0, 52), per_metre(_S, 36, 1077), 105, 22, 76, 33, 45, 450),
        Quality(4, "De ponta", 3, "Swift 7M", "metano", 7, 0.40, Engine("Besra-1", 0.30, 0.82, 29, 345, 312, 44), Engine("Besra-1 Vac", 0.90, 1.35, 26, 368, 0, 48), per_metre(_S, 36, 877), 100, 19, 68, 30, 40, 520)))

# --- Classe média: as medidas do Kestrel 9 (kestrel9_params.py), repartidas em peças -----------------------------------------------------------------
_M = {"Mount": 2.60, "MountVac": 1.10, "TankS": 3.30, "TankM": 6.70, "TankL": 11.60, "TankUpper": 10.30, "Interstage": K.INTERSTAGE_HEIGHT, "Avionics": 1.20, "Fairing": K.FAIRING_LENGTH}


def _tanks(dry, prop, upper):
    """Os tanques médios a partir dos do Kestrel 9: frações da massa seca e do propelente. O do 2º estágio é outra peça, mais leve."""
    base = {"TankS": (1775, 43700), "TankM": (3600, 88700), "TankL": (6235, 153500)}
    return {**{k: (round(a * dry), round(b * prop)) for k, (a, b) in base.items()}, "TankUpper": upper}


MEDIUM = RocketClass(
    "M", "média", "Medium", K.DIAMETER, K.MAX_PROTRUSION, K.STAGE1_LENGTH + K.STAGE2_LENGTH + K.FAIRING_LENGTH, K.S1_HEATSHIELD_Z, 1.76, _M,
    K.S1_GIMBAL_Z - K.S1_HEATSHIELD_Z, 0.0, K.S1_INTERSTAGE_WALL, K.S1_INTERSTAGE_FRAME_DEPTH, K.S1_TOP_DOME_RISE, 0.5, K.FAIRING_WALL, K.FAIRING_CYL_HEIGHT,
    ("TankL", "TankL", "TankM"), ("TankUpper",), (
        Quality(1, "Básico", 1, "Kestrel 5", "querosene", 5, 1.20, Engine("Buteo-1", 1.10, 2.50, 1560, 292, 258, 1150), Engine("Buteo-1 Vac", 2.60, 4.60, 820, 312, 0, 900), _tanks(1.15, 1.0, (2650, 92670)), 4420, 420, 2250, 930, 2300, 14500),
        Quality(2, "Padrão", 1, "Kestrel 9", "querosene", 9, K.S1_RING_RADIUS, Engine("Harrier-1", 0.86, 2.50, 914, 311, 282, 470), Engine("Harrier-1 Vac", 3.20, 5.50, 981, 348, 0, 550), _tanks(1.0, 1.0, (2200, 92670)), 3400, 350, 1900, 800, 1900, 24000),
        Quality(3, "Avançado", 2, "Kestrel 7", "querosene", 7, 1.24, Engine("Harrier-2", 1.00, 2.50, 1260, 334, 307, 620), Engine("Harrier-2 Vac", 3.20, 5.50, 1000, 358, 0, 520), _tanks(0.74, 1.0, (1580, 92670)), 2750, 280, 1418, 620, 1500, 31500),
        Quality(4, "De ponta", 3, "Kestrel 9M", "metano", 9, K.S1_RING_RADIUS, Engine("Osprey-1", 0.86, 2.50, 940, 355, 330, 450), Engine("Osprey-1 Vac", 3.20, 5.50, 980, 380, 0, 500), _tanks(0.69, 0.88, (1460, 81500)), 2750, 250, 1312, 540, 1350, 34000)),
    adapters={"SM_Part_M_Adapter_S": ("S", 2.40, 260)})

# --- Classe pesada: os limites são os da plataforma de nível 3 e do galpão pesado (hangar_params.HEAVY) -----------------------------------------------
_H = {"Mount": 4.00, "MountVac": 1.60, "TankS": 6.00, "TankM": 12.00, "TankL": 17.00, "TankUpper": 20.70, "Interstage": 9.00, "Avionics": 1.70, "Fairing": 24.00, "SideNose": 6.00}


def _heavy_tanks(dry, prop, upper):
    base = {"TankS": (6930, 160300), "TankM": (13870, 320600), "TankL": (19640, 454200)}
    return {**{k: (round(a * dry), round(b * prop)) for k, (a, b) in base.items()}, "TankUpper": upper}


HEAVY = RocketClass(
    "H", "pesada", "Heavy", 2 * H.HEAVY.radius, 0.15, H.HEAVY.length, 3.00, 2.55, _H, 0.40, 0.40, 0.05, 0.12, 0.50, 1.0, 0.07, 13.0,
    ("TankL", "TankL", "TankM"), ("TankUpper",), (
        Quality(1, "Básico", 1, "Harpia 5", "querosene", 5, 1.70, Engine("Talon-1", 1.64, 3.40, 5100, 295, 262, 3300), Engine("Talon-1 Vac", 3.60, 6.00, 2500, 315, 0, 2200), _heavy_tanks(1.15, 1.0, (10000, 288000)), 10800, 1050, 6100, 2000, 5900, 49000, 2600, 105000),
        Quality(2, "Padrão", 1, "Harpia 9", "querosene", 9, 1.90, Engine("Talon-2", 1.22, 3.20, 2750, 313, 285, 1350), Engine("Talon-2 Vac", 4.30, 7.20, 2700, 350, 0, 1500), _heavy_tanks(1.0, 1.0, (8400, 288000)), 9000, 900, 5200, 1700, 4950, 73000, 2200, 160000),
        Quality(3, "Avançado", 2, "Harpia 7", "querosene", 7, 1.78, Engine("Talon-3", 1.50, 3.40, 3750, 336, 310, 1800), Engine("Talon-3 Vac", 4.30, 7.20, 2800, 360, 0, 1350), _heavy_tanks(0.74, 1.0, (6100, 288000)), 7200, 720, 3900, 1350, 3900, 96000, 1650, 208000),
        Quality(4, "De ponta", 3, "Harpia 19M", "metano", 19, ((6, 1.02), (12, 2.05)), Engine("Garra-1", 0.90, 2.60, 1180, 357, 333, 560), Engine("Garra-1 Vac", 4.30, 7.20, 2700, 382, 0, 1300), _heavy_tanks(0.69, 0.88, (5700, 253400)), 7000, 640, 3600, 1200, 3500, 99000, 1500, 228000)),
    adapters={"SM_Part_H_Adapter_M": ("M", 3.00, 900)},
    side={"Mount": 1.00, "Interstage": 0.80, "SideNose": 0.80}, core_gap=H.HEAVY.core_gap, link="SM_Part_H_SideLink", link_mass=350)

CLASSES = {c.letter: c for c in (SMALL, MEDIUM, HEAVY)}


def check():
    for c in CLASSES.values():
        c.check()
    # as peças Q2 da classe média, somadas, são o Kestrel 9 dos dados do jogo (ReferenceVehicles.h)
    k = MEDIUM.qualities[1]
    got = (*MEDIUM.dry_masses(k), *MEDIUM.propellant(k), k.fairing)
    if any(abs(a - b) > 0.5 for a, b in zip(got, (25600, 3900, 395700, 92670, 1900))):
        raise ValueError(f"rocket_parts_params: as peças do Kestrel 9 somam {got}, e não os dados do jogo")
    z = dict(MEDIUM.stack_z()[0])
    if abs(MEDIUM.rest + z["MountVac"] - K.STAGE1_LENGTH) > 1e-6 or abs(z["Fairing"] - z["MountVac"] - K.STAGE2_LENGTH) > 1e-6:
        raise ValueError("rocket_parts_params: os estágios do Kestrel 9 em peças não têm o comprimento dos dados")


check()
