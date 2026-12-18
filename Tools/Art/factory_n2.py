"""Nível 2 da fábrica: a industrial. O barracão do nível 1 vira a oficina de aço, e entram a fábrica de tanques em dente de serra, a torre de solda, os gases,
os escritórios e o pátio de chapas. A estrutura é a de build_factory.py; aqui entra o que faz dela um lugar de trabalho."""

import math

import build_factory as FB
import build_hangar as B
import factory_params as P
import hangar_n2 as HN2
import lab_props as X
import pad_props as G
import payload_props as Y
import props as R

D = P.DECK_Z
span, put = G.span, G.put


def structure(part, level=2):
    """As construções do nível 2, com as funções de build_factory.py."""
    FB.workshop(part)
    for h in P.saw_halls(level):
        FB.saw_hall(part, h)
    for t in P.towers(level):
        FB.tower(part, t)
    attach = [P.WORKSHOP] + P.saw_halls(level)
    for b in P.blocks(level):
        B.block(part, b, B.attached_sides(b, attach), B.seeded(b.name))
    for y in P.yards(level):
        (FB.plate_yard if y.gantry else FB.container_yard)(part, y)
    FB.gas_farm(part)


def nave_life(part, n, rng):
    """Luminárias, o duto, a bandeja de cabos, as bancadas de verdade e as caixas de ferramentas de cada nave."""
    HN2.high_bays(part, n, (-8.5, 8.5))
    s = 1 if n.yc > 0 else -1
    HN2.duct(part, n.x0 + 6.0, n.x1 - 4.0, n.yc + s * (n.width / 2 - 1.2), D + 13.6, 0.45, -s)
    G.tray(part, (n.x0 + 6.0, n.yc - s * (n.width / 2 - 1.0), D + 9.0), (n.x1 - 4.0, n.yc - s * (n.width / 2 - 1.0), D + 9.0), 0.6, 6)
    for x in (-18.0, -45.0, -70.0, -95.0):
        put(part, x, n.yc + s * (n.width / 2 - 3.4), D, -90 * s, lambda: X.workbench(part, 3.0, rng))
        put(part, x + 2.4, n.yc + s * (n.width / 2 - 3.4), D, -90 * s, lambda: HN2.toolchest(part))
    for x in (-25.0, -60.0):
        for k, dy in enumerate((-1.4, 1.4)):
            put(part, x, n.yc - s * 8.5 + dy, D, 90 + 180 * k, lambda: R.console(part, rng))
    put(part, -100.0, n.yc, D, 90, lambda: Y.forklift(part))
    put(part, -36.0, n.yc - s * 6.0, D, 15, lambda: Y.scissor_lift(part, 4.2))


def build(part):
    rng = B.seeded("fabrica-industrial")
    B.slab(part, P.footprint(2), "fabrica2")
    structure(part)
    for h in P.saw_halls(2):
        for n in h.naves:
            nave_life(part, n, rng)
    w = P.WORKSHOP                      # a oficina também ganha luz e as máquinas do barracão
    HN2.high_bays(part, w, (-5.5, 5.5))
    import factory_n1 as F1             # noqa: PLC0415
    F1.roller(part, -28.0, w.yc - 6.0, rng)
    F1.lathe(part, -44.0, w.y1 - 2.0)
    F1.drill(part, -40.5, w.y1 - 1.6)
    for x, yy in ((41.0, -36.0), (41.0, 36.0), (41.0, 64.0)):
        G.flood_mast(part, x, yy, 16.0, (0.0, yy * 0.4, 4.0), 1, 4)
    for k, yy in enumerate((31.4, 32.6, 33.8)):
        put(part, 4.0, yy, D, 0, lambda: R.flag(part, 9.0, ("Livery", "Accent", "Livery2")[k], phase=0.9 * k))
    put(part, 14.0, 0.0, D, 0, lambda: HN2.tug(part))


SHOTS = [("N2", (105.0, 140.0, 95.0), (-48.0, -6.0, 6.0), 28), ("N2_torre", (52.0, -34.0, 9.0), (-15.0, -39.0, 22.0), 20, 0.8),
         ("N2_dentro", (-4.0, -14.0, 7.0), (-80.0, -16.0, 3.0), 20, 1.6), ("N2_oficina", (6.0, 47.0, 4.0), (-30.0, 48.5, 2.5), 22, 1.2)]
