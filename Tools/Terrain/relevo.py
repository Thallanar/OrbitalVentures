#!/usr/bin/env python3
"""Desenha um relevo .ovhf (M2.5, passo 4a): sombreado pela luz do noroeste e colorido pela altura.

Uso: Tools/Terrain/relevo.py Data/Sites/Alcantara/relevo.ovhf saida.jpg [--largura 1600]

Lê o mesmo formato que Terrain::SaveHeightfield grava: "OVHF", versão, colunas, linhas, espaçamento, origem X e Y, e as
alturas em float, linha a linha (linha = Y, que no jogo aponta para o sul). Na imagem, o norte fica em cima.
"""
import argparse
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw


def read_ovhf(path):
    with open(path, "rb") as handle:
        data = handle.read()
    if data[:4] != b"OVHF":
        sys.exit(f"{path} nao e um .ovhf")
    version, columns, rows = struct.unpack_from("<Iii", data, 4)
    spacing, origin_x, origin_y = struct.unpack_from("<ddd", data, 16)
    heights = np.frombuffer(data, dtype="<f4", offset=40, count=columns * rows).reshape(rows, columns)
    return heights, spacing, origin_x, origin_y


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("ovhf")
    parser.add_argument("saida")
    parser.add_argument("--largura", type=int, default=1600)
    args = parser.parse_args()

    heights, spacing, origin_x, origin_y = read_ovhf(args.ovhf)
    # Linha 0 é o Y mais negativo, que no jogo é o norte: já fica em cima. Coluna 0 é o oeste, à esquerda.
    dz_dy, dz_dx = np.gradient(heights.astype(np.float64), spacing)
    # Luz do noroeste, a 45° de altura; com Y para o sul, o noroeste é (-1, -1) em (X, Y).
    light = np.array([-1.0, -1.0, np.sqrt(2.0)])
    light /= np.linalg.norm(light)
    normal = np.dstack((-dz_dx, -dz_dy, np.ones_like(heights)))
    normal /= np.linalg.norm(normal, axis=2, keepdims=True)
    shade = np.clip(normal @ light, 0.0, 1.0)

    # O mar é a parte mais baixa e plana: o 1º percentil das alturas. Em Alcântara, ele fica a uns 41 m abaixo da
    # plataforma, a altura das falésias. Azul até 1 m acima dele; em terra, verde nas partes baixas e ocre nas altas.
    sea = float(np.percentile(heights, 1))
    land = heights[heights > sea + 1.0]
    low, high = (float(np.percentile(land, 1)), float(np.percentile(land, 99))) if land.size else (sea, sea + 1.0)
    t = np.clip((heights - low) / max(1e-6, high - low), 0.0, 1.0)[..., None]
    green = np.array([0.36, 0.55, 0.30])
    ochre = np.array([0.78, 0.66, 0.42])
    color = green * (1.0 - t) + ochre * t
    color = np.where((heights < sea + 1.0)[..., None], np.array([0.30, 0.45, 0.62]), color)
    image = np.clip(color * (0.35 + 0.65 * shade[..., None]), 0.0, 1.0)

    picture = Image.fromarray((image * 255).astype(np.uint8))
    size = min(args.largura, picture.width)
    picture = picture.resize((size, int(size * picture.height / picture.width)), Image.LANCZOS)
    # A plataforma (a origem) marcada com um círculo vermelho.
    draw = ImageDraw.Draw(picture)
    px = (0.0 - origin_x) / spacing * size / heights.shape[1]
    py = (0.0 - origin_y) / spacing * size / heights.shape[1]
    draw.ellipse((px - 6, py - 6, px + 6, py + 6), outline=(220, 40, 40), width=3)
    picture.save(args.saida, quality=90)
    print(f"{heights.shape[1]}x{heights.shape[0]} pontos a cada {spacing} m; alturas de {heights.min():.1f} a {heights.max():.1f} m; "
          f"mar a {sea:.1f} m; {args.saida}")


if __name__ == "__main__":
    main()
