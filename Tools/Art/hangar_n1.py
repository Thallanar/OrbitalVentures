"""Nível 1 do galpão de integração: o improvisado. Uma tenda de lona em arcos de treliça, apoiada em duas fileiras de contêineres empilhados, que são as
paredes, o depósito e a oficina. Por dentro, o foguete descansa em carrinhos sobre trilhos, cercado de andaimes e bancadas."""

import math

from mathutils import Matrix, Vector

import antenna_props as A
import build_admin as AD
import build_factory as FB
import build_hangar as B
import hangar_params as H
import lab_props as X
import pad_props as G
import payload_props as Y
import props as R
import truck
from build_support import wire
from lab_props import solid_lathe

D, TAU = H.DECK_Z, 2 * math.pi
span, put, rail = G.span, G.put, G.rail
HALL = H.SMALL_HALL
CY = 1.36                           # do lado de fora da tenda até o eixo dos contêineres
YA, YB = HALL.y0 + CY, HALL.y1 - CY
SPRING = D + 0.15 + 2 * 2.62        # o topo da segunda fileira: de onde os arcos nascem
RISE = HALL.ridge - SPRING
HALF = (YB - YA) / 2
PITCH = 6.6
XS = [HALL.x0 + 3.6 + k * PITCH for k in range(6)]         # os contêineres, ao longo de X
ARCHES = [HALL.x0 + 0.5 + k * (HALL.x1 - HALL.x0 - 1.0) / 7 for k in range(8)]
OPEN = (1, 2, 4)                    # os contêineres de baixo, do lado +Y, abertos para dentro


def arch(t, off=0.0):
    """O arco da tenda: t de 0 (−Y) a 1 (+Y)."""
    a = math.pi * t
    return Vector((0, HALL.yc - (HALF + off) * math.cos(a), SPRING + (RISE + off) * math.sin(a)))


def open_container(part, x, y, z, slot):
    """Contêiner com a lateral −Y tirada: o piso, o fundo, as pontas, o teto e uma luminária."""
    lx, ly, lz = 6.06, 2.44, 2.59
    span(part, x - lx / 2, x + lx / 2, y - ly / 2, y + ly / 2, z, z + 0.14, "Dark")
    span(part, x - lx / 2 + 0.05, x + lx / 2 - 0.05, y - ly / 2 + 0.05, y + ly / 2 - 0.05, z + 0.14, z + 0.17, "Oak")
    span(part, x - lx / 2, x + lx / 2, y - ly / 2, y + ly / 2, z + lz - 0.08, z + lz, slot)
    span(part, x - lx / 2, x + lx / 2, y + ly / 2 - 0.06, y + ly / 2, z, z + lz, slot)
    for s in (-1, 1):
        span(part, x + s * lx / 2, x + s * (lx / 2 - 0.06), y - ly / 2, y + ly / 2, z, z + lz, slot)
        for q in (-1, 1):
            part.box((x + s * (lx / 2 - 0.08), y + q * (ly / 2 - 0.08), z + lz / 2), (0.16, 0.16, lz), slot)
    for k in range(20):
        part.box((x - lx / 2 + 0.3 + k * 0.287, y + ly / 2 - 0.08, z + lz / 2), (0.14, 0.05, lz - 0.3), slot)
        part.box((x - lx / 2 + 0.3 + k * 0.287, y + ly / 2 + 0.01, z + lz / 2), (0.14, 0.05, lz - 0.3), slot)
    part.box((x, y - ly / 2 + 0.06, z + lz - 0.14), (lx, 0.12, 0.16), slot)
    part.box((x, y, z + lz - 0.12), (3.6, 0.12, 0.05), "LightPanel")


def containers(part, rng):
    colors = ("Livery", "Livery2", "Body", "Livery", "Accent", "Livery2", "Body", "Livery", "Livery2", "Body", "Accent", "Livery")
    for row, y in enumerate((YA, YB)):
        for k, x in enumerate(XS):
            for tier in range(2):
                z = D + 0.15 + tier * 2.62
                slot = colors[(k * 5 + tier * 3 + row * 7) % 12]
                if row == 1 and tier == 0 and k in OPEN:
                    open_container(part, x, y, z, slot)
                else:
                    FB.container(part, x, y, z, slot)
            for dx in (-2.7, 2.7):
                part.box((x + dx, y, D + 0.075), (0.4, 2.4, 0.15), "Concrete")
                for q in (-1, 1):           # travas entre as duas fileiras
                    part.box((x + dx, y + q * 1.1, D + 0.15 + 2.605), (0.18, 0.12, 0.07), "Metal")
    z = D + 0.32
    put(part, XS[1] - 1.4, YB + 0.62, z, -90, lambda: X.workbench(part, 2.6, rng))
    put(part, XS[1] - 1.4, YB + 1.10, z + 1.15, -90, lambda: X.pegboard(part, 2.6, 0.9, rng))
    put(part, XS[1] + 1.6, YB + 0.75, z, -90, lambda: X.shelf(part, 2.2, 2.0, rng))
    for k in range(3):
        put(part, XS[2] - 1.95 + k * 1.95, YB + 0.80, z, -90, lambda: X.shelf(part, 1.8, 2.05, rng))
    put(part, XS[4] - 1.2, YB + 0.62, z, -90, lambda: X.lab_bench(part, 2.4, rng, "elec"))
    put(part, XS[4] + 1.5, YB + 0.70, z, -90, lambda: X.printer3d(part, rng))
    put(part, XS[4] - 1.2, YB - 0.35, z, 90, lambda: R.chair(part))


def truss(part, x):
    """Um arco de treliça: dois banzos e as diagonais."""
    n = 26
    outer = [arch(k / n, -0.12) + Vector((x, 0, 0)) for k in range(n + 1)]
    inner = [arch(k / n, -0.62) + Vector((x, 0, 0)) for k in range(n + 1)]
    for line in (outer, inner):
        part.sweep(line, [0.055] * (n + 1), "Metal", sides=10)
    for k in range(n):
        a, b = (outer[k], inner[k + 1]) if k % 2 else (inner[k], outer[k + 1])
        part.tube(a, b, 0.028, "Metal", 8)
    for p in (outer[0], outer[-1]):
        part.box((x, p.y, SPRING + 0.04), (0.6, 0.9, 0.08), "Metal")
        for dx in (-0.2, 0.2):
            for dy in (-0.33, 0.33):
                part.tube((x + dx, p.y + dy, SPRING + 0.08), (x + dx, p.y + dy, SPRING + 0.14), 0.025, "Dark", 6, caps=True, smooth=False)


def canvas(part, pts, slot):
    """A lona, de dois lados: `pts` em grade, com a frente para fora."""
    part.grid(pts, slot)
    part.grid([[p - Vector((0, 0, 0.03)) for p in reversed(r)] for r in pts], "Body")


def tent(part):
    n = 30
    for x in ARCHES:
        truss(part, x)
    for t in (0.14, 0.32, 0.5, 0.68, 0.86):     # terças de tubo
        p = arch(t, -0.12)
        part.tube((ARCHES[0], p.y, p.z), (ARCHES[-1], p.y, p.z), 0.045, "Metal", 10)
    for k, (xa, xb) in enumerate(zip(ARCHES, ARCHES[1:])):       # a lona cede entre os arcos
        pts = []
        for i in range(9):
            u = i / 8
            sag = -0.20 * math.sin(math.pi * u)
            pts.append([arch(j / n, sag) + Vector((xa + (xb - xa) * u, 0, 0)) for j in range(n + 1)])
        canvas(part, pts, "Livery" if k in (1, 5) else "Body")
        if k % 2 == 0:          # contraventos de cabo
            for a, b in ((0.10, 0.34), (0.90, 0.66)):
                wire(part, arch(a, -0.4) + Vector((xa, 0, 0)), arch(b, -0.4) + Vector((xb, 0, 0)), 0.02, 0.012)
    for x in ARCHES:            # a cinta que prende a lona em cada arco, e as catracas
        part.sweep([arch(j / n, 0.03) + Vector((x, 0, 0)) for j in range(n + 1)], [0.05] * (n + 1), "Accent", sides=6)
        for s, t in ((-1, 0.0), (1, 1.0)):
            e = arch(t, 0.05)
            part.tube((x, e.y, e.z), (x, e.y + s * 1.25, D + 2.8), 0.018, "Accent", 6)
            part.box((x, e.y + s * 1.18, D + 3.1), (0.10, 0.06, 0.28), "Metal")
    # fundo: lona em pregas, do chão ao arco
    top = lambda y: SPRING + RISE * math.sqrt(max(1.0 - ((y - HALL.yc) / HALF) ** 2, 0.0))  # noqa: E731
    xb = ARCHES[0] - 0.05
    cols = [(YA + 1.25) + (YB - YA - 2.5) * k / 90 for k in range(91)]
    pleat = lambda y: 0.06 * math.sin(y * 7.0)  # noqa: E731
    rows = [[Vector((xb + pleat(y), y, D + (top(y) - D) * v)) for y in cols] for v in (0.0, 0.5, 1.0)]
    part.grid(rows, "Body")
    part.grid([[p - Vector((0.03, 0, 0)) for p in reversed(r)] for r in rows], "Body")
    # frente: o oitão acima da boca, as cortinas amarradas e a lona enrolada
    xf, zd, hw = ARCHES[-1] + 0.05, D + HALL.door_h + 0.35, HALL.door_w / 2
    rows = [[Vector((xf + pleat(y), y, zd + max(top(y) - zd, 0.02) * v)) for y in cols if abs(y - HALL.yc) < HALF * 0.90] for v in (0.0, 0.5, 1.0)]
    part.grid(rows, "Livery")
    part.grid([[p - Vector((0.03, 0, 0)) for p in reversed(r)] for r in rows], "Body")
    part.beam((xf, YA + 0.9, zd - 0.1), (xf, YB - 0.9, zd - 0.1), 0.16, "Metal")
    part.tube((xf + 0.24, HALL.yc - hw - 0.5, zd - 0.05), (xf + 0.24, HALL.yc + hw + 0.5, zd - 0.05), 0.26, "Body", 24, caps=True)
    for k in range(7):
        y = HALL.yc - hw + 0.2 + k * (2 * hw - 0.4) / 6
        solid = [(0.27, -0.05), (0.285, -0.05), (0.285, 0.05), (0.27, 0.05)]
        part.transformed(Matrix.Translation((xf + 0.24, y, zd - 0.05)) @ Matrix.Rotation(math.radians(90), 4, "X"), lambda: solid_lathe(part, solid, "Accent", 24))
    for s in (-1, 1):
        y = HALL.yc + s * (hw + 0.75)
        prof = [(0.75, zd), (0.62, D + 6.0), (0.26, D + 3.4), (0.50, D + 1.6), (0.62, D + 0.02)]
        rows = [[Vector((xf + 0.16 * math.sin(6.0 * TAU * u), y + w * (2 * u - 1), z)) for u in (j / 60 for j in range(61))] for w, z in prof]
        part.grid(rows, "Livery")
        part.grid([[p - Vector((0.03, 0, 0)) for p in reversed(r)] for r in rows], "Livery")
        part.tube((xf - 0.2, y - 0.3, D + 3.4), (xf - 0.2, y + 0.3, D + 3.4), 0.05, "Accent", 10, caps=True)
        part.box((xf, y, D + 3.4), (0.42, 0.62, 0.10), "Accent")


def lights(part):
    """Fios de lâmpadas pendurados de arco a arco, e os refletores de obra."""
    for s in (-1, 1):
        for k in range(len(ARCHES) - 1):
            p = arch(0.5 + s * 0.22, -0.75)
            a, b = Vector((ARCHES[k], p.y, p.z)), Vector((ARCHES[k + 1], p.y, p.z))
            wire(part, a, b, 0.45, 0.012)
            for j in range(1, 6):
                u = j / 6
                q = a.lerp(b, u) - Vector((0, 0, 0.45 * 4 * u * (1 - u)))
                part.tube(q, q - Vector((0, 0, 0.12)), 0.022, "Dark", 8, caps=True)
                part.lathe([(0.0, q.z - 0.28), (0.05, q.z - 0.25), (0.062, q.z - 0.20), (0.03, q.z - 0.12)], "LightPanel", 14, offset=(q.x, q.y))


def bay(part, b, rng, x_back=None, scaffolds=((-12.0, -18.5), (-9.5, -21.5)), portal_x=-16.0):
    """Trilhos sobre dormentes de madeira, cinco carrinhos com selas, os andaimes e o pórtico de mão. A oficina da fábrica usa a mesma."""
    rk = b.rocket
    xe, xn = b.x_engines, b.x_engines - rk.length
    x0, x1 = (HALL.x0 if x_back is None else x_back) + 2.0, H.FRONT_APRON - 0.5
    for k in range(int((x1 - x0) / 0.75)):
        part.box((x0 + 0.4 + k * 0.75, b.y, D + 0.035), (0.22, b.gauge + 0.7, 0.07), "Wood", panel=rng.random() * 0.6)
    for s in (-1, 1):
        y = b.y + s * b.gauge / 2
        part.box(((x0 + x1) / 2, y, D + 0.08), (x1 - x0, 0.14, 0.02), "Metal")
        part.box(((x0 + x1) / 2, y, D + 0.13), (x1 - x0, 0.05, 0.10), "Metal")
    top = rk.axis_z - rk.radius - 0.45
    n = 5
    for k in range(n):
        x = xe - 1.6 - (rk.length - 5.0) * k / (n - 1)
        for s in (-1, 1):
            y = b.y + s * b.gauge / 2
            part.box((x, y, D + 0.42), (1.5, 0.12, 0.16), "Accent")
            for dx in (-0.5, 0.5):
                part.tube((x + dx, y - 0.06, D + 0.31), (x + dx, y + 0.06, D + 0.31), 0.13, "Dark", 20, caps=True)
        for dx in (-0.5, 0.5):
            part.box((x + dx, b.y, D + 0.48), (0.12, b.gauge, 0.12), "Accent")
            part.beam((x + dx, b.y - 0.9, D + 0.5), (x + dx * 0.4, b.y - 0.35, top), 0.09, "Accent")
            part.beam((x + dx, b.y + 0.9, D + 0.5), (x + dx * 0.4, b.y + 0.35, top), 0.09, "Accent")
        part.box((x, b.y, top), (0.62, 1.1, 0.10), "Accent")
        B.saddle(part, x, b.y, rk, top)
        if k < n - 1:
            xn_ = xe - 1.6 - (rk.length - 5.0) * (k + 1) / (n - 1)
            part.tube((x - 0.75, b.y, D + 0.46), (xn_ + 0.75, b.y, D + 0.46), 0.04, "Metal", 10)
    for s, xs in zip((-1, 1), scaffolds):       # andaimes de rodinha
        for x in xs:
            put(part, x, b.y + s * (rk.radius + 1.35), D, 0, lambda: scaffold(part, 3.2, 1.2, 1.25))
    portal(part, portal_x, b.y)


def scaffold(part, L, w, z):
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * L / 2, sy * w / 2
            part.tube((x, y, 0.16), (x, y, z + 1.1), 0.024, "Accent", 10, caps=True)
            part.tube((x, y - 0.025, 0.08), (x, y + 0.025, 0.08), 0.08, "Dark", 16, caps=True)
        for zz in (0.35, z - 0.1, z + 0.55, z + 1.05):
            part.tube((sx * L / 2, -w / 2, zz), (sx * L / 2, w / 2, zz), 0.02, "Accent", 8)
    for sy in (-1, 1):
        part.tube((-L / 2, sy * w / 2, z - 0.06), (L / 2, sy * w / 2, z - 0.06), 0.024, "Accent", 8)
        part.tube((-L / 2, sy * w / 2, 0.35), (L / 2, sy * w / 2, z - 0.1), 0.016, "Metal", 8)
    for zz in (0.55, 1.05):
        part.tube((-L / 2, w / 2, z + zz), (L / 2, w / 2, z + zz), 0.02, "Accent", 8)
    for k in range(4):
        part.box((0, -w / 2 + 0.15 + k * 0.3, z - 0.015), (L, 0.28, 0.04), "Oak", panel=0.2 * k)
    R.rounded(part, L * 0.3, 0.1, 0.22, 0.14, 0.02, z + 0.01, z + 0.24, "GlossRed", bevel=0.02)


def portal(part, x, y):
    """Pórtico de oficina, com a talha de corrente, parado por cima do foguete."""
    w, h = 6.4, 5.6
    for s in (-1, 1):
        yy = y + s * w / 2
        for d in (-1, 1):
            part.beam((x + d * 1.1, yy, D + 0.25), (x + d * 0.12, yy, D + h), 0.12, "Livery")
            part.tube((x + d * 1.1, yy - 0.05, D + 0.13), (x + d * 1.1, yy + 0.05, D + 0.13), 0.13, "Dark", 18, caps=True)
        part.box((x, yy, D + 0.32), (2.3, 0.12, 0.12), "Livery")
        part.box((x, yy, D + 2.6), (1.2, 0.08, 0.08), "Livery")
    for z, t in ((D + h, 0.22), (D + h + 0.30, 0.22)):
        part.box((x, y, z), (t, w + 0.6, 0.03), "Livery")
    part.box((x, y, D + h + 0.15), (0.03, w + 0.6, 0.30), "Livery")
    yt = y + 0.9
    part.box((x, yt, D + h - 0.12), (0.30, 0.36, 0.20), "Accent")
    R.rounded(part, x, yt, 0.16, 0.20, 0.05, D + h - 0.62, D + h - 0.22, "Accent", bevel=0.03)
    for k in range(22):
        part.tube((x, yt, D + h - 0.66 - k * 0.06), (x, yt, D + h - 0.70 - k * 0.06), 0.022 if k % 2 else 0.012, "Metal", 6, caps=True)
    part.sweep([(x, yt, D + h - 2.0), (x, yt, D + h - 2.12), (x + 0.08, yt, D + h - 2.22), (x, yt, D + h - 2.32), (x - 0.08, yt, D + h - 2.24)], [0.03, 0.03, 0.035, 0.03, 0.01], "Metal", sides=8, cap=True)


def floor_life(part, rng):
    """O que enche a tenda: motores em cavaletes, bancadas, ventiladores, extintores e cabos pelo chão."""
    y0 = YA + 1.35
    z = D
    put(part, -7.5, y0 + 0.65, z, 90, lambda: X.workbench(part, 3.0, rng))
    put(part, -11.8, y0 + 0.65, z, 90, lambda: X.workbench(part, 3.0, rng))
    put(part, -16.6, y0 + 1.0, z, 90, lambda: (X.engine_stand(part), X.engine(part)))
    put(part, -20.0, y0 + 0.8, z, 90, lambda: X.engine_parts(part))
    put(part, -24.0, y0 + 0.5, z, 90, lambda: X.shelf(part, 2.4, 2.3, rng))
    put(part, -27.4, y0 + 1.1, z, 60, lambda: R.whiteboard(part, rng))
    put(part, -31.5, y0 + 1.2, z, 12, lambda: Y.crate(part, 1.2, 1.6, 0.9))
    put(part, -33.8, y0 + 1.1, z, -6, lambda: Y.crate(part, 1.0, 1.2, 0.8))
    put(part, -33.7, y0 + 1.1, z + 0.92, 20, lambda: Y.crate(part, 0.7, 0.8, 0.5))
    put(part, -37.0, HALL.yc, z, 20, lambda: Y.forklift(part))
    for x, s in ((-30.0, 1), (-4.0, 1)):
        put(part, x, YB - 2.2, z, -110, lambda: fan(part))
    for x, y in ((-2.6, YA + 1.7), (-2.6, YB - 1.7), (-22.0, YA + 1.5)):
        solid_lathe(part, [(0.0, D), (0.085, D), (0.085, D + 0.46), (0.05, D + 0.54), (0.03, D + 0.60), (0.0, D + 0.60)], "GlossRed", 22, (x, y))
        part.box((x + 0.03, y, D + 0.62), (0.14, 0.03, 0.03), "Dark")
    for pts in ([(-2.0, YA + 1.5, D + 0.1), (-5.0, 33.5, D + 0.1), (-9.0, 34.4, D + 0.1), (-12.5, 33.6, D + 0.1), (-16.0, 34.6, D + 0.1)],
                [(XS[4], YB - 1.4, D + 0.1), (-12.0, 43.8, D + 0.1), (-16.0, 43.2, D + 0.1), (-20.0, 44.0, D + 0.1), (-24.5, 43.0, D + 0.1)]):
        truck.hose(part, pts, 0.025)
    put(part, -6.0, YB - 2.1, z, 180, lambda: (R.folding_table(part, 1.8), put(part, 0.02, -0.3, 0.74, 0, lambda: R.monitor(part, 0.5, 0.3, "bars", rng)), R.mug(part, 0.2, 0.5, 0.74)))
    put(part, -7.1, YB - 2.2, z, 5, lambda: R.folding_chair(part))


def fan(part):
    """Ventilador industrial de pé."""
    for k in range(3):
        a = TAU * k / 3
        part.tube((0, 0, 0.12), (0.45 * math.cos(a), 0.45 * math.sin(a), 0.02), 0.025, "Dark", 8, caps=True)
    part.tube((0, 0, 0.1), (0, 0, 1.5), 0.03, "Dark", 10)
    m = Matrix.Translation((0.05, 0, 1.65)) @ Matrix.Rotation(math.radians(82), 4, "Y")

    def head():
        for r in (0.16, 0.30, 0.45):
            for z in (-0.10, 0.12):
                part.sweep([(r * math.cos(TAU * k / 32), r * math.sin(TAU * k / 32), z) for k in range(33)], [0.008] * 33, "Metal", sides=6)
        for k in range(20):
            a = TAU * k / 20
            for z in (-0.10, 0.12):
                part.tube((0.05 * math.cos(a), 0.05 * math.sin(a), z), (0.45 * math.cos(a), 0.45 * math.sin(a), z), 0.005, "Metal", 5)
            part.tube((0.45 * math.cos(a), 0.45 * math.sin(a), -0.10), (0.45 * math.cos(a), 0.45 * math.sin(a), 0.12), 0.005, "Metal", 5)
        for k in range(4):
            part.transformed(Matrix.Rotation(TAU * k / 4, 4, "Z") @ Matrix.Rotation(math.radians(22), 4, "X"), lambda: part.box((0.23, 0, 0.0), (0.36, 0.14, 0.01), "Accent"))
        part.tube((0, 0, -0.28), (0, 0, 0.06), 0.09, "Dark", 20, caps=True)
    part.transformed(m, head)


def camp(part, rng):
    """Do lado de fora, onde depois vem o bloco de apoio: os escritórios em contêiner com o deque, o gerador e a copa."""
    b = H.SMALL_BLOCK
    y = b.y0 + 4.4
    for k, (x, slot) in enumerate(((-34.0, "Body"), (-27.6, "Livery"))):
        FB.container(part, x, y, D + 0.35, slot)
        part.box((x - 1.2, y + 1.23, D + 1.95), (1.7, 0.06, 0.95), "Glass")
        part.box((x - 1.2, y + 1.25, D + 1.44), (1.9, 0.18, 0.05), "Metal")
        span(part, x + 0.9, x + 1.8, y + 1.20, y + 1.27, D + 0.42, D + 2.45, "Livery2")
        part.box((x + 1.68, y + 1.29, D + 1.4), (0.05, 0.05, 0.16), "Metal")
        R.rounded(part, x - 2.4, y - 1.45, 0.42, 0.18, 0.04, D + 1.9, D + 2.5, "Body", bevel=0.03)
        for dx in (-2.6, 0.0, 2.6):
            part.box((x + dx, y, D + 0.17), (0.4, 2.3, 0.34), "Concrete")
    span(part, -37.0, -24.6, y + 1.3, y + 3.2, D + 0.28, D + 0.36, "Oak")
    for k in range(32):
        part.box((-36.8 + k * 0.39, y + 2.25, D + 0.365), (0.36, 1.9, 0.02), "Oak", panel=0.3 * (k % 3))
    for x in (-36.9, -30.8, -24.7):
        part.box((x, y + 3.1, D + 1.6), (0.10, 0.10, 3.0), "Wood")
    q = [(-37.2, y + 1.2, D + 3.25), (-24.4, y + 1.2, D + 3.25), (-24.4, y + 3.4, D + 2.95), (-37.2, y + 3.4, D + 2.95)]
    part.quad(q, "Livery", normal=(0, 0, 1))
    part.quad([(a, b_, c - 0.03) for a, b_, c in q], "Body", normal=(0, 0, -1))
    span(part, -30.6, -29.4, y + 3.2, y + 3.6, D, D + 0.18, "Wood")
    for k, (x, yaw) in enumerate(((-35.0, 100), (-32.6, 80))):
        put(part, x, y + 2.3, D + 0.38, yaw, lambda: R.folding_chair(part))
    put(part, -33.8, y + 2.4, D + 0.38, 90, lambda: R.folding_table(part, 1.0, 0.6))
    put(part, -19.5, y + 0.6, D, 0, lambda: AD.parasol_table(part, rng))
    put(part, -22.4, y + 2.4, D, 80, lambda: AD.bicycle(part, "GlossRed"))
    import launchpad_n1 as PAD          # o gerador e as torres de luz são os mesmos da plataforma de nível 1
    PAD.generator(part, -14.6, b.y0 + 2.2)
    truck.hose(part, [(-16.5, b.y0 + 2.2, D + 0.5), (-17.2, b.y0 + 1.8, D + 0.1), (-18.5, b.y0 + 0.8, D + 0.1), (-19.2, b.y0 + 0.3, D + 0.1)], 0.03)
    PAD.light_tower(part, 14.0, b.y0 + 2.5, -120)
    PAD.light_tower(part, 14.0, HALL.y0 - 3.0, 120)
    top = H.top_z(1)                    # antena no alto da fileira de contêineres: o ponto mais alto
    x, y = XS[0], YB + 0.9
    part.tube((x, y, SPRING), (x, y, top - 0.35), 0.045, "Metal", 10)
    for s in (-1, 1):
        wire(part, (x, y, top - 1.2), (x + s * 2.6, y, SPRING), 0.05, 0.01)
    part.tube((x - 0.5, y, top - 0.9), (x + 0.5, y, top - 0.9), 0.015, "Metal", 8)
    solid_lathe(part, [(0.10, top - 0.35), (0.10, top - 0.12), (0.0, top)], "Lamp", 16, (x, y))
    A.ladder(part, XS[5] + 3.12, YB, D, SPRING, (1, 0), cage=False)


def apron(part, rng):
    """O pátio da frente: a entrega do dia e o caminho do foguete marcado com cones."""
    y = HALL.y0 - 2.0
    truck.truck(part, 14.0, H.footprint(1)[3] - 3.2, parked=True)
    for k in range(3):
        put(part, 5.5 + k * 1.9, HALL.y1 + 0.6, D, 8 * k, lambda: Y.crate(part, 1.1, 1.5, 0.8 + 0.15 * k))
    put(part, 6.0, y + 0.8, D, -70, lambda: Y.scissor_lift(part, 3.4))
    for x in range(6, 44, 6):
        for s in (-1, 1):
            truck.cone(part, float(x), HALL.yc + s * 3.4)
    for k in range(4):          # tambores
        x, yy = 2.6 + 0.72 * (k % 2), HALL.y0 - 0.6 - 0.72 * (k // 2)
        solid_lathe(part, [(0.29, D), (0.29, D + 0.30), (0.305, D + 0.31), (0.305, D + 0.33), (0.29, D + 0.34), (0.29, D + 0.58), (0.305, D + 0.59), (0.305, D + 0.61), (0.29, D + 0.62), (0.29, D + 0.88), (0.0, D + 0.87)], ("GlossBlue", "Livery", "Accent", "GlossBlue")[k], 28, (x, yy))


def build(part):
    rng = B.seeded("tenda")
    B.slab(part, H.footprint(1), "laje1")
    containers(part, rng)
    tent(part)
    lights(part)
    for b in HALL.bays:
        bay(part, b, rng)
    floor_life(part, rng)
    camp(part, rng)
    apron(part, rng)


SHOTS = [("N1", (46.0, 10.0, 22.0), (-15.0, 42.0, 4.0), 26), ("N1_frente", (21.0, 36.5, 3.2), (-12.0, 39.4, 5.2), 22, 0.4), ("N1_dentro", (-4.2, 35.6, 3.4), (-26.0, 41.5, 3.0), 18, 1.0),
         ("N1_oficina", (-25.5, 42.6, 2.2), (-31.5, 48.4, 1.5), 20, 1.1), ("N1_acampamento", (-18.0, 70.0, 6.5), (-29.0, 53.0, 1.5), 28), ("N1_cima", (0.0, 40.0, 115.0), (0.0, 40.1, 0.0), 34)]
