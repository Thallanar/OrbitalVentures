"""Gera a bancada de teste nos três níveis (SM_TestStand_N1, _N2 e _N3) e exporta um FBX por nível em
Intermediate/Art/.

    blender -b -P Tools/Art/build_teststand.py               # só os FBX
    blender -b -P Tools/Art/build_teststand.py -- --review   # FBX e Intermediate/Art/Imagens/revisao/base/bancada-teste/review_teststand*.png

Cada nível é outra geração de tecnologia, no seu arquivo: teststand_n1.py, teststand_n2.py e teststand_n3.py, com o banco comum aos três em
teststand_props.py. Aqui ficam as peças simples que outros prédios também usam, a montagem, as conferências e a revisão. A revisão põe os motores e os estágios do
Kestrel 9 nas posições de teste, então rode build_kestrel9.py antes. Medidas em teststand_params.py; regras
em docs/Arte/ContratoDeModelagem.md, seção Bancada de teste.
"""

import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artlib  # noqa: E402
import build_factory as FB  # noqa: E402
import build_hangar as B  # noqa: E402
import kestrel9_params as K  # noqa: E402
import teststand_params as T  # noqa: E402
from build_kestrel9 import export  # noqa: E402

OUT = B.OUT
D = T.DECK_Z


# --- Peças comuns -----------------------------------------------------------------------------------------

def span(part, x0, x1, y0, y1, z0, z1, slot):
    """Caixa pelos limites."""
    part.box(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)), slot)


def pipe(part, points, r, slot="Metal", flanges=True):
    """Tubulação por trechos retos, com uma curva cheia em cada quina e flanges nas pontas."""
    pts = [Vector(p) for p in points]
    for a, b in zip(pts, pts[1:]):
        part.tube(a, b, r, slot, 16, caps=True)
        if flanges and (b - a).length > 3.0:
            d = (b - a).normalized()
            for p in (a + d * 0.6, b - d * 0.6):
                part.tube(p - d * 0.06, p + d * 0.06, r * 1.35, "Metal", 16, caps=True, smooth=False)
    for p in pts[1:-1]:
        ball(part, p, r * 1.02, slot, 16)


def ball(part, center, r, slot, segments=48):
    c = Vector(center)
    n = max(8, segments // 2)
    prof = [(r * math.sin(math.pi * k / n), c.z - r * math.cos(math.pi * k / n)) for k in range(n + 1)]
    prof[0], prof[-1] = (0.0, c.z - r), (0.0, c.z + r)
    part.lathe(prof, slot, segments, offset=(c.x, c.y))


def rail(part, a, b, slot="Accent"):
    """Guarda-corpo reto entre dois pontos do piso."""
    a, b = Vector(a), Vector(b)
    n = max(1, round((b - a).length / 2.0))
    for k in range(n + 1):
        p = a.lerp(b, k / n)
        part.box((p.x, p.y, p.z + 0.55), (0.06, 0.06, 1.1), slot)
    for z in (0.55, 1.1):
        part.beam(a + Vector((0, 0, z)), b + Vector((0, 0, z)), 0.05, slot)


def stairs(part, x, y, z0, z1, step, w=2.4, run=5.0):
    """Torre de escada em zigue-zague ao longo de X, com patamares a cada `step` metros."""
    for dx in (-run / 2 - 1.2, run / 2 + 1.2):
        for dy in (-w / 2, w / 2):
            part.box((x + dx, y + dy, (z0 + z1 + 1.2) / 2), (0.18, 0.18, z1 + 1.2 - z0), "Metal")
    n = round((z1 - z0) / step)
    for k in range(n):
        za, zb = z0 + k * step, z0 + (k + 1) * step
        s = 1 if k % 2 == 0 else -1
        lane = y + (-w / 4 if k % 2 == 0 else w / 4)
        a, b = Vector((x - s * run / 2, lane, za)), Vector((x + s * run / 2, lane, zb))
        for dy in (-0.5, 0.5):
            o = Vector((0, dy, 0))
            part.beam(a + o, b + o, 0.07, "Body", height=0.28)
            part.beam(a + o + Vector((0, 0, 1.0)), b + o + Vector((0, 0, 1.0)), 0.05, "Accent")
            m = max(2, round((b - a).length / 1.4))
            for i in range(m + 1):      # os pés do corrimão, na longarina
                p = a.lerp(b, min(0.99, max(0.01, i / m))) + o
                part.box((p.x, p.y, p.z + 0.5), (0.05, 0.05, 1.0), "Accent")
        treads = round(step / 0.24)
        for i in range(treads):
            p = a.lerp(b, (i + 0.5) / treads)
            part.box((p.x, p.y, p.z), (0.28, 1.0, 0.04), "Metal")
        px = x + s * (run / 2 + 0.6)
        part.box((px, y, zb - 0.06), (1.2, w, 0.12), "Metal")
        rail(part, (x + s * (run / 2 + 1.2), y - w / 2, zb), (x + s * (run / 2 + 1.2), y + w / 2, zb))


def mast(part, x, y, top, lights):
    """Mastro afunilado. Com `lights`, um poste de projetores; sem, um para-raios com luzes de obstáculo."""
    r = max(0.12, top * 0.006)
    part.box((x, y, D + 0.3), (r * 6, r * 6, 0.6), "Concrete")
    if lights:
        part.lathe([(r, D + 0.6), (r * 0.6, top)], "Metal", 12, offset=(x, y))
        part.box((x, y, top - 0.5), (0.3, 2.8, 0.16), "Metal")
        for dy in (-1.1, 0.0, 1.1):
            part.box((x - 0.3, y + dy, top - 0.35), (0.35, 0.7, 0.5), "Dark")
        part.box((x, y, top - 0.05), (0.2, 0.2, 0.10), "Metal")
        return
    tip = top - 6.0
    part.lathe([(r, D + 0.6), (r * 0.45, tip)], "Body", 20, offset=(x, y))
    part.tube((x, y, tip), (x, y, top), 0.06, "Metal", 8, caps=True)
    for z in (tip, D + (tip - D) * 0.55):
        part.lathe([(0.0, z - 0.1), (r * 0.9 + 0.1, z - 0.1), (r * 0.9 + 0.1, z + 0.3), (0.0, z + 0.3)], "Lamp", 16, offset=(x, y))
    for k in range(int((tip - 8) / 12)):   # faixas de sinalização
        z = D + 8 + k * 12
        rz = r + (r * 0.45 - r) * (z - D) / (tip - D) + 0.015
        part.lathe([(rz, z), (rz - 0.01, z + 3.0)], "Accent", 20, offset=(x, y))


def vessel(part, x, y, r, h, slot="Body", band=True, legs=1.2):
    """Tanque vertical sobre pés, com a faixa da empresa."""
    for k in range(4):
        a = k * math.pi / 2 + 0.785
        part.box((x + r * 0.78 * math.cos(a), y + r * 0.78 * math.sin(a), D + legs / 2 + 0.3), (0.25, 0.25, legs + 0.6), "Metal")
    FB.tank(part, r, h, slot, 48, offset=(x, y), z0=D + legs, welds=False)
    if band:
        part.lathe([(r + 0.02, D + legs + h * 0.72), (r + 0.02, D + legs + h * 0.84)], "Livery", 48, offset=(x, y))


def drum(part, x0, x1, y, r, z, slot="Body", band=True):
    """Tanque deitado ao longo de X, sobre dois berços."""
    part.transformed(FB.along_x(x0, y, z), lambda: FB.tank(part, r, x1 - x0, slot, 48, welds=False))
    for t in (0.22, 0.78):
        x = x0 + (x1 - x0) * t
        span(part, x - 0.25, x + 0.25, y - r * 0.8, y + r * 0.8, D, z - r * 0.55, "Concrete")
    if band:
        part.transformed(FB.along_x(x0, y, z), lambda: part.lathe(
            [(r + 0.015, (x1 - x0) * 0.42), (r + 0.015, (x1 - x0) * 0.58)], "Livery", 48))


def dike(part, x0, x1, y0, y1, h=0.9):
    """Mureta de contenção em volta de tanques."""
    for y in (y0, y1):
        span(part, x0 - 0.15, x1 + 0.15, y - 0.15, y + 0.15, D, D + h, "Concrete")
    for x in (x0, x1):
        span(part, x - 0.15, x + 0.15, y0, y1, D, D + h, "Concrete")


def road(part, x0, x1, y0, y1):
    """Pista de asfalto, com as bordas pintadas."""
    z = D + 0.006
    part.quad([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], "Dark", normal=(0, 0, 1))
    long_x = x1 - x0 > y1 - y0
    for e in (0.25, -0.25):
        if long_x:
            y = (y0 if e > 0 else y1) + e
            part.quad([(x0, y - 0.07, z + 0.006), (x1, y - 0.07, z + 0.006), (x1, y + 0.07, z + 0.006), (x0, y + 0.07, z + 0.006)], "Body", normal=(0, 0, 1))
        else:
            x = (x0 if e > 0 else x1) + e
            part.quad([(x - 0.07, y0, z + 0.006), (x + 0.07, y0, z + 0.006), (x + 0.07, y1, z + 0.006), (x - 0.07, y1, z + 0.006)], "Body", normal=(0, 0, 1))


def buttress(part, x0, x1, y, w, z0, z1):
    """Contraforte: uma cunha de concreto encostada em x0, que desce até o piso em x1."""
    ya, yb = y - w / 2, y + w / 2
    for yy, s in ((ya, -1), (yb, 1)):
        part.quad([(x0, yy, z0), (x1, yy, z0), (x1, yy, z0 + 0.5), (x0, yy, z1)], "Concrete", normal=(0, s, 0))
    part.quad([(x0, ya, z1), (x0, yb, z1), (x1, yb, z0 + 0.5), (x1, ya, z0 + 0.5)], "Concrete", normal=(1, 0, 1))
    part.quad([(x1, ya, z0), (x1, yb, z0), (x1, yb, z0 + 0.5), (x1, ya, z0 + 0.5)], "Concrete", normal=(1, 0, 0))


# --- Banco horizontal ---------------------------------------------------------------------------------------

def bench(part, level):
    """O bloco de empuxo e o berço do motor são os mesmos nos três níveis (teststand_props.py); o que os cerca é reformado."""
    import teststand_n1, teststand_n2, teststand_n3  # noqa: E401, PLC0415 — os três importam este arquivo
    {1: teststand_n1, 2: teststand_n2, 3: teststand_n3}[level].build(part)


# --- Centro de operações, que o depósito de nível 3 também usa ----------------------------------------------------

def ops_center(part, bounds):
    """Centro de operações: base de concreto e um volume de vidro em balanço, virado para −X."""
    x0, x1, y0, y1 = bounds
    span(part, x0 + 7.0, x1 - 1.0, y0 + 3.0, y1 - 3.0, D, D + 5.0, "Livery2")
    for k in range(9):
        yy = y0 + 5.0 + (y1 - y0 - 10.0) * k / 8
        span(part, x0 + 6.9, x0 + 7.0, yy - 1.3, yy + 1.3, D + 0.6, D + 4.2, "Glass")
    span(part, x0 + 2.2, x1, y0, y1, D + 5.0, D + 5.8, "Body")
    z1, z2 = D + 5.8, D + 13.0
    # fachada inclinada de vidro
    part.quad([(x0 + 2.6, y0 + 0.4, z1), (x0 + 2.6, y1 - 0.4, z1), (x0, y1 - 0.4, z2), (x0, y0 + 0.4, z2)], "Glass", normal=(-1, 0, -0.3))
    for s, y in ((-1, y0 + 0.4), (1, y1 - 0.4)):
        part.quad([(x0 + 2.6, y, z1), (x1 - 6.0, y, z1), (x1 - 6.0, y, z2), (x0, y, z2)], "Glass", normal=(0, s, 0))
        for k in range(1, 5):
            xx = x0 + 2.6 + k * 3.1
            part.box((xx, y, (z1 + z2) / 2), (0.10, 0.16, z2 - z1), "Metal")
    n = 20
    for k in range(n + 1):
        yy = y0 + 0.4 + (y1 - y0 - 0.8) * k / n
        part.beam((x0 + 2.55, yy, z1), (x0 - 0.05, yy, z2), 0.10, "Metal", height=0.18)
    part.beam((x0 + 1.25, y0 + 0.4, (z1 + z2) / 2), (x0 + 1.25, y1 - 0.4, (z1 + z2) / 2), 0.14, "Metal")
    span(part, x1 - 6.0, x1 - 0.4, y0 + 0.4, y1 - 0.4, z1, z2, "Body")
    span(part, x1 - 0.4, x1 - 0.3, y0 + 4.0, y1 - 4.0, z1 + 1.5, z1 + 3.4, "Glass")
    span(part, x0 - 1.4, x1 + 0.2, y0 - 0.6, y1 + 0.6, z2, z2 + 0.9, "Livery")
    span(part, x0 + 4.0, x1 - 4.0, y0 + 5.0, y1 - 5.0, z2 + 0.9, z2 + 1.0, "Concrete")
    for yy in (y0 + 10.0, y1 - 10.0):
        part.box((x1 - 8.0, yy, z2 + 1.9), (4.5, 3.4, 1.8), "Metal")
        part.lathe([(1.1, z2 + 2.8), (1.1, z2 + 3.2), (0.0, z2 + 3.2)], "Dark", 28, offset=(x1 - 8.0, yy))
    yc = (y0 + y1) / 2   # antena de telemetria
    part.tube((x1 - 9.0, yc, z2 + 0.9), (x1 - 9.0, yc, z2 + 4.0), 0.4, "Body", 20)
    rot = Matrix.Translation((x1 - 9.0, yc, z2 + 4.6)) @ Matrix.Rotation(math.radians(-50), 4, "Y")
    dish = [(2.6 * t, 0.9 * t * t) for t in (k / 10 for k in range(11))]
    part.transformed(rot, lambda: (part.lathe(dish, "Body", 48), part.lathe([(r, z + 0.05) for r, z in reversed(dish)], "Body", 48),
                                   part.tube((0, 0, 0.1), (0, 0, 1.9), 0.06, "Metal", 8), part.box((0, 0, 2.0), (0.4, 0.4, 0.4), "Dark")))


# --- Montagem por nível -----------------------------------------------------------------------------------------

def build_level(level):
    part = artlib.Part(T.asset(level))
    B.slab(part, T.footprint(level), f"bancada{level}")
    bench(part, level)
    if level != 2:                      # a do nível 2, com a faixa do meio, está em teststand_n2.py
        for r in T.roads(level):
            road(part, *r)
    check_clearance(part, level)
    check_roads(part, level)
    import encaixe  # noqa: PLC0415
    bad = encaixe.report(part) + encaixe.loose_ends(part)
    if bad:
        raise SystemExit("\n  ".join(["Bancada de teste:", *bad]))
    m = K.FBX_MIRROR_Y
    obj = part.build(mirror_y=m)
    for bay in T.bays(level):
        artlib.socket(obj, f"{T.SOCKET_PREFIX}{bay.name}", (bay.x_engines, bay.y, bay.rocket.axis_z), m)
    for name, (loc, _) in T.logo_sockets(level).items():
        artlib.socket(obj, name, loc, m)
    return obj


def check_roads(part, level):
    """Nada em cima das pistas, até a altura de um caminhão: já houve um poste no meio de uma e as colunas de uma marquise em outra. Passam as tampas e a
    canaleta de cabos, de menos de 10 cm."""
    part.bm.verts.index_update()
    co = np.array([v.co for v in part.bm.verts])
    spots = [co, np.array([f.calc_center_median() for f in part.bm.faces])]         # os vértices e os centros, por causa das faces grandes
    for x0, x1, y0, y1 in T.roads(level):
        for q in spots:
            on = (q[:, 0] > x0 + 0.02) & (q[:, 0] < x1 - 0.02) & (q[:, 1] > y0 + 0.02) & (q[:, 1] < y1 - 0.02) & (q[:, 2] > D + 0.10) & (q[:, 2] < D + 4.5)
            if on.any():
                raise SystemExit(f"N{level}: em cima da pista de x {x0} a {x1}: {[tuple(round(float(k), 1) for k in c) for c in q[on][:6]]}")


def check_clearance(part, level):
    """Nenhum vértice entra no motor deitado, nos estágios em pé nem nos bocais, e nada passa pela frente (+X)
    do estágio, por onde ele entra."""
    vac = K.HARRIER1_VAC
    # a cabeça do motor é mais fina que o bocal, e as linhas de propelente chegam até ela; em x = 0, o flange do banco encosta no gimbal
    tests = [("motor do banco", "x", T.BENCH, K.HARRIER1.exit_radius + 0.05, K.HARRIER1.exit_z, -0.80), ("cabeça do motor", "x", T.BENCH, 0.385, -0.80, -0.001)]
    if level >= 2:
        tests += [("2º estágio", "z", T.TOWER, T.HULL, 0.02, K.STAGE2_LENGTH), ("bocal de vácuo", "z", T.TOWER, vac.exit_radius + 0.05, vac.exit_z, 0.0)]
    if level >= 3:
        tests += [("núcleo pesado", "z", T.TWIN_A, T.CORE_RADIUS, 0.0, T.CORE_LENGTH), ("1º estágio", "z", T.TWIN_B, T.HULL, 0.0, K.STAGE1_LENGTH)]
    for name, axis, (cx, cy, cz), r, a, b in tests:
        near, where = 99.0, None
        for v in part.bm.verts:
            p = v.co
            along = p.x - cx if axis == "x" else p.z - cz
            if a < along < b:
                d = math.hypot(p.y - cy, p.z - cz) if axis == "x" else math.hypot(p.x - cx, p.y - cy)
                if d < near:
                    near, where = d, tuple(round(c, 2) for c in p)
        print(f"N{level} folga {name}: {near - r:+.3f} m")
        if near < r - 1e-3:
            raise SystemExit(f"N{level}: vértice dentro de {name}, em {where}")
        if axis == "z" and b > 1.0:   # entrada pela frente: um corredor da largura do estágio
            for f in part.bm.faces:
                c = f.calc_center_median()
                if cx + r + 1.0 < c.x < cx + 20.0 and abs(c.y - cy) < r and cz + a + 4.0 < c.z < cz + b:
                    raise SystemExit(f"N{level}: entrada de {name} obstruída em {tuple(round(k, 1) for k in c)}")


# --- Revisão ------------------------------------------------------------------------------------------------------

def load(name):
    bpy.ops.import_scene.fbx(filepath=str(OUT / f"{name}.fbx"))
    mesh = None
    for o in list(bpy.context.selected_objects):
        if o.type == "MESH":
            mesh = o
        else:
            o.hide_render = True
    return mesh


def stand_stage(name, engine, spot):
    """Um estágio em pé na posição de teste, com os motores. Devolve os objetos, para mostrar e esconder."""
    from build_mirante1 import place  # noqa: PLC0415
    base = Matrix.Translation(B.at(*spot))
    mesh = load(name)
    mesh.matrix_world = base @ mesh.matrix_world
    eng = load(engine)
    eng.hide_render = True
    bpy.context.view_layer.update()
    before = set(bpy.data.objects)
    for s in [c for c in mesh.children if c.name.startswith("SOCKET_Engine")]:
        place(eng, Matrix.Translation(s.matrix_world.translation) @ eng.matrix_world)
    return [mesh] + [o for o in bpy.data.objects if o not in before]


def review(objs):
    shoot = B.review_scene(objs, sun_yaw=-35.0)
    eng = load("SM_Harrier1")
    eng.matrix_world = Matrix.Translation(B.at(*T.BENCH)) @ Matrix.Rotation(math.radians(90), 4, "Y") @ eng.matrix_world
    s2 = stand_stage("SM_Kestrel9_Stage2", "SM_Harrier1Vac", T.TOWER)
    s1 = stand_stage("SM_Kestrel9_Stage1", "SM_Harrier1", T.TWIN_B)
    shots = {
        1: [("N1", (42.0, 112.0, 34.0), (2.0, 61.0, 0.0), 28), ("N1_motor", (-13.0, 46.0, 5.5), (3.0, 61.0, 2.6), 26, 0.5),
            ("N1_empuxo", (-2.6, 56.4, 3.6), (0.9, 60.2, 2.3), 26, 0.9), ("N1_linhas", (-3.6, 64.4, 2.6), (0.2, 60.4, 1.6), 26, 0.9),
            ("N1_sapata", (1.1, 58.0, 4.0), (2.4, 58.95, 3.6), 32, 0.9), ("N1_bomba", (-13.6, 65.2, 2.3), (-11.9, 68.4, 0.8), 32, 0.3), ("N1_motobomba", (-8.8, 71.2, 2.2), (-11.0, 68.4, 0.8), 34, 0.3), ("N1_succao", (-13.7, 71.6, 2.4), (-13.0, 68.3, 0.6), 30, 0.5),
            ("N1_bocal", (-4.6, 70.6, 2.5), (-2.7, 73.4, 1.75), 34, 0.4), ("N1_bocal2", (4.6, 70.6, 2.5), (2.7, 73.4, 1.75), 34, 0.4), ("N1_turbina", (-0.9, 58.7, 2.3), (-0.45, 59.9, 2.2), 38, 0.9), ("N1_turbina2", (-1.0, 61.1, 1.9), (-0.45, 60.0, 2.15), 38, 0.9),
            ("N1_rampa", (-4.6, 52.6, 5.0), (-14.6, 61.0, 1.9), 28, 0.3), ("N1_carreta", (-10.5, 66.0, 5.2), (0.0, 74.0, 1.8), 26, 0.3),
            ("N1_rodas", (-10.5, 69.6, 1.7), (-4.2, 74.3, 1.3), 28, 0.4), ("N1_controle", (13.4, 50.4, 6.2), (25.6, 59.6, 2.6), 26, 0.2),
            ("N1_escada", (18.2, 47.6, 3.4), (24.2, 54.6, 2.8), 28, 0.3), ("N1_teto", (15.5, 66.5, 10.5), (25.4, 58.0, 5.2), 34, 0.1), ("N1_fundos", (40.0, 48.0, 8.0), (27.0, 62.0, 2.0), 28, 0.3)],
        2: [("N2", (112.0, 118.0, 70.0), (-4.0, 12.0, 12.0), 26), ("N2_torre", (-46.0, -40.0, 14.0), (2.0, -2.0, 22.0), 24, 0.6), ("N2_celula", (-62.0, 104.0, 26.0), (-14.0, 58.0, 4.0), 28),
            ("N2_frente", (46.0, 6.0, 18.0), (0.0, 0.0, 24.0), 26, 0.4), ("N2_pisos", (15.0, -13.5, 30.5), (0.0, 0.0, 25.0), 26, 0.4), ("N2_anel", (6.2, -3.6, 23.6), (0.2, 0.6, 20.8), 24, 0.6),
            ("N2_escada", (-16.0, 24.0, 22.0), (-1.0, 9.5, 21.0), 28, 0.3), ("N2_balde", (-27.0, 0.0, 6.5), (0.0, 0.0, 6.8), 26, 0.8), ("N2_portico", (28.0, 16.0, 53.0), (5.0, 0.0, 46.5), 30, 0.1),
            ("N2_caixa", (24.0, -46.0, 38.0), (0.0, -28.0, 30.0), 30, 0.2), ("N2_caixa_pe", (13.0, -23.0, 4.6), (2.0, -21.0, 2.2), 26, 0.4), ("N2_tanques", (-20.0, 14.0, 15.0), (2.0, 31.0, 5.0), 26, 0.2),
            ("N2_linhas", (14.5, 9.0, 5.4), (4.6, 21.0, 1.4), 26, 0.3), ("N2_registros", (-3.6, 21.8, 3.6), (0.4, 29.0, 1.8), 26, 0.6), ("N2_querosene", (27.0, 17.0, 7.0), (14.0, 28.0, 3.2), 28, 0.3),
            ("N2_passarela", (27.5, 19.5, 10.5), (18.0, 27.0, 5.8), 30, 0.2), ("N2_acesso", (-15.5, 20.5, 18.0), (-8.6, 25.6, 14.4), 32, 0.2), ("N2_gas", (4.0, 47.0, 5.0), (13.5, 39.0, 3.6), 28, 0.5), ("N2_banco", (17.5, 57.0, 5.4), (1.5, 60.5, 3.2), 24, 0.9), ("N2_entrada", (4.5, 46.5, 4.2), (-1.0, 52.6, 1.2), 28, 0.5),
            ("N2_silenciador", (-17.0, 73.0, 6.6), (-14.0, 60.0, 2.4), 26, 0.3), ("N2_chamine", (-56.0, 44.0, 20.0), (-38.0, 60.0, 10.0), 30, 0.3), ("N2_casamata", (22.0, 16.0, 12.0), (45.0, 31.0, 4.0), 28, 0.1),
            ("N2_porta", (65.0, 32.6, 2.6), (54.0, 31.0, 2.0), 32, 0.7), ("N2_espuma", (-15.6, 28.2, 2.9), (-12.9, 31.7, 1.35), 32, 0.2), ("N2_poste", (-31.0, -26.0, 17.5), (-22.0, -16.0, 14.0), 30, 0.2)],
        3: [("N3", (175.0, 150.0, 115.0), (-12.0, -42.0, 32.0), 26), ("N3_dupla", (96.0, -78.0, 18.0), (0.0, -99.0, 52.0), 20, 0.5),
            ("N3_vacuo", (-58.0, 42.0, 24.0), (-4.0, 4.0, 18.0), 24, 0.3), ("N3_jato", (-112.0, -158.0, 34.0), (-8.0, -98.0, 40.0), 22, 0.4),
            ("N3_cima", (-9.0, -26.0, 400.0), (-9.0, -25.9, 0.0), 34), ("N3_torre", (44.0, 30.0, 30.0), (0.0, 0.0, 26.0), 26, 0.2), ("N3_torre_frente", (30.0, -5.0, 27.0), (0.0, 0.5, 25.0), 26, 0.7),
            ("N3_telhado", (30.0, 24.0, 58.0), (0.0, 0.0, 43.0), 30, 0.1), ("N3_difusor", (-34.0, 18.0, 9.0), (-13.0, 0.0, 4.0), 26, 0.4), ("N3_difusor_perto", (-16.5, 6.6, 8.6), (-8.6, 1.4, 3.8), 24, 0.6),
            ("N3_vapor", (-56.0, 6.0, 16.0), (-30.0, 30.0, 5.0), 26, 0.2), ("N3_vao", (24.0, -86.0, 40.0), (0.0, -90.0, 41.0), 22, 0.7), ("N3_anel", (10.5, -93.5, 35.5), (0.0, -89.0, 31.5), 24, 0.8),
            ("N3_braco", (2.5, -94.8, 49.2), (-7.0, -89.0, 46.6), 26, 1.0), ("N3_boca", (13.0, -95.0, 29.5), (0.0, -88.0, 23.0), 24, 0.8), ("N3_baldes", (-66.0, -100.0, 14.0), (-10.0, -100.0, 12.0), 28, 0.5),
            ("N3_topo", (52.0, -52.0, 124.0), (0.0, -98.0, 103.0), 30, 0.1), ("N3_costas", (-46.0, -66.0, 40.0), (-14.0, -90.0, 34.0), 26, 0.3), ("N3_escada", (14.0, -58.0, 34.0), (0.0, -73.0, 32.0), 26, 0.2),
            ("N3_elevador", (30.0, -92.0, 40.0), (14.0, -78.0, 40.0), 30, 0.2), ("N3_adutoras", (28.0, -52.0, 13.0), (12.0, -68.0, 5.0), 26, 0.2), ("N3_reservatorios", (78.0, -84.0, 20.0), (46.0, -60.0, 7.0), 28, 0.2),
            ("N3_esferas", (-74.0, -34.0, 20.0), (-42.0, -57.0, 8.0), 28, 0.2), ("N3_esfera_topo", (-64.5, -44.5, 26.0), (-54.0, -55.5, 17.6), 30, 0.1), ("N3_esfera_patamar", (-39.0, -40.0, 21.0), (-51.0, -52.0, 14.5), 30, 0.1), ("N3_reservatorio_topo", (24.0, -76.0, 24.0), (37.0, -60.0, 15.2), 28, 0.1), ("N3_linhas", (-24.0, -58.0, 7.0), (-17.0, -71.5, 2.2), 26, 0.4), ("N3_bacia", (-122.0, -72.0, 14.0), (-96.0, -100.0, 0.8), 28, 0.2),
            ("N3_bombas", (-104.0, -128.0, 3.4), (-107.5, -119.6, 0.9), 30, 0.4), ("N3_centro", (56.0, -18.0, 14.0), (84.0, -46.0, 6.5), 28, 0.2), ("N3_entrada", (118.0, -34.0, 8.0), (97.0, -46.0, 4.5), 28, 0.2)],
    }
    if "--rascunho" in sys.argv:                # um quarto dos pontos e poucas amostras, para corrigir sem esperar
        bpy.context.scene.render.resolution_percentage, bpy.context.scene.cycles.samples = 100, 16
    only = next((a.split("=")[1].split(",") for a in sys.argv if a.startswith("--shots=")), [])
    # sem place(): ele faz uma cópia que continua visível, e cada nível aparecia por cima do seguinte
    for o in objs:
        o.hide_render = False
        level = next(n for n in T.LEVELS if o.name == T.asset(n))
        for q in s2:
            q.hide_render = level < 2
        for q in s1:
            q.hide_render = level < 3
        for name, *view in shots[level]:
            if only and not any(name == w or w.endswith("*") and name.startswith(w[:-1]) for w in only):
                continue
            shoot(OUT / f"review_teststand_{name}.png", *view)
        o.hide_render = True


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    artlib.reset_scene()
    OUT.mkdir(parents=True, exist_ok=True)
    built = []
    levels = next(([int(c) for c in a.split("=")[1].split(",")] for a in args if a.startswith("--nivel=")), T.LEVELS)       # --nivel=2: só um, para corrigir sem esperar
    for level in levels:
        obj = build_level(level)
        built.append(obj)
        lo = [min(v.co[i] for v in obj.data.vertices) for i in range(3)]
        hi = [max(v.co[i] for v in obj.data.vertices) for i in range(3)]
        print(f"{obj.name:16s} tri={artlib.triangle_count(obj):8d}  slots={[m.name for m in obj.data.materials]}"
              f"  min={[round(c, 3) for c in lo]} max={[round(c, 3) for c in hi]}")
        if "--no-export" not in args:
            print("  ->", export(obj))
        for child in obj.children:
            child.name = f"{obj.name}:{child.name}"
    if "--review" in args:
        review(built)


if __name__ == "__main__":
    main()
