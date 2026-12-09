#include "BaseVegetationActor.h"

#include "Camera/PlayerCameraManager.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Flight/FlightSimulationSubsystem.h"
#include "GameFramework/PlayerController.h"
#include "Algo/AllOf.h"
#include "HAL/PlatformTime.h"
#include "Misc/Paths.h"

namespace
{
	constexpr double VegetationCellSize = 100.0;   // m de lado de cada bloco das miúdas
	constexpr double VegetationRange = 300.0;      // m da câmera até onde há grama (a 300 m, uma touceira ocupa 1 ou 2 pixels)
	constexpr double VegetationDropMargin = 50.0;  // m além do alcance antes de descartar um bloco: a câmera que oscila não o refaz
	constexpr int32 VegetationMaxPending = 12;     // blocos sendo gerados ao mesmo tempo, em segundo plano
	constexpr int32 VegetationBuildsPerFrame = 2;  // blocos prontos entregues ao motor por quadro (cada um, uns milhares de instâncias)
	constexpr double VegetationPadMargin = 4.0;    // m em volta do pátio sem planta miúda
	constexpr double VegetationTreeMargin = 40.0;  // m em volta do pátio sem árvore
	constexpr double VegetationTreeChunk = 500.0;  // m de lado de cada tarefa das árvores
	// A grama rareia com a distância, em vez de acabar de uma vez na borda do alcance (que mostrava a escada dos blocos):
	// as plantas de cada bloco se dividem em grupos sorteados, e cada grupo some a uma distância. Até a metade do alcance
	// estão todas; na borda, nenhuma. A distância é medida planta a planta, na placa de vídeo.
	constexpr int32 VegetationFadeGroups = 4;
	constexpr double VegetationFullDensity = 0.5;  // fração do alcance até onde não falta planta

	constexpr int32 ChannelMato = 0;
	constexpr int32 ChannelAreia = 1;

	/** Um modelo da vegetação: o asset (em /Game/Environment) e se ele projeta sombra. */
	struct FVegetationMesh
	{
		FString Path;
		bool bCastShadow = true;
	};

	/** Monta a lista de modelos e as camadas, que apontam para os modelos pelo índice na lista. */
	class FVegetationCatalog
	{
	public:
		TArray<FVegetationMesh> Meshes;

		/** O índice de um modelo, como "Comum/Grama/SM_Grama_Tufo_01", acrescentado à lista na primeira vez. */
		int Mesh(const TCHAR* Name)
		{
			const FString Base = FPaths::GetBaseFilename(Name);
			const FString Path = FString::Printf(TEXT("/Game/Environment/%s.%s"), Name, *Base);
			const int32 Found = Meshes.IndexOfByPredicate([&Path](const FVegetationMesh& M) { return M.Path == Path; });
			return Found != INDEX_NONE ? Found : Meshes.Add({Path, true});
		}
	};

	/**
	 * As camadas, por bioma (veja a seção Cenário do contrato de modelagem). O mapa de tipos de chão só sabe mato, areia e
	 * terra; o bioma sai disso e da altura acima do mar:
	 *  - Comum: a grama, onde há mato. O gramado (manchas de 1 e 1,5 m, a cada 0,9 m) fecha o chão onde o mapa é bem
	 *    verde; as touceiras, mais esparsas, entram antes, nas bordas do verde.
	 *  - Babaçual: os babaçus, no mato acima da faixa do mangue, em manchas de uns 150 m, com clareiras entre elas.
	 *  - Manguezal: as três árvores do mangue e as raízes da siriúba, no mato rente à água (até 4 m acima do mar).
	 *  - Restinga: na areia baixa da costa (até 15 m acima do mar). A salsa-da-praia e a tiririca rentes à água, perto da
	 *    câmera; o cajueiro, o murici, o mandacaru e a carnaúba esparsos, em grupos.
	 */
	std::vector<std::pair<Terrain::FScatterLayer, std::pair<int32, bool>>> MakeLayers(FVegetationCatalog& C)
	{
		std::vector<std::pair<Terrain::FScatterLayer, std::pair<int32, bool>>> Layers;
		auto Add = [&Layers](const Terrain::FScatterLayer& Layer, int32 Channel, bool bNearCamera)
		{
			Layers.push_back({Layer, {Channel, bNearCamera}});
		};

		Terrain::FScatterLayer Carpet;
		Carpet.Spacing = 0.9;
		Carpet.DensityLow = 0.25;
		Carpet.DensityHigh = 0.55;
		Carpet.MaxSlope = 35.0;
		Carpet.MinAboveSea = 1.5;
		Carpet.SlopeAlign = 1.0;
		Carpet.Seed = 401;
		Carpet.Variants = {{C.Mesh(TEXT("Comum/Grama/SM_Grama_Mancha_01")), 2.0, 1.0, 1.4},
			{C.Mesh(TEXT("Comum/Grama/SM_Grama_Mancha_02")), 1.0, 0.9, 1.25}};
		Add(Carpet, ChannelMato, true);

		Terrain::FScatterLayer Tufts;
		Tufts.Spacing = 1.7;
		Tufts.DensityLow = 0.15;
		Tufts.DensityHigh = 0.50;
		Tufts.MaxSlope = 40.0;
		Tufts.MinAboveSea = 1.5;
		Tufts.SlopeAlign = 0.4;
		Tufts.Seed = 409;
		Tufts.Variants = {{C.Mesh(TEXT("Comum/Grama/SM_Grama_Tufo_01")), 3.0, 0.8, 1.25},
			{C.Mesh(TEXT("Comum/Grama/SM_Grama_Tufo_02")), 2.0, 0.8, 1.2},
			{C.Mesh(TEXT("Comum/Grama/SM_Grama_Tufo_03")), 2.0, 0.85, 1.2},
			{C.Mesh(TEXT("Comum/Grama/SM_Grama_Seca_01")), 1.0, 0.8, 1.2},
			{C.Mesh(TEXT("Comum/Grama/SM_Grama_Espiga_01")), 0.6, 0.85, 1.15}};
		Add(Tufts, ChannelMato, true);

		Terrain::FScatterLayer Beach;
		Beach.Spacing = 2.5;
		Beach.DensityLow = 0.3;
		Beach.DensityHigh = 0.6;
		Beach.MaxSlope = 25.0;
		Beach.MinAboveSea = 0.6;
		Beach.MaxAboveSea = 8.0;
		Beach.SlopeAlign = 1.0;
		Beach.ClusterScale = 25.0;
		Beach.ClusterLow = 0.4;
		Beach.ClusterHigh = 0.6;
		Beach.Seed = 421;
		Beach.Variants = {{C.Mesh(TEXT("Restinga/SalsaDaPraia/SM_SalsaDaPraia_Patch_01")), 2.0, 0.8, 1.2},
			{C.Mesh(TEXT("Restinga/SalsaDaPraia/SM_SalsaDaPraia_Patch_02")), 2.0, 0.8, 1.2},
			{C.Mesh(TEXT("Restinga/SalsaDaPraia/SM_SalsaDaPraia_Patch_03")), 2.0, 0.8, 1.2},
			{C.Mesh(TEXT("Restinga/Cyperus/SM_Cyperus_Tuft_01")), 1.0, 0.8, 1.2},
			{C.Mesh(TEXT("Restinga/Cyperus/SM_Cyperus_Tuft_02")), 1.0, 0.8, 1.2},
			{C.Mesh(TEXT("Restinga/Cyperus/SM_Cyperus_Tuft_03")), 1.0, 0.8, 1.2}};
		Add(Beach, ChannelAreia, true);

		Terrain::FScatterLayer Babacual;
		Babacual.Spacing = 9.0;
		Babacual.DensityLow = 0.45;
		Babacual.DensityHigh = 0.75;
		Babacual.MaxSlope = 30.0;
		Babacual.MinAboveSea = 4.0;
		Babacual.SlopeAlign = 0.0;
		Babacual.ClusterScale = 150.0;
		Babacual.ClusterLow = 0.42;
		Babacual.ClusterHigh = 0.58;
		Babacual.Seed = 431;
		Babacual.Variants = {{C.Mesh(TEXT("Babacual/Babacu/SM_Babacu_Adult_01")), 3.0, 0.85, 1.15},
			{C.Mesh(TEXT("Babacual/Babacu/SM_Babacu_Adult_02")), 3.0, 0.85, 1.15},
			{C.Mesh(TEXT("Babacual/Babacu/SM_Babacu_Adult_03")), 3.0, 0.85, 1.15},
			{C.Mesh(TEXT("Babacual/Babacu/SM_Babacu_Young_01")), 2.0, 0.8, 1.2}};
		Add(Babacual, ChannelMato, false);

		Terrain::FScatterLayer Mangue;
		Mangue.Spacing = 7.0;
		Mangue.DensityLow = 0.3;
		Mangue.DensityHigh = 0.6;
		Mangue.MaxSlope = 25.0;
		Mangue.MinAboveSea = 0.4;
		Mangue.MaxAboveSea = 4.0;
		Mangue.SlopeAlign = 0.0;
		Mangue.Seed = 443;
		Mangue.Variants = {{C.Mesh(TEXT("Manguezal/MangueVermelho/SM_MangueVermelho_Adult_01")), 2.0, 0.85, 1.15},
			{C.Mesh(TEXT("Manguezal/MangueVermelho/SM_MangueVermelho_Adult_02")), 2.0, 0.85, 1.15},
			{C.Mesh(TEXT("Manguezal/MangueVermelho/SM_MangueVermelho_Young_01")), 1.5, 0.8, 1.2},
			{C.Mesh(TEXT("Manguezal/Siriuba/SM_Siriuba_Adult_01")), 1.5, 0.85, 1.15},
			{C.Mesh(TEXT("Manguezal/Siriuba/SM_Siriuba_Adult_02")), 1.5, 0.85, 1.15},
			{C.Mesh(TEXT("Manguezal/Siriuba/SM_Siriuba_Adult_03")), 1.5, 0.85, 1.15},
			{C.Mesh(TEXT("Manguezal/Siriuba/SM_Siriuba_Pneumatophores_01")), 2.0, 0.8, 1.2},
			{C.Mesh(TEXT("Manguezal/MangueBranco/SM_MangueBranco_Adult_01")), 1.0, 0.85, 1.15},
			{C.Mesh(TEXT("Manguezal/MangueBranco/SM_MangueBranco_Adult_02")), 1.0, 0.85, 1.15},
			{C.Mesh(TEXT("Manguezal/MangueBranco/SM_MangueBranco_Adult_03")), 1.0, 0.85, 1.15}};
		Add(Mangue, ChannelMato, false);

		Terrain::FScatterLayer Restinga;
		Restinga.Spacing = 12.0;
		Restinga.DensityLow = 0.3;
		Restinga.DensityHigh = 0.6;
		Restinga.MaxSlope = 25.0;
		Restinga.MinAboveSea = 1.5;
		Restinga.MaxAboveSea = 15.0;
		Restinga.SlopeAlign = 0.0;
		Restinga.ClusterScale = 60.0;
		Restinga.ClusterLow = 0.45;
		Restinga.ClusterHigh = 0.6;
		Restinga.Seed = 457;
		Restinga.Variants = {{C.Mesh(TEXT("Restinga/Cajueiro/SM_Cajueiro_01")), 2.0, 0.85, 1.15},
			{C.Mesh(TEXT("Restinga/Cajueiro/SM_Cajueiro_02")), 2.0, 0.85, 1.15},
			{C.Mesh(TEXT("Restinga/Cajueiro/SM_Cajueiro_03")), 2.0, 0.85, 1.15},
			{C.Mesh(TEXT("Restinga/Murici/SM_Murici_01")), 3.0, 0.85, 1.15},
			{C.Mesh(TEXT("Restinga/Murici/SM_Murici_02")), 3.0, 0.85, 1.15},
			{C.Mesh(TEXT("Restinga/Murici/SM_Murici_03")), 3.0, 0.85, 1.15},
			{C.Mesh(TEXT("Restinga/Mandacaru/SM_Mandacaru_01")), 1.0, 0.85, 1.15},
			{C.Mesh(TEXT("Restinga/Mandacaru/SM_Mandacaru_02")), 1.0, 0.85, 1.15},
			{C.Mesh(TEXT("Restinga/Mandacaru/SM_Mandacaru_03")), 1.0, 0.85, 1.15},
			{C.Mesh(TEXT("Restinga/Mandacaru/SM_Mandacaru_Young_01")), 1.0, 0.8, 1.2},
			{C.Mesh(TEXT("Restinga/Carnauba/SM_Carnauba_Adult_01")), 1.5, 0.85, 1.15},
			{C.Mesh(TEXT("Restinga/Carnauba/SM_Carnauba_Adult_02")), 1.5, 0.85, 1.15},
			{C.Mesh(TEXT("Restinga/Carnauba/SM_Carnauba_Adult_03")), 1.5, 0.85, 1.15},
			{C.Mesh(TEXT("Restinga/Carnauba/SM_Carnauba_Young_01")), 1.0, 0.8, 1.2}};
		Add(Restinga, ChannelAreia, false);
		return Layers;
	}
}

ABaseVegetationActor::ABaseVegetationActor()
{
	PrimaryActorTick.bCanEverTick = true;
	// Depois das câmeras, que o GameMode move no tick dele: a vegetação segue a câmera do mesmo quadro.
	PrimaryActorTick.TickGroup = TG_PostUpdateWork;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	// Fixa como os blocos: a Unreal não prende um componente fixo a uma raiz móvel (e avisava uma vez por bloco).
	RootComponent->SetMobility(EComponentMobility::Static);
}

bool ABaseVegetationActor::Setup(const Terrain::FHeightfield& Field, double SeaLevel, const std::vector<uint8_t>& ClassMap, int32 MapSize,
	const FBox2D& MapArea, const TArray<FBox2D>& Exclusions)
{
	FVegetationCatalog Catalog;
	TSharedPtr<FScatterData> NewData = MakeShared<FScatterData>();
	for (const auto& [Layer, Where] : MakeLayers(Catalog))
	{
		NewData->Layers.push_back({Layer, Where.first, Where.second});
	}
	for (const FVegetationMesh& Entry : Catalog.Meshes)
	{
		UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, *Entry.Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
		if (!Mesh)
		{
			UE_LOG(LogFlight, Warning, TEXT("Vegetacao: falta o modelo %s"), *Entry.Path);
			return false;
		}
		Meshes.Add(Mesh);
		CastsShadow.Add(Entry.bCastShadow);
	}

	NewData->Field = Field;
	const double Extent = FMath::Max(MapArea.GetSize().X, MapArea.GetSize().Y);
	for (int32 Channel : {ChannelMato, ChannelAreia})
	{
		NewData->Densities[Channel] = Terrain::FDensityMap::FromRgba(ClassMap, MapSize, Channel, MapArea.Min.X, MapArea.Min.Y, Extent);
	}
	NewData->SeaLevel = SeaLevel;
	for (const FBox2D& Box : Exclusions)
	{
		NewData->NearExclusions.push_back({Box.Min.X - VegetationPadMargin, Box.Min.Y - VegetationPadMargin,
			Box.Max.X + VegetationPadMargin, Box.Max.Y + VegetationPadMargin});
		NewData->TreeExclusions.push_back({Box.Min.X - VegetationTreeMargin, Box.Min.Y - VegetationTreeMargin,
			Box.Max.X + VegetationTreeMargin, Box.Max.Y + VegetationTreeMargin});
	}
	NewData->MeshCount = Meshes.Num();
	Data = NewData;

	// As árvores do mapa inteiro, em quadrados de 500 m, cada um numa tarefa.
	TreeStartTime = FPlatformTime::Seconds();
	const int32 FirstX = FMath::FloorToInt32(Field.GetOriginX() / VegetationTreeChunk);
	const int32 LastX = FMath::FloorToInt32((Field.GetOriginX() + Field.GetWidth()) / VegetationTreeChunk);
	const int32 FirstY = FMath::FloorToInt32(Field.GetOriginY() / VegetationTreeChunk);
	const int32 LastY = FMath::FloorToInt32((Field.GetOriginY() + Field.GetDepth()) / VegetationTreeChunk);
	TSharedPtr<const FScatterData> Shared = Data;
	for (int32 X = FirstX; X <= LastX; ++X)
	{
		for (int32 Y = FirstY; Y <= LastY; ++Y)
		{
			TreeTasks.Add(UE::Tasks::Launch(UE_SOURCE_LOCATION, [Shared, X, Y]()
			{
				return ScatterSquare(*Shared, false, X * VegetationTreeChunk, Y * VegetationTreeChunk, VegetationTreeChunk, 1);
			}));
		}
	}
	UE_LOG(LogFlight, Display, TEXT("Vegetacao: %d modelos em %d camadas; miudas em blocos de %.0f m ate %.0f m da camera, arvores no mapa inteiro"),
		Meshes.Num(), static_cast<int32>(Data->Layers.size()), VegetationCellSize, VegetationRange);
	return true;
}

ABaseVegetationActor::FCellTransforms ABaseVegetationActor::ScatterSquare(const FScatterData& Data, bool bNearCamera,
	double MinX, double MinY, double Size, int32 FadeGroups)
{
	FCellTransforms Transforms;
	Transforms.SetNum(Data.MeshCount * FadeGroups);
	for (const FLayerSetup& Setup : Data.Layers)
	{
		if (Setup.bNearCamera != bNearCamera)
		{
			continue;
		}
		const std::vector<Terrain::FScatterInstance> Plants = Terrain::ScatterCell(Setup.Layer, Data.Field, Data.Densities[Setup.Channel],
			Data.SeaLevel, bNearCamera ? Data.NearExclusions : Data.TreeExclusions, MinX, MinY, Size);
		for (const Terrain::FScatterInstance& Plant : Plants)
		{
			if (Plant.Mesh < 0 || Plant.Mesh >= Data.MeshCount)
			{
				continue;
			}
			// Em pé no eixo Up (entre o vertical e a normal do chão) e girada em volta dele.
			const FVector Up(Plant.Up.X, Plant.Up.Y, Plant.Up.Z);
			const FQuat Rotation = FQuat::FindBetweenNormals(FVector::UpVector, Up) * FQuat(FVector::UpVector, FMath::DegreesToRadians(Plant.Yaw));
			const int32 Group = FMath::Min(static_cast<int32>(Plant.Fade * FadeGroups), FadeGroups - 1);
			Transforms[Plant.Mesh * FadeGroups + Group].Emplace(Rotation, FVector(Plant.X, Plant.Y, Plant.Z) * 100.0, FVector(Plant.Scale));
		}
	}
	return Transforms;
}

double ABaseVegetationActor::DistanceToCell(const FVector& EyeMeters, const FIntPoint& Key) const
{
	// O ponto do bloco mais perto da câmera, no chão.
	const double MinX = Key.X * VegetationCellSize;
	const double MinY = Key.Y * VegetationCellSize;
	const double X = FMath::Clamp(EyeMeters.X, MinX, MinX + VegetationCellSize);
	const double Y = FMath::Clamp(EyeMeters.Y, MinY, MinY + VegetationCellSize);
	const double Z = Data->Field.Sample(X, Y);
	return FVector::Dist(EyeMeters, FVector(X, Y, Z));
}

void ABaseVegetationActor::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!Data)
	{
		return;
	}
	if (!bTreesBuilt && Algo::AllOf(TreeTasks, [](const UE::Tasks::TTask<FCellTransforms>& Task) { return Task.IsCompleted(); }))
	{
		BuildTrees();
	}
	const APlayerController* Controller = GetWorld()->GetFirstPlayerController();
	if (Controller && Controller->PlayerCameraManager)
	{
		UpdateCells(Controller->PlayerCameraManager->GetCameraLocation());
	}
}

void ABaseVegetationActor::BuildTrees()
{
	const double ScatterTime = FPlatformTime::Seconds() - TreeStartTime;
	const double StartTime = FPlatformTime::Seconds();
	// Um componente por modelo, com as árvores do mapa inteiro: o Nanite descarta na placa de vídeo as que não aparecem.
	TArray<TArray<FTransform>> PerMesh;
	PerMesh.SetNum(Meshes.Num());
	for (UE::Tasks::TTask<FCellTransforms>& Task : TreeTasks)
	{
		const FCellTransforms& Square = Task.GetResult();
		for (int32 Mesh = 0; Mesh < Square.Num(); ++Mesh)
		{
			PerMesh[Mesh].Append(Square[Mesh]);
		}
	}
	TreeTasks.Reset();
	int64 Trees = 0;
	for (int32 Mesh = 0; Mesh < PerMesh.Num(); ++Mesh)
	{
		if (!PerMesh[Mesh].IsEmpty())
		{
			MakeComponent(Mesh, PerMesh[Mesh]);
			Trees += PerMesh[Mesh].Num();
		}
	}
	InstanceCount += Trees;
	bTreesBuilt = true;
	UE_LOG(LogFlight, Display, TEXT("Vegetacao: %lld arvores no mapa inteiro; sorteio %.2f s em segundo plano, entrega %.2f s"),
		Trees, ScatterTime, FPlatformTime::Seconds() - StartTime);
}

void ABaseVegetationActor::UpdateCells(const FVector& Eye)
{
	const FVector EyeMeters = Eye / 100.0;
	const Terrain::FHeightfield& Field = Data->Field;

	// Descarta os blocos que ficaram longe.
	for (auto It = Cells.CreateIterator(); It; ++It)
	{
		if (DistanceToCell(EyeMeters, It.Key()) > VegetationRange + VegetationDropMargin)
		{
			if (It.Value().bBuilt || It.Value().Task.IsCompleted())
			{
				DropCell(It.Value());
				It.RemoveCurrent();
			}
		}
	}

	// Pede os que entraram no alcance, do mais perto para o mais longe.
	const int32 FirstX = FMath::FloorToInt32(FMath::Max(EyeMeters.X - VegetationRange, Field.GetOriginX()) / VegetationCellSize);
	const int32 LastX = FMath::FloorToInt32(FMath::Min(EyeMeters.X + VegetationRange, Field.GetOriginX() + Field.GetWidth()) / VegetationCellSize);
	const int32 FirstY = FMath::FloorToInt32(FMath::Max(EyeMeters.Y - VegetationRange, Field.GetOriginY()) / VegetationCellSize);
	const int32 LastY = FMath::FloorToInt32(FMath::Min(EyeMeters.Y + VegetationRange, Field.GetOriginY() + Field.GetDepth()) / VegetationCellSize);
	TArray<TPair<double, FIntPoint>> Wanted;
	for (int32 X = FirstX; X <= LastX; ++X)
	{
		for (int32 Y = FirstY; Y <= LastY; ++Y)
		{
			const FIntPoint Key(X, Y);
			if (!Cells.Contains(Key))
			{
				const double Distance = DistanceToCell(EyeMeters, Key);
				if (Distance <= VegetationRange)
				{
					Wanted.Emplace(Distance, Key);
				}
			}
		}
	}
	Wanted.Sort([](const TPair<double, FIntPoint>& A, const TPair<double, FIntPoint>& B) { return A.Key < B.Key; });
	int32 Pending = 0;
	for (const TPair<FIntPoint, FCell>& Pair : Cells)
	{
		Pending += Pair.Value.bBuilt ? 0 : 1;
	}
	for (const TPair<double, FIntPoint>& Entry : Wanted)
	{
		if (!bFirstFill && Pending >= VegetationMaxPending)
		{
			break;
		}
		LaunchCell(Entry.Value);
		++Pending;
	}

	// Entrega os prontos. No primeiro quadro, todos de uma vez, esperando: o chão não aparece pelado e depois se cobre.
	int32 Builds = 0;
	for (TPair<FIntPoint, FCell>& Pair : Cells)
	{
		FCell& Cell = Pair.Value;
		if (Cell.bBuilt || (!bFirstFill && (!Cell.Task.IsCompleted() || Builds >= VegetationBuildsPerFrame)))
		{
			continue;
		}
		BuildCell(Cell, Cell.Task.GetResult());
		++Builds;
	}
	// Quando os blocos em volta da câmera ficam todos prontos, o total vai para o log (as medidas usam).
	bool bAllBuilt = true;
	for (const TPair<FIntPoint, FCell>& Pair : Cells)
	{
		bAllBuilt = bAllBuilt && Pair.Value.bBuilt;
	}
	if (Builds > 0 && bAllBuilt)
	{
		UE_LOG(LogFlight, Display, TEXT("Vegetacao: %d blocos e %lld plantas em volta da camera"), Cells.Num(), InstanceCount);
	}
	bFirstFill = false;
}

void ABaseVegetationActor::LaunchCell(const FIntPoint& Key)
{
	FCell& Cell = Cells.Add(Key);
	TSharedPtr<const FScatterData> Shared = Data;
	Cell.Task = UE::Tasks::Launch(UE_SOURCE_LOCATION, [Shared, Key]()
	{
		return ScatterSquare(*Shared, true, Key.X * VegetationCellSize, Key.Y * VegetationCellSize, VegetationCellSize, VegetationFadeGroups);
	});
}

UInstancedStaticMeshComponent* ABaseVegetationActor::MakeComponent(int32 Mesh, const TArray<FTransform>& Transforms)
{
	UInstancedStaticMeshComponent* Component = NewObject<UInstancedStaticMeshComponent>(this);
	Component->SetMobility(EComponentMobility::Static);
	Component->SetStaticMesh(Meshes[Mesh]);
	Component->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Component->SetCanEverAffectNavigation(false);
	Component->SetCastShadow(CastsShadow[Mesh]);
	// Folhas finas não entram nos campos de distância do Lumen: só custariam memória, sem mudar a luz.
	Component->bAffectDistanceFieldLighting = false;
	Component->SetupAttachment(RootComponent);
	Component->AddInstances(Transforms, false, false, false);
	Component->RegisterComponent();
	AddInstanceComponent(Component);
	return Component;
}

void ABaseVegetationActor::BuildCell(FCell& Cell, const FCellTransforms& Transforms)
{
	for (int32 Index = 0; Index < Transforms.Num(); ++Index)
	{
		if (Transforms[Index].IsEmpty())
		{
			continue;
		}
		const int32 Group = Index % VegetationFadeGroups;
		// O grupo 0 vai até a borda; os outros somem antes, igualmente espaçados a partir de VegetationFullDensity.
		const double FadeEnd = VegetationRange * (1.0 - (1.0 - VegetationFullDensity) * Group / (VegetationFadeGroups - 1.0));
		UInstancedStaticMeshComponent* Component = MakeComponent(Index / VegetationFadeGroups, Transforms[Index]);
		Component->SetCullDistances(FMath::RoundToInt32(FadeEnd * 90.0), FMath::RoundToInt32(FadeEnd * 100.0));
		Cell.Components.Add(Component);
		InstanceCount += Transforms[Index].Num();
	}
	Cell.bBuilt = true;
}

void ABaseVegetationActor::DropCell(FCell& Cell)
{
	for (UInstancedStaticMeshComponent* Component : Cell.Components)
	{
		if (Component)
		{
			InstanceCount -= Component->GetInstanceCount();
			RemoveInstanceComponent(Component);
			Component->DestroyComponent();
		}
	}
	Cell.Components.Reset();
}
