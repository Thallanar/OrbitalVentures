"""Nível 3 da plataforma de lançamento: a de ponta, para os pesados de três núcleos e 110 m. A cunha sob a mesa divide o jato em duas valas, a torre
é fechada por duas cascas brancas com os elevadores panorâmicos nas costas, e a água do dilúvio vem de um reservatório em forma de cálice. Os braços, a
passarela da tripulação e o guindaste são peças separadas."""

import math

from mathutils import Matrix, Vector

import antenna_props as A
import build_depot as DP
import build_hangar as B
import build_teststand as T
import container_props as CT
import ehouse_props as EH
import encaixe
import launchpad_levels_params as L
import pad_props as G
import pavilion_props as V
import props as R
from build_support import insulator, lattice, wire
from lab_props import solid_lathe

P, D, TAU = L.N3, L.D, 2 * math.pi
span, put, rail, pipe = G.span, G.put, G.rail, G.bend_pipe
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
            for x in (26.0, 40.0):      # linhas de água nas paredes, com os bicos: saem do pátio e passam por cima da mureta
                for q in (-1, 1):
                    za, w = P.pit_floor + (D - P.pit_floor) * (x - c) / (e - c), q * (h - 0.13)
                    pipe(part, [(x, w, za - 0.05), (x, w, D + 0.78), (x, q * (h + 1.0), D + 0.78), (x, q * (h + 1.0), D - 0.25)], 0.14, "Livery", flanges=False, bend=1.3)
                    span(part, x - 0.3, x + 0.3, *sorted((q * (h + 0.7), q * (h + 1.3))), D, D + 0.08, "Concrete")
                    for j in range(3):
                        z = za + 0.8 + j * 1.6
                        if z < D - 0.6:
                            part.tube((x, q * (h - 0.13), z), (x - 0.35, q * (h - 0.70), z - 0.1), 0.06, "Metal", 10, caps=True)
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
    c0 = math.atan2(hy, hx)
    corners = [(c0, hx, hy), (math.pi - c0, -hx, hy), (math.pi + c0, -hx, -hy), (TAU - c0, hx, -hy)]
    for k in range(n):
        t0, t1 = ts[k], ts[k + 1]
        mid = [(x, y) for a_, x, y in corners if t0 < a_ < t1]          # a quina da mesa entra na chapa: sem ela, sobrava um buraco em cada canto
        for z, slot, w in ((zt, "Metal", 1), (zb, "Dark", -1)):
            part.quad([(*q, z) for q in (inner(t0), outer(t0), *mid, outer(t1), inner(t1))], slot, normal=(0, 0, w))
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
    for a_, b_ in ((-13.75, -11.78), (-9.42, -7.0), (7.0, 13.75)):        # a leste, aberto na escada e no caminho do eretor
        rail(part, (hx - 0.25, a_, zt), (hx - 0.25, b_, zt), "Metal")
    for s in (-1,):                     # a escada larga da face leste; do outro lado chegam as adutoras
        for k in range(9):
            part.box((hx + 0.25 + k * 0.30, s * 10.6, zt - 0.14 - k * 0.27), (0.32, 2.2, 0.05), "Metal")
        for q in (-1, 1):
            a_, b_ = Vector((hx, s * 10.6 + q * 1.12, zt - 0.10)), Vector((hx + 2.85, s * 10.6 + q * 1.12, D))
            part.beam(a_, b_, 0.06, "Body", height=0.28)
            part.beam(a_ + up * 1.05, b_ + up * 1.05, 0.05, "Accent")
            part.tube((hx - 0.25, a_.y, zt + 0.95), a_ + up * 1.05, 0.024, "Accent", 6, caps=True)
            for t in (0.02, 0.35, 0.68, 0.98):
                part.tube(a_.lerp(b_, t), a_.lerp(b_, t) + up * 1.05, 0.025, "Accent", 8, caps=True)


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
        aa = sorted({0.0, 0.5, 1.0} | {c0 + g0 + (c1 - c0 - g0 - g1) * i / 9 for c0, c1, g0, g1 in ((0.0, 0.23, 0.0035, 0.0035), (0.23, 0.5, 0.0035, 0.00045), (0.5, 0.77, 0.00045, 0.0035), (0.77, 1.0, 0.0035, 0.0035)) for i in range(10)})
        zd = sorted({q for za, zb in zip(zs, zs[1:]) for q in (za, za + 0.04, (za + zb) / 2, zb - 0.04, zb)})
        for inset, way, slot, us, vs in ((0.015, 1, "Dark", aa, zd), (0.42, -1, "Livery2", [i / cols for i in range(cols + 1)], zz)):     # a chapa escura em que as placas se prendem, com as mesmas dobras delas, e o forro
            sheet(part, [[shell_point(a, rise(a, z), s, inset) for a in us] for z in vs], slot, lambda c, w=way: (w * (c.x - CX), w * c.y, 0))
        for e in (0.0, 1.0):            # as bordas, com a linha de luz do lado do foguete
            for za, zb in zip(zs, zs[1:]):
                q = [shell_point(e, rise(e, za), s), shell_point(e, rise(e, zb), s), shell_point(e, rise(e, zb), s, 0.42), shell_point(e, rise(e, za), s, 0.42)]
                part.quad(q, "Metal", normal=(0, -s, 0.0) if e else (0.2, -s, 0))
            line = [shell_point(e, z, s) + Vector((0.0, -s * 0.07, 0)) for z in zs[:-1]]
            part.sweep(line, [0.07] * len(line), "LightPanel", sides=8, cap=True)
            part.lathe([(0.0, line[-1].z - 0.005), (0.075, line[-1].z - 0.005), (0.075, line[-1].z + 0.03), (0.0, line[-1].z + 0.03)], "Metal", 10, offset=line[-1].xy[:], smooth=False)
        for z in LEVELS[1:]:            # as vigas que prendem a casca a cada piso
            for a in (0.22, 0.5, 0.78):
                q = shell_point(a, z - 0.11, s, 0.40)
                part.beam((min(CX + 5.2, max(CX - 5.6, q.x)), s * 5.8, z - 0.11), q, 0.18, "Body", height=0.20)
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
            floor_edges(part, z, k == STEPS)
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
    # cada par num plano, do mais grosso, na frente, à linha fina, atrás: assim a que vira para o braço não atravessa as que seguem para cima
    for y, back, r, slot, zt in ((-3.75, 0.95, 0.34, "Body", P.arms["Arm_S2"]), (3.75, 0.95, 0.34, "Livery", P.arms["Arm_S2"]), (-3.0, 1.75, 0.16, "Metal", P.arms["Arm_Fairing"]),
                                 (3.0, 1.75, 0.16, "Accent", P.arms["Arm_Fairing"]), (2.6, 2.25, 0.11, "Metal", P.tower_top - 8)):
        x = FACE - back
        end = zt - 1.6 if zt in P.arms.values() else zt - 0.2
        part.tube((x, y, D + 1.2), (x, y, end), r, slot, 20)
        for k, z in enumerate(LEVELS[1:]):
            if z + 2.3 < end:
                part.tube((x, y, z + 2.0), (x, y, z + 2.16), r * 1.35, "Metal", 20, caps=True, smooth=False)
                if k % 4 == 1 and z + 3.8 < end:
                    for j in range(6):
                        part.tube((x, y, z + 3.0 + j * 0.10), (x, y, z + 3.05 + j * 0.10), r * 1.28, "Metal", 20, caps=True, smooth=False)
        if zt in P.arms.values():       # a curva até a chapa de ligação do braço, na altura em que nenhum piso atrapalha
            h, q = arm_line(zt, r), math.copysign(0.52, y)
            pipe(part, [(x, y, zt - 1.7), (x, y, h), (x, q, h), (FACE - 0.16, q, h)], r, slot, flanges=False, bend=1.25)
            G.joint(part, Vector((x, y, zt - 1.6)), up, r)
            G.joint(part, Vector((FACE - 0.27, q, h)), Vector((1, 0, 0)), r)
    x = FACE - 2.25                     # a linha fina vai até o teto do último piso, onde alimenta o guindaste
    pipe(part, [(x, 2.6, P.tower_top - 8.3), (x, 2.6, P.tower_top - 0.15)], 0.11, "Metal", flanges=False)
    # mísulas das dobradiças: duas vigas até as bordas das cascas, e a chapa onde as linhas passam para as mangueiras do braço
    for z, h, crew in [(z, 3.9, False) for z in P.arms.values()] + [(P.crew_z, 4.9, True)]:
        for q in (-1, 1):
            zz = z + q * h / 2
            span(part, FACE - 2.4, P.hinge_x + 0.30, -0.6, 0.6, zz - 0.18, zz + 0.18, "Accent")
            for s in (-1, 1):
                e = shell_point(0.0, zz, s, 0.2)
                part.beam((e.x, s * (abs(e.y) - 0.02), zz), (P.hinge_x - 0.35, s * 0.4, zz), 0.28, "Accent")
                span(part, e.x - 0.12, e.x + 0.12, *sorted((e.y, e.y - s * 0.30)), zz - 0.35, zz + 0.35, "Metal")
            part.tube((P.hinge_x, 0, zz - 0.28), (P.hinge_x, 0, zz + 0.28), 0.42, "Metal", 28, caps=True)
        if not crew:
            span(part, FACE - 0.18, FACE + 0.10, -1.0, 1.0, z - h / 2 + 0.17, z + h / 2 - 0.17, "Livery2")
            for y, dz, r, slot in ((-0.52, -0.9, 0.17, "Body"), (0.52, -0.9, 0.17, "Livery"), (-0.52, 0.7, 0.10, "Metal"), (0.52, 0.7, 0.10, "Accent")):
                ahead = Vector((1, 0, 0))       # a mangueira sai reta do meio do encaixe, faz a curva e entra reta na coluna do braço
                a, b = Vector((FACE + 0.10, y, z + dz)), Vector((P.hinge_x - 0.31, y * 0.30, z + dz))
                G.joint(part, a + ahead * 0.06, ahead, r)
                part.tube(a + ahead * 0.08, a + ahead * 0.24, r * 1.22, slot, 24, caps=True, smooth=False)
                p0, p3 = a + ahead * 0.20, b
                p1, p2 = p0 + ahead * 0.40, p3 - ahead * 0.40
                part.sweep([p0 * (1 - t) ** 3 + p1 * 3 * t * (1 - t) ** 2 + p2 * 3 * t * t * (1 - t) + p3 * t ** 3 for t in (j / 14 for j in range(15))], [r] * 15, "Dark", sides=16)
                part.tube(b - ahead * 0.12, b + ahead * 0.02, r * 1.22, "Metal", 24, caps=True, smooth=False)
    crew_deck(part)
    elevators(part)
    roof(part)
    basket(part)


def bracket_heights():
    """As alturas ocupadas pelas dobradiças e pelas linhas dos braços na face leste: [(de, até)]."""
    out = [(z + q * 1.95 - 0.2, z + q * 1.95 + 0.2) for z in P.arms.values() for q in (-1, 1)] + [(P.crew_z + q * 2.45 - 0.2, P.crew_z + q * 2.45 + 0.2) for q in (-1, 1)]
    return out + [(z - 1.3, z + 1.3) for z in P.arms.values()]


def arm_line(z, r):
    """A altura em que uma linha de raio `r` cruza a borda do piso até o braço da altura `z`, longe de qualquer piso."""
    for dz in (0.0, 0.5, -0.5, 1.0, -1.0):
        if all(not lv - 0.50 - r < z + dz < lv + 0.12 + r for lv in LEVELS):
            return z + dz
    raise SystemExit(f"nível 3: não há passagem para a linha do braço em {z}")


def floor_edges(part, z, top):
    """O guarda-corpo de um piso e a ponte até cada elevador."""
    crew = z == crew_floor()            # este piso recebe a passarela e abre para as cestas de fuga
    for s in (-1, 1):
        y = s * 1.75
        span(part, CX - 6.95, CX - 5.85, y - 0.80, y + 0.80, z - 0.22, z, "Metal")
        for q in (-1, 1):
            rail(part, (CX - 6.68, y + q * 0.77, z), (CX - 5.85, y + q * 0.77, z))
        if not (crew and s < 0):
            rail(part, (CX - 5.82, s * 2.55, z), (CX - 5.82, s * 3.96, z))
        if top:
            continue
        rail(part, (CX - 5.82, s * 5.04, z), (CX - 5.82, s * 5.82, z))
        rail(part, (CX - 5.82, s * 5.82, z), (FACE - 0.6, s * 5.82, z))
    rail(part, (CX - 5.82, -0.95, z), (CX - 5.82, 0.95, z))
    if top:
        return
    if any(a < z + 1.2 and b > z - 0.1 for a, b in bracket_heights()):      # as peças dos braços passam aqui: o guarda-corpo recua para trás delas
        rail(part, (FACE - 2.75, -3.95, z), (FACE - 2.75, 3.95, z))
    elif crew:
        for s in (-1, 1):
            rail(part, (FACE - 0.32, s * 1.32, z), (FACE - 0.32, s * 4.4, z))
    else:
        rail(part, (FACE - 0.32, -4.4, z), (FACE - 0.32, 4.4, z))
    span(part, CX - 1.0, CX + 2.2, 3.0, 5.2, z, z + 0.06, "Dark")


def crew_floor():
    """A altura do piso da passarela da tripulação. Se um piso da torre passa a menos de 15 cm, é ele que serve."""
    z = P.crew_z - 1.15
    near = min(LEVELS, key=lambda lv: abs(lv - z))
    return near if abs(near - z) < 0.15 else z


def crew_deck(part):
    """O piso da tripulação, no nível da passarela: dos elevadores à dobradiça, com a saída para as cestas de fuga ao norte."""
    z = crew_floor()
    own = z not in LEVELS               # um piso só dela, entre dois da torre
    if own:
        for lv in LEVELS:
            if -0.22 < z - lv < 1.0 or -2.2 < z - lv < 0.0:
                print(f"nível 3: o piso da tripulação fica a {z - lv:.2f} m de um piso da torre")
        span(part, CX - 5.9, FACE - 0.20, -2.4, 2.4, z - 0.20, z, "Metal")
        for s in (-1, 1):
            y = s * 1.75
            span(part, CX - 6.95, CX - 5.85, y - 0.80, y + 0.80, z - 0.20, z, "Metal")
            rail(part, (CX - 6.68, s * 0.98, z), (CX - 5.85, s * 0.98, z))
            for x in (CX - 5.0, CX - 0.2, CX + 4.4):       # as vigas até a estrutura
                part.beam((x, s * 2.3, z - 0.30), (x, s * 4.4, z - 0.30), 0.18, "Body", height=0.22)
            span(part, CX - 5.9, FACE - 0.6, *sorted((s * 2.20, s * 2.36)), z - 0.42, z - 0.19, "Body")
        rail(part, (CX - 5.82, -0.95, z), (CX - 5.82, 0.95, z))
        rail(part, (CX - 6.68, 2.52, z), (CX - 5.85, 2.52, z))
        rail(part, (CX - 5.82, 2.36, z), (FACE - 0.35, 2.36, z))
        rail(part, (CX - 4.35, -2.36, z), (FACE - 0.35, -2.36, z))
    span(part, FACE - 0.36, FACE + 0.13, -1.35, 1.35, z - 0.16, z, "Metal")        # a soleira diante da passarela
    # a chapa de travessia, rente ao piso da passarela, até os dois lados da coluna dela: estreita, para a passarela girar por fora
    lip = max(z, P.crew_z - 1.15)
    span(part, FACE + 0.02, P.hinge_x - 0.38, -0.60, 0.60, lip + 0.003, lip + 0.018, "Metal")
    span(part, FACE + 0.02, FACE + 0.13, -0.60, 0.60, z - 0.02, lip + 0.018, "Metal")
    for s in (-1, 1):
        span(part, P.hinge_x - 0.40, P.hinge_x + 0.06, *sorted((s * 0.38, s * 0.60)), lip + 0.003, lip + 0.018, "Metal")
    for s in (-1, 1):
        if own:
            rail(part, (FACE - 0.33, s * 1.32, z), (FACE - 0.33, s * 2.36, z))
        rail(part, (FACE - 0.33, s * 1.32, z), (FACE + 0.10, s * 1.32, z))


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
            a = TAU * (k + 0.5) / 10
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
                part.tube((x, y + q, z + 2.665), (x, y + q, z1), 0.025, "Dark", 6)
        for z in (*LEVELS[1:], *([] if crew_floor() in LEVELS else [crew_floor()])):
            portal(part, x + r, y, z, 1)
        portal(part, x - r, y, D + 1.2, -1)
        solid_lathe(part, [(0.0, z1), (r + 0.25, z1), (r + 0.25, z1 + 1.6), (r - 0.1, z1 + 1.9), (0.0, z1 + 1.9)], "Body", 40, (x, y))
    R.rounded(part, x - 1.6, 0, 2.6, 4.2, 0.5, D + 1.2 + 3.2, D + 1.2 + 3.55, "Body", bevel=0.08)      # a marquise da entrada
    span(part, x - 3.9, x + 0.6, -4.0, 4.0, D + 4.36, D + 4.40, "LightPanel")
    for s in (-1, 1):
        part.tube((x - 3.6, s * 3.5, D), (x - 3.6, s * 3.5, D + 4.4), 0.10, "Metal", 16)
    for k in range(6):
        span(part, x - 3.4 - k * 0.32, x - 3.08 - k * 0.32, -3.0, 3.0, D, D + 1.2 - k * 0.2, "Concrete")


def portal(part, x, y, z, s):
    """A porta de um elevador no poço redondo, virada para +X ou −X: o marco, as duas folhas, a luz e o botão."""
    f = lambda u, o, zz: (x + s * o, y + u, zz)  # noqa: E731
    for a, b, c, d in ((-0.74, -0.58, 0.0, 2.36), (0.58, 0.74, 0.0, 2.36), (-0.74, 0.74, 2.20, 2.42)):
        CT.box(part, f, a, b, -0.32, 0.12, z + c, z + d, "Body")
    for a, b in ((-0.59, -0.006), (0.006, 0.59)):
        CT.box(part, f, a, b, -0.16, 0.02, z + 0.01, z + 2.21, "Livery2")
    CT.box(part, f, -0.60, 0.60, -0.17, 0.005, z, z + 2.21, "Dark")
    CT.box(part, f, -0.40, 0.40, 0.11, 0.128, z + 2.28, z + 2.33, "LightPanel")
    CT.box(part, f, 0.63, 0.69, 0.11, 0.135, z + 1.05, z + 1.25, "Dark")


def roof(part):
    z = P.tower_top
    span(part, CX - 6.0, FACE - 0.3, -5.9, 5.9, z - 0.3, z + 0.02, "Concrete")
    for a, b in ((-5.6, -1.2), (1.2, 5.6)):
        rail(part, (FACE - 0.4, a, z), (FACE - 0.4, b, z))
    # o pedestal do guindaste, com o rolamento
    solid_lathe(part, [(2.6, z), (2.6, z + 0.5), (1.75, z + 0.9), (1.55, z + 9.2), (2.0, z + 10.0), (2.0, P.crane_z - 0.35), (0.0, P.crane_z - 0.35)], "Body", 48, (CX, 0))
    part.lathe([(1.75, P.crane_z - 0.35), (1.75, P.crane_z - 0.03), (0.0, P.crane_z - 0.03)], "Metal", 48, offset=(CX, 0), smooth=False)
    part.lathe([(1.66, z + 5.0), (1.63, z + 6.6)], "Livery", 48, offset=(CX, 0))
    A.ladder(part, CX - 2.32, 0.0, z + 0.02, P.crane_z - 1.55, (-1, 0))
    for k in range(6):                  # os suportes da escada, do pedestal
        zz = z + 1.4 + k * 1.45
        part.box((CX - 1.94, 0, zz), (0.80, 0.48, 0.06), "Metal")
    for x, y in ((CX - 4.4, -3.4), (CX - 4.4, 3.4)):           # ventilação da torre
        R.rounded(part, x, y, 1.2, 1.3, 0.12, z, z + 1.5, "Livery2", bevel=0.06)
        solid_lathe(part, [(0.9, z + 1.5), (0.9, z + 1.75), (0.82, z + 1.75), (0.82, z + 1.6), (0.0, z + 1.6)], "Dark", 32, (x, y))
        for k in range(6):
            part.box((x, y, z + 1.68), (1.6, 0.10, 0.02), "Metal", rotation_z=math.pi * k / 6)
    for s in (-1, 1):
        p = shell_point(0.5, P.tower_top + (7.0 if s > 0 else 3.2), s, 0.2)
        G.lamp(part, p.x, p.y, p.z + 0.14, 0.3)
    x, y, zc = P.cameras["Camera_Tower"]
    part.beam((FACE - 0.3, y + 0.2, zc - 0.31), (x + 0.2, y, zc - 0.31), 0.16, "Metal")
    part.box((x, y, zc - 0.21), (0.24, 0.24, 0.10), "Metal")


def basket(part):
    """A saída de emergência da tripulação: a plataforma no nível da passarela, as cestas, os cabos até o abrigo e o colchão em que elas param."""
    z, hang = crew_floor(), 5.3
    x0, x1, y0, y1 = CX - 12.4, CX - 7.55, -9.8, -5.0
    span(part, x0, x1, y0, y1, z - 0.25, z, "Metal")
    span(part, x0, x1, y0, y1, z - 0.55, z - 0.25, "Accent")
    rail(part, (x0, y0, z), (x0, y1, z))
    rail(part, (x0, y1, z), (CX - 8.9, y1, z))
    rail(part, (x1, y0 + 0.3, z), (x1, y1, z))
    # o caminho do piso da tripulação até aqui, entre o elevador e a coluna
    own = z not in LEVELS
    span(part, CX - 6.95, CX - 4.4 if own else CX - 5.88, -3.95, -2.38, z - 0.20, z, "Metal")
    span(part, CX - 8.9, CX - 6.2, -5.02, -3.42, z - 0.20, z, "Metal")
    span(part, CX - 6.95, CX - 6.2, -3.95, -3.40, z - 0.20, z, "Metal")
    for a, b in (((-8.87, -4.95), (-8.87, -3.45)), ((-8.87, -3.45), (-7.0, -3.45)), ((-7.5, -4.98), (-6.23, -4.98)), ((-6.23, -4.98), (-6.23, -4.05)), *((((-5.0, -3.92), (-4.43, -3.92)), ((-4.43, -3.92), (-4.43, -2.42))) if own else ())):
        rail(part, (CX + a[0], a[1], z), (CX + b[0], b[1], z))
    e = shell_point(0.92, z - 4.5, -1, 0.02)
    part.beam((x1 - 0.4, y0 + 1.2, z - 0.4), e, 0.24, "Body")
    for x in (x0 + 0.3, x1 - 0.3):
        part.beam((x, y1 - 0.1, z - 0.4), (CX - 6.0, -4.5, z - 5.5), 0.28, "Body")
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
    xc, yw = bx0 + 4.7, by0 + 8.8           # a entrada: um pórtico de concreto, com a porta de aço recuada
    for a, b, c, d in ((xc - 1.55, xc - 1.15, D, D + 2.95), (xc + 1.15, xc + 1.55, D, D + 2.95), (xc - 1.55, xc + 1.55, D + 2.55, D + 2.95)):
        span(part, a, b, yw - 0.5, yw + 0.75, c, d, "Concrete")
    EH.double_door(part, lambda u, o, z_: (xc + u, yw + 0.20 + o, z_), -1.16, 1.16, D + 0.01, D + 2.30)
    span(part, xc - 0.8, xc + 0.8, yw + 0.40, yw + 0.52, D + 2.52, D + 2.56, "LightPanel")
    CT.panel_board(part, lambda u, o, z_: (xc + u, yw - 0.02 + o, z_), 2.6, D + 0.9, D)
    span(part, bx0 + 6.0, bx1 - 0.9, by1 - 3.2, by1 - 0.4, D, D + 0.05, "Accent")         # o colchão em que as cestas param
    span(part, bx0 + 6.1, bx1 - 1.0, by1 - 3.1, by1 - 0.5, D + 0.02, D + 0.22, "Dark")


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
            part.tube((xt + dx, s * 0.25, z - 0.61), (xt + dx * 0.7, s * 0.25, zh + 1.08), 0.025, "Dark", 6)
    R.rounded(part, xt, 0, 0.55, 0.38, 0.12, zh, zh + 1.1, "Accent", bevel=0.08)
    part.sweep([(xt, 0, zh), (xt, 0, zh - 0.5), (xt + 0.32, 0, zh - 0.85), (xt + 0.12, 0, zh - 1.25), (xt - 0.28, 0, zh - 1.1), (xt - 0.36, 0, zh - 0.82)], [0.13, 0.13, 0.15, 0.17, 0.13, 0.004], "Metal", sides=12, cap=True)
    part.tube((-6.5, -0.78, z + 0.85), (-6.5, 0.78, z + 0.85), 0.42, "Dark", 28, caps=True)        # o tambor do cabo, entre duas chapas
    for s in (-1, 1):
        part.tube((-6.5, s * 0.74, z + 0.85), (-6.5, s * 0.80, z + 0.85), 0.62, "Metal", 28, caps=True, smooth=False)
        part.beam((-6.5, s * 1.02, z + 0.15), (-6.5, s * 1.02, z + 1.05), 0.10, "Accent", height=0.7, up=(1, 0, 0))
        part.tube((-6.5, s * 0.78, z + 0.85), (-6.5, s * 1.10, z + 0.85), 0.10, "Metal", 14, caps=True)
    part.beam((-6.5, 0, z + 0.36), (0.5, 0, z + 2.44), 0.05, "Dark")
    G.lamp(part, tip - 0.2, 0.0, z + hgt(tip) + 0.3, 0.25)
    G.lamp(part, -2.9, 0.0, z + 2.89, 0.25)


# --- Água, propelentes, energia ------------------------------------------------------------------------------------------------------------------

def water_tower(part):
    """O reservatório do dilúvio: um cálice branco de 72 m, com nervuras que abrem do fuste até a bacia, e as adutoras até a mesa."""
    x, y = P.water
    zt = P.water_top
    stem = [(7.6, D), (7.6, D + 0.8), (5.2, D + 1.4), (4.4, D + 1.4)]
    solid_lathe(part, stem, "Concrete", 72, (x, y))
    prof = [(4.6 - 2.2 * math.sin(math.pi / 2 * min(t * 1.6, 1.0)) + 8.8 * max(0.0, (t - 0.60) / 0.40) ** 2.1, D + 1.4 + (54.0 - D - 1.4) * t) for t in (k / 40 for k in range(41))]
    part.lathe(prof, "Body", 96, offset=(x, y))
    rw = prof[-1][0]
    bowl = [(rw, 54.0), (rw + 0.25, 55.0), (rw + 0.3, 66.0), (rw - 0.1, 67.2)]
    part.lathe(bowl, "Body", 96, offset=(x, y))
    part.lathe([(rw - 0.1, 67.2)] + [(rw * math.cos(a) * 0.985, 67.2 + 3.2 * math.sin(a)) for a in (math.pi / 2 * k / 12 for k in range(1, 13))], "GlossWhite", 96, offset=(x, y))
    for z0, z1, slot in ((58.6, 64.4, "Livery"), (57.9, 58.2, "Accent"), (64.8, 65.1, "Accent")):
        solid_lathe(part, [(rw + 0.20, z0), (rw + 0.312, z0), (rw + 0.312, z1), (rw + 0.20, z1)], slot, 96, (x, y))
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
    part.sweep([(x + (rw + 0.27) * math.cos(TAU * k / 96), y + (rw + 0.27) * math.sin(TAU * k / 96), 54.82) for k in range(97)], [0.09] * 97, "LightPanel", sides=6)
    part.tube((x, y, 70.2), (x, y, zt - 0.5), 0.08, "Metal", 10)
    G.lamp(part, x, y, zt - 0.5, 0.3)
    for k in range(24):                 # as mãos-francesas da passarela
        a = TAU * (k + 0.5) / 24
        c, s = math.cos(a), math.sin(a)
        part.beam((x + (rw - 0.35) * c, y + (rw - 0.35) * s, 53.75), (x + (rw + 1.25) * c, y + (rw + 1.25) * s, 54.86), 0.10, "Metal")
    # a entrada: um vestíbulo no pé do fuste, com a porta, a escada de grade e o painel
    R.rounded(part, x, y - 5.6, 1.5, 1.6, 0.25, D, D + 3.9, "Body", bevel=0.10)
    front = lambda u, o, z: (x + u, y - 7.2 - o, z)  # noqa: E731
    V.span(part, x - 1.0, x + 1.0, y - 7.42, y - 7.1, D + 3.30, D + 3.62, "Livery")
    for u in (-0.78, 0.78):
        V.span(part, x + u - 0.22, x + u + 0.22, y - 7.42, y - 7.1, D, D + 3.35, "Body")
    CT.door(part, V.raised(front, 0.12), -0.56, 0.56, D + 0.95, D + 3.25)
    V.span(part, x - 0.6, x + 0.6, y - 7.36, y - 7.1, D, D + 0.95, "Body")
    CT.steps(part, V.raised(front, 0.18), -0.50, 0.50, D + 0.96, D, 3)
    # adutoras: quatro tubos de 1,4 m, com as válvulas rápidas, até a mesa
    for k in range(4):
        r, zz = 0.70, D + 1.0
        xx = x - 10.2 - k * 1.9
        ya = y - 2.65 + k * 1.75      # nesta ordem, uma não cruza a outra em nenhuma das duas curvas
        yb = 7.35 + k * 1.75
        hx, zh = P.table[0], (P.table_top + D + 0.95) / 2        # a mesa fica mais alta que o tubo: ele sobe antes de entrar
        pipe(part, [(x - 4.0, ya, zz), (xx, ya, zz), (xx, yb, zz), (hx + 3.4, yb, zz), (hx + 1.5, yb, zh), (hx - 0.06, yb, zh)], r, "Livery")
        part.tube((hx + 0.04, yb, zh), (hx + 0.16, yb, zh), r * 1.02 + 0.03, "Metal", 32, caps=True, smooth=False)
        span(part, hx + 3.6, hx + 4.2, yb - 0.45, yb + 0.45, D, D + 0.45, "Concrete")
        for s_ in (0.30, 0.62):
            yy = ya + (yb - ya) * s_
            span(part, xx - 0.45, xx + 0.45, yy - 0.5, yy + 0.5, D, D + 0.5, "Concrete")
        yy = ya + (yb - ya) * (0.38 + 0.09 * k)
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
    span(part, x0, x1, (y0 + y1) / 2 - 0.7, (y0 + y1) / 2 + 0.7, D + 1.29, D + 1.40, "Metal")
    for s in (-1, 1):
        rail(part, (x0, (y0 + y1) / 2 + s * 0.68, D + 1.40), (x1, (y0 + y1) / 2 + s * 0.68, D + 1.40))
    for k in range(3):                  # bombas de retorno
        G.put(part, x0 + 5.0 + k * 6.0, y1 + 2.4, 0.0, 0, lambda: DP.pump_skid(part, 0.0, 0.0, "Livery"))
        pipe(part, [(x0 + 5.85 + k * 6.0, y1 + 2.4, D + 1.9), (x0 + 5.85 + k * 6.0, y1 + 2.4, D + 2.5), (x0 + 5.85 + k * 6.0, y1 - 1.2, D + 2.5), (x0 + 5.85 + k * 6.0, y1 - 1.2, D + 0.7)], 0.16, "Body", flanges=False)
    pipe(part, [(x0, y0 + 4.0, D + 0.5), (P.pit_half + 0.30, y0 + 4.0, D + 0.5)], 0.45, "Body")
    for xx in (x0 - 2.5, x0 - 6.5):
        span(part, xx - 0.3, xx + 0.3, y0 + 3.5, y0 + 4.5, D, D + 0.16, "Concrete")


def propellants(part):
    """As duas esferas de espera, a casa de válvulas e a ponte de tubos que vem do depósito."""
    vx0, vx1, vy0, vy1 = P.solids["Valvulas"][2:]
    for name, slot, band in (("EsferaSul", "GlossWhite", "Livery"), ("EsferaNorte", "GlossWhite", "Accent")):
        x0, x1, y0, y1 = P.solids[name][2:]
        x, y, s = (x0 + x1) / 2, (y0 + y1) / 2, 1 if y0 > 0 else -1
        zc = G.cryo_sphere(part, x, y, 7.0, slot, 10, band)
        for xa, xb, ya, yb in ((x0, x1, y0, y0 + 0.3), (x0, x1, y1 - 0.3, y1), (x0, x0 + 0.3, y0, y1), (x1 - 0.3, x1, y0, y1)):
            span(part, xa, xb, ya, yb, D, D + 1.0, "Concrete")
        for q in (-1, 1):               # os degraus que passam por cima da mureta, diante da escada da esfera
            for k in range(4):
                span(part, *sorted((x1 - 0.15 + q * (0.10 + k * 0.30), x1 - 0.15 + q * (0.42 + k * 0.30))), y + 1.6, y + 2.8, D, D + 1.0 - k * 0.25, "Concrete")
        for k, (r, dx, h, yv) in enumerate(((0.36, 1.6, 1.6, 16.0), (0.20, 2.6, 2.3, 19.5))):
            line = [(x + k * 0.9, y, zc - math.sqrt(49.0 - 0.81 * k) + 0.06), (x + k * 0.9, y, D + h), (x + dx, y, D + h), (x + dx, s * (vy1 - 0.10), D + h)]
            pipe(part, line, r, "Body" if k == 0 else "Metal")
            V.sleeve(part, V.faces(vx0, vx1, vy0, vy1)["S" if s > 0 else "N"], x + dx, D + h, r)
            G.line_valve(part, (x + dx, s * yv, D + h), (0, 1, 0), r)
            for yy in (11.0, 14.0, 21.5, 28.5):
                span(part, x + dx - r - 0.12, x + dx + r + 0.12, *sorted((s * yy - 0.15, s * yy + 0.15)), D, D + h - r * 0.75, "Concrete")
    valve_house(part)
    # a ponte que chega do depósito: os tubos sobem de um poço na borda do pátio e entram na parede oeste da casa
    bx0, z = P.solids["Ponte"][2], D + 3.45
    a, b = bx0 + 2.3, vx0
    span(part, bx0 + 0.5, bx0 + 2.2, -2.7, 2.7, D, D + 0.45, "Concrete")
    west = V.faces(vx0, vx1, vy0, vy1)["W"]
    for y, r, slot in ((-1.85, 0.42, "Body"), (-0.75, 0.30, "Metal"), (0.10, 0.30, "Livery"), (0.82, 0.16, "Metal"), (1.80, 0.42, "Body")):
        h = z + 0.20 + r
        pipe(part, [(bx0 + 1.35, y, D - 0.3), (bx0 + 1.35, y, h), (b + 0.10, y, h)], r, slot)
        V.sleeve(part, west, y, h, r * 0.86)
    for s in (-1, 1):
        part.box(((a + b) / 2, s * 2.5, z), (b - a, 0.24, 0.40), "Body")
        part.box(((a + b) / 2, s * 2.62, z), (b - a, 0.03, 0.18), "Accent")
    n = 3
    for k in range(n + 1):
        x = a + 0.4 + (b - a - 0.8) * k / n
        part.box((x, 0, z), (0.4, 5.0, 0.4), "Body")
        if k < n:
            part.box((x, 0, (D + z) / 2 - 0.4), (0.7, 1.2, z - D - 0.8), "Concrete")
            span(part, x - 0.6, x + 0.6, -1.0, 1.0, D, D + 0.2, "Concrete")
            for s in (-1, 1):
                part.beam((x, s * 0.4, z - 1.3), (x, s * 2.3, z - 0.1), 0.5, "Concrete", height=0.5)


def valve_house(part):
    """A casa de válvulas: a sala de vidro virada para a torre, as passagens dos canos, a cobertura solar e as unidades de ar."""
    x0, x1, y0, y1 = P.solids["Valvulas"][2:]
    f, zs = V.faces(x0, x1, y0, y1), [D, D + 0.45, D + 3.4, D + 5.2]
    ys, xs = V.grid(y0, y1, 8), V.grid(x0, x1, 6)
    east = [(-4.0, 2.0, zs[1], zs[2]), (2.0, 4.0, zs[0], zs[2])]
    V.facade(part, f["E"], ys, zs, east)
    V.glazing(part, f["E"], *east[0], 4, D + 1.15)
    V.sliding_door(part, f["E"], *east[1])
    V.facade(part, f["W"], ys, zs)
    win = (xs[3], xs[5], zs[1], zs[2])
    for side in "SN":
        V.facade(part, f[side], xs, zs, [win])
        V.glazing(part, f[side], *win, 3, D + 1.15)
        CT.louver(part, V.raised(f[side], 0.085), xs[2], D + 4.1, 1.2, 0.5)
    for y in (-5.0, 5.0):
        CT.louver(part, V.raised(f["W"], 0.085), y, D + 4.1, 1.2, 0.5)
        CT.door(part, V.raised(f["W"], 0.055), y - 0.55, y + 0.55, D + 0.02, D + 2.3)
    CT.box(part, f["E"], -3.6, -1.2, -0.01, 0.05, D + 4.05, D + 4.55, "Livery")
    for y, r in ((-6.05, 0.34), (-5.18, 0.22), (5.15, 0.34), (6.02, 0.22)):
        V.sleeve(part, f["E"], y, D + 1.9, r * 0.86)
    V.roof(part, x0, x1, y0, y1, D + 5.2)
    V.solar_roof(part, x0 + 0.2, x1 - 0.2, y0 + 3.2, y1 - 0.2, D + 5.32, 6, 7)
    for x in (x0 + 3.0, x0 + 6.5, x0 + 10.0):
        V.rooftop_unit(part, x, y0 + 1.4, D + 5.32)


def culverts(part):
    """Da casa de válvulas à torre, os tubos vão em duas canaletas com tampas, por fora dos elevadores."""
    x1, base = P.solids["Valvulas"][3], CX - 11.5           # as canaletas acabam na sapata da torre, e os tubos entram nela
    for s, slot in ((-1, "Body"), (1, "Livery")):
        y = s * 5.6
        xa = x1 + 1.75
        for q in (-1, 1):
            span(part, xa, base + 0.1, y + q * 0.95 - 0.12, y + q * 0.95 + 0.12, D, D + 0.75, "Concrete")
        n = 4
        for k in range(n):
            if k != 1:                  # uma tampa fora do lugar, encostada na mureta, deixa ver os tubos
                span(part, xa + k * (base - xa) / n + 0.03, xa + (k + 1) * (base - xa) / n - 0.03, y - 1.05, y + 1.05, D + 0.75, D + 0.82, "Metal")
        part.beam((xa + 1.6, y + s * 1.12, D + 0.72), (xa + 1.6, y + s * 1.75, D + 0.02), 1.0, "Metal", height=0.06, up=(0, s, 1))
        for dy, r, sl in ((-0.45, 0.34, slot), (0.42, 0.22, "Metal")):
            pipe(part, [(x1 - 0.1, y + dy, D + 1.9), (x1 + 0.98, y + dy, D + 1.9), (x1 + 0.98, y + dy, D + 0.38), (base + 1.0, y + dy, D + 0.38)], r, sl, flanges=False, bend=1.3)


def energy(part):
    """Casa de energia e controle local, sob um teto solar, com as baterias atrás."""
    x0, x1, y0, y1 = P.solids["Energia"][2:]
    a, b, c, d = x0 + 1, x1 - 1, y0 + 1, y1 - 7
    f, zs = V.faces(a, b, c, d), [D, D + 0.45, D + 3.3, D + 5.0]
    xs, ys = V.grid(a, b, 9), V.grid(c, d, 5)
    win, way = (xs[3], xs[8], zs[1], zs[2]), (xs[1], xs[2], zs[0], zs[2])
    V.facade(part, f["N"], xs, zs, [win, way])
    V.glazing(part, f["N"], *win, 8, D + 1.10)
    V.sliding_door(part, f["N"], *way)
    V.facade(part, f["S"], xs, zs)
    EH.double_door(part, V.raised(f["S"], 0.055), xs[4] - 0.95, xs[4] + 0.95, D + 0.02, D + 2.55)
    for k in (1, 2, 6, 7):
        CT.louver(part, V.raised(f["S"], 0.085), (xs[k] + xs[k + 1]) / 2, D + 3.7, 1.3, 0.5)
    for side in "EW":
        V.facade(part, f[side], ys, zs, [(ys[1], ys[3], zs[1], zs[2])])
        V.glazing(part, f[side], ys[1], ys[3], zs[1], zs[2], 3, D + 1.10)
    V.roof(part, a, b, c, d, D + 5.0)
    V.solar_roof(part, a + 0.2, b - 0.2, c + 0.2, d - 2.6, D + 5.12, 8, 7)
    for x in (a + 3.0, a + 8.0, a + 13.0):
        V.rooftop_unit(part, x, d - 1.1, D + 5.12)
    for k in range(4):
        V.battery(part, x0 + 3.0 + k * 4.6, y1 - 3.0, D)
    CT.box(part, f["N"], x0 + 5.5, x0 + 6.5, -0.02, 0.10, D + 0.20, D + 1.00, "Metal")     # por onde os cabos entram
    tray_run(part, [(x0 + 6.0, c - 0.08), (x0 + 6.0, 47.3)])


def tray_run(part, pts, z=D + 0.5):
    """Leito de cabos rente ao pátio, sobre pés, por trechos retos em planta, com uma caixa em cada canto."""
    for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
        a, b = Vector((xa, ya, z)), Vector((xb, yb, z))
        d = (b - a).normalized()
        G.tray(part, a, b, 0.8, 7)
        n = max(2, round((b - a).length / 3.0))
        for k in range(n):
            p = a.lerp(b, (k + 0.5) / n)
            part.box((p.x, p.y, (D + z - 0.05) / 2), (0.12 + 0.84 * abs(d.y), 0.12 + 0.84 * abs(d.x), z - 0.05 - D), "Metal")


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
    tray_run(part, [(CX - 2.0, 11.48), (CX - 2.0, 46.28)])
    tray_run(part, [(CX - 2.68, 46.8), (P.solids["Energia"][2] + 6.68, 46.8)])
    for x in (CX - 2.0, P.solids["Energia"][2] + 6.0):       # as caixas dos cantos
        R.rounded(part, x, 46.8, 0.70, 0.54, 0.05, D, D + 1.0, "Livery2", bevel=0.03)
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


def loose(part):
    """O que ficou solto numa peça, para o gerador de cada plataforma parar."""
    return encaixe.report(part) + encaixe.loose_ends(part)


def check(part, pieces):
    bad = [line for q in (part, *pieces.values()) for line in loose(q)]
    if bad:
        raise SystemExit("Plataforma de nível 3:\n  " + "\n  ".join(bad))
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
         ("N3_fuga", (-46.0, -24.0, 108.0), (-33.0, -5.0, 99.0), 30), ("N3_tripulacao", (-9.0, -9.0, 104.0), (-21.0, -1.0, 100.0), 24), ("N3_fuga_acesso", (-40.0, 3.5, 104.5), (-30.0, -4.0, 100.0), 24),
         ("N3_piso", (-10.5, 9.0, 40.0), (-24.0, -1.0, 37.5), 24), ("N3_pontes", (-40.0, 5.0, 40.5), (-30.0, 0.0, 37.5), 26), ("N3_linhas", (-11.0, 7.5, 82.0), (-17.0, -0.3, 78.0), 26), ("N3_mangueiras", (-13.6, 4.2, 79.6), (-16.9, 0.0, 78.0), 30), ("N3_linhas_alto", (-11.0, 7.5, 98.0), (-17.5, 0.0, 94.0), 26),
         ("N3_mesa_escada", (21.0, -17.5, 6.0), (13.5, -10.5, 2.0), 28), ("N3_adutoras", (24.0, 0.5, 6.5), (14.5, 10.0, 1.6), 26), ("N3_valvulas", (-30.0, 17.0, 6.0), (-43.0, 1.0, 2.4), 24),
         ("N3_ponte", (-76.0, -15.0, 8.0), (-60.0, 0.0, 2.6), 26), ("N3_energia", (-20.0, 43.0, 7.0), (-39.0, 60.0, 2.4), 26), ("N3_baterias", (-25.0, 82.0, 6.5), (-39.0, 70.0, 1.6), 28),
         ("N3_abrigo", (-34.0, -58.0, 5.0), (-43.0, -71.0, 1.6), 28), ("N3_agua_pe", (41.0, 26.5, 5.0), (34.0, 36.5, 2.2), 26), ("N3_fuligem", (0.0, 58.0, 34.0), (0.0, 26.0, -8.0), 28),
         ("N3_teto", (-46.0, 14.0, 142.0), (-25.0, 0.0, 130.0), 26), ("N3_esfera_pe", (-37.0, 22.0, 5.0), (-52.0, 31.0, 3.0), 24), ("N3_cima", (-4.0, 0.0, 420.0), (-4.0, 0.1, 0.0), 50)]
