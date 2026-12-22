"""Medidas do Tamanduá, a usina que faz em Marte o propelente da volta do Teiú, em metros.

Fonte única para o gerador (build_tamandua.py) e para a verificação na Unreal (import_to_unreal.py). Regras em docs/Arte/ContratoDeModelagem.md, seção
Tamanduá.

Vai antes, sem tripulação: viaja encolhido num casulo de telhas, que se abre em duas metades depois da freada no ar, e pousa sozinho nas quatro patas,
que são as do Teiú. No chão, o focinho desce e fura até o gelo, e a cauda sai do quadro com o reator na ponta e os radiadores, o pelo da bandeira.
+Z é o focinho, a barriga é +X e o dorso é −X, como no Teiú; o chão fica em x = GROUND. z = 0 é a traseira do casulo.
"""

import math

import jacareacu_params as J
import sucuri_params as S
import teiu_params as T

GROUND = T.GROUND
ZB = 8.60                       # do desenho no chão (x para a frente, z para cima) para o da nave: Z = x + ZB, X = GROUND − z

# O corpo, no sistema do chão: o quadro, os dois tanques deitados e o peito
FRAME_X, FRAME_Y, DECK, KEEL = (-4.75, 6.40), 1.95, 2.45, 1.35
TANK_X1, TANK_Z = 3.62, 3.72    # acabam antes do peito, que começa em 3,70 m
TANKS = {"lox": (1.04, 1.05, 8.55), "ch4": (-1.12, 0.95, 7.80)}         # y, raio e comprimento
CHEST_X, CHEST_R, CHEST_Z = (3.70, 6.90), 1.50, 3.74             # por cima do túnel da cauda
FAN, FAN_Y = (5.92, 3.89, 0.40), CHEST_R + 0.16      # as entradas de ar: x, altura e raio das pás, e onde elas giram, por fora da pele
HOSE_X, HOSE_Z, HOSE_GAP = 4.20, 2.79, 0.44                     # os engates das mangueiras, no lado −Y

# O pescoço, o focinho e a broca: esticados para a frente na viagem, e dobrados para baixo no chão. Giram em Y
SHOULDER = (6.83, 3.60)
NECK, SNOUT = 2.35, 3.30
NECK_DOWN, SNOUT_ABS = -3.0, 0.0
MAST_BASE, MAST_BACK, MAST_OFF = 1.00, 1.95, 0.60               # do pivô à base e à outra ponta da torre, e quanto ela fica para fora dele
BIT_UP, BIT_TRAVEL, BIT_L = -1.42, 1.55, 1.95
_b = (SHOULDER[0] + NECK * math.cos(math.radians(NECK_DOWN)), SHOULDER[1] - NECK * math.sin(math.radians(NECK_DOWN)))
SNOUT_ABS = math.degrees(math.asin((_b[1] - MAST_BASE) / SNOUT))        # o ângulo que põe a base da torre no chão
ARM_OPEN = (NECK_DOWN, SNOUT_ABS - NECK_DOWN, 90.0 - SNOUT_ABS)         # graus em Y de cada junta; dobrado, todas em 0

# A cauda: a treliça corre para dentro do quadro na viagem. Os radiadores correm nela, um ao lado do outro, e o cavalete dobra para trás
BOOM_Z, BOOM_OUT, BOOM_IN, BOOM_SLIDE = 1.88, 10.45, 0.50, 8.90
FINS, FIN_W, FIN_DY, FIN_LEAN = 13, 0.52, 0.046, 0.40
FIN_AT = (-1.35, -9.45)         # do primeiro ao último radiador, a partir da borda do quadro
FIN_PACK = -9.36                # onde todos ficam na viagem
FIN_H = tuple(round(1.15 + 1.45 * math.sin(math.pi * (0.16 + 0.34 * k / 6)) ** 0.9, 3) for k in range(7))         # as sete alturas, da ponta ao meio
BOOM_TOP = 0.30                 # do eixo da treliça ao trilho dos radiadores
REACTOR = (0.50, 1.50)          # raio e comprimento
STAND_AT, STAND_DROP = -10.95, 0.66                             # o eixo do cavalete: ao longo da treliça e abaixo do eixo dela

# As patas, as do Teiú, e os motores de pouso
LEG_X = (-3.30, 5.20)
HIP_Y = 2.24
ENGINE_X, ENGINE_Y, ENGINE_TOP, LANDER = (-4.13, 4.54), 1.45, 2.10, (0.60, 0.75)

# A antena, na traseira do peito
ANTENNA = (3.84, 5.22)
ANTENNA_MAST, ANTENNA_DISH, ANTENNA_FOLD = 0.85, 0.36, -104.0

# O casulo, com as contas do casco do Jacaré-açu: a metade da barriga, com as telhas e o encaixe da Capivara, e a do dorso
POWER = 4.0
HALF, TOP, BOTTOM = 3.40, 3.15, 2.35
REF_Z = 9.0
_F = (HALF, TOP, BOTTOM)
PROFILE = [(0.0, (2.60, 2.35, 1.70)), (1.6, _F), (2.0, _F), (15.4, _F), (15.8, _F), (18.6, (2.35, 2.75, 1.60)), (21.4, (1.50, 2.40, 0.85)), (22.875, (1.00, 1.92, 0.50))]
LENGTH, TIP = 22.875, 0.20
FACE_X, RIM = -(TOP - BOTTOM) / 2, 0.95
WALL = 0.06
TILE_Z, TILE_COLS = J.TILE_Z, 28
BAY_ROWS, BAY_COLS, BAY_AT = J.BAY_ROWS, 4, 9.0
BAY_DEPTH, BAY_SHELF, DOOR_IN, DOOR_SIDE = J.BAY_DEPTH, J.BAY_SHELF, J.DOOR_IN, J.DOOR_SIDE
CARRY_GAP, RING_R, RING_OUT, RING_IN, RING_H = J.CARRY_GAP, J.RING_R, J.RING_OUT, J.RING_IN, J.RING_H
POST_X = (-3.95, 2.70)          # os pés do casulo que seguram o quadro
ADAPTER_H, BASE_RING = 1.00, J.BASE_RING

# A produção e a massa
PROPELLANT, MIX, DENSITY = T.ASCENT, J.MIX, J.DENSITY
POWER_KW = 40.0
MASS = {"dry": 20000, "landing": 5000, "shell": 8000}

FIN_PIECES = tuple(f"Fin_{k + 1}" for k in range(7))
PIECES = ("Body", "Fan", "Neck", "Snout", "Drill", "Bit", "Boom", *FIN_PIECES, "Stand", "Antenna", "Hose", "HoseEnd", "ShellBelly", "ShellBack", "BellyDoor_A", "BellyDoor_B", "Adapter")
SHARED = {"LegThigh": T.asset("LegThigh"), "LegShin": T.asset("LegShin"), "LegFoot": T.asset("LegFoot"), "BellyRing": J.asset("BellyRing")}


def asset(part):
    return SHARED.get(part) or f"SM_Tamandua_{part}"


def fin_piece(k):
    """A peça do radiador k (0 a 12): as alturas são iguais dos dois lados do meio."""
    return f"Fin_{min(k, FINS - 1 - k) + 1}"


def fin_z(k, out):
    """Onde o radiador k fica na treliça: `out` de 0 (juntos) a 1 (abertos)."""
    a = FIN_AT[0] + (FIN_AT[1] - FIN_AT[0]) * k / (FINS - 1)
    return FIN_PACK + (a - FIN_PACK) * out


def ship(x, y, z):
    """Do sistema do chão para o da nave."""
    return (GROUND - z, y, x + ZB)


_SECTION = {}


def section(z):
    key = round(z, 5)
    if key not in _SECTION:
        _SECTION[key] = tuple(J.curve(PROFILE, min(max(z, 0.0), LENGTH), i) for i in range(3))
    return _SECTION[key]


def point(z, t, off=0.0, scale=1.0):
    return J.superellipse(section(z), z, t, off, scale, POWER)


def angle_at(z, x):
    _, top, bottom = section(z)
    return math.acos(math.copysign((abs(x) / (bottom if x > 0 else top)) ** (POWER / 2), x))


def sockets(part):
    """Nome -> (posição, yaw em graus)."""
    if part == "Body":
        out = {"Neck": (ship(SHOULDER[0], 0.0, SHOULDER[1]), 0.0), "Boom": (ship(FRAME_X[0], 0.0, BOOM_Z), 0.0), "Antenna": (ship(ANTENNA[0], 0.0, ANTENNA[1]), 0.0)}
        for s, a in ((1, 90.0), (-1, 270.0)):
            side = "A" if s > 0 else "B"
            out[f"Fan_{side}"] = (ship(FAN[0], s * FAN_Y, FAN[1]), a)
            for k, x in enumerate(LEG_X):
                out[f"Leg_{side}{k + 1}"] = (ship(x, s * HIP_Y, GROUND - T.HIP_X), a)
                out[f"Landing_{side}{k + 1}"] = (ship(ENGINE_X[k], s * ENGINE_Y, ENGINE_TOP - LANDER[1]), 0.0)
        for k in (1, 2):
            out[f"Hose_{k}"] = (ship(HOSE_X + HOSE_GAP * (k - 1.5), -2.30, HOSE_Z), 270.0)
        return out
    if part == "Boom":
        out = {f"Fin_{k + 1:02d}": ((-BOOM_TOP, (k - (FINS - 1) / 2) * FIN_DY, fin_z(k, 1.0)), 0.0) for k in range(FINS)}
        out["Stand"] = ((STAND_DROP, 0.0, STAND_AT), 0.0)
        return out
    if part == "ShellBelly":
        return {n: ((BOTTOM, 0.0, BAY_AT), 0.0) for n in ("BellyDoor_A", "BellyDoor_B", "BellyRing")}
    return {"Neck": {"Snout": ((0.0, 0.0, NECK), 0.0)}, "Snout": {"Drill": ((0.0, 0.0, SNOUT), 0.0)}, "Drill": {"Bit": ((-MAST_OFF - 0.08, 0.0, BIT_UP), 0.0)}, "HoseEnd": {"Hose": ((0.30, 0.0, 0.0), 0.0)},
            "Adapter": {"Ship": ((-FACE_X, 0.0, ADAPTER_H), 0.0)}}.get(part, {})


def tank_volume(r, length):
    return math.pi * r * r * (length - 2 * r) + 4 / 3 * math.pi * r ** 3


def production():
    """(gelo em kg, ar em kg, energia em MWh, dias) para encher os tanques de um Teiú."""
    ch4 = PROPELLANT / (1 + MIX)
    ice, co2, split = ch4 * 36 / 16, ch4 * 44 / 16, ch4 * 72 / 16                 # CO2 + 2 H2O -> CH4 + 2 O2; a água é quebrada duas vezes
    mwh = (split * 5.6 + ice * 1.2 + PROPELLANT * 1.0) / 1000
    return ice, co2, mwh, mwh * 1000 / POWER_KW / 24


def check():
    e = []
    ch4 = PROPELLANT / (1 + MIX)
    for name, need in (("lox", (PROPELLANT - ch4) / DENSITY["lox"]), ("ch4", ch4 / DENSITY["ch4"])):
        if tank_volume(*TANKS[name][1:]) < need * 1.03:
            e.append(f"o tanque de {name} tem {tank_volume(*TANKS[name][1:]):.1f} m³, e precisa de {need * 1.03:.1f}")
    if 32.0 / 16 * 2 * ch4 < PROPELLANT - ch4:
        e.append("a química não faz oxigênio que chegue")
    if production()[3] > 330:
        e.append("leva tempo demais")
    if BOTTOM - BAY_DEPTH < GROUND - KEEL + 0.05:
        e.append("o vão do casulo bate no quadro")
    if ship(FRAME_X[0], 0, 0)[2] - (BOOM_OUT - BOOM_SLIDE) - REACTOR[1] - 0.30 < 0.20:
        e.append("o reator recolhido sai do casulo")
    if ship(SHOULDER[0], 0, 0)[2] + NECK + SNOUT + MAST_BASE > LENGTH - 0.20:
        e.append("a broca esticada sai do casulo")
    if abs((BAY_AT - BAY_ROWS * TILE_Z / 2) / TILE_Z % 1) > 1e-6 or abs(LENGTH / TILE_Z % 1) > 1e-6:
        e.append("as telhas do casulo não fecham")
    if sum(MASS.values()) > T.J.TEIU:
        e.append("mais pesado que a carona do Teiú")
    if ADAPTER_H + LENGTH + TIP > S.PARTS["Fairing"][0] - 0.5:
        e.append("comprido demais para a carenagem")
    if e:
        raise ValueError("tamandua_params: " + "; ".join(e))


check()

if __name__ == "__main__":
    print("gelo %.0f kg, ar %.0f kg, %.0f MWh, %.0f dias" % production())
    print("tanques: " + ", ".join(f"{n} {tank_volume(r, l):.1f} m³" for n, (_, r, l) in TANKS.items()), "; braço", [round(a, 1) for a in ARM_OPEN], "; radiadores", FIN_H)
