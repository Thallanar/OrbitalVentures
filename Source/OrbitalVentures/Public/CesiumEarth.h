#pragma once

#include "CoreMinimal.h"
#include "Vehicle/Guidance.h"

class UWorld;

/**
 * A Terra do Cesium for Unreal: o relevo mundial (Cesium World Terrain) com imagens de satélite por cima, em
 * escala 1:1 sobre o mesmo elipsoide WGS84 do simulador. A origem do mundo fica no sítio de lançamento, com X
 * para leste, Y para sul e Z para cima: os eixos que o UFlightSimulationSubsystem já usa.
 *
 * Os dados vêm do Cesium ion e pedem um token, lido da variável de ambiente CESIUM_ION_TOKEN (o Tools/ue.sh a
 * exporta do Tools/local.env, fora do git). Sem token, não há Terra e SpawnCesiumEarth devolve false.
 */
namespace CesiumEarth
{
	/** Ativos públicos do Cesium ion. */
	inline constexpr int64 WorldTerrainAssetId = 1;
	inline constexpr int64 BingAerialAssetId = 2;

	bool SpawnCesiumEarth(UWorld& World, const Vehicle::FLaunchSite& Site);
}
