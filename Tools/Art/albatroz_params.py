"""Medidas do Albatroz, o foguete pesado de aço cujos dois estágios voltam e pousam nos braços da torre, e da plataforma de nível 3 adaptada
para ele, em metros.

Fonte única para o gerador (build_albatroz.py) e para a verificação na Unreal (import_to_unreal.py). Regras em
docs/Arte/ContratoDeModelagem.md, seção Albatroz.

Eixos: o lado −X é o da torre, de aço à vista, com os umbilicais. O lado +X é o da barriga: na volta, ele enfrenta o ar, e por isso leva as
telhas pretas do escudo térmico. As asas, as grades e os pinos de captura ficam em ±Y.

Uma versão só, de ponta (fábrica nível 3). Não há carenagem: a carga vai dentro da nave.
"""

import math

import launchpad_levels_params as LL

N3 = LL.N3
REST = N3.rest                  # 3,00 m: o casco apoia a esta altura do plano dos bocais
MAX_HEIGHT = 110.0
R = 3.50
PROTRUSION = 0.15               # conduíte e tubulações, no lado −X
PIN_REACH = 0.48                # os pinos de captura, em ±Y

# A pilha, de baixo para cima: o 1º estágio, o anel da separação a quente e a nave
PARTS = {"BoosterTail": 4.50, "BoosterLower": 22.00, "BoosterUpper": 24.50, "BoosterTop": 6.00, "HotRing": 2.00, "ShipTail": 5.00, "ShipTank": 17.00, "ShipBay": 10.00, "ShipNose": 13.00}
STACK = tuple(PARTS)
ENGINE = (0.95, 2.90)           # motor de nível do mar: diâmetro da saída e comprimento do gimbal à saída
ENGINE_VAC = (2.20, 3.40)
BOOSTER_GIMBAL = 0.40
BOOSTER_RINGS = ((1, 0.0), (6, 1.15), (12, 2.35))
SHIP_GIMBAL = 3.75
SHIP_SEA, SHIP_VAC = (3, 0.85), (3, 2.15)       # três de mar no meio e três de vácuo por fora, alternados
PIN_Z = {"BoosterTop": 1.50, "ShipBay": 8.00}   # altura dos pinos de captura em cada peça
FIN_Z = 3.40                    # as grades, no BoosterTop, acima dos pinos: os braços passam por baixo
GRID_FIN = (2.60, 2.60, 0.45)   # para fora, largura e espessura

# Os detalhes do casco (repasse de 23/12/2026). Ângulos em graus a partir de +X. O oxigênio e o metano fervem, e os dois tanques têm respiro
PLATE_Z, WELL_R = 0.10, 0.50    # a placa térmica do 1º estágio e o raio do poço de cada motor, que sobe até o gimbal
CLAMPS = (24, -24, 68, -68, 112, -112, 156, -156)       # as garras da mesa
VENT_DROP, VENT_OUT, RCS_OUT = 0.17, 0.04, 0.07         # a saída do respiro: abaixo do centro da chapa e para fora do casco; e a dos jatos
VENTS = {"BoosterLower": ((140.0, 20.2), (220.0, 20.2)), "BoosterUpper": ((140.0, 22.6), (220.0, 22.6)), "ShipTank": ((145.0, 14.9), (215.0, 14.9))}
JETS = {"BoosterTop": tuple((a, 5.0) for a in (45.0, 135.0, 225.0, 315.0))}      # o 1º estágio se vira para voltar

# A nave, redesenhada em 21/12/2026 (albatroz_ship.py): alturas contadas da base dela
SHIP_PROFILE = [(0.0, R), (32.0, R), (34.6, 3.42), (38.07, 2.75), (41.1, 1.75), (43.61, 0.85), (44.65, 0.42), (45.0, 0.03)]       # (z, raio)
BEAK_BEND = (33.0, 12.0, 1.25)  # o bico se curva para a barriga: de onde, em quantos metros e quanto
WING_ROOT = R - 0.12            # a raiz da asa, um pouco dentro do casco; y das asas contado daqui
WING_LO = [(0.0, 7.2), (1.8, 7.5), (4.0, 6.4), (6.6, 4.4), (9.4, 1.4)]           # (y, z) da borda de trás
WING_HI = [(0.0, 26.5), (1.2, 24.2), (3.8, 18.8), (6.6, 12.6), (8.8, 7.4), (9.4, 4.4)]       # (y, z) da borda de ataque
WING_SPAN = 9.4
FOLD_Y, FOLD_GAP, TIP_SWEEP = 5.48, 0.04, 0.05  # onde a ponta dobra, a folga e quanto a ponta se curva para as costas
ELEVON, ELEVON_GAP = (0.8, 5.0, 8.6), 0.05      # o elevon: de y a y, e a altura da dobradiça
TAIL_YAWS, TAIL_Z = (142.0, 218.0), 0.4         # a cauda em V, nas costas, e a altura da borda de baixo
TAIL_TOP = [(0.0, 6.2), (2.4, 3.4), (3.6, 1.8)]  # (para fora, altura da borda de ataque acima da de baixo)
RUDDER = (0.35, 3.0, 1.3)       # o leme: de x a x, e a altura da dobradiça
SWING = {"Fold": 90.0, "Elevon": 25.0, "Rudder": 25.0}          # graus de cada peça que se move

# Massas e motores propostos, voados no simulador do jogo
MASS = {"booster_dry": 130000, "booster_prop": 1650000, "booster_reserve": 115000, "ship_dry": 82000, "ship_prop": 560000, "ship_reserve": 24000}
SEA = (1900, 350, 327)          # kN no vácuo, Isp no vácuo, Isp no mar
VAC = (1750, 368)
PAYLOAD, PAYLOAD_EXPENDED = 34000, 84000        # kg a 200 km: voltando os dois estágios, ou sem voltar

# A plataforma
PAD, ARM, CREW, CARRIAGE = "SM_LaunchPad_Albatroz", "SM_LaunchPad_Albatroz_Arm", "SM_LaunchPad_Albatroz_CrewArm", "SM_LaunchPad_Albatroz_Carriage"
CATCH = {"A": "SM_LaunchPad_Albatroz_Catch_A", "B": "SM_LaunchPad_Albatroz_Catch_B"}
CLEAR = R + PROTRUSION
ARMS = {"Arm_S2": 70.0, "Arm_Fairing": 80.0}    # o propelente da nave e o porão de carga
CREW_Z = 89.0
ARM_LENGTH = -N3.hinge_x - CLEAR - 0.05
RAIL_Z = (34.0, 65.0)           # os trilhos do carro, na face da torre
RAIL_Y, RAIL_X = 6.0, -16.65
CATCH_X, CATCH_Y = -13.60, 5.00         # a dobradiça dos braços de captura, no carro
CATCH_LENGTH = 17.2
CATCH_GAP = 0.12                # do casco à face de dentro do braço, fechado
CATCH_OPEN = 35.0               # graus que cada braço abre
PIN_CLEAR = 0.15                # folga do pino ao trilho do braço, com o foguete na mesa


def stack_z():
    out, z = [], 0.0
    for p in STACK:
        out.append((p, z))
        z += PARTS[p]
    return out, z


def base(part):
    return dict(stack_z()[0])[part]


CATCH_TABLE_Z = REST + base("BoosterTop") + PIN_Z["BoosterTop"] - 0.16 - PIN_CLEAR      # o topo do trilho com o 1º estágio na mesa


def booster_spots():
    return [(r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n)) for n, r in BOOSTER_RINGS for k in range(n)]


def ship_spots():
    """(x, y, é de vácuo) dos seis motores da nave."""
    (n, r), (m, q) = SHIP_SEA, SHIP_VAC
    return [(r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n), False) for k in range(n)] + \
           [(q * math.cos(2 * math.pi * (k + 0.5) / m), q * math.sin(2 * math.pi * (k + 0.5) / m), True) for k in range(m)]


def sockets(part):
    """Nome -> (posição, yaw em graus)."""
    out = {} if part == "ShipNose" else {"Top": ((0.0, 0.0, PARTS[part]), 0.0)} if part in PARTS else {}
    if part == "BoosterTail":
        out.update({f"Engine_{k:02d}": ((x, y, BOOSTER_GIMBAL), 0.0) for k, (x, y) in enumerate(booster_spots())})
    if part == "ShipTail":
        sea = [(x, y) for x, y, v in ship_spots() if not v]
        vac = [(x, y) for x, y, v in ship_spots() if v]
        out.update({f"Engine_{k:02d}": ((x, y, SHIP_GIMBAL), 0.0) for k, (x, y) in enumerate(sea)})
        out.update({f"EngineVac_{k:02d}": ((x, y, SHIP_GIMBAL), 0.0) for k, (x, y) in enumerate(vac)})
    if part == "BoosterTop":
        out.update({f"GridFin_{k + 1}": ((R * math.cos(math.radians(a)), R * math.sin(math.radians(a)), FIN_Z), float(a)) for k, a in enumerate((45, 135, 225, 315))})
    if part in PIN_Z:
        out.update({"Pin_A": ((0.0, R, PIN_Z[part]), 0.0), "Pin_B": ((0.0, -R, PIN_Z[part]), 0.0)})
    for spots, name, off, drop in ((VENTS, "Vent", VENT_OUT, VENT_DROP), (JETS, "Rcs", RCS_OUT, 0.0)):
        for k, (deg, z) in enumerate(spots.get(part, ())):
            a = math.radians(deg)
            out[f"{name}_{k + 1}"] = (((R + off) * math.cos(a), (R + off) * math.sin(a), z - drop), deg)
    out.update(ship_sockets(part))
    if part == "Engine":
        out["Exhaust"] = ((0.0, 0.0, -ENGINE[1]), 0.0)
    if part == "EngineVac":
        out["Exhaust"] = ((0.0, 0.0, -ENGINE_VAC[1]), 0.0)
    return out


SHIP_PIECES = ("Wing_A", "Wing_B", "WingTip_A", "WingTip_B", "Elevon_A", "Elevon_B", "Tail", "Rudder")
PIECES = (*STACK, "Engine", "EngineVac", "GridFin", *SHIP_PIECES)


def asset(part):
    return f"SM_Albatroz_{part}"


# --- As contas da nave, em Python puro (a verificação na Unreal também as usa) ---------------------------------------------------------------

def shape(profile):
    """Interpola o perfil [(a, b)] com uma curva suave (Hermite)."""
    def f(z):
        for k, ((z0, r0), (z1, r1)) in enumerate(zip(profile, profile[1:])):
            if z <= z1:
                m0 = (profile[k + 1][1] - profile[k - 1][1]) / (profile[k + 1][0] - profile[k - 1][0]) if k else (r1 - r0) / (z1 - z0)
                m1 = (profile[k + 2][1] - r0) / (profile[k + 2][0] - z0) if k + 2 < len(profile) else (r1 - r0) / (z1 - z0)
                h, t = z1 - z0, (z - z0) / (z1 - z0)
                return (2 * t ** 3 - 3 * t * t + 1) * r0 + (t ** 3 - 2 * t * t + t) * h * m0 + (3 * t * t - 2 * t ** 3) * r1 + (t ** 3 - t * t) * h * m1
        return profile[-1][1]
    return f


ship_radius, wing_lo, wing_hi, tail_top = shape(SHIP_PROFILE), shape(WING_LO), shape(WING_HI), shape(TAIL_TOP)
BEAK = SHIP_PROFILE[-1][0] - 4.16               # onde começa o bico amarelo


def ship_z(part):
    return base(part) - base("ShipTail")


def bend(z):
    """Quanto o bico se curva para a barriga (+X) na altura z da nave."""
    z0, length, amount = BEAK_BEND
    return amount * max(0.0, min(z - z0, length) / length) ** 2


def wing_th(y, f):
    """Meia espessura da asa a `y` da raiz, na fração `f` da corda (0 na borda de trás)."""
    return (0.42 - 0.034 * y) * math.sin(math.pi * min(1.0, max(0.0, f))) ** 0.55


def fold_axis(s):
    """O eixo da dobra, nas costas da asa (−X), para a ponta dobrar para lá sem entrar na raiz: (x, y, z) na nave."""
    return (-max(wing_th(FOLD_Y, f / 10) for f in range(11)), s * (WING_ROOT + FOLD_Y + FOLD_GAP / 2), wing_lo(FOLD_Y))


def wing_origin(s):
    return (0.0, s * R, ship_z("ShipTank"))


def elevon_hinge(s):
    return (0.0, s * (WING_ROOT + ELEVON[0]), ELEVON[2])


def tail_origin(k):
    a = math.radians(TAIL_YAWS[k])
    return (R * math.cos(a), R * math.sin(a), TAIL_Z), TAIL_YAWS[k]


def rudder_hinge():
    return (-0.15 + RUDDER[0], 0.0, RUDDER[2])


def nostrils():
    """(ângulo, z de baixo, z de cima) das narinas de tubo, uma de cada lado do bico."""
    return [(math.pi - s * 0.55, BEAK + 0.43, BEAK + 2.08) for s in (-1, 1)]


def rcs_spots():
    """[(posição na nave, yaw)] dos jatos: dois grupos na cauda, dois na cabine e as duas narinas, na ponta do tubo, com o bico já curvo."""
    out = []
    for z in (4.0, 34.6):
        for s in (-1, 1):
            a = math.pi + s * 0.95
            r = ship_radius(z) + 0.05
            out.append(((r * math.cos(a) + bend(z), r * math.sin(a), z), math.degrees(a) % 360.0))
    for a, _, z1 in nostrils():
        r = ship_radius(z1) + 0.10
        out.append(((r * math.cos(a) + bend(z1), r * math.sin(a), z1), math.degrees(a) % 360.0))
    return out


def sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def ship_sockets(part):
    """Os sockets da nave nova: nome -> (posição, yaw)."""
    out = {}
    z0 = ship_z(part) if part in PARTS else 0.0
    if part == "ShipTail":
        out.update({f"Tail_{c}": tail_origin(k) for k, c in enumerate("AB")})
    if part == "ShipTank":
        out.update({f"Wing_{c}": (sub(wing_origin(s), (0, 0, z0)), 0.0) for c, s in (("A", 1), ("B", -1))})
    if part in ("ShipTail", "ShipNose"):
        out.update({f"Rcs_{k + 1}": ((q[0], q[1], q[2] - z0), yaw) for k, (q, yaw) in enumerate(rcs_spots()) if z0 <= q[2] < z0 + PARTS[part]})
    if part.startswith("Wing_"):
        s = 1 if part.endswith("A") else -1
        out.update({"Fold": (sub(fold_axis(s), wing_origin(s)), 0.0), "Elevon": (sub(elevon_hinge(s), wing_origin(s)), 0.0)})
    if part == "Tail":
        out["Rudder"] = (rudder_hinge(), 0.0)
    return out


def pad_sockets():
    keep = {k: v for k, v in N3.sockets.items() if not k.startswith("Arm_")}
    return {**keep, **{k: (N3.hinge_x, 0.0, z) for k, z in ARMS.items()}, "Arm_Crew": (N3.hinge_x, 0.0, CREW_Z), "Carriage": (RAIL_X, 0.0, CATCH_TABLE_Z)}


def carriage_sockets():
    return {"Catch_A": (CATCH_X - RAIL_X, CATCH_Y, 0.0), "Catch_B": (CATCH_X - RAIL_X, -CATCH_Y, 0.0)}


def check():
    e = []
    if REST + stack_z()[1] > MAX_HEIGHT:
        e.append("mais alto que o limite do galpão pesado")
    d = [(a, b, ENGINE[0]) for a, b in booster_spots()]
    s = [(a, b, ENGINE_VAC[0] if v else ENGINE[0]) for a, b, v in ship_spots()]
    for who, spots in (("1º estágio", d), ("nave", s)):
        if max(math.hypot(x, y) + q / 2 for x, y, q in spots) > R - 0.10:
            e.append(f"os motores do {who} passam do casco")
        if min(math.dist(a[:2], b[:2]) - (a[2] + b[2]) / 2 for i, a in enumerate(spots) for b in spots[:i]) < 0.03:
            e.append(f"os bocais do {who} se tocam")
    if SHIP_GIMBAL - ENGINE_VAC[1] < 0.2 or BOOSTER_GIMBAL - ENGINE[1] < -REST:
        e.append("um bocal passa do limite de baixo")
    if not RAIL_Z[0] + 3 < CATCH_TABLE_Z < RAIL_Z[1] - 6 or RAIL_Z[1] > ARMS["Arm_S2"] - 2.5:
        e.append("o carro não tem curso para descer o foguete, ou bate no braço de cima")
    if FIN_Z - GRID_FIN[2] < PIN_Z["BoosterTop"] + 1.0:
        e.append("as grades ficam no caminho dos braços")
    if e:
        raise ValueError("albatroz_params: " + "; ".join(e))


check()
