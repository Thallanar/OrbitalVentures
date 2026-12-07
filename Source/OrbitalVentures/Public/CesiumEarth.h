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

	/**
	 * Cria a Terra. ClearArea é um retângulo em metros nos eixos do mundo onde o terreno é recortado, para
	 * não cobrir o que está ali (o pátio da plataforma); vazio, nada é recortado.
	 */
	bool SpawnCesiumEarth(UWorld& World, const Vehicle::FLaunchSite& Site, const FBox2D& ClearArea = FBox2D(ForceInit));

	/**
	 * Recorta o terreno do Cesium num retângulo (m, eixos do mundo), além dos que já estão recortados. O chão da base
	 * usa isso depois de fotografar a área: até a foto, o Cesium inteiro continua visível. Falso sem a Terra do Cesium.
	 */
	bool ClipArea(UWorld& World, const FBox2D& Area);
}
