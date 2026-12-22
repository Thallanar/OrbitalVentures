"""Gera as peças do Jacaré-açu, a nave da viagem a Marte (SM_JacareAcu_*), e exporta um FBX por peça em Intermediate/Art/.

    blender -b -P Tools/Art/build_jacareacu.py               # só os FBX
    blender -b -P Tools/Art/build_jacareacu.py -- --no-export --check=pecas,paineis     # só algumas conferências, para rodar em partes
    blender -b -P Tools/Art/build_jacareacu.py -- --review   # FBX e Intermediate/Art/Imagens/revisao/naves/jacare-acu/review_jacareacu_*.png (--shots=a,b escolhe)

Os módulos são desenhados no sistema da nave montada (z = 0 na traseira da cauda) e descem para a origem de cada um. Confere o encaixe de cada peça,
as junções entre os módulos, os motores girando, os painéis abrindo e seguindo o Sol, as travas da sela, a porta, a antena e o encaixe da barriga, cada
módulo nas costas da Capivara, ela presa em cada face, o Jabuti no porto da cabeça, o espaço do Teiú no dorso, e cada módulo dobrado na carenagem da Sucuri. Medidas em jacareacu_params.py; regras em
docs/Arte/ContratoDeModelagem.md, seção Jacaré-açu.
"""

import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artlib  # noqa: E402
import build_capivara as BC  # noqa: E402
import build_gaviao as GV  # noqa: E402
import build_hangar as B  # noqa: E402
import build_jabuti as BJ  # noqa: E402
import build_rocket_parts as G  # noqa: E402
import build_ship_concepts as SC  # noqa: E402
import build_sucuri as BU  # noqa: E402
import capivara_params as CP  # noqa: E402
import encaixe  # noqa: E402
import jabuti_params as JP  # noqa: E402
import jacareacu_params as P  # noqa: E402
import kestrel9_params as K  # noqa: E402
import ship_props as X  # noqa: E402
import sucuri_params as S  # noqa: E402
from build_kestrel9 import export  # noqa: E402
from lab_props import solid_lathe  # noqa: E402

OUT = B.OUT
PI, TAU = math.pi, 2 * math.pi
polar = X.polar
PROBLEMS = []
PLATES, WINDOWS = [], []        # o que já foi posto na pele, para a conferência de que nada atravessa uma placa da couraça
Tr = Matrix.Translation


def R(a, ax):
    return Matrix.Rotation(math.radians(a), 4, ax)


def at(z, t, off=0.0, scale=1.0):
    return Vector(P.point(z, t, off, scale))


def surf(z, t):
    """A matriz de um ponto da pele: +X para fora, +Y em volta, +Z para o focinho."""
    up = (at(z + 0.02, t) - at(z - 0.02, t)).normalized()
    around = (at(z, t + 0.004) - at(z, t - 0.004)).normalized()
    out = around.cross(up).normalized()
    m = Matrix((out, up.cross(out), up)).transposed().to_4x4()
    m.translation = at(z, t)
    return m


def flat(_):
    """O "raio do casco" para as peças do ship_props postas por surf(): a origem já está na pele."""
    return 0.0


def rail(p, pts, out, off=0.07, r=0.014):
    """O corrimão do ship_props, com um botão em cada ponta: o tubo dele é aberto, e de perto se via por dentro."""
    X.handrail(p, pts, out, off=off, r=r)
    tops = [Vector(q) + Vector(out(Vector(q))).normalized() * off for q in pts]
    for a, b in ((tops[0], tops[1]), (tops[-1], tops[-2])):
        d = (a - b).normalized()
        disc(p, a - d * 0.012, d, r * 1.5, 0.022, "Metal", 14)


def disc(p, base, d, r, h, slot, seg=28):
    """Um cilindro curto com as tampas de quina viva, da `base` para `d`."""
    d = Vector(d).normalized()
    p.transformed(Tr(base) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4(), lambda: solid_lathe(p, [(0.0, 0.0), (r, 0.0), (r, h * 0.8), (r * 0.9, h), (0.0, h)], slot, seg))


def sheet(p, rows, slot, out, smooth=True, panel=0.0):
    """Uma grade de pontos virada para `out` (um vetor)."""
    i, j = min(len(rows) // 2, len(rows) - 2), min(len(rows[0]) // 2, len(rows[0]) - 2)
    n = (Vector(rows[i][j + 1]) - Vector(rows[i][j])).cross(Vector(rows[i + 1][j]) - Vector(rows[i][j]))
    if n.dot(Vector(out)) < 0:
        rows = [list(r)[::-1] for r in rows]
    p.grid(rows, slot, [[(panel, 0.0)] * len(rows[0])] * len(rows), smooth)


def arcs(n, t0, t1, z=10.0):
    """n + 1 ângulos de t0 a t1 com passos iguais ao longo da pele: a superelipse aperta os pontos nos cantos."""
    m = 2000
    ts = [t0 + (t1 - t0) * k / m for k in range(m + 1)]
    s = [0.0]
    for a, b in zip(ts, ts[1:]):
        s.append(s[-1] + (at(z, a) - at(z, b)).length)
    out, i = [], 0
    for k in range(n + 1):
        want = s[-1] * k / n
        while i < m and s[i] < want - 1e-9:
            i += 1
        out.append(ts[i])
    return out


BELLY, BACK = arcs(P.TILE_COLS, -PI / 2, PI / 2), arcs(72, PI / 2, 3 * PI / 2)
FULL = arcs(144, 0.0, TAU)
BAY_T = (BELLY[P.TILE_COLS // 2 - P.BAY_COLS // 2], BELLY[P.TILE_COLS // 2 + P.BAY_COLS // 2])         # as bordas do vão da barriga, em volta


# --- O casco ---------------------------------------------------------------------------------------------------------------------------------------------

def tiles(p, z0, z1, cols, rng, gap=0.02):
    """Uma fileira de telhas da barriga, curvas como ela, entre as alturas z0 e z1."""
    d = (z1 - z0) * gap
    for ta, tb in cols:
        e = (tb - ta) * 0.025
        tt = [ta + e + (tb - ta - 2 * e) * k / 3 for k in range(4)]
        p.grid([[at(z, t, 0.014) for t in tt] for z in (z0 + d, (z0 + z1) / 2, z1 - d)], "GlossBlack", [[(rng.random(), 0.0)] * 4] * 3)


def hull(p, z0, z1, rng, bay):
    """A pele de um trecho: a barriga preta com as telhas, o dorso branco com as cavernas, as emendas e os rebites, e o friso entre os dois.
    `bay`: o meio do vão da barriga, que a pele e as telhas contornam."""
    rows = round((z1 - z0) / P.TILE_Z)
    n = 2 * rows
    zs = [z0 + (z1 - z0) * k / n for k in range(n + 1)]
    belly = arcs(52, -PI / 2, PI / 2)
    i0 = round((bay - z0) / P.TILE_Z) - P.BAY_ROWS // 2                      # a primeira fileira de telhas do vão
    i1, j0, j1 = i0 + P.BAY_ROWS, P.TILE_COLS - P.BAY_COLS, P.TILE_COLS + P.BAY_COLS
    for za, zb, ja, jb in ((0, 2 * i0, 0, 2 * P.TILE_COLS), (2 * i1, n, 0, 2 * P.TILE_COLS), (2 * i0, 2 * i1, 0, j0), (2 * i0, 2 * i1, j1, 2 * P.TILE_COLS)):
        p.grid([[at(z, t) for t in belly[ja:jb + 1]] for z in zs[za:zb + 1]], "Dark")
    p.grid([[at(z, t) for t in BACK] for z in zs], "GlossWhite")
    cols = list(zip(BELLY, BELLY[1:]))
    m0, m1 = P.TILE_COLS // 2 - P.BAY_COLS // 2, P.TILE_COLS // 2 + P.BAY_COLS // 2
    for i in range(rows):
        tiles(p, z0 + i * P.TILE_Z, z0 + (i + 1) * P.TILE_Z, cols[:m0] + cols[m1:] if i0 <= i < i1 else cols, rng)
    bay_well(p, bay)
    for s in (-1, 1):                            # o friso da junta entre a barriga e o dorso
        p.sweep([at(z, s * PI / 2, 0.004) for z in zs], [0.028] * len(zs), "Metal", sides=8, cap=True)
    ribs = [z for z in (z0 + 1.25 * k for k in range(1, 20)) if z < z1 - 0.5]
    arc = arcs(60, PI / 2 + 0.03, 3 * PI / 2 - 0.03)
    for z in ribs:                               # as emendas das cavernas, com os rebites dos dois lados
        p.sweep([at(z, t) for t in arc], [0.009] * len(arc), "Metal", sides=6)
        for t in arc[1:-1]:
            for d in (-0.035, 0.035):
                q = at(z + d, t)
                p.tube(q - surf(z, t).col[0].xyz * 0.003, q + surf(z, t).col[0].xyz * 0.005, 0.007, "Metal", 6, caps=True, smooth=False)
    marks = [z0 + 0.02, *ribs, z1 - 0.02]
    for j, (a, b) in enumerate(zip(marks, marks[1:])):       # as emendas ao comprido, desencontradas
        for k in range(8):
            t = arc[round(60 * (k + 0.35 + 0.4 * (j % 2)) / 8)]
            m = max(2, round((b - a) / 0.4) + 1)
            p.sweep([at(a + (b - a) * q / (m - 1), t) for q in range(m)], [0.006] * m, "Metal", sides=6)


def bay_well(p, zc):
    """O vão da barriga: as paredes, o fundo, as gavetas dos lados, para onde as portas correm por baixo do casco, e a coluna onde o anel desliza."""
    B0, hz = P.BOTTOM, P.BAY_ROWS * P.TILE_Z / 2
    ye = at(zc, BAY_T[1]).y
    out = ye + P.DOOR_SIDE + 0.03
    f, sh = B0 - P.BAY_DEPTH, B0 - P.BAY_SHELF
    p.quad([(f, -ye, zc - hz), (f, ye, zc - hz), (f, ye, zc + hz), (f, -ye, zc + hz)], "Metal", normal=(1, 0, 0))
    ts = [BAY_T[0] + (BAY_T[1] - BAY_T[0]) * k / 8 for k in range(9)]
    for s in (-1, 1):
        z = zc + s * hz
        sheet(p, [[(f, at(zc, t).y, z) for t in ts], [at(z, t) for t in ts]], "Body", (0, 0, -s), False)
        p.quad([(f, s * ye, zc - hz), (f, s * ye, zc + hz), (sh, s * ye, zc + hz), (sh, s * ye, zc - hz)], "Body", normal=(0, -s, 0))
        p.quad([(sh, s * ye, zc - hz), (sh, s * ye, zc + hz), (sh, s * out, zc + hz), (sh, s * out, zc - hz)], "Dark", normal=(1, 0, 0))          # a gaveta
        top = P.point(zc, angle_y(s * out))[0]
        p.quad([(sh, s * out, zc - hz), (sh, s * out, zc + hz), (top, s * out, zc + hz), (top, s * out, zc - hz)], "Dark", normal=(0, -s, 0))
        for e in (-1, 1):
            q = [(sh, s * (ye + (out - ye) * k / 6), zc + e * hz) for k in range(7)]
            sheet(p, [q, [P.point(zc + e * hz, angle_y(v[1])) for v in q]], "Dark", (0, 0, -e), False)
            p.box((sh + 0.010, s * (ye + out) / 2, zc + e * (hz - 0.05)), (0.022, out - ye, 0.05), "GlossSilver")                                  # os trilhos
        for dz in (-0.45, 0.0, 0.45):            # as luzes de dentro, e as nervuras das paredes
            p.box((sh - 0.10, s * (ye - 0.012), zc + dz), (0.05, 0.028, 0.20), "LightPanel")
        for dz in (-0.62, 0.62):
            p.box(((f + sh) / 2, s * (ye - 0.02), zc + dz), (sh - f, 0.045, 0.06), "Metal")
    r, h = P.RING_R[0] - 0.012, P.BAY_DEPTH + P.RING_IN - 0.015
    p.transformed(Tr((f, 0, zc)) @ R(90, "Y"), lambda: (solid_lathe(p, [(0.0, -0.01), (r, -0.01), (r, h), (r - 0.07, h), (r - 0.10, h - 0.05), (0.0, h - 0.05)], "GlossSilver", 72),
                                                        solid_lathe(p, [(0.0, h - 0.055), (0.22, h - 0.055), (0.20, h - 0.02), (0.0, h - 0.015)], "GlossWhite", 40),
                                                        [p.tube(polar(0.33, TAU * k / 8, h - 0.06), polar(0.33, TAU * k / 8, h - 0.035), 0.018, "Dark", 6, caps=True, smooth=False) for k in range(8)]))


def angle_y(y):
    """O ângulo t da barriga reta em que a pele tem esse y."""
    return math.asin(math.copysign((abs(y) / P.HALF) ** (P.POWER / 2), y))


def plate(p, z, t, dz, dt, h, slot, kind, rng):
    """Uma placa da couraça, curva como a pele: a aba parafusada, o corpo chanfrado e o topo. `kind`: "agua" (um tanque, com o bocal e a etiqueta),
    "radiador" (com as aletas) ou "escudo"."""
    PLATES.append((z, t, dz, dt))
    Q = lambda u, v, off, k=1.0: at(z + dz * v * k, t + dt * u * k, off)  # noqa: E731
    m = 12
    line = [-1 + 2 * i / m for i in range(m + 1)]
    out = surf(z, t).col[0].xyz
    rings = ((1.0, -0.02), (1.0, 0.045), (0.90, 0.045), (0.76, h - 0.03), (0.70, h))
    for (k0, h0), (k1, h1), s in zip(rings, rings[1:], ("Metal", "Metal", slot, slot)):
        for side in range(4):
            f = {0: lambda w: (w, -1), 1: lambda w: (1, w), 2: lambda w: (w, 1), 3: lambda w: (-1, w)}[side]
            c = f(0)
            away = (Q(c[0], c[1], 0.0) - Q(0, 0, 0.0)).normalized() + out * 0.6
            sheet(p, [[Q(*f(w), h0, k0) for w in line], [Q(*f(w), h1, k1) for w in line]], s, away, True, rng.random() * 0.4)
    sheet(p, [[Q(u, v, h, 0.70) for u in line] for v in line], slot, out, True, rng.random() * 0.5)
    for u, v in [(u, v) for v in (-0.95, 0.95) for u in (-0.84, -0.50, -0.20, 0.20, 0.50, 0.84)] + [(u, v) for u in (-0.95, 0.95) for v in (-0.6, 0.0, 0.6)]:
        q = Q(u, v, 0.045)
        p.tube(q - out * 0.006, q + out * 0.014, 0.017, "Dark", 6, caps=True, smooth=False)
    M = surf(z, t)
    if kind == "agua":                           # o bocal de encher, a etiqueta azul e a alça
        c = Q(0.25, 0.30, h)
        p.tube(c - out * 0.02, c + out * 0.035, 0.07, "Metal", 20, caps=True)
        p.tube(c + out * 0.03, c + out * 0.055, 0.045, "Livery", 16, caps=True)
        sheet(p, [[Q(u, v, h + 0.004) for u in (-0.35, -0.2, -0.05)] for v in (0.20, 0.30, 0.40)], "Livery", out)
        rail(p, [Q(u, -0.32, h - 0.004) for u in (-0.36, 0.0, 0.36)], lambda _: out, off=0.06, r=0.012)
    elif kind == "radiador":                     # as aletas ao comprido e os dois coletores
        for u in [-0.58 + 1.16 * k / 8 for k in range(9)]:
            p.sweep([Q(u, v, h + 0.010) for v in (-0.58, 0.0, 0.58)], [0.014] * 3, "GlossWhite", sides=6, cap=True)
        for v in (-0.60, 0.60):
            p.sweep([Q(u, v, h + 0.008) for u in (-0.62, -0.3, 0.0, 0.3, 0.62)], [0.020] * 5, "GlossSilver", sides=8, cap=True)
    return M


def pipes(p, zs, t, off=0.030):
    """O cano que corre pela pele entre as placas de uma fileira, com uma braçadeira em cada vão."""
    n = max(2, round((zs[-1] - zs[0]) / 0.5))
    p.sweep([at(zs[0] + (zs[-1] - zs[0]) * k / n, t, off) for k in range(n + 1)], [0.030] * (n + 1), "GlossSilver", sides=10, cap=True)


CREST_T, ROWS = 0.17, ((0.52, 0.19, 0.27, 0.72), (1.02, 0.155, 0.17, 0.70))       # a crista: meia largura; as fileiras: ângulo, meia largura, altura, meio comprimento


def armor(p, zs, kind, rng, skip=(99.0, 99.0), extra=True):
    """A couraça de um trecho: a crista do meio, as duas fileiras de cada lado e o cano que as liga."""
    for k, z in enumerate(zs):
        if not (skip[0] < z + 0.75 and z - 0.75 < skip[1]):
            plate(p, z, PI, 0.75, CREST_T, 0.42 if k % 2 else 0.34, "Accent" if k % 3 == 0 else "GlossWhite", "escudo" if k % 3 == 0 else kind, rng)
        for s in (-1, 1):
            for t, dt, h, dz in ROWS if extra else ():
                plate(p, z, PI + s * t, dz, dt, h, "Body" if t > 0.9 and k % 2 else "GlossWhite", kind, rng)
    if extra:
        for s in (-1, 1):
            for t, *_ in ROWS:
                pipes(p, (zs[0] - 0.60, zs[-1] + 0.60), PI + s * t)


def rails(p, zs):
    """Os corrimãos dos dois lados da crista, por onde se anda do lado de fora."""
    for s in (-1, 1):
        t = PI + s * 0.248
        p_out = surf(sum(zs) / len(zs), t).col[0].xyz
        rail(p, [at(z, t, 0.0) for z in zs], lambda _: p_out, off=0.09, r=0.016)


def stripe(p, z0, z1):
    """A faixa da empresa, no alto do lado, entre a couraça e os painéis."""
    n = max(2, round((z1 - z0) / 0.5))
    for s in (-1, 1):
        for a, b, slot in ((1.255, 1.335, "Livery"), (1.342, 1.362, "Accent")):
            sheet(p, [[at(z0 + (z1 - z0) * k / n, PI + s * (a + (b - a) * q / 3), 0.012) for q in range(4)] for k in range(n + 1)], slot, (0, -s, 0))


def dock_at(p, z, way):
    """O encaixe de uma face: `way` +1 olha para o focinho, e −1 para a cauda, girado para as pétalas dos dois se cruzarem."""
    p.transformed(Tr((P.FACE_X, 0.0, z)) @ (Matrix() if way > 0 else R(180, "Y")), lambda: X.dock(p, 0.0, P.DOCK_R))


def face(p, z, way, rng):
    """Uma face de acoplamento, no plano z: a borda que toca a do outro módulo, a parede do rebaixo, o fundo com as nervuras, o encaixe no meio, as
    linhas que passam de um módulo ao outro e as travas do lado de fora, só no dorso (na barriga elas queimariam)."""
    zi = z - way * P.RECESS
    up = Vector((0, 0, way))
    for t0, t1 in zip(FULL, FULL[1:]):           # a borda, com a junta de vedação no meio, e a parede do rebaixo
        a, b = at(z, t0), at(z, t1)
        c, d = at(z, t0, 0.0, P.RIM), at(z, t1, 0.0, P.RIM)
        p.quad([a, b, d, c], "Metal", normal=up)
        e, f = Vector((c.x, c.y, zi)), Vector((d.x, d.y, zi))
        p.quad([c, d, f, e], "Body", normal=-(c + d))
        p.quad([e, f, Vector((P.FACE_X, 0, zi))], "Dark", normal=up)
    dock_at(p, zi, way)
    c = Vector((P.FACE_X, 0, zi))
    for k in range(12):                          # as nervuras do fundo, do colar do encaixe até a parede
        t = TAU * (k + 0.5) / 12
        d = Vector((math.cos(t), math.sin(t), 0))
        far = next(q for q in (r / 50 for r in range(40, 220)) if (lambda v: (abs(v.x) / (P.BOTTOM if v.x > 0 else P.TOP)) ** P.POWER + (abs(v.y) / P.HALF) ** P.POWER > (P.RIM - 0.01) ** P.POWER)(c + d * q))
        if all(abs((c + d * r).y - y) > 0.34 or abs((c + d * r).x - P.FACE_X) > 0.34 for y, _ in P.COUPLINGS for r in (1.4, 1.6, 1.8, 2.0)):
            p.beam(c + d * 0.72 + up * 0.03, c + d * far + up * 0.03, 0.09, "Metal", height=0.08, up=up)
    for y, slot in P.COUPLINGS:                  # as linhas entre os módulos: as duas pontas se tocam no plano da junção
        q = Vector((P.FACE_X, y, zi))
        disc(p, q - up * 0.01, up, 0.24, 0.07, "Metal", 36)
        disc(p, q + up * 0.05, up, 0.15, P.RECESS - 0.05, slot, 36)
        for k in range(8):
            a = TAU * k / 8
            p.tube(q + Vector((0.20 * math.cos(a), 0.20 * math.sin(a), 0)) + up * 0.055, q + Vector((0.20 * math.cos(a), 0.20 * math.sin(a), 0)) + up * 0.085, 0.016, "Dark", 6, caps=True, smooth=False)
    for t in LATCH_T:                            # as travas da junção: meia caixa em cada módulo
        m = surf(z - way * 0.30, t)
        p.transformed(m, lambda: (p.box((0.03, 0, 0.13 * way), (0.12, 0.26, 0.34), "Accent" if way > 0 else "Metal"), p.box((0.095, 0, 0.13 * way), (0.012, 0.16, 0.22), "Dark")))


LATCH_T = tuple(PI + s * a for s in (-1, 1) for a in (0.245, 0.78, 1.21, 1.45))


# --- A cauda -------------------------------------------------------------------------------------------------------------------------------------------------

def stern(p):
    """A traseira: a borda, a parede do vão, a placa dos motores com os anéis e as linhas de propelente, e os parafusos da separação."""
    zp, k = P.PLATE_Z, 0.90
    down = Vector((0, 0, -1))
    for t0, t1 in zip(FULL, FULL[1:]):
        a, b, c, d = at(0, t0), at(0, t1), at(0, t0, 0, k), at(0, t1, 0, k)
        p.quad([a, b, d, c], "Metal", normal=down)
        e, f = Vector((c.x, c.y, zp)), Vector((d.x, d.y, zp))
        p.quad([c, d, f, e], "Body", normal=-(c + d))
        p.quad([e, f, Vector((P.ENGINE_X, 0, zp))], "Dark", normal=down)
    for y in P.ENGINE_Y:
        c = Vector((P.ENGINE_X, y, zp))
        p.transformed(Tr(c), lambda: solid_lathe(p, [(0.0, P.GIMBAL_Z - zp - 0.02), (0.25, P.GIMBAL_Z - zp - 0.02), (0.36, -0.03), (0.36, 0.02), (0.0, 0.02)], "Metal", 40))
        for s in (-1, 1):
            q = c + Vector((s * 0.74, 0.0, 0.01))
            disc(p, q, down, 0.12, 0.04, "Metal", 24)
            disc(p, q, down, 0.075, 0.09, "GlossSilver" if s > 0 else "Accent", 24)
    for y in (-0.71, 0.71):                      # as vigas da estrutura de empuxo, entre os motores
        p.beam((-1.62, y, zp - 0.03), (1.10, y, zp - 0.03), 0.09, "Metal", height=0.08, up=down)
    for s in (-1, 1):
        p.beam((P.ENGINE_X + s * 1.02, -1.85, zp - 0.025), (P.ENGINE_X + s * 1.02, 1.85, zp - 0.025), 0.07, "Metal", height=0.06, up=down)
    for t in FULL[::6]:
        q = at(0.05, t)
        n = surf(0.05, t).col[0].xyz
        p.tube(q - n * 0.01, q + n * 0.022, 0.016, "Dark", 6, caps=True, smooth=False)


def shoulder(p, z):
    """Os ombros dos painéis: a base no casco e o tambor onde o braço gira."""
    for s in (-1, 1):
        y = P.side_y(z, P.WING_X)
        M = Tr((P.WING_X, s * y, z)) @ R(90 * s, "Z")
        p.transformed(M, lambda: (p.box((-0.005, 0, 0), (0.08, 0.80, 0.62), "Metal"),
                                  p.tube((-0.05, 0, 0), (0.05, 0, 0), 0.19, "Accent", 36, caps=True), p.tube((0.04, 0, 0), (0.065, 0, 0), 0.13, "Metal", 30, caps=True),
                                  [p.tube((0.030, 0.33 * a, 0.24 * b), (0.050, 0.33 * a, 0.24 * b), 0.018, "Dark", 6, caps=True, smooth=False) for a in (-1, 1) for b in (-1, 1)]))
        for dz in (-1.10, -1.95, -2.70):         # os batentes onde a pilha dobrada encosta, com a borracha
            x = P.WING_X - 0.30                  # do lado do dorso: na barriga ficam as telhas
            top, low = P.side_y(z + dz, P.WING_X) + 0.105, P.side_y(z + dz, x)
            p.box((x, s * (top + low - 0.05) / 2, z + dz), (0.16, top - low + 0.03, 0.16), "Metal")
            p.box((x, s * (top - 0.005), z + dz), (0.12, 0.02, 0.12), "Dark")


def fill_port(p, z, s):
    """O engate de abastecimento, no lado da cauda: por ele o Jacaré recebe metano e oxigênio em órbita."""
    p.transformed(surf(z, PI / 2 * s + s * 0.092), lambda: (
        p.box((0.01, 0, 0), (0.10, 0.76, 0.70), "Metal"), p.box((0.063, 0, 0), (0.01, 0.66, 0.58), "Dark"),
        [(p.tube((0.05, y, 0), (0.18, y, 0), 0.12, slot, 24, caps=True), p.tube((0.18, y, 0), (0.21, y, 0), 0.10, "Dark", 24, caps=True)) for y, slot in ((-0.17, "GlossSilver"), (0.17, "Accent"))],
        p.box((0.070, 0, 0.27), (0.01, 0.50, 0.05), "Livery")))


def pods(p, z, ts, k=1.6):
    for t in ts:
        p.transformed(surf(z, t) @ Tr((-0.012 * k, 0, 0)), lambda: X.rcs(p, flat, 0.0, 0.0, k))


def tail(p):
    rng = B.seeded("jacareacu-cauda")
    z0, z1 = P.MODULES["Tail"]
    hull(p, z0, z1, rng, P.BAY_Z["Tail"])
    stern(p)
    face(p, z1, 1, rng)
    for k, z in enumerate((3.55, 4.45, 5.35)):   # a cauda do jacaré: a crista dupla, que vira uma só mais à frente
        for s in (-1, 1):
            plate(p, z, PI + s * 0.17, 0.38, 0.13, 0.24 + 0.05 * k, "GlossWhite", "escudo", rng)
    armor(p, [6.75 + 1.68 * k for k in range(5)], "radiador", rng)
    rails(p, (6.1, 8.4, 10.9, 13.9))
    stripe(p, 5.6, 14.5)
    shoulder(p, P.WING_Z["Tail"])
    fill_port(p, 12.6, 1)
    fill_port(p, 12.6, -1)
    pods(p, 1.5, [PI + s * a for s in (-1, 1) for a in (0.62, 1.32)])
    for s in (-1, 1):                            # os respiros dos tanques
        for z in (2.6, 5.4):
            p.transformed(surf(z, PI + s * 1.12) @ Tr((-0.01, 0, 0)), lambda: X.vent(p, flat, 0.0, 0.0, "Accent" if z < 4 else "Livery"))
    x = -P.section(P.ANTENNA_Z)[1]               # o mastro da antena
    p.tube((x + 0.12, 0, P.ANTENNA_Z), (x - P.ANTENNA_MAST + 0.07, 0, P.ANTENNA_Z), 0.075, "Metal", 24, caps=True)
    p.tube((x + 0.12, 0, P.ANTENNA_Z), (x - 0.08, 0, P.ANTENNA_Z), 0.17, "Accent", 32, caps=True)
    for a in range(4):
        d = Vector((0, math.cos(PI / 4 + PI / 2 * a), math.sin(PI / 4 + PI / 2 * a)))
        c = Vector((0, 0, P.ANTENNA_Z)) + d * 0.42
        p.beam((-P.section(c.z)[1] + 0.03, c.y, c.z), Vector((x - 0.30, 0, P.ANTENNA_Z)) + d * 0.05, 0.04, "Metal")


# --- O meio ------------------------------------------------------------------------------------------------------------------------------------------------------

def saddle(p):
    """A sela do Teiú: a placa sobre os pés, o encaixe no meio com o túnel até a habitação, os garfos das travas e as luzes do encontro."""
    w, L, t = P.SADDLE
    zc, xt = P.SADDLE_Z, -P.SADDLE_TOP
    p.box((xt + t / 2, 0, zc), (t, w, L), "Metal")
    p.box((xt - 0.001, 0, zc), (0.004, w - 0.30, L - 0.30), "Dark")
    p.tube((xt + t - 0.01, 0, zc), (-P.TOP + 0.10, 0, zc), 0.66, "Body", 56, caps=True)         # o túnel da tripulação
    for z in (0.18, 0.30):
        p.tube((xt + z, 0, zc), (xt + z + 0.03, 0, zc), 0.68, "Metal", 56, caps=True)
    for y in (-1.02, 1.02):
        for dz in (-1.62, -0.90, 0.90, 1.62):    # os pés, até a pele curva
            x = P.back_x(zc + dz, y)
            p.box(((xt + t + x) / 2 + 0.02, y, zc + dz), (x - xt - t + 0.08, 0.15, 0.15), "Metal")
        for a, b in ((-1.62, -0.90), (0.90, 1.62)):                                              # as diagonais entre os pés
            p.beam((xt + t + 0.02, y, zc + a), (P.back_x(zc + b, y) - 0.02, y, zc + b), 0.06, "Metal")
    for y in (-P.LATCH_Y, P.LATCH_Y):            # os garfos onde cada trava gira
        for dz in (-P.LATCH_DZ, P.LATCH_DZ):
            s = math.copysign(1, y)
            p.box((xt + 0.13, y - s * 0.16, zc + dz), (0.14, 0.06, 0.40), "Metal")
            for e in (-0.135, 0.135):
                p.box((xt + 0.02, y - s * 0.05, zc + dz + e), (0.20, 0.24, 0.05), "Accent")
            p.tube((xt + 0.02, y, zc + dz - 0.165), (xt + 0.02, y, zc + dz + 0.165), 0.025, "GlossSilver", 12, caps=True)
    for y, dz in ((-0.95, 0.0), (0.95, 0.0), (0.0, -1.55), (0.0, 1.55)):
        p.box((xt - 0.008, y, zc + dz), (0.02, 0.12 if y else 0.34, 0.34 if y else 0.12), "LightPanel")
    p.box((xt - 0.04, 0.62, zc - 1.05), (0.10, 0.44, 0.30), "GlossWhite")                       # o engate de força, dados e propelente do Teiú
    for k in range(3):
        p.tube((xt - 0.08, 0.49 + 0.13 * k, zc - 1.05), (xt - 0.105, 0.49 + 0.13 * k, zc - 1.05), 0.035, ("Accent", "Livery", "Dark")[k], 12, caps=True)
    p.transformed(Tr((xt, 0, zc)) @ R(-90, "Y"), lambda: X.dock(p, 0.0, P.DOCK_R))


def mid(p):
    rng = B.seeded("jacareacu-meio")
    z0, z1 = P.MODULES["Mid"]
    hull(p, z0, z1, rng, P.BAY_Z["Mid"])
    face(p, z0, -1, rng)
    face(p, z1, 1, rng)
    armor(p, [16.25 + 1.68 * k for k in range(8)], "agua", rng, P.CREST_GAP)
    rails(p, (15.8, 18.2, 20.6, 22.4))
    rails(p, (26.8, 28.0, 29.2))
    stripe(p, 15.5, 29.5)
    saddle(p)
    shoulder(p, P.WING_Z["Mid"])
    for s in (-1, 1):                            # as vigias da habitação, no lado, abaixo da faixa, e os respiros
        for z in (22.6, 24.0):
            port_window(p, z, PI / 2 * s + s * 0.10, 0.21)
        p.transformed(surf(17.2, PI / 2 * s + s * 0.14) @ Tr((-0.01, 0, 0)), lambda: X.vent(p, flat, 0.0, 0.0, "Livery"))


# --- A cabeça ------------------------------------------------------------------------------------------------------------------------------------------------

def port_window(p, z, t, r):
    """Uma janela, virada para fora da pele, com o aro, os parafusos e o vidro recuado."""
    WINDOWS.append((z, t, r))
    M = surf(z, t)
    lift = max((M.inverted() @ at(z + r * 1.3 * math.cos(a), t + 0.0)).x for a in (0, PI))
    lift = max([lift, 0.0] + [(M.inverted() @ at(z, t + e)).x for e in (-0.03, 0.03)]) + 0.02
    p.transformed(M @ Tr((lift, 0, 0)) @ R(90, "Y"), lambda: (
        solid_lathe(p, [(r * 1.34, -0.16), (r * 1.34, 0.030), (r * 1.26, 0.044), (r * 1.05, 0.044), (r, 0.016)], "Metal", 40), p.lathe([(r, 0.016), (r * 0.94, 0.006)], "Dark", 40),
        p.lathe([(r * 0.94, 0.006), (r * 0.5, 0.014), (0.0, 0.017)], "Glass", 40),
        [p.tube(polar(r * 1.16, TAU * k / 12, 0.040), polar(r * 1.16, TAU * k / 12, 0.054), 0.012, "Dark", 6, caps=True, smooth=False) for k in range(12)]))


def eyes(p):
    """Os olhos: as duas cúpulas de observação no alto da cabeça, com a pálpebra, a moldura e as nervuras."""
    r = P.EYE_R
    for s in (-1, 1):
        c = at(P.EYE_Z, PI + s * P.EYE_T, -0.03)
        def build():
            solid_lathe(p, [(0.0, -0.75), (r * 1.10, -0.75), (r * 1.10, 0.10), (r, 0.16), (r, 0.24), (r * 0.95, 0.24)], "GlossWhite", 56)
            solid_lathe(p, [(r * 1.02, 0.15), (r * 1.06, 0.17), (r * 1.06, 0.22), (r * 1.0, 0.24)], "Metal", 56)
            dome = [(r * 0.96 * math.cos(a), 0.22 + r * 0.80 * math.sin(a)) for a in (PI / 2 * k / 12 for k in range(13))]
            p.lathe(dome, "Glass", 56)
            for q in range(6):
                p.sweep([polar(d + 0.004, TAU * q / 6, h) for d, h in dome[:-2]], [0.026] * 11, "Metal", sides=8)
            solid_lathe(p, [(0.0, dome[-1][1] - 0.03), (0.17, dome[-1][1] - 0.06), (0.17, dome[-1][1] + 0.01), (0.0, dome[-1][1] + 0.03)], "Metal", 28)
        p.transformed(Tr(c) @ R(-90, "Y"), build)


def top_port(p):
    """O porto do dorso: o colar que sai do casco inclinado, com o encaixe em cima, as luzes e os corrimãos."""
    x, z = -P.section(P.PORT_Z)[1] - P.PORT_H, P.PORT_Z
    def build():
        solid_lathe(p, [(0.0, -0.80), (0.90, -0.80), (0.90, -0.14), (0.82, 0.0), (0.0, 0.0)], "GlossWhite", 64)
        solid_lathe(p, [(0.89, -0.22), (0.925, -0.20), (0.925, -0.15), (0.89, -0.13)], "Accent", 64)
        for k in range(4):
            q = polar(0.775, PI / 4 + PI / 2 * k, 0.006)
            p.tube((q[0], q[1], -0.01), (q[0], q[1], 0.02), 0.045, "LightPanel", 14, caps=True)
        X.dock(p, 0.0, P.DOCK_R)
    p.transformed(Tr((x, 0, z)) @ R(-90, "Y"), build)


def hatch_mount(p):
    """A moldura da câmara de ar, com o fundo e a porta de dentro, as juntas da dobradiça e os corrimãos dos lados."""
    c, a = P.hatch_frame()
    w, h = P.HATCH
    d = P.HATCH_LIFT
    def build():
        for s in (-1, 1):
            p.box((d / 2 - 0.09, s * (w / 2 + 0.05), 0), (d + 0.18, 0.10, h + 0.20), "Accent")
            p.box((d / 2 - 0.09, 0, s * (h / 2 + 0.05)), (d + 0.18, w, 0.10), "Accent")
        p.box((-0.06, 0, 0), (0.18, w, h), "Dark")
        p.box((0.034, 0, 0), (0.016, w * 0.80, h * 0.84), "GlossWhite")                       # a porta de dentro
        p.box((0.044, 0, h * 0.20), (0.010, 0.26, 0.26), "LightPanel")
        p.beam((0.050, -0.22, -0.15), (0.050, 0.22, -0.15), 0.035, "Metal", height=0.02)
        for z in (-0.42, 0.42):                  # as juntas da dobradiça, na moldura
            p.box((d + 0.01, -w / 2 - 0.05, z), (0.05, 0.09, 0.10), "Metal")
            p.tube((d + 0.035, -w / 2 - 0.05, z - 0.05), (d + 0.035, -w / 2 - 0.05, z + 0.05), 0.026, "GlossSilver", 14, caps=True)
        for z in (-0.86, 0.86):
            q = [(-0.02, y, z) for y in (-0.40, 0.40)]
            rail(p, q, lambda _: Vector((1, 0, 0)), off=0.12, r=0.016)
    p.transformed(Tr(c) @ R(a, "Z"), build)


def head(p):
    rng = B.seeded("jacareacu-cabeca")
    z0, z1 = P.MODULES["Head"]
    hull(p, z0, z1, rng, P.BAY_Z["Head"])
    ts = FULL                                    # a ponta do focinho, arredondada
    prof = [(math.cos(a), z1 + P.TIP * math.sin(a)) for a in (PI / 2 * k / 8 for k in range(9))]
    for (k0, h0), (k1, h1) in zip(prof, prof[1:]):
        for t0, t1 in zip(ts, ts[1:]):
            q = [Vector((*at(z1, t, 0.0, max(k, 1e-4)).xy, h)) for t, k, h in ((t0, k0, h0), (t1, k0, h0), (t1, k1, h1), (t0, k1, h1))]
            f = p.quad(q if k1 > 1e-3 else q[:3], "GlossBlack", normal=(q[0].x, q[0].y, 0.5))
            f.smooth = True
    face(p, z0, -1, rng)
    plate(p, 31.05, PI, 0.55, CREST_T, 0.36, "Accent", "escudo", rng)
    for s in (-1, 1):
        plate(p, 31.05, PI + s * 0.52, 0.50, 0.19, 0.25, "GlossWhite", "agua", rng)
        for z in P.WINDOWS_Z:
            port_window(p, z, PI / 2 * s + s * 0.52, 0.27)
        t = PI + s * 0.62                        # as narinas: os jatos da ponta
        p.transformed(surf(41.0, t) @ Tr((-0.012, 0, 0)), lambda: X.rcs(p, flat, 0.0, 0.0, 1.1))
        p.transformed(surf(39.3, PI / 2 * s + s * 0.30) @ Tr((-0.015, 0, 0)), lambda: X.rcs(p, flat, 0.0, 0.0, 1.3))
        for z in (37.3, 37.75):                  # os faróis, embaixo dos olhos
            p.transformed(surf(z, PI + s * 0.66), lambda: (p.box((0.01, 0, 0), (0.12, 0.30, 0.22), "Metal"), p.box((0.073, 0, 0), (0.008, 0.24, 0.16), "LightPanel")))
        o = surf(38.9, PI + s * 0.10).col[0].xyz
        rail(p, [at(z, PI + s * 0.22) for z in (37.4, 38.6, 39.8)], lambda _: o, off=0.08, r=0.016)
    eyes(p)
    top_port(p)
    hatch_mount(p)


# --- As peças que se movem -----------------------------------------------------------------------------------------------------------------------------------------

def engine(p):
    X.engine(p, P.ENGINE[0], P.ENGINE[1], (0.0, 0.0, 0.0), 4, True)


def wing_arm(p):
    """O braço do painel: o tambor que gira na ponta do ombro, as duas forquilhas e o pino da primeira dobradiça. O pivô é a dobradiça, com +X para fora."""
    back, w = P.WING_OUT - 0.065, P.PANEL_W
    p.tube((-back, 0, 0), (-0.062, 0, 0), 0.115, "GlossSilver", 32, caps=True)
    p.beam((-0.074, -w * 0.45, 0), (-0.074, w * 0.45, 0), 0.026, "Metal", height=0.10)
    for y in (-w * 0.44, -w * 0.20, w * 0.20, w * 0.44):
        p.box((-0.034, y, 0), (0.068, 0.035, 0.024), "Metal")
    p.tube((0, -w * 0.455, 0), (0, w * 0.455, 0), 0.0115, "GlossSilver", 14, caps=True)


def panel(k):
    return lambda p: X.leaf_panel(p, B.seeded(f"jacareacu{k}"), P.PANEL_W, P.PANEL_L, P.PANEL_GAP, P.PANEL_MID[k], P.PANEL_PIN.get(k))


def latch(p):
    """Uma trava da sela: o olhal no pino (eixo Z), a haste para +X e a cabeça em T, que segura a borda do casco do Teiú."""
    H = P.LATCH_H
    p.tube((0, 0, -0.105), (0, 0, 0.105), 0.055, "Metal", 24, caps=True)
    p.box((H / 2, 0, 0), (H - 0.04, 0.085, 0.17), "Accent")
    for z in (-0.089, 0.089):
        p.box((H / 2, 0, z), (H - 0.16, 0.05, 0.010), "Metal")
    p.box((H - 0.05, 0, 0), (0.10, 0.30, 0.20), "Metal")
    for s in (-1, 1):
        p.box((H - 0.112, s * 0.105, 0), (0.028, 0.08, 0.17), "Dark")             # as borrachas, por baixo do T


def hatch(p):
    """A porta da câmara de ar: a dobradiça na origem (eixo Z), e a tampa para +Y."""
    w, h = P.HATCH
    x = -0.035
    p.box((x + 0.030, 0.05 + w / 2, 0), (0.055, w + 0.06, h + 0.06), "GlossWhite")
    p.box((x + 0.0625, 0.05 + w / 2, 0), (0.012, w - 0.12, h - 0.14), "Body")
    for z in (-0.42, 0.42):
        for d in (-0.075, 0.075):
            p.tube((0, 0, z + d - 0.02), (0, 0, z + d + 0.02), 0.024, "Accent", 14, caps=True)
            p.box((0.018, 0.08, z + d), (0.022, 0.16, 0.04), "Metal")
    p.transformed(Tr((x + 0.068, 0.05 + w / 2, h * 0.20)) @ R(90, "Y"), lambda: (solid_lathe(p, [(0.17, -0.01), (0.17, 0.020), (0.13, 0.020), (0.13, 0.006)], "Metal", 32), p.lathe([(0.13, 0.006), (0.0, 0.010)], "Glass", 32)))
    c = Vector((x + 0.068, 0.05 + w * 0.70, -h * 0.18))        # o volante que a tranca
    p.tube(c - Vector((0.01, 0, 0)), c + Vector((0.05, 0, 0)), 0.03, "Metal", 14, caps=True)
    p.sweep([c + Vector((0.05, 0.11 * math.cos(a), 0.11 * math.sin(a))) for a in (TAU * k / 24 for k in range(25))], [0.013] * 25, "Accent", sides=8)
    for k in range(3):
        a = PI * k / 3
        d = Vector((0, 0.11 * math.cos(a), 0.11 * math.sin(a)))
        p.tube(c + Vector((0.05, 0, 0)) - d, c + Vector((0.05, 0, 0)) + d, 0.010, "Accent", 8)


def antenna(p):
    """A antena de Marte: a junta que gira em volta do mastro (eixo X local), o cotovelo e o prato, que olha 55° para o lado do +Z."""
    p.tube((-0.07, 0, 0), (0.09, 0, 0), 0.105, "Accent", 32, caps=True)
    p.tube((0.06, 0, 0), (0.24, 0, 0), 0.055, "Metal", 20, caps=True)
    p.tube((0.24, -0.10, 0), (0.24, 0.10, 0), 0.075, "Metal", 24, caps=True)
    X.dish(p, Tr((0.24, 0, 0)) @ R(35, "Y") @ Tr((0, 0, 0.42)), P.ANTENNA_DISH, 0.42)


def belly_door(s):
    """Uma porta do vão da barriga, do lado `s` (±Y): a chapa curva com as telhas por fora, rentes às do casco, e as nervuras e os patins por dentro. A
    origem é o meio do vão, na pele."""
    def build(p):
        zc, hz = 10.0, P.BAY_ROWS * P.TILE_Z / 2
        rng = B.seeded(f"porta-barriga{s}")
        t0, t1 = sorted((0.0, BAY_T[1] if s > 0 else BAY_T[0]))
        e = (t1 - t0) * 0.004
        ts = [t0 + e + (t1 - t0 - 2 * e) * k / 8 for k in range(9)]
        za, zb = zc - hz + 0.008, zc + hz - 0.008
        face_ = lambda off: [[at(z, t, off) for t in ts] for z in (za, zc, zb)]  # noqa: E731
        sheet(p, face_(0.0), "Dark", (1, 0, 0))
        sheet(p, face_(-0.045), "Metal", (-1, 0, 0))
        for z, w in ((za, -1), (zb, 1)):
            sheet(p, [[at(z, t, 0.0) for t in ts], [at(z, t, -0.045) for t in ts]], "Dark", (0, 0, w), False)
        for t, w in ((ts[0], -1), (ts[-1], 1)):
            p.quad([at(za, t), at(zb, t), at(zb, t, -0.045), at(za, t, -0.045)], "Dark", normal=(0, w, 0))
        cols = [c for c in zip(BELLY, BELLY[1:]) if t0 - 1e-6 <= c[0] and c[1] <= t1 + 1e-6]
        for i in range(P.BAY_ROWS):
            tiles(p, zc - hz + i * P.TILE_Z, zc - hz + (i + 1) * P.TILE_Z, cols, rng)
        for z in (zc - 0.45, zc, zc + 0.45):     # as nervuras de dentro
            p.sweep([at(z, t, -0.045) for t in ts], [0.012] * 9, "Metal", sides=8, cap=True)
        for v in p.bm.verts:
            v.co -= Vector((P.BOTTOM, 0, zc))
    return build


def belly_ring(p):
    """O anel da barriga, que sai do vão e assenta na junta do berço da Capivara: a face com os ganchos, a guia por dentro e a saia que desliza na coluna.
    A origem é o plano da face."""
    a, b = P.RING_R
    def build():
        solid_lathe(p, [(a, -P.RING_H), (b - 0.03, -P.RING_H), (b - 0.03, -0.12), (b, -0.10), (b, 0.0), (0.92 * P.DOCK_R, 0.0), (a, 0.0)], "Metal", 96)       # o ponto do meio fica na junta do berço
        p.lathe([(a, 0.0), (a, -P.RING_H)], "GlossSilver", 96)
        solid_lathe(p, [(b - 0.002, -0.075), (b + 0.010, -0.070), (b + 0.010, -0.045), (b - 0.002, -0.040)], "Accent", 96)
        solid_lathe(p, [(b - 0.032, -0.30), (b - 0.020, -0.30), (b - 0.020, -0.27), (b - 0.032, -0.27)], "Accent", 96)
        for k in range(12):                      # os ganchos, por fora
            q = polar(b + 0.008, TAU * (k + 0.5) / 12, -0.020)
            p.box(q, (0.035, 0.06, 0.036), "Dark" if k % 2 else "GlossSilver", rotation_z=TAU * (k + 0.5) / 12)
        for k in range(6):                       # as cremalheiras que o empurram, na saia
            t = TAU * k / 6
            p.beam(polar(b - 0.026, t, -P.RING_H + 0.02), polar(b - 0.026, t, -0.13), 0.05, "GlossSilver", height=0.018, up=(math.cos(t), math.sin(t), 0))
    p.transformed(R(90, "Y"), build)


def adapter(part):
    """Um adaptador, que fica no foguete: do anel do suporte da Sucuri, redondo, até a traseira do módulo, com as nervuras, o anel de separação e
    as molas."""
    H = P.ADAPTERS[part]
    z = P.MODULES["Tail" if part == "AdapterTail" else "Mid"][0]
    dx = -P.FACE_X

    def build(p):
        solid_lathe(p, [(P.BASE_RING[0], 0.0), (P.BASE_RING[1], 0.0), (P.BASE_RING[1], 0.10), (P.BASE_RING[0], 0.10)], "Metal", 144)
        def wall(t, h, inn=0.0):
            u = (h - 0.10) / (H - 0.20)
            u = min(1.0, max(0.0, u))
            q = at(z, t) + Vector((dx, 0, 0))
            a = math.atan2(q.y, q.x)
            r = (1 - u) * (P.BASE_RING[1] - 0.02) + u * (q.xy.length - 0.01)
            return Vector(polar(r - inn, a, h))
        cuts = [0.10 + (H - 0.20) * k / 8 for k in range(9)]
        rng = B.seeded(part)
        for k, (a, b) in enumerate(zip(cuts, cuts[1:])):
            sheet(p, [[wall(t, a) for t in FULL], [wall(t, b) for t in FULL]], "Livery" if k == 6 else "Accent" if k == 1 else "GlossWhite", Vector((-1, 0, 0)), True, rng.random())
        sheet(p, [[wall(t, a, 0.07) for t in FULL] for a in cuts], "Dark", Vector((1, 0, 0)))
        lo, hi = H - 0.10, H
        ring = lambda t, k, h: Vector((*(at(z, t, 0.0, k) + Vector((dx, 0, 0))).xy, h))  # noqa: E731
        for t0, t1 in zip(FULL, FULL[1:]):       # o anel de separação, onde a borda do módulo assenta
            m = ring((t0 + t1) / 2, 1.0, 0) - Vector((dx, 0, 0))
            p.quad([ring(t0, 1, hi), ring(t1, 1, hi), ring(t1, P.RIM, hi), ring(t0, P.RIM, hi)], "Metal", normal=(0, 0, 1))
            p.quad([ring(t0, 1, lo), ring(t1, 1, lo), ring(t1, P.RIM, lo), ring(t0, P.RIM, lo)], "Metal", normal=(0, 0, -1))
            p.quad([ring(t0, 1, lo), ring(t1, 1, lo), ring(t1, 1, hi), ring(t0, 1, hi)], "Metal", normal=m)
            p.quad([ring(t0, P.RIM, lo), ring(t1, P.RIM, lo), ring(t1, P.RIM, hi), ring(t0, P.RIM, hi)], "Metal", normal=-m)
        for t in FULL[:-1:6]:                    # as nervuras e os parafusos
            a, b = wall(t, 0.12), wall(t, H - 0.12)
            p.beam(a, b, 0.05, "Metal", height=0.05, up=(a.x, a.y, 0))
            q = ring(t, 1.0, H - 0.05)
            n = (q - Vector((dx, 0, q.z))).normalized()
            p.tube(q - n * 0.01, q + n * 0.018, 0.014, "Dark", 6, caps=True, smooth=False)
        for t in (0.5, PI - 0.5, PI + 0.5, TAU - 0.5):       # as molas que empurram o módulo, por dentro do anel
            q = ring(t, P.RIM - 0.025, 0)
            p.box((q.x, q.y, H - 0.17), (0.18, 0.18, 0.18), "Accent")
            p.tube((q.x, q.y, H - 0.09), (q.x, q.y, H - 0.002), 0.04, "GlossSilver", 14, caps=True)
    return build


SHIP = {"Tail": tail, "Mid": mid, "Head": head}
MAKE = {"Engine": engine, "WingArm": wing_arm, **{f"WingPanel_{k}": panel(k) for k in range(1, P.LEAVES + 1)}, "SaddleLatch": latch, "Hatch": hatch, "Antenna": antenna, "BellyDoor_A": belly_door(1), "BellyDoor_B": belly_door(-1), "BellyRing": belly_ring,
        **{a: adapter(a) for a in P.ADAPTERS}}


def make(name):
    part = artlib.Part(P.asset(name))
    if name in SHIP:
        PLATES.clear()
        WINDOWS.clear()
        SHIP[name](part)
        for z, t, r in WINDOWS:                  # as janelas longe das placas
            for zp, tp, dz, dt in PLATES:
                near = min((at(z, t) - at(zp + dz * i / 8, tp + dt * j / 8)).length for i in range(-8, 9) for j in range(-8, 9))
                if near < r * 1.34 + 0.05:
                    PROBLEMS.append(f"{part.name}: a janela em z {z:.1f} m encosta na placa em z {zp:.1f} m")
        for v in part.bm.verts:
            v.co.z -= P.MODULES[name][0]
    else:
        MAKE[name](part)
    return part


# --- Montagem -------------------------------------------------------------------------------------------------------------------------------------------------------

def module_items(part, wings=1.0, sun=0.0, latches=0.0, door=0.0, spin=0.0, gimbal=(0.0, 0.0), belly=0.0):
    """[(peça, matriz, grupo)] de um módulo, no sistema dele. `wings`: 0 dobrados, 1 abertos; `sun`: graus dos painéis; `latches` e `door`: 0 fechados,
    1 abertos; `spin`: graus da antena; `gimbal`: graus dos motores em X e Y;
    `belly`: o encaixe da barriga, de 0 (fechado) a 1 (as portas recuam no primeiro terço, correm no segundo, e o anel sai no último)."""
    step = lambda k: min(1.0, max(0.0, 3 * belly - k))  # noqa: E731
    out = [(part, Matrix(), part)]
    for sock, (q, yaw) in P.sockets(part).items():
        m = Tr(q) @ R(yaw, "Z")
        if sock.startswith("Engine_"):
            out.append(("Engine", m @ R(gimbal[0], "X") @ R(gimbal[1], "Y"), sock))
        elif sock.startswith("Wing_"):
            m = m @ R(sun if sock == "Wing_A" else -sun, "X")
            out.append(("WingArm", m, f"{part}:{sock}"))
            for k in range(1, P.LEAVES + 1):
                host = "WingArm" if k == 1 else f"WingPanel_{k - 1}"
                m = m @ Tr(P.sockets(host)[f"Panel_{k}"][0]) @ R(P.PANEL_FOLD[k] * (1 - wings), "Y")
                out.append((f"WingPanel_{k}", m, f"{part}:{sock}"))
        elif sock.startswith("Latch_"):          # abertas, deitam para fora: para +Y nas duas primeiras, para −Y nas outras
            out.append(("SaddleLatch", m @ R((-90.0 if sock in ("Latch_1", "Latch_2") else 90.0) * latches, "Z"), sock))
        elif sock == "Hatch":
            out.append(("Hatch", m @ R(P.HATCH_OPEN * door, "Z"), sock))
        elif sock.startswith("BellyDoor_"):
            out.append((sock, m @ Tr((-P.DOOR_IN * step(0), (1 if sock[-1] == "A" else -1) * P.DOOR_SIDE * step(1), 0)), sock))
        elif sock == "BellyRing":
            out.append((sock, m @ Tr((P.RING_IN + (P.RING_OUT - P.RING_IN) * step(2), 0, 0)), sock))
        elif sock == "Antenna":
            out.append(("Antenna", m @ R(spin, "X"), sock))
    return out


def transforms(**pose):
    """A nave montada, com z = 0 na traseira da cauda."""
    return [(n, Tr((0, 0, P.MODULES[part][0])) @ m, g) for part in P.MODULES for n, m, g in module_items(part, **pose)]


def capivara_at(part, sock):
    """A Capivara presa pelo focinho numa face de um módulo (no sistema do módulo): o eixo dela para fora da face."""
    q, _ = P.sockets(part)[sock]
    turn = {"Dock_Front": R(180, "Y"), "Dock_Rear": Matrix(), "Dock_Top": R(90, "Y")}[sock]
    way = {"Dock_Front": (0, 0, 1), "Dock_Rear": (0, 0, -1), "Dock_Top": (-1, 0, 0)}[sock]
    return Tr(Vector(q) + Vector(way) * P.DOCK_GAP) @ turn @ Tr((0, 0, -CP.NOSE_Z))


def capivara_items(part, sock):
    return [(f"Capivara:{n}", capivara_at(part, sock) @ m, g) for n, m, g in BC.transforms()]


def capivara_under(part, k, **pose):
    """A Capivara com o módulo nas costas: ela embaixo da barriga, os dois com o focinho para o mesmo lado, e o anel do módulo na junta do berço k (0 a 2)."""
    z = P.BAY_Z[part] - P.MODULES[part][0]
    m = Tr((P.BOTTOM + P.CARRY_GAP + CP.CRADLE_TOP, 0, z)) @ R(180, "Z") @ Tr((0, 0, -CP.CRADLE_Z[k]))
    return [(f"Capivara:{n}", m @ t, g) for n, t, g in BC.transforms(**pose)]


TOW = {"Tail": 1, "Mid": 1, "Head": 0}          # o berço em que cada módulo viaja na montagem


def jabuti_items():
    q, _ = P.sockets("Head")["Dock_Top"]
    m = Tr(Vector(q) + Vector((-P.DOCK_GAP, 0, 0))) @ R(90, "Y") @ Tr((0, 0, -JP.SERVICE_H - JP.CAPSULE_H))
    return [(f"Jabuti:{n}", m @ t, "Jabuti") for n, t, _ in BJ.transforms()]


# --- Conferências -----------------------------------------------------------------------------------------------------------------------------------------------------

def need(what, bad):
    if bad:
        PROBLEMS.append(f"{what}: {bad}")


def check_part(name, part):
    PROBLEMS.extend(encaixe.report(part))
    vs = [v.co for v in part.bm.verts]
    lo, hi = min(v.z for v in vs), max(v.z for v in vs)
    far = max(v.x for v in vs)
    if name in P.MODULES:
        z0, z1 = P.MODULES[name]
        want = (0.0 if name == "Tail" else P.RECESS - P.DOCK_TOP, z1 - z0 + (P.TIP if name == "Head" else P.DOCK_TOP - P.RECESS))
        ok = abs(lo - want[0]) < 0.03 and abs(hi - want[1]) < 0.03
    elif name in P.ADAPTERS:
        ok = abs(lo) < 0.005 and abs(hi - P.ADAPTERS[name]) < 0.005
    elif name in P.LEAF:
        ok = abs(far - P.STEP) < 0.03
    else:
        ok = {"Engine": abs(lo + P.ENGINE_DROP) < 0.01, "WingArm": far < 0.02, "SaddleLatch": abs(far - P.LATCH_H) < 0.01, "BellyDoor_A": 0.0 < far < 0.03, "BellyDoor_B": 0.0 < far < 0.03, "BellyRing": abs(far) < 0.002, "Hatch": abs(hi - P.HATCH[1] / 2 - 0.03) < 0.01, "Antenna": True}[name]
    if not ok:
        PROBLEMS.append(f"{part.name}: z de {lo:.3f} a {hi:.3f}, até x = {far:.3f}")


def dock_zone(q, axis, r=None):
    """Os pontos do encontro de dois encaixes: ali as pétalas se cruzam e os anéis macios se tocam, como devem."""
    q = Vector(q)
    r = r or P.DOCK_R * 1.15
    return lambda c: (lambda d: -0.05 < d.dot(Vector(axis)) < P.DOCK_GAP + 0.05 and (d - Vector(axis) * d.dot(Vector(axis))).length < r)(c - q)


def check_joints(parts):
    """Os módulos juntos: os encaixes se cruzam só no meio, as bordas, as linhas e as travas se tocam sem atravessar."""
    for a, b in (("Tail", "Mid"), ("Mid", "Head")):
        z = P.MODULES[a][1] - P.MODULES[a][0]
        ma, mb = GV.merged([(a, Matrix(), "")], parts), GV.merged([(b, Tr((0, 0, z)), "")], parts)
        skip = dock_zone((P.FACE_X, 0, z - P.RECESS), (0, 0, 1))
        need(f"{a} e {b} se atravessam na junção", GV.hits(mb, BVHTree.FromBMesh(ma), ma, lambda c: skip(c) or abs(c.z - z) < 0.003))
        ma.free()
        mb.free()


def check_wings(parts):
    """Os painéis abrindo em doze passos e girando, contra o módulo e entre as folhas."""
    for part in P.WING_Z:
        body = GV.merged([x for x in module_items(part, latches=1.0) if ":Wing_" not in x[2]], parts)
        tree = BVHTree.FromBMesh(body)
        low = 9.9
        for u, sun in [(k / 12, 0.0) for k in range(13)] + [(1.0, a) for a in range(-180, 181, 15)]:
            for sock in ("Wing_A", "Wing_B"):
                items = [x for x in module_items(part, u, sun) if x[2].endswith(sock)]
                leaves = [GV.merged([x], parts) for x in items]
                label = f"{part}, {sock}, {100 * u:.0f}% aberto, giro {sun:.0f}°"
                for (name, m, _), bm in zip(items, leaves):
                    pivot = Vector(P.sockets(part)[sock][0])
                    need(f"{label}: {name} bate no casco", GV.hits(bm, tree, body, (lambda c: (c - pivot).length < 0.25) if name == "WingArm" else lambda c: False))
                    if u == 0 and name != "WingArm":
                        low = min(low, min(tree.find_nearest(v.co)[3] for v in bm.verts))
                for i in range(1, len(items)):
                    inv = items[i][1].inverted()             # o pino entre a folha e a anterior é o eixo Y dela
                    need(f"{label}: {items[i][0]} atravessa {items[i - 1][0]}",
                         GV.hits(leaves[i], BVHTree.FromBMesh(leaves[i - 1]), leaves[i - 1], lambda c, inv=inv: (lambda q: math.hypot(q.x, q.z) < 0.055)(inv @ c)))
                    for j in range(i - 1) if u == 0 else ():
                        need(f"{label}: {items[i][0]} atravessa {items[j][0]}", GV.hits(leaves[i], BVHTree.FromBMesh(leaves[j]), leaves[j]))
                for bm in leaves:
                    bm.free()
        print(f"Jacaré-açu: os painéis dobrados do módulo {part} ficam a {100 * low:.1f} cm do casco")
        body.free()


def check_moving(parts):
    """Os motores, a antena, as travas e a porta, em todo o curso."""
    for part in P.MODULES:
        body = GV.merged([(part, Matrix(), "")], parts)
        tree = BVHTree.FromBMesh(body)
        if part == "Tail":
            for g in [(a, b) for a in (-6.0, 0.0, 6.0) for b in (-6.0, 0.0, 6.0)]:
                es = [GV.merged([x], parts) for x in module_items(part, gimbal=g) if x[0] == "Engine"]
                for k, e in enumerate(es):
                    q = Vector(P.sockets(part)[f"Engine_{k + 1}"][0])
                    need(f"motor {k + 1} a {g}: bate na cauda", GV.hits(e, tree, body, lambda c: (c - q).length < 0.36))
                    gap = min(tree.find_nearest(v.co)[3] for v in e.verts)
                    if gap > 0.02:
                        PROBLEMS.append(f"motor {k + 1}: a {100 * gap:.0f} cm da placa")
                    if k:
                        need(f"motores {k} e {k + 1} a {g} se tocam", GV.hits(e, BVHTree.FromBMesh(es[k - 1]), es[k - 1]))
                for e in es:
                    e.free()
        for u in [k / 8 for k in range(9)]:
            for name, m, sock in module_items(part, latches=u, door=u, spin=360 * u):
                if name not in ("SaddleLatch", "Hatch", "Antenna"):
                    continue
                bm = GV.merged([(name, m, "")], parts)
                q = m.translation.copy()
                near = {"SaddleLatch": lambda c: math.hypot(c.x - q.x, c.y - q.y) < 0.07, "Hatch": lambda c: math.hypot(c.x - q.x, c.y - q.y) < 0.11,
                        "Antenna": lambda c: (c - q).length < 0.13}[name]
                need(f"{sock} {100 * u:.0f}%: bate no casco", GV.hits(bm, tree, body, near))
                bm.free()
        for u in [k / 12 for k in range(13)]:    # o encaixe da barriga: as portas e o anel contra o casco e entre si
            items = [x for x in module_items(part, belly=u) if x[0].startswith("Belly")]
            ms = {x[0]: GV.merged([x], parts) for x in items}
            for n, bm in ms.items():
                need(f"{part}: {n} a {100 * u:.0f}% bate no casco", GV.hits(bm, tree, body))
            for a, b in (("BellyDoor_A", "BellyDoor_B"), ("BellyRing", "BellyDoor_A"), ("BellyRing", "BellyDoor_B")):
                need(f"{part}: {a} e {b} a {100 * u:.0f}% se tocam", GV.hits(ms[a], BVHTree.FromBMesh(ms[b]), ms[b]))
            for bm in ms.values():
                bm.free()
        body.free()


def check_guests(parts, guests):
    """A Capivara em cada face e no porto, o Jabuti no porto com a nave montada, e o espaço do Teiú sobre o dorso."""
    allp = {**parts, **guests}
    for part, sock in (("Tail", "Dock_Front"), ("Mid", "Dock_Rear"), ("Mid", "Dock_Front"), ("Head", "Dock_Rear"), ("Head", "Dock_Top")):
        ship = GV.merged(module_items(part, 0.0), parts)
        tug = GV.merged(capivara_items(part, sock), allp)
        q = P.sockets(part)[sock][0]
        axis = {"Dock_Front": (0, 0, 1), "Dock_Rear": (0, 0, -1), "Dock_Top": (-1, 0, 0)}[sock]
        bad = GV.hits(tug, BVHTree.FromBMesh(ship), ship, dock_zone(q, axis))
        print(f"Jacaré-açu: a Capivara em {part}.{sock}: {'cabe' if not bad else 'bate em ' + str(bad[:2])}")
        need(f"a Capivara em {part}.{sock} bate", bad)
        ship.free()
        tug.free()
    ship = GV.merged(transforms(latches=0.0), parts)
    tree = BVHTree.FromBMesh(ship)
    jab = GV.merged([(n, Tr((0, 0, P.MODULES["Head"][0])) @ m, g) for n, m, g in jabuti_items()], allp)
    q = Vector(P.sockets("Head")["Dock_Top"][0]) + Vector((0, 0, P.MODULES["Head"][0]))
    bad = GV.hits(jab, tree, ship, dock_zone(q, (-1, 0, 0)))
    print(f"Jacaré-açu: o Jabuti no porto da cabeça: {'cabe' if not bad else 'bate em ' + str(bad[:2])}")
    need("o Jabuti no porto da cabeça bate", bad)
    fore = min(v.co.z for v in jab.verts)
    print(f"Jacaré-açu: com o Jabuti no porto, ele começa em z = {fore:.1f} m, e o espaço do Teiú acaba em {P.GUEST_Z[1]:.1f}")
    if fore < P.GUEST_Z[1]:
        PROBLEMS.append("o Jabuti no porto invade o espaço do Teiú")
    jab.free()
    ship.free()
    solid = GV.merged([x for x in transforms() if x[0] != "SaddleLatch"], parts)
    high = [v.co for v in solid.verts if P.GUEST_Z[0] < v.co.z < P.GUEST_Z[1] and v.co.x < P.GUEST_X - 0.13
            and math.hypot(v.co.y, v.co.z - P.SADDLE_Z) > P.DOCK_R * 1.15]
    need("passa do plano da sela, onde o Teiú fica", [tuple(round(c, 2) for c in q) for q in high[:3]])
    solid.free()


def check_carry(parts, guests, modules):
    """Cada módulo nas costas da Capivara, sozinho, em cada berço, e, no berço da montagem, já encostado nos outros. O anel assenta na junta do berço, e nada
    mais se toca."""
    allp = {**parts, **guests}
    for part in modules:
        body = GV.merged([x for x in module_items(part, 0.0, latches=1.0, belly=1.0) if x[0] != "BellyRing"], parts)
        btree = BVHTree.FromBMesh(body)
        ring = GV.merged([x for x in module_items(part, belly=1.0) if x[0] == "BellyRing"], parts)
        for k in range(3):
            tug = GV.merged(capivara_under(part, k), allp)
            tree = BVHTree.FromBMesh(tug)
            bad = GV.hits(tug, btree, body)
            z = P.MODULES[part][0]
            note = ""
            if k == TOW[part]:                   # o módulo encostado nos outros: as portas dele estão abertas, e as dos vizinhos, fechadas
                other = tug.copy()
                other.transform(Tr((0, 0, z)))
                rest = GV.merged([(n, Tr((0, 0, P.MODULES[q][0])) @ m, g) for q in P.MODULES for n, m, g in module_items(q, latches=1.0, belly=1.0 if q == part else 0.0) if n != "BellyRing"], parts)
                bad += GV.hits(other, BVHTree.FromBMesh(rest), rest)
                gap = min(tree.find_nearest(v.co)[3] for v in ring.verts)
                need(f"o anel da barriga do módulo {part} atravessa o berço", GV.hits(ring, tree, tug))
                if gap > 0.004:
                    PROBLEMS.append(f"o anel da barriga do módulo {part} fica a {100 * gap:.1f} cm da junta do berço")
                note = f", também com a nave montada; o anel a {1000 * gap:.0f} mm da junta"
                other.free()
                rest.free()
            near = min(btree.find_nearest(v.co)[3] for v in tug.verts if abs(v.co.y) < 3.4)
            print(f"Jacaré-açu: {part} nas costas da Capivara, berço {k + 1}: {'cabe' if not bad else 'bate em ' + str(bad[:2])}, a {100 * near:.0f} cm do casco{note}")
            if k == TOW[part]:
                need(f"{part} nas costas da Capivara bate", bad)
            tug.free()
        body.free()
        ring.free()


def check_fairing(parts):
    """Cada módulo dobrado na carenagem da Sucuri, sobre o adaptador dele."""
    nose = {n: BU.make(n) for n in ("Unit", "Fairing_A", "Fairing_B")}
    shell = GV.merged([("Unit", Tr((0, 0, -S.PARTS["Unit"][0])), ""), ("Fairing_A", Matrix(), ""), ("Fairing_B", Matrix(), "")], nose)
    tree = BVHTree.FromBMesh(shell)
    for part, ad in P.ADAPTER_OF.items():
        a = GV.merged([(ad, Matrix(), "")], parts)
        atree = BVHTree.FromBMesh(a)
        seat = Tr(P.sockets(ad)["Ship"][0])
        ship = GV.merged([(n, seat @ m, g) for n, m, g in module_items(part, 0.0, latches=1.0)], parts)
        H = P.ADAPTERS[ad]
        need(f"{part} atravessa o adaptador", GV.hits(ship, atree, a, lambda c: abs(c.z - H) < 0.004))
        gap = min(tree.find_nearest(v.co)[3] for v in ship.verts)
        low = min(atree.find_nearest(v.co)[3] for v in ship.verts if v.co.z < H - 0.05) if part == "Tail" else None
        wide = min(tree.find_nearest(v.co)[3] for v in a.verts if v.co.z > 0.12)
        top = max(v.co.z for v in ship.verts)
        print(f"{part} na Sucuri: {100 * gap:.0f} cm até a carenagem, adaptador a {100 * wide:.0f} cm dela; {top:.1f} m com o adaptador" + (f"; bocais a {100 * low:.0f} cm dele" if low else ""))
        if min(gap, wide) < 0.08:
            PROBLEMS.append(f"{part} não cabe na carenagem da Sucuri: folga de {gap:.3f} m, e {wide:.3f} do adaptador")
        if low is not None and low < 0.10:
            PROBLEMS.append(f"os bocais passam a {low:.3f} m do adaptador")
        need(f"{part} toca na carenagem", GV.hits(ship, tree, shell))
        a.free()
        ship.free()
    shell.free()


# --- Revisão ----------------------------------------------------------------------------------------------------------------------------------------------------------

def put(objs, items, base=Matrix()):
    flip = Matrix.Diagonal((1, -1, 1, 1)) if K.FBX_MIRROR_Y else Matrix()
    out = []
    for name, m, *_ in items:
        o = bpy.data.objects.new("Vista_" + name, objs[name if ":" in name else P.asset(name)].data)
        o.matrix_world = flip @ base @ m @ flip
        bpy.context.scene.collection.objects.link(o)
        out.append(o)
    return out


def review(objs):
    shoot = G.big_scene(objs)
    zl = P.BOTTOM + 1.6
    lie = Tr((-P.LENGTH / 2, 0, zl)) @ R(90, "Y")            # deitada, como no estudo: o focinho para +X e a barriga para baixo
    base = S.PARTS["Unit"][0]
    high = Tr((0, 0, 7.0)) @ lie                             # mais alta, com a Capivara por baixo
    lie0, up = Tr((-7.5, 0, zl)) @ R(90, "Y"), Tr((7.5, 0, P.TOP + 1.6)) @ R(-90, "Y")          # um módulo sozinho: deitado, e de barriga para cima
    rocket = []
    for k, part in enumerate(P.MODULES):
        ad = P.ADAPTER_OF[part]
        seat = Tr((11.0 * (k - 1), 0, base))
        rocket += [(n, seat @ Tr(P.sockets(ad)["Ship"][0]) @ m, g) for n, m, g in module_items(part, 0.0, latches=1.0)] + [(ad, seat, "")]
        rocket += [("Sucuri:Unit", seat @ Tr((0, 0, -base)), ""), ("Sucuri:Fairing_B", seat, "")]
    apart = [(n, Tr((0, 0, {"Tail": -5.0, "Mid": 0.0, "Head": 5.0}[part])) @ Tr((0, 0, P.MODULES[part][0])) @ m, g) for part in P.MODULES for n, m, g in module_items(part, 0.0 if part != "Mid" else 1.0)]
    tug = [(n, Tr((0, 0, P.MODULES["Head"][0] + 7.0)) @ m, g) for n, m, g in module_items("Head", 0.0, belly=1.0) + capivara_under("Head", TOW["Head"])]
    built = [(n, m, g) for part in ("Tail", "Mid") for n, m, g in ((n, Tr((0, 0, P.MODULES[part][0])) @ m, g) for n, m, g in module_items(part))]
    jab = [(n, Tr((0, 0, P.MODULES["Head"][0])) @ m, g) for n, m, g in jabuti_items()]
    sets = {"nave": put(objs, transforms(), lie), "dobrada": put(objs, transforms(wings=0.0), lie), "abrindo": put(objs, transforms(wings=0.55, latches=1.0, door=1.0), lie),
            "modulos": put(objs, apart, lie), "montagem": put(objs, built + tug, high), "carga_meio": put(objs, module_items("Mid", 0.0, latches=1.0, belly=1.0) + capivara_under("Mid", TOW["Mid"]), Tr((0, 0, 7.0)) @ lie0),
            "vao_fechado": put(objs, module_items("Mid", 0.0), up), "vao_abrindo": put(objs, module_items("Mid", 0.0, belly=0.5), up), "vao_aberto": put(objs, module_items("Mid", 0.0, belly=1.0), up), "cauda_so": put(objs, [(n, Tr((0, 0, -5.0)) @ m, g) for n, m, g in module_items("Tail", 0.0)], lie), "sucuri": put(objs, rocket), "jabuti": put(objs, transforms() + jab, lie),
            "adaptadores": put(objs, [("AdapterTail", Tr((0, -4.5, 0)), ""), ("AdapterModule", Tr((0, 4.5, 0)), "")])}
    for g in sets.values():
        for o in g:
            o.hide_render = True
    only = next((a.split("=")[1].split(",") for a in sys.argv if a.startswith("--shots=")), [])
    X_ = lambda z: z - P.LENGTH / 2  # noqa: E731
    sx = X_(P.SADDLE_Z)
    shots = [("nave", (32.0, -30.0, 19.0), (1.0, 0.0, zl - 0.5), 32, 0.0), ("lado", (0.0, -52.0, 9.0), (0.0, 0.0, zl), 32, 0.0, "nave"), ("alto", (4.0, -14.0, 44.0), (0.0, 0.0, zl), 28, 0.0, "nave"),
             ("cabeca", (27.0, -10.0, zl + 5.5), (14.0, 0.0, zl + 0.6), 34, 0.0, "nave"), ("olhos", (20.5, -4.5, zl + 5.0), (14.0, 0.0, zl + 2.3), 34, 0.0, "nave"),
             ("couraca", (sx - 9.0, -7.5, zl + 7.5), (sx - 4.5, 0.0, zl + 2.6), 34, 0.0, "nave"), ("sela", (sx + 3.6, -5.6, zl + 6.6), (sx, 0.0, zl + 3.2), 34, 0.0, "nave"),
             ("traseira", (-30.0, -9.0, zl + 1.0), (-20.0, 0.0, zl), 34, 0.2, "nave"), ("cauda", (-27.5, -9.0, zl + 6.5), (-17.0, 0.0, zl + 1.6), 34, 0.0, "nave"),
             ("barriga", (24.0, -16.0, 0.7), (4.0, 0.0, zl - 1.0), 28, 0.4, "nave"), ("ombro", (X_(28.6) + 2.6, -5.8, zl + 2.4), (X_(28.6), -3.7, zl + 0.45), 40, 0.1, "nave"),
             ("painel_dobrado", (X_(28.6) + 2.4, -7.6, zl + 1.6), (X_(27.4), -3.5, zl + 0.4), 38, 0.1, "dobrada"), ("abrindo", (24.0, -22.0, 13.0), (1.0, 0.0, zl), 30, 0.0),
             ("porta", (X_(31.36) + 1.8, 7.6, zl + 2.0), (X_(31.36), 3.5, zl + 0.8), 40, 0.1, "abrindo"), ("travas", (sx + 3.0, -4.4, zl + 5.4), (sx + 1.2, -1.2, zl + 3.5), 40, 0.0, "abrindo"),
             ("modulos", (34.0, -38.0, 24.0), (0.0, 0.0, zl), 30, 0.0), ("face", (X_(15.0) + 3.6, -5.6, zl + 1.2), (X_(15.0) - 5.0, 0.0, zl + 0.2), 30, 0.3, "cauda_so"),
             ("montagem", (42.0, -46.0, 26.0), (5.0, 0.0, 8.2), 29, 0.0), ("carga", (20.0, -26.0, 16.0), (0.0, 0.0, 7.0), 30, 0.1, "carga_meio"),
             ("carga_encaixe", (4.5, -6.2, 8.9), (0.0, 0.0, 8.0), 34, 0.4, "carga_meio"), *((v, (3.0, -3.6, 9.6), (0.0, 0.0, 6.6), 36, 0.1) for v in ("vao_fechado", "vao_abrindo", "vao_aberto")),
             ("jabuti", (28.0, -20.0, 17.0), (9.0, 0.0, zl + 2.5), 32, 0.0),
             ("sucuri", (-16.0, 44.0, 17.0), (0.0, 0.0, 12.5), 30, 0.0), ("adaptadores", (11.0, -9.0, 7.5), (0.0, 0.0, 0.6), 34, 0.0),
             ("juncao", (X_(15.0) + 1.0, -5.2, zl + 4.6), (X_(15.0), -1.8, zl + 2.3), 40, 0.0, "nave"), ("antena", (X_(2.35) - 3.0, -3.6, zl + 4.8), (X_(2.35), 0.0, zl + 2.9), 38, 0.0, "nave")]
    for name, eye, aim, lens, light, *use in shots:
        if only and name not in only:
            continue
        group = sets[use[0] if use else name]
        for o in group:
            o.hide_render = False
        shoot(OUT / f"review_jacareacu_{name}.png", eye, aim, lens, light)
        for o in group:
            o.hide_render = True


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    artlib.reset_scene()
    OUT.mkdir(parents=True, exist_ok=True)
    G.use(G.P.SMALL)
    objs = {}

    def done(name, part, socks=(), save=True):
        obj = part.build(mirror_y=K.FBX_MIRROR_Y)
        obj.name = name
        for s, (q, yaw) in dict(socks).items():
            artlib.socket(obj, s, q, K.FBX_MIRROR_Y, math.radians(yaw))
        objs[name] = obj
        if save and picked is None:
            print(f"{name:30s} tri={artlib.triangle_count(obj):7d}  slots={[m.name for m in obj.data.materials]}")
        if save and "--no-export" not in args:
            export(obj)
        for c in obj.children:
            c.name = f"{name}:{c.name}"
    parts = {n: make(n) for n in P.PIECES}
    picked = next((a.split("=")[1].split(",") for a in args if a.startswith("--check=")), None)      # só estas conferências: "pecas" e as de `checks`
    if picked is None or "pecas" in picked:
        for n, part in parts.items():
            check_part(n, part)
    picked = [k for k in picked if k != "pecas"] if picked is not None else None
    guests = {**{f"Capivara:{n}": BC.make(n) for n in CP.PIECES}, **{f"Jabuti:{n}": BJ.make(n) for n in JP.PIECES}}
    checks = {"juncoes": lambda: check_joints(parts), "paineis": lambda: check_wings(parts), "moveis": lambda: check_moving(parts),
              "visitas": lambda: check_guests(parts, guests), **{f"costas-{m}": (lambda m=m: check_carry(parts, guests, (m,))) for m in P.MODULES}, "carenagem": lambda: check_fairing(parts)}
    for k in picked if picked is not None else checks:
        checks[k]()
    nose = {n: BU.make(n) for n in ("Unit", "Fairing_A", "Fairing_B")} if "--review" in args else {}
    for n, part in parts.items():
        done(P.asset(n), part, P.sockets(n))
    for n, part in nose.items():                 # a ponta da Sucuri e as naves presas, só para as imagens
        done(f"Sucuri:{n}", part, save=False)
    for n, part in guests.items():
        done(n, part, save=False)
    print("Jacaré-açu: cheio, com o Teiú, %.0f m/s; sobram %.0f kg depois de 3,6 km/s; volta de %.0f m/s" % P.journey())
    print("Jacaré-açu: oxigênio %.0f m³ e metano %.0f; cauda %.0f m³ e tanque do meio %.0f" % P.tanks())
    if PROBLEMS:
        print("Jacaré-açu fora das medidas:\n  " + "\n  ".join(PROBLEMS))
        if "--force" not in args:
            raise SystemExit(1)
    if "--review" in args:
        review(objs)


if __name__ == "__main__":
    main()
