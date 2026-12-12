#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Tasks/Task.h"
#include "Terrain/Biomes.h"
#include "Terrain/Scatter.h"

#include <cstdint>
#include <vector>

#include "BaseVegetationActor.generated.h"

class UInstancedStaticMeshComponent;
class UStaticMesh;

/**
 * A vegetação do chão da base (M2.5, passo 4d). Onde cada planta nasce sai de Terrain::ScatterCell, em C++ puro: este
 * ator só escolhe que partes do chão gerar e entrega as plantas ao motor, como instâncias.
 *
 * São dois tipos de camada:
 *  - As miúdas (a grama, a vegetação rasteira da praia) só se veem de perto: a algumas centenas de metros, uma
 *    touceira de 30 cm cabe num ou dois pixels, e a textura do chão faz o papel dela. Cobrir os 25 km² do mapa daria
 *    dezenas de milhões delas, então o chão é dividido em blocos de 100 m, e só os blocos perto da câmera as têm. Os que
 *    saem do alcance são descartados, e os que entram são gerados em segundo plano. Como o sorteio depende só da
 *    posição (veja Scatter.h), um bloco que volta nasce igual.
 *  - As árvores se veem de longe, até no modo mapa, e são bem menos numerosas: são espalhadas no mapa inteiro de uma vez,
 *    em segundo plano, ao abrir o jogo.
 */
UCLASS()
class ORBITALVENTURES_API ABaseVegetationActor : public AActor
{
	GENERATED_BODY()

public:
	ABaseVegetationActor();

	/**
	 * Prepara a vegetação: o relevo já preparado do chão, a altura do mar (m), os ambientes e as camadas do sítio (do
	 * biomas.txt, Terrain::LoadBiomeSet), o mapa de ambientes (Terrain::BuildHabitatMap) e as áreas sem planta (o pátio
	 * da plataforma). Falso se faltar um modelo.
	 */
	bool Setup(const Terrain::FHeightfield& Field, double SeaLevel, const Terrain::FBiomeSet& Biomes,
		const Terrain::FHabitatMap& Habitats, const TArray<FBox2D>& Exclusions, int32 Month = -1);

	/**
	 * A estação: só as camadas do mês (0 = janeiro; −1 = todas) ficam no mapa. Se a troca muda as árvores (o ipê florido
	 * de agosto a outubro), elas são sorteadas de novo em segundo plano e trocadas quando ficam prontas.
	 */
	void SetMonth(int32 Month);

	virtual void Tick(float DeltaSeconds) override;

	/** Quantas plantas estão no mundo agora. */
	int64 GetInstanceCount() const { return InstanceCount; }

private:
	/** Uma camada e de onde ela lê o mapa: o ambiente (o índice no mapa de ambientes) e se é das miúdas, geradas só perto da câmera. */
	struct FLayerSetup
	{
		Terrain::FScatterLayer Layer;
		int32 Channel = 0;
		bool bNearCamera = true;
		uint16 Months = 0x0FFF; // os meses em que a camada existe (bit 0 = janeiro)
	};

	/** Os dados de que as tarefas em segundo plano precisam: só leitura, divididos entre elas. */
	struct FScatterData
	{
		Terrain::FHeightfield Field;
		std::vector<Terrain::FDensityMap> Densities;  // um por ambiente
		int32 Month = -1;  // o mês das camadas (−1: todas)
		double SeaLevel = 0.0;
		std::vector<Terrain::FTerrainRect> NearExclusions;  // as miúdas: o pátio e uma margem curta
		std::vector<Terrain::FTerrainRect> TreeExclusions;  // as árvores: uma margem maior, que deixa a plataforma à vista
		std::vector<FLayerSetup> Layers;
		int32 MeshCount = 0;
	};

	/** As transformações (cm, relativas ao ator) num bloco, por modelo e grupo de distância: Mesh × FadeGroups + Group. */
	using FCellTransforms = TArray<TArray<FTransform>>;

	struct FCell
	{
		TArray<TObjectPtr<UInstancedStaticMeshComponent>> Components;
		UE::Tasks::TTask<FCellTransforms> Task;
		bool bBuilt = false;
	};

	/** Gera as plantas de um quadrado (m) para as camadas de um tipo, como em FCellTransforms (com FadeGroups grupos). */
	static FCellTransforms ScatterSquare(const FScatterData& Data, bool bNearCamera, double MinX, double MinY, double Size, int32 FadeGroups);

	/** Os blocos que deveriam existir para a câmera em Eye (cm): os que têm algum ponto a menos do alcance. */
	void UpdateCells(const FVector& Eye);
	void LaunchCell(const FIntPoint& Key);
	void BuildCell(FCell& Cell, const FCellTransforms& Transforms);
	void DropCell(FCell& Cell);
	double DistanceToCell(const FVector& EyeMeters, const FIntPoint& Key) const;
	UInstancedStaticMeshComponent* MakeComponent(int32 Mesh, const TArray<FTransform>& Transforms);

	/** As árvores do mapa inteiro, quando as tarefas terminam (troca as da estação anterior). */
	void BuildTrees();
	/** Lança as tarefas das árvores do mapa inteiro, com os dados atuais. */
	void LaunchTrees();
	/** O conjunto de camadas de árvore ativas no mês (um bit por camada), para saber se a troca muda alguma coisa. */
	uint64 ActiveTreeLayers(int32 Month) const;

	TSharedPtr<const FScatterData> Data;
	TMap<FIntPoint, FCell> Cells;
	TArray<UE::Tasks::TTask<FCellTransforms>> TreeTasks;
	bool bTreesBuilt = false;
	int32 TreeMonth = -1;  // o mês do último sorteio das árvores
	UPROPERTY()
	TArray<TObjectPtr<UInstancedStaticMeshComponent>> TreeComponents;
	double TreeStartTime = 0.0;

	UPROPERTY()
	TArray<TObjectPtr<UStaticMesh>> Meshes;

	TArray<bool> CastsShadow;
	int64 InstanceCount = 0;
	bool bFirstFill = true;
};
