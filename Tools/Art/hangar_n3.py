"""Nível 3 do galpão de integração: o de ponta. Os três galpões são refeitos como cascas brancas de painéis lisos, com arcos de luz por dentro, fachada de
vidro e portões que sobem em lâminas. O piso é branco; robôs em pórticos e em trilhos cercam o foguete; um átrio com jardim liga o pesado ao principal."""

import math

from mathutils import Matrix, Vector

import build_depot as DP
import build_hangar as B
import build_mission as M
import hangar_params as H
import lab_props as X
import pad_props as G
import props as R
from lab_props import solid_lathe

D, TAU = H.DECK_Z, 2 * math.pi
span, put, rail = G.span, G.put, G.rail
EXP = 0.4                       # o expoente da seção: perto de um retângulo de cantos bem redondos
HOOD = 4.0                      # a casca avança sobre o portão
FL = D + 0.02                   # o piso branco


def height(h):
    return H.N3_HEIGHT[h.name]


def section(h, inset=0.0, n=48):
    """A seção da casca, de y0 a y1 pelo alto, reamostrada por comprimento: [(y, z), ...]."""
    W, Hh = h.width / 2 - inset, height(h) - D - inset
    dense = []
    for k in range(801):
        a = math.pi * k / 800
        c, s = math.cos(a), math.sin(a)
        dense.append((h.yc - W * math.copysign(abs(c) ** EXP, c), D + Hh * abs(s) ** EXP))
    L = [0.0]
    for (ya, za), (yb, zb) in zip(dense, dense[1:]):
        L.append(L[-1] + math.hypot(yb - ya, zb - za))
    out, j = [], 0
    for k in range(n + 1):
        t = L[-1] * k / n
        while j < len(L) - 2 and L[j + 1] < t:
            j += 1
        f = (t - L[j]) / max(L[j + 1] - L[j], 1e-9)
        out.append((dense[j][0] + (dense[j + 1][0] - dense[j][0]) * f, dense[j][1] + (dense[j + 1][1] - dense[j][1]) * f))
    return out


def roof_at(h, y, inset=0.0):
    """A altura da casca em y."""
    W, Hh = h.width / 2 - inset, height(h) - D - inset
    u = min(abs(y - h.yc) / W, 1.0)
    return D + Hh * max(1.0 - u ** (1 / EXP), 0.0) ** EXP


def sheet(part, rows, slot, centre, way=1, panel=0.0):
    n0 = len(part.bm.faces)
    part.grid(rows, slot, [[(panel, 0.0)] * len(rows[0])] * len(rows))
    part.bm.faces.ensure_lookup_table()
    for f in part.bm.faces[n0:]:
        f.normal_update()
        c = f.calc_center_median()
        if f.normal.dot(Vector((0, c.y - centre[0], c.z - centre[1]))) * way < 0:
            f.normal_flip()


def shell(part, h, rng):
    """A casca: painéis brancos com juntas, faixa da empresa embaixo, claraboias e o teto solar no lado +Y, costelas a cada dois vãos e, por
    dentro, o forro branco com os arcos de luz."""
    sec, inner = section(h), section(h, 0.9)
    centre = (h.yc, D + (height(h) - D) * 0.35)
    xs = B.frames(h)
    x_end = h.x1 + HOOD
    cuts = xs[:-1] + [x_end]
    n = len(sec) - 1
    roofline = lambda t: abs(t - 0.5) < 0.30  # noqa: E731
    for i, (xa, xb) in enumerate(zip(cuts, cuts[1:])):
        for j in range(n):
            t = (j + 0.5) / n
            (ya, za), (yb, zb) = sec[j], sec[j + 1]
            g = 0.03
            q = lambda x, y, z: Vector((x, y, z))  # noqa: E731
            slot = "Livery" if j in (2, n - 3) else "Body"
            if i % 2 and 0.36 < t < 0.44:
                slot = "Glass"
            rows = [[q(xa + g, ya, za), q(xa + g, yb, zb)], [q(xb - g, ya, za), q(xb - g, yb, zb)]]
            sheet(part, [[p.lerp(r[1], g / max((r[1] - r[0]).length, 0.1)) if k == 0 else r[1].lerp(r[0], g / max((r[1] - r[0]).length, 0.1)) for k, p in enumerate(r)] for r in rows],
                  slot, centre, panel=rng.random() * 0.5)
            if 0.56 < t < 0.80 and slot == "Body":       # teto solar, rente à casca
                nrm = Vector((0, -(zb - za), yb - ya)).normalized()
                if nrm.z < 0:
                    nrm = -nrm
                off = nrm * 0.10
                for k in range(int((xb - xa) / 2.05)):
                    x0, x1 = xa + 0.25 + k * 2.05, xa + 0.25 + k * 2.05 + 1.95
                    part.quad([q(x0, ya, za) + off, q(x1, ya, za) + off, q(x1, yb, zb) + off, q(x0, yb, zb) + off], "Solar", normal=nrm)
    for x in cuts:                      # o fundo das juntas
        pass
    rows = [[Vector((x, y, z)) for y, z in section(h, 0.12)] for x in (cuts[0], x_end)]
    sheet(part, rows, "Dark", centre)
    sheet(part, [[Vector((x, y, z)) for y, z in inner] for x in (h.x0 + 0.5, x_end)], "GlossWhite", centre, -1)
    for k, x in enumerate(xs):          # costelas por fora e arcos de luz por dentro
        if k % 2 == 0 or x == xs[-1]:
            pts = [Vector((min(x, h.x1), y, z)) for y, z in section(h, -0.30)]
            part.sweep(pts, [0.22] * len(pts), "Body", sides=8)
        x_ = min(max(x, h.x0 + 1.0), h.x1 - 0.5)
        pts = [Vector((x_, y, z)) for y, z in section(h, 0.95)]
        part.sweep(pts[2:-2], [0.07] * (len(pts) - 4), "LightPanel", sides=6)
    # a borda do capô sobre o portão, com a linha de luz
    out, inn = section(h), section(h, 0.9)
    for (ya, za), (yb, zb), (yc, zc), (yd, zd) in zip(out, out[1:], inn, inn[1:]):
        part.quad([(x_end, ya, za), (x_end, yb, zb), (x_end, yd, zd), (x_end, yc, zc)], "Body", normal=(1, 0, 0))
    edge = [Vector((x_end + 0.02, y, z)) for y, z in section(h, 0.45)]
    part.sweep(edge[1:-1], [0.06] * (len(edge) - 2), "LightPanel", sides=6)
    span(part, h.x0 - 0.3, x_end + 0.3, h.y0 - 0.4, h.y1 + 0.4, D, D + 0.45, "Livery2")


def facade(part, h, rng):
    """A fachada de vidro, recuada sob o capô, com o vão do portão e as lâminas do portão erguidas no alto."""
    x = h.x1 + 0.1
    hw = h.door_w / 2
    yl, yr = h.yc - hw, h.yc + hw
    zd = D + h.door_h
    n = round(h.width / 2.4)
    for k in range(n):
        ya, yb = h.y0 + 0.9 + (h.width - 1.8) * k / n, h.y0 + 0.9 + (h.width - 1.8) * (k + 1) / n
        ym = (ya + yb) / 2
        za, zb = roof_at(h, ya, 0.9), roof_at(h, yb, 0.9)      # o topo segue a curva da casca
        z0 = zd + 2.6 if yl - 0.6 < ym < yr + 0.6 else D + 0.45
        if min(za, zb) - z0 < 0.3:
            continue
        for dx, nx in ((0.0, 1), (-0.06, -1)):
            part.quad([(x + dx, ya, z0), (x + dx, yb, z0), (x + dx, yb, zb), (x + dx, ya, za)], "Glass", normal=(nx, 0, 0))
        part.beam((x + 0.06, ya, z0), (x + 0.06, ya, za), 0.16, "Body", height=0.10)
        for z in range(int(z0) + 3, int(min(za, zb)), 3):
            part.box((x + 0.05, ym, float(z)), (0.12, yb - ya, 0.07), "Body")
    for y in (yl - 0.6, yr + 0.6):      # as colunas do vão, com as guias das lâminas
        span(part, x - 0.4, x + 0.6, y - 0.6, y + 0.6, D, zd + 2.6, "Body")
        span(part, x + 0.6, x + 0.66, y - 0.15, y + 0.15, D + 0.3, zd + 2.4, "Accent")
    for k in range(6):                  # as lâminas do portão, recolhidas
        z = zd + 0.25 + k * 0.38
        R.rounded(part, x + 0.75, h.yc, 0.22, hw + 0.4, 0.08, z, z + 0.34, "Body" if k != 3 else "Livery", bevel=0.05)
    span(part, x - 0.2, x + 1.1, yl - 1.2, yr + 1.2, zd + 2.55, zd + 2.75, "Livery2")
    span(part, x + 0.66, x + 0.70, yl - 0.5, yr + 0.5, zd + 2.62, zd + 2.68, "LightPanel")
    for s, y in ((-1, h.y0 + 0.9 + 1.6), (1, h.y1 - 0.9 - 1.6)):        # porta de pessoas, com o toldo
        span(part, x + 0.02, x + 0.1, y - 1.0, y + 1.0, D + 0.45, D + 2.8, "Glass")
        span(part, x, x + 1.6, y - 1.4, y + 1.4, D + 3.0, D + 3.15, "Livery")
        span(part, x + 1.4, x + 1.6, y - 1.4, y + 1.4, D + 2.9, D + 3.0, "LightPanel")
    span(part, h.x0 - 0.05, h.x0, h.y0 + 1.0, h.y1 - 1.0, D + 0.45, D + 2.0, "Livery")


def floor(part, h):
    span(part, h.x0 + 0.9, h.x1 + HOOD, h.y0 + 0.9, h.y1 - 0.9, D, FL, "GlossWhite")
    for b in h.bays:                    # o caminho do foguete: duas linhas acesas no piso
        hwid = b.rocket.half_width + 3.0
        for s in (-1, 1):
            span(part, h.x0 + 3.0, h.x1 + HOOD, b.y + s * hwid - 0.05, b.y + s * hwid + 0.05, FL, FL + 0.006, "ScreenLine")
        G.rails_in_deck(part, "x", h.x0 + 2.0, H.FRONT_APRON - 0.5, b.gauge, b.y)


def cradle(part, h, b):
    """O berço autopropelido: uma longarina branca de cantos redondos, as rodas escondidas, as selas e a luz embaixo."""
    rk = b.rocket
    top = rk.axis_z - rk.radius - 0.6
    x0, x1 = b.x_engines - rk.length - 1.0, b.x_engines + 1.5
    for s in (-1, 1):
        y = b.y + s * b.gauge / 2
        R.rounded(part, (x0 + x1) / 2, y, (x1 - x0) / 2, 0.42, 0.30, D + 0.35, top, "GlossWhite", bevel=0.12)
        span(part, x0 + 0.4, x1 - 0.4, y - 0.30, y + 0.30, D + 0.08, D + 0.35, "Dark")
        span(part, x0 + 0.6, x1 - 0.6, y - 0.43, y + 0.43, D + 0.40, D + 0.46, "Livery")
        span(part, x0 + 0.5, x1 - 0.5, y - 0.36, y + 0.36, D + 0.34, D + 0.36, "LightPanel")
    n = max(3, round(rk.length / 10.0))
    for i in range(n + 1):
        x = b.x_engines - 2.0 - (rk.length - 5.0) * i / n
        R.rounded(part, x, b.y, 0.45, max(b.gauge, 2 * rk.half_width) / 2 + 0.5, 0.2, top - 0.5, top, "GlossWhite", bevel=0.08)
        for off in rk.core_offsets():
            B.saddle(part, x, b.y + off, rk, top)
    R.rounded(part, x1 + 0.4, b.y, 0.5, b.gauge / 2 + 0.4, 0.25, D + 0.3, top, "Accent", bevel=0.1)
    span(part, x1 + 0.88, x1 + 0.92, b.y - 0.8, b.y + 0.8, top - 0.6, top - 0.3, "ScreenLine")


def portal(part, b, x):
    """Pórtico de inspeção que anda por cima do foguete: o arco branco, as câmeras e os braços de varredura."""
    rk = b.rocket
    W, top = rk.half_width + 1.9, rk.axis_z + rk.radius + 1.6
    arc = [(b.y - W * math.copysign(abs(math.cos(a)) ** 0.5, math.cos(a)), D + 0.4 + (top - D - 0.4) * abs(math.sin(a)) ** 0.5) for a in (math.pi * k / 40 for k in range(41))]
    for dx in (-0.6, 0.6):
        part.sweep([(x + dx, y, z) for y, z in arc], [0.24] * 41, "GlossWhite", sides=12)
    for k in range(0, 41, 4):
        y, z = arc[k]
        part.tube((x - 0.6, y, z), (x + 0.6, y, z), 0.12, "GlossWhite", 12, caps=True)
        if 0 < k < 40:
            c = Vector((0, b.y - y, rk.axis_z - z)).normalized()
            p = Vector((x, y, z)) + c * 0.3
            part.tube(p, p + c * 0.25, 0.07, "Dark", 12, caps=True)
            part.tube(p + c * 0.25, p + c * 0.27, 0.05, "Glass", 12, caps=True)
    part.sweep([(x, y, z) for y, z in [(b.y - W * math.copysign(abs(math.cos(a)) ** 0.5, math.cos(a)) * 0.985, D + 0.4 + (top - D - 0.4) * abs(math.sin(a)) ** 0.5 * 0.985) for a in (math.pi * k / 40 for k in range(41))][2:-2]], [0.05] * 37, "LightPanel", sides=6)
    for s in (-1, 1):
        y = b.y + s * W
        R.rounded(part, x, y, 1.3, 0.55, 0.2, D, D + 0.5, "Accent", bevel=0.1)
        span(part, x - 1.0, x + 1.0, y - 0.56, y - 0.54 if s > 0 else y + 0.56, D + 0.15, D + 0.35, "ScreenLine")


def robots(part, h, b):
    """Robôs de seis eixos em carros sobre trilhos, dos dois lados do foguete."""
    rk = b.rocket
    for s in (-1, 1):
        y = b.y + s * (rk.half_width + 4.4)
        x0, x1 = b.x_engines - rk.length + 2.0, b.x_engines - 4.0
        span(part, x0, x1, y - 0.45, y + 0.45, FL, FL + 0.12, "Dark")
        span(part, x0, x1, y - 0.06, y + 0.06, FL + 0.12, FL + 0.15, "Metal")
        n = max(2, round((x1 - x0) / 16.0))
        for k in range(n):
            x = x0 + 5.0 + (x1 - x0 - 10.0) * k / max(1, n - 1)
            R.rounded(part, x, y, 0.9, 0.7, 0.2, FL + 0.12, FL + 0.75, "GlossWhite", bevel=0.08)
            span(part, x - 0.85, x + 0.85, y - 0.71, y - 0.69 if s > 0 else y + 0.71, FL + 0.45, FL + 0.55, "ScreenLine")
            pose = (0.0, -30.0 + 8 * k, 75.0 - 6 * k, 35.0)
            put(part, x, y, FL + 0.75, -90 * s, lambda p=pose: X.robot_arm(part, p, "GlossWhite", 1.35))


def rear(part, h, rng):
    """O fundo da nave: o telão, a sala de controle de vidro em balanço e os laboratórios embaixo dela."""
    x0, z = h.x0 + 0.9, D + 7.0
    w = min(h.width - 10.0, 34.0)
    part.transformed(Matrix.Translation((x0 + 0.1, h.yc, z + 3.0)), lambda: (span(part, -0.08, -0.01, -w / 2, w / 2, -0.1, 7.2, "Dark"), R.screen(part, R.flat(), -w / 2 + 0.1, w / 2 - 0.1, 0, 7.0, "launch", rng, segs=4)))
    cw = min(h.width - 14.0, 26.0) / 2
    xa, xb = x0, x0 + 7.0
    R.rounded(part, (xa + xb) / 2, h.yc, (xb - xa) / 2, cw, 0.8, z - 0.6, z, "GlossWhite", bevel=0.15)
    span(part, xb - 0.10, xb - 0.02, h.yc - cw + 0.6, h.yc + cw - 0.6, z, z + 2.5, "Glass")
    for k in range(9):
        part.box((xb - 0.05, h.yc - cw + 0.6 + k * (2 * cw - 1.2) / 8, z + 1.25), (0.08, 0.06, 2.5), "Body")
    R.rounded(part, (xa + xb) / 2, h.yc, (xb - xa) / 2, cw, 0.8, z + 2.5, z + 2.9, "GlossWhite", bevel=0.15)
    span(part, xa + 0.5, xb - 0.6, h.yc - cw + 1.0, h.yc + cw - 1.0, z + 2.48, z + 2.5, "LightPanel")
    for k in range(5):
        y = h.yc - cw + 2.6 + k * (2 * cw - 5.2) / 4
        put(part, xb - 1.6, y, z, 0, lambda: R.console(part, rng, modern=True))
        put(part, xb - 2.6, y, z, 0, lambda: R.chair(part))
    span(part, xb - 0.02, xb + 0.02, h.yc - cw, h.yc + cw, z - 0.6, z - 0.5, "LightPanel")
    for k in range(4):                  # laboratórios de vidro embaixo
        y = h.yc - cw + 1.0 + k * (2 * cw - 2.0) / 4
        y2 = y + (2 * cw - 2.0) / 4 - 0.3
        span(part, xb - 0.6, xb - 0.5, y, y2, FL, z - 0.6, "Glass")
        put(part, xa + 2.2, (y + y2) / 2, FL, 0, lambda: X.lab_bench(part, y2 - y - 0.8, rng, ("elec", "chem", "bio", "elec")[k]))
    n = 22
    for k in range(n):                  # a escada de um lance, branca
        part.box((xb + 0.6 + k * 0.30, h.yc + cw + 1.6, z - 0.15 - k * (z - FL) / n), (0.32, 1.6, 0.05), "GlossWhite")
    for q in (-1, 1):
        y = h.yc + cw + 1.6 + q * 0.85
        part.beam((xb + 0.4, y, z - 0.05), (xb + 0.6 + n * 0.30, y, FL), 0.04, "Glass", height=1.0)


def office(part, b, rng):
    """O bloco de apoio refeito: lajes brancas de borda arredondada, vidro recuado, lâminas e o teto solar."""
    floors = b.floors
    x0, x1, y0, y1 = b.x0, b.x1, b.y0, b.y1
    xc, yc, hx, hy = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
    for f in range(floors + 1):
        z = D + f * b.floor_h
        R.rounded(part, xc, yc, hx, hy, 0.9, z, z + 0.45, "GlossWhite", bevel=0.12)
        if f < floors:
            R.rounded(part, xc, yc, hx - 0.8, hy - 0.8, 0.5, z + 0.45, z + b.floor_h, "Glass")
            span(part, x0 + 1.4, x1 - 1.4, y0 + 1.4, y1 - 1.4, z + b.floor_h - 0.06, z + b.floor_h - 0.02, "LightPanel")
    for x in [x0 + 1.0 + k * 1.6 for k in range(int((x1 - x0 - 2.0) / 1.6) + 1)]:
        for y in (y0 + 0.4, y1 - 0.4):
            span(part, x - 0.06, x + 0.06, y - 0.25, y + 0.25, D + 0.45, D + floors * b.floor_h, "Body")
    for y in [y0 + 1.0 + k * 1.6 for k in range(int((y1 - y0 - 2.0) / 1.6) + 1)]:
        span(part, x0 + 0.15, x0 + 0.65, y - 0.06, y + 0.06, D + 0.45, D + floors * b.floor_h, "Body")
    top = D + floors * b.floor_h + 0.45
    DP.solar(part, x0 + 1.0, x1 - 1.0, y0 + 1.0, y1 - 1.0, top + 0.4, max(2, int((x1 - x0) / 2.4)), max(2, int((y1 - y0) / 1.3)), 0.35)
    for x in (x0 + 1.5, x1 - 1.5):
        for y in (y0 + 1.5, y1 - 1.5):
            part.box((x, y, top + 0.2), (0.1, 0.1, 0.4), "Metal")


def atrium(part, rng):
    """O átrio entre o pesado e o principal: abóbada de vidro com costelas brancas, piso de madeira, árvores e a escada para a passarela do alto."""
    x0, x1 = -96.0, -4.0
    ya, yb = H.HEAVY_HALL.y1, H.MAIN_HALL.y0
    yc, w = (ya + yb) / 2, (yb - ya) / 2
    span(part, x0, x1, ya + 0.6, yb - 0.6, D, D + 0.08, "Oak")
    zb, rise = D + 9.0, 3.0
    vault = [(yc + w * math.cos(a), zb + rise * math.sin(a)) for a in (math.pi * k / 16 for k in range(17))]
    n = round((x1 - x0) / 4.0)
    for k in range(n + 1):
        x = x0 + (x1 - x0) * k / n
        part.sweep([(x, y, z) for y, z in vault], [0.12] * 17, "Body", sides=8)
        for y in (ya + 1.0, yb - 1.0):
            if k % 2 == 0:
                part.box((x, y, (D + zb) / 2), (0.3, 0.3, zb - D), "Body")
    for y in (yc - 2.0, yc + 2.0):      # duas linhas de luz sob a abóbada, e a luz dos canteiros
        span(part, x0 + 1.0, x1 - 1.0, y - 0.08, y + 0.08, zb + rise * 0.82, zb + rise * 0.82 + 0.05, "LightPanel")
    for x in (-86.0, -66.0, -46.0, -26.0, -12.0):
        part.lathe([(1.42, D + 0.56), (1.50, D + 0.56)], "LightPanel", 40, offset=(x, yc))
    for (y0, z0), (y1, z1) in zip(vault, vault[1:]):
        part.quad([(x0, y0, z0), (x1, y0, z0), (x1, y1, z1), (x0, y1, z1)], "Glass", normal=(0, (y1 + y0) / 2 - yc, 1))
    for (y0, z0), (y1, z1) in zip(vault, vault[1:]):        # a frente é aberta: só o vidro do arco, acima da entrada
        part.quad([(x1, y0, zb), (x1, y1, zb), (x1, y1, z1), (x1, y0, z0)], "Glass", normal=(1, 0, 0))
    span(part, x1 - 0.3, x1 + 0.2, ya + 1.0, yb - 1.0, zb - 0.5, zb, "Body")
    span(part, x1 + 0.2, x1 + 0.24, ya + 1.2, yb - 1.2, zb - 0.45, zb - 0.05, "Livery")
    for x in (-86.0, -66.0, -46.0, -26.0, -12.0):
        put(part, x, yc, D + 0.08, 0, lambda: (solid_lathe(part, [(1.6, 0.0), (1.6, 0.55), (1.45, 0.55), (1.45, 0.45), (0.0, 0.45)], "GlossWhite", 40),
                                               solid_lathe(part, [(1.45, 0.47), (0.0, 0.49)], "Bark", 40), put(part, 0, 0, 0.48, 0, lambda: R.tree(part, rng, 6.5, 2.6))))
        put(part, x + 5.0, yc + 1.2, D + 0.08, 90, lambda: R.bench(part, 2.0))
    span(part, x0, x1, ya + 0.7, ya + 2.6, D + 6.0, D + 6.25, "GlossWhite")       # a passarela do alto, encostada no pesado
    rail(part, (x0, ya + 2.55, D + 6.25), (x1 - 0.5, ya + 2.55, D + 6.25), "Metal")


def garden(part, rng):
    """Os canteiros entre os galpões, na frente, com árvores e bancos."""
    for (x0, x1, y0, y1) in ((4.0, 40.0, -30.5, -23.5), (4.0, 40.0, 23.5, 26.5), (-41.0, -12.0, 59.0, 63.0)):
        R.lawn(part, x0, x1, y0, y1, D, rng, density=10.0)
        for k in range(int((x1 - x0) / 9.0)):
            x = x0 + 4.5 + k * 9.0
            put(part, x, (y0 + y1) / 2, D + 0.08, 0, lambda: R.tree(part, rng, 6.0, 2.2, 2600))


def apron(part):
    for x, y in ((43.0, -30.0), (43.0, 30.0), (43.0, 60.0), (-30.0, -89.2), (-110.0, -89.2)):
        G.flood_mast(part, x, y, 18.0, (0.0, y * 0.5, 4.0), 1, 4, "GlossWhite")
    top = H.top_z(3)                    # para-raios no alto do pesado: o ponto mais alto
    h = H.HEAVY_HALL
    for x in (h.x0 + 8.0, -8.0):
        part.tube((x, h.yc, height(h) - 0.1), (x, h.yc, top - 0.05), 0.04, "Metal", 10)
        part.lathe([(0.04, top - 0.05), (0.0, top)], "Nozzle", 10, offset=(x, h.yc))
        G.lamp(part, x + 0.3, h.yc, height(h) + 0.4, 0.18)


def build(part):
    rng = B.seeded("ponta")
    B.slab(part, H.footprint(3), "laje3")
    for h in H.halls(3):
        hr = B.seeded(h.name)
        floor(part, h)
        shell(part, h, hr)
        facade(part, h, hr)
        rear(part, h, hr)
        for b in h.bays:
            cradle(part, h, b)
            robots(part, h, b)
            for x in (b.x_engines - b.rocket.length * 0.28, b.x_engines - b.rocket.length * 0.72):
                portal(part, b, x)
    for b in H.blocks(3):
        office(part, b, B.seeded(b.name))
    atrium(part, rng)
    garden(part, rng)
    apron(part)


SHOTS = [("N3", (130.0, 185.0, 120.0), (-70.0, -18.0, 0.0), 22), ("N3_frente", (60.0, -40.0, 9.0), (-10.0, -40.0, 16.0), 22, 0.2), ("N3_dentro", (-6.0, -52.0, 14.0), (-120.0, -59.0, 6.0), 18, 0.4),
         ("N3_robos", (-30.0, -73.0, 4.5), (-60.0, -60.0, 5.0), 22, 0.4), ("N3_principal", (-4.0, 0.5, 11.0), (-80.0, 0.0, 4.0), 18, 0.4), ("N3_controle", (-60.0, 8.0, 9.0), (-96.0, 0.0, 8.0), 22, 0.4),
         ("N3_atrio", (4.0, -25.0, 2.6), (-40.0, -27.5, 4.5), 22, 0.5), ("N3_fundos", (-250.0, 130.0, 85.0), (-70.0, -25.0, 5.0), 24), ("N3_cima", (-60.0, -15.0, 360.0), (-60.0, -14.0, 0.0), 30)]
