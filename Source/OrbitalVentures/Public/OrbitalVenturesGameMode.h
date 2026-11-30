#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"

#include "OrbitalVenturesGameMode.generated.h"

class ACameraActor;
class AFlightVehicleActor;
class UFlightSimulationSubsystem;

/**
 * Cena do primeiro marco, montada inteira por código: Sol, atmosfera em escala planetária, céu, chão de
 * referência, o foguete de referência em Alcântara e uma câmera provisória. A telemetria aparece na tela.
 *
 * Linha de comando: -AutoLaunch lança ao começar, -FlightWarp=<fator> acelera o tempo e -QuitWhenFlightEnds
 * fecha o jogo quando o voo termina (usado na verificação sem janela).
 */
UCLASS()
class ORBITALVENTURES_API AOrbitalVenturesGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	AOrbitalVenturesGameMode();

	virtual void StartPlay() override;
	virtual void Tick(float DeltaSeconds) override;

private:
	void SpawnEnvironment();
	void UpdateCamera(const UFlightSimulationSubsystem& Flight);
	void ShowTelemetry(const UFlightSimulationSubsystem& Flight) const;

	UPROPERTY()
	TObjectPtr<AFlightVehicleActor> FlightVehicle;

	UPROPERTY()
	TObjectPtr<ACameraActor> FlightCamera;

	bool bQuitWhenFlightEnds = false;
	bool bQuitRequested = false;
};
