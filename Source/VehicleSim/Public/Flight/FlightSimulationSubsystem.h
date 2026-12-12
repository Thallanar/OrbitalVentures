#pragma once

#include "CoreMinimal.h"
#include "Orbital/Frames.h"
#include "Subsystems/WorldSubsystem.h"
#include "Templates/UniquePtr.h"
#include "Vehicle/LaunchSimulation.h"
#include "Vehicle/LooseBody.h"

#include "FlightSimulationSubsystem.generated.h"

struct IConsoleCommand;

VEHICLESIM_API DECLARE_LOG_CATEGORY_EXTERN(LogFlight, Log, All);

DECLARE_MULTICAST_DELEGATE_OneParam(FOnFlightEvent, const Vehicle::FFlightEvent&);

/**
 * Ponte entre a simulação de voo, em C++ puro, e o mundo da Unreal.
 *
 * Avança o voo a cada quadro, antes dos atores e já multiplicado pelo time warp, e converte o estado para o mundo: origem na
 * plataforma, em centímetros, com X para leste, Y para sul e Z para cima — a mesma convenção do Cesium for
 * Unreal. A física não muda com o time warp: a simulação só executa mais passos fixos por quadro.
 *
 * Comandos de console: ov.Launch inicia a contagem final de 15 s (ov.Launch 0 lança na hora); ov.Warp <fator>
 * acelera o tempo.
 */
UCLASS()
class VEHICLESIM_API UFlightSimulationSubsystem : public UWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;

	/** Prepara um voo. O relógio fica parado na plataforma até Launch(). */
	void PrepareFlight(const Vehicle::FVehicleDef& Definition, const Vehicle::FLaunchSite& Site, const Vehicle::FAscentProfile& Profile);
	/** O vento do dia para o voo preparado (Weather::FWindProfile). Sem chamar, o voo é sem vento, como o LaunchSim sem --wind. */
	void SetWind(const Weather::FWindProfile& Wind);
	void Launch();

	/**
	 * Inicia a contagem final: o lançamento acontece depois de CountdownSeconds de jogo, sem o time warp, como uma
	 * contagem de verdade. Zero ou menos lança na hora.
	 */
	void RequestLaunch(double CountdownSeconds);

	/** A contagem final padrão, do ov.Launch e da tecla Espaço. */
	static constexpr double DefaultCountdown = 15.0;

	bool IsCountingDown() const { return bCountingDown; }

	/** Segundos até o lançamento: durante a contagem, o que falta; depois dele, menos o tempo de voo; sem contagem, infinito. */
	double GetSecondsToLaunch() const;

	void SetTimeWarp(double NewTimeWarp);

	/**
	 * Com Seconds > 0, cada quadro avança exatamente esse tempo de voo, por mais que o quadro demore: é o que a
	 * gravação de vídeo usa para ter um quadro a cada 1/30 s de voo. Zero volta ao tempo real vezes o time warp.
	 */
	void SetFixedFrameStep(double Seconds) { FixedFrameStep = FMath::Max(0.0, Seconds); }
	/** O passo fixo de cada quadro (s de voo), ou zero quando o tempo segue o relógio real vezes a aceleração. */
	double GetFixedFrameStep() const { return FixedFrameStep; }
	double GetTimeWarp() const { return TimeWarp; }

	bool HasFlight() const { return Simulation.IsValid(); }
	bool IsLaunched() const { return bLaunched; }
	const Vehicle::FLaunchSimulation* GetSimulation() const { return Simulation.Get(); }

	/** Posição do veículo no mundo da Unreal, em centímetros. */
	FVector GetVehicleWorldLocation() const;

	/** Direção do empuxo, que é para onde aponta o nariz do foguete, no mundo da Unreal. */
	FVector GetVehicleWorldDirection() const;

	/**
	 * Solta uma peça do veículo, como um estágio ou metade da carenagem, para seguir só a gravidade.
	 * Offset é a posição da peça menos a do veículo e Push é o empurrão da separação, ambos no mundo da Unreal
	 * (cm e cm/s). Devolve o índice da peça para GetLooseBodyWorldLocation.
	 */
	int32 ReleaseLooseBody(const FVector& Offset, const FVector& Push);

	/** Posição de uma peça solta no mundo da Unreal, em centímetros. */
	FVector GetLooseBodyWorldLocation(int32 Index) const;

	/** Estado inercial de uma peça solta (m e m/s), para o mapa orbital. Falso se o índice não existe. */
	bool GetLooseBodyInertialState(int32 Index, Orbital::FStateVector& OutState) const;

	/**
	 * Uma posição inercial (m) no mundo da Unreal (cm), no instante dado: a Terra gira, e o mundo gira com ela. É o
	 * que o mapa orbital usa para desenhar uma órbita inteira com a rotação de um único instante.
	 */
	FVector InertialToWorld(const Orbital::FVec3& Inertial, double Time) const;

	/** Disparado uma vez por evento, na ordem em que a simulação os registra. */
	FOnFlightEvent OnFlightEvent;

protected:
	virtual bool DoesSupportWorldType(const EWorldType::Type WorldType) const override;

private:
	/** Avança o voo no começo do quadro, antes dos atores: o foguete, as peças soltas e as câmeras veem o mesmo instante. */
	void AdvanceFrame(UWorld* TickedWorld, ELevelTick TickType, float DeltaTime);

	FVector EarthFixedToWorld(const Orbital::FVec3& EarthFixed) const;
	FVector EarthFixedDirectionToWorld(const Orbital::FVec3& Direction) const;
	Orbital::FVec3 WorldDirectionToEarthFixed(const FVector& Direction) const;
	void HandleLaunchCommand(const TArray<FString>& Args);
	void HandleWarpCommand(const TArray<FString>& Args);
	void LogFlightSummary() const;

	TUniquePtr<Vehicle::FLaunchSimulation> Simulation;
	TArray<Vehicle::FLooseBody> LooseBodies;
	Orbital::FLocalFrame SiteFrame;
	double TimeWarp = 1.0;
	double FixedFrameStep = 0.0;
	bool bLaunched = false;
	bool bCountingDown = false;
	double LaunchCountdown = 0.0; // s de jogo que faltam, durante a contagem
	bool bSummaryLogged = false;
	int32 BroadcastEventCount = 0;
	IConsoleCommand* LaunchCommand = nullptr;
	IConsoleCommand* WarpCommand = nullptr;
	FDelegateHandle PreActorTickHandle;
};
