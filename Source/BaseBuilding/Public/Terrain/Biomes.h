#pragma once

#include <cstdint>
#include <functional>
#include <string>
#include <vector>

#include "Terrain/BaseBuildingApi.h"
#include "Terrain/GroundRules.h"
#include "Terrain/Heightfield.h"
#include "Terrain/Scatter.h"

// O gerador de biomas: decide o ambiente de cada ponto do chão da base (mangue, mata ciliar, babaçual, capoeira...) e
// as camadas de vegetação de cada ambiente. O código só conhece regras gerais, as mesmas para qualquer sítio do globo;
// o que cada sítio tem (os ambientes, em que ordem, com que medidas, e as espécies de cada um) vem de um arquivo de
// dados, Data/Sites/<sítio>/biomas.txt. Um sítio novo pede um arquivo novo, e não código novo.
//
// O formato, uma declaração por linha, com # para comentários:
//   ambiente <Nome> <regra> [chave=valor ...]
//   camada <Ambiente> <arvore|miuda> [chave=valor ...]
//   modelo <caminho em /Game/Environment, sem extensão> <peso> <escala mínima> <escala máxima> [sombra=0]
// Cada modelo pertence à última camada declarada. As regras e as chaves estão em EHabitatRule e FVegetationLayer.
namespace Terrain
{
	/**
	 * A regra que diz onde um ambiente fica. Todas leem o mapa de tipos de chão (mato, areia, terra e o verdor, de
	 * Terrain::BuildRuleGroundMaps), o relevo, a distância à costa e a distância à beira dos rios.
	 */
	enum class EHabitatRule
	{
		Channel,      // "canal": um canal do mapa de tipos, como está (canal=mato|areia|terra): a grama, a praia
		Mangrove,     // "mangue": mato baixo (até altura=m sobre a água) perto de água abrigada (alcance=m de um rio ou da costa)
		Restinga,     // "restinga": areia baixa (até altura=m) perto da costa (até alcance=m terra adentro)
		Riparian,     // "ciliar": mato até distancia=m da beira de um rio
		ClearingEdge, // "borda": a borda das clareiras, onde a terra se mistura ao mato (onde nasce a vegetação que coloniza)
		Interior,     // "interior": o mato que sobra, dividido entre os ambientes "interior" na ordem do arquivo
	};

	/**
	 * Como um ambiente "interior" pega a parte dele (parte=, a fração do interior): os pontos mais secos (por=seco, pelo
	 * verdor), os mais verdes (por=verde) ou manchas de um ruído (por=manchas, com escala= m e semente=). O último
	 * ambiente "interior" pode ser por=resto, e fica com o que sobrou.
	 */
	enum class EInteriorOrder
	{
		Dry,
		Green,
		Patches,
		Rest,
	};

	struct FHabitat
	{
		std::string Name;
		EHabitatRule Rule = EHabitatRule::Interior;
		int Channel = 0;              // canal: 0 mato, 1 areia, 2 terra
		double Height = 0.0;          // altura: m sobre a água (mangue, restinga)
		double Reach = 0.0;           // alcance: m (mangue: da água abrigada; restinga: da costa)
		double Distance = 0.0;        // distancia: m da beira do rio (ciliar)
		EInteriorOrder Order = EInteriorOrder::Rest;
		double Share = 0.0;           // parte: fração do interior
		double Scale = 300.0;         // escala: m das manchas (por=manchas)
		uint32_t Seed = 1;            // semente
	};

	/** Um modelo de uma camada: o caminho do asset, a chance relativa de ser escolhido e a faixa de escala. */
	struct FVegetationModel
	{
		std::string Path;
		double Weight = 1.0;
		double MinScale = 1.0;
		double MaxScale = 1.0;
		bool bCastShadow = true;
	};

	/**
	 * Uma camada: as regras de espalhamento de Terrain::FScatterLayer (sem os modelos, que ficam em Models) sobre o
	 * mapa de um ambiente. As chaves do arquivo: espaco= m entre os candidatos, densidade=baixa,alta, inclinacao= graus
	 * máximos, altura=mín,máx m sobre o mar, manchas=escala,baixa,alta, deitar= de 0 (em pé) a 1 (deitada na encosta),
	 * semente= e meses= (como 8-10 ou 1-7,11-12; sem ela, o ano todo). "miuda" quer dizer gerada só perto da câmera; "arvore", no mapa inteiro.
	 */
	struct FVegetationLayer
	{
		std::string Habitat;
		int HabitatIndex = -1;
		bool bNearCamera = false;
		/** Os meses em que a camada existe, um bit por mês (bit 0 = janeiro): o ipê florido só na estiagem. meses=8-10. */
		uint16_t Months = 0x0FFF;
		FScatterLayer Scatter;
		std::vector<FVegetationModel> Models;
	};

	struct BASEBUILDING_API FBiomeSet
	{
		std::vector<FHabitat> Habitats;
		std::vector<FVegetationLayer> Layers;

		/** O índice do ambiente com esse nome, ou −1. */
		int FindHabitat(const std::string& Name) const;
	};

	/** Lê o texto de um biomas.txt. Falso, com o motivo em Error, se uma linha não fizer sentido. */
	BASEBUILDING_API bool ParseBiomeSet(const std::string& Text, FBiomeSet& Out, std::string* Error = nullptr);

	/** Lê um biomas.txt do disco. */
	BASEBUILDING_API bool LoadBiomeSet(const std::string& Path, FBiomeSet& Out, std::string* Error = nullptr);

	/** O que o gerador lê do terreno. Shore e RiverBanks podem faltar (nullptr): sem costa, sem rio. */
	struct FHabitatInputs
	{
		const FHeightfield* Field = nullptr;
		const FHeightfield* Shore = nullptr;        // distância à costa, positiva no mar
		const FHeightfield* RiverBanks = nullptr;   // distância à beira dos rios, negativa na água
		double WaterLevel = 0.0;                    // a altura da água (m)
		const std::vector<uint8_t>* Classes = nullptr;  // o mapa de tipos RGBA (mato, areia, terra, verdor)
		int ClassSize = 0;
		double MinX = 0.0;                          // o quadrado que o mapa de tipos (e o de ambientes) cobre
		double MinY = 0.0;
		double Extent = 1.0;
	};

	/** O peso de cada ambiente em cada ponto (0 a 255), na orientação do mapa de tipos (veja Terrain::FDensityMap). */
	struct BASEBUILDING_API FHabitatMap
	{
		int Size = 0;
		double MinX = 0.0;
		double MinY = 0.0;
		double Extent = 1.0;
		std::vector<std::vector<uint8_t>> Weights;  // um por ambiente, Size × Size

		/** O mapa de um ambiente, como a vegetação lê. */
		FDensityMap Density(int Habitat) const;
		/** A soma dos pesos de um ambiente, em pixels inteiros (para medir as partes). */
		double Total(int Habitat) const;
	};

	/**
	 * Os ambientes de cada ponto, Size × Size pixels. Os ambientes de regra própria (mangue, restinga, ciliar, borda)
	 * tomam o mato antes; o que sobra é o interior, dividido entre os ambientes "interior" para cada um ficar com a parte
	 * pedida do total. A troca entre eles é suave, em poucos metros. RunRows, se dado, roda as linhas em paralelo.
	 */
	BASEBUILDING_API FHabitatMap BuildHabitatMap(const FBiomeSet& Biomes, const FHabitatInputs& Inputs, int Size,
		const FRowRunner& RunRows = nullptr);
}
