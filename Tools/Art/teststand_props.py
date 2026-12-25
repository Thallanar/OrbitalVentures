"""Peças da bancada de teste que os três níveis usam: o bloco de empuxo, o quadro que segura o motor deitado e as linhas de propelente até a bomba dele."""

import math

from mathutils import Matrix, Vector

import build_factory as FB
import build_teststand as T
import pad_props as G
import props as R
import teststand_params as P
from lab_props import solid_lathe

D, TAU = P.DECK_Z, 2 * math.pi
span, put = G.span, G.put
X, Y, Z = P.BENCH                   # o gimbal do motor
PUMP = 0.395                        # logo dentro da barriga da bomba do Harrier-1, que fica a 41,7 cm do eixo
LOX_X, FUEL_X = -0.325, -0.510        # onde as duas linhas entram na bomba
INLET_X = {"lox": LOX_X, "fuel": -1.40}
INLET_Y, INLET_Z = 3.0, D + 0.95    # as bocas onde a base se liga, a 3 m do eixo


def bolts_x(part, x, way, spots, r=0.045, slot="Metal"):
    """Porcas sobre arruelas numa face perpendicular a X; `way`: para que lado elas saem."""
    for y, z in spots:
        part.tube((x, y, z), (x + way * 0.012, y, z), r * 1.6, slot, 16, caps=True)
        part.tube((x, y, z), (x + way * r * 1.1, y, z), r, "Dark", 6, caps=True, smooth=False)


def footing(part, x, y, w=0.34, z=None, n=0.018):
    """Chapa de base com quatro chumbadores."""
    z = D if z is None else z
    part.box((x, y, z + n / 2), (w, w, n), "Metal")
    for sx in (-1, 1):
        for sy in (-1, 1):
            part.tube((x + sx * w * 0.36, y + sy * w * 0.36, z + n), (x + sx * w * 0.36, y + sy * w * 0.36, z + n + 0.035), 0.016, "Dark", 6, caps=True, smooth=False)


def thrust_block(part):
    """O bloco de concreto, com as juntas das formas, os furos dos tirantes, os contrafortes e os olhais de içamento."""
    h = 4.8
    span(part, 2.35, 8.25, Y - 3.45, Y + 3.45, D, D + 0.22, "Concrete")
    R.rounded(part, 5.3, Y, 2.7, 3.2, 0.06, D + 0.2, D + h, "Concrete", bevel=0.06)
    for k in range(1, 4):
        z = D + k * h / 4
        span(part, 2.595, 8.005, Y - 3.205, Y + 3.205, z - 0.008, z + 0.008, "Dark")
    for s in (-1, 1):
        for x in (4.4, 6.2):
            span(part, x - 0.008, x + 0.008, Y + s * 3.19, Y + s * 3.205, D + 0.22, D + h - 0.08, "Dark")
        for x in (3.1, 3.9, 4.9, 5.7, 6.7, 7.5):
            for k in range(4):
                z = D + (k + 0.5) * h / 4
                part.tube((x, Y + s * 3.19, z), (x, Y + s * 3.206, z), 0.028, "Dark", 12, caps=True)
        T.buttress(part, 8.0, 9.9, Y + s * 2.2, 0.9, D, D + 4.0)
        for x in (3.4, 7.2):
            part.sweep([(x - 0.10, Y + s * 2.6, D + h - 0.02), (x - 0.09, Y + s * 2.6, D + h + 0.12), (x, Y + s * 2.6, D + h + 0.18), (x + 0.09, Y + s * 2.6, D + h + 0.12),
                        (x + 0.10, Y + s * 2.6, D + h - 0.02)], [0.018] * 5, "Metal", sides=10)


def plate(part, pts, thick, slot):
    """Chapa plana de contorno `pts`, com a espessura para os dois lados."""
    pts = [Vector(p) for p in pts]
    n = (pts[1] - pts[0]).cross(pts[2] - pts[0]).normalized() * thick / 2
    c = sum(pts, Vector()) / len(pts)
    part.quad([p + n for p in pts], slot, normal=n)
    part.quad([p - n for p in pts], slot, normal=-n)
    for p, q in zip(pts, pts[1:] + pts[:1]):
        out = (q - p).cross(n)
        part.quad([p - n, q - n, q + n, p + n], slot, normal=out if out.dot((p + q) / 2 - c) > 0 else -out)


def gussets(part, c, u, r, slot):
    """As quatro nervuras de um tubo de eixo `u` soldado numa sapata perpendicular a X em `c`: chapas triangulares, em pé na sapata e encostadas no tubo ao
    longo da geratriz. Duas no plano em que ele se inclina e duas no outro."""
    n = Vector((-1, 0, 0))
    lean = (u - n * u.dot(n)).normalized()
    for e in (lean, -lean, n.cross(lean), -n.cross(lean)):
        away = (e - u * e.dot(u)).normalized()  # perpendicular ao tubo, dentro do plano da nervura
        foot = c + away * (r - 0.012)
        foot -= u * ((foot - c).dot(n) / u.dot(n))                       # a geratriz, onde ela sai da sapata
        plate(part, [foot, c + e * 0.205, c + e * 0.205 + n * 0.035, foot + u * 0.30 + away * 0.030, foot + u * 0.30], 0.016, slot)


def thrust_frame(part):
    """Do bloco ao motor: a chapa chumbada, as quatro pernas de tubo, o prato, a célula de carga e o flange onde o gimbal se aparafusa."""
    part.box((2.54, Y, Z), (0.13, 3.0, 3.0), "Metal")
    rim = [(-1.38 + 2.76 * k / 6) for k in range(7)]
    bolts_x(part, 2.475, -1, [(Y + a, Z + s * 1.38) for a in rim for s in (-1, 1)] + [(Y + s * 1.38, Z + a) for a in rim[1:-1] for s in (-1, 1)])
    legs = [(sy, sz) for sy in (-1, 1) for sz in (-1, 1)]
    a = {k: Vector((2.44, Y + k[0] * 1.05, Z + k[1] * 1.05)) for k in legs}
    b = {k: Vector((0.60, Y + k[0] * 0.38, Z + k[1] * 0.38)) for k in legs}
    for k in legs:
        part.box((2.45, a[k].y, a[k].z), (0.06, 0.50, 0.50), "Accent")
        bolts_x(part, 2.42, -1, [(a[k].y + i * 0.20, a[k].z + j * 0.20) for i in (-1, 1) for j in (-1, 1)], 0.024)
        part.tube(a[k], b[k], 0.085, "Accent", 24, caps=True)
        gussets(part, a[k] + Vector((-0.02, 0, 0)), (b[k] - a[k]).normalized(), 0.085, "Accent")
    for t in (0.36, 0.70):                      # os dois quadros que travam as pernas
        q = [a[k].lerp(b[k], t) for k in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for i in range(4):
            part.tube(q[i], q[(i + 1) % 4], 0.038, "Accent", 14)
    m = FB.along_x(0.0, Y, Z)
    prof = [(0.0, 0.0), (0.20, 0.0), (0.20, 0.045), (0.13, 0.055), (0.13, 0.13), (0.21, 0.14), (0.21, 0.36), (0.13, 0.37), (0.13, 0.43), (0.34, 0.44), (0.34, 0.50)]
    part.transformed(m, lambda: solid_lathe(part, prof, "Metal", 40))
    part.transformed(m, lambda: solid_lathe(part, [(0.21, 0.18), (0.216, 0.18), (0.216, 0.32), (0.21, 0.32)], "Livery", 40))
    part.transformed(m, lambda: solid_lathe(part, [(0.0, 0.50), (0.70, 0.50), (0.70, 0.64), (0.0, 0.64)], "Metal", 56))
    for n, r, x, way in ((12, 0.27, 0.44, -1), (24, 0.63, 0.50, -1), (8, 0.165, 0.045, 1)):
        bolts_x(part, x, way, [(Y + r * math.cos(TAU * k / n + 0.13), Z + r * math.sin(TAU * k / n + 0.13)) for k in range(n)], 0.020 if r > 0.2 else 0.013)


def bed(part):
    """A base de concreto e o berço de perfis por baixo do motor, com a bandeja que apara o que pinga."""
    R.rounded(part, -0.45, Y, 2.95, 1.75, 0.05, D, D + 0.5, "Concrete", bevel=0.04)
    zb = D + 1.62
    for s in (-1, 1):
        c = Y + s * 1.3
        for dz, h, w in ((0.0, 0.16, 0.012), (0.085, 0.014, 0.16), (-0.085, 0.014, 0.16)):          # um perfil I
            part.box((-0.55, c, zb + dz), (5.0, w, h), "Livery2")
        for x in (-2.6, -0.95, 1.75):
            footing(part, x, c, 0.26, D + 0.5)
            part.box((x, c, (D + 0.5 + zb - 0.09) / 2), (0.11, 0.11, zb - 0.09 - D - 0.5), "Livery2")
            part.beam((x + 0.02, c, D + 1.18), (x + 0.42, c, zb - 0.08), 0.05, "Livery2")
    for x in (-2.6, -0.95, 1.75):
        part.box((x, Y, zb - 0.02), (0.10, 2.6, 0.12), "Livery2")
    for sx, sy, w, d in ((0, 0, 1.5, 1.3), (0, -1, 1.5, 0.02), (0, 1, 1.5, 0.02), (-1, 0, 0.02, 1.3), (1, 0, 0.02, 1.3)):
        part.box((-1.85 + sx * 0.75, Y + sy * 0.65, D + 0.505 + (0.035 if sx or sy else 0.0)), (w, d, 0.09 if sx or sy else 0.012), "Metal")


def stand(part, x, y, z, r, ground=None):
    """Um pé que segura um cano em `z`: a chapa, o tubo, a sela e a abraçadeira."""
    ground = D if ground is None else ground
    footing(part, x, y, 0.22, ground)
    part.tube((x, y, ground + 0.01), (x, y, z - r - 0.015), 0.030, "Livery2", 14, caps=True)
    part.box((x, y, z - r - 0.010), (r * 2 + 0.10, 0.07, 0.022), "Livery2")
    part.tube((x, y - 0.02, z), (x, y + 0.02, z), r + 0.010, "Dark", 22, caps=True)


def bellows(part, x, y, z0, z1, r):
    """Trecho sanfonado, que deixa o motor se mexer sem forçar o cano."""
    n = round((z1 - z0) / 0.032)
    prof = [(r + (0.018 if k % 2 else 0.002), z0 + (z1 - z0) * k / (2 * n)) for k in range(2 * n + 1)]
    part.lathe(prof, "Metal", 24, offset=(x, y))
    for z in (z0, z1):
        part.tube((x, y, z - 0.015), (x, y, z + 0.015), r + 0.022, "Metal", 24, caps=True, smooth=False)


def feeds(part, s):
    """As linhas de oxigênio e de querosene: da boca, do lado `s` de Y, pela válvula, até a bomba do motor."""
    r, z = 0.055, INLET_Z
    top = Z - PUMP
    runs = {"lox": ([(LOX_X, Y, top), (LOX_X, Y, z), (LOX_X, Y + s * INLET_Y, z)], "Body", 2.35),
            "fuel": ([(FUEL_X, Y, top), (FUEL_X, Y, z), (FUEL_X, Y + s * 0.72, z), (INLET_X["fuel"], Y + s * 0.72, z), (INLET_X["fuel"], Y + s * INLET_Y, z)], "Accent", 2.35)}
    for name, (pts, slot, at) in runs.items():
        G.bend_pipe(part, pts, r, slot, flanges=False, bend=2.0)
        x0, x1 = pts[0][0], pts[-1][0]
        G.joint(part, Vector((x0, Y, top - 0.095)), Vector((0, 0, 1)), 0.050)
        bellows(part, x0, Y, D + 1.30, D + 1.62, r)
        G.line_valve(part, Vector((x1, Y + s * at, z)), (0, 1, 0), r)
        stand(part, x1, Y + s * 1.45, z, r, D + 0.5)
        stand(part, x1, Y + s * 2.78, z, r)
        G.joint(part, Vector((x1, Y + s * (INLET_Y - 0.045), z)), Vector((0, 1, 0)), r)


def gas_panel(part, s):
    """O quadro dos gases, do lado de lá das linhas: manômetros, registros e os dois tubinhos que pressurizam as linhas."""
    y, x0 = Y - s * 2.35, 0.05
    f = lambda u, out, z: (x0 + u, y - s * out, D + z)  # noqa: E731
    for u in (0.0, 1.1):
        footing(part, x0 + u, y, 0.20)
        part.box((x0 + u, y, D + 0.85), (0.06, 0.06, 1.68), "Livery2")
    part.box((x0 + 0.55, y - s * 0.04, D + 1.32), (1.22, 0.03, 0.70), "GlossWhite")
    part.box((x0 + 0.55, y - s * 0.12, D + 1.72), (1.34, 0.34, 0.03), "Metal")
    for k in range(4):
        u = 0.13 + 0.28 * k
        part.tube(f(u, 0.05, 1.50), f(u, 0.10, 1.50), 0.075, "Metal", 26, caps=True)
        part.tube(f(u, 0.10, 1.50), f(u, 0.104, 1.50), 0.064, "Body", 26, caps=True)
        part.beam(f(u, 0.107, 1.49), f(u + 0.030 * (1 - k % 3), 0.107, 1.545), 0.007, "Dark", height=0.004)
        part.tube(f(u, 0.05, 1.18), f(u, 0.13, 1.18), 0.018, "Metal", 12, caps=True)
        part.tube(f(u, 0.12, 1.18), f(u, 0.145, 1.18), 0.045, "GlossRed" if k % 2 else "Livery", 18, caps=True)
        part.tube(f(u, 0.075, 1.18), f(u, 0.075, 1.44), 0.010, "Nozzle", 10, caps=True)
    part.tube(f(0.10, 0.075, 1.06), f(1.0, 0.075, 1.06), 0.014, "Nozzle", 12, caps=True)
    for k in range(4):
        u = 0.13 + 0.28 * k
        part.tube(f(u, 0.075, 1.06), f(u, 0.075, 1.17), 0.010, "Nozzle", 10, caps=True)
    for x, zt, u in ((LOX_X, D + 1.20, 0.97), (FUEL_X, D + 1.13, 0.13)):       # do coletor às duas linhas em pé
        low = D + (0.62 if x == LOX_X else 0.70)
        pts = [f(u, 0.075, 1.065), (x0 + u, y - s * 0.075, low), (x, y - s * 0.075, low), (x, Y - s * 0.62, low), (x, Y - s * 0.62, zt), (x, Y - s * 0.045, zt)]
        G.bend_pipe(part, pts, 0.011, "Nozzle", flanges=False, bend=4.0)


def cable(part, points, r, slot="Dark"):
    """Cabo por uma curva suave, que não desce abaixo do chão."""
    p = [Vector(q) for q in points]
    p = [p[0] * 2 - p[1]] + p + [p[-1] * 2 - p[-2]]
    curve = []
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        n = max(3, round((c - b).length / 0.18))
        for k in range(n):
            t = k / n
            q = 0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)
            q.z = max(q.z, D + r)
            curve.append(q)
    curve.append(p[-2].copy())
    part.sweep(curve, [r] * len(curve), slot, sides=10, cap=True)


def instruments_box(part, s):
    """A caixa dos sensores, presa no bloco, com os cabos da célula de carga. Devolve de onde sai o cabo para o controle."""
    y, z = Y - s * 2.35, D + 1.75
    part.box((2.52, y, z), (0.18, 0.62, 0.80), "Body")
    part.box((2.425, y, z), (0.02, 0.56, 0.74), "GlossWhite")
    part.box((2.412, y + 0.21, z), (0.02, 0.03, 0.10), "Dark")
    part.box((2.413, y - 0.10, z + 0.20), (0.008, 0.16, 0.12), "Accent")
    edge = Y - s * 2.06                         # a borda da caixa do lado do motor
    for k in range(3):
        zz = z + 0.22 - 0.12 * k
        cable(part, [(0.25, Y - s * 0.20, Z - 0.05 - 0.04 * k), (0.27, Y - s * 0.30, Z - 0.13 - 0.04 * k), (0.62, Y - s * 0.86, Z - 0.44 - 0.04 * k), (1.40, Y - s * 1.55, Z - 0.60 - 0.04 * k),
                     (2.15, Y - s * 1.88, zz - 0.02), (2.46, Y - s * 1.96, zz), (2.50, edge - s * 0.01, zz)], 0.013)
        part.tube((2.50, edge + s * 0.03, zz), (2.50, edge, zz), 0.022, "Metal", 12, caps=True)
    part.tube((2.52, y, D + 0.20), (2.52, y, z - 0.38), 0.045, "Metal", 16, caps=True)
    return Vector((2.52, y, D + 0.24))


def bench_head(part, s):
    """O banco inteiro, igual nos três níveis. `s`: o lado de Y por onde chega o propelente."""
    thrust_block(part)
    thrust_frame(part)
    bed(part)
    feeds(part, s)
    gas_panel(part, s)
    return instruments_box(part, s)
