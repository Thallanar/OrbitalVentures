"""Peças detalhadas das naves, para o estudo de silhuetas e para os modelos: painéis solares com células, encaixe de acoplamento, jatos de manobra,
radiadores, mantas térmicas, janelas, escotilhas, corrimãos, antenas, tanques e pernas.

As peças de casco recebem `rf(z)`, o raio do casco na altura z, e se apoiam nele: no sistema local delas, +X sai do casco, +Y vai em volta (anti-horário) e
+Z sobe. Os painéis são desenhados com +Y para longe da nave e as células em +Z; `wing_matrix` os põe no lugar.
"""

import math
import random

from mathutils import Matrix, Vector

import artlib
import build_rocket_parts as G
from lab_props import solid_lathe

TAU = 2 * math.pi


def polar(r, a, z):
    return (r * math.cos(a), r * math.sin(a), z)


def surface(rf, a, z):
    """A matriz de um ponto do casco: +X para fora, +Y em volta, +Z para cima."""
    d = (rf(z + 0.01) - rf(z - 0.01)) / 0.02
    c, s = math.cos(a), math.sin(a)
    out, up = Vector((c, s, -d)).normalized(), Vector((d * c, d * s, 1)).normalized()
    m = Matrix((out, Vector((-s, c, 0)), up)).transposed().to_4x4()
    m.translation = Vector(polar(rf(z), a, z))
    return m


def on(part, rf, a, z, build):
    part.transformed(surface(rf, a, z), build)


def tile(part, top, base, normal, panel=0.0, slot="GlossBlack"):
    """Uma telha com corpo: a face de fora e as bordas até a pele. Só com a face, ela ficava no ar, a 2 cm da manta."""
    part.quad(top, slot, normal=normal, panel=panel)
    c = sum((Vector(v) for v in top), Vector()) / len(top)
    for k in range(len(top)):
        q = (k + 1) % len(top)
        part.quad([top[k], top[q], base[q], base[k]], slot, normal=(Vector(top[k]) + Vector(top[q])) / 2 - c, panel=panel)


def merge(part, src, m):
    """Copia outra peça em construção, com os materiais."""
    vs = [part.bm.verts.new(m @ v.co) for v in src.bm.verts]
    src.bm.verts.index_update()
    for f in src.bm.faces:
        g = part.bm.faces.new([vs[v.index] for v in f.verts])
        g.material_index, g.smooth = part.slot(src.slots[f.material_index]), f.smooth
        for a, b in zip(g.loops, f.loops):
            a[part.uv].uv, a[part.color] = b[src.uv].uv, b[src.color]


_ENGINES = {}


def engine(part, d, length, at, q=4, vac=True, tilt=None):
    """Um motor de verdade, da família dos foguetes, com o gimbal em `at` e o bocal para −Z."""
    from types import SimpleNamespace
    key = (d, length, q, vac)
    if key not in _ENGINES:
        cls = G.P.SMALL if d <= 0.8 else G.P.MEDIUM if d < 1.5 else G.P.HEAVY
        G.use(cls)
        e = SimpleNamespace(exit_d=d, length=length)
        _ENGINES[key] = G.engine(SimpleNamespace(q=q, engine=e, vac=e, asset=lambda n: "motor"), vac)[0]
        G.to_metres(_ENGINES[key])
        G.use(G.P.SMALL)
    merge(part, _ENGINES[key], Matrix.Translation(at) @ (tilt or Matrix()))


PUMP_X, PUMP_Z = 0.168, -0.045                  # onde ficam as entradas das duas bombas do motor pequeno, no sistema dele


def gimbal_mount(p, reach):
    """O que segura um motor pequeno (classe SMALL) pelo topo, no sistema dele: o assento, o anel do gimbal, o cone de empuxo que sobe até `reach` e os
    dois canos, com os foles, até as bombas. Sem isto o motor fica no ar: ele é uma peça separada, e z = 0 é o topo da cabeça."""
    solid_lathe(p, [(0.0, -0.004), (0.066, -0.004), (0.066, 0.030), (0.046, 0.045), (0.046, 0.070), (0.125, reach - 0.065 if reach > 0.18 else reach - 0.025), (0.125, reach), (0.0, reach)], "Metal", 32)
    solid_lathe(p, [(0.040, 0.044), (0.062, 0.044), (0.062, 0.070), (0.040, 0.070), (0.040, 0.044)], "Accent", 28)
    for x, slot in ((-PUMP_X, "GlossSilver"), (PUMP_X, "Foil")):
        p.tube((x, 0, PUMP_Z - 0.006), (x, 0, reach), 0.026, slot, 16, caps=True)
        for h in (PUMP_Z + 0.012, 0.055, 0.080, 0.105):
            p.tube((x, 0, h - 0.009), (x, 0, h + 0.009), 0.036, "Metal", 18, caps=True)


def thruster(p, at, d, length):
    """Motor auxiliar, pequeno: a cabeça, a câmara e o bocal com o anel da saída."""
    prof = artlib.bell(d * 0.13, d / 2, -length * 0.36, -length, 16)
    p.transformed(Matrix.Translation(at), lambda: (
        solid_lathe(p, [(0.0, 0.0), (d * 0.22, 0.0), (d * 0.22, -length * 0.10), (d * 0.30, -length * 0.12), (d * 0.30, -length * 0.20)][::-1], "Metal", 28),
        p.lathe([(d * 0.30, -length * 0.20), (d * 0.24, -length * 0.28), (d * 0.13, -length * 0.36)][::-1], "Metal", 32),
        p.lathe(prof[::-1], "Nozzle", 40), p.lathe([(x * 0.94, z) for x, z in prof], "Dark", 40),
        solid_lathe(p, [(d * 0.49, -length * 0.97), (d * 0.53, -length * 0.97), (d * 0.53, -length), (d * 0.47, -length)][::-1], "Metal", 40),
        [p.tube(polar(d * 0.34, TAU * k / 3, -length * 0.02), polar(d * 0.26, TAU * k / 3, -length * 0.30), d * 0.035, "GlossSilver", 10) for k in range(3)]))


# --- Casco -----------------------------------------------------------------------------------------------------------------------------------

def skin(part, rf, z0, z1, slot, rng, pitch=0.6, bands=(), seg=128, t0=0.0, t1=TAU, vertical=6, rivets=True, steps=3):
    """A pele em anéis: o cordão entre eles, as emendas verticais desencontradas e os rebites. `bands`: [(z0, z1, cor)]."""
    n = max(1, round((z1 - z0) / pitch))
    seams = [z0 + (z1 - z0) * k / n for k in range(1, n)]
    cuts = sorted({z0, z1, *seams} | {c for a, b, _ in bands for c in (a, b) if z0 < c < z1})
    for a, b in zip(cuts, cuts[1:]):
        s = next((s for x, y, s in bands if x <= (a + b) / 2 <= y), slot)
        part.lathe([(rf(a + (b - a) * k / steps), a + (b - a) * k / steps) for k in range(steps + 1)], s, seg, t0, t1, panel=rng.random())
    for z in seams:
        part.lathe([(rf(z - 0.012), z - 0.012), (rf(z) + 0.006, z - 0.005), (rf(z) + 0.006, z + 0.005), (rf(z + 0.012), z + 0.012)], "Metal", seg, t0, t1)
    marks = [z0, *seams, z1]
    for j, (a, b) in enumerate(zip(marks, marks[1:])):
        for k in range(vertical):
            t = t0 + (t1 - t0) * (k + 0.5 * (j % 2) + 0.2) / vertical
            up = (math.cos(t), math.sin(t), 0)
            part.beam(polar(rf(a) + 0.001, t, a + 0.02), polar(rf(b) + 0.001, t, b - 0.02), 0.012, "Metal", height=0.008, up=up)
            if rivets:
                for q in range(max(2, int((b - a) / 0.09))):
                    z = a + 0.04 + (b - a - 0.08) * q / max(1, int((b - a) / 0.09) - 1)
                    for e in (-0.028, 0.028):
                        o = t + e / rf(z)
                        part.tube(polar(rf(z) - 0.002, o, z), polar(rf(z) + 0.005, o, z), 0.006, "Metal", 6, caps=True, smooth=False)


def blanket(part, rf, z0, z1, rng, slot="Foil", cols=10, rows=3, amp=0.012, t0=0.0, t1=TAU):
    """Manta térmica acolchoada: gomos estufados, com a fita entre eles."""
    nu, nv = 10, 10
    for i in range(cols):
        for j in range(rows):
            a0, a1 = t0 + (t1 - t0) * i / cols, t0 + (t1 - t0) * (i + 1) / cols
            b0, b1 = z0 + (z1 - z0) * j / rows, z0 + (z1 - z0) * (j + 1) / rows
            g = []
            for q in range(nv + 1):
                row = []
                for p in range(nu + 1):
                    u, v = p / nu, q / nv
                    bulge = (math.sin(math.pi * u) * math.sin(math.pi * v)) ** 0.5
                    e = amp * (1.6 * bulge + (rng.uniform(-0.8, 0.8) if 0 < p < nu and 0 < q < nv else 0.0))
                    z = b0 + (b1 - b0) * v
                    row.append(polar(rf(z) + 0.004 + e, a0 + (a1 - a0) * u, z))
                g.append(row)
            part.grid(g, slot, [[(rng.random() * 0.6, 0.0)] * (nu + 1)] * (nv + 1))
    for i in range(cols + (0 if t1 - t0 > TAU - 1e-6 else 1)):
        a = t0 + (t1 - t0) * i / cols
        up = (math.cos(a), math.sin(a), 0)
        part.beam(polar(rf(z0) + 0.008, a, z0), polar(rf(z1) + 0.008, a, z1), 0.035, slot, height=0.008, up=up)
        for j in range(rows * 2):               # os botões que prendem a manta
            z = z0 + (z1 - z0) * (j + 0.5) / (rows * 2)
            part.tube(polar(rf(z) + 0.008, a, z), polar(rf(z) + 0.018, a, z), 0.014, "Metal", 10, caps=True)


def ring(part, rf, z, h=0.05, out=0.03, slot="Metal", seg=128, bolts=0):
    r = rf(z)
    part.lathe([(r - 0.01, z - h / 2), (r + out, z - h / 2), (r + out, z + h / 2), (r - 0.01, z + h / 2)], slot, seg, smooth=False)
    for k in range(bolts):
        a = TAU * (k + 0.5) / bolts
        part.tube(polar(r + out - 0.002, a, z), polar(r + out + 0.010, a, z), min(0.016, h * 0.3), "Dark", 6, caps=True, smooth=False)


def radiator(part, rf, a0, a1, z0, z1, n=9):
    """Radiador: a chapa branca um pouco afastada do casco, com os tubos por baixo da pintura e os coletores nas pontas."""
    m = 10
    g = lambda off, z: [polar(rf(z) + off, a0 + (a1 - a0) * k / m, z) for k in range(m + 1)]  # noqa: E731
    part.grid([g(0.035, z0), g(0.035, (z0 + z1) / 2), g(0.035, z1)], "GlossWhite")
    for z, way in ((z0, -1), (z1, 1)):
        part.grid([g(0.0, z), g(0.035, z)] if way < 0 else [g(0.035, z), g(0.0, z)], "Metal")
        for k in range(m):
            part.tube(polar(rf(z) + 0.035, a0 + (a1 - a0) * k / m, z), polar(rf(z) + 0.035, a0 + (a1 - a0) * (k + 1) / m, z), 0.016, "Metal", 10, caps=True)
    for a in (a0, a1):
        part.beam(polar(rf(z0) + 0.018, a, z0), polar(rf(z1) + 0.018, a, z1), 0.016, "Metal", height=0.045, up=(math.cos(a), math.sin(a), 0))
    for k in range(n):
        a = a0 + (a1 - a0) * (k + 0.5) / n
        part.tube(polar(rf(z0) + 0.034, a, z0 + 0.03), polar(rf(z1) + 0.034, a, z1 - 0.03), 0.009, "GlossWhite", 8)


def rcs(part, rf, a, z, k=1.0, slot="GlossWhite"):
    """Um grupo de quatro jatos de manobra, na carenagem dele."""
    def build():
        part.box((0.035 * k, 0, 0), (0.09 * k, 0.30 * k, 0.34 * k), slot)
        part.box((0.085 * k, 0, 0), (0.02 * k, 0.24 * k, 0.28 * k), "Metal")
        for d in ((0.35, 0, 1), (0.35, 0, -1), (0.35, 1, 0), (0.35, -1, 0)):
            v = Vector(d).normalized()
            o = Vector((0.07 * k, v.y * 0.12 * k, v.z * 0.14 * k))
            m = Matrix.Translation(o) @ v.to_track_quat("Z", "Y").to_matrix().to_4x4()
            part.transformed(m, lambda: (part.lathe([(0.022 * k, 0.0), (0.022 * k, 0.03 * k), (0.050 * k, 0.12 * k)], "Nozzle", 20), part.lathe([(0.046 * k, 0.12 * k), (0.018 * k, 0.03 * k), (0.0, 0.03 * k)], "Dark", 20)))
    on(part, rf, a, z, build)


def window(part, rf, a, z, w, slot="Metal"):
    """Janela redonda: o aro com os parafusos, o vidro recuado em duas camadas e a junta."""
    lift = 0.010 + w * w / (2 * rf(z))          # o casco é curvo, e o vidro, plano: sem subir, o casco furaria o vidro

    def build():
        def lens():
            solid_lathe(part, [(w * 1.36, -0.06 - lift), (w * 1.36, 0.022), (w * 1.28, 0.034), (w * 1.06, 0.034), (w, 0.012)], slot, 40)
            part.lathe([(w, 0.012), (w * 0.94, -0.006)], "Dark", 40)
            part.lathe([(w * 0.94, -0.006), (w * 0.5, 0.002), (0.0, 0.004)], "Glass", 40)
            for k in range(12):
                t = TAU * k / 12
                part.tube(polar(w * 1.18, t, 0.030), polar(w * 1.18, t, 0.042), max(0.008, w * 0.045), "Dark", 6, caps=True, smooth=False)
        part.transformed(Matrix.Translation((lift, 0, 0)) @ Matrix.Rotation(math.pi / 2, 4, "Y"), lens)
    on(part, rf, a, z, build)


def hatch(part, rf, a, z, w, h, slot="GlossWhite"):
    """Escotilha: a moldura, a porta de cantos redondos, a janelinha, as dobradiças e a alavanca."""
    def rounded(hw, hh, r, x, s):
        pts = [(x, cy + r * math.cos(t), cz + r * math.sin(t)) for cy, cz, t0 in ((hw - r, hh - r, 0), (-hw + r, hh - r, 1), (-hw + r, -hh + r, 2), (hw - r, -hh + r, 3)) for t in (math.pi / 2 * (t0 + k / 6) for k in range(7))]
        part.quad(pts, s, normal=(1, 0, 0))
        back = [(-0.12, p[1], p[2]) for p in pts]
        for k in range(len(pts)):
            q = (k + 1) % len(pts)
            part.quad([pts[k], pts[q], back[q], back[k]], s, normal=(0, pts[k][1] + pts[q][1], pts[k][2] + pts[q][2]))

    def build():
        rounded(w / 2 + 0.07, h / 2 + 0.07, 0.14, 0.030, "Accent")
        rounded(w / 2 + 0.015, h / 2 + 0.015, 0.11, 0.036, "Dark")
        rounded(w / 2, h / 2, 0.10, 0.052, slot)
        for s in (-1, 1):
            part.box((0.055, -w / 2 - 0.03, s * h * 0.28), (0.05, 0.11, 0.13), "Metal")
            part.tube((0.085, -w / 2 - 0.03, s * h * 0.28 - 0.08), (0.085, -w / 2 - 0.03, s * h * 0.28 + 0.08), 0.018, "Metal", 12, caps=True)
        part.tube((0.052, w * 0.30, -h * 0.10), (0.10, w * 0.30, -h * 0.10), 0.03, "Metal", 14, caps=True)
        part.beam((0.10, w * 0.32, -h * 0.10), (0.10, w * 0.05, -h * 0.10), 0.025, "Accent", height=0.035)
        part.transformed(Matrix.Translation((0.050, 0, h * 0.22)) @ Matrix.Rotation(math.pi / 2, 4, "Y"), lambda: (solid_lathe(part, [(w * 0.17, 0.0), (w * 0.17, 0.018), (w * 0.13, 0.018), (w * 0.13, 0.006)], "Metal", 28), part.lathe([(w * 0.13, 0.006), (0.0, 0.010)], "Glass", 28)))
    on(part, rf, a, z, build)


def handrail(part, pts, out, slot="Accent", off=0.07, r=0.014):
    """Corrimão de astronauta: o tubo afastado do casco, com um pé em cada ponto. `out(p)`: para onde é fora."""
    tops = [Vector(p) + Vector(out(Vector(p))).normalized() * off for p in pts]
    part.sweep(tops, [r] * len(tops), slot, sides=10, cap=True)
    for p, t in zip(pts, tops):
        part.tube(p, t, r * 0.9, "Metal", 8, caps=True)
        part.tube(Vector(p), Vector(p).lerp(t, 0.12), r * 2.2, "Metal", 10, caps=True)


def radial(p):
    return Vector((p.x, p.y, 0))


def dish(part, m, r=0.35, mast=0.3):
    """Antena parabólica num mastro com junta: o prato com nervuras nas costas, o tripé e o alimentador. O prato olha para +Z de `m`."""
    f = r * 0.75

    def build():
        part.tube((0, 0, -mast), (0, 0, -0.04), r * 0.05, "Metal", 12)
        part.tube((0, 0, -mast - 0.012), (0, 0, -mast + 0.020), max(0.022, r * 0.14), "Metal", 16, caps=True)      # a base, que assenta no casco
        part.tube((-r * 0.16, 0, -0.04), (r * 0.16, 0, -0.04), r * 0.09, "Accent", 18, caps=True)        # a junta, encostada no prato: antes, ele ficava 4 cm no ar
        part.tube((0, 0, -0.06), (0, 0, 0.01), r * 0.06, "Metal", 12, caps=True)
        prof = [(r * k / 14, (r * k / 14) ** 2 / (4 * f)) for k in range(15)]
        part.lathe(prof[::-1], "GlossWhite", 56)
        part.lathe([(x, z - 0.012) for x, z in prof], "Body", 56)
        part.lathe([(r, prof[-1][1] - 0.012), (r * 1.015, prof[-1][1] - 0.006), (r, prof[-1][1])], "Metal", 56)
        for k in range(12):
            a = TAU * k / 12
            part.sweep([polar(x, a, z - 0.013) for x, z in prof[2:]], [r * 0.013] * 13, "Metal", sides=6)
        for k in range(3):
            a = TAU * k / 3
            part.tube(polar(r * 0.80, a, (r * 0.8) ** 2 / (4 * f)), polar(r * 0.05, a, f * 0.98), r * 0.014, "Metal", 8)
        part.lathe([(0.0, f * 0.88), (r * 0.10, f * 0.90), (r * 0.07, f * 1.06), (0.0, f * 1.08)], "Accent", 24)
    part.transformed(m, build)


def dock(part, z, r=0.62, at=(0.0, 0.0)):
    """O encaixe de acoplamento, igual em todas as naves: a base, os foles, o anel macio com as três pétalas, os ganchos e a escotilha no meio."""
    def build():
        solid_lathe(part, [(r * 1.12, 0.0), (r * 1.12, 0.05), (r * 1.02, 0.07), (r * 1.02, 0.13), (r * 0.98, 0.15), (r * 0.82, 0.15), (r * 0.82, 0.02), (r * 0.70, 0.02)], "Metal", 72)
        part.lathe([(r * 0.96, 0.153), (r * 0.92, 0.160), (r * 0.88, 0.153)], "Dark", 72)             # a junta de vedação
        part.lathe([(r * 0.80 - 0.012 * (k % 2), 0.03 + 0.018 * k) for k in range(9)][::-1], "Dark", 56)
        solid_lathe(part, [(r * 0.80, 0.17), (r * 0.80, 0.215), (r * 0.70, 0.215), (r * 0.70, 0.17)], "GlossSilver", 72)
        for k in range(3):
            a = TAU * k / 3
            up = (math.cos(a), math.sin(a), 0)
            pts = [(r * 0.79, -0.24, 0.217), (r * 0.79, 0.24, 0.217), (r * 0.60, 0.12, 0.44), (r * 0.60, -0.12, 0.44)]
            rot = Matrix.Rotation(a, 4, "Z")
            q = [rot @ Vector((x, y * r / 0.62, h)) for x, y, h in pts]
            for off, way in ((0.0, 1), (-0.022, -1)):
                part.quad([v + Vector(up) * off for v in q], "Accent", normal=Vector(up) * way)
            for v, w in zip(q, q[1:] + q[:1]):
                part.quad([v, w, w - Vector(up) * 0.022, v - Vector(up) * 0.022], "Metal")
            part.tube(polar(r * 0.75, a + TAU / 6, 0.21), polar(r * 0.75, a + TAU / 6, 0.26), 0.03, "GlossSilver", 14, caps=True)
        for k in range(12):
            a = TAU * (k + 0.5) / 12
            part.box(polar(r * 1.06, a, 0.095), (0.06, 0.07, 0.07), "Dark" if k % 2 else "GlossSilver", rotation_z=a)
        for k in range(36):
            a = TAU * k / 36
            part.tube(polar(r * 1.075, a, 0.048), polar(r * 1.075, a, 0.060), 0.010, "Dark", 6, caps=True, smooth=False)
        solid_lathe(part, [(r * 0.70, 0.02), (r * 0.60, 0.02), (r * 0.58, 0.05), (0.12, 0.07)], "GlossWhite", 56)
        solid_lathe(part, [(0.12, 0.07), (0.12, 0.085), (0.085, 0.085), (0.085, 0.07)], "Metal", 28)
        part.lathe([(0.085, 0.072), (0.0, 0.076)], "Glass", 28)
        part.beam((0.20, 0.12, 0.085), (0.34, -0.10, 0.085), 0.03, "Accent", height=0.03)
    part.transformed(Matrix.Translation((*at, z)), build)


# --- Tanques, tirantes e pernas -------------------------------------------------------------------------------------------------------------------

def tank(part, c, r, slot, rng):
    """Tanque esférico: o casco em gomos, a cinta com parafusos, as tiras que o prendem e os tubos nos polos."""
    def build():
        n = 8
        for k in range(n):
            part.lathe([(r * math.cos(t), r * math.sin(t)) for t in (math.pi * (q / 28 - 0.5) for q in range(29))], slot, 72, TAU * k / n, TAU * (k + 1) / n, panel=rng.random() * 0.5)
            a = TAU * k / n
            part.sweep([polar((r + 0.002) * math.cos(t), a, (r + 0.002) * math.sin(t)) for t in (math.pi * (q / 18 - 0.5) * 0.96 for q in range(19))], [r * 0.006] * 19, "Metal", sides=6)
        solid_lathe(part, [(r * 0.998, -r * 0.05), (r * 1.035, -r * 0.05), (r * 1.035, r * 0.05), (r * 0.998, r * 0.05)], "Metal", 72)
        for k in range(24):
            a = TAU * k / 24
            part.tube(polar(r * 1.03, a, 0), polar(r * 1.05, a, 0), r * 0.018, "Dark", 6, caps=True, smooth=False)
        for s in (-1, 1):
            part.lathe([(0.0, s * r * 1.10), (r * 0.10, s * r * 1.10), (r * 0.10, s * r * 0.99)][::-s], "Metal", 24, smooth=False)
            part.lathe([(r * 0.17, s * r * 0.975), (r * 0.17, s * r * 1.02), (r * 0.09, s * r * 1.02)][::s], "Metal", 24, smooth=False)
    part.transformed(Matrix.Translation(c), build)


def strut(part, a, b, r, slot="Metal", fork=True):
    """Tirante com as pontas em garfo e o pino."""
    a, b = Vector(a), Vector(b)
    d = (b - a).normalized()
    L = (b - a).length
    part.tube(a + d * min(0.12, L * 0.1), b - d * min(0.12, L * 0.1), r, slot, 16, caps=True)
    if fork:
        side = d.cross(Vector((0, 0, 1)))
        side = (side if side.length > 0.1 else Vector((1, 0, 0))).normalized()
        for p, w in ((a, d), (b, -d)):
            part.tube(p + w * 0.02, p + w * min(0.20, L * 0.15), r * 1.35, "Metal", 14, caps=True)
            part.tube(p - side * r * 2.0, p + side * r * 2.0, r * 0.9, "Dark", 12, caps=True)


def foot(part, c, r):
    """A sapata larga de pouso, com as nervuras e a sonda que sente o chão."""
    def build():
        solid_lathe(part, [(0.0, 0.0), (r * 0.80, 0.0), (r, r * 0.12), (r, r * 0.17)], "Foil", 48)
        solid_lathe(part, [(r, r * 0.17), (r * 0.94, r * 0.17), (r * 0.80, r * 0.07), (r * 0.22, r * 0.10), (r * 0.18, r * 0.34), (0.0, r * 0.36)], "Metal", 48)
        for k in range(10):
            a = TAU * k / 10
            part.beam(polar(r * 0.18, a, r * 0.20), polar(r * 0.92, a, r * 0.14), r * 0.03, "Metal", height=r * 0.10)
    part.transformed(Matrix.Translation(c), build)


def joint(part, p, axis, r, w, slot="Accent"):
    """Junta de perna: o tambor, as tampas com parafusos."""
    p, axis = Vector(p), Vector(axis).normalized()
    part.tube(p - axis * w, p + axis * w, r, slot, 36, caps=True)
    for s in (-1, 1):
        part.tube(p + axis * s * w, p + axis * s * (w + 0.03), r * 0.72, "Metal", 30, caps=True)
        u = axis.orthogonal().normalized()
        v = axis.cross(u)
        for k in range(8):
            q = p + axis * s * (w + 0.03) + (u * math.cos(TAU * k / 8) + v * math.sin(TAU * k / 8)) * r * 0.52
            part.tube(q, q + axis * s * 0.015, r * 0.07, "Dark", 6, caps=True, smooth=False)


# --- Painéis solares --------------------------------------------------------------------------------------------------------------------------------

def wing_matrix(p, s, rise=0.0):
    """Põe um painel na nave em pé: o lado `s` (±Y), subindo `rise` graus, com as células para +X."""
    y = Vector((0, s * math.cos(math.radians(rise)), math.sin(math.radians(rise))))
    z = Vector((1, 0, 0))
    m = Matrix((y.cross(z), y, z)).transposed().to_4x4()
    m.translation = Vector(p)
    return m


def cells(part, rng, inside, box, cw, ch, z=0.0, gap=0.008, turn=0.0, at=(0.0, 0.0)):
    """Células de cantos cortados, com os fios de prata, onde a célula inteira cabe em `inside(x, y)`. O retângulo `box` gira `turn` em torno de `at`."""
    x0, x1, y0, y1 = box
    nx, ny = max(1, int((x1 - x0) / cw)), max(1, int((y1 - y0) / ch))
    cw, ch = (x1 - x0) / nx, (y1 - y0) / ny
    ct, st = math.cos(turn), math.sin(turn)
    P = lambda x, y, h=0.0: (at[0] + x * ct - y * st, at[1] + x * st + y * ct, z + h)  # noqa: E731
    for j in range(ny):
        for i in range(nx):
            xa, ya, xb, yb = x0 + i * cw + gap / 2, y0 + j * ch + gap / 2, x0 + (i + 1) * cw - gap / 2, y0 + (j + 1) * ch - gap / 2
            k = min(cw, ch) * 0.16
            pts = [(xa + k, ya), (xb - k, ya), (xb, ya + k), (xb, yb - k), (xb - k, yb), (xa + k, yb), (xa, yb - k), (xa, ya + k)]
            if not all(inside(*P(x, y)[:2]) for x, y in pts):
                continue
            part.quad([P(x, y) for x, y in pts], "Solar", normal=(0, 0, 1), panel=rng.random())
            for f in (0.33, 0.67):              # os dois fios que recolhem a energia
                x = xa + (xb - xa) * f
                w = min(cw, ch) * 0.014
                part.quad([P(x - w, ya, 0.0012), P(x + w, ya, 0.0012), P(x + w, yb, 0.0012), P(x - w, yb, 0.0012)], "GlossSilver", normal=(0, 0, 1))


def drive(part, y0, y1, r=0.09):
    """A junta que gira o painel para o Sol: o tambor, o motor e o anel dos cabos."""
    part.tube((0, y0, 0), (0, y1, 0), r * 0.55, "Metal", 20, caps=True)
    L = y1 - y0
    part.tube((0, y0, 0), (0, y0 + min(0.16, L * 0.5), 0), r, "GlossSilver", 28, caps=True)
    part.tube((0, y0 + min(0.16, L * 0.5), 0), (0, y0 + min(0.20, L * 0.6), 0), r * 1.15, "Accent", 28, caps=True)
    part.box((0, y0 + 0.07, -r * 1.2), (r * 1.1, 0.12, r * 1.1), "Dark")


def rigid_panel(part, rng, w, y0, y1, cw=0.11, ch=0.13):
    """Um painel rígido: o miolo, a moldura, as células na frente, e nas costas a colmeia reforçada com os cabos."""
    t = 0.030
    L, ym = y1 - y0, (y0 + y1) / 2
    part.box((0, ym, 0), (w, L, t), "GlossBlack")
    for s in (-1, 1):
        part.box((s * (w / 2 - 0.012), ym, 0), (0.024, L, t + 0.016), "Metal")
        part.box((0, ym + s * (L / 2 - 0.012), 0), (w, 0.024, t + 0.016), "Metal")
        for q in (-1, 1):
            part.box((s * (w / 2 - 0.05), ym + q * (L / 2 - 0.05), 0.0), (0.09, 0.09, t + 0.020), "Accent")
    cells(part, rng, lambda x, y: True, (-w / 2 + 0.035, w / 2 - 0.035, y0 + 0.035, y1 - 0.035), cw, ch, t / 2 + 0.002)
    part.quad([(-w / 2 + 0.03, y0 + 0.03, -t / 2 - 0.002), (w / 2 - 0.03, y0 + 0.03, -t / 2 - 0.002), (w / 2 - 0.03, y1 - 0.03, -t / 2 - 0.002), (-w / 2 + 0.03, y1 - 0.03, -t / 2 - 0.002)], "Foil", normal=(0, 0, -1))
    for s in (-1, 1):
        part.beam((-w / 2 + 0.03, y0 + 0.03 if s > 0 else y1 - 0.03, -t / 2 - 0.014), (w / 2 - 0.03, y1 - 0.03 if s > 0 else y0 + 0.03, -t / 2 - 0.014), 0.025, "Metal", height=0.022)
    part.box((0, ym, -t / 2 - 0.016), (w - 0.06, 0.03, 0.026), "Metal")
    part.tube((w * 0.30, y0 + 0.02, -t / 2 - 0.02), (w * 0.30, y1 - 0.02, -t / 2 - 0.02), 0.010, "Dark", 8)
    for y in (y0 + 0.022, y1 - 0.022):          # os terminais do cabo, presos na moldura
        part.box((w * 0.30, y, -t / 2 - 0.014), (0.05, 0.030, 0.034), "Dark")


def folding_wing(part, m, rng, w, l, n, arm=0.35):
    """A asa de painéis que dobram em sanfona: a junta, a forquilha, os painéis e as dobradiças com a mola."""
    def build():
        drive(part, 0.0, arm * 0.55)
        for s in (-1, 1):
            part.tube((0, arm * 0.5, 0), (s * w * 0.36, arm, 0), 0.020, "Metal", 12)
        part.tube((-w * 0.42, arm, 0), (w * 0.42, arm, 0), 0.020, "Metal", 12, caps=True)
        for k in range(n):
            y = arm + 0.03 + k * (l + 0.045)
            rigid_panel(part, rng, w, y, y + l)
            for s in (-0.34, 0.34):
                part.tube((s * w - 0.06, y - 0.022, 0), (s * w + 0.06, y - 0.022, 0), 0.020, "GlossSilver", 14, caps=True)
                part.box((s * w, y - 0.005, 0.022), (0.07, 0.055, 0.012), "Accent")
    part.transformed(m, build)


def fan_wing(part, m, rng, R, arm=0.5, gores=12):
    """O leque redondo: cada gomo é uma folha fina com células, esticada entre duas varetas; no meio, o tambor que o abre."""
    def build():
        drive(part, 0.0, arm, 0.11)
        c = Vector((0, arm + R + 0.03, 0))
        part.beam((0, arm - 0.02, -0.05), c + Vector((0, 0, -0.05)), 0.10, "Metal", height=0.06)      # a haste, por trás, até o tambor
        for s in (-1, 1):
            part.tube((s * 0.10, arm, -0.05), c + Vector((s * 0.16, -0.2, -0.05)), 0.012, "Metal", 8)
        r0, g = 0.30, TAU / gores
        hw = math.tan(g / 2)
        for k in range(gores):
            a = g * (k + 0.5)
            ct, st = math.cos(a), math.sin(a)
            W = lambda u, v, z=0.0: (c.x + u * ct - v * st, c.y + u * st + v * ct, z)  # noqa: E731
            R1 = R * math.cos(g / 2)
            e = 0.030
            lo, hi = r0 * hw - e, R1 * hw - e
            for z, slot, way in ((0.0, "GlossBlack", 1), (-0.006, "Foil", -1)):
                part.quad([W(r0, -lo, z), W(R1, -hi, z), W(R1, hi, z), W(r0, lo, z)], slot, normal=(0, 0, way))
            inside = lambda x, y, a=a: (lambda u, v: r0 + 0.03 < u < R1 - 0.03 and abs(v) < u * hw - e - 0.012)(  # noqa: E731
                (x - c.x) * math.cos(a) + (y - c.y) * math.sin(a), -(x - c.x) * math.sin(a) + (y - c.y) * math.cos(a))
            rows = int((R1 - r0 - 0.06) / 0.135)
            for j in range(rows):               # cada fileira tem quantas células couberem na largura dela
                u0 = r0 + 0.03 + j * (R1 - r0 - 0.06) / rows
                u1 = u0 + (R1 - r0 - 0.06) / rows
                half = u0 * hw - e - 0.014
                if half > 0.05:
                    cells(part, rng, inside, (u0, u1, -half, half), 1.0, 0.145, 0.004, 0.008, a, (c.x, c.y))
            for u in (R1 - 0.015, r0 + 0.01):
                part.beam(W(u, -u * hw + e, 0.0), W(u, u * hw - e, 0.0), 0.030, "Metal", height=0.020)
            b = g * k                           # a vareta entre dois gomos, mais fina na ponta, com o cabo que a estica
            d = Vector((math.cos(b), math.sin(b), 0))
            part.sweep([c + d * 0.2, c + d * R * 0.6, c + d * R], [0.024, 0.018, 0.012], "GlossSilver", sides=12, cap=True)
            part.tube(c + d * R - Vector((0, 0, 0.02)), c + d * R + Vector((0, 0, 0.02)), 0.028, "Accent", 14, caps=True)
            d2 = Vector((math.cos(b + g), math.sin(b + g), 0))
            part.tube(c + d * R, c + d2 * R, 0.005, "Metal", 6)
            part.tube(c + d * R * 0.97 - Vector((0, 0, 0.01)), c + Vector((0, 0, -0.26)), 0.005, "Metal", 6)
        part.transformed(Matrix.Translation(c), lambda: (solid_lathe(part, [(0.0, -0.30), (0.14, -0.30), (0.20, -0.16), (0.27, -0.10), (0.27, 0.05), (0.20, 0.09), (0.12, 0.09), (0.12, 0.12), (0.0, 0.12)], "GlossSilver", 48),
                                                         solid_lathe(part, [(0.272, -0.06), (0.285, -0.05), (0.285, 0.01), (0.272, 0.02)], "Accent", 48)))
        for k in range(12):
            a = TAU * k / 12
            part.tube(c + Vector(polar(0.235, a, 0.065)), c + Vector(polar(0.235, a, 0.085)), 0.012, "Dark", 6, caps=True, smooth=False)
    part.transformed(m, build)


def leaf_wing(part, m, rng, L, W, arm=1.0):
    """O painel em folha: a nervura central e as laterais sustentam a lâmina, com as fileiras de células entre elas."""
    half = lambda f: W / 2 * math.sin(math.pi * max(0.0, min(1.0, f)) ** 0.78) ** 0.82 if 0 < f < 1 else 0.0  # noqa: E731

    def build():
        drive(part, 0.0, 0.40, 0.10)
        y0 = arm
        part.sweep([(0, 0.35, 0), (0, y0, 0), (0, y0 + L * 0.6, 0), (0, y0 + L + 0.05, 0)], [0.055, 0.050, 0.030, 0.010], "GlossSilver", sides=14, cap=True)
        part.tube((0, y0 + L + 0.035, 0), (0, y0 + L + 0.055, 0), 0.014, "Accent", 12, caps=True)
        n = 40
        fs = [k / n for k in range(n + 1)]
        for s in (-1, 1):
            edge = [(s * (max(0.03, half(f)) if f < 0.5 else max(0.008, half(f))), y0 + L * f) for f in fs]      # na ponta, as duas bordas se fecham na haste
            for z, slot, way in ((0.0, "GlossBlack", 1), (-0.008, "Foil", -1)):
                for (xa, ya), (xb, yb) in zip(edge, edge[1:]):
                    part.quad([(s * min(0.03, abs(xa)), ya, z), (xa, ya, z), (xb, yb, z), (s * min(0.03, abs(xb)), yb, z)], slot, normal=(0, 0, way))
            part.sweep([(x, y, -0.002) for x, y in edge], [0.018] * len(edge), "GlossGreen", sides=10)
            lean = math.radians(32)             # as nervuras saem inclinadas para a ponta
            veins = 11
            for k in range(veins + 1):
                yv = y0 + L * (0.02 + 0.84 * k / veins)
                t = 0.0
                while t < W and abs(t * math.cos(lean)) < half((yv + t * math.sin(lean) - y0) / L):
                    t += 0.01
                if t > 0.05:
                    tip = (s * t * math.cos(lean), yv + t * math.sin(lean), 0.004)
                    part.sweep([(0, yv, 0.004), tip], [0.016, 0.007], "GlossSilver", sides=8)
                    part.sweep([(0, yv, -0.02), (tip[0] * 0.9, yv + (tip[1] - yv) * 0.9, -0.012)], [0.020, 0.008], "Metal", sides=8)
            step, ct, st = L * 0.84 / veins, math.cos(lean), math.sin(lean)

            def span(yv):                       # de onde a onde a reta que sai da nervura central em `yv`, paralela às laterais, corre dentro da folha
                ts = [0.004 * q for q in range(int(W / 0.004))]
                ok = [t for t in ts if t * ct > 0.066 and t * ct < half((yv + t * st - y0) / L) - 0.034]
                return (ok[0], ok[-1]) if ok else None

            def cell(la, lb, a, b):             # uma célula entre as retas `la` e `lb`, da fração `a` à `b` de cada uma, com os cantos cortados e os fios
                (ya, (a0, a1)), (yb, (b0, b1)) = la, lb
                at_ = lambda q, v: Vector((s * ct * (t := (a0 + (a1 - a0) * q) * (1 - v) + (b0 + (b1 - b0) * q) * v), ya + (yb - ya) * v + t * st, 0))  # noqa: E731
                c = [at_(a, 0), at_(b, 0), at_(b, 1), at_(a, 1)]
                mid = sum(c, Vector()) / 4
                c = [q + (mid - q).normalized() * 0.006 for q in c]
                out = []
                for q in range(4):
                    p0, p1, p2 = c[q - 1], c[q], c[(q + 1) % 4]
                    k_ = min(0.018, (p0 - p1).length * 0.3, (p2 - p1).length * 0.3)
                    out += [p1 + (p0 - p1).normalized() * k_, p1 + (p2 - p1).normalized() * k_]
                part.quad([(q.x, q.y, 0.004) for q in out], "Solar", normal=(0, 0, 1), panel=rng.random())
                for v in (0.33, 0.67):          # os dois fios que recolhem a energia
                    p0, p1 = c[0].lerp(c[3], v), c[1].lerp(c[2], v)
                    o = (c[3] - c[0]).normalized() * 0.0022
                    part.quad([(q.x, q.y, 0.0052) for q in (p0 - o, p1 - o, p1 + o, p0 + o)], "GlossSilver", normal=(0, 0, 1))
            for k in range(-4, veins + 3):      # duas fileiras de células em cada vão, paralelas às nervuras e cortadas na medida da folha
                yv, edge_ = y0 + L * 0.02 + step * k, 0.024 / ct
                for j in range(2):
                    la, lb = (yv + edge_ + (step - 2 * edge_) * q / 2 for q in (j, j + 1))
                    ta, tb = span(la), span(lb)
                    if not ta or not tb or min(ta[1] - ta[0], tb[1] - tb[0]) < 0.05:
                        continue
                    n_ = max(1, round(((ta[1] - ta[0]) + (tb[1] - tb[0])) / 2 / 0.17))
                    for q in range(n_):
                        cell((la, ta), (lb, tb), q / n_, (q + 1) / n_)
    part.transformed(m, build)


def fan_gore(part, rng, R, gores=12):
    """Um gomo do leque, com a vareta de um lado. O pivô é o centro do tambor, e ele se estende em +X, com as células em +Z."""
    g = TAU / gores
    hw, r0, e = math.tan(g / 2), 0.30, 0.030
    R1 = R * math.cos(g / 2)
    lo, hi = r0 * hw - e, R1 * hw - e
    for z, slot, way in ((0.0, "GlossBlack", 1), (-0.003, "Foil", -1)):
        part.quad([(r0, -lo, z), (R1, -hi, z), (R1, hi, z), (r0, lo, z)], slot, normal=(0, 0, way))
    rows = int((R1 - r0 - 0.06) / 0.135)
    inside = lambda x, y: r0 + 0.03 < x < R1 - 0.03 and abs(y) < x * hw - e - 0.012  # noqa: E731
    for j in range(rows):
        u0 = r0 + 0.03 + j * (R1 - r0 - 0.06) / rows
        half = u0 * hw - e - 0.014
        if half > 0.05:
            cells(part, rng, inside, (u0, u0 + (R1 - r0 - 0.06) / rows, -half, half), 1.0, 0.145, 0.002)
    for u in (R1 - 0.015, r0 + 0.01):
        part.beam((u, -u * hw + e, 0.0), (u, u * hw - e, 0.0), 0.030, "Metal", height=0.016)
    for j in (1, 2, 3):                         # as talas das costas, que deixam a folha esticada
        u = r0 + (R1 - r0) * j / 4
        part.beam((u, -u * hw + e, -0.008), (u, u * hw - e, -0.008), 0.018, "Metal", height=0.010)
    d = Vector((math.cos(g / 2), math.sin(g / 2), 0))
    part.sweep([d * 0.20, d * R * 0.6, d * R], [0.024, 0.018, 0.012], "GlossSilver", sides=12, cap=True)
    part.tube(d * R - Vector((0, 0, 0.02)), d * R + Vector((0, 0, 0.02)), 0.028, "Accent", 14, caps=True)
    part.beam((R1 - 0.015, -hi, 0.0), (R * math.cos(g / 2), -R * math.sin(g / 2) + 0.02, 0.0), 0.016, "Metal", height=0.012)


def fan_arm(part, L, fan_r):
    """O braço do leque: o olhal, a junta que o aponta para o Sol, a haste em treliça e o tambor. O pivô é o olhal, em +X, com as células para +Z."""
    part.tube((0, -0.09, 0), (0, 0.09, 0), 0.055, "GlossSilver", 24, caps=True)
    part.beam((0.0, 0, 0), (0.16, 0, 0), 0.10, "Metal", height=0.07)
    part.tube((0.12, 0, 0), (0.30, 0, 0), 0.085, "GlossSilver", 28, caps=True)
    part.tube((0.30, 0, 0), (0.35, 0, 0), 0.098, "Accent", 28, caps=True)
    part.box((0.21, 0, -0.095), (0.14, 0.10, 0.05), "Dark")
    x0, x1 = 0.35, L - 0.26
    part.tube((x0, 0, -0.05), (L - fan_r - 0.02, 0, -0.05), 0.042, "Metal", 18, caps=True)
    for s in (-1, 1):                           # por trás do leque, a haste vira uma treliça chata
        part.beam((x0 + 0.06, s * 0.04, -0.06), (x1, s * 0.13, -0.06), 0.022, "Metal", height=0.03)
    n = 9
    for k in range(n):
        a, b = x0 + 0.1 + (x1 - x0 - 0.1) * k / n, x0 + 0.1 + (x1 - x0 - 0.1) * (k + 1) / n
        w = lambda x: 0.04 + 0.09 * (x - x0) / (x1 - x0)  # noqa: E731
        s = 1 if k % 2 else -1
        part.beam((a, s * w(a), -0.06), (b, -s * w(b), -0.06), 0.014, "Metal", height=0.018)
    part.tube((x0, 0.05, -0.08), (x1, 0.10, -0.08), 0.010, "Dark", 8)

    def hub():
        solid_lathe(part, [(0.0, -0.16), (0.15, -0.16), (0.21, -0.12), (0.275, -0.08), (0.275, -0.025), (0.19, -0.02)], "GlossSilver", 56)
        part.lathe([(0.19, -0.02), (0.19, 0.075)], "Dark", 56)
        solid_lathe(part, [(0.19, 0.075), (0.265, 0.075), (0.265, 0.090), (0.20, 0.105), (0.12, 0.105), (0.12, 0.120), (0.0, 0.120)], "GlossSilver", 56)
        solid_lathe(part, [(0.277, -0.068), (0.286, -0.062), (0.286, -0.042), (0.277, -0.036)], "Accent", 56)
        for k in range(12):
            part.tube(polar(0.232, TAU * k / 12, 0.095), polar(0.232, TAU * k / 12, 0.108), 0.012, "Dark", 6, caps=True, smooth=False)
        part.box((-0.02, 0, -0.17), (0.12, 0.10, 0.03), "Dark")
    part.transformed(Matrix.Translation((L, 0, 0)), hub)


def shield(part, b, depth, rng, rows=9, tile=0.012, slot="Oak"):
    """O escudo térmico no fundo de uma cápsula: a calota de blocos, com a borda de raio `b` em z = 0."""
    sr = (b * b + depth ** 2) / (2 * depth)
    cap = lambda r: sr - depth - math.sqrt(sr * sr - r * r)  # noqa: E731
    part.lathe([(b * k / 24, cap(b * k / 24)) for k in range(25)][::-1], "Dark", 128)
    for j in range(rows):
        r0, r1 = b * (j + 0.02) / rows, b * (j + 0.98) / rows
        n = max(1, 6 * j)
        for k in range(n):
            t0, t1 = (TAU * (k + 0.02) / n, TAU * (k + 0.98) / n) if n > 1 else (0.0, TAU)
            q = 3 if n > 1 else 24
            g = [[polar(r, t0 + (t1 - t0) * u / q, cap(r) - tile) for u in range(q, -1, -1)] for r in (max(r0, 0.001), (r0 + r1) / 2, r1)]
            part.grid(g, slot, [[(rng.random(), 0.0)] * (q + 1)] * 3)


def vent(part, rf, a, z, slot="Accent"):
    """O respiro de um tanque: a placa, o cano curvado para baixo e a etiqueta na cor do propelente."""
    on(part, rf, a, z, lambda: (part.box((0.02, 0, 0), (0.05, 0.16, 0.20), "Metal"), part.tube((0.04, 0, 0.0), (0.10, 0, -0.05), 0.035, "GlossSilver", 18, caps=True),
                                part.tube((0.10, 0, -0.05), (0.112, 0, -0.06), 0.026, "Dark", 16, caps=True), part.box((0.047, 0, 0.075), (0.006, 0.12, 0.025), slot)))


def rim_jets(part, rf, a, z, d=0.05):
    """O par de jatos rentes que vira uma cápsula na volta."""
    for s in (-d, d):
        on(part, rf, a + s, z, lambda: part.transformed(Matrix.Rotation(math.pi / 2, 4, "Y"), lambda: (solid_lathe(part, [(0.055, -0.02), (0.055, 0.092), (0.040, 0.092)], "Metal", 20), part.lathe([(0.040, 0.092), (0.0, 0.05)], "Dark", 20))))


def leaf_panel(part, rng, w, l, gap, mid, outer=None):
    """Uma folha de painel dobrável. O pivô é a dobradiça de dentro, e ela se estende em +X, com as células para +Z. `mid`: a altura do meio da folha;
    `outer`: a altura do pino da dobradiça de fora."""
    part.transformed(Matrix.Translation((0, 0, mid)) @ Matrix.Rotation(-math.pi / 2, 4, "Z"), lambda: rigid_panel(part, rng, w, gap / 2, gap / 2 + l))
    for s in (-0.34, 0.34):
        for x, z, slot, side in ((0.0, 0.0, "GlossSilver", 1), (l + gap, outer, "Accent", -1)):
            if z is None:
                continue
            y = s * w + side * 0.0345               # metade do pino em cada folha, lado a lado
            part.tube((x, y - 0.034, z), (x, y + 0.034, z), 0.012, slot, 14, caps=True)
            edge = x + side * (gap / 2 + 0.02)
            part.beam((x, y, z), (edge, y, mid + math.copysign(0.017, z - mid) if abs(z - mid) > 1e-6 else mid), 0.045, slot, height=0.010)
