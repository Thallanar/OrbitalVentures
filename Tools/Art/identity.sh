#!/usr/bin/env bash
# Prepara a identidade visual na Unreal (/Game/Identity), a partir de Art/Identidade/ e de Content/Movies/, com Tools/Art/import_identity.py.
#   Tools/Art/identity.sh
# Precisa de UE_ROOT e UE_DDC_PATH em Tools/local.env. Roda o editor sem janela, mas com a placa de vídeo (-RenderOffScreen): com -nullrhi, os
# shaders não são compilados, e um erro no código do material do oceano passaria em silêncio.
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
# shellcheck source=/dev/null
source "$PROJECT_DIR/Tools/local.env"
: "${UE_ROOT:?defina UE_ROOT em Tools/local.env}"
: "${UE_DDC_PATH:?defina UE_DDC_PATH em Tools/local.env}"

mkdir -p "$PROJECT_DIR/Intermediate/Art"
LOG="$PROJECT_DIR/Intermediate/Art/identity.log"
"$UE_ROOT/Engine/Binaries/Linux/UnrealEditor-Cmd" "$PROJECT_DIR/OrbitalVentures.uproject" \
	-ExecutePythonScript="$PROJECT_DIR/Tools/Art/import_identity.py" -unattended -RenderOffScreen -nosplash -stdout \
	-LocalDataCachePath="$UE_DDC_PATH" 2>&1 | tee "$LOG" | grep "LogPython: Warning" | sed "s/.*LogPython: Warning: //" || true

# O editor sem janela pode terminar com "free(): invalid size" depois de salvar: o resultado vem da última linha.
grep -qiE "failed to compile|missing input" "$LOG" && { echo "Erro de shader nos materiais; veja $LOG" >&2; exit 1; }
grep -q "IDENTIDADE: OK" "$LOG" || { echo "Falhou; veja $LOG" >&2; exit 1; }
