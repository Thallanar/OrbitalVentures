#!/usr/bin/env bash
# Gera os modelos (Kestrel 9, Mirante-1, a plataforma, o galpão de integração, a fábrica, a bancada de teste, o depósito de propelente, o controle de missão, o centro de P&D, a preparação de cargas, a estação de rastreamento, a administração, as construções de apoio, a fazenda solar, o parque eólico, as peças de foguete e a vegetação) no Blender e importa na Unreal, com a verificação do contrato.
#   Tools/Art/import.sh            FBX + importação + verificação
#   Tools/Art/import.sh --review   também renderiza Intermediate/Art/Imagens/revisao/
#   Tools/Art/import.sh --only teststand   só uma construção (kestrel9, launchpad, hangar, factory, teststand, depot, mission, research, payload, tracking, admin, support, solar, wind, rocket_parts, rocket_parts_medium, rocket_parts_heavy, carcara, tucano, albatroz, quero, colibri, gaviao, jaburu, guara, sucuri, jabuti, tatu, quero_lunar, caranguejeira, sauva, capivara, jacareacu, teiu, tamandua, arraia, runway ou jardim, as plantas dos jardins); os outros assets ficam como estão
#   Tools/Art/import.sh --only solar,wind  várias de uma vez: construções novas precisam entrar juntas, porque a verificação confere todos os assets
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
declare -A PREFIX=([kestrel9]=SM_Kestrel9_,SM_Harrier1 [hangar]=SM_IntegrationHangar [factory]=SM_Factory [teststand]=SM_TestStand [depot]=SM_PropellantDepot [mission]=SM_MissionControl [research]=SM_ResearchCenter [payload]=SM_PayloadFacility [tracking]=SM_TrackingStation [admin]=SM_Administration [support]=SM_Support [solar]=SM_SolarFarm [wind]=SM_WindFarm [rocket_parts]=SM_Part_S_ [rocket_parts_medium]=SM_Part_M_ [rocket_parts_heavy]=SM_Part_H_ [carcara]=SM_Carcara_ [tucano]=SM_Tucano_,SM_LaunchPad_Tucano [albatroz]=SM_Albatroz_,SM_LaunchPad_Albatroz [quero]=SM_QueroQuero_,SM_Sonda,SM_LaunchPad_QueroQuero [colibri]=SM_Colibri_,SM_LaunchPad_Colibri,SM_LandingPad [gaviao]=SM_Gaviao_,SM_LaunchPad_Gaviao [jaburu]=SM_Jaburu_,SM_LaunchPad_Jaburu [guara]=SM_Guara_,SM_LaunchPad_Guara [sucuri]=SM_Sucuri_,SM_LaunchPad_Sucuri [jabuti]=SM_Jabuti_ [tatu]=SM_Tatu_ [quero_lunar]=SM_QueroLunar_ [caranguejeira]=SM_Caranguejeira_,SM_LunarBrake_ [sauva]=SM_Sauva_ [capivara]=SM_Capivara_ [jacareacu]=SM_JacareAcu_ [teiu]=SM_Teiu_ [tamandua]=SM_Tamandua_ [arraia]=SM_Arraia_,SM_LaunchPad_Tucano_CrewArm [runway]=SM_Runway [launchpad]=SM_LaunchPad [jardim]=SM_Oiti,SM_IpeJardim,SM_PalmeiraImperial,SM_Ixora,SM_CercaViva,SM_Gramado,SM_LirioVaso)
ART_ONLY=""
for NAME in ${ONLY//,/ }; do
	if [[ -z "${PREFIX[$NAME]:-}" ]]; then
		echo "--only aceita: ${!PREFIX[*]}" >&2
		exit 2
	fi
	ART_ONLY+="${ART_ONLY:+,}${PREFIX[$NAME]}"
done
for MODEL in kestrel9 mirante1 launchpad hangar factory teststand depot mission research payload tracking admin support solar wind rocket_parts rocket_parts_medium rocket_parts_heavy carcara tucano albatroz quero colibri gaviao jaburu guara sucuri jabuti tatu quero_lunar caranguejeira sauva capivara jacareacu teiu tamandua arraia runway flora; do
	[[ -n "$ONLY" && ",$ONLY," != *",$MODEL,"* ]] && continue
	"$BLENDER" -b --factory-startup -P "$PROJECT_DIR/Tools/Art/build_$MODEL.py" "${BLENDER_ARGS[@]}"
done
# as plantas dos jardins são um bioma da vegetação: só elas, sem gerar as outras
if [[ ",$ONLY," == *",jardim,"* ]]; then
	"$BLENDER" -b --factory-startup -P "$PROJECT_DIR/Tools/Art/build_flora.py" -- --only=Jardim "${BLENDER_ARGS[@]:1}"
fi
export ART_ONLY

LOG="$PROJECT_DIR/Intermediate/Art/import.log"
"$UE_ROOT/Engine/Binaries/Linux/UnrealEditor-Cmd" "$PROJECT_DIR/OrbitalVentures.uproject" \
	-ExecutePythonScript="$PROJECT_DIR/Tools/Art/import_to_unreal.py" -unattended -nullrhi -nosplash -stdout \
	-LocalDataCachePath="$UE_DDC_PATH" 2>&1 | tee "$LOG" | grep "LogPython: Warning" | grep -v "LogInit" | sed "s/.*LogPython: Warning: //" || true

grep -q "VERIFICACAO: OK" "$LOG" || { echo "Verificação falhou; veja $LOG" >&2; exit 1; }
