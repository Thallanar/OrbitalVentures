"""Converte os FBX de Intermediate/Art/ em GLB, para o visualizador 3D no navegador.

    blender -b -P Tools/Art/export_glb.py -- <pasta de saída>

Os GLB guardam a geometria, os nomes dos slots de material e os sockets (nós SOCKET_*), no mesmo
sistema de eixos do Blender (Z para cima, Y espelhado em relação à Unreal; veja FBX_MIRROR_Y).
Sem UV e sem cor de vértice: o visualizador pinta por slot.
"""

import sys
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "Intermediate" / "Art"


def main():
    out = Path(sys.argv[sys.argv.index("--") + 1]) if "--" in sys.argv else SRC / "glb"
    out.mkdir(parents=True, exist_ok=True)
    for fbx in sorted(SRC.glob("SM_*.fbx")):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.fbx(filepath=str(fbx))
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
