#include "Flight/FlightSimulationSubsystem.h"

#include <limits>

#include "Engine/World.h"
#include "HAL/IConsoleManager.h"
#include "Orbital/Constants.h"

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
	LaunchCommand = Console.RegisterConsoleCommand(TEXT("ov.Launch"), TEXT("Inicia a contagem final de 15 s. Uso: ov.Launch [segundos], ov.Launch 0 lanca na hora."),
		FConsoleCommandWithArgsDelegate::CreateUObject(this, &UFlightSimulationSubsystem::HandleLaunchCommand), ECVF_Default);
	WarpCommand = Console.RegisterConsoleCommand(TEXT("ov.Warp"), TEXT("Acelera o tempo do voo. Uso: ov.Warp 10"),
		FConsoleCommandWithArgsDelegate::CreateUObject(this, &UFlightSimulationSubsystem::HandleWarpCommand), ECVF_Default);
	PreActorTickHandle = FWorldDelegates::OnWorldPreActorTick.AddUObject(this, &UFlightSimulationSubsystem::AdvanceFrame);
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
	FWorldDelegates::OnWorldPreActorTick.Remove(PreActorTickHandle);
	Simulation.Reset();

	Super::Deinitialize();
}

bool UFlightSimulationSubsystem::DoesSupportWorldType(const EWorldType::Type WorldType) const
{
	return WorldType == EWorldType::Game || WorldType == EWorldType::PIE;
}

void UFlightSimulationSubsystem::PrepareFlight(
	const Vehicle::FVehicleDef& Definition, const Vehicle::FLaunchSite& Site, const Vehicle::FAscentProfile& Profile)
{
	Simulation = MakeUnique<Vehicle::FLaunchSimulation>(Definition, Site, Profile);
	LooseBodies.Reset();
	SiteFrame = Orbital::MakeLocalFrame({Site.Latitude, Site.Longitude, Site.Height});
	bLaunched = false;
	bCountingDown = false;
	LaunchCountdown = 0.0;
	bSummaryLogged = false;
	BroadcastEventCount = 0;

	UE_LOG(LogFlight, Display, TEXT("Voo preparado: %s em %s"), UTF8_TO_TCHAR(Definition.Name.c_str()), UTF8_TO_TCHAR(Site.Name.c_str()));
}

void UFlightSimulationSubsystem::SetWind(const Weather::FWindProfile& Wind)
{
	if (Simulation && !bLaunched)
	{
		Simulation->SetWind(Wind);
	}
}

void UFlightSimulationSubsystem::Launch()
{
	if (!Simulation || bLaunched)
	{
		return;
	}
	bLaunched = true;
	bCountingDown = false;
	UE_LOG(LogFlight, Display, TEXT("Lancamento autorizado (time warp %.0fx)"), TimeWarp);
}

void UFlightSimulationSubsystem::RequestLaunch(double CountdownSeconds)
{
	if (!Simulation || bLaunched)
	{
		return;
	}
	if (CountdownSeconds <= 0.0)
	{
		Launch();
		return;
	}
	bCountingDown = true;
	LaunchCountdown = CountdownSeconds;
	UE_LOG(LogFlight, Display, TEXT("Contagem final: T-%.0f s"), CountdownSeconds);
}

double UFlightSimulationSubsystem::GetSecondsToLaunch() const
{
	if (bLaunched && Simulation)
	{
		return -Simulation->GetTime();
	}
	return bCountingDown ? LaunchCountdown : std::numeric_limits<double>::infinity();
}

void UFlightSimulationSubsystem::SetTimeWarp(double NewTimeWarp)
{
	TimeWarp = FMath::Clamp(NewTimeWarp, 0.0, FlightMaxTimeWarp);
}

void UFlightSimulationSubsystem::AdvanceFrame(UWorld* TickedWorld, ELevelTick TickType, float DeltaTime)
{
	if (TickedWorld != GetWorld() || TickType == LEVELTICK_ViewportsOnly || TickedWorld->IsPaused() || !Simulation)
	{
		return;
	}
	if (bCountingDown)
	{
		// A contagem anda no tempo do jogo, sem o time warp. O voo começa no quadro seguinte ao zero, como no
		// lançamento direto.
		LaunchCountdown -= DeltaTime;
		if (LaunchCountdown <= 0.0)
		{
			LaunchCountdown = 0.0;
			Launch();
		}
		return;
	}
	if (!bLaunched)
	{
		return;
	}

	Simulation->Advance(FixedFrameStep > 0.0 ? FixedFrameStep : static_cast<double>(DeltaTime) * TimeWarp);
	for (Vehicle::FLooseBody& Body : LooseBodies)
	{
		Body.AdvanceTo(Simulation->GetTime());
	}

	const std::vector<Vehicle::FFlightEvent>& Events = Simulation->GetEvents();
	for (; BroadcastEventCount < static_cast<int32>(Events.size()); ++BroadcastEventCount)
	{
		OnFlightEvent.Broadcast(Events[BroadcastEventCount]);
	}

	if (!bSummaryLogged && Simulation->IsFlightOver())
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

int32 UFlightSimulationSubsystem::ReleaseLooseBody(const FVector& Offset, const FVector& Push)
{
	if (!Simulation)
	{
		return INDEX_NONE;
	}
	const double Time = Simulation->GetTime();
	const Orbital::FVec3 OffsetInertial = Orbital::EarthFixedToInertial(WorldDirectionToEarthFixed(Offset / FlightMetersToCentimeters), Time);
	const Orbital::FVec3 PushInertial = Orbital::EarthFixedToInertial(WorldDirectionToEarthFixed(Push / FlightMetersToCentimeters), Time);
	// A peça gira com o veículo em volta do eixo da Terra: a velocidade inercial ganha ω × deslocamento.
	const Orbital::FVec3 EarthSpin{0.0, 0.0, Orbital::Constants::Earth::RotationRate};
	const Orbital::FStateVector& Vehicle = Simulation->GetState();
	const Orbital::FStateVector Body{
		Vehicle.Position + OffsetInertial,
		Vehicle.Velocity + PushInertial + Orbital::Cross(EarthSpin, OffsetInertial)};
	return LooseBodies.Emplace(Body, Time);
}

FVector UFlightSimulationSubsystem::GetLooseBodyWorldLocation(int32 Index) const
{
	if (!Simulation || !LooseBodies.IsValidIndex(Index))
	{
		return FVector::ZeroVector;
	}
	const Vehicle::FLooseBody& Body = LooseBodies[Index];
	return EarthFixedToWorld(Orbital::InertialToEarthFixed(Body.GetState().Position, Body.GetTime()));
}

bool UFlightSimulationSubsystem::GetLooseBodyInertialState(int32 Index, Orbital::FStateVector& OutState) const
{
	if (!LooseBodies.IsValidIndex(Index))
	{
		return false;
	}
	OutState = LooseBodies[Index].GetState();
	return true;
}

FVector UFlightSimulationSubsystem::InertialToWorld(const Orbital::FVec3& Inertial, double Time) const
{
	return EarthFixedToWorld(Orbital::InertialToEarthFixed(Inertial, Time));
}

FVector UFlightSimulationSubsystem::EarthFixedToWorld(const Orbital::FVec3& EarthFixed) const
{
	const Orbital::FVec3 Local = Orbital::EarthFixedToLocal(SiteFrame, EarthFixed);
	// Leste, norte, cima em metros para leste, sul, cima em centímetros: a Unreal usa um sistema de mão esquerda.
	return FVector(Local.X, -Local.Y, Local.Z) * FlightMetersToCentimeters;
}

Orbital::FVec3 UFlightSimulationSubsystem::WorldDirectionToEarthFixed(const FVector& Direction) const
{
	// Leste, sul, cima da Unreal para leste, norte, cima, e daí para o referencial fixo na Terra.
	return SiteFrame.East * Direction.X - SiteFrame.North * Direction.Y + SiteFrame.Up * Direction.Z;
}

FVector UFlightSimulationSubsystem::EarthFixedDirectionToWorld(const Orbital::FVec3& Direction) const
{
	const Orbital::FVec3 Local = Orbital::EarthFixedDirectionToLocal(SiteFrame, Direction);
	return FVector(Local.X, -Local.Y, Local.Z);
}

void UFlightSimulationSubsystem::HandleLaunchCommand(const TArray<FString>& Args)
{
	RequestLaunch(Args.Num() > 0 ? FCString::Atod(*Args[0]) : DefaultCountdown);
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
