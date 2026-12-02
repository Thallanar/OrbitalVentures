#!/usr/bin/env bash
# Grava trechos do voo em vídeo: o jogo salva um quadro por quadro desenhado e o ffmpeg junta tudo num MP4.
#   Tools/record_clip.sh 0-20,150-175                  decolagem e separação, câmeras do diretor automático
#   Tools/record_clip.sh 150-175 -FlightCamera=bordo   outros argumentos vão para o jogo
# Os vídeos ficam em Saved/Videos/<nome>_T+0150-0175.mp4 (fora do git). Os quadros, em Intermediate/Clips/, são
# apagados depois de virar vídeo. Cada trecho de 25 s a 30 quadros/s ocupa ~1 GB de PNG enquanto existe.
#
# O jogo roda sem janela, em velocidade normal até cada trecho (o Cesium com o tempo acelerado derruba a GPU;
# veja docs/Roadmap.md), e para no início de cada trecho até o terreno carregar.
set -euo pipefail

if [[ $# -lt 1 ]]; then
	echo "Uso: Tools/record_clip.sh <inicio-fim>[,<inicio-fim>...] [argumentos do jogo]" >&2
	exit 1
fi
CLIPS="$1"
shift

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# O primeiro ffmpeg com libx264: o do PATH pode ser de outra instalação (o do anaconda não tem).
if [[ -z "${FFMPEG:-}" ]]; then
	for CANDIDATE in $(type -ap ffmpeg) /usr/bin/ffmpeg; do
		# Sem pipe direto para grep -q: com pipefail, o SIGPIPE no ffmpeg faria o teste falhar.
		if [[ "$("$CANDIDATE" -hide_banner -encoders 2>/dev/null || true)" == *libx264* ]]; then
			FFMPEG="$CANDIDATE"
			break
		fi
	done
fi
if [[ -z "${FFMPEG:-}" ]]; then
	echo "Nenhum ffmpeg com libx264 encontrado. Instale um ou aponte FFMPEG para ele." >&2
	exit 1
fi

FRAMES_DIR="$PROJECT_DIR/Intermediate/Clips"
VIDEOS_DIR="$PROJECT_DIR/Saved/Videos"
FPS=30
for ARG in "$@"; do
	[[ "$ARG" == -ClipFps=* ]] && FPS="${ARG#-ClipFps=}"
done
rm -rf "$FRAMES_DIR"
mkdir -p "$VIDEOS_DIR"

"$PROJECT_DIR/Tools/ue.sh" editor -game -RenderOffScreen -windowed -ResX=1600 -ResY=900 -ForceRes \
	-AutoLaunch -FlightWarp=1 -ScreenshotWarmup=25 -RecordClip="$CLIPS" -QuitAfterScreenshot "$@" > /dev/null 2>&1 || true
grep -E "LogFlight: Display: (Gravando|Trecho gravado)" "$PROJECT_DIR/Saved/Logs/OrbitalVentures.log" | sed 's/.*Display: //' || true

shopt -s nullglob
CLIP_DIRS=("$FRAMES_DIR"/*/)
if [[ ${#CLIP_DIRS[@]} -eq 0 ]]; then
	echo "Nenhum quadro gravado; veja Saved/Logs/OrbitalVentures.log" >&2
	exit 1
fi
for DIR in "${CLIP_DIRS[@]}"; do
	NAME="$(basename "$DIR")"
	OUT="$VIDEOS_DIR/$NAME.mp4"
	"$FFMPEG" -hide_banner -loglevel error -y -framerate "$FPS" -i "$DIR/%05d.png" \
		-c:v libx264 -preset slow -crf 20 -pix_fmt yuv420p -movflags +faststart "$OUT"
	echo "$OUT ($(ls "$DIR" | wc -l) quadros, $(du -h "$OUT" | cut -f1))"
	rm -rf "$DIR"
done
