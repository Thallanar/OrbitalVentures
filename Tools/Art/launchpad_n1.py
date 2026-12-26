"""Nível 1 da plataforma de lançamento: a improvisada, para lançadores de uns 20 m. Uma mesa de aço sobre um rasgo raso no pátio, o mastro que
ergue o foguete e deita antes do voo, e tudo o mais sobre rodas: a carreta de oxigênio, os tanques em contêiner, o gerador, as torres de luz."""

import math
from types import SimpleNamespace

from mathutils import Matrix, Vector

import antenna_props as A
import artlib
import build_depot as DP
import container_props as CT
import build_factory as FB
import build_hangar as B
import kestrel9_params as K
import launchpad_levels_params as L
import pad_props as G
import payload_props as Y
import props as R
import skid_props as H
import truck
from build_support import lattice, wire
from lab_props import solid_lathe

P, D, TAU = L.N1, L.D, 2 * math.pi
span, put = G.span, G.put


SPLIT = (-11.4, -5.7, D + 0.26)     # o divisor da água, no chão


def pit(part):
    x0, x1, y0, y1 = P.foot
    h = P.pit_half
    G.deck(part, P.foot, [(x0, x1, y0, -h), (x0, x1, h, y1), (x0, P.pit_x, -h, h), (P.trench_end, x1, -h, h)], P.skirt, "plataforma1", 4.0)
    n = 14
    arc = [(P.pit_x + P.pit_r * (1 - math.cos(a)), D - P.pit_r * math.sin(a)) for a in (math.pi / 2 * k / n for k in range(n + 1))]
    xc = P.pit_x + P.pit_r
    G.chute(part, arc + [(xc + (P.trench_end - xc) * k / 6, P.floor + (D - P.floor) * k / 6) for k in range(1, 7)], h, n, soot=9.5)
    G.kerb(part, 3.2, P.trench_end - 1.0, h, 0.25)
    for s in (-1, 1):           # barras de reforço do rasgo, soldadas na beira
        span(part, P.pit_x, 3.2, s * h, s * (h + 0.16), D, D + 0.05, "Metal")


def table(part, grip=0.0):
    """Mesa de perfis de aço aparafusados: quatro pés, o tampo com o furo, as garras e o anel de água feito de tubo de obra. `grip`: quanto
    afastar as garras, para um casco mais largo."""
    h, zt, r = P.table_half, P.table_top, P.hole
    n = 48
    for z, up in ((zt, 1), (zt - 0.05, -1)):
        for j in range(n):
            q = []
            for a, outer in ((TAU * j / n, 0), (TAU * j / n, 1), (TAU * (j + 1) / n, 1), (TAU * (j + 1) / n, 0)):
                c, s = math.cos(a), math.sin(a)
                k = h / max(abs(c), abs(s)) if outer else r
                q.append((k * c, k * s, z))
            part.quad(q, "Metal", normal=(0, 0, up))
    part.lathe([(r, zt), (r, zt - 0.30)], "Dark", n)
    part.lathe([(r + 0.02, zt - 0.30), (r + 0.02, zt)], "Metal", n)
    for s in (-1, 1):           # perfis I do quadro e as travessas
        for c in (h - 0.10, 1.05):
            for ax in (0, 1):
                a, b = ((-h, s * c, zt - 0.18), (h, s * c, zt - 0.18)) if ax == 0 else ((s * c, -h, zt - 0.18), (s * c, h, zt - 0.18))
                part.beam(a, b, 0.02, "Accent", height=0.24)
                for dz in (0.11, -0.12):
                    part.beam(Vector(a) + Vector((0, 0, dz)), Vector(b) + Vector((0, 0, dz)), 0.16, "Accent", height=0.02)
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * (h - 0.25), sy * (h - 0.22)
            part.box((x, y, (D + zt - 0.3) / 2), (0.26, 0.26, zt - 0.3 - D), "Accent")
            part.box((x, y, D + 0.02), (0.55, 0.50, 0.04), "Metal")
            for dx in (-0.2, 0.2):
                for dy in (-0.18, 0.18):
                    part.tube((x + dx, y + dy, D + 0.04), (x + dx, y + dy, D + 0.10), 0.022, "Dark", 6, caps=True, smooth=False)
    for k in range(40):         # parafusos do tampo
        a = TAU * k / 40
        part.tube((1.35 * math.cos(a), 1.35 * math.sin(a), zt), (1.35 * math.cos(a), 1.35 * math.sin(a), zt + 0.025), 0.018, "Dark", 6, caps=True, smooth=False)
    for deg in (45, 135, 225, 315):     # garras: a mandíbula sob a saia do foguete e o cilindro que a solta
        def clamp():
            span(part, 0.50, 1.15, -0.10, 0.10, zt, P.rest, "Dark")
            span(part, 0.70, 0.95, -0.09, 0.09, P.rest, P.rest + 0.42, "Accent")
            part.tube((1.42, 0, zt + 0.10), (0.95, 0, P.rest + 0.30), 0.045, "Metal", 14, caps=True)
            part.tube((1.62, 0, zt + 0.06), (1.28, 0, zt + 0.22), 0.075, "Livery", 16, caps=True)
            part.box((1.62, 0, zt + 0.05), (0.16, 0.22, 0.10), "Metal")
        put(part, grip * math.cos(math.radians(deg)), grip * math.sin(math.radians(deg)), 0, deg, clamp)
    part.lathe([(1.12 + 0.05 * math.cos(TAU * k / 12), zt - 0.40 + 0.05 * math.sin(TAU * k / 12)) for k in range(13)], "Livery", 48)
    for k in range(12):
        a = TAU * k / 12 + 0.13
        part.tube((1.12 * math.cos(a), 1.12 * math.sin(a), zt - 0.40), (0.90 * math.cos(a), 0.90 * math.sin(a), zt - 0.52), 0.022, "Metal", 8, caps=True)
    truck.hose(part, [(1.12, -0.2, zt - 0.40), (1.9, -0.9, zt - 0.45), (2.9, -2.6, D + 0.1), (2.0, -5.6, D + 0.1), (-5.0, -6.6, D + 0.1), (-9.4, -5.9, D + 0.1), (-10.7, -5.7, D + 0.24), (-11.12, -5.7, D + 0.26)], 0.06)
    for k in range(4):          # escadinha do lado leste
        part.box((h + 0.12 + k * 0.26, 1.0, zt - 0.06 - k * 0.22), (0.26, 0.8, 0.035), "Metal")
    for s in (-1, 1):
        part.beam((h, 1.0 + s * 0.4, zt - 0.05), (h + 1.05, 1.0 + s * 0.4, D), 0.04, "Accent", height=0.16)


def hinge(part):
    """Os mancais do mastro, os macacos hidráulicos e o berço onde ele deita."""
    hx, _, hz = P.hinge
    for s in (-1, 1):
        y = s * (P.mast_w / 2 + 0.22)
        part.box((hx, y, D + 0.10), (1.5, 0.34, 0.20), "Concrete")
        part.quad([(hx - 0.55, y + 0.06, D + 0.2), (hx + 0.55, y + 0.06, D + 0.2), (hx + 0.16, y + 0.06, hz + 0.18), (hx - 0.16, y + 0.06, hz + 0.18)], "Accent", normal=(0, 1, 0))
        part.quad([(hx - 0.55, y - 0.06, D + 0.2), (hx + 0.55, y - 0.06, D + 0.2), (hx + 0.16, y - 0.06, hz + 0.18), (hx - 0.16, y - 0.06, hz + 0.18)], "Accent", normal=(0, -1, 0))
        for a, b, nn in (((-0.55, 0.2), (-0.16, 0), (-1, 0, 0.3)), ((0.55, 0.2), (0.16, 0), (1, 0, 0.3))):
            part.quad([(hx + a[0], y - 0.06, D + 0.2), (hx + a[0], y + 0.06, D + 0.2), (hx + b[0], y + 0.06, hz + 0.18), (hx + b[0], y - 0.06, hz + 0.18)], "Accent", normal=nn)
        part.tube((hx, y - 0.10, hz), (hx, y + 0.10, hz), 0.13, "Metal", 24, caps=True)
        part.tube((hx, y + s * 0.10, hz), (hx, y + s * 0.42, hz), 0.20, "Livery", 28, caps=True)      # atuador rotativo
        for k in range(8):
            a = TAU * k / 8
            part.tube((hx + 0.15 * math.cos(a), y + s * 0.42, hz + 0.15 * math.sin(a)), (hx + 0.15 * math.cos(a), y + s * 0.45, hz + 0.15 * math.sin(a)), 0.018, "Dark", 6, caps=True)
        truck.hose(part, [(hx - 0.05, y + s * 0.36, hz - 0.2), (hx - 0.5, y + s * 0.5, D + 0.4), (hx - 1.3, y + s * 0.9, D + 0.08), (-5.4, s * 2.9 if s < 0 else 2.6, D + 0.3)], 0.025)
    # central hidráulica
    for yy, slot in ((-3.0, "Livery"), (2.7, "Livery2")):
        put(part, -6.0, yy, D, 0, lambda sl=slot: (R.rounded(part, 0, 0, 0.75, 0.45, 0.05, 0.10, 0.95, sl, bevel=0.03), span(part, -0.8, 0.8, -0.5, 0.5, 0.0, 0.10, "Dark"),
                                                     solid_lathe(part, [(0.16, 0.95), (0.16, 1.35), (0.12, 1.40), (0.0, 1.40)], "Metal", 20, (-0.35, 0)),
                                                     [part.box((0.76, -0.25 + 0.1 * k, 0.6), (0.02, 0.05, 0.4), "Dark") for k in range(6)]))
    x = P.cradle_x              # cavalete com o apoio de borracha
    for s in (-1, 1):
        part.beam((x - 0.7, s * 0.75, D), (x, s * 0.60, hz - 0.12), 0.10, "Accent")
        part.beam((x + 0.7, s * 0.75, D), (x, s * 0.60, hz - 0.12), 0.10, "Accent")
        part.beam((x - 0.42, s * 0.69, D + 0.42), (x + 0.42, s * 0.69, D + 0.42), 0.07, "Accent")
    part.box((x, 0, hz - 0.10), (0.22, 1.5, 0.12), "Accent")
    part.box((x, 0, hz - 0.025), (0.26, 1.4, 0.05), "Dark")


HOSES = ((-0.42, 0.055, 12.2, "Body"), (-0.22, 0.045, 12.0, "Livery"), (0.0, 0.03, 16.6, "Metal"), (0.40, 0.11, 17.2, "Livery2"))     # y, raio, altura e cor


def mast(part, hoses=HOSES):
    """O mastro: pivô na dobradiça, em pé com rotação zero, o foguete em +X. As garras são meias-luas abertas para +X, e saem de ré quando ele
    deita para −X."""
    x0, x1 = P.mast_x
    w, H = P.mast_w, P.mast_h
    xc, wx = (x0 + x1) / 2, x1 - x0
    rx = -P.hinge[0]            # o eixo do foguete, visto do pivô
    part.tube((0, -w / 2 - 0.11, 0), (0, w / 2 + 0.11, 0), 0.10, "Metal", 22, caps=True)
    for s in (-1, 1):
        part.beam((0, s * (w / 2 - 0.05), 0), (x0 + 0.05, s * (w / 2 - 0.05), 1.3), 0.12, "Accent", height=0.2, up=(1, 0, 0))
        part.beam((0, s * (w / 2 - 0.05), 0), (x1 - 0.1, s * (w / 2 - 0.05), 0.16), 0.12, "Accent", height=0.18)
    n = 14
    zs = [0.16 + (H - 0.16) * k / n for k in range(n + 1)]
    corner = ((x0, -w / 2), (x1, -w / 2), (x1, w / 2), (x0, w / 2))
    for x, y in corner:
        part.beam((x, y, 0.1), (x, y, H), 0.11, "Body")
    for k, z in enumerate(zs):
        for i in range(4):
            a, b = corner[i], corner[(i + 1) % 4]
            part.beam((*a, z), (*b, z), 0.07, "Body")
            if k < n:
                p, q = (a, b) if k % 2 else (b, a)
                part.beam((*p, z), (*q, zs[k + 1]), 0.055, "Body")
        for x, y in corner:     # chapas dos nós
            part.box((x, y + (0.058 if y > 0 else -0.058), z), (0.24, 0.012, 0.22), "Accent")
    A.ladder(part, x0 - 0.02, 0.28, 0.6, H - 1.0, (-1, 0), cage=False)
    for y in (0.06, 0.50):                      # os pés da escada
        part.tube((x0 - 0.02, y, 0.575), (x0 - 0.02, y, 0.625), 0.030, "Dark", 14, caps=True)
    for zj in P.jaws:
        rr = P.clear + 0.05
        arc = [math.radians(a) for a in range(92, 269, 8)]
        for z in (-0.16, 0.16):
            part.sweep([(rx + (rr + 0.10) * math.cos(a), (rr + 0.10) * math.sin(a), zj + z) for a in arc], [0.06] * len(arc), "Accent", sides=16)
            for a, way in ((arc[0], -1), (arc[-1], 1)):         # a ponteira de borracha em cada ponta: antes, o tubo aparecia oco
                e, u = Vector((rx + (rr + 0.10) * math.cos(a), (rr + 0.10) * math.sin(a), zj + z)), Vector((-math.sin(a), math.cos(a), 0)) * way
                part.tube(e - u * 0.030, e + u * 0.012, 0.066, "Dark", 20, caps=True, smooth=False)
        for a in (95, 135, 180, 225, 265):      # sapatas de borracha
            t = math.radians(a)
            part.box((rx + (rr + 0.015) * math.cos(t), (rr + 0.015) * math.sin(t), zj), (0.05, 0.22, 0.40), "Dark", rotation_z=t)
        for s in (-1, 1):                       # os braços, da coluna do canto ao anel, por fora das mangueiras: antes, saíam do ar, ao lado dela
            for up in (-1, 1):
                part.beam((x1, s * w / 2, zj + up * 0.4), (rx - (rr + 0.1) * 0.8, s * (rr + 0.1) * 0.6, zj + up * 0.15), 0.07, "Accent")
                part.box((x1, s * w / 2, zj + up * 0.4), (0.16, 0.16, 0.18), "Accent")
        part.box((xc, 0, zj - 0.5), (wx, w, 0.04), "Metal")
        for y in (-0.11, 0.15):                 # os pistões que abrem a garra, entre as mangueiras e longe das barras da frente do mastro
            bars = list(zs) + [zs[k] + (zs[k + 1] - zs[k]) * (0.5 + y / w * (1 if k % 2 == 0 else -1)) for k in range(n)]
            z = max((zj + d for d in (0.0, -0.05, 0.05, -0.10, 0.10)), key=lambda q: min(min(abs(q - b) for b in bars), 0.09))
            back = rx - math.sqrt((rr + 0.10) ** 2 - y * y)
            part.tube((x1 - 0.52, y, z), (x1 - 0.09, y, z), 0.050, "Metal", 20, caps=True)
            part.tube((x1 - 0.10, y, z), (back, y, z), 0.026, "GlossSilver", 16, caps=True)
            part.box((x1 - 0.48, y, (zj - 0.48 + z + 0.06) / 2), (0.10, 0.12, z + 0.06 - zj + 0.48), "Metal")       # o suporte, no piso
            part.box((back, y, zj), (0.045, 0.080, 0.36), "Metal")                                               # o olhal, nos dois anéis
    # umbilicais: sobem pelo mastro e fazem a barriga até o casco
    part.box((x1 + 0.05, 0, 0.24), (0.24, 1.16, 0.17), "Metal")      # a caixa de onde as mangueiras saem, no pé do mastro
    for k, (y, r, zu, slot) in enumerate(hoses):
        part.tube((x1 + 0.09, y, 0.3), (x1 + 0.09, y, zu), r, slot, 14)
        for j in range(int(zu / 1.3)):
            part.box((x1 + 0.06, y, 0.9 + j * 1.3), (0.10, r * 2.8, 0.05), "Dark")
        c = P.clear + 0.10
        end = Vector((rx - math.sqrt(max(c * c - (y * 0.6) ** 2, 0.0)), y * 0.6, zu + 0.25))
        a = Vector((x1 + 0.09, y, zu))
        mid = a.lerp(end, 0.5) + Vector((0, 0, -0.55))
        pts = [(a * (1 - t) ** 2 + mid * 2 * t * (1 - t) + end * t * t) for t in (j / 12 for j in range(13))]
        part.sweep(pts, [r * 1.05] * 13, "Dark", sides=10)
        part.tube(a - Vector((0, 0, 0.05)), a + Vector((0, 0, 0.06)), r * 1.5, "Metal", 14, caps=True)
        part.box(end + Vector((-0.033, 0, 0)), (0.10, max(0.10 + r, 2.5 * r), max(0.18, 2.6 * r)), "Metal")       # cobre a ponta da mangueira
    for s in (-1, 1):           # faixas da empresa
        for k in range(3):
            part.box((xc, s * (w / 2 + 0.07), 5.2 + k * 0.95), (wx - 0.1, 0.02, 0.75), ("Livery", "Accent", "Livery")[k])
    part.box((xc, 0, H + 0.03), (wx + 0.1, w + 0.1, 0.06), "Metal")
    part.tube((xc, 0.0, H + 0.05), (xc, 0.0, H + 0.17), 0.05, "Metal", 16, caps=True)
    G.lamp(part, xc, 0.0, H + 0.15, 0.14)
    for s in (-1, 1):
        G.projector(part, Matrix.Translation((x1 + 0.1, s * 0.5, H - 0.5)) @ Matrix.Rotation(math.radians(40), 4, "Y"), 0.34, 0.26)


def light_tower(part, x, y, yaw):
    """Torre de luz a diesel: reboque, capô, mastro telescópico e quatro projetores."""
    def make():
        R.rounded(part, -0.1, 0, 0.95, 0.55, 0.10, 0.55, 1.45, "Accent", bevel=0.08)
        for k in range(7):
            for s in (-1, 1):
                part.box((-0.75 + k * 0.1, s * 0.553, 1.05), (0.05, 0.012, 0.42), "Dark")
        span(part, -1.15, 1.0, -0.5, 0.5, 0.45, 0.55, "Dark")
        for s in (-1, 1):
            truck.tire(part, truck.along_y(-0.1, s * 0.66, 0.34, s), 0.34, 0.20)
            part.transformed(truck.along_y(-0.1, s * 0.66, 0.34, s), lambda: solid_lathe(part, [(0.22, 0.075), (0.18, 0.025), (0.07, 0.025), (0.06, 0.085), (0.0, 0.085)], "Body", 22))
            for dx in (-1.0, 0.9):      # patolas
                part.beam((dx, s * 0.45, 0.5), (dx, s * 1.05, 0.5), 0.07, "Metal")
                part.tube((dx, s * 1.05, 0.04), (dx, s * 1.05, 0.75), 0.035, "Metal", 10, caps=True)
                solid_lathe(part, [(0.13, 0.0), (0.13, 0.03), (0.0, 0.04)], "Metal", 16, (dx, s * 1.05))
        part.tube((-0.1, -0.68, 0.34), (-0.1, 0.68, 0.34), 0.035, "Dark", 14, caps=True)       # o eixo, preso no chassi
        part.box((-0.1, 0, 0.40), (0.12, 0.86, 0.14), "Dark")
        part.box((1.06, 0, 0.90), (0.16, 0.16, 0.92), "Metal")                                 # o pé do mastro
        for s in (-1, 1):       # lança de reboque
            part.beam((1.0, s * 0.35, 0.5), (1.95, 0, 0.5), 0.07, "Dark")
        part.tube((1.95, 0, 0.5), (2.12, 0, 0.5), 0.05, "Metal", 12, caps=True)
        part.tube((1.75, 0, 0.0), (1.75, 0, 0.7), 0.03, "Metal", 10, caps=True)
        part.tube((-0.6, 0.3, 1.45), (-0.6, 0.3, 1.85), 0.035, "Metal", 12, caps=True)
        z = 1.3
        for k, (b, h) in enumerate(((0.16, 2.6), (0.12, 2.4), (0.09, 2.3))):
            part.box((1.06, 0, z + h / 2), (b, b, h), "Metal")
            z += h - 0.25
        part.box((1.06, 0, z + 0.25), (0.10, 1.9, 0.10), "Metal")
        for k in range(4):
            part.box((1.09, -0.72 + k * 0.48, z + 0.315), (0.06, 0.10, 0.10), "Metal")
            G.projector(part, Matrix.Translation((1.14, -0.72 + k * 0.48, z + 0.60)) @ Matrix.Rotation(math.radians(-6 if k % 2 else 4), 4, "Y"), 0.40, 0.34)
        part.sweep([(1.02, 0.04, 1.30), (0.96, 0.10, 1.38)] + [(0.98, 0.10 + 0.09 * math.sin(j * 0.325), 1.5 + (z - 1.5) * j / 160) for j in range(161)] + [(1.0, 0.10, z + 0.10), (1.05, 0.10, z + 0.24)], [0.014] * 165, "Dark", sides=6)
    put(part, x, y, D, yaw, make)


def generator(part, x, y):
    def make():
        R.rounded(part, 0, 0, 1.9, 0.75, 0.08, 0.30, 1.95, "Livery", bevel=0.06)
        span(part, -2.0, 2.0, -0.8, 0.8, 0.0, 0.30, "Dark")
        for s in (-1, 1):
            for c in (-1.2, 0.0):
                for k in range(8):
                    part.box((c, s * 0.755, 0.65 + k * 0.12), (0.85, 0.02, 0.05), "Dark")
            part.box((1.2, s * 0.755, 1.1), (0.75, 0.012, 1.4), "Livery2")
            part.box((0.92, s * 0.77, 1.1), (0.04, 0.03, 0.16), "Metal")
        part.box((1.35, -0.768, 1.45), (0.3, 0.012, 0.2), "Screen")
        solid_lathe(part, [(0.09, 1.95), (0.09, 2.45), (0.07, 2.45), (0.07, 2.2), (0.0, 2.2)], "Metal", 18, (-1.4, 0.3))
        solid_lathe(part, [(0.45, 1.95), (0.45, 2.02), (0.0, 2.02)], "Dark", 28, (-0.4, 0))
    put(part, x, y, D, 0, make)


def ibc(part, x, y, rng):
    """Tanque de mil litros em gaiola: o dilúvio do nível 1."""
    def make():
        for k in (-1, 0, 1):
            part.box((0, k * 0.45, 0.07), (1.1, 0.12, 0.14), "Dark")
        R.rounded(part, 0, 0, 0.54, 0.45, 0.07, 0.16, 1.08, "GlossWhite", bevel=0.06)
        for z in (0.22, 0.45, 0.70, 0.95):
            for s in (-1, 1):
                part.tube((-0.58, s * 0.49, z), (0.58, s * 0.49, z), 0.012, "Metal", 6, caps=True)
                part.tube((s * 0.58, -0.49, z), (s * 0.58, 0.49, z), 0.012, "Metal", 6, caps=True)
        for k in range(7):
            for s in (-1, 1):
                part.tube((-0.58 + k * 1.16 / 6, s * 0.49, 0.14), (-0.58 + k * 1.16 / 6, s * 0.49, 1.10), 0.012, "Metal", 6, caps=True)
                part.tube((s * 0.58, -0.49 + k * 0.98 / 6, 0.14), (s * 0.58, -0.49 + k * 0.98 / 6, 1.10), 0.012, "Metal", 6, caps=True)
        solid_lathe(part, [(0.11, 1.08), (0.11, 1.13), (0.0, 1.14)], "Dark", 18)
        part.tube((0.5, 0, 0.26), (0.68, 0, 0.26), 0.035, "Dark", 12, caps=True)
        part.box((0.66, 0, 0.32), (0.04, 0.12, 0.06), "GlossRed")
    put(part, x, y, D, rng.uniform(-3, 3), make)


def water_point(part, rng):
    """Fileira de tanques de água, a motobomba e as mangueiras de coleta."""
    front = SimpleNamespace(uniform=lambda a, b: 90.0)          # as torneiras olham para o pátio, e a mangueira começa nelas
    for i in range(2):
        for k in range(5):
            ibc(part, -20.2 + k * 1.4, -12.0 + i * 1.3, front if i else rng)
    ins, out = H.pump(part, -11.2, -8.1, "GlossRed", (0.0, 1.0), 5, 0.03, 0.06)
    for k in range(5):          # cada tanque da frente tem a sua entrada no coletor da bomba
        x, lane = -20.2 + k * 1.4, ins[4 - k][0].y
        H.hose(part, ((x, -10.02, D + 0.26), (0, 1, 0)), ins[4 - k], 0.03, [(x + 0.05, lane - 0.85), (x + 0.75, lane)] + ([(-13.9, lane)] if k < 3 else []))
    # a descarga vai a um divisor no chão, e dele saem a linha da mesa e a dos dois canhões
    x, y, z = SPLIT
    R.rounded(part, x, y, 0.20, 0.34, 0.04, D, z + 0.12, "GlossRed", bevel=0.03)
    H.hose(part, out, ((x, y - 0.40, z), (0, -1, 0)), 0.06)
    for a, b in (((0, -0.30), (0, -0.40)), ((0.16, 0), (0.30, 0)), ((-0.16, 0.18), (-0.30, 0.18)), ((-0.16, -0.18), (-0.30, -0.18))):
        part.tube((x + a[0], y + a[1], z), (x + b[0], y + b[1], z), 0.055, "Metal", 20, caps=True)
    for dy in (-0.18, 0.0, 0.18):
        part.tube((x, y + dy, z + 0.10), (x, y + dy, z + 0.20), 0.016, "Metal", 10, caps=True)
        part.box((x + 0.05, y + dy, z + 0.205), (0.16, 0.030, 0.018), "Accent")
    for mx, dy, way in ((-15.5, 0.18, [(-13.4, y + 0.10), (-15.0, -7.05)]), (-19.0, -0.18, [(-13.0, -7.25), (-16.0, -7.35), (-18.6, -7.2)])):
        port = H.monitor(part, mx, -6.0, 16.0, 30.0, foam=False, portable=True)
        H.hose(part, ((x - 0.30, y + dy, z), (-1, 0, 0)), port, 0.045, way)


def instruments(part, rng):
    """Os contêineres de instrumentação, com a escada, o ar-condicionado, a antena, a mesa do lado de fora e o gerador."""
    part.transformed(Matrix.Translation((13.0, 11.5, D + 0.15)), lambda: CT.office(part, "Livery"))
    FB.container(part, 13.0, 14.6, D + 0.15, "Livery2")
    for x in (10.10, 15.90):                    # embaixo dos cantos dos contêineres
        for y in (11.5, 14.6):
            part.box((x, y, D + 0.075), (0.4, 2.3, 0.15), "Concrete")
    part.tube((10.4, 11.0, D + 2.7), (10.4, 11.0, D + 6.2), 0.035, "Metal", 10, caps=True)
    for k in range(6):          # antena Yagi apontada para a subida
        part.tube((10.4 - 0.2 * k, 11.0 - 0.32 + 0.02 * k, D + 5.9 + 0.12 * k), (10.4 - 0.2 * k, 11.0 + 0.32 - 0.02 * k, D + 5.9 + 0.12 * k), 0.008, "Metal", 6, caps=True)
    part.tube((10.5, 11.0, D + 5.85), (9.3, 11.0, D + 6.55), 0.014, "Metal", 8, caps=True)
    dish = [(0.55 * t, 0.16 * t * t) for t in (k / 8 for k in range(9))]
    part.transformed(Matrix.Translation((14.2, 14.6, D + 3.4)) @ Matrix.Rotation(math.radians(-48), 4, "Y"), lambda: (part.lathe(dish, "GlossWhite", 36), part.lathe([(r, z - 0.012) for r, z in dish][::-1], "Body", 36), part.tube((0, 0, 0), (0, 0, 0.45), 0.015, "Metal", 8, caps=True)))
    part.tube((14.2, 14.6, D + 2.7), (14.2, 14.6, D + 3.4), 0.05, "Metal", 10)
    generator(part, 18.2, 16.2)
    put(part, 7.6, 11.4, D, 12, lambda: (R.folding_table(part, 1.8), put(part, 0.05, 0.35, 0.74, 180, lambda: R.monitor(part, 0.5, 0.3, "orbit", rng)), R.mug(part, 0.2, -0.5, 0.74)))
    put(part, 8.6, 11.5, D, 190, lambda: R.folding_chair(part))
    put(part, 8.4, 13.2, D, 30, lambda: Y.crate(part, 0.9, 1.1, 0.7))


def propellants(part, rng):
    truck.truck(part, -22.4, 11.6)
    for k, (x, slot) in enumerate(((7.0, "Body"), (14.6, "Livery2"))):
        DP.frame_tank(part, x, -11.5, D + 0.12, slot)
        for dx in (-2.87, 2.87):
            part.box((x + dx, -11.5, D + 0.06), (0.4, 2.6, 0.12), "Concrete")
    DP.pump_skid(part, 10.8, -8.0, "Accent")
    hoses = [[(-22.5, 11.6, D + 1.2), (-23.1, 11.4, D + 1.0), (-23.6, 10.0, D + 0.1), (-21.0, 7.4, D + 0.1), (-14.0, 6.4, D + 0.1), (-7.0, 5.6, D + 0.1), (-3.0, 4.0, D + 0.1), (-2.1, 2.5, D + 0.5), (-1.7, 1.7, P.table_top + 0.15)],
             [(7.0, -10.3, D + 0.9), (7.2, -9.6, D + 0.3), (8.2, -8.6, D + 0.1), (9.2, -8.1, D + 0.6), (9.5, -8.0, D + 0.85)],
             [(14.6, -10.3, D + 0.9), (14.2, -9.4, D + 0.1), (12.8, -9.3, D + 0.1), (10.2, -9.2, D + 0.1), (9.3, -8.4, D + 0.6), (9.45, -8.1, D + 0.8)],
             [(11.65, -8.0, D + 1.95), (11.9, -7.5, D + 1.2), (11.0, -6.2, D + 0.1), (6.0, -5.0, D + 0.1), (1.6, -4.2, D + 0.1), (-1.0, -3.2, D + 0.2), (-1.6, -2.4, D + 0.6), (-1.7, -1.7, P.table_top + 0.15)],
             [(-4.36, -12.5, D + 1.78), (-4.02, -12.5, D + 1.66), (-3.65, -12.2, D + 0.9), (-3.4, -11.0, D + 0.1), (-3.0, -7.6, D + 0.1), (-3.6, -5.2, D + 0.1), (-2.9, -3.4, D + 0.1), (-2.0, -2.4, D + 0.6), (-1.85, -1.3, P.table_top + 0.12)]]
    for k, pts in enumerate(hoses):
        truck.hose(part, pts, 0.065 if k < 4 else 0.03)
    for y in (-1.7, 1.7):       # painéis de engate, em cima da mesa
        part.box((-1.72, y, P.table_top + 0.2), (0.22, 0.36, 0.4), "Metal")
        for k in range(3):
            G.valve(part, -1.80 + 0.09 * k, y - 0.12 + 0.12 * k, P.table_top + 0.40, 0.26, 0.022)
    gas_basket(part, -7.2, -12.5, "Livery2")
    gas_basket(part, -4.9, -12.5, "Body")


def gas_basket(part, x, y0, slot):
    """Cesto de vinte cilindros de gás, com o coletor no meio."""
    for sx in (-1, 1):
        for sy in (-1, 1):
            part.box((x + sx * 0.75, y0 + sy * 0.6, D + 0.95), (0.06, 0.06, 1.9), "Accent")
    for z in (0.1, 1.0, 1.85):
        for s in (-1, 1):
            part.box((x, y0 + s * 0.6, D + z), (1.5, 0.05, 0.06), "Accent")
            part.box((x + s * 0.75, y0, D + z), (0.05, 1.2, 0.06), "Accent")
    part.box((x, y0, D + 0.10), (1.5, 1.2, 0.04), "Accent")       # o fundo do cesto
    for i in range(5):
        for j in range(4):
            cx, cy = x - 0.56 + i * 0.28, y0 - 0.42 + j * 0.28
            FB.tank(part, 0.115, 1.5, slot, 14, offset=(cx, cy), z0=D + 0.12, welds=False)
            part.tube((cx, cy, D + 1.6), (cx, cy, D + 1.74), 0.025, "Nozzle", 8, caps=True)
            part.tube((cx, cy, D + 1.71), (cx, y0, D + 1.78), 0.008, "Nozzle", 6, caps=True)          # a ligação com o coletor
    part.tube((x - 0.6, y0, D + 1.78), (x + 0.6, y0, D + 1.78), 0.02, "Nozzle", 8, caps=True)


def jersey(part, x, y, yaw):
    """Barreira de concreto de perfil New Jersey."""
    prof = [(-0.30, 0.0), (0.30, 0.0), (0.30, 0.08), (0.14, 0.33), (0.08, 0.82), (-0.08, 0.82), (-0.14, 0.33), (-0.30, 0.08)]

    def make():
        for (ya, za), (yb, zb) in zip(prof, prof[1:] + prof[:1]):
            n = Vector((0, zb - za, ya - yb))
            part.quad([(-1.48, ya, za), (1.48, ya, za), (1.48, yb, zb), (-1.48, yb, zb)], "Concrete", normal=n)
        for s in (-1, 1):
            part.quad([(s * 1.48, a, b) for a, b in prof[:4]] + [(s * 1.48, a, b) for a, b in prof[4:]], "Concrete", normal=(s, 0, 0))
            part.box((s * 0.9, 0, 0.845), (0.12, 0.10, 0.05), "Metal")
        part.box((0, 0.130, 0.45), (0.5, 0.02, 0.10), "Accent")
    put(part, x, y, D, yaw, make)


def build(name=L.N1_ASSET, mesa=table):
    part = G.new(name)
    rng = B.seeded("plataforma1")
    pit(part)
    mesa(part)
    hinge(part)
    propellants(part, rng)
    water_point(part, rng)
    instruments(part, rng)
    for x, y, yaw in ((-21.0, -17.5, 40), (20.5, -17.5, 140), (-9.0, 18.6, -60), (21.5, 8.2, 200)):
        light_tower(part, x, y, yaw)
    for x, y, top in P.masts:
        G.guyed_mast(part, x, y, top, reach=2.0)
    for name, p in P.cameras.items():
        G.camera_post(part, name, p, base=D if "Deck" in name else P.table_top if "Table" in name else None)
    cx, cy, cz = P.cameras["Camera_Tower"]      # no para-raios
    part.beam((cx - 0.4, cy, cz - 0.2), (cx + 0.1, cy, cz - 0.2), 0.08, "Metal")
    for k in range(4):          # barreiras entre o foguete e os contêineres
        jersey(part, 6.0 + k * 3.02, 8.4, 0)
    for k in range(3):
        jersey(part, 21.6, -9.0 + k * 3.02, 90)
    put(part, 5.2, 4.6, D, -35, lambda: Y.scissor_lift(part, 4.2))
    put(part, -0.5, -16.6, D, 25, lambda: Y.forklift(part))
    for k, (x, y, yaw) in enumerate(((2.6, -17.2, 8), (4.2, -17.0, -5), (2.8, -18.8, 14))):
        put(part, x, y, D, yaw, lambda: Y.crate(part, 1.0, 1.2, 0.8 + 0.1 * k))
    for a in range(0, 360, 24):
        x, y = 4.4 * math.cos(math.radians(a + 8)), 4.4 * math.sin(math.radians(a + 8))
        if abs(y) > 2.6:
            truck.cone(part, x, y)
    for y in (-1.95, 1.95):     # a faixa proibida em volta do mastro deitado
        for k in range(10):
            G.ground_paint(part, -22.4 + k * 1.8, -21.5 + k * 1.8, y - 0.07, y + 0.07)
    G.ground_paint(part, -22.5, -22.36, -2.0, 2.0)
    return part




def loose(part):
    """O que ficou solto no mastro, para o gerador de cada plataforma parar."""
    import encaixe
    return encaixe.report(part) + encaixe.loose_ends(part)


def build_mast():
    part = G.new("SM_LaunchPad_N1_Mast")
    mast(part)
    bad = loose(part)
    if bad:
        raise SystemExit("Mastro do nível 1:\n  " + "\n  ".join(bad))
    return part


def check(part, pieces):
    pts = [v.co.copy() for v in part.bm.verts]
    m = pieces["SM_LaunchPad_N1_Mast"]
    bad = loose(part)
    if bad:
        raise SystemExit("Plataforma de nível 1:\n  " + "\n  ".join(bad))
    hinge_at = Vector(P.hinge)
    G.rocket_check("N1", pts + [v.co + hinge_at for v in m.bm.verts], [0.0], P.clear, P.rest, P.rocket.length, P.engines)
    G.sweep_check("N1, mastro", part, m, P.hinge, "Y", list(range(0, -90, -5)) + [-89.5], 0.75)


PIECES = {"SM_LaunchPad_N1_Mast": build_mast}


def mock_rocket(part):
    """O lançador de projeto, só para as imagens de revisão."""
    r = P.rocket.radius
    solid_lathe(part, [(r * 0.9, P.rest - 0.02), (r, P.rest), (r, 11.6)], "Dark", 48)
    part.lathe([(r, 11.6), (r, 12.4)], "Body", 48)
    part.lathe([(r, 12.4), (r, 16.0)], "Dark", 48)
    part.lathe([(r, 16.0), (r, 17.4)] + [(r * math.cos(a), 17.4 + 2.6 * math.sin(a)) for a in (math.pi / 2 * k / 14 for k in range(1, 15))], "Body", 48)
    part.lathe([(r + 0.004, 5.0), (r + 0.004, 8.0)], "Livery", 48)
    part.lathe([(r * 0.9, P.rest - 0.02), (0.0, P.rest - 0.02)][::-1], "Metal", 48)
    for k in range(9):
        a = TAU * k / 8
        x, y = (0.0, 0.0) if k == 8 else (0.40 * math.cos(a), 0.40 * math.sin(a))
        part.lathe([(0.14, 0.0), (0.10, 0.25), (0.05, 0.50), (0.06, 1.15)], "Nozzle", 24, offset=(x, y))
        part.lathe([(0.055, 1.15), (0.045, 0.50), (0.095, 0.25), (0.135, 0.0)], "Nozzle", 24, offset=(x, y))
    return part


POSTED = [("Mast", "SM_LaunchPad_N1_Mast", 0.0)]
SHOTS = [("N1_carreta", (-14.0, 4.6, 2.6), (-14.5, 11.6, 1.6), 24, 0.2), ("N1_carreta_tras", (-26.4, 8.4, 2.6), (-20.5, 11.6, 1.7), 26, 0.2), ("N1_sala", (13.4, 5.8, 2.1), (13.2, 10.6, 1.45), 26, 0.2), ("N1_sala_porta", (15.6, 7.6, 2.0), (14.9, 10.3, 1.35), 30, 0.2), ("N1_sala_janela", (11.0, 8.0, 2.0), (11.4, 10.3, 1.75), 32, 0.2), ("N1_sala_lado", (18.9, 9.6, 2.3), (16.0, 11.6, 1.6), 30, 0.2),
         ("N1_escada", (-24.6, 9.3, 5.6), (-21.2, 11.6, 3.4), 34, 0.1), ("N1_cavalo", (-9.6, 7.6, 1.6), (-9.6, 11.6, 1.2), 26, 0.2), ("N1_luz", (17.6, -13.6, 2.2), (20.4, -17.4, 1.6), 26, 0.2),
         ("N1_refletores", (15.5, -11.0, 7.2), (19.6, -16.8, 8.2), 40, 0.1), ("N1_gas", (-5.6, -8.4, 2.8), (-6.2, -12.5, 1.1), 26, 0.2), ("N1_armacao", (7.0, -6.6, 2.4), (9.4, -11.5, 1.4), 24, 0.2),
         ("N1", (30.0, 34.0, 20.0), (-2.0, -1.0, 3.5), 26), ("N1_mesa", (5.0, -3.4, 2.7), (-0.6, 0.1, 1.5), 24, 0.2), ("N1_mastro", (-10.5, -9.5, 9.5), (-0.8, 0.0, 10.5), 24),
         ("N1_vala", (15.5, 0.6, 2.4), (0.0, 0.0, 0.2), 26, 0.3), ("N1_tanques", (-29.0, 20.5, 7.5), (-8.0, 5.0, 1.0), 28), ("N1_agua", (-24.5, -3.0, 4.0), (-12.0, -10.5, 0.8), 28, 0.1),
         ("N1_conteiner", (5.6, 7.2, 2.9), (13.0, 12.2, 1.5), 24, 0.2), ("N1_cima", (-1.0, 0.0, 78.0), (-1.0, 0.1, 0.0), 36)]
