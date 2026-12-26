"""Os jardins das construções. As plantas não entram na malha do prédio: cada uma é um modelo à parte (bioma Jardim do flora_params.py), repetido em cópias,
porque um gramado de verdade tem milhares de folhas por metro quadrado. Aqui, os geradores só anotam onde cada planta fica, em `part.plants`; a exportação grava
Data/Gardens/<prédio>.txt, que o jogo lê, e a revisão põe as cópias no lugar.

Na malha do prédio ficam o meio-fio e um fundo verde liso sob a grama, que é o que se vê de muito longe, sem as cópias.
"""

import json
import math
import subprocess
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

import flora_params as F
import kestrel9_params as K

ROOT = Path(__file__).resolve().parents[2]
GARDENS = ROOT / "Data" / "Gardens"
CACHE = ROOT / "Intermediate" / "Art" / "jardim.blend"          # as plantas prontas, para a revisão dos prédios

# altura e diâmetro da copa de cada árvore, em m: as medidas que o build_flora.py escreve
OITIS = (("SM_Oiti_01", 7.87, 7.0), ("SM_Oiti_02", 6.24, 5.3), ("SM_Oiti_03", 9.28, 8.3))
IPES = (("SM_IpeJardim_01", 6.30, 5.5), ("SM_IpeJardim_02", 5.17, 4.5))
PALMS = (("SM_PalmeiraImperial_01", 12.89, 7.5), ("SM_PalmeiraImperial_02", 9.93, 6.9))
IXORAS = (("SM_Ixora_01", 0.94, 1.10), ("SM_Ixora_02", 0.71, 1.00))
POTS = (("SM_LirioVaso_01", 0.82, 1.2),)
TILE, EDGE = 1.0, 0.25          # os quadrados de grama: o de 1 m no meio e o de 25 cm nas beiras e nas curvas


def plant(part, name, x, y, z, yaw=0.0, scale=(1.0, 1.0, 1.0)):
    m = Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(yaw), 4, "Z") @ Matrix.Diagonal((*scale, 1.0))
    part.plants.append((name, m, 1, 1))


def _fitted(part, kinds, x, y, z, h, width, rng):
    """A variação que menos precisa mudar de tamanho para caber em `h` de altura e `width` de copa."""
    fit = [(min(h / hh, width / ww), name) for name, hh, ww in kinds]
    best = min(abs(math.log(s)) for s, _ in fit)
    s, name = rng.choice([f for f in fit if abs(math.log(f[0])) < best + 0.12])
    plant(part, name, x, y, z, rng.uniform(0, 360), (s, s, s))


def tree(part, rng, h=6.0, crown=2.4, count=0):
    """Uma árvore na origem: quase sempre um oiti, e às vezes um ipê em flor. `crown` é o raio da copa."""
    kinds = IPES if rng.random() < 0.18 else OITIS
    _fitted(part, kinds, 0.0, 0.0, 0.0, h, crown * 2.3, rng)


def palm(part, rng, h=11.0):
    _fitted(part, PALMS, 0.0, 0.0, 0.0, h, 99.0, rng)


def shrub(part, x, y, z, r, rng, count=0):
    """Um arbusto florido de raio `r`, num canteiro. Um maciço maior é um grupo de arbustos, para a folha não crescer junto."""
    if r > 0.75:
        for k in range(7):
            a, d = math.tau * k / 6 + rng.uniform(-0.15, 0.15), (r * 0.62 if k < 6 else 0.0)
            shrub(part, x + d * math.cos(a), y + d * math.sin(a), z, r * rng.uniform(0.42, 0.50), rng)
        return
    _fitted(part, IXORAS, x, y, z, 99.0, 2.0 * r, rng)


def potted(part, x, y, z, r, rng):
    """A planta de vaso, para os interiores: `z` é a terra do vaso."""
    _fitted(part, POTS, x, y, z, 99.0, 2.0 * r, rng)


def soil(part, x, y, hx, hy, z, seg=5):
    """A terra na boca de um vaso ou de uma jardineira, em `z`."""
    r = min(hx, hy) * 0.3
    pts = []
    for k, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        for j in range(seg + 1):
            a = math.pi / 2 * (k + j / seg)
            pts.append((x + sx * (hx - r) + r * math.cos(a), y + sy * (hy - r) + r * math.sin(a), z + 0.006))
    part.quad(pts, "Bark", normal=(0, 0, 1))


def _covered(p, blocks):
    for name, m, n, k in blocks:
        side = EDGE if "Beira" in name else TILE
        q = m.inverted() @ p
        if -0.3 <= q.x <= n * side + 0.3 and -0.3 <= q.y <= k * side + 0.3 and abs(q.z) < 0.4:
            return True
    return False


def pits(part, ground=(0.10, 0.30)):
    """Abre um canteiro de terra, com meio-fio, em volta de cada planta que nasce direto do piso, fora da grama."""
    blocks = [p for p in part.plants if p[0].startswith("SM_Gramado")]
    for name, m, *_ in [p for p in part.plants if not p[0].startswith("SM_Gramado")]:
        p = m.translation
        if not ground[0] < p.z < ground[1] or _covered(p, blocks):
            continue
        x, y, z = p
        if name.startswith("SM_CercaViva"):
            q, s = m.to_3x3() @ Vector((0.5, 0, 0)), m.to_3x3() @ Vector((0, 0.42, 0))
            part.quad([tuple(p + a * q + b * s + Vector((0, 0, 0.03))) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], "Bark", normal=(0, 0, 1))
            for b in (-1, 1):
                part.beam(tuple(p - q + b * s + Vector((0, 0, 0.03))), tuple(p + q + b * s + Vector((0, 0, 0.03))), 0.10, "Concrete", height=0.16)
            continue
        r = 0.55 * m.to_scale().x if name.startswith(("SM_Ixora", "SM_Lirio")) else 0.85
        part.lathe([(r, z + 0.03), (0.0, z + 0.05)], "Bark", 40, offset=(x, y))
        for a, b in (((r + 0.12, z - 0.05), (r + 0.12, z + 0.10)), ((r + 0.12, z + 0.10), (r, z + 0.10)), ((r, z + 0.10), (r, z - 0.05))):
            part.lathe([a, b], "Concrete", 40, offset=(x, y))


def hedge(part, x0, x1, y0, y1, z, h, rng):
    """Cerca-viva aparada: módulos de um metro, ao longo do lado maior."""
    along_x = (x1 - x0) >= (y1 - y0)
    length, width = (x1 - x0, y1 - y0) if along_x else (y1 - y0, x1 - x0)
    name, w0, h0 = ("SM_CercaViva_01", 0.60, 0.90) if h > 0.65 else ("SM_CercaViva_Baixa_01", 0.45, 0.45)
    n = max(1, round(length))
    for k in range(n):
        s = (k + 0.5) * length / n
        x, y = (x0 + s, (y0 + y1) / 2) if along_x else ((x0 + x1) / 2, y0 + s)
        plant(part, name, x, y, z, (0.0 if along_x else 90.0) + rng.choice((0.0, 180.0)), (length / n, width / w0, h / h0))


def _blocks(free, nx, ny):
    """Junta as casas livres em retângulos: [(i, j, largura, altura)]."""
    out, used = [], [[False] * ny for _ in range(nx)]
    for j in range(ny):
        for i in range(nx):
            if used[i][j] or not free[i][j]:
                continue
            w = 1
            while i + w < nx and free[i + w][j] and not used[i + w][j]:
                w += 1
            t = 1
            while j + t < ny and all(free[k][j + t] and not used[k][j + t] for k in range(i, i + w)):
                t += 1
            for a in range(i, i + w):
                for b in range(j, j + t):
                    used[a][b] = True
            out.append((i, j, w, t))
    return out


def _outline(hole, x0, y0, nx, ny, cx, cy):
    """O contorno dos vazios do canteiro, liso, pelos quadrados marchantes: [[(x, y), ...]]."""
    inside = [[bool(hole(x0 + i * cx, y0 + j * cy)) for j in range(ny + 1)] for i in range(nx + 1)]

    def cut(a, b):                              # onde a beira cruza a aresta entre dois nós
        p, q = (a, b) if inside[a[0]][a[1]] else (b, a)
        lo, hi = 0.0, 1.0
        at = lambda t: (x0 + (p[0] + (q[0] - p[0]) * t) * cx, y0 + (p[1] + (q[1] - p[1]) * t) * cy)  # noqa: E731
        for _ in range(9):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if hole(*at(mid)) else (lo, mid)
        return at((lo + hi) / 2)

    links, where = {}, {}
    for i in range(nx):
        for j in range(ny):
            ring = ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))
            hit = []
            for k in range(4):
                a, b = ring[k], ring[(k + 1) % 4]
                if inside[a[0]][a[1]] != inside[b[0]][b[1]]:
                    key = (min(a, b), max(a, b))
                    if key not in where:
                        where[key] = cut(*key)
                    hit.append(key)
            for a, b in zip(hit[::2], hit[1::2]):
                links.setdefault(a, []).append(b)
                links.setdefault(b, []).append(a)
    chains, seen = [], set()
    for start in sorted(links, key=lambda n: len(links[n])):            # primeiro as linhas abertas, pelas pontas
        if start in seen:
            continue
        chain, node = [start], start
        seen.add(start)
        while True:
            nxt = next((n for n in links[node] if n not in seen), None)
            if nxt is None:
                break
            seen.add(nxt)
            chain.append(nxt)
            node = nxt
        if len(chain) > 2 and start in links[node]:
            chain.append(start)
        pts = [Vector(where[n]) for n in chain]
        keep = pts[:1]                          # tira os pontos no meio de um trecho reto
        for p, q in zip(pts[1:], pts[2:]):
            if (p - keep[-1]).length > 0.02 and abs((p - keep[-1]).normalized().cross((q - p).normalized() if (q - p).length > 1e-6 else Vector((0, 0)))) > 0.01:
                keep.append(p)
        if len(pts) > 1 and (pts[-1] - keep[0]).length + len(keep) > 0.3:
            chains.append(keep + pts[-1:])
    return chains


def _kerb(part, pts, z0, z1, half=0.13):
    """O meio-fio por dentro do canteiro, ao longo de um contorno."""
    closed = len(pts) > 3 and (pts[0] - pts[-1]).length < 1e-6
    n, rows = len(pts), []
    for k, p in enumerate(pts):
        a = pts[k - 1] if k else (pts[-2] if closed else None)
        b = pts[k + 1] if k < n - 1 else (pts[1] if closed else None)
        ds = [d.normalized() for d in ((p - a) if a else None, (b - p) if b else None) if d is not None and d.length > 1e-6]
        if not ds:
            return
        d = sum(ds, Vector((0, 0)))
        d = d.normalized() if d.length > 1e-3 else ds[0]
        o = Vector((-d.y, d.x)) * (half / max(0.6, d.dot(ds[0])))
        rows.append([(*(p + o), z0), (*(p + o), z1), (*(p - o), z1), (*(p - o), z0)])
    for u, v in zip(rows, rows[1:]):
        side = Vector(u[1]) - Vector(u[2])
        for k, normal in ((0, side), (1, Vector((0, 0, 1))), (2, -side)):
            part.quad([u[k], v[k], v[k + 1], u[k + 1]], "Concrete", normal=tuple(normal))
    if not closed:
        for row, d in ((rows[0], pts[0] - pts[1]), (rows[-1], pts[-1] - pts[-2])):
            part.quad(row, "Concrete", normal=(d.x, d.y, 0))


def lawn(part, x0, x1, y0, y1, z, rng, density=0.0, curb=True, hole=None, base=True):
    """Canteiro de grama com meio-fio. `hole(x, y)` diz onde não há grama (um caminho, um lago). Com `base=False`, o fundo verde já existe, e fica em `z` + 8 cm."""
    if curb:
        for (ax, ay), (bx, by), (ix, iy) in (((x0, y0), (x1, y0), (0, 1)), ((x0, y1), (x1, y1), (0, -1)), ((x0, y0), (x0, y1), (1, 0)), ((x1, y0), (x1, y1), (-1, 0))):
            length = max(bx - ax, by - ay)      # aberto onde um caminho sai do jardim
            n = max(1, round(length / 0.05))
            at = lambda t: (ax + (bx - ax) * t, ay + (by - ay) * t)  # noqa: E731
            shut = [not (hole and hole(at((k + 0.5) / n)[0] + ix * 0.12, at((k + 0.5) / n)[1] + iy * 0.12)) for k in range(n)]
            k = 0
            while k < n:
                e = k
                while e < n and shut[e] == shut[k]:
                    e += 1
                if shut[k]:
                    (px, py), (qx, qy) = at(k / n), at(e / n)
                    part.box(((px + qx) / 2, (py + qy) / 2, z + 0.045), (qx - px + 0.16 * abs(iy), qy - py + 0.16 * abs(ix), 0.19), "Concrete")
                k = e
        x0, x1, y0, y1 = x0 + 0.08, x1 - 0.08, y0 + 0.08, y1 - 0.08
    per = round(TILE / EDGE)
    nx, ny = max(1, round((x1 - x0) / EDGE)), max(1, round((y1 - y0) / EDGE))
    cx, cy, top = (x1 - x0) / nx, (y1 - y0) / ny, z + 0.08
    free = [[not (hole and hole(x0 + (i + 0.5) * cx, y0 + (j + 0.5) * cy)) for j in range(ny)] for i in range(nx)]
    for i, j, w, t in _blocks(free, nx, ny) if base else ():             # o fundo verde
        a, b, c, d = x0 + i * cx, x0 + (i + w) * cx, y0 + j * cy, y0 + (j + t) * cy
        part.quad([(a, c, top), (b, c, top), (b, d, top), (a, d, top)], "Leaf", normal=(0, 0, 1), panel=0.06)
    if curb and hole:
        for pts in _outline(hole, x0, y0, nx, ny, cx, cy):
            _kerb(part, pts, z - 0.05, z + 0.139)
        near = lambda x, y: any(hole(x + a, y + b) for a, b in ((0.1, 0), (-0.1, 0), (0, 0.1), (0, -0.1)))  # noqa: E731 — a grama não nasce no meio-fio
        free = [[free[i][j] and not near(x0 + (i + 0.5) * cx, y0 + (j + 0.5) * cy) for j in range(ny)] for i in range(nx)]
    mx, my = nx // per, ny // per
    whole = [[all(free[i * per + a][j * per + b] for a in range(per) for b in range(per)) for j in range(my)] for i in range(mx)]
    rest = [[free[i][j] and not (i // per < mx and j // per < my and whole[i // per][j // per]) for j in range(ny)] for i in range(nx)]
    for name, grid, n, m, k in (("SM_Gramado", whole, mx, my, per), ("SM_Gramado_Beira", rest, nx, ny, 1)):
        for i, j, w, t in _blocks(grid, n, m):
            corner = Matrix.Translation((x0 + i * k * cx, y0 + j * k * cy, top)) @ Matrix.Diagonal((cx / EDGE, cy / EDGE, 1.0, 1.0))
            part.plants.append((name, corner, w, t))


def lawn_arc(part, cx, cy, r0, r1, z, a0=0.0, a1=math.tau):
    """Grama numa faixa em arco ou num telhado redondo, com os quadrados girados para acompanhar a curva. A superfície verde já existe, em `z`."""
    rings = max(1, round((r1 - r0) / TILE))
    dr = (r1 - r0) / rings
    for k in range(rings):
        inner, outer = r0 + k * dr, r0 + (k + 1) * dr
        n = max(6, math.ceil((a1 - a0) * outer / min(TILE, outer * 0.22)))
        step = (a1 - a0) / n
        for j in range(n):
            m = Matrix.Translation((cx, cy, z)) @ Matrix.Rotation(a0 + (j + 0.5) * step, 4, "Z") @ Matrix.Translation((inner, -outer * step / 2, 0))
            part.plants.append(("SM_Gramado", m @ Matrix.Diagonal((dr, outer * step, 1.0, 1.0)), 1, 1))


# --- O arquivo de posições -------------------------------------------------------------------------------------------------------

HEADER = """# As plantas do jardim de {name}, na origem do prédio. Gerado por Tools/Art/jardim.py: não edite à mão.
#   planta <modelo> <x> <y> <z> <giro> <escala x> <escala y> <escala z>
#   grama  <modelo> <x> <y> <z> <giro> <escala x> <escala y> <colunas> <linhas>
# Medidas em metros e graus, nos eixos da Unreal (X, Y, giro como o yaw). Os modelos estão em /Game/Environment/Jardim.
# Em `grama`, (x, y) é o canto do bloco. SM_Gramado são quadrados de 1 m, e o jogo escolhe para cada um uma das variações _01, _02 e _03;
# SM_Gramado_Beira são quadrados de 0,25 m (_01). O modelo tem a origem no centro do quadrado.
"""


def _row(entry):
    name, m, n, k = entry
    p, q, s = m.decompose()
    e = q.to_euler()
    if abs(e.x) + abs(e.y) > 1e-3 or min(s) <= 0:
        raise ValueError(f"{name} inclinada ou espelhada em {tuple(round(c, 1) for c in p)}: as plantas só giram em volta do eixo vertical")
    return [name, *(round(c, 3) + 0.0 for c in p), round(math.degrees(e.z) % 360, 1), *(round(c, 3) for c in s), n, k]


def attach(mesh, plants):
    """Guarda as plantas na malha pronta."""
    if plants:
        mesh["plants"] = json.dumps([_row(p) for p in plants])


def write(obj):
    """Grava as posições das plantas do prédio, junto com o FBX."""
    if "plants" not in obj.data:
        return None
    rows = json.loads(obj.data["plants"])
    lines = [HEADER.format(name=obj.name)]
    num = lambda v: f"{v:g}"  # noqa: E731
    for name, x, y, z, yaw, sx, sy, sz, n, k in sorted(rows):
        if name.startswith("SM_Gramado"):
            lines.append(" ".join(["grama", name, *map(num, (x, y, z, yaw, sx, sy)), str(n), str(k)]) + "\n")
        else:
            lines.append(" ".join(["planta", name, *map(num, (x, y, z, yaw, sx, sy, sz))]) + "\n")
    GARDENS.mkdir(parents=True, exist_ok=True)
    path = GARDENS / f"{obj.name}.txt"
    path.write_text("".join(lines), encoding="utf-8")
    return path


def summary(mesh):
    """Quantas plantas e quantos metros quadrados de grama, para o log."""
    rows = json.loads(mesh.get("plants", "[]"))
    grass = sum(r[5] * r[6] * r[8] * r[9] * (EDGE ** 2 if "Beira" in r[0] else 1.0) for r in rows if r[0].startswith("SM_Gramado"))
    trees = sum(r[0].startswith(("SM_Oiti", "SM_Ipe", "SM_Palmeira")) for r in rows)
    return f"{trees} árvores, {sum(not r[0].startswith('SM_Gramado') for r in rows) - trees} arbustos, vasos e cercas, {grass:.0f} m² de grama"


# --- A revisão -------------------------------------------------------------------------------------------------------------------

_LOADED, _PLACED = {}, {}


def _library():
    """As malhas das plantas, já com as cores. Refaz o arquivo se um gerador delas mudou."""
    if _LOADED:
        return _LOADED
    sources = [Path(__file__).with_name(n) for n in ("garden_flora.py", "flora_params.py", "build_flora.py")]
    if not CACHE.exists() or CACHE.stat().st_mtime < max(s.stat().st_mtime for s in sources):
        print("jardim: gerando as plantas")
        subprocess.run([bpy.app.binary_path, "-b", "--factory-startup", "-P", str(sources[2]), "--", "--only=Jardim", "--no-export", f"--guardar={CACHE}"],
                       check=True, stdout=subprocess.DEVNULL)
    names = [v.name for sp in F.SPECIES if sp.biome == "Jardim" for v in sp.variants]
    with bpy.data.libraries.load(str(CACHE)) as (_, into):
        into.meshes = list(names)
    _LOADED.update(zip(names, into.meshes))
    return _LOADED


def show(scene):
    """Põe as cópias em todos os prédios visíveis e esconde as dos outros. A review_scene chama antes de cada imagem."""
    flip = Matrix.Diagonal((1, -1, 1, 1)) if K.FBX_MIRROR_Y else Matrix()
    for o in list(scene.objects):
        if o.type != "MESH" or "plants" not in o.data:
            continue
        if o.name not in _PLACED and not o.hide_render:
            meshes, coll = _library(), bpy.data.collections.new("Jardim_" + o.name)
            for name, x, y, z, yaw, sx, sy, sz, n, k in json.loads(o.data["plants"]):
                base = Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(yaw), 4, "Z") @ Matrix.Diagonal((sx, sy, sz, 1.0))
                lawn_ = name.startswith("SM_Gramado")
                side = EDGE if "Beira" in name else TILE
                for i in range(n):
                    for j in range(k):
                        m = base
                        mesh = name
                        if lawn_:
                            h = (i * 7919 + j * 104729 + int(abs(x * 31 + y * 17))) * 2654435761 % 2 ** 32 >> 16
                            m = base @ Matrix.Translation(((i + 0.5) * side, (j + 0.5) * side, 0)) @ Matrix.Rotation(math.pi / 2 * (h % 4), 4, "Z")
                            mesh = name + ("_01" if "Beira" in name else f"_0{h // 4 % 3 + 1}")
                        c = bpy.data.objects.new("Planta", meshes[mesh])
                        c.matrix_world = o.matrix_world @ flip @ m @ flip
                        coll.objects.link(c)
            scene.collection.children.link(coll)
            _PLACED[o.name] = coll
        if o.name in _PLACED:
            _PLACED[o.name].hide_render = o.hide_render
