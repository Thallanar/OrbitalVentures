"""Medidas do Colibri, o foguete pequeno cujo 1º estágio volta e pousa em pernas, da área de pouso e da plataforma de nível 1 adaptada para ele,
em metros.

Fonte única para o gerador (build_colibri.py) e para a verificação na Unreal (import_to_unreal.py). Regras em
docs/Arte/ContratoDeModelagem.md, seção Colibri.

O 1º estágio é um cone, com o motor em anel: 16 câmaras pequenas em volta de um tampão, sem um bocal grande. As pernas ficam dobradas para
cima, coladas no casco, e giram para fora e para baixo no pouso. Uma versão só, avançada (fábrica nível 2).
"""

import math

import launchpad_levels_params as LL

N1 = LL.N1
REST = N1.rest
MAX_HEIGHT = 20.0
PROTRUSION = 0.10
PROFILE = ((0.0, 1.15), (10.2, 0.66), (13.4, 0.56))     # raio do casco na altura, a partir do encaixe de baixo

PARTS = {"Tail": 1.60, "Tank1": 7.40, "Top1": 1.20, "Stage2": 3.20, "Fairing": 2.60}
STACK = tuple(PARTS)
RETURNS = ("Tail", "Tank1", "Top1")                     # o que volta
ENGINE = (0.80, 0.22, 16, 1.30)     # raio do anel, diâmetro da saída de cada câmara, quantas, e comprimento total até o fim do tampão
ENGINE_Z = 0.25
ENGINE2 = (0.80, 1.00, 0.10)        # diâmetro, comprimento e altura do gimbal no Stage2

YAWS = (45.0, 135.0, 225.0, 315.0)  # pernas e aletas: longe do mastro (−X)
LEG_Z = 0.62                        # a dobradiça, acima das garras da mesa
LEG_LENGTH = 3.20
LEG_FOLD, LEG_OPEN = 1.0, 128.0     # graus para fora, a partir da vertical: dobrada, deitada no cone, e aberta
FOOT_R = 0.26
FIN_Z = 0.35                        # a aleta, no Top1
FIN = (0.46, 0.55)                  # para fora e altura

STAGES = ((16 * 22, 322, 288, 16500, 1750), (28, 338, 0, 2500, 240))    # kN, Isp no vácuo e no mar, propelente e massa seca
RESERVE, FAIRING_MASS = 2100, 70
PAYLOAD, PAYLOAD_EXPENDED = 300, 590                    # kg a 200 km: voltando o 1º estágio, ou sem voltar

# Os detalhes: a biblioteca (rocket_props.py) é dos foguetes médios, e aqui as peças dela entram menores, nesta escala
S_VENT, S_JET = 0.55, 0.50
VENT_DROP, VENT_OUT, RCS_OUT = 0.17, 0.04, 0.07         # a saída do respiro, abaixo do centro e para fora do casco, e a dos jatos, antes da escala
VENTS = {"Tank1": ((100.0, 6.25), (260.0, 6.25)), "Stage2": ((70.0, 1.55),)}                # (ângulo, altura na peça)
JETS = {"Top1": ((0.0, 0.76), (90.0, 0.76), (197.0, 0.76), (270.0, 0.76)), "Stage2": tuple((a, 0.62) for a in (45.0, 135.0, 225.0, 315.0))}
HOSE_PLATE_Z = 4.30                 # no Tank1, de frente para as mangueiras do mastro

# A plataforma de nível 1 adaptada
PAD, MAST = "SM_LaunchPad_Colibri", "SM_LaunchPad_Colibri_Mast"
GRIP, HOLE = 0.45, 0.98
MAST_X = (0.05, 1.20)               # o mastro, mais longe do foguete
JAWS = (4.95, 11.95)                # a partir da dobradiça
MAST_H = 15.6
HOSES = ((-0.42, 0.055, 5.6, "Body"), (-0.22, 0.045, 5.6, "Livery"), (0.0, 0.03, 5.6, "Metal"), (0.40, 0.11, 5.6, "Livery2"))

# A área de pouso
LANDING = "SM_LandingPad"
LAND_HALF, LAND_R, LAND_SKIRT = 24.0, 16.0, 3.15        # laje quadrada, círculo pintado e talude 1:1, do piso até 3 m abaixo do chão
LAND_Z = 0.15
LAND_TOP = 18.0


def radius(h):
    """Raio do casco na altura `h` acima do encaixe de baixo do foguete."""
    for (z0, r0), (z1, r1) in zip(PROFILE, PROFILE[1:]):
        if h <= z1:
            return r0 + (r1 - r0) * (h - z0) / (z1 - z0)
    return PROFILE[-1][1]


def stack_z():
    out, z = [], 0.0
    for p in STACK:
        out.append((p, z))
        z += PARTS[p]
    return out, z


def base(part):
    return dict(stack_z()[0])[part]


CLEAR = radius(JAWS[0] + N1.hinge[2] - REST) + 0.04     # o raio das garras, na altura da de baixo


def foot_z():
    """Altura da sola do pé em relação ao encaixe de baixo, com a perna aberta."""
    return LEG_Z + LEG_LENGTH * math.cos(math.radians(LEG_OPEN)) - FOOT_R * 0.45


def asset(part):
    return f"SM_Colibri_{part}"


PIECES = ("Tail", "Tank1", "Top1", "Stage2", "Fairing_A", "Fairing_B", "Engine1", "Engine2", "Leg", "Fin")


def ring(prefix, r, z):
    return {f"{prefix}_{k + 1}": ((r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), z), a) for k, a in enumerate(YAWS)}


def sockets(part):
    """Nome -> (posição, yaw em graus)."""
    out = {"Top": ((0.0, 0.0, PARTS[part]), 0.0)} if part in PARTS and part != "Fairing" else {}
    if part == "Tail":
        out["Engine_00"] = ((0.0, 0.0, ENGINE_Z), 0.0)
        out.update(ring("Leg", radius(LEG_Z) + 0.05, LEG_Z))
    if part == "Top1":
        out.update(ring("Fin", radius(base("Top1") + FIN_Z), FIN_Z))
    if part == "Stage2":
        out["Engine_00"] = ((0.0, 0.0, ENGINE2[2]), 0.0)
    for spot, name, off, drop, k in ((VENTS, "Vent", VENT_OUT, VENT_DROP, S_VENT), (JETS, "Rcs", RCS_OUT, 0.0, S_JET)):
        for n, (deg, z) in enumerate(spot.get(part, ())):
            a, h = math.radians(deg), z - drop * k
            q = radius(base(part) + h) + off * k
            out[f"{name}_{n + 1}"] = ((q * math.cos(a), q * math.sin(a), h), deg)
    if part == "Engine1":
        out["Exhaust"] = ((0.0, 0.0, -ENGINE[3]), 0.0)
    if part == "Engine2":
        out["Exhaust"] = ((0.0, 0.0, -ENGINE2[1]), 0.0)
    return out


def check():
    e = []
    if REST + stack_z()[1] > MAX_HEIGHT:
        e.append("não cabe no galpão pequeno")
    r, d, n, length = ENGINE
    if r + d / 2 > HOLE - 0.05 or 2 * r * math.sin(math.pi / n) < d + 0.02:
        e.append("o anel de câmaras não cabe no furo da mesa, ou elas se tocam")
    if HOLE > PROFILE[0][1] - 0.10:
        e.append("o casco não tem onde apoiar na mesa")
    if length - ENGINE_Z > REST:
        e.append("o tampão passa do plano dos bocais")
    if foot_z() > -(length - ENGINE_Z) - 0.20:
        e.append(f"de pernas abertas, o motor encosta no chão (pé em {foot_z():.2f} m)")
    if ENGINE2[1] - ENGINE2[2] > PARTS["Top1"] - 0.10 or ENGINE2[0] / 2 > radius(base("Top1") + 0.3) - 0.12:
        e.append("o 2º motor não cabe no topo do 1º estágio")
    if LEG_Z + LEG_LENGTH + FOOT_R > JAWS[0] + N1.hinge[2] - REST - 0.20:
        e.append("a perna dobrada fica no caminho da garra do mastro")
    if e:
        raise ValueError("colibri_params: " + "; ".join(e))


check()
