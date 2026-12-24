"""O vídeo da abertura do paraquedas da Arraia: ela rola na pista, a tampa salta, o extrator puxa a bolsa, e o velame estica, para meio aberto e enche.

    blender -b --factory-startup -P Tools/Art/arraia_pouso.py -- [--quadros=0,30,60] [--previa]

Renderiza os quadros em Intermediate/Clips/arraia_pouso/ (só os de `--quadros`, se vier) e, no fim, monta Intermediate/Art/Imagens/revisao/naves/arraia/
arraia_paraquedas.mp4. O velame é animado com as formas gravadas nos mapas de UV da própria peça (chute_motion.py), como a Unreal vai fazer.
O ffmpeg é o do sistema (o do Anaconda, que pode vir antes no PATH, não tem o libx264); FFMPEG troca o caminho."""

import math
import os
import subprocess
import sys
from pathlib import Path

ART = Path(__file__).resolve().parent
sys.path.insert(0, str(ART))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import arraia_params as P  # noqa: E402
import artlib  # noqa: E402
import build_arraia as A  # noqa: E402
import build_rocket_parts as G  # noqa: E402
import chute_motion as CM  # noqa: E402
import kestrel9_params as K  # noqa: E402

ROOT = ART.parents[1]
FRAMES = ROOT / "Intermediate" / "Clips" / "arraia_pouso"
VIDEO = ROOT / "Intermediate" / "Art" / "Imagens" / "revisao" / "naves" / "arraia" / "arraia_paraquedas.mp4"
FPS, START, LENGTH = 30, 1.0, 7.4               # quadros por segundo, quando a tampa se solta e a duração
SPEED = 52.0                                    # m/s, no toque
Tr = Matrix.Translation


def R(a, ax):
    return Matrix.Rotation(math.radians(a), 4, ax)


def speed(t):
    """A velocidade no chão: o paraquedas cheio freia a uns 5 m/s²."""
    if t <= CM.REEF_IN[0]:
        return SPEED
    v, s = SPEED, CM.REEF_IN[0]
    while s < t:
        v -= 0.01 * (5.0 * CM.part_of(s, CM.FULL_IN) + 1.2) * (v / SPEED) ** 2
        s += 0.01
    return v


def shapes(obj):
    """As três formas de uma peça, lidas da malha pronta: os vértices e as diferenças que estão nos mapas de UV (em metros, sem o espelho do Y)."""
    me = obj.data
    n = len(me.vertices)
    co = np.empty(n * 3)
    me.vertices.foreach_get("co", co)
    co = co.reshape(n, 3)
    side = -1.0 if K.FBX_MIRROR_Y else 1.0
    co[:, 1] *= side
    of = np.empty(len(me.loops), dtype=int)
    me.loops.foreach_get("vertex_index", of)
    uv = []
    for name in CM.LAYERS:
        d = np.empty(len(me.loops) * 2)
        me.uv_layers[name].data.foreach_get("uv", d)
        v = np.zeros((n, 2))
        v[of] = d.reshape(-1, 2)
        uv.append(v)
    a = np.column_stack([uv[0], uv[2][:, 0]])
    b = np.column_stack([uv[1], uv[2][:, 1]])
    return co, a, b, side


def bend(obj, shape, reach, inflate):
    co, a, b, side = shape
    q = CM.deform(co, a, b, reach, inflate)
    q[:, 1] *= side
    obj.data.vertices.foreach_set("co", q.ravel())
    obj.data.update()


def runway():
    """A pista, com as faixas e as juntas do concreto, para se ver a velocidade. Ela corre para trás, e a nave fica parada."""
    def plate(name, color, quads, z):
        me = bpy.data.meshes.new(name)
        vs = [(x, y, z) for x0, x1, y0, y1 in quads for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
        me.from_pydata(vs, [], [tuple(range(4 * k, 4 * k + 4)) for k in range(len(quads))])
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*color, 1)
        m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.9
        me.materials.append(m)
        o = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(o)
        return o
    lo, hi = -160.0, 620.0
    n = int((hi - lo) / 6)
    return [plate("Pista", (0.17, 0.17, 0.175), [(lo, hi, -22.0, 22.0)], 0.002),
            plate("Juntas", (0.10, 0.10, 0.105), [(lo + 6 * k, lo + 6 * k + 0.07, -22.0, 22.0) for k in range(n)] + [(lo, hi, y - 0.03, y + 0.03) for y in (-15, -7.5, 7.5, 15)], 0.004),
            plate("Faixas", (0.72, 0.72, 0.70), [(lo + 24 * k, lo + 24 * k + 12, -0.45, 0.45) for k in range(n // 4)] + [(lo, hi, y - 0.45, y + 0.45) for y in (-20, 20)], 0.006)]


def cap_pose(t, drop):
    """A tampa, a partir do tubo: as molas a empurram, o vento a leva para trás girando, e ela cai, quica e fica para trás com a pista."""
    if t <= 0:
        return Matrix()
    z = -(3.0 * t + 0.5 * 26.0 * t * t)
    x, vx, s = 0.0, -2.2, 0.0                    # +X da peça é para baixo
    bounces = 0
    while s < t:
        vx += 9.81 * 0.01
        x += vx * 0.01
        if x > drop and vx > 0:
            x, vx, bounces = drop, -vx * 0.35, bounces + 1
        s += 0.01
    return Tr((x, 0.9 * t, z)) @ R(-420 * t, "Y") @ R(150 * t, "X")


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    picked = next(([int(q) for q in a.split("=")[1].split(",")] for a in args if a.startswith("--quadros=")), None)
    artlib.reset_scene()
    G.use(G.P.SMALL)
    objs = {}
    for name in P.PIECES:
        if name != "Adapter":
            objs[P.asset(name)] = A.make(name).build(mirror_y=K.FBX_MIRROR_Y)
    G.big_scene(objs)
    sc = bpy.context.scene
    bpy.data.objects["Ground"].data.materials[0].node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.20, 0.24, 0.13, 1)
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1920, 1080, 33 if "--previa" in args else 100
    sc.cycles.samples = 16 if "--previa" in args else 40
    sc.render.fps = FPS
    sc.render.use_motion_blur, sc.render.motion_blur_shutter = True, 0.5
    sc.view_settings.exposure = 0.15
    lie = Tr((0, 0, P.GROUND_X)) @ R(90, "Y")
    flip = Matrix.Diagonal((1, -1, 1, 1)) if K.FBX_MIRROR_Y else Matrix()
    moving = ("ChuteCap", "ChuteBag", "ChutePilot", "Chute")
    A.put(objs, [x for x in A.transforms(gear=1.0, elevon=-15.0) if x[0] not in moving], lie)
    out = dict(zip(moving, A.put(objs, [(n, Matrix(), n) for n in moving], lie)))
    shape = {n: shapes(out[n]) for n in ("ChutePilot", "Chute")}
    c = Vector(P.sockets("Body")["Chute"][0])
    drop = P.GROUND_X - c.x - 0.03
    road = runway()
    total = round(LENGTH * FPS)
    run = [0.0]                                  # quanto a nave andou em cada quadro
    for f in range(total + 1):
        run.append(run[-1] + speed(f / FPS - START) / FPS)
    for o in road:                               # com quadros-chave, a pista sai borrada pelo movimento
        for f in range(total + 1):
            o.location.x = -run[f]
            o.keyframe_insert("location", index=0, frame=f)
    cam = sc.camera
    FRAMES.mkdir(parents=True, exist_ok=True)
    near = (Vector((-5.4, 2.7, 4.2)), Vector((-1.3, 0.0, 2.8)), 34.0)              # o Y da vista já é o do Blender
    far = (Vector((-33.0, 17.5, 6.6)), Vector((-10.9, 0.0, 2.6)), 35.0)
    low = 99.0
    for f in picked if picked is not None else range(total):
        t = f / FPS - START
        s = CM.pose(t, A.MAIN, A.PILOT, P.CHUTE_BAG[1], P.CHUTE_BAG[2])
        live = t - CM.REEF_IN[0]
        grow = CM.part_of(t, (CM.REEF_IN[0], CM.FULL_IN[1]))
        # cheio, ele balança devagar em volta do gancho, e o extrator treme mais; sempre um pouco para cima, para a boca não raspar na pista
        sway = R(grow * (P.CHUTE_RISE + 0.35 * math.sin(2.1 * live)), "Y") @ R(1.1 * grow * math.sin(1.6 * live + 0.6), "X") if live > 0 else Matrix()
        shake = R(1.6 * math.sin(11.0 * t), "X") @ R(1.3 * math.sin(8.3 * t + 1), "Y")
        base = lie @ Tr(c)
        place = {"ChuteCap": base @ cap_pose(t, drop), "ChuteBag": base @ sway @ Tr((0, 0, s["bag"])), "ChutePilot": base @ sway @ Tr((0, 0, s["bag"])) @ shake, "Chute": base @ sway}
        for n, m in place.items():
            out[n].matrix_world = flip @ m @ flip
        out["ChutePilot"].hide_render, out["Chute"].hide_render = not s["pilot_on"], not s["main_on"]
        bend(out["ChutePilot"], shape["ChutePilot"], *s["pilot"])
        bend(out["Chute"], shape["Chute"], *s["main"])
        if s["main_on"]:                         # a menor altura do velame sobre a pista
            w = np.empty(len(out["Chute"].data.vertices) * 3)
            out["Chute"].data.vertices.foreach_get("co", w)
            m = np.array(out["Chute"].matrix_world)
            low = min(low, ((w.reshape(-1, 3) @ m[2, :3]) + m[2, 3]).min())
        k = CM.ease(CM.part_of(t, (0.35, 1.55)))
        cam.location = near[0].lerp(far[0], k)
        cam.rotation_euler = (near[1].lerp(far[1], k) - cam.location).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens, cam.data.clip_start, cam.data.clip_end = near[2] + (far[2] - near[2]) * k, 0.1, 3000
        sc.frame_set(f)
        sc.render.filepath = str(FRAMES / f"q{f:04d}.png")
        bpy.ops.render.render(write_still=True)
    print(f"o velame passa a {100 * low:.0f} cm da pista")
    if low < 0.03:
        sys.exit("o velame raspa na pista")
    if picked is None:
        VIDEO.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run([os.environ.get("FFMPEG", "/usr/bin/ffmpeg"), "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", str(FRAMES / "q%04d.png"), "-c:v", "libx264", "-crf", "18", "-preset", "slow",
                        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(VIDEO)], check=True)
        print("vídeo:", VIDEO)


main()
