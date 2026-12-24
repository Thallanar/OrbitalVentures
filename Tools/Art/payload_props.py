"""Objetos da preparação de cargas, para os geradores que rodam dentro do Blender: o Mirante-1 e a carenagem do Kestrel 9
(as mesmas malhas que voam), os técnicos de macacão, a empilhadeira, a plataforma elevatória e os veículos de carga.

Como em props.py, cada função desenha em volta da origem, com o piso em z = 0, e é posta no lugar por `props.put`.
"""

import math

import bpy
from mathutils import Matrix, Vector

import build_kestrel9
import build_mirante1
import car
import kestrel9_params as K
import lab_props as X
import mirante1_params as S
import props as R
import truck
from lab_props import at, solid_lathe
from props import span

_CACHE = {}


def source(name):
    """A malha original de uma peça de voo, gerada uma vez pelo gerador dela e guardada."""
    if name not in _CACHE:
        obj = {"bus": build_mirante1.build_bus, "wing": build_mirante1.build_wing,
               "fairing_a": lambda: build_kestrel9.build_fairing_half("SRC_Fairing_A", 0.0, math.pi),
               "fairing_b": lambda: build_kestrel9.build_fairing_half("SRC_Fairing_B", math.pi, 2.0 * math.pi)}[name]()
        mesh = obj.data
        for o in list(obj.children) + [obj]:
            bpy.data.objects.remove(o)
        _CACHE[name] = mesh
    return _CACHE[name]


def merge(part, name, m):
    """Copia uma peça de voo para dentro do modelo. A malha de origem já vem espelhada em Y para a exportação: aqui ela é
    desespelhada, porque o modelo inteiro é espelhado de novo no fim."""
    mesh = source(name)
    flip = Matrix.Diagonal((1.0, -1.0 if K.FBX_MIRROR_Y else 1.0, 1.0, 1.0))
    vs = [part.bm.verts.new(m @ flip @ v.co) for v in mesh.vertices]
    uv = mesh.uv_layers[0].data
    col = mesh.color_attributes[0].data
    slots = [part.slot(mat.name.split(".")[0]) for mat in mesh.materials]
    for p in mesh.polygons:
        order = list(p.loop_indices)
        if K.FBX_MIRROR_Y:
            order.reverse()
        f = part.bm.faces.new([vs[mesh.loops[i].vertex_index] for i in order])
        f.material_index = slots[p.material_index]
        f.smooth = p.use_smooth
        for loop, i in zip(f.loops, order):
            loop[part.uv].uv = uv[i].uv
            loop[part.color] = tuple(col[i].color)


def satellite(part, m, wings="stowed"):
    """O Mirante-1, com z = 0 na interface de carga. `wings`: stowed (recolhidas), one (uma aberta, em teste) ou open."""
    merge(part, "bus", m)
    for k, yaw in enumerate((0.0, math.pi)):
        side = 1 if k == 0 else -1
        w = m @ Matrix.Translation((0, side * S.WING_HINGE_Y, S.WING_HINGE_Z)) @ Matrix.Rotation(yaw, 4, "Z")
        if wings == "stowed" or (wings == "one" and k):
            w = w @ Matrix.Rotation(math.radians(-90), 4, "X")
        merge(part, "wing", w)


def fairing(part, m, half):
    merge(part, "fairing_a" if half == "a" else "fairing_b", m)


# --- Suportes -------------------------------------------------------------------------------------------------------------

def stand(part, h=1.0, r=0.66):
    """Carrinho de integração: cone de apoio com a interface de carga no topo, em z = h, sobre rodízios."""
    for k in range(6):
        a = 2 * math.pi * k / 6
        c, s = math.cos(a), math.sin(a)
        part.beam((1.35 * c, 1.35 * s, 0.22), (r * c, r * s, h - 0.06), 0.09, "Livery", height=0.12)
        part.beam((1.35 * c, 1.35 * s, 0.22), (1.35 * math.cos(a + math.pi / 3), 1.35 * math.sin(a + math.pi / 3), 0.22), 0.09, "Livery")
        part.tube((1.35 * c - 0.025, 1.35 * s, 0.08), (1.35 * c + 0.025, 1.35 * s, 0.08), 0.08, "Dark", 18, caps=True)
        part.box((1.35 * c, 1.35 * s, 0.17), (0.10, 0.10, 0.05), "Metal")
    solid_lathe(part, [(r - 0.10, h - 0.10), (r + 0.06, h - 0.10), (r + 0.06, h), (r - 0.10, h), (r - 0.10, h - 0.10)], "Metal", 48)


def fairing_stand(part, half, scale=1.0):
    """Uma metade da carenagem em pé, com a boca para −Y (a) ou +Y (b), presa a uma torre de aço com rodas."""
    m = Matrix.Translation((0, 0, 0.7)) @ Matrix.Diagonal((scale, scale, scale, 1.0))
    fairing(part, m, half)
    s = 1 if half == "a" else -1
    r, h = K.FAIRING_DIAMETER / 2 * scale, K.FAIRING_LENGTH * scale
    y = s * (r + 0.7)
    for x in (-0.8, 0.8):
        part.box((x, y, h * 0.36 + 0.1), (0.14, 0.14, h * 0.72), "Accent")
        part.beam((x, y, h * 0.66), (x, y + s * 1.5, 0.2), 0.10, "Accent")
        part.box((x, y - s * 0.3, 0.2), (0.14, 3.8, 0.14), "Accent")
        for e in (-2.0, 1.4):
            part.tube((x - 0.04, y + s * e, 0.12), (x + 0.04, y + s * e, 0.12), 0.12, "Dark", 18, caps=True)
    for k in range(5):
        z = 1.2 + (h * 0.62) * k / 4
        part.box((0, y, z), (1.7, 0.08, 0.10), "Accent")
        if z < K.FAIRING_CYL_HEIGHT * scale + 0.5:
            for x in (-0.55, 0.55):
                part.tube((x, y, z), (x, s * math.sqrt(max(r * r - x * x, 0.01)), z), 0.045, "Metal", 12)
                solid_lathe(part, [(0.0, z - 0.09), (0.11, z - 0.09), (0.11, z + 0.09), (0.0, z + 0.09)], "Dark", 16, (x, s * (math.sqrt(r * r - x * x) + 0.06)))


def scissor_lift(part, h=3.0):
    """Plataforma elevatória de tesoura, com o guarda-corpo."""
    R.rounded(part, 0, 0, 1.15, 0.45, 0.06, 0.16, 0.55, "Accent", bevel=0.03)
    for x in (-0.8, 0.8):
        for y in (-0.42, 0.42):
            part.tube((x, y - 0.06, 0.18), (x, y + 0.06, 0.18), 0.18, "Dark", 22, caps=True)
    n = max(2, round((h - 0.6) / 0.6))
    dz = (h - 0.6) / n
    for k in range(n):
        za, zb = 0.58 + k * dz, 0.58 + (k + 1) * dz
        for y in (-0.34, 0.34):
            part.beam((-0.85, y, za), (0.85, y, zb), 0.05, "Metal", height=0.09)
            part.beam((0.85, y * 0.86, za), (-0.85, y * 0.86, zb), 0.05, "Metal", height=0.09)
            part.tube((0, y - 0.05, (za + zb) / 2), (0, y + 0.05, (za + zb) / 2), 0.045, "Dark", 14, caps=True)
        for x in (-0.85, 0.85):
            part.tube((x, -0.36, zb), (x, 0.36, zb), 0.03, "Metal", 10)
    span(part, -1.2, 1.2, -0.45, 0.45, h, h + 0.06, "Metal")
    for x in (-1.18, -0.4, 0.4, 1.18):
        for y in (-0.43, 0.43):
            part.box((x, y, h + 0.55), (0.04, 0.04, 1.05), "Accent")
    for z in (0.55, 1.07):
        for y in (-0.43, 0.43):
            part.box((0, y, h + z), (2.4, 0.04, 0.04), "Accent")
        for x in (-1.18, 1.18):
            part.box((x, 0, h + z), (0.04, 0.86, 0.04), "Accent")
    R.rounded(part, 1.11, 0.3, 0.06, 0.10, 0.02, h + 0.85, h + 1.12, "Dark", bevel=0.01)


# --- Gente --------------------------------------------------------------------------------------------------------------------
# `technician` e `worker` não aparecem em nenhum modelo: ficam guardados para o pacote das pessoas com movimento (seção Pessoas do
# contrato). `hung_suit`, o macacão no cabide do vestiário, usa as mesmas partes.

POSES = {           # mãos esquerda e direita: (frente, lado, altura), com o ombro em (0, ±0,19, 1,42)
    "stand": ((0.10, 0.27, 0.86), (0.10, -0.27, 0.86)),
    "work": ((0.46, 0.14, 1.20), (0.48, -0.12, 1.26)),
    "reach": ((0.42, 0.16, 1.62), (0.40, -0.14, 1.22)),
    "tablet": ((0.34, 0.10, 1.14), (0.32, -0.10, 1.10)),
    "point": ((0.12, 0.27, 0.88), (0.60, -0.26, 1.52)),
}


# seções do tronco, da bacia aos ombros: (altura, meia profundidade, meia largura, avanço)
TORSO = ((0.84, 0.105, 0.155, 0.0), (0.92, 0.135, 0.190, 0.0), (1.05, 0.126, 0.176, 0.01), (1.18, 0.135, 0.190, 0.015), (1.32, 0.142, 0.215, 0.012),
         (1.42, 0.125, 0.215, 0.0), (1.49, 0.095, 0.155, 0.0), (1.54, 0.075, 0.085, 0.005))


def torso(a, z, off=0.0, folds=1.0):
    """Ponto do tronco vestido, no ângulo `a` (0 é a frente) e na altura `z`, com as dobras do tecido; `off` afasta da pele."""
    z = min(max(z, TORSO[0][0]), TORSO[-1][0])
    i = next(k for k in range(len(TORSO) - 1) if z <= TORSO[k + 1][0])
    lo, hi = TORSO[i], TORSO[i + 1]
    t = (z - lo[0]) / (hi[0] - lo[0])
    prev, nxt = TORSO[max(i - 1, 0)], TORSO[min(i + 2, len(TORSO) - 1)]
    hx, hy, dx = (0.5 * (2 * q + (r - o) * t + (2 * o - 5 * q + 4 * r - n) * t * t + (3 * q - o - 3 * r + n) * t ** 3) for o, q, r, n in zip(prev[1:], lo[1:], hi[1:], nxt[1:]))
    near = lambda c, w: math.exp(-((z - c) / w) ** 2)  # noqa: E731
    side = abs(math.sin(a))
    d = 0.0045 * near(1.04, 0.06) * math.cos(9 * a)                                            # franzido do elástico
    d += 0.0070 * near(1.12, 0.07) * math.sin(105 * z + 2.2 * math.cos(a - 0.6))                # tecido que sobra acima da cintura
    d += 0.0065 * near(0.93, 0.07) * math.sin(80 * z + 5.0 * side)                              # dobras que saem da virilha
    d += 0.0060 * near(1.34, 0.08) * side * math.sin(75 * z - 4.0 * math.cos(a))                # e das axilas
    d = d * folds * 1.4 + off
    c, n = math.cos(a), math.sin(a)
    return dx + (hx + d) * math.copysign(abs(c) ** 0.8, c), (hy + d) * math.copysign(abs(n) ** 0.8, n), z


def limb(part, pts, radii, slot, sides=16, cap=False, folds=1.0, seed=0.0):
    """Braço ou perna: a curva arredondada, a espessura variando e o tecido dobrado na junta do meio e na ponta."""
    p = [Vector(q) for q in pts]
    p = [p[0] * 2 - p[1]] + p + [p[-1] * 2 - p[-2]]
    r = list(radii)
    cv, rv, n = [], [], 18
    for i in range(len(pts) - 1):
        a, b, c, d = p[i:i + 4]
        for k in range(n):
            t = k / n
            cv.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
            rv.append(r[i] + (r[i + 1] - r[i]) * t)
    cv.append(p[-2])
    rv.append(r[-1])
    last = len(cv) - 1

    def ring(i, a):
        t = i / last
        amp = 0.020 + 0.100 * math.exp(-((t - 0.5) / 0.13) ** 2) + 0.090 * math.exp(-((t - 0.90) / 0.08) ** 2)
        w = math.sin(2 * math.pi * 8.5 * t + 1.7 * math.cos(a + seed) + seed)
        return 1.0 + folds * amp * (w if w > 0 else 0.6 * w), 1.0, 0.0, 0.0
    part.sweep(cv, rv, slot, sides=sides, cap=cap, ring=ring)


def glove(part, hand, u, slot, cuff, pose="stand", side=1):
    """Luva: o punho por cima da manga, a palma, quatro dedos dobrados e o polegar. `u`: a direção do antebraço."""
    w = u.cross(Vector((0, 0, 1))).normalized() if abs(u.z) < 0.8 else Vector((1, 0, 0))
    v = w.cross(u).normalized()
    if v.z > 0 or (abs(u.z) >= 0.8 and v.y * hand.y > 0):      # a palma olha para baixo, ou para o corpo
        v = -v
    part.sweep([hand - u * 0.055, hand - u * 0.050, hand + u * 0.005, hand + u * 0.020], [0.050, 0.054, 0.047, 0.036], cuff, sides=16)
    palm = [hand + u * (0.005 + 0.016 * k) for k in range(6)] + [hand + u * 0.092]
    part.sweep(palm, [0.030, 0.037, 0.041, 0.042, 0.040, 0.031, 0.001], slot, sides=14, shape=None)
    for k in range(4):
        q = hand + u * 0.075 + w * ((k - 1.5) * 0.020)
        size = (0.92, 1.0, 0.96, 0.80)[k]
        if pose == "point" and side < 0:               # o indicador esticado e os outros fechados na palma
            if k == 0:
                part.sweep([q, q + u * 0.045, q + u * 0.080, q + u * 0.086], [0.0130, 0.0120, 0.0105, 0.001], slot, sides=8)
            else:
                part.sweep([q, q + u * 0.022 + v * 0.008, q + u * 0.024 + v * 0.030, q + v * 0.040, q - u * 0.006 + v * 0.040], [0.0130, 0.0130, 0.0125, 0.0115, 0.001], slot, sides=8)
            continue
        part.sweep([q, q + (u * 0.034 + v * 0.006) * size, q + (u * 0.058 + v * 0.024) * size, q + (u * 0.066 + v * 0.044) * size, q + (u * 0.066 + v * 0.048) * size],
                   [0.0125, 0.0120, 0.0110, 0.0090, 0.001], slot, sides=8)
    if pose == "tablet":        # o polegar ficaria dentro do tablet
        return
    q = hand + u * 0.030 + w * 0.030
    part.sweep([q, q + w * 0.022 + u * 0.018 + v * 0.008, q + w * 0.026 + u * 0.045 + v * 0.016, q + w * 0.025 + u * 0.050 + v * 0.018], [0.016, 0.014, 0.011, 0.001], slot, sides=8)


def legs_and_arms(part, pose, step, pants, sleeve, boot, sole, hands, cuff):
    for s in (-1, 1):
        f = step * s
        limb(part, [(0.0, s * 0.095, 0.93), (0.035 + f * 0.5, s * 0.105, 0.50), (f, s * 0.11, 0.11)], (0.094, 0.078, 0.062), pants, seed=1.3 * s)
        solid_lathe(part, [(0.070, 0.335), (0.088, 0.345), (0.093, 0.335), (0.086, 0.20), (0.082, 0.12), (0.072, 0.09)], boot, 22, (f * 0.9 + 0.005, s * 0.11))
        for z, r in ((0.135, 0.0885), (0.295, 0.0955)):        # tiras da bota
            solid_lathe(part, [(0.080, z), (r, z), (r, z + 0.018), (0.080, z + 0.018)], sole, 22, (f * 0.9 + 0.005, s * 0.11))
        car.put_ball(part, (f + 0.055, s * 0.11, 0.058), (0.145, 0.058, 0.056), boot, power=0.75, seg=20)
        R.rounded(part, f + 0.055, s * 0.11, 0.148, 0.060, 0.055, 0.0, 0.026, sole)
    for (hx, hy, hz), s in zip(POSES[pose], (1, -1)):
        sh, hand = Vector((0.0, s * 0.185, 1.42)), Vector((hx, hy, hz))
        d = hand - sh
        bend = math.sqrt(max(0.0, 0.31 ** 2 - (d.length / 2) ** 2))
        out = Vector((-0.45, s * 0.75, -0.6))
        out = (out - d.normalized() * out.dot(d.normalized())).normalized()
        elbow = (sh + hand) / 2 + out * bend
        limb(part, [tuple(sh), tuple(elbow), tuple(hand)], (0.080, 0.060, 0.044), sleeve, seed=2.1 * s)
        car.put_ball(part, tuple(sh), (0.081, 0.081, 0.081), sleeve, seg=18)
        glove(part, hand, (hand - elbow).normalized(), hands, cuff, pose, s)


def shirt(part, slot, z0=TORSO[0][0], z1=TORSO[-1][0], off=0.0, n=56, seg=48, a0=0.0, a1=2 * math.pi, folds=1.0):
    rows = [[torso(a0 + (a1 - a0) * k / seg, z0 + (z1 - z0) * i / n, off, folds) for k in range(seg + 1)] for i in range(n + 1)]
    part.grid(rows, slot, colors=[[(1.0, 0.0)] * (seg + 1)] * (n + 1))
    return rows


def tablet(part):
    at(part, Matrix.Translation((0.455, 0, 1.165)) @ Matrix.Rotation(math.radians(-130), 4, "Y"), lambda: (part.box((0, 0, 0), (0.18, 0.26, 0.012), "Dark"), part.box((0, 0, 0.007), (0.16, 0.24, 0.003), "Screen"),
       part.box((0.02, 0.03, 0.009), (0.02, 0.15, 0.002), "ScreenLine"), part.box((-0.03, -0.02, 0.009), (0.02, 0.12, 0.002), "ScreenWarm")))


def technician(part, pose="stand", suit="Body", tall=1.0, step=0.0):
    """Técnico de macacão de sala limpa: capuz, óculos, máscara, luvas e botas, de frente para +X. `step`: um passo à frente.
    O tecido é fosco, com dobras nas juntas, costuras, zíper com aba, bolso e elástico na cintura."""
    def build():
        legs_and_arms(part, pose, step, suit, suit, suit, "Livery2", "Livery", "Livery")
        rows = shirt(part, suit)
        part.quad(rows[0][:-1], suit, normal=(0, 0, -1))
        zs = [0.90 + 0.62 * k / 24 for k in range(25)]
        part.grid([[torso(a, z, 0.006) for a in (-0.16, -0.08, 0.0, 0.08, 0.16)] for z in zs], suit)          # a aba do zíper
        part.sweep([torso(0.0, z, 0.008) for z in zs], [0.0045] * 25, "Livery2", sides=6)
        for s in (-1, 1):
            part.sweep([torso(s * 0.16, z, 0.005) for z in zs], [0.0022] * 25, "Livery2", sides=5)
            part.sweep([torso(s * math.pi / 2, 0.88 + 0.54 * k / 48, 0.002) for k in range(49)], [0.0028] * 49, "Livery2", sides=5)   # costura lateral
        for z in (1.025, 1.055):        # o elástico
            part.sweep([torso(2 * math.pi * k / 48, z, 0.002) for k in range(49)], [0.0040] * 49, "Livery2", sides=5)
        part.sweep([torso(math.pi / 2 + math.pi * k / 20, 1.36 + 0.02 * math.sin(math.pi * k / 20), 0.001) for k in range(21)], [0.0026] * 21, "Livery2", sides=5)     # pala das costas
        pocket = [torso(a, z, 0.007) for a, z in ((0.45, 1.235), (0.95, 1.235), (0.95, 1.335), (0.45, 1.335))]
        part.grid([[torso(0.45 + 0.5 * j / 5, 1.235 + 0.10 * i / 5, 0.006) for j in range(6)] for i in range(6)], suit)
        part.sweep(pocket + [pocket[0]], [0.0022] * 5, "Livery2", sides=5)
        part.grid([[torso(0.55 + 0.3 * j / 3, 1.262 + 0.045 * i / 3, 0.012) for j in range(4)] for i in range(4)], "Livery")      # crachá
        # capuz: a saia sobre os ombros, a costura no alto, a tira dos óculos e a máscara
        car.put_ball(part, (0.015, 0, 1.665), (0.122, 0.102, 0.142), suit, seg=28)
        skirt = []
        for r, z, w in ((0.150, 1.470, 0.010), (0.152, 1.485, 0.009), (0.126, 1.520, 0.005), (0.103, 1.560, 0.003), (0.096, 1.610, 0.0)):
            skirt.append([(0.008 + (r * 0.86 + w * math.cos(9 * a)) * math.cos(a), (r * 1.06 + w * math.cos(9 * a)) * math.sin(a), z) for a in (2 * math.pi * k / 54 for k in range(55))])
        part.grid(skirt, suit, colors=[[(1.0, 0.0)] * 55] * 5)
        part.sweep([(x, y, z + 0.001) for x, y, z in skirt[0]], [0.0035] * 55, "Livery2", sides=5)
        part.sweep([(0.015 + 0.1225 * math.cos(b), 0, 1.665 + 0.1425 * math.sin(b)) for b in (math.radians(38 + 150 * k / 24) for k in range(25))], [0.0028] * 25, "Livery2", sides=5)
        face = [(0.100 + 0.030 * math.cos(b) * 0.4, 0.074 * math.sin(b), 1.662 + 0.083 * math.cos(b)) for b in (2 * math.pi * k / 32 for k in range(33))]
        part.sweep(face, [0.006] * 33, suit, sides=8)                          # a borda da abertura do rosto
        for dz in (-0.007, 0.0, 0.007):
            part.sweep([(0.015 + 0.1215 * math.cos(b), 0.1025 * math.sin(b), 1.690 + dz) for b in (2 * math.pi * k / 36 for k in range(37))], [0.0045] * 37, "Dark", sides=5)
        car.put_ball(part, (0.085, 0, 1.690), (0.062, 0.080, 0.038), "Dark", power=0.8, seg=22)
        car.put_ball(part, (0.092, 0, 1.690), (0.060, 0.072, 0.030), "GlossBlack", power=0.8, seg=22)
        car.put_ball(part, (0.088, 0, 1.622), (0.056, 0.060, 0.040), "Livery", power=0.9, seg=20)
        for z in (1.610, 1.625, 1.638):                                         # pregas da máscara
            part.sweep([(0.088 + 0.0565 * math.cos(b), 0.060 * math.sin(b), z) for b in (math.radians(-60 + 12 * k) for k in range(11))], [0.0018] * 11, "Livery2", sides=5)
        if pose == "tablet":
            tablet(part)
    at(part, Matrix.Diagonal((tall, tall, tall, 1.0)), build)


def worker(part, pose="stand", tall=1.0, step=0.0):
    """Operário de pátio: capacete, óculos escuros, touca árabe (o pano que protege o rosto e a nuca do sol), colete com faixas
    refletivas, luvas de couro e botas. Como o macacão do técnico, a roupa cobre a pele inteira."""
    def build():
        legs_and_arms(part, pose, step, "Livery", "Livery2", "Dark", "Dark", "Oak", "Oak")
        rows = shirt(part, "Livery2")
        part.quad(rows[0][:-1], "Livery", normal=(0, 0, -1))
        shirt(part, "Livery", 0.84, 1.00, 0.004, n=10)
        part.grid([[torso(2 * math.pi * k / 48, z, 0.006) for k in range(49)] for z in (0.995, 1.030)], "Dark")      # cinto
        part.box((torso(0.0, 1.012, 0.010)[0], 0, 1.012), (0.010, 0.045, 0.036), "Metal")
        # colete, aberto na frente, com as faixas
        gap = 0.10
        for off, inner in ((0.022, False), (0.016, True)):
            g = [[torso(gap + (2 * math.pi - 2 * gap) * k / 44, 0.96 + 0.52 * i / 42, off) for k in range(45)] for i in range(43)]
            part.grid([r[::-1] for r in g] if inner else g, "Accent")
        for z in (1.065, 1.215):
            part.grid([[torso(gap + (2 * math.pi - 2 * gap) * k / 44, z + dz, 0.0265) for k in range(45)] for dz in (0.0, 0.0175, 0.035, 0.050)], "GlossWhite")
        for a in (0.62, 2 * math.pi - 0.62, math.pi - 0.55, math.pi + 0.55):
            part.grid([[torso(a + da, 1.265 + 0.205 * i / 12, 0.0265) for da in (-0.11, -0.037, 0.037, 0.11)] for i in range(13)], "GlossWhite")
        for s in (gap, 2 * math.pi - gap):
            part.sweep([torso(s, 0.96 + 0.52 * i / 42, 0.019) for i in range(43)], [0.005] * 43, "Dark", sides=6)
        # rádio no cinto
        R.rounded(part, 0.01, 0.232, 0.030, 0.018, 0.008, 1.00, 1.11, "Dark", bevel=0.004)
        part.tube((0.02, 0.232, 1.11), (0.02, 0.232, 1.21), 0.005, "Dark", 8, caps=True)
        # cabeça: a touca, os óculos e o capacete
        car.put_ball(part, (0.012, 0, 1.645), (0.106, 0.084, 0.126), "Livery", seg=26)
        cape = []
        for r, z, w in ((0.168, 1.468, 0.010), (0.156, 1.492, 0.008), (0.114, 1.535, 0.005), (0.088, 1.575, 0.003), (0.084, 1.620, 0.0)):
            cape.append([(0.004 + (r * 0.84 + w * math.cos(8 * a)) * math.cos(a), (r * 1.04 + w * math.cos(8 * a)) * math.sin(a), z) for a in (2 * math.pi * k / 48 for k in range(49))])
        part.grid(cape, "Livery", colors=[[(1.0, 0.0)] * 49] * 5)
        for s in (-1, 1):
            car.put_ball(part, (0.097, s * 0.033, 1.664), (0.030, 0.034, 0.026), "GlossBlack", power=0.8, seg=18)
            part.sweep([(0.098, s * 0.060, 1.676), (0.060, s * 0.086, 1.680), (-0.02, s * 0.092, 1.678)], [0.004] * 3, "Dark", sides=6)
        hc, hz = 0.008, 1.700
        dome = [(0.126 * math.cos(b), 0.118 * math.sin(b)) for b in (math.pi / 2 * k / 12 for k in range(12))]
        part.grid([[(hc + r * math.cos(a) * 1.10, r * math.sin(a), hz + h) for a in (2 * math.pi * k / 40 for k in range(41))] for r, h in dome], "GlossWhite")
        car.put_ball(part, (hc, 0, hz + 0.110), (0.030, 0.024, 0.0095), "GlossWhite", seg=16)
        brim = lambda a: 0.126 + 0.012 + 0.050 * max(0.0, math.cos(a)) ** 3  # noqa: E731  a aba, mais longa na frente
        ring = [2 * math.pi * k / 48 for k in range(49)]
        for dz, flip in ((0.004, False), (-0.004, True)):
            g = [[(hc + q(a) * math.cos(a) * 1.10, q(a) * math.sin(a), hz + dz - 0.010 * (q is brim) * max(0.0, math.cos(a))) for a in ring] for q in (brim, lambda a: 0.100)]
            part.grid([r[::-1] for r in g] if flip else g, "GlossWhite")
        part.sweep([(hc + brim(a) * math.cos(a) * 1.10, brim(a) * math.sin(a), hz - 0.010 * max(0.0, math.cos(a))) for a in ring], [0.0055] * 49, "GlossWhite", sides=8)
        for y in (-0.028, 0.0, 0.028):      # as nervuras do casco
            part.sweep([(hc + 0.1385 * math.cos(b) * math.sqrt(1 - (y / 0.126) ** 2), y, hz + 0.1185 * math.sin(b) * math.sqrt(1 - (y / 0.126) ** 2)) for b in (math.radians(25 + 130 * k / 20) for k in range(21))], [0.0055] * 21, "GlossWhite", sides=8)
        part.box((hc + 0.133, 0, hz + 0.038), (0.012, 0.042, 0.030), "Livery")
        if pose == "tablet":
            tablet(part)
    at(part, Matrix.Diagonal((tall, tall, tall, 1.0)), build)


def hung_suit(part):
    """Macacão limpo no cabide, de frente para +X, com o gancho em z = 1,95."""
    def cloth():
        shirt(part, "Body", n=26, seg=30, folds=1.6)
        for s in (-1, 1):
            limb(part, [(0, s * 0.085, 0.92), (0.01, s * 0.09, 0.55), (0, s * 0.095, 0.16)], (0.110, 0.095, 0.085), "Body", sides=12, folds=1.3, seed=s)
            limb(part, [(0, s * 0.18, 1.42), (0, s * 0.235, 1.12), (0.01, s * 0.225, 0.84)], (0.078, 0.062, 0.050), "Body", sides=12, folds=1.3, seed=2.0 * s)
        part.sweep([torso(0.0, 0.9 + 0.6 * k / 16, 0.006) for k in range(17)], [0.005] * 17, "Livery2", sides=5)
        car.put_ball(part, (-0.03, 0, 1.50), (0.12, 0.11, 0.07), "Body", seg=18)      # o capuz caído
    at(part, Matrix.Translation((0, 0, 0.22)) @ Matrix.Diagonal((0.55, 1.0, 1.0, 1.0)), cloth)
    part.sweep([(0, 0, 1.74), (0, 0, 1.90), (0.02, 0, 1.94), (0.0, 0, 1.97), (-0.02, 0, 1.94)], [0.005] * 5, "Metal", sides=6)


def lockers(part, n=5):
    """Vestiário: armários, o banco e os macacões pendurados."""
    for k in range(n):
        y = (k - (n - 1) / 2) * 0.42
        R.rounded(part, -0.25, y, 0.24, 0.20, 0.015, 0.06, 1.90, "Livery" if k % 2 else "Body", bevel=0.01)
        for z in (1.60, 1.66, 1.72):
            part.box((-0.005, y, z), (0.008, 0.22, 0.015), "Dark")
        part.box((0.0, y + 0.13, 1.05), (0.025, 0.02, 0.10), "Metal")
    span(part, 0.45, 0.80, -n * 0.21, n * 0.21, 0.42, 0.47, "Oak")
    for s in (-1, 1):
        part.box((0.62, s * n * 0.17, 0.21), (0.30, 0.05, 0.42), "Metal")


# --- Veículos ------------------------------------------------------------------------------------------------------------------------

def forklift(part):
    """Empilhadeira: contrapeso, teto de proteção, banco, volante, torre e garfos. Os garfos apontam para +X."""
    R.rounded(part, -0.45, 0, 0.75, 0.52, 0.14, 0.22, 0.86, "Accent", bevel=0.06)
    R.rounded(part, -1.05, 0, 0.28, 0.54, 0.20, 0.20, 1.02, "Dark", bevel=0.08)
    R.rounded(part, 0.30, 0, 0.22, 0.48, 0.06, 0.20, 0.50, "Accent", bevel=0.03)
    for x, r in ((0.38, 0.30), (-0.95, 0.24)):
        for s in (-1, 1):
            m = truck.along_y(x, s * 0.50, r, s)
            car.tire(part, m, r, 0.10)
            at(part, m, lambda: solid_lathe(part, [(r * 0.70, 0.07), (r * 0.60, 0.02), (r * 0.2, 0.03), (r * 0.18, 0.08), (0.0, 0.08)], "Body", 26))
    for x in (-0.95, 0.28):
        for s in (-1, 1):
            part.beam((x, s * 0.46, 0.80 if x < 0 else 0.45), (x + (0.18 if x < 0 else -0.10), s * 0.44, 2.10), 0.06, "Dark")
    span(part, -0.85, 0.26, -0.48, 0.48, 2.08, 2.13, "Dark")
    for k in range(5):
        part.box((-0.75 + k * 0.23, 0, 2.15), (0.05, 0.92, 0.03), "Dark")
    R.rounded(part, -0.50, 0, 0.24, 0.25, 0.06, 0.86, 0.98, "Dark", bevel=0.03)
    R.rounded(part, -0.74, 0, 0.06, 0.24, 0.04, 0.95, 1.48, "Dark", bevel=0.03)
    part.tube((0.12, 0, 0.5), (-0.05, 0, 1.12), 0.03, "Dark", 12)
    at(part, Matrix.Translation((-0.06, 0, 1.13)) @ Matrix.Rotation(math.radians(-25), 4, "Y"), lambda: solid_lathe(part, [(0.15, -0.012), (0.18, -0.012), (0.18, 0.012), (0.15, 0.012), (0.15, -0.012)], "Dark", 28) or part.box((0, 0, 0), (0.32, 0.030, 0.014), "Dark") or part.box((0, 0, 0), (0.030, 0.32, 0.014), "Dark"))
    for s in (-1, 1):
        part.box((0.62, s * 0.28, 1.20), (0.10, 0.08, 2.1), "Dark")
        part.tube((0.60, s * 0.17, 0.2), (0.60, s * 0.17, 1.9), 0.035, "Metal", 14, caps=True)
        part.box((1.28, s * 0.24, 0.10), (1.15, 0.12, 0.045), "Metal")
        part.box((0.72, s * 0.24, 0.36), (0.05, 0.12, 0.56), "Metal")
        car.put_ball(part, (0.24, s * 0.41, 1.95), (0.05, 0.06, 0.06), "GlossWhite", seg=14)
    for z in (0.22, 0.60, 2.20):
        part.box((0.66, 0, z), (0.07, 0.86 if z < 1 else 0.6, 0.09), "Dark")
    solid_lathe(part, [(0.06, 2.16), (0.06, 2.26), (0.0, 2.28)], "Accent", 16, (-0.7, 0.0))


def crate(part, w, d, h):
    """Caixa de transporte de madeira, com as ripas e o palete."""
    for k in (-1, 0, 1):
        part.box((0, k * (w / 2 - 0.08), 0.06), (d, 0.12, 0.12), "Oak")
    span(part, -d / 2, d / 2, -w / 2, w / 2, 0.12, 0.12 + h, "Wood")
    for s in (-1, 1):
        for y in (-w / 2 + 0.06, w / 2 - 0.06):
            part.box((s * (d / 2 + 0.012), y, 0.12 + h / 2), (0.024, 0.11, h), "Oak")
        for z in (0.18, 0.06 + h):
            part.box((s * (d / 2 + 0.012), 0, z), (0.024, w, 0.11), "Oak")
            part.box((0, s * (w / 2 + 0.012), z), (d, 0.024, 0.11), "Oak")
        part.beam((s * (d / 2 + 0.013), -w / 2 + 0.1, 0.22), (s * (d / 2 + 0.013), w / 2 - 0.1, h + 0.02), 0.024, "Oak", height=0.10)


def cargo_truck(part, x, y):
    """Caminhão com o contêiner climatizado do satélite, com a traseira em x e a cabine para +X (17,5 m)."""
    from hangar_params import DECK_Z as D  # noqa: PLC0415
    for s in (-1, 1):
        span(part, x + 0.2, x + 12.9, y + s * 0.42, y + s * 0.54, D + 1.02, D + 1.26, "Dark")
        span(part, x + 5.6, x + 9.4, y + s * 1.14, y + s * 1.18, D + 0.55, D + 0.95, "Metal")
        for k in range(16):
            part.box((x + 0.6 + k * 0.8, y + s * 1.252, D + 1.30), (0.38, 0.012, 0.055), "Accent" if k % 2 else "Body")
        span(part, x + 9.62, x + 9.78, y + s * 0.78, y + s * 0.94, D + 0.08, D + 1.2, "Metal")
        span(part, x + 9.52, x + 9.88, y + s * 0.70, y + s * 1.02, D, D + 0.08, "Metal")
    span(part, x, x + 13.2, y - 1.25, y + 1.25, D + 1.26, D + 1.36, "Dark")
    for px in (2.0, 3.35, 4.70):
        truck.axle(part, x + px, y, True)
        for s in (-1, 1):
            truck.fender(part, x + px, y, s, 0.58, "Livery2", 22, 158)
    # o contêiner branco, com nervuras, porta, climatizador e as faixas da empresa
    x0, x1, z0, z1 = x + 0.25, x + 11.0, D + 1.36, D + 4.06
    at(part, Matrix.Translation((x, y, 0)), lambda: R.rounded(part, (x0 + x1) / 2 - x, 0, (x1 - x0) / 2, 1.22, 0.10, z0, z1, "GlossWhite", bevel=0.06))
    for s in (-1, 1):
        for k in range(12):
            part.box((x0 + 0.5 + k * (x1 - x0 - 1.0) / 11, y + s * 1.232, (z0 + z1) / 2), (0.07, 0.03, z1 - z0 - 0.25), "GlossWhite")
        span(part, x0 + 0.2, x1 - 0.2, y + s * 1.245, y + s * 1.252, z0 + 0.55, z0 + 1.05, "Livery")
        span(part, x0 + 0.2, x1 - 0.2, y + s * 1.245, y + s * 1.252, z0 + 1.10, z0 + 1.17, "Accent")
        part.tube((x0 - 0.04, y + s * 0.30, z0 + 0.1), (x0 - 0.04, y + s * 0.30, z1 - 0.1), 0.025, "Metal", 10)
        part.box((x0 - 0.01, y + s * 0.62, (z0 + z1) / 2), (0.02, 1.10, z1 - z0 - 0.2), "Body")
    R.rounded(part, x1 + 0.55, y, 0.5, 1.0, 0.08, z0 + 0.2, z0 + 1.9, "Livery2", bevel=0.05)
    for dy in (-0.48, 0.48):
        at(part, truck.along_x(x1 + 1.05, y + dy, z0 + 1.2), lambda: (solid_lathe(part, [(0.36, 0.0), (0.40, 0.0), (0.40, 0.05), (0.36, 0.05)], "Metal", 30), solid_lathe(part, [(0.36, 0.01), (0.0, 0.01)], "Dark", 28)))
    span(part, x + 0.02, x + 0.14, y - 1.2, y + 1.2, D + 0.50, D + 0.66, "Metal")
    for s in (-1, 1):
        for k in range(3):
            at(part, truck.along_x(x - 0.01, y + s * (0.80 + k * 0.13), D + 0.90), lambda: part.lathe([(0.0, 0.0), (0.05, 0.004), (0.052, 0.02)], "GlossRed" if k < 2 else "Accent", 18))
        span(part, x + 1.30, x + 1.33, y + s * 0.58, y + s * 1.24, D + 0.14, D + 0.92, "Dark")
    truck.tractor(part, x, y)


def transporter(part, scale=1.42):
    """Transportador autopropelido de doze linhas de eixos, com a carga já encapsulada, em pé. O centro fica na origem."""
    L, W = 13.0, 5.2
    for k in range(9):
        x = -L / 2 + 1.0 + k * (L - 2.0) / 8
        for s in (-1, 1):
            for o in (0.62, 1.72):
                for d in (-0.16, 0.16):
                    m = truck.along_y(x, s * (W / 2 - o) + d, 0.42, s)
                    car.tire(part, m, 0.42, 0.12)
                    at(part, m, lambda: solid_lathe(part, [(0.30, 0.10), (0.24, 0.02), (0.10, 0.03), (0.09, 0.10), (0.0, 0.10)], "Body", 20))
                part.beam((x, s * (W / 2 - o), 0.42), (x + 0.25, s * (W / 2 - o), 0.95), 0.14, "Dark")
    R.rounded(part, 0, 0, L / 2, W / 2, 0.25, 0.92, 1.42, "Livery", bevel=0.05)
    span(part, -L / 2 + 0.3, L / 2 - 0.3, -W / 2 + 0.3, W / 2 - 0.3, 1.42, 1.45, "Metal")
    for s in (-1, 1):
        for k in range(13):
            part.box((-L / 2 + 0.5 + k * 1.0, s * (W / 2 + 0.004), 1.17), (0.5, 0.012, 0.10), "Accent" if k % 2 else "GlossWhite")
        R.rounded(part, s * (L / 2 + 0.75), 1.2, 0.75, 0.8, 0.18, 0.75, 2.35, "GlossWhite", bevel=0.12)
        part.box((s * (L / 2 + 1.505), 1.2, 1.85), (0.02, 1.3, 0.75), "Glass")
        for e in (-1, 1):
            part.box((s * (L / 2 + 0.8), 1.2 + e * 0.805, 1.85), (0.9, 0.02, 0.70), "Glass")
            car.put_ball(part, (s * (L / 2 + 1.49), 1.2 + e * 0.55, 1.05), (0.05, 0.12, 0.08), "GlossSilver", seg=14)
        solid_lathe(part, [(0.07, 2.35), (0.07, 2.48), (0.0, 2.50)], "Accent", 16, (s * (L / 2 + 0.7), 1.2))
    R.rounded(part, -L / 2 - 0.6, -1.3, 0.6, 1.0, 0.1, 0.75, 1.95, "Livery2", bevel=0.05)
    r = K.FAIRING_DIAMETER / 2 * scale
    solid_lathe(part, [(r + 0.35, 1.45), (r + 0.35, 1.85), (r + 0.10, 2.05), (r + 0.04, 2.35), (0.0, 2.35)], "Accent", 72)
    for k in range(8):
        a = 2 * math.pi * k / 8 + 0.2
        part.beam(((r + 0.3) * math.cos(a), (r + 0.3) * math.sin(a), 1.7), ((r + 0.02) * math.cos(a), (r + 0.02) * math.sin(a), 3.2), 0.12, "Metal")
    m = Matrix.Translation((0, 0, 2.35)) @ Matrix.Diagonal((scale, scale, scale, 1.0))
    for half in ("a", "b"):
        fairing(part, m, half)
