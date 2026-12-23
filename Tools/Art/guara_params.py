"""Medidas do Guará, o foguete pesado da Lua, e da plataforma de nível 3 adaptada para ele, em metros.

Fonte única para o gerador (build_guara.py) e para a verificação na Unreal (import_to_unreal.py). Regras em
docs/Arte/ContratoDeModelagem.md, seção Guará.

Três estágios em degraus, escarlate com as pontas pretas, como a ave. Duas cabeças, à escolha: a tripulada (adaptador da nave, capa e torre de
escape) e a de carga (carenagem). Uma versão só, de ponta (fábrica nível 3), e nada volta.
"""

import math

import launchpad_levels_params as LL

N3 = LL.N3
REST = N3.rest                  # 3,00 m: o casco apoia a esta altura do plano dos bocais
MAX_HEIGHT = 110.0
R1, R2, R3 = 4.20, 3.50, 2.70
PROTRUSION = 0.15

# peça: (comprimento, raio embaixo, raio em cima)
PARTS = {"S1Tail": (6.00, R1, R1), "S1Fuel": (11.00, R1, R1), "S1Lox": (19.00, R1, R1), "Inter12": (5.30, R1, R2),
         "S2Lox": (7.50, R2, R2), "S2Fuel": (16.50, R2, R2), "Inter23": (4.20, R2, R3), "S3": (12.50, R3, R3), "Unit": (1.50, R3, R3),
         "ShipAdapter": (4.60, R3, R3), "EscapeCover": (5.80, R3, 0.50), "EscapeTower": (11.50, 0.50, 0.0), "Fairing": (20.00, R3, 0.0)}
BODY = ("S1Tail", "S1Fuel", "S1Lox", "Inter12", "S2Lox", "S2Fuel", "Inter23", "S3", "Unit")
HEADS = {"crew": ("ShipAdapter", "EscapeCover", "EscapeTower"), "cargo": ("Fairing",)}
FAIRING_CYL, FAIRING_WALL = 12.0, 0.05

ENGINE = (2.20, 3.60)           # diâmetro da saída e comprimento do gimbal à saída
ENGINE2, ENGINE3 = (1.95, 3.40), (2.50, 3.30)
GIMBAL1, GIMBAL2, GIMBAL3 = 0.60, 0.40, 0.30
RING1, RING2 = (6, 2.45), (4, 2.10)             # quantos em volta do motor do meio, e o raio do círculo

FIN_YAWS = (45.0, 135.0, 225.0, 315.0)
FIN_Z, FIN = 0.70, (2.80, 5.00)                 # onde a raiz começa; quanto sai do casco e a altura da raiz

# Os detalhes do casco (repasse de 23/12/2026): ângulos em graus a partir de +X. O 1º estágio queima querosene, que não ferve: só o oxigênio tem respiro
PLATE_Z, WELL_R = 0.12, 1.12    # a placa térmica e o raio do poço de cada motor, que sobe até o gimbal
CLAMPS = (22, -22, 68, -68, 112, -112, 158, -158)       # as garras da mesa
VENT_DROP, VENT_OUT, RCS_OUT = 0.17, 0.04, 0.07         # a saída do respiro, abaixo do centro da chapa e para fora do casco, e a dos jatos
VENTS = {"S1Lox": ((75.0, 17.60), (255.0, 17.60)), "S2Lox": ((75.0, 6.93), (255.0, 6.93)), "S2Fuel": ((75.0, 15.40), (255.0, 15.40)), "S3": ((75.0, 11.83), (255.0, 11.83))}
JETS = {"S2Fuel": tuple((a, 15.40) for a in (45.0, 135.0, 225.0, 315.0)), "S3": tuple((a, 2.60) for a in (45.0, 135.0, 225.0, 315.0))}

# empuxo no vácuo por motor (kN), Isp no vácuo, Isp no mar, propelente (kg), massa seca (kg); voados no simulador do jogo
STAGES = ((4200, 325, 295, 1500000, 102000), (1150, 440, 0, 300000, 29000), (1100, 452, 0, 85000, 13500))
HEAD_MASS = 9000                # a capa com a torre de escape, ou a carenagem
PAYLOAD_MOON, TLI = 45000, 3131         # kg a caminho da Lua, e o impulso a partir de 200 km (m/s)

# A plataforma
PAD, ARM_S2, ARM_S3, CREW = "SM_LaunchPad_Guara", "SM_LaunchPad_Guara_Arm_S2", "SM_LaunchPad_Guara_Arm_S3", "SM_LaunchPad_Guara_CrewArm"
ARMS = {"Arm_S2": 62.0, "Arm_Fairing": 80.0}    # os nomes de socket da plataforma de nível 3; o segundo serve o 3º estágio
GAP = 0.05
CREW_HATCH = 1.90               # altura da escotilha na capa
SHIP_Z = 1.95                   # onde a base da nave apoia, dentro do adaptador
SILL_X = 2.55                   # o batente da escotilha, vertical, em que o fole da passarela encosta


def arm_length(clear):
    return -N3.hinge_x - clear - GAP


ARM_LENGTHS = {ARM_S2: arm_length(R2 + PROTRUSION), ARM_S3: arm_length(R3 + PROTRUSION), CREW: arm_length(SILL_X + 0.10)}


def stack_z(head="crew"):
    out, z = [], 0.0
    for p in BODY + HEADS[head]:
        out.append((p, z))
        z += PARTS[p][0]
    return out, z


def base(part):
    return dict(stack_z("cargo" if part == "Fairing" else "crew")[0])[part]


CREW_Z = REST + base("EscapeCover") + CREW_HATCH


def spots(stage):
    if stage == 3:
        return [(0.0, 0.0)]
    n, q = RING1 if stage == 1 else RING2
    turn = 0.0 if stage == 1 else 0.5
    return [(0.0, 0.0)] + [(q * math.cos(2 * math.pi * (k + turn) / n), q * math.sin(2 * math.pi * (k + turn) / n)) for k in range(n)]


ENGINE_HOST = {"S1Tail": (1, GIMBAL1, "Engine"), "S2Lox": (2, GIMBAL2, "Engine2"), "S3": (3, GIMBAL3, "Engine3")}
ENGINES = {"Engine": ENGINE, "Engine2": ENGINE2, "Engine3": ENGINE3}
PIECES = (*BODY, *HEADS["crew"], "Fairing_A", "Fairing_B", *ENGINES, "Fin")


def asset(part):
    return f"SM_Guara_{part}"


def sockets(part):
    """Nome -> (posição, yaw em graus)."""
    out = {"Top": ((0.0, 0.0, PARTS[part][0]), 0.0)} if part in BODY + HEADS["crew"][:-1] else {}
    if part in ENGINE_HOST:
        stage, z, _ = ENGINE_HOST[part]
        out.update({f"Engine_{k:02d}": ((x, y, z), 0.0) for k, (x, y) in enumerate(spots(stage))})
    if part == "S1Tail":
        out.update({f"Fin_{k + 1}": ((R1 * math.cos(math.radians(a)), R1 * math.sin(math.radians(a)), FIN_Z), a) for k, a in enumerate(FIN_YAWS)})
    for spot, name, off, drop in ((VENTS, "Vent", VENT_OUT, VENT_DROP), (JETS, "Rcs", RCS_OUT, 0.0)):
        for k, (deg, z) in enumerate(spot.get(part, ())):
            a, r = math.radians(deg), PARTS[part][1] + off
            out[f"{name}_{k + 1}"] = ((r * math.cos(a), r * math.sin(a), z - drop), deg)
    if part == "ShipAdapter":
        out["Ship"] = ((0.0, 0.0, SHIP_Z), 0.0)
    if part in ENGINES:
        out["Exhaust"] = ((0.0, 0.0, -ENGINES[part][1]), 0.0)
    return out


def pad_sockets():
    keep = {k: v for k, v in N3.sockets.items() if not k.startswith("Arm_")}
    return {**keep, **{k: (N3.hinge_x, 0.0, z) for k, z in ARMS.items()}, "Arm_Crew": (N3.hinge_x, 0.0, CREW_Z)}


def check():
    e = []
    for head in HEADS:
        if REST + stack_z(head)[1] > MAX_HEIGHT:
            e.append(f"{head}: {REST + stack_z(head)[1]:.1f} m, mais alto que o limite")
    for stage, (d, _), room in ((1, ENGINE, min(R1 - 0.3, N3.hole)), (2, ENGINE2, R2 - 0.1), (3, ENGINE3, R3 - 0.1)):
        s = spots(stage)
        if max(math.hypot(*p) for p in s) + d / 2 > room:
            e.append(f"os motores do {stage}º estágio não cabem")
        if min([math.dist(a, b) for i, a in enumerate(s) for b in s[:i]] or [99]) < d + 0.10:
            e.append(f"os bocais do {stage}º estágio se tocam")
    if abs(GIMBAL1 - ENGINE[1] + REST) > 1e-9:
        e.append("a saída dos motores não está no plano dos bocais")
    if ENGINE2[1] - GIMBAL2 > PARTS["Inter12"][0] - 1.2 or ENGINE3[1] - GIMBAL3 > PARTS["Inter23"][0] - 0.7:
        e.append("um motor de cima não cabe no interestágio")
    if e:
        raise ValueError("guara_params: " + "; ".join(e))


check()
