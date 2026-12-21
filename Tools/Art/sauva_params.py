"""Medidas da Saúva, o cargueiro de contêineres, em metros.

Fonte única para o gerador (build_sauva.py) e para a verificação na Unreal (import_to_unreal.py). Regras em docs/Arte/ContratoDeModelagem.md, seção Saúva.

Uma espinha fina de treliça que carrega seis contêineres trocáveis, maiores que ela, em dois anéis de três. Embaixo, o módulo de propulsão: o motor, quatro
tanques de hipergólico e o anel dos jatos; em cima, a cabeça preta com as câmeras de aproximação e o encaixe de acoplamento. Abastece estações em órbita
baixa e queima na volta, com os contêineres vazios e o lixo. Viaja na carenagem do Jaburu, presa no adaptador de carga dele.
z = 0 é o plano do anel que prende no adaptador; +X é a frente, para onde apontam as antenas.
"""

import math

import jaburu_params as J

# O espaço na carenagem do Jaburu: o raio interno, menos 10 cm de folga, e onde o trecho reto acaba (contado do topo do colar)
ENVELOPE_R = J.R_HEAD - J.FAIRING_WALL - 0.10
ENVELOPE_H = J.FAIRING_CYL


def fairing_r(z):
    """O raio interno da carenagem do Jaburu na altura z: o pescoço abre de 1,52 m a 2,75 m nos primeiros 3,2 m (a mesma curva do build_jaburu)."""
    za = J.FAIRING_FLARE
    if z <= 0.12:
        return J.R - J.FAIRING_WALL
    f = min(1.0, (z - 0.12) / (za - 0.12))
    return J.R + (J.R_HEAD - J.R) * (3 * f * f - 2 * f ** 3) - J.FAIRING_WALL


# O anel que prende no adaptador do Jaburu (o topo dele vai de 0,84 a 1,00 m de raio) e a treliça em cone até o quadro dos tanques
RING = (0.84, 1.02, 0.12)               # raio de dentro, de fora e altura
FRAME_R, FRAME_Z = 1.22, 1.70           # o quadro de baixo dos tanques
DECK_R, DECK_Z, DECK_H = 1.43, 3.05, 0.22       # o anel dos jatos, em cima da propulsão
ENGINE, GIMBAL_Z = (0.80, 1.15), 2.15   # diâmetro da saída e comprimento pedido ao gerador de motores; altura do gimbal
ENGINE_DROP = 1.316                     # do gimbal à saída do bocal, como o gerador de motores o faz (o comprimento pedido não conta a cabeça)
TANKS = (4, 0.82, 2.48, 0.50)           # quantos, raio do círculo, altura do centro e raio de cada um

# A espinha e os contêineres
SPINE_W = 0.70                          # a largura da treliça quadrada
CONTAINER = (1.45, 1.95, 2.95)          # para fora, em volta e de altura
CONTAINER_R = 1.50                      # do eixo ao centro de cada contêiner
RING1_Z = DECK_Z + DECK_H + 0.18 + CONTAINER[2] / 2                    # o centro do anel de baixo
RING2_Z = RING1_Z + CONTAINER[2] + 0.25
CONTAINER_YAWS = (0.0, 120.0, 240.0, 60.0, 180.0, 300.0)               # os três de baixo e os três de cima
GRIP_DZ = 1.10                          # as garras, acima e abaixo do centro de cada contêiner

# A cabeça e o encaixe
HEAD = [(9.85, 0.80), (10.00, 0.95), (10.35, 0.95), (10.75, 0.70)]   # (altura, raio)
HEAD_TOP = HEAD[-1][0]
DOCK_R, DOCK_TOP = 0.62, 0.44

# Os painéis-folha: um braço sai do anel dos jatos até o cotovelo, por fora dos contêineres; a folha dobra para cima, colada neles, e abre para fora
WING_YAWS = (0.0, 180.0)
WING_ELBOW = 2.38                       # o raio do cotovelo
LEAF = (5.00, 1.80)                     # comprimento e largura da folha
LEAF_STALK = 0.40                       # do cotovelo ao começo da lâmina

RCS_YAWS = (45.0, 135.0, 225.0, 315.0)
RCS_HEAD_Z = 10.18                      # os jatos da cabeça, para frear na aproximação
VENT_YAWS = (90.0, 270.0)

MASS = {"dry": 2400, "propellant": 1100, "cargo": 3500}        # kg; a carga são os seis contêineres cheios
ENGINE_ISP = 320
ROCKET_PAYLOAD = J.PAYLOAD              # 7 t a 200 km

CONTAINERS = ("Pressurized", "Livery", "Tank", "Open")         # os tipos: branco, na cor da empresa, tanque amarelo e aberto verde
PIECES = ("Body", "Engine", "WingArm", "WingLeaf", *(f"Container_{c}" for c in CONTAINERS))


def asset(part):
    return f"SM_Sauva_{part}"


def ring_sockets(name, yaws, r, z, start=1):
    return {f"{name}_{k + start}": ((r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), z), a % 360.0) for k, a in enumerate(yaws)}


def container_at(k):
    """(posição do centro, yaw) do contêiner k, de 0 a 5."""
    a = CONTAINER_YAWS[k]
    z = RING1_Z if k < 3 else RING2_Z
    return (CONTAINER_R * math.cos(math.radians(a)), CONTAINER_R * math.sin(math.radians(a)), z), a


def sockets(part):
    """Nome -> (posição, yaw em graus)."""
    if part == "Body":
        zc = DECK_Z + DECK_H / 2
        return {"Engine_00": ((0.0, 0.0, GIMBAL_Z), 0.0), "Dock": ((0.0, 0.0, HEAD_TOP), 0.0),
                **{f"Container_{k + 1}": container_at(k) for k in range(6)},
                **{f"Wing_{c}": s for c, s in zip("AB", ring_sockets("Wing", WING_YAWS, DECK_R + 0.04, zc).values())},
                **ring_sockets("Rcs", RCS_YAWS, DECK_R + 0.05, zc), **ring_sockets("Rcs", RCS_YAWS, head_r(RCS_HEAD_Z) + 0.04, RCS_HEAD_Z, 5),
                **ring_sockets("Vent", VENT_YAWS, DECK_R + 0.11, zc - 0.05)}
    if part == "Engine":
        return {"Exhaust": ((0.0, 0.0, -ENGINE_DROP), 0.0)}
    if part == "WingArm":
        return {"Leaf": ((WING_ELBOW - DECK_R - 0.04, 0.0, 0.0), 0.0)}
    return {}


def head_r(z):
    """O raio da cabeça, por interpolação linear do perfil (para os sockets; o casco usa a curva suave)."""
    for (z0, r0), (z1, r1) in zip(HEAD, HEAD[1:]):
        if z <= z1:
            return r0 + (r1 - r0) * (z - z0) / (z1 - z0)
    return HEAD[-1][1]


WING_FOLD = -90.0                       # graus em torno do Y local da folha, dobrada; aberta, zero


def delta_v(cargo=None):
    dry = MASS["dry"] + (MASS["cargo"] if cargo is None else cargo)
    return ENGINE_ISP * 9.80665 * math.log((dry + MASS["propellant"]) / dry)


def container_volume():
    w, d, h = CONTAINER
    return 6 * w * d * h


def check():
    e = []
    w, d, h = CONTAINER
    if CONTAINER_R - w / 2 < SPINE_W / math.sqrt(2) + 0.12:
        e.append("os contêineres batem na espinha")
    a = math.radians(120.0)
    corner = (CONTAINER_R - w / 2, d / 2)
    x = corner[0] * math.cos(-a) - corner[1] * math.sin(-a)
    y = corner[0] * math.sin(-a) + corner[1] * math.cos(-a)
    if x > CONTAINER_R - w / 2 - 0.05 and abs(y) < d / 2 + 0.05:
        e.append("dois contêineres do mesmo anel se tocam")
    if WING_ELBOW < CONTAINER_R + w / 2 + 0.15:
        e.append("a folha dobrada encosta nos contêineres")
    if math.hypot(WING_ELBOW + 0.03, LEAF[1] / 2) > ENVELOPE_R:
        e.append("a folha dobrada não cabe na carenagem")
    if math.hypot(CONTAINER_R + w / 2, d / 2) > ENVELOPE_R:
        e.append("os contêineres não cabem na carenagem")
    if RING1_Z - h / 2 < J.FAIRING_FLARE:
        e.append("os contêineres de baixo descem até o pescoço da carenagem")
    if RING2_Z + h / 2 > HEAD[0][0] - 0.15 or DECK_Z + DECK_H / 2 + LEAF_STALK + LEAF[0] > HEAD[0][0]:
        e.append("os contêineres de cima ou a folha dobrada chegam à cabeça")
    if HEAD_TOP + DOCK_TOP > ENVELOPE_H:
        e.append("mais alta que o trecho reto da carenagem do Jaburu")
    if GIMBAL_Z - ENGINE_DROP < RING[2] + 0.5:
        e.append("o bocal desce até o anel do adaptador")
    if sum(MASS.values()) > ROCKET_PAYLOAD:
        e.append("pesada demais para o Jaburu")
    if e:
        raise ValueError("sauva_params: " + "; ".join(e))


check()
