"""Cria os materiais que o código usa: o M_Plume da pluma dos motores e o M_BaseGround do chão da base.

Roda dentro do editor completo, sem janela, por -ExecutePythonScript (veja Tools/Effects/build.sh). O grafo
é refeito a cada execução, então mudar o material é mudar este script e rodar de novo. A última linha é
"EFEITOS: OK" ou "EFEITOS: FALHOU".

M_Plume é aditivo e sem iluminação, para ser usado nas formas básicas da engine (/Engine/BasicShapes/Cylinder): a chama
é calculada como um volume (PLUME_HLSL), percorrendo o raio da câmera dentro da malha, com turbulência que escorre
para trás, tremor, diamantes de choque e a cor pela temperatura. NozzleSide = +1 quando o bocal fica em z = +50
(o envelope), −1 quando fica em z = −50 (o núcleo).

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


PLUME_HLSL = r"""
// Chama de um motor, como um volume: percorre o raio da câmera dentro da caixa da malha (o cilindro das formas
// básicas, de -50 a 50 cm em x, y e z) e soma a emissão de uma chama analítica. Sem absorção: é só luz.
// s vai de 0 no bocal a 1 na cauda; rho é a distância ao eixo dividida pelo raio da chama naquele ponto.
// NozzleSide < 0 é o núcleo (o jato que afina); > 0 é o envelope (sai com o raio do bocal e se abre).
struct FPlumeFns
{
    float Hash(float3 p)
    {
        p = frac(p * 0.3183099 + 0.1);
        p *= 17.0;
        return frac(p.x * p.y * p.z * (p.x + p.y + p.z));
    }
    float Noise(float3 x)
    {
        float3 i = floor(x);
        float3 f = frac(x);
        f = f * f * (3.0 - 2.0 * f);
        return lerp(lerp(lerp(Hash(i), Hash(i + float3(1, 0, 0)), f.x),
                         lerp(Hash(i + float3(0, 1, 0)), Hash(i + float3(1, 1, 0)), f.x), f.y),
                    lerp(lerp(Hash(i + float3(0, 0, 1)), Hash(i + float3(1, 0, 1)), f.x),
                         lerp(Hash(i + float3(0, 1, 1)), Hash(i + float3(1, 1, 1)), f.x), f.y), f.z);
    }
    float Fbm(float3 p)
    {
        float a = 0.5, sum = 0.0;
        for (int k = 0; k < 3; k++)
        {
            sum += a * Noise(p);
            p = p * 2.03 + 17.1;
            a *= 0.5;
        }
        return sum / 0.875;
    }
    // Cor pela temperatura: vermelho-alaranjado na borda fria, amarelo e quase branco no miolo quente.
    float3 Heat(float h)
    {
        float3 c = lerp(float3(1.0, 0.3, 0.05), float3(1.0, 0.58, 0.16), saturate(h * 2.0));
        return lerp(c, float3(1.0, 0.88, 0.6), saturate(h * 2.0 - 1.0));
    }
};
FPlumeFns F;

bool bCore = NozzleSide < 0.0;
float3 Cam = CamLocal;
float3 Dir = normalize(PixelLocal - Cam);
// Entrada e saída do raio na caixa da malha.
float3 Inv = 1.0 / (Dir + (abs(Dir) < 1e-6) * 1e-6);
float3 T1 = (-50.0 - Cam) * Inv;
float3 T2 = (50.0 - Cam) * Inv;
float3 TNear = min(T1, T2);
float3 TFar = max(T1, T2);
float Enter = max(max(max(TNear.x, TNear.y), TNear.z), 0.0);
float Exit = min(min(TFar.x, TFar.y), TFar.z);
// Cada raio é somado uma vez só: pela face da frente, ou pela de trás quando a câmera está dentro da caixa.
bool bInside = all(abs(Cam) < 50.0);
if ((FaceSign > 0.0) == bInside || Exit <= Enter)
{
    return float3(0, 0, 0);
}

const int Steps = 28;
float Dt = (Exit - Enter) / Steps;
float Jitter = F.Hash(float3(PixelLocal.xy * 7.13, frac(Time * 7.0) * 91.0));
float3 Sum = float3(0, 0, 0);
for (int i = 0; i < Steps; i++)
{
    float3 P = Cam + Dir * (Enter + Dt * (i + Jitter));
    float S = saturate(0.5 - NozzleSide * P.z / 100.0);
    float R = length(P.xy) / 50.0;
    // A chama some antes da parede da caixa: sem isso, o cilindro aparece como uma coluna de bordas retas.
    float Wall = 1.0 - smoothstep(0.6, 0.98, R);
    // Turbulência que escorre do bocal para a cauda, mais forte longe do bocal.
    float3 Q = float3(P.xy / 30.0, S * LengthFreq * 0.6 - Time * FlowSpeed) + Seed * 13.7;
    float N = F.Fbm(Q);
    float Turb = Turbulence * (0.25 + 0.75 * S);
    // A turbulência rasga a borda: o raio da chama varia com o ruído, mais longe do bocal.
    R *= 1.0 + (N - 0.5) * 1.8 * Turb;
    float Dens, Hot;
    if (bCore)
    {
        // Núcleo: um jato que afina, com os diamantes de choque (discos claros e periódicos) perto do bocal.
        float Rho = R / max(0.95 * (1.0 - S), 1e-3);
        float Phase = S * DiamondCount;
        float Diamond = pow(0.5 + 0.5 * cos(6.2832 * Phase), 10.0) * exp(-S * 2.5) * exp(-Rho * Rho * 6.0);
        Dens = exp(-Rho * Rho * 3.0) * pow(1.0 - S, Falloff) * (0.3 + 4.0 * DiamondStrength * Diamond);
        Hot = 0.7 * exp(-Rho * Rho * 3.5) * (1.0 - S) + DiamondStrength * Diamond;
    }
    else
    {
        // Envelope: a chama que se abre a partir do bocal, mais fria, com bordas rasgadas pela turbulência.
        // Sai com o raio do bocal (NozzleFrac da largura) e se abre logo depois dele, até 3/4 da largura; quanto
        // maior Expansion, mais cedo abre (no vácuo, quase de uma vez). Abrindo só no fim, onde já quase não
        // brilha, a chama era um tubo fino, e a soma dos nove motores, uma faixa de borda dura.
        float Rho = R / lerp(NozzleFrac, 0.75, 1.0 - pow(1.0 - S, Expansion));
        Dens = exp(-Rho * Rho * 1.6) * pow(1.0 - S, Falloff) * smoothstep(0.0, 0.04, S);
        Hot = 0.38 * (1.0 - S) * exp(-Rho * Rho * 2.0);
    }
    Dens *= saturate(lerp(1.0, N * 2.0, 0.5 * Turb)) * Wall;
    Sum += F.Heat(Hot) * Dens * Dt / 100.0;
}
// Tremor do brilho: rápido e pequeno, diferente em cada motor.
float Flicker = 0.88 + 0.24 * F.Noise(float3(Time * 23.0, Seed * 5.1, 0.0));
return Sum * Flicker;
"""


def plume_material():
    """M_Plume: a chama de um motor como um volume (PLUME_HLSL), aditiva e sem iluminação, nas formas básicas da
    engine. O código põe NozzleSide (−1 núcleo, +1 envelope), Intensity, Seed (um por motor), DiamondCount e
    DiamondStrength (os diamantes de choque somem com a altitude) e LengthFreq (comprimento ÷ largura)."""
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

    def binary(cls, a, b, x, y, a_out="", b_out=""):
        e = expr(cls, x, y)
        mel.connect_material_expressions(a, a_out, e, "A")
        mel.connect_material_expressions(b, b_out, e, "B")
        return e

    node = expr(unreal.MaterialExpressionCustom, -700, 0)
    node.set_editor_property("code", PLUME_HLSL)
    node.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    node.set_editor_property("description", "Plume")
    names = ("PixelLocal", "CamLocal", "FaceSign", "Time", "NozzleSide", "Falloff", "DiamondCount", "DiamondStrength",
             "Turbulence", "LengthFreq", "FlowSpeed", "Seed", "NozzleFrac", "Expansion")
    inputs = []
    for name in names:
        item = unreal.CustomInput()
        item.set_editor_property("input_name", name)
        inputs.append(item)
    node.set_editor_property("inputs", inputs)

    local = expr(unreal.MaterialExpressionLocalPosition, -1200, -300)
    mel.connect_material_expressions(local, "", node, "PixelLocal")
    cam = expr(unreal.MaterialExpressionCameraPositionWS, -1400, -200)
    cam_local = expr(unreal.MaterialExpressionTransformPosition, -1200, -200)
    cam_local.set_editor_property("transform_source_type", unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD)
    cam_local.set_editor_property("transform_type", unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL)
    mel.connect_material_expressions(cam, "", cam_local, "")
    mel.connect_material_expressions(cam_local, "", node, "CamLocal")
    mel.connect_material_expressions(expr(unreal.MaterialExpressionTwoSidedSign, -1200, -100), "", node, "FaceSign")
    mel.connect_material_expressions(expr(unreal.MaterialExpressionTime, -1200, 0), "", node, "Time")
    y = 100
    for name, value in (("NozzleSide", 1.0), ("Falloff", 1.2), ("DiamondCount", 6.0), ("DiamondStrength", 1.0),
                        ("Turbulence", 0.6), ("LengthFreq", 6.0), ("FlowSpeed", 3.5), ("Seed", 0.0),
                        ("NozzleFrac", 0.4), ("Expansion", 1.0)):
        mel.connect_material_expressions(scalar(name, value, -1200, y), "", node, name)
        y += 100

    color = expr(unreal.MaterialExpressionVectorParameter, -700, -300)
    color.set_editor_property("parameter_name", "Color")
    color.set_editor_property("default_value", unreal.LinearColor(1.0, 1.0, 1.0, 1.0))
    intensity = scalar("Intensity", 20.0, -700, -150)
    glow = binary(unreal.MaterialExpressionMultiply, color, intensity, -500, -200)
    emissive = binary(unreal.MaterialExpressionMultiply, glow, node, -300, 0)
    mel.connect_material_property(emissive, "", MP.MP_EMISSIVE_COLOR)

    mel.recompile_material(m)
    eal.save_asset(path, only_if_is_dirty=False)
    log("M_Plume salvo em", path)


SMOKE_HLSL = r"""
// Uma baforada de fumaça: a esfera das formas básicas (raio de 50 cm no espaço da instância) vista como um volume
// macio. A espessura atravessada pelo raio da câmera dá a densidade, o ruído rói a borda (a baforada vira um tufo, e
// não uma bola), e o relevo do ruído inclina a normal, para o sol desenhar os rolos da nuvem.
// Saídas extras: Normal (no mundo: as instâncias não giram) e Shade (a sombra própria, mais escura embaixo).
struct FSmokeFns
{
    float Hash(float3 p)
    {
        p = frac(p * 0.3183099 + 0.1);
        p *= 17.0;
        return frac(p.x * p.y * p.z * (p.x + p.y + p.z));
    }
    float Noise(float3 x)
    {
        float3 i = floor(x);
        float3 f = frac(x);
        f = f * f * (3.0 - 2.0 * f);
        return lerp(lerp(lerp(Hash(i), Hash(i + float3(1, 0, 0)), f.x),
                         lerp(Hash(i + float3(0, 1, 0)), Hash(i + float3(1, 1, 0)), f.x), f.y),
                    lerp(lerp(Hash(i + float3(0, 0, 1)), Hash(i + float3(1, 0, 1)), f.x),
                         lerp(Hash(i + float3(0, 1, 1)), Hash(i + float3(1, 1, 1)), f.x), f.y), f.z);
    }
    float Fbm(float3 p)
    {
        float a = 0.5, sum = 0.0;
        for (int k = 0; k < 3; k++)
        {
            sum += a * Noise(p);
            p = p * 2.07 + 11.3;
            a *= 0.5;
        }
        return sum / 0.875;
    }
};
FSmokeFns F;

Normal = float3(0, 0, 1);
Shade = 1.0;
float3 Cam = CamLocal;
float3 Dir = normalize(PixelLocal - Cam);
// Cada raio é somado uma vez só: pela face da frente, ou pela de trás quando a câmera está dentro da baforada.
bool bInside = dot(Cam, Cam) < 2500.0;
if ((FaceSign > 0.0) == bInside)
{
    return 0.0;
}
float B = dot(Cam, Dir);
float Disc = B * B - (dot(Cam, Cam) - 2500.0);
if (Disc <= 0.0)
{
    return 0.0;
}
float Sq = sqrt(Disc);
float T0 = max(-B - Sq, 0.0);
float T1 = -B + Sq;
float3 Front = Cam + Dir * T0;
// O ponto do raio mais perto do centro: 0 na silhueta, 1 no meio.
float Core = 1.0 - length(Cam + Dir * (0.5 * (T0 + T1))) / 50.0;
// O ruído preso à baforada (a semente muda o desenho) e que revolve devagar.
float3 Q = Front / 50.0 * 1.4 + Seed * 3.7 + float3(0.0, 0.0, -Time * 0.05);
float N = F.Fbm(Q);
// O relevo da normal vem só da camada mais grossa do ruído: três leituras do ruído inteiro custavam caro com
// dezenas de baforadas umas sobre as outras.
const float E = 0.15;
float N0 = F.Noise(Q);
float3 Grad = float3(F.Noise(Q + float3(E, 0, 0)), F.Noise(Q + float3(0, E, 0)), F.Noise(Q + float3(0, 0, E))) - N0;
// Borda larga e macia: as baforadas vizinhas se fundem numa nuvem só, em vez de bolas de algodão separadas.
// Com a idade (0 a 1 da vida), o ruído come a baforada por dentro: ela se rasga em fiapos antes de sumir.
float Erode = Age * Age * 1.2;
float D = saturate(Core * 1.5 - 0.15 - (N - 0.5) * (1.4 + Age) - Erode);
Normal = normalize(Front / 50.0 - Grad / E * 0.4);
Shade = lerp(0.35, 1.0, saturate(0.5 + 0.5 * Normal.z)) * lerp(0.75, 1.1, N);
return 1.0 - exp(-Density * D * 2.5);
"""


SMOKE_LIGHT_HLSL = r"""
// A luz da baforada: o Sol (iluminância em lux, já filtrada pela atmosfera) num difuso que contorna um pouco a borda,
// como numa nuvem, em que a luz atravessa a parte fina, mais o céu amostrado na direção da normal.
float Wrap = saturate((dot(Normal, SunDirection) + 0.2) / 1.2);
return Albedo * Shade * (SunIlluminance * Wrap / 3.14159265 + 0.8 * Sky);
"""


def smoke_material():
    """M_Smoke: a fumaça do lançamento (ALaunchSmokeActor), translúcida e iluminada pixel a pixel, para esferas
    instanciadas. Cada instância leva cinco números (PerInstanceCustomData): densidade, semente, o brilho da chama,
    o raio em cm, que também mede a suavização onde a baforada encosta no chão, e a idade (0 a 1 da vida)."""
    m, path = fresh_material("M_Smoke")
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    # Sem a iluminação da Unreal: com dezenas de baforadas sobrepostas, a luz pixel a pixel (Surface ForwardShading)
    # custava 2,6 ms a mais na decolagem. A luz é calculada aqui (SMOKE_LIGHT_HLSL), com o Sol e o céu da atmosfera.
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("two_sided", True)
    m.set_editor_property("used_with_instanced_static_meshes", True)

    def expr(cls, x, y):
        return mel.create_material_expression(m, cls, x, y)

    def binary(cls, a, b, x, y, a_out="", b_out=""):
        e = expr(cls, x, y)
        mel.connect_material_expressions(a, a_out, e, "A")
        mel.connect_material_expressions(b, b_out, e, "B")
        return e

    def custom_data(index, y):
        e = expr(unreal.MaterialExpressionPerInstanceCustomData, -1200, y)
        e.set_editor_property("data_index", index)
        return e

    def vector(name, rgb, x, y):
        e = expr(unreal.MaterialExpressionVectorParameter, x, y)
        e.set_editor_property("parameter_name", name)
        e.set_editor_property("default_value", unreal.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))
        return e

    node = expr(unreal.MaterialExpressionCustom, -700, 0)
    node.set_editor_property("code", SMOKE_HLSL)
    node.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    node.set_editor_property("description", "Smoke")
    inputs = []
    for name in ("PixelLocal", "CamLocal", "FaceSign", "Time", "Seed", "Density", "Age"):
        item = unreal.CustomInput()
        item.set_editor_property("input_name", name)
        inputs.append(item)
    node.set_editor_property("inputs", inputs)
    outputs = []
    for name, kind in (("Normal", unreal.CustomMaterialOutputType.CMOT_FLOAT3),
                       ("Shade", unreal.CustomMaterialOutputType.CMOT_FLOAT1)):
        item = unreal.CustomOutput()
        item.set_editor_property("output_name", name)
        item.set_editor_property("output_type", kind)
        outputs.append(item)
    node.set_editor_property("additional_outputs", outputs)

    mel.connect_material_expressions(expr(unreal.MaterialExpressionLocalPosition, -1200, -300), "", node, "PixelLocal")
    cam = expr(unreal.MaterialExpressionCameraPositionWS, -1400, -200)
    cam_local = expr(unreal.MaterialExpressionTransformPosition, -1200, -200)
    cam_local.set_editor_property("transform_source_type", unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD)
    cam_local.set_editor_property("transform_type", unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_INSTANCE)
    mel.connect_material_expressions(cam, "", cam_local, "")
    mel.connect_material_expressions(cam_local, "", node, "CamLocal")
    mel.connect_material_expressions(expr(unreal.MaterialExpressionTwoSidedSign, -1200, -100), "", node, "FaceSign")
    mel.connect_material_expressions(expr(unreal.MaterialExpressionTime, -1200, 0), "", node, "Time")
    density = custom_data(0, 100)
    seed = custom_data(1, 200)
    glow = custom_data(2, 300)
    radius = custom_data(3, 400)
    mel.connect_material_expressions(custom_data(4, 500), "", node, "Age")
    mel.connect_material_expressions(seed, "", node, "Seed")
    mel.connect_material_expressions(density, "", node, "Density")

    # Onde a baforada encosta no chão, a opacidade cai aos poucos (em meio raio), sem a linha dura do corte.
    fade = expr(unreal.MaterialExpressionDepthFade, -400, 200)
    mel.connect_material_expressions(node, "", fade, "Opacity")
    half_radius = expr(unreal.MaterialExpressionMultiply, -600, 400)
    mel.connect_material_expressions(radius, "", half_radius, "A")
    half_radius.set_editor_property("const_b", 0.5)
    mel.connect_material_expressions(half_radius, "", fade, "FadeDistance")
    mel.connect_material_property(fade, "", MP.MP_OPACITY)

    # Vapor d'água e fumaça clara: quase branco, com a sombra própria por cima, iluminado pelo Sol que passou pela
    # atmosfera (a mesma luz do chão) e pelo céu na direção da normal.
    albedo = vector("Albedo", (0.75, 0.74, 0.72), -700, -350)
    light = expr(unreal.MaterialExpressionCustom, -400, -300)
    light.set_editor_property("code", SMOKE_LIGHT_HLSL)
    light.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    light.set_editor_property("description", "SmokeLight")
    light_inputs = []
    for name in ("Normal", "Shade", "Albedo", "SunIlluminance", "SunDirection", "Sky"):
        item = unreal.CustomInput()
        item.set_editor_property("input_name", name)
        light_inputs.append(item)
    light.set_editor_property("inputs", light_inputs)
    mel.connect_material_expressions(node, "Normal", light, "Normal")
    mel.connect_material_expressions(node, "Shade", light, "Shade")
    mel.connect_material_expressions(albedo, "", light, "Albedo")
    sun = expr(unreal.MaterialExpressionSkyAtmosphereLightIlluminance, -700, -200)
    sun.set_editor_property("light_index", 0)
    mel.connect_material_expressions(sun, "", light, "SunIlluminance")
    sun_direction = expr(unreal.MaterialExpressionSkyAtmosphereLightDirection, -700, -100)
    sun_direction.set_editor_property("light_index", 0)
    mel.connect_material_expressions(sun_direction, "", light, "SunDirection")
    sky = expr(unreal.MaterialExpressionSkyLightEnvMapSample, -550, -150)
    mel.connect_material_expressions(node, "Normal", sky, "Direction")
    sky_roughness = expr(unreal.MaterialExpressionConstant, -700, -50)
    sky_roughness.set_editor_property("r", 1.0)
    mel.connect_material_expressions(sky_roughness, "", sky, "Roughness")
    mel.connect_material_expressions(sky, "", light, "Sky")

    # A luz da chama na nuvem, laranja, mais forte nas partes mais densas.
    glow_color = vector("GlowColor", (1.0, 0.42, 0.12), -700, 700)
    glow_strength = expr(unreal.MaterialExpressionScalarParameter, -700, 850)
    glow_strength.set_editor_property("parameter_name", "GlowIntensity")
    glow_strength.set_editor_property("default_value", 4.0)
    lit = binary(unreal.MaterialExpressionMultiply, glow_color, glow_strength, -500, 750)
    lit = binary(unreal.MaterialExpressionMultiply, lit, glow, -350, 750)
    mel.connect_material_property(binary(unreal.MaterialExpressionAdd, light, lit, -200, 0), "", MP.MP_EMISSIVE_COLOR)

    mel.recompile_material(m)
    eal.save_asset(path, only_if_is_dirty=False)
    log("M_Smoke salvo em", path)


# As texturas de perto do chão da base: CC0 da Poly Haven (polyhaven.com), baixadas em 2K para
# Intermediate/Effects/Chao/ (fora do git) e importadas aqui. A origem de cada uma está no contrato de modelagem.
# Da textura ficam o desenho (o brilho em volta da média) e o relevo; a cor vem de uma paleta tirada da própria foto de
# Alcântara, porque as texturas prontas são de chão de clima temperado (o mato delas é bege ou oliva).
GROUND_TEXTURES = {
    # nome: (arquivo da Poly Haven, cor média da textura em sRGB, cor do chão em sRGB, ladrilho em cm, altura somada).
    # O mato verde tem o tom médio da grama 3D (passo 4d) vista de cima: com outro verde, a borda do alcance da grama
    # aparecia como um anel em volta da câmera. O capim seco é o do platô na estiagem, palha puxada para o oliva; a
    # terra é a laterita vermelha das falésias de Alcântara. A altura somada põe o mato acima da areia e da terra: na
    # mistura, os tufos dele ficam por cima, e a terra aparece entre eles.
    "Mato": ("leafy_grass", (0.593, 0.517, 0.349), (0.190, 0.272, 0.150), 250.0, 0.15),
    "Capim": ("withered_grass", (0.680, 0.582, 0.480), (0.330, 0.320, 0.170), 250.0, 0.10),
    "Areia": ("coast_sand_01", (0.507, 0.447, 0.357), (0.737, 0.622, 0.507), 600.0, -0.10),
    "Terra": ("red_laterite_soil_stones", (0.397, 0.245, 0.181), (0.360, 0.250, 0.170), 250.0, 0.0),
}
GROUND_SOURCE = unreal.Paths.project_intermediate_dir() + "Effects/Chao/"
DETAIL_CONTRAST = 1.1   # expoente do desenho da textura: acima de 1, mais contraste (com 1,25, os ladrilhos saltavam à vista)
CHROMA_KEEP = 0.5       # quanto da variação de cor da própria textura fica (0: só o brilho dela vezes a cor do chão)
# Contra a repetição do ladrilho: o ladrilhamento aleatório em hexágonos (veja HEX_TILING_HLSL). A versão anterior lia
# cada textura em duas escalas e somava as duas, o que só suavizava o xadrez a cada 3 m: de 50 a 300 m de altura, o chão
# continuava uma grade, como num jogo antigo.
HEX_CELLS_PER_TILE = 1.2  # hexágonos por ladrilho de textura, ao longo de cada eixo: cada um mostra um pedaço de 2,5 m
HEX_BLEND_SHARPNESS = 6.0  # expoente dos pesos dos três hexágonos: mais alto, emendas mais curtas (e menos lavadas)
FINE_SCALE = 3.3       # a leitura mais fina, de perto: o ladrilho vira um terço dele
BIG_SCALE = 14.0       # a leitura grande, de longe: o ladrilho fica 14 vezes maior (o mato, 35 m)
# A mistura pela altura: entre dois chãos, ganha o mais alto naquele ponto (o tufo do mato, a pedra da terra), e não a
# média dos dois. HEIGHT_BLEND é a faixa de altura em que os dois ainda se misturam: menor, a borda fica mais recortada.
HEIGHT_BLEND = 0.2
# As manchas do chão: o ruído de Tools/Effects/ruido.py, lido com um ladrilho em cada escala (m), entorta o verdor e o
# brilho do chão.
NOISE_TILES = (61.0, 437.0, 13.7)
LUSH_PATCHES = 0.7     # quanto as manchas entortam o verdor
PATCH_SHADE = 0.7      # e quanto clareiam e escurecem o chão
EDGE_PATCHES = 1.2     # e quanto entortam a borda entre o mato e a areia ou a terra
GUIDE_MIP_BIAS = 3.0   # a foto que guia o tipo de chão é lida no mipmap 3 (uns 10 m por pixel): transições suaves
MACRO_MEAN = 0.067     # brilho médio da foto em terra (linear, medido): a variação leve de claro e escuro é em volta dele
MACRO_STRENGTH = 0.7   # quanto dessa variação entra na cor (0,35 deixava o platô um gramado uniforme)
OUTSIDE_FADE = 40000.0   # cm além da borda do mapa em que a faixa do horizonte vira só mata (com 1,5 km, as estradas da borda viravam listras)
# A beira d'água no chão da base (m terra adentro da costa): película de água rasa, areia molhada e a ondulação da
# borda de dentro da areia molhada.
SHORE_FILM = 4.0
SHORE_WET = 20.0
SHORE_WET_DARKEN = 0.55
SHORE_WOBBLE = 3.0
SHORE_WOBBLE_SCALE = 0.0012  # ruído de uns 8 m
DIM_TINT = (0.10, 0.13, 0.22)  # fora do mapa, no modo mapa: escuro e azulado, como no Surviving Mars
GROUND_FOLDER = f"{EFFECTS}/Chao"

# O ladrilhamento aleatório em hexágonos (Mikkelsen, "Practical Real-Time Hex-Tiling", JCGT 2022). O chão é coberto por
# uma grade de hexágonos; em cada um, a textura é lida girada e deslocada por um sorteio próprio, e cada ponto mistura as
# leituras dos três hexágonos em volta, pela proximidade. Assim nenhum pedaço da textura se repete na mesma posição, e a
# grade dos ladrilhos some. As derivadas da leitura são giradas junto, para o mipmap não saltar nas emendas. Com Normal
# = 1, a entrada é um mapa de normais (só X e Y guardados): o X e o Y giram com a leitura, para o relevo apontar certo,
# e a saída é a normal desempacotada, de −1 a 1, com o Z reconstruído, como a leitura comum de normal entrega. As
# derivadas da coordenada (Dx, Dy) chegam prontas: calculadas dentro de um desvio (o chão de peso zero não é lido), elas
# sairiam erradas na beira dele.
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
float2 dx = Dx;
float2 dy = Dy;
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


# A superfície do chão (o nó Surface do M_BaseGround): as quatro texturas, cada uma lida com o ladrilhamento aleatório,
# misturadas pela altura. Entradas: Pos (cm), Depth (cm até a câmera), os pesos do mapa de tipos (Wm mato, Wa areia, Wt
# terra), o verdor (Lush, que divide o mato entre o verde e o capim seco) e, de cada textura, D<nome> (cor e altura) e
# N<nome> (normal). Saídas: a cor e Nrm, a normal.
#
# Cada textura é lida em até três escalas: a de sempre; de perto (menos de 100 m), uma três vezes mais fina; e de longe
# (de 80 m a 500 m), uma 14 vezes maior. Antes, de 600 m a 2 km, cada textura virava a cor média dela, e o chão visto
# a 250 m já era uma cor lisa. A leitura grande põe ali o desenho da textura em tamanho de moitas e manchas.
#
# A mistura pela altura: cada chão tem uma nota, o peso dele no mapa mais a altura da textura naquele ponto. Os que
# ficam a até HEIGHT_BLEND da maior nota se misturam; os outros somem. No meio do mato, o mato ganha sempre; na beira
# de uma mancha de areia, onde os pesos se igualam, a areia aparece entre os tufos. Antes, a borda era a média dos
# dois, um degradê borrado de uns 20 m.
SURFACE_HLSL = r"""
struct FSurfaceFns
{
""" + "    float4 Hex(Texture2D Tex, SamplerState TexSampler, float2 UV, float2 Dx, float2 Dy, float Normal)\n    {\n        float Cells = %(cells)s;\n        float Sharpness = %(sharp)s;\n" + "\n".join("        " + line for line in HEX_TILING_HLSL.strip().splitlines()) + r"""
    }
    // Uma textura: a cor com a altura (A), lida em até três escalas conforme a distância, e a normal.
    void Layer(Texture2D Td, SamplerState Sd, Texture2D Tn, SamplerState Sn, float2 P, float2 DPx, float2 DPy,
               float Tile, float Close, float Big, float Weight, out float4 CH, out float3 N)
    {
        CH = float4(0.5, 0.5, 0.5, 0.5);
        N = float3(0.0, 0.0, 1.0);
        if (Weight <= 0.002)
        {
            return;
        }
        float2 Uv = P / Tile;
        float2 Dx = DPx / Tile;
        float2 Dy = DPy / Tile;
        CH = Hex(Td, Sd, Uv, Dx, Dy, 0.0);
        if (Close > 0.0)
        {
            CH = lerp(CH, 0.5 * (CH + Hex(Td, Sd, Uv * %(fine)s, Dx * %(fine)s, Dy * %(fine)s, 0.0)), Close);
        }
        if (Big > 0.0)
        {
            CH = lerp(CH, Hex(Td, Sd, Uv / %(big)s, Dx / %(big)s, Dy / %(big)s, 0.0), Big);
        }
        N = Hex(Tn, Sn, Uv, Dx, Dy, 1.0).xyz;
    }
    // A cor de uma textura no chão: o desenho dela (o brilho em volta do médio, com mais contraste) e parte da variação
    // de cor dela, vezes a cor do chão.
    float3 Tint(float3 Rgb, float3 Mean, float3 Ground)
    {
        float Lum = dot(Rgb, float3(0.2126, 0.7152, 0.0722));
        float MeanLum = dot(Mean, float3(0.2126, 0.7152, 0.0722));
        float Pattern = clamp(pow(max(Lum / MeanLum, 1e-3), %(contrast)s), 0.4, 1.8);
        float3 Chroma = clamp(Rgb / Mean, 0.4, 1.8);
        return Ground * lerp(Pattern.xxx, Chroma, %(chroma)s);
    }
};
FSurfaceFns F;

float2 P = Pos.xy;
float2 DPx = ddx(P);
float2 DPy = ddy(P);
float Close = saturate((10000.0 - Depth) / 8000.0);
float Big = saturate((Depth - 8000.0) / 42000.0);
// As manchas: o ruído (Tools/Effects/ruido.py) lido em três escalas, cada uma num canal independente: R a cada
// %(nmid)s m, G a cada %(nbig)s m e B a cada %(nsmall)s m (razões quebradas, para as repetições não coincidirem).
float NMid = Noise.Sample(NoiseSampler, P / %(nmidcm)s).r - 0.5;
float NBig = Noise.Sample(NoiseSampler, P / %(nbigcm)s).g - 0.5;
float NSmall = Noise.Sample(NoiseSampler, P / %(nsmallcm)s).b - 0.5;
// O ponto de troca entre o verde e o seco, entortado por elas: a mistura pela altura recorta moitas de capim seco no
// meio do verde, e não uma faixa lisa.
float NEdge = 0.6 * NMid + 0.4 * NSmall;
float LushHere = saturate(Lush + %(lushmod)s * NEdge);
// A borda entre os tipos de chão (mato, areia, terra) também é entortada: só onde o peso está entre 0 e 1 (4 w (1 − w)),
// o mato avança onde o ruído sobe e recua onde ele desce. No meio de uma mancha, nada muda.
float EdgeM = %(edge)s * NEdge * 4.0 * Wm * (1.0 - Wm);
Wm = saturate(Wm + EdgeM);
Wa = saturate(Wa - EdgeM * Wa / max(Wa + Wt, 1e-3));
Wt = saturate(Wt - EdgeM * Wt / max(Wa + Wt, 1e-3));
// E o brilho do chão todo, em manchas claras e escuras.
float Shade = 1.0 + %(shade)s * (0.45 * NBig + 0.35 * NMid + 0.2 * NSmall);
float W[4] = { Wm * LushHere, Wm * (1.0 - LushHere), Wa, Wt };
float4 CH[4];
float3 Nl[4];
float3 Means[4] = %(means)s;
float3 Grounds[4] = %(grounds)s;
float Bias[4] = %(biases)s;
%(layers)s
// A nota de cada chão e a mistura pela altura.
float Score[4];
float Best = -10.0;
[unroll] for (int I = 0; I < 4; ++I)
{
    Score[I] = W[I] > 0.002 ? W[I] + CH[I].a + Bias[I] : -10.0;
    Best = max(Best, Score[I]);
}
float3 Color = 0.0;
float3 Nsum = 0.0;
float Total = 0.0;
[unroll] for (int J = 0; J < 4; ++J)
{
    float B = max(Score[J] - (Best - %(blend)s), 0.0);
    Color += B * F.Tint(CH[J].rgb, Means[J], Grounds[J]);
    Nsum += B * Nl[J];
    Total += B;
}
Total = max(Total, 1e-5);
Nrm = Nsum / Total;
return Shade * Color / Total;
"""


def surface_hlsl():
    """O SURFACE_HLSL com as medidas das texturas (GROUND_TEXTURES) escritas no código."""
    def vec3(rgb):
        return "float3(%s)" % ", ".join("%.5f" % c for c in rgb)
    names = list(GROUND_TEXTURES)
    layers = []
    for index, name in enumerate(names):
        tile = GROUND_TEXTURES[name][3]
        layers.append(f"F.Layer(D{name}, D{name}Sampler, N{name}, N{name}Sampler, P, DPx, DPy, {tile:.1f}, Close, Big, W[{index}], CH[{index}], Nl[{index}]);")
    means = [vec3([srgb_to_linear(c) for c in GROUND_TEXTURES[n][1]]) for n in names]
    grounds = [vec3([srgb_to_linear(c) for c in GROUND_TEXTURES[n][2]]) for n in names]
    biases = ", ".join("%.3f" % GROUND_TEXTURES[n][4] for n in names)
    return SURFACE_HLSL % {
        "cells": HEX_CELLS_PER_TILE, "sharp": HEX_BLEND_SHARPNESS, "fine": FINE_SCALE, "big": BIG_SCALE,
        "contrast": DETAIL_CONTRAST, "lushmod": LUSH_PATCHES, "shade": PATCH_SHADE, "edge": EDGE_PATCHES,
        "nmid": NOISE_TILES[0], "nbig": NOISE_TILES[1], "nsmall": NOISE_TILES[2],
        "nmidcm": "%.1f" % (100.0 * NOISE_TILES[0]), "nbigcm": "%.1f" % (100.0 * NOISE_TILES[1]),
        "nsmallcm": "%.1f" % (100.0 * NOISE_TILES[2]), "chroma": CHROMA_KEEP, "blend": HEIGHT_BLEND,
        "layers": "\n".join(layers),
        "biases": "{ %s }" % biases,
        "means": "{ %s }" % ", ".join(means),
        "grounds": "{ %s }" % ", ".join(grounds),
    }


def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def import_ground_textures():
    """Importa cada textura que ainda não existe: a cor com a altura no alfa (_DH, de <id>_diffh_2k.png, que o
    Tools/Effects/baixar_texturas.sh monta) e a normal (_N). Devolve {nome: (cor, normal)}."""
    loaded = {}
    for name, (source, _, _, _, _) in GROUND_TEXTURES.items():
        pair = []
        for file, kind in ((f"{source}_diffh_2k.png", "DH"), (f"{source}_nor_dx_2k.jpg", "N")):
            asset = f"{GROUND_FOLDER}/T_Chao_{name}_{kind}"
            if not eal.does_asset_exist(asset):
                task = unreal.AssetImportTask()
                task.set_editor_property("filename", GROUND_SOURCE + file)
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


def import_noise_texture():
    """O ruído das manchas (T_Chao_Ruido), de Intermediate/Effects/Chao/ruido_manchas.png: linear, sem sRGB."""
    asset = f"{GROUND_FOLDER}/T_Chao_Ruido"
    if not eal.does_asset_exist(asset):
        task = unreal.AssetImportTask()
        task.set_editor_property("filename", GROUND_SOURCE + "ruido_manchas.png")
        task.set_editor_property("destination_path", GROUND_FOLDER)
        task.set_editor_property("destination_name", "T_Chao_Ruido")
        task.set_editor_property("automated", True)
        task.set_editor_property("save", False)
        tools.import_asset_tasks([task])
        texture = unreal.load_asset(asset)
        texture.set_editor_property("srgb", False)
        eal.save_asset(asset, only_if_is_dirty=False)
        log("Textura importada:", asset)
    return unreal.load_asset(asset)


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

    # A beira d'água, pela distância à água (a textura Shore, em metros, positiva na água: o mar, pelo canal R, ou um
    # rio, pelo canal G, o que estiver mais perto), lida como no mar vivo: a água se recorta na distância zero, e aqui,
    # logo atrás dela, vem uma película de água rasa (SHORE_FILM) na cor do raso do mar e depois o chão molhado
    # (SHORE_WET), mais escuro e liso, com a borda de dentro entortada por um ruído (SHORE_WOBBLE). Do lado do mar (só
    # visível nas câmeras do voo, sem o plano do mar), é água. A primeira versão media pela altura do chão, e as faixas
    # seguiam os triângulos de 5 m do relevo, em linhas retas com quinas; nos rios, sem isso, a margem era uma orla bege,
    # e o rio visto de longe parecia uma estrada.
    shore = expr(unreal.MaterialExpressionCustom, -1600, 900)
    shore.set_editor_property("code", "struct FShoreFns\n{\n" + SHORE_FNS_HLSL + "\n};\nFShoreFns F;\n"
                              "float2 Uv = (Pos.xy - ShoreMin.xy) / ShoreSize;\n"
                              "float Sea = F.ShoreAt(ShoreTex, Uv, ShoreReady, -3000.0);\n"
                              "float River = -F.RiverAt(ShoreTex, Uv, ShoreReady);\n"
                              "RiverSide = saturate((River - Sea) * 0.2 + 0.5);\n"
                              "return max(Sea, River);")
    shore.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    shore.set_editor_property("description", "ShoreDistance")
    # RiverSide: 1 onde a água mais perto é um rio, 0 onde é o mar.
    river_side_out = unreal.CustomOutput()
    river_side_out.set_editor_property("output_name", "RiverSide")
    river_side_out.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    shore.set_editor_property("additional_outputs", [river_side_out])
    shore_inputs = []
    for name in ("Pos", "ShoreTex", "ShoreMin", "ShoreSize", "ShoreReady"):
        item = unreal.CustomInput()
        item.set_editor_property("input_name", name)
        shore_inputs.append(item)
    shore.set_editor_property("inputs", shore_inputs)
    mel.connect_material_expressions(world, "", shore, "Pos")
    shore_tex = expr(unreal.MaterialExpressionTextureObjectParameter, -1800, 900)
    shore_tex.set_editor_property("parameter_name", "Shore")
    shore_tex.set_editor_property("texture", unreal.load_asset("/Engine/EngineResources/Black"))
    shore_tex.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
    mel.connect_material_expressions(shore_tex, "", shore, "ShoreTex")
    shore_min = expr(unreal.MaterialExpressionVectorParameter, -1800, 1000)
    shore_min.set_editor_property("parameter_name", "ShoreMin")
    mel.connect_material_expressions(shore_min, "", shore, "ShoreMin")
    mel.connect_material_expressions(scalar_param("ShoreSize", 2000000.0, -1800, 1100), "", shore, "ShoreSize")
    mel.connect_material_expressions(scalar_param("ShoreReady", 0.0, -1800, 1200), "", shore, "ShoreReady")
    wobble = expr(unreal.MaterialExpressionNoise, -1600, 1100)
    wobble.set_editor_property("scale", SHORE_WOBBLE_SCALE)
    wobble.set_editor_property("levels", 2)
    wobble.set_editor_property("output_min", -SHORE_WOBBLE)
    wobble.set_editor_property("output_max", SHORE_WOBBLE)
    mel.connect_material_expressions(world, "", wobble, "Position")
    inland = binary(unreal.MaterialExpressionMultiply, shore, constant(-1.0, -1550, 1000), -1450, 900)
    wet = unary(unreal.MaterialExpressionOneMinus, unary(unreal.MaterialExpressionSaturate,
                binary(unreal.MaterialExpressionDivide, binary(unreal.MaterialExpressionAdd, inland, wobble, -1350, 1000),
                       constant(SHORE_WET, -1350, 1100), -1250, 1000), -1150, 1000), -1050, 1000)
    water = unary(unreal.MaterialExpressionOneMinus, unary(unreal.MaterialExpressionSaturate,
                  binary(unreal.MaterialExpressionDivide, inland, constant(SHORE_FILM, -1350, 800), -1250, 800), -1150, 800), -1050, 800)
    land = unary(unreal.MaterialExpressionOneMinus, water, -1000, 750)

    # De longe, cada textura vira a cor média dela: o ladrilho repetido viraria um padrão. A troca vai de 600 m a 2 km
    # (de 300 m a 900 m, a vista mais usada no RTS, entre 300 m e 1 km, ficava sem textura).
    depth = expr(unreal.MaterialExpressionPixelDepth, -1600, 1000)
    far = unary(unreal.MaterialExpressionSaturate,
                binary(unreal.MaterialExpressionDivide,
                       binary(unreal.MaterialExpressionSubtract, depth, constant(60000.0, -1600, 1100), -1450, 1000),
                       constant(140000.0, -1450, 1150), -1300, 1000), -1150, 1000)
    near = unary(unreal.MaterialExpressionOneMinus, far, -1000, 1000)
    # A variação da foto some de perto, onde ela vira mancha borrada: nada abaixo de 50 m, inteira a partir de 250 m.
    macro_near = unary(unreal.MaterialExpressionSaturate,
                       binary(unreal.MaterialExpressionDivide,
                              binary(unreal.MaterialExpressionSubtract, depth, constant(5000.0, -1600, 1450), -1450, 1450),
                              constant(20000.0, -1450, 1550), -1300, 1450), -1150, 1450)

    # O verdor do mato (o canal A do mapa de tipos): divide o mato entre o verde e o capim seco. Fora do mapa, meio a meio.
    lush_map = lerp(classes, constant(0.5, -1700, -300), outside, -1550, -350, a_out="A")
    # A estação (SeasonLush, do clima do sítio: Weather::SeasonalLush, posto pelo jogo a cada dia): o mato fica mais verde
    # depois das chuvas e mais seco na estiagem, por cima do verdor das regras.
    lush = binary(unreal.MaterialExpressionAdd, lush_map, scalar_param("SeasonLush", 0.0, -1700, -250), -1450, -330)

    # As quatro texturas, misturadas pela altura (SURFACE_HLSL).
    surface = expr(unreal.MaterialExpressionCustom, -700, -600)
    surface.set_editor_property("code", surface_hlsl())
    surface.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    surface.set_editor_property("description", "Surface")
    surface_inputs = []
    names = ["Pos", "Depth", "Wm", "Wa", "Wt", "Lush", "Noise"]
    for name in GROUND_TEXTURES:
        names += [f"D{name}", f"N{name}"]
    for name in names:
        item = unreal.CustomInput()
        item.set_editor_property("input_name", name)
        surface_inputs.append(item)
    surface.set_editor_property("inputs", surface_inputs)
    normal_output = unreal.CustomOutput()
    normal_output.set_editor_property("output_name", "Nrm")
    normal_output.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    surface.set_editor_property("additional_outputs", [normal_output])
    mel.connect_material_expressions(world, "", surface, "Pos")
    mel.connect_material_expressions(depth, "", surface, "Depth")
    mel.connect_material_expressions(veg, "", surface, "Wm")
    mel.connect_material_expressions(sand, "", surface, "Wa")
    mel.connect_material_expressions(soil, "", surface, "Wt")
    mel.connect_material_expressions(lush, "", surface, "Lush")
    noise_tex = expr(unreal.MaterialExpressionTextureObject, -1000, -1000)
    noise_tex.set_editor_property("texture", import_noise_texture())
    noise_tex.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    mel.connect_material_expressions(noise_tex, "", surface, "Noise")
    row = -900
    for name in GROUND_TEXTURES:
        diffuse, normal = textures[name]
        for prefix, texture, is_normal in (("D", diffuse, False), ("N", normal, True)):
            tex = expr(unreal.MaterialExpressionTextureObject, -1000, row)
            tex.set_editor_property("texture", texture)
            if is_normal:
                # O nó lê o mapa cru (X e Y de 0 a 1) e o desempacota à mão, depois de girar.
                tex.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
            mel.connect_material_expressions(tex, "", surface, prefix + name)
            row += 100
    land_color = surface
    land_normal = surface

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

    # A areia molhada escurece; a película de água tem a cor do raso do mar vivo (M_BaseSea), para emendar com ele.
    wet_color = binary(unreal.MaterialExpressionMultiply, land_final,
                       lerp(constant(1.0, -350, 50), constant(SHORE_WET_DARKEN, -350, 100), wet, -250, 50), -150, 0)
    # Mar adentro (visto só nas câmeras do voo, sem o plano do mar), do raso barrento à cor do fundo, como no mar vivo.
    sea_water_color = lerp(constant3([srgb_to_linear(c) for c in SEA_SHALLOW_SRGB], -450, 150),
                           constant3([srgb_to_linear(c) for c in SEA_DEEP_SRGB], -450, 200),
                           unary(unreal.MaterialExpressionSaturate,
                                 binary(unreal.MaterialExpressionDivide, shore, constant(150.0, -550, 250), -450, 250), -400, 250),
                           -350, 150)
    # Na beira dos rios, a película é terra molhada escura (RIVER_BANK_SRGB), e não o raso do mar, barrento e claro: com
    # ele, a margem virava uma orla bege, como um meio-fio, e o rio, de longe, parecia uma estrada.
    water_color = lerp(sea_water_color, constant3([srgb_to_linear(c) for c in RIVER_BANK_SRGB], -450, 300),
                       shore, -300, 150, alpha_out="RiverSide")
    base_color = lerp(wet_color, water_color, water, -50, 0)
    # O modo mapa da câmera da base escurece tudo fora do mapa (o entorno usa este material): Dim vai de 0 a 1.
    dim = scalar_param("Dim", 0.0, -200, 120)
    dimmed = binary(unreal.MaterialExpressionMultiply, base_color, constant3(DIM_TINT, -200, 200), -100, 150)
    # O chão molhado (Wetness, de 0 a 1, pela chuva do dia): mais escuro e mais liso.
    wetness = scalar_param("Wetness", 0.0, -200, 260)
    wet_tint = lerp(constant(1.0, -100, 240), constant(0.7, -100, 280), wetness, 0, 250)
    clouds = expr(unreal.MaterialExpressionCustom, -200, 420)
    clouds.set_editor_property("code", CLOUD_HLSL % {"big": "%.1f" % CLOUD_SCALES[0], "small": "%.1f" % CLOUD_SCALES[1]})
    clouds.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    clouds.set_editor_property("description", "CloudShadows")
    cloud_inputs = []
    for name in ("Pos", "Noise", "Coverage", "Darkness", "WindX", "WindY", "Time"):
        item = unreal.CustomInput()
        item.set_editor_property("input_name", name)
        cloud_inputs.append(item)
    clouds.set_editor_property("inputs", cloud_inputs)
    mel.connect_material_expressions(world, "", clouds, "Pos")
    cloud_noise = expr(unreal.MaterialExpressionTextureObject, -400, 420)
    cloud_noise.set_editor_property("texture", import_noise_texture())
    cloud_noise.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    mel.connect_material_expressions(cloud_noise, "", clouds, "Noise")
    for i, (name, pin, value) in enumerate((("Coverage", "Coverage", 0.0), ("CloudDarkness", "Darkness", 0.0), ("WindX", "WindX", -4.0),
                                            ("WindY", "WindY", 0.0), ("CloudTime", "Time", 0.0))):
        mel.connect_material_expressions(scalar_param(name, value, -400, 480 + 60 * i), "", clouds, pin)
    lit = binary(unreal.MaterialExpressionMultiply, lerp(base_color, dimmed, dim, 50, 50), wet_tint, 120, 100)
    mel.connect_material_property(binary(unreal.MaterialExpressionMultiply, lit, clouds, 200, 150), "", MP.MP_BASE_COLOR)

    flat = constant3((0.0, 0.0, 1.0), -350, 600)
    detail_fade = binary(unreal.MaterialExpressionMultiply, near, land, -350, 750)
    normal_out = unary(unreal.MaterialExpressionNormalize, lerp(flat, land_normal, detail_fade, -200, 600, b_out="Nrm"), -50, 600)
    mel.connect_material_property(normal_out, "", MP.MP_NORMAL)

    # A areia molhada e a água são mais lisas; a rugosidade fica acima de 0,4, para o Lumen não traçar o reflexo delas.
    # Só a areia da praia brilha molhada; nas margens dos rios, o brilho sob o Sol desenhava uma linha clara dos dois
    # lados, e o rio, de longe, parecia uma estrada.
    sheen = binary(unreal.MaterialExpressionMultiply, wet,
                   unary(unreal.MaterialExpressionOneMinus, mask(shore, "r", -350, 520, "RiverSide"), -250, 520), -150, 520)
    dry_rough = lerp(constant(0.92, -200, 300), constant(0.45, -200, 380), sheen, -50, 300)
    mel.connect_material_property(lerp(dry_rough, constant(0.55, -50, 360), wetness, 60, 320), "", MP.MP_ROUGHNESS)
    mel.connect_material_property(lerp(constant(0.3, -200, 450), constant(0.5, -200, 520), sheen, -50, 450), "", MP.MP_SPECULAR)

    mel.recompile_material(m)
    eal.save_asset(path, only_if_is_dirty=False)
    log("M_BaseGround salvo em", path)


def horizon_materials():
    """M_BaseHorizon, a faixa de fundo da vista da base (M2.5, passo 4c2). O mar, M_BaseSea, está em sea_material.

    M_BaseHorizon pinta a faixa de terreno fictício em volta do mapa, de propósito sem textura: areia perto do mar e a
    cor da mata acima, com uma variação larga de claro e escuro, para não ser um tapete liso.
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


# A leitura da distância à costa (a textura Shore), compartilhada pelo mar e pelo chão: o mar se recorta onde ela é
# negativa, e o chão pinta a areia molhada por ela, então a beira d'água é a mesma curva nos dois. Perto da costa, a
# leitura é bicúbica (Catmull-Rom, 16 texels), com a curva lisa: a bilinear tem quinas a cada célula, e a geometria do
# terreno, a cada triângulo de 5 m, as duas visíveis de perto.
SHORE_FNS_HLSL = r"""
    // A distância à costa, interpolada à mão entre os quatro texels do mipmap Mip: assim a leitura não depende do
    // filtro da textura criada pelo jogo, e o desfoque (o mipmap) é escolhido aqui. O tamanho e os mipmaps vêm da
    // própria textura: antes de a da costa ficar pronta, o parâmetro é a textura preta padrão, pequena e sem
    // mipmaps, e uma leitura fora dela derrubou a GPU (VK_ERROR_DEVICE_LOST, Xid 13).
    float Shore(Texture2D Tex, float2 Uv, int Mip)
    {
        uint Width, Height, Levels;
        Tex.GetDimensions(0, Width, Height, Levels);
        int Level = min(Mip, (int)Levels - 1);
        int2 Size = max(int2(Width, Height) >> Level, 1);
        float2 P = Uv * float2(Size) - 0.5;
        float2 I = floor(P);
        float2 Fr = P - I;
        int2 A = clamp(int2(I), 0, Size - 1);
        int2 B = clamp(int2(I) + 1, 0, Size - 1);
        float V00 = Tex.Load(int3(A.x, A.y, Level)).r;
        float V10 = Tex.Load(int3(B.x, A.y, Level)).r;
        float V01 = Tex.Load(int3(A.x, B.y, Level)).r;
        float V11 = Tex.Load(int3(B.x, B.y, Level)).r;
        return lerp(lerp(V00, V10, Fr.x), lerp(V01, V11, Fr.x), Fr.y);
    }
    float4 CatmullRom(float T)
    {
        float T2 = T * T;
        float T3 = T2 * T;
        return float4(-0.5 * T3 + T2 - 0.5 * T, 1.5 * T3 - 2.5 * T2 + 1.0, -1.5 * T3 + 2.0 * T2 + 0.5 * T, 0.5 * T3 - 0.5 * T2);
    }
    float ShoreCubic(Texture2D Tex, float2 Uv)
    {
        uint Width, Height, Levels;
        Tex.GetDimensions(0, Width, Height, Levels);
        int2 Size = int2(Width, Height);
        float2 P = Uv * float2(Size) - 0.5;
        float2 I = floor(P);
        float2 Fr = P - I;
        float4 Wx = CatmullRom(Fr.x);
        float4 Wy = CatmullRom(Fr.y);
        float Sum = 0.0;
        [unroll] for (int J = 0; J < 4; ++J)
        {
            float Row = 0.0;
            [unroll] for (int K = 0; K < 4; ++K)
            {
                int2 C = clamp(int2(I) + int2(K - 1, J - 1), 0, Size - 1);
                Row += Tex.Load(int3(C, 0)).r * Wx[K];
            }
            Sum += Row * Wy[J];
        }
        return Sum;
    }
    // A distância até a beira dos rios (o canal G, m, positiva em terra), bilinear. Sem a textura, longe.
    float RiverAt(Texture2D Tex, float2 Uv, float Ready)
    {
        float D = 3000.0;
        [branch] if (Ready > 0.5)
        {
            uint Width, Height, Levels;
            Tex.GetDimensions(0, Width, Height, Levels);
            int2 Size = int2(Width, Height);
            float2 P = Uv * float2(Size) - 0.5;
            float2 I = floor(P);
            float2 Fr = P - I;
            int2 A = clamp(int2(I), 0, Size - 1);
            int2 B = clamp(int2(I) + 1, 0, Size - 1);
            D = lerp(lerp(Tex.Load(int3(A.x, A.y, 0)).g, Tex.Load(int3(B.x, A.y, 0)).g, Fr.x),
                     lerp(Tex.Load(int3(A.x, B.y, 0)).g, Tex.Load(int3(B.x, B.y, 0)).g, Fr.x), Fr.y);
        }
        return D;
    }
    // A distância (m): bilinear longe da costa e bicúbica perto dela. Sem a textura, Default.
    float ShoreAt(Texture2D Tex, float2 Uv, float Ready, float Default)
    {
        float D = Default;
        [branch] if (Ready > 0.5)
        {
            D = Shore(Tex, Uv, 0);
            [branch] if (abs(D) < 40.0)
            {
                D = ShoreCubic(Tex, Uv);
            }
        }
        return D;
    }
"""


# O mar vivo da vista da base (M_BaseSea). Um plano opaco: as ondas estão só na luz (a normal de cada pixel), e não na
# malha. A água da costa do Maranhão é turva, e o raso fica barrento; por isso a cor não depende da profundidade
# (os dados de relevo não têm o fundo do mar), e sim da distância à costa (Shore, calculada por
# Terrain::ComputeShoreDistance ao abrir o jogo).
# A água turva espalha a luz de volta: a cor de corpo dela é bem mais clara que a de um mar limpo e fundo. Com a cor do
# mar liso antigo (0,16; 0,24; 0,22 em sRGB), vista de cima, a água saía quase preta, e a exposição automática estourava a praia.
SEA_DEEP_SRGB = (0.17, 0.23, 0.20)
SEA_SHALLOW_SRGB = (0.31, 0.29, 0.22)  # o raso barrento, perto da praia
SEA_FOAM_SRGB = (0.86, 0.86, 0.83)

# Tudo em metros e segundos. Pos e CamPos chegam em cm; Shore é a distância à costa (m, positiva no mar), lida da
# textura ShoreTex, que cobre o quadrado de ShoreSize cm a partir de ShoreMin. Sem a textura (ShoreReady = 0), é tudo
# mar aberto.
#
# As ondas do mar aberto: 16 ondas de Gerstner, de uns 70 m a 0,8 m de comprimento, cada uma na velocidade das águas
# profundas (ω² = g k), e as curtas mais inclinadas (A k) que as longas, que ainda assim são as mais altas. Elas vêm do mar, com os alísios de
# leste e nordeste, as curtas mais espalhadas em direção. A inclinação total segue a medida de Cox e Munk para um vento
# de uns 6 m/s (variância 0,034). Uma onda menor que uns dez pixels cintilaria: ela sai da normal, e a inclinação dela
# vai para a rugosidade, o que abre o brilho do Sol de longe, como no mar de verdade.
#
# Perto da costa, outras ondas, paralelas a ela (a direção vem da distância à costa), andam até a praia e quebram:
# linhas de espuma entre 60 e 5 m da água, a espuma da beira, que vai e volta no ritmo delas, e um pouco de espuma no
# alto das ondas maiores no mar aberto.
#
# Saídas: a normal (no mundo), Color (a cor de corpo, com a espuma), Foam, Rough, Reflect (a direção refletida) e Mask
# (o recorte na costa).
SEA_HLSL = r"""
struct FSeaFns
{
    // Ruído de gradiente (Perlin), de 0 a 1, com a transição de quinto grau: o ruído de valor, com o contraste alto da
    // espuma, deixava blocos alinhados aos eixos, que vistos rente viravam degraus.
    // O gradiente de cada canto da grade, sorteado por um hash de inteiros e tirado dos bits dele, sem seno nem
    // cosseno. O hash de seno, com coordenadas de centenas de metros, dava valores diferentes para o mesmo canto
    // conforme o arredondamento de cada conta, e o ruído saía em blocos quadrados.
    float2 Grad(float2 i)
    {
        // asuint lê os bits do inteiro: com uint2(int2(i)), o compilador da GPU juntava as duas conversões numa só, de
        // float direto para uint, e toda coordenada negativa virava zero (o ruído a oeste ou ao norte da plataforma
        // não mudava ao longo de um eixo e desenhava faixas retas).
        uint2 q = asuint(int2(i)) * uint2(1597334673u, 3812015801u);
        uint n = (q.x ^ q.y) * 1597334673u;
        return float2(float(n & 0xFFFFu), float(n >> 16)) * (2.0 / 65535.0) - 1.0;
    }
    float Noise(float2 x)
    {
        float2 i = floor(x);
        float2 f = frac(x);
        float2 u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
        float N00 = dot(Grad(i), f);
        float N10 = dot(Grad(i + float2(1, 0)), f - float2(1, 0));
        float N01 = dot(Grad(i + float2(0, 1)), f - float2(0, 1));
        float N11 = dot(Grad(i + float2(1, 1)), f - float2(1, 1));
        return saturate(0.5 + 0.7 * lerp(lerp(N00, N10, u.x), lerp(N01, N11, u.x), u.y));
    }
    // Três oitavas, cada uma girada: as grades delas não se alinham.
    float Fbm(float2 x)
    {
        float2 x2 = float2(0.8 * x.x - 0.6 * x.y, 0.6 * x.x + 0.8 * x.y) * 2.03 + 17.0;
        float2 x3 = float2(0.28 * x.x - 0.96 * x.y, 0.96 * x.x + 0.28 * x.y) * 4.11 + 31.0;
        return 0.5 * Noise(x) + 0.3 * Noise(x2) + 0.2 * Noise(x3);
    }
""" + SHORE_FNS_HLSL + r"""};
FSeaFns F;

const float G = 9.81;
const float Pi2 = 6.2831853;
float2 X = Pos.xy * 0.01;
float T = Time;
// O tamanho de um pixel na água, em metros: a menor onda que dá para desenhar sem cintilar.
float Foot = max(length(ddx(X)), length(ddy(X))) + 1e-4;

// A distância à costa. A direção para o mar (o gradiente) e a fase das ondas da costa vêm de uma leitura desfocada
// (o mipmap 3, uns 80 m): a distância tem "dobras" onde duas partes da costa ficam à mesma distância, e nelas a
// direção muda de repente, o que riscava a água com linhas retas.
float2 Uv = (Pos.xy - ShoreMin.xy) / ShoreSize;
float Texel = 1.0 / ShoreCells;
// Sem a textura da costa, é tudo mar aberto, e ela nem é lida.
float D = F.ShoreAt(ShoreTex, Uv, ShoreReady, 3000.0);
// O mar se recorta na costa: em terra (a distância negativa), o pixel sai, e aparece a praia, que a geometria deixou
// logo abaixo da água (Terrain::ShapeCoast).
Mask = D > 0.0 ? 1.0 : 0.0;
// Longe da costa (a maior parte da tela no mar aberto), o resto da conta da costa não roda.
bool bCoast = ShoreReady > 0.5 && D < 650.0;
// Perto de um rio (o estuário, que no relevo é mar), o mar fica calmo: sem as ondas da praia nem a arrebentação, que
// entravam no rio como espuma curva e riscos.
float Calm = bCoast ? smoothstep(0.0, 200.0, F.RiverAt(ShoreTex, Uv, ShoreReady)) : 1.0;
float2 Seaward = float2(1.0, 0.0);
float DPhase = D;
[branch] if (bCoast)
{
    float Off = 8.0 * Texel;
    float Soft = F.Shore(ShoreTex, Uv, 3);
    float Gx = F.Shore(ShoreTex, Uv + float2(Off, 0), 3) - F.Shore(ShoreTex, Uv - float2(Off, 0), 3);
    float Gy = F.Shore(ShoreTex, Uv + float2(0, Off), 3) - F.Shore(ShoreTex, Uv - float2(0, Off), 3);
    Seaward = normalize(float2(Gx, Gy) + 1e-6);
    DPhase = lerp(D, Soft, smoothstep(15.0, 120.0, D));
}

// O mar aberto. Cada onda tem um comprimento e uma direção sorteados em volta do vento, e a altura dela varia em
// grupos que andam com ela: sem isso, as ondas formavam uma grade regular.
float2 Wind = normalize(float2(-1.0, 0.35));
float Open = lerp(0.35, 1.0, smoothstep(20.0, 400.0, D));
float Slope = 0.065 * Open;
float Sx = 0.0, Sy = 0.0, Sz = 0.0, Lost = 0.0, Crest = 0.0;
// O espaço entortado por um ruído de uns 60 m, alguns metros para cada lado: as cristas deixam de ser retas, e as ondas,
// que se cruzavam em losangos regulares, se embaralham. As longas também: elas formavam uma grade de manchas.
float2 Xw = X + (float2(F.Fbm(X / 60.0), F.Fbm(X / 60.0 + 19.7)) - 0.5) * 14.0;
// Os grupos: dois ruídos largos que andam com o vento, misturados por onda. Com uma oitava só, a grade do ruído (35 m)
// aparecia no mar.
float GroupA = F.Fbm(X / 90.0 - Wind * T * 0.15);
float GroupB = F.Fbm(X / 35.0 + 41.0 - Wind * T * 0.3);
[unroll] for (int i = 0; i < 16; ++i)
{
    float Fi = i;
    float H1 = frac(sin(Fi * 12.9898 + 1.7) * 43758.5453);
    float H2 = frac(sin(Fi * 78.233 + 4.1) * 43758.5453);
    float H3 = frac(sin(Fi * 39.425 + 2.3) * 43758.5453);
    float L = 70.0 * pow(0.74, Fi) * (0.85 + 0.3 * H3);
    float K = Pi2 / L;
    float W = sqrt(G * K);
    float Ang = (H1 - 0.5) * lerp(1.2, 2.6, Fi / 15.0);
    float Ca = cos(Ang), Sa = sin(Ang);
    float2 Dir = float2(Wind.x * Ca - Wind.y * Sa, Wind.x * Sa + Wind.y * Ca);
    float Phase = K * dot(Dir, lerp(X, Xw, saturate(30.0 / L))) - W * T + Pi2 * H2;
    float Group = 0.4 + 1.2 * lerp(GroupA, GroupB, H3);
    float Fade = saturate(L / (10.0 * Foot) - 1.0);
    // As curtas inclinam mais que as longas, como no mar de verdade: com a mesma inclinação para todas, as duas mais
    // longas dominavam o brilho do Sol, que de longe saía em fileiras.
    float A = Slope * Group * lerp(0.45, 1.25, Fi / 15.0);
    float C = cos(Phase), S = sin(Phase);
    Sx += Dir.x * A * C * Fade;
    Sy += Dir.y * A * C * Fade;
    Sz += 0.6 * A * S * Fade;
    Lost += (1.0 - Fade) * A * A * 0.5;
    Crest += i < 6 ? A * S : 0.0;
}

float Surf = 0.0;
float Edge = 0.0;
[branch] if (bCoast)
{
    // As ondas da costa: paralelas a ela, de 30 m, a cada 8 s, mais altas ao chegar (o raso as levanta) e mais
    // tortas ao longo da costa (o ruído empurra a fase).
    float Near = (1.0 - smoothstep(150.0, 600.0, D)) * ShoreReady * Calm;
    float Ls = 30.0;
    float Ks = Pi2 / Ls;
    float Bend = 6.0 * F.Fbm(X / 90.0);
    float PhaseS = Ks * DPhase + Pi2 * T / 8.0 + Bend;
    float Shoal = lerp(0.03, 0.08, 1.0 - smoothstep(10.0, 250.0, D)) * Near * saturate(D / 6.0 + 0.3);
    float FadeS = saturate(Ls / (10.0 * Foot) - 1.0);
    Sx += Seaward.x * Shoal * cos(PhaseS) * FadeS;
    Sy += Seaward.y * Shoal * cos(PhaseS) * FadeS;
    Sz += 0.6 * Shoal * sin(PhaseS) * FadeS;
    Lost += (1.0 - FadeS) * Shoal * Shoal * 0.5;

    // A arrebentação: atrás de cada crista (do lado do mar), uma faixa de espuma que se desfaz. Só entre 60 e 5 m da
    // água, em pedaços (o ruído que anda devagar com as ondas).
    float Cycle = frac((PhaseS - 1.5708) / Pi2);
    float Line = smoothstep(0.97, 1.0, 1.0 - Cycle) + exp(-Cycle / 0.09) * smoothstep(0.0, 0.015, Cycle);
    float Zone = smoothstep(60.0, 25.0, D) * smoothstep(-1.0, 5.0, D) * Near;
    float Breakup = saturate(F.Fbm(X / 4.0 + Seaward * T * 0.4) * 2.6 - 0.95);
    // De longe, as linhas viram a média delas: uma faixa clara ao longo da praia.
    float Sharp = saturate(Ls / (8.0 * Foot) - 0.5);
    Surf = Zone * lerp(0.12, Line * Breakup, Sharp);

    // A beira d'água: a espuma sobe e desce a praia no ritmo das ondas.
    float Reach = 2.0 + 4.0 * (0.5 + 0.5 * sin(Pi2 * T / 8.0 + Bend + 0.8));
    Edge = (1.0 - smoothstep(0.0, Reach, D)) * ShoreReady * Calm * saturate(F.Fbm(X / 2.5 + T * 0.05) * 2.4 - 0.5);
}

// Cristas brancas raras no mar aberto, onde as ondas maiores se somam.
float Caps = 0.0;
[branch] if (Crest > 0.3)
{
    Caps = saturate((Crest - 0.3) * 10.0) * saturate(F.Fbm(X / 4.0 - Wind * T * 0.6) * 2.0 - 0.6) * Open;
}

Foam = saturate(max(max(Surf, Edge), Caps));

// A cor: turva no fundo, barrenta perto da praia, com manchas largas de sedimento.
float Mud = exp(-max(D, 0.0) / 150.0) * ShoreReady;
float Plume = F.Fbm(X / 700.0 + 3.0) * 0.6;
float3 Water = lerp(Deep, Shallow, saturate(Mud + Plume * 0.35 * (1.0 - smoothstep(500.0, 2500.0, D))));
// As cristas, onde a água é mais fina contra a luz, ficam um pouco mais claras: é o que mostra as ondas vistas de
// cima, longe do reflexo do Sol.
Water *= 1.0 + 1.8 * Sz;
Color = lerp(Water, FoamColor, Foam);

// A rugosidade: lisa de perto, e aberta pelas ondas que deixaram de ser desenhadas; a espuma é fosca.
Rough = lerp(clamp(sqrt(0.0016 + 2.0 * Lost), 0.04, 0.4), 0.75, Foam);

float3 N = normalize(float3(-Sx, -Sy, 1.0 - Sz));
// A direção refletida, para a leitura do céu. Abaixo do horizonte, ela é dobrada para cima: na água, ela veria o
// próprio mar.
float3 R = reflect(-ViewDir, N);
R.z = abs(R.z);
Reflect = normalize(R);
return N;
"""

# A luz da água, calculada aqui, como a da fumaça. A reflexão da Unreal (Lumen) num plano quase espelhado deixava o
# centro da imagem escuro e as bordas claras. Aqui, o céu refletido (lido na luz do céu, na direção refletida) entra
# pela fórmula de Fresnel da água (2% de frente, tudo rente), e o Sol, pela distribuição GGX da rugosidade: um ponto
# forte com o mar liso, um rastro de brilhos largo com o mar picado ou de longe. A cor de corpo da água continua com a
# luz da Unreal, com as sombras.
SEA_LIGHT_HLSL = r"""
float3 N = normalize(Normal);
float3 V = normalize(ViewDir);
float NoV = saturate(dot(N, V));
float Fresnel = 0.02 + 0.98 * pow(1.0 - NoV, 5.0);
float3 Result = Sky * Fresnel;
float3 L = normalize(SunDirection);
float NoL = saturate(dot(N, L));
float3 H = normalize(L + V);
float NoH = saturate(dot(N, H));
float A = max(Rough * Rough, 0.002);
float A2 = A * A;
float Den = NoH * NoH * (A2 - 1.0) + 1.0;
float D = A2 / (3.14159265 * Den * Den);
float K = A * 0.5;
float Vis = 0.25 / ((NoL * (1.0 - K) + K) * (NoV * (1.0 - K) + K));
float FH = 0.02 + 0.98 * pow(1.0 - saturate(dot(V, H)), 5.0);
Result += SunIlluminance * (D * Vis * FH * NoL);
return Result * (1.0 - Foam);
"""


def sea_material():
    """M_BaseSea: o mar vivo da vista da base (SEA_HLSL), num plano opaco. Parâmetros, todos do BaseTerrainActor:
    SeaTime (s, o relógio do jogo), Shore (a textura da distância à costa), ShoreMin (cm), ShoreSize (cm), ShoreReady
    (0 até a textura sair) e Dim (o modo mapa, que escurece tudo fora do mapa)."""
    m, path = fresh_material("M_BaseSea")
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    # Mascarado: o mar se recorta na costa (a saída Mask), e a praia aparece por baixo.
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    # A normal sai nos eixos do mundo, direto da conta das ondas.
    m.set_editor_property("tangent_space_normal", False)

    def expr(cls, x, y):
        return mel.create_material_expression(m, cls, x, y)

    def scalar(name, value, x, y):
        e = expr(unreal.MaterialExpressionScalarParameter, x, y)
        e.set_editor_property("parameter_name", name)
        e.set_editor_property("default_value", value)
        return e

    def color3(rgb, x, y):
        e = expr(unreal.MaterialExpressionConstant3Vector, x, y)
        e.set_editor_property("constant", unreal.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))
        return e

    def constant(value):
        e = expr(unreal.MaterialExpressionConstant, -300, 250)
        e.set_editor_property("r", value)
        return e

    node = expr(unreal.MaterialExpressionCustom, -700, 0)
    node.set_editor_property("code", SEA_HLSL)
    node.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    node.set_editor_property("description", "Sea")
    inputs = []
    for name in ("Pos", "ViewDir", "Time", "ShoreTex", "ShoreMin", "ShoreSize", "ShoreCells", "ShoreReady", "Deep", "Shallow", "FoamColor"):
        item = unreal.CustomInput()
        item.set_editor_property("input_name", name)
        inputs.append(item)
    node.set_editor_property("inputs", inputs)
    outputs = []
    for name, kind in (("Color", unreal.CustomMaterialOutputType.CMOT_FLOAT3),
                       ("Foam", unreal.CustomMaterialOutputType.CMOT_FLOAT1),
                       ("Rough", unreal.CustomMaterialOutputType.CMOT_FLOAT1),
                       ("Reflect", unreal.CustomMaterialOutputType.CMOT_FLOAT3),
                       ("Mask", unreal.CustomMaterialOutputType.CMOT_FLOAT1)):
        item = unreal.CustomOutput()
        item.set_editor_property("output_name", name)
        item.set_editor_property("output_type", kind)
        outputs.append(item)
    node.set_editor_property("additional_outputs", outputs)

    view = expr(unreal.MaterialExpressionCameraVectorWS, -1200, -400)
    mel.connect_material_expressions(view, "", node, "ViewDir")
    mel.connect_material_expressions(expr(unreal.MaterialExpressionWorldPosition, -1200, -300), "", node, "Pos")
    mel.connect_material_expressions(scalar("SeaTime", 0.0, -1200, -200), "", node, "Time")
    shore = expr(unreal.MaterialExpressionTextureObjectParameter, -1200, -100)
    shore.set_editor_property("parameter_name", "Shore")
    shore.set_editor_property("texture", unreal.load_asset("/Engine/EngineResources/Black"))
    shore.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
    mel.connect_material_expressions(shore, "", node, "ShoreTex")
    shore_min = expr(unreal.MaterialExpressionVectorParameter, -1200, 0)
    shore_min.set_editor_property("parameter_name", "ShoreMin")
    mel.connect_material_expressions(shore_min, "", node, "ShoreMin")
    mel.connect_material_expressions(scalar("ShoreSize", 2000000.0, -1200, 100), "", node, "ShoreSize")
    mel.connect_material_expressions(scalar("ShoreCells", 2048.0, -1200, 200), "", node, "ShoreCells")
    mel.connect_material_expressions(scalar("ShoreReady", 0.0, -1200, 300), "", node, "ShoreReady")
    mel.connect_material_expressions(color3([srgb_to_linear(c) for c in SEA_DEEP_SRGB], -1200, 400), "", node, "Deep")
    mel.connect_material_expressions(color3([srgb_to_linear(c) for c in SEA_SHALLOW_SRGB], -1200, 500), "", node, "Shallow")
    mel.connect_material_expressions(color3([srgb_to_linear(c) for c in SEA_FOAM_SRGB], -1200, 600), "", node, "FoamColor")

    # O modo mapa escurece o mar, como o resto de fora do mapa.
    dim = scalar("Dim", 0.0, -600, 300)
    tint = color3(DIM_TINT, -600, 400)
    dimmed = expr(unreal.MaterialExpressionMultiply, -450, 300)
    mel.connect_material_expressions(node, "Color", dimmed, "A")
    mel.connect_material_expressions(tint, "", dimmed, "B")
    color = expr(unreal.MaterialExpressionLinearInterpolate, -300, 200)
    mel.connect_material_expressions(node, "Color", color, "A")
    mel.connect_material_expressions(dimmed, "", color, "B")
    mel.connect_material_expressions(dim, "", color, "Alpha")
    mel.connect_material_property(color, "", MP.MP_BASE_COLOR)
    mel.connect_material_property(node, "", MP.MP_NORMAL)
    # Sem o reflexo da Unreal na água (Specular 0): ele vem de SEA_LIGHT_HLSL, com a rugosidade da água (Rough). Para a
    # Unreal, a água é fosca: com a rugosidade baixa, o Lumen traçava o reflexo da tela inteira de mar (1,6 ms), mesmo
    # sem usá-lo. A espuma é um chão como outro qualquer.
    mel.connect_material_property(constant(0.8), "", MP.MP_ROUGHNESS)
    mel.connect_material_property(node, "Foam", MP.MP_SPECULAR)
    mel.connect_material_property(node, "Mask", MP.MP_OPACITY_MASK)

    light = expr(unreal.MaterialExpressionCustom, -400, -400)
    light.set_editor_property("code", SEA_LIGHT_HLSL)
    light.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    light.set_editor_property("description", "SeaLight")
    light_inputs = []
    for name in ("Normal", "ViewDir", "Rough", "Foam", "Sky", "SunIlluminance", "SunDirection"):
        item = unreal.CustomInput()
        item.set_editor_property("input_name", name)
        light_inputs.append(item)
    light.set_editor_property("inputs", light_inputs)
    mel.connect_material_expressions(node, "", light, "Normal")
    mel.connect_material_expressions(view, "", light, "ViewDir")
    mel.connect_material_expressions(node, "Rough", light, "Rough")
    mel.connect_material_expressions(node, "Foam", light, "Foam")
    sky = expr(unreal.MaterialExpressionSkyLightEnvMapSample, -600, -500)
    mel.connect_material_expressions(node, "Reflect", sky, "Direction")
    mel.connect_material_expressions(node, "Rough", sky, "Roughness")
    mel.connect_material_expressions(sky, "", light, "Sky")
    sun = expr(unreal.MaterialExpressionSkyAtmosphereLightIlluminance, -600, -400)
    sun.set_editor_property("light_index", 0)
    # O Sol medido 1 m acima da plataforma, e não no pixel: o topo do planeta da atmosfera fica na plataforma, e o mar,
    # 41 m abaixo, estaria dentro dele, sem Sol nenhum.
    if not mel.connect_material_expressions(color3((0.0, 0.0, 100.0), -800, -400), "", sun, "World Position"):
        raise RuntimeError("M_BaseSea: entradas do nó do Sol: %s" % mel.get_material_expression_input_names(sun))
    mel.connect_material_expressions(sun, "", light, "SunIlluminance")
    # A direção do Sol vem do jogo (o BaseTerrainActor a lê da luz): o nó da atmosfera, com o mar abaixo do topo do
    # planeta, dava um Sol quase a pino, e o brilho nunca caía onde devia.
    sun_direction = expr(unreal.MaterialExpressionVectorParameter, -600, -300)
    sun_direction.set_editor_property("parameter_name", "SunDirection")
    sun_direction.set_editor_property("default_value", unreal.LinearColor(-0.41, -0.71, 0.57, 0.0))
    mel.connect_material_expressions(sun_direction, "", light, "SunDirection")
    # O modo mapa também apaga o reflexo, para o mar de fora escurecer junto.
    glow_dim = expr(unreal.MaterialExpressionLinearInterpolate, -250, -300)
    glow_dim.set_editor_property("const_a", 1.0)
    glow_dim.set_editor_property("const_b", 0.2)
    mel.connect_material_expressions(dim, "", glow_dim, "Alpha")
    glow = expr(unreal.MaterialExpressionMultiply, -100, -400)
    mel.connect_material_expressions(light, "", glow, "A")
    mel.connect_material_expressions(glow_dim, "", glow, "B")
    mel.connect_material_property(glow, "", MP.MP_EMISSIVE_COLOR)
    mel.recompile_material(m)
    eal.save_asset(path, only_if_is_dirty=False)
    log("M_BaseSea salvo em", path)


# A água dos rios (M_River), na superfície única que Terrain::BuildRiverSurface monta sobre os leitos de todos os rios
# (uma faixa por rio deixava sempre uma borda nos encontros). A textura RiverFields traz, em cada ponto da grade, a
# distância até a beira mais próxima de qualquer rio (R), a direção da correnteza (G, B) e a meia largura (A). A beira é
# recortada a cada pixel nessa distância, com uma ondulação: dois rios que se encontram formam uma água só. Onde o rio
# chega ao mar (a distância à costa positiva), ele sai, e o mar fica.
# O fluxo segue o mapa de direções: o desenho da água é levado pela correnteza de cada ponto, em duas fases que se
# revezam; a luz é a do mar (SEA_LIGHT_HLSL).
RIVER_FLOW = 0.45      # m/s da correnteza que leva as ondulações
# A água do rio é barrenta como a do mar, um pouco mais escura e esverdeada: corre à sombra da mata. Cinza-escura, ela
# fazia o rio visto de cima parecer uma estrada.
RIVER_DEEP_SRGB = (0.18, 0.21, 0.14)
RIVER_SHALLOW_SRGB = (0.28, 0.27, 0.18)
RIVER_BANK_SRGB = (0.15, 0.14, 0.09)   # a terra molhada da margem
RIVER_HLSL = r"""
struct FRiverFns
{
""" + SHORE_FNS_HLSL + r"""
    float2 Grad(float2 i)
    {
        // asuint lê os bits do inteiro: com uint2(int2(i)), o compilador da GPU juntava as duas conversões numa só, de
        // float direto para uint, e toda coordenada negativa virava zero (o ruído a oeste ou ao norte da plataforma
        // não mudava ao longo de um eixo e desenhava faixas retas).
        uint2 q = asuint(int2(i)) * uint2(1597334673u, 3812015801u);
        uint n = (q.x ^ q.y) * 1597334673u;
        return float2(float(n & 0xFFFFu), float(n >> 16)) * (2.0 / 65535.0) - 1.0;
    }
    float Noise(float2 x)
    {
        float2 i = floor(x);
        float2 f = frac(x);
        float2 u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
        float N00 = dot(Grad(i), f);
        float N10 = dot(Grad(i + float2(1, 0)), f - float2(1, 0));
        float N01 = dot(Grad(i + float2(0, 1)), f - float2(0, 1));
        float N11 = dot(Grad(i + float2(1, 1)), f - float2(1, 1));
        return 0.5 + 0.7 * lerp(lerp(N00, N10, u.x), lerp(N01, N11, u.x), u.y);
    }
    // Três oitavas, cada uma girada: as grades delas não se alinham (uma oitava só, com limiar, desenhava barras).
    float Fbm(float2 x)
    {
        float2 x2 = float2(0.8 * x.x - 0.6 * x.y, 0.6 * x.x + 0.8 * x.y) * 2.03 + 17.0;
        float2 x3 = float2(0.28 * x.x - 0.96 * x.y, 0.96 * x.x + 0.28 * x.y) * 4.11 + 31.0;
        return 0.5 * Noise(x) + 0.3 * Noise(x2) + 0.2 * Noise(x3);
    }
    // A altura das ondulações num ponto (m): duas escalas.
    float Wave(float2 Q)
    {
        return 0.6 * Fbm(Q / 1.6) + 0.4 * Fbm(Q / 0.6 + 13.0);
    }
    // Os quatro canais da textura dos campos, interpolados à mão entre os quatro texels.
    float4 RiverField(Texture2D Tex, float2 Uv)
    {
        uint Width, Height, Levels;
        Tex.GetDimensions(0, Width, Height, Levels);
        int2 Size = int2(Width, Height);
        float2 P = Uv * float2(Size) - 0.5;
        float2 I = floor(P);
        float2 Fr = P - I;
        int2 A = clamp(int2(I), 0, Size - 1);
        int2 B = clamp(int2(I) + 1, 0, Size - 1);
        return lerp(lerp(Tex.Load(int3(A.x, A.y, 0)), Tex.Load(int3(B.x, A.y, 0)), Fr.x),
                    lerp(Tex.Load(int3(A.x, B.y, 0)), Tex.Load(int3(B.x, B.y, 0)), Fr.x), Fr.y);
    }
};
FRiverFns F;

// Os campos do rio neste ponto: a beira (bicúbica perto dela, para a curva sair lisa), a direção e a meia largura.
float2 RUv = (Pos.xy - RiverMin.xy) / RiverSize.xy;
float Bank = F.ShoreAt(RiverFields, RUv, 1.0, 1000.0);
float4 Field = F.RiverField(RiverFields, RUv);
float2 Dir = normalize(Field.yz + 1e-6);
float Half = max(Field.w, 0.5);
float3 Wp = Pos * 0.01;

// A beira: recortada na distância zero, com uma ondulação de meio metro; e o rio sai onde o mar começa.
float Wobble = (F.Noise(Wp.xy / 5.0) - 0.5) * 1.2;
float2 Uv = (Pos.xy - ShoreMin.xy) / ShoreSize;
float D = F.ShoreAt(ShoreTex, Uv, ShoreReady, -3000.0);
// Na foz, o mar sobe pelo estuário (Terrain::MergeEstuaries) e o rio sai onde a água dele chega ao nível do mar. Para
// a emenda não ser um corte, nos primeiros 15 m de mar o rio rareia pixel a pixel, num pontilhado que muda a cada
// quadro, e o antisserrilhado temporal o mistura ao mar.
float Keep = 1.0 - saturate(D / 15.0);
float Dither = frac(52.9829189 * frac(dot(Parameters.SvPosition.xy + float(View.StateFrameIndexMod8) * 5.588238, float2(0.06711056, 0.00583715))));
Mask = (Bank < Wobble && Keep > Dither) ? 1.0 : 0.0;

// A correnteza: mais rápida no meio que nas margens. O desenho é levado por ela em duas fases que se revezam (a cada
// Period segundos cada uma volta ao começo, e a outra, meio período adiantada, cobre a troca); cada ciclo começa num
// pedaço novo do ruído. Sem as fases, a diferença de velocidade esticaria o desenho sem fim; sem a troca, o rio pulsava.
float Profile = saturate(-Bank / Half);
float Speed = FlowSpeed * (0.3 + 0.7 * Profile);
float Period = 8.0;
float P1 = frac(Time / Period);
float P2 = frac(Time / Period + 0.5);
float W1 = 1.0 - abs(2.0 * P1 - 1.0);
float W2 = 1.0 - W1;
// O salto de cada ciclo é um vetor fixo (e dá a volta), e não um passo na direção da correnteza: somado ao longo da
// partida e multiplicado por uma direção que varia de ponto a ponto, ele passava de quilômetros e virava linhas, como
// curvas de nível. Só o deslocamento curto do ciclo, de poucos metros, segue a correnteza.
float2 Jump1 = frac(floor(Time / Period) * float2(0.6180, 0.3819)) * float2(97.0, 89.0);
float2 Jump2 = frac(floor(Time / Period + 0.5) * float2(0.6180, 0.3819)) * float2(97.0, 89.0) + 23.0;
float2 Q1 = Wp.xy - Dir * (Speed * P1 * Period) + Jump1;
float2 Q2 = Wp.xy - Dir * (Speed * P2 * Period) + Jump2;

// As ondulações e os riscos, na posição do mundo levada pela correnteza, sem girar: girar a posição (centenas de
// metros) pela direção de cada ponto desenhava linhas onduladas, como curvas de nível, onde a direção mudava. O
// alongamento dos riscos vem de somar leituras ao longo da correnteza local, como um borrão de movimento curto.
float Foot = max(length(ddx(Wp.xy)), length(ddy(Wp.xy))) + 1e-4;
float Fade = saturate(0.6 / (6.0 * Foot) - 0.2);
float E = 0.12;
float2 Grad2 = 0.0;
float Streak = 0.0;
[unroll] for (int K = 0; K < 2; ++K)
{
    float2 Q = K == 0 ? Q1 : Q2;
    float Wk = K == 0 ? W1 : W2;
    float H0 = F.Wave(Q);
    Grad2 += Wk * float2(F.Wave(Q + float2(E, 0.0)) - H0, F.Wave(Q + float2(0.0, E)) - H0) / E;
    float Long = 0.0;
    [unroll] for (int T = 0; T < 4; ++T)
    {
        Long += 0.25 * F.Fbm((Q - Dir * (2.0 * T)) / 3.0);
    }
    Long = smoothstep(0.53, 0.66, Long);
    float Fleck = smoothstep(0.62, 0.78, F.Fbm(Q / 1.8 + 7.0));
    Streak += Wk * (0.7 * Long + 0.25 * Fleck);
}
float2 G = Grad2 * 0.12 * Fade;
float3 N = normalize(float3(-G, 1.0));
Rough = lerp(0.12, 0.06, Fade);
// De longe, os flocos ficam menores que um pixel e pontilham o rio: eles somem com a distância.
Streak *= (0.3 + 0.7 * Profile) * saturate(2.0 / (6.0 * Foot) - 0.3);

// A cor: turva; mais clara na beira, mais escura no meio dos rios largos (um córrego estreito é raso).
float Depth = Profile * saturate(Half / 10.0);
float3 Water = lerp(Shallow, Deep, Depth * 0.8);
// Perto da foz (os últimos 80 m antes do mar), o rio vai ficando igual ao mar: a cor passa ao raso barrento dele e a
// correnteza se acalma.
float Mouth = smoothstep(-80.0, 0.0, D);
Streak *= 1.0 - Mouth;
Water = lerp(Water, SeaShallow, Mouth);
Foam = Streak * 0.22;
Color = lerp(Water, FoamColor, Foam);

float3 R = reflect(-ViewDir, N);
R.z = abs(R.z);
Reflect = normalize(R);
return N;
"""


def river_material():
    """M_River: a água dos rios (RIVER_HLSL), mascarada na beira, com a luz do mar. Parâmetros, do BaseTerrainActor:
    RiverFields (a textura dos campos), RiverMin e RiverSize (cm), SeaTime (s, o relógio do jogo), SunDirection e os da
    textura da costa (Shore, ShoreMin, ShoreSize, ShoreReady)."""
    m, path = fresh_material("M_River")
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    m.set_editor_property("tangent_space_normal", False)

    def expr(cls, x, y):
        return mel.create_material_expression(m, cls, x, y)

    def scalar(name, value, x, y):
        e = expr(unreal.MaterialExpressionScalarParameter, x, y)
        e.set_editor_property("parameter_name", name)
        e.set_editor_property("default_value", value)
        return e

    def color3(rgb, x, y):
        e = expr(unreal.MaterialExpressionConstant3Vector, x, y)
        e.set_editor_property("constant", unreal.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))
        return e

    node = expr(unreal.MaterialExpressionCustom, -700, 0)
    node.set_editor_property("code", RIVER_HLSL)
    node.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    node.set_editor_property("description", "River")
    inputs = []
    for name in ("Pos", "ViewDir", "RiverFields", "RiverMin", "RiverSize", "Time", "FlowSpeed", "ShoreTex", "ShoreMin",
                 "ShoreSize", "ShoreReady", "Deep", "Shallow", "FoamColor", "SeaShallow"):
        item = unreal.CustomInput()
        item.set_editor_property("input_name", name)
        inputs.append(item)
    node.set_editor_property("inputs", inputs)
    outputs = []
    for name, kind in (("Color", unreal.CustomMaterialOutputType.CMOT_FLOAT3),
                       ("Foam", unreal.CustomMaterialOutputType.CMOT_FLOAT1),
                       ("Rough", unreal.CustomMaterialOutputType.CMOT_FLOAT1),
                       ("Reflect", unreal.CustomMaterialOutputType.CMOT_FLOAT3),
                       ("Mask", unreal.CustomMaterialOutputType.CMOT_FLOAT1)):
        item = unreal.CustomOutput()
        item.set_editor_property("output_name", name)
        item.set_editor_property("output_type", kind)
        outputs.append(item)
    node.set_editor_property("additional_outputs", outputs)

    view = expr(unreal.MaterialExpressionCameraVectorWS, -1200, -400)
    mel.connect_material_expressions(view, "", node, "ViewDir")
    mel.connect_material_expressions(expr(unreal.MaterialExpressionWorldPosition, -1200, -300), "", node, "Pos")
    fields = expr(unreal.MaterialExpressionTextureObjectParameter, -1200, -200)
    fields.set_editor_property("parameter_name", "RiverFields")
    fields.set_editor_property("texture", unreal.load_asset("/Engine/EngineResources/Black"))
    fields.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
    mel.connect_material_expressions(fields, "", node, "RiverFields")
    for name, y in (("RiverMin", -100), ("RiverSize", 0)):
        e = expr(unreal.MaterialExpressionVectorParameter, -1200, y)
        e.set_editor_property("parameter_name", name)
        mel.connect_material_expressions(e, "", node, name)
    mel.connect_material_expressions(scalar("SeaTime", 0.0, -1200, 100), "", node, "Time")
    mel.connect_material_expressions(scalar("FlowSpeed", RIVER_FLOW, -1200, 200), "", node, "FlowSpeed")
    shore = expr(unreal.MaterialExpressionTextureObjectParameter, -1200, 300)
    shore.set_editor_property("parameter_name", "Shore")
    shore.set_editor_property("texture", unreal.load_asset("/Engine/EngineResources/Black"))
    shore.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
    mel.connect_material_expressions(shore, "", node, "ShoreTex")
    shore_min = expr(unreal.MaterialExpressionVectorParameter, -1200, 400)
    shore_min.set_editor_property("parameter_name", "ShoreMin")
    mel.connect_material_expressions(shore_min, "", node, "ShoreMin")
    mel.connect_material_expressions(scalar("ShoreSize", 2000000.0, -1200, 500), "", node, "ShoreSize")
    mel.connect_material_expressions(scalar("ShoreReady", 0.0, -1200, 600), "", node, "ShoreReady")
    mel.connect_material_expressions(color3([srgb_to_linear(c) for c in RIVER_DEEP_SRGB], -1200, 700), "", node, "Deep")
    mel.connect_material_expressions(color3([srgb_to_linear(c) for c in RIVER_SHALLOW_SRGB], -1200, 800), "", node, "Shallow")
    mel.connect_material_expressions(color3([srgb_to_linear(c) for c in SEA_FOAM_SRGB], -1200, 900), "", node, "FoamColor")
    mel.connect_material_expressions(color3([srgb_to_linear(c) for c in SEA_SHALLOW_SRGB], -1200, 1000), "", node, "SeaShallow")

    mel.connect_material_property(node, "Color", MP.MP_BASE_COLOR)
    mel.connect_material_property(node, "", MP.MP_NORMAL)
    rough = expr(unreal.MaterialExpressionConstant, -300, 250)
    rough.set_editor_property("r", 0.8)  # fosca para a Unreal, como o mar: o reflexo vem do material
    mel.connect_material_property(rough, "", MP.MP_ROUGHNESS)
    mel.connect_material_property(node, "Foam", MP.MP_SPECULAR)
    mel.connect_material_property(node, "Mask", MP.MP_OPACITY_MASK)

    light = expr(unreal.MaterialExpressionCustom, -400, -400)
    light.set_editor_property("code", SEA_LIGHT_HLSL)
    light.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    light.set_editor_property("description", "RiverLight")
    light_inputs = []
    for name in ("Normal", "ViewDir", "Rough", "Foam", "Sky", "SunIlluminance", "SunDirection"):
        item = unreal.CustomInput()
        item.set_editor_property("input_name", name)
        light_inputs.append(item)
    light.set_editor_property("inputs", light_inputs)
    mel.connect_material_expressions(node, "", light, "Normal")
    mel.connect_material_expressions(view, "", light, "ViewDir")
    mel.connect_material_expressions(node, "Rough", light, "Rough")
    mel.connect_material_expressions(node, "Foam", light, "Foam")
    sky = expr(unreal.MaterialExpressionSkyLightEnvMapSample, -600, -500)
    mel.connect_material_expressions(node, "Reflect", sky, "Direction")
    mel.connect_material_expressions(node, "Rough", sky, "Roughness")
    mel.connect_material_expressions(sky, "", light, "Sky")
    sun = expr(unreal.MaterialExpressionSkyAtmosphereLightIlluminance, -600, -400)
    sun.set_editor_property("light_index", 0)
    if not mel.connect_material_expressions(color3((0.0, 0.0, 100.0), -800, -400), "", sun, "World Position"):
        raise RuntimeError("M_River: entradas do nó do Sol: %s" % mel.get_material_expression_input_names(sun))
    mel.connect_material_expressions(sun, "", light, "SunIlluminance")
    sun_direction = expr(unreal.MaterialExpressionVectorParameter, -600, -300)
    sun_direction.set_editor_property("parameter_name", "SunDirection")
    sun_direction.set_editor_property("default_value", unreal.LinearColor(-0.41, -0.71, 0.57, 0.0))
    mel.connect_material_expressions(sun_direction, "", light, "SunDirection")
    mel.connect_material_property(light, "", MP.MP_EMISSIVE_COLOR)
    mel.recompile_material(m)
    eal.save_asset(path, only_if_is_dirty=False)
    log("M_River salvo em", path)


# As sombras das nuvens, no material do chão (CLOUD_HLSL, ligado em ground_material): o desenho é o ruído das manchas
# (T_Chao_Ruido) em duas escalas, levado pelo vento; Coverage (de 0 a 1, a nebulosidade do dia) decide quanto dele vira
# nuvem, e CloudDarkness, quanto a sombra escurece (o jogo a zera com o céu fechado, quando não há Sol direto para fazer
# sombra). A primeira versão era uma função de luz no Sol, que escurecia também as árvores, mas custava 4,7 ms de GPU
# a 400 m. Parâmetros, do jogo: Coverage, CloudDarkness, WindX e WindY (m/s) e CloudTime (s).
CLOUD_SCALES = (2300.0, 900.0)   # m de cada leitura do ruído
CLOUD_HLSL = r"""
float2 P = Pos.xy * 0.01;
float2 Drift = float2(WindX, WindY) * Time;
float A = Noise.SampleLevel(NoiseSampler, (P - Drift) / %(big)s, 0).r;
float B = Noise.SampleLevel(NoiseSampler, (P - 1.3 * Drift) / %(small)s + 0.37, 0).g;
float Density = 0.65 * A + 0.35 * B;
// A nebulosidade abaixo de 0,15 é o céu limpo; acima, o limiar desce com ela, e a borda da nuvem é suave.
float Cover = saturate((Coverage - 0.15) / 0.85);
float Cloud = smoothstep(1.0 - Cover - 0.08, 1.0 - Cover + 0.08, Density);
return 1.0 - Darkness * Cloud;
"""


# A chuva (M_Rain): riscos em volta da câmera (ARainActor, um cubo esticado por gota, instanciado, numa caixa que desce
# com a chuva, inclinada pelo vento). Um material simples, sem iluminação e translúcido: quantas gotas aparecem é o ator
# que decide. As versões anteriores escolhiam as gotas no material, pelo sorteio de cada instância (PerInstanceRandom e
# depois PerInstanceCustomData), mas o nó não compilava neste material ("missing input"), e a Unreal trocava a chuva
# pelo material padrão: barras cinza e opacas.
RAIN_HLSL = r"""
// Um risco de chuva: o cubo de 1 m da Unreal (de -50 a +50 cm na instância) esticado ao longo da queda. A opacidade
// some nas duas pontas, e o risco fica um borrão curto, e não uma barra de pontas retas que parece contínua. Nos
// primeiros metros da câmera, a gota some: de tão perto, ela virava uma barra que cortava a tela. Ao fundo, ela
// esmaece (a cada FarHalf, 60 m de perto, a opacidade cai pela metade), e a chuva ganha profundidade: perto, gotas nítidas; longe, um
// véu. Fade (do ARainActor) apaga tudo ao afastar o zoom.
float T = abs(PixelLocal.z) / 50.0;
float Near = saturate((Depth - NearFade) / (2.0 * NearFade));
float Far = exp2(-Depth / FarHalf);
// Só as gotas cuja ordem fica abaixo da intensidade (Shown, do ARainActor) aparecem: as gotas nunca são refeitas.
float Visible = Order < Shown ? 1.0 : 0.0;
return Strength * Fade * Visible * saturate(1.0 - T * T) * Near * Far;
"""


def rain_material():
    m, path = fresh_material("M_Rain")
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("used_with_instanced_static_meshes", True)
    # O anti-serrilhado temporal (TSR) não sabia que os riscos se movem e os misturava aos quadros anteriores: em
    # movimento, eles saíam apagados e borrados. Com a velocidade do translúcido e o "responsive AA", ficam nítidos.
    m.set_editor_property("enable_responsive_aa", True)
    m.set_editor_property("output_translucent_velocity", True)
    color = mel.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -700, -100)
    # A gota tem o mesmo brilho na tela em qualquer luz: um cinza azulado claro (ela reflete o céu), dividido pela
    # exposição da câmera. Com um tom fixo, a exposição automática decidia: com 0,55 e 0,05, os riscos saíam brancos
    # num dia; com 0,006, escuros sobre a plataforma no outro.
    color.set_editor_property("constant", unreal.LinearColor(0.34, 0.45, 0.66, 1.0))
    eye = mel.create_material_expression(m, unreal.MaterialExpressionEyeAdaptation, -700, 0)
    emissive = mel.create_material_expression(m, unreal.MaterialExpressionDivide, -550, 0)
    mel.connect_material_expressions(color, "", emissive, "A")
    mel.connect_material_expressions(eye, "", emissive, "B")
    # O brilho de cada gota (PerInstanceCustomData 0, do ARainActor): umas pegam mais luz que outras.
    brightness = mel.create_material_expression(m, unreal.MaterialExpressionPerInstanceCustomData, -700, 100)
    brightness.set_editor_property("data_index", 0)
    lit = mel.create_material_expression(m, unreal.MaterialExpressionMultiply, -400, 0)
    mel.connect_material_expressions(emissive, "", lit, "A")
    mel.connect_material_expressions(brightness, "", lit, "B")
    mel.connect_material_property(lit, "", MP.MP_EMISSIVE_COLOR)
    node = mel.create_material_expression(m, unreal.MaterialExpressionCustom, -400, 200)
    node.set_editor_property("code", RAIN_HLSL)
    node.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    node.set_editor_property("description", "Rain")
    inputs = []
    for name in ("PixelLocal", "Strength", "Depth", "NearFade", "Fade", "Order", "Shown", "FarHalf"):
        item = unreal.CustomInput()
        item.set_editor_property("input_name", name)
        inputs.append(item)
    node.set_editor_property("inputs", inputs)
    mel.connect_material_expressions(mel.create_material_expression(m, unreal.MaterialExpressionLocalPosition, -700, 150), "", node, "PixelLocal")
    strength = mel.create_material_expression(m, unreal.MaterialExpressionConstant, -700, 300)
    strength.set_editor_property("r", 0.55)
    mel.connect_material_expressions(strength, "", node, "Strength")
    mel.connect_material_expressions(mel.create_material_expression(m, unreal.MaterialExpressionPixelDepth, -700, 400), "", node, "Depth")
    near = mel.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -700, 500)
    near.set_editor_property("parameter_name", "NearFade")
    near.set_editor_property("default_value", 700.0)
    mel.connect_material_expressions(near, "", node, "NearFade")
    fade = mel.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -700, 600)
    fade.set_editor_property("parameter_name", "Fade")
    fade.set_editor_property("default_value", 1.0)
    mel.connect_material_expressions(fade, "", node, "Fade")
    order = mel.create_material_expression(m, unreal.MaterialExpressionPerInstanceCustomData, -700, 700)
    order.set_editor_property("data_index", 1)
    mel.connect_material_expressions(order, "", node, "Order")
    shown = mel.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -700, 800)
    shown.set_editor_property("parameter_name", "Shown")
    shown.set_editor_property("default_value", 0.0)
    mel.connect_material_expressions(shown, "", node, "Shown")
    far = mel.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -700, 900)
    far.set_editor_property("parameter_name", "FarHalf")
    far.set_editor_property("default_value", 6000.0)
    mel.connect_material_expressions(far, "", node, "FarHalf")
    mel.connect_material_property(node, "", MP.MP_OPACITY)
    mel.recompile_material(m)
    eal.save_asset(path, only_if_is_dirty=False)
    log("M_Rain salvo em", path)


# Os respingos da chuva (M_RainSplash): quadrados de 1 m deitados no chão (ARainActor), cada um com três números por
# instância: o instante no ciclo, o período (s) e uma semente. A cada ciclo, o respingo nasce num ponto sorteado do
# quadrado: um pingo claro que estoura e um anel que se abre e some. O relógio (RainTime) vem do ator, e não do nó
# Time: nos vídeos, o tempo do jogo anda em passos fixos.
RAIN_SPLASH_HLSL = r"""
float2 P = PixelLocal.xy / 50.0;
float T = RainTime / max(Period, 0.1) + Phase;
float Cycle = floor(T);
float F = frac(T);
float3 H = frac(float3(Cycle, Seed, Cycle + Seed) * float3(0.1031, 0.1030, 0.0973));
H += dot(H, H.yzx + 33.33);
float2 Center = (frac(float2((H.x + H.y) * H.z, (H.x + H.z) * H.y)) - 0.5);
float D = length(P - Center);
// O respingo vive o primeiro terço do ciclo; o resto é a espera até o próximo.
float Life = saturate(F / 0.33);
float Alive = F < 0.33 ? 1.0 : 0.0;
float Radius = 0.06 + 0.42 * Life;
float Ring = exp(-pow((D - Radius) / 0.05, 2.0)) * (1.0 - Life) * (1.0 - Life);
float Pop = exp(-pow(D / 0.07, 2.0)) * saturate(1.0 - Life * 3.0);
// De perto, o respingo é nítido; a partir de 25 m, ele esmaece, e some a uns 70 m: um anel de 25 cm não se vê de longe.
float Far = 1.0 - smoothstep(2500.0, 7000.0, Depth);
float Visible = Order < Shown ? 1.0 : 0.0;
return Strength * Fade * Visible * Far * Alive * saturate(0.8 * Ring + Pop);
"""


def rain_splash_material():
    m, path = fresh_material("M_RainSplash")
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("used_with_instanced_static_meshes", True)
    m.set_editor_property("enable_responsive_aa", True)

    def expr(cls, x, y):
        return mel.create_material_expression(m, cls, x, y)

    # A mesma cor das gotas, um pouco mais clara, dividida pela exposição da câmera (veja M_Rain).
    color = expr(unreal.MaterialExpressionConstant3Vector, -700, -100)
    color.set_editor_property("constant", unreal.LinearColor(0.45, 0.55, 0.72, 1.0))
    emissive = expr(unreal.MaterialExpressionDivide, -400, 0)
    mel.connect_material_expressions(color, "", emissive, "A")
    mel.connect_material_expressions(expr(unreal.MaterialExpressionEyeAdaptation, -700, 0), "", emissive, "B")
    mel.connect_material_property(emissive, "", MP.MP_EMISSIVE_COLOR)

    node = expr(unreal.MaterialExpressionCustom, -400, 200)
    node.set_editor_property("code", RAIN_SPLASH_HLSL)
    node.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    node.set_editor_property("description", "RainSplash")
    names = ("PixelLocal", "RainTime", "Phase", "Period", "Seed", "Strength", "Depth", "Fade", "Order", "Shown")
    inputs = []
    for name in names:
        item = unreal.CustomInput()
        item.set_editor_property("input_name", name)
        inputs.append(item)
    node.set_editor_property("inputs", inputs)
    mel.connect_material_expressions(expr(unreal.MaterialExpressionLocalPosition, -900, 100), "", node, "PixelLocal")
    time = expr(unreal.MaterialExpressionScalarParameter, -900, 200)
    time.set_editor_property("parameter_name", "RainTime")
    mel.connect_material_expressions(time, "", node, "RainTime")
    for index, name in enumerate(("Phase", "Period", "Seed", "Order")):
        data = expr(unreal.MaterialExpressionPerInstanceCustomData, -900, 300 + 100 * index)
        data.set_editor_property("data_index", index)
        mel.connect_material_expressions(data, "", node, name)
    strength = expr(unreal.MaterialExpressionConstant, -900, 600)
    strength.set_editor_property("r", 0.9)
    mel.connect_material_expressions(strength, "", node, "Strength")
    mel.connect_material_expressions(expr(unreal.MaterialExpressionPixelDepth, -900, 700), "", node, "Depth")
    fade = expr(unreal.MaterialExpressionScalarParameter, -900, 800)
    fade.set_editor_property("parameter_name", "Fade")
    fade.set_editor_property("default_value", 1.0)
    mel.connect_material_expressions(fade, "", node, "Fade")
    shown = expr(unreal.MaterialExpressionScalarParameter, -900, 900)
    shown.set_editor_property("parameter_name", "Shown")
    shown.set_editor_property("default_value", 0.0)
    mel.connect_material_expressions(shown, "", node, "Shown")
    mel.connect_material_property(node, "", MP.MP_OPACITY)
    mel.recompile_material(m)
    eal.save_asset(path, only_if_is_dirty=False)
    log("M_RainSplash salvo em", path)


try:
    plume_material()
    smoke_material()
    ground_material()
    horizon_materials()
    sea_material()
    river_material()
    rain_material()
    rain_splash_material()
    log("EFEITOS: OK")
except Exception:
    log(traceback.format_exc())
    log("EFEITOS: FALHOU")
