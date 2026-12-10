#include "BaseTerrainActor.h"

#include "Flight/FlightSimulationSubsystem.h"
#include "HAL/PlatformTime.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "Orbital/Constants.h"
#include "ProceduralMeshComponent.h"
#include "Terrain/TerrainMesh.h"
#include "Terrain/TerrainShaping.h"

namespace
{
	constexpr double TerrainMetersToCentimeters = 100.0;
	constexpr int32 TerrainChunkPoints = 51;          // 50 intervalos de 5 m: blocos de 250 m
	constexpr double TerrainSkirtDepth = 30.0;        // m: esconde frestas com o Cesium, que de longe tem menos detalhe
	constexpr double TerrainBorderBand = 150.0;       // m na borda em que o relevo continua o do Cesium
	constexpr double TerrainSmoothRadius = 20.0;      // m: apaga os triângulos do relevo de 30 m do Cesium
	constexpr double TerrainMicroAmplitude = 0.6;     // m de relevo fino
	constexpr double TerrainMicroWavelength = 60.0;   // m
	constexpr uint32 TerrainMicroSeed = 1u;
	constexpr double TerrainFlatFalloff = 40.0;       // m de rampa em volta do pátio
	constexpr double TerrainSeaThreshold = 1.6;       // m acima do ponto mais baixo: abaixo disso é mar (a água vai de −41,6 a −40,8 m)
	constexpr double TerrainSeaSink = 2.0;            // m abaixo do ponto mais baixo para onde o mar afunda
	constexpr double TerrainSeaFloorToSurface = 1.0;  // m do ponto mais baixo do relevo (o fundo do mar) à superfície do mar
	constexpr double TerrainSeaSurface = 1.5;         // m acima do ponto mais baixo que o material trata como mar (a água fica ~0,9 m acima dele)
	constexpr double SurroundingsSmoothRadius = 60.0; // m: o relevo do entorno, a cada 25 m, também mostrava os triângulos do Cesium
	constexpr double SurroundingsBorderBand = 2500.0; // m na borda do entorno em que o chão desce até sumir sob o mar
	constexpr double SurroundingsDrop = 0.5;          // m que o entorno fica abaixo do mapa, escondido sob a saia dele
	constexpr double SeaHalfSize = 150000.0;        // m: o plano do mar passa do horizonte em qualquer vista da base (com 40 km, a borda dele aparecia)
	constexpr double SeaAboveSurface = 0.1;         // m acima da superfície do mar do relevo: um mar só, dentro e fora do mapa
	constexpr float FogStartDistance = 4000.0f;     // m: só a distância fica enevoada; a névoa densa da primeira versão tomava o horizonte
	constexpr float FogDensity = 0.02f;
	constexpr float FogHeightFalloff = 0.2f;
	// Cor provisória, até o material do passo 4c: um verde-oliva fosco, perto do mato seco do platô.
	const FLinearColor TerrainPlaceholderColor(0.16f, 0.18f, 0.10f);
}

ABaseTerrainActor::ABaseTerrainActor()
{
	PrimaryActorTick.bCanEverTick = false;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

FBox2D ABaseTerrainActor::GetArea() const
{
	if (Field.IsEmpty())
	{
		return FBox2D(ForceInit);
	}
	return FBox2D(FVector2D(Field.GetOriginX(), Field.GetOriginY()),
		FVector2D(Field.GetOriginX() + Field.GetWidth(), Field.GetOriginY() + Field.GetDepth()));
}

bool ABaseTerrainActor::Build(const FString& HeightfieldPath, const FBox2D& FlatArea)
{
	const double StartTime = FPlatformTime::Seconds();
	std::string Error;
	if (!Terrain::LoadHeightfield(TCHAR_TO_UTF8(*HeightfieldPath), Field, &Error))
	{
		UE_LOG(LogFlight, Warning, TEXT("Chao da base: %s"), UTF8_TO_TCHAR(Error.c_str()));
		return false;
	}

	// O preparo, na ordem: desentortar (o mar plano, veja Terrain::Uncurve), suavizar, relevo fino (fora do mar, que é a
	// parte mais baixa e plana), afundar o mar e aplainar o pátio.
	Terrain::Uncurve(Field, Orbital::Constants::Earth::EquatorialRadius);
	SeaLevel = Field.MinHeight() + TerrainSeaFloorToSurface;
	Terrain::SmoothHeightfield(Field, TerrainSmoothRadius, TerrainBorderBand);
	Terrain::AddMicroRelief(Field, TerrainMicroAmplitude, TerrainMicroWavelength, TerrainMicroSeed, TerrainBorderBand, SeaLevel);
	// O mar vai para o fundo, abaixo do plano de água do horizonte, que então cobre o mar inteiro com um tom só.
	Terrain::SinkSea(Field, Field.MinHeight() + TerrainSeaThreshold, Field.MinHeight() - TerrainSeaSink);
	if (FlatArea.bIsValid)
	{
		Terrain::FlattenRect(Field, {FlatArea.Min.X, FlatArea.Min.Y, FlatArea.Max.X, FlatArea.Max.Y}, 0.0, TerrainFlatFalloff);
	}
	const double ShapeTime = FPlatformTime::Seconds();

	UMaterialInstanceDynamic* Material = nullptr;
	if (UMaterialInterface* Basic = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial")))
	{
		Material = UMaterialInstanceDynamic::Create(Basic, this);
		Material->SetVectorParameterValue(TEXT("Color"), TerrainPlaceholderColor);
	}

	int64 Triangles = 0;
	for (const Terrain::FTerrainChunk& Chunk : Terrain::SplitIntoChunks(Field, TerrainChunkPoints))
	{
		// Sob o pátio, o terreno sai: o modelo da plataforma tem o piso, o fosso e a vala de chamas, que descem até
		// 8,85 m abaixo do chão, e o chão plano em z = 0 tampava o buraco.
		const Terrain::FTerrainMeshData Mesh = FlatArea.bIsValid
			? Terrain::BuildChunkMesh(Field, Chunk, TerrainSkirtDepth, FlatArea.Min.X, FlatArea.Min.Y, FlatArea.Max.X, FlatArea.Max.Y)
			: Terrain::BuildChunkMesh(Field, Chunk, TerrainSkirtDepth);
		TArray<FVector> Positions;
		TArray<FVector> Normals;
		TArray<FVector2D> UVs;
		// As texturas de perto do material são projetadas pela posição no mundo: o U delas anda com o X, e a tangente
		// aponta para +X. As normais delas precisam dessa tangente.
		TArray<FProcMeshTangent> Tangents;
		Tangents.Init(FProcMeshTangent(1.0f, 0.0f, 0.0f), Mesh.Vertices.size());
		Positions.Reserve(Mesh.Vertices.size());
		Normals.Reserve(Mesh.Vertices.size());
		UVs.Reserve(Mesh.Vertices.size());
		for (const Terrain::FTerrainVertex& Vertex : Mesh.Vertices)
		{
			Positions.Add(FVector(Vertex.X, Vertex.Y, Vertex.Z) * TerrainMetersToCentimeters);
			Normals.Add(FVector(Vertex.NormalX, Vertex.NormalY, Vertex.NormalZ));
			UVs.Add(FVector2D(Vertex.U, Vertex.V));
		}
		TArray<int32> Indices;
		Indices.Reserve(Mesh.Triangles.size());
		for (const int32_t Index : Mesh.Triangles)
		{
			Indices.Add(Index);
		}
		Triangles += Mesh.Triangles.size() / 3;

		// Um componente por bloco: cada um é descartado sozinho quando sai da vista.
		UProceduralMeshComponent* Component = NewObject<UProceduralMeshComponent>(this);
		Component->bUseAsyncCooking = true;
		Component->SetupAttachment(RootComponent);
		Component->CreateMeshSection(0, Positions, Indices, Normals, UVs, TArray<FColor>(), Tangents, true);
		if (Material)
		{
			Component->SetMaterial(0, Material);
		}
		Component->RegisterComponent();
		Chunks.Add(Component);
	}

	UE_LOG(LogFlight, Display, TEXT("Chao da base: %d x %d m em %d blocos, %lld triangulos; alturas de %.1f a %.1f m; preparo %.2f s, malha %.2f s"),
		FMath::RoundToInt32(Field.GetWidth()), FMath::RoundToInt32(Field.GetDepth()), Chunks.Num(), Triangles,
		Field.MinHeight(), Field.MaxHeight(), ShapeTime - StartTime, FPlatformTime::Seconds() - ShapeTime);
	return true;
}

void ABaseTerrainActor::ApplyPhoto(UTexture* Photo, UTexture* Classes, const FBox2D& Area)
{
	UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Effects/M_BaseGround.M_BaseGround"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (!Base || !Photo)
	{
		UE_LOG(LogFlight, Warning, TEXT("Chao da base: sem o M_BaseGround ou sem a foto; fica a cor provisoria (rode Tools/Effects/build.sh)"));
		return;
	}
	PhotoTexture = Photo;
	ClassTexture = Classes;
	GroundMaterial = UMaterialInstanceDynamic::Create(Base, this);
	GroundMaterial->SetTextureParameterValue(TEXT("Photo"), Photo);
	if (Classes)
	{
		GroundMaterial->SetTextureParameterValue(TEXT("Classes"), Classes);
	}
	GroundMaterial->SetVectorParameterValue(TEXT("AreaMin"), FLinearColor(Area.Min.X * TerrainMetersToCentimeters, Area.Min.Y * TerrainMetersToCentimeters, 0.0f, 0.0f));
	GroundMaterial->SetScalarParameterValue(TEXT("AreaSize"), FMath::Max(Area.GetSize().X, Area.GetSize().Y) * TerrainMetersToCentimeters);
	// O mar é a parte mais baixa e plana do relevo: até 1,5 m acima do ponto mais baixo, o material o trata como água.
	GroundMaterial->SetScalarParameterValue(TEXT("SeaLevel"), (Field.MinHeight() + TerrainSeaSurface) * TerrainMetersToCentimeters);
	for (UProceduralMeshComponent* Chunk : Chunks)
	{
		Chunk->SetMaterial(0, GroundMaterial);
	}
}

void ABaseTerrainActor::BuildSurroundings(const FString& HeightfieldPath)
{
	UWorld* World = GetWorld();
	if (Field.IsEmpty() || !World)
	{
		return;
	}
	const double StartTime = FPlatformTime::Seconds();

	// O entorno: o relevo real de 20 × 20 km em volta, com o mesmo preparo do mapa e a borda afundada sob o mar, longe.
	// Sem colisão: é só o que se vê além da área jogável.
	std::string Error;
	if (!Terrain::LoadHeightfield(TCHAR_TO_UTF8(*HeightfieldPath), Surroundings, &Error))
	{
		UE_LOG(LogFlight, Warning, TEXT("Entorno da base: %s"), UTF8_TO_TCHAR(Error.c_str()));
		return;
	}
	Terrain::Uncurve(Surroundings, Orbital::Constants::Earth::EquatorialRadius);
	Terrain::SmoothHeightfield(Surroundings, SurroundingsSmoothRadius, 0.0);
	const double SeaFloor = SeaLevel - TerrainSeaFloorToSurface - TerrainSeaSink;
	Terrain::SinkSea(Surroundings, SeaLevel - TerrainSeaFloorToSurface + TerrainSeaThreshold, SeaFloor);
	Terrain::SinkBorder(Surroundings, SurroundingsBorderBand, SeaFloor - 20.0);
	const FBox2D Area = GetArea();

	int64 Triangles = 0;
	for (const Terrain::FTerrainChunk& Chunk : Terrain::SplitIntoChunks(Surroundings, TerrainChunkPoints))
	{
		const Terrain::FTerrainMeshData Mesh = Terrain::BuildChunkMesh(Surroundings, Chunk, 0.0, Area.Min.X, Area.Min.Y, Area.Max.X, Area.Max.Y);
		if (Mesh.Triangles.empty())
		{
			continue;
		}
		TArray<FVector> Positions;
		TArray<FVector> Normals;
		for (const Terrain::FTerrainVertex& Vertex : Mesh.Vertices)
		{
			// Um pouco abaixo do mapa: sob a borda dele, o entorno fica escondido pela saia, sem disputar a superfície.
			Positions.Add(FVector(Vertex.X, Vertex.Y, Vertex.Z - SurroundingsDrop) * TerrainMetersToCentimeters);
			Normals.Add(FVector(Vertex.NormalX, Vertex.NormalY, Vertex.NormalZ));
		}
		TArray<int32> Indices;
		for (const int32_t Index : Mesh.Triangles)
		{
			Indices.Add(Index);
		}
		Triangles += Mesh.Triangles.size() / 3;
		TArray<FProcMeshTangent> Tangents;
		Tangents.Init(FProcMeshTangent(1.0f, 0.0f, 0.0f), Positions.Num());
		UProceduralMeshComponent* Component = NewObject<UProceduralMeshComponent>(this);
		Component->SetupAttachment(RootComponent);
		Component->CreateMeshSection(0, Positions, Indices, Normals, TArray<FVector2D>(), TArray<FColor>(), Tangents, false);
		Component->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		if (SurroundingsMaterial)
		{
			Component->SetMaterial(0, SurroundingsMaterial);
		}
		Component->SetVisibility(false);
		Component->RegisterComponent();
		HorizonChunks.Add(Component);
	}

	// O mar até o horizonte: um plano na superfície do mar, que cobre o mar inteiro (afundado no relevo). Com o relevo
	// desentortado, o mar é plano, e o plano não cobre o litoral distante.
	Sea = World->SpawnActor<AStaticMeshActor>(FVector(0.0, 0.0, (SeaLevel + SeaAboveSurface) * TerrainMetersToCentimeters), FRotator::ZeroRotator);
	if (Sea)
	{
		UStaticMeshComponent* SeaMesh = Sea->GetStaticMeshComponent();
		SeaMesh->SetMobility(EComponentMobility::Movable);
		SeaMesh->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane")));
		SeaMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		if (UMaterialInterface* SeaBase = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Effects/M_BaseSea.M_BaseSea"), nullptr, LOAD_NoWarn | LOAD_Quiet))
		{
			// Uma instância própria: o modo mapa escurece o mar (o parâmetro Dim).
			SeaMaterial = UMaterialInstanceDynamic::Create(SeaBase, this);
			SeaMesh->SetMaterial(0, SeaMaterial);
		}
		Sea->SetActorScale3D(FVector(2.0 * SeaHalfSize, 2.0 * SeaHalfSize, 1.0));
		Sea->SetActorHiddenInGame(true);
	}

	// Uma névoa leve, só de distância: o fim do entorno some nela, e o mapa e os morros próximos ficam limpos.
	Fog = World->SpawnActor<AExponentialHeightFog>(FVector(0.0, 0.0, SeaLevel * TerrainMetersToCentimeters), FRotator::ZeroRotator);
	if (Fog)
	{
		UExponentialHeightFogComponent* FogComponent = Fog->GetComponent();
		FogComponent->SetStartDistance(FogStartDistance * TerrainMetersToCentimeters);
		FogComponent->SetFogDensity(FogDensity);
		FogComponent->SetFogHeightFalloff(FogHeightFalloff);
		FogComponent->SetVisibility(false);
	}

	UE_LOG(LogFlight, Display, TEXT("Entorno da base: %.0f x %.0f km com %d blocos e %lld triangulos; %.2f s"),
		Surroundings.GetWidth() / 1000.0, Surroundings.GetDepth() / 1000.0, HorizonChunks.Num(), Triangles, FPlatformTime::Seconds() - StartTime);
}

void ABaseTerrainActor::ApplySurroundingsPhoto(UTexture* Photo, UTexture* Classes, const FBox2D& Area)
{
	UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Effects/M_BaseGround.M_BaseGround"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (!Base || !Photo || !Classes)
	{
		return;
	}
	// O mesmo material do mapa, com a foto maior: o chão de fora é o chão real de fora, nos mesmos tipos e cores.
	SurroundingsPhoto = Photo;
	SurroundingsClasses = Classes;
	SurroundingsMaterial = UMaterialInstanceDynamic::Create(Base, this);
	SurroundingsMaterial->SetTextureParameterValue(TEXT("Photo"), Photo);
	SurroundingsMaterial->SetTextureParameterValue(TEXT("Classes"), Classes);
	SurroundingsMaterial->SetVectorParameterValue(TEXT("AreaMin"), FLinearColor(Area.Min.X * TerrainMetersToCentimeters, Area.Min.Y * TerrainMetersToCentimeters, 0.0f, 0.0f));
	SurroundingsMaterial->SetScalarParameterValue(TEXT("AreaSize"), FMath::Max(Area.GetSize().X, Area.GetSize().Y) * TerrainMetersToCentimeters);
	SurroundingsMaterial->SetScalarParameterValue(TEXT("SeaLevel"), (SeaLevel + 0.5) * TerrainMetersToCentimeters);
	for (UProceduralMeshComponent* Chunk : HorizonChunks)
	{
		Chunk->SetMaterial(0, SurroundingsMaterial);
	}
}

FBox2D ABaseTerrainActor::GetSurroundingsArea() const
{
	if (Surroundings.IsEmpty())
	{
		return FBox2D(ForceInit);
	}
	return FBox2D(FVector2D(Surroundings.GetOriginX(), Surroundings.GetOriginY()),
		FVector2D(Surroundings.GetOriginX() + Surroundings.GetWidth(), Surroundings.GetOriginY() + Surroundings.GetDepth()));
}

void ABaseTerrainActor::SetHorizonVisible(bool bVisible)
{
	for (UProceduralMeshComponent* Chunk : HorizonChunks)
	{
		Chunk->SetVisibility(bVisible);
	}
	if (Sea)
	{
		Sea->SetActorHiddenInGame(!bVisible);
	}
	if (Fog)
	{
		Fog->GetComponent()->SetVisibility(bVisible);
	}
}

void ABaseTerrainActor::SetOutsideDim(float Amount)
{
	if (FMath::IsNearlyEqual(Amount, OutsideDim))
	{
		return;
	}
	OutsideDim = Amount;
	if (SurroundingsMaterial)
	{
		SurroundingsMaterial->SetScalarParameterValue(TEXT("Dim"), Amount);
	}
	if (SeaMaterial)
	{
		SeaMaterial->SetScalarParameterValue(TEXT("Dim"), Amount);
	}
	if (Fog)
	{
		Fog->GetComponent()->SetFogDensity(FogDensity * (1.0f - Amount));
	}
}
