#include "BaseTerrainActor.h"

#include "Flight/FlightSimulationSubsystem.h"
#include "HAL/PlatformTime.h"
#include "Materials/MaterialInstanceDynamic.h"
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
	constexpr double TerrainSeaMargin = 1.0;          // m acima do mar em que o relevo fino ainda não entra
	constexpr double TerrainSeaSurface = 1.5;         // m acima do ponto mais baixo que o material trata como mar (a água fica ~0,9 m acima dele)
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

	// O preparo, na ordem: suavizar, relevo fino (fora do mar, que é a parte mais baixa e plana) e o pátio plano.
	const double SeaLevel = Field.MinHeight();
	Terrain::SmoothHeightfield(Field, TerrainSmoothRadius, TerrainBorderBand);
	Terrain::AddMicroRelief(Field, TerrainMicroAmplitude, TerrainMicroWavelength, TerrainMicroSeed, TerrainBorderBand, SeaLevel + TerrainSeaMargin);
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
		const Terrain::FTerrainMeshData Mesh = Terrain::BuildChunkMesh(Field, Chunk, TerrainSkirtDepth);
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

void ABaseTerrainActor::ApplyPhoto(UTexture* Photo, const FBox2D& Area)
{
	UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Effects/M_BaseGround.M_BaseGround"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (!Base || !Photo)
	{
		UE_LOG(LogFlight, Warning, TEXT("Chao da base: sem o M_BaseGround ou sem a foto; fica a cor provisoria (rode Tools/Effects/build.sh)"));
		return;
	}
	PhotoTexture = Photo;
	GroundMaterial = UMaterialInstanceDynamic::Create(Base, this);
	GroundMaterial->SetTextureParameterValue(TEXT("Photo"), Photo);
	GroundMaterial->SetVectorParameterValue(TEXT("AreaMin"), FLinearColor(Area.Min.X * TerrainMetersToCentimeters, Area.Min.Y * TerrainMetersToCentimeters, 0.0f, 0.0f));
	GroundMaterial->SetScalarParameterValue(TEXT("AreaSize"), FMath::Max(Area.GetSize().X, Area.GetSize().Y) * TerrainMetersToCentimeters);
	// O mar é a parte mais baixa e plana do relevo: até 1,5 m acima do ponto mais baixo, o material o trata como água.
	GroundMaterial->SetScalarParameterValue(TEXT("SeaLevel"), (Field.MinHeight() + TerrainSeaSurface) * TerrainMetersToCentimeters);
	for (UProceduralMeshComponent* Chunk : Chunks)
	{
		Chunk->SetMaterial(0, GroundMaterial);
	}
}
