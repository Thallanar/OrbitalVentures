"""Estudo das naves, para aprovar o visual antes de modelar as peças. Não exporta nada: só renderiza
Intermediate/Art/Imagens/conceitos/naves/conceito_naves_<conjunto>.png (em cor), conceito_naves_<conjunto>_silhueta.png e um close de cada nave, conceito_nave_<nome>.png. As peças
detalhadas vêm do ship_props.py, que também serve aos modelos.

    blender -b -P Tools/Art/build_ship_concepts.py                  # os três conjuntos
    blender -b -P Tools/Art/build_ship_concepts.py -- --conjunto=lua

Medidas aproximadas, em metros, com z = 0 no chão ou na base. As definitivas vêm com as peças.
"""

import math
import sys
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import albatroz_params as AB  # noqa: E402
import artlib  # noqa: E402
import build_albatroz as AL  # noqa: E402
import build_hangar as B  # noqa: E402
import build_support as SP  # noqa: E402
import encaixe  # noqa: E402
import guara_params as GU  # noqa: E402
import kestrel9_params as K  # noqa: E402
import build_rocket_parts as G  # noqa: E402
import ship_props as X  # noqa: E402
from lab_props import solid_lathe  # noqa: E402

TAU = 2 * math.pi
polar = X.polar


# --- Formas --------------------------------------------------------------------------------------------------------------------------------

def shape(profile):
    """Interpola o perfil [(z, r)] com uma curva suave."""
    def r(z):
        for k, ((z0, r0), (z1, r1)) in enumerate(zip(profile, profile[1:])):
            if z <= z1:
                m0 = (profile[k + 1][1] - profile[k - 1][1]) / (profile[k + 1][0] - profile[k - 1][0]) if k else (r1 - r0) / (z1 - z0)
                m1 = (profile[k + 2][1] - r0) / (profile[k + 2][0] - z0) if k + 2 < len(profile) else (r1 - r0) / (z1 - z0)
                h, t = z1 - z0, (z - z0) / (z1 - z0)
                return (2 * t ** 3 - 3 * t * t + 1) * r0 + (t ** 3 - 2 * t * t + t) * h * m0 + (3 * t * t - 2 * t ** 3) * r1 + (t ** 3 - t * t) * h * m1
        return profile[-1][1]
    return r


# --- As naves ------------------------------------------------------------------------------------------------------------------------------

def carapace(p, r, z0, rng):
    """A carapaça do Tatu: cinco cintas de placas curvas, a partir da altura `z0`. `r(z)`: o raio do casco, contado dali."""
    rc = lambda z: r(z - z0)  # noqa: E731
    p.lathe([(rc(z0 + 1.36 * k / 20), z0 + 1.36 * k / 20) for k in range(21)], "Dark", 128)
    n, m = 5, 30                                # as cintas: cada placa é curva, com a borda de baixo por cima da seguinte
    for k in range(n):
        a, b = 0.03 + 1.32 * k / n, 0.03 + 1.32 * (k + 1) / n
        for j in range(m):
            t0, t1 = TAU * (j + 0.5 * (k % 2) + 0.03) / m, TAU * (j + 0.5 * (k % 2) + 0.97) / m
            lift = lambda f: 0.035 + 0.045 * (1 - f)  # noqa: E731
            zz = [a + (b - a) * 0.985 * f / 4 for f in range(5)]
            g = [[polar(r(z) + lift(f / 4), t0 + (t1 - t0) * q / 3, z0 + z) for q in range(4)] for f, z in enumerate(zz)]
            slot = "GlossBlack" if k % 2 else "Foam"
            tone = rng.random()
            p.grid(g, slot, [[(tone, 0.0)] * 4] * 5)
            low = [(polar(r(a) + 0.002, t0 + (t1 - t0) * q / 3, z0 + a), g[0][q]) for q in range(4)]
            for (u0, u1), (v0, v1) in zip(low, low[1:]):
                p.quad([u0, v0, v1, u1], "Dark", normal=(0, 0, -1))
            for e in (0, 3):
                for f in range(4):
                    q = t0 if e == 0 else t1
                    p.quad([g[f][e], g[f + 1][e], polar(r(zz[f + 1]), q, z0 + zz[f + 1]), polar(r(zz[f]), q, z0 + zz[f])], "Dark", normal=(math.sin(q) * (1 if e == 0 else -1), -math.cos(q) * (1 if e == 0 else -1), 0))
            c = (t0 + t1) / 2
            p.tube(polar(r(zz[3]) + lift(0.75), c, z0 + zz[3]), polar(r(zz[3]) + lift(0.75) + 0.008, c, z0 + zz[3]), 0.016, "Metal", 10, caps=True)


def tatu(p):
    """Cápsula pequena, para dois: um ovo com a carapaça em cintas sobrepostas, como a do tatu-bola."""
    rng = B.seeded("tatu")
    z0 = 2.35
    rs = lambda z: 1.28  # noqa: E731
    X.skin(p, rs, 0.85, 1.95, "GlossWhite", rng, 0.55, [(1.25, 1.62, "Livery")])
    X.blanket(p, rs, 0.42, 0.85, rng, "Foil", 14, 1)
    p.lathe([(1.12, 0.30), (1.28, 0.42)], "Metal", 96)
    p.lathe([(0.0, 0.34), (1.12, 0.30)], "Dark", 72)
    for k in range(12):
        t = TAU * (k + 0.5) / 12
        p.beam(polar(0.25, t, 0.315), polar(1.08, t, 0.295), 0.04, "Foil", height=0.02)
    for z, n in ((0.85, 0), (1.95, 48)):
        X.ring(p, rs, z, 0.06, 0.025, "Metal", 96, n)
    p.lathe([(1.28, 1.98), (1.28, 2.12), (1.36, 2.30)], "GlossBlack", 96)
    for k in range(24):                         # as travas entre a cápsula e o serviço
        t = TAU * k / 24
        p.beam(polar(1.285, t, 1.99), polar(1.35, t, 2.27), 0.05, "Metal", height=0.035, up=(math.cos(t), math.sin(t), 0))
    for k in range(4):
        t = TAU * k / 4
        X.engine(p, 0.36, 0.52, (0.62 * math.cos(t), 0.62 * math.sin(t), 0.42))
        X.rcs(p, rs, t + TAU / 8, 1.78, 0.75)
    for s in (-1, 1):
        X.radiator(p, rs, math.pi + s * 0.75 - 0.32, math.pi + s * 0.75 + 0.32, 0.98, 1.86, 7)
    r = shape([(0.0, 1.36), (0.35, 1.50), (0.9, 1.50), (1.5, 1.28), (2.1, 0.86), (2.45, 0.66)])
    rc = lambda z: r(z - z0)  # noqa: E731
    carapace(p, r, z0, rng)
    X.skin(p, rc, z0 + 1.35, z0 + 2.40, "GlossWhite", rng, 0.36, [(z0 + 2.22, z0 + 2.40, "GlossBlack")], vertical=9)
    X.ring(p, rc, z0 + 1.37, 0.05, 0.05, "Metal", 96, 36)
    for a in (-0.42, 0.42):                     # os dois olhos
        X.window(p, rc, a, z0 + 1.76, 0.20, "GlossBlack")
    X.hatch(p, rc, 1.45, z0 + 1.75, 0.50, 0.52)
    for a in (2.5, -1.45, -2.4):                # as tampas dos paraquedas
        X.on(p, rc, a, z0 + 1.85, lambda: (p.box((0.01, 0, 0), (0.03, 0.46, 0.44), "Livery"), p.box((0.028, 0, 0), (0.012, 0.38, 0.36), "GlossWhite"), [p.tube((0.02, y, z), (0.035, y, z), 0.014, "Dark", 6, caps=True) for y in (-0.205, 0.205) for z in (-0.19, 0.19)]))
    for a in (0.95, 1.95):
        X.handrail(p, [polar(rc(z0 + z), a, z0 + z) for z in (1.48, 1.80, 2.12)], X.radial)
    solid_lathe(p, [(0.66, z0 + 2.40), (0.72, z0 + 2.40), (0.72, z0 + 2.45), (0.0, z0 + 2.45)], "Metal", 64)
    X.dock(p, z0 + 2.45)
    for s in (-1, 1):
        X.folding_wing(p, X.wing_matrix((0, s * 1.27, 1.35), s), rng, 1.10, 0.98, 3, 0.34)
        X.dish(p, Matrix.Translation((-0.75, s * 1.35, 2.16)) @ Matrix.Rotation(math.radians(-s * 35), 4, "X"), 0.18, 0.16)


JABUTI_SM, JABUTI_BELL = 2.75, 1.35
JABUTI = [(0.0, 2.10), (0.30, 2.16), (0.9, 1.94), (1.7, 1.56), (2.5, 1.10), (2.95, 0.63)]


def scute(p, rf, a, z, w, h, rng):
    """Uma escama do casco: um hexágono em degraus, como os anéis de crescimento, que segue a curva."""
    n = 8
    ang = [TAU * k / 6 for k in range(7)]

    def rim(f):
        out = []
        for a0, a1 in zip(ang, ang[1:]):
            for q in range(n):
                y = (math.cos(a0) + (math.cos(a1) - math.cos(a0)) * q / n) * w * f
                v = (math.sin(a0) + (math.sin(a1) - math.sin(a0)) * q / n) / math.sin(TAU / 6) * h / 2 * f
                out.append((y, v))
        return out + out[:1]
    at = lambda y, v, off: polar(rf(z + v) + off, a + y / rf(z), z + v)  # noqa: E731
    tone = rng.random()
    steps = ((1.0, 0.0, 0.035, "Oak"), (0.80, 0.035, 0.052, "Oak"), (0.60, 0.052, 0.066, "GlossYellow"), (0.38, 0.066, 0.078, "GlossYellow"), (0.16, 0.078, 0.086, "Oak"))
    for k, (f, low, high, slot) in enumerate(steps):
        side = [[at(y, v, low) for y, v in rim(f)], [at(y, v, high) for y, v in rim(f * 0.965)]]
        p.grid(side, "Dark", smooth=False)
        f1 = steps[k + 1][0] if k + 1 < len(steps) else 0.002
        p.grid([[at(y, v, high) for y, v in rim(f * 0.965 + (f1 - f * 0.965) * q / 2)] for q in range(3)], slot, [[(tone, 0.0)] * (6 * n + 1)] * 3)


def jabuti(p):
    """A cápsula da Lua: casco largo e baixo, de escamas, sobre o módulo de serviço, com os painéis em leque."""
    rng = B.seeded("jabuti")
    z1 = JABUTI_BELL
    z0 = z1 + JABUTI_SM
    rs = lambda z: 2.02  # noqa: E731
    X.engine(p, 1.25, 1.75, (0.0, 0.0, 1.75))
    p.lathe([(0.0, z1 - 0.02), (0.55, z1), (1.85, z1)], "Foil", 72)
    for k in range(16):
        t = TAU * k / 16
        p.beam(polar(0.60, t, z1 - 0.01), polar(1.82, t, z1 - 0.01), 0.05, "Foil", height=0.03)
    p.lathe([(1.85, z1), (2.02, z1 + 0.16)], "Metal", 128)
    for k in range(4):
        t = TAU * (k + 0.5) / 4
        X.engine(p, 0.30, 0.46, (1.42 * math.cos(t), 1.42 * math.sin(t), z1 + 0.10))
        X.tank(p, (1.18 * math.cos(t + TAU / 8), 1.18 * math.sin(t + TAU / 8), z1 - 0.10), 0.26, "GlossSilver", rng)
        X.rcs(p, rs, t, z1 + 2.10, 1.1)
    X.blanket(p, rs, z1 + 0.16, z1 + 1.20, rng, "Foil", 18, 2, 0.016)
    X.ring(p, rs, z1 + 1.22, 0.07, 0.04, "Metal", 128, 60)
    X.skin(p, rs, z1 + 1.25, z1 + 2.45, "GlossWhite", rng, 0.6, [(z1 + 1.42, z1 + 1.80, "Livery")], vertical=10)
    X.ring(p, rs, z1 + 2.45, 0.08, 0.05, "Metal", 128, 60)
    for k in (1, 3, 5, 7):
        t = TAU * k / 8
        X.radiator(p, lambda z: 2.07, t - 0.25, t + 0.25, z1 + 0.26, z1 + 1.12, 8)
    rx = shape([(z1 + 2.45, 2.02), (z0 - 0.1, 2.03), (z0, 2.08)])
    p.lathe([(rx(z1 + 2.45 + 0.30 * k / 6), z1 + 2.45 + 0.30 * k / 6) for k in range(7)], "GlossBlack", 128)
    for k in range(36):
        t = TAU * k / 36
        p.beam(polar(2.02, t, z1 + 2.50), polar(2.07, t, z0 - 0.03), 0.06, "Metal", height=0.04, up=(math.cos(t), math.sin(t), 0))
    r = shape(JABUTI)
    rc = lambda z: r(z - z0)  # noqa: E731
    p.lathe([(rc(z0 + 0.30 * k / 8), z0 + 0.30 * k / 8) for k in range(9)], "GlossSilver", 128)
    for k in range(40):                         # a borda do escudo, em blocos
        t = TAU * k / 40
        p.beam(polar(rc(z0 + 0.02) + 0.002, t, z0 + 0.02), polar(rc(z0 + 0.28) + 0.002, t, z0 + 0.28), 0.014, "Dark", height=0.012, up=(math.cos(t), math.sin(t), 0))
    p.lathe([(rc(z0 + 0.30 + 2.65 * k / 30), z0 + 0.30 + 2.65 * k / 30) for k in range(31)], "GlossBlack", 128)
    X.ring(p, rc, z0 + 0.31, 0.05, 0.05, "Metal", 128, 72)
    for j, (zc, h, m) in enumerate(((0.67, 0.64, 15), (1.17, 0.64, 14), (1.67, 0.62, 12), (2.15, 0.56, 10), (2.58, 0.42, 8))):
        for k in range(m):
            t = TAU * (k + 0.5 * (j % 2)) / m
            q = math.remainder(t, TAU)
            if (abs(q) < 0.56 and j in (1, 2)) or (abs(q) < 0.30 and j == 3) or (abs(math.remainder(q - 1.9, TAU)) < 0.30 and j in (1, 2)):
                continue                        # o rosto, com as janelas, e a escotilha
            scute(p, rc, t, z0 + zc, 0.53 * TAU * rc(z0 + zc) / m, h * 1.06, rng)
    for a in (-0.30, 0.30):
        X.window(p, rc, a, z0 + 1.42, 0.25, "GlossSilver")
    X.hatch(p, rc, 1.9, z0 + 1.36, 0.62, 0.78)
    for a in (1.52, 2.28):
        X.handrail(p, [polar(rc(z0 + z) + 0.03, a, z0 + z) for z in (0.85, 1.25, 1.65)], X.radial)
    solid_lathe(p, [(0.63, z0 + 2.92), (0.74, z0 + 2.92), (0.74, z0 + 2.97), (0.0, z0 + 2.97)], "Metal", 72)
    X.dock(p, z0 + 2.96)
    for s in (-1, 1):
        X.fan_wing(p, X.wing_matrix((0.0, s * 2.02, z1 + 0.95), s), rng, 2.15, 0.62)
        X.dish(p, Matrix.Translation((-1.25, s * 1.95, z1 + 2.60)) @ Matrix.Rotation(math.radians(-s * 40), 4, "X"), 0.34, 0.45)


def quero_quero_lunar(p):
    """O módulo de pouso: as esferas em volta do motor, quatro pernas abertas, o convés e a cabine em cima."""
    rng = B.seeded("lunar")
    X.engine(p, 1.10, 1.55, (0.0, 0.0, 2.25))
    zl, zh, r8 = 1.55, 3.05, 1.75
    node = lambda k, z: Vector(polar(r8, TAU * (k + 0.5) / 8, z))  # noqa: E731
    for k in range(8):                          # o quadro octogonal, com os nós
        for z in (zl, zh):
            p.beam(node(k, z), node(k + 1, z), 0.10, "Accent", height=0.07)
            p.box(node(k, z), (0.16, 0.16, 0.14), "Metal", rotation_z=TAU * (k + 0.5) / 8)
        X.strut(p, node(k, zl), node(k, zh), 0.035)
        X.strut(p, node(k, zl if k % 2 else zh), node(k + 1, zh if k % 2 else zl), 0.022)
        p.beam(node(k, zl) * 1.0, Vector((0.35 * math.cos(TAU * (k + 0.5) / 8), 0.35 * math.sin(TAU * (k + 0.5) / 8), 2.30)), 0.045, "Metal")
    for k in range(4):
        a = TAU * k / 4
        c = (1.05 * math.cos(a), 1.05 * math.sin(a))
        X.tank(p, (*c, 2.30), 0.66, "Foil" if k % 2 else "GlossSilver", rng)
        p.sweep([(*c, 1.57), (c[0] * 0.8, c[1] * 0.8, 1.45), (c[0] * 0.35, c[1] * 0.35, 1.70), (c[0] * 0.18, c[1] * 0.18, 2.0)], [0.035] * 4, "Metal", sides=12)
        X.tank(p, polar(1.48, a + 0.48, 1.85), 0.17, "GlossBlack", rng)
    for k in range(4):                          # as pernas, com o amortecedor e a sapata
        a = TAU * (k + 0.5) / 4
        o = Vector((math.cos(a), math.sin(a), 0))
        top, ft = o * 1.74 + Vector((0, 0, 2.98)), o * 3.0 + Vector((0, 0, 0.22))
        X.strut(p, top, top.lerp(ft, 0.62), 0.085, "GlossSilver")
        p.tube(top.lerp(ft, 0.60), ft, 0.058, "Metal", 18, caps=True)
        p.tube(top.lerp(ft, 0.58), top.lerp(ft, 0.64), 0.105, "Accent", 24, caps=True)
        p.tube(top.lerp(ft, 0.12), top.lerp(ft, 0.50), 0.095, "Foil", 18, caps=True)
        for q in (-1, 1):
            X.strut(p, polar(r8, a + q * TAU / 16, 1.62), top.lerp(ft, 0.60), 0.034, "GlossSilver")
        X.foot(p, (ft.x, ft.y, 0.0), 0.46)
        p.tube(ft, ft + Vector((0, 0, 0.02)), 0.09, "Metal", 16, caps=True)
    solid_lathe(p, [(0.0, 3.10), (1.86, 3.10), (1.86, 3.22), (0.0, 3.22)], "Foil", 8)        # o convés, com a grade e o guarda-corpo
    p.lathe([(1.87, 3.14), (1.87, 3.18)], "Accent", 8)
    for k in range(-7, 8):
        h = math.sqrt(max(0.0, 1.66 ** 2 - (k * 0.23) ** 2))
        if h > 0.95:
            for s in (-1, 1):
                p.box((k * 0.23, s * (0.95 + h) / 2, 3.232), (0.02, h - 0.95, 0.02), "Metal")
    for k in range(8):
        if k in (3, 7):
            continue
        a, b = node(k, 3.22) * 0.98, node(k + 1, 3.22) * 0.98
        a.z = b.z = 3.22
        for h in (0.40, 0.75):
            p.tube(a + Vector((0, 0, h)), b + Vector((0, 0, h)), 0.013, "Accent", 10)
        for q in (a, b):
            p.tube(q, q + Vector((0, 0, 0.76)), 0.016, "Accent", 10, caps=True)
    rc = shape([(3.22, 0.90), (3.5, 0.98), (4.4, 0.98), (4.85, 0.92), (5.2, 0.66)])
    X.blanket(p, rc, 3.22, 3.62, rng, "Foil", 10, 1)
    X.skin(p, rc, 3.62, 5.20, "GlossWhite", rng, 0.42, [(4.42, 4.66, "Livery")], vertical=7)
    X.hatch(p, rc, 0.0, 3.98, 0.58, 0.86)
    for a in (-0.52, 0.52):
        X.window(p, rc, a, 4.60, 0.17, "GlossBlack")
    for a in (-0.42, 0.42):
        X.handrail(p, [polar(rc(z), a, z) for z in (3.60, 3.95, 4.30)], X.radial)
    for k in range(4):
        X.rcs(p, rc, TAU * (k + 0.5) / 4, 4.86, 0.8)
    X.radiator(p, rc, math.pi - 0.55, math.pi + 0.55, 3.70, 4.38)
    solid_lathe(p, [(0.66, 5.18), (0.72, 5.18), (0.72, 5.24), (0.0, 5.24)], "Metal", 64)
    X.dock(p, 5.23)
    foot = Vector((2.35, 0, 0.12))              # a escada, do convés ao chão
    head = Vector((1.66, 0, 3.20))
    for s in (-1, 1):
        o = Vector((0, s * 0.23, 0))
        p.tube(head + o, foot + o, 0.022, "Accent", 12, caps=True)
        p.tube(head + o + Vector((0, 0, 0.75)), head + o, 0.018, "Accent", 10, caps=True)
    for k in range(11):
        q = head.lerp(foot, (k + 0.5) / 11)
        p.tube(q - Vector((0, 0.23, 0)), q + Vector((0, 0.23, 0)), 0.017, "Metal", 10)
    for s in (-1, 1):
        X.folding_wing(p, X.wing_matrix((-0.15, s * 0.97, 4.15), s), rng, 1.25, 0.72, 2, 0.30)
    X.dish(p, Matrix.Translation((-0.75, 0.35, 5.62)) @ Matrix.Rotation(math.radians(30), 4, "Y"), 0.30, 0.65)


def caranguejeira(p):
    """O módulo de pouso da carga: seis patas com o joelho mais alto que o corpo, e a carga pendurada, quase no chão."""
    rng = B.seeded("caranguejeira")
    zb = 5.6
    n = 12
    sec = [(2.30, zb), (2.70, zb + 0.35), (2.70, zb + 0.95), (2.10, zb + 1.30)]
    pt = lambda r, k, z: Vector(polar(r, TAU * k / n, z))  # noqa: E731
    for k in range(n):                          # o corpo, em chapas afastadas, com parafusos
        for j, ((ra, za), (rb, zc)) in enumerate(zip(sec, sec[1:])):
            q = [pt(ra, k, za), pt(ra, k + 1, za), pt(rb, k + 1, zc), pt(rb, k, zc)]
            m = (q[0] + q[1] + q[2] + q[3]) / 4
            nrm = (q[1] - q[0]).cross(q[3] - q[0]).normalized()
            p.quad(q, "Dark", normal=nrm)
            for f, off, slot in ((0.93, 0.025, "GlossBlack"), (0.60, 0.040, "Foil" if j == 1 and k % 2 else "GlossBlack")):
                p.quad([m + (v - m) * f + nrm * off for v in q], slot, normal=nrm, panel=rng.random())
            for v in q:
                b = m + (v - m) * 0.86 + nrm * 0.025
                p.tube(b, b + nrm * 0.015, 0.025, "Metal", 8, caps=True)
        a, b = pt(2.715, k, zb + 0.36), pt(2.715, k + 1, zb + 0.36)
        p.beam(a, b, 0.05, "Accent", height=0.05)
        p.beam(a + Vector((0, 0, 0.58)), b + Vector((0, 0, 0.58)), 0.05, "Accent", height=0.05)
        p.quad([Vector((0, 0, zb + 1.30)), pt(2.10, k, zb + 1.30), pt(2.10, k + 1, zb + 1.30)], "Foil", normal=(0, 0, 1))
        p.quad([Vector((0, 0, zb)), pt(2.30, k, zb), pt(2.30, k + 1, zb)], "Foil", normal=(0, 0, -1))
        p.beam(pt(0.3, k, zb - 0.03), pt(2.25, k, zb - 0.03), 0.07, "Metal", height=0.08)
    X.tank(p, (-0.95, 0.0, zb + 2.35), 1.32, "Foil", rng)
    for k in range(6):                          # o berço do tanque grande
        t = TAU * k / 6
        X.strut(p, (-0.95 + 0.95 * math.cos(t), 0.95 * math.sin(t), zb + 1.30), (-0.95 + 1.28 * math.cos(t), 1.28 * math.sin(t), zb + 2.22), 0.045)
    for s in (-1, 1):
        X.tank(p, (1.00, s * 1.02, zb + 2.02), 0.76, "GlossSilver", rng)
        for k in range(4):
            t = TAU * (k + 0.5) / 4
            X.strut(p, (1.0 + 0.5 * math.cos(t), s * 1.02 + 0.5 * math.sin(t), zb + 1.30), (1.0 + 0.70 * math.cos(t), s * 1.02 + 0.70 * math.sin(t), zb + 1.85), 0.028)
        p.sweep([(1.0, s * 1.02, zb + 2.86), (0.6, s * 0.8, zb + 3.15), (-0.2, s * 0.3, zb + 3.55), (-0.95, 0.0, zb + 3.78)], [0.035] * 4, "Metal", sides=10)
        X.tank(p, (0.15, s * 1.62, zb + 1.58), 0.27, "GlossBlack", rng)
    for k in range(6):
        a = TAU * (k + 0.5) / 6
        o = Vector((math.cos(a), math.sin(a), 0))
        side = Vector((-o.y, o.x, 0))
        hip, knee, ft = o * 2.62 + Vector((0, 0, zb + 0.65)), o * 4.75 + Vector((0, 0, zb + 2.2)), o * 6.6 + Vector((0, 0, 0.30))
        for s in (-1, 1):                       # a coxa: duas longarinas com travessas
            p.beam(hip + side * s * 0.19, knee + side * s * 0.15, 0.09, "GlossBlack", height=0.24)
            p.beam(hip + side * s * 0.24, knee + side * s * 0.20, 0.012, "Accent", height=0.07)
        for j in range(5):
            u, v = hip.lerp(knee, 0.12 + 0.17 * j), hip.lerp(knee, 0.12 + 0.17 * (j + 1))
            e = 1 if j % 2 else -1
            p.beam(u + side * 0.17 * e, v - side * 0.17 * e, 0.05, "Metal")
        mid = knee.lerp(ft, 0.50)
        dn = (ft - knee).normalized()
        p.tube(knee, mid, 0.165, "GlossBlack", 28, caps=True)        # a canela, com os anéis e o amortecedor
        for f in (0.12, 0.24, 0.36, 0.48):
            c = knee.lerp(ft, f)
            p.tube(c, c + dn * 0.07, 0.185, "Accent" if f > 0.4 else "Metal", 28, caps=True)
        p.tube(mid, ft, 0.100, "GlossSilver", 24, caps=True)
        for s in (-1, 1):
            p.tube(knee.lerp(ft, 0.10) + side * s * 0.22, knee.lerp(ft, 0.46) + side * s * 0.22, 0.030, "Livery", 12, caps=True)
        X.joint(p, hip, side, 0.27, 0.27)
        X.joint(p, knee, side, 0.29, 0.25)
        root = o * 2.25 + Vector((0, 0, zb + 0.05))              # o cilindro que abre a pata
        p.tube(root, root.lerp(hip.lerp(knee, 0.62), 0.60), 0.095, "GlossSilver", 22, caps=True)
        p.tube(root.lerp(hip.lerp(knee, 0.62), 0.55), hip.lerp(knee, 0.62), 0.055, "Metal", 18, caps=True)
        p.sweep([hip + side * 0.3 + Vector((0, 0, 0.1)), hip.lerp(knee, 0.5) + side * 0.26 + Vector((0, 0, 0.22)), knee + side * 0.30, knee.lerp(ft, 0.3) + side * 0.24], [0.022] * 4, "Dark", sides=10)
        X.joint(p, ft, side, 0.13, 0.12, "Metal")
        X.foot(p, (ft.x, ft.y, 0.0), 0.72)
        b = TAU * k / 6                         # os motores no alto e para fora, para não levantarem pó na carga
        tilt = Matrix.Rotation(b, 4, "Z") @ Matrix.Rotation(math.radians(-14), 4, "Y")
        X.engine(p, 0.66, 0.95, polar(2.86, b, zb + 0.22), 4, True, tilt)
        p.box(polar(2.78, b, zb + 0.30), (0.34, 0.44, 0.20), "Metal", rotation_z=b)
    rm = lambda z: 2.15  # noqa: E731
    X.skin(p, rm, 1.25, 4.35, "GlossWhite", rng, 0.78, [(2.22, 2.86, "Livery")], vertical=12)
    for z in (1.22, 4.38):
        X.ring(p, rm, z, 0.10, 0.06, "Metal", 128, 60)
    solid_lathe(p, [(0.0, 1.02), (1.85, 1.02), (2.15, 1.20)], "Metal", 96)
    solid_lathe(p, [(2.15, 4.40), (1.65, 4.62), (0.80, 4.70), (0.80, 4.82), (0.0, 4.82)], "GlossWhite", 96)
    for k in range(10):                         # o escudo contra micrometeoritos, em painéis
        t = TAU * (k + 0.5) / 10
        if abs(math.remainder(t, TAU)) < 0.75:
            continue
        X.on(p, rm, t, 3.62, lambda: (p.box((0.03, 0, 0), (0.05, 1.10, 1.15), "GlossWhite"), [p.tube((0.05, y, z), (0.068, y, z), 0.022, "Metal", 8, caps=True) for y in (-0.48, 0.48) for z in (-0.50, 0.0, 0.50)]))
    X.hatch(p, rm, 0.0, 3.42, 0.80, 1.35)
    for a in (-0.52, 0.52):
        X.window(p, rm, a, 3.62, 0.25, "GlossBlack")
    for a in (-0.28, 0.28):
        X.handrail(p, [polar(2.15, a, z) for z in (2.75, 3.3, 3.85)], X.radial)
    for k in range(4):                          # os pés da própria carga, recolhidos
        t = TAU * (k + 0.5) / 4
        p.tube(polar(1.95, t, 1.02), polar(1.95, t, 0.72), 0.07, "Metal", 16, caps=True)
        p.tube(polar(1.95, t, 0.72), polar(1.95, t, 0.66), 0.20, "Metal", 24, caps=True)
    for k in range(6):                          # os guinchos e os cabos que baixam a carga
        a = TAU * k / 6
        o = polar(1.62, a, zb - 0.16)
        p.box(o, (0.34, 0.46, 0.30), "Accent", rotation_z=a)
        t = Vector((-math.sin(a), math.cos(a), 0))
        p.tube(Vector(o) - t * 0.27, Vector(o) + t * 0.27, 0.12, "Metal", 20, caps=True)
        for s in (-1, 1):
            p.tube(Vector(polar(1.62, a, zb - 0.2)) + t * s * 0.12, Vector(polar(1.62, a, 4.68)) + t * s * 0.05, 0.016, "Metal", 8)
        p.box(polar(1.62, a, 4.66), (0.20, 0.24, 0.12), "Accent", rotation_z=a)
    X.dish(p, Matrix.Translation((1.35, 0, zb + 2.55)) @ Matrix.Rotation(math.radians(38), 4, "Y"), 0.50, 1.15)
    for s in (-1, 1):
        for y in (0.35, 0.9):                   # os faróis de pouso
            p.box((2.72, s * y, zb + 0.66), (0.10, 0.28, 0.20), "Metal")
            p.box((2.775, s * y, zb + 0.66), (0.02, 0.22, 0.15), "LightPanel")


def container(p, m, w, d, h, slot, rng):
    """Um contêiner da Saúva: a chapa acolchoada em gomos, os cantos de metal, a porta com trancas e os corrimãos. +X é o lado de fora."""
    def build():
        p.box((0, 0, 0), (w - 0.06, d - 0.06, h - 0.06), "Dark")
        for x, y, hx, hy in ((1, 0, d, 0), (-1, 0, d, 0), (0, 1, w, 0), (0, -1, w, 0)):
            nrm = Vector((x, y, 0))
            t = Vector((-y, x, 0))
            c = nrm * ((w if x else d) / 2 - 0.012)
            cols, rows = 3, 4
            for i in range(cols):
                for j in range(rows):
                    u0, u1 = -hx / 2 + 0.10 + (hx - 0.20) * i / cols + 0.015, -hx / 2 + 0.10 + (hx - 0.20) * (i + 1) / cols - 0.015
                    v0, v1 = -h / 2 + 0.10 + (h - 0.20) * j / rows + 0.015, -h / 2 + 0.10 + (h - 0.20) * (j + 1) / rows - 0.015
                    g = []
                    for b in range(7):
                        row = []
                        for a in range(7):
                            e = 0.030 * (math.sin(math.pi * a / 6) * math.sin(math.pi * b / 6)) ** 0.4
                            row.append(c + t * (u0 + (u1 - u0) * a / 6) + Vector((0, 0, v0 + (v1 - v0) * b / 6)) + nrm * e)
                        g.append(row)
                    p.grid(g, slot, [[(rng.random() * 0.3, 0.0)] * 7] * 7)
        for x in (-1, 1):
            for y in (-1, 1):
                p.box((x * (w / 2 - 0.05), y * (d / 2 - 0.05), 0), (0.10, 0.10, h), "Metal")
                for z in (-1, 1):
                    p.box((x * (w / 2 - 0.07), y * (d / 2 - 0.07), z * (h / 2 - 0.07)), (0.17, 0.17, 0.17), "GlossSilver")
        for z in (-1, 1):
            for x in (-1, 1):
                p.box((x * (w / 2 - 0.05), 0, z * (h / 2 - 0.05)), (0.10, d, 0.10), "Metal")
            for y in (-1, 1):
                p.box((0, y * (d / 2 - 0.05), z * (h / 2 - 0.05)), (w, 0.10, 0.10), "Metal")
            p.box((0, 0, z * (h / 2 - 0.02)), (w - 0.1, d - 0.1, 0.02), "GlossWhite")
        for y in (-0.22, 0.22):                 # as barras das trancas, na face de fora
            p.tube((w / 2 + 0.035, y, -h / 2 + 0.08), (w / 2 + 0.035, y, h / 2 - 0.08), 0.020, "GlossSilver", 12, caps=True)
            p.beam((w / 2 + 0.055, y, -0.10), (w / 2 + 0.055, y + 0.22 * (1 if y > 0 else -1), -0.10), 0.03, "Accent", height=0.03)
            for z in (-h / 2 + 0.075, -0.62, 0.62, h / 2 - 0.075):                   # as guias da barra: nas pontas, presas nas vigas, e no meio
                p.box((w / 2 + 0.018, y, z), (0.080, 0.075, 0.050), "Metal")
            p.box((w / 2 + 0.022, y + 0.20 * (1 if y > 0 else -1), -0.10), (0.090, 0.035, 0.070), "Metal")          # a trava da maçaneta
        p.box((w / 2 + 0.012, 0.0, h * 0.30), (0.02, 0.35, 0.30), "GlossWhite")
        p.box((w / 2 + 0.024, 0.0, h * 0.30), (0.008, 0.25, 0.16), "Livery")
        for s in (-1, 1):
            X.handrail(p, [(w / 2, s * (d / 2 - 0.18), z) for z in (-h * 0.30, 0.0, h * 0.30)], lambda q: Vector((1, 0, 0)))
    p.transformed(m, build)


def sauva(p):
    """O cargueiro: uma espinha fina que carrega contêineres maiores que ela, com os painéis em forma de folha."""
    rng = B.seeded("sauva")
    X.engine(p, 0.80, 1.15, (0.0, 0.0, 1.15))
    for k in range(4):                          # os tanques, em volta do motor
        a = TAU * (k + 0.5) / 4
        c = (0.80 * math.cos(a), 0.80 * math.sin(a), 1.45)
        X.tank(p, c, 0.52, "Foil" if k % 2 else "GlossSilver", rng)
        X.strut(p, (0, 0, 1.15), (c[0] * 0.55, c[1] * 0.55, 1.95), 0.03)
        X.strut(p, polar(1.28, a + TAU / 8, 2.05), polar(0.45, a + TAU / 8, 1.10), 0.028)
    solid_lathe(p, [(0.0, 2.05), (1.38, 2.05), (1.38, 2.27), (0.0, 2.27)], "Accent", 8)
    solid_lathe(p, [(1.39, 2.10), (1.43, 2.10), (1.43, 2.22), (1.39, 2.22)], "Metal", 8)
    rd = lambda z: 1.36  # noqa: E731
    for k in range(4):
        X.rcs(p, rd, TAU * k / 4 + 0.39 * 2, 2.16, 0.8)
    SP.lattice(p, (0, 0, 2.2), (0, 0, 9.0), 0.80, 0.075, 8, "GlossSilver")
    for s in (-1, 1):
        p.tube((s * 0.12, 0.10, 2.2), (s * 0.12, 0.10, 9.0), 0.035, "Livery" if s > 0 else "Accent", 12)
    p.tube((0, -0.12, 2.2), (0, -0.12, 9.0), 0.05, "Dark", 12)
    slots = ("GlossWhite", "Livery", "GlossYellow", "GlossWhite", "GlossGreen", "Livery")
    for k in range(6):                          # os contêineres, em dois anéis de três
        a = TAU * (k % 3) / 3 + (0.0 if k < 3 else TAU / 6)
        z = 3.98 + 3.2 * (k // 3)
        container(p, Matrix.Translation(polar(1.42, a, z)) @ Matrix.Rotation(a, 4, "Z"), 1.65, 1.95, 2.95, slots[k], rng)
        for dz in (-1.1, 1.1):                  # as garras que o prendem à espinha
            t = Vector((-math.sin(a), math.cos(a), 0))
            for s in (-1, 1):
                p.beam(Vector(polar(0.36, a, z + dz)) + t * s * 0.30, Vector(polar(0.66, a, z + dz)) + t * s * 0.42, 0.09, "Accent")
    rh = shape([(8.95, 0.80), (9.1, 0.95), (9.45, 0.95), (9.85, 0.70)])
    p.lathe([(0.0, 8.95), (0.80, 8.95)][::-1], "Metal", 72)
    X.skin(p, rh, 8.95, 9.85, "GlossBlack", rng, 0.30, [(9.18, 9.30, "Accent")], 96, vertical=8)
    p.lathe([(0.70, 9.85), (0.0, 9.85)], "Metal", 72)
    X.dock(p, 9.85)
    for a in (-0.55, 0.55):                     # os olhos: as câmeras de aproximação
        X.window(p, rh, a, 9.40, 0.12, "GlossSilver")
    for s in (-1, 1):                           # as antenas, articuladas como as da formiga
        b, e, t = Vector((0.62, s * 0.55, 9.55)), Vector((1.0, s * 1.25, 10.35)), Vector((1.75, s * 1.75, 10.75))
        p.tube(b, e, 0.030, "GlossBlack", 14, caps=True)
        p.tube(e, t, 0.018, "GlossSilver", 12, caps=True)
        X.joint(p, e, (0, 1, 0), 0.055, 0.04)
        p.tube(t, t + (t - e).normalized() * 0.14, 0.05, "Accent", 18, caps=True)
        X.leaf_wing(p, X.wing_matrix((0, s * 1.36, 2.16), s, 11.0), rng, 5.2, 2.7, 1.25)
    X.dish(p, Matrix.Translation((-1.15, 0.0, 9.65)) @ Matrix.Rotation(math.radians(-35), 4, "Y"), 0.34, 0.50)


def arraia(p):
    """O avião espacial: o corpo achatado que vira asa, com a barriga preta. O nariz aponta para +X, e ele está sobre o trem de pouso."""
    rng = B.seeded("arraia")
    L, z0, n, m = 13.0, 1.75, 150, 144
    half = shape([(0.0, 0.15), (0.06, 0.95), (0.22, 1.55), (0.45, 2.75), (0.68, 5.1), (0.80, 5.75), (0.90, 4.6), (1.0, 2.0)])
    thick = shape([(0.0, 0.10), (0.08, 0.62), (0.28, 1.18), (0.55, 1.12), (0.8, 0.62), (1.0, 0.16)])

    def at(u, v, top, off=0.0):
        s = max(0.05, half(u))
        hull = max(0.0, 1 - min(1.0, abs(v) * s / 1.95) ** 2.2) ** 1.35         # o corpo, no meio, que encosta na asa sem quina
        wing = 0.13 * (1 - abs(v) ** 3)
        h = thick(u) * hull + wing
        tip = 0.75 * max(0.0, abs(v) * s - 3.2) ** 2 / 6.5                      # as pontas curvadas para cima
        return Vector((L * (0.5 - u) - 0.9 * (abs(v) * s / 5.75) ** 2, v * s, z0 + tip + (h + off if top else -0.42 * h - off)))

    def nrm(u, v, top):
        e = 0.004
        a, b = at(min(1, u + e), v, top) - at(max(0, u - e), v, top), at(u, min(1, v + e), top) - at(u, max(-1, v - e), top)
        c = a.cross(b).normalized()
        return c if c.z * (1 if top else -1) > 0 else -c
    us = [(k / n) ** 1.15 for k in range(n + 1)]
    vs = [math.sin(math.pi / 2 * (2 * j / m - 1)) for j in range(m + 1)]
    for top, slot in ((True, "GlossWhite"), (False, "Dark")):
        p.grid([[at(u, v, top) for v in vs] for u in us], slot)
    p.grid([[at(1.0, v, True) for v in vs], [at(1.0, v, False) for v in vs]], "Dark")
    for s in (0, m):                            # o bordo de ataque reforçado, em segmentos
        for k in range(0, n, 5):
            g = [[at(u, vs[s] * (1 - 0.05 * w), True, 0.012) for w in (1.6, 0.8, 0.0)] + [at(u, vs[s], False, 0.012)] + [at(u, vs[s] * (1 - 0.05 * w), False, 0.012) for w in (0.8, 1.6)] for u in us[k:k + 6]]
            p.grid(g, "GlossBlack", [[(rng.random(), 0.0)] * 6] * len(g))

    def line(pts, r=0.008, slot="Dark"):
        p.sweep(pts, [r] * len(pts), slot, sides=6)
    tiles = [(i, j) for i in range(58) for j in range(44)]      # as telhas da barriga
    for i, j in tiles:
        u0, u1 = 0.03 + 0.95 * i / 58, 0.03 + 0.95 * (i + 1) / 58
        o = (0.5 if i % 2 else 0.0)
        v0, v1 = -0.95 + 1.9 * (j + o) / 44.5, -0.95 + 1.9 * (j + o + 1) / 44.5
        du, dv = (u1 - u0) * 0.04, (v1 - v0) * 0.04
        q = [at(u, v, False, 0.018) for u, v in ((u0 + du, v0 + dv), (u0 + du, v1 - dv), (u1 - du, v1 - dv), (u1 - du, v0 + dv))]
        p.quad(q[:3], "GlossBlack", normal=(0, 0, -1), panel=rng.random())
        p.quad([q[0], q[2], q[3]], "GlossBlack", normal=(0, 0, -1), panel=rng.random())
    for k in range(1, 20):                      # as emendas das mantas do dorso
        u = 0.10 + 0.86 * k / 20
        line([at(u, v * 0.93, True, 0.003) for v in vs[4:-4]], 0.006, "Metal")
    for v in (-0.72, -0.45, 0.45, 0.72):
        line([at(0.30 + 0.62 * k / 90, v, True, 0.003) for k in range(91)], 0.006, "Metal")
    for s in (-1, 1):
        line([at(u, s * 0.36 / max(0.4, half(u) / 2.0), True, 0.006) for u in (0.34 + 0.40 * k / 20 for k in range(21))], 0.014)       # a porta do porão
        for k in range(7):
            u = 0.37 + 0.055 * k
            c = at(u, s * 0.36 / max(0.4, half(u) / 2.0), True, 0.01)
            p.box(c, (0.16, 0.07, 0.04), "Metal")
        for k in range(26):                     # as faixas da empresa, nos ombros
            u0, u1 = 0.275 + 0.0240 * k, 0.275 + 0.0240 * (k + 1)
            p.grid([[at(u0 + (u1 - u0) * a / 6, s * min(0.93, (1.86 + 0.26 * b / 8) / half(u0 + (u1 - u0) * a / 6)), True, 0.016) for b in range(9)] for a in range(7)], "Livery")
        for y0, y1 in ((0.50, 0.70), (0.72, 0.90)):             # os elevons: o corte e as carenagens das dobradiças
            line([at(0.885 if y0 > 0.71 else 0.925, s * (y0 + (y1 - y0) * k / 8), True, 0.004) for k in range(9)], 0.018)
            for y in (y0, y1):
                line([at(0.885 + 0.014 * k, s * y, True, 0.004) for k in range(8)], 0.012)
            c = at(0.90, s * (y0 + y1) / 2, True)
            p.sweep([c + Vector((0.45, 0, -0.01)), c + Vector((0.2, 0, 0.05)), c + Vector((-0.35, 0, 0.0))], [0.02, 0.06, 0.02], "GlossWhite", sides=12)
    line([at(0.34, 0.36 / max(0.4, half(0.34) / 2.0) * (2 * k / 12 - 1), True, 0.006) for k in range(13)], 0.014)
    line([at(0.74, 0.36 / max(0.4, half(0.74) / 2.0) * (2 * k / 12 - 1), True, 0.006) for k in range(13)], 0.014)
    for k in range(5):                          # o para-brisa, com a moldura
        v = (k - 2) * 0.235
        c = [(0.113, v - 0.100), (0.113, v + 0.100), (0.158, v + 0.092), (0.158, v - 0.092)]
        for f, off, slot in ((1.16, 0.012, "Dark"), (1.0, 0.022, "Glass")):
            mu, mv = 0.1355, v
            p.quad([at(mu + (u - mu) * f, mv + (w - mv) * f, True, off) for u, w in c], slot, normal=(0.5, 0, 1))
    for s in (-1, 1):
        for k in range(5):                      # as janelas dos passageiros
            u = 0.24 + 0.05 * k
            v = s * 1.28 / half(u)
            t = nrm(u, v, True)
            p.transformed(Matrix.Translation(at(u, v, True, 0.004)) @ t.to_track_quat("Z", "Y").to_matrix().to_4x4(),
                          lambda: (solid_lathe(p, [(0.235, -0.05), (0.235, 0.016), (0.175, 0.016), (0.165, 0.004)], "GlossSilver", 36), p.lathe([(0.165, 0.004), (0.0, 0.012)], "Glass", 36),
                                   [p.tube(polar(0.205, TAU * q / 10, 0.014), polar(0.205, TAU * q / 10, 0.024), 0.010, "Dark", 6, caps=True) for q in range(10)]))
        for k in range(3):                      # os jatos do nariz
            u, v = 0.055 + 0.018 * k, s * 0.72
            t = nrm(u, v, True)
            p.transformed(Matrix.Translation(at(u, v, True, 0.002)) @ t.to_track_quat("Z", "Y").to_matrix().to_4x4(), lambda: (p.lathe([(0.065, 0.0), (0.065, 0.012), (0.045, 0.012)], "Metal", 24), p.lathe([(0.045, 0.012), (0.0, -0.01)], "Dark", 24)))
        base = at(0.90, s * 0.52, True)         # as derivas, com o leme, o bordo preto e a ponta
        X0 = [base + Vector((0.95, 0, -0.12)), base + Vector((-1.0, 0, -0.12)), base + Vector((-1.85, s * 0.95, 2.1)), base + Vector((-1.05, s * 0.95, 2.1))]
        side = (X0[1] - X0[0]).cross(X0[3] - X0[0]).normalized()
        side = side if side.y * s > 0 else -side
        f = lambda a, b: X0[0].lerp(X0[1], a).lerp(X0[3].lerp(X0[2], a), b)  # noqa: E731
        th = lambda a, b: 0.085 * (1 - 0.5 * b) * math.sin(math.pi * min(0.97, 0.03 + a)) ** 0.6  # noqa: E731
        for way in (-1, 1):
            for a0, a1, slot in ((0.0, 0.08, "GlossBlack"), (0.08, 0.66, "Livery"), (0.68, 1.0, "GlossWhite")):
                p.grid([[f(a0 + (a1 - a0) * q / 6, b / 8) + side * way * th(a0 + (a1 - a0) * q / 6, b / 8) for q in range(7)] for b in range(9)], slot)
            for b in (0.22, 0.45, 0.68):
                line([f(a, b) + side * way * (th(a, b) + 0.002) for a in (0.08 + 0.58 * q / 6 for q in range(7))], 0.005, "Metal")
        p.grid([[f(q / 10, 1.0) + side * w * th(q / 10, 1.0) for q in range(11)] for w in (-1, 1)], "GlossBlack")
        p.grid([[f(0.67, b / 8) + side * w * 0.05 for b in range(9)] for w in (-1, 1)], "Dark")
        e = Matrix.Rotation(math.radians(90), 4, "Y")
        X.engine(p, 0.66, 0.92, (-5.85, s * 0.62, z0 + 0.18), 4, True, e)
        p.transformed(Matrix.Translation((-5.95, s * 0.62, z0 + 0.18)) @ e, lambda: solid_lathe(p, [(0.30, -0.25), (0.40, -0.25), (0.42, 0.30), (0.34, 0.30)], "GlossWhite", 40))
    c = at(0.235, 0.0, True)                    # o encaixe no dorso, atrás da cabine
    p.transformed(Matrix.Translation(c + Vector((0, 0, -0.10))) @ Matrix.Rotation(math.radians(-6), 4, "Y"), lambda: (solid_lathe(p, [(0.72, -0.1), (0.72, 0.10), (0.0, 0.10)], "GlossWhite", 64), X.dock(p, 0.10, 0.55)))
    for x, y in ((4.2, 0.0), (-2.6, 1.9), (-2.6, -1.9)):        # o trem de pouso, com o braço, o amortecedor e as portas
        top = Vector((x, y, z0 + 0.1))
        p.tube(top, (x, y, 0.95), 0.085, "GlossSilver", 22, caps=True)
        p.tube((x, y, 1.0), (x, y, 0.36), 0.055, "Metal", 18, caps=True)
        X.strut(p, (x + 0.85, y, z0 - 0.02), (x, y, 1.02), 0.035)
        for dx in (0.10, 0.18):
            p.beam((x - 0.06, y, 0.92), (x - 0.06 - dx, y, 0.70), 0.06, "Metal", height=0.03)
            p.beam((x - 0.06 - dx, y, 0.70), (x - 0.04, y, 0.48), 0.06, "Metal", height=0.03)
        p.tube((x, y - 0.36, 0.34), (x, y + 0.36, 0.34), 0.045, "Metal", 16, caps=True)
        for s in (-1, 1):
            wheel = Matrix.Translation((x, y + s * 0.23, 0.34)) @ Matrix.Rotation(math.radians(90), 4, "X")
            p.transformed(wheel, lambda: (p.lathe([(0.20, -0.11), (0.29, -0.11), (0.335, -0.07), (0.34, 0.0), (0.335, 0.07), (0.29, 0.11), (0.20, 0.11)], "Dark", 48),
                                          solid_lathe(p, [(0.20, 0.11), (0.18, 0.07), (0.07, 0.05), (0.06, 0.12), (0.0, 0.12)], "GlossSilver", 36), solid_lathe(p, [(0.20, -0.11), (0.18, -0.07), (0.07, -0.05), (0.06, -0.12), (0.0, -0.12)][::-1], "GlossSilver", 36),
                                          [p.tube(polar(0.13, TAU * q / 8, -0.075), polar(0.13, TAU * q / 8, 0.075), 0.016, "Dark", 8, caps=True) for q in range(8)]))
            p.beam((x + 0.55, y + s * 0.42, z0 - 0.28), (x - 0.55, y + s * 0.42, z0 - 0.28), 0.03, "GlossBlack", height=0.55)


def albatroz_atual(p):
    """A nave de hoje, para comparar, com as peças do modelo."""
    for name in ("ShipTail", "ShipTank", "ShipBay", "ShipNose"):
        z = AB.base(name) - AB.base("ShipTail")
        X.merge(p, AL.make(name), Matrix.Translation((0, 0, z)))
        for sock, (q, _) in AB.sockets(name).items():
            if "Flap" in sock:
                X.merge(p, AL.make(sock), Matrix.Translation(Vector(q) + Vector((0, 0, z))))


def albatroz_novo(p):
    """A nave redesenhada: as asas compridas e finas da ave, com a ponta preta, o bico curvo e a cauda em V. A barriga de telhas fica em +X, e as costas, com
    as mantas brancas, em −X. O diâmetro e os pinos de captura são os mesmos."""
    rng = B.seeded("albatroz-novo")
    R, H = AB.R, 45.0
    rr = shape([(0.0, R), (30.0, R), (33.0, 3.42), (37.0, 2.75), (40.5, 1.75), (43.4, 0.85), (44.6, 0.42), (45.0, 0.03)])
    bend = lambda z: 1.25 * max(0.0, (z - 31.0) / 14.0) ** 2.0  # noqa: E731  o bico se curva para a barriga
    hot, beak = AL.HOT, 40.2
    p.bm.verts.ensure_lookup_table()
    first = len(p.bm.verts)
    # as costas: aço pintado, coberto de mantas quadradas, com a faixa da empresa
    bands = [(9.5, 9.8, "Accent"), (9.8, 14.6, "Livery"), (14.6, 14.9, "Accent")]
    X.skin(p, rr, 0.3, beak, "Body", rng, 1.83, bands, 144, hot, TAU - hot, 7, rivets=False, steps=6)
    z = 1.0
    while z < beak - 1.3:
        r, h = rr(z + 0.5), 1.06
        k = max(3, int((TAU - 2 * hot) * r / 1.30))
        slot = next((s for a, b, s in bands if a - 0.5 < z + h / 2 < b + 0.5), "GlossWhite")
        if not (8.8 < z + h and z < 15.2):
            for i in range(k):
                a0 = hot + (TAU - 2 * hot) * (i + 0.012) / k
                a1 = hot + (TAU - 2 * hot) * (i + 0.988) / k
                c = math.remainder((a0 + a1) / 2 - math.pi, TAU)
                wide = (a1 - a0) / 2
                if (abs(c) * R < 2.5 and 20.2 < z < 28.6) or (z + h > 33.95 and z < 39.05 and abs(c) - wide < 1.27):
                    continue                    # a porta do porão e as janelas
                tone = rng.random() * 0.5
                p.grid([[polar(rr(z + 0.02 + (h - 0.04) * b / 4) + 0.012 + 0.020 * (math.sin(math.pi * a / 4) * math.sin(math.pi * b / 4)) ** 0.5, a0 + (a1 - a0) * a / 4, z + 0.02 + (h - 0.04) * b / 4) for a in range(5)] for b in range(5)], slot, [[(tone, 0.0)] * 5] * 5)
        z += h
    AL.tiles(p, rr, 0.3, beak, 0.33)            # a barriga
    for s in (-1, 1):                           # o friso entre a barriga e as costas
        zs = [0.3 + (beak - 0.3) * k / 60 for k in range(61)]
        p.sweep([polar(rr(q) + 0.02, s * hot, q) for q in zs], [0.07] * 61, "GlossSilver", sides=10, cap=True)
    for a, b, slot in ((beak, beak + 0.22, "GlossBlack"), (beak + 0.22, 44.6, "GlossYellow"), (44.6, H, "GlossBlack")):        # o bico, com as narinas de tubo da ave: os jatos de manobra
        p.lathe([(rr(a + (b - a) * k / 14) + 0.03, a + (b - a) * k / 14) for k in range(15)], slot, 96)
    for q in (41.4, 42.6, 43.8):
        p.lathe([(rr(q - 0.02) + 0.03, q - 0.02), (rr(q) + 0.042, q), (rr(q + 0.02) + 0.03, q + 0.02)], "Metal", 96)
    for s in (-1, 1):
        a = math.pi - s * 0.55
        p.tube(polar(rr(40.7) + 0.08, a, 40.7), polar(rr(42.6) + 0.10, a, 42.6), 0.20, "GlossYellow", 24, caps=True)
        p.tube(polar(rr(42.6) + 0.10, a, 42.58), polar(rr(42.6) + 0.10, a, 42.64), 0.14, "Dark", 24, caps=True)
        for k in range(3):
            X.window(p, rr, math.pi - s * (0.20 + 0.40 * k), 37.4, 0.30, "GlossBlack")
            X.window(p, rr, math.pi - s * (0.18 + 0.34 * k), 35.6, 0.36, "GlossBlack")
    X.skin(p, lambda q: rr(q) + 0.004, 34.0, 39.0, "GlossBlack", rng, 1.2, [], 96, math.pi - 1.25, math.pi + 1.25, 4, steps=5)
    p.lathe([(R - 0.12, 0.0), (R, 0.0), (R, 0.3)], "Metal", 144, smooth=False)                  # a base, com os seis motores de verdade
    p.lathe([(R - 0.12, 1.0), (R - 0.12, 0.0)], "Dark", 144)
    p.lathe([(0.0, 0.95), (R - 0.12, 1.0)], "Dark", 96)
    for x, y, vac in AB.ship_spots():
        d, length = AB.ENGINE_VAC if vac else AB.ENGINE
        X.engine(p, d, length, (x, y, 1.10), 4, vac)
        p.lathe([(0.55, 0.93), (0.46, 0.88), (0.52, 0.80), (0.42, 0.74), (0.30, 0.72)][::-1], "Foil", 32, offset=(x, y))
    AL.pins(p, 30.0)
    zc, wd, hd = 24.4, 3.6, 7.2                 # a porta do porão, em duas folhas, com as dobradiças e as travas
    for s in (-1, 1):
        a0, a1 = math.pi + s * 0.012, math.pi + s * wd / 2 / R
        p.grid([[polar(R + 0.06, a0 + (a1 - a0) * k / 8, zc - hd / 2 + hd * j / 6) for k in range(9)] for j in range(7)], "GlossWhite")
        for j in range(1, 6):
            q = zc - hd / 2 + hd * j / 6
            p.sweep([polar(R + 0.065, a0 + (a1 - a0) * k / 8, q) for k in range(9)], [0.02] * 9, "Metal", sides=8)
        p.tube(polar(R + 0.07, a1, zc - hd / 2), polar(R + 0.07, a1, zc + hd / 2), 0.05, "Metal", 14, caps=True)
        for j in range(8):
            q = zc - hd / 2 + 0.45 + (hd - 0.9) * j / 7
            p.box(polar(R + 0.09, a1, q), (0.16, 0.30, 0.34), "Accent", rotation_z=a1)
            p.box(polar(R + 0.08, math.pi + s * 0.03, q), (0.07, 0.10, 0.22), "Metal", rotation_z=math.pi)
        for e in (-1, 1):
            p.sweep([polar(R + 0.06, a0 + (a1 - a0) * k / 8, zc + e * hd / 2) for k in range(9)], [0.05] * 9, "Metal", sides=10)
    X.hatch(p, rr, math.pi + 0.62, 32.0, 1.05, 1.70)            # a porta da tripulação
    for a in (math.pi - 0.95, math.pi + 0.95):
        X.rcs(p, rr, a, 33.2, 2.0)
        X.rcs(p, rr, a, 4.0, 2.2)
    for a in (math.pi - 0.30, math.pi + 0.30):                  # os conduítes das costas
        p.beam(polar(R + 0.05, a, 1.2), polar(R + 0.05, a, 19.6), 0.34, "Livery2", height=0.13, up=(math.cos(a), math.sin(a), 0))
        for k in range(10):
            p.beam(polar(R + 0.055, a, 2.0 + 1.85 * k), polar(R + 0.055, a, 2.14 + 1.85 * k), 0.46, "Metal", height=0.15, up=(math.cos(a), math.sin(a), 0))
    lo = shape([(0.0, 7.2), (1.8, 7.5), (4.0, 6.4), (6.6, 4.4), (9.4, 1.4)])
    hi = shape([(0.0, 26.5), (1.2, 24.2), (3.8, 18.8), (6.6, 12.6), (8.8, 7.4), (9.4, 4.4)])
    dx = lambda y: -0.022 * y * y  # noqa: E731
    for s in (-1, 1):
        # a asa: lâmina espessa na raiz, dorso branco com nervuras, barriga de telhas, bordo preto e a ponta preta
        ys = [9.4 * k / 24 for k in range(25)]
        th = lambda y, f: (0.42 - 0.034 * y) * math.sin(math.pi * min(0.985, max(0.0, 0.015 + f * 0.97))) ** 0.55  # noqa: E731
        W = lambda y, f, way, off=0.0: Vector((dx(y) + way * (th(y, f) + off), s * (R - 0.12 + y), lo(y) + (hi(y) - lo(y)) * f))  # noqa: E731
        kt = 14
        for way in (-1, 1):
            for a, b in ((0, kt), (kt, 24)):
                for f0, f1, edge in ((0.0, 0.16, "e"), (0.17, 0.90, "m"), (0.90, 1.0, "l")):        # o elevon, o miolo e o bordo de ataque
                    slot = "GlossBlack" if edge == "l" or a == kt or way > 0 else "GlossWhite"
                    if way > 0 and edge != "l":
                        slot = "Dark"
                    p.grid([[W(y, f0 + (f1 - f0) * q / 8, way) for q in range(9)] for y in ys[a:b + 1]], slot)
            for y in (1.7, 3.3, 4.9, 5.483, 7.1, 8.5) if way < 0 else (5.483,):         # nervuras e o corte da dobra
                p.sweep([W(y, 0.17 + 0.73 * q / 10, way, 0.004) for q in range(11)], [0.035 if y == 5.483 else 0.014] * 11, "Metal", sides=8)
            for f in (0.40, 0.65) if way < 0 else ():
                p.sweep([W(9.0 * q / 16 + 0.2, f, way, 0.004) for q in range(17)], [0.012] * 17, "Metal", sides=8)
        for way in (-1, 1):
            p.sweep([W(y, 0.165, way, -0.02) for y in ys], [0.11 - 0.003 * k for k in range(25)], "Dark", sides=8)
        hexa = 0.34                             # as telhas da barriga da asa
        for j in range(70):
            for i in range(20):
                y, zz = 0.35 + (i + 0.5 * (j % 2)) * math.sqrt(3) * hexa, 0.6 + j * 1.5 * hexa
                q = []
                for k in range(6):
                    yy, zk = y + hexa * 0.94 * math.cos(TAU * (k + 0.5) / 6), zz + hexa * 0.94 * math.sin(TAU * (k + 0.5) / 6)
                    if not 0.05 < yy < 9.3:
                        break
                    f = (zk - lo(yy)) / (hi(yy) - lo(yy))
                    if not (0.18 < f < 0.89 or 0.01 < f < 0.15):
                        break
                    q.append(W(yy, f, 1, 0.022))
                if len(q) == 6:
                    p.quad(q, "GlossBlack", normal=(1, 0, 0), panel=rng.random())
        p.tube((0, s * (R + 0.10), 7.4), (0, s * (R + 0.10), 25.4), 0.30, "GlossSilver", 28, caps=True)         # a dobradiça da raiz, com as carenagens
        for k in range(7):
            q = 8.4 + 2.6 * k
            p.tube((0, s * (R + 0.10), q - 0.45), (0, s * (R + 0.10), q + 0.45), 0.44, "GlossWhite" if k % 2 else "GlossBlack", 28, caps=True)
        for y in (2.2, 4.4, 7.0):               # as carenagens dos atuadores do elevon
            c = W(y, 0.17, -1)
            p.sweep([c + Vector((0, 0, 1.3)), c + Vector((-0.14, 0, 0.5)), c + Vector((-0.12, 0, -0.5)), c + Vector((0, 0, -1.2))], [0.03, 0.16, 0.14, 0.03], "GlossWhite" if y < 5 else "GlossBlack", sides=14)
        a = math.radians(180 - s * 38)          # a cauda em V, com o leme
        o, t = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
        tl, tu = shape([(0.0, 1.3), (3.0, 0.5), (3.9, 0.2)]), shape([(0.0, 10.2), (2.6, 5.4), (3.9, 2.7)])
        V = lambda y, f, way: o * (R - 0.15 + y) + t * way * (0.24 - 0.04 * y) * math.sin(math.pi * min(0.985, 0.015 + 0.97 * f)) ** 0.55 + Vector((0, 0, tl(y) + (tu(y) - tl(y)) * f))  # noqa: E731
        for way in (-1, 1):
            for y0, y1, tip in ((0.0, 2.75, False), (2.75, 3.9, True)):
                for f0, f1, slot in ((0.0, 0.24, "Livery"), (0.26, 0.90, "GlossWhite"), (0.90, 1.0, "GlossBlack")):
                    p.grid([[V(y0 + (y1 - y0) * j / 6, f0 + (f1 - f0) * q / 6, way) for q in range(7)] for j in range(7)], "GlossBlack" if tip else slot)
            for y in (0.9, 1.8, 2.75):
                p.sweep([V(y, 0.26 + 0.64 * q / 8, way) for q in range(9)], [0.018] * 9, "Metal", sides=8)
            p.sweep([V(3.9 * q / 8, 0.25, way) for q in range(9)], [0.03] * 9, "Dark", sides=8)
        p.beam(o * (R + 0.02) + Vector((0, 0, 1.2)), o * (R + 0.02) + Vector((0, 0, 10.3)), 0.60, "GlossSilver", height=0.16, up=o)
    p.bm.verts.ensure_lookup_table()
    for v in p.bm.verts[first:]:                # por fim, o nariz se curva, com tudo o que está nele
        if v.co.z > 31.0:
            v.co.x += bend(min(v.co.z, H))


# --- As naves grandes (21/12/2026) --------------------------------------------------------------------------------------------------------------------

def lying(p, length, height, build):
    """Desenha `build` com o eixo em Z local (a cauda em z = 0) e deita a nave: o nariz para +X, e o lado +X local (a barriga) para baixo. `height`:
    a altura do eixo sobre o chão, nos apoios."""
    p.transformed(Matrix.Translation((-length / 2, 0.0, height)) @ Matrix.Rotation(math.pi / 2, 4, "Y"), build)


def stand(p, z, a, r, h):
    """Um apoio de exposição sob a barriga (+X local): o pé com a sapata, até o chão, a `h` do eixo."""
    c = Vector(polar(r - 0.05, a, z))
    end = Vector((h, c.y, z))
    X.strut(p, c, end, 0.09)
    p.transformed(Matrix.Translation(end) @ Matrix.Rotation(-math.pi / 2, 4, "Y"), lambda: solid_lathe(p, [(0.0, 0.0), (0.5, 0.0), (0.5, 0.10), (0.0, 0.12)], "Metal", 24))


def capivara(p):
    """O rebocador da Lua, que mora no espaço: o barril de tanques, o dorso com três encaixes onde as outras naves se prendem, o focinho com o
    encaixe de acoplamento, os olhos (as câmeras), as orelhas (as antenas), as narinas (os jatos), e os quatro motores atrás."""
    rng = B.seeded("capivara")
    L, R = 16.3, 3.4
    rr = shape([(0.0, 2.3), (0.7, 3.25), (1.7, R), (12.4, R), (14.0, 3.05), (15.5, 2.15), (16.3, 1.0)])
    up = math.pi                                # o dorso fica em −X local (para cima, deitada)

    def build():
        p.lathe([(rr(1.7 * k / 16), 1.7 * k / 16) for k in range(17)], "Body", 128)       # a traseira curva, lisa, desde a placa dos motores: os rebites da pele ficavam no ar
        X.skin(p, rr, 1.7, 15.2, "Body", rng, 0.9, [(6.4, 7.5, "Livery"), (6.2, 6.4, "Accent"), (7.5, 7.7, "Accent")], 128, vertical=10)
        X.blanket(p, rr, 1.2, 13.6, rng, "Foil", 16, 4, 0.02, -1.0, 1.0)            # a barriga, de manta
        for z in (1.9, 4.6, 9.6, 12.3):          # as cintas, só onde o casco é reto: na curva, os parafusos ficavam no ar
            X.ring(p, rr, z, 0.10, 0.04, "Metal", 128, 48)
        p.lathe([(rr(15.2), 15.2), (rr(15.9), 15.9), (1.0, 16.3)], "GlossBlack", 96)
        p.lathe([(1.0, 16.3), (0.0, 16.3)], "Metal", 48)
        X.dock(p, 16.3, 0.62)
        for a in (up - 0.62, up + 0.62):        # os olhos
            X.window(p, rr, a, 14.7, 0.30, "GlossBlack")
        for a in (up - 0.40, up + 0.40):        # as orelhas
            turn = Matrix.Rotation(a, 4, "Z") @ Matrix.Rotation(math.radians(55), 4, "Y")          # o mastro sai do casco para fora, inclinado para a frente
            foot = Vector(polar(rr(14.4) - 0.04, a, 14.4))                 # o pé do mastro, dentro do casco
            X.dish(p, Matrix.Translation(foot + turn.to_3x3() @ Vector((0, 0, 0.35))) @ turn, 0.40, 0.35)      # depois do berço da frente
        for a in (-0.55, 0.55, up - 1.2, up + 1.2):     # as narinas: os jatos do focinho
            X.rcs(p, rr, a, 15.0, 1.3)
        for k in range(4):                      # os jatos de trás
            X.rcs(p, rr, TAU * (k + 0.5) / 4, 2.4, 1.6)
        p.lathe([(2.3, 0.0), (1.9, 0.0)], "Metal", 96)            # a traseira, com os quatro motores
        p.lathe([(1.9, 0.0), (1.9, 0.35), (0.0, 0.40)], "Dark", 96)
        for k in range(4):
            a = TAU * (k + 0.5) / 4
            X.engine(p, 1.25, 1.9, (1.15 * math.cos(a), 1.15 * math.sin(a), 0.38), 4, True)        # a cabeça do motor encostada na placa de trás
        for k, z in enumerate((3.4, 7.8, 12.0)):        # o dorso: três encaixes, cada um num berço com as travas
            def cradle():
                p.box((0.38, 0.0, 0.0), (0.20, 2.6, 3.4), "Metal")
                for y in (-1.15, -0.4, 0.4, 1.15):           # os pés do berço, até o casco curvo
                    for dz in (-1.5, 1.5):
                        drop = R - math.sqrt(max(0.0, R * R - y * y))
                        p.box((0.14 - drop / 2, y, dz), (0.48 + drop, 0.16, 0.16), "Metal")
                for y in (-1.15, 1.15):
                    for dz in (-1.5, 1.5):
                        p.box((0.60, y, dz), (0.30, 0.30, 0.25), "Accent")
                p.transformed(Matrix.Translation((0.48, 0.0, 0.0)) @ Matrix.Rotation(math.pi / 2, 4, "Y"), lambda: X.dock(p, 0.0, 0.55))
            X.on(p, rr, up, z, cradle)
        for s in (-1, 1):                       # os corrimãos do dorso
            X.handrail(p, [polar(rr(z) + 0.01, up + s * 0.55, z) for z in (2.4, 6.0, 9.6, 13.2)], X.radial, off=0.07)
        for s in (-1, 1):                       # os radiadores abertos, de lado, e os painéis em leque, atrás
            a = s * math.pi / 2
            for k in range(3):
                z0, z1 = 4.8 + k * 2.8, 7.4 + k * 2.8
                y0, y1 = s * (R + 0.2), s * (R + 5.6)
                p.box((0.0, (y0 + y1) / 2, (z0 + z1) / 2), (0.07, abs(y1 - y0), z1 - z0 - 0.1), "GlossWhite")
                for q in range(1, 8):
                    y = y0 + (y1 - y0) * q / 8
                    p.box((0.05, y, (z0 + z1) / 2), (0.03, 0.05, z1 - z0 - 0.1), "Metal")
                p.box((0.0, s * (R + 0.05), (z0 + z1) / 2), (0.25, 0.40, z1 - z0), "Accent")          # a dobradiça, presa ao casco
            p.tube(polar(R - 0.15, a, 1.8), polar(R + 0.75, a, 1.8), 0.13, "Accent", 20, caps=True)      # o ombro do leque, preso ao casco
            X.fan_wing(p, X.wing_matrix(polar(R - 0.05, a, 1.8), s, 0.0), rng, 2.8)
        for z in (3.6, 11.6):                   # os apoios da exposição
            for s in (-1, 1):
                stand(p, z, s * 0.7, R, R + 1.1)
    lying(p, L, R + 1.1 + 0.12, build)


def croc_hull(p, length, half, top, bottom, rng, rows=60, cols=48, power=2.6):
    """O casco de jacaré, deitado: um corpo achatado, de seção quase retangular (uma superelipse), com a barriga de telhas pretas (+X local) e o
    dorso branco (−X local). `half(z)`, `top(z)` e `bottom(z)`: a meia largura e as alturas do dorso e da barriga. Devolve at(z, t), o ponto da
    pele no ângulo t (0 na barriga, π no dorso)."""
    def at(z, t, off=0.0):
        c, s_ = math.cos(t), math.sin(t)
        e = 2.0 / power
        x = (bottom(z) if c > 0 else top(z)) * math.copysign(abs(c) ** e, c)
        y = half(z) * math.copysign(abs(s_) ** e, s_)
        n = Vector((x / max(0.05, (bottom(z) if c > 0 else top(z))) ** 2, y / max(0.05, half(z)) ** 2, 0)).normalized() if (x or y) else Vector((1, 0, 0))
        return Vector((x, y, z)) + n * off
    zs = [length * k / rows for k in range(rows + 1)]
    for t0, t1, slot in ((-math.pi / 2, math.pi / 2, "Dark"), (math.pi / 2, 3 * math.pi / 2, "GlossWhite")):
        p.grid([[at(z, t0 + (t1 - t0) * j / (cols // 2)) for j in range(cols // 2 + 1)] for z in zs], slot)
    for i in range(1, rows - 1):                # as telhas da barriga
        for j in range(1, cols // 2 - 1):
            za, zb = zs[i] + 0.05, zs[i + 1] - 0.05
            ta, tb = -math.pi / 2 + math.pi * j / (cols // 2) + 0.02, -math.pi / 2 + math.pi * (j + 1) / (cols // 2) - 0.02
            p.quad([at(za, ta, 0.012), at(za, tb, 0.012), at(zb, tb, 0.012), at(zb, ta, 0.012)], "GlossBlack", normal=(math.cos((ta + tb) / 2), math.sin((ta + tb) / 2), 0), panel=rng.random())
    tip = Vector((0.0, 0.0, length + 0.25))     # a ponta do focinho, fechada
    ring = [at(length, TAU * j / cols) for j in range(cols + 1)]
    p.grid([ring, [tip] * (cols + 1)], "GlossBlack")
    return at


CROC_SPOTS = []                                     # as janelas e as placas do casco já feitas, para a conferência de que uma não atravessa a outra


def croc_crossings(label, gap=0.08):
    """As janelas que atravessam uma placa da couraça: a distância do centro da janela a um ponto da base da placa menor que o raio mais `gap`.
    Esvazia a lista para a próxima nave."""
    wins = [s for s in CROC_SPOTS if s[0] == "janela"]
    plates = [s for s in CROC_SPOTS if s[0] == "placa"]
    for _, c, r, z in wins:
        for _, pts, pz in plates:
            if min((q - c).length for q in pts) < r + gap:
                print(f"COLIDE;{label};janela em z {z:.1f} m e placa em z {pz:.1f} m")
                break
    CROC_SPOTS.clear()


def croc_window(p, at, z, t, r):
    """Uma janela no casco achatado, virada para fora da pele de verdade (e não do eixo), com o aro e o vidro."""
    n = (at(z, t, 0.2) - at(z, t, 0.0)).normalized()
    c = at(z, t, 0.0) + n * (0.012 + r * r / 3.0)     # o casco é curvo, e o vidro, plano: sobe o bastante para a borda não afundar
    CROC_SPOTS.append(("janela", at(z, t, 0.0), r, z))
    p.transformed(Matrix.Translation(c) @ n.to_track_quat("Z", "Y").to_matrix().to_4x4(), lambda: (solid_lathe(p, [(r, -0.06), (r, 0.03), (r * 0.8, 0.03), (r * 0.77, 0.01)], "Metal", 32),
                                                                                         p.lathe([(r * 0.77, 0.01), (0.0, 0.02)], "Glass", 32)))


def croc_plate(p, at, z, t, dz, dt, h, slot):
    """Uma placa da couraça: um tronco de pirâmide sobre a pele, com o topo `h` acima dela."""
    base = [at(z - dz, t - dt), at(z - dz, t + dt), at(z + dz, t + dt), at(z + dz, t - dt)]
    CROC_SPOTS.append(("placa", [at(z + dz * (i / 4 - 1), t + dt * (j / 4 - 1)) for i in range(9) for j in range(9)], z))
    topp = [at(z - dz * 0.7, t - dt * 0.6, h), at(z - dz * 0.7, t + dt * 0.6, h), at(z + dz * 0.7, t + dt * 0.6, h), at(z + dz * 0.7, t - dt * 0.6, h)]
    c = sum(base, Vector()) / 4
    up = (sum(topp, Vector()) / 4 - c).normalized()
    p.quad(topp, slot, normal=up)
    for k in range(4):
        a, b = base[k], base[(k + 1) % 4]
        out = ((a + b) / 2 - c).normalized() + up * 0.5
        p.quad([a, b, topp[(k + 1) % 4], topp[k]], "Metal" if slot != "Metal" else "Dark", normal=out)


def croc_eyes(p, at, z, t, r=0.7):
    """Os olhos: duas cúpulas de observação no alto da cabeça, com a moldura e as nervuras."""
    for s in (-1, 1):
        c = at(z, math.pi + s * t, -0.02)
        p.transformed(Matrix.Translation(c) @ Matrix.Rotation(-math.pi / 2, 4, "Y"), lambda: (solid_lathe(p, [(0.0, -0.7), (r, -0.7), (r, 0.22)], "Metal", 48),       # a base entra no casco curvo
                                                                                          p.lathe([(r, 0.22), (r * 0.8, 0.5), (r * 0.45, 0.66), (0.0, 0.72)], "Glass", 48),
                                                                                          [p.sweep([polar(r, TAU * q / 6, 0.22), polar(r * 0.47, TAU * q / 6, 0.65), (0, 0, 0.72)], [0.025] * 3, "Metal", sides=6) for q in range(6)]))


def jacare_acu(p):
    """Jacaré-açu: a nave da viagem a Marte, para seis, um corpo só, comprido e baixo, que fica em órbita e nunca pousa: quem desce é o Teiú,
    que viaja preso a ela. As placas das costas são os tanques de água, que protegem da
    radiação; a barriga de telhas a protege ao frear de raspão na atmosfera de Marte, na chegada; o focinho achatado tem as cúpulas de observação (os olhos); as patas são os
    painéis solares, abertos dos lados; e a cauda afina até os motores."""
    rng = B.seeded("jacare-acu")
    L = 42.0
    half = shape([(0.0, 1.6), (3.0, 2.6), (8.0, 3.7), (14.0, 3.9), (30.0, 3.9), (35.0, 3.2), (39.5, 1.9), (42.0, 0.4)])
    top = shape([(0.0, 1.4), (3.0, 1.9), (8.0, 2.5), (14.0, 2.7), (30.0, 2.7), (34.0, 2.2), (39.0, 1.2), (42.0, 0.3)])
    bottom = shape([(0.0, 1.0), (4.0, 1.4), (10.0, 1.6), (30.0, 1.6), (36.0, 1.2), (42.0, 0.25)])

    def build():
        at = croc_hull(p, L, half, top, bottom, rng)
        for k in range(15):                     # a couraça: a crista do meio e duas fileiras de cada lado
            z = 6.0 + k * 1.75
            if z > 31.0:
                break
            croc_plate(p, at, z, math.pi, 0.75, 0.16, 0.45 if k % 2 else 0.35, "Accent" if k % 3 == 0 else "GlossWhite")
            for s in (-1, 1):
                croc_plate(p, at, z + 0.85, math.pi + s * 0.55, 0.72, 0.20, 0.28, "GlossWhite")
                croc_plate(p, at, z, math.pi + s * 1.05, 0.70, 0.17, 0.18, "Body" if k % 2 else "GlossWhite")
        for k in range(5):                      # na cauda, a crista dupla que afina até os motores
            z = 1.4 + k * 1.0
            for s in (-1, 1):
                croc_plate(p, at, z, math.pi + s * 0.30, 0.42, 0.18, 0.30 - 0.03 * k, "GlossWhite")
        croc_eyes(p, at, 34.5, 0.42)
        for s in (-1, 1):                       # a cabine: as janelas dos lados da cabeça e a faixa da empresa
            for k in range(5):                  # começam depois da última placa da fileira de baixo, que acaba em z 31,2 m
                croc_window(p, at, 31.9 + k * 0.9, math.pi / 2 * s + s * 0.55, 0.30)
            p.grid([[at(z, math.pi / 2 * s + s * q, 0.012) for q in (0.80, 0.86, 0.92)] for z in (14.0 + 16.0 * k / 20 for k in range(21))], "Livery")
            n = at(41.4, math.pi + s * 0.5, 0.0)          # as narinas: os jatos da ponta, saindo de dentro do casco
            p.tube(n + Vector((0.15, 0, 0)), n + Vector((-0.30, s * 0.08, 0.10)), 0.10, "Metal", 12, caps=True)
        p.lathe([(1.25, 0.0), (0.0, 0.0)], "Dark", 48)    # a cauda, com os três motores
        for k in range(3):
            a = TAU * k / 3 + math.pi / 2
            X.engine(p, 1.3, 2.0, (0.55 * math.cos(a), 0.55 * math.sin(a), 0.0), 4, True)
        for z in (11.0, 25.0):                  # as patas: os painéis solares, que saem de um ombro dos lados e se abrem para baixo e para trás
            for s in (-1, 1):
                sh = at(z, math.pi / 2 * s, 0.0)
                p.transformed(Matrix.Translation(sh) @ Matrix.Rotation(-s * math.pi / 2, 4, "X") @ Matrix.Rotation(math.pi / 2, 4, "Y"), lambda: solid_lathe(p, [(0.0, -0.05), (0.45, -0.05), (0.45, 0.35), (0.0, 0.40)], "Accent", 32))
                X.folding_wing(p, X.wing_matrix(sh + Vector((0, s * 0.35, 0)), s, -12.0), rng, 2.2, 1.8, 3)
        for z in (5.0, 20.0, 33.0):             # os apoios da exposição
            for s in (-1, 1):
                c = at(z, s * 0.75, -0.05)
                p.tube(c, (2.6, c.y, z), 0.09, "Metal", 16, caps=True)
                p.transformed(Matrix.Translation((2.6, c.y, z)) @ Matrix.Rotation(-math.pi / 2, 4, "Y"), lambda: solid_lathe(p, [(0.0, 0.0), (0.5, 0.0), (0.5, 0.10), (0.0, 0.12)], "Metal", 24))
        croc_crossings("Jacaré-açu")
    lying(p, L, 2.6 + 0.12, build)


def teiu(p, landed=True):
    """Teiú: a nave de pouso do Jacaré-açu, para seis. Viaja presa a ele, desce em Marte e traz a tripulação de volta à órbita, até ele. Desce de barriga, com o escudo de telhas, e pousa nas
    quatro patas curtas, abertas para os lados, com os motores de pouso nos ombros. Sobe de volta com o motor da cauda. `landed`: deitada no chão, com as patas abertas e a escada; senão,
    no sistema da nave (a cauda em z = 0, a barriga em +X), com as patas recolhidas rentes ao casco, como na viagem."""
    rng = B.seeded("teiu")
    L = 19.0
    half = shape([(0.0, 1.6), (2.0, 2.8), (6.0, 3.4), (13.0, 3.4), (16.5, 2.4), (19.0, 0.3)])
    top = shape([(0.0, 1.3), (2.0, 2.0), (6.0, 2.5), (13.0, 2.5), (16.5, 1.7), (19.0, 0.25)])
    bottom = shape([(0.0, 0.9), (3.0, 1.3), (13.0, 1.4), (17.0, 1.0), (19.0, 0.2)])
    ground = bottom(9.0) + 1.6                  # as patas deixam a barriga a 1,6 m do chão

    def build():
        at = croc_hull(p, L, half, top, bottom, rng, 40, 40)
        for k in range(8):                      # a couraça, mais curta
            z = 3.5 + k * 1.5
            croc_plate(p, at, z, math.pi, 0.62, 0.15, 0.32 if k % 2 else 0.26, "Accent" if k % 3 == 0 else "GlossWhite")
            for s in (-1, 1):
                croc_plate(p, at, z + 0.7, math.pi + s * 0.6, 0.6, 0.18, 0.2, "GlossWhite")
        croc_eyes(p, at, 15.0, 0.42, 0.55)
        for s in (-1, 1):
            for k in range(4):                  # as janelas da cabine
                croc_window(p, at, 12.5 + k * 0.9, math.pi / 2 * s + s * 0.55, 0.28)
            p.grid([[at(z, math.pi / 2 * s + s * q, 0.012) for q in (0.80, 0.86, 0.92)] for z in (4.0 + 8.0 * k / 12 for k in range(13))], "Livery")
        hz = 9.0                                # a porta, do lado +Y, com a escada que desce até o chão
        c = at(hz, math.pi / 2 + 0.3, 0.01)
        p.box(c + Vector((0, 0.03, 0)), (1.6, 0.06, 1.1), "Accent")
        p.box(c + Vector((0, 0.07, 0)), (1.4, 0.04, 0.95), "GlossWhite")
        foot = Vector((ground, c.y + 1.6, hz))
        for dz in (-0.45, 0.45) if landed else ():
            p.tube(c + Vector((0.4, 0.05, dz)), foot + Vector((0, 0, dz)), 0.04, "Metal", 10, caps=True)
        for k in range(1, 8) if landed else ():
            q = (c + Vector((0.4, 0.05, 0))).lerp(foot, k / 8)
            p.tube(q + Vector((0, 0, -0.45)), q + Vector((0, 0, 0.45)), 0.025, "Metal", 8, caps=True)
        p.lathe([(1.1, 0.0), (0.0, 0.0)], "Dark", 48)     # a cauda, com o motor da subida
        X.engine(p, 1.6, 2.2, (0.0, 0.0, 0.0), 4, True)
        for z in (4.5, 14.0):                   # as patas: o ombro com o motor de pouso, a coxa que sai de lado e a canela até a sapata
            for s in (-1, 1):
                sh = at(z, math.pi / 2 * s, -0.05)
                knee = sh + Vector((-0.6, s * 2.0, 0.0))
                foot = Vector((ground - 0.12, sh.y + s * 2.9, z))
                if not landed:                  # a coxa deita para a cauda, e a canela volta para o ombro, por fora dela
                    knee, foot = sh + Vector((-0.55, s * 0.42, -2.1)), sh + Vector((0.45, s * 0.62, -0.95))
                X.strut(p, sh, knee, 0.16)
                X.strut(p, knee, foot, 0.13)
                X.strut(p, sh + Vector((0.9, 0, 0)), knee + Vector((0.25, -s * (0.3 if landed else 0.12), 0)), 0.08)
                X.joint(p, knee, (0, 0, 1), 0.22, 0.18)
                p.transformed(Matrix.Translation(foot + Vector((0.12, 0, 0))) @ Matrix.Rotation(-math.pi / 2, 4, "Y"), lambda: X.foot(p, (0, 0, 0), 0.6))     # a sapata deitada no chão
                pod = sh + Vector((-0.2, s * 0.30, 0.0))       # a nacele do motor de pouso, no ombro, com o motor saindo por baixo dela
                p.tube(pod, pod + Vector((1.0, 0, 0)), 0.5, "GlossWhite", 32, caps=True)
                p.tube(pod + Vector((0.55, 0, 0)), pod + Vector((0.65, 0, 0)), 0.52, "Accent", 32, caps=True)
                X.engine(p, 0.5, 0.7, pod + Vector((0.96, 0, 0)), 4, True, Matrix.Rotation(-math.pi / 2, 4, "Y"))
        croc_crossings("Teiú")
    if landed:
        lying(p, L, ground, build)
    else:
        build()

SETS = {
    "lua": (("Tatu", tatu, 11.5), ("Jabuti", jabuti, 15.0), ("Quero-quero Lunar", quero_quero_lunar, 8.6), ("Caranguejeira", caranguejeira, 15.6)),
    "orbita": (("Saúva", sauva, 17.6), ("Arraia", arraia, 16.0)),
    "albatroz": (("Nave atual", albatroz_atual, 22.0), ("Nave nova, barriga", albatroz_novo, 29.0), ("Nave nova, costas", albatroz_novo, 29.0)),
    "grandes": (("Capivara", capivara, 24.0), ("Jacaré-açu", jacare_acu, 46.0), ("Teiú", teiu, 24.0)),
}


# --- Imagens ------------------------------------------------------------------------------------------------------------------------------------

def check():
    """O Jabuti dentro da ponta do Guará: o módulo de serviço no adaptador, e o casco sob a capa."""
    h, r, _ = GU.PARTS["ShipAdapter"]
    hc, rb, rt = GU.PARTS["EscapeCover"]
    inner = r * (1 - 0.055 / 0.6)
    z0 = JABUTI_BELL + JABUTI_SM
    low = h + 0.10 - z0                         # o casco começa logo acima do adaptador
    f = shape(JABUTI)
    gaps = [(inner + (0.30 - inner) * (z + 0.10) / (hc - 0.4)) - (f(z) + (0.09 if z > 0.34 else 0.0)) for z in (2.95 * k / 60 for k in range(61))]
    top = 0.10 + 2.95 + 0.40
    gaps.append(inner + (0.30 - inner) * top / (hc - 0.4) - 0.62)
    print(f"Jabuti no Guará: {low:.2f} m de folga embaixo, {inner - 2.08:.2f} m em volta do serviço e {min(gaps):.2f} m sob a capa")


LYING = ("Capivara", "Jacaré-açu", "Teiú")                  # as naves desenhadas deitadas, que o conjunto mostra de lado

CLOSE = {                       # câmera e alvo relativos à nave, lente e giro: o close de cada uma
    "Tatu": [("tatu", (9.5, -5.2, 5.2), (0.0, 0.0, 2.5), 40, 0)],
    "Jabuti": [("jabuti", (15.5, -8.0, 7.0), (0.0, 0.0, 3.9), 36, 0), ("jabuti_painel", (4.8, 2.2, 3.6), (0.0, 4.6, 2.3), 34, 0)],
    "Quero-quero Lunar": [("quero_lunar", (10.5, -5.2, 5.4), (0.0, 0.0, 2.9), 42, 0)],
    "Caranguejeira": [("caranguejeira", (21.0, -2.6, 7.6), (0.0, 0.0, 4.6), 38, 0)],
    "Saúva": [("sauva", (17.0, -8.0, 8.0), (0.0, 0.0, 5.4), 36, 0), ("sauva_painel", (5.2, 2.6, 4.4), (0.0, 4.9, 2.9), 34, 0)],
    "Arraia": [("arraia", (12.5, -9.0, 5.2), (0.3, 0.0, 2.0), 34, 0), ("arraia_costas", (-11.5, -9.0, 6.2), (-0.8, 0.0, 2.2), 34, 0)],
    "Capivara": [("capivara", (16.0, -16.0, 9.0), (0.0, 0.0, 3.6), 34, 0), ("capivara_dorso", (-2.0, -9.0, 10.5), (2.0, 0.0, 7.6), 34, 0)],
    "Jacaré-açu": [("jacare_acu", (26.0, -24.0, 12.0), (0.0, 0.0, 3.0), 34, 0), ("jacare_acu_cabeca", (22.0, -9.0, 8.0), (15.0, 0.0, 3.6), 34, 0), ("jacare_acu_costas", (2.0, -10.0, 10.0), (0.0, 0.0, 5.4), 34, 0)],
    "Teiú": [("teiu", (15.0, -14.0, 7.0), (0.0, 0.0, 3.0), 34, 0), ("teiu_pata", (6.0, -9.0, 3.0), (-4.5, -4.0, 1.6), 34, 0)],
    "Nave nova, barriga": [("albatroz_asas", (44.0, -32.0, 24.0), (0.0, 0.0, 15.5), 34, 0), ("albatroz_costas", (-50.0, -30.0, 30.0), (0.0, 0.0, 19.0), 34, 0), ("albatroz_nariz", (-17.0, -11.0, 37.0), (0.0, 0.0, 35.5), 34, 0), ("albatroz_base", (-24.0, -15.0, 8.0), (0.0, 0.0, 7.5), 34, 0), ("albatroz_telhas", (17.0, -10.0, 20.0), (1.0, -2.5, 17.0), 34, 0)],
}


def render(name):
    artlib.reset_scene()
    G.use(G.P.SMALL)
    items = SETS[name]
    span = sum(w for *_, w in items)
    shown, y, tall, rows, made = [], -span / 2, 0.0, [], {}
    for label, make, wide in items:
        if make not in made:
            part = artlib.Part(label)
            make(part)
            for c, size, slot in encaixe.floating(part):         # a conferência de encaixe vale também para o estudo
                print(f"SOLTA;{label};{slot};{100 * size:.0f} cm;({c.x:.2f}, {c.y:.2f}, {c.z:.2f})")
            made[make] = part.build(mirror_y=K.FBX_MIRROR_Y)
        obj = made[make]
        vs = [v.co for v in obj.data.vertices]
        print(f"{label}: {artlib.triangle_count(obj)} triângulos")
        top, w = max(v.z for v in vs), max(v.y for v in vs) - min(v.y for v in vs)
        print(f"{label}: {top:.1f} m de altura, {w:.1f} m de largura, {max(v.x for v in vs) - min(v.x for v in vs):.1f} m de fundo")
        if obj in shown:                        # a mesma nave de novo, de outro lado
            obj = bpy.data.objects.new(label, obj.data)
            bpy.context.scene.collection.objects.link(obj)
        yc = y + wide / 2
        obj.location.y = -yc if K.FBX_MIRROR_Y else yc
        obj.rotation_euler.z = {"Arraia": math.radians(-32), "Nave nova, barriga": math.radians(-28), "Nave nova, costas": math.radians(150), "Nave atual": math.radians(-28),
                                "Capivara": math.radians(90), "Jacaré-açu": math.radians(90), "Teiú": math.radians(90)}.get(label, 0.0)
        shown.append(obj)
        rows.append((label, yc))
        tall = max(tall, top)
        y += wide
    part = artlib.Part("regua")                 # uma pessoa de 1,75 m
    part.box((0.0, 0.0, 0.875), (0.35, 0.5, 1.75), "GlossRed")
    ruler = part.build()
    ruler.location.y = -(-span / 2 - 0.6)
    shoot = B.review_scene([], sun_yaw=50.0)
    ground = bpy.data.objects["Ground"]
    ground.data.materials[0].node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.36, 0.36, 0.36, 1)
    wide = max(span + 3.0, tall * 1.25 * 1.6)
    d = wide * 2.2
    shoot(B.OUT / f"conceito_naves_{name}.png", (d, -d * 0.10, tall * 0.5 + d * 0.16), (0.0, 0.0, tall * 0.46), 36 * d / wide * 0.98)
    def mark(which):                            # onde fica cada nome na imagem, em frações, para a legenda
        bpy.context.view_layer.update()
        for label, yc in rows:
            q = world_to_camera_view(bpy.context.scene, bpy.context.scene.camera, Vector((0.0, -yc if K.FBX_MIRROR_Y else yc, 0.0)))
            print(f"LEGENDA;{name};{which};{label};{q.x:.4f};{1 - q.y:.4f}")
    mark("cor")
    for (label, yc), obj in zip(rows, shown):   # os closes, com a nave sozinha
        turn = obj.rotation_euler.z
        for o in shown + [ruler]:
            o.hide_render = o is not obj
        obj.rotation_euler.z = 0.0
        for tag, eye, aim, lens, _ in CLOSE.get(label, ()):
            shoot(B.OUT / f"conceito_nave_{tag}.png", (eye[0], eye[1] + yc, eye[2]), (aim[0], aim[1] + yc, aim[2]), lens)
        obj.rotation_euler.z = turn
        for o in shown + [ruler]:
            o.hide_render = False
    cam = bpy.context.scene.camera.data
    cam.type, cam.ortho_scale = "ORTHO", wide
    ground.hide_render = True
    black = bpy.data.materials.new("Silhueta")
    black.use_nodes = True
    bsdf = black.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.0, 0.0, 0.0, 1)
    bsdf.inputs["Specular IOR Level"].default_value = 0.0
    bpy.context.view_layer.material_override = black
    back = bpy.context.scene.world.node_tree.nodes["Background"].inputs
    back["Color"].default_value, back["Strength"].default_value = (1, 1, 1, 1), 1.0
    bpy.data.objects["Sun"].hide_render = True
    bpy.context.scene.view_settings.view_transform = "Standard"
    for o, (label, _) in zip(shown, rows):
        if label not in LYING:                  # as deitadas ficam de lado, para a silhueta mostrar o comprimento
            o.rotation_euler.z = 0.0
    shoot(B.OUT / f"conceito_naves_{name}_silhueta.png", (d, 0.0, tall * 0.5), (0.0, 0.0, tall * 0.5), 50)
    mark("silhueta")


if __name__ == "__main__":
    only = next((a.split("=")[1].split(",") for a in sys.argv if a.startswith("--conjunto=")), list(SETS))
    B.OUT.mkdir(parents=True, exist_ok=True)
    check()
    for c in only:
        render(c)
