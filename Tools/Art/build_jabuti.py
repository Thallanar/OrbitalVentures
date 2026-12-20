"""Gera as peças do Jabuti, a cápsula da Lua (SM_Jabuti_*), e exporta um FBX por peça em Intermediate/Art/.

    blender -b -P Tools/Art/build_jabuti.py               # só os FBX
    blender -b -P Tools/Art/build_jabuti.py -- --review   # FBX e Intermediate/Art/Imagens/revisao/naves/jabuti/review_jabuti_*.png (--shots=a,b escolhe)

Confere a nave, com os painéis dobrados, dentro da ponta do Guará. Medidas em jabuti_params.py; regras em docs/Arte/ContratoDeModelagem.md, seção Jabuti.
"""

import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artlib  # noqa: E402
import build_gaviao as GV  # noqa: E402
import build_guara as GR  # noqa: E402
import build_hangar as B  # noqa: E402
import build_rocket_parts as G  # noqa: E402
import build_ship_concepts as SC  # noqa: E402
import jabuti_params as P  # noqa: E402
import kestrel9_params as K  # noqa: E402
import ship_props as X  # noqa: E402
from build_kestrel9 import export  # noqa: E402
from lab_props import solid_lathe  # noqa: E402

OUT = B.OUT
TAU = 2 * math.pi
SEG = 128
polar = X.polar
HATCH, HATCH_Z = math.pi, 1.80  # a escotilha, de frente para a passarela do Guará
PROBLEMS = []


# --- Peças -----------------------------------------------------------------------------------------------------------------------------------------

def capsule(p):
    rng = B.seeded("jabuti")
    rc = SC.shape(P.PROFILE)
    b, H = P.PROFILE[0][1], P.CAPSULE_H
    # o escudo térmico: a calota de blocos, vista quando o serviço se solta
    sr = (b * b + P.SHIELD ** 2) / (2 * P.SHIELD)
    cap = lambda r: sr - P.SHIELD - math.sqrt(sr * sr - r * r)  # noqa: E731
    p.lathe([(b * k / 24, cap(b * k / 24)) for k in range(25)][::-1], "Dark", SEG)
    rows = 9
    for j in range(rows):
        r0, r1 = b * (j + 0.02) / rows, b * (j + 0.98) / rows
        n = max(1, 6 * j)
        for k in range(n):
            t0, t1 = (TAU * (k + 0.02) / n, TAU * (k + 0.98) / n) if n > 1 else (0.0, TAU)
            q = 3 if n > 1 else 24
            g = [[polar(r, t0 + (t1 - t0) * u / q, cap(r) - P.SHIELD_TILE) for u in range(q, -1, -1)] for r in (max(r0, 0.001), (r0 + r1) / 2, r1)]
            p.grid(g, "Oak", [[(rng.random(), 0.0)] * (q + 1)] * 3)
    p.lathe([(rc(0.30 * k / 8), 0.30 * k / 8) for k in range(9)], "GlossSilver", SEG)
    for k in range(40):                         # a borda do escudo, em blocos
        t = TAU * k / 40
        p.beam(polar(rc(0.02) + 0.002, t, 0.02), polar(rc(0.28) + 0.002, t, 0.28), 0.014, "Dark", height=0.012, up=(math.cos(t), math.sin(t), 0))
    p.lathe([(rc(0.30 + 2.65 * k / 30), 0.30 + 2.65 * k / 30) for k in range(31)], "GlossBlack", SEG)
    X.ring(p, rc, 0.31, 0.05, 0.04, "Metal", SEG, 72)
    for j, (zc, h, m) in enumerate(((0.67, 0.64, 15), (1.17, 0.64, 14), (1.67, 0.62, 12), (2.15, 0.56, 10), (2.58, 0.42, 8))):
        for k in range(m):
            t = TAU * (k + 0.5 * (j % 2)) / m
            q, w = math.remainder(t, TAU), abs(math.remainder(t - HATCH, TAU))
            if (abs(q) < 0.56 and j in (1, 2)) or (abs(q) < 0.30 and j == 3) or (w < 0.56 and j in (1, 2, 3)):
                continue                        # o rosto, com as janelas, e a escotilha
            SC.scute(p, rc, t, zc, 0.53 * TAU * rc(zc) / m, h * 1.06, rng)
    for a in (-0.30, 0.30):
        X.window(p, rc, a, 1.42, 0.25, "GlossSilver")
    X.hatch(p, rc, HATCH, HATCH_Z, 0.64, 0.80)
    for a in (HATCH - 0.35, HATCH + 0.35):
        X.handrail(p, [polar(rc(z), a, z) for z in (1.30, 1.65, 2.0)], X.radial, off=0.06)
    for a in (HATCH - 0.17, HATCH + 0.17):      # os respiros da cabine, com a grelha, embaixo da escotilha
        X.on(p, rc, a, 1.12, lambda: (p.box((0.02, 0, 0), (0.05, 0.22, 0.14), "Metal"), [p.box((0.048, 0, z), (0.012, 0.18, 0.012), "Dark") for z in (-0.045, -0.015, 0.015, 0.045)]))
    for k in range(4):                          # os jatos que viram a cápsula na volta, rentes
        a = TAU * (k + 0.5) / 4
        for d in (-0.05, 0.05):
            X.on(p, rc, a + d, 0.16, lambda: p.transformed(Matrix.Rotation(math.pi / 2, 4, "Y"), lambda: (solid_lathe(p, [(0.055, -0.02), (0.055, 0.092), (0.040, 0.092)], "Metal", 20), p.lathe([(0.040, 0.092), (0.0, 0.05)], "Dark", 20))))
    solid_lathe(p, [(0.63, H - 0.04), (0.72, H - 0.04), (0.72, H + 0.01), (0.0, H + 0.01)], "Metal", 72)
    X.dock(p, H, P.DOCK_R)


def thruster(p, at, d, length):
    """Motor auxiliar, pequeno: a cabeça, a câmara e o bocal com o anel da saída."""
    prof = artlib.bell(d * 0.13, d / 2, -length * 0.36, -length, 16)
    p.transformed(Matrix.Translation(at), lambda: (
        solid_lathe(p, [(0.0, 0.0), (d * 0.22, 0.0), (d * 0.22, -length * 0.10), (d * 0.30, -length * 0.12), (d * 0.30, -length * 0.20)][::-1], "Metal", 28),
        p.lathe([(d * 0.30, -length * 0.20), (d * 0.24, -length * 0.28), (d * 0.13, -length * 0.36)][::-1], "Metal", 32),
        p.lathe(prof[::-1], "Nozzle", 40), p.lathe([(x * 0.94, z) for x, z in prof], "Dark", 40),
        solid_lathe(p, [(d * 0.49, -length * 0.97), (d * 0.53, -length * 0.97), (d * 0.53, -length), (d * 0.47, -length)][::-1], "Metal", 40),
        [p.tube(polar(d * 0.34, TAU * k / 3, -length * 0.02), polar(d * 0.26, TAU * k / 3, -length * 0.30), d * 0.035, "GlossSilver", 10) for k in range(3)]))


def service(p):
    rng = B.seeded("servico")
    H = P.SERVICE_H
    rs = lambda z: P.R  # noqa: E731
    r = P.R
    solid_lathe(p, [(1.82, 0.05), (1.82, 0.0), (r, 0.0), (r, 0.16)], "Metal", SEG)
    p.lathe([(0.0, 0.18), (0.55, 0.16), (1.82, 0.05)], "Foil", 96)
    for k in range(16):
        t = TAU * k / 16
        p.beam(polar(0.62, t, 0.14), polar(1.80, t, 0.04), 0.05, "Foil", height=0.03)
    p.lathe([(0.60, 0.14), (0.46, 0.06), (0.52, -0.03), (0.40, -0.09), (0.46, -0.16), (0.30, -0.18)][::-1], "Foil", 48)          # a sanfona em volta do motor
    for k in range(4):
        t = TAU * (k + 0.5) / 4
        thruster(p, (1.42 * math.cos(t), 1.42 * math.sin(t), 0.10), 0.30, 0.46)
        X.tank(p, (1.15 * math.cos(t + TAU / 8), 1.15 * math.sin(t + TAU / 8), -0.08), 0.26, "GlossSilver", rng)
        X.rcs(p, rs, t, 2.10, 1.1)
    X.blanket(p, rs, 0.16, 1.20, rng, "Foil", 18, 2, 0.012)
    X.ring(p, rs, 1.22, 0.07, 0.04, "Metal", SEG, 60)
    X.skin(p, rs, 1.25, 2.45, "GlossWhite", rng, 0.6, [(1.42, 1.80, "Livery")], vertical=10)
    X.ring(p, rs, 2.45, 0.08, 0.05, "Metal", SEG, 60)
    for k in (1, 3, 5, 7):
        t = TAU * k / 8
        X.radiator(p, lambda z: r + 0.045, t - 0.25, t + 0.25, 0.26, 1.12, 8)
    for a in (0.0, math.pi):                    # os respiros dos tanques, um para cada propelente
        for d, slot in ((-0.10, "Accent"), (0.10, "Livery")):
            X.on(p, rs, a + d, 2.02, lambda: (p.box((0.02, 0, 0), (0.05, 0.16, 0.20), "Metal"), p.tube((0.04, 0, 0.0), (0.10, 0, -0.05), 0.035, "GlossSilver", 18, caps=True), p.tube((0.10, 0, -0.05), (0.112, 0, -0.06), 0.026, "Dark", 16, caps=True), p.box((0.047, 0, 0.075), (0.006, 0.12, 0.025), slot)))
    X.hatch(p, rs, 0.0, 1.62, 0.34, 0.34)       # a tampa dos técnicos, só com a moldura e a trava
    rx = SC.shape([(2.45, r), (2.65, r + 0.004), (H, P.PROFILE[0][1])])
    p.lathe([(rx(2.45 + 0.30 * k / 6), 2.45 + 0.30 * k / 6) for k in range(7)], "GlossBlack", SEG)
    for k in range(36):
        t = TAU * k / 36
        p.beam(polar(r, t, 2.50), polar(r + 0.005, t, H - 0.03), 0.06, "Metal", height=0.04, up=(math.cos(t), math.sin(t), 0))
    ri, deck = 1.92, 2.28                       # por dentro do topo, visto quando a cápsula vai embora: o convés, os tanques e as travas
    solid_lathe(p, [(P.PROFILE[0][1], H), (ri, H), (ri, deck), (0.0, deck)], "Dark", SEG)
    for k in range(6):
        t = TAU * (k + 0.5) / 6
        X.tank(p, (0.95 * math.cos(t), 0.95 * math.sin(t), deck + 0.02), 0.20, "Foil" if k % 2 else "GlossSilver", rng)
        p.box(polar(ri - 0.06, t, H - 0.10), (0.10, 0.26, 0.16), "Accent", rotation_z=t)
        p.tube(polar(ri - 0.14, t, deck), polar(ri - 0.14, t, H - 0.22), 0.04, "GlossSilver", 16, caps=True)
        p.box(polar(1.45, t + TAU / 12, deck + 0.07), (0.34, 0.42, 0.14), ("Body", "Livery2", "Accent")[k % 3], rotation_z=t + TAU / 12)
    for a in P.WING_YAWS:                       # os garfos em que os braços dos painéis dobram
        t = math.radians(a)
        c, s = math.cos(t), math.sin(t)
        y = Vector((-s, c, 0))
        rw, zw = P.WING_AT
        p.box(polar(r + 0.03, t, zw), (0.07, 0.40, 0.36), "Metal", rotation_z=t)
        for q in (-1, 1):
            p.beam(Vector(polar(r + 0.02, t, zw)) + y * q * 0.135, Vector(polar(rw + 0.05, t, zw)) + y * q * 0.135, 0.05, "Metal", height=0.16)
            p.tube(Vector(polar(rw, t, zw)) + y * q * 0.10, Vector(polar(rw, t, zw)) + y * q * 0.18, 0.05, "Accent", 20, caps=True)
    for s in (-1, 1):                           # a antena, no alto, para trás
        X.dish(p, Matrix.Translation((-1.62, s * 1.10, 2.16)) @ Matrix.Rotation(math.radians(-90), 4, "Y") @ Matrix.Rotation(math.radians(s * 34), 4, "X") @ Matrix.Translation((0, 0, 0.16)), 0.13, 0.14)


def wing_arm(p):
    X.fan_arm(p, P.ARM, P.FAN_R)


def wing_gore(p):
    X.fan_gore(p, B.seeded("gomo"), P.FAN_R, P.GORES)


def engine(p):
    X.engine(p, *P.ENGINE, (0.0, 0.0, 0.0))


MAKE = {"Capsule": capsule, "Service": service, "WingArm": wing_arm, "WingGore": wing_gore, "Engine": engine}


def make(name):
    part = artlib.Part(P.asset(name))
    MAKE[name](part)
    return part


# --- Montagem e conferências ----------------------------------------------------------------------------------------------------------------------------------

def transforms(opened=1.0, unfold=1.0, sun=0.0):
    """[(peça, matriz, grupo)] da nave, com z = 0 na base do serviço. `unfold`: o braço, de 0 (rente ao casco, para baixo) a 1; `opened`: o leque, de 0 a 1;
    `sun`: graus que o painel gira em torno do braço, num lado e no outro em sentidos opostos, para os dois olharem para o mesmo Sol."""
    Tr, R = Matrix.Translation, lambda a, ax: Matrix.Rotation(math.radians(a), 4, ax)  # noqa: E731
    out = [("Service", Matrix(), "Service"), ("Capsule", Tr((0, 0, P.SERVICE_H)), "Capsule")]
    for sock, (q, yaw) in P.sockets("Service").items():
        if sock == "Engine_00":
            out.append(("Engine", Tr(q), "Service"))
        elif sock.startswith("Wing_"):
            arm = Tr(q) @ R(yaw, "Z") @ R(90.0 * (1 - unfold), "Y") @ R(sun if sock == "Wing_A" else -sun, "X")
            out.append(("WingArm", arm, sock))
            for k in range(P.GORES):
                c, _ = P.sockets("WingArm")[f"Gore_{k:02d}"]
                out.append(("WingGore", arm @ Tr(c) @ R(180.0 + 360.0 / P.GORES * k * opened, "Z"), sock))
    return out


def check_part(name, part):
    vs = [v.co for v in part.bm.verts]
    lo, hi = min(v.z for v in vs), max(v.z for v in vs)
    wide = max(math.hypot(v.x, v.y) for v in vs)
    ok = {"Capsule": abs(lo + P.SHIELD + P.SHIELD_TILE) < 0.01 and abs(hi - P.CAPSULE_H - P.DOCK_TOP) < 0.02, "Service": abs(hi - P.SERVICE_H) < 0.01 and wide < 2.30,
          "Engine": abs(lo + P.ENGINE[1]) < 0.01, "WingArm": abs(max(v.x for v in vs) - P.ARM - 0.286) < 0.01, "WingGore": wide < P.FAN_R + 0.04}[name]
    if not ok:
        PROBLEMS.append(f"{part.name}: z de {lo:.3f} a {hi:.3f}, raio {wide:.3f}")


def check_all(parts):
    """A nave dobrada dentro do Guará, com a folga medida; e os painéis abrindo sem tocar na nave."""
    Tr = Matrix.Translation
    GU = GR.P
    nose = {n: GR.make(n) for n in ("ShipAdapter", "EscapeCover")}
    H = GU.PARTS["ShipAdapter"][0]
    shell = GV.merged([("ShipAdapter", Matrix(), ""), ("EscapeCover", Tr((0, 0, H)), "")], nose)
    tree = BVHTree.FromBMesh(shell)
    ship = GV.merged([(n, Tr((0, 0, GU.SHIP_Z)) @ m, g) for n, m, g in transforms(0.0, 0.0)], parts)
    bad = GV.hits(ship, tree, shell, lambda q: abs(q.z - GU.SHIP_Z) < 0.02 and 1.8 < math.hypot(q.x, q.y) < 2.04)     # a base apoia no anel
    if bad:
        PROBLEMS.append(f"a nave dobrada toca na ponta do Guará em {bad}")
    gap, where = {"embaixo": 9.0, "sob a capa": 9.0}, {}
    for v in ship.verts:
        if abs(v.co.z - GU.SHIP_Z) > 0.30 or math.hypot(v.co.x, v.co.y) > 2.15:       # fora da vizinhança do anel de apoio
            hit = tree.find_nearest(v.co, 0.6)
            if hit[0] is not None:
                k = "sob a capa" if v.co.z > H else "embaixo"
                if hit[3] < gap[k]:
                    gap[k], where[k] = hit[3], tuple(round(c, 2) for c in v.co)
    print("Jabuti no Guará: folga de " + " e ".join(f"{100 * v:.0f} cm {k}" for k, v in gap.items()) + f"; os pontos: {where}")
    if min(gap.values()) < P.CLEAR:
        PROBLEMS.append(f"folga menor que {100 * P.CLEAR:.0f} cm na ponta do Guará: {gap}")
    body = GV.merged([x for x in transforms() if x[2] in ("Service", "Capsule")], parts)
    btree = BVHTree.FromBMesh(body)
    for what, states in (("braço", [(0.0, u / 9) for u in range(10)]), ("leque", [(u / 6, 1.0) for u in range(7)])):
        for o, u in states:
            for sun in ((0.0,) if what == "braço" or o < 1 else (0.0, 45.0, 90.0)):
                wing = GV.merged([x for x in transforms(o, u, sun) if x[2] == "Wing_A"], parts)
                c = Vector(P.sockets("Service")["Wing_A"][0])
                hit = GV.hits(wing, btree, body, lambda q: (q - c).length < 0.30)
                wing.free()
                if hit:
                    PROBLEMS.append(f"{what} a {100 * (u if what == 'braço' else o):.0f}%, giro {sun:.0f}°: bate na nave em {hit}")
    for b in (shell, ship, body):
        b.free()
    return nose


# --- Revisão -----------------------------------------------------------------------------------------------------------------------------------------------

def put(objs, items, base=Matrix()):
    flip = Matrix.Diagonal((1, -1, 1, 1)) if K.FBX_MIRROR_Y else Matrix()
    out = []
    for name, m, *_ in items:
        o = bpy.data.objects.new("Vista_" + name, objs[name if name.startswith("SM_") else P.asset(name)].data)
        o.matrix_world = flip @ base @ m @ flip
        bpy.context.scene.collection.objects.link(o)
        out.append(o)
    return out


def review(objs):
    Tr, R = Matrix.Translation, lambda a, ax: Matrix.Rotation(math.radians(a), 4, ax)  # noqa: E731
    shoot = G.big_scene(objs)
    GU = GR.P
    lift = Tr((0, 0, 4.5))
    adapter, cover = GU.asset("ShipAdapter"), GU.asset("EscapeCover")
    H = GU.PARTS["ShipAdapter"][0]
    boom = {"Capsule": Vector((0, 0, 2.4)), "Service": Vector()}
    exploded = [(n, Tr(boom.get(g, Vector((0, 1.6 if g == "Wing_A" else -1.6, 0))) + (Vector((0, 0, -1.6)) if n == "Engine" else Vector())) @ m, g) for n, m, g in transforms(1.0, 1.0, 90.0)]
    back = [x for x in transforms(1.0, 1.0, 90.0) if x[2] != "Capsule"]
    cap = [("Capsule", Matrix(), "")]
    sets = {"nave": put(objs, transforms(1.0, 1.0, 75.0), lift), "dobrada": put(objs, transforms(0.0, 0.0), lift),
            "abrindo": put(objs, transforms(0.45, 1.0, 75.0), lift),
            "guara": put(objs, transforms(0.0, 0.0), Tr((0, 0, GU.SHIP_Z))) + put(objs, [(adapter, Matrix(), ""), (cover, Tr((0, 0, H + 5.2)), "")]),
            "explodida": put(objs, exploded, Tr((0, 0, 5.2))), "volta": put(objs, cap, Tr((0, 0, 3.6)) @ R(-62, "Y")), "servico": put(objs, back, lift)}
    for g in sets.values():
        for o in g:
            o.hide_render = True
    only = next((a.split("=")[1].split(",") for a in sys.argv if a.startswith("--shots=")), [])
    shots = [("nave", (15.5, -8.0, 9.5), (0.0, 0.0, 6.9), 33, 0.0), ("painel", (5.4, 2.6, 7.6), (0.2, 4.6, 6.3), 32, 0.0, "nave"), ("rosto", (5.6, -3.4, 9.6), (0.6, 0.0, 8.3), 36, 0.0, "nave"), ("porta", (-5.6, -3.6, 9.8), (-0.6, 0.0, 8.0), 34, 0.3, "nave"),
             ("motor", (6.0, -4.4, 3.2), (0.0, 0.0, 4.6), 32, 0.2, "nave"), ("dobrada", (7.5, 9.5, 8.2), (0.0, 0.0, 6.2), 38, 0.0), ("abrindo", (15.0, -8.0, 9.0), (0.0, 0.0, 6.6), 34, 0.0), ("costas", (-12.0, 9.5, 8.6), (0.0, 1.2, 6.2), 33, 0.2, "nave"),
             ("guara", (14.5, -11.0, 8.6), (0.0, 0.0, 7.2), 30, 0.0), ("volta", (6.5, -5.2, 2.6), (0.3, 0.0, 3.6), 34, 0.2), ("servico", (7.5, -6.5, 11.5), (0.0, 0.0, 6.4), 34, 0.0), ("explodida", (19.5, -10.0, 10.5), (0.0, 0.0, 7.0), 30, 0.0)]
    for name, eye, aim, lens, light, *use in shots:
        if only and name not in only:
            continue
        group = sets[use[0] if use else name]
        for o in group:
            o.hide_render = False
        shoot(OUT / f"review_jabuti_{name}.png", eye, aim, lens, light)
        for o in group:
            o.hide_render = True


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    artlib.reset_scene()
    OUT.mkdir(parents=True, exist_ok=True)
    G.use(G.P.SMALL)
    objs = {}

    def done(name, part, socks=(), save=True):
        obj = part.build(mirror_y=K.FBX_MIRROR_Y)
        for s, (p, yaw) in dict(socks).items():
            artlib.socket(obj, s, p, K.FBX_MIRROR_Y, math.radians(yaw))
        objs[name] = obj
        print(f"{name:26s} tri={artlib.triangle_count(obj):7d}  slots={[m.name for m in obj.data.materials]}")
        if save and "--no-export" not in args:
            export(obj)
        for c in obj.children:
            c.name = f"{name}:{c.name}"
    parts = {n: make(n) for n in P.PIECES}
    for n, part in parts.items():
        check_part(n, part)
    nose = check_all(parts)
    for n, part in parts.items():
        done(P.asset(n), part, P.sockets(n))
    for n, part in nose.items():                # a ponta do Guará, só para as imagens
        done(GR.P.asset(n), part, save=False)
    print(f"Jabuti: {sum(P.MASS.values()) / 1000:.1f} t, {P.delta_v():.0f} m/s no módulo de serviço")
    if PROBLEMS:
        print("Jabuti fora das medidas:\n  " + "\n  ".join(PROBLEMS))
        if "--force" not in args:
            raise SystemExit(1)
    if "--review" in args:
        review(objs)


if __name__ == "__main__":
    main()
