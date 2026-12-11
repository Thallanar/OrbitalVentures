#include <cmath>
#include <vector>

#include "TestHarness.h"

#include "Terrain/GroundRules.h"
#include "Terrain/Scatter.h"

using namespace Terrain;

namespace
{
	/**
	 * Uma costa reta em x = 0, com o mar a leste: a terra sobe numa rampa até um platô de 30 m a partir de x = −600, e
	 * uma encosta de 45° entre x = −900 e −870. A distância até a costa é −x em terra e x no mar.
	 */
	struct FScene
	{
		FHeightfield Field{401, 81, 5.0, -1500.0, -200.0};
		FHeightfield Shore{401, 81, 5.0, -1500.0, -200.0};
		FScene()
		{
			for (int Row = 0; Row < 81; ++Row)
			{
				for (int Column = 0; Column < 401; ++Column)
				{
					const double X = -1500.0 + Column * 5.0;
					double Height = X > 0.0 ? -2.0 : std::min(30.0, -X * 0.05);
					if (X < -870.0)
					{
						Height = 30.0 + std::min(30.0, -870.0 - X);
					}
					Field.Set(Column, Row, static_cast<float>(Height));
					Shore.Set(Column, Row, static_cast<float>(X));
				}
			}
		}
	};

	FGroundMaps Build(const FScene& Scene, const std::vector<FTerrainRect>& Clearings = {})
	{
		return BuildRuleGroundMaps(Scene.Field, Scene.Shore, 0.0, -1500.0, -200.0, 2000.0, 400, Clearings, FGroundRuleSet(), 0.067);
	}
}

OV_TEST(GroundRulesPutSandOnTheBeachAndForestInland)
{
	const FScene Scene;
	const FGroundMaps Maps = Build(Scene);
	OV_CHECK(Maps.Size == 400 && Maps.Classes.size() == 400u * 400u * 4u && Maps.Guide.size() == Maps.Classes.size());
	// Lidos como a vegetação lê (a orientação da foto).
	const FDensityMap Mato = FDensityMap::FromRgba(Maps.Classes, Maps.Size, 0, -1500.0, -200.0, 2000.0);
	const FDensityMap Areia = FDensityMap::FromRgba(Maps.Classes, Maps.Size, 1, -1500.0, -200.0, 2000.0);
	const FDensityMap Terra = FDensityMap::FromRgba(Maps.Classes, Maps.Size, 2, -1500.0, -200.0, 2000.0);
	// A praia, 10 m terra adentro, é areia; o fundo do mar também.
	OV_CHECK(Areia.Sample(-10.0, 0.0) > 0.9);
	OV_CHECK(Areia.Sample(100.0, 0.0) > 0.9);
	// A encosta de 45° é terra exposta.
	OV_CHECK(Terra.Sample(-885.0, 0.0) > 0.8);
	// No platô, longe da restinga e da encosta, a maior parte é mato, com clareiras.
	int Forest = 0, Total = 0;
	for (double X = -1450.0; X <= -1000.0; X += 10.0)
	{
		for (double Y = -190.0; Y <= 190.0; Y += 10.0)
		{
			Forest += Mato.Sample(X, Y) > 0.5 ? 1 : 0;
			++Total;
		}
	}
	const double Cover = 1.0 - double(Forest) / Total;
	OV_CHECK(Cover < 0.35);
	// Os três pesos somam 1 em todo pixel.
	for (size_t Pixel = 0; Pixel < Maps.Classes.size(); Pixel += 4 * 997)
	{
		OV_CHECK(Maps.Classes[Pixel] + Maps.Classes[Pixel + 1] + Maps.Classes[Pixel + 2] == 255);
	}
}

OV_TEST(GroundRulesClearAroundBuildingsAndAreRepeatable)
{
	const FScene Scene;
	const FGroundMaps Maps = Build(Scene, {{-1300.0, -50.0, -1250.0, 50.0}});
	const FDensityMap Terra = FDensityMap::FromRgba(Maps.Classes, Maps.Size, 2, -1500.0, -200.0, 2000.0);
	OV_CHECK(Terra.Sample(-1275.0, 0.0) > 0.95);
	OV_CHECK(Terra.Sample(-1240.0, 0.0) > 0.6);
	// A mesma entrada dá sempre o mesmo chão.
	OV_CHECK(Build(Scene, {{-1300.0, -50.0, -1250.0, 50.0}}).Classes == Maps.Classes);
	// A guia gira em volta do brilho médio (0,067 linear, uns 73 em sRGB).
	double Sum = 0.0;
	for (size_t Pixel = 0; Pixel < Maps.Guide.size(); Pixel += 4)
	{
		Sum += Maps.Guide[Pixel];
	}
	const double Mean = Sum / (Maps.Guide.size() / 4);
	OV_CHECK(Mean > 60.0 && Mean < 85.0);
}

OV_TEST(GroundRulesKeepMangroveInShelteredWater)
{
	// Um rio de 40 m de largura, em y de −20 a 20, entrando na terra baixa (2 m) longe do mar: as margens são mangue
	// (mato), e não praia.
	FHeightfield Field(201, 201, 5.0, -500.0, -500.0, 2.0f);
	FHeightfield Shore(201, 201, 5.0, -500.0, -500.0);
	for (int Row = 0; Row < 201; ++Row)
	{
		const double Y = -500.0 + Row * 5.0;
		for (int Column = 0; Column < 201; ++Column)
		{
			Shore.Set(Column, Row, static_cast<float>(20.0 - std::abs(Y)));
		}
	}
	const FGroundMaps Maps = BuildRuleGroundMaps(Field, Shore, 0.0, -500.0, -500.0, 1000.0, 200, {}, FGroundRuleSet(), 0.067);
	const FDensityMap Mato = FDensityMap::FromRgba(Maps.Classes, Maps.Size, 0, -500.0, -500.0, 1000.0);
	OV_CHECK(Mato.Sample(0.0, 30.0) > 0.8);
	OV_CHECK(Mato.Sample(100.0, -35.0) > 0.8);
}

OV_TEST(GroundRulesFollowTheRiverBanks)
{
	// Um rio em y = 0 no platô: a distância até a beira é |y| − 10. O leito é terra, e as margens são mato.
	const FScene Scene;
	FHeightfield Banks(401, 81, 5.0, -1500.0, -200.0);
	for (int Row = 0; Row < 81; ++Row)
	{
		for (int Column = 0; Column < 401; ++Column)
		{
			Banks.Set(Column, Row, static_cast<float>(std::abs(-200.0 + Row * 5.0) - 10.0));
		}
	}
	const FGroundMaps Maps = BuildRuleGroundMaps(Scene.Field, Scene.Shore, 0.0, -1500.0, -200.0, 2000.0, 400, {},
		FGroundRuleSet(), 0.067, nullptr, &Banks);
	const FDensityMap Mato = FDensityMap::FromRgba(Maps.Classes, Maps.Size, 0, -1500.0, -200.0, 2000.0);
	const FDensityMap Terra = FDensityMap::FromRgba(Maps.Classes, Maps.Size, 2, -1500.0, -200.0, 2000.0);
	OV_CHECK(Terra.Sample(-1300.0, 0.0) > 0.9);
	OV_CHECK(Mato.Sample(-1300.0, 25.0) > 0.9);
}

OV_TEST(GroundRulesKeepGrassGreenInValleysAndNearRivers)
{
	// O verdor (canal A): um platô de 30 m com um vale de 20 m de fundo ao longo de y = 0 e um rio no fundo dele.
	FHeightfield Field(401, 401, 5.0, -1000.0, -1000.0);
	FHeightfield Shore(401, 401, 5.0, -1000.0, -1000.0, -5000.0f);
	FHeightfield Banks(401, 401, 5.0, -1000.0, -1000.0);
	for (int Row = 0; Row < 401; ++Row)
	{
		const double Y = -1000.0 + Row * 5.0;
		for (int Column = 0; Column < 401; ++Column)
		{
			Field.Set(Column, Row, static_cast<float>(30.0 - 20.0 * std::exp(-Y * Y / (2.0 * 80.0 * 80.0))));
			Banks.Set(Column, Row, static_cast<float>(std::abs(Y) - 5.0));
		}
	}
	const auto MeanLush = [](const FGroundMaps& Maps, double MinY, double MaxY)
	{
		const FDensityMap Lush = FDensityMap::FromRgba(Maps.Classes, Maps.Size, 3, -1000.0, -1000.0, 2000.0);
		double Sum = 0.0;
		int Count = 0;
		for (double X = -900.0; X <= 900.0; X += 20.0)
		{
			for (double Y = MinY; Y <= MaxY; Y += 10.0)
			{
				Sum += Lush.Sample(X, Y);
				++Count;
			}
		}
		return Sum / Count;
	};
	// Com o rio, a beira dele é toda verde, e o platô longe dele, mais seco.
	const FGroundMaps WithRiver = BuildRuleGroundMaps(Field, Shore, 0.0, -1000.0, -1000.0, 2000.0, 400, {}, FGroundRuleSet(),
		0.067, nullptr, &Banks);
	OV_CHECK(MeanLush(WithRiver, 10.0, 40.0) > 0.95);
	OV_CHECK(MeanLush(WithRiver, 400.0, 900.0) < 0.75);
	// Sem o rio, só pelo relevo: a encosta baixa do vale é mais verde que o platô.
	const FGroundMaps Dry = BuildRuleGroundMaps(Field, Shore, 0.0, -1000.0, -1000.0, 2000.0, 400, {}, FGroundRuleSet(), 0.067);
	OV_CHECK(MeanLush(Dry, 0.0, 60.0) > MeanLush(Dry, 400.0, 900.0) + 0.15);
}
