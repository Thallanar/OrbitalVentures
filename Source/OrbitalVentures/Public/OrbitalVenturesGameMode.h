#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "Vehicle/Guidance.h"
#include "Vehicle/PreflightReadout.h"
#include <cstdint>
#include <vector>

#include "GameClock.h"
#include "OrbitalVenturesGameMode.generated.h"

class ABaseTerrainActor;
class ABaseVegetationActor;
class ACameraActor;
class AFlightVehicleActor;
class ALaunchPadActor;
class ALaunchSmokeActor;
class AOrbitMapActor;
class FBaseCamera;
class FFlightPerfLog;
class FGroundPhoto;
class FTerrainSampler;
class FPreflightPlanner;
class SCameraToast;
class SFlightConsoles;
class SPreflightScreen;
class USkyAtmosphereComponent;
class UFlightSimulationSubsystem;
struct IConsoleCommand;

/**
 * Cena do primeiro marco, montada inteira por código: Sol, atmosfera em escala planetária, céu, a Terra do
 * Cesium (ou um chão plano, sem o token), o foguete de referência em Alcântara e uma câmera provisória. Os consoles de telemetria
 * aparecem por cima da imagem.
 *
 * Pré-voo: o jogo começa na tela de pré-voo, onde o jogador escolhe a carga, a órbita e o perfil de subida, com a
 * previsão do voo ao vivo. Espaço ou o botão da tela confirmam e iniciam a contagem final. O comando
 * ov.Preflight <carga|altitude|inclinacao|giro|taxa|tombo|sugestao> <valor> muda um ajuste, e ov.Preflight confirmar
 * confirma. -PreflightShots=<cmd>,<cmd> captura a tela como chega e depois de cada comando, como
 * Saved/Screenshots/<nome>_Prevoo_1.png, e então confirma sozinho.
 *
 * Linha de comando: -AutoLaunch pula o pré-voo e lança ao começar, com o perfil padrão, -FlightWarp=<fator> acelera o
 * tempo e -QuitWhenFlightEnds fecha o jogo quando o voo termina (usado na verificação sem janela).
 *
 * Desempenho: -PerfLog=<nome> grava cada quadro em Saved/Perf/<nome>.csv, com a fase do voo e a câmera (veja
 * Tools/Perf/measure.sh). -ConsoleAt="-10:ProfileGPU;61:stat dumpframe -ms=0.2" roda comandos do console nesses
 * instantes do voo (negativos na contagem final), como os perfis da GPU e do processador no log.
 *
 * Câmera da base (C ou ov.Camera base): a câmera de RTS, com que o jogo abre (menos com -AutoLaunch ou -FlightCamera). W, A, S e D, as setas ← e → e o cursor nas bordas da tela
 * movem, Q e E giram, a roda aproxima e afasta, e
 * arrastar com o botão do meio gira (para os lados) e inclina (para cima, mais aérea; para baixo, mais plana).
 * -BaseSurvey[=20000,5000,500,30] desce por essas alturas medindo cada uma e fecha o jogo no fim; -BaseFocus=x,y (m)
 * muda o ponto olhado, que por padrão é a plataforma.
 *
 * Relevo (M2.5, passo 4a): -SampleTerrain=Data/Sites/Alcantara/relevo.ovhf amostra o terreno do Cesium numa grade em
 * volta da plataforma (-SampleHalfSize=2500 e -SampleSpacing=5, em metros), grava o arquivo e fecha o jogo.
 *
 * Câmera livre (C, ov.Camera livre ou -FlightCamera=livre): arrastar com o botão esquerdo ou direito gira em volta
 * do foguete, e a roda do mouse aproxima e afasta. -FreeCameraSpin=<graus/s> a faz girar sozinha, para as capturas, e
 * -FreeCameraPitch=<graus> escolhe o ângulo inicial acima do horizonte (negativo olha de baixo).
 *
 * Câmeras: no automático, o diretor mostra o solo nos primeiros 20 s, a câmera de bordo por 12 s depois de cada
 * separação de estágio e a perseguição no resto. A tecla C alterna as câmeras (auto, solo, perseguição, bordo),
 * o comando ov.Camera <auto|solo|perseguicao|bordo> escolhe uma, e -FlightCamera=<nome> escolhe ao começar.
 *
 * Capturas para conferir o visual: -ScreenshotAt=0,65,172 salva uma imagem da tela, com os consoles, em cada um
 * desses segundos de voo, como Saved/Screenshots/<nome>_T+0065.png. -ScreenshotName=<nome> troca o prefixo
 * (padrão "Voo"), -ScreenshotWarmup=<s> espera a cena carregar antes da primeira (padrão 5 s; com -AutoLaunch, o
 * lançamento também espera, para os instantes saírem certos com qualquer time warp) e
 * -QuitAfterScreenshot fecha o jogo depois da última.
 *
 * Trechos em vídeo: -RecordClip=0-20,150-175 grava cada trecho de voo quadro a quadro em
 * Intermediate/Clips/<nome>_T+0150-0175/, que o Tools/record_clip.sh junta num MP4. Ao chegar no início de um
 * trecho, o voo para por -ClipHold=<s> reais (padrão 3 s) para o terreno carregar; durante o trecho, o tempo
 * avança 1/-ClipFps (padrão 30) por quadro, em velocidade normal, por mais que cada quadro demore para ser
 * desenhado e gravado. Com -QuitAfterScreenshot, o jogo fecha depois do último trecho.
 */
/** As câmeras do voo. Auto deixa o diretor escolher pelo momento do voo. */
enum class EFlightCameraMode : uint8
{
	Auto,
	Ground,  // no solo, perto da plataforma, acompanhando o foguete com zoom
	Chase,   // ao lado do foguete, acompanhando
	Onboard, // no casco do 2º estágio, olhando para trás
	Map,       // o mapa orbital: a Terra de longe, com as órbitas
	Satellite, // no telescópio do satélite, olhando para onde ele aponta
	Free,      // gira em volta do foguete (ou do satélite) com o mouse, em qualquer ângulo
	Base,      // a câmera de RTS sobre a base, de 30 m a 20 km de altura
};

UCLASS()
class ORBITALVENTURES_API AOrbitalVenturesGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	AOrbitalVenturesGameMode();

	virtual void StartPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
	virtual void Tick(float DeltaSeconds) override;

private:
	/** Um trecho de voo para gravar em vídeo, em segundos de voo. */
	struct FClip
	{
		double Start = 0.0;
		double End = 0.0;
	};

	enum class EClipState : uint8
	{
		Waiting,   // o voo ainda não chegou ao início do próximo trecho
		Holding,   // voo parado no início do trecho, esperando o terreno carregar
		Recording, // um quadro gravado por quadro desenhado
	};

	void UpdateClip(UFlightSimulationSubsystem& Flight);
	void QuitIfCapturesDone();
	void SpawnEnvironment(const Vehicle::FLaunchSite& Site);
	void UpdateCamera(const UFlightSimulationSubsystem& Flight);
	EFlightCameraMode ChooseCamera(const UFlightSimulationSubsystem& Flight) const;
	void HandleCameraCommand(const TArray<FString>& Args);
	void CycleCamera();
	/** Espaço: inicia a contagem final. Setas para cima e para baixo: mudam a aceleração do tempo. */
	void StartCountdown();
	/** M: abre e fecha o mapa orbital. Roda do mouse: aproxima e afasta a câmera do mapa. */
	void ToggleMap();
	void ZoomMapIn();
	void ZoomMapOut();
	/** Câmera livre: o mouse gira enquanto um botão está pressionado. */
	void FreeDragPressed();
	void FreeDragReleased();
	/** Câmera da base: o botão do meio (a roda pressionada) gira e inclina enquanto está pressionado. */
	void BaseDragPressed();
	void BaseDragReleased();
	void FreeLookX(float Value);
	void FreeLookY(float Value);
	/**
	 * O que a câmera livre acompanha: o foguete a partir do estágio dado (0 é o foguete inteiro) ou, com
	 * FreeSatelliteTarget, o satélite solto. Devolve o centro e o tamanho do alvo, em centímetros.
	 */
	int32 FreeCameraTargetKind(const UFlightSimulationSubsystem& Flight) const;
	void FreeCameraTarget(const UFlightSimulationSubsystem& Flight, int32 Kind, FVector& OutTarget, double& OutSize) const;
	void UpdateFreeCamera(const UFlightSimulationSubsystem& Flight);
	void UpdateMapCamera(const UFlightSimulationSubsystem& Flight);
	FVector GroundCameraEye(const UFlightSimulationSubsystem& Flight) const;
	/** Falso quando a Terra fica entre a câmera do solo e o foguete, ou quando ele está longe demais para se ver. */
	bool IsGroundCameraClear(const UFlightSimulationSubsystem& Flight) const;
	void IncreaseWarp();
	void DecreaseWarp();
	void StepWarp(int32 Direction);
	void ShowConsoles();
	void UpdateScreenshot(const UFlightSimulationSubsystem& Flight);
	/** A fase do voo para o registro de desempenho: plataforma, decolagem, subida, separação, 2º estágio ou órbita. */
	static const TCHAR* PerfPhase(const UFlightSimulationSubsystem& Flight);

	/** O veículo com a carga escolhida no pré-voo. */
	Vehicle::FVehicleDef MakeDefinition() const;
	void ShowPreflight();
	/** Recolhe as contas prontas, pede as novas e faz o perfil seguir a sugestão quando o jogador quer. */
	void UpdatePreflight();
	/** Prepara o voo com as escolhas do pré-voo, fecha a tela e inicia a contagem final. */
	void ConfirmPreflight();
	void HandlePreflightCommand(const TArray<FString>& Args);
	/** As capturas do -PreflightShots: uma com a tela como chega e uma depois de cada comando, com as contas prontas. */
	void UpdatePreflightShots();
	void RequestFlightScreenshot(double RequestedTime, double MissionTime);

	UPROPERTY()
	TObjectPtr<AFlightVehicleActor> FlightVehicle;

	UPROPERTY()
	TObjectPtr<ACameraActor> FlightCamera;

	UPROPERTY()
	TObjectPtr<ALaunchPadActor> LaunchPad;

	UPROPERTY()
	TObjectPtr<ALaunchSmokeActor> LaunchSmoke;

	UPROPERTY()
	TObjectPtr<AOrbitMapActor> OrbitMap;

	UPROPERTY()
	TObjectPtr<ABaseTerrainActor> BaseTerrain;

	/** A vegetação do chão da base (passo 4d); nula sem o chão próprio, sem a foto ou com -NoVegetation. */
	UPROPERTY()
	TObjectPtr<ABaseVegetationActor> BaseVegetation;

	/** O pátio da plataforma, em metros: o chão ali é plano e fica sem planta. */
	FBox2D PadClearArea = FBox2D(ForceInit);

	UPROPERTY()
	TObjectPtr<USkyAtmosphereComponent> Atmosphere;

	double MapZoom = 1.0; // multiplica a distância da câmera do mapa; a roda do mouse muda

	double FreeYaw = 225.0;  // graus, a partir do leste local, para o norte: começa a sudoeste, como a câmera do solo
	double FreePitch = 10.0; // graus acima do horizonte local
	double FreeZoom = 1.0;   // multiplica a distância da câmera livre; a roda do mouse muda
	double FreeSpin = 0.0;   // graus por segundo real de giro automático (-FreeCameraSpin)
	double FreeAim = 0.0;    // fração da altura do foguete que o alvo desce ou sobe pelo eixo (-FreeCameraAim)
	int32 FreeDragButtons = 0; // botões esquerdo e direito pressionados (câmera livre)
	bool bBaseDragging = false; // botão do meio pressionado (câmera da base)
	int32 FreeTargetKind = INDEX_NONE;   // o alvo de agora (veja FreeCameraTargetKind)
	int32 FreePreviousKind = INDEX_NONE; // o alvo de antes da última troca, de onde a câmera desliza
	double FreeBlend = 1.0;              // 0..1 do deslize entre os dois alvos

	TSharedPtr<SFlightConsoles> Consoles;
	/** O aviso da câmera, no alto da tela, a cada troca. */
	TSharedPtr<SCameraToast> CameraToast;

	// O relógio da partida e o tempo do dia (GameClock.h; as contas em Weather/Weather.h, testadas fora do motor). O
	// tempo visível (as sombras das nuvens no chão, a chuva, a luz, o chão molhado) anda suave até o do dia.
	FGameClock Clock;
	TSharedPtr<class SDateBar> DateBar;
	IConsoleObject* DateCommand = nullptr;
	IConsoleObject* SpeedCommand = nullptr;
	IConsoleObject* WeatherCommand = nullptr;
	UPROPERTY()
	TObjectPtr<class UDirectionalLightComponent> SunLight;
	UPROPERTY()
	TObjectPtr<class USkyLightComponent> SkyLight;
	UPROPERTY()
	TObjectPtr<class ARainActor> Rain;
	float ShownCloud = 0.0f;
	float ShownRain = 0.0f;
	float ShownFog = 0.0f;  // 0 a 1: o nevoeiro do dia na tela
	FVector ShownRainVelocity = FVector(0.0, 0.0, -900.0);  // cm/s, das gotas (a queda e o vento)
	float ShownWet = 0.0f;
	double CloudClock = 0.0;
	double LightningTimer = 0.0;
	float LightningFlash = 0.0f;
	float WeatherExposureBias = 0.0f;  // EV a menos na câmera da base com o tempo fechado
	void InitClock();
	void UpdateClock(const class UFlightSimulationSubsystem& Flight, float DeltaSeconds);
	void UpdateWeatherVisuals(float DeltaSeconds);
	/** A velocidade das gotas de chuva de um dia (cm/s, no mundo): a queda e o vento. */
	static FVector RainVelocity(const Weather::FDailyWeather& Day);
	void ShowDateBar();
	void SetClockSpeed(int32 Index);
	void ToggleClockPause();
	void ClockSpeed1() { SetClockSpeed(1); }
	void ClockSpeed2() { SetClockSpeed(2); }
	void ClockSpeed3() { SetClockSpeed(3); }
	void HandleDateCommand(const TArray<FString>& Args);
	void HandleSpeedCommand(const TArray<FString>& Args);
	void HandleWeatherCommand(const TArray<FString>& Args);
	/** O vento do dia para o voo, arredondado como o log o escreve (0,1 m/s e 1°): o LaunchSim --wind reproduz o voo. */
	Weather::FWindProfile DayWind();
	bool bCameraToastPending = false; // o jogador escolheu uma câmera: avisa mesmo que a imagem não mude
	void ShowCameraToast(EFlightCameraMode Shown);
	TSharedPtr<FFlightPerfLog> PerfLog;
	TSharedPtr<FBaseCamera> BaseCamera;
	TSharedPtr<FTerrainSampler> TerrainSampler;
	/** A foto de satélite do chão da base, enquanto não sai; depois, o terreno aparece e o Cesium é recortado. */
	TSharedPtr<FGroundPhoto> GroundPhoto;
	double NextPhotoNotice = 0.0;
	/** A foto do entorno (a área maior em volta do mapa), tirada depois da do mapa quando não está no cache. */
	void StartSurroundingsPhoto();
	FString SurroundingsPhotoCache;
	bool bSurroundingsPhotoPending = false;
	bool bCapturingSurroundings = false; // tempo real em que o aviso "Preparando o chão da base" é renovado
	void UpdateGroundPhoto(float DeltaSeconds);

	/** Espalha a vegetação pelo chão da base, guiada pelo mapa de tipos de chão da foto (bytes RGBA, veja FGroundPhoto). */
	void SpawnVegetation(const std::vector<uint8_t>& ClassMap, int32 MapSize);
	/** Os consoles do voo somem no pré-voo e na câmera da base. */
	void UpdateConsolesVisibility();
	/** O cursor do mouse aparece no pré-voo e na câmera da base; no resto, ele some e o mouse vai para o jogo. */
	void UpdateCursorMode();
	/** A vista da base mostra só o mapa e o horizonte fictício; as outras, a Terra do Cesium. */
	void UpdateBaseView();
	/** Na primeira contagem, se o jogo abriu na câmera da base, o diretor automático assume o lançamento. */
	void HandOverToLaunchCameras();
	bool bBaseCameraAtStart = false;

	/** Um comando do -ConsoleAt: roda quando o voo chega no instante. */
	struct FTimedCommand
	{
		double Time = 0.0;
		FString Command;
	};
	TArray<FTimedCommand> TimedCommands; // em ordem
	int32 NextTimedCommand = 0;

	Vehicle::FLaunchSite LaunchSite;
	bool bPreflight = false;
	Vehicle::FPreflightSettings PreflightSettings;
	TSharedPtr<FPreflightPlanner> Planner;
	TSharedPtr<SPreflightScreen> PreflightScreen;
	IConsoleCommand* PreflightCommand = nullptr;
	TArray<FString> PreflightShots; // comandos do -PreflightShots, em ordem
	int32 PreflightShotIndex = 0;     // a próxima captura: 0 é a tela como chega, N é depois do comando N
	bool bPreflightShotPending = false;
	double PreflightShotNotBefore = 0.0; // tempo real: a tela precisa de alguns quadros para mostrar a mudança

	EFlightCameraMode CameraMode = EFlightCameraMode::Auto;
	EFlightCameraMode ShownCamera = EFlightCameraMode::Ground;
	IConsoleCommand* CameraCommand = nullptr;

	bool bQuitWhenFlightEnds = false;
	TArray<double> ScreenshotTimes; // s de voo, em ordem
	FString ScreenshotName = TEXT("Voo");
	double ScreenshotWarmup = 5.0; // s reais antes da primeira captura, para a cena e o terreno carregarem
	int32 NextScreenshot = 0;
	bool bScreenshotPending = false;
	bool bQuitAfterScreenshot = false;
	bool bLaunchAfterWarmup = false; // -AutoLaunch com capturas: lança quando a espera acaba
	bool bLaunchSeen = false;        // já passou um quadro depois do lançamento
	bool bQuitRequested = false;

	TArray<FClip> Clips;
	int32 NextClip = 0;
	EClipState ClipState = EClipState::Waiting;
	double ClipFps = 30.0;
	double ClipHold = 3.0;      // s reais parados no início de cada trecho
	double ClipHoldUntil = 0.0; // tempo real
	double WarpBeforeClip = 1.0;
	int32 ClipFrame = 0;
	FString ClipFolder;
};
