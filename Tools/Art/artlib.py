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

SLOTS = ("Body", "Livery", "Metal", "Nozzle", "Dark", "Foil", "Solar", "Concrete", "Lamp")
# Foil e Solar: satélites. Concrete e Lamp: cenário (plataforma).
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
    "Lamp": dict(color=(0.60, 0.03, 0.02), metallic=0.0, roughness=0.30, emission=(1.0, 0.05, 0.02, 25.0)),
}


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
        # rugosidade + R × variação, como o M_VehicleSurface da Unreal
        nodes, links = mat.node_tree.nodes, mat.node_tree.links
        attr = nodes.new("ShaderNodeVertexColor")
        attr.layer_name = "Color"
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
                v = self.bm.verts.new((ox, oy, z))
                rings.append([v] * (cols + 1))
            else:
                ring = [self.bm.verts.new((ox + r * math.cos(t), oy + r * math.sin(t), z)) for t in thetas[:cols]]
                ring.append(ring[0] if full else self.bm.verts.new((ox + r * math.cos(thetas[-1]), oy + r * math.sin(thetas[-1]), z)))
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

    def transformed(self, matrix, build):
        """Chama `build()` e aplica `matrix` só aos vértices que ela criou."""
        self.bm.verts.ensure_lookup_table()
        n0 = len(self.bm.verts)
        build()
        self.bm.verts.ensure_lookup_table()
        bmesh.ops.transform(self.bm, matrix=matrix, verts=list(self.bm.verts)[n0:])

    def box_matrix(self, m, slot, panel=0.0):
        mi = self.slot(slot)
        geom = bmesh.ops.create_cube(self.bm, size=1.0, matrix=m, calc_uvs=False)
        for f in {f for v in geom["verts"] for f in v.link_faces}:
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
        front = [self.bm.verts.new(p + t) for p in base]
        back = [self.bm.verts.new(p - t) for p in base]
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
        f = self.bm.faces.new([self.bm.verts.new(c) for c in corners])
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
                row.append(self.bm.verts.new(p))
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
