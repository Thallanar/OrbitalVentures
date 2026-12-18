"""Refaz a cena do vídeo de abertura (Art/Identidade/OrbitalVentures_Hologram.blend) e renderiza os quadros.

    blender -b Art/Identidade/OrbitalVentures_Hologram.blend -P Tools/Art/build_intro.py -- [--frames=1,720] [--samples=N]

A cena é a original, feita com o ChatGPT; este script só troca o que precisa acompanhar o jogo: os arcos passam a ser os da estação de rastreamento
(Intermediate/Art/SM_TrackingStation_Orbit_*.fbx, gerados por build_tracking.py, com os satélites em lados opostos), e o giro de cada peça passa a ser o de
identity_params.py, num ciclo de CYCLE segundos que fecha. Salva a cena por cima do arquivo e escreve os quadros em Intermediate/Identity/frames/. O vídeo
é montado depois, com o ffmpeg (Tools/Art/intro.sh).
"""

import math
import sys
from pathlib import Path

import bpy

ART = Path(__file__).resolve().parent
sys.path.insert(0, str(ART))
import identity_params as P  # noqa: E402

ROOT = ART.parents[1]
FRAMES = ROOT / "Intermediate" / "Identity" / "frames"


def swap_orbit(name):
    """Troca a malha de um arco pela atual, mantendo o objeto (o pai inclinado, o material e a animação)."""
    obj = bpy.data.objects[name]
    mats = [m for m in obj.data.materials]
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(ROOT / "Intermediate" / "Art" / f"{name}.fbx"))
    new = [o for o in bpy.data.objects if o not in before]
    mesh = next(o for o in new if o.type == "MESH")
    size = lambda d: tuple(max(v.co[i] for v in d.vertices) - min(v.co[i] for v in d.vertices) for i in range(3))  # noqa: E731
    old_dims = size(obj.data)
    old = obj.data
    data = mesh.data.copy()
    data.transform(mesh.matrix_world)       # o importador põe a escala e o giro do FBX no objeto, e não na malha
    obj.data = data
    obj.data.materials.clear()
    for m in mats:
        obj.data.materials.append(m)
    for o in new:
        bpy.data.objects.remove(o)
    bpy.data.meshes.remove(old)
    new_dims = size(obj.data)
    print(f"{name}: {len(obj.data.vertices)} vértices, medidas da malha {tuple(round(c, 3) for c in old_dims)} -> {tuple(round(c, 3) for c in new_dims)}")
    if max(abs(a - b) for a, b in zip(old_dims, new_dims)) > 0.05:
        raise SystemExit(f"{name}: a malha nova não tem as medidas da antiga")


def spin(name, deg_per_s, frames):
    """Giro linear em Z, do primeiro quadro até o quadro seguinte ao último: assim o último emenda no primeiro."""
    obj = bpy.data.objects[name]
    obj.animation_data_clear()
    fps = bpy.context.scene.render.fps
    end = 1 + frames
    for f, z in ((1, 0.0), (end, math.radians(deg_per_s * frames / fps))):
        obj.rotation_euler = (0.0, 0.0, z)
        obj.keyframe_insert("rotation_euler", frame=f)
    for layer in obj.animation_data.action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for fc in bag.fcurves:
                    for k in fc.keyframe_points:
                        k.interpolation = "LINEAR"
    turns = deg_per_s * frames / fps / 360.0
    print(f"{name}: {deg_per_s} °/s, {turns:.3f} voltas no ciclo")
    if abs(turns - round(turns)) > 1e-6:
        raise SystemExit(f"{name}: não fecha um número inteiro de voltas")


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    opt = {a.split("=")[0]: a.split("=")[1] for a in args if "=" in a}
    scene = bpy.context.scene
    frames = round(P.CYCLE * scene.render.fps)
    for k in "ABC":
        swap_orbit(f"SM_TrackingStation_Orbit_{k}")
    spin("SM_TrackingStation_Globe", P.SPIN["Globe"], frames)
    for k in "ABC":
        spin(f"SM_TrackingStation_Orbit_{k}", P.SPIN[k], frames)
    scene.frame_start, scene.frame_end = 1, frames
    if "--samples" in opt:
        scene.cycles.samples = int(opt["--samples"])
    bpy.ops.wm.save_mainfile()
    print("cena salva:", bpy.data.filepath)
    if "--frames" in opt:
        a, b = (int(v) for v in opt["--frames"].split(","))
        FRAMES.mkdir(parents=True, exist_ok=True)
        scene.render.filepath = str(FRAMES / "ov_")
        scene.render.image_settings.file_format = "PNG"
        scene.frame_start, scene.frame_end = a, b
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for kind in ("OPTIX", "CUDA"):
            prefs.compute_device_type = kind
            prefs.get_devices()
            if any(d.type == kind for d in prefs.devices):
                for d in prefs.devices:
                    d.use = d.type == kind
                scene.cycles.device = "GPU"
                break
        bpy.ops.render.render(animation=True)


main()
