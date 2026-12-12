#include "Terrain/Biomes.h"

#include <algorithm>
#include <cmath>
#include <fstream>
#include <map>
#include <sstream>
#include <utility>

#include "TerrainNoise.h"

namespace Terrain
{
	namespace
	{
		/** As chaves de uma linha (chave=valor) e as palavras soltas, na ordem. */
		struct FLine
		{
			std::vector<std::string> Words;
			std::map<std::string, std::string> Keys;
		};

		FLine Split(const std::string& Text)
		{
			FLine Line;
			std::istringstream Stream(Text);
			std::string Token;
			while (Stream >> Token)
			{
				const size_t Equal = Token.find('=');
				if (Equal == std::string::npos)
				{
					Line.Words.push_back(Token);
				}
				else
				{
					Line.Keys[Token.substr(0, Equal)] = Token.substr(Equal + 1);
				}
			}
			return Line;
		}

		/** Os números de "a,b,c". Falso se algum não for número. */
		bool Numbers(const std::string& Text, std::vector<double>& Out)
		{
			Out.clear();
			std::stringstream Stream(Text);
			std::string Part;
			while (std::getline(Stream, Part, ','))
			{
				char* End = nullptr;
				const double Value = std::strtod(Part.c_str(), &End);
				if (Part.empty() || *End != '\0')
				{
					return false;
				}
				Out.push_back(Value);
			}
			return !Out.empty();
		}

		bool Fail(std::string* Error, int LineNumber, const std::string& Why)
		{
			if (Error)
			{
				*Error = "linha " + std::to_string(LineNumber) + ": " + Why;
			}
			return false;
		}
	}

	int FBiomeSet::FindHabitat(const std::string& Name) const
	{
		for (size_t Index = 0; Index < Habitats.size(); ++Index)
		{
			if (Habitats[Index].Name == Name)
			{
				return static_cast<int>(Index);
			}
		}
		return -1;
	}

	bool ParseBiomeSet(const std::string& Text, FBiomeSet& Out, std::string* Error)
	{
		Out = FBiomeSet();
		std::istringstream Stream(Text);
		std::string Raw;
		int LineNumber = 0;
		while (std::getline(Stream, Raw))
		{
			++LineNumber;
			const size_t Comment = Raw.find('#');
			if (Comment != std::string::npos)
			{
				Raw.erase(Comment);
			}
			const FLine Line = Split(Raw);
			if (Line.Words.empty())
			{
				continue;
			}
			// Cada chave lida sai da lista; uma que sobrar é um erro de digitação.
			std::map<std::string, std::string> Keys = Line.Keys;
			std::vector<double> V;
			auto Take = [&Keys](const char* Key, std::string& Value)
			{
				const auto Found = Keys.find(Key);
				if (Found == Keys.end())
				{
					return false;
				}
				Value = Found->second;
				Keys.erase(Found);
				return true;
			};
			std::string Value;
			const std::string& Kind = Line.Words[0];
			if (Kind == "ambiente")
			{
				if (Line.Words.size() != 3)
				{
					return Fail(Error, LineNumber, "ambiente <Nome> <regra>");
				}
				FHabitat H;
				H.Name = Line.Words[1];
				if (Out.FindHabitat(H.Name) >= 0)
				{
					return Fail(Error, LineNumber, "ambiente repetido: " + H.Name);
				}
				const std::string& Rule = Line.Words[2];
				static const std::map<std::string, EHabitatRule> Rules = {{"canal", EHabitatRule::Channel},
					{"mangue", EHabitatRule::Mangrove}, {"restinga", EHabitatRule::Restinga}, {"ciliar", EHabitatRule::Riparian},
					{"borda", EHabitatRule::ClearingEdge}, {"interior", EHabitatRule::Interior}};
				const auto FoundRule = Rules.find(Rule);
				if (FoundRule == Rules.end())
				{
					return Fail(Error, LineNumber, "regra desconhecida: " + Rule);
				}
				H.Rule = FoundRule->second;
				if (Take("canal", Value))
				{
					H.Channel = Value == "mato" ? 0 : Value == "areia" ? 1 : Value == "terra" ? 2 : -1;
					if (H.Channel < 0)
					{
						return Fail(Error, LineNumber, "canal desconhecido: " + Value);
					}
				}
				const std::pair<const char*, double*> NumberKeys[] = {{"altura", &H.Height}, {"alcance", &H.Reach},
					{"distancia", &H.Distance}, {"parte", &H.Share}, {"escala", &H.Scale}};
				for (const auto& [Key, Target] : NumberKeys)
				{
					if (Take(Key, Value))
					{
						if (!Numbers(Value, V))
						{
							return Fail(Error, LineNumber, std::string("número inválido em ") + Key);
						}
						*Target = V[0];
					}
				}
				if (Take("semente", Value))
				{
					H.Seed = static_cast<uint32_t>(std::strtoul(Value.c_str(), nullptr, 10));
				}
				if (Take("por", Value))
				{
					static const std::map<std::string, EInteriorOrder> Orders = {{"seco", EInteriorOrder::Dry},
						{"verde", EInteriorOrder::Green}, {"manchas", EInteriorOrder::Patches}, {"resto", EInteriorOrder::Rest}};
					const auto FoundOrder = Orders.find(Value);
					if (FoundOrder == Orders.end())
					{
						return Fail(Error, LineNumber, "por desconhecido: " + Value);
					}
					H.Order = FoundOrder->second;
				}
				if (!Keys.empty())
				{
					return Fail(Error, LineNumber, "chave desconhecida: " + Keys.begin()->first);
				}
				Out.Habitats.push_back(H);
			}
			else if (Kind == "camada")
			{
				if (Line.Words.size() != 3 || (Line.Words[2] != "arvore" && Line.Words[2] != "miuda"))
				{
					return Fail(Error, LineNumber, "camada <Ambiente> <arvore|miuda>");
				}
				FVegetationLayer L;
				L.Habitat = Line.Words[1];
				L.HabitatIndex = Out.FindHabitat(L.Habitat);
				if (L.HabitatIndex < 0)
				{
					return Fail(Error, LineNumber, "ambiente não declarado antes: " + L.Habitat);
				}
				L.bNearCamera = Line.Words[2] == "miuda";
				FScatterLayer& S = L.Scatter;
				auto Read = [&](const char* Key, size_t Count) -> int
				{
					if (!Take(Key, Value))
					{
						return 0;
					}
					return Numbers(Value, V) && V.size() == Count ? 1 : -1;
				};
				int R = 0;
				if ((R = Read("espaco", 1)) < 0) return Fail(Error, LineNumber, "espaco=<m>");
				if (R > 0) S.Spacing = V[0];
				if ((R = Read("densidade", 2)) < 0) return Fail(Error, LineNumber, "densidade=<baixa>,<alta>");
				if (R > 0) { S.DensityLow = V[0]; S.DensityHigh = V[1]; }
				if ((R = Read("inclinacao", 1)) < 0) return Fail(Error, LineNumber, "inclinacao=<graus>");
				if (R > 0) S.MaxSlope = V[0];
				if ((R = Read("altura", 2)) < 0) return Fail(Error, LineNumber, "altura=<mín>,<máx>");
				if (R > 0) { S.MinAboveSea = V[0]; S.MaxAboveSea = V[1]; }
				if ((R = Read("manchas", 3)) < 0) return Fail(Error, LineNumber, "manchas=<escala>,<baixa>,<alta>");
				if (R > 0) { S.ClusterScale = V[0]; S.ClusterLow = V[1]; S.ClusterHigh = V[2]; }
				if ((R = Read("deitar", 1)) < 0) return Fail(Error, LineNumber, "deitar=<0 a 1>");
				if (R > 0) S.SlopeAlign = V[0];
				if (Take("semente", Value))
				{
					S.Seed = static_cast<uint32_t>(std::strtoul(Value.c_str(), nullptr, 10));
				}
				if (Take("meses", Value))
				{
					// Faixas separadas por vírgula: 8-10 ou 1-7,11-12.
					L.Months = 0;
					std::stringstream Ranges(Value);
					std::string Range;
					while (std::getline(Ranges, Range, ','))
					{
						int First = 0, Last = 0;
						const size_t Dash = Range.find('-');
						First = std::atoi(Range.substr(0, Dash).c_str());
						Last = Dash == std::string::npos ? First : std::atoi(Range.substr(Dash + 1).c_str());
						if (First < 1 || Last > 12 || First > Last)
						{
							return Fail(Error, LineNumber, "meses=<1 a 12>, como 8-10 ou 1-7,11-12");
						}
						for (int Month = First; Month <= Last; ++Month)
						{
							L.Months |= static_cast<uint16_t>(1u << (Month - 1));
						}
					}
				}
				if (!Keys.empty())
				{
					return Fail(Error, LineNumber, "chave desconhecida: " + Keys.begin()->first);
				}
				Out.Layers.push_back(L);
			}
			else if (Kind == "modelo")
			{
				if (Out.Layers.empty())
				{
					return Fail(Error, LineNumber, "modelo antes de qualquer camada");
				}
				if (Line.Words.size() != 5)
				{
					return Fail(Error, LineNumber, "modelo <caminho> <peso> <escala mín> <escala máx>");
				}
				FVegetationModel M;
				M.Path = Line.Words[1];
				if (!Numbers(Line.Words[2], V)) return Fail(Error, LineNumber, "peso inválido");
				M.Weight = V[0];
				if (!Numbers(Line.Words[3], V)) return Fail(Error, LineNumber, "escala mínima inválida");
				M.MinScale = V[0];
				if (!Numbers(Line.Words[4], V)) return Fail(Error, LineNumber, "escala máxima inválida");
				M.MaxScale = V[0];
				if (Take("sombra", Value))
				{
					M.bCastShadow = Value != "0";
				}
				if (!Keys.empty())
				{
					return Fail(Error, LineNumber, "chave desconhecida: " + Keys.begin()->first);
				}
				Out.Layers.back().Models.push_back(M);
			}
			else
			{
				return Fail(Error, LineNumber, "declaração desconhecida: " + Kind);
			}
		}
		for (const FVegetationLayer& L : Out.Layers)
		{
			if (L.Models.empty())
			{
				return Fail(Error, LineNumber, "camada sem modelo em " + L.Habitat);
			}
		}
		return true;
	}

	bool LoadBiomeSet(const std::string& Path, FBiomeSet& Out, std::string* Error)
	{
		std::ifstream File(Path);
		if (!File)
		{
			if (Error)
			{
				*Error = "nao abriu " + Path;
			}
			return false;
		}
		std::stringstream Text;
		Text << File.rdbuf();
		return ParseBiomeSet(Text.str(), Out, Error);
	}

	FDensityMap FHabitatMap::Density(int Habitat) const
	{
		if (Habitat < 0 || Habitat >= static_cast<int>(Weights.size()))
		{
			return FDensityMap();
		}
		std::vector<float> Values(Weights[Habitat].size());
		for (size_t Pixel = 0; Pixel < Values.size(); ++Pixel)
		{
			Values[Pixel] = Weights[Habitat][Pixel] / 255.0f;
		}
		return FDensityMap(std::move(Values), Size, MinX, MinY, Extent);
	}

	double FHabitatMap::Total(int Habitat) const
	{
		double Sum = 0.0;
		if (Habitat >= 0 && Habitat < static_cast<int>(Weights.size()))
		{
			for (uint8_t W : Weights[Habitat])
			{
				Sum += W / 255.0;
			}
		}
		return Sum;
	}

	FHabitatMap BuildHabitatMap(const FBiomeSet& Biomes, const FHabitatInputs& In, int Size, const FRowRunner& RunRows)
	{
		FHabitatMap Map;
		if (Size <= 0 || !In.Field || In.Field->IsEmpty() || !In.Classes || In.ClassSize <= 0)
		{
			return Map;
		}
		Map.Size = Size;
		Map.MinX = In.MinX;
		Map.MinY = In.MinY;
		Map.Extent = In.Extent;
		const size_t Pixels = static_cast<size_t>(Size) * Size;
		const size_t Count = Biomes.Habitats.size();
		std::vector<std::vector<float>> W(Count, std::vector<float>(Pixels, 0.0f));
		std::vector<float> Interior(Pixels, 0.0f);
		std::vector<float> Lush(Pixels, 1.0f);
		FDensityMap Channels[4];
		for (int Channel = 0; Channel < 4; ++Channel)
		{
			Channels[Channel] = FDensityMap::FromRgba(*In.Classes, In.ClassSize, Channel, In.MinX, In.MinY, In.Extent);
		}
		const auto Run = [&RunRows, Size](const std::function<void(int)>& Body)
		{
			if (RunRows)
			{
				RunRows(Size, Body);
			}
			else
			{
				for (int Row = 0; Row < Size; ++Row)
				{
					Body(Row);
				}
			}
		};
		// A posição de um pixel, na orientação do mapa de tipos (a linha anda com o X ao contrário).
		const auto PixelX = [&In, Size](int Row) { return In.MinX + (1.0 - (Row + 0.5) / Size) * In.Extent; };
		const auto PixelY = [&In, Size](int Column) { return In.MinY + (Column + 0.5) / Size * In.Extent; };

		// 1. Os ambientes de regra própria, na ordem do arquivo. O mangue, a mata ciliar e a borda das clareiras tomam o
		//    mato que ainda está livre; o que sobra é o interior.
		Run([&](int Row)
		{
			const double X = PixelX(Row);
			for (int Column = 0; Column < Size; ++Column)
			{
				const double Y = PixelY(Column);
				const size_t Pixel = static_cast<size_t>(Row) * Size + Column;
				const double M = Channels[0].Sample(X, Y);
				const double A = Channels[1].Sample(X, Y);
				const double T = Channels[2].Sample(X, Y);
				const double Above = In.Field->Sample(X, Y) - In.WaterLevel;
				const double Inland = In.Shore && !In.Shore->IsEmpty() ? -In.Shore->Sample(X, Y) : 1e9;
				const double Bank = In.RiverBanks && In.RiverBanks->Contains(X, Y) ? In.RiverBanks->Sample(X, Y) : 1e9;
				Lush[Pixel] = static_cast<float>(Channels[3].Sample(X, Y));
				// Nada nasce no leito dos rios nem na margem que fica sob a água (até 2 m além da beira, veja
				// Terrain::FRiverCarve::Margin): o mapa de ambientes tem uns 5 m por pixel, e o mato das margens vazava
				// para dentro de um córrego estreito, com árvores atravessando a água.
				const double Land = SmoothStep(2.0, 5.0, Bank);
				double FreeMato = M * Land;
				for (size_t H = 0; H < Count; ++H)
				{
					const FHabitat& Habitat = Biomes.Habitats[H];
					double Value = 0.0;
					switch (Habitat.Rule)
					{
					case EHabitatRule::Channel:
						Value = Channels[Habitat.Channel].Sample(X, Y) * Land;
						break;
					case EHabitatRule::Mangrove:
						Value = std::min(FreeMato, M * (1.0 - SmoothStep(0.6 * Habitat.Height, Habitat.Height, Above))
							* (1.0 - SmoothStep(0.6 * Habitat.Reach, Habitat.Reach, std::min(Inland, Bank))));
						FreeMato -= Value;
						break;
					case EHabitatRule::Restinga:
						// só em terra: a areia do fundo do mar não é restinga
						Value = A * Land * (1.0 - SmoothStep(0.7 * Habitat.Height, Habitat.Height, Above))
							* (1.0 - SmoothStep(0.6 * Habitat.Reach, Habitat.Reach, Inland)) * SmoothStep(0.0, 5.0, Inland);
						break;
					case EHabitatRule::Riparian:
						Value = std::min(FreeMato, M * (1.0 - SmoothStep(0.5 * Habitat.Distance, Habitat.Distance, Bank)));
						FreeMato -= Value;
						break;
					case EHabitatRule::ClearingEdge:
						// onde a terra das clareiras se mistura ao mato: nem no miolo da clareira, nem na mata fechada
						Value = std::min(FreeMato, SmoothStep(0.08, 0.25, T) * (1.0 - SmoothStep(0.55, 0.8, T)));
						FreeMato -= Value;
						break;
					case EHabitatRule::Interior:
						break;
					}
					W[H][Pixel] = static_cast<float>(std::clamp(Value, 0.0, 1.0));
				}
				Interior[Pixel] = static_cast<float>(std::max(FreeMato, 0.0));
			}
		});

		// 2. O interior, dividido na ordem do arquivo: cada ambiente pega, do que ainda está livre, os pontos de maior
		//    "chave" (o mais seco, o mais verde, o ruído mais alto) até somar a parte dele do interior inteiro. O limiar
		//    sai da soma ordenada; a troca entre um e outro é uma curva suave em volta dele.
		double InteriorTotal = 0.0;
		for (float I : Interior)
		{
			InteriorTotal += I;
		}
		std::vector<float> Free(Pixels, 1.0f);
		std::vector<float> Key(Pixels, 0.0f);
		for (size_t H = 0; H < Count; ++H)
		{
			const FHabitat& Habitat = Biomes.Habitats[H];
			if (Habitat.Rule != EHabitatRule::Interior)
			{
				continue;
			}
			if (Habitat.Order == EInteriorOrder::Rest)
			{
				for (size_t Pixel = 0; Pixel < Pixels; ++Pixel)
				{
					W[H][Pixel] = Interior[Pixel] * Free[Pixel];
				}
				std::fill(Free.begin(), Free.end(), 0.0f);
				continue;
			}
			Run([&](int Row)
			{
				const double X = PixelX(Row);
				for (int Column = 0; Column < Size; ++Column)
				{
					const size_t Pixel = static_cast<size_t>(Row) * Size + Column;
					Key[Pixel] = Habitat.Order == EInteriorOrder::Dry ? -Lush[Pixel]
						: Habitat.Order == EInteriorOrder::Green ? Lush[Pixel]
						: static_cast<float>(Fbm(X, PixelY(Column), Habitat.Scale, Habitat.Seed));
				}
			});
			std::vector<std::pair<float, float>> Sorted;
			Sorted.reserve(Pixels);
			for (size_t Pixel = 0; Pixel < Pixels; ++Pixel)
			{
				const float Mass = Interior[Pixel] * Free[Pixel];
				if (Mass > 0.0f)
				{
					Sorted.emplace_back(Key[Pixel], Mass);
				}
			}
			if (Sorted.empty())
			{
				continue;
			}
			std::sort(Sorted.begin(), Sorted.end(), [](const auto& A, const auto& B) { return A.first > B.first; });
			const double Target = Habitat.Share * InteriorTotal;
			double Sum = 0.0;
			float Threshold = Sorted.back().first;
			for (const auto& [K, Mass] : Sorted)
			{
				Sum += Mass;
				if (Sum >= Target)
				{
					Threshold = K;
					break;
				}
			}
			// A largura da troca: 2% da faixa de chaves, para a borda andar uns poucos metros, e não ser um degrau. Se a
			// chave não varia (o mapa da foto tem o verdor cheio em todo ponto), o ambiente pega a parte dele por igual.
			const float Range = Sorted.front().first - Sorted.back().first;
			const float Width = 0.02f * Range;
			double FreeMass = 0.0;
			for (const auto& Entry : Sorted)
			{
				FreeMass += Entry.second;
			}
			const float Even = static_cast<float>(std::clamp(Target / std::max(FreeMass, 1e-9), 0.0, 1.0));
			for (size_t Pixel = 0; Pixel < Pixels; ++Pixel)
			{
				const float Take = Range < 1e-4f ? Even
					: static_cast<float>(SmoothStep(Threshold - Width, Threshold + Width, Key[Pixel]));
				W[H][Pixel] = Interior[Pixel] * Free[Pixel] * Take;
				Free[Pixel] *= 1.0f - Take;
			}
		}

		Map.Weights.assign(Count, std::vector<uint8_t>(Pixels, 0));
		for (size_t H = 0; H < Count; ++H)
		{
			for (size_t Pixel = 0; Pixel < Pixels; ++Pixel)
			{
				Map.Weights[H][Pixel] = static_cast<uint8_t>(std::lround(255.0f * std::clamp(W[H][Pixel], 0.0f, 1.0f)));
			}
		}
		return Map;
	}
}
