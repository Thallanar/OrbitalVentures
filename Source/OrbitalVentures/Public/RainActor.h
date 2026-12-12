#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "RainActor.generated.h"

class UInstancedStaticMeshComponent;

/**
 * A chuva em volta da câmera: riscos (um cubo esticado por gota, instanciado) numa caixa que segue a câmera e desce
 * com a chuva; a intensidade decide quantas gotas aparecem. A primeira versão fazia cada
 * gota cair pelo deslocamento de vértices do material, mas, nesta instância, a Unreal não o aplicava, e as gotas
 * ficavam paradas no topo da caixa, acima da câmera.
 */
UCLASS()
class ORBITALVENTURES_API ARainActor : public AActor
{
	GENERATED_BODY()

public:
	ARainActor();

	/** Cria as gotas. Falso se faltar o material ou a malha. */
	bool Build();
	/** A chuva de 0 (nada) a 1 (temporal). */
	void SetIntensity(float InIntensity);
	/** Segue o olho da câmera (cm). Acima de MaxAltitude, a chuva some: de lá, o dia de chuva aparece pela luz e pelo chão. */
	void Follow(const FVector& Eye, float DeltaSeconds);

	static constexpr int32 Drops = 6000;  // em cada metade da caixa
	static constexpr double BoxHalfSize = 4000.0;   // cm: a caixa tem 80 m de lado...
	static constexpr double BoxHeight = 6000.0;     // ...e duas metades de 60 m de altura
	static constexpr double FallSpeed = 900.0;      // cm/s: uma gota de chuva cai a uns 9 m/s
	static constexpr double MaxAltitude = 25000.0;  // cm: de mais alto (a vista do mapa), os riscos virariam um véu sobre ele

private:
	UPROPERTY()
	TObjectPtr<UInstancedStaticMeshComponent> Streaks;
	TArray<FTransform> AllDrops;  // as gotas, em pares (uma em cada metade da caixa); as primeiras aparecem primeiro
	int32 ShownPairs = 0;
	float Intensity = 0.0f;
	double Clock = 0.0;
};
