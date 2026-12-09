#include <algorithm>
#include <cmath>
#include <set>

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

OV_TEST(SinkBorderEndsTheSurroundingsUnderTheSea)
{
	FHeightfield Field(81, 81, 100.0, -4000.0, -4000.0, 5.0f);
	SinkBorder(Field, 1500.0, -60.0);
	OV_CHECK(Field.Sample(0.0, 0.0) == 5.0);           // o meio não muda
	OV_CHECK(Field.Sample(-4000.0, 0.0) == -60.0);     // a borda vai ao fundo
	const double Middle = Field.Sample(-3250.0, 0.0);   // no meio da faixa, entre os dois
	OV_CHECK(Middle < 0.0 && Middle > -55.0);
}
