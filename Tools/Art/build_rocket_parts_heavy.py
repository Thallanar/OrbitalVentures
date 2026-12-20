"""Gera as peças de foguete da classe pesada (SM_Part_H_*), com o encaixe dos núcleos laterais. O gerador é o build_rocket_parts.py, e as opções são
as mesmas.

    blender -b -P Tools/Art/build_rocket_parts_heavy.py -- --review   # FBX e Intermediate/Art/Imagens/revisao/foguetes/pecas/review_parts_H_*.png
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_rocket_parts as G  # noqa: E402

if __name__ == "__main__":
    G.main(G.P.HEAVY)
