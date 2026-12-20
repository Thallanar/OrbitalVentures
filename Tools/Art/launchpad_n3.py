"""Nível 3 da plataforma de lançamento: a de ponta, para os pesados de três núcleos e 110 m. A cunha sob a mesa divide o jato em duas valas, a torre
é fechada por duas cascas brancas com os elevadores panorâmicos nas costas, e a água do dilúvio vem de um reservatório em forma de cálice. Os braços, a
passarela da tripulação e o guindaste são peças separadas."""

import math

from mathutils import Matrix, Vector

import antenna_props as A
import build_depot as DP
import build_hangar as B
import build_teststand as T
import launchpad_levels_params as L
import pad_props as G
import props as R
from build_support import insulator, lattice, wire
from lab_props import solid_lathe

P, D, TAU = L.N3, L.D, 2 * math.pi
span, put, rail, pipe = G.span, G.put, G.rail, G.pipe
CX = P.tower_x
HX, HY = P.tower_half
FACE = CX + HX                      # a face leste da torre
CORES = P.rocket.core_offsets()
STEPS = round(P.tower_top / P.tower_step)
LEVELS = [D + 1.2 + k * (P.tower_top - D - 1.2) / STEPS for k in range(STEPS + 1)]
up = Vector((0, 0, 1))


def sheet(part, pts, slot, out, colors=None):
    """Superfície em grade com a frente virada para `out(centro)`."""
    n0 = len(part.bm.faces)
    part.grid(pts, slot, colors)
    part.bm.faces.ensure_lookup_table()
    for f in part.bm.faces[n0:]:
        f.normal_update()
        if f.normal.dot(Vector(out(f.calc_center_median()))) < 0:
            f.normal_flip()


# --- Pátio, fosso duplo e mesa ---------------------------------------------------------------------------------------------------------------

def pit(part):
    x0, x1, y0, y1 = P.foot
    h, e = P.pit_half, P.trench_end
    G.deck(part, P.foot, [(x0, -h, y0, y1), (h, x1, y0, y1), (-h, h, e, y1), (-h, h, y0, -e)], P.skirt, "plataforma3")
    n, c = 20, P.pit_curve
    arc = [(c * (1 - math.cos(a)), P.apex - (P.apex - P.pit_floor) * math.sin(a)) for a in (math.pi / 2 * k / n for k in range(n + 1))]
    prof = arc + [(c + (e - c) * k / 12, P.pit_floor + (D - P.pit_floor) * k / 12) for k in range(1, 13)]
    for s in (1, -1):
        def half():
            G.chute(part, prof, h, n, soot=44.0)
            G.kerb(part, P.table[1] + 1.2, e - 0.5, h)
            for k in range(9):          # água que escorre pela cunha: os bicos na crista
                part.tube((0.25, -h + 1.0 + k * (2 * h - 2) / 8, P.apex + 0.12), (0.75, -h + 1.0 + k * (2 * h - 2) / 8, P.apex - 0.25), 0.11, "Livery", 14, caps=True)
            for x in (26.0, 40.0):      # linhas de água nas paredes, com os bicos
                for q in (-1, 1):
                    za = P.pit_floor + (D - P.pit_floor) * (x - c) / (e - c)
                    part.tube((x, q * (h - 0.22), za + 0.2), (x, q * (h - 0.22), D + 0.6), 0.14, "Livery", 14, caps=True)
                    for j in range(3):
                        z = za + 0.8 + j * 1.6
                        if z < D - 0.6:
                            part.tube((x, q * (h - 0.25), z), (x - 0.35, q * (h - 0.75), z - 0.1), 0.06, "Metal", 10, caps=True)
            span(part, e - 2.2, e - 0.4, -h + 0.4, h - 0.4, D - 0.30, D - 0.02, "Dark")      # a grelha que recolhe a água
            for k in range(50):
                y = -h + 0.5 + k * (2 * h - 1.0) / 49
                span(part, e - 2.2, e - 0.4, y - 0.03, y + 0.03, D - 0.03, D + 0.03, "Metal")
        part.transformed(Matrix.Rotation(math.radians(90 * s), 4, "Z"), half)
    part.tube((-h, 0, P.apex + 0.05), (h, 0, P.apex + 0.05), 0.30, "Metal", 24)      # a crista, de aço maciço
    G.rails_in_deck(part, "x", P.table[0] + 0.4, x1 - 1.0, 12.0)
    for s in (-1, 1):                   # os batentes que recebem o eretor
        put(part, P.table[0] + 1.6, s * 4.0, D, 0, lambda: (R.rounded(part, 0, 0, 1.1, 0.9, 0.15, 0.0, 0.8, "Concrete", bevel=0.08),
                                                            part.tube((0.2, -0.75, 1.25), (0.2, 0.75, 1.25), 0.28, "Metal", 28, caps=True),
                                                            [span(part, -0.25, 0.65, q * 0.45 - 0.12, q * 0.45 + 0.12, 0.8, 1.5, "Accent") for q in (-1, 1)]))


def slot_radius(t, r, a):
    """Raio, no ângulo `t`, do furo da mesa: um círculo de raio `r` esticado `a` para cada lado em Y."""
    c, s = abs(math.cos(t)), abs(math.sin(t))
    if c > 1e-9 and r / c * s <= a:
        return r / c
    return a * s + math.sqrt(max(r * r - a * a * c * c, 0.0))


def table(part, cores=None, grip=0.0, degs=(28, -28, 152, 208), shape=None, extra=()):
    """A mesa. `cores`: os eixos dos núcleos em Y (padrão: os do foguete de projeto); `grip`: quanto afastar as garras, para um casco mais largo;
    `shape(t, folga)`: o raio de um furo de outra forma; `extra`: garras fora dos núcleos, [(x, y, ângulo, quanto afastar)]."""
    cores = CORES if cores is None else cores
    hx, hy = P.table
    zt, zb, a, n = P.table_top, D + 0.95, cores[-1], 256 if shape else 128
    ts = [TAU * (k + 0.5) / n for k in range(n + 1)]
    edge = shape or (lambda t, g=0.0: slot_radius(t, P.hole + g, a))
    inner = lambda t, g=0.0: (edge(t, g) * math.cos(t), edge(t, g) * math.sin(t))  # noqa: E731
    reach = max(edge(t) for t in ts) * 0.75 if shape else 0.0         # até onde um furo em trevo chega em X e em Y

    def outer(t, g=0.0):
        c, s = math.cos(t), math.sin(t)
        k = min((hx + g) / max(abs(c), 1e-9), (hy + g) / max(abs(s), 1e-9))
        return k * c, k * s
    for k in range(n):
        t0, t1 = ts[k], ts[k + 1]
        part.quad([(*inner(t0), zt), (*outer(t0), zt), (*outer(t1), zt), (*inner(t1), zt)], "Metal", normal=(0, 0, 1))
        part.quad([(*inner(t0), zb), (*outer(t0), zb), (*outer(t1), zb), (*inner(t1), zb)], "Dark", normal=(0, 0, -1))
        m = ((inner(t0)[0] + inner(t1)[0]) / 2, (inner(t0)[1] + inner(t1)[1]) / 2)
        part.quad([(*inner(t0), zb), (*inner(t1), zb), (*inner(t1), zt), (*inner(t0), zt)], "Metal", normal=(-m[0], -m[1] * 0.5, 0))
    for (xa, ya), (xb, yb), nn in (((hx, -hy), (hx, hy), (1, 0, 0)), ((-hx, -hy), (-hx, hy), (-1, 0, 0)), ((-hx, hy), (hx, hy), (0, 1, 0)), ((-hx, -hy), (hx, -hy), (0, -1, 0))):
        part.quad([(xa, ya, zb), (xb, yb, zb), (xb, yb, zt), (xa, ya, zt)], "Dark", normal=nn)
        d, o = Vector((xb - xa, yb - ya, 0)), Vector(nn)
        m = round(d.length / 2.6)
        for k in range(m):              # painéis brancos, com a faixa da empresa
            p, q = Vector((xa, ya, 0)) + d * ((k + 0.03) / m), Vector((xa, ya, 0)) + d * ((k + 0.97) / m)
            for z0, z1, slot in ((zb + 0.04, zt - 0.42, "Body"), (zt - 0.37, zt - 0.05, "Livery")):
                part.quad([p + o * 0.06 + up * z0, q + o * 0.06 + up * z0, q + o * 0.06 + up * z1, p + o * 0.06 + up * z1], slot, normal=nn, panel=(k % 3) * 0.3)
        c = (Vector((xa, ya, 0)) + Vector((xb, yb, 0))) / 2
        part.box(c + o * 0.04 + up * (zt - 0.40), (0.10 if nn[0] else d.length, 0.10 if nn[1] else d.length, 0.04), "Accent")
    for x in (-10.6, 10.6):             # pernas
        for y in (-12.0, 0.0, 12.0):
            R.rounded(part, x, y, 1.4, 1.2, 0.25, D, zb, "Concrete")
            span(part, x - 1.5, x + 1.5, y - 1.3, y + 1.3, zb - 0.10, zb, "Metal")
    loop = [(*inner(t, 0.55), zt + 0.10) for t in ts]
    part.sweep(loop, [0.14] * len(loop), "Livery", sides=12)
    for k in range(0, n, 4):            # bicos que molham a borda do furo
        p, q = inner(ts[k], 0.55), inner(ts[k], 0.12)
        part.tube((*p, zt + 0.12), (*q, zt + 0.02), 0.05, "Metal", 10, caps=True)
    for k in range(0, n, 2):
        x, y = inner(ts[k], 0.95)
        part.tube((x, y, zt), (x, y, zt + 0.05), 0.04, "Dark", 6, caps=True, smooth=False)
    for k in range(1, 11):              # juntas soldadas e tampas de inspeção do tampo
        x = -hx + 2 * hx * k / 11
        half = a + P.hole + 1.1 if abs(x) < P.hole + 1.2 else 0.0
        if shape:
            half = reach + 1.2 if abs(x) < reach + 1.2 else 0.0
        for s in (-1, 1):
            part.box((x, s * (hy + half) / 2, zt + 0.004), (0.05, hy - half, 0.008), "Dark")
    for x in (-10.4, 10.2 if shape else 8.4):
        for y in (-6.0, 1.0, 7.0):
            R.rounded(part, x, y, 0.75, 0.55, 0.08, zt, zt + 0.03, "Metal")
            part.box((x, y - 0.38, zt + 0.06), (0.30, 0.04, 0.04), "Accent")
    # garras: duas de cada lado de cada núcleo, entre os vizinhos
    for dx, dy, deg, far in [(0.0, dy, deg, grip) for dy in cores for deg in degs] + list(extra):
        def clamp():
            span(part, 2.45, 4.6, -0.34, 0.34, zt, P.rest, "Dark")
            part.quad([(3.05, -0.30, P.rest), (4.5, -0.30, P.rest), (4.1, -0.30, 4.5), (3.05, -0.30, 4.9)], "Body", normal=(0, -1, 0))
            part.quad([(3.05, 0.30, P.rest), (4.5, 0.30, P.rest), (4.1, 0.30, 4.5), (3.05, 0.30, 4.9)], "Body", normal=(0, 1, 0))
            part.quad([(4.5, -0.30, P.rest), (4.5, 0.30, P.rest), (4.1, 0.30, 4.5), (4.1, -0.30, 4.5)], "Accent", normal=(1, 0, 0.3))
            part.quad([(4.1, -0.30, 4.5), (4.1, 0.30, 4.5), (3.05, 0.30, 4.9), (3.05, -0.30, 4.9)], "Body", normal=(0.3, 0, 1))
            part.quad([(3.05, -0.30, P.rest), (3.05, 0.30, P.rest), (3.05, 0.30, 4.9), (3.05, -0.30, 4.9)], "Dark", normal=(-1, 0, 0))
            part.tube((5.4, 0, zt + 0.25), (4.3, 0, 3.7), 0.16, "Metal", 20, caps=True)
            part.tube((5.7, 0, zt + 0.10), (5.0, 0, zt + 0.72), 0.24, "Livery", 22, caps=True)
        part.transformed(Matrix.Translation((dx, dy, 0)) @ Matrix.Rotation(math.radians(deg), 4, "Z") @ Matrix.Translation((far, 0, 0)), clamp)
    # mastros da cauda: um por núcleo, do lado da torre, com as mangueiras e a cobertura que fecha na decolagem
    for dy in cores:
        def tail():
            R.rounded(part, -8.6, 0, 1.0, 0.95, 0.18, zt, 8.8, "Body", bevel=0.2)
            span(part, -9.0, -7.58, -0.96, 0.96, 7.4, 7.9, "Livery")
            span(part, -7.64, -7.56, -0.70, 0.70, 3.4, 6.9, "Dark")
            part.beam((-7.7, 0, 8.6), (-5.7, 0, 9.3), 1.7, "Body", height=0.16, up=up)
            for k, (y, z, r, slot) in enumerate(((-0.45, 5.9, 0.20, "Body"), (0.45, 5.9, 0.20, "Livery"), (-0.45, 4.6, 0.11, "Metal"), (0.0, 4.4, 0.09, "Dark"), (0.45, 4.6, 0.11, "Accent"))):
                end = Vector((-(P.clear + 0.28), y * 0.8, z + 0.1))
                a0 = Vector((-7.6, y, z))
                mid = a0.lerp(end, 0.5) - up * 0.9
                pts = [a0 * (1 - t) ** 2 + mid * 2 * t * (1 - t) + end * t * t for t in (j / 14 for j in range(15))]
                part.sweep(pts, [r] * 15, "Dark", sides=12)
                part.tube(a0 - Vector((0.1, 0, 0)), a0 + Vector((0.25, 0, 0)), r * 1.4, slot, 18, caps=True)
            part.box((-(P.clear + 0.16), 0, 5.2), (0.20, 1.25, 2.1), "Metal")
            part.box((-(P.clear + 0.30), 0, 5.2), (0.12, 1.0, 1.8), "Accent")
        part.transformed(Matrix.Translation((0, dy, 0)), tail)
    # canhões de água em volta, e os coletores que os alimentam
    for sy in (-1, 1):
        for x in (-5.0, 0.0, 5.0):
            G.nozzle(part, x, sy * (hy - 1.6), zt, 2.0 + (x == 0) * 0.6, math.degrees(math.atan2(-sy * hy, -x)), 0.30)
        for y in (3.0, 8.6):
            G.nozzle(part, hx - 1.6, sy * y, zt, 2.2, math.degrees(math.atan2(0, -1)), 0.30)
    rim = [(-hx + 0.25, -hy + 0.25), (-hx + 0.25, hy - 0.25), (hx - 0.25, hy - 0.25), (hx - 0.25, -hy + 0.25)]
    rail(part, (*rim[0], zt), (*rim[1], zt), "Metal")
    for s in (-1, 1):
        rail(part, (-hx + 0.25, s * (hy - 0.25), zt), (hx - 0.25, s * (hy - 0.25), zt), "Metal")
    for s in (-1,):                     # a escada larga da face leste; do outro lado chegam as adutoras
        for k in range(9):
            part.box((hx + 0.25 + k * 0.30, s * 10.6, zt - 0.14 - k * 0.27), (0.32, 2.2, 0.05), "Metal")
        for q in (-1, 1):
            part.beam((hx, s * 10.6 + q * 1.12, zt - 0.10), (hx + 2.85, s * 10.6 + q * 1.12, D), 0.06, "Body", height=0.28)
            part.beam((hx, s * 10.6 + q * 1.12, zt + 0.95), (hx + 2.85, s * 10.6 + q * 1.12, D + 1.05), 0.05, "Accent")
            part.tube((hx + 2.8, s * 10.6 + q * 1.12, D), (hx + 2.8, s * 10.6 + q * 1.12, D + 1.1), 0.025, "Accent", 8)


# --- Torre -------------------------------------------------------------------------------------------------------------------------------------

def shell_point(a, z, s, inset=0.0):
    """As cascas: `a` de 0 (leste) a 1 (oeste), `s` = ±1 (sul ou norte). Alargam no pé e afinam no alto."""
    flare = 1.0 + 0.16 * max(0.0, 1 - z / 26.0) ** 2 - 0.10 * max(0.0, (z - 95.0) / 40.0) ** 1.5
    t = math.radians(8 + 164 * a)
    c, q = math.cos(t), math.sin(t)
    x = (HX + 0.4 - inset) * math.copysign(abs(c) ** 0.62, c)
    x = min(x, HX - 0.10 - inset * 0.5) if x > 0 else x * flare        # a face leste fica reta, para os braços girarem
    y = 4.5 + (HY - 4.5 - inset) * q ** 0.62 * flare ** 2
    return Vector((CX + x, s * y, z))


def tower(part):
    top = {1: P.tower_top + 7.0, -1: P.tower_top + 3.2}        # a casca sul passa da norte
    R.rounded(part, CX - 0.5, 0, 11.0, 11.5, 2.5, D, D + 1.2, "Concrete", bevel=0.15)
    cols = 30
    for s in (-1, 1):
        zs = [D + 1.2]
        while zs[-1] < top[s] - 2.0:
            zs.append(zs[-1] + 4.0)
        zs[-1] = top[s]
        rise = lambda a, z: z + (2.8 * (0.5 - a) if z == top[s] else 0.0)      # o topo é cortado em diagonal  # noqa: E731
        for j, (za, zb) in enumerate(zip(zs, zs[1:])):
            slot = "Livery" if j == len(zs) - 4 else "Body"
            for c0, c1 in ((0.0, 0.23), (0.23, 0.5), (0.5, 0.77), (0.77, 1.0)):      # quatro painéis por andar
                g = (0.0035, 0.00045)       # perto do meio, a curva anda depressa
                ga, gb = g[c0 == 0.5], g[c1 == 0.5]
                m = 9
                sheet(part, [[shell_point(c0 + ga + (c1 - c0 - ga - gb) * i / m, rise(c0 + (c1 - c0) * i / m, z), s) for i in range(m + 1)] for z in (za + 0.04, (za + zb) / 2, zb - 0.04)],
                      slot, lambda c: (c.x - CX, c.y, 0), [[((j * 7 + int(c0 * 9)) % 5 * 0.2, 0.0)] * (m + 1)] * 3)
        zz = [za for za in zs]
        for inset, way, slot in ((0.10, 1, "Dark"), (0.42, -1, "Livery2")):     # o fundo das juntas e o forro de dentro
            sheet(part, [[shell_point(i / cols, rise(i / cols, z), s, inset) for i in range(cols + 1)] for z in zz], slot, lambda c, w=way: (w * (c.x - CX), w * c.y, 0))
        for e in (0.0, 1.0):            # as bordas, com a linha de luz do lado do foguete
            for za, zb in zip(zs, zs[1:]):
                q = [shell_point(e, rise(e, za), s), shell_point(e, rise(e, zb), s), shell_point(e, rise(e, zb), s, 0.42), shell_point(e, rise(e, za), s, 0.42)]
                part.quad(q, "Metal", normal=(0, -s, 0.0) if e else (0.2, -s, 0))
            line = [shell_point(e, z, s) + Vector((0.0, -s * 0.07, 0)) for z in zs[:-1]]
            part.sweep(line, [0.07] * len(line), "LightPanel", sides=8)
        crown = [(shell_point(i / cols, rise(i / cols, top[s]), s), shell_point(i / cols, rise(i / cols, top[s]), s, 0.42)) for i in range(cols + 1)]
        for (a0, b0), (a1, b1) in zip(crown, crown[1:]):
            part.quad([a0, a1, b1, b0], "Metal", normal=(0, 0, 1))
    # estrutura: quatro colunas, pisos, vigas e diagonais no vão aberto para o foguete
    for sx in (-5.6, 5.2):
        for sy in (-1, 1):
            R.rounded(part, CX + sx, sy * 4.5, 0.50, 0.50, 0.12, D + 1.2, P.tower_top, "Body")
    for k, z in enumerate(LEVELS):
        if k:
            span(part, CX - 5.9, FACE - 0.35, -5.9, 5.9, z - 0.22, z, "Metal")
            span(part, FACE - 0.35, FACE - 0.22, -4.5, 4.5, z - 0.45, z + 0.06, "Body")
            for y in (-2.6, 2.6):       # luminárias sob o piso
                span(part, CX - 4.5, FACE - 1.2, y - 0.10, y + 0.10, z - 0.29, z - 0.22, "LightPanel")
            if k < STEPS:
                for a, b in ((-4.3, -1.7), (1.7, 4.3)):
                    rail(part, (FACE - 0.32, a, z), (FACE - 0.32, b, z))
                rail(part, (CX - 5.8, -0.9, z), (CX - 5.8, 0.9, z))
                span(part, CX - 1.0, CX + 2.2, 3.0, 5.2, z, z + 0.06, "Dark")
        if k < STEPS:
            zn = LEVELS[k + 1] - 0.2
            for s in (-1, 1):
                part.beam((CX - 5.0, s * 4.5, z if k % 2 else zn), (CX + 4.7, s * 4.5, zn if k % 2 else z), 0.26, "Body")
            equip = B.seeded(f"torre{k}")
            for y in (-5.2, 5.2):       # painéis elétricos e unidades de ar em cada piso
                if equip.random() < 0.75:
                    x = CX + equip.uniform(-3.0, 2.5)
                    h = equip.choice((1.5, 1.9, 2.2))
                    R.rounded(part, x, y * 0.92, 0.9, 0.40, 0.05, z, z + h, equip.choice(("Body", "Livery2", "Livery")), bevel=0.03)
                    part.box((x, y * 0.92 - math.copysign(0.41, y), z + h * 0.7), (1.2, 0.02, 0.3), "Dark")
                    part.box((x + 0.6, y * 0.92 - math.copysign(0.415, y), z + h * 0.7), (0.06, 0.02, 0.06), "ScreenLine")
    # subidas de propelente no vão, com as juntas de expansão
    for y, r, slot, zt in ((-3.75, 0.34, "Body", P.arms["Arm_S2"]), (3.75, 0.34, "Livery", P.arms["Arm_S2"]), (-3.0, 0.16, "Metal", P.arms["Arm_Fairing"]), (3.0, 0.16, "Accent", P.arms["Arm_Fairing"]), (2.6, 0.11, "Metal", P.tower_top - 8)):
        x = FACE - 0.95
        part.tube((x, y, D + 1.2), (x, y, zt), r, slot, 20)
        for k, z in enumerate(LEVELS[1:]):
            if z < zt:
                part.tube((x, y, z + 2.0), (x, y, z + 2.16), r * 1.35, "Metal", 20, caps=True, smooth=False)
                if k % 4 == 1:
                    for j in range(6):
                        part.tube((x, y, z + 3.0 + j * 0.10), (x, y, z + 3.05 + j * 0.10), r * 1.28, "Metal", 20, caps=True, smooth=False)
        pipe(part, [(x, y, zt), (x, math.copysign(0.9, y), zt)], r, slot, flanges=False)
    # mísulas das dobradiças
    for z, h, hw in [(z, 3.9, 1.0) for z in P.arms.values()] + [(P.crew_z, 4.9, 1.0)]:
        for q in (-1, 1):
            zz = z + q * h / 2
            span(part, FACE - 2.4, P.hinge_x + 0.30, -hw * 0.6, hw * 0.6, zz - 0.18, zz + 0.18, "Accent")
            for s in (-1, 1):
                part.beam((FACE - 0.5, s * 3.9, zz), (P.hinge_x - 0.35, s * 0.4, zz), 0.28, "Accent")
            part.tube((P.hinge_x, 0, zz - 0.28), (P.hinge_x, 0, zz + 0.28), 0.42, "Metal", 28, caps=True)
        part.tube((FACE - 0.6, 1.1, z - 0.2), (P.hinge_x - 0.5, 0.9, z - 0.2), 0.14, "Livery", 16, caps=True)
    elevators(part)
    roof(part)
    basket(part)


def elevators(part):
    """Dois poços de vidro nas costas da torre, com as cabines paradas em andares diferentes."""
    x, r, z1 = CX - HX - 1.2, 1.45, P.tower_top + 1.0
    for s, stops in ((-1, (1.6, 70.0)), (1, (40.0, P.crew_z - 1.0))):
        y = s * 1.75
        for k in range(STEPS):
            za, zb = LEVELS[k], LEVELS[k + 1]
            solid_lathe(part, [(r, zb - 0.45), (r + 0.10, zb - 0.45), (r + 0.10, zb + 0.10), (r, zb + 0.10)], "Body", 40, (x, y))
            part.lathe([(r - 0.04, zb - 0.43), (0.0, zb - 0.43)][::-1], "LightPanel" if k % 2 else "Dark", 32, offset=(x, y))
        for k in range(10):             # montantes; o vidro é opaco, então só o lado de dentro da torre é envidraçado
            a = TAU * k / 10
            part.tube((x + r * math.cos(a), y + r * math.sin(a), D + 1.2), (x + r * math.cos(a), y + r * math.sin(a), z1), 0.06, "Metal", 8)
        part.lathe([(r - 0.10, D + 1.2), (r - 0.10, z1)], "Glass", 24, theta0=-math.pi / 2.2, theta1=math.pi / 2.2, offset=(x, y))
        for q in (-1, 1):
            part.box((x + 0.2, y + q * 1.1, (D + z1) / 2), (0.14, 0.12, z1 - D - 2), "Metal")
        for z in stops:
            solid_lathe(part, [(0.0, z), (1.22, z), (1.22, z + 0.9)], "Livery", 32, (x, y))
            solid_lathe(part, [(1.20, z + 0.9), (1.20, z + 2.3)], "Glass", 32, (x, y))
            solid_lathe(part, [(1.22, z + 2.3), (1.22, z + 2.6), (0.0, z + 2.7)], "Body", 32, (x, y))
            part.lathe([(1.24, z + 0.88), (1.24, z + 0.96)], "LightPanel", 32, offset=(x, y))
            for q in (-0.2, 0.2):
                part.tube((x, y + q, z + 2.6), (x, y + q, z1), 0.025, "Dark", 6)
        solid_lathe(part, [(r + 0.25, z1), (r + 0.25, z1 + 1.6), (r - 0.1, z1 + 1.9), (0.0, z1 + 1.9)], "Body", 40, (x, y))
    R.rounded(part, x - 1.6, 0, 2.6, 4.2, 0.5, D + 1.2 + 3.2, D + 1.2 + 3.55, "Body", bevel=0.08)      # a marquise da entrada
    span(part, x - 3.9, x + 0.6, -4.0, 4.0, D + 4.36, D + 4.40, "LightPanel")
    for s in (-1, 1):
        part.tube((x - 3.6, s * 3.5, D), (x - 3.6, s * 3.5, D + 4.4), 0.10, "Metal", 16)
    for k in range(6):
        span(part, x - 3.4 - k * 0.32, x - 3.08 - k * 0.32, -3.0, 3.0, D, D + 1.2 - k * 0.2, "Concrete")


def roof(part):
    z = P.tower_top
    span(part, CX - 6.0, FACE - 0.3, -5.9, 5.9, z - 0.3, z + 0.02, "Concrete")
    for a, b in ((-5.6, -1.2), (1.2, 5.6)):
        rail(part, (FACE - 0.4, a, z), (FACE - 0.4, b, z))
    # o pedestal do guindaste, com o rolamento
    solid_lathe(part, [(2.6, z), (2.6, z + 0.5), (1.75, z + 0.9), (1.55, z + 9.2), (2.0, z + 10.0), (2.0, P.crane_z - 0.35)], "Body", 48, (CX, 0))
    part.lathe([(1.75, P.crane_z - 0.35), (1.75, P.crane_z - 0.03), (0.0, P.crane_z - 0.03)], "Metal", 48, offset=(CX, 0), smooth=False)
    part.lathe([(1.66, z + 5.0), (1.63, z + 6.6)], "Livery", 48, offset=(CX, 0))
    A.ladder(part, CX - 1.72, 0.0, z + 0.9, P.crane_z - 1.6, (-1, 0))
    for x, y in ((CX - 4.4, -3.4), (CX - 4.4, 3.4)):           # ventilação da torre
        R.rounded(part, x, y, 1.2, 1.3, 0.12, z, z + 1.5, "Livery2", bevel=0.06)
        solid_lathe(part, [(0.9, z + 1.5), (0.9, z + 1.75), (0.82, z + 1.75), (0.82, z + 1.6), (0.0, z + 1.6)], "Dark", 32, (x, y))
        for k in range(6):
            part.box((x, y, z + 1.68), (1.6, 0.10, 0.02), "Metal", rotation_z=math.pi * k / 6)
    for s in (-1, 1):
        p = shell_point(0.5, P.tower_top + (7.0 if s > 0 else 3.2), s, 0.2)
        G.lamp(part, p.x, p.y, p.z + 0.2, 0.3)
    x, y, zc = P.cameras["Camera_Tower"]
    part.beam((FACE - 0.8, y, zc - 0.28), (x + 0.2, y, zc - 0.28), 0.16, "Metal")


def basket(part):
    """A saída de emergência da tripulação: a plataforma no nível da passarela, as cestas, os cabos até o abrigo e as redes que as freiam."""
    z, hang = P.crew_z - 1.0, 5.3
    x0, x1, y0, y1 = CX - 12.4, CX - 6.4, -9.8, -5.0
    span(part, x0, x1, y0, y1, z - 0.25, z, "Metal")
    span(part, x0, x1, y0, y1, z - 0.55, z - 0.25, "Accent")
    rail(part, (x0, y0, z), (x0, y1, z))
    rail(part, (x0, y1, z), (CX - 8.4, y1, z))
    for x in (x0 + 0.3, x1 - 0.3):
        part.beam((x, y1 + 0.2, z - 0.3), (CX - 6.2, -4.5, z - 5.5), 0.28, "Body")
        span(part, x - 0.12, x + 0.12, y0 - 0.12, y0 + 0.12, z, z + hang + 0.2, "Accent")
        part.beam((x, y0, z + hang), (x, y1 - 0.3, z), 0.12, "Accent")
    span(part, x0, x1, y0 - 0.16, y0 + 0.16, z + hang, z + hang + 0.35, "Accent")
    bx0, bx1, by0, by1 = P.solids["Abrigo"][2:]
    n = 4
    for k in range(n):
        x = x0 + 0.95 + k * (x1 - x0 - 1.9) / (n - 1)
        a, b = Vector((x, y0, z + hang)), Vector((bx0 + 7.0 + k * 2.4, by1 - 1.5, D + 4.0))
        wire(part, a, b, 4.0, 0.022)
        t = 1.35 / (a.y - b.y)          # o ponto do cabo onde a cesta espera: o mesmo da catenária de `wire`, no 1º dos 18 trechos
        grip = a.lerp(b, t) - up * (4.0 * 4 / 18 * (1 - 1 / 18)) * (t * 18)
        # a cesta, pendurada no começo do cabo

        def cage():
            R.rounded(part, 0, 0, 0.60, 0.75, 0.18, 0.0, 0.10, "Dark")
            ring = lambda zz, g=0.0: [(0.60 + g) * Vector((math.copysign(abs(math.cos(t)) ** 0.5, math.cos(t)), 1.25 * math.copysign(abs(math.sin(t)) ** 0.5, math.sin(t)), 0)) + up * zz for t in (TAU * i / 32 for i in range(33))]  # noqa: E731
            sheet(part, [ring(0.05), ring(1.0)], "Accent", lambda c: (c.x, c.y, 0))
            sheet(part, [ring(0.10, -0.03), ring(1.0, -0.03)], "Dark", lambda c: (-c.x, -c.y, 0))
            part.sweep(ring(1.02), [0.04] * 33, "Metal", sides=8)
            for s in (-1, 1):
                for q in (-1, 1):
                    part.tube((s * 0.5, q * 0.62, 1.0), (0, 0, 2.9), 0.018, "Metal", 6)
            part.box((0, 0, 2.95), (0.16, 0.5, 0.22), "Metal")
        part.transformed(Matrix.Translation(grip - up * 2.98), cage)
        part.tube((b.x, b.y, D), (b.x, b.y, b.z + 0.3), 0.12, "Accent", 12, caps=True)
        part.beam((b.x, b.y, b.z), (b.x, b.y - 5.0, D + 0.1), 0.10, "Metal")
    # o abrigo, semienterrado, com a grama no teto
    R.rounded(part, (bx0 + bx1) / 2, by0 + 4.6, 7.6, 4.2, 1.6, D, D + 3.2, "Concrete", bevel=0.5)
    R.rounded(part, (bx0 + bx1) / 2, by0 + 4.6, 6.6, 3.2, 1.2, D + 3.2, D + 3.32, "Livery2", bevel=0.05)
    span(part, (bx0 + bx1) / 2 - 1.1, (bx0 + bx1) / 2 + 1.1, by0 + 8.76, by0 + 8.86, D, D + 2.4, "Accent")
    part.box(((bx0 + bx1) / 2, by0 + 8.9, D + 2.8), (2.6, 0.12, 0.2), "LightPanel")
    for k in range(5):
        x = bx0 + 4.6 + k * 2.4
        span(part, x - 0.05, x + 0.05, by1 - 1.55, by1 - 1.45, D, D + 2.6, "Metal")


def arm(part):
    """Braço umbilical fechado: o pivô na dobradiça, o foguete em +X. Duas laterais brancas com os vãos triangulares, as linhas por dentro e a ponta
    com o fole."""
    L_, hw, h0, h1 = P.arm_length, 0.95, 1.35, 1.0
    part.tube((0, 0, -1.72), (0, 0, 1.72), 0.36, "Metal", 28, caps=True)
    half = lambda x: h0 + (h1 - h0) * x / L_  # noqa: E731
    x0, x1 = 0.30, L_ - 1.3
    for s in (-1, 1):
        y = s * hw
        for q in (-1, 1):
            part.beam((x0, y, q * half(x0)), (x1, y, q * half(x1)), 0.22, "Body", height=0.34)
            part.beam((x0, y + s * 0.112, q * half(x0)), (x1, y + s * 0.112, q * half(x1)), 0.012, "Accent" if q < 0 else "Livery", height=0.16)
        n = 7
        for k in range(n):
            xa, xb = x0 + (x1 - x0) * k / n, x0 + (x1 - x0) * (k + 1) / n
            q = 1 if k % 2 else -1
            part.beam((xa, y, -q * half(xa)), (xb, y, q * half(xb)), 0.16, "Body", height=0.26)
        span(part, x0 - 0.2, x0 + 0.2, y - 0.12, y + 0.12, -half(0), half(0), "Body")
    span(part, -0.1, 0.5, -hw, hw, -0.9, 0.9, "Livery")
    n = 12
    for k in range(n):                  # piso e cobertura em placas
        xa, xb = x0 + (x1 - x0) * k / n + 0.02, x0 + (x1 - x0) * (k + 1) / n - 0.02
        part.quad([(xa, -hw, -half(xa) + 0.10), (xb, -hw, -half(xb) + 0.10), (xb, hw, -half(xb) + 0.10), (xa, hw, -half(xa) + 0.10)], "Metal", normal=(0, 0, 1))
        part.quad([(xa, -hw, -half(xa) + 0.06), (xb, -hw, -half(xb) + 0.06), (xb, hw, -half(xb) + 0.06), (xa, hw, -half(xa) + 0.06)], "Metal", normal=(0, 0, -1))
        part.quad([(xa, -hw, half(xa) + 0.18), (xb, -hw, half(xb) + 0.18), (xb, hw, half(xb) + 0.18), (xa, hw, half(xa) + 0.18)], "Body", normal=(0, 0, 1), panel=(k % 3) * 0.4)
        part.quad([(xa, -hw, half(xa) + 0.12), (xb, -hw, half(xb) + 0.12), (xb, hw, half(xb) + 0.12), (xa, hw, half(xa) + 0.12)], "Livery2", normal=(0, 0, -1))
    for y, z, r, slot in ((-0.5, -0.5, 0.20, "Body"), (0.5, -0.5, 0.20, "Livery"), (-0.5, 0.15, 0.10, "Metal"), (0.5, 0.15, 0.10, "Accent"), (0.0, 0.5, 0.15, "Livery2")):
        part.tube((0.4, y, z), (L_ - 0.5, y, z * 0.75), r, slot, 18)
        for k in range(5):
            x = 1.6 + k * 2.2
            part.tube((x, y, z + (z * 0.75 - z) * (x - 0.4) / (L_ - 0.9)), (x + 0.10, y, z + (z * 0.75 - z) * (x - 0.3) / (L_ - 0.9)), r * 1.35, "Metal", 18, caps=True, smooth=False)
    R.rounded(part, L_ - 0.85, 0, 0.45, 1.10, 0.15, -1.15, 1.15, "Body", bevel=0.10)
    span(part, L_ - 1.31, L_ - 0.39, -1.11, 1.11, -0.30, 0.02, "Accent")
    for k in range(5):                  # o fole e a placa que encosta no casco
        span(part, L_ - 0.40 + k * 0.06, L_ - 0.37 + k * 0.06, -0.85, 0.85, -0.85, 0.85, "Dark")
        span(part, L_ - 0.37 + k * 0.06, L_ - 0.34 + k * 0.06, -0.80, 0.80, -0.80, 0.80, "Dark")
    span(part, L_ - 0.10, L_, -0.85, 0.85, -0.85, 0.85, "Metal")


def crew_arm(part):
    """A passarela da tripulação: um túnel de vidro com costelas brancas, o piso aceso e a sala branca na ponta."""
    L_ = P.arm_length
    part.tube((0, 0, -2.2), (0, 0, 2.2), 0.36, "Metal", 28, caps=True)
    hw, zf, zt = 1.25, -1.15, 1.55
    xr = L_ - 4.6                       # onde começa a sala
    sect = [(-hw, zf), (-hw - 0.12, zf + 1.1), (-hw + 0.05, zt - 0.5), (-hw + 0.45, zt - 0.08), (0.0, zt + 0.06), (hw - 0.45, zt - 0.08), (hw - 0.05, zt - 0.5), (hw + 0.12, zf + 1.1), (hw, zf)]
    span(part, 0.0, xr, -hw, hw, zf - 0.35, zf, "Body")
    for s in (-1, 1):
        span(part, 0.4, xr, s * (hw - 0.22) - 0.04, s * (hw - 0.22) + 0.04, zf, zf + 0.015, "LightPanel")
        part.beam((0.2, s * (hw + 0.14), zf - 0.18), (xr, s * (hw + 0.14), zf - 0.18), 0.02, "Livery", height=0.26)
        part.beam((0.2, s * (hw + 0.06), zf + 1.05), (xr, s * (hw + 0.06), zf + 1.05), 0.05, "Accent")
    n = 9
    for k in range(n + 1):
        x = 0.35 + (xr - 0.35) * k / n
        part.sweep([(x, y, z) for y, z in sect], [0.09] * len(sect), "Body", sides=8)
        if k < n:
            xb = 0.35 + (xr - 0.35) * (k + 1) / n
            if k % 3 != 1:              # dois vãos envidraçados, um aberto: dá para ver o piso aceso
                sheet(part, [[(x + 0.08, y, z) for y, z in sect[0:4]], [(xb - 0.08, y, z) for y, z in sect[0:4]]], "Glass", lambda c: (0, c.y, 0))
                sheet(part, [[(x + 0.08, y, z) for y, z in sect[5:9]], [(xb - 0.08, y, z) for y, z in sect[5:9]]], "Glass", lambda c: (0, c.y, 0))
            sheet(part, [[(x, y, z + 0.05) for y, z in sect[3:6]], [(xb, y, z + 0.05) for y, z in sect[3:6]]], "Body", lambda c: (0, 0, 1))
            sheet(part, [[(x, y, z - 0.02) for y, z in sect[3:6]], [(xb, y, z - 0.02) for y, z in sect[3:6]]], "Livery2", lambda c: (0, 0, -1))
    for s in (-1, 1):                   # a treliça de baixo, que segura o balanço
        part.beam((0.0, s * 0.7, zf - 0.6), (xr + 1.0, s * 0.7, zf - 0.4), 0.14, "Accent")
    # a sala branca
    xc, hx = L_ - 2.65, 2.0
    R.rounded(part, xc, 0, hx, 2.0, 0.45, zf - 0.45, zt + 0.35, "GlossWhite", bevel=0.25, seg=8)
    for s in (-1, 1):
        R.rounded(part, xc, s * 1.995, 1.05, 0.03, 0.02, zf + 0.9, zf + 1.9, "Glass")
        R.rounded(part, xc, s * 1.99, 1.97, 0.03, 0.02, zf + 0.25, zf + 0.48, "Livery")
        part.box((xc, s * 2.02, zt + 0.02), (3.0, 0.02, 0.05), "LightPanel")
    R.rounded(part, xc - 0.5, 0, 0.8, 0.9, 0.1, zt + 0.35, zt + 1.0, "Livery2", bevel=0.05)
    for k in range(7):                  # o fole que abraça a cápsula
        g = 0.04 if k % 2 else 0.0
        span(part, L_ - 0.66 + k * 0.09, L_ - 0.58 + k * 0.09, -1.15 + g, 1.15 - g, zf + g, zt - 0.2 - g, "Dark" if k % 2 else "Livery2")


def crane(part):
    """O guindaste do topo: pivô no rolamento, a lança em +X. Parado, o código o deixa virado para o outro lado do foguete."""
    solid_lathe(part, [(0.0, 0.0), (1.9, 0.0), (1.9, 0.7), (1.5, 0.9), (0.0, 0.9)], "Dark", 48)
    R.rounded(part, -1.2, 0, 3.4, 1.6, 0.4, 0.9, 3.6, "Body", bevel=0.25)
    span(part, -4.4, 2.0, -1.62, 1.62, 1.5, 2.0, "Livery")
    put(part, 1.6, 2.5, 1.0, 0, lambda: (R.rounded(part, 0, 0, 1.3, 0.85, 0.3, 0.0, 2.3, "Glass", bevel=0.2), span(part, -1.3, 1.1, -0.87, 0.87, 0.0, 0.5, "Body"), span(part, -1.32, 1.2, -0.88, 0.88, 2.2, 2.35, "Body")))
    tip, tail, z = 31.0, -13.0, 4.0
    hgt = lambda x: 2.6 - 1.5 * x / tip if x > 0 else 2.6  # noqa: E731
    n = 14
    for s in (-1, 1):
        part.beam((tail, s * 1.1, z), (tip, s * 0.8, z), 0.30, "Body", height=0.42)
    part.beam((-3.0, 0, z + 2.6), (0.5, 0, z + 2.6), 0.36, "Body")
    part.beam((0.5, 0, z + 2.6), (tip, 0, z + hgt(tip)), 0.32, "Body")
    for k in range(n):
        xa, xb = 0.5 + (tip - 0.5) * k / n, 0.5 + (tip - 0.5) * (k + 1) / n
        xm = (xa + xb) / 2
        for s in (-1, 1):
            w = lambda x: s * (1.1 - 0.3 * max(x, 0) / tip)  # noqa: E731, B023
            part.beam((xa, w(xa), z), (xm, 0, z + hgt(xm)), 0.14, "Body")
            part.beam((xb, w(xb), z), (xm, 0, z + hgt(xm)), 0.14, "Body")
        part.beam((xa, -1.0, z), (xb, 1.0, z), 0.10, "Body")
    for s in (-1, 1):
        part.beam((-3.0, 0, z + 2.6), (tail + 1.0, s * 1.1, z + 0.2), 0.22, "Body")
        part.beam((-3.0, s * 1.0, z), (-3.0, 0, z + 2.6), 0.22, "Body")
        part.beam((1.0, s * 1.1, 3.5), (3.6, s * 1.0, z), 0.3, "Body")
        part.beam((-4.0, s * 1.1, 3.5), (-5.4, s * 1.1, z), 0.3, "Body")
        rail(part, (-12.0, s * 1.35, z + 0.2), (-3.4, s * 1.35, z + 0.2))
    for k in range(3):                  # contrapesos
        R.rounded(part, tail + 1.0 + k * 1.25, 0, 0.58, 1.6, 0.12, z - 2.2, z + 0.5, "Concrete" if k != 1 else "Accent", bevel=0.08)
    xt = 22.0                           # carro, cabos e o moitão
    part.box((xt, 0, z - 0.45), (2.4, 2.2, 0.35), "Accent")
    for dx in (-0.9, 0.9):
        for s in (-1, 1):
            part.tube((xt + dx, s * 0.72, z - 0.30), (xt + dx, s * 1.0, z - 0.30), 0.22, "Dark", 18, caps=True)
    zh = z - 9.0
    for dx in (-0.4, 0.4):
        for s in (-1, 1):
            part.tube((xt + dx, s * 0.25, z - 0.5), (xt + dx * 0.7, s * 0.25, zh + 0.9), 0.025, "Dark", 6)
    R.rounded(part, xt, 0, 0.55, 0.38, 0.12, zh, zh + 1.1, "Accent", bevel=0.08)
    part.sweep([(xt, 0, zh), (xt, 0, zh - 0.5), (xt + 0.32, 0, zh - 0.85), (xt + 0.12, 0, zh - 1.25), (xt - 0.28, 0, zh - 1.1), (xt - 0.36, 0, zh - 0.82)], [0.13, 0.13, 0.15, 0.17, 0.13, 0.05], "Metal", sides=12, cap=True)
    solid_lathe(part, [(0.55, z + 0.2), (0.55, z + 1.3)], "Dark", 24, (-6.5, 0.0))
    G.lamp(part, tip - 0.2, 0.0, z + hgt(tip) + 0.3, 0.25)
    G.lamp(part, -3.0, 0.0, z + 2.95, 0.25)


# --- Água, propelentes, energia ------------------------------------------------------------------------------------------------------------------

def water_tower(part):
    """O reservatório do dilúvio: um cálice branco de 72 m, com nervuras que abrem do fuste até a bacia, e as adutoras até a mesa."""
    x, y = P.water
    zt = P.water_top
    stem = [(7.6, D), (7.6, D + 0.8), (5.2, D + 1.4)]
    solid_lathe(part, stem, "Concrete", 72, (x, y))
    prof = [(4.6 - 2.2 * math.sin(math.pi / 2 * min(t * 1.6, 1.0)) + 8.8 * max(0.0, (t - 0.60) / 0.40) ** 2.1, D + 1.4 + (54.0 - D - 1.4) * t) for t in (k / 40 for k in range(41))]
    part.lathe(prof, "Body", 96, offset=(x, y))
    rw = prof[-1][0]
    bowl = [(rw, 54.0), (rw + 0.25, 55.0), (rw + 0.3, 66.0), (rw - 0.1, 67.2)]
    part.lathe(bowl, "Body", 96, offset=(x, y))
    part.lathe([(rw - 0.1, 67.2)] + [(rw * math.cos(a) * 0.985, 67.2 + 3.2 * math.sin(a)) for a in (math.pi / 2 * k / 12 for k in range(1, 13))], "GlossWhite", 96, offset=(x, y))
    for z0, z1, slot in ((58.6, 64.4, "Livery"), (57.9, 58.2, "Accent"), (64.8, 65.1, "Accent")):
        part.lathe([(rw + 0.36, z0), (rw + 0.36, z1)], slot, 96, offset=(x, y))
    for k in range(24):                 # nervuras: acompanham o perfil e morrem na bacia
        a = TAU * k / 24
        rib = [(r + 0.02, z) for r, z in prof[6:]]
        outer = [(r + 0.05 + 0.55 * math.sin(math.pi * j / (len(rib) - 1)), z) for j, (r, z) in enumerate(rib)]
        c, s = math.cos(a), math.sin(a)
        t = Vector((-s, c, 0)) * 0.09
        for j in range(len(rib) - 1):
            (r0, z0), (r1, z1), (q0, w0), (q1, w1) = rib[j], rib[j + 1], outer[j], outer[j + 1]
            pt = lambda r, z, f: Vector((x + r * c, y + r * s, z)) + t * f  # noqa: E731
            for f in (-1, 1):
                part.quad([pt(r0, z0, f), pt(q0, w0, f), pt(q1, w1, f), pt(r1, z1, f)], "Body", normal=t * f)
            part.quad([pt(q0, w0, -1), pt(q0, w0, 1), pt(q1, w1, 1), pt(q1, w1, -1)], "Body", normal=(c, s, 0))
    ring = [(x + (rw + 1.3) * math.cos(TAU * k / 72), y + (rw + 1.3) * math.sin(TAU * k / 72)) for k in range(73)]
    solid_lathe(part, [(rw + 0.2, 54.9), (rw + 1.4, 54.9), (rw + 1.4, 55.05), (rw + 0.2, 55.05)], "Metal", 96, (x, y))
    for dz in (0.55, 1.1):
        part.sweep([(u, v, 55.05 + dz) for u, v in ring], [0.03] * 73, "Accent", sides=6)
    for u, v in ring[:-1:3]:
        part.tube((u, v, 55.05), (u, v, 56.15), 0.028, "Accent", 6)
    part.sweep([(x + (rw + 0.42) * math.cos(TAU * k / 96), y + (rw + 0.42) * math.sin(TAU * k / 96), 54.6) for k in range(97)], [0.09] * 97, "LightPanel", sides=6)
    part.tube((x, y, 70.2), (x, y, zt - 0.6), 0.08, "Metal", 10)
    G.lamp(part, x, y, zt - 0.5, 0.3)
    span(part, x - 1.1, x + 1.1, y - 7.75, y - 7.5, D, D + 0.8, "Accent")
    span(part, x - 0.7, x + 0.7, y - 4.75, y - 4.4, D + 1.4, D + 3.8, "Livery")
    # adutoras: quatro tubos de 1,4 m, com as válvulas rápidas, até a mesa
    for k in range(4):
        r, zz = 0.70, D + 1.0
        xx = x - 10.2 - k * 1.9
        ya = y + 2.4 - k * 1.6
        yb = 12.6 - k * 1.75
        pipe(part, [(x - 4.4, ya, zz), (xx, ya, zz), (xx, yb, zz), (P.table[0] + 0.2, yb, zz)], r, "Livery")
        for s_ in (0.30, 0.62):
            yy = ya + (yb - ya) * s_
            span(part, xx - 0.45, xx + 0.45, yy - 0.5, yy + 0.5, D, D + 0.5, "Concrete")
        yy = ya + (yb - ya) * (0.42 + 0.05 * k)
        part.tube((xx, yy - 0.35, zz), (xx, yy + 0.35, zz), r * 1.45, "Metal", 32, caps=True, smooth=False)
        part.tube((xx, yy, zz + r), (xx, yy, zz + r + 0.9), 0.20, "Metal", 18)
        R.rounded(part, xx, yy, 0.42, 0.42, 0.08, zz + r + 0.9, zz + r + 1.7, "Accent", bevel=0.05)


def basin(part):
    """A bacia que recolhe a água do dilúvio, filtra e devolve ao reservatório."""
    x0, x1, y0, y1 = P.solids["Bacia"][2:]
    for xa, xb, ya, yb in ((x0, x1, y0, y0 + 0.5), (x0, x1, y1 - 0.5, y1), (x0, x0 + 0.5, y0, y1), (x1 - 0.5, x1, y0, y1)):
        span(part, xa, xb, ya, yb, D, D + 1.3, "Concrete")
    part.quad([(x0, y0, D + 0.85), (x1, y0, D + 0.85), (x1, y1, D + 0.85), (x0, y1, D + 0.85)], "Glass", normal=(0, 0, 1))
    for k in range(1, 4):
        xx = x0 + (x1 - x0) * k / 4
        span(part, xx - 0.2, xx + 0.2, y0 + (4 if k % 2 else 0), y1 - (0 if k % 2 else 4), D, D + 1.15, "Concrete")
    span(part, x0, x1, (y0 + y1) / 2 - 0.7, (y0 + y1) / 2 + 0.7, D + 1.35, D + 1.45, "Metal")
    for s in (-1, 1):
        rail(part, (x0, (y0 + y1) / 2 + s * 0.68, D + 1.45), (x1, (y0 + y1) / 2 + s * 0.68, D + 1.45))
    for k in range(3):                  # bombas de retorno
        G.put(part, x0 + 5.0 + k * 6.0, y1 + 2.4, 0.0, 0, lambda: DP.pump_skid(part, 0.0, 0.0, "Livery"))
        pipe(part, [(x0 + 5.85 + k * 6.0, y1 + 2.4, D + 1.9), (x0 + 5.85 + k * 6.0, y1 + 2.4, D + 2.5), (x0 + 5.85 + k * 6.0, y1 - 0.2, D + 2.5), (x0 + 5.85 + k * 6.0, y1 - 1.5, D + 1.0)], 0.16, "Body", flanges=False)
    pipe(part, [(x0, y0 + 4.0, D + 0.5), (P.pit_half + 0.5, y0 + 4.0, D + 0.5)], 0.45, "Body")


def propellants(part):
    """As duas esferas de espera, a casa de válvulas e a ponte de tubos que vem do depósito."""
    for name, slot, band in (("EsferaSul", "GlossWhite", "Livery"), ("EsferaNorte", "GlossWhite", "Accent")):
        x0, x1, y0, y1 = P.solids[name][2:]
        x, y, s = (x0 + x1) / 2, (y0 + y1) / 2, 1 if y0 > 0 else -1
        zc = G.cryo_sphere(part, x, y, 7.0, slot, 10, band)
        for xa, xb, ya, yb in ((x0, x1, y0, y0 + 0.3), (x0, x1, y1 - 0.3, y1), (x0, x0 + 0.3, y0, y1), (x1 - 0.3, x1, y0, y1)):
            span(part, xa, xb, ya, yb, D, D + 1.0, "Concrete")
        for k, r in enumerate((0.36, 0.20)):
            xx = x + 0.8 + k * 1.1
            pipe(part, [(x + k * 0.6, y, zc - 6.8), (x + k * 0.6, y, D + 1.6 + k * 0.7), (xx, y, D + 1.6 + k * 0.7), (xx, s * 7.9, D + 1.6 + k * 0.7)], r, "Body" if k == 0 else "Metal")
        G.valve(part, x + 0.8, s * 16.0, D + 1.9, 1.3, 0.16)
        for yy in (12.0, 18.0, 23.0):
            span(part, x + 0.4, x + 2.4, s * yy - 0.2, s * yy + 0.2, D, D + 1.2, "Concrete")
    x0, x1, y0, y1 = P.solids["Valvulas"][2:]
    DP.panels(part, x0, x1, y0, y1, D, D + 5.2, 2, 4, 5)
    span(part, x0 - 0.5, x1 + 0.5, y0 - 0.5, y1 + 0.5, D + 5.35, D + 5.7, "Livery")
    DP.solar(part, x0, x1, y0, y1, D + 5.75, 6, 9, 0.3)
    span(part, x1, x1 + 0.06, -3.5, 3.5, D + 0.6, D + 3.6, "Glass")
    span(part, x1, x1 + 0.10, 5.0, 6.6, D, D + 2.6, "Accent")
    bx0, bx1, by0, by1 = P.solids["Ponte"][2:]
    for a, b in ((bx0, bx1 + 1.6),):           # a ponte que chega do depósito
        z = D + 7.15
        for y, r, slot in ((-1.8, 0.42, "Body"), (-0.7, 0.30, "Metal"), (0.2, 0.30, "Livery"), (1.0, 0.16, "Metal"), (1.8, 0.42, "Body")):
            part.tube((a, y, z + 0.25 + r), (b, y, z + 0.25 + r), r, slot, 20, caps=True)
        for s in (-1, 1):
            part.box(((a + b) / 2, s * 2.5, z), (b - a, 0.24, 0.40), "Body")
            part.box(((a + b) / 2, s * 2.62, z), (b - a, 0.02, 0.18), "Accent")
        m = max(2, round((b - a) / 8.0))
        for k in range(m + 1):
            x = min(max(a + (b - a) * k / m, a + 0.6), b - 0.6)
            part.box((x, 0, z), (0.4, 5.0, 0.4), "Body")
            if x < x0 - 1.0:
                part.box((x, 0, D + 1.9), (0.8, 1.4, 3.8), "Concrete")
                for s in (-1, 1):
                    part.beam((x, s * 0.4, D + 3.4), (x, s * 2.3, z - 0.1), 0.5, "Concrete", height=0.6)
    for y in (-1.8, 1.8):               # descidas para a casa de válvulas
        part.tube((x0 + 0.8, y, D + 5.6), (x0 + 0.8, y, D + 7.8), 0.42, "Body", 20, caps=True)


def culverts(part):
    """Da casa de válvulas à torre, os tubos vão em duas canaletas com tampas, por fora dos elevadores."""
    x1 = P.solids["Valvulas"][3]
    for s, slot in ((-1, "Body"), (1, "Livery")):
        y = s * 5.6
        xa, xb = x1 + 1.6, CX - 6.0
        for q in (-1, 1):
            span(part, xa, xb, y + q * 0.95 - 0.12, y + q * 0.95 + 0.12, D, D + 0.75, "Concrete")
        n = round((xb - xa) / 1.2)
        for k in range(n):
            if k not in (1, 4):         # duas tampas fora do lugar deixam ver os tubos
                span(part, xa + k * (xb - xa) / n + 0.03, xa + (k + 1) * (xb - xa) / n - 0.03, y - 1.05, y + 1.05, D + 0.75, D + 0.82, "Metal")
        for dy, r, sl in ((-0.45, 0.34, slot), (0.42, 0.22, "Metal")):
            pipe(part, [(x1 - 0.1, y + dy, D + 1.9), (x1 + 0.9, y + dy, D + 1.9), (x1 + 0.9, y + dy, D + 0.38), (xb, y + dy, D + 0.38)], r, sl, flanges=False)


def energy(part):
    """Casa de energia e controle local, sob um teto solar."""
    x0, x1, y0, y1 = P.solids["Energia"][2:]
    DP.panels(part, x0 + 1, x1 - 1, y0 + 1, y1 - 7, D, D + 5.0, 1, 7, 4)
    for k in range(6):
        x = x0 + 3.2 + k * 2.7
        span(part, x - 1.0, x + 1.0, y0 + 0.90, y0 + 1.0, D + 1.4, D + 3.6, "Glass")
    span(part, x0 - 0.6, x1 + 0.6, y0 - 0.4, y1 - 5.6, D + 5.6, D + 5.95, "Livery")
    DP.solar(part, x0 - 0.2, x1 + 0.2, y0, y1 - 6.0, D + 6.0, 8, 9, 0.35)
    for k in range(4):                  # baterias em gabinetes
        R.rounded(part, x0 + 3.0 + k * 4.6, y1 - 3.0, 1.9, 1.2, 0.10, D + 0.2, D + 2.7, "Body", bevel=0.05)
        span(part, x0 + 1.1 + k * 4.6, x0 + 4.9 + k * 4.6, y1 - 4.25, y1 - 1.75, D, D + 0.2, "Concrete")
        for j in range(5):
            part.box((x0 + 1.9 + k * 4.6 + j * 0.55, y1 - 1.79, D + 1.6), (0.40, 0.02, 1.5), "Dark")
        part.box((x0 + 3.0 + k * 4.6, y1 - 1.78, D + 2.52), (3.0, 0.02, 0.06), "ScreenLine")
    G.tray(part, (x0 + 6.0, y0 + 1.0, D + 0.5), (x0 + 6.0, 47.0, D + 0.5), 0.8, 7)


def lightning(part):
    """Quatro agulhas brancas de 165 m, com os cabos que fecham o teto de proteção sobre o foguete."""
    tips = []
    for x, y, top in P.masts:
        zt = top - 9.0
        R.rounded(part, x, y, 3.2, 3.2, 0.6, D, D + 1.2, "Concrete", bevel=0.2)
        yaw = math.atan2(-y, -x)
        prof = [(2.1 - 1.75 * t ** 0.8, D + 1.2 + (zt - D - 1.2) * t) for t in (k / 24 for k in range(25))]
        def needle():                   # seção de três lados arredondados  # noqa: E306
            rows = [[(r * (1 + 0.22 * math.cos(3 * a)) * math.cos(a), r * (1 + 0.22 * math.cos(3 * a)) * math.sin(a), z) for a in (TAU * k / 48 for k in range(49))] for r, z in prof]
            for j, (a, b) in enumerate(zip(rows, rows[1:])):
                sheet(part, [a, b], "Accent" if j in (19, 21) else "Livery" if j == 20 else "Body", lambda c: (c.x, c.y, 0))
            for j in (6, 12, 18, 24):
                r, z = prof[min(j, 24)]
                solid_lathe(part, [(r * 1.28, z - 0.1), (r * 1.28 + 0.12, z - 0.1), (r * 1.28 + 0.12, z + 0.12), (0.0, z + 0.12)], "Metal", 32)
            part.box((2.35, 0, D + 2.5), (0.10, 1.0, 2.2), "Accent")
        part.transformed(Matrix.Translation((x, y, 0)) @ Matrix.Rotation(yaw, 4, "Z"), needle)
        insulator(part, (x, y, zt + 0.1), (x, y, zt + 4.2), 0.42, "GlossWhite")
        part.tube((x, y, zt + 4.1), (x, y, top - 0.6), 0.07, "Metal", 12)
        part.lathe([(0.07, top - 0.6), (0.0, top)], "Nozzle", 12, offset=(x, y))
        for j in (12, 24):
            r, z = prof[j]
            G.lamp(part, x + (r + 0.4) * math.cos(yaw), y + (r + 0.4) * math.sin(yaw), z + 0.25, 0.3)
        tips.append(Vector((x, y, zt + 4.3)))
    order = (0, 1, 3, 2)
    for a, b in zip(order, order[1:] + order[:1]):
        wire(part, tips[a], tips[b], 5.0, 0.035)
    wire(part, tips[0], tips[3], 6.0, 0.035)
    wire(part, tips[1], tips[2], 6.0, 0.035)


def build(name=L.N3_ASSET, mesa=table):
    part = G.new(name)
    pit(part)
    mesa(part)
    tower(part)
    water_tower(part)
    basin(part)
    propellants(part)
    culverts(part)
    energy(part)
    lightning(part)
    for x, y, h in ((13.0, 28.0, 26.0), (20.0, -24.0, 26.0), (-14.0, 34.0, 26.0), (-14.0, -34.0, 26.0), (52.0, 12.0, 22.0), (52.0, -12.0, 22.0)):
        G.flood_mast(part, x, y, h, (0.0, 0.0, 45.0), 3, 4)
    for name, p in P.cameras.items():
        G.camera_post(part, name, p, base=D if "Deck" in name else P.table_top if "Table" in name else None)
    for y in (-9.4, 9.4):               # a faixa do caminho do foguete e os balizadores acesos
        for k in range(12):
            x = 17.0 + k * 3.8
            if y > 0 and x < 27.0:      # as adutoras passam aqui
                continue
            solid_lathe(part, [(0.12, D), (0.12, D + 0.85)], "Metal", 18, (x, y))
            solid_lathe(part, [(0.11, D + 0.85), (0.11, D + 0.97)], "LightPanel", 18, (x, y))
            solid_lathe(part, [(0.13, D + 0.97), (0.13, D + 1.02), (0.0, D + 1.02)], "Metal", 18, (x, y))
    G.tray(part, (CX - 2.0, 11.6, D + 0.5), (CX - 2.0, 47.0, D + 0.5), 0.8, 7)
    G.tray(part, (CX - 2.0, 47.0, D + 0.5), (-44.0, 47.0, D + 0.5), 0.8, 7)
    for x, y in ((-34.0, 24.0), (-34.0, -24.0), (32.0, 14.0), (44.0, -24.0)):
        from build_support import hydrant
        hydrant(part, x, y)
    return part


def make(name, fn):
    part = G.new(name)
    fn(part)
    return part


PIECES = {"SM_LaunchPad_N3_Arm": lambda: make("SM_LaunchPad_N3_Arm", arm), "SM_LaunchPad_N3_CrewArm": lambda: make("SM_LaunchPad_N3_CrewArm", crew_arm),
          "SM_LaunchPad_N3_Crane": lambda: make("SM_LaunchPad_N3_Crane", crane)}


def check(part, pieces):
    pts = [v.co.copy() for v in part.bm.verts]
    for sock, name in (("Arm_S2", "SM_LaunchPad_N3_Arm"), ("Arm_Fairing", "SM_LaunchPad_N3_Arm"), ("Arm_Crew", "SM_LaunchPad_N3_CrewArm")):
        at = P.sockets[sock]
        pts += [v.co + Vector(at) for v in pieces[name].bm.verts]
        G.sweep_check(f"N3, {sock}", part, pieces[name], at, "Z", range(0, -71, -5), 1.3)
    G.sweep_check("N3, guindaste", part, pieces["SM_LaunchPad_N3_Crane"], P.sockets["Crane"], "Z", range(0, 360, 15), 2.2)
    G.rocket_check("N3", pts, CORES, P.clear, P.rest, P.rocket.length, P.engines, P.core_length + 4.0)


def mock_rocket(part):
    """O pesado de projeto, só para as imagens de revisão."""
    r = P.rocket.radius
    nose = lambda z0, h: [(r * math.cos(a) ** 0.8 if a < math.pi / 2 - 1e-6 else 0.0, z0 + h * math.sin(a)) for a in (math.pi / 2 * k / 18 for k in range(19))]  # noqa: E731
    for dy in CORES:
        o = (0.0, dy)
        solid_lathe(part, [(0.0, P.rest), (r, P.rest)], "Metal", 64, o)
        part.lathe([(r, P.rest), (r, 8.0)], "Dark", 64, offset=o)
        part.lathe([(r, 8.0), (r, P.core_length - 4)], "Body", 64, offset=o)
        part.lathe([(r + 0.01, 22.0), (r + 0.01, 34.0)], "Livery", 64, offset=o)
        for k in range(1, 8):
            part.lathe([(r + 0.02, 8 + k * 6.4), (r + 0.02, 8.1 + k * 6.4)], "Livery2", 64, offset=o)
        part.box((-r - 0.12, dy, 32.0), (0.34, 0.6, 50.0), "Body")
        for k in range(9):
            a = TAU * k / 8
            x, y = (0.0, dy) if k == 8 else (1.75 * math.cos(a), dy + 1.75 * math.sin(a))
            part.lathe([(0.65, 0.0), (0.48, 0.9), (0.22, 1.7), (0.28, 3.0)], "Nozzle", 32, offset=(x, y))
            part.lathe([(0.27, 3.0), (0.20, 1.7), (0.46, 0.9), (0.63, 0.0)], "Nozzle", 32, offset=(x, y))
        if dy:
            part.lathe([(r, P.core_length - 4)] + nose(P.core_length - 4, 8.0)[1:], "Body", 64, offset=o)
    part.lathe([(r, P.core_length - 4), (r, P.core_length + 3)], "Dark", 64)
    part.lathe([(r, P.core_length + 3), (r, 98.0)], "Body", 64)
    part.lathe([(r + 0.01, 86.0), (r + 0.01, 87.0)], "Accent", 64)
    part.lathe(nose(98.0, 12.0), "Body", 64)
    return part


POSTED = [("Arm_S2", "SM_LaunchPad_N3_Arm", 0.0), ("Arm_Fairing", "SM_LaunchPad_N3_Arm", 0.0), ("Arm_Crew", "SM_LaunchPad_N3_CrewArm", 0.0), ("Crane", "SM_LaunchPad_N3_Crane", 180.0)]
SHOTS = [("N3", (205.0, -150.0, 62.0), (-2.0, 4.0, 76.0), 31), ("N3_tras", (-190.0, -60.0, 60.0), (-12.0, 4.0, 74.0), 27), ("N3_mesa", (22.0, 17.0, 8.0), (-2.0, 0.0, 3.6), 24, 0.2),
         ("N3_vala", (2.5, 64.0, 3.0), (0.0, 0.0, -2.0), 26, 0.3), ("N3_bracos", (16.0, 26.0, 93.0), (-12.0, -1.0, 92.0), 24), ("N3_topo", (34.0, 44.0, 146.0), (-22.0, 0.0, 124.0), 28),
         ("N3_agua", (72.0, 8.0, 12.0), (26.0, 34.0, 30.0), 20), ("N3_esferas", (-84.0, 16.0, 22.0), (-46.0, 8.0, 5.0), 24), ("N3_elevadores", (-46.0, -20.0, 5.0), (-32.0, -2.0, 10.0), 22, 0.2),
         ("N3_fuga", (-46.0, -24.0, 108.0), (-33.0, -5.0, 99.0), 30), ("N3_cima", (-4.0, 0.0, 420.0), (-4.0, 0.1, 0.0), 50)]
