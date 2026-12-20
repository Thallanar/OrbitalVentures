"""Gera o parque eólico nos três níveis: o centro do parque (SM_WindFarm_N1, _N2 e _N3) e, em cada nível, a turbina em três peças (_Tower,
_Nacelle e _Rotor), e exporta um FBX por peça em Intermediate/Art/.

    blender -b -P Tools/Art/build_wind.py               # só os FBX
    blender -b -P Tools/Art/build_wind.py -- --review   # FBX e Intermediate/Art/Imagens/revisao/base/energia/review_wind*.png (--shots=a,b escolhe as vistas)

As turbinas são montadas pelos sockets: na revisão, o gerador põe as do centro e mais algumas no terreno. Medidas em wind_params.py;
regras em docs/Arte/ContratoDeModelagem.md, seção Parque eólico.
"""

import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artlib  # noqa: E402
import build_hangar as B  # noqa: E402
import build_solar as SO  # noqa: E402
import build_support as SP  # noqa: E402
import build_teststand as T  # noqa: E402
import car  # noqa: E402
import energy_props as E  # noqa: E402
import kestrel9_params as K  # noqa: E402
import pad_props as PP  # noqa: E402
import props as R  # noqa: E402
import wind_params as P  # noqa: E402
from build_mission import seeded, shrub  # noqa: E402
from build_teststand import rail, span  # noqa: E402
from lab_props import solid_lathe  # noqa: E402

OUT = B.OUT
D = P.DECK_Z
TAU = 2 * math.pi
put = R.put
ALONG_X = E.ALONG_X


# --- Pá -------------------------------------------------------------------------------------------------------------------------------

def smooth(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def blade(part, t, hi=False):
    """Uma pá, com o pé em z = hub_r e a ponta em z = radius, no plano do rotor. O vento vem de +X, e a pá anda para −Y quando está no
    alto: o bordo de ataque fica em −Y, e a torção vira esse bordo para o vento perto do pé. O pé é um cilindro que vira perfil."""
    L = t.radius - t.hub_r
    n = 84 if hi else 56
    m = 40 if hi else 26
    peak = 0.22                                 # onde a corda é máxima

    def chord(s):
        if s < peak:
            return 2 * t.root + (t.chord - 2 * t.root) * smooth((s - 0.04) / (peak - 0.04))
        u = (s - peak) / (1 - peak)
        return t.chord * (1 - u) ** 0.92 * 0.80 + t.chord * 0.20 * (1 - u ** 5) ** 0.5 + 0.012 * t.chord

    def twist(s):
        return math.radians(16.0 * (1 - s) ** 2.2 - 0.5)

    def section(s):
        c, a = chord(s), twist(s)
        w = smooth((s - 0.03) / (peak - 0.03))          # 0: cilindro; 1: perfil
        thick = 0.42 - 0.24 * smooth((s - 0.15) / 0.55)
        ring = []
        z = t.hub_r + L * s
        bend = t.prebend * s ** 2 + (z - t.hub_r) * math.tan(math.radians(t.cone))
        ec = Vector((-math.sin(a), math.cos(a), 0))     # para o bordo de fuga
        en = Vector((-math.cos(a), -math.sin(a), 0))    # para as costas, a favor do vento
        for k in range(m + 1):
            g = TAU * k / m                             # começa no bordo de fuga, e volta a ele: a aresta fica viva
            x = (1 + math.cos(g)) / 2
            yt = 5 * thick * (0.2969 * math.sqrt(x) - 0.1260 * x - 0.3516 * x * x + 0.2843 * x ** 3 - 0.1036 * x ** 4)
            camber = 0.045 * 4 * x * (1 - x)
            air = ((x - 0.32) * c, (camber + (yt if g <= math.pi else -yt * 0.82)) * c)
            rod = (t.root * math.cos(g), t.root * math.sin(g))
            u, v = rod[0] + (air[0] - rod[0]) * w, rod[1] + (air[1] - rod[1]) * w
            ring.append(Vector((bend, 0, z)) + ec * u + en * v)
        return ring

    bands = [(0.0, 0.80, "GlossWhite"), (0.80, 0.86, "GlossRed"), (0.86, 0.92, "GlossWhite"), (0.92, 1.0, "GlossRed")]
    if t.level == 1:
        bands = [(0.0, 0.86, "GlossWhite"), (0.86, 1.0, "GlossRed")]
    for s0, s1, slot in bands:
        k = max(3, round(n * (s1 - s0)))
        ss = [s0 + (s1 - s0) * j / k for j in range(k + 1)]
        if s1 == 1.0:
            ss = ss[:-1] + [0.985, 0.995, 0.9995]
        rings = [section(s) for s in sorted(set(ss))]
        n0 = len(part.bm.faces)
        mids = [sum(r[:-1], Vector()) / m for r in rings]
        part.grid(rings, slot)
        E.outward(part, n0, lambda c: min(mids, key=lambda q: (q - c).length))
        if s1 == 1.0:
            part.quad(rings[-1][:-1], slot, normal=(0, 0, 1))
    if t.level == 1:
        return
    for j in range(3):                          # os receptores de raio, perto da ponta
        ring = section(0.965 - 0.17 * j)
        p = ring[round(m * 0.30)]
        nrm = (p - ring[round(m * 0.70)]).normalized()
        part.tube(p - nrm * 0.02, p + nrm * 0.012, 0.05 if t.level == 2 else 0.09, "Metal", 14, caps=True)
    for j in range(16):                         # geradores de vórtice, nas costas, perto do pé
        s = 0.16 + 0.012 * j
        ring = section(s)
        p = ring[round(m * 0.34)]
        nrm = (p - ring[round(m * 0.66)]).normalized()
        h = 0.04 if t.level == 2 else 0.08
        for q in (-1, 1):
            a, b = p + Vector((0, 0, q * h * 1.6)), p + Vector((0, h * 2.6, q * h * 0.6))
            part.quad([a, b, b + nrm * h], "Livery2", normal=(0, 0, q))
            part.quad([a, b, b + nrm * h], "Livery2", normal=(0, 0, -q))
    if hi:                                      # a serrilha do bordo de fuga, que abaixa o ruído
        k = 110
        for j in range(k):
            s0, s1 = 0.62 + 0.34 * j / k, 0.62 + 0.34 * (j + 1) / k
            a, b = section(s0)[0], section(s1)[0]
            aft = Vector((-math.sin(twist(s0)), math.cos(twist(s0)), 0)) * 0.42 * (1 - 0.4 * (j / k))
            tip = (a + b) / 2 + aft
            for way in (1, -1):
                part.quad([a, b, tip], "Dark", normal=(way, 0, 0))


def rotor(part, t):
    """O cubo, o nariz e as três pás. O pivô é o centro do rotor; o eixo de giro é X, e o nariz aponta para +X, para o vento."""
    h = t.hub_r
    if t.level == 1:
        part.transformed(ALONG_X, lambda: part.lathe([(0.21, -0.22), (0.24, -0.14), (0.24, 0.10), (0.19, 0.28), (0.10, 0.40), (0.0, 0.44)], "Livery", 36))
        part.transformed(ALONG_X, lambda: part.lathe([(0.0, -0.22), (0.21, -0.22)], "Dark", 36))
    else:
        nose = [(h * 0.80, -h * 0.95), (h * 1.00, -h * 0.70), (h * 1.05, -h * 0.2), (h * 1.02, h * 0.30), (h * 0.90, h * 0.75), (h * 0.66, h * 1.10), (h * 0.34, h * 1.32), (0.0, h * 1.40)]
        fine = []
        for (a, b), (c, d) in zip(nose, nose[1:]):
            fine += [(a + (c - a) * k / 4, b + (d - b) * k / 4) for k in range(4)]
        fine = [(sum(p[0] for p in w) / len(w), sum(p[1] for p in w) / len(w)) for w in (fine[max(0, i - 2):i + 3] for i in range(len(fine)))]
        part.transformed(ALONG_X, lambda: part.lathe(fine + [(0.0, fine[-1][1] + fine[-1][0] * 0.35)], "GlossWhite", 64))
        part.transformed(ALONG_X, lambda: part.lathe([(0.0, fine[0][1]), (fine[0][0], fine[0][1])], "Dark", 64))
        part.transformed(ALONG_X, lambda: part.lathe([(h * 1.035, h * 0.02), (h * 1.032, h * 0.12)], "Livery", 64)) if t.level == 3 else None
        for k in range(6):                      # as juntas dos gomos do nariz
            a = TAU * (k + 0.5) / 6
            pts = [(z + 0.004, (r + 0.006) * math.cos(a), (r + 0.006) * math.sin(a)) for r, z in fine[1:-3]]
            part.sweep(pts, [0.012] * len(pts), "Livery2", sides=5)
    for k in range(3):
        def one():
            blade(part, t, t.level == 3)
            if t.level > 1:                     # o colar do rolamento da pá e os parafusos
                r = t.root
                solid_lathe(part, [(r * 1.22, h * 0.50), (r * 1.22, h * 1.02), (r * 1.10, h * 1.06), (r * 0.98, h * 1.06)], "GlossWhite", 48)
                solid_lathe(part, [(r * 1.04, h * 1.06), (r * 1.04, h * 1.09), (r * 0.98, h * 1.10)], "Dark", 48)
                for j in range(36):
                    a = TAU * j / 36
                    part.tube((r * 1.14 * math.cos(a), r * 1.14 * math.sin(a), h * 1.04), (r * 1.14 * math.cos(a), r * 1.14 * math.sin(a), h * 1.075), r * 0.022, "Metal", 6, caps=True, smooth=False)
            else:
                part.lathe([(0.15, 0.20), (0.15, 0.36), (0.12, 0.38)], "Metal", 24)
                for j in range(6):
                    a = TAU * j / 6
                    part.tube((0.135 * math.cos(a), 0.135 * math.sin(a), 0.36), (0.135 * math.cos(a), 0.135 * math.sin(a), 0.39), 0.012, "Dark", 6, caps=True)
        part.transformed(Matrix.Rotation(TAU * k / 3, 4, "X"), one)


# --- Nacele ------------------------------------------------------------------------------------------------------------------------------

def nacelle(part, t):
    """A nacele, com o pivô no rolamento do alto da torre e +X para o vento. O rotor fica no socket Rotor."""
    z = t.hub - t.yaw_z                         # o eixo do rotor, acima do pivô
    if t.level == 1:
        part.lathe([(0.20, 0.0), (0.20, 0.10), (0.15, 0.12), (0.14, z - 0.1)], "Metal", 28)
        rings = []
        for x, r in ((0.82, 0.19), (0.76, 0.215), (0.30, 0.24), (-0.45, 0.22), (-0.85, 0.15), (-0.98, 0.06)):
            rings.append([(x, r * math.cos(a), z + r * math.sin(a)) for a in (TAU * k / 32 for k in range(32))])
        E.loft(part, rings, "GlossWhite")
        for k in range(12):                     # as aletas do gerador
            a = TAU * k / 12
            part.beam((0.62, 0.23 * math.cos(a), z + 0.23 * math.sin(a)), (0.0, 0.25 * math.cos(a), z + 0.25 * math.sin(a)), 0.012, "Livery2", height=0.05, up=(0, math.cos(a), math.sin(a)))
        part.tube((-0.9, 0, z), (-3.1, 0, z + 0.10), 0.032, "Metal", 14)
        part.beam((-1.4, 0, z - 0.02), (-2.9, 0, z - 0.28), 0.02, "Metal")
        tail = [(-2.55, z - 0.42), (-3.45, z - 0.62), (-3.62, z + 0.10), (-3.45, z + 0.82), (-2.95, z + 0.55)]
        for s in (-1, 1):                       # o leme, que a vira para o vento
            part.quad([(x, s * 0.012, q) for x, q in tail], "Livery", normal=(0, s, 0))
            part.quad([(-3.30, s * 0.014, z - 0.585), (-3.45, s * 0.014, z - 0.618), (-3.62, s * 0.014, z + 0.10), (-3.45, s * 0.014, z + 0.815), (-3.30, s * 0.014, z + 0.735)], "Accent", normal=(0, s, 0))
        loop = [Vector((x, 0, q)) for x, q in tail]
        part.sweep(loop + loop[:1], [0.016] * 6, "Metal", sides=6)
        return
    if t.level == 2:
        solid_lathe(part, [(t.top * 1.02, 0.0), (t.top * 1.02, 0.12), (t.top * 1.12, 0.14), (t.top * 1.12, 0.30), (0.0, 0.30)], "Metal", 64)
        f = t.overhang - t.hub_r * 0.95 - 0.10
        rings = []
        for x, hy, z0, z1, r in ((f, 1.15, z - 1.15, z + 1.15, 1.14), (f - 0.25, 1.42, z - 1.36, z + 1.42, 1.0), (f - 1.2, 1.70, z - 1.45, z + 1.72, 0.62), (f - 3.0, 1.80, z - 1.46, z + 1.90, 0.45),
                                 (-5.4, 1.80, z - 1.42, z + 1.96, 0.45), (-7.4, 1.72, z - 1.10, z + 1.96, 0.45), (-7.75, 1.52, z - 0.85, z + 1.80, 0.40)):
            rings.append(E.box_ring(x, hy, z0, z1, r, 7))
        E.loft(part, rings, "GlossWhite")
        part.transformed(Matrix.Translation((f - 0.02, 0, z)) @ ALONG_X, lambda: solid_lathe(part, [(0.92, 0.0), (0.92, 0.12), (0.5, 0.12)], "Dark", 48))
        for s in (-1, 1):
            span(part, -6.6, 0.9, s * 1.805 - 0.006, s * 1.805 + 0.006, z + 0.10, z + 0.55, "Livery")
            span(part, -6.6, 0.9, s * 1.805 - 0.006, s * 1.805 + 0.006, z - 0.02, z + 0.04, "Accent")
            for k in range(7):
                part.box((-5.2 + k * 0.30, s * 1.80, z - 0.65), (0.20, 0.05, 0.60), "Dark")
            for x in (-4.0, -1.5):              # as juntas dos painéis
                span(part, x - 0.012, x + 0.012, s * 1.802 - 0.006, s * 1.802 + 0.006, z - 1.0, z + 1.5, "Livery2")
        E.put(part, -7.76, 0, z + 0.45, 180, lambda: E.louver(part, 0.0, -1.0, 1.0, -0.7, 0.7, 10, "Livery2"))
        R.rounded(part, -6.2, 0, 0.35, 1.5, 0.1, z + 1.9, z + 3.0, "GlossWhite", bevel=0.05)        # o radiador no alto, de frente para o vento
        part.transformed(Matrix.Translation((-6.2, 0, z + 1.9)), lambda: E.louver(part, 0.35, -1.35, 1.35, 0.15, 0.98, 9, "Livery2"))
        span(part, -3.6, -2.5, -0.55, 0.55, z + 1.93, z + 2.00, "Livery2")        # a escotilha
        for a, b in (((-5.6, -1.45), (0.6, -1.45)), ((-5.6, 1.45), (0.6, 1.45))):
            rail(part, (*a, z + 1.86), (*b, z + 1.86), "Metal")
        roof = z + 1.95
    else:
        solid_lathe(part, [(t.top * 1.02, 0.0), (t.top * 1.02, 0.20), (t.top * 1.10, 0.24), (t.top * 1.10, 0.60), (0.0, 0.60)], "Metal", 80)
        f = t.overhang - t.hub_r * 0.95 - 0.12
        ring = lambda x, r, dz=0.0: [(x, r * math.cos(a), z + dz + r * math.sin(a)) for a in (TAU * k / 72 for k in range(72))]  # noqa: E731
        E.loft(part, [ring(f, 2.45), ring(f - 0.15, 2.75), ring(f - 0.45, 2.95)], "GlossWhite")
        gen = [(f - 0.45, 3.35), (f - 0.55, 3.45), (f - 2.35, 3.45), (f - 2.45, 3.35)]                # o gerador em anel, do tamanho do cubo
        E.loft(part, [ring(*g) for g in gen], "Livery2")
        for k in range(72):                     # as aletas de resfriamento do anel
            a = TAU * k / 72
            part.beam((f - 0.62, 3.47 * math.cos(a), z + 3.47 * math.sin(a)), (f - 2.28, 3.47 * math.cos(a), z + 3.47 * math.sin(a)), 0.05, "Livery2", height=0.16, up=(0, math.cos(a), math.sin(a)))
        rings = []
        for x, hy, z0, z1, r in ((f - 2.45, 2.75, z - 2.75, z + 2.75, 2.7), (f - 3.3, 2.85, z - 2.70, z + 2.80, 2.2), (f - 5.5, 2.85, z - 2.45, z + 2.80, 1.5), (-4.0, 2.75, z - 2.35, z + 2.80, 1.3),
                                 (-7.6, 2.45, z - 1.70, z + 2.75, 1.2), (-9.4, 2.05, z - 0.95, z + 2.60, 1.1), (-10.2, 1.55, z - 0.35, z + 2.30, 0.9)):
            rings.append(E.box_ring(x, hy, z0, z1, r, 8))
        E.loft(part, rings, "GlossWhite")
        for s in (-1, 1):                       # a faixa da empresa, que sobe para trás
            pts = [(x, hy + 0.012) for x, hy in ((f - 3.3, 2.85), (f - 5.5, 2.85), (-4.0, 2.75), (-7.6, 2.45))]
            for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
                for q0, q1, slot in ((-0.2, 0.55, "Livery"), (-0.42, -0.30, "Accent")):
                    lift = lambda x: 0.08 * max(0.0, (f - 3.3) - x)  # noqa: E731
                    part.quad([(xa, s * ya, z + q0 + lift(xa)), (xb, s * yb, z + q0 + lift(xb)), (xb, s * yb, z + q1 + lift(xb)), (xa, s * ya, z + q1 + lift(xa))], slot, normal=(0, s, 0))
        deck = z + 3.05                         # a plataforma de resgate por helicóptero
        span(part, -10.4, -4.6, -2.9, 2.9, deck - 0.10, deck, "Accent")
        for x in (-9.0, -6.0):
            for y in (-1.6, 1.6):
                part.tube((x, y, z + 2.3), (x, y, deck - 0.08), 0.10, "Metal", 14)
        part.quad([(-10.2, -2.7, deck + 0.004), (-4.8, -2.7, deck + 0.004), (-4.8, 2.7, deck + 0.004), (-10.2, 2.7, deck + 0.004)], "Livery2", normal=(0, 0, 1))
        part.lathe([(1.75, deck + 0.008), (1.50, deck + 0.008)], "SignYellow", 56, offset=(-7.5, 0))
        for a, b in (((-10.35, -2.85), (-4.65, -2.85)), ((-4.65, 2.85), (-10.35, 2.85)), ((-10.35, 2.85), (-10.35, -2.85)), ((-4.65, -2.85), (-4.65, -0.6)), ((-4.65, 0.6), (-4.65, 2.85))):
            rail(part, (*a, deck), (*b, deck), "Accent")
        for k in range(2):                      # os radiadores passivos, atrás
            s = 1 if k else -1
            part.box((-10.55, s * 0.9, z + 1.1), (0.5, 1.5, 1.7), "Dark")
            for j in range(9):
                part.box((-10.82, s * 0.9 - 0.68 + j * 0.17, z + 1.1), (0.10, 0.03, 1.6), "Metal")
        roof = z + 2.80
        rail(part, (-3.9, -1.2, roof), (0.0, -1.2, roof), "Metal")
        rail(part, (-3.9, 1.2, roof), (0.0, 1.2, roof), "Metal")
    x = -7.0 if t.level == 2 else -3.4          # o anemômetro, o cata-vento e as luzes de obstáculo
    base = roof if t.level == 2 else roof - 0.02
    for s in (-1, 1):
        part.tube((x, s * 0.9, base), (x, s * 0.9, base + 1.5), 0.035, "Metal", 10, caps=True)
        PP.lamp(part, x + 0.7, s * 0.9, base + 0.22, 0.20 if t.level == 2 else 0.28)
    for k in range(3):
        a = TAU * k / 3
        c, q = math.cos(a), math.sin(a)
        part.tube((x, 0.9, base + 1.48), (x + 0.16 * c, 0.9 + 0.16 * q, base + 1.48), 0.010, "Dark", 6)
        part.transformed(Matrix.Translation((x + 0.18 * c, 0.9 + 0.18 * q, base + 1.48)) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Rotation(math.radians(90), 4, "X"), lambda: part.lathe([(0.0, -0.05), (0.04, -0.03), (0.055, 0.0)], "Dark", 12))
    part.beam((x - 0.35, -0.9, base + 1.5), (x + 0.25, -0.9, base + 1.5), 0.025, "Dark")
    for s in (-1, 1):
        part.quad([(x - 0.35, -0.9, base + 1.38), (x - 0.12, -0.9, base + 1.5), (x - 0.35, -0.9, base + 1.64)], "Accent", normal=(0, s, 0))


# --- Torre -------------------------------------------------------------------------------------------------------------------------------

def tower(part, t):
    """A torre, do chão ao rolamento, com a própria fundação: serve no centro do parque e em qualquer ponto do terreno."""
    H = t.yaw_z
    if t.level == 1:
        for sx in (-1, 1):
            for sy in (-1, 1):
                part.box((sx * (t.base - 0.05), sy * (t.base - 0.05), (0.35 + t.low) / 2), (0.62, 0.62, 0.35 - t.low), "Concrete")
                part.box((sx * (t.base - 0.05), sy * (t.base - 0.05), 0.365), (0.34, 0.34, 0.03), "Metal")
        SP.lattice(part, (0, 0, 0.36), (0, 0, H - 0.5), 2 * t.base - 0.1, 0.085, 17, w1=2 * t.top)
        solid_lathe(part, [(t.top * 1.5, H - 0.52), (t.top * 1.5, H - 0.46), (0.19, H - 0.44), (0.19, H), (0.0, H)], "Metal", 28)
        n = int((H - 3.0) / 0.35)
        for k in range(n):                      # a escada, por dentro da face +Y
            z = 2.2 + k * 0.35
            y = t.base + (t.top - t.base) * z / H - 0.06
            part.tube((-0.17, y, z), (0.17, y, z), 0.011, "Metal", 6, caps=True)
        for s in (-1, 1):
            part.tube((s * 0.17, t.base + (t.top - t.base) * 2.0 / H - 0.06, 2.0), (s * 0.17, t.top - 0.02, H - 0.8), 0.016, "Metal", 8)
        part.box((0, 0, H - 1.55), (1.15, 1.15, 0.05), "Metal")          # a plataforma de manutenção
        for a, b in (((-0.55, -0.55), (0.55, -0.55)), ((0.55, -0.55), (0.55, 0.55)), ((0.55, 0.55), (-0.55, 0.55)), ((-0.55, 0.55), (-0.55, -0.55))):
            for q in (0.35, 0.70):
                part.beam((*a, H - 1.53 + q), (*b, H - 1.53 + q), 0.03, "Accent")
        R.rounded(part, t.base - 0.05, 0, 0.14, 0.26, 0.02, 1.0, 1.75, "Body", bevel=0.015)
        part.box((t.base + 0.095, 0, 1.55), (0.01, 0.2, 0.1), "ScreenLine")
        part.sweep([(t.base - 0.05, 0.12, 1.0), (t.base - 0.05, 0.12, 0.5), (t.base + 0.2, 0.12, 0.06)], [0.025] * 3, "Dark", sides=8)
        for k in range(11):                     # o cabo que desce pela perna
            z0, z1 = 1.8 + (H - 3.5) * k / 11, 1.8 + (H - 3.5) * (k + 1) / 11
            q = lambda z: t.base + (t.top - t.base) * z / H - 0.10  # noqa: E731
            part.tube((q(z0), -q(z0) + 0.02, z0), (q(z1), -q(z1) + 0.02, z1), 0.018, "Dark", 7)
        E.warning(part, t.base + 0.092, 0.0, 1.22, 0.22)
        return
    big = t.level == 3
    rf = t.base + (1.5 if not big else 2.2)     # a fundação
    solid_lathe(part, [(rf + 0.6, t.low), (rf, 0.18), (rf - 0.12, 0.30), (t.base + 0.55, 0.30), (t.base + 0.55, 0.42), (t.base + 0.05, 0.42)], "Concrete", 80)
    bolts = 72 if not big else 108
    solid_lathe(part, [(t.base + 0.34, 0.42), (t.base + 0.34, 0.52), (t.base, 0.52)], "Metal", 96)
    for k in range(bolts):
        a = TAU * k / bolts
        r = t.base + 0.22
        part.tube((r * math.cos(a), r * math.sin(a), 0.52), (r * math.cos(a), r * math.sin(a), 0.66), 0.032, "Metal", 6, caps=True, smooth=False)
    rad = lambda z: t.base + (t.top - t.base) * (z / H)  # noqa: E731
    secs = 4 if not big else 6
    marks = [0.52 + (H - 0.52) * k / secs for k in range(secs + 1)]
    for k in range(secs):                       # os tramos, com a solda de cada virola e o flange entre eles
        z0, z1 = marks[k], marks[k + 1]
        n = round((z1 - z0) / 2.9)
        for j in range(n):
            a, b = z0 + (z1 - z0) * j / n, z0 + (z1 - z0) * (j + 1) / n
            part.lathe([(rad(a), a), (rad(b), b)], "GlossWhite" if big else "Body", 96, panel=((k * 7 + j * 3) % 5) / 5)
            part.lathe([(rad(b) + 0.004, b - 0.02), (rad(b) + 0.004, b + 0.02)], "Livery2", 96) if j < n - 1 else None
        part.lathe([(rad(z1), z1 - 0.10), (rad(z1) + 0.035, z1 - 0.09), (rad(z1) + 0.035, z1 - 0.01), (rad(z1), z1)], "Metal", 96, smooth=False)
    part.lathe([(t.top, H), (0.0, H)], "Metal", 64)
    b0, b1 = (9.0, 11.5) if not big else (12.0, 17.0)      # as faixas da empresa
    part.lathe([(rad(b0) + 0.008, b0), (rad(b1) + 0.008, b1)], "Livery", 96)
    part.lathe([(rad(b1) + 0.008, b1 + 0.35), (rad(b1) + 0.008, b1 + 0.75)], "Accent", 96)
    if big:                                     # o anel de luz do pé
        part.lathe([(t.base + 0.60, 0.425), (t.base + 0.50, 0.425)], "LightPanel", 96)
    zd = 2.6 if not big else 3.0                # a porta, a escada e o patamar
    part.box((rad(zd) - 0.02, 0, zd + 1.05), (0.16, 1.05, 2.25), "Livery2")
    part.box((rad(zd) + 0.04, 0, zd + 1.02), (0.10, 0.86, 2.02), "Livery")
    part.box((rad(zd) + 0.10, 0.30, zd + 1.0), (0.05, 0.03, 0.2), "Metal")
    part.box((rad(zd) + 0.30, 0, zd + 2.35), (0.75, 1.3, 0.06), "Metal")
    E.warning(part, rad(zd) + 0.095, 0.0, zd + 1.55, 0.26)
    x0, x1 = rad(zd) + 0.02, rad(zd) + 1.5
    span(part, x0, x1, -0.8, 0.8, zd - 0.08, zd, "Metal")
    for y in (-0.75, 0.75):
        for x in (x1 - 0.08,):
            part.tube((x, y, 0.2), (x, y, zd - 0.08), 0.05, "Metal", 12)
    rail(part, (x0 + 0.1, -0.78, zd), (x1, -0.78, zd), "Accent")
    rail(part, (x1, 0.78, zd), (x0 + 0.1, 0.78, zd), "Accent")
    n = round((zd - 0.1) / 0.19)
    run = 0.27
    for k in range(n):                          # os degraus descem para +X
        part.box((x1 + run * (k + 0.5), 0, zd - (k + 1) * (zd - 0.02) / n + 0.02), (run + 0.03, 1.2, 0.035), "Metal")
    for s in (-1, 1):
        part.beam((x1, s * 0.62, zd - 0.1), (x1 + run * n, s * 0.62, 0.02), 0.05, "Metal", height=0.2)
        part.beam((x1, s * 0.62, zd + 1.08), (x1 + run * n, s * 0.62, 1.15), 0.045, "Accent")
        for k in range(0, n + 1, 3):
            q = k / n
            part.tube((x1 + run * n * q, s * 0.62, zd - (zd - 0.02) * q), (x1 + run * n * q, s * 0.62, zd + 1.08 + (1.15 - zd - 1.08) * q), 0.02, "Accent", 8)
    for k in range(4 if not big else 6):        # ventilação e luzes de obstáculo no meio da torre
        a = TAU * (k + 0.5) / (4 if not big else 6)
        zm = H * 0.52
        part.transformed(Matrix.Rotation(a, 4, "Z"), lambda: (part.box((rad(zm) + 0.14, 0, zm - 0.10), (0.32, 0.22, 0.05), "Metal"), PP.lamp(part, rad(zm) + 0.20, 0, zm, 0.13)))
    E.put(part, 0, 0, 0, 180, lambda: E.louver(part, rad(2.0) + 0.02, -0.5, 0.5, 1.4, 2.5, 10, "Livery2"))


# --- Conferências ---------------------------------------------------------------------------------------------------------------------------

def check_turbine(t, parts):
    """O rotor, em qualquer giro, passa pela torre com folga; a nacele não encosta nas pás; e as medidas batem com wind_params."""
    tw, nc, rt = parts
    gap, where = 99.0, 0.0
    for v in rt.bm.verts:
        r = math.hypot(v.co.y, v.co.z)
        z = t.hub - r                           # a altura em que o ponto passa na frente da torre
        if z < t.yaw_z - 0.3:
            free = t.overhang + v.co.x - t.tower_radius(z)
            if free < gap:
                gap, where = free, z
    reach = max(math.hypot(v.co.y, v.co.z) for v in rt.bm.verts)
    front = min(v.co.x for v in rt.bm.verts if math.hypot(v.co.y, v.co.z) > t.hub_r * 1.2)
    ahead = max((v.co.x for v in nc.bm.verts), default=0.0)
    print(f"{t.rotor}: raio {reach:.2f} m, passa a {gap:.2f} m da torre na altura {where:.1f} m; a nacele acaba {t.overhang + front - ahead:.2f} m atrás das pás")
    if abs(reach - t.radius) > 0.02 * t.radius or gap < (0.35 if t.level == 1 else 1.2) or t.overhang + front - ahead < 0.02:
        raise SystemExit(f"{t.rotor}: medidas ou folga fora do lugar")
    # o que desce abaixo do rolamento (o anel do gerador) fica fora da torre, para a nacele poder dar a volta inteira
    side = min((math.hypot(v.co.x, v.co.y) - t.tower_radius(t.yaw_z + v.co.z) for v in nc.bm.verts if v.co.z < -0.01), default=9.0)
    low = min(v.co.z for v in nc.bm.verts)
    print(f"{t.nacelle}: desce a {low:.2f} m do rolamento" + (f", a {side:.2f} m da torre" if low < -0.01 else ""))
    if side < 0.2 or abs(min((v.co.z for v in nc.bm.verts if math.hypot(v.co.x, v.co.y) < t.top * 1.1), default=9.0)) > 0.01 or abs(max(v.co.z for v in tw.bm.verts) - t.yaw_z) > 0.01:
        raise SystemExit(f"{t.nacelle}: não assenta no alto da torre ({low:.3f})")


def build_turbine(level):
    t = P.TURBINES[level]
    parts = [artlib.Part(n) for n in (t.tower, t.nacelle, t.rotor)]
    for p, make in zip(parts, (tower, nacelle, rotor)):
        make(p, t)
    check_turbine(t, parts)
    m = K.FBX_MIRROR_Y
    objs = [p.build(mirror_y=m) for p in parts]
    artlib.socket(objs[0], "Nacelle", (0.0, 0.0, t.yaw_z), m)
    artlib.socket(objs[1], "Rotor", (t.overhang, 0.0, t.hub - t.yaw_z), m)
    return objs


# --- O centro do parque --------------------------------------------------------------------------------------------------------------------------

def first_generation(part):
    rng = seeded("eolica-n1")
    f = P.footprint(1)
    feet = P.SPOTS[1]
    E.grass_bed(part, f[0] + 1, 1.5, f[2] + 1, f[3] - 1, rng, 8.0, skip=lambda x, y: any(abs(x - a) < 2.0 and abs(y - b) < 2.0 for a, b in feet))
    for x, y in feet:
        part.box((x, y, D + 0.005), (4.4, 4.4, 0.02), "Concrete")
        E.trench(part, [(x + 2.2, y), (2.2, y)], 0.4)
    E.trench(part, [(2.2, -27.0), (2.2, 27.0)], 0.4)
    c = P.solid("Conteiner")
    E.trench(part, [(2.2, -4.7), (9.0, -4.7)], 0.4)
    put(part, 12.0, (c[2] + c[3]) / 2, D, 0, lambda: E.field_container(part, rng, ("wind", "park"), "ENERGIA EÓLICA"))
    q = P.solid("Transformador1")
    put(part, (q[0] + q[1]) / 2, (q[2] + q[3]) / 2, D, 0, lambda: E.unit_transformer(part))
    a = P.solid("Pecas1")                       # uma pá de reserva nos cavaletes e o motor do guincho
    t = P.TURBINES[1]
    part.transformed(Matrix.Translation((5.2, 11.2 - t.hub_r, D + 0.95)) @ Matrix.Rotation(math.radians(-90), 4, "X") @ Matrix.Rotation(math.radians(90), 4, "Z"), lambda: blade(part, t))
    for y in (12.0, 15.0):
        for s in (-1, 1):
            part.beam((5.2 + s * 0.45, y, D), (5.2 - s * 0.05, y, D + 0.82), 0.07, "Wood")
        part.box((5.2, y, D + 0.83), (0.7, 0.12, 0.05), "Wood")
    E.spare_crates(part, rng, 8.6, a[1], 11.0, a[3])
    v = P.solid("Vaga")
    SP.asphalt(part, v[0] - 1.0, 26.0, v[2] - 1, v[3] + 1)
    for y in (v[2], 0.0, v[3]):
        SP.paint(part, v[0], v[1] - 1.0, y - 0.05, y + 0.05)
    put(part, 19.0, -3.0, D + 0.01, 0, lambda: car.car(part, "suv", "Livery"))
    put(part, 18.2, 3.0, D + 0.01, 0, lambda: car.van(part))
    put(part, 15.0, -26.0, D, 0, lambda: E.met_station(part, 9.0))
    for x, y in ((24.5, -18.0), (24.5, 18.0)):
        put(part, x, y, D, 0, lambda: R.lamp_post(part, 5.5))
    e = (f[0] + 0.3, f[1] - 0.3, f[2] + 0.3, f[3] - 0.3)
    for p, q in (((e[0], e[2]), (e[1], e[2])), ((e[1], e[3]), (e[0], e[3])), ((e[0], e[3]), (e[0], e[2])), ((e[1], e[2]), (e[1], -7.2)), ((e[1], 7.2), (e[1], e[3]))):
        SP.fence(part, p, q, 2.0)


def laid_blade(part, t, x, y, z, hi):
    """Pá de reserva deitada ao longo de Y, sobre berços, com o pé em −Y."""
    L = t.radius - t.hub_r
    part.transformed(Matrix.Translation((x, y - L / 2 - t.hub_r, z)) @ Matrix.Rotation(math.radians(-90), 4, "X") @ Matrix.Rotation(math.radians(90), 4, "Z"), lambda: (
        blade(part, t, hi), solid_lathe(part, [(t.root * 0.86, t.hub_r - 0.02), (t.root * 1.0, t.hub_r - 0.02), (t.root * 1.0, t.hub_r + 0.25)], "Metal", 48),
        part.lathe([(0.0, t.hub_r + 0.10), (t.root * 0.86, t.hub_r + 0.10)], "Dark", 48)))
    return L


def second_generation(part):
    rng = seeded("eolica-n2")
    t = P.TURBINES[2]
    f = P.footprint(2)
    E.gravel(part, f[0] + 1, 6.0, f[2] + 1, f[3] - 1, rng, stones=0.7)
    part.lathe([(9.8, D + 0.02), (0.0, D + 0.02)], "Concrete", 80, offset=P.SPOTS[2][0])
    b = P.solid("Pa2")                          # a pá de reserva, com as marcas de quem a mede
    L = laid_blade(part, t, (b[0] + b[1]) / 2, 0.0, D + 2.35, False)
    xb = (b[0] + b[1]) / 2
    for y, w in ((-L / 2 + 1.2, 2.6), (L / 2 - 13.0, 1.8)):
        for s in (-1, 1):
            part.beam((xb + s * w * 0.7, y - 0.5, D), (xb + s * w * 0.45, y - 0.5, D + 1.6), 0.16, "Accent")
            part.beam((xb + s * w * 0.7, y + 0.5, D), (xb + s * w * 0.45, y + 0.5, D + 1.6), 0.16, "Accent")
            part.beam((xb + s * w * 0.7, y - 0.6, D + 0.08), (xb + s * w * 0.7, y + 0.6, D + 0.08), 0.16, "Accent")
        for dy in (-0.5, 0.5):
            part.beam((xb - w * 0.7, y + dy, D + 0.25), (xb + w * 0.7, y + dy, D + 0.25), 0.12, "Accent")
        part.box((xb, y, D + 1.50), (w * 1.1, 1.1, 0.16), "Dark")
    for k in range(9):
        SP.paint(part, b[0], b[1], -20.0 + k * 5 - 0.06, -20.0 + k * 5 + 0.06, "Accent")
    SP.asphalt(part, 18.0, 26.5, -41.0, 41.0)
    SP.asphalt(part, 47.8, 57.6, -41.0, 41.0)
    SP.asphalt(part, 26.5, 47.8, -20.8, -13.2)
    E.trench(part, [(-4.0, -12.0), (27.0, -12.0)], 0.5)
    E.trench(part, [(27.0, -23.0), (27.0, 18.0)], 0.5)
    E.control_house(part, rng, P.solid("Controle2"), "PARQUE EÓLICO", ("park", "wind", "flow"))
    E.substation_yard(part, P.solid("Trafo2"))
    o = P.solid("Oficina2")                     # conversores e a oficina de peças a céu aberto
    for k in range(2):
        put(part, o[0] + 2.4, o[2] + 3.0 + k * 6.0, D, 0, lambda: E.inverter(part, 3.8))
    put(part, o[0] + 10.5, o[2] + 4.0, D, 0, lambda: gearbox(part))
    put(part, o[0] + 10.5, o[2] + 10.5, D, 180, lambda: gearbox(part))
    E.spare_crates(part, rng, o[0] + 14.8, o[1], o[2] + 1.0, o[3])
    for k in range(3):
        put(part, 35.6 + k * 3.4, -14.6, D + 0.01, -90, lambda: car.car(part, ("suv", "hatch", "suv")[k], ("Livery", "GlossSilver", "GlossWhite")[k]))
    for k in range(5):
        SP.paint(part, 33.8 + k * 3.4, 33.9 + k * 3.4, -19.5, -14.2)
    for x, y, top in P.masts(2):
        T.mast(part, x, y, top, False)
    for x, y in ((27.3, -21.8), (27.3, 13.0), (47.0, 14.0), (47.0, -22.0), (8.0, -38.0), (8.0, 38.0)):
        put(part, x, y, D, 0, lambda: R.lamp_post(part, 6.5))
    SO.fenced(part, P, 2, 6.0)


def gearbox(part):
    """Uma caixa multiplicadora e o gerador, de reserva, num estrado: o miolo da nacele, à vista."""
    for y in (-0.8, 0.8):
        part.beam((-2.6, y, 0.16), (2.6, y, 0.16), 0.22, "Accent", height=0.30)
    for x in (-2.2, 0.0, 2.2):
        part.beam((x, -0.9, 0.16), (x, 0.9, 0.16), 0.18, "Accent", height=0.24)
    z = 1.35
    m = Matrix.Translation((0, 0, z)) @ ALONG_X
    part.transformed(m, lambda: solid_lathe(part, [(0.0, 2.45), (0.36, 2.45), (0.36, 1.55), (0.62, 1.50), (0.95, 1.42), (1.0, 1.30), (1.0, 0.70), (0.90, 0.66), (0.90, 0.20), (0.70, 0.12), (0.70, -0.30), (0.0, -0.30)][::-1], "Livery2", 56))
    for k in range(24):
        a = TAU * k / 24
        part.tube((1.28, 0.93 * math.cos(a), z + 0.93 * math.sin(a)), (1.48, 0.93 * math.cos(a), z + 0.93 * math.sin(a)), 0.03, "Metal", 6, caps=True, smooth=False)
    for s in (-1, 1):
        part.box((0.95, s * 1.05, z - 0.25), (0.5, 0.30, 0.35), "Livery2")
        part.box((0.95, s * 0.98, 0.65), (0.4, 0.24, 1.0), "Dark")
    part.transformed(Matrix.Translation((-0.62, 0.22, z)) @ ALONG_X, lambda: (part.tube((0, 0, 0), (0, 0, 0.35), 0.10, "Metal", 20, caps=True), solid_lathe(part, [(0.24, 0.10), (0.24, 0.20), (0.0, 0.20)], "Accent", 32)))
    R.rounded(part, -1.65, 0.22, 0.95, 0.62, 0.10, z - 0.70, z + 0.62, "Livery", bevel=0.06)
    for k in range(12):
        part.box((-1.65 + (k - 5.5) * 0.14, 0.22, z + 0.02), (0.03, 1.34, 1.1), "Livery")
    part.box((-1.65, 0.22, z + 0.72), (0.9, 0.5, 0.25), "Body")
    for x in (-2.2, -1.1):
        part.box((x, 0.22, 0.48), (0.2, 1.0, 0.36), "Dark")


def third_generation(part):
    rng = seeded("eolica-n3")
    t = P.TURBINES[3]
    f = P.footprint(3)
    sx, sy = P.SPOTS[3][0]
    R.lawn(part, f[0] + 1, 8.0, f[2] + 1, f[3] - 1, D - 0.07, rng, density=5.0, curb=False, hole=lambda x, y: math.hypot(x - sx, y - sy) < 14.0)
    part.lathe([(14.6, D + 0.02), (13.9, D + 0.02)], "Livery", 128, offset=(sx, sy))
    part.lathe([(13.9, D + 0.02), (0.0, D + 0.02)], "Concrete", 128, offset=(sx, sy))
    for k in range(24):                         # as luzes do pátio da torre
        a = TAU * k / 24
        part.lathe([(0.16, D + 0.02), (0.16, D + 0.06), (0.0, D + 0.065)], "LightPanel", 20, offset=(sx + 12.6 * math.cos(a), sy + 12.6 * math.sin(a)))
    b = P.solid("Pa3")                          # a pá de 77 m, exposta: é mais comprida que um Kestrel 9
    xb = (b[0] + b[1]) / 2
    L = laid_blade(part, t, xb, 0.0, D + 3.9, True)
    for y, w, h in ((-L / 2 + 2.2, 3.6, 2.15), (-L / 2 + 20.0, 3.2, 2.70), (L / 2 - 22.0, 2.4, 3.2)):
        n = 14                                  # cada berço é um arco branco
        rows = [[(xb + w * math.cos(math.pi * k / n), y + s * 0.45, D + h * math.sin(math.pi * k / n)) for s in (-1, 1)] for k in range(n + 1)]
        part.grid(rows, "GlossWhite")
        part.grid([[(xb + (w - 0.28) * math.cos(math.pi * k / n), y + s * 0.45, D + (h - 0.26) * math.sin(math.pi * k / n)) for s in (1, -1)] for k in range(n + 1)], "GlossWhite")
        for s in (-1, 1):
            for k in range(n):
                a0, a1 = math.pi * k / n, math.pi * (k + 1) / n
                part.quad([(xb + w * math.cos(a0), y + s * 0.45, D + h * math.sin(a0)), (xb + w * math.cos(a1), y + s * 0.45, D + h * math.sin(a1)), (xb + (w - 0.28) * math.cos(a1), y + s * 0.45, D + (h - 0.26) * math.sin(a1)), (xb + (w - 0.28) * math.cos(a0), y + s * 0.45, D + (h - 0.26) * math.sin(a0))], "GlossWhite", normal=(0, s, 0))
        part.box((xb, y, D + h + 0.05), (1.7, 0.9, 0.22), "Dark")
    SP.asphalt(part, 22.8, 26.0, -57.0, 57.0)
    SP.asphalt(part, 62.5, 85.6, -8.0, 8.0)
    SP.asphalt(part, 26.0, 66.0, -20.5, -15.5)  # a rua que liga a entrada às vias de serviço
    SP.asphalt(part, 62.5, 66.0, -15.5, -8.0)
    for y in (-3.0, 3.0):
        E.trench(part, [(-4.0, y), (11.6, y)], 0.6)
    E.trench(part, [(29.0, -35.0), (29.0, 22.0)], 0.6)
    q = P.solid("Baterias3")
    E.gravel(part, *q, rng, stones=0.7)
    for i in range(3):
        for j in range(5):
            put(part, q[0] + 5.2 + i * 9.8, q[2] + 4.0 + j * 6.4, D, 0, lambda: E.battery(part, True, 7.2))
    for j in range(4):
        E.trench(part, [(q[0] + 1.0, q[2] + 7.2 + j * 6.4), (q[1] - 1.0, q[2] + 7.2 + j * 6.4)], 0.4)
    E.substation_yard(part, P.solid("Trafo3"), 1)
    for k in range(3):
        put(part, 38.0 + k * 6.5, -27.0, D, 0, lambda: E.inverter(part, 4.6, "GlossWhite"))
    E.pavilion(part, rng, P.solid("Pavilhao3"), "PARQUE EÓLICO", "garden", ("park", "wind", "flow", "day"))
    m = P.solid("Monumento3")                   # o rotor de uma turbina do nível 1, aposentado, num marco
    R.lawn(part, *m, D, rng, density=14.0, hole=lambda x, y: math.hypot(x - 74.0, y + 38.0) < 2.8)
    solid_lathe(part, [(3.2, D), (3.2, D + 0.35), (2.5, D + 0.35), (2.5, D + 0.70), (0.0, D + 0.70)], "Concrete", 64, (74.0, -38.0))
    part.lathe([(2.95, D + 0.355), (2.75, D + 0.355)], "LightPanel", 64, offset=(74.0, -38.0))
    old = P.TURBINES[1]
    z = D + 6.9
    part.lathe([(0.55, D + 0.7), (0.30, D + 2.2), (0.20, z - 0.45)], "GlossWhite", 40, offset=(74.0, -38.0))
    put(part, 74.0, -38.0, z - (old.hub - old.yaw_z), 0, lambda: nacelle(part, old))
    part.transformed(Matrix.Translation((74.0 + old.overhang, -38.0, z)) @ Matrix.Rotation(math.radians(20), 4, "X"), lambda: rotor(part, old))
    g = P.solid("Jardim3")
    R.lawn(part, *g, D, rng, density=14.0, hole=lambda x, y: abs(y - 39.0) < 1.4)
    for x, y in ((69.5, 26.0), (80.0, 25.5), (74.5, 31.5), (69.5, 46.0), (80.5, 47.0), (75.0, 53.0)):
        put(part, x, y, D, rng.uniform(0, 360), lambda: R.tree(part, rng, rng.uniform(5.0, 6.8), rng.uniform(2.0, 2.7)))
    for x in (69.0, 74.0, 79.0):
        put(part, x, 37.2, D, 90, lambda: R.bench(part))
    for k in range(6):                          # vagas com carregadores
        SP.paint(part, 66.0 + k * 2.6, 66.08 + k * 2.6, 9.0, 14.0)
        if k < 5:
            R.rounded(part, 67.3 + k * 2.6, 14.6, 0.16, 0.22, 0.04, D, D + 1.5, "GlossWhite", bevel=0.03)
            part.box((67.3 + k * 2.6, 14.37, D + 1.2), (0.2, 0.01, 0.16), "ScreenLine")
    for k, (kind, slot) in ((1, ("hatch", "GlossBlue")), (2, ("suv", "GlossWhite")), (4, ("hatch", "Livery"))):
        put(part, 67.3 + k * 2.6, 9.4, D + 0.01, 90, lambda: car.car(part, kind, slot))
    for k in range(3):
        put(part, 69.5, -11.0 - k * 2.8, D, 0, lambda: R.flag(part, 9.0, ("Livery", "Accent", "Livery2")[k], phase=k * 0.8))
    for x, y, top in P.masts(3):
        T.mast(part, x, y, top, False)
    for x, y in ((27.2, -14.0), (27.2, 16.0), (64.0, -22.5), (64.0, 18.0), (82.0, -12.0), (82.0, 18.0), (9.5, -50.0), (9.5, 50.0)):
        put(part, x, y, D, 0, lambda: R.lamp_post(part, 7.0))
    SO.fenced(part, P, 3, 9.0)


BUILD = {1: first_generation, 2: second_generation, 3: third_generation}


def build_level(level):
    part = artlib.Part(P.asset(level))
    B.slab(part, P.footprint(level), f"eolica{level}")
    BUILD[level](part)
    if level == 1:
        for x, y, top in P.masts(1):
            T.mast(part, x, y, top, False)
    SO.check_views(part, P, level)
    m = K.FBX_MIRROR_Y
    obj = part.build(mirror_y=m)
    for bay in P.bays(level):
        artlib.socket(obj, f"{P.SOCKET_PREFIX}{bay.name}", (bay.x_engines, bay.y, bay.rocket.axis_z), m)
    for name, (loc, _) in P.logo_sockets(level).items():
        artlib.socket(obj, name, loc, m)
    return obj


# --- Revisão -----------------------------------------------------------------------------------------------------------------------------------

# Outras turbinas no terreno, só nas imagens: x, y e o giro da nacele
FIELD = {1: (), 2: ((-60.0, -260.0), (-40.0, 270.0), (-620.0, -130.0), (-640.0, 170.0)), 3: ((-80.0, -520.0), (-40.0, 540.0), (-1150.0, -260.0), (-1180.0, 300.0))}


def place(turbines):
    flip = -1 if K.FBX_MIRROR_Y else 1
    out = {n: [] for n in P.LEVELS}
    for level in P.LEVELS:
        t = P.TURBINES[level]
        if level not in turbines:
            continue
        tw, nc, rt = turbines[level]
        for k, (x, y, z) in enumerate([(x, y, D) for x, y in P.SPOTS[level]] + [(x, y, 0.0) for x, y in FIELD[level]]):
            yaw = Matrix.Rotation(math.radians(-flip * 12), 4, "Z")
            base = Matrix.Translation((x, flip * y, z))
            head = base @ Matrix.Translation((0, 0, t.yaw_z)) @ yaw
            hub = head @ Matrix.Translation((t.overhang, 0, t.hub - t.yaw_z)) @ Matrix.Rotation(math.radians(flip * (25 + 41 * k)), 4, "X")
            for src, m in ((tw, base), (nc, head), (rt, hub)):
                o = bpy.data.objects.new(f"Posto_{src.name}_{k}", src.data)
                o.matrix_world = m
                bpy.context.scene.collection.objects.link(o)
                o.hide_render = True
                out[level].append(o)
    return out


SHOTS = {
    1: [("N1", (62.0, -58.0, 22.0), (-6.0, 0.0, 9.0), 28), ("N1_turbina", (4.0, -11.0, 20.0), (-13.4, 0.0, 23.6), 38, 0.1), ("N1_conteiner", (18.0, -7.4, 2.3), (9.6, -4.2, 1.5), 20, 0.5),
        ("N1_pe", (-5.5, -3.8, 2.6), (-14.0, 0.0, 2.6), 26, 0.1)],
    2: [("N2", (150.0, -150.0, 46.0), (-10.0, 0.0, 40.0), 26), ("N2_centro", (84.0, -58.0, 34.0), (10.0, 0.0, 2.0), 28), ("N2_nacele", (16.0, -20.0, 88.0), (-13.0, 0.0, 78.5), 36, 0.0),
        ("N2_pe", (2.5, -9.0, 3.4), (-13.0, 0.0, 4.0), 24, 0.1), ("N2_pa", (24.0, -27.0, 5.5), (13.5, -6.0, 2.0), 26, 0.1), ("N2_controle", (51.0, -5.5, 2.8), (38.0, 1.0, 2.2), 20, 0.7),
        ("N2_oficina", (47.5, 17.0, 3.4), (36.0, 25.5, 1.3), 26, 0.1)],
    3: [("N3", (235.0, -205.0, 34.0), (0.0, 0.0, 84.0), 23), ("N3_centro", (126.0, -92.0, 52.0), (12.0, 0.0, 2.0), 28), ("N3_nacele", (26.0, -40.0, 136.0), (-17.0, 0.0, 119.0), 34, 0.0), ("N3_heliponto", (-46.0, 20.0, 134.0), (-22.0, 0.0, 120.0), 34, 0.0),
        ("N3_pe", (12.0, -22.0, 6.0), (-15.0, 0.0, 7.0), 22, 0.1), ("N3_pa", (25.0, -52.0, 8.0), (16.0, -8.0, 3.0), 26, 0.1), ("N3_pavilhao", (78.0, -6.0, 3.8), (48.0, 1.0, 3.6), 24, 0.2),
        ("N3_sala", (59.2, -2.5, 3.2), (38.0, 0.8, 2.0), 18, 0.8), ("N3_monumento", (90.0, -50.0, 5.0), (74.0, -38.0, 5.2), 28, 0.0), ("N3_cima", (20.0, 0.0, 175.0), (20.0, 0.1, 0.0), 36)],
}


def review(objs, turbines):
    posted = place(turbines)
    for trio in turbines.values():
        for o in trio:
            o.hide_render = True
    shoot = B.review_scene(objs, sun_yaw=60.0)
    only = next((v.split("=")[1].split(",") for v in sys.argv if v.startswith("--shots=")), [])
    for o in objs:
        level = next(n for n in P.LEVELS if o.name == P.asset(n))
        for q in [o] + posted[level]:
            q.hide_render = False
        for name, *view in SHOTS[level]:
            if not only or name in only:
                if name == "N3_cima":           # de cima, o rotor taparia o pátio
                    for q in posted[level]:
                        q.hide_render = True
                shoot(OUT / f"review_wind_{name}.png", *view)
        for q in [o] + posted[level]:
            q.hide_render = True


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    artlib.reset_scene()
    OUT.mkdir(parents=True, exist_ok=True)
    only = next((a.split("=")[1].split(",") for a in args if a.startswith("--nivel=")), None)
    levels = [n for n in P.LEVELS if not only or str(n) in only]
    turbines = {n: [SO.finish(o, args) for o in build_turbine(n)] for n in levels}
    built = [SO.finish(build_level(n), args) for n in levels]
    if "--review" in args:
        review(built, turbines)


if __name__ == "__main__":
    main()
