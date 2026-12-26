"""O caminhão-tanque criogênico das construções, para os geradores que rodam dentro do Blender.

17,5 m, com a traseira da carreta em x e a cabine para +X. O casco da cabine é um corpo só, com os cantos
arredondados, em que os vidros e as borrachas são faixas da própria superfície.
"""

import math

from mathutils import Matrix, Vector

from hangar_params import DECK_Z as D

WHEEL_R = 0.52


def along_x(x, y, z):
    return Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(90), 4, "Y")


def along_y(x, y, z, side):
    """+Z do torno para fora do caminhão: −Y ou +Y."""
    return Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(-90 * side), 4, "X")


def span(part, x0, x1, y0, y1, z0, z1, slot):
    part.box(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)), slot)


# --- Rodas -------------------------------------------------------------------------------------------------------

def tire(part, m, r=WHEEL_R, w=0.30):
    """Pneu de perfil arredondado com três sulcos; o +Z de `m` aponta para fora, e a origem fica no meio."""
    h = w / 2
    outer = [(r * 0.56, -h * 0.80), (r * 0.72, -h), (r * 0.90, -h), (r * 0.975, -h * 0.86), (r, -h * 0.66)]
    side_b = [(rr, -z) for rr, z in reversed(outer)]
    part.transformed(m, lambda: part.lathe(outer, "Dark", 44))
    part.transformed(m, lambda: part.lathe(side_b, "Dark", 44))
    tread = [(r, -h * 0.66)]
    for c in (-0.36, 0.0, 0.36):
        tread += [(r, h * (c - 0.07)), (r - 0.018, h * (c - 0.05)), (r - 0.018, h * (c + 0.05)), (r, h * (c + 0.07))]
    tread.append((r, h * 0.66))
    part.transformed(m, lambda: part.lathe(tread, "Dark", 44, smooth=False))


def wheel(part, x, y, side, dual):
    """Roda de alumínio: aro, disco furado, cubo e porcas. Rodados duplos têm o disco fundo, e o simples, saltado."""
    r = WHEEL_R
    yo = y + side * 1.07
    m = along_y(x, yo, D + r, side)
    tire(part, m)
    if dual:
        tire(part, along_y(x, yo - side * 0.34, D + r, side))
    dish = -0.07 if dual else 0.07
    rim = [(r * 0.60, 0.13), (r * 0.56, 0.12), (r * 0.53, 0.05), (r * 0.50, dish), (r * 0.34, dish + 0.015), (r * 0.30, dish + 0.02)]
    part.transformed(m, lambda: part.lathe(rim, "Metal", 40))
    part.transformed(m, lambda: part.lathe([(r * 0.60, -0.12), (r * 0.60, 0.13)], "Metal", 40))
    hub = [(r * 0.30, dish + 0.02), (r * 0.22, dish + 0.06), (r * 0.20, dish + 0.15), (r * 0.12, dish + 0.18), (0.0, dish + 0.18)]
    part.transformed(m, lambda: part.lathe(hub, "Metal", 28))
    for k in range(10):
        a = 2 * math.pi * k / 10
        c, s = math.cos(a), math.sin(a)
        nut = m @ Matrix.Translation((r * 0.385 * c, r * 0.385 * s, dish + 0.01))
        part.transformed(nut, lambda: part.lathe([(0.018, 0.0), (0.018, 0.035), (0.0, 0.045)], "Accent" if not dual else "Metal", 6, smooth=False))
        hole = m @ Matrix.Translation((r * 0.46 * c, r * 0.46 * s, dish + 0.012))
        part.transformed(hole, lambda: part.lathe([(0.026, 0.0), (0.0, 0.002)], "Dark", 10))


def axle(part, x, y, dual, frame=None):
    """O eixo, do cubo de uma roda ao da outra. `frame`: a altura da longarina, quando a bolsa de ar precisa de um calço até ela."""
    reach = 1.07 + (0.05 if dual else 0.19)
    part.tube((x, y - reach, D + WHEEL_R), (x, y + reach, D + WHEEL_R), 0.060, "Dark", 14, caps=True)
    for s in (-1, 1):
        wheel(part, x, y, s, dual)
        if dual:            # bolsa de ar da suspensão
            part.tube((x + 0.28, y + s * 0.48, D + 0.5), (x + 0.28, y + s * 0.48, D + 0.95), 0.13, "Dark", 16, caps=True)
            part.box((x + 0.15, y + s * 0.48, D + 0.49), (0.40, 0.12, 0.08), "Dark")            # o braço, do eixo à bolsa
            if frame:
                span(part, x + 0.22, x + 0.34, y + s * 0.42, y + s * 0.54, D + 0.93, D + frame, "Dark")


def fender(part, x, y, side, r, slot, a0=10, a1=170, width=0.66, thick=0.018):
    """Para-lama em arco sobre a roda."""
    y0 = y + side * (1.24 - width)
    m = along_y(x, y0, D + WHEEL_R, side)
    ro = r + thick
    # o giro em volta de X inverte o lado: o arco vai sempre por cima da roda
    lo, hi = (180 + a0, 180 + a1) if side > 0 else (a0, a1)
    for p, q in (((ro, 0.0), (ro, width)), ((ro, width), (r, width)), ((r, width), (r, 0.0))):
        part.transformed(m, lambda: part.lathe([p, q], slot, 64, theta0=math.radians(lo), theta1=math.radians(hi)))


# --- Cabine --------------------------------------------------------------------------------------------------------

# altura sobre o piso -> (fundo, frente, meia largura, raio dos cantos), com x a partir da traseira da carreta
CAB = [(0.98, 14.72, 17.36, 1.20, 0.24), (1.10, 14.70, 17.40, 1.23, 0.26), (1.62, 14.70, 17.42, 1.24, 0.28), (1.74, 14.70, 17.42, 1.24, 0.28),
       (1.96, 14.70, 17.40, 1.24, 0.30), (2.00, 14.70, 17.39, 1.238, 0.30), (2.50, 14.70, 17.28, 1.225, 0.31), (3.02, 14.70, 17.12, 1.205, 0.32),
       (3.06, 14.70, 17.105, 1.20, 0.32), (3.35, 14.70, 16.98, 1.18, 0.34), (3.52, 14.71, 16.84, 1.15, 0.36), (3.62, 14.76, 16.66, 1.08, 0.38),
       (3.67, 14.86, 16.44, 0.96, 0.40)]
BANDS = ("body", "body", "stripe", "body", "rubber", "glass", "glass", "rubber", "body", "body", "body", "body")
SIDE = (0.0, 0.05, 0.36, 0.385, 0.42, 0.90, 0.935, 1.0)              # pontos da lateral, do fundo ao canto da frente
SIDE_TAGS = ("body", "body", "body", "rubber", "glass", "rubber", "body")
CORNER = 8


def cab_ring(level, x, y):
    z, xb, xf, hw, r = level
    side = [(xb + (xf - r - xb) * t) for t in SIDE]
    pts = [(px, -hw) for px in side]
    pts += [(xf - r + r * math.sin(a), -hw + r - r * math.cos(a)) for a in (math.pi / 2 * k / CORNER for k in range(1, CORNER + 1))]
    n = 6
    pts += [(xf + 0.03 * (1 - (2 * k / n - 1) ** 2), (-1 + 2 * k / n) * (hw - r)) for k in range(1, n)]      # frente levemente abaulada
    pts += [(xf - r + r * math.cos(a), hw - r + r * math.sin(a)) for a in (math.pi / 2 * k / CORNER for k in range(CORNER))]
    pts += [(px, hw) for px in reversed(side)]
    return [Vector((x + px, y + py, D + z)) for px, py in pts]


def cab_tags():
    corner = ["body"] * 3 + ["rubber"] + ["glass"] * (CORNER - 4)
    return list(SIDE_TAGS) + corner + ["glass"] * 6 + corner[::-1] + list(reversed(SIDE_TAGS))


def cab_shell(part, x, y):
    rings = [cab_ring(lv, x, y) for lv in CAB]
    tags = cab_tags()
    assert len(tags) == len(rings[0]) - 1, (len(tags), len(rings[0]))
    vs = [[part.bm.verts.new(p) for p in ring] for ring in rings]
    center = Vector((x + 16.0, y, 0.0))
    for i, band in enumerate(BANDS):
        for j, tag in enumerate(tags):
            if band in ("rubber", "glass") and tag in ("rubber", "glass"):
                slot = "Glass" if band == tag == "glass" else "Dark"
            else:
                slot = "Body" if band == "stripe" else "Livery"
            quad = [vs[i][j], vs[i][j + 1], vs[i + 1][j + 1], vs[i + 1][j]]
            f = part.bm.faces.new(quad)
            f.normal_update()
            c = f.calc_center_median() - center
            if f.normal.dot(Vector((c.x, c.y, 0.0))) < 0:
                f.normal_flip()
            part._finish(f, part.slot(slot), True)
    part.quad(rings[-1], "Livery", normal=(0, 0, 1))
    for a, b in zip(rings, rings[1:]):      # o fundo acompanha a curva das laterais, faixa por faixa
        part.quad([a[0], a[-1], b[-1], b[0]], "Livery", normal=(-1, 0, 0.1))
    part.quad(rings[0], "Dark", normal=(0, 0, -1))


def cab_front(part, x, y):
    fx = x + 17.43
    # grade: moldura, filetes e o emblema
    span(part, fx - 0.10, fx + 0.035, y - 0.80, y + 0.80, D + 1.00, D + 1.70, "Dark")
    for k in range(6):
        z = D + 1.06 + k * 0.115
        part.tube((fx + 0.045, y - 0.76, z), (fx + 0.045, y + 0.76, z), 0.022, "Metal", 10, caps=True)
    part.transformed(along_x(fx + 0.04, y, D + 1.84), lambda: part.lathe([(0.0, 0.03), (0.085, 0.03), (0.10, 0.0)][::-1], "Metal", 28))
    part.box((fx + 0.02, y, D + 1.84), (0.03, 0.9, 0.035), "Metal")
    # para-choque com os cantos redondos
    levels = [(0.30, 17.34, 1.18, 0.22), (0.36, 17.46, 1.23, 0.28), (0.66, 17.50, 1.245, 0.30), (0.86, 17.50, 1.245, 0.30), (0.96, 17.46, 1.22, 0.28)]
    grid = []
    for z, xf, hw, r in levels:
        ring = [(16.86, -hw)] + [(xf - r + r * math.sin(a), -hw + r - r * math.cos(a)) for a in (math.pi / 2 * k / 8 for k in range(9))]
        ring += [(px, -py) for px, py in reversed(ring)]
        grid.append([Vector((x + px, y + py, D + z)) for px, py in ring])
    vs = [[part.bm.verts.new(p) for p in ring] for ring in grid]
    for i in range(len(vs) - 1):
        for j in range(len(vs[0]) - 1):
            f = part.bm.faces.new([vs[i][j], vs[i][j + 1], vs[i + 1][j + 1], vs[i + 1][j]])
            f.normal_update()
            c = f.calc_center_median() - Vector((x + 16.6, y, D + 0.6))
            if f.normal.dot(Vector((c.x, c.y, 0))) < 0:
                f.normal_flip()
            part._finish(f, part.slot("Livery2"), True)
    part.quad(grid[-1], "Livery2", normal=(0, 0, 1))
    part.quad(grid[0], "Dark", normal=(0, 0, -1))
    span(part, x + 17.46, x + 17.515, y - 0.62, y + 0.62, D + 0.42, D + 0.60, "Dark")       # entrada de ar
    span(part, x + 17.50, x + 17.525, y - 0.26, y + 0.26, D + 0.68, D + 0.80, "Body")       # placa
    for s in (-1, 1):
        # farol: carcaça escura, dois refletores e a seta
        yy = y + s * 0.99
        m = Matrix.Translation((x + 17.36, yy, D + 1.22)) @ Matrix.Rotation(s * math.radians(22), 4, "Z")
        part.box_matrix(m @ Matrix.Diagonal((0.14, 0.34, 0.36, 1.0)), "Dark")
        for dz, r in ((0.07, 0.075), (-0.09, 0.06)):
            lens = m @ Matrix.Translation((0.07, 0.0, dz)) @ Matrix.Rotation(math.radians(90), 4, "Y")
            part.transformed(lens, lambda: part.lathe([(r * 1.25, 0.0), (r * 1.25, 0.02), (r, 0.02)], "Metal", 24))
            part.transformed(lens, lambda: part.lathe([(r, 0.018), (r * 0.6, 0.032), (0.0, 0.04)], "Body", 24))
        part.box_matrix(m @ Matrix.Translation((0.06, s * 0.125, 0.0)) @ Matrix.Diagonal((0.04, 0.05, 0.30, 1.0)), "Accent")
        part.transformed(along_x(x + 17.47, y + s * 0.83, D + 0.5), lambda: part.lathe([(0.075, 0.0), (0.075, 0.035), (0.055, 0.04), (0.0, 0.045)], "Body", 20))
        part.box((x + 17.43, y + s * 0.83, D + 0.5), (0.10, 0.26, 0.22), "Dark")
        # limpadores e alça do para-brisa
        piv = Vector((x + 17.445, y - 0.12 + s * 0.42, D + 1.97))      # os dois deitados para o mesmo lado, em repouso
        tip = piv + Vector((-0.015, 0.40, 0.075))
        part.beam(piv, tip, 0.020, "Dark")
        part.beam(tip + Vector((0.0, -0.34, -0.012)), tip + Vector((-0.004, 0.16, 0.012)), 0.026, "Dark")
        part.transformed(along_x(piv.x - 0.02, piv.y, piv.z), lambda: part.lathe([(0.03, 0.0), (0.03, 0.04), (0.0, 0.045)], "Dark", 16))
    # quebra-sol, luzes de teto e buzinas
    for k in range(8):
        a, b = -1.02 + 2.04 * k / 8, -1.02 + 2.04 * (k + 1) / 8
        bow = lambda t: 0.26 - 0.16 * (t / 1.02) ** 2  # noqa: E731
        part.quad([(x + 17.04, y + a, D + 3.16), (x + 17.04, y + b, D + 3.16), (x + 17.04 + bow(b), y + b, D + 3.05), (x + 17.04 + bow(a), y + a, D + 3.05)],
                  "Glass", normal=(0.3, 0, 1))
        part.quad([(x + 17.04, y + a, D + 3.14), (x + 17.04, y + b, D + 3.14), (x + 17.04 + bow(b), y + b, D + 3.03), (x + 17.04 + bow(a), y + a, D + 3.03)],
                  "Dark", normal=(-0.3, 0, -1))
    for k in range(5):
        part.box((x + 16.80, y - 0.72 + k * 0.36, D + 3.60), (0.10, 0.12, 0.055), "Accent")
    for s in (-1, 1):
        part.tube((x + 15.95, y + s * 0.62, D + 3.76), (x + 16.45, y + s * 0.62, D + 3.76), 0.028, "Metal", 12, caps=True)
        part.transformed(along_x(x + 16.45, y + s * 0.62, D + 3.76), lambda: part.lathe([(0.028, 0.0), (0.04, 0.10), (0.085, 0.20), (0.07, 0.20), (0.0, 0.12)], "Metal", 20))
        part.box((x + 16.1, y + s * 0.62, D + 3.71), (0.06, 0.06, 0.08), "Dark")


def cab_sides(part, x, y):
    for s in (-1, 1):
        o = y + s * 1.243
        # frestas da porta, maçaneta e friso
        for px, z0, z1 in ((15.62, 1.06, 3.06), (16.90, 1.30, 1.98)):
            part.box((x + px, o, D + (z0 + z1) / 2), (0.014, 0.012, z1 - z0), "Dark")
        part.box((x + 16.2, o, D + 1.06), (1.16, 0.012, 0.014), "Dark")
        part.box((x + 15.80, o + s * 0.02, D + 1.86), (0.20, 0.045, 0.045), "Metal")
        part.box((x + 15.80, o + s * 0.002, D + 1.86), (0.26, 0.012, 0.11), "Dark")
        part.tube((x + 15.50, o + s * 0.05, D + 1.25), (x + 15.50, o + s * 0.05, D + 2.85), 0.018, "Metal", 10, caps=True)      # pega-mão
        for z in (1.3, 2.8):
            part.tube((x + 15.50, o, D + z), (x + 15.50, o + s * 0.05, D + z), 0.014, "Metal", 8)
        # degraus
        for k, z in enumerate((0.42, 0.72)):
            span(part, x + 15.02, x + 15.62, y + s * 0.92, y + s * (1.22 - k * 0.03), D + z - 0.03, D + z, "Metal")
            for j in range(5):
                part.box((x + 15.1 + j * 0.11, y + s * 1.08, D + z + 0.006), (0.03, 0.22, 0.012), "Dark")
        span(part, x + 14.98, x + 15.66, y + s * 0.80, y + s * 0.93, D + 0.34, D + 1.0, "Dark")
        for px in (14.99, 15.65):
            span(part, x + px - 0.02, x + px + 0.02, y + s * 0.92, y + s * 1.23, D + 0.34, D + 1.02, "Livery2")
        # retrovisor: braço, carcaça arredondada e os dois espelhos
        mx, my = x + 17.02, y + s * 1.46
        for z in (2.18, 2.92):
            part.tube((x + 16.86, y + s * 1.20, D + z), (mx, my, D + z), 0.020, "Dark", 10, caps=True)
        hx, hy = 0.085, 0.145
        prof = [(math.copysign(abs(math.cos(a)) ** 0.5, math.cos(a)) * hx, math.copysign(abs(math.sin(a)) ** 0.5, math.sin(a)) * hy)
                for a in (2 * math.pi * k / 20 for k in range(20))]
        rows = [(2.06, 0.75), (2.10, 1.0), (2.96, 1.0), (3.01, 0.75)]
        loop = prof + prof[:1]          # o espelhamento em Y inverte o sentido da volta
        part.grid([[(mx + px * f, my + s * py * f, D + z) for px, py in (loop if s > 0 else loop[::-1])] for z, f in rows], "Livery")
        for z, n in ((2.06, -1), (3.01, 1)):
            part.quad([(mx + px * 0.75, my + s * py * 0.75, D + z) for px, py in prof], "Livery", normal=(0, 0, n))
        part.box((mx - 0.088, my, D + 2.66), (0.012, 0.22, 0.52), "Glass")
        part.box((mx - 0.088, my, D + 2.22), (0.012, 0.22, 0.22), "Glass")
        # suspiro e luz lateral
        part.box((x + 17.12, y + s * 1.235, D + 1.52), (0.12, 0.03, 0.05), "Accent")
        for k in range(5):
            part.box((x + 15.05, o, D + 2.30 + k * 0.10), (0.34, 0.016, 0.035), "Dark")


def deflector(part, x, y):
    """Defletor do teto, que sobe da cabine até a altura do tanque."""
    prof = [(16.35, 3.66), (16.0, 3.80), (15.6, 3.95), (15.2, 4.06), (14.86, 4.12)]
    n = 10
    top = []
    for px, z in prof:
        row = []
        for k in range(n + 1):
            t = -1 + 2 * k / n
            row.append(Vector((x + px, y + t * (0.74 + 0.05 * (16.35 - px)), D + z - 0.10 * abs(t) ** 4 * min(1.0, (16.35 - px)))))
        top.append(row)
    for a, b in zip(top, top[1:]):
        for k in range(n):
            part.quad([a[k], a[k + 1], b[k + 1], b[k]], "Livery", normal=(0.2, 0, 1))
        for k, s in ((0, -1), (n, 1)):
            part.quad([a[k], b[k], (b[k].x, b[k].y, D + 3.6), (a[k].x, a[k].y, D + 3.6)], "Livery", normal=(0, s, 0))
    part.quad([top[-1][0], *top[-1][1:], (top[-1][-1].x, top[-1][-1].y, D + 3.62), (top[-1][0].x, top[-1][0].y, D + 3.62)], "Dark", normal=(-1, 0, 0))


def tractor(part, x, y):
    cab_shell(part, x, y)
    cab_front(part, x, y)
    cab_sides(part, x, y)
    deflector(part, x, y)
    # longarinas, travessas e a quinta roda
    for s in (-1, 1):
        span(part, x + 11.1, x + 17.0, y + s * 0.36, y + s * 0.44, D + 0.72, D + 1.0, "Dark")
        for z in (0.73, 0.99):
            part.box((x + 14.05, y + s * 0.44, D + z), (5.9, 0.14, 0.02), "Dark")
    for px in (11.12, 12.45, 14.2):
        span(part, x + px - 0.05, x + px + 0.05, y - 0.4, y + 0.4, D + 0.74, D + 0.98, "Dark")
    part.transformed(Matrix.Translation((x + 12.4, y, D + 1.03)), lambda: part.lathe([(0.0, 0.0), (0.50, 0.0), (0.50, 0.09), (0.0, 0.09)], "Metal", 40, smooth=False))
    for s in (-1, 1):                           # as molas do eixo da frente
        a, b = sorted((y + s * 0.36, y + s * 0.44))
        span(part, x + 16.23, x + 16.33, a, b, D + 0.50, D + 0.76, "Dark")
    for px, dual in ((11.75, True), (13.05, True), (16.28, False)):
        axle(part, x + px, y, dual)
        for s in (-1, 1):
            if dual:
                fender(part, x + px, y, s, 0.60, "Dark", 20, 160)
                a, b = sorted((y + s * 0.44, y + s * 0.53))                 # o suporte do para-lama
                span(part, x + px - 0.03, x + px + 0.03, a, b, D + 0.98, D + 1.13, "Dark")
                a, b = sorted((y + s * 0.44, y + s * 0.68))
                span(part, x + px - 0.03, x + px + 0.03, a, b, D + 1.07, D + 1.13, "Dark")
            else:
                fender(part, x + px, y, s, 0.63, "Dark", -8, 188, width=0.46, thick=0.055)
                # o vão da roda, recortado na lateral da cabine
                lo, hi = (228, 312) if s > 0 else (48, 132)
                part.transformed(along_y(x + px, y + s * 1.248, D + WHEEL_R, s),
                                 lambda: part.lathe([(0.65, 0.0), (0.49, 0.0)], "Dark", 72, theta0=math.radians(lo), theta1=math.radians(hi)))
    # tanques de combustível, um de cada lado, com cintas, tampa e degrau
    for s in (-1, 1):
        ty, tz = y + s * 0.92, D + 0.66
        prof = [(0.0, 0.0), (0.24, 0.0), (0.29, 0.04), (0.29, 0.86), (0.24, 0.90), (0.0, 0.90)]
        for a, b in zip(prof, prof[1:]):
            part.transformed(along_x(x + 13.82, ty, tz), lambda: part.lathe([a, b], "Metal", 40))
        for dx in (0.18, 0.68):
            part.transformed(along_x(x + 13.82 + dx, ty, tz), lambda: part.lathe([(0.295, 0.0), (0.302, 0.0), (0.302, 0.06), (0.295, 0.06)], "Dark", 40, smooth=False))
        for dx in (0.18, 0.68):                 # os braços até a longarina
            a, b = sorted((y + s * 0.42, y + s * 0.70))
            span(part, x + 13.82 + dx, x + 13.88 + dx, a, b, D + 0.73, D + 0.81, "Dark")
        part.tube((x + 14.5, ty + s * 0.12, tz + 0.22), (x + 14.5, ty + s * 0.17, tz + 0.33), 0.055, "Dark", 16, caps=True)
    # atrás da cabine: escapamento com proteção furada, balões de ar, passarela e as mangueiras de ar
    ex, ey = x + 14.52, y + 0.98
    part.tube((ex, ey, D + 1.0), (ex, ey, D + 3.75), 0.065, "Metal", 20, caps=True)
    part.tube((ex, ey, D + 1.35), (ex, ey, D + 2.75), 0.115, "Metal", 24, caps=True)
    for k in range(9):
        for j in range(5):
            a = math.radians(100 + j * 40)
            part.box((ex + 0.115 * math.cos(a), ey + 0.115 * math.sin(a), D + 1.48 + k * 0.14), (0.02, 0.05, 0.08), "Dark", rotation_z=a)
    part.tube((ex, ey, D + 3.70), (ex - 0.16, ey, D + 3.92), 0.065, "Metal", 20, caps=True)
    for k, sl in enumerate(("Livery", "Accent", "Dark")):
        yy = y - 0.22 + k * 0.2
        pts = []
        for i in range(169):                    # 12 pontos por volta: com menos, a mola saía em zigue-zague
            t = i / 168
            sagz = 1.95 - 0.45 * math.sin(math.pi * t)
            c = 0.045 * min(1.0, max(0.0, min(t, 1.0 - t) - 0.06) / 0.08)
            pts.append((x + 14.70 - 2.07 * t, yy + c * math.cos(t * math.tau * 14), D + sagz + c * math.sin(t * math.tau * 14)))
        part.sweep(pts, [0.014] * len(pts), sl, sides=6)
    span(part, x + 13.5, x + 14.55, y - 0.62, y + 0.62, D + 1.01, D + 1.035, "Metal")
    for px in (13.65, 14.35):                   # os pés da passarela
        span(part, x + px, x + px + 0.08, y - 0.52, y + 0.52, D + 0.98, D + 1.015, "Dark")
    span(part, x + 14.29, x + 14.43, y - 0.42, y + 0.42, D + 0.70, D + 0.78, "Dark")            # a cinta do reservatório de ar
    part.tube((x + 14.36, y - 0.3, D + 0.6), (x + 14.36, y + 0.3, D + 0.6), 0.13, "Livery2", 18, caps=True)
    for s in (-1, 1):       # para-barros
        span(part, x + 11.02, x + 11.05, y + s * 0.62, y + s * 1.24, D + 0.12, D + 0.80, "Dark")
        span(part, x + 11.02, x + 11.14, y + s * 0.40, y + s * 0.70, D + 0.74, D + 0.82, "Dark")


# --- Carreta ----------------------------------------------------------------------------------------------------------

def hazard(part, x, y, z):
    """Painel de segurança e losango de risco, na lateral."""
    m = Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(45), 4, "Y")
    part.box_matrix(m @ Matrix.Diagonal((0.36, 0.016, 0.36, 1.0)), "Body")
    part.box_matrix(m @ Matrix.Diagonal((0.31, 0.022, 0.31, 1.0)), "Accent")
    part.box((x + 0.52, y, z), (0.42, 0.018, 0.30), "Dark")
    part.box((x + 0.52, y, z), (0.39, 0.024, 0.27), "Accent")
    part.box((x + 0.52, y, z), (0.39, 0.028, 0.018), "Dark")


def trailer(part, x, y):
    r, cz = 1.18, D + 2.42
    x0, length = x + 0.95, 11.75
    ax = along_x(x0, y, cz)
    cap = 0.42
    dome = [(r * math.sin(a), cap * (1 - math.cos(a))) for a in (math.pi / 2 * k / 12 for k in range(13))]
    dome[0] = (0.0, 0.0)
    part.transformed(ax, lambda: part.lathe(dome, "Metal", 72))
    part.transformed(ax, lambda: part.lathe([(r, cap), (r, length - cap)], "Metal", 72))
    part.transformed(ax, lambda: part.lathe([(a, length - b) for a, b in reversed(dome)], "Metal", 72))
    for k in range(7):      # anéis de reforço do casco externo
        a = cap + 0.05 + (length - 2 * cap - 0.16) * k / 6
        ring = [(r, a), (r + 0.035, a + 0.012), (r + 0.035, a + 0.05), (r, a + 0.062)]
        part.transformed(ax, lambda: part.lathe(ring, "Metal", 72, smooth=False))
    for s in (-1, 1):       # faixas da empresa nas laterais
        c = math.radians(90 * s)
        for lo, hi, slot in ((-13, 9, "Livery"), (11, 14, "Accent")):
            t0, t1 = sorted((c - s * math.radians(lo), c - s * math.radians(hi)))
            for k in range(6):
                a = cap + 0.05 + (length - 2 * cap - 0.16) * k / 6 + 0.09
                b = a + (length - 2 * cap - 0.16) / 6 - 0.12
                part.transformed(ax, lambda: part.lathe([(r + 0.004, a), (r + 0.004, b)], slot, 72 * 3, theta0=t0, theta1=t1))
    # passarela do topo, com a boca de visita
    span(part, x0 + 1.0, x0 + length - 1.0, y - 0.22, y + 0.22, cz + r + 0.02, cz + r + 0.05, "Metal")
    part.tube((x0 + 5.6, y, cz + r), (x0 + 5.6, y, cz + r + 0.13), 0.28, "Metal", 28, caps=True)
    # chassi: longarinas, berços e as fitas refletivas
    for s in (-1, 1):
        span(part, x + 0.95, x + 12.9, y + s * 0.44, y + s * 0.54, D + 1.12, D + 1.34, "Dark")
        for k in range(16):
            part.box((x + 0.85 + k * 0.76, y + s * 1.13, D + 1.20), (0.36, 0.012, 0.055), "Accent" if k % 2 else "Body")
        span(part, x + 0.6, x + 12.5, y + s * 1.07, y + s * 1.124, D + 1.14, D + 1.26, "Metal")
    for px in (1.7, 4.2, 6.8, 9.4, 11.9):
        span(part, x + px - 0.06, x + px + 0.06, y - 1.08, y + 1.08, D + 1.14, D + 1.30, "Dark")
        for s in (-1, 1):
            part.beam((x + px, y + s * 1.02, D + 1.28), (x + px, y + s * 0.86, D + 1.66), 0.12, "Dark")
    for px in (2.0, 3.35, 4.70):
        axle(part, x + px, y, True, 1.14)
        for s in (-1, 1):
            fender(part, x + px, y, s, 0.58, "Livery2", 22, 158)
    # proteção lateral, pés de apoio com manivela, porta-mangueiras e estepe
    for s in (-1, 1):
        for z in (0.62, 0.92):
            span(part, x + 5.6, x + 9.2, y + s * 1.15, y + s * 1.18, D + z - 0.06, D + z + 0.06, "Metal")
        for px in (5.9, 7.4, 8.9):
            span(part, x + px - 0.04, x + px + 0.04, y + s * 1.08, y + s * 1.165, D + 0.54, D + 1.2, "Dark")
        span(part, x + 9.62, x + 9.78, y + s * 0.78, y + s * 0.94, D + 0.42, D + 1.2, "Metal")
        span(part, x + 9.65, x + 9.75, y + s * 0.81, y + s * 0.91, D + 0.06, D + 0.5, "Metal")
        span(part, x + 9.52, x + 9.88, y + s * 0.70, y + s * 1.02, D, D + 0.06, "Metal")
        hazard(part, x + 6.6, y + s * (r + 0.02), cz)
    span(part, x + 9.63, x + 9.77, y - 0.94, y + 0.94, D + 1.13, D + 1.25, "Dark")              # a travessa dos pés de apoio
    part.beam((x + 9.7, y - 0.94, D + 1.05), (x + 9.7, y - 1.12, D + 1.05), 0.03, "Accent")
    part.beam((x + 9.7, y - 1.12, D + 1.05), (x + 9.55, y - 1.12, D + 0.86), 0.03, "Accent")
    part.tube((x + 5.6, y + 0.82, D + 0.92), (x + 9.2, y + 0.82, D + 0.92), 0.12, "Body", 20, caps=True)
    for px in (6.2, 8.6):                       # os suportes do porta-mangueiras
        span(part, x + px - 0.04, x + px + 0.04, y + 0.50, y + 1.10, D + 1.02, D + 1.16, "Dark")
    tire(part, Matrix.Translation((x + 7.6, y - 0.35, D + 0.86)))
    part.tube((x + 7.6, y - 0.35, D + 0.965), (x + 7.6, y - 0.35, D + 0.990), 0.30, "Metal", 28, caps=True)      # o prato do estepe, pendurado numa travessa
    part.tube((x + 7.6, y - 0.35, D + 0.98), (x + 7.6, y - 0.35, D + 1.14), 0.05, "Metal", 14, caps=True)
    span(part, x + 7.54, x + 7.66, y - 0.52, y + 0.52, D + 1.12, D + 1.20, "Dark")
    # gabinete traseiro, com as portas abertas e as válvulas à vista
    gx0, gx1, z0, z1 = x + 0.12, x + 1.0, D + 1.0, D + 2.75
    span(part, gx1 - 0.06, gx1 + 0.1, y - 1.05, y + 1.05, z0, z1, "Body")
    for zz in (z0, z1):
        span(part, gx0, gx1, y - 1.08, y + 1.08, zz - 0.025, zz + 0.025, "Body")
    for s in (-1, 1):
        span(part, gx0, gx1, y + s * 1.05, y + s * 1.08, z0, z1, "Body")
        a = math.radians(s * 100)      # folha aberta para fora
        m = Matrix.Translation((gx0, y + s * 1.07, (z0 + z1) / 2)) @ Matrix.Rotation(-a * 0.97, 4, "Z") @ Matrix.Translation((0.0, -s * 0.5, 0.0))
        part.box_matrix(m @ Matrix.Diagonal((0.03, 1.0, z1 - z0 - 0.06, 1.0)), "Body")
        part.box_matrix(m @ Matrix.Translation((0.0, -s * 0.42, 0.0)) @ Matrix.Diagonal((0.06, 0.04, 0.24, 1.0)), "Metal")
    for k in range(4):      # tubos com volantes
        yy = y - 0.72 + k * 0.48
        part.tube((gx0 + 0.45, yy, z0), (gx0 + 0.45, yy, z0 + 1.15), 0.05, "Metal", 16)
        part.tube((gx0 + 0.45, yy, z0 + 1.15), (gx1, yy, z0 + 1.15), 0.05, "Metal", 16)
        elbow = [(0.052 * math.sin(math.pi * j / 10), z0 + 1.15 - 0.052 * math.cos(math.pi * j / 10)) for j in range(11)]
        elbow[0], elbow[-1] = (0.0, z0 + 1.098), (0.0, z0 + 1.202)
        part.lathe(elbow, "Metal", 16, offset=(gx0 + 0.45, yy))
        part.tube((gx0 + 0.45, yy, z0 + 0.55), (gx0 + 0.165, yy, z0 + 0.55), 0.022, "Metal", 10, caps=True)
        wheel_m = along_x(gx0 + 0.16, yy, z0 + 0.55)
        part.transformed(wheel_m, lambda: part.lathe([(0.095, 0.0), (0.12, 0.0), (0.12, 0.025), (0.095, 0.025), (0.095, 0.0)], "Accent" if k % 2 else "Livery", 24, smooth=False))
        part.box((gx0 + 0.17, yy, z0 + 0.55), (0.02, 0.21, 0.025), "Dark")
        part.box((gx0 + 0.17, yy, z0 + 0.55), (0.02, 0.025, 0.21), "Dark")
    part.tube((gx0 + 0.45, y - 0.80, D + 1.2), (gx0 + 0.45, y + 0.80, D + 1.2), 0.068, "Metal", 24, caps=True)       # o coletor, que liga os três bocais aos canos
    for k in range(3):      # manômetros
        part.tube((gx0 + 0.77, y - 0.4 + k * 0.4, z1 - 0.28), (gx1 - 0.05, y - 0.4 + k * 0.4, z1 - 0.28), 0.018, "Metal", 10, caps=True)
        part.transformed(along_x(gx0 + 0.72, y - 0.4 + k * 0.4, z1 - 0.28), lambda: part.lathe([(0.0, 0.0), (0.10, 0.0), (0.10, 0.06), (0.0, 0.06)], "Metal", 24, smooth=False))
        part.transformed(along_x(gx0 + 0.712, y - 0.4 + k * 0.4, z1 - 0.28), lambda: part.lathe([(0.0, 0.0), (0.085, 0.0)], "Body", 24))
        part.beam((gx0 + 0.706, y - 0.4 + k * 0.4, z1 - 0.28), (gx0 + 0.706, y - 0.4 + k * 0.4 + 0.045, z1 - 0.23), 0.012, "Dark")
    # bocais onde engatam a mangueira e o braço
    for yy in (y - 0.5, y, y + 0.5):
        part.transformed(along_x(x - 0.12, yy, D + 1.2), lambda: part.lathe([(0.0, 0.0), (0.10, 0.0), (0.10, 0.07), (0.065, 0.07), (0.065, 0.68), (0.0, 0.68)], "Metal", 24, smooth=False))
    # para-choque traseiro, lanternas, placa, escada e para-barros
    span(part, x + 0.30, x + 0.42, y - 1.15, y + 1.15, D + 0.48, D + 0.64, "Metal")
    for k in range(8):
        part.box((x + 0.295, y - 1.0 + k * 0.286, D + 0.56), (0.012, 0.14, 0.12), "Accent")
    for s in (-1, 1):
        span(part, x + 0.34, x + 0.42, y + s * 0.5, y + s * 0.6, D + 0.6, D + 1.14, "Dark")
        span(part, x + 0.30, x + 0.40, y + s * 0.72, y + s * 1.12, D + 0.72, D + 0.90, "Dark")
        span(part, x + 0.35, x + 0.39, y + s * 0.55, y + s * 0.80, D + 0.77, D + 0.85, "Dark")
        for k in range(3):
            part.transformed(along_x(x + 0.285, y + s * (0.80 + k * 0.12), D + 0.81), lambda: part.lathe([(0.0, 0.0), (0.045, 0.004), (0.048, 0.02)], "Accent", 18))
        span(part, x + 1.30, x + 1.33, y + s * 0.58, y + s * 1.24, D + 0.14, D + 0.92, "Dark")
        span(part, x + 1.29, x + 1.34, y + s * 0.95, y + s * 1.10, D + 0.88, D + 1.17, "Dark")
    span(part, x + 0.29, x + 0.31, y - 0.26, y + 0.26, D + 0.74, D + 0.88, "Body")
    span(part, x + 0.30, x + 0.36, y - 0.55, y + 0.55, D + 0.79, D + 0.83, "Dark")              # a travessa da placa
    # a escada: sai do teto do gabinete, acompanha a calota a 10 cm dela e chega à passarela. Antes era reta, e entrava no tanque
    def rail(a, side, off):
        """O ponto da escada no ângulo `a` da calota (0 no meio dela, 90° na borda), a `off` dela."""
        yy, rho = side * 0.19, r * math.sin(a)
        dz = math.sqrt(max(rho * rho - yy * yy, 0.0))
        nx, nr = -math.cos(a) / cap, math.sin(a) / r
        n = math.hypot(nx, nr)
        return Vector((x0 + cap * (1 - math.cos(a)) + off * nx / n, y + yy, cz + dz + off * nr / n))
    turns = [math.radians(26 + 62 * k / 15) for k in range(16)]
    for side in (-1, 1):
        low = rail(turns[0], side, 0.10)
        top = [Vector((x0 + 0.70, low.y, cz + r + 0.10)), Vector((x0 + 0.95, low.y, cz + r + 0.10)), Vector((x0 + 1.04, low.y, cz + r + 0.035))]
        path = [Vector((low.x, low.y, z1 + 0.015))] + [rail(t, side, 0.10) for t in turns] + top
        part.sweep(path, [0.018] * len(path), "Metal", sides=10, cap=True)
        for t in (turns[2], turns[7], turns[12]):
            part.tube(rail(t, side, 0.10), rail(t, side, -0.01), 0.012, "Metal", 8, caps=True)
    for t in turns[1::2]:
        part.tube(rail(t, -1, 0.10), rail(t, 1, 0.10), 0.014, "Metal", 10, caps=True)


def hose(part, points, r=0.065):
    """Mangueira flexível: uma curva suave pelos pontos (Catmull-Rom), com um engate de metal em cada ponta."""
    p = [Vector(q) for q in points]
    p = [p[0] * 2 - p[1]] + p + [p[-1] * 2 - p[-2]]
    curve = []
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        n = max(4, round((c - b).length / 0.14))
        for k in range(n):
            t = k / n
            q = 0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)
            q.z = max(q.z, D + r)
            curve.append(q)
    curve.append(p[-2].copy())
    part.sweep(curve, [r] * len(curve), "Dark", sides=14)
    for a, b in ((curve[0], curve[2]), (curve[-1], curve[-3])):
        u = (b - a).normalized()
        part.tube(a - u * 0.05, a + u * 0.22, r * 1.25, "Metal", 18, caps=True)
        part.tube(a + u * 0.02, a + u * 0.07, r * 1.7, "Accent", 18, caps=True, smooth=False)


# --- Em volta ------------------------------------------------------------------------------------------------------------

def cone(part, x, y):
    part.box((x, y, D + 0.015), (0.36, 0.36, 0.03), "Dark")
    part.lathe([(0.13, D + 0.03), (0.09, D + 0.28)], "Accent", 24, offset=(x, y))
    part.lathe([(0.09, D + 0.28), (0.065, D + 0.44)], "Body", 24, offset=(x, y))
    part.lathe([(0.065, D + 0.44), (0.025, D + 0.70), (0.0, D + 0.71)], "Accent", 24, offset=(x, y))


def chock(part, x, y, way):
    """Calço na frente (way = 1) ou atrás (−1) de uma roda."""
    for s in (-1, 1):
        part.quad([(x, y + s * 0.11, D), (x + way * 0.24, y + s * 0.11, D), (x, y + s * 0.11, D + 0.20)], "Accent", normal=(0, s, 0))
    part.quad([(x, y - 0.11, D), (x, y + 0.11, D), (x, y + 0.11, D + 0.20), (x, y - 0.11, D + 0.20)], "Accent", normal=(-way, 0, 0))
    part.quad([(x + way * 0.24, y - 0.11, D), (x + way * 0.24, y + 0.11, D), (x, y + 0.11, D + 0.20), (x, y - 0.11, D + 0.20)], "Accent", normal=(way, 0, 1))


def truck(part, x, y, parked=True):
    """O caminhão inteiro. `parked`: com os calços e os cones de quem está descarregando."""
    trailer(part, x, y)
    tractor(part, x, y)
    if parked:
        for s in (-1, 1):
            chock(part, x + 4.70 + WHEEL_R * 0.80, y + s * 1.05, 1)
            chock(part, x + 2.00 - WHEEL_R * 0.80, y + s * 1.05, -1)
        for dx, dy in ((-2.9, -1.1), (4.0, 2.3), (10.0, 2.3), (18.6, 1.5), (18.6, -1.5), (10.0, -2.3), (4.0, -2.3)):
            cone(part, x + dx, y + dy)
