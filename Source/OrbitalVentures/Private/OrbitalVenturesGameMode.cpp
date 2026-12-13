#include "OrbitalVenturesGameMode.h"

#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "BaseCamera.h"
#include "Cesium3DTileset.h"
#include "EngineUtils.h"
#include "Misc/FileHelper.h"
#include "DateBar.h"
#include "RainActor.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "BaseTerrainActor.h"
#include "BaseVegetationActor.h"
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
#include "CameraToast.h"
#include "FlightConsoles.h"
#include "FlightPerfLog.h"
#include "GroundPhoto.h"
#include "Engine/TextureRenderTarget2D.h"
#include "TerrainSampler.h"
#include "FlightVehicleActor.h"
#include "LaunchPadActor.h"
#include "LaunchSmokeActor.h"
#include "OrbitMapActor.h"
#include "PreflightPlanner.h"
#include "PreflightScreen.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/PlayerController.h"
#include "Components/InputComponent.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformMisc.h"
#include "InputCoreTypes.h"
#include "Math/RotationMatrix.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Orbital/Constants.h"
#include "UnrealClient.h"
#include "Vehicle/FlightReadout.h"
#include "Vehicle/Guidance.h"
#include "Vehicle/ReferenceVehicles.h"

namespace
{
	constexpr double GameModePayloadMass = 10000.0;             // kg
	constexpr double GameModeGroundHalfWidth = 50000.0;         // m: 100 km de chão plano ao redor da plataforma
	constexpr double GroundCameraTime = 20.0;                   // s de voo vistos do solo, no automático
	constexpr double OnboardCameraTime = 18.0;                  // s de câmera de bordo desde o corte dos motores de cada estágio
	// Duas câmeras no solo, como nas transmissões: uma perto, que enquadra a plataforma na contagem e na decolagem,
	// e uma de rastreio, longe e quase de lado para a trajetória (que vai para o leste). Olhando de perto e de baixo,
	// a inclinação do foguete aparece muito maior do que é; de longe, ela aparece como é.
	const FVector PadCameraEye(-70000.0, 75000.0, 3000.0);       // cm: ~1 km a sudoeste, 30 m acima
	const FVector TrackingCameraEye(-70000.0, 190000.0, 3000.0); // cm: 2 km a sul-sudoeste, 30 m acima
	constexpr double GroundCameraRange = 8000000.0;               // cm: a 80 km, o foguete vira um ponto mesmo com o zoom máximo
	constexpr double TrackingCameraTime = 8.0;                   // s de voo: o foguete já passou a torre, e o tombo começa logo depois
	constexpr double GroundCameraFraming = 200.0;               // m que a câmera no solo tenta manter no quadro
	constexpr double ChaseSide = 20000.0;                       // cm ao lado do foguete
	constexpr double ChaseBack = 3000.0;                        // cm para trás, ao longo do eixo
	constexpr double PayloadChaseSide = 2500.0;                 // cm atrás do satélite, na órbita: ele tem 5 m
	constexpr double PayloadChaseAbove = 900.0;                 // cm acima do satélite, para a Terra aparecer atrás dele
	constexpr double MapCameraDistance = 3.0;                   // raios da Terra da mira até a câmera do mapa
	constexpr double MapCameraElevation = 40.0;                 // graus acima do plano da órbita
	constexpr double MapAimFraction = 0.6;                      // a mira vai do centro da Terra (0) até o corpo acompanhado (1)
	constexpr double MapLinePixels = 2.0;                       // espessura das órbitas na tela
	constexpr double MapMarkerPixels = 9.0;                     // tamanho do marcador de cada corpo
	constexpr double SatelliteCameraAfterSeparation = 40.0;     // s depois da soltura: as asas já abriram, e o diretor mostra a vista do satélite
	constexpr double MapAfterSeparationTime = 100.0;            // s depois da soltura: o satélite já aponta para a Terra, e o diretor mostra o mapa
	constexpr double WarpSteps[] = {1.0, 2.0, 5.0, 10.0, 50.0, 100.0}; // aceleração do tempo pelas setas
	constexpr float BaseMapAerialScale = 0.3f;                  // o véu do ar no modo mapa da base, em relação ao normal
	constexpr float BaseMapExposureBias = -1.5f;                // EV no modo mapa: o fora escuro não clareia o mapa
	// Câmera livre: a distância é proporcional ao tamanho do que ela acompanha, e o mouse gira em graus por unidade.
	constexpr double FreeDistanceFactor = 2.6;      // tamanhos do alvo até a câmera, sem zoom: o alvo inteiro cabe na altura da imagem, com folga
	constexpr double FreeLookDegreesPerUnit = 1.2;  // graus por unidade do eixo do mouse
	constexpr double FreeMaxPitch = 89.0;           // graus: para não passar por cima do polo e virar a imagem
	constexpr double FreeZoomStep = 0.85;           // cada clique da roda
	constexpr double FreeMinZoom = 0.15;
	constexpr double FreeMaxZoom = 40.0;
	constexpr double SatelliteSize = 1500.0;        // cm, o Mirante-1 com as asas abertas (a envergadura ainda não está nos dados)
	constexpr int32 FreeSatelliteTarget = -2;       // o alvo da câmera livre depois da soltura
	constexpr double FreeBlendTime = 2.0;           // s de deslize quando o alvo muda (separação e soltura)
	constexpr double FreeMaxFrameStep = 1.0 / 30.0; // s: o deslize e o giro automático andam no máximo isso por quadro
	constexpr double FreeMinHeight = 200.0;         // cm acima do nível da plataforma: perto do chão, a câmera não entra na terra
	constexpr double FreeGroundRange = 1000000.0;   // cm: até 10 km da plataforma, o nível dela vale como o chão
	constexpr double BaseMaxDistance = 6000.0;       // m: o mapa inteiro cabe na vista, e a névoa esconde o fim do horizonte
	constexpr int32 GroundPhotoResolution = 4096;    // pixels por lado: 1,2 m por pixel em 5 km, perto da imagem do Cesium
	constexpr double PreflightShotSettle = 0.5;                 // s reais depois de cada mudança, antes da captura do pré-voo
	constexpr int32 PreflightScreenZOrder = 10;                 // por cima dos consoles
	constexpr float SunBaseIntensity = 10.0f;                  // lux do Sol num dia limpo; as nuvens e a chuva o diminuem

	/** Os nomes dos ajustes no ov.Preflight, sem acento, como os outros comandos. */
	struct FPreflightFieldName
	{
		Vehicle::EPreflightField Field;
		const TCHAR* Name;
	};
	constexpr FPreflightFieldName PreflightFieldNames[] = {
		{Vehicle::EPreflightField::Payload, TEXT("carga")},
		{Vehicle::EPreflightField::TargetAltitude, TEXT("altitude")},
		{Vehicle::EPreflightField::TargetInclination, TEXT("inclinacao")},
		{Vehicle::EPreflightField::PitchoverAltitude, TEXT("giro")},
		{Vehicle::EPreflightField::PitchoverRate, TEXT("taxa")},
		{Vehicle::EPreflightField::Aggressiveness, TEXT("tombo")},
	};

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
		{EFlightCameraMode::Map, TEXT("mapa")},
		{EFlightCameraMode::Satellite, TEXT("satelite")},
		{EFlightCameraMode::Free, TEXT("livre")},
		{EFlightCameraMode::Base, TEXT("base")},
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

	/** O nome da câmera para o jogador, com acento, e a dica dos controles dela. */
	struct FCameraLabel
	{
		EFlightCameraMode Mode;
		const TCHAR* Title;
		const TCHAR* Controls;
	};
	constexpr FCameraLabel CameraLabels[] = {
		{EFlightCameraMode::Auto, TEXT("Automática"), TEXT("")},
		{EFlightCameraMode::Ground, TEXT("Solo"), TEXT("")},
		{EFlightCameraMode::Chase, TEXT("Perseguição"), TEXT("")},
		{EFlightCameraMode::Onboard, TEXT("Bordo"), TEXT("")},
		{EFlightCameraMode::Map, TEXT("Mapa orbital"), TEXT("roda do mouse aproxima e afasta")},
		{EFlightCameraMode::Satellite, TEXT("Satélite"), TEXT("")},
		{EFlightCameraMode::Free, TEXT("Livre"), TEXT("arraste para girar · roda aproxima e afasta")},
		{EFlightCameraMode::Base, TEXT("Base"), TEXT("bordas da tela, W A S D ou ← → movem · botão do meio arrasta: gira e inclina · roda: zoom · Q E giram")},
	};

	const FCameraLabel& CameraLabel(EFlightCameraMode Mode)
	{
		for (const FCameraLabel& Label : CameraLabels)
		{
			if (Label.Mode == Mode)
			{
				return Label;
			}
		}
		return CameraLabels[0];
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
	LaunchSite = ReferenceVehicles::MakeAlcantara();
	const Vehicle::FLaunchSite& Site = LaunchSite;
	SpawnEnvironment(Site);

	UFlightSimulationSubsystem* Flight = World->GetSubsystem<UFlightSimulationSubsystem>();
	if (!Flight)
	{
		UE_LOG(LogFlight, Error, TEXT("UFlightSimulationSubsystem indisponivel neste mundo."));
		return;
	}

	// Até o jogador confirmar o pré-voo, o voo preparado é o padrão: o mesmo do LaunchSim sem opções.
	PreflightSettings = Vehicle::MakeDefaultPreflightSettings(Site, GameModePayloadMass);
	const Vehicle::FVehicleDef Definition = MakeDefinition();
	Flight->PrepareFlight(Definition, Site, PreflightSettings.Profile);

	FlightVehicle = World->SpawnActor<AFlightVehicleActor>();
	if (FlightVehicle)
	{
		FlightVehicle->BuildFromDefinition(Definition);
		// A carga do M2. O nome do satélite ainda não está nos dados (veja Pedidos no contrato de modelagem).
		FlightVehicle->AddPayload(TEXT("Satellites/Mirante1"), TEXT("Mirante1"));
		// As câmeras se posicionam depois que o foguete se moveu neste quadro.
		AddTickPrerequisiteActor(FlightVehicle);
		// A nuvem da plataforma e o rastro no céu. -NoSmoke tira a fumaça, para comparar o desempenho.
		LaunchSmoke = World->SpawnActor<ALaunchSmokeActor>();
		if (LaunchSmoke)
		{
			LaunchSmoke->Setup(FlightVehicle, LaunchPad);
		}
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
				InputComponent->BindKey(EKeys::M, IE_Pressed, this, &AOrbitalVenturesGameMode::ToggleMap);
				InputComponent->BindKey(EKeys::MouseScrollUp, IE_Pressed, this, &AOrbitalVenturesGameMode::ZoomMapIn);
				InputComponent->BindKey(EKeys::MouseScrollDown, IE_Pressed, this, &AOrbitalVenturesGameMode::ZoomMapOut);
				for (const FKey& Button : {EKeys::LeftMouseButton, EKeys::RightMouseButton})
				{
					InputComponent->BindKey(Button, IE_Pressed, this, &AOrbitalVenturesGameMode::FreeDragPressed);
					InputComponent->BindKey(Button, IE_Released, this, &AOrbitalVenturesGameMode::FreeDragReleased);
				}
				InputComponent->BindKey(EKeys::MiddleMouseButton, IE_Pressed, this, &AOrbitalVenturesGameMode::BaseDragPressed);
				InputComponent->BindKey(EKeys::MiddleMouseButton, IE_Released, this, &AOrbitalVenturesGameMode::BaseDragReleased);
				InputComponent->BindAxisKey(EKeys::MouseX, this, &AOrbitalVenturesGameMode::FreeLookX);
				InputComponent->BindAxisKey(EKeys::MouseY, this, &AOrbitalVenturesGameMode::FreeLookY);
				InputComponent->BindKey(EKeys::SpaceBar, IE_Pressed, this, &AOrbitalVenturesGameMode::StartCountdown);
				InputComponent->BindKey(EKeys::Up, IE_Pressed, this, &AOrbitalVenturesGameMode::IncreaseWarp);
				InputComponent->BindKey(EKeys::Down, IE_Pressed, this, &AOrbitalVenturesGameMode::DecreaseWarp);
				// O relógio da partida: P pausa e continua; 1, 2 e 3 escolhem 1×, 2× e 4×.
				InputComponent->BindKey(EKeys::P, IE_Pressed, this, &AOrbitalVenturesGameMode::ToggleClockPause);
				InputComponent->BindKey(EKeys::One, IE_Pressed, this, &AOrbitalVenturesGameMode::ClockSpeed1);
				InputComponent->BindKey(EKeys::Two, IE_Pressed, this, &AOrbitalVenturesGameMode::ClockSpeed2);
				InputComponent->BindKey(EKeys::Three, IE_Pressed, this, &AOrbitalVenturesGameMode::ClockSpeed3);
			}
		}
	}
	FString CameraArgument;
	if (FParse::Value(FCommandLine::Get(), TEXT("FlightCamera="), CameraArgument) && !ParseCameraName(CameraArgument, CameraMode))
	{
		UE_LOG(LogFlight, Warning, TEXT("Camera desconhecida: %s"), *CameraArgument);
	}
	// Jogando, o jogo abre na câmera da base, a de RTS; na contagem, o diretor automático assume o lançamento (veja
	// HandOverToLaunchCameras). As execuções de teste e captura (-AutoLaunch, -FlightCamera) continuam com o diretor.
	if (CameraArgument.IsEmpty() && !FParse::Param(FCommandLine::Get(), TEXT("AutoLaunch")))
	{
		CameraMode = EFlightCameraMode::Base;
		bBaseCameraAtStart = true;
	}
	CameraCommand = IConsoleManager::Get().RegisterConsoleCommand(TEXT("ov.Camera"),
		TEXT("Escolhe a camera: auto, solo, perseguicao, bordo, mapa, satelite, livre ou base."),
		FConsoleCommandWithArgsDelegate::CreateUObject(this, &AOrbitalVenturesGameMode::HandleCameraCommand));

	FParse::Value(FCommandLine::Get(), TEXT("FreeCameraSpin="), FreeSpin);
	FString CommandList;
	if (FParse::Value(FCommandLine::Get(), TEXT("ConsoleAt="), CommandList, false))
	{
		TArray<FString> Entries;
		CommandList.ParseIntoArray(Entries, TEXT(";"));
		for (const FString& Entry : Entries)
		{
			FString TimeText, Command;
			if (Entry.Split(TEXT(":"), &TimeText, &Command))
			{
				TimedCommands.Add({FCString::Atod(*TimeText), Command.TrimStartAndEnd()});
			}
		}
		TimedCommands.Sort([](const FTimedCommand& A, const FTimedCommand& B) { return A.Time < B.Time; });
	}
	FString TerrainPath;
	const bool bSampleTerrain = FParse::Value(FCommandLine::Get(), TEXT("SampleTerrain="), TerrainPath);
	if (bSampleTerrain)
	{
		double HalfSize = 2500.0;
		double Spacing = 5.0;
		FParse::Value(FCommandLine::Get(), TEXT("SampleHalfSize="), HalfSize);
		FParse::Value(FCommandLine::Get(), TEXT("SampleSpacing="), Spacing);
		TerrainSampler = MakeShared<FTerrainSampler>(FPaths::IsRelative(TerrainPath) ? FPaths::ProjectDir() / TerrainPath : TerrainPath, HalfSize, Spacing);
	}
	BaseCamera = MakeShared<FBaseCamera>();
	if (BaseTerrain)
	{
		// A câmera da base fica presa ao mapa: o ponto olhado não sai dele, e o zoom não mostra o fim do horizonte.
		BaseCamera->SetBounds(BaseTerrain->GetArea(), BaseMaxDistance);
	}
	if (PadClearArea.bIsValid)
	{
		// O pátio fica 15 cm acima do chão do sítio.
		BaseCamera->SetPadArea(PadClearArea, 15.0);
	}
	// O percurso da base nomeia as capturas: o nome precisa estar lido antes dele.
	FParse::Value(FCommandLine::Get(), TEXT("ScreenshotName="), ScreenshotName);
	FString SurveyList;
	const bool bBaseSurvey = FParse::Param(FCommandLine::Get(), TEXT("BaseSurvey")) || FParse::Value(FCommandLine::Get(), TEXT("BaseSurvey="), SurveyList, false);
	if (bBaseSurvey)
	{
		// Da órbita baixa de um RTS até o chão: as alturas em que o jogador vai passar a maior parte do tempo.
		TArray<double> Heights = {20000.0, 10000.0, 5000.0, 2000.0, 1000.0, 500.0, 200.0, 100.0, 50.0, 30.0};
		if (!SurveyList.IsEmpty())
		{
			TArray<FString> Entries;
			SurveyList.ParseIntoArray(Entries, TEXT(","));
			Heights.Reset();
			for (const FString& Entry : Entries)
			{
				Heights.Add(FCString::Atod(*Entry));
			}
		}
		double Settle = 30.0;
		double Measure = 10.0;
		FParse::Value(FCommandLine::Get(), TEXT("BaseSettle="), Settle);
		FParse::Value(FCommandLine::Get(), TEXT("BaseMeasure="), Measure);
		FString FocusText;
		if (FParse::Value(FCommandLine::Get(), TEXT("BaseFocus="), FocusText, false))
		{
			FString XText, YText;
			if (FocusText.Split(TEXT(","), &XText, &YText))
			{
				BaseCamera->SetFocus(FVector2D(FCString::Atod(*XText), FCString::Atod(*YText)));
			}
		}
		if (FParse::Param(FCommandLine::Get(), TEXT("BaseMapMode")))
		{
			BaseCamera->SetMapMode(true);
		}
		double SurveyYaw = 0.0;
		if (FParse::Value(FCommandLine::Get(), TEXT("BaseYaw="), SurveyYaw))
		{
			BaseCamera->SetYaw(SurveyYaw);
		}
		double SurveyPitch = 0.0;
		if (FParse::Value(FCommandLine::Get(), TEXT("BasePitch="), SurveyPitch))
		{
			BaseCamera->SetSurveyPitch(SurveyPitch);
		}
		BaseCamera->StartSurvey(Heights, Settle, Measure, ScreenshotName);
		CameraMode = EFlightCameraMode::Base;
		UE_LOG(LogFlight, Display, TEXT("Percurso da base: %d alturas, ate %.0f s de carregamento e %.0f s de medida em cada"), Heights.Num(), Settle, Measure);
	}
	else
	{
		// Fora do percurso, as mesmas opções põem a câmera da base num lugar fixo, para os vídeos do record_clip.sh
		// (por exemplo, o mar: -FlightCamera=base -BaseFocus=900,0 -BaseYaw=0 -BaseHeight=60 -BasePitch=30).
		FString FocusText;
		if (FParse::Value(FCommandLine::Get(), TEXT("BaseFocus="), FocusText, false))
		{
			FString XText, YText;
			if (FocusText.Split(TEXT(","), &XText, &YText))
			{
				BaseCamera->SetFocus(FVector2D(FCString::Atod(*XText), FCString::Atod(*YText)));
			}
		}
		double ViewYaw = 0.0;
		if (FParse::Value(FCommandLine::Get(), TEXT("BaseYaw="), ViewYaw))
		{
			BaseCamera->SetYaw(ViewYaw);
		}
		double ViewHeight = 0.0;
		if (FParse::Value(FCommandLine::Get(), TEXT("BaseHeight="), ViewHeight))
		{
			double ViewPitch = 0.0;
			FParse::Value(FCommandLine::Get(), TEXT("BasePitch="), ViewPitch);
			BaseCamera->SetView(ViewHeight, ViewPitch);
		}
	}
	FString PerfName;
	if (FParse::Value(FCommandLine::Get(), TEXT("PerfLog="), PerfName))
	{
		PerfLog = MakeShared<FFlightPerfLog>(PerfName);
	}
	if (FParse::Value(FCommandLine::Get(), TEXT("FreeCameraPitch="), FreePitch))
	{
		FreePitch = FMath::Clamp(FreePitch, -FreeMaxPitch, FreeMaxPitch);
	}
	// Para capturas de perto: -FreeCameraZoom=0.3 aproxima, -FreeCameraAim=-0.6 desce o alvo para os motores (em
	// frações da altura do que voa, ao longo do eixo do foguete).
	if (FParse::Value(FCommandLine::Get(), TEXT("FreeCameraZoom="), FreeZoom))
	{
		FreeZoom = FMath::Clamp(FreeZoom, FreeMinZoom, FreeMaxZoom);
	}
	FParse::Value(FCommandLine::Get(), TEXT("FreeCameraAim="), FreeAim);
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
	InitClock();
	ShowDateBar();
	PreflightCommand = IConsoleManager::Get().RegisterConsoleCommand(TEXT("ov.Preflight"),
		TEXT("Muda um ajuste do pre-voo: ov.Preflight <carga|altitude|inclinacao|giro|taxa|tombo> <valor>, ov.Preflight sugestao <0|1> ou ov.Preflight confirmar."),
		FConsoleCommandWithArgsDelegate::CreateUObject(this, &AOrbitalVenturesGameMode::HandlePreflightCommand));
	FString ShotList;
	if (FParse::Value(FCommandLine::Get(), TEXT("PreflightShots="), ShotList, false))
	{
		ShotList.ParseIntoArray(PreflightShots, TEXT(","));
	}
	if (bBaseSurvey || bSampleTerrain)
	{
		// O percurso e a amostragem do relevo trabalham com o foguete parado na plataforma: sem pré-voo e sem lançamento.
	}
	else if (!FParse::Param(FCommandLine::Get(), TEXT("AutoLaunch")))
	{
		ShowPreflight();
	}
	else
	{
		// -AutoLaunch voa sem vento, como o LaunchSim sem opções; com -AutoLaunchWeather, com o vento do dia (no log).
		if (FParse::Param(FCommandLine::Get(), TEXT("AutoLaunchWeather")) && Clock.IsReady())
		{
			const Weather::FWindProfile Wind = DayWind();
			Flight->SetWind(Wind);
			UE_LOG(LogFlight, Display, TEXT("Vento do voo: %.1f,%.0f,%.1f,%.0f (%s)"), Wind.SurfaceMs, Wind.SurfaceFromDeg, Wind.UpperMs,
				Wind.UpperFromDeg, UTF8_TO_TCHAR(Clock.GetDate().ToString().c_str()));
		}
		// Com capturas pedidas, o lançamento espera a cena e o terreno carregarem: se o voo corresse durante a
		// espera, as capturas sairiam em instantes posteriores aos pedidos. Sem capturas, como na comparação de
		// eventos, o lançamento é imediato, sem contagem final.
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
	if (PreflightCommand)
	{
		IConsoleManager::Get().UnregisterConsoleObject(PreflightCommand);
		PreflightCommand = nullptr;
	}
	for (IConsoleObject** Command : {&DateCommand, &SpeedCommand, &WeatherCommand})
	{
		if (*Command)
		{
			IConsoleManager::Get().UnregisterConsoleObject(*Command);
			*Command = nullptr;
		}
	}
	if (DateBar && GEngine && GEngine->GameViewport)
	{
		GEngine->GameViewport->RemoveViewportWidgetContent(DateBar.ToSharedRef());
	}
	DateBar.Reset();
	if (Consoles && GEngine && GEngine->GameViewport)
	{
		GEngine->GameViewport->RemoveViewportWidgetContent(Consoles.ToSharedRef());
	}
	Consoles.Reset();
	if (CameraToast && GEngine && GEngine->GameViewport)
	{
		GEngine->GameViewport->RemoveViewportWidgetContent(CameraToast.ToSharedRef());
	}
	CameraToast.Reset();
	if (PreflightScreen && GEngine && GEngine->GameViewport)
	{
		GEngine->GameViewport->RemoveViewportWidgetContent(PreflightScreen.ToSharedRef());
	}
	PreflightScreen.Reset();
	// Espera as contas em andamento: elas só usam cópias, mas não devem passar do fim do jogo.
	Planner.Reset();
	PerfLog.Reset();

	Super::EndPlay(EndPlayReason);
}

void AOrbitalVenturesGameMode::SpawnEnvironment(const Vehicle::FLaunchSite& Site)
{
	UWorld* World = GetWorld();

	if (ADirectionalLight* Sun = World->SpawnActor<ADirectionalLight>(FVector::ZeroVector, FRotator(-35.0, 60.0, 0.0)))
	{
		SunLight = Sun->GetComponent();
		SunLight->SetMobility(EComponentMobility::Movable);
		SunLight->SetAtmosphereSunLight(true);
		SunLight->SetIntensity(SunBaseIntensity);
	}

	if (ASkyAtmosphere* AtmosphereActor = World->SpawnActor<ASkyAtmosphere>())
	{
		// Planeta em escala 1:1. O modo padrão põe o topo do planeta na origem do mundo, que é a plataforma.
		Atmosphere = AtmosphereActor->GetComponent();
		Atmosphere->SetBottomRadius(static_cast<float>(Orbital::Constants::Earth::EquatorialRadius / 1000.0));
	}

	if (ASkyLight* Sky = World->SpawnActor<ASkyLight>())
	{
		SkyLight = Sky->GetLightComponent();
		SkyLight->SetMobility(EComponentMobility::Movable);
		SkyLight->SetRealTimeCapture(true);
	}

	// A plataforma tem o pivô na origem do mundo: o pivô dela é o ponto de referência do foguete.
	OrbitMap = World->SpawnActor<AOrbitMapActor>();
	LaunchPad = World->SpawnActor<ALaunchPadActor>(FVector::ZeroVector, ALaunchPadActor::GetPlacementRotation());
	const bool bHasPad = LaunchPad && LaunchPad->Build();
	const FBox2D ClearArea = bHasPad ? ALaunchPadActor::GetDeckRectangle() : FBox2D(ForceInit);
	PadClearArea = ClearArea;

	// O chão próprio da base (M2.5, passo 4). -NoBaseTerrain volta ao Cesium sozinho, para comparar.
	const FString TerrainPath = FPaths::ProjectDir() / TEXT("Data/Sites/Alcantara/relevo.ovhf");
	if (!FParse::Param(FCommandLine::Get(), TEXT("NoBaseTerrain")) && FPaths::FileExists(TerrainPath))
	{
		BaseTerrain = World->SpawnActor<ABaseTerrainActor>();
		// Os rios do sítio (Tools/Terrain/rios.py); -NoRivers os tira, para comparar o desempenho.
		const FString RiversPath = FParse::Param(FCommandLine::Get(), TEXT("NoRivers")) ? FString() : FPaths::ProjectDir() / TEXT("Data/Sites/Alcantara/rios.txt");
		if (BaseTerrain && !BaseTerrain->Build(TerrainPath, ClearArea, RiversPath))
		{
			BaseTerrain->Destroy();
			BaseTerrain = nullptr;
		}
		if (BaseTerrain)
		{
			BaseTerrain->BuildSurroundings(FPaths::ProjectDir() / TEXT("Data/Sites/Alcantara/relevo_entorno.ovhf"));
		}
	}
	// O chão "do zero" (-GroundSource=regras): os tipos de chão saem de regras sobre o relevo, e não da foto de satélite,
	// e a foto nem é tirada. Com a foto (o padrão), os dois podem ser comparados nas mesmas capturas.
	FString GroundSource;
	FParse::Value(FCommandLine::Get(), TEXT("GroundSource="), GroundSource);
	const bool bRuleGround = BaseTerrain && GroundSource.Equals(TEXT("regras"), ESearchCase::IgnoreCase);
	if (bRuleGround)
	{
		TArray<FBox2D> Clearings;
		if (ClearArea.bIsValid)
		{
			Clearings.Add(ClearArea);
		}
		int32 RuleMapSize = 0;
		const std::vector<uint8_t> RuleClassMap = BaseTerrain->BuildRuleGround(Clearings, RuleMapSize);
		SpawnVegetation(RuleClassMap, RuleMapSize);
	}
	// A foto de satélite do chão vem do cache local quando existe: então o Cesium já nasce recortado na área e o chão
	// aparece pronto. Sem ela, o jogo a tira agora (só na primeira vez nesta máquina).
	const FString PhotoCache = BaseTerrain && !bRuleGround ? FGroundPhoto::CachePathFor(UTF8_TO_TCHAR(Site.Name.c_str()), BaseTerrain->GetArea(), GroundPhotoResolution) : FString();
	UTexture* CachedClasses = nullptr;
	std::vector<uint8_t> CachedClassMap;
	UTexture* CachedPhoto = BaseTerrain && !bRuleGround ? FGroundPhoto::LoadCached(PhotoCache, CachedClasses, &CachedClassMap) : nullptr;
	if (CachedPhoto)
	{
		BaseTerrain->ApplyPhoto(CachedPhoto, CachedClasses, BaseTerrain->GetArea());
		SpawnVegetation(CachedClassMap, FGroundPhoto::GetClassMapSize());
	}
	// A foto do entorno, a área maior em volta, também do cache quando existe.
	const FBox2D SurroundingsArea = BaseTerrain && !bRuleGround ? BaseTerrain->GetSurroundingsArea() : FBox2D(ForceInit);
	SurroundingsPhotoCache = SurroundingsArea.bIsValid ? FGroundPhoto::CachePathFor(UTF8_TO_TCHAR(Site.Name.c_str()), SurroundingsArea, GroundPhotoResolution) : FString();
	UTexture* CachedSurroundingsClasses = nullptr;
	UTexture* CachedSurroundings = SurroundingsArea.bIsValid ? FGroundPhoto::LoadCached(SurroundingsPhotoCache, CachedSurroundingsClasses) : nullptr;
	if (CachedSurroundings)
	{
		BaseTerrain->ApplySurroundingsPhoto(CachedSurroundings, CachedSurroundingsClasses, SurroundingsArea);
	}
	bSurroundingsPhotoPending = SurroundingsArea.bIsValid && !CachedSurroundings;
	const bool bGroundReady = CachedPhoto || bRuleGround;
	if (CesiumEarth::SpawnCesiumEarth(*World, Site, bGroundReady ? BaseTerrain->GetArea() : ClearArea))
	{
		if (BaseTerrain && !bGroundReady)
		{
			// Primeiro, a foto do mapa, com o Cesium inteiro: até ela sair, o chão da base fica escondido, e o Cesium
			// continua visível ali. Depois, o Cesium é recortado na área e o chão aparece com a foto.
			BaseTerrain->SetActorHiddenInGame(true);
			GroundPhoto = MakeShared<FGroundPhoto>(*World, BaseTerrain->GetArea(), GroundPhotoResolution, PhotoCache);
		}
		else
		{
			StartSurroundingsPhoto();
		}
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

	UpdateGroundPhoto(DeltaSeconds);
	UpdateClock(*Flight, DeltaSeconds);
	if (bPreflight)
	{
		UpdatePreflight();
		UpdatePreflightShots();
	}

	// A contagem final termina quando a espera acaba: o terreno carrega durante a espera, e as capturas
	// depois do lançamento saem nos instantes pedidos.
	const double RealTime = GetWorld()->GetRealTimeSeconds();
	if (bLaunchAfterWarmup && RealTime >= ScreenshotWarmup - UFlightSimulationSubsystem::DefaultCountdown)
	{
		bLaunchAfterWarmup = false;
		GetWorld()->GetSubsystem<UFlightSimulationSubsystem>()->RequestLaunch(ScreenshotWarmup - RealTime);
	}

	if (LaunchPad)
	{
		// Os braços ficam ligados até a contagem final e se recolhem nos últimos segundos dela.
		LaunchPad->SetSecondsToLaunch(Flight->GetSecondsToLaunch());
	}
	UpdateCamera(*Flight);
	UpdateWeatherVisuals(DeltaSeconds);
	const double MissionTime = Flight->IsLaunched() ? Flight->GetSimulation()->GetTime() : -Flight->GetSecondsToLaunch();
	for (; NextTimedCommand < TimedCommands.Num() && MissionTime >= TimedCommands[NextTimedCommand].Time; ++NextTimedCommand)
	{
		const FString& Command = TimedCommands[NextTimedCommand].Command;
		UE_LOG(LogFlight, Display, TEXT("Comando em T%+.1f s: %s"), MissionTime, *Command);
		if (APlayerController* Controller = GetWorld()->GetFirstPlayerController())
		{
			Controller->ConsoleCommand(Command);
		}
	}
	if (PerfLog)
	{
		const FString Phase = ShownCamera == EFlightCameraMode::Base ? BaseCamera->SurveyPhase() : FString(PerfPhase(*Flight));
		PerfLog->Record(Flight->IsLaunched() ? Flight->GetSimulation()->GetTime() : -Flight->GetSecondsToLaunch(),
			*Phase, CameraName(ShownCamera), Flight->GetTimeWarp());
	}
	UpdateScreenshot(*Flight);
	if (TerrainSampler)
	{
		TerrainSampler->Tick(*GetWorld());
		if (TerrainSampler->IsDone() && !bQuitRequested)
		{
			bQuitRequested = true;
			FPlatformMisc::RequestExitWithStatus(false, TerrainSampler->Succeeded() ? 0 : 1, TEXT("SampleTerrain"));
		}
	}
	if (BaseCamera && BaseCamera->IsSurveyDone() && !bQuitRequested && !FScreenshotRequest::IsScreenshotRequested())
	{
		bQuitRequested = true;
		UE_LOG(LogFlight, Display, TEXT("Percurso da base concluido"));
		FPlatformMisc::RequestExitWithStatus(false, 0, TEXT("BaseSurvey"));
	}
	UpdateClip(*GetWorld()->GetSubsystem<UFlightSimulationSubsystem>());

	if (bQuitWhenFlightEnds && !bQuitRequested && Flight->GetSimulation()->IsFlightOver())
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
	// Em órbita, depois da soltura: a perseguição mostra as asas abrindo, a câmera do satélite mostra a Terra
	// enquanto ele se aponta para ela, e o mapa mostra onde ele está.
	for (const Vehicle::FFlightEvent& Event : Flight.GetSimulation()->GetEvents())
	{
		if (Event.Type == Vehicle::EFlightEventType::PayloadSeparation)
		{
			if (Time - Event.Time >= MapAfterSeparationTime)
			{
				return EFlightCameraMode::Map;
			}
			if (Time - Event.Time >= SatelliteCameraAfterSeparation)
			{
				return EFlightCameraMode::Satellite;
			}
		}
	}
	// A câmera de bordo entra no corte dos motores de um estágio que vai se separar, para mostrar a separação
	// inteira: o estágio ainda preso, as molas e o estágio se afastando.
	const int32 LastStage = static_cast<int32>(Flight.GetSimulation()->GetDefinition().Stages.size()) - 1;
	for (const Vehicle::FFlightEvent& Event : Flight.GetSimulation()->GetEvents())
	{
		if (Event.Type == Vehicle::EFlightEventType::StageCutoff && Event.StageIndex < LastStage && Time - Event.Time < OnboardCameraTime)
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

	// Enquanto a foto do chão da base não sai (só na primeira abertura nesta máquina), a câmera do jogo fica no ponto da
	// câmera da foto: o Cesium carrega só essa vista, e a foto sai em segundos, e não em um minuto e borrada.
	if (GroundPhoto && !GroundPhoto->IsDone())
	{
		FVector PhotoLocation;
		FRotator PhotoRotation;
		float PhotoFieldOfView = 5.0f;
		GroundPhoto->GetViewPose(PhotoLocation, PhotoRotation, PhotoFieldOfView);
		FlightCamera->GetCameraComponent()->SetFieldOfView(PhotoFieldOfView);
		FlightCamera->SetActorLocationAndRotation(PhotoLocation, PhotoRotation);
		if (CameraToast && GetWorld()->GetRealTimeSeconds() >= NextPhotoNotice)
		{
			const FVector2D PhotoSize = GroundPhoto->GetArea().GetSize() / 1000.0;
			CameraToast->Show(FText::FromString(TEXT("Preparando o chão da base")),
				FText::FromString(FString::Printf(TEXT("fotografando a área de %.0f × %.0f km · só na primeira vez nesta máquina"), PhotoSize.X, PhotoSize.Y)));
			NextPhotoNotice = GetWorld()->GetRealTimeSeconds() + 1.5;
		}
		bCameraToastPending = true; // ao terminar, o aviso volta a dizer a câmera
		return;
	}

	EFlightCameraMode Mode = ChooseCamera(Flight);
	FTransform Onboard;
	if (Mode == EFlightCameraMode::Onboard && !FlightVehicle->GetOnboardCameraTransform(Onboard))
	{
		Mode = EFlightCameraMode::Chase;
	}
	FTransform SatelliteView;
	if (Mode == EFlightCameraMode::Satellite && !FlightVehicle->GetSatelliteCameraTransform(SatelliteView))
	{
		Mode = EFlightCameraMode::Chase;
	}
	// A câmera do solo não enxerga através da Terra: com o foguete abaixo do horizonte dela, só veria o chão.
	if (Mode == EFlightCameraMode::Ground && !IsGroundCameraClear(Flight))
	{
		Mode = EFlightCameraMode::Chase;
	}
	if (Mode != ShownCamera)
	{
		UE_LOG(LogFlight, Display, TEXT("Camera: %s em T+%.1f s"), CameraName(Mode), Flight.GetSimulation()->GetTime());
		ShownCamera = Mode;
		UpdateConsolesVisibility();
		UpdateCursorMode();
		UpdateBaseView();
		bCameraToastPending = true;
	}
	if (bCameraToastPending)
	{
		bCameraToastPending = false;
		ShowCameraToast(Mode);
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
		const FVector Eye = GroundCameraEye(Flight);
		const double Distance = FVector::Dist(Eye, Target) / 100.0;
		Camera->SetFieldOfView(static_cast<float>(FMath::Clamp(FMath::RadiansToDegrees(2.0 * FMath::Atan(0.5 * GroundCameraFraming / Distance)), 1.5, 50.0)));
		FlightCamera->SetActorLocationAndRotation(Eye, FRotationMatrix::MakeFromX(Target - Eye).Rotator());
		break;
	}
	case EFlightCameraMode::Chase:
	{
		// Do lado +X do foguete: as metades da carenagem se abrem em ±Y, para a esquerda e a direita da imagem.
		FVector Side = FlightVehicle->GetActorForwardVector();
		FVector Axis = Direction;
		FVector Target = Location + Direction * 2500.0;
		FVector Eye = Target + Side * ChaseSide - Direction * ChaseBack;
		// Depois da soltura, a câmera passa para o satélite: um pouco atrás dele na órbita e um pouco acima, com as asas
		// abertas de ponta a ponta e a Terra embaixo do quadro, por mais que o satélite gire.
		FVector PayloadCenter, PayloadAxis;
		Orbital::FStateVector PayloadState;
		if (FlightVehicle->GetPayloadView(PayloadCenter, PayloadAxis)
			&& Flight.GetLooseBodyInertialState(FlightVehicle->GetPayloadBodyIndex(), PayloadState))
		{
			const double Time = Flight.GetSimulation()->GetTime();
			const Vehicle::FNadirFrame Frame = Vehicle::NadirPointing(PayloadState.Position, PayloadState.Velocity);
			const FVector Origin = Flight.InertialToWorld(PayloadState.Position, Time);
			const FVector Ahead = (Flight.InertialToWorld(PayloadState.Position + Frame.AlongTrack, Time) - Origin).GetSafeNormal();
			Axis = -(Flight.InertialToWorld(PayloadState.Position + Frame.Down, Time) - Origin).GetSafeNormal();
			Target = PayloadCenter;
			Eye = Target - Ahead * PayloadChaseSide + Axis * PayloadChaseAbove;
		}
		Camera->SetFieldOfView(50.0f);
		FlightCamera->SetActorLocationAndRotation(Eye, FRotationMatrix::MakeFromXZ(Target - Eye, Axis).Rotator());
		break;
	}
	case EFlightCameraMode::Map:
		UpdateMapCamera(Flight);
		break;
	case EFlightCameraMode::Free:
		UpdateFreeCamera(Flight);
		break;
	case EFlightCameraMode::Base:
	{
		FVector Eye;
		FRotator Rotation;
		BaseCamera->Update(*GetWorld(), GetWorld()->GetFirstPlayerController(), FApp::GetDeltaTime(), Eye, Rotation);
		if (BaseTerrain)
		{
			BaseTerrain->SetOutsideDim(BaseCamera->GetMapBlend());
		}
		// No modo mapa, menos véu azul do ar: de 10 km de altura, ele lavava as cores do mapa inteiro. E a exposição
		// automática, que mede a tela toda, clarearia o mapa ao ver o resto escuro: ela desce junto.
		if (Atmosphere)
		{
			Atmosphere->SetAerialPespectiveViewDistanceScale(FMath::Lerp(1.0f, BaseMapAerialScale, BaseCamera->GetMapBlend()));
		}
		Camera->PostProcessSettings.bOverride_AutoExposureBias = true;
		// O tempo fechado escurece um pouco a cena (WeatherExposureBias): sem isso, a exposição automática compensava a luz
		// mais fraca, e um dia de chuva parecia um de sol.
		Camera->PostProcessSettings.AutoExposureBias = BaseMapExposureBias * BaseCamera->GetMapBlend() + WeatherExposureBias;
		Camera->SetFieldOfView(50.0f);
		FlightCamera->SetActorLocationAndRotation(Eye, Rotation);
		break;
	}
	case EFlightCameraMode::Satellite:
		Camera->SetFieldOfView(40.0f);
		FlightCamera->SetActorLocationAndRotation(SatelliteView.GetLocation(), SatelliteView.GetRotation());
		break;
	case EFlightCameraMode::Onboard:
	default:
		Camera->SetFieldOfView(70.0f);
		FlightCamera->SetActorLocationAndRotation(Onboard.GetLocation(), Onboard.GetRotation());
		break;
	}
	if (Mode != EFlightCameraMode::Map && OrbitMap)
	{
		OrbitMap->Clear();
	}
}

void AOrbitalVenturesGameMode::UpdateMapCamera(const UFlightSimulationSubsystem& Flight)
{
	// A Terra de longe, com a câmera acima do plano da órbita, do lado de onde o corpo acompanhado está: ele fica
	// na frente do planeta, e a órbita aparece como uma elipse inclinada em volta dele.
	const Vehicle::FLaunchSimulation* Simulation = Flight.GetSimulation();
	const double Time = Simulation->GetTime();
	const int32 PayloadBody = FlightVehicle ? FlightVehicle->GetPayloadBodyIndex() : INDEX_NONE;
	Orbital::FStateVector Focus = Simulation->GetState();
	Orbital::FStateVector Payload;
	if (PayloadBody != INDEX_NONE && Flight.GetLooseBodyInertialState(PayloadBody, Payload))
	{
		Focus = Payload;
	}

	const FVector EarthCenter = Flight.InertialToWorld(Orbital::FVec3(0.0, 0.0, 0.0), Time);
	const FVector Radial = (Flight.InertialToWorld(Focus.Position, Time) - EarthCenter).GetSafeNormal();
	const Orbital::FVec3 AngularMomentum = Orbital::Normalized(Orbital::Cross(Focus.Position, Focus.Velocity));
	const FVector Normal = (Flight.InertialToWorld(AngularMomentum, Time) - EarthCenter).GetSafeNormal();
	const double Elevation = FMath::DegreesToRadians(MapCameraElevation);
	const double Distance = MapCameraDistance * MapZoom * Orbital::Constants::Earth::EquatorialRadius * 100.0;
	// A mira fica entre o centro da Terra e o corpo: ele entra no quadro, com o planeta e a órbita atrás.
	const FVector Aim = FMath::Lerp(EarthCenter, Flight.InertialToWorld(Focus.Position, Time), MapAimFraction);
	const FVector Eye = Aim + (Radial * FMath::Cos(Elevation) + Normal * FMath::Sin(Elevation)) * Distance;

	UCameraComponent* Camera = FlightCamera->GetCameraComponent();
	Camera->SetFieldOfView(50.0f);
	FlightCamera->SetActorLocationAndRotation(Eye, FRotationMatrix::MakeFromXZ(Aim - Eye, Normal).Rotator());

	if (!OrbitMap)
	{
		return;
	}
	// Linhas com espessura constante na tela: o tamanho de um pixel, em centímetros, à distância da mira.
	double ViewportHeight = 900.0;
	if (GEngine && GEngine->GameViewport)
	{
		FVector2D Size;
		GEngine->GameViewport->GetViewportSize(Size);
		ViewportHeight = FMath::Max(1.0, Size.Y);
	}
	const double CentimetersPerPixel = 2.0 * Distance * FMath::Tan(FMath::DegreesToRadians(0.5 * 50.0)) / ViewportHeight;
	OrbitMap->Draw(Flight, PayloadBody, MapLinePixels * CentimetersPerPixel, MapMarkerPixels);
}

FVector AOrbitalVenturesGameMode::GroundCameraEye(const UFlightSimulationSubsystem& Flight) const
{
	return Flight.IsLaunched() && Flight.GetSimulation()->GetTime() >= TrackingCameraTime ? TrackingCameraEye : PadCameraEye;
}

bool AOrbitalVenturesGameMode::IsGroundCameraClear(const UFlightSimulationSubsystem& Flight) const
{
	// Longe demais, o foguete some no céu, como nas câmeras de rastreio reais.
	if (FVector::Dist(GroundCameraEye(Flight), Flight.GetVehicleWorldLocation()) > GroundCameraRange)
	{
		return false;
	}
	// A Terra como uma esfera do raio polar, um pouco por dentro do relevo: se o segmento da câmera ao foguete passa
	// por dentro dela, o foguete está abaixo do horizonte.
	const FVector EarthCenter = Flight.InertialToWorld(Orbital::FVec3(0.0, 0.0, 0.0), Flight.GetSimulation()->GetTime());
	const double Radius = Orbital::Constants::Earth::EquatorialRadius * (1.0 - Orbital::Constants::Earth::Flattening) * 100.0;
	const FVector Eye = GroundCameraEye(Flight);
	const FVector Target = Flight.GetVehicleWorldLocation();
	const FVector Segment = Target - Eye;
	const double Along = FMath::Clamp(FVector::DotProduct(EarthCenter - Eye, Segment) / FMath::Max(Segment.SizeSquared(), 1.0), 0.0, 1.0);
	return FVector::Dist(Eye + Segment * Along, EarthCenter) > Radius;
}

void AOrbitalVenturesGameMode::ToggleMap()
{
	CameraMode = CameraMode == EFlightCameraMode::Map ? EFlightCameraMode::Auto : EFlightCameraMode::Map;
	UE_LOG(LogFlight, Display, TEXT("Camera escolhida: %s"), CameraName(CameraMode));
}

void AOrbitalVenturesGameMode::ZoomMapIn()
{
	if (ShownCamera == EFlightCameraMode::Base)
	{
		BaseCamera->Zoom(1);
		return;
	}
	if (ShownCamera == EFlightCameraMode::Free)
	{
		FreeZoom = FMath::Clamp(FreeZoom * FreeZoomStep, FreeMinZoom, FreeMaxZoom);
		return;
	}
	MapZoom = FMath::Clamp(MapZoom * 0.85, 0.45, 8.0);
}

void AOrbitalVenturesGameMode::ZoomMapOut()
{
	if (ShownCamera == EFlightCameraMode::Base)
	{
		BaseCamera->Zoom(-1);
		return;
	}
	if (ShownCamera == EFlightCameraMode::Free)
	{
		FreeZoom = FMath::Clamp(FreeZoom / FreeZoomStep, FreeMinZoom, FreeMaxZoom);
		return;
	}
	MapZoom = FMath::Clamp(MapZoom / 0.85, 0.45, 8.0);
}

void AOrbitalVenturesGameMode::HandleCameraCommand(const TArray<FString>& Args)
{
	if (Args.Num() == 0 || !ParseCameraName(Args[0], CameraMode))
	{
		UE_LOG(LogFlight, Display, TEXT("Uso: ov.Camera auto|solo|perseguicao|bordo|mapa|satelite|livre|base (agora: %s)"), CameraName(CameraMode));
		return;
	}
	UE_LOG(LogFlight, Display, TEXT("Camera escolhida: %s"), CameraName(CameraMode));
	bCameraToastPending = true;
}

void AOrbitalVenturesGameMode::StartCountdown()
{
	if (bPreflight)
	{
		// Na tela de pré-voo, Espaço confirma as escolhas, e a confirmação inicia a contagem.
		ConfirmPreflight();
		return;
	}
	UFlightSimulationSubsystem* Flight = GetWorld()->GetSubsystem<UFlightSimulationSubsystem>();
	if (Flight && Flight->HasFlight() && !Flight->IsLaunched() && !Flight->IsCountingDown())
	{
		HandOverToLaunchCameras();
		Flight->RequestLaunch(UFlightSimulationSubsystem::DefaultCountdown);
	}
}

void AOrbitalVenturesGameMode::IncreaseWarp()
{
	StepWarp(1);
}

void AOrbitalVenturesGameMode::DecreaseWarp()
{
	StepWarp(-1);
}

void AOrbitalVenturesGameMode::StepWarp(int32 Direction)
{
	UFlightSimulationSubsystem* Flight = GetWorld()->GetSubsystem<UFlightSimulationSubsystem>();
	if (!Flight)
	{
		return;
	}
	// O degrau atual é o maior que não passa da aceleração de agora, que pode ter vindo do ov.Warp.
	int32 Current = 0;
	for (int32 Index = 0; Index < UE_ARRAY_COUNT(WarpSteps); ++Index)
	{
		if (WarpSteps[Index] <= Flight->GetTimeWarp() + 1e-9)
		{
			Current = Index;
		}
	}
	const int32 Next = FMath::Clamp(Current + Direction, 0, static_cast<int32>(UE_ARRAY_COUNT(WarpSteps)) - 1);
	Flight->SetTimeWarp(WarpSteps[Next]);
	UE_LOG(LogFlight, Display, TEXT("Time warp: %.0fx"), WarpSteps[Next]);
}

void AOrbitalVenturesGameMode::CycleCamera()
{
	CameraMode = static_cast<EFlightCameraMode>((static_cast<uint8>(CameraMode) + 1) % UE_ARRAY_COUNT(CameraNames));
	UE_LOG(LogFlight, Display, TEXT("Camera escolhida: %s"), CameraName(CameraMode));
	bCameraToastPending = true;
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
		return Vehicle::BuildFlightReadout(*Flight->GetSimulation(), Flight->IsLaunched(), Flight->GetTimeWarp(), Flight->GetSecondsToLaunch());
	});
	GEngine->GameViewport->AddViewportWidgetContent(Consoles.ToSharedRef());
	CameraToast = SNew(SCameraToast);
	GEngine->GameViewport->AddViewportWidgetContent(CameraToast.ToSharedRef(), PreflightScreenZOrder + 1);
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

	// Antes do lançamento, só as capturas com instante negativo (T−), contadas pelo lançamento marcado.
	if (!Flight.IsLaunched())
	{
		const double Countdown = Flight.GetSecondsToLaunch();
		if (NextScreenshot < ScreenshotTimes.Num() && ScreenshotTimes[NextScreenshot] < 0.0 && FMath::IsFinite(Countdown)
			&& -Countdown >= ScreenshotTimes[NextScreenshot])
		{
			RequestFlightScreenshot(ScreenshotTimes[NextScreenshot], -Countdown);
		}
		return;
	}
	// Os consoles se remontam no quadro do lançamento: a primeira captura espera o quadro seguinte.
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

	RequestFlightScreenshot(ScreenshotTimes[NextScreenshot], Flight.GetSimulation()->GetTime());
}

void AOrbitalVenturesGameMode::RequestFlightScreenshot(double RequestedTime, double MissionTime)
{
	// T+0065 depois do lançamento, T-0008 antes dele.
	const FString Stamp = RequestedTime < 0.0
		? FString::Printf(TEXT("T-%04d"), FMath::CeilToInt32(-RequestedTime))
		: FString::Printf(TEXT("T+%04d"), FMath::FloorToInt32(RequestedTime));
	const FString Filename = FPaths::ProjectSavedDir() / TEXT("Screenshots") / FString::Printf(TEXT("%s_%s.png"), *ScreenshotName, *Stamp);
	FScreenshotRequest::RequestScreenshot(Filename, true, false);
	bScreenshotPending = true;
	UE_LOG(LogFlight, Display, TEXT("Captura pedida em T%+.1f s: %s"), MissionTime, *FPaths::ConvertRelativePathToFull(Filename));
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

Vehicle::FVehicleDef AOrbitalVenturesGameMode::MakeDefinition() const
{
	return ReferenceVehicles::MakeKestrel9(PreflightSettings.PayloadMass);
}

void AOrbitalVenturesGameMode::ShowPreflight()
{
	bPreflight = true;
	Planner = MakeShared<FPreflightPlanner>();
	// Os consoles do voo voltam com a contagem final; até lá, a tela de pré-voo ocupa o lugar deles.
	UpdateConsolesVisibility();
	if (GEngine && GEngine->GameViewport)
	{
		TWeakObjectPtr<AOrbitalVenturesGameMode> WeakThis = this;
		PreflightScreen = SNew(SPreflightScreen)
			.Site(LaunchSite)
			.Source([WeakThis]
			{
				AOrbitalVenturesGameMode* Self = WeakThis.Get();
				if (!Self || !Self->Planner)
				{
					return FPreflightView();
				}
				// A sugestão só aparece quando é a da carga e da órbita atuais; enquanto a busca roda, o painel mostra "…".
				const Vehicle::FAscentSuggestion* Suggestion = Self->Planner->IsSuggestionCurrent() ? Self->Planner->GetSuggestion() : nullptr;
				FPreflightView View{Self->PreflightSettings, Vehicle::BuildPreflightReadout(Self->MakeDefinition(), Self->LaunchSite,
					Self->PreflightSettings, Self->Planner->GetPrediction(), Suggestion)};
				// O terceiro painel: a previsão do tempo de hoje e dos próximos três dias, com a chance de lançar.
				if (Self->Clock.IsReady())
				{
					std::vector<Weather::FForecast> Days;
					for (int32 Lead = 0; Lead < 4; ++Lead)
					{
						Days.push_back(Self->Clock.Forecast(Lead));
					}
					View.Readout.Panels.push_back(Vehicle::BuildWeatherPanel(Days, Weather::FLaunchWeatherLimits()));
				}
				return View;
			})
			.OnSettingsChanged([WeakThis](const Vehicle::FPreflightSettings& Settings)
			{
				if (AOrbitalVenturesGameMode* Self = WeakThis.Get())
				{
					Self->PreflightSettings = Settings;
				}
			})
			.OnConfirm([WeakThis]
			{
				if (AOrbitalVenturesGameMode* Self = WeakThis.Get())
				{
					Self->ConfirmPreflight();
				}
			});
		GEngine->GameViewport->AddViewportWidgetContent(PreflightScreen.ToSharedRef(), PreflightScreenZOrder);
	}
	UpdateCursorMode();
	UE_LOG(LogFlight, Display, TEXT("Pre-voo aberto: Espaco ou o botao iniciam a contagem final"));
}

void AOrbitalVenturesGameMode::UpdatePreflight()
{
	if (!Planner)
	{
		return;
	}
	Planner->Update(MakeDefinition(), LaunchSite, PreflightSettings);
	if (PreflightSettings.bFollowSuggestion && Planner->IsSuggestionCurrent())
	{
		const Vehicle::FAscentSuggestion* Suggestion = Planner->GetSuggestion();
		Vehicle::FAscentProfile& Profile = PreflightSettings.Profile;
		const Vehicle::FAscentProfile& Suggested = Suggestion->Profile;
		const bool bDiffers = Profile.PitchoverAltitude != Suggested.PitchoverAltitude || Profile.PitchoverRate != Suggested.PitchoverRate
			|| Profile.Aggressiveness != Suggested.Aggressiveness;
		if (Suggestion->bReachesOrbit && bDiffers)
		{
			// Só o perfil muda; a carga e a órbita são as que o jogador escolheu. A previsão do perfil novo começa já.
			Profile.PitchoverAltitude = Suggested.PitchoverAltitude;
			Profile.PitchoverRate = Suggested.PitchoverRate;
			Profile.Aggressiveness = Suggested.Aggressiveness;
			Planner->Update(MakeDefinition(), LaunchSite, PreflightSettings);
		}
	}
}

void AOrbitalVenturesGameMode::ConfirmPreflight()
{
	UFlightSimulationSubsystem* Flight = GetWorld()->GetSubsystem<UFlightSimulationSubsystem>();
	if (!bPreflight || !Flight)
	{
		return;
	}
	// As regras de tempo do lançamento: com o tempo do dia fora dos limites, o lançamento é adiado para o dia seguinte,
	// e o pré-voo continua aberto, com a previsão nova.
	if (Clock.IsReady())
	{
		const Weather::FLaunchWeatherVerdict Verdict = Weather::EvaluateLaunchWeather(Clock.Today(), Weather::FLaunchWeatherLimits());
		if (!Verdict.bGo)
		{
			FString Reasons;
			for (const std::string& Reason : Verdict.Reasons)
			{
				Reasons += (Reasons.IsEmpty() ? TEXT("") : TEXT("; ")) + FString(UTF8_TO_TCHAR(Reason.c_str()));
			}
			// No log, sem acento, como as outras linhas (a tela mostra os motivos com acento).
			FString LogReasons = Reasons;
			for (const TCHAR* Pair : {TEXT("áa"), TEXT("ãa"), TEXT("âa"), TEXT("ée"), TEXT("êe"), TEXT("íi"), TEXT("óo"), TEXT("ôo"), TEXT("õo"), TEXT("úu"), TEXT("çc")})
			{
				LogReasons.ReplaceCharInline(Pair[0], Pair[1]);
			}
			UE_LOG(LogFlight, Display, TEXT("Lancamento adiado pelo tempo em %s: %s"), UTF8_TO_TCHAR(Clock.GetDate().ToString().c_str()), *LogReasons);
			if (CameraToast)
			{
				CameraToast->Show(FText::FromString(TEXT("Lançamento adiado pelo tempo")), FText::FromString(Reasons));
			}
			Clock.SkipToNextDay();
			return;
		}
	}
	bPreflight = false;

	const Vehicle::FAscentProfile& Profile = PreflightSettings.Profile;
	Flight->PrepareFlight(MakeDefinition(), LaunchSite, Profile);
	if (Clock.IsReady())
	{
		const Weather::FWindProfile Wind = DayWind();
		Flight->SetWind(Wind);
		// O mesmo formato do LaunchSim --wind: a comparação de eventos usa estes números.
		UE_LOG(LogFlight, Display, TEXT("Vento do voo: %.1f,%.0f,%.1f,%.0f (%s)"), Wind.SurfaceMs, Wind.SurfaceFromDeg, Wind.UpperMs,
			Wind.UpperFromDeg, UTF8_TO_TCHAR(Clock.GetDate().ToString().c_str()));
	}
	UE_LOG(LogFlight, Display, TEXT("Pre-voo confirmado: carga %.1f t, orbita %.0f km, inclinacao %.2f graus, giro a %.0f m, %.2f graus/s, agressividade %.2f"),
		PreflightSettings.PayloadMass / 1000.0, Profile.TargetAltitude / 1000.0, FMath::RadiansToDegrees(Profile.TargetInclination),
		Profile.PitchoverAltitude, FMath::RadiansToDegrees(Profile.PitchoverRate), Profile.Aggressiveness);

	if (PreflightScreen && GEngine && GEngine->GameViewport)
	{
		GEngine->GameViewport->RemoveViewportWidgetContent(PreflightScreen.ToSharedRef());
	}
	PreflightScreen.Reset();
	Planner.Reset();
	UpdateConsolesVisibility();
	UpdateCursorMode();
	HandOverToLaunchCameras();
	Flight->RequestLaunch(UFlightSimulationSubsystem::DefaultCountdown);
}

void AOrbitalVenturesGameMode::HandlePreflightCommand(const TArray<FString>& Args)
{
	if (!bPreflight)
	{
		UE_LOG(LogFlight, Warning, TEXT("ov.Preflight: o pre-voo ja foi confirmado"));
		return;
	}
	if (Args.Num() == 1 && Args[0].Equals(TEXT("confirmar"), ESearchCase::IgnoreCase))
	{
		ConfirmPreflight();
		return;
	}
	if (Args.Num() != 2)
	{
		UE_LOG(LogFlight, Warning, TEXT("Uso: ov.Preflight <carga|altitude|inclinacao|giro|taxa|tombo|sugestao> <valor> ou ov.Preflight confirmar"));
		return;
	}
	const double Value = FCString::Atod(*Args[1]);
	if (Args[0].Equals(TEXT("sugestao"), ESearchCase::IgnoreCase))
	{
		PreflightSettings.bFollowSuggestion = Value != 0.0;
		return;
	}
	for (const FPreflightFieldName& Entry : PreflightFieldNames)
	{
		if (Args[0].Equals(Entry.Name, ESearchCase::IgnoreCase))
		{
			Vehicle::SetPreflightValue(PreflightSettings, Entry.Field, Value, LaunchSite);
			UE_LOG(LogFlight, Display, TEXT("Pre-voo: %s = %s"), Entry.Name, *Args[1]);
			return;
		}
	}
	UE_LOG(LogFlight, Warning, TEXT("ov.Preflight: ajuste desconhecido: %s"), *Args[0]);
}

void AOrbitalVenturesGameMode::UpdatePreflightShots()
{
	if (PreflightShots.IsEmpty() || !Planner)
	{
		return;
	}
	if (bPreflightShotPending)
	{
		if (FScreenshotRequest::IsScreenshotRequested())
		{
			return;
		}
		bPreflightShotPending = false;
		if (PreflightShotIndex > PreflightShots.Num())
		{
			ConfirmPreflight();
			return;
		}
		// O próximo comando, e a captura dele quando as contas terminarem.
		TArray<FString> Args;
		PreflightShots[PreflightShotIndex - 1].ParseIntoArrayWS(Args);
		HandlePreflightCommand(Args);
		PreflightShotNotBefore = GetWorld()->GetRealTimeSeconds() + PreflightShotSettle;
		return;
	}
	// A primeira captura espera a cena carregar, como as do voo; todas esperam as contas e a sugestão aplicada.
	const double RealTime = GetWorld()->GetRealTimeSeconds();
	// IsIdle já inclui a sugestão aplicada: aplicá-la muda o perfil e pede outra previsão no mesmo quadro.
	if (RealTime < ScreenshotWarmup || RealTime < PreflightShotNotBefore || !Planner->IsIdle())
	{
		return;
	}
	const FString Filename = FPaths::ProjectSavedDir() / TEXT("Screenshots") / FString::Printf(TEXT("%s_Prevoo_%d.png"), *ScreenshotName, PreflightShotIndex);
	FScreenshotRequest::RequestScreenshot(Filename, true, false);
	bPreflightShotPending = true;
	++PreflightShotIndex;
	UE_LOG(LogFlight, Display, TEXT("Captura do pre-voo pedida: %s"), *FPaths::ConvertRelativePathToFull(Filename));
}

void AOrbitalVenturesGameMode::FreeDragPressed()
{
	++FreeDragButtons;
}

void AOrbitalVenturesGameMode::FreeDragReleased()
{
	FreeDragButtons = FMath::Max(0, FreeDragButtons - 1);
}

void AOrbitalVenturesGameMode::FreeLookX(float Value)
{
	if (ShownCamera == EFlightCameraMode::Base)
	{
		if (bBaseDragging)
		{
			BaseCamera->Look(Value, 0.0f);
		}
		return;
	}
	if (FreeDragButtons > 0 && ShownCamera == EFlightCameraMode::Free)
	{
		// Arrastar para a direita leva a câmera para a esquerda: o foguete gira para a direita na tela, como quem o
		// segura com a mão.
		FreeYaw = FMath::Fmod(FreeYaw - Value * FreeLookDegreesPerUnit + 360.0, 360.0);
	}
}

void AOrbitalVenturesGameMode::FreeLookY(float Value)
{
	if (ShownCamera == EFlightCameraMode::Base)
	{
		if (bBaseDragging)
		{
			BaseCamera->Look(0.0f, Value);
		}
		return;
	}
	if (FreeDragButtons > 0 && ShownCamera == EFlightCameraMode::Free)
	{
		FreePitch = FMath::Clamp(FreePitch - Value * FreeLookDegreesPerUnit, -FreeMaxPitch, FreeMaxPitch);
	}
}

int32 AOrbitalVenturesGameMode::FreeCameraTargetKind(const UFlightSimulationSubsystem& Flight) const
{
	FVector PayloadCenter, PayloadAxis;
	if (FlightVehicle && FlightVehicle->GetPayloadBodyIndex() != INDEX_NONE && FlightVehicle->GetPayloadView(PayloadCenter, PayloadAxis))
	{
		return FreeSatelliteTarget;
	}
	return Flight.GetSimulation()->GetTelemetry().StageIndex;
}

void AOrbitalVenturesGameMode::FreeCameraTarget(const UFlightSimulationSubsystem& Flight, int32 Kind, FVector& OutTarget, double& OutSize) const
{
	FVector PayloadCenter, PayloadAxis;
	if (Kind == FreeSatelliteTarget && FlightVehicle && FlightVehicle->GetPayloadView(PayloadCenter, PayloadAxis))
	{
		OutTarget = PayloadCenter;
		OutSize = SatelliteSize;
		return;
	}
	// A altura do que voa a partir desse estágio vem dos dados: os estágios de cima e a carenagem, ou a carga, no topo.
	const Vehicle::FVehicleDef& Definition = Flight.GetSimulation()->GetDefinition();
	double Height = Definition.FairingLength;
	for (size_t Index = FMath::Max(0, Kind); Index < Definition.Stages.size(); ++Index)
	{
		Height += Definition.Stages[Index].Length;
	}
	OutSize = Height * 100.0;
	OutTarget = Flight.GetVehicleWorldLocation() + Flight.GetVehicleWorldDirection() * (0.5 * OutSize);
}

void AOrbitalVenturesGameMode::UpdateFreeCamera(const UFlightSimulationSubsystem& Flight)
{
	// O giro automático e o deslize andam no tempo real, como o mouse, e não aceleram com o time warp. O limite por
	// quadro mantém os dois iguais nos vídeos, em que cada quadro demora muito mais que 1/30 s para ser gravado.
	const double FrameStep = FMath::Min(FApp::GetDeltaTime(), FreeMaxFrameStep);
	if (FreeSpin != 0.0)
	{
		FreeYaw = FMath::Fmod(FreeYaw + FreeSpin * FrameStep + 360.0, 360.0);
	}

	// Quando o alvo muda, na separação e na soltura, a câmera desliza do antigo ao novo em vez de saltar.
	const int32 Kind = FreeCameraTargetKind(Flight);
	if (FreeTargetKind == INDEX_NONE)
	{
		FreeTargetKind = Kind;
		FreeBlend = 1.0;
	}
	else if (Kind != FreeTargetKind)
	{
		FreePreviousKind = FreeTargetKind;
		FreeTargetKind = Kind;
		FreeBlend = 0.0;
	}
	FreeBlend = FMath::Min(1.0, FreeBlend + FrameStep / FreeBlendTime);

	FVector Target;
	double Size = 0.0;
	FreeCameraTarget(Flight, FreeTargetKind, Target, Size);
	Target += Flight.GetVehicleWorldDirection() * (FreeAim * Size);
	if (FreeBlend < 1.0 && FreePreviousKind != INDEX_NONE)
	{
		FVector PreviousTarget;
		double PreviousSize = 0.0;
		FreeCameraTarget(Flight, FreePreviousKind, PreviousTarget, PreviousSize);
		const double Smooth = FMath::SmoothStep(0.0, 1.0, FreeBlend);
		Target = FMath::Lerp(PreviousTarget, Target, Smooth);
		Size = FMath::Lerp(PreviousSize, Size, Smooth);
	}

	// O "para cima" é a vertical local, do centro da Terra ao alvo: a câmera gira igual na plataforma e em órbita.
	const FVector EarthCenter = Flight.InertialToWorld(Orbital::FVec3(0.0, 0.0, 0.0), Flight.GetSimulation()->GetTime());
	const FVector Up = (Target - EarthCenter).GetSafeNormal();
	// O leste local: o X do mundo (leste na plataforma) sem a parte vertical. Longe da plataforma, continua uma
	// direção horizontal estável, que só serve de referência para o ângulo.
	FVector East = FVector::XAxisVector - Up * FVector::DotProduct(FVector::XAxisVector, Up);
	East = East.IsNearlyZero() ? FVector::YAxisVector : East.GetSafeNormal();
	const FVector North = FVector::CrossProduct(East, Up); // o Y do mundo é o sul: leste × cima, na mão esquerda da Unreal

	const double Yaw = FMath::DegreesToRadians(FreeYaw);
	const double Pitch = FMath::DegreesToRadians(FreePitch);
	const FVector Offset = (East * FMath::Cos(Yaw) + North * FMath::Sin(Yaw)) * FMath::Cos(Pitch) + Up * FMath::Sin(Pitch);
	FVector Eye = Target + Offset * (Size * FreeDistanceFactor * FreeZoom);
	// Perto da plataforma, olhando de baixo, a câmera ficaria dentro da terra: ela para 2 m acima do nível do pátio.
	if (Target.Size() < FreeGroundRange)
	{
		const double Height = (Eye - EarthCenter).Size() - EarthCenter.Size();
		if (Height < FreeMinHeight)
		{
			Eye += Up * (FreeMinHeight - Height);
		}
	}

	UCameraComponent* Camera = FlightCamera->GetCameraComponent();
	Camera->SetFieldOfView(50.0f);
	FlightCamera->SetActorLocationAndRotation(Eye, FRotationMatrix::MakeFromXZ(Target - Eye, Up).Rotator());
}

const TCHAR* AOrbitalVenturesGameMode::PerfPhase(const UFlightSimulationSubsystem& Flight)
{
	if (!Flight.IsLaunched())
	{
		return TEXT("plataforma");
	}
	// Pelos eventos da simulação: a separação vai do corte do 1º estágio até 20 s depois da ignição do 2º, o trecho
	// com a câmera de bordo e as peças soltas.
	constexpr double LiftoffPhase = 20.0;
	constexpr double SeparationTail = 20.0;
	const Vehicle::FLaunchSimulation* Simulation = Flight.GetSimulation();
	const double Time = Simulation->GetTime();
	double Cutoff = -1.0;
	double Ignition = -1.0;
	bool bInOrbit = false;
	for (const Vehicle::FFlightEvent& Event : Simulation->GetEvents())
	{
		if (Event.Type == Vehicle::EFlightEventType::StageCutoff && Event.StageIndex == 0)
		{
			Cutoff = Event.Time;
		}
		else if (Event.Type == Vehicle::EFlightEventType::StageIgnition && Event.StageIndex == 1)
		{
			Ignition = Event.Time;
		}
		else if (Event.Type == Vehicle::EFlightEventType::OrbitInsertion)
		{
			bInOrbit = true;
		}
	}
	if (bInOrbit)
	{
		return TEXT("orbita");
	}
	if (Ignition >= 0.0 && Time >= Ignition + SeparationTail)
	{
		return TEXT("estagio2");
	}
	if (Cutoff >= 0.0)
	{
		return TEXT("separacao");
	}
	return Time < LiftoffPhase ? TEXT("decolagem") : TEXT("subida");
}

void AOrbitalVenturesGameMode::UpdateConsolesVisibility()
{
	if (Consoles)
	{
		const bool bHidden = bPreflight || ShownCamera == EFlightCameraMode::Base;
		Consoles->SetVisibility(bHidden ? EVisibility::Collapsed : EVisibility::HitTestInvisible);
	}
}

void AOrbitalVenturesGameMode::ShowCameraToast(EFlightCameraMode Shown)
{
	if (!CameraToast)
	{
		return;
	}
	// No automático, o título é a câmera que o diretor escolheu, e o detalhe diz que foi ele.
	const FCameraLabel& Label = CameraLabel(Shown);
	FString Detail = CameraMode == EFlightCameraMode::Auto ? TEXT("escolhida pelo diretor automático") : FString();
	if (*Label.Controls)
	{
		Detail = Detail.IsEmpty() ? FString(Label.Controls) : Detail + TEXT(" · ") + Label.Controls;
	}
	Detail = Detail.IsEmpty() ? FString(TEXT("C troca a câmera")) : Detail + TEXT(" · C troca a câmera");
	CameraToast->Show(FText::FromString(FString::Printf(TEXT("Câmera: %s"), Label.Title)), FText::FromString(Detail));
}

void AOrbitalVenturesGameMode::BaseDragPressed()
{
	bBaseDragging = true;
}

void AOrbitalVenturesGameMode::BaseDragReleased()
{
	bBaseDragging = false;
}

void AOrbitalVenturesGameMode::UpdateCursorMode()
{
	APlayerController* Controller = GetWorld()->GetFirstPlayerController();
	if (!Controller)
	{
		return;
	}
	// O cursor aparece no pré-voo, para os controles da tela, e na câmera da base, para a rolagem pelas bordas (e, mais
	// tarde, para selecionar prédios). O teclado continua indo para o jogo: Espaço, C, M, as setas, W A S D.
	if (bPreflight || ShownCamera == EFlightCameraMode::Base)
	{
		Controller->SetShowMouseCursor(true);
		FInputModeGameAndUI InputMode;
		InputMode.SetHideCursorDuringCapture(false);
		InputMode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
		Controller->SetInputMode(InputMode);
	}
	else
	{
		Controller->SetShowMouseCursor(false);
		Controller->SetInputMode(FInputModeGameOnly());
	}
}

void AOrbitalVenturesGameMode::UpdateGroundPhoto(float DeltaSeconds)
{
	if (!GroundPhoto || !GroundPhoto->Tick(*GetWorld(), DeltaSeconds))
	{
		return;
	}
	if (BaseTerrain && bCapturingSurroundings)
	{
		BaseTerrain->ApplySurroundingsPhoto(GroundPhoto->GetTexture(), GroundPhoto->GetClassTexture(), GroundPhoto->GetArea());
	}
	else if (BaseTerrain)
	{
		BaseTerrain->ApplyPhoto(GroundPhoto->GetTexture(), GroundPhoto->GetClassTexture(), GroundPhoto->GetArea());
		CesiumEarth::ClipArea(*GetWorld(), BaseTerrain->GetArea());
		BaseTerrain->SetActorHiddenInGame(false);
		SpawnVegetation(GroundPhoto->GetClassMap(), FGroundPhoto::GetClassMapSize());
	}
	GroundPhoto.Reset();
	bCapturingSurroundings = false;
	StartSurroundingsPhoto();
}

void AOrbitalVenturesGameMode::SpawnVegetation(const std::vector<uint8_t>& ClassMap, int32 MapSize)
{
	// -NoVegetation tira a vegetação, para comparar o desempenho.
	if (!BaseTerrain || BaseVegetation || ClassMap.empty() || FParse::Param(FCommandLine::Get(), TEXT("NoVegetation")))
	{
		return;
	}
	// O mapa cobre a mesma área quadrada da foto, centrada no chão (veja FGroundPhoto).
	const FBox2D Area = BaseTerrain->GetArea();
	const double Extent = FMath::Max(Area.GetSize().X, Area.GetSize().Y);
	const FVector2D Min = Area.GetCenter() - FVector2D(Extent / 2.0);
	const FBox2D MapArea(Min, Min + FVector2D(Extent));
	TArray<FBox2D> Exclusions;
	if (PadClearArea.bIsValid)
	{
		Exclusions.Add(PadClearArea);
	}
	// Os ambientes e as camadas de vegetação do sítio vêm dos dados (o gerador de biomas, Terrain/Biomes.h).
	const FString BiomesPath = FPaths::ProjectDir() / TEXT("Data/Sites/Alcantara/biomas.txt");
	Terrain::FBiomeSet Biomes;
	std::string BiomesError;
	if (!Terrain::LoadBiomeSet(TCHAR_TO_UTF8(*BiomesPath), Biomes, &BiomesError))
	{
		UE_LOG(LogFlight, Warning, TEXT("Vegetacao: %s: %s"), *BiomesPath, UTF8_TO_TCHAR(BiomesError.c_str()));
		return;
	}
	const double HabitatStart = FPlatformTime::Seconds();
	const Terrain::FHabitatMap Habitats = BaseTerrain->BuildHabitats(Biomes, ClassMap, MapSize, MapArea);
	FString Shares;
	for (size_t Index = 0; Index < Biomes.Habitats.size(); ++Index)
	{
		Shares += FString::Printf(TEXT(" %s %.1f%%"), UTF8_TO_TCHAR(Biomes.Habitats[Index].Name.c_str()),
			100.0 * Habitats.Total(static_cast<int>(Index)) / FMath::Max(double(Habitats.Size) * Habitats.Size, 1.0));
	}
	UE_LOG(LogFlight, Display, TEXT("Vegetacao: ambientes em %.2f s:%s"), FPlatformTime::Seconds() - HabitatStart, *Shares);
	// -DumpHabitats=<arquivo.ppm> grava o mapa de ambientes como imagem, para conferir e para a documentação: em cada
	// ponto, a cor do ambiente de maior peso entre os que tomam o chão (uma cor por ambiente, na ordem do biomas.txt);
	// onde não há nenhum, a cor do canal de areia (praia e fundo do mar) ou azul. Na orientação do mapa de tipos: a
	// coluna anda com o Y (sul) e a linha com o X ao contrário (o leste em cima).
	FString DumpPath;
	if (FParse::Value(FCommandLine::Get(), TEXT("DumpHabitats="), DumpPath) && Habitats.Size > 0)
	{
		static const uint8 Palette[][3] = {{120, 170, 90}, {230, 215, 160}, {40, 90, 70}, {240, 225, 170}, {20, 120, 160},
			{170, 110, 70}, {215, 190, 90}, {60, 120, 40}, {120, 160, 60}, {200, 80, 160}, {90, 90, 200}, {255, 255, 255}};
		static const uint8 Water[3] = {70, 90, 130};
		const int32 Size = Habitats.Size;
		const int32 Count = static_cast<int32>(Biomes.Habitats.size());
		TArray<uint8> Bytes;
		const FTCHARToUTF8 Header(*FString::Printf(TEXT("P6\n%d %d\n255\n"), Size, Size));
		Bytes.Append(reinterpret_cast<const uint8*>(Header.Get()), Header.Length());
		for (int32 Pixel = 0; Pixel < Size * Size; ++Pixel)
		{
			int32 Best = -1;
			int32 Sand = -1;
			for (int32 H = 0; H < Count; ++H)
			{
				const Terrain::FHabitat& Habitat = Biomes.Habitats[H];
				const uint8 Weight = Habitats.Weights[H][Pixel];
				if (Habitat.Rule == Terrain::EHabitatRule::Channel)
				{
					Sand = Habitat.Channel == 1 && Weight > 128 ? H : Sand;
				}
				else if (Weight > 25 && (Best < 0 || Weight > Habitats.Weights[Best][Pixel]))
				{
					Best = H;
				}
			}
			const int32 Chosen = Best >= 0 ? Best : Sand;
			Bytes.Append(Chosen >= 0 ? Palette[Chosen % 12] : Water, 3);
		}
		FFileHelper::SaveArrayToFile(Bytes, *DumpPath);
		UE_LOG(LogFlight, Display, TEXT("Vegetacao: mapa de ambientes em %s"), *DumpPath);
	}
	BaseVegetation = GetWorld()->SpawnActor<ABaseVegetationActor>();
	if (BaseVegetation && !BaseVegetation->Setup(BaseTerrain->GetHeightfield(), BaseTerrain->GetSeaLevel(), Biomes, Habitats, Exclusions,
		Clock.IsReady() ? Clock.GetDate().Month() : -1))
	{
		BaseVegetation->Destroy();
		BaseVegetation = nullptr;
	}
}

void AOrbitalVenturesGameMode::StartSurroundingsPhoto()
{
	// A foto do entorno vem depois da do mapa, na mesma câmera estacionada, só na primeira vez nesta máquina.
	if (!bSurroundingsPhotoPending || !BaseTerrain || GroundPhoto)
	{
		return;
	}
	bSurroundingsPhotoPending = false;
	bCapturingSurroundings = true;
	GroundPhoto = MakeShared<FGroundPhoto>(*GetWorld(), BaseTerrain->GetSurroundingsArea(), GroundPhotoResolution, SurroundingsPhotoCache);
}

void AOrbitalVenturesGameMode::UpdateBaseView()
{
	// Na vista da base, só o mapa: o Cesium some, e o horizonte fictício (a faixa em volta, o mar e a névoa) aparece.
	// Nas outras câmeras, o voo precisa da Terra inteira.
	const bool bBaseView = ShownCamera == EFlightCameraMode::Base && BaseTerrain;
	if (BaseTerrain)
	{
		BaseTerrain->SetHorizonVisible(bBaseView);
	}
	if (Atmosphere && !bBaseView)
	{
		Atmosphere->SetAerialPespectiveViewDistanceScale(1.0f);
	}
	if (FlightCamera && !bBaseView)
	{
		FlightCamera->GetCameraComponent()->PostProcessSettings.bOverride_AutoExposureBias = false;
	}
	// Pela lista de atores escondidos do jogador: a Unreal a aplica a cada quadro a todas as peças do ator, inclusive aos
	// pedaços de terreno que o Cesium cria depois. Esconder o ator em si não pegava esses pedaços novos.
	APlayerController* Controller = GetWorld()->GetFirstPlayerController();
	for (TActorIterator<ACesium3DTileset> It(GetWorld()); It && Controller; ++It)
	{
		if (bBaseView)
		{
			Controller->HiddenActors.AddUnique(*It);
		}
		else
		{
			Controller->HiddenActors.Remove(*It);
		}
	}
}

void AOrbitalVenturesGameMode::HandOverToLaunchCameras()
{
	// Uma vez só: se o jogo abriu na câmera da base e o jogador não trocou de câmera, a contagem passa o lançamento ao
	// diretor automático, como uma transmissão. A tecla C volta à base quando o jogador quiser.
	if (bBaseCameraAtStart && CameraMode == EFlightCameraMode::Base)
	{
		CameraMode = EFlightCameraMode::Auto;
		bCameraToastPending = true;
		UE_LOG(LogFlight, Display, TEXT("Camera escolhida: auto (a contagem passa o lancamento ao diretor)"));
	}
	bBaseCameraAtStart = false;
}

// --- O relógio da partida e o tempo do dia ------------------------------------------------------------------------

void AOrbitalVenturesGameMode::InitClock()
{
	// -NoWeather tira o relógio e o tempo: sem estações, sem regras de tempo e sem vento no voo.
	if (FParse::Param(FCommandLine::Get(), TEXT("NoWeather")))
	{
		return;
	}
	// -GameDate=<dia> começa noutro dia (desde 1º de janeiro de 2026); -WeatherSeed=<n> sorteia outro tempo.
	int32 StartDay = 0;
	int32 Seed = 2026;
	FParse::Value(FCommandLine::Get(), TEXT("GameDate="), StartDay);
	FParse::Value(FCommandLine::Get(), TEXT("WeatherSeed="), Seed);
	if (!Clock.Init(FPaths::ProjectDir() / TEXT("Data/Sites/Alcantara/clima.txt"), static_cast<uint32>(Seed), StartDay))
	{
		return;
	}
	int32 Speed = 1;
	if (FParse::Value(FCommandLine::Get(), TEXT("ClockSpeed="), Speed))
	{
		Clock.SetSpeed(Speed);
	}
	DateCommand = IConsoleManager::Get().RegisterConsoleCommand(TEXT("ov.Date"),
		TEXT("Vai para um dia: ov.Date <dia desde 01/01/2026> ou ov.Date <dd/mm>."),
		FConsoleCommandWithArgsDelegate::CreateUObject(this, &AOrbitalVenturesGameMode::HandleDateCommand));
	SpeedCommand = IConsoleManager::Get().RegisterConsoleCommand(TEXT("ov.TimeSpeed"),
		TEXT("A velocidade do relógio: ov.TimeSpeed <0 pausa|1|2|3> (1×, 2× e 4×)."),
		FConsoleCommandWithArgsDelegate::CreateUObject(this, &AOrbitalVenturesGameMode::HandleSpeedCommand));
	WeatherCommand = IConsoleManager::Get().RegisterConsoleCommand(TEXT("ov.Weather"),
		TEXT("Forca o tempo, para testar (vale nos dias seguintes): ov.Weather <limpo|nuvens|nublado|chuva|temporal|nevoeiro> ou ov.Weather auto (volta ao sorteado)."),
		FConsoleCommandWithArgsDelegate::CreateUObject(this, &AOrbitalVenturesGameMode::HandleWeatherCommand));
	// -Weather=<limpo|nuvens|nublado|chuva|temporal> força o tempo do primeiro dia, para as capturas.
	FString ForcedSky;
	if (FParse::Value(FCommandLine::Get(), TEXT("Weather="), ForcedSky))
	{
		HandleWeatherCommand({ForcedSky});
	}
	Rain = GetWorld()->SpawnActor<ARainActor>();
	if (Rain && !Rain->Build())
	{
		UE_LOG(LogFlight, Warning, TEXT("Chuva: falta o material M_Rain, o M_RainSplash ou uma malha"));
		Rain->Destroy();
		Rain = nullptr;
	}
	if (Rain)
	{
		// Os respingos pousam no chão como a câmera da base o mede: o pátio da plataforma e a água dos rios contam.
		Rain->SetGroundQuery([this](const FVector2D& Point) { return BaseCamera ? BaseCamera->GroundHeight(*GetWorld(), Point) : 0.0; });
	}
	// O tempo do primeiro dia já aparece pronto, sem a transição.
	const Weather::FDailyWeather& Today = Clock.Today();
	ShownCloud = Today.Cloud;
	ShownRain = static_cast<float>(Weather::RainAtGround(Today).Intensity);
	ShownRainVelocity = RainVelocity(Today);
	ShownWet = ShownRain > 0.0f ? 1.0f : 0.0f;
	ShownFog = Today.Sky == Weather::ESky::Fog ? 1.0f : 0.0f;
	UE_LOG(LogFlight, Display, TEXT("Relogio: %s, %s; um dia a cada %.0f s"), UTF8_TO_TCHAR(Clock.GetDate().ToString().c_str()),
		UTF8_TO_TCHAR(Weather::DescribeDay(Today).c_str()), FGameClock::SecondsPerDay);
}

FVector AOrbitalVenturesGameMode::RainVelocity(const Weather::FDailyWeather& Day)
{
	// As gotas caem e o vento as leva: no mundo, X aponta para o leste e Y para o sul, em cm/s.
	const Weather::FRainLook Look = Weather::RainAtGround(Day);
	if (Look.Intensity <= 0.0)
	{
		return FVector(0.0, 0.0, -900.0);
	}
	return FVector(100.0 * Look.WindEastMs, -100.0 * Look.WindNorthMs, -100.0 * Look.FallMs);
}

void AOrbitalVenturesGameMode::UpdateClock(const UFlightSimulationSubsystem& Flight, float DeltaSeconds)
{
	if (!Clock.IsReady())
	{
		return;
	}
	// O relógio só anda fora do voo: na contagem final e no voo, o tempo é o do voo. O percurso de medida também o
	// para, para as medidas não mudarem de tempo no meio.
	const bool bFlightTime = Flight.IsLaunched() || Flight.GetSecondsToLaunch() < std::numeric_limits<double>::infinity();
	const bool bSurvey = BaseCamera && BaseCamera->IsSurveying();
	if (!bFlightTime && !bSurvey)
	{
		Clock.Advance(DeltaSeconds);
	}
	if (Clock.ConsumeDayChanged())
	{
		UE_LOG(LogFlight, Display, TEXT("Dia %s"), UTF8_TO_TCHAR(Weather::DescribeDay(Clock.Today()).c_str()));
	}
	if (Clock.ConsumeMonthChanged() && BaseVegetation)
	{
		BaseVegetation->SetMonth(Clock.GetDate().Month());
	}
}

void AOrbitalVenturesGameMode::UpdateWeatherVisuals(float DeltaSeconds)
{
	if (!Clock.IsReady())
	{
		return;
	}
	const Weather::FDailyWeather& Today = Clock.Today();
	// O tempo visível anda até o do dia em alguns segundos: a troca de um dia para o outro não é um corte.
	// Uma chuva comum fica bem abaixo de um temporal: nele cai muito mais água (Weather::RainAtGround).
	const float TargetRain = static_cast<float>(Weather::RainAtGround(Today).Intensity);
	ShownCloud = FMath::FInterpTo(ShownCloud, static_cast<float>(Today.Cloud), DeltaSeconds, 0.6f);
	ShownRain = FMath::FInterpTo(ShownRain, TargetRain, DeltaSeconds, 0.6f);
	ShownFog = FMath::FInterpTo(ShownFog, Today.Sky == Weather::ESky::Fog ? 1.0f : 0.0f, DeltaSeconds, 0.6f);
	if (TargetRain > 0.0f)
	{
		ShownRainVelocity = FMath::VInterpTo(ShownRainVelocity, RainVelocity(Today), DeltaSeconds, 0.6f);
	}
	// O chão molha logo com a chuva e seca devagar depois dela.
	ShownWet = TargetRain > 0.0f ? FMath::FInterpTo(ShownWet, 1.0f, DeltaSeconds, 0.8f) : FMath::FInterpTo(ShownWet, 0.0f, DeltaSeconds, 0.08f);

	// Os relâmpagos dos temporais: um clarão curto a cada 4 a 14 s.
	LightningFlash = FMath::Max(0.0f, LightningFlash - DeltaSeconds * 8.0f);
	if (Today.bThunder)
	{
		LightningTimer -= DeltaSeconds;
		if (LightningTimer <= 0.0)
		{
			LightningFlash = 1.0f;
			LightningTimer = FMath::FRandRange(4.0, 14.0);
		}
	}
	if (SunLight)
	{
		// Num dia fechado, a luz direta do Sol quase some (as nuvens a espalham), e quem ilumina é o céu, por igual: as
		// sombras somem. Com a luz direta a 10%, a exposição automática a compensava, e as sombras continuavam nítidas.
		const float Overcast = FMath::SmoothStep(0.3f, 0.95f, ShownCloud);
		SunLight->SetIntensity(SunBaseIntensity * FMath::Lerp(1.0f, 0.03f, Overcast) * (1.0f - 0.5f * ShownRain) + 25.0f * LightningFlash);
		// Mesmo assim, a sombra continuava marcada: a luz do céu é captada do próprio céu, que escurece junto com o Sol, e
		// a proporção entre os dois não caía o bastante. Sob as nuvens, o Sol vira o céu inteiro: a sombra quase some e a
		// borda dela se espalha (o disco do Sol cresce de 0,5° para 5°). Com poucas nuvens, a sombra continua nítida.
		SunLight->SetShadowAmount(FMath::Lerp(1.0f, 0.1f, Overcast));
		SunLight->SetLightSourceAngle(FMath::Lerp(0.5357f, 5.0f, Overcast));
	}
	WeatherExposureBias = -0.3f * ShownCloud - 0.2f * ShownRain;
	if (SkyLight)
	{
		// O céu da Unreal (SkyAtmosphere) é iluminado pelo próprio Sol: com o Sol mais fraco, a luz do céu caía junto, a
		// proporção entre as duas não mudava, e a exposição automática devolvia o dia de sol. Num dia fechado, a luz do
		// céu sobe na medida em que a do Sol cai: a cena fica difusa, sem sombras, com o mesmo brilho.
		const float Overcast = FMath::SmoothStep(0.3f, 0.95f, ShownCloud);
		SkyLight->SetIntensity(FMath::Lerp(1.0f, 10.0f, Overcast) * (1.0f - 0.3f * ShownRain));
		// A luz do céu captura o azul do céu limpo; sob as nuvens, ela é cinza: a cor dela puxa para o laranja na medida
		// do céu fechado, e o azul se neutraliza.
		SkyLight->SetLightColor(FMath::Lerp(FLinearColor::White, FLinearColor(1.0f, 0.86f, 0.72f), Overcast));
	}
	if (BaseTerrain)
	{
		// As sombras das nuvens correm com o vento a uns 1,5 km, e só aparecem com Sol direto: com o céu fechado, a
		// luz vem do céu, por igual, e não há sombra. -NoCloudShadows as tira, para comparar o desempenho.
		double East = 0.0, North = 0.0;
		Weather::FWindProfile::FromWeather(Today).At(1500.0, East, North);
		CloudClock += DeltaSeconds;
		const bool bShadows = !FParse::Param(FCommandLine::Get(), TEXT("NoCloudShadows"));
		BaseTerrain->SetClouds(ShownCloud, bShadows ? 0.45f * (1.0f - FMath::SmoothStep(0.3f, 0.95f, ShownCloud)) : 0.0f,
			static_cast<float>(East), static_cast<float>(-North), static_cast<float>(FMath::Fmod(CloudClock, 86400.0)));  // o Y do mundo aponta para o sul
	}
	if (BaseTerrain)
	{
		BaseTerrain->SetWeather(static_cast<float>(Weather::SeasonalLush(Clock.GetClimate(), Clock.GetDate())), ShownWet,
			1.5f * ShownRain + 0.5f * ShownCloud);
	}
	// Na vista da base, a chuva fica sobre o ponto que a câmera olha, do tamanho do zoom; nas outras, segue a câmera
	// que a tela usa (a do controlador, como a vegetação), já movida neste quadro (veja Tick).
	const APlayerController* Controller = GetWorld()->GetFirstPlayerController();
	if (Rain && Controller && Controller->PlayerCameraManager)
	{
		const bool bBaseView = ShownCamera == EFlightCameraMode::Base && BaseCamera;
		const FVector Eye = Controller->PlayerCameraManager->GetCameraLocation();
		Rain->SetRain(ShownRain, ShownRainVelocity);
		Rain->Follow(Eye, bBaseView ? BaseCamera->GetViewTarget() : Eye, bBaseView ? BaseCamera->GetViewDistance() : 0.0, bBaseView, DeltaSeconds);
	}
	if (BaseTerrain)
	{
		BaseTerrain->SetRainFog(ShownRain, ShownFog, BaseCamera ? static_cast<float>(BaseCamera->GetViewDistance()) : 0.0f);
	}
	if (DateBar)
	{
		// A data aparece fora do voo: na vista da base e no pré-voo.
		DateBar->SetVisibility(ShownCamera == EFlightCameraMode::Base || bPreflight ? EVisibility::HitTestInvisible : EVisibility::Collapsed);
	}
}

void AOrbitalVenturesGameMode::ShowDateBar()
{
	if (!Clock.IsReady() || !GEngine || !GEngine->GameViewport)
	{
		return;
	}
	TWeakObjectPtr<AOrbitalVenturesGameMode> WeakThis = this;
	DateBar = SNew(SDateBar).Source([WeakThis]
	{
		AOrbitalVenturesGameMode* Self = WeakThis.Get();
		FDateBarView View;
		if (!Self || !Self->Clock.IsReady())
		{
			return View;
		}
		static const TCHAR* Speeds[FGameClock::SpeedCount] = {TEXT("Pausa"), TEXT("1×"), TEXT("2×"), TEXT("4×")};
		View.Date = FText::FromString(UTF8_TO_TCHAR(Self->Clock.GetDate().ToString().c_str()));
		View.Speed = FText::FromString(Speeds[Self->Clock.GetSpeed()]);
		View.bPaused = Self->Clock.GetSpeed() == 0;
		const std::string Day = Weather::DescribeDay(Self->Clock.Today());
		// Sem o "dd/mm · " do começo: a data já está ao lado.
		const std::string Separator = " · ";
		View.Weather = FText::FromString(UTF8_TO_TCHAR(Day.substr(Day.find(Separator) + Separator.size()).c_str()));
		return View;
	});
	GEngine->GameViewport->AddViewportWidgetContent(DateBar.ToSharedRef(), PreflightScreenZOrder + 2);
}

void AOrbitalVenturesGameMode::SetClockSpeed(int32 Index)
{
	if (Clock.IsReady())
	{
		Clock.SetSpeed(Index);
	}
}

void AOrbitalVenturesGameMode::ToggleClockPause()
{
	if (Clock.IsReady())
	{
		Clock.SetSpeed(Clock.GetSpeed() == 0 ? 1 : 0);
	}
}

void AOrbitalVenturesGameMode::HandleDateCommand(const TArray<FString>& Args)
{
	if (Args.Num() != 1 || !Clock.IsReady())
	{
		UE_LOG(LogFlight, Display, TEXT("Uso: ov.Date <dia> ou ov.Date <dd/mm>"));
		return;
	}
	int32 Day = 0;
	FString DayText, MonthText;
	if (Args[0].Split(TEXT("/"), &DayText, &MonthText))
	{
		// dd/mm no ano atual
		static const int32 MonthStart[12] = {0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334};
		const int32 Month = FMath::Clamp(FCString::Atoi(*MonthText), 1, 12);
		Day = 365 * (Clock.GetDate().Year() - 2026) + MonthStart[Month - 1] + FMath::Clamp(FCString::Atoi(*DayText), 1, 31) - 1;
	}
	else
	{
		Day = FCString::Atoi(*Args[0]);
	}
	Clock.SetDay(Day);
	UE_LOG(LogFlight, Display, TEXT("ov.Date: %s"), UTF8_TO_TCHAR(Weather::DescribeDay(Clock.Today()).c_str()));
}

void AOrbitalVenturesGameMode::HandleSpeedCommand(const TArray<FString>& Args)
{
	if (Args.Num() == 1)
	{
		SetClockSpeed(FCString::Atoi(*Args[0]));
	}
	UE_LOG(LogFlight, Display, TEXT("ov.TimeSpeed: %d"), Clock.IsReady() ? Clock.GetSpeed() : -1);
}

Weather::FWindProfile AOrbitalVenturesGameMode::DayWind()
{
	Weather::FWindProfile Wind = Weather::FWindProfile::FromWeather(Clock.Today());
	Wind.SurfaceMs = FMath::RoundToDouble(Wind.SurfaceMs * 10.0) / 10.0;
	Wind.UpperMs = FMath::RoundToDouble(Wind.UpperMs * 10.0) / 10.0;
	Wind.SurfaceFromDeg = FMath::RoundToDouble(Wind.SurfaceFromDeg);
	Wind.UpperFromDeg = FMath::RoundToDouble(Wind.UpperFromDeg);
	return Wind;
}

void AOrbitalVenturesGameMode::HandleWeatherCommand(const TArray<FString>& Args)
{
	// Os nomes e alguns sinônimos, em português e em inglês.
	static const TPair<const TCHAR*, Weather::ESky> Names[] = {{TEXT("limpo"), Weather::ESky::Clear},
		{TEXT("sol"), Weather::ESky::Clear}, {TEXT("clear"), Weather::ESky::Clear},
		{TEXT("nuvens"), Weather::ESky::PartlyCloudy}, {TEXT("nuvem"), Weather::ESky::PartlyCloudy},
		{TEXT("cloudy"), Weather::ESky::PartlyCloudy},
		{TEXT("nublado"), Weather::ESky::Overcast}, {TEXT("fechado"), Weather::ESky::Overcast},
		{TEXT("overcast"), Weather::ESky::Overcast},
		{TEXT("chuva"), Weather::ESky::Rain}, {TEXT("chuvoso"), Weather::ESky::Rain}, {TEXT("rain"), Weather::ESky::Rain},
		{TEXT("raining"), Weather::ESky::Rain},
		{TEXT("temporal"), Weather::ESky::Storm}, {TEXT("tempestade"), Weather::ESky::Storm}, {TEXT("storm"), Weather::ESky::Storm},
		{TEXT("nevoeiro"), Weather::ESky::Fog}, {TEXT("neblina"), Weather::ESky::Fog}, {TEXT("fog"), Weather::ESky::Fog},
		{TEXT("mist"), Weather::ESky::Fog}};
	if (!Clock.IsReady() || Args.Num() != 1)
	{
		UE_LOG(LogFlight, Display, TEXT("Uso: ov.Weather <limpo|nuvens|nublado|chuva|temporal|nevoeiro|auto>"));
		return;
	}
	if (Args[0].Equals(TEXT("auto"), ESearchCase::IgnoreCase))
	{
		Clock.ClearForcedWeather();
		UE_LOG(LogFlight, Display, TEXT("ov.Weather: o tempo sorteado do dia"));
		return;
	}
	for (const TPair<const TCHAR*, Weather::ESky>& Name : Names)
	{
		if (Args[0].Equals(Name.Key, ESearchCase::IgnoreCase))
		{
			Clock.ForceWeather(Name.Value);
			UE_LOG(LogFlight, Display, TEXT("ov.Weather: %s (ate ov.Weather auto)"), Name.Key);
			return;
		}
	}
	UE_LOG(LogFlight, Display, TEXT("ov.Weather: tempo desconhecido: %s (use limpo, nuvens, nublado, chuva, temporal ou auto)"), *Args[0]);
}
