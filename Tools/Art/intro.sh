#!/usr/bin/env bash
# Refaz o vídeo de abertura: atualiza a cena (Tools/Art/build_intro.py), renderiza o ciclo inteiro no Blender e monta Content/Movies/OrbitalVentures_Intro.mp4.
#   Tools/Art/intro.sh
# Precisa de BLENDER em Tools/local.env e do ffmpeg com o libx264 (o do sistema; o do Anaconda, que pode vir antes no PATH, não tem: FFMPEG troca o caminho). Os arcos vêm de Intermediate/Art/SM_TrackingStation_Orbit_*.fbx: rode antes
# Tools/Art/import.sh --only tracking (ou o build_tracking.py no Blender). Depois, Tools/Art/identity.sh, para a Unreal ler o vídeo novo.
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
# shellcheck source=/dev/null
source "$PROJECT_DIR/Tools/local.env"
: "${BLENDER:?defina BLENDER em Tools/local.env}"
FRAMES="$PROJECT_DIR/Intermediate/Identity/frames"
FFMPEG="${FFMPEG:-/usr/bin/ffmpeg}"
"$FFMPEG" -hide_banner -encoders 2>/dev/null | grep -q libx264 || { echo "$FFMPEG sem o libx264; defina FFMPEG" >&2; exit 1; }
rm -rf "$FRAMES"
N=$(python3 -c "import sys; sys.path.insert(0, '$PROJECT_DIR/Tools/Art'); import identity_params as P; print(round(P.CYCLE * P.VIDEO_FPS))")
"$BLENDER" -b "$PROJECT_DIR/Art/Identidade/OrbitalVentures_Hologram.blend" -P "$PROJECT_DIR/Tools/Art/build_intro.py" -- --frames=1,"$N" | grep -vE "^Fra|^ *$|Saved" || true
[[ -f "$FRAMES/ov_$(printf %04d "$N").png" ]] || { echo "faltam quadros em $FRAMES" >&2; exit 1; }
"$FFMPEG" -v error -y -framerate 24 -i "$FRAMES/ov_%04d.png" -c:v libx264 -pix_fmt yuv420p -crf 18 -preset slow -movflags +faststart \
	"$PROJECT_DIR/Content/Movies/OrbitalVentures_Intro.mp4"
echo "vídeo: $PROJECT_DIR/Content/Movies/OrbitalVentures_Intro.mp4 ($N quadros)"
