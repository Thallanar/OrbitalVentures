"""Medidas do Sucuri, o foguete pesado da maior carga, e da plataforma de nível 3 adaptada para ele, em metros.

Fonte única para o gerador (build_sucuri.py) e para a verificação na Unreal (import_to_unreal.py). Regras em
docs/Arte/ContratoDeModelagem.md, seção Sucuri.

Um núcleo largo, verde com as manchas da cobra, e quatro foguetes sólidos em volta, nas diagonais. Uma versão só, de ponta (fábrica nível 3), e nada volta.
"""

import math

import launchpad_levels_params as LL

N3 = LL.N3
REST = N3.rest                  # 3,00 m: o casco e as saias dos sólidos apoiam a esta altura do plano dos bocais
MAX_HEIGHT = 110.0
R = 4.20
PROTRUSION = 0.15

# peça: (comprimento, raio embaixo, raio em cima)
PARTS = {"CoreTail": (6.00, R, R), "CoreLower": (22.00, R, R), "CoreUpper": (24.00, R, R), "Interstage": (4.50, R, R), "S2Lower": (8.00, R, R), "S2Upper": (14.00, R, R), "Unit": (1.50, R, R), "Fairing": (26.00, R, 0.0)}
STACK = tuple(PARTS)
FAIRING_CYL, FAIRING_WALL = 16.0, 0.06

RB, RB_SKIRT = 1.85, 2.10       # raio do sólido e da saia dele
BOOSTER = {"BoosterAft": 3.00, "BoosterSegment": 10.20, "BoosterNose": 8.00}
SEGMENTS = 4
BOOSTER_STACK = ("BoosterAft", *["BoosterSegment"] * SEGMENTS, "BoosterNose")
BOOSTER_AT = 6.45               # do eixo do foguete ao do sólido
BOOSTER_YAWS = (45.0, 135.0, 225.0, 315.0)
LINK = BOOSTER_AT - R - RB      # o vão que o suporte preenche
LINK_Z = {"CoreTail": 4.70, "CoreUpper": 16.60}         # onde os suportes prendem, em cada peça do núcleo

ENGINE, ENGINE2 = (2.20, 3.60), (1.95, 3.40)    # diâmetro da saída e comprimento do gimbal à saída
NOZZLE = (3.00, 2.20)           # o bocal do sólido
GIMBAL1, GIMBAL2, GIMBAL_B = 0.60, 0.40, 1.00
RING1, RING2 = (6, 2.45), (4, 2.50)

# Os detalhes do casco (repasse de 23/12/2026): ângulos em graus a partir de +X, fora das diagonais, onde ficam os sólidos
PLATE_Z, WELL_R = 0.12, 1.12    # a placa térmica e o raio do poço de cada motor, que sobe até o gimbal
VENT_DROP, VENT_OUT, RCS_OUT = 0.17, 0.04, 0.07         # a saída do respiro, abaixo do centro da chapa e para fora do casco, e a dos jatos
VENTS = {"CoreLower": ((82.0, 20.60), (274.0, 20.60)), "CoreUpper": ((82.0, 23.15), (278.0, 23.15)), "S2Upper": ((82.0, 13.00), (278.0, 13.00))}
JETS = {"S2Upper": tuple((a, 12.95) for a in (45.0, 135.0, 225.0, 315.0))}

# empuxo no vácuo por motor (kN), Isp no vácuo, Isp no mar, propelente (kg), massa seca (kg)
SOLID = (16000, 278, 248, 600000, 82000)
STAGES = ((3300, 352, 325, 1900000, 150000), (1150, 440, 0, 360000, 36000))
FAIRING_MASS, PAYLOAD = 16000, 240000           # kg, a 200 km

# A plataforma
PAD, ARM = "SM_LaunchPad_Sucuri", "SM_LaunchPad_Sucuri_Arm"
ARMS = {"Arm_S2": 74.0, "Arm_Fairing": 90.0}
CLEAR = R + PROTRUSION
ARM_LENGTH = -N3.hinge_x - CLEAR - 0.05
HOLE_B = 1.95                   # raio do furo da mesa sob cada sólido
CORE_CLAMPS = (8, -8, 82, 98, -82, -98)
BOOSTER_CLAMPS = (-40.0, 0.0, 40.0)             # em volta de cada saia, a partir da direção para fora


def stack_z():
    out, z = [], 0.0
    for p in STACK:
        out.append((p, z))
        z += PARTS[p][0]
    return out, z


def base(part):
    return dict(stack_z()[0])[part]


def booster_z():
    """[(peça, altura)] de um sólido, a partir do apoio."""
    out, z = [], 0.0
    for p in BOOSTER_STACK:
        out.append((p, z))
        z += BOOSTER[p]
    return out, z


def booster_xy(yaw):
    return BOOSTER_AT * math.cos(math.radians(yaw)), BOOSTER_AT * math.sin(math.radians(yaw))


def spots(stage):
    n, q = RING1 if stage == 1 else RING2
    turn = 0.0 if stage == 1 else 0.5
    return [(0.0, 0.0)] + [(q * math.cos(2 * math.pi * (k + turn) / n), q * math.sin(2 * math.pi * (k + turn) / n)) for k in range(n)]


ENGINE_HOST = {"CoreTail": (1, GIMBAL1, "Engine"), "S2Lower": (2, GIMBAL2, "Engine2")}
ENGINES = {"Engine": ENGINE, "Engine2": ENGINE2}
PIECES = (*STACK[:-1], "Fairing_A", "Fairing_B", *ENGINES, *BOOSTER, "BoosterNozzle", "Link")


def asset(part):
    return f"SM_Sucuri_{part}"


def sockets(part):
    """Nome -> (posição, yaw em graus)."""
    out = {"Top": ((0.0, 0.0, PARTS[part][0]), 0.0)} if part in STACK[:-1] else {}
    if part in ("BoosterAft", "BoosterSegment"):
        out["Top"] = ((0.0, 0.0, BOOSTER[part]), 0.0)
    if part in ENGINE_HOST:
        stage, z, _ = ENGINE_HOST[part]
        out.update({f"Engine_{k:02d}": ((x, y, z), 0.0) for k, (x, y) in enumerate(spots(stage))})
    if part == "CoreTail":
        out.update({f"Booster_{k + 1}": ((*booster_xy(a), 0.0), a) for k, a in enumerate(BOOSTER_YAWS)})
    if part in LINK_Z:
        out.update({f"Side_{k + 1}": ((R * math.cos(math.radians(a)), R * math.sin(math.radians(a)), LINK_Z[part]), a) for k, a in enumerate(BOOSTER_YAWS)})
    for spot, name, off, drop in ((VENTS, "Vent", VENT_OUT, VENT_DROP), (JETS, "Rcs", RCS_OUT, 0.0)):
        for k, (deg, z) in enumerate(spot.get(part, ())):
            a = math.radians(deg)
            out[f"{name}_{k + 1}"] = (((R + off) * math.cos(a), (R + off) * math.sin(a), z - drop), deg)
    if part == "BoosterAft":
        out["Nozzle"] = ((0.0, 0.0, GIMBAL_B), 0.0)
    if part in ENGINES or part == "BoosterNozzle":
        out["Exhaust"] = ((0.0, 0.0, -(ENGINES.get(part) or NOZZLE)[1]), 0.0)
    return out


def pad_sockets():
    keep = {k: v for k, v in N3.sockets.items() if not k.startswith("Arm_")}
    return {**keep, **{k: (N3.hinge_x, 0.0, z) for k, z in ARMS.items()}, "Arm_Crew": N3.sockets["Arm_Crew"]}


def hole(t, g=0.0):
    """Raio, no ângulo `t`, do furo em trevo da mesa: o círculo do núcleo e o de cada sólido, com uma curva rápida entre eles."""
    core, q = N3.hole + g, HOLE_B + g
    d = min(abs(math.remainder(t - math.radians(a), 2 * math.pi)) for a in BOOSTER_YAWS)
    edge = math.asin(min(1.0, q / BOOSTER_AT)) * 0.97
    if d <= edge:
        return BOOSTER_AT * math.cos(d) + math.sqrt(q * q - (BOOSTER_AT * math.sin(d)) ** 2)
    side = BOOSTER_AT * math.cos(edge) + math.sqrt(q * q - (BOOSTER_AT * math.sin(edge)) ** 2)
    f = min(1.0, (d - edge) / math.radians(8))
    return side + (core - side) * f * f * (3 - 2 * f)


def check():
    e = []
    if REST + stack_z()[1] > MAX_HEIGHT:
        e.append(f"{REST + stack_z()[1]:.1f} m, mais alto que o limite")
    for stage, (d, _), room in ((1, ENGINE, min(R - 0.3, N3.hole)), (2, ENGINE2, R - 0.3)):
        s = spots(stage)
        if max(math.hypot(*p) for p in s) + d / 2 > room or min(math.dist(a, b) for i, a in enumerate(s) for b in s[:i]) < d + 0.10:
            e.append(f"os motores do {stage}º estágio não cabem ou se tocam")
    if abs(GIMBAL1 - ENGINE[1] + REST) > 1e-9 or GIMBAL_B - NOZZLE[1] < -REST:
        e.append("um bocal passa do plano dos bocais")
    if ENGINE2[1] - GIMBAL2 > PARTS["Interstage"][0] - 1.0:
        e.append("o motor de cima não cabe no interestágio")
    if BOOSTER_AT - RB_SKIRT < R + 0.10 or NOZZLE[0] / 2 > HOLE_B - 0.3 or BOOSTER_AT * math.sin(math.radians(45)) + HOLE_B > N3.pit_half:
        e.append("o sólido encosta no núcleo, ou o jato dele não cai na vala")
    z = REST + LINK_Z["CoreUpper"] + base("CoreUpper")
    nose = REST + booster_z()[0][-1][1]
    if not nose + 0.4 < z < nose + 2.0:
        e.append(f"o suporte de cima, em {z:.1f} m, não está de frente para o anel da ponta do sólido, em {nose:.1f}")
    for k, part in (("Arm_S2", "S2Upper"), ("Arm_Fairing", "Fairing")):
        if not REST + base(part) + 1.5 < ARMS[k] < REST + base(part) + PARTS[part][0] - 1.5:
            e.append(f"o {k} não está de frente para a peça certa")
    if e:
        raise ValueError("sucuri_params: " + "; ".join(e))


check()
