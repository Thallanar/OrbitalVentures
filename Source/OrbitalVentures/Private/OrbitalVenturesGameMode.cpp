#include "OrbitalVenturesGameMode.h"

#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "CesiumEarth.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/SkyLight.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "Flight/FlightSimulationSubsystem.h"
#include "FlightConsoles.h"
#include "FlightVehicleActor.h"
#include "GameFramework/PlayerController.h"
#include "HAL/PlatformMisc.h"
#include "Math/RotationMatrix.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Orbital/Constants.h"
#include "UnrealClient.h"
#include "Vehicle/FlightReadout.h"
#include "Vehicle/ReferenceVehicles.h"

namespace
{
	constexpr double GameModePayloadMass = 10000.0;             // kg
	constexpr double GameModeGroundHalfWidth = 50000.0;         // m: 100 km de chão plano ao redor da plataforma
	constexpr double GameModeGroundCameraTime = 10.0;           // s de voo vistos da câmera no solo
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
	const Vehicle::FLaunchSite Site = ReferenceVehicles::MakeAlcantara();
	SpawnEnvironment(Site);

	UFlightSimulationSubsystem* Flight = World->GetSubsystem<UFlightSimulationSubsystem>();
	if (!Flight)
	{
		UE_LOG(LogFlight, Error, TEXT("UFlightSimulationSubsystem indisponivel neste mundo."));
		return;
	}

	const Vehicle::FVehicleDef Definition = ReferenceVehicles::MakeKestrel9(GameModePayloadMass);
	Vehicle::FAscentProfile Profile;
	Profile.TargetInclination = FMath::Abs(Site.Latitude);
	Flight->PrepareFlight(Definition, Site, Profile);

	FlightVehicle = World->SpawnActor<AFlightVehicleActor>();
	if (FlightVehicle)
	{
		FlightVehicle->BuildFromDefinition(Definition);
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
	FString ScreenshotList;
	if (FParse::Value(FCommandLine::Get(), TEXT("ScreenshotAt="), ScreenshotList, false))
	{
		TArray<FString> Entries;
		ScreenshotList.ParseIntoArray(Entries, TEXT(","));
		for (const FString& Entry : Entries)
		{
			ScreenshotTimes.Add(FCString::Atod(*Entry));
		}
		ScreenshotTimes.Sort();
	}
	FParse::Value(FCommandLine::Get(), TEXT("ScreenshotName="), ScreenshotName);
	FParse::Value(FCommandLine::Get(), TEXT("ScreenshotWarmup="), ScreenshotWarmup);
	bQuitAfterScreenshot = FParse::Param(FCommandLine::Get(), TEXT("QuitAfterScreenshot"));
	ShowConsoles();
	if (FParse::Param(FCommandLine::Get(), TEXT("AutoLaunch")))
	{
		// Com capturas pedidas, o lançamento espera a cena e o terreno carregarem: se o voo corresse durante a
		// espera, as capturas sairiam em instantes posteriores aos pedidos.
		if (ScreenshotTimes.IsEmpty())
		{
			Flight->Launch();
		}
		else
		{
			bLaunchAfterWarmup = true;
		}
	}
}

void AOrbitalVenturesGameMode::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	if (Consoles && GEngine && GEngine->GameViewport)
	{
		GEngine->GameViewport->RemoveViewportWidgetContent(Consoles.ToSharedRef());
	}
	Consoles.Reset();

	Super::EndPlay(EndPlayReason);
}

void AOrbitalVenturesGameMode::SpawnEnvironment(const Vehicle::FLaunchSite& Site)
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

	if (CesiumEarth::SpawnCesiumEarth(*World, Site))
	{
		return;
	}
	if (AStaticMeshActor* Ground = World->SpawnActor<AStaticMeshActor>())
	{
		// Sem a Terra do Cesium, um chão plano de referência perto da plataforma. O plano da engine mede 100 cm.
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

	if (bLaunchAfterWarmup && GetWorld()->GetRealTimeSeconds() >= ScreenshotWarmup)
	{
		bLaunchAfterWarmup = false;
		GetWorld()->GetSubsystem<UFlightSimulationSubsystem>()->Launch();
	}

	UpdateCamera(*Flight);
	UpdateScreenshot(*Flight);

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

void AOrbitalVenturesGameMode::ShowConsoles()
{
	if (!GEngine || !GEngine->GameViewport)
	{
		return;
	}

	TWeakObjectPtr<UWorld> WeakWorld = GetWorld();
	Consoles = SNew(SFlightConsoles).Source([WeakWorld]
	{
		const UWorld* World = WeakWorld.Get();
		const UFlightSimulationSubsystem* Flight = World ? World->GetSubsystem<UFlightSimulationSubsystem>() : nullptr;
		if (!Flight || !Flight->HasFlight())
		{
			return Vehicle::FFlightReadout();
		}
		return Vehicle::BuildFlightReadout(*Flight->GetSimulation(), Flight->IsLaunched(), Flight->GetTimeWarp());
	});
	GEngine->GameViewport->AddViewportWidgetContent(Consoles.ToSharedRef());
}

void AOrbitalVenturesGameMode::UpdateScreenshot(const UFlightSimulationSubsystem& Flight)
{
	// O pedido é atendido no fim do quadro em que foi feito; só então vale passar à próxima captura.
	if (bScreenshotPending)
	{
		if (FScreenshotRequest::IsScreenshotRequested())
		{
			return;
		}
		bScreenshotPending = false;
		++NextScreenshot;
		if (NextScreenshot == ScreenshotTimes.Num() && bQuitAfterScreenshot && !bQuitRequested)
		{
			bQuitRequested = true;
			FPlatformMisc::RequestExitWithStatus(false, 0, TEXT("QuitAfterScreenshot"));
		}
		return;
	}

	// Os consoles se remontam no quadro do lançamento: a primeira captura espera o quadro seguinte.
	if (!Flight.IsLaunched())
	{
		return;
	}
	if (!bLaunchSeen)
	{
		bLaunchSeen = true;
		return;
	}
	if (NextScreenshot >= ScreenshotTimes.Num() || GetWorld()->GetRealTimeSeconds() < ScreenshotWarmup
		|| Flight.GetSimulation()->GetTime() < ScreenshotTimes[NextScreenshot])
	{
		return;
	}

	const FString Filename = FPaths::ProjectSavedDir() / TEXT("Screenshots")
		/ FString::Printf(TEXT("%s_T+%04d.png"), *ScreenshotName, FMath::FloorToInt32(ScreenshotTimes[NextScreenshot]));
	FScreenshotRequest::RequestScreenshot(Filename, true, false);
	bScreenshotPending = true;
	UE_LOG(LogFlight, Display, TEXT("Captura pedida em T+%.1f s: %s"), Flight.GetSimulation()->GetTime(),
		*FPaths::ConvertRelativePathToFull(Filename));
}
