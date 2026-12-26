"""Procura canos, cabos e tubos que atravessam outra parte pelo meio, em todas as peças de um prédio.

    blender -b --factory-startup -P Tools/Art/atravessa.py -- teststand [nível]

`encaixe.crossings` lista todo par de partes que se cruza, e são centenas. Aqui, um raio corre pelo eixo de cada `tube` e `sweep` de mais de 1,2 m, sem os
30 cm de cada ponta, que podem entrar no que o cano liga, e aponta as partes grandes (mais de 60 cm) que ele fura. Quem modela lê a lista: uma luva na
parede, uma válvula ou um estrado aparecem e estão certos. A saída vai para Intermediate/Art/varredura/atravessa_<nome>.txt."""

import importlib
import sys
from pathlib import Path

ART = Path(__file__).resolve().parent
sys.path.insert(0, str(ART))
from mathutils import Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

import artlib  # noqa: E402
import encaixe  # noqa: E402

LONG, TIP, BIG = 1.2, 0.30, 0.60
RUNS = []


def record(kind):
    build = getattr(artlib.Part, kind)

    def wrapped(self, *a, **k):
        n = len(self.bm.verts)
        out = build(self, *a, **k)
        self.bm.verts.ensure_lookup_table()
        verts = [self.bm.verts[i] for i in range(n, len(self.bm.verts))]
        if kind == "tube":
            radius, slot, sides = a[2], a[3], 0
        else:
            radius, slot, sides = max(a[1]), a[2], a[3] if len(a) > 3 else k.get("sides", 6)
        if verts and radius < 0.6:
            RUNS.append((self, verts, radius, slot, sides, len(a[0]) if sides else 2))
        return out
    setattr(artlib.Part, kind, wrapped)


def axis(verts, radius, sides, count):
    """O eixo do tubo já na posição final: o centro de cada anel."""
    if sides:
        return [sum((v.co for v in verts[k * sides:(k + 1) * sides]), Vector()) / sides for k in range(count) if len(verts) >= (k + 1) * sides]
    far = max(verts, key=lambda v: (v.co - verts[0].co).length)
    near = max(verts, key=lambda v: (v.co - far.co).length)
    ends = [[v for v in verts if (v.co - e.co).length <= 2.05 * radius] for e in (near, far)]
    return [sum((v.co for v in e), Vector()) / len(e) for e in ends]


def look(f, part):
    bm = part.bm
    bm.verts.index_update()
    bm.faces.index_update()
    bm.faces.ensure_lookup_table()
    owner, size = {}, []
    for k, g in enumerate(encaixe.islands(bm)):
        pts = [v.co for i in g for v in bm.faces[i].verts]
        size.append((Vector(max(p[i] for p in pts) for i in range(3)) - Vector(min(p[i] for p in pts) for i in range(3))).length)
        owner.update((i, k) for i in g)
    tree, found = BVHTree.FromBMesh(bm), {}
    for who, verts, radius, slot, sides, count in RUNS:
        if who is not part or not verts[0].is_valid:
            continue
        line = axis(verts, radius, sides, count)
        total = sum((a - b).length for a, b in zip(line, line[1:]))
        mine = {owner[q.index] for v in verts for q in v.link_faces}
        if total < LONG:
            continue
        s = 0.0
        for a, b in zip(line, line[1:]):
            step = (b - a).length
            if step < 1e-6:
                continue
            d, o, left = (b - a) / step, a, step
            while left > 1e-4:
                hit, _, i, _ = tree.ray_cast(o, d, left)
                if hit is None:
                    break
                at = s + (hit - a).length
                if owner[i] not in mine and size[owner[i]] > BIG and TIP < at < total - TIP:
                    key = (slot, round(200 * radius, 1), part.slots[bm.faces[i].material_index], round(size[owner[i]], 1))
                    found.setdefault(key, []).append(hit)
                o = hit + d * 1e-3
                left = step - (o - a).length
            s += step
    for (slot, d, other, big), cs in sorted(found.items(), key=lambda q: -q[0][1]):
        f.write(f"{part.name};{slot} de {d} cm;fura {other} de {big} m;{len(cs)}x;" + " ".join(f"({c.x:.2f}, {c.y:.2f}, {c.z:.2f})" for c in cs[:4]) + "\n")


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    name, only = args[0], [int(a) for a in args[1:]]
    record("tube")
    record("sweep")
    module = importlib.import_module("build_" + name)
    out = ART.parents[1] / "Intermediate" / "Art" / "varredura" / f"atravessa_{name}.txt"
    out.parent.mkdir(parents=True, exist_ok=True)
    build = artlib.Part.build
    with out.open("w") as f:
        def caught(self, *a, **k):
            look(f, self)
            return build(self, *a, **k)
        artlib.Part.build = caught
        levels = next(m.LEVELS for m in (getattr(module, k, None) for k in "PTH") if hasattr(m, "LEVELS"))
        for level in only or levels:
            RUNS.clear()
            module.build_level(level)
    print("atravessa:", out)


main()
