"""Vegetação dos sítios de lançamento: biomas, espécies e variações. Fonte única para o gerador do
Blender (build_flora.py) e para a verificação na Unreal (import_to_unreal.py).

Os assets são organizados por bioma, não por sítio: Content/Environment/<Bioma>/<Espécie>/. Cada sítio
diz quais biomas usa (SITES). Assim, um sítio novo reaproveita os biomas que já existem e só cria os que
faltam. Regras em docs/Arte/ContratoDeModelagem.md, seção Cenário.

Unidades: metros, graus. Pivô no chão, no pé da planta; +Z para cima.
"""

import math

# Quanto a base de cada planta desce abaixo do chão (z = 0), para não flutuar num terreno inclinado.
SINK = 0.5

# Biomas: nome da pasta -> descrição curta. Nomes sem acento, porque viram caminhos na Unreal.
BIOMES = {
    "Babacual": "Mata secundária com babaçu, a formação mais comum no interior de Alcântara: o babaçual e a capoeira",
    "MataCiliar": "Beiras de rio, brejos e baixadas úmidas: buriti e juçara",
    "Manguezal": "Faixa litorânea e margens da baía: mangue-vermelho, siriúba e mangue-branco",
    "Restinga": "Praias e dunas baixas: arbustos, gramíneas e trepadeiras sobre areia clara",
    "Jardim": "Plantas de paisagismo para os jardins dos prédios, em qualquer sítio: oiti, ipê, palmeira-imperial, ixora, cerca-viva e gramado",
    "Comum": "Pedras (arenito e dolomito), grama genérica e objetos que servem a qualquer sítio: cerca, postes, placas",
}

SITES = {
    "Alcantara": ("Babacual", "MataCiliar", "Manguezal", "Restinga", "Comum"),
}


# --- Babaçu (Attalea speciosa) --------------------------------------------------------------------
# Medidas das fontes registradas no contrato (seção Cenário):
#   adulta com 15 a 20 m de altura; estipe isolado de 25 a 60 cm de diâmetro (as fontes divergem);
#   7 a 30 folhas pinadas de 4 a 9 m, eretas e levemente arqueadas; copa de 5 a 9 m de diâmetro.
#   Estágios: pindoba (sem estipe visível), palmiteiro e adulta.
# A verificação confere cada variação contra as faixas abaixo, que vêm dessas medidas.

BABACU_HEIGHT_ADULT = (12.0, 22.0)   # m, do chão à ponta mais alta
BABACU_HEIGHT_YOUNG = (2.5, 7.0)     # m, pindoba
BABACU_HEIGHT_MID = (6.0, 14.0)      # m, palmiteiro: o estágio intermediário das fontes; a faixa é ESTIMATIVA nossa
BABACU_CROWN_MAX = 12.0              # m, 2 × a ponta mais afastada do eixo; a fonte dá 5 a 9 m em média
BABACU_BIOME = "Babacual"


class Babacu:
    """Uma variação do babaçu. As folhas nascem no topo do estipe, em filotaxia de 137,5°, das mais
    novas (eretas) para as mais velhas (abertas); as secas pendem."""

    def __init__(self, name, seed, stipe_height, stipe_diameter, leaves, leaf_length, dry_leaves=0,
                 bunches=0, leaf_bases=1.0, young=False, mid=False):
        self.name = name
        self.seed = seed
        self.stipe_height = stipe_height        # m, do chão ao topo do estipe (0 na pindoba)
        self.stipe_diameter = stipe_diameter    # m, acima da base alargada
        self.leaves = leaves                    # folhas verdes
        self.leaf_length = leaf_length          # m, comprimento médio da folha (bainha à ponta)
        self.dry_leaves = dry_leaves            # folhas secas penduradas abaixo da copa
        self.bunches = bunches                  # cachos de coco
        self.leaf_bases = leaf_bases            # m de estipe, logo abaixo da copa, com bainhas velhas
        self.young = young
        self.mid = mid                          # palmiteiro: o estipe já aparece, a copa ainda baixa

    @property
    def height_range(self):
        return BABACU_HEIGHT_YOUNG if self.young else BABACU_HEIGHT_MID if self.mid else BABACU_HEIGHT_ADULT


BABACU = (
    Babacu("SM_Babacu_Adult_01", seed=11, stipe_height=11.0, stipe_diameter=0.40, leaves=20, leaf_length=7.0,
           dry_leaves=2, bunches=3),
    Babacu("SM_Babacu_Adult_02", seed=23, stipe_height=14.5, stipe_diameter=0.36, leaves=17, leaf_length=6.5,
           dry_leaves=1, bunches=2, leaf_bases=0.6),
    Babacu("SM_Babacu_Adult_03", seed=37, stipe_height=7.0, stipe_diameter=0.46, leaves=24, leaf_length=7.0,
           dry_leaves=3, bunches=3, leaf_bases=2.5),
    Babacu("SM_Babacu_Young_01", seed=41, stipe_height=0.0, stipe_diameter=0.50, leaves=9, leaf_length=4.8,
           dry_leaves=1, young=True),
    # Pedido do contrato (2026-12-09): mais jovens e de porte médio, para o babaçual não parecer plantação.
    Babacu("SM_Babacu_Young_02", seed=43, stipe_height=0.0, stipe_diameter=0.45, leaves=7, leaf_length=3.6,
           dry_leaves=1, young=True),
    Babacu("SM_Babacu_Mid_01", seed=47, stipe_height=2.5, stipe_diameter=0.42, leaves=15, leaf_length=6.0,
           dry_leaves=2, leaf_bases=2.0, mid=True),
    Babacu("SM_Babacu_Mid_02", seed=53, stipe_height=5.0, stipe_diameter=0.40, leaves=17, leaf_length=6.5,
           dry_leaves=2, bunches=1, leaf_bases=2.5, mid=True),
)

# Folha pinada
LEAF_PETIOLE = 0.12          # fração da folha sem folíolos (bainha e pecíolo)
LEAF_PINNAE_PER_SIDE = 110   # folíolos de cada lado da raque
PINNA_LENGTH = 1.05          # m, no meio da folha
PINNA_WIDTH = 0.045          # m
PINNA_ANGLE = 38.0           # graus entre o folíolo e a raque, para a frente
RACHIS_RADIUS = (0.07, 0.008)  # m, na base e na ponta
LEAF_ELEVATION = (84.0, 50.0)  # graus acima do horizonte: folha mais nova, folha mais velha
LEAF_BEND = (25.0, 50.0)       # graus que a raque curva até a ponta: mais nova, mais velha


# --- Árvores de folha larga -----------------------------------------------------------------------
# Um gerador só (build_flora.tree) para todas: tronco, galhos em níveis e folhas opostas nas pontas
# dos ramos. O que muda de uma espécie para outra são os números abaixo e os detalhes próprios
# (raízes-escora, pneumatóforos, propágulos).

class Species:
    """Uma espécie: pasta, faixas de medida para a verificação, cores e forma."""

    def __init__(self, folder, biome, common, scientific, adult_height, young_height, crown_max, variants,
                 colors=None, **shape):
        self.folder = folder                  # pasta e prefixo dos assets, sem acento
        self.biome = biome
        self.common = common
        self.scientific = scientific
        self.adult_height = adult_height      # (mín, máx) em m, das fontes
        self.young_height = young_height
        self.crown_max = crown_max            # m; limite de sanidade nosso quando a fonte não dá
        self.variants = variants
        self.colors = colors or {}            # slot -> (cor viva, cor seca, rugosidade)
        self.shape = shape

    def height_range(self, v):
        if getattr(v, "height_range", None):
            return v.height_range
        return self.young_height if v.young else self.adult_height


class Tree:
    """Uma variação de árvore. `height` é a altura pedida ao gerador; a verificação confere a medida."""

    def __init__(self, name, seed, height, trunk_diameter, young=False, stems=1, prop_roots=0, drop_roots=0,
                 propagules=0, pneumatophores=0, height_range=None, kind="tree", sink=SINK):
        self.name = name
        self.sink = sink                      # quanto a base desce abaixo do chão
        self.seed = seed
        self.height = height
        self.trunk_diameter = trunk_diameter
        self.young = young
        self.stems = stems                    # troncos que saem da base
        self.prop_roots = prop_roots          # raízes-escora em arco (rizóforos), do tronco ao chão
        self.drop_roots = drop_roots          # raízes aéreas que descem dos galhos
        self.propagules = propagules          # propágulos pendentes (as "canetas" do mangue-vermelho)
        self.pneumatophores = pneumatophores  # raízes respiratórias que saem da lama em volta
        self.height_range = height_range
        self.kind = kind                      # "tree" ou "patch" (tufo de pneumatóforos para espalhar)


# Mangue-vermelho (Rhizophora mangle): o mais comum nos manguezais da baía (447 de 620 árvores na
# amostra de São Luís). Até 25 m. Raízes-escora em arco que partem do tronco e
# chegam à lama, e raízes aéreas que descem dos galhos. Folhas opostas, elípticas, coriáceas e
# brilhantes, de 8 a 13 cm, agrupadas nas pontas dos ramos. Propágulos pendentes de 20 a 30 cm.
MANGUE_VERMELHO = Species(
    "MangueVermelho", "Manguezal", "mangue-vermelho", "Rhizophora mangle",
    adult_height=(6.0, 25.0), young_height=(1.5, 5.0), crown_max=18.0,
    colors={"Leaf": ((0.040, 0.10, 0.025), (0.45, 0.36, 0.07), 0.40),
            "Bark": ((0.20, 0.16, 0.13), (0.10, 0.08, 0.06), 0.85),
            "Fruit": ((0.10, 0.14, 0.04), (0.20, 0.12, 0.05), 0.60)},
    trunk_fraction=0.30, children=(6, 5, 4, 4, 3), branch_angle=(45.0, 42.0), length_ratio=(0.38, 0.55, 0.55, 0.5, 0.45),
    leaf_length=0.12, leaf_width=0.05, leaves_per_twig=40, phototropism=0.10, wiggle=0.10,
    variants=(
        Tree("SM_MangueVermelho_Adult_01", seed=101, height=14.0, trunk_diameter=0.35, prop_roots=30,
             drop_roots=6, propagules=40),
        Tree("SM_MangueVermelho_Adult_02", seed=113, height=9.0, trunk_diameter=0.24, stems=2, prop_roots=22,
             drop_roots=3, propagules=25),
        Tree("SM_MangueVermelho_Young_01", seed=127, height=3.2, trunk_diameter=0.08, young=True, prop_roots=8,
             propagules=6),
    ),
)

# Siriúba ou mangue-preto (Avicennia germinans): nas partes mais altas e salinas do mangue. Pneumatóforos
# (raízes "lápis") que saem da lama em volta, até um pouco acima da maré alta, cerca de 20 cm. Folhas
# opostas de 5 a 8 cm, verde-acinzentadas, com o verso claro por causa do sal. Casca escura.
SIRIUBA = Species(
    "Siriuba", "Manguezal", "siriúba", "Avicennia germinans",
    adult_height=(4.0, 18.0), young_height=(1.0, 4.0), crown_max=18.0,
    colors={"Leaf": ((0.11, 0.15, 0.085), (0.30, 0.26, 0.15), 0.65),
            "Bark": ((0.11, 0.095, 0.08), (0.20, 0.18, 0.15), 0.90)},
    trunk_fraction=0.25, children=(5, 5, 4, 4, 3), branch_angle=(38.0, 40.0), length_ratio=(0.30, 0.55, 0.55, 0.5, 0.45),
    leaf_length=0.08, leaf_width=0.03, leaves_per_twig=44, phototropism=0.12, wiggle=0.14,
    pneumatophore_height=(0.08, 0.22), pneumatophore_radius=(0.006, 0.010), pneumatophore_reach=6.0,
    variants=(
        Tree("SM_Siriuba_Adult_01", seed=201, height=12.0, trunk_diameter=0.32, pneumatophores=420),
        Tree("SM_Siriuba_Adult_02", seed=211, height=8.0, trunk_diameter=0.22, stems=2, pneumatophores=300),
        Tree("SM_Siriuba_Adult_03", seed=223, height=15.0, trunk_diameter=0.40, stems=2, pneumatophores=500),
        Tree("SM_Siriuba_Pneumatophores_01", seed=229, height=0.0, trunk_diameter=0.0, pneumatophores=160,
             height_range=(0.08, 0.25), kind="patch"),
    ),
)

# Mangue-branco (Laguncularia racemosa): presente em todas as parcelas da amostra de São Luís, mas menor:
# até 11,3 m num levantamento. Folhas opostas, elípticas e arredondadas, verde-amareladas, de 4 a 10 cm.
MANGUE_BRANCO = Species(
    "MangueBranco", "Manguezal", "mangue-branco", "Laguncularia racemosa",
    adult_height=(3.0, 12.0), young_height=(1.0, 3.0), crown_max=12.0,
    colors={"Leaf": ((0.15, 0.22, 0.055), (0.45, 0.38, 0.12), 0.55),
            "Bark": ((0.26, 0.23, 0.19), (0.14, 0.12, 0.10), 0.85)},
    trunk_fraction=0.35, children=(5, 4, 4, 4, 3), branch_angle=(40.0, 40.0), length_ratio=(0.45, 0.55, 0.55, 0.5, 0.45),
    leaf_length=0.09, leaf_width=0.045, leaves_per_twig=40, phototropism=0.18, wiggle=0.12,
    variants=(
        Tree("SM_MangueBranco_Adult_01", seed=301, height=9.0, trunk_diameter=0.20),
        Tree("SM_MangueBranco_Adult_02", seed=307, height=6.0, trunk_diameter=0.14, stems=2),
        Tree("SM_MangueBranco_Adult_03", seed=311, height=11.0, trunk_diameter=0.24),
    ),
)

# --- Restinga --------------------------------------------------------------------------------------
# Levantamento da restinga da praia de Itatinga, em Alcântara (Correia et al., 2020): três fisionomias.
#   Campo aberto, junto à praia: herbáceo, com Ipomoea pes-caprae, I. imperati, Cyperus ligularis,
#     Mitracarpus strigosus e Chamaecrista diphylla, e moitas isoladas de murici de 1 a 1,5 m.
#   Fruticeto aberto: arbustos espaçados de 1,5 a 2 m (murici e Tocoyena sellowiana), com solo nu ou capim.
#   Fruticeto fechado: lenhosas de 2 a 6 m, copas juntas; cajueiro, Manilkara triflora, Ouratea etc.
# Também registra a carnaúba (Copernicia prunifera) e o mandacaru (Cereus jamacaru).

# Salsa-da-praia (Ipomoea pes-caprae): estolões rasteiros que enraízam nos nós (a cada 7,6 a 17,8 cm);
# folha em "pé de cabra", mais larga que comprida (7,6-12 × 8,9-15 cm numa fonte, 6,4-10 cm noutra);
# 10 a 41 cm de altura. Flor rosa-arroxeada em funil.
SALSA_DA_PRAIA = Species(
    "SalsaDaPraia", "Restinga", "salsa-da-praia", "Ipomoea pes-caprae",
    adult_height=(0.08, 0.45), young_height=(0.08, 0.45), crown_max=5.0,
    colors={"Leaf": ((0.06, 0.14, 0.03), (0.40, 0.33, 0.10), 0.45),
            "Bark": ((0.22, 0.12, 0.07), (0.30, 0.22, 0.12), 0.70),
            "Fruit": ((0.55, 0.08, 0.32), (0.40, 0.25, 0.20), 0.50)},
    builder="vine", node_spacing=(0.076, 0.178), leaf_length=(0.064, 0.10), leaf_width_ratio=1.2,
    petiole=(0.05, 0.16), patch=3.0,
    variants=(
        Tree("SM_SalsaDaPraia_Patch_01", seed=401, height=0.0, trunk_diameter=0.0, stems=10, kind="patch"),
        Tree("SM_SalsaDaPraia_Patch_02", seed=409, height=0.0, trunk_diameter=0.0, stems=6, kind="patch"),
        Tree("SM_SalsaDaPraia_Patch_03", seed=419, height=0.0, trunk_diameter=0.0, stems=14, kind="patch"),
    ),
)

# Cyperus ligularis: ciperácea de touceira do campo aberto. As fontes consultadas não dão a altura:
# 0,5 a 0,9 m é ESTIMATIVA nossa, registrada no contrato como pendente.
CYPERUS = Species(
    "Cyperus", "Restinga", "Cyperus ligularis", "Cyperus ligularis",
    adult_height=(0.4, 1.0), young_height=(0.4, 1.0), crown_max=2.5,
    colors={"Leaf": ((0.10, 0.17, 0.05), (0.42, 0.36, 0.18), 0.55),
            "Fruit": ((0.33, 0.24, 0.10), (0.25, 0.18, 0.09), 0.70)},
    builder="tuft", blades=(28, 44), culms=(3, 6),
    variants=(
        Tree("SM_Cyperus_Tuft_01", seed=501, height=0.75, trunk_diameter=0.0),
        Tree("SM_Cyperus_Tuft_02", seed=509, height=0.55, trunk_diameter=0.0),
        Tree("SM_Cyperus_Tuft_03", seed=521, height=0.9, trunk_diameter=0.0),
    ),
)

# Murici (Byrsonima crassifolia): arbusto; no campo aberto, moitas de 1 a 1,5 m; no fruticeto aberto,
# 1,5 a 2 m. Folha elíptica, coriácea, oposta, de 7 a 15 × 3 a 7 cm (média de 11,8 × 6,4 cm).
MURICI = Species(
    "Murici", "Restinga", "murici", "Byrsonima crassifolia",
    adult_height=(0.9, 2.3), young_height=(0.4, 1.0), crown_max=4.0,
    colors={"Leaf": ((0.07, 0.13, 0.035), (0.42, 0.30, 0.10), 0.55),
            "Bark": ((0.22, 0.17, 0.13), (0.12, 0.10, 0.08), 0.85)},
    trunk_fraction=0.15, children=(5, 4, 3), branch_angle=(35.0, 40.0), length_ratio=(0.55, 0.55, 0.5),
    leaf_length=0.118, leaf_width=0.064, leaves_per_twig=14, phototropism=0.15, wiggle=0.15,
    variants=(
        Tree("SM_Murici_01", seed=601, height=1.3, trunk_diameter=0.05, stems=3),
        Tree("SM_Murici_02", seed=607, height=1.8, trunk_diameter=0.07, stems=4),
        Tree("SM_Murici_03", seed=613, height=2.1, trunk_diameter=0.08, stems=2),
    ),
)

# Cajueiro (Anacardium occidentale): no fruticeto fechado de Itatinga, as lenhosas têm de 2 a 6 m.
# Tronco curto e torto, galhos baixos e abertos. Folha obovada (mais larga perto da ponta), alterna,
# coriácea, em média 16 × 8 cm, agrupada nas pontas dos ramos.
CAJUEIRO = Species(
    "Cajueiro", "Restinga", "cajueiro", "Anacardium occidentale",
    adult_height=(2.0, 6.5), young_height=(0.8, 2.0), crown_max=14.0,
    colors={"Leaf": ((0.06, 0.12, 0.03), (0.45, 0.25, 0.08), 0.45),
            "Bark": ((0.20, 0.17, 0.14), (0.12, 0.10, 0.08), 0.85)},
    trunk_fraction=0.14, children=(6, 5, 4, 3), branch_angle=(68.0, 40.0), length_ratio=(0.62, 0.5, 0.5, 0.45),
    leaf_length=0.16, leaf_width=0.08, leaves_per_twig=24, phototropism=0.06, wiggle=0.20,
    leaf_widest=0.65, alternate=True,
    variants=(
        Tree("SM_Cajueiro_01", seed=701, height=4.5, trunk_diameter=0.28),
        Tree("SM_Cajueiro_02", seed=709, height=3.2, trunk_diameter=0.20, stems=2),
        Tree("SM_Cajueiro_03", seed=727, height=6.0, trunk_diameter=0.36),
    ),
)

# Mandacaru (Cereus jamacaru): cacto arborescente de até 6 a 9 m, ramificado desde a base, tronco de
# 3 a 5 m e cerca de 20 cm de diâmetro; ramos articulados com 4 a 6 costelas (5 é o comum).
# O diâmetro dos ramos não veio das fontes: 13 cm é ESTIMATIVA nossa.
MANDACARU = Species(
    "Mandacaru", "Restinga", "mandacaru", "Cereus jamacaru",
    adult_height=(2.5, 9.0), young_height=(0.5, 2.0), crown_max=6.0,
    colors={"Leaf": ((0.085, 0.15, 0.115), (0.30, 0.29, 0.21), 0.78),  # verde-azulado e fosco, de cera
            "Bark": ((0.20, 0.18, 0.15), (0.50, 0.42, 0.26), 0.80)},  # seco = espinho amarelado
    builder="cactus", ribs=5, rib_depth=0.45, arm_diameter=0.13, segment=(0.6, 1.1),
    # aréolas na crista das costelas, com 5 a 7 espinhos radiais e 2 a 4 centrais (ESALQ). O espaçamento
    # e o comprimento dos espinhos são ESTIMATIVA nossa.
    areole_spacing=0.035, radial_spines=(5, 7), central_spines=(2, 4), spine_length=(0.008, 0.03),
    variants=(
        Tree("SM_Mandacaru_01", seed=801, height=5.0, trunk_diameter=0.20, stems=6),
        Tree("SM_Mandacaru_02", seed=811, height=3.8, trunk_diameter=0.18, stems=4),
        Tree("SM_Mandacaru_03", seed=823, height=6.5, trunk_diameter=0.22, stems=9),
        Tree("SM_Mandacaru_Young_01", seed=829, height=1.4, trunk_diameter=0.12, stems=0, young=True),
    ),
)

# Carnaúba (Copernicia prunifera): registrada no campo aberto e no fruticeto fechado de Itatinga.
# Estipe de 10 a 20 m (7 a 15 m noutras fontes) e 15 a 25 cm de diâmetro, com as bases dos pecíolos
# velhos presas em espiral na parte de baixo. Copa esférica. Folha palmada, em leque, de 0,6 a 1,0 m de
# diâmetro, dividida até a metade em muitos segmentos, verde-clara e com cera; pecíolo de 1,0 a 1,5 m com
# espinhos curvos. Cachos de flores de 1,5 a 3 m, entre as folhas e mais longos que elas.
# ESTIMATIVAS nossas: 32 folhas na copa e 44 segmentos por folha.
CARNAUBA = Species(
    "Carnauba", "Restinga", "carnaúba", "Copernicia prunifera",
    adult_height=(6.0, 21.0), young_height=(1.5, 4.0), crown_max=8.0,
    colors={"Leaf": ((0.15, 0.21, 0.11), (0.42, 0.34, 0.19), 0.70),
            "Bark": ((0.24, 0.21, 0.18), (0.40, 0.33, 0.22), 0.85),
            "Fruit": ((0.30, 0.24, 0.10), (0.18, 0.13, 0.06), 0.70)},
    builder="fan_palm", leaves=32, segments=44, blade_diameter=(0.6, 1.0), petiole=(1.0, 1.5),
    fan_angle=300.0, leaf_bases=2.5, inflorescences=2,
    variants=(
        Tree("SM_Carnauba_Adult_01", seed=901, height=9.0, trunk_diameter=0.22),
        Tree("SM_Carnauba_Adult_02", seed=911, height=12.5, trunk_diameter=0.19),
        Tree("SM_Carnauba_Adult_03", seed=919, height=6.0, trunk_diameter=0.25),
        Tree("SM_Carnauba_Young_01", seed=929, height=0.0, trunk_diameter=0.30, young=True),
    ),
)

# --- Mata ciliar -----------------------------------------------------------------------------------
# Buriti (Mauritia flexuosa): palmeira de caule solitário, até 20 m, sem espinhos; folhas costapalmadas
# (arredondadas) de cerca de 3,5 m; pecíolo de 1,6 a 4 m e 120 a 236 segmentos; cachos de 2,5 a 3,7 m, frutos
# marrom-avermelhados de 5 × 4 cm. Ocorre no Maranhão, em brejos, matas de galeria, nascentes e veredas, às vezes
# em buritizais quase puros (Plantas para o Futuro, Região Nordeste, cap. 5; folheto Buriti da Embrapa).
# ESTIMATIVAS nossas: o diâmetro do estipe (as fontes não dão), 14 folhas na copa (o folheto fala em "8 a 25", num
# trecho truncado) e 90 segmentos por folha, abaixo da fonte para o custo de muitas cópias.
BURITI = Species(
    "Buriti", "MataCiliar", "buriti", "Mauritia flexuosa",
    adult_height=(8.0, 26.0), young_height=(1.5, 6.0), crown_max=12.0,
    colors={"Leaf": ((0.075, 0.15, 0.04), (0.30, 0.29, 0.13), 0.80, 0.0, 0.2),  # fosca: veja Specular no M_Vegetation
            "Bark": ((0.30, 0.28, 0.25), (0.42, 0.39, 0.33), 0.85),
            "Fruit": ((0.30, 0.10, 0.05), (0.20, 0.10, 0.06), 0.65)},
    builder="fan_palm", leaves=14, segments=90, blade_diameter=(2.6, 3.4), petiole=(1.6, 3.2),
    fan_angle=330.0, leaf_bases=0.0, inflorescences=2, droop=1.0,
    variants=(
        Tree("SM_Buriti_Adult_01", seed=1001, height=15.0, trunk_diameter=0.45),
        Tree("SM_Buriti_Adult_02", seed=1009, height=10.0, trunk_diameter=0.50),
        Tree("SM_Buriti_Adult_03", seed=1013, height=19.0, trunk_diameter=0.42),
        Tree("SM_Buriti_Young_01", seed=1019, height=0.0, trunk_diameter=0.35, young=True),
    ),
)

# Juçara ou açaí (Euterpe oleracea): touceira com até 35 estipes de 3 a 20 m e 7 a 18 cm de diâmetro, eretos ou
# inclinados; palmito liso no topo; folhas pinadas de 2 a 3 m, com as pinas pêndulas, de 2 a 4,5 cm de largura;
# 12 a 14 folhas no capitel; um cone de raízes avermelhadas na base. Ocorre no Maranhão, em várzeas e beiras de rio
# (Plantas para o Futuro, Região Norte; Embrapa Amapá, tipos de açaizais; morfologia de acessos).
# ESTIMATIVAS nossas: o número de estipes de cada touceira e o comprimento das pinas (0,7 m no meio da folha).
JUCARA = Species(
    "Jucara", "MataCiliar", "juçara", "Euterpe oleracea",
    adult_height=(3.0, 22.0), young_height=(1.0, 4.5), crown_max=15.0,  # a touceira, com os estipes inclinados
    colors={"Leaf": ((0.07, 0.14, 0.04), (0.40, 0.32, 0.14), 0.55),
            "Bark": ((0.32, 0.30, 0.26), (0.44, 0.40, 0.33), 0.85),
            "Fruit": ((0.32, 0.12, 0.07), (0.22, 0.10, 0.06), 0.85)},  # o cone de raízes avermelhadas
    builder="pinnate_palm", leaves=11, leaf_length=(2.0, 3.0), pinnae=70, pinna_length=0.7, pinna_width=0.035,
    pinna_angle=55.0, pinna_droop=1.6, elevation=(70.0, 20.0), bend=(30.0, 70.0), crownshaft=1.2,
    root_cone=0.7, spines=0.0, plumose=0.0,
    variants=(
        Tree("SM_Jucara_Clump_01", seed=1101, height=14.0, trunk_diameter=0.13, stems=8),
        Tree("SM_Jucara_Clump_02", seed=1109, height=9.0, trunk_diameter=0.11, stems=5),
        Tree("SM_Jucara_Clump_03", seed=1117, height=17.0, trunk_diameter=0.15, stems=12),
        Tree("SM_Jucara_Young_01", seed=1123, height=3.0, trunk_diameter=0.06, stems=3, young=True),
    ),
)

# --- Babaçual: a capoeira --------------------------------------------------------------------------
# Tucum (Astrocaryum vulgare): caule cespitoso, com 0 a 18 perfilhos levemente recurvados, às vezes solitário; porte
# médio, de 4 a 15 m e 15 a 20 cm de diâmetro; espinhos pretos e flexíveis em quase toda a planta, em anéis no estipe,
# da base ao capitel; folha ereta, de até 5 a 7 m, com bainha e pecíolo de 1 a 2 m e 73 a 120 pares de pinas lineares,
# irregularmente distribuídas, verde intensas, esbranquiçadas embaixo. Ocorre na faixa litorânea pré-amazônica do
# Maranhão, em solos úmidos e secos (Plantas para o Futuro, Região Norte; ESALQ).
# ESTIMATIVAS nossas: o número de folhas (9) e o comprimento das pinas (0,9 m).
TUCUM = Species(
    "Tucum", "Babacual", "tucum", "Astrocaryum vulgare",
    adult_height=(4.0, 16.0), young_height=(1.0, 5.0), crown_max=12.0,
    colors={"Leaf": ((0.055, 0.12, 0.035), (0.38, 0.32, 0.15), 0.55),
            "Bark": ((0.16, 0.14, 0.12), (0.30, 0.27, 0.22), 0.85),
            "Fruit": ((0.62, 0.36, 0.06), (0.40, 0.25, 0.08), 0.55)},
    builder="pinnate_palm", leaves=9, leaf_length=(4.2, 5.8), pinnae=95, pinna_length=0.9, pinna_width=0.04,
    pinna_angle=45.0, pinna_droop=0.5, elevation=(82.0, 50.0), bend=(15.0, 40.0), crownshaft=0.0,
    root_cone=0.0, spines=1.0, plumose=1.0,
    variants=(
        Tree("SM_Tucum_Clump_01", seed=1201, height=9.0, trunk_diameter=0.17, stems=3),
        Tree("SM_Tucum_Clump_02", seed=1207, height=7.0, trunk_diameter=0.18, stems=1),
        Tree("SM_Tucum_Clump_03", seed=1213, height=12.0, trunk_diameter=0.16, stems=5),
        Tree("SM_Tucum_Young_01", seed=1217, height=3.5, trunk_diameter=0.0, stems=1, young=True),
    ),
)

# Embaúba (Cecropia): a pioneira das capoeiras. As embaúbas descritas chegam a 25 m e 45 cm de DAP (C. pachystachya)
# ou 30 m e 50 cm (C. sciadophylla); copa pequena, de poucos galhos grossos. Folhas simples, alternas, agrupadas nas
# pontas dos ramos, palmatilobadas, de 20 a 35 cm, com 5 a 12 lobos desiguais separados até o pecíolo, que mede de 16
# a 25 cm; a face de baixo é esbranquiçada (Espécies Arbóreas Brasileiras, vol. 2, Embaúba, e vol. 5, Imbaúba-do-
# Norte). Não achamos a espécie de Alcântara: as medidas são as de C. pachystachya, menos a folha, de 40 cm, dentro da
# faixa de C. glazioui (25 a 80 cm), para a copa ler de longe; os tamanhos das variações (7 a 15 m) são ESTIMATIVA nossa.
# Copa em candelabro: o tronco nu até 60% da altura, poucos galhos grossos que sobem e as folhas só nas pontas.
EMBAUBA = Species(
    "Embauba", "Babacual", "embaúba", "Cecropia",
    adult_height=(5.0, 25.0), young_height=(1.5, 5.0), crown_max=12.0,
    colors={"Leaf": ((0.10, 0.17, 0.07), (0.36, 0.36, 0.20), 0.80, 0.0, 0.2),  # tom seco amarelado; fosca: veja Specular
            "Bark": ((0.42, 0.40, 0.36), (0.55, 0.52, 0.46), 0.80)},
    trunk_fraction=0.62, children=(5, 3), branch_angle=(50.0, 30.0), length_ratio=(0.42, 0.40), candelabra=True,
    leaf_length=0.40, leaf_width=0.40, leaves_per_twig=12, phototropism=0.45, wiggle=0.05,
    leaf_shape="palmate", lobes=(7, 10), petiole=(0.16, 0.25), alternate=True,
    variants=(
        Tree("SM_Embauba_01", seed=1301, height=11.0, trunk_diameter=0.22),
        Tree("SM_Embauba_02", seed=1307, height=7.0, trunk_diameter=0.15),
        Tree("SM_Embauba_03", seed=1319, height=15.0, trunk_diameter=0.28),
        Tree("SM_Embauba_Young_01", seed=1321, height=3.0, trunk_diameter=0.06, young=True),
    ),
)

# Ipê ou pau-d'arco-amarelo (Handroanthus serratifolius): árvore de folha decídua; as maiores chegam a 25 m e 90 cm
# de DAP; ramificação dicotômica, copa ampla, ramos acinzentados; casca pardo-acinzentada, fissurada em placas; folha
# composta, de folíolos serreados. No Maranhão, floresce de agosto a outubro, na estiagem (Espécies Arbóreas
# Brasileiras, vol. 5, Pau-d'arco-amarelo). Duas formas: florida, sem folhas e com a copa amarela, e com folhas, para
# o resto do ano (o clima do sítio escolhe).
# ESTIMATIVAS nossas: os tamanhos das variações na capoeira (9 a 17 m) e a forma das folhas (5 folíolos de 12 cm).
IPE = Species(
    "Ipe", "Babacual", "ipê-amarelo", "Handroanthus serratifolius",
    adult_height=(6.0, 25.0), young_height=(1.5, 5.0), crown_max=21.0,  # copa ampla
    colors={"Leaf": ((0.06, 0.13, 0.035), (0.42, 0.33, 0.10), 0.55),
            "Bark": ((0.36, 0.33, 0.29), (0.48, 0.44, 0.38), 0.85)},
    trunk_fraction=0.32, children=(4, 4, 4, 3), branch_angle=(40.0, 35.0), length_ratio=(0.5, 0.55, 0.5, 0.45),
    leaf_length=0.18, leaf_width=0.08, leaves_per_twig=40, phototropism=0.12, wiggle=0.14,
    variants=(
        Tree("SM_Ipe_Flor_01", seed=1401, height=13.0, trunk_diameter=0.38),
        Tree("SM_Ipe_Flor_02", seed=1409, height=9.0, trunk_diameter=0.28),
        Tree("SM_Ipe_Folha_01", seed=1401, height=13.0, trunk_diameter=0.38),
        Tree("SM_Ipe_Folha_02", seed=1423, height=17.0, trunk_diameter=0.45),
    ),
)
# A forma florida: no lugar das folhas, cachos de flores amarelas nas pontas dos ramos. Mesmo esqueleto e semente
# da com folhas (Flor_01 e Folha_01 são a mesma árvore nas duas estações).
for _v in IPE.variants:
    if "_Flor_" in _v.name:
        _v.flowering = True
        _v.colors = {"Leaf": ((0.80, 0.56, 0.02), (0.60, 0.42, 0.05), 0.55)}

# Arbusto da capoeira: não achamos levantamento que nomeie os arbustos das capoeiras de Alcântara. É um arbusto
# genérico, de vários caules, de 1,5 a 4 m, com folha média: ESTIMATIVA nossa, até haver fonte.
ARBUSTO = Species(
    "ArbustoCapoeira", "Babacual", "arbusto da capoeira", "(genérico)",
    adult_height=(1.2, 4.5), young_height=(0.5, 1.5), crown_max=6.0,
    colors={"Leaf": ((0.06, 0.12, 0.035), (0.40, 0.31, 0.11), 0.55),
            "Bark": ((0.24, 0.20, 0.16), (0.14, 0.12, 0.10), 0.85)},
    trunk_fraction=0.12, children=(5, 4, 3), branch_angle=(38.0, 42.0), length_ratio=(0.6, 0.55, 0.5),
    leaf_length=0.10, leaf_width=0.045, leaves_per_twig=18, phototropism=0.18, wiggle=0.16,
    variants=(
        Tree("SM_ArbustoCapoeira_01", seed=1501, height=2.2, trunk_diameter=0.06, stems=4),
        Tree("SM_ArbustoCapoeira_02", seed=1509, height=3.4, trunk_diameter=0.08, stems=3),
        Tree("SM_ArbustoCapoeira_03", seed=1511, height=1.6, trunk_diameter=0.05, stems=5),
    ),
)

BABACU_SPECIES = Species(
    "Babacu", BABACU_BIOME, "babaçu", "Attalea speciosa",
    adult_height=BABACU_HEIGHT_ADULT, young_height=BABACU_HEIGHT_YOUNG, crown_max=BABACU_CROWN_MAX,
    variants=BABACU,
)

# --- Comum: pedras ---------------------------------------------------------------------------------
# As falésias de Alcântara são sedimentares: Formação Barreiras por cima e o Membro Alcântara da Formação
# Itapecuru (pelitos, arenitos e dolomitos) por baixo. Na base da falésia da Baronesa, um terraço de
# abrasão de dolomito, a pedra do calçamento da cidade. Não achamos fonte para crosta laterítica em
# Alcântara (ela é do Gurupi, no Pará), por isso o bioma tem arenito e dolomito, e não laterita.
# Os tamanhos são nossos: blocos caídos das falésias e lajes aflorando no chão.
# Mesmo gerador para as duas pedras (build_flora.rock): um corpo arredondado, cortado por planos de
# fratura com quinas suaves e enrugado por ruído. O que muda está em `shape`.

# Detalhes de superfície, das fontes de geologia e de fotos das falésias: o arenito do Barreiras é mosqueado
# (vermelho, amarelo e branco de caulim), com estratificação cruzada, níveis ferruginosos mais duros e
# seixos de quartzo; o arenito costeiro ganha alvéolos de intemperismo (tafoni). O dolomito é laminado,
# com cavidades de dissolução e fraturas no topo das lajes do terraço. As medidas desses detalhes são
# estimativas nossas.

class Rock:
    """Uma pedra, um tufo de cascalho ou uma calçada de lajes. `size` = (comprimento, largura) em m;
    `height` é a altura acima do chão, exata: o gerador estica cada pedra em z até o topo chegar a ela.
    kind: "rock", "gravel" (`pieces` pedras pequenas num disco de `size`) ou "pavement" (`pieces` lajes
    lado a lado, separadas por juntas, numa área de `size`). `chips` são lascas nas quinas e `cracks`,
    fendas que atravessam a pedra."""

    def __init__(self, name, seed, size, height, sink=SINK, cuts=5, kind="rock", pieces=0, detail=5, chips=None,
                 cracks=1, crown_max=None):
        self.name = name
        self.seed = seed
        self.size = size
        self.height = height
        self.sink = sink              # m abaixo do chão (as pedras pequenas descem menos que os 0,5 m das plantas)
        self.cuts = cuts              # planos de fratura
        self.kind = kind
        self.pieces = pieces
        self.detail = detail          # subdivisões da icosfera: 5 = 20 mil triângulos, 6 = 80 mil
        self.chips = cuts * 3 if chips is None else chips
        self.cracks = cracks
        self.young = False
        self.height_range = (0.85 * height, 1.15 * height) if kind != "gravel" else (0.02, height)
        if crown_max:
            self.crown_max = crown_max  # a calçada de lajes passa do limite da espécie


ARENITO = Species(
    "Arenito", "Comum", "arenito do Barreiras", "Formação Barreiras",
    adult_height=(0.02, 3.0), young_height=None, crown_max=4.0,
    # avermelhado e mosqueado: o R mistura manchas claras de caulim no vermelho de óxido de ferro
    colors={"Stone": ((0.34, 0.11, 0.045), (0.50, 0.37, 0.24), 0.92)},
    builder="rock", noise=0.035, noise_scale=1.3, bedding=(0.24, 0.02), mottle=(3.0, 0.4), pits=0, edge=0.05,
    cross_bedding=(0.05, 0.004),  # m: espaçamento e fundura das lâminas inclinadas
    ferro=0.35,                   # parte das camadas que vira nível ferruginoso, escuro e saliente
    tafoni=(0.07, 0.035, 0.35),   # alvéolos: tamanho da célula (m), fundura (m), parte da superfície
    pebbles=0.6,                  # seixos de quartzo e nódulos de ferro: densidade relativa
    variants=(
        Rock("SM_Arenito_Boulder_01", seed=1001, size=(1.9, 1.4), height=1.1, cuts=6, detail=6),
        Rock("SM_Arenito_Boulder_02", seed=1013, size=(1.1, 0.9), height=0.6, sink=0.3, cuts=5),
        Rock("SM_Arenito_Boulder_03", seed=1019, size=(2.4, 1.9), height=1.45, cuts=5, detail=6, cracks=2),
        Rock("SM_Arenito_Block_01", seed=1027, size=(2.6, 1.5), height=1.3, cuts=9, detail=6, cracks=2),
        Rock("SM_Arenito_Block_02", seed=1031, size=(1.5, 1.0), height=0.85, cuts=8, cracks=2),
        Rock("SM_Arenito_Ledge_01", seed=1033, size=(2.3, 1.5), height=0.45, cuts=7, detail=6),
        Rock("SM_Arenito_Stone_01", seed=1035, size=(0.45, 0.35), height=0.24, sink=0.08, cuts=5, cracks=0, detail=4),
        Rock("SM_Arenito_Stone_02", seed=1037, size=(0.32, 0.25), height=0.16, sink=0.06, cuts=4, cracks=0, detail=4),
        Rock("SM_Arenito_Gravel_01", seed=1039, size=(2.4, 2.4), height=0.22, sink=0.06, kind="gravel",
             pieces=45, detail=3, cracks=0),
        Rock("SM_Arenito_Gravel_02", seed=1041, size=(1.6, 1.6), height=0.14, sink=0.05, kind="gravel",
             pieces=60, detail=2, cracks=0),
    ),
)

DOLOMITO = Species(
    "Dolomito", "Comum", "dolomito do Membro Alcântara", "Formação Itapecuru",
    adult_height=(0.02, 1.0), young_height=None, crown_max=4.5,
    # cinza-creme; o R escurece a pedra velha e úmida (e o líquen), o G marca as cavidades e as fendas
    colors={"Stone": ((0.30, 0.28, 0.23), (0.12, 0.115, 0.10), 0.85)},
    builder="rock", noise=0.025, noise_scale=2.0, bedding=None, mottle=(2.0, 0.5), pits=12, flat=True, edge=0.04,
    lamination=(0.035, 0.004),    # m: espaçamento e fundura das lâminas nas laterais
    top_cracks=0.45,              # m: tamanho das células de fratura no topo das lajes
    lichen=0.6,                   # manchas de líquen no topo: parte da superfície, relativa
    variants=(
        Rock("SM_Dolomito_Slab_01", seed=1103, size=(2.4, 1.6), height=0.28, cuts=6, detail=6),
        Rock("SM_Dolomito_Slab_02", seed=1117, size=(3.6, 2.2), height=0.35, cuts=7, detail=6),
        Rock("SM_Dolomito_Slab_03", seed=1121, size=(1.5, 1.1), height=0.2, sink=0.3, cuts=6),
        Rock("SM_Dolomito_Pavement_01", seed=1123, size=(4.0, 3.0), height=0.25, sink=0.3, kind="pavement",
             pieces=6, cuts=6, cracks=0, crown_max=5.5),
        Rock("SM_Dolomito_Stone_01", seed=1129, size=(0.7, 0.5), height=0.32, sink=0.12, cuts=6),
        Rock("SM_Dolomito_Stone_02", seed=1131, size=(0.5, 0.4), height=0.22, sink=0.08, cuts=6, cracks=0, detail=4),
        Rock("SM_Dolomito_Stone_03", seed=1137, size=(0.95, 0.6), height=0.42, sink=0.15, cuts=7),
        Rock("SM_Dolomito_Gravel_01", seed=1139, size=(2.0, 2.0), height=0.16, sink=0.05, kind="gravel",
             pieces=50, detail=2, cracks=0),
    ),
)

# --- Comum: cerca de arame farpado ---------------------------------------------------------------
# Medidas das normas de cercas de divisa de rodovias (DNIT 099/2009-ES e DER-PR ES-OC 11/18) e da
# especificação do arame (DNER-EM 366/97, que segue a NBR 6317):
#   4 fios: o de baixo a 0,30 m do chão, os outros a cada 0,40 m (0,30, 0,70, 1,10 e 1,50 m);
#   mourões de suporte a cada 2,50 m, cravados 0,50 m; esticadores cravados 0,60 m, a cada 50 m e nas
#   mudanças de direção, cada um com dois mourões de escora;
#   arame de dois fios de 1,6 mm torcidos, com farpas a cada 125 mm.
# Estimativas nossas: mourões de madeira roliça, sem casca, de 10 a 13 cm (suporte) e 20 cm (esticador),
# com 1,60 m acima do chão; escoras de 10 cm, do esticador a 1,0 m de altura até o chão a 1,5 m dele.
# Peças modulares: o trecho tem 10 m, com os mourões do meio, e as emendas (mourão, esticador ou canto)
# vão nas pontas, a cada 10 m. O fio passa na face +Y dos mourões, a FENCE_WIRE_Y do eixo da cerca.

FENCE_WIRES = (0.30, 0.70, 1.10, 1.50)  # m, altura de cada fio
FENCE_SPAN = 2.5                         # m entre mourões
FENCE_BARB = 0.125                       # m entre farpas
FENCE_WIRE_Y = 0.065                     # m, do eixo da cerca até o fio
FENCE_POST_HEIGHT = 1.60                 # m acima do chão


class Fence:
    """Uma peça da cerca. kind: "trecho" (fios e mourões do meio, de −length/2 a +length/2 em x),
    "mourao" (um mourão de suporte, para as emendas), "esticador" (com uma escora para cada lado, em x)
    ou "canto" (esticador com escoras em +X e +Y: as duas pernas da cerca saem nessas direções)."""

    def __init__(self, name, seed, kind, length=10.0):
        self.name = name
        self.seed = seed
        self.kind = kind
        self.length = length
        self.young = False
        self.sink = 0.60 if kind in ("esticador", "canto") else 0.50
        self.height_range = (FENCE_POST_HEIGHT - 0.06, FENCE_POST_HEIGHT + 0.06)


CERCA = Species(
    "Cerca", "Comum", "cerca de arame farpado", "4 fios, mourões de madeira",
    adult_height=(1.5, 1.7), young_height=None, crown_max=10.5,
    # madeira velha e cinza, mais escura e úmida no pé (R); arame galvanizado, com ferrugem nas manchas (R)
    # o 4º valor é o metálico
    colors={"Wood": ((0.40, 0.37, 0.33), (0.10, 0.08, 0.06), 0.88),
            "Wire": ((0.52, 0.52, 0.50), (0.24, 0.10, 0.04), 0.45, 1.0)},
    builder="fence",
    variants=(
        Fence("SM_Cerca_Trecho_01", seed=1201, kind="trecho"),
        Fence("SM_Cerca_Trecho_02", seed=1213, kind="trecho"),
        Fence("SM_Cerca_Mourao_01", seed=1227, kind="mourao"),
        Fence("SM_Cerca_Esticador_01", seed=1231, kind="esticador"),
        Fence("SM_Cerca_Canto_01", seed=1249, kind="canto"),
    ),
)

# --- Comum: poste da rede elétrica rural -----------------------------------------------------------
# Poste de concreto armado de seção duplo T (DT), 11 m / 300 daN, da Neoenergia DIS-ETE-011 rev. 06
# (Anexo I, Tabela 1, e Anexo II, Desenho 1), que segue a NBR 8451:
#   face A (a das "gavetas", os rebaixos) de 140 mm no topo a 448 mm na base;
#   face B (a lisa) de 110 mm no topo a 330 mm na base;
#   engastamento e = 0,10 L + 0,60 = 1,70 m; a primeira gaveta começa a 4,525 m do topo (T) e os furos
#   vão do topo até 4,50 m dele (M), 44 por face, a cada 100 mm, o primeiro a 150 mm (face A) ou 100 mm
#   (face B) do topo; traço de referência a 3,00 m da base e identificação gravada na face B a 4,00 m.
#   Furos de 19 mm (Eletropaulo NTE-8.280, Anexo A).
# Estruturas N1 (trifásica em tangente) e U1 (monofásica), da Neoenergia DIS-NOR-018 rev. 01 (Anexo I,
# Estruturas 1 e 6): cruzeta de fibra reta de 90 × 90 mm e 2,4 m, a 150 mm do topo, com duas mãos-francesas
# planas de 710 mm e três isoladores de pilar de porcelana; na U1, o isolador fica num suporte no topo e o
# neutro a 0,95 m abaixo dele; na N1, o neutro vai no furo mais perto dessa distância (1,00 m da cruzeta). Cabo 4 AWG CAA (Swan), de 6,35 mm (catálogo, ASTM B232); vãos rurais de
# 80 m para cima, com flecha de 0,33 m no vão de 80 m a 10 °C (Quadro 10 da DIS-NOR-018).
# Transformador a 7,0 m do chão (Light PTL0426DT/18, exemplo 3).
# ESTIMATIVAS nossas, medidas no desenho ou de fotos: a posição dos isoladores na cruzeta, o tamanho do
# isolador de pilar, a alma de 50 mm e as mesas das gavetas,
# o comprimento das gavetas, o transformador (45 kVA) e a flecha de 0,45 m numa tarde quente.

POLE_LENGTH = 11.0                      # m, comprimento nominal
POLE_EMBED = 0.10 * POLE_LENGTH + 0.60  # m enterrados: 1,70
POLE_ABOVE = POLE_LENGTH - POLE_EMBED   # m acima do chão: 9,30
POLE_A = (0.140, 0.448)  # m, face A (das gavetas) no topo e na base: a medida em Y, ao longo da cruzeta
POLE_B = (0.110, 0.330)  # m, face B (lisa) no topo e na base: a medida em X, ao longo da linha
POLE_GAVETA_TOP = 4.525  # m do topo até a primeira gaveta
POLE_GAVETA_BASE = 0.25  # m da base até o fim da última gaveta
POLE_HOLES = 44          # furos por face, a cada 100 mm
POLE_HOLE_D = 0.019      # m
POLE_MARK = 3.00         # m da base: traço de referência
POLE_ID = 4.00           # m da base: identificação gravada
CROSSARM = (2.40, 0.09)  # m: comprimento e lado da seção da cruzeta de fibra
CROSSARM_DROP = 0.15     # m do topo do poste ao eixo da cruzeta: o parafuso passa no primeiro furo da face A
PHASES_N1 = (-1.10, -0.45, 1.10)  # m, y dos três isoladores na cruzeta (estimativa, do desenho)
INSULATOR_H = 0.25       # m, do apoio do isolador ao eixo do cabo (estimativa)
NEUTRAL_FROM_TOP = 1.15  # m do topo ao neutro: o furo da face A mais perto de 0,95 m abaixo da cruzeta
U1_SUPPORT = 0.05        # m do topo do poste ao apoio do isolador da U1
CONDUCTOR_D = 0.00635    # m, 4 AWG CAA
SPAN = 80.0              # m, o vão modular
SPAN_SAG = 0.45          # m, flecha no meio do vão
TRAFO_Z = 7.0            # m do chão ao centro do transformador
CLEARANCE = 5.5          # m: nenhum cabo do vão desce abaixo disso


def pole_half(z):
    """Meias medidas da seção do poste DT na altura z (m, a partir do chão): (x, y) = (B/2, A/2)."""
    t = (z + POLE_EMBED) / POLE_LENGTH
    return (POLE_B[1] + (POLE_B[0] - POLE_B[1]) * t) / 2, (POLE_A[1] + (POLE_A[0] - POLE_A[1]) * t) / 2


def pole_wires(kind):
    """Os pontos onde os cabos passam, em relação ao pivô do poste: [(x, y, z)], fases e depois o neutro.
    A cruzeta e o neutro ficam na face −X (o lado da fonte, como pede a norma)."""
    zc = POLE_ABOVE - CROSSARM_DROP
    xc = -(pole_half(zc)[0] + CROSSARM[1] / 2)
    zn = POLE_ABOVE - NEUTRAL_FROM_TOP
    neutral = (-(pole_half(zn)[0] + 0.10), 0.0, zn)
    if kind.endswith("u1"):
        return [(0.0, 0.0, POLE_ABOVE + U1_SUPPORT + INSULATOR_H), neutral]
    return [(xc, y, zc + CROSSARM[1] / 2 + INSULATOR_H) for y in PHASES_N1] + [neutral]


class Pole:
    """Uma peça da rede. kind: "n1" (poste com a cruzeta trifásica), "u1" (monofásico), "trafo" (N1 com
    chaves fusíveis, para-raios e transformador) ou "vao_n1"/"vao_u1" (os cabos de um vão de SPAN metros,
    de −SPAN/2 a +SPAN/2 em x, com o pivô no chão, no meio)."""

    def __init__(self, name, seed, kind, height_range):
        self.name = name
        self.seed = seed
        self.kind = kind
        self.young = False
        self.height_range = height_range
        if kind.startswith("vao"):
            self.z_min = None  # os cabos ficam no ar: a verificação confere a altura livre
            self.crown_max = SPAN + 1.0
        else:
            self.sink = POLE_EMBED


POSTE_REDE = Species(
    "PosteRede", "Comum", "poste da rede elétrica rural", "concreto duplo T de 11 m, estruturas N1 e U1",
    adult_height=(9.0, 10.0), young_height=None, crown_max=3.0,
    # concreto cinza com manchas de chuva e terra (R); porcelana marrom vidrada; cruzeta de fibra e
    # transformador cinza; ferragens galvanizadas e cabo de alumínio, que escurecem com o tempo (R)
    colors={"Precast": ((0.42, 0.41, 0.38), (0.17, 0.16, 0.14), 0.90),
            "Ceramic": ((0.24, 0.10, 0.05), (0.14, 0.07, 0.04), 0.18),
            "Paint": ((0.46, 0.47, 0.46), (0.22, 0.18, 0.13), 0.55),
            "Wire": ((0.56, 0.56, 0.55), (0.28, 0.27, 0.25), 0.50, 1.0)},
    builder="pole", mirror_export=True,  # tem texto e direção: veja export_unreal
    variants=(
        Pole("SM_PosteRede_N1_01", seed=1301, kind="n1", height_range=(9.35, 9.55)),
        Pole("SM_PosteRede_U1_01", seed=1307, kind="u1", height_range=(9.50, 9.75)),
        Pole("SM_PosteRede_Trafo_01", seed=1319, kind="trafo", height_range=(9.35, 9.55)),
        Pole("SM_PosteRede_VaoN1_01", seed=1321, kind="vao_n1", height_range=(9.30, 9.55)),
        Pole("SM_PosteRede_VaoU1_01", seed=1327, kind="vao_u1", height_range=(9.45, 9.75)),
    ),
)

# --- Comum: poste de iluminação ------------------------------------------------------------------
# Postes de aço galvanizado, cônicos e contínuos, fixados por flange com chumbadores (tipo II), da
# especificação EM-RIOLUZ-04 (Rioluz, emissão 20; itens 3.3.2 e 3.3.3):
#   curvo de 9 m de altura útil: projeção do braço de 2,50 m, raio de curvatura de 2,55 m, ponta de 58 mm;
#   braços múltiplos a 180° (dois); retos de 12 m (topo de 114 mm, com adaptador) e de 20 m (topo de 125 mm);
#   conicidade entre 1:80 e 1:100 (usamos 1:90); galvanizados a fogo, com o topo tampado.
#   A altura útil vai do plano de assentamento (o flange) ao topo.
# ESTIMATIVAS nossas, de fotos e catálogos: o arco do braço de 80° com a ponta subindo 10°, o flange, os
# chumbadores e a base de concreto, a janela de inspeção, as luminárias e os projetores de LED (genéricos),
# o número de projetores e a inclinação deles, a coroa e o captor da torre e os gomos de 16 lados da torre.

LAMP_TIP_D = 0.058          # m, ponta do poste curvo
LAMP_TAPER = 1.0 / 90.0     # m de diâmetro por m de comprimento
LAMP_ARM = 2.50             # m, projeção do braço
LAMP_BEND_R = 2.55          # m, raio de curvatura do braço
LAMP_BEND = 80.0            # graus de curva: a ponta sai 10° acima da horizontal
LAMP_PLINTH = 0.10          # m: a base de concreto sobe isto acima do chão; o flange assenta nela
FLOOD_TILT = 30.0           # graus abaixo da horizontal, nos projetores do poste de 12 m
CROWN_TILT = 25.0           # graus abaixo da horizontal, nos projetores da coroa da torre


class Lamp:
    """Um poste de iluminação. kind: "curvo" (braços curvos, `arms` deles), "reto12" (12 m com quatro
    projetores numa travessa) ou "torre20" (20 m, coroa com oito projetores). Os sockets Light_NN ficam
    no centro da lente de cada luminária, com o yaw para onde ela aponta; o feixe desce, como a lente."""

    def __init__(self, name, seed, kind, height_range, arms=1, sink=0.8):
        self.name = name
        self.seed = seed
        self.kind = kind
        self.arms = arms
        self.young = False
        self.height_range = height_range
        self.sink = sink
        if kind == "curvo":
            self.light_yaws = [180.0 * k for k in range(arms)]
        elif kind == "reto12":
            self.light_yaws = [0.0] * 4
        else:
            self.light_yaws = [45.0 * k for k in range(8)]
        self.sockets = [f"Light_{k + 1:02d}" for k in range(len(self.light_yaws))]
        if kind == "torre20":  # e o suporte da luz de obstáculo, no topo (SM_LuzObstaculo_01 vai nele)
            self.sockets.append("Obstacle_01")
            self.light_yaws.append(0.0)


POSTE_LUZ = Species(
    "PosteLuz", "Comum", "poste de iluminação", "aço galvanizado cônico, curvo e reto, com LED",
    adult_height=(9.0, 22.0), young_height=None, crown_max=7.5,
    # aço galvanizado (o R escurece o zinco velho); base de concreto; luminárias cinza-escuro; lente escura
    # com os LEDs claros (a "cor seca" do slot Lens é a dos LEDs)
    colors={"Wire": ((0.62, 0.63, 0.62), (0.36, 0.36, 0.34), 0.42, 1.0),
            "Precast": ((0.46, 0.45, 0.42), (0.20, 0.19, 0.17), 0.90),
            "Paint": ((0.13, 0.135, 0.14), (0.20, 0.18, 0.15), 0.45),
            "Lens": ((0.07, 0.075, 0.08), (0.85, 0.86, 0.88), 0.08)},
    builder="lamp", mirror_export=True,  # tem texto e direção: veja export_unreal
    variants=(
        Lamp("SM_PosteLuz_Curvo_01", seed=1401, kind="curvo", height_range=(9.1, 9.5)),
        Lamp("SM_PosteLuz_CurvoDuplo_01", seed=1409, kind="curvo", height_range=(9.1, 9.5), arms=2),
        Lamp("SM_PosteLuz_Projetores_01", seed=1423, kind="reto12", height_range=(12.1, 12.7), sink=1.0),
        Lamp("SM_PosteLuz_Torre_01", seed=1433, kind="torre20", height_range=(21.0, 22.0), sink=2.0),
    ),
)

# --- Comum: placas da base ----------------------------------------------------------------------
# Só o que conta a história de uma base de lançamento: área restrita no perímetro e alertas dos riscos de
# verdade (explosivos, querosene, oxigênio líquido, chama), mais a zona de exclusão da contagem.
# Regras da ABNT NBR 16820, reproduzidas na Nota Técnica 2-05 (3ª ed., 2023) do CBMERJ:
#   área da placa A > L² / 200 (L = distância de leitura, em m, até 50 m);
#   alerta: triângulo de fundo amarelo, faixa triangular e pictograma pretos (Tabela 4: A-1 alerta geral,
#   sempre com mensagem escrita; A-2 risco de incêndio; A-3 risco de explosão);
#   proibição: círculo de fundo branco, faixa e barra diametral vermelhas, pictograma preto (Tabela 3:
#   P-2 proibido produzir chama); cores: vermelha 5R 4/14, amarela 5Y 8/12 (Munsell, Tabela 2);
#   letras em caixa alta, com altura h = L / 125 (Tabela 8: 100 mm a 12 m);
#   nível superior: a 1,80 m ou mais do chão.
# ESTIMATIVAS nossas: os textos e o tamanho de cada placa (para a distância de leitura de cada uma),
# a chapa de alumínio de 2 mm com a borda dobrada, os postes de 2" galvanizados com 0,6 m enterrados e
# as abraçadeiras. O desenho dos pictogramas é simplificado, no espírito dos da norma.

SIGN_BOTTOM = 1.80          # m do chão à borda de baixo da placa (nível superior)
SIGN_POST_D = 0.060         # m, poste de aço galvanizado de 2"


class Sign:
    """Uma placa. kind: "restrita" (retangular, área restrita), "cerca" (pequena, amarrada nos fios da
    cerca), "alerta" (triângulo e mensagem; `symbol` = "!", "fogo" ou "explosao"), "proibido" (círculo,
    proibido produzir chama) ou "exclusao" (zona de exclusão, com a faixa zebrada). `size` = (largura,
    altura) da chapa, em m; `lines` = as linhas de texto."""

    def __init__(self, name, seed, kind, size, lines=(), symbol=None, posts=1, height_range=None):
        self.name = name
        self.seed = seed
        self.kind = kind
        self.size = size
        self.lines = lines
        self.symbol = symbol
        self.posts = posts
        self.young = False
        if kind == "cerca":
            self.z_min = None      # fica no ar, presa nos fios de 1,10 e 1,50 m
            self.clearance = 1.0
            self.height_range = (1.45, 1.6)
        else:
            self.sink = 0.6
            self.height_range = height_range or (SIGN_BOTTOM + size[1] - 0.02, SIGN_BOTTOM + size[1] + 0.12)


PLACA = Species(
    "Placa", "Comum", "placa da base", "NBR 16820: área restrita, alerta e proibição",
    adult_height=(1.4, 4.0), young_height=None, crown_max=2.2,
    # Sign: branco, com o vermelho no R e o preto no G; SignYellow: amarelo, com o preto no G
    colors={"Sign": ((0.80, 0.80, 0.78), (0.62, 0.02, 0.03), 0.40),
            "SignYellow": ((0.80, 0.62, 0.0), (0.45, 0.33, 0.05), 0.40),
            "Wire": ((0.60, 0.61, 0.60), (0.34, 0.33, 0.31), 0.45, 1.0)},
    builder="sign", mirror_export=True,  # tem texto: veja export_unreal
    variants=(
        Sign("SM_Placa_AreaRestrita_01", seed=1501, kind="restrita", size=(1.20, 0.90), posts=2,
             lines=("ÁREA RESTRITA", "ACESSO PROIBIDO", "A PESSOAS NÃO", "AUTORIZADAS")),
        Sign("SM_Placa_AreaRestritaCerca_01", seed=1503, kind="cerca", size=(0.60, 0.38),
             lines=("ÁREA RESTRITA", "PROIBIDA A ENTRADA")),
        Sign("SM_Placa_Explosivos_01", seed=1507, kind="alerta", size=(0.60, 0.85), symbol="explosao",
             lines=("PERIGO", "EXPLOSIVOS")),
        Sign("SM_Placa_Inflamavel_01", seed=1511, kind="alerta", size=(0.60, 0.85), symbol="fogo",
             lines=("CUIDADO", "INFLAMÁVEL")),
        Sign("SM_Placa_Oxigenio_01", seed=1513, kind="alerta", size=(0.60, 0.85), symbol="!",
             lines=("OXIGÊNIO LÍQUIDO", "OXIDANTE E", "FRIO EXTREMO")),
        Sign("SM_Placa_ProibidoChama_01", seed=1517, kind="proibido", size=(0.60, 0.85),
             lines=("PROIBIDO", "PRODUZIR CHAMA")),
        Sign("SM_Placa_ZonaExclusao_01", seed=1519, kind="exclusao", size=(1.80, 1.20), posts=2,
             lines=("ZONA DE EXCLUSÃO", "DE LANÇAMENTO", "NÃO ULTRAPASSE", "DURANTE A CONTAGEM")),
    ),
)

# --- Comum: biruta --------------------------------------------------------------------------------
# Toda base de lançamento tem uma: o vento decide se o lançamento sai. Padrão da OACI (Anexo 14, pela
# Wikipédia, "Windsock"): cone truncado de tecido, com 3,6 m ou mais de comprimento e 0,9 m na boca; de
# preferência laranja e branco, em cinco faixas alternadas, com a primeira e a última na cor mais
# escura. Fica toda esticada com 15 nós ou mais; com 6 nós, pende uns 30° abaixo da horizontal (Transport
# Canada, idem). ESTIMATIVAS nossas: o mastro de 6 m, a ponta de 0,45 m e a armação da boca.
# Peças separadas: o mastro tem o socket "Sock" no pivô, e as três mangas (cheia, a meia e murcha) têm o
# pivô no eixo do giro e apontam para +X: o código gira a manga com o vento e troca a peça com a força.

WINDSOCK = (3.6, 0.9, 0.45)  # m: comprimento, boca e ponta
WINDSOCK_MAST = 6.0          # m, do chão ao pivô


class Windsock:
    def __init__(self, name, seed, kind, droop=0.0, height_range=None):
        self.name = name
        self.seed = seed
        self.kind = kind          # "mastro" ou "manga"
        self.droop = droop        # graus abaixo da horizontal (0 = cheia; 90 = murcha, pendurada)
        self.young = False
        if kind == "mastro":
            self.sink = 0.8
            self.sockets = ["Sock"]
            self.light_yaws = [0.0]
            self.height_range = (WINDSOCK_MAST, WINDSOCK_MAST + 0.3)
        else:
            self.z_min = None     # a manga fica no ar, presa no mastro pelo socket
            self.clearance = -4.0  # o pivô é a origem: a manga murcha desce até uns 3,7 m abaixo dele
            self.crown_max = 2 * WINDSOCK[0] + 1.0
            self.height_range = height_range


BIRUTA = Species(
    "Biruta", "Comum", "biruta", "OACI: cone de 3,6 × 0,9 m, laranja e branco",
    adult_height=(-4.0, 7.0), young_height=None, crown_max=2.0,
    # o tecido: laranja-aviação, com o branco das faixas no R; o mastro galvanizado
    colors={"Cloth": ((0.85, 0.16, 0.02), (0.82, 0.82, 0.80), 0.80),
            "Wire": ((0.60, 0.61, 0.60), (0.34, 0.33, 0.31), 0.45, 1.0)},
    builder="windsock",
    variants=(
        Windsock("SM_Biruta_Mastro_01", seed=1601, kind="mastro"),
        Windsock("SM_Biruta_MangaCheia_01", seed=1603, kind="manga", droop=2.0, height_range=(0.3, 0.7)),
        Windsock("SM_Biruta_MangaMeia_01", seed=1607, kind="manga", droop=30.0, height_range=(0.3, 0.7)),
        Windsock("SM_Biruta_MangaMurcha_01", seed=1609, kind="manga", droop=80.0, height_range=(0.3, 0.7)),
    ),
)

# --- Comum: luz de obstáculo ----------------------------------------------------------------------
# Luz de obstáculo de baixa intensidade, tipo A: vermelha, fixa, 10 cd ou mais, 360° (OACI, Anexo 14,
# Vol. I, 6.3.2, pelo catálogo da Orga). Vai no topo das estruturas altas: a torre de iluminação ganha um
# socket "Obstacle_01" para ela, e a torre da plataforma também poderá ganhar. ESTIMATIVAS nossas: a
# luminária de LED de 15 cm, com a cúpula vermelha e a base de alumínio.


class ObstacleLight:
    def __init__(self, name, seed):
        self.name = name
        self.seed = seed
        self.kind = "luz"
        self.young = False
        self.sink = 0.0
        self.sockets = ["Light_01"]
        self.light_yaws = [0.0]
        self.height_range = (0.14, 0.2)


LUZ_OBSTACULO = Species(
    "LuzObstaculo", "Comum", "luz de obstáculo", "OACI tipo A: vermelha, fixa, 10 cd",
    adult_height=(0.1, 0.3), young_height=None, crown_max=0.3,
    colors={"Lens": ((0.45, 0.02, 0.02), (0.75, 0.10, 0.06), 0.10),
            "Paint": ((0.13, 0.135, 0.14), (0.20, 0.18, 0.15), 0.45)},
    builder="obstacle",
    variants=(ObstacleLight("SM_LuzObstaculo_01", seed=1701),),
)

# --- Comum: contêineres ---------------------------------------------------------------------------
# Numa base, o contêiner é depósito de equipamento e escritório de campanha de lançamento. Medidas da ISO 668
# (pela Wikipédia e pela especificação técnica de um contêiner seco de 20 pés, container-box.com):
#   20 pés: 6,058 × 2,438 × 2,591 m; 40 pés: 12,192 m; porta de 2,338 × 2,280 m;
#   laterais de aço de 1,6 mm (2,0 mm nas pontas), corrugadas na vertical em trapézio; frente corrugada;
#   teto estampado; portas de 2,0 mm corrugadas na horizontal, quatro dobradiças por folha, duas barras de
#   travamento galvanizadas por folha, com cames e batentes; trilhos de cima de 60 × 60 mm e de baixo em
#   "C" de 158 mm; bolsos de empilhadeira de 360 × 115 mm, a 2,05 m de centro a centro (só no de 20 pés);
#   os cantos (ISO 1161) passam 6 mm acima do teto e uns 8 mm para fora das paredes.
# Perfis da corrugação, de uma especificação de fabricante: lateral com face externa de 72 mm, interna de
# 70 mm, rampas de 68 mm, 36 mm de fundura e passo de 278 mm; frente com faces de 110 e 104 mm, rampas de
# 18 mm e 45,6 mm; teto com 20 mm de fundura e passo de 209 mm; porta com 5 corrugações de 36 mm.
# ESTIMATIVAS nossas: as cores, a ferrugem, os amassados, as barras de 33 mm, os cantos de 178 × 162 ×
# 118 mm e, no escritório, as janelas com grade, a porta, o ar-condicionado e a escada.

CONTAINER_W = 2.438
CONTAINER_H = 2.591
CONTAINER_L = {"20": 6.058, "40": 12.192}
CORNER_FITTING = (0.178, 0.162, 0.118)  # m: comprimento, largura e altura dos cantos


class Container:
    """Um contêiner. size: "20" ou "40" (pés); kind: "fechado", "aberto" (as portas abertas a 270°,
    encostadas nas laterais) ou "escritorio" (20 pés com porta, janelas, ar-condicionado e escada).
    O pivô fica no chão, no meio; a frente em −X e as portas em +X. `colors` = cores próprias."""

    def __init__(self, name, seed, size, kind, colors, code):
        self.name = name
        self.seed = seed
        self.size = size
        self.kind = kind
        self.colors = colors
        self.code = code          # código do dono e número de série (fictícios), pintado nas portas e nas laterais
        self.young = False
        self.sink = 0.0           # apoiado no chão (ou em calços) pelos cantos de baixo
        self.height_range = (CONTAINER_H - 0.01, CONTAINER_H + 0.01)
        self.crown_max = 2 * math.hypot(CONTAINER_L[size] / 2, CONTAINER_W / 2 + 0.8) + 0.2


RUST = (0.20, 0.075, 0.03)  # a "cor seca" da pintura dos contêineres: ferrugem

CONTEINER = Species(
    "Conteiner", "Comum", "contêiner", "ISO 668: 20 e 40 pés, seco, e escritório",
    adult_height=(2.5, 2.7), young_height=None, crown_max=13.0,
    # cada contêiner tem a sua cor (colors na variação); a ferrugem é a cor seca (R)
    colors={"Wire": ((0.58, 0.59, 0.58), (0.30, 0.22, 0.16), 0.50, 1.0),
            "Wood": ((0.34, 0.24, 0.15), (0.16, 0.11, 0.07), 0.85)},
    builder="container", mirror_export=True,  # tem texto: veja export_unreal
    variants=(
        Container("SM_Conteiner_20_01", seed=1801, size="20", kind="fechado", code=("OVCU", "104227", "3"),
                  colors={"Paint": ((0.05, 0.16, 0.40), RUST, 0.55)}),
        Container("SM_Conteiner_20_Aberto_01", seed=1803, size="20", kind="aberto", code=("OVCU", "104315", "0"),
                  colors={"Paint": ((0.34, 0.07, 0.04), RUST, 0.60)}),
        Container("SM_Conteiner_40_01", seed=1807, size="40", kind="fechado", code=("OVCU", "402118", "6"),
                  colors={"Paint": ((0.10, 0.26, 0.14), RUST, 0.55)}),
        Container("SM_Conteiner_Escritorio_01", seed=1811, size="20", kind="escritorio", code=("OVCU", "107002", "1"),
                  colors={"Paint": ((0.72, 0.72, 0.68), RUST, 0.50)}),
    ),
)

# Todas as espécies, na ordem em que o gerador e a importação as percorrem.
# --- Grama genérica ---------------------------------------------------------------------------------
# O "matinho" de qualquer sítio: gramínea de campo sem espécie definida, para cobrir o chão em massa.
# Por ser genérica, as medidas são faixas NOSSAS, de gramíneas de campo e pasto comuns no Brasil, e não
# de uma fonte: folha linear de 3 a 8 mm de largura, touceiras de 20 a 50 cm, hastes floridas de 50 a
# 90 cm e gramado baixo de 8 a 25 cm. Ficam no contrato como estimativa.

class Grass:
    """Uma variação de grama. kind: "tufo" (uma touceira saindo de um ponto), "mancha" (um pedaço de
    gramado de `size` metros, feito de várias touceiras pequenas, mais ralo nas bordas para não mostrar
    a emenda quando espalhado) ou "espiga" (touceira com hastes floridas). `dry` é a fração de folhas
    secas. `sink`: a base desce pouco, porque um tufo é pequeno e não flutua num terreno inclinado."""

    def __init__(self, name, seed, height, blades, kind="tufo", spread=0.12, size=0.0, dry=0.08, culms=0,
                 sink=0.05, width=(0.004, 0.008)):
        self.name = name
        self.seed = seed
        self.height = height          # m, a folha mais alta antes de curvar (a medida final sai menor)
        self.blades = blades          # folhas (na mancha: no total)
        self.kind = kind
        self.spread = spread          # m, raio da base da touceira
        self.size = size              # m, lado da mancha
        self.dry = dry
        self.culms = culms            # hastes floridas
        self.sink = sink
        self.width = width            # m, largura da folha: (mín, máx)
        self.young = False
        if kind == "espiga":
            self.height_range = (0.45, 1.0)
        elif kind == "mancha":
            self.height_range = (0.06, 0.35)
        elif kind == "gramado":
            self.height_range = (0.03, 0.10)
        else:
            self.height_range = (0.15, 0.6)
        if kind == "mancha":
            self.crown_max = size * 1.6


GRAMA = Species(
    "Grama", "Comum", "grama", "Poaceae (genérica)",
    adult_height=(0.15, 0.6), young_height=(0.15, 0.6), crown_max=1.4,
    colors={"Leaf": ((0.085, 0.16, 0.035), (0.46, 0.38, 0.17), 0.60),
            "Fruit": ((0.30, 0.25, 0.14), (0.40, 0.33, 0.20), 0.75)},
    builder="grass",
    variants=(
        Grass("SM_Grama_Tufo_01", seed=901, height=0.36, blades=170),
        Grass("SM_Grama_Tufo_02", seed=907, height=0.26, blades=110, spread=0.10, dry=0.12),
        Grass("SM_Grama_Tufo_03", seed=911, height=0.46, blades=240, spread=0.16),
        Grass("SM_Grama_Seca_01", seed=919, height=0.36, blades=150, dry=0.75),
        Grass("SM_Grama_Espiga_01", seed=929, height=0.45, blades=150, kind="espiga", culms=7),
        Grass("SM_Grama_Mancha_01", seed=937, height=0.18, blades=1100, kind="mancha", size=1.0, sink=0.08),
        Grass("SM_Grama_Mancha_02", seed=941, height=0.26, blades=1700, kind="mancha", size=1.5, sink=0.10,
              dry=0.15),
    ),
)


# --- Jardim: as plantas dos prédios ----------------------------------------------------------------------------------------------
# Paisagismo brasileiro comum, para os jardins das construções: a copa é cheia, porque a árvore é adubada e podada. Quem as gera é o garden_flora.py. As alturas
# são as de árvores de rua ainda jovens; os números de folhas são ESTIMATIVAS nossas, até a copa fechar.

# Oiti (Moquilea tomentosa): a árvore de sombra mais plantada nas ruas do Brasil, de copa redonda e fechada. 8 a 15 m; folhas de 7 a 14 cm × 3 a 5 cm.
OITI = Species(
    "Oiti", "Jardim", "oiti", "Moquilea tomentosa",
    adult_height=(4.0, 12.0), young_height=(2.0, 5.0), crown_max=12.0,
    colors={"Leaf": ((0.070, 0.165, 0.030), (0.32, 0.34, 0.07), 0.45),
            "Bark": ((0.21, 0.185, 0.155), (0.33, 0.30, 0.26), 0.90)},
    builder="garden_tree", clear=0.27, spread=0.80, light=1500, twigs=3, twig=0.38, leaves=18, leaf=(0.130, 0.050), bear=3,
    variants=(
        Tree("SM_Oiti_01", seed=2001, height=7.5, trunk_diameter=0.30, sink=0.12),
        Tree("SM_Oiti_02", seed=2011, height=6.0, trunk_diameter=0.22, sink=0.12),
        Tree("SM_Oiti_03", seed=2027, height=9.0, trunk_diameter=0.38, sink=0.12),
    ),
)

# Ipê-amarelo de jardim, em flor: na estiagem ele perde as folhas e fica só com os cachos. O ipê do cenário (IPE) é o de mata, mais alto e ralo.
IPE_JARDIM = Species(
    "IpeJardim", "Jardim", "ipê-amarelo de jardim", "Handroanthus chrysotrichus",
    adult_height=(4.0, 10.0), young_height=(2.0, 5.0), crown_max=10.0,
    colors={"Leaf": ((0.86, 0.56, 0.010), (0.70, 0.36, 0.010), 0.55),
            "Bark": ((0.26, 0.23, 0.20), (0.40, 0.37, 0.33), 0.90)},
    builder="garden_tree", clear=0.32, spread=0.78, light=1250, twigs=3, twig=0.19, leaves=0, leaf=(0.0, 0.0), bear=2, bloom=True, flowers=8, rise=0.10,
    variants=(
        Tree("SM_IpeJardim_01", seed=2101, height=6.5, trunk_diameter=0.22, sink=0.12),
        Tree("SM_IpeJardim_02", seed=2113, height=5.2, trunk_diameter=0.17, sink=0.12),
    ),
)

# Palmeira-imperial (Roystonea oleracea): estipe liso e cinza, palmito verde e folhas de 3 a 5 m. Chega a 30 m; num jardim novo, de 8 a 14 m.
PALMEIRA_IMPERIAL = Species(
    "PalmeiraImperial", "Jardim", "palmeira-imperial", "Roystonea oleracea",
    adult_height=(7.0, 18.0), young_height=(2.0, 6.0), crown_max=11.0,
    colors={"Leaf": ((0.055, 0.135, 0.03), (0.40, 0.33, 0.13), 0.50),
            "Bark": ((0.44, 0.42, 0.38), (0.56, 0.54, 0.50), 0.85)},
    builder="pinnate_palm", leaves=17, leaf_length=(3.0, 3.8), pinnae=105, pinna_length=0.72, pinna_width=0.036, pinna_angle=42.0, pinna_droop=0.9,
    elevation=(82.0, -4.0), bend=(35.0, 62.0), crownshaft=1.5, root_cone=0.0, spines=0.0, plumose=0.55, dead=False,
    variants=(
        Tree("SM_PalmeiraImperial_01", seed=2201, height=12.0, trunk_diameter=0.42),
        Tree("SM_PalmeiraImperial_02", seed=2213, height=9.0, trunk_diameter=0.38),
    ),
)

# Ixora (Ixora coccinea): arbusto de folha brilhante, com umbelas vermelhas quase o ano todo.
IXORA = Species(
    "Ixora", "Jardim", "ixora", "Ixora coccinea",
    adult_height=(0.5, 1.8), young_height=(0.3, 0.8), crown_max=2.4,
    colors={"Leaf": ((0.045, 0.125, 0.025), (0.26, 0.28, 0.06), 0.35),
            "Bark": ((0.20, 0.16, 0.12), (0.30, 0.25, 0.20), 0.90),
            "Fruit": ((0.72, 0.045, 0.018), (0.85, 0.20, 0.03), 0.60)},
    builder="garden_shrub", spread=1.15, twigs=330, twig=0.16, leaves=9, leaf=(0.075, 0.034), umbels=46,
    variants=(
        Tree("SM_Ixora_01", seed=2301, height=0.95, trunk_diameter=0.02, stems=9, sink=0.12),
        Tree("SM_Ixora_02", seed=2311, height=0.72, trunk_diameter=0.02, stems=8, sink=0.12),
    ),
)


class Hedge:
    """Um módulo de um metro de cerca-viva, ao longo de X."""

    def __init__(self, name, seed, height, width, leaves):
        self.name, self.seed, self.height, self.width, self.leaves = name, seed, height, width, leaves
        self.kind, self.young, self.sink = "modulo", False, 0.10


CERCA_VIVA = Species(
    "CercaViva", "Jardim", "cerca-viva", "Buxus sempervirens",
    adult_height=(0.3, 1.6), young_height=(0.3, 1.6), crown_max=1.4,
    colors={"Leaf": ((0.085, 0.190, 0.034), (0.26, 0.36, 0.06), 0.68),
            "Bark": ((0.20, 0.17, 0.13), (0.30, 0.26, 0.20), 0.90)},
    builder="hedge", leaf=(0.036, 0.021),
    variants=(
        Hedge("SM_CercaViva_01", seed=2401, height=0.90, width=0.60, leaves=13500),
        Hedge("SM_CercaViva_Baixa_01", seed=2411, height=0.45, width=0.45, leaves=8000),
    ),
)

# Gramado cortado (grama-esmeralda, Zoysia japonica): folhas de 2 a 4 mm, aparadas a 3–5 cm. Um quadrado de 1 m que emenda de lado a lado.
GRAMADO = Species(
    "Gramado", "Jardim", "gramado cortado", "Zoysia japonica",
    adult_height=(0.03, 0.10), young_height=(0.03, 0.10), crown_max=1.7,
    colors={"Leaf": ((0.105, 0.225, 0.035), (0.38, 0.40, 0.12), 0.85)},
    builder="lawn",
    variants=(
        Grass("SM_Gramado_01", seed=2501, height=0.060, blades=6400, kind="gramado", size=1.0, sink=0.03, dry=0.035, width=(0.0030, 0.0050)),
        Grass("SM_Gramado_02", seed=2511, height=0.060, blades=6400, kind="gramado", size=1.0, sink=0.03, dry=0.05, width=(0.0030, 0.0050)),
        Grass("SM_Gramado_03", seed=2521, height=0.066, blades=6100, kind="gramado", size=1.0, sink=0.03, dry=0.03, width=(0.0030, 0.0050)),
        # o quadrado de 25 cm, para as beiras e as curvas
        Grass("SM_Gramado_Beira_01", seed=2531, height=0.060, blades=400, kind="gramado", size=0.25, sink=0.03, dry=0.04, width=(0.0030, 0.0050)),
    ),
)

# Lírio-da-paz (Spathiphyllum wallisii): a planta de vaso mais comum em recepção e escritório. 40 a 90 cm; folhas de 15 a 25 cm e a flor branca, em vela.
LIRIO_VASO = Species(
    "LirioVaso", "Jardim", "lírio-da-paz", "Spathiphyllum wallisii",
    adult_height=(0.4, 1.0), young_height=(0.3, 0.6), crown_max=1.4,
    colors={"Leaf": ((0.050, 0.150, 0.028), (0.24, 0.30, 0.06), 0.50),
            "Fruit": ((0.86, 0.87, 0.80), (0.80, 0.72, 0.36), 0.50)},
    builder="garden_pot", leaves=125, leaf=(0.23, 0.092), flowers=7,
    variants=(Tree("SM_LirioVaso_01", seed=2601, height=0.70, trunk_diameter=0.02, sink=0.05),),
)

SPECIES = (BABACU_SPECIES, MANGUE_VERMELHO, SIRIUBA, MANGUE_BRANCO, SALSA_DA_PRAIA, CYPERUS, MURICI, CAJUEIRO,
           MANDACARU, CARNAUBA, BURITI, JUCARA, TUCUM, EMBAUBA, IPE, ARBUSTO, ARENITO, DOLOMITO, CERCA, POSTE_REDE, POSTE_LUZ, PLACA,
           BIRUTA, LUZ_OBSTACULO, CONTEINER, GRAMA, OITI, IPE_JARDIM, PALMEIRA_IMPERIAL, IXORA, CERCA_VIVA, GRAMADO, LIRIO_VASO)


def sink(v):
    """Quanto a variação desce abaixo do chão: SINK nas plantas, o valor próprio nas pedras."""
    return getattr(v, "sink", SINK)


def z_min(v):
    """O z mínimo esperado da malha: −sink, ou None nas peças que ficam no ar (os cabos de um vão)."""
    return v.z_min if hasattr(v, "z_min") else -sink(v)


def clearance(v):
    """Nas peças que ficam no ar: o z mínimo aceito (os cabos do vão, a placa da cerca, a manga)."""
    return getattr(v, "clearance", CLEARANCE)


def variant_colors(v):
    """Cores próprias da variação (os contêineres, um de cada cor): slot -> valores, como em Species.colors.
    Viram instâncias MI_<Variação>_<Slot>, sem o "SM_"."""
    return getattr(v, "colors", None) or {}


def crown_max(sp, v):
    """Limite do alcance horizontal: o da espécie, ou o da variação (um vão de cabos tem 80 m)."""
    return getattr(v, "crown_max", sp.crown_max)
