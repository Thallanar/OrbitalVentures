"""Medidas da plataforma de lançamento, em metros.

Fonte única para o gerador (build_launchpad.py) e para a verificação na Unreal (import_to_unreal.py).
A plataforma é feita para o Kestrel 9: as folgas vêm de kestrel9_params.py. Regras em
docs/Arte/ContratoDeModelagem.md, seção Plataforma de lançamento.

Eixos da cena: +X para leste, +Y para sul, +Z para cima (os do mundo do jogo). O pivô (0, 0, 0) é o
ponto de referência do foguete, o plano de saída dos bocais do estágio 1 no eixo, que coincide com a
origem do mundo. A torre fica a oeste (−X), do lado do conduíte do foguete, e a vala de chamas leva o
jato para leste (+X), para longe da torre.
"""

import math

import kestrel9_params as K

# --- Foguete --------------------------------------------------------------------------------------
ROCKET_RADIUS = K.RADIUS
ROCKET_HEIGHT = K.STAGE1_LENGTH + K.STAGE2_LENGTH + K.FAIRING_LENGTH     # 66,9 m
ROCKET_CLEAR = K.RADIUS + K.MAX_PROTRUSION                                # 1,93 m: casco + conduíte
REST_Z = K.S1_HEATSHIELD_Z          # 2,2 m: o foguete se apoia nas garras pela placa térmica
# Vão dos motores abaixo da placa térmica: anel de 8 bocais, mais a folga do gimbal na saída.
ENGINE_SWEEP = 0.25
ENGINE_KEEPOUT = K.S1_RING_RADIUS + K.HARRIER1.exit_radius + ENGINE_SWEEP  # 1,98 m

# --- Pátio de concreto (hardstand) ------------------------------------------------------------------
DECK_Z = 0.15                       # topo do pátio, 15 cm acima do chão do sítio (z = 0 desde o passo 6)
APRON_X = (-40.0, 50.0)
APRON_Y = (-35.0, 35.0)
APRON_TILE = 6.0                    # placas de concreto, cada uma com sua variação de rugosidade
SKIRT_DEPTH = 20.0                  # a base desce 20 m abaixo do pátio, em talude 1:1, para o terreno
BASE_BOTTOM_Z = DECK_Z - SKIRT_DEPTH

# --- Fosso e vala de chamas ------------------------------------------------------------------------
# O jato desce pelo furo da mesa, bate no defletor curvo e sai para leste pela vala, que sobe em
# rampa até o pátio na borda leste.
TRENCH_HALF_WIDTH = 5.5
PIT_WEST_X = -5.0                   # o defletor começa no nível do pátio, na parede oeste do fosso
DEFLECTOR_RADIUS = 9.0              # arco do defletor, com o centro na borda do pátio
DEFLECTOR_CENTER_X = PIT_WEST_X + DEFLECTOR_RADIUS   # 4,0 m: fim do arco, fundo do fosso
PIT_FLOOR_Z = DECK_Z - DEFLECTOR_RADIUS               # −9,8 m
TRENCH_END_X = APRON_X[1]


def deflector_z(x):
    """Altura do fundo do fosso e da vala em x."""
    if x <= DEFLECTOR_CENTER_X:
        return DECK_Z - math.sqrt(max(DEFLECTOR_RADIUS ** 2 - (x - DEFLECTOR_CENTER_X) ** 2, 0.0))
    t = (x - DEFLECTOR_CENTER_X) / (TRENCH_END_X - DEFLECTOR_CENTER_X)
    return PIT_FLOOR_Z + (DECK_Z - PIT_FLOOR_Z) * t


PLUME_Z = deflector_z(0.0)          # onde o eixo do foguete encontra o defletor: −7,9 m

# --- Mesa de lançamento ----------------------------------------------------------------------------
TABLE_HALF = 7.8                    # mesa quadrada de 15,6 m
TABLE_TOP_Z = 2.00                  # 20 cm abaixo da placa térmica: as garras fazem o vão
TABLE_PLATE = 0.30                  # chapa de topo
TABLE_GIRDER_DEPTH = 0.50           # vigas-caixão por baixo da chapa: o fundo da mesa fica em 1,2 m
TABLE_HOLE_RADIUS = 3.0             # furo por onde o jato desce
TABLE_LEG_XY = 7.0                  # pernas em (±7, ±7), fora da vala (|y| > 5,5)
TABLE_LEG_SIZE = 1.6

# Garras de fixação (hold-downs): seguram a borda da placa térmica por baixo, a 45° dos eixos, longe
# do conduíte (−X) e da frente (+X).
CLAMP_ANGLES_DEG = (45.0, 135.0, 225.0, 315.0)
CLAMP_JAW_INNER = 1.72              # a garra entra 11 cm sob a borda do foguete
CLAMP_JAW_OUTER = 3.40
CLAMP_POST_INNER = 2.05             # o poste da garra sobe por fora do casco
CLAMP_POST_OUTER = 3.05
CLAMP_POST_TOP_Z = 3.30
CLAMP_WIDTH = 0.50

# Mastros de serviço da cauda (abastecimento do estágio 1), na mesa, a oeste
TSM_ANGLES_DEG = (140.0, 220.0)
TSM_RADIUS = 5.0
TSM_SIZE = 1.2
TSM_TOP_Z = 6.5
TSM_HOSE_Z = 4.5

# --- Torre umbilical -------------------------------------------------------------------------------
TOWER_CENTER_X = -14.0
TOWER_HALF = 4.0                    # torre de 8 × 8 m
TOWER_FACE_X = TOWER_CENTER_X + TOWER_HALF     # −10 m: face leste, de frente para o foguete
TOWER_TOP_Z = 72.0
TOWER_LEVELS = 12
TOWER_LEG = 0.70
TOWER_BEAM = 0.40
TOWER_BRACE = 0.25
TOWER_CORE = 2.4                    # poço do elevador, no centro
TOWER_SIGN = (63.0, 69.0)           # painéis com a pintura da empresa (Livery), perto do topo
TOWER_MAST_TOP_Z = 82.0             # para-raios no topo da torre

# Braços umbilicais: um asset usado duas vezes, com o pivô na dobradiça, na face leste da torre.
# O braço se estende em +X local até o foguete; o código recolhe o braço girando o socket em Z.
ARM_GAP = 0.05                      # folga entre a placa umbilical e o conduíte
ARM_LENGTH = -TOWER_FACE_X - (ROCKET_CLEAR + ARM_GAP)   # 8,02 m
ARM_WIDTH = 1.40
ARM_HEIGHT = 2.00
ARM_S2_Z = 46.0                     # estágio 2: de 41,2 a 53,8 m
ARM_FAIRING_Z = 60.0                # carenagem: de 53,8 a 66,9 m (ar-condicionado da carga)

# --- Para-raios ------------------------------------------------------------------------------------
LIGHTNING_MASTS = ((-34.0, -29.0), (44.0, -29.0), (44.0, 29.0), (-34.0, 29.0))
LIGHTNING_HEIGHT = 95.0             # acima do pátio
LIGHTNING_BASE_RADIUS = 0.90
LIGHTNING_TOP_RADIUS = 0.25
LIGHTNING_SAG = 5.0                 # flecha dos cabos entre os mastros
LIGHTNING_TOP_Z = DECK_Z + LIGHTNING_HEIGHT

# --- Propelentes -----------------------------------------------------------------------------------
LOX_SPHERE = (-29.0, 17.0)          # esfera de oxigênio líquido, sobre pernas
LOX_RADIUS = 4.5
LOX_CENTER_Z = DECK_Z + 3.0 + LOX_RADIUS
RP1_TANKS = ((-28.0, -15.0), (-28.0, -21.0))   # querosene, tanques horizontais ao longo de X
RP1_RADIUS = 1.8
RP1_LENGTH = 12.0
RP1_CENTER_Z = DECK_Z + 2.6
PIPE_RADIUS = 0.22
PIPE_Z = DECK_Z + 0.6

# --- Câmeras ---------------------------------------------------------------------------------------
# Sockets para as câmeras do código, com um abrigo pequeno em cada um.
CAMERAS = {
    "Camera_Deck_A": (26.0, 24.0, DECK_Z + 2.6),      # sudeste, do outro lado da vala
    "Camera_Deck_B": (26.0, -24.0, DECK_Z + 2.6),     # nordeste
    "Camera_Table": (6.6, 6.6, TABLE_TOP_Z + 0.6),    # canto da mesa, de baixo para os motores
    "Camera_Tower": (TOWER_FACE_X + 0.4, 3.2, 70.5),  # topo da torre, olhando o nariz
}

# --- Limites esperados -----------------------------------------------------------------------------
FOOTPRINT_X = (APRON_X[0] - SKIRT_DEPTH, APRON_X[1] + SKIRT_DEPTH)
FOOTPRINT_Y = (APRON_Y[0] - SKIRT_DEPTH, APRON_Y[1] + SKIRT_DEPTH)


def check():
    errors = []
    if TABLE_HOLE_RADIUS < ENGINE_KEEPOUT + 0.5:
        errors.append("furo da mesa estreito para os bocais")
    if TABLE_HOLE_RADIUS > TRENCH_HALF_WIDTH:
        errors.append("furo da mesa mais largo que a vala")
    if TABLE_LEG_XY - TABLE_LEG_SIZE / 2 < TRENCH_HALF_WIDTH:
        errors.append("pernas da mesa caem dentro da vala")
    if TABLE_TOP_Z - TABLE_PLATE - TABLE_GIRDER_DEPTH - DECK_Z < 0.8:
        errors.append("vão baixo demais entre o pátio e a mesa")
    if DECK_Z >= 0.5 or DECK_Z < 0.0:
        errors.append("pátio fora do chão do sítio (z = 0)")
    if TABLE_TOP_Z >= REST_Z:
        errors.append("mesa acima da placa térmica")
    if CLAMP_POST_INNER < ROCKET_CLEAR:
        errors.append("poste da garra encosta no casco")
    if CLAMP_JAW_INNER > ROCKET_RADIUS - 0.05:
        errors.append("garra não alcança a borda do foguete")
    if ARM_LENGTH < 4.0:
        errors.append("torre perto demais do foguete")
    if TOWER_FACE_X > -TABLE_HALF - 1.0:
        errors.append("torre encosta na mesa")
    for z in (ARM_S2_Z, ARM_FAIRING_Z):
        if z + ARM_HEIGHT / 2 > TOWER_TOP_Z:
            errors.append("braço acima da torre")
    if not K.STAGE1_LENGTH + 1 < ARM_S2_Z < K.STAGE1_LENGTH + K.STAGE2_LENGTH - 1:
        errors.append("braço do estágio 2 fora do estágio 2")
    if not K.STAGE1_LENGTH + K.STAGE2_LENGTH + 1 < ARM_FAIRING_Z < ROCKET_HEIGHT - 3:
        errors.append("braço da carenagem fora da carenagem")
    if TOWER_TOP_Z < ROCKET_HEIGHT:
        errors.append("torre mais baixa que o foguete")
    if errors:
        raise ValueError("launchpad_params: " + "; ".join(errors))


check()
