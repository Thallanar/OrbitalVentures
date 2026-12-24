"""Gera as peças do Teiú, a nave que desce em Marte (SM_Teiu_*), e exporta um FBX por peça em Intermediate/Art/.

    blender -b -P Tools/Art/build_teiu.py               # só os FBX
    blender -b -P Tools/Art/build_teiu.py -- --no-export --check=pecas,patas     # só algumas conferências, para rodar em partes
    blender -b -P Tools/Art/build_teiu.py -- --review   # FBX e Intermediate/Art/Imagens/revisao/naves/teiu/review_teiu_*.png (--shots=a,b escolhe)

O motor da cauda e o anel da barriga são os do Jacaré-açu. Confere o encaixe de cada peça, as patas, a porta, a escada e o encaixe da barriga em todo o
curso, a nave de pé no chão, na sela do Jacaré-açu (com os painéis dele girando) e dobrada na carenagem da Sucuri. Medidas em teiu_params.py; regras em
docs/Arte/ContratoDeModelagem.md, seção Teiú.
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
import build_hangar as B  # noqa: E402
import build_jacareacu as J  # noqa: E402
import build_rocket_parts as G  # noqa: E402
import build_sucuri as BU  # noqa: E402
import croc_props as H  # noqa: E402
import encaixe  # noqa: E402
import jacareacu_params as JP  # noqa: E402
import kestrel9_params as K  # noqa: E402
import ship_props as X  # noqa: E402
import sucuri_params as S  # noqa: E402
import teiu_params as P  # noqa: E402
from build_kestrel9 import export  # noqa: E402
from croc_props import R, at, disc, drum, flat, plate, pods, port_window, rail, sheet, surf  # noqa: E402
from lab_props import solid_lathe  # noqa: E402

OUT = B.OUT
PI, TAU = math.pi, 2 * math.pi
polar = X.polar
PROBLEMS = []
Tr = Matrix.Translation


# --- O corpo ---------------------------------------------------------------------------------------------------------------------------------------------

def stern(p):
    """A traseira: a borda, a parede do vão, a placa com o anel do motor, as linhas de propelente e os parafusos da separação."""
    zp, k = P.PLATE_Z, 0.90
    down = Vector((0, 0, -1))
    for t0, t1 in zip(H.FULL, H.FULL[1:]):
        a, b, c, d = at(0, t0), at(0, t1), at(0, t0, 0, k), at(0, t1, 0, k)
        p.quad([a, b, d, c], "Metal", normal=down)
        e, f = Vector((c.x, c.y, zp)), Vector((d.x, d.y, zp))
        p.quad([c, d, f, e], "Body", normal=-(c + d))
        p.quad([e, f, Vector((P.ENGINE_X, 0, zp))], "Dark", normal=down)
    p.transformed(Tr((P.ENGINE_X, 0, zp)), lambda: solid_lathe(p, [(0.0, P.GIMBAL_Z - zp - 0.02), (0.25, P.GIMBAL_Z - zp - 0.02), (0.36, -0.03), (0.36, 0.02), (0.0, 0.02)], "Metal", 40))
    for y in (-0.98, 0.98):                      # as linhas de propelente e as vigas, dos lados do motor
        for x, slot in ((-0.52, "GlossSilver"), (-0.02, "Accent")):
            q = Vector((x, y, zp + 0.01))
            disc(p, q, down, 0.12, 0.04, "Metal", 24)
            disc(p, q, down, 0.075, 0.10, slot, 24)
        x0, x1 = H.bay_span(1, y * 0.80)
        p.beam((x0, y * 0.80, zp - 0.03), (x1, y * 0.80, zp - 0.03), 0.08, "Metal", height=0.08, up=down)
    for t in H.FULL[::6]:
        q = at(0.05, t)
        n = surf(0.05, t).col[0].xyz
        p.tube(q - n * 0.01, q + n * 0.022, 0.016, "Dark", 6, caps=True, smooth=False)


def nacelle(p, z, s):
    """A nacele de um motor de pouso, no ombro: o corpo, a boca com as telhas e o motor no fundo dela."""
    x0, x1 = P.POD_X
    r, w = P.POD_R, P.POD_WALL
    def build():
        solid_lathe(p, [(0.0, x0), (r * 0.55, x0), (r * 0.90, x0 + 0.12), (r, x0 + 0.32), (r, x1 - 0.42)], "GlossWhite", 64)
        solid_lathe(p, [(r - 0.004, x1 - 0.46), (r + 0.018, x1 - 0.45), (r + 0.018, x1 - 0.39), (r - 0.004, x1 - 0.38)], "Accent", 64)
        for k in range(14):                      # as telhas da boca, como as da barriga
            a, b = TAU * (k + 0.03) / 14, TAU * (k + 0.97) / 14
            for h0, h1 in ((x1 - 0.375, x1 - 0.20), (x1 - 0.19, x1 - 0.01)):
                sheet(p, [[polar(r + 0.012, a + (b - a) * q / 4, h) for q in range(5)] for h in (h0, h1)], "GlossBlack", polar(1, (a + b) / 2, 0), True, 0.1 * (k % 4))
        p.lathe([(r, x1 - 0.42), (r, x1)], "Dark", 64)
        solid_lathe(p, [(r, x1 - 0.01), (r, x1), (r - w, x1), (r - w, x1 - 0.01)], "Metal", 64)
        top = x1 - 0.05 - P.LANDER[1]
        p.lathe([(r - w, x1), (r - w, top)], "Metal", 64)
        p.lathe([(r - w, top), (0.0, top)], "Dark", 64)
        p.transformed(Tr((0, 0, top)) @ R(180, "X"), lambda: X.engine(p, P.LANDER[0], P.LANDER[1], (0, 0, 0.0), 4, True))
        for k in range(8):
            q = polar(r, TAU * (k + 0.5) / 8, x1 - 0.55)
            n = Vector((q[0], q[1], 0)).normalized()
            p.tube(Vector(q) - n * 0.01, Vector(q) + n * 0.014, 0.016, "Dark", 6, caps=True, smooth=False)
    p.transformed(Tr((0, s * P.POD_Y, z)) @ R(90, "Y"), build)
    a, b, y0, y1 = P.POD_X[0] + 0.30, 0.42, P.HALF - 0.12, P.POD_Y - 0.10            # o pilone que a prende no casco, carenado nas pontas
    for x0, x1, w0, w1 in ((a - 0.22, a, 0.10, 0.34), (a, b, 0.34, 0.34), (b, b + 0.16, 0.34, 0.16)):
        for e in (-1, 1):
            p.quad([(x0, s * y0, z + e * w0), (x1, s * y0, z + e * w1), (x1, s * y1, z + e * w1), (x0, s * y1, z + e * w0)], "GlossWhite", normal=(0, 0, e))
    p.quad([(a - 0.22, s * y0, z - 0.10), (a - 0.22, s * y0, z + 0.10), (a - 0.22, s * y1, z + 0.10), (a - 0.22, s * y1, z - 0.10)], "GlossWhite", normal=(-1, 0, 0))
    p.quad([(b + 0.16, s * y0, z - 0.16), (b + 0.16, s * y0, z + 0.16), (b + 0.16, s * y1, z + 0.16), (b + 0.16, s * y1, z - 0.16)], "GlossBlack", normal=(1, 0, 0))


def hip(p, z, s):
    """O quadril de uma pata: a chapa no casco e os dois garfos em volta do tambor da coxa."""
    y0, y1 = P.side_y(z, P.HIP_X), P.HALF + P.HIP_OUT
    p.box((P.HIP_X, s * (y0 + 0.015), z), (0.62, 0.09, 0.62), "Metal")
    for e in (-1, 1):
        zz = z + e * 0.215
        p.box((P.HIP_X, s * (y0 + y1) / 2, zz), (0.24, y1 - y0 + 0.02, 0.06), "Metal")
        drum(p, (P.HIP_X, s * y1, zz - 0.034), (P.HIP_X, s * y1, zz + 0.034), 0.12, "Accent", 32)
        for x in (-0.24, 0.24):
            p.tube((P.HIP_X + x, s * (y0 + 0.05), z + e * 0.24), (P.HIP_X + x, s * (y0 + 0.078), z + e * 0.24), 0.02, "Dark", 6, caps=True, smooth=False)
    drum(p, (P.HIP_X, s * y1, z - 0.265), (P.HIP_X, s * y1, z + 0.265), 0.045, "GlossSilver", 20)


def ladder_mount(p):
    """O apoio da escada, ao lado da porta: a chapa no casco e o pino em que ela gira."""
    x, z, y0, y1 = P.LADDER_X, P.LADDER_Z, P.side_y(P.LADDER_Z, P.LADDER_X), P.HALF + P.LADDER_OUT
    p.box((x, y0 + 0.01, z), (0.24, 0.05, 0.24), "Metal")
    drum(p, (x, y0, z), (x, y1 - 0.030, z), 0.06, "Accent", 24)


def body(p):
    rng = B.seeded("teiu-corpo")
    H.hull(p, 0.0, P.LENGTH, rng, P.BAY_AT)
    H.snout(p, P.LENGTH, P.TIP)
    stern(p)
    for k in range(6):                           # o dorso: a crista e uma fileira de cada lado, com as células que carregam a nave no chão
        z = 4.35 + 1.62 * k
        plate(p, z, PI, 0.70, 0.19, 0.30 if k % 2 else 0.25, "Accent" if k % 3 == 0 else "GlossWhite", "escudo" if k % 3 == 0 else "solar", rng)
        for s in (-1, 1):
            plate(p, z, PI + s * 0.56, 0.68, 0.185, 0.19, "GlossWhite", "solar", rng)
    for k, z in enumerate((2.05, 2.95)):         # a cauda, com a crista dupla
        for s in (-1, 1):
            plate(p, z, PI + s * 0.20, 0.38, 0.14, 0.16 + 0.04 * k, "GlossWhite", "escudo", rng)
    H.rails(p, (3.7, 6.4, 9.2, 12.9), 0.283)
    H.stripe(p, 4.4, 13.4)
    H.eyes(p)
    for s in (-1, 1):
        for z in P.WINDOWS_Z:
            port_window(p, z, PI / 2 * s + s * 0.50, P.WINDOW_R)
        for k, z in enumerate(P.LEG_Z):
            hip(p, z, s)
            nacelle(p, P.POD_Z[k], s)
        p.transformed(surf(16.6, PI + s * 0.85) @ Tr((-0.012, 0, 0)), lambda: X.rcs(p, flat, 0.0, 0.0, 1.1))
        for z in (15.95, 16.25):                 # os faróis do pouso, embaixo dos olhos
            p.transformed(surf(z, PI + s * 0.42), lambda: (p.box((0.01, 0, 0), (0.10, 0.24, 0.17), "Metal"), p.box((0.063, 0, 0), (0.008, 0.19, 0.12), "LightPanel")))
        p.transformed(surf(1.75, PI + s * 1.10) @ Tr((-0.01, 0, 0)), lambda: X.vent(p, flat, 0.0, 0.0, "Accent" if s > 0 else "Livery"))
    pods(p, 1.15, [PI + s * a for s in (-1, 1) for a in (0.55, 1.28)], 1.3)
    H.fill_port(p, 7.0, -1)                      # o engate por onde a usina de Marte o abastece
    H.hatch_mount(p)
    ladder_mount(p)
    x = -P.section(3.55)[1]                      # a antena de haste, atrás da crista dupla
    p.tube((x + 0.05, 0, 3.42), (x - 0.06, 0, 3.42), 0.07, "Accent", 24, caps=True)
    p.sweep([(x - 0.05, 0, 3.42), (x - 0.45, 0, 3.32), (x - 0.95, 0, 3.10)], [0.022, 0.016, 0.008], "Metal", sides=10, cap=True)
    p.tube((x - 0.93, 0, 3.11), (x - 0.98, 0, 3.08), 0.014, "Accent", 10, caps=True)         # a ponteira


# --- As patas, a porta e a escada ---------------------------------------------------------------------------------------------------------------------------

def thigh(p):
    """A coxa: o tambor do quadril na origem (eixo Z), a viga até +X com o pistão, e o garfo do joelho, ao lado, onde a canela gira."""
    L, dz = P.THIGH, P.SHIN_DZ
    drum(p, (0, 0, -0.175), (0, 0, 0.175), 0.115, "Accent", 36)
    p.beam((0.05, 0, 0), (L - 0.05, 0, 0), 0.15, "Metal", height=0.18, up=(0, 1, 0))
    for y in (-0.092, 0.092):
        p.box((L / 2, y, 0), (L - 0.50, 0.010, 0.09), "Dark")
    drum(p, (0.14, 0, 0.105), (L * 0.55, 0, 0.105), 0.050, "GlossWhite", 20)                    # o pistão que a segura aberta
    p.tube((L * 0.55 - 0.02, 0, 0.105), (L - 0.12, 0, 0.105), 0.028, "GlossSilver", 16, caps=True)
    p.box((L - 0.12, 0, 0.095), (0.10, 0.09, 0.08), "Metal")
    drum(p, (L, 0, dz - 0.12), (L, 0, 0.10), 0.055, "GlossSilver", 24)       # o pino do joelho
    drum(p, (L, 0, dz + 0.105), (L, 0, 0.11), 0.125, "Accent", 36)
    drum(p, (L, 0, dz - 0.135), (L, 0, dz - 0.105), 0.105, "Accent", 32)     # a tampa, por fora da canela
    for k in range(8):
        q = polar(0.075, TAU * k / 8, dz - 0.135)
        p.tube((L + q[0], q[1], q[2] + 0.005), (L + q[0], q[1], q[2] - 0.014), 0.012, "Dark", 6, caps=True, smooth=False)


def shin(p):
    """A canela: o tambor do joelho na origem (eixo Z), o amortecedor e o garfo do tornozelo."""
    L = P.SHIN
    drum(p, (0, 0, -0.095), (0, 0, 0.095), 0.12, "Metal", 36)
    drum(p, (0.08, 0, 0), (L * 0.60, 0, 0), 0.090, "GlossWhite", 28)
    for x in (0.22, L * 0.60 - 0.04):
        drum(p, (x, 0, 0), (x + 0.05, 0, 0), 0.102, "Accent", 28)
    drum(p, (L * 0.60 - 0.02, 0, 0), (L - 0.12, 0, 0), 0.062, "GlossSilver", 24)
    a, b, r = 0.245, L * 0.60 - 0.015, 0.090     # o cabo do sensor do amortecedor, de um anel ao outro: sai de um conector, corre rente ao tubo e entra no outro
    for x, way in ((a, 1), (b, -1)):
        p.box((x, 0, r + 0.014), (0.075, 0.060, 0.034), "Metal")
        p.tube((x + way * 0.030, 0, r + 0.013), (x + way * 0.062, 0, r + 0.013), 0.013, "Accent", 14, caps=True)
    p.sweep([(a + 0.03, 0, r + 0.013), (a + 0.09, 0, r + 0.012), (a + 0.16, 0, r + 0.007), (b - 0.16, 0, r + 0.007), (b - 0.09, 0, r + 0.012), (b - 0.03, 0, r + 0.013)], [0.008] * 6, "Dark", sides=10)
    for k in range(1, 5):                        # as braçadeiras, em volta do tubo, com a presilha sobre o cabo
        x = a + (b - a) * k / 5
        solid = [(r - 0.004, -0.014), (r + 0.005, -0.014), (r + 0.005, 0.014), (r - 0.004, 0.014)]
        p.transformed(Tr((x, 0, 0)) @ R(90, "Y"), lambda: solid_lathe(p, solid, "Metal", 40))
        p.box((x, 0, r + 0.009), (0.028, 0.040, 0.018), "Metal")
    p.box((L - 0.12, 0, 0), (0.07, 0.13, 0.20), "Metal")
    for z in (-0.080, 0.080):
        p.box((L - 0.04, 0, z), (0.15, 0.075, 0.030), "Metal")
    p.tube((L, 0, -0.105), (L, 0, 0.105), 0.026, "GlossSilver", 14, caps=True)


def foot(p):
    """A sapata: a junta do tornozelo na origem (eixo Z) e o prato, com a sola para +X."""
    drum(p, (0, 0, -0.060), (0, 0, 0.060), 0.055, "Accent", 24)
    drum(p, (0.0, 0, 0), (P.SOLE - 0.03, 0, 0), 0.050, "Metal", 20)
    p.transformed(Tr((P.SOLE, 0, 0)) @ R(-90, "Y"), lambda: X.foot(p, (0, 0, 0), P.FOOT_R))


def ladder(p):
    """A escada: o pino na origem (gira em X), os montantes para −Y, os degraus e as sapatas. Fica ao lado da porta, e a plataforma dá nela."""
    L, w = P.LADDER_L, P.LADDER_W
    drum(p, (-0.035, 0, 0), (0.035, 0, 0), 0.075, "Accent", 28)
    p.box((0, 0, 0), (0.035, 0.07, w), "Metal")
    for s in (-1, 1):
        z = s * w / 2
        p.box((0, -L / 2 + 0.02, z), (0.055, L - 0.04, 0.032), "GlossSilver")
        p.box((0, -L + 0.02, z), (0.085, 0.04, 0.075), "Dark")
    n = 10
    for k in range(1, n):
        p.tube((0, -L * k / n, -w / 2), (0, -L * k / n, w / 2), 0.017, "Accent" if k == n - 1 else "Metal", 12, caps=True)


MAKE = {"Body": body, "LegThigh": thigh, "LegShin": shin, "LegFoot": foot, "Hatch": H.hatch, "Ladder": ladder, "BellyDoor_A": H.belly_door(1), "BellyDoor_B": H.belly_door(-1),
        "Adapter": H.adapter(P.ADAPTER_H, 0.0, "adaptador-teiu")}


def make(name):
    if name in P.SHARED:
        return J.make(name)
    H.use(P)
    part = artlib.Part(P.asset(name))
    H.PLATES.clear()
    H.WINDOWS.clear()
    MAKE[name](part)
    PROBLEMS.extend(H.window_plate_clash(part.name))
    return part


# --- Montagem -------------------------------------------------------------------------------------------------------------------------------------------------

def transforms(legs=1.0, door=0.0, ladder=0.0, belly=0.0, gimbal=(0.0, 0.0)):
    """[(peça, matriz, grupo)] da nave. `legs`: 0 dobradas, 1 abertas; `door` e `ladder`: 0 fechada ou deitada, 1 aberta; `belly`: o encaixe da barriga,
    como no Jacaré-açu."""
    step = lambda k: min(1.0, max(0.0, 3 * belly - k))  # noqa: E731
    out = [("Body", Matrix(), "Body")]
    for sock, (q, yaw) in P.sockets("Body").items():
        m = Tr(q) @ R(yaw, "Z")
        if sock == "Engine":
            out.append(("Engine", m @ R(gimbal[0], "X") @ R(gimbal[1], "Y"), sock))
        elif sock.startswith("Leg_"):
            way = 1 if "_A" in sock else -1
            a, b, c = (way * (f + (o - f) * legs) for f, o in zip(P.LEG_FOLDED, P.LEG_OPEN))
            t = m @ R(a, "Z")
            n = t @ Tr(P.sockets("LegThigh")["Knee"][0]) @ R(b, "Z")
            out += [("LegThigh", t, sock), ("LegShin", n, sock), ("LegFoot", n @ Tr(P.sockets("LegShin")["Ankle"][0]) @ R(c, "Z"), sock)]
        elif sock == "Hatch":
            out.append(("Hatch", m @ R(P.HATCH_OPEN * door, "Z"), sock))
        elif sock == "Ladder":
            out.append(("Ladder", m @ R(90.0 * (1 - ladder), "X"), sock))
        elif sock.startswith("BellyDoor_"):
            out.append((sock, m @ Tr((-P.DOOR_IN * step(0), (1 if sock[-1] == "A" else -1) * P.DOOR_SIDE * step(1), 0)), sock))
        elif sock == "BellyRing":
            out.append((sock, m @ Tr((P.RING_IN + (P.RING_OUT - P.RING_IN) * step(2), 0, 0)), sock))
    return out


# --- Conferências -----------------------------------------------------------------------------------------------------------------------------------------------

def need(what, bad):
    if bad:
        PROBLEMS.append(f"{what}: {bad}")


def check_part(name, part):
    PROBLEMS.extend(encaixe.report(part) + encaixe.loose_ends(part))
    vs = [v.co for v in part.bm.verts]
    lo, hi, far = min(v.z for v in vs), max(v.z for v in vs), max(v.x for v in vs)
    ok = {"Body": abs(lo) < 0.02 and abs(hi - P.LENGTH - P.TIP) < 0.01, "LegThigh": abs(far - P.THIGH - 0.125) < 0.01, "LegShin": far < P.SHIN + 0.07, "LegFoot": abs(far - P.SOLE) < 0.005,
          "Hatch": abs(hi - P.HATCH[1] / 2 - 0.03) < 0.01, "Ladder": abs(min(v.y for v in vs) + P.LADDER_L) < 0.01, "BellyDoor_A": 0.0 < far < 0.03, "BellyDoor_B": 0.0 < far < 0.03,
          "Adapter": abs(lo) < 0.005 and abs(hi - P.ADAPTER_H) < 0.005}[name]
    if not ok:
        PROBLEMS.append(f"{part.name}: z de {lo:.3f} a {hi:.3f}, até x = {far:.3f}")


def one(parts, item):
    return GV.merged([item], parts)


def check_legs(parts):
    """As patas abrindo em doze passos: contra o casco, a porta fechada e a escada deitada, e entre as juntas; e as sapatas no chão."""
    still = GV.merged([x for x in transforms() if not x[2].startswith("Leg_")], parts)
    tree = BVHTree.FromBMesh(still)
    low = 9.9
    for u in [k / 12 for k in range(13)]:
        items = [x for x in transforms(legs=u) if x[2].startswith("Leg_")]
        for sock in sorted({x[2] for x in items}):
            leg = [(n, m, one(parts, (n, m, ""))) for n, m, g in items if g == sock]
            pin = Vector(P.sockets("Body")[sock][0])
            for n, m, bm in leg:
                near = (lambda c: math.hypot(c.x - pin.x, c.y - pin.y) < 0.125) if n == "LegThigh" else (lambda c: False)
                need(f"{sock} {100 * u:.0f}%: {n} bate na nave", GV.hits(bm, tree, still, near))
            for (na, ma, a), (nb, mb, b) in ((leg[0], leg[1]), (leg[1], leg[2]), (leg[0], leg[2])):
                q = mb.translation
                near = lambda c, q=q: math.hypot(c.x - q.x, c.y - q.y) < 0.062         # noqa: E731
                need(f"{sock} {100 * u:.0f}%: {nb} atravessa {na}", GV.hits(b, BVHTree.FromBMesh(a), a, near))
            if u == 0:
                low = min(low, *(min(tree.find_nearest(v.co)[3] for v in bm.verts) for n, _, bm in leg if n != "LegThigh"))
            if u == 1:
                sole = max(v.co.x for v in leg[2][2].verts)
                if abs(sole - P.GROUND) > 0.004:
                    PROBLEMS.append(f"{sock}: a sapata fica em x = {sole:.3f}, e o chão em {P.GROUND}")
            for _, _, bm in leg:
                bm.free()
    low_body = max(v.co.x for v in still.verts)
    print(f"Teiú: as canelas dobradas passam a {100 * low:.0f} cm do casco; pousado, a barriga fica a {100 * (P.GROUND - low_body):.0f} cm do chão")
    still.free()


def check_moving(parts):
    """A porta, a escada, o encaixe da barriga e o motor, em todo o curso, com as patas dobradas e abertas."""
    for legs in (0.0, 1.0):
        base = GV.merged([x for x in transforms(legs=legs) if x[0] == "Body" or x[2].startswith("Leg_")], parts)
        tree = BVHTree.FromBMesh(base)
        for u in [k / 10 for k in range(11)]:
            items = {x[0]: x for x in transforms(legs=legs, door=u, ladder=u, belly=u) if x[0] != "Body" and not x[2].startswith("Leg_")}
            ms = {n: one(parts, x) for n, x in items.items()}
            for n, bm in ms.items():
                q = items[n][1].translation.copy()
                near = {"Hatch": lambda c: math.hypot(c.x - q.x, c.y - q.y) < 0.11, "Ladder": lambda c: math.hypot(c.x - q.x, c.z - q.z) < 0.08,
                        "Engine": lambda c: (c - q).length < 0.36}.get(n, lambda c: False)
                need(f"{n} {100 * u:.0f}%, patas {100 * legs:.0f}%: bate na nave", GV.hits(bm, tree, base, near))
            for a, b in (("Hatch", "Ladder"), ("BellyDoor_A", "BellyDoor_B"), ("BellyRing", "BellyDoor_A"), ("BellyRing", "BellyDoor_B")):
                need(f"{a} e {b} {100 * u:.0f}% se tocam", GV.hits(ms[a], BVHTree.FromBMesh(ms[b]), ms[b]))
            for bm in ms.values():
                bm.free()
        for g in [(a, b) for a in (-6.0, 0.0, 6.0) for b in (-6.0, 0.0, 6.0)]:
            x = next(x for x in transforms(gimbal=g) if x[0] == "Engine")
            bm = one(parts, x)
            q = x[1].translation.copy()
            need(f"o motor a {g} bate na nave", GV.hits(bm, tree, base, lambda c: (c - q).length < 0.36))
            gap = min(tree.find_nearest(v.co)[3] for v in bm.verts)
            if gap > 0.02:
                PROBLEMS.append(f"o motor fica a {100 * gap:.0f} cm da placa")
            bm.free()
        base.free()


def riding(**pose):
    """O Teiú na sela do Jacaré-açu montado, no sistema dele."""
    return [(f"Teiu:{n}", Tr(P.SEAT) @ m, g) for n, m, g in transforms(legs=0.0, belly=1.0, **pose)]


def check_saddle(parts):
    """Na sela do Jacaré-açu: o anel na junta, as almofadas e o apoio de trás encostando nas telhas, e nada mais, com os painéis dele girando e o Jabuti no
    porto da cabeça."""
    import build_jabuti as BJ
    import jabuti_params as BP
    jac = {n: J.make(n) for n in JP.PIECES if not n.startswith("Adapter")}
    PROBLEMS.extend(J.PROBLEMS)
    allp = {**jac, **{f"Teiu:{n}": parts[n] for n in parts}, **{f"Jabuti:{n}": BJ.make(n) for n in BP.PIECES}}
    me = GV.merged([x for x in riding() if x[0] != "Teiu:BellyRing"], allp)
    tree = BVHTree.FromBMesh(me)
    ring = GV.merged([x for x in riding() if x[0] == "Teiu:BellyRing"], allp)
    fixed = [x for x in J.transforms() if not x[0].startswith("Wing")]
    ship = GV.merged(fixed, allp)
    stree = BVHTree.FromBMesh(ship)
    need("o Teiú atravessa o Jacaré-açu", GV.hits(me, stree, ship))
    need("o anel atravessa a sela", GV.hits(ring, stree, ship))
    gap = min(stree.find_nearest(v.co)[3] for v in ring.verts)
    pads = {}
    for n, m, g in J.transforms():
        if n == "SaddleLatch":
            pads[g] = GV.merged([(n, m, "")], allp)
    under = [v.co for v in me.verts if abs(v.co.z - JP.REST_Z) < 0.35 and abs(v.co.y) < 0.4 and v.co.x > P.SEAT[0]]          # as telhas sobre o apoio
    touch = {**{g: min(tree.find_nearest(v.co)[3] for v in bm.verts) for g, bm in pads.items()}, "apoio de trás": min(stree.find_nearest(q)[3] for q in under)}
    print("Teiú na sela: o anel a %.0f mm da junta; " % (1000 * gap) + ", ".join(f"{g} a {1000 * d:.0f} mm" for g, d in touch.items()))
    for g, d in {**touch, "anel": gap}.items():
        if d > 0.010:
            PROBLEMS.append(f"na sela, {g} fica a {100 * d:.1f} cm")
    for sun in range(0, 360, 30):
        w = GV.merged([x for x in J.transforms(sun=float(sun)) if x[0].startswith("Wing")], allp)
        need(f"os painéis do Jacaré-açu a {sun}° batem no Teiú", GV.hits(w, tree, me))
        w.free()
    jab = GV.merged([(n, Tr((0, 0, JP.MODULES["Head"][0])) @ m, g) for n, m, g in J.jabuti_items()], allp)
    need("o Jabuti no porto bate no Teiú", GV.hits(jab, tree, me))
    print("Teiú na sela: o Jabuti no porto passa a %.0f cm dele" % (100 * min(tree.find_nearest(v.co)[3] for v in jab.verts)))
    for up in (0.25, 0.5, 1.0, 2.0, 4.0):        # soltando: com as portas ainda abertas, ele sai reto para longe
        m2 = me.copy()
        m2.transform(Tr((-up, 0, 0)))
        need(f"ao soltar, a {up} m, bate no Jacaré-açu", GV.hits(m2, stree, ship))
        m2.free()


def check_fairing(parts):
    nose = {n: BU.make(n) for n in ("Unit", "Fairing_A", "Fairing_B")}
    shell = GV.merged([("Unit", Tr((0, 0, -S.PARTS["Unit"][0])), ""), ("Fairing_A", Matrix(), ""), ("Fairing_B", Matrix(), "")], nose)
    tree = BVHTree.FromBMesh(shell)
    a = one(parts, ("Adapter", Matrix(), ""))
    atree = BVHTree.FromBMesh(a)
    seat = Tr(P.sockets("Adapter")["Ship"][0])
    ship = GV.merged([(n, seat @ m, g) for n, m, g in transforms(legs=0.0)], parts)
    need("a nave atravessa o adaptador", GV.hits(ship, atree, a, lambda c: abs(c.z - P.ADAPTER_H) < 0.004))
    gap = min(tree.find_nearest(v.co)[3] for v in ship.verts)
    low = min(atree.find_nearest(v.co)[3] for v in ship.verts if v.co.z < P.ADAPTER_H - 0.05)
    print(f"Teiú na Sucuri: {100 * gap:.0f} cm até a carenagem; {max(v.co.z for v in ship.verts):.1f} m com o adaptador; o bocal a {100 * low:.0f} cm dele")
    if gap < 0.08 or low < 0.10:
        PROBLEMS.append(f"não cabe na carenagem da Sucuri: {gap:.3f} m, bocal a {low:.3f}")
    need("toca na carenagem", GV.hits(ship, tree, shell))


# --- Revisão ----------------------------------------------------------------------------------------------------------------------------------------------------

def put(objs, items, base=Matrix()):
    flip = Matrix.Diagonal((1, -1, 1, 1)) if K.FBX_MIRROR_Y else Matrix()
    out = []
    for name, m, *_ in items:
        o = bpy.data.objects.new("Vista_" + name, objs[name].data)
        o.matrix_world = flip @ base @ m @ flip
        bpy.context.scene.collection.objects.link(o)
        out.append(o)
    return out


def review(objs):
    shoot = G.big_scene(objs)
    gl = P.GROUND + 0.004
    land = Tr((-8.5, 0, gl)) @ R(90, "Y")                    # pousado: a barriga para baixo, o focinho para +X
    fly = Tr((-8.5, 0, 7.0)) @ R(90, "Y")
    ride = Tr((-JP.LENGTH / 2, 0, JP.BOTTOM + 1.6)) @ R(90, "Y")
    base = S.PARTS["Unit"][0]
    seat = Tr((0, 0, base)) @ Tr(P.sockets("Adapter")["Ship"][0])
    ship = [(f"Jacare:{n}", m, g) for n, m, g in J.transforms()]
    sets = {"marte": put(objs, transforms(door=1.0, ladder=1.0), land), "voo": put(objs, transforms(legs=0.0), fly), "abrindo": put(objs, transforms(legs=0.5), fly),
            "sela": put(objs, ship + riding(), ride), "soltando": put(objs, ship + [(n, Tr((-6.0, 0, 5.0)) @ m, g) for n, m, g in riding()], ride),
            "sucuri": put(objs, [(n, seat @ m, g) for n, m, g in transforms(legs=0.0)] + [("Adapter", Tr((0, 0, base)), ""), ("Sucuri:Unit", Matrix(), ""), ("Sucuri:Fairing_B", Tr((0, 0, base)), "")]),
            "explodida": put(objs, [(n, Tr({"Engine": (0, 0, -3.0), "Hatch": (0, 2.0, 0), "Ladder": (1.0, 1.6, 0), "BellyDoor_A": (1.4, 0.9, 0), "BellyDoor_B": (1.4, -0.9, 0), "BellyRing": (2.6, 0, 0)}.get(
                n, (0, (1.6 if "_A" in g else -1.6) * (1 + 0.6 * (n == "LegShin") + 1.1 * (n == "LegFoot")) if g.startswith("Leg") else 0, 0))) @ m, g) for n, m, g in transforms()] + [("Adapter", Tr((0.4, 0, -6.0)), "")], fly)}
    man = artlib.Part("pessoa")                  # uma pessoa de 1,75 m, ao pé da escada
    man.box((0, 0, 0.875), (0.35, 0.5, 1.75), "GlossRed")
    man = man.build()
    man.location = (1.2, -5.2 if K.FBX_MIRROR_Y else 5.2, 0)
    sets["marte"].append(man)
    for g in sets.values():
        for o in g:
            o.hide_render = True
    ground = bpy.data.objects["Ground"].data.materials[0].node_tree.nodes["Principled BSDF"].inputs["Base Color"]
    only = next((a.split("=")[1].split(",") for a in sys.argv if a.startswith("--shots=")), [])
    zr = JP.BOTTOM + 1.6
    sx = JP.SADDLE_Z - JP.LENGTH / 2
    shots = [("marte", (17.0, 17.0, 6.2), (0.0, 0.0, 2.6), 32, 0.0), ("marte_frente", (18.0, -11.0, 4.2), (1.0, 0.0, 2.6), 32, 0.0, "marte"), ("porta", (3.4, 8.4, 5.4), (0.8, 3.0, 3.0), 34, 0.0, "marte"),
             ("pata", (6.6, 9.2, 3.4), (3.1, 3.9, 2.0), 38, 0.0, "marte"), ("cabo", (4.5, 7.4, 2.9), (2.45, 5.35, 2.1), 40, 0.1, "marte"), ("nacele", (6.4, 7.0, 0.9), (3.75, 2.75, 2.2), 38, 0.3, "marte"), ("dorso", (-3.5, 7.5, 11.0), (0.0, 0.0, 4.4), 32, 0.0, "marte"),
             ("traseira", (-17.0, 6.5, 5.0), (-8.0, 0.0, 2.7), 34, 0.1, "marte"), ("cabeca", (15.0, 6.0, 7.0), (6.5, 0.0, 3.6), 34, 0.0, "marte"),
             ("voo", (18.0, 16.0, 11.0), (0.0, 0.0, 6.6), 32, 0.0), ("pata_dobrada", (6.0, 8.0, 9.2), (2.8, 3.0, 7.0), 38, 0.0, "voo"), ("abrindo", (18.0, 16.0, 9.0), (0.0, 0.0, 6.4), 32, 0.0),
             ("sela", (32.0, -32.0, 19.0), (0.0, 0.0, zr + 1.6), 31, 0.0), ("sela_perto", (sx + 11.0, -13.0, zr + 7.0), (sx - 3.0, 0.0, zr + 4.0), 32, 0.0, "sela"),
             ("sela_encaixe", (sx + 4.6, -5.4, zr + 4.6), (sx, 0.0, zr + 3.9), 36, 0.2, "sela"), ("sela_apoio", (JP.REST_Z - 21.0 + 3.0, -5.4, zr + 4.9), (JP.REST_Z - 21.0, 0.0, zr + 3.7), 38, 0.2, "sela"),
             ("soltando", (34.0, -34.0, 22.0), (0.0, 0.0, zr + 4.0), 31, 0.0), ("sucuri", (-12.0, 30.0, 14.0), (0.0, 0.0, 12.8), 30, 0.0), ("explodida", (19.0, 18.0, 12.5), (-0.5, 0.0, 6.0), 30, 0.0)]
    for name, eye, aim, lens, light, *use in shots:
        if only and name not in only:
            continue
        group = sets[use[0] if use else name]
        ground.default_value = (0.42, 0.17, 0.08, 1) if (use[0] if use else name) == "marte" else (0.34, 0.34, 0.34, 1)
        for o in group:
            o.hide_render = False
        shoot(OUT / f"review_teiu_{name}.png", eye, aim, lens, light)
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
        obj.name = name
        for s, (q, yaw) in dict(socks).items():
            artlib.socket(obj, s, q, K.FBX_MIRROR_Y, math.radians(yaw))
        objs[name] = obj
        if save:
            print(f"{name:30s} tri={artlib.triangle_count(obj):7d}  slots={[m.name for m in obj.data.materials]}")
        if save and "--no-export" not in args:
            export(obj)
        for c in obj.children:
            c.name = f"{name}:{c.name}"
    parts = {n: make(n) for n in (*P.PIECES, *P.SHARED)}
    PROBLEMS.extend(encaixe.apart_report(transforms(), parts))
    checks = {"pecas": lambda: [check_part(n, parts[n]) for n in P.PIECES], "patas": lambda: check_legs(parts), "moveis": lambda: check_moving(parts), "sela": lambda: check_saddle(parts),
              "carenagem": lambda: check_fairing(parts)}
    picked = next((a.split("=")[1].split(",") for a in args if a.startswith("--check=")), None)
    for k in picked if picked is not None else checks:
        checks[k]()
    if picked is None or "--review" in args:
        for n in P.PIECES:
            done(P.asset(n), parts[n], P.sockets(n), save=picked is None)
    print("Teiú: chega a Marte com %.0f kg; %.0f m/s no pouso e %.0f na subida; o propelente dela pede %.0f m³, e os tanques têm %.0f" % P.journey())
    if PROBLEMS:
        print("Teiú fora das medidas:\n  " + "\n  ".join(PROBLEMS))
        if "--force" not in args:
            raise SystemExit(1)
    if "--review" in args:
        for n in P.PIECES:                       # as mesmas malhas, pelos nomes das montagens
            objs[n] = objs[f"Teiu:{n}"] = objs[P.asset(n)]
        for n in P.SHARED:
            done(f"Teiu:{n}", parts[n], save=False)
            objs[n] = objs[f"Teiu:{n}"]
        ship = {n: J.make(n) for n in JP.PIECES if not n.startswith("Adapter")}
        for n, part in ship.items():
            done(f"Jacare:{n}", part, save=False)
        for n in ("Unit", "Fairing_B"):
            done(f"Sucuri:{n}", BU.make(n), save=False)
        review(objs)


if __name__ == "__main__":
    main()
