"""Objetos de oficina e de laboratório, para os geradores que rodam dentro do Blender: bancadas, ferramentas,
impressora 3D, motor desmontado, vidraria, braço robótico, jipe-robô, drone, foguete de sondagem e protótipos.

Como em props.py, cada função desenha em volta da origem, com o piso em z = 0, e é posta no lugar por `props.put`. Nas
bancadas e máquinas, quem usa fica em +X.
"""

import math

from mathutils import Matrix, Vector

import artlib
import car
import kestrel9_params as K
import props as R
from props import span


def move(x, y, z, rx=0.0, ry=0.0, rz=0.0):
    """Posição e giros em graus, na ordem Z, Y, X."""
    r = math.radians
    return Matrix.Translation((x, y, z)) @ Matrix.Rotation(r(rz), 4, "Z") @ Matrix.Rotation(r(ry), 4, "Y") @ Matrix.Rotation(r(rx), 4, "X")


def at(part, m, build):
    part.transformed(m, build)


def solid_lathe(part, prof, slot, seg=24, offset=(0.0, 0.0)):
    """Torno com quina dura em cada aresta, e liso em volta."""
    for a, b in zip(prof, prof[1:]):
        part.lathe([a, b], slot, seg, offset=offset)


# --- Oficina -----------------------------------------------------------------------------------------------------------

def workbench(part, w, rng, top="Oak", tools=True):
    """Bancada de 0,75 m de fundo, com gavetas, prateleira de baixo, morsa e coisas em cima."""
    span(part, -0.38, 0.38, -w / 2, w / 2, 0.84, 0.90, top, panel=0.2)
    for s in (-1, 1):
        for x in (-0.32, 0.32):
            span(part, x - 0.035, x + 0.035, s * (w / 2 - 0.08) - 0.035, s * (w / 2 - 0.08) + 0.035, 0.0, 0.84, "Metal")
    span(part, -0.34, 0.32, -w / 2 + 0.1, w / 2 - 0.1, 0.20, 0.23, "Metal")
    y0 = -w / 2 + 0.16
    span(part, -0.30, 0.34, y0, y0 + 0.50, 0.28, 0.83, "Livery")
    for k, h in enumerate((0.16, 0.13, 0.10, 0.08)):
        z = 0.30 + (0.0, 0.18, 0.33, 0.45)[k]
        span(part, 0.34, 0.352, y0 + 0.015, y0 + 0.485, z, z + h, "Livery2")
        part.tube((0.37, y0 + 0.14, z + h * 0.7), (0.37, y0 + 0.36, z + h * 0.7), 0.007, "Metal", 8, caps=True)
    for k in range(int(w / 0.7)):
        y = y0 + 0.85 + k * 0.42
        if y < w / 2 - 0.35:
            R.rounded(part, 0.0, y, 0.22, 0.16, 0.02, 0.23, 0.23 + rng.uniform(0.18, 0.34), rng.choice(("Wood", "Accent", "Dark", "Livery2")), bevel=0.01)
    if tools:
        vise(part, 0.30, w / 2 - 0.35, 0.90)
        for _ in range(int(w * 2.2)):
            x, y, a = rng.uniform(-0.1, 0.28), rng.uniform(-w / 2 + 0.15, w / 2 - 0.65), rng.uniform(0, 180)
            at(part, move(x, y, 0.90, rz=a), lambda: rng.choice((wrench, screwdriver, hammer))(part))


def vise(part, x, y, z):
    def build():
        solid_lathe(part, [(0.0, 0.0), (0.085, 0.0), (0.085, 0.025), (0.05, 0.035), (0.05, 0.06), (0.0, 0.06)], "Livery")
        span(part, -0.10, 0.0, -0.045, 0.045, 0.06, 0.155, "Livery")
        span(part, 0.045, 0.085, -0.045, 0.045, 0.075, 0.155, "Livery")
        for a, b in ((-0.002, 0.008), (0.037, 0.047)):
            span(part, a, b, -0.06, 0.06, 0.125, 0.160, "Metal")
        part.tube((-0.02, 0, 0.095), (0.17, 0, 0.095), 0.014, "Metal", 12, caps=True)
        part.tube((0.155, -0.075, 0.095), (0.155, 0.075, 0.095), 0.007, "Metal", 10, caps=True)
        for s in (-1, 1):
            car.put_ball(part, (0.155, s * 0.077, 0.095), (0.012, 0.012, 0.012), "Metal", seg=10)
    at(part, move(x, y, z), build)


def wrench(part):
    part.beam((-0.09, 0, 0.005), (0.09, 0, 0.005), 0.016, "Metal", height=0.007)
    for s in (-1, 1):
        solid_lathe(part, [(0.010, 0.001), (0.020, 0.001), (0.020, 0.010), (0.010, 0.010), (0.010, 0.001)], "Metal", 16, (s * 0.10, 0))


def screwdriver(part):
    part.tube((-0.10, 0, 0.014), (-0.01, 0, 0.014), 0.014, "Accent", 10, caps=True)
    part.tube((-0.01, 0, 0.014), (0.11, 0, 0.010), 0.004, "Metal", 8, caps=True)


def hammer(part):
    part.tube((-0.15, 0, 0.014), (0.11, 0, 0.018), 0.012, "Oak", 10, caps=True)
    part.tube((0.11, -0.05, 0.018), (0.11, 0.045, 0.018), 0.016, "Dark", 12, caps=True)


def pegboard(part, w, h, rng):
    """Painel de ferramentas na parede, virado para +X, cada uma no seu contorno."""
    span(part, -0.02, 0.0, -w / 2, w / 2, 0, h, "Oak")
    nx = int(w / 0.22)
    for i in range(nx):
        y = -w / 2 + 0.13 + i * (w - 0.26) / max(1, nx - 1)
        for z in (h * 0.72, h * 0.30):
            f = rng.choice((wrench, wrench, screwdriver, hammer, None))
            part.tube((0, y, z + 0.10), (0.03, y, z + 0.10), 0.003, "Metal", 6)
            if f:
                at(part, Matrix.Translation((0.008, y, z)) @ Matrix.Rotation(math.radians(90), 4, "Y") @ Matrix.Rotation(rng.uniform(-0.05, 0.05), 4, "Z"), lambda: f(part))


def shelf(part, w, h, rng, levels=4):
    """Estante de aço com caixas, latas e rolos."""
    for y in (-w / 2, w / 2):
        for x in (-0.22, 0.22):
            part.box((x, y, h / 2), (0.035, 0.035, h), "Dark")
    for k in range(levels):
        z = 0.12 + (h - 0.2) * k / (levels - 1)
        span(part, -0.23, 0.23, -w / 2, w / 2, z - 0.02, z, "Metal")
        y = -w / 2 + 0.10
        while y < w / 2 - 0.2 and k < levels:
            kind, gap = rng.random(), (h - 0.2) / (levels - 1) - 0.08
            if kind < 0.45:
                d, t = rng.uniform(0.12, 0.2), rng.uniform(0.12, min(0.30, gap))
                R.rounded(part, 0.0, y + d, 0.17, d, 0.015, z, z + t, rng.choice(("Wood", "Wood", "Livery", "Accent", "Body")), bevel=0.008)
                span(part, 0.170, 0.173, y + d * 0.5, y + d * 1.5, z + t * 0.35, z + t * 0.7, "Body")
                y += 2 * d + 0.03
            elif kind < 0.8:
                r = rng.uniform(0.05, 0.085)
                sl = rng.choice(("GlossRed", "Metal", "GlossBlue", "Body", "Accent"))
                t = rng.uniform(0.14, min(0.26, gap))
                solid_lathe(part, [(0.0, z), (r, z), (r, z + t), (r * 0.9, z + t + 0.008), (0.0, z + t + 0.008)], sl, 20, (0.04, y + r))
                solid_lathe(part, [(r * 1.006, z + t * 0.3), (r * 1.006, z + t * 0.65)], "Body", 20, (0.04, y + r))
                y += 2 * r + 0.02
            else:
                y += 0.12


def printer3d(part, rng, piece=True):
    """Impressora 3D fechada: estrutura, mesa, cabeçote no pórtico, a peça pela metade, a tela e o carretel."""
    a, h = 0.30, 0.62
    for x in (-a, a):
        for y in (-a, a):
            part.box((x, y, h / 2), (0.035, 0.035, h), "Dark")
    for z in (0.02, h - 0.02):
        for s in (-1, 1):
            part.box((0, s * a, z), (2 * a, 0.035, 0.04), "Dark")
            part.box((s * a, 0, z), (0.035, 2 * a, 0.04), "Dark")
    span(part, -a, a, -a, a, 0.0, 0.10, "Livery")
    span(part, -a - 0.005, -a + 0.005, -a, a, 0.1, h, "Body")
    span(part, -0.24, 0.24, -0.24, 0.24, 0.135, 0.145, "Metal")
    span(part, -0.23, 0.23, -0.23, 0.23, 0.145, 0.149, "Accent")
    zt = 0.40
    for y in (-0.25, 0.25):
        part.tube((-a, y, zt), (a, y, zt), 0.006, "Metal", 8)
    part.tube((0.04, -0.25, zt), (0.04, 0.25, zt), 0.006, "Metal", 8)
    span(part, 0.0, 0.08, -0.06, 0.02, zt - 0.03, zt + 0.05, "Body")
    solid_lathe(part, [(0.012, zt - 0.03), (0.003, zt - 0.055), (0.0, zt - 0.055)], "Accent", 12, (0.04, -0.02))
    part.sweep([(0.04, -0.02, zt + 0.05), (0.0, 0.05, h + 0.02), (-0.15, 0.15, h + 0.12), (-0.24, 0.20, h + 0.05)], [0.005] * 4, "Body", sides=6)
    if piece:
        bell = artlib.bell(0.035, 0.10, 0.335, 0.15, 14)
        part.lathe(list(reversed(bell)), "Accent", 28)
        part.lathe([(r - 0.006, z) for r, z in bell], "Accent", 28)
    span(part, a - 0.01, a + 0.004, -0.10, 0.10, 0.018, 0.085, "GlossBlack")
    at(part, Matrix.Translation((a + 0.005, 0, 0.02)), lambda: R.screen(part, R.flat(), -0.09, 0.09, 0.0, 0.06, "text", rng))
    for y in (-0.2, 0.2):
        span(part, -0.02, 0.02, y - 0.12, y + 0.12, h - 0.045, h - 0.040, "LightPanel")
    m = Matrix.Translation((-0.20, 0.20, h + 0.12)) @ Matrix.Rotation(math.radians(90), 4, "X")
    at(part, m, lambda: (solid_lathe(part, [(0.10, -0.035), (0.10, -0.03), (0.03, -0.03), (0.03, 0.03), (0.10, 0.03), (0.10, 0.035), (0.0, 0.035)], "Dark", 28),
                         solid_lathe(part, [(0.085, -0.03), (0.085, 0.03)], "Accent", 28)))


def engine(part, full=True):
    """O Harrier-1 com as entranhas: câmara, garganta, bocal com canaletas, turbobomba, tubos e atuadores. Gimbal em z = 0."""
    e = K.HARRIER1
    solid_lathe(part, [(0.0, 0.35), (0.12, 0.35), (0.12, 0.30), (0.07, 0.28), (0.07, 0.05), (0.14, 0.0), (0.21, -0.05)], "Metal", 40)
    part.lathe([(0.21, -0.50), (0.21, -0.05)], "Metal", 48)
    part.lathe([(0.132 + 0.078 * (1 - math.cos(math.pi / 2 * i / 10)) ** 0.8, -0.75 + 0.25 * i / 10) for i in range(11)], "Metal", 48)
    for z in (-0.07, -0.10, -0.46):
        solid_lathe(part, [(0.21, z - 0.012), (0.245, z - 0.012), (0.245, z + 0.012), (0.21, z + 0.012)], "Metal", 48)
    for k in range(20):
        a = 2 * math.pi * k / 20
        at(part, Matrix.Translation((0.228 * math.cos(a), 0.228 * math.sin(a), -0.058)), lambda: solid_lathe(part, [(0.009, 0.0), (0.009, 0.012), (0.0, 0.012)], "Dark", 6))
    outer = artlib.bell(0.132, e.exit_radius + 0.012, -0.75, e.exit_z, 30)
    part.lathe(list(reversed(outer)), "Nozzle", 64)
    part.lathe(artlib.bell(0.12, e.exit_radius, -0.75, e.exit_z, 30), "Nozzle", 64)
    part.lathe([(e.exit_radius, e.exit_z), (e.exit_radius + 0.012, e.exit_z)], "Nozzle", 64)
    for k in range(48):         # os tubos de refrigeração do bocal
        a = 2 * math.pi * k / 48
        pts = [(r * 1.004 * math.cos(a), r * 1.004 * math.sin(a), z) for r, z in outer[1::4]]
        part.sweep(pts, [0.006] * len(pts), "Nozzle", sides=4)
    for i in (8, 17, 29):
        r, z = outer[i]
        solid_lathe(part, [(r, z - 0.016), (r + 0.022, z - 0.016), (r + 0.022, z + 0.016), (r, z + 0.016)], "Metal", 56)
    # turbobomba ao lado, com a voluta, a turbina e o escape
    tx = 0.42
    solid_lathe(part, [(0.0, 0.02), (0.06, 0.02), (0.06, -0.05), (0.12, -0.08), (0.12, -0.20), (0.07, -0.23), (0.07, -0.34), (0.14, -0.36), (0.14, -0.50), (0.05, -0.54), (0.0, -0.54)], "Metal", 32, (tx, 0))
    loop = [(tx + 0.135 * math.cos(a), 0.135 * math.sin(a), -0.14) for a in (2 * math.pi * k / 24 * 0.92 for k in range(25))]
    part.sweep(loop, [0.030 + 0.022 * k / 24 for k in range(25)], "Metal", sides=10)
    R_ = 0.045
    for pts, r, sl in (([loop[-1], (tx - 0.02, -0.20, -0.14), (0.20, -0.24, -0.10), (0.12, -0.16, -0.02), (0.09, -0.08, 0.04)], 0.040, "Metal"),
                       ([(tx, 0.0, 0.0), (tx, 0.0, 0.14), (tx - 0.05, 0.06, 0.26), (tx - 0.05, 0.10, 0.36)], 0.055, "Body"),
                       ([(tx, 0.13, -0.43), (tx + 0.02, 0.25, -0.46), (tx - 0.04, 0.30, -0.70), (tx - 0.06, 0.32, -1.25), (tx + 0.02, 0.36, -1.45)], R_, "Nozzle"),
                       ([(0.20, 0.10, -0.12), (0.26, 0.22, -0.20), (0.28, 0.26, -0.44), (0.18, 0.18, -0.62)], 0.018, "Accent"),
                       ([(-0.20, 0.05, -0.12), (-0.27, 0.08, -0.22), (-0.27, 0.06, -0.50), (-0.155, 0.02, -0.66)], 0.016, "Metal"),
                       ([(-0.14, -0.16, -0.12), (-0.20, -0.24, -0.25), (-0.16, -0.22, -0.48), (-0.11, -0.11, -0.64)], 0.012, "Livery")):
        part.sweep(pts, [r] * len(pts), sl, sides=12)
    for a in (2.3, 3.9):        # atuadores do gimbal
        c, s = math.cos(a), math.sin(a)
        p, q = Vector((0.36 * c, 0.36 * s, 0.30)), Vector((0.25 * c, 0.25 * s, -0.42))
        part.tube(p, p.lerp(q, 0.6), 0.030, "Livery2", 14, caps=True)
        part.tube(p.lerp(q, 0.6), q, 0.014, "Metal", 12, caps=True)
    if full:
        R.rounded(part, -0.30, 0.10, 0.06, 0.10, 0.02, -0.12, 0.08, "Dark", bevel=0.01)


def engine_stand(part, wheels=True):
    """Carrinho de aço que segura o motor em pé, com o bocal para baixo. O gimbal fica em z = 2,75."""
    for s in (-1, 1):
        for t in (-1, 1):
            part.beam((s * 0.72, t * 0.72, 0.16), (s * 0.40, t * 0.40, 2.95), 0.07, "Accent")
        part.box((s * 0.72, 0, 0.16), (0.08, 1.52, 0.08), "Accent")
        part.box((0, s * 0.72, 0.16), (1.52, 0.08, 0.08), "Accent")
        part.box((s * 0.40, 0, 2.95), (0.08, 0.88, 0.08), "Accent")
        part.box((0, s * 0.40, 2.95), (0.88, 0.08, 0.08), "Accent")
    part.box((0, 0, 3.05), (0.30, 0.88, 0.10), "Accent")
    if wheels:
        for s in (-1, 1):
            for t in (-1, 1):
                part.tube((s * 0.72 - 0.03, t * 0.72, 0.07), (s * 0.72 + 0.03, t * 0.72, 0.07), 0.07, "Dark", 18, caps=True)
    at(part, Matrix.Translation((0, 0, 2.65)), lambda: engine(part))


def engine_parts(part, w=2.2):
    """Um motor desmontado sobre uma lona, peça por peça, na ordem de montagem."""
    span(part, -0.34, 0.34, -w / 2, w / 2, 0.0, 0.006, "Livery2")
    y = -w / 2 + 0.26
    e = [(r * 0.5, z * 0.5) for r, z in artlib.bell(0.12, 0.43, 0.0, 0.85, 20)]
    part.lathe(e, "Nozzle", 48, offset=(0.05, y))                       # bocal de boca para cima
    part.lathe([(r - 0.006, z) for r, z in reversed(e)], "Nozzle", 48, offset=(0.05, y))
    for k in range(3):                                                  # anéis do injetor
        solid_lathe(part, [(0.04, 0.008), (0.105, 0.008), (0.105, 0.03), (0.04, 0.03), (0.04, 0.008)], ("Metal", "Accent", "Metal")[k], 32, (0.02 + 0.16 * (k % 2), y + 0.42 + k * 0.17))
    yy = y + 1.02
    part.transformed(move(0.0, yy, 0.085, ry=90), lambda: solid_lathe(part, [(0.0, -0.14), (0.03, -0.14), (0.03, -0.05), (0.08, -0.04), (0.08, 0.04), (0.03, 0.05), (0.03, 0.14), (0.0, 0.14)], "Metal", 28))
    for k in range(14):                                                 # palhetas da turbina
        a = 2 * math.pi * k / 14
        solid = Matrix.Translation((0.16, yy + 0.30, 0.02)) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((0.075, 0, 0)) @ Matrix.Rotation(0.6, 4, "X") @ Matrix.Diagonal((0.07, 0.022, 0.004, 1))
        part.box_matrix(solid, "Metal")
    solid_lathe(part, [(0.0, 0.006), (0.042, 0.006), (0.042, 0.04), (0.0, 0.04)], "Metal", 24, (0.16, yy + 0.30))
    for k in range(9):                                                  # parafusos alinhados
        solid_lathe(part, [(0.010, 0.006), (0.010, 0.018), (0.005, 0.018), (0.005, 0.06), (0.0, 0.06)], "Dark", 6, (-0.22 + (k % 3) * 0.05, yy + 0.22 + (k // 3) * 0.05))
    part.sweep([(-0.22, yy + 0.02, 0.022), (-0.10, yy + 0.12, 0.022), (0.05, yy + 0.14, 0.022)], [0.016] * 3, "Accent", sides=10)


# --- Laboratório ----------------------------------------------------------------------------------------------------------

def flask(part, x, y, z, rng):
    """Vidraria: erlenmeyer, balão ou béquer, com líquido colorido."""
    sl = rng.choice(("GlossBlue", "Accent", "GlossRed", "Livery", "ScreenLine"))
    k = rng.randrange(3)
    o = (x, y)
    if k == 0:
        solid_lathe(part, [(0.0, z), (0.045, z), (0.014, z + 0.10), (0.014, z + 0.14), (0.018, z + 0.145)], "GlossWhite", 18, o)
        solid_lathe(part, [(0.0455, z + 0.002), (0.030, z + 0.052)], sl, 18, o)
    elif k == 1:
        car.put_ball(part, (x, y, z + 0.055), (0.045, 0.045, 0.045), sl, seg=16)
        solid_lathe(part, [(0.012, z + 0.095), (0.012, z + 0.16), (0.017, z + 0.165)], "GlossWhite", 14, o)
        solid_lathe(part, [(0.034, z), (0.034, z + 0.018), (0.026, z + 0.018)], "Dark", 18, o)
    else:
        solid_lathe(part, [(0.035, z), (0.035, z + 0.09), (0.038, z + 0.093)], "GlossWhite", 18, o)
        solid_lathe(part, [(0.0355, z + 0.002), (0.0355, z + 0.05)], sl, 18, o)


def lab_bench(part, w, rng, kind):
    """Bancada branca com armários. `kind`: chem (vidraria), elec (instrumentos) ou bio (microscópios)."""
    span(part, -0.36, 0.36, -w / 2, w / 2, 0.88, 0.92, "GlossBlack" if kind == "chem" else "Body")
    span(part, -0.34, 0.30, -w / 2 + 0.03, w / 2 - 0.03, 0.10, 0.88, "Body")
    span(part, -0.30, 0.24, -w / 2 + 0.06, w / 2 - 0.06, 0.0, 0.10, "Dark")
    n = max(1, round(w / 0.55))
    for k in range(n):
        y = -w / 2 + 0.03 + (w - 0.06) * (k + 0.5) / n
        span(part, 0.30, 0.312, y - (w - 0.06) / n / 2 + 0.01, y + (w - 0.06) / n / 2 - 0.01, 0.12, 0.86, "Livery" if k % 3 == 1 else "Body")
        part.tube((0.335, y - 0.09, 0.80), (0.335, y + 0.09, 0.80), 0.007, "Metal", 8, caps=True)
    z = 0.92
    for x in (-0.30,):          # prateleira alta sobre a bancada
        for y in (-w / 2 + 0.1, w / 2 - 0.1):
            part.box((x, y, z + 0.30), (0.04, 0.04, 0.60), "Metal")
        span(part, x - 0.12, x + 0.14, -w / 2 + 0.05, w / 2 - 0.05, z + 0.42, z + 0.44, "Body")
        span(part, x - 0.02, x + 0.10, -w / 2 + 0.2, w / 2 - 0.2, z + 0.405, z + 0.42, "LightPanel")
    y = -w / 2 + 0.15
    while y < w / 2 - 0.15:
        if kind == "chem":
            flask(part, rng.uniform(-0.1, 0.2), y, z, rng)
            flask(part, -0.28, y + 0.03, z + 0.44, rng)
            y += rng.uniform(0.10, 0.22)
        elif kind == "elec":
            scope(part, -0.14, y + 0.16, z, rng)
            R.rounded(part, -0.28, y + 0.14, 0.10, 0.13, 0.01, z + 0.44, z + 0.56, rng.choice(("Livery2", "Dark", "Body")), bevel=0.008)
            for k in range(3):
                part.sweep([(0.02, y + 0.06 + k * 0.05, z + 0.06), (0.10, y + 0.06 + k * 0.05, z + 0.02), (0.18, y + 0.02 + k * 0.07, z + 0.008)], [0.004] * 3, ("GlossRed", "Dark", "Accent")[k], sides=5)
            span(part, 0.12, 0.26, y + 0.02, y + 0.20, z, z + 0.006, "Livery")          # placa de circuito
            for k in range(9):
                part.box((0.14 + (k % 3) * 0.04, y + 0.05 + (k // 3) * 0.05, z + 0.011), (0.022, 0.018 + 0.012 * (k % 2), 0.010), "Dark" if k % 4 else "Metal")
            y += 0.52
        else:
            microscope(part, 0.02, y + 0.12, z)
            flask(part, -0.28, y + 0.10, z + 0.44, rng)
            put_screen(part, -0.18, y + 0.45, z, rng)
            y += 0.85


def put_screen(part, x, y, z, rng):
    at(part, Matrix.Translation((x, y, z)), lambda: R.monitor(part, 0.50, 0.30, rng.choice(("ascent", "bars", "text")), rng))


def scope(part, x, y, z, rng):
    """Osciloscópio: tela acesa, botões e a alça."""
    R.rounded(part, x, y, 0.09, 0.17, 0.012, z + 0.012, z + 0.20, "Body", bevel=0.008)
    span(part, x + 0.088, x + 0.094, y - 0.02, y + 0.155, z + 0.035, z + 0.18, "GlossBlack")

    def face():
        R.rect(part, R.flat(), -0.145, 0.01, 0.0, 0.125, "Screen", 0.0)
        a = rng.uniform(2, 5)
        R.line(part, R.flat(), [(-0.14 + 0.145 * k / 30, 0.063 + 0.04 * math.sin(a * 2 * math.pi * k / 30)) for k in range(31)], 0.004, "ScreenLine", 0.002)
        R.line(part, R.flat(), [(-0.14, 0.02), (-0.09, 0.02), (-0.09, 0.04), (-0.05, 0.04), (-0.05, 0.02), (0.0, 0.02)], 0.003, "ScreenWarm", 0.002)
    at(part, Matrix.Translation((x + 0.095, y, z + 0.045)), face)
    for k in range(6):
        c = (y - 0.06 - 0.05 * (k % 2), z + 0.05 + (k // 2) * 0.05)
        part.tube((x + 0.09, *c), (x + 0.105, *c), 0.013, "Dark", 12, caps=True)


def microscope(part, x, y, z):
    def build():
        R.rounded(part, 0.0, 0.0, 0.11, 0.08, 0.03, 0.0, 0.03, "Body", bevel=0.008)
        part.sweep([(-0.08, 0, 0.02), (-0.10, 0, 0.12), (-0.08, 0, 0.24), (-0.02, 0, 0.30)], [0.028, 0.024, 0.024, 0.030], "Body", sides=12)
        span(part, -0.05, 0.07, -0.06, 0.06, 0.12, 0.132, "Dark")
        for a in (0, 1, 2):
            p = Vector((0.0, 0, 0.26))
            part.tube(p, p + Vector((0.022 * (a - 1), 0.015 * (a - 1), -0.075)), 0.011, "Metal", 12, caps=True)
        for s in (-1, 1):
            part.tube((0.0, s * 0.028, 0.30), (0.10, s * 0.032, 0.38), 0.015, "Dark", 14, caps=True)
        part.lathe([(0.022, 0.05), (0.022, 0.06), (0.0, 0.06)], "LightPanel", 16)
        part.tube((-0.09, -0.05, 0.09), (-0.09, 0.05, 0.09), 0.018, "Dark", 14, caps=True)
    at(part, move(x, y, z), build)


def fume_hood(part, rng):
    """Capela de exaustão, com a janela guilhotina a meia altura e o duto."""
    w = 1.5
    span(part, -0.42, 0.36, -w / 2, w / 2, 0.0, 0.88, "Body")
    for s in (-1, 1):
        span(part, -0.42, 0.36, s * w / 2 - 0.04, s * w / 2 + 0.04, 0.88, 2.25, "Body")
    span(part, -0.42, -0.38, -w / 2, w / 2, 0.88, 2.25, "Livery2")
    span(part, -0.42, 0.36, -w / 2, w / 2, 2.15, 2.45, "Livery")
    span(part, -0.30, 0.20, -w / 2 + 0.1, w / 2 - 0.1, 2.135, 2.15, "LightPanel")
    span(part, 0.31, 0.33, -w / 2 + 0.05, w / 2 - 0.05, 1.62, 2.15, "Glass")
    part.box((0.335, 0, 1.62), (0.05, w - 0.1, 0.05), "Metal")
    for k in range(6):
        flask(part, rng.uniform(-0.2, 0.1), -0.5 + k * 0.2, 0.88, rng)
    part.lathe([(0.17, 2.45), (0.17, 3.4)], "Metal", 24)
    for z in (2.7, 3.1):
        solid_lathe(part, [(0.17, z), (0.19, z), (0.19, z + 0.03), (0.17, z + 0.03)], "Metal", 24)


def robot_arm(part, pose=(20.0, -35.0, 70.0, 40.0), slot="Accent", scale=1.0):
    """Braço industrial de seis eixos: base, ombro, cotovelo, punho e a garra. `pose` em graus: giro, ombro, cotovelo e punho."""
    def build():
        solid_lathe(part, [(0.0, 0.0), (0.36, 0.0), (0.36, 0.05), (0.26, 0.07), (0.24, 0.30), (0.0, 0.30)], "Dark", 36)
        for k in range(8):
            a = 2 * math.pi * k / 8 + 0.2
            solid_lathe(part, [(0.022, 0.05), (0.022, 0.075), (0.0, 0.075)], "Metal", 6, (0.32 * math.cos(a), 0.32 * math.sin(a)))

        def turret():
            solid_lathe(part, [(0.0, 0.30), (0.25, 0.30), (0.25, 0.42), (0.20, 0.46), (0.0, 0.46)], slot, 36)
            for s in (-1, 1):
                R.rounded(part, 0.06, s * 0.15, 0.16, 0.045, 0.03, 0.42, 0.78, slot, bevel=0.03)
            part.tube((0.06, -0.24, 0.68), (0.06, 0.24, 0.68), 0.12, "Dark", 28, caps=True)
            part.tube((0.06, -0.31, 0.68), (0.06, -0.20, 0.68), 0.085, "Metal", 24, caps=True)
            arm = Matrix.Translation((0.06, 0, 0.68)) @ Matrix.Rotation(math.radians(pose[1]), 4, "Y")

            def upper():
                rows = []
                for z, hx, hy in ((0.0, 0.115, 0.095), (0.18, 0.10, 0.085), (0.75, 0.075, 0.070), (0.90, 0.09, 0.085)):
                    rows.append([(hx * math.copysign(abs(math.cos(a)) ** 0.5, math.cos(a)), hy * math.copysign(abs(math.sin(a)) ** 0.5, math.sin(a)), z) for a in (2 * math.pi * k / 24 for k in range(25))])
                part.grid(rows, slot)
                span(part, 0.076, 0.094, -0.035, 0.035, 0.25, 0.68, "Body")
                part.tube((0, -0.17, 0.90), (0, 0.17, 0.90), 0.10, "Dark", 26, caps=True)
                part.tube((0, 0.17, 0.90), (0, 0.22, 0.90), 0.07, "Metal", 22, caps=True)
                elbow = Matrix.Translation((0, 0, 0.90)) @ Matrix.Rotation(math.radians(pose[2]), 4, "Y")

                def fore():
                    R.rounded(part, 0.0, 0.0, 0.10, 0.10, 0.04, -0.10, 0.16, slot, bevel=0.03)
                    solid_lathe(part, [(0.075, 0.15), (0.06, 0.70), (0.065, 0.72), (0.065, 0.78)], slot, 24)
                    part.tube((0, -0.085, 0.82), (0, 0.085, 0.82), 0.06, "Dark", 22, caps=True)
                    part.sweep([(-0.10, 0.04, -0.05), (-0.17, 0.06, 0.15), (-0.12, 0.05, 0.50), (-0.07, 0.03, 0.74)], [0.018] * 4, "Dark", sides=8)
                    wrist = Matrix.Translation((0, 0, 0.82)) @ Matrix.Rotation(math.radians(pose[3]), 4, "Y")

                    def hand():
                        solid_lathe(part, [(0.05, 0.0), (0.05, 0.12), (0.06, 0.13), (0.06, 0.16), (0.0, 0.16)], "Metal", 22)
                        for s in (-1, 1):
                            part.beam((0, s * 0.055, 0.16), (0, s * 0.070, 0.24), 0.035, "Dark", height=0.02)
                            part.beam((0, s * 0.070, 0.24), (0, s * 0.030, 0.33), 0.032, "Dark", height=0.016)
                    at(part, wrist, hand)
                at(part, elbow, fore)
            at(part, arm, upper)
        at(part, Matrix.Rotation(math.radians(pose[0]), 4, "Z"), turret)
    at(part, Matrix.Diagonal((scale, scale, scale, 1.0)), build)


def test_machine(part, rng):
    """Máquina de ensaio de tração: duas colunas, a travessa, as garras e o corpo de prova."""
    R.rounded(part, 0, 0, 0.35, 0.50, 0.03, 0.0, 0.85, "Livery2", bevel=0.02)
    for s in (-1, 1):
        part.tube((0, s * 0.34, 0.85), (0, s * 0.34, 2.45), 0.045, "Metal", 20)
    R.rounded(part, 0, 0, 0.16, 0.46, 0.04, 2.40, 2.62, "Livery", bevel=0.03)
    R.rounded(part, 0, 0, 0.14, 0.44, 0.04, 1.62, 1.80, "Livery", bevel=0.02)
    for z, d in ((0.85, 1), (1.62, -1)):
        solid_lathe(part, [(0.07, z), (0.07, z + d * 0.10), (0.04, z + d * 0.22), (0.0, z + d * 0.22)][:: d], "Metal", 24)
    solid_lathe(part, [(0.022, 1.05), (0.022, 1.12), (0.010, 1.16), (0.010, 1.32), (0.022, 1.36), (0.022, 1.42)], "Accent", 20)
    at(part, Matrix.Translation((0.22, 0.66, 0.95)), lambda: (part.box((0, 0, -0.45), (0.05, 0.05, 1.0), "Metal"), R.monitor(part, 0.42, 0.28, "ascent", rng)))
    part.tube((0.352, -0.25, 0.62), (0.375, -0.25, 0.62), 0.045, "GlossRed", 20, caps=True)


def cnc(part, rng):
    """Centro de usinagem fechado, com a janela, o painel e a torre de luzes."""
    R.rounded(part, 0, 0, 0.85, 1.25, 0.06, 0.0, 2.05, "Body", bevel=0.04)
    span(part, 0.85, 0.87, -0.95, 0.45, 0.70, 1.85, "Livery")
    span(part, 0.87, 0.885, -0.75, 0.25, 0.95, 1.70, "Glass")
    part.tube((0.91, 0.36, 1.0), (0.91, 0.36, 1.6), 0.014, "Metal", 10, caps=True)
    part.beam((0.80, 0.85, 1.75), (1.10, 0.95, 1.75), 0.06, "Dark")
    at(part, move(1.12, 0.95, 1.20, rz=-20), lambda: (span(part, -0.05, 0.0, -0.22, 0.22, 0.0, 0.55, "Dark"), at(part, Matrix.Translation((0.003, 0, 0.20)), lambda: R.screen(part, R.flat(), -0.18, 0.18, 0, 0.30, "text", rng)),
                                                       [part.box((0.006, -0.16 + (k % 6) * 0.064, 0.05 + (k // 6) * 0.05), (0.014, 0.035, 0.03), ("Body", "Accent", "GlossRed")[k % 3]) for k in range(12)]))
    for k, sl in enumerate(("ScreenLine", "Accent", "GlossRed")):
        solid_lathe(part, [(0.035, 2.20 + k * 0.07), (0.035, 2.265 + k * 0.07), (0.0, 2.265 + k * 0.07)], sl, 16, (0.6, -1.05))
    part.tube((0.6, -1.05, 2.03), (0.6, -1.05, 2.20), 0.015, "Metal", 10)


# --- Máquinas que andam e voam --------------------------------------------------------------------------------------------------

def rover(part, rng, slot="Body"):
    """Jipe-robô de seis rodas, de 2,9 m: suspensão articulada, caixa, mastro com câmeras, braço, antena e gerador."""
    wheel_x, hz = (-1.10, 0.05, 1.10), 0.27
    for s in (-1, 1):
        for x in wheel_x:
            m = Matrix.Translation((x, s * 1.15, hz)) @ Matrix.Rotation(math.radians(-90 * s), 4, "X")

            def wheel():
                part.lathe([(hz, -0.18), (hz * 1.01, 0.0), (hz, 0.18)], "Metal", 36)
                part.lathe([(hz - 0.012, 0.18), (hz - 0.012, -0.18)], "Dark", 36)
                for k in range(20):
                    part.box_matrix(Matrix.Rotation(2 * math.pi * k / 20, 4, "Z") @ Matrix.Translation((hz + 0.005, 0, 0)) @ Matrix.Rotation(0.12, 4, "X") @ Matrix.Diagonal((0.018, 0.014, 0.35, 1)), "Metal")
                for k in range(6):
                    a = 2 * math.pi * k / 6
                    part.beam((0.05 * math.cos(a), 0.05 * math.sin(a), 0.02), (hz * 0.96 * math.cos(a + 0.35), hz * 0.96 * math.sin(a + 0.35), 0.05), 0.02, "Accent", height=0.05)
                solid_lathe(part, [(0.0, 0.12), (0.075, 0.12), (0.075, -0.16), (0.0, -0.16)][::-1], "Dark", 22)
            at(part, m, wheel)
            part.tube((x, s * 1.02, hz), (x, s * 0.94, hz + 0.10), 0.035, "Metal", 12)
        bogie, rocker = Vector((-0.55, s * 0.92, 0.66)), Vector((0.10, s * 0.78, 0.98))
        for a, b in ((Vector((-1.10, s * 0.94, 0.36)), bogie), (Vector((0.05, s * 0.94, 0.36)), bogie), (bogie, rocker), (rocker, Vector((1.10, s * 0.94, 0.42)))):
            part.tube(a, b, 0.038, "GlossWhite", 14, caps=True)
        for c in (bogie, rocker):
            part.tube(c - Vector((0, 0.06, 0)), c + Vector((0, 0.06, 0)), 0.075, "Metal", 20, caps=True)
    R.rounded(part, 0.0, 0.0, 0.88, 0.62, 0.10, 0.72, 1.12, slot, bevel=0.04)
    R.rounded(part, 0.0, 0.0, 0.95, 0.72, 0.10, 1.12, 1.17, "GlossWhite", bevel=0.015)
    for k in range(3):
        R.rounded(part, -0.35 + k * 0.42, rng.uniform(-0.2, 0.25), 0.15, 0.17, 0.02, 1.17, 1.22 + 0.04 * k, ("Foil", "Dark", "Foil")[k], bevel=0.012)
    span(part, -0.88, -0.40, 0.624, 0.632, 0.80, 1.02, "Livery")
    span(part, -0.88, -0.40, -0.632, -0.624, 0.80, 1.02, "Livery")
    # gerador na traseira, com aletas
    gen = move(-1.18, 0, 1.12, ry=-60)
    at(part, gen, lambda: (solid_lathe(part, [(0.0, -0.32), (0.11, -0.32), (0.11, 0.32), (0.0, 0.32)], "Dark", 24),
                           [part.box_matrix(Matrix.Rotation(2 * math.pi * k / 8, 4, "Z") @ Matrix.Translation((0.19, 0, 0)) @ Matrix.Diagonal((0.17, 0.012, 0.6, 1)), "GlossWhite") for k in range(8)]))
    # mastro com a cabeça de câmeras
    part.tube((0.62, -0.42, 1.17), (0.62, -0.42, 1.95), 0.045, "GlossWhite", 16)
    solid_lathe(part, [(0.07, 1.17), (0.07, 1.25), (0.045, 1.28)], "Metal", 20, (0.62, -0.42))
    R.rounded(part, 0.64, -0.42, 0.10, 0.24, 0.03, 1.95, 2.13, "GlossWhite", bevel=0.02)
    for y, r, sl in ((-0.58, 0.045, "GlossBlack"), (-0.27, 0.045, "GlossBlack"), (-0.42, 0.075, "Metal")):
        part.tube((0.73, y, 2.04), (0.79, y, 2.04), r, "Dark", 22)
        part.tube((0.775, y, 2.04), (0.780, y, 2.04), r * 0.9, "GlossBlue" if sl == "Metal" else "Glass", 20, caps=True)
    # braço com a torre de instrumentos
    pts = [Vector((0.88, 0.25, 0.92)), Vector((1.45, 0.42, 1.28)), Vector((1.85, 0.20, 0.82))]
    for a, b in zip(pts, pts[1:]):
        part.tube(a, b, 0.042, "GlossWhite", 14)
    for p in pts:
        part.tube(p - Vector((0, 0.09, 0)), p + Vector((0, 0.09, 0)), 0.065, "Metal", 20, caps=True)
    at(part, move(1.90, 0.20, 0.72, ry=20), lambda: (solid_lathe(part, [(0.0, -0.12), (0.13, -0.12), (0.13, 0.04), (0.0, 0.04)], "Livery2", 24),
                                                     [part.tube((0.09 * math.cos(a), 0.09 * math.sin(a), -0.10), (0.09 * math.cos(a), 0.09 * math.sin(a), -0.24), 0.03 if k else 0.045, ("Accent", "Metal", "Dark")[k % 3], 14, caps=True) for k, a in enumerate((0.0, 1.6, 3.1, 4.7))]))
    # antenas
    part.tube((-0.55, 0.45, 1.17), (-0.55, 0.45, 1.45), 0.025, "Metal", 12)
    at(part, move(-0.55, 0.45, 1.50, ry=40, rz=30), lambda: (solid_lathe(part, [(0.0, 0.0), (0.21, 0.0), (0.21, 0.03), (0.0, 0.03)], "Livery2", 6), solid_lathe(part, [(0.0, 0.031), (0.19, 0.031)][::-1], "Accent", 6)))
    part.tube((-0.75, -0.45, 1.17), (-0.75, -0.45, 1.62), 0.030, "Dark", 14, caps=True)


def drone(part):
    """Drone de seis hélices, com a câmera embaixo."""
    R.rounded(part, 0, 0, 0.16, 0.12, 0.05, -0.04, 0.07, "Dark", bevel=0.03)
    R.rounded(part, 0, 0, 0.11, 0.08, 0.03, 0.07, 0.11, "Livery", bevel=0.02)
    for k in range(6):
        a = 2 * math.pi * (k + 0.5) / 6
        c, s = math.cos(a), math.sin(a)
        part.tube((0.10 * c, 0.10 * s, 0.03), (0.52 * c, 0.52 * s, 0.05), 0.014, "Dark", 10)
        solid_lathe(part, [(0.032, 0.02), (0.032, 0.09), (0.0, 0.10)], "Metal", 16, (0.52 * c, 0.52 * s))
        for d in (0.0, math.pi):
            part.box_matrix(Matrix.Translation((0.52 * c, 0.52 * s, 0.105)) @ Matrix.Rotation(k * 1.1 + d, 4, "Z") @ Matrix.Translation((0.10, 0, 0)) @ Matrix.Rotation(0.22, 4, "X") @ Matrix.Diagonal((0.20, 0.028, 0.004, 1)), "GlossBlack")
    for s in (-1, 1):
        part.sweep([(0.0, s * 0.10, -0.02), (0.0, s * 0.20, -0.22)], [0.009] * 2, "Dark", sides=8)
        part.tube((-0.17, s * 0.20, -0.22), (0.17, s * 0.20, -0.22), 0.010, "Dark", 10, caps=True)
    car.put_ball(part, (0.10, 0.0, -0.10), (0.055, 0.055, 0.055), "GlossBlack", seg=16)
    part.tube((0.13, 0, -0.10), (0.165, 0, -0.10), 0.022, "Glass", 14, caps=True)


def sounding_rocket(part, h=3.2, r=0.075):
    """Foguetinho de sondagem no trilho de lançamento, com a base em tripé."""
    tilt = math.radians(6)
    for k in range(3):
        a = 2 * math.pi * k / 3
        part.beam((0, 0, 0.35), (0.85 * math.cos(a), 0.85 * math.sin(a), 0.03), 0.06, "Dark")
        solid_lathe(part, [(0.10, 0.0), (0.10, 0.03), (0.0, 0.03)], "Metal", 18, (0.85 * math.cos(a), 0.85 * math.sin(a)))
    span(part, -0.30, 0.16, -0.22, 0.22, 0.42, 0.44, "Metal")

    def build():
        part.box((-0.13, 0, h * 0.55), (0.06, 0.06, h * 1.1), "Accent")
        for k in range(int(h / 0.3)):
            part.box((-0.095, 0, 0.2 + k * 0.3), (0.012, 0.075, 0.03), "Metal")
        z0 = 0.35
        part.lathe([(r, z0), (r, z0 + h * 0.62)], "GlossWhite", 32)
        part.lathe(artlib.ogive(r, z0 + h * 0.62, h * 0.17, 0.008, 18), "GlossRed", 32)
        for a, b in ((0.16, 0.20), (0.42, 0.50)):
            part.lathe([(r + 0.001, z0 + h * a), (r + 0.001, z0 + h * b)], "Livery", 32)
        part.lathe([(0.03, z0 + 0.02), (0.05, z0 - 0.06), (0.044, z0 - 0.06), (0.022, z0 + 0.02)], "Nozzle", 24)
        part.lathe([(0.0, z0), (r, z0)], "Dark", 24)
        for k in range(4):
            part.prism([(r - 0.004, z0 + 0.02), (r + 0.16, z0 - 0.04), (r + 0.16, z0 + 0.12), (r - 0.004, z0 + 0.36)], math.pi / 2 * k + math.pi / 4, 0.010, "GlossRed")
    at(part, Matrix.Translation((0, 0, 0.42)) @ Matrix.Rotation(tilt, 4, "Y"), build)
    part.sweep([(0.05, 0.02, 0.66), (0.25, 0.20, 0.35), (0.7, 0.5, 0.02), (1.6, 0.8, 0.02), (2.6, 0.5, 0.02)], [0.008] * 5, "GlossRed", sides=6)


def hopper(part, h=15.0, r=1.6):
    """O protótipo na medida pedida: o desenho é feito para 1,6 m de raio e escalado por inteiro, pernas e motores juntos."""
    k = r / 1.6
    at(part, Matrix.Diagonal((k, k, k, 1.0)), lambda: hopper_unit(part, h / k))


def hopper_unit(part, h, r=1.6):
    """Protótipo que decola e pousa em pé: casco de aço com soldas, três motores, pernas, aletas e jatos de controle."""
    z0 = 2.4
    part.lathe([(r, z0), (r, z0 + h * 0.72)], "Metal", 96)
    for k in range(int(h * 0.72 / 1.2)):
        z = z0 + 1.2 * (k + 1)
        solid_lathe(part, [(r, z - 0.02), (r + 0.012, z - 0.012), (r + 0.012, z + 0.012), (r, z + 0.02)], "Metal", 96)
    part.lathe(artlib.ogive(r, z0 + h * 0.72, h * 0.28, 0.35, 30), "Metal", 96)
    part.lathe([(0.0, z0), (r, z0)], "Dark", 72)
    part.lathe([(r + 0.006, z0 + h * 0.46), (r + 0.006, z0 + h * 0.60)], "Livery", 96)
    for k in range(3):
        a = 2 * math.pi * k / 3
        at(part, Matrix.Translation((0.72 * math.cos(a), 0.72 * math.sin(a), z0 + 0.35)) @ Matrix.Diagonal((0.72, 0.72, 0.72, 1)), lambda: engine(part, full=False))
    for k in range(6):
        a = 2 * math.pi * k / 6 + 0.3
        c, s = math.cos(a), math.sin(a)
        foot = Vector((3.1 * c, 3.1 * s, 0.10))
        part.beam((r * 0.98 * c, r * 0.98 * s, z0 + 2.6), foot + Vector((0, 0, 0.1)), 0.20, "Dark", height=0.26)
        part.tube((r * 0.98 * c, r * 0.98 * s, z0 + 0.3), foot.lerp(Vector((r * c, r * s, z0 + 2.6)), 0.35), 0.07, "Metal", 14)
        solid_lathe(part, [(0.0, 0.0), (0.42, 0.0), (0.42, 0.06), (0.16, 0.16), (0.0, 0.16)], "Dark", 28, (foot.x, foot.y))
    for s in (-1, 1):
        for zc, w, hh in ((z0 + h * 0.80, 1.3, 1.9), (z0 + 1.9, 1.7, 3.2)):
            part.prism([(r * 0.80, zc - hh / 2), (r + w, zc - hh / 2 + 0.3), (r + w, zc + hh * 0.15), (r * 0.80, zc + hh / 2)], math.pi / 2 * (1 - s), 0.16, "GlossBlack")
    for k in range(4):
        a = math.pi / 2 * k + 0.8
        R.rounded(part, (r + 0.05) * math.cos(a), (r + 0.05) * math.sin(a), 0.16, 0.16, 0.04, z0 + h * 0.64, z0 + h * 0.64 + 0.5, "Dark", bevel=0.03)


def rock(part, x, y, z, r, rng, slot="Stone"):
    """Pedra facetada e irregular."""
    k = [rng.uniform(0.7, 1.25) for _ in range(9)]

    def rad(i, a):
        return r * (0.75 + 0.18 * math.sin(a * 2 + k[0] * 6) * k[1] + 0.12 * math.sin(a * 3 + i * k[2] * 2) + 0.10 * math.sin(i * 1.7 + k[3] * 5))
    rows = []
    for i in range(6):
        t = math.pi * (0.02 + 0.56 * i / 5)
        rows.append([(x + rad(i, a) * math.sin(t) * math.cos(a), y + rad(i, a) * math.sin(t) * math.sin(a) * k[4], z - r * 0.12 + rad(i, a) * math.cos(t) * 0.72 * k[5]) for a in (2 * math.pi * j / 11 for j in range(12))])
    part.grid(rows, slot, smooth=False, colors=[[(rng.uniform(0.0, 0.6), 0.0)] * 12 for _ in rows])
