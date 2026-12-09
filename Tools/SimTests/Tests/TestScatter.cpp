#include <algorithm>
#include <cmath>
#include <cstdint>
#include <tuple>
#include <vector>

#include "TestHarness.h"

#include "Terrain/Scatter.h"

using namespace Terrain;

namespace
{
	/** Um chão plano de 200 × 200 m, de (−100, −100) a (100, 100), a 10 m de altura. */
	FHeightfield FlatField()
	{
		return FHeightfield(201, 201, 1.0, -100.0, -100.0, 10.0f);
	}

	FDensityMap UniformDensity(float Value)
	{
		return FDensityMap(std::vector<float>(16, Value), 4, -100.0, -100.0, 200.0);
	}

	FScatterLayer GrassLayer()
	{
		FScatterLayer Layer;
		Layer.Spacing = 2.0;
		Layer.DensityLow = 0.2;
		Layer.DensityHigh = 0.6;
		Layer.Seed = 7;
		Layer.Variants = {{0, 3.0, 0.8, 1.2}, {1, 1.0, 1.0, 1.0}};
		return Layer;
	}

	using FKey = std::tuple<double, double, int, double>;

	std::vector<FKey> Keys(const std::vector<FScatterInstance>& Instances)
	{
		std::vector<FKey> Result;
		for (const FScatterInstance& I : Instances)
		{
			Result.emplace_back(I.X, I.Y, I.Mesh, I.Yaw);
		}
		std::sort(Result.begin(), Result.end());
		return Result;
	}
}

OV_TEST(ScatterCellsTileWithoutSeams)
{
	// Um bloco de 80 m e os quatro de 40 m que o cobrem dão exatamente as mesmas plantas: nem buraco, nem repetição,
	// nem sorteio diferente. É o que deixa o jogo gerar só os blocos em volta da câmera.
	const FHeightfield Field = FlatField();
	const FDensityMap Density = UniformDensity(0.4f);
	const FScatterLayer Layer = GrassLayer();
	const std::vector<FScatterInstance> Whole = ScatterCell(Layer, Field, Density, 0.0, {}, -40.0, -40.0, 80.0);
	std::vector<FScatterInstance> Parts;
	for (double X : {-40.0, 0.0})
	{
		for (double Y : {-40.0, 0.0})
		{
			const std::vector<FScatterInstance> Part = ScatterCell(Layer, Field, Density, 0.0, {}, X, Y, 40.0);
			for (const FScatterInstance& I : Part)
			{
				OV_CHECK(I.X >= X && I.X < X + 40.0 && I.Y >= Y && I.Y < Y + 40.0);
			}
			Parts.insert(Parts.end(), Part.begin(), Part.end());
		}
	}
	OV_CHECK(!Whole.empty());
	OV_CHECK(Keys(Whole) == Keys(Parts));
	// E gerar de novo dá o mesmo.
	OV_CHECK(Keys(Whole) == Keys(ScatterCell(Layer, Field, Density, 0.0, {}, -40.0, -40.0, 80.0)));
}

OV_TEST(ScatterFollowsDensity)
{
	const FHeightfield Field = FlatField();
	const FScatterLayer Layer = GrassLayer();
	// Acima de DensityHigh, todo candidato nasce: 80 × 80 m a cada 2 m são 1600.
	OV_CHECK(ScatterCell(Layer, Field, UniformDensity(0.9f), 0.0, {}, -40.0, -40.0, 80.0).size() == 1600);
	OV_CHECK(ScatterCell(Layer, Field, UniformDensity(0.1f), 0.0, {}, -40.0, -40.0, 80.0).empty());
	// No meio da rampa (0,4, entre 0,2 e 0,6), metade, com a folga do sorteio.
	const double Half = static_cast<double>(ScatterCell(Layer, Field, UniformDensity(0.4f), 0.0, {}, -40.0, -40.0, 80.0).size());
	OV_CHECK_NEAR(Half / 1600.0, 0.5, 0.05);

	// Os modelos saem na proporção dos pesos (3 para 1), e as escalas, dentro da faixa de cada um.
	const std::vector<FScatterInstance> All = ScatterCell(Layer, Field, UniformDensity(0.9f), 0.0, {}, -100.0, -100.0, 200.0);
	const double First = static_cast<double>(std::count_if(All.begin(), All.end(), [](const FScatterInstance& I) { return I.Mesh == 0; }));
	OV_CHECK_NEAR(First / All.size(), 0.75, 0.03);
	for (const FScatterInstance& I : All)
	{
		OV_CHECK(I.Mesh == 0 ? (I.Scale >= 0.8 && I.Scale <= 1.2) : I.Scale == 1.0);
		OV_CHECK(I.Yaw >= 0.0 && I.Yaw < 360.0);
		OV_CHECK(I.Fade >= 0.0 && I.Fade < 1.0);
		OV_CHECK_NEAR(I.Z, 10.0, 1e-6);
	}
}

OV_TEST(ScatterDensityMapMatchesTheGroundMaterial)
{
	// O mapa é lido como o material do chão lê a foto: coluna com o Y, linha com o X ao contrário. Um mapa de 2 × 2 com
	// só o pixel da primeira linha e primeira coluna aceso cobre o canto de X alto e Y baixo (o nordeste).
	std::vector<uint8_t> Rgba(2 * 2 * 4, 0);
	Rgba[0] = 255;
	const FDensityMap Map = FDensityMap::FromRgba(Rgba, 2, 0, -100.0, -100.0, 200.0);
	OV_CHECK_NEAR(Map.Sample(90.0, -90.0), 1.0, 1e-9);
	OV_CHECK_NEAR(Map.Sample(-90.0, -90.0), 0.0, 1e-9);
	OV_CHECK_NEAR(Map.Sample(90.0, 90.0), 0.0, 1e-9);
	OV_CHECK_NEAR(Map.Sample(0.0, 0.0), 0.25, 1e-9);
	OV_CHECK(Map.Sample(150.0, 0.0) == 0.0);  // fora da área

	// Então as plantas ficam só desse lado: a interpolação vai a zero no centro dos pixels apagados, a 50 m da borda.
	const std::vector<FScatterInstance> Plants = ScatterCell(GrassLayer(), FlatField(), Map, 0.0, {}, -100.0, -100.0, 200.0);
	OV_CHECK(!Plants.empty());
	for (const FScatterInstance& I : Plants)
	{
		OV_CHECK(I.X > -50.0 && I.Y < 50.0);
	}
}

OV_TEST(ScatterAvoidsSeaSlopesAndExclusions)
{
	const FDensityMap Density = UniformDensity(1.0f);
	const FScatterLayer Layer = GrassLayer();

	// O pátio da plataforma (uma área excluída) fica limpo.
	const FTerrainRect Pad{-20.0, -10.0, 20.0, 10.0};
	for (const FScatterInstance& I : ScatterCell(Layer, FlatField(), Density, 0.0, {Pad}, -100.0, -100.0, 200.0))
	{
		OV_CHECK(!(I.X >= Pad.MinX && I.X <= Pad.MaxX && I.Y >= Pad.MinY && I.Y <= Pad.MaxY));
	}

	// Metade do chão no mar: a oeste (X < 0) a 0 m, a leste a 5 m, com o mar a 0 m. Só a leste nasce.
	FHeightfield Coast = FlatField();
	for (int Row = 0; Row < Coast.GetRows(); ++Row)
	{
		for (int Column = 0; Column < Coast.GetColumns(); ++Column)
		{
			Coast.Set(Column, Row, Column <= 100 ? 0.0f : 5.0f);
		}
	}
	const std::vector<FScatterInstance> OnCoast = ScatterCell(Layer, Coast, Density, 0.0, {}, -100.0, -100.0, 200.0);
	OV_CHECK(!OnCoast.empty());
	for (const FScatterInstance& I : OnCoast)
	{
		OV_CHECK(I.Z >= 1.0);
	}

	// Uma encosta de 45°: com o limite de 30°, nada; com 50°, as plantas deitam com a encosta (SlopeAlign 1).
	FHeightfield Slope = FlatField();
	for (int Row = 0; Row < Slope.GetRows(); ++Row)
	{
		for (int Column = 0; Column < Slope.GetColumns(); ++Column)
		{
			Slope.Set(Column, Row, static_cast<float>(200 + Column));
		}
	}
	OV_CHECK(ScatterCell(Layer, Slope, Density, 0.0, {}, -50.0, -50.0, 100.0).empty());
	FScatterLayer Steep = Layer;
	Steep.MaxSlope = 50.0;
	const std::vector<FScatterInstance> Leaning = ScatterCell(Steep, Slope, Density, 0.0, {}, -50.0, -50.0, 100.0);
	OV_CHECK(!Leaning.empty());
	OV_CHECK_NEAR(Leaning.front().Up.Z, std::cos(3.14159265358979 / 4.0), 1e-3);
	Steep.SlopeAlign = 0.0;
	OV_CHECK_NEAR(ScatterCell(Steep, Slope, Density, 0.0, {}, -50.0, -50.0, 100.0).front().Up.Z, 1.0, 1e-9);
}

OV_TEST(ScatterMakesGrovesAndClearings)
{
	// Com manchas, uma parte do chão fica vazia (as clareiras) e outra cheia (os bosques), e os blocos continuam
	// emendando sem costura.
	const FHeightfield Field = FlatField();
	const FDensityMap Density = UniformDensity(1.0f);
	FScatterLayer Grove = GrassLayer();
	Grove.ClusterScale = 40.0;
	Grove.ClusterLow = 0.45;
	Grove.ClusterHigh = 0.55;
	const std::vector<FScatterInstance> Whole = ScatterCell(Grove, Field, Density, 0.0, {}, -100.0, -100.0, 200.0);
	const double Fraction = static_cast<double>(Whole.size()) / (100.0 * 100.0);
	OV_CHECK(Fraction > 0.2 && Fraction < 0.8);
	std::vector<FScatterInstance> Parts;
	for (double X : {-100.0, 0.0})
	{
		for (double Y : {-100.0, 0.0})
		{
			const std::vector<FScatterInstance> Part = ScatterCell(Grove, Field, Density, 0.0, {}, X, Y, 100.0);
			Parts.insert(Parts.end(), Part.begin(), Part.end());
		}
	}
	OV_CHECK(Keys(Whole) == Keys(Parts));

	// Uma clareira é um quadrado de 10 m inteiro sem planta, e um bosque, um quadrado de 10 m inteiro cheio (25 de 25).
	int Empty = 0;
	int Full = 0;
	for (int BX = 0; BX < 20; ++BX)
	{
		for (int BY = 0; BY < 20; ++BY)
		{
			const double MinX = -100.0 + BX * 10.0;
			const double MinY = -100.0 + BY * 10.0;
			const size_t Count = ScatterCell(Grove, Field, Density, 0.0, {}, MinX, MinY, 10.0).size();
			Empty += Count == 0 ? 1 : 0;
			Full += Count == 25 ? 1 : 0;
		}
	}
	OV_CHECK(Empty > 40);
	OV_CHECK(Full > 40);
}

OV_TEST(ScatterKeepsMangroveNearTheWater)
{
	// Um chão em rampa, de 0 a 20 m: com MaxAboveSea 5, só a faixa baixa recebe planta.
	FHeightfield Ramp = FlatField();
	for (int Row = 0; Row < Ramp.GetRows(); ++Row)
	{
		for (int Column = 0; Column < Ramp.GetColumns(); ++Column)
		{
			Ramp.Set(Column, Row, static_cast<float>(Column) * 0.1f);
		}
	}
	FScatterLayer Mangrove = GrassLayer();
	Mangrove.MinAboveSea = 0.5;
	Mangrove.MaxAboveSea = 5.0;
	const std::vector<FScatterInstance> Plants = ScatterCell(Mangrove, Ramp, UniformDensity(1.0f), 0.0, {}, -100.0, -100.0, 200.0);
	OV_CHECK(!Plants.empty());
	for (const FScatterInstance& I : Plants)
	{
		OV_CHECK(I.Z >= 0.5 && I.Z <= 5.0);
	}
}
