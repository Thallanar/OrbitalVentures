"""Nível 3 da fábrica: a robotizada. Tudo é refeito em branco: o dente de serra fica, com vidro na face da frente e o teto solar na água; por dentro, piso
branco, robôs em trilhos e impressoras 3D de metal que fazem domos, anéis e motores. A torre de solda ganha uma treliça diagonal por fora, o pátio de chapas
vira um armazém automático, e a oficina, o laboratório das impressoras de motor."""

import math

from mathutils import Matrix, Vector

import build_depot as DP
import build_factory as FB
import build_hangar as B
import build_teststand as T
import factory_params as P
import hangar_n3 as HN3
import lab_props as X
import pad_props as G
import props as R
from lab_props import solid_lathe

D, TAU = P.DECK_Z, 2 * math.pi
span, put, rail = G.span, G.put, G.rail
FL = D + 0.02


def panel_wall(part, a, b, z0, z1, out, rng, band=None, glass=None):
    """Parede de painéis brancos lisos com juntas escuras: o fundo escuro, os painéis por fora, o forro branco por dentro. `band` = (z0, z1) da faixa da
    empresa; `glass` = (z0, z1) da fita de vidro."""
    a, b = Vector((*a, 0)), Vector((*b, 0))
    o = Vector((*out, 0)).normalized()
    L = (b - a).length
    d = (b - a) / L
    q = lambda u, z, off: a + d * u + o * off + Vector((0, 0, z))  # noqa: E731
    part.quad([q(0, z0, 0), q(L, z0, 0), q(L, z1, 0), q(0, z1, 0)], "Dark", normal=o)
    part.quad([q(0, z0, -0.25), q(L, z0, -0.25), q(L, z1, -0.25), q(0, z1, -0.25)], "GlossWhite", normal=-o)
    cols = max(1, round(L / 3.0))
    rows = [z0, z1]
    for z in (band or ()) + (glass or ()):
        rows.append(z)
    rows = sorted(set(rows))
    for za, zb in zip(rows, rows[1:]):
        if glass and abs(za - glass[0]) < 1e-6:
            part.quad([q(0, za, 0.02), q(L, za, 0.02), q(L, zb, 0.02), q(0, zb, 0.02)], "Glass", normal=o)
            for k in range(cols + 1):
                part.box(q(L * k / cols, (za + zb) / 2, 0.05), (0.12 if abs(o.x) < 0.5 else 0.10, 0.10 if abs(o.x) < 0.5 else 0.12, zb - za), "Body")
            continue
        slot = "Livery" if band and abs(za - band[0]) < 1e-6 else "Body"
        n = max(1, round((zb - za) / 2.0))
        for k in range(cols):
            for j in range(n):
                u0, u1 = L * k / cols + 0.03, L * (k + 1) / cols - 0.03
                v0, v1 = za + (zb - za) * j / n + 0.03, za + (zb - za) * (j + 1) / n - 0.03
                part.quad([q(u0, v0, 0.06), q(u1, v0, 0.06), q(u1, v1, 0.06), q(u0, v1, 0.06)], slot, normal=o, panel=rng.random() * 0.4)


def saw_roof(part, h, rng):
    """O dente de serra branco: a água com o teto solar, o vidro inteiro na face da frente com lâminas, as laterais e, por dentro, a luz em cada calha."""
    p, r = h.tooth, h.rise
    n = Vector((-r, 0.0, p)).normalized()
    for x in FB.teeth(h):
        xg = x + p
        q = [(x, h.y0, h.eave), (xg, h.y0, h.ridge), (xg, h.y1, h.ridge), (x, h.y1, h.eave)]
        part.quad(q, "Body", normal=n)
        part.quad([(a, b, c - 0.25) for a, b, c in q], "GlossWhite", normal=-n)
        k = int((h.width - 1.0) / 2.1)
        for j in range(k):              # o teto solar, em fileiras
            y0 = h.y0 + 0.5 + j * 2.1
            m = lambda t, y: Vector((x + 0.5 + (p - 1.0) * t, y, h.eave + r * (0.5 + (p - 1.0) * t) / p)) + n * 0.08  # noqa: E731
            part.quad([m(0, y0), m(0, y0 + 2.0), m(1, y0 + 2.0), m(1, y0)], "Solar", normal=n)
        for dx, s in ((0.0, 1), (-0.25, -1)):
            part.quad([(xg + dx, h.y0 + 0.2, h.eave + 0.4), (xg + dx, h.y1 - 0.2, h.eave + 0.4), (xg + dx, h.y1 - 0.2, h.ridge - 0.2), (xg + dx, h.y0 + 0.2, h.ridge - 0.2)], "Glass", normal=(s, 0, 0))
        for j in range(round(h.width / 1.5) + 1):
            y = h.y0 + 0.2 + (h.width - 0.4) * j / round(h.width / 1.5)
            part.box((xg + 0.25, y, (h.eave + h.ridge) / 2), (0.45, 0.05, h.ridge - h.eave - 0.3), "Body")
        for side, y in ((-1, h.y0), (1, h.y1)):
            part.quad([(x, y, h.eave), (xg, y, h.eave), (xg, y, h.ridge)], "Body", normal=(0, side, 0))
        span(part, xg - 0.3, xg + 0.3, h.y0, h.y1, h.ridge - 0.1, h.ridge + 0.15, "Body")
        span(part, x + 0.1, x + 0.3, h.y0 + 0.8, h.y1 - 0.8, h.eave - 0.45, h.eave - 0.38, "LightPanel")


def saw_hall(part, h, rng):
    """A fábrica em dente de serra, refeita: as paredes de painéis, a fachada de vidro com os portões, o piso branco e as naves."""
    for side, y in ((-1, h.y0), (1, h.y1)):
        panel_wall(part, (h.x0, y), (h.x1, y), D, h.eave, (0, side), rng, band=(h.eave - 2.6, h.eave - 0.4), glass=h.windows)
    panel_wall(part, (h.x0, h.y1), (h.x0, h.y0), D, h.eave, (-1, 0), rng, band=(h.eave - 2.6, h.eave - 0.4))
    x = h.x1
    edges = [h.y0] + [e for n in h.naves for e in (n.yc - n.door_w / 2 - 0.6, n.yc + n.door_w / 2 + 0.6)] + [h.y1]
    for ya, yb in zip(edges[::2], edges[1::2]):
        panel_wall(part, (x, ya), (x, yb), D, h.eave, (1, 0), rng, glass=(D + 1.0, h.eave - 3.0))
    for n in h.naves:
        za = D + n.door_h + 1.2
        ya, yb = n.yc - n.door_w / 2 - 0.6, n.yc + n.door_w / 2 + 0.6
        panel_wall(part, (x, ya), (x, yb), za, h.eave, (1, 0), rng, band=(h.eave - 2.6, h.eave - 0.4))
        for y in (ya, yb):
            span(part, x - 0.3, x + 0.5, y - 0.5, y + 0.5, D, za, "Body")
            span(part, x + 0.5, x + 0.56, y - 0.12, y + 0.12, D + 0.3, za - 0.2, "Accent")
        for k in range(4):              # as lâminas do portão, recolhidas no alto
            R.rounded(part, x + 0.7, n.yc, 0.20, n.door_w / 2 + 0.3, 0.08, D + n.door_h + 0.05 + k * 0.28, D + n.door_h + 0.30 + k * 0.28, "Body" if k != 2 else "Livery", bevel=0.04)
    span(part, x + 0.06, x + 0.12, h.y0 + 0.5, h.y1 - 0.5, h.eave - 2.6, h.eave - 0.4, "Livery")
    saw_roof(part, h, rng)
    span(part, h.x0, h.x1 + 1.5, h.y0, h.y1, D, FL, "GlossWhite")
    for n in h.naves:
        cols = B.column_y(n)
        for xx in B.frames(n)[1:-1]:
            for y in cols:
                R.rounded(part, xx, y, 0.35, 0.35, 0.12, FL, h.eave - 0.3, "Body")
        for b in n.bays:
            G.rails_in_deck(part, "x", n.x0 + 2.0, P.FRONT_APRON - 0.5, b.gauge, b.y)
            HN3.cradle(part, n, b)
            HN3.robots(part, n, b)
            for s in (-1, 1):
                span(part, n.x0 + 3.0, n.x1, b.y + s * (b.rocket.half_width + 2.6) - 0.05, b.y + s * (b.rocket.half_width + 2.6) + 0.05, FL, FL + 0.006, "ScreenLine")
        stations(part, n, rng)
        HN3.portal(part, n.bays[0], n.bays[0].x_engines - n.bays[0].rocket.length * 0.5)


def printer(part, x, y, r, kind, rng):
    """Impressora 3D de metal: o pórtico branco sobre a mesa giratória, a cabeça com o ponto aceso e a peça a meio caminho, em camadas. `kind`: dome ou ring."""
    w = r + 1.6
    for sx in (-1, 1):
        for sy in (-1, 1):
            R.rounded(part, x + sx * w, y + sy * w, 0.22, 0.22, 0.06, D, D + r * 1.4 + 3.2, "GlossWhite", bevel=0.04)
    top = D + r * 1.4 + 3.2
    for sy in (-1, 1):
        R.rounded(part, x, y + sy * w, w + 0.22, 0.20, 0.06, top - 0.4, top, "GlossWhite", bevel=0.04)
    R.rounded(part, x + 0.3, y, 0.25, w + 0.1, 0.06, top - 0.35, top - 0.05, "Accent", bevel=0.04)
    solid_lathe(part, [(0.0, D), (r + 0.7, D), (r + 0.7, D + 0.5), (r + 0.5, D + 0.6), (0.0, D + 0.6)], "Dark", 64, (x, y))
    part.lathe([(r + 0.72, D + 0.2), (r + 0.72, D + 0.35)], "ScreenLine", 64, offset=(x, y))
    z0 = D + 0.6
    if kind == "dome":
        h = 0.55 * r
        done = 0.62
        n = 24
        prof = []
        for k in range(n + 1):
            a = math.radians(90) * done * k / n
            prof.append((r * math.cos(a) + (0.012 if k % 2 else 0.0), z0 + h * math.sin(a)))
        part.lathe(prof, "Metal", 72, offset=(x, y))
        a = math.radians(90) * done
        tip = (r * math.cos(a), z0 + h * math.sin(a))
        part.lathe([(tip[0] - 0.05, tip[1]), (0.0, tip[1] - 0.05)], "Dark", 72, offset=(x, y))
    else:
        hh = K_PITCH * 0.7
        prof = [(r + (0.01 if k % 2 else 0.0), z0 + hh * k / 30) for k in range(31)]
        part.lathe(prof, "Metal", 72, offset=(x, y))
        part.lathe([(r - 0.05, z0 + hh), (r - 0.05, z0)], "Metal", 72, offset=(x, y))
        tip = (r, z0 + hh)
    hx = x + 0.3
    part.tube((hx, y + tip[0], top - 0.35), (hx, y + tip[0], tip[1] + 0.35), 0.10, "Metal", 16, caps=True)
    R.rounded(part, hx, y + tip[0], 0.22, 0.22, 0.05, tip[1] + 0.35, tip[1] + 0.9, "GlossWhite", bevel=0.04)
    solid_lathe(part, [(0.05, tip[1] + 0.35), (0.02, tip[1] + 0.06), (0.0, tip[1] + 0.03)], "Metal", 14, (hx, y + tip[0]))
    X.at(part, Matrix.Translation((hx, y + tip[0], tip[1] + 0.02)), lambda: solid_lathe(part, [(0.0, -0.02), (0.06, 0.0), (0.0, 0.05)], "ScreenWarm", 14))
    for sy in (-1, 1):                  # a cerca de vidro baixa em volta
        span(part, x - w - 0.4, x + w + 0.4, y + sy * (w + 0.5) - 0.02, y + sy * (w + 0.5) + 0.02, D, D + 1.2, "Glass")
    span(part, x - w - 0.42, x - w - 0.38, y - w - 0.5, y + w + 0.5, D, D + 1.2, "Glass")
    put(part, x + w + 1.4, y + w * 0.5, D, 180, lambda: R.console(part, rng, modern=True))


K_PITCH = FB.K.WELD_PITCH


def agv(part, x, y, load_r, yaw=0.0):
    """Robô de carga autônomo: baixo, branco, com a luz em volta, levando um anel."""
    def make():
        R.rounded(part, 0, 0, 1.6, 1.1, 0.35, 0.05, 0.45, "GlossWhite", bevel=0.12)
        span(part, -1.58, 1.58, -1.08, 1.08, 0.12, 0.16, "ScreenLine")
        span(part, 1.61, 1.62, -0.6, 0.6, 0.22, 0.32, "LightPanel")
        R.rounded(part, 0, 0, 1.2, 0.9, 0.2, 0.45, 0.55, "Dark", bevel=0.04)
        if load_r:
            FB.ring(part, 0, 0, load_r, 0.55, 1.4, pallet=False)
    put(part, x, y, D, yaw, make)


def stations(part, n, rng):
    """Atrás do berço: as impressoras de domos e anéis, os robôs de carga levando peças, e os anéis prontos em estantes."""
    b = n.bays[0]
    r = b.rocket.radius - (FB.K.MAX_PROTRUSION if b.rocket.radius < 2.0 else 0.0)
    x = b.x_engines - b.rocket.length - 6.0 - (r + 1.8)
    kinds = ("dome", "ring", "ring")
    k = 0
    while x - r - 2.0 > n.x0 + 4.0:
        for s in (-1, 1):
            printer(part, x, b.y + s * (r + 2.6), r, kinds[(k + (s > 0)) % 3], rng)
        k += 1
        x -= 2 * r + 6.0
    agv(part, b.x_engines - b.rocket.length - 3.0, n.yc - (n.width / 2 - 4.5), r * 0.6, 0)
    HN3.rear(part, n, rng)


def tower(part, t, rng):
    """Torre de solda refeita: o mesmo tanque na mesa giratória, agora dentro de uma caixa de vidro com a treliça diagonal branca por fora."""
    cx, cy = (t.x0 + t.x1) / 2, t.yc
    ex = 0.6
    for side, y in ((-1, t.y0), (1, t.y1)):
        part.quad([(t.x0, y, D), (t.x1, y, D), (t.x1, y, t.eave), (t.x0, y, t.eave)], "Glass", normal=(0, side, 0))
        part.quad([(t.x0, y - side * 0.05, D), (t.x1, y - side * 0.05, D), (t.x1, y - side * 0.05, t.eave), (t.x0, y - side * 0.05, t.eave)], "Glass", normal=(0, -side, 0))
    part.quad([(t.x0, t.y0, D), (t.x0, t.y1, D), (t.x0, t.y1, t.eave), (t.x0, t.y0, t.eave)], "Glass", normal=(-1, 0, 0))
    hw = t.door_w / 2
    for ya, yb in ((t.y0, cy - hw), (cy + hw, t.y1)):
        part.quad([(t.x1, ya, D), (t.x1, yb, D), (t.x1, yb, t.eave), (t.x1, ya, t.eave)], "Glass", normal=(1, 0, 0))
    part.quad([(t.x1, cy - hw, D + t.door_h), (t.x1, cy + hw, D + t.door_h), (t.x1, cy + hw, t.eave), (t.x1, cy - hw, t.eave)], "Glass", normal=(1, 0, 0))
    faces = ((Vector((t.x0, t.y0 - ex, 0)), Vector((t.x1, t.y0 - ex, 0))), (Vector((t.x0, t.y1 + ex, 0)), Vector((t.x1, t.y1 + ex, 0))),
             (Vector((t.x0 - ex, t.y0, 0)), Vector((t.x0 - ex, t.y1, 0))))
    m = round(t.eave / 8.0)
    for a, b in faces:                  # a treliça diagonal, de quina a quina
        L = (b - a).length
        cols = max(2, round(L / 8.0))
        for i in range(cols):
            for j in range(m):
                p00, p10 = a.lerp(b, i / cols), a.lerp(b, (i + 1) / cols)
                z0, z1 = D + t.eave * j / m, D + t.eave * (j + 1) / m
                part.beam(p00 + Vector((0, 0, z0)), p10 + Vector((0, 0, z1)), 0.45, "Body")
                part.beam(p10 + Vector((0, 0, z0)), p00 + Vector((0, 0, z1)), 0.45, "Body")
        for j in range(m + 1):
            z = D + t.eave * j / m
            part.beam(a + Vector((0, 0, z)), b + Vector((0, 0, z)), 0.35, "Body")
    for x in (t.x1 + ex,):              # a frente: dois pilares e a viga sobre o portão
        for y in (cy - hw - 1.0, cy + hw + 1.0):
            span(part, x - 0.5, x + 0.5, y - 0.5, y + 0.5, D, t.eave, "Body")
        span(part, x - 0.5, x + 0.5, cy - hw - 1.5, cy + hw + 1.5, D + t.door_h, D + t.door_h + 1.2, "Body")
        for y0, y1 in ((t.y0 - ex, cy - hw - 1.5), (cy + hw + 1.5, t.y1 + ex)):
            for j in range(m):
                z0, z1 = D + t.eave * j / m, D + t.eave * (j + 1) / m
                part.beam((x, y0, z0), (x, y1, z1), 0.45, "Body")
                part.beam((x, y1, z0), (x, y0, z1), 0.45, "Body")
    span(part, t.x0 - ex - 0.3, t.x1 + ex + 0.3, t.y0 - ex - 0.3, t.y1 + ex + 0.3, t.eave, t.eave + 0.6, "GlossWhite")
    span(part, t.x0 - ex - 0.32, t.x1 + ex + 0.32, t.y0 - ex - 0.32, t.y1 + ex + 0.32, t.eave + 0.6, t.eave + P.PARAPET, "Livery")
    span(part, t.x0, t.x1, t.y0, t.y1, D, FL, "GlossWhite")
    DP.solar(part, t.x0 + 1.0, t.x1 - 1.0, t.y0 + 1.0, t.y1 - 1.0, t.eave + 0.6, 6, 6, 0.3)
    for x in (t.x0 - ex, t.x1 + ex):
        for y in (t.y0 - ex, t.y1 + ex):
            top = t.eave + P.PARAPET + P.MAST
            part.tube((x, y, t.eave + P.PARAPET), (x, y, top - 0.4), 0.06, "Metal", 8)
            part.lathe([(0.0, top - 0.4), (0.16, top - 0.4), (0.16, top - 0.1), (0.0, top)], "Lamp", 12, offset=(x, y))
    for k in range(int(t.eave / 6.5)):  # a luz de cada andar, vista pelo vidro
        z = D + 6.5 * (k + 1)
        span(part, t.x0 + 0.5, t.x1 - 0.5, t.y0 + 0.4, t.y0 + 0.5, z - 0.06, z, "LightPanel")
        span(part, t.x0 + 0.5, t.x1 - 0.5, t.y1 - 0.5, t.y1 - 0.4, z - 0.06, z, "LightPanel")
    FB.tower_inside(part, t)


def warehouse(part, y, rng):
    """O armazém automático que substitui o pátio de chapas: as estantes altas sob uma caixa de vidro e o transelevador."""
    h = min(getattr(y, "gantry", 0.0) + 6.0, 22.0) if getattr(y, "gantry", 0.0) else y.ridge
    panel_wall(part, (y.x0, y.y0), (y.x1, y.y0), D, h, (0, -1), rng, band=(h - 2.2, h - 0.4), glass=(D + 1.0, h - 3.0))
    panel_wall(part, (y.x1, y.y1), (y.x0, y.y1), D, h, (0, 1), rng, band=(h - 2.2, h - 0.4), glass=(D + 1.0, h - 3.0))
    panel_wall(part, (y.x0, y.y1), (y.x0, y.y0), D, h, (-1, 0), rng, band=(h - 2.2, h - 0.4))
    span(part, y.x0, y.x1, y.y0, y.y1, h, h + 0.4, "Body")
    DP.solar(part, y.x0 + 1.0, y.x1 - 1.0, y.y0 + 1.0, y.y1 - 1.0, h + 0.4, max(2, int((y.x1 - y.x0) / 2.4)), max(2, int((y.y1 - y.y0) / 1.3)), 0.35)
    span(part, y.x0, y.x1, y.y0, y.y1, D, FL, "GlossWhite")
    for k in range(3):                  # estantes com chapas e anéis, e o corredor do transelevador
        xc = y.x0 + 4.0 + k * (y.x1 - y.x0 - 8.0) / 2
        for s in (-1, 1):
            x = xc + s * 2.4
            for j in range(int((y.y1 - y.y0 - 4.0) / 2.8) + 1):
                yy = y.y0 + 2.0 + j * 2.8
                part.box((x, yy, (D + h - 1.5) / 2), (0.12, 0.12, h - 1.5 - D), "Body")
            for z in [D + 0.5 + i * 2.2 for i in range(int((h - 2.0) / 2.2))]:
                span(part, x - 1.1, x + 1.1, y.y0 + 2.0, y.y1 - 2.0, z - 0.06, z, "Accent")
                for j in range(int((y.y1 - y.y0 - 4.0) / 2.8)):
                    if rng.random() < 0.7:
                        part.box((x, y.y0 + 3.4 + j * 2.8, z + 0.35), (1.8, 2.2, 0.6), rng.choice(("Metal", "Body", "Livery2")), panel=rng.random())
        span(part, xc - 0.15, xc + 0.15, y.y0 + 1.0, y.y1 - 1.0, h - 1.3, h - 1.1, "Metal")
        yy = y.y0 + (y.y1 - y.y0) * (0.3 + 0.2 * k)
        span(part, xc - 0.5, xc + 0.5, yy - 0.6, yy + 0.6, D, D + 0.5, "Accent")
        span(part, xc - 0.15, xc + 0.15, yy - 0.3, yy + 0.3, D + 0.5, h - 1.3, "Accent")
        R.rounded(part, xc, yy, 0.8, 0.8, 0.1, D + 4.0 + 3.0 * k, D + 4.6 + 3.0 * k, "GlossWhite", bevel=0.05)


def gases(part, rng):
    """Os gases da solda, em vasos brancos atrás de uma tela de lâminas."""
    g = P.GAS_FARM
    x0, x1, y0, y1 = g["x0"], g["x1"], g["y0"], g["y1"]
    for k in range(4):
        T.vessel(part, x0 + 3.6 + k * 5.6, y0 + 4.5, 1.5, 9.0 if k < 3 else 6.5, "GlossWhite")
    for k in range(int((x1 - x0) / 0.5)):
        span(part, x0 + k * 0.5, x0 + k * 0.5 + 0.08, y1 - 0.3, y1 - 0.1, D, D + 7.0, "Body")
    span(part, x0, x1, y1 - 0.3, y1 - 0.1, D + 7.0, D + 7.3, "Livery")


def workshop(part, rng):
    """A oficina vira o laboratório das impressoras de motor: as cabines de vidro acesas, a ilha de inspeção e o berço do estágio pequeno."""
    w = P.WORKSHOP
    for side, y in ((-1, w.y0), (1, w.y1)):
        panel_wall(part, (w.x0, y), (w.x1, y), D, w.eave, (0, side), rng, band=(w.eave - 2.2, w.eave - 0.4), glass=(D + 1.2, D + 6.0))
    panel_wall(part, (w.x0, w.y1), (w.x0, w.y0), D, w.eave, (-1, 0), rng, band=(w.eave - 2.2, w.eave - 0.4))
    hw = w.door_w / 2
    for ya, yb in ((w.y0, w.yc - hw - 0.6), (w.yc + hw + 0.6, w.y1)):
        panel_wall(part, (w.x1, ya), (w.x1, yb), D, w.eave, (1, 0), rng, glass=(D + 0.8, w.eave - 2.6))
    panel_wall(part, (w.x1, w.yc - hw - 0.6), (w.x1, w.yc + hw + 0.6), D + w.door_h + 0.8, w.eave, (1, 0), rng, band=(w.eave - 2.2, w.eave - 0.4))
    span(part, w.x0 - 0.3, w.x1 + 0.6, w.y0 - 0.3, w.y1 + 0.3, w.eave, w.eave + 0.5, "GlossWhite")
    DP.solar(part, w.x0 + 1.0, w.x1 - 1.0, w.y0 + 1.0, w.y1 - 1.0, w.eave + 0.5, 16, 15, 0.3)
    span(part, w.x0, w.x1, w.y0, w.y1, D, FL, "GlossWhite")
    span(part, w.x0, w.x1, w.y0, w.y1, w.eave - 0.3, w.eave, "GlossWhite")
    for k in range(7):                  # linhas de luz no forro
        y = w.y0 + 3.0 + k * (w.width - 6.0) / 6
        span(part, w.x0 + 1.0, w.x1 - 1.0, y - 0.06, y + 0.06, w.eave - 0.34, w.eave - 0.3, "LightPanel")
    b = w.bays[0]
    G.rails_in_deck(part, "x", w.x0 + 2.0, P.FRONT_APRON - 0.5, b.gauge, b.y)
    HN3.cradle(part, w, b)
    for k in range(4):                  # impressoras de motor em cabines de vidro
        x = -24.0 - k * 5.2
        for s in (-1, 1):
            yy = w.yc + s * 7.6
            R.rounded(part, x, yy, 2.0, 1.6, 0.2, D, D + 0.9, "GlossWhite", bevel=0.06)
            for e in (-1, 1):
                span(part, x - 2.0, x + 2.0, yy + e * 1.58 - 0.02, yy + e * 1.58 + 0.02, D + 0.9, D + 3.2, "Glass")
            span(part, x - 2.02, x - 1.98, yy - 1.6, yy + 1.6, D + 0.9, D + 3.2, "Glass")
            R.rounded(part, x, yy, 2.0, 1.6, 0.2, D + 3.2, D + 3.7, "GlossWhite", bevel=0.06)
            span(part, x - 1.8, x + 1.8, yy - 1.4, yy + 1.4, D + 3.16, D + 3.2, "LightPanel")
            put(part, x, yy, D + 0.9, 0, lambda: X.engine(part, full=k % 2 == 0))
            span(part, x + 2.0, x + 2.02, yy - 0.6, yy + 0.6, D + 1.4, D + 2.2, "Screen")
    put(part, -12.0, w.yc + 6.0, D, 0, lambda: X.robot_arm(part, (40.0, -20.0, 60.0, 30.0), "GlossWhite", 1.0))
    for k, dy in enumerate((-2.0, 2.0)):
        put(part, -6.0, w.yc - 6.0 + dy, D, 90 + 180 * k, lambda: R.console(part, rng, modern=True))


def solar_parking(part, y, rng):
    """O antigo pátio de contêineres vira o estacionamento com o teto solar e os carregadores."""
    import build_mission as M  # noqa: PLC0415
    for x in (y.x0 + 5.0, y.x1 - 5.0):
        for k in range(3):
            yy = y.y0 + 3.0 + k * 7.0
            part.tube((x, yy, D), (x, yy, D + 3.6), 0.12, "GlossWhite", 14)
        DP.solar(part, x - 3.2, x + 3.2, y.y0 + 1.0, y.y1 - 1.0, D + 3.6, 3, 8, 0.4)
    M.parked(part, [(y.x0 + 2.5, y.y0 + 2.0 + 2.6 * k, 0) for k in range(7)], rng)
    for k in range(7):
        R.rounded(part, y.x0 + 0.8, y.y0 + 2.8 + 2.6 * k, 0.15, 0.25, 0.05, D, D + 1.4, "GlossWhite", bevel=0.04)
        span(part, y.x0 + 0.95, y.x0 + 0.96, y.y0 + 2.65 + 2.6 * k, y.y0 + 2.95 + 2.6 * k, D + 0.9, D + 1.2, "ScreenLine")


def stacks(part):
    """A exaustão da pintura vira filtros brancos com a faixa da empresa."""
    s = P.STACKS
    for x in s["xs"]:
        z0, z1 = P.LINE_HALL.ridge, s["top"]
        solid_lathe(part, [(1.2, z0), (1.2, z1 - 2.0), (0.9, z1 - 1.0), (0.9, z1), (0.0, z1)], "GlossWhite", 40, (x, s["y"]))
        part.lathe([(1.21, z1 - 6.0), (1.21, z1 - 4.0)], "Livery", 40, offset=(x, s["y"]))
        part.lathe([(1.22, z1 - 3.6), (1.22, z1 - 3.4)], "LightPanel", 40, offset=(x, s["y"]))


def link(part, rng):
    k = P.LINK
    x0, x1, y0, y1, h = k["x0"], k["x1"], k["y0"], k["y1"], k["height"]
    for x, s in ((x0, -1.0), (x1, 1.0)):
        part.quad([(x, y0, D), (x, y1, D), (x, y1, h), (x, y0, h)], "Glass", normal=(s, 0, 0))
        for j in range(int((y1 - y0) / 2.0) + 1):
            part.box((x + s * 0.05, y0 + j * 2.0, (D + h) / 2), (0.12, 0.12, h - D), "Body")
    span(part, x0 - 0.4, x1 + 0.4, y0, y1, h, h + 0.6, "GlossWhite")
    span(part, x0, x1, y0, y1, D, FL, "GlossWhite")
    agv(part, (x0 + x1) / 2, (y0 + y1) / 2, 2.0, 90)


def build(part):
    rng = B.seeded("robotizada")
    B.slab(part, P.footprint(3), "fabrica3")
    workshop(part, rng)
    for h in P.saw_halls(3):
        saw_hall(part, h, B.seeded(h.name))
    for t in P.towers(3):
        tower(part, t, B.seeded(t.name))
    for b in P.blocks(3):
        HN3.office(part, b, B.seeded(b.name))
    for y in P.yards(3):
        (warehouse if y.gantry else solar_parking)(part, y, B.seeded(y.name))
    gases(part, rng)
    link(part, rng)
    warehouse(part, P.WAREHOUSE, rng)
    stacks(part)
    for x, yy in ((41.0, -66.0), (41.0, 36.0), (41.0, 64.0), (41.0, -136.0)):
        G.flood_mast(part, x, yy, 18.0, (0.0, yy * 0.4, 4.0), 1, 4, "GlossWhite")


SHOTS = [("N3", (140.0, 160.0, 125.0), (-72.0, -50.0, 5.0), 26), ("N3_frente", (40.0, -96.0, 10.0), (-10.0, -96.0, 14.0), 22, 0.2),
         ("N3_linha", (-6.0, -105.0, 9.0), (-120.0, -113.0, 3.0), 18, 0.6), ("N3_impressoras", (-80.0, -104.0, 5.0), (-110.0, -113.0, 2.0), 22, 0.6),
         ("N3_torre", (55.0, -150.0, 14.0), (-19.0, -147.0, 30.0), 22, 0.2), ("N3_motores", (-8.0, 48.0, 3.0), (-36.0, 54.0, 1.8), 22, 0.0),
         ("N3_fundos", (-310.0, 125.0, 105.0), (-105.0, -42.0, 5.0), 26), ("N3_cima", (-90.0, -48.0, 480.0), (-90.0, -47.9, 0.0), 34)]
