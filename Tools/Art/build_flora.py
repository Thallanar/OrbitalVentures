"""Gera a vegetação e as pedras dos biomas de Alcântara (babaçual, manguezal, restinga e Comum) e
exporta um FBX por variação em Intermediate/Art/.

    blender -b -P Tools/Art/build_flora.py               # só os FBX
    blender -b -P Tools/Art/build_flora.py -- --review   # FBX e Intermediate/Art/Imagens/revisao/cenario/vegetacao/review_flora*.png
    ... -- --only=Comum --no-export --review --shots=comum  # só um bioma, sem FBX, só um grupo de imagens

Medidas em flora_params.py; regras em docs/Arte/ContratoDeModelagem.md, seção Cenário.

Folhas e folíolos são faces simples, sem espessura, com geometria de verdade (nada de recorte por alpha):
o material da Unreal é de dois lados. O canal R da cor de vértice mistura a cor viva com a cor seca.
"""

import math
import random
import sys
import time
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector, noise

sys.path.insert(0, str(Path(__file__).resolve().parent))
from image_paths import image_path  # noqa: E402
import artlib  # noqa: E402
import flora_params as F  # noqa: E402
import garden_flora as GF  # noqa: E402
from build_kestrel9 import export  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "Intermediate" / "Art"
UP = Vector((0.0, 0.0, 1.0))
GOLDEN = 137.5  # graus entre folhas sucessivas
GROUND = 0.03   # m: o que encosta no chão fica um pouco acima dele


def lerp(a, b, t):
    return a + (b - a) * t


# --- Folha pinada ---------------------------------------------------------------------------------

def centerline(base, azimuth, elevation, bend, length, n=24):
    """Raque como curva: começa com `elevation` graus acima do horizonte e curva `bend` graus até a
    ponta, mais perto da ponta (t²), como uma folha que cede ao próprio peso."""
    az = math.radians(azimuth)
    pts = [Vector(base)]
    for i in range(1, n + 1):
        t = (i - 0.5) / n
        e = math.radians(elevation - bend * t * t)
        d = Vector((math.cos(e) * math.cos(az), math.cos(e) * math.sin(az), math.sin(e)))
        p = pts[-1] + d * (length / n)
        p.z = max(p.z, GROUND)
        pts.append(p)
    return pts


def sample(pts, t):
    """Ponto e tangente na fração `t` do comprimento da curva."""
    seg = [(b - a).length for a, b in zip(pts, pts[1:])]
    target = t * sum(seg)
    for i, s in enumerate(seg):
        if target <= s or i == len(seg) - 1:
            u = min(target / s, 1.0) if s else 0.0
            return pts[i].lerp(pts[i + 1], u), (pts[i + 1] - pts[i]).normalized()
        target -= s


def pinnate_leaf(part, rng, base, azimuth, elevation, bend, length, tone, dry=False):
    """Folha de palmeira pinada: raque com folíolos dos dois lados, todos no mesmo plano (como no
    babaçu), abrindo para a frente e com as pontas caídas."""
    pts = centerline(base, azimuth, elevation, bend, length)
    r0, r1 = F.RACHIS_RADIUS
    radii = [lerp(r0, r1, i / (len(pts) - 1)) for i in range(len(pts))]
    part.sweep(pts, radii, "Leaf", sides=6, panel=min(1.0, tone + 0.18))

    side_ref = Vector((-math.sin(math.radians(azimuth)), math.cos(math.radians(azimuth)), 0.0))
    scale = length / 7.0
    n = F.LEAF_PINNAE_PER_SIDE
    for k in range(n):
        u = (k + 0.5) / n
        if rng.random() < (0.10 if dry else 0.03):
            continue  # folíolo rasgado ou caído
        p, tan = sample(pts, lerp(F.LEAF_PETIOLE, 0.985, u))
        side = tan.cross(UP)
        side = side.normalized() if side.length > 1e-3 else side_ref
        normal = side.cross(tan).normalized()
        if normal.z < 0:
            normal = -normal
        size = max(math.sin(math.pi * lerp(0.14, 1.0, u)) ** 0.55, 0.16)
        for sgn in (1.0, -1.0):
            ln = F.PINNA_LENGTH * scale * size * rng.uniform(0.92, 1.08) * (0.75 if dry else 1.0)
            ang = math.radians((F.PINNA_ANGLE + rng.uniform(-4, 4)) * (0.45 if dry else 1.0))
            d = (side * sgn * math.cos(ang) + tan * math.sin(ang)).normalized()
            droop = (0.30 + 0.35 * u) * (2.2 if dry else 1.0)
            rows = []
            for j, hw in enumerate((0.55, 1.0, 0.85, 0.45, 0.0)):
                s = j / 4
                q = p + d * (ln * s) + normal * (ln * (0.10 * s - droop * s * s))
                q.z = max(q.z, GROUND)
                w = normal.cross(d).normalized() * (F.PINNA_WIDTH * scale ** 0.5 * hw / 2)
                rows.append((q - w, q + w))
            part.ribbon(rows, "Leaf", panel=tone)


# --- Babaçu ---------------------------------------------------------------------------------------

def stipe(part, v):
    """Estipe com a base alargada e os anéis das cicatrizes das folhas, do fundo enterrado ao topo."""
    h, r = v.stipe_height, v.stipe_diameter / 2
    prof, z = [], -F.SINK
    while z < h:
        flare = 1.0 + 0.35 * math.exp(-max(z, 0.0) / 0.5)
        taper = 1.0 - 0.08 * max(z, 0.0) / h
        ring = 0.012 * math.cos(2.0 * math.pi * z / 0.22) ** 8
        prof.append((r * flare * taper + ring, z))
        z += 0.055
    prof.append((r * 0.92, h))
    part.lathe(prof, "Bark", 14, panel=0.15)


def crown_base(part, rng, v):
    """Bainhas que envolvem o palmito, de onde saem as folhas, e as bainhas velhas logo abaixo."""
    h, r = v.stipe_height, max(v.stipe_diameter / 2, 0.2)
    z0 = -F.SINK if v.young else h - 0.4
    part.lathe([(r * 1.02, z0), (r * 1.25, h + 0.2), (r * 1.15, h + 0.7), (r * 0.6, h + 1.1), (0.0, h + 1.25)],
               "Bark", 14, panel=0.35)
    if v.young:
        return
    # bainhas velhas presas ao estipe: lâminas curtas, para fora e para cima
    count = int(v.leaf_bases / 0.11)
    for i in range(count):
        z = h - 0.35 - v.leaf_bases * i / max(count, 1)
        a = math.radians(i * GOLDEN + rng.uniform(-8, 8))
        out = Vector((math.cos(a), math.sin(a), 0.0))
        length = rng.uniform(0.35, 0.55) * (1.0 - 0.4 * i / max(count, 1))
        start = out * (r * 0.8) + Vector((0, 0, z))
        end = start + (out * 0.55 + UP * 0.83).normalized() * length
        part.beam(start, end, 0.17, "Bark", height=0.05, up=out)


def fruit_bunch(part, rng, v, azimuth):
    """Cacho de coco: pedúnculo que sai da copa e um cacho pendente de frutos ovais."""
    h, r = v.stipe_height, v.stipe_diameter / 2
    a = math.radians(azimuth)
    out = Vector((math.cos(a), math.sin(a), 0.0))
    p0 = out * (r * 1.1) + Vector((0, 0, h + 0.1))
    ped = [p0 + out * (0.45 * t ** 0.6) - UP * (0.9 * t ** 1.6) for t in (i / 8 for i in range(9))]
    part.sweep(ped, [0.035] * len(ped), "Fruit", sides=6, panel=0.3)
    top = ped[-1]
    axis = (out * 0.25 - UP).normalized()
    length = rng.uniform(0.75, 0.95)
    count = 64
    ovoid = [(0.0, -0.06), (0.03, -0.045), (0.042, -0.01), (0.038, 0.03), (0.02, 0.055), (0.0, 0.065)]
    for i in range(count):
        t = (i + 0.5) / count
        spread = 0.06 + 0.10 * math.sin(math.pi * lerp(0.15, 1.0, t))
        b = math.radians(i * GOLDEN)
        ref = axis.cross(UP).normalized()
        radial = Matrix.Rotation(b, 3, axis) @ ref
        c = top + axis * (length * t) + radial * spread
        fruit_axis = (axis + radial * 0.6).normalized()
        m = Matrix.Translation(c) @ UP.rotation_difference(fruit_axis).to_matrix().to_4x4()
        part.transformed(m, lambda: part.lathe(ovoid, "Fruit", 8, panel=rng.uniform(0.0, 0.5)))


def build_babacu(v):
    rng = random.Random(v.seed)
    part = artlib.Part(v.name)
    if not v.young:
        stipe(part, v)
    crown_base(part, rng, v)

    h, r = v.stipe_height, max(v.stipe_diameter / 2, 0.2)
    turn = rng.uniform(0, 360)
    for i in range(v.leaves):
        age = i / max(v.leaves - 1, 1)  # 0 = a mais nova, no centro e mais ereta
        az = turn + i * GOLDEN + rng.uniform(-6, 6)
        a = math.radians(az)
        base = Vector((math.cos(a) * r * 0.5 * age, math.sin(a) * r * 0.5 * age, h + 1.0 - 0.6 * age))
        elevation = lerp(*F.LEAF_ELEVATION, age) + rng.uniform(-4, 4)
        bend = lerp(*F.LEAF_BEND, age) + rng.uniform(-6, 6)
        length = v.leaf_length * rng.uniform(0.9, 1.08) * (0.8 if age < 0.1 else 1.0)
        tone = rng.uniform(0.0, 0.10) + 0.18 * age
        pinnate_leaf(part, rng, base, az, elevation, bend, length, tone)
    for i in range(v.dry_leaves):
        az = turn + rng.uniform(0, 360)
        a = math.radians(az)
        if v.young:
            base = Vector((math.cos(a) * r, math.sin(a) * r, h + 0.3))
            elevation, bend = rng.uniform(15, 25), 20.0
        else:
            # pende rente ao estipe, presa pela bainha logo abaixo da copa
            base = Vector((math.cos(a) * r * 1.6, math.sin(a) * r * 1.6, h + 0.2))
            elevation, bend = rng.uniform(-86, -80), -3.0
        pinnate_leaf(part, rng, base, az, elevation, bend, v.leaf_length * 0.85, rng.uniform(0.85, 1.0), dry=True)
    for i in range(v.bunches):
        fruit_bunch(part, rng, v, turn + 60 + i * 360 / v.bunches + rng.uniform(-20, 20))
    return part.build()


# --- Palmeiras pinadas de touceira (juçara, tucum) -------------------------------------------------
# O babaçu tem gerador próprio (acima). Estas usam os números da espécie (flora_params): folhas por estipe, faixa de
# comprimento, pinas por lado, tamanho e ângulo das pinas, quanto elas pendem (pinna_droop: a juçara tem pinas
# pêndulas), se elas saem em planos diferentes (plumose: o tucum, de pinas irregulares), o palmito liso no topo
# (crownshaft, m), o cone de raízes na base (root_cone, m) e os anéis de espinhos (spines).

def palm_leaf(part, rng, s, base, azimuth, elevation, bend, length, tone, dry=False):
    pts = centerline(base, azimuth, elevation, bend, length)
    r0 = 0.012 + 0.006 * length
    radii = [lerp(r0, 0.004, i / (len(pts) - 1)) for i in range(len(pts))]
    part.sweep(pts, radii, "Leaf", sides=5, panel=min(1.0, tone + 0.18))
    side_ref = Vector((-math.sin(math.radians(azimuth)), math.cos(math.radians(azimuth)), 0.0))
    n = s["pinnae"]
    plumose = s.get("plumose", 0.0)
    for k in range(n):
        u = (k + 0.5) / n
        if rng.random() < (0.10 if dry else 0.03):
            continue
        p, tan = sample(pts, lerp(0.14, 0.985, u))
        side = tan.cross(UP)
        side = side.normalized() if side.length > 1e-3 else side_ref
        normal = side.cross(tan).normalized()
        if normal.z < 0:
            normal = -normal
        size = max(math.sin(math.pi * lerp(0.14, 1.0, u)) ** 0.55, 0.16)
        for sgn in (1.0, -1.0):
            ln = s["pinna_length"] * size * rng.uniform(0.9, 1.1) * (0.75 if dry else 1.0)
            ang = math.radians(s["pinna_angle"] + rng.uniform(-5, 5))
            out = side * sgn
            if plumose:
                # pinas em grupos, cada uma num plano: umas para cima, outras para baixo do plano da folha
                lift = math.radians(rng.choice((-35.0, -10.0, 15.0, 40.0)) * plumose + rng.uniform(-8, 8))
                out = (out * math.cos(lift) + normal * math.sin(lift)).normalized()
            d = (out * math.cos(ang) + tan * math.sin(ang)).normalized()
            pnormal = d.cross(tan.cross(d)).normalized() if abs(d.dot(tan)) < 0.999 else normal
            if pnormal.z < 0:
                pnormal = -pnormal
            droop = (0.25 + 0.30 * u) * s["pinna_droop"] * (2.0 if dry else 1.0)
            rows = []
            for j, hw in enumerate((0.55, 1.0, 0.85, 0.45, 0.0)):
                t = j / 4
                q = p + d * (ln * t * (1.0 - 0.35 * min(droop, 1.5) * t)) + pnormal * (ln * (0.08 * t - droop * t * t))
                q.z = max(q.z, GROUND)
                w = pnormal.cross(d).normalized() * (s["pinna_width"] * hw / 2)
                rows.append((q - w, q + w))
            part.ribbon(rows, "Leaf", panel=tone)


def palm_stem(part, rng, s, base, axis, height, radius):
    """Um estipe fino da touceira, com os anéis das folhas caídas, o palmito liso no topo e, no tucum, os anéis de
    espinhos pretos. Devolve o topo, de onde saem as folhas."""
    n = max(int(height / 0.25), 4)
    pts = [base - UP * F.SINK] + [base + axis * (height * i / n) for i in range(n + 1)]
    radii = [radius * 1.25] + [radius * (1.0 + 0.2 * math.exp(-height * i / n / 0.3)) * (1.0 - 0.15 * i / n) for i in range(n + 1)]
    part.sweep(pts, radii, "Bark", sides=10, panel=[0.35 + 0.2 * rng.random() for _ in pts],
               shade=lambda a: 0.0)
    top = pts[-1]
    shaft = s.get("crownshaft", 0.0)
    if shaft > 0:
        cs = [top + axis * (shaft * i / 4) for i in range(5)]
        part.sweep(cs, [radius * 1.08, radius * 1.15, radius * 1.1, radius * 0.95, radius * 0.6], "Leaf", sides=10, panel=0.3)
        top = cs[-1]
    if s.get("spines", 0.0) > 0:
        ref = perpendicular(axis)
        z = 0.15
        while z < height - 0.2:
            c = base + axis * z
            for k in range(9):
                a = math.radians(k * 40 + rng.uniform(-12, 12) + z * 57)
                out = (Matrix.Rotation(a, 3, axis) @ ref).normalized()
                ln = rng.uniform(0.03, 0.08)
                at = c + out * radius * 0.98
                tipv = (out + axis * rng.uniform(-0.4, 0.2)).normalized()
                part.quad([at - axis * 0.004, at + axis * 0.004, at + tipv * ln], "Bark", panel=0.0)
            z += rng.uniform(0.10, 0.16)
    return top


def pinnate_palm(part, rng, sp, v):
    s = sp.shape
    lmin, lmax = s["leaf_length"]
    lmean = (lmin + lmax) / 2
    stems = max(v.stems, 1)
    turn = rng.uniform(0, 360)
    bases = []  # (base, eixo, raio) de cada estipe, para o cone de raízes
    for k in range(stems):
        # o mais alto primeiro; os outros, perfilhos mais baixos e mais finos em volta, inclinados para fora
        size = 1.0 if k == 0 else rng.uniform(0.35, 0.95)
        a = math.radians(turn + k * GOLDEN)
        out = Vector((math.cos(a), math.sin(a), 0.0))
        dist = 0.0 if k == 0 else rng.uniform(0.25, 0.35 + 0.05 * stems)
        base = out * dist
        lean = math.radians(rng.uniform(1, 4) if k == 0 else rng.uniform(5, 16))
        axis = (UP * math.cos(lean) + out * math.sin(lean)).normalized()
        leaf_len = lmean * (0.6 + 0.4 * size) * (0.7 if v.young else 1.0)
        rise = 0.55 * leaf_len + s.get("crownshaft", 0.0)
        stipe = 0.0 if v.trunk_diameter <= 0 else max((v.height - rise) * size, 0.3)
        if stipe > 0:
            radius = v.trunk_diameter / 2 * (0.75 + 0.25 * size)
            top = palm_stem(part, rng, s, base, axis, stipe, radius)
            bases.append((base, axis, radius))
        else:
            # sem estipe (o tucum jovem): as folhas saem de uma base curta, enterrada como a dos outros
            r = 0.09 * (0.6 + 0.4 * size)
            part.lathe([(r, -F.SINK), (r * 1.1, 0.05), (r * 0.8, 0.2), (0.0, 0.25)], "Bark", 8, panel=0.4)
            top = base + UP * 0.2
        count = max(int(s["leaves"] * (0.6 + 0.4 * size) * (0.75 if v.young else 1.0)), 4)
        lturn = rng.uniform(0, 360)
        for i in range(count):
            age = i / max(count - 1, 1)
            az = lturn + i * GOLDEN + rng.uniform(-6, 6)
            elevation = lerp(*s["elevation"], age) + rng.uniform(-5, 5)
            bend = lerp(*s["bend"], age) + rng.uniform(-6, 6)
            length = leaf_len * rng.uniform(0.85, 1.1) * (0.8 if age < 0.1 else 1.0)
            palm_leaf(part, rng, s, top, az, elevation, bend, length, rng.uniform(0.0, 0.1) + 0.15 * age)
        if stipe > 2.0 and s.get("dead", True) and rng.random() < 0.7:  # uma folha seca pendurada
            az = rng.uniform(0, 360)
            palm_leaf(part, rng, s, top - axis * 0.2, az, -80.0, -3.0, leaf_len * 0.8, rng.uniform(0.85, 1.0), dry=True)
    if s.get("root_cone", 0.0) > 0:
        # o cone de raízes avermelhadas na base de cada estipe: saem do estipe até uns 0,6 m e descem abrindo até o chão
        for base, axis, radius in bases:
            for i in range(int(14 + 40 * radius)):
                a = math.radians(i * GOLDEN + rng.uniform(-10, 10))
                out = Vector((math.cos(a), math.sin(a), 0.0))
                h = s["root_cone"] * rng.random() ** 0.7
                start = base + axis * h + out * (radius * 0.9)
                foot = base + out * (radius + 0.08 + h * rng.uniform(0.35, 0.6))
                foot.z = 0.0
                end = Vector((foot.x, foot.y, -F.SINK))
                mid = start.lerp(foot, 0.5) + out * 0.03
                part.sweep([start, mid, foot, end], [0.010, 0.009, 0.008, 0.008], "Fruit", sides=4,
                           panel=rng.uniform(0.0, 0.4))
    return []


# --- Árvores de folha larga ---------------------------------------------------------------------

def perpendicular(d):
    ref = UP if abs(d.z) < 0.9 else Vector((1.0, 0.0, 0.0))
    return d.cross(ref).normalized()


def jitter(rng, amount):
    return Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))) * amount


def radius_at(radii, t):
    x = t * (len(radii) - 1)
    i = min(int(x), len(radii) - 2)
    return lerp(radii[i], radii[i + 1], x - i)


class Skeleton:
    """Os galhos como dados (pontos e raios por nível), antes de virar malha: assim dá para medir a
    altura e ajustar a escala antes de gerar a geometria."""

    def __init__(self, rng, sp, v):
        self.rng, self.s, self.v = rng, sp.shape, v
        self.children = self.s["children"][:3] if v.young else self.s["children"]
        self.limbs = []   # (pontos, raios, nível)

    def grow(self, start, direction, length, radius, level):
        s, rng = self.s, self.rng
        steps = (8, 6, 5, 4, 3)[min(level, 4)]
        pts, d = [Vector(start)], Vector(direction).normalized()
        if level == 0:
            # o trecho enterrado sobe na vertical: o anel da base fica plano, exatamente em −SINK
            pts.append(pts[0] + UP * F.SINK)
            length -= F.SINK
        for i in range(steps):
            bias = UP * s["phototropism"] if level < len(self.children) else -UP * 0.08
            d = (d + jitter(rng, s["wiggle"]) + bias).normalized()
            pts.append(pts[-1] + d * (length / steps))
        radii = [radius * lerp(1.0, 0.6, i / (len(pts) - 1)) for i in range(len(pts))]
        self.limbs.append((pts, radii, level))
        if level == len(self.children):
            return
        count = self.children[level]
        if level == 0 and self.v.stems > 1:
            count = max(2, round(count * 0.6))  # vários troncos dividem a copa
        turn = rng.uniform(0, 360)
        candelabra = level == 0 and s.get("candelabra", False)
        for k in range(count):
            # o último continua o eixo, sem deixar toco na ponta; no candelabro (a embaúba), não há eixo: todos os
            # galhos saem juntos do topo do tronco e sobem
            leader = k == count - 1 and not candelabra
            u = (k + rng.random()) / count
            t = 1.0 if leader else lerp(0.9, 1.0, u) if candelabra else lerp(0.55, 0.95, u) if level == 0 else lerp(0.3, 0.95, u)
            p, tan = sample(pts, t)
            az = math.radians(turn + k * GOLDEN + rng.uniform(-20, 20))
            side = Matrix.Rotation(az, 3, tan) @ perpendicular(tan)
            ang = math.radians(rng.uniform(5, 15) if leader else s["branch_angle"][min(level, 1)] + rng.uniform(-10, 10))
            child = (tan * math.cos(ang) + side * math.sin(ang)).normalized()
            ratio = s["length_ratio"][level]
            base = self.v.height * ratio if level == 0 else length * ratio * (1.2 - 0.4 * t)
            self.grow(p, child, base * rng.uniform(0.85, 1.15), max(radius_at(radii, t) * 0.62, 0.005), level + 1)

    def scale(self, k):
        for pts, _, _ in self.limbs:
            for p in pts:
                p.x, p.y, p.z = p.x * k, p.y * k, (p.z + F.SINK) * k - F.SINK

    def top(self):
        return max(p.z for pts, _, _ in self.limbs for p in pts)


def palmate_leaf(part, rng, s, at, d):
    """Folha palmada e peltada, como a da embaúba: o pecíolo longo sai do ramo e, na ponta dele, a lâmina se abre em
    lobos desiguais em volta, como um guarda-chuva caído: as pontas descem."""
    pet = rng.uniform(*s["petiole"])
    tip = at + d * pet + UP * (0.25 * pet)
    part.sweep([at, at + d * (pet * 0.5) + UP * (0.2 * pet), tip], [0.006, 0.005, 0.004], "Leaf", sides=4, panel=0.25)
    lobes = rng.randint(*s["lobes"])
    radius = s["leaf_length"] / 2 * rng.uniform(0.8, 1.15)
    face = (UP * 0.8 + d * 0.35 + jitter(rng, 0.15)).normalized()  # a lâmina olha para cima e um pouco para fora
    ref = perpendicular(face)
    turn = rng.uniform(0, 360)
    tone = rng.uniform(0.0, 0.08)
    for k in range(lobes):
        a = math.radians(turn + 360.0 * k / lobes + rng.uniform(-8, 8))
        out = (Matrix.Rotation(a, 3, face) @ ref).normalized()
        ln = radius * rng.uniform(0.75, 1.0) * (0.75 if k == 0 else 1.0)
        w = face.cross(out).normalized() * (ln * math.pi / lobes * 0.55)
        rows = []
        for f, hw in ((0.0, 0.08), (0.35, 0.8), (0.72, 1.0), (1.0, 0.0)):  # lobo obovado: mais largo perto da ponta
            q = tip + out * (ln * f) - face * (0.35 * ln * f * f)
            rows.append((q - w * hw, q + w * hw))
        part.ribbon(rows, "Leaf", panel=tone)


def twig_leaves(part, rng, s, pts, count):
    """Folhas mais juntas perto da ponta do ramo: opostas e cruzadas (cada par a 90° do anterior) ou,
    com `alternate`, uma por nó, a 137,5° da anterior. Com leaf_shape "palmate", folhas palmadas só na ponta
    (palmate_leaf)."""
    alternate = s.get("alternate", False)
    if s.get("leaf_shape") == "palmate":
        for i in range(count):
            p, tan = sample(pts, 1.0 - 0.25 * (i / max(count - 1, 1)) ** 1.5)
            side = Matrix.Rotation(math.radians(GOLDEN * i + rng.uniform(-15, 15)), 3, tan) @ perpendicular(tan)
            d = (side * 0.8 + tan * 0.35 + jitter(rng, 0.15)).normalized()
            palmate_leaf(part, rng, s, p, d)
        return
    nodes = count if alternate else max(count // 2, 1)
    widest = s.get("leaf_widest", 0.45)
    for i in range(nodes):
        t = 1.0 - 0.85 * (1.0 - (i + 0.5) / nodes) ** (0.6 if alternate else 1.2)
        p, tan = sample(pts, t)
        rot = Matrix.Rotation(math.radians((GOLDEN if alternate else 90) * i + rng.uniform(-15, 15)), 3, tan)
        for sgn in ((1.0,) if alternate else (1.0, -1.0)):
            side = rot @ perpendicular(tan) * sgn
            d = (side * 0.75 + tan * 0.45 + UP * 0.15 + jitter(rng, 0.2)).normalized()
            ln = s["leaf_length"] * rng.uniform(0.8, 1.15)
            w = d.cross(UP)
            w = (w.normalized() if w.length > 1e-3 else perpendicular(d)) * (s["leaf_width"] * rng.uniform(0.85, 1.1) / 2)
            base = p + d * 0.01
            rows = []
            for f, hw in ((0.0, 0.0), (widest, 1.0), (1.0, 0.0)):  # losango: 2 triângulos por folha
                q = base + d * (ln * f) - UP * (0.12 * ln * f * f)
                rows.append((q - w * hw, q + w * hw))
            tone = rng.uniform(0.85, 1.0) if rng.random() < 0.03 else rng.uniform(0.0, 0.08)
            part.ribbon(rows, "Leaf", panel=tone)


def bezier(a, b, c, d, n):
    out = []
    for i in range(n + 1):
        t = i / n
        mt = 1 - t
        out.append(a * mt ** 3 + b * 3 * mt * mt * t + c * 3 * mt * t * t + d * t ** 3)
    return out


def prop_roots(part, rng, v, trunk):
    """Raízes-escora do mangue-vermelho: saem do tronco em alturas variadas, fazem um joelho perto dele
    e descem em arco até a lama; muitas se dividem no caminho e formam um emaranhado."""
    pts, _, _ = trunk
    top = min(3.2, v.height * 0.28)
    r0 = max(v.trunk_diameter * 0.13, 0.012)

    def root(start, out, drop, reach, radius, depth):
        side = Vector((-out.y, out.x, 0.0)) * rng.uniform(-0.25, 0.25) * reach
        end = Vector((start.x, start.y, -F.SINK)) + out * reach + side
        knee = start + out * reach * rng.uniform(0.25, 0.4) + UP * drop * rng.uniform(0.05, 0.3) + jitter(rng, 0.1 * reach)
        c2 = end + UP * (drop * rng.uniform(0.5, 0.9) + F.SINK) - out * reach * rng.uniform(0.0, 0.15) + jitter(rng, 0.1 * reach)
        curve = bezier(start, knee, c2, end, 16)
        part.sweep(curve, [lerp(radius, radius * 0.7, i / 16) for i in range(17)], "Bark", sides=6,
                   panel=rng.uniform(0.15, 0.4))
        if depth < 2:
            for _ in range(rng.choice((0, 1, 1, 2))):
                k = rng.randint(5, 11)
                mid = curve[k]
                if mid.z < 0.25:
                    continue
                b = Matrix.Rotation(math.radians(rng.uniform(-50, 50)), 3, UP) @ out
                root(mid, b, mid.z, reach * rng.uniform(0.35, 0.6), radius * 0.65, depth + 1)

    for i in range(v.prop_roots):
        h = lerp(0.2, top, rng.random() ** 0.8)
        p, _ = sample(pts, min((h + F.SINK) / (pts[-1].z + F.SINK), 1.0))
        a = math.radians(i * GOLDEN + rng.uniform(-25, 25))
        out = Vector((math.cos(a), math.sin(a), 0.0))
        start = p + out * (v.trunk_diameter * 0.4)
        root(start, out, h, 0.5 + h * rng.uniform(0.6, 1.3), r0 * rng.uniform(0.7, 1.1), 0)


def drop_roots(part, rng, v, skeleton):
    """Raízes aéreas que descem retas dos galhos mais baixos até a lama."""
    low = [(pts, radii) for pts, radii, level in skeleton.limbs if level == 1]
    for _ in range(v.drop_roots):
        pts, _ = rng.choice(low)
        p, _ = sample(pts, rng.uniform(0.3, 0.8))
        if p.z < 2.0:
            continue
        n = 10
        curve = [Vector((p.x + rng.uniform(-0.05, 0.05) * i / n, p.y + rng.uniform(-0.05, 0.05) * i / n,
                         lerp(p.z, -F.SINK, i / n))) for i in range(n + 1)]
        part.sweep(curve, [0.018] * (n + 1), "Bark", sides=5, panel=0.3)


def propagules(part, rng, v, twigs):
    """Propágulos do mangue-vermelho: as "canetas" verdes que pendem das pontas dos ramos."""
    for _ in range(v.propagules):
        pts = rng.choice(twigs)
        tip = pts[-1]
        ln = rng.uniform(0.20, 0.30)
        lean = jitter(rng, 0.08)
        curve = [tip - UP * (ln * i / 6) + lean * (i / 6) ** 2 for i in range(7)]
        part.sweep(curve, [0.005, 0.008, 0.011, 0.012, 0.011, 0.008, 0.003], "Fruit", sides=5,
                   panel=rng.uniform(0.0, 0.5))


def pneumatophores(part, rng, s, v, patch=False):
    """Raízes respiratórias em pé na lama. Na árvore, mais densas perto do tronco; no tufo, num
    quadrado de 3 m para espalhar pelo chão do mangue."""
    h0, h1 = s["pneumatophore_height"]
    r0, r1 = s["pneumatophore_radius"]
    for _ in range(v.pneumatophores):
        if patch:
            x, y = rng.uniform(-1.5, 1.5), rng.uniform(-1.5, 1.5)
        else:
            a = rng.uniform(0, 2 * math.pi)
            d = v.trunk_diameter + s["pneumatophore_reach"] * rng.random() ** 1.6
            x, y = d * math.cos(a), d * math.sin(a)
        h, r = rng.uniform(h0, h1), rng.uniform(r0, r1)
        lean = jitter(rng, 0.03)
        lean.z = 0
        base = Vector((x, y, -F.SINK if patch else -0.08))
        curve = [base, Vector((x, y, 0.0))] + [Vector((x, y, 0.0)) + UP * (h * f) + lean * f for f in (0.4, 0.8, 1.0)]
        part.sweep(curve, [r, r, r * 0.9, r * 0.7, r * 0.25], "Bark", sides=5, panel=rng.uniform(0.3, 0.7))


def build_tree(sp, v):
    rng = random.Random(v.seed)
    part = artlib.Part(v.name)
    s = sp.shape
    if v.kind == "patch":
        pneumatophores(part, rng, s, v, patch=True)
        return part.build()

    skeleton = Skeleton(rng, sp, v)
    r = v.trunk_diameter / 2
    for k in range(v.stems):
        if v.stems == 1:
            lean = math.radians(rng.uniform(0, 6))
        else:
            lean = math.radians(rng.uniform(6, 15))
        a = math.radians(k * 360 / v.stems + rng.uniform(-30, 30))
        d = Vector((math.sin(lean) * math.cos(a), math.sin(lean) * math.sin(a), math.cos(lean)))
        rs = r if v.stems == 1 else r * 0.75
        skeleton.grow((0.0, 0.0, -F.SINK), d, v.height * s["trunk_fraction"] + F.SINK, rs, 0)
    # ajusta a escala dos galhos para a ponta mais alta chegar à altura pedida (as folhas somam pouco)
    skeleton.scale((v.height - 0.1 + F.SINK) / (skeleton.top() + F.SINK))
    for pts, _, level in skeleton.limbs:  # galho baixo pousa no chão em vez de atravessá-lo
        if level > 0:
            for q in pts:
                q.z = max(q.z, 0.06)

    last = len(skeleton.children)
    twigs = []
    for pts, radii, level in skeleton.limbs:
        if level == 0:
            radii = [radii[0] * 1.35, radii[1] * 1.12] + radii[2:]  # base do tronco alargada
        sides = (10, 7, 5, 4, 3)[min(level, 4)]
        part.sweep(pts, radii, "Bark", sides=sides, panel=rng.uniform(0.0, 0.15))
        # florida (o ipê na estiagem): sem folhas, com cachos de flores, pequenas e redondas, nas pontas dos ramos
        leaf_s, leaf_count = s, s["leaves_per_twig"]
        if getattr(v, "flowering", False):
            leaf_s = {**s, "leaf_length": 0.11, "leaf_width": 0.10, "leaf_widest": 0.5, "alternate": True}
            leaf_count = int(leaf_count * 1.8)
        if level == last:
            twigs.append(pts)
            twig_leaves(part, rng, leaf_s, pts, leaf_count)
        elif level == last - 1 and level > 0:
            twig_leaves(part, rng, leaf_s, pts, leaf_count)  # folhas também no ramo de baixo
    trunk = skeleton.limbs[0]
    if v.prop_roots:
        prop_roots(part, rng, v, trunk)
    if v.drop_roots:
        drop_roots(part, rng, v, skeleton)
    if v.propagules:
        propagules(part, rng, v, twigs)
    if v.pneumatophores:
        pneumatophores(part, rng, s, v)
    return part.build()


# --- Salsa-da-praia: tapete de estolões ----------------------------------------------------------

# contorno da folha em "pé de cabra", da base, em frações do comprimento (x) e da meia-largura (y)
GOAT_FOOT = [(0.05, 0.35), (0.25, 0.85), (0.5, 1.0), (0.75, 0.9), (0.95, 0.55), (1.0, 0.2), (0.86, 0.0)]
GOAT_FOOT = GOAT_FOOT + [(x, -y) for x, y in reversed(GOAT_FOOT[:-1])]


def goat_foot_leaf(part, rng, s, at, heading):
    """Pecíolo do nó para cima e a lâmina bilobada no topo, mais larga que comprida, um pouco dobrada
    ao longo da nervura."""
    ln = rng.uniform(*s["petiole"])
    elev = math.radians(rng.uniform(45, 75))
    az = heading + rng.uniform(-1.4, 1.4)
    d = Vector((math.cos(elev) * math.cos(az), math.cos(elev) * math.sin(az), math.sin(elev)))
    tip = at + d * ln
    part.sweep([at, at + d * ln * 0.5 + UP * 0.01, tip], [0.0018] * 3, "Leaf", sides=3, panel=0.2)
    L = rng.uniform(*s["leaf_length"])
    W = L * s["leaf_width_ratio"] * rng.uniform(0.9, 1.1)
    f = Vector((math.cos(az), math.sin(az), 0.0))
    f = (f + UP * rng.uniform(0.0, 0.35)).normalized()
    side = f.cross(UP).normalized()
    up = side.cross(f).normalized()
    if up.z < 0:
        up = -up
    tone = rng.uniform(0.0, 0.12) if rng.random() > 0.05 else rng.uniform(0.7, 1.0)

    def point(x, y):
        return tip + f * (L * x) + side * (W / 2 * y) + up * (0.10 * L * y * y)

    outline = [point(x, y) for x, y in GOAT_FOOT]
    for a, b in zip(outline, outline[1:]):
        part.quad([tip, a, b], "Leaf", normal=up, panel=tone)


def beach_flower(part, rng, at):
    """Flor em funil, rosa-arroxeada, num pedúnculo curto."""
    top = at + Vector((rng.uniform(-0.03, 0.03), rng.uniform(-0.03, 0.03), rng.uniform(0.06, 0.12)))
    part.sweep([at, top], [0.002, 0.002], "Bark", sides=3, panel=0.2)
    m = Matrix.Translation(top) @ UP.rotation_difference((top - at).normalized()).to_matrix().to_4x4()
    part.transformed(m, lambda: part.lathe([(0.003, 0.0), (0.006, 0.02), (0.022, 0.045), (0.026, 0.05)],
                                           "Fruit", 10, panel=rng.uniform(0.0, 0.2)))


def vine_patch(part, rng, sp, v):
    s = sp.shape
    half = s["patch"] / 2

    def runner(start, heading, n, depth):
        pts, h = [start], heading
        for i in range(n):
            h += rng.uniform(-0.3, 0.3)
            step = rng.uniform(*s["node_spacing"])
            q = pts[-1] + Vector((math.cos(h), math.sin(h), 0.0)) * step
            if abs(q.x) > half or abs(q.y) > half:  # volta para dentro do quadrado
                h += math.pi * 0.7
                q = pts[-1] + Vector((math.cos(h), math.sin(h), 0.0)) * step
            q.z = 0.008 + 0.01 * rng.random()
            pts.append(q)
        part.sweep(pts, [0.0035] * len(pts), "Bark", sides=4, panel=rng.uniform(0.1, 0.4))
        for k, q in enumerate(pts):
            if k == 0 or rng.random() < 0.15:  # enraíza nos nós
                part.sweep([q, Vector((q.x, q.y, -0.1)), Vector((q.x + rng.uniform(-0.05, 0.05), q.y, -F.SINK))],
                           [0.002] * 3, "Bark", sides=3, panel=0.4)
            if k == 0:
                continue
            goat_foot_leaf(part, rng, s, q, h)
            if rng.random() < 0.06:
                beach_flower(part, rng, q)
            if depth == 0 and k > 2 and rng.random() < 0.12:
                runner(q, h + rng.choice((-1.0, 1.0)) * rng.uniform(0.6, 1.2), n // 2, 1)

    for _ in range(v.stems):
        start = Vector((rng.uniform(-half, half) * 0.6, rng.uniform(-half, half) * 0.6, 0.01))
        runner(start, rng.uniform(0, 2 * math.pi), rng.randint(14, 24), 0)


# --- Ciperácea: touceira --------------------------------------------------------------------------

def sedge_tuft(part, rng, sp, v):
    s, H = sp.shape, v.height
    part.lathe([(0.035, -F.SINK), (0.04, 0.0), (0.03, 0.06), (0.0, 0.09)], "Leaf", 10, panel=0.75)  # bainhas
    for _ in range(rng.randint(*s["blades"])):
        az = rng.uniform(0, 360)
        a = math.radians(az)
        base = Vector((0.022 * math.cos(a), 0.022 * math.sin(a), 0.05))
        pts = centerline(base, az, rng.uniform(55, 86), rng.uniform(40, 110), H * rng.uniform(0.55, 0.95), n=8)
        tone = rng.uniform(0.8, 1.0) if rng.random() < 0.15 else rng.uniform(0.0, 0.15)
        rows = []
        for i, q in enumerate(pts):
            t = i / (len(pts) - 1)
            d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            w = d.cross(UP)
            w = (w.normalized() if w.length > 1e-3 else perpendicular(d)) * (0.0045 * (1.0 - t ** 1.5))
            rows.append((q - w, q + w))
        part.ribbon(rows, "Leaf", panel=tone)
    for _ in range(rng.randint(*s["culms"])):
        az = rng.uniform(0, 360)
        a = math.radians(az)
        base = Vector((0.01 * math.cos(a), 0.01 * math.sin(a), 0.05))
        top_h = H * rng.uniform(0.82, 0.97) - 0.05
        pts = centerline(base, az, rng.uniform(80, 88), 8.0, top_h, n=6)
        part.sweep(pts, [0.0028] * len(pts), "Leaf", sides=3, panel=0.1)
        top = pts[-1]
        for b in range(rng.randint(3, 4)):  # brácteas da umbela
            baz = rng.uniform(0, 360)
            bp = centerline(top, baz, rng.uniform(-5, 30), 40.0, rng.uniform(0.08, 0.22), n=5)
            rows = []
            for i, q in enumerate(bp):
                t = i / (len(bp) - 1)
                d = (bp[min(i + 1, len(bp) - 1)] - bp[max(i - 1, 0)]).normalized()
                w = d.cross(UP)
                w = (w.normalized() if w.length > 1e-3 else perpendicular(d)) * (0.004 * (1.0 - t))
                rows.append((q - w, q + w))
            part.ribbon(rows, "Leaf", panel=0.1)
        for k in range(rng.randint(8, 12)):  # espiguetas
            c = top + jitter(rng, 0.018) + UP * 0.01
            m = Matrix.Translation(c) @ UP.rotation_difference((c - top + UP * 0.01).normalized()).to_matrix().to_4x4()
            part.transformed(m, lambda: part.lathe([(0.0, 0.0), (0.006, 0.006), (0.005, 0.016), (0.0, 0.022)],
                                                   "Fruit", 6, panel=rng.uniform(0.0, 0.4)))


# --- Grama genérica -------------------------------------------------------------------------------

def smoothstep(e0, e1, x):
    t = min(max((x - e0) / (e1 - e0), 0.0), 1.0)
    return t * t * (3.0 - 2.0 * t)


def grass_blade(part, rng, base, az, elev, bend, length, width, dry, sink, n=9):
    """Folha de gramínea: lâmina linear dobrada em V na nervura (pega luz dos dois lados), mais larga no
    primeiro terço e afinando até a ponta, que cede ao próprio peso; gira um pouco em torno de si. Começa
    `sink` abaixo do chão. Cor de vértice: R mistura viva e seca (a ponta seca primeiro), G escurece a base,
    como a sombra dentro da touceira."""
    a = math.radians(az)
    pts = [Vector((base.x, base.y, -sink)), Vector(base)]
    for i in range(1, n + 1):
        t = (i - 0.5) / n
        e = math.radians(elev - bend * t * t)
        d = Vector((math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)))
        q = pts[-1] + d * (length / n)
        q.z = max(q.z, 0.01)
        pts.append(q)
    side0 = Vector((-math.sin(a), math.cos(a), 0.0))
    twist = rng.uniform(-0.9, 0.9)
    tone = rng.uniform(0.85, 1.0) if dry else rng.uniform(0.0, 0.18)
    tip_dry = 0.0 if dry else rng.uniform(0.15, 0.55)
    bm, mi = part.bm, part.slot("Leaf")
    rows, s = [], 0.0
    last = len(pts) - 1
    for i, q in enumerate(pts):
        if i:
            s += (q - pts[i - 1]).length
        t = max(i - 1, 0) / (last - 1)  # 0 no chão, 1 na ponta
        d = (pts[min(i + 1, last)] - pts[max(i - 1, 0)]).normalized()
        side = Quaternion(d, twist * t) @ side0
        side = (side - d * side.dot(d)).normalized()
        normal = side.cross(d).normalized()
        r = min(tone + tip_dry * t ** 3, 1.0)
        g = 0.6 * (1.0 - smoothstep(0.0, 0.45, t)) if i else 0.6
        if i == last:
            rows.append(([bm.verts.new(q)], [0.0], s, (r, g)))
            continue
        w = width * (0.55 + 0.45 * smoothstep(0.0, 0.3, t)) * (1.0 - t ** 2.5) / 2.0
        fold = normal * (w * 0.45)
        rows.append(([bm.verts.new(q - side * w), bm.verts.new(q + fold), bm.verts.new(q + side * w)],
                     [0.0, w, 2.0 * w], s, (r, g)))
    for (va, ua, sa, ca), (vb, ub, sb, cb) in zip(rows, rows[1:]):
        if len(vb) == 3:
            faces = [((va[0], ua[0], sa, ca), (va[1], ua[1], sa, ca), (vb[1], ub[1], sb, cb), (vb[0], ub[0], sb, cb)),
                     ((va[1], ua[1], sa, ca), (va[2], ua[2], sa, ca), (vb[2], ub[2], sb, cb), (vb[1], ub[1], sb, cb))]
        else:
            faces = [((va[0], ua[0], sa, ca), (va[1], ua[1], sa, ca), (vb[0], ua[1], sb, cb)),
                     ((va[1], ua[1], sa, ca), (va[2], ua[2], sa, ca), (vb[0], ua[1], sb, cb))]
        for corners in faces:
            f = bm.faces.new([c[0] for c in corners])
            f.material_index = mi
            f.smooth = True
            for loop, (_, u, vv, (cr, cg)) in zip(f.loops, corners):
                loop[part.uv].uv = (u, vv)
                loop[part.color] = (cr, cg, 0.0, 1.0)


def grass_tuft(part, rng, center, blades, height, spread, dry, sink, width):
    """Touceira: folhas saindo de uma coroa de raio `spread`; as do meio mais em pé e mais longas, as da
    borda mais abertas e caídas."""
    cx, cy = center
    for _ in range(blades):
        rr = math.sqrt(rng.random())  # 0 no centro da coroa, 1 na borda
        pa = rng.uniform(0, 2 * math.pi)
        base = Vector((cx + spread * 0.45 * rr * math.cos(pa), cy + spread * 0.45 * rr * math.sin(pa), 0.0))
        az = math.degrees(pa) + rng.uniform(-35, 35)
        is_dry = rng.random() < dry
        elev = lerp(87.0, 60.0, rr) + rng.uniform(-8, 3)
        bend = rng.uniform(15, 50) + (40 if is_dry else 0) + 25 * rr
        length = height * lerp(1.1, 0.7, rr) * rng.uniform(0.7, 1.05) * (0.8 if is_dry else 1.0)
        grass_blade(part, rng, base, az, elev, bend, length, rng.uniform(*width), is_dry, sink)


def grass_culm(part, rng, base, height):
    """Haste florida: colmo quase reto e uma panícula de ramos curtos com espiguetas."""
    az = rng.uniform(0, 360)
    pts = centerline(base, az, rng.uniform(78, 88), rng.uniform(8, 25), height, n=8)
    part.sweep(pts, [lerp(0.0016, 0.0008, i / (len(pts) - 1)) for i in range(len(pts))], "Leaf", sides=3,
               panel=rng.uniform(0.3, 0.6))
    for b in range(rng.randint(7, 11)):
        t = lerp(0.72, 0.98, b / 10)
        at, d = sample(pts, t)
        baz = rng.uniform(0, 360)
        side = Vector((math.cos(math.radians(baz)), math.sin(math.radians(baz)), 0.0))
        branch_dir = (d * 0.75 + side * 0.55).normalized()
        blen = rng.uniform(0.04, 0.09) * (1.2 - t)
        tip = at + branch_dir * blen + d * blen * 0.25
        part.sweep([at, at.lerp(tip, 0.5) + d * blen * 0.05, tip], [0.0006, 0.0005, 0.0004], "Leaf", sides=3,
                   panel=rng.uniform(0.3, 0.6))
        axis = (d * 0.7 + branch_dir * 0.5).normalized()
        for k in range(rng.randint(4, 7)):  # espiguetas presas ao ramo, apontando para a ponta
            c = at.lerp(tip, (k + 1.5) / 8)
            m = Matrix.Translation(c) @ UP.rotation_difference(axis).to_matrix().to_4x4()
            part.transformed(m, lambda: part.lathe([(0.0, 0.0), (0.0011, 0.0016), (0.0009, 0.0038), (0.0, 0.005)],
                                                   "Fruit", 4, panel=rng.uniform(0.0, 0.7)))


def grass(part, rng, sp, v):
    if v.kind != "mancha":
        grass_tuft(part, rng, (0.0, 0.0), v.blades, v.height, v.spread, v.dry, v.sink, v.width)
        for _ in range(v.culms):
            a = rng.uniform(0, 2 * math.pi)
            base = Vector((0.02 * math.cos(a), 0.02 * math.sin(a), 0.0))
            grass_culm(part, rng, base, v.height * rng.uniform(1.45, 1.85))
        return
    # mancha: touceiras pequenas num disco de contorno irregular, mais ralas e mais baixas na borda
    half = v.size / 2
    left = v.blades
    lobes = [rng.uniform(0.75, 1.0) for _ in range(7)]
    phase = rng.uniform(0, 2 * math.pi)
    while left > 0:
        x, y = rng.uniform(-half, half), rng.uniform(-half, half)
        ang = math.atan2(y, x) + phase
        edge = half * (lobes[int((ang % (2 * math.pi)) / (2 * math.pi) * 7) % 7] * 0.6 +
                       0.4 * (0.85 + 0.15 * math.sin(3 * ang)))
        r = math.hypot(x, y) / edge
        density = 1.0 - smoothstep(0.55, 1.0, r)
        if rng.random() > density:
            continue
        n = min(left, rng.randint(5, 13))
        left -= n
        h = v.height * rng.uniform(0.6, 1.15) * lerp(1.0, 0.6, smoothstep(0.4, 1.0, r))
        local_dry = v.dry * rng.uniform(0.0, 2.5)
        grass_tuft(part, rng, (x, y), n, h, rng.uniform(0.025, 0.06), local_dry, v.sink, v.width)


# --- Mandacaru: cacto de costelas -----------------------------------------------------------------

def cactus(part, rng, sp, v):
    s = sp.shape
    ribs, depth = s["ribs"], s["rib_depth"]

    def groove(a):
        """0 na crista da costela, 1 no fundo do sulco."""
        return (1.0 - math.cos(ribs * a)) / 2

    def shape(a):
        return 1.0 - depth * groove(a) ** 0.5  # crista fina, sulco largo

    def shade(a):
        return 0.6 * groove(a) ** 1.2  # o fundo do sulco escurece

    def areoles(frames, radii, dist):
        """Aréolas na crista de cada costela: um tufo de feltro claro e espinhos amarelados, radiais em
        volta e centrais para fora."""
        total = dist[-1]
        k, step = 0, s["areole_spacing"]
        d = step * rng.uniform(0.3, 1.0)
        while d < total - 0.05:
            while dist[k + 1] < d:
                k += 1
            u = (d - dist[k]) / (dist[k + 1] - dist[k])
            c0, n0, b0 = frames[k]
            c1, n1, b1 = frames[k + 1]
            c, n, b = c0.lerp(c1, u), n0.lerp(n1, u).normalized(), b0.lerp(b1, u).normalized()
            r = lerp(radii[k], radii[k + 1], u)
            t = n.cross(b).normalized()
            for rib in range(ribs):
                a = 2.0 * math.pi * rib / ribs
                out = (math.cos(a) * n + math.sin(a) * b).normalized()
                p0 = c + out * (r * shape(a))
                side = t.cross(out).normalized()
                # feltro: um losango pequeno, claro
                part.quad([p0 + t * 0.005, p0 + side * 0.004, p0 - t * 0.005, p0 - side * 0.004], "Bark",
                          normal=out, panel=0.75)
                spines = [(rng.uniform(0, 2 * math.pi), 0.25) for _ in range(rng.randint(*s["radial_spines"]))]
                spines += [(rng.uniform(0, 2 * math.pi), 0.9) for _ in range(rng.randint(*s["central_spines"]))]
                for ang, lift in spines:
                    sd = (math.cos(ang) * t + math.sin(ang) * side) * (1.0 - lift) + out * lift
                    sd = sd.normalized()
                    ln = rng.uniform(*s["spine_length"]) * (1.4 if lift > 0.5 else 1.0)
                    w = sd.cross(out)
                    w = (w.normalized() if w.length > 1e-3 else side) * 0.0008
                    part.quad([p0 - w, p0 + w, p0 + sd * ln], "Bark", panel=rng.uniform(0.85, 1.0))
            d += step * rng.uniform(0.85, 1.15)

    def column(path, radius):
        """Ramo verde de costelas, com os gomos (articulações) estreitando a cada 0,6-1,1 m, o topo em
        cúpula, a cor mais velha embaixo e as aréolas."""
        seg = rng.uniform(*s["segment"])
        dense, dist = [path[0]], [0.0]
        for a, b in zip(path, path[1:]):
            n = max(1, int((b - a).length / 0.06))
            for i in range(1, n + 1):
                dense.append(a.lerp(b, i / n))
                dist.append(dist[-1] + (b - a).length / n)
        # topo arredondado: troca o último trecho (um raio de comprimento) por uma cúpula com pontos próprios
        end, tail = dense[-1], (dense[-1] - dense[-2]).normalized()
        while len(dense) > 2 and (end - dense[-1]).length < radius:
            dense.pop()
            dist.pop()
        center = end - tail * radius
        radii = []
        for dd in dist:
            frac = (dd % seg) / seg
            joint = min(frac, 1.0 - frac)
            radii.append(radius * (1.0 - 0.10 * max(0.0, 1.0 - joint / 0.08)))
        body = len(dense)
        for k in range(1, 7):
            th = math.pi / 2 * k / 6
            q = center + tail * (radius * math.sin(th))
            dist.append(dist[-1] + (q - dense[-1]).length)
            dense.append(q)
            radii.append(radius * max(math.cos(th), 0.02))
        # cor: verde novo no topo, mais seco e acinzentado perto do chão e nas partes velhas
        tone = [min(0.75, max(0.0, 0.7 - q.z * 0.45)) + rng.uniform(-0.03, 0.03) for q in dense]
        tone = [max(0.0, t) for t in tone]
        frames = part.sweep(dense, radii, "Leaf", sides=ribs * 6, panel=tone, shape=shape, shade=shade)
        areoles(frames[:body], radii[:body], dist[:body])

    arm_r = s["arm_diameter"] / 2
    H = v.height
    if v.young:
        path = [Vector((0, 0, -F.SINK)), Vector((0, 0, 0)), Vector((0.02, 0.0, H * 0.5)), Vector((0.0, 0.03, H))]
        column(path, v.trunk_diameter / 2)
        return
    trunk_h = min(1.3, 0.28 * H)
    trunk = [Vector((rng.uniform(-0.01, 0.01), rng.uniform(-0.01, 0.01), lerp(-F.SINK, trunk_h, k / 8))) for k in range(9)]
    trunk[0].x = trunk[0].y = trunk[1].x = trunk[1].y = 0.0  # base vertical: anel plano em −SINK
    part.sweep(trunk, [v.trunk_diameter / 2 * lerp(1.15, 0.9, k / 8) * (0.75 if k == 8 else 1.0) for k in range(9)], "Bark", sides=40,
               panel=[0.25 + rng.uniform(-0.05, 0.05) for _ in trunk],
               shape=lambda a: 1.0 - 0.06 * ((1.0 - math.cos(11 * a + 0.3 * math.sin(3 * a))) / 2),
               shade=lambda a: 0.35 * ((1.0 - math.cos(11 * a + 0.3 * math.sin(3 * a))) / 2) ** 2)
    # o eixo central continua o tronco até o topo
    column([Vector((0, 0, trunk_h - 0.35)), Vector((0.03, 0.0, trunk_h + (H - trunk_h) * 0.5)), Vector((0.0, 0.04, H))],
           arm_r * 1.15)
    turn = rng.uniform(0, 360)
    for i in range(v.stems):
        a = math.radians(turn + i * GOLDEN + rng.uniform(-15, 15))
        out = Vector((math.cos(a), math.sin(a), 0.0))
        z0 = rng.uniform(trunk_h * 0.75, trunk_h + 1.0)
        start = out * (arm_r * 0.3) + UP * z0  # nasce dentro do eixo: a ponta aberta do braço fica escondida
        reach = rng.uniform(0.25, 0.6)
        elbow = bezier(start, start + out * reach * 0.7, start + out * reach + UP * 0.15,
                       start + out * reach + UP * 0.5, 6)
        top = elbow[-1] + UP * max(H * rng.uniform(0.6, 0.95) - elbow[-1].z, 0.4) + jitter(rng, 0.08)
        top.z = min(top.z, H - 0.05)
        column(elbow + [top], arm_r * rng.uniform(0.85, 1.05))
        if rng.random() < 0.3:  # um braço secundário saindo do braço
            mid = elbow[-1].lerp(top, rng.uniform(0.3, 0.6))
            b = Matrix.Rotation(math.radians(rng.choice((-70, 70))), 3, UP) @ out
            mid = mid - b * arm_r * 0.5  # também nasce dentro do braço de onde sai
            el2 = bezier(mid, mid + b * 0.2, mid + b * 0.35 + UP * 0.1, mid + b * 0.35 + UP * 0.35, 5)
            top2 = el2[-1] + UP * max(top.z * rng.uniform(0.85, 1.0) - el2[-1].z, 0.3)
            column(el2 + [top2], arm_r * 0.8)


# --- Carnaúba: palmeira de leque ------------------------------------------------------------------

def fan_leaf(part, rng, s, base, direction, petiole_len, diameter, tone, dry=False):
    """Pecíolo achatado, grosso na base e com espinhos curvos nas bordas, e a lâmina em leque plissado:
    os segmentos são dobras em V (crista e vinco), unidos até a metade do raio numa superfície contínua
    e soltos daí para fora, estreitando e caindo até as pontas, que secam. O leque todo dobra um pouco
    ao longo do eixo, para cima. Os vincos ficam na sombra (canal G)."""
    d = direction.normalized()
    side = d.cross(UP)
    side = side.normalized() if side.length > 1e-3 else perpendicular(d)
    n_p = 10
    pts = [base + d * (petiole_len * t) - UP * (0.12 * petiole_len * t * t) for t in (i / n_p for i in range(n_p + 1))]
    radii = [lerp(0.05, 0.017, (i / n_p) ** 0.6) for i in range(n_p + 1)]
    flat = lambda a: 1.0 - 0.42 * abs(math.sin(a)) ** 1.5  # seção achatada, com bordas
    pet_tone = [min(1.0, lerp(0.45, 0.1, i / n_p) + tone) for i in range(n_p + 1)]  # base amarelada
    frames = part.sweep(pts, radii, "Leaf", sides=8, panel=pet_tone, shape=flat,
                        shade=lambda a: 0.25 * abs(math.cos(a)) ** 6)
    for i in range(2, n_p):  # espinhos curvos nas bordas
        c, _, _ = frames[i]
        for sgn in (1.0, -1.0):
            if rng.random() < 0.6:
                at = c + side * (sgn * radii[i] * 0.95)
                hook = (side * sgn - (pts[i] - pts[i - 1]).normalized() * 0.7).normalized()
                ln = rng.uniform(0.012, 0.025)
                part.quad([at - UP * 0.0025, at + UP * 0.0025, at + hook * ln + UP * 0.002], "Bark", panel=0.95)
    hub = pts[-1]
    fwd = (pts[-1] - pts[-2]).normalized()
    fs = fwd.cross(UP)
    fs = fs.normalized() if fs.length > 1e-3 else side
    tilt = Matrix.Rotation(math.radians(rng.uniform(-40, -20)), 3, fs)  # o leque se ergue para o céu
    fwd = tilt @ fwd
    fan_up = fs.cross(fwd).normalized()
    if fan_up.z < 0:
        fan_up = -fan_up
    R = diameter / 2
    n = s["segments"]
    span = math.radians(s["fan_angle"])
    droop_k = 1.3 if dry else s.get("droop", 0.45)  # o buriti tem as pontas dos segmentos bem caídas
    pleat = 0.032 * diameter  # altura da dobra na metade do raio (estimativa)

    def point(f, th, ridge, narrow=1.0):
        v = math.cos(th) * fwd + math.sin(th) * fs
        lift = 0.14 * R * f * abs(math.sin(th)) ** 1.5  # o leque dobra para cima ao longo do eixo
        fold = pleat * min(f / 0.5, 1.0) * (1.0 if ridge else -1.0) * narrow
        sag = droop_k * R * max(f - 0.35, 0.0) ** 2 * (0.6 + 0.8 * abs(th) / (span / 2))
        return hub + v * (R * f) + fan_up * (lift + fold) - UP * sag

    def color(f, ridge, jitter_r=0.0):
        r = tone + jitter_r + (0.45 * max(f - 0.85, 0.0) / 0.15 if not dry else 0.0)  # pontas secas
        return (min(1.0, r), 0.0 if ridge else 0.35)

    # metade de dentro: uma superfície contínua, cristas e vincos alternados
    cols = 2 * n + 1
    inner_f = (0.02, 0.1, 0.2, 0.3, 0.4, 0.5)
    grid, cg = [], []
    for f in inner_f:
        row, crow = [], []
        for j in range(cols):
            th = -span / 2 + span * j / (cols - 1)
            ridge = j % 2 == 1
            row.append(point(f, th, ridge))
            crow.append(color(f, ridge))
        grid.append(row)
        cg.append(crow)
    part.grid(grid, "Leaf", cg)
    # metade de fora: cada segmento solto, estreitando até a ponta
    outer_f = (0.5, 0.6, 0.7, 0.8, 0.9, 0.97, 1.0)
    for k in range(n):
        th_mid = -span / 2 + span * (2 * k + 1) / (cols - 1)
        half = span / (cols - 1)
        jr = rng.uniform(-0.03, 0.05)
        length = rng.uniform(0.93, 1.04)
        g, cgk = [], []
        for f in outer_f:
            narrow = lerp(1.0, 0.12, ((f - 0.5) / 0.5) ** 1.3)
            fr = 0.5 + (f - 0.5) * length
            g.append([point(fr, th_mid - half * narrow, False, narrow), point(fr, th_mid, True, narrow),
                      point(fr, th_mid + half * narrow, False, narrow)])
            cgk.append([color(f, False, jr), color(f, True, jr), color(f, False, jr)])
        part.grid(g, "Leaf", cgk)


def leaf_base_stub(part, rng, start, out):
    """Base de pecíolo velha, presa ao estipe: uma placa curva e gasta, rente ao tronco, mais larga embaixo,
    abrindo um pouco para fora no topo, com o entalhe em V da base bifurcada. Elas se sobrepõem como
    escamas e formam a espiral."""
    ln = rng.uniform(0.08, 0.13)
    w0, w1 = rng.uniform(0.06, 0.08), rng.uniform(0.035, 0.05)
    side = UP.cross(out).normalized()
    tone = rng.uniform(0.35, 0.75)
    rows, cols = [], []
    for k in range(6):
        t = k / 5
        w = lerp(w0, w1, t) / 2
        lean = 0.035 * t * t  # o topo se afasta do tronco
        notch = 0.35 * ln * max(t - 0.7, 0.0) / 0.3  # o meio do topo desce: entalhe em V
        c = start + UP * (ln * t) + out * (lean + 0.004)
        rows.append([c - side * w - out * 0.008, c + out * 0.006 - UP * notch, c + side * w - out * 0.008])
        cols.append([(tone, 0.3), (tone, 0.05), (tone, 0.3)])
    part.grid(rows, "Bark", cols)


def fan_palm(part, rng, sp, v):
    s = sp.shape
    h = 0.0 if v.young else v.height - 1.6  # o estipe vai até a base da copa
    r = v.trunk_diameter / 2
    if not v.young:
        # estipe: anéis das cicatrizes das folhas, fendas finas e cor mais clara e gasta embaixo
        pts, radii, tone, z = [], [], [], -F.SINK
        while z < h:
            ring = math.cos(2.0 * math.pi * z / 0.09) ** 6
            radii.append(r * (1.0 + 0.25 * math.exp(-max(z, 0.0) / 0.4)) * (1.0 - 0.1 * max(z, 0.0) / h) + 0.005 * ring)
            pts.append(Vector((0.0, 0.0, z)))
            tone.append(min(1.0, 0.18 + 0.22 * ring + 0.25 * (1.0 - max(z, 0.0) / h) + rng.uniform(-0.04, 0.04)))
            z += 0.03
        pts.append(Vector((0.0, 0.0, h)))
        radii.append(r * 0.88)
        tone.append(0.2)
        part.sweep(pts, radii, "Bark", sides=20, panel=tone,
                   shade=lambda a: 0.22 * ((1.0 - math.cos(9 * a + 0.6 * math.sin(4 * a))) / 2) ** 4)
        # bases dos pecíolos velhos, em espiral, na parte de baixo do estipe: placas rentes e sobrepostas
        zb, i = 0.1, 0
        while zb < min(s["leaf_bases"], h - 1.0):
            a = math.radians(i * GOLDEN)
            out = Vector((math.cos(a), math.sin(a), 0.0))
            leaf_base_stub(part, rng, out * (r * 0.98) + UP * zb, out)
            zb += 0.018
            i += 1
    # topo do estipe: bainhas que envolvem a base das folhas
    z0 = -F.SINK if v.young else h - 0.3
    part.lathe([(r * 1.0, z0), (r * 1.3, h + 0.3), (r * 1.15, h + 0.6), (r * 0.6, h + 0.8), (0.0, h + 0.85)],
               "Bark", 20, panel=0.4)
    # copa esférica: folhas em espiral, as novas para cima, as velhas abertas ou caídas
    count = s["leaves"] if not v.young else 12
    turn = rng.uniform(0, 360)
    for i in range(count):
        age = i / max(count - 1, 1)
        az = math.radians(turn + i * GOLDEN)
        elev = math.radians(lerp(80, -5, age) + rng.uniform(-8, 8))
        if v.young:
            elev = math.radians(lerp(80, 25, age) + rng.uniform(-6, 6))
        d = Vector((math.cos(elev) * math.cos(az), math.cos(elev) * math.sin(az), math.sin(elev)))
        base = Vector((math.cos(az) * r * 0.6, math.sin(az) * r * 0.6, h + 0.75 - 0.35 * age))
        pet = rng.uniform(*s["petiole"]) * (0.8 if v.young else 1.0)
        diam = rng.uniform(*s["blade_diameter"]) * (0.85 if v.young else 1.0)
        fan_leaf(part, rng, s, base, d, pet, diam, rng.uniform(0.0, 0.1) + 0.15 * age)
    if not v.young:
        for _ in range(rng.randint(2, 4)):  # folhas secas penduradas
            az = math.radians(rng.uniform(0, 360))
            d = Vector((math.cos(az) * 0.25, math.sin(az) * 0.25, -1.0)).normalized()
            base = Vector((math.cos(az) * r, math.sin(az) * r, h + 0.2))
            fan_leaf(part, rng, s, base, d, 1.1, 0.75, rng.uniform(0.85, 1.0), dry=True)
        for _ in range(s["inflorescences"]):  # cachos longos que passam das folhas
            az = math.radians(rng.uniform(0, 360))
            out = Vector((math.cos(az), math.sin(az), 0.0))
            start = out * r + UP * (h + 0.4)
            ln = rng.uniform(1.5, 2.6)
            axis = bezier(start, start + out * ln * 0.45 + UP * ln * 0.35, start + out * ln * 0.9 + UP * ln * 0.1,
                          start + out * ln - UP * ln * 0.25, 12)
            part.sweep(axis, [0.012] * 13, "Fruit", sides=5, panel=0.2)
            for k in range(4, 13):
                p0 = axis[k]
                bd = (jitter(rng, 1.0) * 0.6 - UP * 0.8).normalized()
                br = [p0 + bd * (0.3 * t) for t in (0.0, 0.5, 1.0)]
                part.sweep(br, [0.004] * 3, "Fruit", sides=3, panel=0.3)
                for q in br[1:]:
                    for _ in range(3):
                        c = q + jitter(rng, 0.03)
                        m = Matrix.Translation(c)
                        part.transformed(m, lambda: part.lathe([(0.0, -0.012), (0.011, -0.004), (0.011, 0.004), (0.0, 0.012)],
                                                               "Fruit", 6, panel=rng.uniform(0.0, 0.6)))


# --- Pedras (bioma Comum) -------------------------------------------------------------------------

def smin(a, b, k):
    """Mínimo suave: a quina entre dois planos vira um arredondado de raio ~k."""
    return -k * math.log(math.exp(-a / k) + math.exp(-b / k))


def voronoi_cell(p):
    """Distância ao ponto mais próximo (F1) e ao segundo (F2) de uma grade de Voronoi de célula 1, e o
    ponto mais próximo (para sortear algo por célula)."""
    d, pts = noise.voronoi(p, distance_metric="DISTANCE")
    return d[0], d[1], pts[0]


def stone_body(part, rng, sp, v, center, radii, cuts, subdiv, cracks=0, chips=0):
    """Uma pedra: icosfera nos raios `radii`, cortada por `cuts` planos de fratura com quinas suaves, com
    lascas conchoidais nas quinas, `cracks` fendas que a atravessam e o relevo da superfície (ruído em
    três escalas e o que a espécie pede: camadas, alvéolos, laminação, cavidades, fraturas do topo).
    Devolve os índices dos vértices e, por índice, (R, G) da cor: R = manchas (a cor seca), G = sombra.
    Índices, e não vértices: a próxima icosfera invalida as referências aos vértices de antes."""
    s = sp.shape
    flat = s.get("flat", False)
    off = Vector([rng.uniform(-500.0, 500.0) for _ in range(3)])
    # no Blender 5, subdivisions=1 já é o icosaedro (20 faces): detail 5 = 20 mil triângulos
    geom = bmesh.ops.create_icosphere(part.bm, subdivisions=subdiv + 1, radius=1.0)
    verts = [x for x in geom["verts"] if x.is_valid]  # a operação devolve também vértices que fundiu
    rx, ry, rz = radii
    size = (rx + ry + rz) / 3
    c0 = Vector(center)
    # planos de fratura: normais sorteadas; nas lajes, quase todos verticais (as bordas da laje) e um
    # no topo, quase horizontal (a face da camada)
    planes = []
    for i in range(cuts):
        if flat and i == 0:
            n = Vector((rng.uniform(-0.08, 0.08), rng.uniform(-0.08, 0.08), 1.0)).normalized()
            d = rng.uniform(0.55, 0.7)
        else:
            az = rng.uniform(0.0, 2.0 * math.pi)
            el = rng.uniform(-0.15, 0.2) if flat else rng.uniform(-0.3, 0.9)
            n = Vector((math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el)))
            d = rng.uniform(0.45, 0.75)
        planes.append((n, d))
    n0 = len(part.bm.verts) - len(verts)  # os vértices desta pedra são os do fim da lista
    crack_list = []
    for _ in range(cracks):
        az = rng.uniform(0.0, math.pi)
        el = rng.uniform(-0.25, 0.25) if not flat else rng.uniform(-0.1, 0.1)
        n = Vector((math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el)))
        at = c0 + Vector((rng.uniform(-0.3, 0.3) * rx, rng.uniform(-0.3, 0.3) * ry, rng.uniform(-0.2, 0.4) * rz))
        # largura de 2,5 a 4 cm: mais fina que isso, a fenda cai entre os vértices e sai tracejada
        crack_list.append((at, n, rng.uniform(0.025, 0.04), rng.uniform(0.012, 0.022), size * rng.uniform(0.7, 1.6)))

    def crack_dist(co, at, n):
        # a fenda serpenteia: uma reta cruzaria os triângulos e sairia serrilhada
        return (co - at).dot(n) + 0.03 * noise.noise((co - at) * 4.0 + off) + 0.008 * noise.noise((co - at) * 18.0 - off)

    top_cell = s.get("top_cracks")

    def top_crack(co):
        wv = co + Vector((noise.noise(co * 3.0 + off), noise.noise(co * 3.0 - off), 0.0)) * 0.05
        f1, f2, _ = voronoi_cell(wv / top_cell + off)
        return f2 - f1

    # 1ª passada: a forma cortada, em metros
    for vert in verts:
        p = vert.co.normalized()
        for n, d in planes:
            dist = p.dot(n)
            p = p + n * (smin(dist, d, s.get("edge", 0.04)) - dist)
        vert.co = c0 + Vector((p.x * rx, p.y * ry, p.z * rz))
    # refina a malha onde passam as fendas (duas vezes): a fenda fica com o fundo e as bordas definidos
    # (as fraturas do topo cobrem a laje inteira: uma vez só, para não multiplicar os triângulos)
    for level in range(2 if (crack_list or (top_cell and flat)) else 0):
        part.bm.verts.ensure_lookup_table()
        mine = list(part.bm.verts)[n0:]
        part.bm.normal_update()
        near = set()
        for vert in mine:
            if any(abs(crack_dist(vert.co, at, n)) < wid * 1.4 for at, n, wid, _, _ in crack_list) or \
                    (level == 0 and top_cell and flat and vert.normal.z > 0.7 and top_crack(vert.co) < 0.2):
                near.add(vert)
        edges = list({e for vert in near for e in vert.link_edges})
        if edges:
            bmesh.ops.subdivide_edges(part.bm, edges=edges, cuts=1, use_grid_fill=True)
    part.bm.verts.ensure_lookup_table()
    verts = list(part.bm.verts)[n0:]
    part.bm.normal_update()
    raw = {vert: vert.normal.copy() for vert in verts}
    # as quinas: onde a normal muda depressa entre vizinhos; as lascas nascem nelas
    sharp = []
    for vert in verts:
        bend = max(1.0 - raw[vert].dot(raw[e.other_vert(vert)]) for e in vert.link_edges)
        if bend > 0.004:
            sharp.append(vert)
    # o relevo anda ao longo da normal suavizada: na quina viva, a normal de verdade muda de um vértice
    # para o outro, e o deslocamento dobrava a superfície sobre si mesma
    normal = raw
    for _ in range(3):
        normal = {vert: (normal[vert] + sum((normal[e.other_vert(vert)] for e in vert.link_edges), Vector())).normalized()
                  for vert in verts}
    chip_list = []
    for _ in range(chips if sharp else 0):
        at = rng.choice(sharp).co.copy()
        r = size * rng.uniform(0.08, 0.22) * (rng.random() ** 0.5)
        chip_list.append((at, r, r * rng.uniform(0.10, 0.18)))
    bedding = s.get("bedding")
    cross = s.get("cross_bedding")
    cross_n = Vector((rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5), 1.0)).normalized()
    taf = s.get("tafoni")
    lam = s.get("lamination")
    k = s["noise_scale"]
    color = {}
    moved = {}
    # 2ª passada: o relevo, ao longo da normal da pedra já cortada
    for vert in verts:
        q = vert.co - c0
        w = vert.co  # posição no mundo, para os padrões não se repetirem entre pedras
        nrm = normal[vert]
        side = max(0.0, 1.0 - 1.4 * abs(nrm.z))  # 1 nas laterais, 0 no topo
        up = max(0.0, nrm.z)
        # três escalas de ruído: o volume, as ondulações e o grão
        h = noise.fractal(w * k + off, 0.8, 2.2, 5) * s["noise"]
        h += noise.fractal(w * k * 7.0 - off, 0.6, 2.0, 3) * s["noise"] * 0.22
        h += noise.noise(w * 70.0 + off) * 0.0012
        r, g = 0.0, 0.0
        if bedding:
            # camadas de espessura irregular: a fase anda mais rápido ou mais devagar com o ruído, e a
            # profundidade do sulco muda ao longo dele
            spacing, depth = bedding
            phase = w.z / spacing + 1.2 * noise.noise(Vector((0.0, 0.0, w.z * 1.5)) + off) \
                + 0.25 * noise.noise(w * 0.8 + off)
            band = (0.5 + 0.5 * math.cos(2.0 * math.pi * phase)) ** 3
            fade = clamp01(0.8 + noise.noise(w * 0.9 - off))
            h -= depth * band * side * fade
            g = max(g, 0.3 * band * side * fade)
            # níveis ferruginosos: algumas camadas mais duras, escuras e um pouco salientes
            layer = math.floor(phase)
            if s.get("ferro") and noise.noise(Vector((layer * 7.31, 0.5, 0.5)) + off) > 1.0 - 2.0 * s["ferro"]:
                mid = (0.5 - 0.5 * math.cos(2.0 * math.pi * phase)) ** 2
                h += 0.008 * mid * side
                g = max(g, 0.55 * mid * side)
        if cross:
            # estratificação cruzada: lâminas finas e inclinadas entre as camadas
            sp_, dp = cross
            ph = w.dot(cross_n) / sp_ + 0.4 * noise.noise(w * 2.0 + off)
            lamina = (0.5 + 0.5 * math.cos(2.0 * math.pi * ph)) ** 3  # lâminas finas demais viravam tracinhos
            mask = clamp01((noise.noise(w * 0.7 - off) + 0.1) * 3.0)
            h -= dp * 0.6 * lamina * side * mask
            g = max(g, 0.14 * lamina * side * mask)
        if taf:
            # alvéolos (tafoni): favos de bacias rasas nas laterais, em manchas, mais perto do chão
            cell, depth, cover = taf
            f1, f2, _ = voronoi_cell(w / cell + off)
            mask = clamp01((noise.noise(w * 0.9 + off * 0.3) - (1.0 - 2.0 * cover)) * 3.0)
            mask *= side * clamp01(1.2 - w.z / max(rz * 2.0, 0.3))
            bowl = clamp01((f2 - f1) * 1.6) ** 0.7
            h -= depth * bowl * mask
            g = max(g, 0.5 * bowl * mask)
        if s.get("pebbles"):
            # seixos de quartzo (claros, salientes) e nódulos de ferro (escuros): poucas células de 11 cm
            # ganham um, sorteadas pelo ponto da célula
            f1, _, cp = voronoi_cell(w * 9.0 - off)
            pick = noise.noise(cp * 3.7 + off)
            if f1 < 0.3 and abs(pick) > 1.0 - 0.12 * s["pebbles"]:
                t = (1.0 - f1 / 0.3) ** 0.6
                h += 0.003 * t
                if pick > 0:
                    r = max(r, t)
                else:
                    g = max(g, 0.45 * t)
        if lam:
            # laminação do dolomito: sulcos finos e rasos nas laterais, quase horizontais
            sp_, dp = lam
            ph = w.z / sp_ + 0.3 * noise.noise(w * 1.5 + off)
            lamina = (0.5 + 0.5 * math.cos(2.0 * math.pi * ph)) ** 6
            h -= dp * lamina * side
            g = max(g, 0.2 * lamina * side)
        if top_cell and flat and up > 0.75:
            # fraturas poligonais no topo das lajes
            # o padrão de Voronoi, deformado por ruído, para as fraturas não serem retas
            t = clamp01(1.0 - top_crack(w) / 0.14) ** 1.5  # uns 6 cm de largura, com a borda suave
            mask = clamp01((noise.noise(w * 1.3 - off) + 0.3) * 2.5)
            h -= 0.01 * t * mask
            g = max(g, 0.7 * t * mask)
        for at, n, wid, depth, reach in crack_list:
            dist = crack_dist(vert.co, at, n)
            if abs(dist) < wid:
                t = (1.0 - abs(dist) / wid) ** 1.5  # em V, com a borda suave
                along = (vert.co - at) - n * dist
                mask = clamp01((reach - along.length) / 0.15) * clamp01((noise.noise(along * 3.0 + off) + 0.6) * 2.0)
                h -= depth * t * mask
                g = max(g, 0.85 * t * mask)
        for at, cr, depth in chip_list:
            dd = (vert.co - at).length
            if dd < cr:
                t = 1.0 - (dd / cr) ** 2
                h -= depth * t ** 1.5
                g = max(g, 0.12 * t)  # a face da lasca é mais fresca, um pouco mais escura na borda
        moved[vert] = nrm * h
        # manchas em duas escalas e o grão miúdo na cor
        mottle_scale, mottle_amount = s["mottle"]
        m = noise.fractal(w * mottle_scale + off * 1.7, 0.6, 2.0, 4)
        r = max(r, mottle_amount * clamp01((m - 0.15) * 3.5))
        r = max(r, 0.35 * clamp01((noise.noise(w * mottle_scale * 4.0 - off) - 0.35) * 4.0))
        r = clamp01(r + 0.08 * noise.noise(w * 120.0 + off))
        if s.get("lichen") and up > 0.5:
            # líquen: manchas pequenas e arredondadas no topo, escuras (R) com a borda mais marcada
            li = noise.fractal(w * 6.0 + off * 0.7, 0.5, 2.0, 2)
            t = clamp01((li - (0.55 - 0.25 * s["lichen"])) * 6.0) * up
            r = max(r, 0.9 * t)
        color[vert] = [r, g]
    for vert in verts:
        vert.co += moved[vert]
    part.bm.normal_update()
    # sombra nas cavidades: quanto o vértice está abaixo da média dos vizinhos, ao longo da normal
    for vert in verts:
        nb = [e.other_vert(vert).co for e in vert.link_edges]
        avg = sum(nb, Vector()) / len(nb)
        edge = max((c - vert.co).length for c in nb)
        cav = max(0.0, (avg - vert.co).dot(vert.normal)) / max(edge, 1e-6)
        color[vert][1] = min(0.9, color[vert][1] + 2.5 * cav)
    part.bm.verts.index_update()
    return [x.index for x in verts], {x.index: color[x] for x in verts}


def by_index(part, idx):
    part.bm.verts.ensure_lookup_table()
    return [part.bm.verts[i] for i in idx]


def paint_stone(part, idx, color):
    """Grava a cor nos cantos das faces, com a mancha de terra junto ao chão (z perto de 0: a pedra fica
    suja até uns 8 cm acima da terra). UV0 em metros, na projeção mais perpendicular à normal."""
    mi = part.slot("Stone")
    verts = by_index(part, idx)
    faces = {f for vert in verts for f in vert.link_faces}
    for f in faces:
        f.material_index = mi
        f.smooth = True
        n = f.normal
        for loop in f.loops:
            p = loop.vert.co
            loop[part.uv].uv = (p.x, p.y) if abs(n.z) > 0.6 else (p.y, p.z) if abs(n.x) > abs(n.y) else (p.x, p.z)
            r, g = color[loop.vert.index]
            soil = clamp01(1.0 - (p.z + 0.01) / 0.09)
            loop[part.color] = (r, min(0.9, g + 0.35 * soil), 0.0, 1.0)


def fit_height(verts, height, sink):
    """Estica em z para o pé ficar em −sink e o topo exatamente em `height`."""
    lo = min(v.co.z for v in verts)
    hi = max(v.co.z for v in verts)
    for v in verts:
        v.co.z = -sink + (v.co.z - lo) * (height + sink) / (hi - lo)


def recenter(verts):
    cx = (min(x.co.x for x in verts) + max(x.co.x for x in verts)) / 2
    cy = (min(x.co.y for x in verts) + max(x.co.y for x in verts)) / 2
    for x in verts:
        x.co.x -= cx
        x.co.y -= cy


def rock(part, rng, sp, v):
    if v.kind == "gravel":
        # cascalho: pedras de 4 a 22 cm num disco, mais densas no meio, meio enterradas
        R = v.size[0] / 2
        allv, allc = [], {}
        for _ in range(v.pieces):
            r = R * math.sqrt(rng.random()) * rng.uniform(0.3, 1.0)
            a = rng.uniform(0.0, 2.0 * math.pi)
            d = rng.uniform(0.04, 0.22) * (1.0 - 0.5 * r / R) * (v.height / 0.22) ** 0.5
            radii = (d / 2, d / 2 * rng.uniform(0.6, 0.95), d / 2 * rng.uniform(0.45, 0.8))
            center = (r * math.cos(a), r * math.sin(a), radii[2] * rng.uniform(0.0, 0.5))
            vs, cs = stone_body(part, rng, sp, v, center, radii, rng.randint(3, 5), v.detail, chips=2)
            allv += vs
            allc.update(cs)
        idx, allv = allv, by_index(part, allv)
        # o pé do cascalho é a pedra mais funda; o resto fica onde caiu
        lo = min(x.co.z for x in allv)
        for x in allv:
            x.co.z += -v.sink - lo
        hi = max(x.co.z for x in allv)
        if hi > v.height:  # a pedra mais alta não passa da altura pedida
            for x in allv:
                x.co.z = -v.sink + (x.co.z + v.sink) * (v.height + v.sink) / (hi + v.sink)
        part.bm.normal_update()
        paint_stone(part, idx, allc)
        return
    if v.kind == "pavement":
        # calçada natural: lajes lado a lado numa grade torta, com juntas de 3 a 8 cm entre elas
        L, W = v.size
        cols = max(2, round(math.sqrt(v.pieces * L / W)))
        rows = max(2, math.ceil(v.pieces / cols))
        allv, allc = [], {}
        for i in range(cols):
            for j in range(rows):
                if len(allv) and rng.random() < 0.12:
                    continue  # um vão aqui e ali, onde a laje se perdeu
                cw, ch = L / cols, W / rows
                cx = -L / 2 + (i + 0.5) * cw + rng.uniform(-0.06, 0.06)
                cy = -W / 2 + (j + 0.5) * ch + rng.uniform(-0.06, 0.06)
                gap = rng.uniform(0.03, 0.08)
                radii = ((cw - gap) / 2 * 1.12, (ch - gap) / 2 * 1.12, (v.height + v.sink) / 2)
                vs, cs = stone_body(part, rng, sp, v, (cx, cy, 0.0), radii, v.cuts, v.detail, cracks=1, chips=v.chips // 2)
                # cada laje com a sua altura, um pouco diferente das vizinhas
                fit_height(by_index(part, vs), v.height * rng.uniform(0.86, 1.0) if allv else v.height, v.sink)
                allv += vs
                allc.update(cs)
        recenter(by_index(part, allv))
        part.bm.normal_update()
        paint_stone(part, allv, allc)
        return
    length, width = v.size
    idx, color = stone_body(part, rng, sp, v, (0.0, 0.0, 0.0), (length / 2, width / 2, (v.height + v.sink) / 2),
                            v.cuts, v.detail, cracks=v.cracks, chips=v.chips)
    verts = by_index(part, idx)
    fit_height(verts, v.height, v.sink)
    recenter(verts)  # o pivô fica no meio da pedra
    part.bm.normal_update()
    paint_stone(part, idx, color)


# --- Cerca de arame farpado (bioma Comum) --------------------------------------------------------

def wood_post(part, rng, base, top, radius, sink, sides=32):
    """Mourão de madeira roliça, sem casca e cinza do tempo. `base` e `top` são os pontos do eixo no
    chão e no topo; o mourão desce `sink` abaixo de `base` ao longo do eixo.
    - Forma: eixo um pouco torto, seção irregular, calombos de nós e o topo cortado em bisel.
    - Rachaduras de secagem: sulcos de 0,5 a 1,5 cm que descem do topo, mais fundos e largos em cima.
    - Cor: R escurece o pé úmido (até ~35 cm acima do chão) e faz manchas compridas, na direção do veio;
      G escurece o fundo das rachaduras e os veios."""
    base, top = Vector(base), Vector(top)
    axis = (top - base).normalized()
    length = (top - base).length
    side = perpendicular(axis)
    side2 = axis.cross(side)
    bend = rng.uniform(0.015, 0.045)  # m, a flecha do eixo torto
    a0 = rng.uniform(0.0, 2.0 * math.pi)
    bow = side * math.cos(a0) + side2 * math.sin(a0)
    harmonics = [(k, rng.uniform(0.03, 0.14) / k, rng.uniform(0.0, 2.0 * math.pi)) for k in (2, 3, 5)]
    off = Vector([rng.uniform(-500.0, 500.0) for _ in range(3)])
    # rachaduras: ângulo, largura (rad), profundidade (m) e até onde descem do topo (m)
    cracks = [(rng.uniform(0.0, 2.0 * math.pi), rng.uniform(0.05, 0.10), rng.uniform(0.005, 0.015),
               rng.uniform(0.3, 1.3)) for _ in range(rng.randint(2, 4))]
    knots = [(rng.uniform(0.0, 2.0 * math.pi), rng.uniform(0.1, length - 0.1)) for _ in range(rng.randint(1, 3))]
    slant = rng.uniform(0.15, 0.45)  # bisel do corte no topo (inclinação)
    a_slant = rng.uniform(0.0, 2.0 * math.pi)

    step = 0.025
    n = round((length + sink) / step)
    hs = [-sink + (length + sink) * i / n for i in range(n + 1)]
    pts = []
    for h in hs:
        u = max(0.0, h / length)
        pts.append(base + axis * h + bow * bend * 4.0 * u * (1.0 - u))
    # topo: dois anéis a mais, a quina gasta e o tampo
    tip = pts[-1]
    pts += [tip + axis * 0.005, tip + axis * 0.008]
    hs += [length + 0.005, length + 0.008]

    def ring(i, a):
        h = hs[i]
        # afina 15% do pé ao topo; a seção não é redonda e o perfil tem calombos ao longo do comprimento
        k = 1.0 - 0.15 * max(0.0, h) / length + sum(amp * math.cos(kk * a + ph) for kk, amp, ph in harmonics)
        k += 0.07 * noise.noise(Vector((math.cos(a) * 0.8, math.sin(a) * 0.8, h * 2.5)) + off)
        k += 0.03 * noise.noise(Vector((math.cos(a) * 3.0, math.sin(a) * 3.0, h * 8.0)) - off)
        g = 0.0
        for ka, kh in knots:  # nó: um calombo de uns 4 cm
            d = math.hypot(math.remainder(a - ka, 2.0 * math.pi) * radius, h - kh)
            if d < 0.04:
                t = 1.0 - d / 0.04
                k += 0.12 * t * t
                g = max(g, 0.35 * t)
        for ca, cw, cd, cl in cracks:
            depth_t = (h - (length - cl)) / cl  # 0 onde a rachadura acaba, 1 no topo
            if depth_t > 0:
                d = abs(math.remainder(a - ca, 2.0 * math.pi)) / (cw * (0.4 + 0.6 * depth_t))
                if d < 1.0:
                    t = (1.0 - d * d) * min(1.0, depth_t * 3.0)
                    k -= cd * t / radius
                    g = max(g, 0.75 * t)
        # veio: listras finas e compridas ao longo do mourão
        grain = noise.noise(Vector((math.cos(a) * 12.0, math.sin(a) * 12.0, h * 0.3)) + off)
        g = max(g, 0.4 * max(0.0, min(1.0, (grain - 0.05) * 2.5)))
        r = max(0.0, min(1.0, 1.0 - (h - 0.08) / 0.3))  # pé úmido, escuro até uns 35 cm do chão
        # manchas compridas de tempo, num quarto da superfície
        streak = noise.noise(Vector((math.cos(a) * 5.0, math.sin(a) * 5.0, h * 1.2)) - off)
        r = max(r, 0.65 * max(0.0, min(1.0, (streak - 0.15) * 4.0)))
        lift = 0.0
        if i >= len(hs) - 3:  # o corte em bisel: o anel do topo sobe de um lado e desce do outro
            lift = slant * radius * math.cos(a - a_slant)
        if i == len(hs) - 2:
            k *= 0.88
        if i == len(hs) - 1:
            k *= 0.05
            r, g = 0.3, 0.45  # madeira do corte, mais escura
        return k, r, g, lift

    part.sweep(pts, [radius] * len(pts), "Wood", sides=sides, cap=True, ring=ring)


def barbed_wire(part, rng, a, b, sag, posts=()):
    """Um fio de arame farpado de `a` até `b`, com barriga `sag` (m) no meio de cada vão entre os pontos
    de `posts` (os x dos mourões, onde o fio está grampeado). Dois fios de 1,6 mm torcidos, com uma
    volta a cada 7,5 cm. Farpas a cada FENCE_BARB: dois arames de 1,5 mm cruzados, com 4 pontas de 1,2 cm.
    R = ferrugem, em manchas ao longo do fio."""
    a, b = Vector(a), Vector(b)
    d = (b - a).normalized()
    stops = sorted({a.x, b.x, *[x for x in posts if a.x < x < b.x]})
    off = rng.uniform(-500.0, 500.0)

    def point(x):
        # barriga parabólica entre os grampos vizinhos
        i = max(k for k in range(len(stops) - 1) if stops[k] <= x + 1e-9) if x < stops[-1] else len(stops) - 2
        x0, x1 = stops[i], stops[i + 1]
        u = (x - x0) / (x1 - x0)
        p = a + d * (x - a.x) / d.x
        return p - UP * sag * 4.0 * u * (1.0 - u)

    def rust(x):
        return max(0.0, min(1.0, (noise.noise(Vector((x * 0.6 + off, off, 0.0))) - 0.1) * 2.5))

    side = Vector((0.0, 1.0, 0.0))
    pitch, per_turn = 0.075, 6
    n = round((b.x - a.x) / pitch * per_turn)
    xs = [a.x + (b.x - a.x) * i / n for i in range(n + 1)]
    phase = rng.uniform(0.0, 2.0 * math.pi)
    for strand in range(2):
        pts = []
        for x in xs:
            ang = phase + strand * math.pi + 2.0 * math.pi * (x - a.x) / pitch
            pts.append(point(x) + (side * math.cos(ang) + UP * math.sin(ang)) * 0.0008)
        part.sweep(pts, [0.0008] * len(pts), "Wire", sides=4, panel=[rust(x) for x in xs])
    nb = max(1, round((b.x - a.x) / F.FENCE_BARB))
    for i in range(nb):
        x = a.x + (b.x - a.x) * (i + 0.5) / nb
        c = point(x)
        spin = rng.uniform(0.0, math.pi)
        for k in range(2):
            ang = spin + k * math.pi / 2
            r = (side * math.cos(ang) + UP * math.sin(ang)) * 0.012
            # as duas farpas se enrolam no fio uma ao lado da outra
            o = d * (0.004 * (k - 0.5))
            part.sweep([c + o - r, c + o + r], [0.00075, 0.00075], "Wire", sides=3, panel=rust(x), smooth=False)


def fence(part, rng, sp, v):
    H = F.FENCE_POST_HEIGHT
    wy = F.FENCE_WIRE_Y

    def support(x):
        """Mourão de suporte com a face +Y no fio."""
        r = rng.uniform(0.05, 0.065)
        lean = Vector((rng.uniform(-0.012, 0.012), rng.uniform(-0.012, 0.012), 0.0))
        top = H + rng.uniform(-0.04, 0.02)
        wood_post(part, rng, (x, wy - r, 0.0), Vector((x, wy - r, top)) + lean * top, r, v.sink)

    if v.kind == "trecho":
        half = v.length / 2
        posts = [x * F.FENCE_SPAN for x in range(1, round(v.length / F.FENCE_SPAN))]
        posts = [x - half for x in posts]
        for x in posts:
            support(x)
        for z in F.FENCE_WIRES:
            # cada fio foi grampeado à mão: a altura varia um pouco de uma ponta à outra
            a = (-half, wy + 0.0016, z + rng.uniform(-0.01, 0.01))
            b = (half, wy + 0.0016, z + rng.uniform(-0.01, 0.01))
            barbed_wire(part, rng, a, b, rng.uniform(0.008, 0.02), posts)
        return
    if v.kind == "mourao":
        support(0.0)
        return
    # esticador: mais grosso e mais fundo, com as escoras encaixadas a 1,0 m e apoiadas no chão a 1,5 m
    r = 0.10
    wood_post(part, rng, (0.0, 0.0, 0.0), (0.0, 0.0, H + rng.uniform(-0.02, 0.01)), r, v.sink, sides=40)
    dirs = [Vector((1, 0, 0)), Vector((-1, 0, 0))] if v.kind == "esticador" else [Vector((1, 0, 0)), Vector((0, 1, 0))]
    for d in dirs:
        top = d * (r - 0.02) + UP * 1.0
        foot = d * 1.5
        wood_post(part, rng, foot, top, rng.uniform(0.045, 0.055), 0.15)


# --- Poste da rede elétrica rural (bioma Comum) --------------------------------------------------

def clamp01(x):
    return max(0.0, min(1.0, x))


def zsteps(z0, z1, step):
    n = max(1, math.ceil((z1 - z0) / step - 1e-9))
    return [z0 + (z1 - z0) * i / n for i in range(n + 1)]


def colored_face(part, verts, mi, color):
    """Face chapada com UV0 em metros (projeção no plano mais perpendicular à normal) e (R, G) por canto,
    de `color(posição, normal)`."""
    f = part.bm.faces.new(verts)
    f.material_index = mi
    f.smooth = False
    f.normal_update()
    n = f.normal
    for loop in f.loops:
        p = loop.vert.co
        loop[part.uv].uv = (p.x, p.y) if abs(n.z) > 0.7 else (p.y, p.z) if abs(n.x) > abs(n.y) else (p.x, p.z)
        r, g = color(p, n)
        loop[part.color] = (r, g, 0.0, 1.0)
    return f


def loft(part, section, zs, slot, color, caps=(True, True)):
    """Prisma de faces chapadas ao longo de z: `section(z)` dá o polígono [(x, y)] da seção, anti-horário
    e sempre com o mesmo número de pontos, em cada altura de `zs`. As arestas compridas são subdivididas
    a cada 4 cm, para a cor de vértice ter onde morar (manchas e escorridos)."""
    mi = part.slot(slot)
    base = section(zs[0])
    n = len(base)
    subs = [max(1, math.ceil(math.dist(base[k], base[(k + 1) % n]) / 0.04)) for k in range(n)]

    def dense(poly):
        out = []
        for k in range(n):
            (ax, ay), (bx, by) = poly[k], poly[(k + 1) % n]
            out += [(ax + (bx - ax) * j / subs[k], ay + (by - ay) * j / subs[k]) for j in range(subs[k])]
        return out

    rows = [[part.bm.verts.new((x, y, z)) for x, y in dense(section(z))] for z in zs]
    m = len(rows[0])
    for i in range(len(rows) - 1):
        for j in range(m):
            k = (j + 1) % m
            colored_face(part, [rows[i][j], rows[i][k], rows[i + 1][k], rows[i + 1][j]], mi, color)
    if caps[0]:
        colored_face(part, list(reversed(rows[0])), mi, color)
    if caps[1]:
        colored_face(part, rows[-1], mi, color)


def chamfer_rect(hx, hy, c):
    return [(-hx + c, -hy), (hx - c, -hy), (hx, -hy + c), (hx, hy - c),
            (hx - c, hy), (-hx + c, hy), (-hx, hy - c), (-hx, -hy + c)]


def flat_color(r, g=0.0):
    return lambda p, n: (r, g)


def disc(part, center, normal, radius, slot, r, g, sides=12):
    """Disco chapado, um pouco à frente de uma face: furos e tinta."""
    normal = Vector(normal).normalized()
    u = perpendicular(normal)
    w = normal.cross(u)
    c = Vector(center) + normal * 0.0004
    vs = [part.bm.verts.new(c + radius * (math.cos(a) * u + math.sin(a) * w))
          for a in (2.0 * math.pi * k / sides for k in range(sides))]
    f = colored_face(part, vs, part.slot(slot), flat_color(r, g))
    if f.normal.dot(normal) < 0:
        f.normal_flip()


def stroke(part, a, b, width, normal, slot, r, g):
    """Traço de tinta ou de gravação de `a` até `b`, deitado numa face de normal `normal`."""
    a, b, normal = Vector(a), Vector(b), Vector(normal).normalized()
    side = normal.cross(b - a).normalized() * (width / 2)
    lift = normal * 0.0004
    vs = [part.bm.verts.new(p + lift) for p in (a - side, b - side, b + side, a + side)]
    f = colored_face(part, vs, part.slot(slot), flat_color(r, g))
    if f.normal.dot(normal) < 0:
        f.normal_flip()


# letras de traço, numa caixa de 0,6 × 1
GLYPHS = {
    "0": [(0, 0, .6, 0), (.6, 0, .6, 1), (.6, 1, 0, 1), (0, 1, 0, 0)],
    "1": [(.3, 0, .3, 1), (.3, 1, .1, .8)],
    "2": [(0, 1, .6, 1), (.6, 1, .6, .5), (.6, .5, 0, .5), (0, .5, 0, 0), (0, 0, .6, 0)],
    "3": [(0, 1, .6, 1), (.6, 1, .6, 0), (.6, 0, 0, 0), (.1, .5, .6, .5)],
    "4": [(0, 1, 0, .5), (0, .5, .6, .5), (.6, 1, .6, 0)],
    "5": [(.6, 1, 0, 1), (0, 1, 0, .5), (0, .5, .6, .5), (.6, .5, .6, 0), (.6, 0, 0, 0)],
    "7": [(0, 1, .6, 1), (.6, 1, .2, 0)],
    "/": [(0, 0, .6, 1)],
    "A": [(0, 0, .3, 1), (.3, 1, .6, 0), (.12, .4, .48, .4)],
    "C": [(.6, 1, 0, 1), (0, 1, 0, 0), (0, 0, .6, 0)],
    "L": [(0, 1, 0, 0), (0, 0, .6, 0)],
    "R": [(0, 0, 0, 1), (0, 1, .6, 1), (.6, 1, .6, .5), (.6, .5, 0, .5), (.2, .5, .6, 0)],
    "V": [(0, 1, .3, 0), (.3, 0, .6, 1)],
    "K": [(0, 0, 0, 1), (.6, 1, 0, .45), (.2, .6, .6, 0)],
    "P": [(0, 0, 0, 1), (0, 1, .6, 1), (.6, 1, .6, .5), (.6, .5, 0, .5)],
    "T": [(0, 1, .6, 1), (.3, 1, .3, 0)],
}


def text(part, s, origin, right, up, size, width, normal, slot, r, g, onto=None):
    """Texto de traços a partir de `origin` (canto de baixo à esquerda), na direção `right`. `onto(p)` leva
    cada ponta de traço para a superfície (a face do poste, que se inclina com a conicidade)."""
    o, right, up = Vector(origin), Vector(right).normalized(), Vector(up).normalized()
    onto = onto or (lambda p: p)
    for i, ch in enumerate(s):
        base = o + right * (i * size * 0.9)
        for x0, y0, x1, y1 in GLYPHS.get(ch, []):
            stroke(part, onto(base + (right * x0 + up * y0) * size), onto(base + (right * x1 + up * y1) * size),
                   width, normal, slot, r, g)


def concrete_color(rng):
    """Concreto: respingo de terra no pé, escorridos de chuva mais fortes no alto (a água desce do topo e
    da cruzeta), manchas largas e as gavetas mais sujas. R = mancha; o G fica para tinta e gravação."""
    off = Vector([rng.uniform(-500.0, 500.0) for _ in range(3)])

    def color(p, n):
        if p.z < -0.02:
            return 0.9, 0.0  # a parte enterrada, manchada de terra
        r = 0.85 * clamp01(1.0 - (p.z - 0.15) / 0.5)
        q = Vector((p.x * 9.0 + n.x * 3.0, p.y * 9.0 + n.y * 3.0, p.z * 0.3)) + off
        streak = clamp01((noise.noise(q) + 0.05) * 3.0)
        r = max(r, 0.8 * streak * (0.55 + 0.45 * clamp01((p.z - 3.0) / 6.0)))
        r = max(r, 0.5 * clamp01(noise.noise(p * 2.0 - off) * 2.0 + 0.1))
        r = max(r, 0.35 * clamp01((noise.noise(p * 14.0 + off) - 0.3) * 4.0))  # pintas de fungo
        hx, hy = F.pole_half(p.z)
        if abs(p.x) < hx - 0.008 and abs(p.y) < hy - 0.008:
            r = max(r, 0.45)  # fundo e paredes das gavetas, onde a poeira assenta
        return r, 0.0
    return color


def precast_shaft(part, rng):
    """O poste DT: topo maciço com os furos, cinco gavetas separadas por travessas e o pé maciço.
    Seção com quinas chanfradas de 12 mm. Nas gavetas, a seção é um I: duas mesas nas faces B (±Y) e a
    alma de 50 mm no meio, com as paredes da gaveta um pouco inclinadas, como sai da fôrma."""
    color = concrete_color(rng)
    L, E = F.POLE_LENGTH, F.POLE_EMBED

    def z_of(hb):  # altura a partir da base -> z a partir do chão
        return hb - E

    def solid(z):
        hx, hy = F.pole_half(z)
        return chamfer_rect(hx, hy, 0.012)

    tw = 0.05

    def flange(sign):
        def section(z):
            hx, hy = F.pole_half(z)
            tf = 0.04 + 0.02 * clamp01(-z / 3.0 + 1.0)  # mesas mais grossas embaixo (estimativa)
            d = 0.012
            pts = [(-hx, hy - tf), (-tw / 2, hy - tf - d), (tw / 2, hy - tf - d), (hx, hy - tf),
                   (hx, hy - 0.012), (hx - 0.012, hy), (-hx + 0.012, hy), (-hx, hy - 0.012)]
            if sign < 0:
                pts = [(x, -y) for x, y in reversed(pts)]
            return pts
        return section

    def web(z):
        hx, hy = F.pole_half(z)
        return chamfer_rect(tw / 2, hy - 0.03, 0.004)

    def steps(z0, z1):
        return zsteps(z0, z1, 0.3 if z1 <= 0.0 else 0.1)

    top_hb = L - F.POLE_GAVETA_TOP
    bar = 0.10
    n_gav = 5
    g = (top_hb - F.POLE_GAVETA_BASE - (n_gav - 1) * bar) / n_gav
    loft(part, solid, steps(z_of(0.0), z_of(F.POLE_GAVETA_BASE)), "Precast", color)
    hb = F.POLE_GAVETA_BASE
    for i in range(n_gav):
        zs = steps(z_of(hb), z_of(hb + g))
        for sec in (flange(1), flange(-1), web):
            loft(part, sec, zs, "Precast", color)
        hb += g
        if i < n_gav - 1:
            loft(part, solid, steps(z_of(hb), z_of(hb + bar)), "Precast", color)
            hb += bar
    # o topo maciço, em trechos para que as faces das pontas não fiquem enormes
    loft(part, solid, steps(z_of(top_hb), F.POLE_ABOVE), "Precast", color)

    # furos de 19 mm: 44 por face, a cada 100 mm; nas faces A (±X) desde 150 mm do topo, nas B desde 100
    top = F.POLE_ABOVE
    for k in range(F.POLE_HOLES):
        for axis, first in ((0, 0.15), (1, 0.10)):
            z = top - first - 0.1 * k
            h = F.pole_half(z)[axis]
            for s in (-1.0, 1.0):
                c = Vector((0.0, 0.0, z))
                c[axis] = s * h
                nrm = Vector((0.0, 0.0, 0.0))
                nrm[axis] = s
                disc(part, c, nrm, F.POLE_HOLE_D / 2, "Precast", 0.6, 0.93)

    # marcas na face lisa: gravadas em +Y (rasas, G médio) e pintadas de preto em −Y
    for s, g_ in ((1.0, 0.6), (-1.0, 0.92)):
        nrm = Vector((0.0, s, 0.0))
        right = Vector((-s, 0.0, 0.0))  # da esquerda para a direita de quem olha a face
        z = z_of(F.POLE_MARK)
        y = s * F.pole_half(z)[1]
        hx = F.pole_half(z)[0]
        text(part, "R", (s * (hx - 0.02), y, z + 0.01), right, UP, 0.035, 0.005, nrm, "Precast", 0.0, g_)
        stroke(part, (s * (hx - 0.05), y, z), (-s * (hx - 0.02), y, z), 0.006, nrm, "Precast", 0.0, g_)
        if s > 0:  # identificação gravada a 4,0 m da base, escrita de baixo para cima, ao longo do poste:
            # fabricante, comprimento/carga e mês/ano, em três linhas lado a lado
            z = z_of(F.POLE_ID)
            y = F.pole_half(z)[1]
            for line, txt in enumerate(("ALC", "11/300", "07/24")):
                text(part, txt, (0.045 - 0.07 * line, y, z), UP, Vector((1.0, 0.0, 0.0)), 0.05, 0.006,
                     nrm, "Precast", 0.0, g_, onto=lambda p: Vector((p.x, F.pole_half(p.z)[1], p.z)))
        else:  # centro de gravidade pintado (estimativa: a 42% do comprimento, a partir da base)
            z = z_of(0.42 * L)
            y = -F.pole_half(z)[1]
            c = Vector((0.0, y, z))
            ring = [c + Vector((0.04 * math.cos(a), 0.0, 0.04 * math.sin(a)))
                    for a in (2.0 * math.pi * k / 20 for k in range(21))]
            for a, b in zip(ring, ring[1:]):
                stroke(part, a, b, 0.005, nrm, "Precast", 0.0, g_)
            for q0 in (0.0, math.pi):  # dois quadrantes cheios, opostos
                fan = [c] + [c + Vector((0.038 * math.cos(q0 + a), 0.0, 0.038 * math.sin(q0 + a)))
                             for a in (math.pi / 2 * k / 6 for k in range(7))]
                for a, b in zip(fan[1:], fan[2:]):
                    vs = [part.bm.verts.new(p + nrm * 0.0004) for p in (c, a, b)]
                    f = colored_face(part, vs, part.slot("Precast"), flat_color(0.0, g_))
                    if f.normal.dot(nrm) < 0:
                        f.normal_flip()


def bolt(part, a, b, radius=0.008):
    """Parafuso de cabeça quadrada de `a` até `b`, com arruela e porca quadradas nas pontas."""
    a, b = Vector(a), Vector(b)
    d = (b - a).normalized()
    part.tube(a, b, radius, "Wire", segments=8)
    for end, s in ((a, 1.0), (b, -1.0)):
        rot = UP.rotation_difference(d).to_matrix().to_4x4()
        for size, t in ((0.05, 0.004), (0.028, 0.014)):  # arruela quadrada e porca/cabeça
            c = end + d * s * (t / 2 if size > 0.04 else 0.004 + t / 2)
            part.box_matrix(Matrix.Translation(c) @ rot @ Matrix.Diagonal((size, size, t, 1.0)), "Wire")


def fiber_arm(part, rng, center, length):
    """Cruzeta de fibra de 90 × 90 mm ao longo de Y, com as pontas tampadas."""
    off = rng.uniform(-500.0, 500.0)
    half = F.CROSSARM[1] / 2

    def color(p, n):
        dirt = clamp01((noise.noise(Vector((p.x * 6.0, p.y * 0.8 + off, p.z * 6.0))) + 0.1) * 1.5)
        return (0.15 + 0.5 * dirt * (1.0 if n.z > 0.5 else 0.4)), 0.0

    m = Matrix.Translation(center) @ Matrix.Rotation(-math.pi / 2, 4, "X")
    part.transformed(m, lambda: loft(part, lambda z: chamfer_rect(half, half, 0.006),
                                     zsteps(-length / 2, length / 2, 0.08), "Paint",
                                     lambda p, n: color(m @ p, (m.to_3x3() @ n)), caps=(True, True)))


def pin_insulator(part, rng, base, height):
    """Isolador de pilar de porcelana marrom: base de aço, corpo com quatro saias e cabeça com o canal
    do cabo; o eixo do cabo passa a `height` acima de `base`."""
    b = Vector(base)
    steel = [(0.0, 0.0), (0.045, 0.0), (0.045, 0.010), (0.030, 0.018), (0.030, 0.034), (0.0, 0.034)]
    part.transformed(Matrix.Translation(b), lambda: part.lathe(steel, "Wire", 20))
    prof = [(0.0, 0.030), (0.033, 0.030)]
    for i, z in enumerate((0.065, 0.105, 0.145, 0.185)):
        rs = 0.072 if i % 2 == 0 else 0.062
        prof += [(0.033, z - 0.018), (rs - 0.006, z - 0.004), (rs, z), (rs - 0.004, z + 0.004), (0.034, z + 0.012)]
    top = height - F.CONDUCTOR_D / 2 - 0.001
    # cabeça com o pescoço onde passa a amarração e o canal do cabo em cima
    prof += [(0.036, 0.21), (0.046, 0.215), (0.046, top - 0.034), (0.038, top - 0.028), (0.038, top - 0.016),
             (0.046, top - 0.010), (0.046, top - 0.006), (0.040, top), (0.0, top)]
    panel = rng.uniform(0.0, 0.25)
    part.transformed(Matrix.Translation(b), lambda: part.lathe(prof, "Ceramic", 28, panel=panel))
    # pino: a rosca atravessa a cruzeta, com a porca embaixo
    part.tube(b - UP * (F.CROSSARM[1] + 0.03), b, 0.008, "Wire", segments=8)
    part.box(b - UP * (F.CROSSARM[1] + 0.012), (0.028, 0.028, 0.014), "Wire")


def conductor(part, rng, pts, radius=F.CONDUCTOR_D / 2, slot="Wire", g=0.0):
    off = rng.uniform(-500.0, 500.0)
    panel = [clamp01((noise.noise(Vector((p[0] * 0.3 + off, p[1], p[2]))) + 0.2) * 0.8) for p in pts]
    if g:
        part.sweep(pts, [radius] * len(pts), slot, sides=8, ring=lambda i, a: (1.0, panel[i] * 0.3, g, 0.0))
    else:
        part.sweep(pts, [radius] * len(pts), slot, sides=8, panel=panel)


def stub(part, rng, at, half=0.6, droop=0.004):
    """Um pedaço de cabo ao longo de X, passando por `at`: liga o poste aos vãos."""
    at = Vector(at)
    xs = zsteps(-half, half, 0.05)
    conductor(part, rng, [at + Vector((x, 0.0, -droop * (x / half) ** 2)) for x in xs])


def tie(part, at, axis=Vector((1.0, 0.0, 0.0)), reach=0.12, gap=0.05, neck=(0.0395, 0.026)):
    """Amarração com fio de alumínio: espiras apertadas no cabo dos dois lados do isolador e, se `neck` =
    (raio, quanto abaixo do cabo), uma volta no pescoço do isolador."""
    at = Vector(at)
    side = perpendicular(axis)
    side2 = axis.cross(side)
    r = F.CONDUCTOR_D / 2 + 0.0012
    for s in (-1.0, 1.0):
        n = 60
        pts = [at + axis * s * (gap + (reach - gap) * i / n)
               + r * (math.cos(2 * math.pi * 7 * i / n) * side + math.sin(2 * math.pi * 7 * i / n) * side2)
               for i in range(n + 1)]
        part.sweep(pts, [0.0012] * len(pts), "Wire", sides=4)
    if neck is None:
        return
    # a volta no pescoço do isolador, e as pontas subindo até o cabo
    zn = at.z - neck[1]
    flat = UP.cross(axis).normalized()  # a volta fica na horizontal
    ring = [Vector((at.x, at.y, zn)) + neck[0] * (math.cos(a) * axis + math.sin(a) * flat)
            for a in (2 * math.pi * k / 28 for k in range(29))]
    part.sweep(ring, [0.0012] * len(ring), "Wire", sides=4)
    for s in (-1.0, 1.0):
        part.sweep([ring[0 if s > 0 else 14], at + axis * s * gap], [0.0012, 0.0012], "Wire", sides=4)


def spool(part, rng, axis_at, radius=0.038, height=0.09):
    """Isolador roldana de porcelana, com o eixo vertical, e o canal no meio."""
    prof = [(0.009, -height / 2), (radius, -height / 2), (radius, -0.018), (radius - 0.01, -0.006),
            (radius - 0.01, 0.006), (radius, 0.018), (radius, height / 2), (0.009, height / 2)]
    part.transformed(Matrix.Translation(axis_at), lambda: part.lathe(prof, "Ceramic", 24, panel=rng.uniform(0.0, 0.25)))


def rack(part, rng, z, face_x, wire_at):
    """Armação secundária de um estribo na face −X: estribo de chapa, pino, roldana e a amarração."""
    s = -1.0
    x0 = face_x
    ax = Vector((x0 + s * 0.069, 0.0, z))
    for dz in (0.055, -0.055):  # as duas abas do estribo
        part.box((x0 + s * 0.045, 0.0, z + dz), (0.09, 0.045, 0.005), "Wire")
    part.box((x0 + s * 0.003, 0.0, z), (0.006, 0.05, 0.17), "Wire")  # costas, contra o poste
    part.tube(ax - UP * 0.065, ax + UP * 0.065, 0.007, "Wire", segments=8)
    spool(part, rng, ax)
    bolt(part, (x0 + s * 0.02, 0.0, z), (-x0 + 0.03, 0.0, z))
    # o fio de amarração dá uma volta no canal da roldana e prende o cabo
    ring = [ax + Vector((0.0295 * math.cos(a), 0.0295 * math.sin(a), 0.0)) for a in (2 * math.pi * k / 24 for k in range(25))]
    part.sweep(ring, [0.0012] * len(ring), "Wire", sides=4)
    tie(part, wire_at, reach=0.10, gap=0.025, neck=None)


def brace(part, top, bottom):
    """Mão-francesa plana de aço de 38 × 6 mm (estimativa), com os parafusos das pontas."""
    part.beam(top, bottom, 0.038, "Wire", height=0.006, up=(1.0, 0.0, 0.0))


def crossarm_n1(part, rng, side, z_axis, wires=True):
    """Cruzeta de 2,4 m presa na face `side` (−1 = −X) com o parafuso no furo, as duas mãos-francesas e,
    se `wires`, os três isoladores com o cabo amarrado."""
    half_x = F.pole_half(z_axis)[0]
    xc = side * (half_x + F.CROSSARM[1] / 2)
    fiber_arm(part, rng, (xc, 0.0, z_axis), F.CROSSARM[0])
    bolt(part, (xc + side * (F.CROSSARM[1] / 2 + 0.01), 0.0, z_axis), (-side * (half_x + 0.03), 0.0, z_axis))
    zb = z_axis - 0.45 - F.CROSSARM[1] / 2  # o furo da mão-francesa: 0,45 m abaixo da cruzeta
    hb = F.pole_half(zb)[0]
    for k, y in enumerate((-0.55, 0.55)):
        dx = side * (0.003 + 0.006 * k)
        top = Vector((xc + side * (F.CROSSARM[1] / 2 + 0.003 + 0.006 * k), y, z_axis - 0.02))
        bottom = Vector((side * hb + dx, 0.0, zb))
        brace(part, top, bottom)
        bolt(part, top + Vector((side * 0.02, 0.0, 0.0)), top - Vector((side * (F.CROSSARM[1] + 0.02), 0.0, 0.0)), 0.006)
    bolt(part, (side * (hb + 0.03), 0.0, zb), (-side * (hb + 0.03), 0.0, zb))
    return xc


def pole_n1(part, rng):
    precast_shaft(part, rng)
    z_axis = F.POLE_ABOVE - F.CROSSARM_DROP
    crossarm_n1(part, rng, -1.0, z_axis)
    wires = F.pole_wires("n1")
    for x, y, z in wires[:3]:
        pin_insulator(part, rng, (x, y, z_axis + F.CROSSARM[1] / 2), F.INSULATOR_H)
        stub(part, rng, (x, y, z))
        tie(part, (x, y, z))
    x, y, z = wires[3]
    rack(part, rng, z, -F.pole_half(z)[0], (x, y, z))
    stub(part, rng, (x, y, z))
    return z_axis


def pole_u1(part, rng):
    precast_shaft(part, rng)
    top = F.POLE_ABOVE
    hx = F.pole_half(top)[0]
    zs = top + F.U1_SUPPORT
    # suporte do isolador: chapa na face −X, presa em dois furos, e a mesa por cima do topo
    part.box((-hx - 0.004, 0.0, top - 0.10), (0.008, 0.08, 0.32), "Wire")
    part.box((-hx / 2 + 0.01, 0.0, zs - 0.004), (hx + 0.06, 0.11, 0.008), "Wire")
    part.beam((-hx - 0.004, 0.0, top - 0.06), (-0.02, 0.0, zs - 0.008), 0.03, "Wire", height=0.006, up=(0.0, 1.0, 0.0))
    for zb in (top - 0.15, top - 0.25):
        bolt(part, (-hx - 0.02, 0.0, zb), (hx + 0.03, 0.0, zb))
    wires = F.pole_wires("u1")
    x, y, z = wires[0]
    pin_insulator(part, rng, (x, y, zs), F.INSULATOR_H)
    stub(part, rng, (x, y, z))
    tie(part, (x, y, z))
    x, y, z = wires[1]
    rack(part, rng, z, -F.pole_half(z)[0], (x, y, z))
    stub(part, rng, (x, y, z))


def bezier_pts(a, b, c, d, n=24):
    a, b, c, d = (Vector(v) for v in (a, b, c, d))
    return [a * (1 - t) ** 3 + b * 3 * t * (1 - t) ** 2 + c * 3 * t * t * (1 - t) + d * t ** 3
            for t in (i / n for i in range(n + 1))]


def cutout(part, rng, base, side):
    """Chave fusível presa no topo da cruzeta da face `side`: corpo de porcelana inclinado 20° para fora,
    o cartucho (tubo de fibra) na frente e os contatos. Devolve os pontos de ligação de cima e de baixo."""
    base = Vector(base)
    tilt = math.radians(20.0)
    axis = Vector((side * math.sin(tilt), 0.0, math.cos(tilt)))
    out = Vector((side * math.cos(tilt), 0.0, -math.sin(tilt)))
    mid = base + UP * 0.22 + Vector((side * 0.06, 0.0, 0.0))
    part.box((base.x + side * 0.03, base.y, base.z + 0.11), (0.05, 0.04, 0.22), "Wire")  # suporte
    prof = [(0.0, -0.17), (0.025, -0.17)]
    for z in (-0.11, -0.06, -0.01, 0.04, 0.09):
        prof += [(0.025, z - 0.014), (0.048, z), (0.025, z + 0.012)]
    prof += [(0.025, 0.17), (0.0, 0.17)]
    m = Matrix.Translation(mid) @ UP.rotation_difference(axis).to_matrix().to_4x4()
    part.transformed(m, lambda: part.lathe(prof, "Ceramic", 20, panel=rng.uniform(0.0, 0.25)))
    upper, lower = mid + axis * 0.19, mid - axis * 0.19
    for p in (upper, lower):  # contatos de latão/aço, para fora até o cartucho
        part.beam(p, p + out * 0.09, 0.03, "Wire", height=0.012, up=tuple(axis))
    tube_a, tube_b = lower + out * 0.08 + axis * 0.02, upper + out * 0.08 - axis * 0.03
    part.tube(tube_a, tube_b, 0.016, "Paint", segments=12, caps=True)
    part.tube(tube_b, tube_b + axis * 0.03, 0.019, "Wire", segments=12, caps=True)  # tampa do cartucho
    return upper + out * 0.05 + axis * 0.02, lower + out * 0.05


def transformer(part, rng, center):
    """Transformador trifásico de 45 kVA (medidas estimadas): tanque cinza de cantos redondos, radiadores
    de aletas, tampa com três buchas de média tensão em cima e quatro de baixa tensão na lateral −Y,
    as orelhas de pendurar e o número da potência pintado. Devolve as pontas das buchas."""
    c = Vector(center)
    hx, hy, hz = 0.24, 0.36, 0.45
    off = rng.uniform(-500.0, 500.0)

    def color(p, n):
        streak = clamp01((noise.noise(Vector((p.x * 7.0 + off, p.y * 7.0, p.z * 0.6))) - 0.05) * 2.2)
        return 0.15 + 0.6 * streak * clamp01((p.z - c.z + hz) / (2 * hz)), 0.0

    def rounded(z):
        pts = []
        for qx, qy, a0 in ((1, 1, 0.0), (-1, 1, 90.0), (-1, -1, 180.0), (1, -1, 270.0)):
            for k in range(5):
                a = math.radians(a0 + 90.0 * k / 4)
                pts.append((c.x + qx * (hx - 0.07) + 0.07 * math.cos(a), c.y + qy * (hy - 0.07) + 0.07 * math.sin(a)))
        return pts
    loft(part, rounded, zsteps(c.z - hz, c.z + hz - 0.03, 0.08), "Paint", color)
    # tampa com aba
    part.box((c.x, c.y, c.z + hz - 0.015), (2 * hx + 0.04, 2 * hy + 0.04, 0.03), "Paint", panel=0.3)
    part.box((c.x, c.y, c.z - hz - 0.01), (2 * hx - 0.04, 2 * hy - 0.04, 0.02), "Paint", panel=0.6)
    # radiadores: aletas nas faces ±Y e +X
    for k in range(9):
        x = c.x - hx + 0.08 + k * (2 * hx - 0.16) / 8
        for s in (-1.0, 1.0):
            part.box((x, c.y + s * (hy + 0.05), c.z - 0.02), (0.006, 0.10, 0.62), "Paint", panel=0.35)
    for k in range(13):
        y = c.y - hy + 0.08 + k * (2 * hy - 0.16) / 12
        part.box((c.x + hx + 0.05, y, c.z - 0.02), (0.10, 0.006, 0.62), "Paint", panel=0.35)
    for s in (-1.0, 1.0):  # coletores dos radiadores
        for zz in (c.z + 0.30, c.z - 0.34):
            part.box((c.x, c.y + s * (hy + 0.012), zz), (2 * hx - 0.12, 0.025, 0.04), "Paint", panel=0.3)
    # orelhas de pendurar, nas costas (−X)
    for zz in (c.z + hz - 0.05, c.z - 0.25):
        for s in (-1.0, 1.0):
            part.box((c.x - hx - 0.03, c.y + s * 0.22, zz), (0.06, 0.02, 0.10), "Paint", panel=0.3)
    # potência pintada de preto na face +X (por cima das aletas fica escondida: vai na tampa da frente)
    text(part, "45", (c.x + hx + 0.002, c.y - 0.16, c.z + 0.33), Vector((0.0, 1.0, 0.0)), UP, 0.09,
         0.012, Vector((1.0, 0.0, 0.0)), "Paint", 0.0, 0.9)
    text(part, "KVA", (c.x + hx + 0.002, c.y + 0.03, c.z + 0.33), Vector((0.0, 1.0, 0.0)), UP, 0.04,
         0.006, Vector((1.0, 0.0, 0.0)), "Paint", 0.0, 0.9)
    hv = []
    for y in (-0.22, 0.0, 0.22):
        b = Vector((c.x + 0.02, c.y + y, c.z + hz))
        prof = [(0.0, 0.0), (0.045, 0.0), (0.045, 0.02)]
        for z in (0.06, 0.11, 0.16):
            prof += [(0.03, z - 0.02), (0.058, z), (0.03, z + 0.012)]
        prof += [(0.028, 0.21), (0.0, 0.21)]
        part.transformed(Matrix.Translation(b), lambda prof=prof: part.lathe(prof, "Ceramic", 20, panel=rng.uniform(0.0, 0.25)))
        part.tube(b + UP * 0.21, b + UP * 0.26, 0.008, "Wire", segments=8)
        hv.append(b + UP * 0.25)
    lv = []
    for k in range(4):
        x = c.x - 0.12 + k * 0.08
        b = Vector((x, c.y - hy, c.z + 0.36))  # acima das aletas e do coletor
        m = Matrix.Translation(b) @ Matrix.Rotation(math.pi / 2, 4, "X")
        prof = [(0.0, 0.0), (0.032, 0.0), (0.032, 0.015), (0.022, 0.03), (0.036, 0.045), (0.022, 0.06), (0.02, 0.08), (0.0, 0.08)]
        part.transformed(m, lambda prof=prof: part.lathe(prof, "Ceramic", 16, panel=0.2))
        part.tube(b - Vector((0.0, 0.08, 0.0)), b - Vector((0.0, 0.12, 0.0)), 0.007, "Wire", segments=8)
        lv.append(b - Vector((0.0, 0.115, 0.0)))
    return hv, lv


def arrester(part, rng, base):
    """Para-raios de polímero cinza, com saias, sobre um suporte; devolve o terminal de cima."""
    b = Vector(base)
    prof = [(0.0, 0.0), (0.03, 0.0), (0.03, 0.02), (0.022, 0.03)]
    for z in (0.05, 0.08, 0.11, 0.14, 0.17):
        prof += [(0.022, z - 0.012), (0.045, z), (0.022, z + 0.008)]
    prof += [(0.022, 0.20), (0.026, 0.205), (0.026, 0.22), (0.0, 0.22)]
    part.transformed(Matrix.Translation(b), lambda: part.lathe(prof, "Paint", 20, panel=rng.uniform(0.1, 0.35)))
    part.tube(b + UP * 0.22, b + UP * 0.25, 0.006, "Wire", segments=8)
    return b + UP * 0.245


def pole_trafo(part, rng):
    z_axis = pole_n1(part, rng)
    wires = F.pole_wires("n1")
    # segunda cruzeta, na face +X, para as chaves fusíveis: 0,70 m abaixo da primeira (furo a 0,85 m)
    z2 = F.POLE_ABOVE - 0.85
    xc2 = crossarm_n1(part, rng, 1.0, z2)
    hx = F.pole_half(F.TRAFO_Z)[0]
    # suporte do transformador: duas cantoneiras horizontais na face +X, presas por parafusos passantes
    for zz in (F.TRAFO_Z + 0.40, F.TRAFO_Z - 0.20):
        part.box((hx + 0.03, 0.0, zz), (0.06, 0.62, 0.07), "Wire")
        bolt(part, (hx + 0.07, 0.0, zz), (-hx - 0.03, 0.0, zz))
    center = Vector((hx + 0.06 + 0.24 + 0.03, 0.0, F.TRAFO_Z))
    hv, lv = transformer(part, rng, center)
    ys = (-1.0, -0.40, 1.0)
    for (x, y, z), yc, bush in zip(wires[:3], ys, hv):
        up, down = cutout(part, rng, (xc2, yc, z2 + F.CROSSARM[1] / 2), 1.0)
        # jumper: do cabo da linha (com o conector) até o contato de cima da chave
        a = Vector((x + 0.35, y, z))
        part.box(a - UP * 0.01, (0.05, 0.03, 0.03), "Wire")
        conductor(part, rng, bezier_pts(a - UP * 0.02, a + Vector((0.25, 0.0, -0.25)),
                                         up + Vector((0.05, 0.0, 0.35)), up))
        # da chave até a bucha de média tensão, com um para-raios no caminho
        conductor(part, rng, bezier_pts(down, down + Vector((0.1, 0.0, -0.25)), bush + Vector((0.0, 0.0, 0.35)), bush))
        pr = arrester(part, rng, (center.x + 0.17, bush.y + 0.07, center.z + 0.45 + 0.03))
        part.box((center.x + 0.17, bush.y + 0.07, center.z + 0.45 + 0.015), (0.08, 0.05, 0.03), "Wire")
        conductor(part, rng, bezier_pts(pr, pr + UP * 0.1, bush + Vector((0.0, 0.0, 0.12)), bush - UP * 0.01, 12))
    # baixa tensão: armação de quatro estribos na face −Y, a cada 20 cm, com os cabos de 4 fios
    for k, lvb in enumerate(lv):
        z = 6.2 - 0.2 * k
        hy = F.pole_half(z)[1]
        y0 = -hy
        ax = Vector((0.0, y0 - 0.069, z))
        for dz in (0.055, -0.055):
            part.box((0.0, y0 - 0.045, z + dz), (0.045, 0.09, 0.005), "Wire")
        part.box((0.0, y0 - 0.003, z), (0.05, 0.006, 0.17), "Wire")
        part.tube(ax - UP * 0.065, ax + UP * 0.065, 0.007, "Wire", segments=8)
        spool(part, rng, ax)
        bolt(part, (0.0, y0 - 0.02, z), (0.0, hy + 0.03, z))
        w = Vector((0.0, y0 - 0.10, z))
        # cabo isolado preto (o G escurece o cinza), da bucha até o estribo, e para os dois lados da linha
        conductor(part, rng, bezier_pts(lvb, lvb + Vector((0.0, -0.15, -0.1)), w + Vector((0.3, -0.1, 0.25)), w + Vector((0.0, 0.0, 0.004))),
                  radius=0.009, slot="Paint", g=0.88)
        conductor(part, rng, [w + Vector((x, 0.0, 0.009)) for x in zsteps(-0.6, 0.6, 0.05)], radius=0.009, slot="Paint", g=0.88)
    # fio terra: do tanque, descendo pela face +X até o chão, preso a cada metro
    g0 = center + Vector((-0.24, 0.30, -0.40))
    path = bezier_pts(g0, g0 + Vector((-0.05, 0.0, -0.3)), Vector((hx + 0.012, 0.25, F.TRAFO_Z - 1.2)), Vector((hx + 0.012, 0.08, F.TRAFO_Z - 1.6)), 12)
    zz = F.TRAFO_Z - 1.6
    path += [Vector((F.pole_half(z)[0] + 0.012, 0.08, z)) for z in zsteps(zz, -0.2, 0.2)[1:]]
    conductor(part, rng, path, radius=0.0035)
    for z in zsteps(0.4, zz, 1.0):
        part.box((F.pole_half(z)[0] + 0.012, 0.08, z), (0.02, 0.04, 0.025), "Wire")


def span(part, rng, kind):
    """Os cabos de um vão: de um poste em x = −SPAN/2 ao outro em +SPAN/2, com a flecha no meio."""
    half = F.SPAN / 2
    for i, (x, y, z) in enumerate(F.pole_wires(kind)):
        sag = F.SPAN_SAG * rng.uniform(0.92, 1.08)
        xs = zsteps(-half, half, 0.4)
        pts = [Vector((x + xx, y, z - sag * (1.0 - (xx / half) ** 2))) for xx in xs]
        conductor(part, rng, pts)


# --- Poste de iluminação (bioma Comum) -----------------------------------------------------------

def plinth_color(rng):
    """Base de concreto: respingo de terra embaixo e manchas largas; a parte enterrada, manchada."""
    off = Vector([rng.uniform(-500.0, 500.0) for _ in range(3)])

    def color(p, n):
        if p.z < -0.02:
            return 0.9, 0.0
        r = 0.7 * clamp01(1.0 - (p.z + 0.02) / 0.12)
        r = max(r, 0.45 * clamp01(noise.noise(p * 3.0 + off) * 2.0 + 0.15))
        return r, 0.0
    return color


def hex_nut(part, at, bolt_r, up=UP):
    """Arruela e porca sextavada (3 × o raio do parafuso entre faces). Devolve o topo da porca."""
    at, up = Vector(at), Vector(up)
    m = Matrix.Translation(at) @ UP.rotation_difference(up).to_matrix().to_4x4()
    washer = [(0.0, 0.0), (2.2 * bolt_r, 0.0), (2.2 * bolt_r, 0.004), (0.0, 0.004)]
    h = 0.004 + 1.6 * bolt_r
    nut = [(0.0, 0.004), (1.73 * bolt_r, 0.004), (1.73 * bolt_r, h), (0.0, h)]
    part.transformed(m, lambda: part.lathe(washer, "Wire", 16, panel=0.4))
    part.transformed(m, lambda: part.lathe(nut, "Wire", 6, smooth=False, panel=0.5))
    return at + up * h


def lamp_base(part, rng, plinth_half, depth, flange_half, thick, bolt_r, bolts):
    """Base de concreto que sobe LAMP_PLINTH acima do chão, flange de aço e os chumbadores, cada um com
    arruela, duas porcas e a ponta da rosca. Devolve o z do assentamento (o topo do flange)."""
    loft(part, lambda z: chamfer_rect(plinth_half, plinth_half, 0.025), zsteps(-depth, F.LAMP_PLINTH, 0.1),
         "Precast", plinth_color(rng))
    z0 = F.LAMP_PLINTH
    part.box((0.0, 0.0, z0 + thick / 2), (2 * flange_half, 2 * flange_half, thick), "Wire", panel=0.45)
    for x, y in bolts:
        part.tube((x, y, z0 - 0.05), (x, y, z0 + thick + 4.2 * bolt_r + 0.02), bolt_r, "Wire", segments=10, caps=True)
        top = hex_nut(part, (x, y, z0 + thick), bolt_r)
        hex_nut(part, top, bolt_r)
    return z0 + thick


def galvanized(rng, pts):
    """Cor do aço galvanizado ao longo de uma `sweep`: o zinco velho escurece em manchas e escorridos (R)."""
    off = rng.uniform(-500.0, 500.0)

    def ring(i, a):
        p = pts[i]
        n = noise.noise(Vector((math.cos(a) * 1.2 + off, math.sin(a) * 1.2, p.z * 0.7)))
        drip = noise.noise(Vector((math.cos(a) * 6.0, math.sin(a) * 6.0 + off, p.z * 0.15)))
        r = max(0.6 * clamp01(n * 1.8 + 0.25), 0.5 * clamp01((drip - 0.2) * 3.0))
        return 1.0, r, 0.0, 0.0
    return ring


def shaft(part, rng, pts, diam, sides=28, flat=False, cap=True):
    """Tubo do poste ao longo de `pts` (do topo para a base), com o diâmetro de cada ponto."""
    part.sweep(pts, [d / 2 for d in diam], "Wire", sides=sides, cap=cap, smooth=not flat, ring=galvanized(rng, pts))


def luminaire(part, frame):
    """Luminária de LED de via (genérica): corpo de alumínio injetado cinza-escuro, que encaixa na ponta
    pelos 12 cm de trás, aletas no dorso e a lente embaixo, com os LEDs. `frame` leva o +X local (o
    comprimento) e o +Z (para cima) para o mundo, com a origem na ponta do poste. Devolve o centro da
    lente, no mundo."""
    L = 0.68

    def width(t):
        return 0.14 + 0.16 * clamp01(t / 0.25) + 0.02 * clamp01((t - 0.25) / 0.25) - 0.06 * clamp01((t - 0.5) / 0.18)

    def top(t):
        return 0.055 + 0.01 * clamp01(t / 0.3) - 0.035 * clamp01((t - 0.3) / 0.38)

    bot = 0.03

    def section(t):
        hw = width(t) / 2
        x0, x1, y0, y1, c = -top(t), bot, -hw, hw, 0.02
        return [(x0 + c, y0), (x1 - c, y0), (x1, y0 + c), (x1, y1 - c), (x1 - c, y1), (x0 + c, y1), (x0, y1 - c), (x0, y0 + c)]

    # o loft corre em z; esta rotação leva z para o +X do corpo, e o x da seção para baixo (−Z)
    m = frame @ Matrix.Translation((-0.12, 0.0, 0.0)) @ Matrix.Rotation(math.pi / 2, 4, "Y")
    part.transformed(m, lambda: loft(part, section, zsteps(0.0, L, 0.04), "Paint", flat_color(0.15)))
    for k in range(7):  # aletas de dissipação no dorso
        y = -0.09 + 0.03 * k
        part.transformed(m, lambda y=y: part.box((-top(0.42) - 0.010, y, 0.42), (0.024, 0.005, 0.30), "Paint", panel=0.25))

    def lens_build():
        x = bot + 0.0015
        part.quad([(x, -0.115, 0.22), (x, 0.115, 0.22), (x, 0.115, 0.62), (x, -0.115, 0.62)], "Lens",
                  normal=(1.0, 0.0, 0.0), panel=0.0)
        for i in range(4):
            for j in range(9):
                disc(part, (x + 0.0003, -0.075 + 0.05 * i, 0.25 + 0.042 * j), (1.0, 0.0, 0.0), 0.011, "Lens", 1.0, 0.0)
    part.transformed(m, lens_build)
    return m @ Vector((bot + 0.002, 0.0, 0.42))


def floodlight(part, frame, w=0.32, h=0.26):
    """Projetor de LED (genérico): caixa cinza-escuro com aletas atrás, moldura, vidro com os LEDs e a lira
    (o suporte em U). `frame` tem a origem no ponto de fixação da lira e o vidro olhando para +X.
    Devolve o centro do vidro, no mundo."""
    f = frame @ Matrix.Translation((0.20, 0.0, 0.0))

    def build():
        part.box((-0.045, 0.0, 0.0), (0.07, w, h), "Paint", panel=0.15)
        for k in range(9):
            part.box((-0.095, -w / 2 + 0.03 + k * (w - 0.06) / 8, 0.0), (0.04, 0.004, h - 0.04), "Paint", panel=0.25)
        for y, z, sy, sz in ((0.0, h / 2 - 0.01, w, 0.02), (0.0, -h / 2 + 0.01, w, 0.02),
                             (w / 2 - 0.01, 0.0, 0.02, h), (-w / 2 + 0.01, 0.0, 0.02, h)):
            part.box((-0.002, y, z), (0.016, sy, sz), "Paint", panel=0.1)  # moldura
        part.quad([(-0.005, -w / 2 + 0.02, -h / 2 + 0.02), (-0.005, w / 2 - 0.02, -h / 2 + 0.02),
                   (-0.005, w / 2 - 0.02, h / 2 - 0.02), (-0.005, -w / 2 + 0.02, h / 2 - 0.02)], "Lens",
                  normal=(1.0, 0.0, 0.0), panel=0.0)
        for i in range(4):
            for j in range(3):
                disc(part, (-0.0045, -0.09 + 0.06 * i, -0.06 + 0.06 * j), (1.0, 0.0, 0.0), 0.016, "Lens", 1.0, 0.0)
        # lira: dos pinos nas laterais até a barra de fixação atrás
        for s in (-1.0, 1.0):
            y = s * (w / 2 + 0.008)
            part.beam((-0.045, y, 0.0), (-0.20, y, 0.0), 0.035, "Wire", height=0.006, up=(0.0, 1.0, 0.0))
            part.tube((-0.045, s * (w / 2), 0.0), (-0.045, s * (w / 2 + 0.02), 0.0), 0.009, "Wire", segments=6, caps=True)
        part.beam((-0.20, -(w / 2 + 0.011), 0.0), (-0.20, w / 2 + 0.011, 0.0), 0.035, "Wire", height=0.006, up=(1.0, 0.0, 0.0))
    part.transformed(f, build)
    return f @ Vector((0.0, 0.0, 0.0))


def painted_number(part, z, radius_at, facing_yaw, txt):
    """Número do ponto de luz pintado de preto no fuste, virado para `facing_yaw` (graus)."""
    a = math.radians(facing_yaw)
    d = Vector((math.cos(a), math.sin(a), 0.0))
    right = Vector((-math.sin(a), math.cos(a), 0.0))  # a direita de quem olha o poste de frente
    size = 0.045
    width = len(txt) * size * 0.9 - size * 0.3
    origin = d * radius_at(z) - right * (width / 2) + UP * z

    def onto(p):  # cada ponta de traço vai para a superfície, um pouco à frente (o fuste é curvo)
        h = Vector((p.x, p.y, 0.0))
        return h.normalized() * (radius_at(p.z) + 0.0012) + UP * p.z
    text(part, txt, origin, right, UP, size, 0.007, d, "Wire", 0.0, 0.92, onto=onto)


def lamp_curved(part, rng, v):
    z0 = lamp_base(part, rng, 0.30, v.sink, 0.17, 0.016, 0.012,
                   [(sx * 0.125, sy * 0.125) for sx in (-1, 1) for sy in (-1, 1)])
    th = math.radians(F.LAMP_BEND)
    R = F.LAMP_BEND_R
    tip = (F.LAMP_ARM - R * (1.0 - math.cos(th))) / math.sin(th)
    zc = z0 + 9.0 - R * math.sin(th) - tip * math.cos(th)
    arc_len = R * th
    end = Vector((R * (1.0 - math.cos(th)), 0.0, zc + R * math.sin(th)))
    tdir = Vector((math.sin(th), 0.0, math.cos(th)))
    sockets = []
    for k, yaw in enumerate(v.light_yaws):
        rot = Matrix.Rotation(math.radians(yaw), 4, "Z")
        # do topo para a base: ponta reta, arco e, no primeiro braço, a coluna
        pts, dia = [end + tdir * tip, end], [F.LAMP_TIP_D, F.LAMP_TIP_D]
        for i in range(1, 25):
            phi = th * (1.0 - i / 24)
            pts.append(Vector((R * (1.0 - math.cos(phi)), 0.0, zc + R * math.sin(phi))))
            dia.append(F.LAMP_TIP_D + (arc_len * i / 24) * F.LAMP_TAPER)
        if k == 0:
            for z in zsteps(z0 - 0.01, zc, 0.25)[::-1][1:]:
                pts.append(Vector((0.0, 0.0, z)))
                dia.append(F.LAMP_TIP_D + (arc_len + zc - z) * F.LAMP_TAPER)
        else:  # o segundo braço nasce da mesma coluna, um pouco mais fino para não brigar com o primeiro
            pts.append(Vector((0.0, 0.0, zc - 0.3)))
            dia.append(F.LAMP_TIP_D + (arc_len + 0.3) * F.LAMP_TAPER)
            dia = [d * 0.995 for d in dia]
        shaft(part, rng, [rot @ p for p in pts], dia)
        frame = rot @ Matrix.Translation(end + tdir * tip) @ Matrix.Rotation(-(math.pi / 2 - th), 4, "Y")
        sockets.append((v.sockets[k], luminaire(part, frame), yaw))

    def radius_at(z):
        return (F.LAMP_TIP_D + (arc_len + zc - z) * F.LAMP_TAPER) / 2
    # janela de inspeção nas costas (ou de lado, no braço duplo), com dois parafusos
    side = v.light_yaws[0] + (90.0 if v.arms > 1 else 180.0)
    back = math.radians(side)
    d = Vector((math.cos(back), math.sin(back), 0.0))
    zw = z0 + 0.65
    m = Matrix.Translation(d * (radius_at(zw) + 0.003) + UP * zw) @ Matrix.Rotation(back, 4, "Z")
    part.transformed(m, lambda: part.box((0.0, 0.0, 0.0), (0.006, 0.085, 0.30), "Wire", panel=0.6))
    for dz in (0.12, -0.12):
        part.transformed(m, lambda dz=dz: part.tube((0.002, 0.0, dz), (0.008, 0.0, dz), 0.007, "Wire", segments=10, caps=True))
    # o número do ponto, do lado da rua (no braço duplo, do outro lado da janela)
    painted_number(part, z0 + 2.4, radius_at, side + 180.0 if v.arms > 1 else v.light_yaws[0], "017")
    return sockets


def lamp_straight(part, rng, v):
    tower = v.kind == "torre20"
    H, top_d = (20.0, 0.125) if tower else (12.0, 0.114)
    if tower:
        bolts = [(0.33 * math.cos(a), 0.33 * math.sin(a)) for a in (math.pi / 8 + math.pi / 4 * k for k in range(8))]
        z0 = lamp_base(part, rng, 0.80, v.sink, 0.40, 0.035, 0.018, bolts)
    else:
        z0 = lamp_base(part, rng, 0.40, v.sink, 0.21, 0.022, 0.0135,
                       [(sx * 0.16, sy * 0.16) for sx in (-1, 1) for sy in (-1, 1)])
    ztop = z0 + H

    def diam(z):
        return top_d + (ztop - z) * F.LAMP_TAPER
    zs = zsteps(z0 - 0.01, ztop, 0.25)[::-1]
    pts = [Vector((0.0, 0.0, z)) for z in zs]
    # a torre tem 16 lados e uma emenda de encaixe na metade, onde o gomo de cima entra no de baixo
    shaft(part, rng, pts, [diam(z) for z in zs], sides=16 if tower else 28, flat=tower)
    if tower:
        zj = z0 + 10.0
        zs = zsteps(zj - 0.18, zj, 0.06)[::-1]
        shaft(part, rng, [Vector((0.0, 0.0, z)) for z in zs], [diam(z) + 0.016 for z in zs], sides=16, flat=True)
    sockets = []
    if not tower:
        # adaptador no topo e a travessa de 1,6 m em Y, com quatro projetores olhando para +X
        part.tube((0.0, 0.0, ztop), (0.0, 0.0, ztop + 0.12), 0.04, "Wire", segments=16, caps=True)
        zb = ztop + 0.16
        part.tube((0.0, -0.80, zb), (0.0, 0.80, zb), 0.03, "Wire", segments=16, caps=True)
        part.box((0.0, 0.0, zb), (0.10, 0.14, 0.10), "Wire", panel=0.4)
        for k, y in enumerate((-0.6, -0.2, 0.2, 0.6)):
            frame = Matrix.Translation((0.035, y, zb)) @ Matrix.Rotation(math.radians(F.FLOOD_TILT), 4, "Y")
            sockets.append((v.sockets[k], floodlight(part, frame), v.light_yaws[k]))
        painted_number(part, z0 + 2.4, lambda z: diam(z) / 2, 0.0, "P04")
        return sockets
    # coroa fixa: anel de 0,85 m de raio, oito raios até o fuste e oito projetores para fora
    zr = ztop - 0.35
    ring = [Vector((0.85 * math.cos(a), 0.85 * math.sin(a), zr)) for a in (2 * math.pi * k / 48 for k in range(49))]
    part.sweep(ring, [0.03] * len(ring), "Wire", sides=12)
    for k in range(4):
        a = math.pi / 4 + math.pi / 2 * k
        d = Vector((math.cos(a), math.sin(a), 0.0))
        part.tube(d * (diam(zr) / 2) + UP * (zr + 0.25), d * 0.85 + UP * zr, 0.022, "Wire", segments=10)
        part.tube(d * (diam(zr) / 2) + UP * (zr - 0.05), d * 0.85 + UP * zr, 0.022, "Wire", segments=10)
    for k, yaw in enumerate(v.light_yaws):
        a = math.radians(yaw)
        frame = (Matrix.Translation((0.85 * math.cos(a), 0.85 * math.sin(a), zr)) @ Matrix.Rotation(a, 4, "Z")
                 @ Matrix.Translation((0.03, 0.0, 0.0)) @ Matrix.Rotation(math.radians(F.CROWN_TILT), 4, "Y"))
        sockets.append((v.sockets[k], floodlight(part, frame, 0.40, 0.32), yaw))
    # tampa e captor de raios (Franklin) de 1,5 m
    part.tube((0.0, 0.0, ztop), (0.0, 0.0, ztop + 0.02), diam(ztop) / 2 + 0.01, "Wire", segments=16, caps=True)
    # suporte da luz de obstáculo: um braço curto no topo, com a chapa onde ela é aparafusada
    part.beam((diam(ztop) / 2, 0.0, ztop - 0.06), (0.22, 0.0, ztop - 0.06), 0.04, "Wire", height=0.008)
    part.box((0.22, 0.0, ztop - 0.052), (0.16, 0.16, 0.008), "Wire", panel=0.4)
    sockets.append(("Obstacle_01", (0.22, 0.0, ztop - 0.048), 0.0))
    part.sweep([Vector((0.0, 0.0, ztop + 1.5)), Vector((0.0, 0.0, ztop + 1.4)), Vector((0.0, 0.0, ztop))],
               [0.002, 0.009, 0.012], "Wire", sides=10, cap=True)
    # porta de acesso embaixo, com a fechadura, e o número da torre
    d = Vector((-1.0, 0.0, 0.0))
    zd = z0 + 0.75
    part.box(d * (diam(zd) / 2 + 0.004) + UP * zd, (0.008, 0.26, 0.70), "Wire", panel=0.6)
    part.box(d * (diam(zd) / 2 + 0.012) + UP * (zd + 0.1), (0.012, 0.04, 0.06), "Paint", panel=0.3)
    painted_number(part, z0 + 2.6, lambda z: diam(z) / 2, 0.0, "T01")
    return sockets


def lamp(part, rng, sp, v):
    return lamp_curved(part, rng, v) if v.kind == "curvo" else lamp_straight(part, rng, v)


# --- Placas, biruta e luz de obstáculo (bioma Comum) ---------------------------------------------

# Fonte de traço em caixa alta, numa caixa de 0,6 × 1 (largura × altura da maiúscula), para as placas.
# Acentos e cedilha ficam fora da caixa (acima ou abaixo).
SIGN_FONT = {
    "A": [(0, 0, .3, 1), (.3, 1, .6, 0), (.12, .38, .48, .38)],
    "B": [(0, 0, 0, 1), (0, 1, .45, 1), (.45, 1, .55, .9), (.55, .9, .55, .6), (.55, .6, .45, .52), (0, .52, .45, .52),
          (.45, .52, .6, .42), (.6, .42, .6, .1), (.6, .1, .5, 0), (.5, 0, 0, 0)],
    "C": [(.6, .85, .45, 1), (.45, 1, .15, 1), (.15, 1, 0, .85), (0, .85, 0, .15), (0, .15, .15, 0), (.15, 0, .45, 0),
          (.45, 0, .6, .15)],
    "D": [(0, 0, 0, 1), (0, 1, .4, 1), (.4, 1, .6, .8), (.6, .8, .6, .2), (.6, .2, .4, 0), (.4, 0, 0, 0)],
    "E": [(.6, 1, 0, 1), (0, 1, 0, 0), (0, 0, .6, 0), (0, .52, .45, .52)],
    "F": [(.6, 1, 0, 1), (0, 1, 0, 0), (0, .52, .45, .52)],
    "G": [(.6, .85, .45, 1), (.45, 1, .15, 1), (.15, 1, 0, .85), (0, .85, 0, .15), (0, .15, .15, 0), (.15, 0, .45, 0),
          (.45, 0, .6, .15), (.6, .15, .6, .45), (.6, .45, .32, .45)],
    "H": [(0, 0, 0, 1), (.6, 0, .6, 1), (0, .52, .6, .52)],
    "I": [(.3, 0, .3, 1), (.12, 1, .48, 1), (.12, 0, .48, 0)],
    "J": [(.5, 1, .5, .15), (.5, .15, .35, 0), (.35, 0, .12, 0), (.12, 0, 0, .15)],
    "K": [(0, 0, 0, 1), (.6, 1, 0, .42), (.2, .6, .6, 0)],
    "L": [(0, 1, 0, 0), (0, 0, .6, 0)],
    "M": [(0, 0, 0, 1), (0, 1, .3, .5), (.3, .5, .6, 1), (.6, 1, .6, 0)],
    "N": [(0, 0, 0, 1), (0, 1, .6, 0), (.6, 0, .6, 1)],
    "O": [(.15, 0, .45, 0), (.45, 0, .6, .15), (.6, .15, .6, .85), (.6, .85, .45, 1), (.45, 1, .15, 1), (.15, 1, 0, .85),
          (0, .85, 0, .15), (0, .15, .15, 0)],
    "P": [(0, 0, 0, 1), (0, 1, .45, 1), (.45, 1, .6, .88), (.6, .88, .6, .6), (.6, .6, .45, .48), (.45, .48, 0, .48)],
    "Q": [(.15, 0, .45, 0), (.45, 0, .6, .15), (.6, .15, .6, .85), (.6, .85, .45, 1), (.45, 1, .15, 1), (.15, 1, 0, .85),
          (0, .85, 0, .15), (0, .15, .15, 0), (.38, .22, .62, -.05)],
    "R": [(0, 0, 0, 1), (0, 1, .45, 1), (.45, 1, .6, .88), (.6, .88, .6, .62), (.6, .62, .45, .5), (.45, .5, 0, .5),
          (.3, .5, .6, 0)],
    "S": [(.6, .85, .45, 1), (.45, 1, .15, 1), (.15, 1, 0, .85), (0, .85, 0, .65), (0, .65, .15, .52), (.15, .52, .45, .48),
          (.45, .48, .6, .35), (.6, .35, .6, .15), (.6, .15, .45, 0), (.45, 0, .15, 0), (.15, 0, 0, .15)],
    "T": [(0, 1, .6, 1), (.3, 1, .3, 0)],
    "U": [(0, 1, 0, .15), (0, .15, .15, 0), (.15, 0, .45, 0), (.45, 0, .6, .15), (.6, .15, .6, 1)],
    "V": [(0, 1, .3, 0), (.3, 0, .6, 1)],
    "W": [(0, 1, .12, 0), (.12, 0, .3, .55), (.3, .55, .48, 0), (.48, 0, .6, 1)],
    "X": [(0, 1, .6, 0), (0, 0, .6, 1)],
    "Y": [(0, 1, .3, .5), (.6, 1, .3, .5), (.3, .5, .3, 0)],
    "Z": [(0, 1, .6, 1), (.6, 1, 0, 0), (0, 0, .6, 0)],
    "0": [(.15, 0, .45, 0), (.45, 0, .6, .15), (.6, .15, .6, .85), (.6, .85, .45, 1), (.45, 1, .15, 1), (.15, 1, 0, .85),
          (0, .85, 0, .15), (0, .15, .15, 0)],
    "1": [(.3, 0, .3, 1), (.3, 1, .1, .8), (.1, 0, .5, 0)],
    "2": [(0, .8, .15, 1), (.15, 1, .45, 1), (.45, 1, .6, .8), (.6, .8, .6, .62), (.6, .62, 0, 0), (0, 0, .6, 0)],
    "3": [(0, 1, .6, 1), (.6, 1, .3, .58), (.3, .58, .5, .55), (.5, .55, .6, .4), (.6, .4, .6, .15), (.6, .15, .45, 0),
          (.45, 0, .1, 0), (.1, 0, 0, .12)],
    "4": [(.45, 0, .45, 1), (.45, 1, 0, .3), (0, .3, .6, .3)],
    "5": [(.6, 1, 0, 1), (0, 1, 0, .55), (0, .55, .45, .58), (.45, .58, .6, .42), (.6, .42, .6, .15), (.6, .15, .45, 0),
          (.45, 0, .1, 0), (.1, 0, 0, .12)],
    "6": [(.6, .88, .45, 1), (.45, 1, .15, 1), (.15, 1, 0, .85), (0, .85, 0, .15), (0, .15, .15, 0), (.15, 0, .45, 0),
          (.45, 0, .6, .15), (.6, .15, .6, .4), (.6, .4, .45, .55), (.45, .55, 0, .55)],
    "7": [(0, 1, .6, 1), (.6, 1, .2, 0)],
    "8": [(.15, .52, 0, .65), (0, .65, 0, .85), (0, .85, .15, 1), (.15, 1, .45, 1), (.45, 1, .6, .85), (.6, .85, .6, .65),
          (.6, .65, .45, .52), (.45, .52, .15, .52), (.15, .52, 0, .38), (0, .38, 0, .15), (0, .15, .15, 0), (.15, 0, .45, 0),
          (.45, 0, .6, .15), (.6, .15, .6, .38), (.6, .38, .45, .52)],
    "9": [(0, .12, .15, 0), (.15, 0, .45, 0), (.45, 0, .6, .15), (.6, .15, .6, .85), (.6, .85, .45, 1), (.45, 1, .15, 1),
          (.15, 1, 0, .85), (0, .85, 0, .6), (0, .6, .15, .45), (.15, .45, .6, .45)],
    "/": [(0, 0, .6, 1)],
    "-": [(.1, .5, .5, .5)],
}
SIGN_MARKS = {  # letra acentuada -> (letra base, traços do acento)
    "Á": ("A", [(.25, 1.12, .45, 1.3)]),
    "Í": ("I", [(.25, 1.12, .45, 1.3)]),
    "Ã": ("A", [(.05, 1.12, .2, 1.24), (.2, 1.24, .4, 1.14), (.4, 1.14, .55, 1.26)]),
    "Õ": ("O", [(.05, 1.12, .2, 1.24), (.2, 1.24, .4, 1.14), (.4, 1.14, .55, 1.26)]),
    "Ê": ("E", [(.12, 1.12, .3, 1.28), (.3, 1.28, .48, 1.12)]),
    "Ç": ("C", [(.3, 0, .3, -.12), (.3, -.12, .42, -.18), (.42, -.18, .32, -.28)]),
}
SIGN_ADVANCE = 0.82  # avanço de uma letra para a próxima, em alturas de letra
SIGN_STROKE = 0.16   # espessura do traço, em alturas de letra (o negrito da Helvetica Bold)


def glyph_strokes(ch):
    if ch in SIGN_MARKS:
        base, extra = SIGN_MARKS[ch]
        return SIGN_FONT[base] + extra
    return SIGN_FONT.get(ch, [])


def text_width(s, size):
    return (len(s) - 1) * SIGN_ADVANCE * size + 0.6 * size if s else 0.0


def fit(lines, width, size_max):
    """A maior altura de letra (até `size_max`) em que todas as linhas cabem na largura."""
    return min([size_max] + [width / ((len(x) - 1) * SIGN_ADVANCE + 0.6 + SIGN_STROKE) for x in lines if x])


def sign_text(part, s, center, size, slot, r, g, lift, plane_y):
    """Uma linha de texto centrada em `center` = (x, z), na face da placa em y = plane_y, olhando para
    −Y (quem lê fica em −Y: o +X é a direita). Traços em negrito, com as pontas um pouco além."""
    x0 = center[0] - text_width(s, size) / 2
    nrm = Vector((0.0, -1.0, 0.0))
    wid = size * SIGN_STROKE
    for i, ch in enumerate(s):
        ox = x0 + i * SIGN_ADVANCE * size
        for k, (a0, b0, a1, b1) in enumerate(glyph_strokes(ch)):
            # cada traço um pouco mais à frente que o anterior: traços sobrepostos no mesmo plano
            # brigariam pelo pixel (z-fighting) e deixariam quadradinhos nas juntas
            y = plane_y - lift - 0.00004 * k
            a = Vector((ox + a0 * size, y, center[1] - size / 2 + b0 * size))
            b = Vector((ox + a1 * size, y, center[1] - size / 2 + b1 * size))
            stroke(part, a, b, wid, nrm, slot, r, g)
            # as juntas e as pontas arredondadas, sem esticar o traço (esticado, ele espetava nas curvas)
            for p_ in (a, b):
                disc(part, p_ - Vector((0.0, 0.00002, 0.0)), nrm, wid / 2, slot, r, g, sides=10)


def clip_rect(pts, x0, x1, z0, z1):
    """Recorta um polígono convexo [(x, z)] no retângulo (Sutherland–Hodgman)."""
    def clip(poly, inside, cut):
        out = []
        for i, cur in enumerate(poly):
            prev = poly[i - 1]
            if inside(cur):
                if not inside(prev):
                    out.append(cut(prev, cur))
                out.append(cur)
            elif inside(prev):
                out.append(cut(prev, cur))
        return out

    def at_x(xc):
        return lambda p, q: (xc, p[1] + (q[1] - p[1]) * (xc - p[0]) / (q[0] - p[0]))

    def at_z(zc):
        return lambda p, q: (p[0] + (q[0] - p[0]) * (zc - p[1]) / (q[1] - p[1]), zc)
    for inside, cut in ((lambda p: p[0] >= x0, at_x(x0)), (lambda p: p[0] <= x1, at_x(x1)),
                        (lambda p: p[1] >= z0, at_z(z0)), (lambda p: p[1] <= z1, at_z(z1))):
        pts = clip(pts, inside, cut)
        if not pts:
            return []
    return pts


def flat_poly(part, pts, plane_y, lift, slot, r, g):
    """Polígono chapado (x, z) na face da placa, em leque a partir do centro: manchas de cor e pictogramas.
    Os pontos vão em volta do centro, sem cruzar (forma estrelada)."""
    c = Vector((sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)))
    mi = part.slot(slot)
    nrm = Vector((0.0, -1.0, 0.0))
    for a, b in zip(pts, pts[1:] + pts[:1]):
        vs = [part.bm.verts.new((x, plane_y - lift, z)) for x, z in (tuple(c), a, b)]
        f = colored_face(part, vs, mi, flat_color(r, g))
        if f.normal.dot(nrm) < 0:
            f.normal_flip()


def ring_poly(part, center, r_out, r_in, plane_y, lift, slot, r, g, n=48):
    """Anel chapado: a faixa circular do sinal de proibição."""
    mi = part.slot(slot)
    nrm = Vector((0.0, -1.0, 0.0))
    for k in range(n):
        a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        pts = [(center[0] + rr * math.cos(a), center[1] + rr * math.sin(a)) for rr, a in
               ((r_in, a0), (r_out, a0), (r_out, a1), (r_in, a1))]
        vs = [part.bm.verts.new((x, plane_y - lift, z)) for x, z in pts]
        f = colored_face(part, vs, mi, flat_color(r, g))
        if f.normal.dot(nrm) < 0:
            f.normal_flip()


FLAME = [(0.50, 0.00), (0.72, 0.04), (0.88, 0.16), (0.95, 0.34), (0.92, 0.52), (0.82, 0.68), (0.70, 0.84),
         (0.64, 1.00), (0.58, 0.84), (0.52, 0.72), (0.46, 0.80), (0.38, 0.90), (0.35, 0.74), (0.26, 0.62),
         (0.16, 0.50), (0.08, 0.36), (0.09, 0.20), (0.22, 0.07)]  # contorno de chama numa caixa 1 × 1


def flame_outline(cx, cz, h):
    """Contorno de chama (pictograma de incêndio): base redonda, ponta torta e uma língua à esquerda.
    Altura `h`, largura 0,8 h, com a base em z = cz."""
    return [(cx + (x - 0.5) * 0.8 * h, cz + y * h) for x, y in FLAME]


def explosion_outline(cx, cz, rad):
    """Estrela de explosão com 10 pontas irregulares."""
    pts = []
    for k in range(20):
        a = 2 * math.pi * k / 20 + 0.1
        rr = rad * (1.0 if k % 2 == 0 else 0.48) * (0.85 + 0.15 * math.cos(5 * a))
        pts.append((cx + rr * math.cos(a), cz + rr * math.sin(a)))
    return pts


def sign_plate(part, rng, w, h, cz, thick=0.002, back_y=0.0):
    """Chapa de alumínio com a borda dobrada (2 cm para trás). A face fica em y = back_y − thick, para −Y.
    Devolve o y da face. O verso e a borda são alumínio cru (Wire); a frente recebe a película."""
    yf = back_y - thick
    part.box((0.0, back_y - thick / 2, cz), (w, thick, h), "Wire", panel=0.5)
    for sx in (-1.0, 1.0):  # dobras laterais, para trás
        part.box((sx * (w / 2 - 0.001), back_y + 0.01, cz), (0.002, 0.02, h), "Wire", panel=0.5)
    for sz in (-1.0, 1.0):
        part.box((0.0, back_y + 0.01, cz + sz * (h / 2 - 0.001)), (w, 0.02, 0.002), "Wire", panel=0.5)
    return yf


def film(part, w, h, cz, yf, slot, r, g, inset=0.0):
    """A película refletiva da frente, um retângulo chapado de cor."""
    x0, x1, z0, z1 = -w / 2 + inset, w / 2 - inset, cz - h / 2 + inset, cz + h / 2 - inset
    flat_poly(part, [(x0, z0), (x1, z0), (x1, z1), (x0, z1)], yf, 0.0004, slot, r, g)


def sign_posts(part, rng, xs, top, sink, y=0.035):
    """Postes de tubo galvanizado de 2", tampados, com as abraçadeiras da placa."""
    for x in xs:
        part.tube((x, y, -sink), (x, y, top), F.SIGN_POST_D / 2, "Wire", segments=16, caps=True)
        part.transformed(Matrix.Translation((x, y, top)), lambda: part.lathe(
            [(0.0, 0.0), (F.SIGN_POST_D / 2 + 0.003, 0.0), (F.SIGN_POST_D / 2 + 0.003, 0.012), (0.0, 0.018)], "Wire", 16))


def clamps(part, xs, zs, y_post=0.035):
    """Abraçadeiras: uma fita em volta do poste presa atrás da chapa, com dois parafusos."""
    for x in xs:
        for z in zs:
            ring = [Vector((x + (F.SIGN_POST_D / 2 + 0.004) * math.cos(a), y_post + (F.SIGN_POST_D / 2 + 0.004) * math.sin(a), z))
                    for a in (2 * math.pi * k / 20 for k in range(21))]
            part.sweep(ring, [0.004] * len(ring), "Wire", sides=4)
            part.box((x, 0.006, z), (0.08, 0.008, 0.03), "Wire", panel=0.4)


def sign(part, rng, sp, v):
    w, h = v.size
    if v.kind == "cerca":
        # amarrada nos fios de 1,10 e 1,50 m, na frente da cerca (face +Y dos mourões), olhando para +Y:
        # monta olhando para −Y e gira 180° no fim
        cz = 1.30
        n0 = len(part.bm.verts)
        yf = sign_plate(part, rng, w, h, cz, back_y=0.0)
        film(part, w, h, cz, yf, "Sign", 0.0, 0.0)
        flat_poly(part, [(-w / 2, cz + h / 2 - 0.12), (w / 2, cz + h / 2 - 0.12), (w / 2, cz + h / 2), (-w / 2, cz + h / 2)],
                  yf, 0.0008, "Sign", 1.0, 0.0)
        sign_text(part, v.lines[0], (0.0, cz + h / 2 - 0.06), fit(v.lines[:1], w - 0.06, 0.055), "Sign", 0.0, 0.0, 0.0012, yf)
        sign_text(part, v.lines[1], (0.0, cz - 0.05), fit(v.lines[1:], w - 0.06, 0.045), "Sign", 0.0, 0.95, 0.0012, yf)
        # arames de amarração nos quatro cantos, dando a volta no fio
        for x in (-w / 2 + 0.03, w / 2 - 0.03):
            for z in (1.10, 1.50):
                loop = [Vector((x + 0.006 * math.cos(a), 0.012 + 0.012 * math.sin(a), z)) for a in
                        (2 * math.pi * k / 12 for k in range(13))]
                part.sweep([Vector((x, -0.003, z + (0.02 if z < cz else -0.02))), Vector((x, 0.012, z))], [0.0012, 0.0012], "Wire", sides=4)
                part.sweep(loop, [0.0012] * len(loop), "Wire", sides=4)
        part.bm.verts.ensure_lookup_table()
        # o pivô fica no meio da placa; no jogo, ele vai 1,4 cm à frente do fio (F.FENCE_WIRE_Y + 0,0156)
        rot = Matrix.Rotation(math.pi, 4, "Z")
        for vert in list(part.bm.verts)[n0:]:
            vert.co = rot @ vert.co
        part.bm.normal_update()
        return
    two = v.posts == 2
    xs = (-w / 2 + 0.18, w / 2 - 0.18) if two else (0.0,)
    cz = F.SIGN_BOTTOM + h / 2
    top = cz + h / 2 - 0.03
    yf = sign_plate(part, rng, w, h, cz)
    sign_posts(part, rng, xs, top, v.sink)
    clamps(part, xs, (cz + h / 2 - 0.12, cz - h / 2 + 0.12))
    if v.kind == "restrita":
        film(part, w, h, cz, yf, "Sign", 0.0, 0.0)
        band = 0.26
        flat_poly(part, [(-w / 2, cz + h / 2 - band), (w / 2, cz + h / 2 - band), (w / 2, cz + h / 2), (-w / 2, cz + h / 2)],
                  yf, 0.0008, "Sign", 1.0, 0.0)
        sign_text(part, v.lines[0], (0.0, cz + h / 2 - band / 2), fit(v.lines[:1], w - 0.10, 0.12), "Sign", 0.0, 0.0, 0.0012, yf)
        size = fit(v.lines[1:], w - 0.10, 0.10)
        for i, line in enumerate(v.lines[1:]):
            sign_text(part, line, (0.0, cz + h / 2 - band - 0.12 - i * 0.17), size, "Sign", 0.0, 0.95, 0.0012, yf)
        return
    if v.kind == "exclusao":
        # amarela, com a faixa zebrada preta e amarela em volta
        film(part, w, h, cz, yf, "SignYellow", 0.0, 0.0)
        b = 0.09
        x0, x1, z0, z1 = -w / 2, w / 2, cz - h / 2, cz + h / 2
        for k in range(-30, 40):
            # listras pretas a 45°, de 6 cm a cada 12 cm, recortadas na chapa
            xa = x0 + k * 0.12
            stripe = [(xa, z0), (xa + 0.06, z0), (xa + 0.06 + h, z1), (xa + h, z1)]
            clipped = clip_rect(stripe, x0, x1, z0, z1)
            if len(clipped) >= 3:
                flat_poly(part, clipped, yf, 0.0008, "SignYellow", 0.0, 0.95)
        # o miolo amarelo cobre as listras, e sobra a moldura zebrada de 9 cm
        flat_poly(part, [(x0 + b, z0 + b), (x1 - b, z0 + b), (x1 - b, z1 - b), (x0 + b, z1 - b)], yf, 0.0011,
                  "SignYellow", 0.0, 0.0)
        big, small = fit(v.lines[:2], w - 2 * b - 0.08, 0.15), fit(v.lines[2:], w - 2 * b - 0.08, 0.11)
        zs = (cz + 0.32, cz + 0.12, cz - 0.12, cz - 0.30)
        for line, size, z in zip(v.lines, (big, big, small, small), zs):
            sign_text(part, line, (0.0, z), size, "SignYellow", 0.0, 0.95, 0.0012, yf)
        return
    # alerta e proibição: o símbolo em cima, a mensagem embaixo, em chapa branca
    film(part, w, h, cz, yf, "Sign", 0.0, 0.0)
    sym_c = (0.0, cz + h / 2 - 0.29)
    if v.kind == "alerta":
        side = 0.50
        tri = [(sym_c[0] - side / 2, sym_c[1] - side * 0.29), (sym_c[0] + side / 2, sym_c[1] - side * 0.29),
               (sym_c[0], sym_c[1] + side * 0.577)]
        flat_poly(part, tri, yf, 0.0008, "SignYellow", 0.0, 0.95)  # faixa triangular preta
        k = 0.78
        cx, cy = sum(p[0] for p in tri) / 3, sum(p[1] for p in tri) / 3
        inner = [(cx + (px - cx) * k, cy + (py - cy) * k) for px, py in tri]
        flat_poly(part, inner, yf, 0.0012, "SignYellow", 0.0, 0.0)  # fundo amarelo
        if v.symbol == "!":
            bx = 0.022
            flat_poly(part, [(cx - bx, cy - 0.02), (cx + bx, cy - 0.02), (cx + bx * 1.3, cy + 0.12), (cx - bx * 1.3, cy + 0.12)],
                      yf, 0.0016, "SignYellow", 0.0, 0.95)
            dot = [(cx + 0.024 * math.cos(a), cy - 0.065 + 0.024 * math.sin(a)) for a in (2 * math.pi * i / 16 for i in range(16))]
            flat_poly(part, dot, yf, 0.0016, "SignYellow", 0.0, 0.95)
        elif v.symbol == "fogo":
            flat_poly(part, flame_outline(cx, cy - 0.10, 0.2), yf, 0.0016, "SignYellow", 0.0, 0.95)
            flat_poly(part, [(cx - 0.09, cy - 0.11), (cx + 0.09, cy - 0.11), (cx + 0.09, cy - 0.095), (cx - 0.09, cy - 0.095)],
                      yf, 0.0016, "SignYellow", 0.0, 0.95)
        else:  # explosão: estrela e estilhaços
            flat_poly(part, explosion_outline(cx, cy - 0.01, 0.1), yf, 0.0016, "SignYellow", 0.0, 0.95)
            for a in (0.5, 1.4, 2.4, 3.5, 5.6):  # estilhaços, longe da borda do triângulo
                fx, fz = cx + 0.10 * math.cos(a), cy - 0.01 + 0.085 * math.sin(a)
                flat_poly(part, [(fx - 0.01, fz - 0.008), (fx + 0.012, fz - 0.004), (fx + 0.006, fz + 0.012)],
                          yf, 0.0016, "SignYellow", 0.0, 0.95)
    else:  # proibido produzir chama: chama preta, faixa circular e barra vermelhas
        R = 0.21
        flat_poly(part, flame_outline(sym_c[0], sym_c[1] - 0.12, 0.24), yf, 0.0008, "Sign", 0.0, 0.95)
        ring_poly(part, sym_c, R, R - 0.04, yf, 0.0012, "Sign", 1.0, 0.0)
        a = math.radians(45.0)
        d = Vector((math.cos(a), math.sin(a))) * (R - 0.02)
        n = Vector((-math.sin(a), math.cos(a))) * 0.02
        cxy = Vector(sym_c)
        bar = [tuple(cxy - d - n), tuple(cxy + d - n), tuple(cxy + d + n), tuple(cxy - d + n)]
        flat_poly(part, bar, yf, 0.0016, "Sign", 1.0, 0.0)
    size = fit(v.lines, w - 0.06, 0.075)
    for i, line in enumerate(v.lines):
        sign_text(part, line, (0.0, cz - h / 2 + 0.24 - i * (size * 1.55)), size, "Sign", 0.0, 0.95, 0.0012, yf)


def windsock(part, rng, sp, v):
    L, d0, d1 = F.WINDSOCK
    if v.kind == "mastro":
        H = F.WINDSOCK_MAST
        # tubo galvanizado de 3" com base flangeada numa sapata, e o pivô no topo
        lamp_base(part, rng, 0.30, v.sink, 0.15, 0.012, 0.010, [(sx * 0.11, sy * 0.11) for sx in (-1, 1) for sy in (-1, 1)])
        z0 = F.LAMP_PLINTH + 0.012
        zs = zsteps(z0 - 0.01, H - 0.12, 0.25)[::-1]
        shaft(part, rng, [Vector((0.0, 0.0, z)) for z in zs], [0.076] * len(zs), sides=20)
        # mancal do giro: um tubo mais largo no topo, com a tampa
        part.tube((0.0, 0.0, H - 0.15), (0.0, 0.0, H + 0.05), 0.05, "Wire", segments=20, caps=True)
        part.tube((0.0, 0.0, H + 0.05), (0.0, 0.0, H + 0.08), 0.03, "Wire", segments=12, caps=True)
        return [("Sock", (0.0, 0.0, H), 0.0)]
    # manga: armação (garfo do pivô ao anel da boca) e o cone de tecido, que cai `droop` graus
    droop = math.radians(v.droop)
    ring_x = 0.25
    # garfo: dois braços do pivô ao anel, e o anel de aço
    ring = [Vector((ring_x, (d0 / 2) * math.cos(a), (d0 / 2) * math.sin(a))) for a in (2 * math.pi * k / 40 for k in range(41))]
    part.sweep(ring, [0.008] * len(ring), "Wire", sides=8)
    for s in (-1.0, 1.0):
        part.sweep([Vector((0.0, 0.0, 0.0)), Vector((ring_x * 0.6, s * d0 * 0.3, 0.0)), Vector((ring_x, s * d0 / 2, 0.0))],
                   [0.01, 0.009, 0.008], "Wire", sides=8)
    part.tube((0.0, 0.0, -0.04), (0.0, 0.0, 0.04), 0.03, "Wire", segments=12, caps=True)  # bucha do giro
    # o cone: anéis ao longo do eixo, que se curva para baixo com a força do vento (a ponta cai mais)
    n_len, n_rad = 40, 28
    off = Vector([rng.uniform(-500.0, 500.0) for _ in range(3)])
    rows, cols = [], []
    p = Vector((ring_x, 0.0, 0.0))
    for i in range(n_len + 1):
        t = i / n_len
        ang = droop * t ** (1.2 if v.droop < 45 else 0.6)  # vento forte: só a ponta cai; fraco: cai logo
        if i:  # o eixo anda na direção que vai caindo
            p = p + Vector((math.cos(ang), 0.0, -math.sin(ang))) * (L / n_len)
        rad = (d0 / 2 + (d1 / 2 - d0 / 2) * t)
        # tecido murcho: a seção amassa e enruga quanto mais cai
        slack = v.droop / 90.0
        row, col = [], []
        tangent = Vector((math.cos(ang), 0.0, -math.sin(ang)))
        side = Vector((0.0, 1.0, 0.0))
        up = side.cross(tangent).normalized()
        for j in range(n_rad + 1):
            a = 2 * math.pi * j / n_rad
            k = 1.0 - slack * t * (0.55 + 0.35 * math.cos(2 * a)) + 0.03 * noise.noise(Vector((t * 4.0, a, 0.0)) + off) * (1 + 3 * slack)
            k += 0.012 * math.sin(a * 6 + t * 30) * slack  # rugas
            q = p + (side * math.cos(a) + up * math.sin(a)) * rad * max(0.15, k)
            row.append(q)
            band = min(4, int(t * 5))  # cinco faixas: laranja nas pontas (0, 2, 4) e branco nas outras
            col.append((1.0 if band % 2 else 0.0, 0.12 * clamp01(noise.noise(q * 6.0 + off) + 0.2)))
        rows.append(row)
        cols.append(col)
    part.grid(rows, "Cloth", colors=cols)
    # costura da boca e a da ponta (bainhas, um pouco mais grossas)
    for i in (0, n_len):
        hem = rows[i]
        part.sweep(hem, [0.004] * len(hem), "Cloth", sides=4)
    return []


def obstacle_light(part, rng, sp, v):
    """Luz de obstáculo de LED: base de alumínio cinza-escuro com a flange de fixação e a cúpula vermelha.
    O socket Light_01 fica no centro da cúpula."""
    base = [(0.0, 0.0), (0.075, 0.0), (0.075, 0.008), (0.05, 0.012), (0.05, 0.06), (0.056, 0.07), (0.0, 0.07)]
    part.lathe(base, "Paint", 24, panel=0.2)
    dome = [(0.048, 0.07), (0.048, 0.09)] + [(0.048 * math.cos(a), 0.09 + 0.065 * math.sin(a)) for a in
                                             (math.pi / 2 * k / 10 for k in range(1, 11))]
    part.lathe([(0.0, 0.07)] + dome, "Lens", 32, panel=0.0)
    for k in range(4):  # parafusos da flange
        a = math.pi / 4 + k * math.pi / 2
        part.tube((0.064 * math.cos(a), 0.064 * math.sin(a), 0.008), (0.064 * math.cos(a), 0.064 * math.sin(a), 0.014),
                  0.005, "Wire", segments=6, caps=True)
    return [("Light_01", (0.0, 0.0, 0.12), 0.0)]


# --- Contêineres (bioma Comum) -------------------------------------------------------------------

def profile_knots(outer, slope, inner, depth):
    """Uma onda do perfil trapezoidal, em (posição, fundura): face externa, rampa, face interna, rampa."""
    p = outer + 2 * slope + inner
    return p, [(0.0, 0.0), (outer, 0.0), (outer + slope, -depth), (outer + slope + inner, -depth), (p, 0.0)]


def profile_samples(length, knots_def, start=0.0):
    """Os pontos do perfil ao longo de `length`, repetindo a onda: [(u, fundura)], com as quinas exatas."""
    pitch, knots = knots_def
    out = []
    k = 0
    while True:
        base = k * pitch - start
        for u, d in knots[:-1]:
            if 0.0 <= base + u <= length:
                out.append((base + u, d))
        if base + pitch > length:
            break
        k += 1
    if not out or out[0][0] > 0.0:
        out.insert(0, (0.0, profile_depth(0.0, knots_def, start)))
    if out[-1][0] < length:
        out.append((length, profile_depth(length, knots_def, start)))
    return out


def profile_depth(u, knots_def, start=0.0):
    pitch, knots = knots_def
    t = (u + start) % pitch
    for (u0, d0), (u1, d1) in zip(knots, knots[1:]):
        if u0 <= t <= u1:
            return d0 + (d1 - d0) * (t - u0) / max(u1 - u0, 1e-9)
    return 0.0


def container_color(rng):
    """Pintura velha: escorridos de ferrugem do alto e das quinas, a barra de baixo enferrujada e pontos
    de ferrugem (R); a sujeira de baixo e dos escorridos (G)."""
    off = Vector([rng.uniform(-500.0, 500.0) for _ in range(3)])

    def color(p, h_top):
        streak = clamp01((noise.noise(Vector((p.x * 7.0, p.y * 7.0, p.z * 0.35)) + off) - 0.25) * 3.0)
        r = 0.7 * streak * clamp01(0.3 + (p.z / h_top) * 0.9)
        r = max(r, 0.8 * clamp01(1.0 - (p.z - 0.15) / 0.35) * clamp01(noise.noise(p * 3.0 - off) + 0.6))
        r = max(r, clamp01((noise.noise(p * 9.0 + off) - 0.5) * 6.0))  # pontos de ferrugem
        g = 0.25 * clamp01(1.0 - p.z / 0.5) + 0.12 * streak
        return r, g
    return color


def corrugated(part, slot, origin, u_dir, v_dir, n_dir, u_len, v_len, knots_def, color, dv=0.12, start=0.0,
               dents=(), inner=None, h_top=2.6):
    """Chapa corrugada: o perfil corre em u, a chapa se estende em v, e a fundura vai contra n (para dentro).
    `dents` = [(centro, raio, fundura)] amassados. `inner` = espessura: faz também a face de dentro."""
    origin, u_dir, v_dir, n_dir = (Vector(x) for x in (origin, u_dir, v_dir, n_dir))
    us = profile_samples(u_len, knots_def, start)
    vs = zsteps(0.0, v_len, dv)

    def point(u, d, v, extra=0.0):
        p = origin + u_dir * u + v_dir * v + n_dir * (d + extra)
        for c, rad, depth in dents:
            q = (p - Vector(c)).length
            if q < rad:
                p = p - n_dir * depth * (1.0 - (q / rad) ** 2) ** 2
        return p

    flip = u_dir.cross(v_dir).dot(n_dir) < 0
    for side, extra in ((1, 0.0),) + (((-1, -inner),) if inner else ()):
        rows, cols = [], []
        for v in vs:
            row = [point(u, d, v, extra) for u, d in us]
            if flip == (side > 0):
                row = row[::-1]
            rows.append(row)
            cols.append([color(p, h_top) for p in row])
        part.grid(rows, slot, colors=cols, smooth=False)


def paint_text(part, txt, start, right, up, size, surface, normal, slot, r, g):
    """Texto pintado (fonte das placas), com cada traço picado em pedaços de 8 mm e levado para a superfície
    por `surface(p)`: assim ele acompanha a corrugação. Cada pedaço fica deitado na superfície, com a
    normal dela ali (a do lado de `normal`): nas rampas da corrugação, a normal da parede plana deixaria o
    pedaço de pé."""
    start, right, up, normal = Vector(start), Vector(right), Vector(up), Vector(normal)
    wid = size * SIGN_STROKE

    def local_normal(q):
        e = 0.003
        tr = surface(q + right * e) - surface(q - right * e)
        tu = surface(q + up * e) - surface(q - up * e)
        n = tr.cross(tu)
        if n.length < 1e-9:
            return normal
        n.normalize()
        return n if n.dot(normal) > 0 else -n

    for i, ch in enumerate(txt):
        ox = start + right * (i * SIGN_ADVANCE * size)
        for a0, b0, a1, b1 in glyph_strokes(ch):
            a = ox + right * (a0 * size) + up * (b0 * size)
            b = ox + right * (a1 * size) + up * (b1 * size)
            n = max(1, math.ceil((b - a).length / 0.008))
            qs = [a.lerp(b, k / n) for k in range(n + 1)]
            for q0, q1 in zip(qs, qs[1:]):
                nq = local_normal((q0 + q1) / 2)
                stroke(part, surface(q0) + nq * 0.0008, surface(q1) + nq * 0.0008, wid, nq, slot, r, g)
            for q in (qs[0], qs[-1]):
                nq = local_normal(q)
                disc(part, surface(q) + nq * 0.0006, nq, wid / 2, slot, r, g, sides=8)


def door_leaf(part, rng, frame, wl, hl, color, markings=None, hinge_end=False):
    """Uma folha da porta, no sistema `frame` (u na largura; n para fora; z para cima, a partir do pé da
    folha). A dobradiça fica em u = 0, ou em u = wl com `hinge_end`. Quadro de perfis, chapa com 5
    corrugações horizontais, duas barras de travamento com cames, guias e alavanca, e as quatro dobradiças."""
    def hu(a):  # distância medida a partir da dobradiça -> u
        return wl - a if hinge_end else a

    def build():
        t = 0.05  # espessura do quadro
        part.box((wl / 2, -t / 2, 0.075), (wl, t, 0.15), "Paint", panel=0.2)          # travessa de baixo
        part.box((wl / 2, -t / 2, hl - 0.075), (wl, t, 0.15), "Paint", panel=0.2)     # e de cima
        part.box((0.05, -t / 2, hl / 2), (0.10, t, hl), "Paint", panel=0.2)           # montante da dobradiça
        part.box((wl - 0.05, -t / 2, hl / 2), (0.10, t, hl), "Paint", panel=0.2)      # montante do meio
        hp = hl - 0.30
        pitch = hp / 5
        knots = profile_knots(0.072, 0.068, pitch - 0.072 - 2 * 0.068, 0.036)
        corrugated(part, "Paint", (0.10, -0.012, 0.15), (0.0, 0.0, 1.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0),
                   hp, wl - 0.20, knots, color, dv=0.1, inner=0.002, h_top=hl)
        # barras de travamento: tubos galvanizados de 33 mm, com came em cada ponta, três guias e a alavanca
        for k, a in enumerate((wl * 0.30, wl * 0.78)):
            u = hu(a)
            part.tube((u, 0.045, -0.05), (u, 0.045, hl + 0.05), 0.0167, "Wire", segments=12, caps=True)
            for z in (-0.04, hl + 0.04):  # cames
                part.box((hu(a + 0.02), 0.045, z), (0.07, 0.03, 0.05), "Wire", panel=0.5)
            for z in (0.35, hl / 2 + 0.25, hl - 0.35):  # guias
                part.box((u, 0.03, z), (0.07, 0.04, 0.05), "Wire", panel=0.4)
            zh = 1.05 + 0.04 * k
            part.box((hu(a - 0.16), 0.075, zh), (0.32, 0.02, 0.035), "Wire", panel=0.5)  # alavanca, deitada
            part.box((hu(a - 0.30), 0.055, zh), (0.06, 0.03, 0.08), "Wire", panel=0.4)   # trava da alavanca
        # as dobradiças: a tira na folha e o pino
        for z in (0.30, 0.30 + (hl - 0.6) / 3, 0.30 + 2 * (hl - 0.6) / 3, hl - 0.30):
            part.box((hu(0.10), 0.008, z), (0.22, 0.012, 0.06), "Wire", panel=0.4)
            part.tube((hu(-0.015), 0.0, z - 0.04), (hu(-0.015), 0.0, z + 0.04), 0.012, "Wire", segments=10, caps=True)
        if markings:
            markings(hp, pitch, knots)
    part.transformed(frame, build)


def container(part, rng, sp, v):
    L, W, H = F.CONTAINER_L[v.size], F.CONTAINER_W, F.CONTAINER_H
    cfx, cfy, cfz = F.CORNER_FITTING
    color = container_color(rng)

    def col(p, h_top=H):
        return color(p, h_top)
    # cantos ISO 1161, com as aberturas ovais escuras
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            for z in (cfz / 2, H - cfz / 2):
                c = Vector((sx * (L / 2 - cfx / 2), sy * (W / 2 - cfy / 2), z))
                part.box(c, (cfx, cfy, cfz), "Paint", panel=0.6)
                disc(part, c + Vector((0.0, sy * cfy / 2, 0.0)), (0.0, sy, 0.0), 0.032, "Paint", 0.5, 0.95, sides=10)
                disc(part, c + Vector((sx * cfx / 2, 0.0, 0.0)), (sx, 0.0, 0.0), 0.03, "Paint", 0.5, 0.95, sides=10)
                if z > H / 2:
                    disc(part, c + Vector((0.0, 0.0, cfz / 2)), (0.0, 0.0, 1.0), 0.035, "Paint", 0.5, 0.95, sides=10)
            # colunas dos cantos
            part.box((sx * (L / 2 - 0.08), sy * (W / 2 - 0.075), H / 2), (0.15, 0.142, H - 2 * cfz), "Paint", panel=0.4)
    # trilhos: os de baixo em "C" de 158 mm e os de cima de 60 × 60 mm, nos lados; e as travessas das pontas
    for sy in (-1.0, 1.0):
        part.box((0.0, sy * (W / 2 - 0.032), 0.0915), (L - 2 * cfx, 0.048, 0.158), "Paint", panel=0.5)
        part.box((0.0, sy * (W / 2 - 0.038), H - 0.036), (L - 2 * cfx, 0.06, 0.06), "Paint", panel=0.5)
    for sx in (-1.0, 1.0):
        part.box((sx * (L / 2 - 0.04), 0.0, 0.0915), (0.06, W - 2 * cfy, 0.158), "Paint", panel=0.5)
        hh = 0.13 if sx > 0 else 0.10  # o cabeçalho da porta é mais alto
        part.box((sx * (L / 2 - 0.04), 0.0, H - 0.006 - hh / 2), (0.06, W - 2 * cfy, hh), "Paint", panel=0.5)
    # bolsos de empilhadeira (20 pés): duas aberturas escuras em cada trilho de baixo
    if v.size == "20":
        for sy in (-1.0, 1.0):
            for x in (-1.025, 1.025):
                y = sy * (W / 2 - 0.008)
                pts = [(x - 0.18, 0.03), (x + 0.18, 0.03), (x + 0.18, 0.145), (x - 0.18, 0.145)]
                vs = [part.bm.verts.new((px, y + sy * 0.0005, pz)) for px, pz in pts]
                f = colored_face(part, vs, part.slot("Paint"), flat_color(0.6, 0.95))
                if f.normal.y * sy < 0:
                    f.normal_flip()
    # o amassado de cada lateral: dois ou três, na metade de baixo
    dents = {sy: [(Vector((rng.uniform(-L / 2 + 0.5, L / 2 - 0.5), sy * W / 2, rng.uniform(0.5, 1.6))),
                   rng.uniform(0.15, 0.45), rng.uniform(0.008, 0.025)) for _ in range(rng.randint(1, 3))]
             for sy in (-1.0, 1.0)}
    side_knots = profile_knots(0.072, 0.068, 0.070, 0.036)
    x0, x1 = -L / 2 + 0.155, L / 2 - 0.165
    z0, z1 = 0.1705, H - 0.066
    open_ = v.kind == "aberto"
    for sy in (-1.0, 1.0):
        corrugated(part, "Paint", (x0, sy * (W / 2 - 0.010), z0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, sy, 0.0),
                   x1 - x0, z1 - z0, side_knots, col, dv=0.12, dents=dents[sy], inner=0.0016 if open_ else None)
    # frente corrugada (−X)
    front_knots = profile_knots(0.110, 0.018, 0.104, 0.0456)
    y0, y1 = -W / 2 + 0.148, W / 2 - 0.148
    corrugated(part, "Paint", (-L / 2 + 0.010, y0, z0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), (-1.0, 0.0, 0.0),
               y1 - y0, z1 - z0, front_knots, col, dv=0.12, inner=0.002 if open_ else None)
    # teto estampado: ondas de 20 mm ao longo do comprimento
    roof_knots = profile_knots(0.091, 0.0135, 0.091, 0.020)
    corrugated(part, "Paint", (x0 - 0.06, -W / 2 + 0.068, H - 0.012), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0),
               (0.0, 0.0, 1.0), x1 - x0 + 0.12, W - 0.136, roof_knots, col, dv=0.15, inner=0.002 if open_ else None)
    # o piso de compensado (aparece com as portas abertas)
    part.box((0.0, 0.0, 0.184), (L - 0.12, W - 0.08, 0.028), "Wood", panel=0.3)
    # portas: duas folhas, a de +Y (direita de quem olha as portas) por cima da outra
    hl = 2.33
    zl = 0.135
    wl = (W - 2 * 0.10) / 2 - 0.004
    owner, serial, check = v.code
    type_code = "22G1" if v.size == "20" else "42G1"

    def leaf_frame(sy):
        """O sistema da folha (u, n, z), sempre com a base direita: espelhar a folha viraria a face dela.
        Quando a base sairia esquerda, u troca de sentido e a dobradiça vai para a outra ponta."""
        if open_:  # aberta a 270°: encostada na lateral, com a face de fora virada para a parede
            hinge = Vector((L / 2 - 0.02, sy * (W / 2 + 0.075), zl))
            u, n = Vector((-1.0, 0.0, 0.0)), Vector((0.0, -sy, 0.0))
        else:
            hinge = Vector((L / 2 - 0.025, sy * (W / 2 - 0.10), zl))
            u, n = Vector((0.0, -sy, 0.0)), Vector((1.0, 0.0, 0.0))
        z = Vector((0.0, 0.0, 1.0))
        if u.dot(n.cross(z)) < 0:
            u = -u
            return Matrix.Translation(hinge - u * wl) @ Matrix((u, n, z)).transposed().to_4x4(), True
        return Matrix.Translation(hinge) @ Matrix((u, n, z)).transposed().to_4x4(), False

    for sy in (1.0, -1.0):
        frame, hinge_end = leaf_frame(sy)

        def marks(hp, pitch, knots, sy=sy):
            # na folha fechada, quem olha as portas vê o −u à direita: o texto corre para −u
            def surface(p):
                return Vector((p.x, -0.012 + profile_depth(p.z - 0.15, (pitch, knots[1])), p.z))
            nrm = Vector((0.0, 1.0, 0.0))
            right, up = Vector((-1.0, 0.0, 0.0)), Vector((0.0, 0.0, 1.0))
            if sy > 0:  # o código, o dígito e o tipo na folha da direita
                paint_text(part, owner + " " + serial + " " + check, (wl - 0.14, 0.0, hl - 0.40), right, up, 0.075,
                           surface, nrm, "Sign", 0.0, 0.0)
                paint_text(part, type_code, (wl - 0.14, 0.0, hl - 0.55), right, up, 0.075, surface, nrm, "Sign", 0.0, 0.0)
            else:  # os pesos e a placa CSC, de inox, na da esquerda
                for i, line in enumerate(("MAX GROSS 30480 KG", "TARE 2230 KG", "NET 28250 KG")):
                    paint_text(part, line, (wl - 0.14, 0.0, hl - 0.42 - i * 0.075), right, up, 0.045,
                               surface, nrm, "Sign", 0.0, 0.0)
                part.box((wl - 0.35, 0.004, 0.55), (0.20, 0.004, 0.10), "Wire", panel=0.2)
        door_leaf(part, rng, frame, wl, hl, color, markings=marks, hinge_end=hinge_end)
        # as orelhas das dobradiças, soldadas na coluna de trás
        for z in (0.30, 0.30 + (hl - 0.6) / 3, 0.30 + 2 * (hl - 0.6) / 3, hl - 0.30):
            part.box((L / 2 - 0.01, sy * (W / 2 - 0.05), zl + z), (0.05, 0.05, 0.05), "Paint", panel=0.5)
        # batentes das cames, na soleira e no cabeçalho (só com a porta fechada eles seguram algo)
        if not open_:
            for u in (wl * 0.30, wl * 0.78):
                y = sy * (W / 2 - 0.10 - u)
                for z in (zl - 0.04, zl + hl + 0.04):
                    part.box((L / 2 + 0.03, y, z), (0.04, 0.06, 0.05), "Wire", panel=0.5)
    # o código também nas laterais, no alto, perto das portas
    for sy in (-1.0, 1.0):
        if v.kind == "escritorio" and sy < 0:
            continue  # nesse lado ficam a porta e as janelas do escritório
        def side_surface(p, sy=sy):
            return Vector((p.x, sy * (W / 2 - 0.010 + profile_depth(p.x - x0, side_knots)), p.z))
        nrm = Vector((0.0, sy, 0.0))
        size = 0.11
        width = text_width(owner + " " + serial + " " + check, size)
        # quem olha a lateral +Y está em +Y: a direita dele é −X; na lateral −Y, é +X
        right = Vector((-1.0, 0.0, 0.0)) if sy > 0 else Vector((1.0, 0.0, 0.0))
        xs = (L / 2 - 0.45) if sy > 0 else (L / 2 - 0.45 - width)
        paint_text(part, owner + " " + serial + " " + check, (xs, 0.0, H - 0.40), right, (0.0, 0.0, 1.0), size,
                   side_surface, nrm, "Sign", 0.0, 0.0)
        paint_text(part, type_code, (xs if sy > 0 else xs + width - text_width(type_code, size), 0.0, H - 0.58),
                   right, (0.0, 0.0, 1.0), size, side_surface, nrm, "Sign", 0.0, 0.0)
    if v.kind == "escritorio":
        office(part, rng, L, W, H, side_knots, x0)


def office(part, rng, L, W, H, side_knots, x0):
    """O escritório de campanha, na lateral −Y: duas janelas com grade, a porta de pessoal com a escada, o ar-
    condicionado e a placa."""
    y = -(W / 2 - 0.010)  # face externa da corrugação
    yo = y - 0.004

    def frame_rect(xc, zc, w, h, depth=0.06, bar=0.06):
        for (cx, cz, sx_, sz_) in ((xc, zc + h / 2 + bar / 2, w + 2 * bar, bar), (xc, zc - h / 2 - bar / 2, w + 2 * bar, bar),
                                   (xc - w / 2 - bar / 2, zc, bar, h), (xc + w / 2 + bar / 2, zc, bar, h)):
            part.box((cx, yo - depth / 2 + 0.03, cz), (sx_, depth, sz_), "Paint", panel=0.2)

    def quad_y(x0_, x1_, z0_, z1_, yq, slot, r, g):
        vs = [part.bm.verts.new((px, yq, pz)) for px, pz in ((x0_, z0_), (x1_, z0_), (x1_, z1_), (x0_, z1_))]
        f = colored_face(part, vs, part.slot(slot), flat_color(r, g))
        if f.normal.y > 0:
            f.normal_flip()

    for xc in (-1.6, 0.0):  # janelas: vidro escuro, caixilho e grade de barras
        zc, w, h = 1.45, 0.95, 0.85
        frame_rect(xc, zc, w, h)
        quad_y(xc - w / 2, xc + w / 2, zc - h / 2, zc + h / 2, yo + 0.012, "Lens", 0.0, 0.0)
        part.box((xc, yo + 0.012, zc), (0.03, 0.01, h), "Paint", panel=0.2)  # divisão do vidro
        for k in range(7):
            bx = xc - w / 2 + 0.06 + k * (w - 0.12) / 6
            part.tube((bx, yo - 0.05, zc - h / 2 - 0.02), (bx, yo - 0.05, zc + h / 2 + 0.02), 0.008, "Wire", segments=8)
        for zb in (zc - h / 4, zc + h / 4):
            part.box((xc, yo - 0.05, zb), (w + 0.04, 0.012, 0.03), "Wire", panel=0.4)
    # porta de pessoal
    xd, wd, hd, zd = 1.65, 0.85, 2.0, 0.20
    frame_rect(xd, zd + hd / 2, wd, hd, bar=0.07)
    part.box((xd, yo + 0.005, zd + hd / 2), (wd, 0.04, hd), "Paint", panel=0.3)
    for zz in (zd + 0.25, zd + hd - 0.25):
        part.box((xd + wd / 2 + 0.02, yo - 0.03, zz), (0.04, 0.03, 0.12), "Wire", panel=0.4)  # dobradiças
    part.box((xd - wd / 2 + 0.10, yo - 0.03, zd + 1.0), (0.05, 0.03, 0.16), "Wire", panel=0.4)  # espelho
    part.box((xd - wd / 2 + 0.16, yo - 0.06, zd + 1.02), (0.13, 0.02, 0.025), "Wire", panel=0.5)  # maçaneta
    # luminária e placa sobre a porta
    part.box((xd + 0.58, yo - 0.08, zd + hd + 0.20), (0.22, 0.12, 0.08), "Paint", panel=0.6)
    py = yo - 0.004
    pw, ph, pz = 0.80, 0.14, zd + hd + 0.19  # entre a porta e o teto
    quad_y(xd - pw / 2, xd + pw / 2, pz - ph / 2, pz + ph / 2, py, "Sign", 0.0, 0.0)
    size = fit(["CONTROLE DE CAMPANHA"], pw - 0.04, 0.06)
    x_start = xd - text_width("CONTROLE DE CAMPANHA", size) / 2
    # quem olha a lateral −Y está em −Y: a direita dele é +X
    paint_text(part, "CONTROLE DE CAMPANHA", (x_start, py, pz - size / 2), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), size,
               lambda p: Vector((p.x, py, p.z)), (0.0, -1.0, 0.0), "Sign", 0.0, 0.95)
    # escada de dois degraus, de chapa xadrez, com o corrimão
    for k, zt in enumerate((0.20, 0.10)):
        dy = 0.28 * (k + 1)
        part.box((xd, yo - dy + 0.14, zt - 0.015), (wd + 0.2, 0.28, 0.03), "Wire", panel=0.5)
    for sx in (-1.0, 1.0):
        x = xd + sx * (wd / 2 + 0.1)
        part.box((x, yo - 0.30, 0.10), (0.01, 0.60, 0.20), "Wire", panel=0.4)
        part.tube((x, yo - 0.58, 0.0), (x, yo - 0.58, 1.0), 0.02, "Wire", segments=10, caps=True)
        part.tube((x, yo - 0.58, 1.0), (x, yo - 0.02, 1.0 + 0.1), 0.02, "Wire", segments=10, caps=True)
    # ar-condicionado: a condensadora branca no suporte, com a hélice atrás da grade, e os tubos
    xa, za = -0.8, 0.62
    ay = yo - 0.20
    part.box((xa, ay, za), (0.80, 0.30, 0.55), "Sign", panel=0.1)
    for sx in (-0.32, 0.32):
        part.box((xa + sx, yo - 0.18, za - 0.30), (0.04, 0.36, 0.04), "Wire", panel=0.4)
    fc = Vector((xa - 0.08, ay - 0.151, za))
    ring = [fc + Vector((0.19 * math.cos(a), 0.0, 0.19 * math.sin(a))) for a in (2 * math.pi * k / 32 for k in range(33))]
    part.sweep(ring, [0.006] * len(ring), "Wire", sides=6)
    disc(part, fc + Vector((0.0, 0.002, 0.0)), (0.0, -1.0, 0.0), 0.185, "Paint", 0.0, 0.9, sides=24)
    for k in range(9):
        zb = za - 0.17 + k * 0.0425
        half = math.sqrt(max(0.0, 0.19 ** 2 - (zb - za) ** 2))
        part.tube((fc.x - half, fc.y - 0.004, zb), (fc.x + half, fc.y - 0.004, zb), 0.003, "Wire", segments=4)
    for k, dz in enumerate((0.12, 0.05)):
        part.sweep([Vector((xa + 0.40, ay, za + dz)), Vector((xa + 0.48, ay, za + dz)), Vector((xa + 0.48, yo + 0.01, za + dz + 0.05))],
                   [0.008, 0.008, 0.008], "Wire", sides=8)


def pole(part, rng, sp, v):
    if v.kind == "n1":
        pole_n1(part, rng)
    elif v.kind == "u1":
        pole_u1(part, rng)
    elif v.kind == "trafo":
        pole_trafo(part, rng)
    else:
        span(part, rng, v.kind)


def build_plant(sp, v):
    builder = sp.shape.get("builder", "tree")
    if builder == "tree":
        return build_tree(sp, v)
    rng = random.Random(v.seed)
    part = artlib.Part(v.name)
    sockets = {"vine": vine_patch, "tuft": sedge_tuft, "cactus": cactus, "fan_palm": fan_palm, "rock": rock,
               "fence": fence, "pole": pole, "lamp": lamp, "sign": sign, "windsock": windsock,
               "obstacle": obstacle_light, "container": container, "pinnate_palm": pinnate_palm,
               "grass": grass, "garden_tree": GF.garden_tree, "garden_shrub": GF.garden_shrub, "hedge": GF.hedge, "lawn": GF.lawn, "garden_pot": GF.garden_pot}[builder](part, rng, sp, v)
    obj = part.build()
    # luminárias, a luz de obstáculo e o pivô da biruta: o código põe a luz (ou a manga) aqui
    for name, at, yaw in (sockets if builder in ("lamp", "windsock", "obstacle") else []):
        artlib.socket(obj, name, at, yaw=math.radians(yaw))
    return obj


# --- Medidas e revisão ----------------------------------------------------------------------------

def measure(obj, crown_from=0.0):
    """Limites, e a copa: o dobro da distância do eixo ao vértice mais afastado acima de `crown_from`."""
    vs = [v.co for v in obj.data.vertices]
    lo = Vector([min(c[i] for c in vs) for i in range(3)])
    hi = Vector([max(c[i] for c in vs) for i in range(3)])
    crown = 2.0 * max((math.hypot(c.x, c.y) for c in vs if c.z >= crown_from), default=0.0)
    return lo, hi, crown


def check(sp, v, obj):
    """As mesmas regras que a verificação da Unreal confere, para falhar cedo."""
    lo, hi, crown = measure(obj)
    errors = []
    if F.z_min(v) is None:
        if lo.z < F.clearance(v):
            errors.append(f"peça no ar a {lo.z:.2f} m (mínimo {F.clearance(v)})")
    elif abs(lo.z - F.z_min(v)) > 0.01:
        errors.append(f"z mínimo {lo.z:.3f}, esperado {F.z_min(v)}")
    h0, h1 = sp.height_range(v)
    if not h0 <= hi.z <= h1:
        errors.append(f"altura {hi.z:.2f} m fora de {h0}–{h1}")
    if crown > F.crown_max(sp, v):
        errors.append(f"copa com {crown:.1f} m de diâmetro (máximo {F.crown_max(sp, v)})")
    if not (lo.x < 0 < hi.x and lo.y < 0 < hi.y):
        errors.append("pivô fora da planta")
    return errors


def tint(obj, sp, v=None):
    """Só para a revisão, depois da exportação: as cores da espécie (e da variação, se ela tiver) nos
    materiais de pré-visualização. No FBX os slots continuam com os nomes do contrato; na Unreal, as cores
    vêm das instâncias da espécie e da variação."""
    colors = {**sp.colors, **F.variant_colors(v)}
    for i, mat in enumerate(obj.data.materials):
        if mat.name not in colors:
            continue
        live, dry, rough, *metallic = colors[mat.name]
        copy = mat.copy()
        copy.name = f"{mat.name}_{obj.name}"
        for node in copy.node_tree.nodes:
            if node.type == "MIX" and node.blend_type == "MIX":
                node.inputs["A"].default_value = (*live, 1.0)
                node.inputs["B"].default_value = (*dry, 1.0)
            if node.type == "BSDF_PRINCIPLED":
                node.inputs["Roughness"].default_value = rough
                node.inputs["Metallic"].default_value = metallic[0] if metallic else 0.0
        obj.data.materials[i] = copy


GROUND_COLOR = {"Jardim": (0.16, 0.22, 0.10), "Babacual": (0.30, 0.17, 0.09), "MataCiliar": (0.12, 0.10, 0.06), "Comum": (0.34, 0.19, 0.10), "Manguezal": (0.075, 0.062, 0.048), "Restinga": (0.42, 0.36, 0.26)}


RENDER_STATS = []  # (segundos de relógio, segundos de CPU) de cada imagem de revisão


def review(built):
    """built: [(espécie, variação, objeto)]"""
    scene = bpy.context.scene
    objs = [o for _, _, o in built]
    for sp, v, obj in built:
        tint(obj, sp, v)

    mesh = bpy.data.meshes.new("Ground")
    far = 400.0
    mesh.from_pydata([(-far, -far, 0), (far, -far, 0), (far, far, 0), (-far, far, 0)], [], [(0, 1, 2, 3)])
    ground = bpy.data.objects.new("Ground", mesh)
    scene.collection.objects.link(ground)
    gm = bpy.data.materials.new("Ground")
    gm.use_nodes = True
    gbsdf = gm.node_tree.nodes["Principled BSDF"]
    gbsdf.inputs["Roughness"].default_value = 0.95
    ground.data.materials.append(gm)
    person = artlib.Part("Person")
    person.box((0, 0, 0.78), (0.42, 0.24, 1.56), "Concrete")
    person.lathe([(0.0, 1.54), (0.07, 1.56), (0.105, 1.64), (0.09, 1.72), (0.0, 1.77)], "Concrete", 12)
    person = person.build()

    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy = 4.5
    sun.data.angle = math.radians(1.5)
    sun.rotation_euler = (math.radians(40), 0, math.radians(-130))
    scene.collection.objects.link(sun)
    world = bpy.data.worlds.new("World")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.45, 0.60, 0.85, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.9
    scene.world = world

    artlib.review_render(scene, 48)
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = "AgX"
    if "--rascunho" in sys.argv:                # um quarto dos pontos e poucas amostras, para corrigir sem esperar
        scene.render.resolution_percentage, scene.cycles.samples = 100, 16
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    scene.collection.objects.link(cam)
    scene.camera = cam

    def show(placed, biome, person_at=None):
        """Mostra só os objetos de `placed` [(objeto, (x, y), giro em graus)]."""
        for o in objs:
            o.hide_render = True
        for o, (x, y), yaw in placed:
            o.location = (x, y, 0.0)
            o.rotation_euler = (0.0, 0.0, math.radians(yaw))
            o.hide_render = False
        gbsdf.inputs["Base Color"].default_value = (*GROUND_COLOR[biome], 1)
        person.hide_render = person_at is None
        if person_at is not None:
            person.location = (*person_at, 0.0)

    def shoot(name, location, target, lens):
        cam.location = location
        cam.rotation_euler = (Vector(target) - Vector(location)).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = lens
        cam.data.clip_start = 0.1
        cam.data.clip_end = 2000
        scene.render.resolution_x, scene.render.resolution_y = 1600, 1000
        scene.render.filepath = str(image_path(OUT / f"review_flora_{name}.png"))
        t0, c0 = time.perf_counter(), time.process_time()
        bpy.ops.render.render(write_still=True)
        dt, dc = time.perf_counter() - t0, time.process_time() - c0
        RENDER_STATS.append((dt, dc))
        print(f"revisão: {scene.render.filepath}  ({dt:.1f} s, CPU {dc:.0f} s = {dc / max(dt, 1e-6):.1f} núcleos)")

    def lineup(sp, spacing):
        row = [o for s, v, o in built if s is sp and getattr(v, "kind", "tree") == "tree"]
        placed = [(o, ((i - (len(row) - 1) / 2) * spacing, 0.0), 0.0) for i, o in enumerate(row)]
        return row, placed

    by_name = {v.name: o for _, v, o in built}

    if "babacu" in REVIEW:
        row, placed = lineup(F.BABACU_SPECIES, 14.0)
        x0 = placed[0][1][0]
        show(placed, "Babacual", (x0 + 2.5, -1.5))
        shoot("babacu_lineup", (0.0, -62.0, 6.0), (0.0, 0.0, 9.0), 35)
        shoot("babacu_crown", (x0 + 7.0, -9.0, 19.0), (x0, 0.0, 14.0), 30)
        shoot("babacu_rts", (20.0, -55.0, 48.0), (0.0, 0.0, 4.0), 30)
        shoot("babacu_ground", (x0 + 7.0, -10.0, 1.7), (x0, 0.0, 9.5), 20)

    if "manguezal" in REVIEW:
        for sp, spacing, dist, aim in ((F.MANGUE_VERMELHO, 15.0, 48.0, 5.0), (F.SIRIUBA, 15.0, 52.0, 5.5),
                                       (F.MANGUE_BRANCO, 11.0, 38.0, 4.0)):
            row, placed = lineup(sp, spacing)
            show(placed, "Manguezal", (placed[0][1][0] + 4.0, -4.0))
            shoot(f"{sp.folder.lower()}_lineup", (0.0, -dist, 3.0), (0.0, 0.0, aim), 35)
        # raízes-escora do mangue-vermelho, de perto
        show([(by_name["SM_MangueVermelho_Adult_01"], (0.0, 0.0), 0.0)], "Manguezal", (3.2, -1.0))
        shoot("manguevermelho_roots", (6.5, -7.0, 1.6), (0.0, 0.0, 1.4), 24)
        # pneumatóforos da siriúba, com o tufo para espalhar ao lado
        show([(by_name["SM_Siriuba_Adult_01"], (0.0, 0.0), 0.0),
              (by_name["SM_Siriuba_Pneumatophores_01"], (5.5, -5.5), 0.0)], "Manguezal", (3.0, -2.5))
        shoot("siriuba_pneumatophores", (7.5, -9.0, 1.2), (1.5, 0.0, 0.3), 28)
        # um trecho de mangue de cima, como a câmera de RTS
        grove = [("SM_MangueVermelho_Adult_01", (-6, 4), 0), ("SM_MangueVermelho_Adult_02", (4, 9), 70),
                 ("SM_MangueVermelho_Young_01", (-12, -6), 20), ("SM_Siriuba_Adult_01", (12, -2), 140),
                 ("SM_Siriuba_Adult_03", (24, 10), 200), ("SM_Siriuba_Adult_02", (18, -14), 30),
                 ("SM_MangueBranco_Adult_01", (2, -10), 90), ("SM_MangueBranco_Adult_03", (-18, 12), 250),
                 ("SM_MangueBranco_Adult_02", (-4, -18), 300), ("SM_Siriuba_Pneumatophores_01", (8, -20), 0)]
        show([(by_name[n], p, yaw) for n, p, yaw in grove], "Manguezal", (6.0, -16.0))
        shoot("manguezal_rts", (40.0, -70.0, 55.0), (2.0, -2.0, 2.0), 30)

    if "restinga" in REVIEW:
        # campo aberto: tapetes de salsa-da-praia, touceiras de Cyperus e uma moita de murici
        campo = [("SM_SalsaDaPraia_Patch_01", (-2.5, 0.5), 0), ("SM_SalsaDaPraia_Patch_02", (1.0, 3.0), 40),
                 ("SM_SalsaDaPraia_Patch_03", (2.0, -1.5), 100), ("SM_Cyperus_Tuft_01", (-0.5, -1.0), 0),
                 ("SM_Cyperus_Tuft_02", (0.8, 0.6), 0), ("SM_Cyperus_Tuft_03", (-3.5, 3.0), 0),
                 ("SM_Murici_01", (-1.0, 5.5), 0)]
        show([(by_name[n], p, yaw) for n, p, yaw in campo], "Restinga", (3.8, 1.5))
        shoot("restinga_campo", (6.5, -7.5, 1.7), (0.0, 1.0, 0.2), 26)
        shoot("salsadapraia_close", (1.2, -2.2, 0.9), (2.0, -1.2, 0.05), 30)
        # fruticeto: murici, cajueiro e mandacaru lado a lado
        row = ["SM_Murici_01", "SM_Murici_02", "SM_Murici_03", "SM_Cajueiro_02", "SM_Cajueiro_01", "SM_Cajueiro_03",
               "SM_Mandacaru_02", "SM_Mandacaru_01", "SM_Mandacaru_03", "SM_Mandacaru_Young_01"]
        xs = [-24, -21, -18, -12, -3, 8, 16, 20, 24.5, 28]
        show([(by_name[n], (x, 0.0), 0) for n, x in zip(row, xs)], "Restinga", (-15.0, -1.5))
        shoot("restinga_lineup", (2.0, -50.0, 3.0), (2.0, 0.0, 2.5), 35)
        show([(by_name[n], ((i - 1.5) * 4.0, 0.0), 30 * i) for i, n in
              enumerate(["SM_Mandacaru_Young_01", "SM_Mandacaru_02", "SM_Mandacaru_01", "SM_Mandacaru_03"])],
             "Restinga", (-8.0, -1.0))
        shoot("mandacaru_lineup", (0.0, -18.0, 2.2), (0.0, 0.0, 3.0), 35)
        shoot("mandacaru_close", (2.2, -2.6, 1.8), (2.0, 0.0, 1.6), 40)
        # carnaúbas
        carn = ["SM_Carnauba_Young_01", "SM_Carnauba_Adult_03", "SM_Carnauba_Adult_01", "SM_Carnauba_Adult_02"]
        show([(by_name[n], ((i - 1.5) * 7.0, 0.0), 40 * i) for i, n in enumerate(carn)], "Restinga", (-13.0, -1.5))
        shoot("carnauba_lineup", (0.0, -40.0, 4.0), (0.0, 0.0, 6.0), 35)
        shoot("carnauba_crown", (6.0, -5.5, 10.5), (3.5, 0.0, 8.0), 35)
        shoot("carnauba_trunk", (-1.0, -3.2, 1.2), (-3.5, 0.0, 1.4), 35)
        # da praia ao fruticeto fechado, de cima
        names = [n for n in by_name if any(n.startswith(f"SM_{sp.folder}_") for sp in
                 (F.SALSA_DA_PRAIA, F.CYPERUS, F.MURICI, F.CAJUEIRO, F.MANDACARU))]
        grng = random.Random(7)
        placed = []
        for k in range(70):
            y = grng.uniform(-30, 30)
            x = grng.uniform(-30, 30)
            zone = (x + 30) / 60  # 0 = praia, 1 = fruticeto fechado
            pool = ([n for n in names if "SalsaDaPraia" in n or "Cyperus" in n] if zone < 0.35 else
                    [n for n in names if "Murici" in n or "Mandacaru" in n or "Cyperus" in n] if zone < 0.7 else
                    [n for n in names if "Cajueiro" in n or "Murici" in n or "Mandacaru" in n])
            placed.append((grng.choice(pool), (x, y), grng.uniform(0, 360)))
        # cada objeto só pode estar num lugar: duplica os que se repetem
        used, objs_placed = set(), []
        for n, pos, yaw in placed:
            o = by_name[n]
            if n in used:
                o = o.copy()
                bpy.context.scene.collection.objects.link(o)
                objs.append(o)
            used.add(n)
            objs_placed.append((o, pos, yaw))
        show(objs_placed, "Restinga", (0.0, -10.0))
        shoot("restinga_rts", (10.0, -75.0, 55.0), (0.0, 0.0, 0.0), 30)


    if "mataciliar" in REVIEW:
        for sp, spacing, dist, aim in ((F.BURITI, 11.0, 55.0, 8.0), (F.JUCARA, 9.0, 46.0, 7.0)):
            row, placed = lineup(sp, spacing)
            show(placed, "MataCiliar", (placed[0][1][0] + 3.0, -3.0))
            shoot(f"{sp.folder.lower()}_lineup", (0.0, -dist, 3.0), (0.0, 0.0, aim), 35)
        show([(by_name["SM_Buriti_Adult_01"], (0.0, 0.0), 0.0)], "MataCiliar", (2.5, -2.0))
        shoot("buriti_crown", (8.0, -9.0, 17.0), (0.0, 0.0, 14.5), 30)
        show([(by_name["SM_Jucara_Clump_01"], (0.0, 0.0), 0.0)], "MataCiliar", (2.0, -1.5))
        shoot("jucara_base", (3.5, -4.5, 1.5), (0.0, 0.0, 1.0), 28)
        shoot("jucara_crown", (6.0, -7.0, 14.0), (0.0, 0.0, 12.0), 30)
        # uma beira de rio de cima: buritis e touceiras de juçara
        layout = [("SM_Buriti_Adult_01", (-8, 4), 0), ("SM_Buriti_Adult_03", (10, 10), 80),
                  ("SM_Buriti_Adult_02", (14, -8), 160), ("SM_Buriti_Young_01", (-2, -12), 30),
                  ("SM_Jucara_Clump_01", (2, 2), 0), ("SM_Jucara_Clump_02", (-14, -6), 90),
                  ("SM_Jucara_Clump_03", (-18, 12), 200), ("SM_Jucara_Young_01", (6, -16), 0)]
        show([(by_name[n], p, yaw) for n, p, yaw in layout], "MataCiliar", (4.0, -8.0))
        shoot("mataciliar_rts", (30.0, -60.0, 45.0), (0.0, 0.0, 4.0), 30)

    if "capoeira" in REVIEW:
        for sp, spacing, dist, aim in ((F.TUCUM, 9.0, 44.0, 5.0), (F.EMBAUBA, 10.0, 45.0, 6.0),
                                       (F.IPE, 15.0, 60.0, 7.0), (F.ARBUSTO, 5.0, 18.0, 1.5)):
            row, placed = lineup(sp, spacing)
            show(placed, "Babacual", (placed[0][1][0] + 2.5, -2.5))
            shoot(f"{sp.folder.lower()}_lineup", (0.0, -dist, 2.5), (0.0, 0.0, aim), 35)
        show([(by_name["SM_Tucum_Clump_01"], (0.0, 0.0), 0.0)], "Babacual", (2.0, -1.5))
        shoot("tucum_trunk", (2.2, -3.0, 1.6), (0.0, 0.0, 1.8), 35)
        show([(by_name["SM_Embauba_01"], (0.0, 0.0), 0.0)], "Babacual", (2.0, -1.5))
        shoot("embauba_crown", (5.0, -6.0, 11.0), (0.0, 0.0, 9.5), 30)
        # a capoeira de cima: embaúbas, tucuns, arbustos, um ipê florido e babaçus jovens
        layout = [("SM_Embauba_01", (-6, 6), 0), ("SM_Embauba_02", (8, -4), 60), ("SM_Embauba_03", (18, 12), 120),
                  ("SM_Tucum_Clump_01", (0, -10), 0), ("SM_Tucum_Clump_03", (-16, -4), 90),
                  ("SM_Ipe_Flor_01", (14, -16), 0), ("SM_ArbustoCapoeira_01", (4, 4), 0),
                  ("SM_ArbustoCapoeira_02", (-10, 12), 40), ("SM_ArbustoCapoeira_03", (-2, -2), 80),
                  ("SM_Babacu_Mid_01", (-18, 10), 30), ("SM_Babacu_Young_02", (10, 6), 0),
                  ("SM_Embauba_Young_01", (-6, -16), 0)]
        show([(by_name[n], p, yaw) for n, p, yaw in layout if n in by_name], "Babacual", (2.0, -6.0))
        shoot("capoeira_rts", (30.0, -60.0, 45.0), (0.0, 0.0, 3.0), 30)

    if "comum" in REVIEW:
        # arenito: os blocos lado a lado, com a pessoa, e os cascalhos na frente
        row = ["SM_Arenito_Stone_02", "SM_Arenito_Stone_01", "SM_Arenito_Boulder_02", "SM_Arenito_Boulder_01",
               "SM_Arenito_Block_02", "SM_Arenito_Boulder_03", "SM_Arenito_Block_01", "SM_Arenito_Ledge_01"]
        xs = [-11.2, -10.4, -9.0, -6.6, -3.8, -0.8, 3.0, 6.8]
        show([(by_name[n], (x, 0.0), 20.0) for n, x in zip(row, xs)] +
             [(by_name["SM_Arenito_Gravel_01"], (-7.5, -3.0), 0.0), (by_name["SM_Arenito_Gravel_02"], (1.0, -3.2), 0.0)],
             "Comum", (-1.0 + 0.0, -2.0))
        shoot("arenito_lineup", (-2.0, -19.0, 2.6), (-2.0, 0.0, 0.5), 35)
        shoot("arenito_close", (-0.4, -3.4, 1.3), (-0.8, 0.0, 0.7), 40)
        shoot("arenito_bloco", (3.6, -3.4, 1.4), (3.0, 0.0, 0.6), 40)
        shoot("arenito_detalhe", (-6.4, -1.75, 0.75), (-6.5, 0.0, 0.55), 50)
        # dolomito: as lajes, a calçada e as pedras, com o cascalho
        row = [("SM_Dolomito_Stone_02", (-9.5, 0.0)), ("SM_Dolomito_Stone_01", (-8.5, 0.0)),
               ("SM_Dolomito_Stone_03", (-7.2, 0.0)), ("SM_Dolomito_Slab_03", (-5.2, 0.0)),
               ("SM_Dolomito_Slab_01", (-2.2, 0.0)), ("SM_Dolomito_Slab_02", (1.8, 0.0)),
               ("SM_Dolomito_Pavement_01", (7.2, 0.4)), ("SM_Dolomito_Gravel_01", (-7.5, -3.0))]
        show([(by_name[n], p, 15.0) for n, p in row], "Comum", (-3.8, -2.0))
        shoot("dolomito_lineup", (-1.0, -17.0, 3.2), (-1.0, 0.0, 0.2), 35)
        shoot("dolomito_close", (1.8, -3.2, 1.5), (1.8, 0.0, 0.2), 40)
        shoot("dolomito_calcada", (7.2, -4.2, 3.2), (7.2, 0.4, 0.0), 40)
        shoot("dolomito_detalhe", (-7.0, -1.3, 0.9), (-7.2, 0.0, 0.3), 50)
        # um afloramento visto de cima, como a câmera de RTS: arenito e dolomito misturados
        used = set()

        def dup(n):
            o = by_name[n]
            if o in used:
                o = o.copy()
                bpy.context.scene.collection.objects.link(o)
                objs.append(o)
            used.add(o)
            return o
        grng = random.Random(11)
        names = [n for n in by_name if n.startswith(("SM_Arenito_", "SM_Dolomito_"))]
        placed = [(dup(n), (grng.uniform(-14, 14), grng.uniform(-10, 10)), grng.uniform(0, 360))
                  for n in names + [grng.choice(names) for _ in range(14)]]
        show(placed, "Comum", (0.0, -12.0))
        shoot("comum_rts", (8.0, -30.0, 24.0), (0.0, 0.0, 0.0), 30)


    if "cerca" in REVIEW:
        # uma cerca em L: o canto em (−15, 0), uma perna de 30 m em +X e outra de 10 m em +Y
        def dup(n):
            o = by_name[n]
            if o in used:
                o = o.copy()
                bpy.context.scene.collection.objects.link(o)
                objs.append(o)
            used.add(o)
            return o
        used = set()
        layout = [("SM_Cerca_Canto_01", (-15.0, 0.0), 0.0), ("SM_Cerca_Trecho_01", (-10.0, 0.0), 0.0),
                  ("SM_Cerca_Mourao_01", (-5.0, 0.0), 0.0), ("SM_Cerca_Trecho_02", (0.0, 0.0), 0.0),
                  ("SM_Cerca_Esticador_01", (5.0, 0.0), 0.0), ("SM_Cerca_Trecho_01", (10.0, 0.0), 0.0),
                  ("SM_Cerca_Mourao_01", (15.0, 0.0), 0.0), ("SM_Cerca_Trecho_02", (-15.0, 5.0), 90.0),
                  ("SM_Cerca_Mourao_01", (-15.0, 10.0), 0.0)]
        show([(dup(n), p, yaw) for n, p, yaw in layout], "Comum", (2.0, -1.2))
        shoot("cerca_lineup", (0.5, -8.0, 1.5), (0.5, 0.0, 0.9), 24)
        shoot("cerca_close", (0.9, -0.75, 1.25), (0.15, 0.06, 1.05), 50)
        shoot("cerca_esticador", (7.2, -3.4, 1.5), (5.0, 0.0, 0.8), 35)
        shoot("cerca_canto", (-12.0, -3.6, 1.8), (-15.0, 1.0, 0.7), 35)
        shoot("cerca_rts", (6.0, -26.0, 20.0), (-2.0, 2.0, 0.0), 30)

    if "posterede" in REVIEW:
        def dup(n):
            o = by_name[n]
            if o in used:
                o = o.copy()
                bpy.context.scene.collection.objects.link(o)
                objs.append(o)
            used.add(o)
            return o
        # os três postes lado a lado, com a pessoa
        row = ["SM_PosteRede_U1_01", "SM_PosteRede_N1_01", "SM_PosteRede_Trafo_01"]
        show([(by_name[n], (x, 0.0), 0.0) for n, x in zip(row, (-5.0, 0.0, 5.0))], "Comum", (-2.5, -1.5))
        shoot("posterede_lineup", (0.5, -24.0, 4.5), (0.5, 0.0, 4.8), 35)
        # a cruzeta da N1 de perto: isoladores, amarrações, mãos-francesas e o neutro
        shoot("posterede_cruzeta", (-2.3, -1.6, 9.0), (-0.1, -0.25, 9.0), 35)
        # o transformador, as chaves fusíveis e a baixa tensão
        shoot("posterede_trafo", (8.0, -4.0, 7.4), (5.3, -0.1, 7.7), 35)
        # o concreto de perto: gavetas, furos, a marca pintada e o centro de gravidade (face −Y)
        shoot("posterede_base", (0.8, -2.9, 1.9), (0.0, 0.0, 2.1), 30)
        # a identificação gravada (face +Y)
        shoot("posterede_gravacao", (0.35, 0.9, 2.45), (0.0, 0.0, 2.55), 40)
        # uma linha trifásica e uma monofásica, com vãos de 80 m: da estrada e de cima
        used = set()
        line = [("SM_PosteRede_N1_01", (-80.0, 0.0)), ("SM_PosteRede_VaoN1_01", (-40.0, 0.0)),
                ("SM_PosteRede_Trafo_01", (0.0, 0.0)), ("SM_PosteRede_VaoN1_01", (40.0, 0.0)),
                ("SM_PosteRede_N1_01", (80.0, 0.0)),
                ("SM_PosteRede_U1_01", (-80.0, 30.0)), ("SM_PosteRede_VaoU1_01", (-40.0, 30.0)),
                ("SM_PosteRede_U1_01", (0.0, 30.0)), ("SM_PosteRede_VaoU1_01", (40.0, 30.0)),
                ("SM_PosteRede_U1_01", (80.0, 30.0))]
        show([(dup(n), p, 0.0) for n, p in line], "Comum", (-4.0, -6.0))
        shoot("posterede_linha", (-30.0, -14.0, 1.7), (20.0, 4.0, 6.5), 24)
        shoot("posterede_rts", (40.0, -110.0, 80.0), (0.0, 12.0, 0.0), 30)

    if "conteiner" in REVIEW:
        # os quatro: 20 pés fechado, 20 aberto, 40 e o escritório, lado a lado em Y, com as portas em +X
        row = [("SM_Conteiner_20_01", (0.0, -12.0)), ("SM_Conteiner_20_Aberto_01", (0.0, -7.0)),
               ("SM_Conteiner_40_01", (3.0, -2.0)), ("SM_Conteiner_Escritorio_01", (0.0, 4.5))]
        show([(by_name[n], p, 0.0) for n, p in row], "Comum", (4.5, -9.5))
        shoot("conteiner_lineup", (16.0, -20.0, 5.0), (1.0, -3.0, 1.2), 30)
        shoot("conteiner_portas", (6.6, -13.2, 1.7), (3.0, -12.0, 1.3), 40)
        shoot("conteiner_aberto", (7.5, -6.2, 1.8), (0.0, -7.0, 1.1), 35)
        shoot("conteiner_canto", (3.6, -13.9, 2.6), (2.4, -13.2, 2.2), 40)
        show([(by_name["SM_Conteiner_Escritorio_01"], (0.0, 0.0), 0.0)], "Comum", (2.6, -2.2))
        shoot("conteiner_escritorio", (1.0, -8.5, 1.8), (0.0, 0.0, 1.3), 35)

    if "jardim" in REVIEW:
        review_jardim(by_name, objs, show, shoot)
    if "grama" in REVIEW:
        review_grama(by_name, objs, show, shoot)

    if "placas" in REVIEW:
        review_placas(built, by_name, objs, show, shoot)

    if "posteluz" in REVIEW:
        # os quatro lado a lado, com a pessoa
        row = [("SM_PosteLuz_Curvo_01", (-11.0, 0.0), 0.0), ("SM_PosteLuz_CurvoDuplo_01", (-3.0, 0.0), 0.0),
               ("SM_PosteLuz_Projetores_01", (5.0, 0.0), 0.0), ("SM_PosteLuz_Torre_01", (12.0, 0.0), 0.0)]
        show([(by_name[n], p, yaw) for n, p, yaw in row], "Comum", (-8.5, -1.5))
        shoot("posteluz_lineup", (1.0, -46.0, 9.0), (1.0, 0.0, 10.0), 35)
        # a luminária por baixo: a lente e os LEDs
        show([(by_name["SM_PosteLuz_Curvo_01"], (0.0, 0.0), 0.0)], "Comum", (2.0, -1.5))
        shoot("posteluz_luminaria", (3.9, -1.5, 8.2), (2.75, 0.0, 9.15), 40)
        # o braço e a luminária de lado
        shoot("posteluz_braco", (1.6, -5.5, 8.6), (1.6, 0.0, 8.6), 35)
        # o pé: base de concreto, flange, chumbadores com porca dupla e a janela de inspeção
        shoot("posteluz_base", (-1.3, -1.1, 1.0), (0.0, 0.0, 0.45), 35)
        # os projetores do poste de 12 m e a coroa da torre
        show([(by_name["SM_PosteLuz_Projetores_01"], (0.0, 0.0), 0.0)], "Comum", (2.0, -1.5))
        shoot("posteluz_projetores", (3.2, -2.4, 11.2), (0.2, 0.0, 12.1), 35)
        show([(by_name["SM_PosteLuz_Torre_01"], (0.0, 0.0), 0.0)], "Comum", (2.0, -1.5))
        shoot("posteluz_coroa", (4.5, -3.6, 18.2), (0.0, 0.0, 19.9), 35)
        shoot("posteluz_torre_base", (-2.6, -1.8, 1.4), (0.0, 0.0, 0.9), 35)


def review_grama(by_name, objs, show, shoot):
    """Grama: as variações lado a lado, de perto, e um campo espalhado, como o jogo vai fazer."""
    used = set()

    def dup(n):
        o = by_name[n]
        if o in used:
            o = o.copy()  # a malha é compartilhada: o Cycles instancia
            bpy.context.scene.collection.objects.link(o)
            objs.append(o)
        used.add(o)
        return o

    row = [("SM_Grama_Tufo_02", -2.4), ("SM_Grama_Tufo_01", -1.7), ("SM_Grama_Tufo_03", -0.9),
           ("SM_Grama_Seca_01", -0.1), ("SM_Grama_Espiga_01", 0.7), ("SM_Grama_Mancha_01", 1.9),
           ("SM_Grama_Mancha_02", 3.6)]
    show([(dup(n), (x, 0.0), 0.0) for n, x in row], "Comum", (-3.6, 0.6))
    shoot("grama_lineup", (0.4, -5.2, 1.3), (0.4, 0.0, 0.25), 35)
    shoot("grama_close", (-1.2, -1.15, 0.35), (-1.2, 0.0, 0.18), 35)
    shoot("grama_espiga", (0.95, -0.75, 0.75), (0.7, 0.0, 0.62), 40)
    # um campo de 30 × 30 m: manchas cobrindo o chão, touceiras e espigas por cima
    used = set()
    grng = random.Random(5)
    placed = []
    patches = ["SM_Grama_Mancha_01", "SM_Grama_Mancha_02"]
    tufts = ["SM_Grama_Tufo_01", "SM_Grama_Tufo_02", "SM_Grama_Tufo_03", "SM_Grama_Seca_01", "SM_Grama_Espiga_01"]
    for k in range(1700):
        x, y = grng.uniform(-15, 15), grng.uniform(-15, 15)
        if noise.noise(Vector((x * 0.12, y * 0.12, 0.3))) < -0.25:  # clareiras de chão nu
            continue
        placed.append((dup(grng.choice(patches)), (x, y), grng.uniform(0, 360)))
    for k in range(220):
        x, y = grng.uniform(-15, 15), grng.uniform(-15, 15)
        placed.append((dup(grng.choice(tufts)), (x, y), grng.uniform(0, 360)))
    show(placed, "Comum", (1.5, -4.0))
    shoot("grama_campo", (-2.0, -12.0, 1.6), (2.0, 4.0, 0.0), 28)
    shoot("grama_campo_alto", (0.0, -22.0, 9.0), (0.0, 0.0, 0.0), 30)
    shoot("grama_rts", (10.0, -45.0, 35.0), (0.0, 0.0, 0.0), 30)


def review_jardim(by_name, objs, show, shoot):
    """Os closes de cada planta e um jardim montado com cópias delas, como o jogo vai fazer: um passeio, um banco, um poste e o gramado de cópias de 1 m."""
    import props as R  # noqa: PLC0415
    rng = random.Random(77)
    trees = ["SM_Oiti_01", "SM_Oiti_02", "SM_Oiti_03", "SM_IpeJardim_01", "SM_IpeJardim_02", "SM_PalmeiraImperial_01", "SM_PalmeiraImperial_02"]
    show([(by_name[n], ((k - 3) * 7.6, 0.0), 0) for k, n in enumerate(trees)], "Jardim", (-26.6, -4.2))
    only = next((x.split("=", 1)[1].split(",") for x in sys.argv if x.startswith("--closes=")), None)   # --closes=cerca,ipe refaz só estas
    if only:
        every = shoot
        shoot = lambda name, *a: every(name, *a) if name.removeprefix("jardim_") in only else None  # noqa: E731
    shoot("jardim_arvores", (0.0, -46.0, 4.0), (0.0, 0.0, 4.6), 32)
    placed = []

    def put(name, x, y, yaw=0.0, z=0.0, k=1.0):
        o = bpy.data.objects.new(f"Copia_{name}", by_name[name].data)
        o.location, o.rotation_euler, o.scale = (x, y, z), (0, 0, math.radians(yaw)), (k, k, k)
        bpy.context.scene.collection.objects.link(o)
        placed.append(o)
    show([], "Jardim")
    base = artlib.Part("Jardim_Base")
    beds = [(-9.0, -1.2, -9.0, 7.0), (1.2, 10.0, -9.0, 7.0)]
    base.box((0.5, 1.0, -0.044), (24.0, 24.0, 0.10), "Concrete")
    for x0, x1, y0, y1 in beds:
        for a, b, c, d in ((x0 - 0.12, x1 + 0.12, y0 - 0.12, y0), (x0 - 0.12, x1 + 0.12, y1, y1 + 0.12), (x0 - 0.12, x0, y0, y1), (x1, x1 + 0.12, y0, y1)):
            base.box(((a + b) / 2, (c + d) / 2, 0.05), (b - a, d - c, 0.14), "Concrete")
        base.quad([(x0, y0, 0.06), (x1, y0, 0.06), (x1, y1, 0.06), (x0, y1, 0.06)], "Stone", normal=(0, 0, 1), panel=0.9)
        nx, ny = round(x1 - x0), round(y1 - y0)
        for i in range(nx):
            for j in range(ny):
                put(f"SM_Gramado_0{rng.randint(1, 3)}", x0 + (x1 - x0) * (i + 0.5) / nx, y0 + (y1 - y0) * (j + 0.5) / ny, 90 * rng.randint(0, 3), 0.065)
    for k in range(9):                          # as lajes do passeio
        for x in (-0.55, 0.55):
            base.box((x, -8.0 + 1.8 * k, 0.0), (1.04, 1.74, 0.02), "Precast", panel=rng.random())
    for x, y, yaw in ((-1.75, -3.0, 0), (1.75, 1.4, 180)):
        base.transformed(Matrix.Translation((x, y, 0.07)) @ Matrix.Rotation(math.radians(yaw), 4, "Z"), lambda: R.bench(base))
    base.transformed(Matrix.Translation((-1.75, 1.2, 0.06)), lambda: R.lamp_post(base, 4.2))
    base = base.build()
    for name, x, y, yaw, k in (("SM_Oiti_01", -5.4, 3.6, 20, 1.0), ("SM_Oiti_02", -6.6, -4.8, 130, 0.95), ("SM_IpeJardim_01", 5.6, 2.6, 60, 1.0), ("SM_Oiti_03", 7.6, -6.0, 210, 0.85),
                               ("SM_PalmeiraImperial_01", -2.4, 9.8, 0, 1.0), ("SM_PalmeiraImperial_02", 2.6, 9.8, 80, 1.05), ("SM_PalmeiraImperial_01", 7.6, 9.8, 160, 0.92)):
        put(name, x, y, yaw, 0.06 if y < 8 else 0.005, k)
    for k in range(8):
        put(f"SM_Ixora_0{1 + k % 2}", 2.0 + 0.95 * k, -8.2 + 0.15 * (k % 2), 47 * k, 0.06)
    for k in range(7):
        put("SM_CercaViva_01", -8.5 + k, 6.55, 180 * (k % 2), 0.06)
        put("SM_CercaViva_Baixa_01", -8.5 + k, -8.62, 180 * (k % 2), 0.06)
    shoot("jardim_cena", (0.4, -15.5, 2.6), (0.3, 2.0, 2.7), 24)
    shoot("jardim_banco", (3.8, -5.6, 1.5), (-2.6, -1.6, 0.7), 28)
    shoot("jardim_gramado", (2.6, -5.0, 0.75), (4.2, -2.6, 0.05), 35)
    shoot("jardim_beira", (0.75, -4.4, 0.36), (1.35, -3.7, 0.10), 40)
    shoot("jardim_oiti", (-11.6, -2.0, 1.7), (-5.4, 3.6, 4.4), 28)
    shoot("jardim_folhas", (-8.4, 0.2, 3.6), (-6.4, 2.3, 4.2), 50)
    shoot("jardim_tronco", (-3.6, 1.6, 1.2), (-5.4, 3.6, 0.9), 40)
    shoot("jardim_ipe", (0.6, -3.2, 1.7), (5.6, 2.6, 4.0), 30)
    shoot("jardim_flores", (3.4, -0.6, 3.4), (4.6, 1.2, 4.1), 50)
    shoot("jardim_ixora", (3.2, -10.6, 0.9), (4.6, -8.2, 0.5), 38)
    shoot("jardim_cerca", (-4.4, 9.0, 1.25), (-6.0, 6.5, 0.55), 38)
    shoot("jardim_ponta", (-1.2, -10.6, 1.3), (-3.6, -7.6, 0.4), 38)
    vaso = by_name["SM_LirioVaso_01"]
    vaso.hide_render, vaso.location = False, (-1.5, -11.0, 0.0)
    shoot("jardim_vaso", (-0.7, -12.6, 1.0), (-1.5, -11.0, 0.35), 45)
    shoot("jardim_rts", (20.0, -26.0, 24.0), (0.0, 0.0, 1.5), 32)
    for o in [*placed, base]:
        o.hide_render = True


def review_placas(built, by_name, objs, show, shoot):
    """Placas, biruta e luz de obstáculo."""
    used = set()

    def dup(n):
        o = by_name[n]
        if o in used:
            o = o.copy()
            bpy.context.scene.collection.objects.link(o)
            objs.append(o)
        used.add(o)
        return o

    signs = [("SM_Placa_AreaRestrita_01", -5.2), ("SM_Placa_Explosivos_01", -3.6), ("SM_Placa_Inflamavel_01", -2.6),
             ("SM_Placa_Oxigenio_01", -1.6), ("SM_Placa_ProibidoChama_01", -0.6), ("SM_Placa_ZonaExclusao_01", 1.6)]
    placed = [(dup(n), (x, 0.0), 0.0) for n, x in signs]
    # a placa da cerca, num trecho de cerca girado para a frente dela ficar para a câmera (−Y)
    if "SM_Cerca_Trecho_01" in by_name:
        placed += [(dup("SM_Cerca_Trecho_01"), (6.8, 0.0), 180.0)]
    # girada com a cerca: a frente (+Y) vira −Y, e o pivô vai 1,4 cm à frente do fio
    placed += [(dup("SM_Placa_AreaRestritaCerca_01"), (6.8, -(F.FENCE_WIRE_Y + 0.0156)), 180.0)]
    show(placed, "Comum", (-7.0, -1.0))
    shoot("placas_lineup", (0.6, -11.0, 2.0), (0.6, 0.0, 1.7), 35)
    shoot("placas_restrita", (-5.2, -2.6, 2.3), (-5.2, 0.0, 2.25), 40)
    shoot("placas_alerta", (-2.6, -2.9, 2.3), (-2.6, 0.0, 2.2), 40)
    shoot("placas_exclusao", (1.6, -3.4, 2.4), (1.6, 0.0, 2.4), 40)
    shoot("placas_cerca", (7.3, -2.2, 1.45), (6.8, 0.0, 1.2), 40)
    # biruta: três mastros, cada um com uma manga (cheia, a meia e murcha)
    H = F.WINDSOCK_MAST
    placed = []
    for i, n in enumerate(("SM_Biruta_MangaCheia_01", "SM_Biruta_MangaMeia_01", "SM_Biruta_MangaMurcha_01")):
        x = -7.0 + i * 7.0
        placed.append((dup("SM_Biruta_Mastro_01"), (x, 0.0), 0.0))
        o = dup(n)
        placed.append((o, (x, 0.0), 0.0))
    show(placed, "Comum", (-8.5, -1.0))
    for o, _, _ in placed:
        if "Manga" in o.name:
            o.location.z = H  # o pivô da manga vai no socket "Sock", no topo do mastro
    shoot("biruta_lineup", (0.5, -16.0, 4.0), (0.5, 0.0, 4.6), 40)
    shoot("biruta_close", (-4.5, -3.2, 6.2), (-5.0, 0.0, 5.9), 40)
    # luz de obstáculo
    show([(dup("SM_LuzObstaculo_01"), (0.0, 0.0), 0.0)], "Comum", None)
    shoot("luzobstaculo", (0.28, -0.32, 0.22), (0.0, 0.0, 0.09), 50)


REVIEW = ("babacu", "mataciliar", "capoeira", "manguezal", "restinga", "comum", "cerca", "posterede", "posteluz", "placas", "conteiner",
          "grama", "jardim")


def export_unreal(obj, mirror):
    """Exporta o FBX. Com `mirror`, espelha o Y só durante a exportação (malha, normais e sockets): a
    Unreal espelha o Y do FBX ao importar, e uma peça com texto ou com direção (os postes) chegaria
    espelhada. A vegetação é simétrica e dispensa. As imagens de revisão mostram a peça como o jogo."""
    if not mirror:
        return export(obj)

    def flip():
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bmesh.ops.scale(bm, vec=(1.0, -1.0, 1.0), verts=bm.verts)
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
        bm.normal_update()
        bm.to_mesh(obj.data)
        bm.free()
        for c in obj.children:
            c.location.y = -c.location.y
            c.rotation_euler.z = -c.rotation_euler.z
    flip()
    try:
        return export(obj)
    finally:
        flip()


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    artlib.reset_scene()
    OUT.mkdir(parents=True, exist_ok=True)
    only = next((a.split("=", 1)[1] for a in args if a.startswith("--only=")), None)
    built, errors = [], []
    for sp in F.SPECIES:
        if only and sp.folder != only and sp.biome != only:
            continue
        for v in sp.variants:
            obj = build_babacu(v) if sp is F.BABACU_SPECIES else build_plant(sp, v)
            built.append((sp, v, obj))
            lo, hi, crown = measure(obj)
            print(f"{obj.name:30s} tri={artlib.triangle_count(obj):7d}  slots={[m.name for m in obj.data.materials]}"
                  f"  altura={hi.z:5.2f} m  copa={crown:4.1f} m  z mínimo={lo.z:.3f}")
            errors += [f"{v.name}: {e}" for e in check(sp, v, obj)]
            if "--no-export" not in args:
                print("  ->", export_unreal(obj, sp.shape.get("mirror_export", False)))
            # os nomes de objeto são únicos na cena: libera "SOCKET_Light_01" etc. para a próxima variação,
            # senão ela ganha "SOCKET_Light_01.001", que a Unreal não reconhece como o socket Light_01
            for c in obj.children:
                c.name = f"{obj.name}:{c.name}"
    keep = next((a.split("=", 1)[1] for a in args if a.startswith("--guardar=")), None)
    if keep:                                    # as malhas com as cores, para o jardim.py mostrar nos prédios
        for sp, v, obj in built:
            tint(obj, sp, v)
            obj.data.name = v.name
        bpy.data.libraries.write(keep, {obj.data for _, _, obj in built}, fake_user=True)
    if "--review" in args:
        global REVIEW
        if only:
            REVIEW = tuple(r for r in REVIEW if r == "babacu" and only in ("Babacu", "Babacual")
                           or r == "capoeira" and only == "Babacual" or r == only.lower()
                           or r in ("cerca", "posterede", "posteluz", "placas", "conteiner", "grama") and only == "Comum")
        shots = next((x.split("=", 1)[1] for x in args if x.startswith("--shots=")), None)
        if shots:  # só estes grupos de imagens, por exemplo --shots=comum
            REVIEW = tuple(r for r in REVIEW if r in shots.split(","))
        print("revisão: início", time.strftime("%H:%M:%S"))
        review(built)  # mesmo com erro: a imagem ajuda a achar a causa
        print("revisão: fim", time.strftime("%H:%M:%S"))
        if RENDER_STATS:
            wall, cpu = sum(t for t, _ in RENDER_STATS), sum(c for _, c in RENDER_STATS)
            print(f"revisão: {len(RENDER_STATS)} imagens em {wall:.0f} s ({wall / len(RENDER_STATS):.1f} s cada), "
                  f"CPU {cpu:.0f} s = {cpu / max(wall, 1e-6):.1f} núcleos em média")
    for e in errors:
        print("ERRO", e)
    if errors:
        sys.exit(1)


if __name__ == "__main__":
    main()
