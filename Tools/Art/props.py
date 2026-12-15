"""Objetos que dão vida às construções, para os geradores que rodam dentro do Blender: telas acesas, consoles,
cadeiras, mesas, letreiros, bandeiras, bancos, postes e jardim.

Cada função desenha em volta da origem local, com o piso em z = 0, e é posta no lugar por `put`. Nos móveis,
quem usa fica em +X e olha para −X.
"""

import math
import random

import bpy
from mathutils import Matrix, Vector


def put(part, x, y, z, yaw, build):
    """Desenha `build()` em volta da origem e leva para (x, y, z), com giro `yaw` em graus."""
    part.transformed(Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(yaw), 4, "Z"), build)


def span(part, x0, x1, y0, y1, z0, z1, slot, panel=0.0):
    part.box(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)), slot, panel=panel)


def rounded(part, cx, cy, hx, hy, r, z0, z1, slot, bevel=0.0, seg=5):
    """Caixa de cantos verticais redondos, com a borda de cima chanfrada."""
    def outline(inset):
        rr = max(r - inset, 0.001)
        pts = []
        for k, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
            for j in range(seg + 1):
                a = math.pi / 2 * (k + j / seg)
                pts.append((cx + sx * (hx - r) + rr * math.cos(a), cy + sy * (hy - r) + rr * math.sin(a)))
        return pts
    levels = [(z0, 0.0), (z1 - bevel, 0.0)] + ([(z1, bevel)] if bevel else [])
    rows = [[(px, py, z) for px, py in outline(i) + outline(i)[:1]] for z, i in levels]
    part.grid(rows, slot)
    part.quad([(px, py, levels[-1][0]) for px, py in outline(levels[-1][1])], slot, normal=(0, 0, 1))
    part.quad([(px, py, z0) for px, py in outline(0.0)], slot, normal=(0, 0, -1))


# --- Telas -------------------------------------------------------------------------------------------------------------

LAND = (
    ((-165, 65), (-155, 71), (-125, 70), (-95, 72), (-80, 63), (-65, 60), (-55, 50), (-70, 43), (-80, 30), (-82, 25), (-97, 26), (-97, 18), (-88, 15), (-83, 9),
     (-95, 15), (-106, 22), (-117, 32), (-124, 42), (-130, 55), (-150, 60)),
    ((-80, 8), (-72, 12), (-60, 8), (-50, 0), (-35, -7), (-39, -17), (-48, -27), (-58, -38), (-66, -50), (-69, -55), (-75, -48), (-71, -30), (-71, -18), (-81, -5)),
    ((-17, 15), (-16, 28), (-6, 35), (10, 37), (32, 31), (43, 12), (51, 11), (40, -5), (40, -16), (32, -28), (20, -35), (13, -20), (9, 0), (5, 5), (-8, 5)),
    ((-9, 37), (-9, 43), (0, 49), (8, 54), (6, 60), (15, 69), (30, 71), (60, 69), (80, 73), (105, 77), (140, 73), (175, 68), (170, 60), (155, 58), (140, 53),
     (135, 44), (127, 38), (121, 30), (110, 20), (107, 11), (100, 14), (103, 2), (97, 17), (88, 22), (80, 14), (77, 8), (72, 20), (60, 25), (57, 17), (45, 13),
     (35, 30), (36, 37), (27, 38), (20, 38), (14, 41), (3, 43)),
    ((114, -22), (122, -17), (131, -12), (137, -12), (142, -11), (146, -19), (153, -27), (150, -37), (140, -38), (131, -32), (115, -34)),
    ((-55, 60), (-45, 60), (-22, 70), (-20, 80), (-50, 82), (-68, 76)),
    ((-6, 50), (1, 51), (-2, 58), (-6, 58)), ((130, 31), (141, 36), (145, 44), (140, 42), (135, 35)), ((95, 5), (106, -6), (115, -8), (105, -7), (97, 1)),
    ((109, 1), (117, 7), (118, -3), (111, -3)), ((131, -1), (150, -10), (142, -9)), ((43, -13), (50, -15), (47, -25), (44, -22)), ((166, -46), (174, -41), (178, -38), (172, -44)),
)


def on_land(lon, lat):
    for poly in LAND:
        inside = False
        for (xa, ya), (xb, yb) in zip(poly, poly[1:] + poly[:1]):
            if (ya > lat) != (yb > lat) and lon < (xb - xa) * (lat - ya) / (yb - ya) + xa:
                inside = not inside
        if inside:
            return True
    return False


def flat(x=0.0, z0=0.0):
    """Tela plana no plano YZ, olhando para +X. `u` cresce para −Y, que é a direita de quem olha de +X (o mundo da
    Unreal é de mão esquerda), e `v`, para cima."""
    return lambda u, v, off=0.0: Vector((x + off, -u, z0 + v))


def line(part, f, pts, width, slot, off=0.004):
    """Traço sobre a tela, por trechos retos."""
    for (ua, va), (ub, vb) in zip(pts, pts[1:]):
        du, dv = ub - ua, vb - va
        n = math.hypot(du, dv)
        if n < 1e-6:
            continue
        pu, pv = -dv / n * width / 2, du / n * width / 2
        tile(part, f, ((ua + pu, va + pv), (ub + pu, vb + pv), (ub - pu, vb - pv), (ua - pu, va - pv)), slot, off)


def tile(part, f, corners, slot, off=0.004):
    q = [f(u, v, off) for u, v in corners]
    c = sum(u for u, _ in corners) / 4, sum(v for _, v in corners) / 4
    part.quad(q, slot, normal=f(*c, off + 0.1) - f(*c, off))


def rect(part, f, u0, u1, v0, v1, slot, off=0.004):
    tile(part, f, ((u0, v0), (u1, v0), (u1, v1), (u0, v1)), slot, off)


def screen(part, f, u0, u1, v0, v1, kind, rng, w=None, segs=1):
    """Uma tela acesa com conteúdo feito de geometria. `f(u, v, off)` leva a tela para o espaço (plana ou curva).
    Tipos: map (mapa-múndi com a trajetória), ascent (altitude no tempo), orbit, bars, text e launch."""
    for k in range(segs):
        rect(part, f, u0 + (u1 - u0) * k / segs, u0 + (u1 - u0) * (k + 1) / segs, v0, v1, "Screen", 0.0)
    W, H = u1 - u0, v1 - v0
    w = w or H * 0.012
    U, V = (lambda t: u0 + W * t), (lambda t: v0 + H * t)
    if kind == "map":
        ny = 26 if H > 1.0 else 14
        nx = round(ny * 2.0)
        d = min(W / nx, H * 0.86 / ny) * 0.30
        for i in range(nx):
            for j in range(ny):
                lon, lat = -180 + 360 * (i + 0.5) / nx, -60 + 140 * (j + 0.5) / ny
                if on_land(lon, lat):
                    u, v = U(0.02 + 0.96 * (i + 0.5) / nx), V(0.07 + 0.86 * (j + 0.5) / ny)
                    rect(part, f, u - d, u + d, v - d, v + d, "ScreenLine")
        for shift, slot in ((-0.16, "ScreenLine"), (0.0, "ScreenWarm")):
            pts = [(t, 0.43 + 0.27 * math.sin(2 * math.pi * (t + shift))) for t in (0.02 + 0.96 * k / 48 for k in range(49))]
            line(part, f, [(U(a), V(b)) for a, b in pts], w * 1.2, slot, 0.008)
        mu, mv = U(0.62), V(0.43 + 0.27 * math.sin(2 * math.pi * 0.62))
        s = H * 0.035
        line(part, f, [(mu - s, mv), (mu, mv + s), (mu + s, mv), (mu, mv - s), (mu - s, mv)], w, "ScreenWarm", 0.010)
    elif kind in ("ascent", "bars"):
        for k in range(1, 5):
            line(part, f, [(U(0.08), V(0.1 + 0.17 * k)), (U(0.95), V(0.1 + 0.17 * k))], w * 0.35, "ScreenLine")
        line(part, f, [(U(0.08), V(0.92)), (U(0.08), V(0.1)), (U(0.95), V(0.1))], w * 0.8, "ScreenLine")
        if kind == "ascent":
            curve = [(0.08 + 0.85 * t, 0.1 + 0.75 * t ** 1.7 * (1.45 - 0.45 * t)) for t in (k / 24 for k in range(25))]
            line(part, f, [(U(a), V(b)) for a, b in curve], w * 0.8, "ScreenLine", 0.006)
            line(part, f, [(U(a), V(b)) for a, b in curve[:15]], w * 1.6, "ScreenWarm", 0.008)
        else:
            for k in range(9):
                h = rng.uniform(0.15, 0.75)
                rect(part, f, U(0.12 + k * 0.092), U(0.12 + k * 0.092 + 0.055), V(0.11), V(0.11 + h), "ScreenWarm" if h > 0.62 else "ScreenLine")
    elif kind == "orbit":
        cu, cv, r = U(0.5), V(0.5), H * 0.22
        ring = [(cu + r * math.cos(a), cv + r * math.sin(a)) for a in (2 * math.pi * k / 32 for k in range(33))]
        line(part, f, ring, w, "ScreenLine")
        for t in (-0.5, 0.0, 0.5):
            line(part, f, [(cu - r * math.sqrt(1 - t * t), cv + r * t), (cu + r * math.sqrt(1 - t * t), cv + r * t)], w * 0.5, "ScreenLine")
        for rx, ry, tilt, slot in ((1.55, 1.30, 0.4, "ScreenWarm"), (1.95, 1.85, -0.2, "ScreenLine")):
            pts = []
            for k in range(41):
                a = 2 * math.pi * k / 40
                ex, ey = r * rx * math.cos(a), r * ry * math.sin(a)
                pts.append((cu + ex * math.cos(tilt) - ey * math.sin(tilt), cv + ex * math.sin(tilt) + ey * math.cos(tilt)))
            line(part, f, pts, w * 0.8, slot, 0.006)
        s = w * 3
        rect(part, f, pts[5][0] - s, pts[5][0] + s, pts[5][1] - s, pts[5][1] + s, "ScreenWarm", 0.009)
    elif kind == "text":
        rows = 9
        for k in range(rows):
            v = 0.9 - 0.84 * k / rows
            t = 0.06
            while t < 0.85:
                n = rng.uniform(0.05, 0.22)
                if rng.random() < 0.8:
                    rect(part, f, U(t), U(min(t + n, 0.94)), V(v - 0.028), V(v + 0.022), "ScreenWarm" if rng.random() < 0.15 else "ScreenLine")
                t += n + 0.035
    elif kind == "launch":                          # o foguete na plataforma, visto pela câmera
        line(part, f, [(U(0.05), V(0.16)), (U(0.95), V(0.16))], w, "ScreenLine")
        cu = U(0.45)
        b = H * 0.028
        rect(part, f, cu - b, cu + b, V(0.2), V(0.72), "ScreenLine")
        tile(part, f, ((cu - b, V(0.72)), (cu + b, V(0.72)), (cu + b * 0.1, V(0.84)), (cu - b * 0.1, V(0.84))), "ScreenLine")
        for k in range(8):                          # torre
            a, c = V(0.18 + 0.08 * k), V(0.26 + 0.08 * k)
            line(part, f, [(cu + b * 3, a), (cu + b * 5, c), (cu + b * 5, a), (cu + b * 3, c), (cu + b * 3, a)], w * 0.5, "ScreenLine")
        for k in range(3):
            rect(part, f, U(0.70), U(0.70 + (0.22, 0.16, 0.19)[k]), V(0.78 - k * 0.1), V(0.82 - k * 0.1), "ScreenWarm" if k == 0 else "ScreenLine")


KINDS = ("ascent", "orbit", "bars", "text", "map", "text", "ascent", "bars")


def monitor(part, w, h, kind, rng, stand=0.12):
    """Monitor fino sobre um pé, com a tela para +X. O pé fica na origem."""
    part.lathe([(0.0, 0.0), (0.11, 0.0), (0.11, 0.012), (0.0, 0.014)], "Dark", 20)
    part.box((-0.015, 0.0, stand / 2 + 0.03), (0.025, 0.045, stand + 0.06), "Dark")
    z0 = stand
    rounded_panel(part, -0.012, 0.014, w, z0, h, "Dark")
    screen(part, flat(0.0150, z0), -w / 2 + 0.014, w / 2 - 0.014, 0.018, h - 0.014, kind, rng)


def rounded_panel(part, x0, x1, w, z0, h, slot):
    span(part, x0, x1, -w / 2, w / 2, z0, z0 + h, slot)
    span(part, x0 - 0.02, x0, -w * 0.3, w * 0.3, z0 + h * 0.2, z0 + h * 0.8, slot)


# --- Móveis -----------------------------------------------------------------------------------------------------------------

def chair(part, slot="Dark", turn=0.0):
    """Cadeira de escritório: base de cinco pés com rodízios, pistão, assento, encosto curvo e braços."""
    def build():
        for k in range(5):
            a = 2 * math.pi * k / 5
            c, s = math.cos(a), math.sin(a)
            part.beam((0, 0, 0.10), (0.30 * c, 0.30 * s, 0.075), 0.045, "Metal", height=0.03)
            part.tube((0.30 * c - 0.02 * s, 0.30 * s + 0.02 * c, 0.03), (0.30 * c + 0.02 * s, 0.30 * s - 0.02 * c, 0.03), 0.03, "Dark", 10, caps=True)
        part.tube((0, 0, 0.09), (0, 0, 0.44), 0.028, "Metal", 12)
        rounded(part, 0.0, 0.0, 0.25, 0.25, 0.08, 0.43, 0.51, slot, bevel=0.025)
        part.beam((0.22, 0, 0.45), (0.30, 0, 0.62), 0.06, "Dark", height=0.02)
        rows = []               # o encosto: uma casca fechada e curva, mais fina nas bordas
        for j in range(10):
            t = j / 9
            edge = math.sin(math.pi * min(1.0, 0.12 + t * 0.94) if t > 0.5 else math.pi * max(0.12, t) if t < 0.12 else math.pi / 2)
            wid = 0.23 * (0.80 + 0.20 * min(1.0, edge * 1.6)) * (1.0 - 0.12 * t)
            loop = []
            for k in range(20):
                a = 2 * math.pi * k / 20
                y = wid * math.copysign(abs(math.cos(a)) ** 0.6, math.cos(a))
                loop.append((0.285 + 0.05 * t - 0.07 * (y / 0.23) ** 2 + 0.022 * math.sin(a), y, 0.56 + 0.58 * t))
            rows.append(loop + loop[:1])
        part.grid(rows, slot)
        part.quad(rows[-1][:-1], slot, normal=(0, 0, 1))
        part.quad(rows[0][:-1], slot, normal=(0, 0, -1))
        for s in (-1, 1):
            part.beam((0.10, s * 0.27, 0.48), (0.10, s * 0.28, 0.68), 0.03, "Dark")
            part.box((0.04, s * 0.28, 0.69), (0.26, 0.06, 0.03), "Dark")
    part.transformed(Matrix.Rotation(math.radians(turn), 4, "Z"), build)


def mug(part, x, y, z, slot="Body"):
    part.lathe([(0.0, z), (0.036, z), (0.040, z + 0.09), (0.034, z + 0.09), (0.032, z + 0.02), (0.0, z + 0.02)], slot, 14, offset=(x, y))
    part.box((x, y + 0.052, z + 0.048), (0.012, 0.026, 0.05), slot)


def console(part, rng, modern=False, w=1.70):
    """Posto de controle: mesa, três monitores, teclado, telefone, caneca e a cadeira. No clássico, um gabinete
    inclinado com botões; no moderno, um tampo fino com a frente iluminada."""
    if modern:
        rounded(part, -0.02, 0.0, 0.40, w / 2, 0.10, 0.70, 0.745, "Body", bevel=0.012)
        span(part, -0.36, -0.30, -w / 2 + 0.06, w / 2 - 0.06, 0.02, 0.70, "Livery2")
        span(part, -0.365, -0.360, -w / 2 + 0.10, w / 2 - 0.10, 0.60, 0.63, "LightPanel")
        for s in (-1, 1):
            part.beam((0.22, s * (w / 2 - 0.18), 0.0), (0.02, s * (w / 2 - 0.18), 0.70), 0.05, "Metal", height=0.08)
    else:
        for s in (-1, 1):
            span(part, -0.42, 0.30, s * (w / 2 - 0.03), s * w / 2, 0.0, 0.74, "Livery2")
        span(part, -0.42, -0.10, -w / 2, w / 2, 0.02, 0.72, "Body")
        span(part, -0.42, 0.38, -w / 2, w / 2, 0.72, 0.76, "Body")
        part.quad([(-0.14, -w / 2 + 0.05, 0.765), (-0.14, w / 2 - 0.05, 0.765), (-0.34, w / 2 - 0.05, 0.86), (-0.34, -w / 2 + 0.05, 0.86)], "Dark", normal=(1, 0, 1))
        for k in range(14):
            for j in range(2):
                y = -w / 2 + 0.16 + k * (w - 0.32) / 13
                part.box((-0.19 - j * 0.07, y, 0.800 + j * 0.033), (0.026, 0.03, 0.018), rng.choice(("ScreenWarm", "ScreenLine", "Body", "Body", "Accent")))
    zt = 0.745 if modern else 0.76
    sizes = ((0.56, 0.34),) * 3
    for k, (mw, mh) in enumerate(sizes):
        yaw = (-22, 0, 22)[k] * -1
        x = -0.20 if k == 1 else -0.12
        z = zt if modern else zt + 0.09
        put(part, x - (0 if modern else 0.12), (k - 1) * 0.56, z, yaw, lambda: monitor(part, mw, mh, rng.choice(KINDS[:4] if k != 1 else KINDS), rng))
    kx = 0.16
    part.box((kx, -0.02, zt + 0.010), (0.14, 0.44, 0.018), "Dark")
    for j in range(4):
        part.box((kx - 0.048 + j * 0.032, -0.02, zt + 0.021), (0.024, 0.41, 0.006), "Livery2")
    part.lathe([(0.0, zt + 0.03), (0.02, zt + 0.028), (0.032, zt + 0.0)][::-1], "Dark", 12, offset=(kx, 0.30))
    if rng.random() < 0.6:
        mug(part, 0.20, rng.choice((-0.45, 0.55)), zt, rng.choice(("Body", "Livery", "Accent")))
    if rng.random() < 0.5:
        part.box((0.18, -0.62, zt + 0.006), (0.21, 0.297, 0.010), "Body", rotation_z=rng.uniform(-0.4, 0.4))
    part.box((-0.02, 0.72, zt + 0.02), (0.16, 0.13, 0.04), "Dark")
    part.beam((-0.07, 0.66, zt + 0.055), (-0.07, 0.78, zt + 0.055), 0.04, "Dark")
    put(part, 0.72 + rng.uniform(-0.05, 0.12), rng.uniform(-0.12, 0.12), 0.0, rng.uniform(-28, 28), lambda: chair(part, "Livery" if modern else "Dark"))


def folding_table(part, w, d=0.75):
    span(part, -d / 2, d / 2, -w / 2, w / 2, 0.71, 0.74, "Body")
    for s in (-1, 1):
        for e in (-1, 1):
            part.tube((e * (d / 2 - 0.06), s * (w / 2 - 0.15), 0.0), (e * (d / 2 - 0.16), s * (w / 2 - 0.15), 0.71), 0.014, "Metal", 8)
        part.tube((-(d / 2 - 0.09), s * (w / 2 - 0.15), 0.25), (d / 2 - 0.09, s * (w / 2 - 0.15), 0.25), 0.011, "Metal", 8)


def folding_chair(part, slot="Livery"):
    for s in (-1, 1):
        part.tube((-0.22, s * 0.21, 0.0), (0.16, s * 0.21, 0.84), 0.012, "Metal", 8)
        part.tube((0.24, s * 0.19, 0.0), (-0.16, s * 0.19, 0.46), 0.012, "Metal", 8)
    part.box((0.0, 0.0, 0.45), (0.38, 0.40, 0.025), slot)
    part.beam((0.10, 0.0, 0.70), (0.16, 0.0, 0.84), 0.40, slot, height=0.02, up=(1, 0, 0))


def whiteboard(part, rng, w=2.2, h=1.2):
    """Quadro branco, com uma curva de subida e anotações à mão, virado para +X."""
    f = flat(0.0, 0.0)
    span(part, -0.03, 0.0, -w / 2, w / 2, 0.0, h, "Body")
    for y in (-w / 2, w / 2):
        span(part, -0.035, 0.012, y - 0.02, y + 0.02, -0.02, h + 0.02, "Metal")
    for z in (0.0, h):
        span(part, -0.035, 0.012, -w / 2, w / 2, z - 0.02, z + 0.02, "Metal")
    span(part, 0.0, 0.07, -w * 0.3, w * 0.3, -0.04, -0.02, "Metal")
    line(part, f, [(-w * 0.42, h * 0.85), (-w * 0.42, h * 0.15), (w * 0.08, h * 0.15)], 0.012, "Dark")
    line(part, f, [(-w * 0.42 + w * 0.48 * t, h * (0.15 + 0.62 * t ** 0.5)) for t in (k / 14 for k in range(15))], 0.016, "Livery")
    for k in range(6):
        y, pts = h * (0.82 - k * 0.11), []
        for j in range(rng.randint(8, 16)):
            pts.append((w * 0.14 + j * 0.035, y + rng.uniform(-0.018, 0.018)))
        line(part, f, pts, 0.008, "Accent" if k in (0, 4) else "Dark")


# --- Letreiro, bandeira e rua -----------------------------------------------------------------------------------------------

def letters(part, text, m, size, depth, slot):
    """Letreiro em relevo, com a fonte do Blender. `m` leva o plano XY do texto (centrado) para o lugar."""
    curve = bpy.data.curves.new("letreiro", "FONT")
    curve.body, curve.size, curve.extrude, curve.resolution_u = text, size, depth / 2, 3
    curve.align_x, curve.align_y = "CENTER", "CENTER"
    obj = bpy.data.objects.new("letreiro", curve)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.update()
    mesh = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    verts = [part.bm.verts.new(m @ v.co) for v in mesh.vertices]
    mi = part.slot(slot)
    for p in mesh.polygons:
        f = part.bm.faces.new([verts[i] for i in p.vertices])
        part._finish(f, mi, False)
    bpy.data.objects.remove(obj)
    bpy.data.curves.remove(curve)


def sign(part, text, x, y, z, size, slot, facing="+X", depth=0.12):
    """Letreiro numa parede. A malha é espelhada em Y na exportação, então o texto já nasce espelhado."""
    cols = {"+X": ((0, -1, 0), (0, 0, 1), (1, 0, 0)), "-Y": ((-1, 0, 0), (0, 0, 1), (0, -1, 0)), "+Y": ((1, 0, 0), (0, 0, 1), (0, 1, 0)), "-X": ((0, 1, 0), (0, 0, 1), (-1, 0, 0))}[facing]
    rot = Matrix([Vector(c) for c in cols]).transposed().to_4x4()
    n0 = len(part.bm.faces)
    letters(part, text, Matrix.Translation((x, y, z)) @ rot, size, depth, slot)
    part.bm.faces.ensure_lookup_table()
    if rot.determinant() < 0:
        for f in part.bm.faces[n0:]:
            f.normal_flip()


def flag(part, h, slot, phase=0.0):
    """Mastro com uma bandeira ao vento, na direção de +Y."""
    part.lathe([(0.35, 0.0), (0.35, 0.18), (0.0, 0.18)], "Concrete", 24, smooth=False)
    part.lathe([(0.075, 0.18), (0.04, h)], "Metal", 14)
    part.lathe([(0.0, h - 0.02), (0.09, h + 0.06), (0.0, h + 0.15)], "Accent", 14)
    w, t = h * 0.22, h * 0.14
    rows = []
    for j in range(7):
        row = []
        for k in range(17):
            u = k / 16
            row.append((0.22 * u * math.sin(7.0 * u + phase - j * 0.18), 0.06 + w * u, h - 0.15 - t * j / 6 - 0.12 * u * u))
        rows.append(row)
    for j in range(6):
        s = "Body" if j in (2, 3) else slot
        part.grid(rows[j:j + 2], s)
        part.grid([[(x - 0.006, y, z) for x, y, z in reversed(r)] for r in rows[j:j + 2]], s)


def bench(part, w=1.8):
    for s in (-1, 1):
        rounded(part, 0.0, s * (w / 2 - 0.25), 0.21, 0.07, 0.03, 0.0, 0.40, "Concrete")
    for k in range(5):
        part.box((-0.18 + k * 0.09, 0.0, 0.43), (0.07, w, 0.04), "Wood", panel=0.15 + 0.1 * (k % 3))


def lamp_post(part, h=5.0):
    """Poste de jardim, com a luminária em disco."""
    part.lathe([(0.14, 0.0), (0.14, 0.08), (0.06, 0.12), (0.045, h - 0.1), (0.0, h - 0.1)], "Dark", 16)
    part.lathe([(0.0, h - 0.14), (0.30, h - 0.13), (0.36, h - 0.05), (0.30, h + 0.02), (0.0, h + 0.06)], "Dark", 32)
    part.lathe([(0.27, h - 0.142), (0.0, h - 0.148)][::-1], "LightPanel", 28)


# --- Jardim -------------------------------------------------------------------------------------------------------------------

def leaf(part, c, d, w, rng, dry):
    """Uma folha: um losango dobrado na nervura."""
    d = Vector(d)
    side = d.cross(Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(0.2, 1)))).normalized() * w
    c = Vector(c)
    up = side.cross(d).normalized() * w * 0.3
    part.ribbon([(c, c), (c + d * 0.4 - side + up, c + d * 0.4 + side + up), (c + d, c + d)], "Leaf", panel=dry)


def tree(part, rng, h=6.0, crown=2.4, count=4600):
    """Árvore de jardim: tronco, galhos e a copa em tufos de folhas."""
    lean = Vector((rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), 0))
    fork = Vector((0, 0, h * 0.42)) + lean * 0.5
    part.sweep([(0, 0, -0.1), (0, 0, 0.15), tuple(fork * 0.5), tuple(fork)], [h * 0.034, h * 0.024, h * 0.019, h * 0.016], "Bark", sides=10, panel=0.3)
    tufts = []
    for k in range(7):
        a = 2 * math.pi * k / 7 + rng.uniform(-0.3, 0.3)
        r = crown * rng.uniform(0.40, 0.66) if k else 0.1
        tip = Vector((r * math.cos(a), r * math.sin(a), h * rng.uniform(0.66, 0.84) if k else h * 0.92)) + lean
        mid = fork.lerp(tip, 0.5) + Vector((0, 0, 0.12 * h * 0.3))
        part.sweep([tuple(fork), tuple(mid), tuple(tip)], [h * 0.012, h * 0.008, h * 0.003], "Bark", sides=6, panel=0.2)
        tufts.append((tip, crown * rng.uniform(0.42, 0.56)))
    for k in range(count):
        c, r = tufts[k % len(tufts)]
        v = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 0.8))).normalized()
        p = c + v * r * rng.uniform(0.30, 1.0)
        leaf(part, p, (v + Vector((0, 0, rng.uniform(-0.7, 0.3)))).normalized() * rng.uniform(0.15, 0.26), 0.058, rng, max(0.0, rng.gauss(0.10, 0.12)))


def lawn(part, x0, x1, y0, y1, z, rng, density=26.0, curb=True, hole=None):
    """Canteiro de grama com meio-fio e tufos. `hole(x, y)` tira pontos."""
    if curb:
        for y in (y0, y1):
            span(part, x0, x1, y - 0.08, y + 0.08, z - 0.05, z + 0.12, "Concrete")
        for x in (x0, x1):
            span(part, x - 0.08, x + 0.08, y0, y1, z - 0.05, z + 0.12, "Concrete")
    nx, ny = max(1, round((x1 - x0) / 0.6)), max(1, round((y1 - y0) / 0.6))
    for i in range(nx):
        for j in range(ny):
            a, b = x0 + (x1 - x0) * i / nx, x0 + (x1 - x0) * (i + 1) / nx
            c, d = y0 + (y1 - y0) * j / ny, y0 + (y1 - y0) * (j + 1) / ny
            if not (hole and hole((a + b) / 2, (c + d) / 2)):
                part.quad([(a, c, z + 0.08), (b, c, z + 0.08), (b, d, z + 0.08), (a, d, z + 0.08)], "Leaf", normal=(0, 0, 1), panel=rng.uniform(0.0, 0.12))
    for _ in range(int((x1 - x0) * (y1 - y0) * density)):
        x, y = rng.uniform(x0 + 0.15, x1 - 0.15), rng.uniform(y0 + 0.15, y1 - 0.15)
        if hole and hole(x, y):
            continue
        a, h = rng.uniform(0, math.pi), rng.uniform(0.08, 0.17)
        dx, dy = 0.016 * math.cos(a), 0.016 * math.sin(a)
        lx, ly = rng.uniform(-0.06, 0.06), rng.uniform(-0.06, 0.06)
        part.ribbon([((x - dx, y - dy, z + 0.08), (x + dx, y + dy, z + 0.08)), ((x + lx, y + ly, z + 0.08 + h), (x + lx, y + ly, z + 0.08 + h))], "Leaf", panel=rng.uniform(0.0, 0.16))


def hedge(part, x0, x1, y0, y1, z, h, rng):
    """Cerca-viva aparada: um miolo e a casca de folhas."""
    span(part, x0 + 0.05, x1 - 0.05, y0 + 0.05, y1 - 0.05, z, z + h - 0.05, "Leaf", panel=0.15)
    area = 2 * h * (x1 - x0 + y1 - y0) + (x1 - x0) * (y1 - y0)
    for _ in range(int(area * 120)):
        face = rng.choice("xyzz") if (x1 - x0) * (y1 - y0) > area * 0.2 else rng.choice("xyz")
        p = [rng.uniform(x0, x1), rng.uniform(y0, y1), rng.uniform(z, z + h)]
        n = Vector((0, 0, 1))
        if face == "x":
            s = rng.choice((0, 1)); p[0] = (x0, x1)[s]; n = Vector(((-1, 1)[s], 0, 0))
        elif face == "y":
            s = rng.choice((0, 1)); p[1] = (y0, y1)[s]; n = Vector((0, (-1, 1)[s], 0))
        else:
            p[2] = z + h
        d = (n * 0.6 + Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.3, 1)))).normalized()
        leaf(part, p, d * rng.uniform(0.07, 0.13), 0.03, rng, max(0.0, rng.gauss(0.06, 0.1)))
