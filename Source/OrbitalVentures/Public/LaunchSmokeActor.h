#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"

#include "LaunchSmokeActor.generated.h"

class AFlightVehicleActor;
class ALaunchPadActor;
class UInstancedStaticMeshComponent;
struct FExhaustState;

/**
 * A fumaça do lançamento: a nuvem de vapor e exaustão que sai da vala de chamas e da mesa na decolagem e o rastro que
 * o foguete deixa no céu. É feita de baforadas: esferas instanciadas com o material /Game/Effects/M_Smoke, que desenha
 * cada uma como um volume macio e roído pelo ruído (Tools/Effects/make_effects.py). Cada baforada nasce num ponto,
 * cresce, é levada pelo vento, sobe um pouco por ser quente e se desfaz. Tudo corre no tempo do voo: acelerar o tempo
 * só desfaz a nuvem mais depressa.
 *
 * A Unreal desenha as instâncias de um material translúcido na ordem em que estão: a cada quadro, as baforadas são
 * reescritas da mais longe para a mais perto da câmera.
 *
 * A fumaça é só imagem: não entra na simulação e não muda o voo.
 */
UCLASS()
class ORBITALVENTURES_API ALaunchSmokeActor : public AActor
{
	GENERATED_BODY()

public:
	ALaunchSmokeActor();

	/** Liga a fumaça ao foguete e à plataforma (que dá os sockets Plume e Trench_Exit). Sem plataforma, só o rastro. */
	void Setup(AFlightVehicleActor* InVehicle, ALaunchPadActor* Pad);

	virtual void Tick(float DeltaSeconds) override;

private:
	struct FPuff
	{
		FVector Position = FVector::ZeroVector; // cm, no mundo
		FVector Velocity = FVector::ZeroVector; // cm/s
		FVector Gust = FVector::ZeroVector;     // cm/s: o empurrão da turbulência, somado à velocidade
		double Age = 0.0;          // s de voo
		double Life = 1.0;         // s de voo
		double StartRadius = 1.0;  // cm
		double Growth = 0.0;       // cm/√s: o raio cresce com a raiz da idade, como uma nuvem que se mistura ao ar
		double MaxRadius = 1.0;    // cm
		double Density = 1.0;      // a opacidade no nascimento
		double Thinning = 1.0;     // expoente: quanto a baforada fica mais rala ao crescer
		double Drag = 3.0;         // s para a velocidade própria cair a 1/e (o resto é o vento)
		double Rise = 0.0;         // cm/s²: o empuxo do ar quente
		float Seed = 0.0f;
	};

	/** Nasce uma baforada; a cor, a forma e o tremor dependem da semente. */
	FPuff& Spawn(const FVector& Position, const FVector& Velocity);
	void EmitPad(const FExhaustState& Exhaust, double Dt);
	void EmitTrail(const FExhaustState& Exhaust);
	void Simulate(double Dt);
	void Draw(const FExhaustState* Exhaust);
	double RadiusOf(const FPuff& Puff) const;

	UPROPERTY()
	TObjectPtr<UInstancedStaticMeshComponent> Puffs;

	TWeakObjectPtr<AFlightVehicleActor> Vehicle;
	TArray<FPuff> Live;
	FRandomStream Random{1969};

	bool bHasPad = false;
	FVector PlumePoint = FVector::ZeroVector;  // cm: onde o jato bate no defletor
	FVector TrenchExit = FVector::ZeroVector;  // cm: a saída da vala
	FVector TrenchDirection = FVector::XAxisVector; // horizontal, do defletor para a saída
	double DeckHeight = 0.0;                   // cm: o pátio

	double TrenchBudget = 0.0;   // baforadas da vala ainda por nascer (frações acumuladas entre quadros)
	double TableBudget = 0.0;    // da mesa
	double GroundBudget = 0.0;   // do chão logo abaixo do foguete, quando o jato já bate no pátio
	bool bTrailStarted = false;
	FVector LastTrailPoint = FVector::ZeroVector;
	bool bDisabled = false;
	bool bWarnedFull = false;
};
