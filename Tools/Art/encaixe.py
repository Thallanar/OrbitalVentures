"""A conferência de encaixe: acha as partes de uma peça que flutuam, sem encostar em nada.

Uma malha gerada por código é feita de muitas partes soltas (um tubo, uma caixa, uma telha), que só parecem presas porque encostam umas nas outras.
Quando uma conta erra, a parte fica no ar, a poucos centímetros do lugar, e só aparece num close. Esta conferência separa a malha nas partes
soltas, liga as que se encostam (a menos de `tol`) ou se cruzam, e aponta os grupos que não chegam ao corpo principal. Antes, ela só pedia que
cada parte encostasse em alguma outra, e um motor inteiro no ar passava, porque as peças dele encostam umas nas outras.

    import encaixe
    soltas = encaixe.floating(part)             # [(centro, tamanho, material)] dos grupos que não chegam ao corpo principal

Uso pelos geradores: no check_part, `PROBLEMS += encaixe.report(part)`. Regra em CLAUDE.md, seção Modelos.
"""

import numpy as np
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
    """Os grupos de partes de `part` (uma artlib.Part, antes do build) que não chegam ao corpo principal: [(centro, tamanho, material)].

    Duas partes estão ligadas quando um vértice de uma fica a menos de `tol` da outra, ou quando as faces delas se cruzam (um tubo que atravessa um
    tambor). As partes ligadas formam grupos; o corpo principal é o grupo maior, e qualquer outro grupo está solto, por mais que as partes dele
    encostem umas nas outras (um motor inteiro no ar, por exemplo)."""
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
    parent = list(range(len(groups)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def join(a, b):
        a, b = find(a), find(b)
        if a != b:
            parent[a] = b
    pts_of = []
    for k, g in enumerate(groups):
        verts = sorted({v for i in g for v in bm.faces[i].verts}, key=lambda v: v.index)       # em ordem: a de um conjunto muda a cada execução
        pts_of.append(verts)
        step = max(1, len(verts) // sample)
        found = False
        for v in verts[::step] + verts[-1:]:
            for _, _, i, _ in tree.find_nearest_range(v.co, tol):
                o = owner.get(i)
                if o is not None and o != k:
                    join(k, o)
                    found = True
        if not found and step > 1:
            for v in verts:
                for _, _, i, _ in tree.find_nearest_range(v.co, tol):
                    o = owner.get(i)
                    if o is not None and o != k:
                        join(k, o)
                        found = True
        if not found or len(verts) < 4000:     # um tubo que atravessa um tambor: as faces se cruzam sem vértice perto (vale para toda parte,
            idx = {v.index: n for n, v in enumerate(verts)}     # porque um grupo pode se encostar todo por dentro e só cruzar o casco)
            own = BVHTree.FromPolygons([v.co for v in verts], [[idx[v.index] for v in bm.faces[i].verts] for i in g])
            for _, j in own.overlap(tree):
                o = owner.get(j)
                if o is not None and o != k:
                    join(k, o)

    def biggest():
        size = {}
        for k, g in enumerate(groups):
            r = find(k)
            size[r] = size.get(r, 0) + len(g)
        return max(size, key=size.get)

    # A primeira passada olha uma amostra dos vértices, e pode perder o ponto em que duas partes se tocam: antes de acusar um grupo, confere todos os
    # vértices dele contra o resto, e os do resto contra as faces dele.
    # As duas partes se tocam ou não, seja qual for a passada: cada grupo é conferido uma vez só, e a passada seguinte olha apenas os que saíram do corpo.
    co = np.array([v.co for v in bm.verts])
    of = np.array([owner[v.link_faces[0].index] if v.link_faces else -1 for v in bm.verts])
    by_x = np.argsort(co[:, 0], kind="stable")
    xs = co[by_x, 0]
    main, again, seen = biggest(), True, set()
    while again:
        again = False
        for k, g in enumerate(groups):
            if k in seen or find(k) == find(main):
                continue
            seen.add(k)
            before = find(k)
            for v in pts_of[k]:
                for _, _, i, _ in tree.find_nearest_range(v.co, tol):
                    if owner[i] != k:
                        join(k, owner[i])
            idx = {v.index: n for n, v in enumerate(pts_of[k])}
            own = BVHTree.FromPolygons([v.co for v in pts_of[k]], [[idx[v.index] for v in bm.faces[i].verts] for i in g])
            mine = co[[v.index for v in pts_of[k]]]
            lo, hi = mine.min(axis=0) - tol, mine.max(axis=0) + tol
            # só os vértices da fatia em X do grupo: num prédio com jardim há dezenas de milhares de folhas soltas, e olhar todos para cada uma levava horas
            part_x = np.sort(by_x[np.searchsorted(xs, lo[0], "left"):np.searchsorted(xs, hi[0], "right")])
            near = np.all((co[part_x] >= lo) & (co[part_x] <= hi), axis=1) & (of[part_x] >= 0) & (of[part_x] != k)
            for n in part_x[near]:
                o = int(of[n])
                if find(o) != find(k) and own.find_nearest(co[n], tol)[0] is not None:
                    join(k, o)
            again = again or find(k) != before
        main = biggest()
    out = {}
    for k in range(len(groups)):
        r = find(k)
        if r != main:
            out.setdefault(r, []).append(k)
    result = []
    for r, ks in out.items():
        pts = [v.co for k in ks for v in pts_of[k]]
        lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
        hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
        slot = part.slots[bm.faces[next(iter(groups[ks[0]]))].material_index]
        result.append(((lo + hi) / 2, (hi - lo).length, slot))
    return result


def report(part, tol=TOL, ignore=lambda c, size, slot: False):
    """Os problemas de encaixe de `part`, no formato do PROBLEMS dos geradores. `ignore`: as partes que flutuam de propósito (nenhuma, em geral)."""
    bad = [(c, s, slot) for c, s, slot in floating(part, tol) if not ignore(c, s, slot)]
    return [f"{part.name}: {len(bad)} grupos de partes soltos, sem chegar ao corpo (a mais de {100 * tol:.0f} cm), ex. " +
            "; ".join(f"{slot} de {100 * s:.0f} cm em ({c.x:.2f}, {c.y:.2f}, {c.z:.2f})" for c, s, slot in bad[:6])] if bad else []


def loose_ends(part, reach=0.02, biggest=0.08):
    """As pontas de cabos e canos que não chegam a nada: [texto].

    Um cabo pode encostar no piso pelo meio, passar na conferência de encaixe e ter as duas pontas no ar (aconteceu nos computadores do Kestrel 9). Um
    tubo varrido tem a ponta aberta: para cada borda aberta e redonda, de raio até `biggest`, um raio sai de dentro do tubo para a frente, e precisa
    achar outra parte a menos de `reach` da ponta. Uma ponta tampada não é vista, nem uma com uma gola própria."""
    bm = part.bm
    bm.verts.index_update()
    bm.faces.index_update()
    owner = {i: k for k, g in enumerate(islands(bm)) for i in g}
    tree = BVHTree.FromBMesh(bm)
    near = {}
    for e in bm.edges:
        if len(e.link_faces) == 1:
            for v in e.verts:
                near.setdefault(v, []).append(e)
    seen, bad = set(), []
    for start in near:
        if start in seen:
            continue
        loop, todo = [], [start]
        while todo:
            v = todo.pop()
            if v not in seen:
                seen.add(v)
                loop.append(v)
                todo += [e.other_vert(v) for e in near[v]]
        c = sum((v.co for v in loop), Vector()) / len(loop)
        r = max((v.co - c).length for v in loop)
        if not 5 <= len(loop) <= 40 or r > biggest or min((v.co - c).length for v in loop) < 0.8 * r:
            continue
        mine = owner[near[loop[0]][0].link_faces[0].index]
        back = [e.other_vert(v).co for v in loop for e in v.link_edges if e not in near[v]]
        if len(back) < len(loop):
            continue
        d = c - sum(back, Vector()) / len(back)
        if max((b - sum(back, Vector()) / len(back)).length for b in back) > 3 * r:
            continue                            # termina em ponta, como o bico de uma carenagem
        if d.length < 1.2 * r:                  # um aro ou uma borda, e não um tubo
            continue
        if all(any(owner[i] != mine for _, _, i, _ in tree.find_nearest_range(v.co, 1e-3)) for v in loop):
            continue                            # a borda está fechada por outra superfície, como o ombro de uma haste
        if any(owner[i] != mine for _, _, i, _ in tree.find_nearest_range(c, 0.95 * r)):
            continue                            # meio enterrada ao longo de uma pele, como um cordão de solda
        d.normalize()
        p, left, ok = c - d * (2 * r + 0.03), 2 * r + 0.03 + reach, False      # também vale ter entrado na outra parte até 3 cm antes
        while left > 0 and not ok:
            hit, _, i, dist = tree.ray_cast(p, d, left)
            if hit is None:
                break
            ok = owner[i] != mine
            p, left = hit + d * 1e-4, left - dist - 1e-4
        if not ok:
            slot = part.slots[near[loop[0]][0].link_faces[0].material_index]
            bad.append(f"{part.name}: ponta solta de um tubo {slot} de {200 * r:.1f} cm em ({c.x:.2f}, {c.y:.2f}, {c.z:.2f})")
    return bad


def crossings(part, small=0.30, frame=lambda c: c):
    """As partes de `part` que se cruzam, para olhar uma a uma: [texto], das maiores para as menores.

    Cruzar não é erro: um tubo entra num tambor, um berço abraça um tanque. Mas uma caixa por cima de uma porta, uma viga por dentro de um bocal ou um
    cabo que atravessa um apoio também se cruzam, passam na conferência de encaixe e quase não aparecem nos closes (aconteceu no Tamanduá). Esta lista
    não decide: mostra os pares, com o material, o tamanho e o lugar, e quem modela confere cada um. `small`: ignora as partes menores que isso, em
    metros; `frame(c)`: leva o lugar para outro sistema, para ler."""
    bm = part.bm
    bm.verts.index_update()
    bm.faces.index_update()
    groups = islands(bm)
    owner = {i: k for k, g in enumerate(groups) for i in g}
    info = []
    for g in groups:
        pts = [v.co for i in g for v in bm.faces[i].verts]
        lo, hi = Vector([min(p[k] for p in pts) for k in range(3)]), Vector([max(p[k] for p in pts) for k in range(3)])
        info.append((lo, hi, (hi - lo).length, part.slots[bm.faces[next(iter(g))].material_index]))
    tree = BVHTree.FromBMesh(bm)
    pairs = {tuple(sorted((owner[a], owner[b]))) for a, b in tree.overlap(tree) if owner[a] != owner[b]}
    kinds = {}
    for a, b in pairs:
        (la, ha, da, sa), (lb, hb, db, sb) = sorted((info[a], info[b]), key=lambda x: -x[2])
        if db >= small:
            c = frame((Vector([max(x, y) for x, y in zip(la, lb)]) + Vector([min(x, y) for x, y in zip(ha, hb)])) / 2)
            kinds.setdefault((sa, round(da, 1), sb, round(db, 1)), []).append(f"({c.x:.2f}, {c.y:.2f}, {c.z:.2f})")
    return [f"CRUZA;{part.name};{sa} de {da} m;{sb} de {db} m;{len(where)}x;{' '.join(where[:3])}" for (sa, da, sb, db), where in sorted(kinds.items(), key=lambda x: -x[0][3])]


def apart(items, parts, tol=0.01):
    """As peças da nave montada que não encostam em nenhuma outra: [(peça, grupo, vão em metros, onde)]. `report` olha cada peça sozinha, e um motor
    pendurado 13 cm abaixo do suporte passava por ele. `items`: [(peça, matriz, grupo)], como os `transforms()` dos geradores."""
    from mathutils.bvhtree import BVHTree
    placed = []
    for name, m, group in items:
        bm = parts[name].bm
        co = [m @ v.co for v in bm.verts]
        bm.verts.index_update()
        placed.append((name, group, co, BVHTree.FromPolygons(co, [[v.index for v in f.verts] for f in bm.faces])))
    out = []
    for i, (name, group, co, tree) in enumerate(placed):
        others = [o for j, o in enumerate(placed) if j != i]
        if not others or any(tree.overlap(o[3]) for o in others):
            continue
        best = (1e9, None)
        for a, b in [(co, o[3]) for o in others] + [(o[2], tree) for o in others]:      # dos dois lados: a chapa grande tem poucos vértices
            for v in a:
                hit = b.find_nearest(v, best[0])
                if hit[0] is not None and hit[3] < best[0]:
                    best = (hit[3], v)
        if best[0] > tol:
            out.append((name, group, best[0], best[1]))
    return out


def apart_report(items, parts, tol=TOL):
    """`apart` em linhas de problema, para o gerador parar."""
    return [f"{name} ({group}) não encosta em nenhuma outra peça: vão de {100 * d:.1f} cm em ({q.x:.2f}, {q.y:.2f}, {q.z:.2f})" for name, group, d, q in apart([(*i, "")[:3] for i in items], parts, tol)]
