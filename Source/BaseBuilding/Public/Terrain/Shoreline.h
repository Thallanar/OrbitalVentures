#pragma once

#include <functional>
#include <vector>

#include "Terrain/BaseBuildingApi.h"
#include "Terrain/Heightfield.h"

// A distância até a costa, para o mar da base: a espuma da beira d'água, as linhas de arrebentação que andam até a
// praia e a água mais clara e barrenta no raso. Os dados de relevo não têm o fundo do mar, então o mar "sabe" onde está
// só pela distância à terra. É C++ puro, testado fora do motor; a Unreal só guarda o resultado numa textura.
namespace Terrain
{
	/**
	 * Uma grade quadrada de Size × Size células, de lado Spacing metros, a primeira com o canto em (OriginX, OriginY),
	 * nos eixos do mundo. Cada célula guarda a distância à costa medida no centro dela, em metros: positiva no mar,
	 * negativa em terra, limitada a ±MaxDistance. O centro da célula i fica em Origin + (i + 0,5) Spacing, como o
	 * centro de um texel: lida como textura com filtro bilinear, a grade dá a distância certa entre os centros.
	 */
	struct BASEBUILDING_API FShoreDistance
	{
		int Size = 0;
		double OriginX = 0.0;
		double OriginY = 0.0;
		double Spacing = 1.0;
		std::vector<float> Meters;
		/** Opcional, do mesmo tamanho: a distância até a beira dos rios (m, positiva em terra; veja ResampleShore). */
		std::vector<float> River;

		bool IsEmpty() const { return Meters.empty(); }
		double GetExtent() const { return Size * Spacing; }
		float At(int Column, int Row) const { return Meters[static_cast<size_t>(Row) * Size + Column]; }

		/** A distância em (X, Y), interpolada entre os quatro centros em volta, como o filtro bilinear da textura. */
		double Sample(double X, double Y) const;
	};

	/**
	 * Calcula a distância à costa num quadrado de Extent metros a partir de (OriginX, OriginY), em Size × Size células.
	 * IsWater(X, Y) diz se um ponto é mar. Cada célula é dividida em Supersample × Supersample pedaços, e a distância
	 * sai da média deles: a costa fica mais fina que a célula. A distância de cada pedaço é a do centro dele ao centro
	 * do pedaço mais próximo do outro lado, menos meio pedaço (a costa passa entre os dois). Sem terra nenhuma, tudo é
	 * MaxDistance; sem mar, −MaxDistance.
	 */
	BASEBUILDING_API FShoreDistance ComputeShoreDistance(const std::function<bool(double X, double Y)>& IsWater,
		double OriginX, double OriginY, double Extent, int Size, int Supersample, double MaxDistance);

	/**
	 * Os mipmaps da grade, para a textura: cada nível tem metade do lado, com a média de 2 × 2 células do anterior, até
	 * 1 × 1. O primeiro é a própria grade. De longe, a espuma fica lisa em vez de cintilar.
	 */
	BASEBUILDING_API std::vector<std::vector<float>> BuildShoreMips(const FShoreDistance& Shore);

	/** Os mipmaps de uma grade quadrada qualquer de Size × Size valores, do mesmo jeito. */
	BASEBUILDING_API std::vector<std::vector<float>> BuildGridMips(const std::vector<float>& Values, int Size);

	/**
	 * A distância à costa da textura, a partir das distâncias que Terrain::ShapeCoast deixou na grade do mapa (Inner,
	 * fina) e na do entorno (Outer, larga): um quadrado de Extent metros a partir de (OriginX, OriginY), em Size × Size
	 * células. Dentro do mapa vale Inner; nos BlendBand metros da borda dele, Inner se mistura com Outer, para a costa
	 * não dar um salto na emenda; fora das duas, FarValue (o mar aberto). Com InnerRiver e OuterRiver (a distância até a
	 * beira dos rios nas grades do mapa e do entorno, Terrain::CarveRivers), a grade ganha o canal River, limitado a
	 * ±FarValue: a do mapa dentro dele, a do entorno fora, e FarValue fora das duas.
	 */
	BASEBUILDING_API FShoreDistance ResampleShore(const FHeightfield& Inner, const FHeightfield& Outer, double BlendBand,
		double OriginX, double OriginY, double Extent, int Size, double FarValue, const FHeightfield* InnerRiver = nullptr,
		const FHeightfield* OuterRiver = nullptr);
}
