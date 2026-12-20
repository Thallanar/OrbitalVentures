"""Gera o Kestrel 9 e os motores Harrier-1 e exporta um FBX por asset em Intermediate/Art/.

    blender -b -P Tools/Art/build_kestrel9.py               # só os FBX
    blender -b -P Tools/Art/build_kestrel9.py -- --review   # FBX e Intermediate/Art/Imagens/revisao/

As medidas vêm de kestrel9_params.py. As regras (eixos, pivôs, sockets, slots) estão em
docs/Arte/ContratoDeModelagem.md.
"""

import math
import random
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from image_paths import image_path  # noqa: E402
import artlib  # noqa: E402
import kestrel9_params as P  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "Intermediate" / "Art"


# --- Peças ----------------------------------------------------------------------------------------

def wall(part, z0, z1, bands, rng=None, welds=True, slot="Body", radius=P.RADIUS, segments=P.SEGMENTS):
    """Parede cilíndrica de z0 a z1, trocando para Livery nas faixas. Cada troca é uma quina dura.

    Com `welds`, divide a parede em anéis de ~WELD_PITCH com um sulco de solda entre eles. Com `rng`,
    cada painel (trecho entre soldas ou faixas) ganha a sua variação de rugosidade."""
    h = P.WELD_HALF_WIDTH
    edges = {z0, z1} | {e for band in bands for e in band if z0 < e < z1}
    weld_z = []
    if welds:
        n = max(1, round((z1 - z0) / P.WELD_PITCH))
        for i in range(1, n):
            w = z0 + (z1 - z0) * i / n
            if all(abs(w - e) > 0.15 for e in edges):
                weld_z.append(w)

    def slot_at(z):
        return "Livery" if any(b0 <= z <= b1 for b0, b1 in bands) else slot

    breaks = sorted(edges | set(weld_z))
    for a, b in zip(breaks, breaks[1:]):
        a2 = a + h if a in weld_z else a
        b2 = b - h if b in weld_z else b
        panel = rng.random() if rng else 0.0
        part.lathe([(radius, a2), (radius, b2)], slot_at((a + b) / 2), segments, panel=panel)
    for w in weld_z:
        d = P.WELD_DEPTH
        part.lathe([(radius, w - h), (radius - d, w - 0.4 * h), (radius - d, w + 0.4 * h), (radius, w + h)],
                   slot_at(w), segments)


def inset_band(part, z0, z1, depth, slot, radius=P.RADIUS, segments=P.SEGMENTS):
    """Faixa rebaixada com quinas duras, para emendas estruturais."""
    part.lathe([(radius, z0), (radius - depth, z0 + depth)], slot, segments)
    part.lathe([(radius - depth, z0 + depth), (radius - depth, z1 - depth)], slot, segments)
    part.lathe([(radius - depth, z1 - depth), (radius, z1)], slot, segments)


def frame(part, r_wall, zc, height, depth, slot="Metal", segments=P.SEGMENTS):
    """Anel de reforço preso numa parede interna em r_wall, saindo para o eixo."""
    z0, z1, ri = zc - height / 2, zc + height / 2, r_wall - depth
    part.lathe([(r_wall, z1), (ri, z1)], slot, segments)
    part.lathe([(ri, z1), (ri, z0)], slot, segments)
    part.lathe([(ri, z0), (r_wall, z0)], slot, segments)


def pusher(part, a, r, top):
    """Empurrador de separação: cilindro, haste e sapata, com duas braçadeiras até a parede."""
    off = (r * math.cos(a), r * math.sin(a))
    seg = 24
    part.lathe([(0.0, top - 1.0), (0.075, top - 1.0)], "Metal", seg, offset=off)
    part.lathe([(0.075, top - 1.0), (0.075, top - 0.30)], "Metal", seg, offset=off)
    part.lathe([(0.075, top - 0.30), (0.03, top - 0.30)], "Metal", seg, offset=off)
    part.lathe([(0.03, top - 0.30), (0.03, top - 0.09)], "Metal", seg, offset=off)
    part.lathe([(0.03, top - 0.09), (0.07, top - 0.09)], "Metal", seg, offset=off)
    part.lathe([(0.07, top - 0.09), (0.07, top - 0.05)], "Metal", seg, offset=off)
    part.lathe([(0.07, top - 0.05), (0.0, top - 0.05)], "Metal", seg, offset=off)
    wall_r = P.RADIUS - P.S1_INTERSTAGE_WALL
    rb = (r + 0.06 + wall_r) / 2
    for z in (top - 0.85, top - 0.45):
        part.box((rb * math.cos(a), rb * math.sin(a), z), (wall_r - r - 0.05, 0.06, 0.12), "Dark", rotation_z=a)


def raceway(part, z0, z1):
    """Conduíte no lado −X, quase todo encostado no casco."""
    depth = P.RACEWAY_DEPTH + 0.02
    x = -(P.RADIUS + P.RACEWAY_DEPTH - depth / 2)
    part.box((x, 0.0, (z0 + z1) / 2), (depth, P.RACEWAY_WIDTH, z1 - z0), "Dark")
    # tampas nas pontas, um pouco mais largas
    for z in (z0 + 0.06, z1 - 0.06):
        part.box((x - 0.005, 0.0, z), (depth + 0.01, P.RACEWAY_WIDTH + 0.04, 0.12), "Metal")


def build_stage1():
    part = artlib.Part("SM_Kestrel9_Stage1")
    R, top = P.RADIUS, P.STAGE1_LENGTH
    zi = P.S1_INTERSTAGE_BOTTOM_Z

    # fundo: placa térmica e saia dos motores
    part.lathe([(0.0, P.S1_HEATSHIELD_Z), (R - 0.03, P.S1_HEATSHIELD_Z)], "Dark", P.SEGMENTS)
    part.lathe([(R - 0.03, P.S1_HEATSHIELD_Z), (R, P.S1_HEATSHIELD_Z + 0.03)], "Metal", P.SEGMENTS)
    part.lathe([(R, P.S1_HEATSHIELD_Z + 0.03), (R, P.S1_SKIRT_TOP_Z)], "Metal", P.SEGMENTS)

    # tanques: anéis soldados, emenda rebaixada no domo comum e a junção com o interestágio
    rng = random.Random(P.PANEL_SEED)
    dz = P.S1_COMMON_DOME_Z
    wall(part, P.S1_SKIRT_TOP_Z, dz, P.S1_LIVERY_BANDS, rng)
    inset_band(part, dz, dz + 0.10, 0.012, "Metal")
    wall(part, dz + 0.10, zi - 0.10, P.S1_LIVERY_BANDS, rng)
    inset_band(part, zi - 0.10, zi, 0.008, "Metal")

    # interestágio: casco em compósito (sem soldas), aro de separação, parede interna e domo do tanque
    wall(part, zi, top - 0.12, P.S1_LIVERY_BANDS, rng, welds=False)
    part.lathe([(R, top - 0.12), (R, top)], "Metal", P.SEGMENTS)
    ri = R - P.S1_INTERSTAGE_WALL
    part.lathe([(R, top), (ri, top)], "Metal", P.SEGMENTS)
    part.lathe([(ri, top), (ri, zi)], "Dark", P.SEGMENTS)
    dome = [(ri * math.cos(a), zi + P.S1_TOP_DOME_RISE * math.sin(a))
            for a in (math.pi / 2 * i / 16 for i in range(17))]
    part.lathe(dome, "Metal", P.SEGMENTS)

    # estrutura por dentro do interestágio: três anéis de reforço e as longarinas verticais
    fd = P.S1_INTERSTAGE_FRAME_DEPTH
    for zc in (zi + 1.0, zi + P.INTERSTAGE_HEIGHT * 0.5, top - 0.30):
        frame(part, ri, zc, 0.10, fd)
    n = P.S1_INTERSTAGE_STRINGERS
    for k in range(n):
        a = 2 * math.pi * (k + 0.5) / n  # meio passo: longe dos empurradores em 45°
        r = ri - 0.022
        part.box((r * math.cos(a), r * math.sin(a), (zi + 0.05 + top - 0.05) / 2),
                 (0.045, 0.05, top - zi - 0.10), "Metal", rotation_z=a)

    # empurradores da separação, a 45° dos eixos
    for k in range(4):
        pusher(part, math.pi / 4 + k * math.pi / 2, ri - fd - 0.09, top)

    # pontos de fixação na base, dentro da saia
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        r = R - 0.16
        part.box((r * math.cos(a), r * math.sin(a), P.S1_HEATSHIELD_Z + 0.25), (0.3, 0.3, 0.5), "Metal", rotation_z=a)

    raceway(part, *P.S1_RACEWAY)

    obj = part.build(mirror_y=P.FBX_MIRROR_Y)
    artlib.socket(obj, "Top", (0.0, 0.0, top), P.FBX_MIRROR_Y)
    for i, (x, y) in enumerate(P.stage1_engine_positions()):
        artlib.socket(obj, f"Engine_{i:02d}", (x, y, P.S1_GIMBAL_Z), P.FBX_MIRROR_Y)
    return obj


def build_stage2():
    part = artlib.Part("SM_Kestrel9_Stage2")
    R, top = P.RADIUS, P.STAGE2_LENGTH

    part.lathe([(0.0, 0.0), (0.55, 0.0)], "Dark", P.SEGMENTS)
    part.lathe([(0.55, 0.0), (R, 0.0)], "Metal", P.SEGMENTS)
    part.lathe([(R, 0.0), (R, P.S2_AFT_RING_TOP_Z)], "Metal", P.SEGMENTS)
    wall(part, P.S2_AFT_RING_TOP_Z, P.S2_FWD_RING_BOTTOM_Z, P.S2_LIVERY_BANDS, random.Random(P.PANEL_SEED + 1))
    part.lathe([(R, P.S2_FWD_RING_BOTTOM_Z), (R, top)], "Metal", P.SEGMENTS)

    # topo: aro da interface de carga, convés rebaixado e adaptador cônico com anel de parafusos
    rim, deck = R - 0.11, P.S2_DECK_Z
    rb, rf, zf = P.S2_ADAPTER_BASE_RADIUS, P.S2_ADAPTER_FLANGE_RADIUS, P.S2_ADAPTER_FLANGE_Z
    part.lathe([(R, top), (rim, top)], "Metal", P.SEGMENTS)
    part.lathe([(rim, top), (rim, deck)], "Metal", P.SEGMENTS)
    part.lathe([(rim, deck), (rb, deck)], "Dark", P.SEGMENTS)
    part.lathe([(rb, deck), (rf, zf)], "Metal", P.SEGMENTS)
    part.lathe([(rf, zf), (rf - 0.14, zf)], "Metal", P.SEGMENTS)
    part.lathe([(rf - 0.14, zf), (rf - 0.14, deck + 0.05)], "Dark", P.SEGMENTS)
    part.lathe([(rf - 0.14, deck + 0.05), (0.0, deck + 0.05)], "Dark", P.SEGMENTS)
    rbolt = rf - 0.07
    for k in range(P.S2_BOLT_COUNT):
        a = 2 * math.pi * k / P.S2_BOLT_COUNT
        part.lathe([(0.016, zf), (0.016, zf + 0.012), (0.0, zf + 0.012)], "Metal", 8,
                   offset=(rbolt * math.cos(a), rbolt * math.sin(a)))
    # nervuras sobre o cone do adaptador, seguindo a inclinação
    def cone_z(r):
        return deck + (zf - deck) * (rb - r) / (rb - rf)

    r0, r1, hgt = rf + 0.03, rb - 0.04, 0.045
    for k in range(12):
        a = 2 * math.pi * (k + 0.5) / 12
        part.prism([(r1, cone_z(r1) - 0.01), (r0, cone_z(r0) - 0.01), (r0, cone_z(r0) + hgt * 0.6),
                    (r1, cone_z(r1) + hgt)], a, 0.03, "Metal")

    raceway(part, *P.S2_RACEWAY)

    obj = part.build(mirror_y=P.FBX_MIRROR_Y)
    artlib.socket(obj, "Top", (0.0, 0.0, top), P.FBX_MIRROR_Y)
    artlib.socket(obj, "Engine_00", (0.0, 0.0, P.S2_GIMBAL_Z), P.FBX_MIRROR_Y)
    return obj


def offset_inward(profile, w):
    """Desloca um perfil anti-horário (r, z) para dentro da peça, pela normal."""
    out = []
    n = len(profile)
    for i, (r, z) in enumerate(profile):
        r0, z0 = profile[max(i - 1, 0)]
        r1, z1 = profile[min(i + 1, n - 1)]
        tr, tz = r1 - r0, z1 - z0
        L = math.hypot(tr, tz)
        nr, nz = tz / L, -tr / L  # normal para fora
        out.append((max(0.0, r - w * nr), z - w * nz))
    return out


def build_fairing_half(name, theta0, theta1):
    part = artlib.Part(name)
    R, H, w = P.FAIRING_DIAMETER / 2, P.FAIRING_LENGTH, P.FAIRING_WALL
    nose = artlib.ogive(R, P.FAIRING_CYL_HEIGHT, H - P.FAIRING_CYL_HEIGHT, P.FAIRING_NOSE_RADIUS)
    outer = [(R, 0.0), (R, P.FAIRING_CYL_HEIGHT)] + nose[1:]
    inner = offset_inward(outer, w)
    inner[0] = (R - w, 0.0)
    seg = P.SEGMENTS

    # casca externa: cilindro com a faixa, depois a ogiva
    bands = P.FAIRING_LIVERY_BANDS
    cuts = sorted({0.0, P.FAIRING_CYL_HEIGHT, *[z for b in bands for z in b]})
    for a, b in zip(cuts, cuts[1:]):
        mid = (a + b) / 2
        s = "Livery" if any(b0 <= mid <= b1 for b0, b1 in bands) else "Body"
        part.lathe([(R, a), (R, b)], s, seg, theta0, theta1)
    part.lathe(nose, "Body", seg, theta0, theta1)

    # casca interna (descendo), aro da base
    part.lathe(list(reversed(inner)), "Dark", seg, theta0, theta1)
    part.lathe([(R - w, 0.0), (R, 0.0)], "Metal", seg, theta0, theta1)

    # trilhos de separação: fecham a espessura nos dois planos de corte
    bm, mi = part.bm, part.slot("Metal")
    for theta, want in ((theta0, -1.0), (theta1, 1.0)):
        c, s = math.cos(theta), math.sin(theta)
        # normal do plano de corte, apontando para fora da metade
        normal = Vector((-s, c, 0.0)) * want
        vo = [bm.verts.new((r * c, r * s, z)) for r, z in outer]
        vi = [bm.verts.new((r * c, r * s, z)) for r, z in inner]
        for k in range(len(outer) - 1):
            f = bm.faces.new([vo[k], vo[k + 1], vi[k + 1], vi[k]])
            f.normal_update()
            if f.normal.dot(normal) < 0:
                f.normal_flip()
            f.material_index = mi
            f.smooth = False
            for loop in f.loops:
                p = loop.vert.co
                loop[part.uv].uv = (math.hypot(p.x, p.y), p.z)
                loop[part.color] = (0.0, 0.0, 0.0, 1.0)

    return part.build(mirror_y=P.FBX_MIRROR_Y)


def build_engine(e):
    part = artlib.Part("SM_" + e.name)
    seg = P.ENGINE_SEGMENTS
    wl = e.wall
    tr, re = e.throat_radius, e.exit_radius

    # suporte do gimbal e cabeça da câmara de combustão
    part.lathe([(e.mount_radius, e.chamber_top_z), (e.mount_radius, e.mount_top_z), (0.0, e.mount_top_z)], "Metal", seg)
    part.lathe([(e.chamber_radius, e.chamber_top_z), (e.mount_radius, e.chamber_top_z)], "Metal", seg)
    part.lathe([(e.chamber_radius, e.chamber_bottom_z), (e.chamber_radius, e.chamber_top_z)], "Metal", seg)
    converge = [(tr + wl + (e.chamber_radius - tr - wl) * (1 - math.cos(math.pi / 2 * i / 8)) ** 0.8,
                 e.throat_z + (e.chamber_bottom_z - e.throat_z) * i / 8) for i in range(9)]
    part.lathe(converge, "Metal", seg)

    # bocal: externo subindo, aba da saída, interno descendo, fundo da garganta
    outer = list(reversed(artlib.bell(tr + wl, re + wl, e.throat_z, e.exit_z, n=48)))
    if e.extension_start is None:
        part.lathe(outer, "Nozzle", seg)
    else:
        lower = [p for p in outer if p[1] <= e.extension_start]
        upper = [p for p in outer if p[1] >= e.extension_start]
        part.lathe(lower, "Nozzle", seg)
        part.lathe(upper, "Metal", seg)
    part.lathe([(re, e.exit_z), (re + wl, e.exit_z)], "Nozzle", seg)
    part.lathe(artlib.bell(tr, re, e.throat_z, e.exit_z, n=48), "Nozzle", seg)
    part.lathe([(0.0, e.throat_z), (tr, e.throat_z)], "Dark", seg)

    # anéis de reforço no sino
    def ring_at(t, height, depth):
        z = e.throat_z + (e.exit_z - e.throat_z) * t
        r = tr + wl + (re - tr) * (1 - (1 - t) ** 2.4)
        dz = height / 2
        part.lathe([(r - 0.002, z - dz), (r + depth, z - dz), (r + depth, z + dz), (r - 0.002, z + dz)], "Metal", seg)

    if e.extension_start is None:
        ring_at(0.30, 0.04, 0.018)
        ring_at(0.62, 0.04, 0.018)
        ring_at(0.985, 0.035, P.EXIT_RING_DEPTH)
        pump_offset, pipe_bottom = 0.45, -1.30
    else:
        t_ext = (e.extension_start - e.throat_z) / (e.exit_z - e.throat_z)
        ring_at(t_ext, 0.10, 0.05)
        ring_at(0.55, 0.05, 0.02)
        ring_at(0.99, 0.05, 0.015)
        pump_offset, pipe_bottom = 0.45, -0.95

    # turbobomba e escape da turbina, no lado +X do motor
    part.lathe([(0.0, -0.55), (0.13, -0.55), (0.13, -0.05), (0.0, -0.05)], "Metal", seg // 2, offset=(0.40, 0.0))
    part.lathe([(0.0, pipe_bottom), (0.05, pipe_bottom), (0.05, -0.55)], "Dark", seg // 3, offset=(pump_offset, 0.0))
    part.box((0.26, 0.0, -0.30), (0.22, 0.10, 0.10), "Metal")

    obj = part.build(mirror_y=P.FBX_MIRROR_Y)
    artlib.socket(obj, "Exhaust", (0.0, 0.0, e.exit_z), P.FBX_MIRROR_Y)
    return obj


# --- Exportação e revisão ---------------------------------------------------------------------------

def export(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    for child in obj.children:
        child.select_set(True)
    bpy.context.view_layer.objects.active = obj
    path = OUT / f"{obj.name}.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(path),
        use_selection=True,
        object_types={"MESH", "EMPTY"},
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE",
        # aplica a conversão de eixos na geometria, e não como transformação dos objetos: sem isso os
        # sockets chegam na Unreal com escala 100 e roll −90° (testado em 2026-11-30)
        bake_space_transform=True,
        axis_forward="-Z",
        axis_up="Y",
        mesh_smooth_type="FACE",
        colors_type="LINEAR",
        use_mesh_modifiers=True,
        use_tspace=False,
        add_leaf_bones=False,
        bake_anim=False,
        use_custom_props=False,
    )
    return path


def place_engines(stage, engine, at):
    """Instâncias do motor nos sockets Engine_NN de um estágio posto em `at`."""
    for child in stage.children:
        if "SOCKET_Engine_" in child.name:
            inst = bpy.data.objects.new(f"{engine.name}.{child.name[-2:]}.{at.y:.0f}", engine.data)
            inst.location = at + child.location
            bpy.context.scene.collection.objects.link(inst)


def instance(obj, location, rotation_z=0.0):
    inst = bpy.data.objects.new(obj.name + ".view", obj.data)
    inst.location = location
    inst.rotation_euler.z = rotation_z
    bpy.context.scene.collection.objects.link(inst)
    return inst


def review(s1, s2, fa, fb, h1, hv):
    scene = bpy.context.scene
    z2 = P.STAGE1_LENGTH
    zf = z2 + P.STAGE2_LENGTH

    # montado na plataforma, em y = 0
    for o in (s1, s2, fa, fb, h1, hv):
        o.hide_render = True
    origin = Vector((0, 0, 0))
    instance(s1, origin)
    place_engines(s1, h1, origin)
    instance(s2, Vector((0, 0, z2)))
    place_engines(s2, hv, Vector((0, 0, z2)))
    instance(fa, Vector((0, 0, zf)))
    instance(fb, Vector((0, 0, zf)))

    # separados, lado a lado em +Y (à direita, vista de +X)
    instance(s1, Vector((0, 7.0, 0)))
    place_engines(s1, h1, Vector((0, 7.0, 0)))
    instance(s2, Vector((0, 13.0, 6.0)))
    place_engines(s2, hv, Vector((0, 13.0, 6.0)))
    gap = -0.6 if P.FBX_MIRROR_Y else 0.6  # A fica em +Y na Unreal, em −Y no Blender se espelhado
    instance(fa, Vector((0, 19.0 + gap, 0)))
    instance(fb, Vector((0, 19.0 - gap, 0)))

    # chão, luz e céu
    bpy.ops.mesh.primitive_plane_add(size=400, location=(0, 0, 0))
    ground = bpy.context.active_object
    gm = bpy.data.materials.new("Ground")
    gm.use_nodes = True
    gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.32, 0.31, 0.29, 1)
    gm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.9
    ground.data.materials.append(gm)

    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy = 4.0
    sun.data.angle = math.radians(2.0)
    sun.rotation_euler = (math.radians(50), 0, math.radians(35))
    scene.collection.objects.link(sun)

    world = bpy.data.worlds.new("World")
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.42, 0.52, 0.66, 1)
    bg.inputs["Strength"].default_value = 0.9
    scene.world = world

    artlib.review_render(scene, 48)
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = "AgX"
    scene.render.image_settings.file_format = "PNG"

    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    scene.collection.objects.link(cam)
    scene.camera = cam

    def shoot(path, location, target, res, ortho_scale=None, lens=50):
        cam.location = Vector(location)
        direction = Vector(target) - cam.location
        cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        if ortho_scale:
            cam.data.type = "ORTHO"
            cam.data.ortho_scale = ortho_scale
        else:
            cam.data.type = "PERSP"
            cam.data.lens = lens
        cam.data.clip_end = 2000
        scene.render.resolution_x, scene.render.resolution_y = res
        path = image_path(path)
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        print("revisão:", path)

    # vista geral de frente (+X), ortográfica: altura útil ~72 m
    shoot(OUT / "review.png", (200, 10.5, 34), (0, 10.5, 34), (1000, 2000), ortho_scale=74)
    # detalhe dos motores do estágio 1 (o separado, em y = 7), de baixo e de lado
    shoot(OUT / "review_engines.png", (7.5, 3.0, 0.4), (0, 7.0, 2.4), (1600, 1000), lens=30)
    # dentro do interestágio do estágio 1 separado, de cima
    shoot(OUT / "review_interstage.png", (3.5, 10.5, z2 + 7.5), (0, 7.0, z2 - 3.5), (1600, 1000), lens=26)
    # o motor de vácuo do estágio 2 separado, de baixo
    shoot(OUT / "review_vac.png", (9.0, 17.0, 1.2), (0, 13.0, 4.5), (1600, 1000), lens=30)
    # casco do estágio 1 com luz rasante: soldas e variação por painel
    shoot(OUT / "review_hull.png", (5.5, 2.5, 9.0), (0, 7.0, 15.0), (1600, 1000), lens=35)
    # topo do estágio 2 separado: adaptador de carga e anel de parafusos
    shoot(OUT / "review_adapter.png", (3.0, 15.5, 6.0 + P.STAGE2_LENGTH + 3.2), (0, 13.0, 6.0 + P.STAGE2_LENGTH - 0.3),
          (1600, 1000), lens=30)
    # ponta da carenagem aberta
    shoot(OUT / "review_fairing.png", (12.0, 25.0, 15.0), (0, 19.0, 9.0), (1600, 1000), lens=40)


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    artlib.reset_scene()
    OUT.mkdir(parents=True, exist_ok=True)

    built = []
    for make in (build_stage1, build_stage2,
                 lambda: build_fairing_half("SM_Kestrel9_Fairing_A", 0.0, math.pi),
                 lambda: build_fairing_half("SM_Kestrel9_Fairing_B", math.pi, 2 * math.pi),
                 lambda: build_engine(P.HARRIER1),
                 lambda: build_engine(P.HARRIER1_VAC)):
        obj = make()
        built.append(obj)
        lo = Vector([min(v.co[i] for v in obj.data.vertices) for i in range(3)])
        hi = Vector([max(v.co[i] for v in obj.data.vertices) for i in range(3)])
        print(f"{obj.name:24s} tri={artlib.triangle_count(obj):7d}  slots={[m.name for m in obj.data.materials]}"
              f"  min=({lo.x:.3f}, {lo.y:.3f}, {lo.z:.3f}) max=({hi.x:.3f}, {hi.y:.3f}, {hi.z:.3f})")
        if "--no-export" not in args:
            print("  ->", export(obj))
        # o Blender não repete nomes: libera SOCKET_Top etc. para a próxima peça
        for child in obj.children:
            child.name = f"{obj.name}:{child.name}"

    if "--review" in args:
        review(*built)


if __name__ == "__main__":
    main()
