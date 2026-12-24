"""Peças da plataforma de lançamento, comuns aos três níveis: o pátio com o rasgo da vala, o defletor, os bicos do dilúvio, os projetores,
as escadas em volta de tanques, as treliças e a conferência de folga das peças móveis."""

import math

import bmesh
from mathutils import Matrix, Vector
from mathutils.geometry import intersect_ray_tri
from mathutils.bvhtree import BVHTree

import artlib
import build_hangar as B
import build_teststand as T
import props as R
from lab_props import solid_lathe
from launchpad_params import DECK_Z as D

TAU = 2 * math.pi
put = R.put
span = T.span
rail = T.rail
pipe = T.pipe


# --- Pátio e vala ------------------------------------------------------------------------------------------------------------------

def deck(part, foot, rects, skirt, seed, tile=6.0):
    """Pátio em placas (os retângulos que sobram em volta da vala) e o talude 1:1 até `skirt` abaixo dele."""
    rng = B.seeded(seed)
    for ax, bx, ay, by in rects:
        nx, ny = max(1, round((bx - ax) / tile)), max(1, round((by - ay) / tile))
        for i in range(nx):
            for j in range(ny):
                xa, xb = ax + (bx - ax) * i / nx, ax + (bx - ax) * (i + 1) / nx
                ya, yb = ay + (by - ay) * j / ny, ay + (by - ay) * (j + 1) / ny
                part.quad([(xa, ya, D), (xb, ya, D), (xb, yb, D), (xa, yb, D)], "Concrete", normal=(0, 0, 1), panel=rng.random())
        for i in range(1, nx):      # juntas de dilatação
            x = ax + (bx - ax) * i / nx
            part.quad([(x - 0.02, ay, D + 0.003), (x + 0.02, ay, D + 0.003), (x + 0.02, by, D + 0.003), (x - 0.02, by, D + 0.003)], "Dark", normal=(0, 0, 1))
        for j in range(1, ny):
            y = ay + (by - ay) * j / ny
            part.quad([(ax, y - 0.02, D + 0.003), (bx, y - 0.02, D + 0.003), (bx, y + 0.02, D + 0.003), (ax, y + 0.02, D + 0.003)], "Dark", normal=(0, 0, 1))
    x0, x1, y0, y1 = foot
    zb = D - skirt
    top = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    bot = [(x0 - skirt, y0 - skirt), (x1 + skirt, y0 - skirt), (x1 + skirt, y1 + skirt), (x0 - skirt, y1 + skirt)]
    outs = ((0, -1), (1, 0), (0, 1), (-1, 0))
    for k in range(4):
        j = (k + 1) % 4
        part.quad([(*top[k], D), (*top[j], D), (*bot[j], zb), (*bot[k], zb)], "Concrete", normal=(*outs[k], 0.7))
    part.quad([(*p, zb) for p in bot], "Concrete", normal=(0, 0, -1))


def chute(part, profile, half, steel, soot=0.0):
    """Defletor e vala ao longo de +X: `profile` é [(x, z), ...]; os primeiros `steel` trechos são de aço, com as costuras e os tubos de
    água; as paredes sobem até o pátio, com as juntas das formas. `soot`: até que x o concreto está queimado."""
    for k, ((xa, za), (xb, zb)) in enumerate(zip(profile, profile[1:])):
        part.quad([(xa, -half, za), (xb, -half, zb), (xb, half, zb), (xa, half, za)], "Metal" if k < steel else "Concrete", normal=(za - zb, 0, abs(xb - xa) + 1e-6))
        for s in (-1, 1):
            q = [(xa, s * half, za), (xb, s * half, zb), (xb, s * half, D), (xa, s * half, D)]
            q = [p for i, p in enumerate(q) if (Vector(p) - Vector(q[i - 1])).length > 1e-4]
            if len(q) > 2:
                part.quad(q, "Concrete", normal=(0, -s, 0))
        if k < steel:
            d = Vector((xb - xa, 0, zb - za)).normalized()
            n = Vector((-d.z, 0, d.x)) if d.x > 1e-6 else Vector((1, 0, 0))
            if k % 4 == 3:          # costura parafusada das chapas
                c = Vector((xb, 0, zb)) + n * 0.02
                part.beam(c - Vector((0, half, 0)), c + Vector((0, half, 0)), 0.12, "Dark", height=0.04, up=n)
    bottom = lambda x: next((za + (zb - za) * (x - xa) / max(xb - xa, 1e-6) for (xa, za), (xb, zb) in zip(profile, profile[1:]) if xa <= x <= xb), D)  # noqa: E731
    x0, x1 = profile[0][0], profile[-1][0]
    if soot:
        scorch(part, bottom, [x for x, _ in profile], half, profile[steel][0], soot)
    n = int((x1 - x0) / 3.0)
    for k in range(1, n):
        x = x0 + (x1 - x0) * k / n
        zb = bottom(x)
        if D - zb > 0.6:
            for s in (-1, 1):
                part.box((x, s * (half - 0.01), (zb + D) / 2), (0.05, 0.03, D - zb), "Dark")


def scorch(part, bottom, knots, half, x0, x1):
    """A fuligem do fundo da vala, em três tons de concreto queimado, do mais escuro, junto do defletor, ao mais claro. A borda de cada tom acaba em
    pontas finas no sentido do jato, que entram no tom seguinte: de longe, vira um degradê. Uma mancha só, de borda recortada, parecia uma sombra
    quebrada. `bottom(x)` é o fundo; `knots`, onde ele muda de inclinação."""
    rng, m, w = B.seeded("fuligem"), 170, half * 0.99
    f1, f2, f3 = (rng.uniform(0, TAU) for _ in range(3))
    L = x1 - x0
    for i, (slot, front, fray) in enumerate((("SootLight", 0.80, 0.26), ("Soot", 0.56, 0.24), ("SootHeavy", 0.32, 0.20))):
        up = 0.008 + 0.004 * i
        at = lambda x, y: (x, y, bottom(x) + up)  # noqa: E731, B023
        full = x0 + L * (front - 0.27)       # antes de onde a ponta mais curta acaba, para não marcar uma linha reta
        cuts = [x0] + [x for x in knots if x0 < x < full] + [full]
        for a, b in zip(cuts, cuts[1:]):
            part.quad([at(a, -w), at(b, -w), at(b, w), at(a, w)], slot, normal=(0, 0, 1))
        for k in range(m):
            ya, yb = w * (2 * k / m - 1), w * (2 * (k + 1) / m - 1)
            c = (ya + yb) / (2 * half)          # de um lado ao outro da vala: o meio queima mais longe
            wave = 0.10 * (1 - c * c) - 0.06 + 0.030 * math.sin(3.1 * c + f1 + i) + 0.022 * math.sin(7.3 * c + f2 + 2 * i) + 0.014 * math.sin(17.0 * c + f3)
            e = max(full + 0.1, min(x1 - 0.05, x0 + L * (front + wave + fray * (rng.random() ** 1.6 - 0.45))))
            root = full + (e - full) * rng.uniform(0.15, 0.55)
            over = (yb - ya) * 0.35             # as pontas se sobrepõem um pouco, para não sobrar fresta entre elas
            part.quad([at(full - 0.02, max(-w, ya - over)), at(root, max(-w, ya - over)), at(e, ya + (yb - ya) * rng.random()), at(root, min(w, yb + over)), at(full - 0.02, min(w, yb + over))], slot, normal=(0, 0, 1))


def kerb(part, x0, x1, half, h=0.5):
    """Mureta e guarda-corpo dos dois lados da vala, com a faixa de aviso."""
    for s in (-1, 1):
        span(part, x0, x1, s * half, s * (half + 0.35), D, D + h, "Concrete")
        n = max(1, int((x1 - x0) / 1.2))
        for k in range(n):
            if k % 2 == 0:
                a, b = x0 + (x1 - x0) * k / n, x0 + (x1 - x0) * (k + 1) / n
                span(part, a, b, s * (half + 0.35), s * (half + 0.362), D + h - 0.22, D + h - 0.04, "Accent")
        rail(part, (x0 + 0.1, s * (half + 0.18), D + h), (x1 - 0.1, s * (half + 0.18), D + h), "Metal")


def bend_pipe(part, points, r, slot="Metal", flanges=True, bend=1.6):
    """Tubulação inteira num tubo só, com curvas de raio `bend` × r nas quinas, onde cabem, e um par de flanges parafusados nos trechos longos."""
    pts = [Vector(p) for p in points]
    line = [pts[0]]
    for i in range(1, len(pts) - 1):
        a, p, b = pts[i - 1], pts[i], pts[i + 1]
        u, v = (a - p).normalized(), (b - p).normalized()
        half = u.angle(v) / 2                   # metade do ângulo entre os dois trechos
        if half > math.radians(89.5):
            line.append(p)
            continue
        room = min((a - p).length * (0.92 if i == 1 else 0.48), (b - p).length * (0.92 if i == len(pts) - 2 else 0.48))
        t = min(bend * r / math.tan(half), room)
        c = p + (u + v).normalized() * (t / math.cos(half))
        p0, p1 = p + u * t - c, p + v * t - c
        n = max(3, round((math.pi - 2 * half) / math.radians(9)))
        w = math.pi - 2 * half
        line += [c + (p0 * math.sin((1 - k / n) * w) + p1 * math.sin(k / n * w)) / math.sin(w) for k in range(n + 1)]
    line.append(pts[-1])
    part.sweep(line, [r] * len(line), slot, sides=max(12, min(28, round(r * 90))), cap=True)
    if flanges:
        for a, b in zip(pts, pts[1:]):
            if (b - a).length > 3.0:
                d = (b - a).normalized()
                for p in (a + d * (bend * r + 0.30), b - d * (bend * r + 0.30)):
                    joint(part, p, d, r)


def joint(part, p, d, r):
    """Um par de flanges em volta de um cano de eixo `d`, com os parafusos."""
    q = d.to_track_quat("Z", "Y").to_matrix().to_4x4()

    def make():
        t = 0.03 + r * 0.10
        e = min(0.42 * r, 0.14)                 # a aba: a de um cano grosso não cresce com ele, ou bateria na do vizinho
        for z in (-t - 0.004, 0.004):
            part.tube((0, 0, z), (0, 0, z + t), r + e, "Metal", 28, caps=True, smooth=False)
        n = 12 if r > 0.12 else 8
        for k in range(n):
            a = TAU * k / n
            c, s = (r + e * 0.55) * math.cos(a), (r + e * 0.55) * math.sin(a)
            part.tube((c, s, -t - 0.02), (c, s, t + 0.02), max(0.006, min(0.022, r * 0.055)), "Dark", 6, caps=True, smooth=False)
    part.transformed(Matrix.Translation(p) @ q, make)


def line_valve(part, p, d, r, up=(0.0, 0.0, 1.0)):
    """Válvula de gaveta na linha: o cano, de raio `r` e eixo `d`, passa por dentro do corpo, entre dois pares de flanges; a haste e o volante sobem para `up`."""
    d, z = Vector(d).normalized(), Vector(up).normalized()
    y = z.cross(d)
    m = Matrix((d, y, z)).transposed().to_4x4()

    def make():
        for s in (-1, 1):
            joint(part, Vector((s * r * 2.1, 0, 0)), Vector((1, 0, 0)), r)
        body = [(r * 0.98, -r * 1.9), (r * 1.12, -r * 1.8), (r * 1.55, -r * 0.9), (r * 1.62, 0.0), (r * 1.55, r * 0.9), (r * 1.12, r * 1.8), (r * 0.98, r * 1.9)]
        part.transformed(Matrix.Rotation(math.radians(90), 4, "Y"), lambda: part.lathe(body, "Metal", 28))
        h = r * 1.3 + 0.02
        solid_lathe(part, [(r * 1.0, r * 0.8), (r * 1.0, h + r * 0.5), (r * 1.35, h + r * 0.5), (r * 1.35, h + r * 0.8), (r * 0.8, h + r * 0.9), (r * 0.5, h + r * 1.9), (r * 0.22 + 0.006, h + r * 1.95), (r * 0.22 + 0.006, h + r * 3.4), (0.0, h + r * 3.4)], "Metal", 24)
        w, zw = r * 1.15 + 0.05, h + r * 3.1
        t = r * 0.10 + 0.008
        part.lathe([(w + t * math.cos(TAU * k / 8), zw + t * math.sin(TAU * k / 8)) for k in range(9)], "Accent", 28)
        for k in range(2):
            part.box((0, 0, zw), (2 * w, t * 1.6, t * 1.2), "Accent", rotation_z=math.pi / 2 * k + 0.4)
    part.transformed(Matrix.Translation(p) @ m, make)


# --- Equipamentos -------------------------------------------------------------------------------------------------------------------

def nozzle(part, x, y, z, h, yaw, r=0.16):
    """Bico do dilúvio: o tubo em pé, o flange e a cabeça em leque, virada para o foguete."""
    solid_lathe(part, [(r * 2.0, z), (r * 2.0, z + 0.06), (r, z + 0.06), (r, z + h), (r * 1.25, z + h + 0.02), (r * 1.25, z + h + 0.12), (0.0, z + h + 0.12)], "Livery", 24, (x, y))
    for k in range(8):
        a = TAU * k / 8
        part.tube((x + r * 1.65 * math.cos(a), y + r * 1.65 * math.sin(a), z + 0.06), (x + r * 1.65 * math.cos(a), y + r * 1.65 * math.sin(a), z + 0.11), 0.022, "Dark", 6, caps=True, smooth=False)

    def head():
        part.box((r * 0.9, 0, 0), (r * 2.6, r * 1.5, r * 1.1), "Metal")
        for s in (-1, 1):
            part.beam((r * 1.8, s * r * 0.5, -0.02), (r * 4.2, s * r * 1.9, 0.10), 0.05, "Metal", height=0.16)
        part.quad([(r * 1.8, -r * 0.6, 0.06), (r * 1.8, r * 0.6, 0.06), (r * 4.4, r * 2.1, 0.18), (r * 4.4, -r * 2.1, 0.18)], "Metal", normal=(0, 0, 1))
        part.quad([(r * 1.8, -r * 0.6, 0.04), (r * 1.8, r * 0.6, 0.04), (r * 4.4, r * 2.1, 0.16), (r * 4.4, -r * 2.1, 0.16)], "Metal", normal=(0, 0, -1))
    put(part, x, y, z + h + 0.14, yaw, head)


def projector(part, m, w=0.62, h=0.46):
    """Projetor de LED, olhando para +X local: o corpo com aletas, a lente acesa e o suporte em U."""
    def make():
        part.box((-0.05, 0, 0), (0.10, w, h), "Dark")
        for k in range(7):
            part.box((-0.15, -w / 2 + 0.06 + k * (w - 0.12) / 6, 0), (0.10, 0.02, h * 0.9), "Dark")
        part.box((0.004, 0, 0), (0.012, w - 0.08, h - 0.08), "LightPanel")
        for s in (-1, 1):
            part.box((-0.05, s * (w / 2 + 0.018), -0.05 - h * 0.125), (0.06, 0.044, h * 0.75 + 0.11), "Metal")        # os braços, do corpo à base do suporte
        part.box((-0.05, 0, -h / 2 - 0.10), (0.06, w + 0.08, 0.03), "Metal")
    part.transformed(m, make)


def flood_mast(part, x, y, h, target=(0.0, 0.0, 20.0), rows=2, cols=4, slot="Body"):
    """Poste de projetores, com a escada e a plataforma, apontado para o foguete."""
    yaw = math.atan2(target[1] - y, target[0] - x)
    pitch = math.atan2(target[2] - D - h, math.hypot(target[0] - x, target[1] - y))
    part.box((x, y, D + 0.25), (1.8, 1.8, 0.5), "Concrete")
    solid_lathe(part, [(0.42, D + 0.5), (0.42, D + 0.56), (0.26, D + 0.56), (0.15, D + h)], slot, 20, (x, y))
    for k in range(8):
        a = TAU * k / 8
        part.tube((x + 0.35 * math.cos(a), y + 0.35 * math.sin(a), D + 0.5), (x + 0.35 * math.cos(a), y + 0.35 * math.sin(a), D + 0.66), 0.025, "Dark", 6, caps=True)
    part.box((x + 0.30 * math.cos(yaw), y + 0.30 * math.sin(yaw), D + 1.4), (0.22, 0.4, 0.7), "Metal", rotation_z=yaw)
    n = int((h - 3.0) / 0.4)
    for k in range(n):          # estribos
        z = D + 2.6 + k * 0.4
        s = 1 if k % 2 else -1
        a = yaw + math.pi / 2 * s
        part.tube((x, y, z), (x + 0.42 * math.cos(a), y + 0.42 * math.sin(a), z), 0.014, "Metal", 6, caps=True)

    def head():
        W = cols * 0.78
        for r in range(rows):
            part.box((0.12, 0, r * 0.75), (0.10, W, 0.10), "Metal")
            for c in range(cols):
                m = Matrix.Translation((0.34, (c - (cols - 1) / 2) * 0.78, r * 0.75 + 0.36)) @ Matrix.Rotation(-pitch, 4, "Y")
                projector(part, m)
                foot = m @ Vector((-0.05, 0, -0.33))            # o braço, da travessa à base do projetor
                part.beam((0.10, foot.y, r * 0.75), foot, 0.10, "Metal", height=0.05)
        for s in (-1, 1):
            part.box((0.12, s * W * 0.3, rows * 0.36), (0.08, 0.08, rows * 0.75), "Metal")
        span(part, -0.95, 0.12, -W / 2, W / 2, -0.10, -0.05, "Metal")
        rail(part, (-0.92, -W / 2, -0.05), (-0.92, W / 2, -0.05), "Metal")
    put(part, x, y, D + h - 0.5, math.degrees(yaw), head)


def lamp(part, x, y, z, r=0.28):
    """Luz de obstáculo: a base de alumínio e o globo vermelho com a grade."""
    solid_lathe(part, [(r * 0.8, z - r * 0.5), (r * 0.8, z), (0.0, z)], "Metal", 18, (x, y))
    part.lathe([(r * 0.7, z), (r * 0.72, z + r * 0.7), (r * 0.5, z + r * 1.25), (0.0, z + r * 1.45)], "Lamp", 18, offset=(x, y))
    for k in range(4):
        a = TAU * k / 4
        part.tube((x + r * 0.8 * math.cos(a), y + r * 0.8 * math.sin(a), z), (x + r * 0.5 * math.cos(a), y + r * 0.5 * math.sin(a), z + r * 1.5), 0.012, "Metal", 6)
    part.tube((x, y, z + r * 1.5 - 0.010), (x, y, z + r * 1.5 + 0.012), r * 0.5 + 0.016, "Metal", 18, caps=True)          # a tampa da grade


def camera_post(part, name, p, target=(0.0, 0.0), base=None):
    """Câmera blindada: o estojo com a janela, o para-sol, o limpador e o pedestal quando ela fica no pátio ou na mesa."""
    x, y, z = p
    yaw = math.degrees(math.atan2(target[1] - y, target[0] - x))

    def body():
        R.rounded(part, -0.06, 0, 0.30, 0.17, 0.05, -0.17, 0.17, "Body", bevel=0.03)
        span(part, 0.10, 0.34, -0.19, 0.19, 0.17, 0.19, "Dark")
        part.transformed(Matrix.Translation((0.235, 0, 0)) @ Matrix.Rotation(math.radians(90), 4, "Y"), lambda: solid_lathe(part, [(0.13, 0.0), (0.13, 0.05), (0.10, 0.05), (0.10, 0.02), (0.0, 0.02)], "Dark", 28))
        part.transformed(Matrix.Translation((0.262, 0, 0)) @ Matrix.Rotation(math.radians(90), 4, "Y"), lambda: part.lathe([(0.098, 0.0), (0.0, 0.008)], "Glass", 28))
        part.sweep([(-0.34, 0.06, -0.06), (-0.42, 0.06, -0.07), (-0.46, 0.055, -0.14), (-0.41, 0.045, -0.23), (-0.28, 0.03, -0.27), (-0.12, 0.01, -0.255), (-0.02, 0.0, -0.25)], [0.016] * 7, "Dark", sides=8)      # o cabo, até o pedestal
    put(part, x, y, z, yaw, body)
    if base is not None:
        solid_lathe(part, [(0.34, base), (0.34, base + 0.10), (0.16, base + 0.12), (0.07, base + 0.16), (0.07, z - 0.24), (0.13, z - 0.22), (0.13, z - 0.17), (0.0, z - 0.17)], "Metal", 24, (x, y))


def sphere_stairs(part, x, y, zc, r, top=1.3, a0=0.30):
    """Escada que sai do chão em volta de um tanque esférico, por fora das colunas, e chega à borda da plataforma do topo, de raio `top`. Até o
    equador ela se apoia em postes; daí para cima, em braços presos à esfera. Devolve (ângulo da chegada, último ponto do corrimão de fora)."""
    phi1 = math.acos(top / (r + 0.10))
    n1, n2 = round((zc - D) / 0.20), round((r + 0.10) * phi1 / 0.22)
    outer, inner, a, up = [], [], a0, Vector((0, 0, 1))
    for k in range(n1 + n2 + 1):
        if k <= n1:
            z, rr = D + (zc - D) * k / n1, r + 0.70
        else:
            t = (k - n1) / n2
            z, rr = zc + (r + 0.10) * math.sin(phi1 * t), (r + 0.10) * math.cos(phi1 * t) + 0.60 * (1 - t)
        c, s = math.cos(a), math.sin(a)
        if k:
            part.box((x + (rr + 0.45) * c, y + (rr + 0.45) * s, z), (0.9, 0.30, 0.04), "Metal", rotation_z=a)
        inner.append(Vector((x + rr * c, y + rr * s, z)))
        outer.append(Vector((x + (rr + 0.9) * c, y + (rr + 0.9) * s, z)))
        if k and k <= n1 and k % 6 == 0:
            for p in (inner[-1], outer[-1]):
                part.tube((p.x, p.y, D), p, 0.04, "Metal", 10)
        elif k > n1 and k % 5 == 0:
            d = inner[-1] - Vector((x, y, zc))
            part.tube(inner[-1], Vector((x, y, zc)) + d.normalized() * (r - 0.02), 0.035, "Metal", 8)
        last, a = a, a + 0.27 / (rr + 0.45)
    for line in (outer, inner):
        part.sweep([p - up * 0.05 for p in line], [0.05] * len(line), "Metal", sides=6, cap=True)
    for line in (outer, inner[:n1 + n2 // 2]):
        for dz in (0.55, 1.05):
            part.sweep([p + up * dz for p in line], [0.024] * len(line), "Accent", sides=6, cap=True)
        for p in (*line[:-3:4], line[-1]):
            part.tube(p, p + up * 1.07, 0.022, "Accent", 6, caps=True)
    return last, outer[-1]


def sphere_top(part, x, y, zc, r, R, arrival, end):
    """A plataforma do topo de uma esfera: a saia que a apoia na chapa, o piso e o guarda-corpo, aberto só na chegada da escada."""
    zt, rs = zc + r, R * 0.85
    part.lathe([(rs, zc + math.sqrt(r * r - rs * rs) - 0.04), (rs, zt + 0.03)], "Metal", 32, offset=(x, y))
    solid_lathe(part, [(R, zt + 0.02), (R, zt + 0.08), (0.0, zt + 0.08)], "Metal", 32, (x, y))
    a0, a1 = arrival + 0.10, arrival + 0.10 + TAU - 0.95 / R
    n = 28
    ring = [Vector((x + (R - 0.04) * math.cos(a0 + (a1 - a0) * k / n), y + (R - 0.04) * math.sin(a0 + (a1 - a0) * k / n), zt + 0.08)) for k in range(n + 1)]
    for dz, low in ((0.6, 0.55), (1.1, 1.05)):
        up = Vector((0, 0, dz))
        part.sweep([p + up for p in ring], [0.024] * len(ring), "Accent", sides=6, cap=True)
        part.tube(ring[0] + up, end + Vector((0, 0, low)), 0.024, "Accent", 6, caps=True)       # fecha o fim da escada
    for p in ring[::4]:
        part.tube(p, p + Vector((0, 0, 1.12)), 0.022, "Accent", 6, caps=True)


def cryo_sphere(part, x, y, r, slot="Body", legs=10, band="Livery"):
    """Esfera criogênica: as colunas tangentes com os tirantes, a escada, a plataforma do topo, as válvulas e a linha de saída."""
    zc = D + r + 3.0
    T.ball(part, (x, y, zc), r, slot, 88)
    part.lathe([(r + 0.005, zc - 0.07 * r), (r + 0.04, zc - 0.05 * r), (r + 0.04, zc + 0.05 * r), (r + 0.005, zc + 0.07 * r)], band, 88, offset=(x, y))
    for phi in (-38, 38):       # cordões de solda
        a = math.radians(phi)
        part.lathe([((r + 0.012) * math.cos(a - 0.006), zc + (r + 0.012) * math.sin(a - 0.006)), ((r + 0.012) * math.cos(a + 0.006), zc + (r + 0.012) * math.sin(a + 0.006))], slot, 88, offset=(x, y), panel=1.0)
    foot = [(x + (r + 0.05) * math.cos(TAU * k / legs + 0.2), y + (r + 0.05) * math.sin(TAU * k / legs + 0.2)) for k in range(legs)]
    for k, (px, py) in enumerate(foot):
        qx, qy = foot[(k + 1) % legs]
        solid_lathe(part, [(0.55, D), (0.55, D + 0.35), (0.30, D + 0.40), (0.22, D + 0.40), (0.22, zc), (0.30, zc), (0.0, zc + 0.35)], "Metal", 18, (px, py))
        for a, b in (((px, py), (qx, qy)), ((qx, qy), (px, py))):
            part.tube((*a, D + 0.7), (*b, zc - 1.6), 0.035, "Metal", 8)
    top = 1.9 if r > 6.0 else 1.3
    sphere_top(part, x, y, zc, r, top, *sphere_stairs(part, x, y, zc, r, top))
    zt = zc + r
    for k in range(3):          # válvulas de alívio
        a = TAU * k / 3
        valve(part, x + 0.42 * top * math.cos(a), y + 0.42 * top * math.sin(a), zt + 0.08, 0.9)
    return zc


def valve(part, x, y, z, h, r=0.09, slot="Metal"):
    """Válvula com o castelo e o volante."""
    solid_lathe(part, [(r * 1.9, z), (r * 1.9, z + 0.05), (r, z + 0.05), (r, z + h * 0.35), (r * 1.8, z + h * 0.40), (r * 1.8, z + h * 0.60), (r * 0.8, z + h * 0.66), (r * 0.45, z + h * 0.95), (0.0, z + h * 0.95)], slot, 18, (x, y))
    part.lathe([(r * 1.7, z + h * 0.92), (r * 2.1, z + h * 0.92), (r * 2.1, z + h * 0.98), (r * 1.7, z + h * 0.98), (r * 1.7, z + h * 0.92)], "Accent", 24, offset=(x, y), smooth=False)
    for k in range(2):
        part.box((x, y, z + h * 0.95), (r * 3.6, 0.025, 0.025), "Accent", rotation_z=math.pi / 2 * k + 0.4)


def tray(part, a, b, w=0.45, cables=5):
    """Leito de cabos em escada, com os cabos dentro."""
    a, b = Vector(a), Vector(b)
    d = (b - a).normalized()
    side = d.cross(Vector((0, 0, 1)))
    side = side.normalized() if side.length > 0.1 else Vector((0, 1, 0))
    n = side.cross(d).normalized()
    for s in (-1, 1):
        part.beam(a + side * s * w / 2, b + side * s * w / 2, 0.03, "Metal", height=0.12, up=n)
    L = (b - a).length
    for k in range(int(L / 0.5) + 1):
        p = a + d * min(k * 0.5, L)
        part.beam(p - side * w / 2, p + side * w / 2, 0.04, "Metal", height=0.025, up=n)
    for k in range(cables):
        o = side * (-w / 2 + w * (k + 0.5) / cables) + n * 0.045
        part.tube(a + o, b + o, 0.032 if k % 3 else 0.042, ("Dark", "Dark", "Livery", "Dark", "Accent")[k % 5], 8)


def guyed_mast(part, x, y, top, w=0.55, guys=3, reach=7.0):
    """Para-raios de treliça estaiado, com a ponta de cobre, as faixas e as luzes de obstáculo."""
    from build_support import lattice, wire          # aqui dentro: build_support carrega metade dos geradores
    part.box((x, y, D + 0.2), (1.4, 1.4, 0.4), "Concrete")
    n = round((top - 2.4) / 4.0)
    for k in range(n):
        za, zb = D + 0.4 + (top - 2.4 - D - 0.4) * k / n, D + 0.4 + (top - 2.4 - D - 0.4) * (k + 1) / n
        lattice(part, (x, y, za), (x, y, zb), w, 0.06, 5, "Accent" if k % 2 else "Body")
        part.box((x, y, zb), (w + 0.12, w + 0.12, 0.05), "Metal")
    part.tube((x, y, top - 2.4), (x, y, top - 0.02), 0.035, "Nozzle", 10, caps=True)
    part.lathe([(0.06, top - 0.10), (0.0, top)], "Nozzle", 12, offset=(x, y))
    lamp(part, x + w / 2, y + w / 2, top - 2.3, 0.14)
    for k in range(guys):
        a = TAU * k / guys + 0.5
        e = Vector((x + reach * math.cos(a), y + reach * math.sin(a), D + 0.5))
        part.box((e.x, e.y, D + 0.25), (0.9, 0.9, 0.5), "Concrete", rotation_z=a)
        for f in (0.45, 0.9):
            wire(part, (x, y, D + (top - D) * f), e, 0.3, 0.014)
    part.tube((x + w / 2 + 0.03, y, D), (x + w / 2 + 0.03, y, top - 2.4), 0.02, "Nozzle", 6)      # descida do aterramento


def rails_in_deck(part, axis, u0, u1, gauge, centre=0.0):
    """Trilhos embutidos no pátio, por onde o foguete chega do galpão: `axis` "x" ou "y"."""
    def make():
        for s in (-1, 1):
            c = centre + s * gauge / 2
            span(part, u0, u1, c - 0.30, c + 0.30, D, D + 0.012, "Dark")
            span(part, u0, u1, c - 0.05, c + 0.05, D, D + 0.045, "Metal")
            for k in range(int((u1 - u0) / 2.0)):
                for q in (-1, 1):
                    part.box((u0 + 1.0 + k * 2.0, c + q * 0.17, D + 0.025), (0.16, 0.10, 0.035), "Metal")
        for s in (-1, 1):
            c = centre + s * (gauge / 2 + 0.9)
            for k in range(int((u1 - u0) / 1.5)):
                if k % 2 == 0:
                    span(part, u0 + k * 1.5, u0 + (k + 1) * 1.5, c - 0.06, c + 0.06, D, D + 0.008, "Accent")
    if axis == "x":
        make()
    else:                       # gira 90°: x → y
        part.transformed(Matrix.Rotation(math.radians(90), 4, "Z"), make)


def ground_paint(part, x0, x1, y0, y1, slot="Accent", z=0.007):
    part.quad([(x0, y0, D + z), (x1, y0, D + z), (x1, y1, D + z), (x0, y1, D + z)], slot, normal=(0, 0, 1))


# --- Conferência ----------------------------------------------------------------------------------------------------------------------

def crossings(f, g):
    """Os pontos em que as arestas do triângulo `f` furam o triângulo `g`."""
    v = [w.co for w in g.verts]
    for e in f.edges:
        a, b = e.verts[0].co, e.verts[1].co
        p = intersect_ray_tri(*v, b - a, a, True)
        if p is not None and (p - a).length <= (b - a).length:
            yield p


def triangulated(bm):
    out = bm.copy()
    bmesh.ops.triangulate(out, faces=out.faces[:])
    out.faces.ensure_lookup_table()
    return out


def sweep_check(what, fixed, piece, pivot, axis, angles, ignore):
    """A peça móvel gira em torno de `axis` no pivô sem entrar na parte fixa; `ignore` é o raio da dobradiça, onde as duas se tocam. Conta o ponto
    exato em que as faces se cruzam: o centro de uma viga comprida pode estar longe do contato."""
    still = triangulated(fixed.bm)
    tree = BVHTree.FromBMesh(still)
    p0 = Vector(pivot)
    away = (lambda h: (h - p0).length) if axis != "Z" else (lambda h: math.hypot(h.x - p0.x, h.y - p0.y))
    base = triangulated(piece.bm)
    for deg in angles:
        moving = base.copy()
        moving.transform(Matrix.Translation(pivot) @ Matrix.Rotation(math.radians(deg), 4, axis))
        moving.faces.ensure_lookup_table()
        hits = {}
        for i, j in BVHTree.FromBMesh(moving).overlap(tree):
            f, g = moving.faces[i], still.faces[j]
            for q in (*crossings(f, g), *crossings(g, f)):
                if away(q) > ignore:
                    hits[tuple(round(c, 1) for c in q)] = fixed.slots[g.material_index]
        moving.free()
        if hits:
            raise SystemExit(f"{what}: bate a {deg}° na parte fixa, em {list(hits.items())[:8]}")
    still.free()
    base.free()
    print(f"{what}: livre de {angles[0]}° a {angles[-1]}°")


def rocket_check(what, pts, cores, clear, rest, top, keepout, side_top=None):
    """Nenhum vértice entra no foguete em pé: o casco acima do apoio, e o espaço dos bocais abaixo das garras, que seguram a borda de baixo."""
    near = 99.0
    for p in pts:
        for dy in cores:
            r = math.hypot(p.x, p.y - dy)
            z1 = top if dy == 0.0 or side_top is None else side_top
            if rest + 1e-3 < p.z < z1:
                near = min(near, r)
                if r < clear - 1e-3:
                    raise SystemExit(f"{what}: dentro do casco em ({p.x:.2f}, {p.y:.2f}, {p.z:.2f})")
            elif -1.0 < p.z <= rest - 0.45 and r < keepout:
                raise SystemExit(f"{what}: dentro dos bocais em ({p.x:.2f}, {p.y:.2f}, {p.z:.2f})")
    print(f"{what}: ponto mais perto do eixo de um núcleo a {near:.2f} m (casco {clear:.2f} m)")


def new(name):
    return artlib.Part(name)
