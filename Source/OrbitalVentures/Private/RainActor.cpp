#include "RainActor.h"

#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"

ARainActor::ARainActor()
{
	PrimaryActorTick.bCanEverTick = false;
	// A raiz fica na origem: as duas camadas se posicionam no mundo, cada uma do seu jeito.
	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent = Root;
	Streaks = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("Streaks"));
	SplashMeshes = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("Splashes"));
	for (UInstancedStaticMeshComponent* Component : {Streaks.Get(), SplashMeshes.Get()})
	{
		Component->SetupAttachment(Root);
		Component->SetMobility(EComponentMobility::Movable);
		Component->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Component->SetCastShadow(false);
		Component->SetVisibility(false);
	}
	// O brilho e a ordem de cada gota; o instante, o período, a semente e a ordem de cada respingo (veja M_Rain e
	// M_RainSplash).
	Streaks->SetNumCustomDataFloats(2);
	SplashMeshes->SetNumCustomDataFloats(4);
}

bool ARainActor::Build()
{
	UStaticMesh* Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
	UStaticMesh* Plane = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane"));
	UMaterialInterface* Rain = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Effects/M_Rain.M_Rain"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	UMaterialInterface* SplashBase = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Effects/M_RainSplash.M_RainSplash"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (!Cube || !Plane || !Rain || !SplashBase)
	{
		return false;
	}
	Streaks->SetStaticMesh(Cube);
	StreakMaterial = UMaterialInstanceDynamic::Create(Rain, this);
	Streaks->SetMaterial(0, StreakMaterial);
	SplashMeshes->SetStaticMesh(Plane);
	SplashMaterial = UMaterialInstanceDynamic::Create(SplashBase, this);
	SplashMeshes->SetMaterial(0, SplashMaterial);

	// Cada gota é um risco fino, de 1,5 a 3 cm, com o comprimento do que ela percorre em 1/8 s (com 1/20 s, a 50 m da
	// câmera, os riscos viravam pontos, e a chuva parecia neve), variando de gota para gota: com todas iguais, a chuva
	// parecia uma cortina de fios. As gotas se espalham por uma caixa de duas alturas, com o mesmo desenho repetido nas
	// duas metades: a caixa desce com a chuva e volta uma altura a cada ciclo (veja Follow), e a volta não se vê. Cada
	// gota leva dois números: o brilho (umas pegam mais luz que outras) e a ordem em que aparece com a intensidade.
	FRandomStream Random(1234);
	TArray<FTransform> Transforms;
	TArray<float> DropData;
	Transforms.Reserve(2 * Drops);
	DropData.Reserve(2 * Drops);
	for (int32 Index = 0; Index < Drops; ++Index)
	{
		const FVector At(Random.FRandRange(-BoxHalfSize, BoxHalfSize), Random.FRandRange(-BoxHalfSize, BoxHalfSize), Random.FRandRange(0.0, BoxHeight));
		const double Width = Random.FRandRange(1.5, 3.0);
		const double Length = Random.FRandRange(0.5, 1.4) * ReferenceFall / 8.0;
		const float Brightness = Random.FRandRange(0.45f, 1.3f);
		const float Order = (Index + 0.5f) / Drops;
		const FVector Scale(Width / 100.0, Width / 100.0, Length / 100.0);
		Transforms.Emplace(FQuat::Identity, At, Scale);
		Transforms.Emplace(FQuat::Identity, At + FVector(0.0, 0.0, BoxHeight), Scale);
		DropData.Append({Brightness, Order, Brightness, Order});
	}
	Streaks->AddInstances(Transforms, false);
	Streaks->SetCustomData(0, 2 * Drops - 1, DropData, true);

	// Cada respingo repete a cada 0,6 a 1,4 s, num instante próprio: juntos, o chão ferve sem um ritmo visível. Eles
	// nascem fora de vista e pousam no chão em UpdateSplashes.
	AllSplashes.Reserve(Splashes);
	TArray<FTransform> Hidden;
	TArray<float> SplashData;
	Hidden.Reserve(Splashes);
	SplashData.Reserve(4 * Splashes);
	for (int32 Index = 0; Index < Splashes; ++Index)
	{
		FSplash Splash;
		Splash.At = FVector2D(Random.FRandRange(-1.0, 1.0), Random.FRandRange(-1.0, 1.0));
		Splash.Phase = Random.FRand();
		Splash.Period = Random.FRandRange(0.6f, 1.4f);
		Splash.Seed = Random.FRandRange(0.0f, 1000.0f);
		AllSplashes.Add(Splash);
		Hidden.Emplace(FQuat::Identity, FVector::ZeroVector, FVector(SplashSize / 100.0, SplashSize / 100.0, 1.0));
		SplashData.Append({Splash.Phase, Splash.Period, Splash.Seed, (Index + 0.5f) / Splashes});
	}
	SplashMeshes->AddInstances(Hidden, false);
	SplashMeshes->SetCustomData(0, Splashes - 1, SplashData, true);
	return true;
}

void ARainActor::SetRain(float InIntensity, const FVector& InVelocity)
{
	// Só parâmetros: o material desenha as gotas e os respingos cuja ordem fica abaixo da intensidade.
	Intensity = FMath::Clamp(InIntensity, 0.0f, 1.0f);
	Velocity = InVelocity.Z < -100.0 ? InVelocity : FVector(InVelocity.X, InVelocity.Y, -100.0);
	StreakMaterial->SetScalarParameterValue(TEXT("Shown"), Intensity);
	SplashMaterial->SetScalarParameterValue(TEXT("Shown"), Intensity);
}

void ARainActor::Follow(const FVector& Eye, const FVector& Target, double ViewDistanceMeters, bool bGround, float DeltaSeconds)
{
	Clock += DeltaSeconds;
	// As gotas e os respingos têm o tamanho real. Ao afastar o zoom, os respingos somem primeiro (de longe, um anel de
	// 25 cm não se vê), e depois as gotas; de longe, a chuva é a neblina do terreno da base.
	const float DropsFade = bGround ? 1.0f - FMath::SmoothStep(DropsFadeStart, DropsFadeEnd, ViewDistanceMeters) : (Eye.Z < MaxAltitude ? 1.0f : 0.0f);
	const bool bStreaks = Intensity > 0.0f && DropsFade > 0.01f;
	Streaks->SetVisibility(bStreaks);
	if (bStreaks)
	{
		// A caixa gira para a queda (o vento a inclina) e estica na direção dela com a velocidade: a fase anda sempre no
		// mesmo ritmo, e a gota cai na velocidade de verdade, com o risco do comprimento certo.
		const double Speed = Velocity.Size();
		const FQuat Along = FRotationMatrix::MakeFromZ(-Velocity / Speed).ToQuat();
		const double Stretch = Speed / ReferenceFall;
		// De longe, a caixa cresce com o zoom (as gotas crescem junto, e de lá continuam finas na tela).
		const double Scale = bGround ? FMath::Max(1.0, ViewDistanceMeters / BoxScaleDistance) : 1.0;
		Phase = FMath::Fmod(Phase + DeltaSeconds * ReferenceFall / BoxHeight, 1.0);
		// O ponto de referência fica no meio da altura da caixa, no eixo dela: na vista da base, meia altura acima do
		// chão olhado (a caixa vai do chão para cima); nas outras, o olho. Ele anda em degraus de 1 m, e as gotas não
		// "nadam" quando a câmera se move.
		const FVector Center = bGround ? FVector(Target.X, Target.Y, Target.Z + 0.5 * BoxHeight * Stretch * Scale) : Eye;
		const FVector Reference(FMath::GridSnap(Center.X, 100.0), FMath::GridSnap(Center.Y, 100.0), FMath::GridSnap(Center.Z, 100.0));
		const FVector Location = Reference - Along.RotateVector(FVector(0.0, 0.0, (0.5 + Phase) * BoxHeight * Stretch * Scale));
		Streaks->SetRelativeTransform(FTransform(Along, Location, FVector(Scale, Scale, Stretch * Scale)));
		StreakMaterial->SetScalarParameterValue(TEXT("Fade"), DropsFade);
		// O sumiço perto do olho e o esmaecimento ao fundo acompanham o tamanho da caixa.
		StreakMaterial->SetScalarParameterValue(TEXT("NearFade"), static_cast<float>(700.0 * Scale));
		StreakMaterial->SetScalarParameterValue(TEXT("FarHalf"), static_cast<float>(6000.0 * Scale));
	}

	const float SplashFade = bGround ? 1.0f - FMath::SmoothStep(SplashFadeStart, SplashFadeEnd, ViewDistanceMeters) : 0.0f;
	const bool bSplashes = SplashFade > 0.01f && Intensity > 0.0f && GroundQuery;
	if (bSplashes)
	{
		UpdateSplashes(Target);
		SplashMaterial->SetScalarParameterValue(TEXT("RainTime"), static_cast<float>(FMath::Fmod(Clock, 3600.0)));
		SplashMaterial->SetScalarParameterValue(TEXT("Fade"), SplashFade);
	}
	SplashMeshes->SetVisibility(bSplashes && bSplashesPlaced);
}

void ARainActor::UpdateSplashes(const FVector& Center)
{
	// Um novo pouso começa quando a câmera se afasta um quarto da área. Os raios contra o chão saem alguns por quadro,
	// para não travar a tela (de uma vez, os 6000 raios custavam um quadro de 80 ms), e os respingos se movem todos de
	// uma vez no fim.
	const bool bPending = PendingSplashes.Num() > 0;
	if (!bPending)
	{
		if (bSplashesPlaced && FVector2D::Distance(FVector2D(Center), FVector2D(SplashCenter)) <= 0.25 * BoxHalfSize)
		{
			return;
		}
		PendingCenter = Center;
		PendingSplashes.Reserve(AllSplashes.Num());
	}
	const int32 Budget = SplashTracesPerFrame;
	const FVector Scale(SplashSize / 100.0, SplashSize / 100.0, 1.0);
	for (int32 Count = 0; Count < Budget && PendingSplashes.Num() < AllSplashes.Num(); ++Count)
	{
		const FVector2D Point = FVector2D(PendingCenter) + AllSplashes[PendingSplashes.Num()].At * BoxHalfSize;
		// Um pouco acima do chão, para não brigar com ele.
		PendingSplashes.Emplace(FQuat::Identity, FVector(Point, GroundQuery(Point) + 2.0), Scale);
	}
	if (PendingSplashes.Num() == AllSplashes.Num())
	{
		SplashMeshes->BatchUpdateInstancesTransforms(0, PendingSplashes, false, true, true);
		PendingSplashes.Reset();
		SplashCenter = PendingCenter;
		bSplashesPlaced = true;
	}
}
