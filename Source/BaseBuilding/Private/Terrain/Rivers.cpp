#include "Terrain/Rivers.h"

#include <algorithm>
#include <cmath>
#include <limits>
#include <fstream>
#include <sstream>

namespace Terrain
{
	namespace
	{
		double SmoothStep(double Edge0, double Edge1, double Value)
		{
			const double T = std::clamp((Value - Edge0) / (Edge1 - Edge0), 0.0, 1.0);
			return T * T * (3.0 - 2.0 * T);
		}

		struct FPoint
		{
			double X = 0.0;
			double Y = 0.0;
		};

		/** O traçado como curva suave (Catmull-Rom pelos pontos do OSM), com um ponto a cada Spacing metros. */
		std::vector<FPoint> Resample(const FRiver& River, double Spacing)
		{
			const size_t Count = std::min(River.X.size(), River.Y.size());
			std::vector<FPoint> Dense;
			if (Count < 2)
			{
				return Dense;
			}
			auto At = [&River, Count](long Index)
			{
				const size_t I = static_cast<size_t>(std::clamp<long>(Index, 0, static_cast<long>(Count) - 1));
				return FPoint{River.X[I], River.Y[I]};
			};
			constexpr int Steps = 8;
			for (size_t Segment = 0; Segment + 1 < Count; ++Segment)
			{
				const long I = static_cast<long>(Segment);
				const FPoint P0 = At(I - 1), P1 = At(I), P2 = At(I + 1), P3 = At(I + 2);
				for (int Step = 0; Step < Steps; ++Step)
				{
					const double T = double(Step) / Steps, T2 = T * T, T3 = T2 * T;
					auto Curve = [&](double A, double B, double C, double D)
					{
						return 0.5 * (2.0 * B + (C - A) * T + (2.0 * A - 5.0 * B + 4.0 * C - D) * T2 + (3.0 * B - A - 3.0 * C + D) * T3);
					};
					Dense.push_back({Curve(P0.X, P1.X, P2.X, P3.X), Curve(P0.Y, P1.Y, P2.Y, P3.Y)});
				}
			}
			Dense.push_back(At(static_cast<long>(Count) - 1));

			// Um ponto a cada Spacing ao longo da curva densa.
			std::vector<FPoint> Even{Dense.front()};
			double Carry = 0.0;
			for (size_t I = 1; I < Dense.size(); ++I)
			{
				const double DX = Dense[I].X - Dense[I - 1].X;
				const double DY = Dense[I].Y - Dense[I - 1].Y;
				const double Length = std::hypot(DX, DY);
				double Position = Spacing - Carry;
				while (Position <= Length)
				{
					Even.push_back({Dense[I - 1].X + DX * Position / Length, Dense[I - 1].Y + DY * Position / Length});
					Position += Spacing;
				}
				Carry = Length - (Position - Spacing);
			}
			if (std::hypot(Even.back().X - Dense.back().X, Even.back().Y - Dense.back().Y) > 0.25 * Spacing)
			{
				Even.push_back(Dense.back());
			}
			return Even;
		}
	}

	bool LoadRivers(const std::string& Path, std::vector<FRiver>& OutRivers, std::string* Error)
	{
		OutRivers.clear();
		std::ifstream File(Path);
		if (!File)
		{
			if (Error)
			{
				*Error = "nao abriu " + Path;
			}
			return false;
		}
		std::string Line;
		while (std::getline(File, Line))
		{
			const size_t Comment = Line.find('#');
			if (Comment != std::string::npos)
			{
				Line.erase(Comment);
			}
			std::istringstream Stream(Line);
			FRiver River;
			if (!(Stream >> River.Kind >> River.Width))
			{
				continue;
			}
			double X = 0.0, Y = 0.0;
			while (Stream >> X >> Y)
			{
				River.X.push_back(X);
				River.Y.push_back(Y);
			}
			if (River.X.size() >= 2)
			{
				OutRivers.push_back(std::move(River));
			}
		}
		return true;
	}

	std::vector<FRiverPath> CarveRivers(FHeightfield& Field, const std::vector<FRiver>& Rivers,
		const FRiverCarve& Params, FRiverFields* OutFields)
	{
		// 1. Os traçados, do mais largo ao mais estreito: nos encontros, o menor se ajusta ao maior.
		std::vector<size_t> Order(Rivers.size());
		for (size_t I = 0; I < Order.size(); ++I)
		{
			Order[I] = I;
		}
		std::stable_sort(Order.begin(), Order.end(), [&Rivers](size_t A, size_t B) { return Rivers[A].Width > Rivers[B].Width; });

		std::vector<FRiverPath> Paths;
		for (const size_t RiverIndex : Order)
		{
			const FRiver& River = Rivers[RiverIndex];
			const std::vector<FPoint> Axis = Resample(River, Params.Spacing);
			if (Axis.size() < 2)
			{
				continue;
			}
			FRiverPath Path;
			Path.Samples.resize(Axis.size());
			// A direção e o fundo do vale: o mais baixo numa linha atravessada ao rio, até uma largura para cada lado.
			std::vector<double> Valley(Axis.size());
			double Along = 0.0;
			for (size_t I = 0; I < Axis.size(); ++I)
			{
				const FPoint& A = Axis[I > 0 ? I - 1 : 0];
				const FPoint& B = Axis[std::min(I + 1, Axis.size() - 1)];
				double DX = B.X - A.X, DY = B.Y - A.Y;
				const double Length = std::max(std::hypot(DX, DY), 1e-9);
				DX /= Length;
				DY /= Length;
				if (I > 0)
				{
					Along += std::hypot(Axis[I].X - Axis[I - 1].X, Axis[I].Y - Axis[I - 1].Y);
				}
				double Lowest = 1e30;
				for (double Offset = -River.Width; Offset <= River.Width; Offset += Params.Spacing)
				{
					Lowest = std::min(Lowest, Field.Sample(Axis[I].X - DY * Offset, Axis[I].Y + DX * Offset));
				}
				// Fora do relevo, a leitura devolveria a altura da borda, um vale inventado: o ponto fica sem medida e
				// herda a do ponto de dentro mais próximo, logo abaixo.
				Valley[I] = Field.Contains(Axis[I].X, Axis[I].Y) ? Lowest : std::numeric_limits<double>::quiet_NaN();
				FRiverSample& Sample = Path.Samples[I];
				Sample.X = Axis[I].X;
				Sample.Y = Axis[I].Y;
				Sample.Along = Along;
				Sample.DirX = DX;
				Sample.DirY = DY;
				Sample.Depth = Params.BedDepth;
			}
			{
				// Os pontos fora do relevo herdam o vale do ponto de dentro mais próximo ao longo do rio. Sem nenhum
				// ponto dentro, o rio fica com a leitura da borda (ele não aparece no relevo, mas os outros o veem).
				long Last = -1;
				for (size_t I = 0; I < Valley.size(); ++I)
				{
					if (!std::isnan(Valley[I]))
					{
						for (long J = Last + 1; J < static_cast<long>(I); ++J)
						{
							Valley[static_cast<size_t>(J)] = Last < 0 || static_cast<long>(I) - J < J - Last
								? Valley[I] : Valley[static_cast<size_t>(Last)];
						}
						Last = static_cast<long>(I);
					}
				}
				if (Last < 0)
				{
					for (size_t I = 0; I < Valley.size(); ++I)
					{
						Valley[I] = Field.Sample(Axis[I].X, Axis[I].Y);
					}
				}
				for (size_t I = static_cast<size_t>(Last + 1); Last >= 0 && I < Valley.size(); ++I)
				{
					Valley[I] = Valley[static_cast<size_t>(Last)];
				}
			}
			// O nível: a média do vale ao longo do rio, sempre descendo para a foz, nunca abaixo do mar. A largura varia
			// devagar ao longo do rio (um rio de largura constante, visto do alto, parecia uma estrada) e abre na foz.
			const int Window = std::max(1, static_cast<int>(std::lround(0.5 * Params.Smoothing / Params.Spacing)));
			double Lowest = 1e30;
			for (size_t I = 0; I < Axis.size(); ++I)
			{
				double Sum = 0.0;
				int Used = 0;
				for (long J = static_cast<long>(I) - Window; J <= static_cast<long>(I) + Window; ++J)
				{
					if (J >= 0 && J < static_cast<long>(Axis.size()))
					{
						Sum += Valley[static_cast<size_t>(J)];
						++Used;
					}
				}
				Lowest = std::min(Lowest, Sum / Used);
				FRiverSample& Sample = Path.Samples[I];
				Sample.Level = std::max(Lowest, Params.SeaWater);
				const double NearSea = 1.0 - SmoothStep(0.0, Params.MouthRise, Sample.Level - Params.SeaWater);
				const double Vary = 1.0 + Params.WidthVariation * (0.6 * std::sin(Sample.Along / 47.0 + RiverIndex)
					+ 0.4 * std::sin(Sample.Along / 19.0 + 2.0 * RiverIndex));
				Sample.HalfWidth = 0.5 * River.Width * Vary * (1.0 + (Params.MouthWiden - 1.0) * NearSea);
			}

			// 2. Os encontros com os rios já traçados (mais largos): a ponta que cai na água de outro termina dentro
			// dela, no nível dele, um pouco abaixo, para a água maior cobrir a emenda. Uma ponta solta (uma nascente,
			// ou um córrego que some) afina até nada.
			const auto Junction = [&Paths, &Params, &Field](const FRiverSample& End, double& OutLevel, int& OutPath)
			{
				// Um encontro fora do relevo não vale: lá o nível do outro rio não foi medido (ele subia rio acima e
				// deixava a água de um córrego que sai do mapa 10 m acima do vale). Para o relevo, o rio sai pela borda.
				if (!Field.Contains(End.X, End.Y))
				{
					return false;
				}
				double Best = 1e30;
				for (size_t P = 0; P < Paths.size(); ++P)
				{
					for (const FRiverSample& S : Paths[P].Samples)
					{
						const double D = std::hypot(S.X - End.X, S.Y - End.Y) - S.HalfWidth;
						if (D < Best)
						{
							Best = D;
							OutLevel = S.Level;
							OutPath = static_cast<int>(P);
						}
					}
				}
				return Best < End.HalfWidth + Params.Spacing;
			};
			const auto InsideOther = [&Paths](const FRiverSample& At, double Fraction)
			{
				for (const FRiverPath& Other : Paths)
				{
					for (const FRiverSample& S : Other.Samples)
					{
						if (std::hypot(S.X - At.X, S.Y - At.Y) < Fraction * S.HalfWidth)
						{
							return true;
						}
					}
				}
				return false;
			};
			std::vector<FRiverSample>& Samples = Path.Samples;
			double EndLevel = 0.0, StartLevel = 0.0;
			int EndPath = -1, StartPath = -1;
			const bool bEndJoins = Junction(Samples.back(), EndLevel, EndPath);
			const bool bStartJoins = Junction(Samples.front(), StartLevel, StartPath);
			if (bEndJoins)
			{
				// O fim cai noutro rio: o nível não fica abaixo do dele, e os pontos já dentro da água dele (além de
				// metade da largura dele) saem: ali a água é uma só (veja BuildRiverSurface).
				for (FRiverSample& Sample : Samples)
				{
					Sample.Level = std::max(Sample.Level, EndLevel);
				}
				while (Samples.size() > 2 && InsideOther(Samples[Samples.size() - 2], 0.5))
				{
					Samples.pop_back();
				}
				Path.JoinEnd = EndPath;
			}
			else if (Params.Taper > 0.0 && Samples.back().Level > Params.SeaWater + 0.5)
			{
				for (FRiverSample& Sample : Samples)
				{
					const double Taper = SmoothStep(0.0, Params.Taper, Samples.back().Along - Sample.Along);
					Sample.HalfWidth *= Taper;
					Sample.Depth *= Taper;
				}
			}
			if (bStartJoins)
			{
				// O começo sai de outro rio (um braço): nada fica acima do nível dele ali.
				for (FRiverSample& Sample : Samples)
				{
					Sample.Level = std::min(Sample.Level, StartLevel);
				}
				size_t Skip = 0;
				while (Skip + 2 < Samples.size() && InsideOther(Samples[Skip + 1], 0.5))
				{
					++Skip;
				}
				Samples.erase(Samples.begin(), Samples.begin() + static_cast<long>(Skip));
				Path.JoinStart = StartPath;
			}
			else if (Params.Taper > 0.0)
			{
				for (FRiverSample& Sample : Samples)
				{
					const double Taper = SmoothStep(0.0, Params.Taper, Sample.Along - Samples.front().Along);
					Sample.HalfWidth *= Taper;
					Sample.Depth *= Taper;
				}
			}
			// Nos JoinRamp metros antes de um encontro, o nível vai suavemente até logo abaixo do outro rio: sem degrau
			// nem laje inclinada onde as duas águas se tocam, e a maior cobre a menor.
			for (FRiverSample& Sample : Samples)
			{
				if (bEndJoins)
				{
					const double T = 1.0 - SmoothStep(0.0, Params.JoinRamp, Samples.back().Along - Sample.Along);
					Sample.Level += (EndLevel - Params.JoinSink - Sample.Level) * T;
				}
				if (bStartJoins)
				{
					const double T = 1.0 - SmoothStep(0.0, Params.JoinRamp, Sample.Along - Samples.front().Along);
					Sample.Level += (StartLevel - Params.JoinSink - Sample.Level) * T;
				}
			}
			Paths.push_back(std::move(Path));
		}

		// 3. O leito: o ponto do eixo mais perto de cada ponto da grade dá a distância, o nível, a meia largura e a
		// profundidade ali.
		const int Columns = Field.GetColumns();
		const int Rows = Field.GetRows();
		const double Spacing = Field.GetSpacing();
		const size_t Points = static_cast<size_t>(Columns) * Rows;
		std::vector<double> Distance(Points, 1e9), Level(Points, 0.0), Half(Points, 0.0), Depth(Points, 0.0), DirX(Points, 1.0), DirY(Points, 0.0);
		for (const FRiverPath& Path : Paths)
		{
			for (size_t I = 0; I + 1 < Path.Samples.size(); ++I)
			{
				const FRiverSample& A = Path.Samples[I];
				const FRiverSample& B = Path.Samples[I + 1];
				const double Reach = std::max(A.HalfWidth, B.HalfWidth) + Params.Margin + 60.0;
				const int C0 = std::max(0, static_cast<int>(std::floor((std::min(A.X, B.X) - Reach - Field.GetOriginX()) / Spacing)));
				const int C1 = std::min(Columns - 1, static_cast<int>(std::ceil((std::max(A.X, B.X) + Reach - Field.GetOriginX()) / Spacing)));
				const int R0 = std::max(0, static_cast<int>(std::floor((std::min(A.Y, B.Y) - Reach - Field.GetOriginY()) / Spacing)));
				const int R1 = std::min(Rows - 1, static_cast<int>(std::ceil((std::max(A.Y, B.Y) + Reach - Field.GetOriginY()) / Spacing)));
				const double SX = B.X - A.X, SY = B.Y - A.Y;
				const double Length2 = std::max(SX * SX + SY * SY, 1e-9);
				for (int Row = R0; Row <= R1; ++Row)
				{
					for (int Column = C0; Column <= C1; ++Column)
					{
						const double PX = Field.GetOriginX() + Column * Spacing;
						const double PY = Field.GetOriginY() + Row * Spacing;
						const double T = std::clamp(((PX - A.X) * SX + (PY - A.Y) * SY) / Length2, 0.0, 1.0);
						const double CenterDistance = std::hypot(PX - (A.X + SX * T), PY - (A.Y + SY * T));
						const double SegmentHalf = A.HalfWidth + (B.HalfWidth - A.HalfWidth) * T;
						// O mais perto pela beira, e não pelo eixo: num encontro, vale a beira de quem está mais perto.
						const double D = CenterDistance - SegmentHalf;
						const size_t Index = static_cast<size_t>(Row) * Columns + Column;
						if (D < Distance[Index])
						{
							Distance[Index] = D;
							Level[Index] = A.Level + (B.Level - A.Level) * T;
							Half[Index] = SegmentHalf;
							DirX[Index] = A.DirX + (B.DirX - A.DirX) * T;
							DirY[Index] = A.DirY + (B.DirY - A.DirY) * T;
							Depth[Index] = A.Depth + (B.Depth - A.Depth) * T;
						}
					}
				}
			}
		}

		if (OutFields)
		{
			const auto Grid = [&](float Value) { return FHeightfield(Columns, Rows, Spacing, Field.GetOriginX(), Field.GetOriginY(), Value); };
			OutFields->Banks = Grid(1e4f);
			OutFields->Levels = Grid(-1e4f);
			OutFields->DirX = Grid(1.0f);
			OutFields->DirY = Grid(0.0f);
			OutFields->HalfWidth = Grid(0.0f);
		}
		for (int Row = 0; Row < Rows; ++Row)
		{
			for (int Column = 0; Column < Columns; ++Column)
			{
				const size_t Index = static_cast<size_t>(Row) * Columns + Column;
				if (Distance[Index] > 1e8)
				{
					continue;
				}
				// O fundo no eixo, ainda abaixo da água a Margin além da beira, e uma margem que sobe até o relevo. O
				// relevo só desce. Onde o rio afina (na nascente), a profundidade vai junto.
				const double Center = Distance[Index] + Half[Index];
				const double Edge = Half[Index] + Params.Margin;
				const double EdgeDepth = std::min(Params.EdgeDepth, Depth[Index]);
				const double Target = Center <= Edge
					? Level[Index] - (Depth[Index] + (EdgeDepth - Depth[Index]) * SmoothStep(0.0, Edge, Center))
					: Level[Index] - EdgeDepth + (Center - Edge) * Params.BankSlope;
				Field.Set(Column, Row, static_cast<float>(std::min<double>(Field.At(Column, Row), Target)));
				if (OutFields)
				{
					const double DirLength = std::max(std::hypot(DirX[Index], DirY[Index]), 1e-9);
					OutFields->Banks.Set(Column, Row, static_cast<float>(Distance[Index]));
					OutFields->Levels.Set(Column, Row, static_cast<float>(Level[Index]));
					OutFields->DirX.Set(Column, Row, static_cast<float>(DirX[Index] / DirLength));
					OutFields->DirY.Set(Column, Row, static_cast<float>(DirY[Index] / DirLength));
					OutFields->HalfWidth.Set(Column, Row, static_cast<float>(Half[Index]));
				}
			}
		}
		return Paths;
	}

	void MergeEstuaries(FHeightfield& ShoreDistance, const FRiverFields& Fields, double SeaWater, double Tolerance)
	{
		const FHeightfield& Banks = Fields.Banks;
		const FHeightfield& Levels = Fields.Levels;
		if (ShoreDistance.GetColumns() != Banks.GetColumns() || ShoreDistance.GetRows() != Banks.GetRows()
			|| Levels.GetColumns() != Banks.GetColumns() || Levels.GetRows() != Banks.GetRows())
		{
			return;
		}
		for (int Row = 0; Row < Banks.GetRows(); ++Row)
		{
			for (int Column = 0; Column < Banks.GetColumns(); ++Column)
			{
				const double Bank = Banks.At(Column, Row);
				if (Bank < 1e3 && Levels.At(Column, Row) <= SeaWater + Tolerance)
				{
					ShoreDistance.Set(Column, Row, std::max(ShoreDistance.At(Column, Row), static_cast<float>(-Bank)));
				}
			}
		}
	}

	FTerrainMeshData BuildRiverSurface(const FRiverFields& Fields, double Reach, const FRiverBounds* Exclude, double ZOffset)
	{
		FTerrainMeshData Mesh;
		const FHeightfield& Banks = Fields.Banks;
		const int Columns = Banks.GetColumns();
		const int Rows = Banks.GetRows();
		if (Columns < 2 || Rows < 2)
		{
			return Mesh;
		}
		// Os quadrados da grade com algum canto perto da água; um vértice por ponto usado, na altura da água ali.
		std::vector<int32_t> VertexOf(static_cast<size_t>(Columns) * Rows, -1);
		const auto Use = [&](int Column, int Row)
		{
			int32_t& Index = VertexOf[static_cast<size_t>(Row) * Columns + Column];
			if (Index < 0)
			{
				Index = static_cast<int32_t>(Mesh.Vertices.size());
				FTerrainVertex Vertex;
				Vertex.X = Banks.GetOriginX() + Column * Banks.GetSpacing();
				Vertex.Y = Banks.GetOriginY() + Row * Banks.GetSpacing();
				Vertex.Z = Fields.Levels.At(Column, Row) + ZOffset;
				Vertex.U = Vertex.X;
				Vertex.V = Vertex.Y;
				Mesh.Vertices.push_back(Vertex);
			}
			return Index;
		};
		for (int Row = 0; Row + 1 < Rows; ++Row)
		{
			for (int Column = 0; Column + 1 < Columns; ++Column)
			{
				const float Nearest = std::min({Banks.At(Column, Row), Banks.At(Column + 1, Row), Banks.At(Column, Row + 1), Banks.At(Column + 1, Row + 1)});
				const float Lowest = std::min({Fields.Levels.At(Column, Row), Fields.Levels.At(Column + 1, Row), Fields.Levels.At(Column, Row + 1), Fields.Levels.At(Column + 1, Row + 1)});
				if (Nearest > Reach || Lowest < -1e3)
				{
					continue;
				}
				const double CX = Banks.GetOriginX() + (Column + 0.5) * Banks.GetSpacing();
				const double CY = Banks.GetOriginY() + (Row + 0.5) * Banks.GetSpacing();
				if (Exclude && Exclude->Contains(CX, CY))
				{
					continue;
				}
				// Na ordem da Unreal, como os quadrados do terreno (veja FTerrainMeshData::Triangles).
				const int32_t A = Use(Column, Row);
				const int32_t B = Use(Column + 1, Row);
				const int32_t C = Use(Column, Row + 1);
				const int32_t D = Use(Column + 1, Row + 1);
				Mesh.Triangles.insert(Mesh.Triangles.end(), {A, C, B, B, C, D});
			}
		}
		return Mesh;
	}
}
