#include "FlightVehicleActor.h"

#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshSocket.h"
#include "Engine/World.h"
#include "Flight/FlightSimulationSubsystem.h"
#include "Math/RotationMatrix.h"

namespace
{
	constexpr double VehicleMetersToCentimeters = 100.0;

	/** Nome de asset a partir do nome nos dados: só letras e números ("Harrier-1 Vac" vira "Harrier1Vac"). */
	FString ToAssetName(const std::string& Name)
	{
		FString Result;
		for (const TCHAR Character : FString(UTF8_TO_TCHAR(Name.c_str())))
		{
			if (FChar::IsAlnum(Character))
			{
				Result.AppendChar(Character);
			}
		}
		return Result;
	}

	/** Carrega /Game/Vehicles/<Folder>/<Asset>.<Asset>; sem o asset, devolve nulo em silêncio. */
	UStaticMesh* LoadVehicleMesh(const FString& Folder, const FString& Asset)
	{
		const FString Path = FString::Printf(TEXT("/Game/Vehicles/%s/%s.%s"), *Folder, *Asset, *Asset);
		return LoadObject<UStaticMesh>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
	}
}

AFlightVehicleActor::AFlightVehicleActor()
{
	PrimaryActorTick.bCanEverTick = true;

	USceneComponent* Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Root->SetMobility(EComponentMobility::Movable);
	RootComponent = Root;
}

void AFlightVehicleActor::BuildFromDefinition(const Vehicle::FVehicleDef& Definition)
{
	const FString VehicleAsset = ToAssetName(Definition.Name);

	double BaseHeight = 0.0;
	for (int32 StageIndex = 0; StageIndex < static_cast<int32>(Definition.Stages.size()); ++StageIndex)
	{
		AddStage(VehicleAsset, StageIndex, Definition.Stages[StageIndex], BaseHeight);
		BaseHeight += Definition.Stages[StageIndex].Length;
	}
	if (Definition.FairingLength > 0.0 && !Definition.Stages.empty())
	{
		AddFairing(VehicleAsset, Definition, BaseHeight);
	}
}

void AFlightVehicleActor::AddStage(const FString& VehicleAsset, int32 StageIndex, const Vehicle::FStageDef& Stage, double BaseHeight)
{
	const FString StageAsset = FString::Printf(TEXT("SM_%s_Stage%d"), *VehicleAsset, StageIndex + 1);
	UStaticMesh* StageMesh = LoadVehicleMesh(VehicleAsset, StageAsset);
	if (!StageMesh)
	{
		UE_LOG(LogFlight, Warning, TEXT("%s nao encontrado: estagio %d provisorio."), *StageAsset, StageIndex + 1);
		StageParts.Add(AddPlaceholderPart(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cylinder.Cylinder")),
			Stage.Diameter, Stage.Length, BaseHeight));
		return;
	}

	UStaticMeshComponent* StagePart = AddPart(StageMesh, RootComponent);
	StagePart->SetRelativeLocation(FVector(0.0, 0.0, BaseHeight * VehicleMetersToCentimeters));
	StageParts.Add(StagePart);

	// Os motores são peças próprias, uma por socket: a quantidade vem dos dados, não da malha.
	const FString EngineAsset = TEXT("SM_") + ToAssetName(Stage.Engine.Name);
	UStaticMesh* EngineMesh = LoadVehicleMesh(TEXT("Engines"), EngineAsset);
	if (!EngineMesh)
	{
		UE_LOG(LogFlight, Warning, TEXT("%s nao encontrado: estagio %d sem motores."), *EngineAsset, StageIndex + 1);
		return;
	}
	for (int32 EngineIndex = 0; EngineIndex < Stage.EngineCount; ++EngineIndex)
	{
		const FName SocketName(*FString::Printf(TEXT("Engine_%02d"), EngineIndex));
		const UStaticMeshSocket* Socket = StageMesh->FindSocket(SocketName);
		if (!Socket)
		{
			UE_LOG(LogFlight, Warning, TEXT("%s nao tem o socket %s."), *StageAsset, *SocketName.ToString());
			continue;
		}
		// Só a posição do socket: pelo contrato, todo socket tem o +Z da peça, e a rotação e a escala que o FBX
		// deixa nos empties não valem.
		UStaticMeshComponent* EnginePart = AddPart(EngineMesh, StagePart);
		EnginePart->SetRelativeLocation(Socket->RelativeLocation);
	}
}

void AFlightVehicleActor::AddFairing(const FString& VehicleAsset, const Vehicle::FVehicleDef& Definition, double BaseHeight)
{
	for (const TCHAR* Half : {TEXT("A"), TEXT("B")})
	{
		const FString FairingAsset = FString::Printf(TEXT("SM_%s_Fairing_%s"), *VehicleAsset, Half);
		UStaticMesh* FairingMesh = LoadVehicleMesh(VehicleAsset, FairingAsset);
		if (!FairingMesh)
		{
			UE_LOG(LogFlight, Warning, TEXT("%s nao encontrado: carenagem provisoria."), *FairingAsset);
			for (UStaticMeshComponent* Part : FairingParts)
			{
				Part->DestroyComponent();
			}
			FairingParts.Reset();
			FairingParts.Add(AddPlaceholderPart(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cone.Cone")),
				Definition.Stages.back().Diameter, Definition.FairingLength, BaseHeight));
			return;
		}
		UStaticMeshComponent* FairingPart = AddPart(FairingMesh, RootComponent);
		FairingPart->SetRelativeLocation(FVector(0.0, 0.0, BaseHeight * VehicleMetersToCentimeters));
		FairingParts.Add(FairingPart);
	}
}

UStaticMeshComponent* AFlightVehicleActor::AddPart(UStaticMesh* Mesh, USceneComponent* Parent)
{
	UStaticMeshComponent* Part = NewObject<UStaticMeshComponent>(this);
	Part->SetMobility(EComponentMobility::Movable);
	Part->SetupAttachment(Parent);
	Part->SetStaticMesh(Mesh);
	Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Part->RegisterComponent();
	AddInstanceComponent(Part);
	return Part;
}

UStaticMeshComponent* AFlightVehicleActor::AddPlaceholderPart(UStaticMesh* Mesh, double Diameter, double Length, double BaseHeight)
{
	UStaticMeshComponent* Part = AddPart(Mesh, RootComponent);
	// As formas básicas da engine medem 100 cm e têm o pivô no centro: escala 1 = 1 m.
	Part->SetRelativeScale3D(FVector(Diameter, Diameter, Length));
	Part->SetRelativeLocation(FVector(0.0, 0.0, (BaseHeight + 0.5 * Length) * VehicleMetersToCentimeters));
	return Part;
}

void AFlightVehicleActor::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	const UWorld* World = GetWorld();
	const UFlightSimulationSubsystem* Flight = World ? World->GetSubsystem<UFlightSimulationSubsystem>() : nullptr;
	if (!Flight || !Flight->HasFlight())
	{
		return;
	}

	SetActorLocationAndRotation(Flight->GetVehicleWorldLocation(), FRotationMatrix::MakeFromZ(Flight->GetVehicleWorldDirection()).Rotator());

	// Provisório até a separação do passo 3: o estágio separado e a carenagem ejetada somem, com os motores.
	const Vehicle::FTelemetry Telemetry = Flight->GetSimulation()->GetTelemetry();
	for (int32 Index = 0; Index < StageParts.Num(); ++Index)
	{
		StageParts[Index]->SetVisibility(Index >= Telemetry.StageIndex, true);
	}
	for (UStaticMeshComponent* Part : FairingParts)
	{
		Part->SetVisibility(Telemetry.bFairingAttached, true);
	}
}
