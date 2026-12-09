#include "Terrain/TerrainShaping.h"

#include <algorithm>
#include <cmath>
#include <vector>

namespace Terrain
{
	namespace
	{
		double SmoothStep(double Edge0, double Edge1, double Value)
		{
			const double T = std::clamp((Value - Edge0) / (Edge1 - Edge0), 0.0, 1.0);
			return T * T * (3.0 - 2.0 * T);
		}

		/** Um número em [-1, 1] para cada ponto inteiro da grade de ruído, sempre o mesmo para o mesmo Seed. */
		double Lattice(int64_t X, int64_t Y, uint32_t Seed)
		{
			uint64_t Hash = static_cast<uint64_t>(X) * 0x9E3779B97F4A7C15ull ^ static_cast<uint64_t>(Y) * 0xC2B2AE3D27D4EB4Full ^ Seed;
			Hash ^= Hash >> 33;
			Hash *= 0xFF51AFD7ED558CCDull;
			Hash ^= Hash >> 33;
			return static_cast<double>(Hash & 0xFFFFFF) / static_cast<double>(0xFFFFFF) * 2.0 - 1.0;
		}

		/** Ruído de valor, interpolado suavemente entre os pontos inteiros. */
		double ValueNoise(double X, double Y, uint32_t Seed)
		{
			const double FloorX = std::floor(X);
			const double FloorY = std::floor(Y);
			const int64_t IX = static_cast<int64_t>(FloorX);
			const int64_t IY = static_cast<int64_t>(FloorY);
			const double FX = SmoothStep(0.0, 1.0, X - FloorX);
			const double FY = SmoothStep(0.0, 1.0, Y - FloorY);
			const double Top = Lattice(IX, IY, Seed) * (1.0 - FX) + Lattice(IX + 1, IY, Seed) * FX;
			const double Bottom = Lattice(IX, IY + 1, Seed) * (1.0 - FX) + Lattice(IX + 1, IY + 1, Seed) * FX;
			return Top * (1.0 - FY) + Bottom * FY;
		}

		double PointX(const FHeightfield& Field, int Column) { return Field.GetOriginX() + Column * Field.GetSpacing(); }
		double PointY(const FHeightfield& Field, int Row) { return Field.GetOriginY() + Row * Field.GetSpacing(); }
	}

	double InteriorWeight(const FHeightfield& Field, double X, double Y, double BorderBand)
	{
		if (BorderBand <= 0.0)
		{
			return 1.0;
		}
		const double ToBorder = std::min({X - Field.GetOriginX(), Field.GetOriginX() + Field.GetWidth() - X,
			Y - Field.GetOriginY(), Field.GetOriginY() + Field.GetDepth() - Y});
		return SmoothStep(0.0, BorderBand, ToBorder);
	}

	void SmoothHeightfield(FHeightfield& Field, double Radius, double BorderBand)
	{
		if (Field.IsEmpty() || Radius <= 0.0)
		{
			return;
		}
		// Gaussiano separável: primeiro ao longo de X, depois de Y. Sigma é metade do raio, e o núcleo vai até o raio.
		const double Sigma = 0.5 * Radius / Field.GetSpacing();
		const int Half = std::max(1, static_cast<int>(std::ceil(Radius / Field.GetSpacing())));
		std::vector<double> Kernel(2 * Half + 1);
		for (int Offset = -Half; Offset <= Half; ++Offset)
		{
			Kernel[Offset + Half] = std::exp(-0.5 * Offset * Offset / (Sigma * Sigma));
		}

		const int Columns = Field.GetColumns();
		const int Rows = Field.GetRows();
		std::vector<double> Pass(static_cast<size_t>(Columns) * Rows);
		for (int Row = 0; Row < Rows; ++Row)
		{
			for (int Column = 0; Column < Columns; ++Column)
			{
				double Sum = 0.0;
				double Weight = 0.0;
				for (int Offset = -Half; Offset <= Half; ++Offset)
				{
					const int Neighbor = Column + Offset;
					if (Neighbor >= 0 && Neighbor < Columns)
					{
						Sum += Kernel[Offset + Half] * Field.At(Neighbor, Row);
						Weight += Kernel[Offset + Half];
					}
				}
				Pass[static_cast<size_t>(Row) * Columns + Column] = Sum / Weight;
			}
		}
		for (int Row = 0; Row < Rows; ++Row)
		{
			for (int Column = 0; Column < Columns; ++Column)
			{
				double Sum = 0.0;
				double Weight = 0.0;
				for (int Offset = -Half; Offset <= Half; ++Offset)
				{
					const int Neighbor = Row + Offset;
					if (Neighbor >= 0 && Neighbor < Rows)
					{
						Sum += Kernel[Offset + Half] * Pass[static_cast<size_t>(Neighbor) * Columns + Column];
						Weight += Kernel[Offset + Half];
					}
				}
				const double Smoothed = Sum / Weight;
				const double Blend = InteriorWeight(Field, PointX(Field, Column), PointY(Field, Row), BorderBand);
				const double Original = Field.At(Column, Row);
				Field.Set(Column, Row, static_cast<float>(Original + (Smoothed - Original) * Blend));
			}
		}
	}

	void AddMicroRelief(FHeightfield& Field, double Amplitude, double Wavelength, uint32_t Seed, double BorderBand, double FloorHeight)
	{
		constexpr double FloorBlend = 2.0; // m acima de FloorHeight em que o relevo fino cresce de zero ao todo
		if (Field.IsEmpty() || Amplitude == 0.0 || Wavelength <= 0.0)
		{
			return;
		}
		for (int Row = 0; Row < Field.GetRows(); ++Row)
		{
			for (int Column = 0; Column < Field.GetColumns(); ++Column)
			{
				const double X = PointX(Field, Column);
				const double Y = PointY(Field, Row);
				// Três oitavas: cada uma com metade do comprimento de onda e metade da amplitude da anterior.
				double Noise = 0.0;
				double Scale = 1.0 / Wavelength;
				double Weight = 1.0;
				double Total = 0.0;
				for (int Octave = 0; Octave < 3; ++Octave)
				{
					Noise += Weight * ValueNoise(X * Scale, Y * Scale, Seed + static_cast<uint32_t>(Octave) * 7919u);
					Total += Weight;
					Scale *= 2.0;
					Weight *= 0.5;
				}
				const double Floor = SmoothStep(FloorHeight, FloorHeight + FloorBlend, Field.At(Column, Row));
				const double Delta = Amplitude * Noise / Total * InteriorWeight(Field, X, Y, BorderBand) * Floor;
				Field.Set(Column, Row, static_cast<float>(Field.At(Column, Row) + Delta));
			}
		}
	}

	void FlattenRect(FHeightfield& Field, const FTerrainRect& Rect, double Height, double Falloff)
	{
		for (int Row = 0; Row < Field.GetRows(); ++Row)
		{
			for (int Column = 0; Column < Field.GetColumns(); ++Column)
			{
				const double X = PointX(Field, Column);
				const double Y = PointY(Field, Row);
				// Distância do ponto ao retângulo: zero dentro dele.
				const double DX = std::max({Rect.MinX - X, 0.0, X - Rect.MaxX});
				const double DY = std::max({Rect.MinY - Y, 0.0, Y - Rect.MaxY});
				const double Distance = std::sqrt(DX * DX + DY * DY);
				const double Blend = Falloff > 0.0 ? 1.0 - SmoothStep(0.0, Falloff, Distance) : (Distance <= 0.0 ? 1.0 : 0.0);
				if (Blend > 0.0)
				{
					const double Original = Field.At(Column, Row);
					Field.Set(Column, Row, static_cast<float>(Original + (Height - Original) * Blend));
				}
			}
		}
	}

	void SinkSea(FHeightfield& Field, double Threshold, double FloorHeight)
	{
		for (int Row = 0; Row < Field.GetRows(); ++Row)
		{
			for (int Column = 0; Column < Field.GetColumns(); ++Column)
			{
				if (Field.At(Column, Row) < Threshold)
				{
					Field.Set(Column, Row, static_cast<float>(FloorHeight));
				}
			}
		}
	}

	void SinkBorder(FHeightfield& Field, double Band, double FloorHeight)
	{
		for (int Row = 0; Row < Field.GetRows(); ++Row)
		{
			for (int Column = 0; Column < Field.GetColumns(); ++Column)
			{
				const double Weight = InteriorWeight(Field, PointX(Field, Column), PointY(Field, Row), Band);
				const double Height = Field.At(Column, Row);
				Field.Set(Column, Row, static_cast<float>(FloorHeight + (Height - FloorHeight) * Weight));
			}
		}
	}

	void Uncurve(FHeightfield& Field, double EarthRadius)
	{
		if (EarthRadius <= 0.0)
		{
			return;
		}
		for (int Row = 0; Row < Field.GetRows(); ++Row)
		{
			for (int Column = 0; Column < Field.GetColumns(); ++Column)
			{
				const double X = PointX(Field, Column);
				const double Y = PointY(Field, Row);
				const double Drop = (X * X + Y * Y) / (2.0 * EarthRadius);
				Field.Set(Column, Row, static_cast<float>(Field.At(Column, Row) + Drop));
			}
		}
	}

}
