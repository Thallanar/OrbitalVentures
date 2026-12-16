"""Veículos dos bombeiros, para os geradores que rodam dentro do Blender: a autobomba com escada, o caminhão de aeroporto e a
ambulância. Cada um fica com a frente em +X, o pivô no chão, no meio do comprimento.
"""

import math

from mathutils import Matrix, Vector

import car
import props as R
import truck
from hangar_params import DECK_Z as D
from lab_props import at, solid_lathe
from truck import span

TAU = 2 * math.pi


def recolored(part, table, build):
    """Desenha com algumas cores trocadas: as peças do caminhão da empresa servem ao dos bombeiros."""
    original = part.slot
    part.slot = lambda name: original(table.get(name, name))
    try:
        build()
    finally:
        del part.slot


def beacon(part, x, y, z, slot="GlossBlue"):
    solid_lathe(part, [(0.085, z), (0.085, z + 0.03), (0.0, z + 0.03)], "Dark", 20, (x, y))
    solid_lathe(part, [(0.07, z + 0.03), (0.065, z + 0.13), (0.03, z + 0.16), (0.0, z + 0.16)], slot, 20, (x, y))


def light_bar(part, x, y, z, w):
    """Barra de luzes do teto: azul e vermelha, com as lentes brancas no meio."""
    R.rounded(part, x, y, 0.15, w / 2, 0.06, z, z + 0.05, "Dark")
    n = 8
    for k in range(n):
        yy = y - w / 2 + w * (k + 0.5) / n
        sl = "GlossRed" if k < 3 else ("LightPanel" if k < 5 else "GlossBlue")
        R.rounded(part, x, yy, 0.13, w / n / 2 - 0.012, 0.04, z + 0.05, z + 0.17, sl, bevel=0.03)


def shutter(part, x0, x1, y, s, z0, z1):
    """Compartimento com a porta de enrolar de alumínio, a moldura e o puxador."""
    for a, b, c, d in ((x0 - 0.04, x1 + 0.04, z1, z1 + 0.04), (x0 - 0.04, x1 + 0.04, z0 - 0.04, z0), (x0 - 0.04, x0, z0, z1), (x1, x1 + 0.04, z0, z1)):
        part.box(((a + b) / 2, y + s * 0.012, (c + d) / 2), (b - a, 0.03, d - c), "Metal")
    n = round((z1 - z0) / 0.075)
    for k in range(n):
        part.box(((x0 + x1) / 2, y + s * 0.006, z0 + (z1 - z0) * (k + 0.5) / n), (x1 - x0, 0.020, (z1 - z0) / n * 0.82), "GlossSilver")
    part.box(((x0 + x1) / 2, y, (z0 + z1) / 2), (x1 - x0, 0.010, z1 - z0), "Dark")
    part.tube((x0 + 0.1, y + s * 0.045, z0 + 0.10), (x1 - 0.1, y + s * 0.045, z0 + 0.10), 0.016, "Metal", 10, caps=True)


def chevrons(part, x, y, w, z0, z1):
    """Faixas em V na traseira, amarelas e vermelhas."""
    n = 7
    h = z1 - z0
    part.box((x, y, (z0 + z1) / 2), (0.012, w, h), "GlossRed")
    for s in (-1, 1):
        for k in range(n):
            ya, yb = w / 2 * k / n, w / 2 * (k + 0.5) / n
            q = []
            for yy, z in ((ya, z0), (yb, z0), (yb + 0.28, z1), (ya + 0.28, z1)):
                q.append((x - 0.010, y + s * min(yy, w / 2), z))
            if abs(q[0][1] - q[1][1]) > 1e-4 and abs(q[2][1] - q[3][1]) > 1e-4:
                part.quad(q, "Accent", normal=(-1, 0, 0))


def ladder_section(part, a, b, w, h, rungs, t, slot):
    """Lance de escada entre dois pontos: dois banzos embaixo, dois em cima, as diagonais e os degraus."""
    a, b = Vector(a), Vector(b)
    up = Vector((0, 0, h))
    for s in (-1, 1):
        o = Vector((0, s * w / 2, 0))
        part.beam(a + o, b + o, t * 1.5, slot, height=t * 2.2)
        part.tube(a + o + up, b + o + up, t * 0.7, slot, 8)
        for k in range(rungs):
            p, q = a.lerp(b, k / rungs), a.lerp(b, (k + 1) / rungs)
            part.tube(p + o + (up if k % 2 else Vector()), q + o + (Vector() if k % 2 else up), t * 0.42, slot, 6)
    for k in range(rungs * 2 + 1):
        p = a.lerp(b, k / (rungs * 2))
        part.tube(p - Vector((0, w / 2, 0)), p + Vector((0, w / 2, 0)), t * 0.5, "Metal", 6)


def fire_engine(part):
    """Autobomba com escada: a cabine do caminhão da empresa em vermelho, o corpo com os compartimentos e a escada de três lances."""
    X0 = 11.9                               # o meio do veículo, nas medidas do truck.py

    def build():
        red = {"Livery": "GlossRed", "Body": "GlossWhite", "Livery2": "GlossWhite"}
        recolored(part, red, lambda: (truck.cab_shell(part, 0, 0), truck.cab_front(part, 0, 0), truck.cab_sides(part, 0, 0)))
        for s in (-1, 1):
            span(part, 6.5, 17.0, s * 0.36, s * 0.46, D + 0.70, D + 0.98, "Dark")
        for px, dual in ((8.75, True), (16.28, False)):
            truck.axle(part, px, 0, dual)
            for s in (-1, 1):
                if dual:
                    truck.fender(part, px, 0, s, 0.60, "Metal", 4, 176, width=0.70, thick=0.05)
                else:
                    truck.fender(part, px, 0, s, 0.63, "Dark", -8, 188, width=0.46, thick=0.055)
                    lo, hi = (228, 312) if s > 0 else (48, 132)
                    part.transformed(truck.along_y(px, s * 1.248, D + truck.WHEEL_R, s), lambda: part.lathe([(0.65, 0.0), (0.49, 0.0)], "Dark", 72, theta0=math.radians(lo), theta1=math.radians(hi)))
        # corpo: três blocos, com o vão das rodas traseiras
        zt = D + 3.15
        R.rounded(part, 11.85, 0, 2.15, 1.24, 0.06, D + 0.62, zt, "GlossRed", bevel=0.05)
        R.rounded(part, 7.10, 0, 0.72, 1.24, 0.06, D + 0.62, zt, "GlossRed", bevel=0.05)
        R.rounded(part, 8.75, 0, 1.0, 1.24, 0.02, D + 1.26, zt, "GlossRed", bevel=0.05)
        span(part, 7.8, 9.7, -0.5, 0.5, D + 0.9, D + 1.3, "Dark")
        R.rounded(part, 14.32, 0, 0.30, 1.20, 0.04, D + 0.66, D + 2.55, "Metal", bevel=0.03)     # painel das bombas
        for s in (-1, 1):
            y = s * 1.245
            for x0, x1, z0 in ((6.55, 7.65, 0.78), (9.86, 11.28, 0.78), (11.42, 12.62, 0.78), (12.76, 13.88, 0.78)):
                shutter(part, x0, x1, y, s, D + z0, D + 2.62)
            shutter(part, 7.92, 9.60, y, s, D + 1.42, D + 2.62)
            span(part, 6.42, 13.98, y - 0.002 * s, y + 0.010 * s, D + 2.78, D + 2.94, "GlossWhite")
            span(part, 6.42, 13.98, y - 0.002 * s, y + 0.014 * s, D + 2.70, D + 2.75, "Accent")
            R.sign(part, "BOMBEIROS", 10.2, y + s * 0.012, D + 3.035, 0.20, "GlossWhite", facing="+Y" if s > 0 else "-Y", depth=0.012)
            for k in range(6):                  # manômetros, registros e bocais do painel
                part.transformed(truck.along_y(14.14 + 0.18 * (k % 3), s * 1.20, D + 2.35 - 0.2 * (k // 3), s), lambda: (solid_lathe(part, [(0.07, 0.0), (0.07, 0.03), (0.06, 0.03)], "Dark", 20), solid_lathe(part, [(0.06, 0.025), (0.0, 0.025)], "GlossWhite", 20)))
            for k, r in enumerate((0.09, 0.06, 0.06)):
                part.transformed(truck.along_y(14.16 + 0.17 * k, s * 1.20, D + (1.0 if k == 0 else 1.35), s), lambda: (solid_lathe(part, [(r, 0.0), (r, 0.14), (r * 1.25, 0.14), (r * 1.25, 0.20), (0.0, 0.20)], ("GlossRed", "Accent", "GlossBlue")[k], 22)))
            for x in (6.46, 13.9):
                part.box((x, s * 1.26, D + 1.0), (0.05, 0.03, 0.12), "Accent")
            for x in (7.4, 10.2, 13.0):         # holofotes laterais
                part.box((x, s * 1.22, zt + 0.06), (0.30, 0.10, 0.12), "Dark")
                part.box((x, s * 1.275, zt + 0.06), (0.26, 0.012, 0.09), "LightPanel")
            beacon(part, 6.6, s * 1.05, zt)
        # traseira
        chevrons(part, 6.372, 0, 2.30, D + 0.95, D + 2.55)
        span(part, 6.36, 6.375, -0.72, 0.72, D + 1.0, D + 2.4, "GlossSilver")
        for k in range(16):
            part.box((6.355, 0, D + 1.06 + k * 0.085), (0.02, 1.40, 0.06), "GlossSilver")
        span(part, 5.95, 6.45, -1.22, 1.22, D + 0.56, D + 0.64, "Metal")
        for s in (-1, 1):
            for k, sl in enumerate(("GlossRed", "GlossRed", "Accent")):
                part.transformed(truck.along_x(6.37, s * 1.06, D + 0.82 + k * 0.14) @ Matrix.Rotation(math.pi, 4, "X"), lambda: solid_lathe(part, [(0.055, 0.0), (0.05, 0.025), (0.0, 0.03)], sl, 18))
        # mangotinho e o equipamento do teto
        part.transformed(truck.along_y(13.3, -0.35, zt + 0.32, 1), lambda: (solid_lathe(part, [(0.30, 0.0), (0.30, 0.03), (0.12, 0.03), (0.12, 0.67), (0.30, 0.67), (0.30, 0.70), (0.0, 0.70)], "Metal", 32),))
        for k in range(8):
            part.transformed(truck.along_y(13.3, -0.29 + k * 0.08, zt + 0.32, 1), lambda: part.sweep([(0.2 * math.cos(TAU * j / 24), 0.2 * math.sin(TAU * j / 24), 0) for j in range(25)], [0.036] * 25, "GlossRed", sides=8))
        light_bar(part, 16.15, 0, D + 3.67, 1.9)
        # a escada: mesa giratória atrás, três lances deitados para a frente e o cesto na ponta
        solid_lathe(part, [(0.80, zt), (0.80, zt + 0.10), (0.72, zt + 0.14), (0.72, zt + 0.22), (0.0, zt + 0.22)], "Metal", 44, (7.6, 0))
        for s in (-1, 1):
            part.beam((7.3, s * 0.48, zt + 0.2), (7.15, s * 0.48, zt + 0.62), 0.10, "GlossWhite", height=0.34)
            part.tube((8.1, s * 0.30, zt + 0.22), (9.4, s * 0.30, zt + 0.46), 0.06, "Metal", 14)
            part.tube((7.9, s * 0.30, zt + 0.20), (8.7, s * 0.30, zt + 0.34), 0.085, "Dark", 14)
        R.rounded(part, 7.45, 0.82, 0.28, 0.20, 0.04, zt + 0.2, zt + 0.85, "Dark", bevel=0.03)
        for k, (w, h, sl) in enumerate(((0.92, 0.40, "GlossWhite"), (0.74, 0.32, "GlossSilver"), (0.58, 0.25, "GlossWhite"))):
            z = zt + 0.52 + 0.045 * k
            ladder_section(part, (7.0 + 0.35 * k, 0, z), (16.9 + 0.35 * k, 0, z + 0.06), w, h, 22, 0.030, sl)
        R.rounded(part, 17.65, 0, 0.35, 0.70, 0.06, zt + 0.42, zt + 0.48, "Metal")
        for x, y in ((17.32, -0.66), (17.98, -0.66), (17.98, 0.66), (17.32, 0.66)):
            part.tube((x, y, zt + 0.46), (x, y, zt + 1.0), 0.022, "Accent", 8)
        for z in (0.72, 1.0):
            part.sweep([(17.32, -0.66, zt + z), (17.98, -0.66, zt + z), (17.98, 0.66, zt + z), (17.32, 0.66, zt + z)], [0.022] * 4, "Accent", sides=8)
        part.transformed(Matrix.Translation((18.0, 0.0, zt + 0.80)) @ Matrix.Rotation(math.radians(80), 4, "Y"), lambda: solid_lathe(part, [(0.05, 0.0), (0.05, 0.2), (0.03, 0.42), (0.04, 0.46), (0.0, 0.46)], "GlossRed", 20))
    part.transformed(Matrix.Translation((-X0, 0, -D)), build)


# altura -> (fundo, frente, meia largura, raio dos cantos)
TENDER = [(0.66, 8.30, 11.95, 1.34, 0.30), (0.86, 8.30, 12.12, 1.46, 0.36), (1.30, 8.30, 12.16, 1.50, 0.38), (1.40, 8.30, 12.15, 1.50, 0.38),
          (1.46, 8.30, 12.14, 1.50, 0.38), (2.10, 8.30, 12.00, 1.49, 0.40), (2.86, 8.30, 11.62, 1.45, 0.42), (2.92, 8.30, 11.58, 1.44, 0.42),
          (3.16, 8.32, 11.36, 1.40, 0.46), (3.26, 8.40, 11.16, 1.30, 0.50)]
TENDER_BANDS = ("body", "body", "stripe", "rubber", "glass", "glass", "rubber", "body", "body")


def crash_tender(part):
    """Caminhão de aeroporto 6 × 6: a cabine de vidro panorâmico, o tanque, o canhão do teto, o do para-choque e o braço articulado."""
    def build():
        rings = [truck.cab_ring(lv, 0, 0) for lv in TENDER]
        tags = truck.cab_tags()
        c0 = Vector((10.2, 0, 0))
        for (ra, rb), band in zip(zip(rings, rings[1:]), TENDER_BANDS):
            for j, tag in enumerate(tags):
                if band in ("rubber", "glass") and tag in ("rubber", "glass"):
                    slot = "Glass" if band == tag == "glass" else "Dark"
                else:
                    slot = "GlossWhite" if band == "stripe" else "GlossRed"
                q = [ra[j], ra[j + 1], rb[j + 1], rb[j]]
                mid = sum(q, Vector()) / 4 - c0
                f = part.quad(q, slot, normal=(mid.x, mid.y, 0))
                f.smooth = True
        part.quad(rings[-1], "GlossRed", normal=(0, 0, 1))
        part.quad(rings[0], "Dark", normal=(0, 0, -1))
        for a, b in zip(rings, rings[1:]):
            part.quad([a[0], a[-1], b[-1], b[0]], "GlossRed", normal=(-1, 0, 0.1))
        # rodas grandes: as do caminhão, 1,36 vezes maiores, para fora da carroceria
        big = Matrix.Translation((0, 0, D)) @ Matrix.Diagonal((1.36, 1.36, 1.36, 1.0)) @ Matrix.Translation((0, 0, -D))
        for px in (2.0, 3.9, 9.35):
            part.transformed(Matrix.Translation((px, 0, 0)) @ big, lambda: truck.axle(part, 0, 0, False))
            for s in (-1, 1):
                part.transformed(Matrix.Translation((px, 0, 0)) @ big, lambda: truck.fender(part, 0, 0, s, 0.60, "Dark", -4, 184, width=0.42, thick=0.05))
                lo, hi = (208, 332) if s > 0 else (28, 152)
                part.transformed(truck.along_y(px, s * 1.506, D + truck.WHEEL_R * 1.36, s), lambda: part.lathe([(0.90, 0.0), (0.70, 0.0)], "Dark", 72, theta0=math.radians(lo), theta1=math.radians(hi)))
        for s in (-1, 1):
            span(part, 0.4, 11.4, s * 0.45, s * 0.60, D + 0.72, D + 1.05, "Dark")
        # corpo
        zt = D + 3.05
        R.rounded(part, 4.25, 0, 4.0, 1.49, 0.12, D + 1.50, zt, "GlossRed", bevel=0.10)
        R.rounded(part, 6.65, 0, 1.55, 1.49, 0.05, D + 0.70, D + 1.52, "GlossRed")
        R.rounded(part, 0.65, 0, 0.42, 1.49, 0.05, D + 0.75, D + 1.52, "GlossRed")
        for s in (-1, 1):
            y = s * 1.495
            for x0, x1, z0, z1 in ((5.35, 6.65, 0.86, 2.55), (6.80, 8.05, 0.86, 2.55), (0.50, 1.0, 1.62, 2.55)):
                shutter(part, x0, x1, y, s, D + z0, D + z1)
            for k in range(9):                  # grelha do motor
                part.box((2.1, y + s * 0.008, D + 1.72 + k * 0.095), (1.7, 0.025, 0.045), "Dark")
            span(part, 0.35, 8.25, y - 0.002 * s, y + 0.010 * s, D + 2.68, D + 2.86, "GlossWhite")
            span(part, 0.35, 8.25, y - 0.002 * s, y + 0.014 * s, D + 2.61, D + 2.66, "Accent")
            R.sign(part, "RESGATE", 4.15, y + s * 0.012, D + 2.12, 0.42, "GlossWhite", facing="+Y" if s > 0 else "-Y", depth=0.012)
            for x in (10.16, 11.62):            # frestas da porta, a maçaneta e os degraus
                part.box((x, s * 1.502, D + 1.12), (0.016, 0.016, 0.62), "Dark")
            part.box((10.89, s * 1.485, D + 0.82), (1.46, 0.02, 0.016), "Dark")
            part.box((10.42, s * 1.525, D + 1.22), (0.24, 0.05, 0.045), "Metal")
            for k in range(2):
                span(part, 10.25, 10.95, s * 1.22, s * 1.50, D + 0.36 + 0.24 * k, D + 0.39 + 0.24 * k, "Metal")
            part.tube((10.10, s * 1.55, D + 1.45), (10.10, s * 1.55, D + 2.75), 0.018, "Metal", 10, caps=True)
            mx, my = 11.75, s * 1.78             # retrovisores
            for z in (2.0, 2.6):
                part.tube((11.5, s * 1.42, D + z), (mx, my, D + z), 0.022, "Dark", 10)
            R.rounded(part, mx, my, 0.09, 0.15, 0.06, D + 1.85, D + 2.75, "GlossRed", bevel=0.03)
            part.box((mx - 0.095, my, D + 2.3), (0.012, 0.24, 0.76), "Glass")
            # faróis
            m = Matrix.Translation((12.09, s * 1.05, D + 1.10)) @ Matrix.Rotation(s * math.radians(20), 4, "Z")
            part.box_matrix(m @ Matrix.Diagonal((0.16, 0.56, 0.26, 1.0)), "Dark")
            for k in (-0.14, 0.12):
                part.transformed(m @ Matrix.Translation((0.08, k, 0)) @ Matrix.Rotation(math.radians(90), 4, "Y"), lambda: (solid_lathe(part, [(0.105, 0.0), (0.105, 0.02), (0.085, 0.02)], "Metal", 26), solid_lathe(part, [(0.085, 0.015), (0.0, 0.03)], "LightPanel", 26)))
            beacon(part, 0.7, s * 1.2, zt)
            for x in (2.5, 5.2, 7.8):
                part.box((x, s * 1.46, zt + 0.06), (0.32, 0.10, 0.12), "Dark")
                part.box((x, s * 1.515, zt + 0.06), (0.28, 0.012, 0.09), "LightPanel")
        # para-choque com o canhão baixo
        R.rounded(part, 12.28, 0, 0.26, 1.38, 0.18, D + 0.52, D + 0.86, "GlossWhite", bevel=0.05)
        for k in range(10):
            part.box((12.545, -1.15 + k * 0.255, D + 0.69), (0.012, 0.12, 0.30), "GlossRed")
        solid_lathe(part, [(0.14, D + 0.86), (0.12, D + 1.0), (0.0, D + 1.0)], "Dark", 24, (12.3, 0))
        cannon(part, (12.3, 0, D + 1.06), 0.62, 6)
        part.transformed(truck.along_x(12.13, 0, D + 1.16), lambda: solid_lathe(part, [(0.13, 0.0), (0.12, 0.03), (0.0, 0.035)], "Metal", 28))
        light_bar(part, 10.9, 0, D + 3.26, 2.2)
        # no teto: o canhão grande e o braço articulado, recolhido para trás
        solid_lathe(part, [(0.30, D + 3.24), (0.26, D + 3.38), (0.0, D + 3.38)], "Dark", 28, (9.6, 0.62))
        cannon(part, (9.6, 0.62, D + 3.44), 1.0, 4)
        solid_lathe(part, [(0.55, zt), (0.55, zt + 0.12), (0.46, zt + 0.16), (0.46, zt + 0.42), (0.0, zt + 0.42)], "Metal", 36, (1.2, 0))
        part.beam((1.2, 0, zt + 0.55), (7.7, 0, zt + 0.62), 0.28, "GlossWhite", height=0.34)
        part.beam((7.6, 0, zt + 0.86), (2.2, 0, zt + 0.98), 0.20, "GlossRed", height=0.24)
        part.tube((7.65, -0.22, zt + 0.72), (7.65, 0.22, zt + 0.72), 0.15, "Dark", 24, caps=True)
        part.tube((2.2, 0, zt + 0.98), (1.45, 0, zt + 1.0), 0.07, "Metal", 16)
        part.transformed(Matrix.Translation((1.45, 0, zt + 1.0)) @ Matrix.Rotation(math.radians(-90), 4, "Y"), lambda: solid_lathe(part, [(0.10, 0.0), (0.10, 0.14), (0.05, 0.22), (0.015, 0.52), (0.0, 0.53)], "GlossSilver", 22))
        for x in (3.0, 5.0, 6.6):
            part.box((x, 0.17, zt + 0.60), (0.10, 0.05, 0.10), "Dark")
        part.sweep([(1.4, 0.18, zt + 0.5), (3.0, 0.20, zt + 0.62), (5.0, 0.20, zt + 0.64), (7.4, 0.20, zt + 0.70)], [0.035] * 4, "Dark", sides=8)
        for s in (-1, 1):                       # escada e o guarda-corpo do teto
            part.tube((5.0, s * 1.36, zt), (5.0, s * 1.36, zt + 0.30), 0.016, "Metal", 8)
            part.tube((8.0, s * 1.36, zt), (8.0, s * 1.36, zt + 0.30), 0.016, "Metal", 8)
            part.tube((2.2, s * 1.36, zt), (2.2, s * 1.36, zt + 0.30), 0.016, "Metal", 8)
            part.tube((2.2, s * 1.36, zt + 0.30), (8.0, s * 1.36, zt + 0.30), 0.018, "Metal", 8)
        chevrons(part, 0.228, 0, 2.7, D + 0.95, D + 2.5)
        for s in (-1, 1):
            for k, sl in enumerate(("GlossRed", "Accent")):
                part.transformed(truck.along_x(0.222, s * 1.25, D + 0.84 + k * 0.15) @ Matrix.Rotation(math.pi, 4, "X"), lambda: solid_lathe(part, [(0.06, 0.0), (0.055, 0.025), (0.0, 0.03)], sl, 18))
        for k in range(8):
            part.tube((0.16, 0.35, D + 0.75 + k * 0.30), (0.16, 0.80, D + 0.75 + k * 0.30), 0.016, "Metal", 8)
        for y in (0.35, 0.80):
            part.tube((0.16, y, D + 0.7), (0.16, y, D + 3.25), 0.020, "Metal", 8)
        span(part, 0.05, 0.30, -1.4, 1.4, D + 0.60, D + 0.70, "Metal")
    part.transformed(Matrix.Translation((-6.3, 0, -D)), build)


def cannon(part, p, size, pitch):
    """Canhão de espuma: o cotovelo, o tubo e o bocal estriado, apontado para +X."""
    p = Vector(p)
    part.tube(p - Vector((0, 0, 0.10 * size)), p + Vector((0, 0, 0.12 * size)), 0.085 * size, "Metal", 20, caps=True)
    m = Matrix.Translation(p + Vector((0, 0, 0.16 * size))) @ Matrix.Rotation(math.radians(90 - pitch), 4, "Y")
    part.transformed(m, lambda: (solid_lathe(part, [(0.0, -0.18 * size), (0.10 * size, -0.16 * size), (0.10 * size, 0.06 * size), (0.065 * size, 0.12 * size), (0.065 * size, 0.62 * size), (0.10 * size, 0.70 * size), (0.10 * size, 0.96 * size), (0.085 * size, 0.96 * size)], "GlossRed", 28),
                                 solid_lathe(part, [(0.085 * size, 0.95 * size), (0.0, 0.90 * size)], "Dark", 24), solid_lathe(part, [(0.102 * size, 0.76 * size), (0.102 * size, 0.80 * size)], "Accent", 28)))


def ambulance(part):
    """A van da empresa, branca e vermelha, com a cruz, a barra de luzes e a maca atrás da porta."""
    def build():
        car.van(part, "GlossWhite", "GlossRed")
        for s in (-1, 1):
            for w, h in ((0.50, 0.16), (0.16, 0.50)):
                part.box((1.15, s * 0.915, 1.82), (w, 0.10, h), "GlossRed")
            R.sign(part, "RESGATE", 2.72, s * 0.935, 1.80, 0.26, "GlossRed", facing="+Y" if s > 0 else "-Y", depth=0.05)
            beacon(part, 0.35, s * 0.62, 2.40)
        R.rounded(part, 3.75, 0, 0.14, 0.66, 0.05, 2.36, 2.44, "Dark")
        light_bar(part, 3.75, 0, 2.42, 1.5)
        R.rounded(part, 1.9, 0, 0.45, 0.50, 0.08, 2.41, 2.62, "GlossWhite", bevel=0.05)
    part.transformed(Matrix.Translation((-2.85, 0, 0)), build)


BUILDERS = {"SM_Support_FireEngine": fire_engine, "SM_Support_CrashTender": crash_tender, "SM_Support_Ambulance": ambulance}
