#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "Vehicle/Guidance.h"

#include "OrbitalVenturesGameMode.generated.h"

class ACameraActor;
class AFlightVehicleActor;
class SFlightConsoles;
class UFlightSimulationSubsystem;

/**
 * Cena do primeiro marco, montada inteira por código: Sol, atmosfera em escala planetária, céu, a Terra do
 * Cesium (ou um chão plano, sem o token), o foguete de referência em Alcântara e uma câmera provisória. Os consoles de telemetria
 * aparecem por cima da imagem.
 *
 * Linha de comando: -AutoLaunch lança ao começar, -FlightWarp=<fator> acelera o tempo e -QuitWhenFlightEnds
 * fecha o jogo quando o voo termina (usado na verificação sem janela).
 *
 * Capturas para conferir o visual: -ScreenshotAt=0,65,172 salva uma imagem da tela, com os consoles, em cada um
 * desses segundos de voo, como Saved/Screenshots/<nome>_T+0065.png. -ScreenshotName=<nome> troca o prefixo
 * (padrão "Voo"), -ScreenshotWarmup=<s> espera a cena carregar antes da primeira (padrão 5 s; com -AutoLaunch, o
 * lançamento também espera, para os instantes saírem certos com qualquer time warp) e
 * -QuitAfterScreenshot fecha o jogo depois da última.
 */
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
	void SpawnEnvironment(const Vehicle::FLaunchSite& Site);
	void UpdateCamera(const UFlightSimulationSubsystem& Flight);
	void ShowConsoles();
	void UpdateScreenshot(const UFlightSimulationSubsystem& Flight);

	UPROPERTY()
	TObjectPtr<AFlightVehicleActor> FlightVehicle;

	UPROPERTY()
	TObjectPtr<ACameraActor> FlightCamera;

	TSharedPtr<SFlightConsoles> Consoles;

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
};
