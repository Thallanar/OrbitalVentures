#pragma once

#include <cstdint>
#include <vector>

#include "Terrain/BaseBuildingApi.h"
#include "Terrain/Heightfield.h"
#include "Terrain/TerrainShaping.h"

// O espalhamento da vegetação pelo chão da base (M2.5, passo 4d): onde cada touceira, arbusto ou árvore nasce, com que
// giro, tamanho e modelo. É C++ puro, testado fora do motor; a Unreal só desenha as instâncias que saem daqui.
//
// O chão é dividido numa grade fixa de candidatos, um a cada Spacing metros, cada um sorteado dentro do seu quadrado.
// O sorteio depende só da posição do candidato na grade e da semente da camada, e não de quem pede: um bloco gerado de
// novo sai igual, e dois blocos vizinhos emendam sem buraco nem repetição. Por isso o jogo pode gerar só os blocos em
// volta da câmera e jogar fora os que ficam longe.
namespace Terrain
{
	/**
	 * Uma grade quadrada de valores de 0 a 1 sobre uma área do mundo, lida como o material do chão lê a foto: a coluna
	 * anda com o Y (U), e a linha, com o X ao contrário (V = 1 − X). Fora da área, vale 0.
	 */
	class BASEBUILDING_API FDensityMap
	{
	public:
		FDensityMap() = default;

		/** Size × Size valores, linha a linha, cobrindo Extent metros a partir de (MinX, MinY). */
		FDensityMap(std::vector<float> Values, int Size, double MinX, double MinY, double Extent);

		/** Um canal (0 = R, o mato) de um mapa RGBA de 8 bits, como Terrain::BuildGroundClassMap o faz. */
		static FDensityMap FromRgba(const std::vector<uint8_t>& Rgba, int Size, int Channel, double MinX, double MinY, double Extent);

		bool IsEmpty() const { return Values.empty(); }

		/** O valor em (X, Y), em metros, interpolado entre os quatro pixels em volta. */
		double Sample(double X, double Y) const;

	private:
		std::vector<float> Values;
		int Size = 0;
		double MinX = 0.0;
		double MinY = 0.0;
		double Extent = 1.0;
	};

	/** Um modelo de uma camada: Weight é a chance relativa de ser o escolhido; a escala é sorteada entre as duas. */
	struct FScatterVariant
	{
		int Mesh = 0;
		double Weight = 1.0;
		double MinScale = 1.0;
		double MaxScale = 1.0;
	};

	/** Uma camada de vegetação: um tipo de planta, com as regras de onde ela nasce. */
	struct FScatterLayer
	{
		double Spacing = 1.0;          // m entre os candidatos da grade
		double DensityLow = 0.3;       // abaixo deste valor do mapa, nada nasce
		double DensityHigh = 0.7;      // acima dele, todo candidato nasce; entre os dois, a chance sobe em curva suave
		double MaxSlope = 30.0;        // graus: mais íngreme que isto, nada nasce
		double MinAboveSea = 1.0;      // m acima do mar
		double MaxAboveSea = 1.0e9;    // m acima do mar: o mangue só nasce rente à água
		// Manchas: um ruído suave, de manchas com uns ClusterScale metros, multiplica a chance; abaixo de ClusterLow nada
		// nasce, acima de ClusterHigh nada falta. Faz os bosques e as clareiras. Com ClusterScale 0, sem manchas.
		double ClusterScale = 0.0;
		double ClusterLow = 0.4;
		double ClusterHigh = 0.6;
		double SlopeAlign = 1.0;       // de 0 (em pé) a 1 (deitada na encosta)
		uint32_t Seed = 1;
		std::vector<FScatterVariant> Variants;
	};

	/** Uma planta: posição em metros (eixos do mundo), giro em torno do próprio eixo (graus), escala e o eixo de cima. */
	struct FScatterInstance
	{
		double X = 0.0;
		double Y = 0.0;
		double Z = 0.0;
		double Yaw = 0.0;
		double Scale = 1.0;
		int Mesh = 0;
		FTerrainNormal Up;
		/** Um sorteio de 0 a 1 só para o desenho: o jogo some com as plantas de longe aos poucos, as de Fade alto primeiro. */
		double Fade = 0.0;
	};

	/**
	 * As plantas de uma camada num bloco quadrado [MinX, MinX + Size) × [MinY, MinY + Size), em metros. Ficam fora do
	 * relevo, do mar (abaixo de SeaLevel + MinAboveSea) e de toda área de Exclusions (o pátio da plataforma, prédios).
	 */
	BASEBUILDING_API std::vector<FScatterInstance> ScatterCell(const FScatterLayer& Layer, const FHeightfield& Field,
		const FDensityMap& Density, double SeaLevel, const std::vector<FTerrainRect>& Exclusions,
		double MinX, double MinY, double Size);
}
