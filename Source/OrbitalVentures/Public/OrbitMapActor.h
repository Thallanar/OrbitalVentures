#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"

#include "OrbitMapActor.generated.h"

class ULineBatchComponent;
class UFlightSimulationSubsystem;

/**
 * O mapa orbital: desenha, no mundo da Unreal, a órbita do veículo e a do satélite depois da soltura, cada uma com
 * um marcador onde o corpo está. As órbitas vêm do estado inercial (Orbital::SampleOrbitPath) e são levadas ao mundo
 * com a rotação da Terra de um único instante, então a elipse fecha e gira com o planeta.
 */
UCLASS()
class ORBITALVENTURES_API AOrbitMapActor : public AActor
{
	GENERATED_BODY()

public:
	AOrbitMapActor();

	/**
	 * Redesenha o mapa. PayloadBody é o índice da peça solta do satélite (INDEX_NONE antes da soltura). A espessura
	 * das linhas vem em centímetros do mundo, e o tamanho dos marcadores em pixels.
	 */
	void Draw(const UFlightSimulationSubsystem& Flight, int32 PayloadBody, double LineThickness, double MarkerSize);

	/** Apaga o mapa, quando a câmera sai dele. */
	void Clear();

private:
	UPROPERTY()
	TObjectPtr<ULineBatchComponent> Lines;
};
