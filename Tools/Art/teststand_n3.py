"""Nível 3 da bancada de teste, o de ponta: a torre do nível 2 fechada, com um difusor que imita o vácuo; a bancada dupla de 100 m, para o núcleo pesado
e o 1º estágio inteiro; a usina de vapor, as esferas de propelente, o dilúvio com a bacia de reúso e o centro de operações.

Continuam do nível 2 a célula do banco, a treliça da torre, a caixa-d'água, o parque de tanques e a casamata (teststand_n2.py). As fachadas são as da
plataforma de nível 3 (pavilion_props.py). As linhas saem das esferas e dos tanques e chegam aos braços e aos coletores."""

import math

from mathutils import Matrix, Vector

import antenna_props as A
import build_factory as FB
import build_teststand as T
import kestrel9_params as K
import launchpad_n3 as L3
import pad_props as G
import pavilion_props as V
import props as R
import skid_props as H
import teststand_n2 as N2
import teststand_params as P
import teststand_props as S
import truck
from build_support import hydrant, lattice
from lab_props import solid_lathe

D, TAU, UP = P.DECK_Z, 2 * math.pi, Vector((0, 0, 1))
span, put, rail, pipe = G.span, G.put, G.rail, G.bend_pipe
HX, HY, PIER, TOP, PISO, LEVELS = N2.HX, N2.HY, N2.PIER, N2.TOP, N2.PISO, N2.LEVELS
WALL = 8.55                         # a face da fachada da torre, em X e em Y
DX, BASE, HIGH, W = P.TWIN_DEPTH, P.TWIN_BASE, P.TWIN_TOP, P.PYLON_W
BAYS = ((P.TWIN_A, P.CORE_RADIUS, P.CORE_LENGTH), (P.TWIN_B, P.HULL, K.STAGE1_LENGTH))
Y0, Y1 = P.PYLONS[0] - W / 2, P.PYLONS[-1] + W / 2
HALF = 7.0                          # meio vão entre os pilares
ZR = BASE + K.S1_GIMBAL_Z + 0.4 + (P.TWIN_A[2] - BASE)          # a base dos anéis


# --- Torre fechada -----------------------------------------------------------------------------------------------------------------------------------

def tower_skin(part):
    """A fachada: placas brancas com faixas de vidro por andar, as portas da escada e a frente aberta entre duas portas de recolher."""
    f = V.faces(-WALL, WALL, -WALL, WALL)
    fl = [z + PISO for z in LEVELS]
    zs = [PIER + 0.02, fl[0] + 2.5] + [z for a in fl[1:-1] for z in (a, a + 2.5)] + [fl[-1] - 0.30]
    bands = [(fl[k] + 0.0, fl[k] + 2.5) for k in range(1, 5)]
    # norte e oeste: uma faixa de janelas por andar
    us = V.grid(-WALL, WALL, 8)
    holes = [(us[2], us[6], a, b) for a, b in bands]
    for side in "NW":
        V.facade(part, f[side], us, zs, holes)
        lining(part, f[side], us, zs, holes)
        for h in holes:
            V.glazing(part, f[side], *h, 8, h[2] + 0.95)
    # sul, o lado da escada: a porta de cada andar e as janelas ao lado
    us = [-WALL, -6.0, -3.80, -2.40, 0.0, 2.4, 4.8, 6.7, WALL]
    doors = [(-3.80, -2.40, PIER + 0.02, fl[0] + 2.5)] + [(-3.80, -2.40, a, b) for a, b in bands]
    wins = [(0.0, 4.8, a, b) for a, b in bands]
    V.facade(part, f["S"], us, zs, doors + wins)
    lining(part, f["S"], us, zs, doors + wins)
    for w in wins:
        V.glazing(part, f["S"], *w, 4, w[2] + 0.95)
    for k, (a, b, c, d) in enumerate(doors):
        import container_props as CT  # noqa: PLC0415
        z = fl[k]
        CT.box(part, f["S"], a, b, -V.WALL, -0.06, c, d, "Livery2")
        N2.steel_door(part, V.raised(f["S"], -0.06), a + 0.16, b - 0.16, z + 0.01, z + 2.12, sign=False)
    # leste, a frente: as folhas de recolher, uma atrás da outra, com os trilhos, as rodas e as travessas
    for s in (-1, 1):
        for j, (a, b, o) in enumerate(((4.15, 6.5, 0.22), (6.3, WALL + 0.1, 0.0))):
            u0, u1 = sorted((s * a, s * b))
            q = V.raised(f["E"], o)
            V.facade(part, q, [u0, (u0 + u1) / 2, u1], zs, (), "Livery" if j == 0 else "Body")
            lining(part, q, [u0, (u0 + u1) / 2, u1], zs)
            for z in zs:
                CT.box(part, q, u0, u1, -0.02, 0.05, z - 0.06, z + 0.06, "Metal")
        e0, e1 = sorted((s * 4.15, s * 4.02))
        CT.box(part, V.raised(f["E"], 0.22), e0, e1, -V.WALL - 0.02, 0.06, zs[0], zs[-1], "Accent")         # a borda que fecha
        c = (s * 8.35)
        span(part, WALL - 0.55, WALL - 0.16, min(c - 0.2, c + 0.2), max(c - 0.2, c + 0.2), zs[0], zs[-1], "Metal")
    for z, h in ((zs[0] - 0.02, 0.10), (zs[-1] - 0.42, 0.42)):                                               # os trilhos de baixo e de cima
        span(part, WALL - 0.20, WALL + 0.36, -WALL - 0.1, WALL + 0.1, z, z + h, "Metal")
    for sx, sy in ((-1, -1), (-1, 1), (1, -1), (1, 1)):                                                     # as quinas
        x, y = sx * (WALL - 0.02), sy * (WALL - 0.02)
        if sx < 0:
            span(part, x - 0.10, x + 0.10, y - 0.10, y + 0.10, zs[0], zs[-1], "Metal")
    for z in LEVELS[1:]:                        # os consoles que prendem a fachada à treliça, em cada viga
        for t in (-5.4, 0.0, 5.4):
            for s in (-1, 1):
                part.box((t, s * (HY + 0.26), z), (0.14, 0.28, 0.20), "Metal")
            part.box((-HX - 0.26, t, z), (0.28, 0.14, 0.20), "Metal")
    for xr, zr in ((5.0, 0.14), (6.2, 0.11), (7.1, 0.05)):                                                   # as três linhas do estágio
        V.sleeve(part, f["S"], xr, 22.55, zr)


def lining(part, f, us, zs, holes=()):
    """O forro claro por dentro de uma fachada, com as juntas: sem ele, de dentro só se via o fundo escuro das placas."""
    import container_props as CT  # noqa: PLC0415
    for a, b in zip(us, us[1:]):
        for c, d in zip(zs, zs[1:]):
            m, n = (a + b) / 2, (c + d) / 2
            if not any(h[0] < m < h[1] and h[2] < n < h[3] for h in holes):
                CT.box(part, f, a + (0.21 if a == us[0] else 0.012), b - (0.21 if b == us[-1] else 0.012), -V.WALL - 0.03, -V.WALL + 0.01, c + 0.012, d - 0.012, "Livery2")


def tower_roof(part):
    """O telhado, em balanço para a frente, a ponte rolante que corre embaixo dele e a casa de máquinas."""
    z, xe = LEVELS[-1] + PISO, 13.6
    span(part, -WALL - 0.6, xe, -WALL - 0.6, WALL + 0.6, z - 0.05, z + 0.02, "Body")
    gap = (-3.80, -2.40)
    for a, b, c, d in ((-WALL - 0.64, xe + 0.04, -WALL - 0.64, -WALL - 0.54), (-WALL - 0.64, gap[0], WALL + 0.54, WALL + 0.64), (gap[1], xe + 0.04, WALL + 0.54, WALL + 0.64),
                       (-WALL - 0.64, -WALL - 0.54, -WALL - 0.54, WALL + 0.54), (xe - 0.06, xe + 0.04, -WALL - 0.54, WALL + 0.54)):
        span(part, a, b, c, d, z - 0.50, z + 0.42, "Livery")
    span(part, WALL + 0.3, xe - 0.5, -WALL + 0.2, WALL - 0.2, z - 0.075, z - 0.045, "Livery2")               # o forro do balanço, com a luz
    for y in (-6.5, -1.2, 1.2, 6.5):
        span(part, WALL + 0.8, xe - 0.9, y - 0.09, y + 0.09, z - 0.10, z - 0.07, "LightPanel")
    for y in (-7.9, -3.4, 3.4, 7.9):            # as vigas do balanço, contínuas com as da treliça
        N2.ibeam(part, (HX - 0.2, y, LEVELS[-1] - 0.02), (xe - 0.1, y, LEVELS[-1] - 0.02), 0.50, 0.24, "Body")
    N2.ibeam(part, (xe - 0.25, -8.0, LEVELS[-1] - 0.02), (xe - 0.25, 8.0, LEVELS[-1] - 0.02), 0.50, 0.24, "Body")
    # o caminho da ponte: duas vigas penduradas, a viga que rola e o guincho
    zb = LEVELS[-1] - 0.62
    for y in (-3.4, 3.4):
        N2.ibeam(part, (-HX + 0.2, y, zb), (xe - 0.4, y, zb), 0.46, 0.26, "Accent")
        for x in (-HX, HX, xe - 0.25):
            part.box((x, y, LEVELS[-1] - 0.33), (0.30, 0.20, 0.22), "Metal")
    xc = 11.3
    for y in (-3.4, 3.4):
        for q in (-1, 1):
            part.box((xc, y + q * 0.17, zb - 0.16), (0.9, 0.04, 0.36), "Livery2")
            for u in (-0.28, 0.28):
                part.tube((xc + u, y + q * 0.04, zb - 0.12), (xc + u, y + q * 0.19, zb - 0.12), 0.085, "Metal", 18, caps=True)
        part.box((xc, y, zb - 0.38), (0.9, 0.42, 0.10), "Livery2")
    zg = zb - 0.72
    for q in (-0.35, 0.35):
        N2.ibeam(part, (xc + q, -3.9, zg), (xc + q, 3.9, zg), 0.60, 0.22, "Accent")
    for y in (-3.9, 3.9):
        part.box((xc, y, zg), (0.95, 0.04, 0.58), "Accent")
    part.box((xc, 0.0, zg + 0.34), (1.30, 1.7, 0.08), "Livery2")                                              # o carro, por cima da viga
    for q in (-0.60, 0.60):
        for y in (-0.6, 0.6):
            part.tube((xc + q * 0.6, y - 0.06, zg + 0.30), (xc + q * 0.6, y + 0.06, zg + 0.30), 0.07, "Dark", 16, caps=True)
    low = zg - 3.2
    for dx in (-0.13, 0.13):
        for y in (-0.14, 0.14):
            part.tube((xc + dx, y, zg + 0.31), (xc + dx, y * 0.8, low + 0.10), 0.014, "Metal", 8, caps=True)
    N2.hook(part, xc, 0.0, low, 0.62)
    # a casa de máquinas, com as unidades de ar e a guarda em volta do telhado
    x0, x1, y0, y1, z1 = -6.3, 4.2, -5.6, 5.6, z + 3.3
    f, zs = V.faces(x0, x1, y0, y1), [z, z + 0.9, z + 2.5, z1]
    xs, ys = V.grid(x0, x1, 5), V.grid(y0, y1, 5)
    for side, us in (("N", xs), ("S", xs), ("E", ys), ("W", ys)):
        hole = (us[1], us[4], zs[1], zs[2])
        V.facade(part, f[side], us, zs, [hole])
        V.glazing(part, f[side], *hole, 6)
    N2.steel_door(part, V.raised(f["S"], 0.0), xs[0] + 0.30, xs[0] + 1.35, z + 0.03, z + 2.15, sign=False)
    V.roof(part, x0, x1, y0, y1, z1, 0.4)
    for x, y in ((-3.6, -2.6), (-3.6, 2.6), (1.6, 0.0)):
        V.rooftop_unit(part, x, y, z1 + 0.12)
    e, w = xe - 0.12, -WALL - 0.42
    for a, b in (((w, -WALL - 0.42), (e, -WALL - 0.42)), ((w, WALL + 0.42), (gap[0], WALL + 0.42)), ((gap[1], WALL + 0.42), (e, WALL + 0.42)), ((w, -WALL - 0.42), (w, WALL + 0.42)), ((e, -WALL - 0.42), (e, WALL + 0.42))):
        rail(part, (*a, z + 0.02), (*b, z + 0.02))


STEAM_Y, STEAM_Z = 4.9, D + 4.9      # o coletor de vapor ao lado do difusor


def diffuser(part):
    """O difusor de vácuo: a câmara que veste o bocal, o tubo com camisa de água, o cotovelo e os três ejetores que puxam o ar para fora."""
    ri, ro, zt, zb, zc = 1.95, 2.25, P.TOWER[2] - 1.6, 7.0, 3.0
    solid_lathe(part, [(ro, zb), (ro, zt), (ro + 0.22, zt), (ro + 0.22, zt + 0.08), (ri, zt + 0.08)], "Body", 80)
    part.lathe([(ri, zt + 0.08), (ri, zb)], "Dark", 80)
    # a saia sanfonada, que fecha o vão até o anel do estágio
    z0, z1 = zt + 0.08, P.TOWER[2] + 0.11
    n = 15
    part.lathe([(ro - 0.02 + (0.10 if k % 2 else 0.0), z0 + (z1 - z0) * k / (2 * n)) for k in range(2 * n + 1)], "Dark", 80)
    for z in (z0, z1 - 0.09):
        solid_lathe(part, [(ro - 0.05, z), (ro + 0.16, z), (ro + 0.16, z + 0.08), (ro - 0.05, z + 0.08)], "Metal", 80)
    for k in range(6):                          # os anéis da camisa de água
        z = zb + 0.5 + 1.95 * k
        solid_lathe(part, [(ro, z), (ro + 0.20, z), (ro + 0.20, z + 0.05), (ro + 0.05, z + 0.05), (ro + 0.05, z + 0.21), (ro + 0.20, z + 0.21), (ro + 0.20, z + 0.26), (ro, z + 0.26)], "Metal", 72)
    for k in range(8):
        a = TAU * (k + 0.5) / 8
        c, s = math.cos(a), math.sin(a)
        part.tube(((ro + 0.10) * c, (ro + 0.10) * s, zb + 0.55), ((ro + 0.10) * c, (ro + 0.10) * s, zb + 10.4), 0.045, "Livery", 12, caps=True)
    # o berço: um colar com quatro vigas até os pilares
    for z in (9.2, 13.45):
        solid_lathe(part, [(ro - 0.01, z), (ro + 0.42, z), (ro + 0.42, z + 0.40), (ro - 0.01, z + 0.40)], "Accent", 72)
        for s in (-1, 1):
            for x in (-1.4, 1.4):
                ye = 6.42 if z < PIER else 7.75
                N2.ibeam(part, (x, s * (math.sqrt((ro + 0.40) ** 2 - x * x) - 0.05), z + 0.20), (x, s * ye, z + 0.20), 0.38, 0.24, "Body")
                if z < PIER:
                    part.box((x, s * 6.39, z + 0.20), (0.50, 0.05, 0.62), "Metal")
    # o cotovelo, com as nervuras, e a sela embaixo dele
    r = 4.0
    bend = [Vector((-(r - r * math.cos(a)), 0.0, zb - r * math.sin(a))) for a in (math.pi / 2 * k / 20 for k in range(21))]
    part.sweep(bend + [Vector((-4.3, 0, zc))], [ro] * 22, "Body", sides=72)
    for k in range(0, 5):
        a = math.pi / 2 * k / 5
        c = Vector((-(r - r * math.cos(a)), 0.0, zb - r * math.sin(a)))
        d = Vector((-math.sin(a), 0, -math.cos(a)))
        m = Matrix.Translation(c) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4()
        part.transformed(m, lambda: solid_lathe(part, [(ro - 0.01, -0.05), (ro + 0.18, -0.05), (ro + 0.18, 0.05), (ro - 0.01, 0.05)], "Metal", 72))
    x0, x1 = -26.0, -4.15
    turn = lambda x, prof, slot, seg=72: part.transformed(FB.along_x(x, 0.0, zc), lambda: solid_lathe(part, prof, slot, seg))  # noqa: E731
    turn(x0, [(ri, 0.0), (ro + 0.14, 0.0), (ro + 0.14, 0.12), (ro, 0.12), (ro, x1 - x0)], "Body")
    part.transformed(FB.along_x(x0, 0.0, zc), lambda: (part.lathe([(ri, 9.0), (ri, 0.0)], "Dark", 72), part.lathe([(0.0, 9.0), (ri, 9.0)], "Dark", 72)))
    for x in (x1 - 0.06, -7.6, -12.6, -18.6, -24.2):
        turn(x, [(ro - 0.01, 0.0), (ro + 0.20, 0.0), (ro + 0.20, 0.12), (ro - 0.01, 0.12)], "Metal")
        N2.bolts(part, [(x + 0.12, (ro + 0.10) * math.cos(TAU * k / 32), zc + (ro + 0.10) * math.sin(TAU * k / 32)) for k in range(32)], (1, 0, 0), 0.028)
    for x in (-6.2, -14.4, -20.4):
        N2.saddle(part, x, 0.0, zc, ro, 0.60)
    # os ejetores: um anel de vapor em volta do tubo, com os bicos virados para a saída, alimentado pelos dois lados
    for x in (-10.0, -16.4, -22.4):
        turn(x - 0.35, [(ro, 0.0), (ro + 0.42, 0.12), (ro + 0.42, 0.58), (ro, 0.70)], "Accent")
        for k in range(16):
            a = TAU * (k + 0.5) / 16
            c, s = math.cos(a), math.sin(a)
            part.tube((x - 0.24, (ro + 0.22) * c, zc + (ro + 0.22) * s), (x - 0.75, (ro - 0.03) * c, zc + (ro - 0.03) * s), 0.075, "Metal", 14, caps=True)
        pipe(part, [(x, STEAM_Y, STEAM_Z), (x, STEAM_Y, zc), (x, ro + 0.38, zc)], 0.16, "GlossSilver", flanges=False)
        G.joint(part, Vector((x, ro + 0.62, zc)), Vector((0, 1, 0)), 0.16)
        G.line_valve(part, Vector((x, 3.75, zc)), (0, 1, 0), 0.16)
    pipe(part, [(-9.4, STEAM_Y, STEAM_Z), (STEAM_X, STEAM_Y, STEAM_Z), (STEAM_X, 16.6, STEAM_Z), (STEAM_X, 16.6, D + 6.2), (STEAM_X, 21.0, D + 6.2)], 0.24, "GlossSilver")
    part.tube((-9.42, STEAM_Y, STEAM_Z), (-9.32, STEAM_Y, STEAM_Z), 0.31, "Metal", 26, caps=True, smooth=False)
    for x in (-13.2, -19.4):
        N2.trestle(part, x, STEAM_Y, "x", [(0.0, 0.24, STEAM_Z)])
    N2.trestle(part, STEAM_X, 11.6, "y", [(0.0, 0.24, STEAM_Z)])
    # o anel por onde a água do dilúvio entra na camisa
    solid_lathe(part, [(ro, 11.0), (ro + 0.55, 11.12), (ro + 0.55, 11.72), (ro, 11.84)], "Livery", 72)


# --- Vapor ------------------------------------------------------------------------------------------------------------------------------------------------

STEAM_X = -25.6


def steam_plant(part):
    """A usina de vapor: os três acumuladores deitados, o coletor com os registros e a casa das caldeiras, com as chaminés."""
    x0, x1, y0, y1 = P.solid("Vapor")
    r, zc = 1.75, D + 3.6
    ys = [y0 + 4.0 + 4.6 * k for k in range(3)]
    zh = D + 6.2
    for y in ys:
        a, b = x0 + 1.4, x1 - 9.2
        part.transformed(FB.along_x(a, y, zc), lambda: FB.tank(part, r, b - a, "GlossSilver", 72))
        for t in (0.2, 0.8):
            x = a + (b - a) * t
            N2.saddle(part, x, y, zc, r, 0.50)
            part.transformed(FB.along_x(x - 0.05, y, zc), lambda: solid_lathe(part, [(r - 0.002, 0.0), (r + 0.012, 0.0), (r + 0.012, 0.10), (r - 0.002, 0.10)], "Dark", 72))
        for dx in (-3.2, -2.4):
            G.valve(part, (a + b) / 2 + dx, y, zc + r - 0.02, 0.7, 0.07)
        solid_lathe(part, [(0.32, zc + r - 0.06), (0.32, zc + r + 0.18), (0.39, zc + r + 0.18), (0.39, zc + r + 0.25), (0.0, zc + r + 0.26)], "Metal", 32, ((a + b) / 2, y))
        xo = b - 2.2                            # a saída, por cima, com o registro, até o coletor
        pipe(part, [(xo, y, zc + r - 0.04), (xo, y, zh), (STEAM_X, y, zh)], 0.16, "GlossSilver", flanges=False)
        G.joint(part, Vector((xo, y, zc + r + 0.14)), UP, 0.16)
        G.line_valve(part, Vector((xo + 0.95, y, zh)), (1, 0, 0), 0.16)
    yb = y0 + 17.0
    pipe(part, [(STEAM_X, 21.0 - 0.05, zh), (STEAM_X, yb + 0.15, zh)], 0.24, "GlossSilver", flanges=False)
    G.joint(part, Vector((STEAM_X, 21.0, zh)), Vector((0, 1, 0)), 0.24)
    for y in ((ys[0] + ys[1]) / 2, (ys[1] + ys[2]) / 2):
        N2.trestle(part, STEAM_X, y, "y", [(0.0, 0.24, zh)])
    # a casa das caldeiras
    xa, xb, yc, z1 = x0 + 1.0, x1 - 1.0, y1 - 0.8, D + 6.8
    f, zs = V.faces(xa, xb, yb, yc), [D, D + 0.45, D + 3.4, D + 5.2, z1]
    xs, yy = V.grid(xa, xb, 10), V.grid(yb, yc, 4)
    big, win = (xs[7], xs[9], zs[0], zs[2]), (xs[1], xs[5], zs[1], zs[2])
    V.facade(part, f["S"], xs, zs, [win])
    V.glazing(part, f["S"], *win, 8, D + 1.15)
    V.facade(part, f["N"], xs, zs, [win, big])
    V.glazing(part, f["N"], *win, 8, D + 1.15)
    roller(part, f["N"], *big)
    for side in "EW":
        V.facade(part, f[side], yy, zs)
        import container_props as CT  # noqa: PLC0415
        for k in (0, 2):
            CT.louver(part, V.raised(f[side], 0.085), (yy[k] + yy[k + 1]) / 2, D + 4.0, 1.1, 0.7)
    N2.steel_door(part, f["E"], yy[2] + 0.3, yy[2] + 1.4, D + 0.02, D + 2.2)
    V.sleeve(part, f["N"], STEAM_X, zh, 0.24)
    V.roof(part, xa, xb, yb, yc, z1)
    for k in range(3):
        x, y = xa + 5.0 + 5.6 * k, (yb + yc) / 2 + 0.6
        solid_lathe(part, [(0.95, z1 + 0.10), (0.95, z1 + 0.22), (0.62, z1 + 0.26), (0.62, z1 + 7.0), (0.70, z1 + 7.0), (0.70, z1 + 7.25), (0.54, z1 + 7.25)], "GlossSilver", 40, (x, y))
        part.lathe([(0.54, z1 + 7.25), (0.54, z1 + 6.0), (0.0, z1 + 6.0)], "Dark", 40, offset=(x, y))
        solid_lathe(part, [(0.625, z1 + 5.0), (0.632, z1 + 5.0), (0.632, z1 + 6.2), (0.625, z1 + 6.2)], "Livery", 40, (x, y))
        for z in (1.8, 3.6):
            solid_lathe(part, [(0.62, z1 + z), (0.67, z1 + z), (0.67, z1 + z + 0.10), (0.62, z1 + z + 0.10)], "Metal", 40, (x, y))
        for q in range(3):                      # os estais
            a = TAU * q / 3 + 0.5
            p = Vector((x + 1.7 * math.cos(a), y + 1.7 * math.sin(a), z1 + 0.10))
            part.tube(p, (x + 0.64 * math.cos(a), y + 0.64 * math.sin(a), z1 + 3.65), 0.014, "Metal", 8, caps=True)
            part.box((p.x, p.y, z1 + 0.14), (0.16, 0.16, 0.05), "Metal")
    V.rooftop_unit(part, xb - 3.2, (yb + yc) / 2, z1 + 0.12)


def roller(part, f, u0, u1, z0, z1):
    """Porta de enrolar, com as ripas, as guias, a caixa do rolo e a faixa de aviso."""
    import container_props as CT  # noqa: PLC0415
    V.frame(part, f, u0, u1, z0, z1, 0.12)
    n = round((z1 - z0 - 0.5) / 0.14)
    for k in range(n):
        z = z0 + 0.06 + (z1 - z0 - 0.5) * k / n
        CT.box(part, f, u0 + 0.11, u1 - 0.11, -0.12, -0.085 if k % 2 else -0.095, z, z + 0.135, "Livery2")
    CT.box(part, f, u0 + 0.05, u1 - 0.05, -0.16, 0.05, z1 - 0.46, z1 - 0.06, "Metal")
    CT.box(part, f, u0 + 0.11, u1 - 0.11, -0.13, -0.070, z0 + 0.01, z0 + 0.09, "Accent")
    m = (u0 + u1) / 2
    CT.box(part, f, m - 0.25, m + 0.25, -0.09, -0.055, z0 + 0.95, z0 + 1.0, "Metal")


# --- Bancada dupla ----------------------------------------------------------------------------------------------------------------------------------------

def pylons(part):
    """Os três pilares: a base de concreto e o fuste de placas, com o elevador de vidro na frente e as janelas nas faces de fora."""
    import container_props as CT  # noqa: PLC0415
    rows = V.grid(BASE, HIGH, 20)
    for i, y in enumerate(P.PYLONS):
        a, b = y - W / 2, y + W / 2
        span(part, -DX - 2.5, DX + 2.5, a, b, D, BASE, "Concrete")
        R.rounded(part, 0.0, y, DX + 2.9, W / 2 + (0.4 if i != 1 else 0.0), 0.10, D, D + 1.4, "Concrete", bevel=0.12)
        for x, s in ((-DX - 2.5, -1), (DX + 2.5, 1)):
            N2.form_lines(part, "x", x, s, a, b, D + 1.4, BASE, 7, 2)
        if i != 1:
            s = -1 if i == 0 else 1
            N2.form_lines(part, "y", a if s < 0 else b, s, -DX - 2.5, DX + 2.5, D + 1.4, BASE, 7, 8)
        f = V.faces(-DX, DX, a, b)
        xs, ys = V.grid(-DX, DX, 7), V.grid(a, b, 4)
        lift = [(ys[1], ys[3], rows[j], rows[j + 1]) for j in range(1, 18 if i != 1 else 15)]
        V.facade(part, f["E"], ys, rows, lift)
        for h in lift:
            V.glazing(part, f["E"], *h, 3)
        V.facade(part, f["W"], ys, rows)
        for side, s in (("N", -1), ("S", 1)):
            outer = (i == 0 and s < 0) or (i == 2 and s > 0)
            wins = [(xs[4], xs[6], rows[j], rows[j + 1]) for j in range(2, 18, 2)] if outer else []
            V.facade(part, f[side], xs, rows, wins)
            for h in wins:
                V.glazing(part, f[side], *h, 4)
        for q in (-1, 1):                       # as nervuras das quinas da frente, na cor da empresa
            c = y + q * (W / 2 - 0.35)
            CT.box(part, f["E"], c - 0.35, c + 0.35, -0.02, 0.45, BASE, HIGH, "Livery" if i != 1 else "Livery2")
            CT.box(part, f["E"], c - 0.05, c + 0.05, 0.44, 0.47, BASE + 1.0, HIGH - 1.0, "LightPanel")
        z = (58.0, 38.0, 73.0)[i]               # a cabine do elevador, parada num andar, com o contorno aceso
        CT.box(part, f["E"], y - 1.25, y + 1.25, -0.09, 0.62, z, z + 0.22, "Body")
        CT.box(part, f["E"], y - 1.25, y + 1.25, -0.09, 0.62, z + 2.75, z + 3.0, "Body")
        CT.box(part, f["E"], y - 1.18, y + 1.18, -0.09, 0.55, z + 0.20, z + 2.77, "Glass")
        CT.box(part, f["E"], y - 1.20, y + 1.20, 0.52, 0.64, z + 0.22, z + 0.30, "LightPanel")
        for q in (-1.21, 0.0, 1.21):
            CT.box(part, f["E"], y + q - 0.04, y + q + 0.04, 0.50, 0.60, z + 0.2, z + 2.8, "Metal")
        for q in (-1.45, 1.45):                 # os trilhos dela
            CT.box(part, f["E"], y + q - 0.05, y + q + 0.05, -0.01, 0.10, BASE + 0.5, rows[18 if i != 1 else 15], "Metal")
        for zz in (z + 0.3, z + 2.5):
            for q in (-1, 1):
                CT.box(part, f["E"], *sorted((y + q * 1.20, y + q * 1.50)), 0.08, 0.20, zz, zz + 0.16, "Metal")


def bay(part, spot, r, length):
    """Um vão: os baldes, a parede de trás, o anel que segura o estágio, os pisos de trabalho, as luzes e os dois braços umbilicais."""
    import container_props as CT  # noqa: PLC0415
    x, yc, z0 = spot
    for a, b in ((DX - 3.0, DX + 2.5), (-DX - 2.5, -DX + 2.0)):
        span(part, a, b, yc - HALF, yc + HALF, BASE - 3.0, BASE, "Concrete")
        for u, s in ((a, -1), (b, 1)):
            N2.form_lines(part, "x", u, s, yc - HALF, yc + HALF, BASE - 3.0, BASE, 1, 4)
    put(part, 0, yc, 0, 0, lambda: N2.bucket(part, 9.8, 20.6, 24.8, 18.8, HALF, -DX - 2.5, f"balde{yc}", 6))
    # os chuveiros do dilúvio em volta da boca
    for s in (-1, 1):
        y = yc + s * 6.15
        part.tube((-7.2, y, MAIN_Z), (MAIN_X, y, MAIN_Z), 0.26, "Livery", 26, caps=True)
        part.tube((-7.3, y, MAIN_Z), (-7.2, y, MAIN_Z), 0.33, "Metal", 26, caps=True, smooth=False)
        G.joint(part, Vector((MAIN_X - 0.75, y, MAIN_Z)), Vector((1, 0, 0)), 0.26)
        for u in (-6.0, -1.0, 4.0):
            part.box((u, y + s * 0.42, MAIN_Z), (0.22, 0.90, 0.14), "Metal")
            part.tube((u - 0.05, y, MAIN_Z), (u + 0.05, y, MAIN_Z), 0.275, "Dark", 26, caps=True)
        for k in range(8):
            u = -6.6 + 1.75 * k
            part.tube((u, y - s * 0.22, MAIN_Z - 0.05), (u, y - s * 0.75, MAIN_Z - 0.32), 0.085, "Metal", 16, caps=True)
            part.tube((u, y - s * 0.70, MAIN_Z - 0.295), (u, y - s * 0.95, MAIN_Z - 0.42), 0.125, "Metal", 16, caps=True)
    # a parede de trás, dos dois lados, com duas faixas de janelas
    rows, us = V.grid(BASE, HIGH, 20), V.grid(yc - HALF, yc + HALF, 5)
    wins = [(us[c], us[c + 1], rows[j], rows[j + 1]) for c in (1, 3) for j in range(3, 18)]
    fi, fo = (lambda u, o, z: (-DX + 1.2 + o, u, z)), (lambda u, o, z: (-DX + 0.2 - o, u, z))
    for f in (fi, fo):
        V.facade(part, f, us, rows, wins)
        for h in wins:
            V.glazing(part, f, *h, 2)
    # o anel: a caixa com as garras, e as vigas até os consoles nos pilares
    h = 1.0
    put(part, x, yc, 0, 0, lambda: N2.ring_body(part, r, ZR, h, lambda a: True))
    ro = r + 0.62
    for s in (-1, 1):
        for dx in (-r * 0.72, r * 0.72):
            y0 = math.sqrt((ro - 0.12) ** 2 - dx * dx)
            N2.ibeam(part, (x + dx, yc + s * y0, ZR + 0.30), (x + dx, yc + s * (HALF + 0.02), ZR + 0.30), 1.05, 0.46, "Body", t=0.05)
            S.plate(part, [(x + dx, yc + s * HALF, ZR - 0.2), (x + dx, yc + s * (HALF - 1.5), ZR - 0.22), (x + dx, yc + s * HALF, ZR - 1.7)], 0.06, "Body")
            span(part, x + dx - 0.55, x + dx + 0.55, *sorted((yc + s * (HALF - 0.05), yc + s * (HALF + 0.02))), ZR - 1.8, ZR + 1.0, "Metal")
            N2.bolts(part, [(x + dx + q, yc + s * (HALF - 0.05), ZR + v) for q in (-0.42, 0.42) for v in (-1.6, -1.1, -0.6, 0.0, 0.5, 0.85)], (0, -s, 0), 0.035)
    # os pisos: em U, abertos para a frente
    count, hole, xf, xb = int((length - 6.0) / 8.0) + 1, r + 0.5, 6.5, -DX + 1.2
    for k in range(count):
        z = z0 + 8.0 + 8.0 * k
        N2.grate(part, xb, -hole, yc - HALF, yc + HALF, z)
        zj = z - 0.21
        N2.ibeam(part, (-hole - 0.12, yc - HALF - 0.02, zj), (-hole - 0.12, yc + HALF + 0.02, zj), 0.30, 0.18, "Body", t=0.02)
        for u in (xb + 0.10, (xb - hole) / 2):
            N2.ibeam(part, (u, yc - HALF - 0.02, zj), (u, yc + HALF + 0.02, zj), 0.30, 0.18, "Body", t=0.02)
        for s in (-1, 1):
            N2.grate(part, -hole, xf, *sorted((yc + s * hole, yc + s * HALF)), z)
            for u in (-hole + 2.6, xf - 0.10):
                N2.ibeam(part, (u, yc + s * hole, zj), (u, yc + s * (HALF + 0.02), zj), 0.30, 0.18, "Body", t=0.02)
                S.plate(part, [(u, yc + s * HALF, zj - 0.14), (u, yc + s * (HALF - 1.4), zj - 0.15), (u, yc + s * HALF, zj - 1.3)], 0.05, "Body")
            N2.ibeam(part, (-hole, yc + s * (hole + 0.10), zj), (xf, yc + s * (hole + 0.10), zj), 0.30, 0.16, "Body", t=0.02)
            rail(part, (xf - 0.04, yc + s * (hole + 0.05), z), (xf - 0.04, yc + s * (HALF - 0.05), z))
            rail(part, (-hole - 0.05, yc + s * (hole + 0.05), z), (xf - 0.04, yc + s * (hole + 0.05), z))
            span(part, 1.2, 4.6, *sorted((yc + s * (HALF + 0.02), yc + s * (HALF - 0.14))), z + 3.3, z + 3.55, "Dark")                  # as luminárias
            span(part, 1.25, 4.55, *sorted((yc + s * (HALF - 0.13), yc + s * (HALF - 0.155))), z + 3.34, z + 3.51, "LightPanel")
            side = (lambda u, o, zz, s=s: (u, yc + s * (HALF - o), zz))
            N2.steel_door(part, side, -9.6, -8.5, z + 0.01, z + 2.15, sign=False)
            for j in range(2):                  # os painéis de comando e a mangueira de ar, na parede
                CT.box(part, side, -5.6 + 1.0 * j, -4.8 + 1.0 * j, -0.02, 0.22, z + 0.85, z + 1.85, "GlossWhite")
                CT.box(part, side, -5.52 + 1.0 * j, -4.88 + 1.0 * j, 0.215, 0.228, z + 1.40, z + 1.75, "Screen")
                CT.box(part, side, -5.50 + 1.0 * j, -5.10 + 1.0 * j, 0.226, 0.232, z + 1.62, z + 1.65, "ScreenLine")
                CT.rod(part, side, (-5.2 + 1.0 * j, 0.10, z), (-5.2 + 1.0 * j, 0.10, z + 0.87), 0.03, "Metal")
        rail(part, (-hole - 0.05, yc - hole - 0.05, z), (-hole - 0.05, yc + hole + 0.05, z))
    for t, up in ((0.45, False), (0.9, True)):
        umbilical(part, yc, r, z0 + length * t, up)
    # a verga do alto, com as nervuras e o gancho de iluminação
    span(part, DX - 1.3, DX - 0.1, yc - HALF, yc + HALF, HIGH - 5.0, HIGH, "Livery")
    for z in (HIGH - 5.0, HIGH - 0.12):
        span(part, DX - 1.36, DX + 0.10, yc - HALF, yc + HALF, z, z + 0.12, "Metal")
    for k in range(1, 7):
        span(part, DX - 0.12, DX + 0.0, yc - HALF + 2 * k - 0.04, yc - HALF + 2 * k + 0.04, HIGH - 4.9, HIGH - 0.1, "Livery")
    for u in (-5.0, 5.0):
        put(part, DX - 0.1, yc + u, HIGH - 5.45, 0, lambda: (part.box((0, 0, 0.28), (0.10, 0.10, 0.40), "Metal"), G.projector(part, Matrix.Rotation(math.pi, 4, "Z") @ Matrix.Translation((0.05, 0, 0.02)) @ Matrix.Rotation(math.radians(35), 4, "Y"), 0.9, 0.5)))


LOX_X, LNG_X, LOX_Z, LNG_Z = -DX - 1.1, -DX - 1.9, BASE + 0.80, BASE + 1.60        # os dois troncos, na beira de trás da base
MAIN_X, MAIN_Z = 8.4, BASE + 0.75                                                 # o tronco da água, no piso da boca


def umbilical(part, yc, r, z, last):
    """Um braço: a treliça que sai da parede de trás, as duas linhas ao lado dela, as mangueiras e a placa que engata no casco."""
    xb, xe = -DX + 1.2, -r - 0.42
    lattice(part, (xb - 0.02, yc, z), (xe, yc, z), 0.95, 0.12, 6, "Accent")
    span(part, xb - 0.01, xb + 0.10, yc - 0.8, yc + 0.8, z - 0.8, z + 0.8, "Metal")
    part.box((xe + 0.05, yc, z), (0.12, 2.5, 1.25), "Metal")
    N2.bolts(part, [(xe + 0.11, yc + 0.29 * k, z + q) for k in (-4, -3, -1, 1, 3, 4) for q in (-0.55, 0.55)], (1, 0, 0), 0.024)
    f = lambda u, o, zz: (xb + o, u, zz)  # noqa: E731
    fo = lambda u, o, zz: (-DX + 0.2 - o, u, zz)  # noqa: E731
    for s, rr, slot, xt, zt in ((1, 0.17, "Body", LOX_X, LOX_Z), (-1, 0.13, "Accent", LNG_X, LNG_Z)):
        y = yc + s * 0.95
        xm = xe - 1.7
        if last:                                # a subida inteira, do tronco ao braço de cima
            up = [(xt, y, zt), (xt, y, z)] if s > 0 else [(xt, y, zt), (xt, y, zt + 1.6), (LOX_X, y, zt + 1.6), (LOX_X, y, z)]
            pipe(part, [*up, (xm, y, z)], rr, slot, bend=2.0)
        else:                                   # o de baixo sai da mesma subida, por um tê
            pipe(part, [(LOX_X, y, z), (xm, y, z)], rr, slot, flanges=False)
            part.tube((LOX_X, y, z - 0.32), (LOX_X, y, z + 0.32), rr + 0.045, "Metal", 26, caps=True)
            G.joint(part, Vector((LOX_X + 0.42, y, z)), Vector((1, 0, 0)), rr)
        V.sleeve(part, f, y, z, rr)
        V.sleeve(part, fo, y, z, rr)
        for k in range(3):                      # as braçadeiras, presas na treliça
            u = xb + (xm - xb) * (k + 0.5) / 3
            part.beam((u, yc + s * 0.44, z - 0.46), (u, y, z - rr + 0.01), 0.07, "Metal")
            part.tube((u - 0.04, y, z), (u + 0.04, y, z), rr + 0.014, "Dark", 24, caps=True)
        G.joint(part, Vector((xm - 0.05, y, z)), Vector((1, 0, 0)), rr)
        H.hose(part, ((xm, y, z), (1, 0, 0)), ((xe - 0.01, y, z - 0.12), (-1, 0, 0)), rr * 0.72)
        part.tube((xe + 0.10, y, z - 0.12), (-r - 0.10, y, z - 0.12), rr * 0.80, "Metal", 24, caps=True)
        part.tube((-r - 0.17, y, z - 0.12), (-r - 0.07, y, z - 0.12), rr * 1.05, "GlossRed" if s < 0 else "Livery", 24, caps=True, smooth=False)


def risers(part):
    """Os grampos das subidas, presos na parede de trás."""
    for (x, yc, z0), r, length in BAYS:
        z = BASE + 5.0
        while z < z0 + length * 0.9 - 2.0:
            for s, rr in ((1, 0.17), (-1, 0.13)):
                y = yc + s * 0.95
                if abs(z - (z0 + length * 0.45)) > 1.5:
                    part.box(((LOX_X + rr - DX + 0.18) / 2, y, z), (-DX + 0.20 - LOX_X - rr + 0.03, 0.10, 0.12), "Metal")
                    part.tube((LOX_X, y, z - 0.04), (LOX_X, y, z + 0.04), rr + 0.014, "Dark", 24, caps=True)
            z += 6.0


def crown(part):
    """O alto da bancada: a laje, a casa de máquinas de vidro e o pedestal com o guindaste."""
    z = HIGH
    x0, x1 = -DX - 0.6, DX + 0.6
    span(part, x0, x1, Y0 - 0.6, Y1 + 0.6, z, z + 0.45, "Body")
    for a, b, c, d in ((x0 - 0.05, x1 + 0.05, Y0 - 0.65, Y0 - 0.55), (x0 - 0.05, x1 + 0.05, Y1 + 0.55, Y1 + 0.65), (x0 - 0.05, x0 + 0.05, Y0 - 0.55, Y1 + 0.55), (x1 - 0.05, x1 + 0.05, Y0 - 0.55, Y1 + 0.55)):
        span(part, a, b, c, d, z - 0.15, z + 0.95, "Livery")
    zt = z + 0.45
    i = 0.35
    for a, b in (((x0 + i, Y0 - 0.25), (x1 - i, Y0 - 0.25)), ((x0 + i, Y0 - 0.25), (x0 + i, Y1 + 0.25)), ((x1 - i, Y0 - 0.25), (x1 - i, Y1 + 0.25)), ((x0 + i, Y1 + 0.25), (-3.8, Y1 + 0.25)), ((-2.4, Y1 + 0.25), (x1 - i, Y1 + 0.25))):
        rail(part, (*a, zt), (*b, zt))
    a, b, c, d = -DX + 2.0, 1.5, P.TWIN_Y - 16.0, P.TWIN_Y + 16.0
    f, zs = V.faces(a, b, c, d), [zt, zt + 0.7, zt + 3.0, zt + 4.2]
    xs, ys = V.grid(a, b, 5), V.grid(c, d, 12)
    for side, us in (("N", xs), ("S", xs), ("E", ys), ("W", ys)):
        n = len(us) - 1
        hole = (us[1], us[n - 1], zs[1], zs[2])
        V.facade(part, f[side], us, zs, [hole])
        V.glazing(part, f[side], *hole, 2 * (n - 2))
    N2.steel_door(part, f["S"], xs[4] + 0.4, xs[4] + 1.5, zt + 0.02, zt + 2.15, sign=False)
    V.roof(part, a, b, c, d, zs[-1], 0.5)
    V.solar_roof(part, a + 0.3, b - 0.3, c + 0.3, d - 8.0, zs[-1] + 0.12, 8, 5)
    for y in (d - 5.6, d - 2.4):
        V.rooftop_unit(part, (a + b) / 2, y, zs[-1] + 0.12)
    # o pedestal e o guindaste, o mesmo da plataforma de nível 3
    cx, cy, zc = 8.0, P.TWIN_Y, zt + 7.0
    solid_lathe(part, [(2.6, zt), (2.6, zt + 0.5), (1.75, zt + 0.9), (1.55, zt + 5.6), (2.0, zt + 6.2), (2.0, zc - 0.03), (0.0, zc - 0.03)], "Body", 48, (cx, cy))
    solid_lathe(part, [(1.70, zt + 2.6), (1.72, zt + 2.6), (1.66, zt + 4.0), (1.64, zt + 4.0)], "Livery", 48, (cx, cy))
    for k in range(20):
        t = TAU * k / 20
        part.tube((cx + 2.36 * math.cos(t), cy + 2.36 * math.sin(t), zt + 0.4), (cx + 2.36 * math.cos(t), cy + 2.36 * math.sin(t), zt + 0.66), 0.05, "Dark", 6, caps=True, smooth=False)
    A.ladder(part, cx, cy + 2.32, zt, zc - 1.2, (0, 1))
    for k in range(4):
        zz = zt + 1.3 + k * 1.2
        part.box((cx, cy + 1.95, zz), (0.48, 0.80, 0.06), "Metal")
    put(part, cx, cy, zc - 0.03, 14, lambda: L3.crane(part))


def escape(part):
    """A escada de emergência, na face sul: do chão ao telhado, com uma ponte e uma porta a cada oito metros."""
    yc, w, run = Y1 + 2.35, 2.4, 5.0
    y0, y1 = yc - w / 2, yc + w / 2
    R.rounded(part, 0.0, yc + 0.1, 4.4, 1.7, 0.08, D, D + 0.25, "Concrete", bevel=0.05)
    zt = HIGH + 0.45
    T.stairs(part, 0.0, yc, D + 0.25, BASE, (BASE - D - 0.25) / 6, w, run)
    step = (zt - BASE) / 20
    T.stairs(part, 0.0, yc, BASE, zt, step, w, run)
    flights = [(D + 0.25 + (BASE - D - 0.25) * k / 6, k) for k in range(1, 7)] + [(BASE + step * k, 6 + k) for k in range(1, 21)]
    f = V.faces(-DX, DX, P.PYLONS[-1] - W / 2, Y1)["S"]
    for z, n in flights:
        s = 1 if n % 2 else -1
        a, b = sorted((s * (run / 2 + 0.03), s * (run / 2 + 1.17)))
        rail(part, (a, y1 - 0.03, z), (b, y1 - 0.03, z))
        for x in (-3.7, 3.7):
            part.beam((x, y0, z - 0.17), (x, y1, z - 0.17), 0.10, "Metal", height=0.14)
            part.beam((x, Y1 - 0.02, z - 0.17), (x, y0, z - 0.17), 0.10, "Metal", height=0.14)            # cada patamar se prende na parede
        for y in (y0, y1):
            part.beam((-3.7, y, z - 0.17), (3.7, y, z - 0.17), 0.10, "Metal", height=0.14)
        if n % 2 or n < 6:
            rail(part, (a, y0 + 0.03, z), (b, y0 + 0.03, z))
            continue
        top = n == 26
        N2.grate(part, -3.72, -2.48, Y1 + (0.02 if not top else 0.60), y0 + 0.02, z)
        for x in (-3.68, -2.52):
            rail(part, (x, Y1 + (0.08 if not top else 0.62), z), (x, y0, z))
        if not top:
            N2.steel_door(part, f, -3.55, -2.65, z + 0.01, z + 2.12, sign=False)
    rail(part, (-2.53, y0 + 0.05, zt), (-2.53, yc - 0.02, zt))


def lanes(part):
    """Os dois canais do jato: três paredes que baixam até a ponta, o chão queimado e a grelha que leva a água para a bacia."""
    x0, x1, h0, h1 = -73.6, -DX - 2.5, 2.0, 8.0
    top = lambda x: D + h0 + (h1 - h0) * (x - x0) / (x1 - x0)  # noqa: E731
    n = 11
    for ya, yb, ribs in ((-119.0, -118.1, -1), (-100.45, -99.55, 0), (-81.9, -81.0, 1)):
        prof = [(x0, D), (x1, D), (x1, top(x1)), (x0, top(x0))]
        for y, q in ((ya, -1), (yb, 1)):
            part.quad([(x, y, z) for x, z in prof], "Concrete", normal=(0, q, 0))
        part.quad([(x0, ya, D), (x0, yb, D), (x0, yb, top(x0)), (x0, ya, top(x0))], "Concrete", normal=(-1, 0, 0))
        m = (ya + yb) / 2
        part.beam((x0 - 0.05, m, top(x0) + 0.06), (x1, m, top(x1) + 0.06), 1.10, "Concrete", height=0.18)
        for k in range(n + 1):
            x = x0 + 0.5 + (x1 - x0 - 1.0) * k / n
            if ribs:
                e = ya if ribs < 0 else yb
                span(part, x - 0.30, x + 0.30, *sorted((e - ribs * 0.02, e + ribs * 0.50)), D, top(x) - 0.12, "Concrete")
            for y, q in ((ya, -1), (yb, 1)):
                if q != ribs and 0 < k < n:
                    span(part, x - 0.010, x + 0.010, *sorted((y - q * 0.01, y + q * 0.004)), D, top(x), "Dark")
                    span(part, x + 0.010, x + (x1 - x0 - 1.0) / n, *sorted((y - q * 0.01, y + q * 0.004)), D + 1.0, D + 1.02, "Dark")
    for y in (-109.2, -90.7):
        part.transformed(Matrix.Translation((0, y, 0)) @ Matrix.Rotation(math.pi, 4, "Z"), lambda: G.scorch(part, lambda _: D, [16.6, 54.0], 8.6, 16.65, 54.0))
    for a, b in ((-118.0, -100.5), (-99.5, -82.0)):
        span(part, x0 - 0.60, x0 - 0.12, a, b, D, D + 0.012, "Dark")
        for u, v in ((x0 - 0.70, x0 - 0.58), (x0 - 0.14, x0 - 0.02)):
            span(part, u, v, a, b, D, D + 0.05, "Metal")
        m = round((b - a) / 0.16)
        for k in range(1, m):
            y = a + (b - a) * k / m
            span(part, x0 - 0.59, x0 - 0.13, y - 0.012, y + 0.012, D + 0.01, D + 0.045, "Metal")


# --- Água --------------------------------------------------------------------------------------------------------------------------------------------------

PUMPS = (14.0, 27.0, -69.4, -60.2)              # a casa de bombas


def reservoirs(part):
    """Os dois reservatórios do dilúvio: as chapas soldadas, a escada em espiral, o telhado com a guarda e a saída com o registro."""
    x0, x1, y0, y1 = P.solid("Agua")
    yc, r, h = (y0 + y1) / 2, 8.0, 15.0
    for i, x in enumerate((x0 + 9.0, x1 - 9.0)):
        solid_lathe(part, [(r + 0.6, D), (r + 0.6, D + 0.22), (r - 0.1, D + 0.26)], "Concrete", 96, (x, yc))
        part.lathe([(r, D + 0.2), (r, D + h)], "Livery2", 128, offset=(x, yc))
        for k in range(1, 6):
            z = D + 2.5 * k
            part.lathe([(r - 0.002, z - 0.03), (r + 0.010, z - 0.02), (r + 0.010, z + 0.02), (r - 0.002, z + 0.03)], "Livery2", 128, offset=(x, yc), panel=1.0)
            for j in range(14):                 # as soldas em pé, desencontradas
                a = TAU * (j + 0.5 * (k % 2)) / 14
                part.box((x + r * math.cos(a), yc + r * math.sin(a), z - 1.25), (0.022, 0.05, 2.44), "Livery2", rotation_z=a)
        part.lathe([(r + 0.022, D + h - 3.6), (r + 0.022, D + h - 1.4)], "Livery", 128, offset=(x, yc))
        for z in (D + h - 0.12, D + h - 1.0):
            solid_lathe(part, [(r, z), (r + 0.16, z), (r + 0.16, z + 0.12), (r, z + 0.12)], "Metal", 128, (x, yc))
        zt = D + h + 0.02
        part.lathe([(r + 0.10, zt), (0.0, zt + 1.5)], "Body", 128, offset=(x, yc))
        for j in range(24):
            a = TAU * j / 24
            part.beam((x + (r + 0.05) * math.cos(a), yc + (r + 0.05) * math.sin(a), zt + 0.02), (x + 1.2 * math.cos(a), yc + 1.2 * math.sin(a), zt + 1.30), 0.10, "Body", height=0.08)
        solid_lathe(part, [(0.50, zt + 1.35), (0.50, zt + 1.95), (0.80, zt + 1.98), (0.80, zt + 2.12), (0.35, zt + 2.35), (0.0, zt + 2.38)], "Metal", 36, (x, yc))
        spiral(part, x, yc, r, zt, -2.35 if i == 0 else -0.95)
        # o visor de nível e a boca de visita
        a = math.radians(-60 if i else -120)
        c, s = math.cos(a), math.sin(a)
        m = Matrix.Translation((x + (r - 0.05) * c, yc + (r - 0.05) * s, D + 1.25)) @ Vector((c, s, 0)).to_track_quat("Z", "Y").to_matrix().to_4x4()
        part.transformed(m, lambda: (solid_lathe(part, [(0.42, 0.0), (0.42, 0.22), (0.52, 0.22), (0.52, 0.30), (0.0, 0.32)], "Metal", 36),
                                     [part.tube((0.47 * math.cos(TAU * k / 16), 0.47 * math.sin(TAU * k / 16), 0.29), (0.47 * math.cos(TAU * k / 16), 0.47 * math.sin(TAU * k / 16), 0.34), 0.020, "Dark", 6, caps=True, smooth=False) for k in range(16)]))


def spiral(part, x, y, r, zt, a0):
    """A escada em volta de um reservatório: os degraus presos na chapa, a longarina de fora, o corrimão e a chegada no telhado."""
    n = round((zt - D) / 0.21)
    da = 0.27 / (r + 0.55)
    at = lambda rr, k, z: Vector((x + rr * math.cos(a0 + da * k), y + rr * math.sin(a0 + da * k), z))  # noqa: E731
    out = []
    for k in range(n + 1):
        z = D + (zt - D) * k / n
        if k:
            part.box(at(r + 0.52, k, z), (1.06, 0.30, 0.045), "Metal", rotation_z=a0 + da * k)
        out.append(at(r + 1.02, k, z))
        if k and k % 5 == 0:
            part.beam(at(r - 0.01, k, z - 0.75), at(r + 0.98, k, z - 0.06), 0.06, "Metal")
    part.sweep([p - UP * 0.05 for p in out], [0.07] * len(out), "Metal", sides=6, cap=True)
    for q in (0.55, 1.05):
        part.sweep([p + UP * q for p in out], [0.023] * len(out), "Accent", sides=8, cap=True)
    for p in (*out[::5], out[-1]):
        part.tube(p - UP * 0.05, p + UP * 1.07, 0.022, "Accent", 8, caps=True)
    # a guarda do telhado, aberta na chegada
    a1 = a0 + da * n
    ring = [Vector((x + (r - 0.05) * math.cos(a), y + (r - 0.05) * math.sin(a), zt + 0.03)) for a in (a1 + 0.12 + (TAU - 0.22) * k / 60 for k in range(61))]
    for q in (0.55, 1.05):
        part.sweep([p + UP * q for p in ring], [0.023] * 61, "Accent", sides=8, cap=True)
        part.tube(ring[0] + UP * q, out[-1] + UP * q, 0.022, "Accent", 8, caps=True)
    for p in ring[::3]:
        part.tube(p - UP * 0.02, p + UP * 1.07, 0.022, "Accent", 8, caps=True)


def pump_house(part):
    """A casa de bombas, entre os reservatórios e a bancada, e as duas adutoras: uma para os chuveiros, outra para a cortina dos baldes."""
    import container_props as CT  # noqa: PLC0415
    x0, x1, y0, y1 = PUMPS
    z1 = D + 5.2
    f, zs = V.faces(x0, x1, y0, y1), [D, D + 0.45, D + 3.4, z1]
    xs, ys = V.grid(x0, x1, 6), V.grid(y0, y1, 4)
    big, win = (xs[1], xs[3], zs[0], zs[2]), (xs[4], xs[5], zs[1], zs[2])
    V.facade(part, f["S"], xs, zs, [big, win])
    roller(part, f["S"], *big)
    V.glazing(part, f["S"], *win, 2, D + 1.15)
    V.facade(part, f["N"], xs, zs, [(xs[1], xs[5], zs[1], zs[2])])
    V.glazing(part, f["N"], xs[1], xs[5], zs[1], zs[2], 8, D + 1.15)
    for side in "EW":
        V.facade(part, f[side], ys, zs)
        CT.louver(part, V.raised(f[side], 0.085), (ys[1] + ys[2]) / 2, D + 3.7, 1.4, 0.8)
    N2.steel_door(part, f["S"], xs[5] + 0.45, xs[5] + 1.55, D + 0.02, D + 2.2)
    V.roof(part, x0, x1, y0, y1, z1)
    V.solar_roof(part, x0 + 0.3, x1 - 3.4, y0 + 0.3, y1 - 0.3, z1 + 0.12, 5, 4)
    V.rooftop_unit(part, x1 - 1.6, (y0 + y1) / 2, z1 + 0.12)
    # dos reservatórios à casa
    r, z = 0.50, D + 1.5
    ax0, ax1, ay0, ay1 = P.solid("Agua")
    yc = (ay0 + ay1) / 2
    ta, tb = ax0 + 9.0, ax1 - 9.0
    ya, yb = -62.0, -68.2
    xa = ta - math.sqrt(64.0 - (ya - yc) ** 2)
    pipe(part, [(xa + 0.10, ya, z), (x1 - 0.05, ya, z)], r, "Livery", flanges=False)
    N2.sleeve(part, (xa + 0.02, ya, z), (-1, 0, 0), r)
    ye = yc - math.sqrt(64.0 - 9.0)
    pipe(part, [(tb - 3.0, ye + 0.10, z), (tb - 3.0, yb, z), (x1 - 0.05, yb, z)], r, "Livery")
    G.joint(part, Vector((tb - 3.0, ye - 0.20, z)), Vector((0, 1, 0)), r)
    G.line_valve(part, Vector((tb - 7.2, yb, z)), (1, 0, 0), r)
    for x in (30.4, 37.6, 44.2):
        N2.trestle(part, x, yb, "x", [(0.0, r, z)])
    for y in (ya, yb):
        V.sleeve(part, f["E"], y, z, r)
    # e da casa à bancada: a primeira vai aos chuveiros da boca, a segunda à cortina dos baldes
    xm, zm = 9.8 + 0.58, 20.6 + 0.42
    yo = Y1 + 1.0
    r = 0.42
    for (xo, ys_, zo) in ((MAIN_X, -62.6, MAIN_Z), (xm, -66.4, zm)):
        pipe(part, [(x0 + 0.05, ys_, z), (xo, ys_, z), (xo, yo, z), (xo, yo, zo), (xo, Y1 - 0.02, zo)], r, "Livery")
        V.sleeve(part, f["W"], ys_, z, r)
        N2.sleeve(part, (xo, Y1, zo), (0, 1, 0), r)
        G.line_valve(part, Vector((xo, -69.7, z)), (0, 1, 0), r, up=(0, 0, 1))
        for zz in (6.0, 11.5, 17.0):
            part.box((xo, (Y1 + yo - r) / 2, zz), (0.30, yo - r - Y1 + 0.04, 0.16), "Metal")
            part.tube((xo, yo, zz - 0.06), (xo, yo, zz + 0.06), r + 0.03, "Dark", 32, caps=True)
        N2.trestle(part, xo, -71.3, "y", [(0.0, r, z)])
    # por dentro: os chuveiros têm um tronco que cruza os dois vãos por cima da base; o da cortina passa pela base
    for (_, yc_, _), rr, _ in BAYS:
        part.tube((MAIN_X, yc_ - HALF, MAIN_Z), (MAIN_X, yc_ + HALF, MAIN_Z), 0.34, "Livery", 28, caps=True)
        for s in (-1, 1):
            face = (lambda u, o, zz, s=s, yc_=yc_: (u, yc_ + s * (HALF - o), zz))
            V.sleeve(part, face, MAIN_X, MAIN_Z, 0.34)
            N2.sleeve(part, (xm, yc_ + s * (HALF - 0.0), zm), (0, -s, 0), 0.26)
            part.tube((MAIN_X, yc_ + s * 6.15 - 0.36, MAIN_Z), (MAIN_X, yc_ + s * 6.15 + 0.36, MAIN_Z), 0.39, "Metal", 28, caps=True)
        for u in (-3.0, 0.0, 3.0):
            part.box((MAIN_X, yc_ + u, (BASE + MAIN_Z - 0.3) / 2), (0.60, 0.26, MAIN_Z - 0.3 - BASE + 0.04), "Metal")


def basin(part):
    """A bacia de reúso: três raias por onde a água dá voltas e assenta, a passarela, e as duas bombas que a devolvem."""
    x0, x1, y0, y1 = P.solid("Bacia")
    a, b, c, d, h = x0 + 0.6, x1 - 0.8, y0 + 3.4, y1 - 0.6, 1.4
    t = 0.20
    for u0, u1, v0, v1 in ((a - t, b + t, c - t, c + t), (a - t, b + t, d - t, d + t), (a - t, a + t, c + t, d - t), (b - t, b + t, c + t, d - t)):
        span(part, u0, u1, v0, v1, D, D + h, "Concrete")
        span(part, u0 - 0.06, u1 + 0.06, v0 - 0.06, v1 + 0.06, D + h - 0.005, D + h + 0.09, "Concrete")
    part.quad([(a, c, D + 1.0), (b, c, D + 1.0), (b, d, D + 1.0), (a, d, D + 1.0)], "Glass", normal=(0, 0, 1))
    for k in range(1, 4):
        y = c + (d - c) * k / 4
        u0, u1 = (a + 3.6, b) if k % 2 else (a, b - 3.6)
        span(part, u0, u1, y - 0.15, y + 0.15, D, D + 1.28, "Concrete")
    for k in range(4):                          # as boias que seguram a sujeira, atravessadas em cada raia
        y = c + (d - c) * (k + 0.5) / 4
        w = (d - c) / 8 - 0.2
        for x in (a + 12.0, b - 12.0):
            for j in range(12):
                yy = y - w + 2 * w * (j + 0.5) / 12
                part.tube((x, yy - w / 13, D + 1.02), (x, yy + w / 13, D + 1.02), 0.13, "Accent", 16, caps=True)
    xm = (a + b) / 2                            # a passarela no meio, com as escadas nas duas pontas
    zt = D + h + 0.30
    N2.grate(part, xm - 0.7, xm + 0.7, c - 0.3, d + 0.3, zt)
    for s in (-1, 1):
        part.beam((xm + s * 0.66, c - 0.3, zt - 0.14), (xm + s * 0.66, d + 0.3, zt - 0.14), 0.08, "Metal", height=0.18)
        rail(part, (xm + s * 0.67, c - 0.27, zt), (xm + s * 0.67, d + 0.27, zt))
        ye = c - 0.3 if s < 0 else d + 0.3
        for k in range(6):
            zz = zt - (zt - D) * (k + 1) / 7
            span(part, xm - 0.62, xm + 0.62, *sorted((ye + s * 0.26 * k, ye + s * (0.26 * k + 0.28))), zz - 0.04, zz, "Metal")
        for q in (-0.66, 0.66):
            p, e = Vector((xm + q, ye - s * 0.02, zt - 0.10)), Vector((xm + q, ye + s * 1.62, D + 0.06))
            part.beam(p, e, 0.05, "Metal", height=0.20)
            part.tube(p + UP * 1.12, e + UP * 1.0, 0.021, "Accent", 12, caps=True)
            part.tube(e, e + UP * 1.02, 0.021, "Accent", 12, caps=True)
    span(part, b + t, P.solid("CanalDuplo")[0] - 0.25, -101.4, -98.6, D, D + 0.10, "Concrete")                   # a calha que traz a água dos canais
    for k, x in enumerate((a + 9.0, b - 9.0)):    # as bombas de retorno: puxam da bacia e devolvem por baixo do chão
        ins, out = H.pump(part, x, y0 + 1.35, "Livery", (0.0, 1.0), 1, 0.07, 0.07)
        p = ins[0][0]
        pipe(part, [p, (p.x - 0.50, p.y, p.z), (p.x - 0.50, p.y, D + 2.0), (p.x - 0.50, c + 1.1, D + 2.0), (p.x - 0.50, c + 1.1, D + 0.4)], 0.07, "Metal", flanges=False)
        solid_lathe(part, [(0.0, D), (0.13, D), (0.13, D + 0.45), (0.0, D + 0.45)], "Dark", 24, (p.x - 0.50, c + 1.1))          # o crivo, no fundo
        o = out[0]
        pipe(part, [o, (o.x, c - 0.62, o.z), (o.x + 1.6, c - 0.62, o.z), (o.x + 1.6, c - 0.62, D - 0.05)], 0.07, "Livery", flanges=False)
        solid_lathe(part, [(0.17, D), (0.17, D + 0.05), (0.07, D + 0.06)], "Metal", 24, (o.x + 1.6, c - 0.62))


# --- Esferas ------------------------------------------------------------------------------------------------------------------------------------------------

def spheres(part):
    """As esferas de oxigênio e de metano, na mesma bacia, e as duas linhas que vão, por trás da bancada, aos braços."""
    x0, x1, y0, y1 = P.solid("Esferas")
    yc, r = (y0 + y1) / 2, 7.4
    xa, xb = x0 + 10.5, x1 - 10.5
    N2.dike(part, x0 + 0.6, x1 - 0.6, y0 + 0.6, y1 - 0.6, 0.95, [(x1 - 0.6, yc - 5.0), (x0 + 0.6, yc + 5.0)])
    zc = 0.0
    for x, band in ((xa, "Livery"), (xb, "Accent")):
        zc = G.cryo_sphere(part, x, yc, r, "GlossWhite", 10, band)
    lane = -68.05
    lox, lng = D + 1.55, D + 2.45
    xl, xg = -DX - 3.9, -DX - 3.1               # onde cada uma sobe, por fora da base
    yl, yg = Y1 - 2.6, Y1 - 1.4
    yend = P.TWIN_A[1]
    pipe(part, [(xa, yc, zc - r + 0.05), (xa, yc, lox), (xa, lane, lox), (xl, lane, lox), (xl, yl, lox), (xl, yl, LOX_Z), (LOX_X, yl, LOX_Z), (LOX_X, yend + 0.95, LOX_Z)], 0.28, "Body")
    pipe(part, [(xb, yc, zc - r + 0.05), (xb, yc, lng), (xb, lane, lng), (xg, lane, lng), (xg, yg, lng), (xg, yg, LNG_Z), (LNG_X, yg, LNG_Z), (LNG_X, yend - 0.95, LNG_Z)], 0.22, "Accent")
    for x, z, rr in ((xa, lox, 0.28), (xb, lng, 0.22)):
        G.joint(part, Vector((x, yc, zc - r - 0.30)), UP, rr)
        G.line_valve(part, Vector((x, yc - 5.0, z)), (0, 1, 0), rr)
        N2.trestle(part, x, yc - 7.6, "y", [(0.0, rr, z)])
    for x in (-46.0, -39.0):
        N2.trestle(part, x, lane, "x", [(0.0, 0.28, lox)])
    for x in (-28.0, -21.6):                    # lado a lado na altura: um cavalete com dois andares
        N2.trestle(part, x, lane, "x", [(0.0, 0.28, lox)])
        for s in (-1, 1):
            part.box((x, lane + s * 0.40, (D + lng) / 2 - 0.14), (0.09, 0.09, lng - D - 0.26), "Metal")
            S.footing(part, x, lane + s * 0.40, 0.24)
        part.box((x, lane, lng - 0.27), (0.12, 0.90, 0.10), "Metal")
        part.tube((x - 0.03, lane, lng), (x + 0.03, lane, lng), 0.234, "Dark", 24, caps=True)
    G.line_valve(part, Vector((xl, -71.6, lox)), (0, 1, 0), 0.28)
    G.line_valve(part, Vector((xg, -71.6, lng)), (0, 1, 0), 0.22)
    face = -DX - 2.5
    for z in (5.5, 11.0, 16.5, 21.5):           # os grampos das subidas, na base de concreto
        for x, y, rr in ((xl, yl, 0.28), (xg, yg, 0.22)):
            part.box(((x + rr + face) / 2, y, z), (face - x - rr + 0.04, 0.16, 0.14), "Metal")
            part.tube((x, y, z - 0.05), (x, y, z + 0.05), rr + 0.016, "Dark", 28, caps=True)
    y = Y1 - 5.0                                # e os pés dos troncos, na beira da base
    while y > yend + 1.5:
        if not any(abs(y - (b[0][1] + q)) < 1.3 for b in BAYS for q in (-0.95, 0.95)):
            for x, z, rr in ((LOX_X, LOX_Z, 0.28), (LNG_X, LNG_Z, 0.22)):
                S.footing(part, x, y, 0.24, BASE)
                part.box((x, y, (BASE + z - rr) / 2), (0.10, 0.10, z - rr - BASE + 0.02), "Metal")
                part.tube((x, y - 0.04, z), (x, y + 0.04, z), rr + 0.016, "Dark", 28, caps=True)
        y -= 4.0
    for x, z, rr, ye in ((LOX_X, LOX_Z, 0.28, yend + 0.95), (LNG_X, LNG_Z, 0.22, yend - 0.95)):
        part.tube((x, ye - 0.40, z), (x, ye + 0.30, z), rr + 0.04, "Metal", 28, caps=True)                       # o fim do tronco, com o tê da última subida
        yb_ = P.TWIN_B[1] + (0.95 if x == LOX_X else -0.95)
        part.tube((x, yb_ - 0.34, z), (x, yb_ + 0.34, z), rr + 0.04, "Metal", 28, caps=True)


# --- Centro de operações ------------------------------------------------------------------------------------------------------------------------------------

def ops_center(part):
    """O centro de operações: o térreo recuado, com a entrada, e o andar de vidro inclinado em balanço, virado para as bancadas."""
    x0, x1, y0, y1 = P.solid("Controle")
    zf, z2 = D + 5.0, D + 11.6
    # o térreo
    a, b, c, d = x0 + 7.0, x1 - 1.0, y0 + 3.0, y1 - 3.0
    f, zs = V.faces(a, b, c, d), [D, D + 0.45, D + 3.6, zf - 0.18]
    xs, ys = V.grid(a, b, 7), V.grid(c, d, 14)
    way = (ys[6], ys[8], zs[0], zs[2])
    V.facade(part, f["E"], ys, zs, [(ys[1], ys[5], zs[1], zs[2]), way, (ys[9], ys[13], zs[1], zs[2])])
    V.sliding_door(part, f["E"], *way)
    for h in ((ys[1], ys[5], zs[1], zs[2]), (ys[9], ys[13], zs[1], zs[2])):
        V.glazing(part, f["E"], *h, 8, D + 1.10)
    V.facade(part, f["W"], ys, zs, [(ys[1], ys[13], zs[1], zs[2])])
    V.glazing(part, f["W"], ys[1], ys[13], zs[1], zs[2], 24, D + 1.10)
    for side in "NS":
        V.facade(part, f[side], xs, zs, [(xs[2], xs[5], zs[1], zs[2])])
        V.glazing(part, f[side], xs[2], xs[5], zs[1], zs[2], 6, D + 1.10)
    ym = (y0 + y1) / 2
    R.rounded(part, b + 0.85, ym, 0.95, 3.4, 0.10, D + 3.75, D + 3.95, "Livery", bevel=0.04)                     # a marquise, atirantada na laje: a pista passa logo adiante
    span(part, b + 0.25, b + 1.55, ym - 2.9, ym + 2.9, D + 3.72, D + 3.755, "LightPanel")
    for q in (-2.6, 0.0, 2.6):
        part.tube((b + 1.55, ym + q, D + 3.90), (b + 0.70, ym + q, zf - 0.17), 0.022, "Metal", 12, caps=True)
    # a laje do andar de cima, com o forro e as colunas inclinadas embaixo do balanço
    span(part, x0 + 1.9, x1, y0, y1, zf - 0.20, zf + 0.35, "Body")
    span(part, x0 + 2.3, a - 0.3, y0 + 0.4, y1 - 0.4, zf - 0.23, zf - 0.19, "Livery2")
    for k in range(5):
        y = y0 + 5.0 + (y1 - y0 - 10.0) * k / 4
        S.footing(part, a - 0.75, y, 0.55)
        part.tube((a - 0.75, y, D), (x0 + 3.4, y, zf - 0.18), 0.22, "Metal", 26, caps=True)
        span(part, x0 + 2.8, a - 0.6, y + 3.0 - 0.08, y + 3.0 + 0.08, zf - 0.26, zf - 0.22, "LightPanel") if k < 4 else None
    zb = zf + 0.35
    # a frente de vidro, inclinada para fora: cada pano no seu caixilho
    bot, top = Vector((x0 + 2.3, 0, zb)), Vector((x0 + 0.1, 0, z2))
    n = 20
    u = (top - bot).normalized()
    nrm = Vector((-u.z, 0, u.x))
    part.quad([bot + nrm * 0.02 + Vector((0, y0 + 0.4, 0)), bot + nrm * 0.02 + Vector((0, y1 - 0.4, 0)), top + nrm * 0.02 + Vector((0, y1 - 0.4, 0)), top + nrm * 0.02 + Vector((0, y0 + 0.4, 0))], "Glass", normal=nrm)
    part.quad([bot - nrm * 0.06 + Vector((0, y0 + 0.4, 0)), bot - nrm * 0.06 + Vector((0, y1 - 0.4, 0)), top - nrm * 0.06 + Vector((0, y1 - 0.4, 0)), top - nrm * 0.06 + Vector((0, y0 + 0.4, 0))], "Dark", normal=-nrm)
    for k in range(n + 1):
        o = Vector((0, y0 + 0.4 + (y1 - y0 - 0.8) * k / n, 0))
        part.beam(bot + o, top + o, 0.09, "Metal", height=0.24, up=nrm)
    for t in (0.012, 0.36, 0.985):
        p = bot.lerp(top, t)
        part.beam(p + Vector((0, y0 + 0.4, 0)), p + Vector((0, y1 - 0.4, 0)), 0.12, "Metal", height=0.20, up=nrm)
    # os lados: um triângulo de vidro na frente e as placas atrás
    xw, xe = x0 + 5.0, x1 - 0.4
    zs = [zb, zb + 1.0, zb + 4.2, z2]
    f = V.faces(xw, xe, y0 + 0.4, y1 - 0.4)
    xs, ys = V.grid(xw, xe, 8), V.grid(y0 + 0.4, y1 - 0.4, 16)
    for side, y, s in (("N", y0 + 0.4, -1), ("S", y1 - 0.4, 1)):
        part.quad([(bot.x, y, zb), (xw, y, zb), (xw, y, z2), (top.x, y, z2)], "Glass", normal=(0, s, 0))
        part.quad([(bot.x, y - s * 0.12, zb), (xw, y - s * 0.12, zb), (xw, y - s * 0.12, z2), (top.x, y - s * 0.12, z2)], "Dark", normal=(0, -s, 0))
        for t in (0.0, 0.5, 1.0):
            part.beam((bot.x + (xw - bot.x) * t, y, zb), (top.x + (xw - top.x) * t, y, z2), 0.10, "Metal", height=0.20)
        for t in (0.02, 0.45, 0.98):
            part.beam((bot.x + (top.x - bot.x) * t, y, zb + (z2 - zb) * t), (xw, y, zb + (z2 - zb) * t), 0.18, "Metal", height=0.09)
        h = (xs[1], xs[6], zs[1], zs[2])
        V.facade(part, f[side], xs, zs, [h])
        V.glazing(part, f[side], *h, 10, zs[1] + 0.9)
    h = (ys[2], ys[14], zs[1], zs[2])
    V.facade(part, f["E"], ys, zs, [h])
    V.glazing(part, f["E"], *h, 24, zs[1] + 0.9)
    # a cobertura: a aba na cor da empresa, as placas solares, as unidades de ar e a antena
    V.roof(part, x0 + 0.1, x1, y0 + 0.2, y1 - 0.2, z2, 0.9)
    zt = z2 + 0.12
    V.solar_roof(part, x0 + 1.0, x1 - 10.5, y0 + 1.5, y1 - 1.5, zt, 7, 14)
    for y in (y0 + 7.0, y0 + 11.0, y1 - 11.0, y1 - 7.0):
        V.rooftop_unit(part, x1 - 4.0, y, zt)
    xd, yd = x1 - 6.0, ym
    solid_lathe(part, [(1.1, zt), (1.1, zt + 0.35), (0.42, zt + 0.40), (0.34, zt + 2.2), (0.5, zt + 2.3), (0.5, zt + 2.6), (0.0, zt + 2.6)], "Body", 40, (xd, yd))
    m = Matrix.Translation((xd, yd, zt + 3.35)) @ Matrix.Rotation(math.radians(-52), 4, "Y")

    def dish():
        prof = [(2.4 * t, 0.82 * t * t) for t in (k / 16 for k in range(17))]
        part.lathe(prof, "GlossWhite", 64)
        part.lathe([(rr, z - 0.03) for rr, z in prof][::-1], "Body", 64)
        part.lathe([(2.4, 0.79), (2.44, 0.80), (2.44, 0.84), (2.4, 0.82)], "Metal", 64, smooth=False)
        solid_lathe(part, [(0.0, -0.75), (0.36, -0.75), (0.36, -0.30), (0.62, -0.12), (0.62, 0.05)], "Metal", 32)
        for k in range(8):
            c, s = math.cos(TAU * k / 8), math.sin(TAU * k / 8)
            S.plate(part, [(0.55 * c, 0.55 * s, -0.24), (0.55 * c, 0.55 * s, 0.02), (1.9 * c, 1.9 * s, 0.49)], 0.03, "Metal")
        for k in range(3):
            c, s = math.cos(TAU * k / 3), math.sin(TAU * k / 3)
            part.tube((2.1 * c, 2.1 * s, 0.61), (0.10 * c, 0.10 * s, 2.05), 0.025, "Metal", 10, caps=True)
        solid_lathe(part, [(0.0, 1.80), (0.10, 1.80), (0.16, 2.0), (0.16, 2.2), (0.0, 2.22)], "Dark", 24)
    part.transformed(m, dish)
    part.beam((xd, yd, zt + 2.5), m @ Vector((0, 0, -0.60)), 0.55, "Metal", height=0.45)
    # a calçada da entrada
    span(part, x1 - 0.9, x1 + 0.8, ym - 3.4, ym + 3.4, D, D + 0.06, "Concrete")


# --- Pátio ---------------------------------------------------------------------------------------------------------------------------------------------------

def yard(part, start):
    N2.yard(part, start, 3)
    for (_, y, _), g in ((P.TWIN_A, 7.0), (P.TWIN_B, 5.0)):
        put(part, 0, y, 0, 0, lambda: G.rails_in_deck(part, "x", 18.2, 97.5, g))
        for s in (-1, 1):
            put(part, 17.9, y + s * g / 2, D, 0, lambda: (R.rounded(part, 0, 0, 0.32, 0.45, 0.05, 0.0, 0.75, "Concrete", bevel=0.05), part.tube((0.30, 0, 0.55), (0.62, 0, 0.55), 0.12, "Dark", 20, caps=True), part.tube((0.60, 0, 0.55), (0.66, 0, 0.55), 0.18, "Accent", 24, caps=True)))
    for x, y, top in P.MASTS[3]:
        N2.lightning_pole(part, x, y, top, (-1.0, 0.0), 1.0, 0.24, 9)
    for x, y, t in ((30.0, -126.0, (0, -111, 40.0)), (30.0, -75.4, (0, -92, 40.0)), (-66.0, -72.0, (-40, -90, 6.0)), (68.0, -20.0, (40, -50, 6.0)), (-70.0, -30.0, (-45, -52, 8.0))):
        G.flood_mast(part, x, y, 22.0, t, 2, 4)
    for x, y in ((24.0, -73.6), (24.0, -128.0), (-68.0, -64.0), (70.0, -24.0)):
        hydrant(part, x, y)
    H.monitor(part, -66.4, -52.0, 0.0)
    H.monitor(part, -19.6, -56.0, 180.0)
    for x, y, a in ((21.0, -124.6, (0, -111)), (21.0, -76.0, (0, -89))):
        G.camera_post(part, "", (x, y, D + 2.4), a, base=D)
    import car as C  # noqa: PLC0415
    put(part, 70.0, -40.0, D, 90, lambda: C.van(part))
    for k, sl in enumerate(("GlossSilver", "GlossWhite", "GlossBlue")):
        put(part, 84.0 + 3.4 * k, -21.6, D, 90, lambda: C.car(part, ("hatch", "suv", "hatch")[k], sl))
    for x, y in ((22.0, -82.5), (22.0, -95.5), (22.0, -103.5), (22.0, -118.5)):
        truck.cone(part, x, y)


def build(part):
    start = S.bench_head(part, -1)
    N2.cell(part, -1)
    N2.silencer(part)
    N2.piers(part, sunk=False)
    N2.canal(part)
    N2.frame(part)
    N2.floors(part, roofed=True)
    N2.stairs(part, wall=WALL + 0.02)
    N2.thrust_ring(part)
    N2.umbilicals(part, wall=WALL)
    tower_skin(part)
    tower_roof(part)
    diffuser(part)
    N2.water_tower(part)
    N2.deluge_main(part, ((6.78, 0.0, 11.42), (2.72, 0.0, 11.42)))
    N2.sleeve(part, (6.78, -6.40, 11.42), (0, 1, 0), 0.36)
    N2.tank_farm(part)
    N2.cell_lines(part)
    N2.bunker(part)
    steam_plant(part)
    pylons(part)
    for b in BAYS:
        bay(part, *b)
    risers(part)
    crown(part)
    escape(part)
    lanes(part)
    reservoirs(part)
    pump_house(part)
    basin(part)
    spheres(part)
    ops_center(part)
    yard(part, start)
