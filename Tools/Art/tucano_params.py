"""Medidas do Tucano, o foguete médio de hidrogênio com dois sólidos ao lado, e da plataforma de nível 2 adaptada para ele, em metros.

Fonte única para o gerador (build_tucano.py) e para a verificação na Unreal (import_to_unreal.py). Regras em
docs/Arte/ContratoDeModelagem.md, seção Tucano.

O núcleo é um tanque largo, coberto de espuma laranja: o hidrogênio líquido fica a −253 °C e ocupa muito espaço. Na plataforma, quem apoia
na mesa são os dois sólidos; o núcleo fica pendurado entre eles.

Duas versões: V1, padrão (fábrica nível 1), e V2, avançada (fábrica nível 2).
"""

import math
from dataclasses import dataclass

import kestrel9_params as K
import launchpad_params as L

REST = L.REST_Z                 # o casco fica 2,20 m acima do plano dos bocais, como o do Kestrel 9
MAX_HEIGHT = L.ROCKET_HEIGHT
R, RB = 2.30, 1.20              # raio do núcleo e dos sólidos
RS = 1.42                       # a saia dos sólidos, que se abre embaixo
GAP = 0.30                      # vão entre os cascos, onde vai o suporte
OFFSET = R + RB + GAP           # eixo de cada sólido, em ±Y
PROTRUSION = 0.10
FEED_REACH = 0.50               # a tubulação de oxigênio, por fora, no lado +X

# peça -> (comprimento, raio). A pilha do núcleo, de baixo para cima
PARTS = {"CoreTail": (2.60, R), "TankLH2": (20.00, R), "Intertank": (2.00, R), "TankLOX": (8.00, R), "Interstage": (5.40, R), "Upper": (8.60, R), "Avionics": (1.20, R), "Fairing": (15.00, R)}
STACK = tuple(PARTS)
BOOSTER = {"Booster": (24.60, RB), "BoosterNose": (4.00, RB)}
BOOSTER_NOZZLE = (1.90, REST)   # diâmetro da saída e comprimento abaixo do casco
CORE_ENGINE = (1.90, 2.90, 0.70)        # diâmetro da saída, comprimento do gimbal à saída e altura do gimbal no CoreTail
UPPER_ENGINE = (2.00, 3.60, 0.30)
SIDE = {"CoreTail": 0.90, "Intertank": 1.00}        # altura do encaixe lateral em cada peça do núcleo
LINK_ASSET = "SM_Tucano_Link"
FAIRING_CYL = 7.50

# Os detalhes do casco (repasse de 23/12/2026): ângulos em graus a partir de +X. Os sólidos ficam a ±90°, o conduíte a 180° e a tubulação a 0°
WELL_R = 1.02                   # o vão do motor na placa térmica, por onde as bombas também passam
VENT_DROP, VENT_OUT, RCS_OUT = 0.17, 0.04, 0.07         # a saída do respiro, abaixo do centro da chapa e para fora do casco, e a dos jatos
VENTS = {"Intertank": ((45.0, 1.0), (225.0, 1.0)), "Upper": ((110.0, 6.40), (250.0, 6.40))}     # os dois tanques do núcleo, que são de espuma, respiram pelo anel do meio
JETS = {"Upper": tuple((a, 6.40) for a in (45.0, 135.0, 225.0, 315.0))}
TSM_PLATE_Z = 2.22              # no CoreTail, de frente para as mangueiras dos mastros da cauda, a 140° e 220°
ARM_S2_PLATE_Z, ARM_FAIRING_PLATE_Z = 5.90, 5.60        # no Upper e na carenagem, de frente para os braços da torre

# A plataforma
PAD_ASSET, ARM_ASSET = "SM_LaunchPad_Tucano", "SM_LaunchPad_Tucano_Arm"
ARM_FAIRING_Z = 55.5            # o braço do 2º estágio fica onde estava; o da carenagem desce para o trecho reto dela
CLEAR = R + PROTRUSION
ARM_LENGTH = -L.TOWER_FACE_X - (CLEAR + L.ARM_GAP)
HOLE_CORE, HOLE_BOOSTER = 2.75, 1.16    # o furo da mesa: o círculo do núcleo e o de cada sólido
HOLD_ANGLES = (28.0, 70.0, 110.0, 152.0)        # garras em volta da saia de cada sólido, do lado de fora
LH2_SPHERE = (35.0, -26.5, 4.2)         # x, y e raio da esfera de hidrogênio


@dataclass
class Version:
    v: int
    label: str
    factory: int
    preset: str
    booster: tuple              # cada sólido: empuxo no vácuo (kN), Isp no vácuo, Isp no mar, propelente (kg), massa seca (kg)
    core: tuple                 # idem, o núcleo inteiro com o motor
    upper: tuple
    fairing: float
    payload: float              # kg a 200 km
    payload_high: float         # kg a 800 km
    style: int                  # a geração dos acabamentos e dos motores

    def asset(self, part):
        return f"SM_Tucano_V{self.v}_{part}"

    @property
    def parts(self):
        return [*[k for k in PARTS if k != "Fairing"], "Fairing_A", "Fairing_B", *BOOSTER, "CoreEngine", "UpperEngine"]

    @property
    def assets(self):
        return [self.asset(p) for p in self.parts]


VERSIONS = (Version(1, "padrão", 1, "Tucano 1", (2400, 275, 246, 85000, 9500), (1350, 432, 330, 158000, 15500), (180, 450, 0, 26000, 3600), 2300, 10000, 7400, 2),
            Version(2, "avançada", 2, "Tucano 2", (2650, 281, 252, 95000, 7200), (1500, 438, 345, 160000, 13200), (200, 462, 0, 28000, 3000), 1800, 17300, 12000, 4))


def stack_z():
    out, z = [], 0.0
    for p in STACK:
        out.append((p, z))
        z += PARTS[p][0]
    return out, z


def stack_height(part):
    """Altura do encaixe de baixo de uma peça da pilha, a partir do casco."""
    return dict(stack_z()[0])[part]


def sockets(part):
    """Nome -> (posição, yaw em graus) dos sockets de uma peça."""
    if part in ("Fairing", "BoosterNose"):
        return {}
    if part == "CoreEngine":
        return {"Exhaust": ((0.0, 0.0, -CORE_ENGINE[1]), 0.0)}
    if part == "UpperEngine":
        return {"Exhaust": ((0.0, 0.0, -UPPER_ENGINE[1]), 0.0)}
    out = {"Top": ((0.0, 0.0, {**PARTS, **BOOSTER}[part][0]), 0.0)}
    if part in SIDE:
        out.update({"Side_A": ((0.0, R, SIDE[part]), 0.0), "Side_B": ((0.0, -R, SIDE[part]), 180.0)})
    for spot, name, off, drop in ((VENTS, "Vent", VENT_OUT, VENT_DROP), (JETS, "Rcs", RCS_OUT, 0.0)):
        for k, (deg, z) in enumerate(spot.get(part, ())):
            a = math.radians(deg)
            out[f"{name}_{k + 1}"] = (((R + off) * math.cos(a), (R + off) * math.sin(a), z - drop), deg)
    if part == "CoreTail":
        out["Engine_00"] = ((0.0, 0.0, CORE_ENGINE[2]), 0.0)
    if part == "Upper":
        out["Engine_00"] = ((0.0, 0.0, UPPER_ENGINE[2]), 0.0)
    if part == "Booster":
        out["Exhaust"] = ((0.0, 0.0, -BOOSTER_NOZZLE[1]), 0.0)
    return out


def hole(a):
    """Raio do furo da mesa na direção `a`: a união do círculo do núcleo com os dos sólidos."""
    r = HOLE_CORE
    d = HOLE_BOOSTER ** 2 - (OFFSET * math.cos(a)) ** 2
    return max(r, OFFSET * abs(math.sin(a)) + math.sqrt(d)) if d > 0 else r


def check():
    z, total = stack_z()
    z = dict(z)
    e = []
    if REST + total > MAX_HEIGHT:
        e.append(f"{REST + total:.2f} m, mais alto que o limite de {MAX_HEIGHT:.1f}")
    if abs(CORE_ENGINE[2] - CORE_ENGINE[1] + REST) > 1e-9:
        e.append("a saída do motor do núcleo não está no plano dos bocais")
    if UPPER_ENGINE[1] - UPPER_ENGINE[2] > PARTS["Interstage"][0] - 0.9:
        e.append("o motor de cima não cabe no interestágio")
    if OFFSET - RS < R + 0.05:
        e.append("a saia do sólido encosta no núcleo")
    if OFFSET + BOOSTER_NOZZLE[0] / 2 > L.TRENCH_HALF_WIDTH - 0.5:
        e.append("o bocal do sólido sai de cima da vala")
    if HOLE_BOOSTER < BOOSTER_NOZZLE[0] / 2 + 0.15 or HOLE_BOOSTER > RS - 0.20 or OFFSET - HOLE_BOOSTER > HOLE_CORE:
        e.append("o furo da mesa não serve aos sólidos")
    if SIDE["Intertank"] + z["Intertank"] > BOOSTER["Booster"][0] - 0.5:
        e.append("o suporte de cima não alcança o sólido")
    for arm, a, b in ((L.ARM_S2_Z, z["Upper"], z["Avionics"]), (ARM_FAIRING_Z, z["Fairing"], z["Fairing"] + FAIRING_CYL)):
        if not REST + a + L.ARM_HEIGHT / 2 < arm < REST + b - L.ARM_HEIGHT / 2:
            e.append(f"o braço em {arm} m não está de frente para a parte certa")
    if e:
        raise ValueError("tucano_params: " + "; ".join(e))


check()
