#include "BaseTerrainActor.h"

#include "Flight/FlightSimulationSubsystem.h"
#include "HAL/PlatformTime.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/ExponentialHeightFog.h"
#include "EngineUtils.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "Orbital/Constants.h"
#include "ProceduralMeshComponent.h"
#include "Async/ParallelFor.h"
#include "GroundPhoto.h"
#include "Terrain/GroundRules.h"
#include "Terrain/Rivers.h"
#include "Terrain/Shoreline.h"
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
	constexpr double SurroundingsSmoothRadius = 60.0; // m: o relevo do entorno, a cada 25 m, também mostrava os triângulos do Cesium
	constexpr double SurroundingsBorderBand = 2500.0; // m na borda do entorno em que o chão desce até sumir sob o mar
	constexpr double TerrainCoastSmooth = 40.0;       // m: arredonda as quinas da costa do relevo mundial (uns 30 m)
	constexpr double SurroundingsRiverMargin = 15.0;  // m de margem sob a água nos rios do entorno (veja BuildSurroundings)
	constexpr double RiverMapReach = 5.0;             // m além da beira que a superfície da água do mapa cobre
	constexpr double RiverFlowSmoothing = 12.0;       // m de desfoque da direção da correnteza (veja BuildRiverWater)
	constexpr double SurroundingsCoastSmooth = 80.0;  // m: a costa do entorno, numa grade de 25 m, precisa de um desfoque maior
	constexpr double SurroundingsDrop = 0.5;          // m que o entorno fica abaixo do mapa, escondido sob a saia dele
	constexpr double SeaInnerHalfSize = 12000.0;    // m: a grade fina do mar cobre o entorno inteiro (20 km)
	constexpr double SeaInnerStep = 200.0;          // m: os quadrados perto do mapa
	constexpr double SeaMiddleEdge = 30000.0;       // m: as linhas de fora, cada vez mais largas, até a borda
	constexpr double SeaFarEdge = 60000.0;
	constexpr double SeaHalfSize = 150000.0;        // m: o plano do mar passa do horizonte em qualquer vista da base (com 40 km, a borda dele aparecia)
	constexpr int32 HabitatMapSize = 1024;          // px do mapa de ambientes da vegetação: uns 5 m por pixel no mapa de 5 km
	constexpr double SeaAboveSurface = 0.1;         // m acima da superfície do mar do relevo: um mar só, dentro e fora do mapa
	// A distância à costa do mar vivo e da beira d'água: o entorno inteiro (20 km) em 2048 células de ~10 m. Até 3 km
	// mar adentro: além disso, o mar é só mar aberto. Na borda do mapa, a do mapa se mistura com a do entorno.
	constexpr int32 ShoreTextureSize = 2048;
	constexpr double ShoreMaxDistance = 3000.0;
	constexpr double ShoreBlendBand = 150.0;
	// O chão por regras: o mapa em 2048 pixels (2,4 m, mais fino que os 4,9 m do mapa tirado da foto) e o entorno em 1024
	// (19,5 m, visto só de longe). A guia gira em volta do brilho médio da foto em terra (MACRO_MEAN no
	// Tools/Effects/make_effects.py), que o material divide de volta.
	constexpr int32 RuleMapSize = 2048;
	constexpr int32 RuleSurroundingsSize = 1024;
	constexpr double RuleGuideMean = 0.067;
	// Um quadro longo demais (o jogo travou, ou o tempo muito acelerado) não vira um salto das ondas.
	constexpr double SeaMaxStep = 1.0;
	constexpr float FogStartDistance = 4000.0f;     // m: só a distância fica enevoada; a névoa densa da primeira versão tomava o horizonte
	constexpr float FogDensity = 0.02f;
	constexpr float FogHeightFalloff = 0.2f;
	// A neblina da chuva (SetRainFog): numa camada de uns 100 m sobre o chão, com o cinza da chuva, desde a câmera. A
	// densidade cai com a distância do olho ao ponto olhado: o caminho até o chão atravessa a mesma "espessura" de
	// neblina em qualquer zoom (com uma densidade fixa, de 2 km a tela ficava toda cinza), e de perto ela é leve. A
	// primeira versão começava a névoa a uma distância da câmera, e de longe a borda dela virava um semicírculo no chão.
	constexpr float RainFogThickness = 18.0f;    // densidade × m: no temporal, o ponto olhado fica bem enevoado
	constexpr float RainFogNearDistance = 300.0f;  // m: mais perto que isso, a densidade não sobe mais...
	constexpr float RainFogFarDistance = 8000.0f;  // ...e mais longe, não cai mais: no modo mapa, a neblina sumia
	constexpr float RainFogHeightFalloff = 0.1f;
	// No modo mapa, visto quase de cima, a câmera atravessava pouco da camada baixa, e a neblina sumia: lá ela é mais
	// alta. Com 0,02, o mapa (já com a exposição mais baixa) ficava quase preto no temporal.
	constexpr float RainFogMapDensity = 0.006f;
	constexpr float RainFogMapHeightFalloff = 0.03f;
	const FLinearColor RainFogColor(0.42f, 0.45f, 0.48f);
	// O nevoeiro (SetRainFog, FogBank): a nuvem no chão, densa desde perto e em qualquer zoom, mais clara que a chuva.
	// De perto, a densidade sobe com o inverso da distância (com 0,04 fixo, a 60 m de altura a plataforma ficava nítida);
	// de longe, ela fica em FogBankDensity, e o mapa aparece como sob um lençol.
	constexpr float FogBankThickness = 40.0f;  // densidade × m
	constexpr float FogBankDensity = 0.04f;
	constexpr float FogBankMaxDensity = 0.3f;
	constexpr float FogBankMapDensity = 0.005f;
	constexpr float FogBankHeightFalloff = 0.08f;
	const FLinearColor FogBankColor(1.5f, 1.53f, 1.58f);  // acima de 1: com 0,85, o nevoeiro saía cinza, como fumaça
	const FLinearColor ClearFogColor(0.447f, 0.638f, 1.0f);  // o padrão da Unreal
	// Cor provisória, até o material do passo 4c: um verde-oliva fosco, perto do mato seco do platô.
	const FLinearColor TerrainPlaceholderColor(0.16f, 0.18f, 0.10f);
}

ABaseTerrainActor::ABaseTerrainActor()
{
	// Só o relógio das ondas anda no Tick. -SeaTimeStart=<s> o começa adiantado, para conferir a água numa partida longa
	// sem esperar (o fluxo dos rios já se perdeu depois de minutos de jogo, por um erro que só crescia com o tempo).
	PrimaryActorTick.bCanEverTick = true;
	FParse::Value(FCommandLine::Get(), TEXT("SeaTimeStart="), SeaTime);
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

bool ABaseTerrainActor::Build(const FString& HeightfieldPath, const FBox2D& FlatArea, const FString& RiversPath)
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
	// A costa: o mar vai para o fundo, abaixo do plano de água do horizonte, que então cobre o mar inteiro com um tom só,
	// e a terra encontra a água numa praia com as quinas do relevo mundial arredondadas (veja Terrain::ShapeCoast).
	Terrain::FCoastShape Coast;
	Coast.Threshold = Field.MinHeight() + TerrainSeaThreshold;
	Coast.WaterLevel = SeaLevel + SeaAboveSurface;
	Coast.FloorHeight = Field.MinHeight() - TerrainSeaSink;
	Coast.SmoothRadius = TerrainCoastSmooth;
	Terrain::ShapeCoast(Field, Coast, &MapShore);
	// Os rios, depois da costa: o leito é escavado até o mar, e a água deles nunca fica abaixo da do mar.
	std::string RiverError;
	if (!RiversPath.IsEmpty() && Terrain::LoadRivers(TCHAR_TO_UTF8(*RiversPath), SiteRivers, &RiverError))
	{
		Terrain::FRiverCarve Carve;
		Carve.SeaWater = SeaLevel + SeaAboveSurface;
		RiverPaths = Terrain::CarveRivers(Field, SiteRivers, Carve, &RiverFields);
		// O mar sobe pelos estuários: onde o rio já está no nível dele, o canal é mar (veja Terrain::MergeEstuaries).
		Terrain::MergeEstuaries(MapShore, RiverFields, Carve.SeaWater);
		UE_LOG(LogFlight, Display, TEXT("Rios do sitio: %d cursos d'agua escavados"), static_cast<int32>(RiverPaths.size()));
	}
	else if (!RiversPath.IsEmpty())
	{
		UE_LOG(LogFlight, Warning, TEXT("Rios do sitio: %s"), UTF8_TO_TCHAR(RiverError.c_str()));
	}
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

	if (!RiverFields.IsEmpty())
	{
		// A água cobre o leito um pouco além da beira (FRiverCarve::Margin): o material recorta a beira.
		MapRiver = BuildRiverWater(RiverFields, RiverMapReach, nullptr, 0.0, true);
	}

	UE_LOG(LogFlight, Display, TEXT("Chao da base: %d x %d m em %d blocos, %lld triangulos; alturas de %.1f a %.1f m; preparo %.2f s, malha %.2f s"),
		FMath::RoundToInt32(Field.GetWidth()), FMath::RoundToInt32(Field.GetDepth()), Chunks.Num(), Triangles,
		Field.MinHeight(), Field.MaxHeight(), ShapeTime - StartTime, FPlatformTime::Seconds() - ShapeTime);
	return true;
}

ABaseTerrainActor::FRiverWater ABaseTerrainActor::BuildRiverWater(const Terrain::FRiverFields& Fields, double Reach,
	const Terrain::FRiverBounds* Exclude, double ZOffset, bool bVisible)
{
	FRiverWater Water;
	const Terrain::FTerrainMeshData Mesh = Terrain::BuildRiverSurface(Fields, Reach, Exclude, ZOffset);
	if (Mesh.Triangles.empty())
	{
		return Water;
	}

	// Os campos numa textura do tamanho da grade, um texel por ponto: R a distância até a beira (limitada), G e B a
	// correnteza, A a meia largura. Meia precisão; o material lê os texels à mão (Load), sem mipmaps.
	const Terrain::FHeightfield& Banks = Fields.Banks;
	const int32 Columns = Banks.GetColumns();
	const int32 Rows = Banks.GetRows();
	// A correnteza desfocada: num encontro, a direção mudava de uma vez entre os dois rios, e o desenho levado por ela
	// saltava ao cruzar essa linha. Desfocada, ela vira aos poucos, como numa confluência de verdade.
	Terrain::FHeightfield FlowX = Fields.DirX;
	Terrain::FHeightfield FlowY = Fields.DirY;
	Terrain::SmoothHeightfield(FlowX, RiverFlowSmoothing, 0.0);
	Terrain::SmoothHeightfield(FlowY, RiverFlowSmoothing, 0.0);
	Water.Fields = UTexture2D::CreateTransient(Columns, Rows, PF_FloatRGBA);
	if (Water.Fields)
	{
		Water.Fields->SRGB = false;
		Water.Fields->Filter = TF_Nearest;
		FTexture2DMipMap& Mip = Water.Fields->GetPlatformData()->Mips[0];
		Mip.BulkData.Lock(LOCK_READ_WRITE);
		FFloat16* Texels = reinterpret_cast<FFloat16*>(Mip.BulkData.Realloc(static_cast<int64>(Columns) * Rows * 4 * sizeof(FFloat16)));
		for (int32 Row = 0; Row < Rows; ++Row)
		{
			for (int32 Column = 0; Column < Columns; ++Column)
			{
				FFloat16* Texel = Texels + (static_cast<int64>(Row) * Columns + Column) * 4;
				Texel[0] = FFloat16(FMath::Clamp(Banks.At(Column, Row), -1000.0f, 1000.0f));
				Texel[1] = FFloat16(FlowX.At(Column, Row));
				Texel[2] = FFloat16(FlowY.At(Column, Row));
				Texel[3] = FFloat16(Fields.HalfWidth.At(Column, Row));
			}
		}
		Mip.BulkData.Unlock();
		Water.Fields->UpdateResource();
		RiverObjects.Add(Water.Fields);
	}
	if (UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Effects/M_River.M_River"), nullptr, LOAD_NoWarn | LOAD_Quiet))
	{
		Water.Material = UMaterialInstanceDynamic::Create(Base, this);
		// O centro do texel (i, j) é o ponto (i, j) da grade.
		const double Spacing = Banks.GetSpacing();
		Water.Material->SetTextureParameterValue(TEXT("RiverFields"), Water.Fields);
		Water.Material->SetVectorParameterValue(TEXT("RiverMin"), FLinearColor((Banks.GetOriginX() - 0.5 * Spacing) * TerrainMetersToCentimeters,
			(Banks.GetOriginY() - 0.5 * Spacing) * TerrainMetersToCentimeters, 0.0f, 0.0f));
		Water.Material->SetVectorParameterValue(TEXT("RiverSize"), FLinearColor(Columns * Spacing * TerrainMetersToCentimeters,
			Rows * Spacing * TerrainMetersToCentimeters, 0.0f, 0.0f));
		SetShoreParameters(Water.Material);
		RiverObjects.Add(Water.Material);
	}

	TArray<FVector> Positions;
	TArray<FVector> Normals;
	TArray<FVector2D> UVs;
	for (const Terrain::FTerrainVertex& Vertex : Mesh.Vertices)
	{
		Positions.Add(FVector(Vertex.X, Vertex.Y, Vertex.Z) * TerrainMetersToCentimeters);
		Normals.Add(FVector::UpVector);
		UVs.Add(FVector2D(Vertex.U, Vertex.V));
	}
	TArray<int32> Indices;
	for (const int32_t Index : Mesh.Triangles)
	{
		Indices.Add(Index);
	}
	TArray<FProcMeshTangent> Tangents;
	Tangents.Init(FProcMeshTangent(1.0f, 0.0f, 0.0f), Positions.Num());
	Water.Surface = NewObject<UProceduralMeshComponent>(this);
	Water.Surface->SetupAttachment(RootComponent);
	// A água do mapa tem colisão só para consultas no canal de visibilidade: o raio da câmera da base (FBaseCamera::
	// GroundHeight) para na superfície, e não no fundo do leito, 2 a 4 m abaixo; sem isso, a câmera despencava ao passar
	// sobre um rio, como no furo do pátio. A do entorno, fora da área da câmera, fica sem colisão.
	Water.Surface->CreateMeshSection(0, Positions, Indices, Normals, UVs, TArray<FColor>(), Tangents, bVisible);
	if (bVisible)
	{
		Water.Surface->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
		Water.Surface->SetCollisionResponseToAllChannels(ECR_Ignore);
		Water.Surface->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	}
	else
	{
		Water.Surface->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	}
	Water.Surface->SetCastShadow(false);
	Water.Surface->SetAffectDynamicIndirectLighting(false);
	Water.Surface->SetAffectDistanceFieldLighting(false);
	if (Water.Material)
	{
		Water.Surface->SetMaterial(0, Water.Material);
	}
	Water.Surface->SetVisibility(bVisible);
	Water.Surface->RegisterComponent();
	RiverObjects.Add(Water.Surface);
	UE_LOG(LogFlight, Display, TEXT("Rios do sitio: agua %s em %d triangulos"), bVisible ? TEXT("do mapa") : TEXT("do entorno"),
		static_cast<int32>(Mesh.Triangles.size() / 3));
	return Water;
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
	SetShoreParameters(GroundMaterial);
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
	// O entorno é desenhado SurroundingsDrop abaixo do mapa: a água dele fica essa altura acima, nas contas do relevo.
	Terrain::FCoastShape Coast;
	Coast.Threshold = SeaLevel - TerrainSeaFloorToSurface + TerrainSeaThreshold;
	Coast.WaterLevel = SeaLevel + SeaAboveSurface + SurroundingsDrop;
	Coast.FloorHeight = SeaFloor;
	Coast.SmoothRadius = SurroundingsCoastSmooth;
	Terrain::ShapeCoast(Surroundings, Coast, &SurroundingsShore);
	if (!SiteRivers.empty())
	{
		// Os mesmos rios no entorno, na grade de 25 m: a margem sob a água fica mais larga, para a grade grossa não
		// deixar o chão acima da água junto de um córrego estreito.
		Terrain::FRiverCarve RiverCarve;
		RiverCarve.SeaWater = Coast.WaterLevel;
		RiverCarve.Spacing = 5.0;
		RiverCarve.Margin = SurroundingsRiverMargin;
		RiverCarve.BankSlope = 0.15;
		SurroundingsRiverPaths = Terrain::CarveRivers(Surroundings, SiteRivers, RiverCarve, &SurroundingsRiverFields);
		Terrain::MergeEstuaries(SurroundingsShore, SurroundingsRiverFields, RiverCarve.SeaWater);
	}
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

	if (!SurroundingsRiverFields.IsEmpty())
	{
		// O entorno é desenhado SurroundingsDrop abaixo do mapa; a água dele também. A grade é de 25 m: a superfície
		// cobre os quadrados que tocam a água.
		const Terrain::FRiverBounds Inner{Area.Min.X, Area.Min.Y, Area.Max.X, Area.Max.Y};
		HorizonRiver = BuildRiverWater(SurroundingsRiverFields, Surroundings.GetSpacing(), &Inner, -SurroundingsDrop, false);
	}

	// O mar até o horizonte: uma grade na superfície do mar, que cobre o mar inteiro (afundado no relevo), fina perto do
	// mapa e larga longe (veja Terrain::BuildSeaMesh). Com o relevo desentortado, o mar é plano, e ele não cobre o
	// litoral distante.
	const Terrain::FTerrainMeshData SeaGrid = Terrain::BuildSeaMesh(SeaLevel + SeaAboveSurface, SeaInnerHalfSize, SeaInnerStep,
		{SeaMiddleEdge, SeaFarEdge, SeaHalfSize});
	TArray<FVector> SeaPositions;
	TArray<FVector> SeaNormals;
	for (const Terrain::FTerrainVertex& Vertex : SeaGrid.Vertices)
	{
		SeaPositions.Add(FVector(Vertex.X, Vertex.Y, Vertex.Z) * TerrainMetersToCentimeters);
		SeaNormals.Add(FVector::UpVector);
	}
	TArray<int32> SeaIndices;
	for (const int32_t Index : SeaGrid.Triangles)
	{
		SeaIndices.Add(Index);
	}
	TArray<FProcMeshTangent> SeaTangents;
	SeaTangents.Init(FProcMeshTangent(1.0f, 0.0f, 0.0f), SeaPositions.Num());
	Sea = NewObject<UProceduralMeshComponent>(this);
	Sea->SetupAttachment(RootComponent);
	Sea->CreateMeshSection(0, SeaPositions, SeaIndices, SeaNormals, TArray<FVector2D>(), TArray<FColor>(), SeaTangents, false);
	Sea->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	// O mar não faz sombra (é a superfície mais baixa da cena) e fica fora da luz indireta do Lumen: o mar na cena do
	// Lumen custava 0,4 ms de GPU, e a luz que a água devolve aos objetos é pouca.
	Sea->SetCastShadow(false);
	Sea->SetAffectDynamicIndirectLighting(false);
	Sea->SetAffectDistanceFieldLighting(false);
	if (UMaterialInterface* SeaBase = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Effects/M_BaseSea.M_BaseSea"), nullptr, LOAD_NoWarn | LOAD_Quiet))
	{
		// Uma instância própria: o modo mapa escurece o mar (o parâmetro Dim).
		SeaMaterial = UMaterialInstanceDynamic::Create(SeaBase, this);
		Sea->SetMaterial(0, SeaMaterial);
	}
	Sea->SetVisibility(false);
	Sea->RegisterComponent();

	// A distância à costa que o relevo usou (Terrain::ShapeCoast), na textura que o mar e o chão leem: o mar se
	// recorta na distância zero, e o chão pinta a areia molhada por ela. Assim a beira d'água é a mesma curva suave nos
	// dois, a cada pixel.
	const FBox2D OuterArea = GetSurroundingsArea();
	if (Sea && OuterArea.bIsValid)
	{
		const double ShoreStart = FPlatformTime::Seconds();
		ApplyShore(Terrain::ResampleShore(MapShore, SurroundingsShore, ShoreBlendBand, OuterArea.Min.X, OuterArea.Min.Y,
			FMath::Max(OuterArea.GetSize().X, OuterArea.GetSize().Y), ShoreTextureSize, ShoreMaxDistance,
			RiverFields.IsEmpty() ? nullptr : &RiverFields.Banks, SurroundingsRiverFields.IsEmpty() ? nullptr : &SurroundingsRiverFields.Banks));
		UE_LOG(LogFlight, Display, TEXT("Mar da base: textura da costa em %.2f s"), FPlatformTime::Seconds() - ShoreStart);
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

void ABaseTerrainActor::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	// O relógio das ondas: o tempo do jogo, com a mesma aceleração do voo, e o mesmo passo fixo dele nos vídeos
	// (1/30 s por quadro, por mais que o quadro demore a ser gravado): com o relógio real, as ondas saltavam no vídeo.
	const UFlightSimulationSubsystem* Flight = GetWorld()->GetSubsystem<UFlightSimulationSubsystem>();
	const double Warp = Flight ? Flight->GetTimeWarp() : 1.0;
	const double FixedStep = Flight ? Flight->GetFixedFrameStep() : 0.0;
	SeaTime += FixedStep > 0.0 ? FixedStep : FMath::Min(static_cast<double>(DeltaSeconds) * Warp, SeaMaxStep);
	// O brilho do Sol na água precisa da direção dele, para onde a luz vem.
	if (!SunLight.IsValid())
	{
		TActorIterator<ADirectionalLight> It(GetWorld());
		SunLight = It ? *It : nullptr;
	}
	const FVector ToSun = SunLight.IsValid() ? -SunLight->GetActorForwardVector() : FVector::UpVector;
	// O mar só na vista da base; os rios, sempre, porque são parte do mapa.
	for (UMaterialInstanceDynamic* Water : {SeaMaterial.Get(), MapRiver.Material.Get(), HorizonRiver.Material.Get()})
	{
		if (!Water || (Water == SeaMaterial && !(Sea && Sea->IsVisible())))
		{
			continue;
		}
		Water->SetScalarParameterValue(TEXT("SeaTime"), static_cast<float>(SeaTime));
		Water->SetVectorParameterValue(TEXT("SunDirection"), FLinearColor(ToSun.X, ToSun.Y, ToSun.Z, 0.0f));
	}
}

void ABaseTerrainActor::ApplyShore(const Terrain::FShoreDistance& Shore)
{
	if (Shore.IsEmpty())
	{
		return;
	}
	// Meia precisão basta: perto da costa, onde a espuma mora, o passo é de milímetros; a 3 km, de 2 m. Dois canais: R
	// a distância à costa, G a distância à beira dos rios (sem rios, o limite: longe de tudo).
	const std::vector<std::vector<float>> Mips = Terrain::BuildShoreMips(Shore);
	const std::vector<std::vector<float>> RiverMips = Terrain::BuildGridMips(
		Shore.River.empty() ? std::vector<float>(Shore.Meters.size(), static_cast<float>(ShoreMaxDistance)) : Shore.River, Shore.Size);
	ShoreTexture = UTexture2D::CreateTransient(Shore.Size, Shore.Size, PF_G16R16F);
	if (!ShoreTexture)
	{
		return;
	}
	ShoreTexture->SRGB = false;
	ShoreTexture->AddressX = TA_Clamp;
	ShoreTexture->AddressY = TA_Clamp;
	ShoreTexture->Filter = TF_Trilinear;
	FTexturePlatformData* Data = ShoreTexture->GetPlatformData();
	int32 Side = Shore.Size;
	for (int32 Mip = 0; Mip < static_cast<int32>(Mips.size()); ++Mip)
	{
		FTexture2DMipMap* MipMap = Mip == 0 ? &Data->Mips[0] : new FTexture2DMipMap(Side, Side);
		if (Mip > 0)
		{
			Data->Mips.Add(MipMap);
		}
		MipMap->SizeX = Side;
		MipMap->SizeY = Side;
		MipMap->BulkData.Lock(LOCK_READ_WRITE);
		FFloat16* Texels = reinterpret_cast<FFloat16*>(MipMap->BulkData.Realloc(static_cast<int64>(Side) * Side * 2 * sizeof(FFloat16)));
		for (int64 Index = 0; Index < static_cast<int64>(Side) * Side; ++Index)
		{
			Texels[Index * 2] = FFloat16(Mips[Mip][Index]);
			Texels[Index * 2 + 1] = FFloat16(RiverMips[Mip][Index]);
		}
		MipMap->BulkData.Unlock();
		Side = FMath::Max(1, Side / 2);
	}
	ShoreTexture->UpdateResource();

	ShoreMin = FVector2D(Shore.OriginX, Shore.OriginY) * TerrainMetersToCentimeters;
	ShoreSize = Shore.GetExtent() * TerrainMetersToCentimeters;
	ShoreCells = Shore.Size;
	SetShoreParameters(SeaMaterial);
	SetShoreParameters(GroundMaterial);
	SetShoreParameters(SurroundingsMaterial);
	SetShoreParameters(MapRiver.Material);
	SetShoreParameters(HorizonRiver.Material);
	UE_LOG(LogFlight, Display, TEXT("Mar da base: distancia a costa em %d x %d celulas de %.1f m"), Shore.Size, Shore.Size, Shore.Spacing);
}

void ABaseTerrainActor::SetShoreParameters(UMaterialInstanceDynamic* Material) const
{
	if (!Material || !ShoreTexture)
	{
		return;
	}
	// A textura cobre o quadrado do entorno: U anda com X, V com Y (a linha da grade é o Y).
	Material->SetTextureParameterValue(TEXT("Shore"), ShoreTexture);
	Material->SetVectorParameterValue(TEXT("ShoreMin"), FLinearColor(ShoreMin.X, ShoreMin.Y, 0.0f, 0.0f));
	Material->SetScalarParameterValue(TEXT("ShoreSize"), ShoreSize);
	Material->SetScalarParameterValue(TEXT("ShoreCells"), ShoreCells);
	Material->SetScalarParameterValue(TEXT("ShoreReady"), 1.0f);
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
	SetShoreParameters(SurroundingsMaterial);
	for (UProceduralMeshComponent* Chunk : HorizonChunks)
	{
		Chunk->SetMaterial(0, SurroundingsMaterial);
	}
}

Terrain::FHabitatMap ABaseTerrainActor::BuildHabitats(const Terrain::FBiomeSet& Biomes, const std::vector<uint8_t>& ClassMap,
	int32 MapSize, const FBox2D& MapArea) const
{
	Terrain::FHabitatInputs Inputs;
	Inputs.Field = &Field;
	Inputs.Shore = MapShore.IsEmpty() ? nullptr : &MapShore;
	Inputs.RiverBanks = RiverFields.IsEmpty() ? nullptr : &RiverFields.Banks;
	Inputs.WaterLevel = SeaLevel + SeaAboveSurface;
	Inputs.Classes = &ClassMap;
	Inputs.ClassSize = MapSize;
	Inputs.MinX = MapArea.Min.X;
	Inputs.MinY = MapArea.Min.Y;
	Inputs.Extent = FMath::Max(MapArea.GetSize().X, MapArea.GetSize().Y);
	const Terrain::FRowRunner Parallel = [](int Count, const std::function<void(int)>& Body)
	{
		ParallelFor(Count, [&Body](int32 Index) { Body(Index); });
	};
	return Terrain::BuildHabitatMap(Biomes, Inputs, HabitatMapSize, Parallel);
}

std::vector<uint8_t> ABaseTerrainActor::BuildRuleGround(const TArray<FBox2D>& Clearings, int32& OutMapSize)
{
	OutMapSize = 0;
	if (Field.IsEmpty())
	{
		return {};
	}
	const double StartTime = FPlatformTime::Seconds();
	std::vector<Terrain::FTerrainRect> Rects;
	for (const FBox2D& Box : Clearings)
	{
		Rects.push_back({Box.Min.X, Box.Min.Y, Box.Max.X, Box.Max.Y});
	}
	// As linhas da imagem são independentes: o ParallelFor da Unreal as divide entre os núcleos.
	const Terrain::FRowRunner Parallel = [](int Count, const std::function<void(int)>& Body)
	{
		ParallelFor(Count, [&Body](int32 Index) { Body(Index); });
	};
	const Terrain::FGroundRuleSet Rules;

	const FBox2D Area = GetArea();
	const double Extent = FMath::Max(Area.GetSize().X, Area.GetSize().Y);
	const Terrain::FGroundMaps Map = Terrain::BuildRuleGroundMaps(Field, MapShore, SeaLevel + SeaAboveSurface,
		Area.Min.X, Area.Min.Y, Extent, RuleMapSize, Rects, Rules, RuleGuideMean, Parallel, RiverFields.IsEmpty() ? nullptr : &RiverFields.Banks);
	ApplyPhoto(FGroundPhoto::MakeTextureFromRgba(Map.Guide, Map.Size, true), FGroundPhoto::MakeTextureFromRgba(Map.Classes, Map.Size, false),
		FBox2D(Area.Min, Area.Min + FVector2D(Extent)));
	const double MapTime = FPlatformTime::Seconds();

	const FBox2D Outer = GetSurroundingsArea();
	if (Outer.bIsValid)
	{
		const double OuterExtent = FMath::Max(Outer.GetSize().X, Outer.GetSize().Y);
		// O entorno é desenhado SurroundingsDrop abaixo do mapa: a água dele fica essa altura acima, nas contas do relevo.
		const Terrain::FGroundMaps Around = Terrain::BuildRuleGroundMaps(Surroundings, SurroundingsShore,
			SeaLevel + SeaAboveSurface + SurroundingsDrop, Outer.Min.X, Outer.Min.Y, OuterExtent, RuleSurroundingsSize, Rects,
			Rules, RuleGuideMean, Parallel, SurroundingsRiverFields.IsEmpty() ? nullptr : &SurroundingsRiverFields.Banks);
		ApplySurroundingsPhoto(FGroundPhoto::MakeTextureFromRgba(Around.Guide, Around.Size, true),
			FGroundPhoto::MakeTextureFromRgba(Around.Classes, Around.Size, false), FBox2D(Outer.Min, Outer.Min + FVector2D(OuterExtent)));
	}
	UE_LOG(LogFlight, Display, TEXT("Chao por regras: mapa em %d px (%.2f s), entorno em %d px (%.2f s)"),
		Map.Size, MapTime - StartTime, RuleSurroundingsSize, FPlatformTime::Seconds() - MapTime);
	OutMapSize = Map.Size;
	return Map.Classes;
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
	if (HorizonRiver.Surface)
	{
		HorizonRiver.Surface->SetVisibility(bVisible);
	}
	for (UProceduralMeshComponent* Chunk : HorizonChunks)
	{
		Chunk->SetVisibility(bVisible);
	}
	if (Sea)
	{
		Sea->SetVisibility(bVisible);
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
	UpdateFog();
}

void ABaseTerrainActor::SetWeather(float SeasonLush, float Wetness, float Haze)
{
	for (UMaterialInstanceDynamic* Material : {GroundMaterial.Get(), SurroundingsMaterial.Get()})
	{
		if (Material)
		{
			Material->SetScalarParameterValue(TEXT("SeasonLush"), SeasonLush);
			Material->SetScalarParameterValue(TEXT("Wetness"), Wetness);
		}
	}
	WeatherHaze = FMath::Max(Haze, 0.0f);
	UpdateFog();
}

void ABaseTerrainActor::SetClouds(float Coverage, float Darkness, float WindX, float WindY, float Time)
{
	for (UMaterialInstanceDynamic* Material : {GroundMaterial.Get(), SurroundingsMaterial.Get()})
	{
		if (Material)
		{
			Material->SetScalarParameterValue(TEXT("Coverage"), Coverage);
			Material->SetScalarParameterValue(TEXT("CloudDarkness"), Darkness);
			Material->SetScalarParameterValue(TEXT("WindX"), WindX);
			Material->SetScalarParameterValue(TEXT("WindY"), WindY);
			Material->SetScalarParameterValue(TEXT("CloudTime"), Time);
		}
	}
}

void ABaseTerrainActor::SetRainFog(float Rain, float FogBank, float ViewDistanceMeters)
{
	RainFog = FMath::Clamp(Rain, 0.0f, 1.0f);
	FogBankAmount = FMath::Clamp(FogBank, 0.0f, 1.0f);
	RainFogViewDistance = ViewDistanceMeters;
	UpdateFog();
}

void ABaseTerrainActor::UpdateFog()
{
	// A névoa do tempo (o céu fechado) soma à de sempre, e o modo mapa tira as duas. A da chuva fica também no modo mapa:
	// é ela que diz, de longe, que está chovendo.
	if (Fog)
	{
		UExponentialHeightFogComponent* Component = Fog->GetComponent();
		const float Start = FMath::Lerp(FogStartDistance, 0.0f, FMath::Max(FMath::Min(1.0f, 3.0f * RainFog), FogBankAmount));
		Component->SetStartDistance(Start * TerrainMetersToCentimeters);
		// Com chuva, a névoa de sempre dá lugar à da chuva: as duas juntas, desde perto, tomavam a tela.
		const float Raining = FMath::Min(1.0f, 3.0f * RainFog);
		const float ClearDensity = FogDensity * (1.0f + WeatherHaze) * (1.0f - OutsideDim);
		const float RainDensity = FMath::Lerp(RainFogThickness / FMath::Clamp(RainFogViewDistance, RainFogNearDistance, RainFogFarDistance),
			RainFogMapDensity, OutsideDim) * RainFog;
		// O nevoeiro toma o lugar das duas na medida dele.
		const float NearBank = FMath::Clamp(FogBankThickness / FMath::Max(RainFogViewDistance, 1.0f), FogBankDensity, FogBankMaxDensity);
		const float BankDensity = FMath::Lerp(NearBank, FogBankMapDensity, OutsideDim);
		Component->SetFogDensity(FMath::Lerp(FMath::Lerp(ClearDensity, RainDensity, Raining), BankDensity, FogBankAmount));
		const float RainFalloff = FMath::Lerp(FogHeightFalloff, FMath::Lerp(RainFogHeightFalloff, RainFogMapHeightFalloff, OutsideDim), Raining);
		Component->SetFogHeightFalloff(FMath::Lerp(RainFalloff, FMath::Lerp(FogBankHeightFalloff, RainFogMapHeightFalloff, OutsideDim), FogBankAmount));
		Component->SetFogInscatteringColor(FMath::Lerp(FMath::Lerp(ClearFogColor, RainFogColor, Raining), FogBankColor, FogBankAmount));
	}
}
