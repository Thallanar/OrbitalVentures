"""Nível 1 do depósito: o improviso caprichado. O caminhão descarrega querosene pela traseira, a motobomba sob o toldo o empurra para três tanques em
armação de contêiner, e o oxigênio fica à parte, num vaso criogênico com o vaporizador ao lado."""

import math

from mathutils import Matrix, Vector

import container_props as CT
import depot_params as P
import depot_props as DP
import launchpad_n1 as L1
import pad_props as G
import payload_props as Y
import props as R
import skid_props as H
import teststand_n1 as T1
import teststand_props as S
from lab_props import solid_lathe

D, TAU = P.D, 2 * math.pi
span, put = G.span, G.put
TANKS = ((-12.0, "Body", 1), (-3.5, "Body", 1), (5.0, "Livery2", 1))
YT, PUMP, SPLIT = 5.7, (10.2, -2.6), (7.4, 1.55)


def splitter(part):
    """O divisor da descarga: um coletor no chão, com uma entrada e três saídas, cada uma com o seu registro. Devolve (entrada, [saídas])."""
    x, y = SPLIT
    z = D + 0.30
    for dy in (-0.55, 0.55):
        part.box((x, y + dy, D + 0.012), (0.30, 0.16, 0.024), "Metal")
        part.box((x, y + dy, D + 0.13), (0.07, 0.07, 0.24), "Metal")
    part.tube((x, y - 0.72, z), (x, y + 0.72, z), 0.085, "Metal", 28, caps=True)
    for s in (-1, 1):
        part.tube((x, y + s * 0.70, z), (x, y + s * 0.735, z), 0.115, "Metal", 28, caps=True, smooth=False)
    part.tube((x, y, z), (x + 0.34, y, z), 0.055, "Metal", 24, caps=True)
    G.joint(part, Vector((x + 0.30, y, z)), Vector((1, 0, 0)), 0.055)
    outs = []
    for k in (-1, 0, 1):
        yy = y + 0.44 * k
        part.tube((x, yy, z), (x - 0.42, yy, z), 0.050, "Metal", 24, caps=True)
        G.line_valve(part, Vector((x - 0.26, yy, z)), (-1, 0, 0), 0.050)
        outs.append((Vector((x - 0.42, yy, z)), Vector((-1, 0, 0))))
    return (Vector((x + 0.34, y, z)), Vector((1, 0, 0))), outs


def fuel(part):
    """O caminho do querosene: caminhão, motobomba, divisor e tanques."""
    ports = []
    for x, slot, way in TANKS:
        for dx in (-2.62, 2.62):                # os dormentes de concreto, sob os cantos
            part.box((x + dx, YT, D + 0.06), (0.42, 2.7, 0.12), "Concrete")
        ports.append(DP.iso_tank(part, x, YT, D + 0.12, slot, way))
    px, py = PUMP
    ins, out = H.pump(part, px, py, "Livery", (0.0, 1.0), 1, 0.05, 0.055)
    tx, ty = P.docks(1)[0][1:]
    H.hose(part, ((tx - 0.12, ty + 0.5, D + 1.2), (-1, 0, 0)), ins[0], 0.055,
           [(tx - 2.1, ty + 1.05), (tx - 2.2, ty + 2.5), (tx - 0.8, ty + 3.5), (-9.0, -4.75), (-1.0, -4.95), (5.2, -3.7)], splice=6.0)
    entry, outs = splitter(part)
    H.hose(part, out, entry, 0.055)
    (a, da), (b, db), (c, dc) = ports
    H.hose(part, outs[2], (c, dc), 0.045, [(5.5, 2.15), (4.7, 2.75), (5.6, 3.35), (8.1, 3.1), (9.6, 3.9)])
    H.hose(part, outs[1], (b, db), 0.045, [(5.2, 1.56), (2.6, 1.75), (1.05, 2.5), (0.85, 3.7)], splice=6.0)
    H.hose(part, outs[0], (a, da), 0.045, [(5.0, 1.0), (0.0, 0.85), (-5.4, 1.3), (-7.3, 2.3), (-7.6, 3.7)], splice=6.0)
    T1.canopy(part, (6.9, 10.2, 13.5), py, 2.2, D + 2.7, D + 3.5, (1.0, 0.75))


def oxygen(part):
    ports = DP.cryo_vessel(part, 14.9, 5.6)
    for p, d in ports:                          # as duas bocas ficam tampadas: a de encher e a de tirar
        part.tube(p, p + d * 0.05, 0.062, "Accent", 24, caps=True, smooth=False)
        part.tube(p + d * 0.05, p + d * 0.075, 0.022, "Accent", 14, caps=True)


def office(part):
    for s in (-1, 1):
        part.box((-12.5 + s * 2.9, 12.8, D + 0.075), (0.42, 2.6, 0.15), "Concrete")
    put(part, -12.5, 12.8, D + 0.15, 0, lambda: CT.office(part, "Livery"))
    L1.generator(part, -19.4, 13.6)
    # o cabo do gerador: sai do painel dele, corre pelo chão e entra no eletroduto do quadro do contêiner
    face = 13.6 - 0.79
    R.rounded(part, -18.2, face - 0.03, 0.10, 0.05, 0.01, D + 0.52, D + 0.74, "Dark", bevel=0.01)
    ex, ey = -12.5 + 0.42 - 0.12, 12.8 - CT.LY / 2 - 0.05
    S.cable(part, [(-18.2, face - 0.05, D + 0.56), (-18.2, face - 0.13, D + 0.42), (-18.15, face - 0.30, D + 0.10), (-17.6, 11.9, D + 0.02), (-15.8, 11.1, D + 0.02), (-13.6, 10.95, D + 0.02),
                   (ex - 0.45, 11.05, D + 0.02), (ex - 0.04, ey - 0.16, D + 0.03), (ex + 0.012, ey, D + 0.10), (ex + 0.012, ey, D + 0.20)], 0.018)


def earthing(part):
    """O cabo de aterramento: uma garra no para-choque do caminhão e a haste cravada no piso."""
    tx, ty = P.docks(1)[0][1:]
    gx, gy = tx + 1.2, ty - 3.0
    solid_lathe(part, [(0.13, D), (0.13, D + 0.05), (0.0, D + 0.05)], "Concrete", 24, (gx, gy))
    part.tube((gx, gy, D + 0.03), (gx, gy, D + 0.40), 0.010, "Nozzle", 10, caps=True)
    part.box((gx, gy, D + 0.34), (0.05, 0.04, 0.04), "Nozzle")
    clip = Vector((tx + 0.36, ty - 1.15, D + 0.56))
    part.box(clip + Vector((0, -0.05, 0)), (0.05, 0.12, 0.035), "GlossRed")
    S.cable(part, [clip + Vector((0, -0.10, 0)), clip + Vector((0.02, -0.22, -0.10)), (tx + 0.5, ty - 1.7, D + 0.05), (tx + 0.7, ty - 2.3, D + 0.01), (gx - 0.15, gy + 0.12, D + 0.06), (gx - 0.05, gy + 0.01, D + 0.33), (gx, gy, D + 0.345)], 0.009, "Accent")


def build(part):
    fuel(part)
    oxygen(part)
    office(part)
    earthing(part)
    L1.gas_basket(part, -4.6, 13.0, "Livery2")
    L1.gas_basket(part, 0.4, 13.0, "Body")
    for k in range(6):
        L1.jersey(part, -14.0 + k * 3.02, -14.0, 0)
    DP.drum_pallet(part, 5.2, 13.2, 4, ("GlossBlue",) * 4)
    DP.drum_pallet(part, 7.1, 13.0, -3, ("GlossBlue", "GlossBlue", "GlossRed", "GlossRed"))
    put(part, 9.9, 12.2, D, 170, lambda: Y.forklift(part))
    DP.cart_extinguisher(part, -5.2, -3.3, -70)
    DP.cart_extinguisher(part, 14.7, -4.6, -110)
    light_masts(part)


def light_masts(part):
    """Os postes de projetores do nível 1, que ficam nos outros níveis, com o captor do para-raios no alto."""
    for x, y, top in P.masts(1):
        G.flood_mast(part, x, y, top - 2.3, target=(0.0, 0.0, 1.0), rows=2, cols=3)
        zp = D + top - 2.3
        solid_lathe(part, [(0.155, zp - 0.05), (0.155, zp + 0.03), (0.04, zp + 0.06), (0.0, zp + 0.06)], "Metal", 20, (x, y))
        part.tube((x, y, zp), (x, y, top - 0.02), 0.022, "Metal", 10, caps=True)
        part.lathe([(0.030, top - 0.12), (0.0, top)], "Nozzle", 12, offset=(x, y))
