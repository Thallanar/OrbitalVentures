"""Nível 1 da bancada de teste: o improviso caprichado. Um motor deitado ao ar livre, sob um toldo, com uma rampa blindada que joga o jato para cima, os
tanques em cima de uma carreta e a sala de controle em dois contêineres empilhados, atrás de barreiras."""

import math
from types import SimpleNamespace

from mathutils import Matrix, Vector

import build_factory as FB
import build_hangar as B
import container_props as CT
import launchpad_n1 as L1
import pad_props as G
import payload_props as Y
import props as R
import skid_props as H
import teststand_params as P
import teststand_props as S
import truck
from lab_props import solid_lathe

D, TAU, YB = P.DECK_Z, 2 * math.pi, P.BENCH[1]
span, put = G.span, G.put
YT = 74.5                           # o eixo da carreta


# --- Rampa ------------------------------------------------------------------------------------------------------------------------

def burn(part, c, a0, a1, n, r0, reach, tones, seed):
    """Fuligem em leque sobre um plano: de `r0` para fora de `c`, cada setor acaba numa ponta fina de comprimento sorteado, e cada tom entra no seguinte.
    Uma mancha de borda recortada parecia um adesivo."""
    rng = B.seeded(f"fuligem {seed}")
    for i, (slot, size) in enumerate(tones):
        z = c[2] + 0.003 + 0.0025 * i
        at = lambda a, r: (c[0] + r * math.cos(a), c[1] + r * math.sin(a), z)  # noqa: E731, B023
        full = [r0 + reach(a0 + (a1 - a0) * k / n) * size * 0.52 for k in range(n + 1)]
        for k in range(n):
            a, b = a0 + (a1 - a0) * k / n, a0 + (a1 - a0) * (k + 1) / n
            m = a + (b - a) * rng.uniform(0.2, 0.8)
            tip = r0 + reach(m) * size * (0.60 + 0.55 * rng.random() ** 1.8)
            inner = [at(a, r0), at(b, r0)] if r0 > 0 else [(c[0], c[1], z)]
            part.quad([*inner, at(b, full[(k + 1) % n if a1 - a0 > 6.2 else k + 1]), at(m, tip), at(a, full[k])], slot, normal=(0, 0, 1))


def ramp(part):
    """O defletor: uma cunha de concreto com a face forrada de chapas parafusadas, queimadas onde o jato bate, e a barra de água no pé."""
    prof = [(-11.0, D), (-11.0, D + 0.25), (-16.3, D + 5.4), (-18.2, D + 5.4), (-20.0, D)]
    half = 4.0
    for (xa, za), (xb, zb) in zip(prof, prof[1:]):
        part.quad([(xa, YB - half, za), (xa, YB + half, za), (xb, YB + half, zb), (xb, YB - half, zb)], "Concrete", normal=(zb - za, 0, xa - xb))
    for s in (-1, 1):
        part.quad([(x, YB + s * half, z) for x, z in prof], "Concrete", normal=(0, s, 0))
        for z in (1.45, 2.75, 4.05):            # as juntas das formas, dos dois lados
            xa = -11.0 - 5.3 * (z - 0.25) / 5.15
            xb = -20.0 + 1.8 * z / 5.4
            span(part, xb + 0.01, xa - 0.01, YB + s * (half - 0.01), YB + s * (half + 0.005), D + z - 0.008, D + z + 0.008, "Dark")
        for x in (-16.8, -17.7):
            part.sweep([(x - 0.1, YB + s * 3.2, D + 5.38), (x - 0.09, YB + s * 3.2, D + 5.52), (x, YB + s * 3.2, D + 5.58), (x + 0.09, YB + s * 3.2, D + 5.52), (x + 0.1, YB + s * 3.2, D + 5.38)],
                       [0.018] * 5, "Metal", sides=10)
    d = Vector((-5.3, 0, 5.15)).normalized()
    n = Vector((d.z, 0, -d.x))
    m = Matrix.Translation((-11.0, YB, D + 0.25)) @ Matrix((Vector((0, 1, 0)), d, n)).transposed().to_4x4()
    rng = B.seeded("rampa")
    w, h, gap, th = 1.45, 1.72, 0.014, 0.03

    def plates():
        for i in range(4):
            for j in range(4):
                u, v = (i - 1.5) * w, 0.22 + (j + 0.5) * h
                part.box((u, v, th / 2 - 0.004), (w - gap, h - gap, th), "Nozzle", panel=rng.random())
                for a in (-1, 0, 1):
                    for b in (-1, 1):
                        part.tube((u + a * (w / 2 - 0.10), v + b * (h / 2 - 0.10), th - 0.008), (u + a * (w / 2 - 0.10), v + b * (h / 2 - 0.10), th + 0.014), 0.024, "Metal", 6, caps=True, smooth=False)
        up = lambda a: 1.15 + 2.1 * max(math.sin(a), 0.0) ** 2 + 0.25 * abs(math.cos(a))  # noqa: E731 — o jato bate e escorre para cima
        burn(part, (0.0, 2.75, th), 0.0, TAU, 240, 0.0, up, (("SootHeavy", 1.0), ("Dark", 0.55)), "rampa")
    part.transformed(m, plates)
    x = -10.62                                  # a barra de água: corre no pé da rampa, e cada bico aponta para a chapa
    part.tube((x, YB - 3.6, D + 0.30), (x, YB + 3.6, D + 0.30), 0.055, "Livery", 18, caps=True)
    for k in range(7):
        y = YB - 3.0 + k
        part.tube((x, y, D + 0.30), (x - 0.05, y, D + 0.44), 0.020, "Metal", 10, caps=True)
        part.tube((x - 0.045, y, D + 0.42), (x - 0.085, y, D + 0.52), 0.032, "Metal", 12, caps=True)
    for y in (YB - 3.3, YB - 1.5, YB + 1.5, YB + 3.3):
        S.footing(part, x, y, 0.18)
        part.box((x, y, D + 0.13), (0.05, 0.05, 0.25), "Livery2")
    # o chão entre o motor e a rampa
    wide = 0.36
    burn(part, (0.0, YB, D), math.pi - wide, math.pi + wide, 170, 3.42, lambda a: 0.5 + 6.6 * max(math.cos((a - math.pi) / wide * math.pi / 2), 0.0) ** 0.8,
         (("SootLight", 1.0), ("Soot", 0.72), ("SootHeavy", 0.42)), "chao")


# --- Toldo ------------------------------------------------------------------------------------------------------------------------

def canopy(part, xs=(-2.0, 2.5, 7.0), YB=YB, hy=4.6, h0=D + 5.7, h1=D + 7.2, stay=(1.8, 2.0)):  # noqa: N803
    """O toldo: três pórticos de tubo, com sapatas, as vigas e a lona, que cede entre eles; os estais descem a blocos de concreto, a `stay` dos cantos."""
    k0 = hy / 4.6                               # as medidas dos reforços acompanham a largura
    for x in xs:
        for s in (-1, 1):
            y = YB + s * hy
            S.footing(part, x, y, 0.36)
            part.tube((x, y, D + 0.01), (x, y, h0), 0.055, "Metal", 18, caps=True)
            part.tube((x, y, h0), (x, YB, h1), 0.042, "Metal", 14)
            part.tube((x, y, h0 - 0.9 * k0), (x, YB + s * (hy - 1.15 * k0), h0 + (h1 - h0) * 1.15 * k0 / hy), 0.026, "Metal", 12, caps=True)
        part.tube((x, YB - 1.9 * k0, h1 - (h1 - h0) * 1.9 * k0 / hy), (x, YB + 1.9 * k0, h1 - (h1 - h0) * 1.9 * k0 / hy), 0.028, "Metal", 12, caps=True)          # a linha que amarra o pórtico
        part.tube((x, YB, h1 - (h1 - h0) * 1.9 * k0 / hy), (x, YB, h1), 0.026, "Metal", 12)
    for y, z in ((YB - hy, h0), (YB, h1), (YB + hy, h0)):
        part.tube((xs[0] - 0.12, y, z), (xs[-1] + 0.12, y, z), 0.042, "Metal", 14, caps=True)
    nx, ny = 36, 28

    def cloth(i, j, off):
        t, v = i / nx, 2 * j / ny - 1
        x = xs[0] - 0.12 + (xs[-1] - xs[0] + 0.24) * t
        bay = min(max((x - xs[0]) / (xs[1] - xs[0]) % 1.0, 0.0), 1.0) if xs[0] < x < xs[-1] else 0.0
        sag = 0.044 * (xs[1] - xs[0]) * 4 * bay * (1 - bay) * math.sin(math.pi * abs(v)) ** 0.8
        return Vector((x, YB + v * (hy + 0.05), h1 - (h1 - h0) * abs(v) + 0.046 - sag + off))
    for off, slot, flip in ((0.010, "Livery", False), (0.0, "Livery2", True)):
        rows = [[cloth(i, j, off) for j in range(ny + 1)] for i in range(nx + 1)]
        part.grid(rows if not flip else rows[::-1], slot)
    for s, j in ((-1, 0), (1, ny)):             # a barra que cai na beira, com os ilhós amarrados na viga
        for i in range(nx):
            a, b = cloth(i, j, 0.005), cloth(i + 1, j, 0.005)
            da, db = (0.20 + 0.03 * math.cos(TAU * k / 6) for k in (i, i + 1))
            q = [a, b, b - Vector((0, 0, db)), a - Vector((0, 0, da))]
            for o in (0.0, 0.008):
                part.quad([p + Vector((0, s * o, 0)) for p in q], "Livery", normal=(0, s if o else -s, 0))
    for i in (0, nx):                           # o debrum das duas pontas
        edge = [cloth(i, j, 0.005) for j in range(ny + 1)]
        part.sweep(edge, [0.014] * len(edge), "Dark", sides=8, cap=True)
    for x, way in ((xs[0], -1), (xs[-1], 1)):
        for s in (-1, 1):
            foot = Vector((x + way * stay[0], YB + s * (hy + stay[1]), D + 0.44))
            top = Vector((x, YB + s * hy, h0 - 0.10))
            R.rounded(part, foot.x, foot.y, 0.32, 0.32, 0.04, D, D + 0.36, "Concrete", bevel=0.04)
            part.tube(foot - Vector((0, 0, 0.10)), foot + Vector((0, 0, 0.03)), 0.022, "Metal", 10, caps=True)
            u = (top - foot).normalized()
            part.tube(foot, top, 0.009, "Metal", 8, caps=True)
            part.tube(foot + u * 0.25, foot + u * 0.65, 0.024, "Metal", 10, caps=True)       # o esticador
            part.tube(top - u * 0.02, (x, YB + s * hy, h0 - 0.10), 0.016, "Metal", 8, caps=True)


# --- Carreta dos tanques ------------------------------------------------------------------------------------------------------------

def cradle(part, x, y, zc, r, z0, w=0.14):
    """Berço de chapa sob um tanque deitado: a curva acompanha o casco, com a cinta por cima."""
    a = [math.radians(-90 + 52 * k / 7) for k in range(-7, 8)]
    arc = [(y + (r - 0.006) * math.cos(t), zc + (r - 0.006) * math.sin(t)) for t in a]
    lo, hi = arc[0], arc[-1]
    for s in (-1, 1):
        for (ya, za), (yb, zb) in zip(arc, arc[1:]):
            part.quad([(x + s * w / 2, ya, z0), (x + s * w / 2, yb, z0), (x + s * w / 2, yb, zb), (x + s * w / 2, ya, za)], "Accent", normal=(s, 0, 0))
    for (yy, zz), s in ((lo, -1), (hi, 1)):
        part.quad([(x - w / 2, yy, z0), (x + w / 2, yy, z0), (x + w / 2, yy, zz), (x - w / 2, yy, zz)], "Accent", normal=(0, s, 0))
    part.box((x, y, z0 + 0.01), (w + 0.16, hi[0] - lo[0] + 0.10, 0.02), "Accent")
    part.transformed(FB.along_x(x - 0.045, y, zc), lambda: solid_lathe(part, [(r - 0.002, 0.0), (r + 0.010, 0.0), (r + 0.010, 0.09), (r - 0.002, 0.09)], "Dark", 64))


def flatbed(part):
    """A prancha: duas longarinas em I, as travessas, o assoalho de madeira, os dois eixos de rodado duplo, os pés de apoio e as lanternas."""
    zf, x0, x1 = D + 1.36, -7.0, 7.0
    for s in (-1, 1):
        c = YT + s * 0.48
        for dz, h, w in ((0.17, 0.32, 0.016), (0.015, 0.02, 0.15), (0.325, 0.02, 0.15)):
            part.box((0.0, c, D + 1.0 + dz), (x1 - x0 - 0.1, w, h), "Accent")
        span(part, x0, x1, YT + s * 1.22, YT + s * 1.28, zf - 0.12, zf + 0.055, "Accent")
        for k in range(14):                     # os encaixes dos fueiros e as faixas refletivas
            x = x0 + 0.5 + k
            part.box((x, YT + s * 1.30, zf - 0.03), (0.09, 0.05, 0.11), "Dark")
            part.box((x + 0.5, YT + s * 1.283, zf - 0.03), (0.36, 0.008, 0.05), "GlossRed" if k % 2 else "GlossWhite")
        span(part, x0 - 0.03, x0 + 0.02, YT + s * 0.72, YT + s * 1.16, zf - 0.25, zf - 0.115, "Dark")         # as lanternas de trás
        for k in range(3):
            part.tube((x0 - 0.05, YT + s * (0.80 + 0.14 * k), zf - 0.185), (x0 - 0.02, YT + s * (0.80 + 0.14 * k), zf - 0.185), 0.048, "GlossRed" if k else "GlossYellow", 18, caps=True)
        part.box((x0 + 0.35, YT + s * 0.48, D + 0.83), (0.08, 0.08, 0.36), "Dark")
        part.box((4.3, YT + s * 0.80, D + 0.72), (0.13, 0.13, 0.98), "Metal")                      # os pés de apoio
        part.box((4.3, YT + s * 0.80, D + 0.16), (0.09, 0.09, 0.30), "Metal")
        part.box((4.3, YT + s * 0.80, D + 0.015), (0.32, 0.32, 0.03), "Metal")
        part.beam((4.3, YT + s * 0.80, D + 0.55), (5.1, YT + s * 0.50, D + 1.01), 0.06, "Metal")
        for x in (-3.55, -6.42):                # os para-barros
            span(part, x - 0.01, x + 0.01, YT + s * 0.70, YT + s * 1.22, D + 0.24, zf - 0.02, "Dark")
        for x, way in ((-4.35 + 0.41, 1), (-5.65 - 0.41, -1)):
            truck.chock(part, x, YT + s * 1.05, way)
    part.box((x0 + 0.35, YT, D + 0.62), (0.10, 2.3, 0.12), "Metal")
    part.box((4.3, YT, D + 1.10), (0.12, 1.72, 0.12), "Dark")
    for k in range(15):
        x = x0 + 0.35 + k * 0.95
        part.box((x, YT, zf - 0.035), (0.07, 2.46, 0.075), "Dark")
    for k in range(10):
        y = YT - 1.215 + 0.243 * (k + 0.5)
        span(part, x0 + 0.06, x1 - 0.06, y - 0.117, y + 0.117, zf, zf + 0.045, "Wood")
    for x in (x0 + 0.03, x1 - 0.03):
        span(part, x - 0.03, x + 0.03, YT - 1.28, YT + 1.28, zf - 0.12, zf + 0.055, "Accent")
    for x in (-5.65, -4.35):
        truck.axle(part, x, YT, True, 1.02)
    part.tube((6.0, YT, D + 0.88), (6.0, YT, D + 1.02), 0.045, "Metal", 18, caps=True)             # o pino-rei e a mesa dele
    part.box((6.0, YT, D + 1.01), (1.2, 1.1, 0.03), "Metal")
    return zf + 0.045


def hazard(part, x, zc, r, s, yc=YT):
    """O losango de risco e o painel de segurança, colados na curva do tanque."""
    def patch(xc, off, slot, width, h, up=0.0):
        n = 14
        for k in range(n):
            q = [((k + i) / n) * 2 - 1 for i in (0, 1)]
            pts = []
            for t, ends in ((q[0], (-1, 1)), (q[1], (1, -1))):
                a = (t * h + up) / r
                pts += [(xc + e * width(t), yc + s * (r + off) * math.cos(a), zc + (r + off) * math.sin(a)) for e in ends]
            pts = [p for i, p in enumerate(pts) if (Vector(p) - Vector(pts[i - 1])).length > 1e-4]
            part.quad(pts, slot, normal=(0, s, 0))
    for off, slot, w in ((0.006, "GlossWhite", 0.27), (0.009, "Accent", 0.235)):
        patch(x - 0.32, off, slot, lambda t, w=w: w * (1 - abs(t)), w)
    for off, slot, w, h in ((0.006, "Dark", 0.22, 0.16), (0.009, "Accent", 0.205, 0.145)):
        patch(x + 0.30, off, slot, lambda t, w=w: w, h)
    patch(x + 0.30, 0.012, "Dark", lambda t: 0.205, 0.008)


def tank(part, x0, x1, zc, z0, slot, inlet):
    """Um tanque da carreta, nos berços: a faixa, a boca de visita, os alívios, o nível e a saída com registro. Devolve a boca da mangueira (posição, direção)."""
    r = 1.0
    part.transformed(FB.along_x(x0, YT, zc), lambda: FB.tank(part, r, x1 - x0, slot, 64, welds=True))
    for t in (0.2, 0.8):
        cradle(part, x0 + (x1 - x0) * t, YT, zc, r, z0)
    xm = (x0 + x1) / 2
    if slot == "Body":
        for s in (-1, 1):
            a = math.pi / 2 * s                 # a faixa da empresa, só nos lados
            part.transformed(FB.along_x(x0 + 1.55, YT, zc), lambda a=a: part.lathe([(r + 0.004, 0.0), (r + 0.004, x1 - x0 - 3.1)], "Livery", 144, theta0=a - 0.16, theta1=a + 0.16))
    zt = zc + r
    solid_lathe(part, [(0.30, zt - 0.06), (0.30, zt + 0.10), (0.36, zt + 0.10), (0.36, zt + 0.15), (0.0, zt + 0.16)], "Metal", 32, (xm, YT))
    for k in range(12):
        a = TAU * k / 12
        part.tube((xm + 0.33 * math.cos(a), YT + 0.33 * math.sin(a), zt + 0.15), (xm + 0.33 * math.cos(a), YT + 0.33 * math.sin(a), zt + 0.175), 0.018, "Dark", 6, caps=True, smooth=False)
    for dx in (-0.62, 0.62):
        G.valve(part, xm + dx, YT, zt - 0.02, 0.42, 0.045)
    part.sweep([(xm - 1.05, YT, zt - 0.02), (xm - 1.05, YT, zt + 0.42), (xm - 1.08, YT, zt + 0.50), (xm - 1.16, YT, zt + 0.52), (xm - 1.24, YT, zt + 0.47), (xm - 1.25, YT, zt + 0.40)], [0.035] * 6, "Metal", sides=14, cap=True)
    part.tube((xm - 1.25, YT, zt + 0.415), (xm - 1.25, YT, zt + 0.375), 0.042, "Dark", 16, caps=True)          # a tela da boca
    for s in (-1, 1):
        hazard(part, xm, zc, r, s)
    # a saída: um bocal soldado de frente no casco, embaixo; o cano vira para o lado do banco, com o registro e o flange onde a mangueira engata
    a, out = math.radians(-130), YT - 1.64
    d = Vector((0, math.cos(a), math.sin(a)))
    c = Vector((inlet, YT, zc))
    knee = c + d * (r + 0.17)
    end = Vector((inlet, out, knee.z))
    G.bend_pipe(part, [c + d * (r - 0.03), knee, end], 0.055, "Metal", flanges=False, bend=1.5)
    part.transformed(Matrix.Translation(c + d * (r - 0.012)) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4(),
                     lambda: solid_lathe(part, [(0.115, 0.0), (0.115, 0.020), (0.070, 0.026), (0.056, 0.045)], slot, 32))          # a chapa de reforço e a solda
    G.line_valve(part, Vector((inlet, YT - 1.22, knee.z)), (0, -1, 0), 0.055)
    G.joint(part, end + Vector((0, 0.045, 0)), Vector((0, 1, 0)), 0.055)
    S.footing(part, inlet, YT - 0.98, 0.12, z0, 0.010)
    part.box((inlet, YT - 0.98, (z0 + knee.z - 0.05) / 2), (0.04, 0.04, knee.z - 0.05 - z0), "Metal")
    part.box((inlet, YT - 0.98, knee.z - 0.057), (0.13, 0.05, 0.014), "Metal")
    # o visor de nível, na lateral
    gx = x1 - 0.95
    gy = YT - r - 0.05
    part.tube((gx, gy, zc - 0.40), (gx, gy, zc + 0.40), 0.016, "Glass", 12, caps=True)
    for z in (zc - 0.40, zc + 0.40):
        part.tube((gx, gy, z), (gx, YT - math.sqrt(r * r - (z - zc) ** 2) + 0.03, z), 0.014, "Metal", 10, caps=True)
        part.tube((gx, gy, z - 0.025), (gx, gy, z + 0.025), 0.026, "Metal", 12, caps=True)
    return end, Vector((0, -1, 0))


def propellants(part):
    top = flatbed(part)
    zc = top + 0.26 + 1.0
    lox = tank(part, 0.45, 6.55, zc, top, "Metal", 2.75)
    fuel = tank(part, -6.55, -0.45, zc, top, "Body", -2.75)
    for port, name, bow in ((lox, "lox", 1.0), (fuel, "fuel", -0.8)):        # as mangueiras, pelo chão, até as duas bocas do banco
        x, y, z = S.INLET_X[name], YB + S.INLET_Y, S.INLET_Z
        px = port[0].x
        H.hose(part, port, ((x, y, z), (0, 1, 0)), 0.055, [(px + bow * 0.12, YT - 3.0), (px + bow * 0.25, YB + 9.6), (x + (px - x) * 0.40, YB + 7.2), (x + bow * 0.10, YB + 4.9)])
    L1.gas_basket(part, 9.6, 72.6, "Livery2")
    L1.gas_basket(part, 11.9, 72.6, "Body")


# --- Controle ----------------------------------------------------------------------------------------------------------------------

def upper_office(part):
    """O contêiner de cima, de onde se vê o teste: duas janelas largas, a porta e a passarela com a escada. No sistema do contêiner; a frente é −Y."""
    wins, way = [(-2.72, -1.02, 0.95, 2.06), (-0.62, 1.08, 0.95, 2.06)], (1.55, 2.51, 0.17, 2.30)
    CT.shell(part, "Body", -1, {-1: [*wins, way]})
    f = CT.long_side(-1)
    for w in wins:
        CT.window(part, f, *w, blind=0.22)
    CT.door(part, f, *way)
    CT.air_unit(part, CT.short_side(1), 0.10, 1.30)
    CT.louver(part, CT.long_side(1), -1.6, 2.05)
    top, a, b, o1 = 0.17, -3.0, 3.0, 1.12       # a passarela, na altura da soleira
    ground = -CT.LZ - 0.15
    for c, d, e, g in ((a, b, 0.012, 0.07), (a, b, o1 - 0.06, o1), (a, a + 0.06, 0.07, o1 - 0.06), (b - 0.06, b, 0.07, o1 - 0.06), (-0.03, 0.03, 0.07, o1 - 0.06)):
        CT.box(part, f, c, d, e, g, top - 0.14, top - 0.002, "Metal")
    n = 132
    for k in range(1, n):
        u = a + (b - a) * k / n
        CT.box(part, f, u - 0.0035, u + 0.0035, 0.04, o1 - 0.03, top - 0.034, top, "Metal")
    for k in range(1, 5):
        o = 0.07 + (o1 - 0.13) * k / 5
        CT.box(part, f, a + 0.03, b - 0.03, o - 0.004, o + 0.004, top - 0.030, top - 0.008, "Metal")
    for u in (a + 0.05, 1.12, b - 0.05):        # os pés, com as mãos-francesas
        CT.box(part, f, u - 0.045, u + 0.045, o1 - 0.10, o1 - 0.01, ground, top - 0.14, "Metal")
        CT.box(part, f, u - 0.11, u + 0.11, o1 - 0.17, o1 + 0.06, ground, ground + 0.015, "Metal")
        part.beam(f(u, o1 - 0.055, top - 0.75), f(u, o1 - 0.62, top - 0.13), 0.045, "Metal")
    rail = lambda p, q, posts: _rail(part, p, q, posts)  # noqa: E731
    rail(f(a + 0.03, o1 - 0.03, top), f(b - 0.03, o1 - 0.03, top), 5)
    rail(f(a + 0.03, 0.10, top), f(a + 0.03, o1 - 0.03, top), 1)
    # a escada desce para o lado +X do contêiner
    run, rise = 3.05, top - ground
    m = 14
    for o in (0.16, o1 - 0.03):
        p, q = Vector(f(b - 0.02, o, top - 0.10)), Vector(f(b + run, o, ground + 0.10))
        part.beam(p, q, 0.035, "Metal", height=0.22)
        CT.box(part, f, b + run - 0.14, b + run + 0.10, o - 0.06, o + 0.06, ground, ground + 0.05, "Metal")
        up = Vector((0, 0, 1))
        for h in (0.55, 1.02):
            part.tube(p + up * (h + 0.06), q + up * (h + 0.06), 0.021, "Accent", 14, caps=True)
        for t in (0.015, 0.34, 0.67, 0.985):
            c = p.lerp(q, t)
            part.tube(c, c + up * 1.08, 0.021, "Accent", 12, caps=True)
    for k in range(m):
        t = (k + 0.7) / m
        CT.box(part, f, b + run * t - 0.13, b + run * t + 0.13, 0.17, o1 - 0.04, top - 0.03 - rise * t - 0.02, top - 0.03 - rise * t + 0.012, "Metal")
        CT.box(part, f, b + run * t + 0.105, b + run * t + 0.131, 0.17, o1 - 0.04, top - 0.03 - rise * t - 0.018, top - 0.03 - rise * t + 0.016, "Accent")
    # no teto: a antena de telemetria no seu pé, a câmera e o mastro do rádio
    zt = CT.LZ - 0.05
    part.box((-1.6, 0.2, zt + 0.03), (0.7, 0.7, 0.06), "Metal")
    part.tube((-1.6, 0.2, zt + 0.05), (-1.6, 0.2, zt + 0.95), 0.05, "Metal", 16, caps=True)
    dish = [(0.62 * t, 0.17 * t * t) for t in (k / 10 for k in range(11))]

    def bowl():
        part.lathe(dish, "GlossWhite", 48)
        part.lathe([(r_, z - 0.014) for r_, z in dish][::-1], "Body", 48)
        part.lathe([(0.62, 0.156), (0.632, 0.163), (0.62, 0.17)], "Metal", 48)
        part.tube((0, 0, -0.16), (0, 0, 0.0), 0.06, "Metal", 16, caps=True)
        for k in range(3):
            c, s = math.cos(TAU * k / 3), math.sin(TAU * k / 3)
            part.tube((0.57 * c, 0.57 * s, 0.14), (0.03 * c, 0.03 * s, 0.50), 0.008, "Metal", 8)
        part.tube((0, 0, 0.42), (0, 0, 0.53), 0.042, "Dark", 16, caps=True)
    part.transformed(Matrix.Translation((-1.6, 0.2, zt + 1.03)) @ Matrix.Rotation(math.radians(48), 4, "X"), bowl)
    part.tube((-1.6, 0.2, zt + 0.88), Vector((-1.6, 0.2, zt + 1.03)) + Vector((0, 0.10, -0.09)), 0.05, "Metal", 14, caps=True)
    x, y = 1.9, 0.75
    part.box((x, y, zt + 0.02), (0.32, 0.32, 0.04), "Metal")
    part.tube((x, y, zt + 0.03), (x, y, zt + 3.4), 0.032, "Metal", 14, caps=True)
    for k in range(3):
        a_ = TAU * k / 3 + 0.4
        part.tube((x, y, zt + 1.5), (x + 0.42 * math.cos(a_), y + 0.42 * math.sin(a_), zt - 0.02), 0.014, "Metal", 8, caps=True)
    for k, z in enumerate((3.35, 2.75)):
        part.tube((x - 0.45, y, zt + z), (x + 0.45, y, zt + z), 0.014, "Metal", 10, caps=True)
        for s in (-1, 1):
            part.tube((x + s * 0.42, y, zt + z - 0.10), (x + s * 0.42, y, zt + z + 0.42), 0.012, "GlossWhite", 10, caps=True)
    part.sweep([(x + 0.03, y, zt + 2.7), (x + 0.045, y, zt + 1.6), (x + 0.045, y, zt + 0.25), (x + 0.10, y + 0.05, zt + 0.06), (x + 0.30, y + 0.10, zt + 0.02), (x + 0.36, y + 0.10, zt - 0.02)], [0.012] * 6, "Dark", sides=8)


def _rail(part, p, q, bays):
    p, q, up = Vector(p), Vector(q), Vector((0, 0, 1))
    for h in (0.55, 1.05):
        part.tube(p + up * h, q + up * h, 0.021, "Accent", 14, caps=True)
    part.beam(p + up * 0.06, q + up * 0.06, 0.008, "Accent", height=0.10)
    for k in range(bays + 1):
        c = p.lerp(q, k / bays)
        part.tube(c - up * 0.04, c + up * 1.06, 0.021, "Accent", 12, caps=True)


CX, C1, C2 = 25.2, 57.2, 64.8       # os contêineres: x, e o y dos dois


def control(part):
    for y in (C1, C2):
        for s in (-1, 1):
            part.box((CX, y + s * 2.9, D + 0.075), (2.6, 0.42, 0.15), "Concrete")
    put(part, CX, C1, D + 0.15, -90, lambda: CT.office(part, "Livery"))
    put(part, CX, C1, D + 0.15 + CT.LZ, -90, lambda: upper_office(part))
    put(part, CX, C2, D + 0.15, -90, lambda: CT.office(part, "Livery2"))
    for s in (-1, 1):
        part.box((31.0, 60.0 + s * 2.9, D + 0.075), (2.6, 0.42, 0.15), "Concrete")
    put(part, 31.0, 60.0, D + 0.15, 90, lambda: CT.plain(part, "Accent"))
    L1.generator(part, 30.6, 66.8)


def cable_run(part, start):
    """Os cabos dos sensores: saem da caixa do banco, contornam o bloco, passam entre as barreiras e, na pista, por dentro de uma canaleta de borracha."""
    y0 = YB + 0.0
    for k in range(3):
        o = 0.05 * (k - 1)
        r = 0.018
        pts = [start + Vector((0.018 * (k - 1), 0, 0)), (2.42 + o, start.y - 0.35, D + 0.23 + r), (2.30 + o, YB - 3.56 + o, D + 0.25), (2.6 + o, YB - 3.85 + o, D + r), (6.0, YB - 4.05 + o, D + r),
               (10.2, YB - 3.7 + o, D + r), (12.6, y0 - 1.0 + o, D + r), (13.9, y0 + o, D + r), (16.2, y0 + o, D + r), (16.8, y0 + o, D + 0.03)]
        S.cable(part, pts, r)
        S.cable(part, [(21.7, y0 + o, D + 0.03), (22.3, y0 + o, D + r), (22.9 + o, y0 - 0.5 + o, D + r), (23.4 + o, 57.4 + o, D + r), (23.80, 56.79 + 2.2 * o, D + r), (23.935, 56.79 + 2.2 * o, D + 0.05)], r)
    part.box((16.86, y0, D + 0.028), (0.18, 0.26, 0.056), "Dark")          # o bocal da canaleta, onde os cabos entram
    prof = [(-0.42, 0.0), (-0.22, 0.075), (0.22, 0.075), (0.42, 0.0)]
    x0, x1, n = 16.7, 21.8, 6
    for i in range(n):
        a, b = x0 + (x1 - x0) * i / n + 0.006, x0 + (x1 - x0) * (i + 1) / n - 0.006
        for (ya, za), (yb, zb) in zip(prof, prof[1:]):
            part.quad([(a, y0 + ya, D + za), (b, y0 + ya, D + za), (b, y0 + yb, D + zb), (a, y0 + yb, D + zb)], "Accent" if abs(ya + yb) < 0.01 else "Dark", normal=(0, za - zb, yb - ya))
        for x, s in ((a, -1), (b, 1)):
            part.quad([(x, y0 + yy, D + zz) for yy, zz in prof], "Dark", normal=(s, 0, 0))


# --- Montagem ------------------------------------------------------------------------------------------------------------------------

def build(part):
    rng = B.seeded("bancada1")
    start = S.bench_head(part, 1)
    ramp(part)
    canopy(part)
    propellants(part)
    control(part)
    cable_run(part, start)
    for k in range(3):                          # as barreiras, com a passagem dos cabos no meio
        for s in (-1, 1):
            L1.jersey(part, 14.6, YB + s * (1.80 + k * 3.02), 90)
    ins, out = H.pump(part, -11.4, 68.3, "GlossRed", (0.0, -1.0), 3, 0.032, 0.05)        # a água da barra: tanques de mil litros e a motobomba
    still = SimpleNamespace(uniform=lambda a, b: 0.0)                                    # sem o giro sorteado, a boca do tanque fica onde a mangueira começa
    for k, port in enumerate(ins):
        y = 68.3 + (k - 1) * 1.15
        L1.ibc(part, -15.3, y, still)
        H.hose(part, ((-14.62, y, D + 0.26), (1, 0, 0)), port, 0.030)
    H.hose(part, out, ((-10.62, YB + 3.60, D + 0.30), (0, 1, 0)), 0.045, [(-11.75, 66.3), (-11.2, 65.3)])
    for x, y, top in P.masts(1):
        G.flood_mast(part, x, y, top - 2.3, target=(0.0, YB, 1.5), rows=2, cols=3)
        zp = D + top - 2.3
        solid_lathe(part, [(0.155, zp - 0.05), (0.155, zp + 0.03), (0.04, zp + 0.06), (0.0, zp + 0.06)], "Metal", 20, (x, y))
        part.tube((x, y, zp), (x, y, top - 0.02), 0.022, "Metal", 10, caps=True)          # o captor do para-raios, no alto do poste
        part.lathe([(0.030, top - 0.12), (0.0, top)], "Nozzle", 12, offset=(x, y))
    G.camera_post(part, "", (-6.4, 51.6, D + 1.9), (-1.5, YB), base=D)
    G.camera_post(part, "", (-6.6, 67.4, D + 1.9), (-1.5, YB), base=D)
    put(part, 11.2, 48.6, D, -160, lambda: Y.forklift(part))
    for x, y, yaw, w, d, h in ((7.6, 47.2, 6, 1.2, 1.6, 1.1), (5.6, 47.6, -4, 1.0, 1.2, 0.8), (7.5, 45.2, 12, 1.0, 1.0, 0.7)):
        put(part, x, y, D, yaw, lambda: Y.crate(part, w, d, h))  # noqa: B023
    put(part, 11.6, 63.9, D, 90, lambda: (R.folding_table(part, 1.8), put(part, 0.05, 0.35, 0.74, 180, lambda: R.monitor(part, 0.5, 0.3, "orbit", rng)), R.mug(part, 0.2, -0.5, 0.74)))
    for x, y in ((-3.9, 56.4), (-3.9, 63.4), (-8.0, 55.2), (-8.0, 64.6), (8.2, 71.9), (-7.8, 72.4), (-8.6, 75.9), (8.4, 76.2)):
        truck.cone(part, x, y)
