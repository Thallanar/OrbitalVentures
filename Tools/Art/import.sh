#!/usr/bin/env bash
# Gera os modelos (Kestrel 9, Mirante-1, a plataforma, o galpão de integração, a fábrica e a vegetação) no Blender e importa na Unreal, com a verificação do contrato.
#   Tools/Art/import.sh            FBX + importação + verificação
#   Tools/Art/import.sh --review   também renderiza Intermediate/Art/review*.png
# Precisa de BLENDER (caminho do executável) e UE_ROOT/UE_DDC_PATH em Tools/local.env.
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
# shellcheck source=/dev/null
source "$PROJECT_DIR/Tools/local.env"
: "${BLENDER:?defina BLENDER em Tools/local.env (o executável do Blender 5.2)}"
: "${UE_ROOT:?defina UE_ROOT em Tools/local.env}"

mkdir -p "$PROJECT_DIR/Intermediate/Art"
BLENDER_ARGS=()
[[ "${1:-}" == "--review" ]] && BLENDER_ARGS=(-- --review)
"$BLENDER" -b --factory-startup -P "$PROJECT_DIR/Tools/Art/build_kestrel9.py" "${BLENDER_ARGS[@]}"
"$BLENDER" -b --factory-startup -P "$PROJECT_DIR/Tools/Art/build_mirante1.py" "${BLENDER_ARGS[@]}"
"$BLENDER" -b --factory-startup -P "$PROJECT_DIR/Tools/Art/build_launchpad.py" "${BLENDER_ARGS[@]}"
"$BLENDER" -b --factory-startup -P "$PROJECT_DIR/Tools/Art/build_hangar.py" "${BLENDER_ARGS[@]}"
"$BLENDER" -b --factory-startup -P "$PROJECT_DIR/Tools/Art/build_factory.py" "${BLENDER_ARGS[@]}"
"$BLENDER" -b --factory-startup -P "$PROJECT_DIR/Tools/Art/build_flora.py" "${BLENDER_ARGS[@]}"

LOG="$PROJECT_DIR/Intermediate/Art/import.log"
"$UE_ROOT/Engine/Binaries/Linux/UnrealEditor-Cmd" "$PROJECT_DIR/OrbitalVentures.uproject" \
	-ExecutePythonScript="$PROJECT_DIR/Tools/Art/import_to_unreal.py" -unattended -nullrhi -nosplash -stdout \
	-LocalDataCachePath="$UE_DDC_PATH" 2>&1 | tee "$LOG" | grep "LogPython: Warning" | grep -v "LogInit" | sed "s/.*LogPython: Warning: //" || true

grep -q "VERIFICACAO: OK" "$LOG" || { echo "Verificação falhou; veja $LOG" >&2; exit 1; }
