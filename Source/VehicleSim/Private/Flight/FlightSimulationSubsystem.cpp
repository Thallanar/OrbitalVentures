#include "Flight/FlightSimulationSubsystem.h"

#include "Engine/World.h"
#include "HAL/IConsoleManager.h"

DEFINE_LOG_CATEGORY(LogFlight);

namespace
{
	constexpr double FlightMetersToCentimeters = 100.0;
	constexpr double FlightMaxTimeWarp = 1000.0;
}

void UFlightSimulationSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);

	IConsoleManager& Console = IConsoleManager::Get();
	LaunchCommand = Console.RegisterConsoleCommand(TEXT("ov.Launch"), TEXT("Lanca o voo preparado."),
		FConsoleCommandWithArgsDelegate::CreateUObject(this, &UFlightSimulationSubsystem::HandleLaunchCommand), ECVF_Default);
	WarpCommand = Console.RegisterConsoleCommand(TEXT("ov.Warp"), TEXT("Acelera o tempo do voo. Uso: ov.Warp 10"),
		FConsoleCommandWithArgsDelegate::CreateUObject(this, &UFlightSimulationSubsystem::HandleWarpCommand), ECVF_Default);
}

void UFlightSimulationSubsystem::Deinitialize()
{
	IConsoleManager& Console = IConsoleManager::Get();
	if (LaunchCommand)
	{
		Console.UnregisterConsoleObject(LaunchCommand);
		LaunchCommand = nullptr;
	}
	if (WarpCommand)
	{
		Console.UnregisterConsoleObject(WarpCommand);
		WarpCommand = nullptr;
	}
	Simulation.Reset();

	Super::Deinitialize();
}

TStatId UFlightSimulationSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UFlightSimulationSubsystem, STATGROUP_Tickables);
}

bool UFlightSimulationSubsystem::DoesSupportWorldType(const EWorldType::Type WorldType) const
{
	return WorldType == EWorldType::Game || WorldType == EWorldType::PIE;
}

void UFlightSimulationSubsystem::PrepareFlight(
	const Vehicle::FVehicleDef& Definition, const Vehicle::FLaunchSite& Site, const Vehicle::FAscentProfile& Profile)
{
	Simulation = MakeUnique<Vehicle::FLaunchSimulation>(Definition, Site, Profile);
	SiteFrame = Orbital::MakeLocalFrame({Site.Latitude, Site.Longitude, Site.Height});
	bLaunched = false;
	bSummaryLogged = false;
	BroadcastEventCount = 0;

	UE_LOG(LogFlight, Display, TEXT("Voo preparado: %s em %s"), UTF8_TO_TCHAR(Definition.Name.c_str()), UTF8_TO_TCHAR(Site.Name.c_str()));
}

void UFlightSimulationSubsystem::Launch()
{
	if (!Simulation || bLaunched)
	{
		return;
	}
	bLaunched = true;
	UE_LOG(LogFlight, Display, TEXT("Lancamento autorizado (time warp %.0fx)"), TimeWarp);
}

void UFlightSimulationSubsystem::SetTimeWarp(double NewTimeWarp)
{
	TimeWarp = FMath::Clamp(NewTimeWarp, 0.0, FlightMaxTimeWarp);
}

void UFlightSimulationSubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);

	if (!Simulation || !bLaunched)
	{
		return;
	}

	Simulation->Advance(static_cast<double>(DeltaTime) * TimeWarp);

	const std::vector<Vehicle::FFlightEvent>& Events = Simulation->GetEvents();
	for (; BroadcastEventCount < static_cast<int32>(Events.size()); ++BroadcastEventCount)
	{
		OnFlightEvent.Broadcast(Events[BroadcastEventCount]);
	}

	if (!bSummaryLogged && Simulation->GetOutcome() != Vehicle::EFlightOutcome::InFlight)
	{
		LogFlightSummary();
		bSummaryLogged = true;
	}
}

FVector UFlightSimulationSubsystem::GetVehicleWorldLocation() const
{
	if (!Simulation)
	{
		return FVector::ZeroVector;
	}
	return EarthFixedToWorld(Orbital::InertialToEarthFixed(Simulation->GetState().Position, Simulation->GetTime()));
}

FVector UFlightSimulationSubsystem::GetVehicleWorldDirection() const
{
	if (!Simulation)
	{
		return FVector::UpVector;
	}
	const Orbital::FVec3 Direction = Orbital::InertialToEarthFixed(Simulation->GetTelemetry().ThrustDirection, Simulation->GetTime());
	return EarthFixedDirectionToWorld(Direction).GetSafeNormal();
}

FVector UFlightSimulationSubsystem::EarthFixedToWorld(const Orbital::FVec3& EarthFixed) const
{
	const Orbital::FVec3 Local = Orbital::EarthFixedToLocal(SiteFrame, EarthFixed);
	// Leste, norte, cima em metros para leste, sul, cima em centímetros: a Unreal usa um sistema de mão esquerda.
	return FVector(Local.X, -Local.Y, Local.Z) * FlightMetersToCentimeters;
}

FVector UFlightSimulationSubsystem::EarthFixedDirectionToWorld(const Orbital::FVec3& Direction) const
{
	const Orbital::FVec3 Local = Orbital::EarthFixedDirectionToLocal(SiteFrame, Direction);
	return FVector(Local.X, -Local.Y, Local.Z);
}

void UFlightSimulationSubsystem::HandleLaunchCommand(const TArray<FString>& Args)
{
	Launch();
}

void UFlightSimulationSubsystem::HandleWarpCommand(const TArray<FString>& Args)
{
	if (Args.Num() == 0)
	{
		UE_LOG(LogFlight, Display, TEXT("Time warp atual: %.0fx"), TimeWarp);
		return;
	}
	SetTimeWarp(FCString::Atod(*Args[0]));
	UE_LOG(LogFlight, Display, TEXT("Time warp: %.0fx"), TimeWarp);
}

void UFlightSimulationSubsystem::LogFlightSummary() const
{
	// Mesmo formato do LaunchSim --event-log, para comparar os dois voos linha a linha.
	for (const Vehicle::FFlightEvent& Event : Simulation->GetEvents())
	{
		UE_LOG(LogFlight, Display, TEXT("EVENT %s stage=%d t=%.2f value=%.1f"),
			UTF8_TO_TCHAR(Vehicle::FlightEventName(Event.Type)), Event.StageIndex, Event.Time, Event.Value);
	}
	const Vehicle::FTelemetry Final = Simulation->GetTelemetry();
	UE_LOG(LogFlight, Display, TEXT("RESULT %s apo=%.1f peri=%.1f dv=%.0f t=%.2f"),
		UTF8_TO_TCHAR(Vehicle::FlightOutcomeName(Simulation->GetOutcome())),
		Final.ApoapsisAltitude / 1000.0, Final.PeriapsisAltitude / 1000.0, Final.DeltaVRemaining, Final.Time);
}
