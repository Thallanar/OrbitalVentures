"""Ferramentas de geometria para os geradores de arte, a rodar dentro do Blender.

A peça básica é o torno (`lathe`): um perfil (r, z) girado em volta de +Z. Cada chamada gera uma
superfície separada, então a emenda entre duas chamadas vira uma quina dura, e dentro de uma chamada
a superfície é suave. As faces apontam para fora quando o perfil é percorrido no sentido anti-horário
no plano (r, z): parede externa subindo, topo indo para o eixo, fundo saindo do eixo, parede interna
descendo.

UV0 em metros: u é o comprimento do arco em volta do eixo, v é o comprimento ao longo do perfil.

Cor de vértice, canal R: variação por painel, de 0 a 1. O material soma R × PanelVariation à rugosidade,
então 0 é "sem variação". 0 e 1 não mudam com a conversão sRGB/linear, os valores do meio só
embaralham, o que não importa para um valor aleatório.
"""

import math

import bmesh
import bpy
from mathutils import Matrix, Vector

SLOTS = ("Body", "Livery", "Metal", "Nozzle", "Dark", "Foil", "Solar", "Concrete", "SootLight", "Soot", "SootHeavy", "Lamp", "Bark", "Leaf", "Fruit", "Stone", "Wood", "Wire",
         "Precast", "Ceramic", "Paint", "Lens", "Sign", "SignYellow", "Cloth", "Livery2", "Accent", "Glass",
         "Screen", "ScreenLine", "ScreenWarm", "LightPanel",
         "GlossWhite", "GlossBlack", "GlossSilver", "GlossRed", "GlossBlue", "GlossGreen", "GlossYellow", "Oak", "Regolith", "Foam",
         "ChuteWhite", "ChuteLivery", "ChuteAccent", "ChuteLine")
# Foil e Solar: satélites. Concrete e Lamp: plataforma. Bark, Leaf e Fruit: vegetação, num material
# próprio (M_Vegetation), em que o canal R mistura a cor viva com a cor seca, em vez de mudar a rugosidade.
# Stone, Wood e Wire: pedras e objetos do cenário, com a mesma regra de cor num material de um lado só
# (M_EnvSurface). Wire é metálico: o arame galvanizado, que enferruja nas manchas (R). Precast (concreto
# pré-moldado), Ceramic (porcelana vidrada) e Paint (pintura, fibra e polímero): postes e objetos.
# Lens: a lente das luminárias e dos projetores, escura, com os LEDs claros no R (sem emissão: a
# luz é do código). Sign e SignYellow: as películas das placas (branco e vermelho no R; amarelo), com o
# preto no G. Cloth: tecido (a biruta), de dois lados, no M_Vegetation. Livery2 e Accent: a segunda cor
# e a cor de destaque da empresa, nas construções (Livery é a primária). Glass: vidro opaco das janelas.
# Screen, ScreenLine e ScreenWarm: telas acesas (o fundo, os traços frios e os quentes). LightPanel: luminárias acesas.
# Gloss*: a pintura brilhante dos carros (o GlossRed serve também às lanternas) e dos foguetes (GlossGreen e GlossYellow: o Sucuri).
# Oak: madeira envernizada. Regolith: o solo avermelhado do pátio de Marte. Foam: a espuma laranja dos tanques de hidrogênio.
PANEL_VARIATION = 0.10  # mesmo valor inicial do parâmetro PanelVariation na Unreal

# Cores só para a imagem de revisão: na Unreal o jogo preenche cada slot.
_PREVIEW = {
    "Body": dict(color=(0.82, 0.83, 0.84), metallic=0.0, roughness=0.45),
    "Livery": dict(color=(0.02, 0.22, 0.30), metallic=0.0, roughness=0.40),
    "Metal": dict(color=(0.55, 0.56, 0.58), metallic=1.0, roughness=0.32),
    "Nozzle": dict(color=(0.30, 0.24, 0.20), metallic=1.0, roughness=0.50),
    "Dark": dict(color=(0.025, 0.025, 0.028), metallic=0.0, roughness=0.75),
    "Foil": dict(color=(0.85, 0.58, 0.22), metallic=1.0, roughness=0.28),
    "Solar": dict(color=(0.02, 0.035, 0.10), metallic=0.6, roughness=0.15),
    "Concrete": dict(color=(0.30, 0.29, 0.27), metallic=0.0, roughness=0.88),
    "SootLight": dict(color=(0.205, 0.197, 0.184), metallic=0.0, roughness=0.92),       # o concreto queimado da vala de chamas, em três tons
    "Soot": dict(color=(0.125, 0.119, 0.111), metallic=0.0, roughness=0.94),
    "SootHeavy": dict(color=(0.058, 0.055, 0.052), metallic=0.0, roughness=0.95),
    "Lamp": dict(color=(0.60, 0.03, 0.02), metallic=0.0, roughness=0.30, emission=(1.0, 0.05, 0.02, 25.0)),
    "Bark": dict(color=(0.20, 0.17, 0.13), dry=(0.10, 0.08, 0.06), metallic=0.0, roughness=0.90),
    "Leaf": dict(color=(0.10, 0.20, 0.035), dry=(0.36, 0.27, 0.13), metallic=0.0, roughness=0.60),
    "Fruit": dict(color=(0.24, 0.15, 0.07), dry=(0.14, 0.09, 0.05), metallic=0.0, roughness=0.70),
    "Stone": dict(color=(0.40, 0.36, 0.30), dry=(0.20, 0.18, 0.15), metallic=0.0, roughness=0.90),
    "Wood": dict(color=(0.40, 0.37, 0.33), dry=(0.10, 0.08, 0.06), metallic=0.0, roughness=0.88),
    "Wire": dict(color=(0.52, 0.52, 0.50), dry=(0.24, 0.10, 0.04), metallic=1.0, roughness=0.45),
    "Precast": dict(color=(0.42, 0.41, 0.38), dry=(0.17, 0.16, 0.14), metallic=0.0, roughness=0.90),
    "Ceramic": dict(color=(0.24, 0.10, 0.05), dry=(0.14, 0.07, 0.04), metallic=0.0, roughness=0.18),
    "Paint": dict(color=(0.46, 0.47, 0.46), dry=(0.22, 0.18, 0.13), metallic=0.0, roughness=0.55),
    "Lens": dict(color=(0.07, 0.075, 0.08), dry=(0.85, 0.86, 0.88), metallic=0.0, roughness=0.08),
    "Sign": dict(color=(0.80, 0.80, 0.78), dry=(0.62, 0.02, 0.03), metallic=0.0, roughness=0.40),
    "SignYellow": dict(color=(0.80, 0.62, 0.0), dry=(0.45, 0.33, 0.05), metallic=0.0, roughness=0.40),
    "Cloth": dict(color=(0.85, 0.16, 0.02), dry=(0.82, 0.82, 0.80), metallic=0.0, roughness=0.80),
    "Livery2": dict(color=(0.55, 0.57, 0.58), metallic=0.0, roughness=0.50),
    "Accent": dict(color=(0.85, 0.42, 0.04), metallic=0.0, roughness=0.45),
    "Glass": dict(color=(0.03, 0.05, 0.07), metallic=0.0, roughness=0.06),
    "Screen": dict(color=(0.01, 0.02, 0.04), metallic=0.0, roughness=0.20, emission=(0.015, 0.065, 0.15, 1.0)),
    "ScreenLine": dict(color=(0.02, 0.03, 0.04), metallic=0.0, roughness=0.20, emission=(0.35, 0.85, 1.0, 1.6)),
    "ScreenWarm": dict(color=(0.04, 0.02, 0.01), metallic=0.0, roughness=0.20, emission=(1.0, 0.42, 0.08, 1.8)),
    "LightPanel": dict(color=(0.80, 0.80, 0.78), metallic=0.0, roughness=0.50, emission=(1.0, 0.94, 0.84, 5.0)),
    # o tecido e os tirantes dos paraquedas da Arraia, que mudam de forma (chute_motion.py)
    "ChuteWhite": dict(color=(0.78, 0.78, 0.76), metallic=0.0, roughness=0.75),
    "ChuteLivery": dict(color=(0.02, 0.22, 0.30), metallic=0.0, roughness=0.75),
    "ChuteAccent": dict(color=(0.85, 0.42, 0.04), metallic=0.0, roughness=0.75),
    "ChuteLine": dict(color=(0.70, 0.70, 0.67), metallic=0.0, roughness=0.80),
    "GlossWhite": dict(color=(0.80, 0.80, 0.79), metallic=0.0, roughness=0.10),
    "GlossBlack": dict(color=(0.012, 0.012, 0.014), metallic=0.0, roughness=0.08),
    "GlossSilver": dict(color=(0.42, 0.43, 0.45), metallic=0.75, roughness=0.22),
    "GlossRed": dict(color=(0.42, 0.012, 0.015), metallic=0.0, roughness=0.10),
    "GlossBlue": dict(color=(0.02, 0.06, 0.20), metallic=0.2, roughness=0.12),
    "GlossGreen": dict(color=(0.035, 0.115, 0.022), metallic=0.0, roughness=0.14),
    "GlossYellow": dict(color=(0.66, 0.40, 0.015), metallic=0.0, roughness=0.14),
    "Oak": dict(color=(0.33, 0.17, 0.07), metallic=0.0, roughness=0.42),
    "Regolith": dict(color=(0.34, 0.11, 0.045), metallic=0.0, roughness=0.95),
    "Foam": dict(color=(0.62, 0.20, 0.035), metallic=0.0, roughness=0.85),
}


REVIEW_SCALE = 200  # % da resolução das imagens de revisão: 1600 × 1000 vira 3200 × 2000 (6,4 MP)


def review_render(scene, samples):
    """Cycles para as imagens de revisão: na GPU (OptiX, ou CUDA), com a CPU de reserva, e na resolução
    dobrada (REVIEW_SCALE). Avisa no log qual aparelho ficou."""
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.render.resolution_percentage = REVIEW_SCALE
    # mantém a cena preparada (BVH etc.) de uma imagem para a outra, em vez de refazer tudo a cada render
    scene.render.use_persistent_data = True
    scene.cycles.device = "CPU"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for kind in ("OPTIX", "CUDA"):
            prefs.compute_device_type = kind
            prefs.get_devices()
            gpus = [d for d in prefs.devices if d.type == kind]
            if gpus:
                for d in prefs.devices:
                    d.use = d.type == kind
                scene.cycles.device = "GPU"
                # o redutor de ruído também na GPU: na CPU, ele ocupava os 12 núcleos a cada imagem de 6,4 MP
                scene.cycles.denoising_use_gpu = True
                print(f"revisão: renderizando na GPU ({kind}: {', '.join(d.name for d in gpus)})")
                return
    except (KeyError, TypeError, AttributeError) as e:
        print(f"revisão: sem GPU para o Cycles ({e})")
    print("revisão: renderizando na CPU")


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0


def material(slot):
    mat = bpy.data.materials.get(slot)
    if mat is None:
        mat = bpy.data.materials.new(slot)
        p = _PREVIEW[slot]
        mat.diffuse_color = (*p["color"], 1.0)
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value = (*p["color"], 1.0)
        bsdf.inputs["Metallic"].default_value = p["metallic"]
        bsdf.inputs["Roughness"].default_value = p["roughness"]
        if "emission" in p:
            *rgb, strength = p["emission"]
            bsdf.inputs["Emission Color"].default_value = (*rgb, 1.0)
            bsdf.inputs["Emission Strength"].default_value = strength
        nodes, links = mat.node_tree.nodes, mat.node_tree.links
        attr = nodes.new("ShaderNodeVertexColor")
        attr.layer_name = "Color"
        if "dry" in p:
            # vegetação: cor = mistura(viva, seca, R), como o M_Vegetation da Unreal
            mix = nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.inputs["A"].default_value = (*p["color"], 1.0)
            mix.inputs["B"].default_value = (*p["dry"], 1.0)
            sep = nodes.new("ShaderNodeSeparateColor")
            links.new(attr.outputs["Color"], sep.inputs["Color"])
            links.new(sep.outputs["Red"], mix.inputs["Factor"])
            # G escurece: cor × (1 − G), como o M_Vegetation
            dark = nodes.new("ShaderNodeMix")
            dark.data_type = "RGBA"
            dark.blend_type = "MULTIPLY"
            dark.inputs["Factor"].default_value = 1.0
            inv = nodes.new("ShaderNodeMath")
            inv.operation = "SUBTRACT"
            inv.inputs[0].default_value = 1.0
            links.new(sep.outputs["Green"], inv.inputs[1])
            comb = nodes.new("ShaderNodeCombineColor")
            for ch in ("Red", "Green", "Blue"):
                links.new(inv.outputs["Value"], comb.inputs[ch])
            links.new(mix.outputs["Result"], dark.inputs["A"])
            links.new(comb.outputs["Color"], dark.inputs["B"])
            links.new(dark.outputs["Result"], bsdf.inputs["Base Color"])
            return mat
        # rugosidade + R × variação, como o M_VehicleSurface da Unreal
        sep = nodes.new("ShaderNodeSeparateColor")
        mad = nodes.new("ShaderNodeMath")
        mad.operation = "MULTIPLY_ADD"
        mad.inputs[1].default_value = PANEL_VARIATION
        mad.inputs[2].default_value = p["roughness"]
        links.new(attr.outputs["Color"], sep.inputs["Color"])
        links.new(sep.outputs["Red"], mad.inputs[0])
        links.new(mad.outputs["Value"], bsdf.inputs["Roughness"])
    return mat


class Part:
    """Uma malha em construção, com os slots na ordem em que aparecem."""

    def __init__(self, name):
        self.name = name
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UVMap")
        self.color = self.bm.loops.layers.float_color.new("Color")
        self.slots = []
        self.plants = []                # as plantas do jardim (jardim.py): cópias postas ao lado da malha, e não dentro dela
        self.fresh = None               # os vértices criados dentro do `transformed` em andamento

    def vert(self, co):
        """Vértice novo, anotado para o `transformed` que estiver em volta."""
        v = self.bm.verts.new(co)
        if self.fresh is not None:
            self.fresh.append(v)
        return v

    def slot(self, name):
        assert name in SLOTS, name
        if name not in self.slots:
            self.slots.append(name)
        return self.slots.index(name)

    def lathe(self, profile, slot, segments, theta0=0.0, theta1=2.0 * math.pi, offset=(0.0, 0.0), smooth=True, panel=0.0):
        """Gira `profile` [(r, z), ...] de theta0 a theta1 em volta de um eixo vertical em `offset`."""
        mi = self.slot(slot)
        full = abs((theta1 - theta0) - 2.0 * math.pi) < 1e-9
        cols = segments if full else max(2, round(segments * (theta1 - theta0) / (2.0 * math.pi)))
        thetas = [theta0 + (theta1 - theta0) * j / cols for j in range(cols + 1)]
        ox, oy = offset

        rings = []
        for r, z in profile:
            if r < 1e-7:
                v = self.vert((ox, oy, z))
                rings.append([v] * (cols + 1))
            else:
                ring = [self.vert((ox + r * math.cos(t), oy + r * math.sin(t), z)) for t in thetas[:cols]]
                ring.append(ring[0] if full else self.vert((ox + r * math.cos(thetas[-1]), oy + r * math.sin(thetas[-1]), z)))
                rings.append(ring)

        # v ao longo do perfil
        s = [0.0]
        for (r0, z0), (r1, z1) in zip(profile, profile[1:]):
            s.append(s[-1] + math.hypot(r1 - r0, z1 - z0))

        for i in range(len(profile) - 1):
            (ra, _), (rb, _) = profile[i], profile[i + 1]
            for j in range(cols):
                quad = [rings[i][j], rings[i][j + 1], rings[i + 1][j + 1], rings[i + 1][j]]
                uvs = [
                    (ra * (thetas[j] - theta0), s[i]),
                    (ra * (thetas[j + 1] - theta0), s[i]),
                    (rb * (thetas[j + 1] - theta0), s[i + 1]),
                    (rb * (thetas[j] - theta0), s[i + 1]),
                ]
                keep = [k for k in range(4) if quad[k] not in quad[:k]]
                if len(keep) < 3:
                    continue
                face = self.bm.faces.new([quad[k] for k in keep])
                face.material_index = mi
                face.smooth = smooth
                for loop, k in zip(face.loops, keep):
                    loop[self.uv].uv = uvs[k]
                    loop[self.color] = (panel, 0.0, 0.0, 1.0)

    def box(self, center, size, slot, rotation_z=0.0, panel=0.0):
        """Caixa de quinas duras, para dutos e suportes."""
        m = Matrix.Translation(center) @ Matrix.Rotation(rotation_z, 4, "Z") @ Matrix.Diagonal((*size, 1.0))
        self.box_matrix(m, slot, panel)

    def beam(self, a, b, width, slot, height=None, up=(0.0, 0.0, 1.0)):
        """Viga de seção retangular de `a` até `b`, para treliças. `height` é a medida da seção na
        direção de `up` (padrão: igual a `width`)."""
        a, b = Vector(a), Vector(b)
        axis = b - a
        z = axis.normalized()
        u = Vector(up)
        if abs(z.dot(u.normalized())) > 0.99:
            u = Vector((1.0, 0.0, 0.0)) if abs(z.x) < 0.9 else Vector((0.0, 1.0, 0.0))
        x = u.cross(z).normalized()
        y = z.cross(x)
        rot = Matrix((x, y, z)).transposed().to_4x4()
        m = Matrix.Translation((a + b) / 2) @ rot @ Matrix.Diagonal((width, height or width, axis.length, 1.0))
        self.box_matrix(m, slot)

    def tube(self, a, b, radius, slot, segments=16, caps=False, smooth=True):
        """Cilindro de `a` até `b`, para canos, mangueiras e cabos."""
        a, b = Vector(a), Vector(b)
        axis = b - a
        profile = [(radius, 0.0), (radius, axis.length)]
        if caps:
            profile = [(0.0, 0.0)] + profile + [(0.0, axis.length)]
        m = Matrix.Translation(a) @ Vector((0.0, 0.0, 1.0)).rotation_difference(axis).to_matrix().to_4x4()
        self.transformed(m, lambda: self.lathe(profile, slot, segments, smooth=smooth))

    def sweep(self, points, radii, slot, sides=6, panel=0.0, cap=False, smooth=True, shape=None, shade=None, ring=None):
        """Tubo de seção circular ao longo de uma curva: nervuras de folha, galhos e raízes.
        `radii` tem um raio por ponto. Os anéis seguem a curva por transporte paralelo, sem torção.
        `shape(ângulo)` multiplica o raio em volta da seção: costelas de cacto, por exemplo.
        `panel` vai no canal R; pode ser um valor só ou um por ponto. `shade(ângulo)` vai no canal G, que
        escurece a cor no M_Vegetation: o fundo dos sulcos, por exemplo.
        UV0 em metros: u em volta, v ao longo da curva. Devolve, por ponto, (centro, normal, binormal),
        para pôr detalhes sobre a superfície.
        `ring(i, ângulo)` = (fator do raio, R, G, deslocamento ao longo da curva), por vértice: substitui
        `shape`, `panel` e `shade` quando a superfície muda ao longo da curva (rachaduras de um mourão)."""
        mi = self.slot(slot)
        pts = [Vector(p) for p in points]
        tangents = []
        for i in range(len(pts)):
            a, b = pts[max(i - 1, 0)], pts[min(i + 1, len(pts) - 1)]
            tangents.append((b - a).normalized())
        ref = Vector((0.0, 0.0, 1.0)) if abs(tangents[0].z) < 0.9 else Vector((1.0, 0.0, 0.0))
        normal = tangents[0].cross(ref).normalized()
        rings, s, frames, ring_colors = [], [0.0], [], []
        panels = panel if isinstance(panel, (list, tuple)) else [panel] * len(pts)
        angles = [2.0 * math.pi * j / sides for j in range(sides)]
        shades = [shade(a) if shade else 0.0 for a in angles]
        for i, (p, t) in enumerate(zip(pts, tangents)):
            if i:
                normal = (normal - t * normal.dot(t)).normalized()
                s.append(s[-1] + (p - pts[i - 1]).length)
            binormal = t.cross(normal)
            frames.append((p.copy(), normal.copy(), binormal.copy()))
            if ring:
                vals = [ring(i, a) for a in angles]
                rings.append([self.vert(p + t * off + radii[i] * k * (math.cos(a) * normal + math.sin(a) * binormal))
                              for a, (k, _, _, off) in zip(angles, vals)])
                ring_colors.append([(r, g) for _, r, g, _ in vals])
                continue
            rings.append([self.vert(p + radii[i] * (shape(a) if shape else 1.0)
                                            * (math.cos(a) * normal + math.sin(a) * binormal))
                          for a in (2.0 * math.pi * j / sides for j in range(sides))])
        for i in range(len(rings) - 1):
            for j in range(sides):
                k = (j + 1) % sides
                f = self.bm.faces.new([rings[i][j], rings[i][k], rings[i + 1][k], rings[i + 1][j]])
                f.material_index = mi
                f.smooth = smooth
                uvs = [(radii[i] * j, s[i]), (radii[i] * (j + 1), s[i]),
                       (radii[i + 1] * (j + 1), s[i + 1]), (radii[i + 1] * j, s[i + 1])]
                for loop, uv, (ii, jj) in zip(f.loops, uvs, ((i, j), (i, k), (i + 1, k), (i + 1, j))):
                    loop[self.uv].uv = uv
                    if ring:
                        loop[self.color] = (*ring_colors[ii][jj], 0.0, 1.0)
                    else:
                        loop[self.color] = (panels[ii], shades[jj], 0.0, 1.0)
        if cap:
            f = self.bm.faces.new(list(reversed(rings[0])))
            self._finish(f, mi, False, ring_colors[0][0][0] if ring else panels[0])
        return frames

    def ribbon(self, rows, slot, panel=0.0):
        """Fita de faces simples (sem espessura) entre pares de pontos [(esquerda, direita), ...]; um par
        com os dois pontos iguais vira ponta. Para folhas e folíolos, que pedem material de dois lados.
        UV0 em metros: u na largura, v ao longo da fita."""
        mi = self.slot(slot)
        verts, s = [], [0.0]
        for i, (l, r) in enumerate(rows):
            l, r = Vector(l), Vector(r)
            if i:
                s.append(s[-1] + ((l + r) / 2 - (Vector(rows[i - 1][0]) + Vector(rows[i - 1][1])) / 2).length)
            vl = self.vert(l)
            vr = vl if (l - r).length < 1e-6 else self.vert(r)
            verts.append((vl, vr, (l - r).length))
        for i in range(len(verts) - 1):
            (a, b, wa), (c, d, wc) = verts[i], verts[i + 1]
            quad = [(a, (0.0, s[i])), (b, (wa, s[i])), (d, (wc, s[i + 1])), (c, (0.0, s[i + 1]))]
            keep = [q for k, q in enumerate(quad) if q[0] not in [x[0] for x in quad[:k]]]
            if len(keep) < 3:
                continue
            f = self.bm.faces.new([v for v, _ in keep])
            f.material_index = mi
            f.smooth = True
            for loop, (_, uv) in zip(f.loops, keep):
                loop[self.uv].uv = uv
                loop[self.color] = (panel, 0.0, 0.0, 1.0)

    def grid(self, points, slot, colors=None, smooth=True):
        """Superfície de faces simples a partir de uma grade de pontos [linha][coluna], com os vértices
        compartilhados entre faces vizinhas: dobras e curvas ficam com sombreamento suave.
        `colors[linha][coluna]` = (R, G) da cor de vértice. UV0 em metros, aproximado pelas distâncias."""
        mi = self.slot(slot)
        rows, cols = len(points), len(points[0])
        vs = [[self.vert(Vector(points[i][j])) for j in range(cols)] for i in range(rows)]
        for i in range(rows - 1):
            for j in range(cols - 1):
                quad = [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]
                f = self.bm.faces.new([vs[a][b] for a, b in quad])
                f.material_index = mi
                f.smooth = smooth
                for loop, (a, b) in zip(f.loops, quad):
                    p0 = Vector(points[a][b])
                    loop[self.uv].uv = ((p0 - Vector(points[a][0])).length, (p0 - Vector(points[0][b])).length)
                    r, g = colors[a][b] if colors else (0.0, 0.0)
                    loop[self.color] = (r, g, 0.0, 1.0)

    def transformed(self, matrix, build):
        """Chama `build()` e aplica `matrix` só aos vértices que ela criou."""
        # A tabela de índices do bmesh é refeita inteira a cada pedido: com dezenas de milhares de tubos num prédio, a montagem passava de dois minutos.
        # Por isso os vértices são anotados ao nascer; se algum foi criado direto no bmesh, fora destas funções, vale a tabela.
        outer, self.fresh, n0, p0 = self.fresh, [], len(self.bm.verts), len(self.plants)
        try:
            build()
            made = self.fresh
        finally:
            self.fresh = outer
        if len(made) != len(self.bm.verts) - n0:
            self.bm.verts.ensure_lookup_table()
            made = self.bm.verts[n0:]
        for v in made:
            v.co = matrix @ v.co
        self.plants[p0:] = [(name, matrix @ m, *n) for name, m, *n in self.plants[p0:]]
        if outer is not None:
            outer.extend(made)

    def box_matrix(self, m, slot, panel=0.0):
        mi = self.slot(slot)
        v = [self.vert(m @ Vector((x, y, z))) for x in (-0.5, 0.5) for y in (-0.5, 0.5) for z in (-0.5, 0.5)]
        for corners in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
            f = self.bm.faces.new([v[c] for c in corners])
            f.normal_update()
            f.material_index = mi
            f.smooth = False
            n = f.normal
            for loop in f.loops:
                p = loop.vert.co
                loop[self.color] = (panel, 0.0, 0.0, 1.0)
                # projeção no plano mais perpendicular à normal, em metros
                if abs(n.z) > 0.5:
                    loop[self.uv].uv = (p.x, p.y)
                elif abs(n.x) > abs(n.y):
                    loop[self.uv].uv = (p.y, p.z)
                else:
                    loop[self.uv].uv = (p.x, p.z)

    def prism(self, polygon, angle, thickness, slot):
        """Placa radial: um polígono no plano (r, z), girado para o ângulo `angle` e com espessura
        tangencial. Serve para nervuras que seguem uma superfície inclinada."""
        mi = self.slot(slot)
        c, s = math.cos(angle), math.sin(angle)
        t = Vector((-s, c, 0.0)) * (thickness / 2)
        base = [Vector((r * c, r * s, z)) for r, z in polygon]
        front = [self.vert(p + t) for p in base]
        back = [self.vert(p - t) for p in base]
        n = len(base)
        faces = [self.bm.faces.new(front), self.bm.faces.new(list(reversed(back)))]
        for i in range(n):
            j = (i + 1) % n
            faces.append(self.bm.faces.new([front[j], front[i], back[i], back[j]]))
        bmesh.ops.recalc_face_normals(self.bm, faces=faces)
        for f in faces:
            f.material_index = mi
            f.smooth = False
            for loop in f.loops:
                p = loop.vert.co
                loop[self.uv].uv = (math.hypot(p.x, p.y), p.z)
                loop[self.color] = (0.0, 0.0, 0.0, 1.0)

    def _finish(self, face, slot_index, smooth, panel=0.0):
        face.material_index = slot_index
        face.smooth = smooth
        face.normal_update()
        n = face.normal
        for loop in face.loops:
            p = loop.vert.co
            if abs(n.z) > 0.7:
                loop[self.uv].uv = (p.x, p.y)
            elif abs(n.x) > abs(n.y):
                loop[self.uv].uv = (p.y, p.z)
            else:
                loop[self.uv].uv = (p.x, p.z)
            loop[self.color] = (panel, 0.0, 0.0, 1.0)

    def quad(self, corners, slot, normal=None, panel=0.0):
        """Face plana e convexa (quatro cantos ou mais); se `normal` vier, a face é virada para esse lado."""
        f = self.bm.faces.new([self.vert(c) for c in corners])
        f.normal_update()
        if normal is not None and f.normal.dot(Vector(normal)) < 0:
            f.normal_flip()
        self._finish(f, self.slot(slot), False, panel)
        return f

    def crinkled(self, a, b, c, d, slot, rng, nu=20, nv=24, amp=0.006, outward=None):
        """Quadrilátero a-b-c-d subdividido e amassado ao longo da normal: manta térmica (MLI).
        As bordas ficam presas; o miolo estufa um pouco para fora. Sombreamento suave: com faces
        chapadas, de frente, o amassado vira um mosaico."""
        a, b, c, d = (Vector(v) for v in (a, b, c, d))
        n = (b - a).cross(d - a).normalized()
        if outward is not None and n.dot(Vector(outward)) < 0:
            n = -n
        grid = []
        for j in range(nv + 1):
            row = []
            for i in range(nu + 1):
                u, v = i / nu, j / nv
                p = a.lerp(b, u).lerp(d.lerp(c, u), v)
                if 0 < i < nu and 0 < j < nv:
                    bulge = math.sin(math.pi * u) * math.sin(math.pi * v)
                    p = p + n * (amp * (0.6 * bulge + rng.uniform(-1.0, 1.0)))
                row.append(self.vert(p))
            grid.append(row)
        mi = self.slot(slot)
        for j in range(nv):
            for i in range(nu):
                f = self.bm.faces.new([grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]])
                f.normal_update()
                if f.normal.dot(n) < 0:
                    f.normal_flip()
                self._finish(f, mi, True, panel=rng.random())

    def build(self, collection=None, mirror_y=False):
        if self.plants:
            import jardim  # noqa: PLC0415
            jardim.pits(self)
        mesh = bpy.data.meshes.new(self.name)
        if mirror_y:
            bmesh.ops.scale(self.bm, vec=(1.0, -1.0, 1.0), verts=self.bm.verts)
            bmesh.ops.reverse_faces(self.bm, faces=self.bm.faces)
        self.bm.normal_update()
        self.bm.to_mesh(mesh)
        self.bm.free()
        mesh.color_attributes.active_color = mesh.color_attributes["Color"]
        mesh.color_attributes.render_color_index = mesh.color_attributes.active_color_index
        for name in self.slots:
            mesh.materials.append(material(name))
        if self.plants:
            jardim.attach(mesh, self.plants)
            print(f"{self.name}: jardim com {jardim.summary(mesh)}")
        obj = bpy.data.objects.new(self.name, mesh)
        (collection or bpy.context.scene.collection).objects.link(obj)
        return obj


def socket(parent, name, location, mirror_y=False, yaw=0.0):
    """Empty filho da malha que a Unreal importa como socket da malha estática. `yaw` em radianos,
    em volta de +Z; o espelhamento de Y inverte o sentido."""
    empty = bpy.data.objects.new("SOCKET_" + name, None)
    empty.empty_display_type = "ARROWS"
    empty.empty_display_size = 0.5
    x, y, z = location
    empty.location = Vector((x, -y if mirror_y else y, z))
    empty.rotation_euler.z = -yaw if mirror_y else yaw
    for c in parent.users_collection:
        c.objects.link(empty)
    empty.parent = parent
    return empty


def bell(r_throat, r_exit, z_throat, z_exit, n=40, k=2.4):
    """Contorno de bocal em sino: abre rápido depois da garganta e fica quase reto na saída."""
    pts = []
    for i in range(n + 1):
        t = i / n
        r = r_throat + (r_exit - r_throat) * (1.0 - (1.0 - t) ** k)
        pts.append((r, z_throat + (z_exit - z_throat) * t))
    return pts


def ogive(radius, z_base, length, nose_radius, n=48):
    """Ogiva tangente de z_base até z_base + length, com a ponta arredondada. Pontos de baixo para cima,
    terminando no eixo."""
    # Ogiva tangente com ponta esférica tangente. Na fórmula, x é a distância axial a partir da ponta
    # da ogiva afiada; a ponta arredondada recua um pouco, então a ogiva é esticada para a ponta
    # arredondada cair exatamente em z_base + length.
    def shape(L):
        rho = (radius * radius + L * L) / (2.0 * radius)
        x0 = L - math.sqrt((rho - nose_radius) ** 2 - (rho - radius) ** 2)  # centro da esfera
        yt = nose_radius * (rho - radius) / (rho - nose_radius)
        xt = x0 - math.sqrt(nose_radius ** 2 - yt ** 2)                     # tangência
        xa = x0 - nose_radius                                                # ápice
        return rho, x0, xt, xa

    L = length
    for _ in range(50):
        L = length + shape(L)[3]
    rho, x0, xt, xa = shape(L)

    pts = []
    for i in range(n + 1):  # ogiva, da base até a tangência
        x = L - (L - xt) * i / n
        y = math.sqrt(rho * rho - (L - x) ** 2) + radius - rho
        pts.append((y, z_base + (L - x)))
    a_t = math.atan2(math.sqrt(max(nose_radius ** 2 - (x0 - xt) ** 2, 0.0)), x0 - xt)
    for i in range(1, 17):  # esfera, da tangência até o ápice
        a = a_t * (1 - i / 16)
        pts.append((nose_radius * math.sin(a), z_base + (L - x0) + nose_radius * math.cos(a)))
    pts[0] = (radius, z_base)
    pts[-1] = (0.0, z_base + length)
    return pts


def triangle_count(obj):
    return sum(len(p.vertices) - 2 for p in obj.data.polygons)
