"""Bombas e mangueiras com bocas de verdade: cada boca é (posição, direção para fora), e a mangueira sai reta dela antes de fazer a curva. Antes, a ponta
de uma mangueira era só um ponto perto da peça: encostava, passava na conferência de encaixe e ficava torta ou presa na beira de um cano."""

import math

from mathutils import Matrix, Vector

import build_factory as FB
import pad_props as G
import props as R
from lab_props import solid_lathe
from launchpad_params import DECK_Z as D

TAU = 2 * math.pi


def bezier(a, b, c, d, n):
    return [a * (1 - t) ** 3 + b * 3 * t * (1 - t) ** 2 + c * 3 * t * t * (1 - t) + d * t ** 3 for t in (k / n for k in range(n + 1))]


def fitting(part, p, d, r):
    """O engate de uma mangueira na boca `p`, no eixo dela: a luva, a porca e o anel."""
    part.tube(p - d * 0.01, p + d * (0.10 + 2.0 * r), r * 1.22, "Metal", 22, caps=True, smooth=False)
    part.tube(p - d * 0.004, p + d * (0.02 + 0.6 * r), r * 1.62, "Accent", 8, caps=True, smooth=False)
    part.tube(p + d * (0.10 + 2.0 * r), p + d * (0.115 + 2.2 * r), r * 1.12, "Dark", 22, caps=True, smooth=False)


def hose(part, start, end, r, ground=(), splice=0.0):
    """Mangueira entre duas bocas, (posição, direção). Sai reta de cada uma, desce ao chão e passa pelos pontos (x, y) de `ground`. `splice`: o comprimento
    de cada lance, em m, com um engate em cada emenda."""
    (p0, d0), (p1, d1) = ((Vector(p), Vector(d).normalized()) for p, d in (start, end))
    fitting(part, p0, d0, r)
    fitting(part, p1, d1, r)
    s = 0.12 + 2.2 * r
    a, b = p0 + d0 * s, p1 + d1 * s
    line = [p0 + d0 * 0.02]
    if not ground:
        h = (b - a).length * 0.42
        line += bezier(a, a + d0 * h, b + d1 * h, b, 28)
    else:
        g = [Vector((x, y, D + r)) for x, y in ground]
        way = [((g[min(k + 1, len(g) - 1)] - g[max(k - 1, 0)]).normalized() if len(g) > 1 else (b - a).normalized()) for k in range(len(g))]
        for v in way:
            v.z = 0.0
        h0, h1 = (g[0] - a).length * 0.45, (b - g[-1]).length * 0.45
        line += bezier(a, a + d0 * h0, g[0] - way[0] * h0, g[0], 24)
        for k in range(len(g) - 1):
            h = (g[k + 1] - g[k]).length / 3
            line += bezier(g[k], g[k] + way[k] * h, g[k + 1] - way[k + 1] * h, g[k + 1], max(6, round(3 * h / 0.15)))[1:]
        line += bezier(g[-1], g[-1] + way[-1] * h1, b + d1 * h1, b, 24)[1:]
    line.append(p1 + d1 * 0.02)
    for q in line:
        q.z = max(q.z, D + r)
    part.sweep(line, [r] * len(line), "Dark", sides=16, cap=True)
    total = sum((b - a).length for a, b in zip(line, line[1:]))
    parts, run = round(total / splice) if splice else 0, 0.0
    marks = [total * k / parts for k in range(1, parts)]
    for a, b in zip(line, line[1:]):
        step = (b - a).length
        if marks and run + step >= marks[0]:
            c, d = a.lerp(b, (marks.pop(0) - run) / step), (b - a).normalized()
            c.z += 0.62 * r                     # o engate é mais gordo que a mangueira: ela sobe um pouco ali
            for w in (-1, 1):
                part.tube(c - Vector((0, 0, 0.45 * r)) + d * w * 0.004, c - Vector((0, 0, 0.45 * r)) + d * w * (0.04 + 1.4 * r), r * 1.20, "Metal", 22, caps=True, smooth=False)
            part.tube(c - Vector((0, 0, 0.45 * r)) - d * 0.45 * r, c - Vector((0, 0, 0.45 * r)) + d * 0.45 * r, r * 1.42, "Accent", 8, caps=True, smooth=False)
        run += step


def pump(part, x, y, slot="Livery", out=(0.0, -1.0), inlets=1, r_in=0.05, r_out=0.05):
    """Motobomba num estrado, com o eixo em X: a sucção olha para −X, com um coletor se houver mais de uma mangueira, e a descarga sobe da voluta e vira
    para `out`. Devolve as bocas: ([sucções], descarga)."""
    zc = D + 0.72
    for s in (-1, 1):                           # o estrado: duas vigas U, as travessas e a chapa
        part.box((x, y + s * 0.42, D + 0.08), (2.5, 0.10, 0.16), "Dark")
        for dx in (-1.05, 1.05):
            part.box((x + dx, y + s * 0.52, D + 0.012), (0.18, 0.14, 0.024), "Metal")
            part.tube((x + dx, y + s * 0.55, D + 0.02), (x + dx, y + s * 0.55, D + 0.05), 0.016, "Dark", 6, caps=True, smooth=False)
    for dx in (-1.2, -0.4, 0.4, 1.2):
        part.box((x + dx, y, D + 0.08), (0.08, 0.76, 0.12), "Dark")
    part.box((x, y, D + 0.17), (2.5, 0.96, 0.02), "Metal")
    top = D + 0.18

    def turned(x0, prof, sl, seg=40):
        part.transformed(FB.along_x(x0, y, zc), lambda: solid_lathe(part, prof, sl, seg))
    # o motor elétrico: a carcaça com aletas, as tampas, a capa do ventilador e a caixa de ligação
    rm = 0.27
    turned(x - 0.02, [(0.0, 0.0), (0.16, 0.0), (0.24, 0.05), (rm + 0.015, 0.06), (rm + 0.015, 0.10), (rm, 0.10), (rm, 0.80), (rm + 0.015, 0.80), (rm + 0.015, 0.84), (rm + 0.03, 0.84), (rm + 0.03, 1.06), (0.25, 1.11), (0.0, 1.11)], slot)
    for k in range(28):
        a = TAU * (k + 0.5) / 28
        if abs(math.sin(a) + 1) > 0.12 and abs(math.sin(a) - 1) > 0.10:
            part.box_matrix(Matrix.Translation((x + 0.43, y, zc)) @ Matrix.Rotation(a, 4, "X") @ Matrix.Translation((0, rm + 0.018, 0)) @ Matrix.Diagonal((0.68, 0.044, 0.010, 1.0)), slot)
    turned(x + 1.088, [(0.20, 0.0), (0.20, 0.006), (0.0, 0.006)], "Dark")
    for q in (0.05, 0.10, 0.15):                # a grade do ventilador
        turned(x + 1.092, [(q, 0.0), (q, 0.008), (q + 0.014, 0.008), (q + 0.014, 0.0)], slot)
    R.rounded(part, x + 0.42, y, 0.15, 0.11, 0.02, zc + rm - 0.02, zc + rm + 0.13, slot, bevel=0.015)
    part.box((x + 0.42, y, zc + rm + 0.135), (0.26, 0.18, 0.012), "Metal")
    part.tube((x + 0.56, y, zc + rm + 0.05), (x + 0.62, y, zc + rm + 0.05), 0.022, "Metal", 14, caps=True)
    path = [Vector(q) for q in ((x + 0.61, y, zc + 0.32), (x + 0.70, y + 0.02, zc + 0.335), (x + 0.72, y + 0.22, zc + 0.32), (x + 0.72, y + 0.37, zc + 0.10), (x + 0.72, y + 0.39, zc - 0.20), (x + 0.72, y + 0.39, top - 0.01))]
    line = [path[0]] + [q for k in range(1, 5) for q in bezier(*(lambda m, n: (m, m.lerp(path[k], 0.66), n.lerp(path[k], 0.66), n))((path[k - 1] + path[k]) / 2, (path[k] + path[k + 1]) / 2), 6)] + [path[-1]]  # noqa: B023
    part.sweep(line, [0.014] * len(line), "Dark", sides=10, cap=True)          # o cabo de força, da caixa de ligação ao estrado, por fora da carcaça
    for dx in (0.16, 0.68):
        for s in (-1, 1):
            part.box((x + dx, y + s * 0.19, (top + zc - 0.17) / 2), (0.12, 0.10, zc - 0.17 - top), slot)
            part.box((x + dx, y + s * 0.26, top + 0.012), (0.14, 0.14, 0.024), slot)
            part.tube((x + dx, y + s * 0.29, top + 0.02), (x + dx, y + s * 0.29, top + 0.05), 0.014, "Dark", 6, caps=True, smooth=False)
    # a proteção do acoplamento e o mancal
    turned(x - 0.30, [(0.0, 0.0), (0.13, 0.0), (0.13, 0.29), (0.0, 0.29)], "Accent", 32)
    part.box((x - 0.16, y, (top + zc - 0.11) / 2), (0.16, 0.14, zc - 0.11 - top), "Accent")
    # a voluta: a carcaça redonda, a tampa com os parafusos, os pés
    xv, rv = x - 0.60, 0.30
    turned(xv - 0.13, [(0.0, 0.0), (0.22, 0.0), (rv - 0.03, 0.02), (rv, 0.06), (rv, 0.20), (rv - 0.03, 0.24), (0.20, 0.26), (0.14, 0.31), (0.14, 0.34), (0.0, 0.34)], "Metal", 48)
    turned(xv - 0.155, [(0.0, 0.0), (0.21, 0.0), (0.21, 0.03), (0.0, 0.03)], "Metal", 40)
    for k in range(10):
        a = TAU * k / 10
        part.tube((xv - 0.175, y + 0.18 * math.cos(a), zc + 0.18 * math.sin(a)), (xv - 0.14, y + 0.18 * math.cos(a), zc + 0.18 * math.sin(a)), 0.013, "Dark", 6, caps=True, smooth=False)
    for s in (-1, 1):
        part.box((xv, y + s * 0.17, (top + zc - 0.20) / 2), (0.18, 0.08, zc - 0.20 - top), "Metal")
        part.box((xv, y + s * 0.22, top + 0.010), (0.22, 0.16, 0.020), "Metal")
    # a descarga: sobe tangente à voluta e vira para `out`
    o, rd = Vector((out[0], out[1], 0)).normalized(), max(r_out, 0.05)
    side = y - 0.19 if o.y <= 0 else y + 0.19
    zo = zc + 0.62
    end = Vector((xv, side, zo)) + o * 0.36
    G.bend_pipe(part, [(xv, side, zc), (xv, side, zo), end], rd, "Metal", flanges=False, bend=2.0)
    G.joint(part, Vector((xv, side, zc + 0.36)), Vector((0, 0, 1)), rd)
    G.joint(part, end - o * 0.035, o, rd)
    # a sucção
    rs, xi = 0.07, x - 1.32
    if inlets == 1:
        part.tube((xv - 0.12, y, zc), (xi, y, zc), rs, "Metal", 28, caps=True)
        G.joint(part, Vector((xi + 0.05, y, zc)), Vector((-1, 0, 0)), rs)
        ins = [(Vector((xi, y, zc)), Vector((-1, 0, 0)))]
    else:
        pitch = max(0.20, 5.2 * r_in)
        half = pitch * (inlets - 1) / 2
        xh = xv - 0.42
        part.tube((xv - 0.12, y, zc), (xh, y, zc), rs, "Metal", 28, caps=True)
        G.joint(part, Vector((xv - 0.25, y, zc)), Vector((1, 0, 0)), rs)
        part.tube((xh, y - half - 0.12, zc), (xh, y + half + 0.12, zc), rs, "Metal", 28, caps=True)
        for s in (-1, 1):
            part.tube((xh, y + s * (half + 0.10), zc), (xh, y + s * (half + 0.125), zc), rs + 0.025, "Metal", 28, caps=True, smooth=False)
        ins = []
        for k in range(inlets):
            yy = y - half + pitch * k
            part.tube((xh, yy, zc), (xi, yy, zc), r_in, "Metal", 22, caps=True)
            part.tube((xi + 0.03, yy, zc), (xi, yy, zc), r_in * 1.6, "Metal", 22, caps=True, smooth=False)
            ins.append((Vector((xi, yy, zc)), Vector((-1, 0, 0))))
        part.box((xh, y, (top + zc - rs) / 2), (0.07, 0.10, zc - rs - top), "Metal")
    return ins, (end, o)


# --- Canhão de água e espuma -----------------------------------------------------------------------------------------------------------------------

def monitor(part, x, y, yaw, elev=28.0, foam=True, portable=False, z=None):
    """Canhão de incêndio apontado para `yaw`, inclinado `elev` graus: a base com o registro, a mesa que gira, os dois braços por onde a água sobe, o tubo e o
    bocal. Com `foam`, o bocal largo que puxa o ar e o tambor do concentrado. `portable`: sobre um tripé, com a boca da mangueira; devolve essa boca."""
    z = D if z is None else z
    red, h = "GlossRed", 0.45 if portable else 1.25            # a altura da mesa que gira

    def bolt_ring(r, zz, n, t=0.0):
        for k in range(n):
            a = TAU * (k + 0.5) / n + t
            part.tube((r * math.cos(a), r * math.sin(a), zz), (r * math.cos(a), r * math.sin(a), zz + 0.022), 0.011, "Dark", 6, caps=True, smooth=False)

    def wheel(c, axis, r):
        q = Vector(axis).to_track_quat("Z", "Y").to_matrix().to_4x4()

        def make():
            part.lathe([(r + 0.012 * math.cos(TAU * k / 8), 0.012 * math.sin(TAU * k / 8)) for k in range(9)], "Dark", 26)
            for k in range(3):
                part.box((0, 0, 0), (2 * r, 0.014, 0.012), "Metal", rotation_z=math.pi / 3 * k)
            part.tube((0, 0, -0.02), (0, 0, 0.02), 0.025, "Metal", 14, caps=True)
        part.transformed(Matrix.Translation(c) @ q, make)

    def make():
        if portable:
            for k in range(3):
                a = TAU * k / 3 + math.pi / 3
                c, s = math.cos(a), math.sin(a)
                part.tube((0.08 * c, 0.08 * s, h - 0.12), (0.74 * c, 0.74 * s, 0.05), 0.026, "Metal", 14, caps=True)
                part.tube((0.05 * c, 0.05 * s, 0.17), (0.50 * c, 0.50 * s, 0.17), 0.016, "Metal", 10, caps=True)
                part.box((0.75 * c, 0.75 * s, 0.022), (0.17, 0.10, 0.044), "Dark", rotation_z=a)
            solid_lathe(part, [(0.0, 0.10), (0.085, 0.10), (0.085, h - 0.06), (0.0, h - 0.06)], red, 28)
            part.tube((0, -0.05, 0.22), (0, -0.30, 0.22), 0.060, red, 22, caps=True)
            part.tube((0, -0.27, 0.22), (0, -0.33, 0.22), 0.082, "Metal", 22, caps=True, smooth=False)
        else:
            R.rounded(part, 0, 0, 0.42, 0.42, 0.04, -0.02, 0.16, "Concrete", bevel=0.03)
            solid_lathe(part, [(0.19, 0.16), (0.19, 0.19), (0.085, 0.19), (0.085, h - 0.06)], red, 30)
            bolt_ring(0.15, 0.19, 8)
            G.line_valve(part, Vector((0, 0, 0.58)), (0, 0, 1), 0.085, up=(-1, 0, 0))
        # a mesa que gira, com o volante de direção
        solid_lathe(part, [(0.0, h - 0.07), (0.15, h - 0.07), (0.15, h - 0.035), (0.13, h - 0.035), (0.13, h + 0.035), (0.15, h + 0.035), (0.15, h + 0.07), (0.0, h + 0.07)], "Metal", 32)
        bolt_ring(0.135, h + 0.07, 8)
        part.box((0.0, 0.17, h), (0.12, 0.10, 0.09), red)
        part.tube((0.0, 0.20, h), (0.0, 0.31, h), 0.014, "Metal", 12, caps=True)
        wheel((0.0, 0.31, h), (0, 1, 0), 0.10)
        # os dois braços: a água se divide no cubo de baixo e se junta no de cima
        z0, z1 = h + 0.15, h + 0.62
        solid_lathe(part, [(0.075, h + 0.06), (0.075, z0)], red, 26)
        part.tube((0, -0.24, z0), (0, 0.24, z0), 0.085, red, 28, caps=True)
        part.tube((0, -0.24, z1), (0, 0.24, z1), 0.080, red, 28, caps=True)
        for s in (-1, 1):
            G.bend_pipe(part, [(0, s * 0.18, z0), (-0.05, s * 0.18, z0), (-0.27, s * 0.18, z0 + 0.10), (-0.27, s * 0.18, z1 - 0.10), (-0.05, s * 0.18, z1), (0, s * 0.18, z1)], 0.055, red, flanges=False, bend=1.7)
            for zz, r in ((z0, 0.085), (z1, 0.080)):
                part.tube((0, s * 0.24, zz), (0, s * 0.265, zz), r + 0.02, "Metal", 26, caps=True, smooth=False)
        # o tubo, inclinado, com o anel que endireita o jato
        e = math.radians(elev)
        m = Matrix.Translation((0, 0, z1)) @ Matrix.Rotation(math.pi / 2 - e, 4, "Y")

        def barrel():
            solid_lathe(part, [(0.075, 0.03), (0.075, 0.14), (0.10, 0.14), (0.10, 0.17), (0.075, 0.17), (0.072, 0.20), (0.058, 0.95), (0.075, 0.95), (0.075, 1.00)], red, 30)
            if foam:                            # o bocal de espuma: largo, com as janelas por onde o ar entra
                solid_lathe(part, [(0.0, 0.985), (0.078, 0.985), (0.118, 1.06), (0.118, 1.62), (0.135, 1.66), (0.135, 1.70), (0.115, 1.70)], "GlossWhite", 32)
                part.lathe([(0.115, 1.70), (0.105, 1.30), (0.0, 1.30)], "Dark", 32)
                solid_lathe(part, [(0.119, 1.56), (0.123, 1.56), (0.123, 1.61), (0.119, 1.61)], "Accent", 32)
                for k in range(6):
                    a = TAU * k / 6
                    part.box((0.112 * math.cos(a), 0.112 * math.sin(a), 1.17), (0.018, 0.055, 0.15), "Dark", rotation_z=a)
            else:                               # o bocal de água: fino, com o anel que abre o jato em leque
                solid_lathe(part, [(0.0, 0.985), (0.078, 0.985), (0.088, 1.01), (0.088, 1.16), (0.070, 1.18), (0.092, 1.26), (0.078, 1.26)], "Metal", 32)
                part.lathe([(0.078, 1.26), (0.050, 1.16), (0.0, 1.16)], "Dark", 32)
                solid_lathe(part, [(0.089, 1.06), (0.095, 1.06), (0.095, 1.12), (0.089, 1.12)], "Accent", 32)
        part.transformed(m, barrel)
        d = Vector((math.cos(e), 0, math.sin(e)))
        top = Vector((0, 0, z1))
        for s in (-1, 1):                       # os punhos de quem aponta, atrás
            a = top + Vector((0, s * 0.045, 0)) - d * 0.02
            b = top - d * 0.62 + Vector((0, s * 0.085, 0))
            part.tube(a, b, 0.013, "Metal", 12, caps=True)
            part.tube(b + (a - b).normalized() * 0.16, b - (a - b).normalized() * 0.01, 0.020, "Dark", 14, caps=True)
        # o fuso que inclina o tubo, com o volante
        p, q = Vector((0.12, 0, h + 0.10)), top + d * 0.40 - Vector((-d.z, 0, d.x)) * 0.07
        u = (q - p).normalized()
        part.box((0.12, 0, h + 0.09), (0.06, 0.05, 0.09), "Metal")
        part.tube(p, q, 0.016, "GlossSilver", 14, caps=True)
        part.tube(p + u * 0.10, p + u * 0.26, 0.030, "Metal", 16, caps=True)
        part.tube(p + u * 0.18, p + u * 0.18 + Vector((0, -0.17, 0)), 0.011, "Metal", 10, caps=True)
        wheel(p + u * 0.18 + Vector((0, -0.17, 0)), (0, 1, 0), 0.075)
        if foam and not portable:               # o tambor do concentrado e a mangueirinha que o puxa para a linha
            bx, by = -0.30, 0.78
            solid_lathe(part, [(0.0, 0.0), (0.285, 0.0), (0.29, 0.02), (0.29, 0.29), (0.30, 0.30), (0.29, 0.31), (0.29, 0.58), (0.30, 0.59), (0.29, 0.60), (0.29, 0.87), (0.285, 0.89), (0.27, 0.89), (0.27, 0.87), (0.0, 0.87)], "GlossBlue", 36, (bx, by))
            for u_, r_ in ((0.17, 0.035), (-0.17, 0.022)):
                part.tube((bx + u_, by, 0.865), (bx + u_, by, 0.895), r_, "Metal", 16, caps=True)
            part.lathe([(0.293, 0.36), (0.293, 0.53)], "GlossWhite", 60, theta0=math.radians(150), theta1=math.radians(250), offset=(bx, by))
            c = [Vector((bx + 0.17, by, 0.89)), Vector((bx + 0.17, by, 1.22)), Vector((0.0, 0.42, 1.10)), Vector((0.0, 0.06, 0.98))]
            part.sweep(bezier(*c, 20), [0.017] * 21, "Dark", sides=12, cap=True)
            part.tube((0.0, 0.06, 0.98), (0.0, 0.13, 1.003), 0.030, "Metal", 16, caps=True)
        if not portable:                        # a placa, que diz o que é
            part.box((-0.10, -0.20, 0.93), (0.018, 0.34, 0.13), "GlossWhite")
            part.box((-0.05, -0.08, 0.93), (0.11, 0.05, 0.03), "Metal")
            R.sign(part, "ESPUMA" if foam else "ÁGUA", -0.110, -0.20, 0.93, 0.075, red, facing="-X", depth=0.012)
    m = Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(yaw), 4, "Z")
    part.transformed(m, make)
    return m @ Vector((0, -0.33, 0.22)), (m.to_3x3() @ Vector((0, -1, 0)))
