"""Os prédios baixos da plataforma de nível 3, para os geradores que rodam dentro do Blender: fachada ventilada de placas brancas, com os vãos de verdade,
vidro recuado entre montantes, porta de correr, passagens de cano com flange, cobertura solar sobre estrutura e baterias em gabinetes.

Nas fachadas, `f(u, out, z)` devolve o ponto: `u` corre ao longo da parede, e `out` é quanto a peça sai da face das placas.
"""

import math

from mathutils import Vector

import build_teststand as T
import container_props as CT
import props as R
from lab_props import solid_lathe

span = T.span
WALL = 0.18                     # da face das placas ao fundo escuro dos vãos


def faces(x0, x1, y0, y1):
    """As quatro fachadas de um retângulo: leste, oeste, sul e norte."""
    return {"E": lambda u, o, z: (x1 + o, u, z), "W": lambda u, o, z: (x0 - o, u, z), "S": lambda u, o, z: (u, y1 + o, z), "N": lambda u, o, z: (u, y0 - o, z)}


def raised(f, d):
    """A mesma fachada, `d` metros para fora: para peças que no contêiner ficam embutidas na chapa."""
    return lambda u, o, z: f(u, o + d, z)


def facade(part, f, us, zs, holes=(), slot="Body"):
    """As placas entre as linhas `us` e `zs`, com a junta escura atrás. `holes`: [(u0, u1, z0, z1)], alinhados às linhas."""
    for a, b in zip(us, us[1:]):
        for c, d in zip(zs, zs[1:]):
            m, n = (a + b) / 2, (c + d) / 2
            if any(h[0] < m < h[1] and h[2] < n < h[3] for h in holes):
                continue
            # nas pontas, o fundo recua: na quina, ele ficava no mesmo plano das placas da outra fachada, e aparecia uma risca preta
            CT.box(part, f, a + (0.055 if a == us[0] else 0.0), b - (0.055 if b == us[-1] else 0.0), -WALL, -0.045, c, d, "Dark")
            CT.box(part, f, a + 0.012, b - 0.012, -0.060, 0.0, c + 0.012, d - 0.012, slot)


def frame(part, f, u0, u1, z0, z1, w=0.07, slot="Metal"):
    for a, b, c, d in ((u0, u0 + w, z0, z1), (u1 - w, u1, z0, z1), (u0, u1, z0, z0 + w), (u0, u1, z1 - w, z1)):
        CT.box(part, f, a, b, -WALL, 0.02, c, d, slot)
    CT.box(part, f, u0, u1, -WALL - 0.02, -WALL + 0.01, z0, z1, "Dark")


def glazing(part, f, u0, u1, z0, z1, n, transom=None):
    """Vidro recuado 11 cm, com `n` panos entre montantes, a travessa e a pingadeira."""
    frame(part, f, u0, u1, z0, z1)
    CT.box(part, f, u0 + 0.06, u1 - 0.06, -0.125, -0.110, z0 + 0.06, z1 - 0.06, "Glass")
    for k in range(1, n):
        u = u0 + (u1 - u0) * k / n
        CT.box(part, f, u - 0.03, u + 0.03, -0.15, -0.02, z0 + 0.05, z1 - 0.05, "Metal")
    if transom:
        CT.box(part, f, u0 + 0.05, u1 - 0.05, -0.15, -0.03, transom - 0.025, transom + 0.025, "Metal")
    CT.box(part, f, u0 - 0.02, u1 + 0.02, -0.02, 0.10, z0 - 0.03, z0 + 0.01, "Metal")


def sliding_door(part, f, u0, u1, z0, z1):
    """Porta automática: duas folhas de vidro em trilhos diferentes, a caixa do motor com o sensor, a soleira e a luz."""
    frame(part, f, u0, u1, z0, z1, 0.08)
    top, mid = z1 - 0.34, (u0 + u1) / 2
    CT.box(part, f, u0 + 0.07, u1 - 0.07, -0.16, 0.00, top, z1 - 0.07, "Body")
    CT.box(part, f, u0 + 0.20, u1 - 0.20, -0.01, 0.006, top + 0.02, top + 0.05, "LightPanel")
    CT.box(part, f, mid - 0.07, mid + 0.07, -0.01, 0.045, top + 0.09, top + 0.17, "Dark")
    CT.box(part, f, u0, u1, -0.12, 0.14, z0 - 0.02, z0 + 0.02, "Metal")
    for a, b, o in ((u0 + 0.07, mid + 0.04, -0.070), (mid - 0.04, u1 - 0.07, -0.115)):
        for c, d, e, g in ((a, a + 0.06, z0, top), (b - 0.06, b, z0, top), (a, b, z0, z0 + 0.14), (a, b, top - 0.06, top + 0.01)):
            CT.box(part, f, c, d, o - 0.040, o, e, g, "Metal")
        CT.box(part, f, a + 0.05, b - 0.05, o - 0.026, o - 0.014, z0 + 0.13, top - 0.05, "Glass")
        CT.box(part, f, a + 0.06, b - 0.06, o - 0.015, o - 0.011, z0 + 1.30, z0 + 1.36, "Livery")      # a faixa que avisa do vidro
    u = u1 + 0.16                               # o leitor de crachá
    CT.box(part, f, u - 0.05, u + 0.05, -0.01, 0.035, z0 + 1.10, z0 + 1.28, "Dark")
    CT.box(part, f, u - 0.03, u + 0.03, 0.03, 0.040, z0 + 1.21, z0 + 1.25, "ScreenLine")


def sleeve(part, f, u, z, r):
    """A passagem de um cano pela parede: a chapa quadrada, o anel e os parafusos."""
    s = r * 1.75
    CT.box(part, f, u - s, u + s, -0.02, 0.03, z - s, z + s, "Metal")
    CT.rod(part, f, (u, 0.02, z), (u, 0.10, z), r * 1.38, "Metal", 28)
    for a in (-1, 1):
        for b in (-1, 1):
            CT.rod(part, f, (u + a * s * 0.84, 0.02, z + b * s * 0.84), (u + a * s * 0.84, 0.05, z + b * s * 0.84), 0.022, "Dark", 6)


def solar_roof(part, x0, x1, y0, y1, deck, nx, ny, tilt=0.35, low=0.18):
    """Fileiras de placas solares com a estrutura que as prende na cobertura, em z = `deck`."""
    from build_depot import solar
    solar(part, x0, x1, y0, y1, deck + low, nx, ny, tilt, deck)


def roof(part, x0, x1, y0, y1, z, over=0.6):
    """A cobertura: a laje fina em balanço, a testeira na cor da empresa, a linha de luz embaixo do beiral e o rufo."""
    span(part, x0 - over, x1 + over, y0 - over, y1 + over, z, z + 0.12, "Body")
    for a, b, c, d in ((x0 - over - 0.04, x1 + over + 0.04, y0 - over - 0.04, y0 - over + 0.04), (x0 - over - 0.04, x1 + over + 0.04, y1 + over - 0.04, y1 + over + 0.04),
                       (x0 - over - 0.04, x0 - over + 0.04, y0 - over, y1 + over), (x1 + over - 0.04, x1 + over + 0.04, y0 - over, y1 + over)):
        span(part, a, b, c, d, z - 0.10, z + 0.34, "Livery")
    e = over - 0.22
    for a, b, c, d in ((x0 - e, x1 + e, y0 - e - 0.05, y0 - e + 0.05), (x0 - e, x1 + e, y1 + e - 0.05, y1 + e + 0.05)):
        span(part, a, b, c, d, z - 0.025, z + 0.01, "LightPanel")


def rooftop_unit(part, x, y, z):
    """Unidade de ar da cobertura: a base, o corpo, dois ventiladores com grade e a grelha lateral."""
    for s in (-1, 1):
        span(part, x - 1.1, x + 1.1, y + s * 0.55 - 0.06, y + s * 0.55 + 0.06, z, z + 0.16, "Metal")
    R.rounded(part, x, y, 1.2, 0.80, 0.06, z + 0.15, z + 1.15, "Livery2", bevel=0.03)
    for dx in (-0.56, 0.56):
        solid_lathe(part, [(0.46, z + 1.14), (0.46, z + 1.24), (0.42, z + 1.24), (0.42, z + 1.18), (0.0, z + 1.18)], "Dark", 28, (x + dx, y))
        for k in range(4):
            part.box((x + dx, y, z + 1.225), (0.86, 0.025, 0.012), "Metal", rotation_z=math.pi * k / 4)
    for s in (-1, 1):
        for k in range(8):
            part.box((x, y + s * 0.805, z + 0.36 + k * 0.075), (1.8, 0.03, 0.03), "Dark")


def battery(part, x, y, z):
    """Um gabinete de baterias de 3,8 × 2,4 m, com quatro portas, grelhas, trincos, a luz de estado e os olhais; as portas olham para +Y."""
    span(part, x - 2.0, x + 2.0, y - 1.3, y + 1.3, z, z + 0.20, "Concrete")
    for s in (-1, 1):
        span(part, x - 1.85, x + 1.85, y + s * 0.95 - 0.08, y + s * 0.95 + 0.08, z + 0.19, z + 0.30, "Metal")
    R.rounded(part, x, y, 1.90, 1.12, 0.05, z + 0.30, z + 2.75, "Body", bevel=0.03)
    f = lambda u, o, zz: (x + u, y + 1.12 + o, zz)  # noqa: E731
    CT.box(part, f, -1.84, 1.84, -0.01, 0.012, z + 0.38, z + 2.62, "Dark")
    for k in range(4):
        a = -1.82 + k * 0.91
        CT.box(part, f, a + 0.012, a + 0.898, 0.0, 0.045, z + 0.40, z + 2.42, "Body")
        for j in range(9):
            CT.box(part, f, a + 0.14, a + 0.77, 0.04, 0.056, z + 0.56 + j * 0.05, z + 0.585 + j * 0.05, "Dark")
        u = a + (0.80 if k % 2 == 0 else 0.11)
        CT.box(part, f, u - 0.02, u + 0.02, 0.04, 0.085, z + 1.30, z + 1.56, "Metal")
        for zz in (0.60, 2.20):
            CT.rod(part, f, (a + (0.03 if k % 2 == 0 else 0.88), 0.048, z + zz - 0.07), (a + (0.03 if k % 2 == 0 else 0.88), 0.048, z + zz + 0.07), 0.014, "Metal")
    CT.box(part, f, -1.80, 1.80, 0.0, 0.030, z + 2.46, z + 2.60, "Livery")
    CT.box(part, f, -1.70, 1.70, 0.028, 0.034, z + 2.515, z + 2.545, "ScreenLine")
    CT.box(part, f, -1.60, -1.40, 0.04, 0.050, z + 1.80, z + 2.00, "Accent")
    for sx in (-1, 1):
        for sy in (-1, 1):
            part.box((x + sx * 1.70, y + sy * 0.92, z + 2.79), (0.10, 0.03, 0.10), "Metal")
    for k in range(3):                          # os eletrodutos, das costas para o chão
        u = x - 0.3 + 0.3 * k
        part.sweep([(u, y - 1.08, z + 0.75), (u, y - 1.22, z + 0.75), (u, y - 1.25, z + 0.70), (u, y - 1.25, z + 0.18)], [0.035] * 4, "Metal", sides=10, cap=True)


def grid(a, b, n):
    return [a + (b - a) * k / n for k in range(n + 1)]
