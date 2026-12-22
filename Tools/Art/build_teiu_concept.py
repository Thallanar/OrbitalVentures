"""Estudo do Teiú antes das peças: na sela do Jacaré-açu, de barriga para baixo, e pousado em Marte. Não exporta nada; renderiza
Intermediate/Art/Imagens/conceitos/naves/conceito_nave_teiu_*.png.

    blender -b -P Tools/Art/build_teiu_concept.py
"""

import sys
from pathlib import Path

import bpy
from mathutils import Matrix
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artlib  # noqa: E402
import build_gaviao as GV  # noqa: E402
import build_hangar as B  # noqa: E402
import build_jacareacu as J  # noqa: E402
import build_rocket_parts as G  # noqa: E402
import build_ship_concepts as SC  # noqa: E402
import encaixe  # noqa: E402
import jacareacu_params as P  # noqa: E402
import kestrel9_params as K  # noqa: E402

Tr = Matrix.Translation
BELLY, TAIL_Z = 1.40, 10.60     # a barriga do Teiú no estudo, e onde a cauda dele fica ao longo do Jacaré


def main():
    artlib.reset_scene()
    G.use(G.P.SMALL)
    names = [n for n in P.PIECES if not n.startswith("Adapter")]
    parts = {n: J.make(n) for n in names}
    for n, landed in (("Teiu", False), ("Pousado", True)):
        parts[n] = artlib.Part(n)
        SC.teiu(parts[n], landed)
        print("\n".join(encaixe.report(parts[n])) or f"{n}: nada solto")
    ship = J.transforms(latches=1.0)
    ring = Tr((-P.SADDLE_TOP - P.CARRY_GAP, 0, P.SADDLE_Z))
    on = [("Teiu", Tr((-P.SADDLE_TOP - P.CARRY_GAP - BELLY, 0, TAIL_Z)), ""), ("BellyRing", ring @ Tr((P.RING_OUT, 0, 0)), "")]
    a, b = GV.merged(ship, parts), GV.merged(on[:1], parts)
    bad = GV.hits(b, BVHTree.FromBMesh(a), a)
    near = BVHTree.FromBMesh(a)
    print("Teiú na sela:", "cabe" if not bad else f"bate em {bad}", f"; {100 * min(near.find_nearest(v.co)[3] for v in b.verts):.0f} cm")
    objs = {}
    for n, part in parts.items():
        o = part.build(mirror_y=K.FBX_MIRROR_Y)
        o.name = P.asset(n)
        objs[P.asset(n)] = o
    shoot = G.big_scene(objs)
    zl = P.BOTTOM + 1.6
    lie = Tr((-P.LENGTH / 2, 0, zl)) @ J.R(90, "Y")
    sets = {"sela": J.put(objs, ship + on, lie), "marte": J.put(objs, [("Pousado", Matrix(), "")])}
    person = artlib.Part("pessoa")
    person.box((0, 0, 0.875), (0.35, 0.5, 1.75), "GlossRed")
    man = person.build()
    man.location = (3.5, -7.6 if K.FBX_MIRROR_Y else 7.6, 0)
    sets["marte"].append(man)
    for g in sets.values():
        for o in g:
            o.hide_render = True
    ground = bpy.data.objects["Ground"].data.materials[0].node_tree.nodes["Principled BSDF"].inputs["Base Color"]
    for name, use, eye, aim, lens in (("teiu_sela", "sela", (34.0, -34.0, 21.0), (0.0, 0.0, zl + 1.5), 31), ("teiu_sela_perto", "sela", (17.0, -19.0, zl + 9.0), (0.0, 0.0, zl + 3.4), 32),
                                      ("teiu_marte", "marte", (19.0, 19.0, 6.0), (0.0, 0.0, 2.6), 32)):
        ground.default_value = (0.42, 0.17, 0.08, 1) if use == "marte" else (0.34, 0.34, 0.34, 1)
        for o in sets[use]:
            o.hide_render = False
        shoot(B.OUT / f"conceito_nave_{name}.png", eye, aim, lens)
        for o in sets[use]:
            o.hide_render = True


if __name__ == "__main__":
    main()
