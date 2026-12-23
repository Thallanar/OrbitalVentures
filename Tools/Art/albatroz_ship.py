"""A nave do Albatroz, redesenhada em 21/12/2026 para não lembrar uma nave real: as asas compridas e finas da ave, com a ponta preta que dobra
para as costas, o bico amarelo curvo com as narinas de tubo (os jatos de manobra) e a cauda em V. As costas, em −X, são brancas, cobertas de mantas
quadradas, com a faixa da empresa; a barriga, em +X, leva as telhas pretas. O diâmetro, os motores, os pinos de captura, o porão e a escotilha são os
da nave de antes.

Usado por build_albatroz.py: as quatro peças do casco (ShipTail, ShipTank, ShipBay e ShipNose) e as peças soltas (Wing_A/B, WingTip_A/B, Elevon_A/B,
Tail e Rudder). Medidas em albatroz_params.py. As alturas aqui são as da nave, com z = 0 na base dela.
"""

import math

from mathutils import Matrix, Vector

import albatroz_params as P
import build_hangar as B
import build_rocket_parts as G
import build_tucano as T
import rocket_props as D
import ship_props as X

TAU = 2 * math.pi
R = P.R
SEG = 144
HOT = math.radians(82)          # o mesmo escudo do 1º estágio: ±82° em volta de +X
polar = X.polar
Tr = Matrix.Translation


RR, LO, HI, TU = P.ship_radius, P.wing_lo, P.wing_hi, P.tail_top
bend, nostrils, rcs_spots, th = P.bend, P.nostrils, P.rcs_spots, P.wing_th


def surf(p, pts, slot, want):
    """Uma grade de pontos virada para o lado `want(centro)`: a Unreal só desenha a frente das faces."""
    i, j = len(pts) // 2, len(pts[0]) // 2
    i, j = min(i, len(pts) - 2), min(j, len(pts[0]) - 2)
    a, b, c, d = (Vector(pts[i][j]), Vector(pts[i][j + 1]), Vector(pts[i + 1][j + 1]), Vector(pts[i + 1][j]))
    n = (c - a).cross(d - b)
    if n.dot(Vector(want((a + c) / 2))) < 0:
        pts = [row[::-1] for row in pts]
    p.grid(pts, slot)


# --- O casco ---------------------------------------------------------------------------------------------------------------------------------------

BANDS = ((9.5, 9.8, "Accent"), (9.8, 14.6, "Livery"), (14.6, 14.9, "Accent"))
DOOR = (math.radians(108), math.radians(160), 23.2, 30.6)       # a porta do porão, nas costas do lado +Y: ângulos e alturas
WINDOWS = (35.5, 39.8)          # o painel preto das janelas da cabine
BEAK = P.BEAK


MANHOLES = ((130.0, 11.0), (230.0, 11.0), (152.0, 21.0), (208.0, 21.0))         # as tampas de inspeção dos tanques: ângulo e altura na nave


def hatch_z():
    return P.CREW_Z - P.REST - P.base("ShipTail") + 0.15


def free(a, z):
    """Onde as mantas das costas não vão: a porta, a escotilha, as placas dos braços da torre, as raízes das asas e da cauda, e as janelas."""
    a = a % TAU
    d = lambda b: abs(math.remainder(a - b, TAU))  # noqa: E731
    a0, a1, z0, z1 = DOOR
    if a0 - 0.03 < a < a1 + 0.03 and z0 - 0.3 < z < z1 + 0.3:
        return False
    if d(math.pi) < 0.30 and (abs(z - hatch_z()) < 1.6 or any(abs(z - (h - P.REST - P.base("ShipTail"))) < 1.0 for h in P.ARMS.values())):
        return False
    if (d(math.pi / 2) < 0.16 or d(-math.pi / 2) < 0.16) and P.WING_LO[0][1] - 0.6 < z < P.WING_HI[0][1] + 0.4:
        return False
    if (d(math.pi / 2) < 0.30 or d(-math.pi / 2) < 0.30) and abs(z - P.ship_z("ShipBay") - P.PIN_Z["ShipBay"]) < 1.0:
        return False                            # os pinos de captura
    if any(d(math.radians(yaw)) < 0.07 and abs(z - q[2]) < 0.22 for q, yaw in rcs_spots()[:4]):
        return False
    if any(d(math.radians(y)) < 0.13 for y in P.TAIL_YAWS) and z < P.TAIL_Z + P.TAIL_TOP[0][1] + 0.4:
        return False
    for deg, h in (*MANHOLES, *((g, P.ship_z("ShipTank") + q) for g, q in P.VENTS["ShipTank"])):
        if d(math.radians(deg)) < 0.115 and abs(z - h) < 0.32:
            return False
    if WINDOWS[0] - 0.2 < z < WINDOWS[1] + 0.2 and d(math.pi) < 1.30:
        return False
    return z < BEAK - 0.4


def back(p, z0, z1, rng):
    """As costas: a pele pintada e, por cima, as mantas quadradas, acolchoadas, com a faixa da empresa."""
    bands = [(max(a, z0), min(b, z1), s) for a, b, s in BANDS if a < z1 and b > z0]
    X.skin(p, RR, z0, z1, "Body", rng, 1.83, bands, SEG, HOT, TAU - HOT, 7, rivets=False, steps=6)
    h = 1.06
    k0 = math.ceil((z0 - 0.3) / h)
    while 0.3 + k0 * h + h <= z1 + 1e-6:
        z = 0.3 + k0 * h
        k0 += 1
        if any(z < b and z + h > a for a, b, q in BANDS if q == "Accent"):
            continue                            # o friso amarelo fica à vista na volta inteira, e não aos pedaços
        r = RR(z + 0.5)
        n = max(3, int((TAU - 2 * HOT) * r / 1.30))
        slot = "Livery" if BANDS[1][0] - 0.1 < z + h / 2 < BANDS[1][1] + 0.1 else "GlossWhite"         # a faixa da empresa; o friso amarelo fica na pele
        for i in range(n):
            a0 = HOT + (TAU - 2 * HOT) * (i + 0.012) / n
            a1 = HOT + (TAU - 2 * HOT) * (i + 0.988) / n
            if not all(free(a0 + (a1 - a0) * u / 6, z + h * v / 5) for u in range(7) for v in range(6)):
                continue
            tone = rng.random() * 0.5
            p.grid([[polar(RR(z + 0.02 + (h - 0.04) * b / 4) + 0.012 + 0.020 * (math.sin(math.pi * a / 4) * math.sin(math.pi * b / 4)) ** 0.5, a0 + (a1 - a0) * a / 4, z + 0.02 + (h - 0.04) * b / 4)
                     for a in range(5)] for b in range(5)], slot, [[(tone, 0.0)] * 5] * 5)


def belly(p, z0, z1):
    import build_albatroz as AL
    pin = P.ship_z("ShipBay") + P.PIN_Z["ShipBay"]
    AL.tiles(p, RR, z0, z1, 0.33, lambda t, z: abs(z - pin) < 0.65 + 0.33 and (math.pi / 2 - abs(t)) * R < 0.75 + 0.30)       # a chapa dos pinos de captura fica no lugar delas
    for s in (-1, 1):                           # o friso entre a barriga e as costas
        pin = P.ship_z("ShipBay") + P.PIN_Z["ShipBay"]
        for a, b in ((z0, min(z1, pin - 2.2)), (max(z0, pin + 1.0), z1)):        # interrompido nos pinos, onde passa o braço de captura
            if b - a > 0.2:
                zs = [a + (b - a) * k / 30 for k in range(31)]
                p.sweep([polar(RR(q) + 0.02, s * HOT, q) for q in zs], [0.07] * 31, "GlossSilver", sides=10, cap=True)


def conduits(p, z0, z1):
    """Os dois conduítes das costas, com as braçadeiras."""
    z0, z1 = max(z0, 1.2), min(z1, 19.6)
    if z1 <= z0:
        return
    for a in (math.pi - 0.30, math.pi + 0.30):
        up = (math.cos(a), math.sin(a), 0)
        p.beam(polar(R + 0.05, a, z0), polar(R + 0.05, a, z1), 0.34, "Livery2", height=0.13, up=up)
        for k in range(10):
            q = 2.0 + 1.85 * k
            if z0 < q and q + 0.14 < z1:
                p.beam(polar(R + 0.055, a, q), polar(R + 0.055, a, q + 0.14), 0.46, "Metal", height=0.15, up=up)


def hull(p, name, rng):
    """O trecho `name` do casco, nas alturas da nave, com a base em z = 0 da peça."""
    import build_albatroz as AL
    z0, H = P.base(name) - P.base("ShipTail"), P.PARTS[name]
    z1 = z0 + H
    e = T.ends_edge(R)

    def build():
        if name == "ShipTail":
            T.lay(p, R, z1, lambda k: G.joint(p, 0.0, 1, 0.1))
            p.lathe([(R - 0.10, 0.0), (R, 0.0), (R, 0.16)], "Metal", SEG, smooth=False)
            p.lathe([(R - 0.10, P.SHIP_GIMBAL + 0.05), (R - 0.10, 0.0)], "Metal", SEG)
            p.lathe([(0.0, P.SHIP_GIMBAL - 0.05), (R - 0.10, P.SHIP_GIMBAL + 0.05)], "Dark", SEG)
            AL.boots(p, P.ship_spots(), lambda r: P.SHIP_GIMBAL - 0.05 + 0.10 * r / (R - 0.10) + 0.012, 0.30)
            aft(p)
            for k in range(24):                 # as cavernas da saia, por dentro
                a = TAU * (k + 0.5) / 24
                p.box(((R - 0.13) * math.cos(a), (R - 0.13) * math.sin(a), 1.8), (0.06, 0.08, 3.4), "Metal", rotation_z=a)
            lo, hi = 0.16, z1 - e
        elif name == "ShipNose":
            T.lay(p, R, z0, lambda k: G.joint(p, 0.0, -1))
            ri = R - 0.055 * R / G.RR
            p.lathe([(0.0, z0 + 0.35), (ri, z0 + 0.30)][::-1], "Dark", SEG)
            p.lathe([(ri, z0 + 0.30), (ri, z0)], "Dark", SEG)
            lo, hi = z0 + e, BEAK
        else:
            T.lay(p, R, z0, lambda k: G.joint(p, 0.0, -1, 0.1))
            T.lay(p, R, z1, lambda k: G.joint(p, 0.0, 1, 0.1))
            lo, hi = z0 + e, z1 - e
        back(p, lo, hi, rng)
        belly(p, lo, hi)
        conduits(p, z0, z1)
        AL.blanket(p, *[(a, b) for a, b in ((z0, lo), (hi, z1)) if b - a > 0.01 and not (name == "ShipNose" and a == hi)])
        for k, (q, yaw) in enumerate(rcs_spots()):
            if z0 <= q[2] < z1 and k < 4:
                X.rcs(p, RR, math.radians(yaw), q[2], 0.85)
        if name == "ShipTank":
            for z in P.ARMS.values():
                AL.port(p, z - P.REST - P.base("ShipTail"), 1.3, 1.5)
            for deg, z in P.VENTS[name]:
                D.vent(p, RR, math.radians(deg), z0 + z, "GlossWhite")
            for deg, z in MANHOLES:
                D.manhole(p, RR, math.radians(deg), z, 0.24)
        if name == "ShipBay":
            bay(p, z0)
        if name == "ShipNose":
            nose(p, rng)
    p.transformed(Tr((0, 0, -z0)), build)
    if name == "ShipNose":                      # por fim, o bico se curva, com tudo o que está nele
        for v in p.bm.verts:
            v.co.x += bend(v.co.z + z0)


def aft(p):
    """Em volta dos motores, à mostra quando o 1º estágio se solta: as garrafas de hélio e o anel que as liga."""
    zp = lambda r: P.SHIP_GIMBAL - 0.05 + 0.10 * r / (R - 0.10)  # noqa: E731
    rb, r0 = 0.20, 2.95
    c = None
    for k in range(3):
        for d in (-0.30, -0.10, 0.10, 0.30):
            a = TAU * k / 3 + d
            c = polar(r0, a, zp(r0) - rb - 0.05)
            c = Vector(c)
            D.bottle(p, c, rb, (0, 0, -1))
            p.lathe([(rb * 0.80, c.z + rb * 0.58), (rb * 0.80, zp(r0) + 0.02)], "Metal", 24, offset=c[:2])
            D.pipe(p, [c - Vector((0, 0, rb * 1.08)), c - Vector((0, 0, rb * 1.08 + 0.08)), D.polar(2.55, a, c.z - rb * 1.08 - 0.08), D.polar(2.55, a, zp(2.55) - 0.03)], 0.016, collars=False)
        n = 14
        arc = [D.polar(2.55, TAU * k / 3 - 0.36 + 0.72 * j / n, zp(2.55) - 0.035) for j in range(n + 1)]
        p.sweep(arc, [0.024] * (n + 1), "GlossSilver", sides=10)
        for q in (arc[0], arc[-1]):             # a válvula em cada ponta do anel
            p.tube(q + Vector((0, 0, 0.045)), q - Vector((0, 0, 0.055)), 0.045, "Accent", 18, caps=True)


def bay(p, z0):
    """O porão: a porta grande nas costas, a escotilha de frente para a passarela da torre e os pinos de captura."""
    import build_albatroz as AL
    a0, a1, zd0, zd1 = DOOR
    n = 12
    for k in range(n):                          # a porta, em painéis brancos com as nervuras
        t0, t1 = a0 + (a1 - a0) * k / n, a0 + (a1 - a0) * (k + 1) / n
        q = R + 0.03
        p.quad([(q * math.cos(t), q * math.sin(t), z) for t, z in ((t0, zd0), (t1, zd0), (t1, zd1), (t0, zd1))], "GlossWhite", normal=(math.cos(t0), math.sin(t0), 0))
    for j in range(1, 6):
        z = zd0 + (zd1 - zd0) * j / 6
        p.sweep([polar(R + 0.035, a0 + (a1 - a0) * k / 12, z) for k in range(13)], [0.02] * 13, "Metal", sides=8)
    frame = [(a0, zd0), (a1, zd0), (a1, zd1), (a0, zd1), (a0, zd0)]
    for (ta, za), (tb, zb) in zip(frame, frame[1:]):
        p.sweep([polar(R + 0.04, ta + (tb - ta) * k / 12, za + (zb - za) * k / 12) for k in range(13)], [0.05] * 13, "Dark", sides=8)
    for t, z in frame[:4]:                      # os cantos da moldura
        p.box(polar(R + 0.04, t, z), (0.10, 0.13, 0.13), "Dark", rotation_z=t)
    for k in range(5):                          # as dobradiças, do lado de cima, e as travas
        z = zd0 + 0.8 + k * 1.45
        p.box(polar(R + 0.05, a0, z), (0.10, 0.30, 0.5), "Metal", rotation_z=a0)
        p.box(polar(R + 0.06, a1, z), (0.10, 0.22, 0.30), "Accent", rotation_z=a1)
    z = hatch_z()
    D.hatch(p, RR, math.pi, z, 1.2, 2.1)
    p.transformed(Tr((0, 0, z0)), lambda: AL.pins(p, P.PIN_Z["ShipBay"]))


def nose(p, rng):
    """O nariz: a cabine com as janelas, o bico amarelo de pontas pretas e as narinas de tubo, que são os jatos de manobra."""
    z_end = P.SHIP_PROFILE[-1][0]
    X.skin(p, lambda q: RR(q) + 0.004, WINDOWS[0], WINDOWS[1], "GlossBlack", rng, 1.2, [], 96, math.pi - 1.25, math.pi + 1.25, 4, steps=5)
    for s in (-1, 1):
        for k in range(3):
            X.window(p, RR, math.pi - s * (0.20 + 0.40 * k), 38.45, 0.30, "GlossBlack")
            X.window(p, RR, math.pi - s * (0.18 + 0.34 * k), 36.85, 0.36, "GlossBlack")
    for a, b, slot in ((BEAK, BEAK + 0.22, "GlossBlack"), (BEAK + 0.22, z_end - 0.35, "GlossYellow"), (z_end - 0.35, z_end, "GlossBlack")):
        p.lathe([(RR(a + (b - a) * k / 14) + 0.03, a + (b - a) * k / 14) for k in range(15)], slot, 96)
    for q in (BEAK + 1.1, BEAK + 2.15, BEAK + 3.2):
        p.lathe([(RR(q - 0.02) + 0.03, q - 0.02), (RR(q) + 0.042, q), (RR(q + 0.02) + 0.03, q + 0.02)], "Metal", 96)
    for (q, yaw), (a0, z0, z1) in zip(rcs_spots()[4:], nostrils()):
        a = math.radians(yaw)
        p.tube(polar(RR(z0) + 0.08, a, z0), polar(RR(z1) + 0.10, a, z1), 0.20, "GlossYellow", 24, caps=True)
        p.tube(polar(RR(z1) + 0.10, a, z1 - 0.03), polar(RR(z1) + 0.10, a, z1 + 0.03), 0.14, "Dark", 24, caps=True)
    for a in (-0.42, 0.42):                     # as luzes de navegação e a antena
        X.on(p, RR, a, 37.0, lambda: (p.box((0.02, 0, 0), (0.05, 0.22, 0.14), "Metal"), p.box((0.047, 0, 0), (0.01, 0.17, 0.09), "LightPanel")))
    X.dish(p, Tr(polar(RR(39.2) + 0.25, math.pi - 1.45, 39.2)) @ Matrix.Rotation(math.pi - 1.45, 4, "Z") @ Matrix.Rotation(math.radians(60), 4, "Y"), 0.30, 0.29)      # o prato para fora: antes, olhava para o casco


# --- As asas -----------------------------------------------------------------------------------------------------------------------------------------

ROOT = P.WING_ROOT
FOLD = P.FOLD_Y


def dx(y):
    """A ponta da asa se curva para as costas, como a da ave."""
    return -P.TIP_SWEEP * max(0.0, y - FOLD) ** 2


def wing_point(s, y, z, way, off=0.0):
    f = (z - LO(y)) / (HI(y) - LO(y))
    return Vector((dx(y) + way * (th(y, f) + off), s * (ROOT + y), z))


def fold_axis(s):
    return Vector(P.fold_axis(s))


def elevon_r(y):
    """O raio do tubo do elevon, a espessura da asa na dobradiça."""
    return th(y, (P.ELEVON[2] - LO(y)) / (HI(y) - LO(y)))


def wing_skin(p, s, ya, yb, low, top, slots, ny=10, nz=10):
    """As duas faces e as paredes do trecho da asa entre `ya` e `yb`, de `low(y)` a `top(y)` em z. `slots`: as cores das costas e da barriga."""
    for way, slot in zip((-1, 1), slots):
        pts = [[wing_point(s, y, low(y) + (top(y) - low(y)) * j / nz, way) for j in range(nz + 1)] for y in [ya + (yb - ya) * i / ny for i in range(ny + 1)]]
        surf(p, pts, slot, lambda c, w=way: Vector((w, 0, 0)))


def wall(p, pts_a, pts_b, slot, want):
    surf(p, [[a, b] for a, b in zip(pts_a, pts_b)], slot, lambda c: want)


def hexes(p, s, inside, rng, a=0.34):
    """As telhas sextavadas da barriga, só onde `inside(y, z)` vale para os seis cantos."""
    w = math.sqrt(3) * a
    for j in range(80):
        for i in range(30):
            y, z = 0.30 + (i + 0.5 * (j % 2)) * w, 0.4 + j * 1.5 * a
            corners = [(y + a * 0.94 * math.cos(TAU * (k + 0.5) / 6), z + a * 0.94 * math.sin(TAU * (k + 0.5) / 6)) for k in range(6)]
            if all(inside(*q) for q in corners):
                X.tile(p, [wing_point(s, yy, zz, 1, 0.022) for yy, zz in corners], [wing_point(s, yy, zz, 1, -0.002) for yy, zz in corners], (1, 0, 0), rng.random())


def ribs(p, s, ys, low, top):
    for y in ys:
        p.sweep([wing_point(s, y, low(y) + (top(y) - low(y)) * q / 10, -1, 0.004) for q in range(11)], [0.014] * 11, "Metal", sides=8)


def wing(p, s):
    """A asa de dentro: da raiz à dobra, com a carenagem da raiz, as nervuras, os atuadores do elevon e metade das dobradiças da dobra."""
    rng = B.seeded(f"asa{s}")
    ye0, ye1, zh = P.ELEVON
    g = P.ELEVON_GAP
    cut = lambda y: zh + g if ye0 <= y <= ye1 else LO(y)  # noqa: E731
    z90 = lambda y: LO(y) + 0.90 * (HI(y) - LO(y))  # noqa: E731
    for ya, yb in ((0.0, ye0), (ye0, ye1), (ye1, FOLD)):
        low = (lambda y: zh + g) if ya == ye0 else LO
        wing_skin(p, s, ya, yb, low, z90, ("GlossWhite", "Dark"), 12, 24)
        wing_skin(p, s, ya, yb, z90, HI, ("GlossBlack", "GlossBlack"), 8, 3)
    zs = lambda y0, y1, n: [y0 + (y1 - y0) * k / n for k in range(n + 1)]  # noqa: E731
    wall(p, [wing_point(s, y, zh + g, -1) for y in zs(ye0, ye1, 12)], [wing_point(s, y, zh + g, 1) for y in zs(ye0, ye1, 12)], "Dark", Vector((0, 0, -1)))
    for y, way in ((ye0, s), (ye1, -s)):
        zz = zs(LO(y), zh + g, 6)
        wall(p, [wing_point(s, y, z, -1) for z in zz], [wing_point(s, y, z, 1) for z in zz], "Dark", Vector((0, way, 0)))
    zz = zs(LO(FOLD), HI(FOLD), 16)
    wall(p, [wing_point(s, FOLD, z, -1) for z in zz], [wing_point(s, FOLD, z, 1) for z in zz], "Dark", Vector((0, s, 0)))
    hexes(p, s, lambda y, z: 0.05 < y < FOLD - 0.08 and cut(y) + 0.10 < z < z90(y) - 0.05, rng)
    ribs(p, s, (1.7, 3.3, 4.9), lambda y: cut(y) + 0.15, lambda y: z90(y) - 0.1)
    for f in (0.40, 0.65):                      # as longarinas
        p.sweep([wing_point(s, y, LO(y) + f * (HI(y) - LO(y)), -1, 0.004) for y in zs(0.2, FOLD - 0.1, 16)], [0.012] * 17, "Metal", sides=8)
    p.sweep([wing_point(s, y, z90(y), -1, 0.004) for y in zs(0.1, FOLD - 0.05, 16)], [0.016] * 17, "Dark", sides=8)
    p.sweep([wing_point(s, y, zh + g + 0.03, -1, 0.0) for y in zs(ye0, ye1, 12)], [0.04] * 13, "Dark", sides=8)      # o bordo de cima do vão do elevon
    for y in (1.6, 3.4):                        # as carenagens dos atuadores do elevon, nas costas
        c = wing_point(s, y, zh + g, -1)
        p.sweep([wing_point(s, y, zh + g + 1.5, -1), c + Vector((-0.14, 0, 0.7)), c + Vector((-0.12, 0, 0.12)), c + Vector((0.0, 0, 0.02))], [0.03, 0.16, 0.14, 0.05], "GlossWhite", sides=14)
    axis = fold_axis(s)
    knuckle(p, axis, 0)
    r0, z0, z1 = R + 0.10, P.WING_LO[0][1] + 0.2, P.WING_HI[0][1] - 1.1         # a carenagem da raiz
    p.tube((0, s * r0, z0), (0, s * r0, z1), 0.30, "GlossSilver", 28, caps=True)
    for k in range(7):
        q = z0 + 1.0 + (z1 - z0 - 2.0) * k / 6
        p.tube((0, s * r0, q - 0.45), (0, s * r0, q + 0.45), 0.44, "GlossWhite" if k % 2 else "GlossBlack", 28, caps=True)


def knuckle(p, axis, odd):
    """As dobradiças da dobra, alternadas entre a asa (pares) e a ponta (ímpares), no eixo de trás."""
    z0, z1 = LO(FOLD) + 0.4, HI(FOLD) - 1.2
    n = 9
    for k in range(n):
        if k % 2 != odd:
            continue
        a, b = z0 + (z1 - z0) * k / n + 0.03, z0 + (z1 - z0) * (k + 1) / n - 0.03
        p.tube(Vector((axis.x, axis.y, a)), Vector((axis.x, axis.y, b)), 0.11, "GlossSilver" if odd else "Metal", 24, caps=True)
        p.beam(Vector((axis.x + 0.04, axis.y, (a + b) / 2)), Vector((axis.x + 0.16, axis.y - math.copysign(0.25, axis.y) * (1 if odd == 0 else -1), (a + b) / 2)), b - a - 0.06, "Metal", height=0.06, up=(1, 0, 0))


def wing_tip(p, s):
    """A ponta preta, que dobra para as costas, com a outra metade das dobradiças."""
    rng = B.seeded(f"ponta{s}")
    y0 = FOLD + P.FOLD_GAP
    z90 = lambda y: LO(y) + 0.90 * (HI(y) - LO(y))  # noqa: E731
    wing_skin(p, s, y0, P.WING_SPAN, LO, z90, ("GlossBlack", "Dark"), 20, 28)
    wing_skin(p, s, y0, P.WING_SPAN, z90, HI, ("GlossBlack", "GlossBlack"), 14, 3)
    zz = [LO(y0) + (HI(y0) - LO(y0)) * k / 16 for k in range(17)]
    wall(p, [wing_point(s, y0, z, -1) for z in zz], [wing_point(s, y0, z, 1) for z in zz], "Dark", Vector((0, -s, 0)))
    hexes(p, s, lambda y, z: y0 + 0.08 < y < P.WING_SPAN - 0.25 and LO(y) + 0.10 < z < z90(y) - 0.05, rng)
    ribs(p, s, (7.1, 8.5), lambda y: LO(y) + 0.15, lambda y: z90(y) - 0.1)
    knuckle(p, fold_axis(s), 1)


def elevon(p, s):
    """O elevon: a borda de trás da asa de dentro, que gira em torno do tubo da dobradiça."""
    ye0, ye1, zh = P.ELEVON
    ya, yb = ye0 + 0.03, ye1 - 0.03
    wing_skin(p, s, ya, yb, LO, lambda y: zh, ("GlossWhite", "Dark"), 10, 6)
    n = 12
    p.sweep([Vector((0.0, s * (ROOT + ya + (yb - ya) * k / n), zh)) for k in range(n + 1)], [elevon_r(ya + (yb - ya) * k / n) for k in range(n + 1)], "Metal", sides=16, cap=True)
    for y, way in ((ya, -s), (yb, s)):
        zz = [LO(y) + (zh - LO(y)) * k / 6 for k in range(7)]
        wall(p, [wing_point(s, y, z, -1) for z in zz], [wing_point(s, y, z, 1) for z in zz], "Dark", Vector((0, way, 0)))
    hexes(p, s, lambda y, z: ya + 0.05 < y < yb - 0.05 and LO(y) + 0.10 < z < zh - elevon_r(y) - 0.05, B.seeded(f"elevon{s}"))
    for y in (1.6, 3.4):                        # as orelhas onde os atuadores pegam
        c = wing_point(s, y, zh - 0.5, -1)
        p.box(c + Vector((-0.06, 0, 0)), (0.12, 0.10, 0.6), "Metal")


# --- A cauda em V -----------------------------------------------------------------------------------------------------------------------------------

def fin_th(y, f):
    return (0.24 - 0.04 * y) * math.sin(math.pi * min(1.0, max(0.0, f))) ** 0.55


def fin_point(y, z, way):
    """Um ponto da deriva, no sistema do socket: +X para fora, a partir do casco; z a partir da borda de baixo."""
    return Vector((-0.15 + y, way * fin_th(y, z / TU(y)), z))


def tail(p):
    """Uma das derivas da cauda em V: a lâmina branca com a ponta preta, a carenagem da raiz e o tubo do leme."""
    y0, y1, zr = P.RUDDER
    g = P.ELEVON_GAP
    span = P.TAIL_TOP[-1][0]
    for ya, yb, low in ((0.0, y0, lambda y: 0.0), (y0, y1, lambda y: zr + g), (y1, span, lambda y: 0.0)):
        for way in (-1, 1):
            top = (lambda y: 0.9 * TU(y))
            tip = ya >= y1
            pts = [[fin_point(y, low(y) + (top(y) - low(y)) * j / 8, way) for j in range(9)] for y in [ya + (yb - ya) * i / 8 for i in range(9)]]
            surf(p, pts, "GlossBlack" if tip else "GlossWhite", lambda c, w=way: Vector((0, w, 0)))
            pts = [[fin_point(y, 0.9 * TU(y) + 0.1 * TU(y) * j / 3, way) for j in range(4)] for y in [ya + (yb - ya) * i / 8 for i in range(9)]]
            surf(p, pts, "GlossBlack", lambda c, w=way: Vector((0, w, 0)))
    zs = lambda a, b, n: [a + (b - a) * k / n for k in range(n + 1)]  # noqa: E731
    wall(p, [fin_point(y, zr + g, -1) for y in zs(y0, y1, 10)], [fin_point(y, zr + g, 1) for y in zs(y0, y1, 10)], "Dark", Vector((0, 0, -1)))
    for y, way in ((y0, 1), (y1, -1)):
        zz = zs(0.0, zr + g, 4)
        wall(p, [fin_point(y, z, -1) for z in zz], [fin_point(y, z, 1) for z in zz], "Dark", Vector((way, 0, 0)))
    for y in (0.9, 1.8, 2.75):
        if y < span:
            for way in (-1, 1):
                p.sweep([fin_point(y, max(zr + g + 0.1, 0.1) + (0.9 * TU(y) - zr - g - 0.2) * q / 8, way) + Vector((0, way * 0.004, 0)) for q in range(9)], [0.018] * 9, "Metal", sides=8)
    p.beam((0.02, 0, 0.0), (0.02, 0, TU(0.0) * 0.95), 0.60, "GlossSilver", height=0.16, up=(1, 0, 0))     # a carenagem da raiz
    for z in (0.6, TU(0.0) * 0.5, TU(0.0) * 0.85):
        p.box((0.11, 0, z), (0.05, 0.70, 0.30), "Metal")


def rudder(p):
    """O leme da cauda em V: a faixa de baixo da deriva, que gira em torno do tubo da dobradiça (o X do socket)."""
    y0, y1, zr = P.RUDDER
    ya, yb = y0 + 0.03, y1 - 0.03
    for way in (-1, 1):
        pts = [[fin_point(y, zr * j / 6, way) for j in range(7)] for y in [ya + (yb - ya) * i / 8 for i in range(9)]]
        surf(p, pts, "Livery", lambda c, w=way: Vector((0, w, 0)))
    r = lambda y: fin_th(y, zr / TU(y))  # noqa: E731
    p.sweep([Vector((-0.15 + ya + (yb - ya) * k / 10, 0, zr)) for k in range(11)], [r(ya + (yb - ya) * k / 10) for k in range(11)], "Metal", sides=14, cap=True)
    for y, way in ((ya, -1), (yb, 1)):
        zz = [zr * k / 4 for k in range(5)]
        wall(p, [fin_point(y, z, -1) for z in zz], [fin_point(y, z, 1) for z in zz], "Dark", Vector((way, 0, 0)))
    p.sweep([fin_point(y, 0.25, -1) + Vector((0, -0.004, 0)) for y in (ya + (yb - ya) * k / 8 for k in range(9))], [0.012] * 9, "Metal", sides=8)


# --- Peças -----------------------------------------------------------------------------------------------------------------------------------------

def make(p, name):
    """Desenha a peça `name` da nave em `p`, com a origem no socket dela."""
    if name in ("ShipTail", "ShipTank", "ShipBay", "ShipNose"):
        hull(p, name, B.seeded(f"nave-{name}"))
        return
    kind, _, side = name.partition("_")
    s = 1 if side == "A" else -1
    if kind in ("Wing", "WingTip", "Elevon"):
        o = {"Wing": P.wing_origin, "WingTip": P.fold_axis, "Elevon": P.elevon_hinge}[kind](s)
        build = {"Wing": wing, "WingTip": wing_tip, "Elevon": elevon}[kind]
        p.transformed(Tr(-Vector(o)), lambda: build(p, s))
    elif kind == "Tail":
        tail(p)
    elif kind == "Rudder":
        p.transformed(Tr(-Vector(P.rudder_hinge())), lambda: rudder(p))
