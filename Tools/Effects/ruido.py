#!/usr/bin/env python3
"""O ruído das manchas do chão da base: uma textura de 1024 px que se repete sem emenda, com três ruídos independentes
(R, G e B). O material a lê em três escalas, para o verdor e o brilho do chão variarem em manchas de alguns metros a
centenas de metros (as texturas da Poly Haven só têm detalhe miúdo, que de longe vira uma cor só).

Cada canal é ruído branco filtrado no domínio da frequência (amplitude 1/f^1,6, um "fBm"), que por construção se repete
na borda. Depois, o histograma é igualado, para os três canais irem de 0 a 1 com a mesma distribuição.

    Tools/Effects/ruido.py Intermediate/Effects/Chao/ruido_manchas.png
"""
import sys

import numpy as np
from PIL import Image

SIZE = 1024
SLOPE = 1.6        # quanto as frequências altas caem: maior, manchas mais lisas
LOWEST = 2.0       # a frequência mais baixa (ciclos pela textura): sem ela, uma mancha só cobriria a textura inteira


def channel(seed):
    rng = np.random.default_rng(seed)
    white = rng.standard_normal((SIZE, SIZE))
    fy = np.fft.fftfreq(SIZE)[:, None] * SIZE
    fx = np.fft.fftfreq(SIZE)[None, :] * SIZE
    f = np.sqrt(fx * fx + fy * fy)
    filt = np.where(f < LOWEST, 0.0, 1.0 / np.maximum(f, 1.0) ** SLOPE)
    field = np.real(np.fft.ifft2(np.fft.fft2(white) * filt))
    # Histograma igualado: de 0 a 1, uniforme.
    ranks = field.ravel().argsort().argsort()
    return (ranks / (ranks.size - 1)).reshape(SIZE, SIZE)


def main():
    out = sys.argv[1]
    rgb = np.stack([channel(seed) for seed in (11, 23, 37)], axis=-1)
    Image.fromarray(np.round(rgb * 255).astype(np.uint8), "RGB").save(out)
    print("Ruido das manchas:", out)


if __name__ == "__main__":
    main()
