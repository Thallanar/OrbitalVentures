"""Nível 2 da plataforma de lançamento, a industrial, do Kestrel 9: os detalhes que a estrutura de build_launchpad.py recebe. Nada aqui muda as medidas,
os sockets nem os limites da plataforma original, que o jogo já usa."""

import math

from mathutils import Matrix, Vector

import antenna_props as A
import build_depot as DP
import build_teststand as T
import car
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
    for s in (-1, 1):           # a tela do lado de trás
        for k in range(9):
            part.tube((CX - h + k * 2 * h / 8, s * h, BASE), (CX - h + k * 2 * h / 8, s * h, z1), 0.012, "Metal", 5)
    zc = LEVELS[4] + 0.25
    R.rounded(part, CX, 0, h - 0.22, h - 0.25, 0.06, zc, zc + 2.5, "Livery", bevel=0.05)
    for s in (-1, 1):
        span(part, CX + s * (h - 0.21) - 0.01, CX + s * (h - 0.21) + 0.01, -0.5, 0.5, zc + 1.0, zc + 2.1, "Glass")
        part.tube((CX, s * 0.15, zc + 2.5), (CX, s * 0.15, z1 - 0.1), 0.018, "Dark", 6)
    span(part, CX - h + 0.10, CX - h + 0.28, -0.6, 0.6, LEVELS[8], LEVELS[8] + 2.6, "Dark")
    R.rounded(part, CX, 0, 0.9, 0.8, 0.08, z1 + 0.3, z1 + 1.5, "Body", bevel=0.05)
    part.transformed(Matrix.Translation((CX - 0.3, -0.7, z1 + 1.9)) @ Matrix.Rotation(math.radians(-90), 4, "X"), lambda: solid_lathe(part, [(0.5, 0.0), (0.5, 0.2), (0.0, 0.2)], "Metal", 28))


def tower(part):
    elevator(part)
    top = P.TOWER_TOP_Z
    e = INSET - 0.05
    for k, z in enumerate(LEVELS[1:], 1):
        zf = (min(z, top - P.TOWER_BEAM / 2) if k == P.TOWER_LEVELS else z) + P.TOWER_BEAM / 2 + 0.05
        if k % 2:               # os níveis ímpares não tinham piso: entra uma passarela em volta do poço
            for s in (-1, 1):
                span(part, CX - INSET, CX + INSET, s * 1.35, s * INSET, zf - 0.05, zf + 0.03, "Metal")
                span(part, CX + s * 1.35, CX + s * INSET, -1.35, 1.35, zf - 0.05, zf + 0.03, "Metal")
        if k < P.TOWER_LEVELS:
            zr = zf + 0.04
            rail(part, (CX - e, -e, zr), (CX - e, e, zr))
            rail(part, (CX - e, -e, zr), (CX + e, -e, zr))
            rail(part, (CX - e, e, zr), (CX - 3.3 + 0.2, e, zr))
            rail(part, (CX + 2.0, e, zr), (CX + e, e, zr))
            if abs(zr - P.ARM_S2_Z) > 3.6 and abs(zr - P.ARM_FAIRING_Z) > 3.6:      # os braços giram rente à face leste
                rail(part, (CX + e, -e, zr), (CX + e, e, zr))
            else:
                rail(part, (CX + e, 1.5, zr), (CX + e, e, zr))
            for s in (-1, 1):   # luminária e quadro elétrico de cada piso
                part.box((CX + s * 2.4, 0, z - P.TOWER_BEAM / 2 - 0.05), (0.16, 1.5, 0.08), "LightPanel")
            side = 1 if k % 3 else -1
            R.rounded(part, CX - 2.7, side * 2.6, 0.5, 0.26, 0.04, zf + 0.03, zf + 1.75, ("Body", "Livery2", "Livery")[k % 3], bevel=0.02)
            part.box((CX - 2.7, side * 2.6 - side * 0.265, zf + 1.3), (0.6, 0.012, 0.25), "Dark")
            part.box((CX - 2.5, side * 2.6 - side * 0.27, zf + 0.8), (0.04, 0.02, 0.14), "Metal")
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
    # a escada em zigue-zague, do lado sul, com um patamar por nível
    step = LEVELS[1] - LEVELS[0]
    T.stairs(part, CX, HH + 1.7, BASE, LEVELS[-1], step, w=2.4, run=5.0)
    for k, z in enumerate(LEVELS[1:], 1):
        s = 1 if (k - 1) % 2 == 0 else -1
        x = CX + s * 3.1
        span(part, x - 0.6, x + 0.6, INSET - 0.2, HH + 0.6, z - 0.12, z, "Metal")
    for x in (CX - 4.3, CX + 4.3):
        span(part, x - 0.5, x + 0.5, HH + 0.1, HH + 3.2, D, BASE, "Concrete")
    # leitos de cabos na face oeste e as braçadeiras das linhas de propelente
    for y in (-2.4, 2.4):
        G.tray(part, (CX - HH - 0.25, y, BASE), (CX - HH - 0.25, y, top - 4.0), 0.6, 6)
        for z in LEVELS[1:-1]:
            part.box((CX - HH - 0.08, y, z), (0.35, 0.8, 0.10), "Metal")
    for y, zt in ((2.6, P.ARM_FAIRING_Z - 1.4), (-2.6, P.ARM_S2_Z - 1.4)):
        x = P.TOWER_FACE_X - 0.5
        z = D + 3.0
        while z < zt - 0.5:
            part.tube((x, y, z - 0.09), (x, y, z + 0.09), P.PIPE_RADIUS * 1.35, "Metal", 18, caps=True, smooth=False)
            z += 5.94
        pipe(part, [(x, y, zt), (x - 0.3, y, zt + 0.4), (x - 0.3, math.copysign(0.55, y), zt + 0.4)], 0.17, "Metal", flanges=False)
        G.valve(part, x - 0.3, math.copysign(1.4, y), zt + 0.5, 0.7, 0.09)
    # o teto: guarda-corpo, guincho, ar-condicionado e projetores
    z = top + 0.3
    for a, b in (((-1, -1), (1, -1)), ((-1, 1), (1, 1)), ((-1, -1), (-1, 1)), ((1, -1), (1, 1))):
        rail(part, (CX + a[0] * 3.9, a[1] * 3.9, z), (CX + b[0] * 3.9, b[1] * 3.9, z))
    part.tube((CX + 2.9, -2.9, z), (CX + 2.9, -2.9, z + 3.4), 0.16, "Accent", 18, caps=True)
    part.beam((CX + 2.6, -2.75, z + 3.3), (CX + 6.3, -4.4, z + 3.6), 0.22, "Accent", height=0.30)
    part.beam((CX + 2.9, -2.9, z + 1.6), (CX + 4.6, -3.65, z + 3.35), 0.12, "Accent")
    part.tube((CX + 6.1, -4.3, z + 3.45), (CX + 6.1, -4.3, z + 1.9), 0.018, "Dark", 6)
    put(part, CX + 6.1, -4.3, z + 1.5, 0, lambda: R.rounded(part, 0, 0, 0.14, 0.10, 0.04, 0.0, 0.42, "Accent", bevel=0.03))
    R.rounded(part, CX - 2.6, 2.4, 0.8, 0.9, 0.06, z, z + 1.2, "Livery2", bevel=0.04)
    solid_lathe(part, [(0.55, z + 1.2), (0.55, z + 1.28), (0.0, z + 1.28)], "Dark", 28, (CX - 2.6, 2.4))
    for y in (-2.6, -1.3, 1.3):
        G.projector(part, Matrix.Translation((CX + 4.15, y, z + 0.55)) @ Matrix.Rotation(math.radians(38), 4, "Y"))
    for k in (3, 6):            # projetores no meio da torre, que lavam o foguete de luz
        for s in (-1, 1):
            G.projector(part, Matrix.Translation((P.TOWER_FACE_X + 0.25, s * 3.6, LEVELS[k] + 1.4)) @ Matrix.Rotation(math.radians(-s * 18), 4, "Z"))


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
    e = h - 0.15
    rail(part, (e, -e, z), (e, -0.9, z))
    rail(part, (e, 0.9, z), (e, e, z))
    for s in (-1, 1):
        rail(part, (-e, s * e, z), (e, s * e, z))
    for k in range(7):          # a escada da face leste, que passa por cima da vala apoiada na viga
        part.box((h + 0.2 + k * 0.28, 6.6, z - 0.16 - k * 0.25), (0.30, 1.2, 0.04), "Metal")
    for q in (-1, 1):
        part.beam((h, 6.6 + q * 0.63, z - 0.1), (h + 2.05, 6.6 + q * 0.63, D), 0.06, "Body", height=0.26)
        part.beam((h, 6.6 + q * 0.63, z + 0.95), (h + 2.05, 6.6 + q * 0.63, D + 1.05), 0.05, "Accent")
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
        G.tray(part, (-4.6, s * 3.6, z + 0.12), (-h - 2.0, s * 3.6, z + 0.12), 0.5, 5)
        part.box((-h - 1.2, s * 3.6, (D + z) / 2), (0.12, 0.6, z - D), "Metal")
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
    pipe(part, [(P.PIT_WEST_X - 0.55, -hw - 2.4, D + 0.35), (P.PIT_WEST_X - 0.55, hw + 1.4, D + 0.35)], 0.24, "Livery")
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
        a, b = TAU * k / 8, TAU * (k + 1) / 8
        p, q = ((x + (r + 0.35) * math.cos(t), y + (r + 0.35) * math.sin(t)) for t in (a, b))
        for u, v in ((p, q), (q, p)):
            part.tube((*u, D + 0.6), (*v, zc - 1.4), 0.03, "Metal", 8)
    G.sphere_stairs(part, x, y, zc, r, 0.7)
    zt = zc + r
    solid_lathe(part, [(1.3, zt + 0.02), (1.3, zt + 0.08), (0.0, zt + 0.08)], "Metal", 28, (x, y))
    ring = [(x + 1.26 * math.cos(TAU * k / 28), y + 1.26 * math.sin(TAU * k / 28)) for k in range(25)]
    for dz in (0.6, 1.1):
        part.sweep([(u, v, zt + 0.08 + dz) for u, v in ring], [0.022] * len(ring), "Accent", sides=6)
    for u, v in ring[::4]:
        part.tube((u, v, zt + 0.08), (u, v, zt + 1.18), 0.02, "Accent", 6)
    for k in range(3):
        G.valve(part, x + 0.55 * math.cos(2.1 * k), y + 0.55 * math.sin(2.1 * k), zt + 0.08, 0.8, 0.07)
    for xa, xb, ya, yb in ((x - 7.2, x + 7.2, y - 7.2, y - 7.0), (x - 7.2, x + 7.2, y + 7.0, y + 7.2), (x - 7.2, x - 7.0, y - 7.2, y + 7.2), (x + 7.0, x + 7.2, y - 7.2, y - 0.6), (x + 7.0, x + 7.2, y + 0.6, y + 7.2)):
        span(part, xa, xb, ya, yb, D, D + 0.8, "Concrete")
    pipe(part, [(x, y, zc - r), (x, y, P.PIPE_Z)], 0.24, "Metal", flanges=False)
    G.valve(part, x + 2.5, y, P.PIPE_Z + 0.2, 0.9, 0.12)
    for k in range(6):          # vaporizador
        span(part, x + 4.6, x + 6.2, y - 6.2 + k * 0.32, y - 6.16 + k * 0.32, D + 0.3, D + 2.6, "Metal")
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
        pipe(part, [(ax + 5.2, ty, P.RP1_CENTER_Z - P.RP1_RADIUS + 0.1), (ax + 5.2, ty, P.PIPE_Z), (ax + 6.9, ty, P.PIPE_Z), (ax + 6.9, (ay + by) / 2, P.PIPE_Z)], 0.16, "Metal", flanges=False)
        G.valve(part, ax + 6.2, ty, P.PIPE_Z + 0.12, 0.7, 0.09)
    ym = (ay + by) / 2
    span(part, ax - 5.0, ax + 4.4, ym - 0.9, ym + 0.9, top - 0.15, top - 0.08, "Metal")
    for s in (-1, 1):
        rail(part, (ax - 5.0, ym + s * 0.88, top - 0.08), (ax + 4.4, ym + s * 0.88, top - 0.08))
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
    for y in (-5.4, 1.4, 3.6):
        R.rounded(part, x1 + 0.50, y, 0.42, 0.75, 0.05, D + 1.2, D + 2.9, "Livery2", bevel=0.03)
        part.transformed(Matrix.Translation((x1 + 0.925, y, D + 2.05)) @ Matrix.Rotation(math.radians(90), 4, "Y"), lambda: solid_lathe(part, [(0.5, 0.0), (0.5, 0.04), (0.08, 0.03), (0.0, 0.03)], "Dark", 28))
    G.tray(part, (x1, 0.4, D + 2.6), (CX - HH - 0.6, 0.4, D + 2.6), 0.9, 8)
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
        A.ladder(part, x - math.copysign(P.LIGHTNING_BASE_RADIUS + 0.12, x), y, D + 0.8, D + 9.0, (-math.copysign(1, x), 0), cage=False)
        part.box((x, y - math.copysign(1.1, y), D + 1.4), (0.5, 0.35, 1.0), "Metal")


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
    part.box(((xs[0] + xs[-1]) / 2, 0, hh - 0.22), (xs[-1] - xs[0] - 1.0, 0.10, 0.05), "LightPanel")
    for k, y in enumerate((-0.5, -0.42, 0.42, 0.5)):
        part.tube((xs[0], y, -0.55), (xs[-1], y, -0.55), 0.028, ("Dark", "Accent", "Dark", "Livery")[k], 8)
    for k in range(4):
        g = 0.05 * (k % 2)
        span(part, L - 0.66 + k * 0.06, L - 0.61 + k * 0.06, -0.56 + g, 0.56 - g, -0.50 + g, 0.72 - g, "Dark")
    part.box((L - 0.2, 0, 0.1), (0.14, 1.26, 1.46), "Accent")


def check(pad, arm):
    for name, z in (("Arm_S2", P.ARM_S2_Z), ("Arm_Fairing", P.ARM_FAIRING_Z)):
        G.sweep_check(f"N2, {name}", pad, arm, (P.TOWER_FACE_X, 0.0, z), "Z", range(0, -71, -5), 1.0)
