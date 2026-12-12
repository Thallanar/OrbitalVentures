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
		int Mesh(const FString& Name, bool bCastShadow)
		{
			const FString Base = FPaths::GetBaseFilename(Name);
			const FString Path = FString::Printf(TEXT("/Game/Environment/%s.%s"), *Name, *Base);
			const int32 Found = Meshes.IndexOfByPredicate([&Path](const FVegetationMesh& M) { return M.Path == Path; });
			return Found != INDEX_NONE ? Found : Meshes.Add({Path, bCastShadow});
		}
	};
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

bool ABaseVegetationActor::Setup(const Terrain::FHeightfield& Field, double SeaLevel, const Terrain::FBiomeSet& Biomes,
	const Terrain::FHabitatMap& Habitats, const TArray<FBox2D>& Exclusions, int32 Month)
{
	// As camadas vêm do biomas.txt do sítio (veja a seção Cenário do contrato de modelagem); cada modelo vira um índice
	// na lista de modelos, que as camadas usam.
	FVegetationCatalog Catalog;
	TSharedPtr<FScatterData> NewData = MakeShared<FScatterData>();
	for (const Terrain::FVegetationLayer& Source : Biomes.Layers)
	{
		Terrain::FScatterLayer Layer = Source.Scatter;
		for (const Terrain::FVegetationModel& Model : Source.Models)
		{
			Layer.Variants.push_back({Catalog.Mesh(UTF8_TO_TCHAR(Model.Path.c_str()), Model.bCastShadow), Model.Weight,
				Model.MinScale, Model.MaxScale});
		}
		NewData->Layers.push_back({Layer, Source.HabitatIndex, Source.bNearCamera, Source.Months});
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
	for (size_t Habitat = 0; Habitat < Biomes.Habitats.size(); ++Habitat)
	{
		NewData->Densities.push_back(Habitats.Density(static_cast<int>(Habitat)));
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
	NewData->Month = Month;
	Data = NewData;
	LaunchTrees();
	UE_LOG(LogFlight, Display, TEXT("Vegetacao: %d modelos em %d camadas; miudas em blocos de %.0f m ate %.0f m da camera, arvores no mapa inteiro"),
		Meshes.Num(), static_cast<int32>(Data->Layers.size()), VegetationCellSize, VegetationRange);
	return true;
}

uint64 ABaseVegetationActor::ActiveTreeLayers(int32 Month) const
{
	uint64 Mask = 0;
	for (size_t Index = 0; Data && Index < Data->Layers.size() && Index < 64; ++Index)
	{
		const FLayerSetup& Setup = Data->Layers[Index];
		if (!Setup.bNearCamera && (Month < 0 || (Setup.Months & (1u << Month))))
		{
			Mask |= 1ull << Index;
		}
	}
	return Mask;
}

void ABaseVegetationActor::SetMonth(int32 Month)
{
	if (!Data || Month == Data->Month)
	{
		return;
	}
	const bool bTreesChange = ActiveTreeLayers(Month) != ActiveTreeLayers(Data->Month);
	// Os dados são divididos com as tarefas em andamento: a estação nova vai numa cópia.
	TSharedPtr<FScatterData> NewData = MakeShared<FScatterData>(*Data);
	NewData->Month = Month;
	Data = NewData;
	// Com um sorteio em andamento, a troca espera ele acabar (veja BuildTrees).
	if (bTreesChange && TreeTasks.IsEmpty())
	{
		UE_LOG(LogFlight, Display, TEXT("Vegetacao: estacao nova (mes %d), arvores sorteadas de novo"), Month + 1);
		bTreesBuilt = false;
		LaunchTrees();
	}
}

void ABaseVegetationActor::LaunchTrees()
{
	const Terrain::FHeightfield& Field = Data->Field;
	TreeMonth = Data->Month;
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
}

ABaseVegetationActor::FCellTransforms ABaseVegetationActor::ScatterSquare(const FScatterData& Data, bool bNearCamera,
	double MinX, double MinY, double Size, int32 FadeGroups)
{
	FCellTransforms Transforms;
	Transforms.SetNum(Data.MeshCount * FadeGroups);
	for (const FLayerSetup& Setup : Data.Layers)
	{
		if (Setup.bNearCamera != bNearCamera || (Data.Month >= 0 && !(Setup.Months & (1u << Data.Month))))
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
	// As árvores da estação anterior saem quando as novas estão prontas: o mapa não fica pelado no meio da troca.
	for (UInstancedStaticMeshComponent* Old : TreeComponents)
	{
		if (Old)
		{
			InstanceCount -= Old->GetInstanceCount();
			Old->DestroyComponent();
		}
	}
	TreeComponents.Reset();
	int64 Trees = 0;
	for (int32 Mesh = 0; Mesh < PerMesh.Num(); ++Mesh)
	{
		if (!PerMesh[Mesh].IsEmpty())
		{
			TreeComponents.Add(MakeComponent(Mesh, PerMesh[Mesh]));
			Trees += PerMesh[Mesh].Num();
		}
	}
	InstanceCount += Trees;
	bTreesBuilt = true;
	UE_LOG(LogFlight, Display, TEXT("Vegetacao: %lld arvores no mapa inteiro; sorteio %.2f s em segundo plano, entrega %.2f s"),
		Trees, ScatterTime, FPlatformTime::Seconds() - StartTime);
	// O mês mudou durante o sorteio, e as árvores dele são outras: sorteia de novo.
	if (ActiveTreeLayers(Data->Month) != ActiveTreeLayers(TreeMonth))
	{
		bTreesBuilt = false;
		LaunchTrees();
	}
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
