"""As plantas de jardim: árvores de copa fechada, a cerca-viva aparada e o gramado cortado. Quem chama é o build_flora.py; as medidas estão em
flora_params.py, no bioma Jardim.

O cenário tem árvores de mato, ralas e altas. Num jardim, a árvore é adubada e podada, e a copa é cheia. Aqui, a copa cresce por colonização do espaço: um
envelope com a forma da espécie é semeado de pontos de luz, e cada galho avança para os que estão mais perto dele, até consumi-los. Os galhos se dividem onde
há espaço, nunca se cruzam à toa, e não há duas árvores iguais. A espessura de cada um vem de quantas pontas ele sustenta.

Cada planta é um modelo só, repetido em cópias pelos jardins: um gramado de verdade tem milhares de folhas por metro quadrado, e não cabe no modelo do prédio.
"""

import math

import numpy as np
from mathutils import Matrix, Vector, noise

UP = Vector((0.0, 0.0, 1.0))
SINK = 0.12             # o jardim é plano, e muitas plantas ficam em vaso ou terraço: a base desce pouco


def smooth(a, b, x):
    t = min(max((x - a) / (b - a), 0.0), 1.0)
    return t * t * (3 - 2 * t)


def jitter(rng, k):
    return Vector((rng.gauss(0, k), rng.gauss(0, k), rng.gauss(0, k)))


BLADE = {4: ((0.0, 0.10), (0.22, 0.72), (0.50, 1.0), (0.80, 0.62), (1.0, 0.05)), 3: ((0.0, 0.10), (0.30, 0.90), (0.68, 0.84), (1.0, 0.06)), 2: ((0.0, 0.20), (0.50, 1.0), (1.0, 0.12)),
         1: ((0.0, 0.28), (1.0, 1.0))}             # 1: uma pétala, larga na ponta
BLADE["petala"] = ((0.0, 0.22), (0.55, 0.95), (0.86, 0.92), (1.0, 0.45))     # larga na ponta e arredondada
BLADE["larga"] = tuple((t / 8, max(0.05, math.sin(math.pi * (t / 8) ** 0.72) ** 0.8)) for t in range(9))      # a folha grande, lisa e pontuda
BLADE["miuda"] = ((0.0, 0.12), (0.30, 0.90), (0.72, 0.86), (1.0, 0.18))      # a folha oval do buxinho


def blade(part, p, d, up, ln, w, tone, shade, slot="Leaf", segments=4, curl=0.18, fold=0.30):
    """Uma folha: a lâmina elíptica, dobrada na nervura e caída na ponta. `tone` puxa para a cor seca, `shade` escurece."""
    side = d.cross(up)
    side = side.normalized() if side.length > 1e-3 else d.orthogonal().normalized()
    n = side.cross(d).normalized()
    rows = []
    for f, hw in BLADE[segments]:
        c = p + d * (ln * f) - n * (curl * ln * f * f)
        o = side * (w * hw / 2)
        k = n * (w * hw * fold / 2)
        rows.append([c - o + k, c - k * 0.2, c + o + k])
    part.grid(rows, slot, [[(tone, shade)] * 3] * len(rows))


class Crown:
    """O envelope da copa: um elipsoide irregular, achatado embaixo."""

    def __init__(self, rng, s, height):
        self.z0, self.z1 = height * s["clear"], height
        self.rx = height * s["spread"] / 2
        self.zc = self.z0 + (self.z1 - self.z0) * s.get("waist", 0.42)
        self.seed = Vector((rng.uniform(0, 50), rng.uniform(0, 50), rng.uniform(0, 50)))
        self.lumps = s.get("lumps", 0.16)

    def depth(self, p):
        """0 no miolo, 1 na casca."""
        dz = p.z - self.zc
        h = (self.z1 - self.zc) if dz > 0 else (self.zc - self.z0)
        q = Vector((p.x / self.rx, p.y / self.rx, dz / h))
        r = q.length
        if r < 1e-4:
            return 0.0
        k = 1.0 + self.lumps * noise.noise(q / r * 1.7 + self.seed)
        return r / k

    def points(self, rng, n):
        out = []
        while len(out) < n:
            p = Vector((rng.uniform(-1.15, 1.15) * self.rx, rng.uniform(-1.15, 1.15) * self.rx, rng.uniform(self.z0, self.z1 * 1.08)))
            r = self.depth(p)
            if r < 1.0 and rng.random() < 0.25 + 0.75 * r * r:
                out.append(p)
        return out


def grow(rng, s, v, crown):
    """Os galhos, por colonização do espaço. Devolve (posições, pai de cada nó)."""
    step = s.get("step", 0.030) * v.height
    lean = Vector((rng.uniform(-0.06, 0.06), rng.uniform(-0.06, 0.06), 0))
    pos, parent = [Vector((0, 0, -SINK)), Vector((0, 0, 0))], [-1, 0]
    top = crown.z0 + (crown.zc - crown.z0) * 0.25
    while pos[-1].z < top:                      # o tronco, com uma curva leve
        t = pos[-1].z / top
        d = (UP + lean * (1 + t) + jitter(rng, 0.045)).normalized()
        parent.append(len(pos) - 1)
        pos.append(pos[-1] + d * step)
    light = np.array([tuple(p) for p in crown.points(rng, s["light"])])
    P = np.array([tuple(p) for p in pos])
    near, kill = step * 9.0, step * 1.9
    owner = np.zeros(len(light), int)
    dist = np.full(len(light), 1e9)

    def update(start):
        for i in range(start, len(P)):
            d = np.linalg.norm(light - P[i], axis=1)
            m = d < dist
            dist[m], owner[m] = d[m], i
    update(1)
    for _ in range(160):
        if not len(light):
            break
        reach = dist < near if (dist < near).any() else dist < dist.min() * 1.1
        new, seen = [], set()
        for i in np.unique(owner[reach]):
            m = reach & (owner == i)
            d = light[m] - P[i]
            d = Vector((d / np.linalg.norm(d, axis=1)[:, None]).sum(axis=0))
            back = (Vector(P[i]) - Vector(P[parent[i]])).normalized()
            d = (d.normalized() + back * 0.35 + UP * s.get("rise", 0.05) + jitter(rng, 0.10)).normalized()
            q = Vector(P[i]) + d * step
            key = tuple(round(c / (step * 0.3)) for c in q)
            if key not in seen and np.linalg.norm(P - np.array(q), axis=1).min() > step * 0.45:
                seen.add(key)
                new.append((q, int(i)))
        if not new:
            break
        n0 = len(P)
        parent += [i for _, i in new]
        P = np.vstack([P, [tuple(q) for q, _ in new]])
        update(n0)
        keep = dist > kill
        light, dist, owner = light[keep], dist[keep], owner[keep]
    return [Vector(p) for p in P], parent


def limbs(pos, parent):
    """Junta os nós em galhos contínuos, sempre pelo filho que sustenta mais pontas. Devolve ([lista de nós], pontas de cada nó)."""
    kids = [[] for _ in pos]
    for i, p in enumerate(parent):
        if p >= 0:
            kids[p].append(i)
    tips = [0] * len(pos)
    for i in range(len(pos) - 1, -1, -1):       # um filho vem sempre depois do pai
        tips[i] = sum(tips[k] for k in kids[i]) or 1
    chains, todo = [], [[0]]
    while todo:
        c = todo.pop()
        while kids[c[-1]]:
            order = sorted(kids[c[-1]], key=lambda k: -tips[k])
            todo += [[c[-1], k] for k in order[1:]]
            c.append(order[0])
        chains.append(c)
    return chains, tips


def garden_tree(part, rng, sp, v):
    s = sp.shape
    crown = Crown(rng, s, v.height * s.get("trim", 0.965))
    pos, parent = grow(rng, s, v, crown)
    chains, tips = limbs(pos, parent)
    k = v.trunk_diameter / 2 / tips[0] ** 0.46
    rad = [max(k * t ** 0.46, 0.0035 * v.height / 7.0) for t in tips]
    for c in chains:
        pts = [pos[i] for i in c]
        r = [rad[i] for i in c]
        if len(c) > 1 and c[0] != 0:
            r[0] = min(rad[c[0]], rad[c[1]] * 1.25)      # o galho nasce de dentro do pai, já na própria espessura
        r[-1] *= 0.45                           # a ponta afina, em vez de acabar num toco
        if c[0] == 0:
            for j, i in enumerate(c):                    # o pé alarga até as raízes
                r[j] *= 1.0 + 0.55 * math.exp(-max(pos[i].z, 0.0) / (0.045 * v.height))
        if len(pts) > 2:
            smooth_pts = [pts[0]]
            for a, b, d in zip(pts, pts[1:], pts[2:]):
                smooth_pts.append(a * 0.22 + b * 0.56 + d * 0.22)
            pts = [pts[0]] + ([pts[1]] if c[0] == 0 else []) + smooth_pts[2 if c[0] == 0 else 1:] + [pts[-1]]
        big = r[0]
        if big > 0.055:
            bark(part, rng, pts, r)
            continue
        part.sweep(pts, r, "Bark", sides=10 if big > 0.03 else 6 if big > 0.012 else 4, panel=[rng.uniform(0.0, 0.35) for _ in pts])
    centre = Vector((0, 0, crown.zc))
    for i, p in enumerate(pos):
        if i < 2 or tips[i] > s.get("bear", 2) or p.z < crown.z0 * 0.9:
            continue
        back = (p - pos[parent[i]]).normalized()
        out = (p - centre).normalized()
        for _ in range(s["twigs"]):
            d = (back * 0.55 + out * 0.55 + jitter(rng, 0.42)).normalized()
            twig(part, rng, s, v, crown, p, d)
    return []


def bark(part, rng, pts, radii):
    """O tronco e os galhos grossos: a casca com fissuras compridas, escuras no fundo, e as saliências das raízes no pé."""
    fine, rad = [pts[0]], [radii[0]]
    for (a, ra), (b, rb) in zip(zip(pts, radii), zip(pts[1:], radii[1:])):
        n = max(1, round((b - a).length / 0.07))
        for k in range(1, n + 1):
            fine.append(a.lerp(b, k / n))
            rad.append(ra + (rb - ra) * k / n)
    off = Vector((rng.uniform(0, 60), rng.uniform(0, 60), rng.uniform(0, 60)))
    last = len(fine) - 1

    def ring(i, a):
        z, big = fine[i].z, rad[i]
        c, s_ = math.cos(a), math.sin(a)
        crack = abs(noise.noise(Vector((c * big * 26, s_ * big * 26, i * 0.07 * 2.6)) + off))
        groove = 1 - smooth(0.0, 0.16, crack)
        wide = noise.noise(Vector((c * 1.6, s_ * 1.6, i * 0.05)) + off)
        root = 0.30 * math.exp(-max(z, 0.0) / 0.28) * max(math.sin(5 * a + off.x), 0.0) if z < 1.2 and i < 40 else 0.0
        flat = 0.0 if i == 0 else 1.0           # o anel enterrado fica redondo e plano
        k = 1.0 + flat * (0.045 * wide - min(0.10, 0.006 / big) * groove + root)
        return k, 0.25 + 0.35 * wide, (0.10 + 0.55 * groove) if 0 < i < last else 0.1, 0.0
    part.sweep(fine, rad, "Bark", sides=30 if radii[0] > 0.10 else 18, ring=ring)


def twig(part, rng, s, v, crown, p, d):
    size = v.height / 7.0                       # a árvore maior tem ramos mais longos e com mais folhas, do mesmo tamanho
    L = s["twig"] * rng.uniform(0.7, 1.25) * size ** 0.8
    tip = p + d * L + UP * (0.10 * L)
    if s.get("bloom") or getattr(v, "flowering", False):
        part.sweep([p, tip], [0.004, 0.002], "Bark", sides=3, panel=0.2)
        cluster(part, rng, s, crown, tip, d)
        return
    part.sweep([p, p.lerp(tip, 0.5) + UP * 0.01, tip], [0.004, 0.003, 0.0015], "Bark", sides=3, panel=0.25)
    n = round(s["leaves"] * size ** 1.5)
    a0 = rng.uniform(0, math.tau)
    ref = d.orthogonal().normalized()
    young = rng.random() < 0.10                 # brotos novos, mais claros
    for k in range(n):
        t = (k + 0.6) / n
        q = p.lerp(tip, t)
        a = a0 + 2.39996 * k
        side = Matrix.Rotation(a, 3, d) @ ref
        e = (side * 0.80 + d * (0.30 + 0.45 * t) + UP * 0.05 + jitter(rng, 0.12)).normalized()
        ln = s["leaf"][0] * rng.uniform(0.78, 1.18)
        depth = crown.depth(q)
        shade = 0.62 * (1 - smooth(0.45, 1.0, depth)) + 0.16 * smooth(crown.zc, crown.z0, q.z) + rng.uniform(0, 0.07)
        tone = rng.uniform(0.75, 1.0) if rng.random() < 0.006 else rng.uniform(0.0, 0.07) + (0.13 if young else 0.0)
        blade(part, q, e, UP, ln, s["leaf"][1] * ln / s["leaf"][0], tone, min(shade, 0.8), segments=3 if depth > 0.72 else 2, curl=s.get("curl", 0.2))


def cluster(part, rng, s, crown, c, d):
    """Um cacho de flores: as corolas viradas para fora, com as pétalas onduladas."""
    n = s.get("flowers", 9)
    depth = crown.depth(c)
    base = 0.40 * (1 - smooth(0.5, 1.0, depth))
    for k in range(n):
        z = 1 - 1.55 * (k + 0.5) / n
        a = 2.39996 * k + rng.uniform(-0.3, 0.3)
        r = math.sqrt(max(1 - z * z, 0))
        o = Vector((r * math.cos(a), r * math.sin(a), z)).normalized()
        o = (d.to_track_quat("Z", "Y").to_matrix() @ o).normalized()
        q = c + o * rng.uniform(0.035, 0.055)
        ref = o.orthogonal().normalized()
        turn = rng.uniform(0, math.tau)
        for j in range(5):
            e = (Matrix.Rotation(turn + math.tau * j / 5, 3, o) @ ref * 0.85 + o * 0.55 + jitter(rng, 0.08)).normalized()
            blade(part, q, e, o, rng.uniform(0.030, 0.042), rng.uniform(0.028, 0.036), rng.uniform(0.0, 0.30), base + rng.uniform(0.0, 0.12), segments="petala", curl=rng.uniform(-0.1, 0.5), fold=rng.uniform(-0.35, 0.1))


def garden_shrub(part, rng, sp, v):
    """O arbusto podado em bola, com os caules saindo do chão e as umbelas de flores por cima."""
    s = sp.shape
    crown = Crown(rng, {"clear": 0.0, "spread": s["spread"], "waist": 0.45, "lumps": 0.22}, v.height * 0.95)
    for k in range(v.stems):
        a = 2.39996 * k
        r = crown.rx * 0.62 * math.sqrt((k + 0.5) / v.stems)
        end = Vector((r * math.cos(a), r * math.sin(a), v.height * rng.uniform(0.45, 0.75)))
        foot = Vector((0.05 * math.cos(a), 0.05 * math.sin(a), 0))
        part.sweep([foot - UP * SINK, foot, foot.lerp(end, 0.5) - UP * 0.04, end], [0.012, 0.011, 0.008, 0.004], "Bark", sides=5, panel=0.3)
    bloom = 0
    for k in range(s["twigs"]):
        z = 1 - 1.72 * (k + 0.5) / s["twigs"]
        a = 2.39996 * k
        r = math.sqrt(max(1 - z * z, 0))
        o = Vector((r * math.cos(a), r * math.sin(a), z))
        reach = rng.uniform(0.62, 1.0)
        up = (crown.z1 - crown.zc) if z > 0 else (crown.zc - 0.04)
        p = Vector((o.x * crown.rx, o.y * crown.rx, o.z * up)) * (reach * (1 + 0.20 * noise.noise(o * 1.9 + crown.seed))) + UP * crown.zc
        d = (o + UP * 0.35 + jitter(rng, 0.25)).normalized()
        start = p - d * s["twig"]
        start.z = max(start.z, 0.02)
        part.sweep([start, p], [0.003, 0.0015], "Bark", sides=3, panel=0.3)
        ref = d.orthogonal().normalized()
        for j in range(s["leaves"]):
            t = (j + 0.5) / s["leaves"]
            q = start.lerp(p, t)
            e = (Matrix.Rotation(1.5708 * (j // 2) + math.pi * (j % 2), 3, d) @ ref * 0.85 + d * 0.45 + jitter(rng, 0.10)).normalized()
            ln = s["leaf"][0] * rng.uniform(0.75, 1.15)
            q.z = max(q.z, 0.015)
            shade = 0.55 * (1 - smooth(0.55, 1.0, reach * (0.6 + 0.4 * t))) + 0.28 * smooth(0.55, 0.0, q.z / v.height) + rng.uniform(0, 0.06)
            blade(part, q, e, UP, ln, s["leaf"][1] * ln / s["leaf"][0], rng.uniform(0.0, 0.10), min(shade, 0.8))
        if s.get("umbels") and reach > 0.86 and z > -0.15 and bloom < s["umbels"] and rng.random() < 0.55:
            bloom += 1
            for j in range(26):                 # a umbela: uma cúpula de flores miúdas de quatro pétalas
                zz = 1 - 0.85 * (j + 0.5) / 26
                aa = 2.39996 * j
                rr = math.sqrt(1 - zz * zz)
                oo = (d.to_track_quat("Z", "Y").to_matrix() @ Vector((rr * math.cos(aa), rr * math.sin(aa), zz))).normalized()
                c = p + d * 0.012 + oo * 0.036
                rf = oo.orthogonal().normalized()
                tw = rng.uniform(0, 1.5)
                for m in range(4):
                    e = (Matrix.Rotation(tw + 1.5708 * m, 3, oo) @ rf + oo * 0.25).normalized()
                    blade(part, c, e, oo, 0.0125, 0.0085, rng.uniform(0.0, 0.5), rng.uniform(0.0, 0.15), slot="Fruit", segments=2, curl=0.1, fold=0.1)
    return []


def hedge(part, rng, sp, v):
    """Um metro de cerca-viva aparada, ao longo de X: os caules no meio e a casca de folhas miúdas, com a marca da tesoura. As pontas também têm folhas, e
    os módulos se emendam sem costura."""
    s = sp.shape
    lx, ly, h = 1.0, v.width, v.height
    for k in range(7):
        x = -0.42 + 0.14 * k
        y = rng.uniform(-0.05, 0.05)
        part.sweep([(x, y, -v.sink), (x, y, 0.0), (x + rng.uniform(-0.04, 0.04), y * 2, h * 0.6)], [0.011, 0.010, 0.005], "Bark", sides=5, panel=0.3)
        for j in range(5):
            e = Vector((x + rng.uniform(-0.12, 0.12), rng.choice((-1, 1)) * ly * rng.uniform(0.25, 0.42), h * rng.uniform(0.3, 0.9)))
            part.sweep([(x, y, h * 0.08 * (j + 1)), e], [0.004, 0.002], "Bark", sides=3, panel=0.3)
    q = 0.125                                   # o miolo escuro: a sombra de dentro, que não deixa ver o outro lado
    part.box((0, 0, (h - q) / 2 + 0.02), (lx - 0.14, ly - 2 * q, h - q - 0.04), "Bark", panel=0.10)
    part.bm.faces.ensure_lookup_table()
    for f in part.bm.faces[-6:]:
        for loop in f.loops:
            loop[part.color] = (0.10, 0.74, 0.0, 1.0)
    faces = [((0, 1), lx * h), ((0, -1), lx * h), ((1, 0), ly * h * 0.45), ((-1, 0), ly * h * 0.45), (None, lx * ly)]
    total = sum(a for _, a in faces)
    for n_, area in faces:
        for _ in range(int(v.leaves * area / total)):
            inside = rng.random() ** 1.6 * 0.11             # quanto a folha está para dentro da casca
            u, w = rng.uniform(-0.5, 0.5), rng.random()
            if n_ is None:
                n, p = Vector((0, 0, 1)), Vector((u * lx, rng.uniform(-0.5, 0.5) * ly, h - inside))
            elif n_[1]:
                n, p = Vector((0, n_[1], 0)), Vector((u * lx, n_[1] * (ly / 2 - inside), 0.03 + w * (h - 0.03)))
            else:
                n, p = Vector((n_[0], 0, 0)), Vector((n_[0] * (lx / 2 - inside - 0.004), u * ly, 0.03 + w * (h - 0.03)))
            wave = 0.012 * noise.noise(Vector((p.x * 5, p.y * 5, p.z * 5)) + Vector((v.seed % 97, 0, 0)))
            p += n * wave
            d = (n * 0.55 + UP * 0.25 + jitter(rng, 0.55)).normalized()
            ln = s["leaf"][0] * rng.uniform(0.7, 1.2)
            shade = 0.48 * smooth(0.0, 0.10, inside) + 0.12 * smooth(0.25, 0.0, p.z) + rng.uniform(0, 0.08)
            p = p - d * (ln * 0.75)
            p.z = max(p.z, 0.01)
            blade(part, p, d, UP, ln, s["leaf"][1], rng.uniform(0.0, 0.10) + (0.14 if rng.random() < 0.12 else 0.0), min(shade, 0.85), segments="miuda", curl=0.1)
    return []


def lawn(part, rng, sp, v):
    """Um quadrado de gramado cortado, de lado a lado: as cópias se encostam em qualquer múltiplo de 90°, sem emenda, e a beira cai sobre o meio-fio."""
    from build_flora import grass_blade  # noqa: PLC0415 — ele importa este arquivo
    size, n = v.size, 5                         # a palha no pé da grama: escura e manchada, para não aparecer o chão do prédio
    at = lambda i, j: Vector(((i / n - 0.5) * size, (j / n - 0.5) * size, 0.004))  # noqa: E731
    part.grid([[at(i, j) for j in range(n + 1)] for i in range(n + 1)], "Leaf",
              [[(0.32, 0.58)] * (n + 1)] * (n + 1))
    part.bm.faces.ensure_lookup_table()
    for f in part.bm.faces:
        f.normal_update()
        if f.normal.z < 0:
            f.normal_flip()
    side = math.ceil(math.sqrt(v.blades))
    off = Vector((v.seed % 89, v.seed % 53, 0.0))
    for i in range(side):
        for j in range(side):
            x, y = ((i + rng.random()) / side - 0.5) * size, ((j + rng.random()) / side - 0.5) * size
            clump = 0.5 + 0.5 * noise.noise(Vector((x * 7, y * 7, 0)) + off)        # tufos mais altos e mais ralos, sem sair do metro
            length = v.height * (0.72 + 0.42 * clump) * rng.uniform(0.80, 1.12)
            dry = rng.random() < v.dry * (1.6 - clump)
            grass_blade(part, rng, Vector((x, y, 0.0)), rng.uniform(0, 360), rng.uniform(38, 84), rng.uniform(20, 70), length, rng.uniform(*v.width), dry, v.sink, n=2)
    return []


def garden_pot(part, rng, sp, v):
    """O lírio-da-paz, a planta de vaso dos interiores: as folhas largas em pecíolos longos, que se abrem em fonte, e as flores brancas por cima."""
    s = sp.shape
    for k in range(s["leaves"]):
        f = (k + 0.5) / s["leaves"]                                     # 0 no miolo, em pé; 1 por fora, deitada
        a = 2.39996 * k + rng.uniform(-0.25, 0.25)
        out = Vector((math.cos(a), math.sin(a), 0))
        reach, top = v.height * (0.08 + 0.30 * f) * rng.uniform(0.85, 1.1), v.height * (0.74 - 0.52 * f) * rng.uniform(0.88, 1.08)
        foot = out * (0.02 + 0.05 * f)
        tip = foot + out * reach + UP * top
        arc = [foot + out * reach * (t / 6) ** 1.9 + UP * top * (1 - (1 - t / 6) ** 1.35) for t in range(7)]
        part.sweep([foot - UP * v.sink, *arc], [0.0045] * 3 + [0.004, 0.0035, 0.003, 0.0028, 0.0025], "Leaf", sides=5, panel=0.12)
        d = (out * (0.55 + 0.35 * f) + UP * (0.75 - 0.65 * f) + jitter(rng, 0.10)).normalized()
        ln = s["leaf"][0] * rng.uniform(0.78, 1.10)
        blade(part, tip, d, UP, ln, s["leaf"][1] * ln / s["leaf"][0], rng.uniform(0.0, 0.12), 0.30 * (1 - f) + rng.uniform(0, 0.08), segments="larga", curl=rng.uniform(0.30, 0.55), fold=0.22)
    for k in range(s["flowers"]):
        a = 2.39996 * k + 0.8
        out = Vector((math.cos(a), math.sin(a), 0))
        tip = out * v.height * rng.uniform(0.10, 0.26) + UP * v.height * rng.uniform(0.88, 1.0)
        part.sweep([out * 0.02 - UP * v.sink, out * 0.02, out * 0.05 + UP * tip.z * 0.6, tip], [0.004, 0.004, 0.0035, 0.003], "Leaf", sides=5, panel=0.05)
        d = (UP + out * 0.35).normalized()
        blade(part, tip, d, -out, 0.13, 0.075, rng.uniform(0.0, 0.15), 0.0, slot="Fruit", segments="larga", curl=-0.25, fold=-0.55)       # a espata
        part.sweep([tip + out * 0.012, tip + out * 0.016 + d * 0.03, tip + out * 0.02 + d * 0.062], [0.007, 0.008, 0.004], "Fruit", sides=8, panel=0.9)
    return []
