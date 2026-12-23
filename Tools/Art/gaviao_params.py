"""Medidas do Gavião, o foguete médio de quatro laterais cônicos, e da plataforma de nível 2 adaptada para ele, em metros.

Fonte única para o gerador (build_gaviao.py) e para a verificação na Unreal (import_to_unreal.py). Regras em
docs/Arte/ContratoDeModelagem.md, seção Gavião.

O núcleo e os quatro laterais acendem juntos, ainda no chão. Os laterais são cones que se inclinam para o núcleo: só o corpo se inclina, e a base
fica plana e os motores na vertical. Uma versão só, padrão (fábrica nível 1), e nada volta.
"""

import math

import launchpad_params as L

REST = L.REST_Z
MAX_HEIGHT = L.ROCKET_HEIGHT
R0, R1, R2 = 1.15, 1.60, 2.10       # raio do núcleo embaixo, do núcleo em cima e da carenagem
PROTRUSION = 0.10

PARTS = {"CoreTail": 2.40, "CoreTank": 16.00, "CoreFlare": 3.60, "CoreTop": 4.60, "Truss": 2.80, "Upper": 9.00, "Avionics": 1.00, "Fairing": 12.60}
STACK = tuple(PARTS)
FAIRING_FLARE, FAIRING_CYL = 1.00, 6.80     # a carenagem abre até 1 m e é reta até 6,8 m

# Os laterais. O pivô é o centro da base, com +X para fora; o eixo se inclina para −X
BOOSTER_YAWS = (45.0, 135.0, 225.0, 315.0)
OFFSET, RB, RT = 2.90, 1.50, 0.22   # distância da base ao eixo do foguete, raio da base e raio da ponta
BOOSTER_TAIL, BOOSTER_TIP = 1.60, 18.00     # a base é cilíndrica até aqui; o cone acaba aqui
BOOSTER_H = 18.35                   # com a ponta arredondada
LEAN = (OFFSET - 1.50) / BOOSTER_TIP        # quanto o eixo entra por metro de altura
BOOSTER_ENGINES = (0.62, 3)         # raio do círculo e quantos motores
FIN = (1.15, 0.35, 3.60)            # quanto a aleta sai do casco, e de que altura a que altura

# diâmetro da saída, comprimento do gimbal à saída e altura do gimbal na peça
BOOSTER_ENGINE, CORE_ENGINE, UPPER_ENGINE = (0.86, 1.75, 0.30), (1.50, 2.30, 0.45), (1.50, 2.35, 0.35)

# Os detalhes do casco (repasse de 23/12/2026): ângulos em graus a partir de +X; no lateral, a partir de fora. Só o oxigênio ferve
WELL_CORE, WELL_BOOSTER = 0.80, 0.46    # o poço de cada motor na placa térmica, por onde as bombas também passam
VENT_DROP, VENT_OUT, RCS_OUT = 0.17, 0.04, 0.07         # a saída do respiro, abaixo do centro da chapa e para fora do casco, e a dos jatos
VENTS = {"CoreTop": ((100.0, 2.90), (260.0, 2.90)), "Upper": ((105.0, 2.30), (255.0, 2.30)), "Booster": ((0.0, 12.90),)}
JETS = {"Upper": tuple((a, 2.30) for a in (45.0, 135.0, 225.0, 315.0))}
TSM_PLATE_Z, BOOSTER_PLATE = 2.02, (72.47, 1.40)        # de frente para as mangueiras dos mastros, no núcleo e nos laterais (±ângulo, altura)
BOOSTER_CLAMPS = (-52.0, 52.0)          # as garras da mesa em volta da base de cada lateral
ARM_FAIRING_PLATE_Z = 4.50              # na carenagem, de frente para o braço

# cada um: empuxo no vácuo (kN), Isp no vácuo, Isp no mar, propelente (kg), massa seca (kg)
BOOSTER, CORE, UPPER = (1080, 312, 268, 42000, 3900), (1150, 320, 258, 105000, 8300), (380, 350, 0, 42000, 3900)
FAIRING_MASS, PAYLOAD, PAYLOAD_HIGH = 2000, 10400, 4100     # kg; a carga é a 200 e a 800 km

# A plataforma
PAD, ARM = "SM_LaunchPad_Gaviao", "SM_LaunchPad_Gaviao_Arm"
ARM_S2_Z, ARM_FAIRING_Z = 34.12, 46.00      # os mesmos lugares entre os pisos da torre que os braços da original
UMBILICAL_R = R2                    # a caixa de ligações do 2º estágio chega ao raio da carenagem, e um braço só serve aos dois
CLEAR = R2 + PROTRUSION
ARM_LENGTH = -L.TOWER_FACE_X - (CLEAR + L.ARM_GAP)
HOLE_CORE, HOLE_BOOSTER, RS = 1.80, 1.18, RB        # o furo da mesa: o círculo do núcleo e o de cada lateral
TSM_YAWS = (90.0, 270.0)            # os mastros da cauda, nos vãos entre os laterais
FEET = tuple((OFFSET * math.cos(math.radians(a)), OFFSET * math.sin(math.radians(a)), tuple(a + d for d in (-52.0, 52.0))) for a in BOOSTER_YAWS)


def stack_z():
    out, z = [], 0.0
    for p in STACK:
        out.append((p, z))
        z += PARTS[p]
    return out, z


def base(part):
    return dict(stack_z()[0])[part]


def booster_radius(z):
    return RB if z <= BOOSTER_TAIL else RB + (RT - RB) * (z - BOOSTER_TAIL) / (BOOSTER_TIP - BOOSTER_TAIL)


def core_radius(z):
    """Raio do casco do núcleo na altura `z` acima do encaixe de baixo."""
    a = base("CoreFlare")
    return R0 + (R1 - R0) * min(1.0, max(0.0, (z - a) / PARTS["CoreFlare"]))


def gap(z):
    """O vão entre um lateral e o núcleo na altura `z`."""
    return OFFSET - LEAN * z - booster_radius(z) - core_radius(z)


def hole(a):
    """Raio do furo da mesa na direção `a`: a união do círculo do núcleo com os dos laterais."""
    r = HOLE_CORE
    for b in BOOSTER_YAWS:
        t = math.remainder(a - math.radians(b), 2 * math.pi)
        d = HOLE_BOOSTER ** 2 - (OFFSET * math.sin(t)) ** 2
        if abs(t) < math.pi / 2 and d > 0:
            r = max(r, OFFSET * math.cos(t) + math.sqrt(d))
    return r


def asset(part):
    return f"SM_Gaviao_{part}"


PIECES = (*STACK[:-1], "Fairing_A", "Fairing_B", "Booster", "BoosterEngine", "CoreEngine", "UpperEngine")


def sockets(part):
    """Nome -> (posição, yaw em graus)."""
    out = {"Top": ((0.0, 0.0, PARTS[part]), 0.0)} if part in PARTS and part != "Fairing" else {}
    if part == "CoreTail":
        out["Engine_00"] = ((0.0, 0.0, CORE_ENGINE[2]), 0.0)
        out.update({f"Booster_{k + 1}": ((OFFSET * math.cos(math.radians(a)), OFFSET * math.sin(math.radians(a)), 0.0), a) for k, a in enumerate(BOOSTER_YAWS)})
    if part == "Upper":
        out["Engine_00"] = ((0.0, 0.0, UPPER_ENGINE[2]), 0.0)
    if part == "Booster":
        q, n = BOOSTER_ENGINES
        out.update({f"Engine_{k:02d}": ((q * math.cos(2 * math.pi * k / n), q * math.sin(2 * math.pi * k / n), BOOSTER_ENGINE[2]), 0.0) for k in range(n)})
    for spot, name, off, drop in ((VENTS, "Vent", VENT_OUT, VENT_DROP), (JETS, "Rcs", RCS_OUT, 0.0)):
        for k, (deg, z) in enumerate(spot.get(part, ())):
            a, h = math.radians(deg), z - drop
            r = (booster_radius(h) if part == "Booster" else R1) + off
            out[f"{name}_{k + 1}"] = ((r * math.cos(a) - (LEAN * h if part == "Booster" else 0.0), r * math.sin(a), h), deg)
    for name, e in (("BoosterEngine", BOOSTER_ENGINE), ("CoreEngine", CORE_ENGINE), ("UpperEngine", UPPER_ENGINE)):
        if part == name:
            out["Exhaust"] = ((0.0, 0.0, -e[1]), 0.0)
    return out


def pad_sockets():
    return {"Vehicle": (0.0, 0.0, 0.0), "Arm_S2": (L.TOWER_FACE_X, 0.0, ARM_S2_Z), "Arm_Fairing": (L.TOWER_FACE_X, 0.0, ARM_FAIRING_Z), "Plume": (0.0, 0.0, L.PLUME_Z),
            "Trench_Exit": (L.TRENCH_END_X, 0.0, L.DECK_Z), **L.CAMERAS}


def check():
    z, total = stack_z()
    z = dict(z)
    e = []
    if REST + total > MAX_HEIGHT:
        e.append(f"{REST + total:.2f} m, mais alto que o limite de {MAX_HEIGHT:.1f}")
    low = min(gap(BOOSTER_TIP * k / 90) for k in range(91))
    if low < 0.08:
        e.append(f"o lateral encosta no núcleo (vão de {low:.2f} m)")
    if 2 * OFFSET * math.sin(math.pi / 4) < 2 * RB + 0.5:
        e.append("os laterais se encostam")
    q, n = BOOSTER_ENGINES
    if 2 * q * math.sin(math.pi / n) < BOOSTER_ENGINE[0] + 0.08 or q + BOOSTER_ENGINE[0] / 2 > HOLE_BOOSTER - 0.10:
        e.append("os motores do lateral se tocam, ou não cabem no furo da mesa")
    if HOLE_BOOSTER > RB - 0.20 or OFFSET - HOLE_BOOSTER > HOLE_CORE or CORE_ENGINE[0] / 2 > HOLE_CORE - 0.5:
        e.append("o furo da mesa não serve")
    for d in (BOOSTER_ENGINE, CORE_ENGINE):
        if d[1] - d[2] > REST:
            e.append("um bocal passa do plano dos bocais")
    if UPPER_ENGINE[1] - UPPER_ENGINE[2] > PARTS["Truss"] - 0.5:
        e.append("o motor de cima não cabe na treliça")
    for arm, a, b in ((ARM_S2_Z, z["Upper"], z["Avionics"]), (ARM_FAIRING_Z, z["Fairing"] + FAIRING_FLARE, z["Fairing"] + FAIRING_CYL)):
        if not REST + a + L.ARM_HEIGHT / 2 < arm < REST + b - L.ARM_HEIGHT / 2:
            e.append(f"o braço em {arm} m não está de frente para a parte certa")
    if e:
        raise ValueError("gaviao_params: " + "; ".join(e))


check()
