#pragma once

#include <cstdint>
#include <functional>
#include <vector>

#include "Terrain/BaseBuildingApi.h"
#include "Terrain/Heightfield.h"
#include "Terrain/TerrainShaping.h"

// O chão da base "do zero": que tipo de chão vai em cada ponto, por regras sobre o relevo, e não pela foto de
// satélite. Serve para qualquer sítio, porque só precisa do relevo e da distância até a costa (Terrain::ShapeCoast).
// Sai no mesmo formato do mapa que Terrain::BuildGroundClassMap tira da foto, e o material do chão e a vegetação o
// leem sem mudança. É C++ puro, testado fora do motor.
namespace Terrain
{
	/** As medidas das regras, em metros, a não ser onde dito. */
	struct FGroundRuleSet
	{
		double BeachWidth = 45.0;     // a praia: areia até aqui terra adentro
		double BeachJitter = 20.0;    // quanto a borda da praia ondula, para cada lado
		double RestingaHeight = 15.0; // a restinga: baixa, até esta altura acima do mar...
		double RestingaReach = 400.0; // ...e até esta distância da costa; a areia rareia terra adentro
		double MangueHeight = 4.0;    // o mangue: baixo, até esta altura acima do mar...
		double ShelterRadius = 250.0; // ...e abrigado: nenhuma água a esta distância passa de ShelterOpenSea da costa
		double ShelterOpenSea = 120.0;
		double CliffSlope = 0.35;     // a encosta vira terra exposta a partir desta inclinação (tangente: uns 19°)...
		double CliffSlopeFull = 0.7;  // ...e é toda terra a partir desta (uns 35°)
		double ClearingScale = 150.0; // o tamanho das clareiras do platô
		double ClearingCover = 0.06;  // a fração das regiões de clareira que é clareira
		double ClearingRegion = 1200.0; // o tamanho das regiões onde há clareiras (o resto é mata fechada)
		double ClearMargin = 30.0;    // a terra batida em volta das construções, além do retângulo delas
		double RiverMud = 0.0;        // a lama na beira dos rios (zero: a terra clara dela desenhava um meio-fio)...
		double RiverGallery = 25.0;   // ...e a mata ciliar até aqui da beira
		// O verdor do mato (o canal A do mapa de tipos): na estiagem, o capim seca nos altos, longe da água, e na terra
		// arenosa da restinga; fica verde nos vales, onde a água do chão fica, e perto dos rios e do mangue.
		double LushBase = 0.62;       // o verdor de um ponto sem nada disso
		double LushValleyRadius = 200.0; // o raio do anel em volta em que o vale é medido...
		double LushValleyDepth = 6.0; // ...e quantos metros abaixo da média do anel fazem o ponto todo verde (acima, seco)
		double LushRiverReach = 150.0; // perto de um rio, até aqui da beira, o mato fica verde
		double LushSandy = 0.35;      // quanto a restinga seca o mato
		double LushNoiseScale = 350.0; // as manchas de capim seco e verde, que nenhuma regra explica...
		double LushNoise = 0.6;       // ...e a força delas
		double MacroScale = 220.0;    // as manchas claras e escuras do chão
		double MacroStrength = 0.45;  // de 1 − isso a 1 + isso
		uint32_t Seed = 7;
	};

	/** Os dois mapas do chão, Size × Size pixels, RGBA de 8 bits, linha a linha. */
	struct FGroundMaps
	{
		int Size = 0;
		/** R mato, G areia, B terra (somam 255): o formato de Terrain::BuildGroundClassMap. A, o verdor do mato (255,
		 * verde; 0, capim seco), que o mapa tirado da foto deixa em 255. */
		std::vector<uint8_t> Classes;
		/** A guia de claro e escuro, cinza em sRGB, com brilho linear em volta de GuideMean: faz o papel da foto. */
		std::vector<uint8_t> Guide;
	};

	/** Roda Body(0) a Body(Count − 1), em qualquer ordem, talvez em paralelo (o jogo passa o ParallelFor da Unreal). */
	using FRowRunner = std::function<void(int Count, const std::function<void(int)>& Body)>;

	/**
	 * Os mapas do quadrado de Extent metros a partir de (MinX, MinY), na orientação da foto (a coluna anda com o Y, e a
	 * linha, com o X ao contrário; veja Terrain::FDensityMap). Field é o relevo, já com a costa refeita; Shore, a
	 * distância até a costa na mesma grade (positiva no mar); WaterLevel, a altura da água. Clearings são as áreas das
	 * construções, que ganham terra batida em volta. GuideMean é o brilho linear médio da guia. RunRows, se dado, roda
	 * as linhas da imagem (em paralelo, no jogo); sem ele, uma depois da outra. RiverBanks, se dado, é a distância até a
	 * beira dos rios (Terrain::CarveRivers): o leito fica terra, sem planta, e as margens, lama e mata ciliar.
	 */
	BASEBUILDING_API FGroundMaps BuildRuleGroundMaps(const FHeightfield& Field, const FHeightfield& Shore, double WaterLevel,
		double MinX, double MinY, double Extent, int Size, const std::vector<FTerrainRect>& Clearings,
		const FGroundRuleSet& Rules, double GuideMean, const FRowRunner& RunRows = nullptr,
		const FHeightfield* RiverBanks = nullptr);
}
