#pragma once

#include <cstdint>
#include <vector>

#include "Terrain/BaseBuildingApi.h"
#include "Terrain/Heightfield.h"

// A malha do terreno, um bloco de cada vez. Cada bloco cobre um pedaço da grade de alturas; os vizinhos compartilham a
// linha de pontos da emenda, então não há frestas entre eles. Na borda externa da grade, uma "saia" desce na vertical e
// esconde qualquer fresta com o terreno do Cesium em volta, que de longe é desenhado com menos detalhe.
namespace Terrain
{
	struct FTerrainVertex
	{
		double X = 0.0; // m, eixos do mundo (X para leste, Y para sul, Z para cima)
		double Y = 0.0;
		double Z = 0.0;
		double NormalX = 0.0;
		double NormalY = 0.0;
		double NormalZ = 1.0;
		double U = 0.0; // coordenada de textura: a posição em X e Y, em metros
		double V = 0.0;
	};

	struct FTerrainMeshData
	{
		std::vector<FTerrainVertex> Vertices;
		/**
		 * Três índices por triângulo, com a frente para cima no topo e para fora nas saias, na convenção da Unreal: o
		 * mundo dela é de mão esquerda (X para leste, Y para sul, Z para cima), e a frente fica do lado para onde aponta
		 * (v2 − v0) × (v1 − v0). Na primeira versão, com a regra da mão direita, o terreno inteiro ficou de costas e
		 * invisível.
		 */
		std::vector<int32_t> Triangles;
	};

	/** Um bloco: os pontos da grade de [FirstColumn, FirstColumn + Columns) × [FirstRow, FirstRow + Rows). */
	struct FTerrainChunk
	{
		int FirstColumn = 0;
		int FirstRow = 0;
		int Columns = 0;
		int Rows = 0;
	};

	/**
	 * Divide a grade em blocos de até ChunkPoints × ChunkPoints pontos. Blocos vizinhos repetem a linha da emenda, então
	 * ChunkPoints − 1 intervalos de grade por bloco.
	 */
	BASEBUILDING_API std::vector<FTerrainChunk> SplitIntoChunks(const FHeightfield& Field, int ChunkPoints);

	/** A malha de um bloco, com saias de SkirtDepth metros onde o bloco encosta na borda externa da grade. */
	BASEBUILDING_API FTerrainMeshData BuildChunkMesh(const FHeightfield& Field, const FTerrainChunk& Chunk, double SkirtDepth);

	/**
	 * A mesma malha, sem os quadrados da grade que caem inteiros dentro de Hole (m, eixos do mundo): a faixa do horizonte
	 * não desenha nada sob o mapa. Os vértices sem triângulo ficam, sem custo de desenho.
	 */
	BASEBUILDING_API FTerrainMeshData BuildChunkMesh(const FHeightfield& Field, const FTerrainChunk& Chunk, double SkirtDepth,
		double HoleMinX, double HoleMinY, double HoleMaxX, double HoleMaxY);
}
