"""O casco e as peças comuns das naves em forma de jacaré (o Jacaré-açu e o Teiú): a pele de seção quase retangular com a barriga de telhas, as placas da
couraça, as janelas, a porta, o encaixe da barriga com as portas de telhas e o adaptador do foguete.

As medidas vêm do arquivo de medidas da nave, escolhido por `use(params)` antes de gerar cada peça. Ele precisa de: POWER, HALF, TOP, BOTTOM, REF_Z (uma
altura no trecho reto), section(z), point(z, t, off, scale), TILE_Z, TILE_COLS, as medidas do vão (BAY_*, DOOR_*, RING_*), FACE_X, RIM, BASE_RING, HATCH,
HATCH_LIFT e hatch_frame(). +Z é o focinho, a barriga é +X e o dorso é −X.
"""

import math

from mathutils import Matrix, Vector

import build_hangar as B
import ship_props as X
from lab_props import solid_lathe

PI, TAU = math.pi, 2 * math.pi
polar = X.polar
Tr = Matrix.Translation
P = None
BELLY = BACK = FULL = BAY_T = ()                    # os ângulos das telhas, do dorso e da volta toda, e as bordas do vão da barriga
PLATES, WINDOWS = [], []        # o que já foi posto na pele, para a conferência de que nada atravessa uma placa da couraça


def use(params):
    """Escolhe a nave: as medidas e os ângulos que dependem delas."""
    global P, BELLY, BACK, FULL, BAY_T
    if P is params:
        return
    P = params
    BELLY, BACK = arcs(P.TILE_COLS, -PI / 2, PI / 2), arcs(72, PI / 2, 3 * PI / 2)
    FULL = arcs(144, 0.0, TAU)
    BAY_T = (BELLY[P.TILE_COLS // 2 - P.BAY_COLS // 2], BELLY[P.TILE_COLS // 2 + P.BAY_COLS // 2])


def R(a, ax):
    return Matrix.Rotation(math.radians(a), 4, ax)


def at(z, t, off=0.0, scale=1.0):
    return Vector(P.point(z, t, off, scale))


def bay_span(axis, value, z=0.0, scale=0.90):
    """De onde a onde vai, na placa funda dos motores, a reta em que a coordenada `axis` (0 = X, 1 = Y) vale `value`: de parede a parede."""
    ring = [at(z, t, 0, scale) for t in FULL]
    o = 1 - axis
    cuts = [a[o] + (b[o] - a[o]) * (value - a[axis]) / (b[axis] - a[axis]) for a, b in zip(ring, ring[1:]) if (a[axis] - value) * (b[axis] - value) < 0]
    return min(cuts), max(cuts)


def surf(z, t):
    """A matriz de um ponto da pele: +X para fora, +Y em volta, +Z para o focinho."""
    up = (at(z + 0.02, t) - at(z - 0.02, t)).normalized()
    around = (at(z, t + 0.004) - at(z, t - 0.004)).normalized()
    out = around.cross(up).normalized()
    m = Matrix((out, up.cross(out), up)).transposed().to_4x4()
    m.translation = at(z, t)
    return m


def flat(_):
    """O "raio do casco" para as peças do ship_props postas por surf(): a origem já está na pele."""
    return 0.0


def rail(p, pts, out, off=0.07, r=0.014):
    """O corrimão do ship_props, com um botão em cada ponta: o tubo dele é aberto, e de perto se via por dentro."""
    X.handrail(p, pts, out, off=off, r=r)
    tops = [Vector(q) + Vector(out(Vector(q))).normalized() * off for q in pts]
    for a, b in ((tops[0], tops[1]), (tops[-1], tops[-2])):
        d = (a - b).normalized()
        disc(p, a - d * 0.012, d, r * 1.5, 0.022, "Metal", 14)


def disc(p, base, d, r, h, slot, seg=28):
    """Um cilindro curto com as tampas de quina viva, da `base` para `d`."""
    d = Vector(d).normalized()
    p.transformed(Tr(base) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4(), lambda: solid_lathe(p, [(0.0, 0.0), (r, 0.0), (r, h * 0.8), (r * 0.9, h), (0.0, h)], slot, seg))


def drum(p, a, b, r, slot, seg=36):
    """O tambor de uma junta, de `a` até `b`, com as quinas chanfradas e as tampas planas: o tubo com tampas do artlib sai liso, e parece uma bola."""
    a, b = Vector(a), Vector(b)
    d, L = (b - a).normalized(), (b - a).length
    c = min(r * 0.12, L * 0.2)
    p.transformed(Tr(a) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4(), lambda: solid_lathe(p, [(0.0, 0.0), (r - c, 0.0), (r, c), (r, L - c), (r - c, L), (0.0, L)], slot, seg))


def sheet(p, rows, slot, out, smooth=True, panel=0.0):
    """Uma grade de pontos virada para `out` (um vetor)."""
    i, j = min(len(rows) // 2, len(rows) - 2), min(len(rows[0]) // 2, len(rows[0]) - 2)
    n = (Vector(rows[i][j + 1]) - Vector(rows[i][j])).cross(Vector(rows[i + 1][j]) - Vector(rows[i][j]))
    if n.dot(Vector(out)) < 0:
        rows = [list(r)[::-1] for r in rows]
    p.grid(rows, slot, [[(panel, 0.0)] * len(rows[0])] * len(rows), smooth)


def arcs(n, t0, t1, z=None):
    """n + 1 ângulos de t0 a t1 com passos iguais ao longo da pele: a superelipse aperta os pontos nos cantos."""
    z = P.REF_Z if z is None else z
    m = 2000
    ts = [t0 + (t1 - t0) * k / m for k in range(m + 1)]
    s = [0.0]
    for a, b in zip(ts, ts[1:]):
        s.append(s[-1] + (at(z, a) - at(z, b)).length)
    out, i = [], 0
    for k in range(n + 1):
        want = s[-1] * k / n
        while i < m and s[i] < want - 1e-9:
            i += 1
        out.append(ts[i])
    return out


def tiles(p, z0, z1, cols, rng, gap=0.02):
    """Uma fileira de telhas da barriga, curvas como ela, entre as alturas z0 e z1."""
    d = (z1 - z0) * gap
    for ta, tb in cols:
        e = (tb - ta) * 0.025
        tt = [ta + e + (tb - ta - 2 * e) * k / 3 for k in range(4)]
        p.grid([[at(z, t, 0.014) for t in tt] for z in (z0 + d, (z0 + z1) / 2, z1 - d)], "GlossBlack", [[(rng.random(), 0.0)] * 4] * 3)


def rows_of(z0, z1):
    """As alturas da pele de um trecho: duas por fileira de telhas."""
    n = 2 * round((z1 - z0) / P.TILE_Z)
    return [z0 + (z1 - z0) * k / n for k in range(n + 1)]


def belly_skin(p, z0, z1, bay):
    """A pele preta da barriga, com o vão do encaixe aberto. `bay`: o meio do vão."""
    zs = rows_of(z0, z1)
    belly = arcs(2 * P.TILE_COLS, -PI / 2, PI / 2)
    i0 = round((bay - z0) / P.TILE_Z) - P.BAY_ROWS // 2                      # a primeira fileira de telhas do vão
    i1, j0, j1 = i0 + P.BAY_ROWS, P.TILE_COLS - P.BAY_COLS, P.TILE_COLS + P.BAY_COLS
    for za, zb, ja, jb in ((0, 2 * i0, 0, 2 * P.TILE_COLS), (2 * i1, len(zs) - 1, 0, 2 * P.TILE_COLS), (2 * i0, 2 * i1, 0, j0), (2 * i0, 2 * i1, j1, 2 * P.TILE_COLS)):
        p.grid([[at(z, t) for t in belly[ja:jb + 1]] for z in zs[za:zb + 1]], "Dark")


def belly_tiles(p, z0, z1, rng, bay):
    """As telhas da barriga, que contornam o vão, e o vão."""
    rows = round((z1 - z0) / P.TILE_Z)
    i0 = round((bay - z0) / P.TILE_Z) - P.BAY_ROWS // 2
    cols = list(zip(BELLY, BELLY[1:]))
    m0, m1 = P.TILE_COLS // 2 - P.BAY_COLS // 2, P.TILE_COLS // 2 + P.BAY_COLS // 2
    for i in range(rows):
        tiles(p, z0 + i * P.TILE_Z, z0 + (i + 1) * P.TILE_Z, cols[:m0] + cols[m1:] if i0 <= i < i0 + P.BAY_ROWS else cols, rng)
    bay_well(p, bay)


def seams(p, z0, z1):
    """As emendas das cavernas no dorso, com os rebites, e as emendas ao comprido."""
    ribs = [z for z in (z0 + 1.25 * k for k in range(1, 20)) if z < z1 - 0.5]
    arc = arcs(60, PI / 2 + 0.03, 3 * PI / 2 - 0.03)
    for z in ribs:                               # as emendas das cavernas, com os rebites dos dois lados
        p.sweep([at(z, t) for t in arc], [0.009] * len(arc), "Metal", sides=6)
        for t in arc[1:-1]:
            for d in (-0.035, 0.035):
                q = at(z + d, t)
                p.tube(q - surf(z, t).col[0].xyz * 0.003, q + surf(z, t).col[0].xyz * 0.005, 0.007, "Metal", 6, caps=True, smooth=False)
    marks = [z0 + 0.02, *ribs, z1 - 0.02]
    for j, (a, b) in enumerate(zip(marks, marks[1:])):       # as emendas ao comprido, desencontradas
        for k in range(8):
            t = arc[round(60 * (k + 0.35 + 0.4 * (j % 2)) / 8)]
            m = max(2, round((b - a) / 0.4) + 1)
            p.sweep([at(a + (b - a) * q / (m - 1), t) for q in range(m)], [0.006] * m, "Metal", sides=6)


def hull(p, z0, z1, rng, bay):
    """A pele de um trecho: a barriga preta com as telhas, o dorso branco com as cavernas, as emendas e os rebites, e o friso entre os dois.
    `bay`: o meio do vão da barriga, que a pele e as telhas contornam."""
    zs = rows_of(z0, z1)
    belly_skin(p, z0, z1, bay)
    p.grid([[at(z, t) for t in BACK] for z in zs], "GlossWhite")
    belly_tiles(p, z0, z1, rng, bay)
    for s in (-1, 1):                            # o friso da junta entre a barriga e o dorso
        p.sweep([at(z, s * PI / 2, 0.004) for z in zs], [0.028] * len(zs), "Metal", sides=8, cap=True)
    seams(p, z0, z1)


def bay_well(p, zc):
    """O vão da barriga: as paredes, o fundo, as gavetas dos lados, para onde as portas correm por baixo do casco, e a coluna onde o anel desliza."""
    B0, hz = P.BOTTOM, P.BAY_ROWS * P.TILE_Z / 2
    ye = at(zc, BAY_T[1]).y
    out = ye + P.DOOR_SIDE + 0.03
    f, sh = B0 - P.BAY_DEPTH, B0 - P.BAY_SHELF
    p.quad([(f, -ye, zc - hz), (f, ye, zc - hz), (f, ye, zc + hz), (f, -ye, zc + hz)], "Metal", normal=(1, 0, 0))
    ts = [BAY_T[0] + (BAY_T[1] - BAY_T[0]) * k / 8 for k in range(9)]
    for s in (-1, 1):
        z = zc + s * hz
        sheet(p, [[(f, at(zc, t).y, z) for t in ts], [at(z, t) for t in ts]], "Body", (0, 0, -s), False)
        p.quad([(f, s * ye, zc - hz), (f, s * ye, zc + hz), (sh, s * ye, zc + hz), (sh, s * ye, zc - hz)], "Body", normal=(0, -s, 0))
        p.quad([(sh, s * ye, zc - hz), (sh, s * ye, zc + hz), (sh, s * out, zc + hz), (sh, s * out, zc - hz)], "Dark", normal=(1, 0, 0))          # a gaveta
        top = P.point(zc, angle_y(s * out))[0]
        p.quad([(sh, s * out, zc - hz), (sh, s * out, zc + hz), (top, s * out, zc + hz), (top, s * out, zc - hz)], "Dark", normal=(0, -s, 0))
        for e in (-1, 1):
            q = [(sh, s * (ye + (out - ye) * k / 6), zc + e * hz) for k in range(7)]
            sheet(p, [q, [P.point(zc + e * hz, angle_y(v[1])) for v in q]], "Dark", (0, 0, -e), False)
            p.box((sh + 0.010, s * (ye + out) / 2, zc + e * (hz - 0.05)), (0.022, out - ye, 0.05), "GlossSilver")                                  # os trilhos
        for dz in (-0.45, 0.0, 0.45):            # as luzes de dentro, e as nervuras das paredes
            p.box((sh - 0.10, s * (ye - 0.012), zc + dz), (0.05, 0.028, 0.20), "LightPanel")
        for dz in (-0.62, 0.62):
            p.box(((f + sh) / 2, s * (ye - 0.02), zc + dz), (sh - f, 0.045, 0.06), "Metal")
    r, h = P.RING_R[0] - 0.012, P.BAY_DEPTH + P.RING_IN - 0.015
    p.transformed(Tr((f, 0, zc)) @ R(90, "Y"), lambda: (solid_lathe(p, [(0.0, -0.01), (r, -0.01), (r, h), (r - 0.07, h), (r - 0.10, h - 0.05), (0.0, h - 0.05)], "GlossSilver", 72),
                                                        solid_lathe(p, [(0.0, h - 0.055), (0.22, h - 0.055), (0.20, h - 0.02), (0.0, h - 0.015)], "GlossWhite", 40),
                                                        [p.tube(polar(0.33, TAU * k / 8, h - 0.06), polar(0.33, TAU * k / 8, h - 0.035), 0.018, "Dark", 6, caps=True, smooth=False) for k in range(8)]))


def angle_y(y):
    """O ângulo t da barriga reta em que a pele tem esse y."""
    return math.asin(math.copysign((abs(y) / P.HALF) ** (P.POWER / 2), y))


def plate(p, z, t, dz, dt, h, slot, kind, rng):
    """Uma placa da couraça, curva como a pele: a aba parafusada, o corpo chanfrado e o topo. `kind`: "agua" (um tanque, com o bocal e a etiqueta),
    "radiador" (com as aletas), "solar" (com as células) ou "escudo"."""
    PLATES.append((z, t, dz, dt))
    Q = lambda u, v, off, k=1.0: at(z + dz * v * k, t + dt * u * k, off)  # noqa: E731
    m = 12
    line = [-1 + 2 * i / m for i in range(m + 1)]
    out = surf(z, t).col[0].xyz
    rings = ((1.0, -0.02), (1.0, 0.045), (0.90, 0.045), (0.76, h - 0.03), (0.70, h))
    for (k0, h0), (k1, h1), s in zip(rings, rings[1:], ("Metal", "Metal", slot, slot)):
        for side in range(4):
            f = {0: lambda w: (w, -1), 1: lambda w: (1, w), 2: lambda w: (w, 1), 3: lambda w: (-1, w)}[side]
            c = f(0)
            away = (Q(c[0], c[1], 0.0) - Q(0, 0, 0.0)).normalized() + out * 0.6
            sheet(p, [[Q(*f(w), h0, k0) for w in line], [Q(*f(w), h1, k1) for w in line]], s, away, True, rng.random() * 0.4)
    sheet(p, [[Q(u, v, h, 0.70) for u in line] for v in line], slot, out, True, rng.random() * 0.5)
    for u, v in [(u, v) for v in (-0.95, 0.95) for u in (-0.84, -0.50, -0.20, 0.20, 0.50, 0.84)] + [(u, v) for u in (-0.95, 0.95) for v in (-0.6, 0.0, 0.6)]:
        q = Q(u, v, 0.045)
        p.tube(q - out * 0.006, q + out * 0.014, 0.017, "Dark", 6, caps=True, smooth=False)
    M = surf(z, t)
    if kind == "agua":                           # o bocal de encher, a etiqueta azul e a alça
        c = Q(0.25, 0.30, h)
        p.tube(c - out * 0.02, c + out * 0.035, 0.07, "Metal", 20, caps=True)
        p.tube(c + out * 0.03, c + out * 0.055, 0.045, "Livery", 16, caps=True)
        sheet(p, [[Q(u, v, h + 0.004) for u in (-0.35, -0.2, -0.05)] for v in (0.20, 0.30, 0.40)], "Livery", out)
        rail(p, [Q(u, -0.32, h - 0.004) for u in (-0.36, 0.0, 0.36)], lambda _: out, off=0.06, r=0.012)
    elif kind == "solar":                        # as células, curvas como o topo, com a moldura
        nu, nv = 5, 7
        for a in range(nu):
            for b in range(nv):
                u0, u1 = (-0.62 + 1.24 * (a + e) / nu for e in (0.03, 0.97))
                v0, v1 = (-0.62 + 1.24 * (b + e) / nv for e in (0.03, 0.97))
                sheet(p, [[Q(u, v, h + 0.005) for u in (u0, (u0 + u1) / 2, u1)] for v in (v0, v1)], "Solar", out, True, rng.random())
        for u in (-0.64, 0.64):
            p.sweep([Q(u, v, h + 0.004) for v in (-0.64, 0.0, 0.64)], [0.010] * 3, "GlossSilver", sides=6, cap=True)
        for v in (-0.64, 0.64):
            p.sweep([Q(u, v, h + 0.004) for u in (-0.64, -0.3, 0.0, 0.3, 0.64)], [0.010] * 5, "GlossSilver", sides=6, cap=True)
    elif kind == "radiador":                     # as aletas ao comprido e os dois coletores
        for u in [-0.58 + 1.16 * k / 8 for k in range(9)]:
            p.sweep([Q(u, v, h + 0.010) for v in (-0.58, 0.0, 0.58)], [0.014] * 3, "GlossWhite", sides=6, cap=True)
        for v in (-0.60, 0.60):
            p.sweep([Q(u, v, h + 0.008) for u in (-0.62, -0.3, 0.0, 0.3, 0.62)], [0.020] * 5, "GlossSilver", sides=8, cap=True)
    return M


def pipes(p, zs, t, off=0.030):
    """O cano que corre pela pele entre as placas de uma fileira, com uma braçadeira em cada vão."""
    n = max(2, round((zs[-1] - zs[0]) / 0.5))
    p.sweep([at(zs[0] + (zs[-1] - zs[0]) * k / n, t, off) for k in range(n + 1)], [0.030] * (n + 1), "GlossSilver", sides=10, cap=True)
    for z, way in ((zs[0], 1), (zs[-1], -1)):    # a luva em cada ponta
        way = way if zs[-1] > zs[0] else -way
        p.tube(at(z - way * 0.015, t, off), at(z + way * 0.075, t, off), 0.044, "Metal", 16, caps=True)


CREST_T, ROWS = 0.17, ((0.52, 0.19, 0.27, 0.72), (1.02, 0.155, 0.17, 0.70))       # a crista: meia largura; as fileiras: ângulo, meia largura, altura, meio comprimento


def armor(p, zs, kind, rng, skip=(99.0, 99.0), extra=True):
    """A couraça de um trecho: a crista do meio, as duas fileiras de cada lado e o cano que as liga."""
    for k, z in enumerate(zs):
        if not (skip[0] < z + 0.75 and z - 0.75 < skip[1]):
            plate(p, z, PI, 0.75, CREST_T, 0.42 if k % 2 else 0.34, "Accent" if k % 3 == 0 else "GlossWhite", "escudo" if k % 3 == 0 else kind, rng)
        for s in (-1, 1):
            for t, dt, h, dz in ROWS if extra else ():
                plate(p, z, PI + s * t, dz, dt, h, "Body" if t > 0.9 and k % 2 else "GlossWhite", kind, rng)
    if extra:
        for s in (-1, 1):
            for t, *_ in ROWS:
                pipes(p, (zs[0] - 0.60, zs[-1] + 0.60), PI + s * t)


def rails(p, zs, dt=0.248):
    """Os corrimãos dos dois lados da crista, por onde se anda do lado de fora."""
    for s in (-1, 1):
        t = PI + s * dt
        p_out = surf(sum(zs) / len(zs), t).col[0].xyz
        rail(p, [at(z, t, 0.0) for z in zs], lambda _: p_out, off=0.09, r=0.016)


def stripe(p, z0, z1):
    """A faixa da empresa, no alto do lado, entre a couraça e os painéis."""
    n = max(2, round((z1 - z0) / 0.5))
    for s in (-1, 1):
        for a, b, slot in ((1.255, 1.335, "Livery"), (1.342, 1.362, "Accent")):
            sheet(p, [[at(z0 + (z1 - z0) * k / n, PI + s * (a + (b - a) * q / 3), 0.012) for q in range(4)] for k in range(n + 1)], slot, (0, -s, 0))


def fill_port(p, z, s):
    """O engate de abastecimento, no lado da cauda: por ele o Jacaré recebe metano e oxigênio em órbita."""
    p.transformed(surf(z, PI / 2 * s + s * 0.092), lambda: (
        p.box((0.01, 0, 0), (0.10, 0.76, 0.70), "Metal"), p.box((0.063, 0, 0), (0.01, 0.66, 0.58), "Dark"),
        [(p.tube((0.05, y, 0), (0.18, y, 0), 0.12, slot, 24, caps=True), p.tube((0.18, y, 0), (0.21, y, 0), 0.10, "Dark", 24, caps=True)) for y, slot in ((-0.17, "GlossSilver"), (0.17, "Accent"))],
        p.box((0.070, 0, 0.27), (0.01, 0.50, 0.05), "Livery")))


def pods(p, z, ts, k=1.6):
    for t in ts:
        p.transformed(surf(z, t) @ Tr((-0.012 * k, 0, 0)), lambda: X.rcs(p, flat, 0.0, 0.0, k))


def port_window(p, z, t, r):
    """Uma janela, virada para fora da pele, com o aro, os parafusos e o vidro recuado."""
    WINDOWS.append((z, t, r))
    M = surf(z, t)
    lift = max((M.inverted() @ at(z + r * 1.3 * math.cos(a), t + 0.0)).x for a in (0, PI))
    lift = max([lift, 0.0] + [(M.inverted() @ at(z, t + e)).x for e in (-0.03, 0.03)]) + 0.02
    p.transformed(M @ Tr((lift, 0, 0)) @ R(90, "Y"), lambda: (
        solid_lathe(p, [(r * 1.34, -0.16), (r * 1.34, 0.030), (r * 1.26, 0.044), (r * 1.05, 0.044), (r, 0.016)], "Metal", 40), p.lathe([(r, 0.016), (r * 0.94, 0.006)], "Dark", 40),
        p.lathe([(r * 0.94, 0.006), (r * 0.5, 0.014), (0.0, 0.017)], "Glass", 40),
        [p.tube(polar(r * 1.16, TAU * k / 12, 0.040), polar(r * 1.16, TAU * k / 12, 0.054), 0.012, "Dark", 6, caps=True, smooth=False) for k in range(12)]))


def eyes(p):
    """Os olhos: as duas cúpulas de observação no alto da cabeça, com a pálpebra, a moldura e as nervuras."""
    r = P.EYE_R
    for s in (-1, 1):
        c = at(P.EYE_Z, PI + s * P.EYE_T, -0.03)
        def build():
            solid_lathe(p, [(0.0, -0.75), (r * 1.10, -0.75), (r * 1.10, 0.10), (r, 0.16), (r, 0.24), (r * 0.95, 0.24)], "GlossWhite", 56)
            solid_lathe(p, [(r * 1.02, 0.15), (r * 1.06, 0.17), (r * 1.06, 0.22), (r * 1.0, 0.24)], "Metal", 56)
            dome = [(r * 0.96 * math.cos(a), 0.22 + r * 0.80 * math.sin(a)) for a in (PI / 2 * k / 12 for k in range(13))]
            p.lathe(dome, "Glass", 56)
            for q in range(6):
                p.sweep([polar(d + 0.004, TAU * q / 6, h) for d, h in dome[:-2]], [0.026] * 11, "Metal", sides=8)
            solid_lathe(p, [(0.0, dome[-1][1] - 0.03), (0.17, dome[-1][1] - 0.06), (0.17, dome[-1][1] + 0.01), (0.0, dome[-1][1] + 0.03)], "Metal", 28)
        p.transformed(Tr(c) @ R(-90, "Y"), build)


def snout(p, z1, tip):
    """A ponta do focinho, arredondada, a partir da última seção."""
    ts = FULL                                    # a ponta do focinho, arredondada
    prof = [(math.cos(a), z1 + tip * math.sin(a)) for a in (PI / 2 * k / 8 for k in range(9))]
    for (k0, h0), (k1, h1) in zip(prof, prof[1:]):
        for t0, t1 in zip(ts, ts[1:]):
            q = [Vector((*at(z1, t, 0.0, max(k, 1e-4)).xy, h)) for t, k, h in ((t0, k0, h0), (t1, k0, h0), (t1, k1, h1), (t0, k1, h1))]
            f = p.quad(q if k1 > 1e-3 else q[:3], "GlossBlack", normal=(q[0].x, q[0].y, 0.5))
            f.smooth = True


def hatch_mount(p):
    """A moldura da câmara de ar, com o fundo e a porta de dentro, as juntas da dobradiça e os corrimãos dos lados."""
    c, a = P.hatch_frame()
    w, h = P.HATCH
    d = P.HATCH_LIFT
    def build():
        for s in (-1, 1):
            p.box((d / 2 - 0.09, s * (w / 2 + 0.05), 0), (d + 0.18, 0.10, h + 0.20), "Accent")
            p.box((d / 2 - 0.09, 0, s * (h / 2 + 0.05)), (d + 0.18, w, 0.10), "Accent")
        p.box((-0.06, 0, 0), (0.18, w, h), "Dark")
        p.box((0.034, 0, 0), (0.016, w * 0.80, h * 0.84), "GlossWhite")                       # a porta de dentro
        p.box((0.044, 0, h * 0.20), (0.010, 0.26, 0.26), "LightPanel")
        p.beam((0.050, -0.22, -0.15), (0.050, 0.22, -0.15), 0.035, "Metal", height=0.02)
        for z in (0.23 - h / 2, h / 2 - 0.23):                  # as juntas da dobradiça, na moldura
            p.box((d + 0.01, -w / 2 - 0.05, z), (0.05, 0.09, 0.10), "Metal")
            p.tube((d + 0.035, -w / 2 - 0.05, z - 0.05), (d + 0.035, -w / 2 - 0.05, z + 0.05), 0.026, "GlossSilver", 14, caps=True)
        for z in (-h / 2 - 0.21, h / 2 + 0.21):
            q = [(-0.02, y, z) for y in (-0.40, 0.40)]
            rail(p, q, lambda _: Vector((1, 0, 0)), off=0.12, r=0.016)
    p.transformed(Tr(c) @ R(a, "Z"), build)


def hatch(p):
    """A porta da câmara de ar: a dobradiça na origem (eixo Z), e a tampa para +Y."""
    w, h = P.HATCH
    x = -0.035
    p.box((x + 0.030, 0.05 + w / 2, 0), (0.055, w + 0.06, h + 0.06), "GlossWhite")
    p.box((x + 0.0625, 0.05 + w / 2, 0), (0.012, w - 0.12, h - 0.14), "Body")
    for z in (0.23 - h / 2, h / 2 - 0.23):
        for d in (-0.075, 0.075):
            p.tube((0, 0, z + d - 0.02), (0, 0, z + d + 0.02), 0.024, "Accent", 14, caps=True)
            p.box((0.018, 0.08, z + d), (0.022, 0.16, 0.04), "Metal")
    p.transformed(Tr((x + 0.068, 0.05 + w / 2, h * 0.20)) @ R(90, "Y"), lambda: (solid_lathe(p, [(0.17, -0.01), (0.17, 0.020), (0.13, 0.020), (0.13, 0.006)], "Metal", 32), p.lathe([(0.13, 0.006), (0.0, 0.010)], "Glass", 32)))
    c = Vector((x + 0.068, 0.05 + w * 0.70, -h * 0.18))        # o volante que a tranca
    p.tube(c - Vector((0.01, 0, 0)), c + Vector((0.05, 0, 0)), 0.03, "Metal", 14, caps=True)
    p.sweep([c + Vector((0.05, 0.11 * math.cos(a), 0.11 * math.sin(a))) for a in (TAU * k / 24 for k in range(25))], [0.013] * 25, "Accent", sides=8)
    for k in range(3):
        a = PI * k / 3
        d = Vector((0, 0.11 * math.cos(a), 0.11 * math.sin(a)))
        p.tube(c + Vector((0.05, 0, 0)) - d, c + Vector((0.05, 0, 0)) + d, 0.010, "Accent", 8)


def belly_door(s):
    """Uma porta do vão da barriga, do lado `s` (±Y): a chapa curva com as telhas por fora, rentes às do casco, e as nervuras e os patins por dentro. A
    origem é o meio do vão, na pele."""
    def build(p):
        zc, hz = P.REF_Z, P.BAY_ROWS * P.TILE_Z / 2
        rng = B.seeded(f"porta-barriga{s}")
        t0, t1 = sorted((0.0, BAY_T[1] if s > 0 else BAY_T[0]))
        e = (t1 - t0) * 0.004
        ts = [t0 + e + (t1 - t0 - 2 * e) * k / 8 for k in range(9)]
        za, zb = zc - hz + 0.008, zc + hz - 0.008
        face_ = lambda off: [[at(z, t, off) for t in ts] for z in (za, zc, zb)]  # noqa: E731
        sheet(p, face_(0.0), "Dark", (1, 0, 0))
        sheet(p, face_(-0.045), "Metal", (-1, 0, 0))
        for z, w in ((za, -1), (zb, 1)):
            sheet(p, [[at(z, t, 0.0) for t in ts], [at(z, t, -0.045) for t in ts]], "Dark", (0, 0, w), False)
        for t, w in ((ts[0], -1), (ts[-1], 1)):
            p.quad([at(za, t), at(zb, t), at(zb, t, -0.045), at(za, t, -0.045)], "Dark", normal=(0, w, 0))
        cols = [c for c in zip(BELLY, BELLY[1:]) if t0 - 1e-6 <= c[0] and c[1] <= t1 + 1e-6]
        for i in range(P.BAY_ROWS):
            tiles(p, zc - hz + i * P.TILE_Z, zc - hz + (i + 1) * P.TILE_Z, cols, rng)
        for z in (zc - 0.45, zc, zc + 0.45):     # as nervuras de dentro
            p.sweep([at(z, t, -0.045) for t in ts], [0.012] * 9, "Metal", sides=8, cap=True)
        for v in p.bm.verts:
            v.co -= Vector((P.BOTTOM, 0, zc))
    return build


def belly_ring(p):
    """O anel da barriga, que sai do vão e assenta na junta do berço da Capivara: a face com os ganchos, a guia por dentro e a saia que desliza na coluna.
    A origem é o plano da face."""
    a, b = P.RING_R
    def build():
        solid_lathe(p, [(a, -P.RING_H), (b - 0.03, -P.RING_H), (b - 0.03, -0.12), (b, -0.10), (b, 0.0), (0.92 * P.DOCK_R, 0.0), (a, 0.0)], "Metal", 96)       # o ponto do meio fica na junta do berço
        p.lathe([(a, 0.0), (a, -P.RING_H)], "GlossSilver", 96)
        solid_lathe(p, [(b - 0.002, -0.075), (b + 0.010, -0.070), (b + 0.010, -0.045), (b - 0.002, -0.040)], "Accent", 96)
        solid_lathe(p, [(b - 0.032, -0.30), (b - 0.020, -0.30), (b - 0.020, -0.27), (b - 0.032, -0.27)], "Accent", 96)
        for k in range(12):                      # os ganchos, por fora
            q = polar(b + 0.008, TAU * (k + 0.5) / 12, -0.020)
            p.box(q, (0.035, 0.06, 0.036), "Dark" if k % 2 else "GlossSilver", rotation_z=TAU * (k + 0.5) / 12)
        for k in range(6):                       # as cremalheiras que o empurram, na saia
            t = TAU * k / 6
            p.beam(polar(b - 0.026, t, -P.RING_H + 0.02), polar(b - 0.026, t, -0.13), 0.05, "GlossSilver", height=0.018, up=(math.cos(t), math.sin(t), 0))
    p.transformed(R(90, "Y"), build)


def adapter(H, z, seed):
    """Um adaptador, que fica no foguete: do anel do suporte da Sucuri, redondo, até a traseira da nave, na altura `z` do casco, com as nervuras, o anel de separação e
    as molas."""

    def build(p):
        dx = -P.FACE_X
        solid_lathe(p, [(P.BASE_RING[0], 0.0), (P.BASE_RING[1], 0.0), (P.BASE_RING[1], 0.10), (P.BASE_RING[0], 0.10)], "Metal", 144)
        def wall(t, h, inn=0.0):
            u = (h - 0.10) / (H - 0.20)
            u = min(1.0, max(0.0, u))
            q = at(z, t) + Vector((dx, 0, 0))
            a = math.atan2(q.y, q.x)
            r = (1 - u) * (P.BASE_RING[1] - 0.02) + u * (q.xy.length - 0.01)
            return Vector(polar(r - inn, a, h))
        cuts = [0.10 + (H - 0.20) * k / 8 for k in range(9)]
        rng = B.seeded(seed)
        for k, (a, b) in enumerate(zip(cuts, cuts[1:])):
            sheet(p, [[wall(t, a) for t in FULL], [wall(t, b) for t in FULL]], "Livery" if k == 6 else "Accent" if k == 1 else "GlossWhite", Vector((-1, 0, 0)), True, rng.random())
        sheet(p, [[wall(t, a, 0.07) for t in FULL] for a in cuts], "Dark", Vector((1, 0, 0)))
        lo, hi = H - 0.10, H
        ring = lambda t, k, h: Vector((*(at(z, t, 0.0, k) + Vector((dx, 0, 0))).xy, h))  # noqa: E731
        for t0, t1 in zip(FULL, FULL[1:]):       # o anel de separação, onde a borda do módulo assenta
            m = ring((t0 + t1) / 2, 1.0, 0) - Vector((dx, 0, 0))
            p.quad([ring(t0, 1, hi), ring(t1, 1, hi), ring(t1, P.RIM, hi), ring(t0, P.RIM, hi)], "Metal", normal=(0, 0, 1))
            p.quad([ring(t0, 1, lo), ring(t1, 1, lo), ring(t1, P.RIM, lo), ring(t0, P.RIM, lo)], "Metal", normal=(0, 0, -1))
            p.quad([ring(t0, 1, lo), ring(t1, 1, lo), ring(t1, 1, hi), ring(t0, 1, hi)], "Metal", normal=m)
            p.quad([ring(t0, P.RIM, lo), ring(t1, P.RIM, lo), ring(t1, P.RIM, hi), ring(t0, P.RIM, hi)], "Metal", normal=-m)
        for t in FULL[:-1:6]:                    # as nervuras e os parafusos
            a, b = wall(t, 0.12), wall(t, H - 0.12)
            p.beam(a, b, 0.05, "Metal", height=0.05, up=(a.x, a.y, 0))
            q = ring(t, 1.0, H - 0.05)
            n = (q - Vector((dx, 0, q.z))).normalized()
            p.tube(q - n * 0.01, q + n * 0.018, 0.014, "Dark", 6, caps=True, smooth=False)
        for t in (0.5, PI - 0.5, PI + 0.5, TAU - 0.5):       # as molas que empurram o módulo, por dentro do anel
            q = ring(t, P.RIM - 0.025, 0)
            p.box((q.x, q.y, H - 0.17), (0.18, 0.18, 0.18), "Accent")
            p.tube((q.x, q.y, H - 0.09), (q.x, q.y, H - 0.002), 0.04, "GlossSilver", 14, caps=True)
    return build


def window_plate_clash(name):
    """As janelas que encostam numa placa da couraça, desde o último PLATES.clear()."""
    out = []
    for z, t, r in WINDOWS:
        for zp, tp, dz, dt in PLATES:
            near = min((at(z, t) - at(zp + dz * i / 8, tp + dt * j / 8)).length for i in range(-8, 9) for j in range(-8, 9))
            if near < r * 1.34 + 0.05:
                out.append(f"{name}: a janela em z {z:.1f} m encosta na placa em z {zp:.1f} m")
    return out
