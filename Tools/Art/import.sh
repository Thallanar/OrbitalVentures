#!/usr/bin/env bash
# Gera os modelos (Kestrel 9, Mirante-1, a plataforma, o galpão de integração, a fábrica, a bancada de teste, o depósito de propelente, o controle de missão, o centro de P&D, a preparação de cargas, a estação de rastreamento, a administração, as construções de apoio e a vegetação) no Blender e importa na Unreal, com a verificação do contrato.
#   Tools/Art/import.sh            FBX + importação + verificação
#   Tools/Art/import.sh --review   também renderiza Intermediate/Art/review*.png
#   Tools/Art/import.sh --only teststand   só uma construção (launchpad, hangar, factory, teststand, depot, mission, research, payload, tracking, admin, support ou museum); os outros assets ficam como estão
# Precisa de BLENDER (caminho do executável) e UE_ROOT/UE_DDC_PATH em Tools/local.env.
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
# shellcheck source=/dev/null
source "$PROJECT_DIR/Tools/local.env"
: "${BLENDER:?defina BLENDER em Tools/local.env (o executável do Blender 5.2)}"
: "${UE_ROOT:?defina UE_ROOT em Tools/local.env}"

mkdir -p "$PROJECT_DIR/Intermediate/Art"
BLENDER_ARGS=()
ONLY=""
while [[ $# -gt 0 ]]; do
	case "$1" in
		--review) BLENDER_ARGS=(-- --review) ;;
		--only) ONLY="${2:?--only precisa do nome do gerador, como teststand}"; shift ;;
		*) echo "opção desconhecida: $1" >&2; exit 2 ;;
	esac
	shift
done
# o prefixo dos assets de cada construção, para o --only
declare -A PREFIX=([hangar]=SM_IntegrationHangar [factory]=SM_Factory [teststand]=SM_TestStand [depot]=SM_PropellantDepot [mission]=SM_MissionControl [research]=SM_ResearchCenter [payload]=SM_PayloadFacility [tracking]=SM_TrackingStation [admin]=SM_Administration [support]=SM_Support [launchpad]=SM_LaunchPad [museum]=SM_Museum)
if [[ -n "$ONLY" && -z "${PREFIX[$ONLY]:-}" ]]; then
	echo "--only aceita: ${!PREFIX[*]}" >&2
	exit 2
fi
for MODEL in kestrel9 mirante1 launchpad hangar factory teststand depot mission research payload tracking admin support museum flora; do
	[[ -n "$ONLY" && "$MODEL" != "$ONLY" ]] && continue
	"$BLENDER" -b --factory-startup -P "$PROJECT_DIR/Tools/Art/build_$MODEL.py" "${BLENDER_ARGS[@]}"
done
export ART_ONLY="${ONLY:+${PREFIX[$ONLY]}}"

LOG="$PROJECT_DIR/Intermediate/Art/import.log"
"$UE_ROOT/Engine/Binaries/Linux/UnrealEditor-Cmd" "$PROJECT_DIR/OrbitalVentures.uproject" \
	-ExecutePythonScript="$PROJECT_DIR/Tools/Art/import_to_unreal.py" -unattended -nullrhi -nosplash -stdout \
	-LocalDataCachePath="$UE_DDC_PATH" 2>&1 | tee "$LOG" | grep "LogPython: Warning" | grep -v "LogInit" | sed "s/.*LogPython: Warning: //" || true

grep -q "VERIFICACAO: OK" "$LOG" || { echo "Verificação falhou; veja $LOG" >&2; exit 1; }
