"""Conferência da planta de uma construção, comum aos arquivos de medidas (teststand_params.py e os que vieram depois)."""

MAST_GAP = 1.0     # folga em volta de um mastro, em metros: a base dele


def check(who, solids, footprints, masts):
    """`solids`: nome -> (primeiro nível, último nível, x0, x1, y0, y1). Nada ocupa o lugar de outra coisa no
    mesmo nível, tudo cabe na laje do nível em que aparece, e todo mastro de `masts(nível)` fica a pelo
    menos MAST_GAP de tudo."""
    items = list(solids.items())
    for i, (na, a) in enumerate(items):
        f = footprints[a[0]]
        if a[2] < f[0] or a[3] > f[1] or a[4] < f[2] or a[5] > f[3]:
            raise ValueError(f"{who}: {na} fora da laje do nível {a[0]}")
        for nb, b in items[i + 1:]:
            same_time = max(a[0], b[0]) <= min(a[1], b[1])
            if same_time and min(a[3], b[3]) - max(a[2], b[2]) > 1e-6 and min(a[5], b[5]) - max(a[4], b[4]) > 1e-6:
                raise ValueError(f"{who}: {na} e {nb} ocupam o mesmo lugar")
        for level in range(a[0], a[1] + 1):
            for x, y, *_ in masts(level):
                if a[2] - MAST_GAP < x < a[3] + MAST_GAP and a[4] - MAST_GAP < y < a[5] + MAST_GAP:
                    raise ValueError(f"{who}: mastro em ({x}, {y}) dentro ou encostado em {na}")
