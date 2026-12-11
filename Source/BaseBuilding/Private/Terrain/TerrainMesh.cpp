#include "Terrain/TerrainMesh.h"

#include <algorithm>
#include <cmath>

namespace Terrain
{
	std::vector<FTerrainChunk> SplitIntoChunks(const FHeightfield& Field, int ChunkPoints)
	{
		std::vector<FTerrainChunk> Chunks;
		if (Field.IsEmpty() || ChunkPoints < 2)
		{
			return Chunks;
		}
		const int Step = ChunkPoints - 1;
		for (int Row = 0; Row < Field.GetRows() - 1; Row += Step)
		{
			for (int Column = 0; Column < Field.GetColumns() - 1; Column += Step)
			{
				FTerrainChunk Chunk;
				Chunk.FirstColumn = Column;
				Chunk.FirstRow = Row;
				Chunk.Columns = std::min(ChunkPoints, Field.GetColumns() - Column);
				Chunk.Rows = std::min(ChunkPoints, Field.GetRows() - Row);
				Chunks.push_back(Chunk);
			}
		}
		return Chunks;
	}

	FTerrainMeshData BuildChunkMesh(const FHeightfield& Field, const FTerrainChunk& Chunk, double SkirtDepth)
	{
		// Um buraco vazio: nenhum quadrado cai dentro dele.
		return BuildChunkMesh(Field, Chunk, SkirtDepth, 1.0, 1.0, -1.0, -1.0);
	}

	FTerrainMeshData BuildChunkMesh(const FHeightfield& Field, const FTerrainChunk& Chunk, double SkirtDepth,
		double HoleMinX, double HoleMinY, double HoleMaxX, double HoleMaxY)
	{
		FTerrainMeshData Mesh;
		const int Columns = Chunk.Columns;
		const int Rows = Chunk.Rows;
		Mesh.Vertices.reserve(static_cast<size_t>(Columns) * Rows);

		auto MakeVertex = [&Field](int Column, int Row)
		{
			FTerrainVertex Vertex;
			Vertex.X = Field.GetOriginX() + Column * Field.GetSpacing();
			Vertex.Y = Field.GetOriginY() + Row * Field.GetSpacing();
			Vertex.Z = Field.At(Column, Row);
			const FTerrainNormal Normal = Field.Normal(Vertex.X, Vertex.Y);
			Vertex.NormalX = Normal.X;
			Vertex.NormalY = Normal.Y;
			Vertex.NormalZ = Normal.Z;
			Vertex.U = Vertex.X;
			Vertex.V = Vertex.Y;
			return Vertex;
		};

		for (int Row = 0; Row < Rows; ++Row)
		{
			for (int Column = 0; Column < Columns; ++Column)
			{
				Mesh.Vertices.push_back(MakeVertex(Chunk.FirstColumn + Column, Chunk.FirstRow + Row));
			}
		}
		auto Index = [Columns](int Column, int Row) { return Row * Columns + Column; };
		// Dois triângulos por quadrado, na ordem da Unreal (veja FTerrainMeshData::Triangles).
		for (int Row = 0; Row + 1 < Rows; ++Row)
		{
			for (int Column = 0; Column + 1 < Columns; ++Column)
			{
				// O quadrado inteiro dentro do buraco não é desenhado.
				const double CellMinX = Field.GetOriginX() + (Chunk.FirstColumn + Column) * Field.GetSpacing();
				const double CellMinY = Field.GetOriginY() + (Chunk.FirstRow + Row) * Field.GetSpacing();
				const double CellMaxX = CellMinX + Field.GetSpacing();
				const double CellMaxY = CellMinY + Field.GetSpacing();
				if (CellMinX >= HoleMinX && CellMaxX <= HoleMaxX && CellMinY >= HoleMinY && CellMaxY <= HoleMaxY)
				{
					continue;
				}
				const int32_t A = Index(Column, Row);
				const int32_t B = Index(Column + 1, Row);
				const int32_t C = Index(Column, Row + 1);
				const int32_t D = Index(Column + 1, Row + 1);
				Mesh.Triangles.insert(Mesh.Triangles.end(), {A, C, B, B, C, D});
			}
		}

		if (SkirtDepth <= 0.0)
		{
			return Mesh;
		}
		// Saias: para cada lado do bloco que é borda da grade, uma faixa vertical que desce SkirtDepth metros, virada
		// para fora. Os vértices de baixo repetem os de cima, com a normal da superfície, para a luz não mudar na dobra.
		const bool bNorth = Chunk.FirstRow == 0;
		const bool bSouth = Chunk.FirstRow + Rows == Field.GetRows();
		const bool bWest = Chunk.FirstColumn == 0;
		const bool bEast = Chunk.FirstColumn + Columns == Field.GetColumns();
		auto AddSkirt = [&](const std::vector<int32_t>& Edge)
		{
			// Edge vem na ordem que deixa o triângulo de frente para fora da grade, pela mesma regra do topo.
			for (size_t Point = 0; Point + 1 < Edge.size(); ++Point)
			{
				const int32_t Top0 = Edge[Point];
				const int32_t Top1 = Edge[Point + 1];
				FTerrainVertex Bottom0 = Mesh.Vertices[Top0];
				FTerrainVertex Bottom1 = Mesh.Vertices[Top1];
				Bottom0.Z -= SkirtDepth;
				Bottom1.Z -= SkirtDepth;
				const int32_t Low0 = static_cast<int32_t>(Mesh.Vertices.size());
				Mesh.Vertices.push_back(Bottom0);
				Mesh.Vertices.push_back(Bottom1);
				const int32_t Low1 = Low0 + 1;
				Mesh.Triangles.insert(Mesh.Triangles.end(), {Top0, Top1, Low0, Top1, Low1, Low0});
			}
		};
		std::vector<int32_t> Edge;
		if (bNorth)
		{
			// Norte (Y mínimo), de oeste para leste.
			Edge.clear();
			for (int Column = 0; Column < Columns; ++Column) { Edge.push_back(Index(Column, 0)); }
			AddSkirt(Edge);
		}
		if (bSouth)
		{
			// Sul (Y máximo), de leste para oeste.
			Edge.clear();
			for (int Column = Columns - 1; Column >= 0; --Column) { Edge.push_back(Index(Column, Rows - 1)); }
			AddSkirt(Edge);
		}
		if (bWest)
		{
			// Oeste (X mínimo), de sul para norte.
			Edge.clear();
			for (int Row = Rows - 1; Row >= 0; --Row) { Edge.push_back(Index(0, Row)); }
			AddSkirt(Edge);
		}
		if (bEast)
		{
			// Leste (X máximo), de norte para sul.
			Edge.clear();
			for (int Row = 0; Row < Rows; ++Row) { Edge.push_back(Index(Columns - 1, Row)); }
			AddSkirt(Edge);
		}
		return Mesh;
	}

	FTerrainMeshData BuildSeaMesh(double Height, double InnerHalfSize, double InnerStep, const std::vector<double>& OuterEdges)
	{
		// As mesmas linhas em X e em Y: as de fora, as de dentro a cada InnerStep, e as de fora do outro lado.
		std::vector<double> Lines;
		for (auto It = OuterEdges.rbegin(); It != OuterEdges.rend(); ++It)
		{
			if (*It > InnerHalfSize)
			{
				Lines.push_back(-*It);
			}
		}
		const int Steps = std::max(1, static_cast<int>(std::ceil(2.0 * InnerHalfSize / InnerStep)));
		for (int Step = 0; Step <= Steps; ++Step)
		{
			Lines.push_back(-InnerHalfSize + 2.0 * InnerHalfSize * Step / Steps);
		}
		for (const double Edge : OuterEdges)
		{
			if (Edge > InnerHalfSize)
			{
				Lines.push_back(Edge);
			}
		}

		FTerrainMeshData Mesh;
		const int Count = static_cast<int>(Lines.size());
		Mesh.Vertices.reserve(static_cast<size_t>(Count) * Count);
		for (const double Y : Lines)
		{
			for (const double X : Lines)
			{
				FTerrainVertex Vertex;
				Vertex.X = X;
				Vertex.Y = Y;
				Vertex.Z = Height;
				Vertex.U = X;
				Vertex.V = Y;
				Mesh.Vertices.push_back(Vertex);
			}
		}
		// Dois triângulos por quadrado, na ordem da Unreal, como os do terreno.
		for (int Row = 0; Row + 1 < Count; ++Row)
		{
			for (int Column = 0; Column + 1 < Count; ++Column)
			{
				const int32_t A = Row * Count + Column;
				const int32_t B = A + 1;
				const int32_t C = A + Count;
				const int32_t D = C + 1;
				Mesh.Triangles.insert(Mesh.Triangles.end(), {A, C, B, B, C, D});
			}
		}
		return Mesh;
	}
}
