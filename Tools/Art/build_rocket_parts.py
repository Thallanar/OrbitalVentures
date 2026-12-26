"""Gera as peças de foguete que o jogador monta (SM_Part_<classe>_Q<qualidade>_<peça>) e exporta um FBX por peça em Intermediate/Art/.

    blender -b -P Tools/Art/build_rocket_parts.py               # a classe pequena, só os FBX
    blender -b -P Tools/Art/build_rocket_parts.py -- --review   # FBX e Intermediate/Art/Imagens/revisao/foguetes/pecas/review_parts*.png (--shots=a,b escolhe)

As classes média e pesada são o build_rocket_parts_medium.py e o build_rocket_parts_heavy.py, que usam este arquivo. As peças são desenhadas numa unidade em que o raio é sempre 0,6, e a
malha pronta é escalada para os metros da classe: a mesma peça serve a qualquer diâmetro, com mais furos, rebites e reforços nas maiores.

Na revisão, os foguetes pré-definidos são montados peça por peça, pelos encaixes. Medidas em rocket_parts_params.py; regras em
docs/Arte/ContratoDeModelagem.md, seção Peças de foguete.
"""

import math
import sys
from pathlib import Path
from types import SimpleNamespace

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artlib  # noqa: E402
import build_hangar as B  # noqa: E402
import encaixe  # noqa: E402
import kestrel9_params as K  # noqa: E402
import props as R  # noqa: E402
import rocket_parts_params as P  # noqa: E402
import rocket_props as D  # noqa: E402
from build_kestrel9 import export, frame, offset_inward  # noqa: E402
from lab_props import solid_lathe  # noqa: E402

OUT = B.OUT
TAU = 2 * math.pi
rad90 = math.pi / 2
RR = 0.6                    # o raio, na unidade do desenho
SEG = P.SEG
EDGE = 0.035                # a cinta de metal de cada encaixe
C = P.SMALL                 # a classe em uso, e as medidas dela na unidade do desenho
U = SimpleNamespace()


def use(cls):
    """Escolhe a classe. `U.k` é o tamanho da unidade em metros (1 na pequena); `U.n`, quanto multiplicar os detalhes repetidos."""
    global C
    C = cls
    k = cls.radius / RR
    U.__dict__.update(k=k, n=1 if k < 1.5 else 2 if k < 4.0 else 3, len={a: b / k for a, b in cls.lengths.items()}, protrusion=cls.protrusion / k, gimbal=cls.gimbal_z / k, vac_gimbal=cls.vac_gimbal_z / k,
                      wall=cls.interstage_wall / k, frame=cls.interstage_frame / k, dome=cls.dome / k, fairing_wall=cls.fairing_wall / k, fairing_cyl=cls.fairing_cyl / k,
                      hatch=1.0 if k < 1.5 else 0.55 if k < 4.0 else 0.42, side={a: b / k for a, b in cls.side.items()})


def spots(q):
    return [(x / U.k, y / U.k) for x, y in q.engine_spots()]


SKIN = {1: "Body", 2: "Body", 3: "Dark", 4: "GlossWhite"}


# --- Encaixes e casco ----------------------------------------------------------------------------------------------------------------------

def bolts(part, r, z, n, size, up=1):
    for k in range(n):
        a = TAU * (k + 0.5) / n
        p = Vector((r * math.cos(a), r * math.sin(a), z))
        part.tube(p - Vector((0, 0, 0.004 * up)), p + Vector((0, 0, size * 0.8 * up)), size, "Metal", 6, caps=True, smooth=False)


def joint(part, z, up, dome=None, depth=0.16):
    """O encaixe padrão: a cinta, a flange com os parafusos e o fundo. `up`: +1 no topo da peça, −1 embaixo. `dome`: quanto o domo do tanque
    fica para dentro no meio; `depth`: a altura do fundo na parede. Nada passa do plano do encaixe."""
    part.lathe([(RR, z - EDGE), (RR, z)] if up > 0 else [(RR, z), (RR, z + EDGE)], "Metal", SEG)
    ri = RR - 0.055
    flat = [(RR, z), (ri, z)]
    part.lathe(flat if up > 0 else flat[::-1], "Metal", SEG)
    lift = min(0.0005, 0.0017 / U.k)            # fora do plano, para não piscar, mas a menos de 2 mm dele
    for k in range(24 * U.n):                   # os furos da flange, com o parafuso afundado
        a = TAU * (k + 0.5) / (24 * U.n)
        c = ((RR - 0.028) * math.cos(a), (RR - 0.028) * math.sin(a))
        ring = [(0.009 / U.n ** 0.5, z + up * lift), (0.0, z + up * lift)]
        part.lathe(ring if up > 0 else ring[::-1], "Dark", 10, offset=c)
    if dome is None:
        return ri
    part.lathe([(ri, z), (ri, z - up * depth)] if up > 0 else [(ri, z + depth), (ri, z)], "Dark", SEG)
    prof = [(ri * math.cos(t), z - up * (depth - (depth - 0.012) * math.sin(t))) for t in (math.pi / 2 * k / 14 for k in range(15))]
    part.lathe(prof if up > 0 else prof[::-1], "Metal", SEG)
    return ri


def raceway(part, z0, z1, q):
    """O conduíte, no lado −X, rente: cada peça traz o seu trecho, e eles se emendam."""
    w = {1: 0.13, 2: 0.11, 3: 0.09, 4: 0.07}[q] * {1: 1.0, 2: 0.7, 3: 0.55}[U.n]
    h = math.sqrt((RR + U.protrusion) ** 2 - (w / 2 + 0.016) ** 2) - RR - 0.003       # os cantos também respeitam o limite
    slot = {1: "Metal", 2: "Dark", 3: "Livery", 4: "Accent"}[q]
    t = h + 0.012                               # entra só 1,2 cm na parede, que no interestágio tem 1,8
    x = -(RR + h - t / 2)
    part.box((x, 0, (z0 + z1) / 2), (t, w, z1 - z0), slot)
    if q <= 2:
        n = max(1, round((z1 - z0) / 0.5))
        for k in range(n):
            part.box((x - 0.0015, 0, z0 + (z1 - z0) * (k + 0.5) / n), (t, w + 0.03, 0.03), "Metal")


def skin(part, z0, z1, q, bands=(), slot=None, cut=()):
    """O casco entre duas cintas, com a construção de cada geração: 1, chapa rebitada com longarinas por fora; 2, alumínio soldado em anéis;
    3, fibra de carbono enrolada em espiral; 4, pele lisa de painéis com as emendas rentes. `cut`: [(ângulo, meia largura, z0, z1)] dos recortes
    onde as longarinas param, para uma porta ou um respiro assentar no casco."""
    rng = B.seeded(f"casco{q}{z0:.2f}{z1:.2f}")
    base = slot or SKIN[q]

    def at(z):
        return next((s for a, b, s in bands if a <= z <= b), base)
    cuts = sorted({z0, z1} | {v for a, b, _ in bands for v in (a, b) if z0 < v < z1})
    pitch = {1: 0.75, 2: 1.0, 3: 99.0, 4: 1.5}[q] * {1: 1.0, 2: 0.8, 3: 0.62}[U.n]
    n = max(1, round((z1 - z0) / pitch))
    seams = [z0 + (z1 - z0) * k / n for k in range(1, n) if all(abs(z0 + (z1 - z0) * k / n - c) > 0.05 for c in cuts)]
    g = {1: 0.004, 2: 0.006, 3: 0.002, 4: 0.0025}[q] / U.n
    marks = sorted(cuts + seams)
    for a, b in zip(marks, marks[1:]):
        a2, b2 = a + (g if a in seams else 0), b - (g if b in seams else 0)
        over = 0.002 if q == 3 and at((a + b) / 2) != base else 0.0         # no carbono, a faixa é pintada por cima das fitas
        rim = [(RR, a2), (RR + over, a2), (RR + over, b2), (RR, b2)] if over else [(RR, a2), (RR, b2)]
        for c, d in zip(rim, rim[1:]):
            part.lathe([c, d], at((a + b) / 2), SEG, panel=rng.random())
    for s in seams:
        if q == 2:                              # o cordão de solda, um pouco para fora
            part.lathe([(RR, s - g), (RR + 0.0022, s - g * 0.4), (RR + 0.0022, s + g * 0.4), (RR, s + g)], "Metal", SEG)
        else:
            part.lathe([(RR, s - g), (RR - 0.004, s - g * 0.5), (RR - 0.004, s + g * 0.5), (RR, s + g)], "Dark" if q == 4 else at(s), SEG)
    if q == 1:
        ns, nr = 36 * U.n, 108 * U.n
        for k in range(ns):                     # as longarinas e as fileiras de rebites
            a = TAU * (k + 0.5) / ns
            if abs(math.atan2(math.sin(a - math.pi), math.cos(a - math.pi))) < 0.16:
                continue
            holes = [(lo, hi) for w, half, lo, hi in cut if abs(math.remainder(a - w, TAU)) * RR < half]
            for c0, c1 in zip(cuts, cuts[1:]):
                runs = [(c0 + 0.005, c1 - 0.005)]
                for lo, hi in holes:
                    runs = [r for p, r_ in runs for r in ((p, min(r_, lo)), (max(p, hi), r_)) if r[1] - r[0] > 0.012]
                for p, r_ in runs:
                    part.box(((RR + 0.003) * math.cos(a), (RR + 0.003) * math.sin(a), (p + r_) / 2), (0.014, 0.018 / U.n, r_ - p), at((c0 + c1) / 2), rotation_z=a)
        for s in seams:
            for dz in (-0.02, 0.02):
                for k in range(nr):
                    a = TAU * k / nr
                    p = Vector((RR * math.cos(a), RR * math.sin(a), s + dz))
                    part.quad([p + Vector((math.cos(a), math.sin(a), 0)) * 0.003 + Vector((-math.sin(a) * u, math.cos(a) * u, v)) for u, v in ((-0.005 / U.n, 0), (0, -0.005 / U.n), (0.005 / U.n, 0), (0, 0.005 / U.n))], "Metal", normal=(math.cos(a), math.sin(a), 0))
    elif q == 3:                                # as fitas de carbono, em hélice nos dois sentidos
        for way in (1, -1):
            for j in range(8 * U.n):
                turns = (z1 - z0) / 3.2
                m = max(8, int(60 * turns))
                rows = []
                for k in range(m + 1):
                    t = k / m
                    a, z = way * TAU * turns * t + TAU * j / (8 * U.n), z0 + 0.004 + (z1 - z0 - 0.008) * t
                    e = 0.016 / U.n ** 0.5
                    c, s = math.cos(a), math.sin(a)
                    rr = RR + (0.0012 if way > 0 else 0.0008)
                    lo, hi = max(z - e, z0 + 0.002), min(z + e, z1 - 0.002)
                    rows.append(((rr * c, rr * s, hi), (rr * c, rr * s, lo)) if way > 0 else ((rr * c, rr * s, lo), (rr * c, rr * s, hi)))
                n0 = len(part.bm.faces)
                part.ribbon(rows, "GlossBlack")
                part.bm.faces.ensure_lookup_table()
                for f in part.bm.faces[n0:]:
                    f.normal_update()
                    c = f.calc_center_median()
                    if f.normal.dot(Vector((c.x, c.y, 0))) < 0:
                        f.normal_flip()


def hatch(part, a, z, w, h, slot="Metal", screws=8):
    """Porta de inspeção rente ao casco, no ângulo `a`. Nas classes maiores, ela é menor em relação ao casco."""
    w, h = w * U.hatch, h * U.hatch
    n = 6
    for k in range(n):                          # segue a curva
        a0, a1 = a + (k / n - 0.5) * w / RR, a + ((k + 1) / n - 0.5) * w / RR
        rr = RR + 0.004
        part.quad([(rr * math.cos(t), rr * math.sin(t), v) for t, v in ((a0, z - h / 2), (a1, z - h / 2), (a1, z + h / 2), (a0, z + h / 2))], slot, normal=(math.cos(a), math.sin(a), 0))
    for k in range(screws):
        t = k / screws * 4
        e = t - int(t)
        u, v = ((-1 + 2 * e, -1), (1, -1 + 2 * e), (1 - 2 * e, 1), (-1, 1 - 2 * e))[int(t) % 4]
        b = a + u * (w / 2 - 0.012) / RR
        p = Vector(((RR + 0.004) * math.cos(b), (RR + 0.004) * math.sin(b), z + v * (h / 2 - 0.012)))
        part.tube(p, p + Vector((math.cos(b), math.sin(b), 0)) * 0.003, 0.005, "Dark", 8, caps=True)


def hardpoints(part, name):
    """Os encaixes laterais da peça, em +Y e −Y: a chapa de reforço com os parafusos e o furo do pino. Devolve os sockets."""
    if name not in U.side:
        return []
    z = U.side[name]
    for s in (-1, 1):
        part.box((0, s * (RR + 0.001), z), (0.22, 0.016, 0.15), "Metal")
        part.box((0, s * (RR + 0.006), z), (0.12, 0.012, 0.09), "Accent")
        for x in (-0.09, 0.09):
            for dz in (-0.055, 0.0, 0.055):
                part.tube((x, s * (RR + 0.008), z + dz), (x, s * (RR + 0.013), z + dz), 0.007, "Dark", 8, caps=True, smooth=False)
        part.tube((0, s * (RR + 0.011), z), (0, s * (RR + 0.0135), z), 0.026, "Dark", 24, caps=True)
    return [("Side_A", (0.0, RR, z)), ("Side_B", (0.0, -RR, z))]


# --- Motores ----------------------------------------------------------------------------------------------------------------------------------

def engine(q, vac):
    """Motor com o gimbal em z = 0 e o bocal para −Z. 1: bocal de tubos com cintas e turbobomba ao lado; 2: parede de canais, gerador de gás
    menor; 3: bombas elétricas e bocal impresso; 4: combustão em estágios, com o bocal nervurado e os coletores largos."""
    e = q.vac if vac else q.engine
    part = artlib.Part(q.asset("EngineVac" if vac else "Engine"))
    re, L = e.exit_d / 2 / U.k, e.length / U.k
    u = 0.22 if vac else re * {3: 1.035}.get(q.q, 1.0)     # a escala da cabeça do motor
    rc, rt = u * 0.46, u * 0.24
    zt = -(L * 0.36 if not vac else 0.36)
    zc0, zc1 = zt + u * 0.55, -u * 0.22
    wl = 0.006
    seg = 72

    solid_lathe(part, [(0.0, 0.0), (u * 0.30, 0.0), (u * 0.30, -u * 0.10), (u * 0.18, -u * 0.12), (u * 0.18, zc1)][::-1], "Metal", 32)
    for a in range(4):                          # os braços do gimbal
        c, s = math.cos(TAU * a / 4 + 0.785), math.sin(TAU * a / 4 + 0.785)
        part.beam((u * 0.26 * c, u * 0.26 * s, -u * 0.05), (rc * 0.95 * c, rc * 0.95 * s, zc1 - u * 0.10), u * 0.07, "Metal")
    head = [(rc * 0.97, zc1 - u * 0.12), (rc * 1.10, zc1 - u * 0.12), (rc * 1.10, zc1), (rc * 0.7, zc1 + u * 0.05), (u * 0.17, zc1 + u * 0.06)]
    solid_lathe(part, head, "Metal", seg)
    conv = [(rt + wl + (rc - rt - wl) * (0.5 - 0.5 * math.cos(math.pi * k / 10)), zt + (zc0 - zt) * k / 10) for k in range(11)]
    part.lathe(conv + [(rc, zc1 - u * 0.12)], "Nozzle" if q.q in (1, 4) else "Metal", seg)
    outer = list(reversed(artlib.bell(rt + wl, re, zt, -L, n=44)))
    ext = zt - (L + zt) * 0.30                  # de onde começa a extensão do bocal de vácuo
    n_tubes = {1: 72, 4: 48}.get(q.q, 0)
    if vac:
        part.lathe([p for p in outer if p[1] <= ext], "Dark" if q.q >= 3 else "Nozzle", seg)
        part.lathe([p for p in outer if p[1] >= ext], "Metal", seg)
    else:
        part.lathe(outer, "Metal" if q.q == 3 else "Nozzle", seg)
    if n_tubes:                                 # os tubos, ou as nervuras impressas, ao longo do sino
        pts = [(r, max(z, -L + 0.002)) for r, z in outer if not vac or z >= ext][::2]
        for k in range(n_tubes):
            a = TAU * k / n_tubes
            h = 0.0022 + 0.004 * (q.q == 1)
            rad = [min(max(r * math.pi / n_tubes * 0.80, 0.0015), h + 0.004) for r, _ in pts]
            tw = 0.0 if q.q == 1 else 0.9       # nas da geração 4, em espiral
            path = [(min(r, re - rad[j] * 1.02 + wl * 0) * math.cos(a + tw * (z - zt) / L), min(r, re - rad[j] * 1.02) * math.sin(a + tw * (z - zt) / L), z) for j, (r, z) in enumerate(pts)]
            part.sweep(path, rad, "Nozzle" if not vac else "Metal", sides=5)
    inner = artlib.bell(rt, re - wl, zt, -L, n=44)
    part.lathe(inner, "Nozzle", seg)
    part.lathe([(re - wl, -L), (re, -L)], "Nozzle", seg)
    part.lathe([(0.0, zt + 0.001), (rt, zt)], "Dark", 40)

    def radius(z):
        s = (z - zt) / (-L - zt)
        return rt + wl + (re - rt - wl) * (1 - (1 - s) ** 2.4)

    def hoop(z, depth, h, slot="Metal"):
        r = radius(z)
        m = min(r + depth, re)
        part.lathe([(r - 0.002, z - h / 2), (m, z - h / 2), (m, z + h / 2), (r - 0.002, z + h / 2)], slot, seg, smooth=False)
    if not vac:
        for s in {1: (0.25, 0.45, 0.65, 0.84), 2: (0.40, 0.75), 3: (), 4: (0.55,)}[q.q]:
            hoop(zt + (-L - zt) * s, u * 0.05, u * 0.07)
        hoop(-L + u * 0.05, 0.004, u * 0.08)
    else:
        hoop(ext, 0.016, 0.035)
        hoop(-L + 0.02, 0.004, 0.025)
        hoop(zt + (-L - zt) * 0.62, 0.008, 0.02)

    def torus(r, z, t, slot="Metal", a0=0.0, a1=TAU):
        n = 40
        full = a1 - a0 > TAU - 0.01
        if full:                                # torneado: na varredura, a volta fechada deixava uma emenda à vista
            part.lathe([(r + t * math.cos(TAU * k / 12), z + t * math.sin(TAU * k / 12)) for k in range(13)], slot, 72)
            return
        part.sweep([(r * math.cos(a0 + (a1 - a0) * k / n), r * math.sin(a0 + (a1 - a0) * k / n), z) for k in range(n + (0 if full else 1))] + ([(r, 0, z)] if full else []), [t] * (n + 1), slot, sides=12)
    torus(rt + wl + u * 0.12, zt - u * 0.25, u * 0.075)         # o coletor de combustível na garganta
    if q.q == 4:
        torus(rc + u * 0.10, zc1 - u * 0.18, u * 0.11)
        torus(rc + u * 0.06, (zc0 + zc1) / 2, u * 0.05, "Accent")
    # bombas
    zp = (zc0 + zc1) / 2
    xp = rc + u * 0.30

    def can(x, y, r, z0, z1, slot="Metal", bands=1):
        solid_lathe(part, [(0.0, z0), (r * 0.8, z0), (r, z0 + r * 0.2), (r, z1 - r * 0.2), (r * 0.8, z1), (0.0, z1)], slot, 30, (x, y))
        for k in range(bands):
            z = z0 + (z1 - z0) * (k + 1) / (bands + 1)
            solid_lathe(part, [(r, z - r * 0.10), (r * 1.10, z - r * 0.10), (r * 1.10, z + r * 0.10), (r, z + r * 0.10)], "Metal" if slot != "Metal" else "Dark", 30, (x, y))
            for j in range(10):
                a = TAU * j / 10
                part.tube((x + r * 1.04 * math.cos(a), y + r * 1.04 * math.sin(a), z + r * 0.10), (x + r * 1.04 * math.cos(a), y + r * 1.04 * math.sin(a), z + r * 0.18), r * 0.05, "Metal", 6, caps=True, smooth=False)

    def duct(pts, r, slot="Metal"):
        p = [Vector(v) for v in pts]
        p = [p[0] * 2 - p[1]] + p + [p[-1] * 2 - p[-2]]
        path = []
        for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
            for k in range(6):
                t = k / 6
                path.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
        path.append(p[-2].copy())
        part.sweep(path, [r] * len(path), slot, sides=12)
        for a, b in ((path[0], path[1]), (path[-1], path[-2])):
            d = (b - a).normalized()
            part.tube(a, a + d * r * 0.5, r * 1.5, "Metal", 14, caps=True, smooth=False)
    if q.q == 3:                                # duas bombas elétricas com os cabos
        for s in (-1, 1):
            can(0.0, s * xp, u * 0.17, zp - u * 0.40, zp + u * 0.32, "Livery" if s > 0 else "Accent")
            duct([(0.0, s * xp, zp - u * 0.40), (0.0, s * xp, zp - u * 0.62), (0.0, s * (rt + u * 0.2), zt - u * 0.22)] if s > 0 else [(0.0, -xp, zp - u * 0.40), (u * 0.3, -xp * 0.9, zp - u * 0.3), (rc * 1.0, -u * 0.1, zc1 - u * 0.06)], u * 0.05)
            part.sweep([(u * 0.05, s * xp, zp + u * 0.32), (u * 0.12, s * xp * 0.8, zc1 + u * 0.2), (u * 0.16, s * u * 0.1, 0.0 - u * 0.04)], [u * 0.025] * 3, "Dark", sides=7)
            if U.n > 1:                         # o conector na ponta, dentro do bloco do gimbal
                part.tube((u * 0.158, s * u * 0.14, -u * 0.039), (u * 0.161, s * u * 0.08, -u * 0.041), u * 0.035, "Dark", 12, caps=True)
    else:
        can(xp, 0.0, u * 0.21, zp - u * 0.45, zp + u * 0.30, bands=2 if q.q != 2 else 1)
        duct([(xp, 0.0, zp + u * 0.30), (xp * 0.85, u * 0.05, zc1 + u * 0.10), (rc * 0.7, 0.0, zc1 + u * 0.02)], u * 0.075)
        duct([(xp, u * 0.20, zp - u * 0.2), (xp, u * 0.33, zp - u * 0.21), (xp * 0.6, rc + u * 0.18, zp - u * 0.45), (0.0, rt + u * 0.17, zt - u * 0.22)], u * 0.06)
        if q.q <= 2:                            # o gerador de gás e o escape, ao lado do sino
            can(xp * 0.55, -xp * 0.80, u * 0.12, zp - u * 0.15, zp + u * 0.22, "Nozzle", 1)
            # o duto sai do centro do fundo do gerador, desce e entra de frente no cano do escape, com um colar em cada ponta
            g0, axis = Vector((xp * 0.55, -xp * 0.80, zp - u * 0.15)), Vector((xp, 0.0, zp - u * 0.64))
            way = Vector((axis.x - g0.x, axis.y - g0.y, 0.0)).normalized()
            g1 = axis - way * u * 0.068
            duct([g0, g0 - Vector((0, 0, u * 0.13)), (g0 + (axis - g0) * 0.36).to_2d().to_3d() + Vector((0, 0, zp - u * 0.50)), g1 - way * u * 0.13, g1], u * 0.05, "Nozzle")
            solid_lathe(part, [(u * 0.068, zp - u * 0.50), (u * 0.115, zp - u * 0.50), (u * 0.115, zp - u * 0.445), (0.0, zp - u * 0.445)], "Metal", 28, (xp, 0.0))      # o flange do escape, no fundo da bomba
            zl = zt - (L + zt) * (0.35 if not vac else 0.12)
            xl = min(re * 0.92, max(radius(zl) + u * 0.12, xp))
            part.sweep([(xp, 0.0, zp - u * 0.45), (xp, 0.0, zt), (xl, 0.0, (zt + zl) / 2), (xl, 0.0, zl)], [u * 0.07, u * 0.08, u * 0.09, u * 0.10], "Nozzle", sides=16)
            solid_lathe(part, [(0.0, zl + u * 0.02), (u * 0.088, zl + u * 0.02), (u * 0.088, zl)][::-1], "Dark", 24, (xl, 0.0))        # a boca do escape: o fundo escuro e a borda
            solid_lathe(part, [(u * 0.088, zl), (u * 0.112, zl), (u * 0.112, zl + u * 0.05), (u * 0.095, zl + u * 0.05)], "Metal", 24, (xl, 0.0))
        else:                                   # segunda bomba e o pré-queimador
            can(-xp, 0.0, u * 0.19, zp - u * 0.40, zp + u * 0.25)
            duct([(-xp, 0.0, zp + u * 0.25), (-xp * 0.8, 0.0, zc1 + u * 0.08), (-rc * 0.7, 0.0, zc1 + u * 0.02)], u * 0.09, "Nozzle")
            duct([(-xp, u * 0.15, zp - u * 0.2), (-xp * 0.6, -rc - u * 0.2, zp - u * 0.5), (0.0, -rt - u * 0.17, zt - u * 0.22)], u * 0.05, "Accent")
    for s in (-1, 1):                           # os atuadores do gimbal
        a = Vector((s * u * 0.22, u * 0.40, -u * 0.04)) if q.q != 3 else Vector((s * u * 0.40, 0.0, -u * 0.04))
        b = Vector((a.x * 1.2, a.y * 1.15, zc0))
        part.tube(a, a.lerp(b, 0.55), u * 0.05, "Body", 12, caps=True)
        part.tube(a.lerp(b, 0.5), b, u * 0.025, "GlossSilver", 10, caps=True)
        part.box((b.x * 0.8, b.y * 0.8, b.z), (u * 0.14, u * 0.14, u * 0.06), "Metal")
    return part, [("Exhaust", (0.0, 0.0, -L))]


# --- Peças de pilha -----------------------------------------------------------------------------------------------------------------------------

def mount(q):
    """A seção dos motores do 1º estágio: a saia e os pontos de fixação. A placa térmica, com os poços dos motores, entra em `plate`."""
    L = U.len["Mount"]
    part = artlib.Part(q.asset("Mount"))
    skin(part, 0.05, L - EDGE, q.q, [(0.05, 0.30, "Metal")] if q.q < 3 else [(0.05, 0.16, "Accent" if q.q == 4 else "Metal")], cut=cutouts(q, "Mount"))
    part.lathe([(RR - 0.012, 0.0), (RR, 0.012), (RR, 0.05)], "Metal", SEG)
    joint(part, L, 1, 0.1)
    for k in range(4):                          # onde a plataforma segura
        a = TAU * (k + 0.5) / 4
        c, s = math.cos(a), math.sin(a)
        part.box(((RR - 0.010) * c, (RR - 0.010) * s, 0.06), (0.020, 0.15, 0.10), "Metal", rotation_z=a)        # rasa: por dentro, batia nos poços dos motores
        part.tube(((RR - 0.012) * c, (RR - 0.012) * s, 0.06), ((RR + 0.012) * c, (RR + 0.012) * s, 0.06), 0.03, "Dark", 18, caps=True)
    raceway(part, 0.30, L, q.q)
    return part, [("Top", (0, 0, L))] + hardpoints(part, "Mount") + [(f"Engine_{k:02d}", (x, y, U.gimbal)) for k, (x, y) in enumerate(spots(q))]


def tank(q, name):
    """Tanque: o casco entre dois encaixes, com os domos no fundo deles. A faixa da empresa sai a cada tamanho no mesmo lugar, perto do topo."""
    L = U.len[name]
    part = artlib.Part(q.asset(name))
    top = L - 0.30
    h = {"TankS": 0.35, "TankM": 0.70, "TankL": 1.30}[name] if U.n == 1 else min(L * 0.23, 0.80)
    bands = {1: [(top - h, top, "Livery")], 2: [(top - h, top, "Livery"), (top - h - 0.16, top - h - 0.08, "Accent")],
             3: [(top - h, top, "Livery"), (top - h - 0.05, top - h, "Accent")], 4: [(top - h * 0.30, top, "Livery"), (0.30, 0.36, "Accent")]}[q.q]
    skin(part, EDGE, L - EDGE, q.q, bands, cut=cutouts(q, name))
    joint(part, 0.0, -1, 0.1)
    joint(part, L, 1, 0.1)
    if q.q == 4:                                # a onda da pintura: lâminas que sobem em volta do casco
        n = 144
        for k in range(n):
            a0, a1 = TAU * k / n, TAU * (k + 1) / n
            f = lambda a: h * (0.35 + 0.65 * (0.5 - 0.5 * math.cos(a * 2)))  # noqa: E731
            rr = RR + 0.0015
            z0 = top - h * 0.30
            part.quad([(rr * math.cos(a0), rr * math.sin(a0), z0 - f(a0)), (rr * math.cos(a1), rr * math.sin(a1), z0 - f(a1)), (rr * math.cos(a1), rr * math.sin(a1), z0), (rr * math.cos(a0), rr * math.sin(a0), z0)], "Livery", normal=(math.cos(a0), math.sin(a0), 0))
    raceway(part, 0.0, L, q.q)
    return part, [("Top", (0, 0, L))]


def interstage(q):
    """O interestágio, aberto em cima, onde entra o motor de vácuo: a parede, os reforços e os empurradores. Na geração 4, a parte de cima é
    vazada: o 2º estágio acende ainda preso, e a chama sai pelos vãos."""
    L = U.len["Interstage"]
    part = artlib.Part(q.asset("Interstage"))
    ri = RR - U.wall
    z_open = 1.28 if q.q == 4 else L - EDGE
    skin(part, EDGE, z_open, q.q, {1: [(0.9, 1.1, "Accent")], 2: [(0.5, 1.5, "Livery")], 3: [(1.2, 1.7, "Livery")], 4: [(0.4, 0.9, "Livery")]}[q.q], slot="Dark" if q.q == 2 else None, cut=cutouts(q, "Interstage"))
    joint(part, 0.0, -1, 0.1)
    dome = [(ri * math.cos(t), 0.02 + U.dome * math.sin(t)) for t in (math.pi / 2 * k / 14 for k in range(15))]
    part.lathe(dome, "Foil" if q.q >= 3 else "Metal", SEG)
    part.lathe([(ri, z_open if q.q == 4 else L), (ri, 0.02)], "Dark" if q.q != 2 else "Metal", SEG)
    if q.q == 4:                                # a treliça da separação a quente
        part.lathe([(RR, z_open), (ri, z_open)], "Metal", SEG)
        rm = RR - 0.012
        n = 20 * U.n
        for k in range(n):
            a, b = TAU * k / n, TAU * (k + 1) / n
            p = lambda t, z: (rm * math.cos(t), rm * math.sin(t), z)  # noqa: E731
            up = (math.cos(a), math.sin(a), 0)
            part.beam(p(a, z_open), p(b, L - 0.05), 0.016 / U.n ** 0.5, "GlossSilver", height=0.020, up=up)
            part.beam(p(b, z_open), p(a, L - 0.05), 0.016 / U.n ** 0.5, "GlossSilver", height=0.020, up=up)
        part.lathe([(RR, L - 0.07), (RR, L), (ri - 0.01, L), (ri - 0.01, L - 0.07), (RR, L - 0.07)], "Metal", SEG, smooth=False)
    else:
        part.lathe([(RR, L - EDGE), (RR, L)], "Metal", SEG)
        part.lathe([(RR, L), (ri, L)], "Metal", SEG)
    fd = U.frame
    for z in (0.55, 1.05) + ((L - 0.30,) if q.q != 4 else ()):
        frame(part, ri, z, 0.035, fd, segments=SEG)
    for k in range(24 * U.n):
        a = TAU * (k + 0.5) / (24 * U.n)
        part.box(((ri - 0.009) * math.cos(a), (ri - 0.009) * math.sin(a), (0.06 + z_open - 0.05) / 2), (0.018, 0.016, z_open - 0.11), "Metal", rotation_z=a)
    rp = min(0.022, (U.frame + 0.016) / 2)      # cabem na folga dos reforços, longe do bocal
    for k in range(4):                          # os empurradores, rentes à parede
        a = TAU * (k + 0.5) / 4
        c, s = (ri - rp - 0.006) * math.cos(a), (ri - rp - 0.006) * math.sin(a)
        solid_lathe(part, [(0.0, L - 0.42), (rp, L - 0.42), (rp, L - 0.12), (rp * 0.45, L - 0.12), (rp * 0.45, L - 0.02), (rp * 0.82, L - 0.02), (rp * 0.82, L - 0.004), (0.0, L - 0.004)], "Livery2" if q.q < 4 else "Accent", 18, (c, s))
    raceway(part, 0.0, z_open - 0.06, q.q)
    return part, [("Top", (0, 0, L))] + hardpoints(part, "Interstage")


def side_nose(q):
    """A ponta de um núcleo lateral: um trecho reto, onde prende o suporte, e a ogiva, com os motores de afastamento embutidos."""
    L = U.len["SideNose"]
    part = artlib.Part(q.asset("SideNose"))
    z0 = 0.37
    skin(part, EDGE, z0, q.q, cut=cutouts(q, "SideNose"))
    joint(part, 0.0, -1, 0.1)
    curve = artlib.ogive(RR, z0, L - z0, {1: 0.10, 2: 0.14, 3: 0.20, 4: 0.12}[q.q])
    cuts = [0] + [next(k for k, (_, z) in enumerate(curve) if z > z0 + (L - z0) * t) for t in (0.12, 0.42)] + [len(curve) - 1]
    for a, b, slot in zip(cuts, cuts[1:], (SKIN[q.q], "Livery", "Accent" if q.q == 4 else SKIN[q.q])):
        part.lathe(curve[a:b + 1], slot, SEG)
    for k in range(4):                          # os motores de afastamento, do lado de dentro e do de fora
        a = math.pi / 2 * (1 if k < 2 else -1) + (0.22 if k % 2 else -0.22)
        c, s = math.cos(a), math.sin(a)
        p = Vector(((RR - 0.012) * c, (RR - 0.012) * s, z0 - 0.06))
        part.tube(p, p + Vector((c, s, 0)) * 0.022, 0.030, "Metal", 24, caps=True)
        part.tube(p + Vector((c, s, 0)) * 0.020, p + Vector((c, s, 0)) * 0.0235, 0.020, "Dark", 20, caps=True)
    return part, [(n, p) for n, p in hardpoints(part, "SideNose")]


def side_link():
    """O suporte entre dois núcleos, em metros: duas sapatas, as barras e os empurradores que afastam o núcleo lateral. O pivô é o casco do
    núcleo central, no encaixe, e ele se estende em +Y até o casco do lateral."""
    part = artlib.Part(C.link)
    g = C.core_gap
    for y, s in ((0.0, 1), (g, -1)):
        part.box((0, y + s * 0.075, 0), (0.78, 0.07, 0.56), "Metal")
        part.box((0, y + s * 0.13, 0), (0.50, 0.06, 0.40), "Livery2")
        for x in (-0.33, 0.33):
            for z in (-0.22, 0.0, 0.22):
                part.tube((x, y + s * 0.105, z), (x, y + s * 0.135, z), 0.032, "Dark", 6, caps=True, smooth=False)
    for x in (-0.16, 0.16):                     # as barras em X, e o pino do meio
        part.tube((x, 0.14, -0.14), (x, g - 0.14, 0.14), 0.045, "Metal", 18)
        part.tube((x, 0.14, 0.14), (x, g - 0.14, -0.14), 0.045, "Metal", 18)
        part.tube((x - 0.07, g / 2, 0), (x + 0.07, g / 2, 0), 0.075, "Accent", 24, caps=True)
    part.tube((0, 0.10, 0), (0, g * 0.62, 0), 0.085, "Body", 28, caps=True)         # o empurrador
    part.tube((0, g * 0.60, 0), (0, g - 0.10, 0), 0.050, "GlossSilver", 24, caps=True)
    for x in (-0.28, 0.28):                     # os cabos, com a folga do desengate
        part.sweep([(x, 0.10, 0.18), (x, g * 0.35, 0.10), (x, g * 0.65, 0.10), (x, g - 0.10, 0.18)], [0.018] * 4, "Dark", sides=8)
    ys = [v.co.y for v in part.bm.verts]
    if min(ys) < 0.0 or max(ys) > g + 1e-6:
        PROBLEMS.append(f"{C.link}: passa do vão entre os núcleos")
    return finish(part, [("Core", (0.0, g, 0.0))], scale=False)


def mount_vac(q):
    """O anel do motor do 2º estágio: o cone de empuxo, as garrafas de gás e o ponto do gimbal."""
    L = U.len["MountVac"]
    part = artlib.Part(q.asset("MountVac"))
    skin(part, EDGE, L - EDGE, q.q, slot="Metal" if q.q < 3 else None)
    ri = joint(part, 0.0, -1)
    joint(part, L, 1, 0.1)
    z = U.vac_gimbal
    part.lathe([(ri, L - 0.17), (ri, 0.0)], "Dark", SEG)
    part.lathe([(0.0, L - 0.165), (ri, L - 0.17)], "Foil" if q.q >= 2 else "Metal", SEG)
    part.lathe([(0.08, z), (0.30, L - 0.166)], "Metal", 48)
    part.lathe([(0.0, z), (0.08, z)], "Metal", 48)
    for k in range(8):
        a = TAU * (k + 0.5) / 8
        part.beam((0.10 * math.cos(a), 0.10 * math.sin(a), max(z + 0.020, 0.020)), (0.40 * math.cos(a), 0.40 * math.sin(a), L - 0.172), 0.014, "Metal", height=0.03)
    for k in range(4):                          # garrafas de hélio
        a = TAU * k / 4 + 0.39
        c = Vector((0.43 * math.cos(a), 0.43 * math.sin(a), 0.095))
        roof = L - 0.168
        c.z = min(c.z, roof - 0.088)
        D.bottle(part, c, 0.072, slot="GlossBlack" if q.q >= 3 else "GlossSilver")
        part.lathe([(0.050, roof), (0.050, c.z + 0.050)], "Metal", 28, offset=(c.x, c.y))        # o berço, no teto, e o cano: antes, elas ficavam no ar
        f = Vector((math.cos(a), math.sin(a), 0))
        D.pipe(part, [c - f * 0.070 - Vector((0, 0, 0.005)), c - f * 0.092 - Vector((0, 0, 0.005)), Vector((c.x, c.y, roof + 0.002)) - f * 0.092], 0.006)
    raceway(part, 0.0, L, q.q)
    return part, [("Top", (0, 0, L)), ("Engine_00", (0, 0, z))]


def avionics(q):
    """O anel dos computadores, com as antenas no casco e, em cima, o convés com as caixas e o adaptador da carga."""
    L = U.len["Avionics"]
    part = artlib.Part(q.asset("Avionics"))
    skin(part, EDGE, L - EDGE, q.q, slot={1: "Livery2", 2: "Dark", 3: None, 4: None}[q.q], cut=cutouts(q, "Avionics"))
    joint(part, 0.0, -1, 0.1)
    ri = joint(part, L, 1)
    deck = L - 0.20
    part.lathe([(ri, L), (ri, deck)], "Dark", SEG)
    part.lathe([(ri, deck), (0.0, deck)], "Foil" if q.q >= 3 else "Body", SEG)
    solid_lathe(part, [(0.30, deck), (0.19, L - 0.025), (0.21, L - 0.025), (0.21, L - 0.004), (0.15, L - 0.004), (0.15, deck + 0.02), (0.0, deck + 0.02)], "Metal", 48)       # o adaptador da carga
    bolts(part, 0.18, L - 0.008, 18, 0.005)
    for k in range({1: 5, 2: 6, 3: 4, 4: 3}[q.q]):      # quanto mais nova, menos caixas e menores
        n = {1: 5, 2: 6, 3: 4, 4: 3}[q.q]
        a = TAU * (k + 0.5) / n
        w = {1: 0.17, 2: 0.14, 3: 0.12, 4: 0.12}[q.q]
        h = {1: 0.13, 2: 0.11, 3: 0.07, 4: 0.05}[q.q]
        R.put(part, 0.42 * math.cos(a), 0.42 * math.sin(a), deck, math.degrees(a), lambda: (
            R.rounded(part, 0, 0, 0.07, w / 2, 0.012, 0.0, h, ("Body", "Accent", "Livery2")[k % 3], bevel=0.008),
            [part.box((0.072, -w / 2 + 0.03 + j * 0.035, h * 0.45), (0.012, 0.018, 0.018), "Metal") for j in range(int((w - 0.03) / 0.035))]))
        g = 0.30                                # os cabos vão de uma caixa à outra: antes, passavam soltos por cima do convés
        part.transformed(Matrix.Translation((0, 0, deck)) @ Matrix.Scale(g, 4), lambda: D.cable(part, 0.42 / g, a + math.pi / n, math.pi / n - w / 2 / 0.42 + 0.012, 0.0))
    raceway(part, 0.0, L - 0.06, q.q)
    return part, [("Top", (0, 0, L))]


def nose(q):
    """O contorno da carenagem: 1, dois cones; 2, ogiva; 3, ogiva de ponta larga; 4, curva de menor arrasto (Haack)."""
    H, z0 = U.len["Fairing"], U.fairing_cyl
    if q == 1:
        tip = [(RR, z0), (RR * 0.62, z0 + 0.497 * (H - z0)), (0.11, H - 0.10)]
        pts = [tip[0]] + [(tip[0][0] + (tip[1][0] - tip[0][0]) * k / 4, tip[0][1] + (tip[1][1] - tip[0][1]) * k / 4) for k in range(1, 5)]
        pts += [(tip[1][0] + (tip[2][0] - tip[1][0]) * k / 4, tip[1][1] + (tip[2][1] - tip[1][1]) * k / 4) for k in range(1, 5)]
        return pts + [(0.11 * math.cos(t), H - 0.10 + 0.10 * math.sin(t)) for t in (math.pi / 2 * k / 8 for k in range(1, 9))]
    if q in (2, 3):
        return artlib.ogive(RR, z0, H - z0, 0.10 if q == 2 else 0.24)
    pts = []
    for k in range(49):
        x = (1 - k / 48) ** 1.6                 # passos mais finos perto da ponta
        th = math.acos(1 - 2 * x)
        pts.append((RR * math.sqrt(max(0.0, (th - math.sin(2 * th) / 2) / math.pi)), H - (H - z0) * x))
    pts[-1] = (0.0, H)
    return pts


def fairing(q, half):
    part = artlib.Part(q.asset(f"Fairing_{half}"))
    t0, t1 = (0.0, math.pi) if half == "A" else (math.pi, TAU)
    z0, w = U.fairing_cyl, U.fairing_wall
    curve = nose(q.q)
    outer = [(RR, 0.0)] + curve
    inner = offset_inward(outer, w)
    inner[0] = (RR - w, 0.0)
    slot = {1: "Body", 2: "Body", 3: "Dark", 4: "GlossWhite"}[q.q]
    b0, b1 = (0.30, 0.72) if U.n == 1 else (0.85, 1.57)
    part.lathe([(RR, 0.0), (RR, EDGE)], "Metal", SEG, t0, t1)
    part.lathe([(RR, EDGE), (RR, b0)], slot, SEG, t0, t1)
    part.lathe([(RR, b0), (RR, b1)], "Livery", SEG, t0, t1)
    part.lathe([(RR, b1), (RR, z0)], slot, SEG, t0, t1)
    if q.q == 1:                                # os cones, com a quina entre eles
        for a, b in ((0, 5), (4, 9), (8, len(curve))):
            part.lathe(curve[a:b], "Livery" if a == 8 else slot, SEG, t0, t1)
    else:
        cut = next(k for k, (r, _) in enumerate(curve) if r < 0.16)
        part.lathe(curve[:cut + 1], slot, SEG, t0, t1)
        part.lathe(curve[cut:], "Accent" if q.q == 4 else "Livery" if q.q == 2 else "Metal", SEG, t0, t1)
    part.lathe(inner[::-1], "Livery2" if q.q != 3 else "Metal", SEG, t0, t1)
    part.lathe([(RR - w, 0.0), (RR, 0.0)], "Metal", SEG, t0, t1)
    for theta, want in ((t0, -1.0), (t1, 1.0)):  # o corte, com a espessura fechada
        c, s = math.cos(theta), math.sin(theta)
        nrm = Vector((-s, c, 0)) * want
        for k in range(len(outer) - 1):
            quad = [(outer[k][0], outer[k][1]), (outer[k + 1][0], outer[k + 1][1]), (inner[k + 1][0], inner[k + 1][1]), (inner[k][0], inner[k][1])]
            pts = []
            for r, z in quad:
                v = Vector((r * c, r * s, z))
                if not pts or all((v - o).length > 1e-6 for o in pts):
                    pts.append(v)
            if len(pts) > 2:
                part.quad(pts, "Metal", normal=nrm)
    mid = (t0 + t1) / 2
    for k in range(5 * U.n):                    # travas ao longo do corte, por dentro
        z = 0.20 + k * 0.26
        rr = profile(inner, z) - 0.012          # antes, o raio era o do ponto seguinte da curva, e nos cones elas ficavam no ar
        for theta, way in ((t0, 1), (t1, -1)):
            a = theta + way * 0.07
            part.box((rr * math.cos(a), rr * math.sin(a), z), (0.035, 0.05, 0.07), "Accent" if k % 2 else "Metal", rotation_z=a)
    for z in [0.12 + 0.38 * k for k in range(int((z0 - 0.05 - 0.12) / 0.38) + 1)]:       # cavernas por dentro
        ro = RR - w
        part.lathe([(ro, z + 0.012), (ro - 0.018, z + 0.012), (ro - 0.018, z - 0.012), (ro, z - 0.012)], "Metal", SEG, t0 + 0.03, t1 - 0.03, smooth=False)
        for t, way in ((t0 + 0.03, -1), (t1 - 0.03, 1)):    # as pontas, fechadas: antes, eram um buraco escuro
            part.quad([(a * math.cos(t), a * math.sin(t), b) for a, b in ((ro, z + 0.012), (ro - 0.018, z + 0.012), (ro - 0.018, z - 0.012), (ro, z - 0.012))], "Metal", normal=(-math.sin(t) * way, math.cos(t) * way, 0))
    ribs = [0.12 + 0.38 * k for k in range(int((z0 - 0.05 - 0.12) / 0.38) + 1)]
    for j, (a, b) in enumerate(zip(ribs, ribs[1:])):        # a forração, entre as cavernas
        D.quilt(part, lambda h: RR - w, t0 + 0.14, t1 - 0.14, a + 0.03, b - 0.03, 5, 1, B.seeded(f"forro{q.q}{half}{j}"), 0.008, "Body" if q.q != 3 else "Livery2")
    return part, []


def profile(curve, z):
    """O raio de um contorno [(raio, altura)] na altura `z`."""
    pts = sorted((b, a) for a, b in curve)
    for (za, ra), (zb, rb) in zip(pts, pts[1:]):
        if za <= z <= zb and zb > za:
            return ra + (rb - ra) * (z - za) / (zb - za)
    return pts[0][1] if z < pts[0][0] else pts[-1][1]


# --- Acabamento, em metros --------------------------------------------------------------------------------------------------------------------------

FOOT = {"vent": (0.34, 0.46), "relief": (0.22, 0.24), "rcs": (0.46, 0.46), "camera": (0.22, 0.34), "patch": (0.29, 0.29), "manhole": (0.82, 0.82), "holddown": (0.36, 0.62), "hatch": (0.86, 1.26),
        "umbilical": (0.57, 0.49)}


def kit(q, name):
    """O que vai no casco de cada peça: [(tipo, ângulo em graus, altura em metros, escala, medidas da porta)]."""
    k, s, n, L = U.k, C.scale, U.n, C.lengths[name]
    small = n == 1
    door, tiny = (0.45 if small else 1.0 if n == 2 else 1.25), 0.40 if small else s
    if name == "Mount":
        zh = min(0.55, (0.30 + L / k) / 2 + 0.06) * k
        out = [("door", 360.0 * (j + 0.5 * (n == 2)) / (3 * n), zh, door, (0.40, 0.44)) for j in range(3 * n)]        # nenhuma embaixo do conduíte, em 180°
        out += [("umbilical", 180.0, 0.19 * k, 0.21 if small else s, None)]
        return out + ([] if small else [("holddown", 45.0 + 90.0 * j, 0.215 * k, s, None) for j in range(4)])
    if name.startswith("Tank"):
        z = L - 0.155 * k
        return [("vent", 140.0, z, s, None), ("vent", 220.0, z, s, None), ("relief", 118.0, z, tiny, None), ("relief", -40.0, 0.18 * k, tiny, None), ("door", 40.0, 0.17 * k, door * 0.8, (0.36, 0.36)),
                ("manhole", 140.0, 0.165 * k, 0.20 if small else 0.80 if n == 2 else 1.15, None)]
    if name == "Interstage":
        z = (0.42 if n < 3 else 0.30) * k
        return [("hatch", 0.0, z, 0.20 if small else s, None), ("camera", 36.0, z, s, None), ("camera", 216.0, z, s, None)]
    if name == "Avionics":
        z = L * 0.5
        return [("rcs", a, z, s, None) for a in (45.0, 135.0, 225.0, 315.0)] + [("door", a, z, door * 0.8, (0.34, 0.36)) for a in (0.0, 90.0, 270.0)] + [("patch", a, z, tiny, None) for a in (22.0, 112.0, 248.0, 338.0)]
    if name == "SideNose":
        return [("door", a, 0.17 * k, door * 0.8, (0.36, 0.40)) for a in (0.0, 180.0)] + [("camera", a, 0.17 * k, s, None) for a in (35.0, 215.0)]
    return []


def cutouts(q, name):
    """Os recortes das longarinas da chapa rebitada, na unidade do desenho."""
    out = []
    for kind, a, z, s, size in kit(q, name) if q.q == 1 else ():
        w, h = (size[0] + 0.09, size[1] + 0.09) if kind == "door" else FOOT[kind]
        e = 0.014 + 0.009 / U.n
        out.append((math.radians(a), w * s / U.k / 2 + e, (z - h * s / 2) / U.k - 0.012, (z + h * s / 2) / U.k + 0.012))
    return out


def details(part, q, name):
    """As peças da biblioteca, com a malha já em metros."""
    k, R = U.k, C.radius
    lift = 0.0021 * k if q.q == 3 else 0.0      # no carbono, por cima das fitas, numa base própria
    hull = lambda z: R + lift  # noqa: E731
    items = kit(q, name) if name in C.lengths and name != "Fairing" else []
    metal = "Body" if q.q == 3 else "Metal"
    for kind, a, z, s, size in items:
        a = math.radians(a)
        if lift:
            w, h = (size[0] + 0.07, size[1] + 0.07) if kind == "door" else FOOT[kind]
            if kind != "manhole":
                D.pad(part, lambda h_: R, a, z, w * s + 0.004 * k, h * s + 0.004 * k, lift, "Dark", 0.05 * s)
        if kind == "door":
            D.mini(part, hull, s, D.door, a, z, *size, metal, "Metal" if q.q == 3 else "Dark", 0.05)
        elif kind == "vent":
            D.mini(part, hull, s, D.vent, a, z, "GlossWhite")
        elif kind == "rcs":
            D.mini(part, hull, s, D.rcs, a, z)
        elif kind == "manhole":
            D.mini(part, hull, s, D.manhole, a, z, 0.32, metal)
        elif kind == "hatch":
            D.mini(part, hull, s, D.hatch, a, z, 0.70, 1.10, rails=False)
        elif kind == "holddown":
            part.transformed(Matrix.Translation((0, 0, z - 0.31 * s)) @ Matrix.Scale(s, 4), lambda: D.holddown(part, lambda h_: (R + lift) / s, a, 0.0, 0.62, 0.36, 0.070))
        elif kind == "umbilical":
            pair = ("Livery", "Accent") if q.q < 4 else ("Livery", "Livery2")
            D.mini(part, hull, s, D.umbilical, a, z, 0.50, 0.42, [(-0.115, 0.06, 0.082, pair[0]), (0.115, 0.06, 0.082, pair[1])], [(y, -0.115, 0.030) for y in (-0.10, 0.0, 0.10)], face=0.040)
        else:
            D.mini(part, hull, s, {"relief": D.relief, "camera": D.camera, "patch": D.patch}[kind], a, z)
    if name in ("Mount", "Interstage", "Avionics", "SideNose") or name.startswith("Tank"):
        L = C.lengths[name]
        if q.q in (2, 4):                       # os rebites dos anéis de encaixe; a chapa Q1 já tem os dela, e o carbono é colado
            busy = [(math.radians(a), (FOOT[t][0] if t != "door" else m[0] + 0.07) * s / 2 / R + 0.01, z - (FOOT[t][1] if t != "door" else m[1] + 0.07) * s / 2, z + (FOOT[t][1] if t != "door" else m[1] + 0.07) * s / 2) for t, a, z, s, m in items]
            top = U_open(q) if name == "Interstage" else L
            for z in ([] if name == "Mount" else [0.050 * k]) + ([] if name == "SideNose" else [top - 0.050 * k]):
                D.stud_ring(part, hull, z, round(66 * k ** 0.6), 0.0045 * k ** 0.6, 0.0025 * k ** 0.6, "Metal",
                            skip=lambda a: abs(math.remainder(a - math.pi, TAU)) < 0.12 or any(abs(math.remainder(a - w, TAU)) < h and lo - 0.02 < z < hi + 0.02 for w, h, lo, hi in busy))
    if name == "Mount":
        plate(part, q)
    elif name in ("Engine", "EngineVac"):
        vac = name == "EngineVac"
        e = q.vac if vac else q.engine
        u = 0.22 * k if vac else e.exit_d / 2 * (1.035 if q.q == 3 else 1.0)
        zt = -0.36 * (k if vac else e.length)
        g = 0.5 if U.n == 1 else 1.0
        kw = {3: dict(deg=225.0, first=(0.0, 1.0, 0.17), second=(0.0, -1.0, 0.17)), 4: dict(deg=305.0, second=(-1.0, 0.0, 0.19))}.get(q.q, {})
        part.transformed(Matrix.Scale(g, 4), lambda: D.electronics(part, e.exit_d / 2 / g, -e.length / g, u / g, zt / g, **kw))
    elif name.startswith("Fairing"):
        fairing_details(part, q, name[-1])


def U_open(q):
    """Até onde vai a parede fechada do interestágio, em metros."""
    return (1.28 if q.q == 4 else U.len["Interstage"]) * U.k


def well(q):
    """O raio do poço de cada motor na placa térmica: a bomba, mais uma folga, sem encostar no poço vizinho nem no casco."""
    g = 0.33 if U.n == 1 else 1.0
    spots_ = q.engine_spots()
    u = q.engine.exit_d / 2 * (0.93 * 1.035 if q.q == 3 else 1.0)
    near = min((math.dist(a, b) for i, a in enumerate(spots_) for b in spots_[:i]), default=99.0) / 2 - 0.006 * U.k ** 0.5
    return min(u + 0.045 * g, near, C.radius - 0.012 * U.k - max(math.hypot(*s) for s in spots_) - 0.004), g


def plate(part, q):
    """A placa térmica, com um poço para cada motor. Antes, ela era fechada, e as bombas a atravessavam."""
    rw, g = well(q)
    u, R = q.engine.exit_d / 2 * (1.035 if q.q == 3 else 1.0), C.radius - 0.012 * U.k
    spots_ = q.engine_spots()
    far = max(math.hypot(*s) for s in spots_)
    seams = []
    if q.engines > 1:                           # as emendas, do casco até o vão entre dois poços do anel de fora
        ring = [math.atan2(y, x) for x, y in spots_ if math.hypot(x, y) > far - 1e-6]
        for a in ring:
            m = a + math.pi / len(ring)
            gap = min(math.hypot(x - far * math.cos(m), y - far * math.sin(m)) for x, y in spots_)
            if gap > rw + 0.05 * g and R - far > 0.16 * g:
                seams.append((m, far / g, (R - 0.03 * g) / g))
    part.transformed(Matrix.Scale(g, 4), lambda: D.engine_plate(part, [(x / g, y / g) for x, y in spots_], R / g, 0.0, C.gimbal_z / g, rw / g, (0.305 * u / g, 0.345 * u / g, 0.020 * u / g), seams, 144))


def fairing_details(part, q, half):
    """A cinta da emenda com os fechos, a escotilha ou a antena, as portas, as saídas de ar e os rebites."""
    k, s, H = U.k, C.scale, C.lengths["Fairing"]
    outer = [(C.radius, 0.0)] + [(r * k, z * k) for r, z in nose(q.q)]
    ro = lambda z: profile(outer, z)  # noqa: E731
    t0 = 0.0 if half == "A" else math.pi
    g = 0.5 if U.n == 1 else 1.0 if U.n == 2 else 1.3
    b0, b1 = (0.30, 0.72) if U.n == 1 else (0.85, 1.57)
    zm, z1 = (b0 + b1) / 2 * k, C.fairing_cyl
    step = 0.38 * k ** 0.75
    for edge, way in ((t0, 1), (t0 + math.pi, -1)):
        latches = [0.17 * k + step * j for j in range(60) if 0.17 * k + step * j < H * 0.74]
        part.transformed(Matrix.Scale(g, 4), lambda: D.fairing_seam(part, lambda h: ro(h * g) / g, edge, way, H * 0.80 / g, [z / g for z in latches], 110, "Metal"))
    mid = t0 + math.pi / 2
    if half == "A":
        D.mini(part, ro, 0.20 if U.n == 1 else s, D.hatch, mid, zm, 0.70, 1.10, rails=False)
    else:
        D.mini(part, ro, 0.45 if U.n == 1 else s, D.patch, mid, zm)
    ds = 0.45 if U.n == 1 else s
    for side in (-1, 1):
        D.mini(part, ro, ds, D.door, mid + side * 0.62, zm, 0.36, 0.40, "Metal" if q.q == 3 else "GlossWhite", "Metal", 0.05)
    f = 0.42 if U.n == 1 else s
    for j in range(5):                          # as saídas de ar, com a lâmina que só abre para fora
        a, z = t0 + math.pi * (j + 0.5) / 5, 0.145 * k
        D.pad(part, ro, a, z, 0.30 * f, 0.16 * f, 0.005 * f, "Metal", 0.07 * f)
        D.pad(part, ro, a, z, 0.24 * f, 0.10 * f, 0.009 * f, "Dark", 0.05 * f)
        D.pad(part, ro, a, z + 0.015 * f, 0.22 * f, 0.05 * f, 0.016 * f, "Metal", 0.02 * f)
    D.stud_ring(part, ro, 0.060 * k, round(33 * k ** 0.6), 0.0045 * k ** 0.6, 0.0025 * k ** 0.6, "Dark", t0=t0 + 0.10, t1=t0 + math.pi - 0.10)


# --- Conferências ---------------------------------------------------------------------------------------------------------------------------------

def to_metres(part):
    """Da unidade do desenho para metros: os vértices e também a UV, que é em metros."""
    if U.k != 1.0:
        for v in part.bm.verts:
            v.co *= U.k
        for f in part.bm.faces:
            for loop in f.loops:
                loop[part.uv].uv *= U.k


def finish(part, socks, scale=True):
    if scale:
        to_metres(part)
    PROBLEMS.extend(encaixe.report(part) + encaixe.loose_ends(part))
    obj = part.build(mirror_y=K.FBX_MIRROR_Y)
    for s, p, *yaw in socks:
        artlib.socket(obj, s, p, K.FBX_MIRROR_Y, *(math.radians(y) for y in yaw))
    return obj


def adapter(name, top, length):
    """O adaptador entre dois diâmetros: o encaixe da classe de baixo, o cone nervurado e o encaixe da classe de cima."""
    low = C
    part = artlib.Part(name)

    wide, slope = low.radius, (low.radius - P.CLASSES[top].radius) / length      # num cone deitado, o fundo mais alto furava a parede e aparecia como um anel preto
    deep = min(0.16, (0.055 * wide / RR / slope * 0.72) / (wide / RR))

    def ring(cls, z, up):
        use(cls)
        part.transformed(Matrix.Translation((0, 0, z)) @ Matrix.Diagonal((U.k, U.k, U.k, 1.0)), lambda: joint(part, 0.0, up, 0.1, deep))
        return cls.radius, EDGE * U.k
    r0, e0 = ring(low, 0.0, -1)
    r1, e1 = ring(P.CLASSES[top], length, 1)
    use(low)
    z0, z1 = e0, length - e1
    at = lambda z: r0 + (r1 - r0) * (z - z0) / (z1 - z0)  # noqa: E731
    t = length / 2.40
    for a, b, slot in ((z0, 0.75 * t, "Body"), (0.75 * t, 1.15 * t, "Livery"), (1.15 * t, 1.25 * t, "Accent"), (1.25 * t, z1, "Body")):
        part.lathe([(at(a), a), (at(b), b)], slot, SEG)
    for k in range(32):                         # as nervuras, ao longo do cone
        a = TAU * (k + 0.5) / 32
        c, s = math.cos(a), math.sin(a)
        part.beam((at(z0 + 0.03) * c, at(z0 + 0.03) * s, z0 + 0.03), (at(z1 - 0.03) * c, at(z1 - 0.03) * s, z1 - 0.03), 0.045, "Metal", height=0.035, up=(c, s, 0))
    for z in (0.70 * t, 1.30 * t):
        part.lathe([(at(z), z - 0.02), (at(z) + 0.03, z - 0.02), (at(z) + 0.03, z + 0.02), (at(z), z + 0.02)], "Metal", SEG, smooth=False)
    size = 0.42 if low.letter == "M" else 0.75
    for k in range(4):                          # as portas, entre duas nervuras
        D.mini(part, at, size, D.door, TAU * k / 4, 0.40 * t, 0.30, 0.42, "Metal", "Dark", 0.05)
    vs = [v.co for v in part.bm.verts]
    if min(v.z for v in vs) < -2e-3 or max(v.z for v in vs) > length + 2e-3 or max(math.hypot(v.x, v.y) for v in vs) > r0 + low.protrusion:
        PROBLEMS.append(f"{name}: fora das medidas")
    return finish(part, [("Top", (0.0, 0.0, length))], scale=False)


PROBLEMS = []               # tudo o que ficou fora do lugar, para mostrar de uma vez


def make(q, name):
    if name in ("Engine", "EngineVac"):
        part, socks = engine(q, name == "EngineVac")
    elif name.startswith("Fairing"):
        part, socks = fairing(q, name[-1])
    elif name.startswith("Tank"):
        part, socks = tank(q, name)
    else:
        part, socks = {"Mount": mount, "MountVac": mount_vac, "Interstage": interstage, "Avionics": avionics, "SideNose": side_nose}[name](q)
    to_metres(part)
    details(part, q, name)
    BMS[part.name] = part.bm.copy()
    vs = [v.co for v in part.bm.verts]
    lo, hi = min(v.z for v in vs), max(v.z for v in vs)
    reach = max(math.hypot(v.x, v.y) for v in vs)
    who = part.name
    if name.startswith("Engine"):
        e = q.vac if name == "EngineVac" else q.engine
        if abs(lo + e.length) > 1e-3 or hi > 0.002 * U.k or reach > e.exit_d / 2 + 0.001 * U.k:
            PROBLEMS.append(f"{who}: z de {lo:.3f} a {hi:.3f}, raio {reach:.3f} (saída em {-e.length}, raio {e.exit_d / 2})")
    else:
        L = C.lengths[name.split("_")[0]]
        floor = -0.07 * U.k if name == "Mount" else 0.0
        if lo < floor - 2e-3 or hi > L + 2e-3 or hi < L - 2e-3 or reach > C.radius + C.protrusion + 1e-4:
            PROBLEMS.append(f"{who}: z de {lo:.3f} a {hi:.3f} (0 a {L}), raio {reach:.3f} (até {C.radius + C.protrusion})")
    return finish(part, [(s, tuple(v * U.k for v in p)) for s, p in socks] + [(s, p, yaw) for s, (p, yaw) in C.hull_sockets(name).items()], scale=False)


BMS = {}                    # a malha de cada peça, em metros, para as conferências entre peças


def check_engines(q):
    """Cada motor contra a peça em que se prende: fora do teto, onde ele encosta, nada se cruza. A do 1º estágio tem todos os motores iguais, e basta
    conferir o do meio e um de cada anel."""
    import pad_props as PP
    seen, todo = set(), []
    for x, y in q.engine_spots():
        r = round(math.hypot(x, y), 3)
        if r not in seen or q.engines <= 9:
            seen.add(r)
            todo.append(("Mount", "Engine", (x, y, C.gimbal_z)))
    todo += [("MountVac", "EngineVac", (0.0, 0.0, C.vac_gimbal_z)), ("Interstage", "EngineVac", (0.0, 0.0, C.lengths["Interstage"] + C.vac_gimbal_z))]
    for host, eng, p in todo:
        a, b = PP.triangulated(BMS[q.asset(host)]), PP.triangulated(BMS[q.asset(eng)])
        b.transform(Matrix.Translation(p))
        a.faces.ensure_lookup_table()
        b.faces.ensure_lookup_table()
        bad = [c for i, j in BVHTree.FromBMesh(b).overlap(BVHTree.FromBMesh(a)) for c in (*PP.crossings(b.faces[i], a.faces[j]), *PP.crossings(a.faces[j], b.faces[i])) if c.z < p[2] - 0.004 * U.k]
        if bad:
            PROBLEMS.append(f"o {eng} do {q.preset} atravessa o {host}, em {len(bad)} pontos, ex. {[tuple(round(v, 2) for v in c) for c in bad[:3]]}")
        a.free()
        b.free()


def check_fit(q, objs):
    """O motor de vácuo, com o gimbal da classe para qualquer lado, não toca no interestágio nem no domo."""
    vac = [v.co for v in objs[q.asset("EngineVac")].data.vertices]
    z0 = C.lengths["Interstage"] + C.vac_gimbal_z
    clear = C.radius - C.interstage_wall - C.interstage_frame
    tilt = math.radians(C.gimbal_tilt)
    side = clear - max(math.hypot(v.x, v.y) * math.cos(tilt) - v.z * math.sin(tilt) for v in vac)
    low = min(z0 + v.z * math.cos(tilt) - math.hypot(v.x, v.y) * math.sin(tilt) for v in vac) - C.dome - 0.02 * U.k
    print(f"{q.preset}: motor de vácuo a {side * 100:.1f} cm dos reforços e {low * 100:.0f} cm do domo, com {C.gimbal_tilt:g}° de gimbal")
    return side, low


# --- Revisão ------------------------------------------------------------------------------------------------------------------------------------------

def inst(objs, name, x, y, z, rot=None):
    flip = -1 if K.FBX_MIRROR_Y else 1
    o = bpy.data.objects.new("Vista_" + name, objs[name].data)
    o.matrix_world = Matrix.Translation((x, flip * y, z)) @ (rot or Matrix())
    bpy.context.scene.collection.objects.link(o)
    return o


def assemble(q, objs, x, y, z=None, gap=0.0, open_fairing=0.0, upto=99):
    """Monta o pré-definido pelos encaixes; `gap` afasta as peças, para a vista explodida."""
    out = []
    z = C.rest if z is None else z
    for k, (name, zz) in enumerate(C.stack_z()[0][:upto]):
        zz = z + zz + gap * k
        if name == "Fairing":
            for s, h in ((1, "A"), (-1, "B")):
                out.append(inst(objs, q.asset(f"Fairing_{h}"), x, y + s * open_fairing, zz))
            continue
        out.append(inst(objs, q.asset(name), x, y, zz))
        if name == "Mount":
            out += [inst(objs, q.asset("Engine"), x + a, y + b, zz + C.gimbal_z - gap * 0.9) for a, b in q.engine_spots()]
        elif name == "MountVac":
            out.append(inst(objs, q.asset("EngineVac"), x, y, zz + C.vac_gimbal_z - gap * 0.45))
    return out


def triple(q, objs, x=0.0, y=0.0, z=None):
    """O pré-definido com os dois núcleos laterais, presos pelos suportes nos encaixes Side_A e Side_B."""
    z = C.rest if z is None else z
    out = assemble(q, objs, x, y, z)
    step = C.diameter + C.core_gap
    heights = [C.side["Mount"], C.lengths["Mount"] + sum(C.lengths[t] for t in C.stack1) + C.side["Interstage"]]
    for s in (1, -1):
        zz = z
        for name in C.side_stack:
            out.append(inst(objs, q.asset(name), x, y + s * step, zz))
            if name == "Mount":
                out += [inst(objs, q.asset("Engine"), x + a, y + s * step + b, zz + C.gimbal_z) for a, b in q.engine_spots()]
            zz += C.lengths[name]
        for h in heights:
            out.append(inst(objs, C.link, x, y + s * C.radius, z + h, Matrix.Rotation(0.0 if s > 0 else math.pi, 4, "Z")))
    return out


def big_scene(objs):
    for o in objs.values():
        o.hide_render = True
    shoot = B.review_scene(list(objs.values()), sun_yaw=60.0)
    bpy.data.objects["Ground"].data.materials[0].node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.34, 0.34, 0.34, 1)
    return shoot


def mixed(objs, recipe, x=0.0, y=0.0):
    """Um foguete com peças de qualidades diferentes: [(peça, índice da qualidade)], de baixo para cima."""
    out, z = [], C.rest
    for name, k in recipe:
        q = C.qualities[k]
        for a in (("Fairing_A", "Fairing_B") if name == "Fairing" else (name,)):
            out.append(inst(objs, q.asset(a), x, y, z))
        if name == "Mount":
            out += [inst(objs, q.asset("Engine"), x + a, y + b, z + C.gimbal_z) for a, b in q.engine_spots()]
        if name == "MountVac":
            out.append(inst(objs, q.asset("EngineVac"), x, y, z + C.vac_gimbal_z))
        z += C.lengths[name]
    return out


def review(objs):
    """As vistas são as mesmas em toda classe: as posições e as câmeras estão na unidade do desenho."""
    k = U.k
    shoot = big_scene(objs)
    if "--rascunho" in sys.argv:                # um quarto dos pontos e poucas amostras, para corrigir sem esperar
        bpy.context.scene.render.resolution_percentage, bpy.context.scene.cycles.samples = 100, 16
    only = next((v.split("=")[1].split(",") for v in sys.argv if v.startswith("--shots=")), [])
    qs, sets = C.qualities, {}
    H = C.rest + C.stack_z()[1]
    sets["quatro"] = [o for j, q in enumerate(qs) for o in assemble(q, objs, 0.0, (j - 1.5) * H * 0.215)]
    gap = 0.049 * H
    for q in qs:                                # a vista explodida, deitada para caber
        pile = assemble(q, objs, 0.0, 0.0, 0.0, gap=gap, open_fairing=0.75 * k)
        for o in pile:
            o.matrix_world = Matrix.Translation((0, 0, 2.0 * k)) @ Matrix.Rotation(math.radians(90), 4, "X") @ o.matrix_world
        sets[f"Q{q.q}_explodido"] = pile
    top = max(max(q.engine.length, q.vac.length) for q in qs) + 0.07 * k
    sets["motores"] = [inst(objs, q.asset(n), 0.0, ((j - 1.5) * 2.1 + (-0.5 if n == "Engine" else 0.5)) * k, top) for j, q in enumerate(qs) for n in ("Engine", "EngineVac")]
    kero = {"Mount": 2, "TankL": 0, "TankM": 1, "Interstage": 3, "MountVac": 1, "TankUpper": 2, "Avionics": 0, "Fairing": 3}      # todo de querosene
    recipe, seen = [], 0
    for name in C.stack:
        recipe.append((name, 2 if name == "TankM" and "MountVac" in [n for n, _ in recipe] else 1 if name == "TankL" and seen else kero[name]))
        seen += name == "TankL"
    sets["misto"] = mixed(objs, recipe)
    sets["bases"], sets["interestagios"] = [], []
    for j, q in enumerate(qs):                  # a base de cada um, de baixo
        sets["bases"] += assemble(q, objs, 0.0, (j - 1.5) * 1.9 * k, 2.4 * k, upto=2)
        sets["interestagios"] += [inst(objs, q.asset("Interstage"), 0.0, (j - 1.5) * 1.7 * k, 0.0), inst(objs, q.asset("Avionics"), -2.0 * k, (j - 1.5) * 1.7 * k, 1.0 * k)]
    h = H / 19.35                               # as vistas do foguete inteiro seguem a altura dele
    shots = [("quatro", (34.0, -7.0, 5.0), (0.0, 0.0, 9.6), 33, h), ("motores", (9.0, -1.0, 1.7), (0.0, 0.0, 0.75 if k == 1 else 0.95), 36, k, 0.1), ("bases", (7.0, -1.2, 0.6), (0.0, 0.0, 2.4), 32, k, 0.2),
             ("interestagios", (4.6, -2.2, 4.4), (-0.6, 0.0, 0.8), 30, k, 0.1), ("misto", (27.0, -9.0, 4.0), (0.0, 0.0, 9.6), 27, h)]
    for q in qs:                                # os closes de cada qualidade: a base, um tanque com o interestágio e o anel com a carenagem, de lado e de frente
        tk = C.stack2[-1] if U.n == 1 else "TankS"
        zt = U.len[tk]
        row = [inst(objs, q.asset("Mount"), 0.0, -1.6 * k, 1.6 * k), *(inst(objs, q.asset("Engine"), x, y - 1.6 * k, 1.6 * k + C.gimbal_z) for x, y in q.engine_spots()),
               inst(objs, q.asset(tk), 0.0, 0.0, 0.0), inst(objs, q.asset("Interstage"), 0.0, 1.6 * k, 0.0), inst(objs, q.asset("Avionics"), 0.0, 3.2 * k, 0.0),
               inst(objs, q.asset("Fairing_A"), 0.0, 3.2 * k, U.len["Avionics"] * k, Matrix.Rotation(rad90, 4, "Z")), inst(objs, q.asset("Fairing_B"), 0.0, 3.2 * k, U.len["Avionics"] * k, Matrix.Rotation(rad90, 4, "Z"))]
        turn = [inst(objs, q.asset(tk), 0.0, 0.0, 0.0, Matrix.Rotation(rad90 * -1.55, 4, "Z")), inst(objs, q.asset("Mount"), 0.0, -1.6 * k, 0.6 * k, Matrix.Rotation(math.pi, 4, "Z")), inst(objs, q.asset("Interstage"), 0.0, 1.6 * k, 0.0, Matrix.Rotation(rad90 * 2.2, 4, "Z")),
                inst(objs, q.asset("Avionics"), 0.0, 3.2 * k, 0.0, Matrix.Rotation(-rad90 * 0.5, 4, "Z")), inst(objs, q.asset("MountVac"), 0.0, 4.8 * k, 0.9 * k), inst(objs, q.asset("EngineVac"), 0.0, 4.8 * k, 0.9 * k + C.vac_gimbal_z)]
        sets[f"Q{q.q}_frente"], sets[f"Q{q.q}_costas"] = row, turn
        sets[f"Q{q.q}_dentro"] = [inst(objs, q.asset("Fairing_A"), 0.0, 0.0, 0.0, Matrix.Rotation(-rad90, 4, "Z")), inst(objs, q.asset("Avionics"), 0.0, 1.7 * k, 0.0)]
        shots += [(f"Q{q.q}_frente", (6.8, 0.9, 1.6), (0.0, 0.85, 0.95), 42, k, 0.1), (f"Q{q.q}_costas", (6.0, 2.2, 1.0), (0.0, 1.6, 0.75), 30, k, 0.1), (f"Q{q.q}_fundo", (2.6, -1.9, 0.75), (0.0, -1.6, 1.75), 30, k, 0.2),
                  (f"Q{q.q}_dentro", (3.4, 0.9, 2.5), (0.0, 0.85, 0.55), 30, k, 0.1)]
        sets[f"Q{q.q}_fundo"] = row
    shots += [(f"Q{q.q}_explodido", (24.0, 8.0, 6.0), (0.0, 11.6, 1.7), 28, h) for q in qs]
    for a, (name, length, _) in C.adapters.items():     # o adaptador, com um 2º estágio da classe de cima
        tk = "TankM" if k < 4.0 else "TankS"
        base = [inst(objs, qs[1].asset(tk), 0.0, 0.0, 0.0), inst(objs, a, 0.0, 0.0, C.lengths[tk]), inst(objs, a, 1.0 * k, 2.9 * k, 0.0)]
        sets["adaptador"] = base
        shots.append(("adaptador", (5.2, -1.6, 4.4), (0.2, 1.1, 1.5), 28, k, 0.1))
    if C.side:
        step = C.diameter + C.core_gap
        sets["triplo"] = [o for j, q in enumerate(qs) for o in triple(q, objs, 0.0, (j - 1.5) * 29.0)]
        sets["triplo_base"] = triple(qs[3], objs, 0.0, 0.0, 6.0)
        sets["triplo_suporte"] = triple(qs[1], objs)
        top = C.rest + C.lengths["Mount"] + sum(C.lengths[t] for t in C.stack1)
        shots += [("triplo", (185.0, -35.0, 22.0), (0.0, 0.0, 54.0), 30, 1.0), ("triplo_base", (25.0, -9.0, 2.2), (0.0, 0.0, 8.6), 30, 1.0, 0.2),
                  ("triplo_suporte", (8.5, step * 0.5 + 0.35, top + 2.6), (0.0, step * 0.5, top + 0.75), 62, 1.0, 0.5)]
    for group in sets.values():
        for o in group:
            o.hide_render = True
    tag = "" if C is P.SMALL else f"{C.letter}_"
    for name, eye, target, lens, size, *expo in shots:
        if only and name not in only:
            continue
        for o in sets[name]:
            o.hide_render = False
        shoot(OUT / f"review_parts_{tag}{name}.png", tuple(v * size for v in eye), tuple(v * size for v in target), lens, *expo)
        for o in sets[name]:
            o.hide_render = True


def main(cls=P.SMALL):
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    artlib.reset_scene()
    OUT.mkdir(parents=True, exist_ok=True)
    use(cls)
    objs = {}

    def done(name, obj):
        objs[name] = obj
        print(f"{name:28s} tri={artlib.triangle_count(obj):7d}  slots={[m.name for m in obj.data.materials]}")
        if "--no-export" not in args:
            export(obj)
        for c in obj.children:
            c.name = f"{name}:{c.name}"
    for q in cls.qualities:
        for part in cls.part_names():
            done(q.asset(part), make(q, part))
        check_engines(q)
        side, low = check_fit(q, objs)
        if side < 0.0 or low < 0.05:
            PROBLEMS.append(f"{q.preset}: o motor de vácuo bate no interestágio")
        print(f"{q.preset}: {cls.rest + cls.stack_z()[1]:.2f} m, secos {cls.dry_masses(q)} kg")
    for name, (top, length, _) in cls.adapters.items():
        done(name, adapter(name, top, length))
    if cls.link:
        done(cls.link, side_link())
    if PROBLEMS:
        raise SystemExit("Peças fora das medidas:\n  " + "\n  ".join(PROBLEMS))
    if "--review" in args:
        review(objs)


if __name__ == "__main__":
    main()
