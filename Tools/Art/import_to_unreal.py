"""Importa os FBX de Intermediate/Art/ para Content/Vehicles/, Content/Sites/ e Content/Buildings/, aplica o contrato e
verifica as medidas.

Roda dentro do editor completo, sem janela, por -ExecutePythonScript (veja Tools/Art/import.sh): no
commandlet -run=pythonscript o StaticMeshEditorSubsystem não existe. Só salva os assets se a verificação
passar. A última linha é "VERIFICACAO: OK" ou "VERIFICACAO: FALHOU", que o import.sh usa como
resultado, porque o commandlet de Python não devolve código de saída.

As medidas esperadas vêm de kestrel9_params.py, mirante1_params.py, launchpad_params.py,
hangar_params.py, factory_params.py, teststand_params.py, depot_params.py, mission_params.py, research_params.py, payload_params.py, tracking_params.py, admin_params.py, support_params.py, solar_params.py, wind_params.py, rocket_parts_params.py, carcara_params.py, tucano_params.py, albatroz_params.py, quero_params.py, colibri_params.py, gaviao_params.py, jaburu_params.py, guara_params.py, sucuri_params.py, jabuti_params.py, tatu_params.py, quero_lunar_params.py, caranguejeira_params.py, sauva_params.py, capivara_params.py, jacareacu_params.py, teiu_params.py, tamandua_params.py, arraia_params.py, runway_params.py e flora_params.py, as mesmas que os geradores do Blender usaram. A vegetação vai para
Content/Environment/<Bioma>/<Espécie>/, com o material M_Vegetation.
"""

import math
import os
import sys
import traceback
from pathlib import Path

import unreal


def print(*args):  # noqa: A001  o print do Python não aparece na saída do commandlet
    unreal.log_warning(" ".join(str(a) for a in args))

ART = Path(__file__).resolve().parent
sys.path.insert(0, str(ART))
import kestrel9_params as P  # noqa: E402
import mirante1_params as S  # noqa: E402
import launchpad_params as L  # noqa: E402
import launchpad_levels_params as LL  # noqa: E402
import flora_params as F  # noqa: E402
import hangar_params as HG  # noqa: E402
import factory_params as FC  # noqa: E402
import teststand_params as TS  # noqa: E402
import depot_params as DP  # noqa: E402
import mission_params as MC  # noqa: E402
import research_params as RD  # noqa: E402
import payload_params as PF  # noqa: E402
import tracking_params as TK  # noqa: E402
import admin_params as AD  # noqa: E402
import support_params as SP  # noqa: E402
import solar_params as SF  # noqa: E402
import wind_params as WF  # noqa: E402
import rocket_parts_params as RP  # noqa: E402
import carcara_params as CA  # noqa: E402
import tucano_params as TU  # noqa: E402
import albatroz_params as AB  # noqa: E402
import quero_params as QQ  # noqa: E402
import colibri_params as CB  # noqa: E402
import gaviao_params as GV  # noqa: E402
import jaburu_params as JB  # noqa: E402
import guara_params as GU  # noqa: E402
import sucuri_params as SU  # noqa: E402
import jabuti_params as JT  # noqa: E402
import tatu_params as TT  # noqa: E402
import quero_lunar_params as QL  # noqa: E402
import caranguejeira_params as CJ  # noqa: E402
import sauva_params as SV  # noqa: E402
import capivara_params as CV  # noqa: E402
import jacareacu_params as JA  # noqa: E402
import teiu_params as TE  # noqa: E402
import tamandua_params as TM  # noqa: E402
import arraia_params as AR  # noqa: E402
import runway_params as RW  # noqa: E402

ROOT = ART.parents[1]
FBX_DIR = ROOT / "Intermediate" / "Art"
ROCKET_SLOTS = ("Body", "Livery", "Metal", "Nozzle", "Dark")
SATELLITE_SLOTS = ROCKET_SLOTS + ("Foil", "Solar")
BUILDING_SLOTS = ("Body", "Livery", "Livery2", "Accent", "Metal", "Dark", "Concrete", "Glass")  # construções
GLOSS = ("GlossWhite", "GlossBlack", "GlossSilver", "GlossRed", "GlossBlue", "GlossGreen", "GlossYellow")   # pintura dos carros e dos foguetes
GROUND = ("Oak", "Regolith")   # madeira envernizada e o solo do pátio de Marte
FOAM = ("Foam",)               # a espuma laranja dos tanques de hidrogênio
PAD_SLOTS = BUILDING_SLOTS + GLOSS + ("SootLight", "Soot", "SootHeavy", "Lamp", "LightPanel", "Nozzle", "Solar", "Screen", "ScreenLine", "ScreenWarm", "Oak", "Wood")
SLOTS = SATELLITE_SLOTS + ("Concrete", "SootLight", "Soot", "SootHeavy", "Lamp", "Livery2", "Accent", "Glass", "Screen", "ScreenLine", "ScreenWarm", "LightPanel", *GLOSS, *GROUND, *FOAM)
FLORA_SLOTS = ("Bark", "Leaf", "Fruit", "Cloth")  # dois lados, M_Vegetation (Cloth: o tecido da biruta)
PROP_SLOTS = ("Stone", "Wood", "Wire", "Precast", "Ceramic", "Paint", "Lens", "Sign", "SignYellow")  # bioma Comum: um lado só, M_EnvSurface
ENV_SLOTS = FLORA_SLOTS + PROP_SLOTS
CHUTE_SLOTS = ("ChuteWhite", "ChuteLivery", "ChuteAccent", "ChuteLine")   # o tecido dos paraquedas da Arraia, no material que os abre (M_ParachuteCloth)
CHUTE_BELOW = {"SM_Arraia_Chute": 3.0, "SM_Arraia_ChutePilot": 0.6}        # quanto o velame esticado passa do cheio, em metros para −Z
TOL = 1.0  # cm
CM = 100.0

KESTREL = "/Game/Vehicles/Kestrel9"
ENGINES = "/Game/Vehicles/Engines"
MATERIALS = "/Game/Vehicles/Materials"
SATELLITE = "/Game/Vehicles/Satellites/Mirante1"
LAUNCHPAD = "/Game/Sites/LaunchPad"
HANGAR = "/Game/Buildings/IntegrationHangar"
FACTORY = "/Game/Buildings/Factory"
TESTSTAND = "/Game/Buildings/TestStand"
DEPOT = "/Game/Buildings/PropellantDepot"
MISSION = "/Game/Buildings/MissionControl"
RESEARCH = "/Game/Buildings/ResearchCenter"
PAYLOAD = "/Game/Buildings/PayloadFacility"
TRACKING = "/Game/Buildings/TrackingStation"
ADMIN = "/Game/Buildings/Administration"
SUPPORT = "/Game/Buildings/Support"
SOLAR = "/Game/Buildings/SolarFarm"
WIND = "/Game/Buildings/WindFarm"
PARTS = "/Game/Vehicles/Parts"
SHIPS = "/Game/Vehicles/Ships"
ASSETS = {
    "SM_Kestrel9_Stage1": KESTREL,
    "SM_Kestrel9_Stage2": KESTREL,
    "SM_Kestrel9_Fairing_A": KESTREL,
    "SM_Kestrel9_Fairing_B": KESTREL,
    "SM_Harrier1": ENGINES,
    "SM_Harrier1Vac": ENGINES,
    "SM_Mirante1_Bus": SATELLITE,
    "SM_Mirante1_SolarWing": SATELLITE,
    "SM_LaunchPad": LAUNCHPAD,
    "SM_LaunchPad_Arm": LAUNCHPAD,
    **{n: LAUNCHPAD for n in (LL.N1_ASSET, *LL.N1.pieces, LL.N3_ASSET, *LL.N3.pieces)},
    **{HG.asset(n): HANGAR for n in HG.LEVELS},
    **{FC.asset(n): FACTORY for n in FC.LEVELS},
    **{TS.asset(n): TESTSTAND for n in TS.LEVELS},
    **{DP.asset(n): DEPOT for n in DP.LEVELS},
    **{MC.asset(n): MISSION for n in MC.LEVELS},
    **{RD.asset(n): RESEARCH for n in RD.LEVELS},
    **{PF.asset(n): PAYLOAD for n in PF.LEVELS},
    **{TK.asset(n): TRACKING for n in TK.LEVELS},
    **{n: TRACKING for a in TK.ANTENNAS.values() for n in (a.mount, a.dish)},
    **{n: TRACKING for n in (TK.GLOBE_ASSET, *TK.ORBITS)},
    **{AD.asset(n): ADMIN for n in AD.LEVELS},
    AD.PLANETS_ASSET: ADMIN,
    **{SP.asset(n): SUPPORT for n in SP.LEVELS},
    **{n: SUPPORT for n in (SP.BARRIER_ASSET, *SP.VEHICLES)},
    **{SF.asset(n): SOLAR for n in SF.LEVELS},
    **{n: SOLAR for n in (*(t.asset for t in SF.TRACKERS.values()), SF.FLOWER_ASSET, *(f.asset for f in SF.FIELDS), SF.FENCE_ASSET)},
    **{WF.asset(n): WIND for n in WF.LEVELS},
    **{n: WIND for t in WF.TURBINES.values() for n in (t.tower, t.nacelle, t.rotor)},
    **{a: f"{PARTS}/{c.folder}" for c in RP.CLASSES.values() for a in (*(x for q in c.qualities for x in c.assets(q)), *c.adapters, *([c.link] if c.link else []))},
    **{a: f"{PARTS}/Carcara" for a in (*(x for v in CA.VERSIONS for x in v.assets), CA.COLLAR_ASSET)},
    **{a: f"{PARTS}/Tucano" for a in (*(x for v in TU.VERSIONS for x in v.assets), TU.LINK_ASSET)},
    TU.PAD_ASSET: LAUNCHPAD,
    TU.ARM_ASSET: LAUNCHPAD,
    **{AB.asset(n): f"{PARTS}/Albatroz" for n in AB.PIECES},
    **{QQ.asset(n): f"{PARTS}/QueroQuero" for n in QQ.PIECES},
    QQ.PAD: LAUNCHPAD,
    QQ.MAST: LAUNCHPAD,
    **{CB.asset(n): f"{PARTS}/Colibri" for n in CB.PIECES},
    CB.PAD: LAUNCHPAD,
    CB.MAST: LAUNCHPAD,
    CB.LANDING: "/Game/Sites/LandingPad",
    **{GV.asset(n): f"{PARTS}/Gaviao" for n in GV.PIECES},
    GV.PAD: LAUNCHPAD,
    GV.ARM: LAUNCHPAD,
    **{JB.asset(n): f"{PARTS}/Jaburu" for n in JB.PIECES},
    **{n: LAUNCHPAD for n in (JB.PAD, *JB.ARMS)},
    **{GU.asset(n): f"{PARTS}/Guara" for n in GU.PIECES},
    **{n: LAUNCHPAD for n in (GU.PAD, *GU.ARM_LENGTHS)},
    **{SU.asset(n): f"{PARTS}/Sucuri" for n in SU.PIECES},
    **{n: LAUNCHPAD for n in (SU.PAD, SU.ARM)},
    **{JT.asset(n): f"{SHIPS}/Jabuti" for n in JT.PIECES},
    **{TT.asset(n): f"{SHIPS}/Tatu" for n in TT.PIECES},
    **{QL.asset(n): f"{SHIPS}/QueroQueroLunar" for n in QL.PIECES},
    **{CJ.asset(n): f"{SHIPS}/Caranguejeira" for n in CJ.PIECES},
    **{CJ.stage_asset(n): f"{SHIPS}/LunarBrake" for n in CJ.STAGE_PIECES},
    **{SV.asset(n): f"{SHIPS}/Sauva" for n in SV.PIECES},
    **{CV.asset(n): f"{SHIPS}/Capivara" for n in CV.PIECES},
    **{JA.asset(n): f"{SHIPS}/JacareAcu" for n in JA.PIECES},
    **{TE.asset(n): f"{SHIPS}/Teiu" for n in TE.PIECES},
    **{TM.asset(n): f"{SHIPS}/Tamandua" for n in TM.PIECES},
    **{AR.asset(n): f"{SHIPS}/Arraia" for n in AR.PIECES},
    AR.CREW_ARM: LAUNCHPAD,
    RW.ASSET: "/Game/Buildings/Runway",
    RW.DOOR_ASSET: "/Game/Buildings/Runway",
    **{n: LAUNCHPAD for n in (AB.PAD, AB.ARM, AB.CREW, AB.CARRIAGE, *AB.CATCH.values())},
}
ENVIRONMENT = "/Game/Environment"
ENV_MATERIALS = f"{ENVIRONMENT}/Materials"
SPECIES_OF = {}  # nome do asset -> espécie
for _sp in F.SPECIES:
    for _v in _sp.variants:
        ASSETS[_v.name] = f"{ENVIRONMENT}/{_sp.biome}/{_sp.folder}"
        SPECIES_OF[_v.name] = _sp

# Valores iniciais das instâncias de material; o jogo troca por slot.
PAINT = {
    "Body": ((0.80, 0.81, 0.82), 0.0, 0.45),
    "Livery": ((0.02, 0.22, 0.30), 0.0, 0.40),
    "Metal": ((0.55, 0.56, 0.58), 1.0, 0.32),
    "Nozzle": ((0.30, 0.24, 0.20), 1.0, 0.50),
    "Dark": ((0.025, 0.025, 0.028), 0.0, 0.75),
    "Foil": ((0.85, 0.58, 0.22), 1.0, 0.28),
    "Solar": ((0.02, 0.035, 0.10), 0.6, 0.15),
    "Concrete": ((0.30, 0.29, 0.27), 0.0, 0.88),
    "SootLight": ((0.205, 0.197, 0.184), 0.0, 0.92),
    "Soot": ((0.125, 0.119, 0.111), 0.0, 0.94),
    "SootHeavy": ((0.058, 0.055, 0.052), 0.0, 0.95),
    "Lamp": ((0.60, 0.03, 0.02), 0.0, 0.30, (25.0, 1.2, 0.5)),  # o 4º valor é a emissão
    # construções: a segunda cor e o destaque da empresa (o Livery é a primária) e o vidro das janelas
    "Livery2": ((0.55, 0.57, 0.58), 0.0, 0.50),
    "Accent": ((0.85, 0.42, 0.04), 0.0, 0.45),
    "Glass": ((0.03, 0.05, 0.07), 0.0, 0.06),
    # telas e luminárias acesas: o 4º valor é a emissão, perto do brilho de uma parede branca ao Sol (10 lux no jogo)
    "Screen": ((0.01, 0.02, 0.04), 0.0, 0.20, (0.026, 0.11, 0.26)),
    "ScreenLine": ((0.02, 0.03, 0.04), 0.0, 0.20, (1.0, 2.3, 2.7)),
    "ScreenWarm": ((0.04, 0.02, 0.01), 0.0, 0.20, (3.0, 1.3, 0.25)),
    "LightPanel": ((0.80, 0.80, 0.78), 0.0, 0.50, (8.0, 7.5, 6.7)),
    "GlossWhite": ((0.80, 0.80, 0.79), 0.0, 0.10),
    "GlossBlack": ((0.012, 0.012, 0.014), 0.0, 0.08),
    "GlossSilver": ((0.42, 0.43, 0.45), 0.75, 0.22),
    "GlossRed": ((0.42, 0.012, 0.015), 0.0, 0.10),
    "GlossBlue": ((0.02, 0.06, 0.20), 0.2, 0.12),
    "GlossGreen": ((0.035, 0.115, 0.022), 0.0, 0.14),
    "GlossYellow": ((0.66, 0.40, 0.015), 0.0, 0.14),
    "Oak": ((0.33, 0.17, 0.07), 0.0, 0.42),
    "Regolith": ((0.34, 0.11, 0.045), 0.0, 0.95),
    "Foam": ((0.62, 0.20, 0.035), 0.0, 0.85),
    "ChuteWhite": ((0.78, 0.78, 0.76), 0.0, 0.75),
    "ChuteLivery": ((0.02, 0.22, 0.30), 0.0, 0.75),
    "ChuteAccent": ((0.85, 0.42, 0.04), 0.0, 0.75),
    "ChuteLine": ((0.70, 0.70, 0.67), 0.0, 0.80),
}

# Vegetação e Comum: (cor viva, cor seca, rugosidade[, metálico]); o canal R da cor de vértice mistura as duas.
FLORA_PAINT = {
    "Bark": ((0.20, 0.17, 0.13), (0.10, 0.08, 0.06), 0.90),
    "Leaf": ((0.10, 0.20, 0.035), (0.36, 0.27, 0.13), 0.60),
    "Fruit": ((0.24, 0.15, 0.07), (0.14, 0.09, 0.05), 0.70),
    "Stone": ((0.40, 0.36, 0.30), (0.20, 0.18, 0.15), 0.90),
    "Wood": ((0.40, 0.37, 0.33), (0.10, 0.08, 0.06), 0.88),
    "Wire": ((0.52, 0.52, 0.50), (0.24, 0.10, 0.04), 0.45, 1.0),
    "Precast": ((0.42, 0.41, 0.38), (0.17, 0.16, 0.14), 0.90),
    "Ceramic": ((0.24, 0.10, 0.05), (0.14, 0.07, 0.04), 0.18),
    "Paint": ((0.46, 0.47, 0.46), (0.22, 0.18, 0.13), 0.55),
    "Lens": ((0.07, 0.075, 0.08), (0.85, 0.86, 0.88), 0.08),
    "Sign": ((0.80, 0.80, 0.78), (0.62, 0.02, 0.03), 0.40),
    "SignYellow": ((0.80, 0.62, 0.0), (0.45, 0.33, 0.05), 0.40),
    "Cloth": ((0.85, 0.16, 0.02), (0.82, 0.82, 0.80), 0.80),
}

tools = unreal.AssetToolsHelpers.get_asset_tools()
eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary



# --- Importação -----------------------------------------------------------------------------------

def import_mesh(name, dest):
    task = unreal.AssetImportTask()
    task.filename = str(FBX_DIR / f"{name}.fbx")
    task.destination_path = dest
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = False

    ui = unreal.FbxImportUI()
    ui.import_mesh = True
    ui.import_as_skeletal = False
    ui.import_materials = False
    ui.import_textures = False
    ui.import_animations = False
    ui.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH
    data = ui.static_mesh_import_data
    data.combine_meshes = True
    data.auto_generate_collision = False
    data.generate_lightmap_u_vs = False
    data.remove_degenerates = False
    data.build_nanite = True
    data.import_uniform_scale = 1.0
    data.convert_scene = True
    data.force_front_x_axis = False
    data.convert_scene_unit = False
    data.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    # As cores de vértice levam dados para os materiais (a secura e a sombra das plantas, a variação dos painéis).
    # O padrão da Unreal as ignora, e então o material lê branco: com cor × (1 − G), a vegetação ficava preta.
    data.vertex_color_import_option = unreal.VertexColorImportOption.REPLACE
    task.options = ui

    # Ao substituir um asset que já existe, a Unreal reaproveita as opções guardadas nele e ignora as da tarefa:
    # foi assim que as cores de vértice continuaram de fora. Apagado antes, o asset nasce com as opções daqui.
    # Ninguém referencia as malhas (o código as acha pelo caminho), então apagar não quebra nada.
    if eal.does_asset_exist(f"{dest}/{name}"):
        eal.delete_asset(f"{dest}/{name}")
    tools.import_asset_tasks([task])
    mesh = unreal.load_asset(f"{dest}/{name}")
    if not isinstance(mesh, unreal.StaticMesh):
        raise RuntimeError(f"importação de {name} não gerou uma StaticMesh")
    return mesh


def surface_material():
    """Material mestre por parâmetro: cor, metal, rugosidade e emissão (para o bocal quente).

    Rugosidade = Roughness + VertexColor.R × PanelVariation: o gerador põe em R um valor aleatório por
    painel do casco (0 nas outras peças). O grafo é refeito a cada importação."""
    path = f"{MATERIALS}/M_VehicleSurface"
    if eal.does_asset_exist(path):
        m = unreal.load_asset(path)
        mel.delete_all_material_expressions(m)
    else:
        m = tools.create_asset("M_VehicleSurface", MATERIALS, unreal.Material, unreal.MaterialFactoryNew())
    MP = unreal.MaterialProperty

    def param(cls, name, value, x, y):
        e = mel.create_material_expression(m, cls, x, y)
        e.set_editor_property("parameter_name", name)
        e.set_editor_property("default_value", value)
        return e

    color = param(unreal.MaterialExpressionVectorParameter, "BaseColor", unreal.LinearColor(0.8, 0.8, 0.8, 1), -500, 0)
    mel.connect_material_property(color, "", MP.MP_BASE_COLOR)
    metallic = param(unreal.MaterialExpressionScalarParameter, "Metallic", 0.0, -500, 200)
    mel.connect_material_property(metallic, "", MP.MP_METALLIC)

    rough = param(unreal.MaterialExpressionScalarParameter, "Roughness", 0.5, -700, 300)
    variation = param(unreal.MaterialExpressionScalarParameter, "PanelVariation", 0.10, -700, 450)
    vc = mel.create_material_expression(m, unreal.MaterialExpressionVertexColor, -700, 550)
    mul = mel.create_material_expression(m, unreal.MaterialExpressionMultiply, -450, 450)
    add = mel.create_material_expression(m, unreal.MaterialExpressionAdd, -250, 350)
    mel.connect_material_expressions(vc, "R", mul, "A")
    mel.connect_material_expressions(variation, "", mul, "B")
    mel.connect_material_expressions(rough, "", add, "A")
    mel.connect_material_expressions(mul, "", add, "B")
    mel.connect_material_property(add, "", MP.MP_ROUGHNESS)

    emissive = param(unreal.MaterialExpressionVectorParameter, "Emissive", unreal.LinearColor(0, 0, 0, 1), -500, 700)
    mel.connect_material_property(emissive, "", MP.MP_EMISSIVE_COLOR)
    # Sem a usage flag, as malhas Nanite caem no material padrão no jogo e as instâncias são
    # recompiladas a cada abertura (pedido do código no passo 6).
    m.set_editor_property("used_with_nanite", True)
    mel.recompile_material(m)
    return m


CREATED = []

# A mesma conta de chute_motion.deform, em centímetros. A Unreal inverte o V dos mapas ao importar o FBX: por isso o 1 − V.
CHUTE_HLSL = """
float3 a = float3(A.x, 1 - A.y, C.x) * 100;
float3 b = float3(B.x, 1 - B.y, 1 - C.y) * 100;
float3 q;
if (Inflate < 0.5)
{
    q = P + lerp(a, b, smoothstep(0, 1, 2 * Inflate));
}
else
{
    float k = Inflate < 1 ? smoothstep(0, 1, 2 * Inflate - 1) : 1 + (Inflate - 1) * 2;
    q = P + b * (1 - k);
}
if (q.z < -Reach * 100)
{
    q = float3(0, 0, -Reach * 100);
}
return q - P;
"""

# Fora da forma cheia, a normal gravada não vale mais: ela sai da própria superfície. Nos dois casos ela olha para a câmera, porque o pano tem dois lados.
CHUTE_NORMAL_HLSL = """
float3 n = normalize(cross(ddx(W), ddy(W)));
n *= dot(n, V) < 0 ? -1 : 1;
float3 m = normalize(N);
m *= dot(m, V) < 0 ? -1 : 1;
return normalize(lerp(n, m, smoothstep(0.9, 1.0, Inflate)));
"""


def chute_material():
    """O tecido dos paraquedas da Arraia, que abre: `Inflate` (0 esticado, 0,5 meio aberto, 1 cheio) e `Reach` (até onde ele já saiu da bolsa, em metros;
    o que passa disso fica recolhido naquele ponto). As formas estão nos mapas UV1 a UV3 da malha. O código anima os dois números numa instância dinâmica."""
    path = f"{MATERIALS}/M_ParachuteCloth"
    new = not eal.does_asset_exist(path)
    if new:
        m = tools.create_asset("M_ParachuteCloth", MATERIALS, unreal.Material, unreal.MaterialFactoryNew())
    else:
        m = unreal.load_asset(path)
        mel.delete_all_material_expressions(m)
    if new or "SM_Arraia_" in os.environ.get("ART_ONLY", ""):
        CREATED.append(path)
    MP = unreal.MaterialProperty

    def expr(cls, x, y, **props):
        e = mel.create_material_expression(m, cls, x, y)
        for k, v in props.items():
            e.set_editor_property(k, v)
        return e

    def custom(code, inputs, x, y):
        node = expr(unreal.MaterialExpressionCustom, x, y, code=code, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3)
        items = []
        for name in inputs:
            item = unreal.CustomInput()
            item.set_editor_property("input_name", name)
            items.append(item)
        node.set_editor_property("inputs", items)
        for name, src in inputs.items():
            if not mel.connect_material_expressions(src, "", node, name):
                raise RuntimeError(f"M_ParachuteCloth: a entrada {name} não ligou")
        return node
    color = expr(unreal.MaterialExpressionVectorParameter, -500, 0, parameter_name="BaseColor", default_value=unreal.LinearColor(0.8, 0.8, 0.8, 1))
    mel.connect_material_property(color, "", MP.MP_BASE_COLOR)
    rough = expr(unreal.MaterialExpressionScalarParameter, -500, 200, parameter_name="Roughness", default_value=0.75)
    mel.connect_material_property(rough, "", MP.MP_ROUGHNESS)
    inflate = expr(unreal.MaterialExpressionScalarParameter, -1200, 700, parameter_name="Inflate", default_value=1.0)
    reach = expr(unreal.MaterialExpressionScalarParameter, -1200, 800, parameter_name="Reach", default_value=1000.0)
    uv = {n: expr(unreal.MaterialExpressionTextureCoordinate, -1200, 300 + 100 * k, coordinate_index=k + 1) for k, n in enumerate("ABC")}
    local = expr(unreal.MaterialExpressionPreSkinnedPosition, -1200, 600)
    shift = custom(CHUTE_HLSL, {"P": local, **uv, "Inflate": inflate, "Reach": reach}, -800, 500)
    world = expr(unreal.MaterialExpressionTransform, -500, 500, transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL,
                 transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    mel.connect_material_expressions(shift, "", world, "")
    mel.connect_material_property(world, "", MP.MP_WORLD_POSITION_OFFSET)
    normal = custom(CHUTE_NORMAL_HLSL, {"W": expr(unreal.MaterialExpressionWorldPosition, -1200, 1000), "N": expr(unreal.MaterialExpressionVertexNormalWS, -1200, 1100),
                                        "V": expr(unreal.MaterialExpressionCameraVectorWS, -1200, 1200), "Inflate": inflate}, -800, 1000)
    m.set_editor_property("tangent_space_normal", False)
    mel.connect_material_property(normal, "", MP.MP_NORMAL)
    m.set_editor_property("two_sided", True)
    mel.recompile_material(m)
    return m


def chute_mesh(mesh, below):
    """Os paraquedas mudam de forma no material: sem Nanite, com os mapas em precisão cheia (levam metros) e com o limite estendido até o velame esticado."""
    ns = mesh.get_editor_property("nanite_settings")
    ns.enabled = False
    mesh.set_editor_property("nanite_settings", ns)
    sme = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    bs = sme.get_lod_build_settings(mesh, 0)
    bs.set_editor_property("use_full_precision_u_vs", True)
    bs.set_editor_property("distance_field_resolution_scale", 0.0)      # o campo de distância é da forma cheia: com ele, o velame fazia duas sombras
    sme.set_lod_build_settings(mesh, 0, bs)
    mesh.set_editor_property("negative_bounds_extension", unreal.Vector(10.0, 10.0, below * CM))


def slot_material(slot, parent):
    name = f"MI_Vehicle{slot}"
    path = f"{MATERIALS}/{name}"
    if eal.does_asset_exist(path):
        return unreal.load_asset(path)
    mi = tools.create_asset(name, MATERIALS, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    CREATED.append(path)        # com ART_ONLY, só os materiais novos são salvos
    mel.set_material_instance_parent(mi, parent)
    color, metallic, roughness, *emissive = PAINT[slot]
    mel.set_material_instance_vector_parameter_value(mi, "BaseColor", unreal.LinearColor(*color, 1.0))
    mel.set_material_instance_scalar_parameter_value(mi, "Metallic", metallic)
    mel.set_material_instance_scalar_parameter_value(mi, "Roughness", roughness)
    if emissive:
        mel.set_material_instance_vector_parameter_value(mi, "Emissive", unreal.LinearColor(*emissive[0], 1.0))
    return mi


def vegetation_material(name="M_Vegetation", two_sided=True):
    """Material mestre da vegetação, de dois lados: folhas e folíolos são faces simples. Com
    name="M_EnvSurface" e two_sided=False, o mesmo grafo serve às pedras e aos objetos do bioma Comum,
    que são sólidos fechados.

    Cor = mistura(BaseColor, DryColor, VertexColor.R) × (1 − VertexColor.G)
          × (1 + (PerInstanceRandom − 0,5) × InstanceVariation):
    o gerador marca em R as folhas velhas e secas e em G o que fica na sombra (o fundo dos sulcos do cacto),
    e cada instância espalhada pelo terreno ganha um tom próprio. Sem vento por enquanto (o WPO é caro no Nanite e nas sombras virtuais)."""
    path = f"{ENV_MATERIALS}/{name}"
    if eal.does_asset_exist(path):
        m = unreal.load_asset(path)
        mel.delete_all_material_expressions(m)
    else:
        m = tools.create_asset(name, ENV_MATERIALS, unreal.Material, unreal.MaterialFactoryNew())
    MP = unreal.MaterialProperty

    def param(cls, name, value, x, y):
        e = mel.create_material_expression(m, cls, x, y)
        e.set_editor_property("parameter_name", name)
        e.set_editor_property("default_value", value)
        return e

    color = param(unreal.MaterialExpressionVectorParameter, "BaseColor", unreal.LinearColor(0.1, 0.2, 0.04, 1), -900, 0)
    dry = param(unreal.MaterialExpressionVectorParameter, "DryColor", unreal.LinearColor(0.36, 0.27, 0.13, 1), -900, 200)
    vc = mel.create_material_expression(m, unreal.MaterialExpressionVertexColor, -900, 400)
    mix = mel.create_material_expression(m, unreal.MaterialExpressionLinearInterpolate, -650, 150)
    mel.connect_material_expressions(color, "", mix, "A")
    mel.connect_material_expressions(dry, "", mix, "B")
    mel.connect_material_expressions(vc, "R", mix, "Alpha")

    rand = mel.create_material_expression(m, unreal.MaterialExpressionPerInstanceRandom, -900, 600)
    half = mel.create_material_expression(m, unreal.MaterialExpressionConstant, -900, 700)
    half.set_editor_property("r", 0.5)
    variation = param(unreal.MaterialExpressionScalarParameter, "InstanceVariation", 0.25, -900, 800)
    sub = mel.create_material_expression(m, unreal.MaterialExpressionSubtract, -700, 650)
    mel.connect_material_expressions(rand, "", sub, "A")
    mel.connect_material_expressions(half, "", sub, "B")
    scaled = mel.create_material_expression(m, unreal.MaterialExpressionMultiply, -550, 700)
    mel.connect_material_expressions(sub, "", scaled, "A")
    mel.connect_material_expressions(variation, "", scaled, "B")
    one = mel.create_material_expression(m, unreal.MaterialExpressionConstant, -550, 800)
    one.set_editor_property("r", 1.0)
    tint = mel.create_material_expression(m, unreal.MaterialExpressionAdd, -400, 700)
    mel.connect_material_expressions(one, "", tint, "A")
    mel.connect_material_expressions(scaled, "", tint, "B")
    shade = mel.create_material_expression(m, unreal.MaterialExpressionOneMinus, -650, 450)
    mel.connect_material_expressions(vc, "G", shade, "")
    shaded = mel.create_material_expression(m, unreal.MaterialExpressionMultiply, -450, 250)
    mel.connect_material_expressions(mix, "", shaded, "A")
    mel.connect_material_expressions(shade, "", shaded, "B")
    final = mel.create_material_expression(m, unreal.MaterialExpressionMultiply, -250, 200)
    mel.connect_material_expressions(shaded, "", final, "A")
    mel.connect_material_expressions(tint, "", final, "B")
    mel.connect_material_property(final, "", MP.MP_BASE_COLOR)

    rough = param(unreal.MaterialExpressionScalarParameter, "Roughness", 0.6, -500, 400)
    mel.connect_material_property(rough, "", MP.MP_ROUGHNESS)
    # metálico: 0 nas plantas e nas pedras, 1 no arame da cerca
    metallic = param(unreal.MaterialExpressionScalarParameter, "Metallic", 0.0, -500, 500)
    mel.connect_material_property(metallic, "", MP.MP_METALLIC)
    # o brilho especular: 0,5 (o padrão da Unreal) em quase tudo; menor nas folhas grandes e horizontais (a embaúba, o
    # leque do buriti), que com o Sol alto refletiam o céu e o Sol direto para a câmera da base e saíam esbranquiçadas
    specular = param(unreal.MaterialExpressionScalarParameter, "Specular", 0.5, -500, 600)
    mel.connect_material_property(specular, "", MP.MP_SPECULAR)
    m.set_editor_property("two_sided", two_sided)
    m.set_editor_property("used_with_nanite", True)
    m.set_editor_property("used_with_instanced_static_meshes", True)
    mel.recompile_material(m)
    return m


def flora_material(slot, parent):
    name = f"MI_Env{slot}"
    path = f"{ENV_MATERIALS}/{name}"
    if eal.does_asset_exist(path):
        return unreal.load_asset(path)
    mi = tools.create_asset(name, ENV_MATERIALS, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, parent)
    paint(mi, FLORA_PAINT[slot])
    return mi


def paint(mi, values):
    """(cor viva, cor seca, rugosidade[, metálico[, especular]]) nos parâmetros da instância."""
    color, dry, roughness, *extra = values
    mel.set_material_instance_vector_parameter_value(mi, "BaseColor", unreal.LinearColor(*color, 1.0))
    mel.set_material_instance_vector_parameter_value(mi, "DryColor", unreal.LinearColor(*dry, 1.0))
    mel.set_material_instance_scalar_parameter_value(mi, "Roughness", roughness)
    mel.set_material_instance_scalar_parameter_value(mi, "Metallic", extra[0] if extra else 0.0)
    mel.set_material_instance_scalar_parameter_value(mi, "Specular", extra[1] if len(extra) > 1 else 0.5)


def species_materials(sp, parents):
    """Instâncias próprias da espécie, MI_<Espécie>_<Slot>, na pasta dela, para os slots em que a
    espécie tem cor própria. Os outros slots ficam com as MI_Env<Slot>."""
    out = {}
    folder = f"{ENVIRONMENT}/{sp.biome}/{sp.folder}"
    for slot, values in sp.colors.items():
        name = f"MI_{sp.folder}_{slot}"
        path = f"{folder}/{name}"
        if eal.does_asset_exist(path):
            mi = unreal.load_asset(path)
        else:
            mi = tools.create_asset(name, folder, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
            mel.set_material_instance_parent(mi, parents[slot])
            CREATED.append(path)
        # as cores vêm sempre do flora_params.py: mudou lá, muda aqui na próxima importação
        paint(mi, values)
        out[slot] = mi
    return out


def variant_materials(sp, v, parents):
    """Instâncias próprias de uma variação, MI_<Variação>_<Slot> (sem o "SM_"), na pasta da espécie: os
    contêineres, um de cada cor. Têm prioridade sobre as da espécie."""
    out = {}
    folder = f"{ENVIRONMENT}/{sp.biome}/{sp.folder}"
    for slot, values in F.variant_colors(v).items():
        name = f"MI_{v.name[3:]}_{slot}"
        path = f"{folder}/{name}"
        if eal.does_asset_exist(path):
            mi = unreal.load_asset(path)
        else:
            mi = tools.create_asset(name, folder, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
            mel.set_material_instance_parent(mi, parents[slot])
            CREATED.append(path)
        paint(mi, values)
        out[slot] = mi
    return out


def apply_contract(mesh, materials):
    sme = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    sme.remove_collisions(mesh)
    sme.set_generate_lightmap_uv(mesh, False)
    # todos os materiais de uma vez: o set_material remonta a malha inteira a cada chamada, e um prédio de 27 slots levava mais de três minutos
    slots = list(mesh.get_editor_property("static_materials"))
    for sm in slots:
        if str(sm.material_slot_name) in materials:
            sm.set_editor_property("material_interface", materials[str(sm.material_slot_name)])
    mesh.set_editor_property("static_materials", slots)
    nanite = mesh.get_editor_property("nanite_settings")
    nanite.enabled = True
    if any(str(sm.material_slot_name) == "Leaf" for sm in mesh.get_editor_property("static_materials")):
        # folhagem fina: o Nanite preserva a área das faces ao simplificar de longe, em vez de a copa
        # desaparecer aos poucos. A 5.8 também oferece VOXELIZE, a técnica nova para folhagem; fica
        # para testar na M2.5, com medida de desempenho.
        nanite.shape_preservation = unreal.NaniteShapePreservation.PRESERVE_AREA
    mesh.set_editor_property("nanite_settings", nanite)  # dispara o rebuild da malha


# --- Verificação ----------------------------------------------------------------------------------

class Check:
    def __init__(self):
        self.errors = []

    def __call__(self, ok, msg):
        print(("  ok    " if ok else "  ERRO  ") + msg)
        if not ok:
            self.errors.append(msg)

    def near(self, value, want, msg, tol=TOL):
        self(abs(value - want) <= tol, f"{msg}: {value:.1f} (esperado {want:.1f} ± {tol:.0f})")


def bounds(mesh):
    box = mesh.get_bounding_box()
    return box.min, box.max


def socket_location(mesh, name):
    s = mesh.find_socket(name)
    return None if s is None else s.get_editor_property("relative_location")


def assembled_bounds(stage, engine, count):
    """Limites do estágio com o motor posto em cada socket Engine_NN."""
    lo, hi = bounds(stage)
    lo, hi = [lo.x, lo.y, lo.z], [hi.x, hi.y, hi.z]
    elo, ehi = bounds(engine)
    for i in range(count):
        p = socket_location(stage, f"Engine_{i:02d}")
        if p is None:
            continue
        for i, (a, b, c) in enumerate(zip((p.x, p.y, p.z), (elo.x, elo.y, elo.z), (ehi.x, ehi.y, ehi.z))):
            lo[i] = min(lo[i], a + b)
            hi[i] = max(hi[i], a + c)
    return lo, hi


def check_common(check, name, mesh, sockets, allowed=ROCKET_SLOTS, yaws=None, nanite=True, uvs=1):
    sme = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    print(name)
    slots = [str(s.material_slot_name) for s in mesh.get_editor_property("static_materials")]
    check(set(slots) <= set(allowed), f"slots {slots} só da lista do contrato")
    check(mesh.get_editor_property("nanite_settings").enabled == nanite, "Nanite ligado" if nanite else "Nanite desligado (o material muda a forma)")
    opt = mesh.get_editor_property("asset_import_data").get_editor_property("vertex_color_import_option")
    check(opt == unreal.VertexColorImportOption.REPLACE, f"cores de vértice importadas ({opt})")
    n = sme.get_simple_collision_count(mesh)
    check(n == 0, f"sem colisão simples ({n})")
    n = sme.get_num_uv_channels(mesh, 0)
    check(n == uvs, f"só UV0 ({n} canais)" if uvs == 1 else f"UV0 e as formas do velame ({n} canais, esperados {uvs})")
    missing = [s for s in sockets if mesh.find_socket(s) is None]
    check(not missing, f"sockets {sockets}" + (f", faltando {missing}" if missing else ""))
    # transformação de cada socket: escala 1 e +Z alinhado ao +Z da peça (só o yaw pode variar)
    for name_ in sockets:
        s = mesh.find_socket(name_)
        if s is None:
            continue
        sc = s.get_editor_property("relative_scale")
        r = s.get_editor_property("relative_rotation")
        want = (yaws or {}).get(name_, 0.0)
        dyaw = abs((r.yaw - want + 180) % 360 - 180)
        ok_scale = max(abs(sc.x - 1), abs(sc.y - 1), abs(sc.z - 1)) <= 1e-3
        ok_rot = abs(r.roll) <= 0.5 and abs(r.pitch) <= 0.5 and dyaw <= 0.5
        check(ok_scale and ok_rot, f"socket {name_}: escala ({sc.x:g}, {sc.y:g}, {sc.z:g}), "
              f"rotação (roll {r.roll:.1f}, pitch {r.pitch:.1f}, yaw {r.yaw:.1f}), esperado escala 1 e yaw {want:.0f}")


def check_round(check, lo, hi, radius_cm, what):
    """X e Y do diâmetro, aceitando só saliências pequenas para fora."""
    extra = P.MAX_PROTRUSION * CM
    for axis, value in (("−X", -lo[0]), ("+X", hi[0]), ("−Y", -lo[1]), ("+Y", hi[1])):
        check(radius_cm - TOL <= value <= radius_cm + extra,
              f"{what} {axis}: {value:.1f} cm (raio {radius_cm:.1f}, até +{extra:.0f} de saliência)")


def verify(m):
    check = Check()
    surface = unreal.load_asset(f"{MATERIALS}/M_VehicleSurface")
    print("M_VehicleSurface")
    check(surface.get_editor_property("used_with_nanite"), "usage flag Nanite ligada")
    R = P.RADIUS * CM
    s1, s2 = m["SM_Kestrel9_Stage1"], m["SM_Kestrel9_Stage2"]
    fa, fb = m["SM_Kestrel9_Fairing_A"], m["SM_Kestrel9_Fairing_B"]
    h1, hv = m["SM_Harrier1"], m["SM_Harrier1Vac"]

    slots = ROCKET_SLOTS + GLOSS + ("Livery2", "Accent", "Foil", "Glass")

    def hull_points(name, mesh, stage):
        """Os respiros e os jatos de manobra, no lugar do arquivo de medidas."""
        for sock, (want, _) in P.hull_sockets(stage).items():
            q = socket_location(mesh, sock)
            check(q is not None and math.dist((q.x, q.y, q.z), [c * CM for c in want]) <= TOL, f"{name}, socket {sock} no lugar")

    # estágio 1: com os 9 motores, do plano de saída dos bocais até o topo do interestágio
    hs = P.hull_sockets(1)
    check_common(check, "SM_Kestrel9_Stage1", s1, ["Top"] + [f"Engine_{i:02d}" for i in range(9)] + list(hs), slots, {k: v[1] for k, v in hs.items()})
    hull_points("estágio 1", s1, 1)
    lo, hi = assembled_bounds(s1, h1, P.STAGE1_ENGINE_COUNT)
    check_round(check, lo, hi, R, "estágio 1")
    check.near(lo[2], 0.0, "estágio 1 montado, z mínimo (saída dos bocais)")
    check.near(hi[2], P.STAGE1_LENGTH * CM, "estágio 1, z máximo")
    for i, (x, y) in enumerate(P.stage1_engine_positions()):
        p = socket_location(s1, f"Engine_{i:02d}")
        if p is not None:
            check(math.dist((p.x, p.y, p.z), (x * CM, y * CM, P.S1_GIMBAL_Z * CM)) <= TOL,
                  f"Engine_{i:02d} em ({p.x:.0f}, {p.y:.0f}, {p.z:.0f}), esperado ({x*CM:.0f}, {y*CM:.0f}, {P.S1_GIMBAL_Z*CM:.0f})")
    p = socket_location(s1, "Top")
    if p is not None:
        check.near(p.z, P.STAGE1_LENGTH * CM, "estágio 1, socket Top")

    # estágio 2: do plano de separação até a interface de carga; o bocal desce em z negativo
    hs = P.hull_sockets(2)
    check_common(check, "SM_Kestrel9_Stage2", s2, ["Top", "Engine_00", *hs], slots, {k: v[1] for k, v in hs.items()})
    hull_points("estágio 2", s2, 2)
    lo2, hi2 = bounds(s2)
    check_round(check, [lo2.x, lo2.y], [hi2.x, hi2.y], R, "estágio 2")
    check.near(lo2.z, 0.0, "estágio 2 sem motor, z mínimo")
    check.near(hi2.z, P.STAGE2_LENGTH * CM, "estágio 2, z máximo")
    p = socket_location(s2, "Top")
    if p is not None:
        check.near(p.z, P.STAGE2_LENGTH * CM, "estágio 2, socket Top")
    p = socket_location(s2, "Engine_00")
    if p is not None:
        check(math.dist((p.x, p.y, p.z), (0, 0, P.S2_GIMBAL_Z * CM)) <= TOL, "estágio 2, Engine_00 no eixo")

    # carenagem: cada metade do seu lado, e as duas juntas formam o cilindro com ogiva
    for name, mesh in (("SM_Kestrel9_Fairing_A", fa), ("SM_Kestrel9_Fairing_B", fb)):
        check_common(check, name, mesh, [], slots)
    alo, ahi = bounds(fa)
    blo, bhi = bounds(fb)
    check(alo.y >= -TOL, f"Fairing_A em +Y (y mínimo {alo.y:.1f})")
    check(bhi.y <= TOL, f"Fairing_B em −Y (y máximo {bhi.y:.1f})")
    lo = [min(alo.x, blo.x), min(alo.y, blo.y), min(alo.z, blo.z)]
    hi = [max(ahi.x, bhi.x), max(ahi.y, bhi.y), max(ahi.z, bhi.z)]
    rf = P.FAIRING_DIAMETER / 2 * CM
    check_round(check, lo, hi, rf, "carenagem montada")
    check.near(lo[2], 0.0, "carenagem, z mínimo")
    check.near(hi[2], P.FAIRING_LENGTH * CM, "carenagem, z máximo (ponta)")

    # motores
    for name, mesh, e in (("SM_Harrier1", h1, P.HARRIER1), ("SM_Harrier1Vac", hv, P.HARRIER1_VAC)):
        check_common(check, name, mesh, ["Exhaust"], slots)
        p = socket_location(mesh, "Exhaust")
        if p is not None:
            check(math.dist((p.x, p.y, p.z), (0, 0, e.exit_z * CM)) <= TOL, f"{name}, Exhaust no centro da saída")
        elo, _ = bounds(mesh)
        check.near(elo.z, e.exit_z * CM, f"{name}, z mínimo (saída do bocal)")
    elo, ehi = bounds(h1)
    check(max(-elo.x, ehi.y, -elo.y) * 2 <= 92 + TOL, "Harrier-1: bocal até 0,92 m de diâmetro")

    # bocal do motor de vácuo dentro do interestágio, com o estágio 2 empilhado
    vlo, vhi = bounds(hv)
    p = socket_location(s2, "Engine_00")
    if p is not None:
        exit_z = P.STAGE1_LENGTH * CM + p.z + vlo.z
        floor = (P.S1_INTERSTAGE_BOTTOM_Z + P.S1_TOP_DOME_RISE) * CM
        check(exit_z >= floor + 50 - TOL, f"bocal do Vac a {exit_z - floor:.0f} cm do domo no fundo do interestágio (mínimo 50)")
        inner = (P.RADIUS - P.S1_INTERSTAGE_WALL) * CM
        vr = max(-vlo.x, vhi.x, -vlo.y, vhi.y)
        check(vr < inner, f"bocal do Vac com raio {vr:.1f} cm, dentro da parede do interestágio ({inner:.1f})")

    verify_satellite(check, m["SM_Mirante1_Bus"], m["SM_Mirante1_SolarWing"])
    verify_launchpad(check, m["SM_LaunchPad"], m["SM_LaunchPad_Arm"])
    verify_pad_level(check, LL.N1_ASSET, LL.N1, m)
    verify_pad_level(check, LL.N3_ASSET, LL.N3, m)
    for n in HG.LEVELS:
        verify_building(check, n, m[HG.asset(n)], HG, "Bay_", (HG.top_z(n), HG.top_z(n)), PAD_SLOTS + ("Leaf", "Bark", "Wood", "Oak"))
    for n in FC.LEVELS:
        verify_building(check, n, m[FC.asset(n)], FC, FC.SOCKET_PREFIX, (FC.top_z(n), FC.top_z(n)), PAD_SLOTS + ("Leaf", "Bark", "Wood", "Oak"))
    for n in TS.LEVELS:
        verify_building(check, n, m[TS.asset(n)], TS, TS.SOCKET_PREFIX, (TS.top_z(n), TS.top_z(n)), PAD_SLOTS)
    for n in DP.LEVELS:
        verify_building(check, n, m[DP.asset(n)], DP, DP.SOCKET_PREFIX, (DP.top_z(n), DP.top_z(n)), BUILDING_SLOTS + ("Lamp", "Solar"))
    life = ("Lamp", "Solar", "Screen", "ScreenLine", "ScreenWarm", "LightPanel", "Leaf", "Bark", "Wood", *GLOSS)   # telas acesas, jardim e madeira
    for n in MC.LEVELS:
        verify_building(check, n, m[MC.asset(n)], MC, MC.SOCKET_PREFIX, (MC.top_z(n), MC.top_z(n)), BUILDING_SLOTS + life)
    for n in RD.LEVELS:         # no nível 1, as árvores passam do cata-vento
        verify_building(check, n, m[RD.asset(n)], RD, RD.SOCKET_PREFIX, (RD.top_z(n), RD.top_z(n) + (2.5 if n == 1 else 0.0)),
                        BUILDING_SLOTS + life + GROUND + ("Nozzle", "Foil", "Stone"))
    for n in PF.LEVELS:
        verify_building(check, n, m[PF.asset(n)], PF, PF.SOCKET_PREFIX, (PF.top_z(n), PF.top_z(n)), BUILDING_SLOTS + life + GROUND + ("Nozzle", "Foil"))
    for n in TK.LEVELS:
        verify_building(check, n, m[TK.asset(n)], TK, TK.SOCKET_PREFIX, (TK.top_z(n), TK.top_z(n)), BUILDING_SLOTS + life + GROUND)
    for a in TK.ANTENNAS.values():
        verify_antenna(check, a, m[a.mount], m[a.dish])
    screens = ("Screen", "ScreenLine", "ScreenWarm")
    for n, r in [(TK.GLOBE_ASSET, 1.0)] + [(k, v[0] + 0.045) for k, v in TK.ORBITS.items()]:     # pivô no centro, para girar no lugar
        check_common(check, n, m[n], [], screens)
        lo, hi = bounds(m[n])
        reach = TK.GLOBE[2] * r * CM
        check(max(-lo.x, hi.x, -lo.y, hi.y) <= reach + TOL and min(-lo.x, hi.x, -lo.y, hi.y) >= 0.9 * reach, f"{n} centrado no pivô (raio até {reach:.0f} cm)")
        check.near(lo.z + hi.z, 0.0, f"{n} centrado em Z")
    for n in AD.LEVELS:
        verify_building(check, n, m[AD.asset(n)], AD, AD.SOCKET_PREFIX, (AD.top_z(n), AD.top_z(n)), BUILDING_SLOTS + life + GROUND + ("Nozzle", "Foil"))
    check_common(check, AD.PLANETS_ASSET, m[AD.PLANETS_ASSET], [], BUILDING_SLOTS + life + GROUND)
    _, hi = bounds(m[AD.PLANETS_ASSET])
    check.near(hi.z, 0.0, f"{AD.PLANETS_ASSET}, z máximo (o ponto de fixação)")
    for n in SP.LEVELS:
        verify_building(check, n, m[SP.asset(n)], SP, SP.SOCKET_PREFIX, (SP.top_z(n), SP.top_z(n)), BUILDING_SLOTS + life + GROUND + ("Nozzle", "Stone"))
    check_common(check, SP.BARRIER_ASSET, m[SP.BARRIER_ASSET], [], BUILDING_SLOTS + life)
    _, hi = bounds(m[SP.BARRIER_ASSET])
    check.near(hi.y, SP.BARRIER_LENGTH * CM, f"{SP.BARRIER_ASSET}, comprimento em +Y")
    for n, (length, width, height) in SP.VEHICLES.items():      # pivô no chão, no meio, e as medidas com que a baia foi conferida
        check_common(check, n, m[n], [], BUILDING_SLOTS + life)
        lo, hi = bounds(m[n])
        check(-10.0 <= lo.z <= TOL, f"{n} com as rodas no chão (z mínimo {lo.z:.1f})")
        check(hi.x - lo.x <= length * CM and hi.y - lo.y <= width * CM and hi.z <= height * CM, f"{n} até {length} x {width} x {height} m")
        check(abs(hi.x + lo.x) <= 0.1 * length * CM and abs(hi.y + lo.y) <= 5.0, f"{n} com o pivô no meio ({(hi.x + lo.x) / 2:.0f}, {(hi.y + lo.y) / 2:.0f})")
    energy = BUILDING_SLOTS + life + GROUND + ("Stone", "SignYellow")
    for params in (SF, WF):
        for n in params.LEVELS:
            verify_building(check, n, m[params.asset(n)], params, params.SOCKET_PREFIX, (params.top_z(n), params.top_z(n)), energy)
    for f in SF.FIELDS:
        verify_field(check, f, m[f.asset], energy)
    check_common(check, SF.FENCE_ASSET, m[SF.FENCE_ASSET], [], energy)
    lo, hi = bounds(m[SF.FENCE_ASSET])
    check(-20.0 <= lo.y and abs(hi.y - SF.FENCE_STEP * CM) <= TOL and hi.x > -lo.x, f"{SF.FENCE_ASSET} de 0 a {hi.y:.0f} cm em +Y, com os fios para +X")
    for t in SF.TRACKERS.values():
        verify_tracker(check, t, m[t.asset])
    check_common(check, SF.FLOWER_ASSET, m[SF.FLOWER_ASSET], [], energy)
    lo, hi = bounds(m[SF.FLOWER_ASSET])
    reach = SF.FLOWER_R * CM
    check(all(reach - 5 <= v <= reach + 5 for v in (-lo.x, hi.x, -lo.y, hi.y)), f"{SF.FLOWER_ASSET} centrada no pivô (raio até {max(-lo.x, hi.x, -lo.y, hi.y):.0f} cm)")
    check(hi.z > -lo.z, f"{SF.FLOWER_ASSET} de frente para +Z ({lo.z:.0f} a {hi.z:.0f} cm)")
    for t in WF.TURBINES.values():
        verify_turbine(check, t, m[t.tower], m[t.nacelle], m[t.rotor], energy)
    for c in RP.CLASSES.values():
        for q in c.qualities:
            verify_parts(check, c, q, m)
        if c.link:
            check_common(check, c.link, m[c.link], ["Core"], ROCKET_SLOTS + GLOSS + ("Livery2", "Accent"))
            lo, hi = bounds(m[c.link])
            check(lo.y >= -0.1 and hi.y <= c.core_gap * CM + 0.1, f"{c.link} de {lo.y:.1f} a {hi.y:.1f} cm em +Y (o vão de {c.core_gap} m)")
            p = socket_location(m[c.link], "Core")
            if p is not None:
                check.near(p.y, c.core_gap * CM, f"{c.link}, socket Core", 0.3)
        for name, (top, length, _) in c.adapters.items():
            check_common(check, name, m[name], ["Top"], ROCKET_SLOTS + ("Accent",))
            lo, hi = bounds(m[name])
            check.near(lo.z, 0.0, f"{name} z mínimo (o encaixe de baixo)", 0.3)
            check.near(hi.z, length * CM, f"{name} z máximo (o encaixe de cima)", 0.3)
            p = socket_location(m[name], "Top")
            if p is not None:
                check.near(p.z, length * CM, f"{name}, socket Top", 0.3)
    for v in CA.VERSIONS:
        verify_carcara(check, v, m)
    check_common(check, CA.COLLAR_ASSET, m[CA.COLLAR_ASSET], [], ROCKET_SLOTS + ("Accent",))
    for v in TU.VERSIONS:
        verify_tucano(check, v, m)
    verify_tucano_pad(check, m)
    verify_albatroz(check, m)
    verify_quero(check, m)
    verify_colibri(check, m)
    verify_gaviao(check, m)
    verify_jaburu(check, m)
    verify_guara(check, m)
    verify_sucuri(check, m)
    verify_jabuti(check, m)
    verify_tatu(check, m)
    verify_quero_lunar(check, m)
    verify_caranguejeira(check, m)
    verify_sauva(check, m)
    verify_capivara(check, m)
    verify_jacareacu(check, m)
    verify_teiu(check, m)
    verify_tamandua(check, m)
    verify_arraia(check, m)
    verify_runway(check, m)
    verify_flora(check, m)
    return check.errors


def verify_flora(check, m):
    """Vegetação: pivô no chão, dentro da planta; base enterrada SINK; altura e copa nas faixas das
    fontes registradas no contrato. Folhagem com preserve area."""
    for name, two_sided in (("M_Vegetation", True), ("M_EnvSurface", False)):
        mat = unreal.load_asset(f"{ENV_MATERIALS}/{name}")
        print(name)
        check(mat.get_editor_property("two_sided") == two_sided, "dois lados" if two_sided else "um lado só")
        check(mat.get_editor_property("used_with_nanite"), "usage flag Nanite ligada")
        check(mat.get_editor_property("used_with_instanced_static_meshes"), "usage flag de instâncias ligada")
    for sp in F.SPECIES:
        for v in sp.variants:
            verify_plant(check, sp, v, m[v.name])
    verify_gardens(check, m)


def verify_gardens(check, m):
    """As posições das plantas dos prédios (Data/Gardens): cada modelo citado existe, e nenhuma linha está quebrada."""
    tiles = {"SM_Gramado": ("_01", "_02", "_03"), "SM_Gramado_Beira": ("_01",)}
    for path in sorted((Path(__file__).resolve().parents[2] / "Data" / "Gardens").glob("*.txt")):
        rows = [line.split() for line in path.read_text(encoding="utf-8").splitlines() if line.strip() and not line.startswith("#")]
        names = {n for r in rows for n in ([r[1] + s for s in tiles[r[1]]] if r[0] == "grama" else [r[1]])}
        print(path.stem)
        check(path.stem in m, "o jardim tem o seu prédio")
        check(names <= set(m), f"plantas que existem ({len(names)} modelos, {len(rows)} linhas) {sorted(names - set(m)) or ''}")
        check(all(len(r) == (10 if r[0] == "grama" else 9) for r in rows), "linhas completas")


def verify_plant(check, sp, v, mesh):
    """Uma planta: regras comuns, base enterrada, altura e copa nas faixas da espécie e o material certo
    em cada slot."""
    # sockets: só as luminárias têm (Light_NN), com o yaw para onde a luz aponta
    yaws = dict(zip(getattr(v, "sockets", []), getattr(v, "light_yaws", [])))
    check_common(check, v.name, mesh, getattr(v, "sockets", []), ENV_SLOTS, yaws)
    slots = [str(s.material_slot_name) for s in mesh.get_editor_property("static_materials")]
    if "Leaf" in slots:
        sp_ = mesh.get_editor_property("nanite_settings").shape_preservation
        check(sp_ == unreal.NaniteShapePreservation.PRESERVE_AREA, f"Nanite com preserve area na folhagem ({sp_})")
    lo, hi = bounds(mesh)
    if F.z_min(v) is None:  # peça no ar (os cabos de um vão): confere a altura livre
        check(lo.z >= F.clearance(v) * CM, f"altura livre {lo.z / CM:.2f} m (mínimo {F.clearance(v)})")
    else:
        check.near(lo.z, F.z_min(v) * CM, "z mínimo (base enterrada)")
    h0, h1 = sp.height_range(v)
    check(h0 * CM <= hi.z <= h1 * CM, f"altura {hi.z / CM:.2f} m (faixa {h0}–{h1})")
    check(lo.x < 0 < hi.x and lo.y < 0 < hi.y, "pivô dentro da planta")
    reach = 2 * max(-lo.x, hi.x, -lo.y, hi.y) / CM
    check(reach <= F.crown_max(sp, v), f"copa até {reach:.1f} m (máximo {F.crown_max(sp, v)})")
    for i, sm in enumerate(mesh.get_editor_property("static_materials")):
        slot = str(sm.material_slot_name)
        want = (f"MI_{v.name[3:]}_{slot}" if slot in F.variant_colors(v) else
                f"MI_{sp.folder}_{slot}" if slot in sp.colors else f"MI_Env{slot}")
        got = sm.material_interface.get_name() if sm.material_interface else None
        check(got == want, f"slot {slot} com {got} (esperado {want})")


def socket_yaw(mesh, name):
    s = mesh.find_socket(name)
    return None if s is None else s.get_editor_property("relative_rotation").yaw


def verify_satellite(check, bus, wing):
    """Mirante-1: preso no flange do adaptador e, com as asas recolhidas, dentro da carenagem."""
    check_common(check, "SM_Mirante1_Bus", bus, ["Wing_A", "Wing_B", "Aperture"], SATELLITE_SLOTS,
                 yaws={"Wing_B": 180.0})
    lo, hi = bounds(bus)
    check.near(lo.z, S.FLANGE_Z * CM, "satélite, z mínimo (cinta no topo do flange)")
    check.near(hi.z, S.TELESCOPE_TOP_HIGH * CM, "satélite, z máximo (para-sol)")
    check(hi.z <= S.ENVELOPE_HEIGHT * CM, f"satélite abaixo do fim do cilindro da carenagem ({S.ENVELOPE_HEIGHT * CM:.0f})")
    limit = S.ENVELOPE_RADIUS * CM
    ext = max(-lo.x, hi.x, -lo.y, hi.y)
    check(ext <= limit, f"corpo até {ext:.1f} cm do eixo (limite {limit:.0f})")

    hy, hz = S.WING_HINGE_Y * CM, S.WING_HINGE_Z * CM
    for name, sign, yaw in (("Wing_A", 1, 0.0), ("Wing_B", -1, 180.0)):
        p, r = socket_location(bus, name), socket_yaw(bus, name)
        if p is None:
            continue
        check(math.dist((p.x, p.y, p.z), (0, sign * hy, hz)) <= TOL,
              f"{name} em ({p.x:.0f}, {p.y:.0f}, {p.z:.0f}), esperado (0, {sign * hy:.0f}, {hz:.0f})")
        check(abs((r - yaw + 180) % 360 - 180) <= 0.5, f"{name} com yaw {r:.1f}°, esperado {yaw:.0f}°")

    check_common(check, "SM_Mirante1_SolarWing", wing, [], SATELLITE_SLOTS)
    wlo, whi = bounds(wing)
    check.near(whi.y, S.WING_LENGTH * CM, "asa, comprimento em +Y a partir da dobradiça")
    check(wlo.y >= -5 and max(-wlo.x, whi.x) <= S.WING_WIDTH / 2 * CM + TOL,
          f"asa com o pivô na dobradiça e {max(-wlo.x, whi.x) * 2:.0f} cm de largura")
    # recolhida: (x, y, z) local -> (x, ±(hy + z), hz − y)
    worst, lowest = 0.0, 1e9
    for x in (wlo.x, whi.x):
        for y in (wlo.y, whi.y):
            for z in (wlo.z, whi.z):
                worst = max(worst, math.hypot(x, hy + z))
                lowest = min(lowest, hz - y)
    check(worst <= limit, f"asas recolhidas até {worst:.1f} cm do eixo (limite {limit:.0f})")
    check(lowest >= S.BUS_BOTTOM_Z * CM - TOL, f"asas recolhidas descem até z {lowest:.0f} (fundo do corpo {S.BUS_BOTTOM_Z * CM:.0f})")


PAD_SOCKETS = ["Vehicle", "Arm_S2", "Arm_Fairing", "Plume", "Trench_Exit"] + list(L.CAMERAS)


def verify_launchpad(check, pad, arm):
    """Plataforma: pivô no ponto de referência do foguete, base abaixo do terreno e braços que
    chegam até o foguete sem encostar. A folga vértice a vértice é conferida no gerador do Blender."""
    check_common(check, "SM_LaunchPad", pad, PAD_SOCKETS, PAD_SLOTS)
    lo, hi = bounds(pad)
    check.near(lo.z, L.BASE_BOTTOM_Z * CM, "plataforma, z mínimo (fundo da base)")
    check.near(hi.z, (L.LIGHTNING_TOP_Z + 0.65) * CM, "plataforma, z máximo (luz dos para-raios)")
    for axis, value, want in (("−X", lo.x, L.FOOTPRINT_X[0]), ("+X", hi.x, L.FOOTPRINT_X[1]),
                              ("−Y", lo.y, L.FOOTPRINT_Y[0]), ("+Y", hi.y, L.FOOTPRINT_Y[1])):
        check.near(value, want * CM, f"plataforma {axis} (pé do talude)")

    want = {"Vehicle": (0.0, 0.0, 0.0), "Arm_S2": (L.TOWER_FACE_X, 0.0, L.ARM_S2_Z),
            "Arm_Fairing": (L.TOWER_FACE_X, 0.0, L.ARM_FAIRING_Z), "Plume": (0.0, 0.0, L.PLUME_Z),
            "Trench_Exit": (L.TRENCH_END_X, 0.0, L.DECK_Z), **L.CAMERAS}
    for name, (x, y, z) in want.items():
        p = socket_location(pad, name)
        if p is not None:
            check(math.dist((p.x, p.y, p.z), (x * CM, y * CM, z * CM)) <= TOL,
                  f"{name} em ({p.x:.0f}, {p.y:.0f}, {p.z:.0f}), esperado ({x * CM:.0f}, {y * CM:.0f}, {z * CM:.0f})")

    check_common(check, "SM_LaunchPad_Arm", arm, [], PAD_SLOTS)
    alo, ahi = bounds(arm)
    check(alo.x >= -TOL, f"braço com o pivô na dobradiça (x mínimo {alo.x:.1f})")
    check.near(ahi.x, L.ARM_LENGTH * CM, "braço, comprimento em +X")
    for name in ("Arm_S2", "Arm_Fairing"):
        p = socket_location(pad, name)
        if p is None:
            continue
        tip = -(p.x + ahi.x)  # distância da ponta ao eixo; o braço aponta para o foguete
        check(tip >= L.ROCKET_CLEAR * CM - TOL, f"{name}: ponta a {tip:.1f} cm do eixo (casco + conduíte {L.ROCKET_CLEAR * CM:.0f})")
        check(tip <= (L.ROCKET_CLEAR + 0.2) * CM, f"{name}: ponta a até 20 cm do foguete, para a mangueira alcançar ({tip:.1f} cm do eixo)")


def verify_pad_level(check, name, n, m):
    """Plataforma nos níveis 1 e 3: o mesmo pivô da do nível 2 (o plano dos bocais), os limites do pátio, os sockets e as peças móveis,
    com o pivô na dobradiça. As folgas, com cada peça no curso inteiro, são conferidas no gerador do Blender."""
    mesh = m[name]
    check_common(check, name, mesh, list(n.sockets), PAD_SLOTS)
    lo, hi = bounds(mesh)
    x0, x1, y0, y1 = n.foot
    for axis, value, want in (("−X", lo.x, x0 - n.skirt), ("+X", hi.x, x1 + n.skirt), ("−Y", lo.y, y0 - n.skirt), ("+Y", hi.y, y1 + n.skirt),
                              ("z mínimo", lo.z, LL.D - n.skirt), ("z máximo", hi.z, n.top)):
        check.near(value, want * CM, f"{name} {axis}")
    for sock, (x, y, z) in n.sockets.items():
        p = socket_location(mesh, sock)
        if p is not None:
            check(math.dist((p.x, p.y, p.z), (x * CM, y * CM, z * CM)) <= TOL, f"{sock} em ({p.x:.0f}, {p.y:.0f}, {p.z:.0f}), esperado ({x * CM:.0f}, {y * CM:.0f}, {z * CM:.0f})")
    for piece, sock in n.pieces.items():
        check_common(check, piece, m[piece], [], PAD_SLOTS)
        lo, hi = bounds(m[piece])
        if sock.startswith("Arm_"):         # a ponta chega a menos de 20 cm do foguete, sem encostar
            tip = -(n.sockets[sock][0] * CM + hi.x)
            check(n.clear * CM - TOL <= tip <= (n.clear + 0.2) * CM, f"{piece}: ponta a {tip:.1f} cm do eixo (casco + conduíte {n.clear * CM:.0f})")
            check(lo.x >= -50.0, f"{piece} com o pivô na dobradiça (x mínimo {lo.x:.1f})")


def verify_building(check, level, mesh, params, prefix, top, slots=BUILDING_SLOTS):
    """Construção por nível (o galpão de integração, a fábrica): a laje com o talude nos limites, o topo
    na faixa `top` e os sockets das baias (o plano dos bocais, no eixo do foguete ou estágio deitado) e
    dos logotipos no lugar. `params` é o módulo de medidas."""
    name = params.asset(level)
    bays = {f"{prefix}{b.name}": (b.x_engines, b.y, b.rocket.axis_z) for b in params.bays(level)}
    logos = {k: loc for k, (loc, _) in params.logo_sockets(level).items()}
    check_common(check, name, mesh, list(bays) + list(logos), slots)
    lo, hi = bounds(mesh)
    x0, x1, y0, y1 = params.footprint(level)
    s = params.DECK_Z + params.SKIRT_DEPTH
    for axis, value, want in (("−X", lo.x, x0 - s), ("+X", hi.x, x1 + s), ("−Y", lo.y, y0 - s), ("+Y", hi.y, y1 + s)):
        check.near(value, want * CM, f"{name} {axis} (pé do talude)")
    check.near(lo.z, -params.SKIRT_DEPTH * CM, f"{name} z mínimo (pé do talude)")
    check(top[0] * CM - TOL <= hi.z <= top[1] * CM + TOL, f"{name} z máximo {hi.z:.0f} (entre {top[0] * CM:.0f} e {top[1] * CM:.0f})")
    for sock, (x, y, z) in {**bays, **logos}.items():
        p = socket_location(mesh, sock)
        if p is not None:
            check(math.dist((p.x, p.y, p.z), (x * CM, y * CM, z * CM)) <= TOL,
                  f"{sock} em ({p.x:.0f}, {p.y:.0f}, {p.z:.0f}), esperado ({x * CM:.0f}, {y * CM:.0f}, {z * CM:.0f})")


def verify_antenna(check, a, mount, dish):
    """Antena que aponta: a base assenta no rolamento de azimute e leva o socket Elev no eixo de elevação; o prato tem o
    pivô nesse eixo e aponta para +X. O curso de elevação sem bater é conferido no gerador do Blender."""
    slots = BUILDING_SLOTS + GLOSS
    check_common(check, a.mount, mount, ["Elev"], slots)
    lo, hi = bounds(mount)
    check.near(lo.z, 0.0, f"{a.mount} z mínimo (o rolamento de azimute)")
    p = socket_location(mount, "Elev")
    if p is not None:
        check(math.dist((p.x, p.y, p.z), (0, 0, a.axis * CM)) <= TOL, f"Elev em ({p.x:.0f}, {p.y:.0f}, {p.z:.0f}), esperado (0, 0, {a.axis * CM:.0f})")
    check_common(check, a.dish, dish, [], slots)
    lo, hi = bounds(dish)
    for axis, value in (("−Y", -lo.y), ("+Y", hi.y), ("−Z", -lo.z), ("+Z", hi.z)):
        check(a.radius * CM - TOL <= value <= a.radius * CM * 1.01 + TOL, f"{a.dish} {axis}: {value:.0f} cm (raio {a.radius * CM:.0f})")
    check(hi.x > a.rim * CM and hi.x > -lo.x, f"{a.dish} aponta para +X ({lo.x:.0f} a {hi.x:.0f} cm)")


def verify_field(check, f, mesh, slots):
    """Módulo de campo da fazenda solar: a laje nos limites do módulo, com o talude em volta, e os sockets das peças móveis. No gerador,
    nada acima da laje passa da borda, para os módulos encaixarem."""
    check_common(check, f.asset, mesh, list(f.sockets), slots)
    lo, hi = bounds(mesh)
    s = SF.DECK_Z + SF.SKIRT_DEPTH
    for axis, value, want in (("−X", -lo.x, f.size[0] / 2 + s), ("+X", hi.x, f.size[0] / 2 + s), ("−Y", -lo.y, f.size[1] / 2 + s), ("+Y", hi.y, f.size[1] / 2 + s), ("−Z", -lo.z, SF.SKIRT_DEPTH)):
        check.near(value, want * CM, f"{f.asset} {axis} (pé do talude)")
    for sock, (x, y, z) in f.sockets.items():
        p = socket_location(mesh, sock)
        if p is not None:
            check(math.dist((p.x, p.y, p.z), (x * CM, y * CM, z * CM)) <= TOL, f"{sock} em ({p.x:.0f}, {p.y:.0f}, {p.z:.0f}), esperado ({x * CM:.0f}, {y * CM:.0f}, {z * CM:.0f})")


def verify_sockets(check, mesh, want, tol=0.5):
    for sock, (x, y, z) in want.items():
        p = socket_location(mesh, sock)
        if p is not None:
            check(math.dist((p.x, p.y, p.z), (x * CM, y * CM, z * CM)) <= tol, f"{sock} em ({p.x:.1f}, {p.y:.1f}, {p.z:.1f}), esperado ({x * CM:.1f}, {y * CM:.1f}, {z * CM:.1f})")


def verify_quero(check, m):
    """Quero-quero e a Sonda: encaixes, sockets (aletas e pernas com yaw), altura, e a plataforma de nível 1 adaptada, com os limites da original."""
    slots = ROCKET_SLOTS + GLOSS + ("Foil", "Livery2", "Accent", "LightPanel", "ScreenLine", "Glass")
    for part in QQ.PIECES:
        key, name = part.split("_")[0], QQ.asset(part)
        mesh, want = m[name], QQ.sockets(key)
        check_common(check, name, mesh, list(want), slots, {k: yaw for k, (_, yaw) in want.items()})
        verify_sockets(check, mesh, {k: p for k, (p, _) in want.items()})
        lo, hi = bounds(mesh)
        stack = {**QQ.PARTS, **QQ.SONDA}
        if key in stack:
            check.near(lo.z, 0.0, f"{name} z mínimo (o encaixe de baixo)", 0.4)
            check.near(hi.z, stack[key] * CM, f"{name} z máximo (o encaixe de cima)", 0.4)
            if key in QQ.PARTS:
                side = (QQ.R + QQ.PROTRUSION) * CM
                check(max(-lo.x, hi.x, -lo.y, hi.y) <= side + 0.1, f"{name} até {max(-lo.x, hi.x, -lo.y, hi.y):.1f} cm do eixo (máximo {side:.0f})")
        elif key in QQ.ENGINES or key == "SondaEngine":
            check.near(lo.z, -(QQ.ENGINES.get(key) or QQ.SONDA_ENGINE)[1] * CM, f"{name} z mínimo (a saída do bocal)", 0.4)
        elif key == "Fin":
            check.near(hi.x, QQ.FIN[0] * CM, f"{name}, comprimento em +X", 1.5)
        else:
            check.near(lo.z, -QQ.SONDA_REST * CM, f"{name}, o pé no chão", 0.4)
    top = sum((socket_location(m[QQ.asset(p)], "Top").z for p in QQ.STACK if p != "Fairing"), QQ.REST * CM) + QQ.PARTS["Fairing"] * CM
    check(top <= QQ.MAX_HEIGHT * CM, f"Quero-quero montado pelos encaixes com {top / CM:.2f} m (máximo {QQ.MAX_HEIGHT:.0f})")
    pad, n1 = m[QQ.PAD], LL.N1
    check_common(check, QQ.PAD, pad, list(n1.sockets), PAD_SLOTS)
    verify_sockets(check, pad, n1.sockets, TOL)
    lo, hi = bounds(pad)
    x0, x1, y0, y1 = n1.foot
    for axis, value, want in (("−X", lo.x, x0 - n1.skirt), ("+X", hi.x, x1 + n1.skirt), ("−Y", lo.y, y0 - n1.skirt), ("+Y", hi.y, y1 + n1.skirt), ("z máximo", hi.z, n1.top)):
        check.near(value, want * CM, f"{QQ.PAD} {axis}")
    check_common(check, QQ.MAST, m[QQ.MAST], [], PAD_SLOTS)


def verify_colibri(check, m):
    """Colibri: encaixes, sockets (pernas e aletas com yaw), altura, a plataforma de nível 1 adaptada e a área de pouso. As pernas são conferidas no gerador."""
    slots = ROCKET_SLOTS + GLOSS + ("Foil", "Livery2", "Accent", "Glass")
    for part in CB.PIECES:
        key, name = part.split("_")[0], CB.asset(part)
        mesh, want = m[name], CB.sockets(key)
        check_common(check, name, mesh, list(want), slots, {k: yaw for k, (_, yaw) in want.items()})
        verify_sockets(check, mesh, {k: p for k, (p, _) in want.items()})
        lo, hi = bounds(mesh)
        if key in CB.PARTS:
            check.near(lo.z, 0.0, f"{name} z mínimo (o encaixe de baixo)", 0.4)
            check.near(hi.z, CB.PARTS[key] * CM, f"{name} z máximo (o encaixe de cima)", 0.4)
        elif key.startswith("Engine"):
            length = CB.ENGINE[3] if key == "Engine1" else CB.ENGINE2[1]
            check.near(lo.z, -length * CM, f"{name} z mínimo (o fim do motor)", 0.5)
        elif key == "Fin":
            check.near(hi.x, CB.FIN[0] * CM, f"{name}, comprimento em +X", 1.5)
        else:
            check(abs(hi.z - CB.LEG_LENGTH * CM) <= CB.FOOT_R * CM + 1.0, f"{name}: ponta a {hi.z:.1f} cm da dobradiça (comprimento {CB.LEG_LENGTH * CM:.0f}, mais o pé)")
    top = sum((socket_location(m[CB.asset(p)], "Top").z for p in CB.STACK if p != "Fairing"), CB.REST * CM) + CB.PARTS["Fairing"] * CM
    check(top <= CB.MAX_HEIGHT * CM, f"Colibri montado pelos encaixes com {top / CM:.2f} m (máximo {CB.MAX_HEIGHT:.0f})")
    pad, n1 = m[CB.PAD], LL.N1
    check_common(check, CB.PAD, pad, list(n1.sockets), PAD_SLOTS)
    verify_sockets(check, pad, n1.sockets, TOL)
    lo, hi = bounds(pad)
    x0, x1, y0, y1 = n1.foot
    for axis, value, want in (("−X", lo.x, x0 - n1.skirt), ("+X", hi.x, x1 + n1.skirt), ("−Y", lo.y, y0 - n1.skirt), ("+Y", hi.y, y1 + n1.skirt), ("z máximo", hi.z, n1.top)):
        check.near(value, want * CM, f"{CB.PAD} {axis}")
    check_common(check, CB.MAST, m[CB.MAST], [], PAD_SLOTS)
    land = m[CB.LANDING]
    check_common(check, CB.LANDING, land, ["Touchdown"], PAD_SLOTS)
    verify_sockets(check, land, {"Touchdown": (0.0, 0.0, CB.LAND_Z)}, TOL)
    lo, hi = bounds(land)
    side = (CB.LAND_HALF + CB.LAND_SKIRT) * CM
    for axis, value, want in (("−X", lo.x, -side), ("+X", hi.x, side), ("−Y", lo.y, -side), ("+Y", hi.y, side), ("z máximo", hi.z, CB.LAND_TOP * CM)):
        check.near(value, want, f"{CB.LANDING} {axis}")


def verify_gaviao(check, m):
    """Gavião: encaixes, sockets (os laterais com yaw), altura e a plataforma de nível 2 adaptada. As folgas são conferidas no gerador."""
    slots = ROCKET_SLOTS + GLOSS + ("Foil", "Livery2", "Accent", "Glass")
    engines = {"BoosterEngine": GV.BOOSTER_ENGINE, "CoreEngine": GV.CORE_ENGINE, "UpperEngine": GV.UPPER_ENGINE}
    for part in GV.PIECES:
        key, name = part.split("_")[0], GV.asset(part)
        mesh, want = m[name], GV.sockets(key)
        check_common(check, name, mesh, list(want), slots, {k: yaw for k, (_, yaw) in want.items()})
        verify_sockets(check, mesh, {k: p for k, (p, _) in want.items()})
        lo, hi = bounds(mesh)
        if key in GV.PARTS:
            check.near(lo.z, 0.0, f"{name} z mínimo (o encaixe de baixo)", 2.5 if key == "CoreTail" else 0.4)
            check.near(hi.z, GV.PARTS[key] * CM, f"{name} z máximo (o encaixe de cima)", 0.4)
        elif key == "Booster":
            check.near(hi.z, GV.BOOSTER_H * CM, f"{name} z máximo (a ponta)", 0.4)
            check.near(hi.x, (GV.RB + GV.FIN[0]) * CM, f"{name}, a ponta da aleta em +X", 1.0)
        else:
            check.near(lo.z, -engines[key][1] * CM, f"{name} z mínimo (a saída do bocal)", 0.6)
    top = sum((socket_location(m[GV.asset(p)], "Top").z for p in GV.STACK if p != "Fairing"), GV.REST * CM) + GV.PARTS["Fairing"] * CM
    check(top <= GV.MAX_HEIGHT * CM, f"Gavião montado pelos encaixes com {top / CM:.2f} m (máximo {GV.MAX_HEIGHT:.1f})")
    pad = m[GV.PAD]
    check_common(check, GV.PAD, pad, list(GV.pad_sockets()), PAD_SLOTS)
    verify_sockets(check, pad, GV.pad_sockets(), TOL)
    lo, hi = bounds(pad)
    for axis, value, w in (("−X", lo.x, L.FOOTPRINT_X[0]), ("+X", hi.x, L.FOOTPRINT_X[1]), ("−Y", lo.y, L.FOOTPRINT_Y[0]), ("+Y", hi.y, L.FOOTPRINT_Y[1]), ("z mínimo", lo.z, L.BASE_BOTTOM_Z), ("z máximo", hi.z, L.LIGHTNING_TOP_Z + 0.65)):
        check.near(value, w * CM, f"{GV.PAD} {axis}")
    check_common(check, GV.ARM, m[GV.ARM], [], PAD_SLOTS)
    check.near(bounds(m[GV.ARM])[1].x, GV.ARM_LENGTH * CM, f"{GV.ARM}, comprimento em +X")


def verify_quero_lunar(check, m):
    """Quero-quero Lunar, o módulo de pouso: sockets (pernas, braços, painéis, jatos e respiros com yaw), as sapatas no chão e a altura no Guará. As folgas
    são conferidas no gerador."""
    slots = ROCKET_SLOTS + GLOSS + ("Foil", "Livery2", "Accent", "Glass", "Solar", "LightPanel")
    for part in QL.PIECES:
        name, want = QL.asset(part), QL.sockets(part)
        mesh = m[name]
        check_common(check, name, mesh, list(want), slots, {k: yaw for k, (_, yaw) in want.items()})
        verify_sockets(check, mesh, {k: p for k, (p, _) in want.items()})
        lo, hi = bounds(mesh)
        if part == "Leg":
            hip = socket_location(m[QL.asset("Body")], "Leg_1").z
            check.near(hip + lo.z, 0.0, "a sapata do Quero-quero Lunar, com a perna aberta, no chão", 0.5)
            check.near(hi.x, (QL.LEG[0] + QL.PAD_R) * CM, f"{name}, comprimento em +X", 1.0)
        elif part == "Engine":
            check.near(lo.z, -QL.ENGINE[1] * CM, f"{name} z mínimo (a saída do bocal)", 1.0)
        elif part == "Cradle":
            check.near(lo.z, 0.0, f"{name} z mínimo (o encaixe no foguete)", 0.5)
    top = socket_location(m[QL.asset("Cradle")], "Ship").z + bounds(m[QL.asset("Body")])[1].z
    check(top <= GU.FAIRING_CYL * CM, f"Quero-quero Lunar no berço com {top / CM:.2f} m (a carenagem do Guará tem {GU.FAIRING_CYL:.0f} m retos)")


def verify_caranguejeira(check, m):
    """Caranguejeira, o pouso de carga, e o estágio de frenagem: sockets (motores, patas, guinchos, jatos e respiros com yaw), as sapatas no chão, a carga
    presa e a altura da pilha na Sucuri. As folgas são conferidas no gerador."""
    slots = ROCKET_SLOTS + GLOSS + ("Foil", "Livery2", "Accent", "Glass", "LightPanel")
    pieces = [(CJ.asset(p), CJ.sockets(p), p) for p in CJ.PIECES] + [(CJ.stage_asset(p), CJ.stage_sockets(p), "Brake" + p) for p in CJ.STAGE_PIECES]
    for name, want, part in pieces:
        mesh = m[name]
        check_common(check, name, mesh, list(want), slots, {k: yaw for k, (_, yaw) in want.items()})
        verify_sockets(check, mesh, {k: p for k, (p, _) in want.items()})
        lo, hi = bounds(mesh)
        if part == "Foot":
            body, thigh, shin = (m[CJ.asset(n)] for n in ("Body", "Thigh", "Shin"))
            ankle = socket_location(body, "Leg_1").z + socket_location(thigh, "Knee").z + socket_location(shin, "Ankle").z
            check.near(ankle + lo.z, 0.0, "a sapata da Caranguejeira, com a pata aberta, no chão", 0.5)
        elif part == "Engine":
            check.near(lo.z, CJ.engine_exit()[1] * CM, f"{name} z mínimo (a saída do bocal, inclinado)", 10.0)
        elif part == "Module":
            check.near(lo.z, 0.0, f"{name} z mínimo (os pés)", 0.5)
            check.near(hi.z, (CJ.MODULE_TOP + CJ.EYE_H) * CM, f"{name} z máximo (os olhais)", 0.5)
        elif part == "Cable":
            check.near(lo.z, -100.0, f"{name}: um metro, para o código esticar", 0.5)
        elif part in ("Cradle", "BrakeStage"):
            check.near(lo.z, 0.0, f"{name} z mínimo (o encaixe de baixo)", 0.5)
        elif part == "BrakeEngine":
            check.near(lo.z, -CJ.STAGE_ENGINE[1] * CM, f"{name} z mínimo (a saída do bocal)", 1.0)
    body = m[CJ.asset("Body")]
    check(bounds(body)[0].z >= (CJ.MODULE_LOW + CJ.MODULE_TOP) * CM, "o fundo da Caranguejeira acima do topo da carga presa")
    top = socket_location(m[CJ.stage_asset("Stage")], "Top").z + socket_location(m[CJ.asset("Cradle")], "Ship").z + bounds(body)[1].z - CJ.ZB * CM
    check(top <= SU.FAIRING_CYL * CM, f"a pilha da Caranguejeira com {top / CM:.2f} m (a carenagem da Sucuri tem {SU.FAIRING_CYL:.0f} m retos)")


def verify_sauva(check, m):
    """Saúva, o cargueiro de contêineres: sockets (contêineres, painéis, jatos e respiros com yaw), alturas, o tamanho dos contêineres e a altura no
    Jaburu. As folgas são conferidas no gerador."""
    slots = ROCKET_SLOTS + GLOSS + ("Foil", "Livery2", "Accent", "Glass", "LightPanel", "Solar")
    w, d, h = SV.CONTAINER
    for part in SV.PIECES:
        name, want = SV.asset(part), SV.sockets(part)
        mesh = m[name]
        check_common(check, name, mesh, list(want), slots, {k: yaw for k, (_, yaw) in want.items()})
        verify_sockets(check, mesh, {k: p for k, (p, _) in want.items()})
        lo, hi = bounds(mesh)
        if part == "Body":
            check.near(lo.z, 0.0, f"{name} z mínimo (o anel que prende no Jaburu)", 0.5)
            check(hi.z <= SV.ENVELOPE_H * CM, f"{name} com {hi.z / CM:.2f} m (a carenagem do Jaburu tem {SV.ENVELOPE_H:.1f} m retos)")
        elif part == "Engine":
            check.near(lo.z, -SV.ENGINE_DROP * CM, f"{name} z mínimo (a saída do bocal)", 1.0)
        elif part.startswith("Container"):
            check.near(hi.y - lo.y, d * CM, f"{name}, largura em volta da espinha", 6.0)
            check.near(lo.z, -h / 2 * CM, f"{name} z mínimo (o centro na origem)", 2.0)
            check(-lo.x <= (w / 2 + 0.02) * CM, f"{name}: a face de dentro, a {-lo.x / CM:.3f} m do centro, longe das garras")


def verify_capivara(check, m):
    """Capivara, o rebocador da Lua: sockets (motores, berços, radiadores, orelhas e leques com yaw), alturas, o adaptador e o tamanho das folhas.
    As folgas, os movimentos, as naves presas no dorso e a carenagem da Sucuri são conferidos no gerador."""
    slots = ROCKET_SLOTS + GLOSS + ("Foil", "Livery2", "Accent", "Glass", "LightPanel", "Solar")
    for part in CV.PIECES:
        name, want = CV.asset(part), CV.sockets(part)
        mesh = m[name]
        check_common(check, name, mesh, list(want), slots, {k: yaw for k, (_, yaw) in want.items()})
        verify_sockets(check, mesh, {k: p for k, (p, _) in want.items()})
        lo, hi = bounds(mesh)
        if part == "Body":
            check.near(lo.z, 0.0, f"{name} z mínimo (a traseira, sobre o adaptador)", 0.5)
            check.near(hi.z, (CV.NOSE_Z + CV.DOCK_TOP) * CM, f"{name} z máximo (o encaixe do focinho)", 2.0)
        elif part == "Engine":
            check.near(lo.z, -CV.ENGINE_DROP * CM, f"{name} z mínimo (a saída do bocal)", 1.0)
        elif part == "Adapter":
            check.near(lo.z, -CV.ADAPTER_H * CM, f"{name} z mínimo (o suporte da Sucuri)", 0.5)
            check.near(hi.z, 0.0, f"{name} z máximo (a traseira da nave)", 0.5)
        elif part == "RadiatorInner":
            check.near(hi.x, (CV.RADIATOR_W + 0.11) * CM, f"{name}, até a junta da ponta, em +X", 1.0)
        elif part == "RadiatorOuter":
            check.near(hi.x, CV.RADIATOR_W * CM, f"{name}, comprimento em +X", 1.0)
        elif part == "WingArm":
            check.near(hi.x, (CV.ARM + 0.286) * CM, f"{name}, comprimento em +X", 1.0)
        elif part == "WingGore":
            check.near(hi.x, CV.FAN_R * CM * math.cos(math.pi / CV.GORES), f"{name}, comprimento em +X", 4.0)
        if part.startswith("Radiator"):
            check.near(hi.z - lo.z, CV.RADIATOR_H * CM, f"{name}, altura", 1.0)


def verify_jacareacu(check, m):
    """Jacaré-açu, a nave de Marte: sockets dos três módulos e das peças (com yaw), o comprimento e a largura de cada módulo, os adaptadores e as folhas
    dos painéis. As junções, os movimentos, as naves que se prendem e a carenagem da Sucuri são conferidos no gerador."""
    slots = ROCKET_SLOTS + GLOSS + ("Foil", "Livery2", "Accent", "Glass", "LightPanel", "Solar")
    for part in JA.PIECES:
        name, want = JA.asset(part), JA.sockets(part)
        mesh = m[name]
        check_common(check, name, mesh, list(want), slots, {k: yaw for k, (_, yaw) in want.items()})
        verify_sockets(check, mesh, {k: p for k, (p, _) in want.items()})
        lo, hi = bounds(mesh)
        if part in JA.MODULES:
            z0, z1 = JA.MODULES[part]
            out = JA.DOCK_TOP - JA.RECESS               # quanto o encaixe passa do plano da junção
            check.near(lo.z, 0.0 if part == "Tail" else -out * CM, f"{name} z mínimo", 3.0)
            check.near(hi.z, (z1 - z0 + (JA.TIP if part == "Head" else out)) * CM, f"{name} z máximo", 3.0)
            check.near(hi.x, JA.BOTTOM * CM, f"{name}, a barriga em +X", 4.0)
        elif part == "Engine":
            check.near(lo.z, -JA.ENGINE_DROP * CM, f"{name} z mínimo (a saída do bocal)", 1.0)
        elif part in JA.LEAF:
            check.near(hi.x, JA.STEP * CM, f"{name}, comprimento em +X", 3.0)
            check.near(hi.y - lo.y, JA.PANEL_W * CM, f"{name}, largura", 2.0)
        elif part == "SaddleLatch":
            check.near(hi.x, JA.LATCH_H * CM, f"{name}, comprimento em +X", 1.0)
        elif part == "Hatch":
            check.near(hi.z - lo.z, (JA.HATCH[1] + 0.06) * CM, f"{name}, altura", 1.0)
        elif part.startswith("BellyDoor"):
            check.near(hi.x, 1.4, f"{name}, a face das telhas em +X", 0.5)
            check.near(hi.z - lo.z, JA.BAY_ROWS * JA.TILE_Z * CM, f"{name}, altura", 3.0)
        elif part == "BellyRing":
            check.near(hi.x, 0.0, f"{name}, a face em +X", 0.5)
            check.near(lo.x, -JA.RING_H * CM, f"{name}, comprimento", 0.5)
        elif part in JA.ADAPTERS:
            check.near(lo.z, 0.0, f"{name} z mínimo (o suporte da Sucuri)", 0.5)
            check.near(hi.z, JA.ADAPTERS[part] * CM, f"{name} z máximo (a traseira do módulo)", 0.5)


def verify_teiu(check, m):
    """Teiú, a nave que desce em Marte: sockets (com yaw), o comprimento, a barriga, as juntas das patas, a sola, a porta, a escada e o adaptador. Os
    movimentos, o chão, a sela do Jacaré-açu e a carenagem da Sucuri são conferidos no gerador. O motor e o anel da barriga são os do Jacaré-açu."""
    slots = ROCKET_SLOTS + GLOSS + ("Foil", "Livery2", "Accent", "Glass", "LightPanel", "Solar")
    for part in TE.PIECES:
        name, want = TE.asset(part), TE.sockets(part)
        mesh = m[name]
        check_common(check, name, mesh, list(want), slots, {k: yaw for k, (_, yaw) in want.items()})
        verify_sockets(check, mesh, {k: p for k, (p, _) in want.items()})
        lo, hi = bounds(mesh)
        if part == "Body":
            check.near(lo.z, 0.0, f"{name} z mínimo", 2.0)
            check.near(hi.z, (TE.LENGTH + TE.TIP) * CM, f"{name} z máximo (a ponta do focinho)", 2.0)
            check.near(hi.x, TE.BOTTOM * CM, f"{name}, a barriga em +X", 3.0)
        elif part == "LegThigh":
            check.near(hi.x, (TE.THIGH + 0.125) * CM, f"{name}, comprimento em +X", 1.0)
        elif part == "LegFoot":
            check.near(hi.x, TE.SOLE * CM, f"{name}, a sola em +X", 0.5)
        elif part == "Ladder":
            check.near(lo.y, -TE.LADDER_L * CM, f"{name}, comprimento em -Y", 1.0)
        elif part == "Hatch":
            check.near(hi.z - lo.z, (TE.HATCH[1] + 0.06) * CM, f"{name}, largura em Z", 1.0)
        elif part.startswith("BellyDoor"):
            check.near(hi.z - lo.z, TE.BAY_ROWS * TE.TILE_Z * CM, f"{name}, altura", 3.0)
        elif part == "Adapter":
            check.near(lo.z, 0.0, f"{name} z mínimo (o suporte da Sucuri)", 0.5)
            check.near(hi.z, TE.ADAPTER_H * CM, f"{name} z máximo (a traseira da nave)", 0.5)


def verify_tamandua(check, m):
    """Tamanduá, a usina de propelente de Marte: sockets (com yaw), o casulo, os trechos do braço, a cauda, as alturas dos radiadores, a mangueira de um
    metro e o adaptador. Os movimentos, o chão, o casulo, a Capivara e a carenagem da Sucuri são conferidos no gerador."""
    slots = ROCKET_SLOTS + GLOSS + ("Foil", "Livery2", "Accent", "Glass", "LightPanel", "Solar")
    for part in TM.PIECES:
        name, want = TM.asset(part), TM.sockets(part)
        mesh = m[name]
        check_common(check, name, mesh, list(want), slots, {k: yaw for k, (_, yaw) in want.items()})
        verify_sockets(check, mesh, {k: p for k, (p, _) in want.items()})
        lo, hi = bounds(mesh)
        if part.startswith("Shell"):
            check.near(lo.z, 0.0, f"{name} z mínimo", 3.0)
            check.near(hi.z, (TM.LENGTH + TM.TIP) * CM, f"{name} z máximo", 3.0)
        elif part == "Drill":
            check.near(hi.z, TM.MAST_BASE * CM, f"{name}, a sapata em +Z", 0.5)
        elif part == "Stand":
            check.near(hi.x, (TM.BOOM_Z - TM.STAND_DROP) * CM, f"{name}, as sapatas em +X", 0.5)
        elif part.startswith("Fin_"):
            check.near(-lo.x, (0.05 + TM.FIN_H[int(part[-1]) - 1]) * CM, f"{name}, altura em -X", 3.0)
        elif part == "Hose":
            check.near(hi.x - lo.x, CM, f"{name}, um metro em X", 0.5)
        elif part.startswith("BellyDoor"):
            check.near(hi.z - lo.z, TM.BAY_ROWS * TM.TILE_Z * CM, f"{name}, altura", 3.0)
        elif part == "Adapter":
            check.near(lo.z, 0.0, f"{name} z mínimo (o suporte da Sucuri)", 0.5)
            check.near(hi.z, TM.ADAPTER_H * CM, f"{name} z máximo (a traseira do casulo)", 0.5)


def verify_arraia(check, m):
    """Arraia, o avião espacial: sockets (motores, elevons com os dois pontos do eixo, trem, porta, paraquedas, encaixe e jatos com yaw), o trem
    chegando ao chão, o adaptador e o braço da tripulação. As folgas são conferidas no gerador."""
    slots = ROCKET_SLOTS + GLOSS + ("Foil", "Livery2", "Accent", "Glass", "LightPanel", "Lamp")
    for part in AR.PIECES:
        name, want = AR.asset(part), AR.sockets(part)
        mesh, opens = m[name], part in ("Chute", "ChutePilot")
        check_common(check, name, mesh, list(want), slots + (CHUTE_SLOTS if opens else ()), {k: yaw for k, (_, yaw) in want.items()}, nanite=not opens, uvs=4 if opens else 1)
        verify_sockets(check, mesh, {k: p for k, (p, _) in want.items()})
        lo, hi = bounds(mesh)
        if part == "Body":
            check.near(hi.y - lo.y, 2 * AR.half(0.80) * CM, f"{name}, envergadura", 8.0)
            check(hi.z <= (AR.LENGTH + 0.05) * CM, f"{name} com {hi.z / CM:.2f} m até o nariz")
        elif part == "Engine":
            check.near(lo.z, -AR.ENGINE_DROP * CM, f"{name} z mínimo (a saída do bocal)", 3.0)
        elif part.startswith("GearDoor"):
            check.near(hi.z - lo.z, (AR.DOOR[1] - 0.02) * CM, f"{name}, comprimento (1 cm de folga em cada ponta)", 1.0)
        elif part.startswith("Gear"):
            check.near(hi.x, (AR.GROUND_X - AR.gear_pivot("GearNose")[0]) * CM, f"{name}: as rodas no chão, baixada", 1.5)
        elif part == "Adapter":
            check.near(lo.z, 0.0, f"{name} z mínimo (o flange do Tucano)", 0.5)
            check.near(hi.z, AR.ADAPTER_H * CM, f"{name} z máximo (a cauda da Arraia)", 0.5)
    arm = m[AR.CREW_ARM]
    check_common(check, AR.CREW_ARM, arm, [], PAD_SLOTS)
    lo, hi = bounds(arm)
    check.near(hi.x, (AR.crew_arm_length() - 0.04) * CM, f"{AR.CREW_ARM}, até o fole, em +X", 1.0)         # o fole acaba 4 cm antes da ponta


def verify_runway(check, m):
    """A pista de pouso da Arraia: os limites (a pista com as luzes de aproximação, o pátio e o piso dos prédios, com o talude), os sockets e a folha da
    porta do hangar. A porta correndo e a Arraia passando por ela são conferidas no gerador."""
    slots = PAD_SLOTS
    mesh, want = m[RW.ASSET], RW.sockets()
    check_common(check, RW.ASSET, mesh, list(want), slots, {k: yaw for k, (_, yaw) in want.items()})
    verify_sockets(check, mesh, {k: p for k, (p, _) in want.items()})
    lo, hi = bounds(mesh)
    x0, x1, y0, y1 = RW.FOOTPRINT
    s = RW.D + RW.SKIRT_DEPTH
    for axis, value, w in (("−X", lo.x, x0 - s), ("+X", hi.x, x1 + s), ("−Y", lo.y, y0 - s), ("+Y", hi.y, y1 + s)):
        check.near(value, w * CM, f"{RW.ASSET} {axis} (pé do talude)", 2.0)
    check.near(lo.z, -RW.SKIRT_DEPTH * CM, f"{RW.ASSET} z mínimo (pé do talude)")
    check(hi.z <= (RW.D + RW.TOWER[4] + 10.0) * CM, f"{RW.ASSET} com {hi.z / CM:.1f} m de altura (a torre e as antenas)")
    door = m[RW.DOOR_ASSET]
    check_common(check, RW.DOOR_ASSET, door, [], slots)
    lo, hi = bounds(door)
    check.near(hi.x - lo.x, RW.HANGAR_DOOR[0] / RW.DOOR_LEAVES * CM, f"{RW.DOOR_ASSET}, largura", 2.0)
    check.near(lo.z, 0.0, f"{RW.DOOR_ASSET} z mínimo (as rodas no trilho)", 1.0)


def verify_tatu(check, m):
    """Tatu, a cápsula pequena: sockets (jatos, respiros e painéis com yaw), alturas e o espaço da carenagem do Kestrel 9. As folgas são conferidas no gerador."""
    slots = ROCKET_SLOTS + GLOSS + GROUND + FOAM + ("Foil", "Livery2", "Accent", "Glass", "Solar")
    for part in TT.PIECES:
        name, want = TT.asset(part), TT.sockets(part)
        mesh = m[name]
        check_common(check, name, mesh, list(want), slots, {k: yaw for k, (_, yaw) in want.items()})
        verify_sockets(check, mesh, {k: p for k, (p, _) in want.items()})
        lo, hi = bounds(mesh)
        if part == "Capsule":
            check.near(lo.z, -(TT.SHIELD + TT.SHIELD_TILE) * CM, f"{name} z mínimo (o escudo)", 1.0)
            check.near(hi.z, (TT.CAPSULE_H + TT.DOCK_TOP) * CM, f"{name} z máximo (o encaixe)", 2.0)
        elif part == "Service":
            check.near(lo.z, 0.0, f"{name} z mínimo (a interface com o foguete)", 1.0)
            check.near(hi.z, TT.SERVICE_H * CM, f"{name} z máximo (a base da cápsula)", 1.0)
        elif part.startswith("WingPanel"):
            check.near(hi.x, (TT.PANEL_L + TT.PANEL_GAP / 2) * CM, f"{name}, comprimento em +X", 4.0)
    top = socket_location(m[TT.asset("Service")], "Top").z + bounds(m[TT.asset("Capsule")])[1].z
    check(top <= TT.ENVELOPE_H * CM, f"Tatu montado com {top / CM:.2f} m (a carenagem do Kestrel 9 tem {TT.ENVELOPE_H:.1f} m retos)")


def verify_jabuti(check, m):
    """Jabuti, a cápsula da Lua: sockets (os painéis e os gomos com yaw), alturas e o lugar dela no Guará. As folgas são conferidas no gerador."""
    slots = ROCKET_SLOTS + GLOSS + GROUND + ("Foil", "Livery2", "Accent", "Glass", "Solar")
    for part in JT.PIECES:
        name, want = JT.asset(part), JT.sockets(part)
        mesh = m[name]
        check_common(check, name, mesh, list(want), slots, {k: yaw for k, (_, yaw) in want.items()})
        verify_sockets(check, mesh, {k: p for k, (p, _) in want.items()})
        lo, hi = bounds(mesh)
        if part == "Capsule":
            check.near(lo.z, -(JT.SHIELD + JT.SHIELD_TILE) * CM, f"{name} z mínimo (o escudo)", 1.0)
            check.near(hi.z, (JT.CAPSULE_H + JT.DOCK_TOP) * CM, f"{name} z máximo (o encaixe)", 2.0)
        elif part == "Service":
            check.near(hi.z, JT.SERVICE_H * CM, f"{name} z máximo (a base da cápsula)", 1.0)
        elif part == "Engine":
            check.near(lo.z, -JT.ENGINE[1] * CM, f"{name} z mínimo (a saída do bocal)", 1.0)
        elif part == "WingArm":
            check.near(hi.x, (JT.ARM + 0.286) * CM, f"{name}, comprimento em +X", 1.0)
        else:
            check.near(hi.x, JT.FAN_R * CM * math.cos(math.pi / JT.GORES), f"{name}, comprimento em +X", 4.0)
    ship = socket_location(m[GU.asset("ShipAdapter")], "Ship").z + socket_location(m[JT.asset("Service")], "Top").z
    check.near(ship, (GU.PARTS["ShipAdapter"][0] + 0.10) * CM, "a base da cápsula no Guará, pelos encaixes", 0.5)


def verify_sucuri(check, m):
    """Sucuri: encaixes, sockets (os sólidos e os suportes com yaw), a altura do núcleo e a dos sólidos, e a plataforma de nível 3 adaptada. As folgas são
    conferidas no gerador."""
    slots = ROCKET_SLOTS + GLOSS + ("Foil", "Livery2", "Accent", "Glass")
    for part in SU.PIECES:
        key, name = "Fairing" if part.startswith("Fairing") else part, SU.asset(part)
        mesh, want = m[name], SU.sockets(key)
        check_common(check, name, mesh, list(want), slots, {k: yaw for k, (_, yaw) in want.items()})
        verify_sockets(check, mesh, {k: p for k, (p, _) in want.items()})
        lo, hi = bounds(mesh)
        length = SU.PARTS[key][0] if key in SU.PARTS else SU.BOOSTER.get(key)
        if length:
            check.near(lo.z, 0.0, f"{name} z mínimo (o encaixe de baixo)", 0.6)
            check.near(hi.z, length * CM, f"{name} z máximo (o encaixe de cima)", 0.6)
        elif key == "Link":
            check.near(hi.x, SU.LINK * CM, f"{name}, comprimento em +X", 8.0)        # as chapas entram um pouco nos dois cascos
        else:
            check.near(lo.z, -(SU.ENGINES.get(key) or SU.NOZZLE)[1] * CM, f"{name} z mínimo (a saída do bocal)", 1.0)
    top = sum((socket_location(m[SU.asset(p)], "Top").z for p in SU.STACK[:-1]), SU.REST * CM) + SU.PARTS["Fairing"][0] * CM
    check(top <= SU.MAX_HEIGHT * CM, f"Sucuri montado pelos encaixes com {top / CM:.2f} m (máximo {SU.MAX_HEIGHT:.0f})")
    side = sum(socket_location(m[SU.asset(p)], "Top").z for p in SU.BOOSTER_STACK[:-1]) + SU.BOOSTER["BoosterNose"] * CM
    check.near(side, SU.booster_z()[1] * CM, "o sólido do Sucuri montado pelos encaixes", 1.0)
    pad, n3 = m[SU.PAD], LL.N3
    check_common(check, SU.PAD, pad, list(SU.pad_sockets()), PAD_SLOTS)
    verify_sockets(check, pad, SU.pad_sockets(), TOL)
    lo, hi = bounds(pad)
    x0, x1, y0, y1 = n3.foot
    for axis, value, want in (("−X", lo.x, x0 - n3.skirt), ("+X", hi.x, x1 + n3.skirt), ("−Y", lo.y, y0 - n3.skirt), ("+Y", hi.y, y1 + n3.skirt), ("z máximo", hi.z, n3.top)):
        check.near(value, want * CM, f"{SU.PAD} {axis}")
    check_common(check, SU.ARM, m[SU.ARM], [], PAD_SLOTS)
    check.near(bounds(m[SU.ARM])[1].x, SU.ARM_LENGTH * CM, f"{SU.ARM}, comprimento em +X", 6.0)


def verify_guara(check, m):
    """Guará: encaixes, sockets (as aletas com yaw), a altura com as duas cabeças, a plataforma de nível 3 adaptada, os braços e a passarela. As folgas são
    conferidas no gerador."""
    slots = ROCKET_SLOTS + GLOSS + ("Foil", "Livery2", "Accent", "Glass")
    for part in GU.PIECES:
        key, name = part.split("_")[0], GU.asset(part)
        mesh, want = m[name], GU.sockets(key)
        check_common(check, name, mesh, list(want), slots, {k: yaw for k, (_, yaw) in want.items()})
        verify_sockets(check, mesh, {k: p for k, (p, _) in want.items()})
        lo, hi = bounds(mesh)
        if key in GU.PARTS:
            check.near(lo.z, 0.0, f"{name} z mínimo (o encaixe de baixo)", 0.6)
            check.near(hi.z, GU.PARTS[key][0] * CM, f"{name} z máximo (o encaixe de cima)", 0.6)
        elif key == "Fin":
            check.near(hi.x, GU.FIN[0] * CM, f"{name}, comprimento em +X", 0.5)
        else:
            check.near(lo.z, -GU.ENGINES[key][1] * CM, f"{name} z mínimo (a saída do bocal)", 1.0)
    for head, tip in (("crew", "EscapeTower"), ("cargo", "Fairing")):
        top = sum((socket_location(m[GU.asset(p)], "Top").z for p in GU.BODY + GU.HEADS[head] if p != tip), GU.REST * CM) + GU.PARTS[tip][0] * CM
        check(top <= GU.MAX_HEIGHT * CM, f"Guará montado pelos encaixes ({head}) com {top / CM:.2f} m (máximo {GU.MAX_HEIGHT:.0f})")
    pad, n3 = m[GU.PAD], LL.N3
    check_common(check, GU.PAD, pad, list(GU.pad_sockets()), PAD_SLOTS)
    verify_sockets(check, pad, GU.pad_sockets(), TOL)
    lo, hi = bounds(pad)
    x0, x1, y0, y1 = n3.foot
    for axis, value, want in (("−X", lo.x, x0 - n3.skirt), ("+X", hi.x, x1 + n3.skirt), ("−Y", lo.y, y0 - n3.skirt), ("+Y", hi.y, y1 + n3.skirt), ("z máximo", hi.z, n3.top)):
        check.near(value, want * CM, f"{GU.PAD} {axis}")
    for name, length in GU.ARM_LENGTHS.items():
        check_common(check, name, m[name], [], PAD_SLOTS)
        check.near(bounds(m[name])[1].x, length * CM, f"{name}, comprimento em +X", 6.0)


def verify_jaburu(check, m):
    """Jaburu: encaixes, sockets (as aletas com yaw), altura, a plataforma de nível 2 adaptada e os dois braços. As folgas são conferidas no gerador."""
    slots = ROCKET_SLOTS + GLOSS + ("Foil", "Livery2", "Accent", "Glass")
    for part in JB.PIECES:
        key, name = part.split("_")[0], JB.asset(part)
        mesh, want = m[name], JB.sockets(key)
        check_common(check, name, mesh, list(want), slots, {k: yaw for k, (_, yaw) in want.items()})
        verify_sockets(check, mesh, {k: p for k, (p, _) in want.items()})
        lo, hi = bounds(mesh)
        if key in JB.PARTS:
            check.near(lo.z, 0.0, f"{name} z mínimo (o encaixe de baixo)", 13.0 if key == "Tail" else 0.4)     # a manta dos motores desce 12 cm
            check.near(hi.z, JB.PARTS[key] * CM, f"{name} z máximo (o encaixe de cima)", 0.4)
        elif key == "Fin":
            check.near(hi.x, JB.FIN[0] * CM, f"{name}, comprimento em +X", 0.5)
        else:
            check.near(lo.z, -(JB.ENGINE if key == "Engine" else JB.UPPER_ENGINE)[1] * CM, f"{name} z mínimo (a saída do bocal)", 0.6)
    top = sum((socket_location(m[JB.asset(p)], "Top").z for p in JB.STACK if p != "Fairing"), JB.REST * CM) + JB.PARTS["Fairing"] * CM
    check(top <= JB.MAX_HEIGHT * CM, f"Jaburu montado pelos encaixes com {top / CM:.2f} m (máximo {JB.MAX_HEIGHT:.1f})")
    pad = m[JB.PAD]
    check_common(check, JB.PAD, pad, list(JB.pad_sockets()), PAD_SLOTS)
    verify_sockets(check, pad, JB.pad_sockets(), TOL)
    lo, hi = bounds(pad)
    for axis, value, w in (("−X", lo.x, L.FOOTPRINT_X[0]), ("+X", hi.x, L.FOOTPRINT_X[1]), ("−Y", lo.y, L.FOOTPRINT_Y[0]), ("+Y", hi.y, L.FOOTPRINT_Y[1]), ("z mínimo", lo.z, L.BASE_BOTTOM_Z), ("z máximo", hi.z, L.LIGHTNING_TOP_Z + 0.65)):
        check.near(value, w * CM, f"{JB.PAD} {axis}")
    for name, (_, _, length) in JB.ARMS.items():
        check_common(check, name, m[name], [], PAD_SLOTS)
        check.near(bounds(m[name])[1].x, length * CM, f"{name}, comprimento em +X")


def verify_albatroz(check, m):
    """Albatroz: os encaixes e os sockets do foguete, a altura da pilha e as peças da plataforma dele. As folgas da captura são conferidas no gerador."""
    slots = ROCKET_SLOTS + GLOSS + ("Foil", "Livery2", "Accent", "Glass", "LightPanel")
    for part in AB.PIECES:
        name, want = AB.asset(part), AB.sockets(part)
        mesh = m[name]
        check_common(check, name, mesh, list(want), slots, {k: yaw for k, (_, yaw) in want.items()})
        verify_sockets(check, mesh, {k: p for k, (p, _) in want.items()})
        lo, hi = bounds(mesh)
        if part in AB.PARTS:
            check.near(lo.z, 0.0, f"{name} z mínimo (o encaixe de baixo)", 0.6)
            check.near(hi.z, AB.PARTS[part] * CM, f"{name} z máximo (o encaixe de cima)", 0.6)
            side = AB.PIN_REACH if part in AB.PIN_Z else 0.25
            check(max(-lo.y, hi.y) <= (AB.R + side) * CM + 1.0 and -lo.x <= (AB.R + AB.PROTRUSION + 0.02) * CM, f"{name} até {-lo.x:.0f} cm em −X e {max(-lo.y, hi.y):.0f} em ±Y")
        elif part.startswith("Engine"):
            length = (AB.ENGINE_VAC if part == "EngineVac" else AB.ENGINE)[1]
            check.near(lo.z, -length * CM, f"{name} z mínimo (a saída do bocal)", 1.0)
        elif part.startswith("Wing_"):
            reach = (abs(AB.fold_axis(1)[1]) - AB.R + 0.11) * CM         # até as dobradiças da dobra, no eixo
            check.near(hi.y if part.endswith("A") else -lo.y, reach, f"{name}, alcance até as dobradiças da dobra", 2.0)
        elif part.startswith("WingTip_"):
            reach = (AB.WING_SPAN - AB.FOLD_Y - AB.FOLD_GAP / 2) * CM
            check.near(hi.y if part.endswith("A") else -lo.y, reach, f"{name}, alcance da dobra à ponta", 2.0)
        elif part in ("Tail", "Rudder") or part.startswith("Elevon_"):
            check(hi.z > lo.z, f"{name} com {(hi.z - lo.z) / CM:.2f} m de altura")
        else:
            check.near(hi.x, AB.GRID_FIN[0] * CM, f"{name}, comprimento em +X", 1.0)
    top = sum((socket_location(m[AB.asset(p)], "Top").z for p in AB.STACK if p != "ShipNose"), AB.REST * CM) + AB.PARTS["ShipNose"] * CM
    check(top <= AB.MAX_HEIGHT * CM, f"Albatroz montado pelos encaixes com {top / CM:.2f} m (máximo {AB.MAX_HEIGHT:.0f})")
    pad, n3 = m[AB.PAD], LL.N3
    check_common(check, AB.PAD, pad, list(AB.pad_sockets()), PAD_SLOTS)
    verify_sockets(check, pad, AB.pad_sockets(), TOL)
    lo, hi = bounds(pad)
    x0, x1, y0, y1 = n3.foot
    for axis, value, want in (("−X", lo.x, x0 - n3.skirt), ("+X", hi.x, x1 + n3.skirt), ("−Y", lo.y, y0 - n3.skirt), ("+Y", hi.y, y1 + n3.skirt), ("z máximo", hi.z, n3.top)):
        check.near(value, want * CM, f"{AB.PAD} {axis}")
    for name in (AB.ARM, AB.CREW):
        check_common(check, name, m[name], [], PAD_SLOTS)
        tip = -n3.hinge_x * CM - bounds(m[name])[1].x
        check(AB.CLEAR * CM - TOL <= tip <= (AB.CLEAR + 0.2) * CM, f"{name}: ponta a {tip:.1f} cm do eixo (casco + conduíte {AB.CLEAR * CM:.0f})")
    check_common(check, AB.CARRIAGE, m[AB.CARRIAGE], list(AB.carriage_sockets()), PAD_SLOTS)
    verify_sockets(check, m[AB.CARRIAGE], AB.carriage_sockets())
    for side, name in AB.CATCH.items():
        check_common(check, name, m[name], [], PAD_SLOTS)
        lo, hi = bounds(m[name])
        inner = lo.y if side == "A" else -hi.y
        check.near(inner, (AB.R + AB.CATCH_GAP - 0.06 - AB.CATCH_Y) * CM, f"{name}, a face de dentro", 1.0)
        check.near(hi.x, AB.CATCH_LENGTH * CM, f"{name}, comprimento em +X", 3.0)


def verify_tucano(check, v, m):
    """Tucano: os encaixes, os sockets (o do lado −Y com yaw de 180°), os limites de cada peça e a altura da pilha montada."""
    slots = ROCKET_SLOTS + GLOSS + FOAM + ("Foil", "Livery2", "Accent", "Glass")
    for part in v.parts:
        key = part.split("_")[0]
        mesh, want = m[v.asset(part)], TU.sockets(key)
        name = v.asset(part)
        check_common(check, name, mesh, list(want), slots, {k: yaw for k, (_, yaw) in want.items()})
        lo, hi = bounds(mesh)
        if key in ("CoreEngine", "UpperEngine"):
            d, length, _ = TU.CORE_ENGINE if key == "CoreEngine" else TU.UPPER_ENGINE
            check.near(lo.z, -length * CM, f"{name} z mínimo (a saída do bocal)", 0.6)
            check(max(-lo.x, hi.x, -lo.y, hi.y) <= d / 2 * CM + 1.0, f"{name} dentro do diâmetro do bocal ({d} m)")
        else:
            H, r = {**TU.PARTS, **TU.BOOSTER}[key]
            check.near(hi.z, H * CM, f"{name} z máximo (o encaixe de cima)", 0.4)
            check.near(lo.z, -TU.BOOSTER_NOZZLE[1] * CM if key == "Booster" else 0.0, f"{name} z mínimo", 2.0 if key == "CoreTail" else 0.4)
            side = ((TU.RS + 0.06 if key == "Booster" else r) + TU.PROTRUSION) * CM
            check(max(-lo.x, -lo.y, hi.y) <= side + 0.1 and hi.x <= (r + TU.FEED_REACH) * CM, f"{name} até {max(-lo.x, -lo.y, hi.y):.1f} cm do eixo (máximo {side:.0f}), e {hi.x:.1f} em +X")
        for sock, ((x, y, z), _) in want.items():
            p = socket_location(mesh, sock)
            if p is not None:
                check(math.dist((p.x, p.y, p.z), (x * CM, y * CM, z * CM)) <= 0.4, f"{sock} em ({p.x:.1f}, {p.y:.1f}, {p.z:.1f}), esperado ({x * CM:.1f}, {y * CM:.1f}, {z * CM:.1f})")
    top = sum((socket_location(m[v.asset(p)], "Top").z for p in TU.STACK if p != "Fairing"), TU.REST * CM) + TU.PARTS["Fairing"][0] * CM
    check(top <= TU.MAX_HEIGHT * CM, f"{v.preset} montado pelos encaixes com {top / CM:.2f} m (máximo {TU.MAX_HEIGHT:.1f})")


def verify_tucano_pad(check, m):
    """A plataforma de nível 2 do Tucano: os mesmos limites da SM_LaunchPad, os sockets e os braços mais curtos. As folgas são conferidas no gerador."""
    pad, arm, link = m[TU.PAD_ASSET], m[TU.ARM_ASSET], m[TU.LINK_ASSET]
    want = {"Vehicle": (0.0, 0.0, 0.0), "Arm_S2": (L.TOWER_FACE_X, 0.0, L.ARM_S2_Z), "Arm_Fairing": (L.TOWER_FACE_X, 0.0, TU.ARM_FAIRING_Z), "Plume": (0.0, 0.0, L.PLUME_Z),
            "Trench_Exit": (L.TRENCH_END_X, 0.0, L.DECK_Z), **L.CAMERAS}
    check_common(check, TU.PAD_ASSET, pad, list(want), PAD_SLOTS)
    lo, hi = bounds(pad)
    for axis, value, w in (("−X", lo.x, L.FOOTPRINT_X[0]), ("+X", hi.x, L.FOOTPRINT_X[1]), ("−Y", lo.y, L.FOOTPRINT_Y[0]), ("+Y", hi.y, L.FOOTPRINT_Y[1]), ("z mínimo", lo.z, L.BASE_BOTTOM_Z), ("z máximo", hi.z, L.LIGHTNING_TOP_Z + 0.65)):
        check.near(value, w * CM, f"{TU.PAD_ASSET} {axis}")
    for sock, (x, y, z) in want.items():
        p = socket_location(pad, sock)
        if p is not None:
            check(math.dist((p.x, p.y, p.z), (x * CM, y * CM, z * CM)) <= TOL, f"{sock} em ({p.x:.0f}, {p.y:.0f}, {p.z:.0f}), esperado ({x * CM:.0f}, {y * CM:.0f}, {z * CM:.0f})")
    check_common(check, TU.ARM_ASSET, arm, [], PAD_SLOTS)
    lo, hi = bounds(arm)
    check(lo.x >= -TOL, f"{TU.ARM_ASSET} com o pivô na dobradiça (x mínimo {lo.x:.1f})")
    check.near(hi.x, TU.ARM_LENGTH * CM, f"{TU.ARM_ASSET}, comprimento em +X")
    check_common(check, TU.LINK_ASSET, link, [], ROCKET_SLOTS + GLOSS + ("Accent",))
    lo, hi = bounds(link)
    check(lo.y >= -0.1 and hi.y <= TU.GAP * CM + 0.1, f"{TU.LINK_ASSET} de {lo.y:.1f} a {hi.y:.1f} cm em +Y (o vão de {TU.GAP} m)")


def verify_carcara(check, v, m):
    """Carcará: os encaixes, os sockets (as aletas com o yaw de cada lado), a saliência e a pilha montada dentro do limite do galpão."""
    slots = ROCKET_SLOTS + GLOSS + ("Foil", "Livery2", "Accent", "Glass")
    for part, (length, r0, r1) in CA.PARTS.items():
        for name in ((v.asset("Fairing_A"), v.asset("Fairing_B")) if part == "Fairing" else (v.asset(part),)):
            mesh, want = m[name], CA.sockets(part)
            check_common(check, name, mesh, list(want), slots, {k: yaw for k, (_, yaw) in want.items()})
            lo, hi = bounds(mesh)
            check.near(hi.z, length * CM, f"{name} z máximo (o encaixe de cima)", 0.3)
            check.near(lo.z, -CA.NOZZLES[part][1] * CM if part in CA.NOZZLES else 0.0, f"{name} z mínimo", 0.3)
            reach = (max(r0, r1) + CA.PROTRUSION) * CM
            check(max(-lo.x, hi.x, -lo.y, hi.y) <= reach + 0.1, f"{name} até {max(-lo.x, hi.x, -lo.y, hi.y):.1f} cm do eixo (máximo {reach:.0f})")
            for sock, ((x, y, z), _) in want.items():
                p = socket_location(mesh, sock)
                if p is not None:
                    check(math.dist((p.x, p.y, p.z), (x * CM, y * CM, z * CM)) <= 0.3, f"{sock} em ({p.x:.1f}, {p.y:.1f}, {p.z:.1f}), esperado ({x * CM:.1f}, {y * CM:.1f}, {z * CM:.1f})")
    check_common(check, v.asset("Fin"), m[v.asset("Fin")], [], slots)
    lo, hi = bounds(m[v.asset("Fin")])
    check(lo.x >= -0.2 and abs(hi.x - CA.FIN_SPAN * CM) <= 0.3 and hi.z <= CA.FIN_HEIGHT * CM + 0.3, f"{v.asset('Fin')} de {lo.x:.1f} a {hi.x:.1f} cm em +X")
    top = sum((socket_location(m[v.asset(p)], "Top").z for p in CA.STACK if p != "Fairing"), CA.REST * CM) + CA.PARTS["Fairing"][0] * CM
    check(top <= CA.MAX_HEIGHT * CM, f"{v.preset} montado pelos encaixes com {top / CM:.2f} m (máximo {CA.MAX_HEIGHT})")


def verify_parts(check, c, q, m):
    """Peças de foguete: o encaixe de baixo em z = 0, o socket Top no de cima, o diâmetro da classe e os motores dentro do bocal. Montada pelos
    encaixes, a pilha do pré-definido cabe na plataforma e no galpão."""
    slots = ROCKET_SLOTS + GLOSS + ("Foil", "Livery2", "Accent", "Glass")
    spots = {f"Engine_{k:02d}": (x, y, c.gimbal_z) for k, (x, y) in enumerate(q.engine_spots())}
    for part, length in c.lengths.items():
        for name in ((q.asset("Fairing_A"), q.asset("Fairing_B")) if part == "Fairing" else (q.asset(part),)):
            mesh = m[name]
            want = {} if part in ("Fairing", "SideNose") else {"Top": (0.0, 0.0, length)}
            if part in c.side:
                want.update({"Side_A": (0.0, c.radius, c.side[part]), "Side_B": (0.0, -c.radius, c.side[part])})
            want.update(spots if part == "Mount" else {"Engine_00": (0.0, 0.0, c.vac_gimbal_z)} if part == "MountVac" else {})
            hull = c.hull_sockets(part)
            want.update({k: p for k, (p, _) in hull.items()})
            check_common(check, name, mesh, list(want), slots, {k: yaw for k, (_, yaw) in hull.items()})
            lo, hi = bounds(mesh)
            check.near(hi.z, length * CM, f"{name} z máximo (o encaixe de cima)", 0.3)
            if part != "Mount":                 # na seção dos motores, as mantas descem um pouco
                check.near(lo.z, 0.0, f"{name} z mínimo (o encaixe de baixo)", 0.3)
            reach = (c.radius + c.protrusion) * CM
            check(max(-lo.x, hi.x, -lo.y, hi.y) <= reach + 0.1, f"{name} até {max(-lo.x, hi.x, -lo.y, hi.y):.1f} cm do eixo (máximo {reach:.0f})")
            for sock, (x, y, z) in want.items():
                p = socket_location(mesh, sock)
                if p is not None:
                    check(math.dist((p.x, p.y, p.z), (x * CM, y * CM, z * CM)) <= 0.3, f"{sock} em ({p.x:.1f}, {p.y:.1f}, {p.z:.1f}), esperado ({x * CM:.1f}, {y * CM:.1f}, {z * CM:.1f})")
    for part, e in (("Engine", q.engine), ("EngineVac", q.vac)):
        mesh = m[q.asset(part)]
        check_common(check, q.asset(part), mesh, ["Exhaust"], slots)
        lo, hi = bounds(mesh)
        check.near(lo.z, -e.length * CM, f"{q.asset(part)} z mínimo (a saída do bocal)", 0.3)
        check(max(-lo.x, hi.x, -lo.y, hi.y) <= e.exit_d / 2 * CM + 0.3, f"{q.asset(part)} dentro do diâmetro do bocal ({e.exit_d} m)")
    top = sum((socket_location(m[q.asset(p)], "Top").z for p in c.stack if p != "Fairing"), c.rest * CM) + c.lengths["Fairing"] * CM
    check(top <= c.max_height * CM + TOL, f"{q.preset} montado pelos encaixes com {top / CM:.2f} m (máximo {c.max_height})")


def verify_tracker(check, t, mesh):
    """Fileira que segue o Sol: o pivô no eixo do tubo, no meio dele. O giro sem bater nas estacas é conferido no gerador do Blender."""
    check_common(check, t.asset, mesh, [], BUILDING_SLOTS + GLOSS + ("Solar",))
    lo, hi = bounds(mesh)
    for axis, value in (("−Y", -lo.y), ("+Y", hi.y)):
        check.near(value, t.length / 2 * CM, f"{t.asset} {axis}")
    check(max(-lo.x, hi.x) <= t.chord / 2 * CM + 20.0 and abs(lo.x + hi.x) <= 2 * TOL, f"{t.asset} com {hi.x - lo.x:.0f} cm de largura, no meio do eixo")


def verify_turbine(check, t, tower, nacelle, rotor, slots):
    """Turbina em três peças: a torre do chão ao rolamento, a nacele assentada nele e o rotor centrado no eixo. A folga entre as pás e a torre
    é conferida no gerador do Blender."""
    check_common(check, t.tower, tower, ["Nacelle"], slots)
    lo, hi = bounds(tower)
    check.near(lo.z, t.low * CM, f"{t.tower} z mínimo (a fundação)")
    check.near(hi.z, t.yaw_z * CM, f"{t.tower} z máximo (o rolamento)")
    check_common(check, t.nacelle, nacelle, ["Rotor"], slots)
    check.near(bounds(nacelle)[0].z, t.nacelle_low * CM, f"{t.nacelle} z mínimo (o rolamento, ou o anel do gerador)")
    for mesh, name, want in ((tower, "Nacelle", (0.0, 0.0, t.yaw_z)), (nacelle, "Rotor", (t.overhang, 0.0, t.hub - t.yaw_z))):
        p = socket_location(mesh, name)
        if p is not None:
            check(math.dist((p.x, p.y, p.z), [v * CM for v in want]) <= TOL, f"{name} em ({p.x:.0f}, {p.y:.0f}, {p.z:.0f}), esperado {tuple(round(v * CM) for v in want)}")
    check_common(check, t.rotor, rotor, [], slots)
    hi = bounds(rotor)[1]
    check(abs(hi.z - t.radius * CM) <= 0.02 * t.radius * CM, f"{t.rotor}: a pá de cima vai a {hi.z:.0f} cm do eixo (raio {t.radius * CM:.0f})")


def main():
    unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX false")
    parent = surface_material()
    materials = {slot: slot_material(slot, parent) for slot in SLOTS}
    cloth = chute_material()
    materials.update({slot: slot_material(slot, cloth) for slot in CHUTE_SLOTS})
    vegetation = vegetation_material()
    env_surface = vegetation_material("M_EnvSurface", two_sided=False)
    parents = {**{s: vegetation for s in FLORA_SLOTS}, **{s: env_surface for s in PROP_SLOTS}}
    materials.update({slot: flora_material(slot, parents[slot]) for slot in ENV_SLOTS})
    per_species = {sp.folder: species_materials(sp, parents) for sp in F.SPECIES}
    per_variant = {v.name: variant_materials(sp, v, parents) for sp in F.SPECIES for v in sp.variants}
    # ART_ONLY (import.sh --only): importa e salva só os assets com esses prefixos, separados por vírgula. Os outros são só lidos, para a
    # verificação continuar completa.
    only = tuple(p for p in os.environ.get("ART_ONLY", "").split(",") if p)
    meshes = {}
    for name, dest in ASSETS.items():
        if only and not name.startswith(only):
            meshes[name] = unreal.load_asset(f"{dest}/{name}")
            continue
        print(f"importando {name} -> {dest}")
        meshes[name] = import_mesh(name, dest)
        sp = SPECIES_OF.get(name)
        apply_contract(meshes[name], {**materials, **per_species[sp.folder], **per_variant[name]} if sp else materials)
        if name in CHUTE_BELOW:
            chute_mesh(meshes[name], CHUTE_BELOW[name])

    errors = verify(meshes)
    if errors:
        print(f"{len(errors)} erro(s); nada foi salvo.")
        print("VERIFICACAO: FALHOU")
        return
    if only:
        for name, dest in ASSETS.items():
            if name.startswith(only):
                eal.save_asset(f"{dest}/{name}", only_if_is_dirty=False)
        # as plantas pedidas levam junto os materiais delas: a cor pode ter mudado no flora_params.py
        kinds = {SPECIES_OF[n].folder: SPECIES_OF[n] for n in ASSETS if n in SPECIES_OF and n.startswith(only)}
        painted = [f"{ENVIRONMENT}/{sp.biome}/{sp.folder}/MI_{sp.folder}_{slot}" for sp in kinds.values() for slot in sp.colors]
        for path in dict.fromkeys(CREATED + painted):
            eal.save_asset(path, only_if_is_dirty=False)
        print("VERIFICACAO: OK")
        return
    for path in [f"{MATERIALS}/M_VehicleSurface"] + [f"{MATERIALS}/M_ParachuteCloth"] + [f"{MATERIALS}/MI_Vehicle{s}" for s in SLOTS + CHUTE_SLOTS] + \
            [f"{ENV_MATERIALS}/M_Vegetation", f"{ENV_MATERIALS}/M_EnvSurface"] + \
            [f"{ENV_MATERIALS}/MI_Env{s}" for s in ENV_SLOTS] + \
            [f"{ENVIRONMENT}/{sp.biome}/{sp.folder}/MI_{sp.folder}_{slot}" for sp in F.SPECIES for slot in sp.colors] + \
            [f"{ENVIRONMENT}/{sp.biome}/{sp.folder}/MI_{v.name[3:]}_{slot}" for sp in F.SPECIES for v in sp.variants
             for slot in F.variant_colors(v)] + \
            [f"{d}/{n}" for n, d in ASSETS.items()]:
        eal.save_asset(path, only_if_is_dirty=False)
    print("VERIFICACAO: OK")


try:
    main()
except Exception:
    print(traceback.format_exc())
    print("VERIFICACAO: FALHOU")
finally:
    unreal.SystemLibrary.quit_editor()
