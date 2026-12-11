#!/usr/bin/env bash
# Baixa as texturas CC0 do chão da base (Poly Haven, polyhaven.com) para Intermediate/Effects/Chao/ e gera ali o ruído
# das manchas; o Tools/Effects/build.sh as importa. Só precisa rodar uma vez por máquina; os .uasset importados vão para o git.
#   Tools/Effects/baixar_texturas.sh
# A lista tem de bater com GROUND_TEXTURES, em Tools/Effects/make_effects.py.
# De cada uma vêm a cor, o relevo (normal) e a altura. A altura vai para o canal alfa da cor (<id>_diffh_2k.png): o
# material lê as duas numa leitura só e mistura os chãos pela altura (a areia entra entre os tufos do mato).
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
DEST="$PROJECT_DIR/Intermediate/Effects/Chao"
mkdir -p "$DEST"
for ID in leafy_grass withered_grass coast_sand_01 red_laterite_soil_stones; do
	for MAP in diff nor_dx disp; do
		FILE="${ID}_${MAP}_2k.jpg"
		if [[ ! -s "$DEST/$FILE" ]]; then
			curl -sfL -o "$DEST/$FILE" "https://dl.polyhaven.org/file/ph-assets/Textures/jpg/2k/$ID/$FILE"
			echo "Baixada: $FILE"
		fi
	done
	PACKED="$DEST/${ID}_diffh_2k.png"
	if [[ ! -s "$PACKED" ]]; then
		python3 -I - "$DEST/${ID}_diff_2k.jpg" "$DEST/${ID}_disp_2k.jpg" "$PACKED" <<'EOF'
import sys
from PIL import Image
color = Image.open(sys.argv[1]).convert("RGB")
height = Image.open(sys.argv[2]).convert("L").resize(color.size)
# A altura esticada para ocupar de 0 a 255: as texturas guardam faixas diferentes, e a mistura compara uma com a outra.
low, high = height.getextrema()
height = height.point(lambda v: round(255 * (v - low) / max(high - low, 1)))
Image.merge("RGBA", (*color.split(), height)).save(sys.argv[3])
EOF
		echo "Cor e altura juntas: $(basename "$PACKED")"
	fi
done
# O ruído das manchas não é baixado: é gerado aqui (Tools/Effects/ruido.py).
[[ -s "$DEST/ruido_manchas.png" ]] || python3 -I "$PROJECT_DIR/Tools/Effects/ruido.py" "$DEST/ruido_manchas.png"
echo "Texturas em $DEST"
