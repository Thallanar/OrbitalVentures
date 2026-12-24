"""Gera as peças da Arraia, o avião espacial do turismo (SM_Arraia_*), e o braço da tripulação da plataforma do Tucano (SM_LaunchPad_Tucano_CrewArm),
e exporta um FBX por peça em Intermediate/Art/.

    blender -b -P Tools/Art/build_arraia.py               # só os FBX
    blender -b -P Tools/Art/build_arraia.py -- --review   # FBX e Intermediate/Art/Imagens/revisao/naves/arraia/review_arraia_*.png (--shots=a,b escolhe)

Confere os elevons, o trem e a porta se movendo, e a Arraia no Tucano 2, na plataforma, com os braços da torre recolhendo. O desenho vem do estudo de
20/12/2026 (build_ship_concepts.py), feito no sistema dele e levado ao da peça. Medidas em arraia_params.py; regras em docs/Arte/ContratoDeModelagem.md,
seção Arraia.
"""

import math
import sys
from pathlib import Path

import bpy
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import arraia_params as P  # noqa: E402
import artlib  # noqa: E402
import build_gaviao as GV  # noqa: E402
import chute_motion as CM  # noqa: E402
import encaixe  # noqa: E402
import build_hangar as B  # noqa: E402
import build_rocket_parts as G  # noqa: E402
import build_tucano as TB  # noqa: E402
import kestrel9_params as K  # noqa: E402
import launchpad_levels_params as LL  # noqa: E402
import launchpad_n3 as N3  # noqa: E402
import launchpad_params as L  # noqa: E402
import ship_props as X  # noqa: E402
import tucano_params as TU  # noqa: E402
from build_kestrel9 import export  # noqa: E402
from lab_props import solid_lathe  # noqa: E402

OUT = B.OUT
TAU = 2 * math.pi
polar = X.polar
PROBLEMS = []
Tr = Matrix.Translation
MODEL = Matrix(((0, 0, -1, P.Z0), (0, 1, 0, 0), (1, 0, 0, P.LENGTH / 2), (0, 0, 0, 1)))        # do estudo para a peça (to_model)


def R(a, ax):
    return Matrix.Rotation(math.radians(a), 4, ax)


def at(u, v, top, off=0.0):
    return Vector(P.study(u, v, top, off))


def nrm(u, v, top):
    e = 0.004
    a, b = at(min(1, u + e), v, top) - at(max(0, u - e), v, top), at(u, min(1, v + e), top) - at(u, max(-1, v - e), top)
    c = a.cross(b).normalized()
    return c if c.z * (1 if top else -1) > 0 else -c


def surf(p, pts, slot, want, colors=None):
    """Uma grade virada para o lado `want(centro)`: a Unreal só desenha a frente das faces."""
    i, j = min(len(pts) // 2, len(pts) - 2), min(len(pts[0]) // 2, len(pts[0]) - 2)
    a, b, c, d = (Vector(pts[i][j]), Vector(pts[i][j + 1]), Vector(pts[i + 1][j + 1]), Vector(pts[i + 1][j]))
    if (c - a).cross(d - b).dot(Vector(want((a + c) / 2))) < 0:
        pts = [row[::-1] for row in pts]
        colors = [row[::-1] for row in colors] if colors else None
    p.grid(pts, slot, colors)


def line(p, pts, r=0.008, slot="Dark"):
    p.sweep(pts, [r] * len(pts), slot, sides=6)


# --- O corpo (no sistema do estudo) --------------------------------------------------------------------------------------------------------------

N_U, N_V = 150, 144
US = sorted({(k / N_U) ** 1.15 for k in range(N_U + 1)})
VS = sorted({math.sin(math.pi / 2 * (2 * j / N_V - 1)) for j in range(N_V + 1)})


def to_study(q):
    """Da peça para o estudo (o inverso de to_model)."""
    x, y, z = q
    return Vector((z - P.LENGTH / 2, y, P.Z0 - x))


def skin(p):
    """As duas faces do corpo e a parede da cauda."""
    for top, slot in ((True, "GlossWhite"), (False, "Dark")):
        surf(p, [[at(u, v, top) for v in VS] for u in US], slot, lambda c, t=top: Vector((0, 0, 1 if t else -1)))
    surf(p, [[at(1.0, v, True) for v in VS], [at(1.0, v, False) for v in VS]], "Dark", lambda c: Vector((-1, 0, 0)))


def wells():
    """Os vãos do trem na barriga, no estudo: (x0, x1, y0, y1)."""
    return [(z0 - P.LENGTH / 2, z1 - P.LENGTH / 2, y0, y1) for y0, y1, z0, z1 in P.wells().values()]


def tiles(p, rng):
    """As telhas da barriga, fora dos vãos do trem e dos elevons."""
    holes = wells()
    for i in range(58):
        for j in range(44):
            u0, u1 = 0.03 + 0.95 * i / 58, 0.03 + 0.95 * (i + 1) / 58
            o = 0.5 if i % 2 else 0.0
            v0, v1 = -0.95 + 1.9 * (j + o) / 44.5, -0.95 + 1.9 * (j + o + 1) / 44.5
            c = at((u0 + u1) / 2, (v0 + v1) / 2, False)
            if any(x0 < c.x < x1 and y0 < c.y < y1 for x0, x1, y0, y1 in holes):
                continue
            du, dv = (u1 - u0) * 0.04, (v1 - v0) * 0.04
            q = [at(u, v, False, 0.018) for u, v in ((u0 + du, v0 + dv), (u0 + du, v1 - dv), (u1 - du, v1 - dv), (u1 - du, v0 + dv))]
            p.quad(q[:3], "GlossBlack", normal=(0, 0, -1), panel=rng.random())
            p.quad([q[0], q[2], q[3]], "GlossBlack", normal=(0, 0, -1), panel=rng.random())
    for x0, x1, y0, y1 in holes:                # o vão: o fundo escuro e a moldura
        pts = [[Vector((x0 + (x1 - x0) * a / 6, y0 + (y1 - y0) * b / 4, 0)) for b in range(5)] for a in range(7)]
        pts = [[Vector((q.x, q.y, belly_z(q.x, q.y) - 0.012)) for q in row] for row in pts]
        surf(p, pts, "Dark", lambda c: Vector((0, 0, -1)))
        ring = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
        for (xa, ya), (xb, yb) in zip(ring, ring[1:]):
            pts = [Vector((xa + (xb - xa) * k / 8, ya + (yb - ya) * k / 8, 0)) for k in range(9)]
            line(p, [Vector((q.x, q.y, belly_z(q.x, q.y) - 0.010)) for q in pts], 0.015, "Metal")          # a moldura, abaixo das portas fechadas


def belly_z(x, y):
    """A altura da barriga no ponto (x, y) do estudo, na faixa do meio do corpo."""
    u = 0.5 - x / P.LENGTH
    for _ in range(4):                          # o x depende de u e da enflechada, que é pequena no meio
        u = 0.5 - (x + 0.9 * (abs(y) / 5.75) ** 2) / P.LENGTH
    v = max(-1.0, min(1.0, y / max(0.05, P.half(u))))
    return P.study(u, v, False)[2]


def body_study(p):
    rng = B.seeded("arraia")
    skin(p)
    for s in (0, len(VS) - 1):                  # o bordo de ataque reforçado, em segmentos
        v = VS[s]
        for k in range(0, len(US) - 1, 5):
            g = [[at(u, v * (1 - 0.05 * w), True, 0.012) for w in (1.6, 0.8, 0.0)] + [at(u, v, False, 0.012)] + [at(u, v * (1 - 0.05 * w), False, 0.012) for w in (0.8, 1.6)] for u in US[k:k + 6]]
            if len(g) > 1:
                surf(p, g, "GlossBlack", lambda c, q=v: Vector((0, q, 0)), [[(rng.random(), 0.0)] * 6] * len(g))
    tiles(p, rng)
    for k in range(1, 20):                      # as emendas das mantas do dorso
        u = 0.10 + 0.86 * k / 20
        line(p, [at(u, v * 0.93, True, 0.003) for v in VS[4:-4]], 0.006, "Metal")
    for v in (-0.72, -0.45, 0.45, 0.72):
        line(p, [at(0.30 + 0.58 * k / 90, v, True, 0.003) for k in range(91)], 0.006, "Metal")
    for s in (-1, 1):
        for k in range(26):                     # as faixas da empresa, nos ombros
            u0, u1 = 0.275 + 0.0240 * k, 0.275 + 0.0240 * (k + 1)
            pts = [[at(u0 + (u1 - u0) * a / 6, s * min(0.93, (1.86 + 0.26 * b / 8) / P.half(u0 + (u1 - u0) * a / 6)), True, 0.016) for b in range(9)] for a in range(7)]
            surf(p, pts, "Livery", lambda c: Vector((0, 0, 1)))
        for f in (0.30, 0.75):                  # as carenagens dos atuadores dos elevons, nas costas, até a dobradiça
            y = s * (P.ELEVON[0] + (P.ELEVON[1] - P.ELEVON[0]) * f)
            e = to_study(P.trailing(y))
            c = to_study(P.surface_at(y, P.trailing(y)[2] + 0.6, True))
            p.sweep([c + (c - e) * 0.3, c, c.lerp(e, 0.6) + Vector((0, 0, 0.04)), e + Vector((0.03, 0, 0.03))], [0.02, 0.07, 0.06, 0.03], "GlossWhite", sides=12)
        for k in range(9):                      # a borda de trás reforçada, na dobradiça do elevon
            y0, y1 = s * (P.ELEVON[0] + (P.ELEVON[1] - P.ELEVON[0]) * k / 9), s * (P.ELEVON[0] + (P.ELEVON[1] - P.ELEVON[0]) * (k + 1) / 9)
            p.tube(to_study(P.trailing(y0)), to_study(P.trailing(y1)), 0.035, "Metal" if k % 2 else "Dark", 12, caps=True)
    for k in range(5):                          # o para-brisa, com a moldura
        v = (k - 2) * 0.235
        c = [(0.113, v - 0.100), (0.113, v + 0.100), (0.158, v + 0.092), (0.158, v - 0.092)]
        for f, off, slot in ((1.16, 0.012, "Dark"), (1.0, 0.022, "Glass")):
            mu, mv = 0.1355, v
            p.quad([at(mu + (u - mu) * f, mv + (w - mv) * f, True, off) for u, w in c], slot, normal=(0.5, 0, 1))
    for s in (-1, 1):
        for k in range(6):                      # as janelas grandes dos turistas, dos lados da cabine
            u = 0.24 + 0.055 * k
            v = s * 1.28 / P.half(u)
            t = nrm(u, v, True)
            p.transformed(Tr(at(u, v, True, 0.004)) @ t.to_track_quat("Z", "Y").to_matrix().to_4x4(),
                          lambda: (solid_lathe(p, [(0.27, -0.05), (0.27, 0.016), (0.205, 0.016), (0.195, 0.004)], "GlossSilver", 40), p.lathe([(0.195, 0.004), (0.0, 0.012)], "Glass", 40),
                                   [p.tube(polar(0.235, TAU * q / 12, 0.014), polar(0.235, TAU * q / 12, 0.024), 0.010, "Dark", 6, caps=True) for q in range(12)]))
        for k in range(3):                      # os jatos do nariz
            u, v = 0.055 + 0.018 * k, s * 0.72
            t = nrm(u, v, True)
            p.transformed(Tr(at(u, v, True, 0.002)) @ t.to_track_quat("Z", "Y").to_matrix().to_4x4(), lambda: (p.lathe([(0.065, 0.0), (0.065, 0.012), (0.045, 0.012)], "Metal", 24), p.lathe([(0.045, 0.012), (0.0, -0.01)], "Dark", 24)))
        fin(p, s, rng)
    c = at(P.DOCK_U, 0.0, True)                 # o encaixe no dorso, atrás da cabine, para as estações
    p.transformed(Tr(c + Vector((0, 0, -0.10))) @ R(-6, "Y"), lambda: (solid_lathe(p, [(0.72, -0.1), (0.72, 0.10), (0.0, 0.10)], "GlossWhite", 64), X.dock(p, 0.10, 0.55)))
    hatch_frame(p)
    tail_fairing(p)


def tail_fairing(p):
    """A carenagem da cauda: um corpo só, que nasce das costas depois da porta e envolve os dois motores e, no alto, a caixa do paraquedas. Atrás, a
    parede com as aberturas dos bocais, os aros e a tampa por onde o paraquedas sai."""
    (xe, ez), ye = P.ENGINE_AT, P.ENGINES[2]
    (xc, cz), W, top = P.CHUTE, 1.16, 0.47
    ze, zc, xa = P.Z0 + ez, P.Z0 + cz, xe - 0.37
    xf = min(-4.0, P.LENGTH * (0.5 - P.u_at(P.HATCH_Z - P.HATCH[1] / 2)) - 0.30)       # começa depois da porta dos passageiros

    def back(x, y):                             # a altura das costas em (x, y) do estudo
        return P.to_model((0, 0, 0))[0] - P.surface_at(y, x + P.LENGTH / 2, True)[0]

    def crest(y, z0):                           # o contorno cheio: os ombros sobre os motores e o lombo do paraquedas entre eles
        a = abs(y)
        if a <= ye:
            return ze + top + (zc + 0.36 - ze - top) * math.cos(math.pi / 2 * a / ye) ** 2
        return z0 + (ze + top - z0) * max(0.0, 1 - ((a - ye) / (W - ye)) ** 2.4) ** (1 / 1.7)

    def hull(x, y, off=0.0):
        t = min(1.0, max(0.0, (xf - x) / (xf + 5.35)))
        f = t * t * (3 - 2 * t)
        w = 0.55 + 0.45 * f                     # na frente ela é mais estreita, e abre para trás
        z0 = back(x, y * w) - 0.015
        return Vector((x, y * w, z0 + (crest(y, z0) - z0) * f + off))
    ys = [W * math.sin(math.pi / 2 * (2 * k / 64 - 1)) for k in range(65)]
    xs = [xa + (xf - xa) * k / 36 for k in range(37)]
    surf(p, [[hull(x, y) for y in ys] for x in xs], "GlossWhite", lambda c: Vector((0, 0, 1)))
    for x in (xa + 0.45, xa + 0.95, xa + 1.45):         # as emendas das chapas, com os parafusos
        line(p, [hull(x, y, 0.002) for y in ys[4:-4]], 0.006, "Metal")
        for y in ys[8:-8:6]:
            q = hull(x + 0.05, y)
            p.tube(q - Vector((0, 0, 0.004)), q + Vector((0, 0, 0.006)), 0.010, "Metal", 6, caps=True)
    surf(p, [[hull(xa + 0.16 + 0.07 * q, y, 0.004) for y in ys[3:-3]] for q in range(3)], "Accent", lambda c: Vector((0, 0, 1)))
    # a parede de trás, com os três furos
    holes = [(ye, ze, 0.415), (-ye, ze, 0.415), (0.0, zc, 0.275)]
    n = 150
    for k in range(n):
        y0, y1 = -W + 2 * W * k / n, -W + 2 * W * (k + 1) / n
        m = (y0 + y1) / 2
        spans = [(back(xa, m) - 0.02, hull(xa, m).z)]
        for hy, hz, hr in holes:
            if abs(m - hy) < hr:
                d = math.sqrt(hr * hr - (m - hy) ** 2)
                spans = [(a, b) for lo, hi in spans for a, b in ((lo, min(hi, hz - d)), (max(lo, hz + d), hi)) if b - a > 1e-3]
        for lo, hi in spans:
            p.quad([(xa, y0, lo), (xa, y1, lo), (xa, y1, hi), (xa, y0, hi)], "Dark", normal=(-1, 0, 0))
    p.sweep([hull(xa, y) for y in ys], [0.026] * len(ys), "Metal", sides=10, cap=True)                  # o rebordo
    turn = R(90, "Y")
    for s in (-1, 1):                           # cada motor: o aro com os parafusos, o túnel e a parede de fogo no fundo
        p.transformed(Tr((xa, s * ye, ze)) @ turn, lambda: (
            solid_lathe(p, [(0.385, -0.05), (0.455, -0.05), (0.455, 0.02), (0.385, 0.02), (0.385, -0.05)], "Metal", 56),
            p.lathe([(0.40, 0.0), (0.40, 0.52), (0.0, 0.52)], "Dark", 48),
            [p.tube(polar(0.420, TAU * q / 18, -0.062), polar(0.420, TAU * q / 18, -0.045), 0.012, "Dark", 6, caps=True) for q in range(18)]))
    ri, deep = P.CHUTE_TUBE
    p.transformed(Tr((xc, 0.0, zc)) @ turn, lambda: (       # o tubo do paraquedas, oco: a tampa é outra peça, que salta
        solid_lathe(p, [(ri, 0.045), (0.258, 0.045), (0.262, 0.10), (0.268, 0.70), (0.0, 0.70), (0.0, deep), (ri, deep), (ri, 0.045)], "GlossWhite", 48),
        p.lathe([(ri - 0.002, 0.06), (ri - 0.002, deep - 0.002), (0.0, deep - 0.002)], "Dark", 48),
        solid_lathe(p, [(ri - 0.002, 0.043), (0.256, 0.043), (0.256, 0.060), (ri - 0.002, 0.060), (ri - 0.002, 0.043)], "Metal", 48),          # a borda onde a tampa assenta
        [p.box(polar(ri - 0.010, TAU * (q + 0.5) / 4, 0.33), (0.022, 0.030, 0.50), "Metal", rotation_z=TAU * (q + 0.5) / 4) for q in range(4)],      # os trilhos da bolsa
        solid_lathe(p, [(0.0, deep - 0.03), (0.085, deep - 0.03), (0.085, deep + 0.005), (0.0, deep + 0.005)], "Metal", 28),                  # o gancho que segura os tirantes, no fundo
        [p.box((0.0, q * 0.045, deep - 0.055), (0.05, 0.016, 0.07), "Metal") for q in (-1, 1)],
        p.tube((0.0, -0.060, deep - 0.065), (0.0, 0.060, deep - 0.065), 0.013, "GlossSilver", 14, caps=True),
        solid_lathe(p, [(0.264, 0.10), (0.276, 0.105), (0.276, 0.19), (0.264, 0.195), (0.264, 0.10)], "Accent", 48),
        solid_lathe(p, [(0.262, xa - xc - 0.05), (0.320, xa - xc - 0.05), (0.320, xa - xc + 0.02), (0.262, xa - xc + 0.02)], "Metal", 48),
        [p.box(polar(0.268, TAU * (q + 0.5) / 4, 0.075), (0.035, 0.07, 0.055), "Metal", rotation_z=TAU * (q + 0.5) / 4) for q in range(4)]))           # as travas da tampa
    p.box((xa - 0.010, 0.0, ze - 0.10), (0.03, 0.21, 0.22), "Metal")                                     # as luzes de cauda, na parede entre os dois aros
    for y in (-0.05, 0.05):
        p.box((xa - 0.026, y, ze - 0.10), (0.02, 0.06, 0.16), "Lamp" if y > 0 else "LightPanel")
    p.box((-P.LENGTH / 2 - 0.004, 0.0, P.Z0 + 0.12), (0.02, 0.26, 0.16), "Metal")


def fin(p, s, rng):
    """Uma deriva, com o bordo preto, a faixa da empresa e a ponta. Fica por dentro dos elevons."""
    base = at(0.90, s * P.FIN_V, True)
    X0 = [base + Vector((0.95, 0, -0.12)), base + Vector((-0.55, 0, -0.12)), base + Vector((-1.45, s * 0.95, 2.1)), base + Vector((-0.75, s * 0.95, 2.1))]
    side = (X0[1] - X0[0]).cross(X0[3] - X0[0]).normalized()
    side = side if side.y * s > 0 else -side
    f = lambda a, b: X0[0].lerp(X0[1], a).lerp(X0[3].lerp(X0[2], a), b)  # noqa: E731
    th = lambda a, b: 0.085 * (1 - 0.5 * b) * math.sin(math.pi * min(1.0, a)) ** 0.6  # noqa: E731
    for way in (-1, 1):
        for a0, a1, slot in ((0.0, 0.08, "GlossBlack"), (0.08, 0.66, "Livery"), (0.68, 1.0, "GlossWhite")):
            surf(p, [[f(a0 + (a1 - a0) * q / 6, b / 8) + side * way * th(a0 + (a1 - a0) * q / 6, b / 8) for q in range(7)] for b in range(9)], slot, lambda c, w=way: side * w)
        for b in (0.22, 0.45, 0.68):
            line(p, [f(a, b) + side * way * (th(a, b) + 0.002) for a in (0.08 + 0.58 * q / 6 for q in range(7))], 0.005, "Metal")
    surf(p, [[f(q / 10, 1.0) + side * w * th(q / 10, 1.0) for q in range(11)] for w in (-1, 1)], "GlossBlack", lambda c: Vector((0, 0, 1)))
    surf(p, [[f(0.67, b / 8) + side * w * 0.05 for b in range(9)] for w in (-1, 1)], "Dark", lambda c: Vector((-1, 0, 0)))


def hatch_frame(p):
    """A moldura da porta dos passageiros, nas costas, e o vão escuro atrás dela."""
    u_lo, u_hi = P.u_at(P.HATCH_Z - P.HATCH[1] / 2), P.u_at(P.HATCH_Z + P.HATCH[1] / 2)
    w = P.HATCH[0] / 2
    pts = [[at(u_hi + (u_lo - u_hi) * a / 6, (-w + 2 * w * b / 4) / P.half(u_hi + (u_lo - u_hi) * a / 6), True, 0.004) for b in range(5)] for a in range(7)]
    surf(p, pts, "Dark", lambda c: Vector((0, 0, 1)))
    ring = [(u_hi, -w), (u_lo, -w), (u_lo, w), (u_hi, w), (u_hi, -w)]
    for (ua, ya), (ub, yb) in zip(ring, ring[1:]):
        line(p, [at(ua + (ub - ua) * k / 8, (ya + (yb - ya) * k / 8) / P.half(ua + (ub - ua) * k / 8), True, 0.02) for k in range(9)], 0.035, "Accent")
    for y in (-w - 0.25, w + 0.25):             # os corrimãos da entrada, com os pés na pele
        pts = [at(u_hi + (u_lo - u_hi) * k / 2, y / P.half(u_hi + (u_lo - u_hi) * k / 2), True) for k in range(3)]
        X.handrail(p, pts, lambda q: Vector((0, 0, 1)), off=0.07)


def body(p):
    p.transformed(MODEL, lambda: body_study(p))
    for k in (1, 2):                            # o que segura cada motor na parede de fogo do túnel
        p.transformed(Tr(P.sockets("Body")[f"Engine_{k}"][0]), lambda: X.gimbal_mount(p, 0.155))
    door_lips(p)


def door_lips(p):
    """As bordas dos vãos do trem: a barriga é curva e as portas são planas, então de cada lado uma saia desce da pele até a linha da dobradiça, com os
    olhais que seguram o pino. Na ponta para onde a roda recolhe, outra fecha o vão."""
    w, L_ = P.DOOR
    for name in P.GEAR:
        hinge = {c: Vector(P.door_hinge(name, c)) for c in "AB"}
        z0, x1 = hinge["A"].z, hinge["A"].x + 0.012

        def wall(a, b, out):                    # uma saia de `a` a `b` (y, z), com 3 cm de espessura para o lado `out`
            n = 12
            pts = [a.lerp(b, k / n) for k in range(n + 1)]
            skin_x = lambda q: P.surface_at(q.y, q.z, False)[0] - 0.03  # noqa: E731
            for side, slot in ((0.0, "Dark"), (0.030, "GlossBlack")):
                e = [q + out * side for q in pts]
                for q0, q1 in zip(e, e[1:]):
                    p.quad([Vector((skin_x(q0), q0.y, q0.z)), Vector((skin_x(q1), q1.y, q1.z)), Vector((x1, q1.y, q1.z)), Vector((x1, q0.y, q0.z))], slot, normal=out if side else -out)
            q0, q1 = pts[0], pts[-1]
            p.quad([Vector((x1, q.y, q.z)) for q in (q0, q1, q1 + out * 0.03, q0 + out * 0.03)], "Metal", normal=(1, 0, 0))
            for q, d in ((q0, (a - b).normalized()), (q1, (b - a).normalized())):
                r = q + out * 0.03
                p.quad([Vector((skin_x(q), q.y, q.z)), Vector((x1, q.y, q.z)), Vector((x1, r.y, r.z)), Vector((skin_x(r), r.y, r.z))], "GlossBlack", normal=d)
        for c, s in (("A", 1), ("B", -1)):
            h, out = hinge[c], Vector((0, s, 0))
            wall(Vector((0, h.y + s * 0.030, z0 - 0.01)), Vector((0, h.y + s * 0.030, z0 + L_ + 0.01)), out)
            for z in (0.25, L_ / 2, L_ - 0.25):  # os olhais, um de cada lado de cada gomo da dobradiça da porta
                for e in (-1, 1):
                    m = z0 + z + e * 0.1015
                    p.tube((h.x, h.y, m - 0.020), (h.x, h.y, m + 0.020), 0.025, "Metal", 12, caps=True)
                    p.box((h.x - 0.004, h.y + s * 0.022, m), (0.030, 0.040, 0.036), "Metal")
        far, way = (z0 - 0.012, -1) if P.GEAR_WAY[name] > 0 else (z0 + L_ + 0.012, 1)
        wall(Vector((0, hinge["B"].y - 0.06, far)), Vector((0, hinge["A"].y + 0.06, far)), Vector((0, 0, way)))


# --- As peças que se movem -------------------------------------------------------------------------------------------------------------------------

def elevon(p, s):
    """O elevon do lado `s`, na peça: uma lâmina que sai da borda de trás da asa, com o tubo da dobradiça na frente e as telhas embaixo."""
    a, b = Vector(P.trailing(s * P.ELEVON[0])), Vector(P.trailing(s * P.ELEVON[1]))
    d = (b - a).normalized()
    back = Vector((0, d.z * s, -abs(d.y))).normalized()          # para trás, no plano da asa, de través à dobradiça
    back = back if back.z < 0 else -back
    c = P.ELEVON[2]
    n = 12
    th = lambda f: 0.05 * (1 - f) + 0.008  # noqa: E731
    rows = lambda way, off=0.0: [[a.lerp(b, i / n) + back * (c * f) + Vector((way * (th(f) + off), 0, 0)) for f in (k / 6 for k in range(7))] for i in range(n + 1)]  # noqa: E731
    surf(p, rows(-1), "GlossWhite", lambda q: Vector((-1, 0, 0)))
    surf(p, rows(1), "Dark", lambda q: Vector((1, 0, 0)))
    surf(p, [[a.lerp(b, i / n) + back * c + Vector((w * th(1.0), 0, 0)) for w in (-1, 1)] for i in range(n + 1)], "GlossBlack", lambda q: back)
    for e, way in ((a, -1), (b, 1)):
        surf(p, [[e + back * (c * f) + Vector((w * th(f), 0, 0)) for w in (-1, 1)] for f in (k / 6 for k in range(7))], "Dark", lambda q, t=way: d * t)
    p.sweep([a.lerp(b, i / n) for i in range(n + 1)], [0.05] * (n + 1), "Metal", sides=14, cap=True)
    rng = B.seeded(f"elevon{s}")
    for i in range(8):                          # as telhas de baixo
        for j in range(3):
            q0, q1 = a.lerp(b, (i + 0.06) / 8), a.lerp(b, (i + 0.94) / 8)
            f0, f1 = 0.12 + 0.86 * j / 3 + 0.01, 0.12 + 0.86 * (j + 1) / 3 - 0.01
            quad = [q + back * (c * f) + Vector((th(f) + 0.008, 0, 0)) for q, f in ((q0, f0), (q1, f0), (q1, f1), (q0, f1))]
            p.quad(quad, "GlossBlack", normal=(1, 0, 0), panel=rng.random())
    for f in (0.3, 0.75):                       # as orelhas dos atuadores
        q = a.lerp(b, f) + back * 0.18
        p.box(q + Vector((-0.07, 0, 0)), (0.10, 0.08, 0.22), "Metal")


def hatch(p):
    """A porta dos passageiros: uma tampa curva, da forma das costas, com a janela, a maçaneta e as dobradiças em cima."""
    u_lo, u_hi = P.u_at(P.HATCH_Z - P.HATCH[1] / 2 + 0.03), P.u_at(P.HATCH_Z + P.HATCH[1] / 2 - 0.03)
    w = P.HATCH[0] / 2 - 0.03

    def build():
        for off, slot, way in ((0.05, "GlossWhite", 1), (0.01, "Dark", -1)):
            pts = [[at(u_hi + (u_lo - u_hi) * a / 6, (-w + 2 * w * b / 4) / P.half(u_hi + (u_lo - u_hi) * a / 6), True, off) for b in range(5)] for a in range(7)]
            surf(p, pts, slot, lambda c, q=way: Vector((0, 0, q)))
        um = (u_lo + u_hi) / 2
        t = nrm(um, 0.0, True)
        p.transformed(Tr(at(um - 0.012, 0.0, True, 0.05)) @ t.to_track_quat("Z", "Y").to_matrix().to_4x4(),
                      lambda: (solid_lathe(p, [(0.16, 0.0), (0.16, 0.02), (0.12, 0.02), (0.115, 0.008)], "GlossSilver", 32), p.lathe([(0.115, 0.008), (0.0, 0.012)], "Glass", 32)))
        h = at(u_lo - 0.04, 0.0, True, 0.05)    # a maçaneta, sobre dois pés na tampa
        p.beam(h + Vector((0, -0.15, 0.07)), h + Vector((0, 0.15, 0.07)), 0.04, "Accent", height=0.04)
        for y in (-0.12, 0.12):
            p.tube(h + Vector((0, y, 0.0)), h + Vector((0, y, 0.07)), 0.014, "Metal", 10, caps=True)
        g = at(u_hi, 0.0, True, 0.02)
        for y in (-0.28, 0.28):
            p.tube(g + Vector((0, y - 0.07, 0)), g + Vector((0, y + 0.07, 0)), 0.03, "Metal", 14, caps=True)
    p.transformed(Tr(-Vector(P.hatch_hinge())) @ MODEL, build)


def chute_cap(p):
    """A tampa do tubo do paraquedas: o disco com os parafusos e as orelhas das travas, a gola que entra na boca e, por dentro, as molas que a empurram."""
    ri = P.CHUTE_TUBE[0]
    solid_lathe(p, [(0.0, 0.0), (0.225, 0.0), (0.250, 0.018), (0.254, 0.042), (0.0, 0.042)], "GlossWhite", 48)
    solid_lathe(p, [(0.228, -0.003), (0.246, 0.012), (0.246, 0.018), (0.226, 0.006), (0.228, -0.003)], "Accent", 48)
    solid_lathe(p, [(ri - 0.022, 0.040), (ri - 0.010, 0.040), (ri - 0.010, 0.075), (ri - 0.022, 0.075), (ri - 0.022, 0.040)], "Metal", 48)
    p.lathe([(ri - 0.022, 0.044), (0.0, 0.044)], "Metal", 40)
    for q in range(8):
        p.tube(polar(0.185, TAU * q / 8, -0.010), polar(0.185, TAU * q / 8, 0.004), 0.011, "Dark", 6, caps=True)
    p.tube((0, 0, -0.012), (0, 0, 0.004), 0.040, "Metal", 24, caps=True)
    for q in range(4):
        a = TAU * (q + 0.5) / 4
        p.box(polar(0.252, a, 0.032), (0.030, 0.055, 0.022), "Metal", rotation_z=a)
        c = Vector(polar(0.10, a, 0.044))        # as molas
        p.sweep([c + Vector((0.020 * math.cos(TAU * k / 10), 0.020 * math.sin(TAU * k / 10), 0.050 * k / 40)) for k in range(41)], [0.0035] * 41, "GlossSilver", sides=6, cap=True)
        p.tube(c + Vector((0, 0, 0.048)), c + Vector((0, 0, 0.054)), 0.028, "Metal", 16, caps=True)       # o prato que empurra a bolsa


def chute_bag(p):
    """A bolsa do paraquedas, dobrada: z = 0 é o fundo dela, virado para a boca do tubo, e ela vai até +Z. As cintas, a costura e a alça que o extrator puxa."""
    r, _, L_ = P.CHUTE_BAG
    solid_lathe(p, [(0.0, 0.0), (r - 0.035, 0.0), (r - 0.008, 0.018), (r, 0.05), (r, L_ - 0.05), (r - 0.008, L_ - 0.018), (r - 0.035, L_), (0.0, L_)], "Body", 40)
    for z in (0.11, L_ - 0.11):
        solid_lathe(p, [(r - 0.004, z - 0.02), (r + 0.003, z - 0.02), (r + 0.003, z + 0.02), (r - 0.004, z + 0.02), (r - 0.004, z - 0.02)], "Accent", 40)
    for q in range(2):                          # as cintas em cruz na boca da bolsa
        a = TAU * q / 4
        p.box((0.0, 0.0, -0.002), (2 * r - 0.08, 0.035, 0.008), "Livery", rotation_z=a)
    p.tube((0, 0, -0.030), (0, 0, 0.002), 0.030, "Metal", 20, caps=True)


MAIN = CM.Canopy(P.CHUTE_R, -P.CHUTE_LINE, 1.82, 16, -0.90, 30)
PILOT = CM.Canopy(0.55, -2.30, 0.36, 8, -0.57, 18)


def canopy(p, c, line_r, rim_h, vent):
    """Um velame com os tirantes, pronto para abrir (chute_motion.py). O pano é uma camada só, vista dos dois lados: a barra da boca, a coroa do topo, os
    gomos nas cores da empresa e as costuras são pedaços dele, lado a lado. Com uma camada por cima da outra, elas caíam no mesmo plano quando o velame
    mudava de forma, e as cores piscavam."""
    sh, seam, gore = CM.Shaper(p), 0.012, TAU / c.gores
    crown = c.rows - vent
    body = [rim_h, *(k for k in range(1, c.rows) if rim_h + 0.2 < k < crown - 0.2), crown]
    bands = (([0.0, rim_h], "ChuteAccent"), (body, None), ([crown, *(k for k in range(1, c.rows) if k > crown + 0.2), c.rows], "ChuteAccent"))
    for g in range(c.gores):
        a = gore * g
        for cols, own in (([a + seam, *(a + gore * q / 8 for q in range(1, 8)), a + gore - seam], ("ChuteWhite", "ChuteLivery")[g % 2]), ([a - seam, a, a + seam], "ChuteLine")):
            for rows, slot in bands:
                sh.add(lambda: p.grid([[Vector((k, q, 0)) for q in cols] for k in rows], slot or own), lambda f, q: c.point(f, q.x, q.y))
        sh.add(lambda: p.tube((0, 0, 0), (0, 0, 1), line_r, "ChuteLine", 6), lambda f, q: c.on_line(f, q.z, a, q.x, q.y))
    sh.finish()


def doubled(part, gap=0.004):
    """Onde o velame de `part` tem duas camadas de cores diferentes a menos de `gap` uma da outra, ao longo de toda a abertura: [(inflate, quantas faces, onde)]."""
    bm = part.bm
    bm.verts.index_update()
    lay = [bm.loops.layers.uv[n] for n in CM.LAYERS]
    p = np.array([v.co for v in bm.verts])
    a, b = np.zeros_like(p), np.zeros_like(p)
    for f in bm.faces:
        for lo in f.loops:
            u, v, w = (lo[q].uv for q in lay)
            a[lo.vert.index], b[lo.vert.index] = (u.x, u.y, w.x), (v.x, v.y, w.y)
    cloth = [f for f in bm.faces if any(np.abs(a[v.index]).sum() > 0 for v in f.verts) and len(f.verts) == 4 and f.calc_area() > 1e-4 and max(e.calc_length() for e in f.edges) < 1.0]       # sem os tirantes
    faces, out = [[v.index for v in f.verts] for f in cloth], []
    for k in range(0, 21):
        q = [Vector(x) for x in CM.deform(p, a, b, 99.0, k / 20)]
        tree, bad = BVHTree.FromPolygons(q, faces), []
        for i, f in enumerate(faces):
            m = sum((q[v] for v in f), Vector()) / 4
            n = (q[f[2]] - q[f[0]]).cross(q[f[3]] - q[f[1]])
            if n.length < 1e-6:
                continue
            n.normalize()
            for way in (-1, 1):                  # a própria face não conta: ela não é bem plana, e o raio a encontra ao sair
                at_, left = m, gap
                while left > 0:
                    hit, _, j, d = tree.ray_cast(at_, n * way, left)
                    if hit is None or j != i:
                        break
                    at_, left = hit + n * way * 1e-5, left - d - 1e-5
                else:
                    hit = None
                if hit is not None and cloth[i].material_index != cloth[j].material_index:       # os dois lados de uma prega têm a mesma cor, e não piscam
                    bad.append(m)
                    break
        if bad:
            out.append((k / 20, len(bad), tuple(round(x, 2) for x in bad[0])))
    return out


def chute_pilot(p):
    """O extrator: o paraquedas pequeno que salta depois da tampa e puxa a bolsa. z = 0 é a alça da bolsa; ele se estende para −Z."""
    p.tube((0, 0, -0.55), (0, 0, -0.02), 0.012, "ChuteLine", 10, caps=True)          # a cinta até a bolsa, e a argola onde os tirantes se juntam
    p.tube((0, 0, -0.60), (0, 0, -0.53), 0.045, "Metal", 20, caps=True)
    canopy(p, PILOT, 0.005, 1.25, 1.8)


def chute(p):
    """O paraquedas de frenagem: a cinta que vem do gancho no fundo do tubo, a argola, os tirantes e o velame. Na peça, ele se estende para −Z."""
    hook, knot = P.CHUTE_TUBE[1] - 0.065, MAIN.knot
    for s in (-1, 1):                           # a cinta dupla, que passa em volta do pino do gancho
        p.sweep([Vector((s * 0.018, 0, hook)), Vector((s * 0.022, 0, 0.30)), Vector((s * 0.026, 0, -0.30)), Vector((s * 0.022, 0, knot))], [0.020] * 4, "ChuteLine", sides=10, cap=True)
    p.tube((0, 0, hook - 0.02), (0, 0, hook + 0.024), 0.030, "ChuteLine", 16, caps=True)
    p.tube((0, 0, knot - 0.05), (0, 0, knot + 0.05), 0.062, "Metal", 24, caps=True)
    canopy(p, MAIN, 0.010, 0.65, 2.8)


def adapter(p):
    """O adaptador no Tucano 2: o anel no flange do Avionics, a treliça e as quatro ferragens que seguram a Arraia pela cauda."""
    r0, r1, h = P.ADAPTER_RING
    H = P.ADAPTER_H
    solid_lathe(p, [(r0, 0.0), (r1, 0.0), (r1, h), (r0, h)], "Metal", 64)
    p.lathe([(r1 + 0.001, 0.03), (r1 + 0.001, 0.07)], "Accent", 64)
    tops = [(0.0, s * y) for s in (1, -1) for y in P.ADAPTER_POINTS]
    for k in range(8):
        a = TAU * (k + 0.5) / 8
        b = polar(0.66, a, h)
        tgt = min(tops, key=lambda q: math.dist(q, b[:2]))
        X.strut(p, b, (tgt[0] + 0.25 * math.cos(a), tgt[1], H - 0.18), 0.04)
    for x, y in tops:                           # as ferragens, com o parafuso explosivo
        p.box((x, y, H - 0.12), (0.30, 0.26, 0.24), "Accent")
        p.tube((x, y, H - 0.02), (x, y, H), 0.07, "Metal", 16, caps=True)
        p.box((x, y, H - 0.30), (0.20, 0.20, 0.14), "Metal")
    for s in (1, -1):                           # a viga entre as ferragens de cada lado, por fora dos motores
        p.beam((0.0, s * P.ADAPTER_POINTS[1], H - 0.18), (0.0, s * P.ADAPTER_POINTS[0], H - 0.18), 0.12, "Metal", height=0.14)
    for y in (-0.11, 0.11):                     # o umbilical, do lado da torre: a caixa, em dois pés no anel, e o cabo até a tomada na cauda
        p.box((-0.62, y, (h + 0.32) / 2), (0.06, 0.05, 0.32 - h + 0.04), "Metal")
    p.box((-0.62, 0.0, 0.55), (0.18, 0.30, 0.50), "Livery2")
    p.box((-0.715, 0.0, 0.62), (0.012, 0.20, 0.12), "Accent")
    p.sweep([(-0.62, 0.0, 0.78), (-0.62, 0.0, 0.92), (-0.50, 0.0, 1.08), (-0.24, 0.0, 1.20), (-0.12, 0.0, 1.32), (-0.12, 0.0, H - 0.06)], [0.040] * 6, "Dark", sides=14, cap=True)
    p.tube((-0.12, 0.0, H - 0.12), (-0.12, 0.0, H - 0.025), 0.062, "Metal", 20, caps=True)


def engine(p):
    X.engine(p, P.ENGINES[0], P.ENGINES[1], (0.0, 0.0, 0.0), 4, True)


CHUTE_PIECES = {"ChuteCap": chute_cap, "ChuteBag": chute_bag, "ChutePilot": chute_pilot, "Chute": chute}


def make(name):
    part = artlib.Part(P.asset(name))
    if name == "Body":
        body(part)
    elif name.startswith("Elevon"):
        s = 1 if name.endswith("A") else -1
        part.transformed(Tr(-Vector(P.sockets("Body")[name][0])), lambda: elevon(part, s))
    elif name.startswith("GearDoor"):
        door(part, 1 if name.endswith("A") else -1)
    elif name.startswith("Gear"):
        gear_piece(part, P.GEAR_WAY["GearNose" if name == "GearNose" else "GearMain_A"])
    elif name == "Hatch":
        hatch(part)
    elif name in CHUTE_PIECES:
        CHUTE_PIECES[name](part)
    elif name == "Adapter":
        adapter(part)
    elif name == "Engine":
        engine(part)
    return part


def door(p, s):
    """Uma porta do vão do trem: a placa com as telhas por fora, as dobradiças na borda e as nervuras por dentro. Fechada, ela fica rente à barriga,
    estendida de lado (para −Y na A e +Y na B) a partir da dobradiça, ao longo de +Z."""
    w, L_ = P.DOOR
    dy = -s * w
    rng = B.seeded(f"porta{s}")
    p.box((0.0, dy / 2, L_ / 2), (0.03, w - 0.01, L_ - 0.02), "Dark")
    for i in range(6):
        for j in range(2):
            z0, z1 = 0.03 + (L_ - 0.06) * i / 6 + 0.008, 0.03 + (L_ - 0.06) * (i + 1) / 6 - 0.008
            y0, y1 = dy * (0.04 + 0.92 * j / 2) + 0.004 * s, dy * (0.04 + 0.92 * (j + 1) / 2) - 0.004 * s
            p.quad([(0.018, y0, z0), (0.018, y1, z0), (0.018, y1, z1), (0.018, y0, z1)], "GlossBlack", normal=(1, 0, 0), panel=rng.random())
    for k in (1, 2):                            # as nervuras por dentro, rasas, para não entrarem na barriga fechada
        p.box((-0.018, dy * k / 3, L_ / 2), (0.006, 0.04, L_ - 0.30), "Metal")
    for z in (0.25, L_ / 2, L_ - 0.25):
        p.tube((0.0, 0.0, z - 0.08), (0.0, 0.0, z + 0.08), 0.025, "Metal", 12, caps=True)


def gear_piece(p, way):
    """A perna, com a dobradiça na origem. No estudo ela desce em −Z; na peça, em +X."""
    pivot = Vector(P.to_model((0.0, 0.0, P.Z0 + 0.1)))

    def build():
        gear_geometry(p, way)
    p.transformed(Tr(-pivot) @ MODEL, build)


def gear_geometry(p, way):
    x, y, z0 = 0.0, 0.0, P.Z0 + 0.1
    top = Vector((x, y, z0))
    p.tube(top + Vector((0, -0.18, 0)), top + Vector((0, 0.18, 0)), 0.10, "Accent", 24, caps=True)
    p.tube(top, (x, y, 0.95), 0.085, "GlossSilver", 22, caps=True)
    p.tube((x, y, 1.0), (x, y, P.WHEEL_R + 0.02), 0.055, "Metal", 18, caps=True)
    X.strut(p, (x - way * 0.30, y, z0 - 0.12), (x, y, 1.02), 0.035)          # o tirante fica do lado para onde a perna deita, e entra no corpo com ela
    for dx in (0.10, 0.18):
        p.beam((x - 0.06, y, 0.92), (x - 0.06 - dx, y, 0.70), 0.06, "Metal", height=0.03)
        p.beam((x - 0.06 - dx, y, 0.70), (x - 0.04, y, 0.48), 0.06, "Metal", height=0.03)
    p.tube((x, y - 0.36, P.WHEEL_R), (x, y + 0.36, P.WHEEL_R), 0.045, "Metal", 16, caps=True)
    for s in (-1, 1):
        wheel = Tr((x, y + s * 0.23, P.WHEEL_R)) @ R(90, "X")
        p.transformed(wheel, lambda: (p.lathe([(0.20, -0.11), (0.29, -0.11), (0.335, -0.07), (0.34, 0.0), (0.335, 0.07), (0.29, 0.11), (0.20, 0.11)], "Dark", 48),
                                      solid_lathe(p, [(0.20, 0.11), (0.18, 0.07), (0.07, 0.05), (0.06, 0.12), (0.0, 0.12)], "GlossSilver", 36),
                                      solid_lathe(p, [(0.20, -0.11), (0.18, -0.07), (0.07, -0.05), (0.06, -0.12), (0.0, -0.12)][::-1], "GlossSilver", 36),
                                      [p.tube(polar(0.13, TAU * q / 8, -0.075), polar(0.13, TAU * q / 8, 0.075), 0.016, "Dark", 8, caps=True) for q in range(8)]))


# --- O braço da tripulação -----------------------------------------------------------------------------------------------------------------------

def crew_arm():
    """A passarela de vidro do nível 3, no comprimento da Arraia, para a plataforma do Tucano. Vai no socket Arm_Fairing, no lugar do braço dele."""
    part = artlib.Part(P.CREW_ARM)
    ns = LL.N3
    old = ns.arm_length
    ns.arm_length = P.crew_arm_length()
    try:
        N3.crew_arm(part)
    finally:
        ns.arm_length = old
    return part


# --- Montagem e conferências ----------------------------------------------------------------------------------------------------------------------

def transforms(gear=1.0, elevon=0.0, hatch=0.0, chute=0):
    """[(peça, matriz, grupo)] da Arraia, com z = 0 no plano da cauda. `gear`: 0 recolhido, 1 baixado; `hatch`: 0 fechada, 1 aberta;
    `chute`: 0 fechado, 1 a tampa salta, 2 o extrator puxa a bolsa, 3 o paraquedas aberto."""
    socks = P.sockets("Body")
    out = [("Body", Matrix(), "Body")]
    out += [("Engine", Tr(socks[f"Engine_{k}"][0]), f"Engine_{k}") for k in (1, 2)]
    for c in "AB":
        a, b = Vector(socks[f"Elevon_{c}"][0]), Vector(socks[f"ElevonAxis_{c}"][0])
        axis = (b - a).normalized()
        out.append((f"Elevon_{c}", Tr(a) @ Matrix.Rotation(math.radians(elevon), 4, axis), f"Elevon_{c}"))
    for name in P.GEAR:
        out.append(("GearNose" if name == "GearNose" else "GearMain", Tr(socks[name][0]) @ R(P.GEAR_WAY[name] * P.GEAR_SWING * (1 - gear), "Y"), name))
        for c, sg in (("A", 1), ("B", -1)):
            out.append((f"GearDoor_{c}", Tr(socks[f"Door_{name}_{c}"][0]) @ R(sg * P.SWING["Door"] * min(1.0, 2 * gear), "Z"), f"Door_{name}"))
    out.append(("Hatch", Tr(socks["Hatch"][0]) @ R(P.SWING["Hatch"] * hatch, "Y"), "Hatch"))
    c, (_, end, long) = Vector(socks["Chute"][0]), P.CHUTE_BAG
    cap = [Matrix(), Tr((0.10, 0.12, -0.85)) @ R(-24, "Y") @ R(12, "X"), Tr((1.0, 0.75, -3.0)) @ R(-70, "Y") @ R(35, "X"), Tr((P.GROUND_X - c.x - 0.004, 1.1, -8.5)) @ R(90, "Y")][chute]
    bag = [end, end, -0.62, -P.CHUTE_LINE - 1.82 - long - CM.BAG_GAP][chute]
    out += [("ChuteCap", Tr(c) @ cap, "ChuteCap"), ("ChuteBag", Tr(c) @ Tr((0, 0, bag)), "ChuteBag")]
    if chute >= 2:
        out.append(("ChutePilot", Tr(c) @ Tr((0, 0, bag)), "ChutePilot"))
    if chute == 3:                               # aberto, tudo o que ele leva sobe um pouco, em volta do gancho
        rise = Tr(c) @ R(P.CHUTE_RISE, "Y") @ Tr(-c)
        out = [(n, rise @ m if n in ("ChuteBag", "ChutePilot") else m, g) for n, m, g in out] + [("Chute", rise @ Tr(c), "Chute")]
    return out


def stack(gear=0.0):
    """A Arraia no Tucano 2: o adaptador no topo do Avionics e a nave em cima, com o trem recolhido. z = 0 no plano dos bocais."""
    base = Tr((0, 0, P.TUCANO_TOP))
    return [("Adapter", base, "Adapter")] + [(n, Tr((0, 0, P.SHIP_Z)) @ m, g) for n, m, g in transforms(gear=gear)]


def check_part(name, part):
    PROBLEMS.extend(encaixe.report(part) + encaixe.loose_ends(part))
    vs = [v.co for v in part.bm.verts]
    lo, hi = min(v.z for v in vs), max(v.z for v in vs)
    ok = {"Body": hi < P.LENGTH + 0.1 and lo > -1.2, "Engine": abs(lo + P.ENGINE_DROP) < 0.05 and hi < 0.02, "Adapter": abs(lo) < 0.005 and abs(hi - P.ADAPTER_H) < 0.01}.get(name, True)
    if not ok:
        PROBLEMS.append(f"{part.name}: z de {lo:.3f} a {hi:.3f}")


def check_all(parts, tucano, pad_arm, crew):
    """Os elevons, o trem e a porta se movendo; a Arraia no adaptador; e, no Tucano 2, os braços da torre recolhendo sem bater nela."""
    def need(what, bad):
        if bad:
            PROBLEMS.append(f"{what}: {bad}")
    socks = P.sockets("Body")
    body = GV.merged([("Body", Matrix(), "")], parts)
    btree = BVHTree.FromBMesh(body)
    eng = GV.merged([x for x in transforms() if x[0] == "Engine"], parts)
    need("um motor toca no corpo", GV.hits(eng, btree, body, lambda q: any((q - Vector(socks[f"Engine_{k}"][0])).length < 0.5 for k in (1, 2))))
    eng.free()
    for deg in (-P.SWING["Elevon"], -12.0, 12.0, P.SWING["Elevon"]):
        for c in "AB":
            a, b = Vector(socks[f"Elevon_{c}"][0]), Vector(socks[f"ElevonAxis_{c}"][0])
            d = (b - a).normalized()
            bm = GV.merged([x for x in transforms(elevon=deg) if x[2] == f"Elevon_{c}"], parts)
            need(f"elevon {c} a {deg:g}°", GV.hits(bm, btree, body, lambda q: ((q - a) - d * (q - a).dot(d)).length < 0.09))
            bm.free()
    for f in (0.0, 0.5, 1.0):
        items = transforms(gear=f)
        legs = [GV.merged([x], parts) for x in items if x[2] in P.GEAR]
        for i in range(len(legs)):
            for j in range(i + 1, len(legs)):
                need(f"trem {100 * f:.0f}% baixado, pernas {i} e {j}", GV.hits(legs[i], BVHTree.FromBMesh(legs[j]), legs[j]))
        for bm in legs:
            bm.free()
    up = GV.merged([x for x in transforms(gear=0.0) if x[2] in P.GEAR], parts)
    need("o trem recolhido fura o corpo", GV.hits(up, btree, body, lambda q: any((q - Vector(socks[n][0])).length < 0.16 for n in P.GEAR)))
    for g in (0.0, 1.0):
        legs = GV.merged([x for x in transforms(gear=g) if x[2] in P.GEAR], parts)
        doors = GV.merged([x for x in transforms(gear=g) if x[2].startswith("Door_")], parts)
        need(f"o trem {'baixado' if g else 'recolhido'} bate nas portas", GV.hits(legs, BVHTree.FromBMesh(doors), doors))
        need(f"as portas {'abertas' if g else 'fechadas'} entram no corpo", GV.hits(doors, btree, body, lambda q: any(abs(q.x - socks[k][0][0]) < 0.06 and abs(q.y - socks[k][0][1]) < 0.06
                                                                                                                for k in socks if k.startswith("Door_"))))
        legs.free()
        doors.free()
    up.free()
    low = GV.merged([x for x in transforms(gear=1.0) if x[2] in P.GEAR], parts)
    reach = max(v.co.x for v in low.verts)
    low.free()
    print(f"Arraia: com o trem baixado, as rodas chegam a x = {reach:.3f} (o chão, em {P.GROUND_X})")
    if abs(reach - P.GROUND_X) > 0.03:
        PROBLEMS.append(f"as rodas chegam a {reach:.3f}, e não ao chão em x = {P.GROUND_X}")
    hp = Vector(socks["Hatch"][0])
    for f in (0.25, 0.5, 1.0):
        bm = GV.merged([x for x in transforms(hatch=f) if x[2] == "Hatch"], parts)
        need(f"porta {100 * f:.0f}% aberta", GV.hits(bm, btree, body, lambda q: abs(q.z - hp.z) < 0.20 and abs(q.x - hp.x) < 0.20))
        bm.free()
    for n, gap in (("Chute", 0.004), ("ChutePilot", 0.0008)):         # no extrator, cinco vezes menor, os dois lados de uma prega ficam a 1 mm
        need(f"{n}: o velame tem camadas coladas, que piscam", doubled(parts[n], gap))
    for k, names in ((0, ("ChuteCap",)), (1, ("ChuteCap",)), (2, ("ChuteCap", "ChuteBag", "ChutePilot")), (3, ("ChuteBag", "ChutePilot", "Chute"))):       # o paraquedas saindo do tubo
        bm = GV.merged([x for x in transforms(elevon=-15.0, chute=k) if x[0] in names], parts)
        hook = Vector(socks["Chute"][0]) + Vector((0, 0, P.CHUTE_TUBE[1]))
        low = P.GROUND_X - max(v.co.x for v in bm.verts)
        if k and low < 0.0:
            PROBLEMS.append(f"o paraquedas, no momento {k}, entra {-100 * low:.0f} cm na pista")
        need(f"o paraquedas, no momento {k}", GV.hits(bm, btree, body, lambda q: (q - hook).length < 0.12))
        bm.free()
    body.free()
    # no Tucano 2
    rocket = [(n, m) for n, m in TB.transforms(TU.VERSIONS[1]) if not n.startswith("Fairing")]
    rk = GV.merged([(n, m, "") for n, m in rocket], tucano)
    rtree = BVHTree.FromBMesh(rk)
    ship = GV.merged(stack(), parts)
    stree = BVHTree.FromBMesh(ship)
    need("a Arraia ou o adaptador tocam no Tucano", GV.hits(ship, rtree, rk, lambda q: abs(q.z - P.TUCANO_TOP) < 0.03))
    wide = max(abs(v.co.y) for v in ship.verts)
    arm_tip = Vector((L.TOWER_FACE_X + P.crew_arm_length(), 0, TU.ARM_FAIRING_Z))
    gap = (arm_tip - Vector(P.hatch_center()) - Vector((0, 0, P.SHIP_Z))).length
    print(f"Arraia no Tucano 2: envergadura de {2 * wide:.2f} m; a ponta do braço da tripulação fica a {100 * gap:.0f} cm da porta")
    both = GV.merged([(n, m, "") for n, m in rocket], tucano)
    for name, part, z in ((TU.ARM_ASSET, pad_arm, L.ARM_S2_Z), (P.CREW_ARM, crew, TU.ARM_FAIRING_Z)):
        base = PP_tri(part)
        for deg in range(0, -71, -5):
            m = base.copy()
            m.transform(Tr((L.TOWER_FACE_X, 0, z)) @ R(deg, "Z"))
            need(f"{name} a {deg}° bate na Arraia", GV.hits(m, stree, ship))
            need(f"{name} a {deg}° bate no Tucano", GV.hits(m, rtree, rk))
            m.free()
        base.free()
    for b in (rk, ship, both):
        b.free()


def PP_tri(part):
    import pad_props as PP
    return PP.triangulated(part.bm)


# --- Revisão -----------------------------------------------------------------------------------------------------------------------------------------------

def put(objs, items, base=Matrix()):
    flip = Matrix.Diagonal((1, -1, 1, 1)) if K.FBX_MIRROR_Y else Matrix()
    out = []
    for name, m, *_ in items:
        o = bpy.data.objects.new("Vista_" + name, objs[name if name.startswith("SM_") else P.asset(name)].data)
        o.matrix_world = flip @ base @ m @ flip
        bpy.context.scene.collection.objects.link(o)
        out.append(o)
    return out


def review(objs):
    shoot = G.big_scene(objs)
    v2 = TU.VERSIONS[1]
    lie = Tr((0, 0, P.GROUND_X)) @ R(90, "Y")   # deitada de barriga na pista: +X da peça para baixo, o nariz para +X do mundo
    flipv = Matrix.Diagonal((1, -1, 1, 1)) if K.FBX_MIRROR_Y else Matrix()

    def tucano(base=Matrix()):
        out = []
        for name, m in TB.transforms(v2):
            if name.startswith("Fairing"):
                continue
            o = bpy.data.objects.new("Vista_" + name, objs[TU.LINK_ASSET if name == "Link" else v2.asset(name)].data)
            o.matrix_world = flipv @ base @ m @ flipv
            bpy.context.scene.collection.objects.link(o)
            out.append(o)
        return out

    def arms(fold):
        return put(objs, [(TU.ARM_ASSET, Tr((L.TOWER_FACE_X, 0, L.ARM_S2_Z)) @ R(fold, "Z"), ""), (P.CREW_ARM, Tr((L.TOWER_FACE_X, 0, TU.ARM_FAIRING_Z)) @ R(fold, "Z"), "")])
    sets = {"pista": put(objs, transforms(gear=1.0), lie), "pouso": put(objs, transforms(gear=1.0, elevon=-15.0, chute=3), lie),
            **{f"paraquedas_{k + 1}": put(objs, transforms(gear=1.0, elevon=-15.0, chute=k), lie) for k in range(4)},
            "voo": put(objs, transforms(gear=0.0, elevon=10.0), Tr((0, 0, 4.0)) @ R(90, "Y")),
            "porta": put(objs, transforms(gear=1.0, hatch=1.0), lie),
            "tucano": put(objs, stack()) + tucano() + [objs[TU.PAD_ASSET]] + arms(0.0),
            "embarque": put(objs, stack()) + tucano() + [objs[TU.PAD_ASSET]] + arms(0.0),
            "explodida": put(objs, [(n, Tr(Vector({"Engine": (0, 0, -1.4), "GearNose": (1.4, 0, 0), "GearMain": (1.4, 0, 0), "Hatch": (-1.2, 0, 0), "ChuteCap": (0, 0, -1.6), "ChuteBag": (0, 0, -1.1), "Elevon_A": (0, 0.8, -0.8),
                                                    "Elevon_B": (0, -0.8, -0.8), "GearDoor_A": (0.8, 0.3, 0), "GearDoor_B": (0.8, -0.3, 0)}.get(n, (0, 0, 0)))) @ m, g) for n, m, g in transforms(gear=1.0)], lie)}
    for g in sets.values():
        for o in g:
            o.hide_render = True
    only = next((a.split("=")[1].split(",") for a in sys.argv if a.startswith("--shots=")), [])
    shots = [("pista", (13.0, -14.0, 7.0), (0.0, 0.0, 1.6), 30, 0.0), ("costas", (-12.0, 13.0, 9.0), (0.0, 0.0, 1.6), 30, 0.1, "pista"),
             ("frente", (16.0, 3.0, 3.0), (2.0, 0.0, 1.8), 32, 0.1, "pista"), ("cabine", (9.5, -5.0, 4.6), (4.2, 0.0, 2.6), 32, 0.1, "pista"),
             ("barriga", (5.0, -9.0, 0.6), (0.0, 0.0, 1.3), 28, 0.3, "pista"), ("cauda", (-13.0, -7.0, 3.6), (-5.5, 0.0, 2.0), 30, 0.2, "pista"), ("traseira", (-12.4, 0.6, 3.9), (-6.0, 0.0, 2.4), 36, 0.2, "pista"), ("carenagem", (-10.0, -4.2, 5.2), (-5.4, 0.0, 2.6), 34, 0.1, "pista"), ("adaptador", (5.0, -5.0, 52.6), (0.0, 0.0, 51.0), 34, 0.2, "tucano"),
             ("trem", (8.6, -3.4, 0.35), (4.3, 0.0, 1.15), 34, 0.5, "pista"), 
             *[(f"paraquedas_{k}", (-5.6, -2.7, 4.3), (-1.0, 0.0, 2.95), 38, 0.2) for k in (1, 2, 3, 4)], ("tubo", (-2.3, -0.75, 3.55), (0.0, 0.0, 3.05), 45, 0.4, "paraquedas_4"),
             ("pouso", (-26.0, -16.0, 7.0), (-10.0, 0.0, 2.0), 30, 0.0), ("porta", (-6.0, 8.0, 5.0), (-1.5, 0.0, 2.6), 32, 0.1), ("voo", (12.0, -14.0, 10.0), (0.0, 0.0, 4.4), 30, 0.0),
             ("tucano", (60.0, -48.0, 40.0), (-2.0, 0.0, 44.0), 30, 0.0), ("embarque", (6.0, -16.0, 60.0), (-4.0, 0.0, 56.0), 30, 0.1), ("explodida", (14.0, -16.0, 9.0), (0.0, 0.0, 1.8), 30, 0.0)]
    ground = bpy.data.objects["Ground"]
    for name, eye, aim, lens, light, *use in shots:
        if only and name not in only:
            continue
        group = sets[use[0] if use else name]
        ground.location.z = -20.0 if objs[TU.PAD_ASSET] in group else 0.0
        for o in group:
            o.hide_render = False
        shoot(OUT / f"review_arraia_{name}.png", eye, aim, lens, light)
        for o in group:
            o.hide_render = True


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    artlib.reset_scene()
    OUT.mkdir(parents=True, exist_ok=True)
    G.use(G.P.SMALL)
    objs = {}

    def done(name, part, socks=(), save=True):
        obj = part.build(mirror_y=K.FBX_MIRROR_Y)
        for s, (q, yaw) in dict(socks).items():
            artlib.socket(obj, s, q, K.FBX_MIRROR_Y, math.radians(yaw))
        objs[name] = obj
        print(f"{name:32s} tri={artlib.triangle_count(obj):7d}  slots={[m.name for m in obj.data.materials]}")
        if save and "--no-export" not in args:
            export(obj)
        for c in obj.children:
            c.name = f"{name}:{c.name}"
    parts = {n: make(n) for n in P.PIECES}
    PROBLEMS.extend(encaixe.apart_report(transforms(), parts))
    for n, part in parts.items():
        check_part(n, part)
    v2 = TU.VERSIONS[1]
    tucano = {n: TB.link() if n == "Link" else TB.make(v2, n) for n in {n for n, _ in TB.transforms(v2) if not n.startswith("Fairing")}}
    pad_arm, crew = TB.build_arm(), crew_arm()
    check_all(parts, tucano, pad_arm, crew)
    for n, part in parts.items():
        done(P.asset(n), part, P.sockets(n))
    done(P.CREW_ARM, crew)
    print(f"Arraia: {sum(P.MASS.values()) / 1000:.1f} t cheia, mais {P.ADAPTER_MASS / 1000:.1f} t do adaptador; {P.delta_v():.0f} m/s; o braço da tripulação tem {P.crew_arm_length():.2f} m")
    if PROBLEMS:
        print("Arraia fora das medidas:\n  " + "\n  ".join(PROBLEMS))
        if "--force" not in args:
            raise SystemExit(1)
    if "--review" in args:
        for n, part in tucano.items():
            done(TU.LINK_ASSET if n == "Link" else v2.asset(n), part, save=False)
        done(TU.PAD_ASSET, TB.build_pad(), save=False)
        done(TU.ARM_ASSET, pad_arm, save=False)
        review(objs)


if __name__ == "__main__":
    main()
