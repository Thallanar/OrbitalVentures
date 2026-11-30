#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"

#include "OrbitalVenturesGameMode.generated.h"

class ACameraActor;
class AFlightVehicleActor;
class SFlightConsoles;
class UFlightSimulationSubsystem;

/**
 * Cena do primeiro marco, montada inteira por código: Sol, atmosfera em escala planetária, céu, chão de
 * referência, o foguete de referência em Alcântara e uma câmera provisória. Os consoles de telemetria
 * aparecem por cima da imagem.
 *
 * Linha de comando: -AutoLaunch lança ao começar, -FlightWarp=<fator> acelera o tempo e -QuitWhenFlightEnds
 * fecha o jogo quando o voo termina (usado na verificação sem janela). -ScreenshotAt=<segundos de voo> salva
 * uma captura da tela, com os consoles, em Saved/Screenshots/Consoles.png; -QuitAfterScreenshot fecha o jogo
 * depois dela.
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
	void SpawnEnvironment();
	void UpdateCamera(const UFlightSimulationSubsystem& Flight);
	void ShowConsoles();
	void UpdateScreenshot(const UFlightSimulationSubsystem& Flight);

	UPROPERTY()
	TObjectPtr<AFlightVehicleActor> FlightVehicle;

	UPROPERTY()
	TObjectPtr<ACameraActor> FlightCamera;

	TSharedPtr<SFlightConsoles> Consoles;

	bool bQuitWhenFlightEnds = false;
	double ScreenshotTime = -1.0; // s de voo; negativo = sem captura
	bool bQuitAfterScreenshot = false;
	bool bScreenshotRequested = false;
	bool bScreenshotSaved = false;
	bool bQuitRequested = false;
};
