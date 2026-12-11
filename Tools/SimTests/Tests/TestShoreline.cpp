#include <chrono>
#include <cmath>
#include <cstdio>

#include "TestHarness.h"

#include "Terrain/Heightfield.h"
#include "Terrain/Shoreline.h"

using namespace Terrain;

OV_TEST(ShoreDistanceStraightCoast)
{
	// Terra a oeste de x = 0, mar a leste, num quadrado de 1 km em células de 10 m. A distância cresce em linha reta
	// mar adentro, é negativa em terra e zero na costa, entre os centros.
	const FShoreDistance Shore = ComputeShoreDistance([](double X, double) { return X > 0.0; }, -500.0, -500.0, 1000.0, 100, 1, 2000.0);
	OV_CHECK(Shore.Size == 100);
	OV_CHECK_NEAR(Shore.Spacing, 10.0, 1e-12);
	OV_CHECK_NEAR(Shore.Sample(0.0, 0.0), 0.0, 1e-9);
	OV_CHECK_NEAR(Shore.Sample(105.0, 37.0), 105.0, 1e-9);
	OV_CHECK_NEAR(Shore.Sample(-245.0, -200.0), -245.0, 1e-9);
	OV_CHECK_NEAR(Shore.Sample(495.0, 0.0), 495.0, 1e-9);
}

OV_TEST(ShoreDistanceRoundIsland)
{
	// Uma ilha redonda de 150 m de raio: no mar, a distância é a do centro menos o raio, em qualquer direção. Com
	// 4 × 4 pedaços por célula, o erro fica bem abaixo da célula de 10 m.
	const double Radius = 150.0;
	const FShoreDistance Shore = ComputeShoreDistance(
		[Radius](double X, double Y) { return std::hypot(X, Y) > Radius; }, -500.0, -500.0, 1000.0, 100, 4, 2000.0);
	for (double Angle = 0.0; Angle < 6.28; Angle += 0.37)
	{
		for (double Range : {60.0, 200.0, 340.0})
		{
			OV_CHECK_NEAR(Shore.Sample(Range * std::cos(Angle), Range * std::sin(Angle)), Range - Radius, 2.5);
		}
	}
}

OV_TEST(ShoreDistanceClampsAndUniform)
{
	// Longe da costa, a distância para no limite; um quadrado só de mar é todo limite, e um só de terra, o oposto.
	const FShoreDistance Coast = ComputeShoreDistance([](double X, double) { return X > 0.0; }, -500.0, -500.0, 1000.0, 50, 1, 100.0);
	OV_CHECK_NEAR(Coast.Sample(400.0, 0.0), 100.0, 1e-9);
	OV_CHECK_NEAR(Coast.Sample(-400.0, 0.0), -100.0, 1e-9);
	const FShoreDistance Sea = ComputeShoreDistance([](double, double) { return true; }, 0.0, 0.0, 100.0, 8, 2, 300.0);
	OV_CHECK_NEAR(Sea.Sample(50.0, 50.0), 300.0, 1e-9);
	const FShoreDistance Land = ComputeShoreDistance([](double, double) { return false; }, 0.0, 0.0, 100.0, 8, 2, 300.0);
	OV_CHECK_NEAR(Land.Sample(50.0, 50.0), -300.0, 1e-9);
}

OV_TEST(ShoreMipsHalveAndAverage)
{
	// Cada nível tem metade do lado e a média do anterior, até uma célula só.
	const FShoreDistance Shore = ComputeShoreDistance([](double X, double) { return X > 0.0; }, -40.0, -40.0, 80.0, 8, 1, 1000.0);
	const auto Mips = BuildShoreMips(Shore);
	OV_CHECK(Mips.size() == 4);
	OV_CHECK(Mips[1].size() == 16);
	OV_CHECK(Mips[3].size() == 1);
	OV_CHECK_NEAR(Mips[1][0], (Shore.At(0, 0) + Shore.At(1, 0) + Shore.At(0, 1) + Shore.At(1, 1)) / 4.0, 1e-5);
	// A costa no meio: o nível de uma célula só é a média de tudo, zero.
	OV_CHECK_NEAR(Mips[3][0], 0.0, 1e-4);
}

OV_TEST(ShoreDistanceTimeAtGameSize)
{
	// O tamanho do jogo: 20 km em 2048 células, com 2 × 2 pedaços. Só mede, para o registro: roda uma vez ao abrir.
	const auto Start = std::chrono::steady_clock::now();
	const FShoreDistance Shore = ComputeShoreDistance(
		[](double X, double Y) { return X + 0.3 * Y > 1500.0 + 200.0 * std::sin(Y / 700.0); }, -10000.0, -10000.0, 20000.0, 2048, 2, 3000.0);
	const double Seconds = std::chrono::duration<double>(std::chrono::steady_clock::now() - Start).count();
	std::printf("    20 km em 2048 x 2048 (x4): %.2f s\n", Seconds);
	OV_CHECK(Shore.Size == 2048);
}

OV_TEST(ResampleShoreJoinsMapAndSurroundings)
{
	// O mapa (−100 a 100 m) diz 10 m em tudo; o entorno (−500 a 500 m), 50 m. Dentro do mapa, longe da borda, vale o
	// mapa; fora, o entorno; na faixa da borda, um meio-termo; fora dos dois, o mar aberto.
	const FHeightfield Inner(41, 41, 5.0, -100.0, -100.0, 10.0f);
	const FHeightfield Outer(41, 41, 25.0, -500.0, -500.0, 50.0f);
	const FShoreDistance Shore = ResampleShore(Inner, Outer, 40.0, -600.0, -600.0, 1200.0, 120, 3000.0);
	OV_CHECK_NEAR(Shore.Sample(0.0, 0.0), 10.0, 1e-4);
	OV_CHECK_NEAR(Shore.Sample(300.0, 0.0), 50.0, 1e-4);
	const double Border = Shore.Sample(-85.0, 0.0);
	OV_CHECK(Border > 10.5 && Border < 49.5);
	OV_CHECK_NEAR(Shore.Sample(-580.0, -580.0), 3000.0, 1e-4);
}

OV_TEST(ResampleShoreCarriesTheRivers)
{
	// A distância até a beira dos rios entra no canal River, dentro do mapa; fora dele, vale o limite.
	const FHeightfield Inner(41, 41, 5.0, -100.0, -100.0, 10.0f);
	const FHeightfield Outer(41, 41, 25.0, -500.0, -500.0, 50.0f);
	FHeightfield Banks(41, 41, 5.0, -100.0, -100.0);
	for (int Row = 0; Row < 41; ++Row)
	{
		for (int Column = 0; Column < 41; ++Column)
		{
			Banks.Set(Column, Row, static_cast<float>(std::abs(-100.0 + Row * 5.0) - 8.0));
		}
	}
	const FShoreDistance Shore = ResampleShore(Inner, Outer, 40.0, -600.0, -600.0, 1200.0, 240, 3000.0, &Banks);
	OV_CHECK(Shore.River.size() == Shore.Meters.size());
	const auto RiverAt = [&Shore](int Column, int Row) { return Shore.River[static_cast<size_t>(Row) * Shore.Size + Column]; };
	// A célula com o centro em (x, y) = (2,5; 2,5), dentro do rio.
	OV_CHECK_NEAR(RiverAt(120, 120), 2.5 - 8.0, 0.5);
	OV_CHECK_NEAR(RiverAt(10, 10), 3000.0, 1e-3);
	const auto Mips = BuildGridMips(Shore.River, Shore.Size);
	OV_CHECK(Mips.size() > 3 && Mips[1].size() == 120u * 120u);
}
