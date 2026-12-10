#include "LaunchSmokeActor.h"

#include "Camera/PlayerCameraManager.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Flight/FlightSimulationSubsystem.h"
#include "FlightVehicleActor.h"
#include "GameFramework/PlayerController.h"
#include "LaunchPadActor.h"
#include "Materials/MaterialInterface.h"

namespace
{
	constexpr double MetersToCentimeters = 100.0;
	constexpr double SphereRadius = 50.0;         // cm: a esfera das formas básicas
	constexpr int32 MaxPuffs = 6000;              // acima disso, as mais velhas saem primeiro
	constexpr int32 MaxSpawnPerFrame = 300;       // por fonte, num quadro com o tempo muito acelerado
	constexpr int32 CustomFloats = 5;             // por baforada: densidade, semente, brilho da chama, raio (cm), idade (0..1)
	// A turbulência: cada baforada leva um empurrão aleatório que muda devagar e cresce com ela (redemoinhos maiores
	// numa nuvem maior). É o que espalha a nuvem e desmancha a forma redonda das baforadas.
	constexpr double GustTime = 8.0;              // s para o empurrão mudar por inteiro
	constexpr double GustBase = 60.0;             // cm/s
	constexpr double GustPerRadius = 0.03;        // cm/s por cm de raio

	/**
	 * O vento na altura Height (m), em cm/s. Os alísios de Alcântara vêm de leste, a uns 4 m/s perto do chão e mais
	 * fortes no alto. Por cima disso, a força e a direção mudam em camadas de um a dois quilômetros: é o que torce o
	 * rastro no céu. X é leste e Y é sul.
	 */
	FVector WindAt(double Height)
	{
		const double H = FMath::Max(Height, 0.0);
		const double Aloft = FMath::SmoothStep(0.0, 12000.0, H);
		const double Layers = 1.5 + 7.0 * FMath::SmoothStep(0.0, 8000.0, H);
		return FVector(-(4.0 + 10.0 * Aloft) + Layers * FMath::Sin(H / 1300.0 + 0.7),
			1.2 + Layers * FMath::Sin(H / 900.0 + 2.1), 0.0) * 100.0;
	}
	// A fumaça da plataforma: até onde o jato ainda bate no chão, em metros acima do pátio.
	constexpr double PadReach = 120.0;
	// Baforadas por segundo de voo com o jato inteiro no defletor.
	constexpr double TrenchRate = 45.0;
	constexpr double TableRate = 14.0;
	constexpr double GroundRate = 30.0;
	// O rastro deixa de ser desenhado quando quase não há ar (a 30 km, o vácuo é 0,99).
	constexpr double TrailVacuumLimit = 0.995;
}

ALaunchSmokeActor::ALaunchSmokeActor()
{
	PrimaryActorTick.bCanEverTick = true;
	Puffs = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("Puffs"));
	RootComponent = Puffs;
	Puffs->SetMobility(EComponentMobility::Movable);
	Puffs->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Puffs->SetCastShadow(false);
	Puffs->bAffectDistanceFieldLighting = false;
	Puffs->SetNumCustomDataFloats(CustomFloats);
	// A chama (aditiva) é desenhada por cima da fumaça: vista de fora, a pluma brilha através da nuvem.
	Puffs->SetTranslucentSortPriority(-1);
}

void ALaunchSmokeActor::Setup(AFlightVehicleActor* InVehicle, ALaunchPadActor* Pad)
{
	Vehicle = InVehicle;
	bDisabled = FParse::Param(FCommandLine::Get(), TEXT("NoSmoke"));
	UStaticMesh* Sphere = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	UMaterialInterface* Material = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Effects/M_Smoke.M_Smoke"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (!Sphere || !Material)
	{
		UE_LOG(LogFlight, Warning, TEXT("Sem fumaca: falta a esfera da engine ou o M_Smoke (Tools/Effects/build.sh)."));
		bDisabled = true;
		return;
	}
	Puffs->SetStaticMesh(Sphere);
	Puffs->SetMaterial(0, Material);

	bHasPad = Pad && Pad->GetSocketLocation(TEXT("Plume"), PlumePoint) && Pad->GetSocketLocation(TEXT("Trench_Exit"), TrenchExit);
	if (bHasPad)
	{
		TrenchDirection = (TrenchExit - PlumePoint).GetSafeNormal2D();
		DeckHeight = Pad->GetActorLocation().Z + 15.0; // o pátio fica 15 cm acima do chão do sítio
	}
	else
	{
		UE_LOG(LogFlight, Warning, TEXT("Sem a plataforma ou os sockets Plume e Trench_Exit: so o rastro do foguete."));
	}
	// Uma baforada invisível (densidade zero) desde o início: a Unreal só desenha uma malha depois de preparar o
	// shader dela, e sem isso a nuvem da decolagem só apareceria segundos depois, com "Preparing Shaders" na tela.
	Puffs->AddInstance(FTransform(FQuat::Identity, bHasPad ? PlumePoint : FVector::ZeroVector, FVector(0.1)), true);
	Puffs->SetCustomData(0, {0.0f, 0.0f, 0.0f, 5.0f, 0.0f}, true);
	if (InVehicle)
	{
		// A fumaça nasce onde o foguete está neste quadro.
		AddTickPrerequisiteActor(InVehicle);
	}
}

double ALaunchSmokeActor::RadiusOf(const FPuff& Puff) const
{
	return FMath::Min(Puff.MaxRadius, Puff.StartRadius + Puff.Growth * FMath::Sqrt(Puff.Age));
}

ALaunchSmokeActor::FPuff& ALaunchSmokeActor::Spawn(const FVector& Position, const FVector& Velocity)
{
	if (Live.Num() >= MaxPuffs && !bWarnedFull)
	{
		bWarnedFull = true;
		UE_LOG(LogFlight, Display, TEXT("Fumaca: %d baforadas, o limite; as mais velhas saem primeiro"), MaxPuffs);
	}
	if (Live.Num() >= MaxPuffs)
	{
		// A mais velha sai: as baforadas nascem em ordem, então ela é a primeira.
		Live.RemoveAt(0, 1, EAllowShrinking::No);
	}
	FPuff& Puff = Live.AddDefaulted_GetRef();
	Puff.Position = Position;
	Puff.Velocity = Velocity;
	Puff.Seed = Random.FRandRange(0.0f, 100.0f);
	return Puff;
}

void ALaunchSmokeActor::EmitPad(const FExhaustState& Exhaust, double Dt)
{
	// Quanto do jato ainda bate na plataforma: tudo na mesa, nada a PadReach metros de altura.
	const double Height = (Exhaust.Location.Z - DeckHeight) / MetersToCentimeters;
	const double Impact = Exhaust.Level * FMath::Pow(FMath::Clamp(1.0 - Height / PadReach, 0.0, 1.0), 1.5);
	if (Impact <= 0.0)
	{
		return;
	}
	const FVector Side = FVector::CrossProduct(FVector::UpVector, TrenchDirection);

	// A vala: o defletor vira o jato para o lado, e a nuvem sai rolando pela saída, rápida e rente ao chão.
	TrenchBudget += TrenchRate * Impact * Dt;
	for (int32 Count = 0; TrenchBudget >= 1.0 && Count < MaxSpawnPerFrame; ++Count, TrenchBudget -= 1.0)
	{
		const double Speed = Random.FRandRange(2500.0, 4500.0);
		const FVector Velocity = TrenchDirection * Speed + Side * (Speed * Random.FRandRange(-0.35f, 0.35f))
			+ FVector::UpVector * Random.FRandRange(300.0f, 900.0f);
		const FVector Position = TrenchExit + Side * Random.FRandRange(-400.0f, 400.0f) + FVector::UpVector * Random.FRandRange(100.0f, 400.0f);
		FPuff& Puff = Spawn(Position, Velocity);
		Puff.StartRadius = Random.FRandRange(450.0f, 650.0f);
		Puff.Growth = Random.FRandRange(350.0f, 500.0f);
		Puff.MaxRadius = Random.FRandRange(2800.0f, 3800.0f);
		Puff.Life = Random.FRandRange(100.0f, 160.0f);
		Puff.Density = 0.9;
		Puff.Thinning = 0.8;
		Puff.Drag = 4.0;
		Puff.Rise = 70.0;
	}
	TrenchBudget = FMath::Min(TrenchBudget, 1.0);

	// A mesa: o vapor que sobe pelo furo e transborda em volta dela, mais lento, para todos os lados.
	TableBudget += TableRate * Impact * Dt;
	for (int32 Count = 0; TableBudget >= 1.0 && Count < MaxSpawnPerFrame; ++Count, TableBudget -= 1.0)
	{
		const double Angle = Random.FRandRange(0.0f, UE_TWO_PI);
		const FVector Out(FMath::Cos(Angle), FMath::Sin(Angle), 0.0);
		const FVector Center(PlumePoint.X, PlumePoint.Y, DeckHeight);
		FPuff& Puff = Spawn(Center + Out * Random.FRandRange(500.0f, 900.0f) + FVector::UpVector * Random.FRandRange(0.0f, 300.0f),
			Out * Random.FRandRange(600.0f, 1400.0f) + FVector::UpVector * Random.FRandRange(200.0f, 700.0f));
		Puff.StartRadius = Random.FRandRange(300.0f, 450.0f);
		Puff.Growth = Random.FRandRange(250.0f, 400.0f);
		Puff.MaxRadius = Random.FRandRange(1800.0f, 2600.0f);
		Puff.Life = Random.FRandRange(70.0f, 120.0f);
		Puff.Density = 0.85;
		Puff.Thinning = 0.8;
		Puff.Drag = 3.0;
		Puff.Rise = 90.0;
	}
	TableBudget = FMath::Min(TableBudget, 1.0);

	// Quando o foguete já subiu uns metros, o jato bate direto no pátio e se espalha em roda, rente ao chão.
	const double Spread = FMath::SmoothStep(8.0, 30.0, Height);
	GroundBudget += GroundRate * Impact * Spread * Dt;
	for (int32 Count = 0; GroundBudget >= 1.0 && Count < MaxSpawnPerFrame; ++Count, GroundBudget -= 1.0)
	{
		const double Angle = Random.FRandRange(0.0f, UE_TWO_PI);
		const FVector Out(FMath::Cos(Angle), FMath::Sin(Angle), 0.0);
		const FVector Below(Exhaust.Location.X, Exhaust.Location.Y, DeckHeight);
		FPuff& Puff = Spawn(Below + Out * Random.FRandRange(300.0f, 1200.0f) + FVector::UpVector * Random.FRandRange(150.0f, 400.0f),
			Out * Random.FRandRange(1200.0f, 2400.0f) + FVector::UpVector * Random.FRandRange(100.0f, 500.0f));
		Puff.StartRadius = Random.FRandRange(400.0f, 600.0f);
		Puff.Growth = Random.FRandRange(300.0f, 450.0f);
		Puff.MaxRadius = Random.FRandRange(2200.0f, 3000.0f);
		Puff.Life = Random.FRandRange(80.0f, 130.0f);
		Puff.Density = 0.8;
		Puff.Thinning = 0.8;
		Puff.Drag = 3.5;
		Puff.Rise = 60.0;
	}
	GroundBudget = FMath::Min(GroundBudget, 1.0);
}

void ALaunchSmokeActor::EmitTrail(const FExhaustState& Exhaust)
{
	if (Exhaust.Vacuum >= TrailVacuumLimit || Exhaust.Level < 0.05)
	{
		bTrailStarted = false;
		return;
	}
	// O rastro começa depois da chama, onde o gás já esfriou e virou fumaça.
	const FVector Point = Exhaust.Location + Exhaust.Axis * (0.6 * Exhaust.FlameLength * MetersToCentimeters);
	if (!bTrailStarted)
	{
		bTrailStarted = true;
		LastTrailPoint = Point;
		return;
	}
	// Com menos ar em volta, o gás se espalha mais: baforadas maiores, mais ralas e que crescem mais depressa.
	const double Vacuum = Exhaust.Vacuum;
	const double StartRadius = (1.2 * Exhaust.Radius + 1.5) * (1.0 + 6.0 * Vacuum) * MetersToCentimeters;
	const double Spacing = FMath::Max(0.7 * StartRadius, 50.0);
	const double Distance = FVector::Dist(Point, LastTrailPoint);
	const int32 Count = FMath::Min(FMath::FloorToInt32(Distance / Spacing), MaxSpawnPerFrame);
	for (int32 Index = 1; Index <= Count; ++Index)
	{
		const FVector Position = FMath::Lerp(LastTrailPoint, Point, Index * Spacing / Distance);
		const FVector Jitter = Random.GetUnitVector() * (0.25 * StartRadius);
		FPuff& Puff = Spawn(Position + Jitter, Exhaust.Axis * (3000.0 * (1.0 - Vacuum)) + Random.GetUnitVector() * 200.0);
		Puff.StartRadius = StartRadius * Random.FRandRange(0.85f, 1.15f);
		Puff.Growth = (120.0 + 500.0 * Vacuum) * Random.FRandRange(0.8f, 1.2f);
		Puff.MaxRadius = (2500.0 + 15000.0 * Vacuum) * Random.FRandRange(0.8f, 1.2f);
		Puff.Life = Random.FRandRange(180.0f, 300.0f);
		Puff.Density = 0.8 * FMath::Pow(1.0 - Vacuum, 0.35);
		Puff.Thinning = 1.1;
		Puff.Drag = 3.0;
		Puff.Rise = 20.0;
	}
	if (Count == MaxSpawnPerFrame || (Count == 0 && Distance > 100.0 * Spacing))
	{
		LastTrailPoint = Point;
	}
	else if (Count > 0)
	{
		LastTrailPoint = FMath::Lerp(LastTrailPoint, Point, Count * Spacing / Distance);
	}
}

void ALaunchSmokeActor::Simulate(double Dt)
{
	for (int32 Index = Live.Num() - 1; Index >= 0; --Index)
	{
		FPuff& Puff = Live[Index];
		Puff.Age += Dt;
		if (Puff.Age >= Puff.Life)
		{
			Live.RemoveAt(Index, 1, EAllowShrinking::No);
			continue;
		}
		// A velocidade própria se perde no ar (a fração exata para qualquer passo) e sobra o vento; o empuxo do ar
		// quente sobe a baforada até a mesma resistência equilibrá-lo.
		const FVector Wind = WindAt(Puff.Position.Z / MetersToCentimeters);
		const double Keep = FMath::Exp(-Dt / Puff.Drag);
		Puff.Velocity = Wind + (Puff.Velocity - Wind) * Keep + FVector::UpVector * (Puff.Rise * Puff.Drag * (1.0 - Keep));
		// O empurrão da turbulência muda aos poucos, sem depender do tamanho do passo (um passeio que volta à média).
		const double GustKeep = FMath::Exp(-Dt / GustTime);
		const double GustSize = GustBase + GustPerRadius * RadiusOf(Puff);
		Puff.Gust = Puff.Gust * GustKeep + Random.GetUnitVector() * (GustSize * FMath::Sqrt(1.0 - GustKeep * GustKeep));
		Puff.Position += (Puff.Velocity + Puff.Gust) * Dt;
		// Perto da plataforma, a nuvem rola sobre o chão em vez de entrar nele.
		const double Floor = DeckHeight + 0.35 * RadiusOf(Puff);
		if (Puff.Position.Z < Floor && FVector::DistSquared2D(Puff.Position, PlumePoint) < FMath::Square(300000.0))
		{
			Puff.Position.Z = Floor;
			Puff.Velocity.Z = FMath::Max(Puff.Velocity.Z, 0.0);
		}
	}
}

void ALaunchSmokeActor::Draw(const FExhaustState* Exhaust)
{
	FVector Camera = FVector::ZeroVector;
	if (const APlayerController* Controller = GetWorld()->GetFirstPlayerController(); Controller && Controller->PlayerCameraManager)
	{
		Camera = Controller->PlayerCameraManager->GetCameraLocation();
	}
	// Da mais longe para a mais perto: a ordem em que a Unreal desenha as instâncias translúcidas.
	TArray<int32> Order;
	Order.Reserve(Live.Num());
	TArray<double> Distance;
	Distance.SetNumUninitialized(Live.Num());
	for (int32 Index = 0; Index < Live.Num(); ++Index)
	{
		Order.Add(Index);
		Distance[Index] = FVector::DistSquared(Live[Index].Position, Camera);
	}
	Order.Sort([&Distance](int32 A, int32 B) { return Distance[A] > Distance[B]; });

	// O brilho da chama na fumaça: mais forte perto do meio da chama, e só com ar em volta.
	FVector Flame = FVector::ZeroVector;
	double FlameLight = 0.0, FlameReach = 1.0;
	if (Exhaust)
	{
		Flame = Exhaust->Location + Exhaust->Axis * (0.5 * Exhaust->FlameLength * MetersToCentimeters);
		FlameLight = Exhaust->Level * (1.0 - Exhaust->Vacuum);
		FlameReach = (8.0 + 0.3 * Exhaust->FlameLength) * MetersToCentimeters;
	}

	const int32 Needed = Live.Num();
	if (Puffs->GetInstanceCount() < Needed)
	{
		// Cresce aos pedaços; as instâncias que sobram ficam com escala zero.
		TArray<FTransform> Extra;
		Extra.Init(FTransform(FQuat::Identity, FVector::ZeroVector, FVector::ZeroVector), FMath::Max(Needed - Puffs->GetInstanceCount(), 256));
		Puffs->AddInstances(Extra, false, true);
	}
	const int32 Total = Puffs->GetInstanceCount();
	TArray<FTransform> Transforms;
	Transforms.Reserve(Total);
	TArray<float> Custom;
	Custom.Reserve(Total * CustomFloats);
	for (const int32 Index : Order)
	{
		const FPuff& Puff = Live[Index];
		const double Radius = RadiusOf(Puff);
		// Aparece em meio segundo, fica mais rala ao crescer e some no último terço da vida.
		const double FadeIn = FMath::Clamp(Puff.Age / 0.5, 0.0, 1.0);
		// No fim da vida, a baforada se rasga em fiapos (o material, pela idade) e só no último pedaço desbota.
		const double FadeOut = 1.0 - FMath::SmoothStep(0.85 * Puff.Life, Puff.Life, Puff.Age);
		const double Density = Puff.Density * FadeIn * FadeOut * FMath::Pow(Puff.StartRadius / Radius, Puff.Thinning);
		const double Glow = FlameLight * FMath::Exp(-FVector::Dist(Puff.Position, Flame) / (FlameReach + Radius));
		Transforms.Emplace(FQuat::Identity, Puff.Position, FVector(Radius / SphereRadius));
		Custom.Add(static_cast<float>(Density));
		Custom.Add(Puff.Seed);
		Custom.Add(static_cast<float>(Glow));
		Custom.Add(static_cast<float>(Radius));
		Custom.Add(static_cast<float>(Puff.Age / Puff.Life));
	}
	while (Transforms.Num() < Total)
	{
		Transforms.Emplace(FQuat::Identity, FVector::ZeroVector, FVector::ZeroVector);
		Custom.Append({0.0f, 0.0f, 0.0f, 0.0f, 0.0f});
	}
	Puffs->BatchUpdateInstancesTransforms(0, Transforms, true, false, true);
	Puffs->SetCustomData(0, Total - 1, Custom, true);
}

void ALaunchSmokeActor::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const UFlightSimulationSubsystem* Flight = GetWorld()->GetSubsystem<UFlightSimulationSubsystem>();
	if (bDisabled || !Flight || !Flight->IsLaunched())
	{
		return;
	}
	// O tempo do voo: a fumaça se desfaz na mesma aceleração do resto. Um quadro longo demais não vira um salto.
	const double Dt = FMath::Min(static_cast<double>(DeltaSeconds) * Flight->GetTimeWarp(), 2.0);

	FExhaustState Exhaust;
	const bool bBurning = Vehicle.IsValid() && Vehicle->GetExhaust(Exhaust);
	Simulate(Dt);
	if (bBurning)
	{
		if (bHasPad)
		{
			EmitPad(Exhaust, Dt);
		}
		EmitTrail(Exhaust);
	}
	else
	{
		bTrailStarted = false;
	}
	if (Live.Num() > 0)
	{
		Draw(bBurning ? &Exhaust : nullptr);
	}
	else if (Puffs->GetInstanceCount() > 1)
	{
		// A última baforada se desfez: nada mais a desenhar.
		Puffs->ClearInstances();
	}
}
