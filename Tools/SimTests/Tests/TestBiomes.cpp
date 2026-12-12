#include <cmath>
#include <string>
#include <vector>

#include "TestHarness.h"

#include "Terrain/Biomes.h"

using namespace Terrain;

namespace
{
	const char* SampleBiomes = R"(
# um sítio de teste
ambiente Grama      canal canal=mato
ambiente MataCiliar ciliar distancia=60
ambiente CampoSujo  interior por=seco parte=0.2
ambiente Babacual   interior por=manchas parte=0.3 escala=300 semente=5
ambiente Capoeira   interior por=resto
camada Babacual arvore espaco=9 densidade=0.45,0.75 inclinacao=30 altura=4,1e9 manchas=150,0.42,0.58 deitar=0 semente=431
modelo Babacual/Babacu/SM_Babacu_Adult_01 3 0.85 1.15
modelo Babacual/Babacu/SM_Babacu_Young_01 2 0.8 1.2 sombra=0
camada Grama miuda espaco=0.9
modelo Comum/Grama/SM_Grama_Mancha_01 1 1 1.4
)";

	/** Um platô de 2 × 2 km: todo mato, o verdor variando em manchas, e um rio em y = 0 se pedido. */
	struct FPlateau
	{
		FHeightfield Field{201, 201, 10.0, -1000.0, -1000.0, 30.0f};
		FHeightfield Banks{201, 201, 10.0, -1000.0, -1000.0};
		std::vector<uint8_t> Classes;
		int Size = 256;
		FPlateau()
		{
			for (int Row = 0; Row < 201; ++Row)
			{
				for (int Column = 0; Column < 201; ++Column)
				{
					Banks.Set(Column, Row, static_cast<float>(std::abs(-1000.0 + Row * 10.0) - 10.0));
				}
			}
			Classes.resize(static_cast<size_t>(Size) * Size * 4);
			for (int Pixel = 0; Pixel < Size * Size; ++Pixel)
			{
				const int Row = Pixel / Size;
				const int Column = Pixel % Size;
				Classes[Pixel * 4 + 0] = 255;
				// verdor em ondas suaves, para ter pontos secos e verdes
				Classes[Pixel * 4 + 3] = static_cast<uint8_t>(127.5 + 120.0 * std::sin(Row * 0.05) * std::cos(Column * 0.07));
			}
		}
		FHabitatInputs Inputs(bool bRiver) const
		{
			FHabitatInputs In;
			In.Field = &Field;
			In.RiverBanks = bRiver ? &Banks : nullptr;
			In.Classes = &Classes;
			In.ClassSize = Size;
			In.MinX = -1000.0;
			In.MinY = -1000.0;
			In.Extent = 2000.0;
			return In;
		}
	};
}

OV_TEST(BiomesParseTheSiteFile)
{
	FBiomeSet Set;
	std::string Error;
	OV_CHECK(ParseBiomeSet(SampleBiomes, Set, &Error));
	OV_CHECK(Error.empty());
	OV_CHECK(Set.Habitats.size() == 5 && Set.Layers.size() == 2);
	OV_CHECK(Set.Habitats[1].Rule == EHabitatRule::Riparian && Set.Habitats[1].Distance == 60.0);
	OV_CHECK(Set.Habitats[3].Order == EInteriorOrder::Patches && Set.Habitats[3].Share == 0.3 && Set.Habitats[3].Seed == 5);
	const FVegetationLayer& Trees = Set.Layers[0];
	OV_CHECK(Trees.HabitatIndex == 3 && !Trees.bNearCamera && Trees.Scatter.Spacing == 9.0);
	OV_CHECK(Trees.Scatter.DensityHigh == 0.75 && Trees.Scatter.ClusterScale == 150.0 && Trees.Scatter.Seed == 431);
	OV_CHECK(Trees.Models.size() == 2 && Trees.Models[1].Weight == 2.0 && !Trees.Models[1].bCastShadow);
	OV_CHECK(Set.Layers[1].bNearCamera && Set.Layers[1].Models[0].Path == "Comum/Grama/SM_Grama_Mancha_01");
	// Erros que o arquivo pode ter, cada um com a linha.
	OV_CHECK(!ParseBiomeSet("camada Nada arvore\n", Set, &Error) && Error.find("linha 1") == 0);
	OV_CHECK(!ParseBiomeSet("ambiente A interior por=talvez\n", Set, &Error));
	OV_CHECK(!ParseBiomeSet("ambiente A ciliar distncia=60\n", Set, &Error) && Error.find("distncia") != std::string::npos);
	OV_CHECK(!ParseBiomeSet("ambiente A canal canal=mato\ncamada A miuda\n", Set, &Error));  // camada sem modelo
	// As estações: a camada só existe nos meses pedidos.
	OV_CHECK(ParseBiomeSet("ambiente A canal canal=mato\ncamada A arvore meses=8-10\nmodelo X 1 1 1\ncamada A arvore meses=1-7,11-12\nmodelo Y 1 1 1\n", Set, &Error));
	OV_CHECK(Set.Layers[0].Months == ((1u << 7) | (1u << 8) | (1u << 9)) && Set.Layers[1].Months == (0x0FFF & ~Set.Layers[0].Months));
	OV_CHECK(ParseBiomeSet(SampleBiomes, Set) && Set.Layers[0].Months == 0x0FFF);
	OV_CHECK(!ParseBiomeSet("ambiente A canal canal=mato\ncamada A arvore meses=10-8\nmodelo X 1 1 1\n", Set, &Error));
}

OV_TEST(BiomesSplitTheInteriorInTheAskedShares)
{
	FBiomeSet Set;
	OV_CHECK(ParseBiomeSet(SampleBiomes, Set));
	const FPlateau Plateau;
	const FHabitatMap Map = BuildHabitatMap(Set, Plateau.Inputs(false), 256);
	OV_CHECK(Map.Size == 256 && Map.Weights.size() == 5);
	const double Interior = Map.Total(2) + Map.Total(3) + Map.Total(4);
	OV_CHECK(std::abs(Interior - 256.0 * 256.0) < 256.0 * 256.0 * 0.01);  // sem rio, o mato todo é interior
	OV_CHECK(std::abs(Map.Total(2) / Interior - 0.2) < 0.02);
	OV_CHECK(std::abs(Map.Total(3) / Interior - 0.3) < 0.02);
	OV_CHECK(std::abs(Map.Total(4) / Interior - 0.5) < 0.02);
	// O campo sujo fica nos pontos mais secos: o verdor médio dele é bem menor que o da capoeira.
	double DrySum = 0.0, DryW = 0.0, RestSum = 0.0, RestW = 0.0;
	for (size_t Pixel = 0; Pixel < Map.Weights[2].size(); ++Pixel)
	{
		const double Lush = Plateau.Classes[Pixel * 4 + 3] / 255.0;
		DrySum += Lush * Map.Weights[2][Pixel];
		DryW += Map.Weights[2][Pixel];
		RestSum += Lush * Map.Weights[4][Pixel];
		RestW += Map.Weights[4][Pixel];
	}
	OV_CHECK(DrySum / DryW < RestSum / RestW - 0.2);
	// A grama (canal) cobre o mato todo, por cima dos ambientes.
	OV_CHECK(Map.Total(0) > 256.0 * 256.0 * 0.99);
	// A mesma entrada dá sempre o mesmo mapa.
	OV_CHECK(BuildHabitatMap(Set, Plateau.Inputs(false), 256).Weights == Map.Weights);
}

OV_TEST(BiomesPutTheRiparianForestAlongTheRiver)
{
	FBiomeSet Set;
	OV_CHECK(ParseBiomeSet(SampleBiomes, Set));
	const FPlateau Plateau;
	const FHabitatMap Map = BuildHabitatMap(Set, Plateau.Inputs(true), 256);
	const FDensityMap Ciliar = Map.Density(1);
	const FDensityMap Babacual = Map.Density(3);
	OV_CHECK(Ciliar.Sample(300.0, 20.0) > 0.95);     // 10 m da beira
	OV_CHECK(Ciliar.Sample(300.0, 0.0) < 0.01);      // no leito, nada
	OV_CHECK(Map.Density(0).Sample(300.0, 0.0) < 0.01);  // nem grama
	OV_CHECK(Ciliar.Sample(300.0, 400.0) < 0.01);    // longe do rio
	OV_CHECK(Babacual.Sample(300.0, 20.0) < 0.05);   // a mata ciliar tomou o mato da beira
	// As partes do interior continuam valendo, agora sobre o que a mata ciliar deixou.
	const double Interior = Map.Total(2) + Map.Total(3) + Map.Total(4);
	OV_CHECK(std::abs(Map.Total(3) / Interior - 0.3) < 0.02);
}

OV_TEST(BiomesFileOfAlcantaraIsValid)
{
	// O arquivo de dados do sítio, lido a partir deste teste (Tools/SimTests/Tests -> raiz do repositório).
	std::string Root = __FILE__;
	Root = Root.substr(0, Root.find("Tools/SimTests"));
	FBiomeSet Set;
	std::string Error;
	OV_CHECK(LoadBiomeSet(Root + "Data/Sites/Alcantara/biomas.txt", Set, &Error));
	if (!Error.empty())
	{
		std::printf("    %s\n", Error.c_str());
	}
	// Os ambientes que o roadmap combinou para Alcântara, e o babaçual com 30% do interior.
	for (const char* Name : {"Mangue", "Restinga", "MataCiliar", "Babacual", "Capoeira", "CampoSujo"})
	{
		OV_CHECK(Set.FindHabitat(Name) >= 0);
	}
	OV_CHECK(Set.FindHabitat("Babacual") >= 0 && Set.Habitats[Set.FindHabitat("Babacual")].Share == 0.3);
	double Shares = 0.0;
	for (const FHabitat& H : Set.Habitats)
	{
		Shares += H.Rule == EHabitatRule::Interior ? H.Share : 0.0;
	}
	OV_CHECK(Shares < 1.0);
}
