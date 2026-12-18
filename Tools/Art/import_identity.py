"""Prepara a identidade visual na Unreal, em /Game/Identity: a textura do fundo com o nome do jogo, a fonte de mídia do vídeo de abertura e os materiais de
holograma do globo. Não liga nada: o vídeo não toca sozinho e o globo não está em nenhum mapa. Veja a seção Identidade visual do contrato.

Roda no editor sem janela, por Tools/Art/identity.sh. Refaz tudo a cada execução. A última linha é "IDENTIDADE: OK" ou "IDENTIDADE: FALHOU".
"""

import sys
import traceback
from pathlib import Path

import unreal

ART = Path(__file__).resolve().parent
sys.path.insert(0, str(ART))
import identity_params as P  # noqa: E402

ROOT = ART.parents[1]
mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
MP = unreal.MaterialProperty
errors = []


def log(*args):
    unreal.log_warning(" ".join(str(a) for a in args))


def check(ok, what):
    log(("  ok    " if ok else "  ERRO  ") + what)
    if not ok:
        errors.append(what)


def backdrop():
    task = unreal.AssetImportTask()
    task.filename = str(ROOT / "Art" / "Identidade" / P.BACKDROP)
    task.destination_path = P.FOLDER
    task.destination_name = "T_OV_Fundo"
    task.replace_existing = True
    task.automated = True
    task.save = False
    tools.import_asset_tasks([task])
    t = unreal.load_asset(f"{P.FOLDER}/T_OV_Fundo")
    t.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)       # interface: sem mipmaps nem streaming
    t.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_EDITOR_ICON)
    t.set_editor_property("srgb", True)
    t.set_editor_property("never_stream", True)
    return t


def media_source():
    src = existing_or_new("MS_OV_Intro", unreal.FileMediaSource, unreal.FileMediaSourceFactoryNew())
    src.set_editor_property("file_path", "./" + P.VIDEO)        # relativo a Content/, para valer também no jogo empacotado
    return src


def existing_or_new(name, cls, factory):
    """O asset que já existe, ou um novo: apagar e recriar na mesma sessão falha (a Unreal ainda guarda o pacote)."""
    path = f"{P.FOLDER}/{name}"
    if eal.does_asset_exist(path):
        return unreal.load_asset(path)
    return tools.create_asset(name, P.FOLDER, cls, factory)


def fresh_material(name):
    m = existing_or_new(name, unreal.Material, unreal.MaterialFactoryNew())
    mel.delete_all_material_expressions(m)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("used_with_nanite", True)
    return m


def glow_material():
    """Emissão chapada: Color × Strength. Serve aos pixels e às órbitas."""
    m = fresh_material("M_OV_Glow")
    color = mel.create_material_expression(m, unreal.MaterialExpressionVectorParameter, -400, 0)
    color.set_editor_property("parameter_name", "Color")
    strength = mel.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -400, 200)
    strength.set_editor_property("parameter_name", "Strength")
    strength.set_editor_property("default_value", 2.0)
    mul = mel.create_material_expression(m, unreal.MaterialExpressionMultiply, -150, 80)
    mel.connect_material_expressions(color, "", mul, "A")
    mel.connect_material_expressions(strength, "", mul, "B")
    mel.connect_material_property(mul, "", MP.MP_EMISSIVE_COLOR)
    mel.recompile_material(m)
    return m


def ocean_material():
    """O oceano do globo: a rampa de cor sobre a borda, como no Blender (Layer Weight → Color Ramp). Com nós comuns: um nó de código (Custom)
    perdia a ligação das entradas na criação por script e não compilava."""
    m = fresh_material("M_OV_Ocean")

    def node(cls, x, y, **props):
        e = mel.create_material_expression(m, cls, x, y)
        for k, v in props.items():
            e.set_editor_property(k, v)
        return e

    def link(a, b, pin, a_out=""):
        ok = mel.connect_material_expressions(a, a_out, b, pin)
        check(ok, f"M_OV_Ocean: ligação {a.get_name()} -> {b.get_name()}.{pin or 'saída'}")

    dot = node(unreal.MaterialExpressionDotProduct, -1400, 0)
    link(node(unreal.MaterialExpressionVertexNormalWS, -1600, -60), dot, "A")
    link(node(unreal.MaterialExpressionCameraVectorWS, -1600, 60), dot, "B")
    ab = node(unreal.MaterialExpressionAbs, -1250, 0)
    link(dot, ab, "")
    edge = node(unreal.MaterialExpressionOneMinus, -1100, 0)          # 0 no centro, 1 na borda
    link(ab, edge, "")
    ramp = P.OCEAN_RAMP
    color = node(unreal.MaterialExpressionConstant3Vector, -900, -300, constant=unreal.LinearColor(*ramp[0][1], 1.0))
    for k in range(1, len(ramp)):       # um trecho por vez: lerp(cor, próxima, saturate((borda − início) / largura))
        (p0, _), (p1, c1) = ramp[k - 1], ramp[k]
        x = -900 + k * 160
        sub = node(unreal.MaterialExpressionSubtract, x, 200, const_b=p0)
        link(edge, sub, "A")
        div = node(unreal.MaterialExpressionDivide, x, 280, const_b=max(p1 - p0, 1e-4))
        link(sub, div, "A")
        sat = node(unreal.MaterialExpressionSaturate, x, 360)
        link(div, sat, "")
        nxt = node(unreal.MaterialExpressionConstant3Vector, x, -200, constant=unreal.LinearColor(*c1, 1.0))
        lerp = node(unreal.MaterialExpressionLinearInterpolate, x + 60, -60)
        link(color, lerp, "A")
        link(nxt, lerp, "B")
        link(sat, lerp, "Alpha")
        color = lerp
    strength = node(unreal.MaterialExpressionScalarParameter, -100, 200, parameter_name="Strength", default_value=P.OCEAN_STRENGTH)
    out = node(unreal.MaterialExpressionMultiply, 0, 0)
    link(color, out, "A")
    link(strength, out, "B")
    mel.connect_material_property(out, "", MP.MP_EMISSIVE_COLOR)
    mel.recompile_material(m)
    return m


def instance(name, parent, color=None, strength=None):
    mi = existing_or_new(name, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, parent)
    if color is not None:
        mel.set_material_instance_vector_parameter_value(mi, "Color", unreal.LinearColor(*color, 1.0))
    if strength is not None:
        mel.set_material_instance_scalar_parameter_value(mi, "Strength", strength)
    return mi


def main():
    log("Identidade visual")
    tex = backdrop()
    check(tex.blueprint_get_size_x() == 1672 and tex.blueprint_get_size_y() == 941, f"T_OV_Fundo com 1672 × 941 ({tex.blueprint_get_size_x()} × {tex.blueprint_get_size_y()})")
    src = media_source()
    video = ROOT / "Content" / P.VIDEO
    check(video.is_file(), f"o vídeo em Content/{P.VIDEO}")
    check(src.get_editor_property("file_path").endswith(P.VIDEO), f"MS_OV_Intro aponta para {src.get_editor_property('file_path')}")
    glow, ocean = glow_material(), ocean_material()
    for m in (glow, ocean):             # só um sinal de que o grafo existe: um material que não compila ainda conta instruções. O erro de compilação
                                        # é pego pelo identity.sh, no registro ("Failed to compile")
        st = mel.get_statistics(m)
        n = st.get_editor_property("num_pixel_shader_instructions")
        check(n > 0, f"{m.get_name()} compilado ({n} instruções no pixel shader)")
    made = [instance(n, glow, c, s) for n, (c, s) in P.GLOW.items()] + [instance("MI_OV_Ocean", ocean, None, P.OCEAN_STRENGTH)]
    names = {m.get_name() for m in made}
    for key, want in P.SLOTS.items():
        mesh = unreal.load_asset(P.GLOBE_MESH if key == "Globe" else P.ORBIT_MESHES[key])
        check(mesh is not None, f"o mesh de {key} existe")
        if mesh is None:
            continue
        slots = [str(s.material_slot_name) for s in mesh.get_editor_property("static_materials")]
        for slot in (want if isinstance(want, dict) else {}):
            check(slot in slots, f"{mesh.get_name()} tem o slot {slot} ({slots})")
        for mi in (want.values() if isinstance(want, dict) else [want]):
            check(mi in names, f"{mi} criado")
    if errors:
        log(f"{len(errors)} erro(s); nada foi salvo.")
        log("IDENTIDADE: FALHOU")
        return
    for path in [f"{P.FOLDER}/{n}" for n in ("T_OV_Fundo", "MS_OV_Intro", "M_OV_Glow", "M_OV_Ocean", *names)]:
        eal.save_asset(path, only_if_is_dirty=False)
    log("IDENTIDADE: OK")


try:
    main()
except Exception:
    log(traceback.format_exc())
    log("IDENTIDADE: FALHOU")
finally:
    unreal.SystemLibrary.quit_editor()
