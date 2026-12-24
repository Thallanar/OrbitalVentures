"""Gera as peças do Albatroz (SM_Albatroz_*) e a plataforma de nível 3 adaptada para ele (SM_LaunchPad_Albatroz, com os braços, o carro e os
braços de captura), e exporta um FBX por peça em Intermediate/Art/.

    blender -b -P Tools/Art/build_albatroz.py               # só os FBX
    blender -b -P Tools/Art/build_albatroz.py -- --review   # FBX e Intermediate/Art/Imagens/revisao/foguetes/albatroz/review_albatroz_*.png (--shots=a,b escolhe)

A plataforma é a do gerador do nível 3, com a mesa para um casco de 7 m e os trilhos na torre; a SM_LaunchPad_N3 não muda. Medidas em
albatroz_params.py; regras em docs/Arte/ContratoDeModelagem.md, seção Albatroz.
"""

import math
import sys
from pathlib import Path
from types import SimpleNamespace

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import albatroz_params as P  # noqa: E402
import albatroz_ship as AS  # noqa: E402
import artlib  # noqa: E402
import build_carcara as C  # noqa: E402
import build_hangar as B  # noqa: E402
import build_rocket_parts as G  # noqa: E402
import build_tucano as T  # noqa: E402
import encaixe  # noqa: E402
import kestrel9_params as K  # noqa: E402
import launchpad_n3 as N3  # noqa: E402
import pad_props as PP  # noqa: E402
import rocket_props as D  # noqa: E402
import ship_props as X  # noqa: E402
from build_kestrel9 import export  # noqa: E402
from build_teststand import rail, span  # noqa: E402

OUT = B.OUT
TAU = 2 * math.pi
SEG = 144
R = P.R
HOT = math.radians(82)          # meia abertura do escudo térmico, em volta de +X
PROBLEMS = []


# --- Casco de aço e escudo -------------------------------------------------------------------------------------------------------------------

def steel(part, z0, z1, rows=(), seed="aco"):
    """Anéis de aço polido de 1,83 m, com o cordão de solda entre eles. `rows`: faixas [(z0, z1, cor)]."""
    rng = B.seeded(f"{seed}{z0}{z1}")
    n = max(1, round((z1 - z0) / 1.83))
    welds = [z0 + (z1 - z0) * k / n for k in range(1, n)]
    cuts = sorted({z0, z1} | set(welds) | {c for a, b, _ in rows for c in (a, b)})
    for a, b in zip(cuts, cuts[1:]):
        m = (a + b) / 2
        part.lathe([(R, a), (R, b)], next((s for x, y, s in rows if x < m < y), "GlossSilver"), SEG, panel=rng.random())
    for z in welds:
        part.lathe([(R, z - 0.022), (R + 0.006, z - 0.010), (R + 0.006, z + 0.010), (R, z + 0.022)], "Metal", SEG)
    for a, b in zip([z0] + welds, welds + [z1]):        # a solda vertical de cada anel, em posições alternadas
        t = rng.uniform(0, TAU)
        part.box(((R + 0.001) * math.cos(t), (R + 0.001) * math.sin(t), (a + b) / 2), (0.008, 0.03, b - a - 0.05), "Metal", rotation_z=t)


def tiles(part, radius, z0, z1, a=0.33, skip=lambda t, z: False):
    """As telhas hexagonais do escudo, sobre a manta escura, no lado +X. `radius(z)`: o raio do casco;
    `skip(ângulo, z)`: onde há outra peça no lugar."""
    m = 24
    zs = [z0 + (z1 - z0) * k / m for k in range(m + 1)]
    part.lathe([(radius(z) + 0.012, z) for z in zs], "Dark", SEG, -HOT, HOT)
    w, dz = math.sqrt(3) * a, 1.5 * a
    n = int((z1 - z0 - 2 * a) / dz)
    rng = B.seeded(f"telhas{z0}{z1}")
    for j in range(n + 1):
        z = z0 + a + (z1 - z0 - 2 * a) * j / max(1, n)
        r = radius(z) + 0.035
        if r < 1.1:
            break
        k = int(2 * HOT * r / w)
        for i in range(k):
            t = -HOT + 2 * HOT * (i + 0.5 + 0.25 * (1 if j % 2 else -1)) / k
            if skip(t, z):
                continue
            pts, low = [], []
            for q in range(6):
                f = TAU * (q + 0.5) / 6
                zz = z + a * 0.93 * math.sin(f)
                rr = radius(zz) + 0.035
                th = max(-HOT + 0.02, min(HOT - 0.02, t + w / math.sqrt(3) * 0.93 * math.cos(f) / r))       # as da borda são cortadas retas: as pontas furavam o friso
                pts.append((rr * math.cos(th), rr * math.sin(th), zz))
                low.append(((rr - 0.026) * math.cos(th), (rr - 0.026) * math.sin(th), zz))
            X.tile(part, pts, low, (math.cos(t), math.sin(t), 0), rng.random())


def blanket(part, *spans):
    """A manta escura sobre as cintas de metal dos encaixes, para o escudo não ter falha entre duas peças."""
    for z0, z1 in spans:
        part.lathe([(R + 0.012, z0), (R + 0.034, z0 + 0.012), (R + 0.034, z1 - 0.012), (R + 0.012, z1)], "Dark", SEG, -HOT, HOT)


CONDUIT = math.pi + 0.21        # o conduíte, ao lado de −X, fora do caminho dos braços


def hull(z):
    return R


def conduit(part, z0, z1, start=False, end=False):
    D.raceway(part, hull, CONDUIT, z0, z1, 0.45, P.PROTRUSION - 0.045, "Livery2", 1.9, start, end)


def port(part, z, w=1.5, h=1.5):
    """A placa onde encosta um braço da torre, em −X: um engate de metano e um de oxigênio, e os conectores."""
    D.umbilical(part, hull, math.pi, z, w - 0.07, h - 0.07, [(-0.30, 0.22, 0.17, "Livery"), (0.30, 0.22, 0.17, "Accent")],
                [(y, -0.32, 0.05) for y in (-0.36, -0.12, 0.12, 0.36)], face=0.05)


def clear_of(a, spots, gap):
    """O ângulo `a` está a mais de `gap` metros, no casco, de todos os ângulos (graus) de `spots`?"""
    return all(abs(math.remainder(a - math.radians(d), TAU)) * R > gap for d in spots)


def belt(part, z0, z1, n=96, avoid=()):
    """Um cinturão de reforços em volta de uma junta: perfis curtos, com um rebite em cada ponta."""
    pts = []
    for k in range(n):
        a = TAU * (k + 0.5) / n
        if abs(math.remainder(a - CONDUIT, TAU)) * R < 0.34 or not clear_of(a, avoid, 0.40):
            continue
        up = (math.cos(a), math.sin(a), 0)
        part.beam(D.polar(R + 0.010, a, z0), D.polar(R + 0.010, a, z1), 0.055, "GlossSilver", height=0.036, up=up)
        pts += [(D.polar(R + 0.028, a, z), up) for z in (z0 + 0.06, (z0 + z1) / 2, z1 - 0.06)]
    D.studs(part, pts, "Metal", 0.012, 0.007)


def studs(part, *zs, n=240):
    for z in zs:
        D.stud_ring(part, hull, z, n, 0.012, 0.007, "Metal", skip=lambda a: abs(math.remainder(a - CONDUIT, TAU)) * R < 0.32)


def pins(part, z):
    """Os pinos de captura: a chapa de reforço e o pino, que apoia no trilho do braço."""
    for s in (-1, 1):
        part.box((0, s * (R + 0.01), z), (1.5, 0.07, 1.3), "Metal")
        for x in (-0.6, 0.6):
            for dz in (-0.33, 0.0, 0.33):
                part.tube((x, s * (R + 0.03), z + dz), (x, s * (R + 0.075), z + dz), 0.05, "Dark", 6, caps=True, smooth=False)
        for q in range(8):                      # as nervuras que passam a força do pino para a chapa
            f = TAU * (q + 0.5) / 8
            c, w = math.cos(f), math.sin(f)
            part.beam((0.24 * c, s * (R + 0.055), z + 0.24 * w), (0.50 * c, s * (R + 0.048), z + 0.50 * w), 0.05, "Metal", height=0.05, up=(0, 1, 0))
        part.tube((0, s * (R - 0.05), z), (0, s * (R + P.PIN_REACH), z), 0.16, "GlossSilver", 32, caps=True)
        part.tube((0, s * (R + 0.04), z), (0, s * (R + 0.095), z), 0.26, "Metal", 32, caps=True)
        part.tube((0, s * (R + P.PIN_REACH - 0.07), z), (0, s * (R + P.PIN_REACH - 0.02), z), 0.166, "Accent", 32, caps=True)


# --- 1º estágio -----------------------------------------------------------------------------------------------------------------------------------

def rims(part, spots, height):
    """O aro em volta de cada motor da nave, no fundo, largo para as bombas dele. `spots`: [(x, y, é de vácuo)]; `height(raio)`: a altura do fundo, que é
    um cone raso. Antes havia uma gola de manta estreita, que as bombas furavam."""
    for x, y, vac in spots:
        z, r = height(math.hypot(x, y)), 1.02 if vac else 0.56
        part.lathe([(r, z + 0.05), (r, z - 0.035), (r + 0.07, z - 0.035), (r + 0.07, z + 0.05)][::-1], "Metal", 64, offset=(x, y), smooth=False)
        D.studs(part, [((x + (r + 0.035) * math.cos(q), y + (r + 0.035) * math.sin(q), z - 0.035), (0, 0, -1)) for q in (TAU * k / 20 for k in range(20))], "Dark", 0.013, 0.009)


def booster_tail(part, H):
    steel(part, 0.25, H - T.ends_edge(R), [(0.25, 0.60, "Metal")])
    T.lay(part, R, H, lambda k: G.joint(part, 0.0, 1, 0.1))
    ri = R - 0.30
    part.lathe([(ri, 0.0), (R, 0.0)], "Metal", SEG)
    part.lathe([(R, 0.0), (R, 0.25)], "Metal", SEG)
    part.lathe([(ri, P.PLATE_Z), (ri, 0.0)], "Dark", SEG)
    D.engine_plate(part, P.booster_spots(), ri, P.PLATE_Z, P.BOOSTER_GIMBAL, P.WELL_R, (0.27, 0.35, 0.014), [(TAU * (k + 0.5) / 12, 1.80, ri - 0.03) for k in range(12)], SEG)
    doors = [46.0 * s + 180.0 * q for q in (0, 1) for s in (-1, 1)] + [90.0, 270.0, 0.0]
    for k in range(60):                         # as longarinas da saia, interrompidas nas garras, nas portas e na placa da torre
        a = TAU * (k + 0.5) / 60
        if not clear_of(a, (180.0,), 0.86) or abs(math.remainder(a - CONDUIT, TAU)) * R < 0.36:
            continue
        lo = 0.65 if clear_of(a, P.CLAMPS, 0.30) else 1.20
        for z0, z1 in ((lo, 3.75),) if clear_of(a, doors, 0.46) else ((lo, 1.76), (2.94, 3.75)):
            part.box(((R + 0.015) * math.cos(a), (R + 0.015) * math.sin(a), (z0 + z1) / 2), (0.05, 0.07, z1 - z0), "GlossSilver", rotation_z=a)
            n = max(2, round((z1 - z0) / 0.29))
            D.studs(part, [(D.polar(R + 0.040, a, z0 + 0.06 + (z1 - z0 - 0.12) * j / (n - 1)), (math.cos(a), math.sin(a), 0)) for j in range(n)], "Metal", 0.012, 0.006)
    for deg in P.CLAMPS:
        D.holddown(part, hull, math.radians(deg), 0.05, 1.05, 0.46, 0.110)
    for deg in doors:
        D.door(part, hull, math.radians(deg), 2.35, 0.62, 0.95, "GlossSilver", "Dark", 0.07)
    # onde chegam as mangueiras do mastro da cauda: cada engate de frente para a sua
    D.umbilical(part, hull, math.pi, 2.2, 1.36, 2.3, [(0.36, 0.80, 0.19, "Accent"), (-0.36, 0.80, 0.19, "Livery"), (0.36, -0.50, 0.105, "Accent"), (-0.36, -0.50, 0.105, "Livery"), (0.0, -0.70, 0.085, "Accent")],
                [(y, 0.15, 0.05) for y in (-0.36, -0.18, 0.0, 0.18, 0.36)], face=0.05)
    studs(part, 0.32, 0.50, H - 0.42, H - 0.55)
    conduit(part, 3.45, H, start=True)          # nasce acima da placa das mangueiras


def tank_kit(part, name, H):
    """O que os dois tanques têm em comum: as juntas reforçadas, os respiros, as válvulas de alívio e as tampas de inspeção."""
    vents = P.VENTS[name]
    for deg, z in vents:
        D.vent(part, hull, math.radians(deg), z, "GlossSilver")
    for deg, z in vents:
        D.relief(part, hull, math.radians(deg + (12 if deg > 180 else -12)), z)
    for deg in (150.0, 330.0):
        D.manhole(part, hull, math.radians(deg), 2.9)
        D.manhole(part, hull, math.radians(deg), H - 3.4)
    belt(part, 0.45, 1.55)
    studs(part, 0.33, 1.68, H - 0.33, H - 0.46)


def booster_lower(part, H):
    e = T.ends(part, R, H)
    steel(part, e, H - e, seed="b1")
    tank_kit(part, "BoosterLower", H)
    for deg in (60.0, 300.0):
        D.camera(part, hull, math.radians(deg), 3.4, "GlossSilver")
    conduit(part, 0.0, H)


def booster_upper(part, H):
    e = T.ends(part, R, H)
    steel(part, e, H - e, [(H - 9.0, H - 4.0, "Livery"), (H - 9.5, H - 9.0, "Accent")], seed="b2")
    tank_kit(part, "BoosterUpper", H)
    for deg in (30.0, 210.0):
        D.blade(part, hull, math.radians(deg), 12.0, 0.26, 0.10)
    conduit(part, 0.0, H)


def booster_top(part, H):
    e = T.ends(part, R, H, top=0.1)
    steel(part, e, H - e, seed="b3")
    pins(part, P.PIN_Z["BoosterTop"])
    for a in (45, 135, 225, 315):               # o eixo de cada grade, com o motor que a gira
        t = math.radians(a)
        c, s = math.cos(t), math.sin(t)
        D.pad(part, hull, t, P.FIN_Z, 1.45, 1.30, 0.020, "Metal", 0.10)
        D.edge_screws(part, hull, t, P.FIN_Z, 1.45, 1.30, 0.020, 0.16, 0.016, "Dark", 0.05)
        part.box((R * c, R * s, P.FIN_Z), (0.16, 1.1, 0.70), "Metal", rotation_z=t)
        for q in (-1, 1):
            D.camera(part, hull, t + q * 0.33, P.FIN_Z + 0.2, "GlossSilver")
    for deg, z in P.JETS["BoosterTop"]:
        D.rcs(part, hull, math.radians(deg), z, "GlossSilver")
    D.hatch(part, hull, math.radians(168.5), 3.2, 0.80, 1.25, "GlossSilver")
    for deg in (0.0, 18.0, 342.0, 74.0, 286.0):
        D.door(part, hull, math.radians(deg), 4.1, 0.55, 0.60, "GlossSilver", "Dark", 0.05)
    for deg in (10.0, 105.0, 255.0):
        D.patch(part, hull, math.radians(deg), 5.2, 0.32)
    studs(part, 0.33, 0.46, H - 0.33, H - 0.46)
    conduit(part, 0.0, H - 0.3, end=True)


def hot_ring(part, H):
    """O anel da separação a quente: a nave acende ainda presa, e a chama sai pelos vãos."""
    T.lay(part, R, 0.0, lambda k: G.joint(part, 0.0, -1, 0.1))
    T.lay(part, R, H, lambda k: G.joint(part, 0.0, 1))
    ri = R - 0.055 * R / G.RR
    part.lathe([(ri, 0.30), (2.4, 0.62), (0.0, 0.85)], "Metal", 96)
    for k in range(12):
        a = TAU * k / 12
        part.beam((0.4 * math.cos(a), 0.4 * math.sin(a), 0.86), (ri * math.cos(a), ri * math.sin(a), 0.34), 0.06, "Dark", height=0.05)
    n = 36
    p = lambda t, z: ((R - 0.09) * math.cos(t), (R - 0.09) * math.sin(t), z)  # noqa: E731
    for k in range(n):
        a, b = TAU * k / n, TAU * (k + 1) / n
        o = (math.cos(a), math.sin(a), 0)
        part.beam(p(a, 0.18), p(b, H - 0.18), 0.09, "GlossSilver", height=0.13, up=o)
        part.beam(p(b, 0.18), p(a, H - 0.18), 0.09, "GlossSilver", height=0.13, up=o)
        m = (a + b) / 2                         # a chapa no cruzamento das duas diagonais, com os parafusos
        q = Vector((math.cos(m), math.sin(m), 0))
        part.tube(q * (R - 0.03) + Vector((0, 0, H / 2)), q * (R - 0.004) + Vector((0, 0, H / 2)), 0.105, "Metal", 20, caps=True)
        w = Vector((-q.y, q.x, 0))
        D.studs(part, [(q * (R - 0.004) + Vector((0, 0, H / 2)) + (w * math.cos(f) + Vector((0, 0, 1)) * math.sin(f)) * 0.075, q) for f in (TAU * j / 6 for j in range(6))], "Dark", 0.012, 0.007)


# --- Nave: em albatroz_ship.py -------------------------------------------------------------------------------------------------------------------

def grid_fin(part):
    """Grade aerodinâmica aberta, na horizontal. O pivô é o eixo dela no casco, e ela se estende em +X."""
    L, W, h = P.GRID_FIN
    x0 = 0.45
    part.tube((-0.05, 0, 0), (x0 + 0.1, 0, 0), 0.20, "Metal", 28, caps=True)
    part.beam((0.15, 0, 0), (x0 + 0.2, 0, 0), 0.9, "Metal", height=0.22)
    for s in (-1, 1):
        part.box(((x0 + L) / 2, s * (W / 2 - 0.05), 0), (L - x0, 0.10, h), "Metal")
    for x in (x0 + 0.05, L - 0.05):
        part.box((x, 0, 0), (0.10, W - 0.20, h), "Metal")
    part.tube((x0 - 0.12, 0, 0), (x0 - 0.02, 0, 0), 0.27, "Accent", 28, caps=True)      # o anel do eixo, e os parafusos da moldura
    D.studs(part, [((x0 + 0.15 + (L - x0 - 0.3) * j / 11, s * W / 2, z), (0, s, 0)) for s in (-1, 1) for j in range(12) for z in (-0.15, 0.15)]
            + [((L, y, z), (1, 0, 0)) for y in (-1.1, -0.66, -0.22, 0.22, 0.66, 1.1) for z in (-0.15, 0.15)], "Dark", 0.018, 0.0005)
    n = 7
    c = Vector(((x0 + L) / 2, 0, 0))
    a, b = (L - x0) / 2 - 0.08, W / 2 - 0.08
    for k in range(-n, n + 1):                  # as lâminas, em diagonal
        for s in (-1, 1):
            o = k * (a + b) / n
            pts = []
            for u, v in ((-a, None), (a, None), (None, -b), (None, b)):
                q = (u, s * u + o) if v is None else (s * (v - o), v)
                if abs(q[0]) <= a + 1e-6 and abs(q[1]) <= b + 1e-6:
                    pts.append(Vector((q[0], q[1], 0)) + c)
            if len(pts) >= 2 and (pts[0] - pts[-1]).length > 0.1:
                p, q = pts[0], max(pts, key=lambda w: (w - pts[0]).length)
                part.beam(p, q, 0.035, "GlossSilver", height=h - 0.04)


def engine(vac):
    d, length = P.ENGINE_VAC if vac else P.ENGINE
    G.use(G.P.HEAVY if vac else G.P.MEDIUM)
    e = SimpleNamespace(exit_d=d, length=length)
    part, _ = G.engine(SimpleNamespace(q=4, engine=e, vac=e, asset=lambda n: P.asset("EngineVac" if vac else "Engine")), vac)
    G.to_metres(part)
    k = (G.P.HEAVY if vac else G.P.MEDIUM).radius / G.RR
    G.use(G.P.SMALL)
    u = 0.22 * k if vac else d / 2
    D.electronics(part, d / 2, -length, u, -0.36 * (k if vac else length), 305.0, (-1.0, 0.0, 0.19))
    return part


def make(name):
    if name in ("Engine", "EngineVac"):
        return engine(name == "EngineVac")
    part = artlib.Part(P.asset(name))
    if name.startswith("Ship") or name in P.SHIP_PIECES:
        AS.make(part, name)
    elif name in P.PARTS:
        {"BoosterTail": booster_tail, "BoosterLower": booster_lower, "BoosterUpper": booster_upper, "BoosterTop": booster_top, "HotRing": hot_ring}[name](part, P.PARTS[name])
    else:
        grid_fin(part)
    return part


# --- Plataforma ---------------------------------------------------------------------------------------------------------------------------------------------

def patched(build):
    """Roda uma função do gerador do nível 3 com as medidas do Albatroz, e devolve as de antes."""
    ns = P.N3
    old = {k: getattr(ns, k) for k in ("arms", "crew_z", "clear", "arm_length")}
    ns.arms, ns.crew_z, ns.clear, ns.arm_length = P.ARMS, P.CREW_Z, P.CLEAR, P.ARM_LENGTH
    try:
        return build()
    finally:
        for k, v in old.items():
            setattr(ns, k, v)


def rails(part):
    """Os trilhos do carro, na frente das duas cascas da torre, com a cremalheira e os apoios."""
    z0, z1 = P.RAIL_Z
    for s in (-1, 1):
        y = s * P.RAIL_Y
        span(part, P.RAIL_X - 0.30, P.RAIL_X - 0.18, y - 0.45, y + 0.45, z0, z1, "Metal")
        span(part, P.RAIL_X - 0.18, P.RAIL_X + 0.02, y - 0.12, y + 0.12, z0, z1, "Metal")
        span(part, P.RAIL_X + 0.02, P.RAIL_X + 0.10, y - 0.34, y + 0.34, z0, z1, "GlossSilver")
        for k in range(int((z1 - z0) / 0.40)):
            part.box((P.RAIL_X - 0.10, y - s * 0.20, z0 + 0.2 + k * 0.40), (0.14, 0.14, 0.18), "Dark")
        for k in range(8):
            z = z0 + 1.0 + (z1 - z0 - 2.0) * k / 7
            span(part, P.RAIL_X - 2.2, P.RAIL_X - 0.28, y - 0.40, y + 0.40, z - 0.22, z + 0.22, "Accent")
        for z in (z0 - 0.15, z1 + 0.15):        # batentes
            span(part, P.RAIL_X - 0.35, P.RAIL_X + 0.35, y - 0.5, y + 0.5, z - 0.15, z + 0.15, "Accent")


def build_pad():
    degs = (24, -24, 68, -68, 112, -112, 156, -156)

    def go():
        part = N3.build(P.PAD, lambda part: N3.table(part, [0.0], 0.66, degs))
        rails(part)
        return part
    return patched(go)


def carriage():
    """O carro: as sapatas nos trilhos, a viga dupla e os munhões dos dois braços. A origem é o plano dos trilhos, na altura do topo dos braços."""
    part = artlib.Part(P.CARRIAGE)
    xh, yh = P.CATCH_X - P.RAIL_X, P.CATCH_Y
    for s in (-1, 1):
        y = s * P.RAIL_Y
        for z in (-3.6, 0.2):
            span(part, 0.13, 0.75, y - 0.62, y + 0.62, z - 0.55, z + 0.55, "Accent")
            for q in (-1, 1):
                span(part, -0.12, 0.40, y + q * 0.40 - 0.04 + q * 0.06, y + q * 0.40 + 0.04 + q * 0.06, z - 0.5, z + 0.5, "Accent")
        span(part, 0.35, 0.85, y - 0.30, y + 0.30, -4.1, 0.7, "Body")
    for z in (-3.4, 0.0):                       # as duas vigas, pela frente da torre
        span(part, 0.80, 1.75, -6.3, 6.3, z - 0.45, z + 0.45, "Body")
        span(part, 1.74, 1.77, -6.2, 6.2, z - 0.12, z + 0.12, "Livery")
    n = 8
    for k in range(n):
        ya, yb = -5.6 + 11.2 * k / n, -5.6 + 11.2 * (k + 1) / n
        part.beam((1.28, ya, -3.0 if k % 2 else -0.4), (1.28, yb, -0.4 if k % 2 else -3.0), 0.26, "Body")
    for s in (-1, 1):
        for z in (-3.1, -0.35):                 # os munhões
            span(part, 1.6, xh, s * yh - 0.45, s * yh + 0.45, z - 0.16, z + 0.16, "Accent")
            part.tube((xh, s * yh, z - 0.18), (xh, s * yh, z + 0.18), 0.52, "Metal", 32, caps=True)
        part.tube((1.5, s * 2.2, -1.7), (xh - 0.2, s * 3.5, -1.7), 0.16, "Livery", 20, caps=True)      # o cilindro que abre
    span(part, 0.9, 1.7, -0.8, 0.8, 0.45, 1.35, "Livery2")
    for y in (-0.4, 0.4):
        part.tube((1.3, y, 1.35), (1.3, y, 1.75), 0.22, "Metal", 24, caps=True)
    return part


def catch_arm(side):
    """Um braço de captura: a viga treliçada, o trilho em que o pino apoia e as almofadas que centram o foguete. O pivô é a dobradiça, com z = 0 no
    topo do trilho. O A fica em +Y e abre para +Y; o B é o espelho."""
    part = artlib.Part(P.CATCH[side])
    s = 1 if side == "A" else -1
    L = P.CATCH_LENGTH
    yi = P.R + P.CATCH_GAP - P.CATCH_Y          # a face de dentro
    yo = yi + 1.30
    Y = lambda y: s * y  # noqa: E731

    def box(x0, x1, y0, y1, z0, z1, slot):
        span(part, x0, x1, *sorted((Y(y0), Y(y1))), z0, z1, slot)
    part.tube((0, 0, -3.25), (0, 0, -0.20), 0.36, "Metal", 32, caps=True)
    for z in (-2.55, -0.85):
        box(-0.45, 1.6, yi + 0.1, 0.45, z - 0.32, z + 0.32, "Body")
    low = lambda x: -2.75 + 1.35 * max(0.0, x - 5.0) / (L - 5.0)  # noqa: E731
    for y in (yi + 0.18, yo - 0.18):
        part.beam((0.6, Y(y), -0.48), (L, Y(y), -0.48), 0.34, "Body", height=0.50)
        n = 10
        xs = [0.6 + (L - 0.72) * k / n for k in range(n + 1)]
        for a, b in zip(xs, xs[1:]):
            part.beam((a, Y(y), low(a)), (b, Y(y), low(b)), 0.30, "Body", height=0.36)
        for k, (a, b) in enumerate(zip(xs, xs[1:])):
            p, q = ((a, low(a)), (b, -0.6)) if k % 2 else ((a, -0.6), (b, low(b)))
            part.beam((p[0], Y(y), p[1]), (q[0], Y(y), q[1]), 0.20, "Body")
    for k in range(11):                         # as travessas entre as duas faces
        x = 0.8 + (L - 1.2) * k / 10
        part.beam((x, Y(yi + 0.2), low(x)), (x, Y(yo - 0.2), low(x)), 0.18, "Body")
        part.beam((x, Y(yi + 0.2), -0.42), (x, Y(yo - 0.2), -0.42), 0.18, "Body")
    box(0.6, L, yi + 0.72, yo - 0.05, -0.23, -0.18, "Metal")                # a passarela
    rail(part, (1.0, Y(yo - 0.08), -0.18), (L - 0.2, Y(yo - 0.08), -0.18), "Accent")
    box(10.4, L - 0.2, yi, yi + 0.62, -0.23, -0.07, "Accent")               # o trilho, com molas embaixo
    box(10.5, L - 0.3, yi + 0.03, yi + 0.59, -0.07, 0.0, "GlossSilver")
    for k in range(14):
        x = 10.7 + (L - 11.2) * k / 13
        part.tube((x, Y(yi + 0.31), -0.40), (x, Y(yi + 0.31), -0.22), 0.14, "Dark", 16)
    for x in (10.45, L - 0.25):
        box(x - 0.10, x + 0.10, yi, yi + 0.62, -0.07, 0.22, "Accent")
    for k in range(8):                          # as almofadas, na face de dentro
        x = 10.8 + (L - 11.6) * k / 7
        box(x - 0.30, x + 0.30, yi - 0.06, yi + 0.02, -0.95, -0.35, "Dark")
    box(5.0, 9.5, yo - 0.02, yo + 0.01, -0.68, -0.28, "Livery")
    box(L - 0.14, L - 0.04, yi + 0.02, yo - 0.02, low(L) - 0.20, -0.24, "Body")          # a chapa que fecha a ponta, com a luz
    box(L - 0.05, L, yi + 0.12, yo - 0.12, -0.72, -0.40, "LightPanel")
    return part


# --- Montagem e conferências ---------------------------------------------------------------------------------------------------------------------------------

def transforms(only=None, fold=0.0, elevon=0.0, rudder=0.0):
    """[(peça, matriz)] do foguete na plataforma, com o plano dos bocais em z = 0. `only`: "booster" ou "ship". `fold`: de 0 (pontas das asas
    abertas) a 1 (dobradas); `elevon` e `rudder`: graus."""
    Tr = Matrix.Translation
    Rot = lambda d, ax: Matrix.Rotation(math.radians(d), 4, ax)  # noqa: E731
    out = []
    for name, z in P.stack_z()[0]:
        if only and (name.startswith("Ship") != (only == "ship")):
            continue
        at = Tr((0, 0, P.REST + z))
        out.append((name, at))
        for sock, (p, yaw) in P.sockets(name).items():
            m = at @ Tr(p) @ Rot(yaw, "Z")
            key, _, side = sock.partition("_")
            if key in ("Engine", "EngineVac", "GridFin"):
                out.append((key, m))
            elif key == "Wing":
                s = 1 if side == "A" else -1
                out.append((sock, m))
                ws = P.sockets(sock)
                out.append((f"WingTip_{side}", m @ Tr(ws["Fold"][0]) @ Rot(s * P.SWING["Fold"] * fold, "Z")))
                out.append((f"Elevon_{side}", m @ Tr(ws["Elevon"][0]) @ Rot(elevon, "Y")))
            elif key == "Tail":
                out.append(("Tail", m))
                out.append(("Rudder", m @ Tr(P.sockets("Tail")["Rudder"][0]) @ Rot(rudder, "X")))
    return out


def check_part(name, part):
    vs = [v.co for v in part.bm.verts]
    lo, hi = min(v.z for v in vs), max(v.z for v in vs)
    if name in ("Engine", "EngineVac"):
        d, length = P.ENGINE_VAC if name == "EngineVac" else P.ENGINE
        if abs(lo + length) > 8e-3 or hi > 0.05 or max(math.hypot(v.x, v.y) for v in vs) > d / 2 + 0.02:
            PROBLEMS.append(f"{part.name}: z de {lo:.3f} a {hi:.3f}, raio {max(math.hypot(v.x, v.y) for v in vs):.3f}")
    elif name in P.PARTS:
        H = P.PARTS[name]
        bad = [v for v in vs if math.hypot(v.x, v.y) > R + P.PROTRUSION + 0.02 and not (abs(v.y) > R - 0.6 and abs(v.x) < 0.8 and abs(v.y) < R + P.PIN_REACH + 0.01)
               and not (name == "ShipNose" and math.hypot(v.x, v.y) < R)]
        if lo < -5e-3 or lo > 5e-3 or abs(hi - H) > 5e-3 or bad:
            PROBLEMS.append(f"{part.name}: z de {lo:.3f} a {hi:.3f} (0 a {H}), {len(bad)} pontos além do casco" + (f", ex. {tuple(round(c, 2) for c in bad[0])}" if bad else ""))


def check_fit(part):
    PROBLEMS.extend(encaixe.report(part) + encaixe.loose_ends(part))


def merged(items, parts):
    full = artlib.Part("montado")
    for name, m in items:
        C.copy(full, parts[name], m)
    bm = PP.triangulated(full.bm)
    full.bm.free()
    return bm


def hits(bm, tree, other, skip=lambda q: False, limit=4):
    bm.faces.ensure_lookup_table()
    out = []
    for i, j in BVHTree.FromBMesh(bm).overlap(tree):
        out += [q for q in (*PP.crossings(bm.faces[i], other.faces[j]), *PP.crossings(other.faces[j], bm.faces[i])) if not skip(q)]
        if len(out) >= limit:
            break
    return [tuple(round(c, 2) for c in q) for q in out[:limit]]


def moved(base, m):
    out = base.copy()
    out.transform(m)
    return out


def check_pad(parts, pad, pieces):
    """O foguete na plataforma, os braços recolhendo, a captura dos dois estágios e o carro no curso inteiro."""
    Tr, Rz = Matrix.Translation, lambda d: Matrix.Rotation(math.radians(d), 4, "Z")
    rocket = merged(transforms(), parts)
    tree = BVHTree.FromBMesh(rocket)
    still = PP.triangulated(pad.bm)
    ptree = BVHTree.FromBMesh(still)

    def need(what, bad):
        if bad:
            PROBLEMS.append(f"{what}: bate em {bad}")
    need("plataforma e foguete", hits(still, tree, rocket, lambda q: abs(q.z - P.REST) < 0.03))        # as garras tocam a borda de baixo
    soft = {k: PP.triangulated(v.bm) for k, v in pieces.items()}
    folded = merged(transforms(fold=1.0), parts)
    ftree = BVHTree.FromBMesh(folded)
    for sock, z in {**P.ARMS, "Arm_Crew": P.CREW_Z}.items():
        for deg in range(0, -71, -10):
            m = moved(soft[P.CREW if sock == "Arm_Crew" else P.ARM], Tr((P.N3.hinge_x, 0, z)) @ Rz(deg))
            need(f"{sock} a {deg}°", hits(m, tree, rocket))
            need(f"{sock} a {deg}°, com as pontas das asas dobradas", hits(m, ftree, folded))
            m.free()
    folded.free()

    def catch(z, deg):
        at = Tr((P.RAIL_X, 0, z))
        return [(P.CARRIAGE, at)] + [(P.CATCH[k], at @ Tr(P.carriage_sockets()[f"Catch_{k}"]) @ Rz(deg * s)) for k, s in (("A", 1), ("B", -1))]
    ship = merged(transforms("ship"), parts)
    stree = BVHTree.FromBMesh(ship)
    drop = P.CATCH_TABLE_Z - (P.REST + P.base("ShipBay") + P.PIN_Z["ShipBay"] - 0.16 - 0.01)
    for deg in (0, 5, 15, P.CATCH_OPEN):
        for name, m in catch(P.CATCH_TABLE_Z, deg):
            q = moved(soft[name], m)
            need(f"{name} a {deg}°, com o foguete na mesa", hits(q, tree, rocket))
            need(f"{name} a {deg}°, na torre", hits(q, ptree, still, lambda p: False))
            up = moved(q, Tr((0, 0, -drop)))
            need(f"{name} a {deg}°, segurando a nave", hits(up, stree, ship))
            q.free()
            up.free()
    z0, z1 = P.RAIL_Z
    for k in range(6):                          # o carro sobe e desce com os braços abertos e fechados
        z = z0 + 4.4 + (z1 - z0 - 5.4) * k / 5
        for deg in (0, P.CATCH_OPEN):
            for name, m in catch(z, deg):
                q = moved(soft[name], m)
                need(f"{name} com o carro em {z:.1f} m", hits(q, ptree, still))
                q.free()
    moving(parts, need)
    print(f"Albatroz: conferido na plataforma; na captura da nave, a base dela fica a {P.REST + P.base('ShipTail') + drop:.1f} m do chão")
    for b in (rocket, ship, still, *soft.values()):
        b.free()


def moving(parts, need):
    """As peças que se movem na nave: as pontas dobrando, os elevons e os lemes, contra o casco e entre si, e a cauda e as asas paradas."""
    hull_names = ("ShipTail", "ShipTank", "ShipBay", "ShipNose")
    hull = merged([x for x in transforms("ship") if x[0] in hull_names], parts)
    htree = BVHTree.FromBMesh(hull)
    fixed = merged([x for x in transforms("ship") if x[0] in hull_names or x[0].startswith("Wing_") or x[0] == "Tail"], parts)
    ftree = BVHTree.FromBMesh(fixed)
    for name in ("Wing_A", "Wing_B", "Tail"):
        bm = merged([x for x in transforms("ship") if x[0] == name], parts)
        need(f"{name} no casco", hits(bm, htree, hull, lambda v: math.hypot(v.x, v.y) < R + 0.35))      # a raiz encosta no casco
        bm.free()
    for f in (0.0, 0.25, 0.5, 0.75, 1.0):
        items = transforms("ship", fold=f)
        for side in "AB":
            axis = next(m for n, m in items if n == f"WingTip_{side}").translation
            bm = merged([x for x in items if x[0] == f"WingTip_{side}"], parts)
            need(f"ponta {side} {100 * f:.0f}% dobrada", hits(bm, ftree, fixed, lambda v: math.hypot(v.x - axis.x, v.y - axis.y) < 0.16))
            bm.free()
    for deg in (-P.SWING["Elevon"], -12.0, 12.0, P.SWING["Elevon"]):
        items = transforms("ship", elevon=deg, rudder=deg)
        for name in ("Elevon_A", "Elevon_B", "Rudder"):
            for m in [m for n, m in items if n == name]:
                axis, d = m.translation, m.to_3x3() @ Vector((0, 1, 0) if name != "Rudder" else (1, 0, 0))
                bm = merged([(name, m)], parts)
                need(f"{name} a {deg:g}°", hits(bm, ftree, fixed, lambda v: ((v - axis) - d * (v - axis).dot(d)).length < 0.48))
                bm.free()
    for b in (hull, fixed):
        b.free()


# --- Revisão ------------------------------------------------------------------------------------------------------------------------------------------------------

def show(objs, items, base=Matrix()):
    flip = Matrix.Diagonal((1, -1, 1, 1)) if K.FBX_MIRROR_Y else Matrix()
    out = []
    for name, m in items:
        o = bpy.data.objects.new("Vista_" + name, objs[name if name.startswith("SM_") else P.asset(name)].data)
        o.matrix_world = flip @ base @ m @ flip
        bpy.context.scene.collection.objects.link(o)
        out.append(o)
    return out


def arms_at(z, deg, fold=0.0):
    Tr, Rz = Matrix.Translation, lambda d: Matrix.Rotation(math.radians(d), 4, "Z")
    at = Tr((P.RAIL_X, 0, z))
    out = [(P.CARRIAGE, at)] + [(P.CATCH[k], at @ Tr(P.carriage_sockets()[f"Catch_{k}"]) @ Rz(deg * s)) for k, s in (("A", 1), ("B", -1))]
    return out + [(P.ARM, Tr((P.N3.hinge_x, 0, h)) @ Rz(fold)) for h in P.ARMS.values()] + [(P.CREW, Tr((P.N3.hinge_x, 0, P.CREW_Z)) @ Rz(fold))]


def explode(objs):
    order = {n: k for k, n in enumerate(P.STACK)}
    lie = Matrix.Translation((0, 0, 13.0)) @ Matrix.Rotation(math.radians(-90), 4, "X")
    items, last = [], 0
    for name, m in transforms():
        if name in order:
            last = order[name]
        d = Vector((0, 0, 4.0 * last))
        if name in ("Engine", "EngineVac"):
            d.z -= 3.6
        if name.split("_")[0] in ("Wing", "WingTip", "Elevon", "Tail", "Rudder", "GridFin"):
            p = m.translation
            d += Vector((p.x, p.y, 0)).normalized() * 2.2
        items.append((name, lie @ Matrix.Translation(d) @ m))
    return show(objs, items)


def review(objs):
    shoot = G.big_scene(objs)
    Tr = Matrix.Translation
    crane = []
    pad = [objs[P.PAD]]
    lift = 5.0                                  # a captura: o 1º estágio ainda 5 m acima da mesa
    sets = {"plataforma": show(objs, transforms()) + show(objs, arms_at(P.CATCH_TABLE_Z, P.CATCH_OPEN)) + pad + crane,
            "captura": show(objs, [x for x in transforms("booster") if x[0] != "HotRing"], Tr((0, 0, lift))) + show(objs, arms_at(P.CATCH_TABLE_Z + P.PIN_CLEAR + lift, 0.0, -70)) + pad,
            "foguete": show(objs, transforms(), Tr((0, 16, 0))) + show(objs, transforms(), Tr((0, -16, 0)) @ Matrix.Rotation(math.pi, 4, "Z")), "explodido": explode(objs)}
    down = Tr((0, 0, -(P.REST + P.base("ShipTail"))))        # a nave sozinha, com a base no chão
    sets.update({"nave": show(objs, transforms("ship"), down), "nave_dobrada": show(objs, transforms("ship", fold=1.0), down),
                 "nave_manobra": show(objs, transforms("ship", fold=0.0, elevon=20.0, rudder=-18.0), down),
                 "torre_dobrada": show(objs, transforms(fold=1.0)) + show(objs, arms_at(P.CATCH_TABLE_Z, P.CATCH_OPEN)) + pad})
    sets["nave_alta"] = show(objs, transforms("ship"), down)
    for g in sets.values():
        for o in g:
            o.hide_render = True
    if "--rascunho" in sys.argv:                # um quarto dos pontos e poucas amostras, para corrigir sem esperar
        bpy.context.scene.render.resolution_percentage, bpy.context.scene.cycles.samples = 100, 16
    only = next((a.split("=")[1].split(",") for a in sys.argv if a.startswith("--shots=")), [])
    shots = [("plataforma", (158.0, -66.0, 46.0), (-8.0, 0.0, 60.0), 29), ("foguete", (185.0, -20.0, 24.0), (0.0, 0.0, 54.0), 32), ("captura", (58.0, -34.0, 50.0), (-6.0, 0.0, 46.0), 25), ("bracos", (25.0, -19.0, 72.0), (-3.0, 0.0, 60.0), 28, 0.1),
             ("pino", (7.5, -10.5, 63.0), (0.0, -3.2, 60.8), 30, 0.1), ("base", (19.0, -15.0, 2.2), (0.0, 0.0, 10.0), 24, 0.3), ("mesa", (25.0, -20.0, 13.0), (0.0, 0.0, 5.0), 26, 0.1), ("escudo", (30.0, -16.0, 84.0), (0.0, 0.0, 82.0), 30), ("costas", (-30.0, 24.0, 96.0), (0.0, 0.0, 90.0), 30, 0.0),
             ("saia", (9.5, -4.2, 4.6), (2.7, -1.6, 4.8), 30, 0.1), ("fundo", (6.6, -2.6, 0.5), (0.9, -0.3, 3.0), 24, 0.1), ("mangueiras", (-8.6, 3.4, 6.0), (-3.4, 0.0, 5.3), 34, 0.1),
             ("tanque", (-8.2, 6.2, 27.4), (-2.7, 1.9, 27.0), 32, 0.1), ("topo", (-9.4, 7.4, 58.4), (-2.6, 1.8, 57.2), 30, 0.1), ("grade", (8.6, -6.0, 60.4), (3.0, -2.6, 57.8), 30, 0.1), ("pinos", (3.4, 8.6, 57.6), (0.0, 3.5, 56.2), 30, 0.1), ("anel", (8.4, -5.0, 62.4), (2.6, -1.6, 61.0), 30, 0.1),
             ("explodido", (128.0, 62.0, 56.0), (0.0, 71.0, 8.0), 27),
             ("nave", (58.0, -44.0, 24.0), (0.0, 0.0, 21.0), 30, 0.0), ("nave_costas", (-58.0, 40.0, 26.0), (0.0, 0.0, 21.0), 30, 0.0),
             ("nave_bico", (11.0, -9.0, 46.0), (0.4, 0.0, 41.0), 30, 0.1), ("nave_cabine", (-11.0, 7.0, 40.0), (-1.5, 0.0, 37.0), 30, 0.1),
             ("nave_asa", (16.0, -22.0, 10.0), (0.0, -8.5, 12.0), 30, 0.1), ("nave_cauda", (-15.0, -11.0, 5.0), (-3.6, 0.0, 3.4), 30, 0.2),
             ("nave_escotilha", (-8.8, 2.4, 27.8), (-3.4, 0.0, 27.1), 32, 0.1), ("nave_respiro", (-6.4, 5.0, 20.4), (-2.8, 2.0, 19.9), 40, 0.1), ("nave_motores", (4.2, -3.0, -4.2), (0.2, 0.0, 3.0), 24, 0.1),
             ("nave_antena", (-3.2, 8.4, 39.8), (0.0, 2.6, 39.2), 34, 0.1), ("nave_telhas", (7.6, -4.6, 12.0), (3.4, -1.0, 11.6), 34, 0.1), ("nave_pino", (6.0, -7.4, 30.8), (0.9, -3.4, 30.0), 34, 0.1),
             ("nave_dobra", (-12.0, 20.0, 15.0), (-1.0, 9.0, 9.0), 30, 0.1), ("nave_dobrada", (48.0, -50.0, 22.0), (0.0, 0.0, 21.0), 30, 0.0),
             ("nave_manobra", (26.0, -26.0, 6.0), (0.0, -6.0, 8.0), 30, 0.1), ("torre_dobrada", (120.0, -96.0, 60.0), (-8.0, 0.0, 70.0), 30, 0.0)]
    use = {"bracos": "captura", "pino": "captura", "base": "foguete", "mesa": "plataforma", "escudo": "plataforma", "costas": "solo", "nave_costas": "nave", "nave_bico": "nave",
           "nave_cabine": "nave", "nave_asa": "nave", "nave_cauda": "nave", "nave_dobra": "nave_dobrada", **{k: "solo" for k in ("saia", "fundo", "mangueiras", "tanque", "topo", "grade", "pinos", "anel")},
           **{f"nave_{k}": "nave_alta" for k in ("escotilha", "respiro", "motores", "antena", "telhas", "pino")}}
    sets["solo"] = show(objs, transforms())
    for o in sets["solo"]:
        o.hide_render = True
    ground = bpy.data.objects["Ground"]
    for name, *view in shots:
        if only and name not in only:
            continue
        group = sets[use.get(name, name)]
        ground.location.z = -20.0 if objs[P.PAD] in group or name == "nave_motores" else 0.0
        if name == "base":                      # o foguete afastado em y = −16
            view = [tuple(a + b for a, b in zip(view[0], (0, 16, 0))), tuple(a + b for a, b in zip(view[1], (0, 16, 0))), *view[2:]]
        for o in group:
            o.hide_render = False
        shoot(OUT / f"review_albatroz_{name}.png", *view)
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
        print(f"{name:32s} tri={artlib.triangle_count(obj):7d}  slots={[m.name for m in obj.data.materials]}")
        if "--no-export" not in args:
            export(obj)
        for c in obj.children:
            c.name = f"{name}:{c.name}"
    parts = {n: make(n) for n in P.PIECES}
    for n, part in parts.items():
        check_part(n, part)
        check_fit(part)

    def named(name, fn):
        part = artlib.Part(name)
        fn(part)
        return part
    pad = build_pad()
    pieces = {P.ARM: patched(lambda: named(P.ARM, N3.arm)), P.CREW: patched(lambda: named(P.CREW, N3.crew_arm)), P.CARRIAGE: carriage(), P.CATCH["A"]: catch_arm("A"), P.CATCH["B"]: catch_arm("B")}
    for part in (pad, *pieces.values()):
        check_fit(part)
    check_pad(parts, pad, pieces)
    for n, part in parts.items():
        done(P.asset(n), part, P.sockets(n))
    done(P.PAD, pad, {k: (p, 0.0) for k, p in P.pad_sockets().items()})
    for n, part in pieces.items():
        done(n, part, {k: (p, 0.0) for k, p in P.carriage_sockets().items()} if n == P.CARRIAGE else ())
    if PROBLEMS:
        raise SystemExit("Albatroz fora das medidas:\n  " + "\n  ".join(PROBLEMS))
    if "--review" in args:
        review(objs)


if __name__ == "__main__":
    main()
