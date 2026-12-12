#include "RainActor.h"

#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"

ARainActor::ARainActor()
{
	PrimaryActorTick.bCanEverTick = false;
	Streaks = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("Streaks"));
	RootComponent = Streaks;
	Streaks->SetMobility(EComponentMobility::Movable);
	Streaks->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Streaks->SetCastShadow(false);
	Streaks->SetVisibility(false);
}

bool ARainActor::Build()
{
	UStaticMesh* Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
	UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Effects/M_Rain.M_Rain"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (!Cube || !Base)
	{
		return false;
	}
	Streaks->SetStaticMesh(Cube);
	Streaks->SetMaterial(0, Base);

	// O cubo da Unreal tem 1 m de lado: cada gota vira um risco de 6 cm por 2 m, o borrão de uma gota que cai, como a
	// câmera da base a vê de 30 a 60 m. As gotas se espalham por uma caixa de duas alturas, com o mesmo desenho repetido nas duas metades: a caixa desce com
	// a chuva e volta uma altura a cada ciclo (veja Follow), e a volta não se vê.
	FRandomStream Random(1234);
	TArray<FTransform> Transforms;
	Transforms.Reserve(2 * Drops);
	const FVector Scale(0.06, 0.06, 2.0);
	for (int32 Index = 0; Index < Drops; ++Index)
	{
		const FVector At(Random.FRandRange(-BoxHalfSize, BoxHalfSize), Random.FRandRange(-BoxHalfSize, BoxHalfSize), Random.FRandRange(0.0, BoxHeight));
		Transforms.Emplace(FRotator::ZeroRotator, At, Scale);
		Transforms.Emplace(FRotator::ZeroRotator, At + FVector(0.0, 0.0, BoxHeight), Scale);
	}
	AllDrops = MoveTemp(Transforms);
	return true;
}

void ARainActor::SetIntensity(float InIntensity)
{
	Intensity = FMath::Clamp(InIntensity, 0.0f, 1.0f);
	// Quantas gotas aparecem: a lista é refeita só quando a intensidade muda de um passo de 10% (poucas vezes por dia
	// de jogo). As gotas estão em pares, uma em cada metade da caixa.
	const int32 Pairs = FMath::RoundToInt32(FMath::RoundToFloat(Intensity * 10.0f) / 10.0f * (AllDrops.Num() / 2));
	if (Pairs == ShownPairs)
	{
		return;
	}
	ShownPairs = Pairs;
	Streaks->ClearInstances();
	if (Pairs > 0)
	{
		TArray<FTransform> Shown(AllDrops.GetData(), 2 * Pairs);
		Streaks->AddInstances(Shown, false);
	}
}

void ARainActor::Follow(const FVector& Eye, float DeltaSeconds)
{
	Clock += DeltaSeconds;
	const bool bVisible = ShownPairs > 0 && Eye.Z < MaxAltitude;
	Streaks->SetVisibility(bVisible);
	if (!bVisible)
	{
		return;
	}
	// A caixa segue o olho em degraus de 1 m nos lados (as gotas não "nadam" com a câmera) e desce com a chuva, voltando
	// uma altura a cada ciclo: com as duas metades iguais, a volta não se vê. O olho fica no meio da metade de cima.
	const double Fall = FMath::Fmod(Clock * FallSpeed, BoxHeight);
	const FVector Snapped(FMath::GridSnap(Eye.X, 100.0), FMath::GridSnap(Eye.Y, 100.0),
		FMath::GridSnap(Eye.Z, 100.0) - 1.5 * BoxHeight - Fall + BoxHeight);
	SetActorLocation(Snapped);
}
