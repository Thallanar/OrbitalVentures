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

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import delaunay_2d_cdt

sys.path.insert(0, str(Path(__file__).resolve().parent))
from image_paths import image_path  # noqa: E402
import artlib  # noqa: E402
import encaixe  # noqa: E402
import kestrel9_params as P  # noqa: E402
import rocket_props as D  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "Intermediate" / "Art"
TAU = 2 * math.pi
PROBLEMS = []
rad = math.radians


def hull(z):
    return P.RADIUS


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


def near(a, degs, gap):
    """O ângulo `a` (radianos) está a menos de `gap` metros, no casco, de um dos ângulos `degs`?"""
    return any(abs((a - rad(d) + math.pi) % TAU - math.pi) * P.RADIUS < gap for d in degs)


def welds(part, z0, z1, bands, rng, n=4, avoid=()):
    """As soldas verticais dos anéis do tanque, desencontradas de um anel para o outro, e na cor da faixa onde passam."""
    rings = max(1, round((z1 - z0) / P.WELD_PITCH))
    cuts = {e for band in bands for e in band if z0 < e < z1}
    for i in range(rings):
        lo, hi = z0 + (z1 - z0) * i / rings + 0.02, z0 + (z1 - z0) * (i + 1) / rings - 0.02
        for k in range(n):
            a = TAU * (k + 0.5 * (i % 2) + 0.17) / n
            if near(a, avoid, 0.65):
                continue
            stops = [lo, *sorted(c for c in cuts if lo < c < hi), hi]
            for u, v in zip(stops, stops[1:]):
                D.bead(part, hull, a, u, v, slot="Livery" if any(p <= (u + v) / 2 <= q for p, q in bands) else "Body")


def octaweb(part):
    """O fundo do estágio 1: a placa térmica com um poço para cada motor, o aro aparafusado de cada um e as emendas entre eles."""
    R, z, zt, rw = P.RADIUS - 0.03, P.S1_HEATSHIELD_Z, P.S1_WELL_TOP_Z, P.S1_WELL_RADIUS
    spots = P.stage1_engine_positions()
    pts, faces = [], []
    for cx, cy, r, n in [(0.0, 0.0, R, P.SEGMENTS)] + [(x, y, rw, 48) for x, y in spots]:
        faces.append(list(range(len(pts), len(pts) + n)))
        pts += [Vector((cx + r * math.cos(TAU * k / n), cy + r * math.sin(TAU * k / n))) for k in range(n)]
    verts, _, tris, *_ = delaunay_2d_cdt(pts, [], faces, 0, 1e-6)
    vs = [part.bm.verts.new((v.x, v.y, z)) for v in verts]
    for t in tris:
        c = sum((verts[k] for k in t), Vector((0, 0))) / len(t)
        if any((c - Vector(s)).length < rw * math.cos(math.pi / 48) - 1e-4 for s in spots) or c.length > R:
            continue
        f = part.bm.faces.new([vs[k] for k in t])
        f.normal_update()
        if f.normal.z > 0:
            f.normal_flip()
        part._finish(f, part.slot("Dark"), False)
    for v in [v for v in vs if not v.link_faces]:
        part.bm.verts.remove(v)
    for x, y in spots:
        part.lathe([(rw, zt), (rw, z)], "Metal", 48, offset=(x, y))                  # a parede do poço, virada para dentro
        part.lathe([(0.0, zt), (rw, zt)], "Dark", 48, offset=(x, y))
        part.lathe([(rw, z + 0.02), (rw - 0.024, z + 0.02), (rw - 0.024, z), (rw, z)], "Metal", 48, offset=(x, y), smooth=False)      # o aro, por dentro do furo: por fora, batia nas garras da mesa
        part.lathe([(0.24, zt), (0.24, zt - 0.03), (0.31, zt - 0.03), (0.31, zt)][::-1], "Metal", 36, offset=(x, y), smooth=False)     # o reforço do gimbal
        D.studs(part, [((x + 0.275 * math.cos(q), y + 0.275 * math.sin(q), zt - 0.03), (0, 0, -1)) for q in (TAU * k / 12 for k in range(12))], "Dark", 0.011, 0.008)
    for k in range(8):                          # as emendas da placa, entre os poços
        a = TAU * (k + 0.5) / 8
        part.beam(D.polar(0.62, a, z - 0.002), D.polar(R - 0.02, a, z - 0.002), 0.05, "Metal", height=0.016)
        D.studs(part, [(D.polar(0.68 + 0.09 * j, a, z - 0.010), (0, 0, -1)) for j in range(12)], "Dark", 0.007, 0.004)


def interior(part, ri, zi):
    """Por dentro do interestágio, à mostra depois da separação: as garrafas de hélio sobre o domo, com o anel que as liga, a tampa de inspeção do
    tanque e os cabos que sobem até a separação."""
    dome = lambda r: zi + P.S1_TOP_DOME_RISE * math.sqrt(max(0.0, 1 - (r / ri) ** 2))  # noqa: E731
    rb, r0 = 0.17, 1.22
    zc = dome(r0) + rb + 0.045
    for k in range(8):
        a = TAU * (k + 0.5) / 8
        c = D.polar(r0, a, zc)
        D.bottle(part, c, rb, slot="GlossSilver")
        part.lathe([(rb * 0.80, dome(r0 + 0.12) - 0.02), (rb * 0.80, zc - rb * 0.58)], "Metal", 24, offset=c[:2])          # o berço
        part.lathe([(rb * 0.80, zc - rb * 0.58), (rb * 0.74, dome(r0 + 0.12) - 0.02)], "Metal", 24, offset=c[:2])
        D.pipe(part, [c + Vector((0, 0, rb * 1.08)), c + Vector((0, 0, rb * 1.08 + 0.07)), D.polar(0.92, a, zc + rb * 1.08 + 0.07), D.polar(0.92, a, dome(0.92) + 0.035)], 0.014, collars=False)
    ring = [D.polar(0.92, TAU * k / 48, dome(0.92) + 0.030) for k in range(49)]
    part.sweep(ring, [0.022] * 49, "GlossSilver", sides=10)
    for k in range(16):
        a = TAU * k / 16
        part.box(D.polar(0.92, a, dome(0.92) + 0.022), (0.075, 0.03, 0.065), "Metal", rotation_z=a)
    top = dome(0.0)
    D.solid(part, [(0.34, top - 0.02), (0.34, top + 0.030), (0.29, top + 0.045), (0.0, top + 0.045)], "Metal", 48)
    D.studs(part, [(D.polar(0.315, TAU * k / 20, top + 0.0375), (0, 0, 1)) for k in range(20)], "Dark", 0.012, 0.010)
    part.box((0.0, 0.0, top + 0.055), (0.16, 0.16, 0.03), "Accent")


def build_stage1():
    part = artlib.Part("SM_Kestrel9_Stage1")
    R, top = P.RADIUS, P.STAGE1_LENGTH
    zi, zs = P.S1_INTERSTAGE_BOTTOM_Z, P.S1_SKIRT_TOP_Z

    # fundo: placa térmica com os poços dos motores, e a saia
    octaweb(part)
    part.lathe([(R - 0.03, P.S1_HEATSHIELD_Z), (R, P.S1_HEATSHIELD_Z + 0.03)], "Metal", P.SEGMENTS)
    part.lathe([(R, P.S1_HEATSHIELD_Z + 0.03), (R, zs)], "Metal", P.SEGMENTS)

    # tanques: anéis soldados, emenda rebaixada no domo comum e a junção com o interestágio
    rng = random.Random(P.PANEL_SEED)
    dz = P.S1_COMMON_DOME_Z
    wall(part, zs, dz, P.S1_LIVERY_BANDS, rng)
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
    interior(part, ri, zi)

    # saia: ferragens das garras, portas de serviço dos motores e a cinta de rebites
    for deg in P.CLAMP_ANGLES:
        D.holddown(part, hull, rad(deg), P.S1_HEATSHIELD_Z + 0.06)
    for k in range(8):
        D.door(part, hull, rad(22.5 + 45 * k), 2.88, 0.42, 0.58, "Metal", "Dark")
    D.stud_ring(part, hull, zs - 0.045, 168)
    D.stud_ring(part, hull, zs - 0.105, 168)
    D.stud_ring(part, hull, zs + 0.05, 168, slot="Body")

    # tanques: soldas verticais, rebites do domo comum, alívio do querosene, respiros do oxigênio e as placas umbilicais
    lane = (180.0,)
    welds(part, zs, dz, P.S1_LIVERY_BANDS, rng, avoid=lane + P.TSM_PLATES)
    welds(part, dz + 0.10, zi - 0.10, P.S1_LIVERY_BANDS, rng, avoid=lane + (100.0, 280.0))
    on_lane = lambda a: near(a, lane, 0.20)  # noqa: E731
    for z in (dz - 0.05, dz + 0.15, zi - 0.15, zi + 0.05, zi + 0.11):
        D.stud_ring(part, hull, z, 168, slot="Body", skip=on_lane)
    for deg in (100.0, 280.0):
        D.relief(part, hull, rad(deg), dz - 0.55)
    for deg, z in P.S1_VENTS.values():
        D.vent(part, hull, rad(deg), z)
    for deg, tag in zip(P.TSM_PLATES, ("Accent", "Livery")):         # querosene de um lado, oxigênio do outro
        D.umbilical(part, hull, rad(deg), P.TSM_PLATE_Z, 0.72, 0.82, [(0.0, 0.25, 0.105, tag), (0.0, -0.25, 0.105, tag)],
                    [(-0.22, 0.10, 0.034), (-0.22, 0.0, 0.034), (-0.22, -0.10, 0.034), (0.22, 0.06, 0.042), (0.22, -0.06, 0.042)])
    D.raceway(part, hull, math.pi, *P.S1_RACEWAY)

    # interestágio: a escotilha, as câmeras que olham para os motores, as antenas e as tampas dos empurradores
    D.hatch(part, hull, rad(20.0), zi + 1.32, 0.62, 0.88)
    for deg in (60.0, 240.0):
        D.camera(part, hull, rad(deg), top - 0.95)
    for deg in (0.0, 120.0, 240.0):
        D.patch(part, hull, rad(deg), top - 0.38 if deg != 240.0 else top - 0.45)
    for deg in (80.0, 260.0):
        D.blade(part, hull, rad(deg), zi + 1.30)
    for deg in P.CLAMP_ANGLES:
        D.door(part, hull, rad(deg), top - 0.62, 0.24, 0.42, "Body", latches=1)
    D.stud_ring(part, hull, top - 0.03, 120, 0.009, 0.005, "Dark")
    D.stud_ring(part, hull, top - 0.09, 120, 0.009, 0.005, "Dark")

    check_part(part, 0.0, top)
    obj = part.build(mirror_y=P.FBX_MIRROR_Y)
    artlib.socket(obj, "Top", (0.0, 0.0, top), P.FBX_MIRROR_Y)
    for i, (x, y) in enumerate(P.stage1_engine_positions()):
        artlib.socket(obj, f"Engine_{i:02d}", (x, y, P.S1_GIMBAL_Z), P.FBX_MIRROR_Y)
    for name, (p, yaw) in P.hull_sockets(1).items():
        artlib.socket(obj, name, p, P.FBX_MIRROR_Y, rad(yaw))
    return obj


def aft(part):
    """A traseira do estágio 2, rebaixada: o anel onde o 1º estágio empurra, o fundo com a manta, o cone de empuxo, as garrafas de hélio e as linhas."""
    R, ri, zd = P.RADIUS, P.S2_AFT_INNER_RADIUS, P.S2_AFT_DECK_Z
    part.lathe([(ri, 0.0), (R, 0.0)], "Metal", P.SEGMENTS)
    part.lathe([(ri, zd), (ri, 0.0)], "Metal", P.SEGMENTS)
    part.lathe([(0.0, zd), (ri, zd)], "Dark", P.SEGMENTS)
    rng = random.Random(23)
    n = 16
    for k in range(n):                          # a manta dourada do fundo do tanque, em gomos
        a0, a1 = TAU * (k + 0.02) / n, TAU * (k + 0.98) / n
        rows = [0.66 + 0.80 * j / 6 for j in range(7)]
        g = [[D.polar(r, a0 + (a1 - a0) * q / 6, zd - 0.004 - (0.022 * (math.sin(math.pi * q / 6) * math.sin(math.pi * j / 6)) ** 0.5 + rng.uniform(0, 0.005) if 0 < q < 6 and 0 < j < 6 else 0.0)) for q in range(6, -1, -1)] for j, r in enumerate(rows)]
        part.grid(g, "Foil", [[(rng.random() * 0.6, 0.0)] * 7] * 7)
    cone = lambda r: zd * (r - 0.16) / (0.60 - 0.16)  # noqa: E731
    part.lathe([(0.0, 0.0), (0.16, 0.0), (0.60, zd)], "Metal", 64, smooth=False)       # o cone de empuxo, com as nervuras
    for k in range(12):
        a = TAU * (k + 0.5) / 12
        part.prism([(0.20, cone(0.20) + 0.01), (0.57, cone(0.57) + 0.01), (0.60, zd - 0.045), (0.24, cone(0.24) - 0.040)], a, 0.016, "Metal")
    D.studs(part, [(D.polar(0.135, TAU * k / 12, 0.0), (0, 0, -1)) for k in range(12)], "Dark", 0.010, -0.0005)
    for k in range(6):
        a = TAU * (k + 0.5) / 6
        c = D.polar(1.20, a, zd - 0.192)
        D.bottle(part, c, 0.15, (0, 0, 1))
        part.lathe([(0.10, zd - 0.01), (0.10, c.z + 0.105)][::-1], "Metal", 24, offset=c[:2])                 # a base que a prende ao fundo
        D.pipe(part, [c + D.polar(0.150, a + math.pi, 0.0) - Vector((0, 0, 0.02)), D.polar(0.90, a, c.z - 0.02), D.polar(0.90, a, zd - 0.045)], 0.012, collars=False)
    ring = [D.polar(0.90, TAU * k / 48, zd - 0.050) for k in range(49)]
    part.sweep(ring, [0.018] * 49, "GlossSilver", sides=10)
    for k in range(12):
        a = TAU * k / 12
        part.box(D.polar(0.90, a, zd - 0.030), (0.06, 0.03, 0.060), "Metal", rotation_z=a)


def deck_kit(part, rb, deck, rim):
    """Em volta do adaptador da carga: os computadores, as baterias e o chicote de cabos que os liga, abaixo do plano da carga."""
    rm = (rb + 0.02 + rim) / 2
    for k in range(12):
        a = TAU * (k + 0.5) / 12
        part.box(D.polar(rm, a, deck + 0.055), (rim - rb - 0.07, 0.30, 0.13), ("Body", "Accent", "Livery2")[k % 3], rotation_z=a)
        for s in (-1, 1):
            q = a + s * 0.075
            D.studs(part, [(D.polar(rm, q, deck + 0.12), (0, 0, 1))], "Dark", 0.010, 0.006)
        b = TAU * k / 12                        # o cabo de uma caixa à seguinte: sai de um conector, passa por uma presilha no piso e entra no outro
        h = math.pi / 12 - math.atan(0.15 / rm)
        path = [D.polar(rm, b - h + 2 * h * j / 12, deck + 0.055 - 0.032 * math.sin(math.pi * j / 12)) for j in range(13)]
        part.sweep(path, [0.012] * 13, "Dark", sides=10)
        for p, q in ((path[0], path[1]), (path[-1], path[-2])):
            d = (q - p).normalized()
            part.tube(p - d * 0.008, p + d * 0.030, 0.021, "GlossSilver", 14, caps=True)
        part.box(D.polar(rm, b, deck + 0.018), (0.050, 0.022, 0.040), "Metal", rotation_z=b)


def build_stage2():
    part = artlib.Part("SM_Kestrel9_Stage2")
    R, top = P.RADIUS, P.STAGE2_LENGTH

    aft(part)
    part.lathe([(R, 0.0), (R, P.S2_AFT_RING_TOP_Z)], "Metal", P.SEGMENTS)
    z0, z1, rng = P.S2_AFT_RING_TOP_Z, P.S2_FWD_RING_BOTTOM_Z, random.Random(P.PANEL_SEED + 1)
    wall(part, z0, z1, P.S2_LIVERY_BANDS, rng)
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

    # casco: soldas, rebites, jatos de manobra, respiros, placas umbilicais, portas dos computadores, antenas e a câmera do motor
    lane = (180.0,)
    on_lane = lambda a: near(a, lane, 0.20)  # noqa: E731
    welds(part, z0, z1, P.S2_LIVERY_BANDS, rng, avoid=lane + tuple(d for d, _ in (*P.S2_VENTS.values(), *P.S2_RCS.values())))
    for z, s in ((z0 - 0.05, "Metal"), (z0 - 0.11, "Metal"), (z0 + 0.05, "Body"), (z1 - 0.05, "Body"), (z1 + 0.04, "Metal"), (top - 0.04, "Metal")):
        D.stud_ring(part, hull, z, 168, slot=s, skip=on_lane)
    D.stud_ring(part, hull, 0.04, 120, 0.009, 0.005, "Dark")
    for deg, z in P.S2_RCS.values():
        D.rcs(part, hull, rad(deg), z, "Body")
    for deg, z in P.S2_VENTS.values():
        D.vent(part, hull, rad(deg), z)
    for deg in (100.0, 280.0):
        D.relief(part, hull, rad(deg), 3.60)
    for s, tag in ((-1, "Accent"), (1, "Livery")):           # uma placa de cada lado do conduíte: querosene e oxigênio
        D.umbilical(part, hull, math.pi + s * 0.325 / R, P.ARM_PLATE_Z, 0.24, 0.84, [(0.0, 0.20, 0.070, tag), (0.0, -0.02, 0.070, tag)],
                    [(-0.045, -0.19, 0.030), (0.045, -0.19, 0.030), (0.0, -0.28, 0.030)], face=0.040)
    for k in range(6):
        D.door(part, hull, rad(30 + 60 * k), top - 0.33, 0.46, 0.34, "Body")
    for deg in (0.0, 120.0, 240.0):
        D.patch(part, hull, rad(deg), top - 0.33, 0.20)
    for deg in (68.0, 248.0):
        D.blade(part, hull, rad(deg), z1 - 0.62)
    for deg in (20.0, 200.0):
        D.camera(part, hull, rad(deg), 0.95)
    D.raceway(part, hull, math.pi, *P.S2_RACEWAY)
    deck_kit(part, rb, deck, rim)

    check_part(part, 0.0, top)
    obj = part.build(mirror_y=P.FBX_MIRROR_Y)
    artlib.socket(obj, "Top", (0.0, 0.0, top), P.FBX_MIRROR_Y)
    artlib.socket(obj, "Engine_00", (0.0, 0.0, P.S2_GIMBAL_Z), P.FBX_MIRROR_Y)
    for name, (p, yaw) in P.hull_sockets(2).items():
        artlib.socket(obj, name, p, P.FBX_MIRROR_Y, rad(yaw))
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

    fairing_details(part, outer, inner, theta0, name.endswith("A"))
    check_part(part, 0.0, H)
    return part.build(mirror_y=P.FBX_MIRROR_Y)


def fairing_details(part, outer, inner, t0, first):
    """Os detalhes de uma metade: a cinta da separação, com os fechos, ao longo das duas emendas; a base com os parafusos; a escotilha da carga; as
    saídas de ar, que esvaziam a carenagem na subida; a placa do braço da torre; e a forração por dentro."""
    def radius(profile):
        pts = sorted((z, r) for r, z in profile)

        def f(z):
            for (za, ra), (zb, rb) in zip(pts, pts[1:]):
                if za <= z <= zb and zb > za:
                    return ra + (rb - ra) * (z - za) / (zb - za)
            return pts[0][1] if z < pts[0][0] else pts[-1][1]
        return f
    ro, ri = radius(outer), radius(inner)
    mid = t0 + math.pi / 2
    ztop = P.FAIRING_LENGTH - 1.1
    n = 60
    for edge, way in ((t0, 1), (t0 + math.pi, -1)):                 # as cintas, coladas na emenda, uma em cada metade
        zs = [0.04 + (ztop - 0.04) * j / n for j in range(n + 1)]
        at = lambda s, z, off: D.on_hull(ro, edge, z, way * s, 0.0, off)  # noqa: E731
        for (sa, oa), (sb, ob) in (((0.004, 0.0), (0.004, 0.012)), ((0.004, 0.012), (0.050, 0.012)), ((0.050, 0.012), (0.056, 0.0))):
            rows = [[at(sa, z, oa - 0.002 * (oa == 0)), at(sb, z, ob - 0.002 * (ob == 0))] for z in zs]
            part.grid(rows if way > 0 else [r[::-1] for r in rows], "Metal", smooth=False)
        for z in (zs[0], zs[-1]):
            part.quad([at(0.004, z, -0.002), at(0.004, z, 0.012), at(0.050, z, 0.012), at(0.056, z, -0.002)], "Metal", normal=(0, 0, -1 if z < 1 else 1))
        D.studs(part, [(at(0.030, z, 0.012), D.local(ro, edge + way * 0.030 / ro(z), z).col[0].to_3d()) for z in (0.12 + 0.12 * j for j in range(int((ztop - 0.2) / 0.12)))], "Dark", 0.006, 0.003)
        for j in range(9):                      # os fechos que seguram as duas metades
            z = 0.55 + 1.12 * j
            if edge_is_arm(edge) and abs(z - P.ARM_FAIRING_PLATE_Z) < 0.75 or ro(z) < 0.5:
                continue
            a = edge + way * 0.125 / ro(z)
            D.pad(part, ro, a, z, 0.11, 0.20, 0.022, "Body", 0.02)
            D.edge_screws(part, ro, a, z, 0.11, 0.20, 0.022, 0.07, 0.005, "Dark", 0.016)
        if edge_is_arm(edge):                   # o lado da torre: o ar fresco da carga numa metade, os cabos na outra
            z, a = P.ARM_FAIRING_PLATE_Z, edge + way * 0.256 / ro(P.ARM_FAIRING_PLATE_Z)
            if first:
                D.umbilical(part, ro, a, z, 0.30, 0.62, [(0.0, 0.10, 0.092, "Livery")], [(-0.06, -0.19, 0.034), (0.06, -0.19, 0.034)], face=0.036)
            else:
                D.umbilical(part, ro, a, z, 0.30, 0.62, [(0.0, 0.16, 0.055, "Accent")], [(x, y, 0.034) for x in (-0.06, 0.06) for y in (0.0, -0.10, -0.20)], face=0.036)
    D.stud_ring(part, ro, 0.045, 60, 0.010, 0.006, "Dark", t0=t0 + 0.05, t1=t0 + math.pi - 0.05)
    D.stud_ring(part, ro, 0.105, 60, 0.010, 0.006, "Dark", t0=t0 + 0.05, t1=t0 + math.pi - 0.05)
    D.stud_ring(part, ro, P.FAIRING_CYL_HEIGHT - 0.03, 84, slot="Body", t0=t0 + 0.32, t1=t0 + math.pi - 0.32)
    D.hatch(part, ro, mid, 1.50, 0.66, 0.92, rails=False)
    for s in (-1, 1):
        D.door(part, ro, mid + s * 0.75, 1.50, 0.36, 0.36, "Body")
    for k in range(6):                          # as saídas de ar, com a lâmina que só abre para fora
        a = t0 + math.pi * (k + 0.5) / 6
        D.pad(part, ro, a, 0.62, 0.30, 0.16, 0.005, "Metal", 0.07)
        D.pad(part, ro, a, 0.62, 0.24, 0.10, 0.009, "Dark", 0.05)
        D.pad(part, ro, a, 0.635, 0.22, 0.05, 0.016, "Metal", 0.02)
    # por dentro: a forração e as duas cavernas
    rng = random.Random(41 + first)
    for lo, hi, rows, cols in ((0.35, 3.05, 4, 8), (3.25, 6.10, 4, 8), (6.30, 9.60, 5, 7)):
        D.quilt(part, ri, t0 + 0.06, t0 + math.pi - 0.06, lo, hi, cols, rows, rng)
    for z in (0.22, 3.15, 6.20, 9.70):
        r = ri(z)
        part.lathe([(r + 0.002, z + 0.05), (r - 0.034, z + 0.035), (r - 0.034, z - 0.035), (r + 0.002, z - 0.05)], "Metal", P.SEGMENTS, t0 + 0.03, t0 + math.pi - 0.03, smooth=False)


def edge_is_arm(edge):
    """A emenda do lado −X, de frente para a torre."""
    return math.cos(edge) < 0


def check_part(part, z0, z1):
    """Cada peça: nada solto, nada além da saliência do contrato, e as alturas exatas."""
    zs = [v.co.z for v in part.bm.verts]
    lo = P.S1_HEATSHIELD_Z - 0.05 if part.name.endswith("Stage1") else z0       # só os aros dos poços passam da placa térmica
    if min(zs) < lo - 1e-3 or abs(max(zs) - z1) > 1e-3:
        PROBLEMS.append(f"{part.name}: z de {min(zs):.3f} a {max(zs):.3f}")
    far = max(part.bm.verts, key=lambda v: math.hypot(v.co.x, v.co.y)).co
    reach = math.hypot(far.x, far.y) - P.RADIUS
    if reach > P.MAX_PROTRUSION + 1e-4:
        PROBLEMS.append(f"{part.name}: sai {100 * reach:.1f} cm do casco em ({far.x:.2f}, {far.y:.2f}, {far.z:.2f})")
    if any(v.co.z < P.S1_HEATSHIELD_Z - 1e-4 and math.hypot(v.co.x, v.co.y) > 1.80 for v in part.bm.verts) and part.name.endswith("Stage1"):
        PROBLEMS.append(f"{part.name}: algo no lugar das garras da mesa")
    PROBLEMS.extend(encaixe.report(part) + encaixe.loose_ends(part))
    print(f"{part.name}: saliência máxima de {100 * reach:.1f} cm")


def electronics(part, e, u, zt):
    """O computador do motor, parafusado na câmara do lado oposto ao da bomba, com os cabos até a cabeça, o coletor da garganta e o sensor do sino.
    `u`: a escala da cabeça do motor, e `zt`: a altura da garganta, como em build_rocket_parts.engine."""
    rc, rt = 0.46 * u, 0.24 * u
    z0, z1 = zt + 0.55 * u, -0.34 * u                           # o trecho reto da câmara
    zm, hz, a = (z0 + z1) / 2, min(0.30 * u, (z1 - z0) * 0.36), rad(200)
    d = Vector((math.cos(a), math.sin(a), 0))
    side = Vector((-math.sin(a), math.cos(a), 0))
    at = lambda r, y, z: d * r + side * y + Vector((0, 0, z))  # noqa: E731
    x0 = rc + 0.13 * u
    part.box(at(rc + 0.02 * u, 0, zm), (0.10 * u, 0.20 * u, hz * 1.4), "Metal", a)
    part.box(at(x0, 0, zm), (0.14 * u, 0.36 * u, 2 * hz), "Livery2", a)
    part.box(at(x0 + 0.072 * u, 0, zm + 0.10 * hz), (0.010 * u, 0.25 * u, 1.15 * hz), "Body", a)
    part.box(at(x0 + 0.072 * u, 0, zm - 0.72 * hz), (0.010 * u, 0.25 * u, 0.22 * hz), "Accent", a)
    xp, zp = rc + 0.30 * u, (zt + 0.55 * u - 0.22 * u) / 2      # os suportes da bomba e do gerador de gás, presos na câmara
    for x, y, r in ((xp, 0.0, 0.21 * u), (0.55 * xp, -0.80 * xp, 0.12 * u)):
        far, q = math.hypot(x, y), math.atan2(y, x)
        for z in (zp - 0.06 * u, zp + 0.10 * u):
            part.beam(D.polar(rc - 0.02 * u, q, z), D.polar(far - r + 0.02 * u, q, z), 0.13 * u, "Metal", height=0.035 * u)
    D.studs(part, [(at(x0 + 0.07 * u, sy * 0.158 * u, zm + sz * hz * 0.86), d) for sy in (-1, 1) for sz in (-1, 1)], "Dark", 0.016 * u, 0.010 * u)
    wall = 0.012
    bell = lambda z: rt + wall + (e.exit_radius - rt - wall) * (1 - (1 - (z - zt) / (e.exit_z - zt)) ** 2.4)  # noqa: E731
    rh, zh = rc * 1.10, -0.28 * u                               # a flange da cabeça
    for y in (-0.10 * u, 0.10 * u):
        D.pipe(part, [at(x0, y, zm + hz), at(x0, y, zh), at(rh - 0.01 * u, y, zh)], 0.022 * u, "Dark")
    D.pipe(part, [at(x0, 0, zm - hz), at(x0, 0, z0 - 0.10 * u), at(rt + wall + 0.12 * u, 0, zt + 0.06 * u), at(rt + wall + 0.12 * u, 0, zt - 0.20 * u)], 0.022 * u, "Dark")
    zs = zt + (e.exit_z - zt) * 0.24                            # o sensor de temperatura no sino, com o cabo por fora do coletor
    p = at(bell(zs), 0.12 * u, zs)
    part.box(p + d * 0.02 * u, (0.07 * u, 0.09 * u, 0.12 * u), "Metal", a)
    D.pipe(part, [at(x0, 0.12 * u, zm - hz), at(x0, 0.12 * u, z0 - 0.10 * u), at(rt + wall + 0.26 * u, 0.12 * u, zt - 0.02 * u), at(max(rt + wall + 0.26 * u, bell(zs) + 0.03 * u), 0.12 * u, zs + 0.05 * u + 0.10 * u), at(bell(zs) + 0.03 * u, 0.12 * u, zs + 0.05 * u)], 0.016 * u, "Dark")


def build_engine(e):
    """O motor é o da peça da classe média, o mesmo Harrier-1 (SM_Part_M_Q2_Engine), com o chicote de cabos, as linhas e os sensores por cima."""
    import build_rocket_parts as G  # noqa: PLC0415 — ele importa este arquivo

    q, before = G.P.MEDIUM.qualities[1], G.C
    vac = e.extension_start is not None
    spec = q.vac if vac else q.engine
    if abs(spec.exit_d / 2 - e.exit_radius) > 1e-6 or abs(spec.length + e.exit_z) > 1e-6:
        raise SystemExit(f"{e.name}: a peça da classe média não tem as medidas do Kestrel 9")
    G.use(G.P.MEDIUM)
    part, socks = G.engine(q, vac)
    G.to_metres(part)
    G.use(before)
    electronics(part, e, 0.22 * G.P.MEDIUM.radius / G.RR if vac else e.exit_radius, -(e.exit_z * -0.36) if not vac else -0.36 * G.P.MEDIUM.radius / G.RR)
    part.name = "SM_" + e.name
    PROBLEMS.extend(encaixe.report(part) + encaixe.loose_ends(part))
    print(f"{part.name}: raio de {max(math.hypot(v.co.x, v.co.y) for v in part.bm.verts):.3f} m, z de {min(v.co.z for v in part.bm.verts):.3f} a {max(v.co.z for v in part.bm.verts):.3f}")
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
    """As vistas gerais e os closes. `--shots=saia,jatos` faz só essas imagens, e `--rascunho`, imagens pequenas e rápidas."""
    only = next((a.split("=")[1].split(",") for a in sys.argv if a.startswith("--shots=")), [])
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
    if "--rascunho" in sys.argv:                # um quarto dos pontos e das amostras, para corrigir sem esperar
        scene.render.resolution_percentage, scene.cycles.samples = 100, 16
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = "AgX"
    scene.render.image_settings.file_format = "PNG"

    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    scene.collection.objects.link(cam)
    scene.camera = cam

    def shoot(path, location, target, res, ortho_scale=None, lens=50):
        if only and Path(path).stem.replace("review_kestrel_", "").replace("review_", "") not in only:
            return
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
        cam.data.clip_start = 0.05
        scene.render.resolution_x, scene.render.resolution_y = res
        path = image_path(path)
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        print("revisão:", path)

    def close(name, y0, z0, deg, z, dist, lens=50, az=None, dz=0.0, r=P.RADIUS):
        """Close de um ponto do casco, no ângulo `deg` da peça: a câmera a `dist` metros dele, vinda do ângulo `az` e `dz` acima."""
        m = -1 if P.FBX_MIRROR_Y else 1
        at = lambda rr, d, zz: Vector((rr * math.cos(rad(d)), y0 + m * rr * math.sin(rad(d)), z0 + zz))  # noqa: E731
        target = at(r, deg, z)
        side = Vector((math.cos(rad(az if az is not None else deg)), m * math.sin(rad(az if az is not None else deg)), 0))
        shoot(OUT / f"review_kestrel_{name}.png", target + side * dist + Vector((0, 0, dz)), target, (1600, 1000), lens=lens)

    s2y, s2z = 13.0, 6.0
    close("saia", 7.0, 0.0, 20.0, 3.1, 5.2, 42, 20, 0.3)
    close("placa", 7.0, 0.0, 140.0, 4.4, 3.4, 45, 128, 0.5)
    close("pocos", 7.0, 0.0, 0.0, 2.3, 2.6, 28, 20, -1.75, 0.6)
    close("respiro", 7.0, 0.0, 100.0, 33.95, 2.0, 45, 82, -0.5)
    close("escotilha", 7.0, 0.0, 20.0, 36.0, 3.0, 45, 2, 0.5)
    close("separacao", 7.0, 0.0, 60.0, 40.4, 3.0, 45, 48, -0.6)
    close("conduite", 7.0, 0.0, 180.0, 13.4, 3.0, 45, 205, 0.4)
    close("jatos", s2y, s2z, 45.0, 11.35, 2.8, 45, 62, 0.5)
    close("braco", s2y, s2z, 180.0, 4.9, 2.6, 45, 200, 0.4)
    close("traseira", s2y, s2z, 0.0, 0.1, 3.6, 30, 0, -1.7, 0.4)
    close("computadores", s2y, s2z, 30.0, 12.5, 1.8, 35, 30, 1.5, 1.4)
    close("cabos", s2y, s2z, 0.0, 12.40, 1.1, 40, 180, 0.95, 1.60)
    close("garrafas", 7.0, 0.0, 180.0, 35.1, 1.9, 24, 0, 5.2, 0.5)
    close("motor", 7.0, 0.0, 180.0, 1.6, 2.6, 40, 200, 0.1, 1.5)
    close("vacuo", s2y, s2z, 200.0, -0.7, 3.2, 40, 215, 0.2, 0.3)
    close("porta_carga", 0.0, zf, 90.0, 1.5, 3.4, 42, 75, 0.4)
    close("fairing_torre", 0.0, zf, 180.0, 6.0, 3.6, 42, 202, 0.4)
    close("emenda", 0.0, zf, 0.0, 10.4, 5.0, 45, 12, 0.6, 1.4)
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


def check_pad(objs):
    """O foguete montado não cruza nenhuma face da mesa, das garras, dos mastros da cauda e dos dois braços da torre (que encostam sem entrar)."""
    import build_launchpad as BL  # noqa: PLC0415 — ele importa este arquivo
    import launchpad_params as L  # noqa: PLC0415

    flip = Matrix.Diagonal((1, -1 if P.FBX_MIRROR_Y else 1, 1, 1))

    def tree(bm, m):
        bm.transform(m)
        out = BVHTree.FromBMesh(bm)
        bm.free()
        return out
    arm = BL.arm_part().bm
    fixed = {"plataforma": tree(BL.pad_part().bm, flip)}
    for name, z in (("braço do estágio 2", L.ARM_S2_Z), ("braço da carenagem", L.ARM_FAIRING_Z)):
        fixed[name] = tree(arm.copy(), flip @ Matrix.Translation((L.TOWER_FACE_X, 0, z)))
    arm.free()
    top = P.STAGE1_LENGTH + P.STAGE2_LENGTH
    for obj, z in zip(objs, (0.0, P.STAGE1_LENGTH, top, top)):
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        mine = tree(bm, Matrix.Translation((0, 0, z)))
        for name, other in fixed.items():
            hits = mine.overlap(other)
            if hits:
                c = obj.data.polygons[hits[0][0]].center
                PROBLEMS.append(f"{obj.name}: {len(hits)} faces cruzam {name}, ex. ({c.x:.2f}, {-c.y:.2f}, {c.z:.2f})")
    print("Kestrel 9: conferido na mesa, nos mastros da cauda e nos braços da torre")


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

    check_pad(built[:4])
    if PROBLEMS:
        raise SystemExit("Kestrel 9 fora das regras:\n  " + "\n  ".join(PROBLEMS))
    if "--review" in args:
        review(*built)


if __name__ == "__main__":
    main()
