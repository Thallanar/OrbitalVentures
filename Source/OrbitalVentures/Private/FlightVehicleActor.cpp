#include "FlightVehicleActor.h"

#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Flight/FlightSimulationSubsystem.h"
#include "Math/RotationMatrix.h"

AFlightVehicleActor::AFlightVehicleActor()
{
	PrimaryActorTick.bCanEverTick = true;

	USceneComponent* Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Root->SetMobility(EComponentMobility::Movable);
	RootComponent = Root;
}

void AFlightVehicleActor::BuildPlaceholder(const Vehicle::FVehicleDef& Definition)
{
	UStaticMesh* Cylinder = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	UStaticMesh* Cone = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cone.Cone"));

	double BaseHeight = 0.0;
	for (const Vehicle::FStageDef& Stage : Definition.Stages)
	{
		StageParts.Add(CreatePlaceholderPart(Cylinder, Stage.Diameter, Stage.Length, BaseHeight));
		BaseHeight += Stage.Length;
	}
	if (Definition.FairingLength > 0.0 && !Definition.Stages.empty())
	{
		FairingPart = CreatePlaceholderPart(Cone, Definition.Stages.back().Diameter, Definition.FairingLength, BaseHeight);
	}
}

UStaticMeshComponent* AFlightVehicleActor::CreatePlaceholderPart(UStaticMesh* Mesh, double Diameter, double Length, double BaseHeight)
{
	UStaticMeshComponent* Part = NewObject<UStaticMeshComponent>(this);
	Part->SetMobility(EComponentMobility::Movable);
	Part->SetupAttachment(RootComponent);
	Part->SetStaticMesh(Mesh);
	Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	// As formas básicas da engine medem 100 cm e têm o pivô no centro: escala 1 = 1 m.
	Part->SetRelativeScale3D(FVector(Diameter, Diameter, Length));
	Part->SetRelativeLocation(FVector(0.0, 0.0, (BaseHeight + 0.5 * Length) * 100.0));
	Part->RegisterComponent();
	AddInstanceComponent(Part);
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

	const Vehicle::FTelemetry Telemetry = Flight->GetSimulation()->GetTelemetry();
	for (int32 Index = 0; Index < StageParts.Num(); ++Index)
	{
		StageParts[Index]->SetVisibility(Index >= Telemetry.StageIndex);
	}
	if (FairingPart)
	{
		FairingPart->SetVisibility(Telemetry.bFairingAttached);
	}
}
