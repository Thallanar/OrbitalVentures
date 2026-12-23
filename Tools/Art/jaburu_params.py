"""Medidas do Jaburu, o foguete médio de carenagem larga, e da plataforma de nível 2 adaptada para ele, em metros.

Fonte única para o gerador (build_jaburu.py) e para a verificação na Unreal (import_to_unreal.py). Regras em
docs/Arte/ContratoDeModelagem.md, seção Jaburu.

Um corpo fino de aço polido com uma carenagem de 5,5 m: o limite dele é o espaço, e não o peso. Uma versão só, padrão (fábrica nível 1), e nada volta.
"""

import math

import launchpad_params as L

REST = L.REST_Z
MAX_HEIGHT = L.ROCKET_HEIGHT
R, R_TAIL, R_HEAD = 1.52, 1.70, 2.75        # raio do corpo, da base da cauda e da carenagem
TAIL_FLARE = 1.20                   # a cauda afina até aqui
PROTRUSION = 0.10

PARTS = {"Tail": 2.40, "Tank1": 22.60, "Interstage": 4.20, "Stage2": 10.60, "Collar": 2.60, "Fairing": 20.00}
STACK = tuple(PARTS)
FAIRING_FLARE, FAIRING_CYL, FAIRING_WALL = 3.20, 12.40, 0.05        # a carenagem abre até 3,2 m e é reta até 12,4 m

ENGINES = (0.92, 5)                 # raio do círculo e quantos
ENGINE, UPPER_ENGINE = (1.00, 2.60, 0.40), (1.90, 3.40, 0.30)       # diâmetro da saída, comprimento do gimbal à saída e altura do gimbal na peça

FIN_YAWS = (45.0, 135.0, 225.0, 315.0)
FIN_Z, FIN = 0.15, (0.95, 4.10)     # onde a raiz começa; quanto sai do casco e a altura da raiz

# Os detalhes do casco (repasse de 23/12/2026): ângulos em graus a partir de +X. Só o oxigênio ferve
WELL_R = 0.51                       # o poço de cada motor na placa térmica, por onde as bombas também passam
CLAMPS = (0.0, 90.0, 180.0, 270.0)
VENT_DROP, VENT_OUT, RCS_OUT = 0.17, 0.04, 0.07     # a saída do respiro, abaixo do centro da chapa e para fora do casco, e a dos jatos
VENTS = {"Tank1": ((100.0, 20.74), (260.0, 20.74)), "Stage2": ((100.0, 9.93), (260.0, 9.93))}
JETS = {"Stage2": tuple((a, 9.93) for a in (45.0, 135.0, 225.0, 315.0))}
TSM_YAWS, TSM_PLATE_Z = (157.5, 202.5), 2.02        # na cauda, de frente para os mastros
ARM_S2_PLATE_Z, ARM_FAIRING_PLATE_Z = 2.82, 7.44    # no Stage2 e na carenagem, de frente para os braços da torre

# empuxo no vácuo (kN), Isp no vácuo, Isp no mar, propelente (kg), massa seca (kg)
STAGES = ((3800, 312, 283, 155000, 9800), (420, 348, 0, 46000, 4200))
FAIRING_MASS, PAYLOAD, PAYLOAD_HIGH = 4200, 7000, 800       # kg; a carga é a 200 e a 800 km

# A plataforma: as medidas da original que mudam, trocadas só durante a geração
PAD, ARM_S2, ARM_FAIRING = "SM_LaunchPad_Jaburu", "SM_LaunchPad_Jaburu_Arm_S2", "SM_LaunchPad_Jaburu_Arm_Fairing"
CLEAR_S2, CLEAR_FAIRING = R + PROTRUSION, R_HEAD + PROTRUSION
ARMS = {ARM_S2: ("Arm_S2", 34.12, -L.TOWER_FACE_X - CLEAR_S2 - L.ARM_GAP), ARM_FAIRING: ("Arm_Fairing", 51.94, -L.TOWER_FACE_X - CLEAR_FAIRING - L.ARM_GAP)}       # socket, altura e comprimento
PAD_CHANGES = {"ARM_S2_Z": ARMS[ARM_S2][1], "ARM_FAIRING_Z": ARMS[ARM_FAIRING][1], "ROCKET_CLEAR": CLEAR_S2, "TABLE_HOLE_RADIUS": 2.20, "CLAMP_ANGLES_DEG": (0.0, 90.0, 180.0, 270.0), "CLAMP_JAW_INNER": 1.58, "CLAMP_JAW_OUTER": 2.90,
               "CLAMP_POST_INNER": 1.80, "CLAMP_POST_OUTER": 2.60, "TSM_ANGLES_DEG": (157.5, 202.5)}


def stack_z():
    out, z = [], 0.0
    for p in STACK:
        out.append((p, z))
        z += PARTS[p]
    return out, z


def base(part):
    return dict(stack_z()[0])[part]


def radius(z):
    """Raio do corpo na altura `z` acima do encaixe de baixo."""
    return R_TAIL + (R - R_TAIL) * min(1.0, max(0.0, z / TAIL_FLARE))


def volume():
    """Espaço livre no trecho reto da carenagem, em m³, com 15 cm de folga da parede."""
    return math.pi * (R_HEAD - FAIRING_WALL - 0.15) ** 2 * (FAIRING_CYL - FAIRING_FLARE)


def asset(part):
    return f"SM_Jaburu_{part}"


PIECES = (*STACK[:-1], "Fairing_A", "Fairing_B", "Engine", "UpperEngine", "Fin")


def sockets(part):
    """Nome -> (posição, yaw em graus)."""
    out = {"Top": ((0.0, 0.0, PARTS[part]), 0.0)} if part in PARTS and part != "Fairing" else {}
    if part == "Tail":
        q, n = ENGINES
        out.update({f"Engine_{k:02d}": ((q * math.cos(2 * math.pi * k / n), q * math.sin(2 * math.pi * k / n), ENGINE[2]), 0.0) for k in range(n)})
        r = radius(FIN_Z)
        out.update({f"Fin_{k + 1}": ((r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), FIN_Z), a) for k, a in enumerate(FIN_YAWS)})
    for spot, name, off, drop in ((VENTS, "Vent", VENT_OUT, VENT_DROP), (JETS, "Rcs", RCS_OUT, 0.0)):
        for k, (deg, h) in enumerate(spot.get(part, ())):
            a = math.radians(deg)
            out[f"{name}_{k + 1}"] = (((R + off) * math.cos(a), (R + off) * math.sin(a), h - drop), deg)
    if part == "Stage2":
        out["Engine_00"] = ((0.0, 0.0, UPPER_ENGINE[2]), 0.0)
    if part == "Collar":
        out["Payload"] = ((0.0, 0.0, PARTS["Collar"]), 0.0)
    if part in ("Engine", "UpperEngine"):
        out["Exhaust"] = ((0.0, 0.0, -(ENGINE if part == "Engine" else UPPER_ENGINE)[1]), 0.0)
    return out


def pad_sockets():
    return {"Vehicle": (0.0, 0.0, 0.0), **{s: (L.TOWER_FACE_X, 0.0, z) for s, z, _ in ARMS.values()}, "Plume": (0.0, 0.0, L.PLUME_Z), "Trench_Exit": (L.TRENCH_END_X, 0.0, L.DECK_Z), **L.CAMERAS}


def check():
    z, total = stack_z()
    z = dict(z)
    e = []
    if REST + total > MAX_HEIGHT:
        e.append(f"{REST + total:.2f} m, mais alto que o limite de {MAX_HEIGHT:.1f}")
    q, n = ENGINES
    if 2 * q * math.sin(math.pi / n) < ENGINE[0] + 0.05 or q + ENGINE[0] / 2 > PAD_CHANGES["CLAMP_JAW_INNER"] - 0.10:
        e.append("os motores se tocam, ou tocam nas garras")
    if abs(ENGINE[2] - ENGINE[1] + REST) > 1e-9:
        e.append("a saída dos motores não está no plano dos bocais")
    if UPPER_ENGINE[1] - UPPER_ENGINE[2] > PARTS["Interstage"] - 0.9:
        e.append("o motor de cima não cabe no interestágio")
    if PAD_CHANGES["CLAMP_JAW_INNER"] > R_TAIL - 0.08 or PAD_CHANGES["CLAMP_POST_INNER"] < R_TAIL + 0.05:
        e.append("a garra não segura a borda da cauda, ou encosta no casco")
    for (_, arm, _), a, b in ((ARMS[ARM_S2], z["Stage2"], z["Collar"]), (ARMS[ARM_FAIRING], z["Fairing"] + FAIRING_FLARE, z["Fairing"] + FAIRING_CYL)):
        if not REST + a + L.ARM_HEIGHT / 2 < arm < REST + b - L.ARM_HEIGHT / 2:
            e.append(f"o braço em {arm} m não está de frente para a parte certa")
    if e:
        raise ValueError("jaburu_params: " + "; ".join(e))


check()
