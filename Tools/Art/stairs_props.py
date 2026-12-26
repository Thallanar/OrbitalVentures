"""O acesso ao alto dos tanques, como nas refinarias: a espiral sobe por fora, com um descanso no meio, chega a um patamar, e dali se anda até a plataforma do
topo. Nas esferas, o último trecho é um lance reto por cima da calota; nos cilindros, uma passarela em volta do telhado e outra até o centro.

O corrimão é uma linha só: sobe pelo lado de fora, contorna os patamares e a plataforma e desce pelo lado de dentro. Assim ele não tem como acabar no meio do
caminho. Toda escada nova de tanque sai daqui."""

import math

from mathutils import Vector

from launchpad_params import DECK_Z as D

TAU, UP = 2 * math.pi, Vector((0, 0, 1))
W = 0.90                            # a largura da escada


def handrail(part, line, step=1.05, loop=False):
    """O guarda-corpo ao longo de `line` (os pontos do piso): as duas barras, contínuas, e os montantes."""
    pts = [Vector(line[0])]
    for p in line[1:]:
        if (Vector(p) - pts[-1]).length > 0.02:
            pts.append(Vector(p))
    for h, r in ((0.55, 0.018), (1.05, 0.023)):
        part.sweep([p + UP * h for p in pts], [r] * len(pts), "Accent", sides=8, cap=True)
    posts, far = [pts[0]], 0.0
    for a, b in zip(pts, pts[1:]):
        L = (b - a).length
        while far + L >= step:
            t = (step - far) / L
            a = a.lerp(b, t)
            L = (b - a).length
            far = 0.0
            posts.append(a)
        far += L
    posts.append(pts[-1])
    for p in posts:
        part.tube(p - UP * 0.10, p + UP * 1.06, 0.021, "Accent", 10, caps=True)


def sector(part, x, y, r0, r1, a0, a1, z):
    """Piso de grade em forma de setor de anel: as duas beiras, as barras em leque e o reforço."""
    for a, b in ((r0, r0 + 0.035), (r1 - 0.035, r1)):
        part.lathe([(a, z - 0.10), (b, z - 0.10), (b, z), (a, z), (a, z - 0.10)], "Metal", 160, theta0=a0, theta1=a1, offset=(x, y), smooth=False)
    m = (r0 + r1) / 2
    part.lathe([(m - 0.02, z - 0.06), (m + 0.02, z - 0.06), (m + 0.02, z - 0.012), (m - 0.02, z - 0.012), (m - 0.02, z - 0.06)], "Metal", 160, theta0=a0, theta1=a1, offset=(x, y), smooth=False)
    n = max(3, round((a1 - a0) * r1 / 0.075))
    for k in range(n + 1):
        a = a0 + (a1 - a0) * k / n
        part.box((x + m * math.cos(a), y + m * math.sin(a), z - 0.022), (r1 - r0 - 0.02, 0.030 if k in (0, n) else 0.008, 0.044 if 0 < k < n else 0.10), "Metal", rotation_z=a)


def disc(part, x, y, R, z):
    """Piso redondo de grade, com o aro."""
    part.lathe([(R - 0.04, z - 0.12), (R, z - 0.12), (R, z), (R - 0.04, z), (R - 0.04, z - 0.12)], "Metal", 64, offset=(x, y), smooth=False)
    n = round(2 * R / 0.09)
    for k in range(1, n):
        v = -R + 2 * R * k / n
        part.box((x, y + v, z - 0.022), (2 * math.sqrt(R * R - v * v) - 0.04, 0.008, 0.044), "Metal")
    for v in (-0.62 * R, 0.0, 0.62 * R):
        part.box((x + v, y, z - 0.075), (0.05, 2 * math.sqrt(R * R - v * v) - 0.04, 0.09), "Metal")


def spiral(part, x, y, ri, z0, z1, a0, hold, rise=0.20):
    """A espiral de raio interno `ri`, de `z0` a `z1`, com um descanso no meio se subir mais de 6 m. `hold(z)`: o raio do tanque naquela altura, para as
    mãos-francesas, ou None onde ela precisa de pés até o chão. Devolve o ângulo em que chega e os pontos do piso dos dois lados."""
    ro, n = ri + W, max(2, round((z1 - z0) / rise))
    da, rest = 0.27 / (ri + W / 2), 1.15 / (ri + W / 2)
    at = lambda r, a, z: Vector((x + r * math.cos(a), y + r * math.sin(a), z))  # noqa: E731
    a, mid = a0, n // 2 if z1 - z0 > 6.0 else -1
    inner, outer, steps = [at(ri, a, z0)], [at(ro, a, z0)], []
    for k in range(1, n + 1):
        z = z0 + (z1 - z0) * k / n
        a += da
        steps.append((a, z))
        inner.append(at(ri, a, z))
        outer.append(at(ro, a, z))
        if k < n:                               # o último degrau é o próprio patamar
            c = (ri + ro) / 2
            for j in range(5):                  # degrau de grade, com o focinho pintado
                b = a - da / 2 + da * 1.10 * (j - 2) / 5
                part.box(at(c, b, z - 0.018), (W - 0.03, 0.010, 0.036), "Metal", rotation_z=b)
            for q in (ri + 0.02, ro - 0.02):
                part.beam(at(q, a - da * 1.06, z - 0.018), at(q, a + 0.02 * da, z - 0.018), 0.008, "Metal", height=0.05)
            part.box(at(c, a - da * 1.04, z - 0.014), (W - 0.03, 0.035, 0.036), "Accent", rotation_z=a - da)
        if k == mid:
            b = a + rest
            sector(part, x, y, ri, ro, a, b, z)
            for line, r in ((inner, ri), (outer, ro)):
                line += [at(r, a + rest * j / 5, z) for j in range(1, 6)]
            steps.append((b, z))
            a = b
    for line in (inner, outer):                 # as longarinas, chapas em pé
        for p, q in zip(line, line[1:]):
            part.beam(p - UP * 0.07, q - UP * 0.07, 0.016, "Metal", height=0.25)
    last = -99.0
    for k, (b, z) in enumerate(steps):
        if (b - last) * ri < 1.75 or z < z0 + 0.9:
            continue
        last, r = b, hold(z)
        if r is not None:                       # a mão-francesa, do tanque à longarina de fora
            part.beam(at(r - 0.02, b, z - 0.24), at(ro - 0.02, b, z - 0.24), 0.07, "Metal", height=0.09)
            low = hold(z - 0.95) or r
            part.beam(at(low - 0.02, b, z - 0.95 if hold(z - 0.95) else z - 0.60), at(ro - 0.15, b, z - 0.27), 0.055, "Metal")
        else:
            for q in (ri + 0.03, ro - 0.03):
                p = at(q, b, z - 0.12)
                part.box((p.x, p.y, z0 + 0.008), (0.20, 0.20, 0.016), "Metal", rotation_z=b)
                for c in (-0.07, 0.07):
                    part.tube((p.x + c, p.y + c, z0 + 0.01), (p.x + c, p.y + c, z0 + 0.045), 0.012, "Dark", 6, caps=True, smooth=False)
                part.tube((p.x, p.y, z0 + 0.01), p, 0.045, "Metal", 14, caps=True)
            part.beam(at(ri + 0.03, b, z - 0.24), at(ro - 0.03, b, z - 0.24), 0.06, "Metal", height=0.08)
    return a, inner, outer


def sphere_access(part, x, y, zc, r, R, a0, valves=3, tilt=50.0):
    """A escada de uma esfera de raio `r` e centro em `zc`, até a plataforma de raio `R` no alto. O lance reto corre paralelo à calota, sem encostar nela.
    Devolve a altura do piso da plataforma."""
    phi, clear, w = math.radians(tilt), 0.44, 0.84
    ri = r + 0.72
    line = lambda X: zc + (r + clear - X * math.cos(phi)) / math.sin(phi)  # noqa: E731 — a tangente à esfera, afastada `clear`
    z1, zd = line(ri), line(R)
    skin = lambda z: math.sqrt(r * r - (z - zc) ** 2) if z > zc - 0.30 * r else None  # noqa: E731
    al, inner, outer = spiral(part, x, y, ri, D, z1, a0, skin)
    ro = ri + W
    half = math.asin(w / 2 / ri)
    a1 = al + 1.55 / ri                         # onde o patamar acaba; o lance reto sai da beira de dentro, encostado no fim dele
    am = a1 - half
    at = lambda q, a, z: Vector((x + q * math.cos(a), y + q * math.sin(a), z))  # noqa: E731
    e, t = Vector((math.cos(am), math.sin(am), 0)), Vector((-math.sin(am), math.cos(am), 0))
    o = Vector((x, y, 0))
    on = lambda X, off, z: o + e * X + t * off + UP * z  # noqa: E731
    sector(part, x, y, ri - 0.02, ro, al, a1, z1)
    for a in (al + 0.02, am, a1 - 0.01):        # o patamar, preso na esfera por três mãos-francesas
        q = skin(z1 - 0.16)
        part.beam(at(q - 0.02, a, z1 - 0.16), at(ro - 0.03, a, z1 - 0.16), 0.08, "Metal", height=0.12)
        part.beam(at(skin(z1 - 1.5) - 0.02, a, z1 - 1.5), at(ro - 0.25, a, z1 - 0.20), 0.07, "Metal")
    # o lance reto
    n = max(3, round((zd - z1) / 0.20))
    g = (ri - R) / n
    for k in range(1, n):
        X, z = ri - (k - 0.5) * g, z1 + (zd - z1) * k / n
        for j in range(5):
            part.beam(on(X + g * 0.55 * (j - 2) / 2.3, -w / 2 + 0.02, z - 0.018), on(X + g * 0.55 * (j - 2) / 2.3, w / 2 - 0.02, z - 0.018), 0.010, "Metal", height=0.036)
        for s in (-1, 1):                       # as abas do degrau, parafusadas nas longarinas
            part.beam(on(X - g * 0.56, s * (w / 2 - 0.014), z - 0.06), on(X + g * 0.58, s * (w / 2 - 0.014), z - 0.06), 0.014, "Metal", height=0.12)
        part.beam(on(X + g * 0.56, -w / 2 + 0.02, z - 0.014), on(X + g * 0.56, w / 2 - 0.02, z - 0.014), 0.035, "Accent", height=0.036)
    for s in (-1, 1):
        part.beam(on(ri + 0.02, s * w / 2, z1 - 0.03), on(R - 0.02, s * w / 2, zd - 0.03), 0.016, "Metal", height=0.27)
        for X in (ri - 0.28 * (ri - R), ri - 0.60 * (ri - R)):          # os apoios, perpendiculares à chapa
            p = on(X, s * (w / 2 - 0.01), line(X) - 0.10)
            c = Vector((x, y, zc))
            part.tube(p, c + (p - c).normalized() * (r - 0.02), 0.032, "Metal", 12, caps=True)
    # a plataforma do alto, sobre pernas
    disc(part, x, y, R, zd)
    for k in range(6):
        a = am + TAU * (k + 0.5) / 6
        q = 0.80 * R
        zs = zc + math.sqrt(r * r - q * q)
        part.tube(at(q, a, zs - 0.03), at(q, a, zd - 0.06), 0.045, "Metal", 14, caps=True)
        part.lathe([(0.0, zs - 0.04), (0.12, zs - 0.04), (0.12, zs + 0.03), (0.0, zs + 0.03)], "Metal", 18, offset=at(q, a, 0).xy[:], smooth=False)
    import pad_props as G  # noqa: PLC0415 — ele importa este arquivo
    for k in range(valves):                     # as válvulas de alívio: o cano sobe da esfera e atravessa o piso
        a = am + math.pi + (k - (valves - 1) / 2) * 1.5
        q = 0.45 * R
        p = at(q, a, 0)
        part.tube((p.x, p.y, zc + math.sqrt(r * r - q * q) - 0.03), (p.x, p.y, zd + 0.02), 0.07, "Metal", 18, caps=True)
        G.valve(part, p.x, p.y, zd, 0.85, 0.075)
    # o corrimão, numa linha só
    d = math.asin(w / 2 / (R - 0.03))
    Xt = (R - 0.03) * math.cos(d)
    arc = lambda q, b, c, z, m: [at(q, b + (c - b) * k / m, z) for k in range(m + 1)]  # noqa: E731
    path = outer[:-1] + arc(ro - 0.02, al, a1 - 0.004, z1, 8) + [at(ri + 0.25, a1 - 0.004, z1)]
    path += [on(ri, w / 2, z1), on(R, w / 2, zd - 0.02), on(Xt, w / 2, zd)]
    path += arc(R - 0.03, am + d, am + TAU - d, zd, 40)
    path += [on(Xt, -w / 2, zd), on(R, -w / 2, zd - 0.02), on(ri, -w / 2, z1)]
    b0 = am - half
    path += (arc(ri + 0.02, b0, al, z1, 4) if b0 - al > 0.02 else []) + inner[:-1][::-1]
    handrail(part, path)
    return zd


def tank_access(part, x, y, r, zt, a0, slope, hub, gap=0.24, roof=None):
    """A escada de um tanque cilíndrico de raio `r`, cujo telhado começa em `zt` e sobe `slope` por metro até o centro, onde há uma saída de raio `hub`:
    a espiral, o patamar na altura do telhado, a passarela em volta e a que vai até o centro. Num tanque de cúpula, `roof(q)` dá a altura dela a `q` do
    centro, e o último trecho vira uma escada que acompanha a curva."""
    top = roof or (lambda q: zt + slope * (r - q))
    ri, zw = r + gap, max(zt + 0.22, top(r - 0.95) + 0.12) if roof else zt + 0.22
    al, inner, outer = spiral(part, x, y, ri, D, zw, a0, lambda z: r)
    a1 = al + 1.30 / ri
    at = lambda q, a, z: Vector((x + q * math.cos(a), y + q * math.sin(a), z))  # noqa: E731
    rw = r - 0.95                               # a beira de dentro da passarela
    sector(part, x, y, r - 0.02, ri + W, al, a1, zw)
    for a in (al + 0.015, a1 - 0.015):
        part.beam(at(r - 0.02, a, zw - 0.16), at(ri + W - 0.03, a, zw - 0.16), 0.08, "Metal", height=0.12)
        part.beam(at(r - 0.02, a, zw - 1.35), at(ri + W - 0.25, a, zw - 0.20), 0.07, "Metal")
    sector(part, x, y, rw, r, 0.0, TAU, zw)
    n = 28
    for k in range(n):                          # os pés da passarela, no telhado
        a = TAU * k / n
        for q in (rw + 0.05, r - 0.06):
            p = at(q, a, 0)
            part.box((p.x, p.y, (top(q) + zw - 0.08) / 2 - 0.02), (0.06, 0.06, max(zw - 0.08 - top(q), 0.0) + 0.06), "Metal", rotation_z=a)
    # a passarela até o centro: segue a inclinação, com sarrafos, e acaba num anel em volta da saída
    am, w = (al + a1) / 2, 0.80
    e, t = Vector((math.cos(am), math.sin(am), 0)), Vector((-math.sin(am), math.cos(am), 0))
    rc = hub + 0.95
    zr = top(rc) + 0.22
    on = lambda X, off, z: Vector((x, y, 0)) + e * X + t * off + UP * z  # noqa: E731
    d = math.asin(w / 2 / rc)
    Xc = rc * math.cos(d)
    lift = (lambda X: top(X) + 0.12 + 0.10 * (rw - X) / (rw - Xc)) if roof else (lambda X: zw + (zr - zw) * (rw - X) / (rw - Xc))  # noqa: E731
    bends = 14 if roof else 1
    way = [rw + (Xc - rw) * k / bends for k in range(bends + 1)]
    for s in (-1, 1):
        for a_, b_ in zip(way, way[1:]):
            part.beam(on(a_ + 0.03, s * w / 2, lift(a_) - 0.05), on(b_ - 0.03, s * w / 2, lift(b_) - 0.05), 0.02, "Metal", height=0.12)
    m = round((rw - Xc) / (0.24 if roof else 0.10))
    for k in range(m + 1):
        X = rw + (Xc - rw) * k / m
        for j in range(5 if roof else 1):       # na cúpula, degraus de grade; no telhado raso, sarrafos
            part.beam(on(X + 0.045 * j, -w / 2, lift(X) - 0.02), on(X + 0.045 * j, w / 2, lift(X) - 0.02), 0.012, "Metal", height=0.04)
    for k in range(5):
        X = rw + (Xc - rw) * (k + 0.5) / 5
        for s in (-1, 1):
            p = on(X, s * (w / 2 - 0.02), 0)
            zs = top(X)
            part.box((p.x, p.y, (zs + lift(X) - 0.04) / 2 - 0.02), (0.05, 0.05, lift(X) - 0.04 - zs + 0.06), "Metal", rotation_z=am)
    sector(part, x, y, hub + 0.02, rc, 0.0, TAU, zr)
    for k in range(8):
        a = am + TAU * (k + 0.5) / 8
        p = at(rc - 0.08, a, 0)
        zs = top(rc - 0.08)
        part.box((p.x, p.y, (zs + zr - 0.08) / 2 - 0.02), (0.06, 0.06, zr - 0.08 - zs + 0.06), "Metal", rotation_z=a)
    arc = lambda q, b, c, z, k_: [at(q, b + (c - b) * k / k_, z) for k in range(k_ + 1)]  # noqa: E731
    ro = ri + W
    handrail(part, outer[:-1] + arc(ro - 0.02, al, a1, zw, 6) + [at(r - 0.03, a1, zw)] + arc(r - 0.03, a1, al + TAU, zw, 90) + inner[:-1][::-1])
    dw = math.asin(w / 2 / rw)                  # por dentro: a beira da passarela, a ida ao centro, a volta na saída e a volta à beira
    handrail(part, arc(rw + 0.02, am - dw - TAU + 2 * dw, am - dw, zw, 90)[::1] + [on(X, -w / 2, lift(X)) for X in way[1:-1]] + [on(Xc, -w / 2, zr)] + arc(rc - 0.02, am - d, am + d - TAU, zr, 28) + [on(Xc, w / 2, zr)] + [on(X, w / 2, lift(X)) for X in way[1:-1][::-1]] + [on(rw * math.cos(dw), w / 2, zw)])
    return zw
