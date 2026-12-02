"""Cria os materiais de efeito que o código usa: hoje, o M_Plume da pluma dos motores.

Roda dentro do editor completo, sem janela, por -ExecutePythonScript (veja Tools/Effects/build.sh). O grafo
é refeito a cada execução, então mudar o material é mudar este script e rodar de novo. A última linha é
"EFEITOS: OK" ou "EFEITOS: FALHOU".

M_Plume é aditivo e sem iluminação, para ser usado nas formas básicas da engine (/Engine/BasicShapes/Cone):
    brilho = Color × Intensity × perfil ao longo do comprimento × borda suave
- perfil: 1 na ponta do bocal e 0 na outra ponta, pela altura local da malha (o cone tem z de −50 a 50 cm).
  NozzleSide = +1 quando a ponta do bocal fica em z = +50, −1 quando fica em z = −50; Falloff afina a queda.
- borda suave: 1 − Fresnel, para a pluma não ter contorno duro.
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


try:
    plume_material()
    log("EFEITOS: OK")
except Exception:
    log(traceback.format_exc())
    log("EFEITOS: FALHOU")
