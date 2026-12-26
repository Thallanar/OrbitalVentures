"""Carros e a van de telemetria, para os geradores que rodam dentro do Blender.

A carroceria é uma superfície calculada (perfis ao longo do comprimento × uma seção com vincos), com as caixas de roda
recortadas. Tudo o que fica sobre ela (vidros, borrachas, faróis, grade, frestas) é projetado na superfície com
raios, e por isso acompanha a curva. O carro fica com a traseira em x = 0, a frente em +X e o piso em z = 0: ponha no
lugar com `props.put`.
"""

import math

from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import truck

# Perfis: x -> meia largura (w), fundo (z0), cintura (belt), borda do teto ou do capô (zt) e meia largura dela (wt)
HATCH = dict(
    x=(0.00, 0.05, 0.22, 0.52, 0.80, 1.30, 2.00, 2.66, 3.16, 3.30, 3.80, 4.06, 4.15),
    w=(0.76, 0.81, 0.855, 0.875, 0.885, 0.89, 0.89, 0.885, 0.875, 0.87, 0.845, 0.80, 0.74),
    z0=(0.36, 0.27, 0.21, 0.19, 0.18, 0.18, 0.18, 0.18, 0.18, 0.18, 0.20, 0.23, 0.30),
    belt=(0.84, 0.95, 0.995, 1.00, 0.99, 0.975, 0.95, 0.93, 0.91, 0.90, 0.83, 0.75, 0.68),
    zt=(0.87, 0.99, 1.06, 1.37, 1.405, 1.435, 1.435, 1.365, 1.015, 0.945, 0.865, 0.775, 0.70),
    wt=(0.66, 0.68, 0.68, 0.57, 0.575, 0.585, 0.585, 0.565, 0.665, 0.73, 0.71, 0.67, 0.60),
    wheels=(0.72, 3.26), r=0.315, arch=0.375, crown=0.035)
VAN = dict(
    x=(0.00, 0.04, 0.16, 0.80, 2.00, 3.40, 4.10, 4.80, 4.95, 5.35, 5.60, 5.70),
    w=(0.92, 0.955, 0.985, 0.995, 1.00, 1.00, 0.99, 0.965, 0.96, 0.93, 0.88, 0.80),
    z0=(0.46, 0.38, 0.32, 0.30, 0.30, 0.30, 0.30, 0.30, 0.30, 0.32, 0.36, 0.42),
    belt=(1.12, 1.16, 1.18, 1.18, 1.18, 1.18, 1.17, 1.14, 1.13, 1.04, 0.92, 0.80),
    zt=(2.28, 2.36, 2.40, 2.42, 2.43, 2.43, 2.32, 1.33, 1.18, 1.08, 0.95, 0.82),
    wt=(0.80, 0.83, 0.85, 0.86, 0.86, 0.86, 0.80, 0.80, 0.82, 0.79, 0.74, 0.66),
    wheels=(1.02, 4.72), r=0.355, arch=0.43, crown=0.05)


def scaled(t, kx, kw, kz, dz, r, arch):
    out = dict(t)
    for key, k, d in (("x", kx, 0.0), ("w", kw, 0.0), ("z0", kz, dz), ("belt", kz, dz), ("zt", kz, dz), ("wt", kw, 0.0)):
        out[key] = tuple(v * k + d for v in t[key])
    out["wheels"] = tuple(v * kx for v in t["wheels"])
    out["r"], out["arch"] = r, arch
    return out


SUV = scaled(HATCH, 1.07, 1.05, 1.10, 0.08, 0.365, 0.435)


class Body:
    """A superfície da carroceria, e a projeção de detalhes sobre ela."""

    def __init__(self, t):
        self.t = t
        self.L = t["x"][-1]
        self.slopes = {k: self._pchip(t["x"], t[k]) for k in ("w", "z0", "belt", "zt", "wt")}
        self.bvh = None

    @staticmethod
    def _pchip(xs, ys):
        """Inclinações da interpolação monótona: curva suave que não passa dos valores dados."""
        h = [b - a for a, b in zip(xs, xs[1:])]
        d = [(b - a) / k for a, b, k in zip(ys, ys[1:], h)]
        m = [d[0]]
        for i in range(1, len(d)):
            if d[i - 1] * d[i] <= 0:
                m.append(0.0)
            else:
                w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
                m.append((w1 + w2) / (w1 / d[i - 1] + w2 / d[i]))
        return m + [d[-1]]

    def at(self, key, x):
        xs, ys, m = self.t["x"], self.t[key], self.slopes[key]
        x = min(max(x, xs[0]), xs[-1])
        i = max(0, min(len(xs) - 2, next((k for k in range(len(xs) - 1) if x <= xs[k + 1]), len(xs) - 2)))
        h = xs[i + 1] - xs[i]
        s = (x - xs[i]) / h
        return ((1 + 2 * s) * (1 - s) ** 2 * ys[i] + s * (1 - s) ** 2 * h * m[i] + s * s * (3 - 2 * s) * ys[i + 1] + s * s * (s - 1) * h * m[i + 1])

    def bend(self, p):
        """Arredonda a frente e a traseira, vistas de cima."""
        f = max(0.0, (p.x - (self.L - 0.62)) / 0.62)
        b = max(0.0, (0.40 - p.x) / 0.40)
        k = (p.y / self.at("w", self.L / 2)) ** 2
        p.x += -0.20 * f * f * k + 0.11 * b * b * k
        return p

    def side(self, x, s, sg):
        """Lateral: s de 0 (soleira) a 1 (cintura), com o vinco da soleira em 0,2 e o do ombro em 0,8."""
        w, z0, belt = self.at("w", x), self.at("z0", x), self.at("belt", x)
        if s < 0.2:
            y = w - 0.030 - 0.055 * ((0.2 - s) / 0.2) ** 1.6
        elif s <= 0.8:
            q = (s - 0.2) / 0.6
            y = w - 0.030 * (1 - q) - 0.020 * math.sin(math.pi * q)
        else:
            q = (s - 0.8) / 0.2
            y = w - 0.012 * q - 0.030 * q * q
        return self.bend(Vector((x, sg * y, z0 + (belt - z0) * s)))

    def upper(self, x, u):
        """Da cintura (u = 0) ao meio do teto (u = 1), com a borda do teto arredondada."""
        y0, z0 = self.at("w", x) - 0.042, self.at("belt", x)
        y1, z1 = self.at("wt", x), self.at("zt", x)
        c = self.t["crown"]
        if u <= 0.42:
            q = u / 0.42
            bulge = 0.022 * math.sin(math.pi * q) * min(1.0, (z1 - z0) / 0.3)
            return y0 + (y1 + 0.02 - y0) * q + bulge, z0 + (z1 - 0.045 - z0) * q if z1 - z0 > 0.10 else z0 + (z1 - z0) * 0.55 * q
        za = z1 - 0.045 if z1 - z0 > 0.10 else z0 + (z1 - z0) * 0.55
        if u < 0.58:
            q = (u - 0.42) / 0.16
            a, b, d = (y1 + 0.02, za), (y1 + 0.005, z1 + 0.004), (y1 - 0.06, z1 + c * (1 - ((y1 - 0.06) / y1) ** 2))
            return tuple((1 - q) ** 2 * a[i] + 2 * q * (1 - q) * b[i] + q * q * d[i] for i in (0, 1))
        y = (y1 - 0.06) * (1 - (u - 0.58) / 0.42)
        return y, z1 + c * (1 - (y / y1) ** 2)

    def build(self, part, slot, lower="Dark"):
        t = self.t
        n = round(self.L / 0.068)
        xs = sorted({round(self.L * k / n, 4) for k in range(n + 1)} | {round(x, 4) for x in t["x"]})
        xs = [x for i, x in enumerate(xs) if i == 0 or x - xs[i - 1] > 0.006]
        polys, pts = [], []

        def strip(rows, sl, cut=False):
            """rows[i][j] = ponto: uma tira lisa por dentro e com quina dura nas bordas."""
            rows = [[p.copy() for p in r] for r in rows]
            dead = set()
            if cut:
                for wx in t["wheels"]:
                    inside = lambda p, wx=wx: math.hypot(p.x - wx, p.z - t["r"]) < t["arch"]  # noqa: E731
                    mark = [[inside(p) for p in r] for r in rows]
                    for i in range(len(rows) - 1):
                        for j in range(len(rows[0]) - 1):
                            if mark[i][j] and mark[i + 1][j] and mark[i][j + 1] and mark[i + 1][j + 1]:
                                dead.add((i, j))
                    for i, r in enumerate(rows):        # os pontos de dentro que sobraram vão para a borda do recorte
                        for j, p in enumerate(r):
                            if mark[i][j]:
                                d = Vector((p.x - wx, 0, p.z - t["r"]))
                                d = d.normalized() if d.length > 1e-6 else Vector((0, 0, 1))
                                p.x, p.z = wx + d.x * t["arch"], t["r"] + d.z * t["arch"]
            vs = [[part.bm.verts.new(p) for p in r] for r in rows]
            base = len(pts)
            for r in rows:
                pts.extend(r)
            m = len(rows[0])
            for i in range(len(rows) - 1):
                for j in range(m - 1):
                    if (i, j) in dead:
                        continue
                    q = [rows[i][j], rows[i + 1][j], rows[i + 1][j + 1], rows[i][j + 1]]
                    if (q[2] - q[0]).cross(q[3] - q[1]).length < 1e-8:
                        continue
                    f = part.bm.faces.new([vs[i][j], vs[i + 1][j], vs[i + 1][j + 1], vs[i][j + 1]])
                    f.normal_update()
                    c = f.calc_center_median()
                    out = Vector((c.x - min(max(c.x, 0.5), self.L - 0.6), c.y, c.z - 0.55))
                    if f.normal.dot(out) < 0:
                        f.normal_flip()
                    part._finish(f, part.slot(sl), True)
                    polys.append((base + i * m + j, base + (i + 1) * m + j, base + (i + 1) * m + j + 1, base + i * m + j + 1))

        for sg in (-1, 1):
            for a, b, k, sl in ((0.0, 0.2, 3, lower), (0.2, 0.8, 9, slot), (0.8, 1.0, 3, slot)):
                strip([[self.side(x, a + (b - a) * j / k, sg) for j in range(k + 1)] for x in xs], sl, cut=True)
        us = [0.42 * k / 4 for k in range(5)] + [0.42 + 0.16 * k / 5 for k in range(1, 6)] + [0.58 + 0.42 * k / 5 for k in range(1, 6)]
        rows = []
        for x in xs:
            half = [self.upper(x, u) for u in us]
            rows.append([self.bend(Vector((x, -y, z))) for y, z in half] + [self.bend(Vector((x, y, z))) for y, z in reversed(half[:-1])])
        strip(rows, slot)
        # as duas pontas, em faixas abauladas entre as laterais
        for x, sx in ((0.0, -1), (self.L, 1)):
            edge = [self.side(x, s, 1) for s in (0, 0.1, 0.2, 0.35, 0.5, 0.65, 0.8, 0.9, 1.0)]
            edge += [self.bend(Vector((x, *self.upper(x, u)))) for u in (0.2, 0.42, 0.5, 0.58)]
            grid = []
            for p in edge:
                q = []
                for k in range(17):
                    y = p.y * (1 - 2 * k / 16)
                    bow = self.bend(Vector((x, y, p.z)))
                    q.append(bow)
                grid.append(q)
            strip(grid, slot)
            cap = [[self.bend(Vector((x, *self.upper(x, u)))) for u in us[9:]]]
            cap[0] += [Vector((self.bend(Vector((x, -p.y, 0))).x, -p.y, p.z)) for p in reversed(cap[0][:-1])]
            strip([cap[0], [Vector((p.x, p.y, grid[-1][0].z)) for p in cap[0]]], slot)
        # assoalho e caixas de roda
        a, b = self.side(0.1, 0, 1), self.side(self.L - 0.15, 0, 1)
        part.quad([(a.x, -0.62, 0.22 + self.t["z0"][4] * 0.3), (b.x, -0.62, 0.22 + self.t["z0"][4] * 0.3), (b.x, 0.62, 0.22 + self.t["z0"][4] * 0.3), (a.x, 0.62, 0.22 + self.t["z0"][4] * 0.3)],
                  "Dark", normal=(0, 0, -1))
        for wx in t["wheels"]:
            for s in (-1, 1):
                w = self.at("w", wx)
                m = truck.along_y(wx, s * (w - 0.33), t["r"], s)
                lo, hi = (170, 370) if s > 0 else (-10, 190)
                part.transformed(m, lambda: part.lathe([(t["arch"], 0.31), (t["arch"], 0.0), (0.05, 0.0)], "Dark", 48, theta0=math.radians(lo), theta1=math.radians(hi), smooth=False))
        self.bvh = BVHTree.FromPolygons(pts, polys)

    # --- Projeção -----------------------------------------------------------------------------------------------------

    def hit(self, view, a, b, off):
        """Ponto da carroceria visto de um lado. `view`: ('side', ±1) com (x, z); 'front' e 'rear' com (y, z); 'top' com
        (x, y); ou ('corner', ±1, ±1), a 45° da frente ou da traseira, com (distância lateral, z)."""
        kind = view if isinstance(view, str) else view[0]
        if kind == "side":
            o, d = Vector((a, view[1] * 4.0, b)), Vector((0, -view[1], 0))
        elif kind == "front":
            o, d = Vector((self.L + 4.0, a, b)), Vector((-1, 0, 0))
        elif kind == "rear":
            o, d = Vector((-4.0, a, b)), Vector((1, 0, 0))
        elif kind == "top":
            o, d = Vector((a, b, 5.0)), Vector((0, 0, -1))
        else:
            fx, sg = view[1], view[2]
            d = Vector((-fx, -sg, 0)).normalized()
            t = Vector((-fx, sg, 0)).normalized()
            c = Vector((self.L if fx > 0 else 0.0, sg * self.at("w", self.L / 2), b))
            o = c + t * a - d * 4.0
        p, n, _, _ = self.bvh.ray_cast(o, d)
        if p is None:
            return None
        if n.dot(d) > 0:
            n = -n
        return p + n * off, n

    def decal(self, part, view, quad, slot, off=0.004, n=(12, 6), c=0.07, smooth=True):
        """Peça de quatro cantos (na ordem da volta), com os cantos arredondados por `c`, deitada na carroceria."""
        (ax, ay), (bx, by), (cx, cy), (dx, dy) = quad
        grid = []
        for i in range(n[0] + 1):
            row = []
            for j in range(n[1] + 1):
                p, q = 2 * i / n[0] - 1, 2 * j / n[1] - 1
                p, q = p * (1 - c * q ** 6), q * (1 - c * p ** 6)
                u, v = (p + 1) / 2, (q + 1) / 2
                x = (1 - v) * ((1 - u) * ax + u * bx) + v * ((1 - u) * dx + u * cx)
                y = (1 - v) * ((1 - u) * ay + u * by) + v * ((1 - u) * dy + u * cy)
                row.append(self.hit(view, x, y, off))
            grid.append(row)
        vs = [[part.bm.verts.new(h[0]) if h else None for h in r] for r in grid]
        mi = part.slot(slot)
        for i in range(n[0]):
            for j in range(n[1]):
                k = [vs[i][j], vs[i + 1][j], vs[i + 1][j + 1], vs[i][j + 1]]
                if any(v is None for v in k):
                    continue
                f = part.bm.faces.new(k)
                f.normal_update()
                if f.normal.dot(grid[i][j][1]) < 0:
                    f.normal_flip()
                part._finish(f, mi, smooth)

    def seam(self, part, view, pts, width=0.007, slot="Dark", off=0.0015, step=0.04):
        """Fresta, friso ou filete: uma fita fina ao longo de uma linha, deitada na carroceria."""
        path = []
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            k = max(1, round(math.hypot(bx - ax, by - ay) / step))
            path += [(ax + (bx - ax) * j / k, ay + (by - ay) * j / k) for j in range(k)]
        path.append(pts[-1])
        hits = [self.hit(view, a, b, off) for a, b in path]
        mi = part.slot(slot)
        prev = None
        for i, h in enumerate(hits):
            if h is None:
                prev = None
                continue
            near = [q for q in (hits[i - 1] if i else None, hits[i + 1] if i + 1 < len(hits) else None) if q]
            if not near:
                continue
            d = (near[-1][0] - h[0]) if i + 1 < len(hits) and hits[i + 1] else (h[0] - near[0][0])
            o = d.cross(h[1])
            if o.length < 1e-9:
                continue
            o = o.normalized() * width / 2
            cur = (part.bm.verts.new(h[0] - o), part.bm.verts.new(h[0] + o), h[1], h[0])
            if prev and (prev[3] - cur[3]).length < step * 4:
                f = part.bm.faces.new((prev[0], prev[1], cur[1], cur[0]))
                f.normal_update()
                if f.normal.dot(h[1]) < 0:
                    f.normal_flip()
                part._finish(f, mi, False)
            prev = cur


# --- Peças ----------------------------------------------------------------------------------------------------------------

def put_ball(part, c, r, slot, power=1.0, seg=16):
    """Elipsoide; com `power` < 1, uma caixa de cantos muito redondos."""
    sp = lambda v: math.copysign(abs(v) ** power, v)  # noqa: E731
    rows = []
    for i in range(1, 9):
        a = math.pi * i / 9
        rows.append([(c[0] + r[0] * sp(math.sin(a)) * sp(math.cos(b)), c[1] + r[1] * sp(math.sin(a)) * sp(math.sin(b)), c[2] - r[2] * sp(math.cos(a)))
                     for b in (2 * math.pi * k / seg for k in range(seg + 1))])
    part.grid(rows, slot)
    part.quad(rows[0][:-1], slot, normal=(0, 0, -1))
    part.quad(rows[-1][:-1], slot, normal=(0, 0, 1))


def tire(part, m, r, h):
    """Pneu de passeio: flanco, ombro e banda com dois sulcos. O lado de dentro é mais simples."""
    out = [(r * 0.69, h * 0.86), (r * 0.80, h), (r * 0.93, h * 0.96), (r * 0.985, h * 0.80), (r, h * 0.62)]
    part.transformed(m, lambda: part.lathe([(a, z) for a, z in reversed(out)], "Dark", 40))
    part.transformed(m, lambda: part.lathe([(r * 0.69, -h * 0.9), (r * 0.95, -h * 0.9), (r, -h * 0.62)], "Dark", 28))
    tread = [(r, -h * 0.62), (r, -h * 0.28), (r - 0.010, -h * 0.25), (r - 0.010, -h * 0.17), (r, -h * 0.14), (r, h * 0.20), (r - 0.010, h * 0.23),
             (r - 0.010, h * 0.31), (r, h * 0.34), (r, h * 0.62)]
    part.transformed(m, lambda: part.lathe(tread, "Dark", 40, smooth=False))


def alloy(part, x, side, yo, r, style):
    """Roda: pneu, aro, dez raios afilados (ou cinco duplos), disco e pinça de freio e as porcas."""
    m = truck.along_y(x, side * (yo - 0.105), r, side)
    tire(part, m, r, 0.105)
    R = r * 0.70
    part.transformed(m, lambda: part.lathe([(R * 1.0, 0.100), (R * 0.97, 0.104), (R * 0.93, 0.090), (R * 0.91, 0.02), (R * 0.90, -0.09)], "Metal", 32))
    part.transformed(m, lambda: part.lathe([(R * 0.99, -0.10), (R * 1.0, 0.100)], "Metal", 32))
    part.transformed(m, lambda: part.lathe([(R * 0.90, -0.02), (0.0, -0.02)], "Dark", 32))
    part.transformed(m, lambda: part.lathe([(R * 0.74, -0.015), (R * 0.74, 0.0), (R * 0.36, 0.0)], "Metal", 28, smooth=False))
    part.transformed(m, lambda: part.box((-R * 0.62, 0.0, 0.01), (R * 0.26, R * 0.60, 0.06), "Accent"))
    n, gap = (5, 0.17) if style == 0 else (10, 0.0)
    for k in range(n):
        for d in ((-gap, gap) if gap else (0.0,)):
            a = 2 * math.pi * k / n
            c0, s0, c1, s1 = math.cos(a + d * 0.5), math.sin(a + d * 0.5), math.cos(a + d), math.sin(a + d)
            w0, w1 = R * (0.085 if gap else 0.075), R * (0.060 if gap else 0.045)
            p, q = Vector((R * 0.15 * c0, R * 0.15 * s0, 0.066)), Vector((R * 0.94 * c1, R * 0.94 * s1, 0.088))
            t = Vector((-(q - p).y, (q - p).x, 0)).normalized()

            def spoke():
                top = [p - t * w0, p + t * w0, q + t * w1, q - t * w1]
                low = [v - Vector((0, 0, 0.035)) for v in top]
                part.quad(top, "Metal", normal=(0, 0, 1))
                for i in range(4):
                    j = (i + 1) % 4
                    mid = (top[i] + top[j]) / 2 - (p + q) / 2
                    part.quad([top[i], top[j], low[j], low[i]], "Dark" if style else "Metal", normal=(mid.x, mid.y, 0))
            part.transformed(m, spoke)
    part.transformed(m, lambda: part.lathe([(R * 0.27, 0.030), (R * 0.26, 0.068), (R * 0.20, 0.078), (R * 0.12, 0.074), (R * 0.11, 0.086), (0.0, 0.088)], "Metal", 32))
    for k in range(5):
        a = 2 * math.pi * k / 5 + 0.3
        part.transformed(m @ Matrix.Translation((R * 0.185 * math.cos(a), R * 0.185 * math.sin(a), 0.070)), lambda: part.lathe([(0.011, 0.0), (0.011, 0.012), (0.0, 0.014)], "Dark", 6, smooth=False))


def wheels_and_arches(part, b, style, lip):
    t = b.t
    xm = sum(t["wheels"]) / 2
    for x in (xm - 0.7, xm, xm + 0.7):      # as travessas, do assoalho às duas soleiras
        p, q = b.side(x, 0.0, -1), b.side(x, 0.0, 1)
        part.beam(p, q, 0.08, "Dark", height=0.05)
    for wx in t["wheels"]:
        hub = b.at("w", wx) - 0.012 - 0.12
        part.tube((wx, -hub, t["r"]), (wx, hub, t["r"]), 0.045, "Dark", 10, caps=True)      # o eixo, de roda a roda
        for s in (-1, 1):
            alloy(part, wx, s, b.at("w", wx) - 0.012, t["r"], style)
            pts = []                    # a borda da caixa de roda, seguindo a lataria
            for k in range(41):
                a = math.radians(-14 + 208 * k / 40)
                x, z = wx + (t["arch"] + 0.004) * math.cos(a), t["r"] + (t["arch"] + 0.004) * math.sin(a)
                z0, belt = b.at("z0", x), b.at("belt", x)
                if z > z0 - 0.01:
                    pts.append(b.side(x, min(1.0, max(0.0, (z - z0) / (belt - z0))), s) + Vector((0, s * 0.003, 0)))
            part.sweep(pts, [0.020 if lip == "Dark" else 0.011] * len(pts), lip, sides=8)


def mirror(part, b, x, z, s, slot, big=False):
    w = b.at("w", x)
    k = 1.7 if big else 1.0
    part.beam((x, s * (w - 0.10), z - 0.02), (x - 0.01, s * (w + 0.09), z + 0.01), 0.05, "Dark", height=0.028)
    put_ball(part, (x, s * (w + 0.135), z + 0.045 * k), (0.062, 0.100, 0.066 * k), slot, power=0.62)
    put_ball(part, (x - 0.012, s * (w + 0.135), z + 0.040 * k), (0.058, 0.094, 0.060 * k), "Dark", power=0.5)
    put_ball(part, (x - 0.062, s * (w + 0.135), z + 0.042 * k), (0.010, 0.082, 0.050 * k), "Metal", power=0.4)
    part.box((x + 0.045, s * (w + 0.205), z + 0.045), (0.03, 0.05, 0.010), "Accent")


def lamp(part, p, d, r):
    """Projetor do farol: o aro, o refletor côncavo e a lente pequena no fundo."""
    m = Matrix.Translation(p) @ Vector((0, 0, 1)).rotation_difference(d).to_matrix().to_4x4()
    part.transformed(m, lambda: part.lathe([(r * 1.22, -0.01), (r * 1.22, 0.004), (r * 1.02, 0.006), (r, 0.0)], "Metal", 24, smooth=False))
    part.transformed(m, lambda: part.lathe([(r * 1.02, 0.004), (r * 0.80, 0.0005), (r * 0.56, -0.001)], "GlossSilver", 20))
    part.transformed(m, lambda: part.lathe([(r * 0.56, 0.0), (r * 0.40, 0.005), (0.0, 0.007)], "GlossWhite", 16))


def both(f):
    for s in (-1, 1):
        f(s)


def car(part, kind, slot):
    """`kind`: hatch ou suv. `slot`: a pintura, de preferência uma das Gloss*, ou a cor da empresa."""
    suv = kind == "suv"
    b = Body(SUV if suv else HATCH)
    kx, kz, dz = (1.07, 1.10, 0.08) if suv else (1.0, 1.0, 0.0)
    X = lambda v: v * kx  # noqa: E731
    Z = lambda v: v * kz + dz  # noqa: E731
    Y = lambda v: v * (1.05 if suv else 1.0)  # noqa: E731
    q = lambda *p: [(X(x), Z(z)) for x, z in p]  # noqa: E731
    f = lambda *p: [(Y(y), Z(z)) for y, z in p]  # noqa: E731
    b.build(part, slot)
    wheels_and_arches(part, b, 1 if suv else 0, "Dark" if suv else slot)

    def sides(s):
        v = ("side", s)
        # vidros: a borracha inteira por baixo, as três janelas e o friso na base
        b.decal(part, v, q((0.50, 1.030), (3.12, 0.955), (2.62, 1.378), (0.74, 1.392)), "GlossBlack", 0.003, (30, 6), 0.02)
        b.decal(part, v, q((2.015, 0.993), (3.005, 0.966), (2.585, 1.350), (2.015, 1.376)), "Glass", 0.006, (14, 6), 0.03)
        b.decal(part, v, q((1.130, 1.018), (1.945, 0.995), (1.945, 1.378), (1.180, 1.376)), "Glass", 0.006, (12, 6), 0.03)
        b.decal(part, v, q((0.640, 1.040), (1.065, 1.020), (1.110, 1.372), (0.800, 1.362)), "Glass", 0.006, (8, 6), 0.05)
        b.seam(part, v, q((0.52, 1.022), (1.40, 0.998), (2.30, 0.968), (3.13, 0.944)), 0.012, "Metal", 0.006)
        # portas, tampa do tanque, maçanetas, vincos e a soleira
        b.seam(part, v, q((1.98, 0.965), (1.98, 0.34), (2.00, 0.27), (2.78, 0.27), (2.90, 0.36), (2.97, 0.62), (3.02, 0.930)))
        b.seam(part, v, q((1.96, 0.27), (1.28, 0.27), (1.20, 0.36), (1.13, 0.62), (1.10, 0.80), (1.09, 0.995)))
        if s > 0:
            b.seam(part, v, q((0.42, 0.90), (0.58, 0.895), (0.59, 0.76), (0.43, 0.765), (0.42, 0.90)), 0.006)
        for x0 in (2.06, 1.22):
            b.decal(part, v, q((x0, 0.822), (x0 + 0.19, 0.818), (x0 + 0.19, 0.872), (x0, 0.876)), "Dark", 0.0015, (8, 3), 0.2)
            h0, h1 = b.hit(v, X(x0 + 0.01), Z(0.852), 0.022), b.hit(v, X(x0 + 0.18), Z(0.848), 0.022)
            part.sweep([h0[0] - h0[1] * 0.018, h0[0].lerp(h1[0], 0.12), h0[0].lerp(h1[0], 0.5) + h0[1] * 0.004, h0[0].lerp(h1[0], 0.88), h1[0] - h1[1] * 0.018],
                       [0.009, 0.012, 0.013, 0.012, 0.009], slot, sides=8)
        b.seam(part, v, q((1.16, 0.40), (2.92, 0.40)), 0.030 if suv else 0.010, "Dark" if suv else slot, 0.009)
        # seta lateral e o retrovisor
        mirror(part, b, X(2.94), Z(0.965), s, slot if slot != "GlossSilver" else "GlossBlack")
        # para-choques: a divisão com o para-lama
        b.seam(part, v, q((3.62, 0.46), (3.70, 0.60), (3.93, 0.66)), 0.006)
        b.seam(part, v, q((0.36, 0.48), (0.28, 0.62), (0.05, 0.66)), 0.006)
        # faróis: a carcaça escura que abraça a quina, a luz diurna e os projetores
        c = ("corner", 1, s)
        head = [(-0.32, 0.600), (0.30, 0.640), (0.26, 0.690), (-0.36, 0.712)]
        head = [(a, Z(zz)) for a, zz in head]
        b.decal(part, c, head, "GlossBlack", 0.003, (16, 6), 0.10)
        b.seam(part, c, [(-0.29, Z(0.618)), (0.0, Z(0.632)), (0.27, Z(0.655))], 0.012, "LightPanel", 0.007, 0.02)
        for a, zz, r in ((-0.05, 0.664, 0.025), (0.09, 0.670, 0.025), (-0.19, 0.666, 0.020)):
            h = b.hit(c, a, Z(zz), 0.006)
            if h:
                lamp(part, h[0], (h[1] + Vector((1.2, 0, 0))).normalized(), r)
        # lanternas, em duas peças, e o refletor baixo
        c = ("corner", -1, s)
        b.decal(part, c, [(-0.34, Z(0.745)), (0.22, Z(0.765)), (0.20, Z(0.905)), (-0.40, Z(0.925))], "GlossRed", 0.005, (14, 6), 0.10)
        b.decal(part, c, [(-0.10, Z(0.800)), (0.14, Z(0.805)), (0.14, Z(0.835)), (-0.10, Z(0.835))], "GlossWhite", 0.008, (8, 2), 0.1)
        b.seam(part, c, [(-0.33, Z(0.868)), (0.17, Z(0.860))], 0.010, "GlossBlack", 0.008, 0.03)
        b.decal(part, "rear", f((s * 0.42, 0.385), (s * 0.60, 0.385), (s * 0.60, 0.415), (s * 0.42, 0.415)), "GlossRed", 0.004, (6, 2), 0.1)
        # farol de milha, numa moldura
        b.decal(part, "front", f((s * 0.50, 0.335), (s * 0.69, 0.355), (s * 0.66, 0.460), (s * 0.52, 0.440)), "GlossBlack", 0.003, (8, 5), 0.12)
        h = b.hit("front", Y(s * 0.585), Z(0.40), 0.006)
        if h:
            lamp(part, h[0], (h[1] + Vector((1.5, 0, 0))).normalized(), 0.030)
        # friso do capô e a fresta dele
        b.seam(part, "top", [(X(3.22), s * Y(0.655)), (X(3.60), s * Y(0.640)), (X(3.92), s * Y(0.590))], 0.006, off=0.0015)
        b.seam(part, "top", [(X(3.28), s * Y(0.36)), (X(3.95), s * Y(0.26))], 0.014, slot, 0.004)
    both(sides)

    # para-brisa, teto, vidro traseiro
    b.decal(part, "top", [(X(2.66), -Y(0.545)), (X(3.235), -Y(0.690)), (X(3.235), Y(0.690)), (X(2.66), Y(0.545))], "GlossBlack", 0.003, (12, 18), 0.03)
    b.decal(part, "top", [(X(2.70), -Y(0.505)), (X(3.205), -Y(0.640)), (X(3.205), Y(0.640)), (X(2.70), Y(0.505))], "Glass", 0.006, (12, 18), 0.04)
    b.decal(part, "rear", f((-0.585, 1.085), (0.585, 1.085), (0.500, 1.345), (-0.500, 1.345)), "GlossBlack", 0.003, (16, 8), 0.05)
    b.decal(part, "rear", f((-0.535, 1.110), (0.535, 1.110), (0.460, 1.325), (-0.460, 1.325)), "Glass", 0.006, (16, 8), 0.06)
    if suv or slot in ("GlossBlack", "GlossRed"):
        b.decal(part, "top", [(X(1.55), -0.40), (X(2.45), -0.40), (X(2.45), 0.40), (X(1.55), 0.40)], "GlossBlack", 0.003, (12, 8), 0.05)
    for y in (-0.10, 0.36):         # limpadores e a grelha do cowl
        h0, h1 = b.hit("top", X(3.235), Y(y + 0.10), 0.018), b.hit("top", X(3.165), Y(y - 0.36), 0.014)
        part.beam(h0[0], h1[0], 0.014, "Dark")
        h2 = b.hit("top", X(3.19), Y(y + 0.06), 0.014)
        part.beam(h2[0], b.hit("top", X(3.14), Y(y - 0.42), 0.014)[0], 0.009, "Dark")
    b.decal(part, "top", [(X(3.24), -Y(0.64)), (X(3.30), -Y(0.66)), (X(3.30), Y(0.66)), (X(3.24), Y(0.64))], "Dark", 0.002, (2, 16), 0.0)
    h0, h1 = b.hit("rear", Y(0.05), Z(1.105), 0.016), b.hit("rear", Y(-0.32), Z(1.15), 0.014)
    part.beam(h0[0], h1[0], 0.012, "Dark")
    # defletor e antena no teto
    x, y, z = X(0.50), Y(0.50), b.at("zt", X(0.50)) + 0.030
    pts = [(x - 0.10, -y), (x - 0.13, -y * 0.5), (x - 0.14, 0.0), (x - 0.13, y * 0.5), (x - 0.10, y)]
    for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
        part.quad([(xa, ya, z), (xb, yb, z), (x + 0.10, yb, z + 0.022), (x + 0.10, ya, z + 0.022)], slot, normal=(0, 0, 1))
        part.quad([(xa, ya, z - 0.022), (xb, yb, z - 0.022), (x + 0.04, yb, z - 0.02), (x + 0.04, ya, z - 0.02)], "Dark", normal=(0, 0, -1))
        part.quad([(xa, ya, z), (xb, yb, z), (xb, yb, z - 0.022), (xa, ya, z - 0.022)], slot, normal=(-1, 0, 0))
    part.box((x - 0.135, 0.0, z - 0.011), (0.012, 0.26, 0.014), "GlossRed")
    h = b.hit("top", X(0.92), 0.0, 0.0)[0]
    part.sweep([h + Vector((0.09, 0, 0.0)), h + Vector((0.04, 0, 0.030)), h + Vector((-0.04, 0, 0.055))], [0.022, 0.020, 0.008], "GlossBlack", sides=8, cap=True)
    tip = h + Vector((-0.04, 0, 0.055))
    part.lathe([(0.0, tip.z - 0.009), (0.009, tip.z), (0.0, tip.z + 0.009)], "GlossBlack", 10, offset=(tip.x, tip.y))
    # frente: grade com filetes, entrada de ar, emblema, placa e o lábio
    b.decal(part, "front", f((-0.40, 0.605), (0.40, 0.605), (0.46, 0.690), (-0.46, 0.690)), "GlossBlack", 0.003, (18, 5), 0.06)
    for zz in (0.625, 0.648, 0.671):
        b.seam(part, "front", f((-0.39, zz), (0.39, zz)), 0.007, "Metal", 0.007)
    b.seam(part, "front", f((-0.47, 0.696), (0.47, 0.696)), 0.010, "Metal", 0.006)
    b.decal(part, "front", f((-0.46, 0.300), (0.46, 0.300), (0.40, 0.430), (-0.40, 0.430)), "Dark", 0.003, (16, 6), 0.06)
    for k in range(4):
        zz = 0.322 + k * 0.028
        b.seam(part, "front", f((-0.40, zz), (0.40, zz)), 0.006, "GlossBlack", 0.008)
    for k in range(15):
        y = -0.385 + k * 0.055
        b.seam(part, "front", f((y, 0.31), (y, 0.42)), 0.005, "GlossBlack", 0.007)
    b.seam(part, "front", f((-0.62, 0.262), (0.62, 0.262)), 0.026, "Dark", 0.016)
    h = b.hit("front", 0.0, Z(0.648), 0.012)
    part.transformed(truck.along_x(h[0].x, 0.0, h[0].z), lambda: part.lathe([(0.048, -0.01), (0.048, 0.004), (0.040, 0.010), (0.034, 0.006), (0.0, 0.009)], "Metal", 28))
    h = b.hit("front", 0.0, Z(0.505), 0.0)
    part.box((h[0].x + 0.012, 0.0, h[0].z), (0.014, 0.42, 0.135), "Dark")
    part.box((h[0].x + 0.016, 0.0, h[0].z), (0.014, 0.40, 0.115), "GlossWhite")
    part.box((h[0].x + 0.0235, 0.0, h[0].z + 0.045), (0.002, 0.40, 0.024), "GlossBlue")
    plate_text(part, h[0].x + 0.0235, h[0].z - 0.012, 1)
    # traseira: tampa, placa, emblema, para-choque e escapamento
    b.seam(part, "rear", f((-0.63, 0.96), (-0.60, 0.64), (-0.54, 0.585), (0.54, 0.585), (0.60, 0.64), (0.63, 0.96)), 0.008)
    h = b.hit("rear", 0.0, Z(0.70), 0.0)
    b.decal(part, "rear", f((-0.27, 0.625), (0.27, 0.625), (0.27, 0.775), (-0.27, 0.775)), slot, 0.001, (8, 4), 0.08)
    part.box((h[0].x - 0.010, 0.0, h[0].z), (0.014, 0.40, 0.115), "GlossWhite")
    part.box((h[0].x - 0.0175, 0.0, h[0].z + 0.045), (0.002, 0.40, 0.024), "GlossBlue")
    plate_text(part, h[0].x - 0.0175, h[0].z - 0.012, -1)
    b.seam(part, "rear", f((-0.25, 0.80), (0.25, 0.80)), 0.020, "Metal", 0.010)
    h = b.hit("rear", 0.0, Z(0.88), 0.006)
    part.transformed(Matrix.Translation(h[0]) @ Matrix.Rotation(math.radians(-90), 4, "Y"), lambda: part.lathe([(0.042, -0.01), (0.042, 0.004), (0.034, 0.008), (0.0, 0.006)], "Metal", 28))
    b.decal(part, "rear", f((-0.60, 0.265), (0.60, 0.265), (0.52, 0.360), (-0.52, 0.360)), "Dark", 0.004, (16, 4), 0.05)
    for s in ((-1, 1) if suv else (-1,)):
        part.tube((0.10, s * 0.44, Z(0.245)), (0.35, s * 0.44, Z(0.245)), 0.032, "Metal", 20)
        part.tube((0.12, s * 0.44, Z(0.245)), (0.125, s * 0.44, Z(0.245)), 0.028, "Dark", 16, caps=True)
        part.tube((0.335, s * 0.44, Z(0.245)), (0.355, s * 0.44, Z(0.245)), 0.034, "Dark", 16, caps=True)
    if suv:
        for s in (-1, 1):
            pts = [b.hit("top", X(x), s * 0.555, o)[0] for x, o in ((0.78, 0.0), (0.88, 0.040), (1.5, 0.048), (2.3, 0.042), (2.46, 0.0))]
            part.sweep(pts, [0.016] * 5, "Metal", sides=10)


def plate_text(part, x, z, way):
    """Os sete caracteres da placa, sugeridos por blocos."""
    for k in range(7):
        y = (-0.155 + k * 0.051 + (0.008 if k > 2 else 0.0))
        part.box((x, y * way, z), (0.002, 0.030, 0.058), "GlossBlack")
        if k % 2 == 0:
            part.box((x + 0.0006 * way, y * way, z + (0.010 if k % 4 else -0.008)), (0.002, 0.012, 0.016), "GlossWhite")


def van(part, slot="GlossWhite", band="Livery"):
    """Furgão de telemetria: teto alto, porta de correr, portas traseiras e a faixa da empresa."""
    b = Body(VAN)
    b.build(part, slot)
    wheels_and_arches(part, b, 0, "Dark")

    def sides(s):
        v = ("side", s)
        b.decal(part, v, [(3.52, 1.215), (4.72, 1.185), (4.12, 2.02), (3.52, 2.06)], "GlossBlack", 0.003, (16, 8), 0.04)
        b.decal(part, v, [(3.57, 1.250), (4.60, 1.225), (4.085, 1.980), (3.57, 2.020)], "Glass", 0.006, (16, 8), 0.05)
        b.seam(part, v, [(4.28, 1.24), (4.28, 1.70)], 0.016, "GlossBlack", 0.009)
        b.seam(part, v, [(3.46, 2.18), (3.46, 0.44), (3.50, 0.38), (4.22, 0.38), (4.30, 0.50), (4.36, 0.80), (4.66, 1.16), (4.74, 1.17)])
        b.seam(part, v, [(3.40, 2.20), (3.40, 0.42), (2.06, 0.42), (2.06, 2.20), (3.40, 2.20)])
        b.seam(part, v, [(0.30, 1.42), (2.06, 1.42)], 0.022, "Dark", 0.006)                  # trilho da porta
        b.decal(part, v, [(0.10, 0.98), (4.34, 0.98), (4.34, 1.12), (0.10, 1.12)], band, 0.003, (50, 2), 0.0)
        b.decal(part, v, [(0.10, 0.93), (4.32, 0.93), (4.32, 0.955), (0.10, 0.955)], "Accent", 0.003, (50, 1), 0.0)
        b.seam(part, v, [(1.46, 0.52), (4.22, 0.52)], 0.070, "Dark", 0.012)
        b.seam(part, v, [(0.12, 0.52), (0.54, 0.52)], 0.070, "Dark", 0.012)
        for x0, x1, z in ((0.24, 1.92, 1.56), (0.24, 1.92, 2.12), (2.16, 3.30, 1.56), (2.16, 3.30, 2.12)):      # painéis estampados
            b.seam(part, v, [(x0, z), (x1, z)], 0.018, slot, 0.006)
        for x0 in (3.56, 3.16):
            b.decal(part, v, [(x0, 1.155), (x0 + 0.18, 1.155), (x0 + 0.18, 1.205), (x0, 1.205)], "Dark", 0.008, (6, 3), 0.2)
            h0, h1 = b.hit(v, x0 + 0.01, 1.182, 0.030), b.hit(v, x0 + 0.17, 1.182, 0.030)
            part.sweep([h0[0] - h0[1] * 0.02, h0[0].lerp(h1[0], 0.15), h0[0].lerp(h1[0], 0.85), h1[0] - h1[1] * 0.02], [0.010, 0.013, 0.013, 0.010], "Dark", sides=8)
        mirror(part, b, 4.52, 1.24, s, "Dark", big=True)
        c = ("corner", 1, s)
        b.decal(part, c, [(-0.30, 0.74), (0.26, 0.80), (0.16, 1.00), (-0.30, 0.93)], "GlossBlack", 0.003, (14, 7), 0.09)
        b.seam(part, c, [(-0.27, 0.76), (0.0, 0.785), (0.23, 0.815)], 0.014, "LightPanel", 0.007, 0.02)
        for a, z, r in ((-0.17, 0.845, 0.045), (-0.02, 0.870, 0.045), (0.11, 0.895, 0.030)):
            h = b.hit(c, a, z, 0.006)
            if h:
                lamp(part, h[0], (h[1] + Vector((1.2, 0, 0))).normalized(), r)
        c = ("corner", -1, s)
        b.decal(part, c, [(-0.10, 0.92), (0.08, 0.92), (0.08, 1.46), (-0.10, 1.46)], "GlossRed", 0.005, (5, 12), 0.10)
        b.decal(part, c, [(-0.09, 1.06), (0.07, 1.06), (0.07, 1.14), (-0.09, 1.14)], "GlossWhite", 0.008, (4, 3), 0.1)
        b.decal(part, c, [(-0.09, 1.17), (0.07, 1.17), (0.07, 1.25), (-0.09, 1.25)], "Accent", 0.008, (4, 3), 0.1)
        # portas traseiras: cada folha com o seu vidro, dobradiças e a fresta
        b.decal(part, "rear", [(s * 0.07, 1.52), (s * 0.68, 1.52), (s * 0.63, 2.10), (s * 0.07, 2.12)], "GlossBlack", 0.003, (10, 8), 0.06)
        b.decal(part, "rear", [(s * 0.10, 1.56), (s * 0.64, 1.56), (s * 0.60, 2.06), (s * 0.10, 2.08)], "Glass", 0.006, (10, 8), 0.07)
        b.seam(part, "rear", [(s * 0.80, 0.66), (s * 0.80, 1.60), (s * 0.73, 2.22), (0.0, 2.25)], 0.008)
        for z in (0.80, 1.50):
            h = b.hit("rear", s * 0.79, z, 0.010)
            part.box(h[0], (0.03, 0.06, 0.10), "Dark")
    both(sides)
    b.seam(part, "rear", [(0.0, 0.66), (0.0, 2.25)], 0.009)
    b.seam(part, "rear", [(-0.82, 0.64), (0.82, 0.64)], 0.009)
    b.seam(part, "rear", [(-0.80, 0.54), (0.80, 0.54)], 0.16, "Dark", 0.012)                 # degrau do para-choque
    b.decal(part, "top", [(4.16, -0.755), (4.84, -0.775), (4.84, 0.775), (4.16, 0.755)], "GlossBlack", 0.003, (14, 18), 0.03)
    b.decal(part, "top", [(4.20, -0.710), (4.81, -0.730), (4.81, 0.730), (4.20, 0.710)], "Glass", 0.006, (14, 18), 0.04)
    for y in (-0.16, 0.46):
        h0, h1 = b.hit("top", 4.85, y + 0.12, 0.020), b.hit("top", 4.74, y - 0.42, 0.016)
        part.beam(h0[0], h1[0], 0.016, "Dark")
    b.seam(part, "top", [(4.98, -0.74), (4.96, 0.0), (4.98, 0.74)], 0.008)
    for s in (-1, 1):
        b.seam(part, "top", [(4.98, s * 0.74), (5.46, s * 0.66)], 0.008)
    b.decal(part, "front", [(-0.48, 0.70), (0.48, 0.70), (0.52, 0.86), (-0.52, 0.86)], "GlossBlack", 0.003, (18, 6), 0.06)
    for z in (0.725, 0.755, 0.785, 0.815, 0.842):
        b.seam(part, "front", [(-0.46, z), (0.46, z)], 0.010, "Metal", 0.008)
    b.decal(part, "front", [(-0.66, 0.43), (0.66, 0.43), (0.66, 0.60), (-0.66, 0.60)], "Dark", 0.004, (18, 5), 0.05)
    h = b.hit("front", 0.0, 0.785, 0.014)
    part.transformed(truck.along_x(h[0].x, 0.0, h[0].z), lambda: part.lathe([(0.060, -0.01), (0.060, 0.005), (0.048, 0.011), (0.0, 0.008)], "Metal", 28))
    h = b.hit("front", 0.0, 0.635, 0.0)
    part.box((h[0].x + 0.014, 0.0, h[0].z), (0.014, 0.40, 0.115), "GlossWhite")
    plate_text(part, h[0].x + 0.0215, h[0].z - 0.010, 1)
