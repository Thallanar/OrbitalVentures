#include <cmath>
#include <cstdio>
#include <fstream>
#include <string>
#include <vector>

#include "TestHarness.h"

#include "Terrain/Rivers.h"

using namespace Terrain;

namespace
{
	/** Um vale que desce para leste, de 12 m em x = −1000 a 2 m em x = 1000, com o fundo em y = 0. */
	FHeightfield Valley()
	{
		FHeightfield Field(401, 201, 5.0, -1000.0, -500.0);
		for (int Row = 0; Row < 201; ++Row)
		{
			for (int Column = 0; Column < 401; ++Column)
			{
				const double X = -1000.0 + Column * 5.0;
				const double Y = -500.0 + Row * 5.0;
				Field.Set(Column, Row, static_cast<float>(7.0 - 0.005 * X + 0.02 * std::abs(Y)));
			}
		}
		return Field;
	}

	FRiver Straight()
	{
		FRiver River;
		River.Kind = "river";
		River.Width = 20.0;
		for (double X = -1100.0; X <= 1100.0; X += 100.0)
		{
			River.X.push_back(X);
			River.Y.push_back(0.0);
		}
		return River;
	}
}

OV_TEST(RiversLoadFromTheFile)
{
	const std::string Path = "/tmp/ov_test_rios.txt";
	{
		std::ofstream File(Path);
		File << "# comentario\nriver 25.0 0 0 10 0 20 5  # osm way 1\nstream 6 1 1\nstream 6.0 -5 -5 -10 -10\n";
	}
	std::vector<FRiver> Rivers;
	OV_CHECK(LoadRivers(Path, Rivers));
	OV_CHECK(Rivers.size() == 2); // a linha com um ponto só fica de fora
	OV_CHECK(Rivers[0].Kind == "river" && Rivers[0].Width == 25.0 && Rivers[0].X.size() == 3 && Rivers[0].Y[2] == 5.0);
	OV_CHECK(Rivers[1].Kind == "stream" && Rivers[1].X[1] == -10.0);
	std::remove(Path.c_str());
	OV_CHECK(!LoadRivers("/tmp/ov_nao_existe.txt", Rivers));
}

OV_TEST(RiversCarveABedThatFlowsDownhill)
{
	FHeightfield Field = Valley();
	const FHeightfield Before = Field;
	FRiverCarve Params;
	Params.SeaWater = 0.0;
	FRiverFields Fields;
	const std::vector<FRiverPath> Paths = CarveRivers(Field, {Straight()}, Params, &Fields);
	const FHeightfield& Banks = Fields.Banks;
	OV_CHECK(Paths.size() == 1);
	const std::vector<FRiverSample>& Samples = Paths[0].Samples;
	OV_CHECK(Samples.size() > 800);
	for (size_t I = 1; I < Samples.size(); ++I)
	{
		OV_CHECK(Samples[I].Level <= Samples[I - 1].Level + 1e-9); // sempre descendo
		OV_CHECK(Samples[I].Level >= Params.SeaWater);             // nunca abaixo do mar
		OV_CHECK(Samples[I].Along > Samples[I - 1].Along);
	}
	// O nível segue o fundo do vale (7 − 0,005 x) no meio do caminho.
	const FRiverSample& Middle = Samples[Samples.size() / 2];
	OV_CHECK_NEAR(Middle.Level, 7.0 - 0.005 * Middle.X, 0.3);
	// O fundo no eixo fica BedDepth abaixo da água; a margem, além da beira, ainda abaixo dela.
	OV_CHECK_NEAR(Field.Sample(0.0, 0.0), 7.0 - Params.BedDepth, 0.2);
	OV_CHECK(Field.Sample(0.0, Middle.HalfWidth + 1.0) < 7.0);
	// Longe do rio, nada muda; e nada sobe.
	OV_CHECK(Field.Sample(0.0, 200.0) == Before.Sample(0.0, 200.0));
	for (size_t I = 0; I < Field.GetHeights().size(); I += 37)
	{
		OV_CHECK(Field.GetHeights()[I] <= Before.GetHeights()[I]);
	}
	// A distância à beira: −meia largura no eixo, zero na beira.
	OV_CHECK_NEAR(Banks.Sample(0.0, 0.0), -Middle.HalfWidth, 0.5);
	OV_CHECK_NEAR(Banks.Sample(0.0, 30.0), 30.0 - Middle.HalfWidth, 0.5);
	OV_CHECK(Banks.Sample(0.0, -400.0) > 1000.0);
}

OV_TEST(RiversWidenAtTheMouth)
{
	// Com o mar a 6 m, a parte de baixo do vale fica rente a ele: ali o rio alarga.
	FHeightfield Field = Valley();
	FRiverCarve Params;
	Params.SeaWater = 6.0;
	Params.WidthVariation = 0.0;
	const std::vector<FRiverPath> Paths = CarveRivers(Field, {Straight()}, Params);
	const std::vector<FRiverSample>& Samples = Paths[0].Samples;
	// A nascente é uma ponta solta: afina até nada e chega à largura cheia depois de Taper.
	OV_CHECK_NEAR(Samples.front().HalfWidth, 0.0, 1e-9);
	OV_CHECK_NEAR(Samples[static_cast<size_t>(60.0 / Params.Spacing)].HalfWidth, 10.0, 0.01);
	// A foz, no mar, não afina: alarga.
	OV_CHECK_NEAR(Samples.back().HalfWidth, 10.0 * Params.MouthWiden, 0.01);
	OV_CHECK(Samples.back().Level == 6.0);
}

OV_TEST(RiversJoinAtTheConfluence)
{
	// Um afluente de 6 m desce do norte (y = −300) e entra no rio principal (y = 0): ele termina dentro da água do
	// principal, um pouco abaixo dela, e o nível dele nunca fica abaixo do do principal.
	FHeightfield Field = Valley();
	FRiver Tributary;
	Tributary.Kind = "stream";
	Tributary.Width = 6.0;
	for (double Y = -300.0; Y <= 0.0; Y += 50.0)
	{
		Tributary.X.push_back(0.0);
		Tributary.Y.push_back(Y);
	}
	FRiverCarve Params;
	const std::vector<FRiverPath> Paths = CarveRivers(Field, {Tributary, Straight()}, Params);
	OV_CHECK(Paths.size() == 2);
	// O mais largo vem primeiro.
	OV_CHECK(Paths[0].Samples.front().HalfWidth > 0.0 || Paths[0].Samples.size() > 800);
	const FRiverPath& Main = Paths[0];
	const FRiverPath& Small = Paths[1];
	double MainLevel = 0.0, MainHalf = 0.0, Best = 1e30;
	for (const FRiverSample& S : Main.Samples)
	{
		if (std::abs(S.X) < Best)
		{
			Best = std::abs(S.X);
			MainLevel = S.Level;
			MainHalf = S.HalfWidth;
		}
	}
	const FRiverSample& End = Small.Samples.back();
	OV_CHECK_NEAR(End.Level, MainLevel - Params.JoinSink, 1e-6);
	OV_CHECK(std::abs(End.Y) < MainHalf);           // dentro da água do principal
	OV_CHECK(End.HalfWidth > 2.0);                   // sem afinar: não é ponta solta
	for (size_t I = 0; I + 1 < Small.Samples.size(); ++I)
	{
		OV_CHECK(Small.Samples[I].Level >= MainLevel - Params.JoinSink - 1e-9);
		OV_CHECK(Small.Samples[I + 1].Level <= Small.Samples[I].Level + 1e-9); // a rampa só desce
	}
	OV_CHECK_NEAR(Small.Samples.front().HalfWidth, 0.0, 1e-9); // a nascente afina
	OV_CHECK(Small.JoinEnd == 0 && Small.JoinStart == -1);
}

OV_TEST(RiverSurfaceCoversTheWaterAndFacesUp)
{
	// Uma superfície só, nos quadrados perto da água: virada para cima, na altura da água, e fora da área excluída.
	FHeightfield Field = Valley();
	FRiverFields Fields;
	CarveRivers(Field, {Straight()}, FRiverCarve(), &Fields);
	OV_CHECK(Fields.DirX.Sample(0.0, 0.0) > 0.99 && std::abs(Fields.DirY.Sample(0.0, 0.0)) < 0.01); // a correnteza para leste
	OV_CHECK_NEAR(Fields.HalfWidth.Sample(0.0, 0.0), 10.0, 2.5);
	const FTerrainMeshData Mesh = BuildRiverSurface(Fields, 4.0);
	OV_CHECK(!Mesh.Triangles.empty());
	for (const FTerrainVertex& Vertex : Mesh.Vertices)
	{
		OV_CHECK(std::abs(Vertex.Y) < 25.0);                                  // só perto do rio
		OV_CHECK_NEAR(Vertex.Z, Fields.Levels.Sample(Vertex.X, Vertex.Y), 1e-4); // na altura da água
	}
	for (size_t T = 0; T < Mesh.Triangles.size(); T += 3)
	{
		const FTerrainVertex& A = Mesh.Vertices[Mesh.Triangles[T]];
		const FTerrainVertex& B = Mesh.Vertices[Mesh.Triangles[T + 1]];
		const FTerrainVertex& C = Mesh.Vertices[Mesh.Triangles[T + 2]];
		OV_CHECK((C.X - A.X) * (B.Y - A.Y) - (C.Y - A.Y) * (B.X - A.X) > 0.0); // a frente na Unreal, para cima
	}
	const FRiverBounds Middle{-200.0, -500.0, 200.0, 500.0};
	const FTerrainMeshData Outside = BuildRiverSurface(Fields, 4.0, &Middle, -0.5);
	OV_CHECK(Outside.Triangles.size() < Mesh.Triangles.size());
	for (const FTerrainVertex& Vertex : Outside.Vertices)
	{
		OV_CHECK(std::abs(Vertex.X) >= 195.0);
		OV_CHECK_NEAR(Vertex.Z, Fields.Levels.Sample(Vertex.X, Vertex.Y) - 0.5, 1e-4);
	}
}

OV_TEST(RiversLetTheSeaUpTheEstuary)
{
	// Com o mar a 6 m, o trecho de baixo do rio fica no nível dele: ali, o canal passa a contar como mar na distância
	// à costa (positiva dentro do canal); rio acima, onde a água está mais alta, nada muda.
	FHeightfield Field = Valley();
	FRiverCarve Params;
	Params.SeaWater = 6.0;
	FRiverFields Fields;
	CarveRivers(Field, {Straight()}, Params, &Fields);
	const FHeightfield& Levels = Fields.Levels;
	FHeightfield Shore(Field.GetColumns(), Field.GetRows(), Field.GetSpacing(), Field.GetOriginX(), Field.GetOriginY(), -500.0f);
	MergeEstuaries(Shore, Fields, Params.SeaWater);
	OV_CHECK(Shore.Sample(900.0, 0.0) > 5.0);      // no meio do canal, perto da foz: mar
	OV_CHECK(Shore.Sample(900.0, 200.0) < -400.0); // longe do canal: terra, como antes
	OV_CHECK(Shore.Sample(-900.0, 0.0) < -400.0);  // rio acima: terra (o rio tem a água dele)
	OV_CHECK(Levels.Sample(-900.0, 0.0) > 6.5);
}

OV_TEST(RiversLeavingTheFieldKeepTheirOwnLevel)
{
	// Um vale de 10 m de fundo em x = 0, num relevo de 400 × 400 m (de −200 a 200) com as bordas a 40 m. Um córrego
	// desce o vale para o norte e sai do relevo; fora dele, encontra um rio largo que corre de leste a oeste, em y = −400.
	// Antes, o nível do rio de fora (medido na borda, 40 m) subia pelo córrego, e a água dele ficava 30 m acima do vale.
	FHeightfield Field(81, 81, 5.0, -200.0, -200.0);
	for (int Row = 0; Row < 81; ++Row)
	{
		for (int Column = 0; Column < 81; ++Column)
		{
			const double X = -200.0 + Column * 5.0;
			Field.Set(Column, Row, static_cast<float>(10.0 + std::min(30.0, std::abs(X) * 0.3)));
		}
	}
	std::vector<FRiver> Rivers(2);
	Rivers[0].Kind = "river";
	Rivers[0].Width = 25.0;
	Rivers[0].X = {-600.0, 600.0};
	Rivers[0].Y = {-400.0, -400.0};
	Rivers[1].Kind = "stream";
	Rivers[1].Width = 6.0;
	Rivers[1].X = {0.0, 0.0};
	Rivers[1].Y = {150.0, -400.0};
	FRiverCarve Carve;
	Carve.SeaWater = -100.0;
	const std::vector<FRiverPath> Paths = CarveRivers(Field, Rivers, Carve);
	OV_CHECK(Paths.size() == 2);
	OV_CHECK(Paths[1].JoinEnd == -1);  // o encontro fora do relevo não vale
	for (const FRiverSample& S : Paths[1].Samples)
	{
		if (Field.Contains(S.X, S.Y))
		{
			OV_CHECK(S.Level < 11.0);  // a água no fundo do vale (10 m), e não na borda (40 m)
		}
	}
}
