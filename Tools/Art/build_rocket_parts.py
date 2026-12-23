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

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artlib  # noqa: E402
import build_hangar as B  # noqa: E402
import kestrel9_params as K  # noqa: E402
import props as R  # noqa: E402
import rocket_parts_params as P  # noqa: E402
from build_kestrel9 import export, frame, offset_inward  # noqa: E402
from lab_props import solid_lathe  # noqa: E402

OUT = B.OUT
TAU = 2 * math.pi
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


def joint(part, z, up, dome=None):
    """O encaixe padrão: a cinta, a flange com os parafusos e o fundo. `up`: +1 no topo da peça, −1 embaixo. `dome`: quanto o domo do tanque
    fica para dentro no meio. Nada passa do plano do encaixe."""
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
    depth = 0.16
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


def skin(part, z0, z1, q, bands=(), slot=None):
    """O casco entre duas cintas, com a construção de cada geração: 1, chapa rebitada com longarinas por fora; 2, alumínio soldado em anéis;
    3, fibra de carbono enrolada em espiral; 4, pele lisa de painéis com as emendas rentes."""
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
            for c0, c1 in zip(cuts, cuts[1:]):
                part.box(((RR + 0.003) * math.cos(a), (RR + 0.003) * math.sin(a), (c0 + c1) / 2), (0.014, 0.018 / U.n, c1 - c0 - 0.01), at((c0 + c1) / 2), rotation_z=a)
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
    else:
        can(xp, 0.0, u * 0.21, zp - u * 0.45, zp + u * 0.30, bands=2 if q.q != 2 else 1)
        duct([(xp, 0.0, zp + u * 0.30), (xp * 0.85, u * 0.05, zc1 + u * 0.10), (rc * 0.7, 0.0, zc1 + u * 0.02)], u * 0.075)
        duct([(xp, u * 0.18, zp - u * 0.2), (xp * 0.6, rc + u * 0.18, zp - u * 0.45), (0.0, rt + u * 0.17, zt - u * 0.22)], u * 0.06)
        if q.q <= 2:                            # o gerador de gás e o escape, ao lado do sino
            can(xp * 0.55, -xp * 0.80, u * 0.12, zp - u * 0.15, zp + u * 0.22, "Nozzle", 1)
            duct([(xp * 0.62, -xp * 0.72, zp - u * 0.15), (xp * 0.9, -xp * 0.35, zp - u * 0.42), (xp, -u * 0.05, zp - u * 0.45)], u * 0.05, "Nozzle")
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
    """A seção dos motores do 1º estágio: a saia, a placa térmica com uma coifa em volta de cada motor e os pontos de fixação."""
    L = U.len["Mount"]
    part = artlib.Part(q.asset("Mount"))
    skin(part, 0.05, L - EDGE, q.q, [(0.05, 0.30, "Metal")] if q.q < 3 else [(0.05, 0.16, "Accent" if q.q == 4 else "Metal")])
    part.lathe([(RR - 0.012, 0.0), (RR, 0.012), (RR, 0.05)], "Metal", SEG)
    part.lathe([(0.0, 0.004), (RR - 0.012, 0.0)], "Dark", SEG)
    joint(part, L, 1, 0.1)
    e = q.engine
    boot = min(e.exit_d / U.k * 0.36, 0.12 if q.engines > 1 else 0.26)
    for x, y in spots(q):               # a manta em volta de cada motor, com as pregas
        part.lathe([(boot, 0.0), (boot * 1.18, 0.0)], "Foil" if q.q == 4 else "Metal", 30, offset=(x, y))
        prof = [(boot * (1.0 - 0.10 * (k % 2)), -0.012 * k) for k in range(6)]
        part.lathe(prof[::-1], "Dark" if q.q < 4 else "Foil", 30, offset=(x, y))
        part.lathe([(boot * 0.45, -0.060), (boot * 0.9, -0.060)], "Dark", 30, offset=(x, y))
    for k in range(4):                          # onde a plataforma segura
        a = TAU * (k + 0.5) / 4
        c, s = math.cos(a), math.sin(a)
        part.box(((RR - 0.045) * c, (RR - 0.045) * s, 0.06), (0.09, 0.15, 0.10), "Metal", rotation_z=a)
        part.tube(((RR - 0.02) * c, (RR - 0.02) * s, 0.06), ((RR + 0.012) * c, (RR + 0.012) * s, 0.06), 0.03, "Dark", 18, caps=True)
    zh = min(0.55, (0.30 + L) / 2 + 0.06)
    for k in range(3 * U.n):
        hatch(part, TAU * (k + 0.5) / (3 * U.n), zh, 0.24, 0.26, "Body" if q.q == 3 else "Metal")
    if q.q <= 2:                                # as tubulações de enchimento, à vista na placa
        for s in (-1, 1):
            part.tube((s * 0.10, 0.52, 0.0), (s * 0.10, 0.52, -0.05), 0.03, "Metal", 16, caps=True)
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
    skin(part, EDGE, L - EDGE, q.q, bands)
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
    hatch(part, math.radians(40), 0.22, 0.14, 0.14, "Metal", 6)          # bocal de enchimento e válvula de alívio
    for a, z in ((math.radians(140), L - 0.16), (math.radians(-40), 0.18)):
        c, s = math.cos(a), math.sin(a)
        part.tube(((RR - 0.01) * c, (RR - 0.01) * s, z), ((RR + 0.012) * c, (RR + 0.012) * s, z), 0.028, "Metal", 20, caps=True)
        part.tube(((RR + 0.011) * c, (RR + 0.011) * s, z), ((RR + 0.014) * c, (RR + 0.014) * s, z), 0.016, "Dark", 16, caps=True)
    raceway(part, 0.0, L, q.q)
    return part, [("Top", (0, 0, L))]


def interstage(q):
    """O interestágio, aberto em cima, onde entra o motor de vácuo: a parede, os reforços e os empurradores. Na geração 4, a parte de cima é
    vazada: o 2º estágio acende ainda preso, e a chama sai pelos vãos."""
    L = U.len["Interstage"]
    part = artlib.Part(q.asset("Interstage"))
    ri = RR - U.wall
    z_open = 1.28 if q.q == 4 else L - EDGE
    skin(part, EDGE, z_open, q.q, {1: [(0.9, 1.1, "Accent")], 2: [(0.5, 1.5, "Livery")], 3: [(1.2, 1.7, "Livery")], 4: [(0.4, 0.9, "Livery")]}[q.q], slot="Dark" if q.q == 2 else None)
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
    skin(part, EDGE, z0, q.q)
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
        part.beam((0.10 * math.cos(a), 0.10 * math.sin(a), max(z + 0.004, 0.020)), (0.40 * math.cos(a), 0.40 * math.sin(a), L - 0.172), 0.014, "Metal", height=0.03)
    for k in range(4):                          # garrafas de hélio
        a = TAU * k / 4 + 0.39
        c = Vector((0.43 * math.cos(a), 0.43 * math.sin(a), 0.095))
        part.lathe([(0.072 * math.cos(t), c.z + 0.072 * math.sin(t)) for t in (math.pi * (j / 14 - 0.5) for j in range(15))], "GlossBlack" if q.q >= 3 else "GlossSilver", 28, offset=(c.x, c.y))
        part.lathe([(0.074, c.z - 0.006), (0.074, c.z + 0.006)], "Accent", 28, offset=(c.x, c.y))
    raceway(part, 0.0, L, q.q)
    return part, [("Top", (0, 0, L)), ("Engine_00", (0, 0, z))]


def avionics(q):
    """O anel dos computadores, com as antenas no casco e, em cima, o convés com as caixas e o adaptador da carga."""
    L = U.len["Avionics"]
    part = artlib.Part(q.asset("Avionics"))
    skin(part, EDGE, L - EDGE, q.q, slot={1: "Livery2", 2: "Dark", 3: None, 4: None}[q.q])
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
        b = a + math.pi / n
        part.sweep([(0.42 * math.cos(t), 0.42 * math.sin(t), deck + 0.012) for t in (a + 0.2 + (TAU / n - 0.4) * j / 6 for j in range(7))], [0.007] * 7, "Dark", sides=6)
        hatch(part, b, L * 0.5, 0.15, 0.16, "Metal" if q.q != 3 else "Body", 6)
    for k in range(4):                          # antenas rentes
        a = TAU * k / 4 + 0.785
        c, s = math.cos(a), math.sin(a)
        part.tube(((RR - 0.01) * c, (RR - 0.01) * s, L * 0.52), ((RR + 0.010) * c, (RR + 0.010) * s, L * 0.52), 0.034, "Body" if q.q != 4 else "Dark", 24, caps=True)
        part.tube(((RR + 0.009) * c, (RR + 0.009) * s, L * 0.52), ((RR + 0.012) * c, (RR + 0.012) * s, L * 0.52), 0.016, "Accent", 18, caps=True)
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
        rr = (RR - w if z < z0 else next(r for r, zz in inner if zz >= z)) - 0.02
        for theta, way in ((t0, 1), (t1, -1)):
            a = theta + way * 0.07
            part.box((rr * math.cos(a), rr * math.sin(a), z), (0.035, 0.05, 0.07), "Accent" if k % 2 else "Metal", rotation_z=a)
    for z in [0.12 + 0.38 * k for k in range(int((z0 - 0.05 - 0.12) / 0.38) + 1)]:       # cavernas por dentro
        ro = RR - w
        part.lathe([(ro, z + 0.012), (ro - 0.018, z + 0.012), (ro - 0.018, z - 0.012), (ro, z - 0.012)], "Metal", SEG, t0 + 0.03, t1 - 0.03, smooth=False)
    hatch(part, mid, z0 - 0.07, 0.12, 0.11, "Metal", 6)
    return part, []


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
    obj = part.build(mirror_y=K.FBX_MIRROR_Y)
    for s, p in socks:
        artlib.socket(obj, s, p, K.FBX_MIRROR_Y)
    return obj


def adapter(name, top, length):
    """O adaptador entre dois diâmetros: o encaixe da classe de baixo, o cone nervurado e o encaixe da classe de cima."""
    low = C
    part = artlib.Part(name)

    def ring(cls, z, up):
        use(cls)
        part.transformed(Matrix.Translation((0, 0, z)) @ Matrix.Diagonal((U.k, U.k, U.k, 1.0)), lambda: joint(part, 0.0, up, 0.1))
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
    vs = [v.co for v in part.bm.verts]
    lo, hi = min(v.z for v in vs), max(v.z for v in vs)
    reach = max(math.hypot(v.x, v.y) for v in vs)
    who = part.name
    if name.startswith("Engine"):
        e = q.vac if name == "EngineVac" else q.engine
        lo, hi, reach = lo * U.k, hi * U.k, reach * U.k
        if abs(lo + e.length) > 1e-3 or hi > 0.002 * U.k or reach > e.exit_d / 2 + 0.001 * U.k:
            PROBLEMS.append(f"{who}: z de {lo:.3f} a {hi:.3f}, raio {reach:.3f} (saída em {-e.length}, raio {e.exit_d / 2})")
    else:
        L, lo, hi, reach = C.lengths[name.split("_")[0]], lo * U.k, hi * U.k, reach * U.k
        floor = -0.07 * U.k if name == "Mount" else 0.0
        if lo < floor - 2e-3 or hi > L + 2e-3 or hi < L - 2e-3 or reach > C.radius + C.protrusion + 1e-4:
            PROBLEMS.append(f"{who}: z de {lo:.3f} a {hi:.3f} (0 a {L}), raio {reach:.3f} (até {C.radius + C.protrusion})")
    return finish(part, [(s, tuple(v * U.k for v in p)) for s, p in socks])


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
