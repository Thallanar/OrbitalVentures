"""Detalhes dos foguetes, rentes ao casco: portas de serviço, escotilhas, respiros, placas umbilicais, jatos de manobra, antenas, câmeras, conduítes,
fileiras de rebites, garrafas de gás e a forração da carenagem.

As peças das naves (ship_props.py) saem até 15 cm do casco; num foguete, o limite é o vão até as garras e os braços da plataforma (10 cm no Kestrel 9).
Por isso, tudo aqui acompanha a curva do casco e diz quanto sai dele. As funções recebem `rf(z)`, o raio do casco na altura z, o ângulo `a` e a altura
`z` do centro da peça. No sistema local, +X sai do casco, +Y vai em volta (anti-horário) e +Z sobe.
"""

import math

from mathutils import Matrix, Vector

TAU = 2 * math.pi


def polar(r, a, z):
    return Vector((r * math.cos(a), r * math.sin(a), z))


def on_hull(rf, a, z, s, t, off):
    """O ponto a `s` metros em volta e `t` para cima do centro (a, z), `off` para fora do casco."""
    return polar(rf(z + t) + off, a + s / rf(z), z + t)


def local(rf, a, z):
    """A matriz de um ponto do casco: +X para fora, +Y em volta, +Z para cima, seguindo a inclinação dele."""
    d = (rf(z + 0.01) - rf(z - 0.01)) / 0.02
    c, s = math.cos(a), math.sin(a)
    out, up = Vector((c, s, -d)).normalized(), Vector((d * c, d * s, 1)).normalized()
    m = Matrix((out, Vector((-s, c, 0)), up)).transposed().to_4x4()
    m.translation = polar(rf(z), a, z)
    return m


def on(part, rf, a, z, build):
    part.transformed(local(rf, a, z), build)


def facing(p, d):
    """A matriz que leva +Z para a direção `d`, no ponto `p`: para tornear uma peça virada para lá."""
    return Matrix.Translation(p) @ Vector(d).to_track_quat("Z", "Y").to_matrix().to_4x4()


def solid(part, prof, slot, seg=24):
    """Torno com quina dura em cada aresta."""
    for p, q in zip(prof, prof[1:]):
        part.lathe([p, q], slot, seg)


# --- Rebites e soldas -----------------------------------------------------------------------------------------------------------------------------

def studs(part, points, slot="Metal", r=0.008, h=0.004, sides=6):
    """Cabeças de rebite ou de parafuso: [(ponto, normal)]. Escritas direto na malha, porque são milhares."""
    mi, bm = part.slot(slot), part.bm
    for p, n in points:
        p, n = Vector(p), Vector(n).normalized()
        u = n.orthogonal().normalized()
        v = n.cross(u)
        dirs = [u * math.cos(TAU * k / sides) + v * math.sin(TAU * k / sides) for k in range(sides)]
        low = [bm.verts.new(p - n * 0.002 + d * r) for d in dirs]
        top = [bm.verts.new(p + n * h + d * r * 0.72) for d in dirs]
        for k in range(sides):
            q = (k + 1) % sides
            part._finish(bm.faces.new((low[k], low[q], top[q], top[k])), mi, False)
        part._finish(bm.faces.new(top), mi, False)


def stud_ring(part, rf, z, n, r=0.008, h=0.004, slot="Metal", off=0.0, skip=lambda a: False, t0=0.0, t1=TAU):
    """Uma fileira de rebites em volta do casco. `skip(ângulo)`: onde há outra peça no caminho."""
    angles = [t0 + (t1 - t0) * (k + 0.5) / n for k in range(n)]
    studs(part, [(polar(rf(z) + off, a, z), (math.cos(a), math.sin(a), 0)) for a in angles if not skip(a)], slot, r, h)


def bead(part, rf, a, z0, z1, w=0.012, h=0.003, slot="Body"):
    """O cordão de uma solda vertical."""
    part.beam(polar(rf(z0), a, z0), polar(rf(z1), a, z1), w, slot, height=2 * h, up=(math.cos(a), math.sin(a), 0))


# --- Chapas que acompanham a curva ----------------------------------------------------------------------------------------------------------------

def rounded(w, h, r, k=4):
    """[(t, meia largura)] de baixo para cima de um retângulo de cantos redondos."""
    r = min(r, w / 2 - 1e-4, h / 2 - 1e-4)
    low = [(-h / 2 + r * (1 - math.cos(q)), w / 2 - r + r * math.sin(q)) for q in (math.pi / 2 * j / k for j in range(k + 1))]
    return low + [(-t, s) for t, s in low[::-1]]


def pad(part, rf, a, z, w, h, off, slot, r=0.03, base=-0.003, cols=None):
    """Uma chapa de cantos redondos que segue a curva do casco: o tampo a `off` dele e as bordas até o casco."""
    rows = rounded(w, h, r)
    if h > 0.5:                                 # numa ogiva, a chapa comprida também se curva para cima
        k, n = len(rows) // 2, max(1, round(h / 0.3))
        (t0, s0), (t1, s1) = rows[k - 1], rows[k]
        rows[k:k] = [(t0 + (t1 - t0) * j / n, s0) for j in range(1, n)]
    cols = cols or max(2, round(w / 0.07))
    top = [[on_hull(rf, a, z, s * (2 * j / cols - 1), t, off) for j in range(cols + 1)] for t, s in rows]
    part.grid(top, slot)
    edge = [(-rows[0][1] + 2 * rows[0][1] * j / cols, rows[0][0]) for j in range(cols + 1)] + [(s, t) for t, s in rows[1:]]
    edge += [(rows[-1][1] * (1 - 2 * j / cols), rows[-1][0]) for j in range(1, cols + 1)] + [(-s, t) for t, s in rows[-2::-1]]
    part.grid([[on_hull(rf, a, z, s, t, o) for s, t in edge] for o in (base, off)], slot, smooth=False)


def edge_screws(part, rf, a, z, w, h, off, pitch=0.09, r=0.006, slot="Metal", inset=0.018):
    """Parafusos ao longo da borda de uma chapa."""
    hw, hh = w / 2 - inset, h / 2 - inset
    nx, nz = max(1, round(2 * hw / pitch)), max(1, round(2 * hh / pitch))
    spots = [(-hw + 2 * hw * (k + 0.5) / nx, s * hh) for k in range(nx) for s in (-1, 1)] + [(s * hw, -hh + 2 * hh * (k + 0.5) / nz) for k in range(nz) for s in (-1, 1)]
    studs(part, [(on_hull(rf, a, z, s, t, off), local(rf, a + s / rf(z), z + t).col[0].to_3d()) for s, t in spots], slot, r, 0.003)


def door(part, rf, a, z, w, h, slot="Body", frame="Metal", r=0.04, latches=2):
    """Porta de serviço aparafusada: a moldura, a junta, a chapa, os parafusos e os fechos de meia volta. Sai 1,5 cm."""
    pad(part, rf, a, z, w + 0.07, h + 0.07, 0.005, frame, r + 0.03)
    pad(part, rf, a, z, w + 0.014, h + 0.014, 0.0065, "Dark", r + 0.006)
    pad(part, rf, a, z, w, h, 0.010, slot, r)
    edge_screws(part, rf, a, z, w, h, 0.010)
    for k in range(latches):
        t = h * (0.5 - (k + 0.5) / latches)
        at = local(rf, a + (w * 0.24) / rf(z), z + t)
        part.transformed(at @ facing((0.009, 0, 0), (1, 0, 0)), lambda: (solid(part, [(0.022, 0.0), (0.022, 0.003), (0.0, 0.003)], "Metal", 16), part.box((0, 0, 0.0045), (0.006, 0.030, 0.004), "Dark")))


def handrail(part, rf, a, z0, z1, off=0.060, r=0.011, slot="Accent"):
    """Corrimão em pé, com um pé e uma sapata em cada ponta e a cada 60 cm. Sai 7 cm."""
    n = max(1, round((z1 - z0) / 0.6))
    d = Vector((math.cos(a), math.sin(a), 0))
    zs = [z0 + (z1 - z0) * k / n for k in range(n + 1)]
    part.sweep([polar(rf(z0) + 0.4 * off, a, z0 - 0.0), polar(rf(z0) + 0.85 * off, a, z0 + 0.012), polar(rf(z0) + off, a, z0 + 0.04), polar(rf(z1) + off, a, z1 - 0.04), polar(rf(z1) + 0.85 * off, a, z1 - 0.012), polar(rf(z1) + 0.4 * off, a, z1)], [r] * 6, slot, sides=10)
    for k, z in enumerate(zs):
        p = polar(rf(z), a, z)
        part.tube(p - d * 0.003, p + d * (off * (0.45 if k in (0, n) else 1.0)), r, slot if k in (0, n) else "Metal", 10)
        part.tube(p - d * 0.003, p + d * 0.007, r * 2.3, "Metal", 14, caps=True)


def hatch(part, rf, a, z, w, h, slot="GlossWhite", rails=True):
    """Escotilha por onde um técnico passa: a moldura na cor de destaque, a junta, a porta com um rebaixo, as duas dobradiças, a alavanca, os fechos em
    volta e um corrimão de cada lado. Sai 7 cm."""
    pad(part, rf, a, z, w + 0.16, h + 0.16, 0.010, "Accent", 0.13)
    edge_screws(part, rf, a, z, w + 0.16, h + 0.16, 0.010, 0.11, 0.007, "Metal", 0.030)
    pad(part, rf, a, z, w + 0.03, h + 0.03, 0.013, "Dark", 0.10)
    pad(part, rf, a, z, w, h, 0.024, slot, 0.09)
    pad(part, rf, a, z + h * 0.20, w * 0.66, h * 0.36, 0.027, "Livery2", 0.05)
    pad(part, rf, a, z - h * 0.26, w * 0.66, h * 0.22, 0.027, "Livery2", 0.05)
    da = 1 / rf(z)

    def hinge():
        part.box((0.018, 0, 0), (0.030, 0.10, 0.10), "Metal")
        part.tube((0.036, 0, -0.075), (0.036, 0, 0.075), 0.014, "GlossSilver", 14, caps=True)
        for s in (-1, 1):
            part.tube((0.036, 0, s * 0.075), (0.036, 0, s * 0.083), 0.018, "Dark", 6, caps=True, smooth=False)

    def dog():
        part.box((0.026, 0, 0), (0.014, 0.075, 0.035), "Metal")
        part.tube((0.030, 0, 0), (0.040, 0, 0), 0.011, "Dark", 6, caps=True, smooth=False)

    def lever():
        part.tube((0.022, 0, 0), (0.034, 0, 0), 0.055, "Metal", 28, caps=True)
        part.tube((0.030, 0, 0), (0.060, 0, 0), 0.020, "GlossSilver", 18, caps=True)
        part.beam((0.054, 0.030, 0), (0.054, -0.170, 0), 0.026, "Accent", height=0.014, up=(1, 0, 0))
    for s in (-1, 1):
        on(part, rf, a - (w / 2 + 0.005) * da, z + s * h * 0.30, hinge)
        on(part, rf, a + (w / 2 + 0.005) * da, z + s * h * 0.32, dog)
    on(part, rf, a + w * 0.30 * da, z - h * 0.055, lever)
    if rails:
        for s in (-1, 1):
            handrail(part, rf, a + s * (w / 2 + 0.17) * da, z - h * 0.42, z + h * 0.42)


# --- Carenagens pequenas: respiros e câmeras --------------------------------------------------------------------------------------------------------

def cowl(part, rf, a, z, w, h, d, slot, deep=0.05, back="Dark"):
    """Uma gota aberta embaixo: o bico em cima, contra o vento da subida, e a boca, com a borda e o fundo recuado."""
    n, m = 9, 14
    wall = 0.006
    P = lambda s, t, x: on_hull(rf, a, z, s, t, x)  # noqa: E731

    def section(f, t, e=0.0):
        return [P(-math.cos(q) * (w / 2 * f - e), t, max(0.0, math.sin(q) * (d * f - e)) - (0.002 if j in (0, m) else 0.0)) for j, q in ((j, math.pi * j / m) for j in range(m + 1))]
    part.grid([section(math.sqrt(max(0.0, 1 - u ** 2.2)), -h / 2 + h * u) for u in [k / n for k in range(n)] + [0.96, 0.992, 1.0 - 1e-5]], slot)
    out, inn = section(1.0, -h / 2), section(1.0, -h / 2, wall)
    part.grid([inn, out], "Metal", smooth=False)
    f = math.sqrt(1 - (deep / h) ** 2.2)
    end = section(f, -h / 2 + deep, wall)
    part.grid([end, inn], "Dark")
    part.quad(end, back, normal=(0, 0, -1))


def vent(part, rf, a, z, slot="Body", tag="Accent"):
    """O respiro de um tanque: a chapa aparafusada, a gota que protege a saída e o cano dela, virado para baixo. Sai 8 cm.
    Devolve o ponto da saída, para o socket Vent_*."""
    pad(part, rf, a, z, 0.34, 0.46, 0.006, "Metal", 0.05)
    edge_screws(part, rf, a, z, 0.34, 0.46, 0.006, 0.08)
    cowl(part, rf, a, z + 0.02, 0.19, 0.32, 0.080, slot, 0.09)
    pad(part, rf, a, z - 0.195, 0.16, 0.022, 0.008, tag, 0.008)

    def pipe():
        for prof, s in (([(0.024, -0.095), (0.030, -0.095), (0.030, -0.045)], "GlossSilver"), ([(0.024, -0.050), (0.024, -0.095)], "Dark"), ([(0.0, -0.050), (0.024, -0.050)][::-1], "Dark")):
            part.lathe(prof, s, 20, offset=(0.040, 0.0), smooth=False)
    on(part, rf, a, z, pipe)
    return on_hull(rf, a, z, 0.0, -0.17, 0.040)


def relief(part, rf, a, z, tag="Accent"):
    """Válvula de alívio, menor que o respiro: só abre se a pressão passar do limite. A tampa redonda com os parafusos e a etiqueta."""
    pad(part, rf, a, z, 0.22, 0.24, 0.005, "Metal", 0.04)
    edge_screws(part, rf, a, z, 0.22, 0.24, 0.005, 0.07)
    pad(part, rf, a, z - 0.088, 0.12, 0.018, 0.007, tag, 0.006)

    def cap():
        solid(part, [(0.062, -0.012), (0.062, 0.022), (0.052, 0.030), (0.030, 0.030), (0.030, 0.020), (0.0, 0.020)], "GlossSilver", 32)
        part.lathe([(0.030, 0.0201), (0.0, 0.0206)], "Dark", 24)
        studs(part, [((0.041 * math.cos(q), 0.041 * math.sin(q), 0.030), (0, 0, 1)) for q in (TAU * k / 8 for k in range(8))], "Dark", 0.004, 0.003)
    part.transformed(local(rf, a, z + 0.02) @ facing((0, 0, 0), (1, 0, 0)), cap)


def camera(part, rf, a, z, slot="Body"):
    """Câmera de bordo na carenagem dela, olhando para baixo. Sai 8 cm."""
    pad(part, rf, a, z, 0.22, 0.34, 0.005, "Metal", 0.05)
    edge_screws(part, rf, a, z, 0.22, 0.34, 0.005, 0.08)
    cowl(part, rf, a, z + 0.01, 0.13, 0.24, 0.075, slot, 0.030)

    def lens():
        solid(part, [(0.0, 0.0), (0.026, 0.0), (0.026, 0.022), (0.020, 0.022), (0.020, 0.012)], "Metal", 24)
        part.lathe([(0.020, 0.012), (0.012, 0.016), (0.0, 0.018)], "Glass", 24)
    part.transformed(local(rf, a, z) @ facing((0.034, 0, -0.080), (0, 0, -1)), lens)


# --- Ligações com a torre ----------------------------------------------------------------------------------------------------------------------------

def coupling(part, y, z, x, r, tag="Accent", h=0.030):
    """Engate rápido de propelente, no sistema local da placa: a flange com os parafusos, o bocal, a válvula em cruz e o anel na cor do fluido."""
    def build():
        solid(part, [(r * 1.42, -0.002), (r * 1.42, h * 0.30), (r * 1.08, h * 0.30), (r * 1.08, h), (r * 0.88, h), (r * 0.88, h * 0.35)], "Metal", 36)
        part.lathe([(r * 0.88, h * 0.35), (0.0, h * 0.36)], "Dark", 36)
        part.lathe([(r * 1.10, h * 0.55), (r * 1.13, h * 0.55), (r * 1.13, h * 0.80), (r * 1.10, h * 0.80)], tag, 36, smooth=False)
        part.lathe([(r * 0.22, h * 0.35), (r * 0.22, h * 0.80), (0.0, h * 0.85)], "GlossSilver", 20)
        for k in range(4):
            q = TAU * k / 4
            part.beam((r * 0.20 * math.cos(q), r * 0.20 * math.sin(q), h * 0.55), (r * 0.89 * math.cos(q), r * 0.89 * math.sin(q), h * 0.55), r * 0.08, "GlossSilver", height=h * 0.25)
        studs(part, [((r * 1.26 * math.cos(q), r * 1.26 * math.sin(q), h * 0.30), (0, 0, 1)) for q in (TAU * (k + 0.5) / 8 for k in range(8))], "Dark", r * 0.075, h * 0.16)
    part.transformed(facing((x, y, z), (1, 0, 0)), build)


def plug(part, y, z, x, r):
    """Conector elétrico redondo, com os pinos."""
    def build():
        solid(part, [(r, -0.002), (r, 0.018), (r * 0.80, 0.018), (r * 0.80, 0.008)], "GlossSilver", 20)
        part.lathe([(r * 0.80, 0.008), (0.0, 0.0085)], "Dark", 20)
        studs(part, [((r * 0.45 * math.cos(q), r * 0.45 * math.sin(q), 0.008), (0, 0, 1)) for q in (TAU * k / 5 for k in range(5))], "Accent", r * 0.11, 0.006)
    part.transformed(facing((x, y, z), (1, 0, 0)), build)


def umbilical(part, rf, a, z, w, h, couplings=(), plugs=(), face=0.045):
    """A placa onde a torre se liga: plana, com a borda chanfrada até o casco, os engates [(y, z, raio, cor)], os conectores [(y, z, raio)] e os dois
    pinos que guiam a placa da torre. Sai `face` + 3 cm no meio."""
    c = 0.035
    deep = -(w / 2 + c) ** 2 / (2 * rf(z)) - 0.012      # a placa é plana, e o casco foge dela nos lados

    def build():
        lo, hi = (w / 2 + c, h / 2 + c), (w / 2, h / 2)
        ring = lambda q, x: [Vector((x, sy * q[0], sz * q[1])) for sy, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]  # noqa: E731
        low, foot, top = ring(lo, deep), ring(lo, face * 0.35), ring(hi, face)
        part.quad(top, "Metal", normal=(1, 0, 0))
        for k in range(4):
            q = (k + 1) % 4
            n = (top[k] + top[q]) / 2
            part.quad([low[k], low[q], foot[q], foot[k]], "Metal", normal=(0, n.y, n.z) if abs(n.y) < 1e-6 or abs(n.z) < 1e-6 else None)
            part.quad([foot[k], foot[q], top[q], top[k]], "Accent", normal=(0.5, n.y, n.z))
        for y, zz, r, tag in couplings:
            coupling(part, y, zz, face, r, tag)
        for y, zz, r in plugs:
            plug(part, y, zz, face, r)
        nx, nz = max(2, round(w / 0.12)), max(2, round(h / 0.12))
        e = 0.022
        rim = [(-w / 2 + e + (w - 2 * e) * j / nx, s * (h / 2 - e)) for j in range(nx + 1) for s in (-1, 1)] + [(s * (w / 2 - e), -h / 2 + e + (h - 2 * e) * j / nz) for j in range(1, nz) for s in (-1, 1)]
        studs(part, [((face, y, zz), (1, 0, 0)) for y, zz in rim], "Dark", 0.007, 0.004)
        for s in (-1, 1):
            part.transformed(facing((face, s * (w / 2 - 0.060), s * (h / 2 - 0.060)), (1, 0, 0)), lambda: solid(part, [(0.017, -0.002), (0.017, 0.012), (0.011, 0.024), (0.0, 0.028)], "GlossSilver", 16))
    on(part, rf, a, z, build)


def holddown(part, rf, a, z0, h=0.62, w=0.36, out=0.080):
    """A ferragem por onde a plataforma segura o foguete: a chapa, as três nervuras em cunha, a base e o pino."""
    pad(part, rf, a, z0 + h / 2, w, h, 0.012, "Metal", 0.03)
    edge_screws(part, rf, a, z0 + h / 2, w, h, 0.012, 0.10, 0.010, "Dark", 0.024)

    def build():
        for y in (-0.11, 0.0, 0.11):
            pts = [(-0.006, 0.05), (out, 0.05), (out, 0.13), (0.010, h * 0.82), (-0.006, h * 0.82)]
            for s in (-1, 1):
                part.quad([(x, y + s * 0.011, t) for x, t in pts], "Metal", normal=(0, s, 0))
            for p, q in zip(pts[:-1], pts[1:]):
                d = Vector((q[1] - p[1], 0, p[0] - q[0]))
                part.quad([(p[0], y - 0.011, p[1]), (p[0], y + 0.011, p[1]), (q[0], y + 0.011, q[1]), (q[0], y - 0.011, q[1])], "Metal", normal=d)
        part.box((out / 2 - 0.004, 0, 0.036), (out + 0.008, 0.27, 0.030), "Metal")
        part.tube((out * 0.62, -0.135, 0.105), (out * 0.62, 0.135, 0.105), 0.018, "GlossSilver", 16, caps=True)
    on(part, rf, a, z0, build)


# --- Jatos e antenas ---------------------------------------------------------------------------------------------------------------------------------

def rcs(part, rf, a, z, slot="GlossWhite", b=0.17, t=0.095, x=0.062):
    """Um grupo de quatro jatos de manobra numa carenagem baixa, de lados inclinados: para cima, para baixo e para os dois lados. Sai 9 cm."""
    pad(part, rf, a, z, 0.46, 0.46, 0.006, "Metal", 0.06)
    edge_screws(part, rf, a, z, 0.46, 0.46, 0.006, 0.09)

    def build():
        low = [Vector((-0.010, sy * b, sz * b)) for sy, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        top = [Vector((x, sy * t, sz * t)) for sy, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        part.quad(top, slot, normal=(1, 0, 0))
        part.box((x + 0.002, 0, 0), (0.008, 0.13, 0.13), "Metal")
        studs(part, [((x + 0.006, sy * 0.052, sz * 0.052), (1, 0, 0)) for sy in (-1, 1) for sz in (-1, 1)], "Dark", 0.006, 0.003)
        for k in range(4):
            q = (k + 1) % 4
            mid = (low[k] + low[q] + top[k] + top[q]) / 4
            n = (low[q] - low[k]).cross(top[k] - low[k]).normalized()
            n = n if n.dot(Vector((0, mid.y, mid.z))) > 0 else -n
            part.quad([low[k], low[q], top[q], top[k]], slot, normal=n)
            part.transformed(facing(mid, n), lambda: (part.lathe([(0.030, -0.010), (0.030, 0.006), (0.026, 0.010), (0.040, 0.036)], "Nozzle", 24), part.lathe([(0.040, 0.036), (0.037, 0.036)], "Metal", 24), part.lathe([(0.037, 0.036), (0.014, 0.008), (0.0, 0.008)], "Dark", 24)))
    on(part, rf, a, z, build)


def blade(part, rf, a, z, h=0.17, out=0.085):
    """Antena em lâmina, inclinada para trás."""
    pad(part, rf, a, z, 0.09, h + 0.07, 0.006, "Metal", 0.03)
    edge_screws(part, rf, a, z, 0.09, h + 0.07, 0.006, 0.08, 0.005, "Dark", 0.014)
    r = rf(z)
    part.prism([(r, z - h / 2), (r + out, z - h / 2 + 0.01), (r + out, z - h * 0.12), (r, z + h / 2)], a, 0.012, "GlossWhite")


def patch(part, rf, a, z, w=0.24):
    """Antena plana, sob uma tampa que deixa o rádio passar."""
    pad(part, rf, a, z, w + 0.05, w + 0.05, 0.005, "Metal", 0.05)
    edge_screws(part, rf, a, z, w + 0.05, w + 0.05, 0.005, 0.07, 0.005, "Dark", 0.013)
    pad(part, rf, a, z, w - 0.02, w - 0.02, 0.020, "GlossWhite", 0.05)


# --- Conduíte ----------------------------------------------------------------------------------------------------------------------------------------

def raceway(part, rf, a, z0, z1, w=0.26, out=0.075, slot="Dark", step=1.3):
    """O conduíte dos cabos, em trechos com tampa chanfrada: a aba aparafusada no casco, as emendas e as pontas em rampa."""
    def section(e):
        hw, x = w / 2 + e, out + e
        return [(-0.020, -hw), (0.012 + e, -hw), (0.014 + e, -hw + 0.012), (x, -hw + 0.055), (x, hw - 0.055), (0.014 + e, hw - 0.012), (0.012 + e, hw), (-0.020, hw)]

    def run(lo, hi, sl, e=0.0, e2=None, x2=1.0):
        m = local(rf, a, (lo + hi) / 2)
        half = (hi - lo) / 2
        s0, s1 = section(e), section(e)
        s1 = [(min(x, 0.012 + e) + max(0.0, x - 0.012 - e) * x2, y) for x, y in s1]
        for k in range(len(s0) - 1):
            pts = [m @ Vector((s0[k][0], s0[k][1], -half)), m @ Vector((s0[k + 1][0], s0[k + 1][1], -half)), m @ Vector((s1[k + 1][0], s1[k + 1][1], half)), m @ Vector((s1[k][0], s1[k][1], half))]
            part.quad(pts, sl, normal=m.to_3x3() @ Vector((max(1e-3, (s0[k][0] + s0[k + 1][0]) / 2), s0[k][1] + s0[k + 1][1], 0)))
        for s, zz, n in ((s0, -half, -1), (s1, half, 1)):
            part.quad([m @ Vector((x, y, zz)) for x, y in s], sl, normal=(0, 0, n))
    ramp = 0.20
    run(z1 - ramp, z1, "Metal", x2=0.08)
    m0 = 0.10
    run(z0, z0 + m0, "Metal", 0.004)
    lo, hi = z0 + m0, z1 - ramp
    n = max(1, round((hi - lo) / step))
    for k in range(n):
        run(lo + (hi - lo) * k / n, lo + (hi - lo) * (k + 1) / n, slot)
    for k in range(1, n + 1):
        z = lo + (hi - lo) * k / n
        run(z - 0.03, z + 0.03, "Metal", 0.005)
    out_ = local(rf, a, z0).col[0].to_3d()
    side = local(rf, a, z0).col[1].to_3d()
    pts = []
    for k in range(n):                          # os parafusos do tampo, em pares
        z = lo + (hi - lo) * k / n
        L = (hi - lo) / n
        for j in range(4):
            for s in (-1, 1):
                pts.append((polar(rf(z), a, z + L * (j + 0.5) / 4) + side * s * (w / 2 - 0.075) + out_ * out, out_))
    studs(part, pts, "Metal", 0.007, 0.004)


# --- Por dentro ----------------------------------------------------------------------------------------------------------------------------------------

def bottle(part, c, r, up=(0, 0, 1), slot="Dark"):
    """Garrafa esférica de hélio, de fibra de carbono: a cinta, os polos de metal e a gola da válvula."""
    def build():
        prof = [(r * math.cos(q), r * math.sin(q)) for q in (math.pi * (k / 24 - 0.5) for k in range(25))]
        part.lathe(prof, slot, 40)
        part.lathe([(r * 0.999, -r * 0.07), (r * 1.025, -r * 0.07), (r * 1.025, r * 0.07), (r * 0.999, r * 0.07)], "Metal", 40, smooth=False)
        for s in (-1, 1):
            part.lathe([(r * 0.24, s * r * 0.965), (r * 0.18, s * r * 1.02), (0.0, s * r * 1.02)][::s], "Metal", 20, smooth=False)
        part.lathe([(r * 0.09, r), (r * 0.09, r * 1.10), (0.0, r * 1.10)], "GlossSilver", 14, smooth=False)
    part.transformed(facing(c, up), build)


def pipe(part, points, r, slot="GlossSilver", collars=True, bend=5):
    """Cano com curvas suaves entre os pontos (cantos arredondados, sem laço) e uma gola em cada ponta."""
    p = [Vector(q) for q in points]
    path = [p[0]]
    for a, b, c in zip(p, p[1:], p[2:]):
        d = min((b - a).length, (c - b).length, 8 * r) * 0.45
        s, e = b + (a - b).normalized() * d, b + (c - b).normalized() * d
        path += [s * (1 - u) ** 2 + b * 2 * u * (1 - u) + e * u ** 2 for u in (k / bend for k in range(bend + 1))]
    path.append(p[-1])
    part.sweep(path, [r] * len(path), slot, sides=12)
    if collars:
        for a, b in ((path[0], path[1]), (path[-1], path[-2])):
            d = (b - a).normalized()
            part.tube(a, a + d * r * 1.1, r * 1.6, "Metal", 14, caps=True, smooth=False)


def quilt(part, ri, t0, t1, z0, z1, cols, rows, rng, amp=0.020, slot="Livery2"):
    """A forração acústica por dentro da carenagem: gomos estufados, com um botão em cada canto. `ri(z)`: o raio da parede interna."""
    nu, nv = 8, 8
    for i in range(cols):
        for j in range(rows):
            a0, a1 = t0 + (t1 - t0) * (i + 0.015) / cols, t0 + (t1 - t0) * (i + 0.985) / cols
            b0, b1 = z0 + (z1 - z0) * (j + 0.012) / rows, z0 + (z1 - z0) * (j + 0.988) / rows
            shade = rng.random()
            g = []
            for q in range(nv + 1):
                z = b0 + (b1 - b0) * q / nv
                g.append([polar(ri(z) + (0.002 if p in (0, nu) or q in (0, nv) else -0.008 - amp * (math.sin(math.pi * p / nu) * math.sin(math.pi * q / nv)) ** 0.5), a1 + (a0 - a1) * p / nu, z) for p in range(nu + 1)])
            part.grid(g, slot, [[(shade, 0.0)] * (nu + 1)] * (nv + 1))
