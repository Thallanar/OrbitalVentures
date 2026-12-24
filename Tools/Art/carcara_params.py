"""Medidas do Carcará, o foguete pequeno de combustível sólido, em metros.

Fonte única para o gerador (build_carcara.py) e para a verificação na Unreal (import_to_unreal.py). Regras em
docs/Arte/ContratoDeModelagem.md, seção Carcará.

Três estágios sólidos, cada um mais fino, e um quarto líquido e pequeno, que acerta a órbita: um motor sólido queima até o fim e não desliga
na hora certa. O encaixe é o das outras peças: z = 0 embaixo e o socket Top em cima. O topo do 1º motor tem 1,2 m, o encaixe da classe
pequena.

Duas versões: V1, de aço (fábrica nível 1), e V2, de fibra de carbono (fábrica nível 2). As massas e os motores foram voados no simulador do
jogo: de Alcântara, as duas chegam a 200 km com a carga daqui.
"""

import math
from dataclasses import dataclass

import launchpad_levels_params as LL
import rocket_parts_params as RP

REST = RP.SMALL.rest            # o casco apoia 1,20 m acima do plano dos bocais, na mesa da plataforma de nível 1
MAX_HEIGHT = RP.SMALL.max_height
R1, R2, R3, R4 = 0.60, 0.47, 0.36, 0.42
PROTRUSION = 0.02

# peça -> (comprimento, raio embaixo, raio em cima)
PARTS = {"Motor1": (8.30, R1, R1), "Inter12": (1.30, R1, R2), "Motor2": (2.80, R2, R2), "Inter23": (0.90, R2, R3), "Motor3": (1.90, R3, R3),
         "Inter34": (0.40, R3, R4), "Stage4": (0.60, R4, R4), "Fairing": (2.40, R4, 0.0)}
STACK = tuple(PARTS)
NOZZLES = {"Motor1": (0.84, 1.20), "Motor2": (0.68, 0.95), "Motor3": (0.48, 0.62), "Stage4": (0.20, 0.28)}      # diâmetro e comprimento, abaixo do encaixe

FIN_SPAN, FIN_HEIGHT, FIN_THICK = 0.56, 2.35, 0.07     # a de trás passa a 7 cm dos canos do mastro
FIN_Z = 0.05                    # o pé da aleta, acima do encaixe de baixo
FIN_YAWS = {"Fin_1": 0.0, "Fin_2": 90.0, "Fin_3": 180.0, "Fin_4": 270.0}     # nos eixos: as garras da mesa ficam nas diagonais
COLLAR_ASSET = "SM_Carcara_Collar"
JAWS = tuple(LL.N1.hinge[2] + z for z in LL.N1.jaws)      # as garras do mastro, a partir do plano dos bocais
COLLAR_Z = JAWS[1]              # o colar fecha o vão da garra de cima, onde o foguete é mais fino
COLLAR_H = 0.30
JETS, S_JET, RCS_OUT = tuple((a, 0.31) for a in (45.0, 135.0, 225.0, 315.0)), 0.18, 0.07        # no Stage4: (ângulo, altura), a escala da peça da biblioteca e a saída dela


@dataclass
class Version:
    v: int
    label: str
    factory: int
    preset: str
    stages: tuple               # (empuxo no vácuo em kN, Isp no vácuo, Isp no mar, propelente em kg, massa seca em kg)
    fairing: float
    payload: float              # kg a 200 km, com folga
    skin: int                   # a qualidade de peça que dá o acabamento

    def asset(self, part):
        return f"SM_Carcara_V{self.v}_{part}"

    @property
    def assets(self):
        return [self.asset(p) for p in (*[k for k in PARTS if k != "Fairing"], "Fairing_A", "Fairing_B", "Fin")]


VERSIONS = (Version(1, "aço", 1, "Carcará 1", ((360, 262, 238, 11200, 1500), (110, 280, 0, 3050, 390), (32, 284, 0, 1020, 130), (2.5, 305, 0, 260, 95)), 45, 75, 1),
            Version(2, "fibra de carbono", 2, "Carcará 2", ((375, 274, 248, 11800, 980), (115, 292, 0, 3050, 235), (34, 295, 0, 1090, 80), (2.5, 315, 0, 280, 75)), 35, 230, 3))


def stack_z():
    out, z = [], 0.0
    for p in STACK:
        out.append((p, z))
        z += PARTS[p][0]
    return out, z


def sockets(part):
    """Nome -> (posição, yaw em graus) dos sockets de uma peça."""
    if part in ("Fairing", "Fin"):
        return {}
    out = {"Top": ((0.0, 0.0, PARTS[part][0]), 0.0)}
    if part in NOZZLES:
        out["Exhaust"] = ((0.0, 0.0, -NOZZLES[part][1]), 0.0)
    if part == "Motor1":
        x = {0.0: (R1, 0.0), 90.0: (0.0, R1), 180.0: (-R1, 0.0), 270.0: (0.0, -R1)}
        out.update({n: ((*x[a], FIN_Z), a) for n, a in FIN_YAWS.items()})
    if part == "Stage4":
        r = R4 + RCS_OUT * S_JET
        out.update({f"Rcs_{k + 1}": ((r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), z), a) for k, (a, z) in enumerate(JETS)})
    return out


def check():
    z, total = stack_z()
    if REST + total > MAX_HEIGHT:
        raise ValueError(f"carcara_params: {REST + total:.2f} m, não cabe no galpão")
    for lower, upper in zip(STACK, STACK[1:]):
        if PARTS[lower][2] != PARTS[upper][1]:
            raise ValueError(f"carcara_params: {lower} e {upper} não têm o mesmo diâmetro no encaixe")
    if abs(NOZZLES["Motor1"][1] - REST) > 1e-9:
        raise ValueError("carcara_params: a saída do 1º bocal não está no plano da plataforma")
    for motor, inter in (("Motor2", "Inter12"), ("Motor3", "Inter23"), ("Stage4", "Inter34")):
        d, length = NOZZLES[motor]
        h, r0, r1 = PARTS[inter]
        if length > h - 0.10 or d / 2 > r0 + (r1 - r0) * (h - length) / h - 0.06:
            raise ValueError(f"carcara_params: o bocal do {motor} não cabe no {inter}")
    for jaw, want, half in ((JAWS[0], "Motor1", 0.20), (COLLAR_Z, "Motor3", COLLAR_H / 2)):      # cada garra pega num trecho reto
        a = dict(z)[want]
        if not a <= jaw - REST - half + 1e-9 or not jaw - REST + half <= a + PARTS[want][0] + 1e-9:
            raise ValueError(f"carcara_params: a garra do mastro em {jaw:.2f} m não pega no {want}")


check()
