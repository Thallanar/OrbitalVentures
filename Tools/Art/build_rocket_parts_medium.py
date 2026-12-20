"""Gera as peças de foguete da classe média (SM_Part_M_*), com as medidas do Kestrel 9. O gerador é o build_rocket_parts.py, e as opções são
as mesmas.

    blender -b -P Tools/Art/build_rocket_parts_medium.py -- --review   # FBX e Intermediate/Art/Imagens/revisao/foguetes/pecas/review_parts_M_*.png
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_rocket_parts as G  # noqa: E402

if __name__ == "__main__":
    G.main(G.P.MEDIUM)
