"""O contêiner de 20 pés das construções, para os geradores que rodam dentro do Blender: a casca de chapa corrugada, as portas de trás com as barras
de trava e, quando ele vira escritório, a porta, a janela, o quadro elétrico, o ar-condicionado e a escadinha.

Tudo no sistema da peça: o comprimento em X, o centro em (0, 0) e o piso em z = 0. Nas paredes, `out` é quanto a peça sai da face externa.
"""

import math

from mathutils import Matrix, Vector

LX, LY, LZ = 6.06, 2.44, 2.59
POST = 0.16                     # a coluna do canto
TAU = 2 * math.pi


def box(part, face, u0, u1, o0, o1, z0, z1, slot):
    """Caixa numa face: `face(u, out, z)` devolve o ponto. As faces são paralelas aos eixos."""
    a, b = Vector(face(u0, o0, z0)), Vector(face(u1, o1, z1))
    part.box((a + b) / 2, tuple(abs(v) for v in (b - a)), slot)


def rod(part, face, p, q, r, slot, sides=12):
    part.tube(face(*p), face(*q), r, slot, sides, caps=True)


def long_side(s):
    """A parede comprida do lado s (−1 ou +1) de Y."""
    return lambda u, out, z: (u, s * (LY / 2 + out), z)


def short_side(s):
    return lambda u, out, z: (s * (LX / 2 + out), u, z)


def corrugated(part, face, length, slot, holes=(), z0=0.16, z1=LZ - 0.10, period=0.280, depth=0.036, out=-0.028):
    """Chapa corrugada trapezoidal, com vãos retangulares `holes`: [(u0, u1, z0, z1)]."""
    half = length / 2 - POST + 0.01
    n = round(2 * half / period)
    p = 2 * half / n
    line = []
    for k in range(n):                          # fora, rampa, dentro, rampa
        a = -half + k * p
        line += [(a, out), (a + p * 0.36, out), (a + p * 0.48, out - depth), (a + p * 0.88, out - depth)]
    line.append((half, out))
    back = (Vector(face(0, -1.0, 1.0)) - Vector(face(0, 0.0, 1.0))).normalized()
    along = (Vector(face(1.0, 0.0, 1.0)) - Vector(face(0, 0.0, 1.0))).normalized()
    for (ua, oa), (ub, ob) in zip(line, line[1:]):
        cuts = sorted({ua, ub} | {u for h in holes for u in h[:2] if ua < u < ub})
        at = lambda u: oa + (ob - oa) * (u - ua) / (ub - ua)  # noqa: E731, B023
        for a, b in zip(cuts, cuts[1:]):
            m = (a + b) / 2
            spans, lo = [], z0
            for h0, h1 in sorted((h[2], h[3]) for h in holes if h[0] < m < h[1]):
                spans.append((lo, h0))
                lo = h1
            spans.append((lo, z1))
            slope = (ob - oa) / (ub - ua)
            for za, zb in spans:
                if zb - za > 1e-4:
                    part.quad([face(a, at(a), za), face(b, at(b), za), face(b, at(b), zb), face(a, at(a), zb)], slot, normal=-back - along * slope)


def shell(part, slot, doors=-1, holes=None):
    """A casca: as colunas com as peças de canto, as longarinas, as paredes corrugadas, o teto e, no lado `doors` de X, as portas de trás.
    `holes`: {lado de Y: [(u0, u1, z0, z1)]}."""
    holes = holes or {}
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx, cy = sx * (LX / 2 - POST / 2), sy * (LY / 2 - POST / 2)
            part.box((cx, cy, LZ / 2), (POST - 0.012, POST - 0.012, LZ - 0.20), slot)
            for z in (0.06, LZ - 0.06):         # as peças de canto, com os furos por onde o guindaste pega
                part.box((cx, cy, z), (POST + 0.012, POST + 0.012, 0.118), slot)
                part.box((sx * (LX / 2 + 0.0075), cy, z), (0.004, 0.055, 0.075), "Dark")
                part.box((cx, sy * (LY / 2 + 0.0075), z), (0.075, 0.004, 0.055), "Dark")
    for s in (-1, 1):
        f = long_side(s)
        u = LX / 2 - POST + 0.01
        box(part, f, -u, u, -0.075, -0.010, 0.02, 0.17, slot)
        box(part, f, -u, u, -0.075, -0.012, LZ - 0.105, LZ - 0.03, slot)
        for c in (-1.03, 1.03):                 # os bolsos do garfo da empilhadeira
            box(part, f, c - 0.18, c + 0.18, -0.012, -0.007, 0.035, 0.145, "Dark")
        corrugated(part, f, LX, slot, holes.get(s, ()))
        e = short_side(s)
        v = LY / 2 - POST + 0.01
        box(part, e, -v, v, -0.075, -0.010, 0.02, 0.17, slot)
        box(part, e, -v, v, -0.075, -0.010, LZ - 0.12, LZ - 0.03, slot)
        if s == doors:
            cargo_doors(part, e, slot)
        else:
            corrugated(part, e, LY, slot)
    part.box((0, 0, 0.10), (LX - 0.10, LY - 0.10, 0.10), "Dark")                # o assoalho, visto por baixo
    n, x0 = 21, LX / 2 - 0.09                   # o teto, com a chapa ondulada de leve
    for k in range(n):
        a, b = -x0 + 2 * x0 * k / n, -x0 + 2 * x0 * (k + 1) / n
        za, zb = (LZ - 0.040, LZ - 0.058) if k % 2 else (LZ - 0.058, LZ - 0.040)
        y = LY / 2 - 0.045
        part.quad([(a, -y, za), (b, -y, zb), (b, y, zb), (a, y, za)], slot, normal=(0, 0, 1))


def cargo_doors(part, f, slot):
    """As duas folhas de trás: os painéis, a borracha, as dobradiças e as quatro barras com os punhos."""
    v, z0, z1 = LY / 2 - POST, 0.17, LZ - 0.12
    box(part, f, -v, v, -0.075, -0.050, z0, z1, "Dark")
    for s in (-1, 1):
        a, b = sorted((s * 0.008, s * (v - 0.012)))
        box(part, f, a, b, -0.055, -0.024, z0 + 0.012, z1 - 0.012, slot)
        for k in range(5):                      # os ressaltos da folha
            z = z0 + 0.16 + k * (z1 - z0 - 0.32) / 4
            box(part, f, a + 0.09, b - 0.09, -0.026, -0.010, z - 0.10, z + 0.10, slot)
        for k in range(4):
            z = z0 + 0.20 + k * (z1 - z0 - 0.40) / 3
            box(part, f, *sorted((s * (v - 0.10), s * (v + 0.05))), -0.022, -0.002, z - 0.04, z + 0.04, slot)
            rod(part, f, (s * (v - 0.005), 0.004, z - 0.06), (s * (v - 0.005), 0.004, z + 0.06), 0.014, "Metal")
        for u in (0.22, 0.72):                  # as barras de trava
            rod(part, f, (s * u, 0.018, 0.06), (s * u, 0.018, LZ - 0.05), 0.016, "Metal", 14)
            for z in (0.10, LZ - 0.075):
                box(part, f, s * u - 0.045, s * u + 0.045, -0.012, 0.040, z - 0.030, z + 0.030, "Metal")
            for z in (0.55, 1.15, 1.75, 2.20):
                box(part, f, s * u - 0.035, s * u + 0.035, -0.014, 0.036, z - 0.022, z + 0.022, slot)
            h = 0.98 if u < 0.5 else 0.88       # o punho, deitado no trinco
            rod(part, f, (s * u, 0.030, h), (s * (u + 0.32), 0.034, h), 0.011, "Metal")
            box(part, f, *sorted((s * (u + 0.25), s * (u + 0.33))), -0.014, 0.046, h - 0.030, h + 0.022, "Metal")
    box(part, f, 0.30, 0.62, -0.012, -0.006, 1.98, 2.16, "Body")                # a placa de dados
    for k in range(3):
        box(part, f, 0.33, 0.59 - 0.05 * k, -0.007, -0.0045, 2.115 - 0.045 * k, 2.128 - 0.045 * k, "Dark")


def frame(part, f, u0, u1, z0, z1, w=0.055, back=-0.10, front=0.014, slot="GlossWhite", sill=True):
    """O marco de um vão, que fecha a espessura da parede."""
    for a, b, c, d in ((u0, u0 + w, z0, z1), (u1 - w, u1, z0, z1), (u0 + w, u1 - w, z1 - w, z1)) + (((u0 + w, u1 - w, z0, z0 + w),) if sill else ()):
        box(part, f, a, b, back, front, c, d, slot)
    box(part, f, u0, u1, front - 0.004, front + 0.0015, z1, z1 + 0.012, "Dark")         # a vedação por cima
    for u in (u0 - 0.008, u1):
        box(part, f, u, u + 0.008, back + 0.03, -0.034, z0, z1, "Dark")


def hood(part, f, u0, u1, z, reach):
    """A pingadeira por cima de um vão: a chapa inclinada e as duas mãos-francesas."""
    a, b = Vector(f(0, -0.04, z + 0.055)), Vector(f(0, reach, z + 0.015))
    d = Vector(f(1, 0, 0)) - Vector(f(0, 0, 0))
    up = (b - a).cross(d).normalized()
    part.beam(a + d * (u0 + u1) / 2, b + d * (u0 + u1) / 2, abs(u1 - u0), "Metal", height=0.010, up=up if up.z > 0 else -up)
    for u in (u0 + 0.03, u1 - 0.03):
        part.beam(f(u, -0.035, z - 0.05), f(u, reach * 0.75, z + 0.018), 0.012, "Metal", height=0.012)


def window(part, f, u0, u1, z0, z1, blind=0.45):
    """Janela de correr: o marco, as duas folhas em trilhos diferentes, a persiana baixada até `blind` e o peitoril inclinado."""
    w = 0.045
    frame(part, f, u0, u1, z0, z1, w)
    a, b, lo, hi = u0 + w, u1 - w, z0 + w, z1 - w
    box(part, f, a, b, -0.10, -0.085, lo, hi, "Dark")
    mid = (a + b) / 2
    for k, (p, q, o) in enumerate(((a, mid + 0.03, -0.030), (mid - 0.03, b, -0.056))):
        t = 0.034
        for c, d, e, g in ((p, p + t, lo, hi), (q - t, q, lo, hi), (p + t, q - t, lo, lo + t), (p + t, q - t, hi - t, hi)):
            box(part, f, c, d, o - 0.022, o, e, g, "GlossWhite")
        box(part, f, p + t - 0.004, q - t + 0.004, o - 0.018, o - 0.013, lo + t - 0.004, hi - t + 0.004, "Glass")
        top, base = hi - t, hi - t - (hi - lo - 2 * t) * blind
        n = int((top - base) / 0.028)
        for j in range(n):                      # as lâminas, coladas no vidro: ele é opaco, e elas parecem estar atrás
            z = top - 0.014 - j * 0.028
            box(part, f, p + t + 0.004, q - t - 0.004, o - 0.0135, o - 0.0118, z - 0.0095, z + 0.0095, "Body")
        box(part, f, p + t + 0.004, q - t - 0.004, o - 0.0135, o - 0.0105, base - 0.012, base + 0.004, "Metal")
    box(part, f, mid + 0.004, mid + 0.020, -0.031, -0.020, (lo + hi) / 2 - 0.05, (lo + hi) / 2 + 0.05, "Dark")          # o puxador
    s0, s1 = Vector(f(0, -0.02, z0 + 0.004)), Vector(f(0, 0.060, z0 - 0.018))
    d = Vector(f(1, 0, 0)) - Vector(f(0, 0, 0))
    up = (s1 - s0).cross(d).normalized()
    part.beam(s0 + d * (u0 + u1) / 2, s1 + d * (u0 + u1) / 2, u1 - u0 + 0.08, "Metal", height=0.014, up=up if up.z > 0 else -up)
    hood(part, f, u0 - 0.05, u1 + 0.05, z1, 0.13)


def door(part, f, u0, u1, z0, z1, hinge=-1):
    """Porta de serviço, recuada no marco: a folha com dois rebaixos, o visor, as dobradiças, a maçaneta, a fechadura e a chapa de pé."""
    w = 0.055
    frame(part, f, u0, u1, z0, z1, w, sill=False)
    box(part, f, u0 + w, u1 - w, -0.10, 0.020, z0, z0 + 0.022, "Metal")         # a soleira
    a, b, lo, hi = u0 + w + 0.004, u1 - w - 0.004, z0 + 0.028, z1 - w - 0.004
    o = -0.030                                  # a face da folha, 4,4 cm atrás da do marco
    box(part, f, a - 0.004, b + 0.004, -0.10, o - 0.040, lo - 0.006, hi + 0.004, "Dark")
    box(part, f, a, b, o - 0.042, o, lo, hi, "Body")
    m, h = (a + b) / 2, hi - lo
    g0, g1 = lo + h * 0.56, lo + h * 0.86       # o visor
    box(part, f, m - 0.17, m + 0.17, o - 0.001, o + 0.010, g0 - 0.03, g1 + 0.03, "Dark")
    box(part, f, m - 0.145, m + 0.145, o + 0.004, o + 0.012, g0, g1, "Glass")
    for p, q in ((lo + h * 0.17, lo + h * 0.46),):          # o rebaixo de baixo, desenhado pela moldura
        for c, d, e, k in ((a + 0.10, b - 0.10, p, p + 0.014), (a + 0.10, b - 0.10, q - 0.014, q), (a + 0.10, a + 0.114, p, q), (b - 0.114, b - 0.10, p, q)):
            box(part, f, c, d, o - 0.001, o + 0.005, e, k, "GlossWhite")
    box(part, f, a + 0.015, b - 0.015, o - 0.001, o + 0.003, lo + 0.015, lo + 0.17, "Metal")
    for k in range(3):
        z = lo + h * (0.12, 0.5, 0.88)[k]
        u = a - 0.002 if hinge < 0 else b + 0.002
        rod(part, f, (u, o + 0.008, z - 0.055), (u, o + 0.008, z + 0.055), 0.011, "Metal")
    u, z = (b - 0.075 if hinge < 0 else a + 0.075), lo + h * 0.49
    way = -1 if hinge < 0 else 1
    box(part, f, u - 0.024, u + 0.024, o - 0.001, o + 0.009, z - 0.12, z + 0.06, "Metal")
    rod(part, f, (u, o + 0.005, z), (u, o + 0.052, z), 0.011, "Metal")
    rod(part, f, (u, o + 0.048, z), (u + way * 0.125, o + 0.048, z), 0.010, "Metal")
    rod(part, f, (u, o + 0.006, z - 0.08), (u, o + 0.014, z - 0.08), 0.012, "Dark", 16)
    hood(part, f, u0 - 0.10, u1 + 0.10, z1 + 0.02, 0.32)
    box(part, f, m - 0.11, m + 0.11, 0.05, 0.11, z1 + 0.012, z1 + 0.034, "Dark")            # a luminária, embaixo da pingadeira
    box(part, f, m - 0.095, m + 0.095, 0.058, 0.102, z1 + 0.006, z1 + 0.014, "LightPanel")


def steps(part, f, u0, u1, top, ground, n=1):
    """O patamar de grade e os `n` degraus, com os pés, as longarinas e o corrimão de um lado. `ground`: a altura do chão, na peça."""
    a, b = u0 - 0.10, u1 + 0.10
    low = [(0.80 + 0.29 * k, top - (top - ground) * (k + 1) / (n + 1)) for k in range(n)]
    end, mid = low[-1][0] + 0.26, low[-1][1]

    def grate(o0, o1, z):
        for c, d, e, g in ((a, b, o0, o0 + 0.03), (a, b, o1 - 0.03, o1), (a, a + 0.03, o0, o1), (b - 0.03, b, o0, o1)):
            box(part, f, c, d, e, g, z - 0.045, z, "Metal")
        bars = round((b - a) / 0.045)
        for k in range(1, bars):
            u = a + (b - a) * k / bars
            box(part, f, u - 0.0035, u + 0.0035, o0 + 0.02, o1 - 0.02, z - 0.032, z - 0.002, "Metal")
        for k in (1, 2):
            o = o0 + (o1 - o0) * k / 3
            box(part, f, a + 0.02, b - 0.02, o - 0.004, o + 0.004, z - 0.030, z - 0.010, "Metal")
        box(part, f, a, b, o1 - 0.032, o1 + 0.002, z - 0.004, z + 0.003, "Accent")          # a quina, pintada
    grate(0.045, 0.80, top)
    for o, z in low:
        grate(o, o + 0.29, z)
    for u in (a + 0.02, b - 0.02):
        for o, z in ((0.08, top), (0.77, top), *((o + 0.26, z) for o, z in low)):
            box(part, f, u - 0.02, u + 0.02, o - 0.02, o + 0.02, ground, z - 0.04, "Metal")
            box(part, f, u - 0.05, u + 0.05, o - 0.05, o + 0.05, ground, ground + 0.012, "Metal")
    u = b - 0.015                               # o corrimão, do lado da maçaneta
    for o, z in ((0.09, top), (0.77, top)):
        rod(part, f, (u, o, z - 0.03), (u, o, z + 0.98), 0.020, "Accent", 14)
    for h in (0.52, 0.98):
        rod(part, f, (u, 0.09, top + h), (u, 0.77, top + h), 0.020, "Accent", 14)
    rod(part, f, (u, 0.77, top + 0.98), (u, end, mid + 0.90), 0.020, "Accent", 14)
    rod(part, f, (u, end, mid - 0.03), (u, end, mid + 0.91), 0.020, "Accent", 14)


def air_unit(part, f, u, z, w=0.86, h=0.60, d=0.32):
    """A condensadora do ar-condicionado, sobre duas mãos-francesas, com a grade, a hélice e os canos."""
    o0, o1 = 0.045, 0.045 + d
    box(part, f, u - w / 2, u + w / 2, o0, o1, z, z + h, "Body")
    box(part, f, u - w / 2 - 0.006, u + w / 2 + 0.006, o0 - 0.006, o1 + 0.008, z + h - 0.035, z + h + 0.006, "GlossWhite")
    c, r = (u - 0.10, z + h / 2 - 0.01), h * 0.40
    m0 = Vector(f(c[0], o1, c[1]))
    n = (Vector(f(0, 1, 0)) - Vector(f(0, 0, 0))).normalized()
    part.tube(m0 - n * 0.004, m0 + n * 0.003, r, "Dark", 40, caps=True)
    e = (Vector(f(1, 0, 0)) - Vector(f(0, 0, 0))).normalized()
    up = Vector((0, 0, 1))
    for k in range(4):                          # a hélice
        a = TAU * k / 4 + 0.3
        p = [m0 + n * 0.005 + (e * math.cos(a + t) + up * math.sin(a + t)) * q for t, q in ((0.0, r * 0.22), (-0.10, r * 0.90), (0.62, r * 0.90), (0.55, r * 0.22))]
        part.quad(p, "Metal", normal=n)
    part.tube(m0, m0 + n * 0.012, r * 0.24, "Metal", 20, caps=True)
    for q in (0.45, 0.70, 0.98):                # os aros da grade
        part.transformed(Matrix.Translation(m0 + n * 0.018) @ n.to_track_quat("Z", "Y").to_matrix().to_4x4(),
                         lambda: part.lathe([(r * q + 0.004 * math.cos(TAU * k / 6), 0.004 * math.sin(TAU * k / 6)) for k in range(7)], "Metal", 36))  # noqa: B023
    for k in range(8):
        a = TAU * k / 8
        v = e * math.cos(a) + up * math.sin(a)
        part.tube(m0 + n * 0.016 + v * r * 0.12, m0 + n * 0.001 + v * r * 1.04, 0.004, "Metal", 6, caps=True)
    for k in range(9):                          # as venezianas do lado
        zz = z + 0.09 + k * 0.045
        box(part, f, u + w / 2 - 0.15, u + w / 2 - 0.03, o1 - 0.002, o1 + 0.003, zz, zz + 0.016, "Dark")
    for s in (-1, 1):
        q = u + s * w * 0.34
        box(part, f, q - 0.02, q + 0.02, -0.06, o1 + 0.02, z - 0.035, z, "Metal")
        box(part, f, q - 0.02, q + 0.02, -0.07, 0.006, z - 0.36, z, "Metal")
        part.beam(f(q, 0.0, z - 0.32), f(q, o1 - 0.03, z - 0.03), 0.028, "Metal", height=0.028)
    x = u + w / 2 - 0.10                        # os canos, com o isolamento, até a parede
    for k, r_ in enumerate((0.018, 0.012)):
        y = x - 0.06 * k
        pts = [f(y, o1 - 0.12, z + 0.05), f(y, o1 - 0.12, z - 0.09), f(y, 0.10, z - 0.14), f(y, -0.075, z - 0.14)]
        part.sweep(pts, [r_] * 4, "Body" if k == 0 else "Nozzle", sides=10, cap=True)


def panel_board(part, f, u, z, ground, w=0.44, h=0.62, d=0.16):
    """O quadro elétrico: a caixa, a porta com o fecho, o aviso, o botão de emergência e os eletrodutos, do chão e para dentro."""
    box(part, f, u - w / 2, u + w / 2, -0.075, d, z, z + h, "Body")
    box(part, f, u - w / 2 + 0.018, u + w / 2 - 0.018, d - 0.002, d + 0.010, z + 0.018, z + h - 0.018, "GlossWhite")
    hood(part, f, u - w / 2 - 0.03, u + w / 2 + 0.03, z + h, d + 0.05)
    box(part, f, u - 0.055, u + 0.055, d + 0.008, d + 0.013, z + h * 0.60, z + h * 0.60 + 0.11, "Accent")
    box(part, f, u - 0.010, u + 0.010, d + 0.012, d + 0.015, z + h * 0.60 + 0.025, z + h * 0.60 + 0.085, "Dark")
    box(part, f, u + w / 2 - 0.065, u + w / 2 - 0.035, d + 0.008, d + 0.026, z + h * 0.42, z + h * 0.42 + 0.075, "Dark")
    rod(part, f, (u - 0.08, d + 0.008, z + 0.14), (u - 0.08, d + 0.022, z + 0.14), 0.030, "Accent", 20)
    rod(part, f, (u - 0.08, d + 0.020, z + 0.14), (u - 0.08, d + 0.040, z + 0.14), 0.020, "GlossRed", 18)
    for k, r in enumerate((0.026, 0.018, 0.018)):
        x = u - 0.12 + 0.11 * k
        rod(part, f, (x, 0.05, z + 0.01), (x, 0.05, ground - 0.02), r, "Metal", 14)
        rod(part, f, (x, 0.05, z - 0.03), (x, 0.05, z + 0.002), r * 1.5, "Metal", 14)
        box(part, f, x - r * 1.8, x + r * 1.8, -0.075, 0.05, 0.42, 0.45, "Metal")


def louver(part, f, u, z, w=0.42, h=0.26):
    """A grelha de ventilação, com as aletas inclinadas."""
    box(part, f, u - w / 2, u + w / 2, -0.080, -0.026, z, z + h, "Dark")
    for c, d, e, g in ((u - w / 2, u - w / 2 + 0.022, z, z + h), (u + w / 2 - 0.022, u + w / 2, z, z + h), (u - w / 2, u + w / 2, z, z + 0.022), (u - w / 2, u + w / 2, z + h - 0.022, z + h)):
        box(part, f, c, d, -0.075, -0.008, e, g, "GlossWhite")
    n = 6
    for k in range(n):
        zz = z + 0.045 + (h - 0.08) * k / (n - 1)
        part.beam(f(u, -0.028, zz + 0.012), f(u, -0.012, zz - 0.012), w - 0.04, "GlossWhite", height=0.004, up=(0, 0, 1))


def plain(part, slot, doors=1):
    """O contêiner de carga."""
    shell(part, slot, doors)


def office(part, slot, ground=-0.15):
    """O contêiner que virou sala de instrumentos: a frente é −Y, com a janela, o quadro elétrico, a porta e a escadinha; o ar-condicionado fica no
    lado +X, e as portas de carga, no −X."""
    win, way = (-2.35, -0.85, 1.12, 2.06), (1.55, 2.51, 0.17, 2.30)
    shell(part, slot, -1, {-1: [win, way]})
    f, back = long_side(-1), long_side(1)
    window(part, f, *win)
    door(part, f, *way)
    steps(part, f, way[0], way[1], way[2] + 0.012, ground)
    panel_board(part, f, 0.42, 1.02, ground)
    louver(part, f, 0.42, 2.08)
    louver(part, back, -1.6, 2.05)
    air_unit(part, short_side(1), 0.10, 1.40)
    box(part, f, 1.10, 1.38, -0.030, -0.022, 1.72, 1.92, "GlossWhite")          # a placa da sala
    box(part, f, 1.12, 1.36, -0.023, -0.020, 1.86, 1.90, "Livery")
    for k in range(2):
        box(part, f, 1.13, 1.33 - 0.06 * k, -0.023, -0.020, 1.80 - 0.035 * k, 1.812 - 0.035 * k, "Dark")
