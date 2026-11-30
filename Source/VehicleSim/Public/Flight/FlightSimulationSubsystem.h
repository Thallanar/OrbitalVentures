#pragma once

#include "CoreMinimal.h"
#include "Orbital/Frames.h"
#include "Subsystems/WorldSubsystem.h"
#include "Templates/UniquePtr.h"
#include "Vehicle/LaunchSimulation.h"

#include "FlightSimulationSubsystem.generated.h"

struct IConsoleCommand;

VEHICLESIM_API DECLARE_LOG_CATEGORY_EXTERN(LogFlight, Log, All);

DECLARE_MULTICAST_DELEGATE_OneParam(FOnFlightEvent, const Vehicle::FFlightEvent&);

/**
 * Ponte entre a simulação de voo, em C++ puro, e o mundo da Unreal.
 *
 * Avança o voo a cada quadro, já multiplicado pelo time warp, e converte o estado para o mundo: origem na
 * plataforma, em centímetros, com X para leste, Y para sul e Z para cima — a mesma convenção do Cesium for
 * Unreal. A física não muda com o time warp: a simulação só executa mais passos fixos por quadro.
 *
 * Comandos de console: ov.Launch lança o voo preparado; ov.Warp <fator> acelera o tempo.
 */
UCLASS()
class VEHICLESIM_API UFlightSimulationSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;

	/** Prepara um voo. O relógio fica parado na plataforma até Launch(). */
	void PrepareFlight(const Vehicle::FVehicleDef& Definition, const Vehicle::FLaunchSite& Site, const Vehicle::FAscentProfile& Profile);
	void Launch();

	void SetTimeWarp(double NewTimeWarp);
	double GetTimeWarp() const { return TimeWarp; }

	bool HasFlight() const { return Simulation.IsValid(); }
	bool IsLaunched() const { return bLaunched; }
	const Vehicle::FLaunchSimulation* GetSimulation() const { return Simulation.Get(); }

	/** Posição do veículo no mundo da Unreal, em centímetros. */
	FVector GetVehicleWorldLocation() const;

	/** Direção do empuxo, que é para onde aponta o nariz do foguete, no mundo da Unreal. */
	FVector GetVehicleWorldDirection() const;

	/** Disparado uma vez por evento, na ordem em que a simulação os registra. */
	FOnFlightEvent OnFlightEvent;

protected:
	virtual bool DoesSupportWorldType(const EWorldType::Type WorldType) const override;

private:
	FVector EarthFixedToWorld(const Orbital::FVec3& EarthFixed) const;
	FVector EarthFixedDirectionToWorld(const Orbital::FVec3& Direction) const;
	void HandleLaunchCommand(const TArray<FString>& Args);
	void HandleWarpCommand(const TArray<FString>& Args);
	void LogFlightSummary() const;

	TUniquePtr<Vehicle::FLaunchSimulation> Simulation;
	Orbital::FLocalFrame SiteFrame;
	double TimeWarp = 1.0;
	bool bLaunched = false;
	bool bSummaryLogged = false;
	int32 BroadcastEventCount = 0;
	IConsoleCommand* LaunchCommand = nullptr;
	IConsoleCommand* WarpCommand = nullptr;
};
