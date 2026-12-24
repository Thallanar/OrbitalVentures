"""Antenas da estação de rastreamento, para os geradores que rodam dentro do Blender. Cada antena são duas peças, para o código
poder apontá-la:

  - a base (`build_mount`): gira em torno do Z (azimute). O pivô fica no rolamento de azimute, e o socket Elev, no eixo de elevação;
  - o prato (`build_dish`): gira em torno do Y (elevação). O pivô fica no eixo de elevação. Com rotação zero, aponta para +X,
    na horizontal.

As medidas de cada modelo vêm de tracking_params.ANTENNAS.
"""

import math

from mathutils import Matrix, Vector

import props as R
from build_teststand import rail
from lab_props import solid_lathe

TAU = 2 * math.pi
BORE = Matrix.Rotation(math.radians(90), 4, "Y")        # leva o +Z do refletor para +X


def polar(r, a, z):
    return (r * math.cos(a), r * math.sin(a), z)


# --- Refletor ---------------------------------------------------------------------------------------------------------------------

class Reflector:
    """Um paraboloide com o vértice em z = v0 e o foco a 0,8 R dele."""

    def __init__(self, a):
        self.R, self.v0, self.f = a.radius, a.vertex, 0.8 * a.radius

    def z(self, r):
        return self.v0 + r * r / (4 * self.f)

    def depth(self, r):
        """Espessura da treliça atrás do painel: grossa no cubo, fina na borda."""
        t = r / self.R
        return self.R * (0.035 + 0.17 * (1 - t) ** 1.2)


def panels(part, rf, rings, slot="GlossWhite", back="Body"):
    """Painéis separados por frestas, em anéis; `rings` = [(r0, r1, setores)], em fração do raio."""
    g = 0.0045 * rf.R ** 0.5 + 0.002
    for q, (a, b, n) in enumerate(rings):
        ra, rb = a * rf.R + g, b * rf.R - g
        for k in range(n):
            t0, t1 = TAU * k / n, TAU * (k + 1) / n
            m = max(2, round(72 / n))
            rows, rows_back = [], []
            for i in range(4):
                r = ra + (rb - ra) * i / 3
                e = g / r
                arc = [t0 + e + (t1 - t0 - 2 * e) * j / m for j in range(m + 1)]
                rows.append([polar(r, t, rf.z(r)) for t in arc])
                rows_back.append([polar(r, t, rf.z(r) - 0.006 * rf.R ** 0.5 - 0.004) for t in arc[::-1]])
            shade = [[(((k * 7 + q * 3) % 5) / 5, 0.0)] * (m + 1)] * 4
            part.grid(rows, slot, colors=shade)
            part.grid(rows_back, back)
    R_ = rf.R
    ring = [polar(R_, TAU * k / 96, rf.z(R_) - 0.01 * R_ ** 0.5) for k in range(97)]
    part.sweep(ring, [0.010 * R_ ** 0.5 + 0.004] * 97, back, sides=8)


def mesh_panels(part, rf, pitch=0.062, slot="Metal"):
    """Tela de arame vista de perto: anéis finos de chapa expandida, que deixam o céu passar, sobre as costelas."""
    n = int(rf.R * 0.9 / pitch)
    for k in range(n):
        r0 = rf.R * 0.1 + k * pitch
        r1 = r0 + pitch * 0.56
        m = 40 if r0 < rf.R * 0.4 else 72
        arc = [TAU * j / m for j in range(m + 1)]
        part.grid([[polar(r, t, rf.z(r)) for t in arc] for r in (r0, r1)], slot)
        part.grid([[polar(r, t, rf.z(r) - 0.003) for t in arc[::-1]] for r in (r0, r1)], slot)
    ring = [polar(rf.R, TAU * k / 96, rf.z(rf.R)) for k in range(97)]
    part.sweep(ring, [0.022] * 97, "Body", sides=10)
    solid_lathe(part, [(0.0, rf.v0 - 0.02), (rf.R * 0.11, rf.v0 - 0.02), (rf.R * 0.11, rf.z(rf.R * 0.11) + 0.01), (0.0, rf.v0 + 0.02)], "Body", 40)


def truss(part, rf, ribs, hoops, t, slot="Body"):
    """Treliça de trás: costelas radiais com as diagonais e os anéis que as amarram. `t` é o diâmetro da barra."""
    rs = [rf.R * (0.16 + 0.82 * k / hoops) for k in range(hoops + 1)]
    top = lambda r: rf.z(r) - 0.012 * rf.R ** 0.5 - t  # noqa: E731
    low = lambda r: rf.z(r) - rf.depth(r) - t  # noqa: E731
    for k in range(ribs):
        a = TAU * (k + 0.5) / ribs
        for i, (ra, rb) in enumerate(zip(rs, rs[1:])):
            part.tube(polar(ra, a, top(ra)), polar(rb, a, top(rb)), t / 2, slot, 6)
            part.tube(polar(ra, a, low(ra)), polar(rb, a, low(rb)), t / 2, slot, 6)
            p, q = (low(ra), top(rb)) if i % 2 else (top(ra), low(rb))
            part.tube(polar(ra, a, p), polar(rb, a, q), t * 0.36, slot, 6)
        for r in rs[:-1]:
            part.tube(polar(r, a, top(r)), polar(r, a, low(r)), t * 0.36, slot, 6)
    for i, r in enumerate(rs):
        for h in (low, top):
            pts = [polar(r, TAU * (k + 0.5) / ribs, h(r)) for k in range(ribs + 1)]
            for a, b in zip(pts, pts[1:]):
                part.tube(a, b, t * 0.40, slot, 6)
        if 0 < i < len(rs) - 1:         # diagonais entre costelas, alternadas
            for k in range(0, ribs, 2):
                part.tube(polar(r, TAU * (k + 0.5) / ribs, low(r)), polar(rs[i + 1], TAU * (k + 1.5) / ribs, low(rs[i + 1])), t * 0.28, slot, 5)


def feed(part, rf, cassegrain, legs=4):
    """O alimentador. Cassegrain: o cone no vértice e o subrefletor no alto; senão, a corneta no foco."""
    Rr = rf.R
    zf = rf.v0 + (0.70 if cassegrain else 0.78) * Rr
    foot = 0.60 * Rr
    for k in range(legs):
        a = TAU * (k + 0.5) / legs
        p, q = Vector(polar(foot, a, rf.z(foot))), Vector(polar(0.085 * Rr, a, zf))
        if Rr > 6:                      # perna de treliça: três banzos e o zigue-zague
            side = Vector((-math.sin(a), math.cos(a), 0))
            out = Vector((math.cos(a), math.sin(a), 0))
            w = 0.017 * Rr
            ch = [(side * w, side * w * 0.5), (-side * w, -side * w * 0.5), (out * w * 1.6, out * w * 0.8)]
            for u, v in ch:
                part.tube(p + u, q + v, 0.0032 * Rr, "Body", 8)
            n = 14
            for j in range(n):
                t0, t1 = j / n, (j + 1) / n
                for (u, v), (c, d) in zip(ch, ch[1:] + ch[:1]):
                    part.tube((p + u).lerp(q + v, t0), (p + c).lerp(q + d, t1), 0.0016 * Rr, "Body", 5)
        else:
            part.tube(p, q, 0.0085 * Rr, "Body", 10)
    if cassegrain:
        rs = 0.115 * Rr
        sub = [(rs * k / 10, zf - 0.030 * Rr * (1 - (k / 10) ** 2) * 1.3) for k in range(11)]
        part.lathe(sub, "GlossWhite", 48)                                   # a face hiperbólica, virada para o prato
        solid_lathe(part, [(rs, zf), (rs * 1.03, zf + 0.012 * Rr), (rs * 0.55, zf + 0.05 * Rr), (rs * 0.5, zf + 0.10 * Rr), (0.0, zf + 0.11 * Rr)], "Body", 40)
        z0 = rf.v0
        solid_lathe(part, [(0.12 * Rr, z0 + 0.004 * Rr), (0.12 * Rr, z0 + 0.03 * Rr), (0.072 * Rr, z0 + 0.24 * Rr), (0.048 * Rr, z0 + 0.36 * Rr), (0.048 * Rr, z0 + 0.375 * Rr)], "Body", 48)
        solid_lathe(part, [(0.040 * Rr, z0 + 0.372 * Rr), (0.040 * Rr, z0 + 0.38 * Rr), (0.0, z0 + 0.38 * Rr)], "Accent", 32)
        solid_lathe(part, [(0.1005 * Rr, z0 + 0.12 * Rr), (0.0925 * Rr, z0 + 0.155 * Rr)], "Livery", 48)
    else:
        solid_lathe(part, [(0.0, zf - 0.02 * Rr), (0.055 * Rr, zf - 0.02 * Rr), (0.075 * Rr, zf + 0.03 * Rr), (0.075 * Rr, zf + 0.10 * Rr), (0.05 * Rr, zf + 0.13 * Rr), (0.0, zf + 0.13 * Rr)], "Livery", 32)
        solid_lathe(part, [(0.085 * Rr, zf + 0.02 * Rr), (0.085 * Rr, zf + 0.035 * Rr), (0.0, zf + 0.035 * Rr)], "Metal", 32)
        for k in range(3):
            a = TAU * k / 3
            part.tube(polar(0.04 * Rr, a, zf - 0.05 * Rr), polar(0.04 * Rr, a, zf - 0.02 * Rr), 0.014 * Rr, "Metal", 10, caps=True)
        a = TAU * 0.5 / legs            # o cabo desce por uma das pernas
        part.sweep([polar(0.05 * Rr, a, zf + 0.05 * Rr), polar(0.10 * Rr, a, zf + 0.02 * Rr), polar(foot * 0.6, a, (zf + rf.z(foot)) / 2 + 0.01 * Rr), polar(foot, a, rf.z(foot) + 0.02)], [0.004 * Rr + 0.004] * 4, "Dark", sides=8)


def arc_plate(part, r0, r1, a0, a1, y, t, slot, n=40, teeth=0):
    """Setor plano no plano XZ (o da elevação), com a espessura em Y; `teeth` põe dentes na borda de fora."""
    for k in range(n):
        u, v = a0 + (a1 - a0) * k / n, a0 + (a1 - a0) * (k + 1) / n
        c = [(r0 * math.sin(u), r0 * math.cos(u)), (r1 * math.sin(u), r1 * math.cos(u)), (r1 * math.sin(v), r1 * math.cos(v)), (r0 * math.sin(v), r0 * math.cos(v))]
        for s in (-1, 1):
            part.quad([(x, y + s * t / 2, z) for x, z in c], slot, normal=(0, s, 0))
        mid = (u + v) / 2
        for (p, q), w in (((c[1], c[2]), 1), ((c[0], c[3]), -1)):
            part.quad([(p[0], y - t / 2, p[1]), (q[0], y - t / 2, q[1]), (q[0], y + t / 2, q[1]), (p[0], y + t / 2, p[1])], slot, normal=(w * math.sin(mid), 0, w * math.cos(mid)))
    for k in range(teeth):
        a = a0 + (a1 - a0) * (k + 0.5) / teeth
        w = r1 * (a1 - a0) / teeth * 0.45
        part.box_matrix(Matrix.Translation((r1 * math.sin(a), y, r1 * math.cos(a))) @ Matrix.Rotation(a, 4, "Y") @ Matrix.Diagonal((w, t * 0.8, w * 1.4, 1)), "Metal")


def build_dish(part, a):
    """O conjunto que eleva, montado com a boca para +Z em volta do eixo de elevação (o Y) e deitado para +X no fim."""
    rf = Reflector(a)
    Rr, w = a.radius, a.half_width

    def body():
        if a.kind == "mesh":
            mesh_panels(part, rf)
            truss(part, rf, 16, 5, 0.032)
        elif a.kind == "radar":
            panels(part, rf, [(0.13, 0.42, 8), (0.42, 0.72, 16), (0.72, 1.0, 16)])
            truss(part, rf, 16, 5, 0.055)
        else:
            big = Rr > 12
            rings = [(0.125, 0.25, 12), (0.25, 0.38, 24), (0.38, 0.51, 24), (0.51, 0.64, 48), (0.64, 0.76, 48), (0.76, 0.88, 48), (0.88, 1.0, 48)] if big else \
                    [(0.125, 0.32, 12), (0.32, 0.50, 24), (0.50, 0.67, 24), (0.67, 0.84, 36), (0.84, 1.0, 36)]
            panels(part, rf, rings)
            truss(part, rf, 24, 8 if big else 6, 0.16 if big else 0.10)
        feed(part, rf, a.kind != "mesh")
        # o cubo e a caixa até o eixo de elevação
        zb = rf.v0 - rf.depth(0.16 * Rr) - 0.03 * Rr
        solid_lathe(part, [(0.0, zb), (0.20 * Rr, zb), (0.20 * Rr, zb + 0.03 * Rr), (0.165 * Rr, zb + 0.04 * Rr), (0.165 * Rr, rf.v0 - 0.01 * Rr), (0.0, rf.v0 - 0.01 * Rr)], "Body", 48)
        inner = w * 0.80
        if a.kind in ("dish", "deep"):
            # armação de elevação: quatro banzos do cubo ao eixo, o eixo, o arco dentado e os contrapesos
            b = 0.16 * Rr
            t = 0.030 * Rr
            for s in (-1, 1):
                for c in (-1, 1):
                    part.beam((c * b, s * b, zb), (c * t * 0.6, s * inner, 0.0), t, "Body", height=t * 1.3)
                    part.beam((c * b, s * b, zb), (c * 0.40 * Rr, s * 0.40 * Rr, rf.z(0.566 * Rr) - rf.depth(0.566 * Rr) - 0.1), t * 0.6, "Body")
                    part.beam((c * 0.02 * Rr, s * inner, 0.0), (c * 0.36 * Rr, s * inner * 0.75, rf.z(0.46 * Rr) - rf.depth(0.46 * Rr)), t * 0.6, "Body")
                part.beam((-b, s * b, zb), (b, s * b, zb), t * 0.8, "Body")
                part.beam((s * b, -b, zb), (s * b, b, zb), t * 0.8, "Body")
                solid = 0.055 * Rr
                part.tube((0, s * inner * 0.86, 0), (0, s * w * 1.02, 0), solid, "Metal", 32, caps=True)
                part.tube((0, s * inner * 0.90, 0), (0, s * inner * 1.02, 0), solid * 1.7, "Body", 32, caps=True)
            part.tube((0, -inner, 0), (0, inner, 0), 0.035 * Rr, "Body", 24)
            # arco dentado no plano do meio, por trás: engrena em todo o curso de elevação
            r1 = a.gear
            arc_plate(part, r1 * 0.90, r1, math.radians(95), math.radians(265), 0.0, 0.028 * Rr, "Body", 56, teeth=110)
            arc_plate(part, r1 * 0.965, r1 * 0.995, math.radians(95), math.radians(265), 0.0, 0.036 * Rr, "Livery", 56)
            for d in (98, 130, 160, 180, 200, 230, 262):
                u = math.radians(d)
                part.beam((0, 0, 0), (r1 * 0.9 * math.sin(u), 0, r1 * 0.9 * math.cos(u)), 0.016 * Rr, "Body", height=0.024 * Rr, up=(0, 1, 0))
            for u, c in ((math.radians(95), 1), (math.radians(265), -1)):
                part.beam((r1 * 0.95 * math.sin(u), 0, r1 * 0.95 * math.cos(u)), (c * 0.40 * Rr, 0, rf.z(0.40 * Rr) - rf.depth(0.40 * Rr)), 0.020 * Rr, "Body")
            for s in (-1, 1):           # contrapesos, um de cada lado do arco
                y = s * inner * 0.52
                part.box((0, y, -r1 * 0.66), (0.26 * Rr, 0.10 * Rr, 0.16 * Rr), "Livery2")
                for k in range(5):
                    part.box(((-0.104 + 0.052 * k) * Rr, y, -r1 * 0.66), (0.006 * Rr, 0.106 * Rr, 0.166 * Rr), "Dark")
                for c in (-1, 1):
                    part.beam((c * 0.10 * Rr, y, -r1 * 0.60), (c * 0.02 * Rr, y, 0), 0.022 * Rr, "Body")
            # cabine do receptor, atrás do cubo
            span = R.span
            span(part, -0.115 * Rr, 0.115 * Rr, -0.115 * Rr, 0.115 * Rr, zb - 0.13 * Rr, zb, "Body")
            span(part, -0.05 * Rr, 0.05 * Rr, 0.115 * Rr, 0.118 * Rr, zb - 0.12 * Rr, zb - 0.01 * Rr, "Livery")
        else:
            # compactas: a caixa de aço que abraça o cubo, e o contrapeso em duas orelhas
            part.box((0, 0, zb * 0.5), (0.26 * Rr, inner * 1.7, abs(zb) + 0.16 * Rr), "Body")
            for s in (-1, 1):
                part.tube((0, s * inner * 0.84, 0), (0, s * w * 1.02, 0), 0.07 * Rr, "Metal", 28, caps=True)
                part.beam((0, s * inner * 0.70, 0.0), (0, s * inner * 0.70, -0.36 * Rr), 0.05 * Rr, "Body", height=0.14 * Rr, up=(1, 0, 0))
                R.rounded(part, 0.0, s * inner * 0.70, 0.11 * Rr, 0.065 * Rr, 0.02 * Rr, -0.42 * Rr, -0.22 * Rr, "Livery", bevel=0.01 * Rr)
            R.rounded(part, 0.0, 0.0, 0.10 * Rr, inner * 0.45, 0.02 * Rr, -0.22 * Rr, 0.0, "Livery2", bevel=0.01 * Rr)
            if a.kind == "radar":       # a luneta de TV, alinhada com o feixe
                for s in (-1, 1):
                    x = s * 0.30 * Rr
                    part.tube((x, 0.82 * Rr, rf.z(0.87 * Rr) - 0.10 * Rr), (x, 0.82 * Rr, rf.z(0.87 * Rr) + 0.16 * Rr), 0.045 * Rr, "Livery2", 24, caps=True)
                    part.tube((x, 0.82 * Rr, rf.z(0.87 * Rr) + 0.161 * Rr), (x, 0.82 * Rr, rf.z(0.87 * Rr) + 0.163 * Rr), 0.036 * Rr, "GlossBlack", 24, caps=True)
    part.transformed(BORE, body)


# --- Bases ------------------------------------------------------------------------------------------------------------------------

def ladder(part, x, y, z0, z1, out, cage=True):
    """Escada de marinheiro encostada em (x, y), com a gaiola para o lado `out` (vetor em planta)."""
    o = Vector((*out, 0)).normalized()
    s = Vector((-o.y, o.x, 0))
    p = Vector((x, y, 0))
    for k in (-1, 1):
        part.tube(p + s * 0.22 * k + Vector((0, 0, z0)), p + s * 0.22 * k + Vector((0, 0, z1 + 1.0)), 0.022, "Accent", 8, caps=True)
    for k in range(int((z1 - z0) / 0.3) + 1):
        z = z0 + 0.15 + k * 0.3
        part.tube(p - s * 0.22 + Vector((0, 0, z)), p + s * 0.22 + Vector((0, 0, z)), 0.014, "Accent", 6)
    if cage and z1 - z0 > 3.5:
        n = int((z1 - z0 - 2.2) / 0.9) + 1
        hoop = lambda z: [p + s * 0.215 + Vector((0, 0, z))] + [p + s * 0.36 * math.cos(b) + o * (0.05 + 0.62 * math.sin(b)) + Vector((0, 0, z)) for b in (math.pi * j / 10 for j in range(11))] + [p - s * 0.215 + Vector((0, 0, z))]      # os aros nascem nos montantes  # noqa: E731
        for k in range(n + 1):
            part.sweep(hoop(z0 + 2.2 + k * (z1 + 1.0 - z0 - 2.2) / n), [0.014] * 13, "Accent", sides=6)
        for j in (2, 5, 8):
            b = math.pi * j / 10
            q = p + s * 0.36 * math.cos(b) + o * (0.05 + 0.62 * math.sin(b))
            part.tube(q + Vector((0, 0, z0 + 2.2)), q + Vector((0, 0, z1 + 1.0)), 0.011, "Accent", 6)


def motor(part, x, y, z, r, h, slot="Livery"):
    """Motor elétrico em pé, com as aletas e o redutor embaixo."""
    solid_lathe(part, [(r * 1.5, z), (r * 1.5, z + h * 0.30), (r * 1.1, z + h * 0.34), (r * 1.1, z + h * 0.40), (r, z + h * 0.42), (r, z + h * 0.90), (r * 0.8, z + h), (0.0, z + h)], slot, 24, (x, y))
    for k in range(16):
        a = TAU * k / 16
        part.box((x + r * 1.04 * math.cos(a), y + r * 1.04 * math.sin(a), z + h * 0.65), (r * 0.14, r * 0.07, h * 0.42), slot, rotation_z=a)
    part.box((x + r * 1.2, y, z + h * 0.6), (r * 0.5, r * 0.7, h * 0.2), "Dark")


def arm(part, a, s, z0):
    """Braço do garfo: uma caixa afilada, do tambor até o mancal de elevação, com a janela de inspeção."""
    Rr, H = a.radius, a.axis
    y, t = s * (a.half_width + a.arm / 2), a.arm
    h0, h1 = a.foot, a.foot * 0.50
    prof = [(-h0, z0), (h0, z0), (h1, H - 0.02 * Rr)]
    top = [(h1 * math.cos(b), H + h1 * math.sin(b)) for b in (math.pi * k / 14 for k in range(15))]
    poly = prof + top + [(-h1, H - 0.02 * Rr)]
    for q in (-1, 1):
        part.quad([(x, y + q * t / 2, z) for x, z in poly], "Body", normal=(0, q, 0))
    for (xa, za), (xb, zb) in zip(poly, poly[1:] + poly[:1]):
        mid = Vector(((xa + xb) / 2, 0, (za + zb) / 2 - (z0 + H) / 2))
        if math.hypot(xb - xa, zb - za) > 1e-5:
            n = Vector((zb - za, 0, xa - xb))
            part.quad([(xa, y - t / 2, za), (xb, y - t / 2, zb), (xb, y + t / 2, zb), (xa, y + t / 2, za)], "Body", normal=n if n.dot(mid) > 0 else -n)
    ye = y + s * t / 2
    part.tube((0, ye, H), (0, ye + s * 0.035 * Rr, H), h1 * 0.80, "Livery", 40, caps=True)
    part.tube((0, ye + s * 0.035 * Rr, H), (0, ye + s * 0.055 * Rr, H), h1 * 0.45, "Metal", 32, caps=True)
    for k in range(12):
        b = TAU * k / 12
        part.tube((h1 * 0.66 * math.cos(b), ye + s * 0.034 * Rr, H + h1 * 0.66 * math.sin(b)), (h1 * 0.66 * math.cos(b), ye + s * 0.045 * Rr, H + h1 * 0.66 * math.sin(b)), h1 * 0.055, "Metal", 8, caps=True)
    zc = z0 + (H - z0) * 0.34
    part.box((0, ye, zc), (h0 * 0.9, 0.02 + 0.004 * Rr, (H - z0) * 0.34), "Livery2")
    for c in (-1, 1):
        for d in (-1, 1):
            part.box((c * h0 * 0.40, ye + s * 0.004 * Rr, zc + d * (H - z0) * 0.15), (0.05, 0.03 + 0.004 * Rr, 0.05), "Dark")


def yoke(part, a):
    """Base de garfo: o tambor do rolamento de azimute, a mesa e os dois braços."""
    Rr, w, t = a.radius, a.half_width, a.arm
    rb, hb = a.bearing, 0.10 * Rr + 0.12
    solid_lathe(part, [(0.0, 0.0), (rb, 0.0), (rb, hb * 0.35), (rb * 0.94, hb * 0.40), (rb * 0.94, hb), (0.0, hb)], "Body", 64)
    solid_lathe(part, [(rb * 0.945, hb * 0.52), (rb * 0.945, hb * 0.82)], "Livery", 64)
    for k in range(36):
        b = TAU * k / 36
        part.box((rb * math.cos(b), rb * math.sin(b), hb * 0.17), (0.02 * Rr, 0.025 * Rr, hb * 0.16), "Metal", rotation_z=b)
    ht = 0.10 * Rr
    R.rounded(part, 0.0, 0.0, a.foot * 1.12, w + t * 1.15, 0.05 * Rr, hb, hb + ht, "Body", bevel=0.01 * Rr)
    z0 = hb + ht
    for s in (-1, 1):
        arm(part, a, s, z0)
    # motores de azimute na mesa e o de elevação no braço
    for c in (-1, 1):
        motor(part, a.foot * 1.02 + 0.04 * Rr, c * w * 0.45, hb * 0.4, 0.035 * Rr + 0.03, 0.24 * Rr)
    ym = w + t
    part.tube((-a.foot * 0.55, ym, a.axis - 0.10 * Rr), (-a.foot * 0.55, ym + 0.20 * Rr, a.axis - 0.10 * Rr), 0.055 * Rr, "Livery2", 24, caps=True)
    # quadro de comando e os cabos em espiral
    R.rounded(part, -a.foot * 1.0 - 0.05 * Rr, 0.0, 0.05 * Rr, w * 0.55, 0.01 * Rr, hb * 0.6, hb + 0.12 * Rr, "Livery2", bevel=0.008 * Rr)
    for k in range(3):                  # os cabos sobem por fora do braço, longe do contrapeso
        x, y = a.foot * (0.50 - 0.16 * k), w + t + 0.012 * Rr + 0.02
        part.sweep([(x + 0.1 * a.foot, y - 0.01 * Rr, z0 - 0.02), (x, y, z0 + 0.06 * Rr), (x * 0.6, y, a.axis * 0.72), (x * 0.3, y + 0.02 * Rr, a.axis - a.foot * 0.30)], [0.009 * Rr] * 4, "Dark", sides=8)
    if Rr > 3.9:                        # passarela em volta, com a escada do braço
        zp = hb + ht * 0.5
        x1, y1 = a.foot * 1.12 + 0.95, w + t * 1.15 + 0.95
        for xa, xb, ya, yb in ((-x1, x1, -y1, -y1 + 0.9), (-x1, x1, y1 - 0.9, y1), (-x1, -x1 + 0.9, -y1 + 0.9, y1 - 0.9), (x1 - 0.9, x1, -y1 + 0.9, y1 - 0.9)):
            R.span(part, xa, xb, ya, yb, zp - 0.07, zp, "Metal")
        c = [(-x1, -y1, zp), (x1, -y1, zp), (x1, y1, zp), (-x1, y1, zp)]
        for p, q in zip(c, c[1:] + c[:1]):
            rail(part, p, q, "Accent")
        for sx in (-1, 1):
            for sy in (-1, 1):
                part.beam((sx * (x1 - 0.2), sy * (y1 - 0.2), zp - 0.05), (sx * rb * 0.62, sy * rb * 0.62, 0.08), 0.07, "Body")
        ladder(part, 0.0, -(w + t) - 0.12, zp, a.axis - 0.1 * Rr, (0, -1), cage=False)


def alidade(part, a):
    """Base sobre trilho circular: quatro truques com rodas, a plataforma e os dois cavaletes em A até os mancais."""
    Rr, H, w = a.radius, a.axis, a.half_width
    b = a.track / math.sqrt(2)          # os cantos ficam sobre o trilho
    t = 0.75
    zb = 1.75
    for sx in (-1, 1):
        for sy in (-1, 1):
            ang = math.atan2(sy, sx)
            m = Matrix.Translation((sx * b, sy * b, 0)) @ Matrix.Rotation(ang, 4, "Z")

            def truck():
                R.rounded(part, 0, 0, 0.55, 1.55, 0.12, 0.55, 1.45, "Livery", bevel=0.06)
                for y in (-0.88, 0.88):
                    part.tube((-0.22, y, 0.46), (0.22, y, 0.46), 0.46, "Metal", 40, caps=True)
                    part.tube((-0.34, y, 0.46), (0.34, y, 0.46), 0.17, "Dark", 24, caps=True)
                    for s in (-1, 1):
                        part.box((s * 0.40, y, 0.55), (0.10, 0.52, 0.56), "Livery")
                part.transformed(Matrix.Translation((0.62, 0.0, 0.95)) @ Matrix.Rotation(math.radians(90), 4, "Y"), lambda: motor(part, 0, 0, 0, 0.20, 1.05, "Livery2"))
                part.box((0, 1.72, 0.30), (0.5, 0.10, 0.34), "Accent")
                part.box((0, -1.72, 0.30), (0.5, 0.10, 0.34), "Accent")
                solid_lathe(part, [(0.40, 1.45), (0.34, 1.62), (0.34, 1.80)], "Metal", 28)
            part.transformed(m, truck)
    for s in (-1, 1):
        part.beam((-b, s * b, zb + t / 2), (b, s * b, zb + t / 2), 0.62, "Body", height=t)
        part.beam((s * b, -b, zb + t / 2), (s * b, b, zb + t / 2), 0.62, "Body", height=t)
        part.beam((-b, s * b, zb + t / 2), (0, 0, zb + t / 2), 0.45, "Body", height=t * 0.8)
        part.beam((b, s * b, zb + t / 2), (0, 0, zb + t / 2), 0.45, "Body", height=t * 0.8)
    solid_lathe(part, [(0.0, 0.0), (1.35, 0.0), (1.35, 0.5), (1.0, 0.7), (1.0, zb + t + 0.5), (0.0, zb + t + 0.5)], "Body", 48)      # o pino central
    solid_lathe(part, [(1.01, 1.0), (1.01, 1.6)], "Livery", 48)
    top = H - 0.10 * Rr
    yw = w + 0.55
    z1 = zb + t
    lev = (0.34, 0.67)
    leg = lambda sx, s, u: Vector((sx * b, s * b, z1)).lerp(Vector((sx * 0.9, s * yw, top)), u)  # noqa: E731
    for s in (-1, 1):
        for sx in (-1, 1):
            part.beam(leg(sx, s, 0), leg(sx, s, 1), 0.62, "Body", height=0.80, up=(0, 1, 0))
        for u, v in ((0.0, lev[0]), (lev[0], lev[1]), (lev[1], 0.97)):
            part.beam(leg(-1, s, v), leg(1, s, v), 0.34, "Body", height=0.40)
            part.beam(leg(-1, s, u), leg(1, s, v), 0.20, "Body")
            part.beam(leg(1, s, u), leg(-1, s, v), 0.20, "Body")
        R.rounded(part, 0.0, s * yw, 1.75, 0.72, 0.10, top - 0.3, top + 0.35, "Body", bevel=0.05)
        # mancal de elevação, com a tampa aparafusada
        rr = H - top
        part.box((0, s * yw, (top + H) / 2), (2.2, 1.0, rr), "Livery")
        part.tube((0, s * (yw - 0.52), H), (0, s * (yw + 0.52), H), 1.12, "Livery", 48, caps=True)
        part.tube((0, s * (yw + 0.52), H), (0, s * (yw + 0.66), H), 0.72, "Metal", 40, caps=True)
        for k in range(16):
            q = TAU * k / 16
            part.tube((0.92 * math.cos(q), s * (yw + 0.50), H + 0.92 * math.sin(q)), (0.92 * math.cos(q), s * (yw + 0.58), H + 0.92 * math.sin(q)), 0.06, "Metal", 8, caps=True)
        # patamar dos mancais
        zp = top + 0.35
        R.span(part, -2.6, 2.6, s * (yw + 0.6), s * (yw + 1.9), zp - 0.08, zp, "Metal")
        rail(part, (-2.6, s * (yw + 1.9), zp), (2.6, s * (yw + 1.9), zp), "Accent")
        for sx in (-1, 1):
            rail(part, (sx * 2.6, s * (yw + 0.6), zp), (sx * 2.6, s * (yw + 1.9), zp), "Accent")
            part.beam((sx * 2.2, s * (yw + 1.8), zp - 0.06), (sx * 1.2, s * (yw + 0.5), zp - 1.5), 0.12, "Body")
    for sx in (-1, 1):                  # travamento entre os dois cavaletes, só na parte de baixo, para o arco dentado passar
        part.beam(leg(sx, -1, lev[0]), leg(sx, 1, lev[0]), 0.34, "Body", height=0.40)
        part.beam(leg(sx, -1, 0.0), leg(sx, 1, lev[0]), 0.18, "Body")
        part.beam(leg(sx, 1, 0.0), leg(sx, -1, lev[0]), 0.18, "Body")
    # plataforma, salas de equipamento e a tração de elevação
    R.span(part, -b + 0.3, b - 0.3, -b + 0.3, b - 0.3, z1, z1 + 0.08, "Metal")
    c = [(-b - 0.2, -b - 0.2, z1 + 0.05), (b + 0.2, -b - 0.2, z1 + 0.05), (b + 0.2, b + 0.2, z1 + 0.05), (-b - 0.2, b + 0.2, z1 + 0.05)]
    for p, q in zip(c, c[1:] + c[:1]):
        rail(part, p, q, "Accent")
    for s in (-1, 1):
        y = s * (b - 3.1)
        R.rounded(part, -b * 0.30, y, b * 0.42, 1.35, 0.08, z1 + 0.08, z1 + 3.0, "Body", bevel=0.06)
        part.box((-b * 0.30, y, z1 + 2.35), (b * 0.85, 2.74, 0.36), "Livery")
        ys = y + s * 1.36
        R.span(part, -b * 0.30 - 0.5, -b * 0.30 + 0.5, ys - 0.03, ys + 0.03, z1 + 0.1, z1 + 2.1, "Livery2")
        for k in (-1, 1):
            part.box((-b * 0.30 + k * b * 0.27, ys, z1 + 1.35), (1.1, 0.05, 0.8), "Dark")
            for j in range(6):
                part.box((-b * 0.30 + k * b * 0.27, ys + s * 0.03, z1 + 1.03 + j * 0.13), (1.1, 0.05, 0.05), "Livery2")
        R.rounded(part, -b * 0.30, y, 0.9, 0.8, 0.06, z1 + 3.0, z1 + 3.8, "Metal", bevel=0.04)
    xg = -0.35 * a.gear
    zg = H - a.gear - 0.30
    for s in (-1, 1):                   # o carro do pinhão, que morde o arco dentado no ponto mais baixo
        part.beam((xg - 1.2, s * 1.0, z1), (-0.5, s * 0.9, zg), 0.30, "Body", height=0.4)
        part.beam((1.6, s * 1.0, z1), (0.5, s * 0.9, zg), 0.30, "Body", height=0.4)
        part.tube((0.0, s * 0.35, zg - 0.05), (0.0, s * 1.6, zg - 0.05), 0.34, "Livery2", 28, caps=True)
    part.tube((0, -0.34, zg), (0, 0.34, zg), 0.30, "Metal", 28, caps=True)
    part.box((0, 0, zg - 0.42), (1.5, 2.0, 0.22), "Body")
    ladder(part, b + 0.32, 0.0, 0.15, z1, (1, 0), cage=False)
    # a escada em zigue-zague num dos cavaletes
    n = 4
    for k in range(n):
        za, zc = z1 + (top + 0.35 - z1) * k / n, z1 + (top + 0.35 - z1) * (k + 1) / n
        d = 1 if k % 2 == 0 else -1
        y = yw + 1.25 + (b - yw - 1.25) * 0.0
        p, q = Vector((-d * 2.0, y, za)), Vector((d * 2.0, y, zc))
        for o in (-0.42, 0.42):
            part.beam(p + Vector((0, o, 0)), q + Vector((0, o, 0)), 0.06, "Body", height=0.22)
            part.beam(p + Vector((0, o, 1.0)), q + Vector((0, o, 1.0)), 0.045, "Accent")
        m = round((zc - za) / 0.24)
        for i in range(m):
            e = p.lerp(q, (i + 0.5) / m)
            part.box((e.x, e.y, e.z), (0.26, 0.84, 0.035), "Metal")
        if k < n - 1:
            R.span(part, d * 2.0 - 0.1 * d, d * 3.0, y - 0.6, y + 0.6, zc - 0.07, zc, "Metal")
            rail(part, (d * 3.0, y - 0.6, zc), (d * 3.0, y + 0.6, zc), "Accent")
            rail(part, (d * 1.9, y + 0.6, zc), (d * 3.0, y + 0.6, zc), "Accent")
            part.beam((d * 2.9, y, zc - 0.05), leg(d, 1, (zc - z1) / (top - z1)), 0.12, "Body")


def build_mount(part, a):
    (alidade if a.kind == "deep" else yoke)(part, a)
