#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Vehicle/VehicleDef.h"

#include "FlightVehicleActor.generated.h"

class UStaticMeshComponent;

/**
 * Foguete provisório: cilindros e um cone da engine nas proporções da definição do veículo. Segue o estado
 * do UFlightSimulationSubsystem a cada quadro e esconde os estágios separados e a carenagem ejetada.
 */
UCLASS()
class ORBITALVENTURES_API AFlightVehicleActor : public AActor
{
	GENERATED_BODY()

public:
	AFlightVehicleActor();

	virtual void Tick(float DeltaSeconds) override;

	void BuildPlaceholder(const Vehicle::FVehicleDef& Definition);

private:
	UStaticMeshComponent* CreatePlaceholderPart(class UStaticMesh* Mesh, double Diameter, double Length, double BaseHeight);

	UPROPERTY()
	TArray<TObjectPtr<UStaticMeshComponent>> StageParts;

	UPROPERTY()
	TObjectPtr<UStaticMeshComponent> FairingPart;
};
