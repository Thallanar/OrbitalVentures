#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"

#include "LaunchPadActor.generated.h"

class UStaticMeshComponent;

/**
 * A plataforma de lançamento do contrato de modelagem (docs/Arte/ContratoDeModelagem.md, "Plataforma de
 * lançamento"): /Game/Sites/LaunchPad/SM_LaunchPad na origem do mundo, girada por GetPlacementRotation, com um
 * SM_LaunchPad_Arm em cada socket Arm_*. Com rotação zero, cada braço está ligado ao foguete. Antes do
 * lançamento, o braço gira em torno do Z do socket, para o lado −Y, que não encosta na torre.
 */
UCLASS()
class ORBITALVENTURES_API ALaunchPadActor : public AActor
{
	GENERATED_BODY()

public:
	ALaunchPadActor();

	/** Carrega a plataforma e os braços. Devolve false se o asset não existe: o foguete fica sem plataforma. */
	bool Build();

	/**
	 * Põe os braços conforme o tempo que falta para o lançamento, em segundos: ligados até a contagem final,
	 * recolhidos durante ela e recolhidos de vez depois. Infinito (sem contagem) mantém os braços ligados.
	 */
	void SetSecondsToLaunch(double SecondsToLaunch);

	/** Como a plataforma é posta no mundo: 90° de yaw, com a torre ao norte e a vala para o sul. */
	static FRotator GetPlacementRotation();

	/** O pátio, em metros nos eixos do mundo: o retângulo que o terreno não pode cobrir. */
	static FBox2D GetDeckRectangle();

	/** Onde fica um socket da plataforma no mundo (cm). Falso sem a malha ou sem o socket. */
	bool GetSocketLocation(FName Socket, FVector& OutLocation) const;

private:
	struct FArm
	{
		UStaticMeshComponent* Component = nullptr; // mantido vivo por ArmComponents
		double RetractStart = 0.0; // s antes do lançamento em que o braço começa a girar
		double RetractEnd = 0.0;   // s antes do lançamento em que ele termina
	};

	UPROPERTY()
	TObjectPtr<UStaticMeshComponent> Pad;

	UPROPERTY()
	TArray<TObjectPtr<UStaticMeshComponent>> ArmComponents;

	TArray<FArm> Arms;
};
