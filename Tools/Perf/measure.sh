#!/usr/bin/env bash
# Mede o jogo: roda com -PerfLog=<nome>, registra a memória de vídeo e o uso da GPU com o nvidia-smi ao mesmo tempo e
# resume tudo por fase do voo e por câmera.
#   Tools/Perf/measure.sh Voo1080 -AutoLaunch -ScreenshotAt=650 -ScreenshotWarmup=25 -QuitAfterScreenshot
# Os arquivos ficam em Saved/Perf/: <nome>.csv (quadro a quadro), <nome>_gpu.csv (nvidia-smi, a cada 0,5 s),
# <nome>.log (o log do jogo) e <nome>_resumo.md (as tabelas).
set -euo pipefail

if [[ $# -lt 1 ]]; then
	echo "Uso: Tools/Perf/measure.sh <nome> [argumentos do jogo]" >&2
	exit 1
fi
NAME="$1"
shift
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
PERF_DIR="$PROJECT_DIR/Saved/Perf"
mkdir -p "$PERF_DIR"

# Um job pesado por vez: outra instância pode estar usando a Unreal ou o Blender.
if pgrep -f "UnrealEditor|ShaderCompileWorker|UnrealBuildTool|blender" >/dev/null; then
	echo "Ha outro job pesado rodando (Unreal ou Blender): a medida sairia errada." >&2
	pgrep -af "UnrealEditor|ShaderCompileWorker|UnrealBuildTool|blender" >&2
	exit 1
fi

nvidia-smi --query-gpu=timestamp,memory.used,utilization.gpu,clocks.gr,power.draw,temperature.gpu \
	--format=csv,noheader,nounits -lms 500 > "$PERF_DIR/${NAME}_gpu.csv" &
SMI_PID=$!
trap 'kill "$SMI_PID" 2>/dev/null || true' EXIT

STATUS=0
"$PROJECT_DIR/Tools/ue.sh" editor -game -PerfLog="$NAME" "$@" > "$PERF_DIR/${NAME}.log" 2>&1 || STATUS=$?
kill "$SMI_PID" 2>/dev/null || true
wait "$SMI_PID" 2>/dev/null || true

if [[ $STATUS -ne 0 ]]; then
	echo "O jogo saiu com o codigo $STATUS. Confira o log e o journalctl -k | grep Xid." >&2
fi
python3 "$PROJECT_DIR/Tools/Perf/summarize.py" "$PERF_DIR/$NAME" | tee "$PERF_DIR/${NAME}_resumo.md"
