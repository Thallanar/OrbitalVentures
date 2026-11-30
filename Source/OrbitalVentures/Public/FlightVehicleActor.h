#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Vehicle/VehicleDef.h"

#include "FlightVehicleActor.generated.h"

class UStaticMesh;
class UStaticMeshComponent;

/**
 * O foguete no mundo: segue o estado do UFlightSimulationSubsystem a cada quadro e esconde os estágios
 * separados e a carenagem ejetada.
 *
 * As peças vêm dos assets do contrato de modelagem (docs/Arte/ContratoDeModelagem.md), achados pelo nome:
 * o veículo "Kestrel 9" usa /Game/Vehicles/Kestrel9/SM_Kestrel9_Stage1 e assim por diante, e o motor
 * "Harrier-1 Vac" usa /Game/Vehicles/Engines/SM_Harrier1Vac, posto na posição dos sockets Engine_NN do estágio. Cada peça
 * tem o pivô no plano de referência inferior, então empilhar os comprimentos dos dados põe tudo no lugar. Sem o
 * asset, a peça vira um cilindro ou cone provisório nas medidas dos dados.
 */
UCLASS()
class ORBITALVENTURES_API AFlightVehicleActor : public AActor
{
	GENERATED_BODY()

public:
	AFlightVehicleActor();

	virtual void Tick(float DeltaSeconds) override;

	void BuildFromDefinition(const Vehicle::FVehicleDef& Definition);

private:
	UStaticMeshComponent* AddPart(UStaticMesh* Mesh, USceneComponent* Parent);
	UStaticMeshComponent* AddPlaceholderPart(UStaticMesh* Mesh, double Diameter, double Length, double BaseHeight);
	void AddStage(const FString& VehicleAsset, int32 StageIndex, const Vehicle::FStageDef& Stage, double BaseHeight);
	void AddFairing(const FString& VehicleAsset, const Vehicle::FVehicleDef& Definition, double BaseHeight);

	UPROPERTY()
	TArray<TObjectPtr<UStaticMeshComponent>> StageParts;

	UPROPERTY()
	TArray<TObjectPtr<UStaticMeshComponent>> FairingParts;
};
