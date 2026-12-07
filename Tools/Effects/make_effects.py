"""Cria os materiais que o código usa: o M_Plume da pluma dos motores e o M_BaseGround do chão da base.

Roda dentro do editor completo, sem janela, por -ExecutePythonScript (veja Tools/Effects/build.sh). O grafo
é refeito a cada execução, então mudar o material é mudar este script e rodar de novo. A última linha é
"EFEITOS: OK" ou "EFEITOS: FALHOU".

M_Plume é aditivo e sem iluminação, para ser usado nas formas básicas da engine (/Engine/BasicShapes/Cone):
    brilho = Color × Intensity × perfil ao longo do comprimento × borda suave
- perfil: 1 na ponta do bocal e 0 na outra ponta, pela altura local da malha (o cone tem z de −50 a 50 cm).
  NozzleSide = +1 quando a ponta do bocal fica em z = +50, −1 quando fica em z = −50; Falloff afina a queda.
- borda suave: 1 − Fresnel, para a pluma não ter contorno duro.

M_BaseGround é o chão da base (M2.5, passo 4c): texturas com força total (GROUND_TEXTURES), e a foto de satélite que
o jogo tira ao abrir (o parâmetro Photo, guardada no cache local) só guia onde vai cada uma, projetada de cima pela
posição no mundo. Na primeira versão, a cor vinha da própria foto, e o chão continuava borrado de perto. AreaMin (cm, X e Y) e AreaSize (cm) dizem onde a foto cai. Com a
câmera da foto a −90° de pitch, o alto da imagem é o +X do mundo e a direita é o +Y:
    U = (Y − AreaMin.Y) / AreaSize        V = 1 − (X − AreaMin.X) / AreaSize
"""

import traceback

import unreal

EFFECTS = "/Game/Effects"

mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
MP = unreal.MaterialProperty


def log(*args):
    unreal.log_warning(" ".join(str(a) for a in args))


def fresh_material(name):
    path = f"{EFFECTS}/{name}"
    if eal.does_asset_exist(path):
        m = unreal.load_asset(path)
        mel.delete_all_material_expressions(m)
    else:
        m = tools.create_asset(name, EFFECTS, unreal.Material, unreal.MaterialFactoryNew())
    return m, path


def plume_material():
    m, path = fresh_material("M_Plume")
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("two_sided", True)

    def expr(cls, x, y):
        return mel.create_material_expression(m, cls, x, y)

    def scalar(name, value, x, y):
        e = expr(unreal.MaterialExpressionScalarParameter, x, y)
        e.set_editor_property("parameter_name", name)
        e.set_editor_property("default_value", value)
        return e

    def constant(value, x, y):
        e = expr(unreal.MaterialExpressionConstant, x, y)
        e.set_editor_property("r", value)
        return e

    def binary(cls, a, b, x, y, a_out="", b_out=""):
        e = expr(cls, x, y)
        mel.connect_material_expressions(a, a_out, e, "A")
        mel.connect_material_expressions(b, b_out, e, "B")
        return e

    color = expr(unreal.MaterialExpressionVectorParameter, -900, -200)
    color.set_editor_property("parameter_name", "Color")
    color.set_editor_property("default_value", unreal.LinearColor(1.0, 0.55, 0.2, 1.0))
    intensity = scalar("Intensity", 20.0, -900, 0)

    # Perfil ao longo do comprimento: t = saturate(0,5 + NozzleSide × z / 100), elevado a Falloff.
    local = expr(unreal.MaterialExpressionLocalPosition, -1500, 300)
    side = scalar("NozzleSide", 1.0, -1500, 450)
    z_side = binary(unreal.MaterialExpressionMultiply, local, side, -1300, 350, a_out="Z")
    z_norm = binary(unreal.MaterialExpressionMultiply, z_side, constant(0.01, -1300, 500), -1150, 350)
    t = binary(unreal.MaterialExpressionAdd, z_norm, constant(0.5, -1150, 500), -1000, 350)
    t_sat = expr(unreal.MaterialExpressionSaturate, -850, 350)
    mel.connect_material_expressions(t, "", t_sat, "")
    falloff = scalar("Falloff", 1.5, -850, 500)
    profile = expr(unreal.MaterialExpressionPower, -700, 350)
    mel.connect_material_expressions(t_sat, "", profile, "Base")
    mel.connect_material_expressions(falloff, "", profile, "Exponent")

    # Borda suave.
    fresnel = expr(unreal.MaterialExpressionFresnel, -850, 650)
    fresnel.set_editor_property("exponent", 1.5)
    edge = expr(unreal.MaterialExpressionOneMinus, -700, 650)
    mel.connect_material_expressions(fresnel, "", edge, "")

    shape = binary(unreal.MaterialExpressionMultiply, profile, edge, -550, 450)
    glow = binary(unreal.MaterialExpressionMultiply, color, intensity, -550, -100)
    emissive = binary(unreal.MaterialExpressionMultiply, glow, shape, -350, 150)
    mel.connect_material_property(emissive, "", MP.MP_EMISSIVE_COLOR)

    mel.recompile_material(m)
    eal.save_asset(path, only_if_is_dirty=False)
    log("M_Plume salvo em", path)


# As texturas de perto do chão da base: CC0 da Poly Haven (polyhaven.com), baixadas em 2K para
# Intermediate/Effects/Chao/ (fora do git) e importadas aqui. A origem de cada uma está no contrato de modelagem.
# Da textura ficam o desenho (o brilho em volta da média) e o relevo; a cor vem de uma paleta tirada da própria foto de
# Alcântara, porque as texturas prontas são de chão de clima temperado (o mato delas é bege ou oliva).
GROUND_TEXTURES = {
    # nome: (arquivo da Poly Haven, cor média da textura em sRGB, cor do chão em sRGB, ladrilho em cm)
    "Mato": ("grass_ground", (0.431, 0.376, 0.243), (0.205, 0.297, 0.177), 300.0),
    "Areia": ("coast_sand_01", (0.510, 0.447, 0.357), (0.737, 0.622, 0.507), 300.0),
    "Terra": ("red_dirt_mud_01", (0.494, 0.325, 0.208), (0.620, 0.470, 0.350), 300.0),
}
GROUND_SOURCE = unreal.Paths.project_intermediate_dir() + "Effects/Chao/"
DETAIL_CONTRAST = 1.25  # expoente do desenho da textura: acima de 1, mais contraste (1,5 deixava a repetição à vista)
# Contra a repetição do ladrilho: cada cor é lida também numa segunda escala, que não se encaixa na primeira, e as
# duas são somadas pela metade. A primeira versão, com uma escala só, mostrava um xadrez a cada 3 m.
SECOND_SCALE = 2.37
GUIDE_MIP_BIAS = 3.0   # a foto que guia o tipo de chão é lida no mipmap 3 (uns 10 m por pixel): transições suaves
MACRO_MEAN = 0.067     # brilho médio da foto em terra (linear, medido): a variação leve de claro e escuro é em volta dele
MACRO_STRENGTH = 0.7   # quanto dessa variação entra na cor (0,35 deixava o platô um gramado uniforme)
WATER_SRGB = (0.16, 0.24, 0.22)  # o mar: verde-acinzentado, como a água turva da costa do Maranhão
GROUND_FOLDER = f"{EFFECTS}/Chao"


def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def import_ground_textures():
    """Importa cada textura que ainda não existe. Devolve {nome: (cor, normal)}."""
    loaded = {}
    for name, (source, _, _, _) in GROUND_TEXTURES.items():
        pair = []
        for suffix, kind in (("diff", "D"), ("nor_dx", "N")):
            asset = f"{GROUND_FOLDER}/T_Chao_{name}_{kind}"
            if not eal.does_asset_exist(asset):
                task = unreal.AssetImportTask()
                task.set_editor_property("filename", f"{GROUND_SOURCE}{source}_{suffix}_2k.jpg")
                task.set_editor_property("destination_path", GROUND_FOLDER)
                task.set_editor_property("destination_name", f"T_Chao_{name}_{kind}")
                task.set_editor_property("automated", True)
                task.set_editor_property("save", False)
                tools.import_asset_tasks([task])
                texture = unreal.load_asset(asset)
                if kind == "N":
                    texture.set_editor_property("srgb", False)
                    texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
                eal.save_asset(asset, only_if_is_dirty=False)
                log("Textura importada:", asset)
            pair.append(unreal.load_asset(asset))
        loaded[name] = pair
    return loaded


def ground_material():
    textures = import_ground_textures()
    m, path = fresh_material("M_BaseGround")
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)

    def expr(cls, x, y):
        return mel.create_material_expression(m, cls, x, y)

    def binary(cls, a, b, x, y, a_out="", b_out=""):
        e = expr(cls, x, y)
        mel.connect_material_expressions(a, a_out, e, "A")
        mel.connect_material_expressions(b, b_out, e, "B")
        return e

    def unary(cls, a, x, y, a_out=""):
        e = expr(cls, x, y)
        mel.connect_material_expressions(a, a_out, e, "")
        return e

    def mask(source, channels, x, y, source_out=""):
        e = expr(unreal.MaterialExpressionComponentMask, x, y)
        for name in ("r", "g", "b", "a"):
            e.set_editor_property(name, name in channels)
        mel.connect_material_expressions(source, source_out, e, "")
        return e

    def constant(value, x, y):
        e = expr(unreal.MaterialExpressionConstant, x, y)
        e.set_editor_property("r", value)
        return e

    def constant3(rgb, x, y):
        e = expr(unreal.MaterialExpressionConstant3Vector, x, y)
        e.set_editor_property("constant", unreal.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))
        return e

    def scalar_param(name, value, x, y):
        e = expr(unreal.MaterialExpressionScalarParameter, x, y)
        e.set_editor_property("parameter_name", name)
        e.set_editor_property("default_value", value)
        return e

    def lerp(a, b, alpha, x, y, a_out="", b_out="", alpha_out=""):
        e = expr(unreal.MaterialExpressionLinearInterpolate, x, y)
        mel.connect_material_expressions(a, a_out, e, "A")
        mel.connect_material_expressions(b, b_out, e, "B")
        mel.connect_material_expressions(alpha, alpha_out, e, "Alpha")
        return e

    def luminance(color, x, y, color_out=""):
        return binary(unreal.MaterialExpressionDotProduct, color, constant3((0.2126, 0.7152, 0.0722), x - 200, y + 80), x, y, a_out=color_out)

    # As coordenadas da foto, projetada de cima (veja o começo do arquivo).
    world = expr(unreal.MaterialExpressionWorldPosition, -3200, 0)
    area_min = expr(unreal.MaterialExpressionVectorParameter, -3200, 250)
    area_min.set_editor_property("parameter_name", "AreaMin")
    area_min.set_editor_property("default_value", unreal.LinearColor(-250000.0, -250000.0, 0.0, 0.0))
    area_size = scalar_param("AreaSize", 500000.0, -3200, 450)
    u = binary(unreal.MaterialExpressionDivide,
               binary(unreal.MaterialExpressionSubtract, mask(world, "g", -2950, -50), mask(area_min, "g", -2950, 250), -2750, 0),
               area_size, -2550, 0)
    v_raw = binary(unreal.MaterialExpressionDivide,
                   binary(unreal.MaterialExpressionSubtract, mask(world, "r", -2950, 100), mask(area_min, "r", -2950, 350), -2750, 150),
                   area_size, -2550, 150)
    v = unary(unreal.MaterialExpressionOneMinus, v_raw, -2400, 150)

    # A foto só guia: lida desfocada (uns 10 m, pelo mipmap 3), para as transições entre os tipos de chão saírem suaves.
    guide = expr(unreal.MaterialExpressionTextureSampleParameter2D, -2100, -350)
    guide.set_editor_property("parameter_name", "Photo")
    guide.set_editor_property("texture", unreal.load_asset("/Engine/EngineResources/WhiteSquareTexture"))
    guide.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
    # Nível fixo, e não um desvio: com o desvio, a câmera de lado lia níveis ainda mais borrados, e a beira do mar saía
    # em blocos quadrados.
    guide.set_editor_property("mip_value_mode", unreal.TextureMipValueMode.TMVM_MIP_LEVEL)
    guide.set_editor_property("const_mip_value", GUIDE_MIP_BIAS)
    mel.connect_material_expressions(binary(unreal.MaterialExpressionAppendVector, u, v, -2250, -350), "", guide, "UVs")

    # Que chão é cada ponto, pela cor da foto: mato onde o verde domina, areia onde é claro, terra no resto.
    green = binary(unreal.MaterialExpressionSubtract, mask(guide, "g", -1900, -300, "RGB"),
                   binary(unreal.MaterialExpressionMax, mask(guide, "r", -2050, -200, "RGB"), mask(guide, "b", -2050, -100, "RGB"), -1900, -200),
                   -1750, -300)
    # O verde é medido em relação ao brilho do ponto: a copa da mata, escura, também conta como mato. Na primeira versão,
    # com o verde em valor absoluto, boa parte da mata do platô virou terra.
    green_relative = binary(unreal.MaterialExpressionDivide, green,
                            binary(unreal.MaterialExpressionMax, luminance(guide, -2050, -500, "RGB"), constant(0.01, -1900, -420), -1750, -450),
                            -1650, -300)
    veg = unary(unreal.MaterialExpressionSaturate, binary(unreal.MaterialExpressionMultiply, green_relative, constant(4.0, -1650, -150), -1550, -300), -1450, -300)
    bright = unary(unreal.MaterialExpressionSaturate,
                   binary(unreal.MaterialExpressionMultiply,
                          binary(unreal.MaterialExpressionSubtract, luminance(guide, -1900, 300, "RGB"), constant(0.18, -1900, 450), -1750, 300),
                          constant(8.0, -1750, 450), -1600, 300), -1450, 300)
    sand = binary(unreal.MaterialExpressionMultiply, bright, unary(unreal.MaterialExpressionOneMinus, veg, -1450, 150), -1300, 300)
    soil = unary(unreal.MaterialExpressionSaturate,
                 binary(unreal.MaterialExpressionSubtract,
                        binary(unreal.MaterialExpressionSubtract, constant(1.0, -1300, 500), veg, -1150, 500), sand, -1000, 500), -850, 500)

    # O mar, pela altura: abaixo de SeaLevel (cm).
    sea_level = scalar_param("SeaLevel", -4000.0, -1600, 700)
    water = unary(unreal.MaterialExpressionSaturate,
                  binary(unreal.MaterialExpressionMultiply,
                         binary(unreal.MaterialExpressionSubtract, sea_level, mask(world, "b", -1600, 800), -1450, 700),
                         constant(0.02, -1450, 850), -1300, 700), -1150, 700)
    land = unary(unreal.MaterialExpressionOneMinus, water, -1000, 750)

    # De longe, cada textura vira a cor média dela: o ladrilho repetido viraria um padrão. A troca vai de 300 m a 900 m.
    depth = expr(unreal.MaterialExpressionPixelDepth, -1600, 1000)
    far = unary(unreal.MaterialExpressionSaturate,
                binary(unreal.MaterialExpressionDivide,
                       binary(unreal.MaterialExpressionSubtract, depth, constant(30000.0, -1600, 1100), -1450, 1000),
                       constant(60000.0, -1450, 1150), -1300, 1000), -1150, 1000)
    near = unary(unreal.MaterialExpressionOneMinus, far, -1000, 1000)

    # As três texturas com força total, cada uma lida em duas escalas contra a repetição; a cor é a da textura, e a
    # normal, a mistura das três pelos mesmos pesos.
    land_color = None
    land_normal = None
    weights = {"Mato": veg, "Areia": sand, "Terra": soil}
    row = -900
    for name, (_, mean_srgb, ground_srgb, tile) in GROUND_TEXTURES.items():
        diffuse, normal = textures[name]
        mean_linear = [srgb_to_linear(c) for c in mean_srgb]
        mean_lum = 0.2126 * mean_linear[0] + 0.7152 * mean_linear[1] + 0.0722 * mean_linear[2]
        ground_linear = [srgb_to_linear(c) for c in ground_srgb]
        tile_uv = binary(unreal.MaterialExpressionDivide, mask(world, "rg", -1600, row), constant(tile, -1600, row + 100), -1450, row)
        d_near = expr(unreal.MaterialExpressionTextureSample, -1250, row - 120)
        d_near.set_editor_property("texture", diffuse)
        mel.connect_material_expressions(tile_uv, "", d_near, "UVs")
        # A segunda escala vai também girada 90° (os eixos trocados): as duas leituras não se alinham em direção nenhuma.
        swapped_uv = binary(unreal.MaterialExpressionAppendVector, mask(tile_uv, "g", -1450, row + 160), mask(tile_uv, "r", -1450, row + 220), -1380, row + 180)
        far_uv = binary(unreal.MaterialExpressionDivide, swapped_uv, constant(SECOND_SCALE, -1450, row + 280), -1350, row + 120)
        d_far = expr(unreal.MaterialExpressionTextureSample, -1250, row + 60)
        d_far.set_editor_property("texture", diffuse)
        mel.connect_material_expressions(far_uv, "", d_far, "UVs")
        d = binary(unreal.MaterialExpressionMultiply,
                   binary(unreal.MaterialExpressionAdd, d_near, d_far, -1100, row - 60, a_out="RGB", b_out="RGB"),
                   constant(0.5, -1100, row + 60), -1000, row - 60)
        # O desenho: o brilho da textura em volta do médio, com o contraste reforçado, limitado; vezes a cor do chão.
        pattern = expr(unreal.MaterialExpressionPower, -900, row)
        mel.connect_material_expressions(binary(unreal.MaterialExpressionDivide, luminance(d, -1000, row + 200),
                                                constant(mean_lum, -1000, row + 300), -950, row + 200), "", pattern, "Base")
        mel.connect_material_expressions(constant(DETAIL_CONTRAST, -1000, row + 380), "", pattern, "Exponent")
        pattern_clamped = expr(unreal.MaterialExpressionClamp, -800, row)
        mel.connect_material_expressions(pattern, "", pattern_clamped, "")
        pattern_clamped.set_editor_property("min_default", 0.4)
        pattern_clamped.set_editor_property("max_default", 1.8)
        ground = constant3(ground_linear, -800, row + 150)
        textured = binary(unreal.MaterialExpressionMultiply, ground, pattern_clamped, -700, row)
        color = lerp(textured, ground, far, -600, row)
        n = expr(unreal.MaterialExpressionTextureSample, -1250, row + 250)
        n.set_editor_property("texture", normal)
        n.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        mel.connect_material_expressions(tile_uv, "", n, "UVs")
        weighted = binary(unreal.MaterialExpressionMultiply, color, weights[name], -500, row)
        weighted_n = binary(unreal.MaterialExpressionMultiply, n, weights[name], -650, row + 250, a_out="RGB")
        land_color = weighted if land_color is None else binary(unreal.MaterialExpressionAdd, land_color, weighted, -500, row)
        land_normal = weighted_n if land_normal is None else binary(unreal.MaterialExpressionAdd, land_normal, weighted_n, -500, row + 250)
        row += 600

    # Da foto, só uma variação leve de claro e escuro, para o mapa não ficar uniforme: o brilho dela em volta da média.
    macro = expr(unreal.MaterialExpressionClamp, -650, -400)
    mel.connect_material_expressions(binary(unreal.MaterialExpressionDivide, luminance(guide, -900, -450, "RGB"),
                                            constant(MACRO_MEAN, -900, -350), -750, -400), "", macro, "")
    macro.set_editor_property("min_default", 0.6)
    macro.set_editor_property("max_default", 1.5)
    macro_mix = lerp(constant(1.0, -500, -450), macro, constant(MACRO_STRENGTH, -500, -350), -350, -400)
    land_final = binary(unreal.MaterialExpressionMultiply, land_color, macro_mix, -200, -200)

    # O mar: uma cor de água própria, mais lisa e reflexiva. Agora o mapa não precisa emendar com o Cesium.
    water_color = constant3([srgb_to_linear(c) for c in WATER_SRGB], -350, 150)
    base_color = lerp(land_final, water_color, water, -50, 0)
    mel.connect_material_property(base_color, "", MP.MP_BASE_COLOR)

    flat = constant3((0.0, 0.0, 1.0), -350, 600)
    detail_fade = binary(unreal.MaterialExpressionMultiply, near, land, -350, 750)
    normal_out = unary(unreal.MaterialExpressionNormalize, lerp(flat, land_normal, detail_fade, -200, 600), -50, 600)
    mel.connect_material_property(normal_out, "", MP.MP_NORMAL)

    mel.connect_material_property(lerp(constant(0.92, -200, 300), constant(0.12, -200, 380), water, -50, 300), "", MP.MP_ROUGHNESS)
    mel.connect_material_property(lerp(constant(0.3, -200, 450), constant(0.5, -200, 520), water, -50, 450), "", MP.MP_SPECULAR)

    mel.recompile_material(m)
    eal.save_asset(path, only_if_is_dirty=False)
    log("M_BaseGround salvo em", path)


try:
    plume_material()
    ground_material()
    log("EFEITOS: OK")
except Exception:
    log(traceback.format_exc())
    log("EFEITOS: FALHOU")
