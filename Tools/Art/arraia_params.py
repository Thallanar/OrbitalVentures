"""Medidas da Arraia, o avião espacial do turismo, em metros.

Fonte única para o gerador (build_arraia.py) e para a verificação na Unreal (import_to_unreal.py). Regras em docs/Arte/ContratoDeModelagem.md, seção
Arraia.

Um corpo achatado que vira asa, como o peixe: 13 m de comprimento e 11,5 m de envergadura, com a barriga de telhas pretas, as pontas das asas
curvadas para as costas e duas derivas. Leva 6 turistas e 2 pilotos à órbita baixa e volta planando até a pista. Sobe à mostra na ponta do Tucano 2,
num adaptador de treliça, com a porta dos passageiros de frente para a torre.

Os modelos têm +Z no eixo do foguete: a Arraia fica em pé, com o nariz em +Z, a barriga em +X e as costas em −X (o lado da torre). z = 0 é o plano
da cauda. Na pista, o código a deita de barriga: o chão fica no plano x = GROUND_X, com o trem baixado.

O desenho é feito no sistema do estudo (X para o nariz, Z para cima, com o chão em Z = 0) e levado ao da peça por `to_model`.
"""

import math

import launchpad_params as L
import tucano_params as TU

LENGTH, Z0 = 13.0, 1.75         # o comprimento e a altura do meio do corpo sobre o chão, com o trem baixado
GROUND_X = Z0                   # na pista, o chão fica neste x da peça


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


half = shape([(0.0, 0.15), (0.06, 0.95), (0.22, 1.55), (0.45, 2.75), (0.68, 5.1), (0.80, 5.75), (0.90, 4.6), (1.0, 2.0)])      # meia largura, do nariz (u = 0) à cauda
thick = shape([(0.0, 0.10), (0.08, 0.62), (0.28, 1.18), (0.55, 1.12), (0.8, 0.62), (1.0, 0.16)])


def study(u, v, top, off=0.0):
    """Um ponto da pele no sistema do estudo: `u` do nariz à cauda, `v` de −1 a 1 na largura, `top` para as costas."""
    s = max(0.05, half(u))
    hull = max(0.0, 1 - min(1.0, abs(v) * s / 1.95) ** 2.2) ** 1.35         # o corpo, no meio, que encosta na asa sem quina
    wing = 0.13 * (1 - abs(v) ** 3)
    h = thick(u) * hull + wing
    tip = 0.75 * max(0.0, abs(v) * s - 3.2) ** 2 / 6.5                      # as pontas curvadas para cima
    return (LENGTH * (0.5 - u) - 0.9 * (abs(v) * s / 5.75) ** 2, v * s, Z0 + tip + (h + off if top else -0.42 * h - off))


def to_model(p):
    """Do estudo para a peça: o nariz para +Z, as costas para −X."""
    x, y, z = p
    return (-(z - Z0), y, x + LENGTH / 2)


def point(u, v, top, off=0.0):
    return to_model(study(u, v, top, off))


def mid(u, v):
    """O meio da espessura, na peça."""
    a, b = point(u, v, True), point(u, v, False)
    return tuple((p + q) / 2 for p, q in zip(a, b))


def u_at(z):
    """O u da linha do meio na altura z da peça."""
    return 0.5 - (z - LENGTH / 2) / LENGTH


# O adaptador no Tucano 2 e a porta, na altura do braço da torre
TUCANO = TU.VERSIONS[1]
TUCANO_TOP = TU.REST + sum(h for p, (h, _) in TU.PARTS.items() if p != "Fairing")     # o topo do Avionics, a 50 m do plano dos bocais
ADAPTER_H = 1.50
SHIP_Z = TUCANO_TOP + ADAPTER_H                 # a cauda da Arraia na plataforma
ADAPTER_RING = (0.50, 0.72, 0.10)               # o anel de baixo, no flange do Avionics (0,50 a 0,70 m)
ADAPTER_POINTS = (1.50, 0.90)                   # as duas ferragens de cada lado, em y, no plano da cauda
HATCH_Z = TU.ARM_FAIRING_Z - SHIP_Z             # a porta fica na altura do braço da carenagem do Tucano
HATCH = (0.90, 1.30)                            # largura e altura (ao longo do corpo)
FIN_V = 0.33                                    # a raiz das derivas, por dentro dos elevons
DOCK_U = 0.235                                  # o encaixe de acoplamento, nas costas, atrás da cabine

# As peças que se movem
ELEVON = (2.20, 3.80, 0.75)                     # cada elevon: de y a y na borda de trás da asa, que é a dobradiça, e a corda, para trás dela
GEAR = {"GearNose": (4.2, 0.0), "GearMain_A": (-2.6, 1.0), "GearMain_B": (-2.6, -1.0)}      # x e y do estudo de cada perna, com a dobradiça em Z0 + 0.1
GEAR_WAY = {"GearNose": 1, "GearMain_A": -1, "GearMain_B": -1}   # para onde cada perna recolhe: a do nariz para a cauda (−Z), as de trás para o nariz (+Z),
                                                                 # sempre para onde o corpo é mais grosso
GEAR_SWING = 90.0                               # graus até a perna deitar dentro do corpo (veja GEAR_WAY)
WHEEL_R = 0.34
SWING = {"Elevon": 25.0, "Hatch": 100.0, "Door": 90.0}

# Os motores: dois, de escape e de manobra, que empurram para longe do foguete
ENGINES = (0.66, 0.92, 0.62)                    # diâmetro da saída, comprimento pedido e |y|
ENGINE_AT = (-5.85, 0.62)                       # x do gimbal no estudo e altura acima do meio do corpo
ENGINE_DROP = 0.92                              # do gimbal à saída do bocal, como o gerador de motores o faz
CHUTE = (-6.55, 1.10)                           # o paraquedas de frenagem: x no estudo e altura nas costas
CHUTE_TUBE = (0.225, 0.62)                      # o tubo onde ele viaja dobrado: raio de dentro e fundura, da boca (z = 0 do socket) para o nariz
CHUTE_BAG = (0.205, 0.10, 0.40)                 # a bolsa dele no tubo: raio, onde ela acaba (para dentro da boca) e comprimento
CHUTE_RISE = 2.2                                # graus: aberto, ele puxa um pouco para cima, em volta do gancho, e a boca não raspa na pista
CHUTE_R, CHUTE_LINE = 3.0, 14.0                 # o raio do velame aberto e o comprimento dos tirantes

MASS = {"dry": 11000, "propellant": 3000, "crew": 1200}         # kg: 6 turistas e 2 pilotos, com a bagagem e o que consomem
ENGINE_ISP = 310
ADAPTER_MASS = 600

# O braço da tripulação, na plataforma do Tucano, no lugar do braço da carenagem
CREW_ARM = "SM_LaunchPad_Tucano_CrewArm"


def hatch_center():
    return point(u_at(HATCH_Z), 0.0, True)


def crew_arm_length():
    """Até 12 cm das costas, no ponto mais saliente na altura do fole do braço (as costas são abauladas acima da porta)."""
    back = min(point(u_at(HATCH_Z + dz / 10), v / 10, True)[0] for dz in range(-14, 19) for v in range(-3, 4))
    return -L.TOWER_FACE_X + back - 0.12


def trailing(y):
    """O ponto da borda de trás da asa a |y| do meio, na peça: onde a meia largura do corpo vale y, entre a ponta (u = 0,8) e a cauda."""
    lo, hi = 0.80, 1.0
    for _ in range(50):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if half(m) > abs(y) else (lo, m)
    return point((lo + hi) / 2, 1.0 if y > 0 else -1.0, True)


def surface_at(y, z, top, off=0.0):
    """O ponto da pele em (y, z) da peça, nas costas ou na barriga."""
    u = 1 - (z - LENGTH / 2 + LENGTH / 2 + 0.9 * (abs(y) / 5.75) ** 2) / LENGTH
    u = min(1.0, max(0.0, u))
    return point(u, max(-1.0, min(1.0, y / max(0.05, half(u)))), top, off)


def elevon_axis(s):
    """As duas pontas da dobradiça do elevon do lado `s`, na borda de trás da asa: a peça gira em torno da linha entre elas."""
    return trailing(s * ELEVON[0]), trailing(s * ELEVON[1])


def wells():
    """O vão de cada perna do trem na barriga, na peça: (y0, y1, z0, z1), para o lado em que ela recolhe."""
    out = {}
    for name in GEAR:
        _, y, z = gear_pivot(name)
        out[name] = (y - 0.42, y + 0.42, z - 1.95, z + 0.10) if GEAR_WAY[name] > 0 else (y - 0.42, y + 0.42, z - 0.10, z + 1.95)
    return out


def door_hinge(name, side):
    """A dobradiça de uma porta do vão `name`, na borda do lado `side` (A, +Y; B, −Y), rente à barriga."""
    y0, y1, z0, z1 = wells()[name]
    y = y1 if side == "A" else y0
    belly = max(surface_at(y0 + (y1 - y0) * a / 6, z0 + (z1 - z0) * b / 8, False, 0.05)[0] for a in range(7) for b in range(9))      # a porta é plana: rente ao ponto mais baixo
    return (belly, y, z0)


def gear_pivot(name):
    x, y = GEAR[name]
    return to_model((x, y, Z0 + 0.1))


def engine_spots():
    x, dz = ENGINE_AT
    return [to_model((x, s * ENGINES[2], Z0 + dz)) for s in (1, -1)]


def chute_spot():
    x, dz = CHUTE
    return to_model((x, 0.0, Z0 + dz))


DOOR = (0.42, 2.05)                             # cada porta do vão: largura e comprimento
PIECES = ("Body", "Engine", "Elevon_A", "Elevon_B", "GearNose", "GearMain", "GearDoor_A", "GearDoor_B", "Hatch", "ChuteCap", "ChuteBag", "ChutePilot", "Chute", "Adapter")


def asset(part):
    return f"SM_Arraia_{part}"


def sockets(part):
    """Nome -> (posição, yaw em graus)."""
    if part == "Body":
        out = {f"Engine_{k + 1}": (q, 0.0) for k, q in enumerate(engine_spots())}
        for c, s in (("A", 1), ("B", -1)):
            a, b = elevon_axis(s)
            out[f"Elevon_{c}"], out[f"ElevonAxis_{c}"] = (a, 0.0), (b, 0.0)
        out.update({n: (gear_pivot(n), 0.0) for n in GEAR})
        out.update({f"Door_{n}_{c}": (door_hinge(n, c), 0.0) for n in GEAR for c in "AB"})
        out["Hatch"] = (hatch_hinge(), 0.0)
        out["Chute"] = (chute_spot(), 0.0)
        out["Dock"] = (point(DOCK_U, 0.0, True, 0.10), 0.0)
        for k, (q, yaw) in enumerate(rcs_spots()):
            out[f"Rcs_{k + 1}"] = (q, yaw)
        return out
    if part == "Engine":
        return {"Exhaust": ((0.0, 0.0, -ENGINE_DROP), 0.0)}
    if part == "ChuteBag":                      # onde o extrator puxa a bolsa
        return {"Pilot": ((0.0, 0.0, 0.0), 0.0)}
    if part == "Chute":                         # no topo do velame, a bolsa vazia, ainda puxada pelo extrator
        return {"Bag": ((0.0, 0.0, -CHUTE_LINE - 1.82 - CHUTE_BAG[2] - 0.012), 0.0)}
    if part == "Adapter":
        return {"Ship": ((0.0, 0.0, ADAPTER_H), 0.0)}
    return {}


def hatch_hinge():
    """A dobradiça da porta, na borda de cima (para o nariz), nas costas."""
    return point(u_at(HATCH_Z + HATCH[1] / 2), 0.0, True, 0.02)


def rcs_spots():
    """Os jatos do nariz, três de cada lado, nas costas: (posição, yaw para fora)."""
    return [(point(0.055 + 0.018 * k, s * 0.72, True, 0.002), 90.0 if s > 0 else 270.0) for s in (1, -1) for k in range(3)]


def delta_v():
    dry = MASS["dry"] + MASS["crew"]
    return ENGINE_ISP * 9.80665 * math.log((dry + MASS["propellant"]) / dry)


def check():
    e = []
    if sum(MASS.values()) + ADAPTER_MASS > TUCANO.payload:
        e.append("pesada demais para o Tucano 2")
    if not 0.40 < u_at(HATCH_Z) < 0.80:
        e.append("a porta não fica no corpo, na altura do braço da torre")
    if crew_arm_length() < 6.0:
        e.append("o braço da tripulação ficou curto demais")
    if e:
        raise ValueError("arraia_params: " + "; ".join(e))


check()
