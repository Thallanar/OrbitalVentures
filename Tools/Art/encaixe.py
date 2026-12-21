"""A conferência de encaixe: acha as partes de uma peça que flutuam, sem encostar em nada.

Uma malha gerada por código é feita de muitas partes soltas (um tubo, uma caixa, uma telha), que só parecem presas porque encostam umas nas outras.
Quando uma conta erra, a parte fica no ar, a poucos centímetros do lugar, e só aparece num close. Esta conferência separa a malha nas partes
soltas e procura, para cada uma, outra parte a menos de `tol` de algum vértice dela. As que não acham nada são as flutuantes.

    import encaixe
    soltas = encaixe.floating(part)             # [(centro, tamanho, material)] das partes que não encostam em nada

Uso pelos geradores: no check_part, `PROBLEMS += encaixe.report(part)`. Regra em CLAUDE.md, seção Modelos.
"""

from mathutils import Vector
from mathutils.bvhtree import BVHTree

TOL = 0.02          # 2 cm: as telhas e as mantas ficam a menos disso da pele


def islands(bm):
    """[conjunto de índices de faces] de cada parte solta (ligada por arestas)."""
    bm.faces.ensure_lookup_table()
    bm.verts.ensure_lookup_table()
    parent = list(range(len(bm.verts)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for e in bm.edges:
        a, b = find(e.verts[0].index), find(e.verts[1].index)
        if a != b:
            parent[a] = b
    out = {}
    for f in bm.faces:
        out.setdefault(find(f.verts[0].index), set()).add(f.index)
    return list(out.values())


def floating(part, tol=TOL, sample=40):
    """As partes de `part` (uma artlib.Part, antes do build) que não chegam a `tol` de nenhuma outra: [(centro, tamanho, material)]."""
    bm = part.bm
    bm.verts.index_update()
    bm.faces.index_update()
    groups = islands(bm)
    if len(groups) < 2:
        return []
    owner = {}
    for k, g in enumerate(groups):
        for i in g:
            owner[i] = k
    tree = BVHTree.FromBMesh(bm)
    out = []
    for k, g in enumerate(groups):
        verts = {v for i in g for v in bm.faces[i].verts}
        pts = [v.co.copy() for v in verts]
        step = max(1, len(pts) // sample)
        touched = False
        for q in pts[::step] + ([] if step == 1 else pts[-1:]):
            if any(owner.get(i) != k for _, _, i, _ in tree.find_nearest_range(q, tol)):
                touched = True
                break
        if not touched and step > 1:            # uma amostra pode pular o canto que encosta: confere todos os vértices
            touched = any(owner.get(i) != k for q in pts for _, _, i, _ in tree.find_nearest_range(q, tol))
        if not touched:                         # um tubo que atravessa um tambor encosta nele sem ter vértice perto: confere se as faces se cruzam
            idx = {v.index: n for n, v in enumerate(verts)}
            own = BVHTree.FromPolygons([v.co for v in verts], [[idx[v.index] for v in bm.faces[i].verts] for i in g])
            touched = any(owner.get(j) != k for _, j in own.overlap(tree))
        if not touched:
            lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
            hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
            slot = part.slots[bm.faces[next(iter(g))].material_index]
            out.append(((lo + hi) / 2, (hi - lo).length, slot))
    return out


def report(part, tol=TOL, ignore=lambda c, size, slot: False):
    """Os problemas de encaixe de `part`, no formato do PROBLEMS dos geradores. `ignore`: as partes que flutuam de propósito (nenhuma, em geral)."""
    bad = [(c, s, slot) for c, s, slot in floating(part, tol) if not ignore(c, s, slot)]
    return [f"{part.name}: {len(bad)} partes soltas, sem encostar em nada (a mais de {100 * tol:.0f} cm), ex. " +
            "; ".join(f"{slot} de {100 * s:.0f} cm em ({c.x:.2f}, {c.y:.2f}, {c.z:.2f})" for c, s, slot in bad[:6])] if bad else []
