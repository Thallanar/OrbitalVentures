"""Procura tubos e cabos tampados que terminam no ar, em todas as peças de um ou mais geradores.

    blender -b --factory-startup -P Tools/Art/pontas.py -- sauva caranguejeira

`encaixe.loose_ends` só enxerga pontas abertas, e um tubo com tampa que encosta em anéis pelo caminho passa em tudo (aconteceu nas canelas da Caranguejeira e
nas trancas dos contêineres da Saúva). Aqui, cada `tube` e `sweep` é anotado ao ser criado, e as duas pontas dos compridos precisam ter outra parte por perto.
Não é uma conferência que para o gerador: eixos de junta, pinos de dobradiça e pontas dentro de uma viga maciça também aparecem, e quem modela olha a lista.
A saída vai para Intermediate/Art/varredura/pontas_<nome>.txt: peça; material; comprimento; diâmetro; tipo; quantas; lugares."""

import importlib
import os
import sys
import traceback
from pathlib import Path

ART = Path(__file__).resolve().parent
sys.path.insert(0, str(ART))
from mathutils import Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

import artlib  # noqa: E402

OUT = ART.parents[1] / "Intermediate" / "Art" / "varredura"
BIGGEST, SHORTEST, REACH = 0.09, 0.25, 0.012    # em metros: o maior raio, o menor comprimento e a folga até a parte vizinha
JOBS = 5
TUBES = []


def record(kind):
    """Anota os vértices de cada tubo criado por `Part.tube` ou `Part.sweep`."""
    build = getattr(artlib.Part, kind)

    def wrapped(self, *a, **k):
        n = len(self.bm.verts)
        out = build(self, *a, **k)
        self.bm.verts.ensure_lookup_table()
        verts = [self.bm.verts[i] for i in range(n, len(self.bm.verts))]
        if kind == "sweep":
            radius, slot, sides = max(a[1] if len(a) > 1 else k["radii"]), a[2] if len(a) > 2 else k["slot"], a[3] if len(a) > 3 else k.get("sides", 6)
        else:
            radius, slot, sides = a[2] if len(a) > 2 else k["radius"], a[3] if len(a) > 3 else k["slot"], 0
        if radius <= BIGGEST and verts:
            TUBES.append((self, verts, radius, slot, sides, kind))
        return out
    setattr(artlib.Part, kind, wrapped)


def tips(verts, radius, sides):
    """Os centros das duas pontas: num `sweep`, o primeiro e o último anel; num `tube`, os vértices perto dos dois extremos."""
    if sides:
        ends = (verts[:sides], verts[-sides:])
    else:
        far = max(verts, key=lambda v: (v.co - verts[0].co).length)
        near = max(verts, key=lambda v: (v.co - far.co).length)
        ends = [[v for v in verts if (v.co - e.co).length <= 2.05 * radius] for e in (near, far)]
    return [sum((v.co for v in e), Vector()) / len(e) for e in ends]


def look(f, piece, part):
    """Escreve as pontas no ar de uma peça."""
    bm = part.bm
    bm.verts.index_update()
    bm.faces.index_update()
    tree, found = BVHTree.FromBMesh(bm), {}
    for owner, verts, radius, slot, sides, kind in TUBES:
        if owner is not part or not verts[0].is_valid:
            continue
        own = {q.index for v in verts for q in v.link_faces}
        ends = tips(verts, radius, sides)
        length = (ends[0] - ends[1]).length
        if length < max(SHORTEST, 7 * radius):
            continue
        for c in ends:
            if all(i in own for _, _, i, _ in tree.find_nearest_range(c, radius + REACH)):
                found.setdefault((slot, round(length, 1), round(200 * radius, 1), kind), []).append(c)
    for (slot, length, d, kind), cs in found.items():
        f.write(f"{piece};{slot};{length} m;{d} cm;{kind};{len(cs)};" + " ".join(f"({c.x:.2f}, {c.y:.2f}, {c.z:.2f})" for c in cs[:4]) + "\n")


def scan(name, module):
    with (OUT / f"pontas_{name}.txt").open("w") as f:
        params = getattr(module, "P", None)
        pieces = getattr(params, "PIECES", None) or getattr(module, "MAKE", None)
        if pieces:                               # as naves e os foguetes: uma lista de peças
            for piece in pieces:
                TUBES.clear()
                look(f, piece, module.make(piece))
        else:                                    # os prédios, montados por nível: a peça é olhada na hora em que vira malha
            build = artlib.Part.build

            def caught(self, *a, **k):
                look(f, self.name, self)
                return build(self, *a, **k)
            artlib.Part.build = caught
            levels = next(m.LEVELS for m in (params, getattr(module, "T", None), getattr(module, "H", None)) if hasattr(m, "LEVELS"))
            for level in levels:
                TUBES.clear()
                (getattr(module, "build_level", None) or module.build_one)(level)
        f.write("FIM\n")


def main():
    record("tube")
    record("sweep")
    OUT.mkdir(parents=True, exist_ok=True)
    names = sys.argv[sys.argv.index("--") + 1:]
    modules = {n: importlib.import_module("build_" + n) for n in names}
    running = 0
    for n in names:                              # um processo por gerador, até JOBS de cada vez
        if running == JOBS:
            os.wait()
            running -= 1
        if not os.fork():
            try:
                scan(n, modules[n])
            except BaseException:
                (OUT / f"pontas_{n}.txt").write_text("ERRO\n" + traceback.format_exc())
            os._exit(0)
        running += 1
    while running:
        os.wait()
        running -= 1
    for n in names:
        print(f"pontas: {OUT / f'pontas_{n}.txt'}")


main()
