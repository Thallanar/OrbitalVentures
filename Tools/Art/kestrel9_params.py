"""Medidas do Kestrel 9 e dos motores Harrier-1, em metros.

Fonte única para o gerador (build_kestrel9.py) e para a verificação na Unreal (import_to_unreal.py).
Os valores marcados como "dados" vêm de Source/VehicleSim/Public/Vehicle/ReferenceVehicles.h e não
podem mudar aqui sem mudar lá. Os demais são escolhas da arte, registradas em
docs/Arte/ContratoDeModelagem.md.

Convenções do contrato: +Z é o eixo do foguete, +X é a frente da peça, z = 0 é o plano de referência
inferior de cada peça.
"""

import math

# --- Dados (ReferenceVehicles.h) -------------------------------------------------------------------
DIAMETER = 3.66            # estágios 1 e 2
STAGE1_LENGTH = 41.2       # inclui interestágio e bocais
STAGE2_LENGTH = 12.6       # do plano de separação até a interface de carga
FAIRING_LENGTH = 13.1
FAIRING_DIAMETER = 3.66    # provisório, veja Pedidos no contrato
STAGE1_ENGINE_COUNT = 9
STAGE2_ENGINE_COUNT = 1

RADIUS = DIAMETER / 2.0

# --- Exportação ---------------------------------------------------------------------------------------
# A geometria é modelada no sistema de eixos da Unreal (+Z para cima, +X frente, +Y à direita).
# A Unreal espelha o Y do FBX ao importar, então a exportação espelha Y antes (malha, normais e sockets).
# Conferido pela verificação de import_to_unreal.py em 2026-11-30.
FBX_MIRROR_Y = True

# --- Escolhas da arte ------------------------------------------------------------------------------
SEGMENTS = 160             # divisões em volta do eixo dos estágios e da carenagem
ENGINE_SEGMENTS = 96       # divisões em volta do eixo dos motores
MAX_PROTRUSION = 0.10      # saliência máxima além do raio (dutos, conduítes)
EXIT_RING_DEPTH = 0.012     # anel de reforço na borda do bocal do Harrier-1

# Estágio 1, de baixo para cima
S1_HEATSHIELD_Z = 2.20     # placa de proteção térmica, fundo da estrutura dos motores
S1_GIMBAL_Z = 2.50         # plano dos pontos de gimbal (sockets Engine_NN)
S1_SKIRT_TOP_Z = 3.60      # topo da saia de motores, começo do tanque
S1_COMMON_DOME_Z = 13.40   # emenda entre o tanque de querosene (baixo) e o de oxigênio (cima)
INTERSTAGE_HEIGHT = 6.50
S1_INTERSTAGE_BOTTOM_Z = STAGE1_LENGTH - INTERSTAGE_HEIGHT   # 34,7 m: "fundo do interestágio"
S1_INTERSTAGE_WALL = 0.04
S1_TOP_DOME_RISE = 0.30    # domo do tanque, visível dentro do interestágio
S1_RING_RADIUS = 1.30      # raio do anel de 8 motores
S1_INTERSTAGE_FRAME_DEPTH = 0.08   # anéis de reforço por dentro do interestágio
S1_INTERSTAGE_STRINGERS = 32       # longarinas verticais por dentro do interestágio
S1_INTERSTAGE_CLEAR_RADIUS = RADIUS - S1_INTERSTAGE_WALL - S1_INTERSTAGE_FRAME_DEPTH  # vão livre para o bocal

# Casco: soldas entre os anéis do tanque e variação de rugosidade por painel
WELD_PITCH = 2.6           # altura de um anel de tanque
WELD_HALF_WIDTH = 0.012
WELD_DEPTH = 0.005
PANEL_SEED = 9             # semente da variação por painel (cor de vértice R, 0 = sem variação)

# Estágio 2
S2_GIMBAL_Z = 0.0          # gimbal do motor de vácuo no plano de separação
S2_AFT_RING_TOP_Z = 0.40
S2_FWD_RING_BOTTOM_Z = STAGE2_LENGTH - 0.70
S2_ADAPTER_BASE_RADIUS = 1.50   # adaptador de carga: cone do convés até o flange
S2_ADAPTER_FLANGE_RADIUS = 0.66
S2_ADAPTER_FLANGE_Z = STAGE2_LENGTH - 0.02
S2_DECK_Z = STAGE2_LENGTH - 0.25
S2_BOLT_COUNT = 36

# Carenagem
FAIRING_CYL_HEIGHT = 6.20  # trecho cilíndrico antes da ogiva
FAIRING_NOSE_RADIUS = 0.30  # arredondamento da ponta
FAIRING_WALL = 0.05

# Faixas de pintura (slot Livery), como (z inicial, z final) em cada peça
S1_LIVERY_BANDS = [(30.2, 33.4), (37.4, 39.6)]
S2_LIVERY_BANDS = [(8.6, 10.6)]
FAIRING_LIVERY_BANDS = [(2.6, 4.8)]

# Conduíte externo (slot Dark), no lado −X, de z inicial a z final
RACEWAY_WIDTH = 0.26
RACEWAY_DEPTH = 0.08       # com a cabeça dos parafusos
S1_RACEWAY = (S1_SKIRT_TOP_Z + 0.3, S1_INTERSTAGE_BOTTOM_Z - 0.2)
S2_RACEWAY = (S2_AFT_RING_TOP_Z + 0.3, S2_FWD_RING_BOTTOM_Z - 0.3)

# --- Detalhes do casco (repasse de 23/12/2026) ---------------------------------------------------------
# Ângulos em graus a partir de +X, no sentido anti-horário visto de cima. A plataforma ocupa: as garras a 45°, 135°, 225° e 315° (até z = 3,3),
# os mastros da cauda a 140° e 220° (z = 4,5) e os dois braços da torre a 180° (z = 46,1 e 60,1), do lado do conduíte.
S1_WELL_RADIUS = 0.455     # cada motor sai de um poço na placa térmica, por onde a turbobomba também passa
S1_WELL_TOP_Z = S1_GIMBAL_Z    # o teto do poço, onde o motor se prende
S2_AFT_INNER_RADIUS = 1.50     # a traseira do estágio 2 é rebaixada: por dentro do anel, o cone de empuxo e as garrafas de hélio
S2_AFT_DECK_Z = 0.38
TSM_PLATES = (140.0, 220.0)    # placas umbilicais do estágio 1, de frente para os mastros da cauda
TSM_PLATE_Z = 4.5
ARM_PLATE_Z = 4.9              # no estágio 2, de frente para o braço de baixo, uma de cada lado do conduíte
ARM_FAIRING_PLATE_Z = 6.3      # na carenagem, de frente para o braço de cima, uma em cada metade
CLAMP_ANGLES = (45.0, 135.0, 225.0, 315.0)
VENT_DROP, VENT_OUT = 0.17, 0.04   # a saída de um respiro: abaixo do centro da chapa e para fora do casco
RCS_OUT = 0.07
S1_VENTS = {"Vent_1": (100.0, 34.00), "Vent_2": (280.0, 34.00)}      # os do oxigênio, que ferve; o querosene só tem válvula de alívio
S2_VENTS = {"Vent_1": (100.0, 11.25), "Vent_2": (280.0, 11.25)}
S2_RCS = {"Rcs_1": (45.0, 11.25), "Rcs_2": (135.0, 11.25), "Rcs_3": (225.0, 11.25), "Rcs_4": (315.0, 11.25)}


def hull_sockets(stage):
    """Nome -> ((x, y, z), yaw em graus) dos respiros e dos jatos de manobra de um estágio."""
    vents, jets = (S1_VENTS, {}) if stage == 1 else (S2_VENTS, S2_RCS)
    out = {}
    for spots, off, drop in ((vents, VENT_OUT, VENT_DROP), (jets, RCS_OUT, 0.0)):
        for name, (deg, z) in spots.items():
            a, r = math.radians(deg), RADIUS + off
            out[name] = ((r * math.cos(a), r * math.sin(a), z - drop), deg)
    return out


class Engine:
    """Perfil de um motor, com o gimbal em z = 0 e o bocal descendo em −Z."""

    def __init__(self, name, exit_diameter, gimbal_to_exit, extension_start=None):
        self.name = name
        self.exit_radius = exit_diameter / 2.0
        self.exit_z = -gimbal_to_exit
        self.extension_start = extension_start  # z onde começa a extensão do bocal, se houver

    mount_radius = 0.12
    mount_top_z = 0.35
    chamber_radius = 0.21
    chamber_top_z = -0.05
    chamber_bottom_z = -0.50
    throat_z = -0.75
    throat_radius = 0.12
    wall = 0.012


HARRIER1 = Engine("Harrier1", exit_diameter=0.86, gimbal_to_exit=2.50)
HARRIER1_VAC = Engine("Harrier1Vac", exit_diameter=3.20, gimbal_to_exit=5.50, extension_start=-1.70)


def stage1_engine_positions():
    """(x, y) de Engine_00 a Engine_08: o central, depois o anel no sentido anti-horário visto de
    cima, a partir de +X, no sistema de eixos da Unreal."""
    positions = [(0.0, 0.0)]
    for i in range(STAGE1_ENGINE_COUNT - 1):
        a = 2.0 * math.pi * i / (STAGE1_ENGINE_COUNT - 1)
        positions.append((S1_RING_RADIUS * math.cos(a), S1_RING_RADIUS * math.sin(a)))
    return positions


def check():
    """Restrições do contrato que dá para conferir só com os números."""
    errors = []
    e = HARRIER1
    if (e.exit_radius + e.wall + EXIT_RING_DEPTH) * 2 > 0.92 + 1e-9:
        errors.append("bocal do Harrier-1 passa de 0,92 m")
    if S1_RING_RADIUS + e.exit_radius > RADIUS:
        errors.append("anel de motores passa do diâmetro do estágio")
    chord = 2 * S1_RING_RADIUS * math.sin(math.pi / (STAGE1_ENGINE_COUNT - 1))
    if chord < 2 * e.exit_radius:
        errors.append("bocais do anel se tocam")
    if S1_RING_RADIUS < 2 * e.exit_radius:
        errors.append("bocais do anel tocam o central")
    if abs(S1_GIMBAL_Z + e.exit_z) > 1e-9:
        errors.append("saída dos bocais do estágio 1 não está em z = 0")

    v = HARRIER1_VAC
    if v.exit_radius * 2 > 3.3 + 1e-9:
        errors.append("bocal do Harrier-1 Vac passa de 3,3 m")
    exit_abs = STAGE1_LENGTH + S2_GIMBAL_Z + v.exit_z
    if exit_abs < S1_INTERSTAGE_BOTTOM_Z + S1_TOP_DOME_RISE + 0.5 - 1e-9 or exit_abs < S1_INTERSTAGE_BOTTOM_Z + 0.5:
        errors.append(f"bocal do Harrier-1 Vac a {exit_abs - S1_INTERSTAGE_BOTTOM_Z:.2f} m do fundo do interestágio")
    if v.exit_radius + v.wall + 0.015 >= S1_INTERSTAGE_CLEAR_RADIUS:
        errors.append("bocal do Harrier-1 Vac encosta nos reforços do interestágio")
    if errors:
        raise ValueError("kestrel9_params: " + "; ".join(errors))


check()
