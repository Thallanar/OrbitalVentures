"""Medidas do satélite de observação da Terra Mirante-1, em metros.

Fonte única para o gerador (build_mirante1.py) e para a verificação na Unreal (import_to_unreal.py).
O espaço disponível vem de kestrel9_params.py: o satélite viaja dentro da carenagem, preso ao flange
do adaptador do estágio 2. Regras em docs/Arte/ContratoDeModelagem.md, seção Satélite.

Eixos como no resto do contrato: +Z para cima no lançamento, z = 0 na interface de carga (o socket
Top do estágio 2), +X é a frente.
"""

import math

import kestrel9_params as K

# --- Espaço disponível (do Kestrel 9) ----------------------------------------------------------------
ENVELOPE_MARGIN = 0.10      # folga dinâmica até a parede interna da carenagem
ENVELOPE_RADIUS = K.FAIRING_DIAMETER / 2 - K.FAIRING_WALL - ENVELOPE_MARGIN   # 1,68 m
ENVELOPE_HEIGHT = K.FAIRING_CYL_HEIGHT   # o satélite fica todo no trecho cilíndrico
FLANGE_Z = K.S2_ADAPTER_FLANGE_Z - K.STAGE2_LENGTH   # −0,02 m: topo do flange, onde a cinta assenta
FLANGE_RADIUS = K.S2_ADAPTER_FLANGE_RADIUS

# --- Corpo (barramento) ----------------------------------------------------------------------------
# Prisma hexagonal com vértices em 0°, 60°, ...: as faces planas ficam em ±Y, onde as asas se prendem.
BUS_RADIUS = 1.25           # raio dos vértices do hexágono
BUS_FLAT = BUS_RADIUS * math.cos(math.pi / 6)   # 1,083 m até as faces planas
BUS_BOTTOM_Z = 0.40
BUS_TOP_Z = 4.00

# Cinta de fixação (clamp band) e cone de apoio
CLAMP_INNER = 0.62
CLAMP_OUTER = 0.70
CLAMP_TOP_Z = 0.06
CONE_TOP_RADIUS = 1.00

# Telescópio no topo, deslocado para +X, com para-sol de borda inclinada
TELESCOPE_X = 0.35
TELESCOPE_RADIUS = 0.55
TELESCOPE_TOP_LOW = 4.75    # borda do para-sol no lado −X
TELESCOPE_TOP_HIGH = 5.00   # borda do para-sol no lado +X
TELESCOPE_LIVERY = (4.40, 4.58)

# --- Asas solares ----------------------------------------------------------------------------------
# Cada asa é um asset com o pivô na dobradiça (eixo X local) e se estende em +Y local, células em +Z.
WING_STANDOFF = 0.10        # distância da dobradiça até a face do corpo
WING_HINGE_Z = 3.80
WING_YOKE = 0.35            # braço entre a dobradiça e o primeiro painel
WING_PANELS = 3
WING_PANEL_LENGTH = 1.00
WING_PANEL_GAP = 0.02
WING_WIDTH = 1.20           # em X, cabe na face plana do hexágono (lado = BUS_RADIUS)
WING_THICKNESS = 0.03
WING_LENGTH = WING_YOKE + WING_PANELS * WING_PANEL_LENGTH + (WING_PANELS - 1) * WING_PANEL_GAP
WING_HINGE_Y = BUS_FLAT + WING_STANDOFF


def stowed_wing_points():
    """Cantos da asa recolhida, no sistema do corpo, para as duas asas. Recolhida, a asa aponta para
    −Z do corpo com as células para fora; isto é, o ponto local (x, y, z) vai para
    (x, ±(WING_HINGE_Y + z), WING_HINGE_Z − y)."""
    half_t = 0.035  # dobradiças e braços passam um pouco da espessura do painel
    pts = []
    for side in (1, -1):
        for x in (-WING_WIDTH / 2, WING_WIDTH / 2):
            for y in (0.0, WING_LENGTH):
                for z in (-half_t, half_t):
                    pts.append((x * side, side * (WING_HINGE_Y + z), WING_HINGE_Z - y))
    return pts


def check():
    errors = []
    if WING_WIDTH > BUS_RADIUS:
        errors.append("asa mais larga que a face do hexágono")
    if WING_HINGE_Z - WING_LENGTH < BUS_BOTTOM_Z:
        errors.append("asa recolhida passa do fundo do corpo")
    for x, y, z in stowed_wing_points():
        if math.hypot(x, y) > ENVELOPE_RADIUS:
            errors.append("asa recolhida fora do envelope da carenagem")
            break
    if math.hypot(TELESCOPE_X + TELESCOPE_RADIUS * math.cos(math.pi / 6), TELESCOPE_RADIUS * 0.5) > BUS_FLAT:
        errors.append("telescópio passa da borda do corpo")
    if max(TELESCOPE_TOP_HIGH, BUS_TOP_Z) > ENVELOPE_HEIGHT:
        errors.append("satélite mais alto que o trecho cilíndrico da carenagem")
    if CLAMP_INNER > FLANGE_RADIUS or CLAMP_OUTER < FLANGE_RADIUS:
        errors.append("cinta de fixação não cobre a borda do flange")
    if errors:
        raise ValueError("mirante1_params: " + "; ".join(errors))


check()
