"""Gera a plataforma de lançamento nos três níveis e exporta um FBX por asset em Intermediate/Art/. Aqui fica a estrutura do nível 2, a
plataforma do Kestrel 9 (pátio, fosso, mesa, torre, para-raios, propelentes e o braço umbilical); os detalhes dela estão em
launchpad_n2.py, e os níveis 1 e 3, em launchpad_n1.py e launchpad_n3.py.

    blender -b -P Tools/Art/build_launchpad.py               # só os FBX
    blender -b -P Tools/Art/build_launchpad.py -- --review   # FBX e Intermediate/Art/Imagens/revisao/base/plataforma/review_pad*.png e review_launchpad*.png

A revisão põe o Kestrel 9 na mesa, então rode build_kestrel9.py antes.
Medidas em launchpad_params.py; regras em docs/Arte/ContratoDeModelagem.md, seção Plataforma.
"""

import math
import random
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from image_paths import image_path  # noqa: E402
import artlib  # noqa: E402
import build_hangar as B  # noqa: E402
import kestrel9_params as K  # noqa: E402
import launchpad_n1  # noqa: E402
import launchpad_n2 as N2  # noqa: E402
import launchpad_n3  # noqa: E402
import launchpad_params as P  # noqa: E402
import pad_props as G  # noqa: E402
from build_kestrel9 import export  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "Intermediate" / "Art"
UP = (0.0, 0.0, 1.0)


def polar(r, deg, z=0.0):
    a = math.radians(deg)
    return (r * math.cos(a), r * math.sin(a), z)


# --- Pátio, talude, fosso e vala ------------------------------------------------------------------

def apron(part, rng):
    x0, x1 = P.APRON_X
    y0, y1 = P.APRON_Y
    hw = P.TRENCH_HALF_WIDTH
    z = P.DECK_Z
    # topo em placas, cada uma com sua variação, contornando a abertura do fosso e da vala
    rects = [(x0, x1, y0, -hw), (x0, x1, hw, y1), (x0, P.PIT_WEST_X, -hw, hw)]
    for ax, bx, ay, by in rects:
        nx = max(1, round((bx - ax) / P.APRON_TILE))
        ny = max(1, round((by - ay) / P.APRON_TILE))
        for i in range(nx):
            for j in range(ny):
                xa, xb = ax + (bx - ax) * i / nx, ax + (bx - ax) * (i + 1) / nx
                ya, yb = ay + (by - ay) * j / ny, ay + (by - ay) * (j + 1) / ny
                part.quad([(xa, ya, z), (xb, ya, z), (xb, yb, z), (xa, yb, z)], "Concrete", UP, rng.random())

    # talude 1:1 até a base, para o pátio nunca flutuar sobre o terreno
    d, zb = P.SKIRT_DEPTH, P.BASE_BOTTOM_Z
    top = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    bot = [(x0 - d, y0 - d), (x1 + d, y0 - d), (x1 + d, y1 + d), (x0 - d, y1 + d)]
    for k in range(4):
        a, b = top[k], top[(k + 1) % 4]
        c, e = bot[(k + 1) % 4], bot[k]
        mid = Vector(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, 0.0))
        out = Vector((mid.x - (x0 + x1) / 2, mid.y - (y0 + y1) / 2, 0.0)).normalized()
        part.quad([(*a, z), (*b, z), (*c, zb), (*e, zb)], "Concrete", (out.x, out.y, 0.7))
    part.quad([(*p, zb) for p in bot], "Concrete", (0, 0, -1))

    # fundo: defletor de aço em arco, depois a rampa de concreto da vala
    n_arc = 24
    xs = [P.PIT_WEST_X + (P.DEFLECTOR_CENTER_X - P.PIT_WEST_X) * (1 - math.cos(0.5 * math.pi * i / n_arc))
          for i in range(n_arc + 1)]
    xs[-1] = P.DEFLECTOR_CENTER_X
    ramp = [P.DEFLECTOR_CENTER_X + (P.TRENCH_END_X - P.DEFLECTOR_CENTER_X) * i / 8 for i in range(1, 9)]
    profile = [(x, P.deflector_z(x)) for x in xs + ramp]
    mi_metal, mi_conc = part.slot("Metal"), part.slot("Concrete")
    bm = part.bm
    left = [bm.verts.new((x, -hw, zz)) for x, zz in profile]
    right = [bm.verts.new((x, hw, zz)) for x, zz in profile]
    for i in range(len(profile) - 1):
        f = bm.faces.new([left[i], right[i], right[i + 1], left[i + 1]])
        f.normal_update()
        if f.normal.z < 0:
            f.normal_flip()
        part._finish(f, mi_metal if i < n_arc else mi_conc, i < n_arc - 1)
    # paredes do fosso e da vala, viradas para dentro
    for side in (-1, 1):
        f = bm.faces.new([bm.verts.new((x, side * hw, zz)) for x, zz in profile])
        f.normal_update()
        if f.normal.y * side > 0:
            f.normal_flip()
        part._finish(f, mi_conc, False)
    # nervuras do defletor: chapas de reforço visíveis na borda do arco
    for side in (-1, 1):
        part.box((P.PIT_WEST_X + 0.25, side * (hw - 0.25), P.DECK_Z - 0.4), (0.5, 0.5, 0.8), "Metal")
    # guarda-corpo baixo ao longo da vala
    for side in (-1, 1):
        y = side * (hw + 0.4)
        part.box(((P.PIT_WEST_X + P.TRENCH_END_X) / 2 + 3, y, P.DECK_Z + 0.35),
                 (P.TRENCH_END_X - P.PIT_WEST_X - 6, 0.3, 0.7), "Concrete")


# --- Mesa, garras e mastros da cauda --------------------------------------------------------------

def table(part):
    h, r_in = P.TABLE_HALF, P.TABLE_HOLE_RADIUS
    z1 = P.TABLE_TOP_Z
    z0 = z1 - P.TABLE_PLATE
    bm = part.bm
    mi = part.slot("Metal")
    # chapa quadrada com furo redondo: anel de quadriláteros entre o círculo e o quadrado
    n = 64
    for zz, up in ((z1, True), (z0, False)):
        inner, outer = [], []
        for j in range(n):
            a = 2 * math.pi * j / n
            c, s = math.cos(a), math.sin(a)
            k = h / max(abs(c), abs(s))
            inner.append(bm.verts.new((r_in * c, r_in * s, zz)))
            outer.append(bm.verts.new((k * c, k * s, zz)))
        for j in range(n):
            q = [inner[j], outer[j], outer[(j + 1) % n], inner[(j + 1) % n]]
            f = bm.faces.new(q if up else list(reversed(q)))
            part._finish(f, mi, False)
    # borda do furo (parede interna) e bordas externas
    part.lathe([(r_in, z1), (r_in, z0)], "Metal", n, smooth=True)
    for k in range(4):
        a = math.pi / 2 * k
        c, s = round(math.cos(a)), round(math.sin(a))
        part.box((c * h, s * h, (z0 + z1) / 2), (0.02 if c else 2 * h, 0.02 if s else 2 * h, P.TABLE_PLATE), "Metal")
    # vigas-caixão por baixo, em anel quadrado e em cruz até o furo
    zg = z0 - P.TABLE_GIRDER_DEPTH / 2
    for k in range(4):
        a = math.pi / 2 * k
        c, s = round(math.cos(a)), round(math.sin(a))
        off = h - 0.5
        part.box((c * off, s * off, zg), (1.0 if c else 2 * h, 1.0 if s else 2 * h, P.TABLE_GIRDER_DEPTH), "Metal")
        mid = (h + r_in) / 2
        part.box((c * mid, s * mid, zg), ((h - r_in) if c else 0.8, (h - r_in) if s else 0.8, P.TABLE_GIRDER_DEPTH), "Metal")
    part.lathe([(r_in + 0.6, z0), (r_in + 0.6, z0 - P.TABLE_GIRDER_DEPTH), (r_in, z0 - P.TABLE_GIRDER_DEPTH), (r_in, z0)],
               "Metal", n, smooth=False)
    # pernas de concreto, do pátio até a viga
    leg_top = z0 - P.TABLE_GIRDER_DEPTH
    for sx in (-1, 1):
        for sy in (-1, 1):
            c = P.TABLE_LEG_XY
            part.box((sx * c, sy * c, (P.DECK_Z + leg_top) / 2),
                     (P.TABLE_LEG_SIZE, P.TABLE_LEG_SIZE, leg_top - P.DECK_Z), "Concrete")
            part.box((sx * c, sy * c, leg_top + 0.05), (P.TABLE_LEG_SIZE + 0.2, P.TABLE_LEG_SIZE + 0.2, 0.1), "Metal")
    # anel de água (supressão de som) na borda do furo
    part.lathe([(r_in + 0.35, z1), (r_in + 0.55, z1 + 0.08), (r_in + 0.75, z1)], "Metal", 64)

    # garras: mandíbula sob a borda da placa térmica e poste por fora do casco
    w = P.CLAMP_WIDTH
    for deg in P.CLAMP_ANGLES_DEG:
        a = math.radians(deg)
        rj = (P.CLAMP_JAW_INNER + P.CLAMP_JAW_OUTER) / 2
        part.box(polar(rj, deg, (z1 + P.REST_Z) / 2), (P.CLAMP_JAW_OUTER - P.CLAMP_JAW_INNER, w, P.REST_Z - z1), "Dark", a)
        rp = (P.CLAMP_POST_INNER + P.CLAMP_POST_OUTER) / 2
        part.box(polar(rp, deg, (P.REST_Z + P.CLAMP_POST_TOP_Z) / 2),
                 (P.CLAMP_POST_OUTER - P.CLAMP_POST_INNER, w, P.CLAMP_POST_TOP_Z - P.REST_Z), "Metal", a)
        part.box(polar(P.CLAMP_POST_OUTER + 0.35, deg, P.REST_Z + 0.4), (0.7, w + 0.2, 0.8), "Dark", a)  # atuador

    # mastros de serviço da cauda, com a mangueira até o foguete
    for deg in P.TSM_ANGLES_DEG:
        a = math.radians(deg)
        s = P.TSM_SIZE
        part.box(polar(P.TSM_RADIUS, deg, (z1 + P.TSM_TOP_Z) / 2), (s, s, P.TSM_TOP_Z - z1), "Body", a)
        part.box(polar(P.TSM_RADIUS, deg, P.TSM_TOP_Z + 0.1), (s + 0.2, s + 0.2, 0.2), "Metal", a)
        r_face = P.TSM_RADIUS - s / 2
        for dz in (-0.25, 0.25):
            part.tube(polar(r_face, deg, P.TSM_HOSE_Z + dz), polar(P.ROCKET_CLEAR + 0.22, deg, P.TSM_HOSE_Z + dz),
                      0.12, "Dark", 12)
        part.box(polar(P.ROCKET_CLEAR + 0.1, deg, P.TSM_HOSE_Z), (0.2, 0.9, 1.0), "Metal", a)  # placa umbilical


# --- Torre ----------------------------------------------------------------------------------------

def tower(part):
    cx, hh = P.TOWER_CENTER_X, P.TOWER_HALF
    z0, z1 = P.DECK_Z, P.TOWER_TOP_Z
    leg = P.TOWER_LEG
    inset = hh - leg / 2
    corners = [(cx - inset, -inset), (cx + inset, -inset), (cx + inset, inset), (cx - inset, inset)]
    # sapata
    part.box((cx, 0, z0 + 0.3), (2 * hh + 2, 2 * hh + 2, 0.6), "Concrete")
    base = z0 + 0.6
    for x, y in corners:
        part.box((x, y, (base + z1) / 2), (leg, leg, z1 - base), "Body")
    levels = [base + (z1 - base) * k / P.TOWER_LEVELS for k in range(P.TOWER_LEVELS + 1)]
    for k, z in enumerate(levels):
        zc = min(z, z1 - P.TOWER_BEAM / 2) if k == P.TOWER_LEVELS else z
        for i in range(4):
            a, b = Vector((*corners[i], zc)), Vector((*corners[(i + 1) % 4], zc))
            if i == 1:  # recuada, como as diagonais dessa face: o braço da carenagem gira rente a ela
                a, b = a - Vector((0.18, 0, 0)), b - Vector((0.18, 0, 0))
            part.beam(a, b, P.TOWER_BEAM, "Body")
        if 0 < k < P.TOWER_LEVELS:  # o piso, sobre as vigas, com a abertura do poço do elevador
            zf, hole, xe, xw = zc + P.TOWER_BEAM / 2 + 0.05, 1.35, 3.30, 3.50
            for s in (-1, 1):
                part.box((cx + (xe - xw) / 2, s * (hole + 3.5) / 2, zf), (xe + xw, 3.5 - hole, 0.10), "Metal")
            part.box((cx - (xw + hole) / 2, 0, zf), (xw - hole, 2 * hole, 0.10), "Metal")
            part.box((cx + (xe + hole) / 2, 0, zf), (xe - hole, 2 * hole, 0.10), "Metal")
    # contraventamento em X em cada face, nível a nível
    for k in range(P.TOWER_LEVELS):
        za, zb = levels[k], levels[k + 1]
        for i in range(4):
            a, b = corners[i], corners[(i + 1) % 4]
            if i == 1:  # a face leste recua 18 cm: no fim do giro, o braço raspava nas diagonais
                a, b = (a[0] - 0.18, a[1]), (b[0] - 0.18, b[1])
            part.beam((*a, za), (*b, zb), P.TOWER_BRACE, "Body")
            part.beam((*b, za), (*a, zb), P.TOWER_BRACE, "Body")
    # teto, painéis da empresa e para-raios
    part.box((cx, 0, z1 + 0.15), (2 * hh, 2 * hh, 0.3), "Metal")
    za, zb = P.TOWER_SIGN
    for i in range(4):
        a, b = Vector((*corners[i], 0)), Vector((*corners[(i + 1) % 4], 0))
        mid = (a + b) / 2
        out = Vector((mid.x - cx, mid.y, 0)).normalized()
        c = mid + out * (leg / 2 + 0.06)
        size = ((0.12, 2 * inset - leg, zb - za) if abs(out.x) > 0.5 else (2 * inset - leg, 0.12, zb - za))
        part.box((c.x, c.y, (za + zb) / 2), size, "Livery")
    mx, my = cx - 2.8, -2.6     # fora da casa de máquinas do elevador, que fica no meio
    part.lathe([(0.0, z1 + 0.3), (0.55, z1 + 0.3), (0.55, z1 + 0.38), (0.30, z1 + 0.38), (0.08, P.TOWER_MAST_TOP_Z), (0.0, P.TOWER_MAST_TOP_Z)],
               "Metal", 16, offset=(mx, my), smooth=False)
    part.box((mx, my, P.TOWER_MAST_TOP_Z - 0.02), (0.46, 0.46, 0.05), "Metal")
    G.lamp(part, mx, my, P.TOWER_MAST_TOP_Z + 0.12, 0.26)
    for sx in (-1, 1):
        for sy in (-1, 1):
            G.lamp(part, cx + sx * 3.45, sy * 3.45, z1 + 0.42, 0.24)
    # dobradiças dos braços na face leste
    for z in (P.ARM_S2_Z, P.ARM_FAIRING_Z):
        part.box((P.TOWER_FACE_X - 0.35, 0, z), (0.7, 1.0, P.ARM_HEIGHT + 0.8), "Metal")
        part.beam((P.TOWER_FACE_X - 0.35, -inset, z + 1.3), (P.TOWER_FACE_X - 0.35, inset, z + 1.3), 0.35, "Metal")
        part.beam((P.TOWER_FACE_X - 0.35, -inset, z - 1.3), (P.TOWER_FACE_X - 0.35, inset, z - 1.3), 0.35, "Metal")


# --- Para-raios, propelentes, canos e câmeras -----------------------------------------------------

def lightning(part):
    z0 = P.DECK_Z
    tops = []
    for x, y in P.LIGHTNING_MASTS:
        part.box((x, y, z0 + 0.4), (3.0, 3.0, 0.8), "Concrete")
        part.lathe([(0.0, z0 + 0.8), (P.LIGHTNING_BASE_RADIUS, z0 + 0.8),
                    (P.LIGHTNING_TOP_RADIUS, P.LIGHTNING_TOP_Z), (0.0, P.LIGHTNING_TOP_Z)], "Body", 24, offset=(x, y))
        # faixas de sinalização aérea
        for k in range(1, 7, 2):
            za = z0 + 0.8 + P.LIGHTNING_HEIGHT * k / 7
            zb = z0 + 0.8 + P.LIGHTNING_HEIGHT * (k + 1) / 7
            ra = P.LIGHTNING_BASE_RADIUS + (P.LIGHTNING_TOP_RADIUS - P.LIGHTNING_BASE_RADIUS) * (za - z0) / P.LIGHTNING_HEIGHT + 0.01
            rb = P.LIGHTNING_BASE_RADIUS + (P.LIGHTNING_TOP_RADIUS - P.LIGHTNING_BASE_RADIUS) * (zb - z0) / P.LIGHTNING_HEIGHT + 0.01
            part.lathe([(ra, za), (rb, zb)], "Livery", 24, offset=(x, y))
        G.lamp(part, x, y, P.LIGHTNING_TOP_Z + 0.143, 0.33)
        zm = z0 + P.LIGHTNING_HEIGHT / 2        # a do meio, num suporte preso ao mastro
        part.box((x + 0.75, y, zm - 0.14), (0.60, 0.34, 0.05), "Metal")
        part.beam((x + 0.52, y, zm - 0.60), (x + 0.98, y, zm - 0.16), 0.06, "Metal")
        G.lamp(part, x + 0.85, y, zm, 0.22)
        tops.append(Vector((x, y, P.LIGHTNING_TOP_Z - 0.5)))
    # cabos em catenária (parábola) entre mastros vizinhos
    n = 24
    for i in range(4):
        a, b = tops[i], tops[(i + 1) % 4]
        pts = [a.lerp(b, t / n) - Vector((0, 0, 4 * P.LIGHTNING_SAG * (t / n) * (1 - t / n))) for t in range(n + 1)]
        for p, q in zip(pts, pts[1:]):
            part.tube(p, q, 0.04, "Dark", 6)


def propellants(part):
    z0 = P.DECK_Z
    # esfera de oxigênio líquido sobre oito pernas
    x, y = P.LOX_SPHERE
    r, zc = P.LOX_RADIUS, P.LOX_CENTER_Z
    part.lathe([(r * math.sin(math.pi * i / 32), zc - r * math.cos(math.pi * i / 32)) for i in range(33)],
               "Body", 64, offset=(x, y))
    part.lathe([(r + 0.03, zc - 0.5), (r + 0.03, zc + 0.5)], "Livery", 64, offset=(x, y))  # faixa no equador
    for k in range(8):
        a = 2 * math.pi * (k + 0.5) / 8         # a meio passo: a linha de saída, para leste, passa entre duas pernas
        foot = (x + (r + 0.4) * math.cos(a), y + (r + 0.4) * math.sin(a), z0)
        top = (x + r * 0.97 * math.cos(a), y + r * 0.97 * math.sin(a), zc)
        part.tube(foot, top, 0.22, "Metal", 12)
        part.box((foot[0], foot[1], z0 + 0.2), (0.9, 0.9, 0.4), "Concrete")
    # tanques de querosene, horizontais, sobre selas
    for tx, ty in P.RP1_TANKS:
        a = Vector((tx - P.RP1_LENGTH / 2, ty, P.RP1_CENTER_Z))
        b = Vector((tx + P.RP1_LENGTH / 2, ty, P.RP1_CENTER_Z))
        part.tube(a, b, P.RP1_RADIUS, "Body", 48)
        for end, sign in ((a, -1), (b, 1)):  # tampos abaulados
            dome = [(P.RP1_RADIUS * math.cos(0.5 * math.pi * i / 8), 0.6 * math.sin(0.5 * math.pi * i / 8)) for i in range(9)]
            if sign < 0:
                dome = [(rr, -zz) for rr, zz in reversed(dome)]
            # +Z local do tampo vira +X; o tampo de trás tem o perfil invertido
            m = Matrix.Translation(end) @ Vector((0, 0, 1)).rotation_difference(Vector((1, 0, 0))).to_matrix().to_4x4()
            part.transformed(m, lambda d=dome: part.lathe(d, "Body", 48))
        for dx in (-P.RP1_LENGTH / 3, P.RP1_LENGTH / 3):
            part.box((tx + dx, ty, (z0 + P.RP1_CENTER_Z) / 2), (0.8, P.RP1_RADIUS * 1.6, P.RP1_CENTER_Z - z0), "Concrete")

    # linhas até a torre, no pátio, e subindo pela face leste até os braços
    pz = P.PIPE_Z
    tx = P.TOWER_CENTER_X - P.TOWER_HALF - 2.0
    face, over = P.TOWER_FACE_X - 1.1, pz + 0.45     # por dentro das vigas e do guarda-corpo; na torre, por cima da sapata e da viga de baixo
    rp1_y = (P.RP1_TANKS[0][1] + P.RP1_TANKS[1][1]) / 2
    for start, side, zt in (([(x, y, zc - r + 0.05), (x, y, pz)], 2.6, P.ARM_FAIRING_Z - 1.4), ([(P.RP1_TANKS[0][0] + 6.9, rp1_y, pz)], -2.6, P.ARM_S2_Z - 1.4)):
        line = [*start, (tx, start[-1][1], pz), (tx, side, pz), (tx + 0.42, side, pz), (tx + 0.95, side, over), (face, side, over), (face, side, zt)]
        G.bend_pipe(part, line, P.PIPE_RADIUS)
        for u in (-18.6, -12.4):                # os berços, sobre a sapata da torre
            part.box((u, side, (z0 + 0.6 + over - 0.15) / 2), (0.30, 0.36, over - 0.15 - z0 - 0.6), "Metal")
        line = line[len(start) - 1:]
        for p, q in zip(line[:2], line[1:3]):  # apoios no chão
            seg = Vector(q) - Vector(p)
            for t in range(1, max(2, int(seg.length / 6))):
                s = Vector(p) + seg * (t / max(2, int(seg.length / 6)))
                part.box((s.x, s.y, (z0 + pz - P.PIPE_RADIUS * 0.7) / 2), (0.5, 0.5, pz - z0 - P.PIPE_RADIUS * 0.7), "Concrete")


def cameras(part):
    """Os abrigos das câmeras: num poste no pátio e na mesa, e num braço preso ao pilar da torre."""
    for name, p in P.CAMERAS.items():
        G.camera_post(part, name, p, base=P.DECK_Z if name.startswith("Camera_Deck") else P.TABLE_TOP_Z if name == "Camera_Table" else None)
        if name == "Camera_Tower":
            x, y, z = p
            part.beam((P.TOWER_FACE_X - 0.05, y + 0.35, z - 0.23), (x, y, z - 0.23), 0.16, "Metal", height=0.08)
            part.box((x, y, z - 0.20), (0.24, 0.24, 0.08), "Metal")


def pad_part():
    part = artlib.Part("SM_LaunchPad")
    rng = random.Random(17)
    apron(part, rng)
    table(part)
    tower(part)
    lightning(part)
    propellants(part)
    N2.detail(part)
    cameras(part)
    return part


def finish_pad(part):
    obj = part.build(mirror_y=K.FBX_MIRROR_Y)
    m = K.FBX_MIRROR_Y
    artlib.socket(obj, "Vehicle", (0.0, 0.0, 0.0), m)
    artlib.socket(obj, "Arm_S2", (P.TOWER_FACE_X, 0.0, P.ARM_S2_Z), m)
    artlib.socket(obj, "Arm_Fairing", (P.TOWER_FACE_X, 0.0, P.ARM_FAIRING_Z), m)
    artlib.socket(obj, "Plume", (0.0, 0.0, P.PLUME_Z), m)
    artlib.socket(obj, "Trench_Exit", (P.TRENCH_END_X, 0.0, P.DECK_Z), m)
    for name, loc in P.CAMERAS.items():
        artlib.socket(obj, name, loc, m)
    return obj


def arm_part():
    """Braço umbilical: treliça em caixa, do pivô (x = 0, na dobradiça) até a placa em x = ARM_LENGTH."""
    part = artlib.Part("SM_LaunchPad_Arm")
    L, hw, hh = P.ARM_LENGTH, P.ARM_WIDTH / 2, P.ARM_HEIGHT / 2
    c = 0.18
    x0, x1 = 0.55, L - 0.40
    part.tube((0.25, 0, -hh - 0.1), (0.25, 0, hh + 0.1), 0.25, "Metal", 20, caps=True)  # dobradiça
    part.box((0.45, 0, 0), (0.25, 2 * hw + 0.1, 2 * hh), "Metal")
    chords = [(y, z) for y in (-hw + c / 2, hw - c / 2) for z in (-hh + c / 2, hh - c / 2)]
    for y, z in chords:
        part.beam((x0 - 0.1, y, z), (x1 + 0.1, y, z), c, "Body")
    n = max(2, round((x1 - x0) / 1.0))
    xs = [x0 + (x1 - x0) * i / n for i in range(n + 1)]
    for i, x in enumerate(xs):
        for y in (-hw + c / 2, hw - c / 2):
            part.beam((x, y, -hh + c), (x, y, hh - c), 0.12, "Body")
        part.beam((x, -hw + c, hh - c / 2), (x, hw - c, hh - c / 2), 0.12, "Body")
        if i < n:
            xn = xs[i + 1]
            for y in (-hw + c / 2, hw - c / 2):
                a, b = ((x, y, -hh + c), (xn, y, hh - c)) if i % 2 == 0 else ((x, y, hh - c), (xn, y, -hh + c))
                part.beam(a, b, 0.10, "Body")
    # passarela com guarda-corpo, faixa da empresa nas laterais
    part.box(((x0 + x1) / 2, 0, -hh + 0.05), (x1 - x0, 2 * hw - 0.1, 0.06), "Metal")
    for y in (-hw + 0.027, hw - 0.027):
        part.box((x0 + 1.6, y, 0), (2.2, 0.02, 0.5), "Livery")
    # mangueiras e a placa umbilical na ponta
    for y in (-0.3, 0.0, 0.3):
        part.tube((x0, y, 0.25), (x1, y, 0.25), 0.09, "Dark", 12)
    part.box((L - 0.2, 0, 0.1), (0.40, 1.2, 1.4), "Metal")
    part.box((L - 0.03, 0, 0.1), (0.06, 0.9, 1.1), "Dark")
    N2.arm_detail(part, xs)
    return part


# --- Verificação no Blender -----------------------------------------------------------------------

def clearance(pad, arm):
    """Nenhum vértice da plataforma ou dos braços conectados invade o foguete na mesa."""
    pts = [v.co.copy() for v in pad.data.vertices]
    for child in pad.children:
        if "SOCKET_Arm_" in child.name:
            m = Matrix.Translation(child.location)
            pts += [m @ v.co for v in arm.data.vertices]
    worst = []
    for p in pts:
        r = math.hypot(p.x, p.y)
        if P.REST_Z + 1e-4 < p.z <= P.ROCKET_HEIGHT + 0.5 and r < P.ROCKET_CLEAR - 1e-4:
            worst.append(("casco", p))
        elif -1.0 < p.z <= P.REST_Z - 0.25 and r < P.ENGINE_KEEPOUT:
            worst.append(("motores", p))
    tip = min(math.hypot(p.x, p.y) for p in pts if P.REST_Z < p.z < P.ROCKET_HEIGHT)
    print(f"folga: ponto mais perto do eixo acima da placa térmica a {tip:.3f} m (casco {P.ROCKET_CLEAR:.2f} m)")
    if worst:
        what, p = worst[0]
        raise SystemExit(f"{len(worst)} vértice(s) da plataforma dentro do foguete ({what}), ex. {tuple(round(c, 2) for c in p)}")


# --- Revisão --------------------------------------------------------------------------------------

def review(pad, arm, shots=()):
    scene = bpy.context.scene
    from build_mirante1 import place  # noqa: PLC0415

    place(pad, Matrix())
    for child in pad.children:
        if "SOCKET_Arm_" in child.name:
            place(arm, Matrix.Translation(child.location))
    pad.hide_render = arm.hide_render = True

    def at(x, y, z):  # coordenadas da Unreal para o Blender (Y espelhado)
        return Vector((x, -y if K.FBX_MIRROR_Y else y, z))

    # o Kestrel 9 montado na mesa
    stack = (("SM_Kestrel9_Stage1", 0.0), ("SM_Kestrel9_Stage2", K.STAGE1_LENGTH),
             ("SM_Kestrel9_Fairing_A", K.STAGE1_LENGTH + K.STAGE2_LENGTH),
             ("SM_Kestrel9_Fairing_B", K.STAGE1_LENGTH + K.STAGE2_LENGTH))
    for name, z in stack:
        bpy.ops.import_scene.fbx(filepath=str(OUT / f"{name}.fbx"))
        for o in bpy.context.selected_objects:
            if o.type == "MESH":
                o.location.z += z
                if "Stage" in name:
                    engine = "SM_Harrier1" if name.endswith("1") else "SM_Harrier1Vac"
                    bpy.ops.import_scene.fbx(filepath=str(OUT / f"{engine}.fbx"))
                    eng = [e for e in bpy.context.selected_objects if e.type == "MESH"][0]
                    for e in bpy.context.selected_objects:
                        if e.type == "EMPTY":
                            e.hide_render = True
                    eng.hide_render = True
                    sockets = [c for c in o.children if c.name.startswith("SOCKET_Engine")]
                    bpy.context.view_layer.update()
                    for s in sockets:
                        place(eng, Matrix.Translation(s.matrix_world.translation) @ eng.matrix_world)
            if o.type == "EMPTY":
                o.hide_render = True

    # terreno provisório 2 m abaixo do pátio, vazado onde o talude o atravessa: mostra o talude sem
    # cobrir o fosso
    zg, d, far = P.DECK_Z - 2.0, 2.0, 600.0
    x0, x1 = P.APRON_X[0] - d, P.APRON_X[1] + d
    y0, y1 = P.APRON_Y[0] - d, P.APRON_Y[1] + d
    verts, faces = [], []
    for ax, bx, ay, by in ((-far, far, -far, y0), (-far, far, y1, far), (-far, x0, y0, y1), (x1, far, y0, y1)):
        i = len(verts)
        verts += [at(ax, ay, zg), at(bx, ay, zg), at(bx, by, zg), at(ax, by, zg)]
        faces.append((i, i + 1, i + 2, i + 3))
    mesh = bpy.data.meshes.new("Ground")
    mesh.from_pydata(verts, [], faces)
    ground = bpy.data.objects.new("Ground", mesh)
    scene.collection.objects.link(ground)
    gm = bpy.data.materials.new("Ground")
    gm.use_nodes = True
    gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.16, 0.22, 0.10, 1)
    gm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.95
    ground.data.materials.append(gm)

    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy = 4.0
    sun.data.angle = math.radians(1.5)
    sun.rotation_euler = (math.radians(48), 0, math.radians(-140))
    scene.collection.objects.link(sun)
    world = bpy.data.worlds.new("World")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.45, 0.60, 0.85, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.9
    scene.world = world

    artlib.review_render(scene, 40)
    if "--rascunho" in sys.argv:                # um quarto dos pontos e poucas amostras, para corrigir sem esperar
        scene.render.resolution_percentage, scene.cycles.samples = 100, 16
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = "AgX"
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    scene.collection.objects.link(cam)
    scene.camera = cam

    def shoot(path, location, target, lens):
        if shots and path.stem.replace("review_pad", "N2") not in shots:
            return
        cam.location = at(*location)
        cam.rotation_euler = (at(*target) - cam.location).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = lens
        cam.data.clip_start = 0.1
        cam.data.clip_end = 2000
        scene.render.resolution_x, scene.render.resolution_y = 1600, 1000
        path = image_path(path)
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        print("revisão:", path)

    shoot(OUT / "review_pad_wide.png", (95.0, 80.0, 45.0), (-2.0, 0.0, 22.0), 24)
    shoot(OUT / "review_pad_table.png", (13.0, 9.0, 5.0), (0.0, 0.0, 2.5), 24)
    shoot(OUT / "review_pad_arms.png", (6.0, 22.0, 58.0), (-5.0, 0.0, 52.0), 30)
    shoot(OUT / "review_pad_top.png", (60.0, -35.0, 140.0), (5.0, 0.0, -2.0), 26)
    shoot(OUT / "review_pad_trench.png", (44.0, 3.0, 5.0), (0.0, 0.0, -3.0), 26)
    shoot(OUT / "review_pad_tanks.png", (-56.0, -38.0, 17.0), (-25.0, -3.0, 4.0), 26)
    shoot(OUT / "review_pad_tower.png", (0.0, 27.0, 5.0), (-13.0, 4.0, 13.0), 22)
    shoot(OUT / "review_pad_roof.png", (10.0, -18.0, 84.0), (-14.0, 0.0, 70.0), 26)
    shoot(OUT / "review_pad_escada.png", (-3.0, 17.0, 15.0), (-14.0, 5.0, 11.5), 30)
    shoot(OUT / "review_pad_escada_pe.png", (-24.0, 16.0, 4.5), (-15.0, 6.0, 2.0), 28)
    shoot(OUT / "review_pad_piso.png", (-4.5, 6.5, 21.5), (-13.0, 0.5, 19.5), 24)
    shoot(OUT / "review_pad_linhas.png", (-4.0, -7.0, 44.5), (-11.0, -1.0, 45.0), 28)
    shoot(OUT / "review_pad_mesa_escada.png", (12.5, 11.5, 4.8), (7.6, 6.3, 1.8), 32)
    shoot(OUT / "review_pad_leitos.png", (-13.0, -9.5, 5.0), (-8.5, -3.2, 2.0), 28)
    shoot(OUT / "review_pad_esfera.png", (-14.0, 27.0, 6.5), (-28.0, 17.0, 6.5), 26)
    shoot(OUT / "review_pad_esfera_topo.png", (-35.5, 9.0, 17.0), (-29.0, 17.0, 12.0), 35)
    shoot(OUT / "review_pad_casa.png", (-21.5, -7.5, 4.6), (-30.5, -0.8, 1.9), 24)
    shoot(OUT / "review_pad_casa_porta.png", (-24.6, -4.6, 2.6), (-30.5, -2.6, 1.8), 24)
    shoot(OUT / "review_pad_casa_tras.png", (-45.5, 9.5, 5.5), (-36.5, -0.5, 2.0), 26)
    shoot(OUT / "review_pad_trafo.png", (-28.6, -11.0, 3.6), (-34.4, -9.0, 1.4), 26)
    shoot(OUT / "review_pad_canos.png", (-20.5, 21.5, 3.2), (-26.5, 16.0, 1.2), 26)
    shoot(OUT / "review_pad_canos_torre.png", (-22.0, 8.5, 3.4), (-17.5, 1.5, 1.2), 26)
    shoot(OUT / "review_pad_canos_rp1.png", (-17.0, -13.0, 3.4), (-21.5, -18.5, 1.0), 26)
    shoot(OUT / "review_pad_adutora.png", (11.5, -15.5, 4.2), (5.5, -9.0, 1.2), 28)
    shoot(OUT / "review_pad_teto.png", (-24.0, 11.0, 78.0), (-14.0, 0.0, 73.0), 28)
    shoot(OUT / "review_pad_mastro.png", (-24.5, -22.0, 12.5), (-33.5, -29.0, 8.0), 30)
    shoot(OUT / "review_pad_topo_torre.png", (-3.0, 9.0, 72.0), (-10.0, 2.5, 70.0), 30)


def report(obj, export_it):
    lo = [min(v.co[i] for v in obj.data.vertices) for i in range(3)]
    hi = [max(v.co[i] for v in obj.data.vertices) for i in range(3)]
    print(f"{obj.name:24s} tri={artlib.triangle_count(obj):8d}  min={[round(c, 3) for c in lo]} max={[round(c, 3) for c in hi]}  slots={[m.name for m in obj.data.materials]}")
    if export_it:
        print("  ->", export(obj))
    for child in obj.children:
        child.name = f"{obj.name}:{child.name}"
    return obj


def build_other(mod, export_it):
    """Os níveis 1 e 3: a parte fixa com os sockets e as peças móveis, conferidas uma contra a outra antes de exportar."""
    part = mod.build()
    pieces = {name: make() for name, make in mod.PIECES.items()}
    mod.check(part, pieces)
    m = K.FBX_MIRROR_Y
    obj = part.build(mirror_y=m)
    for name, loc in mod.P.sockets.items():
        artlib.socket(obj, name, loc, m)
    return report(obj, export_it), {name: report(q.build(mirror_y=m), export_it) for name, q in pieces.items()}


def review_other(mod, obj, pieces, shots):
    """As peças nos sockets e o foguete de projeto em pé, uma maquete só para as imagens."""
    shoot = B.review_scene([obj, *pieces.values()], sun_yaw=-40.0)
    x0, x1, y0, y1 = mod.P.foot         # o chão da cena, vazado sob o pátio, para não tampar o fosso
    ground, far = bpy.data.objects["Ground"], 2000.0
    mesh = bpy.data.meshes.new("Vazado")
    verts = [B.at(x, y, 0.0) for ax, bx, ay, by in ((-far, far, -far, y0), (-far, far, y1, far), (-far, x0, y0, y1), (x1, far, y0, y1)) for x, y in ((ax, ay), (bx, ay), (bx, by), (ax, by))]
    mesh.from_pydata(verts, [], [tuple(range(4 * k, 4 * k + 4)) for k in range(4)])
    mesh.materials.append(ground.data.materials[0])
    ground.data = mesh
    mock = mod.mock_rocket(artlib.Part("Maquete")).build(mirror_y=K.FBX_MIRROR_Y)
    obj.hide_render = False
    posted = []
    for sock, name, turn in mod.POSTED:
        o = bpy.data.objects.new(f"Posto_{sock}", pieces[name].data)
        o.matrix_world = Matrix.Translation(B.at(*mod.P.sockets[sock])) @ Matrix.Rotation(math.radians(turn), 4, "Z")
        bpy.context.scene.collection.objects.link(o)
        posted.append(o)
    for name, *view in mod.SHOTS:
        if not shots or name in shots:
            shoot(OUT / f"review_launchpad_{name}.png", *view)
    for o in [obj, mock, *posted]:
        o.hide_render = True


def main():
    """`--nivel=1,3` gera só esses níveis; `--shots=N1,N3_mesa` renderiza só essas imagens."""
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    opt = lambda key: [v for a in args if a.startswith(key) for v in a[len(key):].split(",")]  # noqa: E731
    levels, shots = opt("--nivel=") or ["1", "2", "3"], opt("--shots=")
    export_it = "--no-export" not in args
    OUT.mkdir(parents=True, exist_ok=True)
    for level in levels:
        artlib.reset_scene()
        if level == "2":
            parts = (pad_part(), arm_part())
            N2.check(*parts)
            built = [report(o, export_it) for o in (finish_pad(parts[0]), parts[1].build(mirror_y=K.FBX_MIRROR_Y))]
            clearance(*built)
            if "--review" in args:
                review(*built, shots)
            continue
        mod = {"1": launchpad_n1, "3": launchpad_n3}[level]
        obj, pieces = build_other(mod, export_it)
        if "--review" in args:
            review_other(mod, obj, pieces, shots)


if __name__ == "__main__":
    main()
