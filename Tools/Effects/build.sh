#!/usr/bin/env bash
# Cria os materiais de efeito do código (Content/Effects/) a partir de Tools/Effects/make_effects.py.
#   Tools/Effects/build.sh
# Precisa de UE_ROOT e UE_DDC_PATH em Tools/local.env. Roda o editor completo sem janela.
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
# shellcheck source=/dev/null
source "$PROJECT_DIR/Tools/local.env"
: "${UE_ROOT:?defina UE_ROOT em Tools/local.env}"
: "${UE_DDC_PATH:?defina UE_DDC_PATH em Tools/local.env}"

mkdir -p "$PROJECT_DIR/Intermediate/Effects"
LOG="$PROJECT_DIR/Intermediate/Effects/build.log"
"$UE_ROOT/Engine/Binaries/Linux/UnrealEditor-Cmd" "$PROJECT_DIR/OrbitalVentures.uproject" \
	-ExecutePythonScript="$PROJECT_DIR/Tools/Effects/make_effects.py" -unattended -nullrhi -nosplash -stdout \
	-LocalDataCachePath="$UE_DDC_PATH" 2>&1 | tee "$LOG" | grep "LogPython: Warning" | sed "s/.*LogPython: Warning: //" || true

# O editor sem janela pode terminar com "free(): invalid size" depois de salvar: o resultado vem da última linha.
grep -q "EFEITOS: OK" "$LOG" || { echo "Falhou; veja $LOG" >&2; exit 1; }
