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
#include "Components/InputComponent.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformMisc.h"
#include "InputCoreTypes.h"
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
	constexpr double GroundCameraTime = 20.0;                   // s de voo vistos do solo, no automático
	constexpr double OnboardCameraTime = 12.0;                  // s de câmera de bordo depois de cada separação
	const FVector GroundCameraEye(-24000.0, 26000.0, 1800.0);  // cm: 350 m a oeste-sul da plataforma, 18 m acima
	constexpr double GroundCameraFraming = 200.0;               // m que a câmera no solo tenta manter no quadro
	constexpr double ChaseSide = 20000.0;                       // cm ao lado do foguete
	constexpr double ChaseBack = 3000.0;                        // cm para trás, ao longo do eixo

	struct FCameraName
	{
		EFlightCameraMode Mode;
		const TCHAR* Name;
	};
	constexpr FCameraName CameraNames[] = {
		{EFlightCameraMode::Auto, TEXT("auto")},
		{EFlightCameraMode::Ground, TEXT("solo")},
		{EFlightCameraMode::Chase, TEXT("perseguicao")},
		{EFlightCameraMode::Onboard, TEXT("bordo")},
	};

	bool ParseCameraName(const FString& Name, EFlightCameraMode& OutMode)
	{
		for (const FCameraName& Entry : CameraNames)
		{
			if (Name.Equals(Entry.Name, ESearchCase::IgnoreCase))
			{
				OutMode = Entry.Mode;
				return true;
			}
		}
		return false;
	}

	const TCHAR* CameraName(EFlightCameraMode Mode)
	{
		for (const FCameraName& Entry : CameraNames)
		{
			if (Entry.Mode == Mode)
			{
				return Entry.Name;
			}
		}
		return TEXT("?");
	}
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
		// A carga do M2. O nome do satélite ainda não está nos dados (veja Pedidos no contrato de modelagem).
		FlightVehicle->AddPayload(TEXT("Satellites/Mirante1"), TEXT("Mirante1"));
		// As câmeras se posicionam depois que o foguete se moveu neste quadro.
		AddTickPrerequisiteActor(FlightVehicle);
	}

	FlightCamera = World->SpawnActor<ACameraActor>();
	if (FlightCamera)
	{
		FlightCamera->GetCameraComponent()->SetFieldOfView(50.0f);
		if (APlayerController* Controller = World->GetFirstPlayerController())
		{
			Controller->SetViewTarget(FlightCamera);
			EnableInput(Controller);
			if (InputComponent)
			{
				InputComponent->BindKey(EKeys::C, IE_Pressed, this, &AOrbitalVenturesGameMode::CycleCamera);
			}
		}
	}
	FString CameraArgument;
	if (FParse::Value(FCommandLine::Get(), TEXT("FlightCamera="), CameraArgument) && !ParseCameraName(CameraArgument, CameraMode))
	{
		UE_LOG(LogFlight, Warning, TEXT("Camera desconhecida: %s"), *CameraArgument);
	}
	CameraCommand = IConsoleManager::Get().RegisterConsoleCommand(TEXT("ov.Camera"),
		TEXT("Escolhe a camera do voo: auto, solo, perseguicao ou bordo."),
		FConsoleCommandWithArgsDelegate::CreateUObject(this, &AOrbitalVenturesGameMode::HandleCameraCommand));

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
	FString ClipList;
	if (FParse::Value(FCommandLine::Get(), TEXT("RecordClip="), ClipList, false))
	{
		TArray<FString> Entries;
		ClipList.ParseIntoArray(Entries, TEXT(","));
		for (const FString& Entry : Entries)
		{
			FString StartText, EndText;
			if (Entry.Split(TEXT("-"), &StartText, &EndText) && FCString::Atod(*EndText) > FCString::Atod(*StartText))
			{
				Clips.Add({FCString::Atod(*StartText), FCString::Atod(*EndText)});
			}
			else
			{
				UE_LOG(LogFlight, Warning, TEXT("Trecho invalido em -RecordClip: %s (use inicio-fim, como 150-175)"), *Entry);
			}
		}
		Clips.Sort([](const FClip& A, const FClip& B) { return A.Start < B.Start; });
	}
	FParse::Value(FCommandLine::Get(), TEXT("ClipFps="), ClipFps);
	FParse::Value(FCommandLine::Get(), TEXT("ClipHold="), ClipHold);
	ClipFps = FMath::Clamp(ClipFps, 1.0, 120.0);
	ShowConsoles();
	if (FParse::Param(FCommandLine::Get(), TEXT("AutoLaunch")))
	{
		// Com capturas pedidas, o lançamento espera a cena e o terreno carregarem: se o voo corresse durante a
		// espera, as capturas sairiam em instantes posteriores aos pedidos.
		if (ScreenshotTimes.IsEmpty() && Clips.IsEmpty())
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
	if (CameraCommand)
	{
		IConsoleManager::Get().UnregisterConsoleObject(CameraCommand);
		CameraCommand = nullptr;
	}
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
	UpdateClip(*GetWorld()->GetSubsystem<UFlightSimulationSubsystem>());

	if (bQuitWhenFlightEnds && !bQuitRequested && Flight->GetSimulation()->GetOutcome() != Vehicle::EFlightOutcome::InFlight)
	{
		bQuitRequested = true;
		FPlatformMisc::RequestExitWithStatus(false, 0, TEXT("QuitWhenFlightEnds"));
	}
}

EFlightCameraMode AOrbitalVenturesGameMode::ChooseCamera(const UFlightSimulationSubsystem& Flight) const
{
	if (CameraMode != EFlightCameraMode::Auto)
	{
		return CameraMode;
	}
	const double Time = Flight.GetSimulation()->GetTime();
	if (!Flight.IsLaunched() || Time < GroundCameraTime)
	{
		return EFlightCameraMode::Ground;
	}
	for (const Vehicle::FFlightEvent& Event : Flight.GetSimulation()->GetEvents())
	{
		if (Event.Type == Vehicle::EFlightEventType::StageSeparation && Time - Event.Time < OnboardCameraTime)
		{
			return EFlightCameraMode::Onboard;
		}
	}
	return EFlightCameraMode::Chase;
}

void AOrbitalVenturesGameMode::UpdateCamera(const UFlightSimulationSubsystem& Flight)
{
	if (!FlightCamera || !FlightVehicle)
	{
		return;
	}

	EFlightCameraMode Mode = ChooseCamera(Flight);
	FTransform Onboard;
	if (Mode == EFlightCameraMode::Onboard && !FlightVehicle->GetOnboardCameraTransform(Onboard))
	{
		Mode = EFlightCameraMode::Chase;
	}
	if (Mode != ShownCamera)
	{
		UE_LOG(LogFlight, Display, TEXT("Camera: %s em T+%.1f s"), CameraName(Mode), Flight.GetSimulation()->GetTime());
		ShownCamera = Mode;
	}

	UCameraComponent* Camera = FlightCamera->GetCameraComponent();
	const FVector Location = Flight.GetVehicleWorldLocation();
	const FVector Direction = Flight.GetVehicleWorldDirection();
	switch (Mode)
	{
	case EFlightCameraMode::Ground:
	{
		// Como as câmeras de rastreio de um centro de lançamento: fica no lugar e fecha o zoom conforme o foguete se
		// afasta, para ele continuar com o mesmo tamanho na tela.
		const FVector Target = Location + Direction * 3300.0; // o meio do foguete
		const double Distance = FVector::Dist(GroundCameraEye, Target) / 100.0;
		Camera->SetFieldOfView(static_cast<float>(FMath::Clamp(FMath::RadiansToDegrees(2.0 * FMath::Atan(0.5 * GroundCameraFraming / Distance)), 1.5, 50.0)));
		FlightCamera->SetActorLocationAndRotation(GroundCameraEye, FRotationMatrix::MakeFromX(Target - GroundCameraEye).Rotator());
		break;
	}
	case EFlightCameraMode::Chase:
	{
		// Do lado +X do foguete: as metades da carenagem se abrem em ±Y, para a esquerda e a direita da imagem.
		const FVector Side = FlightVehicle->GetActorForwardVector();
		const FVector Target = Location + Direction * 2500.0;
		const FVector Eye = Target + Side * ChaseSide - Direction * ChaseBack;
		Camera->SetFieldOfView(50.0f);
		FlightCamera->SetActorLocationAndRotation(Eye, FRotationMatrix::MakeFromXZ(Target - Eye, Direction).Rotator());
		break;
	}
	case EFlightCameraMode::Onboard:
	default:
		Camera->SetFieldOfView(70.0f);
		FlightCamera->SetActorLocationAndRotation(Onboard.GetLocation(), Onboard.GetRotation());
		break;
	}
}

void AOrbitalVenturesGameMode::HandleCameraCommand(const TArray<FString>& Args)
{
	if (Args.Num() == 0 || !ParseCameraName(Args[0], CameraMode))
	{
		UE_LOG(LogFlight, Display, TEXT("Uso: ov.Camera auto|solo|perseguicao|bordo (agora: %s)"), CameraName(CameraMode));
		return;
	}
	UE_LOG(LogFlight, Display, TEXT("Camera escolhida: %s"), CameraName(CameraMode));
}

void AOrbitalVenturesGameMode::CycleCamera()
{
	CameraMode = static_cast<EFlightCameraMode>((static_cast<uint8>(CameraMode) + 1) % UE_ARRAY_COUNT(CameraNames));
	UE_LOG(LogFlight, Display, TEXT("Camera escolhida: %s"), CameraName(CameraMode));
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
		QuitIfCapturesDone();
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

void AOrbitalVenturesGameMode::UpdateClip(UFlightSimulationSubsystem& Flight)
{
	if (NextClip >= Clips.Num() || !Flight.IsLaunched())
	{
		return;
	}
	const FClip& Clip = Clips[NextClip];
	const double Time = Flight.GetSimulation()->GetTime();
	const double RealTime = GetWorld()->GetRealTimeSeconds();

	switch (ClipState)
	{
	case EClipState::Waiting:
		if (Time >= Clip.Start)
		{
			// Para o voo no início do trecho até o terreno carregar em volta da câmera.
			WarpBeforeClip = Flight.GetTimeWarp();
			Flight.SetTimeWarp(0.0);
			ClipHoldUntil = RealTime + ClipHold;
			ClipState = EClipState::Holding;
		}
		break;

	case EClipState::Holding:
		if (RealTime >= ClipHoldUntil)
		{
			// Passo fixo: cada quadro avança 1/ClipFps de voo, por mais que demore para ser desenhado e gravado.
			Flight.SetTimeWarp(1.0);
			Flight.SetFixedFrameStep(1.0 / ClipFps);
			ClipFrame = 0;
			ClipFolder = FPaths::ProjectIntermediateDir() / TEXT("Clips")
				/ FString::Printf(TEXT("%s_T+%04d-%04d"), *ScreenshotName, FMath::FloorToInt32(Clip.Start), FMath::FloorToInt32(Clip.End));
			ClipState = EClipState::Recording;
			UE_LOG(LogFlight, Display, TEXT("Gravando trecho T+%.1f a T+%.1f a %.0f quadros/s em %s"), Clip.Start, Clip.End, ClipFps, *ClipFolder);
		}
		break;

	case EClipState::Recording:
		if (Time > Clip.End)
		{
			Flight.SetFixedFrameStep(0.0);
			Flight.SetTimeWarp(WarpBeforeClip);
			UE_LOG(LogFlight, Display, TEXT("Trecho gravado: %d quadros em %s"), ClipFrame, *ClipFolder);
			ClipState = EClipState::Waiting;
			++NextClip;
			QuitIfCapturesDone();
			break;
		}
		// O pedido é atendido no fim deste quadro, depois que o foguete e a câmera já se moveram.
		FScreenshotRequest::RequestScreenshot(ClipFolder / FString::Printf(TEXT("%05d.png"), ClipFrame), true, false);
		++ClipFrame;
		break;
	}
}

void AOrbitalVenturesGameMode::QuitIfCapturesDone()
{
	if (!bQuitAfterScreenshot || bQuitRequested || bScreenshotPending || NextScreenshot < ScreenshotTimes.Num() || NextClip < Clips.Num())
	{
		return;
	}
	bQuitRequested = true;
	FPlatformMisc::RequestExitWithStatus(false, 0, TEXT("QuitAfterScreenshot"));
}
