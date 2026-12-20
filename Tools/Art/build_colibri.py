"""Gera as peças do Colibri (SM_Colibri_*), a plataforma de nível 1 adaptada (SM_LaunchPad_Colibri e o mastro) e a área de pouso
(SM_LandingPad), e exporta um FBX por peça em Intermediate/Art/.

    blender -b -P Tools/Art/build_colibri.py               # só os FBX
    blender -b -P Tools/Art/build_colibri.py -- --review   # FBX e Intermediate/Art/Imagens/revisao/foguetes/colibri/review_colibri_*.png (--shots=a,b escolhe)

A plataforma é a do gerador do nível 1; a SM_LaunchPad_N1 não muda. Medidas em colibri_params.py; regras em
docs/Arte/ContratoDeModelagem.md, seção Colibri.
"""

import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artlib  # noqa: E402
import build_carcara as C  # noqa: E402
import build_hangar as B  # noqa: E402
import build_rocket_parts as G  # noqa: E402
import colibri_params as P  # noqa: E402
import kestrel9_params as K  # noqa: E402
import launchpad_n1 as N1  # noqa: E402
import pad_props as PP  # noqa: E402
import props as PR  # noqa: E402
from build_kestrel9 import export, offset_inward  # noqa: E402
from build_support import hydrant  # noqa: E402
from build_teststand import pipe, span  # noqa: E402
from lab_props import solid_lathe  # noqa: E402

OUT = B.OUT
TAU = 2 * math.pi
SEG = 112
E = G.EDGE
PROBLEMS = []


# --- Casco cônico ---------------------------------------------------------------------------------------------------------------------------------------

def hull(part, name, bands, seams=()):
    """O cone de uma peça, entre os dois encaixes. `bands`: [(z0, z1, cor)], na altura da peça; `seams`: as emendas rebaixadas."""
    z = P.base(name)
    cuts = sorted({c for a, b, _ in bands for c in (a, b)} | {s + d for s in seams for d in (-0.006, 0.006)})
    for a, b in zip(cuts, cuts[1:]):
        m = (a + b) / 2
        slot = next(s for x, y, s in bands if x <= m <= y)
        if any(abs(m - s) < 0.004 for s in seams):
            part.lathe([(P.radius(z + a), a), (P.radius(z + m) - 0.006, m), (P.radius(z + b), b)], "Dark", SEG)
        else:
            part.lathe([(P.radius(z + a), a), (P.radius(z + b), b)], slot, SEG, panel=((int(m * 10)) % 5) / 5)


def joints(part, name, low=True, top=True, dome=0.1):
    z, H = P.base(name), P.PARTS[name]
    if low:
        C.at_r(part, P.radius(z), lambda: G.joint(part, 0.0, -1, dome))
    if top:
        C.at_r(part, P.radius(z + H), lambda: G.joint(part, H, 1, dome))


def conduit(part, name, z0, z1):
    """O conduíte, no lado −X, deitado no cone."""
    z = P.base(name)
    a, b = Vector((-P.radius(z + z0) - 0.012, 0, z0)), Vector((-P.radius(z + z1) - 0.012, 0, z1))
    part.beam(a, b, 0.11, "Livery2", height=0.05, up=(-1, 0, 0))
    n = max(1, round((z1 - z0) / 0.7))
    for k in range(n):
        p = a.lerp(b, (k + 0.5) / n)
        part.box((p.x - 0.004, 0, p.z), (0.056, 0.14, 0.035), "Metal")


def hatch(part, name, a, z, w, h):
    r = P.radius(P.base(name) + z)
    old = set(part.bm.verts)
    C.at_r(part, r, lambda: G.hatch(part, a, z, w * 0.6 / r, h))
    for v in part.bm.verts:                     # a tampa nasce num cilindro: aqui ela deita no cone
        if v not in old:
            q = P.radius(P.base(name) + v.co.z) / r
            v.co.x, v.co.y = v.co.x * q, v.co.y * q


def tail(part):
    H = P.PARTS["Tail"]
    joints(part, "Tail", low=False)
    hull(part, "Tail", [(0.0, 0.08, "Metal"), (0.08, 1.30, "GlossBlack"), (1.30, 1.42, "Accent"), (1.42, H - E, "Livery")], (0.45,))
    r = P.radius(0.0)
    part.lathe([(1.0, 0.0), (r, 0.0)], "Metal", SEG)
    part.lathe([(0.99, 0.22), (1.0, 0.0)], "Dark", SEG)
    part.lathe([(0.0, 0.20), (0.99, 0.22)], "Foil", SEG)
    for k in range(4):                          # o encaixe de cada perna: a caixa da dobradiça e a calha por onde ela deita
        t = math.radians(P.YAWS[k])
        c, s = math.cos(t), math.sin(t)
        q = P.radius(P.LEG_Z)
        for side in (-1, 1):
            o = Vector((-s, c, 0)) * side * 0.20
            part.box((q * c + o.x + 0.02 * c, q * s + o.y + 0.02 * s, P.LEG_Z), (0.16, 0.05, 0.22), "Metal", rotation_z=t)
        u = 0.28 / P.radius(1.1)
        for j in range(6):
            a0, a1 = t - u + 2 * u * j / 6, t - u + 2 * u * (j + 1) / 6
            za, zb = P.LEG_Z + 0.14, H - E
            part.quad([((P.radius(y) + 0.004) * math.cos(x), (P.radius(y) + 0.004) * math.sin(x), y) for x, y in ((a0, za), (a1, za), (a1, zb), (a0, zb))], "Dark", normal=(math.cos(t), math.sin(t), 0))
    for k in range(4):
        hatch(part, "Tail", TAU * k / 4 + (0.35 if k == 2 else 0.0), 0.90, 0.30, 0.34)
    part.box((-(P.radius(0.5) + 0.01), 0, 0.50), (0.10, 0.55, 0.34), "Metal")
    conduit(part, "Tail", 0.75, H)


def tank1(part):
    H = P.PARTS["Tank1"]
    joints(part, "Tank1")
    hull(part, "Tank1", [(E, 2.30, "Livery"), (2.30, 2.42, "Accent"), (2.42, 6.60, "GlossWhite"), (6.60, 6.72, "Accent"), (6.72, H - E, "GlossWhite")], (1.2, 3.5, 4.7, 5.9))
    for k in range(4):                          # o desenho das asas do beija-flor: três penas que sobem em volta do casco
        for j in range(3):
            a0 = TAU * k / 4 + math.radians(45)
            n = 28
            rows = []
            for i in range(n + 1):
                f = i / n
                z = 2.42 + (1.1 + 0.9 * j) * f
                w = 0.26 * (1 - f) ** 0.7 * (1 - 0.15 * j)
                mid = a0 + (0.20 * j - 0.20) + 0.55 * f ** 1.5
                q = P.radius(P.base("Tank1") + z) + 0.002 + 0.0006 * j
                rows.append([(q * math.cos(mid + w * u), q * math.sin(mid + w * u), z) for u in (x / 5 - 1 for x in range(11))])
            for lo, hi in zip(rows, rows[1:]):  # em tiras estreitas, para acompanhar a curva do casco
                for a, b, c, d in zip(lo, lo[1:], hi, hi[1:]):
                    pts = [a, b, d, c] if (Vector(c) - Vector(d)).length > 1e-4 else [a, b, c]
                    part.quad(pts, "Livery", normal=(a[0] + b[0], a[1] + b[1], 0))
    for a in P.YAWS:                            # a continuação da calha da perna
        t = math.radians(a)
        zt = P.LEG_Z + P.LEG_LENGTH + P.FOOT_R + 0.05 - P.base("Tank1")
        for j in range(6):
            q = lambda y: P.radius(P.base("Tank1") + y) + 0.006  # noqa: E731
            u0, u1 = -0.28 + 0.56 * j / 6, -0.28 + 0.56 * (j + 1) / 6
            part.quad([(q(y) * math.cos(t + x / q(y)), q(y) * math.sin(t + x / q(y)), y) for x, y in ((u0, E), (u1, E), (u1, zt), (u0, zt))], "Dark", normal=(math.cos(t), math.sin(t), 0))
    hatch(part, "Tank1", math.radians(15), 6.95, 0.18, 0.18)
    conduit(part, "Tank1", 0.0, H)


def top1(part):
    """O topo do 1º estágio: a saia que esconde o motor de cima, as bases das aletas e os jatos que o viram para voltar."""
    H = P.PARTS["Top1"]
    joints(part, "Top1", top=False)
    hull(part, "Top1", [(E, 0.14, "Accent"), (0.14, H - 0.05, "GlossBlack"), (H - 0.05, H, "Metal")], (0.95,))
    z = P.base("Top1")
    w = 0.022
    part.lathe([(P.radius(z + H), H), (P.radius(z + H) - w, H)], "Metal", SEG)
    part.lathe([(P.radius(z + H) - w, H), (P.radius(z) - w, 0.02)], "Dark", SEG)
    for a in P.YAWS:
        t = math.radians(a)
        r = P.radius(z + P.FIN_Z)
        part.box(((r + 0.004) * math.cos(t), (r + 0.004) * math.sin(t), P.FIN_Z), (0.05, 0.26, 0.26), "Metal", rotation_z=t)
    for k in range(4):
        t = TAU * k / 4 + (0.3 if k == 2 else 0.0)
        for dz in (0.0, 0.11):
            r = P.radius(z + 0.66 + dz)
            c, s = math.cos(t), math.sin(t)
            part.tube(((r - 0.01) * c, (r - 0.01) * s, 0.66 + dz), ((r + 0.014) * c, (r + 0.014) * s, 0.66 + dz), 0.036, "Metal", 20, caps=True)
            part.tube(((r + 0.012) * c, (r + 0.012) * s, 0.66 + dz), ((r + 0.016) * c, (r + 0.016) * s, 0.66 + dz), 0.024, "Dark", 16, caps=True)
    for k in range(4):                          # empurradores da separação
        t = TAU * (k + 0.5) / 4
        r = P.radius(z + H) - w - 0.03
        part.tube((r * math.cos(t), r * math.sin(t), H - 0.30), (r * math.cos(t), r * math.sin(t), H - 0.004), 0.018, "GlossSilver", 14, caps=True)
    conduit(part, "Top1", 0.0, H - 0.2)


def stage2(part):
    H = P.PARTS["Stage2"]
    r0 = P.radius(P.base("Stage2"))
    C.at_r(part, r0, lambda: G.joint(part, 0.0, -1))
    joints(part, "Stage2", low=False)
    hull(part, "Stage2", [(E, 0.34, "Dark"), (0.34, 2.10, "GlossWhite"), (2.10, 2.55, "Livery"), (2.55, 2.63, "Accent"), (2.63, H - E, "Dark")], (1.2,))
    zg, ri = P.ENGINE2[2], r0 * 0.905
    part.lathe([(ri, 0.22), (ri, 0.0)], "Dark", SEG)
    part.lathe([(0.0, 0.24), (ri, 0.22)], "Foil", SEG)
    part.lathe([(0.07, zg), (0.26, 0.225)], "Metal", 48)
    part.lathe([(0.0, zg), (0.07, zg)], "Metal", 40)
    for k in range(4):
        a = TAU * (k + 0.5) / 4
        part.lathe([(0.075 * math.cos(t), 0.125 + 0.075 * math.sin(t)) for t in (math.pi * (j / 14 - 0.5) for j in range(15))], "GlossSilver" if k % 2 else "Accent", 28, offset=(0.42 * math.cos(a), 0.42 * math.sin(a)))
    for k in range(5):
        hatch(part, "Stage2", TAU * (k + 0.5) / 5, 2.88, 0.22, 0.24)
    conduit(part, "Stage2", 0.0, H)


def fairing(half):
    H = P.PARTS["Fairing"]
    R = P.PROFILE[-1][1]
    part = artlib.Part(P.asset(f"Fairing_{half}"))
    t0, t1 = (0.0, math.pi) if half == "A" else (math.pi, TAU)
    z0, w = 0.40, 0.018
    curve = artlib.ogive(R, z0, H - z0, 0.06)
    outer = [(R, 0.0)] + curve
    inner = offset_inward(outer, w)
    inner[0] = (R - w, 0.0)
    part.lathe([(R, 0.0), (R, 0.035)], "Metal", SEG, t0, t1)
    part.lathe([(R, 0.035), (R, z0)], "GlossWhite", SEG, t0, t1)
    c1 = next(k for k, (_, z) in enumerate(curve) if z > z0 + (H - z0) * 0.45)
    part.lathe(curve[:c1 + 1], "GlossWhite", SEG, t0, t1)
    part.lathe(curve[c1:], "GlossBlack", SEG, t0, t1)     # o bico fino e preto
    part.lathe(inner[::-1], "Livery2", SEG, t0, t1)
    part.lathe([(R - w, 0.0), (R, 0.0)], "Metal", SEG, t0, t1)
    for theta, want in ((t0, -1.0), (t1, 1.0)):
        c, s = math.cos(theta), math.sin(theta)
        for k in range(len(outer) - 1):
            pts = []
            for q, z in (outer[k], outer[k + 1], inner[k + 1], inner[k]):
                x = Vector((q * c, q * s, z))
                if all((x - o).length > 1e-6 for o in pts):
                    pts.append(x)
            if len(pts) > 2:
                part.quad(pts, "Metal", normal=Vector((-s, c, 0)) * want)
    return part


# --- Motores, pernas e aletas ------------------------------------------------------------------------------------------------------------------------------

def aerospike(part):
    """O motor em anel: 16 câmaras viradas para dentro, em volta de um tampão de cobre. O jato escorre pelo tampão, que faz o papel do bocal e se
    ajusta sozinho à pressão do ar."""
    r, d, n, L = P.ENGINE
    part.lathe([(0.0, 0.0), (0.93, 0.0)], "Metal", 96)
    solid_lathe(part, [(0.93, 0.0), (0.93, -0.05), (0.60, -0.08)][::-1], "Metal", 96)
    z0, r0 = -0.34, r - d / 2 - 0.03
    part.lathe([(r0, z0), (r0 + 0.02, -0.08)], "Livery2", 96)
    plug = []
    for k in range(33):                         # o contorno do tampão: cai depressa e se estica, até o corte
        f = k / 32
        plug.append((0.20 + (r0 - 0.20) * (1 - f) ** 1.7, z0 + (-L - z0) * f))
    part.lathe(plug[::-1], "Nozzle", 96)
    part.lathe([(0.0, -L), (0.20, -L)][::-1], "Dark", 64)
    for k in range(48):                         # os canais que o resfriam
        a = TAU * (k + 0.5) / 48
        pts = [((q + 0.001) * math.cos(a), (q + 0.001) * math.sin(a), z) for q, z in plug[1:-1:3]]
        part.sweep(pts, [max(0.004, math.hypot(p[0], p[1]) * 0.020) for p in pts], "Nozzle", sides=5)
    tilt = math.radians(14)
    for k in range(n):
        a = TAU * k / n

        def chamber():
            re, rt = d / 2, d * 0.17
            prof = artlib.bell(rt, re, -0.16, -0.33, n=12)
            part.lathe([(q + 0.005, z) for q, z in prof][::-1], "Metal", 28)
            part.lathe(prof, "Nozzle", 28)
            part.lathe([(re, -0.33), (re + 0.005, -0.33)], "Metal", 28)
            part.lathe([(0.0, -0.16), (rt, -0.16)], "Dark", 16)
            part.lathe([(rt + 0.005, -0.16), (0.062, -0.12), (0.062, -0.03), (0.0, -0.02)], "Metal", 24)
            part.lathe([(0.066, -0.075), (0.072, -0.07), (0.072, -0.055), (0.066, -0.05)], "Accent" if k % 4 == 0 else "Dark", 24)
        part.transformed(Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((r - 0.005, 0, -0.03)) @ Matrix.Rotation(tilt * 0.5, 4, "Y"), chamber)
    for q, z, t, slot in ((r + 0.085, -0.075, 0.030, "GlossSilver"), (r - 0.085, -0.10, 0.024, "Accent")):      # os anéis que alimentam as câmaras
        part.sweep([(q * math.cos(TAU * k / 64), q * math.sin(TAU * k / 64), z) for k in range(65)], [t] * 65, slot, sides=12)


def engine2(part):
    G.use(G.P.SMALL)
    from types import SimpleNamespace
    e = SimpleNamespace(exit_d=P.ENGINE2[0], length=P.ENGINE2[1])
    src, _ = G.engine(SimpleNamespace(q=3, engine=e, vac=e, asset=lambda n: P.asset("Engine2")), True)
    return src


def leg(part):
    """Perna de pouso, em pé e dobrada: a casca branca por fora, a treliça por dentro, o amortecedor e o pé. O pivô é a dobradiça; ela sobe em +Z
    e gira para fora em torno do Y, até encostar o pé no chão."""
    L = P.LEG_LENGTH
    part.tube((0, -0.17, 0), (0, 0.17, 0), 0.055, "Metal", 24, caps=True)
    n = 12
    rows = []
    for k in range(n + 1):                      # a casca, curva e mais estreita na ponta
        f = k / n
        z, w, h = 0.02 + (L - 0.30) * f, 0.20 - 0.07 * f, 0.085 - 0.030 * f
        rows.append([(0.035 + h * math.sin(math.pi * j / 16) ** 0.7, -w * math.cos(math.pi * j / 16), z) for j in range(17)])
    n0 = len(part.bm.faces)
    part.grid(rows, "GlossWhite", smooth=True)
    part.bm.faces.ensure_lookup_table()
    for f in part.bm.faces[n0:]:
        f.normal_update()
        if f.normal.x < 0:
            f.normal_flip()
    part.quad(rows[0], "GlossWhite", normal=(0, 0, -1))
    part.quad(rows[-1], "GlossWhite", normal=(0, 0, 1))
    part.quad([rows[0][0], rows[0][-1], rows[-1][-1], rows[-1][0]], "Dark", normal=(-1, 0, 0))
    for a, b, slot in ((2, 3, "Accent"), (8, 10, "Livery")):     # faixas, 1 mm acima da casca
        band = [[(x + 0.002, y * 1.004, z) for x, y, z in r] for r in rows[a:b + 1]]
        n0 = len(part.bm.faces)
        part.grid(band, slot, smooth=True)
        part.bm.faces.ensure_lookup_table()
        for f in part.bm.faces[n0:]:
            f.normal_update()
            if f.normal.x < 0:
                f.normal_flip()
    for s in (-1, 1):                           # a treliça de dentro
        part.beam((0.012, s * 0.13, 0.05), (0.012, s * 0.07, L - 0.34), 0.030, "Metal", height=0.024)
    for k in range(8):
        z0, z1 = 0.10 + (L - 0.5) * k / 8, 0.10 + (L - 0.5) * (k + 1) / 8
        s = 1 if k % 2 else -1
        part.beam((0.010, s * (0.125 - 0.007 * k), z0), (0.010, -s * (0.118 - 0.007 * k), z1), 0.018, "Metal", height=0.014)
    part.tube((0.045, 0, L - 0.36), (0.045, 0, L - 0.08), 0.038, "GlossSilver", 20, caps=True)       # o amortecedor
    turn = Matrix.Translation((0.045, 0, L)) @ Matrix.Rotation(math.radians(180.0 - P.LEG_OPEN), 4, "Y")
    q = P.FOOT_R                                # o pé, já no ângulo em que encosta no chão

    def foot():
        solid_lathe(part, [(0.0, 0.45 * q), (q * 0.75, 0.45 * q), (q, 0.28 * q), (q, 0.12 * q), (q * 0.80, 0.0), (0.05, -0.04), (0.0, -0.04)][::-1], "Dark", 36)
        part.lathe([(q * 1.01, 0.15 * q), (q * 1.01, 0.25 * q)], "Accent", 36)
    part.transformed(turn, foot)


def fin(part):
    """Aleta de controle, que gira em volta do próprio eixo na descida. O pivô é o eixo dela no casco, e ela se estende em +X."""
    W, H = P.FIN
    part.tube((-0.02, 0, 0), (0.07, 0, 0), 0.06, "Metal", 24, caps=True)
    pts = [(0.06, -H * 0.45), (W, -H * 0.55), (W, H * 0.20), (0.06, H * 0.45)]
    for s in (-1, 1):
        part.quad([(x, s * 0.020, z) for x, z in pts], "GlossBlack", normal=(0, s, 0))
        part.quad([(x, s * 0.0215, z) for x, z in ((W - 0.07, -H * 0.53), (W, -H * 0.55), (W, H * 0.20), (W - 0.07, H * 0.24))], "Accent", normal=(0, s, 0))
    for (xa, za), (xb, zb) in zip(pts, pts[1:] + pts[:1]):
        part.quad([(xa, -0.020, za), (xa, 0.020, za), (xb, 0.020, zb), (xb, -0.020, zb)], "Metal", normal=((xa + xb) / 2 - W * 0.5, 0, (za + zb) / 2))


def make(name):
    if name.startswith("Fairing"):
        return fairing(name[-1])
    part = artlib.Part(P.asset(name))
    if name == "Engine2":
        part.bm.free()
        return engine2(None)
    {"Tail": tail, "Tank1": tank1, "Top1": top1, "Stage2": stage2, "Engine1": aerospike, "Leg": leg, "Fin": fin}[name](part)
    return part


# --- Plataforma e área de pouso ----------------------------------------------------------------------------------------------------------------------------------

def patched(build):
    """Roda uma função do gerador do nível 1 com as medidas do Colibri, e devolve as de antes."""
    ns, new = P.N1, {"clear": P.CLEAR, "jaws": P.JAWS, "mast_h": P.MAST_H, "mast_x": P.MAST_X, "hole": P.HOLE}
    old = {k: getattr(ns, k) for k in new}
    for k, v in new.items():
        setattr(ns, k, v)
    try:
        return build()
    finally:
        for k, v in old.items():
            setattr(ns, k, v)


def build_pad():
    return patched(lambda: N1.build(P.PAD, lambda part: N1.table(part, P.GRIP)))


def build_mast():
    """O mastro do nível 1, mais longe do foguete, com um colar na garra de cima, onde o cone é fino."""
    part = artlib.Part(P.MAST)
    patched(lambda: N1.mast(part, P.HOSES))
    zj = P.JAWS[1]
    ri = P.radius(zj + P.N1.hinge[2] - P.REST) + 0.075
    ro, h = P.CLEAR + 0.06, 0.16
    a0, a1 = math.radians(96), math.radians(264)
    part_ring = [([(ri + 0.03, -h), (ro, -h)], "Accent"), ([(ro, -h), (ro, h)], "Accent"), ([(ro, h), (ri + 0.03, h)], "Accent"), ([(ri + 0.03, h), (ri, h * 0.8)], "Dark"), ([(ri, h * 0.8), (ri, -h * 0.8)], "Dark"),
                 ([(ri, -h * 0.8), (ri + 0.03, -h)], "Dark")]

    def collar():
        for prof, slot in part_ring:
            part.lathe(prof, slot, SEG, a0, a1)
        for t, w in ((a0, 1), (a1, -1)):
            c, s = math.cos(t), math.sin(t)
            part.quad([(r * c, r * s, z) for r, z in ((ri, -h * 0.8), (ro, -h), (ro, h), (ri, h * 0.8))], "Accent", normal=(s * w, -c * w, 0))
    part.transformed(Matrix.Translation((-P.N1.hinge[0], 0, zj)), collar)
    return part


def landing_pad():
    """A área de pouso: a laje, o alvo com a marca do beija-flor, as luzes do círculo, os canhões de água e espuma e os postes."""
    part = artlib.Part(P.LANDING)
    h, r, z = P.LAND_HALF, P.LAND_R, P.LAND_Z
    B.slab(part, (-h, h, -h, h), "pouso")

    def disc(r0, r1, slot, lift, t0=0.0, t1=TAU, panel=0.0):
        part.lathe([(r1, z + lift), (r0, z + lift)], slot, 144, t0, t1, panel=panel)
    disc(0.0, r, "Dark", 0.006, panel=0.4)      # o piso que aguenta o jato
    for a, b, slot in ((r - 0.9, r - 0.3, "GlossWhite"), (10.4, 11.2, "Accent"), (6.2, 7.0, "Livery")):
        disc(a, b, slot, 0.012)
    disc(0.0, 5.0, "GlossWhite", 0.012)
    for k in range(4):                          # a cruz, interrompida no meio
        t = math.radians(90 * k)
        for x0, x1 in ((7.4, 10.0), (11.6, 14.7)):
            c, s = math.cos(t), math.sin(t)
            q = [(x0, -0.28), (x1, -0.28), (x1, 0.28), (x0, 0.28)]
            part.quad([(x * c - y * s, x * s + y * c, z + 0.013) for x, y in q], "GlossWhite", normal=(0, 0, 1))
    # o beija-flor, visto de lado: corpo, cabeça, bico, asa e cauda, em polígonos convexos
    bird = (([(-1.9, -0.9), (-0.9, -1.0), (0.9, 0.2), (1.5, 1.2), (0.7, 1.5), (-0.5, 0.6)], "Livery"), ([(0.8, 1.0), (1.5, 0.9), (2.0, 1.3), (1.9, 1.8), (1.3, 2.0), (0.8, 1.6)], "Livery"),
            ([(1.95, 1.35), (4.3, 1.95), (1.95, 1.60)], "Dark"), ([(-0.4, 0.5), (0.6, 1.0), (-0.3, 3.9), (-1.0, 3.6), (-0.9, 1.8)], "Accent"), ([(-0.8, 0.3), (-0.3, 0.6), (-1.1, 2.7), (-2.0, 3.0), (-1.9, 1.9)], "Livery"),
            ([(-1.8, -0.9), (-1.2, -1.05), (-2.7, -3.1), (-3.2, -2.8)], "Livery"), ([(-1.4, -1.0), (-0.95, -1.0), (-1.7, -3.4), (-2.2, -3.3)], "Accent"))
    for k, (pts, slot) in enumerate(bird):
        part.quad([(-y, -x, z + 0.018 + 0.002 * k) for x, y in pts], slot, normal=(0, 0, 1))        # de pé para quem olha de +X
    part.lathe([(0.11, z + 0.036), (0.0, z + 0.036)], "GlossWhite", 20, offset=(-1.62, -1.58))       # o olho
    for k in range(36):                         # luzes embutidas no contorno
        a = TAU * k / 36
        x, y = (r + 0.45) * math.cos(a), (r + 0.45) * math.sin(a)
        solid_lathe(part, [(0.20, z), (0.18, z + 0.05), (0.12, z + 0.05)], "Metal", 20, (x, y))
        part.lathe([(0.12, z + 0.05), (0.06, z + 0.075), (0.0, z + 0.08)], "LightPanel" if k % 3 else "Lamp", 20, offset=(x, y))
    for k in range(4):                          # canhões de água e espuma, nos cantos
        t = math.radians(45 + 90 * k)
        x, y = 20.2 * math.cos(t), 20.2 * math.sin(t)

        def monitor():
            solid_lathe(part, [(0.75, 0.0), (0.75, 0.25), (0.35, 0.25), (0.22, 0.45), (0.22, 1.5), (0.34, 1.52), (0.34, 1.75), (0.0, 1.8)], "GlossRed", 28)
            part.tube((-0.1, 0, 1.95), (-1.9, 0, 2.7), 0.12, "GlossRed", 20, caps=True)
            part.tube((-1.85, 0, 2.68), (-2.1, 0, 2.785), 0.17, "Metal", 20, caps=True)
            part.tube((-0.15, 0, 1.6), (-0.15, 0, 2.0), 0.16, "Metal", 20, caps=True)
            for s in (-1, 1):
                part.tube((0.0, s * 0.3, 1.2), (0.0, s * 0.62, 1.2), 0.03, "Metal", 10, caps=True)
            part.tube((0.0, 0.62, 1.2), (0.0, 0.66, 1.2), 0.16, "Accent", 20, caps=True)
        PR.put(part, x, y, z, 45 + 90 * k, monitor)
        PP.flood_mast(part, 21.8 * math.copysign(1, math.cos(t)), 21.8 * math.copysign(1, math.sin(t)), 15.0, (0.0, 0.0, 1.0), 2, 3)
    pipe(part, [(22.6, -18.5, z + 0.35), (22.6, 18.5, z + 0.35)], 0.16, "GlossRed")
    for y in (-15, -5, 5, 15):
        part.box((22.6, y, z + 0.1), (0.5, 0.4, 0.22), "Concrete")
    for x, y in ((-22.4, 8.0), (-22.4, -8.0)):
        hydrant(part, x, y)

    def bunker():                               # o abrigo das câmeras e dos instrumentos, com a frente para o alvo
        PR.rounded(part, 0, 0, 1.5, 2.6, 0.25, 0.0, 2.5, "Concrete", bevel=0.15)
        span(part, 1.49, 1.53, -2.0, 2.0, 1.35, 1.95, "Glass")
        span(part, 1.50, 1.56, -2.1, 2.1, 1.28, 1.35, "Accent")
        PR.rounded(part, -0.2, 0, 0.9, 1.6, 0.1, 2.5, 2.75, "Livery2", bevel=0.05)
        for y in (-1.2, 1.2):
            part.tube((0.6, y, 2.45), (0.6, y, 3.1), 0.05, "Metal", 12)
            part.box((0.75, y, 3.2), (0.55, 0.26, 0.26), "Body")
            part.tube((1.02, y, 3.2), (1.05, y, 3.2), 0.10, "Glass", 20, caps=True)
        part.lathe([(0.05, 2.7), (0.03, 5.4)], "Metal", 12, offset=(-0.8, 0.0))
        span(part, -1.56, -1.5, -0.5, 0.5, 0.0, 2.05, "Livery")
    PR.put(part, -21.6, 0.0, z, 0, bunker)

    def windsock():
        part.lathe([(0.16, 0.0), (0.08, 0.10), (0.06, P.LAND_TOP - z - 12.0)], "GlossWhite", 14)
        top = P.LAND_TOP - z - 12.2
        n = 5
        for k in range(n):
            x0, x1 = 0.12 + 0.5 * k, 0.12 + 0.5 * (k + 1)
            rr = lambda x: 0.30 - 0.055 * x  # noqa: E731
            m = Matrix.Translation((0, 0, top)) @ Matrix.Rotation(math.radians(98), 4, "Y")
            part.transformed(m, lambda: (part.lathe([(rr(x0), x0), (rr(x1), x1)], "Accent" if k % 2 == 0 else "GlossWhite", 24), part.lathe([(rr(x1) - 0.004, x1), (rr(x0) - 0.004, x0)], "Accent" if k % 2 == 0 else "GlossWhite", 24)))
    PR.put(part, 19.5, 0.0, z, 60, windsock)
    solid_lathe(part, [(0.05, z), (0.04, P.LAND_TOP - 0.30), (0.0, P.LAND_TOP - 0.30)], "Metal", 14, (-20.6, 4.2))        # o mastro do vento e do raio
    part.tube((-20.6, 4.2, P.LAND_TOP - 0.32), (-20.6, 4.2, P.LAND_TOP), 0.015, "Metal", 8, caps=True)
    part.box((-20.6, 4.2, z + 0.12), (0.8, 0.8, 0.24), "Concrete")
    return part


# --- Conferências ------------------------------------------------------------------------------------------------------------------------------------------------------

def transforms(only=None, open_=None):
    """[(peça, matriz)] com o encaixe de baixo em z = REST. `only`: "stage1" para o estágio que volta; `open_`: o ângulo das pernas."""
    Tr, Rz = Matrix.Translation, lambda a: Matrix.Rotation(math.radians(a), 4, "Z")
    deg = P.LEG_FOLD if open_ is None else open_
    out = []
    for name, z in P.stack_z()[0]:
        if only and name not in P.RETURNS:
            continue
        at = Tr((0, 0, P.REST + z))
        out += [(n, at) for n in (("Fairing_A", "Fairing_B") if name == "Fairing" else (name,))]
        for sock, (p, yaw) in P.sockets(name).items():
            m = at @ Tr(p) @ Rz(yaw)
            if sock == "Engine_00":
                out.append(("Engine1" if name == "Tail" else "Engine2", m))
            elif sock.startswith("Fin_"):
                out.append(("Fin", m))
            elif sock.startswith("Leg_"):
                out.append(("Leg", m @ Matrix.Rotation(math.radians(deg if open_ is not None else -deg), 4, "Y")))
    return out


def check_part(name, part):
    vs = [v.co for v in part.bm.verts]
    lo, hi = min(v.z for v in vs), max(v.z for v in vs)
    key = name.split("_")[0]
    if key in P.PARTS:
        z = P.base(key)
        out = [v for v in vs if math.hypot(v.x, v.y) > (P.radius(z + v.z) if key != "Fairing" else P.PROFILE[-1][1]) + P.PROTRUSION + (0.05 if key == "Tail" else 0.0)]
        ok = abs(lo) < 2e-3 and abs(hi - P.PARTS[key]) < 2e-3 and not out
    elif key in ("Engine1", "Engine2"):
        length = P.ENGINE[3] if key == "Engine1" else P.ENGINE2[1]
        ok = abs(lo + length) < 4e-3 and hi < 0.02
    else:
        ok = True
    if not ok:
        PROBLEMS.append(f"{part.name}: z de {lo:.3f} a {hi:.3f}")


def merged(items, parts):
    full = artlib.Part("montado")
    for name, m in items:
        C.copy(full, parts[name], m)
    bm = PP.triangulated(full.bm)
    full.bm.free()
    return bm


def hits(bm, tree, other, skip=lambda q: False):
    bm.faces.ensure_lookup_table()
    out = []
    for i, j in BVHTree.FromBMesh(bm).overlap(tree):
        out += [q for q in (*PP.crossings(bm.faces[i], other.faces[j]), *PP.crossings(other.faces[j], bm.faces[i])) if not skip(q)]
    return [tuple(round(c, 2) for c in q) for q in out[:4]]


def check_all(parts, pad, mast, land):
    """Na plataforma, com o mastro deitando; as pernas no curso inteiro; e o 1º estágio pousado, com os quatro pés no chão."""
    Tr = Matrix.Translation
    rocket = merged(transforms(), parts)
    tree = BVHTree.FromBMesh(rocket)
    still = PP.triangulated(pad.bm)
    bad = hits(still, tree, rocket, lambda q: abs(q.z - P.REST) < 0.02)
    if bad:
        PROBLEMS.append(f"a plataforma entra no foguete em {bad}")
    base = PP.triangulated(mast.bm)
    for deg in (0, -1, -2, -4, -7, -12, -20, -40, -70):
        m = base.copy()
        m.transform(Tr(P.N1.hinge) @ Matrix.Rotation(math.radians(deg), 4, "Y"))
        bad = hits(m, tree, rocket)
        m.free()
        if bad:
            PROBLEMS.append(f"o mastro bate no foguete a {deg}°, em {bad}")
            break
    body = merged([x for x in transforms("stage1") if x[0] != "Leg"], parts)
    btree = BVHTree.FromBMesh(body)
    hinge = Vector(P.sockets("Tail")["Leg_1"][0]) + Vector((0, 0, P.REST))
    for deg in (-P.LEG_FOLD, 10, 30, 60, 90, 110, P.LEG_OPEN):
        m = merged([x for x in transforms("stage1", deg) if x[0] == "Leg"][:1], parts)
        bad = hits(m, btree, body, lambda q: (q - hinge).length < 0.30)
        if bad:
            PROBLEMS.append(f"a perna bate no casco a {deg:g}°, em {bad}")
        m.free()
    legs = merged([x for x in transforms("stage1", P.LEG_OPEN) if x[0] == "Leg"], parts)
    low = min(v.co.z for v in legs.verts) - P.REST
    plug = min(v.co.z for v in body.verts) - P.REST
    wide = 2 * max(math.hypot(v.co.x, v.co.y) for v in legs.verts)
    print(f"Colibri: pernas abertas com {wide:.1f} m de largura; sola a {low:.3f} m do encaixe, e o motor a {plug - low:.2f} m do chão")
    if plug - low < 0.15:
        PROBLEMS.append("o motor encosta no chão no pouso")
    for b in (rocket, still, base, body, legs):
        b.free()
    PP.sweep_check("mastro do Colibri", pad, mast, P.N1.hinge, "Y", list(range(0, -90, -10)) + [-89.5], 0.75)
    vs = [v.co for v in land.bm.verts]
    if abs(max(v.z for v in vs) - P.LAND_TOP) > 0.02:
        PROBLEMS.append(f"{P.LANDING}: {max(v.z for v in vs):.2f} m de altura, esperado {P.LAND_TOP}")
    return low


# --- Revisão -----------------------------------------------------------------------------------------------------------------------------------------------------------

def show(objs, items, base=Matrix()):
    flip = Matrix.Diagonal((1, -1, 1, 1)) if K.FBX_MIRROR_Y else Matrix()
    out = []
    for name, m in items:
        o = bpy.data.objects.new("Vista_" + name, objs[name if name.startswith("SM_") else P.asset(name)].data)
        o.matrix_world = flip @ base @ m @ flip
        bpy.context.scene.collection.objects.link(o)
        out.append(o)
    return out


def explode(objs):
    order = {n: k for k, n in enumerate(P.STACK)}
    lie = Matrix.Translation((0, 0, 2.6)) @ Matrix.Rotation(math.radians(-90), 4, "X")
    items, k = [], 0
    for name, m in transforms():
        k = order.get(name.split("_")[0], k)
        d = Vector((0, 0, 1.1 * k))
        if name.startswith("Engine"):
            d.z -= 1.1 if name == "Engine1" else 0.05
        if name in ("Leg", "Fin"):
            d += Vector((m.translation.x, m.translation.y, 0)).normalized() * 0.8
        if name.startswith("Fairing"):
            d.y += 0.5 if name.endswith("A") else -0.5
        items.append((name, lie @ Matrix.Translation(d) @ m))
    return show(objs, items)


def review(objs, low):
    shoot = G.big_scene(objs)
    Tr = Matrix.Translation
    down = Tr((0, 0, P.LAND_Z + 0.02 - low - P.REST))
    sets = {"plataforma": show(objs, transforms()) + [objs[P.PAD]] + show(objs, [(P.MAST, Tr(P.N1.hinge))]), "pouso": show(objs, transforms("stage1", P.LEG_OPEN), down) + [objs[P.LANDING]],
            "foguete": show(objs, transforms(), Tr((0, 3.4, 0))) + show(objs, transforms("stage1", P.LEG_OPEN), Tr((0, -4.4, -low - P.REST))), "explodido": explode(objs)}
    sets["descida"] = show(objs, transforms("stage1", 95.0), Tr((0, 0, 14.0)) @ down) + [objs[P.LANDING]]
    sets["cima"] = [objs[P.LANDING]]            # vazia, para ver a marca
    for g in sets.values():
        for o in g:
            o.hide_render = True
    only = next((a.split("=")[1].split(",") for a in sys.argv if a.startswith("--shots=")), [])
    shots = [("plataforma", (25.0, -6.5, 7.0), (-1.5, 0.0, 8.4), 28, 0.1), ("foguete", (26.0, -6.0, 4.0), (0.0, 0.0, 8.0), 30), ("pouso", (36.0, -22.0, 13.0), (-1.0, 0.0, 4.2), 30), ("pernas", (8.2, -5.6, 2.0), (0.0, 0.0, 2.5), 26, 0.2),
             ("motor", (3.0, -7.2, 0.6), (0.0, -4.4, 1.6), 24, 0.4), ("cima", (9.0, 0.0, 34.0), (0.0, 0.0, 0.0), 36), ("mesa", (5.2, -5.4, 3.8), (0.0, 0.0, 2.4), 26, 0.2), ("explodido", (21.0, 9.0, 6.0), (0.0, 10.6, 2.2), 27), ("descida", (40.0, -20.0, 6.0), (0.0, 0.0, 13.0), 28)]
    use = {"pernas": "pouso", "motor": "foguete", "mesa": "plataforma"}
    ground = bpy.data.objects["Ground"]
    for name, *view in shots:
        if only and name not in only:
            continue
        group = sets[use.get(name, name)]
        ground.location.z = -6.0 if objs[P.PAD] in group else -2.0 if objs[P.LANDING] in group else 0.0
        for o in group:
            o.hide_render = False
        shoot(OUT / f"review_colibri_{name}.png", *view)
        for o in group:
            o.hide_render = True


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    artlib.reset_scene()
    OUT.mkdir(parents=True, exist_ok=True)
    G.use(G.P.SMALL)
    objs = {}

    def done(name, part, socks=()):
        obj = part.build(mirror_y=K.FBX_MIRROR_Y)
        for s, (p, yaw) in dict(socks).items():
            artlib.socket(obj, s, p, K.FBX_MIRROR_Y, math.radians(yaw))
        objs[name] = obj
        print(f"{name:28s} tri={artlib.triangle_count(obj):7d}  slots={[m.name for m in obj.data.materials]}")
        if "--no-export" not in args:
            export(obj)
        for c in obj.children:
            c.name = f"{name}:{c.name}"
    parts = {n: make(n) for n in P.PIECES}
    for n, part in parts.items():
        check_part(n, part)
    pad, mast, land = build_pad(), build_mast(), landing_pad()
    low = check_all(parts, pad, mast, land)
    for n, part in parts.items():
        done(P.asset(n), part, P.sockets(n.split("_")[0] if n.startswith("Fairing") else n))
    done(P.PAD, pad, {k: (p, 0.0) for k, p in P.N1.sockets.items()})
    done(P.MAST, mast)
    done(P.LANDING, land, {"Touchdown": ((0.0, 0.0, P.LAND_Z), 0.0)})
    if PROBLEMS:
        raise SystemExit("Colibri fora das medidas:\n  " + "\n  ".join(PROBLEMS))
    if "--review" in args:
        review(objs, low)


if __name__ == "__main__":
    main()
