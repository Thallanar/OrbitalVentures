#pragma once

#include <cstdint>

#include "Terrain/BaseBuildingApi.h"
#include "Terrain/Heightfield.h"

// O preparo do relevo amostrado antes de virar malha. Todas as operações deixam a borda da grade como estava, dentro
// de uma faixa (BorderBand), para o terreno continuar encostando no do Cesium sem degrau.
namespace Terrain
{
	/** Retângulo em metros nos eixos do mundo (X para leste, Y para sul). */
	struct FTerrainRect
	{
		double MinX = 0.0;
		double MinY = 0.0;
		double MaxX = 0.0;
		double MaxY = 0.0;
	};

	/** Peso de 0 na borda da grade a 1 a BorderBand metros dela, com subida suave: quanto uma mudança vale em (X, Y). */
	BASEBUILDING_API double InteriorWeight(const FHeightfield& Field, double X, double Y, double BorderBand);

	/**
	 * Suaviza o relevo com um filtro gaussiano de raio Radius (m). O relevo mundial do Cesium aqui tem uns 30 m de
	 * resolução e, amostrado a cada 5 m, mostra os triângulos da malha original: o filtro os apaga.
	 */
	BASEBUILDING_API void SmoothHeightfield(FHeightfield& Field, double Radius, double BorderBand);

	/**
	 * Acrescenta relevo fino, que o Cesium não tem: ruído suave de amplitude Amplitude (m) e comprimento de onda
	 * Wavelength (m), em três oitavas. O mesmo Seed dá sempre o mesmo chão. Abaixo de FloorHeight (o mar, que é plano),
	 * o relevo fino não entra, e ele cresce aos poucos nos 2 m acima dela.
	 */
	BASEBUILDING_API void AddMicroRelief(FHeightfield& Field, double Amplitude, double Wavelength, uint32_t Seed, double BorderBand,
		double FloorHeight = -1e30);

	/**
	 * Aplaina um retângulo na altura Height (m), como o chão sob o pátio da plataforma ou sob um prédio, com uma rampa
	 * suave de Falloff metros em volta até o relevo de antes.
	 */
	BASEBUILDING_API void FlattenRect(FHeightfield& Field, const FTerrainRect& Rect, double Height, double Falloff);

	/**
	 * Afunda o mar: todo ponto abaixo de Threshold vai para FloorHeight. No mundo do jogo, plano e tangente à Terra na
	 * plataforma, o nível do mar "desce" com a distância (a curvatura: 0,5 m a 2,5 km), e um plano de água reto deixava o
	 * mar perto da costa de fora, num tom diferente. Com o fundo bem abaixo do plano, ele cobre o mar inteiro.
	 */
	BASEBUILDING_API void SinkSea(FHeightfield& Field, double Threshold, double FloorHeight);

	/**
	 * Desentorta o relevo: soma a cada ponto a queda da curvatura da Terra, d² / 2R, com d a distância à plataforma (a
	 * origem). O mundo do jogo é plano e tangente à Terra na plataforma, e longe dela o chão "desce": o mar fica 15,7 m
	 * mais baixo a 14 km. A vista da base é um mapa de jogo, com um mar plano: sem a correção, um plano de água reto
	 * cobriria o litoral distante.
	 */
	BASEBUILDING_API void Uncurve(FHeightfield& Field, double EarthRadius);

	/**
	 * Afunda a borda da grade: numa faixa de Band metros, o chão desce suavemente até FloorHeight. O entorno da base
	 * termina assim, abaixo do mar e longe, em vez de acabar num corte.
	 */
	BASEBUILDING_API void SinkBorder(FHeightfield& Field, double Band, double FloorHeight);
}
