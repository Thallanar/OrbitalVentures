#!/usr/bin/env bash
# Compila o projeto e abre o jogo, para testar à mão.
#   Tools/jogar.sh                abre numa janela de 1600×900
#   Tools/jogar.sh --tela-cheia   abre em tela cheia
#   Tools/jogar.sh --sem-compilar pula a compilação (mais rápido, se nada mudou desde a última)
# Outros argumentos vão direto para o jogo, como -FlightCamera=bordo.
# No jogo: Espaço inicia a contagem, as setas ↑ e ↓ mudam a aceleração do tempo, C troca a câmera, M abre o mapa
# orbital (a roda do mouse aproxima e afasta) e F10 abre o console (quit fecha o jogo).
set -euo pipefail

TOOLS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$TOOLS_DIR/.."

WINDOW=(-windowed -ResX=1600 -ResY=900)
BUILD=1
EXTRA=()
for ARG in "$@"; do
	case "$ARG" in
		--tela-cheia) WINDOW=() ;;
		--sem-compilar) BUILD=0 ;;
		*) EXTRA+=("$ARG") ;;
	esac
done

# Um job pesado por vez: uma compilação ou outro jogo aberto disputam a GPU e a memória.
if pgrep -f "UnrealEditor|UnrealBuildTool|blender" >/dev/null; then
	echo "Já há uma Unreal, compilação ou Blender rodando:" >&2
	pgrep -af "UnrealEditor|UnrealBuildTool|blender" | cut -c1-120 >&2
	echo "Feche antes de abrir o jogo." >&2
	exit 1
fi

echo "Branch: $(git branch --show-current)"
if [[ "$BUILD" == 1 ]]; then
	echo "Compilando..."
	LOG="$(mktemp)"
	if ! Tools/ue.sh build >"$LOG" 2>&1; then
		grep -E "error" "$LOG" | head -20 >&2
		echo "A compilação falhou; o log completo está em $LOG" >&2
		exit 1
	fi
	grep -E "Result" "$LOG" || true
	rm -f "$LOG"
fi
echo "Abrindo o jogo..."
exec Tools/ue.sh editor -game "${WINDOW[@]}" "${EXTRA[@]}"
