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
    # nome: (arquivo da Poly Haven, cor média da textura em sRGB, cor do chão em sRGB, ladrilho em cm). O mato desceu de
    # (0,205; 0,297; 0,177) para um verde mais escuro e mais amarelo, o tom médio da grama 3D (passo 4d) vista de cima: com o
    # verde antigo, a borda do alcance da grama aparecia como um anel em volta da câmera.
    "Mato": ("grass_ground", (0.431, 0.376, 0.243), (0.190, 0.272, 0.150), 300.0),
    "Areia": ("coast_sand_01", (0.510, 0.447, 0.357), (0.737, 0.622, 0.507), 300.0),
    "Terra": ("red_dirt_mud_01", (0.494, 0.325, 0.208), (0.620, 0.470, 0.350), 300.0),
}
GROUND_SOURCE = unreal.Paths.project_intermediate_dir() + "Effects/Chao/"
DETAIL_CONTRAST = 1.1   # expoente do desenho da textura: acima de 1, mais contraste (com 1,25, os ladrilhos saltavam à vista)
# Contra a repetição do ladrilho: o ladrilhamento aleatório em hexágonos (veja HEX_TILING_HLSL). A versão anterior lia
# cada textura em duas escalas e somava as duas, o que só suavizava o xadrez a cada 3 m: de 50 a 300 m de altura, o chão
# continuava uma grade, como num jogo antigo.
HEX_CELLS_PER_TILE = 1.2  # hexágonos por ladrilho de textura, ao longo de cada eixo: cada um mostra um pedaço de 2,5 m
HEX_BLEND_SHARPNESS = 6.0  # expoente dos pesos dos três hexágonos: mais alto, emendas mais curtas (e menos lavadas)
FINE_SCALE = 3.3       # a leitura mais fina, de perto: o ladrilho de 3 m vira uns 0,9 m
GUIDE_MIP_BIAS = 3.0   # a foto que guia o tipo de chão é lida no mipmap 3 (uns 10 m por pixel): transições suaves
MACRO_MEAN = 0.067     # brilho médio da foto em terra (linear, medido): a variação leve de claro e escuro é em volta dele
MACRO_STRENGTH = 0.7   # quanto dessa variação entra na cor (0,35 deixava o platô um gramado uniforme)
OUTSIDE_FADE = 40000.0   # cm além da borda do mapa em que a faixa do horizonte vira só mata (com 1,5 km, as estradas da borda viravam listras)
WATER_SRGB = (0.16, 0.24, 0.22)
DIM_TINT = (0.10, 0.13, 0.22)  # fora do mapa, no modo mapa: escuro e azulado, como no Surviving Mars  # o mar: verde-acinzentado, como a água turva da costa do Maranhão
GROUND_FOLDER = f"{EFFECTS}/Chao"

# O ladrilhamento aleatório em hexágonos (Mikkelsen, "Practical Real-Time Hex-Tiling", JCGT 2022). O chão é coberto por
# uma grade de hexágonos; em cada um, a textura é lida girada e deslocada por um sorteio próprio, e cada ponto mistura as
# leituras dos três hexágonos em volta, pela proximidade. Assim nenhum pedaço da textura se repete na mesma posição, e a
# grade dos ladrilhos some. As derivadas da leitura são giradas junto, para o mipmap não saltar nas emendas. Com Normal
# = 1, a entrada é um mapa de normais (só X e Y guardados): o X e o Y giram com a leitura, para o relevo apontar certo,
# e a saída é a normal desempacotada, de −1 a 1, com o Z reconstruído, como a leitura comum de normal entrega.
HEX_TILING_HLSL = r"""
float2 st = UV * Cells * 3.46410162;
float2 sk = float2(st.x - 0.57735027 * st.y, 1.15470054 * st.y);
float2 baseId = floor(sk);
float3 t = float3(frac(sk), 0.0);
t.z = 1.0 - t.x - t.y;
float s = step(0.0, -t.z);
float s2 = 2.0 * s - 1.0;
float3 w = float3(-t.z * s2, s - t.y * s2, s - t.x * s2);
float2 v[3] = { baseId + float2(s, s), baseId + float2(s, 1.0 - s), baseId + float2(1.0 - s, s) };
float2 dx = ddx(UV);
float2 dy = ddy(UV);
float4 sum = 0.0;
float total = 0.0;
for (int i = 0; i < 3; ++i)
{
    float2 h = frac(sin(float2(dot(v[i], float2(127.1, 311.7)), dot(v[i], float2(269.5, 183.3)))) * 43758.5453);
    float a = h.x * 6.28318530;
    float c = cos(a);
    float sn = sin(a);
    float2x2 R = float2x2(c, -sn, sn, c);
    float2 uv = mul(R, UV) + h * 8.0;
    float4 texel = Tex.SampleGrad(TexSampler, uv, mul(R, dx), mul(R, dy));
    if (Normal > 0.5)
    {
        float2 n = texel.xy * 2.0 - 1.0;
        n = float2(c * n.x + sn * n.y, -sn * n.x + c * n.y);
        texel = float4(n, sqrt(saturate(1.0 - dot(n, n))), 1.0);
    }
    float wi = pow(max(w[i], 0.0), Sharpness);
    sum += texel * wi;
    total += wi;
}
return sum / max(total, 1e-5);
"""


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

    def hex_sample(texture, uv, is_normal, x, y):
        """Uma leitura da textura com o ladrilhamento aleatório (HEX_TILING_HLSL): RGBA, linear como a textura."""
        tex = expr(unreal.MaterialExpressionTextureObject, x - 250, y)
        tex.set_editor_property("texture", texture)
        if is_normal:
            # O nó lê o mapa cru (X e Y de 0 a 1) e o desempacota à mão, depois de girar.
            tex.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        node = expr(unreal.MaterialExpressionCustom, x, y)
        node.set_editor_property("code", HEX_TILING_HLSL)
        node.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT4)
        node.set_editor_property("description", "HexTiling")
        inputs = []
        for name in ("Tex", "UV", "Cells", "Sharpness", "Normal"):
            item = unreal.CustomInput()
            item.set_editor_property("input_name", name)
            inputs.append(item)
        node.set_editor_property("inputs", inputs)
        mel.connect_material_expressions(tex, "", node, "Tex")
        mel.connect_material_expressions(uv, "", node, "UV")
        mel.connect_material_expressions(constant(HEX_CELLS_PER_TILE, x - 250, y + 60), "", node, "Cells")
        mel.connect_material_expressions(constant(HEX_BLEND_SHARPNESS, x - 250, y + 120), "", node, "Sharpness")
        mel.connect_material_expressions(constant(1.0 if is_normal else 0.0, x - 250, y + 180), "", node, "Normal")
        return node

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

    # Que chão é cada ponto: o mapa de tipos (R mato, G areia, B terra), que o jogo tira da foto ao abrir e suaviza
    # (Terrain::BuildGroundClassMap, testado fora do motor). Na primeira versão, a classificação era feita aqui, com
    # limites duros sobre a foto desfocada, e a costa saía em blocos.
    classes = expr(unreal.MaterialExpressionTextureSampleParameter2D, -2100, -650)
    classes.set_editor_property("parameter_name", "Classes")
    classes.set_editor_property("texture", unreal.load_asset("/Engine/EngineResources/Black"))
    # O tipo "cor" é conferido só contra a textura padrão (sRGB); em jogo, o mapa de tipos, linear, é lido conforme o
    # formato dele. Com "cor linear", a Black padrão (sRGB) não deixava o material compilar.
    classes.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
    mel.connect_material_expressions(binary(unreal.MaterialExpressionAppendVector, u, v, -2250, -650), "", classes, "UVs")
    # Fora do mapa (a faixa do horizonte usa este mesmo material), o chão vira mata aos poucos: a borda do mapa de
    # tipos, estendida para fora, some em OUTSIDE_FADE cm. Dentro do mapa, a distância é zero e nada muda.
    area_max_x = binary(unreal.MaterialExpressionAdd, mask(area_min, "r", -2600, -1100), area_size, -2450, -1100)
    area_max_y = binary(unreal.MaterialExpressionAdd, mask(area_min, "g", -2600, -1000), area_size, -2450, -1000)
    wx = mask(world, "r", -2600, -1250)
    wy = mask(world, "g", -2600, -1180)
    out_x = binary(unreal.MaterialExpressionMax,
                   binary(unreal.MaterialExpressionSubtract, mask(area_min, "r", -2450, -1250), wx, -2300, -1250),
                   binary(unreal.MaterialExpressionSubtract, wx, area_max_x, -2300, -1150), -2150, -1200)
    out_y = binary(unreal.MaterialExpressionMax,
                   binary(unreal.MaterialExpressionSubtract, mask(area_min, "g", -2450, -1050), wy, -2300, -1050),
                   binary(unreal.MaterialExpressionSubtract, wy, area_max_y, -2300, -950), -2150, -1000)
    # A distância até o mapa: a raiz do produto escalar do vetor de fora com ele mesmo (o nó Distance não aceita a
    # posição de precisão dupla misturada com um vetor comum).
    out_vec = binary(unreal.MaterialExpressionAppendVector,
                     binary(unreal.MaterialExpressionMax, out_x, constant(0.0, -2150, -1300), -2050, -1250),
                     binary(unreal.MaterialExpressionMax, out_y, constant(0.0, -2150, -900), -2050, -950), -1950, -1100)
    out_dist = unary(unreal.MaterialExpressionSquareRoot,
                     binary(unreal.MaterialExpressionDotProduct, out_vec, out_vec, -1900, -1100), -1800, -1100)
    outside = unary(unreal.MaterialExpressionSaturate,
                    binary(unreal.MaterialExpressionDivide, out_dist, constant(OUTSIDE_FADE, -1850, -1000), -1750, -1100), -1650, -1100)
    veg = lerp(mask(classes, "r", -1700, -650), constant(1.0, -1700, -750), outside, -1550, -650)
    sand = lerp(mask(classes, "g", -1700, -550), constant(0.0, -1700, -500), outside, -1550, -550)
    soil = lerp(mask(classes, "b", -1700, -450), constant(0.0, -1700, -400), outside, -1550, -450)

    # O mar, pela altura: abaixo de SeaLevel (cm).
    sea_level = scalar_param("SeaLevel", -4000.0, -1600, 700)
    water = unary(unreal.MaterialExpressionSaturate,
                  binary(unreal.MaterialExpressionMultiply,
                         binary(unreal.MaterialExpressionSubtract, sea_level, mask(world, "b", -1600, 800), -1450, 700),
                         constant(0.02, -1450, 850), -1300, 700), -1150, 700)
    land = unary(unreal.MaterialExpressionOneMinus, water, -1000, 750)

    # De longe, cada textura vira a cor média dela: o ladrilho repetido viraria um padrão. A troca vai de 600 m a 2 km
    # (de 300 m a 900 m, a vista mais usada no RTS, entre 300 m e 1 km, ficava sem textura).
    depth = expr(unreal.MaterialExpressionPixelDepth, -1600, 1000)
    far = unary(unreal.MaterialExpressionSaturate,
                binary(unreal.MaterialExpressionDivide,
                       binary(unreal.MaterialExpressionSubtract, depth, constant(60000.0, -1600, 1100), -1450, 1000),
                       constant(140000.0, -1450, 1150), -1300, 1000), -1150, 1000)
    near = unary(unreal.MaterialExpressionOneMinus, far, -1000, 1000)
    # Bem perto (abaixo de 100 m, inteiro abaixo de 20 m), entra a leitura mais fina das texturas.
    close = unary(unreal.MaterialExpressionSaturate,
                  binary(unreal.MaterialExpressionDivide,
                         binary(unreal.MaterialExpressionSubtract, constant(10000.0, -1600, 1250), depth, -1450, 1250),
                         constant(8000.0, -1450, 1350), -1300, 1250), -1150, 1250)
    # A variação da foto some de perto, onde ela vira mancha borrada: nada abaixo de 50 m, inteira a partir de 250 m.
    macro_near = unary(unreal.MaterialExpressionSaturate,
                       binary(unreal.MaterialExpressionDivide,
                              binary(unreal.MaterialExpressionSubtract, depth, constant(5000.0, -1600, 1450), -1450, 1450),
                              constant(20000.0, -1450, 1550), -1300, 1450), -1150, 1450)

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
        # A leitura de sempre, com o ladrilhamento aleatório: um pedaço de textura girado e deslocado em cada hexágono.
        d_mid = mask(hex_sample(diffuse, tile_uv, False, -1250, row - 120), "rgb", -1100, row - 60)
        # De perto, uma segunda leitura, mais fina (FINE_SCALE do ladrilho): quanto mais perto, mais detalhe.
        fine_uv = binary(unreal.MaterialExpressionMultiply, tile_uv, constant(FINE_SCALE, -1450, row + 340), -1350, row + 300)
        d_fine = mask(hex_sample(diffuse, fine_uv, False, -1250, row + 360), "rgb", -1100, row + 360)
        d_close = binary(unreal.MaterialExpressionMultiply,
                         binary(unreal.MaterialExpressionAdd, d_mid, d_fine, -1100, row + 300),
                         constant(0.5, -1100, row + 380), -1050, row + 300)
        d = lerp(d_mid, d_close, close, -1000, row - 60)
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
        # A normal com o mesmo ladrilhamento: o relevo da textura também não pode mostrar a grade.
        n = mask(hex_sample(normal, tile_uv, True, -1250, row + 250), "rgb", -1100, row + 250)
        weighted = binary(unreal.MaterialExpressionMultiply, color, weights[name], -500, row)
        weighted_n = binary(unreal.MaterialExpressionMultiply, n, weights[name], -650, row + 250)
        land_color = weighted if land_color is None else binary(unreal.MaterialExpressionAdd, land_color, weighted, -500, row)
        land_normal = weighted_n if land_normal is None else binary(unreal.MaterialExpressionAdd, land_normal, weighted_n, -500, row + 250)
        row += 600

    # Da foto, só uma variação leve de claro e escuro, para o mapa não ficar uniforme: o brilho dela em volta da média.
    macro = expr(unreal.MaterialExpressionClamp, -650, -400)
    mel.connect_material_expressions(binary(unreal.MaterialExpressionDivide, luminance(guide, -900, -450, "RGB"),
                                            constant(MACRO_MEAN, -900, -350), -750, -400), "", macro, "")
    macro.set_editor_property("min_default", 0.6)
    macro.set_editor_property("max_default", 1.5)
    macro_inside = lerp(constant(1.0, -500, -450), macro, constant(MACRO_STRENGTH, -500, -350), -350, -400)
    # Fora do mapa, a foto não existe: no lugar dela, uma variação larga de ruído (uns 600 m), em volta de 1.
    outside_noise = expr(unreal.MaterialExpressionNoise, -500, -600)
    outside_noise.set_editor_property("scale", 0.0017)
    outside_noise.set_editor_property("levels", 3)
    outside_noise.set_editor_property("output_min", 0.75)
    outside_noise.set_editor_property("output_max", 1.15)
    mel.connect_material_expressions(world, "", outside_noise, "Position")
    macro_mix = lerp(macro_inside, outside_noise, outside, -250, -500)
    macro_final = lerp(constant(1.0, -350, -250), macro_mix, macro_near, -250, -300)
    land_final = binary(unreal.MaterialExpressionMultiply, land_color, macro_final, -200, -200)

    # O mar: uma cor de água própria, mais lisa e reflexiva. Agora o mapa não precisa emendar com o Cesium.
    water_color = constant3([srgb_to_linear(c) for c in WATER_SRGB], -350, 150)
    base_color = lerp(land_final, water_color, water, -50, 0)
    # O modo mapa da câmera da base escurece tudo fora do mapa (o entorno usa este material): Dim vai de 0 a 1.
    dim = scalar_param("Dim", 0.0, -200, 120)
    dimmed = binary(unreal.MaterialExpressionMultiply, base_color, constant3(DIM_TINT, -200, 200), -100, 150)
    mel.connect_material_property(lerp(base_color, dimmed, dim, 50, 50), "", MP.MP_BASE_COLOR)

    flat = constant3((0.0, 0.0, 1.0), -350, 600)
    detail_fade = binary(unreal.MaterialExpressionMultiply, near, land, -350, 750)
    normal_out = unary(unreal.MaterialExpressionNormalize, lerp(flat, land_normal, detail_fade, -200, 600), -50, 600)
    mel.connect_material_property(normal_out, "", MP.MP_NORMAL)

    mel.connect_material_property(lerp(constant(0.92, -200, 300), constant(0.12, -200, 380), water, -50, 300), "", MP.MP_ROUGHNESS)
    mel.connect_material_property(lerp(constant(0.3, -200, 450), constant(0.5, -200, 520), water, -50, 450), "", MP.MP_SPECULAR)

    mel.recompile_material(m)
    eal.save_asset(path, only_if_is_dirty=False)
    log("M_BaseGround salvo em", path)


def horizon_materials():
    """M_BaseHorizon e M_BaseSea, o fundo da vista da base (M2.5, passo 4c2).

    M_BaseHorizon pinta a faixa de terreno fictício em volta do mapa, de propósito sem textura: areia perto do mar e a
    cor da mata acima, com uma variação larga de claro e escuro, para não ser um tapete liso. M_BaseSea é a água lisa,
    da mesma cor do mar do mapa.
    """
    m, path = fresh_material("M_BaseHorizon")
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)

    def expr(cls, x, y):
        return mel.create_material_expression(m, cls, x, y)

    def binary(cls, a, b, x, y, a_out="", b_out=""):
        e = expr(cls, x, y)
        mel.connect_material_expressions(a, a_out, e, "A")
        mel.connect_material_expressions(b, b_out, e, "B")
        return e

    def constant(value, x, y):
        e = expr(unreal.MaterialExpressionConstant, x, y)
        e.set_editor_property("r", value)
        return e

    def constant3(rgb, x, y):
        e = expr(unreal.MaterialExpressionConstant3Vector, x, y)
        e.set_editor_property("constant", unreal.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))
        return e

    world = expr(unreal.MaterialExpressionWorldPosition, -1400, 0)
    z = expr(unreal.MaterialExpressionComponentMask, -1200, 0)
    for name in ("r", "g", "b", "a"):
        z.set_editor_property(name, name == "b")
    mel.connect_material_expressions(world, "", z, "")
    sea = expr(unreal.MaterialExpressionScalarParameter, -1200, 150)
    sea.set_editor_property("parameter_name", "SeaLevel")
    sea.set_editor_property("default_value", -4100.0)
    # Areia até 3 m acima do mar, mata acima de 8 m, misturadas entre os dois.
    above = binary(unreal.MaterialExpressionSubtract, z, sea, -1000, 50)
    t = expr(unreal.MaterialExpressionSaturate, -700, 50)
    mel.connect_material_expressions(binary(unreal.MaterialExpressionDivide,
                                            binary(unreal.MaterialExpressionSubtract, above, constant(300.0, -1000, 200), -850, 50),
                                            constant(500.0, -850, 200), -750, 50), "", t, "")
    sand = constant3([srgb_to_linear(c) for c in GROUND_TEXTURES["Areia"][2]], -700, -200)
    forest = constant3([srgb_to_linear(c) for c in GROUND_TEXTURES["Mato"][2]], -700, -100)
    lerp_color = expr(unreal.MaterialExpressionLinearInterpolate, -500, -100)
    mel.connect_material_expressions(sand, "", lerp_color, "A")
    mel.connect_material_expressions(forest, "", lerp_color, "B")
    mel.connect_material_expressions(t, "", lerp_color, "Alpha")
    # A variação larga: um ruído de uns 600 m, entre 55% e 95% do brilho, a média do mapa (a textura e a foto o escurecem).
    noise = expr(unreal.MaterialExpressionNoise, -700, 250)
    noise.set_editor_property("scale", 0.0017)
    noise.set_editor_property("levels", 3)
    noise.set_editor_property("output_min", 0.55)
    noise.set_editor_property("output_max", 0.95)
    mel.connect_material_expressions(world, "", noise, "Position")
    color = binary(unreal.MaterialExpressionMultiply, lerp_color, noise, -300, 0)
    mel.connect_material_property(color, "", MP.MP_BASE_COLOR)
    mel.connect_material_property(constant(0.95, -300, 200), "", MP.MP_ROUGHNESS)
    mel.connect_material_property(constant(0.3, -300, 300), "", MP.MP_SPECULAR)
    mel.recompile_material(m)
    eal.save_asset(path, only_if_is_dirty=False)
    log("M_BaseHorizon salvo em", path)

    m, path = fresh_material("M_BaseSea")
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    water = mel.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -600, 0)
    water.set_editor_property("constant", unreal.LinearColor(*[srgb_to_linear(c) for c in WATER_SRGB], 1.0))
    sea_dim = mel.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -600, 150)
    sea_dim.set_editor_property("parameter_name", "Dim")
    sea_dim.set_editor_property("default_value", 0.0)
    tint = mel.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -600, 250)
    tint.set_editor_property("constant", unreal.LinearColor(*DIM_TINT, 1.0))
    sea_dimmed = mel.create_material_expression(m, unreal.MaterialExpressionMultiply, -450, 150)
    mel.connect_material_expressions(water, "", sea_dimmed, "A")
    mel.connect_material_expressions(tint, "", sea_dimmed, "B")
    sea_color = mel.create_material_expression(m, unreal.MaterialExpressionLinearInterpolate, -300, 0)
    mel.connect_material_expressions(water, "", sea_color, "A")
    mel.connect_material_expressions(sea_dimmed, "", sea_color, "B")
    mel.connect_material_expressions(sea_dim, "", sea_color, "Alpha")
    mel.connect_material_property(sea_color, "", MP.MP_BASE_COLOR)
    rough = mel.create_material_expression(m, unreal.MaterialExpressionConstant, -400, 200)
    rough.set_editor_property("r", 0.25)  # com 0,12, a reflexão calculada na tela deixava as bordas da imagem claras
    mel.connect_material_property(rough, "", MP.MP_ROUGHNESS)
    spec = mel.create_material_expression(m, unreal.MaterialExpressionConstant, -400, 300)
    spec.set_editor_property("r", 0.5)
    mel.connect_material_property(spec, "", MP.MP_SPECULAR)
    mel.recompile_material(m)
    eal.save_asset(path, only_if_is_dirty=False)
    log("M_BaseSea salvo em", path)


try:
    plume_material()
    ground_material()
    horizon_materials()
    log("EFEITOS: OK")
except Exception:
    log(traceback.format_exc())
    log("EFEITOS: FALHOU")
