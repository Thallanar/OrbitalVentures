#include "Terrain/Scatter.h"

#include <algorithm>
#include <cmath>

namespace Terrain
{
	namespace
	{
		constexpr double Pi = 3.14159265358979323846;

		/** Um gerador pequeno e determinístico (splitmix64), semeado pela posição do candidato na grade. */
		class FCandidateRandom
		{
		public:
			FCandidateRandom(int64_t Column, int64_t Row, uint32_t Seed)
				: State(static_cast<uint64_t>(Column) * 0x9E3779B97F4A7C15ull ^ static_cast<uint64_t>(Row) * 0xC2B2AE3D27D4EB4Full
					^ (static_cast<uint64_t>(Seed) << 32 | Seed))
			{
			}

			/** De 0 (incluído) a 1 (excluído). */
			double Next()
			{
				State += 0x9E3779B97F4A7C15ull;
				uint64_t Value = State;
				Value = (Value ^ (Value >> 30)) * 0xBF58476D1CE4E5B9ull;
				Value = (Value ^ (Value >> 27)) * 0x94D049BB133111EBull;
				Value ^= Value >> 31;
				return static_cast<double>(Value >> 11) * (1.0 / 9007199254740992.0);
			}

		private:
			uint64_t State;
		};

		double SmoothStep(double Low, double High, double Value)
		{
			if (High <= Low)
			{
				return Value >= High ? 1.0 : 0.0;
			}
			const double T = std::clamp((Value - Low) / (High - Low), 0.0, 1.0);
			return T * T * (3.0 - 2.0 * T);
		}

		/** Um número em [0, 1] para cada ponto inteiro da grade de ruído, sempre o mesmo para o mesmo Seed. */
		double Lattice(int64_t X, int64_t Y, uint32_t Seed)
		{
			FCandidateRandom Random(X, Y, Seed ^ 0x5bd1e995u);
			return Random.Next();
		}

		/** Ruído de valor em [0, 1], interpolado suavemente entre os pontos inteiros. */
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

		/** As manchas: duas oitavas, a segunda com a metade do tamanho e um terço do peso, para a borda não sair redonda. */
		double ClusterNoise(double X, double Y, double Scale, uint32_t Seed)
		{
			return 0.75 * ValueNoise(X / Scale, Y / Scale, Seed) + 0.25 * ValueNoise(2.0 * X / Scale, 2.0 * Y / Scale, Seed + 101u);
		}

		bool InsideAny(const std::vector<FTerrainRect>& Rects, double X, double Y)
		{
			for (const FTerrainRect& Rect : Rects)
			{
				if (X >= Rect.MinX && X <= Rect.MaxX && Y >= Rect.MinY && Y <= Rect.MaxY)
				{
					return true;
				}
			}
			return false;
		}
	}

	FDensityMap::FDensityMap(std::vector<float> InValues, int InSize, double InMinX, double InMinY, double InExtent)
		: Values(std::move(InValues))
		, Size(InSize)
		, MinX(InMinX)
		, MinY(InMinY)
		, Extent(InExtent)
	{
		if (Size <= 0 || Extent <= 0.0 || Values.size() != static_cast<size_t>(Size) * Size)
		{
			Values.clear();
			Size = 0;
		}
	}

	FDensityMap FDensityMap::FromRgba(const std::vector<uint8_t>& Rgba, int InSize, int Channel, double InMinX, double InMinY, double InExtent)
	{
		if (InSize <= 0 || Channel < 0 || Channel > 3 || Rgba.size() != static_cast<size_t>(InSize) * InSize * 4)
		{
			return FDensityMap();
		}
		std::vector<float> Channel01(static_cast<size_t>(InSize) * InSize);
		for (size_t Pixel = 0; Pixel < Channel01.size(); ++Pixel)
		{
			Channel01[Pixel] = Rgba[Pixel * 4 + Channel] / 255.0f;
		}
		return FDensityMap(std::move(Channel01), InSize, InMinX, InMinY, InExtent);
	}

	double FDensityMap::Sample(double X, double Y) const
	{
		if (Values.empty())
		{
			return 0.0;
		}
		const double U = (Y - MinY) / Extent;
		const double V = 1.0 - (X - MinX) / Extent;
		if (U < 0.0 || U > 1.0 || V < 0.0 || V > 1.0)
		{
			return 0.0;
		}
		// Pelos centros dos pixels, como a textura com filtro bilinear.
		const double Column = std::clamp(U * Size - 0.5, 0.0, Size - 1.0);
		const double Row = std::clamp(V * Size - 0.5, 0.0, Size - 1.0);
		const int C0 = std::min(static_cast<int>(Column), Size - 1);
		const int R0 = std::min(static_cast<int>(Row), Size - 1);
		const int C1 = std::min(C0 + 1, Size - 1);
		const int R1 = std::min(R0 + 1, Size - 1);
		const double FC = Column - C0;
		const double FR = Row - R0;
		auto At = [this](int C, int R) { return static_cast<double>(Values[static_cast<size_t>(R) * Size + C]); };
		const double Top = At(C0, R0) + (At(C1, R0) - At(C0, R0)) * FC;
		const double Bottom = At(C0, R1) + (At(C1, R1) - At(C0, R1)) * FC;
		return Top + (Bottom - Top) * FR;
	}

	std::vector<FScatterInstance> ScatterCell(const FScatterLayer& Layer, const FHeightfield& Field, const FDensityMap& Density,
		double SeaLevel, const std::vector<FTerrainRect>& Exclusions, double MinX, double MinY, double Size)
	{
		std::vector<FScatterInstance> Instances;
		if (Layer.Spacing <= 0.0 || Layer.Variants.empty() || Field.IsEmpty() || Size <= 0.0)
		{
			return Instances;
		}
		double TotalWeight = 0.0;
		for (const FScatterVariant& Variant : Layer.Variants)
		{
			TotalWeight += std::max(0.0, Variant.Weight);
		}
		if (TotalWeight <= 0.0)
		{
			return Instances;
		}
		const double CosMaxSlope = std::cos(Layer.MaxSlope * Pi / 180.0);

		// Os candidatos cujo quadrado começa dentro do bloco: cada um pertence a um bloco só.
		const int64_t FirstColumn = static_cast<int64_t>(std::ceil(MinX / Layer.Spacing));
		const int64_t EndColumn = static_cast<int64_t>(std::ceil((MinX + Size) / Layer.Spacing));
		const int64_t FirstRow = static_cast<int64_t>(std::ceil(MinY / Layer.Spacing));
		const int64_t EndRow = static_cast<int64_t>(std::ceil((MinY + Size) / Layer.Spacing));
		for (int64_t Row = FirstRow; Row < EndRow; ++Row)
		{
			for (int64_t Column = FirstColumn; Column < EndColumn; ++Column)
			{
				// Todos os sorteios saem na mesma ordem, aconteça o que acontecer depois: a planta de um candidato não
				// muda quando uma regra derruba outra.
				FCandidateRandom Random(Column, Row, Layer.Seed);
				const double X = (Column + Random.Next()) * Layer.Spacing;
				const double Y = (Row + Random.Next()) * Layer.Spacing;
				const double Chance = Random.Next();
				const double Pick = Random.Next() * TotalWeight;
				const double ScaleRoll = Random.Next();
				const double Yaw = Random.Next() * 360.0;
				const double Fade = Random.Next();

				if (!Field.Contains(X, Y) || InsideAny(Exclusions, X, Y))
				{
					continue;
				}
				double Probability = SmoothStep(Layer.DensityLow, Layer.DensityHigh, Density.Sample(X, Y));
				if (Layer.ClusterScale > 0.0 && Probability > 0.0)
				{
					Probability *= SmoothStep(Layer.ClusterLow, Layer.ClusterHigh, ClusterNoise(X, Y, Layer.ClusterScale, Layer.Seed));
				}
				if (Chance >= Probability)
				{
					continue;
				}
				const double Z = Field.Sample(X, Y);
				if (Z < SeaLevel + Layer.MinAboveSea || Z > SeaLevel + Layer.MaxAboveSea)
				{
					continue;
				}
				const FTerrainNormal Normal = Field.Normal(X, Y);
				if (Normal.Z < CosMaxSlope)
				{
					continue;
				}

				FScatterInstance Instance;
				Instance.X = X;
				Instance.Y = Y;
				Instance.Z = Z;
				Instance.Yaw = Yaw;
				Instance.Fade = Fade;
				double Accumulated = 0.0;
				const FScatterVariant* Chosen = &Layer.Variants.back();
				for (const FScatterVariant& Variant : Layer.Variants)
				{
					Accumulated += std::max(0.0, Variant.Weight);
					if (Pick < Accumulated)
					{
						Chosen = &Variant;
						break;
					}
				}
				Instance.Mesh = Chosen->Mesh;
				Instance.Scale = Chosen->MinScale + (Chosen->MaxScale - Chosen->MinScale) * ScaleRoll;
				// Entre o vertical e a normal do chão, renormalizado.
				const double Align = std::clamp(Layer.SlopeAlign, 0.0, 1.0);
				FTerrainNormal Up{Normal.X * Align, Normal.Y * Align, 1.0 + (Normal.Z - 1.0) * Align};
				const double Length = std::sqrt(Up.X * Up.X + Up.Y * Up.Y + Up.Z * Up.Z);
				Instance.Up = {Up.X / Length, Up.Y / Length, Up.Z / Length};
				Instances.push_back(Instance);
			}
		}
		return Instances;
	}
}
