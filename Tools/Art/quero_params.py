"""Medidas do Quero-quero (o lançador), da Sonda do tutorial e da plataforma de nível 1 adaptada para ele, em metros.

Fonte única para o gerador (build_quero.py) e para a verificação na Unreal (import_to_unreal.py). Regras em
docs/Arte/ContratoDeModelagem.md, seção Quero-quero.

O propelente (água oxigenada e querosene) é empurrado por gás sob pressão, sem bombas. A esfera é a forma que aguenta mais pressão com menos
metal, e por isso os tanques são redondos. O lançador os mostra por janelas; a Sonda é aberta, em treliça.

Uma versão só, básica (fábrica nível 1).
"""

import math

import launchpad_levels_params as LL

N1 = LL.N1
REST = N1.rest
MAX_HEIGHT = 20.0
R = 0.90
PROTRUSION = 0.10               # os aros das janelas e as emendas
FIN = (0.42, 1.90, 0.70)        # para fora, altura e a que altura do Tail fica o pé dela
FIN_YAWS = {"Fin_1": 45.0, "Fin_2": 135.0, "Fin_3": 225.0, "Fin_4": 315.0}

# O lançador, de baixo para cima
PARTS = {"Tail": 1.30, "Stage1": 7.20, "Inter12": 1.40, "Stage2": 3.30, "Inter23": 0.50, "Stage3": 0.90, "Fairing": 2.00}
STACK = tuple(PARTS)
SPHERES = {"Stage1": ((0.90, 2.65, 4.40, 6.15), 0.82), "Stage2": ((1.05, 2.55), 0.72)}         # alturas dos tanques e raio
WINDOW = {"Stage1": 0.36, "Stage2": 0.32}
# motor -> (diâmetro da saída, comprimento do gimbal à saída, altura do gimbal, peça em que vai)
ENGINES = {"Engine1": (1.05, 1.90, 0.70, "Tail"), "Engine2": (0.90, 1.15, 0.15, "Stage2"), "Engine3": (0.34, 0.50, 0.12, "Stage3")}
STAGES = ((300, 266, 236, 12000, 1500), (62, 290, 0, 3700, 480), (7, 298, 0, 520, 115))         # kN, Isp no vácuo e no mar, propelente e massa seca
FAIRING_MASS, PAYLOAD = 60, 190

# Os detalhes, da biblioteca dos foguetes médios (rocket_props.py), nesta escala
S_VENT, S_JET = 0.60, 0.50
VENT_DROP, VENT_OUT, RCS_OUT = 0.17, 0.04, 0.07         # a saída do respiro, abaixo do centro e para fora do casco, e a dos jatos, antes da escala
VENTS = {"Stage1": ((45.0, 6.15),), "Stage2": ((45.0, 1.05),)}                              # (ângulo, altura na peça)
RELIEFS = {"Stage1": ((315.0, 6.15),), "Stage2": ((315.0, 1.05),)}
JETS = {"Stage3": tuple((a, 0.45) for a in (40.0, 140.0, 220.0, 320.0))}    # longe do conduíte
CONDUIT = 126.0              # o ângulo do conduíte: entre as janelas, as aletas e as tampas de estouro

# A Sonda: um estágio, de pé sobre as próprias pernas
SR = 0.56
SONDA = {"SondaFrame": 3.40, "SondaNose": 2.45}
SONDA_REST = 1.25               # o anel de baixo fica a esta altura do chão
SONDA_ENGINE = (0.56, 0.95, 0.05)
SONDA_LEGS = {"Leg_1": 45.0, "Leg_2": 135.0, "Leg_3": 225.0, "Leg_4": 315.0}
SONDA_FOOT = 1.05               # distância do eixo ao pé
SONDA_MASS = (13.5, 225, 420, 420)      # kN, Isp no mar, propelente e massa seca
SONDA_APOGEE = 9                # km, estimado fora do simulador

# A plataforma de nível 1, com as garras e o mastro para um casco de 1,8 m
PAD, MAST = "SM_LaunchPad_QueroQuero", "SM_LaunchPad_QueroQuero_Mast"
GRIP = 0.30
CLEAR = R + 0.02
JAWS = (4.65, 10.20)            # as garras do mastro, a partir da dobradiça: em trechos lisos, entre as janelas
MAST_H = 14.6
HOSES = ((-0.42, 0.055, 9.1, "Body"), (-0.22, 0.045, 9.1, "Livery"), (0.0, 0.03, 13.4, "Metal"), (0.40, 0.11, 13.4, "Livery2"))


def asset(part):
    return f"SM_{part}" if part.startswith("Sonda") else f"SM_QueroQuero_{part}"


PIECES = (*[k for k in PARTS if k != "Fairing"], "Fairing_A", "Fairing_B", "Fin", *ENGINES, *SONDA, "SondaEngine", "SondaLeg")


def stack_z():
    out, z = [], 0.0
    for p in STACK:
        out.append((p, z))
        z += PARTS[p]
    return out, z


def around(yaws, r, z):
    xy = {45.0: (1, 1), 135.0: (-1, 1), 225.0: (-1, -1), 315.0: (1, -1)}
    return {n: ((r * xy[a][0] / 2 ** 0.5, r * xy[a][1] / 2 ** 0.5, z), a) for n, a in yaws.items()}


def sockets(part):
    """Nome -> (posição, yaw em graus)."""
    out = {}
    if part in PARTS and part != "Fairing" or part == "SondaFrame":
        out["Top"] = ((0.0, 0.0, {**PARTS, **SONDA}[part]), 0.0)
    for e, (_, length, z, where) in ENGINES.items():
        if part == where:
            out["Engine_00"] = ((0.0, 0.0, z), 0.0)
        if part == e:
            out["Exhaust"] = ((0.0, 0.0, -length), 0.0)
    if part == "Tail":
        out.update(around(FIN_YAWS, R, FIN[2]))
    for spot, name, off, drop, k in ((VENTS, "Vent", VENT_OUT, VENT_DROP, S_VENT), (JETS, "Rcs", RCS_OUT, 0.0, S_JET)):
        for n, (deg, z) in enumerate(spot.get(part, ())):
            a, q = math.radians(deg), R + off * k
            out[f"{name}_{n + 1}"] = ((q * math.cos(a), q * math.sin(a), z - drop * k), deg)
    if part == "SondaFrame":
        out["Engine_00"] = ((0.0, 0.0, SONDA_ENGINE[2]), 0.0)
        out.update(around(SONDA_LEGS, SR, 0.0))
    if part == "SondaEngine":
        out["Exhaust"] = ((0.0, 0.0, -SONDA_ENGINE[1]), 0.0)
    return out


def check():
    e = []
    z = dict(stack_z()[0])
    if REST + stack_z()[1] > MAX_HEIGHT:
        e.append("não cabe no galpão pequeno")
    if ENGINES["Engine1"][2] - ENGINES["Engine1"][1] < -REST - 1e-9 or ENGINES["Engine1"][0] / 2 > N1.hole - 0.2:
        e.append("o 1º motor não cabe na mesa")
    for eng, inter in (("Engine2", "Inter12"), ("Engine3", "Inter23")):
        d, length, g, _ = ENGINES[eng]
        if length - g > PARTS[inter] - 0.1 or d / 2 > R - 0.15:
            e.append(f"o {eng} não cabe no {inter}")
    for s, (zs, r) in SPHERES.items():
        if min(b - a for a, b in zip(zs, zs[1:])) < 2 * r + 0.02 or r > R - 0.05 or zs[0] - r < 0.0 or zs[-1] + r > PARTS[s]:
            e.append(f"os tanques do {s} não cabem")
    for j in JAWS:                              # cada garra pega entre duas janelas
        h = N1.hinge[2] + j - REST
        for s, (zs, _) in SPHERES.items():
            if any(abs(h - z[s] - w) < WINDOW[s] + 0.07 + 0.20 for w in zs):
                e.append(f"a garra do mastro em {h:.2f} m pega numa janela do {s}")
    if SONDA_REST + SONDA_ENGINE[2] - SONDA_ENGINE[1] < 0.2:
        e.append("o motor da Sonda encosta no chão")
    if e:
        raise ValueError("quero_params: " + "; ".join(e))


check()
