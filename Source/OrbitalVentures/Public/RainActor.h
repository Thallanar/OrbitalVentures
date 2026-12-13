#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "RainActor.generated.h"

class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;

/**
 * A chuva da vista da base, de perto, em duas camadas, no tamanho real:
 *  - as gotas: riscos finos (um cubo esticado por gota, instanciado) numa caixa assentada no chão sob o ponto que a
 *    câmera olha, do chão para cima, que desce com a chuva na diagonal do vento. A perspectiva as diminui com a
 *    distância, e o material as apaga ao fundo; cada gota tem o seu brilho;
 *  - os respingos: quadrados deitados no chão, cada um com um pingo que estoura e um anel que se abre, num instante e
 *    num lugar sorteados a cada ciclo (no material, M_RainSplash). Eles pousam no chão pelo raio da câmera da base: a
 *    plataforma e a água dos rios também respingam.
 * Ao afastar o zoom, os respingos e depois as gotas somem; de longe, a chuva aparece como neblina (no terreno da
 * base). Nas outras câmeras, as gotas seguem o olho, sem respingos, e somem acima de MaxAltitude.
 *
 * Tudo é montado uma vez, em Build, e nunca refeito: refazer dezenas de milhares de gotas na troca do tempo travava a
 * tela. A intensidade só muda um parâmetro do material (cada gota e cada respingo têm um número de ordem, e o material
 * desenha os que ficam abaixo da intensidade); o vento gira a caixa inteira, e a velocidade da queda a estica.
 */
UCLASS()
class ORBITALVENTURES_API ARainActor : public AActor
{
	GENERATED_BODY()

public:
	ARainActor();

	/** Sorteia as gotas e os respingos. Falso se faltar um material ou uma malha. */
	bool Build();
	/** A altura do chão (cm) sob um ponto (cm, no mundo), para pousar os respingos. */
	void SetGroundQuery(TFunction<double(const FVector2D&)> InQuery) { GroundQuery = MoveTemp(InQuery); }
	/**
	 * A chuva de 0 (nada) a 1 (temporal) e a velocidade das gotas (cm/s, no mundo: X leste, Y sul, Z para cima), que
	 * dá a inclinação pelo vento e o comprimento dos riscos.
	 */
	void SetRain(float InIntensity, const FVector& InVelocity);
	/**
	 * Na vista da base: a chuva fica sobre Target (o ponto olhado, no chão, em cm) e some com a distância do olho a ele
	 * (m). Nas outras câmeras (bGround falso), segue o olho, sem respingos.
	 */
	void Follow(const FVector& Eye, const FVector& Target, double ViewDistanceMeters, bool bGround, float DeltaSeconds);

	static constexpr int32 Drops = 40000;           // em cada metade da caixa, no temporal
	static constexpr double ReferenceFall = 900.0;  // cm/s: a queda com que a caixa tem a altura BoxHeight
	static constexpr int32 Splashes = 6000;         // no temporal
	static constexpr double BoxHalfSize = 6000.0;   // cm: a caixa tem 120 m de lado...
	static constexpr double BoxHeight = 6000.0;     // ...e duas metades de 60 m de altura
	static constexpr double MaxAltitude = 25000.0;  // cm: fora da vista da base, acima disto as gotas somem
	static constexpr double SplashSize = 50.0;      // cm: o quadrado de um respingo (o anel chega a uns 25 cm)
	// m, a distância do olho ao ponto olhado em que cada camada começa a sumir e some de vez
	static constexpr double DropsFadeStart = 150.0;
	static constexpr double DropsFadeEnd = 500.0;
	// m: até esta distância do olho ao ponto olhado, a caixa de gotas tem o tamanho real; daí em diante, cresce na
	// proporção, para cobrir a área vista (com 120 m de lado, de 400 m ela virava um bloco de chuva no meio da tela), e
	// as gotas crescem junto: no tamanho real, de 240 m, uma gota de 3 cm ocupava um quarto de pixel e sumia
	static constexpr double BoxScaleDistance = 60.0;
	static constexpr double SplashFadeStart = 50.0;
	static constexpr double SplashFadeEnd = 120.0;
	static constexpr int32 SplashTracesPerFrame = 600;

private:
	/** Pousa os respingos no chão em volta de Center, alguns por quadro; move todos de uma vez no fim. */
	void UpdateSplashes(const FVector& Center);

	struct FSplash
	{
		FVector2D At;    // de -1 a 1, na área dos respingos
		float Phase;     // o instante no ciclo (0 a 1)
		float Period;    // s
		float Seed;
	};

	UPROPERTY()
	TObjectPtr<USceneComponent> Root;
	UPROPERTY()
	TObjectPtr<UInstancedStaticMeshComponent> Streaks;
	UPROPERTY()
	TObjectPtr<UInstancedStaticMeshComponent> SplashMeshes;
	UPROPERTY()
	TObjectPtr<UMaterialInstanceDynamic> StreakMaterial;
	UPROPERTY()
	TObjectPtr<UMaterialInstanceDynamic> SplashMaterial;

	TFunction<double(const FVector2D&)> GroundQuery;
	TArray<FSplash> AllSplashes;
	float Intensity = 0.0f;
	FVector Velocity = FVector(0.0, 0.0, -900.0);
	double Phase = 0.0;  // quanto da altura da caixa ela já desceu, de 0 a 1
	double Clock = 0.0;

	// Os respingos que estão sendo pousados, alguns por quadro, e o centro dos pousados.
	TArray<FTransform> PendingSplashes;
	FVector SplashCenter = FVector(1.0e12);
	FVector PendingCenter = FVector::ZeroVector;
	bool bSplashesPlaced = false;
};
