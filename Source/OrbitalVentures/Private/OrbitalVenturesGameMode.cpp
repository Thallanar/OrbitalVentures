#include "OrbitalVenturesGameMode.h"

#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/Engine.h"
#include "Engine/SkyLight.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "Flight/FlightSimulationSubsystem.h"
#include "FlightVehicleActor.h"
#include "GameFramework/PlayerController.h"
#include "HAL/PlatformMisc.h"
#include "Math/RotationMatrix.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Orbital/Constants.h"
#include "Vehicle/ReferenceVehicles.h"

namespace
{
	constexpr double GameModePayloadMass = 10000.0;             // kg
	constexpr double GameModeGroundHalfWidth = 50000.0;         // m: 100 km de chão plano ao redor da plataforma
	constexpr double GameModeGroundCameraTime = 10.0;           // s de voo vistos da câmera no solo
	constexpr uint64 GameModeTelemetryMessageKey = 0x0F117E1E;  // chave fixa: a linha é substituída a cada quadro
}

AOrbitalVenturesGameMode::AOrbitalVenturesGameMode()
{
	PrimaryActorTick.bCanEverTick = true;
	// O jogador é o controle de missão: não há personagem.
	DefaultPawnClass = nullptr;
}

void AOrbitalVenturesGameMode::StartPlay()
{
	Super::StartPlay();

	UWorld* World = GetWorld();
	SpawnEnvironment();

	UFlightSimulationSubsystem* Flight = World->GetSubsystem<UFlightSimulationSubsystem>();
	if (!Flight)
	{
		UE_LOG(LogFlight, Error, TEXT("UFlightSimulationSubsystem indisponivel neste mundo."));
		return;
	}

	const Vehicle::FLaunchSite Site = ReferenceVehicles::MakeAlcantara();
	const Vehicle::FVehicleDef Definition = ReferenceVehicles::MakeKestrel9(GameModePayloadMass);
	Vehicle::FAscentProfile Profile;
	Profile.TargetInclination = FMath::Abs(Site.Latitude);
	Flight->PrepareFlight(Definition, Site, Profile);

	FlightVehicle = World->SpawnActor<AFlightVehicleActor>();
	if (FlightVehicle)
	{
		FlightVehicle->BuildPlaceholder(Definition);
	}

	FlightCamera = World->SpawnActor<ACameraActor>();
	if (FlightCamera)
	{
		FlightCamera->GetCameraComponent()->SetFieldOfView(50.0f);
		if (APlayerController* Controller = World->GetFirstPlayerController())
		{
			Controller->SetViewTarget(FlightCamera);
		}
	}

	double Warp = 1.0;
	if (FParse::Value(FCommandLine::Get(), TEXT("FlightWarp="), Warp))
	{
		Flight->SetTimeWarp(Warp);
	}
	bQuitWhenFlightEnds = FParse::Param(FCommandLine::Get(), TEXT("QuitWhenFlightEnds"));
	if (FParse::Param(FCommandLine::Get(), TEXT("AutoLaunch")))
	{
		Flight->Launch();
	}
}

void AOrbitalVenturesGameMode::SpawnEnvironment()
{
	UWorld* World = GetWorld();

	if (ADirectionalLight* Sun = World->SpawnActor<ADirectionalLight>(FVector::ZeroVector, FRotator(-35.0, 60.0, 0.0)))
	{
		UDirectionalLightComponent* SunLight = Sun->GetComponent();
		SunLight->SetMobility(EComponentMobility::Movable);
		SunLight->SetAtmosphereSunLight(true);
		SunLight->SetIntensity(10.0f);
	}

	if (ASkyAtmosphere* Atmosphere = World->SpawnActor<ASkyAtmosphere>())
	{
		// Planeta em escala 1:1. O modo padrão põe o topo do planeta na origem do mundo, que é a plataforma.
		Atmosphere->GetComponent()->SetBottomRadius(static_cast<float>(Orbital::Constants::Earth::EquatorialRadius / 1000.0));
	}

	if (ASkyLight* Sky = World->SpawnActor<ASkyLight>())
	{
		Sky->GetLightComponent()->SetMobility(EComponentMobility::Movable);
		Sky->GetLightComponent()->SetRealTimeCapture(true);
	}

	if (AStaticMeshActor* Ground = World->SpawnActor<AStaticMeshActor>())
	{
		// Referência visual perto do solo até a Terra do Cesium chegar. O plano da engine mede 100 cm.
		UStaticMeshComponent* GroundMesh = Ground->GetStaticMeshComponent();
		GroundMesh->SetMobility(EComponentMobility::Movable);
		GroundMesh->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane")));
		Ground->SetActorScale3D(FVector(2.0 * GameModeGroundHalfWidth, 2.0 * GameModeGroundHalfWidth, 1.0));
	}
}

void AOrbitalVenturesGameMode::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	const UFlightSimulationSubsystem* Flight = GetWorld()->GetSubsystem<UFlightSimulationSubsystem>();
	if (!Flight || !Flight->HasFlight())
	{
		return;
	}

	UpdateCamera(*Flight);
	ShowTelemetry(*Flight);

	if (bQuitWhenFlightEnds && !bQuitRequested && Flight->GetSimulation()->GetOutcome() != Vehicle::EFlightOutcome::InFlight)
	{
		bQuitRequested = true;
		FPlatformMisc::RequestExitWithStatus(false, 0, TEXT("QuitWhenFlightEnds"));
	}
}

void AOrbitalVenturesGameMode::UpdateCamera(const UFlightSimulationSubsystem& Flight)
{
	if (!FlightCamera)
	{
		return;
	}

	const FVector Direction = Flight.GetVehicleWorldDirection();
	const FVector Target = Flight.GetVehicleWorldLocation() + Direction * 2500.0;

	// Provisório até as câmeras do passo 4: primeiro de um ponto fixo no solo, depois perseguindo o foguete.
	FVector Eye;
	if (!Flight.IsLaunched() || Flight.GetSimulation()->GetTime() < GameModeGroundCameraTime)
	{
		Eye = FVector(0.0, 25000.0, 2000.0);
	}
	else
	{
		Eye = Target - Direction * 30000.0 + FVector(0.0, 8000.0, 0.0);
	}
	FlightCamera->SetActorLocationAndRotation(Eye, FRotationMatrix::MakeFromX(Target - Eye).Rotator());
}

void AOrbitalVenturesGameMode::ShowTelemetry(const UFlightSimulationSubsystem& Flight) const
{
	if (!GEngine)
	{
		return;
	}

	const Vehicle::FTelemetry T = Flight.GetSimulation()->GetTelemetry();
	FString Text = FString::Printf(
		TEXT("T+%.1f s | %s | estagio %d | alt %.1f km | vel %.0f m/s | Q %.1f kPa | dv %.0f m/s | apo %.0f / peri %.0f km | warp %.0fx"),
		T.Time, UTF8_TO_TCHAR(Vehicle::FlightPhaseName(T.Phase)), T.StageIndex + 1, T.Altitude / 1000.0, T.InertialSpeed,
		T.DynamicPressure / 1000.0, T.DeltaVRemaining, T.ApoapsisAltitude / 1000.0, T.PeriapsisAltitude / 1000.0, Flight.GetTimeWarp());
	if (!Flight.IsLaunched())
	{
		Text += TEXT("\nNa plataforma em Alcantara. Abra o console (tecla a esquerda do 1) e digite ov.Launch; ov.Warp 10 acelera o tempo.");
	}
	GEngine->AddOnScreenDebugMessage(GameModeTelemetryMessageKey, 0.0f, FColor::Cyan, Text);
}
