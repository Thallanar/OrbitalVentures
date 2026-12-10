#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Vehicle/VehicleDef.h"

#include "FlightVehicleActor.generated.h"

class UMaterialInstanceDynamic;
class UMaterialInterface;
class UStaticMesh;
class UStaticMeshComponent;
class UFlightSimulationSubsystem;

/** A pluma de um motor: um núcleo brilhante e um envelope que se abre com a altitude. */
USTRUCT()
struct FEnginePlume
{
	GENERATED_BODY()

	UPROPERTY()
	TObjectPtr<UStaticMeshComponent> Core;

	UPROPERTY()
	TObjectPtr<UStaticMeshComponent> Envelope;

	UPROPERTY()
	TObjectPtr<UMaterialInstanceDynamic> CoreMaterial;

	UPROPERTY()
	TObjectPtr<UMaterialInstanceDynamic> EnvelopeMaterial;

	UPROPERTY()
	TObjectPtr<UStaticMeshComponent> Engine;

	int32 StageIndex = 0;
	int32 EngineIndex = 0;
	double EnvelopeLength = 0.0; // m, o comprimento da chama no último quadro
	double ExitDiameter = 1.0; // m
	double Level = 0.0;        // 0..1, o empuxo que a pluma mostra, atrasado em relação ao da simulação
	FVector Exhaust = FVector::ZeroVector; // socket Exhaust no espaço do motor, cm
};

/** O jato dos motores acesos, para a fumaça (ALaunchSmokeActor). */
struct FExhaustState
{
	FVector Location = FVector::ZeroVector; // cm: o centro dos bocais acesos, no plano de saída
	FVector Axis = FVector::ZeroVector;     // para onde o jato vai (unitário)
	double Level = 0.0;                     // 0..1, o empuxo que a pluma mostra
	double Radius = 0.0;                    // m: o raio do conjunto de bocais acesos
	double FlameLength = 0.0;               // m: o comprimento da chama
	double Vacuum = 0.0;                    // 0 no nível do mar, 1 sem ar
};

/** Uma peça que se soltou: segue uma peça solta da simulação e gira devagar em torno de um ponto dela. */
USTRUCT()
struct FLoosePart
{
	GENERATED_BODY()

	UPROPERTY()
	TObjectPtr<USceneComponent> Part;

	int32 BodyIndex = INDEX_NONE;
	FQuat StartRotation = FQuat::Identity;
	FVector SpinAxis = FVector::XAxisVector; // no mundo
	FVector SpinCenter = FVector::ZeroVector; // no espaço da peça, cm
	double SpinRate = 0.0;                    // rad/s de tempo de voo
	double ReleaseTime = 0.0;                 // s de voo
};

/**
 * O foguete no mundo: segue o estado do UFlightSimulationSubsystem a cada quadro, acende a pluma dos motores
 * que estão queimando e solta o estágio separado e as metades da carenagem, que passam a cair pela gravidade
 * calculada na simulação (Vehicle::FLooseBody).
 *
 * As peças vêm dos assets do contrato de modelagem (docs/Arte/ContratoDeModelagem.md), achados pelo nome:
 * o veículo "Kestrel 9" usa /Game/Vehicles/Kestrel9/SM_Kestrel9_Stage1 e assim por diante, e o motor
 * "Harrier-1 Vac" usa /Game/Vehicles/Engines/SM_Harrier1Vac, posto na posição dos sockets Engine_NN do estágio. Cada peça
 * tem o pivô no plano de referência inferior, então empilhar os comprimentos dos dados põe tudo no lugar. Sem o
 * asset, a peça vira um cilindro ou cone provisório nas medidas dos dados.
 *
 * A pluma usa o socket Exhaust de cada motor e o material /Game/Effects/M_Plume (Tools/Effects/build.sh).
 */
UCLASS()
class ORBITALVENTURES_API AFlightVehicleActor : public AActor
{
	GENERATED_BODY()

public:
	AFlightVehicleActor();

	virtual void Tick(float DeltaSeconds) override;

	void BuildFromDefinition(const Vehicle::FVehicleDef& Definition);

	/**
	 * Põe a carga em cima do último estágio, dentro da carenagem: o corpo /Game/Vehicles/<Folder>/SM_<Name>_Bus e
	 * a asa SM_<Name>_SolarWing nos sockets Wing_A e Wing_B, recolhida.
	 */
	void AddPayload(const FString& Folder, const FString& Name);

	/**
	 * Câmera de bordo: no casco do segundo estágio, logo acima da separação, do lado +X, olhando para trás.
	 * Devolve falso se o veículo não tem segundo estágio.
	 */
	bool GetOnboardCameraTransform(FTransform& OutTransform) const;

	/**
	 * Depois da soltura, o centro do satélite no mundo (cm) e o eixo dele (o +Z do corpo), para a câmera seguir
	 * a carga. Devolve falso antes da soltura ou sem carga.
	 */
	bool GetPayloadView(FVector& OutCenter, FVector& OutAxis) const;

	/** O jato dos motores acesos agora. Falso se nenhum motor está aceso. */
	bool GetExhaust(FExhaustState& OutState) const;

	/** Câmera do satélite: no telescópio (socket Aperture), olhando para onde ele aponta. Falso antes da soltura. */
	bool GetSatelliteCameraTransform(FTransform& OutTransform) const;

	/** A peça solta da simulação que é o satélite, ou INDEX_NONE antes da soltura. */
	int32 GetPayloadBodyIndex() const { return PayloadBodyIndex; }

private:
	UStaticMeshComponent* AddPart(UStaticMesh* Mesh, USceneComponent* Parent, FName Socket = NAME_None);
	UStaticMeshComponent* AddPlaceholderPart(UStaticMesh* Mesh, double Diameter, double Length, double BaseHeight);
	void AddStage(const FString& VehicleAsset, int32 StageIndex, const Vehicle::FStageDef& Stage, double BaseHeight);
	void AddFairing(const FString& VehicleAsset, const Vehicle::FVehicleDef& Definition, double BaseHeight);
	void AddPlume(UStaticMeshComponent* EnginePart, UStaticMesh* EngineMesh, int32 StageIndex, int32 EngineIndex);

	/** SpinCenter: o ponto, no espaço da peça (cm), em torno do qual ela gira e que a simulação acompanha. */
	void Release(UFlightSimulationSubsystem& Flight, USceneComponent* Part, const FVector& Push, const FVector& SpinAxis, double SpinRate, const FVector& SpinCenter);
	void UpdatePlumes(const UFlightSimulationSubsystem& Flight);
	void UpdateLooseParts(const UFlightSimulationSubsystem& Flight);
	void UpdateSolarWings(const UFlightSimulationSubsystem& Flight);
	/** Para onde fica o Sol, a partir da luz direcional da cena; zero se não houver. */
	FVector GetSunDirection();
	/** A atitude do satélite solto: giro residual, frenagem e apontamento para a Terra. */
	FQuat UpdatePayloadAttitude(const UFlightSimulationSubsystem& Flight, const FLoosePart& Loose, double Time);

	UPROPERTY()
	TArray<TObjectPtr<UStaticMeshComponent>> StageParts;

	UPROPERTY()
	TArray<TObjectPtr<UStaticMeshComponent>> FairingParts;

	UPROPERTY()
	TArray<FEnginePlume> Plumes;

	UPROPERTY()
	TArray<FLoosePart> LooseParts;

	UPROPERTY()
	TObjectPtr<UMaterialInterface> PlumeMaterial;

	UPROPERTY()
	TObjectPtr<UStaticMeshComponent> PayloadBus;

	UPROPERTY()
	TArray<TObjectPtr<UStaticMeshComponent>> SolarWings;

	TArray<double> StageDiameters; // m
	double PayloadBaseHeight = 0.0; // m: a interface de carga, no topo do último estágio
	int32 ReleasedStages = 0;
	bool bFairingReleased = false;
	bool bPayloadReleased = false;
	double PayloadReleaseTime = 0.0; // s de voo
	int32 PayloadBodyIndex = INDEX_NONE;
	int32 PayloadLooseIndex = INDEX_NONE;  // posição do satélite em LooseParts
	FQuat PayloadAttitude = FQuat::Identity;
	bool bPayloadPointing = false;         // o controle já freou o giro e está apontando para a Terra
	double LastAttitudeTime = 0.0;         // s de voo
	TArray<FQuat> WingTracking;            // giro de cada asa em torno do próprio comprimento, para o Sol
	double LastWingTime = 0.0;             // s de voo
	TWeakObjectPtr<AActor> Sun;
	double LastPlumeTime = 0.0;      // s de voo na última atualização das plumas
	double PlumeVacuum = 0.0;        // o vácuo da última atualização das plumas
};
