"""Nível 2 do galpão de integração: o industrial. A tenda do nível 1 vira um galpão de aço permanente, e entra o principal, com duas baias para o Kestrel 9 e
ponte rolante. A estrutura vem de build_hangar.py; aqui entra o que faz dele um lugar de trabalho: dutos, luminárias, a cabine de controle, as oficinas, os
motores à espera, as máquinas do lado de fora."""

import math

from mathutils import Matrix, Vector

import antenna_props as A
import artlib  # noqa: F401
import build_factory as FB
import build_hangar as B
import build_mission as M
import build_teststand as T
import hangar_params as H
import lab_props as X
import pad_props as G
import payload_props as Y
import props as R
import truck
from lab_props import solid_lathe

D, TAU = H.DECK_Z, 2 * math.pi
span, put, rail, pipe = G.span, G.put, G.rail, G.pipe
MAIN, SMALL = H.MAIN_HALL, H.SMALL_HALL


def high_bays(part, h, rows):
    """Luminárias industriais penduradas das vigas."""
    xs = B.frames(h)
    for xa, xb in zip(xs, xs[1:]):
        x = (xa + xb) / 2
        for y in rows:
            zt = B.roof_z(h, h.yc + y) - 0.6
            z = zt - 1.0
            part.tube((x, h.yc + y, z + 0.2), (x, h.yc + y, zt), 0.015, "Dark", 6)
            solid_lathe(part, [(0.10, z + 0.25), (0.14, z + 0.15), (0.36, z - 0.05), (0.36, z - 0.10)], "Metal", 24, (x, h.yc + y))
            part.lathe([(0.0, z - 0.08), (0.34, z - 0.08)], "LightPanel", 24, offset=(x, h.yc + y))


def duct(part, x0, x1, y, z, r, inn):
    """Duto espiral de ar, com as juntas, os tirantes e os difusores virados para dentro."""
    part.transformed(FB.along_x(x0, y, z), lambda: part.lathe([(0.0, 0.0), (r, 0.0), (r, x1 - x0), (0.0, x1 - x0)], "Metal", 32, smooth=False))
    n = int((x1 - x0) / 1.5)
    for k in range(1, n):
        x = x0 + (x1 - x0) * k / n
        part.transformed(FB.along_x(x, y, z), lambda: solid_lathe(part, [(r, -0.03), (r + 0.03, -0.03), (r + 0.03, 0.03), (r, 0.03)], "Metal", 32))
        if k % 4 == 2:
            R.rounded(part, x + 0.75, y + inn * (r + 0.10), 0.42, 0.16, 0.03, z - 0.18, z + 0.18, "Body", bevel=0.02)
            for j in range(4):
                part.box((x + 0.75, y + inn * (r + 0.265), z - 0.11 + j * 0.07), (0.74, 0.012, 0.025), "Dark")
            part.tube((x, y, z + r), (x, y, z + r + 0.8), 0.012, "Dark", 6)


def control_cabin(part, rng):
    """A cabine da integração, suspensa no fundo do galpão, com a escada, os consoles e o telão que se vê de toda a nave."""
    h = MAIN
    x0, x1, y0, y1, z = h.x0 + 0.5, h.x0 + 6.6, -8.0, 8.0, D + 5.2
    for x in (x0 + 0.6, x1 - 0.6):
        for y in (y0 + 0.5, 0.0, y1 - 0.5):
            part.box((x, y, (D + z) / 2), (0.35, 0.35, z - D - 0.2), "Body")
    span(part, x0, x1 + 1.2, y0 - 0.2, y1 + 0.2, z - 0.4, z - 0.1, "Livery2")
    span(part, x0, x1 + 1.2, y0 - 0.2, y1 + 0.2, z - 0.1, z, "Metal")
    rail(part, (x1 + 1.15, y0 - 0.15, z), (x1 + 1.15, y1 - 1.4, z))
    span(part, x0, x1, y0, y0 + 0.12, z, z + 3.2, "Body")
    span(part, x0, x1, y1 - 0.12, y1, z, z + 3.2, "Body")
    span(part, x0, x0 + 0.1, y0, y1, z, z + 3.2, "Body")
    span(part, x0 - 0.1, x1 + 0.3, y0 - 0.2, y1 + 0.2, z + 3.2, z + 3.6, "Livery")
    span(part, x1 - 0.08, x1, y0, y1, z, z + 0.85, "Body")
    for k in range(9):          # caixilhos da frente; o vidro fica de fora, para os consoles aparecerem
        y = y0 + 0.06 + k * (y1 - y0 - 0.12) / 8
        part.box((x1 - 0.04, y, z + 2.0), (0.10, 0.08, 2.4), "Metal")
    part.box((x1 - 0.04, 0, z + 0.87), (0.16, y1 - y0, 0.05), "Metal")
    for y in (-5.4, -1.8, 1.8, 5.4):
        put(part, x1 - 1.5, y, z, 0, lambda: R.console(part, rng))
        put(part, x1 - 2.5, y, z, 0, lambda: R.chair(part))
    part.transformed(Matrix.Translation((x0 + 0.16, 0, z + 1.0)), lambda: (span(part, -0.06, -0.01, -3.1, 3.1, -0.1, 2.0, "Dark"), R.screen(part, R.flat(), -3.0, 3.0, 0, 1.9, "ascent", rng)))
    for y in (-4.0, 4.0):
        part.box(((x0 + x1) / 2, y, z + 3.17), (4.0, 0.3, 0.04), "LightPanel")
    n = 26                      # a escada, encostada na cabine
    xs = x1 + 0.7
    for k in range(n):
        part.box((xs, y1 + 0.4 + k * 0.27, z - 0.1 - k * (z - D) / n), (1.0, 0.28, 0.04), "Metal")
    for s in (-1, 1):
        part.beam((xs + s * 0.52, y1 + 0.2, z - 0.1), (xs + s * 0.52, y1 + 0.3 + n * 0.27, D), 0.06, "Body", height=0.26)
        part.beam((xs + s * 0.52, y1 + 0.2, z + 1.0), (xs + s * 0.52, y1 + 0.3 + n * 0.27, D + 1.05), 0.05, "Accent")
    # embaixo da cabine: o almoxarifado
    for y in (-6.0, -3.2, 3.2, 6.0):
        put(part, x0 + 0.9, y, D, 0, lambda: X.shelf(part, 2.4, 2.6, rng, 5))
    put(part, x0 + 3.4, 0.0, D, 90, lambda: Y.forklift(part))


def workshop_row(part, rng):
    """As oficinas ao longo das paredes e o corredor do meio, com os motores e as metades da carenagem esperando a vez."""
    for s in (-1, 1):
        y = s * 19.5
        for k, x in enumerate((-10.0, -14.4, -26.0, -30.4, -42.0, -58.0, -62.4, -74.0)):
            put(part, x, y, D, -90 * s, lambda: X.workbench(part, 3.4, rng))
            put(part, x, s * 20.72, D + 1.25, -90 * s, lambda: X.pegboard(part, 3.0, 1.1, rng))
        for x in (-20.0, -36.0, -48.0, -68.0):
            put(part, x, s * 19.9, D, -90 * s, lambda: X.shelf(part, 2.6, 2.6, rng, 5))
        for x in (-22.8, -53.0):
            put(part, x, s * 19.4, D, -90 * s, lambda: toolchest(part))
        for x in (-5.5, -33.4, -65.5):      # extintor e mangueira, com a placa
            span(part, x - 0.4, x + 0.4, s * 20.75, s * 20.55, D + 0.8, D + 1.7, "GlossRed")
            part.box((x, s * 20.54, D + 1.25), (0.55, 0.02, 0.6), "Glass")
            part.box((x, s * 20.70, D + 2.5), (0.4, 0.04, 0.4), "GlossRed")
        G.ground_paint(part, MAIN.x0 + 10.0, -3.0, s * 14.0 - 0.07, s * 14.0 + 0.07, "Accent")
        G.ground_paint(part, MAIN.x0 + 10.0, -3.0, s * 17.4 - 0.07, s * 17.4 + 0.07, "Accent")
    for k, x in enumerate((-14.0, -18.0, -22.0)):      # motores no corredor do meio
        put(part, x, 0.4, D, 15 * k, lambda: (X.engine_stand(part), X.engine(part, full=k != 1)))
    put(part, -27.5, 0.0, D, 0, lambda: X.engine_parts(part, 2.6))
    put(part, -34.0, 0.3, D, 12, lambda: Y.scissor_lift(part, 4.6))
    put(part, -42.0, -0.6, D, 90, lambda: Y.forklift(part))
    for k in range(4):
        put(part, -47.0 - 1.9 * (k % 2), -1.0 + 1.9 * (k // 2), D, 6 * k, lambda: Y.crate(part, 1.2, 1.5, 0.8 + 0.1 * k))
    for k, y in enumerate((-1.4, 1.4)):
        put(part, -56.0, y, D, 90 + 180 * k, lambda: R.console(part, rng))
        put(part, -57.2, y * 1.1, D, 60 * k, lambda: R.chair(part))
    put(part, -82.5, 15.6, D, 0, lambda: Y.fairing_stand(part, "a"))
    put(part, -82.5, -15.6, D, 0, lambda: Y.fairing_stand(part, "b"))


def toolchest(part):
    """Carrinho de ferramentas, com as gavetas."""
    R.rounded(part, 0, 0, 0.24, 0.42, 0.03, 0.16, 0.98, "GlossRed", bevel=0.02)
    for k in range(6):
        part.box((0.245, 0, 0.26 + k * 0.12), (0.012, 0.76, 0.10), "GlossRed")
        part.tube((0.265, -0.28, 0.295 + k * 0.12), (0.265, 0.28, 0.295 + k * 0.12), 0.008, "Metal", 8, caps=True)
    span(part, -0.23, 0.23, -0.41, 0.41, 0.98, 1.0, "Dark")
    for x in (-0.17, 0.17):
        for y in (-0.32, 0.32):
            part.tube((x - 0.02, y, 0.07), (x + 0.02, y, 0.07), 0.07, "Dark", 16, caps=True)
    part.tube((0.0, 0.46, 0.85), (0.0, 0.46, 0.45), 0.014, "Metal", 8, caps=True)
    X.at(part, X.move(0.05, 0.1, 1.0, rz=30), lambda: X.wrench(part))
    X.at(part, X.move(-0.05, -0.15, 1.0, rz=-20), lambda: X.hammer(part))


def umbilicals(part, h):
    """Da parede até cada plataforma: ar comprimido, dados e energia, em carretéis, com as mangueiras caídas no piso."""
    for b in h.bays:
        s = 1 if b.y > h.yc else -1
        for x in (-18.0, -38.0, -55.0):
            yo = b.y + s * (b.rocket.half_width + 2.1)
            put(part, x, yo + s * 0.55, D, 90 * s, lambda: (R.rounded(part, 0, 0, 0.28, 0.35, 0.04, 0.0, 1.15, "Livery2", bevel=0.03),
                                                              span(part, 0.28, 0.30, -0.25, 0.25, 0.62, 1.02, "Screen"), [part.box((0.302, -0.2 + 0.1 * k, 0.50), (0.02, 0.05, 0.05), "Accent" if k % 2 else "GlossRed") for k in range(5)]))
            truck.hose(part, [(x + 0.2, yo + s * 0.3, D + 0.3), (x + 0.6, yo + s * 0.1, D + 0.06), (x + 1.4, yo - s * 0.3, D + 0.06), (x + 1.8, yo - s * 1.0, D + 0.06)], 0.03)


def outside(part, rng):
    """O lado de fora: as máquinas de ar, os transformadores, as docas, o beco dos gases e a frente com mastros e bandeiras."""
    h = MAIN
    y = h.y0 - 3.2
    for k, x in enumerate((-22.0, -44.0, -66.0)):      # casas de ar, com os dutos que entram na parede
        span(part, x - 3.4, x + 3.4, y - 1.6, y + 1.6, D, D + 0.25, "Concrete")
        R.rounded(part, x, y, 3.2, 1.35, 0.06, D + 0.25, D + 2.75, "Body", bevel=0.04)
        for j in range(5):
            part.box((x - 2.4 + j * 1.2, y - 1.36, D + 1.5), (1.0, 0.03, 2.1), "Livery2")
            part.box((x - 2.0 + j * 1.2, y - 1.385, D + 1.5), (0.05, 0.04, 0.2), "Metal")
        for dx in (-1.7, 0.0):
            solid_lathe(part, [(0.72, D + 2.75), (0.72, D + 3.0), (0.64, D + 3.0), (0.64, D + 2.82), (0.0, D + 2.82)], "Dark", 32, (x + dx, y))
            for j in range(4):
                part.box((x + dx, y, D + 2.97), (1.34, 0.04, 0.02), "Metal", rotation_z=math.pi * j / 4)
        pipe(part, [(x + 2.2, y, D + 2.7), (x + 2.2, y, D + 10.5), (x + 2.2, h.y0 + 0.3, D + 10.5)], 0.55, "Metal", flanges=False)
        for z in (D + 5.0, D + 8.0):
            part.box((x + 2.2, (y + h.y0) / 2 + 0.2, z), (0.12, 2.6, 0.12), "Metal")
    for k, x in enumerate((-84.0, -88.5)):              # transformadores
        span(part, x - 1.6, x + 1.6, y - 1.3, y + 1.3, D, D + 0.3, "Concrete")
        R.rounded(part, x, y, 1.0, 0.75, 0.10, D + 0.3, D + 2.0, "Livery2", bevel=0.05)
        for s in (-1, 1):
            for j in range(9):
                part.box((x - 0.8 + j * 0.2, y + s * 0.95, D + 1.15), (0.04, 0.38, 1.3), "Livery2")
        for j in range(3):
            solid_lathe(part, [(0.10, D + 2.0), (0.06, D + 2.1), (0.11, D + 2.18), (0.06, D + 2.26), (0.10, D + 2.34), (0.03, D + 2.45), (0.0, D + 2.5)], "Oak", 16, (x - 0.5 + j * 0.5, y))
    A.ladder(part, h.x0 + 5.0, h.y0 - 0.30, D, h.eave, (0, -1))
    for hall in (MAIN, SMALL):                          # arandelas sob a faixa da empresa
        for x in B.frames(hall)[1:-1]:
            for s, yy in ((-1, hall.y0), (1, hall.y1)):
                part.box((x + 1.2, yy + s * 0.16, hall.eave - 3.1), (0.5, 0.22, 0.18), "Dark")
                part.box((x + 1.2, yy + s * 0.18, hall.eave - 3.20), (0.42, 0.16, 0.02), "LightPanel")
    # o beco entre os dois galpões: gases e a passagem coberta
    for k in range(3):
        x = -12.0 - k * 4.0
        for i in range(4):
            for j in range(3):
                FB.tank(part, 0.13, 1.7, ("Livery2", "Body", "Accent")[k], 14, offset=(x - 0.45 + i * 0.3, 25.0 - 0.3 + j * 0.3), z0=D + 0.1, welds=False)
        for sx in (-1, 1):
            for sy in (-1, 1):
                part.box((x + sx * 0.75, 25.0 + sy * 0.6, D + 1.0), (0.06, 0.06, 2.0), "Metal")
            for z in (0.1, 1.1, 1.95):
                part.box((x + sx * 0.75, 25.0, D + z), (0.05, 1.2, 0.05), "Metal")
                part.box((x, 25.0 + sx * 0.6, D + z), (1.5, 0.05, 0.05), "Metal")
    part.box((-18.0, 25.0, D + 3.3), (18.0, 4.4, 0.12), "Livery2")
    for x in (-26.5, -18.0, -9.5):
        for s in (-1, 1):
            part.box((x, 25.0 + s * 2.0, D + 1.65), (0.12, 0.12, 3.3), "Metal")
    # a frente
    for k, yy in enumerate((24.2, 25.4, 26.6)):
        put(part, 3.5, yy, D, 0, lambda: R.flag(part, 9.0, ("Livery", "Accent", "Livery2")[k], phase=0.9 * k))
    for x, yy in ((41.0, -25.0), (41.0, 25.0), (41.0, 54.0)):
        G.flood_mast(part, x, yy, 16.0, (0.0, yy * 0.4, 4.0), 1, 4)
    for hall in (MAIN, SMALL):
        for s in (-1, 1):                               # batentes de aço que protegem o vão do portão
            for k in range(2):
                yy = hall.yc + s * (hall.door_w / 2 + 0.4 + k * 1.2)
                solid_lathe(part, [(0.16, D), (0.16, D + 1.1), (0.0, D + 1.2)], "Accent", 22, (hall.x1 + 2.4, yy))
                solid_lathe(part, [(0.163, D + 0.5), (0.163, D + 0.7)], "Dark", 22, (hall.x1 + 2.4, yy))
    put(part, 12.0, 0.0, D, 0, lambda: tug(part))
    put(part, 24.0, 25.2, D, 0, lambda: Y.forklift(part))
    for k in range(3):
        put(part, 20.5 - 2.0 * k, 25.2, D, 4 * k, lambda: Y.crate(part, 1.2, 1.5, 0.9))
    # o ponto mais alto: o para-raios da cumeeira
    top = H.top_z(2)
    for x in (h.x0 + 4.0, h.x1 - 4.0):
        part.tube((x, h.yc, h.ridge + 0.2), (x, h.yc, top - 0.05), 0.03, "Metal", 10)
        part.lathe([(0.03, top - 0.05), (0.0, top)], "Nozzle", 10, offset=(x, h.yc))


def tug(part):
    """O rebocador que puxa o berço até a plataforma: baixo, pesado, com a cabine na frente."""
    R.rounded(part, 0, 0, 2.6, 1.25, 0.18, 0.42, 1.15, "Accent", bevel=0.08)
    R.rounded(part, 1.35, 0, 0.95, 1.10, 0.14, 1.15, 2.35, "GlossWhite", bevel=0.10)
    for s in (-1, 1):
        part.box((1.40, s * 1.105, 1.85), (1.3, 0.02, 0.62), "Glass")
        for x in (-1.65, 1.65):
            m = truck.along_y(x, s * 1.12, 0.52, s)
            truck.tire(part, m, 0.52, 0.34)
            X.at(part, m, lambda: solid_lathe(part, [(0.34, 0.17), (0.28, 0.08), (0.12, 0.09), (0.10, 0.18), (0.0, 0.18)], "Body", 24))
        part.box((2.61, s * 0.85, 0.85), (0.02, 0.30, 0.14), "LightPanel")
        part.box((-2.61, s * 0.95, 0.90), (0.02, 0.22, 0.12), "GlossRed")
    for x, w in ((2.305, 1.9), (0.395, 1.9)):
        part.box((x, 0, 1.85), (0.02, w, 0.62), "Glass")
    solid_lathe(part, [(0.09, 2.35), (0.09, 2.50), (0.0, 2.53)], "Accent", 18, (1.35, 0.0))
    span(part, -2.4, 0.2, -1.05, 1.05, 1.15, 1.18, "Dark")
    for k in range(5):
        part.box((-2.2 + k * 0.55, 0, 1.20), (0.10, 2.0, 0.05), "Metal")
    part.beam((-2.6, 0, 0.6), (-3.7, 0, 0.6), 0.16, "Metal")
    solid_lathe(part, [(0.16, 0.50), (0.16, 0.72), (0.08, 0.72), (0.08, 0.50), (0.16, 0.50)], "Metal", 22, (-3.8, 0.0))


def small_hall(part, rng):
    """O galpão pequeno, agora de aço: as bancadas que eram da tenda, com lugar certo."""
    h = SMALL
    for x in (-6.0, -10.4, -20.0, -24.4):
        put(part, x, h.y0 + 2.2, D, 90, lambda: X.workbench(part, 3.4, rng))
        put(part, x, h.y0 + 1.02, D + 1.25, 90, lambda: X.pegboard(part, 3.0, 1.1, rng))
    for x in (-14.6, -29.0, -33.0):
        put(part, x, h.y1 - 1.7, D, -90, lambda: X.shelf(part, 2.6, 2.6, rng, 5))
    put(part, -8.0, h.y1 - 2.4, D, -90, lambda: (X.engine_stand(part), X.engine(part)))
    put(part, -20.0, h.y1 - 2.2, D, -90, lambda: X.cnc(part, rng))
    put(part, -36.5, h.yc, D, 0, lambda: Y.scissor_lift(part, 3.6))
    high_bays(part, h, (-5.5, 5.5))


def build(part):
    rng = B.seeded("industrial")
    B.slab(part, H.footprint(2), "laje2")
    for h in H.halls(2):
        hr = B.seeded(h.name)
        B.hall_walls(part, h, hr)
        B.hall_roof(part, h, hr)
        B.hall_structure(part, h)
        B.hall_door(part, h)
        B.hall_crane(part, h, max(b.rocket.axis_z + b.rocket.radius for b in h.bays) + 2.5)
        for b in h.bays:
            B.bay_floor(part, h, b, hr)
            B.bay_platforms(part, h, b)
    for b in H.blocks(2):
        B.block(part, b, B.attached_sides(b, H.halls(2)), B.seeded(b.name))
    high_bays(part, MAIN, (-15.5, -5.2, 5.2, 15.5))
    for s in (-1, 1):
        duct(part, MAIN.x0 + 8.0, -3.0, s * 20.0, D + 10.3, 0.50, -s)
        G.tray(part, (MAIN.x0 + 8.0, s * 20.5, D + 8.6), (-3.0, s * 20.5, D + 8.6), 0.6, 7)
    control_cabin(part, rng)
    workshop_row(part, rng)
    umbilicals(part, MAIN)
    small_hall(part, rng)
    outside(part, rng)


SHOTS = [("N2", (112.0, 135.0, 78.0), (-42.0, 6.0, 4.0), 26), ("N2_portao", (34.0, 2.0, 7.0), (-40.0, -1.0, 5.0), 20, 0.5), ("N2_dentro", (-4.0, 0.5, 11.5), (-60.0, 1.0, 3.0), 18, 1.0),
         ("N2_oficina", (-8.0, -14.6, 3.0), (-32.0, -18.6, 1.8), 20, 1.1), ("N2_motores", (-8.5, 3.6, 2.6), (-24.0, -0.6, 1.2), 24, 1.1), ("N2_cabine", (-70.0, 1.0, 5.5), (-95.0, 0.5, 5.6), 22, 1.1),
         ("N2_fundos", (-165.0, -95.0, 48.0), (-50.0, 4.0, 6.0), 26), ("N2_pequeno", (9.0, 37.0, 3.6), (-20.0, 40.0, 3.0), 20, 0.8), ("N2_maquinas", (-4.0, -44.0, 9.0), (-40.0, -22.0, 5.0), 26)]
