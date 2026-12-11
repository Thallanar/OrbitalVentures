#include "Terrain/TerrainShaping.h"

#include "Terrain/Shoreline.h"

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

	void ShapeCoast(FHeightfield& Field, const FCoastShape& Shape, FHeightfield* OutDistance)
	{
		if (Field.IsEmpty())
		{
			return;
		}
		// A distância à costa em cada ponto da grade: as células da distância são centradas nos pontos. Fora da grade,
		// vale a borda mais próxima (Sample), como o relevo.
		const double Spacing = Field.GetSpacing();
		const int Size = std::max(Field.GetColumns(), Field.GetRows());
		const double MaxDistance = std::max(Shape.DistanceRange,
			4.0 * (Shape.BeachWidth + Shape.SmoothRadius) + (Shape.WaterLevel - Shape.FloorHeight) / std::max(Shape.SeaSlope, 1e-3));
		const FShoreDistance Shore = ComputeShoreDistance(
			[&Field, &Shape](double X, double Y) { return Field.Sample(X, Y) < Shape.Threshold; },
			Field.GetOriginX() - 0.5 * Spacing, Field.GetOriginY() - 0.5 * Spacing, Size * Spacing, Size, 1, MaxDistance);

		// Desfocada, a distância continua a medir metros perto da costa, e o contorno zero dela perde as quinas.
		FHeightfield Distance(Field.GetColumns(), Field.GetRows(), Spacing, Field.GetOriginX(), Field.GetOriginY());
		for (int Row = 0; Row < Field.GetRows(); ++Row)
		{
			for (int Column = 0; Column < Field.GetColumns(); ++Column)
			{
				Distance.Set(Column, Row, Shore.At(Column, Row));
			}
		}
		SmoothHeightfield(Distance, Shape.SmoothRadius, 0.0);

		// O relevo original desfocado, com o mar plano dele no nível da água: perto da costa, a praia se junta a ele, e
		// não ao original, que ainda tem o degrau da costa antiga. Juntando-se ao original, o degrau, mesmo com peso
		// pequeno, passava da película de água e voltava como dentes na beira d'água.
		FHeightfield Gentle = Field;
		for (int Row = 0; Row < Gentle.GetRows(); ++Row)
		{
			for (int Column = 0; Column < Gentle.GetColumns(); ++Column)
			{
				Gentle.Set(Column, Row, static_cast<float>(std::max<double>(Gentle.At(Column, Row), Shape.WaterLevel + 0.05)));
			}
		}
		SmoothHeightfield(Gentle, Shape.SmoothRadius, 0.0);

		for (int Row = 0; Row < Field.GetRows(); ++Row)
		{
			for (int Column = 0; Column < Field.GetColumns(); ++Column)
			{
				const double ToSea = Distance.At(Column, Row);
				double Height = Field.At(Column, Row);
				// A margem: a água cobre a praia até Margin terra adentro. A beira que se vê é a que o material do mar
				// recorta na costa (a distância zero, lida suave a cada pixel); a geometria, em triângulos de 5 m,
				// encontraria a água numa linha com quinas.
				const double Sunk = Shape.BeachSlope * Shape.Margin;
				if (ToSea >= 0.0)
				{
					Height = std::max(Shape.FloorHeight, Shape.WaterLevel - Sunk - Shape.SeaSlope * ToSea);
				}
				else
				{
					// Rampa pura até BeachPure; dali até BeachWidth, ela se junta ao relevo desfocado; e só depois, até o
					// dobro da faixa, o relevo volta ao original. Em terra, nada fica abaixo da água (o original pode ser o
					// mar plano dele, numa enseada que a costa nova fechou).
					const double Inland = -ToSea;
					const double Beach = Shape.WaterLevel - Sunk + Shape.BeachSlope * Inland;
					const double Original = std::max(Height, Shape.WaterLevel + 0.05);
					const double Behind = Gentle.At(Column, Row) + (Original - Gentle.At(Column, Row)) * SmoothStep(Shape.BeachWidth, 2.0 * Shape.BeachWidth, Inland);
					Height = Beach + (Behind - Beach) * SmoothStep(Shape.BeachPure, Shape.BeachWidth, Inland);
				}
				Field.Set(Column, Row, static_cast<float>(Height));
			}
		}
		if (OutDistance)
		{
			*OutDistance = std::move(Distance);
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
