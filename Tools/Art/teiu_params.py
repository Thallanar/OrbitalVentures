"""Medidas do Teiú, a nave que desce em Marte com seis astronautas e os traz de volta ao Jacaré-açu, em metros.

Fonte única para o gerador (build_teiu.py) e para a verificação na Unreal (import_to_unreal.py). Regras em docs/Arte/ContratoDeModelagem.md, seção
Teiú.

Viaja de barriga para baixo na sela do Jacaré-açu, preso pelo mesmo encaixe de portas de telhas dos módulos dele. Freia no ar com a barriga, pousa com
os quatro motores dos ombros, de pé nas quatro patas, e sobe com o motor da cauda, com metano e oxigênio fabricados em Marte. +Z é o focinho, a barriga
é +X e o dorso é −X. z = 0 é a traseira. O casco usa as contas do jacareacu_params e as peças do croc_props.
"""

import math

import jacareacu_params as J
import sucuri_params as S

POWER = J.POWER
HALF, TOP, BOTTOM = 2.80, 2.30, 1.45
REF_Z = 10.0
FULL = (HALF, TOP, BOTTOM)
PROFILE = [(0.0, (1.75, 1.50, 0.95)), (1.6, (2.35, 1.95, 1.22)), (4.0, FULL), (4.4, FULL), (13.6, FULL), (14.0, FULL), (15.8, (2.15, 1.65, 1.10)),
           (17.3, (1.15, 0.80, 0.62)), (18.0, (0.62, 0.42, 0.35))]
LENGTH, TIP = 18.0, 0.22
FACE_X = -(TOP - BOTTOM) / 2
RIM = J.RIM

# O encaixe da barriga, igual ao dos módulos do Jacaré-açu: as mesmas telhas ao comprido, as mesmas folgas e o mesmo anel
TILE_Z, TILE_COLS = J.TILE_Z, 22
BAY_ROWS, BAY_COLS = J.BAY_ROWS, 4
BAY_AT = 12.75
BAY_DEPTH, BAY_SHELF, DOOR_IN, DOOR_SIDE = J.BAY_DEPTH, J.BAY_SHELF, J.DOOR_IN, J.DOOR_SIDE
CARRY_GAP, RING_R, RING_OUT, RING_IN, RING_H = J.CARRY_GAP, J.RING_R, J.RING_OUT, J.RING_IN, J.RING_H

# A traseira: o motor da subida, o mesmo do Jacaré-açu, no fundo de um vão
ENGINE, ENGINE_DROP, PLATE_Z, GIMBAL_Z, ENGINE_X = J.ENGINE, J.ENGINE_DROP, J.PLATE_Z, J.GIMBAL_Z, -0.27

# Os motores de pouso, dentro das naceles dos ombros: o bocal não sai dela, para o calor da entrada não o pegar
POD_Z, POD_Y, POD_R, POD_X = (4.55, 12.25), HALF + 0.46, 0.52, (-0.95, 0.80)
LANDER, POD_WALL = (0.60, 0.80), 0.07           # diâmetro da saída e comprimento do motor; a parede da nacele

# As patas: a coxa gira no quadril, a canela no joelho e a sapata no tornozelo, todas em torno do Z. Dobradas, ficam em pé ao lado do casco
LEG_Z = (3.60, 11.30)
HIP_X, HIP_OUT = -0.35, 0.22
KNEE = (2.25, 0.45)             # do quadril ao joelho, aberta: para fora e para cima
FOOT_OUT = 0.65                 # do joelho ao tornozelo, para fora
GROUND = 2.65                   # o chão, com as patas abertas: a barriga fica a 1,20 m
SOLE, FOOT_R = 0.21, 0.42
SHIN_DZ = -0.40                 # a canela corre ao lado da coxa
THIGH = math.hypot(*KNEE)
SHIN = math.hypot(FOOT_OUT, GROUND - SOLE - HIP_X + KNEE[1])
THIGH_OPEN = math.degrees(math.atan2(KNEE[1], KNEE[0]))
SHIN_ABS = -math.degrees(math.atan2(GROUND - SOLE - HIP_X + KNEE[1], FOOT_OUT))
LEG_OPEN = (THIGH_OPEN, SHIN_ABS - THIGH_OPEN, -90.0 - SHIN_ABS)              # graus em Z de cada junta, no lado +Y; no outro, com o sinal trocado
LEG_FOLDED = (90.0, -180.0, 90.0)

# A porta, no lado +Y, que abre para baixo e vira plataforma, e a escada, que gira de deitada no casco até o chão
HATCH_Z, HATCH_X, HATCH, HATCH_LIFT = 9.50, -0.95, (1.35, 1.00), 0.10
LADDER_Z, LADDER_X, LADDER_OUT, LADDER_L, LADDER_W = 8.38, -0.40, 0.12, 3.00, 0.42

# A cabeça
EYE_Z, EYE_T, EYE_R = 14.70, 0.50, 0.48
WINDOWS_Z = (12.05, 12.85, 13.65, 14.45)
WINDOW_R = 0.24

# O adaptador, que fica no foguete
ADAPTER_H, BASE_RING = 1.80, J.BASE_RING

# Massa, em kg. Chega a Marte com 40 t: a nave, a tripulação, a carga e o que gasta no pouso. O propelente da subida é feito lá
MASS = {"dry": 16000, "crew": 1000, "landing": 7200, "cargo": 15800}
ASCENT, ENGINE_ISP = 37300, 360
CREW = 6
WALL = 0.12
TANKS = (1.30, 7.60)            # onde vão os tanques, atrás da porta

PIECES = ("Body", "LegThigh", "LegShin", "LegFoot", "Hatch", "Ladder", "BellyDoor_A", "BellyDoor_B", "Adapter")
SHARED = {"Engine": J.asset("Engine"), "BellyRing": J.asset("BellyRing")}       # as peças do Jacaré-açu que ele usa


def asset(part):
    return SHARED.get(part) or f"SM_Teiu_{part}"


# A curva do casco é a do Jacaré-açu, com as medidas daqui
_SECTION = {}


def section(z):
    key = round(z, 5)
    if key not in _SECTION:
        _SECTION[key] = tuple(J.curve(PROFILE, min(max(z, 0.0), LENGTH), i) for i in range(3))
    return _SECTION[key]


def point(z, t, off=0.0, scale=1.0):
    return J.superellipse(section(z), z, t, off, scale)


def angle_at(z, x):
    _, top, bottom = section(z)
    return math.acos(math.copysign((abs(x) / (bottom if x > 0 else top)) ** (POWER / 2), x))


def side_y(z, x):
    return point(z, angle_at(z, x))[1]


def hatch_frame():
    t = angle_at(HATCH_Z, HATCH_X)
    p, q = point(HATCH_Z, t), point(HATCH_Z, t, 1.0)
    return p, math.degrees(math.atan2(q[1] - p[1], q[0] - p[0]))


HATCH_OPEN = -hatch_frame()[1]                  # aberta, a porta fica na horizontal com a nave pousada


def sockets(part):
    """Nome -> (posição, yaw em graus)."""
    if part == "Body":
        out = {"Engine": ((ENGINE_X, 0.0, GIMBAL_Z), 0.0)}
        for name in ("BellyDoor_A", "BellyDoor_B", "BellyRing"):
            out[name] = ((BOTTOM, 0.0, BAY_AT), 0.0)
        for k, z in enumerate(LEG_Z):
            for s, a in ((1, 90.0), (-1, 270.0)):
                side = "A" if s > 0 else "B"
                out[f"Leg_{side}{k + 1}"] = ((HIP_X, s * (HALF + HIP_OUT), z), a)
                out[f"Landing_{side}{k + 1}"] = ((POD_X[1] - 0.05, s * POD_Y, POD_Z[k]), 0.0)
        (x, y, z), a = hatch_frame()
        t, d, w = math.radians(a), HATCH_LIFT + 0.035, -HATCH[0] / 2 - 0.05
        out["Hatch"] = ((x + d * math.cos(t) - w * math.sin(t), y + d * math.sin(t) + w * math.cos(t), z), a)
        out["Ladder"] = ((LADDER_X, HALF + LADDER_OUT, LADDER_Z), 90.0)
        return out
    return {"LegThigh": {"Knee": ((THIGH, 0.0, SHIN_DZ), 0.0)}, "LegShin": {"Ankle": ((SHIN, 0.0, 0.0), 0.0)},
            "Adapter": {"Ship": ((-FACE_X, 0.0, ADAPTER_H), 0.0)}}.get(part, {})


# Onde ele fica no Jacaré-açu montado: o encaixe da barriga sobre o da sela
SEAT = (-(J.SADDLE_TOP + CARRY_GAP) - BOTTOM, 0.0, J.SADDLE_Z - BAY_AT)


def volume(z0, z1, n=200):
    g = math.gamma
    k = g(1 + 1 / POWER) ** 2 / g(1 + 2 / POWER)
    return sum(2 * (h - WALL) * (t + b - 2 * WALL) * k for h, t, b in (section(z0 + (z1 - z0) * (i + 0.5) / n) for i in range(n))) * (z1 - z0) / n


def journey():
    """(chegada em kg, m/s do pouso, m/s da subida, volume pedido na subida, volume dos tanques)."""
    ve, total = ENGINE_ISP * 9.80665, sum(MASS.values())
    up = MASS["dry"] + MASS["crew"]
    need = ASCENT * (J.MIX / (1 + J.MIX) / J.DENSITY["lox"] + 1 / (1 + J.MIX) / J.DENSITY["ch4"])
    return total, ve * math.log(total / (total - MASS["landing"])), ve * math.log((up + ASCENT) / up), need, volume(*TANKS) * J.PROP_FILL


def check():
    e = []
    total, down, up, need, have = journey()
    if total > J.TEIU:
        e.append("pesado demais para a carona")
    if down < 690 or up < 4090:
        e.append(f"faltam m/s: {down:.0f} no pouso e {up:.0f} na subida")
    if need > have:
        e.append(f"o propelente da subida pede {need:.0f} m³, e os tanques têm {have:.0f}")
    if SEAT[2] < J.GUEST_Z[0] or SEAT[2] + LENGTH + TIP > J.GUEST_Z[1] + 0.1:
        e.append("sai do espaço dele no dorso do Jacaré-açu")
    if POD_X[1] - GROUND > -1.2 or BOTTOM - GROUND > -1.1:
        e.append("perto demais do chão")
    lo = BAY_AT - BAY_ROWS * TILE_Z / 2
    if abs(lo / TILE_Z - round(lo / TILE_Z)) > 1e-6 or abs(LENGTH / TILE_Z - round(LENGTH / TILE_Z)) > 1e-6:
        e.append("o vão da barriga sai das telhas")
    if LADDER_X + LADDER_L > GROUND - 0.02 or LADDER_Z - LADDER_L < POD_Z[0] + POD_R + 0.10:
        e.append("a escada não cabe")
    if POD_Y - POD_R + POD_WALL < HALF:
        e.append("o casco entra na boca das naceles")
    if ENGINE_DROP - GIMBAL_Z > ADAPTER_H - 0.30:
        e.append("o bocal desce até o fundo do adaptador")
    if e:
        raise ValueError("teiu_params: " + "; ".join(e))


check()

if __name__ == "__main__":
    print("chega com %.0f kg; pouso %.0f m/s; subida %.0f m/s; %.0f m³ em %.0f" % journey())
    print("cabine: %.0f m³; coxa %.2f m, canela %.2f m; patas abertas %s" % (volume(7.8, 15.5), THIGH, SHIN, [round(a, 1) for a in LEG_OPEN]))
    a = J.LATCH_Y                               # a altura da almofada da sela que encosta nas telhas
    h = next(h / 1000 for h in range(300, 700) if min(math.hypot(point(REF_Z, t, 0.014)[0] - (BOTTOM + CARRY_GAP + J.SADDLE_TOP - (J.SADDLE_TOP - 0.02) - (h / 1000 - J.CUSHION_R)), point(REF_Z, t, 0.014)[1] - a) for t in (k / 2000 for k in range(3000))) < J.CUSHION_R + 0.004)
    print("altura da almofada da sela:", h)
