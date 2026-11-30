"""Converte os FBX de Intermediate/Art/ em GLB, para o visualizador 3D no navegador.

    blender -b -P Tools/Art/export_glb.py -- <pasta de saída>

Os GLB guardam a geometria, os nomes dos slots de material e os sockets (nós SOCKET_*), no mesmo
sistema de eixos do Blender (Z para cima, Y espelhado em relação à Unreal; veja FBX_MIRROR_Y).
Sem UV e sem cor de vértice: o visualizador pinta por slot.
"""

import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Quaternion

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "Intermediate" / "Art"


def flatten():
    """O FBX vem com a conversão de eixos assada (bake_space_transform), e o Blender devolve a peça
    girada e com escala 0,01. Aplica isso na malha e deixa os sockets nas posições de mundo, em metros."""
    for obj in [o for o in bpy.data.objects if o.type == "MESH"]:
        kids = [(c, c.matrix_world.copy()) for c in obj.children]
        obj.data.transform(obj.matrix_world)
        obj.matrix_world = Matrix.Identity(4)
        for c, mw in kids:
            # o importador do Blender põe +90° em X (e escala 0,01) nos empties; o socket da Unreal
            # é o que sobra, só o yaw
            loc, rot, _ = mw.decompose()
            rot = rot @ Quaternion((1.0, 0.0, 0.0), -math.pi / 2)
            c.matrix_parent_inverse = Matrix.Identity(4)
            c.matrix_world = Matrix.LocRotScale(loc, rot, None)


def main():
    out = Path(sys.argv[sys.argv.index("--") + 1]) if "--" in sys.argv else SRC / "glb"
    out.mkdir(parents=True, exist_ok=True)
    for fbx in sorted(SRC.glob("SM_*.fbx")):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.fbx(filepath=str(fbx))
        flatten()
        target = out / f"{fbx.stem}.glb"
        bpy.ops.export_scene.gltf(
            filepath=str(target),
            export_format="GLB",
            export_yup=False,
            export_texcoords=False,
            export_normals=True,
            export_vertex_color="NONE",
            export_materials="EXPORT",
            export_extras=False,
        )
        print(f"glb: {target.name} {target.stat().st_size / 1e6:.2f} MB")


main()
