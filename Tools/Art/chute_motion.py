"""A abertura dos paraquedas da Arraia: as formas do velame e a linha do tempo.

Cada paraquedas (o de frenagem e o extrator) é modelado cheio e guarda, em três mapas de UV, quanto cada vértice se afasta dessa forma em outras duas:

    esticado    o tecido recém-saído da bolsa, um charuto pregueado, com os tirantes retos;
    meio aberto a boca segura por um instante (o "reefing" dos paraquedas de verdade, que evita o tranco), em gomos fundos.

    ChuteA = (dx, dy) até o esticado    ChuteB = (dx, dy) até o meio aberto    ChuteC = (dz do esticado, dz do meio aberto)     em metros, nos eixos da peça

Dois números animam a peça, e `deform` é a conta inteira, para o material da Unreal repetir:

    inflate     0 esticado, 0,5 meio aberto, 1 cheio;
    reach       até onde ele já saiu, em metros para −Z. O que ficaria além disso ainda está dobrado, junto do ponto (0, 0, −reach).

O comprimento do pano e o dos tirantes não mudam de uma forma para a outra: por isso o velame recua quando estica e avança quando enche."""

import math

from mathutils import Vector

TAU = 2 * math.pi
FULL, STRETCHED, REEFED = 0, 1, 2
BAG_GAP = 0.012                 # a bolsa vazia fica logo atrás do topo do velame: encostada nele, as duas superfícies se misturavam
LAYERS = ("ChuteA", "ChuteB", "ChuteC")


class Canopy:
    """Um velame: o raio, a altura da boca (z), a flecha, os gomos e a argola (z) de onde saem os tirantes. A forma cheia é um meio elipsoide."""

    def __init__(self, r, rim, depth, gores, knot, rows=16):
        self.r, self.rim, self.depth, self.gores, self.knot, self.rows = r, rim, depth, gores, knot, rows
        pts = [(r * math.cos(math.pi / 2 * k / rows), rim - depth * math.sin(math.pi / 2 * k / rows)) for k in range(rows + 1)]      # da boca (0) ao topo (rows)
        self.full = pts
        self.arc = [0.0]
        for a, b in zip(pts, pts[1:]):
            self.arc.append(self.arc[-1] + math.dist(a, b))
        self.cloth = self.arc[-1]
        self.line = math.hypot(r, knot - rim)
        self.profiles = {FULL: pts, STRETCHED: self._hang(self._stretched), REEFED: self._hang(self._reefed)}

    def _stretched(self, q):
        return self.r * 0.058 * (1.0 if q < 0.85 else 1.0 - 0.6 * (q - 0.85) / 0.15)

    def _reefed(self, q):
        a, b = self.r * 0.27, self.r * 0.45
        return a + (b - a) * math.sin(math.pi / 2 * q / 0.5) if q < 0.5 else b * math.cos(math.pi / 2 * (q - 0.5) / 0.5)

    def _hang(self, radius):
        """O perfil de uma forma, a partir do raio em cada fração do pano: os tirantes esticados dão a altura da boca, e o pano, o resto."""
        rs = [radius(s / self.cloth) for s in self.arc]
        z = self.knot - math.sqrt(self.line ** 2 - rs[0] ** 2)
        out = [(rs[0], z)]
        for k in range(1, len(rs)):
            z -= math.sqrt(max(0.0, (self.arc[k] - self.arc[k - 1]) ** 2 - (rs[k] - rs[k - 1]) ** 2))
            out.append((rs[k], z))
        return out

    def top(self, inflate):
        """A altura do topo do velame, onde a bolsa vazia fica presa."""
        s, r, f = (self.profiles[k][-1][1] for k in (STRETCHED, REEFED, FULL))
        return s + (r - s) * ease(2 * inflate) if inflate < 0.5 else r + (f - r) * ease(2 * inflate - 1)

    def point(self, shape, row, phi):
        """Um ponto do pano: `row` da boca (0) ao topo (rows) e o ângulo. Entre dois tirantes o pano estufa, ou se dobra."""
        k = min(int(row), self.rows - 1)
        (ra, za), (rb, zb) = self.profiles[shape][k:k + 2]
        r, z = ra + (rb - ra) * (row - k), za + (zb - za) * (row - k)
        w = abs(math.sin(self.gores * phi / 2))     # 0 na costura, onde o tirante segura, e 1 no meio do gomo
        q = row / self.rows
        r *= {FULL: 1 + 0.030 * w * (1 - q), STRETCHED: 1 - 0.55 * w, REEFED: 1 + 0.20 * w * (1 - q) ** 0.5}[shape]
        return Vector((r * math.cos(phi), r * math.sin(phi), z))

    def on_line(self, shape, s, phi, across=0.0, along=0.0, start=0.040):
        """Um ponto de um tirante: `s` de 0 (a argola) a 1 (a boca), com o deslocamento na seção dele."""
        rr, zr = self.profiles[shape][0]
        r = start + (rr - start) * s + along
        return Vector((r * math.cos(phi) - across * math.sin(phi), r * math.sin(phi) + across * math.cos(phi), self.knot + (zr - self.knot) * s))


class Shaper:
    """Põe numa artlib.Part as partes que mudam de forma, e grava as diferenças nos mapas de UV."""

    def __init__(self, part):
        self.part, self.moves = part, {}

    def add(self, build, place):
        """`build()` cria a parte com os parâmetros no lugar das posições, e `place(forma, parâmetros)` dá o ponto em cada forma."""
        bm = self.part.bm
        n0 = len(bm.verts)
        build()
        bm.verts.ensure_lookup_table()
        for i in range(n0, len(bm.verts)):
            v = bm.verts[i]
            q = v.co.copy()
            full = place(FULL, q)
            self.moves[v] = (place(STRETCHED, q) - full, place(REEFED, q) - full)
            v.co = full

    def finish(self):
        bm = self.part.bm
        layers = [bm.loops.layers.uv.get(n) or bm.loops.layers.uv.new(n) for n in LAYERS]
        zero = (Vector(), Vector())
        for f in bm.faces:
            for loop in f.loops:
                a, b = self.moves.get(loop.vert, zero)
                loop[layers[0]].uv, loop[layers[1]].uv, loop[layers[2]].uv = (a.x, a.y), (b.x, b.y), (a.z, b.z)


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def deform(p, a, b, reach, inflate):
    """A conta do material, com matrizes do numpy: `p`, `a` e `b` (n × 3) são a forma cheia e as diferenças até a esticada e a meio aberta. O `inflate`
    pode passar um pouco de 1, no tranco da abertura."""
    f = inflate
    if f < 0.5:
        q = p + a + (b - a) * ease(2 * f)
    else:
        q = p + b * (1 - (ease(2 * f - 1) if f < 1 else 1 + (f - 1) * 2))
    out = q.copy()
    packed = q[:, 2] < -reach
    out[packed] = (0.0, 0.0, -reach)
    return out


# --- A linha do tempo, em segundos desde que a tampa se solta -------------------------------------------------------------------------------------------------

PILOT_OUT = (0.10, 0.34)        # o extrator salta do tubo, ainda fechado
PILOT_OPEN = (0.30, 0.62)       # e enche
BAG_OUT = (0.62, 1.50)          # ele puxa a bolsa, e saem dela os tirantes e depois o velame
REEF_IN = (1.50, 1.85)          # o velame pega ar e para meio aberto
FULL_IN = (2.35, 2.95)          # a boca se solta e ele enche de vez
SETTLED = 3.80                  # o balanço da abertura acaba


def part_of(t, span):
    return max(0.0, min(1.0, (t - span[0]) / (span[1] - span[0])))


def swell(t):
    """O tranco da abertura: passa um pouco do cheio e volta, amortecido."""
    return 0.055 * math.exp(-4.5 * t) * math.sin(TAU * 1.7 * t) if t > 0 else 0.0


def pose(t, main, pilot, stowed, bag):
    """O estado no instante `t`: a altura da bolsa e o `reach` e o `inflate` dos dois. `stowed`: a altura da bolsa guardada; `bag`: o comprimento dela."""
    inflate = 0.5 * part_of(t, REEF_IN) ** 0.8 + 0.5 * part_of(t, FULL_IN) + swell(t - FULL_IN[1])
    if REEF_IN[1] < t < FULL_IN[0]:              # meio aberto, ele respira
        inflate += 0.018 * math.sin(TAU * 4 * (t - REEF_IN[1])) * (1 - part_of(t, (REEF_IN[1], FULL_IN[0])))
    end = main.top(inflate) - bag - BAG_GAP
    out = part_of(t, BAG_OUT)
    z = stowed + (end - stowed) * out ** 1.7
    p = part_of(t, PILOT_OPEN)
    full = -pilot.top(0.0) + 0.02
    return {"bag": z, "main": (max(0.0, -(z + bag * 0.5)) if out < 1 else 99.0, inflate), "main_on": out > 0,
            "pilot": (full * (1 - (1 - part_of(t, PILOT_OUT)) ** 2) if t < PILOT_OUT[1] else 99.0, p + swell(t - PILOT_OPEN[1])), "pilot_on": t > PILOT_OUT[0]}
