#include "Terrain/GroundRules.h"

#include <algorithm>
#include <cmath>

namespace Terrain
{
	namespace
	{
		double SmoothStep(double Edge0, double Edge1, double Value)
		{
			const double T = std::clamp((Value - Edge0) / (Edge1 - Edge0), 0.0, 1.0);
			return T * T * (3.0 - 2.0 * T);
		}

		/** O gradiente de um canto da grade de ruído: sorteado por um hash de inteiros, sempre o mesmo para a semente. */
		void Gradient(int64_t X, int64_t Y, uint32_t Seed, double& GX, double& GY)
		{
			uint64_t Hash = static_cast<uint64_t>(X) * 0x9E3779B97F4A7C15ull ^ static_cast<uint64_t>(Y) * 0xC2B2AE3D27D4EB4Full ^ (static_cast<uint64_t>(Seed) * 0x165667B19E3779F9ull);
			Hash ^= Hash >> 29;
			Hash *= 0xBF58476D1CE4E5B9ull;
			Hash ^= Hash >> 32;
			const double Angle = (Hash & 0xFFFFFF) / double(0x1000000) * 6.283185307179586;
			GX = std::cos(Angle);
			GY = std::sin(Angle);
		}

		/** Ruído de gradiente (Perlin) de 0 a 1, com a transição de quinto grau. */
		double Noise(double X, double Y, uint32_t Seed)
		{
			const double FX = std::floor(X);
			const double FY = std::floor(Y);
			const int64_t IX = static_cast<int64_t>(FX);
			const int64_t IY = static_cast<int64_t>(FY);
			const double TX = X - FX;
			const double TY = Y - FY;
			auto Corner = [&](int DX, int DY)
			{
				double GX = 0.0, GY = 0.0;
				Gradient(IX + DX, IY + DY, Seed, GX, GY);
				return GX * (TX - DX) + GY * (TY - DY);
			};
			auto Fade = [](double T) { return T * T * T * (T * (T * 6.0 - 15.0) + 10.0); };
			const double U = Fade(TX);
			const double V = Fade(TY);
			const double Top = Corner(0, 0) + (Corner(1, 0) - Corner(0, 0)) * U;
			const double Bottom = Corner(0, 1) + (Corner(1, 1) - Corner(0, 1)) * U;
			return std::clamp(0.5 + 0.7 * (Top + (Bottom - Top) * V), 0.0, 1.0);
		}

		/** Três oitavas, cada uma girada, para as grades não se alinharem. Escala em metros. */
		double Fbm(double X, double Y, double Scale, uint32_t Seed)
		{
			const double A = X / Scale, B = Y / Scale;
			return 0.5 * Noise(A, B, Seed)
				+ 0.3 * Noise(0.8 * A - 0.6 * B + 17.0, 0.6 * A + 0.8 * B, Seed + 1) * 1.0
				+ 0.2 * Noise(2.2 * (0.28 * A - 0.96 * B) + 31.0, 2.2 * (0.96 * A + 0.28 * B), Seed + 2);
		}

		uint8_t ToSrgbByte(double Linear)
		{
			const double L = std::clamp(Linear, 0.0, 1.0);
			const double S = L <= 0.0031308 ? 12.92 * L : 1.055 * std::pow(L, 1.0 / 2.4) - 0.055;
			return static_cast<uint8_t>(std::lround(S * 255.0));
		}

		struct FWeights
		{
			double Mato = 1.0, Areia = 0.0, Terra = 0.0;
			void Toward(double M, double A, double T, double Amount)
			{
				Mato += (M - Mato) * Amount;
				Areia += (A - Areia) * Amount;
				Terra += (T - Terra) * Amount;
			}
		};
	}

	FGroundMaps BuildRuleGroundMaps(const FHeightfield& Field, const FHeightfield& Shore, double WaterLevel,
		double MinX, double MinY, double Extent, int Size, const std::vector<FTerrainRect>& Clearings,
		const FGroundRuleSet& Rules, double GuideMean, const FRowRunner& RunRows, const FHeightfield* RiverBanks)
	{
		FGroundMaps Maps;
		if (Size <= 0 || Extent <= 0.0 || Field.IsEmpty())
		{
			return Maps;
		}
		Maps.Size = Size;
		Maps.Classes.resize(static_cast<size_t>(Size) * Size * 4);
		Maps.Guide.resize(static_cast<size_t>(Size) * Size * 4);
		const auto ShoreAt = [&Shore](double X, double Y) { return Shore.IsEmpty() ? -1e4 : Shore.Sample(X, Y); };
		const uint32_t Seed = Rules.Seed;

		const auto DoRow = [&](int Row)
		{
			// A orientação da foto: a linha anda com o X ao contrário.
			const double X = MinX + (1.0 - (Row + 0.5) / Size) * Extent;
			for (int Column = 0; Column < Size; ++Column)
			{
				const double Y = MinY + (Column + 0.5) / Size * Extent;
				const double Above = Field.Sample(X, Y) - WaterLevel;
				const double ToSea = ShoreAt(X, Y);
				const double Inland = -ToSea;
				FWeights W;
				double Lush = 1.0;

				if (ToSea > 0.0)
				{
					// O fundo, sob a água: areia.
					W.Toward(0.0, 1.0, 0.0, 1.0);
				}
				else
				{
					// O mangue: baixo e abrigado. Em volta, a ShelterRadius, nenhuma água é mar aberto (o mar se afasta
					// muito da costa); a água por perto é um rio ou um estuário.
					double Mangue = (1.0 - SmoothStep(0.6 * Rules.MangueHeight, Rules.MangueHeight, Above))
						* (1.0 - SmoothStep(0.6 * Rules.ShelterRadius, Rules.ShelterRadius, Inland));
					if (Mangue > 0.0)
					{
						double Widest = -1e9;
						for (int Step = 0; Step < 8; ++Step)
						{
							const double Angle = Step * 0.7853981633974483;
							Widest = std::max(Widest, ShoreAt(X + Rules.ShelterRadius * std::cos(Angle), Y + Rules.ShelterRadius * std::sin(Angle)));
						}
						Mangue *= 1.0 - SmoothStep(0.6 * Rules.ShelterOpenSea, Rules.ShelterOpenSea, Widest);
					}

					// A restinga: baixa e perto da costa, em manchas de areia que rareiam terra adentro.
					const double Restinga = (1.0 - SmoothStep(0.7 * Rules.RestingaHeight, Rules.RestingaHeight, Above))
						* (1.0 - SmoothStep(0.6 * Rules.RestingaReach, Rules.RestingaReach, Inland));
					const double Threshold = 0.4 + 0.3 * std::clamp(Inland / Rules.RestingaReach, 0.0, 1.0);
					const double Sandy = Restinga * SmoothStep(Threshold - 0.06, Threshold + 0.06, Fbm(X, Y, 90.0, Seed + 10));
					W.Toward(0.0, 1.0, 0.0, Sandy * (1.0 - Mangue));

					// A praia, com a borda ondulada.
					const double Edge = Rules.BeachWidth + Rules.BeachJitter * (2.0 * Fbm(X, Y, 60.0, Seed + 20) - 1.0);
					const double Beach = (1.0 - SmoothStep(Edge - 8.0, Edge + 8.0, Inland)) * (1.0 - Mangue);
					W.Toward(0.0, 1.0, 0.0, Beach);

					// As clareiras do platô, longe da restinga: o espaço é entortado por um ruído largo, e elas saem
					// alongadas e irregulares, e não manchas redondas. A borda passa por um campo ralo (mato e terra) antes
					// do mato fechado; o miolo é terra com um pouco de areia.
					const double WarpX = X + 0.8 * Rules.ClearingScale * (Fbm(X, Y, 2.5 * Rules.ClearingScale, Seed + 31) - 0.5);
					const double WarpY = Y + 0.8 * Rules.ClearingScale * (Fbm(X, Y, 2.5 * Rules.ClearingScale, Seed + 32) - 0.5);
					const double ClearingNoise = Fbm(WarpX, WarpY, Rules.ClearingScale, Seed + 30);
					// O ruído fica em volta de 0,5; o limiar sobe quanto menor a fração pedida (o teste mede a fração).
					const double ClearingAt = 0.5 + 0.3 * (0.5 - Rules.ClearingCover);
					// Elas se agrupam: só aparecem onde um ruído largo (ClearingRegion) deixa, e o resto é mata fechada.
					const double Region = SmoothStep(0.5, 0.6, Fbm(X, Y, Rules.ClearingRegion, Seed + 33));
					const double Open = (1.0 - Restinga) * (1.0 - Mangue) * Region;
					W.Toward(0.55, 0.05, 0.4, SmoothStep(ClearingAt - 0.03, ClearingAt, ClearingNoise) * Open);
					W.Toward(0.0, 0.12, 0.88, SmoothStep(ClearingAt, ClearingAt + 0.04, ClearingNoise) * Open);

					// Os rios: a mata ciliar fecha as margens (mesmo onde haveria restinga ou clareira), a beira é lama
					// molhada, e o leito, sob a água, é terra, onde nenhuma planta nasce.
					if (RiverBanks && RiverBanks->Contains(X, Y))
					{
						const double Bank = RiverBanks->Sample(X, Y);
						W.Toward(1.0, 0.0, 0.0, 1.0 - SmoothStep(0.6 * Rules.RiverGallery, Rules.RiverGallery, Bank));
						if (Rules.RiverMud > 0.0)
						{
							W.Toward(0.0, 0.1, 0.9, 1.0 - SmoothStep(0.5 * Rules.RiverMud, Rules.RiverMud, Bank));
						}
						W.Toward(0.0, 0.0, 1.0, 1.0 - SmoothStep(-1.0, 0.0, Bank));
					}

					// As encostas íngremes: terra exposta.
					const FTerrainNormal Normal = Field.Normal(X, Y);
					const double Slope = std::sqrt(Normal.X * Normal.X + Normal.Y * Normal.Y) / std::max(Normal.Z, 1e-3);
					W.Toward(0.0, 0.0, 1.0, SmoothStep(Rules.CliffSlope, Rules.CliffSlopeFull, Slope) * (1.0 - Beach));

					// O verdor. O vale: a altura do ponto contra a média de um anel de oito pontos em volta (um ponto abaixo
					// dela está num vale, onde a água do chão se junta; acima, num alto que seca primeiro).
					double Ring = 0.0;
					for (int Step = 0; Step < 8; ++Step)
					{
						const double Angle = Step * 0.7853981633974483;
						Ring += Field.Sample(X + Rules.LushValleyRadius * std::cos(Angle), Y + Rules.LushValleyRadius * std::sin(Angle));
					}
					const double Valley = std::clamp((Ring / 8.0 - Field.Sample(X, Y)) / Rules.LushValleyDepth, -1.0, 1.0);
					double River = 0.0;
					if (RiverBanks && RiverBanks->Contains(X, Y))
					{
						River = 1.0 - SmoothStep(0.3 * Rules.LushRiverReach, Rules.LushRiverReach, RiverBanks->Sample(X, Y));
					}
					const double Patches = Rules.LushNoise * (2.0 * (0.5 * Fbm(X, Y, Rules.LushNoiseScale, Seed + 60)
						+ 0.3 * Fbm(X, Y, 0.25 * Rules.LushNoiseScale, Seed + 61) + 0.2 * Fbm(X, Y, 0.08 * Rules.LushNoiseScale, Seed + 62)) - 1.0);
					Lush = Rules.LushBase + 0.3 * Valley + Patches - Rules.LushSandy * Restinga;
					Lush = std::max({Lush, River, Mangue});

					// Terra batida em volta das construções.
					double Built = 0.0;
					for (const FTerrainRect& Rect : Clearings)
					{
						const double DX = std::max({Rect.MinX - X, 0.0, X - Rect.MaxX});
						const double DY = std::max({Rect.MinY - Y, 0.0, Y - Rect.MaxY});
						Built = std::max(Built, 1.0 - SmoothStep(0.5 * Rules.ClearMargin, Rules.ClearMargin, std::sqrt(DX * DX + DY * DY)));
					}
					W.Toward(0.0, 0.0, 1.0, Built);
				}

				const size_t Pixel = (static_cast<size_t>(Row) * Size + Column) * 4;
				const int Mato = static_cast<int>(std::lround(255.0 * std::clamp(W.Mato, 0.0, 1.0)));
				const int Areia = std::min(255 - Mato, static_cast<int>(std::lround(255.0 * std::clamp(W.Areia, 0.0, 1.0))));
				Maps.Classes[Pixel + 0] = static_cast<uint8_t>(Mato);
				Maps.Classes[Pixel + 1] = static_cast<uint8_t>(Areia);
				Maps.Classes[Pixel + 2] = static_cast<uint8_t>(255 - Mato - Areia);
				Maps.Classes[Pixel + 3] = static_cast<uint8_t>(std::lround(255.0 * std::clamp(Lush, 0.0, 1.0)));

				// A guia de claro e escuro: duas escalas de ruído em volta do brilho médio.
				const double Macro = 1.0 + Rules.MacroStrength * (2.0 * (0.7 * Fbm(X, Y, Rules.MacroScale, Seed + 40)
					+ 0.3 * Fbm(X, Y, 0.25 * Rules.MacroScale, Seed + 50)) - 1.0) * 2.0;
				const uint8_t Gray = ToSrgbByte(GuideMean * std::max(Macro, 0.2));
				Maps.Guide[Pixel + 0] = Gray;
				Maps.Guide[Pixel + 1] = Gray;
				Maps.Guide[Pixel + 2] = Gray;
				Maps.Guide[Pixel + 3] = 255;
			}
		};
		// Cada linha escreve só os pixels dela: as linhas podem ir em paralelo.
		if (RunRows)
		{
			RunRows(Size, DoRow);
		}
		else
		{
			for (int Row = 0; Row < Size; ++Row)
			{
				DoRow(Row);
			}
		}
		return Maps;
	}
}
