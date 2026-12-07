#pragma once

#include "CoreMinimal.h"
#include "Terrain/Heightfield.h"

class UWorld;

/**
 * Amostra o relevo do Cesium numa grade quadrada em volta da plataforma e grava um .ovhf (M2.5, passo 4a). As alturas
 * vão como o Z do mundo do jogo, em metros: a conversão pelo georreferenciamento do Cesium já desconta a curvatura da
 * Terra, e o chão em volta fica na mesma altura em que o jogo o desenha.
 *
 * Pede as alturas em lotes, um de cada vez, para não carregar o terreno inteiro de uma vez. Precisa de uma execução
 * com imagem: com -nullrhi, as alturas do Cesium saem sem sentido.
 */
class ORBITALVENTURES_API FTerrainSampler
{
public:
	/** HalfSize e Spacing em metros: a grade vai de −HalfSize a +HalfSize em X e em Y. */
	FTerrainSampler(const FString& OutputPath, double HalfSize, double Spacing);

	/** Pede o próximo lote, se o anterior já voltou. */
	void Tick(UWorld& World);

	bool IsDone() const { return bDone; }
	bool Succeeded() const { return bSucceeded; }

private:
	void Finish();

	FString OutputPath;
	Terrain::FHeightfield Field;
	int32 NextIndex = 0;       // o próximo ponto da grade a pedir, linha a linha
	int32 ReceivedCount = 0;
	int32 FailedCount = 0;
	bool bRequestInFlight = false;
	bool bDone = false;
	bool bSucceeded = false;
	int32 LastReportedPercent = -1;
	double StartTime = 0.0;
};
