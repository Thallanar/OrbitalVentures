"""Nível 2 da plataforma de lançamento, a industrial, do Kestrel 9: os detalhes que a estrutura de build_launchpad.py recebe. Nada aqui muda as medidas,
os sockets nem os limites da plataforma original, que o jogo já usa."""

import math

from mathutils import Matrix, Vector

import antenna_props as A
import build_depot as DP
import build_teststand as T
import car
import encaixe
import launchpad_params as P
import pad_props as G
import props as R
import truck
from lab_props import solid_lathe

D, TAU = P.DECK_Z, 2 * math.pi
span, put, rail, pipe = G.span, G.put, G.rail, G.pipe
CX, HH = P.TOWER_CENTER_X, P.TOWER_HALF
INSET = HH - P.TOWER_LEG / 2
BASE = D + 0.6
LEVELS = [BASE + (P.TOWER_TOP_Z - BASE) * k / P.TOWER_LEVELS for k in range(P.TOWER_LEVELS + 1)]


def elevator(part):
    """O poço do elevador de obra: quatro montantes, os anéis, a cabine, o contrapeso e os cabos."""
    h, z1 = P.TOWER_CORE / 2, P.TOWER_TOP_Z
    for sx in (-1, 1):
        for sy in (-1, 1):
            part.box((CX + sx * h, sy * h, (BASE + z1) / 2), (0.14, 0.14, z1 - BASE), "Metal")
    n = round((z1 - BASE) / 1.98)
    for k in range(n + 1):
        z = BASE + (z1 - BASE) * k / n
        for s in (-1, 1):
            part.box((CX, s * h, min(z, z1 - 0.05)), (2 * h, 0.07, 0.09), "Metal")
            part.box((CX + s * h, 0, min(z, z1 - 0.05)), (0.07, 2 * h, 0.09), "Metal")
    for k in range(9):          # a tela, nos quatro lados; no da frente, com o vão da porta
        q = -h + k * 2 * h / 8
        for a in ((CX + q, h), (CX + q, -h), (CX - h, q)) + (((CX + h, q),) if abs(q) > 0.5 else ()):
            part.tube((*a, BASE), (*a, z1), 0.012, "Metal", 5)
    for z in LEVELS[:-1]:       # a porta de cada piso
        zd = z + (0.0 if z == BASE else 0.30)
        span(part, CX + h + 0.03, CX + h + 0.10, -0.55, 0.55, zd, zd + 2.15, "Livery2")
        span(part, CX + h + 0.10, CX + h + 0.112, -0.012, 0.012, zd + 0.05, zd + 2.10, "Dark")
        for q in (-0.12, 0.12):
            part.box((CX + h + 0.115, q, zd + 1.1), (0.04, 0.03, 0.22), "Metal")
    zc = LEVELS[4] + 0.30
    R.rounded(part, CX, 0, h - 0.22, h - 0.25, 0.06, zc, zc + 2.5, "Livery", bevel=0.05)
    for s in (-1, 1):
        span(part, CX + s * (h - 0.21) - 0.01, CX + s * (h - 0.21) + 0.01, -0.5, 0.5, zc + 1.0, zc + 2.1, "Glass")
        part.tube((CX, s * 0.15, zc + 2.5), (CX, s * 0.15, z1 + 0.35), 0.018, "Dark", 6)
        part.tube((CX - h + 0.13, s * 0.15, LEVELS[8] + 2.6), (CX - h + 0.13, s * 0.15, z1 + 0.35), 0.018, "Dark", 6)
    span(part, CX - h + 0.07, CX - h + 0.19, -0.6, 0.6, LEVELS[8], LEVELS[8] + 2.6, "Dark")
    R.rounded(part, CX, 0, 0.9, 0.8, 0.08, z1 + 0.3, z1 + 1.5, "Body", bevel=0.05)
    span(part, CX + 0.90, CX + 0.93, -0.35, 0.35, z1 + 0.32, z1 + 1.40, "Livery2")      # a porta e a grelha da casa de máquinas
    part.box((CX + 0.95, 0.25, z1 + 0.85), (0.05, 0.04, 0.16), "Metal")
    for k in range(5):
        span(part, CX - 0.45, CX + 0.45, -0.83, -0.79, z1 + 0.62 + k * 0.13, z1 + 0.69 + k * 0.13, "Dark")


def stair_tower(part):
    """A escada da face sul, numa laje própria. A passarela leva cada patamar até a entrada do piso, no meio da face, onde as diagonais deixam 2 m livres."""
    step, z0 = LEVELS[1] - LEVELS[0], BASE + 0.30       # os patamares ficam na altura dos pisos, por cima das vigas
    yc, y0, y1 = HH + 2.4, HH + 1.2, HH + 3.6
    span(part, CX - 4.3, CX + 4.3, HH + 1.0, HH + 4.0, D, z0, "Concrete")
    for k in range(4):
        span(part, CX - 3.55, CX - 2.65, HH + 4.0 + k * 0.30, HH + 4.3 + k * 0.30, D, z0 - 0.18 * (k + 1), "Concrete")
    T.stairs(part, CX, yc, z0, LEVELS[-1] + 0.30, step, w=2.4, run=5.0)
    for k, zl in enumerate(LEVELS[1:], 1):
        s, z = (1 if k % 2 else -1), zl + 0.30
        for q in (-1, 1):       # as vigas que prendem as colunas umas às outras e à torre
            part.beam((CX + q * 3.68, HH - 0.05, zl + 0.10), (CX + q * 3.68, y1, zl + 0.10), 0.12, "Metal", height=0.16)
        part.beam((CX - 3.7, y1, zl + 0.10), (CX + 3.7, y1, zl + 0.10), 0.12, "Metal", height=0.16)
        rail(part, (CX + s * 2.55, y1 - 0.03, z), (CX + s * 3.6, y1 - 0.03, z))
        if k == P.TOWER_LEVELS:     # no fim, a faixa por onde não sobe mais nenhum lance
            rail(part, (CX + s * 2.53, y0 + 0.05, z), (CX + s * 2.53, yc - 0.05, z))
        if closed(zl):
            rail(part, (CX + s * 2.55, y0 + 0.03, z), (CX + s * 3.6, y0 + 0.03, z))
            continue
        a, b = sorted((CX - s * 0.6, CX + s * 3.7))
        span(part, a, b, HH + 0.07, y0, z - 0.10, z, "Metal")
        span(part, CX - 0.6, CX + 0.6, HH - 0.60, HH + 0.07, z - 0.10, z, "Metal")
        for q in (-0.5, 0.5):
            part.beam((CX + q, HH - 0.2, zl + 0.10), (CX + q, y0, zl + 0.10), 0.10, "Metal", height=0.20)
        rail(part, (CX - s * 0.57, y0 - 0.03, z), (CX + s * 2.45, y0 - 0.03, z))
        rail(part, (CX - s * 0.57, HH + 0.11, z), (CX - s * 0.57, y0 - 0.03, z))
        rail(part, (CX + s * 0.66, HH + 0.11, z), (CX + s * 3.67, HH + 0.11, z))
        rail(part, (CX + s * 3.67, HH + 0.11, z), (CX + s * 3.67, y0 - 0.12, z))


def closed(z):
    """Os níveis tapados pelo painel da empresa, onde não há passagem da escada para o piso."""
    return P.TOWER_SIGN[0] - 2.2 < z + 0.30 < P.TOWER_SIGN[1]


def pipe_run(zt, y):
    """Por onde sobe uma linha de propelente dentro da torre: o x dela e o trecho final, até a caixa da dobradiça do braço."""
    x = P.TOWER_FACE_X - 1.1
    q = math.copysign(0.30, y)
    return x, [(x, y, zt), (x, y, zt + 0.4), (x, q, zt + 0.4), (P.TOWER_FACE_X - 0.62, q, zt + 0.4)]


def tower(part):
    elevator(part)
    top = P.TOWER_TOP_Z
    e, xe, c = 3.47, CX + 3.26, 3.27        # rente às diagonais, por dentro, e de pilar a pilar
    for k, z in enumerate(LEVELS[1:-1], 1):
        zr = z + 0.30           # o topo do piso
        rail(part, (CX - e, -c, zr), (CX - e, c, zr))
        rail(part, (xe, -c, zr), (xe, c, zr))
        rail(part, (CX - c, -e, zr), (CX + 3.23, -e, zr))
        if closed(z):
            rail(part, (CX - c, e, zr), (CX + 3.23, e, zr))
        else:
            rail(part, (CX - c, e, zr), (CX - 0.63, e, zr))
            rail(part, (CX + 0.63, e, zr), (CX + 3.23, e, zr))
        side = 1 if k % 3 else -1
        R.rounded(part, CX - 2.7, side * 2.6, 0.5, 0.26, 0.04, zr, zr + 1.72, ("Body", "Livery2", "Livery")[k % 3], bevel=0.02)
        part.box((CX - 2.7, side * 2.6 - side * 0.265, zr + 1.27), (0.6, 0.012, 0.25), "Dark")
        part.box((CX - 2.5, side * 2.6 - side * 0.27, zr + 0.77), (0.04, 0.02, 0.14), "Metal")
    for z in LEVELS[1:]:        # as luminárias, no teto de cada piso
        for s in (-1, 1):
            part.box((CX + s * 2.4, 0, z + (0.16 if z != LEVELS[-1] else -0.04)), (0.16, 1.5, 0.08), "LightPanel")
    for sx in (-1, 1):          # chapas de nó com parafusos, por fora dos pilares
        for sy in (-1, 1):
            for z in LEVELS[1:-1]:
                part.box((CX + sx * INSET, sy * (HH + 0.012), z), (1.05, 0.024, 0.95), "Body")
                for i in (-0.38, 0.0, 0.38):
                    for j in (-0.32, 0.32):
                        part.tube((CX + sx * INSET + i, sy * (HH + 0.024), z + j), (CX + sx * INSET + i, sy * (HH + 0.05), z + j), 0.035, "Metal", 6, caps=True, smooth=False)
            part.box((CX + sx * INSET, sy * INSET, BASE + 0.04), (1.2, 1.2, 0.08), "Metal")
            for i in (-0.48, 0.48):
                for j in (-0.48, 0.48):
                    part.tube((CX + sx * INSET + i, sy * INSET + j, BASE + 0.08), (CX + sx * INSET + i, sy * INSET + j, BASE + 0.22), 0.05, "Dark", 6, caps=True, smooth=False)
    stair_tower(part)
    # leitos de cabos na face oeste e as braçadeiras das linhas de propelente
    for y in (-1.7, 1.7):
        G.tray(part, (CX - HH - 0.25, y, BASE), (CX - HH - 0.25, y, top - 4.0), 0.6, 6)
        for z in LEVELS[1:-1]:
            part.box((CX - HH - 0.02, y, z), (0.44, 0.8, 0.10), "Metal")
        span(part, CX - HH - 0.46, CX - HH - 0.11, y - 0.4, y + 0.4, top - 4.02, top - 3.2, "Livery2")      # a caixa onde os cabos entram
    for y, zt in ((2.6, P.ARM_FAIRING_Z - 1.4), (-2.6, P.ARM_S2_Z - 1.4)):
        x, end = pipe_run(zt, y)
        for z in LEVELS[1:-1]:
            if z < zt - 0.4:    # a braçadeira de cada piso, com o braço até a viga
                part.tube((x, y, z - 0.10), (x, y, z + 0.40), P.PIPE_RADIUS * 1.35, "Metal", 18, caps=True, smooth=False)
                span(part, x, CX + 3.32, y - 0.08, y + 0.08, z - 0.08, z + 0.08, "Metal")
        pipe(part, end, 0.17, "Metal", flanges=False)
        G.valve(part, x, math.copysign(1.4, y), zt + 0.5, 0.7, 0.09)
    # o teto: guarda-corpo, guincho, ar-condicionado e projetores
    z = top + 0.3
    for a, b in (((-3.9, -3.9), (3.9, -3.9)), ((-3.9, 3.9), (-0.63, 3.9)), ((0.63, 3.9), (3.9, 3.9)), ((-3.9, -3.9), (-3.9, 3.9)), ((3.9, -3.9), (3.9, 3.9))):
        rail(part, (CX + a[0], a[1], z), (CX + b[0], b[1], z))       # aberto na chegada da escada
    part.tube((CX + 2.9, -2.9, z), (CX + 2.9, -2.9, z + 3.4), 0.16, "Accent", 18, caps=True)
    part.beam((CX + 2.6, -2.75, z + 3.3), (CX + 6.3, -4.4, z + 3.6), 0.22, "Accent", height=0.30)
    part.beam((CX + 2.9, -2.9, z + 1.6), (CX + 4.6, -3.65, z + 3.35), 0.12, "Accent")
    part.tube((CX + 6.1, -4.3, z + 3.45), (CX + 6.1, -4.3, z + 1.9), 0.018, "Dark", 6)
    put(part, CX + 6.1, -4.3, z + 1.5, 0, lambda: R.rounded(part, 0, 0, 0.14, 0.10, 0.04, 0.0, 0.42, "Accent", bevel=0.03))
    R.rounded(part, CX - 2.6, 2.4, 0.8, 0.9, 0.06, z, z + 1.2, "Livery2", bevel=0.04)
    solid_lathe(part, [(0.55, z + 1.2), (0.55, z + 1.28), (0.0, z + 1.28)], "Dark", 28, (CX - 2.6, 2.4))
    for y in (-2.6, -1.3, 1.3):
        m = Matrix.Translation((CX + 4.45, y, z + 0.55)) @ Matrix.Rotation(math.radians(38), 4, "Y")
        G.projector(part, m)
        part.beam((CX + 3.95, y, z - 0.12), m @ Vector((-0.05, 0, -0.33)), 0.12, "Metal", height=0.06)      # o braço, da borda do teto
    for k in (3, 6):            # projetores no meio da torre, que lavam o foguete de luz
        for s in (-1, 1):
            G.projector(part, Matrix.Translation((P.TOWER_FACE_X + 0.25, s * 3.6, LEVELS[k] + 1.4)) @ Matrix.Rotation(math.radians(-s * 18), 4, "Z"))
            span(part, P.TOWER_FACE_X - 0.05, P.TOWER_FACE_X + 0.26, s * 3.6 - 0.15, s * 3.6 + 0.15, LEVELS[k] + 0.99, LEVELS[k] + 1.06, "Metal")      # presa no pilar


def table_rails(part, trays=True):
    """O guarda-corpo da mesa, aberto só na escada do canto sudeste e nos leitos de cabos, e a escada, que passa por fora da mureta da vala."""
    h, z = P.TABLE_HALF, P.TABLE_TOP_Z
    e, y, w = h - 0.15, 6.8, 0.63
    rail(part, (e, -e, z), (e, y - w, z))
    for s in (-1, 1):
        rail(part, (-e, s * e, z), (e, s * e, z))
        if trays:
            rail(part, (-e, s * e, z), (-e, s * 4.05, z))
    rail(part, (-e, -3.15 if trays else -e, z), (-e, 3.15 if trays else e, z))
    for k in range(7):
        part.box((h + 0.2 + k * 0.28, y, z - 0.16 - k * 0.25), (0.30, 1.2, 0.04), "Metal")
    for q in (-1, 1):
        a, b, up = Vector((h, y + q * w, z - 0.1)), Vector((h + 2.05, y + q * w, D)), Vector((0, 0, 1.05))
        part.beam(a, b, 0.06, "Body", height=0.26)
        part.beam(a + up, b + up, 0.05, "Accent")
        for t in (0.02, 0.5, 0.97):
            p = a.lerp(b, t)
            part.tube(p, p + up, 0.024, "Accent", 6, caps=True)
        part.tube((e, y + q * w, z + 0.95), a + up, 0.024, "Accent", 6, caps=True)
    part.box((e, y + w, z + 0.55), (0.06, 0.06, 1.1), "Accent")


def table(part):
    """A mesa: os canhões do dilúvio, o coletor, a escada, os guarda-corpos, os parafusos, as tampas e os cabos."""
    h, z = P.TABLE_HALF, P.TABLE_TOP_Z
    for k in range(36):         # parafusos em volta do furo
        a = TAU * (k + 0.5) / 36
        r = P.TABLE_HOLE_RADIUS + 1.0
        part.tube((r * math.cos(a), r * math.sin(a), z), (r * math.cos(a), r * math.sin(a), z + 0.05), 0.045, "Dark", 6, caps=True, smooth=False)
    for x, y in ((6.6, -3.4), (6.6, 3.4), (3.4, 6.8), (3.4, -6.8), (-3.4, 6.8), (-3.4, -6.8)):
        G.nozzle(part, x, y, z, 1.5, math.degrees(math.atan2(-y, -x)), 0.20)
    ring = [(3.9 * math.cos(TAU * k / 64), 3.9 * math.sin(TAU * k / 64), z - P.TABLE_PLATE - 0.30) for k in range(65)]
    part.sweep(ring, [0.16] * 65, "Livery", sides=12)
    # placas do tampo: juntas e tampas de inspeção
    for s in (-1, 1):
        for c in (-4.7, 4.7):
            part.box((c, s * (h + 4.4) / 2, z + 0.004), (0.05, h - 4.4, 0.008), "Dark")
            part.box((s * (h + 4.4) / 2, c, z + 0.004), (h - 4.4, 0.05, 0.008), "Dark")
        R.rounded(part, 5.9, s * 5.7 if s < 0 else 1.2, 0.55, 0.40, 0.06, z, z + 0.03, "Metal")
        R.rounded(part, -5.9, s * 6.3, 0.60, 0.45, 0.06, z, z + 0.03, "Metal")
    table_rails(part)
    for deg in P.TSM_ANGLES_DEG:    # mastros da cauda: a porta, as faixas, a tampa que fecha e os cabos no tampo
        def tsm():
            r = P.TSM_RADIUS
            span(part, r + 0.60, r + 0.625, -0.42, 0.42, z + 0.4, z + 2.4, "Livery2")
            part.box((r + 0.63, 0.30, z + 1.4), (0.04, 0.05, 0.2), "Metal")
            for s in (-1, 1):
                span(part, r - 0.6, r + 0.6, s * 0.605 - 0.008, s * 0.605 + 0.008, P.TSM_TOP_Z - 0.8, P.TSM_TOP_Z - 0.3, "Livery")
            part.beam((r - 0.5, 0, P.TSM_TOP_Z + 0.2), (r - 1.5, 0, P.TSM_TOP_Z + 0.75), 1.1, "Accent", height=0.08)
            part.tube((r - 0.6, 0.42, P.TSM_HOSE_Z - 0.8), (P.ROCKET_CLEAR + 0.22, 0.30, P.TSM_HOSE_Z - 0.35), 0.05, "Accent", 10)
            part.tube((r - 0.6, -0.42, P.TSM_HOSE_Z - 0.8), (P.ROCKET_CLEAR + 0.22, -0.30, P.TSM_HOSE_Z - 0.35), 0.05, "Metal", 10)
        part.transformed(Matrix.Rotation(math.radians(deg), 4, "Z"), tsm)
    for s in (-1, 1):
        G.tray(part, (-4.95, s * 3.6, z + 0.12), (-9.85, s * 3.6, z + 0.12), 0.5, 5)
        span(part, -4.97, -4.72, s * 3.6 - 0.34, s * 3.6 + 0.34, z, z + 0.42, "Livery2")          # as caixas das duas pontas: na mesa e no pilar da torre
        span(part, -10.02, -9.83, s * 3.6 - 0.34, s * 3.6 + 0.34, z - 0.15, z + 0.55, "Livery2")
        for x in (-5.8, -6.6, -7.4):
            part.box((x, s * 3.6, z + 0.035), (0.10, 0.6, 0.07), "Metal")
        part.box((-h - 1.0, s * 3.6, (D + z + 0.07) / 2), (0.12, 0.6, z + 0.07 - D), "Metal")
    for deg in P.CLAMP_ANGLES_DEG:
        a = math.radians(deg)
        c, s = math.cos(a), math.sin(a)
        part.tube((4.6 * c, 4.6 * s, z + 0.15), (3.3 * c, 3.3 * s, z + 0.75), 0.10, "Metal", 16, caps=True)
        part.tube((5.0 * c, 5.0 * s, z + 0.10), (4.3 * c, 4.3 * s, z + 0.30), 0.17, "Livery", 18, caps=True)


def trench(part):
    """O fosso: as costuras do defletor, os tubos de água, as juntas das paredes, a fuligem, o guarda-corpo e a adutora."""
    hw, d = P.TRENCH_HALF_WIDTH, P.deflector_z
    for k in range(1, 8):
        x = P.PIT_WEST_X + P.DEFLECTOR_RADIUS * (1 - math.cos(math.pi / 2 * k / 8))
        z = d(x)
        n = Vector((P.DEFLECTOR_CENTER_X - x, 0, D - z)).normalized()
        c = Vector((x, 0, z)) + n * 0.03
        part.beam(c - Vector((0, hw, 0)), c + Vector((0, hw, 0)), 0.14, "Dark", height=0.05, up=n)
        for y in range(-5, 6):
            p = c + Vector((0, y, 0)) + n * 0.02
            part.tube(p, p + n * 0.05, 0.05, "Metal", 6, caps=True, smooth=False)
    xw = P.PIT_WEST_X - 0.55     # o coletor da cortina: sai do chão ao norte e corre sobre berços
    pipe(part, [(xw, -hw - 2.4, D - 0.1), (xw, -hw - 2.4, D + 0.35), (xw, hw + 1.4, D + 0.35)], 0.24, "Livery")
    part.box((xw, -hw - 2.4, D + 0.04), (0.8, 0.8, 0.08), "Concrete")
    for y in (-4.6, -1.6, 1.6, 4.6, hw + 1.1):
        part.box((xw, y, D + 0.09), (0.55, 0.25, 0.18), "Concrete")
    for k in range(12):         # a cortina de água no alto do defletor
        y = -hw + 0.5 + k * (2 * hw - 1.0) / 11
        part.tube((P.PIT_WEST_X - 0.5, y, D + 0.35), (P.PIT_WEST_X + 0.25, y, D + 0.12), 0.07, "Metal", 10, caps=True)
    for k in range(1, 14):
        x = P.PIT_WEST_X + 3.0 + k * 3.6
        if x < P.TRENCH_END_X - 3.0:
            for s in (-1, 1):
                part.box((x, s * (hw - 0.012), (d(x) + D) / 2), (0.05, 0.03, D - d(x)), "Dark")
    G.scorch(part, d, [], hw, P.DEFLECTOR_CENTER_X, P.DEFLECTOR_CENTER_X + 27.0)
    for s in (-1, 1):
        y = s * (hw + 0.4)
        xa, xb = P.TABLE_HALF + 1.2, P.TRENCH_END_X - 1.2
        rail(part, (xa, y, D + 0.7), (xb, y, D + 0.7), "Metal")
        n = int((xb - xa) / 1.3)
        for k in range(0, n, 2):
            span(part, xa + k * 1.3, xa + (k + 1) * 1.3, y + s * 0.15, y + s * 0.162, D + 0.45, D + 0.65, "Accent")
    # a adutora do dilúvio: do limite norte do pátio até os canhões, com as válvulas
    zz = D + 0.75
    for k, x in enumerate((4.6, 6.4)):
        R.rounded(part, x, P.APRON_Y[0] + 1.4, 0.80, 0.85, 0.10, D, D + 0.35, "Concrete", bevel=0.05)      # a caixa por onde a adutora sai do chão
        pipe(part, [(x, P.APRON_Y[0] + 1.4, D + 0.1), (x, P.APRON_Y[0] + 1.4, zz), (x, -P.TABLE_HALF - 0.6, zz), (x, -P.TABLE_HALF - 0.6, D + 1.35), (x, -P.TABLE_HALF + 0.4, D + 1.35)], 0.42, "Livery")
        for y in (-31.0, -24.0, -17.0, -11.0):
            span(part, x - 0.35, x + 0.35, y - 0.3, y + 0.3, D, D + 0.4, "Concrete")
        y = -20.5 + k * 1.8
        part.tube((x, y - 0.3, zz), (x, y + 0.3, zz), 0.62, "Metal", 28, caps=True, smooth=False)
        part.tube((x, y, zz + 0.4), (x, y, zz + 1.1), 0.13, "Metal", 14)
        R.rounded(part, x, y, 0.30, 0.30, 0.05, zz + 1.1, zz + 1.7, "Accent", bevel=0.04)


def propellants(part):
    """A esfera de oxigênio e os tanques de querosene, com tudo o que dá acesso a eles e os segura."""
    x, y = P.LOX_SPHERE
    r, zc = P.LOX_RADIUS, P.LOX_CENTER_Z
    for k in range(8):
        def leg(j, z):          # o eixo da perna j na altura z: elas se inclinam para dentro
            a, rr = TAU * (j + 0.5) / 8, r + 0.4 + (r * 0.97 - r - 0.4) * (z - D) / (zc - D)
            return (x + rr * math.cos(a), y + rr * math.sin(a), z)
        for i, j in ((k, k + 1), (k + 1, k)):
            part.tube(leg(i, D + 0.6), leg(j, zc - 1.4), 0.03, "Metal", 8)
    G.sphere_top(part, x, y, zc, r, 1.3, *G.sphere_stairs(part, x, y, zc, r, a0=0.58))
    zt = zc + r
    for k in range(3):
        G.valve(part, x + 0.55 * math.cos(2.1 * k), y + 0.55 * math.sin(2.1 * k), zt + 0.08, 0.8, 0.07)
    for xa, xb, ya, yb in ((x - 7.2, x + 7.2, y - 7.2, y - 7.0), (x - 7.2, x + 7.2, y + 7.0, y + 7.2), (x - 7.2, x - 7.0, y - 7.2, y + 7.2), (x + 7.0, x + 7.2, y - 7.2, y - 0.6), (x + 7.0, x + 7.2, y + 0.6, y + 7.2)):
        span(part, xa, xb, ya, yb, D, D + 0.8, "Concrete")
    pipe(part, [(x, y, zc - r), (x, y, P.PIPE_Z)], 0.24, "Metal", flanges=False)
    G.valve(part, x + 2.5, y, P.PIPE_Z + 0.2, 0.9, 0.12)
    for k in range(6):          # vaporizador
        span(part, x + 4.6, x + 6.2, y - 6.2 + k * 0.32, y - 6.16 + k * 0.32, D + 0.3, D + 2.6, "Metal")
    for u in (x + 4.8, x + 6.0):        # os pés, e os coletores que ligam as aletas por baixo e por cima
        span(part, u - 0.08, u + 0.08, y - 6.4, y - 4.4, D, D + 0.32, "Metal")
    # o líquido sai da linha principal e entra por baixo; o gás volta por cima para a esfera, e é ele que a mantém sob pressão
    pipe(part, [(x + 6.0, y - 6.35, D + 0.60), (x + 6.0, y, D + 0.60)], 0.06, "Metal", flanges=False)
    G.valve(part, x + 6.0, y - 2.4, D + 0.64, 0.55, 0.05)
    c = Vector((x, y, zc))
    p = Vector((x + 4.8, y - 4.1, zc - 1.6))
    pipe(part, [(x + 4.8, y - 6.35, D + 2.35), (x + 4.8, y - 4.1, D + 2.35), p, c + (p - c).normalized() * (r - 0.03)], 0.06, "Metal", flanges=False)
    # querosene: cintas, passarela entre os dois, escada, suspiros, coletor e a bacia
    (ax, ay), (_, by) = P.RP1_TANKS
    top = P.RP1_CENTER_Z + P.RP1_RADIUS
    for _, ty in P.RP1_TANKS:
        for dx in (-5.2, -2.6, 0.0, 2.6, 5.2):
            m = Matrix.Translation((ax + dx - 0.04, ty, P.RP1_CENTER_Z)) @ Matrix.Rotation(math.radians(90), 4, "Y")
            part.transformed(m, lambda: solid_lathe(part, [(P.RP1_RADIUS + 0.01, 0.0), (P.RP1_RADIUS + 0.03, 0.0), (P.RP1_RADIUS + 0.03, 0.08), (P.RP1_RADIUS + 0.01, 0.08)], "Metal", 48))
        m = Matrix.Translation((ax - 1.7, ty, P.RP1_CENTER_Z)) @ Matrix.Rotation(math.radians(90), 4, "Y")
        part.transformed(m, lambda: part.lathe([(P.RP1_RADIUS + 0.012, 0.0), (P.RP1_RADIUS + 0.012, 1.2)], "Livery", 48))
        solid_lathe(part, [(0.35, top - 0.05), (0.35, top + 0.18), (0.42, top + 0.18), (0.42, top + 0.26), (0.0, top + 0.28)], "Metal", 24, (ax + 2.0, ty))
        part.tube((ax - 4.0, ty, top - 0.05), (ax - 4.0, ty, top + 1.3), 0.07, "Metal", 12)
        part.sweep([(ax - 4.0, ty, top + 1.25), (ax - 4.0, ty + 0.12, top + 1.45), (ax - 4.0, ty + 0.3, top + 1.3)], [0.07] * 3, "Metal", sides=10, cap=True)
        part.tube((ax - 4.0, ty + 0.27, top + 1.325), (ax - 4.0, ty + 0.34, top + 1.27), 0.085, "Dark", 12, caps=True)       # a tela da boca
        pipe(part, [(ax + 5.2, ty, P.RP1_CENTER_Z - P.RP1_RADIUS + 0.1), (ax + 5.2, ty, P.PIPE_Z), (ax + 6.9, ty, P.PIPE_Z), (ax + 6.9, (ay + by) / 2, P.PIPE_Z)], 0.16, "Metal", flanges=False)
        G.valve(part, ax + 6.2, ty, P.PIPE_Z + 0.12, 0.7, 0.09)
    ym = (ay + by) / 2
    span(part, ax - 5.0, ax + 4.4, ym - 0.9, ym + 0.9, top - 0.15, top - 0.08, "Metal")
    for s in (-1, 1):
        rail(part, (ax - 5.0, ym + s * 0.88, top - 0.08), (ax + 4.4, ym + s * 0.88, top - 0.08))
    rail(part, (ax + 4.37, ym - 0.88, top - 0.08), (ax + 4.37, ym + 0.88, top - 0.08))
    for dx in (-4.6, 0.0, 4.0):
        for s in (-1, 1):
            part.box((ax + dx, ym + s * 0.8, (D + top - 0.15) / 2), (0.12, 0.12, top - 0.15 - D), "Metal")
    A.ladder(part, ax - 5.08, ym, D, top - 0.08, (-1, 0), cage=False)
    x0, x1, y0, y1 = ax - 7.6, ax + 7.6, by - 2.8, ay + 2.8
    for xa, xb, ya, yb in ((x0, x1, y0, y0 + 0.2), (x0, x1, y1 - 0.2, y1), (x0, x0 + 0.2, y0, y1), (x1 - 0.2, x1, y0, ym - 0.6), (x1 - 0.2, x1, ym + 0.6, y1)):
        span(part, xa, xb, ya, yb, D, D + 0.7, "Concrete")


def yard(part):
    """O pátio: os trilhos do galpão, a casa elétrica, os projetores, os hidrantes, os canhões de espuma e o que a equipe deixou perto da mesa."""
    G.rails_in_deck(part, "y", P.TABLE_HALF + 0.4, P.APRON_Y[1] - 0.6, 5.0)
    for s in (-1, 1):           # os mancais do eretor
        put(part, s * 2.5, P.TABLE_HALF + 1.4, D, 0, lambda: (R.rounded(part, 0, 0, 0.55, 0.8, 0.10, 0.0, 0.55, "Concrete", bevel=0.05),
                                                             [span(part, q * 0.28 - 0.06, q * 0.28 + 0.06, -0.35, 0.35, 0.55, 1.25, "Accent") for q in (-1, 1)],
                                                             part.tube((-0.45, 0, 0.98), (0.45, 0, 0.98), 0.15, "Metal", 22, caps=True)))
    # casa elétrica
    x0, x1, y0, y1 = -38.0, -30.5, -7.0, 5.0
    for y in (y0 + 1.0, (y0 + y1) / 2, y1 - 1.0):
        span(part, x0 + 0.3, x1 - 0.3, y - 0.3, y + 0.3, D, D + 0.7, "Concrete")
    span(part, x0, x1, y0, y1, D + 0.7, D + 4.2, "Body")
    for k in range(24):         # nervuras da chapa
        y = y0 + 0.25 + k * (y1 - y0 - 0.5) / 23
        for x in (x0 - 0.02, x1 + 0.02):
            part.box((x, y, D + 2.4), (0.05, 0.16, 3.3), "Body")
    span(part, x0 - 0.2, x1 + 0.2, y0 - 0.2, y1 + 0.2, D + 4.2, D + 4.42, "Livery")
    span(part, x1 + 0.03, x1 + 0.09, -2.2, -0.2, D + 0.75, D + 3.1, "Livery2")
    part.box((x1 + 0.10, -1.2, D + 1.9), (0.02, 0.03, 2.3), "Dark")
    part.box((x1 + 0.12, -1.35, D + 1.8), (0.05, 0.04, 0.25), "Metal")
    part.box((x1 + 0.08, -1.2, D + 3.4), (0.16, 0.5, 0.10), "LightPanel")
    for k in range(4):
        part.box((x1 + 0.25 + k * 0.28, -1.2, D + 0.62 - k * 0.17), (0.3, 1.8, 0.04), "Metal")
    for s in (-1, 1):           # as longarinas e o corrimão, com pés
        a, b, up = Vector((x1, -1.2 + s * 0.92, D + 0.72)), Vector((x1 + 1.20, -1.2 + s * 0.92, D + 0.03)), Vector((0, 0, 1.0))
        part.beam(a, b, 0.05, "Body", height=0.18)
        part.beam(a + up, b + up, 0.045, "Accent")
        for t in (0.05, 0.95):
            p = a.lerp(b, t)
            part.tube(p, p + up, 0.022, "Accent", 6, caps=True)
    for y in (-5.4, 2.1, 3.9):
        R.rounded(part, x1 + 0.46, y, 0.42, 0.75, 0.05, D + 1.2, D + 2.9, "Livery2", bevel=0.03)
        part.transformed(Matrix.Translation((x1 + 0.878, y, D + 2.05)) @ Matrix.Rotation(math.radians(90), 4, "Y"), lambda: solid_lathe(part, [(0.5, 0.0), (0.5, 0.04), (0.08, 0.03), (0.0, 0.03)], "Dark", 28))
    G.tray(part, (x1, 0.4, D + 2.6), (CX - HH - 0.6, 0.4, D + 2.6), 0.9, 8)
    span(part, CX - HH - 0.62, CX - HH - 0.17, -0.25, 1.05, BASE, D + 3.1, "Livery2")       # o armário onde os cabos entram, ao pé da torre
    span(part, CX - HH - 0.632, CX - HH - 0.62, 0.39, 0.41, BASE + 0.1, D + 2.3, "Dark")
    for x in (-28.5, -25.0, -21.5):
        for s in (-1, 1):
            part.box((x, 0.4 + s * 0.5, D + 1.3), (0.10, 0.10, 2.6), "Metal")
        part.box((x, 0.4, D + 2.5), (0.12, 1.2, 0.10), "Metal")
    for x, y in ((-37.0, 33.0), (-37.0, -33.0), (47.5, 20.0), (47.5, -20.0), (14.0, 32.0), (14.0, -32.0)):
        G.flood_mast(part, x, y, 24.0, (0.0, 0.0, 32.0), 2, 4)
    from build_support import hydrant
    for x, y in ((-18.0, 27.0), (-18.0, -28.0), (36.0, 14.0), (36.0, -14.0)):
        hydrant(part, x, y)
    for x, y in ((-19.0, -13.0), (-20.0, 25.5)):      # canhões de espuma virados para os tanques
        solid_lathe(part, [(0.30, D), (0.30, D + 0.06), (0.11, D + 0.08), (0.11, D + 1.5), (0.18, D + 1.52), (0.18, D + 1.75), (0.0, D + 1.78)], "GlossRed", 22, (x, y))
        part.tube((x + 0.25, y, D + 1.65), (x - 1.3, y - (0.5 if y < 0 else 0.9), D + 2.15), 0.085, "GlossRed", 16, caps=True)
    put(part, 30.0, 29.0, D, 180, lambda: car.van(part))
    for x, y in ((24.5, 27.4), (24.5, 30.6), (33.4, 27.4), (33.4, 30.6)):
        truck.cone(part, x, y)
    for k in range(5):          # faixa de aviso em volta da mesa
        for s in (-1, 1):
            G.ground_paint(part, -8.4 + k * 3.6, -6.4 + k * 3.6, s * 9.6 - 0.10, s * 9.6 + 0.10)
    for x, y in P.LIGHTNING_MASTS:
        u, zp = -math.copysign(1, x), D + 9.0       # a escada, com os suportes, até uma plataforma de inspeção
        at = lambda z: P.LIGHTNING_BASE_RADIUS - (P.LIGHTNING_BASE_RADIUS - P.LIGHTNING_TOP_RADIUS) * (z - D - 0.8) / (P.LIGHTNING_HEIGHT - 0.8)  # noqa: E731
        xl = x + u * (P.LIGHTNING_BASE_RADIUS + 0.20)
        A.ladder(part, xl, y, D + 0.8, zp, (u, 0), cage=False)
        for k in range(5):
            z = D + 1.4 + k * 1.75
            part.box(((xl + x + u * (at(z) - 0.05)) / 2, y, z), (abs(xl - x) - at(z) + 0.09, 0.48, 0.05), "Metal")
        for t in (-1, 1):       # o piso, dos dois lados da escada
            a, b = sorted((x + u * 0.2, x + u * 1.9))
            c, d = sorted((y + t * 0.30, y + t * 1.35))
            span(part, a, b, c, d, zp - 0.08, zp, "Metal")
            part.beam((x + u * 0.6, y + t * 0.5, zp - 1.0), (x + u * 1.6, y + t * 1.1, zp - 0.10), 0.08, "Metal")
            rail(part, (x + u * 0.25, y + t * 1.32, zp), (x + u * 1.87, y + t * 1.32, zp))
        a, b = sorted((x + u * 1.35, x + u * 1.9))
        span(part, a, b, y - 0.30, y + 0.30, zp - 0.08, zp, "Metal")
        rail(part, (x + u * 1.87, y - 1.32, zp), (x + u * 1.87, y + 1.32, zp))
        part.box((x, y - math.copysign(1.03, y), D + 1.4), (0.5, 0.35, 1.0), "Metal")


def detail(part):
    tower(part)
    table(part)
    trench(part)
    propellants(part)
    yard(part)


def arm_detail(part, xs):
    """O braço: corrimãos, cabos, luminárias, as braçadeiras das mangueiras, o fole e o cilindro que o recolhe. Nada passa dos limites antigos."""
    L, hw, hh = P.ARM_LENGTH, P.ARM_WIDTH / 2, P.ARM_HEIGHT / 2
    for x in xs[1:-1]:
        for y in (-0.3, 0.0, 0.3):
            part.tube((x - 0.05, y, 0.25), (x + 0.05, y, 0.25), 0.125, "Metal", 14, caps=True, smooth=False)
        part.box((x, 0, 0.12), (0.06, 1.1, 0.05), "Metal")
    for s in (-1, 1):
        part.beam((xs[0], s * (hw - 0.22), 0.05), (xs[-1], s * (hw - 0.22), 0.05), 0.035, "Accent")
    part.box(((xs[0] + xs[-1]) / 2, 0, hh - 0.17), (xs[-1] - xs[0] - 1.0, 0.10, 0.05), "LightPanel")
    for k, y in enumerate((-0.5, -0.42, 0.42, 0.5)):
        part.tube((xs[0], y, -0.55), (xs[-1], y, -0.55), 0.028, ("Dark", "Accent", "Dark", "Livery")[k], 8)
    for k in range(4):
        g = 0.05 * (k % 2)
        span(part, L - 0.66 + k * 0.06, L - 0.61 + k * 0.06, -0.56 + g, 0.56 - g, -0.50 + g, 0.72 - g, "Dark")
    part.box((L - 0.2, 0, 0.1), (0.14, 1.26, 1.46), "Accent")


def check(pad, arm):
    for name, z in (("Arm_S2", P.ARM_S2_Z), ("Arm_Fairing", P.ARM_FAIRING_Z)):
        G.sweep_check(f"N2, {name}", pad, arm, (P.TOWER_FACE_X, 0.0, z), "Z", range(0, -71, -5), 1.0)
    bad = [line for part in (pad, arm) for line in encaixe.report(part) + encaixe.loose_ends(part)]
    if bad:
        raise SystemExit("Plataforma de nível 2:\n  " + "\n  ".join(bad))
