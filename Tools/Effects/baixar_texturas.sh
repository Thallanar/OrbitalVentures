#!/usr/bin/env bash
# Baixa as texturas CC0 do chão da base (Poly Haven, polyhaven.com) para Intermediate/Effects/Chao/, de onde o
# Tools/Effects/build.sh as importa. Só precisa rodar uma vez por máquina; os .uasset importados vão para o git.
#   Tools/Effects/baixar_texturas.sh
# A lista tem de bater com GROUND_TEXTURES, em Tools/Effects/make_effects.py.
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
DEST="$PROJECT_DIR/Intermediate/Effects/Chao"
mkdir -p "$DEST"
for ID in grass_ground coast_sand_01 red_dirt_mud_01; do
	for MAP in diff nor_dx; do
		FILE="${ID}_${MAP}_2k.jpg"
		if [[ ! -s "$DEST/$FILE" ]]; then
			curl -sfL -o "$DEST/$FILE" "https://dl.polyhaven.org/file/ph-assets/Textures/jpg/2k/$ID/$FILE"
			echo "Baixada: $FILE"
		fi
	done
done
echo "Texturas em $DEST"
