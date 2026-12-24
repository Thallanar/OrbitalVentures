"""Gera as peças do Tatu, a cápsula pequena (SM_Tatu_*), e exporta um FBX por peça em Intermediate/Art/.

    blender -b -P Tools/Art/build_tatu.py               # só os FBX
    blender -b -P Tools/Art/build_tatu.py -- --review   # FBX e Intermediate/Art/Imagens/revisao/naves/tatu/review_tatu_*.png (--shots=a,b escolhe)

Confere a nave, com os painéis dobrados, no espaço da carenagem do Kestrel 9. Medidas em tatu_params.py; regras em docs/Arte/ContratoDeModelagem.md,
seção Tatu.
"""

import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artlib  # noqa: E402
import encaixe  # noqa: E402
import build_gaviao as GV  # noqa: E402
import build_hangar as B  # noqa: E402
import build_kestrel9 as K9  # noqa: E402
import build_rocket_parts as G  # noqa: E402
import build_ship_concepts as SC  # noqa: E402
import kestrel9_params as K  # noqa: E402
import mirante1_params as M  # noqa: E402
import ship_props as X  # noqa: E402
import tatu_params as P  # noqa: E402
from lab_props import solid_lathe  # noqa: E402

OUT = B.OUT
TAU = 2 * math.pi
polar = X.polar
PROBLEMS = []


# --- Peças -----------------------------------------------------------------------------------------------------------------------------------------

def capsule(p):
    rng = B.seeded("tatu")
    rc, H = SC.shape(P.PROFILE), P.CAPSULE_H
    X.shield(p, P.PROFILE[0][1], P.SHIELD, rng, 7, P.SHIELD_TILE)
    SC.carapace(p, rc, 0.0, rng)
    for k in range(4):                          # os jatos da volta saem por baixo da primeira cinta
        X.rim_jets(p, lambda z: rc(z) + 0.04, TAU * (k + 0.5) / 4, P.RCS_CAPSULE_Z, 0.06)
    X.skin(p, rc, 1.35, H - 0.05, "GlossWhite", rng, 0.36, [(2.22, H - 0.05, "GlossBlack")], vertical=9)
    X.ring(p, rc, 1.37, 0.05, 0.05, "Metal", 96, 36)
    for a in (-0.42, 0.42):                     # os dois olhos
        X.window(p, rc, a, 1.76, 0.20, "GlossBlack")
    X.hatch(p, rc, math.pi, 1.76, 0.54, 0.56)
    for a in (math.pi - 0.42, math.pi + 0.42):
        X.handrail(p, [polar(rc(z), a, z) for z in (1.48, 1.80, 2.12)], X.radial, off=0.06)
    for a in (1.42, -1.42):                     # as tampas dos paraquedas, um principal de cada lado
        X.on(p, rc, a, 1.84, lambda: (p.box((0.010, 0, 0), (0.03, 0.56, 0.46), "Livery"), p.box((0.028, 0, 0), (0.012, 0.48, 0.38), "GlossWhite"), p.box((0.036, 0, 0.0), (0.008, 0.16, 0.05), "Accent"),
                                      [p.tube((0.02, y, z), (0.038, y, z), 0.014, "Dark", 6, caps=True) for y in (-0.255, 0.0, 0.255) for z in (-0.205, 0.205)]))
    for a in (0.92, -0.92):                     # os respiros da cabine, com a grelha
        X.on(p, rc, a, 1.62, lambda: (p.box((0.015, 0, 0), (0.04, 0.17, 0.11), "Metal"), [p.box((0.038, 0, z), (0.010, 0.14, 0.010), "Dark") for z in (-0.033, -0.011, 0.011, 0.033)]))
    solid_lathe(p, [(0.66, H - 0.05), (0.72, H - 0.05), (0.72, H), (0.0, H)], "Metal", 64)
    X.dock(p, H, P.DOCK_R)


def service(p):
    rng = B.seeded("servico-tatu")
    R, H, zb = P.R, P.SERVICE_H, P.BASE_Z
    rs = lambda z: R  # noqa: E731
    # o anel que prende no flange do foguete, o mesmo do Mirante-1, e o cilindro de apoio
    solid_lathe(p, [(M.CLAMP_INNER, 0.0), (M.CLAMP_OUTER, 0.0), (M.CLAMP_OUTER, M.CLAMP_TOP_Z), (0.67, M.CLAMP_TOP_Z), (0.67, zb)], "Metal", 96)
    p.lathe([(0.63, zb), (0.63, 0.0), (M.CLAMP_INNER, 0.0)], "Dark", 72)
    for k in range(24):
        t = TAU * k / 24
        p.box(polar(0.685, t, 0.12), (0.05, 0.06, 0.10), "Accent" if k % 6 == 0 else "Metal", rotation_z=t)
        p.beam(polar(0.68, t, 0.18), polar(0.68, t, zb - 0.03), 0.03, "Metal", height=0.03, up=(math.cos(t), math.sin(t), 0))
    X.ring(p, lambda z: 0.67, 0.34, 0.05, 0.02, "Metal", 72)
    p.lathe([(0.67, zb), (1.16, zb)][::-1], "Foil", 96)
    p.lathe([(1.16, zb), (R, zb + 0.12)], "Metal", 96)
    for k in range(16):
        t = TAU * (k + 0.5) / 16
        p.beam(polar(0.70, t, zb - 0.01), polar(1.14, t, zb - 0.01), 0.035, "Foil", height=0.02)
    n, q = P.ENGINES
    for k in range(n):
        t = TAU * k / n
        X.thruster(p, (q * math.cos(t), q * math.sin(t), P.GIMBAL_Z), *P.ENGINE)
        p.lathe([(0.17, zb + 0.002), (0.13, zb - 0.03), (0.16, zb - 0.05), (0.10, zb - 0.07)][::-1], "Foil", 32, offset=(q * math.cos(t), q * math.sin(t)))
        X.rcs(p, rs, t + TAU / 8, P.RCS_Z, 0.75)
        for d in (-0.28, 0.28):                 # as garrafas de gás, entre os motores
            X.tank(p, polar(0.93, t + TAU / 8 + d, zb - 0.09), 0.13, "GlossBlack" if d > 0 else "GlossSilver", rng)
    X.blanket(p, rs, zb + 0.12, 0.98, rng, "Foil", 14, 1, 0.010)
    X.ring(p, rs, 0.99, 0.05, 0.022, "Metal", 96, 48)
    X.skin(p, rs, 1.01, 1.95, "GlossWhite", rng, 0.47, [(1.28, 1.60, "Livery")], vertical=8)
    for s in (-1, 1):
        X.radiator(p, rs, math.pi + s * 0.62 - 0.30, math.pi + s * 0.62 + 0.30, 1.05, 1.60, 7)          # abaixo dos jatos
    for a, slot in zip(P.VENTS, ("Accent", "Livery")):
        X.vent(p, rs, math.radians(a), P.VENT_Z, slot)
    X.hatch(p, rs, 0.0, 1.42, 0.30, 0.30)       # a tampa dos técnicos
    X.ring(p, rs, 1.95, 0.06, 0.025, "Metal", 96, 48)
    rt = P.PROFILE[0][1]
    p.lathe([(R, 1.98), (R, 2.12), (rt, 2.30), (rt, H)], "GlossBlack", 96)
    for k in range(24):                         # as travas entre a cápsula e o serviço
        t = TAU * k / 24
        p.beam(polar(R + 0.005, t, 1.99), polar(rt - 0.01, t, 2.27), 0.05, "Metal", height=0.035, up=(math.cos(t), math.sin(t), 0))
    ri, deck = 1.22, 1.96                       # por dentro do topo, visto quando a cápsula se solta
    p.lathe([(rt, H), (rt - 0.06, H)], "Metal", 96)
    p.lathe([(rt - 0.06, H), (ri, 2.12), (ri, deck)], "Dark", 96)
    p.lathe([(ri, deck), (0.0, deck)], "Foil", 96)
    for k in range(6):
        t = TAU * (k + 0.5) / 6
        X.tank(p, (0.62 * math.cos(t), 0.62 * math.sin(t), deck), 0.12, "GlossBlack" if k % 2 else "GlossSilver", rng)
        p.box(polar(0.98, t + TAU / 12, deck + 0.05), (0.22, 0.32, 0.10), ("Body", "Livery2", "Accent")[k % 3], rotation_z=t + TAU / 12)
        p.tube(polar(ri - 0.06, t, deck), polar(ri - 0.06, t, 2.16), 0.028, "GlossSilver", 16, caps=True)
        p.box(polar(ri - 0.02, t, 2.20), (0.08, 0.16, 0.10), "Accent", rotation_z=t)
    for a in P.WING_YAWS:                       # a placa em que a junta do painel gira
        t = math.radians(a)
        p.box(polar(R + 0.012, t, P.WING_AT[1]), (0.035, 0.22, 0.22), "Metal", rotation_z=t)
        for y in (-0.085, 0.085):
            for z in (-0.085, 0.085):
                c = Vector(polar(R + 0.028, t, P.WING_AT[1] + z)) + Vector((-math.sin(t), math.cos(t), 0)) * y
                p.tube(c, c + Vector((math.cos(t), math.sin(t), 0)) * 0.010, 0.012, "Dark", 6, caps=True)
    X.dish(p, Matrix.Translation((-R - 0.20, 0.0, 1.50)) @ Matrix.Rotation(math.radians(-80), 4, "Y"), 0.15, 0.205)


def wing_arm(p):
    """A junta que gira a asa para o Sol e a barra da primeira dobradiça. O pivô é a dobradiça, com +X para fora."""
    back = P.WING_AT[0] - P.R - 0.028
    p.tube((-back, 0, 0), (-0.012, 0, 0), 0.062, "GlossSilver", 28, caps=True)
    p.tube((-back * 0.55, 0, 0), (-back * 0.30, 0, 0), 0.072, "Accent", 28, caps=True)
    w = P.PANEL_W
    p.tube((0, -w * 0.44, 0), (0, w * 0.44, 0), 0.011, "GlossSilver", 14, caps=True)
    p.beam((-0.014, -w * 0.42, 0), (-0.014, w * 0.42, 0), 0.018, "Metal", height=0.030)


def panel(k):
    outer = {1: P.HINGE_FRONT, 2: -P.HINGE_FRONT - P.HINGE_BACK}.get(k)
    return lambda p: X.leaf_panel(p, B.seeded(f"folha{k}"), P.PANEL_W, P.PANEL_L, P.PANEL_GAP, P.PANEL_MID[k], outer)


MAKE = {"Capsule": capsule, "Service": service, "WingArm": wing_arm, **{f"WingPanel_{k}": panel(k) for k in (1, 2, 3)}}


def make(name):
    part = artlib.Part(P.asset(name))
    MAKE[name](part)
    return part


# --- Montagem e conferências ----------------------------------------------------------------------------------------------------------------------------------

def transforms(opened=1.0, sun=0.0):
    """[(peça, matriz, grupo)] da nave, com z = 0 na interface com o foguete. `opened`: os painéis, de 0 (dobrados) a 1; `sun`: graus que eles giram, em
    sentidos opostos dos dois lados, para olharem para o mesmo Sol."""
    Tr, R = Matrix.Translation, lambda a, ax: Matrix.Rotation(math.radians(a), 4, ax)  # noqa: E731
    out = [("Service", Matrix(), "Service"), ("Capsule", Tr((0, 0, P.SERVICE_H)), "Capsule")]
    for sock, (q, yaw) in P.sockets("Service").items():
        if sock.startswith("Wing_"):
            m = Tr(q) @ R(yaw, "Z") @ R(sun if sock == "Wing_A" else -sun, "X")
            out.append(("WingArm", m, sock))
            for k, host in ((1, "WingArm"), (2, "WingPanel_1"), (3, "WingPanel_2")):
                m = m @ Tr(P.sockets(host)[f"Panel_{k}"][0]) @ R(P.PANEL_FOLD[k] * (1 - opened), "Y")
                out.append((f"WingPanel_{k}", m, sock))
    return out


def check_part(name, part):
    vs = [v.co for v in part.bm.verts]
    lo, hi = min(v.z for v in vs), max(v.z for v in vs)
    wide, far = max(math.hypot(v.x, v.y) for v in vs), max(v.x for v in vs)
    ok = {"Capsule": abs(lo + P.SHIELD + P.SHIELD_TILE) < 0.01 and abs(hi - P.CAPSULE_H - P.DOCK_TOP) < 0.02, "Service": abs(lo) < 5e-3 and abs(hi - P.SERVICE_H) < 0.01 and wide < P.ENVELOPE_R,
          "WingArm": far < 0.02}.get(name, abs(far - P.PANEL_L - P.PANEL_GAP / 2) < 0.04)
    if not ok:
        PROBLEMS.append(f"{part.name}: z de {lo:.3f} a {hi:.3f}, raio {wide:.3f}, até x = {far:.3f}")


def check_all(parts):
    """A nave dobrada no espaço da carenagem, com a folga medida; as folhas empilhadas sem se tocar; e os painéis abrindo e girando sem bater."""
    ship = GV.merged(transforms(0.0), parts)
    wide, top = max(math.hypot(v.co.x, v.co.y) for v in ship.verts), max(v.co.z for v in ship.verts)
    ship.free()
    print(f"Tatu no Kestrel 9: folga de {100 * (K.FAIRING_DIAMETER / 2 - K.FAIRING_WALL - wide):.0f} cm até a parede da carenagem, e {100 * (P.ENVELOPE_H - top):.0f} cm até o fim do trecho reto")
    if wide > P.ENVELOPE_R or top > P.ENVELOPE_H:
        PROBLEMS.append(f"fora do espaço da carenagem: raio {wide:.3f} (máximo {P.ENVELOPE_R:.2f}), altura {top:.2f}")
    body = GV.merged([x for x in transforms() if x[2] in ("Service", "Capsule")], parts)
    btree = BVHTree.FromBMesh(body)
    c = Vector(P.sockets("Service")["Wing_A"][0])
    for u, sun in [(k / 12, 0.0) for k in range(13)] + [(1.0, s) for s in (30.0, 60.0, 90.0, 120.0, 180.0)]:
        wing = GV.merged([x for x in transforms(u, sun) if x[2] == "Wing_A"], parts)
        hit = GV.hits(wing, btree, body, lambda q: (q - c).length < 0.14)        # a junta toca na placa dela
        wing.free()
        if hit:
            PROBLEMS.append(f"painéis {100 * u:.0f}% abertos, giro {sun:.0f}°: batem na nave em {hit}")
    body.free()
    for u in (k / 12 for k in range(13)):
        items = [x for x in transforms(u) if x[2] == "Wing_A" and x[0] != "WingArm"]
        for i, j in ((0, 1), (1, 2), (0, 2)):
            a, b = GV.merged([items[i]], parts), GV.merged([items[j]], parts)
            pin = items[j][1].translation           # perto da dobradiça, os pinos das duas folhas se encaixam
            axis = items[j][1].to_3x3() @ Vector((0, 1, 0))
            hit = GV.hits(a, BVHTree.FromBMesh(b), b, lambda q: ((q - pin) - axis * (q - pin).dot(axis)).length < 0.05)
            a.free()
            b.free()
            if hit:
                PROBLEMS.append(f"folhas {i + 1} e {j + 1} se tocam com {100 * u:.0f}% abertos, em {hit}")


# --- Revisão -----------------------------------------------------------------------------------------------------------------------------------------------

def put(objs, items, base=Matrix()):
    flip = Matrix.Diagonal((1, -1, 1, 1)) if K.FBX_MIRROR_Y else Matrix()
    out = []
    for name, m, *_ in items:
        o = bpy.data.objects.new("Vista_" + name, objs[P.asset(name)].data)
        o.matrix_world = flip @ base @ m @ flip
        bpy.context.scene.collection.objects.link(o)
        out.append(o)
    return out


def rocket_nose():
    """O topo do Kestrel 9, com uma metade da carenagem, só para a imagem."""
    out = []
    before = set(bpy.data.objects)
    stage, half = K9.build_stage2(), K9.build_fairing_half("SM_Kestrel9_Fairing_B", math.pi, TAU)
    for o in set(bpy.data.objects) - before:
        o.location.z += 3.0 - (K.STAGE2_LENGTH if o is stage else 0.0) if o.parent is None else 0.0
        if o.type == "MESH":
            out.append(o)
    assert half in out
    return out


def review(objs):
    Tr, R = Matrix.Translation, lambda a, ax: Matrix.Rotation(math.radians(a), 4, ax)  # noqa: E731
    shoot = G.big_scene(objs)
    lift = Tr((0, 0, 3.0))
    boom = {"Capsule": Vector((0, 0, 1.9)), "Service": Vector(), "Wing_A": Vector((0, 0.9, 0)), "Wing_B": Vector((0, -0.9, 0))}
    sets = {"nave": put(objs, transforms(1.0, 78.0), lift), "dobrada": put(objs, transforms(0.0), lift), "abrindo": put(objs, transforms(0.5), lift),
            "explodida": put(objs, [(n, Tr(boom[g]) @ m, g) for n, m, g in transforms(1.0, 90.0)], lift), "volta": put(objs, [("Capsule", Matrix(), "")], Tr((0, 0, 3.0)) @ R(-62, "Y")),
            "servico": put(objs, [x for x in transforms(1.0, 90.0) if x[2] != "Capsule"], lift), "kestrel": put(objs, transforms(0.0), lift)}
    only = next((a.split("=")[1].split(",") for a in sys.argv if a.startswith("--shots=")), [])
    if not only or "kestrel" in only:
        sets["kestrel"] += rocket_nose()
    for g in sets.values():
        for o in g:
            o.hide_render = True
    shots = [("antena", (-3.2, 1.4, 5.1), (-1.4, 0.0, 4.55), 42, 0.2, "nave"), ("painel_costas", (-3.0, 4.4, 5.3), (0.0, 2.9, 4.8), 34, 0.2, "nave"),
             ("nave", (9.6, -5.2, 7.2), (0.0, 0.0, 5.4), 33, 0.0), ("painel", (3.9, 4.6, 6.4), (0.1, 2.75, 4.8), 34, 0.0, "nave"), ("rosto", (3.9, -2.3, 8.3), (0.4, 0.0, 6.9), 36, 0.0, "nave"), ("porta", (-4.2, -2.4, 8.4), (-0.4, 0.0, 6.7), 35, 0.3, "nave"),
             ("motores", (4.4, -3.2, 2.4), (0.0, 0.0, 4.0), 34, 0.2, "nave"), ("dobrada", (5.4, 6.8, 6.0), (0.0, 0.0, 5.4), 36, 0.0), ("abrindo", (7.2, 6.4, 6.6), (0.0, 0.6, 5.2), 34, 0.0), ("costas", (-8.4, 5.6, 6.6), (0.0, 0.0, 5.3), 33, 0.2, "nave"),
             ("volta", (4.6, -3.6, 2.2), (0.2, 0.0, 3.0), 34, 0.2), ("servico", (5.4, -4.6, 8.2), (0.0, 0.0, 4.5), 33, 0.0), ("kestrel", (9.5, 12.5, 8.5), (0.0, 0.0, 6.6), 32, 0.0), ("explodida", (13.0, -6.5, 8.0), (0.0, 0.0, 5.7), 30, 0.0)]
    for name, eye, aim, lens, light, *use in shots:
        if only and name not in only:
            continue
        group = sets[use[0] if use else name]
        for o in group:
            o.hide_render = False
        shoot(OUT / f"review_tatu_{name}.png", eye, aim, lens, light)
        for o in group:
            o.hide_render = True


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    artlib.reset_scene()
    OUT.mkdir(parents=True, exist_ok=True)
    G.use(G.P.SMALL)
    objs = {}
    parts = {n: make(n) for n in P.PIECES}
    PROBLEMS.extend(encaixe.apart_report(transforms(), parts))
    for n, part in parts.items():
        check_part(n, part)
        PROBLEMS.extend(encaixe.report(part) + encaixe.loose_ends(part))
    check_all(parts)
    for n, part in parts.items():
        obj = part.build(mirror_y=K.FBX_MIRROR_Y)
        for s, (p, yaw) in P.sockets(n).items():
            artlib.socket(obj, s, p, K.FBX_MIRROR_Y, math.radians(yaw))
        objs[P.asset(n)] = obj
        print(f"{obj.name:26s} tri={artlib.triangle_count(obj):7d}  slots={[m.name for m in obj.data.materials]}")
        if "--no-export" not in args:
            K9.export(obj)
        for c in obj.children:
            c.name = f"{n}:{c.name}"
    print(f"Tatu: {P.SERVICE_H + P.CAPSULE_H + P.DOCK_TOP:.2f} m, {sum(P.MASS.values()) / 1000:.1f} t, {P.delta_v():.0f} m/s no módulo de serviço")
    if PROBLEMS:
        print("Tatu fora das medidas:\n  " + "\n  ".join(PROBLEMS))
        if "--force" not in args:
            raise SystemExit(1)
    if "--review" in args:
        review(objs)


if __name__ == "__main__":
    main()
