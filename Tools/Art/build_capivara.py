"""Gera as peças da Capivara, o rebocador entre a Terra e a Lua (SM_Capivara_*), e exporta um FBX por peça em Intermediate/Art/.

    blender -b -P Tools/Art/build_capivara.py               # só os FBX
    blender -b -P Tools/Art/build_capivara.py -- --review   # FBX e Intermediate/Art/Imagens/revisao/naves/capivara/review_capivara_*.png (--shots=a,b escolhe)

Confere o encaixe de cada peça, os motores e o adaptador, os radiadores e os painéis abrindo e girando, as antenas girando, as naves que se prendem
no dorso (o Jabuti e o Quero-quero Lunar) em cada berço, sozinhas e lado a lado, e a nave dobrada na carenagem da Sucuri. Medidas em
capivara_params.py; regras em docs/Arte/ContratoDeModelagem.md, seção Capivara.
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
import build_jabuti as BJ  # noqa: E402
import build_quero_lunar as BQ  # noqa: E402
import build_rocket_parts as G  # noqa: E402
import build_ship_concepts as SC  # noqa: E402
import build_sucuri as BU  # noqa: E402
import capivara_params as P  # noqa: E402
import encaixe  # noqa: E402
import jabuti_params as JP  # noqa: E402
import kestrel9_params as K  # noqa: E402
import quero_lunar_params as QP  # noqa: E402
import ship_props as X  # noqa: E402
import sucuri_params as S  # noqa: E402
from build_kestrel9 import export  # noqa: E402
from lab_props import solid_lathe  # noqa: E402

OUT = B.OUT
TAU = 2 * math.pi
polar = X.polar
PROBLEMS = []
Tr = Matrix.Translation
rr = SC.shape(P.PROFILE)
BAND_A = ((-1.15, -0.75), (-0.20, 0.20), (0.75, 1.15))         # as juntas da folha, na dobradiça de dentro dela
BAND_B = ((-0.70, -0.25), (0.25, 0.70))                         # as do casco, ou da ponta da folha de dentro, entre as dela


def R(a, ax):
    return Matrix.Rotation(math.radians(a), 4, ax)


def rad(a):
    return math.radians(a)


# --- O corpo ---------------------------------------------------------------------------------------------------------------------------------------

def hull(p, rng):
    """O barril: a traseira curva, a pele em anéis com a faixa da empresa, a manta da barriga, o focinho preto e o encaixe principal."""
    z1 = P.PROFILE[2][0]
    p.lathe([(rr(z1 * k / 16), z1 * k / 16) for k in range(17)], "Body", 128)
    X.skin(p, rr, z1, 15.2, "Body", rng, 0.9, [(6.55, 7.65, "Livery"), (6.40, 6.55, "Accent"), (7.65, 7.80, "Accent")], 128, vertical=10)
    p.lathe([(rr(15.2), 15.2), (rr(15.6), 15.6), (P.PROFILE[-1][1], P.NOSE_Z)], "GlossBlack", 96)
    p.lathe([(P.PROFILE[-1][1], P.NOSE_Z), (0.0, P.NOSE_Z)], "Metal", 48)
    X.dock(p, P.NOSE_Z, P.DOCK_R)
    X.blanket(p, rr, 2.6, 12.4, rng, "Foil", 10, 4, 0.02, math.pi - 1.0, math.pi + 1.0)
    for a in P.EYE_YAWS:                         # os olhos: as câmeras do encontro
        X.window(p, rr, rad(a), P.EYE_Z, 0.30, "GlossBlack")
    for a in (-12.0, 12.0):                      # os faróis entre os olhos, que iluminam a nave que chega
        X.on(p, rr, rad(a), P.EYE_Z - 0.45, lambda: (p.box((0.02, 0, 0), (0.06, 0.20, 0.14), "Metal"), p.box((0.052, 0, 0), (0.008, 0.16, 0.10), "LightPanel")))
    for a in P.NOSE_RCS_YAWS:                    # as narinas: os jatos do focinho
        X.rcs(p, rr, rad(a), P.NOSE_RCS_Z, 1.3)
    for a in P.AFT_RCS_YAWS:
        X.rcs(p, rr, rad(a), P.AFT_RCS_Z, 1.6)
    for s in (-1, 1):                            # os corrimãos do dorso, por fora dos berços
        X.handrail(p, [polar(rr(z) + 0.01, s * 0.55, z) for z in (3.0, 6.0, 9.6, 13.2)], X.radial, off=0.07)


def aft(p):
    """A traseira: o anel que assenta no adaptador, a placa funda dos motores e a estrutura de empuxo sob ela."""
    r0, h = P.PLATE
    plate = lambda r: h - 0.03 + 0.05 * (1 - r / r0)  # noqa: E731
    p.lathe([(P.PROFILE[0][1], 0.0), (r0, 0.0)], "Metal", 96)
    p.lathe([(r0, 0.0), (r0, plate(r0)), (0.0, plate(0.0))], "Dark", 96)
    for k in range(24):                          # os parafusos da separação
        t = TAU * (k + 0.5) / 24
        p.tube(polar(2.28, t, 0.03), polar(2.31, t, 0.03), 0.014, "Dark", 6, caps=True, smooth=False)
    for a in P.ENGINE_YAWS:                      # o anel de cada motor na placa, e as linhas de propelente que chegam a ele
        c = polar(P.ENGINE_AT, rad(a), plate(P.ENGINE_AT))
        p.transformed(Tr(c), lambda: solid_lathe(p, [(0.0, -0.01), (0.34, -0.01), (0.34, 0.05), (0.0, 0.05)], "Metal", 40))
        for d in (-1, 1):
            q = Vector(polar(P.ENGINE_AT + 0.42, rad(a + d * 14), 0.0))
            q.z = plate(q.xy.length) - 0.01
            p.tube(q, q + Vector((0, 0, 0.07)), 0.07, "GlossSilver", 16, caps=True)
    p.transformed(Tr((0, 0, plate(0.0))), lambda: solid_lathe(p, [(0.0, -0.03), (0.17, -0.03), (0.20, 0.0), (0.20, 0.05), (0.0, 0.05)], "Metal", 40))
    for k in range(4):                           # as nervuras da placa, entre os motores: do cubo do meio até a parede
        t = TAU * k / 4
        p.beam(polar(0.12, t, plate(0.12) + 0.01), polar(r0, t, plate(r0) + 0.01), 0.06, "Metal", height=0.05, up=(0, 0, 1))


def cradles(p):
    """Os três berços do dorso: a placa sobre os pés, as caixas das travas nos cantos, as luzes do encontro e o encaixe no meio."""
    w, L, t = P.CRADLE
    for zc in P.CRADLE_Z:
        def build():
            p.box((0.38, 0.0, 0.0), (t, w, L), "Metal")
            p.box((0.481, 0.0, 0.0), (0.004, w - 0.30, L - 0.30), "Dark")
            for y in (-1.15, -0.40, 0.40, 1.15):     # os pés, até o casco curvo
                for dz in (-1.50, 1.50):
                    drop = P.R - math.sqrt(P.R * P.R - y * y) + (P.R - rr(zc + dz))
                    p.box((0.14 - drop / 2, y, dz), (0.48 + drop, 0.16, 0.16), "Metal")
            for y in (-1.15, 1.15):              # as caixas das travas, que firmam a nave presa
                for dz in (-1.50, 1.50):
                    p.box((0.60, y, dz), (0.24, 0.30, 0.25), "Accent")
                    p.box((0.725, y, dz), (0.01, 0.20, 0.15), "Dark")
            for y, dz in ((-1.05, 0.0), (1.05, 0.0), (0.0, -1.45), (0.0, 1.45)):      # as luzes do encontro, na beira da placa
                p.box((0.49, y, dz), (0.02, 0.14 if y else 0.30, 0.30 if y else 0.14), "LightPanel")
            p.box((0.53, 0.75, -1.10), (0.10, 0.42, 0.32), "GlossWhite")          # o engate de força e dados da nave presa
            for k in range(3):
                p.tube((0.58, 0.62 + 0.13 * k, -1.10), (0.62, 0.62 + 0.13 * k, -1.10), 0.035, ("Accent", "Livery", "Dark")[k], 12, caps=True)
            p.transformed(Tr((0.48, 0.0, 0.0)) @ R(90, "Y"), lambda: X.dock(p, 0.0, P.DOCK_R))
        X.on(p, lambda z: P.R, 0.0, zc, build)


def radiator_mounts(p):
    """As dobradiças dos radiadores no casco: a chapa, os suportes e as juntas entre as da folha, com o pino."""
    off = P.HINGE_R - P.R
    for _, a in P.RADIATOR_SIDES:
        for zc in P.RADIATOR_Z:
            def build():
                h = P.RADIATOR_H
                p.box((0.0, 0.0, 0.0), (0.06, 0.34, h - 0.04), "Metal")
                for z0, z1 in P_BANDS_B():
                    p.box((off * 0.5, 0.0, (z0 + z1) / 2), (off + 0.04, 0.12, z1 - z0), "Metal")
                    p.tube((off, 0, z0), (off, 0, z1), 0.05, "Accent", 20, caps=True)
                p.tube((off, 0, -h / 2 + 0.03), (off, 0, h / 2 - 0.03), 0.022, "GlossSilver", 12, caps=True)
                for y in (-0.12, 0.12):          # a linha do líquido que esfria, do casco à folha
                    p.tube((0.0, y, -h / 2 + 0.10), (0.0, y, h / 2 - 0.10), 0.025, "GlossSilver", 10, caps=True)      # rente ao casco: a folha dobrada passa por cima
            X.on(p, lambda z: P.R, rad(a), zc, build)


def P_BANDS_B():
    return BAND_B


def ear_masts(p):
    """Os mastros das orelhas: o pé no casco, o tubo e o garfo onde a antena gira."""
    for k, a in enumerate(P.EAR_YAWS):
        r0 = rr(P.EAR_Z)
        tip = P.EAR_MAST
        def build():
            p.tube((-0.10, 0, 0), (tip - 0.10, 0, 0), 0.07, "Metal", 18, caps=True)
            p.tube((-0.05, 0, 0), (0.06, 0, 0), 0.14, "Accent", 24, caps=True)
            p.box((tip - 0.17, 0.0, 0.0), (0.06, 0.12, 0.26), "Metal")         # a travessa do garfo, na ponta do tubo
            for s in (-1, 1):
                p.box((tip - 0.06, 0.0, s * 0.11), (0.20, 0.12, 0.04), "Metal")
            p.tube((tip, 0, -0.13), (tip, 0, 0.13), 0.025, "GlossSilver", 12, caps=True)
        p.transformed(Tr(polar(r0, rad(a), P.EAR_Z)) @ R(a, "Z"), build)


def wing_mounts(p):
    """Os garfos dos painéis em leque, atrás: a chapa no casco, as vigas e as juntas em volta do olhal do braço."""
    for a in P.WING_YAWS:
        t = rad(a)
        y = Vector((-math.sin(t), math.cos(t), 0))
        r, z = rr(P.WING_Z), P.WING_Z
        p.box(polar(r + 0.02, t, z), (0.08, 0.44, 0.40), "Metal", rotation_z=t)
        for q in (-1, 1):
            p.beam(Vector(polar(r, t, z)) + y * q * 0.135, Vector(polar(P.WING_R + 0.05, t, z)) + y * q * 0.135, 0.05, "Metal", height=0.16)
            p.tube(Vector(polar(P.WING_R, t, z)) + y * q * 0.10, Vector(polar(P.WING_R, t, z)) + y * q * 0.18, 0.06, "Accent", 20, caps=True)


def fill_port(p):
    """O engate de abastecimento, na barriga: por ele a Capivara recebe metano e oxigênio de um tanque em órbita."""
    def build():
        p.box((0.02, 0, 0), (0.06, 0.90, 0.60), "Metal")
        p.box((0.055, 0, 0), (0.01, 0.80, 0.50), "Dark")
        for y, slot in ((-0.22, "GlossSilver"), (0.22, "Accent")):
            p.tube((0.05, y, 0), (0.16, y, 0), 0.09, slot, 20, caps=True)
            p.tube((0.16, y, 0), (0.19, y, 0), 0.075, "Dark", 20, caps=True)
        p.box((0.065, 0, 0.24), (0.01, 0.50, 0.06), "Livery")
    X.on(p, rr, math.pi, P.FILL_Z, build)


def body(p):
    rng = B.seeded("capivara")
    hull(p, rng)
    aft(p)
    cradles(p)
    radiator_mounts(p)
    ear_masts(p)
    wing_mounts(p)
    fill_port(p)


def engine(p):
    X.engine(p, P.ENGINE[0], P.ENGINE[1], (0.0, 0.0, 0.0), 4, True)


def adapter(p):
    """O adaptador, que fica no foguete: o cone curto do suporte da Sucuri até a traseira da nave, com as nervuras, o anel de separação e as molas."""
    H = P.ADAPTER_H
    r0, r1 = P.ADAPTER_R
    rng = B.seeded("adaptador-capivara")
    rf = lambda z: r0 + (r1 - r0) * (z + H) / H  # noqa: E731
    solid_lathe(p, [(1.96, -H), (2.24, -H), (2.24, -H + 0.10), (1.96, -H + 0.10)], "Metal", 96)
    for z0, z1, slot in ((-H + 0.10, -H + 0.50, "Body"), (-H + 0.50, -H + 0.62, "Accent"), (-H + 0.62, -0.30, "GlossWhite"), (-0.30, -0.10, "Livery")):
        p.lathe([(rf(z0), z0), (rf(z1), z1)], slot, 96, panel=rng.random())
    p.lathe([(rf(-0.10) - 0.08, -0.10), (rf(-H + 0.10) - 0.08, -H + 0.10)], "Dark", 96)            # por dentro
    solid_lathe(p, [(1.95, -0.10), (r1, -0.10), (r1, 0.0), (1.95, 0.0)], "Metal", 96)               # o anel de separação, onde a nave assenta
    for k in range(24):
        t = TAU * (k + 0.5) / 24
        p.tube(polar(r1 - 0.01, t, -0.05), polar(r1 + 0.015, t, -0.05), 0.014, "Dark", 6, caps=True, smooth=False)
        p.beam(polar(rf(-H + 0.12) + 0.004, t, -H + 0.12), polar(rf(-0.12) + 0.004, t, -0.12), 0.05, "Metal", height=0.03, up=(math.cos(t), math.sin(t), 0))
    for k in range(4):                           # as molas que empurram a nave para longe, por dentro do anel
        t = TAU * k / 4
        p.box(polar(2.05, t, -0.20), (0.18, 0.22, 0.20), "Accent", rotation_z=t)
        p.tube(polar(2.05, t, -0.10), polar(2.05, t, -0.002), 0.045, "GlossSilver", 14, caps=True)
    X.on(p, rf, 0.0, -1.2, lambda: (p.box((0.02, 0, 0), (0.05, 0.36, 0.50), "Metal"), p.box((0.05, 0, 0.10), (0.02, 0.24, 0.18), "Dark")))     # o umbilical da nave


def radiator(far):
    """Uma folha do radiador: as juntas da dobradiça na origem (eixo Z), a chapa até +X com os canais e os coletores, e, na de dentro, as juntas da
    ponta, um pouco para +Y, onde a de fora gira."""
    def build(p):
        W, h = P.RADIATOR_W, P.RADIATOR_H
        for z0, z1 in BAND_A:
            p.tube((0, 0, z0), (0, 0, z1), 0.05, "Accent", 20, caps=True)
            p.box((0.075, 0, (z0 + z1) / 2), (0.11, 0.05, z1 - z0), "Metal")
        p.box(((0.10 + W) / 2, 0, 0), (W - 0.10, 0.04, h), "GlossWhite")
        for x in (0.15, W - 0.05):              # os coletores das duas pontas, nas duas faces
            for y in (-0.03, 0.03):
                p.tube((x, y, -h / 2 + 0.04), (x, y, h / 2 - 0.04), 0.018, "GlossSilver", 10, caps=True)
        for k in range(16):                     # os canais do líquido, por fora da chapa
            z = -h / 2 + 0.10 + (h - 0.20) * k / 15
            for y in (-0.024, 0.024):
                p.tube((0.17, y, z), (W - 0.07, y, z), 0.007, "Metal", 6)
        for z in (-h / 2 + 0.015, h / 2 - 0.015):   # a moldura
            p.box(((0.10 + W) / 2, 0, z), (W - 0.10, 0.06, 0.03), "Metal")
        p.box((W - 0.015, 0, 0), (0.03, 0.06, h), "Metal")
        p.box((0.115, 0, 0), (0.03, 0.06, h), "Metal")
        if far:
            o = P.LEAF_OFF
            for z0, z1 in BAND_B:
                p.box((W + 0.03, o / 2, (z0 + z1) / 2), (0.08, o + 0.06, z1 - z0), "Metal")
                p.tube((W + 0.06, o, z0), (W + 0.06, o, z1), 0.05, "Accent", 20, caps=True)
            p.tube((W + 0.06, o, -h / 2 + 0.03), (W + 0.06, o, h / 2 - 0.03), 0.022, "GlossSilver", 12, caps=True)
    return build


def ear(p):
    """A orelha: a junta que gira em Z na ponta do mastro, o braço e a antena, que olha para +X."""
    p.tube((0, 0, -0.07), (0, 0, 0.07), 0.065, "Accent", 24, caps=True)
    p.tube((0.0, 0, 0), (0.12, 0, 0), 0.05, "Metal", 16, caps=True)
    X.dish(p, Tr((0.30, 0.0, 0.0)) @ R(90, "Y"), P.EAR_DISH, 0.20)


def wing_arm(p):
    X.fan_arm(p, P.ARM, P.FAN_R)


def wing_gore(p):
    X.fan_gore(p, B.seeded("gomo-capivara"), P.FAN_R, P.GORES)


MAKE = {"Body": body, "Engine": engine, "Adapter": adapter, "RadiatorInner": radiator(True), "RadiatorOuter": radiator(False), "Ear": ear,
        "WingArm": wing_arm, "WingGore": wing_gore}


def make(name):
    part = artlib.Part(P.asset(name))
    MAKE[name](part)
    return part


# --- Montagem -------------------------------------------------------------------------------------------------------------------------------------------

def radiator_at(sock, u):
    """As matrizes das duas folhas de um radiador, de 0 (dobradas sobre a barriga) a 1 (abertas). No lado A (+Y), a folha vai virada (180° em X),
    para as duas dobrarem uma sobre a outra por fora do casco nos dois lados."""
    q, yaw = P.sockets("Body")[sock]
    side = sock[len("Radiator_")]
    f1 = (90.0 if side == "A" else -90.0) * (1 - u)
    inner = Tr(q) @ R(yaw, "Z") @ R(f1, "Z") @ (R(180, "X") if side == "A" else Matrix())
    outer = inner @ Tr(P.sockets("RadiatorInner")["Leaf"][0]) @ R(180.0 * (1 - u), "Z")
    return inner, outer


def transforms(radiators=1.0, unfold=1.0, opened=1.0, sun=0.0, ears=0.0):
    """[(peça, matriz, grupo)] da nave, com z = 0 na traseira. `radiators`, `unfold` (os braços dos leques) e `opened` (os gomos): de 0 a 1;
    `sun`: graus que os leques giram em volta do braço; `ears`: graus que as antenas giram."""
    out = [("Body", Matrix(), "Body")]
    for sock, (q, yaw) in P.sockets("Body").items():
        if sock.startswith("Engine_"):
            out.append(("Engine", Tr(q), sock))
        elif sock.startswith("Radiator_"):
            a, b = radiator_at(sock, radiators)
            out += [("RadiatorInner", a, sock), ("RadiatorOuter", b, sock)]
        elif sock.startswith("Ear_"):
            out.append(("Ear", Tr(q) @ R(yaw + (ears if sock == "Ear_1" else -ears), "Z"), sock))
        elif sock.startswith("Wing_"):
            arm = Tr(q) @ R(yaw, "Z") @ R(-90.0 * (1 - unfold), "Y") @ R(sun if sock == "Wing_A" else -sun, "X")
            out.append(("WingArm", arm, sock))
            for k in range(P.GORES):
                c, _ = P.sockets("WingArm")[f"Gore_{k:02d}"]
                out.append(("WingGore", arm @ Tr(c) @ R(180.0 + 360.0 / P.GORES * k * opened, "Z"), sock))
    return out


GUESTS = {"Jabuti": (BJ, JP, JP.SERVICE_H + JP.CAPSULE_H, lambda: BJ.transforms()), "QueroLunar": (BQ, QP, QP.CABIN_TOP, lambda: BQ.transforms(legs=0.0))}


def guest_at(k):
    """A matriz de uma nave presa no berço k (0 a 2): o encaixe dela de frente para o do berço, com o eixo dela para −X."""
    return lambda dz: Tr((P.CRADLE_TOP + P.DOCK_GAP + dz, 0.0, P.CRADLE_Z[k])) @ R(-90, "Y")


def guest_items(name, k):
    mod, par, dz, tf = GUESTS[name]
    m = guest_at(k)(dz)
    return [(f"{name}:{n}", m @ t, f"{name}_{k}") for n, t, _ in tf()]


# --- Conferências ---------------------------------------------------------------------------------------------------------------------------------------

def check_part(name, part):
    PROBLEMS.extend(encaixe.report(part) + encaixe.loose_ends(part))
    vs = [v.co for v in part.bm.verts]
    lo, hi = min(v.z for v in vs), max(v.z for v in vs)
    wide = max(math.hypot(v.x, v.y) for v in vs)
    far = max(v.x for v in vs)
    ok = {"Body": abs(lo) < 0.005 and abs(hi - P.NOSE_Z - P.DOCK_TOP) < 0.03, "Engine": abs(lo + P.ENGINE_DROP) < 0.01 and hi < 0.05,
          "Adapter": abs(lo + P.ADAPTER_H) < 0.005 and abs(hi) < 0.005 and wide < P.ADAPTER_R[1] + 0.03,
          "RadiatorInner": abs(far - P.RADIATOR_W - 0.11) < 0.01, "RadiatorOuter": abs(far - P.RADIATOR_W) < 0.01,
          "Ear": far < 0.30 + P.EAR_DISH, "WingArm": abs(far - P.ARM - 0.286) < 0.01, "WingGore": wide < P.FAN_R + 0.04}[name]
    if not ok:
        PROBLEMS.append(f"{part.name}: z de {lo:.3f} a {hi:.3f}, raio {wide:.3f}, até x = {far:.3f}")


def near_dock(k):
    """Os pontos do encontro de dois encaixes no berço k: ali as pétalas se cruzam e os anéis macios se tocam, como devem."""
    zc = P.CRADLE_Z[k]
    return lambda q: P.CRADLE_TOP - 0.02 < q.x < P.CRADLE_TOP + P.DOCK_GAP + 0.20 and math.hypot(q.y, q.z - zc) < P.DOCK_R * 1.15


def check_all(parts, guests):
    def need(what, bad):
        if bad:
            PROBLEMS.append(f"{what}: {bad}")
    allp = {**parts, **guests}
    base = GV.merged([("Body", Matrix(), "")], parts)
    btree = BVHTree.FromBMesh(base)
    for sock, (q, yaw) in P.sockets("Body").items():     # os motores encostam na placa, sem atravessar
        if sock.startswith("Engine_"):
            e = GV.merged([("Engine", Tr(q), "")], parts)
            gap = min(btree.find_nearest(v.co)[3] for v in e.verts)
            need(f"o motor {sock} atravessa a placa", GV.hits(e, btree, base, lambda c, q=Vector(q): (c - q).length < 0.40))
            if gap > 0.02:
                PROBLEMS.append(f"o motor {sock} fica a {100 * gap:.0f} cm da placa")
            e.free()
    ad = GV.merged([("Adapter", Matrix(), "")], parts)
    ship = GV.merged([x for x in transforms(0.0, 0.0, 0.0) if x[0] in ("Body", "Engine")], parts)
    gap = min(BVHTree.FromBMesh(ship).find_nearest(v.co)[3] for v in ad.verts if v.co.z > -0.005)
    need("a nave atravessa o adaptador", GV.hits(ship, BVHTree.FromBMesh(ad), ad, lambda c: abs(c.z) < 0.004))
    nozzle = min(BVHTree.FromBMesh(ad).find_nearest(v.co)[3] for v in ship.verts if v.co.z < -0.05)
    print(f"Capivara: o adaptador encosta a {100 * gap:.1f} cm da traseira; os bocais passam a {100 * nozzle:.0f} cm dele")
    if gap > 0.005:
        PROBLEMS.append(f"a nave não assenta no adaptador: {gap:.3f} m")
    if nozzle < 0.15:
        PROBLEMS.append(f"os bocais passam a {nozzle:.3f} m do adaptador")
    ship.free()
    ad.free()

    # os radiadores abrindo: cada folha contra o casco e contra as outras folhas
    for u in [k / 12 for k in range(13)]:
        items = transforms(u, 0.0, 0.0)
        for side in "AB":
            for k in range(len(P.RADIATOR_Z)):
                sock = f"Radiator_{side}{k + 1}"
                hinge = Vector(P.sockets("Body")[sock][0])
                a, b = [GV.merged([x], parts) for x in items if x[2] == sock]
                leaf2 = Vector((radiator_at(sock, u)[0] @ Vector(P.sockets("RadiatorInner")["Leaf"][0])))
                at_hinge = lambda c, h=hinge: math.hypot(c.x - h.x, c.y - h.y) < 0.09        # noqa: E731
                at_leaf = lambda c, h=leaf2: math.hypot(c.x - h.x, c.y - h.y) < 0.09        # noqa: E731
                need(f"radiador {sock} {100 * u:.0f}% aberto, a folha de dentro bate no casco", GV.hits(a, btree, base, at_hinge))
                need(f"radiador {sock} {100 * u:.0f}% aberto, a folha de fora bate no casco", GV.hits(b, btree, base))
                need(f"radiador {sock} {100 * u:.0f}% aberto, as duas folhas se cruzam", GV.hits(b, BVHTree.FromBMesh(a), a, at_leaf))
                a.free()
                b.free()
    # os leques abrindo e girando, contra a nave com os radiadores abertos
    full = GV.merged([x for x in transforms(1.0, 0.0, 0.0) if not x[2].startswith("Wing_")], parts)
    ftree = BVHTree.FromBMesh(full)
    for unfold, opened, sun in [(k / 10, 0.0, 0.0) for k in range(11)] + [(1.0, k / 6, 0.0) for k in range(1, 7)] + [(1.0, 1.0, s) for s in (30.0, 60.0, 90.0, 135.0, 180.0, -45.0, -90.0)]:
        for sock in ("Wing_A", "Wing_B"):
            q0 = Vector(P.sockets("Body")[sock][0])
            wing = GV.merged([x for x in transforms(1.0, unfold, opened, sun) if x[2] == sock], parts)
            need(f"leque {sock}, braço {100 * unfold:.0f}%, gomos {100 * opened:.0f}%, giro {sun:.0f}°, bate na nave",
                 GV.hits(wing, ftree, full, lambda c: (c - q0).length < 0.30))
            wing.free()
    full.free()
    # as antenas girando
    for ears in (-60.0, -30.0, 30.0, 60.0):
        e = GV.merged([x for x in transforms(ears=ears) if x[0] == "Ear"], parts)
        need(f"as antenas a {ears:.0f}° batem no casco", GV.hits(e, btree, base, lambda c: math.hypot(c.x, c.y) < rr(P.EAR_Z) + P.EAR_MAST + 0.08))
        e.free()
    # as naves presas no dorso, com tudo aberto: cada uma em cada berço, e duas lado a lado
    open_ship = GV.merged(transforms(1.0, 1.0, 1.0, 0.0), parts)
    otree = BVHTree.FromBMesh(open_ship)
    fits = {}
    for name in GUESTS:
        for k in range(3):
            g = GV.merged(guest_items(name, k), allp)
            bad = GV.hits(g, otree, open_ship, near_dock(k))
            fits[(name, k)] = not bad
            print(f"Capivara: {name} no berço {k + 1}: {'cabe' if not bad else 'bate em ' + str(bad[:2])}")
            g.free()
    for (n1, k1), (n2, k2) in [((a, i), (b, j)) for a in GUESTS for b in GUESTS for i, j in ((0, 1), (1, 2), (0, 2))]:
        if not (fits[(n1, k1)] and fits[(n2, k2)]):
            continue
        g1, g2 = GV.merged(guest_items(n1, k1), allp), GV.merged(guest_items(n2, k2), allp)
        bad = GV.hits(g1, BVHTree.FromBMesh(g2), g2)
        print(f"Capivara: {n1} no berço {k1 + 1} e {n2} no {k2 + 1}: {'cabem' if not bad else 'batem'}")
        g1.free()
        g2.free()
    open_ship.free()
    base.free()
    # a nave dobrada na carenagem da Sucuri, sobre o adaptador
    nose = {n: BU.make(n) for n in ("Unit", "Fairing_A", "Fairing_B")}
    shell = GV.merged([("Unit", Tr((0, 0, -S.PARTS["Unit"][0])), ""), ("Fairing_A", Matrix(), ""), ("Fairing_B", Matrix(), "")], nose)
    tree = BVHTree.FromBMesh(shell)
    up = Tr((0, 0, P.ADAPTER_H))
    whole = GV.merged([(n, up @ m, g) for n, m, g in transforms(0.0, 0.0, 0.0)] + [("Adapter", up, "")], parts)
    wide = max(math.hypot(v.co.x, v.co.y) for v in whole.verts)
    gap = min(tree.find_nearest(v.co)[3] for v in whole.verts if v.co.z > 0.12)
    top = max(v.co.z for v in whole.verts)
    print(f"Capivara na Sucuri: raio de {wide:.2f} m dobrada; a menor folga até a carenagem é de {100 * gap:.0f} cm; ela tem {top:.2f} m com o adaptador "
          f"(o trecho reto vai a {S.FAIRING_CYL:.1f})")
    if gap < 0.08:
        PROBLEMS.append(f"não cabe na carenagem da Sucuri: folga de {gap:.3f} m")
    need("o adaptador ou a nave tocam na carenagem", GV.hits(whole, tree, shell, lambda q: abs(q.z) < 0.03 and math.hypot(q.x, q.y) < 2.26))
    whole.free()
    shell.free()
    return nose, fits


# --- Revisão -----------------------------------------------------------------------------------------------------------------------------------------------

def put(objs, items, base=Matrix()):
    flip = Matrix.Diagonal((1, -1, 1, 1)) if K.FBX_MIRROR_Y else Matrix()
    out = []
    for name, m, *_ in items:
        o = bpy.data.objects.new("Vista_" + name, objs[name if ":" in name else P.asset(name)].data)
        o.matrix_world = flip @ base @ m @ flip
        bpy.context.scene.collection.objects.link(o)
        out.append(o)
    return out


def review(objs, fits):
    shoot = G.big_scene(objs)
    lie = Tr((0, 0, P.R + 1.6)) @ R(180, "X") @ R(90, "Y") @ Tr((0, 0, -8.0))           # deitada, como num estudo: o dorso para cima, o focinho para +X
    H = S.PARTS["Unit"][0]
    guests = (guest_items("QueroLunar", 0) if fits[("QueroLunar", 0)] else []) + (guest_items("Jabuti", 2) if fits[("Jabuti", 2)] else [])     # um par que cabe

    def boom(n, g):
        if g.startswith("Radiator_"):
            q, yaw = P.sockets("Body")[g]
            return Vector((q[0], q[1], 0)).normalized() * (2.0 if n == "RadiatorInner" else 3.5)
        if g.startswith(("Ear", "Wing")):
            q = Vector(P.sockets("Body")[g][0])
            return Vector((q.x, q.y, 0)).normalized() * 2.0
        return {"Engine": Vector((0, 0, -3.0))}.get(n, Vector())
    sets = {"nave": put(objs, transforms(), lie), "dobrada": put(objs, transforms(0.0, 0.0, 0.0), lie), "abrindo": put(objs, transforms(0.5, 0.5, 0.3), lie),
            "carga": put(objs, transforms() + guests, lie),
            "sucuri": put(objs, [(n, Tr((0, 0, P.ADAPTER_H)) @ m, g) for n, m, g in transforms(0.0, 0.0, 0.0)] + [("Adapter", Tr((0, 0, P.ADAPTER_H)), "")], Tr((0, 0, H)))
            + put(objs, [("Sucuri:Unit", Matrix(), ""), ("Sucuri:Fairing_B", Tr((0, 0, H)), "")]),
            "explodida": put(objs, [(n, Tr(boom(n, g)) @ m, g) for n, m, g in transforms(1.0, 1.0, 1.0)] + [("Adapter", Tr((0, 0, -5.5)), "")], lie)}
    for g in sets.values():
        for o in g:
            o.hide_render = True
    only = next((a.split("=")[1].split(",") for a in sys.argv if a.startswith("--shots=")), [])
    zl = P.R + 1.6
    shots = [("nave", (18.0, -24.0, 16.0), (0.0, 0.0, zl), 30, 0.0), ("dorso", (6.0, -9.0, zl + 9.0), (2.0, 0.0, zl + 2.5), 34, 0.1, "nave"),
             ("focinho", (13.5, -5.5, zl + 3.0), (7.6, 0.0, zl + 0.6), 36, 0.1, "nave"), ("traseira", (-14.0, -6.0, zl + 1.0), (-8.0, 0.0, zl), 34, 0.3, "nave"),
             ("radiadores", (0.0, -14.0, zl + 6.0), (0.0, -5.0, zl), 32, 0.1, "nave"), ("leque", (-9.0, -10.0, zl + 6.0), (-6.0, -4.5, zl + 1.5), 34, 0.1, "nave"),
             ("dobrada", (14.0, -14.0, 10.0), (0.0, 0.0, zl), 32, 0.0), ("dobrada_barriga", (6.0, -11.0, 0.8), (0.0, 0.0, zl - 1.5), 30, 0.2, "dobrada"),
             ("abrindo", (16.0, -16.0, 12.0), (0.0, 0.0, zl), 30, 0.0), ("carga", (22.0, -26.0, 20.0), (0.0, 0.0, zl + 3.0), 30, 0.0),
             ("sucuri", (30.0, 34.0, 18.0), (0.0, 0.0, 12.0), 30, 0.0), ("explodida", (20.0, -26.0, 16.0), (0.0, 0.0, zl), 30, 0.0),
             ("dobradica", (-0.4, -5.2, zl + 1.4), (-1.65, -3.1, zl), 45, 0.2, "nave"), ("dobradica_fechada", (-0.6, -5.0, zl - 0.6), (-1.65, -3.1, zl - 0.8), 45, 0.2, "dobrada"),
             ("garfo", (-4.2, -5.4, zl + 3.2), (-6.0, -2.9, zl + 1.6), 45, 0.2, "nave"), ("orelha", (7.6, 4.8, zl + 3.2), (6.0, 2.5, zl + 1.9), 45, 0.2, "nave"),
             ("pes", (1.6, -4.8, zl + 3.6), (-0.8, -1.3, zl + 3.0), 40, 0.2, "nave")]
    for name, eye, aim, lens, light, *use in shots:
        if only and name not in only:
            continue
        group = sets[use[0] if use else name]
        for o in group:
            o.hide_render = False
        shoot(OUT / f"review_capivara_{name}.png", eye, aim, lens, light)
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
        print(f"{name:30s} tri={artlib.triangle_count(obj):7d}  slots={[m.name for m in obj.data.materials]}")
        if save and "--no-export" not in args:
            export(obj)
        for c in obj.children:
            c.name = f"{name}:{c.name}"
    parts = {n: make(n) for n in P.PIECES}
    PROBLEMS.extend(encaixe.apart_report(transforms(), parts))
    for n, part in parts.items():
        check_part(n, part)
    guests = {}
    for gname, (mod, par, _, _) in GUESTS.items():
        for n in par.PIECES:
            guests[f"{gname}:{n}"] = mod.make(n)
    nose, fits = check_all(parts, guests)
    for n, part in parts.items():
        done(P.asset(n), part, P.sockets(n))
    for n, part in nose.items():                # a ponta da Sucuri e as naves presas, só para as imagens
        done(f"Sucuri:{n}", part, save=False)
    for n, part in guests.items():
        done(n, part, save=False)
    m = P.MASS
    print(f"Capivara: {P.NOSE_Z + P.DOCK_TOP:.2f} m, {m['dry'] / 1000:.0f} t vazia e {m['propellant'] / 1000:.0f} t de propelente; {P.delta_v():.0f} m/s sem carga, "
          f"{P.delta_v(27200):.0f} com um Jabuti; propelente {P.tank_volume()[0]:.0f} m³ em {P.tank_volume()[1]:.0f}")
    if PROBLEMS:
        print("Capivara fora das medidas:\n  " + "\n  ".join(PROBLEMS))
        if "--force" not in args:
            raise SystemExit(1)
    if "--review" in args:
        review(objs, fits)


if __name__ == "__main__":
    main()
