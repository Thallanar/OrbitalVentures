#include "Terrain/Shoreline.h"

#include <algorithm>
#include <cmath>
#include <limits>

namespace Terrain
{
	namespace
	{
		constexpr double Far = 1e20;

		/**
		 * A transformada de distância de uma linha (Felzenszwalb e Huttenlocher, "Distance Transforms of Sampled
		 * Functions", 2012): para cada i, o mínimo de (i − q)² + F(q). Feita nas linhas e depois nas colunas, dá a
		 * distância euclidiana ao quadrado até a célula marcada mais próxima, em tempo linear.
		 */
		void Transform1D(const std::vector<double>& F, std::vector<double>& Out, std::vector<int>& V, std::vector<double>& Z)
		{
			const int N = static_cast<int>(F.size());
			int K = 0;
			V[0] = 0;
			Z[0] = -Far;
			Z[1] = Far;
			// Onde a parábola de Q cruza a de P. "Longe" é um número finito (Far), e não infinito: a conta nunca dá NaN, e
			// Z[0] = −Far fica abaixo de qualquer cruzamento, o que encerra a busca.
			const auto Cross = [&F](int Q, int P)
			{
				return ((F[Q] + double(Q) * Q) - (F[P] + double(P) * P)) / (2.0 * Q - 2.0 * P);
			};
			for (int Q = 1; Q < N; ++Q)
			{
				double S = Cross(Q, V[K]);
				while (S <= Z[K])
				{
					--K;
					S = Cross(Q, V[K]);
				}
				++K;
				V[K] = Q;
				Z[K] = S;
				Z[K + 1] = Far;
			}
			K = 0;
			for (int Q = 0; Q < N; ++Q)
			{
				while (Z[K + 1] < Q)
				{
					++K;
				}
				const double Delta = double(Q) - V[K];
				Out[Q] = Delta * Delta + F[V[K]];
			}
		}

		/** A distância ao quadrado, em células, de cada célula até a célula marcada (Target) mais próxima. */
		std::vector<double> SquaredDistanceTo(const std::vector<unsigned char>& Mask, unsigned char Target, int Side)
		{
			std::vector<double> Grid(Mask.size());
			for (size_t I = 0; I < Mask.size(); ++I)
			{
				Grid[I] = Mask[I] == Target ? 0.0 : Far;
			}
			std::vector<double> Line(Side), Result(Side), Z(Side + 1);
			std::vector<int> V(Side);
			for (int Row = 0; Row < Side; ++Row)
			{
				std::copy_n(Grid.begin() + static_cast<size_t>(Row) * Side, Side, Line.begin());
				Transform1D(Line, Result, V, Z);
				std::copy_n(Result.begin(), Side, Grid.begin() + static_cast<size_t>(Row) * Side);
			}
			for (int Column = 0; Column < Side; ++Column)
			{
				for (int Row = 0; Row < Side; ++Row)
				{
					Line[Row] = Grid[static_cast<size_t>(Row) * Side + Column];
				}
				Transform1D(Line, Result, V, Z);
				for (int Row = 0; Row < Side; ++Row)
				{
					Grid[static_cast<size_t>(Row) * Side + Column] = Result[Row];
				}
			}
			return Grid;
		}
	}

	double FShoreDistance::Sample(double X, double Y) const
	{
		if (Meters.empty())
		{
			return 0.0;
		}
		const double U = std::clamp((X - OriginX) / Spacing - 0.5, 0.0, double(Size - 1));
		const double V = std::clamp((Y - OriginY) / Spacing - 0.5, 0.0, double(Size - 1));
		const int C0 = std::min(static_cast<int>(U), Size - 1);
		const int R0 = std::min(static_cast<int>(V), Size - 1);
		const int C1 = std::min(C0 + 1, Size - 1);
		const int R1 = std::min(R0 + 1, Size - 1);
		const double Fu = U - C0;
		const double Fv = V - R0;
		const double Top = At(C0, R0) * (1.0 - Fu) + At(C1, R0) * Fu;
		const double Bottom = At(C0, R1) * (1.0 - Fu) + At(C1, R1) * Fu;
		return Top * (1.0 - Fv) + Bottom * Fv;
	}

	FShoreDistance ComputeShoreDistance(const std::function<bool(double X, double Y)>& IsWater,
		double OriginX, double OriginY, double Extent, int Size, int Supersample, double MaxDistance)
	{
		FShoreDistance Shore;
		if (Size <= 0 || Extent <= 0.0)
		{
			return Shore;
		}
		Supersample = std::max(Supersample, 1);
		Shore.Size = Size;
		Shore.OriginX = OriginX;
		Shore.OriginY = OriginY;
		Shore.Spacing = Extent / Size;

		// A grade fina: Supersample pedaços por célula em cada eixo, cada um mar (1) ou terra (0) pelo centro.
		const int Side = Size * Supersample;
		const double Fine = Extent / Side;
		std::vector<unsigned char> Mask(static_cast<size_t>(Side) * Side);
		bool bAnyWater = false;
		bool bAnyLand = false;
		for (int Row = 0; Row < Side; ++Row)
		{
			const double Y = OriginY + (Row + 0.5) * Fine;
			for (int Column = 0; Column < Side; ++Column)
			{
				const bool bWater = IsWater(OriginX + (Column + 0.5) * Fine, Y);
				Mask[static_cast<size_t>(Row) * Side + Column] = bWater ? 1 : 0;
				bAnyWater |= bWater;
				bAnyLand |= !bWater;
			}
		}
		Shore.Meters.assign(static_cast<size_t>(Size) * Size, static_cast<float>(bAnyWater ? MaxDistance : -MaxDistance));
		if (!bAnyWater || !bAnyLand)
		{
			return Shore;
		}

		const std::vector<double> ToLand = SquaredDistanceTo(Mask, 0, Side);
		const std::vector<double> ToWater = SquaredDistanceTo(Mask, 1, Side);
		const double Area = double(Supersample) * Supersample;
		for (int Row = 0; Row < Size; ++Row)
		{
			for (int Column = 0; Column < Size; ++Column)
			{
				double Sum = 0.0;
				for (int Sub = 0; Sub < Supersample * Supersample; ++Sub)
				{
					const size_t Index = static_cast<size_t>(Row * Supersample + Sub / Supersample) * Side + Column * Supersample + Sub % Supersample;
					// A costa passa no meio entre o centro deste pedaço e o do outro lado: meio pedaço a menos.
					const double Distance = Mask[Index]
						? (std::sqrt(ToLand[Index]) - 0.5) * Fine
						: -(std::sqrt(ToWater[Index]) - 0.5) * Fine;
					Sum += std::clamp(Distance, -MaxDistance, MaxDistance);
				}
				Shore.Meters[static_cast<size_t>(Row) * Size + Column] = static_cast<float>(Sum / Area);
			}
		}
		return Shore;
	}

	std::vector<std::vector<float>> BuildShoreMips(const FShoreDistance& Shore)
	{
		return BuildGridMips(Shore.Meters, Shore.Size);
	}

	std::vector<std::vector<float>> BuildGridMips(const std::vector<float>& Values, int Size)
	{
		std::vector<std::vector<float>> Mips;
		if (Values.empty() || Size <= 0)
		{
			return Mips;
		}
		Mips.push_back(Values);
		int Side = Size;
		while (Side > 1)
		{
			const std::vector<float>& Previous = Mips.back();
			const int Next = std::max(Side / 2, 1);
			std::vector<float> Level(static_cast<size_t>(Next) * Next);
			for (int Row = 0; Row < Next; ++Row)
			{
				for (int Column = 0; Column < Next; ++Column)
				{
					double Sum = 0.0;
					int Count = 0;
					for (int Dy = 0; Dy < 2; ++Dy)
					{
						for (int Dx = 0; Dx < 2; ++Dx)
						{
							const int R = std::min(Row * 2 + Dy, Side - 1);
							const int C = std::min(Column * 2 + Dx, Side - 1);
							Sum += Previous[static_cast<size_t>(R) * Side + C];
							++Count;
						}
					}
					Level[static_cast<size_t>(Row) * Next + Column] = static_cast<float>(Sum / Count);
				}
			}
			Mips.push_back(std::move(Level));
			Side = Next;
		}
		return Mips;
	}

	FShoreDistance ResampleShore(const FHeightfield& Inner, const FHeightfield& Outer, double BlendBand,
		double OriginX, double OriginY, double Extent, int Size, double FarValue, const FHeightfield* InnerRiver,
		const FHeightfield* OuterRiver)
	{
		FShoreDistance Shore;
		if (Size <= 0 || Extent <= 0.0)
		{
			return Shore;
		}
		Shore.Size = Size;
		Shore.OriginX = OriginX;
		Shore.OriginY = OriginY;
		Shore.Spacing = Extent / Size;
		Shore.Meters.resize(static_cast<size_t>(Size) * Size);
		const bool bInnerRivers = InnerRiver && !InnerRiver->IsEmpty();
		const bool bOuterRivers = OuterRiver && !OuterRiver->IsEmpty();
		const bool bRivers = bInnerRivers || bOuterRivers;
		if (bRivers)
		{
			Shore.River.assign(static_cast<size_t>(Size) * Size, static_cast<float>(FarValue));
		}
		for (int Row = 0; Row < Size; ++Row)
		{
			const double Y = OriginY + (Row + 0.5) * Shore.Spacing;
			for (int Column = 0; Column < Size; ++Column)
			{
				const double X = OriginX + (Column + 0.5) * Shore.Spacing;
				double Value = !Outer.IsEmpty() && Outer.Contains(X, Y) ? Outer.Sample(X, Y) : FarValue;
				if (!Inner.IsEmpty() && Inner.Contains(X, Y))
				{
					const double ToBorder = std::min({X - Inner.GetOriginX(), Inner.GetOriginX() + Inner.GetWidth() - X,
						Y - Inner.GetOriginY(), Inner.GetOriginY() + Inner.GetDepth() - Y});
					const double Weight = BlendBand > 0.0 ? std::clamp(ToBorder / BlendBand, 0.0, 1.0) : 1.0;
					Value += (Inner.Sample(X, Y) - Value) * Weight * Weight * (3.0 - 2.0 * Weight);
				}
				Shore.Meters[static_cast<size_t>(Row) * Size + Column] = static_cast<float>(Value);
				const FHeightfield* RiverGrid = bInnerRivers && InnerRiver->Contains(X, Y) ? InnerRiver
					: bOuterRivers && OuterRiver->Contains(X, Y) ? OuterRiver : nullptr;
				if (RiverGrid)
				{
					Shore.River[static_cast<size_t>(Row) * Size + Column] = static_cast<float>(std::clamp(RiverGrid->Sample(X, Y), -FarValue, FarValue));
				}
			}
		}
		return Shore;
	}
}
