#pragma once

#include <string>
#include <vector>

#include "Terrain/BaseBuildingApi.h"

// O relevo da base: uma grade de alturas com espaçamento fixo, nos eixos do mundo do jogo (X para leste, Y para sul,
// em metros a partir da plataforma) e com a altura como o Z do mundo, também em metros a partir da plataforma. É C++
// puro: a Unreal só desenha a malha que sai daqui, e a lógica é testada fora do motor.
namespace Terrain
{
	struct FTerrainNormal
	{
		double X = 0.0;
		double Y = 0.0;
		double Z = 1.0;
	};

	class BASEBUILDING_API FHeightfield
	{
	public:
		FHeightfield() = default;

		/** Uma grade de Columns × Rows pontos, o primeiro em (OriginX, OriginY), a cada Spacing metros, toda na altura Height. */
		FHeightfield(int Columns, int Rows, double Spacing, double OriginX, double OriginY, float Height = 0.0f);

		int GetColumns() const { return Columns; }
		int GetRows() const { return Rows; }
		double GetSpacing() const { return Spacing; }
		double GetOriginX() const { return OriginX; }
		double GetOriginY() const { return OriginY; }
		double GetWidth() const { return (Columns - 1) * Spacing; }  // m, ao longo de X
		double GetDepth() const { return (Rows - 1) * Spacing; }     // m, ao longo de Y
		bool IsEmpty() const { return Heights.empty(); }

		/** A altura no ponto da grade (coluna ao longo de X, linha ao longo de Y). */
		float At(int Column, int Row) const { return Heights[static_cast<size_t>(Row) * Columns + Column]; }
		void Set(int Column, int Row, float Height) { Heights[static_cast<size_t>(Row) * Columns + Column] = Height; }
		const std::vector<float>& GetHeights() const { return Heights; }

		/** Se (X, Y), em metros, cai dentro da grade. */
		bool Contains(double X, double Y) const;

		/** A altura em (X, Y), interpolada entre os quatro pontos em volta. Fora da grade, vale a borda mais próxima. */
		double Sample(double X, double Y) const;

		/** A normal da superfície em (X, Y), unitária e com Z para cima, pelas diferenças entre os vizinhos. */
		FTerrainNormal Normal(double X, double Y) const;

		float MinHeight() const;
		float MaxHeight() const;

	private:
		int Columns = 0;
		int Rows = 0;
		double Spacing = 1.0;
		double OriginX = 0.0;
		double OriginY = 0.0;
		std::vector<float> Heights;
	};

	/**
	 * Grava a grade num arquivo .ovhf: "OVHF", a versão, colunas, linhas, espaçamento e origem, e as alturas em float,
	 * linha a linha, tudo em little-endian. Falso, com o motivo em Error, se não der para gravar.
	 */
	BASEBUILDING_API bool SaveHeightfield(const FHeightfield& Field, const std::string& Path, std::string* Error = nullptr);

	/** Lê um .ovhf gravado por SaveHeightfield. Falso, com o motivo em Error, se o arquivo não existir ou não for um .ovhf. */
	BASEBUILDING_API bool LoadHeightfield(const std::string& Path, FHeightfield& OutField, std::string* Error = nullptr);
}
