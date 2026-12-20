"""Gera o satélite Mirante-1 (corpo e asa solar) e exporta um FBX por asset em Intermediate/Art/.

    blender -b -P Tools/Art/build_mirante1.py               # só os FBX
    blender -b -P Tools/Art/build_mirante1.py -- --review   # FBX e Intermediate/Art/Imagens/revisao/satelites/mirante1/review_mirante*.png

A revisão usa os FBX do estágio 2 e da carenagem, então rode build_kestrel9.py antes.
Medidas em mirante1_params.py; regras em docs/Arte/ContratoDeModelagem.md, seção Satélite.
"""

import math
import random
import sys
from pathlib import Path

import bpy
from mathutils import Euler, Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from image_paths import image_path  # noqa: E402
import artlib  # noqa: E402
import kestrel9_params as K  # noqa: E402
import mirante1_params as P  # noqa: E402
from build_kestrel9 import export  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "Intermediate" / "Art"
HEX = 6


def hex_vertex(k, r=P.BUS_RADIUS, z=0.0):
    a = k * math.pi / 3
    return Vector((r * math.cos(a), r * math.sin(a), z))


def slanted_tube(part, cx, r, z_bottom, top, slot, outward, segments=64):
    """Tubo vertical em (cx, 0) de z_bottom até top(θ), para o para-sol de borda inclinada."""
    mi = part.slot(slot)
    bm = part.bm
    lo, hi = [], []
    for j in range(segments):
        a = 2 * math.pi * j / segments
        x, y = cx + r * math.cos(a), r * math.sin(a)
        lo.append(bm.verts.new((x, y, z_bottom)))
        hi.append(bm.verts.new((x, y, top(a))))
    for j in range(segments):
        k = (j + 1) % segments
        f = bm.faces.new([lo[j], lo[k], hi[k], hi[j]])
        f.normal_update()
        radial = Vector((math.cos(2 * math.pi * (j + 0.5) / segments), math.sin(2 * math.pi * (j + 0.5) / segments), 0))
        if (f.normal.dot(radial) > 0) != outward:
            f.normal_flip()
        part._finish(f, mi, True)
    return hi


def build_bus():
    part = artlib.Part("SM_Mirante1_Bus")
    rng = random.Random(41)
    zb, zt = P.BUS_BOTTOM_Z, P.BUS_TOP_Z

    # faces do hexágono: radiadores brancos em ±Y (onde as asas encostam), manta térmica nas outras
    for k in range(HEX):
        a0, a1 = k * math.pi / 3, (k + 1) * math.pi / 3
        if k in (1, 4):
            part.lathe([(P.BUS_RADIUS, zb), (P.BUS_RADIUS, zt)], "Body", HEX, a0, a1, smooth=False, panel=rng.random())
        else:
            v0, v1 = hex_vertex(k, z=zb), hex_vertex(k + 1, z=zb)
            part.crinkled(v0, v1, hex_vertex(k + 1, z=zt), hex_vertex(k, z=zt), "Foil", rng, nu=30, nv=40, amp=0.014,
                          outward=(math.cos(a0 + math.pi / 6), math.sin(a0 + math.pi / 6), 0))
    # tubos de calor nos radiadores
    for side in (1, -1):
        for z in (0.9, 1.5, 2.1, 2.7, 3.3):
            part.box((0.0, side * (P.BUS_FLAT + 0.003), z), (1.05, 0.006, 0.025), "Metal")

    # quinas, convés de cima e de baixo, aros
    for k in range(HEX):
        a = k * math.pi / 3
        v = hex_vertex(k, P.BUS_RADIUS - 0.015)
        part.box((v.x, v.y, (zb + zt) / 2), (0.05, 0.05, zt - zb), "Metal", rotation_z=a)
    part.lathe([(P.BUS_RADIUS, zt), (0.0, zt)], "Foil", HEX, smooth=False)
    part.lathe([(0.0, zb), (P.BUS_RADIUS, zb)], "Dark", HEX, smooth=False)
    for z0, z1 in ((zt - 0.05, zt + 0.02), (zb - 0.02, zb + 0.05)):
        r = P.BUS_RADIUS + 0.012
        part.lathe([(r, z0), (r, z1)], "Metal", HEX, smooth=False)
        part.lathe([(r, z1), (P.BUS_RADIUS - 0.03, z1)], "Metal", HEX, smooth=False)
        part.lathe([(P.BUS_RADIUS - 0.03, z0), (r, z0)], "Metal", HEX, smooth=False)

    # cinta de fixação sobre o flange do adaptador, e o cone até o corpo
    ci, co, ct, cz = P.CLAMP_INNER, P.CLAMP_OUTER, P.CLAMP_TOP_Z, P.FLANGE_Z
    part.lathe([(ci, cz), (co, cz)], "Metal", 64)
    part.lathe([(co, cz), (co, ct)], "Metal", 64)
    part.lathe([(ci, ct), (ci, cz)], "Dark", 64)
    part.lathe([(co - 0.02, ct), (P.CONE_TOP_RADIUS, zb)], "Metal", 64)
    for k in range(12):
        a = 2 * math.pi * k / 12
        r = co + 0.012
        part.box((r * math.cos(a), r * math.sin(a), (cz + ct) / 2 + 0.005), (0.025, 0.12, ct - cz - 0.01), "Metal", rotation_z=a)

    # propulsores de atitude, embaixo
    for deg in (30, 150, 210, 330):
        a = math.radians(deg)
        off = (0.85 * math.cos(a), 0.85 * math.sin(a))
        part.lathe([(0.06, zb - 0.12), (0.025, zb)], "Nozzle", 24, offset=off)
        part.lathe([(0.0, zb - 0.10), (0.055, zb - 0.10)], "Dark", 24, offset=off)
        part.lathe([(0.055, zb - 0.12), (0.06, zb - 0.12)], "Nozzle", 24, offset=off)

    # telescópio: tubo com faixa de pintura, para-sol inclinado, espelho primário e secundário
    tx, tr = P.TELESCOPE_X, P.TELESCOPE_RADIUS
    l0, l1 = P.TELESCOPE_LIVERY
    mid, amp = (P.TELESCOPE_TOP_LOW + P.TELESCOPE_TOP_HIGH) / 2, (P.TELESCOPE_TOP_HIGH - P.TELESCOPE_TOP_LOW) / 2

    def top(a):
        return mid + amp * math.cos(a)

    part.lathe([(tr, zt), (tr, l0)], "Body", 64, offset=(tx, 0))
    part.lathe([(tr, l0), (tr, l1)], "Livery", 64, offset=(tx, 0))
    outer = slanted_tube(part, tx, tr, l1, top, "Body", outward=True)
    inner = slanted_tube(part, tx, tr - 0.02, zt + 0.05, top, "Dark", outward=False)
    for j in range(len(outer)):
        k = (j + 1) % len(outer)
        f = part.bm.faces.new([outer[j], outer[k], inner[k], inner[j]])
        f.normal_update()
        if f.normal.z < 0:
            f.normal_flip()
        part._finish(f, part.slot("Metal"), False)
    part.lathe([(tr - 0.03, zt + 0.06), (0.30, zt + 0.045), (0.0, zt + 0.03)], "Metal", 64, offset=(tx, 0))
    for k in range(3):
        a = math.pi / 2 + k * 2 * math.pi / 3
        r = (tr - 0.02) / 2
        part.box((tx + r * math.cos(a), r * math.sin(a), 4.62), (tr - 0.02, 0.012, 0.05), "Dark", rotation_z=a)
    part.lathe([(0.0, 4.52), (0.12, 4.52)], "Metal", 32, offset=(tx, 0))
    part.lathe([(0.12, 4.52), (0.12, 4.70), (0.0, 4.70)], "Dark", 32, offset=(tx, 0))

    # rastreadores de estrelas e antena de dados no lado −X do convés
    for side in (1, -1):
        off = (-0.75, side * 0.47)
        part.lathe([(0.07, zt), (0.07, zt + 0.12)], "Metal", 24, offset=off)
        part.lathe([(0.07, zt + 0.12), (0.12, zt + 0.30)], "Dark", 24, offset=off)
        part.lathe([(0.12, zt + 0.30), (0.11, zt + 0.30)], "Metal", 24, offset=off)
        part.lathe([(0.11, zt + 0.30), (0.065, zt + 0.13)], "Dark", 24, offset=off)
        part.lathe([(0.065, zt + 0.13), (0.0, zt + 0.13)], "Dark", 24, offset=off)
    off = (-0.72, 0.0)
    part.lathe([(0.035, zt), (0.035, zt + 0.35)], "Metal", 16, offset=off)
    dish = [(0.28 * (1 - i / 10), zt + 0.35 + 0.15 * (1 - i / 10) ** 2) for i in range(11)]
    part.lathe(dish, "Body", 48, offset=off)
    part.lathe([(p[0], p[1] - 0.008) for p in reversed(dish)], "Metal", 48, offset=off)
    part.lathe([(0.015, zt + 0.35), (0.015, zt + 0.55), (0.0, zt + 0.55)], "Dark", 12, offset=off)

    # antenas de telemetria embaixo e suportes das asas
    for side in (1, -1):
        off = (-0.9, side * 0.3)
        part.lathe([(0.0, zb - 0.22), (0.04, zb - 0.22)], "Body", 16, offset=off)
        part.lathe([(0.04, zb - 0.22), (0.04, zb)], "Body", 16, offset=off)
        for x in (-0.45, 0.45):
            y = side * (P.BUS_FLAT + 0.035)
            part.box((x, y, P.WING_HINGE_Z), (0.10, 0.07, 0.14), "Metal")
            part.box((x, y, P.WING_HINGE_Z - P.WING_LENGTH + 0.25), (0.08, 0.07, 0.08), "Metal")

    obj = part.build(mirror_y=K.FBX_MIRROR_Y)
    artlib.socket(obj, "Wing_A", (0.0, P.WING_HINGE_Y, P.WING_HINGE_Z), K.FBX_MIRROR_Y)
    artlib.socket(obj, "Wing_B", (0.0, -P.WING_HINGE_Y, P.WING_HINGE_Z), K.FBX_MIRROR_Y, yaw=math.pi)
    artlib.socket(obj, "Aperture", (tx, 0.0, mid), K.FBX_MIRROR_Y)
    return obj


def build_wing():
    part = artlib.Part("SM_Mirante1_SolarWing")
    rng = random.Random(7)
    W, T, PL = P.WING_WIDTH, P.WING_THICKNESS, P.WING_PANEL_LENGTH

    # dobradiças no eixo X local e o braço até o primeiro painel
    for x in (-0.45, 0.45):
        part.box((x, 0.0, 0.0), (0.14, 0.06, 0.06), "Metal")
        dx, dy = 0.10 * (1 if x > 0 else -1), P.WING_YOKE - 0.03
        L = math.hypot(dx, dy)
        part.box((x + dx / 2, 0.03 + dy / 2, 0.0), (0.04, L, 0.04), "Metal", rotation_z=math.atan2(-dx, dy))
    part.box((0.0, P.WING_YOKE - 0.02, 0.0), (W - 0.04, 0.04, 0.04), "Metal")

    for i in range(P.WING_PANELS):
        y0 = P.WING_YOKE + i * (PL + P.WING_PANEL_GAP)
        y1 = y0 + PL
        part.box((0.0, (y0 + y1) / 2, 0.0), (W, PL, T), "Dark")
        for y in (y0 + 0.015, y1 - 0.015):
            part.box((0.0, y, 0.0), (W, 0.03, T + 0.006), "Metal")
        for x in (-W / 2 + 0.015, W / 2 - 0.015):
            part.box((x, (y0 + y1) / 2, 0.0), (0.03, PL, T + 0.006), "Metal")
        # células: 8 × 7 por painel, levemente acima do substrato
        nx, ny, g = 8, 7, 0.008
        x_a, x_b, y_a, y_b = -W / 2 + 0.04, W / 2 - 0.04, y0 + 0.04, y1 - 0.04
        cw, ch = (x_b - x_a) / nx, (y_b - y_a) / ny
        z = T / 2 + 0.001
        for a in range(nx):
            for b in range(ny):
                xa, ya = x_a + a * cw + g / 2, y_a + b * ch + g / 2
                f = part.quad([(xa, ya, z), (xa + cw - g, ya, z), (xa + cw - g, ya + ch - g, z), (xa, ya + ch - g, z)],
                              "Solar", normal=(0, 0, 1))
                for loop in f.loops:
                    loop[part.color] = (rng.random(), 0.0, 0.0, 1.0)
        if i < P.WING_PANELS - 1:
            for x in (-0.45, 0.45):
                part.box((x, y1 + P.WING_PANEL_GAP / 2, 0.0), (0.10, 0.05, 0.05), "Metal")

    return part.build(mirror_y=K.FBX_MIRROR_Y)


# --- Revisão ---------------------------------------------------------------------------------------

def place(obj, matrix):
    inst = bpy.data.objects.new(obj.name + ".view", obj.data)
    inst.matrix_world = matrix
    bpy.context.scene.collection.objects.link(inst)
    return inst


def wings(bus, wing, base, stowed):
    """As duas asas nos sockets. No Blender a geometria está espelhada em Y, então "recolhida"
    (+Y local da Unreal para −Z do corpo) é +90° em torno do X local."""
    for child in bus.children:
        if "SOCKET_Wing_" in child.name:
            m = Matrix.LocRotScale(child.location, child.rotation_euler, None)
            angle = math.radians(90 if K.FBX_MIRROR_Y else -90) if stowed else 0.0
            place(wing, base @ m @ Matrix.Rotation(angle, 4, "X"))


def review(bus, wing):
    scene = bpy.context.scene
    bus.hide_render = wing.hide_render = True

    # lançamento: em cima do estágio 2, com a metade B da carenagem atrás
    for name in ("SM_Kestrel9_Stage2", "SM_Kestrel9_Fairing_B"):
        bpy.ops.import_scene.fbx(filepath=str(OUT / f"{name}.fbx"))
        for o in bpy.context.selected_objects:
            if o.type == "MESH" and name.endswith("Stage2"):
                o.location.z -= K.STAGE2_LENGTH
            if o.type == "EMPTY":
                o.hide_render = True
    place(bus, Matrix())
    wings(bus, wing, Matrix(), stowed=True)

    # em órbita, aberto, afastado
    base = Matrix.Translation((0, -16, 6)) @ Euler((0.0, 0.0, math.radians(-25))).to_matrix().to_4x4()
    place(bus, base)
    wings(bus, wing, base, stowed=False)

    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy = 4.5
    sun.data.angle = math.radians(1.0)
    sun.rotation_euler = (math.radians(60), 0, math.radians(-115))
    scene.collection.objects.link(sun)
    world = bpy.data.worlds.new("World")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.05, 0.06, 0.09, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 2.0
    scene.world = world

    artlib.review_render(scene, 48)
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = "AgX"
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    scene.collection.objects.link(cam)
    scene.camera = cam

    def shoot(path, location, target, lens):
        cam.location = Vector(location)
        cam.rotation_euler = (Vector(target) - cam.location).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = lens
        cam.data.clip_end = 500
        scene.render.resolution_x, scene.render.resolution_y = 1600, 1000
        path = image_path(path)
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        print("revisão:", path)

    shoot(OUT / "review_mirante_stowed.png", (8.5, -5.0, 4.5), (0, 0, 2.6), 32)
    shoot(OUT / "review_mirante_deployed.png", (9.0, -26.0, 12.0), (0, -16, 7.5), 30)
    shoot(OUT / "review_mirante_top.png", (3.2, -2.6, 7.0), (0.0, 0.0, 4.4), 35)


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    artlib.reset_scene()
    OUT.mkdir(parents=True, exist_ok=True)
    built = []
    for make in (build_bus, build_wing):
        obj = make()
        built.append(obj)
        lo = Vector([min(v.co[i] for v in obj.data.vertices) for i in range(3)])
        hi = Vector([max(v.co[i] for v in obj.data.vertices) for i in range(3)])
        print(f"{obj.name:24s} tri={artlib.triangle_count(obj):7d}  slots={[m.name for m in obj.data.materials]}"
              f"  min=({lo.x:.3f}, {lo.y:.3f}, {lo.z:.3f}) max=({hi.x:.3f}, {hi.y:.3f}, {hi.z:.3f})")
        if "--no-export" not in args:
            print("  ->", export(obj))
        for child in obj.children:
            child.name = f"{obj.name}:{child.name}"

    # envelope real, vértice a vértice: corpo e asas recolhidas dentro da carenagem
    bus, wing = built
    worst = max(math.hypot(v.co.x, v.co.y) for v in bus.data.vertices)
    for child in bus.children:
        if "SOCKET_Wing_" in child.name:
            m = Matrix.LocRotScale(child.location, child.rotation_euler, None) @ \
                Matrix.Rotation(math.radians(90 if K.FBX_MIRROR_Y else -90), 4, "X")
            worst = max(worst, max(math.hypot(*(m @ v.co).xy) for v in wing.data.vertices))
    print(f"envelope: raio máximo recolhido {worst:.3f} m (limite {P.ENVELOPE_RADIUS:.3f})")
    if worst > P.ENVELOPE_RADIUS:
        raise SystemExit("satélite recolhido fora do envelope da carenagem")

    if "--review" in args:
        review(bus, wing)


if __name__ == "__main__":
    main()
