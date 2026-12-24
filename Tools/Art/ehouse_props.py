"""A casa elétrica da plataforma industrial, para os geradores que rodam dentro do Blender: um prédio pré-fabricado sobre uma estrutura de aço, com
telhado de duas águas, portas, grelhas, ar-condicionado e a passagem dos cabos, e o transformador que a alimenta.

No sistema da peça: 7,5 m em X, 12 m em Y, o centro em (0, 0) e o piso em z = 0. A frente é +X. `ground` é a altura do chão. As portas, as grelhas e o
ar-condicionado são os de container_props.py.
"""

import math

from mathutils import Vector

import container_props as CT
import props as R
from lab_props import solid_lathe

HX, HY, H = 3.75, 6.0, 3.10         # meia largura, meio comprimento e a altura das paredes
RISE, EAVE = 0.55, 0.28             # quanto o telhado sobe até a cumeeira e o beiral
TRAY = (0.85, 1.95, 1.62, 2.16)     # a passagem dos cabos na frente: y e z


def face_x(s):
    return lambda u, out, z: (s * (HX + out), u, z)


def face_y(s):
    return lambda u, out, z: (u, s * (HY + out), z)


def double_door(part, f, u0, u1, z0, z1):
    """A porta dos equipamentos: duas folhas recuadas no marco, com a grelha embaixo, as dobradiças, o puxador e a barra que trava a folha parada."""
    w = 0.06
    CT.frame(part, f, u0, u1, z0, z1, w, sill=False)
    CT.box(part, f, u0 + w, u1 - w, -0.10, 0.020, z0, z0 + 0.022, "Metal")
    m, lo, hi, o = (u0 + u1) / 2, z0 + 0.028, z1 - w - 0.004, -0.030
    CT.box(part, f, u0 + w, u1 - w, -0.10, o - 0.040, lo - 0.006, hi + 0.004, "Dark")
    for s in (-1, 1):
        a, b = sorted((m + s * 0.005, m + s * ((u1 - u0) / 2 - w - 0.004)))
        CT.box(part, f, a, b, o - 0.042, o, lo, hi, "Livery2")
        CT.box(part, f, a + 0.015, b - 0.015, o - 0.001, o + 0.003, lo + 0.015, lo + 0.16, "Metal")
        CT.box(part, f, a + 0.12, b - 0.12, o - 0.001, o + 0.004, lo + 0.28, lo + 0.78, "Dark")
        for k in range(9):
            z = lo + 0.305 + k * 0.053
            CT.box(part, f, a + 0.12, b - 0.12, o + 0.002, o + 0.014, z, z + 0.030, "Livery2")
        e = m + s * ((u1 - u0) / 2 - w)
        for t in (0.12, 0.5, 0.88):
            z = lo + (hi - lo) * t
            CT.rod(part, f, (e, o + 0.008, z - 0.06), (e, o + 0.008, z + 0.06), 0.012, "Metal")
    CT.box(part, f, m - 0.022, m + 0.022, o - 0.001, o + 0.010, lo, hi, "Metal")            # o mata-junta
    u, z = m + 0.12, lo + 1.02
    CT.box(part, f, u - 0.024, u + 0.024, o - 0.001, o + 0.009, z - 0.12, z + 0.08, "Metal")
    CT.rod(part, f, (u, o + 0.005, z), (u, o + 0.052, z), 0.011, "Metal")
    CT.rod(part, f, (u, o + 0.048, z), (u + 0.13, o + 0.048, z), 0.010, "Metal")
    for s in (-1, 1):                           # o aviso de alta tensão em cada folha
        c = m + s * (u1 - u0) * 0.24
        CT.box(part, f, c - 0.10, c + 0.10, o - 0.001, o + 0.005, lo + 1.45, lo + 1.65, "Accent")
        CT.box(part, f, c - 0.012, c + 0.012, o + 0.003, o + 0.007, lo + 1.52, lo + 1.62, "Dark")
        CT.box(part, f, c - 0.012, c + 0.012, o + 0.003, o + 0.007, lo + 1.48, lo + 1.50, "Dark")
    CT.hood(part, f, u0 - 0.10, u1 + 0.10, z1 + 0.02, 0.40)
    CT.box(part, f, m - 0.16, m + 0.16, 0.05, 0.12, z1 + 0.012, z1 + 0.036, "Dark")
    CT.box(part, f, m - 0.14, m + 0.14, 0.058, 0.112, z1 + 0.006, z1 + 0.014, "LightPanel")


def roof(part, ground):
    """As duas águas de telha metálica, com as costuras em pé, a cumeeira, os oitões, as calhas e as descidas até o chão, e dois exaustores."""
    zr, x1, y1 = H + RISE, HX + EAVE, HY + EAVE
    drop = lambda x: zr - RISE * abs(x) / HX  # noqa: E731
    for s in (-1, 1):
        a, b = Vector((0, 0, zr)), Vector((s * x1, 0, drop(x1)))
        n = Vector((s * RISE, 0, HX)).normalized()
        part.beam(a, b, 2 * y1, "Livery", height=0.06, up=n)
        m = 25
        for k in range(m + 1):
            y = Vector((0, -y1 + 0.02 + (2 * y1 - 0.04) * k / m, 0))
            part.beam(a + y + n * 0.045, b + y + n * 0.045, 0.022, "Livery", height=0.045, up=n)
        for t in (-1, 1):                       # a testeira do oitão
            q = Vector((0, t * (y1 - 0.015), 0))
            part.beam(a + q - n * 0.08, b + q - n * 0.08, 0.03, "Livery", height=0.20, up=n)
        xg, zg = s * (x1 + 0.05), drop(x1) - 0.05
        for c, e, z, h in ((xg, 0.12, zg - 0.05, 0.012), (xg - 0.056, 0.012, zg, 0.11), (xg + 0.056, 0.012, zg, 0.11)):
            part.box((c, 0, z), (e, 2 * y1, h), "Metal")
        for t in (-1, 1):
            part.box((xg, t * (y1 - 0.006), zg), (0.12, 0.012, 0.11), "Metal")
            y = t * (HY - 0.09)                 # a descida: da calha volta para a parede e segue a coluna
            pts = [(xg, y, zg - 0.04), (xg, y, zg - 0.18), (s * (HX + 0.06), y, zg - 0.42), (s * (HX + 0.06), y, ground - 0.02)]
            part.box((s * (HX + 0.10), y, ground + 0.03), (0.36, 0.30, 0.06), "Concrete")        # a caixa de drenagem
            part.sweep(pts, [0.045] * 4, "Metal", sides=12, cap=True)
            for z in (0.5, 1.5, 2.5):
                part.box((s * (HX + 0.03), y, z), (0.08, 0.13, 0.03), "Metal")
            part.quad([(-HX if s < 0 else 0, t * (HY - 0.02), H - 0.02), (0 if s < 0 else HX, t * (HY - 0.02), H - 0.02), (0, t * (HY - 0.02), zr - 0.02)], "Body", normal=(0, t, 0))
    part.box((0, 0, zr + 0.055), (0.34, 2 * y1, 0.02), "Livery")
    for y in (-3.0, 3.0):                       # os exaustores, na cumeeira
        R.rounded(part, 0, y, 0.34, 0.34, 0.04, zr - 0.08, zr + 0.22, "Metal", bevel=0.02)
        solid_lathe(part, [(0.24, zr + 0.22), (0.24, zr + 0.40), (0.42, zr + 0.42), (0.42, zr + 0.50), (0.22, zr + 0.60), (0.0, zr + 0.62)], "Metal", 28, (0, y))


def house(part, ground):
    e, w = face_x(1), face_x(-1)
    big, way, win = (-4.75, -2.95, 0.05, 2.50), (-1.35, -0.35, 0.05, 2.20), (-0.80, 0.80, 1.05, 2.05)
    # a estrutura: as vigas em I, os blocos e as colunas
    for x in (-3.45, 0.0, 3.45):
        for z, b in ((-0.25, 0.20), (-0.02, 0.20)):
            part.box((x, 0, z), (b, 2 * HY - 0.06, 0.025), "Metal")
        part.box((x, 0, -0.135), (0.02, 2 * HY - 0.06, 0.22), "Metal")
        for y in (-5.2, -1.75, 1.75, 5.2):
            part.box((x, y, (ground - 0.262) / 2), (0.55, 0.55, -0.262 - ground), "Concrete")
            part.box((x, y, -0.258), (0.36, 0.36, 0.03), "Metal")
    part.box((0, 0, 0.0), (2 * HX - 0.10, 2 * HY - 0.10, 0.06), "Dark")
    for sx in (-1, 1):
        for sy in (-1, 1):
            part.box((sx * (HX - 0.08), sy * (HY - 0.08), H / 2), (0.17, 0.17, H), "Livery")
    for f, L, holes in ((e, 2 * HY, [big, way, TRAY]), (w, 2 * HY, []), (face_y(1), 2 * HX, [win]), (face_y(-1), 2 * HX, [])):
        u = L / 2 - 0.15
        gaps = sorted(h[:2] for h in holes if h[2] < 0.15)          # o rodapé para nas portas
        for a, b in zip([-u] + [g[1] for g in gaps], [g[0] for g in gaps] + [u]):
            CT.box(part, f, a, b, -0.09, -0.006, -0.03, 0.16, "Livery")
        CT.box(part, f, -u, u, -0.09, -0.006, H - 0.16, H, "Livery")
        CT.corrugated(part, f, L, "Body", holes, z0=0.15, z1=H - 0.15, period=0.42, depth=0.030)
    double_door(part, e, *big)
    CT.door(part, e, *way)
    CT.steps(part, e, big[0], big[1], big[2] + 0.012, ground, 3)
    CT.steps(part, e, way[0], way[1], way[2] + 0.012, ground, 3)
    CT.window(part, face_y(1), *win)
    # a passagem dos cabos: a moldura e os módulos de borracha
    a, b, c, d = TRAY
    CT.frame(part, e, a, b, c, d, 0.07, front=0.05, slot="Metal")
    CT.box(part, e, a + 0.06, b - 0.06, -0.09, 0.030, c + 0.06, d - 0.06, "Dark")
    CT.box(part, e, 0.02, 0.30, -0.030, -0.022, 1.45, 1.65, "GlossWhite")       # a placa da casa
    CT.box(part, e, 0.04, 0.28, -0.023, -0.020, 1.59, 1.63, "Livery")
    for k in range(2):
        CT.box(part, e, 0.05, 0.25 - 0.06 * k, -0.023, -0.020, 1.53 - 0.035 * k, 1.542 - 0.035 * k, "Dark")
    CT.panel_board(part, e, 2.55, 0.95, ground)
    for u in (3.70, 5.05):
        CT.air_unit(part, e, u, 1.25, 1.05, 0.78, 0.40)
    for u in (-4.6, -2.3, 2.3, 4.6):
        CT.air_unit(part, w, u, 0.75, 1.05, 0.78, 0.40)
    for f, us in ((e, (3.0, 4.4)), (w, (-3.45, 0.0, 3.45)), (face_y(1), (-2.5, 2.5)), (face_y(-1), (-2.5, 2.5))):
        for u in us:
            CT.louver(part, f, u, 2.45, 0.70, 0.36)
    for s in (-1, 1):                           # o aterramento, do pé da coluna à caixa de inspeção
        p = (HX - 0.02, s * (HY - 0.30))
        part.sweep([(p[0], p[1], 0.06), (p[0] + 0.05, p[1], 0.0), (p[0] + 0.05, p[1], ground + 0.10), (p[0] + 0.20, p[1], ground + 0.03)], [0.012] * 4, "Nozzle", sides=8, cap=True)
        solid_lathe(part, [(0.17, ground), (0.17, ground + 0.05), (0.0, ground + 0.05)], "Concrete", 20, (p[0] + 0.20, p[1]))
    roof(part, ground)


def transformer(part, x, y, ground, wall):
    """O transformador, numa bacia que segura o óleo, com os radiadores, o tanque de expansão, a caixa dos cabos de alta tensão e o duto até a parede
    da casa, em y = `wall` (ele fica do lado −Y dela). Um muro corta-fogo o separa dos tanques de querosene."""
    g = ground
    for c, s in (((x, y - 1.75), (4.4, 0.15)), ((x, y + 1.55), (4.4, 0.15)), ((x - 2.125, y - 0.1), (0.15, 3.15)), ((x + 2.125, y - 0.1), (0.15, 3.15))):
        part.box((*c, g + 0.15), (*s, 0.30), "Concrete")
    part.box((x, y - 1.945, g + 1.5), (5.0, 0.25, 3.0), "Concrete")
    for q in (-0.55, 0.55):                     # as vigas de apoio
        part.box((x, y + q, g + 0.17), (2.6, 0.22, 0.34), "Concrete")
        part.box((x, y + q, g + 0.38), (2.3, 0.12, 0.08), "Metal")
    z0, z1 = g + 0.42, g + 2.05
    R.rounded(part, x, y, 1.05, 0.62, 0.08, z0, z1, "Livery2", bevel=0.02)
    R.rounded(part, x, y, 1.13, 0.70, 0.10, z1, z1 + 0.05, "Livery2", bevel=0.01)
    for k in range(14):
        for s in (-1, 1):
            u = x - 1.0 + 2.0 * k / 13
            part.tube((u, y + s * 0.665, z1 + 0.05), (u, y + s * 0.665, z1 + 0.075), 0.020, "Metal", 6, caps=True, smooth=False)
    for s in (-1, 1):                           # os radiadores: as aletas entre os dois coletores ligados ao tanque
        for z in (z0 + 0.25, z1 - 0.20):
            part.tube((x + s * 1.0, y, z), (x + s * 1.30, y, z), 0.055, "Livery2", 14, caps=True)
            part.tube((x + s * 1.30, y - 0.52, z), (x + s * 1.30, y + 0.52, z), 0.055, "Livery2", 14, caps=True)
        for k in range(12):
            R.rounded(part, x + s * 1.42, y - 0.495 + k * 0.09, 0.20, 0.014, 0.012, z0 + 0.12, z1 - 0.08, "Livery2", bevel=0.005)
    zc = z1 + 0.62                              # o tanque de expansão, sobre dois pés, e o cano dele
    part.tube((x - 0.80, y - 0.25, zc), (x + 0.55, y - 0.25, zc), 0.21, "Livery2", 28, caps=True)
    for q in (-0.60, 0.35):
        part.box((x + q, y - 0.25, (z1 + zc) / 2 - 0.05), (0.06, 0.28, zc - z1 - 0.10), "Metal")
    part.tube((x - 0.15, y - 0.25, z1 + 0.03), (x - 0.15, y - 0.25, zc - 0.15), 0.035, "Metal", 12)
    part.tube((x + 0.55, y - 0.25, zc), (x + 0.565, y - 0.25, zc), 0.09, "GlossWhite", 20, caps=True)        # o visor do nível
    part.box((x + 0.75, y + 0.20, z1 + 0.30), (0.50, 0.50, 0.56), "Livery2")     # a caixa da alta tensão e os eletrodutos que sobem do chão
    for k in range(3):
        u = y + 0.05 + k * 0.15
        part.sweep([(x + 0.95, u, z1 + 0.30), (x + 1.72, u, z1 + 0.30), (x + 1.82, u, z1 + 0.20), (x + 1.82, u, g - 0.02)], [0.045] * 4, "Metal", sides=12, cap=True)
    part.box((x + 1.82, y + 0.20, g + 0.08), (0.30, 0.60, 0.16), "Concrete")
    a, b = y + 0.55, wall - 0.05                # o duto de barras, da tampa do tanque à parede
    zd = z0 + 1.05
    part.box((x - 0.35, (a + b) / 2, zd), (0.62, b - a, 0.40), "Metal")
    n = max(2, round((b - a) / 0.5))
    for k in range(n + 1):
        part.box((x - 0.35, a + 0.06 + (b - a - 0.09) * k / n, zd), (0.70, 0.04, 0.48), "Metal")
    part.box((x - 0.20, y + 0.625, z0 + 0.40), (0.24, 0.02, 0.16), "Accent")
    part.box((x + 0.45, y + 0.63, z0 + 0.95), (0.44, 0.10, 0.60), "Body")        # o painel de comando
    part.box((x + 0.45, y + 0.684, z0 + 0.95), (0.38, 0.012, 0.54), "GlossWhite")
