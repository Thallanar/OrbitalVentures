"""Medidas do Jacaré-açu, a nave da viagem a Marte, para seis astronautas, em metros.

Fonte única para o gerador (build_jacareacu.py) e para a verificação na Unreal (import_to_unreal.py). Regras em docs/Arte/ContratoDeModelagem.md,
seção Jacaré-açu.

Uma nave comprida e baixa que mora no espaço, montada em órbita com três módulos, cada um lançado numa Sucuri e levado ao lugar pela Capivara: a
cauda (os tanques e os motores), o meio (o resto do metano e a habitação, sob a couraça de tanques de água) e a cabeça (a cabine, os olhos e o
focinho). Fica em órbita de Marte: quem desce é o Teiú, que viaja preso na sela do dorso. +Z é o focinho, a barriga de telhas é +X e o dorso é −X.
z = 0 é a traseira da cauda, na nave montada; cada módulo tem a origem no próprio plano de trás.
"""

import math

import sucuri_params as S

POWER = 2.6                     # o expoente da seção (uma superelipse): 2 é uma elipse, e mais alto, mais quadrada
HALF, TOP, BOTTOM = 3.40, 3.00, 2.10            # a meia largura, o dorso e a barriga no trecho reto
REF_Z = 10.0                    # uma altura no trecho reto, onde os ângulos das telhas são medidos
# altura: (meia largura, dorso, barriga). Os pontos repetidos seguram a curva suave no trecho reto
PROFILE = [(0.0, (2.60, 2.00, 1.45)), (2.0, (3.05, 2.55, 1.80)), (4.5, (HALF, TOP, BOTTOM)), (5.0, (HALF, TOP, BOTTOM)), (31.3, (HALF, TOP, BOTTOM)),
           (31.9, (HALF, TOP, BOTTOM)), (34.5, (3.05, 2.55, 1.75)), (38.0, (2.05, 1.60, 1.15)), (41.0, (1.25, 0.92, 0.72)), (42.0, (0.80, 0.55, 0.45))]
LENGTH, TIP = 42.0, 0.28
MODULES = {"Tail": (0.0, 15.0), "Mid": (15.0, 30.0), "Head": (30.0, LENGTH)}
JOINTS = (15.0, 30.0)

# As faces de acoplamento entre os módulos: o encaixe fica no fundo de um rebaixo, e as bordas dos cascos se tocam
DOCK_R, DOCK_TOP, DOCK_GAP = 0.62, 0.44, 0.43
RECESS = DOCK_GAP / 2
FACE_X = -(TOP - BOTTOM) / 2    # o meio da seção, onde fica o encaixe
RIM = 0.93                      # até onde vai a borda da face, em fração da seção
COUPLINGS = ((1.75, "GlossSilver"), (-1.75, "Accent"))           # as linhas que passam de um módulo ao outro, em y: o metano e os cabos

# A traseira: os três motores em linha, no fundo de um vão
ENGINE = (1.25, 1.90)
ENGINE_DROP = 1.90
ENGINE_Y, ENGINE_X = (-1.42, 0.0, 1.42), -0.27
PLATE_Z, GIMBAL_Z = 0.72, 0.64

# As patas: quatro painéis solares, dois na cauda e dois no meio, cada um com quatro folhas em sanfona
WING_Z = {"Tail": 10.50, "Mid": 28.60}
WING_X, WING_OUT = FACE_X, 0.17                 # a altura do ombro e quanto o pivô sai do casco
PANEL_W, PANEL_L, PANEL_GAP, LEAVES = 1.90, 2.80, 0.050, 4
STEP = PANEL_L + PANEL_GAP
HINGE_FRONT, HINGE_BACK = 0.036, 0.056          # do meio da folha às dobradiças da frente e das costas
PANEL_MID = {1: 0.0, 2: -HINGE_FRONT, 3: HINGE_BACK, 4: -HINGE_FRONT}
PANEL_PIN = {1: HINGE_FRONT, 2: -HINGE_FRONT - HINGE_BACK, 3: HINGE_BACK + HINGE_FRONT}         # a dobradiça de fora, no sistema da folha
PANEL_FOLD = {1: 90.0, 2: -180.0, 3: 180.0, 4: -180.0}

# A sela do dorso, onde o Teiú viaja de barriga para baixo, preso pelo encaixe dela. Quatro almofadas se levantam até as telhas dele, e um apoio fixo, atrás,
# segura a cauda
SADDLE_Z, SADDLE = 24.60, (2.30, 3.60, 0.20)    # o meio, sobre a habitação (atrás dela fica o tanque), e a placa: em volta (Y), ao longo (Z), espessura
SADDLE_TOP = TOP + 0.62
LATCH_Y, LATCH_DZ, LATCH_H, CUSHION_R = 1.32, 1.35, 0.584, 0.09
REST_Z, REST_W = 16.25, 1.10    # o apoio de trás, sobre a primeira placa da crista
CREST_GAP = (SADDLE_Z - 2.05, SADDLE_Z + 2.05)  # o trecho sem a crista
GUEST_Z = (SADDLE_Z - 14.0, SADDLE_Z + 5.4)     # onde o Teiú, de uns 19 m, fica por cima do dorso: o encaixe dele é na cabine, para a frente
GUEST_X = -(SADDLE_TOP - 0.02)                  # nada da nave passa daqui, no trecho dele, a não ser o encaixe e as travas

# O encaixe da barriga, por onde a Capivara leva cada módulo nas costas: um vão no escudo térmico, coberto por duas portas de telhas. Elas recuam e correm
# para os lados, por baixo do casco, e o anel sai até o berço dela. Fechadas, ficam rentes. O vão tem 4 telhas por 4, e as telhas, o mesmo passo em todos
TILE_Z, TILE_COLS = 0.375, 26
BAY_ROWS, BAY_COLS = 4, 4
BAY_Z = {"Tail": 9.75, "Mid": 22.50, "Head": 31.125}            # o meio do vão, na nave montada
BAY_DEPTH, BAY_SHELF = 0.92, 0.27
DOOR_IN, DOOR_SIDE = 0.16, 0.75                 # quanto cada porta recua e depois corre
CARRY_GAP = 0.50                # da placa do berço à barriga: os encaixes dos outros berços, de 44 cm, passam por baixo
RING_R, RING_OUT, RING_IN, RING_H = (0.556, 0.625), CARRY_GAP - 0.161, -0.24, 0.65        # o anel: raios, a face para fora (na junta do berço) e recolhida

# A cabeça
EYE_Z, EYE_T, EYE_R = 35.60, 0.44, 0.66
PORT_Z, PORT_H = 32.55, 0.34    # o porto do dorso, para as naves da tripulação e para a Capivara: a altura e quanto o colar sai do casco
HATCH_Z, HATCH_X = 31.36, -0.80 # a porta da câmara de ar, no lado +Y
HATCH = (1.00, 1.30)            # em volta e ao longo
HATCH_OPEN = -110.0
WINDOWS_Z = tuple(32.55 + 0.85 * k for k in range(5))

# A antena de Marte, na cauda
ANTENNA_Z, ANTENNA_MAST, ANTENNA_DISH = 2.35, 0.50, 0.75

# Os adaptadores, que ficam no foguete: do suporte da Sucuri até a traseira de cada módulo. O módulo vai deslocado, com o meio da seção no eixo
ADAPTERS = {"AdapterTail": 2.10, "AdapterModule": 1.00}
ADAPTER_OF = {"Tail": "AdapterTail", "Mid": "AdapterModule", "Head": "AdapterModule"}
BASE_RING = (1.96, 2.24)        # o anel do suporte da carga, na Sucuri

# Massa, em kg, e os motores. Os 95 t vazios são os três módulos com tudo, água e mantimentos incluídos
DRY = {"Tail": 30000, "Mid": 43000, "Head": 22000}
PROPELLANT, TEIU, CREW = 400000, 40000, 6
ENGINE_ISP, MIX = 375, 3.6      # oxigênio por metano, em massa
DENSITY = {"lox": 1140.0, "ch4": 422.0}
WALL = 0.15                     # a parede: pele, isolamento e folga até o tanque
TAIL_TANK, MID_TANK = (1.60, 14.55), (15.45, 22.20)              # onde vão os tanques, dentro do casco
PROP_FILL = 0.94                # o que sobra depois dos fundos curvos e do espaço do gás

LEAF = tuple(f"WingPanel_{k}" for k in range(1, LEAVES + 1))
PIECES = ("Tail", "Mid", "Head", "Engine", "WingArm", *LEAF, "SaddleLatch", "Hatch", "Antenna", "BellyDoor_A", "BellyDoor_B", "BellyRing", *ADAPTERS)


def asset(part):
    return f"SM_JacareAcu_{part}"


def curve(profile, z, i):
    """A curva suave da medida `i` de um perfil de casco, reta onde dois pontos seguidos são iguais."""
    p = [(a, b[i]) for a, b in profile]
    for k, ((z0, r0), (z1, r1)) in enumerate(zip(p, p[1:])):
        if z <= z1:
            m0 = (p[k + 1][1] - p[k - 1][1]) / (p[k + 1][0] - p[k - 1][0]) if k else (r1 - r0) / (z1 - z0)
            m1 = (p[k + 2][1] - r0) / (p[k + 2][0] - z0) if k + 2 < len(p) else (r1 - r0) / (z1 - z0)
            if r0 == r1:        # o trecho reto fica reto
                return r0
            if k + 2 < len(p) and p[k + 2][1] == r1:
                m1 = 0.0
            if k and p[k - 1][1] == r0:
                m0 = 0.0
            h, t = z1 - z0, (z - z0) / (z1 - z0)
            return (2 * t ** 3 - 3 * t * t + 1) * r0 + (t ** 3 - 2 * t * t + t) * h * m0 + (3 * t * t - 2 * t ** 3) * r1 + (t ** 3 - t * t) * h * m1
    return p[-1][1]


_SECTION = {}


def section(z):
    """(meia largura, dorso, barriga) na altura z."""
    key = round(z, 5)
    if key not in _SECTION:
        _SECTION[key] = tuple(curve(PROFILE, min(max(z, 0.0), LENGTH), i) for i in range(3))
    return _SECTION[key]


def point(z, t, off=0.0, scale=1.0):
    """O ponto da pele na altura z e no ângulo t (0 na barriga, π no dorso), afastado `off` para fora."""
    return superellipse(section(z), z, t, off, scale)


def superellipse(sec, z, t, off=0.0, scale=1.0, power=POWER):
    """O ponto no ângulo t de uma seção (meia largura, dorso, barriga)."""
    half, top, bottom = sec
    half, top, bottom = half * scale, top * scale, bottom * scale
    c, s = math.cos(t), math.sin(t)
    a, e = (bottom if c > 0 else top), 2.0 / power
    x, y = a * math.copysign(abs(c) ** e, c), half * math.copysign(abs(s) ** e, s)
    if off:
        nx, ny = math.copysign(abs(x / a) ** (power - 1), x) / a, math.copysign(abs(y / half) ** (power - 1), y) / half
        n = math.hypot(nx, ny)
        x, y = x + off * nx / n, y + off * ny / n
    return (x, y, z)


def angle_at(z, x):
    """O ângulo t (de 0 a π, no lado +Y) em que a pele tem esse x."""
    _, top, bottom = section(z)
    return math.acos(math.copysign((abs(x) / (bottom if x > 0 else top)) ** (POWER / 2), x))


def side_y(z, x):
    return point(z, angle_at(z, x))[1]


def back_x(z, y):
    """O x da pele do dorso nesse y."""
    half, top, _ = section(z)
    return -top * (1 - (abs(y) / half) ** POWER) ** (1 / POWER)


def hatch_frame():
    """O ponto da pele no meio da porta e a direção para fora, em graus (a porta fica no trecho reto, e só gira em Z)."""
    t = angle_at(HATCH_Z, HATCH_X)
    p, q = point(HATCH_Z, t), point(HATCH_Z, t, 1.0)
    return p, math.degrees(math.atan2(q[1] - p[1], q[0] - p[0]))


HATCH_LIFT = 0.10               # a face da moldura, acima da pele


def ship_sockets(part):
    """Os sockets de um módulo no sistema da nave montada."""
    out = {}
    z0, z1 = MODULES[part]
    for name in ("BellyDoor_A", "BellyDoor_B", "BellyRing"):         # os três no meio do vão, na pele
        out[name] = ((BOTTOM, 0.0, BAY_Z[part]), 0.0)
    if part != "Tail":
        out["Dock_Rear"] = ((FACE_X, 0.0, z0 + RECESS), 0.0)
    if part != "Head":
        out["Dock_Front"] = ((FACE_X, 0.0, z1 - RECESS), 0.0)
        out["Next"] = ((0.0, 0.0, z1), 0.0)
        z = WING_Z[part]
        y = side_y(z, WING_X) + WING_OUT
        out["Wing_A"], out["Wing_B"] = ((WING_X, y, z), 90.0), ((WING_X, -y, z), 270.0)
    if part == "Tail":
        out.update({f"Engine_{k + 1}": ((ENGINE_X, y, GIMBAL_Z), 0.0) for k, y in enumerate(ENGINE_Y)})
        out["Antenna"] = ((-section(ANTENNA_Z)[1] - ANTENNA_MAST, 0.0, ANTENNA_Z), 180.0)
    if part == "Mid":
        out["Saddle"] = ((-SADDLE_TOP, 0.0, SADDLE_Z), 180.0)
        for k, (y, dz) in enumerate(((LATCH_Y, -LATCH_DZ), (LATCH_Y, LATCH_DZ), (-LATCH_Y, -LATCH_DZ), (-LATCH_Y, LATCH_DZ))):
            out[f"Latch_{k + 1}"] = ((-SADDLE_TOP + 0.02, y, SADDLE_Z + dz), 180.0)
    if part == "Head":
        out["Dock_Top"] = ((-section(PORT_Z)[1] - PORT_H, 0.0, PORT_Z), 180.0)
        (x, y, z), a = hatch_frame()
        t = math.radians(a)
        d, w = HATCH_LIFT + 0.035, -HATCH[0] / 2 - 0.05
        out["Hatch"] = ((x + d * math.cos(t) - w * math.sin(t), y + d * math.sin(t) + w * math.cos(t), z), a)
    return out


def sockets(part):
    """Nome -> (posição, yaw em graus), no sistema da peça."""
    if part in MODULES:
        z0 = MODULES[part][0]
        return {k: ((x, y, z - z0), a) for k, ((x, y, z), a) in ship_sockets(part).items()}
    if part == "Engine":
        return {"Exhaust": ((0.0, 0.0, -ENGINE_DROP), 0.0)}
    if part == "WingArm":
        return {"Panel_1": ((0.0, 0.0, 0.0), 0.0)}
    if part in LEAF[:-1]:
        k = int(part[-1])
        return {f"Panel_{k + 1}": ((STEP, 0.0, PANEL_PIN[k]), 0.0)}
    if part in ADAPTERS:
        return {"Ship": ((-FACE_X, 0.0, ADAPTERS[part]), 0.0)}
    return {}


def volume(z0, z1, n=200):
    """O volume útil do casco entre duas alturas, descontada a parede, em m³."""
    g = math.gamma
    k = g(1 + 1 / POWER) ** 2 / g(1 + 2 / POWER)
    out = 0.0
    for i in range(n):
        half, top, bottom = section(z0 + (z1 - z0) * (i + 0.5) / n)
        out += 2 * (half - WALL) * (top + bottom - 2 * WALL) * k * (z1 - z0) / n
    return out


def tanks():
    """(volume pedido de oxigênio, de metano, volume da cauda, volume do tanque do meio), em m³."""
    lox, ch4 = PROPELLANT * MIX / (1 + MIX) / DENSITY["lox"], PROPELLANT / (1 + MIX) / DENSITY["ch4"]
    return lox, ch4, volume(*TAIL_TANK) * PROP_FILL, volume(*MID_TANK) * PROP_FILL


def journey():
    """(m/s que a nave faz cheia com o Teiú, propelente que sobra depois de 3.600 m/s, m/s da volta sem ele)."""
    ve, dry = ENGINE_ISP * 9.80665, sum(DRY.values())
    m0 = dry + TEIU + PROPELLANT
    left = m0 / math.exp(3600 / ve) - dry - TEIU
    return ve * math.log(m0 / (dry + TEIU)), left, ve * math.log((dry + left) / dry)


def check():
    e = []
    lox, ch4, tail, mid = tanks()
    if lox + ch4 > tail + mid:
        e.append(f"o propelente pede {lox + ch4:.0f} m³, e os tanques têm {tail + mid:.0f}")
    if lox > tail:
        e.append("o oxigênio não cabe na cauda")
    if SADDLE_Z - DOCK_R - 0.3 < MID_TANK[1]:
        e.append("a sela fica sobre o tanque, e não sobre a habitação")
    if GUEST_Z[1] > PORT_Z - 1.2:
        e.append("o Teiú preso tapa o porto da cabeça")
    if journey()[2] < 1800:
        e.append("não sobra propelente para a volta")
    if max(DRY.values()) > S.PAYLOAD:
        e.append("um módulo é pesado demais para a Sucuri")
    for part, z in BAY_Z.items():
        z0, z1 = MODULES[part]
        lo, hi = z - BAY_ROWS * TILE_Z / 2, z + BAY_ROWS * TILE_Z / 2
        if abs((lo - z0) / TILE_Z - round((lo - z0) / TILE_Z)) > 1e-6 or lo < max(z0 + RECESS + 0.1, 5.0) or hi > min(z1 - RECESS - 0.1, 31.9):
            e.append(f"o vão da barriga do módulo {part} sai das telhas ou do trecho reto")
    if ENGINE_Y[-1] - ENGINE_Y[-2] < ENGINE[0] + 0.10:
        e.append("os bocais se tocam")
    if GIMBAL_Z - ENGINE_DROP < -ADAPTERS["AdapterTail"] + 0.30:
        e.append("os bocais descem até o fundo do adaptador")
    for part, z in WING_Z.items():
        if z - STEP - 0.10 < max(5.0, MODULES[part][0]) or z + 0.4 > MODULES[part][1]:
            e.append(f"o painel dobrado sai do trecho reto do módulo {part}")
    if e:
        raise ValueError("jacareacu_params: " + "; ".join(e))


check()

if __name__ == "__main__":
    print("oxigênio %.0f m³, metano %.0f m³; cauda %.0f m³, tanque do meio %.0f m³" % tanks())
    print("cheia com o Teiú: %.0f m/s; sobram %.0f kg; volta: %.0f m/s" % journey())
    print("habitação: %.0f m³ no meio e %.0f na cabeça" % (volume(MID_TANK[1] + 0.3, 29.6), volume(30.4, 38.0)))
