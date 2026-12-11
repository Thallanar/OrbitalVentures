#include <algorithm>
#include <cmath>
#include <numeric>
#include <set>
#include <vector>

#include "TestHarness.h"

#include "Terrain/Heightfield.h"
#include "Terrain/TerrainMesh.h"
#include "Terrain/TerrainShaping.h"

using namespace Terrain;

namespace
{
	/** Um relevo de "dentes": alterna 0 e 4 m a cada ponto, como as facetas que o filtro precisa apagar. */
	FHeightfield MakeJagged()
	{
		FHeightfield Field(41, 41, 5.0, -100.0, -100.0);
		for (int Row = 0; Row < Field.GetRows(); ++Row)
		{
			for (int Column = 0; Column < Field.GetColumns(); ++Column)
			{
				Field.Set(Column, Row, ((Column + Row) % 2) ? 4.0f : 0.0f);
			}
		}
		return Field;
	}

	struct FVec
	{
		double X, Y, Z;
	};

	/** O lado da frente de um triângulo na Unreal, de mão esquerda: (v2 − v0) × (v1 − v0). */
	FVec FaceNormal(const FTerrainMeshData& Mesh, size_t Triangle)
	{
		const FTerrainVertex& A = Mesh.Vertices[Mesh.Triangles[3 * Triangle]];
		const FTerrainVertex& B = Mesh.Vertices[Mesh.Triangles[3 * Triangle + 1]];
		const FTerrainVertex& C = Mesh.Vertices[Mesh.Triangles[3 * Triangle + 2]];
		const FVec U{C.X - A.X, C.Y - A.Y, C.Z - A.Z};
		const FVec V{B.X - A.X, B.Y - A.Y, B.Z - A.Z};
		return {U.Y * V.Z - U.Z * V.Y, U.Z * V.X - U.X * V.Z, U.X * V.Y - U.Y * V.X};
	}
}

OV_TEST(SmoothingEvensOutTheFacetsButKeepsTheBorder)
{
	FHeightfield Field = MakeJagged();
	const FHeightfield Original = Field;
	SmoothHeightfield(Field, 15.0, 40.0);
	// No meio, os dentes de 4 m viram quase a média, 2 m.
	OV_CHECK(std::abs(Field.Sample(0.0, 0.0) - 2.0) < 0.3);
	OV_CHECK(std::abs(Field.At(20, 20) - Field.At(21, 20)) < 0.5);
	// Na borda, nada muda: é ali que o terreno encosta no Cesium.
	for (int Index = 0; Index < Field.GetColumns(); ++Index)
	{
		OV_CHECK(Field.At(Index, 0) == Original.At(Index, 0));
		OV_CHECK(Field.At(0, Index) == Original.At(0, Index));
		OV_CHECK(Field.At(Index, Field.GetRows() - 1) == Original.At(Index, Field.GetRows() - 1));
		OV_CHECK(Field.At(Field.GetColumns() - 1, Index) == Original.At(Field.GetColumns() - 1, Index));
	}
}

OV_TEST(MicroReliefIsBoundedRepeatableAndSparesTheBorder)
{
	FHeightfield A(81, 81, 5.0, -200.0, -200.0, 10.0f);
	FHeightfield B = A;
	AddMicroRelief(A, 0.8, 40.0, 7u, 50.0);
	AddMicroRelief(B, 0.8, 40.0, 7u, 50.0);
	OV_CHECK(A.GetHeights() == B.GetHeights()); // o mesmo Seed dá o mesmo chão
	OV_CHECK(A.MaxHeight() <= 10.8f + 1e-4f && A.MinHeight() >= 9.2f - 1e-4f);
	OV_CHECK(A.MaxHeight() - A.MinHeight() > 0.3f); // e há relevo de fato
	OV_CHECK(A.At(0, 40) == 10.0f && A.At(80, 40) == 10.0f && A.At(40, 0) == 10.0f && A.At(40, 80) == 10.0f);

	// Abaixo da altura mínima (o mar), nada muda.
	FHeightfield Sea(81, 81, 5.0, -200.0, -200.0, -41.0f);
	AddMicroRelief(Sea, 0.8, 40.0, 7u, 50.0, -40.0);
	OV_CHECK(Sea.MinHeight() == -41.0f && Sea.MaxHeight() == -41.0f);

	FHeightfield Other(81, 81, 5.0, -200.0, -200.0, 10.0f);
	AddMicroRelief(Other, 0.8, 40.0, 8u, 50.0);
	OV_CHECK(Other.GetHeights() != A.GetHeights());
}

OV_TEST(FlattenMakesALevelPadWithARamp)
{
	FHeightfield Field(81, 81, 5.0, -200.0, -200.0, 5.0f);
	FlattenRect(Field, {-40.0, -35.0, 50.0, 35.0}, 0.0, 30.0);
	OV_CHECK(Field.Sample(0.0, 0.0) == 0.0);
	OV_CHECK(Field.Sample(-40.0, 35.0) == 0.0);
	// Na rampa, entre o pátio e o relevo; longe, o relevo de antes.
	const double Ramp = Field.Sample(65.0, 0.0);
	OV_CHECK(Ramp > 0.5 && Ramp < 4.5);
	OV_CHECK(Field.Sample(150.0, 150.0) == 5.0);
}

OV_TEST(ChunksCoverTheGridAndShareTheirSeams)
{
	const FHeightfield Field(101, 101, 5.0, -250.0, -250.0);
	const std::vector<FTerrainChunk> Chunks = SplitIntoChunks(Field, 51);
	OV_CHECK(Chunks.size() == 4);
	// Cada intervalo da grade fica em exatamente um bloco; as emendas repetem a linha de pontos.
	std::set<std::pair<int, int>> Cells;
	for (const FTerrainChunk& Chunk : Chunks)
	{
		for (int Row = 0; Row + 1 < Chunk.Rows; ++Row)
		{
			for (int Column = 0; Column + 1 < Chunk.Columns; ++Column)
			{
				OV_CHECK(Cells.insert({Chunk.FirstColumn + Column, Chunk.FirstRow + Row}).second);
			}
		}
	}
	OV_CHECK(Cells.size() == 100u * 100u);
	OV_CHECK(Chunks[1].FirstColumn == 50 && Chunks[1].Columns == 51);

	// Uma grade que não divide certo: o último bloco fica menor.
	const FHeightfield Odd(61, 31, 5.0, 0.0, 0.0);
	const std::vector<FTerrainChunk> OddChunks = SplitIntoChunks(Odd, 51);
	OV_CHECK(OddChunks.size() == 2 && OddChunks[1].Columns == 11 && OddChunks[1].Rows == 31);
}

OV_TEST(ChunkMeshFollowsTheReliefAndFacesOutward)
{
	FHeightfield Field(21, 21, 5.0, -50.0, -50.0);
	for (int Row = 0; Row < 21; ++Row)
	{
		for (int Column = 0; Column < 21; ++Column)
		{
			Field.Set(Column, Row, static_cast<float>(0.1 * Column + 0.05 * Row));
		}
	}
	// O bloco do canto noroeste, que encosta no norte e no oeste da grade.
	const FTerrainChunk Corner{0, 0, 11, 11};
	const FTerrainMeshData Mesh = BuildChunkMesh(Field, Corner, 20.0);
	const size_t TopVertices = 11 * 11;
	const size_t TopTriangles = 10 * 10 * 2;
	OV_CHECK(Mesh.Vertices.size() == TopVertices + 2 * 10 * 2); // duas saias, cada uma com 2 vértices por intervalo
	OV_CHECK(Mesh.Triangles.size() == 3 * (TopTriangles + 2 * 10 * 2));

	// Os vértices de cima são os pontos da grade.
	OV_CHECK(Mesh.Vertices[0].X == -50.0 && Mesh.Vertices[0].Y == -50.0 && Mesh.Vertices[0].Z == Field.At(0, 0));
	OV_CHECK(Mesh.Vertices[12].X == -45.0 && Mesh.Vertices[12].Y == -45.0 && std::abs(Mesh.Vertices[12].Z - Field.At(1, 1)) < 1e-6);
	OV_CHECK(Mesh.Vertices[12].U == -45.0 && Mesh.Vertices[12].V == -45.0);

	// O topo vira para cima; as saias, para fora: o norte é −Y, e o oeste, −X.
	for (size_t Triangle = 0; Triangle < TopTriangles; ++Triangle)
	{
		OV_CHECK(FaceNormal(Mesh, Triangle).Z > 0.0);
	}
	for (size_t Triangle = TopTriangles; Triangle < Mesh.Triangles.size() / 3; ++Triangle)
	{
		const FVec Normal = FaceNormal(Mesh, Triangle);
		const bool bNorthSkirt = Triangle < TopTriangles + 20;
		OV_CHECK(bNorthSkirt ? (Normal.Y < 0.0 && std::abs(Normal.X) < 1e-9) : (Normal.X < 0.0 && std::abs(Normal.Y) < 1e-9));
	}

	// Um bloco do meio da grade não tem saia.
	const FTerrainMeshData Inner = BuildChunkMesh(FHeightfield(31, 31, 5.0, 0.0, 0.0), {10, 10, 11, 11}, 20.0);
	OV_CHECK(Inner.Vertices.size() == TopVertices && Inner.Triangles.size() == 3 * TopTriangles);
}

OV_TEST(UncurveFlattensTheSea)
{
	// Um mar "curvo", como o mundo plano do jogo o vê: −41 m na plataforma, descendo com d² / 2R.
	constexpr double EarthRadius = 6371000.0;
	FHeightfield Field(41, 41, 500.0, -10000.0, -10000.0);
	for (int Row = 0; Row < 41; ++Row)
	{
		for (int Column = 0; Column < 41; ++Column)
		{
			const double X = -10000.0 + Column * 500.0;
			const double Y = -10000.0 + Row * 500.0;
			Field.Set(Column, Row, static_cast<float>(-41.0 - (X * X + Y * Y) / (2.0 * EarthRadius)));
		}
	}
	OV_CHECK(Field.At(0, 0) < -56.0f); // a 14 km, quase 16 m mais baixo
	Uncurve(Field, EarthRadius);
	OV_CHECK_NEAR(Field.MinHeight(), -41.0, 1e-3);
	OV_CHECK_NEAR(Field.MaxHeight(), -41.0, 1e-3);
}

OV_TEST(SeaMeshIsFineNearTheMapAndReachesTheHorizon)
{
	// Quadrados de 200 m até 12 km, e depois linhas a 30, 60 e 150 km: o mar vai até 150 km, virado para cima, e nenhum
	// triângulo perto do mapa tem vértices longe dele.
	const FTerrainMeshData Mesh = BuildSeaMesh(-41.0, 12000.0, 200.0, {30000.0, 60000.0, 150000.0});
	const size_t Lines = 121 + 6;
	OV_CHECK(Mesh.Vertices.size() == Lines * Lines);
	OV_CHECK(Mesh.Triangles.size() == 3 * 2 * (Lines - 1) * (Lines - 1));
	double MinX = 1e30, MaxX = -1e30;
	for (const FTerrainVertex& Vertex : Mesh.Vertices)
	{
		MinX = std::min(MinX, Vertex.X);
		MaxX = std::max(MaxX, Vertex.X);
		OV_CHECK(Vertex.Z == -41.0);
	}
	OV_CHECK(MinX == -150000.0 && MaxX == 150000.0);
	for (size_t Triangle = 0; Triangle < Mesh.Triangles.size() / 3; ++Triangle)
	{
		OV_CHECK(FaceNormal(Mesh, Triangle).Z > 0.0);
		const FTerrainVertex& V0 = Mesh.Vertices[Mesh.Triangles[3 * Triangle]];
		if (std::abs(V0.X) < 10000.0 && std::abs(V0.Y) < 10000.0)
		{
			for (int Corner = 1; Corner < 3; ++Corner)
			{
				const FTerrainVertex& Vi = Mesh.Vertices[Mesh.Triangles[3 * Triangle + Corner]];
				OV_CHECK(std::abs(Vi.X - V0.X) <= 200.0 + 1e-6 && std::abs(Vi.Y - V0.Y) <= 200.0 + 1e-6);
			}
		}
	}
}

OV_TEST(ChunkMeshSkipsTheHole)
{
	const FHeightfield Field(21, 21, 10.0, -100.0, -100.0);
	const FTerrainChunk All{0, 0, 21, 21};
	const FTerrainMeshData Full = BuildChunkMesh(Field, All, 0.0);
	// Um buraco de 100 × 100 m no meio: 10 × 10 quadrados a menos, 2 triângulos cada.
	const FTerrainMeshData Holed = BuildChunkMesh(Field, All, 0.0, -50.0, -50.0, 50.0, 50.0);
	OV_CHECK(Full.Triangles.size() == 3u * 20 * 20 * 2);
	OV_CHECK(Holed.Triangles.size() == Full.Triangles.size() - 3u * 10 * 10 * 2);
	OV_CHECK(Holed.Vertices.size() == Full.Vertices.size());
}

OV_TEST(SinkSeaLowersOnlyTheWater)
{
	// Um mar que "desce" com a distância, como no mundo plano do jogo, e uma praia acima dele.
	FHeightfield Field(11, 1 + 1, 100.0, 0.0, 0.0);
	for (int Column = 0; Column < 11; ++Column)
	{
		const float Height = Column < 3 ? 2.0f - Column : -40.8f - 0.08f * Column;
		Field.Set(Column, 0, Height);
		Field.Set(Column, 1, Height);
	}
	SinkSea(Field, -40.6, -42.0);
	OV_CHECK(Field.At(0, 0) == 2.0f && Field.At(2, 0) == 0.0f); // a praia fica
	for (int Column = 3; Column < 11; ++Column)
	{
		OV_CHECK(Field.At(Column, 0) == -42.0f); // o mar inteiro vai para o fundo, perto e longe
	}
}

namespace
{
	/** Uma costa em degraus de 30 m, como a máscara de mar do relevo mundial: terra a 3 m em x < degrau, mar plano a 0,4 m. */
	FHeightfield StairCoast()
	{
		FHeightfield Field(201, 201, 5.0, -500.0, -500.0);
		for (int Row = 0; Row < 201; ++Row)
		{
			const double Y = -500.0 + Row * 5.0;
			const double Edge = 30.0 * std::floor(Y / 30.0) * 0.5; // a costa anda 15 m a cada 30 m: uma escada diagonal
			for (int Column = 0; Column < 201; ++Column)
			{
				const double X = -500.0 + Column * 5.0;
				Field.Set(Column, Row, X < Edge ? 3.0f : 0.4f);
			}
		}
		return Field;
	}

	/** Onde a costa cruza a linha Y (o primeiro ponto, de oeste para leste, em que o chão desce abaixo de Level). */
	double CoastAt(const FHeightfield& Field, double Y, double Level)
	{
		for (double X = -450.0; X < 450.0; X += 0.25)
		{
			if (Field.Sample(X, Y) < Level)
			{
				return X;
			}
		}
		return 1e9;
	}
}

OV_TEST(ShapeCoastRoundsTheStairs)
{
	// A costa em escada vira uma linha suave: o desvio dela em relação à reta média cai bem abaixo da metade do degrau.
	FHeightfield Field = StairCoast();
	FCoastShape Shape;
	Shape.Threshold = 1.0;
	Shape.WaterLevel = 0.0;
	Shape.FloorHeight = -2.0;
	ShapeCoast(Field, Shape);
	// A costa (onde o chão sai da água) acompanha a diagonal da escada, com um deslocamento constante (a margem), e o
	// desvio em volta dele fica bem abaixo da metade do degrau.
	std::vector<double> Offsets;
	for (double Y = -200.0; Y <= 200.0; Y += 2.5)
	{
		Offsets.push_back(CoastAt(Field, Y, 0.0) - 0.5 * Y);
	}
	double Mean = 0.0;
	for (const double Offset : Offsets)
	{
		Mean += Offset / Offsets.size();
	}
	double Worst = 0.0;
	for (const double Offset : Offsets)
	{
		Worst = std::max(Worst, std::abs(Offset - Mean));
	}
	OV_CHECK(Worst < 4.0);

	// Perto da água, a praia é a rampa limpa: 5 m terra adentro da costa, a altura é a mesma em toda a costa, sem os
	// dentes do degrau antigo.
	std::vector<double> Heights;
	for (double Y = -200.0; Y <= 200.0; Y += 2.5)
	{
		Heights.push_back(Field.Sample(CoastAt(Field, Y, 0.0) - 5.0, Y));
	}
	const double HeightMean = std::accumulate(Heights.begin(), Heights.end(), 0.0) / Heights.size();
	OV_CHECK(HeightMean > 0.1 && HeightMean < 0.3);
	for (const double Height : Heights)
	{
		OV_CHECK_NEAR(Height, HeightMean, 0.04);
	}
}

OV_TEST(ShapeCoastMakesABeachAndASeaFloor)
{
	// Uma costa reta em x = 0: a terra a 3 m vira uma rampa de 1:25 junto da água e volta aos 3 m depois da faixa; o mar
	// plano a 0,4 m (acima da água do jogo) desce abaixo dela e chega ao fundo.
	FHeightfield Field(201, 3, 5.0, -500.0, 0.0);
	for (int Column = 0; Column < 201; ++Column)
	{
		const float Height = Column < 100 ? 3.0f : 0.4f;
		for (int Row = 0; Row < 3; ++Row)
		{
			Field.Set(Column, Row, Height);
		}
	}
	FCoastShape Shape;
	Shape.Threshold = 1.0;
	Shape.WaterLevel = 0.0;
	Shape.FloorHeight = -2.0;
	ShapeCoast(Field, Shape);
	OV_CHECK_NEAR(Field.Sample(-100.0, 5.0), 3.0, 1e-4);        // longe da costa (além do dobro da faixa), o relevo de antes
	OV_CHECK(Field.Sample(-5.0, 5.0) > 0.0 && Field.Sample(-5.0, 5.0) < 0.5); // a praia, rente à água
	OV_CHECK(Field.Sample(10.0, 5.0) < 0.0);                     // logo depois da costa, já é água
	OV_CHECK_NEAR(Field.Sample(100.0, 5.0), -2.0, 1e-4);        // o fundo
}

OV_TEST(ShapeCoastLeavesAMarginUnderTheWaterAndReturnsTheDistance)
{
	// Na costa nova (a distância zero), o chão fica abaixo da água, e só sai dela uns metros terra adentro (a margem).
	// A distância devolvida é positiva no mar e mede metros.
	FHeightfield Field(201, 3, 5.0, -500.0, 0.0);
	for (int Column = 0; Column < 201; ++Column)
	{
		for (int Row = 0; Row < 3; ++Row)
		{
			Field.Set(Column, Row, Column < 100 ? 3.0f : 0.4f);
		}
	}
	FCoastShape Shape;
	Shape.Threshold = 1.0;
	Shape.WaterLevel = 0.0;
	Shape.FloorHeight = -2.0;
	FHeightfield Distance;
	ShapeCoast(Field, Shape, &Distance);
	// A costa da máscara fica entre os pontos de x = −5 e x = 0, a 2,5 m de cada.
	OV_CHECK_NEAR(Distance.Sample(-2.5, 5.0), 0.0, 0.3);
	OV_CHECK_NEAR(Distance.Sample(47.5, 5.0), 50.0, 0.5);
	// Na costa recortada, o chão está abaixo da água (o mar o cobre); uns metros terra adentro, já está acima.
	OV_CHECK(Field.Sample(-2.5, 5.0) < -0.02);
	OV_CHECK(Field.Sample(-7.5, 5.0) > 0.0);
}

OV_TEST(SinkBorderEndsTheSurroundingsUnderTheSea)
{
	FHeightfield Field(81, 81, 100.0, -4000.0, -4000.0, 5.0f);
	SinkBorder(Field, 1500.0, -60.0);
	OV_CHECK(Field.Sample(0.0, 0.0) == 5.0);           // o meio não muda
	OV_CHECK(Field.Sample(-4000.0, 0.0) == -60.0);     // a borda vai ao fundo
	const double Middle = Field.Sample(-3250.0, 0.0);   // no meio da faixa, entre os dois
	OV_CHECK(Middle < 0.0 && Middle > -55.0);
}
