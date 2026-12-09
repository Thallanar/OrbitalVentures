#pragma once

#include <cstdint>
#include <vector>

#include "Terrain/BaseBuildingApi.h"

// Que chão vai em cada ponto do mapa da base: mato, areia ou terra, tirados de uma foto de satélite da área. A foto só
// guia: daqui sai um mapa de pesos, que o material lê para misturar as texturas. É C++ puro, testado fora do motor.
namespace Terrain
{
	/** Os pesos de um ponto, de 0 a 1, que somam 1. */
	struct FGroundWeights
	{
		float Mato = 0.0f;
		float Areia = 0.0f;
		float Terra = 0.0f;
	};

	/**
	 * O tipo de chão de uma cor (linear, de 0 a 1): mato onde o verde domina, medido em relação ao brilho, para a mata
	 * escura também contar; areia onde é claro; terra no resto.
	 */
	BASEBUILDING_API FGroundWeights ClassifyColor(float Red, float Green, float Blue);

	/**
	 * O mapa de pesos de uma imagem RGB em sRGB de 8 bits (Width × Height, 3 bytes por pixel, linha a linha), reduzido
	 * a OutSize × OutSize pela média de blocos e suavizado por um filtro gaussiano de BlurPixels (em pixels da saída).
	 * Sai em RGBA de 8 bits: R = mato, G = areia, B = terra, A = 255. Classificar uma vez, e suavizar de verdade, evita
	 * os blocos que a classificação feita no shader, com limites duros sobre a foto desfocada, deixava na costa.
	 */
	BASEBUILDING_API std::vector<uint8_t> BuildGroundClassMap(const std::vector<uint8_t>& Rgb, int Width, int Height, int OutSize, double BlurPixels);
}
