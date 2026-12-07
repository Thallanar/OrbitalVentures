#include "Terrain/Heightfield.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <fstream>

namespace Terrain
{
	namespace
	{
		constexpr char HeightfieldMagic[4] = {'O', 'V', 'H', 'F'};
		constexpr uint32_t HeightfieldVersion = 1;

		void SetError(std::string* Error, const std::string& Message)
		{
			if (Error)
			{
				*Error = Message;
			}
		}

		// O formato é little-endian; as máquinas do projeto (x86-64) também, então os bytes vão como estão.
		template <typename T>
		void WriteValue(std::ofstream& File, const T& Value)
		{
			File.write(reinterpret_cast<const char*>(&Value), sizeof(T));
		}

		template <typename T>
		bool ReadValue(std::ifstream& File, T& Value)
		{
			return static_cast<bool>(File.read(reinterpret_cast<char*>(&Value), sizeof(T)));
		}
	}

	FHeightfield::FHeightfield(int InColumns, int InRows, double InSpacing, double InOriginX, double InOriginY, float Height)
		: Columns(std::max(2, InColumns))
		, Rows(std::max(2, InRows))
		, Spacing(InSpacing > 0.0 ? InSpacing : 1.0)
		, OriginX(InOriginX)
		, OriginY(InOriginY)
		, Heights(static_cast<size_t>(Columns) * Rows, Height)
	{
	}

	bool FHeightfield::Contains(double X, double Y) const
	{
		return !IsEmpty() && X >= OriginX && Y >= OriginY && X <= OriginX + GetWidth() && Y <= OriginY + GetDepth();
	}

	double FHeightfield::Sample(double X, double Y) const
	{
		if (IsEmpty())
		{
			return 0.0;
		}
		const double U = std::clamp((X - OriginX) / Spacing, 0.0, static_cast<double>(Columns - 1));
		const double V = std::clamp((Y - OriginY) / Spacing, 0.0, static_cast<double>(Rows - 1));
		const int Column = std::min(static_cast<int>(U), Columns - 2);
		const int Row = std::min(static_cast<int>(V), Rows - 2);
		const double FracU = U - Column;
		const double FracV = V - Row;
		const double Top = At(Column, Row) * (1.0 - FracU) + At(Column + 1, Row) * FracU;
		const double Bottom = At(Column, Row + 1) * (1.0 - FracU) + At(Column + 1, Row + 1) * FracU;
		return Top * (1.0 - FracV) + Bottom * FracV;
	}

	FTerrainNormal FHeightfield::Normal(double X, double Y) const
	{
		// Diferenças centradas a um espaçamento de distância: a inclinação em X e em Y dá a normal (-dz/dx, -dz/dy, 1).
		const double DzDx = (Sample(X + Spacing, Y) - Sample(X - Spacing, Y)) / (2.0 * Spacing);
		const double DzDy = (Sample(X, Y + Spacing) - Sample(X, Y - Spacing)) / (2.0 * Spacing);
		const double Length = std::sqrt(DzDx * DzDx + DzDy * DzDy + 1.0);
		return {-DzDx / Length, -DzDy / Length, 1.0 / Length};
	}

	float FHeightfield::MinHeight() const
	{
		return IsEmpty() ? 0.0f : *std::min_element(Heights.begin(), Heights.end());
	}

	float FHeightfield::MaxHeight() const
	{
		return IsEmpty() ? 0.0f : *std::max_element(Heights.begin(), Heights.end());
	}

	bool SaveHeightfield(const FHeightfield& Field, const std::string& Path, std::string* Error)
	{
		if (Field.IsEmpty())
		{
			SetError(Error, "grade vazia");
			return false;
		}
		std::ofstream File(Path, std::ios::binary | std::ios::trunc);
		if (!File)
		{
			SetError(Error, "nao deu para abrir " + Path);
			return false;
		}
		File.write(HeightfieldMagic, sizeof(HeightfieldMagic));
		WriteValue(File, HeightfieldVersion);
		WriteValue(File, static_cast<int32_t>(Field.GetColumns()));
		WriteValue(File, static_cast<int32_t>(Field.GetRows()));
		WriteValue(File, Field.GetSpacing());
		WriteValue(File, Field.GetOriginX());
		WriteValue(File, Field.GetOriginY());
		File.write(reinterpret_cast<const char*>(Field.GetHeights().data()), static_cast<std::streamsize>(Field.GetHeights().size() * sizeof(float)));
		if (!File)
		{
			SetError(Error, "erro ao gravar " + Path);
			return false;
		}
		return true;
	}

	bool LoadHeightfield(const std::string& Path, FHeightfield& OutField, std::string* Error)
	{
		std::ifstream File(Path, std::ios::binary);
		if (!File)
		{
			SetError(Error, "nao deu para abrir " + Path);
			return false;
		}
		char Magic[4] = {};
		uint32_t Version = 0;
		int32_t Columns = 0;
		int32_t Rows = 0;
		double Spacing = 0.0;
		double OriginX = 0.0;
		double OriginY = 0.0;
		File.read(Magic, sizeof(Magic));
		if (!File || std::memcmp(Magic, HeightfieldMagic, sizeof(Magic)) != 0)
		{
			SetError(Error, Path + " nao e um .ovhf");
			return false;
		}
		if (!ReadValue(File, Version) || Version != HeightfieldVersion)
		{
			SetError(Error, Path + ": versao desconhecida");
			return false;
		}
		if (!ReadValue(File, Columns) || !ReadValue(File, Rows) || !ReadValue(File, Spacing) || !ReadValue(File, OriginX)
			|| !ReadValue(File, OriginY) || Columns < 2 || Rows < 2 || Spacing <= 0.0)
		{
			SetError(Error, Path + ": cabecalho invalido");
			return false;
		}
		FHeightfield Field(Columns, Rows, Spacing, OriginX, OriginY);
		std::vector<float> Heights(static_cast<size_t>(Columns) * Rows);
		if (!File.read(reinterpret_cast<char*>(Heights.data()), static_cast<std::streamsize>(Heights.size() * sizeof(float))))
		{
			SetError(Error, Path + ": alturas incompletas");
			return false;
		}
		for (int Row = 0; Row < Rows; ++Row)
		{
			for (int Column = 0; Column < Columns; ++Column)
			{
				Field.Set(Column, Row, Heights[static_cast<size_t>(Row) * Columns + Column]);
			}
		}
		OutField = std::move(Field);
		return true;
	}
}
