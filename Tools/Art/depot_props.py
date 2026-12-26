"""As peças dos depósitos de propelente: o tanque em armação de contêiner, o vaso criogênico com o vaporizador, os tambores e o extintor de carreta. Onde
uma mangueira engata, a função devolve a boca, (posição, direção para fora), para o skid_props.hose."""

import math

from mathutils import Matrix, Vector

import antenna_props as A
import build_factory as FB
import pad_props as G
import props as R
import skid_props as H
import stairs_props as ST
import teststand_n1 as T1
import teststand_props as S
import truck
from lab_props import solid_lathe
from launchpad_params import DECK_Z as D

TAU = 2 * math.pi
span, put = G.span, G.put


class Wrap:
    """Enrola num cilindro em pé, de eixo (x, y) e raio `r`, o que foi desenhado reto em volta da origem, de frente para −Y e com o fundo em y = 0. Entra no
    lugar da matriz do `Part.transformed`."""

    def __init__(self, x, y, r):
        self.x, self.y, self.r = x, y, r

    def __matmul__(self, v):
        a, q = v.x / self.r, self.r - v.y
        return Vector((self.x + q * math.sin(a), self.y - q * math.cos(a), v.z))


def grating(part, x0, x1, y0, y1, z, slot="Metal"):
    """Piso de grade: o quadro e as barras, com vãos de verdade."""
    for y in (y0, y1):
        span(part, x0, x1, y - 0.004, y + 0.004, z - 0.035, z, slot)
    for x in (x0, x1):
        span(part, x - 0.004, x + 0.004, y0, y1, z - 0.035, z, slot)
    n = max(2, round((x1 - x0) / 0.04))
    for k in range(1, n):
        x = x0 + (x1 - x0) * k / n
        span(part, x - 0.002, x + 0.002, y0, y1, z - 0.030, z, slot)
    m = max(2, round((y1 - y0) / 0.12))
    for k in range(1, m):
        y = y0 + (y1 - y0) * k / m
        span(part, x0, x1, y - 0.003, y + 0.003, z - 0.022, z - 0.004, slot)


def dial(part, p, d, r=0.075):
    """Manômetro na posição `p`, com o mostrador virado para `d`."""
    q = Matrix.Translation(p) @ Vector(d).to_track_quat("Z", "Y").to_matrix().to_4x4()

    def make():
        solid_lathe(part, [(0.0, 0.0), (r, 0.0), (r, 0.045), (r * 0.90, 0.045), (r * 0.90, 0.036), (0.0, 0.036)], "Metal", 28)
        part.lathe([(r * 0.89, 0.037), (0.0, 0.038)], "GlossWhite", 28)
        for k in range(9):
            a = math.radians(-135 + 270 * k / 8)
            part.beam((r * 0.68 * math.sin(a), r * 0.68 * math.cos(a), 0.0395), (r * 0.84 * math.sin(a), r * 0.84 * math.cos(a), 0.0395), 0.004, "Dark", height=0.002)
        part.beam((-0.01, -0.012, 0.041), (r * 0.42, r * 0.50, 0.041), 0.006, "GlossRed", height=0.003)
        part.tube((0, 0, 0.036), (0, 0, 0.044), 0.008, "Dark", 12, caps=True)
    part.transformed(q, make)


# --- Tanque em armação de contêiner -----------------------------------------------------------------------------------------------

def iso_tank(part, x, y, z, slot="Body", way=1):
    """Tanque de 20 pés: a armação com os cantos de içar, o casco nos berços, a passarela e a boca de visita em cima, a escada numa ponta e a saída com o
    registro na outra (`way`: +1 ou −1 em X). Devolve a boca da saída."""
    lx, ly, lz, r, zc = 6.06, 2.44, 2.59, 1.05, 1.30

    def make():
        hx, hy = lx / 2, ly / 2
        for sx in (-1, 1):
            for sy in (-1, 1):
                span(part, sx * (hx - 0.13) - 0.06, sx * (hx - 0.13) + 0.06, sy * (hy - 0.07) - 0.06, sy * (hy - 0.07) + 0.06, 0.10, lz - 0.10, "Accent")
                for zz in (0.059, lz - 0.059):              # os cantos fundidos, com os furos da trava
                    c = Vector((sx * (hx - 0.089), sy * (hy - 0.081), zz))
                    part.box(c, (0.178, 0.162, 0.118), "Accent")
                    part.box(c + Vector((sx * 0.0855, 0, 0)), (0.010, 0.060, 0.075), "Dark")
                    part.box(c + Vector((0, sy * 0.0775, 0)), (0.080, 0.010, 0.060), "Dark")
                    e = Vector((sx * (hx - 0.13), 0, 0))    # os braços que levam o peso do anel aos cantos
                    dz = -1 if zz < 1 else 1
                    a = Vector((e.x, sy * (hy - 0.12), zz - dz * 0.02))
                    b = Vector((e.x, sy * 0.78 * math.cos(math.radians(38)), zc + dz * 0.78 * math.sin(math.radians(38))))
                    part.beam(a, b, 0.08, "Accent", up=(1, 0, 0))
            for zz in (0.06, lz - 0.06):
                span(part, sx * (hx - 0.13) - 0.05, sx * (hx - 0.13) + 0.05, -hy + 0.12, hy - 0.12, zz - 0.05, zz + 0.05, "Accent")
            m = FB.along_x(sx * 2.58, 0, zc) if sx > 0 else FB.along_x(-2.58, 0, zc) @ Matrix.Rotation(math.pi, 4, "X")
            part.transformed(m, lambda: solid_lathe(part, [(0.80, 0.0), (0.80, 0.38), (0.72, 0.38), (0.72, 0.36), (0.785, 0.36), (0.785, 0.02)], "Accent", 64))      # a saia
        for sy in (-1, 1):
            for zz in (0.06, lz - 0.06):
                span(part, -hx + 0.12, hx - 0.12, sy * (hy - 0.07) - 0.04, sy * (hy - 0.07) + 0.04, zz - 0.04, zz + 0.04, "Accent")
        part.transformed(FB.along_x(-2.8, 0, zc), lambda: FB.tank(part, r, 5.6, slot, 72, welds=False))
        for dx in (-1.35, 0.0, 1.35):                       # os anéis de reforço
            part.transformed(FB.along_x(dx - 0.03, 0, zc), lambda: solid_lathe(part, [(r - 0.004, 0.0), (r + 0.030, 0.0), (r + 0.030, 0.06), (r - 0.004, 0.06)], slot, 72))
        for dx in (-1.95, 1.95):
            span(part, dx - 0.07, dx + 0.07, -hy + 0.10, hy - 0.10, 0.03, 0.14, "Accent")
            T1.cradle(part, dx, 0.0, zc, r, 0.135)
        for s in (-1, 1):
            T1.hazard(part, 0.68, zc, r, s, 0.0)
            span(part, -2.55, -2.15, s * (hy - 0.030) - 0.004, s * (hy - 0.030) + 0.004, 0.10, 0.36, "Metal")          # a placa de dados
        # em cima: a boca de visita na bacia de respingos, o alívio e a passarela
        zt = zc + r
        for a, b, c, d in ((-0.62, 0.62, -0.36, -0.34), (-0.62, 0.62, 0.34, 0.36), (-0.62, -0.60, -0.36, 0.36), (0.60, 0.62, -0.36, 0.36)):
            span(part, a, b, c, d, zt - 0.09, zt + 0.10, "Metal")
        solid_lathe(part, [(0.23, zt - 0.04), (0.23, zt + 0.06), (0.27, zt + 0.06), (0.27, zt + 0.09), (0.18, zt + 0.12), (0.0, zt + 0.13)], "Metal", 36, (-0.26, 0.0))
        for k in range(6):
            a = TAU * k / 6
            c = Vector((-0.26 + 0.285 * math.cos(a), 0.285 * math.sin(a), 0))
            part.tube(c + Vector((0, 0, zt - 0.02)), c + Vector((0, 0, zt + 0.15)), 0.012, "Metal", 8, caps=True)
            part.box(c + Vector((0, 0, zt + 0.135)), (0.07, 0.022, 0.022), "Accent", rotation_z=a)
        solid_lathe(part, [(0.055, zt - 0.02), (0.055, zt + 0.10), (0.075, zt + 0.10), (0.075, zt + 0.14), (0.045, zt + 0.16), (0.0, zt + 0.17)], "Metal", 24, (0.34, 0.12))
        G.valve(part, 0.34, -0.14, zt - 0.02, 0.22, 0.030)
        y0, y1, zw = -0.98, -0.50, lz - 0.075
        grating(part, -hx + 0.20, 2.0, y0, y1, zw)
        for dx in (-2.45, -1.35, 0.0, 1.35, 1.92):
            for yy in (y0 + 0.02, y1 - 0.02):
                zs = zc + math.sqrt((r + (0.0 if abs(dx) > 1.5 else 0.03)) ** 2 - yy * yy) - 0.01
                if abs(dx) > 2.2:
                    zs -= 0.05
                span(part, dx - 0.02, dx + 0.02, yy - 0.02, yy + 0.02, zs, zw - 0.03, "Metal")
            span(part, dx - 0.02, dx + 0.02, y0, y1, zw - 0.065, zw - 0.033, "Metal")
        xl = -hx + 0.045                                    # a escada, soldada nas duas travessas da ponta
        for yy in (-0.92, -0.56):
            span(part, xl - 0.015, xl + 0.040, yy - 0.012, yy + 0.012, 0.06, lz - 0.02, "Metal")
        for k in range(8):
            part.tube((xl + 0.012, -0.92, 0.22 + 0.29 * k), (xl + 0.012, -0.56, 0.22 + 0.29 * k), 0.012, "Metal", 10, caps=True)
        # a saída, por dentro da saia
        part.tube((2.62, 0, zc - 0.55), (3.04, 0, zc - 0.55), 0.050, "Metal", 24, caps=True)
        G.line_valve(part, Vector((2.86, 0, zc - 0.55)), (1, 0, 0), 0.050)
    m = Matrix.Translation((x, y, z)) @ Matrix.Rotation(0.0 if way > 0 else math.pi, 4, "Z")
    part.transformed(m, make)
    return m @ Vector((3.04, 0, zc - 0.55)), Vector((way, 0, 0))


# --- Vaso criogênico ---------------------------------------------------------------------------------------------------------------

def vaporizer(part, x, y, nx, ny, h, base, pitch=0.36):
    """Vaporizador de ar: tubos em pé com oito aletas, ligados em série por curvas em U, num quadro. Devolve as pontas da serpentina, embaixo."""
    z0, z1 = base + 0.30, base + 0.30 + h
    order = [(i, j if i % 2 == 0 else ny - 1 - j) for i in range(nx) for j in range(ny)]
    at = [(x + (i - (nx - 1) / 2) * pitch, y + (j - (ny - 1) / 2) * pitch) for i, j in order]
    for k, (a, b) in enumerate(at):
        part.tube((a, b, z0 - 0.05), (a, b, z1 + 0.05), 0.016, "Metal", 12, caps=True)
        for q in range(4):
            part.box((a, b, (z0 + z1) / 2), (0.30, 0.004, h), "Metal", rotation_z=math.pi / 4 * q)
        for zz in (z0 - 0.02, z1 + 0.02):       # as travessas que prendem os tubos
            part.box((a, b, zz), (0.10, 0.10, 0.012), "Metal")
        if k + 1 < len(at):
            c, d = at[k + 1]
            up = 1 if k % 2 == 0 else -1
            zz = z1 + 0.04 if up > 0 else z0 - 0.04
            mid = Vector(((a + c) / 2, (b + d) / 2, zz))
            u = Vector((c - a, d - b, 0)) / 2
            part.sweep([mid - u * math.cos(math.pi * t / 12) + Vector((0, 0, up * 0.13 * math.sin(math.pi * t / 12))) for t in range(13)], [0.016] * 13, "Metal", sides=12)
    wx, wy = (nx - 1) / 2 * pitch, (ny - 1) / 2 * pitch
    for zz in (z0 - 0.02, z1 + 0.02):
        for i in range(nx):
            c = x + (i - (nx - 1) / 2) * pitch
            for s in (-1, 1):
                span(part, c + s * 0.045 - 0.012, c + s * 0.045 + 0.012, y - wy - 0.24, y + wy + 0.24, zz - 0.02, zz + 0.02, "Metal")
        for s in (-1, 1):
            span(part, x - wx - 0.24, x + wx + 0.24, y + s * (wy + 0.22) - 0.025, y + s * (wy + 0.22) + 0.025, zz - 0.03, zz + 0.03, "Metal")
    for sx in (-1, 1):
        for sy in (-1, 1):
            c = (x + sx * (wx + 0.22), y + sy * (wy + 0.22))
            part.box((*c, (base + z1 + 0.05) / 2), (0.05, 0.05, z1 + 0.05 - base), "Metal")
            S.footing(part, *c, 0.16, base)
    return Vector((*at[0], z0 - 0.05)), Vector((*at[-1], z0 - 0.05 if len(at) % 2 == 0 else z1 + 0.05))


def cryo_vessel(part, x, y, r=1.25, h=7.5):
    """Vaso criogênico em pé: o casco sobre quatro pés, numa base de concreto, o quadro de válvulas na frente (−Y), o alívio no topo e o vaporizador ao lado."""
    zb = D + 0.18
    R.rounded(part, x + 0.75, y, 2.55, 1.95, 0.12, D - 0.02, zb, "Concrete", bevel=0.03)
    z0 = D + 1.55
    dome = 0.55 * r
    FB.tank(part, r, h, "Body", 80, offset=(x, y), z0=z0, welds=False)
    for zz in (z0 + dome + 0.05, z0 + h / 2, z0 + h - dome - 0.05):       # os cordões de solda
        part.lathe([(r, zz - 0.02), (r + 0.008, zz - 0.012), (r + 0.008, zz + 0.012), (r, zz + 0.02)], "Body", 80, offset=(x, y), panel=1.0)
    part.lathe([(r + 0.004, z0 + h * 0.72), (r + 0.004, z0 + h * 0.84)], "Livery", 96, offset=(x, y))
    for k in range(4):                          # os pés: perfil em H soldado no casco, com a chapa e os chumbadores
        a = TAU * (k + 0.5) / 4

        def leg():
            for dx, w, t in ((-0.09, 0.22, 0.014), (0.09, 0.22, 0.014)):
                part.box((r - 0.06 + dx, 0, (zb + z0 + 1.35) / 2), (t, w, z0 + 1.35 - zb), "Metal")
            part.box((r - 0.06, 0, (zb + z0 + 1.35) / 2), (0.18, 0.012, z0 + 1.35 - zb), "Metal")
            part.box((r - 0.06, 0, zb + 0.012), (0.36, 0.36, 0.024), "Metal")
            for sx in (-1, 1):
                for sy in (-1, 1):
                    part.tube((r - 0.06 + sx * 0.14, sy * 0.14, zb), (r - 0.06 + sx * 0.14, sy * 0.14, zb + 0.065), 0.014, "Dark", 6, caps=True, smooth=False)
        part.transformed(Matrix.Translation((x, y, 0)) @ Matrix.Rotation(a, 4, "Z"), leg)
    yf = y - r - 0.02
    part.transformed(Wrap(x, y, r), lambda: R.sign(part, "LOX", 0.0, -0.022, z0 + h * 0.625, 0.62, "Livery", facing="-Y", depth=0.016))
    # o quadro de válvulas: duas linhas saem do fundo do vaso e sobem num painel preso nos pés da frente
    yp = y - 1.02
    span(part, x - 0.95, x + 0.95, yp - 0.03, yp + 0.03, zb + 0.42, zb + 0.50, "Metal")
    span(part, x - 0.95, x + 0.95, yp - 0.03, yp + 0.03, zb + 1.22, zb + 1.30, "Metal")
    for s in (-1, 1):
        part.box((x + s * 0.90, yp + 0.06, (zb + 0.42 + zb + 1.30) / 2), (0.05, 0.12, 0.88), "Metal")
    span(part, x + 0.12, x + 0.80, yp - 0.050, yp - 0.028, zb + 0.44, zb + 1.28, "GlossWhite")
    for dx, zz in ((0.29, 0.98), (0.61, 0.98), (0.45, 0.74)):
        dial(part, (x + dx, yp - 0.048, zb + zz), (0, -1, 0), 0.10 if zz > 0.8 else 0.075)
    ports = []
    for k, dx in enumerate((-0.62, -0.18)):
        top = Vector((x + dx * 0.55, y - 0.30, z0 + 0.03))
        zz = zb + 0.80
        end = Vector((x + dx, yf - 0.30, zz))
        G.bend_pipe(part, [top + Vector((0, 0, 0.10)), Vector((top.x, top.y, zb + 1.05)), Vector((x + dx, y - 0.55, zz)), end], 0.040, "Nozzle", flanges=False, bend=2.0)
        G.line_valve(part, Vector((x + dx, yp - 0.20, zz)), (0, -1, 0), 0.040)
        G.joint(part, end + Vector((0, 0.035, 0)), Vector((0, 1, 0)), 0.040)
        part.box((x + dx, yp, (zb + 0.50 + zz - 0.04) / 2), (0.04, 0.04, zz - 0.04 - zb - 0.50), "Metal")
        ports.append((end, Vector((0, -1, 0))))
    # o vaporizador: o líquido entra, o ar o aquece, e sai gás por uma linha com registro
    a, b = vaporizer(part, x + 2.45, y, 2, 6, 3.3, zb)
    feed = Vector((x + 0.35, y + 0.20, z0 + 0.05))
    G.bend_pipe(part, [feed + Vector((0, 0, 0.12)), Vector((feed.x, feed.y, zb + 0.75)), Vector((a.x - 0.45, a.y, zb + 0.75)), Vector((a.x - 0.45, a.y, a.z - 0.08)), Vector((a.x, a.y, a.z - 0.08)), Vector((a.x, a.y, a.z + 0.05))], 0.024, "Nozzle", flanges=False, bend=1.8)
    G.line_valve(part, Vector(((feed.x + a.x - 0.45) / 2 + 0.25, a.y + 0.0, zb + 0.75)) if abs(feed.y - a.y) < 0.01 else Vector((a.x - 0.45, a.y, zb + 0.50)), (0, 0, 1), 0.024, up=(-1, 0, 0))
    out = Vector((b.x + 0.62, b.y, zb + 0.95))
    G.bend_pipe(part, [b + Vector((0, 0, 0.05)), Vector((b.x, b.y, b.z - 0.08)), Vector((out.x, b.y, b.z - 0.08)), out + Vector((0, 0, 0.0))], 0.024, "Nozzle", flanges=False, bend=1.8)
    G.line_valve(part, Vector((out.x, out.y, zb + 0.62)), (0, 0, 1), 0.024, up=(1, 0, 0))
    G.joint(part, out - Vector((0, 0, 0.02)), Vector((0, 0, 1)), 0.024)
    part.tube(out - Vector((0, 0, 0.0)), out + Vector((0, 0, 0.05)), 0.040, "Accent", 20, caps=True, smooth=False)       # o tampão
    # o topo: as duas válvulas de alívio e a saída com a curva, que sopra para o lado
    zt = z0 + h
    solid_lathe(part, [(0.10, zt - 0.03), (0.10, zt + 0.10), (0.15, zt + 0.10), (0.15, zt + 0.14), (0.0, zt + 0.14)], "Metal", 28, (x, y))
    part.tube((x - 0.32, y, zt + 0.24), (x + 0.32, y, zt + 0.24), 0.035, "Metal", 18, caps=True)
    part.tube((x, y, zt + 0.13), (x, y, zt + 0.24), 0.035, "Metal", 18)
    for s in (-1, 1):
        solid_lathe(part, [(0.03, zt + 0.25), (0.055, zt + 0.29), (0.055, zt + 0.42), (0.035, zt + 0.44), (0.035, zt + 0.60), (0.0, zt + 0.62)], "Nozzle", 20, (x + s * 0.26, y))
        part.sweep([(x + s * 0.26, y, zt + 0.36), (x + s * 0.38, y, zt + 0.36), (x + s * 0.46, y, zt + 0.39), (x + s * 0.48, y, zt + 0.47), (x + s * 0.48, y, zt + 0.72)], [0.026] * 5, "Metal", sides=14, cap=True)
        part.tube((x + s * 0.48, y, zt + 0.70), (x + s * 0.48, y, zt + 0.76), 0.034, "Dark", 16, caps=True)          # a tela da boca
    return ports


# --- Objetos soltos ----------------------------------------------------------------------------------------------------------------

def oil_drum(part, x, y, z, slot):
    """Tambor de duzentos litros, com os frisos e os dois bujões."""
    prof = [(0.0, 0.012), (0.27, 0.012), (0.27, 0.0), (0.29, 0.0), (0.29, 0.29), (0.30, 0.30), (0.29, 0.31), (0.29, 0.58), (0.30, 0.59), (0.29, 0.60), (0.29, 0.88), (0.27, 0.88), (0.27, 0.865), (0.0, 0.865)]
    solid_lathe(part, [(r, z + h) for r, h in prof], slot, 40, (x, y))
    for dx, rr in ((0.18, 0.035), (-0.18, 0.022)):
        part.tube((x + dx, y, z + 0.86), (x + dx, y, z + 0.893), rr, "Metal", 16, caps=True)


def drum_pallet(part, x, y, yaw, slots):
    """Quatro tambores num estrado de madeira, presos por uma cinta."""
    def make():
        for k in range(3):
            for j in range(3):
                part.box(((j - 1) * 0.52, (k - 1) * 0.52, 0.055), (0.12, 0.10, 0.09), "Wood")
            part.box((0, (k - 1) * 0.52, 0.006), (1.2, 0.10, 0.018), "Wood")
            part.box((0, (k - 1) * 0.52, 0.108), (1.2, 0.10, 0.018), "Wood")
        for k in range(7):
            part.box((-0.54 + 0.18 * k, 0, 0.126), (0.13, 1.2, 0.020), "Wood")
        for k, slot in enumerate(slots):
            oil_drum(part, (k % 2 - 0.5) * 0.604, (k // 2 - 0.5) * 0.604, 0.136, slot)
        c, rr = 0.302, 0.302                    # a cinta contorna os quatro
        for zz in (0.136 + 0.42,):
            loop = [(sx * c + rr * math.cos(a), sy * c + rr * math.sin(a), zz) for (sx, sy, a0) in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)) for a in (math.radians(a0 + 90 * j / 8) for j in range(9))]
            loop.append(loop[0])
            for p, q in zip(loop, loop[1:]):
                part.beam(p, q, 0.006, "GlossYellow", height=0.05)
    put(part, x, y, D, yaw, make)


def cart_extinguisher(part, x, y, yaw):
    """Extintor de carreta: o cilindro vermelho em pé sobre duas rodas, com o punho, o manômetro e a mangueira enrolada."""
    def make():
        solid_lathe(part, [(0.0, 0.16), (0.10, 0.17), (0.165, 0.24), (0.165, 0.98), (0.13, 1.08), (0.05, 1.13), (0.05, 1.17), (0.0, 1.17)], "GlossRed", 36)
        part.lathe([(0.167, 0.52), (0.167, 0.84)], "GlossWhite", 40, theta0=math.radians(-55), theta1=math.radians(55))
        part.lathe([(0.169, 0.74), (0.169, 0.80)], "GlossRed", 40, theta0=math.radians(-45), theta1=math.radians(45))
        for k in range(3):
            part.lathe([(0.169, 0.56 + 0.05 * k), (0.169, 0.575 + 0.05 * k)], "Dark", 40, theta0=math.radians(-42), theta1=math.radians(42 - 14 * k))
        part.box((0, 0, 1.19), (0.08, 0.07, 0.06), "Nozzle")
        dial(part, (0.035, 0, 1.195), (1, 0, 0), 0.032)
        part.beam((0.0, 0.0, 1.225), (-0.16, 0.0, 1.27), 0.022, "Dark", height=0.014)
        for s in (-1, 1):                       # o carrinho
            part.sweep([(0.10, s * 0.13, 0.13), (-0.12, s * 0.19, 0.13), (-0.20, s * 0.20, 0.20), (-0.22, s * 0.20, 0.40), (-0.24, s * 0.20, 1.02), (-0.34, s * 0.20, 1.20)], [0.014] * 6, "Metal", sides=12, cap=True)
            m = Matrix.Translation((-0.10, s * 0.27, 0.15)) @ Matrix.Rotation(math.radians(-90 * s), 4, "X")
            part.transformed(m, lambda: solid_lathe(part, [(0.0, -0.03), (0.09, -0.03), (0.09, -0.035), (0.14, -0.035), (0.15, -0.02), (0.15, 0.02), (0.14, 0.035), (0.09, 0.035), (0.09, 0.02), (0.0, 0.03)], "Dark", 32))
            part.transformed(m, lambda: solid_lathe(part, [(0.0, 0.026), (0.075, 0.021), (0.075, 0.036), (0.03, 0.045), (0.0, 0.045)], "GlossRed", 24))
        part.tube((-0.10, -0.27, 0.15), (-0.10, 0.27, 0.15), 0.014, "Metal", 12, caps=True)
        part.box((0.0, 0, 0.145), (0.24, 0.30, 0.03), "Metal")
        part.box((0.12, 0, 0.065), (0.03, 0.18, 0.13), "Metal")
        part.tube((-0.34, -0.21, 1.20), (-0.34, 0.21, 1.20), 0.017, "Dark", 14, caps=True)
        for zz in (0.42, 0.90):
            part.tube((-0.225, -0.20, zz), (-0.225, 0.20, zz), 0.010, "Metal", 10, caps=True)
            part.box((-0.19, 0, zz), (0.08, 0.10, 0.03), "Metal")
        coil = [(-0.262 - 0.020 * (k // 28 % 2), 0.135 * math.cos(TAU * k / 28), 0.66 + 0.17 * math.sin(TAU * k / 28)) for k in range(28 * 3 + 8)]
        line = [(0.0, 0.03, 1.19), (0.0, 0.10, 1.20), (-0.10, 0.17, 1.12), (-0.20, 0.165, 0.95), (-0.25, 0.150, 0.80)] + coil
        part.sweep(line, [0.013] * len(line), "Dark", sides=10, cap=True)
        part.box((-0.235, 0, 0.845), (0.09, 0.05, 0.012), "Metal")
    put(part, x, y, D, yaw, make)


def pump_at(part, x, y, z, yaw, slot="Livery", out=(1.0, 0.0), r_in=0.05, r_out=0.08):
    """A motobomba do skid_props em qualquer altura e direção: `z` é o piso, e `out` é a direção da descarga antes do giro. Devolve (sucção, descarga)."""
    m = Matrix.Translation((x, y, z - D)) @ Matrix.Rotation(math.radians(yaw), 4, "Z")
    got = []
    part.transformed(m, lambda: got.append(H.pump(part, 0.0, 0.0, slot, out, 1, r_in, r_out)))
    (ins,), port = got[0]
    return tuple((m @ p, m.to_3x3() @ d) for p, d in (ins, port))


def bollard(part, x, y, z=None):
    """Balizador de aço, amarelo com as faixas pretas."""
    z = D if z is None else z
    solid_lathe(part, [(0.17, z), (0.17, z + 0.02), (0.09, z + 0.02), (0.09, z + 1.0), (0.07, z + 1.05), (0.0, z + 1.07)], "Accent", 24, (x, y))
    for h in (0.55, 0.80):
        part.lathe([(0.092, z + h), (0.092, z + h + 0.12)], "Dark", 24, offset=(x, y))


def ground_sleeve(part, x, y, r):
    """Onde um cano entra no piso: a chapa com o anel e os parafusos."""
    solid_lathe(part, [(r + 0.17, D), (r + 0.17, D + 0.020), (r + 0.05, D + 0.020), (r + 0.05, D + 0.07), (r - 0.002, D + 0.07)], "Metal", 32, (x, y))
    for k in range(6):
        a = TAU * k / 6
        part.tube((x + (r + 0.11) * math.cos(a), y + (r + 0.11) * math.sin(a), D + 0.01), (x + (r + 0.11) * math.cos(a), y + (r + 0.11) * math.sin(a), D + 0.045), 0.013, "Dark", 6, caps=True, smooth=False)


def monitor_tower(part, x, y, yaw, h=8.0):
    """Torre do canhão de água: as quatro pernas contraventadas, a escada com gaiola, a plataforma de grade com guarda-corpo e, no meio dela, o canhão. A água
    sai da rede enterrada, passa pelo registro no pé e sobe pelo tubo vermelho."""
    def make():
        top, a, b = D + h, 1.15, 0.92           # a meia largura no pé e no alto
        at = lambda sx, sy, z: Vector((sx * (a + (b - a) * (z - D) / h), sy * (a + (b - a) * (z - D) / h), z))  # noqa: E731
        zs = [D + 0.32 + (h - 0.50) * k / 3 for k in range(4)]
        for sx in (-1, 1):
            for sy in (-1, 1):
                p = at(sx, sy, D)
                R.rounded(part, p.x, p.y, 0.24, 0.24, 0.03, D - 0.02, D + 0.22, "Concrete", bevel=0.03)
                S.footing(part, p.x, p.y, 0.30, D + 0.22)
                part.tube(at(sx, sy, D + 0.22), at(sx, sy, top - 0.06), 0.055, "Metal", 18, caps=True)
        ring = ((-1, -1), (1, -1), (1, 1), (-1, 1))
        for k in range(4):
            p, q = ring[k], ring[(k + 1) % 4]
            for i, z in enumerate(zs):
                if i:
                    part.tube(at(*p, z), at(*q, z), 0.030, "Metal", 12, caps=True)
                if i < 3:
                    part.tube(at(*p, z + 0.06), at(*q, zs[i + 1] - 0.06), 0.018, "Metal", 10, caps=True)
                    part.tube(at(*q, z + 0.06), at(*p, zs[i + 1] - 0.06), 0.018, "Metal", 10, caps=True)
        w = 1.25
        for s in (-1, 1):
            span(part, -w, w, s * (b - 0.02) - 0.04, s * (b - 0.02) + 0.04, top - 0.18, top - 0.03, "Metal")
            span(part, s * (w - 0.04) - 0.04, s * (w - 0.04) + 0.04, -w, w, top - 0.13, top - 0.03, "Metal")
            grating(part, -w, w, *sorted((s * 0.20, s * w)), top)
        for s in (-1, 1):
            grating(part, *sorted((s * 0.20, s * w)), -0.20, 0.20, top)
        span(part, -0.42, 0.42, -0.42, 0.42, top - 0.10, top - 0.035, "Metal")
        for s in (-1, 1):
            span(part, -w, w, s * 0.42 - 0.03, s * 0.42 + 0.03, top - 0.12, top - 0.035, "Metal")
        o = w - 0.04
        ST.handrail(part, [(-o - 0.12, -0.22, top), (-o, -0.62, top), (-o, -o, top), (o, -o, top), (o, o, top), (-o, o, top), (-o, 0.62, top), (-o - 0.12, 0.22, top)])
        A.ladder(part, -w - 0.12, 0.0, D, top, (-1.0, 0.0))
        for z in (0.6, 3.0, 5.4):
            e = at(-1, 0, D + z).x
            for s in (-1, 1):
                part.beam((-w - 0.12, s * 0.22, D + z), (e, s * 0.95 * (a + (b - a) * z / h), D + z), 0.03, "Metal")
        r = 0.085
        part.tube((0, 0, D - 0.02), (0, 0, top + 0.02), r, "GlossRed", 28)
        ground_sleeve(part, 0.0, 0.0, r)
        G.line_valve(part, Vector((0, 0, D + 1.05)), (0, 0, 1), r, up=(1, 0, 0))
        G.joint(part, Vector((0, 0, D + 4.2)), Vector((0, 0, 1)), r)
        for z in zs[1:]:
            e = a + (b - a) * (z - D) / h
            for s in (-1, 1):                   # as travessas chegam à braçadeira do tubo, sem furá-lo
                part.tube((0, s * (r + 0.005), z), (0, s * e, z), 0.022, "Metal", 10, caps=True)
            part.tube((0, 0, z - 0.04), (0, 0, z + 0.04), r + 0.012, "Dark", 28, caps=True)
        H.monitor(part, 0.0, 0.0, 0.0, 12.0, foam=False, z=top)
    put(part, x, y, 0.0, yaw, make)
